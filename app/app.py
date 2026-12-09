"""Aplicativo web interactivo por parcela · AgroHelada Andes (Muchachos Provincianos).

Ejecuta el ensamble oficial entrenado (`models/ensamble.json`) sobre el pronóstico GFS actual
de Open-Meteo (`app/gfs_forecast.py`) y sirve el mapa vivo de 2 450 parcelas (3x3 km) con
deslizador de 48 horas, etapas fenológicas del cultivo y estimación de pérdida evitable en S/.

Uso en local (1 comando):
    python app/app.py
    python app/app.py --modo invierno          # inicia en el episodio de helada de estación seca
    python app/app.py --exportar               # guarda además app/salidas/aplicativo_parcela.html offline
"""
import argparse
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request, Response

APP_DIR = Path(__file__).resolve().parent
RAIZ = APP_DIR.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from motor_parcela import cargar_recursos, cargar_escenario_gfs, construir_paquete_interactivo  # noqa: E402
from vista_parcela import render_aplicativo_html                                                # noqa: E402


def crear_flask_app(modo_inicial="actual", horas=48):
    app = Flask(__name__)
    static, modelo = cargar_recursos()
    cache_paquetes = {}

    def obtener_paquete(modo, refrescar=False):
        if refrescar or modo not in cache_paquetes:
            X, times, fuente, modo_ef = cargar_escenario_gfs(modo=modo, horas=horas)
            cache_paquetes[modo] = construir_paquete_interactivo(X, times, static, modelo, fuente, modo_ef)
        return cache_paquetes[modo]

    # Pre-calentar escenario inicial
    obtener_paquete(modo_inicial)

    @app.get("/")
    def index():
        modo = request.args.get("modo", modo_inicial)
        if modo not in ("actual", "invierno", "demo"):
            modo = modo_inicial
        pkg = obtener_paquete(modo)
        return Response(render_aplicativo_html(pkg, modo_estatico=False), mimetype="text/html; charset=utf-8")

    @app.get("/api/escenario")
    def api_escenario():
        modo = request.args.get("modo", "actual")
        if modo not in ("actual", "invierno", "demo"):
            modo = "actual"
        refrescar = request.args.get("refrescar") == "1"
        return jsonify(obtener_paquete(modo, refrescar=refrescar))

    return app, obtener_paquete


def main():
    ap = argparse.ArgumentParser(description="AgroHelada Andes · Aplicativo web interactivo por parcela (3 km)")
    ap.add_argument("--modo", choices=["actual", "invierno", "demo"], default="actual",
                    help="Escenario inicial (actual = GFS Open-Meteo en vivo; invierno = episodio de helada en jul)")
    ap.add_argument("--horas", type=int, default=48)
    ap.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", "8000")))
    ap.add_argument("--exportar", action="store_true",
                    help="Guarda una copia HTML autocontenida en app/salidas/aplicativo_parcela.html y termina")
    args = ap.parse_args()

    if args.exportar:
        static, modelo = cargar_recursos()
        X, times, fuente, modo_ef = cargar_escenario_gfs(modo=args.modo, horas=args.horas)
        pkg = construir_paquete_interactivo(X, times, static, modelo, fuente, modo_ef)
        out_dir = APP_DIR / "salidas"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "aplicativo_parcela.html"
        out_file.write_text(render_aplicativo_html(pkg, modo_estatico=True), encoding="utf-8")
        print(f"Aplicativo interactivo exportado en: {out_file}")
        return

    flask_app, _ = crear_flask_app(modo_inicial=args.modo, horas=args.horas)
    print(f"AgroHelada Andes (2 450 parcelas a 3 km) activo en: http://{args.host}:{args.puerto}")
    flask_app.run(host=args.host, port=args.puerto, debug=False)


if __name__ == "__main__":
    main()
