# Gelaende: Wasserflaechen der Karte Duisburg-Nord mit Umriss und Spiegel -> gelaende/wasser.json (Vorstufe von boden/gelaende.json).
#
# 1. Becken und Teiche: Umrisse aus OSM (osm/park.json ueber gelaende_osm_wasser.py -> gelaende/osm_wasser.json). Spiegel = Median des
#    DGM1 im Becken (1 m nach innen): Das DGM1 NRW traegt Wasserflaechen eben auf dem Spiegel (Streuung im Becken 0,01 bis 0,05 m), das
#    DOM1 bestaetigt es dort, wo nichts ueber dem Wasser steht. Ueberdeckte Becken (DOM1 im Becken meist > 2 m ueber DGM1, also unter
#    einem Dach) zaehlen nicht.
# 2. Alte Emscher: OSM kennt nur die Mittellinie (waterway=stream, Abschnitte mit tunnel=yes/culvert sind verrohrt). Der Spiegel steht im
#    DGM1 als ebener Streifen am Boden der Rinne (im Park 10 bis 12 m breit, in der Emscherschlucht 3 bis 6 m). Spiegel W(s) entlang der
#    Linie (s = Meter ab Osten, flussab): je Querschnitt das tiefste DGM1 in 8 m Abstand, dann fallend geglaettet (isotone Regression).
#    Wasser = Zellen bis 18 m neben der Linie, deren DGM1 hoechstens 0,12 m ueber W(s) liegt und die mit der Linie zusammenhaengen.
#    Die Rinne wird in Abschnitte geteilt, in denen W um hoechstens 0,12 m faellt; jeder Abschnitt ist eine ebene Wasserflaeche
#    (Spiel: eine Hoehe je Umriss). Verrohrte Stuecke sind kein Wasser.
# Gasometer ist kein Wasser (geschlossener Behaelter, nur von aussen).
# Aufruf auf dem mini in ~/drift/roh/duisburg: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/gelaende_wasser.py
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER
from pyproj import Transformer
from shapely.geometry import LineString, Point, shape, Polygon, MultiPolygon
from shapely.ops import linemerge, unary_union
from rasterio.features import rasterize, shapes
from affine import Affine
from scipy import ndimage as nd
from scipy.ndimage import map_coordinates

R = os.path.expanduser('~/drift/roh/duisburg/')
M = np.load(R + 'zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN'])
G = M['dgm'].astype(np.float64) - H0; D = M['dom'].astype(np.float64) - H0
RAND = (G.shape[0]) // 2                                  # 1500: Zelle (r, c) Mitte bei x = -1500 + c + 0,5, z = -1500 + r + 0,5
assert EW == E0 - RAND and NN == N0 + RAND
TR = Affine(1, 0, -RAND, 0, 1, -RAND)
wasser = []

# ---------------------------------------------------------------- 1. Becken und Teiche aus OSM
for a in json.load(open(R + 'gelaende/osm_wasser.json')):
    g = shape(a['geo'])
    if g.area < 15: continue
    m = rasterize([(g, 1)], G.shape, transform=TR, fill=0, dtype='uint8').astype(bool)
    i = nd.binary_erosion(m, iterations=1)
    if i.sum() < 4: i = m
    ueber = np.mean(D[i] - G[i] > 2)
    sp = float(np.median(G[i])); st = float(G[i].std())
    name = a['tags'].get('name') or {'pond': 'teich', 'basin': 'becken', 'fountain': 'brunnen', 'reservoir': 'becken'}.get(a['tags'].get('water'), 'wasser')
    if ueber > .6 and a['tags'].get('water') != 'pond':
        print('  ueberdeckt, entfaellt:', a['id'], name, round(a['flaeche']), 'm2 (DOM ueber DGM auf %.0f %%)' % (100 * ueber)); continue
    if st > .3: print('  Achtung: DGM1 im Becken uneben', a['id'], name, round(st, 2))
    for p in (g.geoms if isinstance(g, MultiPolygon) else [g]):
        ring = list(p.exterior.coords)[:-1]
        wasser.append(dict(name=name.lower().replace('ü', 'ue').replace('ä', 'ae').replace('ö', 'oe').replace(' ', '_'), art='becken',
                           osm=a['id'], umriss=[[round(x, 2), round(z, 2)] for x, z in ring], hoehe=round(sp, 2), spiegel_nhn=round(sp + H0, 2),
                           flaeche=round(p.area, 1)))
        print('Becken', a['id'], wasser[-1]['name'], round(p.area), 'm2, Spiegel y %.2f (NHN %.2f), Streuung %.2f' % (sp, sp + H0, st))

# ---------------------------------------------------------------- 2. Alte Emscher
J = json.load(open(R + 'osm/park.json'))
t = Transformer.from_crs(4326, 25832, always_xy=True)
nodes = {e['id']: (e['lon'], e['lat']) for e in J['elements'] if e['type'] == 'node' and 'lat' in e}
teile, rohre = [], []
for e in J['elements']:
    tg = e.get('tags', {})
    if e['type'] == 'way' and tg.get('waterway') and tg.get('name') == 'Alte Emscher':
        p = np.array([nodes[n] for n in e['nodes'] if n in nodes]); E, N = t.transform(p[:, 0], p[:, 1])
        ln = LineString(np.c_[E - E0, N0 - N]); teile.append(ln)
        if tg.get('tunnel') in ('yes', 'culvert'): rohre.append(ln)
L = linemerge(teile); assert L.geom_type == 'LineString', L.geom_type
if L.coords[0][0] < L.coords[-1][0]: L = LineString(L.coords[::-1])      # Osten zuerst = flussab
rohr_s = sorted((min(L.project(Point(r.coords[0])), L.project(Point(r.coords[-1]))), max(L.project(Point(r.coords[0])), L.project(Point(r.coords[-1])))) for r in rohre)
print('Alte Emscher', round(L.length), 'm, verrohrt (s):', [(round(a), round(b)) for a, b in rohr_s])
def verrohrt(s, rand=0.0): return any(a - rand <= s <= b + rand for a, b in rohr_s)
h = lambda a, x, z: map_coordinates(a, [np.asarray(z) + RAND - .5, np.asarray(x) + RAND - .5], order=1, mode='nearest')
S = np.arange(0, L.length, 2.0)
tief = np.full(len(S), np.nan)
for k, s in enumerate(S):
    if verrohrt(s, 4): continue
    p = np.array(L.interpolate(s).coords[0])
    if np.abs(p).max() > RAND - 30: continue
    q = np.array(L.interpolate(min(s + 2, L.length)).coords[0]) - np.array(L.interpolate(max(s - 2, 0)).coords[0]); q /= np.linalg.norm(q) + 1e-9
    d = np.arange(-8, 8.1, .5); tief[k] = h(G, p[0] - q[1] * d, p[1] + q[0] * d).min()
# isotone Regression (nicht steigend flussab), je zusammenhaengendem offenem Stueck getrennt
def isoton_fallend(y):
    # Pool-Adjacent-Violators fuer nicht steigende Folge
    w = [[v, 1] for v in y]; i = 0
    while i < len(w) - 1:
        if w[i][0] < w[i + 1][0]:
            v = (w[i][0] * w[i][1] + w[i + 1][0] * w[i + 1][1]) / (w[i][1] + w[i + 1][1]); w[i] = [v, w[i][1] + w[i + 1][1]]; del w[i + 1]
            i = max(i - 1, 0)
        else: i += 1
    return np.concatenate([[v] * n for v, n in w])
W = np.full(len(S), np.nan); ok = ~np.isnan(tief)
lab, n = nd.label(ok)
for j in range(1, n + 1):
    k = np.nonzero(lab == j)[0]
    if len(k) < 5: continue
    # Ausreisser (Bruecken, Bewuchs, Messluecken) vorher daempfen: gleitender Median ueber 11 Punkte (22 m)
    y = nd.median_filter(tief[k], size=11, mode='nearest'); W[k] = isoton_fallend(y)
# Abschnitte: Spiegel faellt im Abschnitt um hoechstens 0,12 m; Grenzen auch an verrohrten Stuecken
abschnitte = []; start = None
for k in range(len(S)):
    if np.isnan(W[k]):
        if start is not None: abschnitte.append((start, k - 1)); start = None
        continue
    if start is None: start = k; continue
    if W[start] - W[k] > .12: abschnitte.append((start, k - 1)); start = k
if start is not None: abschnitte.append((start, len(S) - 1))
# Wasserzellen: nahe der Linie, hoechstens 0,12 m ueber W(s) des naechsten Linienpunkts, zusammenhaengend mit der Linie
nahe = rasterize([(L.buffer(18), 1)], G.shape, transform=TR, fill=0, dtype='uint8').astype(bool)
rr, cc = np.nonzero(nahe); X = -RAND + cc + .5; Z = -RAND + rr + .5
sp = np.array([L.project(Point(x, z)) for x, z in zip(X, Z)])
ks = np.clip(np.rint(sp / 2).astype(int), 0, len(S) - 1)
Ws = W[ks]
nass = np.zeros(G.shape, bool); nass[rr, cc] = (~np.isnan(Ws)) & (G[rr, cc] <= Ws + .12) & (G[rr, cc] >= Ws - .5)
nass = nd.binary_opening(nass, iterations=1) | (nass & nd.binary_erosion(nahe, iterations=17))     # Einzelzellen weg
linie = rasterize([(L, 1)], G.shape, transform=TR, fill=0, dtype='uint8', all_touched=True).astype(bool)
lab, n = nd.label(nass); keep = np.unique(lab[linie & nass]); keep = keep[keep > 0]
nass = np.isin(lab, keep)
abschnitt_von = np.full(G.shape, -1, int); kz = np.zeros(G.shape, int); kz[rr, cc] = ks
for a, (k0, k1) in enumerate(abschnitte):
    m = nass & (kz >= k0) & (kz <= k1); abschnitt_von[m] = a
for a, (k0, k1) in enumerate(abschnitte):
    m = abschnitt_von == a
    if m.sum() < 12: continue
    hoehe = float(np.median(W[k0:k1 + 1]))
    polys = [shape(g) for g, v in shapes(m.astype('uint8'), mask=m, transform=TR) if v == 1]
    for p in polys:
        p = p.simplify(.35, preserve_topology=True)
        if p.area < 8: continue
        if p.interiors: p = Polygon(p.exterior)                       # Inseln (Pfeiler, Bewuchs) zaehlen als Wasser
        ring = list(p.exterior.coords)[:-1]
        wasser.append(dict(name='alte_emscher_%02d' % a, art='fluss', umriss=[[round(x, 2), round(z, 2)] for x, z in ring], hoehe=round(hoehe, 2),
                           spiegel_nhn=round(hoehe + H0, 2), flaeche=round(p.area, 1), s=[round(float(S[k0])), round(float(S[k1]))]))
    print('Alte Emscher Abschnitt %2d  s %4.0f..%4.0f  Spiegel y %.2f (NHN %.2f)  Flaeche %5.0f m2  Teile %d' % (a, S[k0], S[k1], hoehe, hoehe + H0, m.sum(), len(polys)))
# nur, was den Rasterbereich beruehrt
r = RASTER; wasser = [w for w in wasser if any(r['x0'] - 5 <= x <= r['x1'] + 5 and r['z0'] - 5 <= z <= r['z1'] + 5 for x, z in w['umriss'])]
json.dump(dict(wasser=wasser, emscher_spiegel=dict(s=S[::5].round(0).tolist(), w=[None if np.isnan(v) else round(float(v), 3) for v in W[::5]]),
               verrohrt=[[round(a), round(b)] for a, b in rohr_s]), open(R + 'gelaende/wasser.json', 'w'))
print('gelaende/wasser.json', len(wasser), 'Flaechen, zusammen %.0f m2' % sum(w['flaeche'] for w in wasser))
