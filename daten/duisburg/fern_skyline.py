# Fernsicht Duisburg-Nord, Schritt 6: skyline.glb (Hintergrund-Durchgang, alles ausserhalb des 6-km-Kreises um x 0, z 0),
# nach daten/teufelsberg/fern_skyline.py, aber rundum (Ruhrgebiet und Niederrhein liegen in allen Richtungen).
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_skyline.py [ziel_dreiecke]
# - skyline_<sektor> (45 Grad, ein Zeichenaufruf je Sektor): LoD2-Bauten 6-20 km (Geobasis NRW, Teile ab 6 m, fern_laden.py/fern_lod2.py):
#   Wahrzeichen (Bauten ueber 40 m: Kamine, Kuehltuerme, Hochoefen in Huckingen und Walsum, Gasometer Oberhausen, Hochhaeuser)
#   einzeln als Prisma bis zur Traufe bzw. bei schlanken Bauten bis zum First; Bloecke mit Traufe ab 12 m (bis 13 km) bzw. grosse Hallen
#   ab 10 m (bis 20 km) je 200-m-Feld und 3-m-Traufstufe vereinigt, Hoefe zu, vereinfacht; abgewandte Waende weg.
#   Windraeder (LoD2 51002_1220) mit Turm und drei Blaettern. Farbe je Ecke (COLOR_0): Waende Putz/Klinker bzw. Blech/Beton, Daecher aus dem Luftbild.
# - bruecken_fern: Rheinbruecken und andere lange Bruecken (OSM, ODbL; Fahrbahn als flacher Balken, Hoehe erfunden: Ufer + 2 m).
# - boden_fern_<sektor>: ferner Boden 6-20 km als Polarnetz (1 Grad, 24 Ringe), Hoehe aus dem DGM1 (Mittel je 25 m, fern_laden.py),
#   innerster Ring genau wie die Umlandkante (zwischen/flaeche.npz), Randstreifen 30 m nach unten am Kreis; Farbe je Ecke aus weit.jpg.
# Erdkruemmung wie umland.glb. Ausgang: aus/skyline.glb, zwischen/skyline_stat.json
import os, sys, math, pickle, json, zlib, glob, re
import numpy as np
from scipy import ndimage
import shapely
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_glb

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.chdir(W)
ROH = os.path.expanduser('~/drift/roh/duisburg/umland/roh/')
E0, N0, BEZUG = 345860.0, 5705560.0, 26.8; KR = 0.87 / (2 * 6371000.0); KREIS = 6000.0; AUSSEN = 20000.0
ZIEL = int(sys.argv[1]) if len(sys.argv) > 1 else 90000
Image.MAX_IMAGE_PIXELS = None
LW = np.asarray(Image.open('aus/weit.jpg'), np.float32) / 255
def luftbild(x, z):
    s = 40960.0 / LW.shape[0]; i = int((z + 20480) / s); j = int((x + 20480) / s); i = min(max(i, 1), LW.shape[0] - 2); j = min(max(j, 1), LW.shape[1] - 2)
    return LW[i - 1:i + 2, j - 1:j + 2].reshape(-1, 3).mean(0)
lin = lambda c: np.clip(np.asarray(c, np.float32), 0, 1) ** 2.2
kr = lambda x, z: (np.asarray(x) ** 2 + np.asarray(z) ** 2) * KR
WANDTON = .72
PUTZ = [(.80, .76, .68), (.72, .70, .66), (.78, .72, .62), (.66, .66, .65), (.86, .84, .79)]
KLINKER = [(.56, .34, .26), (.50, .32, .26), (.60, .40, .31)]
INDU = [(.62, .63, .64), (.52, .55, .58), (.70, .70, .68), (.46, .44, .42), (.58, .45, .36), (.40, .42, .45)]

A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
gruppen = {}; einzeln = []; windraeder = []; n_teile = 0
hoch = {}
for t in A: hoch[t['b']] = max(hoch.get(t['b'], 0), t['first'] - t['boden'])
for t in A:
    x, z = t['e'] - E0, N0 - t['n']; d = math.hypot(x, z)
    if d < KREIS - 50 or d > AUSSEN - 100 or not t['grund']: continue
    f = t['func'] or ''; h = t['traufe'] - t['boden']; hf = t['first'] - t['boden']
    if f.endswith('1251') or f.startswith('53001'): continue                          # Freileitungsmasten, Bruecken (siehe OSM)
    if f.endswith('1220'):
        if hf > 60: windraeder.append((x, z, t['boden'], hf, t['b']))
        continue
    ind = f[-4:][:1] == '2' or f[:5] in ('51002', '51003', '51006', '51009')
    for g in t['grund']:
        if len(g) < 3: continue
        c = np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)
        if np.hypot(c[:, 0], c[:, 1]).min() < KREIS + 3: continue
        q = Polygon(c).buffer(0)
        if q.is_empty or q.area < 10: continue
        if hoch[t['b']] >= 40 and hf >= 25:
            schlank = q.area < 1200 and hf > 1.5 * math.sqrt(q.area)
            einzeln.append((q, t['first'] if schlank or hf - h < 6 else t['traufe'], t['boden'], t['b'], ind)); n_teile += 1; continue
        if h < 4: continue
        if not ((h >= 12 and d < 13000) or (h >= 9 and q.area >= 1500 and d < 11000) or (h >= 10 and q.area >= 3000) or (h >= 18)): continue
        key = (int((x + 30000) // 200), int((z + 30000) // 200), int(t['traufe'] // 3), ind)
        gruppen.setdefault(key, []).append((q, t['traufe'], t['boden'], t['b'])); n_teile += 1
del A
print('Gruppen', len(gruppen), 'Teile', n_teile, 'Wahrzeichen-Teile', len(einzeln), 'Windraeder', len(windraeder), flush=True)


def bauen(tol, mf):
    prismen = []
    for (fx, fz, stufe, ind), liste in gruppen.items():
        U = unary_union([q.buffer(.6) for q, *_ in liste]).buffer(-.6)
        fl = sum(q.area for q, *_ in liste); traufe = sum(q.area * t for q, t, *_ in liste) / fl; boden = min(b for *_, b, _ in liste)
        for q in getattr(U, 'geoms', [U]):
            if q.geom_type != 'Polygon': continue
            d = math.hypot(q.centroid.x, q.centroid.y)
            if q.area < mf * (d / 6000) ** 2 and traufe - boden < 30: continue
            q = Polygon(q.exterior).simplify(tol * (1 + (d - 6000) / 3000), preserve_topology=True)
            if q.is_empty or q.geom_type != 'Polygon' or q.area < 10: continue
            prismen.append((q, traufe, boden, liste[0][3], ind))
    for q, top, boden, bid, ind in einzeln:
        d = math.hypot(q.centroid.x, q.centroid.y)
        q = Polygon(q.exterior).simplify(min(tol, 1.5) * (1 + (d - 6000) / 6000), preserve_topology=True)
        if not q.is_empty and q.geom_type == 'Polygon' and q.area >= 4: prismen.append((q, top, boden, bid, ind))
    return prismen


def sek_band(x, z):
    """je Sektor (45 Grad) ein Netz = ein Zeichenaufruf im Hintergrund"""
    az = (math.degrees(math.atan2(x, -z)) + 360) % 360
    return 0, int(az // 45)


def netz(prismen):
    teile = {}
    for q, traufe, boden, bid, ind in prismen:
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        T_ = teile.setdefault(sek_band(q.centroid.x, q.centroid.y), dict(p=[], c=[]))
        y0 = boden - BEZUG - 2.0; y1 = traufe - BEZUG; h_ = zlib.crc32(bid.encode())
        wf = lin(np.array(INDU[h_ % len(INDU)] if ind else (KLINKER[h_ % len(KLINKER)] if h_ % 100 < 35 else PUTZ[h_ % len(PUTZ)])) * WANDTON)
        df = lin(luftbild(q.centroid.x, q.centroid.y) * 1.03)
        vx, vz = -q.centroid.x, -q.centroid.y; vl = math.hypot(vx, vz); vx /= vl; vz /= vl
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]; dx, dz = b_[0] - a_[0], b_[1] - a_[1]; l = math.hypot(dx, dz)
            if l < .3 or (-dz * vx + dx * vz) / l < -0.2: continue                     # Wand zeigt von der Karte weg
            T_['p'] += [[a_[0], y0, a_[1]], [b_[0], y0, b_[1]], [b_[0], y1, b_[1]], [a_[0], y0, a_[1]], [b_[0], y1, b_[1]], [a_[0], y1, a_[1]]]; T_['c'] += [wf] * 6
        try: tri = shapely.constrained_delaunay_triangles(Polygon(c))
        except Exception: continue
        for t in getattr(tri, 'geoms', []):
            k = np.array(t.exterior.coords)[:3]; p3 = [[k[j, 0], y1, k[j, 1]] for j in range(3)]
            n_y = (p3[1][2] - p3[0][2]) * (p3[2][0] - p3[0][0]) - (p3[1][0] - p3[0][0]) * (p3[2][2] - p3[0][2])
            if n_y < 0: p3 = [p3[0], p3[2], p3[1]]
            T_['p'] += p3; T_['c'] += [df] * 3
    # Windraeder: Turm (Vierkant), Gondel, drei Blaetter (Rotor blickt nach Suedwest)
    weiss = lin((.84, .85, .86))
    for x, z, boden, h, bid in windraeder:
        T_ = teile.setdefault(sek_band(x, z), dict(p=[], c=[])); rr = max(20.0, min(60.0, h * .38)); nabe = h - rr; y0 = boden - BEZUG - 1
        sw = math.radians(225.0); fx, fz = math.sin(sw), -math.cos(sw); qx, qz = fz, -fx
        def stab(a, b, w):
            a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; d /= np.linalg.norm(d)
            u = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(d, u)
            e = [a + (su * u + sv * v) * w / 2 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [b + (su * u + sv * v) * w / 2 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for i0, i1, i2 in ((0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)):
                p3 = [e[i0], e[i1], e[i2]]; n_ = np.cross(p3[1] - p3[0], p3[2] - p3[0]); m_ = np.mean(p3, 0) - (a + b) / 2
                if n_ @ (m_ - (m_ @ d) * d) < 0: p3 = [p3[0], p3[2], p3[1]]
                T_['p'] += [list(p) for p in p3]; T_['c'] += [weiss] * 3
        stab([x, y0, z], [x, y0 + nabe, z], 4.0)
        a0 = zlib.crc32(bid.encode()) % 120
        for k in range(3):
            a_ = math.radians(90 + 120 * k + a0)
            stab([x + fx * 6, y0 + nabe, z + fz * 6], [x + fx * 6 + qx * rr * math.cos(a_), y0 + nabe + rr * math.sin(a_), z + fz * 6 + qz * rr * math.cos(a_)], 2.4)
    out = []
    for (band, sek), T_ in sorted(teile.items()):
        p = np.array(T_['p'], np.float64); p[:, 1] -= kr(p[:, 0], p[:, 2]); c = (np.array(T_['c']) * 255 + .5).clip(0, 255).astype(np.uint8)
        f = np.arange(len(p)).reshape(-1, 3); fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); fl = np.linalg.norm(fn, axis=1)
        ok = fl > 1e-6; f = f[ok]; fn = fn[ok] / fl[ok, None]; n = np.zeros_like(p); n[f.ravel()] = np.repeat(fn, 3, 0)
        key = np.concatenate([np.round(p * 20).astype(np.int64), np.round(n * 127).astype(np.int64), c.astype(np.int64)], 1)
        u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        out.append(dict(name=f'skyline_{sek}', p=p[first].astype(np.float32), f=inv.ravel()[f], n=n[first], farbe=c[first],
                        extras=dict(art='skyline', sektor=sek), material='skyline'))
    return out


tol, mf = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (1.8, 120.0)
for versuch in range(10):
    teile = netz(bauen(tol, mf)); n = sum(len(t['f']) for t in teile)
    print(f'Toleranz {tol:.2f} Mindestflaeche {mf:.0f}: {n} Dreiecke', flush=True)
    if n <= ZIEL: break
    tol *= 1.3; mf *= 1.5

# ---------------------------------------------------------------- ferner Boden 6-20 km aus dem DGM (Mittel je 25 m)
GE0, GN1, GS = 324000.0, 5728000.0, 25.0; GW = int((368000 - GE0) / GS); GH = int((GN1 - 5683000) / GS)
D25 = np.full((GH, GW), np.nan, np.float32)
for f in glob.glob(ROH + 'fern_dgm/dgm25_*.npy'):
    m = re.search(r'dgm25_(\d+)_(\d+)', f); e, n_ = int(m.group(1)), int(m.group(2))
    c0 = int((e * 1000 - GE0) / GS); r0 = int((GN1 - (n_ + 1) * 1000) / GS)
    if 0 <= c0 <= GW - 40 and 0 <= r0 <= GH - 40: D25[r0:r0 + 40, c0:c0 + 40] = np.load(f)
H = np.load('zwischen/flaeche.npz'); FH = H['H']; FX0 = float(H['x0']); FS = float(H['s'])
# Luecken (kein DGM, z. B. Wasser ohne Punkte) aus der Umgebung; innen (bis 6 km) aus der Umlandflaeche
gx = GE0 + GS * (np.arange(GW) + .5) - E0; gz = N0 - (GN1 - GS * (np.arange(GH) + .5)); GXX, GZZ = np.meshgrid(gx, gz)
innen = np.hypot(GXX, GZZ) < KREIS + 200
D25[innen & np.isnan(D25)] = ndimage.map_coordinates(FH, [(GZZ[innen & np.isnan(D25)] - FX0) / FS, (GXX[innen & np.isnan(D25)] - FX0) / FS], order=1, mode='nearest')
leer = np.isnan(D25); print('DGM25 Mosaik', D25.shape, 'leer', round(float(leer.mean()), 3), flush=True)
if leer.any(): D25 = D25[tuple(ndimage.distance_transform_edt(leer, return_distances=False, return_indices=True))]
D25 = ndimage.gaussian_filter(D25, 1.5)                                              # 25 m -> etwa 60 m glatt (Netz hat 1 Grad / 24 Ringe)
def bodenhoehe(x, z):
    E = np.atleast_1d(np.asarray(x, float)) + E0; N = N0 - np.atleast_1d(np.asarray(z, float))
    r = ndimage.map_coordinates(D25, [((GN1 - N) / GS - .5).ravel(), ((E - GE0) / GS - .5).ravel()], order=1, mode='nearest').reshape(E.shape)
    return r if np.ndim(x) else float(r[0])
def umland_rand(x, z):
    return ndimage.map_coordinates(FH, [(np.asarray(z) - FX0) / FS, (np.asarray(x) - FX0) / FS], order=1, mode='nearest')
NW, K = 360, 24
radien = KREIS * (AUSSEN / KREIS) ** (np.arange(K + 1) / K)
wink = np.radians(np.arange(NW) * 360 / NW)
PX = np.sin(wink)[None, :] * radien[:, None]; PZ = -np.cos(wink)[None, :] * radien[:, None]
PH = bodenhoehe(PX, PZ)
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
    sb = 40960.0 / LWg.shape[0]; bi = np.clip(((p[:, 2] + 20480) / sb).astype(int), 0, LWg.shape[0] - 1); bj = np.clip(((p[:, 0] + 20480) / sb).astype(int), 0, LWg.shape[1] - 1)
    farbe = (lin(LWg[bi, bj]) * 255 + .5).clip(0, 255).astype(np.uint8)
    teile_b.append(dict(name=f'boden_fern_{s8}', p=p, f=f, uv=p[:, [0, 2]], farbe=farbe, extras=dict(boden='weit'), material='boden_fern'))

# ---------------------------------------------------------------- lange Bruecken (OSM) ausserhalb 6 km: Fahrbahn als Balken
from pyproj import Transformer
tr = Transformer.from_crs(4326, 25832, always_xy=True)
J = json.load(open(ROH + 'osm/landmarken.json'))
BREITE = {'motorway': 30, 'trunk': 24, 'primary': 18, 'secondary': 14}
bp = []; bc = []; n_br = 0; grau = lin((.62, .61, .58))
for e in J['elements']:
    t = e.get('tags', {})
    if e['type'] != 'way' or 'geometry' not in e or t.get('bridge') in (None, 'no'): continue
    w = BREITE.get(t.get('highway'), 12 if t.get('railway') == 'rail' else None)
    if w is None: continue
    E, N = tr.transform([g['lon'] for g in e['geometry']], [g['lat'] for g in e['geometry']]); xy = np.c_[np.array(E) - E0, N0 - np.array(N)]
    L = LineString(xy)
    if L.length < 250 or np.hypot(xy[:, 0], xy[:, 1]).min() < KREIS + 30 or np.hypot(xy[:, 0], xy[:, 1]).max() > AUSSEN - 200: continue
    ufer = max(bodenhoehe(xy[0, 0], xy[0, 1]), bodenhoehe(xy[-1, 0], xy[-1, 1])) + 2.0
    q = L.buffer(w / 2, cap_style=2).simplify(2.0)
    for q in getattr(q, 'geoms', [q]):
        c = np.array(q.exterior.coords)[:-1]
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        y0, y1 = ufer - 2.5 - BEZUG, ufer - BEZUG
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]
            bp += [[a_[0], y0, a_[1]], [b_[0], y0, b_[1]], [b_[0], y1, b_[1]], [a_[0], y0, a_[1]], [b_[0], y1, b_[1]], [a_[0], y1, a_[1]]]; bc += [grau] * 6
        for t3 in getattr(shapely.constrained_delaunay_triangles(Polygon(c)), 'geoms', []):
            k3 = np.array(t3.exterior.coords)[:3]; p3 = [[k3[j, 0], y1, k3[j, 1]] for j in range(3)]
            if (p3[1][2] - p3[0][2]) * (p3[2][0] - p3[0][0]) - (p3[1][0] - p3[0][0]) * (p3[2][2] - p3[0][2]) < 0: p3 = [p3[0], p3[2], p3[1]]
            bp += p3; bc += [grau] * 3
    n_br += 1
bruecken = []
if bp:
    p = np.array(bp, np.float64); p[:, 1] -= kr(p[:, 0], p[:, 2]); f = np.arange(len(p)).reshape(-1, 3)
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); fl = np.linalg.norm(fn, axis=1); ok = fl > 1e-6; f = f[ok]
    n = np.zeros_like(p); n[f.ravel()] = np.repeat(fn[ok] / fl[ok, None], 3, 0)
    bruecken.append(dict(name='bruecken_fern', p=p.astype(np.float32), f=f, n=n, farbe=(np.array(bc) * 255 + .5).clip(0, 255).astype(np.uint8), extras=dict(art='bruecken'), material='skyline'))
print('Bruecken (OSM)', n_br, flush=True)

alle = teile + bruecken + teile_b
groesse = fern_glb.schreiben('aus/skyline.glb', alle, dict(quelle='Geobasis NRW: LoD2, DGM1, DOP (dl-de/zero-2-0); Bruecken OpenStreetMap (ODbL)', kruemmung_k=KR))
nsk = sum(len(t['f']) for t in teile); nbo = sum(len(t['f']) for t in teile_b)
print('skyline.glb', round(groesse / 1e6, 2), 'MB; Gebaeude', nsk, 'Dreiecke in', len(teile), 'Meshes; Boden', nbo, 'Dreiecke', flush=True)
print('min. Abstand zur Mitte', round(min(float(np.hypot(t['p'][:, 0], t['p'][:, 2]).min()) for t in alle), 1), flush=True)
json.dump(dict(gebaeude=nsk, boden=nbo, bruecken=n_br, meshes={t['name']: int(len(t['f'])) for t in alle}), open('zwischen/skyline_stat.json', 'w'), indent=1)
print('FERTIG', flush=True)
