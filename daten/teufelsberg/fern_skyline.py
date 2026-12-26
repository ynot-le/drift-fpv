# Fernsicht Teufelsberg, Schritt 6: skyline.glb (Hintergrund-Durchgang, alles außerhalb des 6-km-Kreises um x 0, z 0).
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_skyline.py
# - skyline_<band>_<sektor>: LoD2-Gebäude 6-15 km im Sektor 40°-130° (Azimut vom Radomturm), stark vereinfacht:
#   je Gebäude und Höhenstufe (3 m) vereinigter Grundriss, im 200-m-Feld mit gleich hohen Nachbarn zusammengelegt,
#   Innenhöfe zu, vereinfacht (1-4 m), Prisma bis zur Traufhöhe, flaches Dach in Luftbildfarbe, abgewandte Wände weg.
#   Fernsehturm fehlt mit Absicht (baut das Spiel mit fernsehturm() an fern.json.fernsehturm).
# - boden_fern_<sektor>: ferner Boden 6-20 km als Polarnetz (1°, 24 Ringe), Höhe: LoD2-Bodenhöhe im Sektor, sonst
#   geglättetes DOM (zwischen/flaeche.npz) soweit vorhanden, sonst aufgefüllt; Randstreifen 30 m nach unten am Kreis.
# Erdkrümmung wie umland.glb. Ausgang: aus/skyline.glb
import os, sys, math, pickle, json, zlib
import numpy as np
from scipy import ndimage
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_glb

W = os.path.expanduser('~/drift/teufelsberg/fern/'); os.chdir(W)
E0, N0, BEZUG = 380600.0, 5817750.0, 30.6; KR = 0.87 / (2 * 6371000.0); KREIS = 6000.0
TX, TZ = 380561.3 - E0, N0 - 5817885.5          # Radomturm in Spielkoordinaten (-38,7 / -135,5)
ZIEL = int(sys.argv[1]) if len(sys.argv) > 1 else 115000
Image.MAX_IMAGE_PIXELS = None
LW = np.asarray(Image.open('aus/weit.jpg'), np.float32) / 255
def luftbild(x, z):
    s = 40960.0 / LW.shape[0]; i = int((z + 20480) / s); j = int((x + 20480) / s); i = min(max(i, 1), LW.shape[0] - 2); j = min(max(j, 1), LW.shape[1] - 2)
    return LW[i - 1:i + 2, j - 1:j + 2].reshape(-1, 3).mean(0)
lin = lambda c: np.clip(np.asarray(c, np.float32), 0, 1) ** 2.2
kr = lambda x, z: (np.asarray(x) ** 2 + np.asarray(z) ** 2) * KR
WANDTON = .70   # Fassade mit Fenstern aus der Ferne (Berlin: Ersatzfarbe * .78, Fenster dunkeln weiter ab)
WAND = [(.80, .76, .68), (.72, .70, .66), (.78, .72, .62), (.66, .66, .65), (.86, .84, .79), (.70, .64, .56), (.62, .60, .58)]

A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
def im_sektor(x, z):
    r = math.hypot(x - TX, z - TZ); az = (math.degrees(math.atan2(x - TX, -(z - TZ))) + 360) % 360
    return 5800 <= r <= 15200 and 39 <= az <= 131
# Bodenhöhen aus LoD2 (für den fernen Boden) und Gebäudeteile im Sektor
bodenpunkte = []; gruppen = {}; spitzen = []
for t in A:
    x, z = t['e'] - E0, N0 - t['n']
    if math.hypot(x, z) > 5500 and t['boden'] > 20: bodenpunkte.append((x, z, t['boden']))
    if t['fernsehturm'] or not t['grund'] or not im_sektor(x, z): continue
    h = t['traufe'] - t['boden']
    if h < 4 or t['traufe'] < t['boden']: continue
    for g in t['grund']:
        if len(g) < 3: continue
        c = np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)
        if np.hypot(c[:, 0], c[:, 1]).min() < KREIS + 3: continue
        q = Polygon(c).buffer(0)
        if q.is_empty or q.area < 15: continue
        fx, fz = int((x + 30000) // 200), int((z + 30000) // 200); stufe = int(t['traufe'] // 3)
        gruppen.setdefault((fx, fz, stufe), []).append((q, t['traufe'], t['boden'], t['b']))
        # Türme und Kirchtürme: hohes Dach über kleinem Grundriss -> zusätzlich ein Helm (Pyramide) bis zum First
        if t['first'] - t['traufe'] > 8 and t['first'] - t['boden'] > 30 and q.area < 900:
            spitzen.append((q, t['traufe'], t['first'], t['b']))
print('Gruppen', len(gruppen), 'Teile', sum(len(v) for v in gruppen.values()), 'Turmhelme', len(spitzen), flush=True)

def bauen(toleranz_faktor, min_flaeche):
    prismen = []
    for (fx, fz, stufe), liste in gruppen.items():
        U = unary_union([q.buffer(.6) for q, *_ in liste]).buffer(-.6)
        fl = sum(q.area for q, *_ in liste); traufe = sum(q.area * t for q, t, *_ in liste) / fl; boden = min(b for *_, b, _ in liste)
        for q in getattr(U, 'geoms', [U]):
            if q.geom_type != 'Polygon': continue
            d = math.hypot(q.centroid.x, q.centroid.y)
            if q.area < min_flaeche * (d / 6000) ** 2 and traufe - boden < 30: continue
            q = Polygon(q.exterior).simplify(toleranz_faktor * (1 + (d - 6000) / 3000), preserve_topology=True)
            if q.is_empty or q.geom_type != 'Polygon' or q.area < 10: continue
            prismen.append((q, traufe, boden, liste[0][3]))
    return prismen

def netz(prismen):
    teile = {}
    for q, traufe, boden, bid in prismen:
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        d = math.hypot(q.centroid.x, q.centroid.y); az = (math.degrees(math.atan2(q.centroid.x - TX, -(q.centroid.y - TZ))) + 360) % 360
        band = 0 if d < 8000 else 1 if d < 10500 else 2; sek = min(2, max(0, int((az - 40) // 30)))
        T_ = teile.setdefault((band, sek), dict(p=[], c=[]))
        y0 = boden - BEZUG - 2.0; y1 = traufe - BEZUG
        wf = lin(np.array(WAND[zlib.crc32(bid.encode()) % len(WAND)]) * WANDTON); df = lin(luftbild(q.centroid.x, q.centroid.y) * 1.03)
        vx, vz = -q.centroid.x, -q.centroid.y; vl = math.hypot(vx, vz); vx /= vl; vz /= vl
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]; dx, dz = b_[0] - a_[0], b_[1] - a_[1]; l = math.hypot(dx, dz)
            if l < .5 or (-dz * vx + dx * vz) / l < -0.2: continue        # Wand zeigt vom Teufelsberg weg
            A_ = [a_[0], y0, a_[1]]; B_ = [b_[0], y0, b_[1]]; A2 = [a_[0], y1, a_[1]]; B2 = [b_[0], y1, b_[1]]
            T_['p'] += [A_, B_, B2, A_, B2, A2]; T_['c'] += [wf] * 6
        try: tri = shapely.constrained_delaunay_triangles(Polygon(c))
        except Exception: continue
        for t in getattr(tri, 'geoms', []):
            k = np.array(t.exterior.coords)[:3]
            p3 = [[k[j, 0], y1, k[j, 1]] for j in range(3)]
            n_y = (p3[1][2] - p3[0][2]) * (p3[2][0] - p3[0][0]) - (p3[1][0] - p3[0][0]) * (p3[2][2] - p3[0][2])
            if n_y < 0: p3 = [p3[0], p3[2], p3[1]]
            T_['p'] += p3; T_['c'] += [df] * 3
    for q, traufe, first, bid in spitzen:
        c = np.array(Polygon(q.exterior).simplify(1.0, preserve_topology=True).exterior.coords)[:-1]
        if len(c) < 3: continue
        d = math.hypot(q.centroid.x, q.centroid.y); az = (math.degrees(math.atan2(q.centroid.x - TX, -(q.centroid.y - TZ))) + 360) % 360
        band = 0 if d < 8000 else 1 if d < 10500 else 2; sek = min(2, max(0, int((az - 40) // 30)))
        T_ = teile.setdefault((band, sek), dict(p=[], c=[])); df = lin(luftbild(q.centroid.x, q.centroid.y) * .9)
        y1 = traufe - BEZUG - .3; spitze = [q.centroid.x, first - BEZUG, q.centroid.y]
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]; p3 = [[a_[0], y1, a_[1]], [b_[0], y1, b_[1]], spitze]
            n_ = np.cross(np.subtract(p3[1], p3[0]), np.subtract(p3[2], p3[0])); m_ = np.mean(p3, 0)
            if n_[0] * (m_[0] - q.centroid.x) + n_[2] * (m_[2] - q.centroid.y) < 0: p3 = [p3[0], p3[2], p3[1]]
            T_['p'] += p3; T_['c'] += [df] * 3
    out = []
    for (band, sek), T_ in sorted(teile.items()):
        p = np.array(T_['p'], np.float64); p[:, 1] -= kr(p[:, 0], p[:, 2]); c = (np.array(T_['c']) * 255 + .5).clip(0, 255).astype(np.uint8)
        f = np.arange(len(p)).reshape(-1, 3); fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); fl = np.linalg.norm(fn, axis=1)
        ok = fl > 1e-6; f = f[ok]; fn = fn[ok] / fl[ok, None]; n = np.zeros_like(p); n[f.ravel()] = np.repeat(fn, 3, 0)
        key = np.concatenate([np.round(p * 20).astype(np.int64), np.round(n * 127).astype(np.int64), c.astype(np.int64)], 1)
        u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        out.append(dict(name=f'skyline_{band}_{sek}', p=p[first].astype(np.float32), f=inv.ravel()[f], n=n[first], farbe=c[first],
                        extras=dict(art='skyline', band_km=[[6, 8], [8, 10.5], [10.5, 15]][band]), material='skyline'))
    return out

tol, mf = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (3.92, 390.0)   # Vorgabe = ausgelieferter Stand (82.751 Dreiecke)
for versuch in range(8):
    teile = netz(bauen(tol, mf)); n = sum(len(t['f']) for t in teile)
    print(f'Toleranz {tol:.2f} Mindestfläche {mf:.0f}: {n} Dreiecke', flush=True)
    if n <= ZIEL: break
    tol *= 1.35; mf *= 1.5

# ---------------------------------------------------------------- ferner Boden 6-20 km
# Höhenmodell auf 200-m-Gitter: LoD2-Bodenhöhe (Median je Feld) im Sektor, sonst DOM-Fläche (wo vorhanden), sonst aufgefüllt
G = 205; S2 = 200.0; X2 = -20500.0
summe = np.zeros((G, G)); zahl = np.zeros((G, G))
bp = np.array(bodenpunkte); ix = ((bp[:, 0] - X2) // S2).astype(int); iz = ((bp[:, 1] - X2) // S2).astype(int); ok = (ix >= 0) & (ix < G) & (iz >= 0) & (iz < G)
np.add.at(summe, (iz[ok], ix[ok]), bp[ok, 2]); np.add.at(zahl, (iz[ok], ix[ok]), 1)
H = np.load('zwischen/flaeche.npz'); FH = H['H']; FX0 = float(H['x0']); FS = float(H['s'])
gx = X2 + S2 * (np.arange(G) + .5); GXX, GZZ = np.meshgrid(gx, gx)
DOM_X = (-6600, 7400); DOM_Z = (-6250, 7750)                      # Abdeckung der geladenen DOM-Kacheln
inDom = (GXX > DOM_X[0] + 200) & (GXX < DOM_X[1] - 200) & (GZZ > DOM_Z[0] + 200) & (GZZ < DOM_Z[1] - 200)
domh = ndimage.map_coordinates(FH, [(GZZ - FX0) / FS, (GXX - FX0) / FS], order=1, mode='nearest')
sekt = np.vectorize(lambda x, z: im_sektor(x, z))(GXX, GZZ)
wert = np.full((G, G), np.nan); lod = zahl > 3
wert[lod & sekt] = (summe / np.maximum(zahl, 1))[lod & sekt]
wert[np.isnan(wert) & inDom] = domh[np.isnan(wert) & inDom]
w = (~np.isnan(wert)).astype(float); v = np.nan_to_num(wert)
fuell = ndimage.gaussian_filter(v, 6) / np.maximum(ndimage.gaussian_filter(w, 6), 1e-6)
fuell[ndimage.gaussian_filter(w, 6) < .02] = 38.0
wert = np.where(np.isnan(wert), fuell, wert); wert = ndimage.gaussian_filter(wert, .7)
def bodenhoehe(x, z):
    return ndimage.map_coordinates(wert, [(np.asarray(z) - X2) / S2 - .5, (np.asarray(x) - X2) / S2 - .5], order=1, mode='nearest')
def umland_rand(x, z):     # dieselbe Fläche wie umland.glb am Kreis
    return ndimage.map_coordinates(FH, [(np.asarray(z) - FX0) / FS, (np.asarray(x) - FX0) / FS], order=1, mode='nearest')
NW, K = 360, 24
radien = KREIS * (20000 / KREIS) ** (np.arange(K + 1) / K)
wink = np.radians(np.arange(NW) * 360 / NW)
PX = np.sin(wink)[None, :] * radien[:, None]; PZ = -np.cos(wink)[None, :] * radien[:, None]
PH = bodenhoehe(PX, PZ)
# innerster Ring: genau wie die Umlandkante; Übergang über die ersten 3 Ringe
rand = umland_rand(PX[0], PZ[0])
for k, a in enumerate((1.0, .66, .33)): PH[k] = a * rand + (1 - a) * PH[k] if k else rand
PY = PH - BEZUG - kr(PX, PZ)
teile_b = []
LWg = ndimage.gaussian_filter(LW, (80.0 / (40960.0 / LW.shape[0]),) * 2 + (0,))
for s8 in range(8):
    p = []; f = []; idx = {}
    def ecke(k, j, unten=0.0):
        key = (k, j % NW, unten)
        if key not in idx: idx[key] = len(p); p.append([PX[k, j % NW], PY[k, j % NW] - unten, PZ[k, j % NW]])
        return idx[key]
    for j in range(s8 * 45, s8 * 45 + 45):
        for k in range(K):
            a, b, c, d = ecke(k, j), ecke(k, j + 1), ecke(k + 1, j + 1), ecke(k + 1, j)
            f += [[a, c, b], [a, d, c]]
        a, b, a2, b2 = ecke(0, j), ecke(0, j + 1), ecke(0, j, 30.0), ecke(0, j + 1, 30.0)
        f += [[a, b, b2], [a, b2, a2]]
    p = np.array(p, np.float32); f = np.array(f)
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    oben = np.abs(fn[:, 1]) > .5 * np.linalg.norm(fn, axis=1)
    flip = (oben & (fn[:, 1] < 0)) | (~oben & ((fn[:, 0] * -p[f[:, 0], 0] + fn[:, 2] * -p[f[:, 0], 2]) < 0))
    f[flip] = f[flip][:, [0, 2, 1]]
    # Farbe je Ecke aus dem weit-Bild (80 m geglättet), damit der ferne Boden auch ohne Textur stimmt (Spielcode nimmt COLOR_0)
    sb = 40960.0 / LWg.shape[0]; bi = np.clip(((p[:, 2] + 20480) / sb).astype(int), 0, LWg.shape[0] - 1); bj = np.clip(((p[:, 0] + 20480) / sb).astype(int), 0, LWg.shape[1] - 1)
    farbe = (lin(LWg[bi, bj]) * 255 + .5).clip(0, 255).astype(np.uint8)
    teile_b.append(dict(name=f'boden_fern_{s8}', p=p, f=f, uv=p[:, [0, 2]], farbe=farbe, extras=dict(boden='weit'), material='boden_fern'))
alle = teile + teile_b
groesse = fern_glb.schreiben('aus/skyline.glb', alle, dict(quelle='LoD2 Berlin (dl-de/zero-2-0), DOM1, TrueDOP 2025', kruemmung_k=KR))
nsk = sum(len(t['f']) for t in teile); nbo = sum(len(t['f']) for t in teile_b)
print('skyline.glb', round(groesse / 1e6, 2), 'MB; Gebäude', nsk, 'Dreiecke in', len(teile), 'Meshes; Boden', nbo, 'Dreiecke', flush=True)
print('min. Abstand zur Mitte', round(min(float(np.hypot(t['p'][:, 0], t['p'][:, 2]).min()) for t in alle), 1), flush=True)
json.dump(dict(gebaeude=nsk, boden=nbo, meshes={t['name']: int(len(t['f'])) for t in alle}), open('zwischen/skyline_stat.json', 'w'), indent=1)
np.save('zwischen/boden_fern_hoehe.npy', wert)
print('FERTIG', flush=True)
