"""Interfaz HTML editorial, limpia y sin bordes artificiales para AgroHelada Andes.

Diseño sobrio inspirado en boletines agrometeorológicos institucionales: paleta natural andina,
tipografía clara sin mayúsculas forzadas ni jerga de IA, tablas y bloques sin bordes de celda,
explorador horario a 3 km y difusión directa en castellano y quechua.
"""
import html as html_lib
import json
import urllib.parse
from decisiones import CULTIVOS, MARGEN_HOJA, ALPACA_HELADA


def piso_ecologico(alt):
    if alt < 2300:
        return "Valle bajo"
    if alt < 3000:
        return "Valle interandino (< 3 000 m)"
    if alt < 3500:
        return "Quechua (3 000–3 500 m)"
    if alt < 4000:
        return "Suni (3 500–4 000 m)"
    if alt < 4800:
        return "Puna (4 000–4 800 m)"
    return "Cordillera (> 4 800 m)"


TONOS_RIESGO = {
    "ALTO": ("#992626", "#faeaea"),
    "MODERADO": ("#a84b14", "#fcf0e6"),
    "BAJO": ("#7d5a06", "#faf4df"),
    "SIN RIESGO": ("#215738", "#e8f3ec"),
}


def render_boletin_html(*, periodo, fuente_label, resumen, mapa_b64, areas, pisos_txt,
                        localidades_data, msg_es, msg_qu, modo_servidor=False, escenario_activo="actual"):
    """Devuelve el documento HTML5 completo con estética editorial limpia y sin bordes pesados."""
    n_helada_loc = sum(1 for d in localidades_data if d["tmin"] <= 0)
    n_cult_loc = sum(1 for d in localidades_data if d["cultivos"])
    n_alp_loc = sum(1 for d in localidades_data if d["alpacas"])
    km2_total_riesgo = sum(r for _, _, _, r in areas)
    loc_mas_fria = min(localidades_data, key=lambda d: d["tmin"])
    max_corr = max(localidades_data, key=lambda d: abs(d["delta_gfs"]))

    wa_es_url = "https://wa.me/?text=" + urllib.parse.quote(msg_es)
    wa_qu_url = "https://wa.me/?text=" + urllib.parse.quote(msg_qu)

    umbrales_js = [
        {"id": "ninguno", "nombre": "Helada meteorológica (0 °C)", "umbral_aire": 0.0},
    ] + [
        {
            "id": nom,
            "nombre": f"{nom.capitalize()} ({amin}–{amax} m · alerta en aire {umb + MARGEN_HOJA:+.0f} °C)",
            "umbral_aire": float(umb + MARGEN_HOJA),
        }
        for nom, amin, amax, umb in CULTIVOS
    ] + [
        {
            "id": "alpacas",
            "nombre": f"Crías de alpaca en puna (≥ 3 900 m · alerta {ALPACA_HELADA:.0f} °C)",
            "umbral_aire": float(ALPACA_HELADA),
        }
    ]

    for d in localidades_data:
        fg, bg = TONOS_RIESGO.get(d["nivel"], ("#215738", "#e8f3ec"))
        d["fg"] = fg
        d["bg"] = bg

    payload_js = json.dumps({
        "periodo": periodo,
        "fuente": fuente_label,
        "localidades": localidades_data,
        "umbrales": umbrales_js,
    }, ensure_ascii=False)

    barra_servidor = ""
    if modo_servidor:
        def act(k):
            return "aria-current='page' class='modo-link activo'" if escenario_activo == k else "class='modo-link'"
        barra_servidor = f"""
        <nav class="topbar" aria-label="Fuente de datos meteorológicos">
          <div class="topbar-inner">
            <span class="topbar-title">AgroHelada Andes · Consulta en tiempo real</span>
            <div class="topbar-links">
              <a href="/?modo=actual" {act('actual')}>Pronóstico actual (48 h)</a>
              <a href="/?modo=invierno" {act('invierno')}>Episodio de helada (julio)</a>
              <a href="/?modo=demo" {act('demo')}>Archivo local (diciembre)</a>
            </div>
          </div>
        </nav>"""

    filas_area_html = "".join(
        f"<tr>"
        f"<th scope='row'>{html_lib.escape(n.capitalize())}</th>"
        f"<td>≤ {u:+.0f} °C</td>"
        f"<td class='num'>{tot:,.0f} km²</td>"
        f"<td class='num strong'>{r:,.0f} km²</td>"
        f"<td class='num'><span class='tag {'tag-warn' if r > 0 else 'tag-neutral'}'>{100 * r / max(tot, 1):.0f} %</span></td>"
        f"</tr>"
        for n, u, tot, r in areas
    )

    filas_pisos_html = "".join(
        f"<tr>"
        f"<th scope='row'>{html_lib.escape(n)}</th>"
        f"<td class='num'>{p:.0f} %</td>"
        f"<td class='num strong'>{m:.1f} °C</td>"
        f"</tr>"
        for n, p, m in pisos_txt
    )

    filas_loc_html = []
    for idx, d in enumerate(localidades_data):
        cult_str = ", ".join(d["cultivos"]) if d["cultivos"] else "—"
        alp_str = d["alpacas"].capitalize() if d["alpacas"] else "—"
        fum_str = ", ".join(d["fumigar"][:3]) if d["fumigar"] else "Sin ventana"
        sign_delta = f"{d['delta_gfs']:+.1f} °C"
        tags_filtro = " ".join(d["cultivos"] + (["alpacas"] if d["alpacas"] else []))
        tiene_alerta = "1" if (d["nivel"] in ("ALTO", "MODERADO") or d["cultivos"] or d["alpacas"]) else "0"
        tiene_fum = "1" if d["fumigar"] else "0"
        nivel_legible = d["nivel"].capitalize()
        filas_loc_html.append(
            f"<tr data-idx='{idx}' data-nombre='{html_lib.escape(d['nombre'].lower())}' "
            f"data-cultivos='{html_lib.escape(tags_filtro.lower())}' data-alerta='{tiene_alerta}' data-fum='{tiene_fum}'>"
            f"<th scope='row'><button type='button' class='loc-link' data-select-loc='{idx}'>"
            f"{html_lib.escape(d['nombre'])}</button><span class='meta-sub'>{html_lib.escape(d['piso'])}</span></th>"
            f"<td class='num'>{d['altitud']:,} m</td>"
            f"<td class='num'><span class='strong'>{d['tmin']:.1f} °C</span><span class='meta-sub'>{html_lib.escape(d['hora_min'])}</span></td>"
            f"<td class='num'>{d['tmin_gfs']:.1f} °C<span class='meta-sub'>ajuste {sign_delta}</span></td>"
            f"<td class='num'>{d['wmax']:.1f} m/s</td>"
            f"<td><span class='estado-tag' style='color:{d['fg']};background:{d['bg']}'>{nivel_legible}</span></td>"
            f"<td>{html_lib.escape(cult_str)}</td>"
            f"<td>{html_lib.escape(alp_str)}</td>"
            f"<td>{html_lib.escape(d['que_hacer'])}</td>"
            f"<td>{html_lib.escape(fum_str)}</td>"
            f"</tr>"
        )
    rows_html = "".join(filas_loc_html)

    opts_loc = "".join(
        f"<option value='{idx}'>{html_lib.escape(d['nombre'])} ({d['altitud']} m · mín. {d['tmin']:.1f} °C)</option>"
        for idx, d in enumerate(localidades_data)
    )
    opts_umb = "".join(
        f"<option value='{html_lib.escape(u['id'])}'>{html_lib.escape(u['nombre'])}</option>"
        for u in umbrales_js
    )

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Boletín Agrometeorológico · Callejón de Huaylas y Conchucos</title>
<style>
:root {{
  --canvas: #f5f4ef;
  --paper: #ffffff;
  --tint: #eeece5;
  --tint-soft: #f9f8f5;
  --ink: #1e2622;
  --ink-soft: #59635e;
  --accent: #1f5245;
  --accent-hover: #163d33;
  --wa-bg: #215e3b;
  --wa-hover: #18472c;
  --cold: #2b5c8f;
  --alert: #992626;
  --radius: 8px;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", Arial, sans-serif;
  font-size: 15px;
  background: var(--canvas);
  color: var(--ink);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}

.topbar {{
  background: #1b2823;
  color: #e7ece9;
  padding: 0.6rem 1.25rem;
  position: sticky;
  inset-block-start: 0;
  z-index: 20;
}}
.topbar-inner {{
  max-inline-size: 1120px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}}
.topbar-title {{ font-size: 0.88rem; font-weight: 500; color: #c8d3cd; }}
.topbar-links {{ display: flex; flex-wrap: wrap; gap: 0.35rem; }}
.modo-link {{
  color: #dce4e0;
  text-decoration: none;
  font-size: 0.84rem;
  padding: 0.35rem 0.75rem;
  border-radius: 6px;
  background: transparent;
}}
.modo-link:hover, .modo-link:focus-visible {{ background: rgb(255 255 255 / 0.1); }}
.modo-link.activo {{ background: #e7ece9; color: #1b2823; font-weight: 600; }}

main {{
  max-inline-size: 1120px;
  margin: 0 auto;
  padding: 2rem 1.25rem 3.5rem;
}}

/* Encabezado editorial limpio, sin degradados ni cajas pesadas */
.masthead {{
  padding: 0 0 1.5rem;
  margin-block-end: 1.5rem;
}}
.eyebrow {{
  font-size: 0.84rem;
  color: var(--accent);
  font-weight: 600;
  margin: 0 0 0.35rem;
}}
.masthead-row {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.75rem;
}}
.masthead h1 {{
  margin: 0;
  font-size: clamp(1.55rem, 2.6vw, 2.1rem);
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--ink);
  text-wrap: balance;
}}
.periodo-tag {{
  font-size: 0.88rem;
  color: var(--ink-soft);
}}
.resumen-editorial {{
  margin: 0.9rem 0 0;
  padding: 1rem 1.2rem;
  background: var(--paper);
  border-radius: var(--radius);
  color: var(--ink);
  font-size: 0.96rem;
}}

/* Franja de cifras sin bordes */
.stats-strip {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 1rem;
  margin-block-end: 1.75rem;
}}
.stat-item {{
  background: var(--paper);
  border-radius: var(--radius);
  padding: 1.05rem 1.2rem;
}}
.stat-title {{
  font-size: 0.84rem;
  color: var(--ink-soft);
  margin: 0;
}}
.stat-number {{
  font-size: 1.5rem;
  font-weight: 650;
  letter-spacing: -0.02em;
  margin: 0.2rem 0 0.15rem;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}}
.stat-foot {{
  font-size: 0.82rem;
  color: var(--ink-soft);
  margin: 0;
}}

/* Bloques de sección sin bordes */
.section-block {{
  background: var(--paper);
  border-radius: var(--radius);
  padding: 1.5rem 1.6rem;
  margin-block-end: 1.5rem;
}}
.section-block h2 {{
  margin: 0 0 0.3rem;
  font-size: 1.18rem;
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--ink);
  text-wrap: balance;
}}
.section-desc {{
  margin: 0 0 1.15rem;
  color: var(--ink-soft);
  font-size: 0.92rem;
  max-inline-size: 78ch;
}}
.map-figure {{
  margin: 0;
}}
.map-img {{
  inline-size: 100%;
  block-size: auto;
  display: block;
  border-radius: 4px;
}}

/* Controles limpios sin recuadros duros */
.controls-row {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 1rem;
  margin-block-end: 1.25rem;
}}
.field label {{
  display: block;
  font-size: 0.83rem;
  color: var(--ink-soft);
  margin-block-end: 0.3rem;
  font-weight: 500;
}}
.field select, .field input {{
  inline-size: 100%;
  min-block-size: 40px;
  padding: 0.45rem 0.75rem;
  border: none;
  border-radius: 6px;
  background: var(--canvas);
  color: var(--ink);
  font: inherit;
  font-size: 0.92rem;
}}
.field select:focus-visible, .field input:focus-visible {{
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}}

.explorer-layout {{
  display: grid;
  grid-template-columns: 2.15fr 1fr;
  gap: 1.5rem;
  align-items: start;
}}
@media (max-width: 860px) {{
  .explorer-layout {{ grid-template-columns: 1fr; }}
}}
.chart-area {{
  padding: 0.5rem 0;
}}
.legend-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 1.1rem;
  font-size: 0.82rem;
  color: var(--ink-soft);
  margin-block-end: 0.5rem;
}}
.leg {{ display: inline-flex; align-items: center; gap: 0.4rem; }}
.leg-line {{ inline-size: 16px; block-size: 2.5px; display: inline-block; }}

.ficha-localidad {{
  background: var(--tint-soft);
  border-radius: var(--radius);
  padding: 1.2rem 1.25rem;
}}
.ficha-localidad h3 {{
  margin: 0.45rem 0 0.1rem;
  font-size: 1.12rem;
  font-weight: 650;
}}
.ficha-datos {{
  list-style: none;
  margin: 0.85rem 0;
  padding: 0;
  font-size: 0.9rem;
}}
.ficha-datos li {{
  padding: 0.32rem 0;
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
}}
.ficha-datos li.bloque {{
  display: block;
  padding-block-start: 0.55rem;
}}
.ficha-k {{ color: var(--ink-soft); }}
.ficha-v {{ font-weight: 500; text-align: end; }}

/* Botones sobrios sin bordes */
.actions-row {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
  margin-block-start: 0.85rem;
}}
.btn, .copy-button {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-inline-size: 36px;
  min-block-size: 38px;
  padding: 0.45rem 0.95rem;
  border: none;
  border-radius: 6px;
  background: var(--tint);
  color: var(--ink);
  font: inherit;
  font-size: 0.87rem;
  font-weight: 550;
  text-decoration: none;
  cursor: pointer;
  transition: background 0.15s;
}}
.btn:hover, .copy-button:hover {{ background: #e1dfd6; }}
.btn-wa {{ background: var(--wa-bg); color: #fff; }}
.btn-wa:hover {{ background: var(--wa-hover); color: #fff; }}
.copy {{
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}}
.copy-button[data-copied] {{ background: #dceee3; color: #1b5232; }}
.copy-button[data-failed] {{ background: #fae2e2; color: #8c2020; }}
.tip {{
  font-size: 0.8rem;
  font-weight: 550;
  color: #1b5232;
  opacity: 0;
  transition: opacity 0.15s;
}}
.copy-button[data-copied] + .tip,
.copy-button[data-failed] + .tip {{ opacity: 1; }}
.copy-button[data-failed] + .tip {{ color: #8c2020; }}

/* Pestañas limpias */
.tablist {{
  display: flex;
  overflow-x: auto;
  gap: 1.25rem;
}}
[role="tab"] {{
  position: relative;
  flex: none;
  background: transparent;
  border: none;
  padding: 0.5rem 0.1rem;
  font: inherit;
  font-size: 0.94rem;
  font-weight: 550;
  color: var(--ink-soft);
  cursor: pointer;
  min-block-size: 40px;
}}
[role="tab"][aria-selected="true"] {{ color: var(--accent); }}
[role="tab"][aria-selected="true"]::after {{
  content: "";
  position: absolute;
  inset: auto 0 0;
  border-block-end: 2px solid var(--accent);
}}
.panel-inner {{ padding-block-start: 0.9rem; }}
.msg-sheet {{
  background: var(--tint-soft);
  border-radius: 6px;
  padding: 1.05rem 1.15rem;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 0.92rem;
  line-height: 1.6;
  margin: 0;
  color: var(--ink);
}}

/* Tablas sin bordes de celda ni cuadrículas */
.split-sections {{
  display: grid;
  grid-template-columns: 1.35fr 1fr;
  gap: 1.5rem;
  margin-block-end: 1.5rem;
}}
@media (max-width: 900px) {{
  .split-sections {{ grid-template-columns: 1fr; }}
}}
.table-wrapper {{
  overflow: auto;
  max-inline-size: 100%;
  max-block-size: min(560px, 78vh);
  container-type: inline-size;
}}
table {{
  inline-size: 100%;
  border-collapse: collapse;
  border: none;
  font-size: 0.89rem;
}}
caption {{
  text-align: start;
  font-size: 1.08rem;
  font-weight: 650;
  padding: 0 0 0.75rem;
  color: var(--ink);
}}
th, td {{
  padding: 0.65rem 0.75rem;
  border: none;
  text-align: start;
  vertical-align: top;
}}
thead {{
  position: sticky;
  inset-block-start: 0;
  z-index: 2;
}}
thead th {{
  background: var(--tint-soft);
  color: var(--ink-soft);
  font-weight: 550;
  font-size: 0.82rem;
  white-space: nowrap;
}}
tbody tr:nth-child(even) td,
tbody tr:nth-child(even) th {{
  background: var(--tint-soft);
}}
tbody tr:nth-child(odd) td,
tbody tr:nth-child(odd) th {{
  background: var(--paper);
}}
tbody th {{
  position: sticky;
  inset-inline-start: 0;
  z-index: 1;
  font-weight: 550;
}}
tbody tr:hover td, tbody tr:hover th {{ background: #eef3f0; }}
tbody tr.selected-row td, tbody tr.selected-row th {{ background: #e4efe9; }}

.num {{ text-align: end; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.strong {{ font-weight: 600; color: var(--ink); }}
.meta-sub {{ display: block; font-size: 0.77rem; color: var(--ink-soft); font-weight: 400; }}
.loc-link {{
  background: none;
  border: none;
  padding: 0;
  color: var(--accent);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  text-align: start;
}}
.loc-link:hover {{ text-decoration: underline; }}

.estado-tag, .tag {{
  display: inline-block;
  padding: 0.18rem 0.55rem;
  border-radius: 4px;
  font-size: 0.79rem;
  font-weight: 550;
  white-space: nowrap;
}}
.tag-neutral {{ background: var(--tint); color: var(--ink-soft); }}
.tag-warn {{ background: #faeaea; color: #992626; }}

.nota-pie {{
  margin: 0.9rem 0 0;
  font-size: 0.82rem;
  color: var(--ink-soft);
}}

@container (width < 640px) {{
  table.loc-table, table.loc-table thead, table.loc-table tbody,
  table.loc-table tr, table.loc-table th, table.loc-table td {{
    display: block;
    text-align: start;
  }}
  table.loc-table thead {{ display: none; }}
  table.loc-table tr {{
    margin-block-end: 0.85rem;
    border-radius: 6px;
    padding: 0.35rem 0;
    background: var(--tint-soft);
  }}
  table.loc-table tbody th {{
    position: static;
    background: transparent !important;
    padding-block-end: 0.25rem;
  }}
  table.loc-table tbody td {{ background: transparent !important; padding-block: 0.3rem; }}
  table.loc-table {{
    --label-2: "Altitud";
    --label-3: "Mínima 3 km";
    --label-4: "GFS 27 km";
    --label-5: "Viento máx.";
    --label-6: "Helada";
    --label-7: "Cultivos";
    --label-8: "Alpacas";
    --label-9: "Acción";
    --label-10: "Fumigación";
  }}
  table.loc-table td:nth-child(2)::before {{ content: var(--label-2) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(3)::before {{ content: var(--label-3) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(4)::before {{ content: var(--label-4) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(5)::before {{ content: var(--label-5) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(6)::before {{ content: var(--label-6) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(7)::before {{ content: var(--label-7) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(8)::before {{ content: var(--label-8) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(9)::before {{ content: var(--label-9) ": "; color: var(--ink-soft); }}
  table.loc-table td:nth-child(10)::before {{ content: var(--label-10) ": "; color: var(--ink-soft); }}
}}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ transition: none !important; animation: none !important; }}
}}
</style>
</head>
<body>
{barra_servidor}
<main>
  <header class="masthead">
    <p class="eyebrow">Boletín agrometeorológico regional · Áncash</p>
    <div class="masthead-row">
      <h1>Pronóstico de heladas y viento a 3 km</h1>
      <span class="periodo-tag">{html_lib.escape(periodo)} · {html_lib.escape(fuente_label)}</span>
    </div>
    <div class="resumen-editorial">{html_lib.escape(resumen)}</div>
  </header>

  <section class="stats-strip" aria-label="Resumen numérico del periodo">
    <div class="stat-item">
      <p class="stat-title">Localidades con helada (≤ 0 °C)</p>
      <p class="stat-number">{n_helada_loc} de {len(localidades_data)}</p>
      <p class="stat-foot">Mínima en {html_lib.escape(loc_mas_fria['nombre'])} ({loc_mas_fria['tmin']:.1f} °C)</p>
    </div>
    <div class="stat-item">
      <p class="stat-title">Superficie agrícola y puna expuesta</p>
      <p class="stat-number">{km2_total_riesgo:,.0f} km²</p>
      <p class="stat-foot">{n_cult_loc} puntos con alerta agrícola · {n_alp_loc} en puna</p>
    </div>
    <div class="stat-item">
      <p class="stat-title">Ajuste máximo por relieve (3 km vs 27 km)</p>
      <p class="stat-number">{max_corr['delta_gfs']:+.1f} °C</p>
      <p class="stat-foot">Registrado en {html_lib.escape(max_corr['nombre'])} ({max_corr['altitud']} m)</p>
    </div>
    <div class="stat-item">
      <p class="stat-title">Resolución espacial</p>
      <p class="stat-number">3 km × 3 km</p>
      <p class="stat-foot">Callejón de Huaylas, Conchucos y Cordillera Blanca</p>
    </div>
  </section>

  <section class="section-block" aria-labelledby="sec-mapas">
    <h2 id="sec-mapas">Distribución espacial de temperatura mínima, heladas y viento</h2>
    <p class="section-desc">Comparación entre el pronóstico global GFS (~27 km, que promedia valles con cumbres) y la reducción de escala a 3 km sobre la topografía local.</p>
    <figure class="map-figure">
      <img class="map-img" src="data:image/png;base64,{mapa_b64}" alt="Mapas comparativos de temperatura mínima GFS a 27 km, pronóstico a 3 km, extensión de helada sobre el relieve y viento máximo">
    </figure>
  </section>

  <section class="section-block" aria-labelledby="sec-explorador">
    <h2 id="sec-explorador">Evolución horaria por localidad y cultivo</h2>
    <p class="section-desc">Consulte la marcha horaria de temperatura y viento en cada comunidad para identificar la hora crítica de enfriamiento nocturno y los tramos diurnos aptos para aplicación foliar.</p>

    <div class="controls-row">
      <div class="field">
        <label for="sel-loc">Localidad o zona altoandina</label>
        <select id="sel-loc">{opts_loc}</select>
      </div>
      <div class="field">
        <label for="sel-umb">Umbral de referencia agronómica</label>
        <select id="sel-umb">{opts_umb}</select>
      </div>
    </div>

    <div class="explorer-layout">
      <div class="chart-area">
        <div class="legend-row" aria-hidden="true">
          <span class="leg"><span class="leg-line" style="background:#1f5245"></span> Pronóstico local (3 km)</span>
          <span class="leg"><span class="leg-line" style="border-top:2px dashed #8a948f"></span> GFS global (27 km)</span>
          <span class="leg"><span class="leg-line" style="background:#992626"></span> Umbral de alerta</span>
          <span class="leg"><span class="leg-line" style="background:#d6eadf;height:9px"></span> Ventana para fumigar</span>
        </div>
        <div id="svg-chart-wrap" role="img" aria-label="Serie horaria de temperatura y viento de la localidad seleccionada"></div>
      </div>

      <aside class="ficha-localidad" id="loc-card" aria-live="polite"></aside>
    </div>
  </section>

  <div class="split-sections">
    <section class="section-block" style="margin-block-end:0" aria-labelledby="cap-cultivos">
      <div tabindex="0" role="region" aria-labelledby="cap-cultivos" class="table-wrapper">
        <table>
          <caption id="cap-cultivos">Superficie expuesta por cultivo y pastoreo</caption>
          <thead>
            <tr>
              <th scope="col">Cultivo o uso</th>
              <th scope="col">Umbral aire</th>
              <th scope="col" class="num">Área del piso</th>
              <th scope="col" class="num">En riesgo</th>
              <th scope="col" class="num">Proporción</th>
            </tr>
          </thead>
          <tbody>{filas_area_html}</tbody>
        </table>
      </div>
    </section>

    <section class="section-block" style="margin-block-end:0" aria-labelledby="cap-pisos">
      <div tabindex="0" role="region" aria-labelledby="cap-pisos" class="table-wrapper">
        <table>
          <caption id="cap-pisos">Incidencia de helada por piso altitudinal</caption>
          <thead>
            <tr>
              <th scope="col">Piso ecológico</th>
              <th scope="col" class="num">Área ≤ 0 °C</th>
              <th scope="col" class="num">Mínima del piso</th>
            </tr>
          </thead>
          <tbody>{filas_pisos_html}</tbody>
        </table>
      </div>
    </section>
  </div>

  <section class="section-block" aria-labelledby="sec-tabla-loc">
    <h2 id="sec-tabla-loc">Pronóstico y recomendaciones por comunidad</h2>
    <p class="section-desc">Seleccione el nombre de cualquier comunidad para cargar su curva horaria arriba.</p>

    <div class="controls-row" role="search" aria-label="Filtrar localidades">
      <div class="field">
        <label for="f-texto">Buscar localidad</label>
        <input id="f-texto" type="search" placeholder="Huaraz, Caraz, Cátac, Vicos…">
      </div>
      <div class="field">
        <label for="f-cultivo">Cultivo o actividad</label>
        <select id="f-cultivo">
          <option value="">Todos</option>
          <option value="maíz">Maíz</option>
          <option value="papa">Papa</option>
          <option value="haba">Haba</option>
          <option value="quinua">Quinua</option>
          <option value="oca y olluco">Oca y olluco</option>
          <option value="alpacas">Alpacas (puna)</option>
        </select>
      </div>
      <div class="field">
        <label for="f-modo">Filtro operativo</label>
        <select id="f-modo">
          <option value="todos">Todas las localidades</option>
          <option value="alerta">Solo con riesgo o alerta</option>
          <option value="fumigar">Con horas aptas para fumigar</option>
        </select>
      </div>
    </div>

    <div tabindex="0" role="region" aria-labelledby="cap-localidades" class="table-wrapper">
      <table class="loc-table" id="tabla-loc">
        <caption id="cap-localidades" style="font-size:0.95rem;font-weight:550;color:var(--ink-soft)">Resumen de las 19 localidades monitoreadas</caption>
        <thead>
          <tr>
            <th scope="col">Localidad</th>
            <th scope="col" class="num">Altitud</th>
            <th scope="col" class="num">Mínima (3 km)</th>
            <th scope="col" class="num">GFS (27 km)</th>
            <th scope="col" class="num">Viento máx.</th>
            <th scope="col">Riesgo</th>
            <th scope="col">Cultivos expuestos</th>
            <th scope="col">Puna</th>
            <th scope="col">Recomendación</th>
            <th scope="col">Fumigación</th>
          </tr>
        </thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>
    <p class="nota-pie">
      Criterio agronómico: en noches despejadas la hoja puede enfriarse ~2 °C por debajo de la temperatura del aire a 2 m, por lo que la alerta preventiva se activa con T aire ≤ umbral de daño + 2 °C (maíz: +2 °C; papa, haba y quinua en floración: 0 °C; oca y olluco: −1 °C; crías de alpaca: −5 °C, o −2 °C con viento ≥ 6 m/s).
    </p>
  </section>

  <section class="section-block" aria-labelledby="sec-difusion">
    <h2 id="sec-difusion">Comunicado para WhatsApp y radio comunal</h2>
    <p class="section-desc">Texto redactado en lenguaje directo para reenviar a comisiones de regantes, agencias agrarias y emisoras locales.</p>

    <div class="tabs">
      <div class="tablist" role="tablist" focusgroup="tablist nomemory" aria-label="Idioma del comunicado">
        <button type="button" role="tab" id="tab-es" aria-selected="true" focusgroupstart>Castellano</button>
        <button type="button" role="tab" id="tab-qu" aria-selected="false">Quechua (Áncash)</button>
      </div>

      <div role="tabpanel" id="panel-es" aria-labelledby="tab-es">
        <div class="panel-inner">
          <div class="msg-sheet" id="msg-es">{html_lib.escape(msg_es)}</div>
          <div class="actions-row">
            <span class="copy">
              <button type="button" class="copy-button" command="--copy" commandfor="msg-es">Copiar texto</button>
              <span class="tip" role="status"></span>
            </span>
            <a class="btn btn-wa" href="{wa_es_url}" target="_blank" rel="noopener noreferrer">Compartir por WhatsApp</a>
            <button type="button" class="btn" data-speak="msg-es">Escuchar lectura</button>
          </div>
        </div>
      </div>

      <div role="tabpanel" id="panel-qu" aria-labelledby="tab-qu" hidden="until-found">
        <div class="panel-inner">
          <div class="msg-sheet" id="msg-qu">{html_lib.escape(msg_qu)}</div>
          <div class="actions-row">
            <span class="copy">
              <button type="button" class="copy-button" command="--copy" commandfor="msg-qu">Copiar texto en quechua</button>
              <span class="tip" role="status"></span>
            </span>
            <a class="btn btn-wa" href="{wa_qu_url}" target="_blank" rel="noopener noreferrer">Compartir por WhatsApp</a>
          </div>
        </div>
      </div>
    </div>
  </section>
</main>

<script>
const DATA = {payload_js};

// 1. Copia accesible al portapapeles
const copyTimers = new WeakMap();
let lastAnnouncement = '';

function legacyCopy(text) {{
  const prev = document.activeElement;
  const ta = Object.assign(document.createElement('textarea'), {{ value: text }});
  ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(ta);
  ta.select();
  try {{
    return document.execCommand('copy');
  }} finally {{
    ta.remove();
    prev?.focus({{ preventScroll: true }});
  }}
}}

function reportCopy(button, ok) {{
  const tip = button.nextElementSibling;
  if (!tip) return;
  clearTimeout(copyTimers.get(button));
  button.removeAttribute('data-copied');
  button.removeAttribute('data-failed');
  let msg = ok ? 'Copiado' : 'No se pudo copiar';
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
  }}, 2200));
}}

async function handleCopy(button, target) {{
  const text = target.matches('input, textarea') ? target.value : target.innerText.trim();
  if (!text) return;
  try {{
    await navigator.clipboard.writeText(text);
    reportCopy(button, true);
  }} catch {{
    reportCopy(button, legacyCopy(text));
  }}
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

// 2. Pestañas accesibles
const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
const panels = [document.getElementById('panel-es'), document.getElementById('panel-qu')];

function selectTab(selected) {{
  tabs.forEach((t, i) => {{
    const active = t === selected;
    t.setAttribute('aria-selected', active ? 'true' : 'false');
    t.toggleAttribute('focusgroupstart', active);
    if (active) panels[i].removeAttribute('hidden');
    else panels[i].setAttribute('hidden', 'until-found');
  }});
}}

tabs.forEach((t, idx) => {{
  t.addEventListener('click', () => selectTab(t));
  t.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {{
      e.preventDefault();
      const next = tabs[(idx + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      next.focus();
      selectTab(next);
    }}
  }});
  panels[idx].addEventListener('beforematch', () => selectTab(t));
}});

// 3. Lectura por voz
document.querySelectorAll('[data-speak]').forEach((btn) => {{
  btn.addEventListener('click', () => {{
    if (!('speechSynthesis' in window)) return;
    if (window.speechSynthesis.speaking) {{
      window.speechSynthesis.cancel();
      return;
    }}
    const txt = document.getElementById(btn.dataset.speak)?.innerText || '';
    const ut = new SpeechSynthesisUtterance(txt);
    ut.lang = 'es-PE';
    ut.rate = 0.96;
    window.speechSynthesis.speak(ut);
  }});
}});

// 4. Gráfico SVG horario limpio
const selLoc = document.getElementById('sel-loc');
const selUmb = document.getElementById('sel-umb');
const chartWrap = document.getElementById('svg-chart-wrap');
const locCard = document.getElementById('loc-card');

function renderExplorer() {{
  const idx = Number(selLoc.value) || 0;
  const d = DATA.localidades[idx];
  const umbObj = DATA.umbrales.find((u) => u.id === selUmb.value) || DATA.umbrales[0];
  const umb = umbObj.umbral_aire;

  document.querySelectorAll('#tabla-loc tbody tr').forEach((tr) => {{
    tr.classList.toggle('selected-row', Number(tr.dataset.idx) === idx);
  }});

  const N = d.horas.length;
  const W = 680, H = 295;
  const padL = 42, padR = 16, padT = 16, padB = 44;
  const plotW = W - padL - padR;
  const plotH = 182;
  const windTop = padT + plotH + 22;
  const windH = 34;

  const allT = [...d.t_3km, ...d.t_gfs, umb, 0];
  const tMin = Math.floor(Math.min(...allT) - 1.5);
  const tMax = Math.ceil(Math.max(...allT) + 1.5);
  const xOf = (k) => padL + (k / Math.max(N - 1, 1)) * plotW;
  const yOf = (val) => padT + ((tMax - val) / Math.max(tMax - tMin, 1)) * plotH;

  let gridSvg = '';
  const stepT = (tMax - tMin) > 22 ? 5 : 3;
  for (let tv = Math.ceil(tMin / stepT) * stepT; tv <= tMax; tv += stepT) {{
    const yy = yOf(tv).toFixed(1);
    gridSvg += `<line x1="${{padL}}" y1="${{yy}}" x2="${{W - padR}}" y2="${{yy}}" stroke="#eceae3" stroke-width="1"/>`;
    gridSvg += `<text x="${{padL - 8}}" y="${{Number(yy) + 4}}" text-anchor="end" font-size="11" fill="#59635e">${{tv}}°</text>`;
  }}

  let fumSvg = '';
  const stepW = plotW / Math.max(N - 1, 1);
  d.fum_mask.forEach((ok, k) => {{
    if (ok) {{
      const xx = Math.max(padL, xOf(k) - stepW * 0.45);
      const ww = Math.min(stepW * 0.9, W - padR - xx);
      fumSvg += `<rect x="${{xx.toFixed(1)}}" y="${{padT}}" width="${{Math.max(ww, 3).toFixed(1)}}" height="${{plotH}}" fill="#d6eadf" opacity="0.7"/>`;
    }}
  }});

  const yZero = yOf(0).toFixed(1);
  const yUmb = yOf(umb).toFixed(1);
  let umbSvg = `<line x1="${{padL}}" y1="${{yZero}}" x2="${{W - padR}}" y2="${{yZero}}" stroke="#94a3b8" stroke-dasharray="3,3" stroke-width="1"/>`;
  umbSvg += `<line x1="${{padL}}" y1="${{yUmb}}" x2="${{W - padR}}" y2="${{yUmb}}" stroke="#992626" stroke-width="1.3"/>`;
  umbSvg += `<text x="${{W - padR - 2}}" y="${{Number(yUmb) - 5}}" text-anchor="end" font-size="10.5" fill="#992626">Umbral ${{umb > 0 ? '+' + umb : umb}} °C</text>`;

  const pts3km = d.t_3km.map((v, k) => `${{xOf(k).toFixed(1)}},${{yOf(v).toFixed(1)}}`).join(' ');
  const ptsGfs = d.t_gfs.map((v, k) => `${{xOf(k).toFixed(1)}},${{yOf(v).toFixed(1)}}`).join(' ');

  const wMaxScale = Math.max(8, ...d.w_3km);
  let windSvg = `<text x="${{padL - 8}}" y="${{windTop + 14}}" text-anchor="end" font-size="10" fill="#59635e">Viento</text>`;
  d.w_3km.forEach((wv, k) => {{
    const bh = (wv / wMaxScale) * windH;
    const xx = xOf(k) - Math.max(stepW * 0.3, 1.5);
    const col = wv >= 6 ? '#a84b14' : (wv < 3 ? '#2f6f58' : '#8a948f');
    windSvg += `<rect x="${{xx.toFixed(1)}}" y="${{(windTop + windH - bh).toFixed(1)}}" width="${{Math.max(stepW * 0.6, 2.2).toFixed(1)}}" height="${{bh.toFixed(1)}}" fill="${{col}}" opacity="0.78"><title>${{d.horas[k]}}: ${{d.t_3km[k].toFixed(1)}} °C (GFS ${{d.t_gfs[k].toFixed(1)}} °C) · Viento ${{wv.toFixed(1)}} m/s · Humedad ${{d.rh_3km[k].toFixed(0)}} %</title></rect>`;
  }});

  let xLabels = '';
  const stride = Math.max(1, Math.round(N / 8));
  for (let k = 0; k < N; k += stride) {{
    const xx = xOf(k).toFixed(1);
    xLabels += `<text x="${{xx}}" y="${{H - 8}}" text-anchor="middle" font-size="10.5" fill="#59635e">${{d.horas[k]}}</text>`;
  }}

  const kMin = d.kmin;
  const xMin = xOf(kMin).toFixed(1), yMin = yOf(d.t_3km[kMin]).toFixed(1);

  chartWrap.innerHTML = `
    <svg viewBox="0 0 ${{W}} ${{H}}" width="100%" height="auto" style="display:block;overflow:visible">
      ${{fumSvg}}
      ${{gridSvg}}
      ${{umbSvg}}
      <polyline fill="none" stroke="#8a948f" stroke-width="1.6" stroke-dasharray="5,4" points="${{ptsGfs}}"/>
      <polyline fill="none" stroke="#1f5245" stroke-width="2.4" points="${{pts3km}}"/>
      <circle cx="${{xMin}}" cy="${{yMin}}" r="4" fill="#992626"/>
      <text x="${{xMin}}" y="${{Math.max(12, Number(yMin) - 8)}}" text-anchor="middle" font-size="11" font-weight="600" fill="#992626">${{d.tmin.toFixed(1)}} °C</text>
      ${{windSvg}}
      ${{xLabels}}
    </svg>`;

  const cultHtml = d.cultivos.length ? d.cultivos.join(', ') : 'Sin daño previsto';
  const fumHtml = d.fumigar.length ? d.fumigar.slice(0, 4).join(', ') : 'Sin ventana óptima';
  const msgLocal = `Boletín AgroHelada Andes · ${{d.nombre}} (${{d.altitud}} m)\\n` +
    `Mínima prevista (3 km): ${{d.tmin.toFixed(1)}} °C (${{d.hora_min}}) · Riesgo ${{d.nivel.toLowerCase()}}\\n` +
    `Cultivos expuestos: ${{cultHtml}}` + (d.alpacas ? ` · Alpacas: ${{d.alpacas.toLowerCase()}}` : '') + `\\n` +
    `Recomendación: ${{d.que_hacer}}\\n` +
    `Horas para fumigar: ${{fumHtml}}`;
  const waLoc = 'https://wa.me/?text=' + encodeURIComponent(msgLocal);

  locCard.innerHTML = `
    <span class="estado-tag" style="color:${{d.fg}};background:${{d.bg}}">Riesgo ${{d.nivel.toLowerCase()}}</span>
    <h3>${{d.nombre}}</h3>
    <div style="font-size:0.83rem;color:var(--ink-soft)">${{d.altitud}} m · ${{d.piso}}</div>
    <ul class="ficha-datos">
      <li><span class="ficha-k">Mínima prevista (3 km)</span><span class="ficha-v">${{d.tmin.toFixed(1)}} °C (${{d.hora_min}})</span></li>
      <li><span class="ficha-k">Temperatura en hoja</span><span class="ficha-v">~${{(d.tmin - 2).toFixed(1)}} °C</span></li>
      <li><span class="ficha-k">Referencia GFS (27 km)</span><span class="ficha-v">${{d.tmin_gfs.toFixed(1)}} °C (${{d.delta_gfs >= 0 ? '+' : ''}}${{d.delta_gfs.toFixed(1)}} °C)</span></li>
      <li><span class="ficha-k">Viento máx. / Humedad</span><span class="ficha-v">${{d.wmax.toFixed(1)}} m/s · ${{d.rh_mean.toFixed(0)}} %</span></li>
      <li><span class="ficha-k">Cultivos expuestos</span><span class="ficha-v">${{cultHtml}}</span></li>
      ${{d.alpacas ? `<li><span class="ficha-k">Crías de alpaca</span><span class="ficha-v">${{d.alpacas.toLowerCase()}}</span></li>` : ''}}
      <li class="bloque"><span class="ficha-k" style="display:block;margin-bottom:0.15rem">Recomendación de manejo</span><span style="font-weight:500">${{d.que_hacer}}</span></li>
      <li class="bloque"><span class="ficha-k" style="display:block;margin-bottom:0.15rem">Horas aptas para fumigar</span><span>${{fumHtml}}</span></li>
    </ul>
    <div class="actions-row">
      <a class="btn btn-wa" href="${{waLoc}}" target="_blank" rel="noopener noreferrer">Enviar aviso de ${{d.nombre}} por WhatsApp</a>
    </div>`;
}}

selLoc.addEventListener('change', renderExplorer);
selUmb.addEventListener('change', renderExplorer);

document.querySelectorAll('[data-select-loc]').forEach((btn) => {{
  btn.addEventListener('click', () => {{
    selLoc.value = btn.dataset.selectLoc;
    renderExplorer();
    document.getElementById('sec-explorador').scrollIntoView({{ behavior: 'smooth', block: 'nearest' }});
  }});
}});

// 5. Filtros de la tabla
const fTexto = document.getElementById('f-texto');
const fCultivo = document.getElementById('f-cultivo');
const fModo = document.getElementById('f-modo');

function aplicarFiltros() {{
  const q = fTexto.value.trim().toLowerCase();
  const c = fCultivo.value.toLowerCase();
  const m = fModo.value;
  document.querySelectorAll('#tabla-loc tbody tr').forEach((tr) => {{
    const okTxt = !q || tr.dataset.nombre.includes(q);
    const okCult = !c || tr.dataset.cultivos.includes(c);
    const okModo = m === 'todos' || (m === 'alerta' && tr.dataset.alerta === '1') || (m === 'fumigar' && tr.dataset.fum === '1');
    tr.hidden = !(okTxt && okCult && okModo);
  }});
}}

fTexto.addEventListener('input', aplicarFiltros);
fCultivo.addEventListener('change', aplicarFiltros);
fModo.addEventListener('change', aplicarFiltros);

const idxInicial = DATA.localidades.reduce((best, cur, i, arr) => cur.tmin < arr[best].tmin ? i : best, 0);
selLoc.value = String(idxInicial);
renderExplorer();
</script>
</body>
</html>"""
