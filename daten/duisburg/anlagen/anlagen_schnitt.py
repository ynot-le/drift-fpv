# Baustein Anlagen (Duisburg-Nord), Schritt 1: amtliches 3D-Mesh 2024 (feinste Stufe) zuschneiden.
# Behalten wird, was über dem Gelände steht (DGM1 + 1,5 m; Wände bis 0,8 m hinab) und kein Laub ist (Farbe aus der Fototextur).
# Boden bleibt Gelände + Luftbild, Bäume setzt der Baustein Wald. Ergebnis: je Blattknoten <id>.npz mit Dreiecken in Spielkoordinaten.
# Spielkoordinaten (RAHMEN.json): x = E − 345860, z = 5705560 − N, y = NHN − 26,8.
# Laub: Farbe der Fototextur, NDVI aus dem Luftbild DOP10 2024 (RGBI) und Anteil Laub in der Umgebung; danach kleine lose Reste (Stämme, Äste) weg.
# Aufruf: python -I anlagen_schnitt.py <blatt-ordner> <dgm1-ordner> <osm park.json> <ziel-ordner> <ndvi.npz>
import glob, json, os, sys
import numpy as np
from PIL import Image
import rasterio
from shapely.geometry import Polygon, MultiPolygon, Point, box
from shapely.ops import unary_union
import shapely

E0, N0, H0 = 345860.0, 5705560.0, 26.8
blatt, dgm_ordner, osm_pfad, ziel, ndvi_pfad = sys.argv[1:6]
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components
_nd = np.load(ndvi_pfad)
NDVI = ndimage.median_filter(np.nan_to_num(_nd['ndvi'], nan=0.), size=3)
ND_E, ND_N, ND_S = float(_nd['E_a']), float(_nd['N_a']), float(_nd['S'])


def ndvi(E, N):
    i = np.clip(((ND_N - N) / ND_S).astype(int), 0, NDVI.shape[0] - 1); j = np.clip(((E - ND_E) / ND_S).astype(int), 0, NDVI.shape[1] - 1)
    return NDVI[i, j]
os.makedirs(ziel, exist_ok=True)
Image.MAX_IMAGE_PIXELS = None

# ---- Gelände: DGM1 (1 m, Zellmitten auf halben Metern) als ein Feld E 345000..347000, N 5705000..5707000
E_a, N_a, S = 345000.0, 5707000.0, 1.0
dgm = np.full((2000, 2000), np.nan, np.float32)
for f in glob.glob(os.path.join(dgm_ordner, 'dgm1_32_34[56]_570[56]_1_nw_2025.tif')):
    with rasterio.open(f) as r:
        a = r.read(1).astype(np.float32)
        t = r.transform
        c0 = int(round((t.c - E_a) / S)); r0 = int(round((N_a - t.f) / S))
        dgm[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a
print('DGM NaN-Anteil', float(np.isnan(dgm).mean()))


def gelaende(E, N):
    """bilinear, Zellmitten bei E_a + 0,5 + i."""
    fx = (E - E_a) / S - .5; fy = (N_a - N) / S - .5
    x0 = np.clip(np.floor(fx).astype(int), 0, dgm.shape[1] - 2); y0 = np.clip(np.floor(fy).astype(int), 0, dgm.shape[0] - 2)
    tx = np.clip(fx - x0, 0, 1); ty = np.clip(fy - y0, 0, 1)
    return (dgm[y0, x0] * (1 - tx) * (1 - ty) + dgm[y0, x0 + 1] * tx * (1 - ty) + dgm[y0 + 1, x0] * (1 - tx) * ty + dgm[y0 + 1, x0 + 1] * tx * ty)


# ---- Parkfläche aus OSM (Relation 9487766), dazu der Kern des Hüttenwerks
d = json.load(open(osm_pfad))
knoten = {e['id']: (e['lon'], e['lat']) for e in d['elements'] if e['type'] == 'node'}
wege = {e['id']: e for e in d['elements'] if e['type'] == 'way'}
from pyproj import Transformer
tr = Transformer.from_crs(4326, 25832, always_xy=True)
rel = [e for e in d['elements'] if e['type'] == 'relation' and e['id'] == 9487766]
park = None
if rel:
    ringe = []
    for m in rel[0]['members']:
        if m['type'] == 'way' and m['ref'] in wege and m.get('role', 'outer') in ('outer', ''):
            ringe.append([tr.transform(*knoten[n]) for n in wege[m['ref']]['nodes'] if n in knoten])
    # Ringe zusammensetzen
    from shapely.ops import linemerge, polygonize
    from shapely.geometry import LineString
    linien = [LineString(r) for r in ringe if len(r) > 1]
    polys = list(polygonize(linemerge(linien)))
    park = unary_union(polys) if polys else None
print('Park', None if park is None else (round(park.area / 1e4, 1), 'ha'))
# Zone der Anlagen: Park im Feinbereich (x −450…610, z −700…320), etwas gepuffert (Anlagen am Parkrand)
kern = box(E0 - 450, N0 - 320, E0 + 610, N0 + 700)
zone = (park.buffer(25) if park is not None else kern).intersection(kern)
json.dump({'zone_utm': [list(map(list, p.exterior.coords)) for p in (zone.geoms if isinstance(zone, MultiPolygon) else [zone])]}, open(os.path.join(ziel, 'zone.json'), 'w'))

# ---- Blattknoten zuschneiden: 1. Durchgang sammeln
stat = {'dreiecke_roh': 0, 'dreiecke_behalten': 0, 'laub': 0, 'boden': 0, 'aussen': 0, 'reste': 0, 'kacheln': 0}
teile = []
for p in sorted(glob.glob(os.path.join(blatt, '*.npz'))):
    q = np.load(p)
    c = q['mitte']
    if not zone.intersects(box(c[0] - 40, c[1] - 40, c[0] + 40, c[1] + 40)):
        continue
    P = q['pos'].astype(np.float64) + c          # E, N, NHN
    UV = q['uv'].astype(np.float64)
    T = P.reshape(-1, 3, 3); U = UV.reshape(-1, 3, 2)
    n = len(T)
    stat['dreiecke_roh'] += n
    mE = T[:, :, 0].mean(1); mN = T[:, :, 1].mean(1); mH = T[:, :, 2].mean(1)
    innen = shapely.contains_xy(zone, mE, mN)
    g_c = gelaende(mE, mN)
    g_v = gelaende(T[:, :, 0].ravel(), T[:, :, 1].ravel()).reshape(-1, 3)
    hag_c = mH - g_c
    hag_max = (T[:, :, 2] - g_v).max(1)
    nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); fl = np.linalg.norm(nn, axis=1); nz = np.abs(nn[:, 2]) / np.maximum(fl, 1e-12)
    ueber = (hag_c > 1.5) | ((nz < .6) & (hag_max > .8))
    img = np.asarray(Image.open(p.replace('.npz', '.jpg')).convert('RGB'), np.float32) / 255.
    H, W = img.shape[:2]
    us = np.concatenate([U.mean(1, keepdims=True), U], 1).reshape(-1, 2)
    px = np.clip((us[:, 0] * W).astype(int), 0, W - 1); py = np.clip((us[:, 1] * H).astype(int), 0, H - 1)
    rgb = img[py, px].reshape(-1, 4, 3).mean(1)
    stat['boden'] += int((innen & ~ueber).sum()); stat['aussen'] += int((~innen).sum())
    k = innen & ueber
    if not k.any():
        continue
    teile.append(dict(name=os.path.basename(p), mitte=c, T=T[k], U=U[k], hag=hag_c[k], rgb=rgb[k], flaeche=fl[k] / 2, nz=nz[k]))
# 2. Laub bestimmen
alle = {key: np.concatenate([t[key] for t in teile]) for key in ('hag', 'rgb', 'flaeche', 'nz')}
T_alle = np.concatenate([t['T'] for t in teile])
mE = T_alle[:, :, 0].mean(1); mN = T_alle[:, :, 1].mean(1)
rgb = alle['rgb']; r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
s_ = r + g + b + 1e-6
exg = (2 * g - r - b) / s_
mx = rgb.max(1); mn = rgb.min(1); sat = (mx - mn) / np.maximum(mx, 1e-6)
laub_farbe = ((exg > .07) & (g >= r) & (sat > .10)) | ((exg > .03) & (g > r * 1.05) & (g > b * 1.08) & (mx < .35))
rost = (r > g * 1.12) & (r > b * 1.25) & (sat > .18)
hell = (mx > .58) & (sat < .16)
fest = rost | hell
nd = ndvi(mE, mN)
# Laubanteil der Umgebung (Fläche, 1-m-Zellen, 5 × 5 geglättet)
gi = ((N0 + 1000 - mN)).astype(int); gj = ((mE - (E0 - 1000))).astype(int)
ok = (gi >= 0) & (gi < 2000) & (gj >= 0) & (gj < 2000)
A_l = np.zeros((2000, 2000)); A_a = np.zeros((2000, 2000))
np.add.at(A_l, (gi[ok], gj[ok]), (alle['flaeche'] * laub_farbe)[ok]); np.add.at(A_a, (gi[ok], gj[ok]), alle['flaeche'][ok])
f = ndimage.uniform_filter(A_l, 5) / np.maximum(ndimage.uniform_filter(A_a, 5), 1e-6)
fz = np.where(ok, f[np.clip(gi, 0, 1999), np.clip(gj, 0, 1999)], 0)
hoch = alle['hag'] > 28
# Dunkle, steile Reste am Kronenrand (Stämme, Schattenseiten): NDVI im Umkreis von 2 m
ND_MAX = ndimage.maximum_filter(NDVI, size=9)
nd_um = ND_MAX[np.clip(((ND_N - mN) / ND_S).astype(int), 0, NDVI.shape[0] - 1), np.clip(((mE - ND_E) / ND_S).astype(int), 0, NDVI.shape[1] - 1)]
dunkel_steil = (mx < .33) & (alle['nz'] < .5)
laub = laub_farbe | ((nd > .22) & ~hoch & ~fest) | ((fz > .45) & ~hoch & ~fest) | (dunkel_steil & (nd_um > .3) & (alle['hag'] < 24) & ~rost)
stat['laub'] = int(laub.sum())
# 3. Lose Reste: Komponenten (gemeinsame Ecken, auf 2 mm gerundet) mit wenig Fläche und ohne hohe Teile weg
behalten = ~laub
idx = np.nonzero(behalten)[0]
V = np.round(T_alle[idx].reshape(-1, 3) / .002).astype(np.int64)
_, inv = np.unique(V, axis=0, return_inverse=True)
inv = inv.reshape(-1, 3)
m = len(idx)
zeilen = np.repeat(np.arange(m), 3); spalten = inv.ravel()
nv = inv.max() + 1
G = sparse.coo_matrix((np.ones(3 * m), (zeilen, m + spalten)), shape=(m + nv, m + nv)).tocsr()
nk, lab = connected_components(G, directed=False)
lab = lab[:m]
fl_k = np.bincount(lab, alle['flaeche'][idx]); hmax_k = np.zeros(lab.max() + 1); np.maximum.at(hmax_k, lab, alle['hag'][idx])
fest_k = np.bincount(lab, (alle['flaeche'] * fest)[idx])
weg = (fl_k[lab] < 12) & (hmax_k[lab] < 20) | ((fl_k[lab] < 40) & (fest_k[lab] < .15 * fl_k[lab]) & (hmax_k[lab] < 14))
stat['reste'] = int(weg.sum())
behalten[idx[weg]] = False
# 3b. Nur zusammenhängende Anlagenbereiche: Belegung (1 m) um 3 m geweitet, Bereiche mit wenig Fläche und ohne Höhe (Gartenlauben, Reste) weg
B = np.zeros((2000, 2000), bool); Hm = np.zeros((2000, 2000)); Fm = np.zeros((2000, 2000))
okb = behalten & ok
B[gi[okb], gj[okb]] = True
np.maximum.at(Hm, (gi[okb], gj[okb]), alle['hag'][okb]); np.add.at(Fm, (gi[okb], gj[okb]), alle['flaeche'][okb])
Bw = ndimage.binary_dilation(B, iterations=3)
lab2, nl2 = ndimage.label(Bw)
hmax2 = ndimage.maximum(Hm, lab2, index=np.arange(1, nl2 + 1)); fl2 = ndimage.sum(Fm, lab2, index=np.arange(1, nl2 + 1))
gut = np.zeros(nl2 + 1, bool); gut[1:] = (hmax2 > 8) & (fl2 > 150) | (fl2 > 900)
region = gut[lab2]
im_bereich = np.where(ok, region[np.clip(gi, 0, 1999), np.clip(gj, 0, 1999)], False)
stat['ausserhalb_bereich'] = int((behalten & ~im_bereich).sum())
behalten &= im_bereich
# Umrisse der Bereiche (Spielkoordinaten) für Boden und Gebäude: grundrisse.json
from skimage import measure
umrisse = []
for k in np.nonzero(gut)[0]:
    if k == 0: continue
    m = ndimage.binary_closing(lab2 == k, iterations=2)
    for c in measure.find_contours(m.astype(float), .5):
        if len(c) < 8: continue
        poly = Polygon([(j - 1000 + .5, i - 1000 + .5) for i, j in c]).simplify(1.0)   # Zeile i = N0+1000−N → z = i − 1000; Spalte j → x = j − 1000
        if poly.area > 30:
            umrisse.append({'name': 'anlage_%d' % k, 'umriss': [[round(a, 1), round(b, 1)] for a, b in poly.exterior.coords], 'art': 'schotter', 'flaeche_m2': round(poly.area)})
json.dump(umrisse, open(os.path.join(ziel, 'grundrisse.json'), 'w'))
stat['bereiche'] = len(umrisse)
# 4. Schreiben je Kachel
o = 0
for t in teile:
    k = len(t['T']); bk = behalten[o:o + k]; o += k
    if not bk.any():
        continue
    Tk = t['T'][bk]; Uk = t['U'][bk]
    xyz = np.stack([Tk[:, :, 0] - E0, Tk[:, :, 2] - H0, N0 - Tk[:, :, 1]], -1).astype(np.float32)   # Spiel: x, y, z
    np.savez_compressed(os.path.join(ziel, t['name']), tri=xyz, uv=Uk.astype(np.float32), hag=t['hag'][bk].astype(np.float32),
                        farbe=t['rgb'][bk].astype(np.float16), mitte=t['mitte'], bild=t['name'].replace('.npz', '.jpg'))
    stat['dreiecke_behalten'] += int(bk.sum()); stat['kacheln'] += 1
print(json.dumps(stat))
json.dump(stat, open(os.path.join(ziel, 'stat.json'), 'w'))
