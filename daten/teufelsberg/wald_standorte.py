# Baumstandorte Karte 2 "Teufelsberg" aus Laser-DOM1 - DGM1 (Geoportal Berlin, dl-de/zero-2-0)
# -> assets/teufelsberg/baeume.json laut docs/VERTRAG-teufelsberg.md (Abschnitt Baeume)
#
# 1. Kronenhoehenmodell DOM1 - DGM1 (1 m), Gauss sigma 1 m, Spitzen = lokale Maxima mit Fenster je Hoehenklasse (3/5/7/9 m), ab 4 m.
# 2. Krone je Spitze per Wasserscheide auf dem geglaetteten Modell, nur Teile ueber halber Baumhoehe und hoechstens 0,5 h von der Spitze.
# 3. Raus: keine Vegetation im Luftbild (NDVI TrueDOP Sommer 2025), LoD2-Grundrisse + 2 m, Wasser (Teufelssee), Wege aus OSM
#    (Spitze auf dem Weg -> bis 3 m neben den Weg geschoben, sonst entfaellt der Baum).
# 4. Art: Bestand der Forstbetriebskarte 2014 (Schichten Hauptbestand, Unterstand, Ueberhaelter mit Mischanteil und Hoehe) ->
#    Vorwahl je Baum aus Mischanteil x Hoehe passt zur Schicht x Nadel/Laub aus dem Maerz-Bild (bDOM 2026 erfasst nur Nadelkronen)
#    x weiches Zufallsfeld (Arten stehen in Gruppen). Ausserhalb der Bestaende: naechster Bestand bis 60 m, sonst Siedlungsmischung.
# 5. Kronenansatz = Kronenansatz des Modells der Art x Hoehe (Bild und Aufprall passen zusammen).
#
# Aufruf auf dem Mac mini: ~/drift/venv/bin/python wald_standorte.py   (liest ~/drift/teufelsberg/{zwischen,roh,wald/roh,boden})
import os, sys, json, glob, zipfile, collections
import numpy as np
from scipy import ndimage as nd
from skimage.segmentation import watershed
from skimage.morphology import disk
from lxml import etree
from shapely.geometry import shape, Polygon, LineString, MultiPolygon
from shapely.ops import unary_union, transform as sh_tr
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.enums import Resampling
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W = os.path.expanduser('~/drift/teufelsberg'); A = W + '/wald'; ROH = W + '/roh'
OUT = sys.argv[1] if len(sys.argv) > 1 else A + '/out'
os.makedirs(OUT, exist_ok=True)
ARTEN = ["kiefer", "eiche", "birke", "robinie", "pappel", "ahorn", "linde"]
# Kronenansatz der Modelle (Anteil der Hoehe): die fuenf Waldarten aus tools/baeume/wald_arten.py, ahorn/linde aus assets/baeume (Berlin)
KB = {"kiefer": .60, "eiche": .42, "birke": .40, "robinie": .38, "pappel": .42, "ahorn": .18, "linde": .17}
try:
    KB.update({k: v['kronenansatz'] for k, v in json.load(open(A + '/modell/info.json')).items()})
except Exception:
    pass
rg = np.random.default_rng(22122026)

# ---------------------------------------------------------------- Raster (Spiel: x = E - 380600, z = 5817750 - N)
M = np.load(W + '/zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN'])   # Punkt (r, c) liegt bei E = EW + c + .5, N = NN - r - .5
RAND = 24; X0 = Z0 = -1024 - RAND; GR = 2048 + 2 * RAND                         # Pixel (i, j): x = X0 + j + .5, z = Z0 + i + .5
c0 = int(X0 - (EW - E0)); r0 = int(Z0 - (N0 - NN)); sl = (slice(r0, r0 + GR), slice(c0, c0 + GR))
dom, dgm, bdom = (M[k][sl].astype(np.float32) for k in ('dom', 'dgm', 'bdom'))
dgm = np.where(np.isfinite(dgm), dgm, np.nanmedian(dgm))
chm = np.clip(np.nan_to_num(dom - dgm, nan=0.), 0, 60); bch = np.clip(np.nan_to_num(bdom - dgm, nan=0.), 0, 60)
del M
T = Affine(1, 0, X0, 0, 1, Z0)   # rasterize: Spalte = x - X0, Zeile = z - Z0
def px(x, z): return np.floor(np.asarray(z) - Z0).astype(int), np.floor(np.asarray(x) - X0).astype(int)

# ---------------------------------------------------------------- Spitzen und Kronen
gl = nd.gaussian_filter(chm, 1.0)
tip = np.zeros(gl.shape, bool)
for h0, h1, fen in ((4, 10, 3), (10, 18, 5), (18, 26, 7), (26, 61, 9)):
    mx = nd.maximum_filter(gl, footprint=disk(fen // 2))
    tip |= (gl >= mx) & (gl >= h0) & (gl < h1)
lab, n = nd.label(tip, structure=np.ones((3, 3)))   # gleich hohe Nachbarn nur einmal
ii, jj = (np.array(v).round().astype(int) for v in zip(*nd.center_of_mass(tip, lab, range(1, n + 1))))
print('Spitzen roh', n, flush=True)
mk = np.zeros(gl.shape, np.int32); mk[ii, jj] = np.arange(1, n + 1)
seg = watershed(-gl, mk, mask=gl > 2.0)
hs = gl[ii, jj]; hraw = nd.maximum_filter(chm, size=3)[ii, jj]; H = np.minimum(hraw, hs + 3.0)
yy, xx = np.nonzero(seg); k = seg[yy, xx] - 1
ok = (gl[yy, xx] >= .5 * hs[k]) & ((yy - ii[k]) ** 2 + (xx - jj[k]) ** 2 <= (.5 * H[k]) ** 2)
flaeche = np.bincount(k[ok], minlength=n).astype(float)
D = 2 * np.sqrt(np.maximum(flaeche, 1) / np.pi)
D = np.clip(D, np.maximum(1.5, .18 * H), np.minimum(.85 * H + 2, 24))
del yy, xx, k, ok

# ---------------------------------------------------------------- Luftbild Sommer 2025 (NDVI und RGB, 1 m)
rgbi = np.zeros((4, GR, GR), np.float32)
for f in sorted(glob.glob(ROH + '/dop20rgbi_33_*_2_be_2025.jp2')):
    with rasterio.open(f) as d:
        b = d.bounds; w = int(round(b.right - b.left)); h = int(round(b.top - b.bottom))
        a = d.read(out_shape=(4, h, w), resampling=Resampling.average).astype(np.float32)
    j0 = int(round(b.left - E0 - X0)); i0 = int(round(N0 - b.top - Z0))   # Kachel-Ecke im Ausschnitt
    ys, xs = slice(max(i0, 0), min(i0 + h, GR)), slice(max(j0, 0), min(j0 + w, GR))
    if ys.start < ys.stop and xs.start < xs.stop:
        rgbi[:, ys, xs] = a[:, ys.start - i0:ys.stop - i0, xs.start - j0:xs.stop - j0]
ndvi = (rgbi[3] - rgbi[0]) / (rgbi[3] + rgbi[0] + 1)
ndvi3 = nd.uniform_filter(ndvi, 3)
np.save(A + '/rgb_1m.npy', np.clip(rgbi[:3], 0, 255).astype(np.uint8)); del rgbi

# ---------------------------------------------------------------- Gebaeude (LoD2 2026), Wasser, Wege (OSM)
CG = '{http://www.opengis.net/gml}'; CB = '{http://www.opengis.net/citygml/building/1.0}'
haeuser = []
for z in sorted(glob.glob(ROH + '/LoD2_*.zip')):
    with zipfile.ZipFile(z) as zf:
        for nm in zf.namelist():
            if not nm.lower().endswith(('.xml', '.gml')): continue
            root = etree.parse(zf.open(nm)).getroot()
            for teil in list(root.iter(CB + 'Building')) + list(root.iter(CB + 'BuildingPart')):
                boden = []
                for gs in teil.iter(CB + 'GroundSurface'):
                    for pl in gs.iter(CG + 'posList'):
                        a = np.array(pl.text.split(), float).reshape(-1, 3)
                        p = Polygon(np.c_[a[:, 0] - E0, N0 - a[:, 1]]).buffer(0)
                        if p.area > .5: boden.append(p)
                if not boden:   # Teil ohne Grundflaeche (auf dem Dach): Huelle aller Wandpunkte
                    pts = [np.array(pl.text.split(), float).reshape(-1, 3) for pl in teil.iter(CG + 'posList')]
                    if pts:
                        a = np.vstack(pts); hull = MultiPolygon([]).union(Polygon(np.c_[a[:, 0] - E0, N0 - a[:, 1]]).convex_hull)
                        if hull.area > .5: boden.append(hull)
                haeuser += boden
haus = unary_union(haeuser)
print('LoD2-Grundflaechen', len(haeuser), 'Flaeche', round(haus.area), flush=True)
m_haus = rasterize([(haus.buffer(2.0), 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool)

tr = Transformer.from_crs(4326, 25833, always_xy=True)
knoten = {}; wege = []
for f in sorted(glob.glob(A + '/roh/osm_*.xml')):
    root = etree.parse(f).getroot()
    for nd_ in root.iter('node'): knoten[nd_.get('id')] = (float(nd_.get('lon')), float(nd_.get('lat')))
    for w in root.iter('way'):
        t = {x.get('k'): x.get('v') for x in w.iter('tag')}; r = [x.get('ref') for x in w.iter('nd')]
        wege.append((w.get('id'), t, r))
gesehen = set(); breite = {'motorway': 16, 'trunk': 14, 'primary': 14, 'secondary': 11, 'tertiary': 9, 'unclassified': 7, 'residential': 7, 'living_street': 6,
                          'service': 4.5, 'track': 3.5, 'cycleway': 2.5, 'bridleway': 3, 'footway': 2, 'path': 2, 'pedestrian': 4, 'steps': 2.5}
linien, wasser = [], []
for wid, t, r in wege:
    if wid in gesehen or not all(q in knoten for q in r) or len(r) < 2: continue
    gesehen.add(wid)
    lo, la = np.array([knoten[q] for q in r]).T; e, nn = tr.transform(lo, la); xy = np.c_[e - E0, N0 - nn]
    hw = t.get('highway')
    if hw in breite and t.get('tunnel') not in ('yes',) and t.get('area') != 'yes':
        linien.append(LineString(xy).buffer(breite[hw] / 2 + .4, cap_style=2))
    elif (t.get('natural') == 'water' or t.get('landuse') in ('reservoir', 'basin') or t.get('water')) and r[0] == r[-1] and len(r) > 3:
        wasser.append(Polygon(xy).buffer(0))
try:
    for w in json.load(open(W + '/boden/gelaende.json'))['wasser']: wasser.append(Polygon(w['umriss']).buffer(0))
except Exception as x:
    print('gelaende.json fehlt', x)
weg = unary_union(linien); see = unary_union(wasser)
print('OSM-Wege', len(linien), 'Wasserflaechen', len(wasser), 'Seeflaeche', round(see.area), flush=True)
m_weg = rasterize([(weg, 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool) if not weg.is_empty else np.zeros((GR, GR), bool)
m_see = rasterize([(see, 1)], out_shape=(GR, GR), transform=T, dtype='uint8').astype(bool) if not see.is_empty else np.zeros((GR, GR), bool)

# ---------------------------------------------------------------- Auswahl
x = X0 + jj + .5; z = Z0 + ii + .5
drin = (np.abs(x) <= 1024) & (np.abs(z) <= 1024)
veg = ndvi3[ii, jj] > .10
frei_haus = ~m_haus[ii, jj]
print('im Raster', drin.sum(), 'ohne Vegetation', (drin & ~veg).sum(), 'an Gebaeuden', (drin & veg & ~frei_haus).sum(), flush=True)
keep = drin & veg & frei_haus
# Spitze auf Weg oder Wasser: bis 3 m neben den Weg schieben (Krone ragt ueber den Weg, Stamm steht daneben)
sperr = m_weg | m_see | m_haus
dist, (ni, nj) = nd.distance_transform_edt(sperr, return_indices=True)
auf = keep & sperr[ii, jj]; geschoben = auf & (dist[ii, jj] <= 3.0) & ~m_see[ii, jj]
weg_raus = auf & ~geschoben
ii2, jj2 = ii.copy(), jj.copy(); ii2[geschoben] = ni[ii[geschoben], jj[geschoben]]; jj2[geschoben] = nj[ii[geschoben], jj[geschoben]]
x = np.where(geschoben, X0 + jj2 + .5 + rg.uniform(-.3, .3, n), x + rg.uniform(-.4, .4, n)); z = np.where(geschoben, Z0 + ii2 + .5 + rg.uniform(-.3, .3, n), z + rg.uniform(-.4, .4, n))
keep &= ~weg_raus
print('auf Weg/Wasser', auf.sum(), 'davon geschoben', geschoben.sum(), 'entfallen', weg_raus.sum(), flush=True)
# Gegenprobe am Stammfuss nach dem Verwackeln: nicht im See (Umriss + 0,5 m Stamm), nicht auf befestigter Flaeche der Belagskarte
# des Bausteins Boden (maske R > 0,5, 1 m, Zeile 0 = z -1024), wie docs/VERTRAG-teufelsberg.md verlangt
import shapely
from PIL import Image
im_see = shapely.contains_xy(see.buffer(.5), x, z) if not see.is_empty else np.zeros(n, bool)
MASKE = W + '/boden/out/maske.png'
if os.path.exists(MASKE):
    Rm = np.asarray(Image.open(MASKE).convert('RGB'))[..., 0]
    befestigt = Rm[np.clip(np.floor(z + 1024).astype(int), 0, 2047), np.clip(np.floor(x + 1024).astype(int), 0, 2047)] > 127
else:
    befestigt = np.zeros(n, bool); print('Belagskarte fehlt:', MASKE, flush=True)
see_raus = keep & im_see; belag_raus = keep & befestigt & ~im_see
print('Gegenprobe Stammfuss: im See', see_raus.sum(), 'auf befestigter Flaeche', belag_raus.sum(), flush=True)
keep &= ~im_see & ~befestigt

# ---------------------------------------------------------------- Arten aus der Forstbetriebskarte 2014
CODE = {}
for c in ('GKI', 'KI', 'SKI', 'WKI', 'WEY', 'BKI', 'FI', 'GFI', 'SFI', 'OFI', 'DGL', 'LA', 'ELA', 'JLA', 'TA', 'KTA', 'EIB', 'SNB', 'SNH', 'SNA', 'NDH', 'SN'): CODE[c] = 'kiefer'
for c in ('EI', 'Ei', 'SEI', 'TEI', 'REI', 'ZEI', 'EKA', 'SEK'): CODE[c] = 'eiche'
for c in ('BI', 'GBI', 'MBI', 'SBI', 'EBE', 'ALN', 'SWL'): CODE[c] = 'birke'
for c in ('ROB', 'RO', 'RB'): CODE[c] = 'robinie'
for c in ('PAP', 'PA', 'BPA', 'GPA', 'SPA', 'HPA', 'ASP', 'AS', 'ZPA', 'WEI', 'WE', 'SWE', 'BWE', 'KPA', 'PAS'): CODE[c] = 'pappel'
for c in ('AH', 'SAH', 'BAH', 'FAH', 'EAH', 'ES', 'GES', 'RKA', 'RKS', 'ALH', 'SLB', 'SLH', 'LBH', 'NUS', 'WNU'): CODE[c] = 'ahorn'
for c in ('LI', 'WLI', 'SLI', 'HLI', 'BU', 'RBU', 'HBU', 'UL', 'FUL', 'BUL', 'ER', 'RER', 'SER', 'GER', 'VKB', 'KB', 'VKI', 'TKB', 'STK', 'SPK', 'TK', 'EL', 'ELS', 'MEB', 'ESK'): CODE[c] = 'linde'
def art_von(code, name):
    if code in CODE: return CODE[code]
    s = (name or '').lower()
    for k, a in (('kiefer', 'kiefer'), ('fichte', 'kiefer'), ('lärche', 'kiefer'), ('douglas', 'kiefer'), ('tanne', 'kiefer'), ('eibe', 'kiefer'), ('nadel', 'kiefer'),
                 ('eiche', 'eiche'), ('kastanie', 'eiche'), ('birke', 'birke'), ('eberesche', 'birke'), ('robinie', 'robinie'), ('pappel', 'pappel'), ('aspe', 'pappel'),
                 ('weide', 'pappel'), ('ahorn', 'ahorn'), ('esche', 'ahorn'), ('linde', 'linde'), ('buche', 'linde'), ('ulme', 'linde'), ('erle', 'linde'), ('kirsch', 'linde')):
        if k in s: return a
    return 'ahorn'
SCHICHT = {'s1': (1.0, None), 'ue': (.12, 25.), 's2': (.30, 8.), 's3': (.12, 4.)}
bestaende = []; unbekannt = collections.Counter()
for f in json.load(open(A + '/roh/c_hauptbaumarten.json'))['features']:
    p = f['properties']; g = shape(f['geometry'])
    if g.is_empty: continue
    g = sh_tr(lambda e, nn, *_: (np.asarray(e) - E0, N0 - np.asarray(nn)), g).buffer(0)
    eintr = []; h1 = [p.get(f's1_{q}_hoehe') for q in range(1, 6) if p.get(f's1_{q}_hoehe')]
    for s, (gew, hdef) in SCHICHT.items():
        for q in range(1, 6):
            c = p.get(f'{s}_{q}_ba')
            if not c: continue
            a = art_von(c, p.get(f'{s}_{q}_deuts'))
            if c not in CODE: unbekannt[(c, p.get(f'{s}_{q}_deuts'), a)] += 1
            hh = p.get(f'{s}_{q}_hoehe') or hdef or (np.mean(h1) if h1 else 20.)
            eintr.append((a, gew * (p.get(f'{s}_{q}_misch') or 0) / 100, float(hh), s, c))
    if eintr: bestaende.append(dict(id=p.get('best_dist'), geom=g, e=eintr, art=p.get('art'), flaeche=g.area))
print('Bestaende', len(bestaende), 'Codes ohne feste Zuordnung', dict(unbekannt), flush=True)
m_best = rasterize([(b['geom'], i + 1) for i, b in enumerate(bestaende)], out_shape=(GR, GR), transform=T, dtype='int32')
bd, (bi, bj) = nd.distance_transform_edt(m_best == 0, return_indices=True)
ip, jp = px(x, z); ip = np.clip(ip, 0, GR - 1); jp = np.clip(jp, 0, GR - 1)
bid = np.where(bd[ip, jp] <= 60, m_best[bi[ip, jp], bj[ip, jp]], 0) - 1   # -1 = kein Bestand in der Naehe
SIEDLUNG = [('ahorn', .30, 14.), ('linde', .25, 14.), ('birke', .13, 14.), ('robinie', .14, 13.), ('eiche', .10, 16.), ('kiefer', .05, 16.), ('pappel', .03, 20.)]

# Nadel/Laub: Maerz-2026-Bildflug (bDOM) erfasst unbelaubte Laubkronen kaum, Kiefernkronen schon -> Verhaeltnis an der Spitze
rb = np.clip(nd.maximum_filter(bch, size=3)[ii, jj] / np.maximum(H, 1), 0, 1.3)
# Eichung an reinen Bestaenden (Hauptbestand >= 85 % Kiefer bzw. ohne Nadelholz), nur Baeume nahe der Bestandshoehe
nadel_anteil = np.array([sum(w for a, w, hh, s, c in b['e'] if a == 'kiefer' and s == 's1') / max(sum(w for a, w, hh, s, c in b['e'] if s == 's1'), 1e-6) for b in bestaende])
hb = np.array([np.average([hh for a, w, hh, s, c in b['e'] if s == 's1'] or [20], weights=[w + 1e-6 for a, w, hh, s, c in b['e'] if s == 's1'] or [1]) for b in bestaende])
gut = keep & (bid >= 0)
na = gut & (nadel_anteil[np.maximum(bid, 0)] >= .85) & (H > .75 * hb[np.maximum(bid, 0)])
la = gut & (nadel_anteil[np.maximum(bid, 0)] <= .0) & (H > .6 * hb[np.maximum(bid, 0)])
kan = np.linspace(0, 1.3, 27)
hn = np.histogram(rb[na], kan)[0] + 1.; hl = np.histogram(rb[la], kan)[0] + 1.; hn /= hn.sum(); hl /= hl.sum()
hn = nd.gaussian_filter1d(hn, 1); hl = nd.gaussian_filter1d(hl, 1)
print('Eichung bDOM-Verhaeltnis: reine Kiefer', na.sum(), 'Median', np.round(np.median(rb[na]), 2) if na.any() else '-', ' Laub', la.sum(), 'Median', np.round(np.median(rb[la]), 2) if la.any() else '-', flush=True)
kl = np.clip(np.digitize(rb, kan) - 1, 0, len(kan) - 2)
L_nadel = hn[kl]; L_laub = hl[kl]

# weiche Zufallsfelder: Arten stehen in Gruppen (Korrelationslaenge rund 15 m)
feld = {}
for a in ARTEN:
    f = nd.gaussian_filter(rg.normal(0, 1, (GR // 4, GR // 4)), 3.5); f /= f.std() + 1e-9
    feld[a] = np.exp(.75 * nd.zoom(f, 4, order=1)[:GR, :GR])
art = np.full(n, -1)
for t in np.nonzero(keep)[0]:
    eintr = bestaende[bid[t]]['e'] if bid[t] >= 0 else SIEDLUNG
    w = collections.defaultdict(float)
    for e in eintr:
        a, gew, hh = e[0], e[1], e[2]
        lh = np.exp(-.5 * (np.log(H[t] / hh) / .30) ** 2) + .03
        w[a] += gew * lh
    if not w: continue
    namen = list(w); p = np.array([w[a] for a in namen]) * np.array([feld[a][ip[t], jp[t]] for a in namen])
    p *= np.array([L_nadel[t] if a == 'kiefer' else L_laub[t] for a in namen])
    p = p / p.sum() if p.sum() > 0 else np.ones(len(namen)) / len(namen)
    art[t] = ARTEN.index(namen[rg.choice(len(namen), p=p)])
keep &= art >= 0

# ---------------------------------------------------------------- Ausgabe
I = []
for t in np.nonzero(keep)[0]:
    a = ARTEN[art[t]]; h = float(H[t]); d = float(D[t])
    I.append([round(float(x[t]), 1), round(float(z[t]), 1), round(h, 1), round(d, 1), int(art[t]), round(KB[a] * h, 1)])
I.sort(key=lambda v: (int((v[1] + 1024) // 256), int((v[0] + 1024) // 256), v[1], v[0]))
plan = {"arten": ARTEN, "instanzen": I,
        "hinweis": "x, z Spielkoordinaten (Stammfuss unter der Kronenspitze), hoehe = Spitze ueber DGM1 aus Laser-DOM1 (Nov/Dez 2025), kronendurchmesser aus der Kronenflaeche (Wasserscheide), "
                   "kronenansatz in m ueber Grund = Kronenansatz des Modells der Art x Hoehe. Arten 0-4 aus assets/wald/wald.glb, 5-6 (ahorn, linde) aus assets/baeume/baeume.glb.",
        "quellen": ["Geoportal Berlin: DOM1, DGM1 (Laser 11/12 2025), bDOM (Bildflug 03/2026), TrueDOP 2025 Sommer, LoD2 (dl-de/zero-2-0)",
                    "Umweltatlas Berlin: Forstbetriebskarte 2014 (WFS ua_forstbetriebskarte_2014, dl-de/zero-2-0)",
                    "OpenStreetMap-Mitwirkende (ODbL): Wege und Wasserflaechen"]}
json.dump(plan, open(OUT + '/baeume.json', 'w'), separators=(',', ':'))
# Kenndaten
Iarr = np.array(I); st = {"anzahl": len(I), "spitzen_roh": int(n), "ohne_vegetation": int((drin & ~veg).sum()), "an_gebaeuden": int((drin & veg & ~frei_haus).sum()),
                         "geschoben": int(geschoben.sum()), "auf_weg_entfallen": int(weg_raus.sum()), "stammfuss_im_see_entfallen": int(see_raus.sum()),
                         "stammfuss_auf_belag_entfallen": int(belag_raus.sum())}
wald_ha = float((gl[RAND:-RAND, RAND:-RAND] > 4).mean() * 2048 * 2048 / 1e4)
st["je_ha_wald"] = round(len(I) / wald_ha, 1); st["wald_ha"] = round(wald_ha, 1)
st["hoehe"] = {a: [round(float(v), 1) for v in np.percentile(Iarr[Iarr[:, 4] == k, 2], [5, 25, 50, 75, 95])] for k, a in enumerate(ARTEN) if (Iarr[:, 4] == k).any()}
st["krone"] = {a: [round(float(v), 1) for v in np.percentile(Iarr[Iarr[:, 4] == k, 3], [5, 50, 95])] for k, a in enumerate(ARTEN) if (Iarr[:, 4] == k).any()}
st["anteil"] = {a: round(float((Iarr[:, 4] == k).mean() * 100), 1) for k, a in enumerate(ARTEN)}
berg = np.hypot(Iarr[:, 0] + 40, Iarr[:, 1] + 120) < 300   # Gipfel/Station
st["anteil_berg_300m"] = {a: round(float((Iarr[berg, 4] == k).mean() * 100), 1) for k, a in enumerate(ARTEN)}
st["anzahl_berg_300m"] = int(berg.sum())
# Vergleich mit der Karte: Anteile je Art in den Bestaenden (Hauptbestand, flaechengewichtet) gegen gezaehlte Baeume
soll = collections.Counter(); ist = collections.Counter()
for k_, b in enumerate(bestaende):
    for a, w, hh, s, c in b['e']:
        if s == 's1': soll[a] += w * b['flaeche']
tb = bid[keep]; ta = art[keep]
for a_ in ta[tb >= 0]: ist[ARTEN[a_]] += 1
s_ = sum(soll.values()); i_ = sum(ist.values())
st["forstkarte_hauptbestand_prozent"] = {a: round(soll[a] / s_ * 100, 1) for a in ARTEN}
st["baeume_in_bestaenden_prozent"] = {a: round(ist[a] / i_ * 100, 1) for a in ARTEN}
json.dump(st, open(OUT + '/statistik.json', 'w'), indent=1, ensure_ascii=False)
np.savez_compressed(A + '/kontrolle.npz', chm=gl[RAND:-RAND, RAND:-RAND].astype(np.float16), weg=m_weg[RAND:-RAND, RAND:-RAND], see=m_see[RAND:-RAND, RAND:-RAND], haus=m_haus[RAND:-RAND, RAND:-RAND])
print(json.dumps(st, ensure_ascii=False), flush=True)
