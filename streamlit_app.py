"""AgroHelada Andes en Streamlit Community Cloud (link público) o en local.

Local:  streamlit run streamlit_app.py   (si data/static.npz existe, entra directo)
Nube:   share.streamlit.io -> este repositorio -> streamlit_app.py

La data de la competencia NO está en el repositorio ni en la nube: quien abre la app sube
`static.npz` (obligatorio, 10 KB) y, si quiere, `test.npz` (opcional) desde la pestaña Data
de Kaggle. Los archivos viven solo en la sesión del navegador de esa persona.
"""
import io
import sys
from pathlib import Path

import numpy as np
import streamlit as st
import streamlit.components.v1 as components

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "app"))
sys.path.insert(0, str(RAIZ / "train"))

from ensamble import cargar_ensamble  # noqa: E402
from motor_parcela import cargar_escenario_gfs, construir_paquete_interactivo  # noqa: E402
from vista_parcela import render_aplicativo_html  # noqa: E402
from boletin import generar_boletin  # noqa: E402

KAGGLE_DATA = "https://www.kaggle.com/competitions/hackathon-ia-pucp-2026/data"
REPO = "https://github.com/Ficapro543/hackathon-ia-pucp-2026-muchachos-provincianos"

st.set_page_config(
    page_title="AgroHelada Andes · Pronóstico 3 km por Parcela",
    page_icon="❄️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
.block-container { padding-top: 3.2rem !important; padding-bottom: 0rem !important; max-width: 1340px !important; }
header[data-testid="stHeader"] { background: transparent; pointer-events: none; }
header[data-testid="stHeader"] [data-testid="stToolbar"] { pointer-events: auto; }
.ah-hero {
  background: linear-gradient(135deg, #0b2a4a 0%, #13507d 55%, #2c7fb8 100%);
  color: #fff; border-radius: 18px; padding: 34px 38px 28px; margin: 6px 0 22px;
  box-shadow: 0 10px 30px rgba(11, 42, 74, .25);
}
.ah-hero h1 { color: #fff; font-size: 2.1rem; margin: 0 0 6px; line-height: 1.15; }
.ah-hero p { color: #dbeafe; font-size: 1.05rem; margin: 0; max-width: 820px; }
.ah-chips { margin-top: 16px; }
.ah-chip { display: inline-block; background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.25);
  color: #fff; border-radius: 999px; padding: 4px 12px; margin: 4px 6px 0 0; font-size: .85rem; }
.ah-card { border: 1px solid #e2e8f0; border-radius: 14px; padding: 18px 20px 6px; background: #fff; min-height: 158px; }
.ah-card h3 { margin: 0 0 4px; font-size: 1.1rem; color: #0b2a4a; }
.ah-card p { color: #475569; font-size: .93rem; margin: 0 0 10px; }
.ah-tag { display: inline-block; font-size: .72rem; font-weight: 600; border-radius: 6px; padding: 2px 8px; margin-left: 6px; vertical-align: middle; }
.ah-req { background: #fee2e2; color: #991b1b; }
.ah-opt { background: #e0f2fe; color: #075985; }
.ah-note { color: #64748b; font-size: .85rem; margin-top: 14px; }
.ah-bar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; color: #334155; font-size: .9rem; margin: 2px 0 8px; }
.ah-ok { background: #dcfce7; color: #166534; border-radius: 999px; padding: 3px 10px; font-size: .8rem; }
</style>
""",
    unsafe_allow_html=True,
)


def _validar(raw, claves):
    try:
        d = np.load(io.BytesIO(raw))
        return all(k in d.files for k in claves)
    except Exception:
        return False


@st.cache_resource(show_spinner="Cargando el ensamble de downscaling a 3 km…")
def _cargar_modelo_cache(static_bytes):
    static = dict(np.load(io.BytesIO(static_bytes)))
    modelo = cargar_ensamble(RAIZ / "models", static)
    return static, modelo


@st.cache_data(ttl=1800, show_spinner="Descargando el GFS y proyectando las 2 450 parcelas a 3 km…")
def _escenario(modo, static_bytes, test_bytes=None):
    return cargar_escenario_gfs(modo=modo, horas=48, test_bytes=test_bytes)


@st.cache_data(ttl=1800, show_spinner="Corriendo el modelo sobre las 2 450 parcelas…")
def _ejecutar_escenario_cache(modo, static_bytes, test_bytes=None):
    static, modelo = _cargar_modelo_cache(static_bytes)
    X, times, fuente, modo_ef = _escenario(modo, static_bytes, test_bytes)
    return construir_paquete_interactivo(X, times, static, modelo, fuente, modo_ef)


@st.cache_data(ttl=1800, show_spinner="Armando el boletín regional (cultivos, alpacas, quechua)…")
def _boletin_cache(modo, static_bytes, test_bytes=None):
    static, modelo = _cargar_modelo_cache(static_bytes)
    X, times, fuente, modo_ef = _escenario(modo, static_bytes, test_bytes)
    html, msg_es, msg_qu = generar_boletin(X, times, static, modelo, fuente, escenario_activo=modo_ef)
    return html, msg_es, msg_qu

ss = st.session_state
ss.setdefault("static_bytes", None)
ss.setdefault("test_bytes", None)

# En local, si la data ya está en data/, se usa directamente.
if ss.static_bytes is None and (RAIZ / "data" / "static.npz").exists():
    ss.static_bytes = (RAIZ / "data" / "static.npz").read_bytes()
    if ss.test_bytes is None and (RAIZ / "data" / "test.npz").exists():
        ss.test_bytes = (RAIZ / "data" / "test.npz").read_bytes()

# ---------------------------------------------------------------- Pantalla de bienvenida
if ss.static_bytes is None:
    st.markdown(
        """
<div class="ah-hero">
  <h1>❄️ AgroHelada Andes</h1>
  <p>Pronóstico de heladas, humedad y viento <b>a 3 km</b> para el Callejón de Huaylas y la Cordillera Blanca.
  Nuestro modelo convierte el GFS global (~27 km) en 2 450 parcelas y te dice qué cultivo está en riesgo,
  dónde y qué hacer.</p>
  <div class="ah-chips">
    <span class="ah-chip">🌡️ Mínimas por parcela · 48 h</span>
    <span class="ah-chip">🥔 Riesgo por cultivo y piso ecológico</span>
    <span class="ah-chip">🦙 Alertas para alpacas</span>
    <span class="ah-chip">💬 WhatsApp en castellano y quechua</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )
    st.markdown("#### Para empezar, sube los archivos de la competencia")
    st.markdown(
        f"Los descargas de la pestaña **Data** de la competencia en Kaggle: [{KAGGLE_DATA}]({KAGGLE_DATA}). "
        "No los publicamos porque la data pertenece a la competencia."
    )

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown(
            '<div class="ah-card"><h3>1 · static.npz <span class="ah-tag ah-req">obligatorio</span></h3>'
            "<p>Relieve y grillas de 3 km y 27 km (10 KB). Con él, el modelo ubica cada parcela en la montaña.</p></div>",
            unsafe_allow_html=True,
        )
        up_static = st.file_uploader("static.npz", type=["npz"], key="up_static", label_visibility="collapsed")
    with c2:
        st.markdown(
            '<div class="ah-card"><h3>2 · test.npz <span class="ah-tag ah-opt">opcional</span></h3>'
            "<p>GFS oficial de julio de 2024 (1.4 MB). Activa el episodio de helada del 28 al 30 de julio con los mismos "
            "datos de la competencia. Sin él, ese episodio usa el GFS público de Open-Meteo.</p></div>",
            unsafe_allow_html=True,
        )
        up_test = st.file_uploader("test.npz", type=["npz"], key="up_test", label_visibility="collapsed")

    static_ok = up_static is not None and _validar(up_static.getvalue(), ["dem", "wrf_lats", "wrf_lons"])
    test_ok = up_test is not None and _validar(up_test.getvalue(), ["X", "times"])
    if up_static is not None and not static_ok:
        st.error("Ese archivo no parece el static.npz de la competencia (debe contener el relieve `dem`).")
    if up_test is not None and not test_ok:
        st.error("Ese archivo no parece el test.npz de la competencia (debe contener `X` y `times`).")

    st.write("")
    _, cb, _ = st.columns([1, 1.2, 1])
    with cb:
        if st.button("Abrir el aplicativo →", type="primary", use_container_width=True, disabled=not static_ok):
            ss.static_bytes = up_static.getvalue()
            ss.test_bytes = up_test.getvalue() if test_ok else None
            st.rerun()
    st.markdown(
        f'<p class="ah-note" style="text-align:center">Los archivos se quedan solo en tu sesión: no se guardan ni se '
        f'comparten. Código y modelo: <a href="{REPO}">{REPO}</a> · Muchachos Provincianos · Hackathon IA PUCP 2026</p>',
        unsafe_allow_html=True,
    )
    st.stop()

# ---------------------------------------------------------------- Aplicativo
opciones = {
    "Pronóstico GFS actual en vivo (Open-Meteo · 48 h)": "actual",
    "Episodio de helada en estación seca (28-30 jul 2024)": "invierno",
    "Pronóstico guardado sin conexión (8 dic 2026)": "demo",
}

col1, col2 = st.columns([2.2, 1.3])
with col1:
    eleccion = st.selectbox("Fuente meteorológica GFS de entrada:", list(opciones.keys()), label_visibility="collapsed")
    modo_sel = opciones[eleccion]
with col2:
    chips = '<span class="ah-ok">✓ static.npz</span>'
    chips += ' <span class="ah-ok">✓ test.npz</span>' if ss.test_bytes else ""
    st.markdown(f'<div class="ah-bar">{chips}</div>', unsafe_allow_html=True)
    if modo_sel == "invierno" and ss.test_bytes is None:
        up_t = st.file_uploader("Sube test.npz para usar el GFS oficial de la competencia", type=["npz"], key="test_tarde")
        if up_t is not None and _validar(up_t.getvalue(), ["X", "times"]):
            ss.test_bytes = up_t.getvalue()
            st.rerun()

test_sel = ss.test_bytes if modo_sel == "invierno" else None
tab_parcela, tab_boletin = st.tabs(["🗺️ Mi parcela (mapa interactivo 3 km)", "📋 Boletín regional (cultivos, alpacas, quechua)"])
with tab_parcela:
    pkg = _ejecutar_escenario_cache(modo_sel, ss.static_bytes, test_sel)
    components.html(render_aplicativo_html(pkg, modo_estatico=True), height=1680, scrolling=True)
with tab_boletin:
    html_b, msg_es, msg_qu = _boletin_cache(modo_sel, ss.static_bytes, test_sel)
    components.html(html_b, height=1900, scrolling=True)
    c_es, c_qu = st.columns(2)
    with c_es:
        st.download_button("⬇️ Mensaje WhatsApp (castellano)", msg_es, file_name="mensaje_whatsapp.txt", use_container_width=True)
    with c_qu:
        st.download_button("⬇️ Mensaje WhatsApp (quechua)", msg_qu, file_name="mensaje_quechua.txt", use_container_width=True)
