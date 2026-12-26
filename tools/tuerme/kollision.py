# Aufprall der Türme: waagrechte Scheiben (Prismen) aus dem sichtbaren Netz der Stufe nah, dazu landbare Gipfelflächen.
# Aufruf: python -I kollision.py <arbeitsordner> <zielordner>    schreibt kollision.json, landbar.json (+ kollision_stat.json im Arbeitsordner)
# Prisma = [[[x, z], …], yUnten, yOben, name] (Format wie gebaeude/kollision.json). Schnitt des Netzes in der Mitte jeder Scheibe;
# Scheiben 1 m, geteilt bis DUENN (Vorgabe 0,5 m), wo sich der Umriss in der Scheibe um mehr als 0,3 m ändert (Simsen, Überhänge, Gipfel).
# Teile einer Scheibe, die ganz im Boden stecken (G über Scheibenoberkante + 0,5 m), fallen weg: dort hält das Gelände die Drohne.
# Umriss auf 10 cm vereinfacht, Löcher (Kamine) durch Teilen entfernt (Bo im Spiel kennt nur einen Ring).
import sys, os, json, numpy as np
import shapely
from shapely.geometry import Polygon, LineString, MultiPolygon, Point
from shapely.ops import split, unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import TUERME, stufe_mit_schuerze, boden_laden, E0S, N0S, H0S
A, ZIEL = sys.argv[1], sys.argv[2]
NAMEN = {i + 1: n for i, (k, n, *_r) in enumerate(TUERME)}
P, F, T, SCH = stufe_mit_schuerze(A, 'nah')
# Für die Scheiben: Schürzen bis unter den tiefsten Punkt, damit jeder Schnitt geschlossen ist (unter dem Gelände stört der Aufprall nicht)
P, F, T, SCH = stufe_mit_schuerze(A, 'nah', rand_hoehe=1e9, unten=float(np.floor(P[:, 1].min())) - 2.0)   # alle offenen Ränder, auch Löcher im Fels
g, G, C, SCHUERZE, bg = boden_laden(A)
wasser = bg['wasser']
y = P[:, 1]; ty = y[F]; tmin, tmax = ty.min(1), ty.max(1)
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
RMI = RayMeshIntersector(trimesh.Trimesh(P, F, process=False))
print('Netz', len(F), 'Dreiecke, y', round(y.min(), 2), '…', round(y.max(), 2))

def schnitt(h):
    """Schnitt des Netzes bei y = h -> Liste geschlossener Ringe (x, z) und Zahl offener Ketten."""
    m = np.nonzero((tmin < h) & (tmax > h))[0]
    f = F[m]; oben = y[f] > h                      # (k,3)
    segs = []
    pkt = {}
    for j in range(len(f)):
        e = []
        for i in range(3):
            a, b = f[j, i], f[j, (i + 1) % 3]
            if oben[j, i] != oben[j, (i + 1) % 3]:
                key = (a, b) if a < b else (b, a)
                if key not in pkt:
                    pa, pb = P[a], P[b]; t = (h - pa[1]) / (pb[1] - pa[1]); pkt[key] = (pa[0] + t * (pb[0] - pa[0]), pa[2] + t * (pb[2] - pa[2]))
                e.append(key)
        if len(e) == 2: segs.append(e)
    nach = {}
    for a, b in segs: nach.setdefault(a, []).append(b); nach.setdefault(b, []).append(a)
    ringe, offen, gesehen = [], 0, set()
    for start in list(nach):
        if start in gesehen: continue
        ring = [start]; gesehen.add(start); vor = None; cur = start
        while True:
            nx = [k for k in nach[cur] if k != vor and (k not in gesehen or (k == start and len(ring) > 2))]
            if not nx: break
            k = nx[0]
            if k == start: break
            ring.append(k); gesehen.add(k); vor, cur = cur, k
        if len(ring) >= 3 and start in nach[ring[-1]]: ringe.append(np.array([pkt[k] for k in ring]))
        else:
            # offene Kette: schließen, wenn die Enden nah beieinander liegen
            q = np.array([pkt[k] for k in ring])
            if len(q) >= 3 and np.linalg.norm(q[0] - q[-1]) < 2.0: ringe.append(q)
            else: offen += 1
    return ringe, offen

def flaeche(h):
    """Querschnitt bei h als (Multi)Polygon. Alle Schnittstrecken werden zu Flächen zusammengesetzt (polygonize, verträgt Knoten mit
    vier Strecken an eingeschnürten Stellen); innen ist eine Fläche, wenn ein Strahl von ihr aus ungerade oft Strecken kreuzt."""
    m = np.nonzero((tmin < h) & (tmax > h))[0]
    if not len(m): return Polygon(), 0
    f = F[m]; Y = y[f]; o = Y > h
    # je Dreieck die zwei gekreuzten Kanten: Punkt je Kante (Schlüssel = sortiertes Eckenpaar, gleicher Wert in beiden Dreiecken)
    pts = []
    for i in range(3):
        a, b = f[:, i], f[:, (i + 1) % 3]
        k = o[:, i] != o[:, (i + 1) % 3]
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        pa, pb = P[lo], P[hi]; t = (h - pa[:, 1]) / np.where(k, pb[:, 1] - pa[:, 1], 1.0)
        q = np.stack([pa[:, 0] + t * (pb[:, 0] - pa[:, 0]), pa[:, 2] + t * (pb[:, 2] - pa[:, 2])], 1)
        pts.append((k, q))
    seg = []
    for (k1, q1), (k2, q2) in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])):
        w = k1 & k2
        seg.append(np.stack([q1[w], q2[w]], 1))
    seg = np.concatenate(seg)
    seg = seg[np.linalg.norm(seg[:, 1] - seg[:, 0], axis=1) > 1e-9]
    # Die tiefen Schürzen kreuzen sich unter dem Gelände: Strecken an Kreuzungen teilen (node), sonst bleiben Flächen offen
    linien = shapely.node(shapely.multilinestrings(seg))
    flaechen, cuts, dangles, invalid = shapely.polygonize_full([linien])
    teile = [g_ for g_ in getattr(flaechen, 'geoms', [])]
    offen = len(getattr(dangles, 'geoms', [])) + len(getattr(cuts, 'geoms', []))
    if not teile: return Polygon(), offen
    # Innen = Fels: senkrechter Strahl nach oben vom inneren Punkt jeder Fläche kreuzt das Netz ungerade oft (unten ist es durch die
    # tiefen Schürzen offen, oben geschlossen). Unabhängig von offenen Ketten in der Schnittebene
    rp = [t.representative_point() for t in teile]
    O = np.array([[q.x, h, q.y] for q in rp]); D = np.tile([0., 1., 0.], (len(O), 1))
    _, ri, _ = RMI.intersects_location(O, D, multiple_hits=True)
    zahl = np.bincount(ri, minlength=len(O))
    innen = [t for t, k in zip(teile, zahl) if k % 2 == 1]
    if not innen: return Polygon(), offen
    return unary_union(innen).buffer(0), offen

def abstand(a, b):
    if a.is_empty and b.is_empty: return 0.0
    if a.is_empty or b.is_empty: return 99.0
    return a.boundary.hausdorff_distance(b.boundary)

y0 = np.floor(y.min()) + .0137; y1 = y.max()
baender = []
offen_summe = 0
cache = {}
def F_(h):
    h = round(h, 4)
    if h not in cache:
        cache[h] = flaeche(h)
    return cache[h]
DUENN = float(os.environ.get('DUENN', '0.5'))
def band(a, b):
    global offen_summe
    m = (a + b) / 2; fm, o = F_(m)
    if b - a > DUENN * 1.2:
        fa, _ = F_(min(a + .01, m)); fb, _ = F_(max(b - .01, m))
        if max(abstand(fa, fm), abstand(fb, fm)) > .3:
            band(a, m); band(m, b); return
    offen_summe += o
    if not fm.is_empty: baender.append((a, b, fm))
h = y0
while h < y1:
    band(h, min(h + 1.0, y1 + .01)); h += 1.0
print('Bänder', len(baender), 'offene Ketten', offen_summe)

# ---------------------------------------------------------------- landbare Flächen: flache Dreiecke hoch über dem Boden
fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); fa_ = np.linalg.norm(fn, axis=1) / 2; nn = fn / np.maximum(2 * fa_[:, None], 1e-12)
S = P[F].mean(1)
Gs = g.abfragen(G, S[:, 0] + E0S, N0S - S[:, 2], cval=None) - H0S
flach = (nn[:, 1] > np.cos(np.radians(18))) & (S[:, 1] - Gs > 6) & ~SCH
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
idx = np.nonzero(flach)[0]
ka = np.concatenate([F[idx][:, [0, 1]], F[idx][:, [1, 2]], F[idx][:, [2, 0]]]); kk = np.sort(ka, 1)
ti = np.concatenate([np.arange(len(idx))] * 3)
o = np.lexsort((kk[:, 1], kk[:, 0])); kk, ti = kk[o], ti[o]
gleich = (kk[1:] == kk[:-1]).all(1)
ii, jj = ti[:-1][gleich], ti[1:][gleich]
n_, lab = connected_components(coo_matrix((np.ones(len(ii)), (ii, jj)), shape=(len(idx), len(idx))), directed=False)
landbar = []
for k in range(n_):
    m = idx[lab == k]
    if fa_[m].sum() < 2.5: continue
    # in Höhenstufen von 0,4 m teilen, je Stufe die zusammenhängende Grundfläche
    hs = P[F[m]][:, :, 1]
    for st in np.unique(np.floor(hs.max(1) / .4)):
        mm = m[np.floor(hs.max(1) / .4) == st]
        if fa_[mm].sum() < 2.5: continue
        poly = unary_union([Polygon(P[f][:, [0, 2]]) for f in F[mm]]).buffer(.05).buffer(-.15).simplify(.1)
        for p in getattr(poly, 'geoms', [poly]):
            if p.area < 2.0 or p.is_empty: continue
            # Oberkante = höchster Netzpunkt über der Fläche (aus dem ganzen Netz, damit keine Kante durch die Drohne ragt)
            ok = shapely.contains_xy(p, P[:, 0], P[:, 2])
            o = float(P[ok, 1].max()) if ok.any() else float(hs.max())
            if o - float(P[F[mm]][:, :, 1].min()) > .8: continue      # zu uneben
            w = int(wasser[tuple(np.clip(np.round(g.index(p.centroid.x + E0S, N0S - p.centroid.y)).astype(int), 0, np.array(wasser.shape) - 1))])
            landbar.append((p, o, NAMEN.get(w, 'Fels')))
print('landbare Flächen', len(landbar), 'zusammen', round(sum(p.area for p, *_ in landbar), 1), 'm²')

# ---------------------------------------------------------------- Prismen: Teile je Band, Löcher teilen, vereinfachen, landbare Flächen ausschneiden
def ohne_loecher(p):
    if not p.interiors: return [p]
    c = p.interiors[0].centroid
    x0, z0, x1, z1 = p.bounds
    teile = split(p, LineString([(c.x, z0 - 1), (c.x, z1 + 1)]))
    aus = []
    for q in teile.geoms: aus += ohne_loecher(q)
    return aus

def turm_von(p):
    rp = p.representative_point(); r, c = g.index(rp.x + E0S, N0S - rp.y)
    r = int(np.clip(round(r), 0, wasser.shape[0] - 1)); c = int(np.clip(round(c), 0, wasser.shape[1] - 1))
    return NAMEN.get(int(wasser[r, c]), 'Fels')

# ---------------------------------------------------------------- Boden: Teile unter dem Gelände weglassen
import rasterio.features
from affine import Affine
Gy = (G - H0S).astype(np.float32)
TRAFO = Affine(g.z, 0, g.E0 - E0S, 0, g.z, N0S - g.N1)          # Spalte -> x, Zeile -> z (Spielkoordinaten, Ecken der Zellen)
GMAX = float(Gy.max())
frei_cache = {}
def frei(b):
    k = round(b + .5, 2)
    if k not in frei_cache:
        m = (Gy < k).astype(np.uint8)
        frei_cache[k] = unary_union([shapely.geometry.shape(gg) for gg, v in rasterio.features.shapes(m, mask=m.astype(bool), transform=TRAFO)]).buffer(0)
    return frei_cache[k]
vorher_ecken = 0
prismen = []
for a, b, fm in baender:
    if b < GMAX + .5:
        fm = fm.intersection(frei(b))
        if fm.is_empty: continue
    teile = [g_ for g_ in getattr(fm, 'geoms', [fm]) if isinstance(g_, Polygon)]
    # landbare Flächen: in Bändern, die ihre Oberkante enthalten oder knapp darüber liegen, ausschneiden; im Band der Oberkante bis o füllen
    for (lp, o, ln) in landbar:
        if a < o + .35 and b > o:
            neu = []
            for t in teile:
                if not t.intersects(lp): neu.append(t); continue
                rest = t.difference(lp)
                neu += [q for q in getattr(rest, 'geoms', [rest]) if not q.is_empty and q.area > 1e-3]
                if a < o:
                    unten = t.intersection(lp)
                    for q in getattr(unten, 'geoms', [unten]):
                        if isinstance(q, Polygon) and q.area > 1e-3: prismen.append((q, a, o, turm_von(q)))
            teile = neu
    for t in teile:
        for q in getattr(t, 'geoms', [t]):
            if not isinstance(q, Polygon) or q.area < 1e-3: continue
            q = q.simplify(.1, preserve_topology=True)
            for s in ohne_loecher(q):
                s = s.simplify(.1, preserve_topology=True)
                if s.area < 1e-3 or not isinstance(s, Polygon): continue
                prismen.append((s, a, b, turm_von(s)))
aus = []
for p, a, b, n in prismen:
    ring = np.array(p.exterior.coords)[:-1]
    aus.append([[[round(float(x), 2), round(float(z), 2)] for x, z in ring], round(float(a), 3), round(float(b), 3), n])
os.makedirs(ZIEL, exist_ok=True)
json.dump(aus, open(f'{ZIEL}/kollision.json', 'w'), separators=(',', ':'), ensure_ascii=False)
lb = [[[[round(float(x), 2), round(float(z), 2)] for x, z in np.array(p.exterior.coords)[:-1]], round(o, 3), n] for p, o, n in landbar]
json.dump(lb, open(f'{ZIEL}/landbar.json', 'w'), separators=(',', ':'), ensure_ascii=False)
ecken = sum(len(e[0]) for e in aus)
st = {'prismen': len(aus), 'ecken': ecken, 'baender': len(baender), 'offene_ketten': offen_summe, 'landbar': len(lb),
      'landbar_m2': round(sum(p.area for p, *_ in landbar), 1), 'dicke': {str(k): int(v) for k, v in zip(*np.unique(np.round([b - a for a, b, _ in baender], 3), return_counts=True))}}
json.dump(st, open(f'{A}/kollision_stat.json', 'w'), indent=1)
print(json.dumps(st), 'Datei', os.path.getsize(f'{ZIEL}/kollision.json') // 1024, 'KB')
