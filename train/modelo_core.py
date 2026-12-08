"""Núcleo del modelo del equipo Muchachos Provincianos (Hackathon IA PUCP 2026).

Downscaling GFS (17x13, ~27 km) -> WRF (70x35, 3 km) con regresión en espacio de EOFs:
  1. Ventana temporal del GFS [t-2, t-1, t, t+1], estandarizada por variable.
  2. PCA del input  -> k_in componentes  (+ armónicos de la hora del día).
  3. PCA de la anomalía del target respecto a la climatología horaria -> k_out EOFs.
  4. Ridge (lineal) o kernel ridge (RBF) de las componentes del input a las del target.
Solo depende de numpy: el mismo archivo lo usan el notebook y el producto.
"""
import numpy as np

VARS = ['RH', 'T', 'U', 'V']

def hour_of(t):
    return np.array([int(str(k)[-2:]) for k in t])

def _hours_since_epoch(t):
    return np.array([np.datetime64(f"{k[:4]}-{k[4:6]}-{k[6:8]}T{k[8:10]}", 'h').astype(np.int64)
                     for k in map(str, t)])

def windows(X, t, lags=(-2, -1, 0, 1)):
    """(n,17,13,4) -> (n,L,17,13,4). Si falta una hora, usa la más cercana disponible hacia t."""
    hs = _hours_since_epoch(t)
    pos = {k: i for i, k in enumerate(hs)}
    out = np.empty((len(X), len(lags)) + X.shape[1:], np.float32)
    for i, k in enumerate(hs):
        for j, lag in enumerate(lags):
            idx = i
            for l in range(abs(lag), 0, -1):
                cand = pos.get(k + int(np.sign(lag)) * l)
                if cand is not None:
                    idx = cand
                    break
            out[i, j] = X[idx]
    return out

def time_feats(t):
    a = 2 * np.pi * hour_of(t) / 24
    return np.stack([np.sin(a), np.cos(a), np.sin(2 * a), np.cos(2 * a)], 1)

class EOFRegressor:
    def __init__(self, lags=(-2, -1, 0, 1), k_in=200, k_out=300, alpha=1.0,
                 kernel='linear', gamma=0.5, tw=1.0):
        self.lags, self.k_in, self.k_out, self.alpha = tuple(lags), k_in, k_out, alpha
        self.kernel, self.gamma, self.tw = kernel, gamma, tw

    # ---------- features ----------
    def _z(self, W, t):
        n = len(W)
        Z = ((W - self.xmu) / self.xsd).reshape(n, -1) - self.zmu
        P = (Z @ self.Vin) / self.sin          # componentes con varianza 1
        return np.concatenate([P, time_feats(t) * self.tw], 1)

    def _kern(self, A, B):
        d = (A * A).sum(1)[:, None] + (B * B).sum(1)[None] - 2 * A @ B.T
        return np.exp(-self.gamma * np.maximum(d, 0) / A.shape[1])

    def fit(self, W, Y, t):
        h = hour_of(t); n = len(W)
        self.clim = np.stack([Y[h == k].mean(0) if (h == k).any() else Y.mean(0) for k in range(24)]).astype(np.float32)
        self.xmu = W.mean((0, 1, 2, 3)).astype(np.float32); self.xsd = W.std((0, 1, 2, 3)).astype(np.float32)
        Z = ((W - self.xmu) / self.xsd).reshape(n, -1).astype(np.float64)
        self.zmu = Z.mean(0); Z -= self.zmu
        U, S, Vt = np.linalg.svd(Z, full_matrices=False)
        k = min(self.k_in, len(S))
        self.Vin = Vt[:k].T; self.sin = S[:k] / np.sqrt(n)
        F = np.concatenate([(Z @ self.Vin) / self.sin, time_feats(t) * self.tw], 1)
        A = (Y - self.clim[h]).reshape(n, -1, 4).astype(np.float64)
        self.asd = A.std((0, 1)); A = (A / self.asd).reshape(n, -1)
        self.amu = A.mean(0); A -= self.amu
        U2, S2, Vt2 = np.linalg.svd(A, full_matrices=False)
        k2 = min(self.k_out, len(S2))
        self.Vout = Vt2[:k2]                   # (k_out, 9800)
        C = A @ self.Vout.T                    # (n, k_out)
        if self.kernel == 'linear':
            Fb = np.concatenate([F, np.ones((n, 1))], 1)
            R = self.alpha * np.eye(Fb.shape[1]); R[-1, -1] = 0
            self.B = np.linalg.solve(Fb.T @ Fb + R, Fb.T @ C)
        else:
            self.Ftr = F
            K = self._kern(F, F)
            self.cmu = C.mean(0)
            self.dual = np.linalg.solve(K + self.alpha * np.eye(n), C - self.cmu)
        return self

    def predict(self, W, t, bs=256):
        h = hour_of(t); out = []
        for s in range(0, len(W), bs):
            F = self._z(W[s:s + bs], t[s:s + bs])
            if self.kernel == 'linear':
                C = np.concatenate([F, np.ones((len(F), 1))], 1) @ self.B
            else:
                C = self._kern(F, self.Ftr) @ self.dual + self.cmu
            A = ((C @ self.Vout + self.amu).reshape(len(F), -1, 4) * self.asd).reshape(len(F), 70, 35, 4)
            out.append(self.clim[h[s:s + bs]] + A)
        return np.concatenate(out).astype(np.float32)

    # ---------- guardar / cargar (npz, sin pickle) ----------
    KEYS = ['clim', 'xmu', 'xsd', 'zmu', 'Vin', 'sin', 'asd', 'amu', 'Vout', 'B', 'Ftr', 'dual', 'cmu']
    def save(self, path):
        from pesos import guardar_partido
        big = {'Vin', 'Vout', 'dual', 'Ftr'}
        d = {k: getattr(self, k).astype(np.float16 if k in big else np.float32) for k in self.KEYS if hasattr(self, k)}
        d['cfg'] = np.array([repr(dict(lags=self.lags, k_in=self.k_in, k_out=self.k_out, alpha=self.alpha,
                                        kernel=self.kernel, gamma=self.gamma, tw=self.tw))])
        import io
        buf = io.BytesIO(); np.savez_compressed(buf, **d); guardar_partido(buf.getvalue(), path)

    @classmethod
    def load(cls, path):
        from pesos import abrir
        d = np.load(abrir(path), allow_pickle=False)
        import ast
        m = cls(**ast.literal_eval(str(d['cfg'][0])))
        for k in cls.KEYS:
            if k in d: setattr(m, k, d[k].astype(np.float64))
        return m

class Ensemble:
    def __init__(self, models, weights):
        self.models, self.weights = models, np.asarray(weights, float) / np.sum(weights)
    def predict(self, Xraw, t):
        P = 0
        for m, w in zip(self.models, self.weights):
            P = P + w * m.predict(windows(Xraw, t, m.lags), t)
        return P

def score(pred, true, clim_pred):
    rm = np.sqrt(((pred - true) ** 2).mean((0, 1, 2)))
    rc = np.sqrt(((clim_pred - true) ** 2).mean((0, 1, 2)))
    return float(1 - (rm / rc).mean()), dict(zip(VARS, np.round(1 - rm / rc, 4).tolist()))
