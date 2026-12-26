# Fernsicht Duisburg-Nord, Schritt 1: DGM1 und DOM1 (Geobasis NRW 2025, dl-de/zero-2-0) fuer das Umland auf 2 m verdichten.
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_dgm.py
# Eingang: 1-km-Kacheln GeoTIFF ../roh/dgm1, ../roh/dom1 (fern_laden.py) und die 36 Kacheln des Bausteins Gelaende (~/drift/roh/duisburg/dgm1, dom1).
# Ausgang zwischen/hoehen2.npz: dgm (Mittel je 2 x 2), dom (Maximum je 2 x 2), NHN, Zelle (r, c) mit Mitte bei
#   x = X0 + 2 c + 1, z = X0 + 2 r + 1 (Spielkoordinaten, X0 = -6144); Luecken (ausserhalb 6,1 km) aus der naechsten Zelle.
import os, sys, glob, re, time
import numpy as np, rasterio
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.makedirs(W + 'zwischen', exist_ok=True); os.chdir(W)
R = os.path.expanduser('~/drift/roh/duisburg/')
X0 = -6144.0; S = 2.0; NB = int(-2 * X0 / S)                       # 6144 x 6144 Zellen zu 2 m
t0 = time.time()


def mosaik(art, wie):
    M = np.full((NB, NB), np.nan, np.float32)
    dateien = {}
    for f in glob.glob(R + f'{art}/{art}_32_*.tif') + glob.glob(R + f'umland/roh/{art}/{art}_32_*.tif'):
        m = re.search(r'_32_(\d+)_(\d+)_1_nw', os.path.basename(f))
        if m: dateien[(int(m.group(1)), int(m.group(2)))] = f
    for (e, n), f in sorted(dateien.items()):
        c0 = int((e * 1000 - E0 - X0) / S); r0 = int((N0 - X0 - (n + 1) * 1000) / S)     # linke obere Zelle der Kachel
        if c0 + 500 <= 0 or r0 + 500 <= 0 or c0 >= NB or r0 >= NB: continue
        with rasterio.open(f) as d:
            a = d.read(1).astype(np.float32); nd_ = d.nodata; t = d.transform
        assert abs(t.c - e * 1000) < .01 and abs(t.f - (n + 1) * 1000) < .01 and a.shape == (1000, 1000), (f, t, a.shape)
        if nd_ is not None: a[a == nd_] = np.nan
        a[(a < -50) | (a > 400)] = np.nan
        b = a.reshape(500, 2, 500, 2)
        with np.errstate(all='ignore'): v = np.nanmean(b, axis=(1, 3)) if wie == 'mittel' else np.nanmax(b, axis=(1, 3))
        ra, ca = max(r0, 0), max(c0, 0); rb, cb = min(r0 + 500, NB), min(c0 + 500, NB)
        M[ra:rb, ca:cb] = v[ra - r0:rb - r0, ca - c0:cb - c0]
    leer = np.isnan(M); anteil = float(leer.mean())
    if leer.any():
        i = ndimage.distance_transform_edt(leer, return_distances=False, return_indices=True); M = M[tuple(i)]
    print(art, len(dateien), 'Kacheln, leer', round(anteil, 3), round(time.time() - t0), 's', flush=True)
    return M, leer


dgm, leer = mosaik('dgm1', 'mittel')
dom, _ = mosaik('dom1', 'max')
dom = np.maximum(dom, dgm)
np.savez('zwischen/hoehen2.npz', dgm=dgm, dom=dom, leer=leer, x0=X0, s=S)
print('FERTIG NHN 1/50/99 %', np.percentile(dgm[~leer], [1, 50, 99]).round(1), round(time.time() - t0), 's', flush=True)
