# Gelände unter den Türmen absenken (Baustein Türme; Weg nach docs/VERTRAG-cinque.md „Gelände ändern“).
# Das PST-DTM trägt die Türme als Gelände (über die Wände verschmiert). Unter dem Scan setzt diese Datei das Gelände auf G, den Boden ohne Türme
# (aus dem Rand harmonisch gefüllt, schneiden.py). Der Fuß des Scans (Schnitt bei G + 0,4 m, Schürze bis G − 1,5 m) steckt dann im Gelände,
# und die Türme des DTM ragen nirgends mehr durch den Scan.
#   abgesenkt wird unter dem Scan (Grundriss der Stufe nah, 2 m erweitert) und auf Fels in der Zone der Türme (Fels = DTM mehr als 1 m über dem Boden
#   ohne Türme, 1 m erweitert; Zone = Grundfläche + 4 m: Spalten zwischen den Türmen, die das DTM zuschmiert), jeweils nur, wo das alte Gelände mehr als
#   5 cm über G liegt. Neuer Wert = G (außerhalb des Felses ist G das eigene DTM, nach dem der Fuß des Scans geschnitten ist).
#   Felsbuckel außerhalb ohne Scan darüber bleiben, wie sie sind.
# Schreibt <gelaende>/aenderung_tuerme.tif (Gitter wie dgm_spiel.tif, Float32, Wert = neues y, NaN = unverändert) und baut mit
# daten/cinque/gelaende_hoehe.py (unverändert) eine neue hoehe.bin samt Probe: Derselbe Aufruf mit dem alten dgm_spiel.tif muss die alte hoehe.bin
# Byte für Byte ergeben, sonst bricht das Skript ab.
# Aufruf: python -I gelaende_absenken.py <arbeitsordner tuerme> <roh/cinque/gelaende> <gelaende_hoehe.py> <alte hoehe.bin> <zielordner>
import sys, os, json, shutil, subprocess, hashlib
import numpy as np, rasterio
from scipy.ndimage import binary_dilation, map_coordinates
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import boden_laden, E0S, N0S, H0S, TUERME
A, GEL, BAUER, ALT, ZIEL = sys.argv[1:6]
os.makedirs(ZIEL, exist_ok=True)
with rasterio.open(os.path.join(GEL, 'dgm_spiel.tif')) as f:
    prof = f.profile; alt = f.read(1).astype(np.float64)
assert alt.shape == (5121, 5121) and abs(prof['transform'].c + 2560.5) < 1e-9 and abs(prof['transform'].f + 2560.5) < 1e-9
g, G, C, SCHUERZE, bg = boden_laden(A)
# Ausschnitt des Spielgitters über dem Gebiet der Türme (Pixelmitte x = −2560 + Spalte, z = −2560 + Zeile)
x0, x1 = int(np.ceil(g.E0 - E0S)), int(np.floor(g.E1 - E0S)); z0, z1 = int(np.ceil(N0S - g.N1)), int(np.floor(N0S - g.N0))
xs, zs = np.arange(x0, x1 + 1), np.arange(z0, z1 + 1)
X, Z = np.meshgrid(xs, zs)
r, c = g.index(X + E0S, N0S - Z)
Gy = map_coordinates(G, [r, c], order=1, mode='nearest') - H0S
fels = map_coordinates(bg['fels'].astype(np.float32), [r, c], order=0, mode='constant', cval=0) > .5
wasser = map_coordinates(bg['wasser'].astype(np.float32), [r, c], order=0, mode='constant', cval=0).astype(int)
zone = map_coordinates(bg['zone'].astype(np.float32), [r, c], order=0, mode='constant', cval=0) > .5
# Grundriss des Scans (Stufe nah, ohne Schürzen): Dreiecke auf 0,25 m gezeichnet, dann je Gitterpunkt das Quadrat ±0,5 m
d = np.load(f'{A}/stufe_nah.npz'); P, F = d['P'], d['F']
fein = 4; W, H = (x1 - x0 + 1) * fein, (z1 - z0 + 1) * fein
bild = Image.new('L', (W, H), 0); zeichne = ImageDraw.Draw(bild)
px = (P[:, 0] - (x0 - .5)) * fein                                 # Blender X = E − E0S = Spiel-x
pz = ((-P[:, 1]) - (z0 - .5)) * fein                              # Blender Y = N − N0S, Spiel-z = −Y
for f_ in F:
    zeichne.polygon([(px[i], pz[i]) for i in f_], fill=255)
dicht = np.asarray(bild) > 0
gedeckt = dicht.reshape(len(zs), fein, len(xs), fein).any(axis=(1, 3))
gedeckt2 = binary_dilation(gedeckt, iterations=2)
aa = alt[z0 + 2560:z1 + 2561, x0 + 2560:x1 + 2561]
L = (gedeckt2 | (fels & zone)) & (aa > Gy + .05)
neu_aus = np.where(L, Gy, aa)
# Kontrolle: Rand der Absenkung (1 m Ring außen) – altes Gelände gegen G (dort G = eigenes DTM): Stufe an der Kante
ring = binary_dilation(L, iterations=1) & ~L
stufe_rand = np.abs(aa[ring] - Gy[ring])
# Fels ohne Scan darüber (bleibt stehen)
rest = fels & ~(gedeckt2 | zone) & (aa > Gy + 1)
aenderung = np.full(alt.shape, np.nan, np.float32)
sub = aenderung[z0 + 2560:z1 + 2561, x0 + 2560:x1 + 2561]; sub[L] = neu_aus[L].astype(np.float32)
p2 = dict(prof); p2.update(dtype='float32', nodata=None, compress='deflate', tiled=True)
with rasterio.open(os.path.join(GEL, 'aenderung_tuerme.tif'), 'w', **p2) as f: f.write(aenderung, 1)
# Neue hoehe.bin mit dem unveränderten Bauskript: Probe mit dem alten DGM, dann mit der Änderung
def bauen(dgm, aus):
    tmp = os.path.join(ZIEL, aus); os.makedirs(tmp, exist_ok=True)
    with rasterio.open(os.path.join(tmp, 'dgm_spiel.tif'), 'w', **p2) as f: f.write(dgm.astype(np.float32), 1)
    shutil.copy(os.path.join(GEL, 'seen.json'), os.path.join(tmp, 'seen.json'))
    out = subprocess.run([sys.executable, '-I', BAUER, tmp, os.path.join(tmp, 'boden')], capture_output=True, text=True, check=True).stdout.strip()
    os.remove(os.path.join(tmp, 'dgm_spiel.tif'))
    return os.path.join(tmp, 'boden', 'hoehe.bin'), out
sha = lambda p: hashlib.sha1(open(p, 'rb').read()).hexdigest()
probe, _ = bauen(alt, 'probe_alt')
if sha(probe) != sha(ALT): raise SystemExit('Probe: gelaende_hoehe.py ergibt aus dem alten dgm_spiel.tif nicht die alte hoehe.bin (%s statt %s)' % (sha(probe), sha(ALT)))
neu = alt.copy(); m = ~np.isnan(aenderung); neu[m] = aenderung[m]
hb, bericht = bauen(neu, 'neu')
# Unterschiede in beiden Blöcken (so gelesen wie im Spiel)
def lesen(p):
    b = open(p, 'rb').read(); ab = 0; bl = []
    while ab + 32 <= len(b) and b[ab:ab + 4] == b'HOEH':
        w, h = np.frombuffer(b[ab + 4:ab + 12], '<u4'); x0_, z0_, s_, v_, k_ = np.frombuffer(b[ab + 12:ab + 32], '<f4')
        q = np.frombuffer(b[ab + 32:ab + 32 + w * h * 2], '<u2').reshape(h, w).astype(np.int64)
        q = np.cumsum(q, axis=0) % 65536
        bl.append(dict(x0=float(x0_), z0=float(z0_), s=float(s_), y=(q.astype(np.float32) * np.float32(k_) + np.float32(v_)))); ab += 32 + w * h * 2
    return bl
ba, bn = lesen(ALT), lesen(hb)
diff = []
for a_, n_ in zip(ba, bn):
    dd = n_['y'] - a_['y']; ii = np.nonzero(np.abs(dd) > 1e-6)
    xs_, zs_ = a_['x0'] + ii[1] * a_['s'], a_['z0'] + ii[0] * a_['s']
    diff.append(dict(schritt=a_['s'], punkte=int(len(ii[0])), min=round(float(dd.min()), 2), max=round(float(dd.max()), 3),
                     x=[float(xs_.min()), float(xs_.max())] if len(xs_) else None, z=[float(zs_.min()), float(zs_.max())] if len(zs_) else None))
tiefe = (aa - neu_aus)[L]
namen = {i + 1: t[1] for i, t in enumerate(TUERME)}
st = dict(
    abgesenkt_m2=int(L.sum()), tiefe_m=dict(mittel=round(float(tiefe.mean()), 2), max=round(float(tiefe.max()), 2)),
    je_turm={namen.get(k, 'Rand'): int((L & (wasser == k)).sum()) for k in np.unique(wasser[L])},
    rand_stufe_m=dict(median=round(float(np.median(stufe_rand)), 3), p95=round(float(np.percentile(stufe_rand, 95)), 3), max=round(float(stufe_rand.max()), 3)),
    fels_ohne_scan_m2=int(rest.sum()), bloecke=diff, bauskript=json.loads(bericht.splitlines()[-1]),
    sha1_alt=sha(ALT), sha1_neu=sha(hb), aenderung=os.path.join(GEL, 'aenderung_tuerme.tif'))
json.dump(st, open(os.path.join(A, 'absenkung.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(st, ensure_ascii=False))
