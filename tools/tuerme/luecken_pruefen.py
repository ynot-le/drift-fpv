# Lücken zwischen den Türmen: Für je zwei benachbarte Türme (Gipfelpunkte aus RAHMEN.json, Paare wie test/cinque.cjs luecke_frei) die tiefste
# gerade Bahn quer zur Verbindungslinie suchen, die 1,5 m Abstand zu jeder Felsscheibe und zum Gelände hält – nicht nur in der Mitte der Linie,
# sondern an Stellen t = 0,2 … 0,95. Breite = wie weit die Bahn auf dieser Höhe seitlich verschoben werden kann (Drohne 0,155 m).
# Nur Felsscheiben und Gelände, keine Bäume (die stehen in baeume.json und sind sichtbar).
# Optional: Bäume, deren Stamm 1,5 m über dem Gelände im Fels steht (baeume_im_fels.json im Arbeitsordner).
# Aufruf: python -I luecken_pruefen.py <arbeitsordner> <kollision.json> <hoehe.bin> <RAHMEN.json> [baeume.json]
import sys, os, json, numpy as np, shapely
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree
A, KOLL, HOEHE, RAHMEN = sys.argv[1:5]
BAEUME = sys.argv[5] if len(sys.argv) > 5 else None
K = json.load(open(KOLL))
pg = [(Polygon(u), lo, hi, n) for u, lo, hi, n in K]
for p_, *_ in pg: shapely.prepare(p_)
baum = STRtree([p for p, *_ in pg])

def hoehe_lesen(p):
    """hoehe.bin wie src/gelaende.js: Blöcke „HOEH“, UInt16 zeilenweise als Differenz; Rückgabe: Höhe(x, z) aus dem feinsten Block, der den Punkt enthält."""
    b = open(p, 'rb').read(); ab = 0; bl = []
    while ab + 32 <= len(b) and b[ab:ab + 4] == b'HOEH':
        w, h = np.frombuffer(b[ab + 4:ab + 12], '<u4'); x0, z0, s, v, k = np.frombuffer(b[ab + 12:ab + 32], '<f4')
        q = np.cumsum(np.frombuffer(b[ab + 32:ab + 32 + w * h * 2], '<u2').reshape(h, w).astype(np.int64), axis=0) % 65536
        bl.append(dict(x0=float(x0), z0=float(z0), s=float(s), y=q.astype(np.float32) * np.float32(k) + np.float32(v))); ab += 32 + w * h * 2
    bl.sort(key=lambda e: e['s'])
    def boden(x, z):
        for e in bl:
            fx = (x - e['x0']) / e['s']; fz = (z - e['z0']) / e['s']; i0 = int(np.floor(fx)); j0 = int(np.floor(fz))
            if 0 <= i0 < e['y'].shape[1] - 1 and 0 <= j0 < e['y'].shape[0] - 1:
                tx, tz, Y = fx - i0, fz - j0, e['y']
                return float(Y[j0, i0] * (1 - tx) * (1 - tz) + Y[j0, i0 + 1] * tx * (1 - tz) + Y[j0 + 1, i0] * (1 - tx) * tz + Y[j0 + 1, i0 + 1] * tx * tz)
        return float('nan')
    return boden
boden = hoehe_lesen(HOEHE)

def hit(x, y, z, r):
    """wie w8.hit im Spiel: Punkt im Umriss oder näher als r an einer Kante, und Höhenband ± r."""
    pt = Point(x, z); such = pt.buffer(r) if r > 0 else pt
    for i in baum.query(such):
        p_, lo, hi, n = pg[i]
        if lo < y + r and y - r < hi and (p_.contains(pt) or (r > 0 and p_.exterior.distance(pt) <= r)): return n
    return None

def bahn_frei(mx, mz, qx, qz, y, r=1.5, halb=40, schritt=.25):
    for s in np.arange(-halb, halb + 1e-9, schritt):
        x, z = mx + qx * s, mz + qz * s
        if y - boden(x, z) < 1.5 or hit(x, y, z, r): return False
    return True

T = json.load(open(RAHMEN))['tuerme']
PAARE = [[0, 2], [0, 1], [2, 3], [4, 5], [5, 7], [2, 7], [6, 4]]          # wie test/cinque.cjs
aus = []
for i, j in PAARE:
    a, c = T[i], T[j]; l = float(np.hypot(c['x'] - a['x'], c['z'] - a['z']))
    ux, uz = (c['x'] - a['x']) / l, (c['z'] - a['z']) / l; qx, qz = -uz, ux
    best = None
    for t in np.arange(.2, .951, .05):
        mx, mz = a['x'] + (c['x'] - a['x']) * t, a['z'] + (c['z'] - a['z']) * t
        g0 = max(boden(mx, mz), boden(mx - qx * 40, mz - qz * 40), boden(mx + qx * 40, mz + qz * 40))
        for hoch in np.arange(3, 90.1, 1.5):
            y = g0 + hoch
            if best is not None and y >= best['punkt'][1]: break
            if bahn_frei(mx, mz, qx, qz, y):
                best = dict(t=round(float(t), 2), punkt=[round(float(mx), 1), round(float(y), 1), round(float(mz), 1)], ueber_grund=round(float(hoch), 1)); break
    e = dict(zwischen=[a['name'], c['name']], frei=best is not None)
    if best:
        mx, y, mz = best['punkt'][0], best['punkt'][1], best['punkt'][2]; br = 0.
        for sgn in (1, -1):
            for u in np.arange(.5, 30, .5):
                x0, z0 = mx + sgn * u * ux, mz + sgn * u * uz
                if any(hit(x0 + qx * s, y, z0 + qz * s, .155) for s in np.arange(-40, 40.01, .5)): break
                br += .5
        e.update(best, richtung=[round(float(qx), 3), round(float(qz), 3)], breite_m=round(br + .31, 1))
    aus.append(e); print(json.dumps(e, ensure_ascii=False), flush=True)
erg = dict(hinweis='Tiefste freie gerade Bahn quer zur Linie zwischen zwei Gipfelpunkten (RAHMEN.json tuerme), 80 m lang, Mitte = punkt, Richtung = richtung (x, z), '
                   '1,5 m Abstand zu Felsscheiben und Gelände, Bäume nicht gezählt; t = Lage auf der Linie (0 = erster, 1 = zweiter Turm); breite_m auf dieser Höhe für die Drohne (r 0,155 m)',
           luecken=aus)
if BAEUME and os.path.exists(BAEUME):
    inst = json.load(open(BAEUME))['instanzen']; drin = []
    for k, b_ in enumerate(inst):
        x, z = b_[0], b_[1]
        if not (1380 <= x <= 1660 and -480 <= z <= -140): continue
        if hit(x, boden(x, z) + 1.5, z, 0): drin.append(k)
    erg['baeume_im_fels'] = dict(anzahl=len(drin), index=drin, hinweis='Index in baeume.json instanzen: Stamm 1,5 m über dem Gelände steht in einer Felsscheibe')
    print('Bäume mit Stamm im Fels:', len(drin))
json.dump(erg, open(os.path.join(A, 'luecken.json'), 'w'), ensure_ascii=False, indent=1)
