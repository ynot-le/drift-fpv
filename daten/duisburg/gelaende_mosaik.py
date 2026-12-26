# Gelaende: DGM1 und DOM1 NRW (2025, 1 m) zu einem Mosaik x/z -1500..1500 zusammensetzen -> zwischen/hoehen.npz
# (dgm, dom als Float32 NHN; Zelle (r, c) hat ihre Mitte bei E = EW + c + 0,5, N = NN - r - 0,5; wie Teufelsberg).
# Quelle: Geobasis NRW, DGM1/DOM1 (hm/dgm1_tiff, hm/dom1_tiff), dl-de/zero-2-0, Kacheln in ~/drift/roh/duisburg/dgm1, dom1.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I gelaende_mosaik.py
import sys, os, glob, numpy as np, rasterio
from rasterio.merge import merge
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0
R = os.path.expanduser('~/drift/roh/duisburg/')
RAND = 1500
EW, NN = int(E0 - RAND), int(N0 + RAND)
os.makedirs(R + 'zwischen', exist_ok=True)
aus = {}
for p in ('dgm1', 'dom1'):
    fs = [rasterio.open(f) for f in sorted(glob.glob(R + p + '/*_2025.tif'))]
    a, t = merge(fs, bounds=(EW, NN - 2 * RAND, EW + 2 * RAND, NN), nodata=-9999, resampling=rasterio.enums.Resampling.nearest)
    a = a[0].astype(np.float32); assert a.shape == (2 * RAND, 2 * RAND), a.shape
    assert abs(t.c - EW) < 1e-6 and abs(t.f - NN) < 1e-6 and t.a == 1 and t.e == -1, t
    a[a <= -9998] = np.nan
    print(p, a.shape, 'NaN', int(np.isnan(a).sum()), 'min/max', np.nanmin(a), np.nanmax(a), flush=True)
    aus[p[:3]] = a
np.savez_compressed(R + 'zwischen/hoehen.npz', dgm=aus['dgm'], dom=aus['dom'], EW=EW, NN=NN)
print('zwischen/hoehen.npz EW', EW, 'NN', NN)
