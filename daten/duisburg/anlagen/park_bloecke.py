# Nachbesserung Anlagen (24.12.): Bauwerke im Park, die weder LoD2 noch die Heldenbauten kennen (Möllerbunker und Bunkertaschen, Mauern, Kran
# „Krokodil“, Rohr- und Bandbrücken, Becken), als saubere Blöcke aus den Laserpunkten der 3D-Messdaten NRW (Flug 18.02.2025) statt des Fotonetzes.
# Das Fotonetz hängt dort Vorhänge bis zum Boden und Splitter-Girlanden in die Luft (Prüfung 24.12., M1/M3); die Laserpunkte zeigen, wo wirklich
# etwas steht: Klasse 20 (Bauwerk) und 17 (Brücke) = Bauteil, Klasse 2 = Boden.
# Verfahren (Zellen ZELLE m in einem Raster, das nach der Hauptrichtung des Werks gedreht ist: dann laufen Bunkerwände und Hallen an den Zellkanten
# entlang und die Umrisse werden gerade statt gezackt; Richtung aus den LoD2-Kanten im Park):
#   1. je Zelle oberster und unterster Bauteilpunkt, Zahl der Bodenpunkte; Bauteil, wo der oberste Punkt mindestens MIN_H über dem Gelände liegt
#   2. aufgeständert (Brücke, Kranträger, Band), wo im Umkreis Bodenpunkte liegen und das Bauteil unten mehr als SPALT über dem Gelände endet;
#      sonst massiv bis zum Boden (Bunker, Mauern, Becken). Einzelne Zellen und lose Splitter (unter MIN_ZELLEN) fallen weg
#   3. Höhen geglättet (Median), auf STUFE m gerundet, dann die Mehrheit im Fenster FENSTER × FENSTER Zellen (zweimal) und Inseln unter MIN_INSEL Zellen
#      an das nächste größere Gebiet: so werden schräge Bunkerwände wenige ruhige Stufen statt vieler Pfeiler. Gleiche Höhe = ein Teil, Umriss aus den Zellen
#   4. Ausgabe als Teile im Format von lod2.pkl (boden, dachfl, wand je Ring in Spielkoordinaten x, y, z), damit park_bauen.py sie wie LoD2-Gebäude
#      kleidet (Wände Stil band ohne Fenster, Dächer aus dem Luftbild), Aufprall-Prismen daraus und Landeflächen auf den Kronen.
# Ausgenommen: LoD2-Teile im Park (eigene Hallen), Grundrisse der Heldenbauten (helden.json, + PUFFER_HELD m) und der Kern (helden.json „kern“:
# dort stehen die Heldenbauten und die Hallen aus helden/hallen.glb; KERN=1 nimmt ihn mit).
# Nur dort, wo das Fotonetz (Stufe nah, lod-Ordner) ein Bauwerk zeigt (+ NETZ_PUFFER m): Ruinen und Fehlklassen im Wald bleiben draußen.
# Baumkronen, die der Laser als Bauwerk führt: mit NDVI=<ndvi.npz> (DOP10 2024, wie anlagen_laub.py) fallen aufgeständerte Teile mit grünem Mittel
# (NDVI über ND_GRUEN) weg, ebenso kleine massive Teile (unter 80 m²) mit grünem Mittel; große Bauten bleiben, auch wenn ihre Krone bewachsen ist.
# Aufruf (Mac mini): python -I park_bloecke.py <laser-ordner> <hoehe.bin> <zone.json> <helden.json> <lod2.pkl> <lod-ordner> <aus.pkl> [<bild.png>]
import glob, json, math, os, pickle, struct, sys
from collections import Counter
import numpy as np
import laspy
from scipy import ndimage
from shapely.geometry import Polygon, shape, box
from shapely.ops import unary_union
from shapely import make_valid
import shapely
from rasterio import features
from rasterio.transform import Affine

laser, hoehe, zone_p, helden_p, lod2_p, lod_p, aus_p = sys.argv[1:8]
bild_p = sys.argv[8] if len(sys.argv) > 8 else None
E0, N0, H0 = 345860.0, 5705560.0, 26.8
ZELLE = float(os.environ.get('ZELLE', .5))
MIN_H, SPALT, STUFE = 1.2, 3.0, float(os.environ.get('STUFE', 2.0))
STUFE_HOCH = float(os.environ.get('STUFE_HOCH', 1.0))
FENSTER, MIN_INSEL = int(os.environ.get('FENSTER', 9)), int(os.environ.get('MIN_INSEL', 32))
NETZ_PUFFER = 2.0
MIN_ZELLEN = int(os.environ.get('MIN_ZELLEN', 10))
PUFFER_HELD, PUFFER_LOD2 = 1.5, .6
MIN_GRUPPE = float(os.environ.get('MIN_GRUPPE', 25.))          # m², kleinste Gruppe aufgeständerter Teile (berührend, ±0,3 m) nach dem Bau der Umrisse


# ---------------------------------------------------------------- Gelände (boden/hoehe.bin, Knoten auf ganzen Metern)
def entpacken(b):
    bw, bh = struct.unpack_from('<II', b, 4); x0, z0, s, v, k = struct.unpack_from('<5f', b, 12)
    d = np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64)
    return (np.cumsum(d, axis=0) % 65536) * np.float64(np.float32(k)) + v, x0, z0, s
GY, GX0, GZ0, GS = entpacken(open(hoehe, 'rb').read())
def gel(x, z):
    x = np.asarray(x, float); z = np.asarray(z, float)
    u = np.clip((x - GX0) / GS, 0, GY.shape[1] - 1.0001); v = np.clip((z - GZ0) / GS, 0, GY.shape[0] - 1.0001)
    i = np.floor(u).astype(int); j = np.floor(v).astype(int); fu = u - i; fv = v - j
    return GY[j, i] * (1 - fu) * (1 - fv) + GY[j, i + 1] * fu * (1 - fv) + GY[j + 1, i] * (1 - fu) * fv + GY[j + 1, i + 1] * fu * fv

# ---------------------------------------------------------------- Bereich: Mesh-Zone ohne LoD2-Teile und Heldengrundrisse
zr = json.load(open(zone_p))['zone_utm']
ZONE = unary_union([Polygon([(e - E0, N0 - n) for e, n in r]).buffer(0) for r in zr])
H = json.load(open(helden_p))
HELD = unary_union([make_valid(Polygon(g['umriss'])).buffer(PUFFER_HELD) for g in H.get('grundrisse', [])])
obj = pickle.load(open(lod2_p, 'rb'))
def fp(o):
    ps = [Polygon(np.asarray(q[0])[:, [0, 2]]).buffer(0) for q in (o['boden'] or o['dachfl']) if len(q[0]) > 2]
    return unary_union(ps) if ps else Polygon()
L2 = []
for o in obj:
    if o['func'].startswith('51002') or o['func'].startswith('53001'): continue      # Kran und Brücken: aus dem Laser
    f = fp(o)
    if not f.is_empty and ZONE.intersects(f): L2.append(f.buffer(PUFFER_LOD2, join_style=2))
L2 = unary_union(L2)
KERN = make_valid(Polygon(H['kern']['umriss'])) if H.get('kern', {}).get('umriss') and os.environ.get('KERN') != '1' else Polygon()
# Hauptrichtung des Werks: Kanten der LoD2-Teile in der Zone, nach Länge gewichtet, Winkel modulo 90°
hist = np.zeros(180)
for o in obj:
    f = fp(o)
    if f.is_empty or not ZONE.intersects(f): continue
    for g in (f.geoms if hasattr(f, 'geoms') else [f]):
        c = np.asarray(g.exterior.coords); d = np.diff(c, axis=0); l = np.hypot(d[:, 0], d[:, 1])
        w = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 90
        np.add.at(hist, (w * 2).astype(int) % 180, l)
hist = ndimage.uniform_filter1d(hist, 3, mode='wrap')
THETA = float(os.environ.get('THETA', np.argmax(hist) / 2 + .25))
co, si = math.cos(math.radians(THETA)), math.sin(math.radians(THETA))
uv = lambda x, z: (x * co + z * si, -x * si + z * co)              # Spiel -> gedrehtes Raster
ZB = ZONE.buffer(5).exterior.coords; uu, vv = uv(*np.asarray(ZB).T)
U0, V0 = math.floor(uu.min()) - 4, math.floor(vv.min()) - 4
NX, NZ = int((uu.max() + 4 - U0) / ZELLE), int((vv.max() + 4 - V0) / ZELLE)
print('Hauptrichtung', round(THETA, 2), '°; Raster', NX, '×', NZ, flush=True)
# Spalte, Zeile -> x, z (Spalte entlang u, Zeile entlang v)
tr = Affine(co * ZELLE, -si * ZELLE, co * U0 - si * V0, si * ZELLE, co * ZELLE, si * U0 + co * V0)
cu = U0 + (np.arange(NX) + .5) * ZELLE; cv = V0 + (np.arange(NZ) + .5) * ZELLE
CU, CV = np.meshgrid(cu, cv)
CX, CZ = CU * co - CV * si, CU * si + CV * co
GND = gel(CX, CZ)
def zelle_von(x, z):
    u, v = uv(x, z); i = ((v - V0) / ZELLE).astype(np.int64); j = ((u - U0) / ZELLE).astype(np.int64)
    w = (i >= 0) & (i < NZ) & (j >= 0) & (j < NX)
    return i * NX + j, w
# ---------------------------------------------------------------- Laserpunkte je Zelle
ZWISCHEN = os.environ.get('ZWISCHEN')                 # Zwischenstand der Zellwerte (spart 2 min beim zweiten Lauf)
if ZWISCHEN and os.path.exists(ZWISCHEN):
    zw = np.load(ZWISCHEN); top, low, n_b, n_g, n_br = (zw[k] for k in ('top', 'low', 'n_b', 'n_g', 'n_br'))
else:
    top = np.full(NZ * NX, -np.inf); low = np.full(NZ * NX, np.inf); n_b = np.zeros(NZ * NX, np.int32); n_g = np.zeros(NZ * NX, np.int32)
    n_br = np.zeros(NZ * NX, np.int32)
    for f in sorted(glob.glob(os.path.join(laser, '3dm_32_*.laz'))):
        with laspy.open(f) as lf:
            for p in lf.chunk_iterator(4_000_000):
                c = np.asarray(p.classification); x = np.asarray(p.x) - E0; z = N0 - np.asarray(p.y); y = np.asarray(p.z) - H0
                k, w = zelle_von(x, z)
                w &= (c == 20) | (c == 17) | (c == 2)
                k, y, c = k[w], y[w], c[w]
                b = c != 2
                np.maximum.at(top, k[b], y[b]); np.minimum.at(low, k[b], y[b]); np.add.at(n_b, k[b], 1); np.add.at(n_g, k[~b], 1)
                np.add.at(n_br, k[c == 17], 1)
        print('gelesen', os.path.basename(f), flush=True)
    top = top.reshape(NZ, NX); low = low.reshape(NZ, NX); n_b = n_b.reshape(NZ, NX); n_g = n_g.reshape(NZ, NX); n_br = n_br.reshape(NZ, NX)
    if ZWISCHEN: np.savez(ZWISCHEN, top=top, low=low, n_b=n_b, n_g=n_g, n_br=n_br)

def raster(g):
    if g.is_empty: return np.zeros((NZ, NX), bool)
    return features.rasterize([(g, 1)], out_shape=(NZ, NX), transform=tr, fill=0, all_touched=False).astype(bool)
in_zone = raster(ZONE) & ~raster(KERN); aus_held = raster(HELD); aus_l2 = raster(L2)
# Fotonetz (Stufe nah): Zellen, die ein Dreieck berührt (Ecken, Kantenmitten, Schwerpunkt), um NETZ_PUFFER geweitet
netz = np.zeros(NZ * NX, bool)
for f in sorted(glob.glob(os.path.join(lod_p, '*.npz'))):
    qq = np.load(f, allow_pickle=True)
    if 'nah_idx' not in qq: continue
    Tn = qq['nah_pos'].astype(np.float64)[qq['nah_idx']]
    P = np.concatenate([Tn, (Tn + np.roll(Tn, 1, axis=1)) / 2, Tn.mean(1, keepdims=True)], 1).reshape(-1, 3)
    k, w = zelle_von(P[:, 0], P[:, 2])
    netz[k[w]] = True
netz = ndimage.binary_dilation(netz.reshape(NZ, NX), iterations=int(round(NETZ_PUFFER / ZELLE)))
in_zone &= netz
print('Zone', round(ZONE.area / 1e4, 1), 'ha; LoD2 im Park', round(L2.area), 'm²; Helden', round(HELD.area), 'm²', flush=True)

# ---------------------------------------------------------------- Bauteil-Zellen, aufgeständert oder massiv
bau = (n_b > 0) & (top - GND >= MIN_H) & in_zone & ~aus_held & ~aus_l2
# kleine Lücken schließen (Wände mit wenigen Treffern), Höhe aus den Nachbarn
voll = ndimage.binary_closing(bau, structure=np.ones((3, 3)), iterations=1) & in_zone & ~aus_held & ~aus_l2
T = np.where(bau, top, np.nan); Lo = np.where(bau, low, np.nan)
stapel = lambda A: np.stack([np.roll(np.roll(A, dz, 0), dx, 1) for dz in (-1, 0, 1) for dx in (-1, 0, 1)])
import warnings
warnings.filterwarnings('ignore')
T_med = np.nanmedian(stapel(T), axis=0); Lo_min = np.nanpercentile(stapel(Lo), 25, axis=0)
T_s = np.where(bau, np.where(np.isfinite(T_med), T_med, T), T_med)
bau = voll & np.isfinite(T_s) & (T_s - GND >= MIN_H)
# Kronen ruhiger: Lücken mit dem nächsten Wert füllen, Median 5 × 5, nur auf Bauteil-Zellen zurück
_, (ii, jj) = ndimage.distance_transform_edt(~bau, return_indices=True)
T_s = np.where(bau, ndimage.median_filter(np.where(bau, T_s, T_s[ii, jj]), size=5), np.nan)
g_um = ndimage.uniform_filter((n_g > 0).astype(float), 5) * 25                      # Bodenpunkte im Umkreis (5 × 5 Zellen)
spalt = Lo_min - GND
bruecke = ndimage.uniform_filter((n_br > 0).astype(float), 5) > 0
hoch = bau & np.isfinite(spalt) & (((g_um >= 2) & (spalt > SPALT)) | (bruecke & (spalt > 1.5)))
hoch = ndimage.binary_opening(hoch, structure=np.ones((2, 2))) & bau
massiv = bau & ~hoch
# lose Splitter: Teile unter MIN_ZELLEN weg; aufgeständerte Teile brauchen mehr (MIN_HOCH Zellen: eine Brücke, kein Span)
for m, mind in ((massiv, MIN_ZELLEN), (hoch, int(os.environ.get('MIN_HOCH', 100)))):      # aufgeständert: ab 25 m² (Brücke, Band), schräge dünne Rohre zerfallen sonst in schwebende Stufen
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    if n:
        gr = np.bincount(lab.ravel(), minlength=n + 1); klein = gr < mind; klein[0] = False
        m &= ~klein[lab]
ND_GRUEN = float(os.environ.get('ND_GRUEN', .25))
if os.environ.get('NDVI'):
    _nd = np.load(os.environ['NDVI']); ND = ndimage.median_filter(np.nan_to_num(_nd['ndvi'], nan=0.), size=3)
    S_, NE, NN = float(_nd['S']), float(_nd['E_a']), float(_nd['N_a'])
    ii = np.clip(((NN - (N0 - CZ)) / S_).astype(int), 0, ND.shape[0] - 1); jj = np.clip(((CX + E0 - NE) / S_).astype(int), 0, ND.shape[1] - 1)
    NDZ = ND[ii, jj]
    for art, m, gross in (('hoch', hoch, np.inf), ('massiv', massiv, 80 / ZELLE ** 2)):
        lab, n = ndimage.label(m, structure=np.ones((3, 3)))
        if not n: continue
        mittel = ndimage.mean(NDZ, lab, np.arange(1, n + 1)); gr = np.bincount(lab.ravel(), minlength=n + 1)[1:]
        weg = np.zeros(n + 1, bool); weg[1:] = (mittel > ND_GRUEN) & (gr < gross)
        print('NDVI', art, 'Teile', n, 'grün weg', int(weg.sum()), 'Zellen', int(gr[weg[1:]].sum()), 'Mittel-Verteilung', np.percentile(mittel, [10, 50, 90]).round(2), flush=True)
        m &= ~weg[lab]
print('Zellen massiv', int(massiv.sum()), 'aufgeständert', int(hoch.sum()), '(', round((massiv.sum() + hoch.sum()) * ZELLE ** 2), 'm² )', flush=True)

# ---------------------------------------------------------------- Teile gleicher Höhe, Umrisse
def ordnen(m, T, stufe):
    # Höhenklassen auf m: runden, zweimal die Mehrheit im Fenster, Inseln unter MIN_INSEL Zellen an das nächste größere Gebiet
    K = np.where(m, np.round(T / stufe), np.nan)
    if not m.any(): return K
    for _ in range(2):
        best = np.full(K.shape, -1.0, np.float32); arg = np.full(K.shape, np.nan)
        for v in np.unique(K[m]):
            c = ndimage.uniform_filter((K == v).astype(np.float32), FENSTER)
            b_ = c > best; best = np.where(b_, c, best); arg = np.where(b_, v, arg)
        K = np.where(m, arg, np.nan)
    klein = np.zeros(K.shape, bool)
    for v in np.unique(K[m]):
        lab, n = ndimage.label(K == v)
        if n:
            gr = np.bincount(lab.ravel(), minlength=n + 1); kl = gr < MIN_INSEL; kl[0] = False; klein |= kl[lab]
    gross = m & ~klein
    if gross.any():
        _, (ii, jj) = ndimage.distance_transform_edt(~gross, return_indices=True); K = np.where(m, K[ii, jj], np.nan)
    return K * stufe
TQ = np.where(massiv, ordnen(massiv, T_s, STUFE), ordnen(hoch, T_s, STUFE_HOCH))
BQ = np.where(hoch, ordnen(hoch, np.maximum(Lo_min - .4, GND + 1.0), STUFE_HOCH), np.nan)
teile = []; geo = []                                  # geo: Umriss je Teil (für die Gruppen der aufgeständerten Teile)
def umrisse(maske):
    for g, v in features.shapes(maske.astype(np.uint8), mask=maske, transform=tr, connectivity=4):
        P = make_valid(shape(g))
        for p in (P.geoms if hasattr(P, 'geoms') else [P]):
            if p.geom_type != 'Polygon' or p.area < .2: continue
            p = p.simplify(ZELLE * .3, preserve_topology=True)        # gerade Kanten im gedrehten Raster: nur die Zwischenpunkte weg
            if p.is_valid and p.area >= .2: yield p
ring3 = lambda coords, y: np.array([[x, yy, z] for (x, z), yy in zip(list(coords)[:-1], np.broadcast_to(y, len(coords) - 1))], float)
schluessel = Counter()
for art, m in (('massiv', massiv), ('hoch', hoch)):
    keys = np.stack([TQ[m], np.nan_to_num(BQ[m], nan=-999)], 1)
    for t_, b_ in np.unique(keys, axis=0):
        mk = m & (TQ == t_) & ((BQ == b_) if art == 'hoch' else True)
        for p in umrisse(mk):
            xs, zs = np.array(p.exterior.coords).T
            g = gel(xs, zs)
            unten = float(b_) if art == 'hoch' else float(np.median(g))
            if t_ - unten < .5: continue
            ringe_b = [ring3(p.exterior.coords, unten)] + [ring3(r.coords, unten) for r in p.interiors]
            ringe_d = [ring3(p.exterior.coords, t_)] + [ring3(r.coords, t_) for r in p.interiors]
            wand = []
            for r in [p.exterior] + list(p.interiors):
                c = list(r.coords)[:-1]
                for a, e in zip(c, c[1:] + c[:1]):
                    wand.append([np.array([[a[0], unten, a[1]], [e[0], unten, e[1]], [e[0], t_, e[1]], [a[0], t_, a[1]]], float)])
            i = len(teile)
            teile.append(dict(id=f'LASER_{art}_{i}', elter=f'LASER_{art}_{i}', func='51009_1610' if art == 'massiv' else '53001_9999', dach='1000', hoehe=float(t_ - unten),
                              name=None, wand=wand, dachfl=[ringe_d], boden=[ringe_b], schluss=[], kachel='laser', art=art,
                              mitte=[p.centroid.x, p.centroid.y], flaeche=p.area))
            schluessel[art] += 1; geo.append(p)
# Aufgeständerte Teile, deren Gruppe (berührende Stücke) nach dem Bau kleiner als MIN_GRUPPE ist, schweben als einzelne Zickzack-Platten: weg.
# (Die Zellgruppen sind vorher größer; Stücke unter 0,5 m Dicke fallen erst beim Bau weg und lassen Reste allein.)
hi = [i for i, t in enumerate(teile) if t['art'] == 'hoch']
if hi:
    gb = unary_union([geo[i].buffer(.3) for i in hi]); gruppen = list(gb.geoms) if hasattr(gb, 'geoms') else [gb]
    summe = np.zeros(len(gruppen)); zu = {}
    for i in hi:
        rp = geo[i].representative_point(); k = next((j for j, G in enumerate(gruppen) if G.contains(rp)), None)
        if k is not None: summe[k] += geo[i].area; zu[i] = k
    weg = {i for i in hi if summe[zu.get(i, 0)] < MIN_GRUPPE}
    teile = [t for i, t in enumerate(teile) if i not in weg]; schluessel['hoch'] -= len(weg)
    print('aufgeständerte Gruppen', len(gruppen), 'davon klein (weg)', int((summe < MIN_GRUPPE).sum()), 'Teile weg', len(weg), flush=True)
print('Teile', dict(schluessel), 'Fläche', round(sum(t['flaeche'] for t in teile)), 'm²', 'Wände', sum(len(t['wand']) for t in teile), flush=True)
pickle.dump(teile, open(aus_p, 'wb'))

if bild_p:
    from PIL import Image
    img = np.full((NZ, NX, 3), 240, np.uint8)
    img[in_zone] = (225, 225, 215)
    h = np.clip((TQ - GND) / 30, 0, 1)
    img[massiv] = np.stack([90 + 160 * h, 90 + 40 * h, 80 * np.ones_like(h)], -1)[massiv].astype(np.uint8)
    img[hoch] = np.stack([40 * np.ones_like(h), 120 + 100 * h, 220 * np.ones_like(h)], -1)[hoch].astype(np.uint8)
    img[aus_held & in_zone] = (120, 200, 120); img[aus_l2 & in_zone & ~aus_held] = (230, 200, 90)
    Image.fromarray(img[::2, ::2] if ZELLE < 1 else img).save(bild_p)
