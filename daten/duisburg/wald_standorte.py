# Baeume der Karte 5 "Duisburg-Nord" aus Laser-DOM1 - DGM1 (Geobasis NRW 2025, dl-de/zero-2-0)
# -> baeume.json laut docs/VERTRAG-duisburg.md (Abschnitt Baeume, Format wie Teufelsberg, 7. Feld Fusshoehe im Ring)
#
# 1. Kronenhoehenmodell DOM1 - DGM1 (1 m, gelaende/dom_spiel.tif - dgm_spiel.tif des Bausteins Gelaende), Gauss sigma 1 m,
#    Spitzen = lokale Maxima mit Fenster je Hoehenklasse (3/5/7/9 m), ab 3 m; Krone je Spitze per Wasserscheide (wie Teufelsberg).
# 2. Raus: keine Vegetation im Farbinfrarot-Luftbild (DOP NRW per WMS, NDVI <= 0,10), LoD2-Grundrisse + 2 m (auch die der Anlagen),
#    Anlagen-Grundrisse (anlagen/grundrisse.json), Wasser (gelaende.json), Strassen, Wege und Gleise aus OSM (Spitze auf dem Weg ->
#    bis 3 m daneben, sonst entfaellt der Baum), befestigte Flaechen der Belagskarte (maske R > 0,5), Hoehe ueber 32 m (Bauwerk).
# 3. Art nach Lage (Vertrag): Birke und Robinie auf Schlacke und an den Anlagen (Park, Industrie), Pappel und Ahorn an der Alten
#    Emscher, Linde, Platane, Ahorn und Eiche an Strassen und in Meiderich; dazu Hoehe je Art und ein weiches Zufallsfeld (Gruppen).
#    Eine Weide gibt es im Waldsatz nicht: Weiden am Wasser werden Pappel (gross) bzw. Strauch/Jungbaum (Unterholz).
# 4. Unterholz (strauch, jungbaum) im verwilderten Industriewald des Parks und an Waldraendern, nicht auf Wegen, Wasser, Gebaeuden.
# 5. Ring ausserhalb des Rasters (max(|x|,|z|) 1024 ... 1400): Baeume wie im Raster, mit Fusshoehe y aus dem DGM (7. Feld, F2).
# 6. Frei halten: keine Krone in Prismen der Anlagen und der Heldenbauten, keine an Durchfluegen, keine an Rohren der Helden
#    (assets/duisburg/helden/kollision.json, rohre.json, helden.json „durchfluege“; fehlen sie, zaehlen nur die Anlagen).
# Aufruf (Mac mini, ~/drift/roh/duisburg/umland/wald): ~/drift/venv/bin/python -I wald_standorte.py [ausgabeordner]
# (Heldenbauten aus einem anderen Ordner zur Probe: Umgebungsvariable DRIFT_HELDEN=<ordner mit Schraegstrich>)
import os, sys, json, glob, collections
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.segmentation import watershed
from skimage.morphology import disk
from shapely.geometry import Polygon, LineString, MultiPolygon, box, Point
from shapely.ops import unary_union
import shapely
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0

R = os.path.expanduser('~/drift/roh/duisburg/'); U = R + 'umland/'; A = os.path.expanduser('~/drift/wt/duisburg/assets/')
OUT = sys.argv[1] if len(sys.argv) > 1 else U + 'wald/out'; os.makedirs(OUT, exist_ok=True)
HELDEN = os.environ.get('DRIFT_HELDEN') or A + 'duisburg/helden/'             # Heldenbauten der Hauptsitzung, sobald geliefert
def helden(n, leer):
    try: return json.load(open(HELDEN + n))
    except Exception: return leer
ARTEN = ['birke', 'robinie', 'pappel', 'ahorn', 'eiche', 'linde', 'platane', 'strauch', 'jungbaum']; IX = {a: i for i, a in enumerate(ARTEN)}
wald = json.load(open(A + 'wald/wald.json')); bplan = json.load(open(A + 'baeume/baeume.json'))
KB = {a: v['kronenansatz'] for a, v in {**bplan['modell'], **wald['modell']}.items() if 'kronenansatz' in v}
print('Kronenansatz', {a: KB.get(a) for a in ARTEN}, flush=True)
rg = np.random.default_rng(24122026); st = {}
INNEN, AUSSEN, RAND = 1024, 1400, 24

# ---------------------------------------------------------------- Raster x/z -1424..1424 (1 m), Pixel (i, j): x = X0 + j + .5, z = Z0 + i + .5
X0 = Z0 = -AUSSEN - RAND; GR = 2 * (AUSSEN + RAND)
def lies(f):
    with rasterio.open(f) as d: a = d.read(1)                                   # Zeile 0 = z -1500 (Norden), Spalte 0 = x -1500
    o = int(X0 + 1500); return a[o:o + GR, o:o + GR].astype(np.float32)
dgm = lies(R + 'gelaende/dgm_spiel.tif'); dom = lies(R + 'gelaende/dom_spiel.tif')
dgm = np.where(np.isfinite(dgm), dgm, np.nanmedian(dgm)); chm = np.clip(np.nan_to_num(dom - dgm, nan=0.), 0, 60)
T = Affine(1, 0, X0, 0, 1, Z0)
def px(x, z): return np.clip(np.floor(np.asarray(z) - Z0).astype(int), 0, GR - 1), np.clip(np.floor(np.asarray(x) - X0).astype(int), 0, GR - 1)

# ---------------------------------------------------------------- Spitzen und Kronen (wie Teufelsberg)
gl = nd.gaussian_filter(chm, 1.0)
tip = np.zeros(gl.shape, bool)
for h0, h1, fen in ((3, 10, 3), (10, 18, 5), (18, 26, 7), (26, 61, 9)):
    mx = nd.maximum_filter(gl, footprint=disk(fen // 2))
    tip |= (gl >= mx) & (gl >= h0) & (gl < h1)
lab, n = nd.label(tip, structure=np.ones((3, 3)))
ii, jj = (np.array(v).round().astype(int) for v in zip(*nd.center_of_mass(tip, lab, range(1, n + 1))))
print('Spitzen roh', n, flush=True)
mk = np.zeros(gl.shape, np.int32); mk[ii, jj] = np.arange(1, n + 1)
seg = watershed(-gl, mk, mask=gl > 1.5)
hs = gl[ii, jj]; hraw = nd.maximum_filter(chm, size=3)[ii, jj]; H = np.minimum(hraw, hs + 3.0)
yy, xx = np.nonzero(seg); k = seg[yy, xx] - 1
ok = (gl[yy, xx] >= .5 * hs[k]) & ((yy - ii[k]) ** 2 + (xx - jj[k]) ** 2 <= (.5 * H[k]) ** 2)
flaeche = np.bincount(k[ok], minlength=n).astype(float)
D = 2 * np.sqrt(np.maximum(flaeche, 1) / np.pi)
D = np.clip(D, np.maximum(1.5, .18 * H), np.minimum(.85 * H + 2, 22))
del yy, xx, k, ok, seg

# ---------------------------------------------------------------- Farbinfrarot (WMS nw_dop_cir, 1 m, x/z -1536..1536): R = NIR, G = Rot
cir = np.zeros((3072, 3072, 3), np.float32)
for j in range(3):
    for i in range(3):
        cir[1024 * j:1024 * (j + 1), 1024 * i:1024 * (i + 1)] = np.asarray(Image.open(U + f'roh/wms_cir/t_{j}_{i}.png').convert('RGB'), np.float32)
o = int(X0 + 1536); cir = cir[o:o + GR, o:o + GR]
ndvi = (cir[..., 0] - cir[..., 1]) / (cir[..., 0] + cir[..., 1] + 1); del cir
ndvi3 = nd.uniform_filter(ndvi, 3)

# ---------------------------------------------------------------- Gebaeude (alle LoD2-Teile, auch Anlagen), Anlagen-Grundrisse, Wasser, Wege, Gleise
from lxml import etree
CG = '{http://www.opengis.net/gml}'; CB = '{http://www.opengis.net/citygml/building/1.0}'; haeuser = []
for e in range(344, 348):
    for nn in range(5704, 5707):
        f = U + f'roh/lod2/LoD2_32_{e}_{nn}_1_NW.gml'
        if not os.path.exists(f): continue
        root = etree.parse(f, etree.XMLParser(huge_tree=True)).getroot()
        for gs in root.iter(CB + 'GroundSurface'):
            for pl in gs.iter(CG + 'posList'):
                a = np.array(pl.text.split(), float).reshape(-1, 3); p = Polygon(np.c_[a[:, 0] - E0, N0 - a[:, 1]]).buffer(0)
                if p.area > .5: haeuser.append(p)
haus = unary_union(haeuser).intersection(box(X0, Z0, -X0, -Z0))
anl = []
for f in (R + 'anlagen/grundrisse.json',):
    try:
        for g in json.load(open(f)): anl.append(Polygon(g['umriss']).buffer(0))
    except Exception as x: print('Anlagen-Grundrisse fehlen:', x, flush=True)
try:                                                                          # Hindernisse der Anlagen (Prismen) als Grundriss
    for p, u_, o_, *_ in json.load(open(A + 'duisburg/anlagen/kollision.json')): anl.append(Polygon(p).buffer(0))
except Exception as x: print('Anlagen-Kollision fehlt:', x, flush=True)
h_pr = [k for k in helden('kollision.json', []) if isinstance(k, list) and len(k) > 2 and isinstance(k[0], list) and len(k[0]) > 2 and k[2] > k[1]]
for p, *_ in h_pr: anl.append(Polygon(p).buffer(0))                           # Prismen der Heldenbauten wie die der Anlagen
anl = unary_union(anl) if anl else None
m_haus = rasterize([(haus.buffer(2.0), 1)] + ([(anl.buffer(1.5), 1)] if anl is not None and not anl.is_empty else []), out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool)
print('LoD2-Grundflaechen', len(haeuser), 'Anlagen', 0 if anl is None else round(anl.area), flush=True)

wj = json.load(open(A + 'duisburg/boden/gelaende.json')) if os.path.exists(A + 'duisburg/boden/gelaende.json') else json.load(open(R + 'gelaende/wasser.json'))
wasser = unary_union([Polygon(w['umriss']).buffer(0) for w in wj['wasser'] if len(w['umriss']) > 2])
from pyproj import Transformer
tr = Transformer.from_crs(4326, 25832, always_xy=True)
J = json.load(open(R + 'osm/park.json')); el = J['elements'] if isinstance(J, dict) else J
knoten = {e['id']: (e['lon'], e['lat']) for e in el if e['type'] == 'node' and 'lat' in e}
breite = {'motorway': 16, 'motorway_link': 8, 'trunk': 14, 'primary': 14, 'secondary': 11, 'tertiary': 9, 'unclassified': 7, 'residential': 7, 'living_street': 6,
          'service': 4.5, 'track': 3.5, 'cycleway': 2.5, 'bridleway': 3, 'footway': 2, 'path': 2, 'pedestrian': 4, 'steps': 2.5}
STRASSE = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street')
linien, strassen, gleise, flusslinien, ind = [], [], [], [], []
PARK = None
def xy_von(refs):
    ll = [knoten[q] for q in refs if q in knoten]
    if len(ll) < 2: return None
    E, N = tr.transform(*np.array(ll).T); return np.c_[E - E0, N0 - N]
ways = {e['id']: e for e in el if e['type'] == 'way'}
for e in el:
    if e['type'] != 'way': continue
    t = e.get('tags', {}); xy = xy_von(e.get('nodes', []))
    if xy is None: continue
    hw = t.get('highway')
    if hw in breite and t.get('tunnel') != 'yes' and t.get('area') != 'yes' and t.get('bridge') != 'yes':
        g = LineString(xy).buffer(breite[hw] / 2 + .4, cap_style=2); linien.append(g)
        if hw in STRASSE: strassen.append(LineString(xy))
    if t.get('railway') in ('rail', 'tram', 'light_rail', 'narrow_gauge', 'disused') and t.get('bridge') != 'yes':
        gleise.append(LineString(xy).buffer(2.2, cap_style=2))
    if t.get('waterway') in ('river', 'stream', 'canal', 'drain', 'ditch'): flusslinien.append(LineString(xy))
    if t.get('landuse') in ('industrial', 'railway') and len(xy) > 3: ind.append(Polygon(xy).buffer(0))
for e in el:
    if e['type'] == 'relation' and e['id'] == 9487766:
        from shapely.ops import polygonize, linemerge
        rl = [LineString(xy) for m in e.get('members', []) if m['type'] == 'way' and m['ref'] in ways for xy in [xy_von(ways[m['ref']].get('nodes', []))] if xy is not None]
        PARK = unary_union(list(polygonize(linemerge(unary_union(rl)))))
weg = unary_union(linien + gleise); strasse = unary_union(strassen) if strassen else None
fluss = unary_union([wasser] + [l.buffer(3) for l in flusslinien]); industrie = unary_union(ind) if ind else None
print('OSM: Wege', len(linien), 'Gleise', len(gleise), 'Gewaesserlinien', len(flusslinien), 'Industrie', len(ind), 'Park %.0f ha' % (PARK.area / 1e4 if PARK else 0), flush=True)
m_weg = rasterize([(weg, 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool)
m_see = rasterize([(wasser.buffer(.5), 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool)
# Belagskarte des Bausteins Boden (R = befestigt), falls schon da (1 m, Zeile 0 = z -1024)
MASKE = None
for f in (A + 'duisburg/boden/maske.jpg', R + 'boden/maske.png', R + 'boden/out/maske.png'):
    if os.path.exists(f):
        Rm = np.asarray(Image.open(f).convert('RGB'))[..., 0].astype(np.float32) / 255
        if Rm.shape == (2048, 2048): MASKE = Rm; print('Belagskarte', f, flush=True); break
m_belag = np.zeros((GR, GR), bool)
o_ = int(-INNEN - X0)                                                         # Raster x/z -1024..1024 ab Pixel 400
if MASKE is not None: m_belag[o_:o_ + 2048, o_:o_ + 2048] = MASKE > .5

# ---------------------------------------------------------------- Auswahl
x = X0 + jj + .5; z = Z0 + ii + .5
drin = (np.abs(x) <= AUSSEN) & (np.abs(z) <= AUSSEN)
veg = ndvi3[ii, jj] > .10
keep = drin & veg & ~m_haus[ii, jj] & (H <= 32)
st['spitzen'] = int(drin.sum()); st['ohne_vegetation'] = int((drin & ~veg).sum()); st['an_gebaeuden'] = int((drin & veg & m_haus[ii, jj]).sum())
sperr = m_weg | m_see | m_haus | m_belag
dist, (ni, nj) = nd.distance_transform_edt(sperr, return_indices=True)
auf = keep & sperr[ii, jj]; geschoben = auf & (dist[ii, jj] <= 3.0) & ~m_see[ii, jj] & ~m_haus[ii, jj]
weg_raus = auf & ~geschoben
ii2, jj2 = ii.copy(), jj.copy(); ii2[geschoben] = ni[ii[geschoben], jj[geschoben]]; jj2[geschoben] = nj[ii[geschoben], jj[geschoben]]
x = np.where(geschoben, X0 + jj2 + .5 + rg.uniform(-.3, .3, n), x + rg.uniform(-.4, .4, n)); z = np.where(geschoben, Z0 + ii2 + .5 + rg.uniform(-.3, .3, n), z + rg.uniform(-.4, .4, n))
keep &= ~weg_raus
im_see = shapely.contains_xy(wasser.buffer(.5), x, z)
keep &= ~im_see
st['geschoben'] = int(geschoben.sum()); st['auf_weg_entfallen'] = int(weg_raus.sum())
print('Auswahl', int(keep.sum()), st, flush=True)
frei_ = drin & ~m_haus[ii, jj]
print('NDVI der Spitzen ausserhalb Gebaeuden (5/25/50/75/95 %):', np.percentile(ndvi3[ii[frei_], jj[frei_]], [5, 25, 50, 75, 95]).round(3), 'Hoehe ohne Vegetation (50/90 %):', np.percentile(H[frei_ & ~veg], [50, 90]).round(1), flush=True)

# ---------------------------------------------------------------- Arten nach Lage
ip, jp = px(x, z)
in_park = shapely.contains_xy(PARK, x, z) if PARK is not None else np.zeros(n, bool)
in_ind = shapely.contains_xy(industrie, x, z) if industrie is not None else np.zeros(n, bool)
am_fluss = shapely.dwithin(fluss, shapely.points(x, z), 25) if hasattr(shapely, 'dwithin') else np.array([fluss.distance(Point(a, b)) < 25 for a, b in zip(x, z)])
an_str = shapely.dwithin(strasse, shapely.points(x, z), 12) if strasse is not None else np.zeros(n, bool)
MISCH = {   # Art: (Anteil, typische Hoehe m)
 'huette': [('birke', .42, 14.), ('robinie', .26, 14.), ('pappel', .08, 22.), ('ahorn', .12, 15.), ('eiche', .07, 16.), ('linde', .03, 15.), ('platane', .02, 17.)],
 'fluss': [('pappel', .32, 22.), ('ahorn', .22, 15.), ('birke', .18, 14.), ('robinie', .08, 14.), ('eiche', .10, 17.), ('linde', .07, 15.), ('platane', .03, 17.)],
 'strasse': [('linde', .34, 15.), ('platane', .20, 18.), ('ahorn', .24, 14.), ('eiche', .10, 17.), ('robinie', .06, 13.), ('birke', .06, 13.)],
 'siedlung': [('ahorn', .26, 13.), ('birke', .20, 13.), ('linde', .15, 14.), ('eiche', .10, 15.), ('robinie', .11, 13.), ('platane', .05, 16.), ('pappel', .07, 20.), ('jungbaum', .06, 6.)]}
zone = np.where(am_fluss, 'fluss', np.where(in_park | in_ind, 'huette', np.where(an_str, 'strasse', 'siedlung')))
feld = {}
for a_ in ARTEN:
    f_ = nd.gaussian_filter(rg.normal(0, 1, (GR // 4 + 1, GR // 4 + 1)), 3.5); f_ /= f_.std() + 1e-9
    feld[a_] = np.exp(.8 * nd.zoom(f_, 4, order=1)[:GR, :GR])
art = np.full(n, -1)
for t in np.nonzero(keep)[0]:
    namen = MISCH[zone[t]]
    p = np.array([w * (np.exp(-.5 * (np.log(H[t] / hh) / .35) ** 2) + .03) * feld[a_][ip[t], jp[t]] for a_, w, hh in namen])
    art[t] = IX[namen[rg.choice(len(namen), p=p / p.sum())][0]]
keep &= art >= 0
st['zonen'] = {z_: int((keep & (zone == z_)).sum()) for z_ in MISCH}

# ---------------------------------------------------------------- Instanzen: Raster ohne, Ring mit Fusshoehe (F2)
def dgm_bei(xa, za):
    fx, fz = xa - X0 - .5, za - Z0 - .5; j = np.clip(np.floor(fx).astype(int), 0, GR - 2); i = np.clip(np.floor(fz).astype(int), 0, GR - 2); tx, tz = fx - j, fz - i
    return dgm[i, j] * (1 - tx) * (1 - tz) + dgm[i, j + 1] * tx * (1 - tz) + dgm[i + 1, j] * (1 - tx) * tz + dgm[i + 1, j + 1] * tx * tz
I = []; ring_n = 0
for t in np.nonzero(keep)[0]:
    a_ = ARTEN[art[t]]; h = float(H[t]); d = float(D[t])
    if a_ == 'jungbaum': h = min(h, 7.5); d = min(d, h * .7)
    v = [round(float(x[t]), 1), round(float(z[t]), 1), round(h, 1), round(d, 1), int(art[t]), round(KB[a_] * h, 1)]
    if max(abs(x[t]), abs(z[t])) >= INNEN: v.append(round(float(dgm_bei(x[t], z[t])), 2)); ring_n += 1
    I.append(v)
st['baeume'] = len(I); st['ring'] = ring_n

# ---------------------------------------------------------------- Unterholz im Industriewald des Parks und an Waldraendern (nur im Raster)
ys, xs = np.mgrid[0:GR, 0:GR]; XX = X0 + xs + .5; ZZ = Z0 + ys + .5
im_raster = (np.abs(XX) < INNEN - .5) & (np.abs(ZZ) < INNEN - .5)
wald_ = gl > 4; anteil = nd.uniform_filter(wald_.astype(np.float32), 31)
offen = (gl < 2) & (anteil < .25)
luecke = (gl < 3) & (anteil >= .35) & (ndvi3 > .18)
rand = ~offen & (nd.distance_transform_edt(~offen) <= 8) & (anteil >= .15) & (ndvi3 > .15)
unter = wald_ & ~rand
parkm = rasterize([(PARK, 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool) if PARK is not None else np.zeros((GR, GR), bool)
indm = rasterize([(industrie, 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool) if industrie is not None else np.zeros((GR, GR), bool)
wild = parkm | indm
gesperrt = nd.binary_dilation(m_weg | m_belag, iterations=2) | nd.binary_dilation(m_see, iterations=1) | m_haus | offen | ~im_raster
rausch = nd.gaussian_filter(rg.normal(0, 1, (GR, GR)), 5); rausch /= rausch.std() + 1e-9; klumpen = np.exp(.9 * rausch - .4)
DICHTE = {'strauch': wild * (unter * .016 + luecke * .034 + rand * .036) + ~wild * rand * .005,     # Industriewald: Gebuesch und Jungwuchs dicht
          'jungbaum': wild * (unter * .011 + luecke * .018 + rand * .014) + ~wild * rand * .002}
baum_kd = cKDTree(np.array([v[:2] for v in I])); Uh = []; zahl = {}
for a_, dd in DICHTE.items():
    p = np.where(gesperrt, 0, dd * klumpen); w = rg.random(p.shape) < p
    yy, xx = np.nonzero(w); m_ = len(yy); ux = X0 + xx + rg.uniform(.05, .95, m_); uz = Z0 + yy + rg.uniform(.05, .95, m_)
    frei = baum_kd.query(np.c_[ux, uz])[0] >= .85; ux, uz = ux[frei], uz[frei]; ort = (yy[frei], xx[frei]); m_ = len(ux)
    if a_ == 'strauch': h = np.clip(np.exp(rg.normal(np.log(1.6), .30, m_)) * (1 + .25 * (luecke | rand)[ort]), .6, 3.0); d = h * rg.uniform(.9, 1.3, m_)
    else: h = np.clip(np.exp(rg.normal(np.log(3.8), .30, m_)) * (1 + .2 * luecke[ort]), 2.0, 7.0); d = h * rg.uniform(.5, .7, m_)
    for k_ in range(m_): Uh.append([round(float(ux[k_]), 1), round(float(uz[k_]), 1), round(float(h[k_]), 2), round(float(d[k_]), 2), IX[a_], round(float(KB[a_] * h[k_]), 2)])
    zahl[a_] = m_
st['unterholz'] = zahl
print('Unterholz', zahl, flush=True)

# ---------------------------------------------------------------- Durchfluege und Anlagen frei halten (Pruefung durchflug_frei)
# Krone im Spiel: Sechseck mit 0,45 x gezeichnetem Durchmesser von Fuss + max(1,5; Ansatz) bis Fuss + 0,92 x Hoehe (src/berlin.js).
# Weg faellt ein Baum, dessen Krone (Radius 0,6 x D, mit Reserve fuer den gezeichneten Durchmesser) naeher als 2 m an eine
# Durchflug-Strecke aus anlagen.json reicht und der in deren Hoehe (+-2,5 m) steht, und ein Baum, dessen Krone (Radius 0,45 x D)
# ein Prisma der Anlagen in gleicher Hoehe schneidet (unter einer Rohrbruecke, in einer Wand). Das nDOM sieht unter Bruecken
# oft Laub neben dem Rohr; die Stammfuesse halten schon 1,5 m Abstand zu den Prismen.
def boden_y(v): return v[6] if len(v) > 6 else float(dgm_bei(np.array([v[0]]), np.array([v[1]]))[0])
dfl = []
try: dfl = json.load(open(A + 'duisburg/anlagen/anlagen.json')).get('durchfluege') or []
except Exception as x: print('Durchfluege fehlen:', x, flush=True)
hj = helden('helden.json', {}); dfl += [f_ for f_ in ((hj.get('durchfluege') if isinstance(hj, dict) else None) or []) if isinstance(f_, dict)]
dfl = [(LineString([(f_['von'][0], f_['von'][2]), (f_['bis'][0], f_['bis'][2])]), min(f_['von'][1], f_['bis'][1]), max(f_['von'][1], f_['bis'][1]))
       for f_ in dfl if len(f_.get('von') or []) == 3 and len(f_.get('bis') or []) == 3]
prismen = []
try: prismen = [(Polygon(p_), u_, o_) for p_, u_, o_, *_ in json.load(open(A + 'duisburg/anlagen/kollision.json'))]
except Exception as x: print('Anlagen-Kollision fehlt:', x, flush=True)
prismen += [(Polygon(p_).buffer(0), u_, o_) for p_, u_, o_, *_ in h_pr]
baum_p = shapely.STRtree([q for q, _, _ in prismen]) if prismen else None
# Rohre der Helden (Kapseln a-b mit Radius r, Spielkoordinaten x, y, z): Achse des Baums in Proben hoechstens 1 m auseinander,
# Stamm (0,3 m) bis zum Kronenansatz, darueber Krone (0,45 x D); weg, wenn eine Probe naeher als r + Radius an die Rohrachse kommt
rohre = [(np.array(k['a'], float), np.array(k['b'], float), float(k['r'])) for k in helden('rohre.json', [])
         if isinstance(k, dict) and len(k.get('a') or []) == 3 and len(k.get('b') or []) == 3 and float(k.get('r') or 0) > 0]
if rohre:
    r_kas = np.array([[min(a[0], b[0]) - r, max(a[0], b[0]) + r, min(a[2], b[2]) - r, max(a[2], b[2]) + r] for a, b, r in rohre])
def rohr_trifft(x_, z_, g_, unten_k, oben_k, d_):
    if not rohre: return False
    e_ = .45 * d_ + .3
    for k_ in np.nonzero((r_kas[:, 0] - e_ <= x_) & (x_ <= r_kas[:, 1] + e_) & (r_kas[:, 2] - e_ <= z_) & (z_ <= r_kas[:, 3] + e_))[0]:
        a_, b_, r_ = rohre[k_]; u_ = b_ - a_; l_ = float(u_ @ u_)
        ys = np.linspace(g_, oben_k, max(2, int(np.ceil(oben_k - g_)) + 1)); P = np.c_[np.full(len(ys), x_), ys, np.full(len(ys), z_)]
        t_ = np.clip(((P - a_) @ u_) / l_, 0, 1) if l_ > 0 else np.zeros(len(ys))
        if (np.linalg.norm(P - (a_ + t_[:, None] * u_), axis=1) < r_ + np.where(ys < unten_k, .3, .45 * d_)).any(): return True
    return False
weg_n = collections.Counter()
def frei_halten(v):
    x_, z_, h_, d_ = v[0], v[1], v[2], v[3]; g_ = boden_y(v); unten_k = g_ + max(1.5, v[5]); oben_k = g_ + .92 * h_
    for lin_, y0_, y1_ in dfl:
        if g_ + h_ > y0_ - 2.5 and g_ < y1_ + 2.5 and lin_.distance(Point(x_, z_)) < .6 * d_ + 2.0: weg_n['durchflug'] += 1; return False
    if baum_p is not None:
        for k_ in baum_p.query(Point(x_, z_).buffer(max(.45 * d_, .3), 8), predicate='intersects'):
            _, u_, o_ = prismen[k_]
            if u_ < oben_k and o_ > unten_k: weg_n['anlage'] += 1; return False
    if rohr_trifft(x_, z_, g_, unten_k, oben_k, d_): weg_n['rohr'] += 1; return False
    return True
vor_ = len(I) + len(Uh); I = [v for v in I if frei_halten(v)]; Uh = [v for v in Uh if frei_halten(v)]
st['durchflug_anlagen_entfernt'] = dict(weg_n); st['baeume'] = len(I); st['ring'] = sum(len(v) > 6 for v in I)
print('Durchfluege', len(dfl), 'Prismen', len(prismen), '(Helden', len(h_pr), ') Rohre', len(rohre), 'entfernt', dict(weg_n), 'von', vor_, flush=True)

# ---------------------------------------------------------------- Ausgabe
alle = I + Uh
alle.sort(key=lambda v: (int((v[1] + 1424) // 256), int((v[0] + 1424) // 256), v[1], v[0]))
plan = {"arten": ARTEN, "instanzen": alle, "ring": {"innen": INNEN, "aussen": AUSSEN},
        "hinweis": "x, z Spielkoordinaten (Stammfuss unter der Kronenspitze), hoehe = Spitze ueber DGM1 aus Laser-DOM1 (NRW 2025), kronendurchmesser aus der Kronenflaeche (Wasserscheide), "
                   "kronenansatz in m ueber Grund = Kronenansatz des Modells der Art x Hoehe. Art nach Lage (Park/Industrie, Alte Emscher, Strasse, Siedlung), Hoehe und Zufallsfeld, nicht kartiert. "
                   "Arten birke, robinie, pappel, eiche, strauch, jungbaum aus assets/wald/wald.glb; ahorn, linde, platane aus assets/baeume/baeume.glb. "
                   "Instanzen ausserhalb des Rasters (Ring max(|x|,|z|) 1024-1400) tragen als 7. Feld die Fusshoehe y aus dem DGM1 (F2).",
        "quellen": ["Geobasis NRW: DOM1 und DGM1 (Laserscanning, Stand 2025), LoD2 (Stand 2026), DOP Farbinfrarot (WMS wms_nw_dop, Ebene nw_dop_cir) - Datenlizenz Deutschland Zero 2.0",
                    "OpenStreetMap-Mitwirkende (ODbL): Wege, Gleise, Gewaesser, Industrieflaechen, Umriss des Landschaftsparks (Relation 9487766)"]}
json.dump(plan, open(OUT + '/baeume.json', 'w'), separators=(',', ':'))
Iarr = np.array([v[:6] for v in alle])
st['anzahl'] = len(alle); st['groesse_byte'] = os.path.getsize(OUT + '/baeume.json')
st['anteil'] = {a_: round(float((Iarr[:, 4] == k_).mean() * 100), 1) for k_, a_ in enumerate(ARTEN)}
st['hoehe'] = {a_: [round(float(v), 1) for v in np.percentile(Iarr[Iarr[:, 4] == k_, 2], [5, 50, 95])] for k_, a_ in enumerate(ARTEN) if (Iarr[:, 4] == k_).any()}
st['wald_ha_raster'] = round(float((gl[o_:o_ + 2048, o_:o_ + 2048] > 4).sum() / 1e4), 1)
json.dump(st, open(OUT + '/statistik.json', 'w'), indent=1, ensure_ascii=False)
np.savez_compressed(OUT + '/kontrolle.npz', chm=gl[o_:o_ + 2048, o_:o_ + 2048].astype(np.float16), ndvi=ndvi3[o_:o_ + 2048, o_:o_ + 2048].astype(np.float16))
print(json.dumps(st, ensure_ascii=False), flush=True)
