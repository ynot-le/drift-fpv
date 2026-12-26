# Nachbesserung Anlagen (24.12.): Durchflüge unter den aufgeständerten Laserblöcken des Parks (Rohr- und Bandbrücken, park_bloecke.py → park_bauen.py)
# statt der alten Strecken unter dem Fotonetz (Prüfung 24.12., M4: Rohrbrücke 1 und 2 waren im Fotonetz nicht zu erkennen, Rohrbrücke 3 lief neben der Brücke).
# Gesucht: lange, schmale Teile (Rechteck ≥ MIN_L m lang, ≤ 8 m breit) mit lichter Höhe ≥ 3 m. Strecke auf ihrer Längsachse in halber lichter Höhe,
# Länge 14–30 m; gilt, wenn auf ≥ 80 % der Proben (alle 0,5 m) eine Decke bis 15 m darüber liegt, keine Probe näher als 0,455 m an einem Prisma
# (Drohnenradius 0,155 m + 0,3 m wie test/duisburg.cjs durchflug_frei) und jede Probe ≥ 1 m über dem Gelände. Die besten, mindestens 60 m auseinander.
# Aufruf: python -I park_durchfluege.py <hoehe.bin> <park_kollision.json> <helden/kollision.json> <helden/hallen_kollision.json> [anzahl]  → JSON auf stdout
import json, math, struct, sys
import numpy as np
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
hoehe, kp, hk, hl = sys.argv[1:5]; ANZ = int(sys.argv[5]) if len(sys.argv) > 5 else 3
MIN_L, R = 10., .455
def entpacken(b):
    bw, bh = struct.unpack_from('<II', b, 4); x0, z0, s, v, k = struct.unpack_from('<5f', b, 12)
    d = np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64)
    return (np.cumsum(d, axis=0) % 65536) * np.float64(np.float32(k)) + v, x0, z0, s
GY, GX0, GZ0, GS = entpacken(open(hoehe, 'rb').read())
def gel(x, z):
    u = min(max((x - GX0) / GS, 0), GY.shape[1] - 1.0001); v = min(max((z - GZ0) / GS, 0), GY.shape[0] - 1.0001)
    i, j = int(u), int(v); fu, fv = u - i, v - j
    return GY[j, i] * (1 - fu) * (1 - fv) + GY[j, i + 1] * fu * (1 - fv) + GY[j + 1, i] * (1 - fu) * fv + GY[j + 1, i + 1] * fu * fv
park = json.load(open(kp))
alle = [(Polygon(e[0]).buffer(0), e[1], e[2], e[3] if len(e) > 3 else 'Anlage') for e in park]
alle += [(Polygon(e[0]).buffer(0), e[1], e[2], e[3] if len(e) > 3 else 'Held') for e in json.load(open(hk)) if isinstance(e, list) and len(e) > 2]
alle += [(Polygon(e[0]).buffer(0), e[1], e[2], 'Halle') for e in json.load(open(hl))]
baum = STRtree([p for p, *_ in alle])
def stoss(x, y, z):
    for i in baum.query(Point(x, z).buffer(R)):
        p, u, o, n = alle[i]
        if u - R <= y <= o + R and p.distance(Point(x, z)) <= R: return n
def decke(x, y, z):
    for i in baum.query(Point(x, z)):
        p, u, o, n = alle[i]
        if y < u <= y + 15 and p.contains(Point(x, z)): return True
    return False
kand = []
for p, u, o, n in alle[:len(park)]:
    if n in ('Gebäude',) or p.area < 6: continue
    r = p.minimum_rotated_rectangle; c = np.array(r.exterior.coords)[:4]
    a, b = np.hypot(*(c[1] - c[0])), np.hypot(*(c[2] - c[1]))
    lang, breit = (c[1] - c[0], b) if a >= b else (c[2] - c[1], a)
    L = np.hypot(*lang)
    if L < MIN_L or breit > 8: continue
    m = np.array(p.centroid.coords[0]); d = lang / L
    g = max(gel(*(m + d * s)) for s in np.linspace(-L / 2, L / 2, 9))
    licht = u - g
    if licht < 3: continue
    kand.append((L, m, d, g + licht / 2, n, u, licht))
kand.sort(key=lambda k: -k[0])
gut = []
for L, m, d, y, n, u, licht in kand:
    if any(math.hypot(*(m - q['mitte'])) < 60 for q in gut): continue
    for laenge in (30, 24, 18, 14):
        s0 = np.linspace(-laenge / 2, laenge / 2, int(laenge / .5) + 1)
        pts = [(m[0] + d[0] * s, m[1] + d[1] * s) for s in s0]
        if any(stoss(x, y, z) for x, z in pts): continue
        if any(y - gel(x, z) < 1 for x, z in pts): continue
        anteil = sum(decke(x, y, z) for x, z in pts) / len(pts)
        if anteil < .8: continue
        gut.append(dict(name=n, von=[round(pts[0][0], 2), round(y, 2), round(pts[0][1], 2)], bis=[round(pts[-1][0], 2), round(y, 2), round(pts[-1][1], 2)],
                        mitte=m, decke=round(anteil, 2), licht=round(licht, 1), laenge=laenge))
        break
    if len(gut) >= ANZ: break
for q in gut: q.pop('mitte')
print(json.dumps(gut, ensure_ascii=False))
