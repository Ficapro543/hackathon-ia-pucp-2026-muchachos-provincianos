"""Punto de entrada para despliegue gratuito con link público en Streamlit Community Cloud o Hugging Face Spaces.

Ejecución local alternativa con Streamlit:
    streamlit run streamlit_app.py

Despliegue en Streamlit Community Cloud (share.streamlit.io):
  1. Conectar el repositorio de GitHub y elegir `streamlit_app.py`.
  2. En Settings -> Secrets agregar `STATIC_NPZ_B64 = "..."` (base64 de data/static.npz, 10 KB,
     para no subir data de la competencia al repositorio público). Si no está configurado,
     la interfaz ofrece subir `static.npz` en un clic.
"""
import base64
import io
import os
import sys
from pathlib import Path

import numpy as np
import streamlit as st
import streamlit.components.v1 as components

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "app"))
sys.path.insert(0, str(RAIZ / "train"))

from ensamble import cargar_ensamble                                     # noqa: E402
from motor_parcela import cargar_escenario_gfs, construir_paquete_interactivo  # noqa: E402
from vista_parcela import render_aplicativo_html                         # noqa: E402

st.set_page_config(
    page_title="AgroHelada Andes · Pronóstico 3 km por Parcela",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Limpiar márgenes superiores de Streamlit para que el aplicativo luzca limpio y editorial
st.markdown(
    """
    <style>
      .block-container { padding-top: 0.8rem !important; padding-bottom: 0rem !important; max-width: 1340px !important; }
      header[data-testid="stHeader"] { background: transparent; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _obtener_bytes_static():
    ruta_local = RAIZ / "data" / "static.npz"
    if ruta_local.exists():
        return ruta_local.read_bytes()
    if "STATIC_NPZ_B64" in os.environ:
        return base64.b64decode(os.environ["STATIC_NPZ_B64"])
    try:
        if "STATIC_NPZ_B64" in st.secrets:
            return base64.b64decode(st.secrets["STATIC_NPZ_B64"])
    except Exception:
        pass
    return None


@st.cache_resource(show_spinner="Cargando ensamble de downscaling a 3 km (models/ensamble.json)…")
def _cargar_modelo_cache(static_bytes):
    static = dict(np.load(io.BytesIO(static_bytes)))
    modelo = cargar_ensamble(RAIZ / "models", static)
    return static, modelo


@st.cache_data(ttl=1800, show_spinner="Descargando GFS y proyectando las 2 450 parcelas a 3 km…")
def _ejecutar_escenario_cache(modo, static_bytes, test_bytes=None):
    static, modelo = _cargar_modelo_cache(static_bytes)
    X, times, fuente, modo_ef = cargar_escenario_gfs(modo=modo, horas=48, test_bytes=test_bytes)
    return construir_paquete_interactivo(X, times, static, modelo, fuente, modo_ef)


raw_static = _obtener_bytes_static()
if raw_static is None:
    st.subheader("AgroHelada Andes · Configuración inicial")
    st.write("Sube `static.npz` (10 KB, relieve de la competencia) para iniciar el aplicativo en la nube:")
    up = st.file_uploader("Archivo static.npz", type=["npz"])
    if up is None:
        st.stop()
    raw_static = up.getvalue()

opciones = {
    "Pronóstico GFS actual en vivo (Open-Meteo · 48 h)": "actual",
    "Episodio de helada en estación seca (28-30 jul 2024 · GFS)": "invierno",
}
opciones["Pronóstico guardado sin conexión (demo)"] = "demo"

col1, col2 = st.columns([2.2, 1.3])
with col1:
    eleccion = st.selectbox("Fuente meteorológica GFS de entrada:", list(opciones.keys()), label_visibility="collapsed")
modo_sel = opciones[eleccion]

test_bytes = None
if modo_sel == "invierno":
    with col2:
        up_test = st.file_uploader("Opcional: sube test.npz (Kaggle) para usar el GFS oficial de la competencia",
                                   type=["npz"], key="test_npz")
    if up_test is not None:
        test_bytes = up_test.getvalue()

pkg = _ejecutar_escenario_cache(modo_sel, raw_static, test_bytes)
html_app = render_aplicativo_html(pkg, modo_estatico=True)
components.html(html_app, height=1680, scrolling=True)
