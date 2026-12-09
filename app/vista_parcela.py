"""Interfaz web interactiva del aplicativo por parcela AgroHelada Andes (2 450 celdas a 3 km).

Estética editorial limpia y sobria: sin bordes en celdas ni tarjetas, paleta natural andina,
tipografía clara sin mayúsculas forzadas ni clichés visuales, mapa topográfico interactivo en Canvas
con deslizador horario de 48 h, etapas fenológicas, cálculo de pérdida evitable en S/ y aviso en
castellano y quechua de Áncash.
"""
import html as html_lib
import json


def render_aplicativo_html(paquete_inicial, modo_estatico=False):
    """Genera el HTML5 completo del aplicativo interactivo por parcela."""
    payload_json = json.dumps(paquete_inicial, ensure_ascii=False)
    modo_actual = paquete_inicial.get("modo", "actual")
    tiene_inv = paquete_inicial.get("tiene_invierno", False)

    controles_fuente = ""
    if not modo_estatico:
        btn_inv = (
            f"<button type='button' class='fuente-btn {'activo' if modo_actual == 'invierno' else ''}' "
            f"data-escenario='invierno'>Episodio de helada (julio)</button>"
            if tiene_inv else ""
        )
        controles_fuente = f"""
        <div class="fuente-switch" role="group" aria-label="Cambiar escenario meteorológico">
          <button type="button" class="fuente-btn {'activo' if modo_actual == 'actual' else ''}" data-escenario="actual">Pronóstico actual (Open-Meteo)</button>
          {btn_inv}
          <button type="button" class="fuente-btn {'activo' if modo_actual == 'demo' else ''}" data-escenario="demo">Archivo local</button>
        </div>"""

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgroHelada Andes · Consulta Agrometeorológica por Parcela (3 km)</title>
<style>
:root {{
  --brand-color: #1f5245;
  --canvas: #f4f3ee;
  --surface: #ffffff;
  --tint: #eae8e0;
  --tint-soft: #f8f7f3;
  --ink: #1d2420;
  --muted: #5a635e;
  --accent: #1f5245;
  --accent-hover: #163c32;
  --wa: #215e3b;
  --wa-hover: #17462b;
  --alert: #992626;
  --alert-bg: #faeaea;
  --warn: #a84b14;
  --warn-bg: #fcf0e6;
  --ok: #215738;
  --ok-bg: #e8f3ec;
  --radius: 10px;
  color-scheme: light;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", Arial, sans-serif;
  font-size: 15px;
  line-height: 1.5;
  background: var(--canvas);
  color: var(--ink);
  accent-color: var(--brand-color);
  -webkit-font-smoothing: antialiased;
}}

/* Fallback progresivo para navegadores sin accent-color */
@supports not (accent-color: var(--brand-color)) {{
  input[type="range"] {{
    -webkit-appearance: none;
    appearance: none;
    background: transparent;
  }}
  input[type="range"]::-webkit-slider-runnable-track {{
    inline-size: 100%;
    block-size: 6px;
    background: linear-gradient(to right, var(--brand-color) var(--progress, 0%), #cfcdc4 var(--progress, 0%));
    border-radius: 3px;
  }}
  input[type="range"]::-webkit-slider-thumb {{
    -webkit-appearance: none;
    appearance: none;
    block-size: 16px;
    inline-size: 16px;
    border-radius: 50%;
    background: var(--brand-color);
    cursor: pointer;
    margin-block-start: -5px;
  }}
}}

.app-header {{
  background: var(--surface);
  padding: 1rem 1.5rem;
}}
.header-inner {{
  max-inline-size: 1280px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}}
.brand-eyebrow {{
  font-size: 0.8rem;
  color: var(--accent);
  font-weight: 600;
  margin: 0;
}}
.brand-title {{
  margin: 0.1rem 0 0;
  font-size: clamp(1.25rem, 2vw, 1.55rem);
  font-weight: 650;
  letter-spacing: -0.02em;
}}
.fuente-switch {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  background: var(--canvas);
  padding: 0.3rem;
  border-radius: 8px;
}}
.fuente-btn {{
  border: none;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-size: 0.84rem;
  font-weight: 550;
  padding: 0.42rem 0.85rem;
  border-radius: 6px;
  cursor: pointer;
  min-block-size: 34px;
}}
.fuente-btn:hover {{ color: var(--ink); }}
.fuente-btn.activo {{
  background: var(--surface);
  color: var(--ink);
  font-weight: 600;
}}

.shell {{
  max-inline-size: 1280px;
  margin: 0 auto;
  padding: 1.25rem 1.25rem 3rem;
}}
.meta-bar {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  margin-block-end: 1rem;
  font-size: 0.88rem;
  color: var(--muted);
}}

/* Grilla principal de trabajo: Mapa vivo (izq) + Configurador y diagnóstico de parcela (der) */
.workspace {{
  display: grid;
  grid-template-columns: minmax(340px, 1.05fr) minmax(360px, 1.25fr);
  gap: 1.25rem;
  align-items: start;
}}
@media (max-width: 980px) {{
  .workspace {{ grid-template-columns: 1fr; }}
}}

.panel {{
  background: var(--surface);
  border-radius: var(--radius);
  padding: 1.35rem 1.4rem;
}}
.panel + .panel {{
  margin-block-start: 1.25rem;
}}
.panel-title {{
  margin: 0 0 0.25rem;
  font-size: 1.1rem;
  font-weight: 650;
  letter-spacing: -0.01em;
}}
.panel-sub {{
  margin: 0 0 1rem;
  font-size: 0.88rem;
  color: var(--muted);
}}

/* Selector de capas del mapa sin bordes */
.layer-bar {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  background: var(--canvas);
  padding: 0.3rem;
  border-radius: 8px;
  margin-block-end: 0.9rem;
}}
.layer-btn {{
  flex: 1 1 auto;
  border: none;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-size: 0.82rem;
  font-weight: 550;
  padding: 0.4rem 0.65rem;
  border-radius: 6px;
  cursor: pointer;
  min-block-size: 34px;
  white-space: nowrap;
}}
.layer-btn.activo {{
  background: var(--surface);
  color: var(--accent);
  font-weight: 650;
}}

/* Contenedor del Canvas de 2 450 celdas */
.canvas-stage {{
  position: relative;
  background: var(--tint-soft);
  border-radius: 8px;
  padding: 0.65rem;
  display: flex;
  flex-direction: column;
  align-items: center;
}}
#map-canvas {{
  inline-size: 100%;
  max-inline-size: 420px;
  aspect-ratio: 35 / 70;
  block-size: auto;
  border-radius: 6px;
  cursor: crosshair;
  display: block;
}}
.hover-readout {{
  inline-size: 100%;
  max-inline-size: 420px;
  min-block-size: 1.5rem;
  margin-block-start: 0.5rem;
  font-size: 0.81rem;
  color: var(--muted);
  display: flex;
  justify-content: space-between;
  font-variant-numeric: tabular-nums;
}}
.colorbar-wrap {{
  inline-size: 100%;
  max-inline-size: 420px;
  margin-block-start: 0.45rem;
}}
.colorbar-grad {{
  block-size: 8px;
  border-radius: 4px;
  inline-size: 100%;
}}
.colorbar-labels {{
  display: flex;
  justify-content: space-between;
  font-size: 0.76rem;
  color: var(--muted);
  margin-block-start: 0.2rem;
  font-variant-numeric: tabular-nums;
}}

/* Control deslizador horario de 48 horas */
.time-box {{
  background: var(--tint-soft);
  border-radius: 8px;
  padding: 0.85rem 1rem;
  margin-block-start: 0.9rem;
}}
.time-top {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.5rem;
  margin-block-end: 0.45rem;
}}
.time-now {{
  font-size: 0.98rem;
  font-weight: 650;
  color: var(--ink);
}}
.time-hint {{
  font-size: 0.8rem;
  color: var(--muted);
}}
#time-slider {{
  inline-size: 100%;
  cursor: pointer;
  margin: 0.25rem 0 0.55rem;
}}
.time-actions {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}}

/* Buscador rápido de ubicación / GPS */
.loc-finder {{
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.5rem;
  margin-block-start: 0.9rem;
}}
.coords-row {{
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 0.5rem;
  margin-block-start: 0.5rem;
}}

/* Formularios sin bordes */
.form-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
  gap: 0.8rem;
  margin-block-end: 1rem;
}}
.field label {{
  display: block;
  font-size: 0.81rem;
  color: var(--muted);
  margin-block-end: 0.25rem;
  font-weight: 500;
}}
.field select, .field input {{
  inline-size: 100%;
  min-block-size: 38px;
  padding: 0.4rem 0.7rem;
  border: none;
  border-radius: 6px;
  background: var(--canvas);
  color: var(--ink);
  font: inherit;
  font-size: 0.91rem;
}}
.field select:focus-visible, .field input:focus-visible {{
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}}

/* Semáforo y métricas de la parcela seleccionada (sin bordes) */
.parcel-banner {{
  border-radius: 8px;
  padding: 1rem 1.15rem;
  margin-block-end: 1rem;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}}
.parcel-place {{
  margin: 0;
  font-size: 1.12rem;
  font-weight: 650;
}}
.parcel-coords {{
  margin: 0.15rem 0 0;
  font-size: 0.83rem;
  opacity: 0.88;
}}
.status-chip {{
  padding: 0.28rem 0.7rem;
  border-radius: 6px;
  font-size: 0.83rem;
  font-weight: 650;
}}

.metrics-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
  gap: 0.75rem;
  margin-block-end: 1.1rem;
}}
.metric-tile {{
  background: var(--tint-soft);
  border-radius: 8px;
  padding: 0.8rem 0.95rem;
}}
.metric-k {{
  font-size: 0.79rem;
  color: var(--muted);
  margin: 0;
}}
.metric-v {{
  font-size: 1.28rem;
  font-weight: 650;
  margin: 0.15rem 0 0.1rem;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.015em;
}}
.metric-sub {{
  font-size: 0.77rem;
  color: var(--muted);
  margin: 0;
}}

/* Plan horario de manejo */
.plan-list {{
  list-style: none;
  padding: 0;
  margin: 0.5rem 0 0;
}}
.plan-list li {{
  background: var(--tint-soft);
  border-radius: 6px;
  padding: 0.7rem 0.9rem;
  margin-block-end: 0.5rem;
  display: grid;
  grid-template-columns: 135px 1fr;
  gap: 0.75rem;
  font-size: 0.89rem;
}}
@media (max-width: 560px) {{
  .plan-list li {{ grid-template-columns: 1fr; gap: 0.2rem; }}
}}
.plan-when {{
  font-weight: 600;
  color: var(--accent);
}}

/* Leyenda del gráfico SVG */
.chart-legend {{
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  font-size: 0.8rem;
  color: var(--muted);
  margin-block-end: 0.45rem;
}}
.leg {{ display: inline-flex; align-items: center; gap: 0.35rem; }}
.leg-bar {{ inline-size: 15px; block-size: 2.5px; display: inline-block; }}

/* Botones limpios sin bordes */
.btn, .copy-button {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-inline-size: 34px;
  min-block-size: 36px;
  padding: 0.4rem 0.85rem;
  border: none;
  border-radius: 6px;
  background: var(--tint);
  color: var(--ink);
  font: inherit;
  font-size: 0.84rem;
  font-weight: 550;
  text-decoration: none;
  cursor: pointer;
  transition: background 0.15s;
}}
.btn:hover, .copy-button:hover {{ background: #dedcd2; }}
.btn-primary {{ background: var(--accent); color: #fff; }}
.btn-primary:hover {{ background: var(--accent-hover); color: #fff; }}
.btn-wa {{ background: var(--wa); color: #fff; }}
.btn-wa:hover {{ background: var(--wa-hover); color: #fff; }}

.copy {{ display: inline-flex; align-items: center; gap: 0.4rem; }}
.copy-button[data-copied] {{ background: var(--ok-bg); color: var(--ok); }}
.tip {{
  font-size: 0.79rem;
  font-weight: 600;
  color: var(--ok);
  opacity: 0;
  transition: opacity 0.15s;
}}
.copy-button[data-copied] + .tip,
.copy-button[data-failed] + .tip {{ opacity: 1; }}

/* Tabs de comunicado personalizado */
.tablist {{
  display: flex;
  gap: 1.25rem;
}}
[role="tab"] {{
  position: relative;
  background: transparent;
  border: none;
  padding: 0.45rem 0.1rem;
  font: inherit;
  font-size: 0.91rem;
  font-weight: 550;
  color: var(--muted);
  cursor: pointer;
  min-block-size: 38px;
}}
[role="tab"][aria-selected="true"] {{ color: var(--accent); }}
[role="tab"][aria-selected="true"]::after {{
  content: "";
  position: absolute;
  inset: auto 0 0;
  border-block-end: 2px solid var(--accent);
}}
.panel-inner {{ padding-block-start: 0.75rem; }}
.msg-sheet {{
  background: var(--tint-soft);
  border-radius: 6px;
  padding: 0.95rem 1.1rem;
  white-space: pre-wrap;
  font-size: 0.9rem;
  line-height: 1.58;
  color: var(--ink);
}}
.actions-row {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
  margin-block-start: 0.75rem;
}}

/* Tabla regional sin bordes */
.table-wrapper {{
  overflow: auto;
  max-inline-size: 100%;
  container-type: inline-size;
}}
table {{
  inline-size: 100%;
  border-collapse: collapse;
  border: none;
  font-size: 0.87rem;
}}
th, td {{
  padding: 0.6rem 0.7rem;
  border: none;
  text-align: start;
}}
thead th {{
  background: var(--tint-soft);
  color: var(--muted);
  font-weight: 550;
  font-size: 0.8rem;
}}
tbody tr:nth-child(even) td, tbody tr:nth-child(even) th {{ background: var(--tint-soft); }}
tbody tr:hover td, tbody tr:hover th {{ background: #e8f0ec; cursor: pointer; }}
.num {{ text-align: end; font-variant-numeric: tabular-nums; white-space: nowrap; }}

.loading-toast {{
  position: fixed;
  inset-block-end: 1.2rem;
  inset-inline-end: 1.2rem;
  background: #1b2823;
  color: #fff;
  padding: 0.65rem 1rem;
  border-radius: 8px;
  font-size: 0.86rem;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s;
  z-index: 50;
}}
.loading-toast.visible {{ opacity: 1; }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ transition: none !important; animation: none !important; }}
}}
</style>
</head>
<body>
<header class="app-header">
  <div class="header-inner">
    <div>
      <p class="brand-eyebrow">Callejón de Huaylas, Conchucos y Cordillera Blanca · Grilla 3 km (2 450 parcelas)</p>
      <h1 class="brand-title">AgroHelada Andes · Decisión Agrometeorológica por Parcela</h1>
    </div>
    {controles_fuente}
  </div>
</header>

<main class="shell">
  <div class="meta-bar">
    <span id="lbl-periodo"></span>
    <span id="lbl-fuente"></span>
  </div>

  <div class="workspace">
    <!-- COLUMNA IZQUIERDA: MAPA INTERACTIVO DE 2 450 PARCELAS + SLIDER 48 H -->
    <section class="panel" aria-labelledby="h-mapa">
      <h2 class="panel-title" id="h-mapa">Mapa interactivo a 3 km (clic en cualquier parcela)</h2>
      <p class="panel-sub">Seleccione cualquier punto de las 2 450 celdas (3×3 km) o deslice la hora para explorar heladas y vientos sobre el relieve.</p>

      <div class="layer-bar" role="group" aria-label="Capa meteorológica del mapa">
        <button type="button" class="layer-btn activo" data-layer="temp">Temperatura 3 km</button>
        <button type="button" class="layer-btn" data-layer="riesgo">Riesgo en cultivo</button>
        <button type="button" class="layer-btn" data-layer="viento">Viento y flujo</button>
        <button type="button" class="layer-btn" data-layer="gfs">GFS global (27 km)</button>
      </div>

      <div class="canvas-stage">
        <canvas id="map-canvas" width="350" height="700" aria-label="Mapa agrometeorológico interactivo de 70 por 35 parcelas de 3 kilómetros"></canvas>
        <div class="colorbar-wrap">
          <div class="colorbar-grad" id="cbar-grad"></div>
          <div class="colorbar-labels" id="cbar-labels"></div>
        </div>
        <div class="hover-readout" id="hover-info">
          <span>Pase el cursor o toque cualquier celda del mapa</span>
          <span>70 × 35 celdas (22 050 km²)</span>
        </div>
      </div>

      <div class="time-box">
        <div class="time-top">
          <span class="time-now" id="lbl-hora-actual"></span>
          <span class="time-hint" id="lbl-helada-hora"></span>
        </div>
        <label for="time-slider" style="position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden">Hora del pronóstico</label>
        <input type="range" id="time-slider" min="0" max="47" value="0">
        <div class="time-actions">
          <button type="button" class="btn btn-primary" id="btn-play">Reproducir 48 h</button>
          <button type="button" class="btn" id="btn-hora-fria">Ir a madrugada más fría de mi parcela</button>
        </div>
      </div>

      <div class="loc-finder">
        <div class="field">
          <label for="sel-ref">Ir a comunidad de referencia</label>
          <select id="sel-ref"></select>
        </div>
        <div style="align-self:end">
          <button type="button" class="btn" id="btn-gps" style="min-block-size:38px">Usar mi GPS</button>
        </div>
      </div>

      <div class="coords-row">
        <div class="field">
          <label for="in-lat">Latitud (°S)</label>
          <input type="number" id="in-lat" step="0.01" min="-11.3" max="-7.2">
        </div>
        <div class="field">
          <label for="in-lon">Longitud (°O)</label>
          <input type="number" id="in-lon" step="0.01" min="-79.0" max="-76.0">
        </div>
        <div style="align-self:end">
          <button type="button" class="btn" id="btn-ir-coord" style="min-block-size:38px">Ubicar</button>
        </div>
      </div>
    </section>

    <!-- COLUMNA DERECHA: DIAGNÓSTICO AGRONÓMICO, CALCULADORA S/ Y PLAN DE ACCIÓN -->
    <div>
      <section class="panel" aria-labelledby="h-parcela">
        <h2 class="panel-title" id="h-parcela">Configuración de mi parcela y cultivo</h2>
        <p class="panel-sub">Ajuste el cultivo, su etapa fenológica actual y la extensión para estimar el riesgo foliar y la pérdida evitable.</p>

        <div class="form-grid">
          <div class="field">
            <label for="sel-cultivo">Cultivo o actividad</label>
            <select id="sel-cultivo"></select>
          </div>
          <div class="field">
            <label for="sel-etapa">Etapa fenológica</label>
            <select id="sel-etapa"></select>
          </div>
          <div class="field">
            <label for="in-cantidad" id="lbl-cantidad">Extensión (ha)</label>
            <input type="number" id="in-cantidad" min="0.1" max="500" step="0.5" value="2.0">
          </div>
        </div>

        <div class="parcel-banner" id="parcel-banner">
          <div>
            <p class="parcel-place" id="p-titulo"></p>
            <p class="parcel-coords" id="p-sub"></p>
          </div>
          <span class="status-chip" id="p-chip"></span>
        </div>

        <div class="metrics-grid">
          <div class="metric-tile">
            <p class="metric-k">Mínima aire (3 km)</p>
            <p class="metric-v" id="m-tmin"></p>
            <p class="metric-sub" id="m-tmin-hora"></p>
          </div>
          <div class="metric-tile">
            <p class="metric-k" id="m-hoja-label">Mínima estimada en hoja</p>
            <p class="metric-v" id="m-thoja"></p>
            <p class="metric-sub" id="m-umbral-ref"></p>
          </div>
          <div class="metric-tile">
            <p class="metric-k">Sesgo GFS 27 km corregido</p>
            <p class="metric-v" id="m-delta"></p>
            <p class="metric-sub" id="m-gfs-val"></p>
          </div>
          <div class="metric-tile">
            <p class="metric-k">Pérdida evitable actuando hoy</p>
            <p class="metric-v" id="m-soles"></p>
            <p class="metric-sub" id="m-soles-sub"></p>
          </div>
        </div>

        <div class="chart-legend" aria-hidden="true">
          <span class="leg"><span class="leg-bar" style="background:#1f5245"></span> Aire 3 km</span>
          <span class="leg"><span class="leg-bar" style="background:#2b5c8f"></span> Hoja / sensación</span>
          <span class="leg"><span class="leg-bar" style="border-top:2px dashed #8c9690"></span> GFS 27 km</span>
          <span class="leg"><span class="leg-bar" style="background:#992626"></span> Umbral daño</span>
          <span class="leg"><span class="leg-bar" style="background:#d6eadf;height:9px"></span> Apto fumigar</span>
        </div>
        <div id="parcel-chart" role="img" aria-label="Curva horaria de 48 horas de la parcela seleccionada"></div>
      </section>

      <section class="panel" aria-labelledby="h-plan">
        <h2 class="panel-title" id="h-plan">Cronograma operativo para las próximas 48 horas</h2>
        <ul class="plan-list" id="plan-list"></ul>
      </section>

      <section class="panel" aria-labelledby="h-aviso">
        <h2 class="panel-title" id="h-aviso">Aviso personalizado de esta parcela (WhatsApp y voz)</h2>
        <div class="tabs">
          <div class="tablist" role="tablist" focusgroup="tablist nomemory" aria-label="Idioma del aviso de parcela">
            <button type="button" role="tab" id="tab-es" aria-selected="true" focusgroupstart>Castellano</button>
            <button type="button" role="tab" id="tab-qu" aria-selected="false">Quechua (Áncash)</button>
          </div>

          <div role="tabpanel" id="panel-es" aria-labelledby="tab-es">
            <div class="panel-inner">
              <div class="msg-sheet" id="msg-parcela-es"></div>
              <div class="actions-row">
                <span class="copy">
                  <button type="button" class="copy-button" command="--copy" commandfor="msg-parcela-es">Copiar aviso</button>
                  <span class="tip" role="status"></span>
                </span>
                <a class="btn btn-wa" id="wa-link-es" href="#" target="_blank" rel="noopener noreferrer">Enviar a WhatsApp</a>
                <button type="button" class="btn" data-speak="msg-parcela-es">Escuchar aviso</button>
              </div>
            </div>
          </div>

          <div role="tabpanel" id="panel-qu" aria-labelledby="tab-qu" hidden="until-found">
            <div class="panel-inner">
              <div class="msg-sheet" id="msg-parcela-qu"></div>
              <div class="actions-row">
                <span class="copy">
                  <button type="button" class="copy-button" command="--copy" commandfor="msg-parcela-qu">Copiar en quechua</button>
                  <span class="tip" role="status"></span>
                </span>
                <a class="btn btn-wa" id="wa-link-qu" href="#" target="_blank" rel="noopener noreferrer">Enviar en quechua</a>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>

  <!-- RESUMEN REGIONAL DE REFERENCIA -->
  <section class="panel" style="margin-block-start:1.25rem" aria-labelledby="h-resumen-reg">
    <h2 class="panel-title" id="h-resumen-reg">Panorama regional en comunidades de referencia (clic para cargar parcela)</h2>
    <div tabindex="0" role="region" aria-labelledby="h-resumen-reg" class="table-wrapper">
      <table id="tabla-resumen">
        <thead>
          <tr>
            <th scope="col">Comunidad</th>
            <th scope="col" class="num">Altitud</th>
            <th scope="col" class="num">Mínima aire (3 km)</th>
            <th scope="col" class="num">Mínima hoja est.</th>
            <th scope="col" class="num">GFS (27 km)</th>
            <th scope="col">Hora crítica</th>
            <th scope="col">Estado para el cultivo elegido</th>
            <th scope="col">Ventanas de fumigación</th>
          </tr>
        </thead>
        <tbody id="tbody-resumen"></tbody>
      </table>
    </div>
  </section>
</main>

<div class="loading-toast" id="toast-carga" role="status">Actualizando pronóstico y ejecutando ensamble a 3 km…</div>

<script>
let PKG = null;
let ARRS = {{}};
let state = {{
  i: 30,
  j: 17,
  k: 0,
  layer: 'temp',
  cultivoId: 'papa',
  etapaId: 'floracion',
  cantidad: 2.0,
  playing: false,
  timer: null,
}};

function decodeInt16(b64, scale) {{
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let n = 0; n < bin.length; n++) bytes[n] = bin.charCodeAt(n);
  const i16 = new Int16Array(bytes.buffer);
  const out = new Float32Array(i16.length);
  for (let n = 0; n < i16.length; n++) out[n] = i16[n] / scale;
  return out;
}}

function decodeUint8(b64) {{
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let n = 0; n < bin.length; n++) out[n] = bin.charCodeAt(n);
  return out;
}}

function unpackPackage(pkg) {{
  PKG = pkg;
  ARRS = {{
    dem: decodeInt16(pkg.b64.dem, 1.0),
    hill: decodeUint8(pkg.b64.hill),
    t3: decodeInt16(pkg.b64.t3, 100.0),
    tgfs: decodeInt16(pkg.b64.tgfs, 100.0),
    rh: decodeInt16(pkg.b64.rh, 10.0),
    u: decodeInt16(pkg.b64.u, 100.0),
    v: decodeInt16(pkg.b64.v, 100.0),
  }};
  state.k = Math.min(pkg.k_pico || 0, pkg.H - 1);
  const slider = document.getElementById('time-slider');
  slider.max = String(pkg.H - 1);
  slider.value = String(state.k);
  updateSliderFill();

  document.getElementById('lbl-periodo').textContent = 'Vigencia: ' + pkg.periodo;
  document.getElementById('lbl-fuente').textContent = pkg.fuente;

  const selRef = document.getElementById('sel-ref');
  selRef.innerHTML = pkg.referencias.map((r, idx) =>
    `<option value="${{idx}}">${{r.nombre}} (${{r.alt}} m · mín. ${{r.tmin.toFixed(1)}} °C)</option>`
  ).join('');

  // Elegir inicialmente la comunidad con menor temperatura en piso agrícola (2400-4300 m)
  let bestIdx = 0;
  let bestT = 999;
  pkg.referencias.forEach((r, idx) => {{
    if (r.alt >= 2500 && r.alt <= 4200 && r.tmin < bestT) {{
      bestT = r.tmin;
      bestIdx = idx;
    }}
  }});
  selRef.value = String(bestIdx);
  state.i = pkg.referencias[bestIdx].i;
  state.j = pkg.referencias[bestIdx].j;
}}

function idx3(k, i, j) {{
  return (k * PKG.NR + i) * PKG.NC + j;
}}

function pisoDe(alt) {{
  if (alt < 2300) return 'Valle bajo';
  if (alt < 3000) return 'Valle interandino';
  if (alt < 3500) return 'Piso Quechua';
  if (alt < 4000) return 'Piso Suni';
  if (alt < 4800) return 'Puna altoandina';
  return 'Alta cordillera';
}}

// Temperatura efectiva foliar (enfriamiento radiativo nocturno según viento y humedad) o sensación en cría de alpaca
function tempEfectiva(tAir, rh, wind, hourNum, esAlpaca) {{
  if (esAlpaca) {{
    // Enfriamiento por viento en neonatos de puna
    const chill = wind > 3.0 ? Math.min(4.5, (wind - 3.0) * 0.65) : 0.0;
    return tAir - chill;
  }}
  const esNoche = (hourNum >= 18 || hourNum <= 7);
  if (!esNoche) return tAir;
  // Noche calmada y seca -> máxima pérdida radiativa (~2.2 °C menos en hoja que a 2 m)
  const factorViento = Math.max(0.2, 1.0 - wind / 5.5);
  const factorSeco = Math.max(0.35, 1.0 - Math.max(0, rh - 55) / 80.0);
  const deltaRad = 0.6 + 1.75 * factorViento * factorSeco;
  return tAir - deltaRad;
}}

// Paleta científica RdYlBu_r suave para temperatura (-10 a +22 °C)
const TEMP_STOPS = [
  [-10, [49, 54, 149]],
  [-4,  [69, 117, 180]],
  [0,   [116, 173, 209]],
  [4,   [185, 220, 232]],
  [9,   [247, 245, 215]],
  [14,  [253, 185, 115]],
  [19,  [235, 108, 66]],
  [24,  [178, 34, 43]],
];

const WIND_STOPS = [
  [0,  [244, 246, 228]],
  [3,  [186, 224, 188]],
  [6,  [95, 182, 194]],
  [10, [38, 118, 178]],
  [15, [15, 48, 107]],
];

function interpColor(val, stops) {{
  if (val <= stops[0][0]) return stops[0][1];
  const last = stops[stops.length - 1];
  if (val >= last[0]) return last[1];
  for (let s = 0; s < stops.length - 1; s++) {{
    const [v0, c0] = stops[s];
    const [v1, c1] = stops[s + 1];
    if (val >= v0 && val <= v1) {{
      const u = (val - v0) / (v1 - v0);
      return [
        c0[0] + u * (c1[0] - c0[0]),
        c0[1] + u * (c1[1] - c0[1]),
        c0[2] + u * (c1[2] - c0[2]),
      ];
    }}
  }}
  return last[1];
}}

function getCultivoActual() {{
  const cult = PKG.cultivos.find((c) => c.id === state.cultivoId) || PKG.cultivos[0];
  const etapa = cult.etapas.find((e) => e.id === state.etapaId) || cult.etapas[0];
  return {{ cult, etapa }};
}}

function updateColorbar() {{
  const grad = document.getElementById('cbar-grad');
  const lbls = document.getElementById('cbar-labels');
  const {{ etapa }} = getCultivoActual();
  if (state.layer === 'temp' || state.layer === 'gfs') {{
    grad.style.background = 'linear-gradient(to right, #313695, #4575b4, #74add1, #f7f5d7, #fdb973, #eb6c42, #b2222b)';
    lbls.innerHTML = '<span>−10 °C</span><span>0 °C</span><span>+10 °C</span><span>+22 °C</span>';
  }} else if (state.layer === 'viento') {{
    grad.style.background = 'linear-gradient(to right, #f4f6e4, #bae0bc, #5fb6c2, #2676b2, #0f306b)';
    lbls.innerHTML = '<span>0 m/s</span><span>3 m/s (límite fumigación)</span><span>8 m/s</span><span>15 m/s</span>';
  }} else {{
    grad.style.background = 'linear-gradient(to right, #992626 0%, #d97724 45%, #d9e6dc 100%)';
    lbls.innerHTML = `<span>Daño severo (≤ ${{etapa.t_letal}} °C)</span><span>Alerta (≤ ${{etapa.t_crit}} °C)</span><span>Sin daño en esta hora</span>`;
  }}
}}

function drawMap() {{
  const canvas = document.getElementById('map-canvas');
  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  const NR = PKG.NR, NC = PKG.NC;

  // Renderizamos en un lienzo de (NC x NR) y escalamos suavemente (o exacto en GFS 27 km) con sombreado de relieve
  const off = document.createElement('canvas');
  off.width = NC;
  off.height = NR;
  const octx = off.getContext('2d');
  const img = octx.createImageData(NC, NR);
  const data = img.data;

  const {{ cult, etapa }} = getCultivoActual();
  const esAlpaca = cult.id === 'alpacas';
  const hNum = PKG.horas_num[state.k];
  let nHelada = 0;

  for (let i = 0; i < NR; i++) {{
    const rowCanvas = NR - 1 - i; // fila 0 = sur -> parte inferior del canvas
    for (let j = 0; j < NC; j++) {{
      const m = i * NC + j;
      const p3 = idx3(state.k, i, j);
      const tAir = ARRS.t3[p3];
      if (tAir <= 0) nHelada++;

      const shade = 0.72 + 0.34 * (ARRS.hill[m] / 255.0);
      let rgb;

      if (state.layer === 'temp') {{
        rgb = interpColor(tAir, TEMP_STOPS);
      }} else if (state.layer === 'gfs') {{
        rgb = interpColor(ARRS.tgfs[p3], TEMP_STOPS);
      }} else if (state.layer === 'viento') {{
        const spd = Math.hypot(ARRS.u[p3], ARRS.v[p3]);
        rgb = interpColor(spd, WIND_STOPS);
      }} else {{
        const alt = ARRS.dem[m];
        const spd = Math.hypot(ARRS.u[p3], ARRS.v[p3]);
        const teff = tempEfectiva(tAir, ARRS.rh[p3], spd, hNum, esAlpaca);
        const fueraPiso = (alt < cult.alt_min - 250 || alt > cult.alt_max + 250);
        if (fueraPiso) {{
          rgb = [228, 227, 221];
        }} else if (teff <= etapa.t_letal) {{
          rgb = [153, 38, 38];
        }} else if (teff <= etapa.t_crit) {{
          rgb = [217, 119, 36];
        }} else {{
          rgb = [214, 232, 220];
        }}
      }}

      const factor = state.layer === 'gfs' ? 1.0 : shade;
      const px = (rowCanvas * NC + j) * 4;
      data[px]     = Math.min(255, rgb[0] * factor);
      data[px + 1] = Math.min(255, rgb[1] * factor);
      data[px + 2] = Math.min(255, rgb[2] * factor);
      data[px + 3] = 255;
    }}
  }}
  octx.putImageData(img, 0, 0);

  ctx.clearRect(0, 0, W, H);
  ctx.imageSmoothingEnabled = (state.layer !== 'gfs');
  ctx.drawImage(off, 0, 0, W, H);

  const cellW = W / NC;
  const cellH = H / NR;

  // Vectores de viento cuando la capa es 'viento'
  if (state.layer === 'viento') {{
    ctx.strokeStyle = 'rgba(20, 32, 28, 0.58)';
    ctx.lineWidth = 1.1;
    for (let i = 2; i < NR; i += 4) {{
      for (let j = 2; j < NC; j += 3) {{
        const p3 = idx3(state.k, i, j);
        const u = ARRS.u[p3], v = ARRS.v[p3];
        const cx = (j + 0.5) * cellW;
        const cy = (NR - 1 - i + 0.5) * cellH;
        const dx = u * 1.9;
        const dy = -v * 1.9;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(cx + dx, cy + dy);
        ctx.stroke();
        ctx.fillStyle = 'rgba(20, 32, 28, 0.65)';
        ctx.beginPath();
        ctx.arc(cx, cy, 1.3, 0, Math.PI * 2);
        ctx.fill();
      }}
    }}
  }}

  // Puntos sutiles de comunidades de referencia
  ctx.font = '10.5px "Segoe UI", sans-serif';
  PKG.referencias.forEach((r) => {{
    const x = (r.j + 0.5) * cellW;
    const y = (NR - 1 - r.i + 0.5) * cellH;
    ctx.fillStyle = 'rgba(29, 36, 32, 0.72)';
    ctx.beginPath();
    ctx.arc(x, y, 2.2, 0, Math.PI * 2);
    ctx.fill();
    if (['Huaraz', 'Caraz', 'Yungay', 'Cátac', 'Chacas', 'Huari', 'Chiquián', 'Pomabamba'].includes(r.nombre)) {{
      const alignRight = r.j > 26;
      ctx.textAlign = alignRight ? 'right' : 'left';
      ctx.fillStyle = 'rgba(255,255,255,0.78)';
      ctx.fillText(r.nombre, x + (alignRight ? -5 : 5) + 0.7, y + 3.7);
      ctx.fillStyle = '#1d2420';
      ctx.fillText(r.nombre, x + (alignRight ? -5 : 5), y + 3);
    }}
  }});

  // Marcador nítido de "Mi Parcela" seleccionada (celda 3x3 km)
  const sx = (state.j + 0.5) * cellW;
  const sy = (NR - 1 - state.i + 0.5) * cellH;
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.arc(sx, sy, 7, 0, Math.PI * 2);
  ctx.stroke();

  ctx.strokeStyle = '#1f5245';
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  ctx.arc(sx, sy, 7, 0, Math.PI * 2);
  ctx.stroke();

  document.getElementById('lbl-hora-actual').textContent = PKG.horas_lima[state.k];
  const pctHelada = Math.round((100 * nHelada) / (NR * NC));
  document.getElementById('lbl-helada-hora').textContent = `${{pctHelada}} % del territorio ≤ 0 °C en esta hora`;
}}

function nombreCercano(i, j) {{
  let best = null, dMin = 9999;
  PKG.referencias.forEach((r) => {{
    const distKm = Math.hypot((r.i - i) * 3.0, (r.j - j) * 3.0);
    if (distKm < dMin) {{ dMin = distKm; best = r; }}
  }});
  if (dMin <= 3.2) return best.nombre;
  return `Sector rural a ${{dMin.toFixed(0)}} km de ${{best.nombre}}`;
}}

function diagnosticarCelda(i, j) {{
  const {{ cult, etapa }} = getCultivoActual();
  const esAlpaca = cult.id === 'alpacas';
  const alt = ARRS.dem[i * PKG.NC + j];
  const H = PKG.H;

  const tAir = new Array(H);
  const tEff = new Array(H);
  const tGfs = new Array(H);
  const rh = new Array(H);
  const wspd = new Array(H);
  const fumOk = new Array(H);
  const fumHoras = [];

  let tMinAir = 999, kMinAir = 0;
  let tMinEff = 999, kMinEff = 0;
  let tMinGfs = 999;
  let horasBajoCrit = 0;
  let horasBajoLetal = 0;

  for (let k = 0; k < H; k++) {{
    const p3 = idx3(k, i, j);
    const ta = ARRS.t3[p3];
    const tg = ARRS.tgfs[p3];
    const r = ARRS.rh[p3];
    const w = Math.hypot(ARRS.u[p3], ARRS.v[p3]);
    const hn = PKG.horas_num[k];
    const te = tempEfectiva(ta, r, w, hn, esAlpaca);

    tAir[k] = ta; tGfs[k] = tg; rh[k] = r; wspd[k] = w; tEff[k] = te;
    if (ta < tMinAir) {{ tMinAir = ta; kMinAir = k; }}
    if (te < tMinEff) {{ tMinEff = te; kMinEff = k; }}
    if (tg < tMinGfs) tMinGfs = tg;

    if (te <= etapa.t_crit) horasBajoCrit++;
    if (te <= etapa.t_letal) horasBajoLetal++;

    const apto = (!esAlpaca && hn >= 6 && hn <= 18 && w < 3.0 && ta >= 8.0 && ta <= 25.0 && r >= 40.0 && r <= 90.0);
    fumOk[k] = apto;
    if (apto) fumHoras.push(PKG.horas_cortas[k]);
  }}

  // Severidad de daño potencial sin protección (0 a 1) según exposición debajo de t_crit y t_letal
  let fracDano = 0.0;
  if (tMinEff < etapa.t_crit) {{
    const prof = (etapa.t_crit - tMinEff) / Math.max(0.5, etapa.t_crit - etapa.t_letal);
    const factorDuracion = Math.min(1.0, 0.45 + 0.14 * horasBajoCrit);
    fracDano = Math.min(0.92, Math.max(0.05, Math.min(1.0, prof) * factorDuracion));
  }}

  const valorTotal = state.cantidad * cult.valor_unidad;
  const perdidaSinAccion = Math.round(valorTotal * fracDano);
  const perdidaEvitable = Math.round(perdidaSinAccion * cult.mit_factor);
  const fueraPiso = (alt < cult.alt_min || alt > cult.alt_max);

  return {{
    alt, tAir, tEff, tGfs, rh, wspd, fumOk, fumHoras,
    tMinAir, kMinAir, tMinEff, kMinEff, tMinGfs,
    deltaGfs: tMinAir - tMinGfs,
    horasBajoCrit, horasBajoLetal, fracDano,
    valorTotal, perdidaSinAccion, perdidaEvitable, fueraPiso,
    cult, etapa, esAlpaca,
  }};
}}

function renderParcela() {{
  const d = diagnosticarCelda(state.i, state.j);
  const lugar = nombreCercano(state.i, state.j);
  const lat = PKG.lats[state.i], lon = PKG.lons[state.j];

  document.getElementById('in-lat').value = lat.toFixed(3);
  document.getElementById('in-lon').value = lon.toFixed(3);

  const banner = document.getElementById('parcel-banner');
  const chip = document.getElementById('p-chip');
  let nivelTxt, bgCol, fgCol;

  if (d.fracDano >= 0.35) {{
    nivelTxt = 'Riesgo alto para ' + d.cult.nombre.toLowerCase();
    bgCol = 'var(--alert-bg)'; fgCol = 'var(--alert)';
  }} else if (d.fracDano > 0) {{
    nivelTxt = 'Atención preventiva';
    bgCol = 'var(--warn-bg)'; fgCol = 'var(--warn)';
  }} else {{
    nivelTxt = 'Sin riesgo térmico previsto';
    bgCol = 'var(--ok-bg)'; fgCol = 'var(--ok)';
  }}

  banner.style.background = bgCol;
  banner.style.color = 'var(--ink)';
  chip.style.background = '#ffffff';
  chip.style.color = fgCol;
  chip.textContent = nivelTxt;

  document.getElementById('p-titulo').textContent = `${{lugar}} · ${{Math.round(d.alt)}} m (${{pisoDe(d.alt)}})`;
  const avisoPiso = d.fueraPiso
    ? ` · Nota: altitud fuera del rango habitual de ${{d.cult.nombre.toLowerCase()}} (${{d.cult.alt_min}}–${{d.cult.alt_max}} m)`
    : '';
  document.getElementById('p-sub').textContent = `Parcela [${{state.i}}, ${{state.j}}] · Lat ${{lat.toFixed(3)}}°, Lon ${{lon.toFixed(3)}}°${{avisoPiso}}`;

  document.getElementById('m-tmin').textContent = `${{d.tMinAir.toFixed(1)}} °C`;
  document.getElementById('m-tmin-hora').textContent = PKG.horas_lima[d.kMinAir];

  document.getElementById('m-hoja-label').textContent = d.esAlpaca ? 'Sensación mín. por viento' : 'Mínima estimada en hoja';
  document.getElementById('m-thoja').textContent = `${{d.tMinEff.toFixed(1)}} °C`;
  document.getElementById('m-umbral-ref').textContent = `Daño desde ${{d.etapa.t_crit.toFixed(1)}} °C (${{d.horasBajoCrit}} h expuesto)`;

  const sgn = d.deltaGfs >= 0 ? '+' : '';
  document.getElementById('m-delta').textContent = `${{sgn}}${{d.deltaGfs.toFixed(1)}} °C`;
  document.getElementById('m-gfs-val').textContent = `GFS 27 km marcaba ${{d.tMinGfs.toFixed(1)}} °C`;

  document.getElementById('m-soles').textContent = `S/ ${{d.perdidaEvitable.toLocaleString('es-PE')}}`;
  document.getElementById('m-soles-sub').textContent = d.perdidaSinAccion > 0
    ? `De S/ ${{d.perdidaSinAccion.toLocaleString('es-PE')}} expuestos (${{Math.round(d.fracDano * 100)}} % daño sin manejo)`
    : `Valor en campo: S/ ${{Math.round(d.valorTotal).toLocaleString('es-PE')}} sin daño esperado`;

  renderParcelChart(d);
  renderPlan(d, lugar);
  renderMensajes(d, lugar, lat, lon);
  renderTablaRegional();
}}

function renderParcelChart(d) {{
  const N = PKG.H;
  const W = 640, H = 240;
  const padL = 38, padR = 14, padT = 14, padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const vals = [...d.tAir, ...d.tEff, ...d.tGfs, d.etapa.t_crit, 0];
  const tMin = Math.floor(Math.min(...vals) - 1.5);
  const tMax = Math.ceil(Math.max(...vals) + 1.5);
  const xOf = (k) => padL + (k / Math.max(N - 1, 1)) * plotW;
  const yOf = (v) => padT + ((tMax - v) / Math.max(tMax - tMin, 1)) * plotH;

  let grid = '';
  const step = (tMax - tMin) > 20 ? 5 : 3;
  for (let tv = Math.ceil(tMin / step) * step; tv <= tMax; tv += step) {{
    const yy = yOf(tv).toFixed(1);
    grid += `<line x1="${{padL}}" y1="${{yy}}" x2="${{W - padR}}" y2="${{yy}}" stroke="#eceae2" stroke-width="1"/>`;
    grid += `<text x="${{padL - 6}}" y="${{Number(yy) + 4}}" text-anchor="end" font-size="10.5" fill="#5a635e">${{tv}}°</text>`;
  }}

  const stepW = plotW / Math.max(N - 1, 1);
  let fumRects = '';
  d.fumOk.forEach((ok, k) => {{
    if (ok) {{
      const xx = Math.max(padL, xOf(k) - stepW * 0.45);
      fumRects += `<rect x="${{xx.toFixed(1)}}" y="${{padT}}" width="${{(stepW * 0.9).toFixed(1)}}" height="${{plotH}}" fill="#d6eadf" opacity="0.65"/>`;
    }}
  }});

  const yCrit = yOf(d.etapa.t_crit).toFixed(1);
  const pAir = d.tAir.map((v, k) => `${{xOf(k).toFixed(1)}},${{yOf(v).toFixed(1)}}`).join(' ');
  const pEff = d.tEff.map((v, k) => `${{xOf(k).toFixed(1)}},${{yOf(v).toFixed(1)}}`).join(' ');
  const pGfs = d.tGfs.map((v, k) => `${{xOf(k).toFixed(1)}},${{yOf(v).toFixed(1)}}`).join(' ');

  // Cursor vertical sincronizado con la hora activa del mapa
  const xCur = xOf(state.k).toFixed(1);
  let xAxis = '';
  const stride = Math.max(1, Math.round(N / 7));
  for (let k = 0; k < N; k += stride) {{
    xAxis += `<text x="${{xOf(k).toFixed(1)}}" y="${{H - 8}}" text-anchor="middle" font-size="10" fill="#5a635e">${{PKG.horas_cortas[k]}}</text>`;
  }}

  document.getElementById('parcel-chart').innerHTML = `
    <svg viewBox="0 0 ${{W}} ${{H}}" width="100%" height="auto" style="display:block">
      ${{fumRects}}
      ${{grid}}
      <line x1="${{padL}}" y1="${{yCrit}}" x2="${{W - padR}}" y2="${{yCrit}}" stroke="#992626" stroke-width="1.3"/>
      <text x="${{W - padR - 3}}" y="${{Number(yCrit) - 4}}" text-anchor="end" font-size="10" fill="#992626">Umbral ${{d.etapa.t_crit}} °C</text>
      <line x1="${{xCur}}" y1="${{padT}}" x2="${{xCur}}" y2="${{padT + plotH}}" stroke="#1f5245" stroke-width="1.2" opacity="0.45"/>
      <polyline fill="none" stroke="#8c9690" stroke-width="1.5" stroke-dasharray="5,4" points="${{pGfs}}"/>
      <polyline fill="none" stroke="#2b5c8f" stroke-width="1.8" points="${{pEff}}"/>
      <polyline fill="none" stroke="#1f5245" stroke-width="2.4" points="${{pAir}}"/>
      <circle cx="${{xOf(state.k).toFixed(1)}}" cy="${{yOf(d.tAir[state.k]).toFixed(1)}}" r="3.8" fill="#1f5245"/>
      ${{xAxis}}
    </svg>`;
}}

function renderPlan(d, lugar) {{
  const items = [];
  const horaCrit = PKG.horas_lima[d.kMinEff];

  if (d.fracDano > 0) {{
    if (d.esAlpaca) {{
      items.push(['Antes de las 17:30', `Encerrar las ${{state.cantidad}} crías en cobertizo abrigado libre de corrientes y asegurar calostro o agua tibia.`]);
      items.push([horaCrit, `Pico de enfriamiento en ${{lugar}} (sensación ${{d.tMinEff.toFixed(1)}} °C, aire ${{d.tMinAir.toFixed(1)}} °C). Evitar pastoreo temprano hasta que supere 3 °C.`]);
    }} else {{
      items.push(['Tarde previa (15:00–17:30)', `Aplicar riego ligero en las ${{state.cantidad}} ha de ${{d.cult.nombre.toLowerCase()}}: el suelo húmedo retiene calor diurno y eleva ~1.5 a 2 °C el microclima nocturno. No regar durante la madrugada.`]);
      items.push(['Al atardecer', `Cubrir brotes o bordes más expuestos con ichu/manta térmica. En ${{d.etapa.nombre.toLowerCase()}}, el daño inicia a ${{d.etapa.t_crit}} °C en hoja.`]);
      items.push([horaCrit, `Momento crítico previsto: hoja a ${{d.tMinEff.toFixed(1)}} °C (aire ${{d.tMinAir.toFixed(1)}} °C). Proteger a tiempo permite resguardar ~S/ ${{d.perdidaEvitable.toLocaleString('es-PE')}}. `]);
    }}
  }} else {{
    items.push(['Madrugadas próximas', `Sin riesgo de daño térmico para ${{d.cult.nombre.toLowerCase()}} (${{d.etapa.nombre.toLowerCase()}}): mínima estimada de ${{d.tMinEff.toFixed(1)}} °C, por encima del umbral de ${{d.etapa.t_crit}} °C.`]);
  }}

  if (!d.esAlpaca) {{
    if (d.fumHoras.length) {{
      items.push(['Aplicación foliar / fumigación', `Ventanas diurnas con viento < 3 m/s y humedad adecuada: ${{d.fumHoras.slice(0, 6).join(', ')}}.`]);
    }} else {{
      items.push(['Aplicación foliar / fumigación', 'No se presentan ventanas diurnas óptimas (viento alto o temperatura fuera de 8–25 °C); postergar aplicación para evitar deriva.']);
    }}
  }}

  document.getElementById('plan-list').innerHTML = items.map(([w, txt]) =>
    `<li><span class="plan-when">${{w}}</span><span>${{txt}}</span></li>`
  ).join('');
}}

function renderMensajes(d, lugar, lat, lon) {{
  const horaCrit = PKG.horas_cortas[d.kMinEff];
  const fumTxt = d.fumHoras.length ? d.fumHoras.slice(0, 4).join(', ') : 'sin ventana óptima hoy';

  let msgEs = `AgroHelada Andes · Aviso de parcela (${{lugar}}, ${{Math.round(d.alt)}} m)\n`;
  msgEs += `Ubicación: ${{lat.toFixed(3)}}, ${{lon.toFixed(3)}} · ${{d.cult.nombre}} (${{state.cantidad}} ${{d.cult.unidad}}, ${{d.etapa.nombre.toLowerCase()}})\n`;
  msgEs += `Mínima prevista a 3 km: ${{d.tMinAir.toFixed(1)}} °C en aire / ${{d.tMinEff.toFixed(1)}} °C en ${{d.esAlpaca ? 'sensación' : 'hoja'}} (${{horaCrit}})\n`;
  if (d.fracDano > 0) {{
    msgEs += d.esAlpaca
      ? `Acción: resguardar crías en cobertizo antes de las 17:30 (riesgo evitable ~S/ ${{d.perdidaEvitable.toLocaleString('es-PE')}}).`
      : `Acción: regar por la tarde (15:00–17:30) y cubrir zonas sensibles; no regar de noche (pérdida evitable ~S/ ${{d.perdidaEvitable.toLocaleString('es-PE')}}).\nHoras para fumigar: ${{fumTxt}}.`;
  }} else {{
    msgEs += `Estado: sin riesgo de helada dañina en este periodo.` + (d.esAlpaca ? '' : `\nHoras aptas para fumigar: ${{fumTxt}}.`);
  }}

  let msgQu = `QASA WILLAKUY · ${{lugar}} (${{Math.round(d.alt)}} m)\n`;
  if (d.fracDano > 0) {{
    msgQu += `${{lugar}}: qasa chayamunqa (${{d.tMinAir.toFixed(1)}} °C, ${{horaCrit}}).\n`;
    msgQu += d.esAlpaca
      ? `Uña paquchakunata chisi manaraq tutayaptin wasiman wichqay.`
      : `Chakrata chawpi punchaw otaq tardipa qarpay, tutapaqa ama qarpaychu. Malqikunata ichhuwan qatay.`;
  }} else {{
    msgQu += `${{lugar}}: mana qasa kanqachu (${{d.tMinAir.toFixed(1)}} °C).`;
  }}

  document.getElementById('msg-parcela-es').textContent = msgEs;
  document.getElementById('msg-parcela-qu').textContent = msgQu;
  document.getElementById('wa-link-es').href = 'https://wa.me/?text=' + encodeURIComponent(msgEs);
  document.getElementById('wa-link-qu').href = 'https://wa.me/?text=' + encodeURIComponent(msgQu);
}}

function renderTablaRegional() {{
  const tbody = document.getElementById('tbody-resumen');
  tbody.innerHTML = PKG.referencias.map((r) => {{
    const d = diagnosticarCelda(r.i, r.j);
    let tagBg = 'var(--ok-bg)', tagFg = 'var(--ok)', tagTxt = 'Sin daño';
    if (d.fracDano >= 0.35) {{ tagBg = 'var(--alert-bg)'; tagFg = 'var(--alert)'; tagTxt = 'Riesgo alto'; }}
    else if (d.fracDano > 0) {{ tagBg = 'var(--warn-bg)'; tagFg = 'var(--warn)'; tagTxt = 'Preventivo'; }}
    const fum = d.fumHoras.length ? d.fumHoras.slice(0, 3).join(', ') : '—';
    return `<tr data-ri="${{r.i}}" data-rj="${{r.j}}">
      <th scope="row" style="font-weight:600;color:var(--accent)">${{r.nombre}}</th>
      <td class="num">${{r.alt.toLocaleString('es-PE')}} m</td>
      <td class="num" style="font-weight:600">${{d.tMinAir.toFixed(1)}} °C</td>
      <td class="num">${{d.tMinEff.toFixed(1)}} °C</td>
      <td class="num">${{d.tMinGfs.toFixed(1)}} °C</td>
      <td>${{PKG.horas_cortas[d.kMinEff]}}</td>
      <td><span class="status-chip" style="background:${{tagBg}};color:${{tagFg}};padding:0.16rem 0.5rem;font-size:0.78rem">${{tagTxt}}</span></td>
      <td>${{fum}}</td>
    </tr>`;
  }}).join('');

  tbody.querySelectorAll('tr').forEach((tr) => {{
    tr.addEventListener('click', () => {{
      state.i = Number(tr.dataset.ri);
      state.j = Number(tr.dataset.rj);
      drawMap();
      renderParcela();
      window.scrollTo({{ top: 0, behavior: 'smooth' }});
    }});
  }});
}}

function updateSliderFill() {{
  const s = document.getElementById('time-slider');
  const pct = (Number(s.value) / Math.max(1, Number(s.max))) * 100;
  s.style.setProperty('--progress', `${{pct}}%`);
}}

// --- Eventos de interacción ---
function initControls() {{
  const selCult = document.getElementById('sel-cultivo');
  const selEtapa = document.getElementById('sel-etapa');
  const inCant = document.getElementById('in-cantidad');

  selCult.innerHTML = PKG.cultivos.map((c) => `<option value="${{c.id}}">${{c.nombre}}</option>`).join('');
  selCult.value = state.cultivoId;

  function syncEtapas() {{
    const cult = PKG.cultivos.find((c) => c.id === selCult.value) || PKG.cultivos[0];
    state.cultivoId = cult.id;
    document.getElementById('lbl-cantidad').textContent = cult.unidad === 'crías' ? 'Número de crías' : 'Extensión (hectáreas)';
    if (cult.unidad === 'crías' && state.cantidad < 5) {{ state.cantidad = 25; inCant.value = '25'; inCant.step = '1'; }}
    if (cult.unidad === 'ha' && state.cantidad > 20 && state.cantidad === 25) {{ state.cantidad = 2.0; inCant.value = '2.0'; inCant.step = '0.5'; }}
    selEtapa.innerHTML = cult.etapas.map((e) => `<option value="${{e.id}}">${{e.nombre}}</option>`).join('');
    const CritDefault = cult.etapas.find((e) => e.nombre.includes('crítica')) || cult.etapas[0];
    state.etapaId = CritDefault.id;
    selEtapa.value = state.etapaId;
  }}
  syncEtapas();

  selCult.addEventListener('change', () => {{
    syncEtapas();
    updateColorbar();
    drawMap();
    renderParcela();
  }});

  selEtapa.addEventListener('change', () => {{
    state.etapaId = selEtapa.value;
    updateColorbar();
    drawMap();
    renderParcela();
  }});

  inCant.addEventListener('input', () => {{
    const v = parseFloat(inCant.value);
    if (v > 0) {{ state.cantidad = v; renderParcela(); }}
  }});

  // Interacción con el mapa Canvas (2 450 celdas)
  const canvas = document.getElementById('map-canvas');
  const hoverInfo = document.getElementById('hover-info');

  function coordsFromEvent(ev) {{
    const rect = canvas.getBoundingClientRect();
    const x = Math.max(0, Math.min(rect.width - 0.1, ev.clientX - rect.left));
    const y = Math.max(0, Math.min(rect.height - 0.1, ev.clientY - rect.top));
    const j = Math.floor((x / rect.width) * PKG.NC);
    const i = PKG.NR - 1 - Math.floor((y / rect.height) * PKG.NR);
    return {{ i: Math.max(0, Math.min(PKG.NR - 1, i)), j: Math.max(0, Math.min(PKG.NC - 1, j)) }};
  }}

  canvas.addEventListener('pointermove', (ev) => {{
    const {{ i, j }} = coordsFromEvent(ev);
    const p3 = idx3(state.k, i, j);
    const alt = ARRS.dem[i * PKG.NC + j];
    const t = ARRS.t3[p3];
    const w = Math.hypot(ARRS.u[p3], ARRS.v[p3]);
    hoverInfo.innerHTML = `<span>Lat ${{PKG.lats[i].toFixed(2)}}°, Lon ${{PKG.lons[j].toFixed(2)}}° · ${{Math.round(alt)}} m</span><span>${{t.toFixed(1)}} °C · ${{w.toFixed(1)}} m/s</span>`;
  }});

  canvas.addEventListener('click', (ev) => {{
    const {{ i, j }} = coordsFromEvent(ev);
    state.i = i; state.j = j;
    drawMap();
    renderParcela();
  }});

  // Selector de capas
  document.querySelectorAll('.layer-btn').forEach((btn) => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.layer-btn').forEach((b) => b.classList.remove('activo'));
      btn.classList.add('activo');
      state.layer = btn.dataset.layer;
      updateColorbar();
      drawMap();
    }});
  }});

  // Slider de 48 horas y animación
  const slider = document.getElementById('time-slider');
  slider.addEventListener('input', () => {{
    state.k = Number(slider.value);
    updateSliderFill();
    drawMap();
    renderParcela();
  }});

  const btnPlay = document.getElementById('btn-play');
  btnPlay.addEventListener('click', () => {{
    state.playing = !state.playing;
    btnPlay.textContent = state.playing ? 'Pausar animación' : 'Reproducir 48 h';
    if (state.playing) {{
      state.timer = setInterval(() => {{
        state.k = (state.k + 1) % PKG.H;
        slider.value = String(state.k);
        updateSliderFill();
        drawMap();
        renderParcela();
      }}, 260);
    }} else {{
      clearInterval(state.timer);
    }}
  }});

  document.getElementById('btn-hora-fria').addEventListener('click', () => {{
    const d = diagnosticarCelda(state.i, state.j);
    state.k = d.kMinEff;
    slider.value = String(state.k);
    updateSliderFill();
    drawMap();
    renderParcela();
  }});

  // Selector de comunidad, coordenadas manuales y GPS
  document.getElementById('sel-ref').addEventListener('change', (ev) => {{
    const r = PKG.referencias[Number(ev.target.value)];
    if (r) {{ state.i = r.i; state.j = r.j; drawMap(); renderParcela(); }}
  }});

  function ubicarLatLon(lat, lon) {{
    let bi = 0, bj = 0, dLat = 999, dLon = 999;
    PKG.lats.forEach((v, idx) => {{ if (Math.abs(v - lat) < dLat) {{ dLat = Math.abs(v - lat); bi = idx; }} }});
    PKG.lons.forEach((v, idx) => {{ if (Math.abs(v - lon) < dLon) {{ dLon = Math.abs(v - lon); bj = idx; }} }});
    state.i = bi; state.j = bj;
    drawMap();
    renderParcela();
  }}

  document.getElementById('btn-ir-coord').addEventListener('click', () => {{
    const la = parseFloat(document.getElementById('in-lat').value);
    const lo = parseFloat(document.getElementById('in-lon').value);
    if (!Number.isNaN(la) && !Number.isNaN(lo)) ubicarLatLon(la, lo);
  }});

  document.getElementById('btn-gps').addEventListener('click', () => {{
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition((pos) => {{
      ubicarLatLon(pos.coords.latitude, pos.coords.longitude);
    }});
  }});

  // Cambio de escenario en vivo (vía API JSON del servidor Python)
  document.querySelectorAll('.fuente-btn').forEach((btn) => {{
    btn.addEventListener('click', async () => {{
      const modo = btn.dataset.escenario;
      const toast = document.getElementById('toast-carga');
      toast.classList.add('visible');
      try {{
        const res = await fetch(`/api/escenario?modo=${{encodeURIComponent(modo)}}`);
        if (res.ok) {{
          const nuevoPkg = await res.json();
          document.querySelectorAll('.fuente-btn').forEach((b) => b.classList.toggle('activo', b === btn));
          const prevI = state.i, prevJ = state.j;
          unpackPackage(nuevoPkg);
          state.i = prevI; state.j = prevJ;
          drawMap();
          renderParcela();
        }}
      }} finally {{
        toast.classList.remove('visible');
      }}
    }});
  }});
}}

// Copia accesible + Tabs + Voz
const copyTimers = new WeakMap();
let lastAnnouncement = '';

function legacyCopy(text) {{
  const prev = document.activeElement;
  const ta = Object.assign(document.createElement('textarea'), {{ value: text }});
  ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(ta);
  ta.select();
  try {{ return document.execCommand('copy'); }}
  finally {{ ta.remove(); prev?.focus({{ preventScroll: true }}); }}
}}

function reportCopy(button, ok) {{
  const tip = button.nextElementSibling;
  if (!tip) return;
  clearTimeout(copyTimers.get(button));
  button.removeAttribute('data-copied');
  button.removeAttribute('data-failed');
  let msg = ok ? 'Copiado' : 'Error';
  if (msg === lastAnnouncement) msg += '\\u00A0';
  lastAnnouncement = msg;
  tip.textContent = '';
  void button.offsetWidth;
  button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
  requestAnimationFrame(() => {{ tip.textContent = msg; }});
  copyTimers.set(button, setTimeout(() => {{
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    tip.textContent = '';
  }}, 2000));
}}

async function handleCopy(button, target) {{
  const text = target.innerText.trim();
  if (!text) return;
  try {{ await navigator.clipboard.writeText(text); reportCopy(button, true); }}
  catch {{ reportCopy(button, legacyCopy(text)); }}
}}

if ('CommandEvent' in window) {{
  document.addEventListener('command', (ev) => {{
    if (ev.command && ev.command.startsWith('--copy')) handleCopy(ev.source, ev.target);
  }}, true);
}} else {{
  document.addEventListener('click', (ev) => {{
    if (ev.defaultPrevented) return;
    const btn = ev.target.closest('button[command^="--copy"]');
    if (!btn) return;
    const target = document.getElementById(btn.getAttribute('commandfor'));
    if (target) handleCopy(btn, target);
  }});
}}

const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
const panels = [document.getElementById('panel-es'), document.getElementById('panel-qu')];
function selectTab(sel) {{
  tabs.forEach((t, i) => {{
    const on = t === sel;
    t.setAttribute('aria-selected', on ? 'true' : 'false');
    t.toggleAttribute('focusgroupstart', on);
    if (on) panels[i].removeAttribute('hidden');
    else panels[i].setAttribute('hidden', 'until-found');
  }});
}}
tabs.forEach((t, idx) => {{
  t.addEventListener('click', () => selectTab(t));
  t.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {{
      e.preventDefault();
      const nx = tabs[(idx + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      nx.focus(); selectTab(nx);
    }}
  }});
  panels[idx].addEventListener('beforematch', () => selectTab(t));
}});

document.querySelectorAll('[data-speak]').forEach((btn) => {{
  btn.addEventListener('click', () => {{
    if (!('speechSynthesis' in window)) return;
    if (window.speechSynthesis.speaking) {{ window.speechSynthesis.cancel(); return; }}
    const ut = new SpeechSynthesisUtterance(document.getElementById(btn.dataset.speak)?.innerText || '');
    ut.lang = 'es-PE'; ut.rate = 0.96;
    window.speechSynthesis.speak(ut);
  }});
}});

// Arranque inmediato
unpackPackage({payload_json});
initControls();
updateColorbar();
drawMap();
renderParcela();
</script>
</body>
</html>"""
