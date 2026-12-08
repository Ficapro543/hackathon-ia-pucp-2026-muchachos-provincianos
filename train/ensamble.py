"""Carga el modelo final (ensamble) descrito en models/ensamble.json. Lo usan el notebook y el producto."""
import json
from pathlib import Path
import numpy as np
from modelo_core import EOFRegressor, windows

class Ensamble:
    def __init__(self, miembros):
        self.miembros = miembros            # lista de (modelo, peso)
        tot = sum(p for _, p in miembros); self.miembros = [(m, p / tot) for m, p in miembros]

    def predict(self, X, times):
        """X: (N,17,13,4) GFS en unidades físicas, times 'YYYYMMDDHH' UTC -> (N,70,35,4), fila 0 = sur."""
        P = 0
        for m, p in self.miembros:
            P = P + p * m.predict(windows(X, times, m.lags), times)
        P = np.asarray(P, np.float32); P[..., 0] = np.clip(P[..., 0], 0, 100)
        return P

def cargar_ensamble(carpeta_models, static):
    carpeta_models = Path(carpeta_models)
    cfg = json.loads((carpeta_models / 'ensamble.json').read_text())
    miembros = []
    for c in cfg['miembros']:
        if c['tipo'] == 'eof':
            m = EOFRegressor.load(carpeta_models / c['archivo'])
        else:
            from modelo_cnn import CNNModel
            m = CNNModel.load(carpeta_models / c['archivo'], static)
        miembros.append((m, c['peso']))
    return Ensamble(miembros)
