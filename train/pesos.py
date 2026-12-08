"""Guardar/cargar pesos partidos en trozos de <3.5 MB (para subirlos a GitHub desde el navegador).
`models/x.npz` puede existir entero o como `models/x.npz.part00`, `.part01`, ..."""
import glob, io, os

TROZO = 3_400_000

def guardar_partido(data: bytes, path):
    path = str(path)
    for f in glob.glob(path + '.part*'):
        os.remove(f)
    if len(data) <= TROZO:
        open(path, 'wb').write(data); return [path]
    if os.path.exists(path):
        os.remove(path)
    out = []
    for i in range(0, len(data), TROZO):
        p = f'{path}.part{i // TROZO:02d}'; open(p, 'wb').write(data[i:i + TROZO]); out.append(p)
    return out

def abrir(path):
    """Devuelve un objeto tipo archivo con el contenido completo (une los trozos si hace falta)."""
    path = str(path)
    if os.path.exists(path):
        return io.BytesIO(open(path, 'rb').read())
    partes = sorted(glob.glob(path + '.part*'))
    if not partes:
        raise FileNotFoundError(path)
    return io.BytesIO(b''.join(open(p, 'rb').read() for p in partes))
