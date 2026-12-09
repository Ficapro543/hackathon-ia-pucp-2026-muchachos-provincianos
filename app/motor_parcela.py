"""Motor de inferencia y empaquetado de grillas 3 km (70x35 = 2 450 parcelas) para el aplicativo web.

Usa exactamente el modelo final entrenado (`models/ensamble.json`) sobre el pronóstico GFS actual
de Open-Meteo (`app/gfs_forecast.py`) o sobre los escenarios reproducibles de validación/invierno.
Empaqueta los tensores horarios (H, 70, 35) en Int16 cuantizado en Base64 (~350 KB por corrida de 48 h)
para que el navegador anime las 2 450 parcelas a 60 FPS sin latencia al mover el slider horario.
"""
import base64
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import io
import numpy as np

APP = Path(__file__).resolve().parent
RAIZ = APP.parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
if str(RAIZ / "train") not in sys.path:
    sys.path.insert(0, str(RAIZ / "train"))

from gfs_forecast import get_gfs_forecast, LATS as GFS_LATS, LONS as GFS_LONS  # noqa: E402
from ensamble import cargar_ensamble                                            # noqa: E402

DIAS = {"Mon": "lun", "Tue": "mar", "Wed": "mié", "Thu": "jue", "Fri": "vie", "Sat": "sáb", "Sun": "dom"}

# Localidades de referencia rápida (el usuario también puede hacer clic en cualquiera de las 2 450 celdas o usar GPS)
REFERENCIAS = [
    {"nombre": "Huaraz", "lat": -9.527, "lon": -77.528},
    {"nombre": "Caraz", "lat": -9.048, "lon": -77.810},
    {"nombre": "Yungay", "lat": -9.139, "lon": -77.745},
    {"nombre": "Carhuaz", "lat": -9.282, "lon": -77.646},
    {"nombre": "Marcará", "lat": -9.322, "lon": -77.603},
    {"nombre": "Vicos (Marcará)", "lat": -9.287, "lon": -77.570},
    {"nombre": "Olleros", "lat": -9.667, "lon": -77.466},
    {"nombre": "Recuay", "lat": -9.722, "lon": -77.456},
    {"nombre": "Cátac", "lat": -9.802, "lon": -77.430},
    {"nombre": "Pachacoto (Cátac)", "lat": -9.852, "lon": -77.400},
    {"nombre": "Chavín de Huántar", "lat": -9.587, "lon": -77.177},
    {"nombre": "Huari", "lat": -9.348, "lon": -77.170},
    {"nombre": "Chacas", "lat": -9.162, "lon": -77.367},
    {"nombre": "Pomabamba", "lat": -8.820, "lon": -77.461},
    {"nombre": "Chiquián", "lat": -10.152, "lon": -77.157},
    {"nombre": "Huallanca", "lat": -8.820, "lon": -77.866},
    {"nombre": "Pastoruri", "lat": -9.920, "lon": -77.200},
    {"nombre": "Llanganuco", "lat": -9.070, "lon": -77.620},
]

# Parámetros agronómicos y económicos referenciales (Áncash / Sierra peruana: valor bruto por ha y sensibilidad por etapa)
# mit_factor: fracción de la pérdida potencial que se evita actuando a tiempo (riego vespertino, cobertura, cobertizo)
CATALOGO_CULTIVOS = [
    {
        "id": "papa",
        "nombre": "Papa",
        "unidad": "ha",
        "alt_min": 2400,
        "alt_max": 4250,
        "valor_unidad": 14500,
        "mit_factor": 0.68,
        "etapas": [
            {"id": "emergencia", "nombre": "Emergencia y brote", "t_crit": -2.2, "t_letal": -4.5},
            {"id": "floracion", "nombre": "Floración y tuberización (crítica)", "t_crit": -1.2, "t_letal": -3.2},
            {"id": "maduracion", "nombre": "Maduración", "t_crit": -2.8, "t_letal": -5.0},
        ],
    },
    {
        "id": "maiz",
        "nombre": "Maíz amiláceo",
        "unidad": "ha",
        "alt_min": 1800,
        "alt_max": 3450,
        "valor_unidad": 8200,
        "mit_factor": 0.60,
        "etapas": [
            {"id": "vegetativo", "nombre": "Crecimiento vegetativo", "t_crit": -0.3, "t_letal": -2.2},
            {"id": "floracion", "nombre": "Floración y llenado de choclo (crítica)", "t_crit": 0.4, "t_letal": -1.5},
            {"id": "grano", "nombre": "Grano duro", "t_crit": -1.2, "t_letal": -3.0},
        ],
    },
    {
        "id": "quinua",
        "nombre": "Quinua",
        "unidad": "ha",
        "alt_min": 2500,
        "alt_max": 3950,
        "valor_unidad": 9500,
        "mit_factor": 0.65,
        "etapas": [
            {"id": "ramificacion", "nombre": "Ramificación y panoja", "t_crit": -3.5, "t_letal": -6.0},
            {"id": "floracion", "nombre": "Floración y grano lechoso (crítica)", "t_crit": -1.5, "t_letal": -3.5},
            {"id": "pastoso", "nombre": "Grano pastoso", "t_crit": -3.0, "t_letal": -5.5},
        ],
    },
    {
        "id": "haba",
        "nombre": "Haba",
        "unidad": "ha",
        "alt_min": 2500,
        "alt_max": 3850,
        "valor_unidad": 7800,
        "mit_factor": 0.64,
        "etapas": [
            {"id": "vegetativo", "nombre": "Desarrollo vegetativo", "t_crit": -2.4, "t_letal": -4.5},
            {"id": "floracion", "nombre": "Floración y cuajado de vaina (crítica)", "t_crit": -1.3, "t_letal": -3.0},
        ],
    },
    {
        "id": "oca",
        "nombre": "Oca y olluco",
        "unidad": "ha",
        "alt_min": 3000,
        "alt_max": 4100,
        "valor_unidad": 9000,
        "mit_factor": 0.66,
        "etapas": [
            {"id": "vegetativo", "nombre": "Follaje activo", "t_crit": -2.8, "t_letal": -5.0},
            {"id": "tuberizacion", "nombre": "Tuberización (crítica)", "t_crit": -1.8, "t_letal": -3.8},
        ],
    },
    {
        "id": "alpacas",
        "nombre": "Crías de alpaca (puna)",
        "unidad": "crías",
        "alt_min": 3800,
        "alt_max": 5200,
        "valor_unidad": 380,
        "mit_factor": 0.82,
        "etapas": [
            {"id": "neonatos", "nombre": "Crías menores de 30 días (alta vulnerabilidad)", "t_crit": -3.5, "t_letal": -8.0},
            {"id": "juveniles", "nombre": "Tuis y madres gestantes", "t_crit": -6.0, "t_letal": -11.0},
        ],
    },
]


def _lima(t_utc):
    return datetime.strptime(str(t_utc), "%Y%m%d%H") - timedelta(hours=5)


def _fmt_es(dt, f):
    out = dt.strftime(f)
    for en, es in DIAS.items():
        out = out.replace(en, es)
    return out


def _b64_int16(arr, scale=100.0):
    """Cuantiza un arreglo float en Int16 little-endian y lo codifica en Base64 compacto."""
    q = np.clip(np.rint(np.asarray(arr, dtype=np.float32) * scale), -32767, 32767).astype("<i2")
    return base64.b64encode(q.tobytes()).decode("ascii")


def _hillshade(dem):
    """Calcula iluminación topográfica suave (0..255) del DEM de 3 km para dar contexto real de valle y cordillera."""
    dy, dx = np.gradient(dem.astype(np.float32), 3000.0, 3000.0)
    slope = np.pi / 2.0 - np.arctan(np.hypot(dx, dy) * 2.2)
    aspect = np.arctan2(-dx, dy)
    az = np.deg2rad(315.0)
    alt = np.deg2rad(45.0)
    shaded = np.sin(alt) * np.sin(slope) + np.cos(alt) * np.cos(slope) * np.cos(az - aspect)
    shaded = np.clip((shaded - shaded.min()) / (shaded.max() - shaded.min() + 1e-6), 0.0, 1.0)
    return base64.b64encode((shaded * 255).astype(np.uint8).tobytes()).decode("ascii")


def gfs_desde_json(ruta):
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

    X = np.stack([np.stack([serie(pts[(GFS_LATS[r], GFS_LONS[c])]) for c in range(13)], 1) for r in range(17)], 1).astype(np.float32)
    t = np.array([s.replace("-", "").replace("T", "")[:10] for s in next(iter(pts.values()))["time"]])
    ok = ~np.isnan(X).any(axis=(1, 2, 3))
    return X[ok], t[ok]


def cargar_recursos(static_path=None, models_path=None):
    import io
    import os
    static_path = Path(static_path or (RAIZ / "data" / "static.npz"))
    models_path = Path(models_path or (RAIZ / "models"))
    if static_path.exists():
        static = dict(np.load(static_path))
    elif os.environ.get("STATIC_NPZ_B64"):
        raw = base64.b64decode(os.environ["STATIC_NPZ_B64"])
        static = dict(np.load(io.BytesIO(raw)))
    else:
        raise FileNotFoundError(
            f"No se encontró {static_path}. Copia static.npz a data/static.npz o define STATIC_NPZ_B64 en Secrets."
        )
    modelo = cargar_ensamble(models_path, static)
    return static, modelo


def cargar_escenario_gfs(modo="actual", horas=48, desde=None, hasta=None, hora_invierno="2024072812", test_bytes=None):
    """Devuelve (X, times, etiqueta_fuente, modo_efectivo).

    test_bytes: contenido de test.npz subido por el usuario (p. ej. en Streamlit Cloud).
    """
    demo_json = APP / "demo" / "gfs_openmeteo_2026-12-08.json"
    test_npz = RAIZ / "data" / "test.npz"

    if modo == "invierno" and (test_bytes is not None or test_npz.exists()):
        te = np.load(io.BytesIO(test_bytes)) if test_bytes is not None else np.load(test_npz)
        tt = te["times"].astype(str)
        i0 = int(np.searchsorted(tt, hora_invierno))
        return te["X"][max(i0 - 2, 0):i0 + 48], tt[max(i0 - 2, 0):i0 + 48], "Episodio de helada en estación seca (28-30 jul 2024 · GFS oficial de test.npz)", "invierno"

    if modo == "invierno":
        # Sin test.npz (p. ej. en Streamlit Cloud): el mismo GFS de esas noches se baja del archivo
        # histórico público de Open-Meteo. No se redistribuye data de la competencia.
        try:
            X, times = get_gfs_forecast(start_date="2024-07-28", end_date="2024-07-30")
            i0 = int(np.searchsorted(times, hora_invierno))
            return (X[max(i0 - 2, 0):i0 + 48], times[max(i0 - 2, 0):i0 + 48],
                    "Episodio de helada (28-30 jul 2024 · GFS de Open-Meteo; sube test.npz para usar el GFS oficial)", "invierno")
        except Exception:
            pass

    if modo == "fechas" and desde:
        X, times = get_gfs_forecast(start_date=desde, end_date=hasta or desde, past_hours=2)
        return X, times, f"Archivo GFS Open-Meteo ({desde} a {hasta or desde})", "fechas"

    if modo == "demo":
        X, times = gfs_desde_json(demo_json)
        return X, times, "Pronóstico guardado localmente (sin conexión)", "demo"

    # Por defecto: intenta pronóstico GFS actual en vivo de Open-Meteo (con caché de 1 h)
    try:
        X, times = get_gfs_forecast(forecast_hours=horas, past_hours=2, cache_path=str(APP / "gfs_cache.npz"))
        return X, times, f"Pronóstico GFS actual en tiempo real (Open-Meteo · {horas} h)", "actual"
    except Exception:
        if test_npz.exists():
            te = np.load(test_npz)
            tt = te["times"].astype(str)
            i0 = int(np.searchsorted(tt, hora_invierno))
            return te["X"][max(i0 - 2, 0):i0 + 48], tt[max(i0 - 2, 0):i0 + 48], "Modo sin conexión · Episodio estación seca (julio)", "invierno"
        X, times = gfs_desde_json(demo_json)
        return X, times, "Modo sin conexión · Pronóstico guardado", "demo"


def construir_paquete_interactivo(X, times, static, modelo, fuente_label, modo_efectivo="actual"):
    """Corre el ensamble sobre (X, times) y devuelve el diccionario JSON compacto con toda la grilla 48x70x35."""
    Y = modelo.predict(X, times)  # (N, 70, 35, 4), fila 0 = sur

    i_ini = 2 if len(times) > 10 else 0
    Xp, Yp, tp = X[i_ini:], Y[i_ini:], times[i_ini:]

    T_3km = Yp[..., 1] - 273.15
    RH_3km = np.clip(Yp[..., 0], 0.0, 100.0)
    U_3km = Yp[..., 2]
    V_3km = Yp[..., 3]

    # Mapear cada celda de 3 km a su celda GFS cruda de ~27 km para comparar en cualquier punto del mapa
    ir = np.abs(static["gfs_lats"][None, :] - static["wrf_lats"][:, None]).argmin(axis=1)
    ic = np.abs(static["gfs_lons"][None, :] - static["wrf_lons"][:, None]).argmin(axis=1)
    T_gfs_grid = (Xp[..., 1] - 273.15)[:, ir][:, :, ic]

    dem = static["dem"].astype(np.float32)
    wlat = static["wrf_lats"].astype(np.float32)
    wlon = static["wrf_lons"].astype(np.float32)

    horas_lima = [_fmt_es(_lima(t), "%a %d/%m %H:00") for t in tp]
    horas_cortas = [_fmt_es(_lima(t), "%a %H:%M") for t in tp]
    horas_num = [_lima(t).hour for t in tp]

    refs = []
    for r in REFERENCIAS:
        ri = int(np.abs(wlat - r["lat"]).argmin())
        cj = int(np.abs(wlon - r["lon"]).argmin())
        refs.append({
            "nombre": r["nombre"],
            "i": ri,
            "j": cj,
            "lat": round(float(wlat[ri]), 4),
            "lon": round(float(wlon[cj]), 4),
            "alt": int(round(float(dem[ri, cj]))),
            "tmin": round(float(T_3km[:, ri, cj].min()), 1),
        })

    # Hora inicial sugerida para el mapa: la hora con mayor extensión de helada en el dominio
    k_helada_pico = int((T_3km <= 0.0).sum(axis=(1, 2)).argmax())

    return {
        "H": int(len(tp)),
        "NR": int(dem.shape[0]),
        "NC": int(dem.shape[1]),
        "fuente": fuente_label,
        "modo": modo_efectivo,
        "tiene_invierno": (RAIZ / "data" / "test.npz").exists(),
        "periodo": f"{_fmt_es(_lima(tp[0]), '%d/%m %H:00')} – {_fmt_es(_lima(tp[-1]), '%d/%m %H:00')} (hora local)",
        "horas_lima": horas_lima,
        "horas_cortas": horas_cortas,
        "horas_num": horas_num,
        "k_pico": k_helada_pico,
        "lats": np.round(wlat, 4).tolist(),
        "lons": np.round(wlon, 4).tolist(),
        "referencias": refs,
        "cultivos": CATALOGO_CULTIVOS,
        # Arreglos binarios cuantizados (escala 100 -> precisión 0.01; dem escala 1 -> metros enteros)
        "b64": {
            "dem": _b64_int16(dem, scale=1.0),
            "hill": _hillshade(dem),
            "t3": _b64_int16(T_3km, scale=100.0),
            "tgfs": _b64_int16(T_gfs_grid, scale=100.0),
            "rh": _b64_int16(RH_3km, scale=10.0),
            "u": _b64_int16(U_3km, scale=100.0),
            "v": _b64_int16(V_3km, scale=100.0),
        },
    }
