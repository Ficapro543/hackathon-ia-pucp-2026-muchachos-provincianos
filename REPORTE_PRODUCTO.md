# Reporte del producto · Muchachos Provincianos

**Integrantes:** Rayneld Fidel Castro Pari (líder, UNSAAC), Natan Mamani Flores (UNSAAC), Gianella Alexandra Ramos Ticahuanca (Universidad Andina del Cusco)
**Producto:** AgroHelada Andes — se ejecuta en local, ver [README](README.md) (`python app/boletin.py`)
**Video pitch:** [youtu.be/0BCVUn06zVo](https://youtu.be/0BCVUn06zVo)

**Aplicativo en línea:** [agrohelada-andes.streamlit.app](https://agrohelada-andes.streamlit.app)

---

## 1. ¿Qué modelo o arquitectura usaron?

Un **ensamble de tres familias de modelos propios**, entrenados solo con la data oficial:

1. **`eof_lin` – regresión en espacio de EOFs.** Tomamos la ventana del GFS [t-2, t-1, t, t+1] (17×13×4 por hora), la estandarizamos y la comprimimos con PCA (200 componentes). El target es la **anomalía del WRF respecto de su climatología horaria**, comprimida en 300 EOFs (patrones espaciales a 3 km). Un ridge conecta ambos espacios. Es rápido, estable y capta bien la temperatura.
2. **`eof_rbf` – kernel ridge RBF** sobre las mismas EOFs (no lineal), mejor en humedad y viento.
3. **`cnn_*` – CNN de downscaling propia.** Un encoder convolucional procesa el GFS a 27 km; con `grid_sample` lo proyectamos a las coordenadas exactas de la grilla de 3 km; ahí una U-Net combina esas features con el GFS interpolado, el **relieve** (DEM, pendientes N-S y E-O, relieve local = DEM − DEM suavizado), latitud/longitud, un mapa estático aprendido y la hora del día. Predice la anomalía normalizada; la pérdida es el promedio del RMSE por variable normalizado (≈ la métrica de Kaggle). Promediamos 15 CNN: 6 entrenadas normalmente y 9 con SWA (promedio de los pesos de las últimas épocas), con anchos 48, 64 y 96 canales.

Los pesos del ensamble se eligieron en una **validación temporal honesta**: entrenamos hasta el 15 de junio y validamos del 16 al 30 de junio, solo en las horas que evalúa Kaggle (00, 03, …, 21 UTC). Nunca usamos split aleatorio (horas consecutivas son casi idénticas). Después reentrenamos todo con el train completo.

| | |
|---|---|
| Arquitectura | Ensamble: ridge EOF lineal + kernel ridge RBF + CNN (encoder 27 km → U-Net 3 km con relieve) |
| Parámetros / tamaño de los pesos | 15 CNN de 0.6–2.1 M parámetros (2.7–5.7 MB c/u en fp16) + 2 modelos EOF (≈ 8 MB c/u); 64 MB en total |
| Score en el leaderboard público | 0.4965 (público, 30 % del test) |
| Score en tu validación local | 0.389 (climatología = 0; ridge lineal 0.327, RBF 0.334, 1 CNN 0.335, promedio de 12 CNN 0.378) |
| Tiempo de inferencia (24 horas de pronóstico) y hardware | ≈ 5 s en CPU sin GPU (1.6 s de carga + 3.5 s de inferencia de 26 horas, 2 núcleos) |

## 2. ¿Para quién es y qué problema le resuelve?

**Usuario:** pequeños agricultores y técnicos de las agencias agrarias, municipalidades y juntas de usuarios de riego del **Callejón de Huaylas y el Callejón de Conchucos (Áncash)**: papa, maíz, quinua, haba, alfalfa, ganado y cuyes entre 2 500 y 4 000 m.

**Problema:** las heladas destruyen cultivos y matan animales, y su ocurrencia depende muchísimo de la altitud y del relieve: dos chacras a 5 km pueden estar a 6 °C de diferencia. Las apps de clima usan el GFS a ~27 km, donde una sola celda mezcla el valle de Huaraz (3 050 m) con glaciares a 6 000 m, así que **no sirven para decidir a nivel de comunidad**. El WRF a 3 km sí lo resuelve, pero cuesta horas de supercomputadora por corrida.

**Qué decide distinto:** con el boletín sabe *esta noche, en su localidad*, si habrá helada y a qué hora será la mínima, y puede regar por la tarde, cubrir almácigos, encerrar y abrigar a los animales o adelantar la cosecha. También sabe qué horas tienen poco viento y humedad adecuada para fumigar sin que el producto se vaya con el viento.

## 3. ¿Cuál es la propuesta de valor del producto?

**Un pronóstico de heladas y viento a 3 km para cada localidad del Callejón de Huaylas, en segundos y en una laptop, entregado como un mensaje de WhatsApp que se entiende sin saber de meteorología.** Logra con nuestro modelo una resolución ~80 veces más fina en área que el GFS, sin el costo de correr el WRF.

## 4. ¿Por qué tu producto es diferente a algo usual?

- **Decisión por piso ecológico y por cultivo, no un mapa de temperatura:** cruza la T mínima a 3 km con el relieve y con los umbrales de daño de cada cultivo andino (maíz, papa, haba, quinua, oca/olluco) para decir **cuántos km² de cada cultivo están en riesgo** y qué hacer. Corrige por helada radiativa: la hoja queda ~2 °C más fría que el aire a 2 m que predice el modelo.
- **Pastores de la puna:** alerta específica para crías de alpaca, combinando frío y viento, que el modelo resuelve a 3 km.
- **En quechua:** el mensaje sale también en quechua de Áncash, listo para la radio comunal o el grupo de WhatsApp (traducción referencial, a validar con hablantes).

- **Resolución de valle, no de región:** usa el relieve real a 3 km; distingue el fondo del valle, las laderas y las punas.
- **Lenguaje de decisión, no de mapa:** en vez de un mapa de colores entrega *riesgo de helada por localidad* (sin riesgo / bajo / moderado / alto), la hora de la mínima y las horas aptas para fumigar.
- **Canal que ya usan:** el mensaje sale listo para reenviar por WhatsApp en grupos de comunidades y asociaciones de productores.
- **Liviano:** corre en local, sin GPU, y se refresca 4 veces al día con cada corrida del GFS.

## 5. ¿Cómo usa el producto la salida de tu modelo?

1. `app/gfs_forecast.py` descarga el **GFS actual de Open-Meteo** (grilla 17×13, 2 h pasadas + 48 h de pronóstico) y lo guarda en caché.
2. `train/ensamble.py` carga **exactamente los mismos pesos de la submission** (`models/ensamble.json`) y genera mapas horarios de 70×35 celdas de 3 km de RH, T, U y V.
3. **Aplicativo interactivo por parcela (`app/app.py` / `streamlit_app.py`) y boletín regional (`app/boletin.py`):**
   - permite hacer clic en **cualquiera de las 2 450 parcelas de 3×3 km** (o usar GPS / coordenadas), deslizar hora por hora las 48 h sobre el relieve, elegir el cultivo y su **etapa fenológica** (p. ej. floración vs. vegetativo) y estimar el enfriamiento radiativo foliar (usando T, RH y viento del modelo) junto con la **pérdida económica evitable en S/**;
   - ubica además 19 comunidades y zonas altoandinas de referencia, calcula los km² regionales en riesgo por cultivo (`app/decisiones.py`), emite alertas para crías de alpaca (frío + viento) y ventanas aptas para fumigar (viento < 3 m/s, T 8–25 °C, RH 40–90 %, de día);
   - compara explícitamente el **GFS global (~27 km) frente al pronóstico a 3 km** en el mapa vivo y en las curvas horarias, y entrega avisos listos para WhatsApp y lectura por voz tanto en **castellano** como en **quechua de Áncash**.

## 6. Limitaciones y próximos pasos

- **Entrenamos con feb–jun (época de lluvias y transición) y el test es jul–ago (época seca, con las heladas más fuertes):** el modelo puede subestimar las mínimas extremas de la estación seca. Con más años de WRF esto mejora.
- **El viento (U, V) es la variable más difícil** (skill ~0.2–0.3 sobre la climatología): lo usamos solo como criterio de "apto para fumigar", no como alerta.
- **La helada se estima con la temperatura a 2 m de la celda de 3 km**; las heladas radiativas en fondos de quebrada pueden ser más intensas que el promedio de la celda.
- **Próximos pasos:** validar con estaciones del SENAMHI en el Callejón de Huaylas; envío automático por WhatsApp/SMS a una lista de suscriptores; umbrales por cultivo (papa −2 °C, maíz 0 °C, quinua en floración −1 °C); alertas para andinistas en los nevados (viento y frío en campamentos).
