# AgroHelada Andes · Muchachos Provincianos (Hackathon IA PUCP 2026)

**Pronóstico a 3 km de heladas, humedad y viento para el Callejón de Huaylas y la Cordillera Blanca.** Convierte el pronóstico global GFS (~27 km) en mapas de alta resolución con nuestro modelo de downscaling y los traduce en decisiones por piso ecológico: **qué cultivos están en riesgo y cuántos km²** (maíz, papa, haba, quinua, oca), **alertas para crías de alpaca en la puna**, qué hacer en cada localidad, horas aptas para fumigar y un mensaje listo para WhatsApp **en castellano y en quechua**, para agricultores, pastores y agencias agrarias.

> **▶ Pruébalo en línea (sin instalar nada):** [agrohelada-andes.streamlit.app](https://agrohelada-andes.streamlit.app) · sube el `static.npz` de la pestaña Data de Kaggle (y, si quieres, `test.npz`) y el modelo corre en vivo sobre el GFS de hoy o sobre la helada del 28-30 de julio de 2024.

- **Equipo:** Muchachos Provincianos (Cusco)
- **Integrantes:**
  - Rayneld Fidel Castro Pari (líder) · UNSAAC
  - Natan Mamani Flores · UNSAAC
  - Gianella Alexandra Ramos Ticahuanca · Universidad Andina del Cusco
- **Kaggle:** competencia `hackathon-ia-pucp-2026`, equipo *Muchachos Provincianos*
- **Reporte del producto:** [`REPORTE_PRODUCTO.md`](REPORTE_PRODUCTO.md)
- **Video pitch:** [youtu.be/0BCVUn06zVo](https://youtu.be/0BCVUn06zVo)
- **Aplicativo desplegado:** [agrohelada-andes.streamlit.app](https://agrohelada-andes.streamlit.app) (Streamlit Community Cloud)

## Estructura

```text
├── train/
│   ├── entrenamiento.ipynb   ← notebook reproducible: data oficial -> validación -> pesos -> submission.csv
│   ├── modelo_core.py        ← regresión en espacio de EOFs (ridge lineal y kernel RBF), solo numpy
│   ├── modelo_cnn.py         ← CNN propia: encoder GFS + U-Net a 3 km con relieve
│   ├── ensamble.py           ← carga el modelo final desde models/ (lo usan notebook y producto)
│   ├── pesos.py              ← pesos partidos en trozos < 3.5 MB
│   └── starter_notebook.ipynb (plantilla oficial)
├── models/                   ← pesos del modelo final + ensamble.json (los mismos de la submission)
├── app/
│   ├── app.py                ← APLICATIVO INTERACTIVO POR PARCELA: mapa vivo de 2 450 celdas (3 km), slider 48 h y cálculo S/
│   ├── motor_parcela.py      ← motor de inferencia 3 km (48x70x35) y catálogo fenológico/económico por cultivo
│   ├── vista_parcela.py      ← interfaz web interactiva en Canvas (GPS, etapas del cultivo, pérdida evitable S/, WhatsApp/voz)
│   ├── boletin.py            ← generador de boletín regional HTML + mensajes WhatsApp (castellano y quechua)
│   ├── interfaz.py           ← vista del boletín regional
│   ├── decisiones.py         ← reglas por cultivo y piso ecológico, alertas de alpacas, mensaje en quechua
│   ├── gfs_forecast.py       ← descarga GFS de Open-Meteo (plantilla oficial)
│   └── ejemplo_producto.py   ← ejemplo de la plantilla
├── streamlit_app.py          ← punto de entrada para despliegue gratuito en Streamlit Cloud / Hugging Face
├── data/                     ← aquí va la data de Kaggle (no se sube)
└── REPORTE_PRODUCTO.md
```

## Ejecutar el producto en local (3 pasos)

```bash
# 1. Instalar (Python 3.10+)
pip install -r requirements.txt

# 2. Copiar static.npz de Kaggle (pestaña Data) a data/static.npz
#    (solo se necesita ese archivo para el producto; pesa 10 KB)

# 3A. Ejecutar el APLICATIVO INTERACTIVO POR PARCELA (mapa vivo de las 2 450 celdas a 3 km + slider 48 h + S/)
python app/app.py
#     -> abre http://127.0.0.1:8000 (o iniciar en episodio de helada seca: python app/app.py --modo invierno)
#     -> o con Streamlit (y desplegable en share.streamlit.io): streamlit run streamlit_app.py

# 3B. Generar también el boletín regional de las próximas 48 h (HTML + WhatsApp en castellano y quechua)
python app/boletin.py
#    -> app/salidas/boletin.html  y  app/salidas/mensaje_whatsapp.txt
#    Sin conexión (demo con un GFS guardado): python app/boletin.py --json app/demo/gfs_openmeteo_2026-12-08.json
#    Demo de temporada seca (heladas) con el GFS oficial de test.npz (copiar test.npz a data/):
#        python app/boletin.py --demo-invierno 2024072812
#    Aplicativo web interactivo en vivo (cambia entre GFS actual, helada de invierno y demo desde el navegador):
#        python app/boletin.py --servir --puerto 8000
#    Fechas pasadas: python app/boletin.py --desde 2026-07-10 --hasta 2026-07-11
```

## Reproducir el entrenamiento y la submission

```bash
kaggle competitions download -c hackathon-ia-pucp-2026 && unzip hackathon-ia-pucp-2026.zip -d data/
jupyter nbconvert --to notebook --execute train/entrenamiento.ipynb   # o abrirlo y "Run all"
```
El notebook valida con corte temporal (train ≤ 15 jun, val 16–30 jun), elige los pesos del ensamble, reentrena con todo el train, guarda `models/` y escribe `submission.csv`. Solo usa la data oficial.

## Modelo (resumen)

| Componente | Descripción |
|---|---|
| Entrada | Ventana GFS [t-2, t-1, t, t+1] (17×13×4), relieve (DEM, pendientes, relieve local), hora del día |
| `eof_lin` | PCA del input (200 comp.) → ridge → 300 EOFs de la anomalía WRF respecto de la climatología horaria |
| `eof_rbf` | Igual con kernel ridge RBF (no lineal) |
| `cnn_*` | Encoder 27 km → `grid_sample` a 3 km → U-Net con relieve; pérdida ≈ métrica (RMSE normalizado por variable) |
| Ensamble | Promedio ponderado; pesos elegidos en la validación temporal (`models/ensamble.json`) |

**Resultados:** validación temporal (16–30 jun) **0.389** (climatología = 0) · leaderboard público de Kaggle **0.4965**.
El ensamble final (`models/ensamble.json`) = 0.2 `eof_lin` + 0.1 `eof_rbf` + 0.7 × promedio de 15 CNN. La submission final se generó cargando exactamente estos pesos con `train/ensamble.py`, el mismo código que usa el producto.

## Créditos de la data
Carhuancho, C., Villanueva, E., Yarlequé, C., Principe, R. E., & Castromonte, M. (2025). *Generating high-resolution climate data in the Andes using artificial intelligence: A lightweight alternative to the WRF model.* Artificial Intelligence in Geosciences, 6, 100143. Data de la competencia solo para uso académico (CC BY-NC-SA 4.0); no se redistribuye en este repositorio.

Licencia del código: MIT.
