# Baustein Anlagen, Prüfung: Bild gegen Aufprall mit Strahlen (Blender-BVH, ohne Browser).
# Liest assets/duisburg/anlagen/anlagen.glb (Netze *_nah, so wie gezeichnet) und kollision.json (Prismen) und schießt Strahlen:
#   A. wie test/duisburg.cjs „aufprall_anlagen“: je Teil 3 Höhen × 16 Richtungen × 3 Neigungen von außen auf die Mitte,
#   B. Drohnenblicke: zufällige freie Punkte im Werk (2–45 m über Grund), zufällige flache Richtungen, 40 m weit.
# Je Strahl: erster Treffer im Bild (dm) und im Aufprall (dp). gleich: |dp − dm| < 0,5 m. Loch: Bild getroffen, Aufprall erst 0,5 m dahinter
# oder gar nicht. Unsichtbare Wand: Aufprall mehr als 0,3 m vor dem Bild, und auch ein Rohr von 0,2 m um den Strahl trifft bis 0,3 m
# hinter dem Aufprall kein Bild. Dazu Durchflüge (anlagen.json) mit 0,455 m Abstand und Landeplätze (Fläche da, 3,2 m frei darüber).
# Aufruf: Blender -b -P blender_pruefen.py -- <anlagen-ordner> <dgm-gelaende.npz (y, x0, z0, s)> [ergebnis.json]
import sys, os, json, math, struct
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
ordner, gel_pfad = a[0], a[1]
ziel = a[2] if len(a) > 2 else None
rng = np.random.default_rng(11)

# ---- GLB lesen (nur Netze der Stufe nah), Spielkoordinaten
roh = open(os.path.join(ordner, 'anlagen.glb'), 'rb').read()
n_json = struct.unpack('<I', roh[12:16])[0]
g = json.loads(roh[20:20 + n_json]); binaer = roh[20 + n_json + 8:]
TYP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
ANZ = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def accessor(i):
    ac = g['accessors'][i]; bv = g['bufferViews'][ac['bufferView']]
    dt = np.dtype(TYP[ac['componentType']]); k = ANZ[ac['type']]
    off = bv.get('byteOffset', 0) + ac.get('byteOffset', 0); st = bv.get('byteStride', 0)
    if st and st != dt.itemsize * k:
        a_ = np.frombuffer(binaer, np.uint8, count=st * ac['count'], offset=off).reshape(ac['count'], st)[:, :dt.itemsize * k]
        return np.ascontiguousarray(a_).view(dt).reshape(ac['count'], k)
    return np.frombuffer(binaer, dt, count=ac['count'] * k, offset=off).reshape(ac['count'], k)


teile = {}
V_all, F_all, off = [], [], 0
for me in g['meshes']:
    if not me['name'].endswith('_nah') and '_nah' not in me['name']: continue
    teil = me['name'].rsplit('_nah', 1)[0]
    for pr in me['primitives']:
        V = accessor(pr['attributes']['POSITION']).astype(np.float64); I = accessor(pr['indices']).reshape(-1, 3).astype(np.int64)
        V_all.append(V); F_all.append(I + off); off += len(V)
        b = teile.setdefault(teil, [np.full(3, 1e9), np.full(3, -1e9)]); b[0] = np.minimum(b[0], V.min(0)); b[1] = np.maximum(b[1], V.max(0))
V_all = np.concatenate(V_all); F_all = np.concatenate(F_all)
bild = BVHTree.FromPolygons(V_all.tolist(), F_all.tolist(), all_triangles=True)
print('Bild: Dreiecke', len(F_all), 'Teile', len(teile), flush=True)

# ---- Prismen als Dreiecke
K = json.load(open(os.path.join(ordner, 'kollision.json')))
PV, PF = [], []
for e in K:
    um, y0, y1 = e[0], e[1], e[2]; n = len(um); b0 = len(PV)
    for x, z in um: PV.append((x, y0, z))
    for x, z in um: PV.append((x, y1, z))
    for i in range(1, n - 1): PF.append((b0, b0 + i + 1, b0 + i)); PF.append((b0 + n, b0 + n + i, b0 + n + i + 1))
    for i in range(n):
        j = (i + 1) % n; PF.append((b0 + i, b0 + j, b0 + n + j)); PF.append((b0 + i, b0 + n + j, b0 + n + i))
auf = BVHTree.FromPolygons(PV, PF, all_triangles=True)


def aufgeblasen(r):
    """Prismen um r vergrößert (Kanten nach außen versetzt, oben und unten r): Ersatz für die Kugel mit Drohnenradius im Spiel."""
    V_, F_ = [], []
    for e in K:
        um = np.array(e[0], float); n = len(um)
        fl = .5 * np.sum(um[:, 0] * np.roll(um[:, 1], -1) - np.roll(um[:, 0], -1) * um[:, 1]); sg = 1.0 if fl > 0 else -1.0
        kante = np.roll(um, -1, 0) - um; ln = np.linalg.norm(kante, axis=1, keepdims=True); kante = kante / np.maximum(ln, 1e-9)
        nor = sg * np.stack([kante[:, 1], -kante[:, 0]], 1)             # nach außen
        neu = []
        for i in range(n):
            n1, n2 = nor[i - 1], nor[i]; m_ = n1 + n2; c_ = max(float(np.dot(m_, n1)), 1e-3)
            neu.append(um[i] + m_ * r / c_)
        b0 = len(V_)
        for x, z in neu: V_.append((x, e[1] - r, z))
        for x, z in neu: V_.append((x, e[2] + r, z))
        for i in range(1, n - 1): F_.append((b0, b0 + i + 1, b0 + i)); F_.append((b0 + n, b0 + n + i, b0 + n + i + 1))
        for i in range(n):
            j = (i + 1) % n; F_.append((b0 + i, b0 + j, b0 + n + j)); F_.append((b0 + i, b0 + n + j, b0 + n + i))
    return BVHTree.FromPolygons(V_, F_, all_triangles=True)


auf_r = aufgeblasen(.155)
Q = np.array([[min(p[0] for p in e[0]), max(p[0] for p in e[0]), min(p[1] for p in e[0]), max(p[1] for p in e[0]), e[1], e[2]] for e in K])
print('Aufprall: Prismen', len(K), flush=True)
from collections import defaultdict
raster = defaultdict(list)
for n_, (x0, x1, z0, z1, y0, y1) in enumerate(Q):
    for i in range(int(x0 // 4), int(x1 // 4) + 1):
        for j in range(int(z0 // 4), int(z1 // 4) + 1): raster[(i, j)].append(n_)


def nah_prisma(x, y, z, r):
    """Abstand ≤ r zu einem Prisma (oder drin)?"""
    for i in range(int((x - r) // 4), int((x + r) // 4) + 1):
        for j in range(int((z - r) // 4), int((z + r) // 4) + 1):
            for n_ in raster.get((i, j), ()):
                x0, x1, z0, z1, y0, y1 = Q[n_]
                if y0 - r < y < y1 + r:
                    dx = max(x0 - x, 0, x - x1); dz = max(z0 - z, 0, z - z1)
                    if dx * dx + dz * dz <= r * r: return True
    return False


q = np.load(gel_pfad); GY = q['y']; gx0, gz0, gs = float(q['x0']), float(q['z0']), float(q['s'])


def gel(x, z):
    i = min(max(int(round((z - gz0) / gs)), 0), GY.shape[0] - 1); j = min(max(int(round((x - gx0) / gs)), 0), GY.shape[1] - 1)
    return float(GY[i, j])


LETZTE_NORMALE = [0.0]


def treffer(baum, o, d, L):
    loc, nrm, idx, dist = baum.ray_cast(Vector(o), Vector(d), L)
    if idx is not None and baum is auf: LETZTE_NORMALE[0] = abs(nrm[1])
    return dist if idx is not None else None


SPIEL = []      # Wertung wie test/duisburg.cjs: je Strahl Abstand Drohnenmitte – nächstes Dreieck, wenn der Aufprall (Radius 0,155) 0,3 m vor dem Netz liegt


def strahl(o, d, L):
    dm = treffer(bild, o, d, L); fd = treffer(auf_r, o, d, L); dp = treffer(auf, o, d, L); waag = LETZTE_NORMALE[0] > .9
    ab = None
    if fd is not None and (dm is None or fd < dm - .3):
        loc, nrm, idx, dist = bild.find_nearest(Vector(np.array(o) + np.array(d) * fd), 1.5)
        ab = min(dist, 9.99) if idx is not None else 9.99
    SPIEL[-1].append(ab)
    if dm is None and dp is None: return 'ohne', None
    if dm is not None and (dp is None or dp > dm + .5): return 'loch', None if dp is None else dp - dm
    if dp is not None and (dm is None or dp < dm - .3):
        d_ = np.array(d); q1 = np.cross(d_, [0, 1, 0] if abs(d_[1]) < .9 else [1, 0, 0]); q1 /= np.linalg.norm(q1); q2 = np.cross(d_, q1)
        for k in range(8):
            w = k * math.pi / 4; o2 = np.array(o) + q1 * math.cos(w) * .2 + q2 * math.sin(w) * .2
            t = treffer(bild, o2, d, L)
            if t is not None and t < dp + .3: return 'gleich', dp - (dm if dm is not None else t)
        hit = np.array(o) + np.array(d) * dp
        loc, nrm, idx, dist = bild.find_nearest(Vector(hit), 5.0)
        WAND.append((dist if idx is not None else 9.9, dp, dm if dm is not None else -1, *hit, 1.0 if waag else 0.0))
        return 'wand', None if dm is None else dp - dm
    return 'gleich', dp - dm


WAND = []


def zaehlen(liste, spiel):
    z = defaultdict(int); diffs = []
    vl = np.array([v for v in spiel if v is not None]) if any(v is not None for v in spiel) else np.zeros(0)
    for art, df in liste:
        z[art] += 1
        if art == 'gleich' and df is not None: diffs.append(abs(df))
    n = sum(v for k, v in z.items() if k != 'ohne')
    d = np.array(diffs) if diffs else np.zeros(1)
    return {'strahlen': n, 'gleich': z['gleich'], 'loch': z['loch'], 'wand': z['wand'], 'loch_prozent': round(100 * z['loch'] / max(n, 1), 2),
            'wand_prozent': round(100 * z['wand'] / max(n, 1), 2), 'abstand_p50_m': round(float(np.percentile(d, 50)), 3), 'abstand_p95_m': round(float(np.percentile(d, 95)), 3),
            'spielwertung': {'strahlen': len(spiel), 'wand': int((vl > .505).sum()), 'wand_prozent': round(100 * float((vl > .505).sum()) / max(len(spiel), 1), 2),
                             'vorlauf_n': int(len(vl)), 'vorlauf_q50': round(float(np.percentile(vl, 50)), 2) if len(vl) else None,
                             'vorlauf_q90': round(float(np.percentile(vl, 90)), 2) if len(vl) else None, 'ueber_1m': int((vl > 1).sum())}}


# ---- A: von außen auf jedes Teil (wie test/duisburg.cjs)
A = []; SPIEL.append([])
for name, (mn, mx) in teile.items():
    c = (mn + mx) / 2; gr = mx - mn; R = math.hypot(gr[0], gr[2]) / 2 + 8
    for hf in (.15, .4, .7):
        for az in np.arange(0, 360, 22.5):
            for el in (-12, 0, 12):
                al, e_ = math.radians(az), math.radians(el); y = mn[1] + gr[1] * hf
                o = np.array([c[0] + math.sin(al) * R, y - math.sin(e_) * R, c[2] - math.cos(al) * R]); zz = np.array([c[0], y, c[2]])
                d = zz - o; L = float(np.linalg.norm(d)); d /= L
                if o[1] < gel(o[0], o[2]) + 1 or nah_prisma(*o, .3): continue
                A.append(strahl(o, d, L))
# ---- B: Drohnenblicke im Werk
B = []; SPIEL.append([])
versuch = 0
while len(B) < 6000 and versuch < 60000:
    versuch += 1
    x, z = rng.uniform(-250, 300), rng.uniform(-330, 180); h = rng.uniform(2, 45); y = gel(x, z) + h
    if nah_prisma(x, y, z, .5): continue
    w = rng.uniform(0, 2 * math.pi); e_ = rng.uniform(-.35, .35)
    d = np.array([math.cos(e_) * math.sin(w), math.sin(e_), -math.cos(e_) * math.cos(w)])
    B.append(strahl(np.array([x, y, z]), d, 40.0))
erg = {'teile_von_aussen': zaehlen(A, SPIEL[0]), 'drohnenblicke': zaehlen(B, SPIEL[1])}

# ---- Durchflüge und Landeplätze
plan = json.load(open(os.path.join(ordner, 'anlagen.json')))
erg['durchfluege'] = []
for dfl in plan.get('durchfluege', []):
    v, b_ = np.array(dfl['von']), np.array(dfl['bis']); L = float(np.linalg.norm(b_ - v)); zu = None; boden = 0; unter = 0
    for s in np.arange(0, L + 1e-6, .1):
        p = v + (b_ - v) * s / L
        if zu is None and nah_prisma(*p, .455): zu = round(float(s), 1)
        if p[1] - gel(p[0], p[2]) < .5: boden += 1
        if treffer(auf, p, (0, 1, 0), 15) is not None: unter += 1
    erg['durchfluege'].append({'name': dfl['name'], 'laenge_m': round(L, 1), 'frei_mit_0_455_m': zu is None, 'erster_treffer_bei_m': zu, 'proben_am_boden': boden, 'proben_unter_anlage': unter})
erg['landeplaetze'] = []


def drin(um, x, z):
    """Punkt im Vieleck (Gerade-ungerade-Regel)."""
    c = False; n = len(um)
    for i in range(n):
        x1, z1 = um[i]; x2, z2 = um[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1): c = not c
    return c


for lp in plan.get('landeplaetze', []):
    x, y, z = lp['x'], lp['y'], lp['z']
    fl_liste = [(e[0], e[2]) for e in K if len(e) > 4 and e[4] is True] + [(e[0], e[1]) for e in (json.load(open(os.path.join(ordner, 'flaechen.json'))) if os.path.exists(os.path.join(ordner, 'flaechen.json')) else [])]
    flaeche = any(abs(oy - y) < .15 and drin(um, x, z) for um, oy in fl_liste)
    frei = all(not nah_prisma(x, y + .35 + h, z, .3) for h in (0, .8, 1.6, 2.4, 3.2))
    erg['landeplaetze'].append({'name': lp['name'], 'flaeche_da': flaeche, 'frei_darueber': frei})
erg['prismen'] = len(K); erg['dreiecke_nah'] = int(len(F_all))
if WAND:
    W = np.array(WAND)
    erg['wand_auf_ober_oder_unterseite'] = round(float(W[:, 6].mean()), 3)
    erg['wand_abstand_zum_bild_m'] = {'p25': round(float(np.percentile(W[:, 0], 25)), 2), 'p50': round(float(np.percentile(W[:, 0], 50)), 2), 'p75': round(float(np.percentile(W[:, 0], 75)), 2), 'p90': round(float(np.percentile(W[:, 0], 90)), 2)}
    np.save(os.path.join(os.path.dirname(os.path.abspath(ziel or 'x')), 'wand_beispiele.npy'), W)
print(json.dumps(erg, ensure_ascii=False, indent=1))
if ziel: json.dump(erg, open(ziel, 'w'), ensure_ascii=False, indent=1)
