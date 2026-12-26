# Heldenbauten: Übersichtsbilder zum Ausmessen (Luftbild-Ausschnitt und Laser-Höhenbild mit Schummerung), Spielkoordinaten.
# Aufruf: python -I uebersicht.py <auszug.npz> <fein_original.png> <ziel-ordner> x0 x1 z0 z1 [m/px]
import sys, numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
auszug, luft, ziel = sys.argv[1:4]
x0, x1, z0, z1 = map(float, sys.argv[4:8]); s = float(sys.argv[8]) if len(sys.argv) > 8 else .25
p = np.load(auszug)['p']
m = (p[:, 0] >= x0) & (p[:, 0] < x1) & (p[:, 2] >= z0) & (p[:, 2] < z1)
p = p[m]
W, H = int((x1 - x0) / s), int((z1 - z0) / s)
i = ((p[:, 0] - x0) / s).astype(int); j = ((p[:, 2] - z0) / s).astype(int)
hoch = np.full((H, W), -9.0, np.float32)
np.maximum.at(hoch, (j, i), p[:, 1])
# Lücken füllen (nächster Nachbar über wenige Schritte)
for _ in range(6):
    leer = hoch < -8
    if not leer.any(): break
    v = np.stack([np.roll(hoch, d, a) for a in (0, 1) for d in (-1, 1)])
    hoch = np.where(leer, v.max(0), hoch)
gy, gx = np.gradient(hoch, s)
licht = np.clip(.5 + (-gx * .6 - gy * .6) / np.sqrt(1 + gx ** 2 + gy ** 2) * .6, 0, 1)
t = np.clip(hoch / 80, 0, 1)
farbe = np.stack([.25 + .75 * t, .35 + .45 * (1 - abs(t - .5) * 2), 1 - .8 * t], -1)
bild = (farbe * licht[..., None] * 255).astype(np.uint8)
# Raster alle 10 m
for xx in np.arange(np.ceil(x0 / 10) * 10, x1, 10):
    c = int((xx - x0) / s); bild[:, c] = (255, 255, 255) if xx % 50 == 0 else (90, 90, 90)
for zz in np.arange(np.ceil(z0 / 10) * 10, z1, 10):
    r = int((zz - z0) / s); bild[r, :] = (255, 255, 255) if zz % 50 == 0 else (90, 90, 90)
Image.fromarray(bild).save(f'{ziel}/laser_{int(x0)}_{int(z0)}.png')
np.save(f'{ziel}/hoch_{int(x0)}_{int(z0)}.npy', hoch)
# Luftbild 0,2 m: x −410…590, z −690…310
L = Image.open(luft)
k = L.crop((int((x0 + 410) / .2), int((z0 + 690) / .2), int((x1 + 410) / .2), int((z1 + 690) / .2))).resize((W, H), Image.LANCZOS)
a = np.asarray(k.convert('RGB')).copy()
for xx in np.arange(np.ceil(x0 / 10) * 10, x1, 10):
    c = int((xx - x0) / s); a[:, c] = (255, 255, 0) if xx % 50 == 0 else a[:, c] // 2 + 60
for zz in np.arange(np.ceil(z0 / 10) * 10, z1, 10):
    r = int((zz - z0) / s); a[r, :] = (255, 255, 0) if zz % 50 == 0 else a[r, :] // 2 + 60
Image.fromarray(a).save(f'{ziel}/luft_{int(x0)}_{int(z0)}.jpg', quality=88)
print('ok', W, H, len(p))
