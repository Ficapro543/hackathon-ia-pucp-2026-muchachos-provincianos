"""
AgroHelada Andes · Aplicativo y boletín agroclimático a 3 km para el Callejón de Huaylas y la Cordillera Blanca.

Usuario: agricultores, pastores de puna y técnicos agrarios (agencias agrarias, municipalidades, juntas de riego)
de Áncash. Decisión: proteger cultivos y crías de alpaca ante heladas, y elegir horas seguras para fumigar/regar.

Flujo:  GFS actual (Open-Meteo, gfs_forecast.py)  ->  modelo final de Kaggle (models/ensamble.json)
        ->  mapas 3 km de T, RH, viento + comparativa contra GFS 27 km  ->  riesgo por cultivo, piso y localidad
        ->  boletin.html interactivo + mensaje_whatsapp.txt + mensaje_quechua.txt (+ modo servidor --servir)

Uso:
    python app/boletin.py                                          # próximas 48 h con GFS actual en vivo
    python app/boletin.py --demo-invierno 2024072812               # demo de helada severa (estación seca)
    python app/boletin.py --json app/demo/gfs_openmeteo_2026-12-08.json  # demo sin conexión
    python app/boletin.py --desde 2026-07-10 --hasta 2026-07-11    # fechas pasadas
    python app/boletin.py --servir --puerto 8000                   # aplicativo web interactivo en vivo
"""
import argparse
import base64
import io
import json
import os
import sys
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(RAIZ / "train"))
from gfs_forecast import get_gfs_forecast                                                               # noqa: E402
from ensamble import cargar_ensamble                                                                    # noqa: E402
from decisiones import cultivos_en_riesgo, alerta_alpacas, que_hacer, mensaje_quechua, area_en_riesgo   # noqa: E402
from interfaz import piso_ecologico, render_boletin_html                                                # noqa: E402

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

DIAS = {"Mon": "lun", "Tue": "mar", "Wed": "mié", "Thu": "jue", "Fri": "vie", "Sat": "sáb", "Sun": "dom"}


def cargar_modelo(static):
    return cargar_ensamble(RAIZ / "models", static)


def lima(t):
    return datetime.strptime(str(t), "%Y%m%d%H") - timedelta(hours=5)


def fmt(dt, f):
    out = dt.strftime(f)
    for en, es in DIAS.items():
        out = out.replace(en, es)
    return out


def indice_celda(static, lat, lon):
    return int(np.abs(static["wrf_lats"] - lat).argmin()), int(np.abs(static["wrf_lons"] - lon).argmin())


def indice_celda_gfs(static, lat, lon):
    return int(np.abs(static["gfs_lats"] - lat).argmin()), int(np.abs(static["gfs_lons"] - lon).argmin())


def gfs_en_ventana_wrf(X_gfs_t, static):
    """Muestrea por celda más cercana el GFS crudo (~27 km) sobre el dominio WRF (70x35, fila 0 = sur)
    para visualizar fielmente los bloques originales de 0.25° frente al mapa de 3 km."""
    ir = np.abs(static["gfs_lats"][None, :] - static["wrf_lats"][:, None]).argmin(axis=1)
    ic = np.abs(static["gfs_lons"][None, :] - static["wrf_lons"][:, None]).argmin(axis=1)
    return X_gfs_t[:, ir][:, :, ic]


def riesgo_helada(tmin_c):
    if tmin_c <= -2:
        return "ALTO", "#c62828"
    if tmin_c <= 0:
        return "MODERADO", "#ef6c00"
    if tmin_c <= 2:
        return "BAJO", "#b45309"
    return "SIN RIESGO", "#2e7d32"


def evaluar_fumigacion(T, RH, W, times):
    """Ventanas de día (6–18 h Lima) con viento < 3 m/s, T 8–25 °C y RH 40–90 %: aptas para fumigar."""
    ok_labels, mask = [], []
    for k, t in enumerate(times):
        h = lima(t).hour
        es_apta = bool(6 <= h <= 18 and W[k] < 3 and 8 <= T[k] <= 25 and 40 <= RH[k] <= 90)
        mask.append(1 if es_apta else 0)
        if es_apta:
            ok_labels.append(fmt(lima(t), "%a %H:00"))
    return ok_labels, mask


def gfs_desde_json(ruta):
    """Lee un JSON con la respuesta de Open-Meteo por punto [{lat, lon, hourly}] -> (X, times) como gfs_forecast."""
    from gfs_forecast import LATS, LONS
    with open(ruta, encoding="utf-8") as fh:
        pts = {(round(p["lat"], 2), round(p["lon"], 2)): p["hourly"] for p in json.load(fh)}

    def serie(h):
        ws = np.array(h["wind_speed_10m"], float)
        wd = np.deg2rad(np.array(h["wind_direction_10m"], float))
        return np.stack([
            np.array(h["relative_humidity_2m"], float),
            np.array(h["temperature_2m"], float) + 273.15,
            -ws * np.sin(wd),
            -ws * np.cos(wd),
        ], 1)

    X = np.stack([np.stack([serie(pts[(LATS[r], LONS[c])]) for c in range(13)], 1) for r in range(17)], 1).astype(np.float32)
    t = np.array([s.replace("-", "").replace("T", "")[:10] for s in next(iter(pts.values()))["time"]])
    ok = ~np.isnan(X).any(axis=(1, 2, 3))
    return X[ok], t[ok]


def fig_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=115, bbox_inches="tight")
    return base64.b64encode(buf.getvalue()).decode()


def generar_boletin(X, times, static, modelo, fuente_label, salida_dir=None,
                    modo_servidor=False, escenario_activo="actual"):
    """Ejecuta el ensamble sobre (X, times) y construye el HTML interactivo y los mensajes de alerta."""
    Y = modelo.predict(X, times)  # (N, 70, 35, 4), fila 0 = sur

    # Si X incluye las 2 horas pasadas de contexto (past_hours=2) y tiene > 4 horas, mostramos el tramo pronosticado
    i_ini = 2 if len(times) > 10 else 0
    Xp, Yp, tp = X[i_ini:], Y[i_ini:], times[i_ini:]

    T = Yp[..., 1] - 273.15
    RH = np.clip(Yp[..., 0], 0, 100)
    W = np.hypot(Yp[..., 2], Yp[..., 3])
    T_gfs_raw = Xp[..., 1] - 273.15
    T_gfs_dom = gfs_en_ventana_wrf(T_gfs_raw, static)

    horas_etiquetas = [fmt(lima(t), "%a %H:%M") for t in tp]
    localidades_data, texto, alertas_qu = [], [], []

    for nom, (la, lo) in LOCALIDADES.items():
        i, j = indice_celda(static, la, lo)
        ig, jg = indice_celda_gfs(static, la, lo)
        alt = int(static["dem"][i, j])

        serie_t = T[:, i, j]
        serie_gfs = T_gfs_raw[:, ig, jg]
        serie_rh = RH[:, i, j]
        serie_w = W[:, i, j]

        tmin = float(serie_t.min())
        kmin = int(serie_t.argmin())
        tmin_gfs = float(serie_gfs.min())
        delta_gfs = tmin - tmin_gfs
        wmax = float(serie_w.max())

        nivel, color = riesgo_helada(tmin)
        fum, fum_mask = evaluar_fumigacion(serie_t, serie_rh, serie_w, tp)
        cult = cultivos_en_riesgo(alt, tmin)
        alp = alerta_alpacas(alt, tmin, wmax)
        hora_corta = fmt(lima(tp[kmin]), "%a %H:00")
        hora_larga = fmt(lima(tp[kmin]), "%a %d %H:00")
        accion = que_hacer(cult, alp)

        localidades_data.append({
            "nombre": nom,
            "altitud": alt,
            "piso": piso_ecologico(alt),
            "tmin": round(tmin, 2),
            "tmax": round(float(serie_t.max()), 2),
            "tmin_gfs": round(tmin_gfs, 2),
            "delta_gfs": round(delta_gfs, 2),
            "kmin": kmin,
            "hora_min": hora_larga,
            "wmax": round(wmax, 2),
            "rh_mean": round(float(serie_rh.mean()), 1),
            "nivel": nivel,
            "color": color,
            "fumigar": fum,
            "fum_mask": fum_mask,
            "cultivos": cult,
            "alpacas": alp,
            "que_hacer": accion,
            "horas": horas_etiquetas,
            "t_3km": np.round(serie_t, 2).tolist(),
            "t_gfs": np.round(serie_gfs, 2).tolist(),
            "rh_3km": np.round(serie_rh, 1).tolist(),
            "w_3km": np.round(serie_w, 2).tolist(),
        })

        if nivel in ("ALTO", "MODERADO") or cult or alp:
            extra = (f"; cultivos en riesgo: {', '.join(cult)}" if cult else "") + \
                    (f"; alpacas: {alp.lower()}" if alp else "")
            texto.append(f"❄️ {nom} ({alt} m): {tmin:.1f} °C el {hora_corta}{extra}")
            alertas_qu.append((nom, tmin, hora_corta, cult, alp))

    # Pisos ecológicos: % del territorio con helada por franja de altitud
    dem = static["dem"]
    tminmap = T.min(0)
    tmin_gfs_map = T_gfs_dom.min(0)
    pisos = [
        ("Valles (< 3 000 m)", 0, 3000),
        ("Quechua (3 000–3 500 m)", 3000, 3500),
        ("Suni (3 500–4 000 m)", 3500, 4000),
        ("Puna (4 000–4 800 m)", 4000, 4800),
        ("Nevados (> 4 800 m)", 4800, 9000),
    ]
    pisos_txt = [
        (
            n,
            100 * (tminmap[(dem >= a) & (dem < b)] <= 0).mean() if ((dem >= a) & (dem < b)).any() else 0,
            tminmap[(dem >= a) & (dem < b)].min() if ((dem >= a) & (dem < b)).any() else float("nan"),
        )
        for n, a, b in pisos
    ]

    # Figura comparativa de 4 paneles: GFS crudo (~27 km) vs IA (3 km) vs Helada sobre relieve vs Viento
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ext = [static["wrf_lons"].min(), static["wrf_lons"].max(), static["wrf_lats"].min(), static["wrf_lats"].max()]
    vmin_t = min(float(tminmap.min()), float(tmin_gfs_map.min()))
    vmax_t = max(float(tminmap.max()), float(tmin_gfs_map.max()))

    fig, ax = plt.subplots(1, 4, figsize=(15.5, 6.6), constrained_layout=True, facecolor="white")
    # Paleta térmica sobria y legible (RdYlBu_r) y sin marcos negros alrededor de cada mapa
    ax[0].imshow(tmin_gfs_map, origin="lower", extent=ext, cmap="RdYlBu_r", vmin=vmin_t, vmax=vmax_t, interpolation="nearest")
    ax[0].set_title("GFS global (~27 km)\nT mínima (°C)", fontsize=10, fontweight="600", color="#1e2622", pad=8)

    im1 = ax[1].imshow(tminmap, origin="lower", extent=ext, cmap="RdYlBu_r", vmin=vmin_t, vmax=vmax_t)
    ax[1].set_title("Pronóstico local (3 km)\nT mínima (°C)", fontsize=10, fontweight="600", color="#1e2622", pad=8)
    cb1 = fig.colorbar(im1, ax=ax[:2], shrink=0.60, pad=0.02, label="°C")
    cb1.outline.set_visible(False)

    ax[2].imshow(dem, origin="lower", extent=ext, cmap="Greys_r", alpha=0.88)
    if (tminmap <= 0).any():
        ax[2].contourf(
            np.linspace(*ext[:2], 35), np.linspace(*ext[2:], 70),
            (tminmap <= 0).astype(float), levels=[0.5, 1.5], colors=["#3b82b6"], alpha=0.62,
        )
    ax[2].set_title("Alcance de helada (≤ 0 °C)\nsobre relieve", fontsize=10, fontweight="600", color="#1e2622", pad=8)

    im3 = ax[3].imshow(W.max(0), origin="lower", extent=ext, cmap="YlGnBu")
    ax[3].set_title("Viento máximo (3 km)\n(m/s)", fontsize=10, fontweight="600", color="#1e2622", pad=8)
    cb3 = fig.colorbar(im3, ax=ax[3], shrink=0.60, pad=0.02, label="m/s")
    cb3.outline.set_visible(False)

    for x in ax:
        for sp in x.spines.values():
            sp.set_visible(False)
        for nom, (la, lo) in LOCALIDADES.items():
            x.plot(lo, la, "o", ms=2.6, color="#1e2622", alpha=0.85)
        x.set_xticks([])
        x.set_yticks([])
    for nom, (la, lo) in LOCALIDADES.items():
        etiqueta = nom.split(" (")[0]
        if lo > -77.26:
            dx, dy, ha = -3, 1, "right"
        elif etiqueta in ("Huaraz", "Marcará"):
            dx, dy, ha = 3, -6, "left"
        elif etiqueta in ("Independencia", "Carhuaz"):
            dx, dy, ha = 3, 3, "left"
        else:
            dx, dy, ha = 3, 1, "left"
        ax[2].annotate(etiqueta, (lo, la), fontsize=5.8, color="#0f172a",
                       ha=ha, xytext=(dx, dy), textcoords="offset points", clip_on=True)

    if salida_dir:
        os.makedirs(salida_dir, exist_ok=True)
        fig.savefig(Path(salida_dir) / "mapa.png", dpi=115, bbox_inches="tight")
    mapa_b64 = fig_b64(fig)
    plt.close(fig)

    periodo = f"{lima(tp[0]).strftime('%d/%m %H:00')} – {lima(tp[-1]).strftime('%d/%m %H:00')} (hora de Lima)"
    areas = area_en_riesgo(dem, tminmap)
    area_txt = "; ".join(f"{n}: {r:,.0f} km²" for n, _, _, r in areas if r > 0) or "ninguna"
    frio = np.unravel_index(tminmap.argmin(), tminmap.shape)
    cota_helada = int(np.percentile(dem[tminmap <= 0], 10)) if (tminmap <= 0).any() else 0

    resumen = (
        f"Zona con helada en el periodo: {100 * (tminmap <= 0).mean():.0f}% del territorio "
        f"(sobre todo por encima de {cota_helada} m). "
        f"Punto más frío: {tminmap.min():.1f} °C a {int(dem[frio])} m. "
        f"Superficie con daño probable: {area_txt}."
    )
    msg_es = (
        f"Boletín AgroHelada Andes {periodo}\n{resumen}\n"
        + ("\n".join(texto) if texto else "Sin heladas previstas en las localidades monitoreadas.")
        + "\nQué hacer: regar por la tarde, cubrir almácigos y encerrar a las crías antes del anochecer."
    )
    msg_qu = mensaje_quechua(alertas_qu)

    html = render_boletin_html(
        periodo=periodo,
        fuente_label=fuente_label,
        resumen=resumen,
        mapa_b64=mapa_b64,
        areas=areas,
        pisos_txt=pisos_txt,
        localidades_data=localidades_data,
        msg_es=msg_es,
        msg_qu=msg_qu,
        modo_servidor=modo_servidor,
        escenario_activo=escenario_activo,
    )

    if salida_dir:
        os.makedirs(salida_dir, exist_ok=True)
        (Path(salida_dir) / "boletin.html").write_text(html, encoding="utf-8")
        (Path(salida_dir) / "mensaje_whatsapp.txt").write_text(msg_es, encoding="utf-8")
        (Path(salida_dir) / "mensaje_quechua.txt").write_text(msg_qu, encoding="utf-8")

    return html, msg_es, msg_qu


def obtener_entrada(modo, static_dir, horas=48, desde=None, hasta=None, json_path=None, hora_invierno="2024072812"):
    """Obtiene (X, times, etiqueta_fuente) según el modo elegido."""
    if modo == "invierno":
        ruta_test = Path(static_dir).parent / "test.npz"
        if not ruta_test.exists():
            ruta_test = RAIZ / "data" / "test.npz"
        te = np.load(ruta_test)
        tt = te["times"].astype(str)
        i0 = int(np.searchsorted(tt, hora_invierno))
        return te["X"][max(i0 - 2, 0):i0 + 48], tt[max(i0 - 2, 0):i0 + 48], f"Demo Época Seca · GFS test.npz ({hora_invierno} UTC)"
    if modo == "demo" or json_path:
        ruta = json_path or str(APP / "demo" / "gfs_openmeteo_2026-12-08.json")
        X, times = gfs_desde_json(ruta)
        return X, times, f"GFS Open-Meteo guardado ({Path(ruta).name})"
    if modo == "fechas" or desde:
        X, times = get_gfs_forecast(start_date=desde, end_date=hasta or desde, past_hours=2)
        return X, times, f"GFS Histórico Open-Meteo ({desde} a {hasta or desde})"
    X, times = get_gfs_forecast(forecast_hours=horas, past_hours=2, cache_path=str(APP / "gfs_cache.npz"))
    return X, times, f"Pronóstico GFS Actual en Vivo (Open-Meteo · {horas} h)"


def iniciar_servidor(puerto, static, static_path, modelo, horas, salida_dir, modo_inicial="actual"):
    cache_html = {}

    def render_modo(modo):
        if modo not in cache_html:
            try:
                X, times, label = obtener_entrada(modo, static_path, horas=horas)
            except Exception as exc:
                # Si no hay internet al pedir 'actual', cae con gracia al JSON demo avisando en la etiqueta
                if modo == "actual" and (APP / "demo" / "gfs_openmeteo_2026-12-08.json").exists():
                    X, times, _ = obtener_entrada("demo", static_path, horas=horas)
                    label = "Demo GFS guardada (sin conexión a Open-Meteo en este momento)"
                else:
                    raise exc
            html, _, _ = generar_boletin(
                X, times, static, modelo, label,
                salida_dir=salida_dir, modo_servidor=True, escenario_activo=modo,
            )
            cache_html[modo] = html.encode("utf-8")
        return cache_html[modo]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            modo = qs.get("modo", [modo_inicial])[0]
            if modo not in ("actual", "invierno", "demo"):
                modo = modo_inicial
            if qs.get("refrescar") == ["1"]:
                cache_html.pop(modo, None)
            try:
                cuerpo = render_modo(modo)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)
            except Exception as e:
                err = f"Error al generar escenario '{modo}': {e}".encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(err)

        def log_message(self, format, *args):
            pass

    render_modo(modo_inicial)
    srv = HTTPServer(("127.0.0.1", puerto), Handler)
    print(f"AgroHelada Andes en vivo en: http://127.0.0.1:{puerto}/?modo={modo_inicial}")
    print("Presiona Ctrl+C para detener el servidor.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


def main():
    ap = argparse.ArgumentParser(description="AgroHelada Andes · aplicativo y boletín agroclimático a 3 km")
    ap.add_argument("--static", default=str(RAIZ / "data" / "static.npz"))
    ap.add_argument("--horas", type=int, default=48)
    ap.add_argument("--desde")
    ap.add_argument("--hasta")
    ap.add_argument("--json", help="JSON de Open-Meteo ya descargado (modo sin conexión / demo)")
    ap.add_argument("--demo-invierno", metavar="YYYYMMDDHH",
                    help="demo de temporada seca: usa el GFS de data/test.npz (jul-ago 2024) desde esa hora UTC, 48 h")
    ap.add_argument("--salida", default=str(APP / "salidas"))
    ap.add_argument("--servir", action="store_true",
                    help="levanta el aplicativo web interactivo en http://127.0.0.1:8000 con el modelo cargado en memoria")
    ap.add_argument("--puerto", type=int, default=8000)
    a = ap.parse_args()

    static = dict(np.load(a.static))
    modelo = cargar_modelo(static)

    if a.demo_invierno:
        modo = "invierno"
    elif a.json:
        modo = "demo"
    elif a.desde:
        modo = "fechas"
    else:
        modo = "actual"

    if a.servir:
        iniciar_servidor(a.puerto, static, a.static, modelo, a.horas, a.salida, modo_inicial=modo)
        return

    X, times, fuente_label = obtener_entrada(
        modo, a.static, horas=a.horas, desde=a.desde, hasta=a.hasta,
        json_path=a.json, hora_invierno=a.demo_invierno or "2024072812",
    )
    _, msg_es, msg_qu = generar_boletin(X, times, static, modelo, fuente_label, salida_dir=a.salida)
    ruta = Path(a.salida) / "boletin.html"
    print(msg_es)
    print()
    print(msg_qu)
    print("\nBoletín interactivo guardado en", ruta)


if __name__ == "__main__":
    main()
