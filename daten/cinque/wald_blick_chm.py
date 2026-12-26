# Kontrollbild: CHM-Ausschnitt (chm_fein.npz) im Spielgitter, 4 m je Bildpunkt, Rasterbereich -2560..2560, Kartenrand, Punkte aus RAHMEN (falls da).
# Aufruf: ~/drift/venv/bin/python -I daten/cinque/wald_blick_chm.py ~/drift/roh/cinque/wald <bild.jpg>
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, RASTER, KARTE
W = sys.argv[1]; d = np.load(W + '/chm_fein.npz'); h = d['h'].astype(np.float32); el, no = float(d['e_links']), float(d['n_oben'])
S = 4; xs = np.arange(-2560, 2560, S) + S / 2; X, Z = np.meshgrid(xs, xs)
t = Transformer.from_crs(32632, 7795, always_xy=True); e, n = t.transform(X + E0, N0 - Z)
c = np.floor(e - el).astype(int); r = np.floor(no - n).astype(int); ok = (c >= 0) & (r >= 0) & (c < h.shape[1]) & (r < h.shape[0])
v = np.full(X.shape, np.nan, np.float32); v[ok] = h[r[ok], c[ok]]
img = np.zeros(X.shape + (3,), np.uint8); img[~np.isfinite(v)] = (90, 30, 30)
g = np.isfinite(v); w = np.clip(v / 30, 0, 1); img[g] = np.stack([40 + 0 * w[g], 40 + 200 * w[g], 40 + 0 * w[g]], 1).astype(np.uint8); img[g & (v < 1)] = (200, 200, 190)
im = Image.fromarray(img); dr = ImageDraw.Draw(im)
f = lambda x, z: ((x + 2560) / S, (z + 2560) / S)
dr.rectangle([f(KARTE['x0'], KARTE['z0']), f(KARTE['x1'], KARTE['z1'])], outline=(255, 255, 0))
try:
    R = json.load(open(os.path.dirname(W) + '/RAHMEN.json'))
    for k in ('huetten', 'tuerme', 'paesse'):
        for p in R.get(k, []):
            a, b = f(p['x'], p['z']); dr.ellipse([a - 4, b - 4, a + 4, b + 4], outline=(255, 0, 255)); dr.text((a + 5, b - 5), (p.get('name') or '')[:22], fill=(255, 255, 255))
except Exception as x: print('RAHMEN', x)
im.save(sys.argv[2], quality=88); print('gemessen', round(g.mean(), 3))
