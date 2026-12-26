# Baumstandorte Karte 0 "Cinque Torri" -> assets/cinque/baeume.json (Format wie assets/teufelsberg/baeume.json, docs/VERTRAG-teufelsberg.md F2).
# Vorbild daten/teufelsberg/wald_standorte.py (unveraendert). Eingaben auf dem Mac mini unter ~/drift/roh/cinque/ (Baustein Baeume, Rahmen, Boden).
#
# 1. Kronenhoehe kronen_spiel.npz (wald_hoehe.py: CHM 2021 Cortina, sonst nDSM PST 2009/2010), Gauss sigma 1 m, Spitzen = lokale Maxima mit
#    Fenster je Hoehenklasse (3/5/7/9 m) ab 3 m; Krone je Spitze per Wasserscheide (Teile ueber halber Hoehe, hoechstens 0,5 h von der Spitze).
# 2. Raus: kein Gruen im Sentinel-2-Bild (NDVI 11.08.2023 < 0,2: Fels, Geroell, Kanten der Tuerme), ueber 42 m, Steilwand (> 58 Grad),
#    Gebaeude (Edifici del Veneto + OSM) + 2 m, Wasser, Lifttrassen (Sessel-/Kabinenbahn, Schlepplift +-7 m, Materialseilbahn +-3 m),
#    Spitze auf einem Weg -> bis 3 m daneben geschoben, sonst entfaellt der Baum.
# 3. Latschen (Pinus mugo) und Gruenerlen als Teppich: in Mughete/Alnete der Waldkarte (Regione del Veneto) auf einem Raster von 3,2 m, wo
#    die Kronenhoehe 0,6-3,5 m ist; Hoehe = Kronenhoehe dort, Breite 1,6-2,4 x Hoehe.
# 4. Ohne Messung (35 % des Rasters, SW-Haelfte): je 10-m-Zelle so viele Baeume wie im gemessenen Teil derselben Schicht
#    (WorldCover-Klasse x Waldkategorie x 100-m-Hoehenstufe), Groessen und Arten von dort gezogen, Abstand nach Kronen (nachempfunden).
# 5. Art: Waldkategorie und -typ (Carta forestale Regione del Veneto) x Hoehe ueber Meer x Baumhoehe x weiches Zufallsfeld (Arten in Gruppen).
# 6. Kronenansatz = Kronenansatz des Modells der Art x Hoehe. Fusshoehe: wie Teufelsberg aus dem Gelaende (6 Felder, kein 7. Feld im Raster).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/wald_standorte.py ~/drift/roh/cinque <ausgabeordner>
import os, sys, json, glob, collections, time
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.segmentation import watershed
from skimage.morphology import disk
from shapely.geometry import shape, Polygon, LineString, Point, mapping
from shapely.ops import unary_union, transform as sh_tr
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import reproject, Resampling
from rasterio.crs import CRS
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, KARTE

R = sys.argv[1]; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); W = R + '/wald'; t0 = time.time()
ARTEN = ['laerche', 'zirbe', 'fichte', 'latsche', 'strauch']
KB = {'laerche': .30, 'zirbe': .12, 'fichte': .10, 'latsche': .0, 'strauch': .05}   # Ersatz, bis die Modelle stehen (info_alpen.json)
for f in (W + '/modell/info_alpen.json', os.path.expanduser('~/drift/wt/cinque/assets/wald/wald.json')):
    try:
        j = json.load(open(f)); KB.update({k: v['kronenansatz'] for k, v in j.get('modell', j).items() if k in KB})
    except Exception: pass
print('Kronenansatz', KB, flush=True)
rg = np.random.default_rng(24122026)
N = 5121; X0 = -2560
TG = Affine(1, 0, X0 - .5, 0, 1, X0 - .5)                                        # rasterize: Spalte = x + 2560,5, Zeile = z + 2560,5 (Spielkoordinaten)
def pix(x, z): return np.clip(np.rint(np.asarray(z) - X0).astype(int), 0, N - 1), np.clip(np.rint(np.asarray(x) - X0).astype(int), 0, N - 1)
UTM = CRS.from_epsg(32632)
def nach_spiel(epsg):
    t = Transformer.from_crs(epsg, 32632, always_xy=True)
    return lambda g: sh_tr(lambda a, b, c=None: (lambda e, n: (np.asarray(e) - E0, N0 - np.asarray(n)))(*t.transform(a, b)), g)

# ---------------------------------------------------------------- Kronenhoehe
K = np.load(W + '/kronen_spiel.npz'); chm = K['h'].astype(np.float32); quelle = K['quelle']; gemessen = np.isfinite(chm)
chm0 = np.clip(np.nan_to_num(chm, nan=0.), 0, 70); gl = nd.gaussian_filter(chm0, 1.0); del chm
print('Kronenhoehe', chm0.shape, 'gemessen', round(float(gemessen.mean()), 3), flush=True)

# ---------------------------------------------------------------- Gelaende (TINITALY 10 m, nur fuer Hoehenstufen und Steilwaende)
dgm = np.full((N // 2 + 1, N // 2 + 1), np.nan, np.float32); T2 = Affine(2, 0, E0 + X0 - 1, 0, -2, N0 - X0 + 1)   # 2 m, Pixelmitte x = -2560 + 2 k
for f in glob.glob(R + '/gelaende/tin/tin_*.tif'):
    with rasterio.open(f) as d:
        b = d.bounds
        if b.right < E0 - 2600 or b.left > E0 + 2600 or b.top < N0 - 2600 or b.bottom > N0 + 2600: continue
        o = np.full(dgm.shape, np.nan, np.float32)
        reproject(d.read(1).astype(np.float32), o, src_transform=d.transform, src_crs=d.crs, dst_transform=T2, dst_crs=UTM, src_nodata=d.nodata, dst_nodata=np.nan, resampling=Resampling.bilinear)
        m = np.isfinite(o) & ~np.isfinite(dgm); dgm[m] = o[m]
dgm = np.where(np.isfinite(dgm), dgm, np.nanmedian(dgm))
gy, gx = np.gradient(dgm, 2.0); hang = np.degrees(np.arctan(np.hypot(gx, gy)))
def hoehe_m(x, z): return nd.map_coordinates(dgm, [(np.asarray(z) - X0) / 2, (np.asarray(x) - X0) / 2], order=1, mode='nearest')
def hang_g(x, z): return nd.map_coordinates(hang, [(np.asarray(z) - X0) / 2, (np.asarray(x) - X0) / 2], order=1, mode='nearest')
print('Gelaende', dgm.shape, 'H', round(float(dgm.min())), round(float(dgm.max())), flush=True)

# ---------------------------------------------------------------- Sentinel-2 NDVI (10 m) und WorldCover 2021 (Klassen, 10 m Spielraster)
s2 = np.load(R + '/boden/s2/S2A_32TQS_20230811_0_L2A.npz'); rf = s2['refl'].astype(np.float32); st2 = s2['transform']
ndvi = (rf[3] - rf[2]) / np.maximum(rf[3] + rf[2], 1e-3)
def ndvi_bei(x, z):
    e = E0 + np.asarray(x); n = N0 - np.asarray(z); c = (e - st2[2]) / st2[0] - .5; r = (n - st2[5]) / st2[4] - .5
    return nd.map_coordinates(ndvi, [r, c], order=1, mode='nearest')
N10 = 512; T10 = Affine(10, 0, E0 + X0, 0, -10, N0 - X0)                         # Zelle (a, b): x = -2560 + 10 b .. +10
wc = np.zeros((N10, N10), np.uint8)
with rasterio.open(R + '/boden/worldcover/worldcover_2021.tif') as d:
    reproject(d.read(1), wc, src_transform=d.transform, src_crs=d.crs, dst_transform=T10, dst_crs=UTM, resampling=Resampling.mode)
print('WorldCover', collections.Counter(wc.ravel().tolist()).most_common(8), flush=True)

# ---------------------------------------------------------------- Waldkarte Regione del Veneto (Kategorien, Typen, Deckung)
fk = json.load(open(W + '/roh/c0605011_categforestali_c.json')); zu = nach_spiel(3003)
KAT = []; formen = []
for f in fk['features']:
    p = f['properties']; g = zu(shape(f['geometry']))
    if g.is_empty: continue
    KAT.append({k: p.get(k) for k in ('categoria', 'tipo', 'copertura', 'specifiche')}); formen.append((g, len(KAT)))
kat = rasterize(formen, out_shape=(N, N), transform=TG, dtype='int16') - 1                    # -1 = keine Kategorie
print('Waldkarte', len(KAT), 'Flaechen;', collections.Counter(k['categoria'] for k in KAT).most_common(), flush=True)
def katname(i): return KAT[i]['categoria'] if i >= 0 else ''
def typname(i): return (KAT[i]['tipo'] or '') if i >= 0 else ''

# ---------------------------------------------------------------- Gebaeude, Wege, Wasser, Lifte
haeuser = []
# Edifici liegt gegenueber LiDAR/CHM um x +4, z +4 m versetzt (Abgleich der Dachhoehen, daten/cinque/gebaeude_bauen.py VERSATZ_EDIFICI). Fuer die Auswahl
# bleibt die erste Lage ohne Versatz: Sie bestimmt die Zufallsfolge, und das Bodenbild (Baustein Boden) malt die Kronen genau unter diese Liste.
# Die richtig liegenden Grundrisse wirken danach nur als Filter am Ende (Baeume in Gebaeuden + 1 m entfallen, sonst aendert sich nichts).
from shapely.affinity import translate
ed = json.load(open(R + '/gebaeude/roh/edifici_veneto_feb2022.json')); zu7 = nach_spiel(7795); haeuser_richtig = []
for f in ed['features']:
    g = zu7(shape(f['geometry'])).buffer(0)
    if not g.is_empty: haeuser.append(g); haeuser_richtig.append(translate(g, 4.0, 4.0))
osm = json.load(open(R + '/osm/overpass_bauten.json'))['elements']; ll = Transformer.from_crs(4326, 32632, always_xy=True)
kn = {e['id']: (e['lon'], e['lat']) for e in osm if e['type'] == 'node' and 'lon' in e}
def linie(e):
    q = [kn[i] for i in e.get('nodes', []) if i in kn]
    if len(q) < 2: return None
    lo, la = np.array(q).T; ee, nn = ll.transform(lo, la); return np.c_[ee - E0, N0 - nn]
BREITE = {'motorway': 16, 'trunk': 14, 'primary': 11, 'secondary': 9, 'tertiary': 8, 'unclassified': 6, 'residential': 6, 'service': 4.5, 'track': 3.5,
          'footway': 1.6, 'path': 1.2, 'bridleway': 2, 'steps': 2, 'cycleway': 2.5, 'pedestrian': 4}
wege, wasser, lifte = [], [], []
for e in osm:
    if e['type'] != 'way': continue
    t = e.get('tags', {}); xy = linie(e)
    if xy is None: continue
    if 'building' in t and len(xy) > 3: haeuser.append(Polygon(xy).buffer(0)); haeuser_richtig.append(haeuser[-1])
    elif t.get('highway') in BREITE and t.get('tunnel') != 'yes' and t.get('area') != 'yes': wege.append(LineString(xy).buffer(BREITE[t['highway']] / 2 + .3, cap_style=2))
    elif (t.get('natural') == 'water' or t.get('water')) and len(xy) > 3: wasser.append(Polygon(xy).buffer(0))
    elif t.get('aerialway') and t['aerialway'] not in ('station', 'pylon'):
        lifte.append(LineString(xy).buffer(3. if t['aerialway'] in ('goods', 'cable_car') else 7., cap_style=2))
haus = unary_union(haeuser); weg = unary_union(wege); see = unary_union(wasser) if wasser else Polygon(); lift = unary_union(lifte)
ras = lambda g: rasterize([(g, 1)], out_shape=(N, N), transform=TG, dtype='uint8').astype(bool) if not g.is_empty else np.zeros((N, N), bool)
m_haus, m_weg, m_see, m_lift = ras(haus.buffer(2.)), ras(weg), ras(see), ras(lift)
print('Gebaeude', len(haeuser), 'Wege', len(wege), 'Wasser', len(wasser), 'Lifte', len(lifte), round(time.time() - t0), 's', flush=True)

# ---------------------------------------------------------------- Spitzen und Kronen
tip = np.zeros(gl.shape, bool)
for h0, h1, fen in ((3, 10, 3), (10, 18, 5), (18, 26, 7), (26, 71, 9)):
    mx = nd.maximum_filter(gl, footprint=disk(fen // 2)); tip |= (gl >= mx) & (gl >= h0) & (gl < h1)
tip &= gemessen
lab, n = nd.label(tip, structure=np.ones((3, 3)))
ii, jj = (np.array(v).round().astype(int) for v in zip(*nd.center_of_mass(tip, lab, range(1, n + 1))))
print('Spitzen roh', n, flush=True)
mk = np.zeros(gl.shape, np.int32); mk[ii, jj] = np.arange(1, n + 1)
seg = watershed(-gl, mk, mask=gl > 1.5)
hs = gl[ii, jj]; hraw = nd.maximum_filter(chm0, size=3)[ii, jj]; H = np.minimum(hraw, hs + 3.0)
yy, xx = np.nonzero(seg); k = seg[yy, xx] - 1
ok = (gl[yy, xx] >= .5 * hs[k]) & ((yy - ii[k]) ** 2 + (xx - jj[k]) ** 2 <= (.5 * H[k]) ** 2)
fl = np.bincount(k[ok], minlength=n).astype(float); del yy, xx, k, ok, seg, mk, lab
D = np.clip(2 * np.sqrt(np.maximum(fl, 1) / np.pi), np.maximum(1.5, .18 * H), np.minimum(.85 * H + 2, 20))
x = X0 + jj.astype(float); z = X0 + ii.astype(float)
nv = ndvi_bei(x, z); hg = hang_g(x, z)
gruen = nv > .20; nicht_hoch = H < 42; nicht_wand = hg < 58
print('ohne Gruen', int((~gruen).sum()), 'ueber 42 m', int((~nicht_hoch).sum()), 'Steilwand', int((~nicht_wand).sum()), flush=True)
keep = gruen & nicht_hoch & nicht_wand & ~m_haus[ii, jj] & ~m_lift[ii, jj]
sperr = m_weg | m_see | m_haus | m_lift
dist, (ni, nj) = nd.distance_transform_edt(sperr, return_indices=True)
auf = sperr[ii, jj] & keep; schieb = auf & (dist[ii, jj] <= 3) & ~m_see[ii, jj] & ~m_haus[ii, jj] & ~m_lift[ii, jj]
ii2, jj2 = ii.copy(), jj.copy(); ii2[schieb] = ni[ii[schieb], jj[schieb]]; jj2[schieb] = nj[ii[schieb], jj[schieb]]
# nach dem Schieben eine Zelle weiter weg vom Rand (sonst steht der Stamm auf der Kante)
keep &= ~(auf & ~schieb); x = X0 + jj2.astype(float); z = X0 + ii2.astype(float)
print('geschoben', int(schieb.sum()), 'auf Weg/Wasser entfallen', int((auf & ~schieb).sum()), 'bleiben', int(keep.sum()), round(time.time() - t0), 's', flush=True)
BAUM = dict(x=x[keep], z=z[keep], h=H[keep], d=D[keep], kat=kat[ii[keep], jj[keep]], q=quelle[ii[keep], jj[keep]].astype(int))

# ---------------------------------------------------------------- Latschen und Gruenerlen (Teppich in Mughete/Alnete)
TEP = {'Mughete': 'latsche', 'Alnete': 'strauch'}
tk = np.array([TEP.get(katname(i), '') for i in range(len(KAT))] + [''])
g3 = 4.2; gx_, gz_ = np.meshgrid(np.arange(X0 + 1.6, 2560, g3), np.arange(X0 + 1.6, 2560, g3)); gx_ = (gx_ + rg.uniform(-1.6, 1.6, gx_.shape)).ravel(); gz_ = (gz_ + rg.uniform(-1.6, 1.6, gz_.shape)).ravel()
pi_, pj_ = pix(gx_, gz_); kk = kat[pi_, pj_]; art_t = tk[kk]
hh_ = nd.maximum_filter(chm0, size=3)[pi_, pj_]
sel = (art_t != '') & gemessen[pi_, pj_] & (hh_ >= .6) & (hh_ <= 3.5) & ~sperr[pi_, pj_]
sel &= cKDTree(np.c_[BAUM['x'], BAUM['z']]).query(np.c_[gx_, gz_], distance_upper_bound=2.5)[0] > 2.5   # nicht unter einem Baum
TEPPICH = dict(x=gx_[sel], z=gz_[sel], h=hh_[sel] * rg.uniform(.9, 1.1, sel.sum()), art=art_t[sel], kat=kk[sel])
TEPPICH['d'] = TEPPICH['h'] * rg.uniform(1.8, 2.6, sel.sum()) + .9
print('Teppich', collections.Counter(TEPPICH['art'].tolist()), flush=True)

# ---------------------------------------------------------------- Flaechen ohne Messung: Dichte und Groessen aus dem gemessenen Teil
gm = gemessen[:5120, :5120].reshape(N10, 10, N10, 10).mean((1, 3))            # Anteil gemessen je 10-m-Zelle
kz = nd.median_filter(kat[:5120, :5120][5::10, 5::10], 3)                       # Kategorie in der Zellmitte
hz = dgm[:2560, :2560].reshape(N10, 5, N10, 5).mean((1, 3)); stufe = np.floor(hz / 100).astype(int)
schicht = lambda a, b: (int(wc[a, b]), int(kz[a, b]), int(stufe[a, b]))
za = np.clip(np.floor((BAUM['z'] - X0) / 10).astype(int), 0, N10 - 1); zb = np.clip(np.floor((BAUM['x'] - X0) / 10).astype(int), 0, N10 - 1)
voll = gm > .9; ST = [lambda s: s, lambda s: s[:2], lambda s: (s[0], s[2]), lambda s: s[:1]]   # Schicht, ohne Hoehe, ohne Kategorie, nur WorldCover
zellen = [collections.Counter() for _ in ST]; je = [collections.defaultdict(list) for _ in ST]
for a, b in zip(*np.nonzero(voll)):
    s = schicht(a, b)
    for k_, f in enumerate(ST): zellen[k_][f(s)] += 1
for t in np.nonzero(voll[za, zb])[0]:
    s = schicht(za[t], zb[t])
    for k_, f in enumerate(ST): je[k_][f(s)].append(t)
leer = (gm < .1) & (wc > 0)
NX, NZ, NH, ND, NK = [], [], [], [], []; quellen = collections.Counter()
for a, b in zip(*np.nonzero(leer)):
    s = schicht(a, b); lam = None
    for k_, f in enumerate(ST):
        if zellen[k_][f(s)] >= 25: lam = len(je[k_][f(s)]) / zellen[k_][f(s)]; liste = je[k_][f(s)]; quellen[('schicht', 'ohne_hoehe', 'ohne_kategorie', 'nur_worldcover')[k_]] += 1; break
    if lam is None: quellen['keine'] += 1; continue
    k_ = rg.poisson(lam)
    if k_ == 0 or not liste: continue
    t = rg.choice(liste, k_); NX += list(X0 + 10 * b + rg.uniform(0, 10, k_)); NZ += list(X0 + 10 * a + rg.uniform(0, 10, k_))
    NH += list(BAUM['h'][t] * rg.uniform(.92, 1.08, k_)); ND += list(BAUM['d'][t]); NK += list([int(kz[a, b])] * k_)
NX, NZ, NH, ND, NK = map(np.array, (NX, NZ, NH, ND, NK))
# Abstand: kein Stamm naeher als 0,35 x Summe der Kronendurchmesser an einem anderen (gross zuerst)
if len(NX):
    o = np.argsort(-NH); NX, NZ, NH, ND, NK = NX[o], NZ[o], NH[o], ND[o], NK[o]; tr = cKDTree(np.c_[NX, NZ]); gut = np.ones(len(NX), bool)
    for i, nb in enumerate(tr.query_ball_point(np.c_[NX, NZ], r=.35 * 2 * ND)):
        if not gut[i]: continue
        for j in nb:
            if j > i and gut[j] and np.hypot(NX[i] - NX[j], NZ[i] - NZ[j]) < .35 * (ND[i] + ND[j]): gut[j] = False
    pi_, pj_ = pix(NX, NZ); gut &= ~sperr[pi_, pj_] & (ndvi_bei(NX, NZ) > .20) & (hang_g(NX, NZ) < 58)
    NX, NZ, NH, ND, NK = NX[gut], NZ[gut], NH[gut], ND[gut], NK[gut]
print('ohne Messung: Zellen', int(leer.sum()), dict(quellen), 'Baeume nachempfunden', len(NX), round(time.time() - t0), 's', flush=True)

# ---------------------------------------------------------------- Arten
xs = np.r_[BAUM['x'], NX]; zs = np.r_[BAUM['z'], NZ]; hs_ = np.r_[BAUM['h'], NH]; ds_ = np.r_[BAUM['d'], ND]; ks = np.r_[BAUM['kat'], NK].astype(int)
qs = np.r_[BAUM['q'], np.full(len(NX), 3)]
Hm = hoehe_m(xs, zs)
TYP = {   # Anteile laerche, zirbe, fichte nach Kategorie/Typ der Waldkarte (Beschreibungen der Carta forestale, gerundet)
    'Lariceto tipico': (.86, .04, .10), 'Lariceto primitivo': (.90, .08, .02), 'Lariceto in successione': (.80, .05, .15),
    'Larici-cembreto tipico': (.55, .40, .05), 'Larici-cembreto con abete rosso': (.45, .22, .33), 'Larici-cembreto con ontano verde': (.62, .33, .05),
    'Lariceti': (.82, .08, .10), 'Peccete': (.22, .04, .74), 'Mughete': (.60, .38, .02), 'Alnete': (.70, .15, .15)}
def anteile(i, h_m):
    if i >= 0:
        t = typname(i)
        for k_, v in TYP.items():
            if k_.lower() in t.lower(): return np.array(v)
        c = katname(i)
        for k_, v in TYP.items():
            if k_.lower()[:6] in c.lower(): return np.array(v)
    if h_m > 2080: return np.array([.62, .33, .05])
    if h_m > 1880: return np.array([.58, .12, .30])
    return np.array([.36, .02, .62])
TYPH = {'laerche': 17., 'zirbe': 11., 'fichte': 21.}                            # typische Hoehe je Art (Lichtes Gebirge, 1800-2300 m)
feld = {}
for a in ('laerche', 'zirbe', 'fichte'):
    f = nd.gaussian_filter(rg.normal(0, 1, (N // 8 + 1, N // 8 + 1)), 3.0); f /= f.std() + 1e-9; feld[a] = np.exp(.8 * nd.zoom(f, 8, order=1)[:N, :N])
pi_, pj_ = pix(xs, zs); art = np.zeros(len(xs), int)
for t in range(len(xs)):
    p = anteile(ks[t], Hm[t]) * np.array([np.exp(-.5 * (np.log(max(hs_[t], 1) / TYPH[a]) / .55) ** 2) + .05 for a in ('laerche', 'zirbe', 'fichte')])
    p *= np.array([feld[a][pi_[t], pj_[t]] for a in ('laerche', 'zirbe', 'fichte')])
    if Hm[t] > 2250: p *= np.array([1., 1.3, .35])                               # an der Waldgrenze kaum Fichten
    art[t] = rg.choice(3, p=p / p.sum())
# kleine Baeume in Mughete/Alnete sind Latsche bzw. Gruenerle
kl = np.array([TEP.get(katname(k_), '') for k_ in ks]); klein = (hs_ < 3.6) & (kl != '')
art[klein & (kl == 'latsche')] = 3; art[klein & (kl == 'strauch')] = 4
hs_ = np.where(art == 1, np.minimum(hs_, 24), hs_)                              # Zirben werden hier selten hoeher

# ---------------------------------------------------------------- Ausgabe
I = []
for t in range(len(xs)):
    a = ARTEN[art[t]]; h = float(hs_[t]); d = float(ds_[t])
    if not (abs(xs[t]) < 2559 and abs(zs[t]) < 2559): continue
    I.append([round(float(xs[t]), 1), round(float(zs[t]), 1), round(h, 1), round(d, 1), int(art[t]), round(KB[a] * h, 1)])
for t in range(len(TEPPICH['x'])):
    a = TEPPICH['art'][t]; h = float(TEPPICH['h'][t])
    I.append([round(float(TEPPICH['x'][t]), 1), round(float(TEPPICH['z'][t]), 1), round(h, 1), round(float(TEPPICH['d'][t]), 1), ARTEN.index(a), round(KB[a] * h, 1)])
from shapely import contains_xy
innen = contains_xy(unary_union(haeuser_richtig).buffer(1.), np.array([v[0] for v in I]), np.array([v[1] for v in I])); vorher = len(I)
I = [v for v, w in zip(I, innen) if not w]; print('in Gebaeuden (richtige Lage + 1 m) entfallen', vorher - len(I), flush=True)
I.sort(key=lambda v: (int((v[1] + 2560) // 256), int((v[0] + 2560) // 256), v[1], v[0]))
plan = {"arten": ARTEN, "instanzen": I,
        "hinweis": "x, z Spielkoordinaten (Stammfuss unter der Kronenspitze), hoehe = Spitze ueber Gelaende, kronendurchmesser aus der Kronenflaeche (Wasserscheide), "
                   "kronenansatz in m ueber Grund = Kronenansatz des Modells der Art x Hoehe. Fusshoehe aus dem Gelaende (hoehe.bin), wie Teufelsberg. "
                   "Arten aus assets/wald/wald.glb (laerche, zirbe, fichte, latsche neu am 24.12.; strauch = Gruenerle). SW-Haelfte ohne Laserdaten: nachempfunden (siehe docs/QUELLEN-cinque.md).",
        "quellen": ["Regione del Veneto, Direzione Foreste: CHM 2021 Cortina d'Ampezzo (IODL 2.0)", "MASE / Piano Straordinario di Telerilevamento: LiDAR DSM First, DTM 2009/2010 (CC BY 4.0)",
                    "Regione del Veneto: Carta delle categorie forestali (WFS c0605011, IODL 2.0), Edifici del Veneto 2022 (IODL 2.0)",
                    "Copernicus Sentinel-2 L2A 11.08.2023, ESA WorldCover 2021 (CC BY 4.0), TINITALY/INGV (CC BY 4.0)", "OpenStreetMap-Mitwirkende (ODbL): Wege, Wasser, Lifte, Gebaeude"]}
json.dump(plan, open(OUT + '/baeume.json', 'w'), separators=(',', ':'))
A = np.array(I); qa = np.r_[qs, np.zeros(len(TEPPICH['x']), int)]
stt = {"anzahl": len(I), "spitzen_roh": int(n), "gemessen_baeume": int(len(BAUM['x'])), "nachempfunden": int(len(NX)), "teppich": int(len(TEPPICH['x'])),
       "ohne_gruen": int((~gruen).sum()), "ueber_42m": int((~nicht_hoch).sum()), "steilwand": int((~nicht_wand).sum()), "geschoben": int(schieb.sum()),
       "anteil": {a: round(float((A[:, 4] == k_).mean() * 100), 1) for k_, a in enumerate(ARTEN)},
       "hoehe": {a: [round(float(v), 1) for v in np.percentile(A[A[:, 4] == k_, 2], [5, 25, 50, 75, 95])] for k_, a in enumerate(ARTEN) if (A[:, 4] == k_).any()},
       "krone": {a: [round(float(v), 1) for v in np.percentile(A[A[:, 4] == k_, 3], [5, 50, 95])] for k_, a in enumerate(ARTEN) if (A[:, 4] == k_).any()},
       "im_fliegbaren_rechteck": int(((A[:, 0] > KARTE['x0']) & (A[:, 0] < KARTE['x1']) & (A[:, 1] > KARTE['z0']) & (A[:, 1] < KARTE['z1'])).sum()),
       "kronenansatz_modell": KB}
json.dump(stt, open(OUT + '/statistik_baeume.json', 'w'), indent=1, ensure_ascii=False)
np.savez_compressed(W + '/standorte.npz', x=A[:, 0], z=A[:, 1], h=A[:, 2], d=A[:, 3], art=A[:, 4].astype(int))
print(json.dumps(stt, ensure_ascii=False), 'JSON MB', round(os.path.getsize(OUT + '/baeume.json') / 1e6, 2), 'Zeit', round(time.time() - t0), 's', flush=True)
