# Kontrolle: OSM-Wege (rot befestigt, gelb lose) ueber dem Luftbild karte in zwei Ausschnitten, dazu der Versatz
# zwischen OSM-Wegachsen und hellen Wegen im Bild (Kantenvergleich wie bei den Dachkanten, nur offene Wege ausserhalb der Kronen).
import sys, os, json, glob, numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.ndimage import map_coordinates, gaussian_filter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0
t = Transformer.from_crs(4326, 25833, always_xy=True)
knoten, wege = {}, {}
for f in sorted(glob.glob('roh_osm/teil*.json')):
    for e in json.load(open(f))['elements']:
        if e['type'] == 'node': knoten[e['id']] = (e['lon'], e['lat'])
        elif e['type'] == 'way': wege[e['id']] = e
FEST = {'asphalt', 'paving_stones', 'sett', 'concrete', 'cobblestone', 'paved'}
linien = []
for w in wege.values():
    tg = w.get('tags', {}); hw = tg.get('highway')
    if not hw: continue
    pts = [knoten[n] for n in w['nodes'] if n in knoten]
    if len(pts) < 2: continue
    E, N = t.transform(*np.array(pts).T); linien.append((np.c_[E - E0, N0 - N], tg.get('surface') in FEST or hw in ('residential', 'tertiary', 'primary', 'service')))
K = Image.open('out/karte.png'); A = np.asarray(K).astype(np.float32).mean(-1)
# Versatz: Mittel der Helligkeit entlang der Wegachsen (lose Wege sind hell: Sand) fuer verschobene Achsen
kl = np.load('out/maske_klassen.npz'); baum = np.repeat(np.repeat(kl['baum'], 2, 0), 2, 1)
P = []
for c, fest in linien:
    if fest: continue
    for a, b in zip(c[:-1], c[1:]):
        n = max(2, int(np.hypot(*(b - a)) / .5)); s = np.linspace(0, 1, n, endpoint=False); P.append(a[None] + s[:, None] * (b - a)[None])
P = np.vstack(P); ii = ((P[:, 0] + 1024) / .5).astype(int); jj = ((P[:, 1] + 1024) / .5).astype(int)
ok = (ii >= 0) & (ii < 4096) & (jj >= 0) & (jj < 4096); P = P[ok]; ii, jj = ii[ok], jj[ok]; P = P[~baum[jj, ii]]
G = gaussian_filter(A, 1.0); best = None; tab = {}
for dz in np.arange(-4, 4.01, .25):
    for dx in np.arange(-4, 4.01, .25):
        v = map_coordinates(G, [(P[:, 1] + dz + 1024) / .5 - .5, (P[:, 0] + dx + 1024) / .5 - .5], order=1).mean(); tab[(dx, dz)] = v
        if best is None or v > best[0]: best = (v, dx, dz)
print('lose OSM-Wege ausserhalb der Kronen: %d Punkte, hellste Lage bei dx %.2f dz %.2f (Helligkeit %.1f, bei 0: %.1f)' % (len(P), best[1], best[2], best[0], tab[(0.0, 0.0)]))
bilder = []
for bx in ((150, 550, -760, -360), (-320, 80, 560, 960)):
    c0, r0 = int((bx[0] + 1024) / .5), int((bx[2] + 1024) / .5)
    im = K.crop((c0, r0, c0 + 800, r0 + 800)); d = ImageDraw.Draw(im)
    for c, fest in linien:
        q = [((x - bx[0]) / .5, (z - bx[2]) / .5) for x, z in c]
        d.line(q, fill=(255, 40, 40) if fest else (255, 230, 0), width=1)
    bilder.append(im.resize((600, 600), Image.LANCZOS))
o = Image.new('RGB', (1210, 600)); o.paste(bilder[0], (0, 0)); o.paste(bilder[1], (610, 0)); o.save('kontrolle/boden_wege.jpg', quality=80, optimize=True)
