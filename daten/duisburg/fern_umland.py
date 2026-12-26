# Fernsicht Duisburg-Nord, Schritt 4: Umland vom Rasterrand (x/z +-1024) bis zum 6-km-Kreis (nach daten/teufelsberg/fern_umland.py, Fassung 2).
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_umland.py [ring_m] [ziel_boden]
# Eingang: zwischen/hoehen2.npz (DGM1/DOM1 NRW 2025 auf 2 m, fern_dgm.py), zwischen/lod2.pkl (fern_lod2.py),
#          ~/drift/roh/duisburg/gelaende/dgm_spiel.tif (Spielgelaende 1 m am Rasterrand, Baustein Gelaende), aus/umland.jpg, aus/weit.jpg
#          (fern_bilder.py), rtin (tools/fern/rtin.c), Baumring 1400 m (baeume.json, Baustein Umland).
# Ausgang: aus/umland.glb, zwischen/flaeche.npz (Boden 4 m, NHN, ohne Erdkruemmung; fern_skyline.py setzt daran an),
#          zwischen/waldkante.npz (fern_nah.py), zwischen/wald_maske.npz, zwischen/umland_stat.json, kontrolle/umland_*.png
#
# Aufbau wie Teufelsberg:
# - Boden = DGM1 (Gelaende ohne Baeume und Haeuser). Am Rasterrand genau das Spielgelaende (Mittel der vier DGM1-Punkte wie
#   hoehe.bin), keine Rampe. Normalen aus der 24 m geglaetteten Flaeche mit 0,35facher Neigung (fast senkrecht): Das Luftbild
#   traegt die Schatten schon.
# - Wald jenseits des Baumrings als flacher Kronenteppich: Waldmaske = DOM1 - DGM1 > 8 m, ohne Gebaeude (+3 m) und ohne
#   Siedlungen (Gebaeudeanteil im Umkreis 45 m > 4 %), geoeffnet 8 m (Baumreihen weg), geschlossen 6 m, Flaechen ab 1,5 ha.
#   Kronenhoehe je Gegend (Mittel der Kronen, 75 m geglaettet, x 0,92, 14-28 m), oben eben, senkrechte Waldkante bis unter
#   den Boden. Oben das Luftbild (UV = Meter, das Spiel nimmt bodenMaterial). Abgewandte Kanten fallen weg.
# - Haeuser, Industrie und Wahrzeichen stehen als Koerper auf dem DGM in nah.glb (fern_nah.py), nicht in dieser Flaeche.
# Erdkruemmung mit Refraktion (k = 0,13) ist eingerechnet: y = NHN - 26,8 - r^2 * 0,87 / (2 * 6371 km), r = Abstand zu (0, 0).
import os, sys, glob, json, math, subprocess, time, pickle
import numpy as np
from scipy import ndimage
import shapely
from shapely.geometry import Polygon, box
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_glb

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.chdir(W)
RTIN_C = os.path.expanduser('~/drift/wt/duisburg/tools/fern/rtin.c')
for d in ('aus', 'zwischen', 'kontrolle'): os.makedirs(d, exist_ok=True)
E0, N0, BEZUG = 345860.0, 5705560.0, 26.8
KR = 0.87 / (2 * 6371000.0)
LOCH = 1024.0; KREIS = 6000.0
RECHT = (1000.0, 1000.0)                     # fliegbares Rechteck (halbe Breiten x, z)
NG, S, X0 = 4097, 4.0, -8192.0               # RTIN-Gitter: 4097 Punkte, 4 m, x/z -8192..8192
UMLAND = 3072.0                              # Rechteck des 2-m-Luftbilds (umland.bin)
ZIEL_BODEN = int(sys.argv[2]) if len(sys.argv) > 2 else 46000
WAND_TIEF = 2.0                              # Waldkante reicht so weit unter das DGM (plus Netzfehler)

def ring_lesen():
    """Baumring der Rolle Wald: Bäume stehen bis zu dieser Chebyshev-Weite, dahinter beginnt der Kronenteppich."""
    if len(sys.argv) > 1 and sys.argv[1] not in ('', '-'): return float(sys.argv[1]), 'Aufruf'
    for p in (os.environ.get('RING_JSON', ''), W + 'ring.json'):
        if p and os.path.exists(p):
            j = json.load(open(p))
            for k in ('aussen', 'ring', 'grenze', 'bis', 'r', 'radius', 'cheb', 'max'):
                v = j.get(k) if isinstance(j, dict) else None
                if isinstance(v, (int, float)): return float(v), p
            if isinstance(j, dict) and all(k in j for k in ('x0', 'x1', 'z0', 'z1')):
                return float(max(abs(j['x0']), abs(j['x1']), abs(j['z0']), abs(j['z1']))), p
            for v in (j.values() if isinstance(j, dict) else []):
                if isinstance(v, dict) and all(k in v for k in ('x0', 'x1', 'z0', 'z1')):
                    return float(max(abs(v['x0']), abs(v['x1']), abs(v['z0']), abs(v['z1']))), p
    return 1400.0, 'Vorgabe'
RING, RING_HER = ring_lesen()
print('Baumring bis', RING, 'm (', RING_HER, ')', flush=True)
def kruemmung(x, z): return (x * x + z * z) * KR
t0 = time.time()

# ---------------------------------------------------------------- Mosaike DGM (Mittel) und DOM (Maximum), 2 m (fern_dgm.py)
_h = np.load('zwischen/hoehen2.npz'); DGM = _h['dgm']; DOM = _h['dom']; DGM_LEER = _h['leer']; MX0 = MZ0 = float(_h['x0']); del _h
print('Mosaik', DGM.shape, 'x0', MX0, 'z0', MZ0, 'leer', round(float(DGM_LEER.mean()), 3), round(time.time() - t0, 1), 's', flush=True)
def m_ij(x, z): return [(np.asarray(z) - MZ0) / 2 - .5, (np.asarray(x) - MX0) / 2 - .5]

# ---------------------------------------------------------------- Boden aus dem DGM (4-m-Gitter)
g = X0 + S * np.arange(NG)
GX, GZ = [a.astype(np.float32) for a in np.meshgrid(g, g)]
dr = np.hypot(np.maximum(np.abs(GX) - RECHT[0], 0), np.maximum(np.abs(GZ) - RECHT[1], 0)).astype(np.float32)
CHEB = np.maximum(np.abs(GX), np.abs(GZ)); R2 = np.hypot(GX, GZ).astype(np.float32)
# mit dem Abstand leicht zunehmend geglättet (sigma 0,006 * Abstand, 2..16 m), damit das Netz außen nicht auf Kleinformen springt
SIG = [2, 4, 8, 16]
t_ = np.clip(np.log2(np.clip(0.006 * dr, 2, 16) / 2), 0, 3).astype(np.float32); i0 = np.floor(t_).astype(np.int8); f_ = (t_ - i0).astype(np.float32); del t_
H = np.zeros((NG, NG), np.float32)
for k_, s_ in enumerate(SIG):
    st = ndimage.gaussian_filter(DGM, s_ / 2.0)
    v = ndimage.map_coordinates(st, m_ij(GX.ravel(), GZ.ravel()), order=1, mode='nearest').reshape(NG, NG).astype(np.float32); del st
    H += np.where(i0 == k_, v * (1 - f_), 0).astype(np.float32)
    if k_ > 0: H += np.where(np.minimum(i0 + 1, 3) == k_, v * f_, 0).astype(np.float32)
    del v
del i0, f_
# Rasterrand: genau das Spielgelände (hoehe.bin = Mittel der vier DGM1-Punkte um den Knoten), Übergang über 40 m
import rasterio
with rasterio.open(os.path.expanduser('~/drift/roh/duisburg/gelaende/dgm_spiel.tif')) as d_: dgm1 = d_.read(1).astype(np.float32) + BEZUG   # Zelle (r, c): x = -1500 + c + 0,5
band = (CHEB <= LOCH + 48) & (CHEB >= LOCH - 8)
D1 = ndimage.map_coordinates(dgm1, [GZ[band] + 1499.5, GX[band] + 1499.5], order=1, mode='nearest')
try:                                                       # Gegenprobe: hoehe.bin am Rasterrand = Mittel der vier Zellen
    import struct
    b_ = open(os.path.expanduser('~/drift/wt/duisburg/assets/duisburg/boden/hoehe.bin'), 'rb').read(); bw_, bh_ = struct.unpack_from('<II', b_, 4)
    hx0, hz0, hs, hv, hk = struct.unpack_from('<5f', b_, 12); hd = np.frombuffer(b_, '<u2', bw_ * bh_, 32).reshape(bh_, bw_).astype(np.int64)
    HB = (np.cumsum(hd, axis=0) % 65536) * np.float64(np.float32(hk)) + hv
    kx = np.array([-1024, 1024, 0, 0, -1024, 1024, 517, -733]); kz = np.array([0, 0, -1024, 1024, -1024, 1024, 1024, -1024])
    soll = HB[((kz - hz0) / hs).astype(int), ((kx - hx0) / hs).astype(int)] + BEZUG; ist = ndimage.map_coordinates(dgm1, [kz + 1499.5, kx + 1499.5], order=1)
    print('Rasterrand hoehe.bin - dgm_spiel (m):', np.round(soll - ist, 3).tolist(), flush=True)
except Exception as x_: print('Gegenprobe hoehe.bin nicht moeglich:', x_, flush=True)
w = np.clip((CHEB[band] - LOCH) / 40, 0, 1); w = w * w * (3 - 2 * w)
H[band] = D1 * (1 - w) + H[band] * w
del dgm1, D1
def boden_an(x, z):
    return ndimage.map_coordinates(H, [(np.asarray(z) - X0) / S, (np.asarray(x) - X0) / S], order=1, mode='nearest')
HG = ndimage.gaussian_filter(H, 32.0 / S)                    # Kronendach folgt nicht jeder Düne: Oberseite über dem 32 m geglätteten Boden
def dach_an(x, z):
    return ndimage.map_coordinates(HG, [(np.asarray(z) - X0) / S, (np.asarray(x) - X0) / S], order=1, mode='nearest') + kh_an(x, z)
print('Boden fertig', round(time.time() - t0, 1), 's; NHN 1/50/99 %', np.percentile(H[(R2 < KREIS) & (CHEB > LOCH)], [1, 50, 99]).round(1), flush=True)

# ---------------------------------------------------------------- Waldmaske (2 m) und Kronenhöhe
B = 6100; NB = int(2 * B / 2)                              # Ausschnitt x/z -6100..6100 im Mosaik
c0 = int((-B - MX0) / 2); r0 = int((-B - MZ0) / 2)
dgm_a = DGM[r0:r0 + NB, c0:c0 + NB]; ndom = DOM[r0:r0 + NB, c0:c0 + NB] - dgm_a
ax0, az0 = MX0 + 2 * c0, MZ0 + 2 * r0                     # linke obere Ecke des Ausschnitts (x, z)
from skimage.draw import polygon as fuellpoly
A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
haus = np.zeros((NB, NB), bool)
for t in A:
    x, z = t['e'] - E0, N0 - t['n']
    if abs(x) > B + 50 or abs(z) > B + 50 or t['first'] - t['boden'] < 2.0: continue
    for gr in t['grund']:
        if len(gr) < 3: continue
        rr, cc = fuellpoly((N0 - gr[:, 1] - az0) / 2, (gr[:, 0] - E0 - ax0) / 2, shape=haus.shape); haus[rr, cc] = True
del A
haus_b = ndimage.binary_dilation(haus, iterations=2)                                        # Gebäude + ~3 m
anteil = ndimage.uniform_filter(haus.astype(np.float32), 45)                                # Gebäudeanteil im Umkreis ~45 m
krone = (ndom > 8) & ~haus_b & (anteil < .04)
def scheibe(r): y, x = np.ogrid[-r:r + 1, -r:r + 1]; return x * x + y * y <= r * r
krone = ndimage.binary_opening(krone, scheibe(4))                                          # schmaler als 16 m weg (Baumreihen, Gärten)
krone = ndimage.binary_closing(krone, scheibe(6))                                          # Wege bis ~20 m zu (von weitem verdecken die Kronen sie)
lab, n_ = ndimage.label(krone); gr_ = ndimage.sum(krone, lab, np.arange(1, n_ + 1))
krone = np.isin(lab, 1 + np.nonzero(gr_ >= 15000 / 4)[0])                                   # Waldstücke ab 1,5 ha
lab, n_ = ndimage.label(~krone); gr_ = ndimage.sum(~krone, lab, np.arange(1, n_ + 1))
krone |= np.isin(lab, 1 + np.nonzero(gr_ < 10000 / 4)[0])                                   # Lichtungen unter 1 ha zu
ax = (ax0 + 2 * np.arange(NB) + 1).astype(np.float32); AX, AZ = np.meshgrid(ax, (az0 + 2 * np.arange(NB) + 1).astype(np.float32))
innen = (np.maximum(np.abs(AX), np.abs(AZ)) > RING) & (np.hypot(AX, AZ) < KREIS - 4)
kw = ndimage.gaussian_filter(krone.astype(np.float32), 37.5)
kh = ndimage.gaussian_filter(np.where(krone, np.clip(ndom, 0, 45), 0).astype(np.float32), 37.5) / np.maximum(kw, 1e-4)
KH = np.clip(kh * .92, 14, 28).astype(np.float32)
del kh, kw, lab, AX, AZ
wald = krone & innen
print('Wald: Kronenanteil (roh > 8 m) im Ring', round(float(((ndom > 8) & innen).mean()), 3), 'Teppich', round(float(wald.mean()), 3),
      'Fläche', round(float(wald.sum()) * 4 / 1e6, 2), 'km²; Kronenhöhe 10/50/90 %', np.percentile(KH[wald], [10, 50, 90]).round(1), round(time.time() - t0, 1), 's', flush=True)
np.savez_compressed('zwischen/wald_maske.npz', wald=wald, kh=KH.astype(np.float16), x0=ax0, z0=az0, s=2.0)
def kh_an(x, z): return ndimage.map_coordinates(KH, [(np.asarray(z) - az0) / 2 - .5, (np.asarray(x) - ax0) / 2 - .5], order=1, mode='nearest')

# ---------------------------------------------------------------- Umrisse des Teppichs
import rasterio.features
from rasterio.transform import Affine
tr = Affine(2.0, 0, ax0, 0, 2.0, az0)
roh_polys = np.array([shapely.geometry.shape(gj) for gj, v in rasterio.features.shapes(wald.astype(np.uint8), mask=wald, transform=tr, connectivity=4) if v == 1], dtype=object)
print('Umrisse', len(roh_polys), 'Teile', round(time.time() - t0, 1), 's', flush=True)
# Bänder nach Abstand (Chebyshev): je weiter, desto gröber vereinfacht. Schnittlinien zwischen Bändern und am 128-m-Gitter
# sind keine Waldkanten; die Grenze zum Baumring schon (dort beginnt der Teppich mit einer Kante zur Kartenmitte).
BAENDER = [(RING, 2500.0, 2.5), (2500.0, 4000.0, 4.5), (4000.0, KREIS + 10, 7.0)]
SCHNITT = [2500.0, 4000.0]
kreis = Polygon([(KREIS * math.sin(a), KREIS * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 2880, endpoint=False)]).buffer(-3)
def polygone(geo):
    for p in getattr(geo, 'geoms', [geo]):
        if p is None or p.is_empty: continue
        if p.geom_type == 'Polygon': yield p
        elif hasattr(p, 'geoms'): yield from polygone(p)
teppich = []
for a_, b_, tol in BAENDER:
    gebiet = box(-b_, -b_, b_, b_).difference(box(-a_, -a_, a_, a_)).intersection(kreis)
    t_ = shapely.intersection(roh_polys, gebiet)
    t_ = shapely.make_valid(shapely.simplify(t_[~shapely.is_empty(t_)], tol, preserve_topology=True))
    for geo in shapely.intersection(t_, gebiet):
        for q in polygone(geo):
            if q.area > 400: teppich.append(q)
print('Teppich-Vielecke', len(teppich), 'Ecken', sum(len(q.exterior.coords) + sum(len(i.coords) for i in q.interiors) for q in teppich), round(time.time() - t0, 1), 's', flush=True)

# Oberseite: Vielecke am 128-m-Gitter teilen (folgt so dem Gelände), Stücke mit Constrained Delaunay
ZELLE = 128.0
def stuecke(q, x0, z0, x1, z1, out):
    for p in polygone(q):
        if x1 - x0 <= ZELLE:
            if p.area > .5: out.append(p)
            continue
        xm, zm = (x0 + x1) / 2, (z0 + z1) / 2
        for a in ((x0, z0, xm, zm), (xm, z0, x1, zm), (x0, zm, xm, z1), (xm, zm, x1, z1)):
            c = shapely.intersection(p, box(*a))               # nicht clip_by_rect: das gibt bei Zellen ohne Randlinie mitunter die ganze Zelle zurück
            if not c.is_empty: stuecke(c, *a, out)
alle = []
for q in teppich: stuecke(q, -8192.0, -8192.0, 8192.0, 8192.0, alle)
gut = []
for p in alle:
    if not p.is_valid: gut.extend(x for x in polygone(shapely.make_valid(p)) if x.area > .5)
    else: gut.append(p)
gut = [shapely.geometry.polygon.orient(p, 1.0) for p in gut]
_c = np.array([p.representative_point().coords[0] for p in gut]); _ri = np.maximum(np.abs(_c[:, 0]), np.abs(_c[:, 1])) < RING
print('Stücke im Baumring (muss 0 sein):', int(_ri.sum()), flush=True)
gut = [p for p, r_ in zip(gut, _ri) if not r_]
oben_tri = []
for gc in shapely.constrained_delaunay_triangles(np.array(gut, dtype=object)):
    for t in getattr(gc, 'geoms', []):
        c = np.array(t.exterior.coords)[:3]
        if abs((c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0])) > 1e-3: oben_tri.append(c)
oben_tri = np.array(oben_tri).reshape(-1, 3, 2)
print('Oberseite: Ecken im Baumring (Chebyshev < Ring - 0,5):', int((np.maximum(np.abs(oben_tri[..., 0]), np.abs(oben_tri[..., 1])) < RING - .5).sum()), flush=True)
print('Stücke', len(gut), 'Oberseite', len(oben_tri), 'Dreiecke', round(time.time() - t0, 1), 's', flush=True)
def auf_schnitt(a, b):
    """Kante liegt auf einer Gitter- oder Bandlinie (keine Waldkante)"""
    for k in (0, 1):
        if abs(a[k] - b[k]) < 1e-6:
            v = a[k]
            if abs(v / ZELLE - round(v / ZELLE)) < 1e-7 or any(abs(abs(v) - s_) < 1e-6 for s_ in SCHNITT): return True
    return False

# ---------------------------------------------------------------- Fehlergrenze und Bodennetz
ECKEN = np.array([[sx * RECHT[0], sz * RECHT[1]] for sx in (-1, 1) for sz in (-1, 1)])
unter = np.zeros((NG, NG), bool)                           # Boden unter dem Teppich (8 m eingerückt): gröber erlaubt
wi = ndimage.binary_erosion(wald, iterations=4)
ii = ((GZ - az0) / 2).astype(int); jj = ((GX - ax0) / 2).astype(int); ok = (ii >= 0) & (ii < NB) & (jj >= 0) & (jj < NB)
unter[ok] = wi[ii[ok], jj[ok]]; del wi, ii, jj, ok
def grenze(k):
    G = np.maximum(0.6, k * dr).astype(np.float32)
    G = np.minimum(G, np.where(R2 < 4000, 1.5, 4.0))                                   # Häuser (nah.glb) stehen auf dem DGM
    G[unter] = np.minimum(np.maximum(G[unter], 3.0), 4.0)
    G[(CHEB >= LOCH) & (CHEB <= RING + 60)] = 0.35                                     # Baumring: Bäume stehen auf dem DGM
    G[(CHEB >= LOCH) & (CHEB <= LOCH + 8)] = 0.15                                      # Anschluss an das Spielgelände
    aussen = R2 > KREIS
    G[aussen] = np.maximum(0.6, np.minimum(k * np.minimum(dr[aussen], KREIS - 1300), 4.0))
    G[R2 > KREIS + 600] = 1e9
    G[CHEB < LOCH] = 1e9
    ia = int((-LOCH - X0) / S); ib = int((LOCH - X0) / S)
    for i in (ia, ib):
        G[ia:ib + 1:64, i] = 0; G[i, ia:ib + 1:64] = 0
    ua = int((-UMLAND - X0) / S); ub = int((UMLAND - X0) / S)
    for i in (ua, ub):
        G[ua:ub + 1:256, i] = 0; G[i, ua:ub + 1:256] = 0
    return G.astype(np.float32)
H.astype(np.float32).tofile('zwischen/rtin_h.f32')
werkzeug = W + 'rtin'
if not os.path.exists(werkzeug) or os.path.getmtime(werkzeug) < os.path.getmtime(RTIN_C):
    subprocess.run(['clang', '-O3', '-o', werkzeug, RTIN_C, '-lm'], check=True)
def netz(k):
    G = grenze(k); G.tofile('zwischen/rtin_g.f32')
    subprocess.run([werkzeug, str(NG), 'zwischen/rtin_h.f32', 'zwischen/rtin_g.f32', 'zwischen/rtin_t.u32'], check=True, capture_output=True)
    T = np.fromfile('zwischen/rtin_t.u32', np.uint32).reshape(-1, 3).astype(np.int64)
    cx = GX.ravel()[T].mean(1); cz = GZ.ravel()[T].mean(1)
    T = T[np.maximum(np.abs(cx), np.abs(cz)) > LOCH]
    r = np.hypot(GX.ravel()[T], GZ.ravel()[T]); T = T[r.min(1) < KREIS]
    return T, G
lo, hi = 2e-4, 2e-2
for it in range(10):
    k = math.sqrt(lo * hi); T, _ = netz(k)
    print(f'k {k:.5f}: {len(T)} Dreiecke', flush=True)
    if len(T) > ZIEL_BODEN: lo = k
    else: hi = k
k = hi; T, GRENZE = netz(k); print('gewählt k', round(k, 5), len(T), flush=True)
def grenze_an(x, z):
    return ndimage.map_coordinates(np.minimum(GRENZE, 8.0), [(np.asarray(z) - X0) / S, (np.asarray(x) - X0) / S], order=0, mode='nearest')
tx = GX.ravel()[T]; tz = GZ.ravel()[T]; ch = np.maximum(np.abs(tx), np.abs(tz))
print('Dreiecke mit Ecke in der Aussparung:', int(((ch < LOCH - .01).any(1)).sum()), flush=True)
ch4 = (np.maximum(np.abs(tx.mean(1)), np.abs(tz.mean(1))) < UMLAND)
print('Dreiecke über die 4096-Grenze:', int((((ch < UMLAND - .01) & ~ch4[:, None]).any(1) | ((ch > UMLAND + .01) & ch4[:, None]).any(1)).sum()), flush=True)
kk = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
ku, kc = np.unique(kk, axis=0, return_counts=True); einmal = ku[kc == 1]
ex_ = GX.ravel()[einmal]; ez_ = GZ.ravel()[einmal]
am_loch = (np.abs(np.maximum(np.abs(ex_), np.abs(ez_)) - LOCH) < .01).all(1)
print('offene Kanten innen (Risse):', int(((np.hypot(ex_, ez_) < 5500).all(1) & ~am_loch).sum()), flush=True)

# Am Kreis schneiden
P = np.stack([GX.ravel(), H.ravel(), GZ.ravel()], 1).astype(np.float64)
r = np.hypot(tx, tz); ganz = (r <= KREIS).all(1)
kreis0 = Polygon([(KREIS * math.sin(a), KREIS * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 2880, endpoint=False)])
neu_p = []; neu_f = []; nb = len(P)
polys = shapely.polygons([[(GX.ravel()[a], GZ.ravel()[a]) for a in t] for t in T[~ganz]])
for geo in shapely.intersection(polys, kreis0):
    if geo.is_empty or geo.area < 1: continue
    for poly in getattr(geo, 'geoms', [geo]):
        if poly.geom_type != 'Polygon' or poly.area < 1: continue
        c = np.array(poly.exterior.coords)[:-1]; i0_ = nb + len(neu_p); neu_p.extend(c.tolist())
        for j in range(1, len(c) - 1): neu_f.append([i0_, i0_ + j, i0_ + j + 1])
T = T[ganz]
if neu_p:
    q = np.array(neu_p); P = np.concatenate([P, np.stack([q[:, 0], boden_an(q[:, 0], q[:, 1]), q[:, 1]], 1)])
    T = np.concatenate([T, np.array(neu_f, np.int64)])
print('Boden nach Schnitt am Kreis', len(T), 'Dreiecke', flush=True)

# ---------------------------------------------------------------- Teile zusammensetzen (x, NHN, z), Normalen
teile_p = []; teile_f = []; teile_n = []; teile_art = []
def dazu(p, f, n, art):
    o = sum(len(a) for a in teile_p); teile_p.append(np.asarray(p, np.float64)); teile_f.append(np.asarray(f, np.int64) + o)
    teile_n.append(np.asarray(n, np.float32)); teile_art.append(np.full(len(f), art, np.int8))
# Boden: Normalen aus der 24 m geglätteten Fläche, Neigung × 0,35
Hn = ndimage.gaussian_filter(H, 24.0 / S); gz_, gx_ = np.gradient(Hn, S); del Hn
def feld_normalen(x, z, f=.35):
    k_ = [(np.asarray(z) - X0) / S, (np.asarray(x) - X0) / S]
    fx = ndimage.map_coordinates(gx_, k_, order=1, mode='nearest') * f; fz = ndimage.map_coordinates(gz_, k_, order=1, mode='nearest') * f
    n_ = np.stack([-fx, np.ones_like(fx), -fz], 1); return n_ / np.linalg.norm(n_, axis=1, keepdims=True)
u, inv = np.unique(T, return_inverse=True); Pb = P[u]
dazu(Pb, inv.reshape(-1, 3), feld_normalen(Pb[:, 0], Pb[:, 2]), 0)
# Randstreifen am Rasterrand (3 m nach unten), zur Kartenmitte gewandt
kanten = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); kx = P[kanten, 0]; kz = P[kanten, 2]
onx = (np.abs(np.abs(kx) - LOCH) < .01).all(1) & (np.abs(kx[:, 0] - kx[:, 1]) < .01) & (np.abs(kz) <= LOCH + .01).all(1)
onz = (np.abs(np.abs(kz) - LOCH) < .01).all(1) & (np.abs(kz[:, 0] - kz[:, 1]) < .01) & (np.abs(kx) <= LOCH + .01).all(1)
rk = kanten[onx | onz]; print('Randkanten', len(rk), flush=True)
sp = []; sf = []; sn = []
for a_, b_ in rk:
    A_ = P[a_]; B_ = P[b_]; m_ = (A_ + B_) / 2; d_ = np.array([-m_[0], 0, -m_[2]]); d_ = np.where(np.abs(d_) >= np.abs(d_).max(), np.sign(d_), 0)
    o = len(sp); sp += [A_, B_, B_ - [0, 3, 0], A_ - [0, 3, 0]]; sn += [d_] * 4; sf += [[o, o + 1, o + 2], [o, o + 2, o + 3]]
dazu(sp, sf, sn, 1)
# Teppich oben
op = oben_tri.reshape(-1, 2); key = np.round(op * 100).astype(np.int64)
ukey, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); q = op[first]
qy = dach_an(q[:, 0], q[:, 1])
dazu(np.stack([q[:, 0], qy, q[:, 1]], 1), inv.reshape(-1, 3), np.tile([0, 1, 0], (len(q), 1)), 2)
TOP = {tuple(kk_): y_ for kk_, y_ in zip(map(tuple, ukey), qy)}
# Waldkante: senkrecht von unter dem Boden bis zur Oberseite, aus den Rändern der Stücke (gleiche Ecken wie oben, keine Spalten).
# Sie liegt NICHT in umland.glb: Das Spiel legt dort das Luftbild nach x/z auf, an einer senkrechten Wand gäbe das senkrechte Streifen.
# Stattdessen zwischen/waldkante.npz -> fern_nah.py -> nah.glb (waldkante_<sektor>, Farbe je Ecke aus dem 12 m geglätteten Luftbild,
# 3 m im Wald gemessen; oben × 1,0, unten × 0,75). Ecken entlang einer Kante gemeinsam, Normale = Mittel der Nachbarkanten, um ~49° nach oben
# geneigt (Laub streut Licht: weiches Licht statt schwarzer Schattenwände, die Kante bleibt dunkler als das Dach). Was von keiner Ecke des fliegbaren Rechtecks aus zu sehen ist, fällt weg.
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
LB = ndimage.gaussian_filter(np.asarray(Image.open('aus/umland.jpg'), np.float32) / 255, (6, 6, 0))
LW = np.asarray(Image.open('aus/weit.jpg'), np.float32) / 255; LW = ndimage.gaussian_filter(LW, (1.2, 1.2, 0))
def bildfarbe(x, z):
    x = np.asarray(x, float); z = np.asarray(z, float); out = np.zeros((len(x), 3), np.float32); innen_ = (np.abs(x) < UMLAND - 6) & (np.abs(z) < UMLAND - 6)
    for B_, x0_, s_, m in ((LB, -UMLAND, 2.0, innen_), (LW, -20480.0, 40960.0 / LW.shape[0], ~innen_)):
        if m.any():
            i = np.clip(((z[m] - x0_) / s_).astype(int), 0, B_.shape[0] - 1); j = np.clip(((x[m] - x0_) / s_).astype(int), 0, B_.shape[1] - 1); out[m] = B_[i, j]
    return out
kp = []; kn = []; kf = []; kc = []; weg = 0; fehl = 0; nkante = 0
for qq in gut:
    for ring_ in [qq.exterior, *qq.interiors]:
        c = np.array(ring_.coords)[:-1]; m = len(c)
        if m < 3: continue
        d_ = np.roll(c, -1, 0) - c; L = np.hypot(d_[:, 0], d_[:, 1]); nseg = np.stack([d_[:, 1], -d_[:, 0]], 1) / np.maximum(L, 1e-9)[:, None]
        behalten = np.zeros(m, bool)
        for i in range(m):
            if L[i] < .05 or auf_schnitt(c[i], c[(i + 1) % m]): continue
            if not (((ECKEN - (c[i] + c[(i + 1) % m]) / 2) @ nseg[i]) > 0).any(): weg += 1; continue
            behalten[i] = True
        if not behalten.any(): continue
        nv = nseg + np.roll(nseg, 1, 0); nv /= np.maximum(np.linalg.norm(nv, axis=1), 1e-9)[:, None]
        o = len(kp) and sum(len(a) for a in kp)
        top = np.array([TOP.get(tuple(np.round(cc * 100).astype(np.int64)), np.nan) for cc in c])
        if np.isnan(top).any(): fehl += int(np.isnan(top).sum()); top = np.where(np.isnan(top), dach_an(c[:, 0], c[:, 1]), top)
        unten_ = boden_an(c[:, 0], c[:, 1]) - WAND_TIEF - 2.5 * grenze_an(c[:, 0], c[:, 1])
        pos = np.concatenate([np.stack([c[:, 0], unten_, c[:, 1]], 1), np.stack([c[:, 0], top, c[:, 1]], 1)])
        nrm = np.stack([nv[:, 0] * .66, np.full(m, .75), nv[:, 1] * .66], 1); nrm = np.concatenate([nrm, nrm])
        farbe = bildfarbe(c[:, 0] - nv[:, 0] * 3, c[:, 1] - nv[:, 1] * 3); farbe = np.concatenate([farbe * .75, farbe])
        f = []
        for i in np.nonzero(behalten)[0]:
            j = (i + 1) % m; f += [[o + i, o + j, o + m + j], [o + i, o + m + j, o + m + i]]
        kp.append(pos); kn.append(nrm); kc.append(farbe); kf.append(np.array(f, np.int64)); nkante += len(f)
KP = np.concatenate(kp); KN = np.concatenate(kn).astype(np.float32); KC = np.concatenate(kc).astype(np.float32); KF = np.concatenate(kf)
KP[:, 1] = KP[:, 1] - BEZUG - kruemmung(KP[:, 0], KP[:, 2])
fn_ = np.cross(KP[KF[:, 1]] - KP[KF[:, 0]], KP[KF[:, 2]] - KP[KF[:, 0]]); falsch = (fn_ * KN[KF].mean(1)).sum(1) < 0; KF[falsch] = KF[falsch][:, [0, 2, 1]]
np.savez_compressed('zwischen/waldkante.npz', p=KP.astype(np.float32), n=KN, farbe=KC, f=KF)
print('Waldkante', nkante, 'Dreiecke,', len(KP), 'Ecken (zwischen/waldkante.npz für nah.glb); abgewandt weg', weg, '; Ecken ohne Oberseite', fehl, flush=True)

Q = np.concatenate(teile_p); F = np.concatenate(teile_f); NN = np.concatenate(teile_n); ART = np.concatenate(teile_art)
Q[:, 1] = Q[:, 1] - BEZUG - kruemmung(Q[:, 0], Q[:, 2])
# Umlauf: Normale der Fläche wie die Eckennormale (oben bzw. außen)
fn = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]); soll = NN[F].mean(1)
F[(fn * soll).sum(1) < 0] = F[(fn * soll).sum(1) < 0][:, [0, 2, 1]]
np.savez_compressed('zwischen/flaeche.npz', H=H, x0=X0, s=S, n=NG)

# ---------------------------------------------------------------- In Sektoren teilen und schreiben
cx = Q[F, 0].mean(1); cz = Q[F, 2].mean(1)
sektor = ((np.degrees(np.arctan2(cx, -cz)) + 360) % 360 // 22.5).astype(int) % 16
zone = np.where(np.maximum(np.abs(cx), np.abs(cz)) < UMLAND, 0, 1)
teile = []; stat = {}
for z_, zname in ((0, 'umland'), (1, 'weit')):
    for s_ in range(16):
        sel = (zone == z_) & (sektor == s_)
        if not sel.any(): continue
        f = F[sel]; u, inv = np.unique(f, return_inverse=True); p = Q[u].astype(np.float32)
        name = f'umland_{zname}_{s_:02d}'
        # ohne TEXCOORD_0: das Spiel färbt über die Weltlage (bodenMaterial, vWelt.xz), UV wäre doppelt (spart 1/3 der Datei)
        teile.append(dict(name=name, p=p, f=inv.reshape(-1, 3), n=NN[u], extras=dict(boden=zname), material='umland_' + zname))
        stat[name] = int(sel.sum())
art_n = {n_: int((ART == i).sum()) for i, n_ in enumerate(('boden', 'randstreifen', 'teppich_oben'))}; art_n['waldkante_in_nah'] = int(nkante)
groesse = fern_glb.schreiben('aus/umland.glb', teile, dict(quelle='Geobasis NRW: DGM1 und DOM1 (Stand 2025), dl-de/zero-2-0', kruemmung_k=KR,
                                                            aufbau='Boden = DGM1; Kronenteppich auf der Waldmaske jenseits des Baumrings', baumring_m=RING))
print('umland.glb', round(groesse / 1e6, 2), 'MB,', len(F), 'Dreiecke,', len(teile), 'Meshes', art_n, flush=True)
rr_ = np.hypot(cx, cz)
print('Dreiecke je Ring (km 1-1,5/1,5-2/2-3/3-4/4-5/5-6):', np.histogram(rr_, bins=[1000, 1500, 2000, 3000, 4000, 5000, 6001])[0].tolist(), 'max r', round(float(np.hypot(Q[:, 0], Q[:, 2]).max()), 2), flush=True)
json.dump(dict(dreiecke=int(len(F)), arten=art_n, meshes=stat, k=k, randkanten=int(len(rk)), baumring=RING, baumring_quelle=RING_HER,
               wald_km2=round(float(wald.sum()) * 4 / 1e6, 2)), open('zwischen/umland_stat.json', 'w'), indent=1)

# ---------------------------------------------------------------- Kontrollbilder
from PIL import Image
sub = 4; h2 = H[::sub, ::sub]; gy, gx = np.gradient(h2, S * sub)
hs = np.clip(.55 + .45 * ((-gx + gy) / np.sqrt(1 + gx * gx + gy * gy)) * 2.5, 0, 1)
x2 = GX[::sub, ::sub]; z2 = GZ[::sub, ::sub]; ch2 = np.maximum(np.abs(x2), np.abs(z2)); r2 = np.hypot(x2, z2)
bild = np.stack([hs * 255] * 3, -1).astype(np.uint8)
wk = wald[::8, ::8]; wz = ((z2 - az0) / 2).astype(int) // 8; wx = ((x2 - ax0) / 2).astype(int) // 8
okw = (wz >= 0) & (wz < wk.shape[0]) & (wx >= 0) & (wx < wk.shape[1])
m_ = np.zeros_like(okw); m_[okw] = wk[wz[okw], wx[okw]]
bild[m_] = (bild[m_] * np.array([.45, .8, .45])).astype(np.uint8)
bild[(ch2 < LOCH) | (r2 > KREIS)] = 40
Image.fromarray(bild).resize((1024, 1024)).save('kontrolle/umland_boden_wald.png')
print('FERTIG', round(time.time() - t0, 1), 's', flush=True)
