# Erste Fassung der Autosuche. Aus diesem Skript stammen nur noch Laternen und Bänke, die Autos kommen aus daten/34_autos.py.
# Sucht geparkte und fahrende Autos im Luftbild entlang der Straßen aus berlin.json und setzt dort 3D-Autos hin,
# in der Farbe aus dem Bild. Dazu Laternen an Hauptstraßen. Ergebnis: objekte/plan.json
# python autos.py <berlin.json> <assets-ordner> <ziel.json> [kontrollbild.jpg]
import sys, json, numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree
Image.MAX_IMAGE_PIXELS = None
karte, assets, ziel = sys.argv[1:4]
b = json.load(open(karte)); plan = json.load(open(assets + '/boden/boden.json'))
bild = {}
for n in ('nah', 'mitte'):
    p = plan[n]; a = np.asarray(Image.open(f'{assets}/boden/{n}.jpg').convert('RGB')).astype(np.float32); bild[n] = (a, p)
def farbe(x, z):
    nah = (np.abs(x) < 408).all() and (np.abs(z) < 408).all(); a, p = bild['nah' if nah else 'mitte']; h, w = a.shape[:2]
    i = np.clip(((x - p['x0']) / (p['x1'] - p['x0']) * w).astype(int), 0, w - 1); j = np.clip(((z - p['z0']) / (p['z1'] - p['z0']) * h).astype(int), 0, h - 1)
    return a[j, i]
hell = lambda c: c @ np.array([.3, .59, .11], np.float32)
koll = json.load(open(assets + '/gebaeude/kollision.json')); haeuser = [Polygon(p).buffer(.6) for p, u, o in koll if len(p) > 2 and u < 2]; baum = STRtree(haeuser)
drin = lambda x, z: any(haeuser[i].contains(Point(x, z)) for i in baum.query(Point(x, z)))
kronen = np.array([t[:4] for t in json.load(open(assets + '/baeume/baeume.json'))['instanzen']])
from shapely.geometry import LineString
fahrbahn = [LineString(p).buffer(w / 2 + (3.4 if a == 3 else .8)) for p, w, a, *_ in b['roads'] if a >= 2 and len(p) > 1]; fb = STRtree(fahrbahn)
auf_bahn = lambda x, z: any(fahrbahn[i].contains(Point(x, z)) for i in fb.query(Point(x, z)))
L, Q = np.meshgrid(np.linspace(-1.9, 1.9, 10), np.linspace(-.7, .7, 4)); L, Q = L.ravel(), Q.ravel()
S = np.linspace(-1.8, 1.8, 10)
autos, laternen = [], []
for punkte, breite, art, *rest in b['roads']:
    if art < 2 or (rest and rest[0]): continue
    weg = 0
    for (x0, z0), (x1, z1) in zip(punkte, punkte[1:]):
        l = float(np.hypot(x1 - x0, z1 - z0))
        if l < 1: continue
        dx, dz = (x1 - x0) / l, (z1 - z0) / l; nx, nz = -dz, dx
        if art == 3 or breite > 8:
            for s in np.arange((36 - weg) % 36, l, 36):
                for seite in ((-1, 1) if breite > 11 else (1 if len(laternen) % 2 else -1,)):
                    x, z = x0 + dx * s + nx * seite * (breite / 2 + (4.2 if art == 3 else 1.2)), z0 + dz * s + nz * seite * (breite / 2 + (4.2 if art == 3 else 1.2))
                    if abs(x) < 1440 and -640 < z < 1190 and not drin(x, z) and not auf_bahn(x, z) and all(np.hypot(x - t[0], z - t[1]) > 14 for t in laternen): laternen.append([round(x, 1), round(z, 1), round(float(np.arctan2(-nx * seite, -nz * seite)), 2)])
        weg += l
        if l < 6 or max(abs(x0), abs(x1)) > 815 or max(abs(z0), abs(z1)) > 755: continue
        for seite in (-1, 1):
            fund = []
            for ab in np.arange(max(1.2, breite / 2 - 3.2), breite / 2 + 2.6, .4):
                for s in np.arange(2.5, l - 2.4, .5):
                    cx, cz = x0 + dx * s + nx * seite * ab, z0 + dz * s + nz * seite * ab
                    f = farbe(cx + dx * L + nx * Q, cz + dz * L + nz * Q); h = hell(f)
                    u1 = farbe(cx + dx * S + nx * 1.5, cz + dz * S + nz * 1.5); u2 = farbe(cx + dx * S - nx * 1.5, cz + dz * S - nz * 1.5); r1, r2 = hell(u1), hell(u2)
                    # ringsum muss glatter, grauer Asphalt oder Gehweg liegen
                    g1, g2 = np.median(u1, 0), np.median(u2, 0)
                    if max(np.ptp(g1), np.ptp(g2)) > 24 or abs(np.median(r1) - np.median(r2)) > 26 or r1.std() > 19 or r2.std() > 19: continue
                    e1 = hell(farbe(cx + dx * 2.7 + nx * np.linspace(-.6, .6, 4), cz + dz * 2.7 + nz * np.linspace(-.6, .6, 4))); e2 = hell(farbe(cx - dx * 2.7 + nx * np.linspace(-.6, .6, 4), cz - dz * 2.7 + nz * np.linspace(-.6, .6, 4)))
                    m = np.median(h); d = np.array([m - np.median(q) for q in (r1, r2, e1, e2)])
                    if not (np.all(d > 0) or np.all(d < 0)): continue
                    wert = np.sort(np.abs(d))[1]; mf = np.median(f, 0)
                    if wert < (34 if d[0] > 0 else 24) or h.std() > 40 or m < 14 or mf[1] > mf[0] * 1.04 + 2 and mf[1] > mf[2] * 1.08: continue   # Grün = Baum
                    fund.append((wert, cx, cz, mf))
            fund.sort(key=lambda t: -t[0])
            for w, cx, cz, mf in fund:
                if any(np.hypot(cx - a[0], cz - a[1]) < 5.3 and (abs((cx - a[0]) * dx + (cz - a[1]) * dz) < 4.9 and abs((cx - a[0]) * nx + (cz - a[1]) * nz) < 2.3) for a in autos[-400:]): continue
                if drin(cx, cz) or (np.hypot(kronen[:, 0] - cx, kronen[:, 1] - cz) < kronen[:, 3] * .42).any(): continue
                autos.append([round(float(cx), 1), round(float(cz), 1), round(float(np.arctan2(dx * seite, dz * seite)), 2), len(autos) % 2, '%02x%02x%02x' % tuple(int(v) for v in mf)])
baenke = [[41, 9], [56, 14], [69, 4], [84, 82], [78, 88], [95, 99], [88, 105]]
json.dump({'autos': autos, 'laternen': laternen, 'baenke': [[x, z, .87] for x, z in baenke if not drin(x, z)]}, open(ziel, 'w'), separators=(',', ':'))
print(len(autos), 'Autos', len(laternen), 'Laternen')
if len(sys.argv) > 4:
    a, p = bild['nah']; i = Image.fromarray(a.astype(np.uint8)); d = ImageDraw.Draw(i); k = a.shape[1] / (p['x1'] - p['x0'])
    for x, z, r, *_ in autos:
        u, v = (x - p['x0']) * k, (z - p['z0']) * k; s, c = np.sin(r) * 2.2 * k, np.cos(r) * 2.2 * k; q, w = np.cos(r) * .9 * k, -np.sin(r) * .9 * k
        d.polygon([(u + s + q, v + c + w), (u + s - q, v + c - w), (u - s - q, v - c - w), (u - s + q, v - c + w)], outline=(255, 0, 80))
    for x, z, r in laternen: u, v = (x - p['x0']) * k, (z - p['z0']) * k; d.ellipse((u - 5, v - 5, u + 5, v + 5), outline=(0, 255, 255))
    i.crop((2500, 1100, 3900, 2300)).save(sys.argv[4], quality=88)
