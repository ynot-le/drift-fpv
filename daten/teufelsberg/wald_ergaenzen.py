# Wald der Karte 2 "Teufelsberg" ergaenzen (Rolle WALD, 23.12.2026), nach wald_standorte.py und wald_arten.py:
# 1. Baeume im Raster: Kronenansatz aus den neuen Modellen (Birke tiefer), hohe Kiefern als "altkiefer" (Schirmkrone, ab 18-24 m).
# 2. Unterholz (strauch, jungbaum, farn) aus Kronenluecken und Waldraendern des Kronenhoehenmodells DOM1 - DGM1: frei bleiben Wege
#    (OSM + Belagskarte), See, Gebaeude, das offene Plateau um die Station und das Offenland (Wiesen); Abstand zu Staemmen >= 0,8 m.
# 3. Ring ausserhalb des Rasters (max(|x|,|z|) 1024 ... 1400): Baeume aus DOM1 - DGM1 wie im Raster (gleiche Spitzen-, Kronen- und
#    Hoehenregel), ohne LoD2-Gebaeude (+2 m), Art aus bDOM (Nadel/Laub) und Hoehe, Fusshoehe y aus dem DGM1 als 7. Feld (fussY).
# Aufruf (Mac mini): ~/drift/venv/bin/python wald_ergaenzen.py [ziel]   liest wald/out/baeume.json, wald/modell/info.json, wald/kontrolle.npz,
#   boden/out/maske.png, zwischen/hoehen.npz, fern/roh/lod2 (LoD2-Kacheln des Bausteins Fernsicht, nur gelesen) -> <ziel>/baeume.json, ring.json, unterholz.json
import os, sys, json, glob, zipfile
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.segmentation import watershed
from skimage.morphology import disk
from PIL import Image
W = os.path.expanduser('~/drift/teufelsberg'); A = W + '/wald'; OUT = sys.argv[1] if len(sys.argv) > 1 else A + '/out_wf7'; os.makedirs(OUT, exist_ok=True)
E0, N0, BEZUG = 380600, 5817750, 30.6
plan = json.load(open(A + '/out/baeume.json')); info = json.load(open(A + '/modell/info.json'))
ARTEN = plan['arten'] + ['strauch', 'jungbaum', 'farn', 'altkiefer']; IX = {a: i for i, a in enumerate(ARTEN)}
KB = {'ahorn': .18, 'linde': .17}; KB.update({a: v['kronenansatz'] for a, v in info.items()})
rg = np.random.default_rng(23122026); st = {}

# ---------------------------------------------------------------- 1. Baeume im Raster
I = []
for x, z, h, d, a, ans in plan['instanzen']:
    art = ARTEN[a]
    if art == 'kiefer' and h > 18 + 6 * rg.random(): art = 'altkiefer'
    I.append([x, z, h, d, IX[art], round(KB[art] * h, 1)])
st['raster_baeume'] = len(I); st['altkiefer'] = sum(1 for t in I if t[4] == IX['altkiefer']); st['kiefer'] = sum(1 for t in I if t[4] == IX['kiefer'])
print('Raster', len(I), 'davon altkiefer', st['altkiefer'], 'kiefer', st['kiefer'], flush=True)

# ---------------------------------------------------------------- 2. Unterholz im Raster (1 m, Zeile 0 = z -1024, Spalte 0 = x -1024)
K = np.load(A + '/kontrolle.npz'); chm = K['chm'].astype(np.float32); weg = K['weg']; see = K['see']; haus = K['haus']
mk = np.asarray(Image.open(W + '/boden/out/maske.png').convert('RGB')).astype(np.float32) / 255; Rb, Gw = mk[..., 0], mk[..., 1]
GR = chm.shape[0]; ys, xs = np.mgrid[0:GR, 0:GR]; X = xs - 1024 + .5; Z = ys - 1024 + .5
wald = chm > 4; anteil = nd.uniform_filter(wald.astype(np.float32), 31)
offen = (chm < 2) & (anteil < .25); rand_ab = nd.distance_transform_edt(~offen)
luecke = (chm < 3) & (anteil >= .35)
rand = ~offen & (rand_ab <= 10) & (anteil >= .15)
unter = wald & ~rand
# Kiefernanteil im Kronendach (8-m-Zellen, geglaettet)
T = np.array(I); ci = np.clip(((T[:, 1] + 1024) // 8).astype(int), 0, 255); cj = np.clip(((T[:, 0] + 1024) // 8).astype(int), 0, 255)
alle = np.zeros((256, 256)); kie = np.zeros((256, 256)); np.add.at(alle, (ci, cj), 1); np.add.at(kie, (ci, cj), np.isin(T[:, 4], [IX['kiefer'], IX['altkiefer']]).astype(float))
pk = nd.zoom(nd.gaussian_filter(kie, 1.5) / np.maximum(nd.gaussian_filter(alle, 1.5), 1e-3), 8, order=1)[:GR, :GR]; pk = np.clip(pk, 0, 1)
plateau = (np.hypot(X + 40, Z + 120) < 260) & (chm < 4)
gesperrt = nd.binary_dilation(weg, iterations=2) | nd.binary_dilation(Rb > .25, iterations=1) | nd.binary_dilation(see, iterations=2) | haus | plateau | offen
wiese = (Gw > .6) & (chm < 2)
rausch = nd.gaussian_filter(rg.normal(0, 1, (GR, GR)), 5); rausch /= rausch.std() + 1e-9; klumpen = np.exp(.9 * rausch - .4)
# Dichte so, dass der Blick in 1-2 m Hoehe nach 30-50 m zuschliesst (freie Weglaenge 1 / Summe(Anzahl je m^2 x Breite x 0,6 Deckung)):
# Staemme 146/ha x 0,3 m, Jungbaeume ~100/ha x 2,1 m, Straeucher ~170/ha x 1,4 m (nur unter Augenhoehe) -> etwa 30 m in 1 m, 50 m in 2 m Hoehe
DICHTE = {   # je m^2: unter Kronendach (Kiefer hell, Laub dunkel), Luecke, Waldrand
 'strauch': unter * (.0090 + .0080 * pk) + luecke * .030 + rand * .035,
 'jungbaum': unter * (.0080 + .0040 * pk) + luecke * .0140 + rand * .0100,
 'farn': (luecke & ~wiese) * .028 + unter * pk * .0045 + rand * pk * .006}
U = []; zahl = {}
baum_kd = cKDTree(T[:, :2])
for art, dd in DICHTE.items():
    p = np.where(gesperrt, 0, dd * klumpen); w = rg.random(p.shape) < p
    yy, xx = np.nonzero(w); n = len(yy); x = xx - 1024 + rg.uniform(.05, .95, n); z = yy - 1024 + rg.uniform(.05, .95, n)   # .05-.95: bleibt nach Rundung auf 0,1 m in der Zelle
    frei = baum_kd.query(np.c_[x, z])[0] >= .85; x, z = x[frei], z[frei]; ort = (yy[frei], xx[frei]); n = len(x)
    if art == 'strauch': h = np.clip(np.exp(rg.normal(np.log(1.35), .30, n)) * (1 + .2 * (luecke | rand)[ort]), .5, 2.2); d = h * rg.uniform(.9, 1.3, n)
    elif art == 'jungbaum': h = np.clip(np.exp(rg.normal(np.log(3.6), .30, n)) * (1 + .20 * luecke[ort]), 2.0, 6.5); d = h * rg.uniform(.50, .70, n)
    else: h = np.clip(rg.normal(.6, .13, n), .3, .85); d = h * rg.uniform(1.4, 1.9, n)
    for i in range(n): U.append([round(float(x[i]), 1), round(float(z[i]), 1), round(float(h[i]), 2), round(float(d[i]), 2), IX[art], round(float(KB[art] * h[i]), 2)])
    zahl[art] = n
wald_ha = float(wald.sum() / 1e4)
st['unterholz'] = zahl; st['unterholz_je_ha_wald'] = {a: round(v / wald_ha, 1) for a, v in zahl.items()}; st['wald_ha'] = round(wald_ha, 1)
print('Unterholz', zahl, 'je ha Wald', st['unterholz_je_ha_wald'], flush=True)

# ---------------------------------------------------------------- 3. Ring ausserhalb des Rasters
INNEN, AUSSEN, RAND = 1024, 1400, 24
M = np.load(W + '/zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN'])     # Punkt (r, c): E = EW + c + .5, N = NN - r - .5
x0, z0 = -AUSSEN - RAND, -AUSSEN - RAND; c0 = int(x0 + E0 - EW); r0 = int(z0 + NN - N0)
c1 = min(c0 + 2 * (AUSSEN + RAND), M['dom'].shape[1]); r1 = min(r0 + 2 * (AUSSEN + RAND), M['dom'].shape[0])
dom, dgm, bdom = (M[k][r0:r1, c0:c1].astype(np.float32) for k in ('dom', 'dgm', 'bdom')); del M
dgm = np.where(np.isfinite(dgm), dgm, np.nanmedian(dgm))
chm2 = np.clip(np.nan_to_num(dom - dgm, nan=0.), 0, 60); bch = np.clip(np.nan_to_num(bdom - dgm, nan=0.), 0, 60)
gl = nd.gaussian_filter(chm2, 1.0); tip = np.zeros(gl.shape, bool)
for h0, h1, fen in ((4, 10, 3), (10, 18, 5), (18, 26, 7), (26, 61, 9)):
    mx = nd.maximum_filter(gl, footprint=disk(fen // 2)); tip |= (gl >= mx) & (gl >= h0) & (gl < h1)
lab, n = nd.label(tip, structure=np.ones((3, 3))); ii, jj = (np.array(v).round().astype(int) for v in zip(*nd.center_of_mass(tip, lab, range(1, n + 1))))
xr = x0 + jj + .5; zr = z0 + ii + .5
ring = (np.maximum(np.abs(xr), np.abs(zr)) >= INNEN) & (np.abs(xr) <= AUSSEN) & (np.abs(zr) <= AUSSEN) & (xr < EW + 4000 - E0 - 1)
mk2 = np.zeros(gl.shape, np.int32); mk2[ii, jj] = np.arange(1, n + 1); seg = watershed(-gl, mk2, mask=gl > 2.0)
hs = gl[ii, jj]; H = np.minimum(nd.maximum_filter(chm2, size=3)[ii, jj], hs + 3.0)
yy, xx = np.nonzero(seg); k = seg[yy, xx] - 1; ok = (gl[yy, xx] >= .5 * hs[k]) & ((yy - ii[k]) ** 2 + (xx - jj[k]) ** 2 <= (.5 * H[k]) ** 2)
D = 2 * np.sqrt(np.maximum(np.bincount(k[ok], minlength=n).astype(float), 1) / np.pi); D = np.clip(D, np.maximum(1.5, .18 * H), np.minimum(.85 * H + 2, 24)); del yy, xx, k, ok
# Gebaeude: LoD2 (Kacheln des Bausteins Fernsicht) -> Grundrisse + 2 m
from lxml import etree
from shapely.geometry import Polygon, MultiPolygon, box
from shapely.ops import unary_union
from rasterio.features import rasterize
from rasterio.transform import Affine
CG = '{http://www.opengis.net/gml}'; CB = '{http://www.opengis.net/citygml/building/1.0}'; haeuser = []
for e in range(int((E0 + x0) // 1000), int((E0 - x0) // 1000) + 1):
    for nn in range(int((N0 + z0) // 1000), int((N0 - z0) // 1000) + 1):
        f = W + f'/fern/roh/lod2/LoD2_{e}_{nn}.zip'
        if not os.path.exists(f): f = W + f'/roh/LoD2_{e}_{nn}.zip'
        if not os.path.exists(f): continue
        with zipfile.ZipFile(f) as zf:
            for nm in zf.namelist():
                if not nm.lower().endswith(('.xml', '.gml')): continue
                for gs in etree.parse(zf.open(nm)).getroot().iter(CB + 'GroundSurface'):
                    for pl in gs.iter(CG + 'posList'):
                        a = np.array(pl.text.split(), float).reshape(-1, 3); p = Polygon(np.c_[a[:, 0] - E0, N0 - a[:, 1]]).buffer(0)
                        if p.area > .5: haeuser.append(p)
haus2 = unary_union(haeuser).intersection(box(x0, z0, -x0, -z0)) if haeuser else None
m_haus2 = rasterize([(haus2.buffer(2.0), 1)], out_shape=gl.shape, transform=Affine(1, 0, x0, 0, 1, z0), dtype='uint8').astype(bool) if haus2 is not None and not haus2.is_empty else np.zeros(gl.shape, bool)
rb = np.clip(nd.maximum_filter(bch, size=3)[ii, jj] / np.maximum(H, 1), 0, 1.3)
# Vegetation wie im Raster: NDVI des Sommerbilds 2025 (TrueDOP 20 cm RGBI, auf 1 m gemittelt, 3 x 3) > 0,10; nimmt Masten, Bruecken, Fahrzeuge und Wasser heraus
import rasterio
from rasterio.enums import Resampling
rn = np.zeros((2,) + gl.shape, np.float32)
for f in sorted(glob.glob(W + '/roh/dop20rgbi_33_*_2_be_2025.jp2')):
    with rasterio.open(f) as dd:
        b = dd.bounds; w = int(round(b.right - b.left)); h = int(round(b.top - b.bottom))
        a = dd.read([1, 4], out_shape=(2, h, w), resampling=Resampling.average).astype(np.float32)
    j0 = int(round(b.left - E0 - x0)); i0 = int(round(N0 - b.top - z0))
    ys_, xs_ = slice(max(i0, 0), min(i0 + h, gl.shape[0])), slice(max(j0, 0), min(j0 + w, gl.shape[1]))
    if ys_.start < ys_.stop and xs_.start < xs_.stop: rn[:, ys_, xs_] = a[:, ys_.start - i0:ys_.stop - i0, xs_.start - j0:xs_.stop - j0]
veg = nd.uniform_filter((rn[1] - rn[0]) / (rn[1] + rn[0] + 1), 3)[ii, jj] > .10; del rn
keep = ring & ~m_haus2[ii, jj] & (H >= 4) & veg
xr = xr + rg.uniform(-.4, .4, n); zr = zr + rg.uniform(-.4, .4, n)
LAUB = [('eiche', .30), ('birke', .18), ('robinie', .10), ('ahorn', .22), ('linde', .13), ('pappel', .07)]
def dgm_bei(x, z):
    fx, fz = x - x0 - .5, z - z0 - .5; j = np.clip(np.floor(fx).astype(int), 0, dgm.shape[1] - 2); i = np.clip(np.floor(fz).astype(int), 0, dgm.shape[0] - 2); tx, tz = fx - j, fz - i
    return (dgm[i, j] * (1 - tx) * (1 - tz) + dgm[i, j + 1] * tx * (1 - tz) + dgm[i + 1, j] * (1 - tx) * tz + dgm[i + 1, j + 1] * tx * tz)
R_ = []
for t in np.nonzero(keep)[0]:
    h = float(H[t]); nadel = rb[t] > .62
    if nadel: art = 'altkiefer' if h > 18 + 6 * rg.random() else 'kiefer'
    else: art = LAUB[rg.choice(len(LAUB), p=np.array([w for _, w in LAUB]) / sum(w for _, w in LAUB))][0]
    R_.append([round(float(xr[t]), 1), round(float(zr[t]), 1), round(h, 1), round(float(D[t]), 1), IX[art], round(KB[art] * h, 1), round(float(dgm_bei(xr[t], zr[t])) - BEZUG, 2)])
st['ring'] = {'innen': INNEN, 'aussen': AUSSEN, 'baeume': len(R_), 'spitzen': int(ring.sum()), 'an_gebaeuden': int((ring & m_haus2[ii, jj]).sum()), 'ohne_vegetation': int((ring & ~m_haus2[ii, jj] & ~veg).sum()), 'lod2_grundflaechen': len(haeuser),
              'nadel_anteil': round(float(np.mean([r[4] in (IX['kiefer'], IX['altkiefer']) for r in R_])), 3) if R_ else 0}
print('Ring', st['ring'], flush=True)

# ---------------------------------------------------------------- Ausgabe
alle_i = I + U + R_
alle_i.sort(key=lambda v: (int((v[1] + 1024) // 256), int((v[0] + 1024) // 256), v[1], v[0]))
neu = {"arten": ARTEN, "instanzen": alle_i,
       "hinweis": plan['hinweis'] + " 23.12.: Arten 7-9 (strauch, jungbaum, farn) = Unterholz, Art 10 = altkiefer (hohe Kiefern mit Schirmkrone), alle aus assets/wald/wald.glb. "
                  "Instanzen ausserhalb des Rasters (Ring max(|x|,|z|) 1024-1400) tragen als 7. Feld die Fusshoehe y aus dem DGM1 (fussY, VERTRAG F2).",
       "ring": {"innen": INNEN, "aussen": AUSSEN},
       "quellen": plan['quellen'] + ["Unterholz: Standorte aus Kronenluecken und Waldraendern DOM1 - DGM1 (Geoportal Berlin, dl-de/zero-2-0), Dichte geschaetzt (nicht gemessen)"]}
json.dump(neu, open(OUT + '/baeume.json', 'w'), separators=(',', ':'))
json.dump({"innen": INNEN, "aussen": AUSSEN}, open(OUT + '/ring.json', 'w'))
st['anzahl'] = len(alle_i); st['groesse_byte'] = os.path.getsize(OUT + '/baeume.json')
json.dump(st, open(OUT + '/statistik_wf7.json', 'w'), indent=1, ensure_ascii=False)
np.savez_compressed(OUT + '/unterholz_kontrolle.npz', luecke=luecke, rand=rand, gesperrt=gesperrt, offen=offen)
print(json.dumps(st, ensure_ascii=False), flush=True)
