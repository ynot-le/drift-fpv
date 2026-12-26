# Kontrollbild Baeume Karte 0 "Cinque Torri": Sentinel-2 (11.08.2023) im Spielgitter, darauf die Baeume aus baeume.json je Art eingefaerbt,
# Rand des fliegbaren Rechtecks, Flaechen ohne Laserdaten schraffiert. Zweites Bild: Ausschnitt um die Tuerme (1 m/px).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/wald_kontrolle.py ~/drift/roh/cinque <baeume.json> <ausgabe.jpg>
import os, sys, json, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, KARTE
R, BJ, AUS = sys.argv[1:4]
s2 = np.load(R + '/boden/s2/S2A_32TQS_20230811_0_L2A.npz'); rf = s2['refl']; t = s2['transform']
def bild(x0, z0, groesse, mpp):
    n = int(groesse / mpp); xs = x0 + (np.arange(n) + .5) * mpp; zs = z0 + (np.arange(n) + .5) * mpp; X, Z = np.meshgrid(xs, zs)
    c = ((E0 + X - t[2]) / t[0]).astype(int).clip(0, rf.shape[2] - 1); r = ((N0 - Z - t[5]) / t[4]).astype(int).clip(0, rf.shape[1] - 1)
    rgb = np.stack([rf[2][r, c], rf[1][r, c], rf[0][r, c]], -1); rgb = np.clip(rgb / .16, 0, 1) ** (1 / 1.8)
    return Image.fromarray((rgb * 255).astype(np.uint8))
J = json.load(open(BJ)); A = np.array(J['instanzen']); arten = J['arten']
FARBE = {'laerche': (170, 255, 60), 'zirbe': (40, 200, 220), 'fichte': (20, 90, 30), 'latsche': (255, 120, 20), 'strauch': (255, 60, 200)}
K = np.load(R + '/wald/kronen_spiel.npz'); gem = np.isfinite(K['h'][::4, ::4].astype(np.float32))
for name, x0, z0, gr, mpp in (('gesamt', -2560, -2560, 5120, 4.), ('tuerme', 900, -700, 1100, 1.)):
    im = bild(x0, z0, gr, mpp).convert('RGBA'); d = ImageDraw.Draw(im)
    if name == 'gesamt':
        o = Image.new('RGBA', im.size, (0, 0, 0, 0)); a = np.zeros(gem.shape + (4,), np.uint8); a[~gem] = (120, 0, 0, 70); o = Image.fromarray(a[:im.size[1], :im.size[0]]); im.alpha_composite(o); d = ImageDraw.Draw(im)
    for k, art in enumerate(arten):
        m = (A[:, 4] == k) & (A[:, 0] > x0) & (A[:, 0] < x0 + gr) & (A[:, 1] > z0) & (A[:, 1] < z0 + gr)
        for x, z, h, dd in A[m][:, :4]:
            u, v = (x - x0) / mpp, (z - z0) / mpp; rr = max(.7, dd / 2 / mpp) if name == 'tuerme' else .8
            d.ellipse([u - rr, v - rr, u + rr, v + rr], outline=FARBE.get(art, (255, 255, 255)) + (255,) if name == 'tuerme' else None, fill=None if name == 'tuerme' else FARBE.get(art, (255, 255, 255)) + (255,))
    k0 = ((KARTE['x0'] - x0) / mpp, (KARTE['z0'] - z0) / mpp, (KARTE['x1'] - x0) / mpp, (KARTE['z1'] - z0) / mpp); d.rectangle(k0, outline=(255, 255, 255, 255), width=2)
    y = 10
    for art, c in FARBE.items(): d.rectangle([10, y, 26, y + 14], fill=c + (255,)); d.text((32, y), art, fill=(255, 255, 255, 255)); y += 20
    im.convert('RGB').save(AUS.replace('.jpg', f'_{name}.jpg'), quality=86)
print('fertig')
