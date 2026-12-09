"""
Reglas de decisión de AgroHelada Andes: convierten la salida a 3 km del modelo en acciones por piso ecológico.

Los umbrales son referenciales (temperatura del aire a 2 m a partir de la cual se esperan daños) y se pueden
ajustar con la agencia agraria local. La temperatura en la superficie de la hoja suele ser 1–2 °C menor que
la del aire en noches despejadas, por eso usamos márgenes conservadores.
"""

# En noches despejadas (helada radiativa) la hoja queda ~2 °C más fría que el aire a 2 m que predice el modelo,
# así que alertamos cuando T_aire <= umbral_de_daño_en_hoja + MARGEN_HOJA.
MARGEN_HOJA = 2.0

# Cultivos típicos por piso ecológico del Callejón de Huaylas / Conchucos:
# (nombre, altitud mín, altitud máx, umbral de daño en la planta °C)
CULTIVOS = [
    ("maíz",         1800, 3400,  0.0),
    ("haba",         2500, 3800, -2.0),
    ("papa",         2500, 4200, -2.0),
    ("quinua",       2500, 3900, -2.0),   # en floración; fuera de ella resiste más
    ("oca y olluco", 3000, 4000, -3.0),
]

# Ganadería altoandina (alpacas, ovinos) en las punas
PUNA_MIN = 3900          # m
ALPACA_HELADA = -5.0     # °C: riesgo para crías recién nacidas
ALPACA_VIENTO = 6.0      # m/s: con viento, el frío se siente mucho más


def cultivos_en_riesgo(altitud, tmin):
    """Cultivos de ese piso ecológico cuya temperatura mínima prevista baja de su umbral."""
    return [n for n, amin, amax, umbral in CULTIVOS if amin <= altitud <= amax and tmin <= umbral + MARGEN_HOJA]


def alerta_alpacas(altitud, tmin, viento_max):
    if altitud < PUNA_MIN:
        return None
    if tmin <= ALPACA_HELADA or (tmin <= -2 and viento_max >= ALPACA_VIENTO):
        return "ALERTA"
    if tmin <= 0:
        return "ATENCIÓN"
    return None


def que_hacer(cultivos, alpacas):
    acciones = []
    if cultivos:
        acciones.append("regar por la tarde (el suelo húmedo guarda calor)")
        if any(c in cultivos for c in ("papa", "haba", "oca y olluco")):
            acciones.append("aporcar y cubrir almácigos con paja o plástico")
        if "maíz" in cultivos:
            acciones.append("no regar de noche ni fumigar antes de la helada")
    if alpacas:
        acciones.append("encerrar a las crías en cobertizo antes del anochecer y darles agua tibia")
    return "; ".join(acciones) or "—"


# ---- Mensaje en quechua (variedad de Áncash) ----------------------------------------------
# Traducción referencial y breve, pensada para leerse en voz alta en la radio o en el grupo de WhatsApp de la
# comunidad. Debe validarse con hablantes de cada zona antes de usarla en campo.
QU_TITULO = "QASA WILLAKUY · AgroHelada Andes"
QU_HELADA = "qasa chayamunqa"         # «llegará la helada»
QU_REGAR = "Chakrata chawpi punchaw qarpay."               # «Riega la chacra al mediodía/tarde.»
QU_CUBRIR = "Malqikunata ichhuwan qatay."                   # «Cubre los almácigos con paja.»
QU_ALPACA = "Uña paquchakunata tutapa wasiman wichqay."     # «Encierra a las crías de alpaca de noche.»
QU_SIN = "Mana qasa kanqachu."                              # «No habrá helada.»


def mensaje_quechua(alertas):
    """alertas: lista de (localidad, tmin, hora, cultivos, alpacas)."""
    lineas = [QU_TITULO]
    if not alertas:
        return "\n".join(lineas + [QU_SIN])
    for loc, tmin, hora, cult, alp in alertas:
        lineas.append(f"❄️ {loc}: {QU_HELADA} ({tmin:.1f} °C, {hora})")
    lineas.append(QU_REGAR)
    if any(c for _, _, _, c, _ in alertas):
        lineas.append(QU_CUBRIR)
    if any(a for *_, a in alertas):
        lineas.append(QU_ALPACA)
    lineas.append("(Traducción referencial: validar con hablantes de la zona.)")
    return "\n".join(lineas)


def area_en_riesgo(dem, tminmap, km2_celda=9.0):
    """km² de cada piso de cultivo (por altitud) donde la T mínima baja del umbral del cultivo."""
    import numpy as np
    out = []
    for n, amin, amax, umbral in CULTIVOS:
        banda = (dem >= amin) & (dem <= amax)
        out.append((n, umbral + MARGEN_HOJA, float(banda.sum() * km2_celda), float((banda & (tminmap <= umbral + MARGEN_HOJA)).sum() * km2_celda)))
    puna = dem >= PUNA_MIN
    out.append(("pastos de puna (alpacas)", ALPACA_HELADA, float(puna.sum() * km2_celda),
                float((puna & (tminmap <= ALPACA_HELADA)).sum() * km2_celda)))
    return out
