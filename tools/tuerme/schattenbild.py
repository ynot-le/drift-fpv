# Schummerungsbild eines Höhenrasters als PNG (zur Sichtkontrolle). Aufruf: python -I schattenbild.py <npz> <feld> <png> [zelle] [x0 y0 x1 y1 in Pixeln]
import sys, numpy as np
from PIL import Image
d = np.load(sys.argv[1]); h = d[sys.argv[2]].astype(np.float64)
zelle = float(sys.argv[4]) if len(sys.argv) > 4 else float(d['zelle'])
if len(sys.argv) > 8:
    a, b, c, e = map(int, sys.argv[5:9]); h = h[b:e, a:c]
gy, gx = np.gradient(np.nan_to_num(h, nan=np.nanmin(h)), zelle)
az, alt = np.radians(315), np.radians(40)
# Bildzeile 0 = oben. Bei npz aus scan_raster ist Zeile 0 = kleinstes y (Süden unten -> wir drehen vorher nicht, nur Hinweis)
nx, ny, nz = -gx, -gy, np.ones_like(gx)
L = np.array([np.sin(az) * np.cos(alt), np.cos(az) * np.cos(alt), np.sin(alt)])
s = (nx * L[0] + ny * L[1] + nz * L[2]) / np.sqrt(nx ** 2 + ny ** 2 + 1)
img = np.clip(s * 255, 0, 255).astype(np.uint8)
img[~np.isfinite(h)] = 0
Image.fromarray(img).save(sys.argv[3])
print(sys.argv[3], img.shape)
