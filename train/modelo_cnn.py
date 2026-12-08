"""CNN de downscaling del equipo Muchachos Provincianos: encoder GFS + U-Net a 3 km con relieve."""
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from modelo_core import hour_of, windows, score
DEV = "cuda" if torch.cuda.is_available() else "cpu"

LAGS = (-2, -1, 0, 1)

def static_maps(st):
    dem = st['dem'].astype(np.float32)
    gy, gx = np.gradient(dem)
    k = 9; p = k // 2; ap = np.pad(dem, p, mode='edge')
    sm = sum(ap[i:i+70, j:j+35] for i in range(k) for j in range(k)) / k**2
    la, lo = np.meshgrid(st['wrf_lats'], st['wrf_lons'], indexing='ij')
    S = np.stack([(dem-dem.mean())/dem.std(), gy/ (np.abs(gy).std()+1e-6), gx/(np.abs(gx).std()+1e-6),
                  (dem-sm)/((dem-sm).std()+1e-6), (la-la.mean())/la.std(), (lo-lo.mean())/lo.std()])
    return S.astype(np.float32)

def sample_grid(st):
    glat, glon = st['gfs_lats'], st['gfs_lons']; wlat, wlon = st['wrf_lats'], st['wrf_lons']
    LA, LO = np.meshgrid(wlat, wlon, indexing='ij')
    gy = (LA - glat[0]) / (glat[-1] - glat[0]) * 2 - 1
    gx = (LO - glon[0]) / (glon[-1] - glon[0]) * 2 - 1
    return np.stack([gx, gy], -1)[None].astype(np.float32)

def block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.GroupNorm(8, o), nn.GELU(),
                         nn.Conv2d(o, o, 3, padding=1), nn.GroupNorm(8, o), nn.GELU())

class DownNet(nn.Module):
    def __init__(self, static, grid, cin=16, w=48):
        super().__init__()
        self.register_buffer('S', torch.tensor(static)[None]); self.register_buffer('G', torch.tensor(grid))
        ns = static.shape[0]
        self.enc = nn.Sequential(nn.Conv2d(cin + 4, 64, 3, padding=1), nn.GELU(), nn.Conv2d(64, 64, 3, padding=1), nn.GELU(),
                                 nn.Conv2d(64, 64, 3, padding=1), nn.GELU())
        self.emb = nn.Parameter(torch.zeros(1, 8, 70, 35))
        c0 = 64 + cin + ns + 8 + 4
        self.b1 = block(c0, w); self.b2 = block(w, 2*w); self.b3 = block(2*w, 2*w)
        self.u2 = block(4*w, w); self.u1 = block(2*w, w); self.out = nn.Conv2d(w, 4, 1)
    def forward(self, x, h):                        # x (B,L,17,13,4) normalizado, h (B,) float
        B = x.shape[0]
        x = x.permute(0, 1, 4, 2, 3).reshape(B, -1, 17, 13)
        a = 2*np.pi*h/24
        hh = torch.stack([torch.sin(a), torch.cos(a), torch.sin(2*a), torch.cos(2*a)], 1)[..., None, None]
        f = self.enc(torch.cat([x, hh.expand(B, 4, 17, 13)], 1))
        G = self.G.expand(B, -1, -1, -1)
        f = F.grid_sample(f, G, align_corners=True); xr = F.grid_sample(x, G, align_corners=True)
        z = torch.cat([f, xr, self.S.expand(B, -1, -1, -1), self.emb.expand(B, -1, -1, -1), hh.expand(B, 4, 70, 35)], 1)
        e1 = self.b1(z)                                         # 70x35
        e2 = self.b2(F.avg_pool2d(e1, 2, ceil_mode=True))       # 35x18
        e3 = self.b3(F.avg_pool2d(e2, 2, ceil_mode=True))       # 18x9
        d2 = self.u2(torch.cat([F.interpolate(e3, size=e2.shape[-2:], mode='bilinear', align_corners=False), e2], 1))
        d1 = self.u1(torch.cat([F.interpolate(d2, size=e1.shape[-2:], mode='bilinear', align_corners=False), e1], 1))
        return self.out(d1).permute(0, 2, 3, 1)                 # (B,70,35,4) anomalía normalizada

class CNNModel:
    """Envoltorio: normalización + climatología horaria + red."""
    def __init__(self, st, seed=0, epochs=30, lr=2e-3, bs=16, w=48, swa=0):
        self.st, self.seed, self.epochs, self.lr, self.bs, self.w = st, seed, epochs, lr, bs, w
        self.swa = swa   # >0: promedia los pesos de las últimas `swa` épocas (SWA)
        self.lags = LAGS
    def _prep(self, W, t):
        return torch.tensor((W - self.xmu) / self.xsd).to(DEV), torch.tensor(hour_of(t), dtype=torch.float32).to(DEV)
    def fit(self, W, Y, t, Wv=None, Yv=None, tv=None, cpv=None, log=print):
        torch.manual_seed(self.seed); np.random.seed(self.seed)
        h = hour_of(t)
        self.clim = np.stack([Y[h == k].mean(0) for k in range(24)]).astype(np.float32)
        self.xmu = W.mean((0, 1, 2, 3)).astype(np.float32); self.xsd = W.std((0, 1, 2, 3)).astype(np.float32)
        A = Y - self.clim[h]; self.asd = A.std((0, 1, 2)).astype(np.float32)
        self.net = DownNet(static_maps(self.st), sample_grid(self.st), cin=4*len(self.lags), w=self.w).to(DEV)
        opt = torch.optim.AdamW(self.net.parameters(), lr=self.lr, weight_decay=1e-4)
        steps = self.epochs * int(np.ceil(len(W) / self.bs))
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=self.lr, total_steps=steps, pct_start=0.15)
        Xt, Ht = self._prep(W, t); At = torch.tensor(A / self.asd).to(DEV)
        hist = []
        for ep in range(self.epochs):
            self.net.train(); perm = torch.randperm(len(W), device=DEV)
            for s in range(0, len(W), self.bs):
                b = perm[s:s+self.bs]
                p = self.net(Xt[b], Ht[b])
                loss = ((p - At[b])**2).mean((0, 1, 2)).sqrt().mean()   # ~ métrica (RMSE por variable)
                opt.zero_grad(); loss.backward(); opt.step(); sch.step()
            if self.swa and ep >= self.epochs - self.swa:
                sd = {k: v.detach().clone().float() for k, v in self.net.state_dict().items()}
                avg = sd if ep == self.epochs - self.swa else {k: avg[k] + sd[k] for k in avg}
            if Wv is not None and (ep % 3 == 2 or ep == self.epochs - 1):
                s_ = score(self.predict(Wv, tv), Yv, cpv); hist.append((ep, s_[0])); log(f'  ep {ep} val {s_[0]:.4f} {s_[1]}')
        if self.swa:
            self.net.load_state_dict({k: v / self.swa for k, v in avg.items()})
        return hist
    def predict(self, W, t, bs=64):
        self.net.eval(); out = []; h = hour_of(t)
        with torch.no_grad():
            for s in range(0, len(W), bs):
                x, hh = self._prep(W[s:s+bs], t[s:s+bs])
                out.append(self.clim[h[s:s+bs]] + self.net(x, hh).cpu().numpy() * self.asd)
        return np.concatenate(out)

    def save(self, path):
        import io
        from pesos import guardar_partido
        sd = {k: v.half() if v.dtype == torch.float32 else v for k, v in self.net.state_dict().items()}
        buf = io.BytesIO()
        torch.save({'state': sd, 'clim': self.clim, 'xmu': self.xmu, 'xsd': self.xsd, 'asd': self.asd,
                    'lags': self.lags, 'w': self.w}, buf)
        guardar_partido(buf.getvalue(), path)

    @classmethod
    def load(cls, path, st):
        from pesos import abrir
        d = torch.load(abrir(path), map_location=DEV, weights_only=False)
        m = cls(st, w=d['w']); m.lags = tuple(d['lags'])
        m.clim, m.xmu, m.xsd, m.asd = d['clim'], d['xmu'], d['xsd'], d['asd']
        m.net = DownNet(static_maps(st), sample_grid(st), cin=4 * len(m.lags), w=m.w).to(DEV)
        m.net.load_state_dict({k: v.float() for k, v in d['state'].items()})
        return m
