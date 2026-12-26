# Kontrollbilder Unterholz und Ring (Rolle WALD, 23.12.2026) -> docs/kontrolle-teufelsberg/wald_unterholz.jpg, wald_ring.jpg
# Aufruf (Mac mini): ~/drift/venv/bin/python wald_kontrolle_unterholz.py <baeume.json> <zielordner>
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
W = os.path.expanduser('~/drift/teufelsberg'); A = W + '/wald'
plan = json.load(open(sys.argv[1])); Z = sys.argv[2]; os.makedirs(Z, exist_ok=True)
AR = plan['arten']; T = np.array([t[:6] for t in plan['instanzen']], float)
FARBE = {'strauch': (255, 150, 30), 'jungbaum': (255, 235, 40), 'farn': (230, 60, 230)}
# (a) Ausschnitt 320 x 320 m mit Luftbild 1 m (wald_standorte.py: rgb_1m.npy, Rasterbereich + 24 m Rand), 3 px je m
rgb = np.load(A + '/rgb_1m.npy'); R0 = 24
def ausschnitt(x0, z0, gr=320, s=3, name='wald_unterholz'):
    bild = np.transpose(rgb[:, z0 + 1024 + R0:z0 + 1024 + R0 + gr, x0 + 1024 + R0:x0 + 1024 + R0 + gr], (1, 2, 0))
    im = Image.fromarray(bild).resize((gr * s, gr * s), Image.NEAREST).convert('RGB'); im = Image.blend(im, Image.new('RGB', im.size, (0, 0, 0)), .25); d = ImageDraw.Draw(im)
    m = (T[:, 0] >= x0) & (T[:, 0] < x0 + gr) & (T[:, 1] >= z0) & (T[:, 1] < z0 + gr)
    for x, z, h, dd, a, _ in T[m]:
        u, v = (x - x0) * s, (z - z0) * s; art = AR[int(a)]
        if art in FARBE: r = max(1.5, dd * s / 2 * .5); d.ellipse([u - r, v - r, u + r, v + r], fill=FARBE[art])
        else: r = dd * s / 2; d.ellipse([u - r, v - r, u + r, v + r], outline=(255, 255, 255)); d.line([u - 2, v, u + 2, v], fill=(255, 255, 255))
    d.rectangle([0, 0, 420, 70], fill=(0, 0, 0)); d.text((8, 6), f'x {x0}..{x0 + gr}, z {z0}..{z0 + gr} (Luftbild 2025, 1 m)', fill=(255, 255, 255))
    for i, (k, c) in enumerate(FARBE.items()): d.text((8 + 110 * i, 26), k, fill=c)
    d.text((8, 46), 'weiss: Baeume (Kreis = gemessene Krone)', fill=(255, 255, 255))
    im.save(Z + f'/{name}.jpg', quality=85); return int(m.sum())
print('Ausschnitt 1', ausschnitt(-120, -620), 'Ausschnitt 2', ausschnitt(-640, 480, name='wald_unterholz_see'))
# (b) Ring: ganzes Gebiet +-1400 m, 0,5 px je m, Hintergrund Kronenhoehe DOM1 - DGM1, Punkte je Baum (gruen Laub, dunkelgruen Nadel), Raster rot
M = np.load(W + '/zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN']); c0 = int(-1400 + 380600 - EW); r0 = int(-1400 + NN - 5817750)
chm = np.clip(np.nan_to_num(M['dom'][r0:r0 + 2800, c0:c0 + 2800] - M['dgm'][r0:r0 + 2800, c0:c0 + 2800]), 0, 35); del M
g = (40 + chm / 35 * 160).astype(np.uint8); im = Image.fromarray(np.stack([g, g, g], 2)).resize((1400, 1400), Image.BILINEAR); d = ImageDraw.Draw(im)
NAD = {AR.index('kiefer'), AR.index('altkiefer')}; UH = {AR.index(a) for a in FARBE}
for t in plan['instanzen']:
    if t[4] in UH: continue
    u, v = (t[0] + 1400) / 2, (t[1] + 1400) / 2; r = max(.8, t[3] / 4)
    farbe = ((40, 150, 70) if t[4] in NAD else (150, 240, 100)) if len(t) >= 7 else (225, 215, 150)
    d.ellipse([u - r, v - r, u + r, v + r], fill=farbe)
d.rectangle([(1400 - 1024) / 2, (1400 - 1024) / 2, (1400 + 1024) / 2, (1400 + 1024) / 2], outline=(230, 40, 40), width=2)
d.rectangle([0, 0, 640, 44], fill=(0, 0, 0)); d.text((8, 6), 'Ring 1024-1400 m: Baeume mit fussY (hellgruen Laub, dunkelgruen Nadel), im Raster beige; rot = Rasterrand', fill=(255, 255, 255))
d.text((8, 24), 'Hintergrund: Kronenhoehe DOM1 - DGM1 (0-35 m)', fill=(255, 255, 255))
im.save(Z + '/wald_ring.jpg', quality=82); print('Ring-Bild', sum(1 for t in plan['instanzen'] if len(t) >= 7))
