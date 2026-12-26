# Heldenbauten: Seitenansichten der Laserpunkte (Dichte, Blick von Süden = x/y und von Osten = z/y) für einen Kasten, mit 5-m-Raster.
# Aufruf: python -I seiten.py <auszug.npz> <ziel.png> x0 x1 z0 z1 [m/px] [y1]
import sys, numpy as np
from PIL import Image
p = np.load(sys.argv[1])['p']; ziel = sys.argv[2]
x0, x1, z0, z1 = map(float, sys.argv[3:7]); s = float(sys.argv[7]) if len(sys.argv) > 7 else .2; y1 = float(sys.argv[8]) if len(sys.argv) > 8 else 90
p = p[(p[:, 0] >= x0) & (p[:, 0] < x1) & (p[:, 2] >= z0) & (p[:, 2] < z1) & (p[:, 1] > -6) & (p[:, 1] < y1)]
def bild(a, b, a0, a1):
    W, H = int((a1 - a0) / s), int((y1 + 6) / s)
    d = np.zeros((H, W), np.float32)
    i = np.clip(((a - a0) / s).astype(int), 0, W - 1); j = np.clip(((y1 - b) / s).astype(int), 0, H - 1)
    np.add.at(d, (j, i), 1)
    g = (np.sqrt(d / max(1, np.percentile(d[d > 0], 95))) * 255).clip(0, 255).astype(np.uint8)
    rgb = np.stack([g, g, g], -1)
    for yy in range(0, int(y1), 5):
        r = int((y1 - yy) / s); rgb[r, :, 0] = 200 if yy % 10 == 0 else 90
    for aa in np.arange(np.ceil(a0 / 5) * 5, a1, 5):
        c = int((aa - a0) / s); rgb[:, c, 2] = 200 if aa % 10 == 0 else 90
    return rgb
A = bild(p[:, 0], p[:, 1], x0, x1); B = bild(p[:, 2], p[:, 1], z0, z1)
trenn = np.full((A.shape[0], 6, 3), 255, np.uint8)
Image.fromarray(np.concatenate([A, trenn, B], 1)).save(ziel)
print('ok', A.shape, B.shape, len(p))
