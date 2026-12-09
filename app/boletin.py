"""
AgroHelada Andes · Boletín agroclimático a 3 km para el Callejón de Huaylas y la Cordillera Blanca.

Usuario: agricultores y técnicos agrarios (agencias agrarias, municipalidades, juntas de usuarios de riego)
de Áncash. Decisión: proteger cultivos y animales ante heladas, y elegir horas buenas para fumigar/regar.

Flujo:  GFS actual (Open-Meteo, gfs_forecast.py)  ->  modelo de Kaggle (models/modelo_final.npz)
        ->  mapas 3 km de T, RH, viento  ->  riesgo por localidad  ->  boletin.html + mensaje para WhatsApp

Uso:
    python app/boletin.py                       # próximas 48 h
    python app/boletin.py --desde 2026-07-10 --hasta 2026-07-11   # fechas pasadas (demo)
"""
import argparse, base64, io, os, sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
sys.path.insert(0, str(APP)); sys.path.insert(0, str(RAIZ / "train"))
from gfs_forecast import get_gfs_forecast          # noqa: E402
from ensamble import cargar_ensamble             # noqa: E402
from decisiones import cultivos_en_riesgo, alerta_alpacas, que_hacer, mensaje_quechua, area_en_riesgo  # noqa: E402

LOCALIDADES = {  # nombre: (lat, lon)
    "Caraz": (-9.048, -77.810), "Yungay": (-9.139, -77.745), "Carhuaz": (-9.282, -77.646),
    "Marcará": (-9.322, -77.603), "Huaraz": (-9.527, -77.528), "Independencia (Huaraz)": (-9.515, -77.535),
    "Recuay": (-9.722, -77.456), "Catac": (-9.802, -77.430), "Chavín de Huántar": (-9.587, -77.177),
    "Huari": (-9.348, -77.170), "Chacas": (-9.162, -77.367), "Pomabamba": (-8.820, -77.461),
    "Chiquián": (-10.152, -77.157), "Huallanca": (-8.820, -77.866),
    # comunidades altoandinas y zonas de pastoreo / montaña
    "Olleros": (-9.667, -77.466), "Pachacoto (Cátac)": (-9.852, -77.400), "Vicos (Marcará)": (-9.287, -77.570),
    "Pastoruri": (-9.920, -77.200), "Llanganuco (Yungay)": (-9.070, -77.620),
}

def cargar_modelo(static):
    return cargar_ensamble(RAIZ / "models", static)

DIAS = {"Mon": "lun", "Tue": "mar", "Wed": "mié", "Thu": "jue", "Fri": "vie", "Sat": "sáb", "Sun": "dom"}

def lima(t):
    return datetime.strptime(str(t), "%Y%m%d%H") - timedelta(hours=5)

def fmt(dt, f):
    out = dt.strftime(f)
    for en, es in DIAS.items():
        out = out.replace(en, es)
    return out

def indice_celda(static, lat, lon):
    return int(np.abs(static["wrf_lats"] - lat).argmin()), int(np.abs(static["wrf_lons"] - lon).argmin())

def riesgo_helada(tmin_c):
    if tmin_c <= -2: return "ALTO", "#c62828"
    if tmin_c <= 0:  return "MODERADO", "#ef6c00"
    if tmin_c <= 2:  return "BAJO", "#f9a825"
    return "SIN RIESGO", "#2e7d32"

def horas_fumigar(T, RH, W, times):
    """Ventanas de día (6–18 h Lima) con viento < 3 m/s, T 8–25 °C y RH 40–90 %: aptas para fumigar."""
    ok = []
    for k, t in enumerate(times):
        h = lima(t).hour
        if 6 <= h <= 18 and W[k] < 3 and 8 <= T[k] <= 25 and 40 <= RH[k] <= 90:
            ok.append(fmt(lima(t), "%a %H:00"))
    return ok

def gfs_desde_json(ruta):
    """Lee un JSON con la respuesta de Open-Meteo por punto [{lat, lon, hourly}] -> (X, times) como gfs_forecast."""
    import json
    from gfs_forecast import LATS, LONS
    pts = {(round(p["lat"], 2), round(p["lon"], 2)): p["hourly"] for p in json.load(open(ruta, encoding="utf-8"))}
    def serie(h):
        ws = np.array(h["wind_speed_10m"], float); wd = np.deg2rad(np.array(h["wind_direction_10m"], float))
        return np.stack([np.array(h["relative_humidity_2m"], float), np.array(h["temperature_2m"], float) + 273.15,
                         -ws * np.sin(wd), -ws * np.cos(wd)], 1)
    X = np.stack([np.stack([serie(pts[(LATS[r], LONS[c])]) for c in range(13)], 1) for r in range(17)], 1).astype(np.float32)
    t = np.array([s.replace("-", "").replace("T", "")[:10] for s in next(iter(pts.values()))["time"]])
    ok = ~np.isnan(X).any(axis=(1, 2, 3))
    return X[ok], t[ok]

def fig_b64(fig):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=110, bbox_inches="tight"); return base64.b64encode(buf.getvalue()).decode()

def main():
    ap = argparse.ArgumentParser(description="AgroHelada Andes · boletín agroclimático")
    ap.add_argument("--static", default=str(RAIZ / "data" / "static.npz"))
    ap.add_argument("--horas", type=int, default=48)
    ap.add_argument("--desde"); ap.add_argument("--hasta")
    ap.add_argument("--json", help="JSON de Open-Meteo ya descargado (modo sin conexión / demo)")
    ap.add_argument("--demo-invierno", metavar="YYYYMMDDHH",
                    help="demo de temporada seca: usa el GFS de data/test.npz (jul-ago 2024) desde esa hora UTC, 48 h")
    ap.add_argument("--salida", default=str(APP / "salidas"))
    a = ap.parse_args()

    static = dict(np.load(a.static))
    if a.demo_invierno:
        te = np.load(RAIZ / "data" / "test.npz")
        tt = te["times"].astype(str); i0 = int(np.searchsorted(tt, a.demo_invierno))
        X, times = te["X"][max(i0 - 2, 0):i0 + 48], tt[max(i0 - 2, 0):i0 + 48]
    elif a.json:
        X, times = gfs_desde_json(a.json)
    elif a.desde:
        X, times = get_gfs_forecast(start_date=a.desde, end_date=a.hasta or a.desde, past_hours=2)
    else:
        X, times = get_gfs_forecast(forecast_hours=a.horas, past_hours=2, cache_path=str(APP / "gfs_cache.npz"))
    modelo = cargar_modelo(static)
    Y = modelo.predict(X, times)                       # (N, 70, 35, 4), fila 0 = sur
    T = Y[..., 1] - 273.15; RH = np.clip(Y[..., 0], 0, 100); W = np.hypot(Y[..., 2], Y[..., 3])

    filas, texto, alertas_qu = [], [], []
    for nom, (la, lo) in LOCALIDADES.items():
        i, j = indice_celda(static, la, lo)
        alt = int(static["dem"][i, j])
        tmin = T[:, i, j].min(); kmin = T[:, i, j].argmin(); wmax = W[:, i, j].max()
        nivel, color = riesgo_helada(tmin)
        fum = horas_fumigar(T[:, i, j], RH[:, i, j], W[:, i, j], times)
        cult = cultivos_en_riesgo(alt, tmin)
        alp = alerta_alpacas(alt, tmin, wmax)
        hora = fmt(lima(times[kmin]), "%a %H:00")
        filas.append((nom, alt, tmin, fmt(lima(times[kmin]), "%a %d %H:00"), T[:, i, j].max(), wmax,
                      nivel, color, fum, cult, alp, que_hacer(cult, alp)))
        if nivel in ("ALTO", "MODERADO") or cult or alp:
            extra = (f"; cultivos en riesgo: {', '.join(cult)}" if cult else "") + \
                    (f"; alpacas: {alp.lower()}" if alp else "")
            texto.append(f"❄️ {nom} ({alt} m): {tmin:.1f} °C el {hora}{extra}")
            alertas_qu.append((nom, tmin, hora, cult, alp))

    # pisos ecológicos: % del territorio con helada por franja de altitud
    dem = static["dem"]; tminmap = T.min(0)
    pisos = [("Valles (< 3 000 m)", 0, 3000), ("Quechua (3 000–3 500 m)", 3000, 3500),
             ("Suni (3 500–4 000 m)", 3500, 4000), ("Puna (4 000–4 800 m)", 4000, 4800), ("Nevados (> 4 800 m)", 4800, 9000)]
    pisos_txt = [(n, 100 * (tminmap[(dem >= a) & (dem < b)] <= 0).mean() if ((dem >= a) & (dem < b)).any() else 0,
                  tminmap[(dem >= a) & (dem < b)].min() if ((dem >= a) & (dem < b)).any() else float("nan"))
                 for n, a, b in pisos]

    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ext = [static["wrf_lons"].min(), static["wrf_lons"].max(), static["wrf_lats"].min(), static["wrf_lats"].max()]
    fig, ax = plt.subplots(1, 3, figsize=(12, 7))
    im0 = ax[0].imshow(T.min(0), origin="lower", extent=ext, cmap="coolwarm"); ax[0].set_title("T mínima (°C)")
    plt.colorbar(im0, ax=ax[0], shrink=.6)
    ax[1].imshow(static["dem"], origin="lower", extent=ext, cmap="gray")
    ax[1].contourf(np.linspace(*ext[:2], 35), np.linspace(*ext[2:], 70), (T.min(0) <= 0).astype(float),
                   levels=[.5, 1.5], colors=["#4aa3ff"], alpha=.6); ax[1].set_title("Helada (≤0 °C) sobre relieve")
    im2 = ax[2].imshow(W.max(0), origin="lower", extent=ext, cmap="viridis"); ax[2].set_title("Viento máx. (m/s)")
    plt.colorbar(im2, ax=ax[2], shrink=.6)
    for x in ax:
        for nom, (la, lo) in LOCALIDADES.items():
            x.plot(lo, la, "k.", ms=3)
        x.set_xticks([]); x.set_yticks([])
    for nom, (la, lo) in LOCALIDADES.items():
        ax[1].annotate(nom.split(" (")[0], (lo, la), fontsize=6, color="k")
    os.makedirs(a.salida, exist_ok=True); fig.savefig(Path(a.salida) / 'mapa.png', dpi=110, bbox_inches='tight')
    mapa = fig_b64(fig); plt.close(fig)

    periodo = f"{lima(times[0]).strftime('%d/%m %H:00')} – {lima(times[-1]).strftime('%d/%m %H:00')} (hora de Lima)"
    rows = "".join(
        f"<tr><td>{n}</td><td>{z}</td><td>{tm:.1f}</td><td>{hm}</td><td>{wm:.1f}</td>"
        f"<td style='background:{c};color:white;font-weight:600'>{nv}</td><td>{', '.join(cu) or '—'}</td>"
        f"<td>{al or '—'}</td><td>{qh}</td><td>{', '.join(f[:3]) or '—'}</td></tr>"
        for n, z, tm, hm, tx, wm, nv, c, f, cu, al, qh in filas)
    areas = area_en_riesgo(static["dem"], T.min(0))
    filas_area = "".join(f"<tr><td>{n}</td><td>{u:.0f} °C</td><td>{tot:,.0f}</td><td><b>{r:,.0f}</b></td><td>{100*r/max(tot,1):.0f} %</td></tr>"
                         for n, u, tot, r in areas)
    area_txt = "; ".join(f"{n}: {r:,.0f} km²" for n, u, tot, r in areas if r > 0) or "ninguna"
    filas_pisos = "".join(f"<tr><td>{n}</td><td>{p:.0f} %</td><td>{m:.1f}</td></tr>" for n, p, m in pisos_txt)
    frio = np.unravel_index(T.min(0).argmin(), T.shape[1:])
    resumen = (f"Zona con helada en el periodo: {100 * (T.min(0) <= 0).mean():.0f}% del territorio (sobre todo por encima de "
               f"{int(np.percentile(static['dem'][T.min(0) <= 0], 10)) if (T.min(0) <= 0).any() else 0} m). "
               f"Punto más frío: {T.min():.1f} °C a {int(static['dem'][frio])} m.")
    resumen += f" Superficie con daño probable: {area_txt}."
    msg = "Boletín AgroHelada Andes " + periodo + "\n" + resumen + "\n" + \
          ("\n".join(texto) if texto else "Sin heladas previstas en las localidades monitoreadas.") + \
          "\nQué hacer: regar por la tarde, cubrir almácigos y encerrar a las crías antes del anochecer."
    msg_qu = mensaje_quechua(alertas_qu)
    html = f"""<!doctype html><html lang=es><meta charset=utf-8><title>AgroHelada Andes</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1000px;margin:auto;padding:16px}}table{{border-collapse:collapse;width:100%;font-size:14px}}
td,th{{border:1px solid #ddd;padding:6px}}th{{background:#f3f3f3}}pre{{background:#f6f6f6;padding:12px;white-space:pre-wrap}}</style>
<h1>AgroHelada Andes</h1><p>Pronóstico a 3 km para el Callejón de Huaylas · {periodo}<br>
<small>GFS (Open-Meteo) reducido a 3 km con el modelo del equipo Muchachos Provincianos (Hackathon IA PUCP 2026).</small></p>
<p><b>{resumen}</b></p><img style="width:100%" src="data:image/png;base64,{mapa}">
<h2>Superficie en riesgo por cultivo</h2><table><tr><th>Cultivo / uso</th><th>Alerta si T aire ≤</th><th>Superficie de su piso (km²)</th><th>En riesgo (km²)</th><th>%</th></tr>{filas_area}</table>
<h2>Helada por piso ecológico</h2><table><tr><th>Piso</th><th>% del territorio con T ≤ 0 °C</th><th>T mín (°C)</th></tr>{filas_pisos}</table>
<h2>Riesgo y qué hacer por localidad</h2><table><tr><th>Localidad</th><th>Altitud (m)</th><th>T mín (°C)</th><th>Hora mín</th>
<th>Viento máx (m/s)</th><th>Helada</th><th>Cultivos en riesgo</th><th>Alpacas</th><th>Qué hacer</th><th>Horas aptas para fumigar</th></tr>{rows}</table>
<p><small>Umbrales de daño en la planta (referenciales): maíz 0 °C; papa, haba y quinua en floración −2 °C; oca y olluco −3 °C.
Como en noches despejadas la hoja queda ~2 °C más fría que el aire a 2 m, la alerta se activa con T aire ≤ umbral + 2 °C.
Crías de alpaca: −5 °C, o −2 °C con viento ≥ 6 m/s. Todo es ajustable en <code>app/decisiones.py</code> con la agencia agraria.</small></p>
<h2>Mensaje para WhatsApp (castellano)</h2><pre>{msg}</pre>
<h2>Willakuy · mensaje en quechua (Áncash)</h2><pre>{msg_qu}</pre></html>"""
    os.makedirs(a.salida, exist_ok=True)
    ruta = Path(a.salida) / "boletin.html"; ruta.write_text(html, encoding="utf-8")
    (Path(a.salida) / "mensaje_whatsapp.txt").write_text(msg, encoding="utf-8")
    (Path(a.salida) / "mensaje_quechua.txt").write_text(msg_qu, encoding="utf-8")
    print(msg); print(); print(msg_qu); print("\nBoletín guardado en", ruta)

if __name__ == "__main__":
    main()
