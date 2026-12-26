# Baustein Anlagen, Schritt 5: anlagen.json (Vertrag: gruppen, startpunkte, ersetzt_lod2, quellen; dazu teile, stufen, materialien, landeplaetze,
# durchfluege), flaechen.json (landbare Flächen ≥ 4 m² nach Vertrag) und grundrisse.json für den Boden.
# Aufruf: python -I anlagen_json.py <aus-ordner (teile.json, landbar.json, landeplaetze.json, durchfluege.json)> <schnitt-ordner> <lod-ordner> <ziel grundrisse.json>
import glob, json, math, os, sys
import numpy as np
from scipy import ndimage
from skimage import measure
from shapely.geometry import Polygon

aus, schnitt, lod, ziel_grund = sys.argv[1:5]
lies = lambda n, sonst: json.load(open(os.path.join(aus, n))) if os.path.exists(os.path.join(aus, n)) else sonst
teile = lies('teile.json', None)
landbar = lies('landbar.json', [])
plaetze = lies('landeplaetze.json', [])
durch = lies('durchfluege.json', [])
NAH, MITTEL = 130, 550

# LoD2-Teile, die das Mesh ersetzt (Baustein Umland nennt sie in HINWEISE.md): drei Kamine (51002_1290) und Kran „Krokodil“ – nur, wenn das Mesh sie hat
LOD2 = [('DENW21ALb800002Z', 'Kamin', 23.5, 47.5, 70), ('DENW21AL1000UHgn', 'Kamin', 111.5, -71.5, 70), ('DENW21AL1000UHgm', 'Kamin', 169.5, -220.5, 70),
        ('DENW21ALb800002N', 'Krokodil', -41.4, -95.4, 6)]
V = []
for p in glob.glob(os.path.join(lod, '*.npz')):
    q = np.load(p, allow_pickle=True)
    if 'nah_pos' in q: V.append(q['nah_pos'])
V = np.concatenate(V)
ersetzt, geprueft = [], {}
for gid, art, x, z, hmin in LOD2:
    w = (np.hypot(V[:, 0] - x, V[:, 2] - z) < (6 if art == 'Kamin' else 12)) & (V[:, 1] > hmin)
    geprueft[gid] = int(w.sum())
    if w.sum() >= 20: ersetzt.append(gid)

json.dump({
    'gruppen': [{'name': k, 'mitte': v['mitte'], 'stufen': [[NAH, 'nah'], [MITTEL, 'mittel'], [100000, 'fern']]} for k, v in teile['teile'].items()],
    'startpunkte': [],
    'ersetzt_lod2': ersetzt,
    'quellen': ['3D-Mesh NRW 2024, Block Mesh_1424T24_nw_2024 (Bildflug 14.05.2024), feinste Stufe, mit Fototextur – Geobasis NRW, dl-de/zero-2-0',
                'DGM1 NRW 2025 (Gelände unter den Anlagen) – Geobasis NRW, dl-de/zero-2-0',
                'DOP10 NRW 2024 RGBI (NDVI zum Entfernen von Laub) – Geobasis NRW, dl-de/zero-2-0',
                '3D-Messdaten Laserscanning NRW, Flug 18.02.2025 (Vorhänge unter Rohrbrücken öffnen) – Geobasis NRW, dl-de/zero-2-0',
                'OpenStreetMap (Parkumriss Relation 9487766, Namen) – © OpenStreetMap-Mitwirkende, ODbL'],
    'teile': {k: {'mitte': v['mitte'], 'radius': v['radius'], 'dreiecke': v['dreiecke']} for k, v in teile['teile'].items()},
    'stufen': {'nah': NAH, 'mittel': MITTEL},
    'materialien': {'atlas%d' % i: {'farbe': 'atlas%d_farbe.jpg' % i} for i in range(teile['seiten'])},
    'landeplaetze': [{k: v for k, v in p.items() if k in ('name', 'x', 'y', 'z')} for p in plaetze],
    'durchfluege': durch,
    'dreiecke': teile['dreiecke'],
}, open(os.path.join(aus, 'anlagen.json'), 'w'), ensure_ascii=False, indent=1)

# flaechen.json (Vertrag): [[ [[x,z],…], oberkante_y, name ], …] – zusammenhängende ebene Oberkanten aus den landbaren Prismen (5. Feld true):
# Prismen gleicher Höhe (0,1-m-Stufen), die sich berühren, vereinigt; ab 4 m². Löcher (Ring um einen Ofenkopf) werden aufgeschnitten,
# damit kein Umriss über einer Öffnung liegt. Höhe = höchste Oberkante der Gruppe (tiefere liegen höchstens 0,1 m darunter).
import shapely
from shapely.geometry import Polygon, LineString
from shapely.ops import split, unary_union
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from collections import Counter, defaultdict
K = json.load(open(os.path.join(aus, 'kollision.json')))
fl = [e for e in K if len(e) > 4 and e[4] is True]
geo = [Polygon(e[0]) for e in fl]; stufe = np.array([int(math.floor(e[2] / .1)) for e in fl])
baum = shapely.STRtree([g.buffer(.03) for g in geo])
ia, ib = baum.query([g.buffer(.03) for g in geo], predicate='intersects')
w_ = stufe[ia] == stufe[ib]
n_k, lab = connected_components(coo_matrix((np.ones(int(w_.sum())), (ia[w_], ib[w_])), shape=(len(fl), len(fl))), directed=False)


def ohne_loecher(pg, tiefe=0):
    if pg.is_empty: return []
    if pg.geom_type == 'MultiPolygon': return [q for g_ in pg.geoms for q in ohne_loecher(g_, tiefe)]
    if pg.geom_type != 'Polygon': return []
    if not pg.interiors or tiefe > 12: return [Polygon(pg.exterior)]
    cx = pg.interiors[0].centroid.x; z0_, z1_ = pg.bounds[1] - 1, pg.bounds[3] + 1
    return [q for t in split(pg, LineString([(cx, z0_), (cx, z1_)])).geoms for q in ohne_loecher(t, tiefe + 1)]


flaechen = []
gruppen = defaultdict(list)
for i, l_ in enumerate(lab): gruppen[l_].append(i)
for l_, ii in gruppen.items():
    if sum(geo[i].area for i in ii) < 4: continue
    u = unary_union([geo[i].buffer(.03, join_style=2) for i in ii]).buffer(-.03, join_style=2)
    y = max(fl[i][2] for i in ii); nm = Counter(fl[i][3] for i in ii).most_common(1)[0][0]
    for t in ohne_loecher(u):
        t = t.simplify(.05)
        if t.area < 4 or t.geom_type != 'Polygon': continue
        flaechen.append([[[round(x, 2), round(z, 2)] for x, z in list(t.exterior.coords)[:-1]], y, nm])
json.dump(flaechen, open(os.path.join(aus, 'flaechen.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
landbar = flaechen

# Grundrisse für den Boden: 1-m-Zellen, in denen die Anlage von oben zu sehen ist (nach oben gewandte Flächen > 3 m über Grund), etwas geschlossen
B = np.zeros((2000, 2000), bool)
for p in glob.glob(os.path.join(schnitt, '*.npz')):
    q = np.load(p, allow_pickle=True)
    if 'tri' not in q: continue
    T = q['tri'].astype(np.float64); h = q['hag']
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ny = np.abs(n[:, 1]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    w = (h > 3) & (ny > .5)
    c = T[w].mean(1)
    i = np.clip((c[:, 2] + 1000).astype(int), 0, 1999); j = np.clip((c[:, 0] + 1000).astype(int), 0, 1999)
    B[i, j] = True
B = ndimage.binary_closing(B, iterations=2)
B = ndimage.binary_opening(B, iterations=1)
lab, n = ndimage.label(B)
grund = []
for k in range(1, n + 1):
    m = lab == k
    if m.sum() < 6: continue
    for c in measure.find_contours(np.pad(m, 1).astype(float), .5):
        poly = Polygon([(jj - 1 - 1000 + .5, ii - 1 - 1000 + .5) for ii, jj in c]).simplify(.6)
        if poly.is_valid and poly.area >= 6:
            grund.append({'name': 'anlage', 'umriss': [[round(a, 1), round(b, 1)] for a, b in poly.exterior.coords], 'art': 'schotter', 'flaeche_m2': round(poly.area, 1)})
json.dump(grund, open(ziel_grund, 'w'), ensure_ascii=False)
print('anlagen.json', len(teile['teile']), 'Teile', len(plaetze), 'Landeplätze', len(durch), 'Durchflüge, ersetzt_lod2', ersetzt, geprueft)
print('flaechen.json', len(landbar), '; grundrisse', len(grund), 'Flächen', round(sum(g['flaeche_m2'] for g in grund)), 'm²')
