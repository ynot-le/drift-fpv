# Fernsicht Teufelsberg, Schritt 5: nah.glb (Hauptdurchgang) - Wahrzeichen und hohe Bauten innerhalb 6 km.
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_nah.py
# - wahrzeichen_funkturm: eigenes Modell nach Maßen (147 m Stahlgitter, Restaurant 55 m, Plattform 124 m, Antenne),
#   nachempfunden, nicht vermessen (siehe QUELLEN, "nicht echt").
# - wahrzeichen_olympiastadion: alle LoD2-Flächen im Umkreis 190 m um die Stadionmitte.
# - wahrzeichen_grunewaldturm: LoD2 kennt nur 17-19 m; Turm nach OSM (Grundriss, Höhe 55 m, Plattform 36 m, Ziegel) nachgebaut.
# - hoch_<sektor>: LoD2-Gebäude mit Teilen > 25 m über Grund außerhalb des Rasters (x/z ±1024), Dächer und Wände aus LoD2,
#   abgewandte Wände weggelassen (vom fliegbaren Gebiet aus nie sichtbar).
# - stadt_<sektor>: übrige Bauten mit Traufe 12-25 m als zusammengelegte Blöcke; dazu (Fassung 2, 23.12.2026) die Siedlungshäuser
#   (Traufe bis 12 m) als einzelne Klötze mit Walm- bzw. Flachdach, Wände hell verputzt oder Klinker, Dach dunkel aus dem Luftbild.
#   Seit das Umland auf dem DGM liegt (fern_umland.py, Fassung 2), stehen alle Häuser hier als Körper.
# - Fensterraster: ein eingebettetes Bild (256 x 256, 2 x 2 Fenster) als baseColorTexture des Materials "nah", Wiederholung in u und v;
#   Wände tragen TEXCOORD_0 = (waagrechte Lage entlang der Wand / 7,2 m, Höhe über dem Gebäudefuß / 6,4 m), Dächer und Wahrzeichen
#   zeigen auf ein weißes Feld (0,02 / 0,02). COLOR_0 (Wand- bzw. Dachfarbe) wird mit dem Bild multipliziert (glTF-Standard).
# Ausgang: aus/nah.glb, zwischen/nah_grundrisse.pkl, kontrolle/nah_fenster.png
import os, sys, math, pickle, json, zlib
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_glb

W = os.path.expanduser('~/drift/teufelsberg/fern/'); os.chdir(W)
E0, N0, BEZUG = 380600.0, 5817750.0, 30.6; KR = 0.87 / (2 * 6371000.0); LOCH = 1024.0; KREIS = 6000.0
FUNKTURM = (383143.5, 5818601.4)
Image.MAX_IMAGE_PIXELS = None
LB = np.asarray(Image.open('aus/umland.jpg'), np.float32) / 255; LW = np.asarray(Image.open('aus/weit.jpg'), np.float32) / 255
def luftbild(x, z):
    """sRGB-Farbe des Luftbilds (Mittel 3 x 3) an Spielkoordinaten"""
    if abs(x) < 4090 and abs(z) < 4090: B, x0, s = LB, -4096, 2.0
    else: B, x0, s = LW, -20480, 40960.0 / LW.shape[0]
    i = int((z - x0) / s); j = int((x - x0) / s); i = min(max(i, 1), B.shape[0] - 2); j = min(max(j, 1), B.shape[1] - 2)
    return B[i - 1:i + 2, j - 1:j + 2].reshape(-1, 3).mean(0)
lin = lambda c: np.clip(np.asarray(c, np.float32), 0, 1) ** 2.2
def spiel(E, N, H):
    x = E - E0; z = N0 - N; return np.stack([x, H - BEZUG - (x * x + z * z) * KR, z], -1)

def dreiecke(ring3, loecher=()):
    """ebenes 3D-Vieleck (mit Löchern) -> Dreiecke (k,3,3) in denselben Koordinaten"""
    a = ring3; n = np.zeros(3)
    for i in range(len(a)):
        p, q = a[i], a[(i + 1) % len(a)]
        n += [(p[1] - q[1]) * (p[2] + q[2]), (p[2] - q[2]) * (p[0] + q[0]), (p[0] - q[0]) * (p[1] + q[1])]
    if np.linalg.norm(n) < 1e-9: return np.zeros((0, 3, 3))
    n /= np.linalg.norm(n); ax = int(np.argmax(np.abs(n))); keep = [k for k in range(3) if k != ax]; d = n @ a.mean(0)
    try:
        poly = Polygon(a[:, keep], [h[:, keep] for h in loecher if len(h) >= 3])
        if not poly.is_valid: poly = poly.buffer(0)
        tri = shapely.constrained_delaunay_triangles(poly)
    except Exception:
        return np.zeros((0, 3, 3))
    out = []
    for t in getattr(tri, 'geoms', []):
        c = np.array(t.exterior.coords)[:3]; p3 = np.zeros((3, 3)); p3[:, keep] = c
        p3[:, ax] = (d - c @ n[keep]) / n[ax]
        if np.cross(p3[1] - p3[0], p3[2] - p3[0]) @ n < 0: p3 = p3[[0, 2, 1]]      # Umlauf wie das LoD2-Vieleck (außen)
        out.append(p3)
    return np.array(out).reshape(-1, 3, 3)
def aussen(tri, mitte):
    """Dreiecke eines konvexen Körpers so drehen, dass die Normale von mitte weg zeigt"""
    tri = np.asarray(tri, float); fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    falsch = ((tri.mean(1) - np.asarray(mitte)) * fn).sum(1) < 0; tri[falsch] = tri[falsch][:, [0, 2, 1]]; return tri

WEISS = (0.02, 0.02)                       # UV auf ein weißes Feld des Fensterbilds (Dächer, Wahrzeichen)
FEN_U, FEN_V = 7.2, 6.4                     # Bildkachel = 2 Fensterachsen à 3,6 m x 2 Geschosse à 3,2 m
def fenster_uv(tri, boden):
    """Wanddreiecke (k,3,3) in Spielkoordinaten -> UV (k,3,2): u entlang der Wand, v = Höhe über dem Gebäudefuß (NHN boden)"""
    tri = np.asarray(tri, float); fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    h = np.hypot(fn[:, 0], fn[:, 2]) + 1e-9; tx = -fn[:, 2] / h; tz = fn[:, 0] / h
    u = (tri[..., 0] * tx[:, None] + tri[..., 2] * tz[:, None]) / FEN_U
    nhn = tri[..., 1] + BEZUG + (tri[..., 0] ** 2 + tri[..., 2] ** 2) * KR
    v = (nhn - np.asarray(boden, float).reshape(-1, 1)) / FEN_V
    return np.stack([u, v], -1)

class Netz:
    def __init__(s): s.p = []; s.c = []; s.uv = []
    def dazu(s, tri, farbe, uv=None):   # tri (k,3,3) Spielkoordinaten, farbe linear RGB, uv (k,3,2) oder weiß
        if len(tri):
            s.p.append(tri.reshape(-1, 3)); s.c.append(np.repeat(np.asarray(farbe, np.float32)[None], len(tri) * 3, 0))
            s.uv.append(np.tile(WEISS, (len(tri) * 3, 1)) if uv is None else np.asarray(uv, np.float32).reshape(-1, 2))
    def teil(s, name, extras=None):
        if not s.p: return None
        p = np.concatenate(s.p).astype(np.float32); c = (np.concatenate(s.c) * 255 + .5).clip(0, 255).astype(np.uint8); uv = np.concatenate(s.uv).astype(np.float32)
        f = np.arange(len(p)).reshape(-1, 3)
        fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); fl = np.linalg.norm(fn, axis=1)
        ok = fl > 1e-6; f = f[ok]; fn = fn[ok] / fl[ok, None]
        n = np.zeros_like(p); n[f.ravel()] = np.repeat(fn, 3, 0)
        # Ecken zusammenlegen: gleiche Lage (1 cm), Normale, Farbe und UV (harte Kanten bleiben)
        key = np.concatenate([np.round(p * 100).astype(np.int64), np.round(n * 127).astype(np.int64), c.astype(np.int64), np.round(uv * 512).astype(np.int64)], 1)
        u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        return dict(name=name, p=p[first], f=inv.ravel()[f], n=n[first], farbe=c[first], uv=uv[first], extras=extras or {}, material='nah')

def wand_sichtbar(tri, mitte_xz):
    """Wanddreieck vom fliegbaren Gebiet aus sichtbar? (Normale zeigt nicht deutlich von der Kartenmitte weg)"""
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); h = np.hypot(fn[:, 0], fn[:, 2]) + 1e-9
    d = -np.asarray(mitte_xz) / max(np.hypot(*mitte_xz), 1e-6); r = np.hypot(*mitte_xz)
    grenze = -1.0 if r < 2500 else -0.45
    return (fn[:, 0] * d[0] + fn[:, 1] * 0 + fn[:, 2] * d[1]) / h >= grenze

A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
WANDTON = 1.0   # Fenster kommen jetzt aus dem Fensterbild (früher 0,70 als Mittelton einer Fassade mit Fenstern)
WAND = [tuple(c * WANDTON for c in w) for w in [(.80, .76, .68), (.72, .70, .66), (.78, .72, .62), (.66, .66, .65), (.86, .84, .79), (.70, .64, .56)]]
hoch = {}
for t in A: hoch[t['b']] = max(hoch.get(t['b'], 0), t['first'] - t['boden'])
netze = {}; grundrisse = []; zahl = {'olympia': 0, 'hoch': 0}
for t in A:
    if t['fl'] is None or t['funkturm']: continue
    x, z = t['e'] - E0, N0 - t['n']
    if max(abs(x), abs(z)) < LOCH: continue                      # im Raster baut der Baustein Gebäude
    alle = np.vstack([r for _, rr in t['fl'] for r in rr])
    if np.hypot(alle[:, 0] - E0, N0 - alle[:, 1]).max() > KREIS - 5: continue
    olymp = t['olympia']
    # volle LoD2-Form nur für Bauten über 35 m (ragen über das Dachniveau); Traufe 25-35 m folgt unten als Block
    if not olymp and (hoch[t['b']] <= 35 or t['first'] - t['boden'] < 12): continue
    az = (math.degrees(math.atan2(x, -z)) + 360) % 360
    name = 'wahrzeichen_olympiastadion' if olymp else f'hoch_{int(az // 45)}'
    N_ = netze.setdefault(name, Netz())
    wf = WAND[zlib.crc32(t['b'].encode()) % len(WAND)] if not olymp else (.72, .69, .61)
    for art, rr in t['fl']:
        if art in ('boden',): continue
        r3 = [spiel(r[:, 0], r[:, 1], r[:, 2]) for r in rr]
        tri = dreiecke(r3[0], r3[1:])
        if not len(tri): continue
        if art == 'dach':
            m = tri.reshape(-1, 3).mean(0); N_.dazu(tri, lin(luftbild(m[0], m[2]) * 1.05))
        else:
            if not olymp: tri = tri[wand_sichtbar(tri, (x, z))]
            N_.dazu(tri, lin(wf), None if olymp else fenster_uv(tri, np.full(len(tri), t['boden'])))
    zahl['olympia' if olymp else 'hoch'] += 1
    for g in t['grund']:
        if len(g) >= 3: grundrisse.append((np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1), t['boden']))

# Bauten mit Traufe über 25 m (aber First bis 35 m): je Gebäude ein Block aus dem vereinigten Grundriss (vereinfacht 1,5 m)
# bis zur flächengewichteten Traufhöhe, flaches Dach in Luftbildfarbe, abgewandte Wände weg.
from collections import defaultdict
from shapely.ops import unary_union
def am_rand(ps, grenze=LOCH + 16):
    """Teil eines Gebäudes liegt im Raster (bis 16 m dahinter): dort baut der Baustein Gebäude (gebaeude.glb reicht bis 1039 m)"""
    for p in ps:
        for g in p['grund']:
            if len(g) and np.maximum(np.abs(g[:, 0] - E0), np.abs(N0 - g[:, 1])).min() < grenze: return True
    return False
traufe = defaultdict(float); teile_b = defaultdict(list)
for t in A:
    if t['olympia'] or t['funkturm'] or not t['grund']: continue
    teile_b[t['b']].append(t); traufe[t['b']] = max(traufe[t['b']], t['traufe'] - t['boden'])
zahl['block'] = 0
for b, ps in teile_b.items():
    if traufe[b] <= 25 or hoch[b] > 35: continue
    x, z = ps[0]['e'] - E0, N0 - ps[0]['n']
    if max(abs(x), abs(z)) < LOCH or math.hypot(x, z) > KREIS - 80 or am_rand(ps): continue
    polys = []; fl = 0; hsum = 0; boden = min(p['boden'] for p in ps)
    for p in ps:
        if p['first'] - p['boden'] < 12: continue
        for g in p['grund']:
            if len(g) >= 3:
                q = Polygon(np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)).buffer(0)
                if q.area > 1: polys.append(q); fl += q.area; hsum += q.area * p['traufe']
    if not polys: continue
    U = unary_union([q.buffer(.3) for q in polys]).buffer(-.3).simplify(1.5)
    h = hsum / fl
    for q in getattr(U, 'geoms', [U]):
        if q.geom_type != 'Polygon' or q.area < 20: continue
        q = Polygon(q.exterior)                                   # Innenhöfe zu (von weit nie sichtbar)
        if np.hypot(*np.array(q.exterior.coords).T).max() > KREIS - 5: continue          # nichts über den 6-km-Kreis
        az = (math.degrees(math.atan2(q.centroid.x, -q.centroid.y)) + 360) % 360
        N_ = netze.setdefault(f'hoch_{int(az // 45)}', Netz()); wf = lin(WAND[zlib.crc32(b.encode()) % len(WAND)])
        c = np.array(q.exterior.coords)[:-1]
        if Polygon(c).exterior.is_ccw: c = c[::-1]                 # im x/z-Bild im Uhrzeigersinn = von oben gegen den Uhrzeigersinn
        y0 = boden - BEZUG - 1.0; y1 = h - BEZUG
        kr = lambda px, pz: (px * px + pz * pz) * KR
        wt = []
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]
            A_ = [a_[0], y0 - kr(*a_), a_[1]]; B_ = [b_[0], y0 - kr(*b_), b_[1]]; A2 = [a_[0], y1 - kr(*a_), a_[1]]; B2 = [b_[0], y1 - kr(*b_), b_[1]]
            wt += [[A_, B_, B2], [A_, B2, A2]]
        wt = np.array(wt, float)                                   # Ring im x/z-Bild im Uhrzeigersinn -> Normalen zeigen nach außen
        wt = wt[wand_sichtbar(wt, (q.centroid.x, q.centroid.y))]; N_.dazu(wt, wf, fenster_uv(wt, np.full(len(wt), boden)))
        rt = dreiecke(np.stack([c[:, 0], np.full(len(c), y1), c[:, 1]], 1))
        if len(rt):
            rt[..., 1] -= (rt[..., 0] ** 2 + rt[..., 2] ** 2) * KR
            fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] < 0] = rt[fn[:, 1] < 0][:, [0, 2, 1]]
            N_.dazu(rt, lin(luftbild(q.centroid.x, q.centroid.y) * 1.05))
        grundrisse.append((c.copy(), boden)); zahl['block'] += 1

# Stadt: übrige Bauten mit Traufe 12-25 m ab 76 m hinter dem Rasterrand, je 100-m-Feld und 3-m-Traufstufe vereinigt,
# mit dem Abstand stärker vereinfacht, Höfe zu, abgewandte Wände weg. Ohne sie wäre die Stadt hinter dem Wald nur die
# geglättete DOM-Fläche (im Foto vom Turm stehen dort dichte Häuserzeilen). Zielzahl über Toleranz und Mindestfläche.
ZIEL_STADT = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
ZIEL_HAUS = int(sys.argv[2]) if len(sys.argv) > 2 else 40000
sgruppen = defaultdict(list)
for b, ps in teile_b.items():
    if not (12 < traufe[b] <= 25) or hoch[b] > 35: continue
    x, z = ps[0]['e'] - E0, N0 - ps[0]['n']
    if max(abs(x), abs(z)) < LOCH or math.hypot(x, z) > KREIS - 80 or am_rand(ps): continue
    for p in ps:
        if p['traufe'] - p['boden'] < 8: continue
        for g in p['grund']:
            if len(g) < 3: continue
            q = Polygon(np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)).buffer(0)
            if q.is_empty or q.area < 15: continue
            sgruppen[(int((x + 8000) // 100), int((z + 8000) // 100), int(p['traufe'] // 3))].append((q, p['traufe'], p['boden'], b))
def stadt_prismen(tol, mf):
    aus = []
    for liste in sgruppen.values():
        U = unary_union([q.buffer(.5) for q, *_ in liste]).buffer(-.5)
        fl = sum(q.area for q, *_ in liste); h = sum(q.area * t for q, t, *_ in liste) / fl; boden = min(bo for _, _, bo, _ in liste)
        for q in getattr(U, 'geoms', [U]):
            if q.geom_type != 'Polygon': continue
            d = math.hypot(q.centroid.x, q.centroid.y)
            if q.area < mf * (d / 3000) ** 2: continue
            q = Polygon(q.exterior).simplify(tol * d / 3000, preserve_topology=True)
            if q.is_empty or q.geom_type != 'Polygon' or q.area < 20: continue
            if np.hypot(*np.array(q.exterior.coords).T).max() > KREIS - 5: continue      # nichts über den 6-km-Kreis
            aus.append((q, h, boden, liste[0][3]))
    return aus
def stadt_netz(prismen):
    teile = []
    for q, h, boden, b in prismen:
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        y0 = boden - BEZUG - 1.0; y1 = h - BEZUG; kr = lambda px, pz: (px * px + pz * pz) * KR
        wt = []
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]
            A_ = [a_[0], y0 - kr(*a_), a_[1]]; B_ = [b_[0], y0 - kr(*b_), b_[1]]; A2 = [a_[0], y1 - kr(*a_), a_[1]]; B2 = [b_[0], y1 - kr(*b_), b_[1]]
            wt += [[A_, B_, B2], [A_, B2, A2]]
        wt = np.array(wt, float); wt = wt[wand_sichtbar(wt, (q.centroid.x, q.centroid.y))]
        rt = dreiecke(np.stack([c[:, 0], np.full(len(c), y1), c[:, 1]], 1))
        if len(rt):
            rt[..., 1] -= (rt[..., 0] ** 2 + rt[..., 2] ** 2) * KR
            fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] < 0] = rt[fn[:, 1] < 0][:, [0, 2, 1]]
        teile.append((q, c, boden, b, wt, rt))
    return teile
tol, mf = 1.5, 0.0
for versuch in range(10):
    st = stadt_netz(stadt_prismen(tol, mf)); n_st = sum(len(w) + len(r) for *_, w, r in st)
    print(f'Stadt: Toleranz {tol:.2f} (bei 3 km) Mindestfläche {mf:.0f} (bei 3 km): {len(st)} Blöcke, {n_st} Dreiecke', flush=True)
    if n_st <= ZIEL_STADT: break
    tol *= 1.3; mf = max(mf * 1.5, 60.0)
zahl['stadt'] = 0
for q, c, boden, b, wt, rt in st:
    az = (math.degrees(math.atan2(q.centroid.x, -q.centroid.y)) + 360) % 360
    N_ = netze.setdefault(f'stadt_{int(az // 45)}', Netz())
    if len(wt): N_.dazu(wt, lin(WAND[zlib.crc32(b.encode()) % len(WAND)]), fenster_uv(wt, np.full(len(wt), boden)))
    if len(rt): N_.dazu(rt, lin(luftbild(q.centroid.x, q.centroid.y) * 1.05))
    grundrisse.append((c.copy(), boden)); zahl['stadt'] += 1

# Siedlungshäuser (Traufe bis 12 m): je Gebäude ein Klotz aus dem vereinigten Grundriss, Wände 3 m unter den Fuß (das Umland ist DGM
# mit bis zu 1,5 m Netzfehler), Walmdach bis zum First bei kleinen, fast konvexen Grundrissen, sonst flach auf Traufe + 0,4 Dachhöhe.
# Wände hell verputzt oder Klinker (je Gebäude fest gewählt), Dach dunkel aus dem Luftbild. Nur Wände, die vom fliegbaren Rechteck aus
# zu sehen sind. Auswahl nach Grundfläche / Abstand², bis die Zielzahl erreicht ist (nahe kleine und ferne große Häuser).
PUTZ = [(.86, .83, .76), (.90, .88, .82), (.82, .79, .72), (.88, .84, .73), (.80, .80, .78)]
KLINKER = [(.56, .31, .23), (.62, .37, .27), (.50, .30, .24), (.58, .40, .32)]
ECKEN = np.array([[sx * 900.0, sz * 950.0] for sx in (-1, 1) for sz in (-1, 1)])
kandidaten = []
for b, ps in teile_b.items():
    if traufe[b] > 12 or hoch[b] > 35: continue
    x, z = ps[0]['e'] - E0, N0 - ps[0]['n']; d = math.hypot(x, z)
    if max(abs(x), abs(z)) < LOCH or d > KREIS - 30 or d > 4500 or am_rand(ps): continue
    polys = []; fl = 0; tsum = 0
    for p in ps:
        if p['first'] - p['boden'] < 2.5: continue
        for g in p['grund']:
            if len(g) < 3: continue
            q = Polygon(np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)).buffer(0)
            if q.area > 1: polys.append(q); fl += q.area; tsum += q.area * p['traufe']
    if fl < 40: continue
    kandidaten.append((fl / max(d, 300) ** 2, b, ps, polys, fl, tsum / fl, d))
kandidaten.sort(key=lambda k: -k[0])
n_haus = 0; zahl['haus'] = 0
for gewicht, b, ps, polys, fl, tr_, d in kandidaten:
    if n_haus >= ZIEL_HAUS: break
    boden = min(p['boden'] for p in ps); first = max(p['first'] for p in ps)
    U = unary_union([q.buffer(.2) for q in polys]).buffer(-.2)
    tol = 0.6 + 0.5 * max(d - 1000, 0) / 1000
    for q in getattr(U, 'geoms', [U]):
        if q.geom_type != 'Polygon' or q.area < 30: continue
        q = Polygon(q.exterior).simplify(tol, preserve_topology=True)
        if q.is_empty or q.geom_type != 'Polygon' or q.area < 25: continue
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        kr = lambda px, pz: (px * px + pz * pz) * KR
        dachh = first - tr_
        walm = dachh >= 1.5 and q.area < 400 and len(c) <= 10 and q.area / max(q.convex_hull.area, 1e-6) > .9
        y0 = boden - BEZUG - 3.0; y1 = tr_ - BEZUG if walm else tr_ + .4 * max(dachh, 0) - BEZUG
        wt = []
        for i in range(len(c)):
            a_, b_ = c[i], c[(i + 1) % len(c)]
            n2 = np.array([-(b_[1] - a_[1]), b_[0] - a_[0]])                     # Ring im Uhrzeigersinn (x/z): außen = links
            if not (((ECKEN - (a_ + b_) / 2) @ n2) > 0).any(): continue
            A_ = [a_[0], y0 - kr(*a_), a_[1]]; B_ = [b_[0], y0 - kr(*b_), b_[1]]; A2 = [a_[0], y1 - kr(*a_), a_[1]]; B2 = [b_[0], y1 - kr(*b_), b_[1]]
            wt += [[A_, B_, B2], [A_, B2, A2]]
        wt = np.array(wt, float).reshape(-1, 3, 3)
        if len(wt):
            fn = np.cross(wt[:, 1] - wt[:, 0], wt[:, 2] - wt[:, 0]); m2 = wt.mean(1)
            falsch = (fn[:, 0] * (m2[:, 0] - q.centroid.x) + fn[:, 2] * (m2[:, 2] - q.centroid.y)) < 0; wt[falsch] = wt[falsch][:, [0, 2, 1]]
        if walm:
            ax_, az_ = q.centroid.x, q.centroid.y; spitze = [ax_, first - BEZUG - kr(ax_, az_), az_]
            rt = np.array([[[c[i][0], y1 - kr(*c[i]), c[i][1]], [c[(i + 1) % len(c)][0], y1 - kr(*c[(i + 1) % len(c)]), c[(i + 1) % len(c)][1]], spitze] for i in range(len(c))], float)
        else:
            rt = dreiecke(np.stack([c[:, 0], np.full(len(c), y1), c[:, 1]], 1))
            if len(rt): rt[..., 1] -= (rt[..., 0] ** 2 + rt[..., 2] ** 2) * KR
        if len(rt):
            fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] < 0] = rt[fn[:, 1] < 0][:, [0, 2, 1]]
        az = (math.degrees(math.atan2(q.centroid.x, -q.centroid.y)) + 360) % 360
        N_ = netze.setdefault(f'stadt_{int(az // 45)}', Netz())
        h_ = zlib.crc32(b.encode())
        wfarbe = KLINKER[h_ % len(KLINKER)] if h_ % 100 < 30 else PUTZ[h_ % len(PUTZ)]
        if len(wt): N_.dazu(wt, lin(wfarbe), fenster_uv(wt, np.full(len(wt), boden)))
        dfarbe = luftbild(q.centroid.x, q.centroid.y); l_ = float(dfarbe @ [.2126, .7152, .0722])
        if len(rt): N_.dazu(rt, lin(dfarbe * min(.85, .30 / max(l_, 1e-3))))
        n_haus += len(wt) + len(rt); zahl['haus'] += 1
        grundrisse.append((c.copy(), boden))
print('Siedlungshäuser', zahl['haus'], 'von', len(kandidaten), 'Kandidaten,', n_haus, 'Dreiecke; weiteste', round(max([k[6] for k in kandidaten[:zahl['haus']]] or [0])), 'm', flush=True)

# ---------------------------------------------------------------- Funkturm (Modell nach Maßen)
def quader(a, b, dicke):
    """Stab von a nach b (3D) mit quadratischem Querschnitt -> 12 Dreiecke"""
    a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; l = np.linalg.norm(d); d /= l
    u = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(d, u); h = dicke / 2
    ecken = [a + (su * u + sv * v) * h for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [b + (su * u + sv * v) * h for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    e = np.array(ecken); F = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7), (0, 3, 2), (0, 2, 1)]
    return aussen(e[np.array(F)], (a + b) / 2)
def kasten(x0, x1, y0, y1, z0, z1):
    e = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]])
    F = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7), (0, 3, 2), (0, 2, 1)]
    return aussen(e[np.array(F)], e.mean(0))
funk_boden = min([t['boden'] for t in A if t['funkturm'] and t['first'] - t['boden'] > 15] or [52.0])
fx, fz = FUNKTURM[0] - E0, N0 - FUNKTURM[1]; fy = funk_boden - BEZUG - (fx * fx + fz * fz) * KR
STAHL = lin((.36, .33, .30)); HELL = lin((.78, .78, .75)); GLAS = lin((.16, .19, .21)); ROT = lin((.62, .14, .10))
F_ = Netz()
# halbe Breite des Gitters über der Höhe (Fuß 10 m, Restaurant 5,2 m, Plattform 2,4 m, Spitze 1,3 m)
prof = [(0, 10.0), (51.5, 5.2), (124, 2.4), (138, 1.3)]
def hb(y):
    for (y0, b0), (y1, b1) in zip(prof, prof[1:]):
        if y <= y1: return b0 + (b1 - b0) * (y - y0) / (y1 - y0)
    return prof[-1][1]
ebenen = [0, 7, 14, 21, 28, 35, 43, 51.5, 58.5, 66, 74, 82, 90, 98, 106, 114, 124, 131, 138]
for y0, y1 in zip(ebenen, ebenen[1:]):
    b0, b1 = hb(y0), hb(y1)
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        F_.dazu(quader([fx + sx * b0, fy + y0, fz + sz * b0], [fx + sx * b1, fy + y1, fz + sz * b1], .9 if y0 < 52 else .6), STAHL)
    for (ax_, az_), (bx_, bz_) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        # Andreaskreuz je Feld und Riegel oben
        F_.dazu(quader([fx + ax_ * b0, fy + y0, fz + az_ * b0], [fx + bx_ * b1, fy + y1, fz + bz_ * b1], .38), STAHL)
        F_.dazu(quader([fx + bx_ * b0, fy + y0, fz + bz_ * b0], [fx + ax_ * b1, fy + y1, fz + az_ * b1], .38), STAHL)
        F_.dazu(quader([fx + ax_ * b1, fy + y1, fz + az_ * b1], [fx + bx_ * b1, fy + y1, fz + bz_ * b1], .45), STAHL)
# Restaurant (zwei Geschosse, 51,5-58,5 m) mit Fensterband, Plattform 124 m mit Brüstung, Antenne bis 147 m
r = 7.4; F_.dazu(kasten(fx - r, fx + r, fy + 51.5, fy + 52.6, fz - r, fz + r), HELL)
F_.dazu(kasten(fx - r + .1, fx + r - .1, fy + 52.6, fy + 57.2, fz - r + .1, fz + r - .1), GLAS)
F_.dazu(kasten(fx - r, fx + r, fy + 57.2, fy + 58.6, fz - r, fz + r), HELL)
p_ = 3.4; F_.dazu(kasten(fx - p_, fx + p_, fy + 123.6, fy + 124.2, fz - p_, fz + p_), STAHL)
F_.dazu(kasten(fx - p_, fx + p_, fy + 124.2, fy + 125.4, fz - p_, fz - p_ + .15), STAHL); F_.dazu(kasten(fx - p_, fx + p_, fy + 124.2, fy + 125.4, fz + p_ - .15, fz + p_), STAHL)
F_.dazu(kasten(fx - p_, fx - p_ + .15, fy + 124.2, fy + 125.4, fz - p_, fz + p_), STAHL); F_.dazu(kasten(fx + p_ - .15, fx + p_, fy + 124.2, fy + 125.4, fz - p_, fz + p_), STAHL)
for i, (a_, b_) in enumerate(((138, 141), (141, 144), (144, 146.8))):
    F_.dazu(quader([fx, fy + a_, fz], [fx, fy + b_, fz], .7 - .15 * i), ROT if i % 2 == 0 else HELL)
netze['wahrzeichen_funkturm'] = F_
print('Funkturm Fuß NHN', round(funk_boden, 2), 'y', round(fy, 2), flush=True)

# ---------------------------------------------------------------- Grunewaldturm (Turm nach OSM, LoD2-Sockel bleibt)
from lxml import etree
from pyproj import Transformer
tr = Transformer.from_crs(4326, 25833, always_xy=True); osm = etree.parse('roh/osm/grunewaldturm.xml')
nodes = {n.get('id'): tr.transform(float(n.get('lon')), float(n.get('lat'))) for n in osm.iter('node')}
ring = np.array([nodes[nd.get('ref')] for nd in osm.find('way').iter('nd')])
gp = Polygon(ring); gc = gp.centroid; print('Grunewaldturm OSM-Grundriss Fläche', round(gp.area, 1), 'm², Mitte', round(gc.x, 1), round(gc.y, 1), flush=True)
gboden = 77.5                      # OSM ele 78, LoD2-Sockel 75,2-77,1
G_ = Netz(); ZIEGEL = lin((.60, .29, .19)); DACH = lin((.52, .27, .18)); HELLZ = lin((.70, .60, .50))
gx, gz = gc.x - E0, N0 - gc.y; gy = gboden - BEZUG - (gx * gx + gz * gz) * KR
def prisma(cx, cz, rad, y0, y1, n, farbe, spitze=None, dreh=math.pi / 8):
    w = [dreh + 2 * math.pi * i / n for i in range(n)]
    for i in range(n):
        a, b = w[i], w[(i + 1) % n]
        A_ = [cx + rad * math.cos(a), y0, cz + rad * math.sin(a)]; B_ = [cx + rad * math.cos(b), y0, cz + rad * math.sin(b)]
        A2 = [A_[0], y1, A_[2]]; B2 = [B_[0], y1, B_[2]]
        mitte = [cx, (y0 + y1) / 2 if y1 > y0 else y0 - 1, cz]
        if y1 > y0: G_.dazu(aussen(np.array([[A_, B2, B_], [A_, A2, B2]]), mitte), farbe)
        top = [cx, spitze if spitze else y1, cz]
        G_.dazu(aussen(np.array([[A2, top, B2]]), mitte), DACH if spitze else farbe)
# Sockelhalle (OSM-Grundriss ist der ganze Bau): 9 m; Turmschaft achteckig r 5,5 m bis 36 m (Plattform), Aufsatz bis 46 m, Spitze 55 m
rs = math.sqrt(gp.area / math.pi) * .9
prisma(gx, gz, min(rs, 15), gy, gy + 9, 12, ZIEGEL)
prisma(gx, gz, 5.5, gy + 9, gy + 36, 8, ZIEGEL)
prisma(gx, gz, 6.2, gy + 36, gy + 37.2, 8, HELLZ)
prisma(gx, gz, 4.4, gy + 37.2, gy + 46, 8, ZIEGEL)
prisma(gx, gz, 4.6, gy + 46, gy + 46, 8, DACH, spitze=gy + 55)
netze['wahrzeichen_grunewaldturm'] = G_

# ---------------------------------------------------------------- schreiben
teile = []; stat = {}
for name, N_ in sorted(netze.items()):
    t = N_.teil(name, dict(art='wahrzeichen' if name.startswith('wahr') else 'lod2_hoch'))
    if t: teile.append(t); stat[name] = len(t['f'])
# Waldkanten des Kronenteppichs (fern_umland.py, Fassung 2): senkrechte Laubwände mit Farbe je Ecke, gemittelte, angehobene Normalen.
# Hier statt in umland.glb, weil das Spiel dort das Luftbild nach x/z auflegt (an einer Wand: senkrechte Streifen).
if os.path.exists('zwischen/waldkante.npz'):
    K = np.load('zwischen/waldkante.npz'); KP, KN, KC, KF = K['p'], K['n'], K['farbe'], K['f']
    cx = KP[KF, 0].mean(1); cz = KP[KF, 2].mean(1); sek = ((np.degrees(np.arctan2(cx, -cz)) + 360) % 360 // 45).astype(int) % 8
    for s8 in range(8):
        sel = sek == s8
        if not sel.any(): continue
        f = KF[sel]; u, inv = np.unique(f, return_inverse=True)
        farbe = (lin(KC[u]) * 255 + .5).clip(0, 255).astype(np.uint8)
        name = f'waldkante_{s8}'
        teile.append(dict(name=name, p=KP[u], f=inv.reshape(-1, 3), n=KN[u], farbe=farbe, uv=np.tile(WEISS, (len(u), 1)).astype(np.float32),
                          extras=dict(art='waldkante'), material='nah'))
        stat[name] = int(sel.sum())
# Fensterbild: 256 x 256, 2 x 2 Fensterachsen, Wand weiß (COLOR_0 färbt), Fenster dunkel blaugrau mit leichter Streuung,
# Geschossband zwischen den Reihen. Weißes Feld bei (0,02 / 0,02) für Dächer und Wahrzeichen. Auf der Wand: Brüstung 0,75 m, Sturz 2,5 m, Geschoss 3,2 m.
from PIL import Image, ImageDraw
import io
rng = np.random.default_rng(7); fb = Image.new('RGB', (256, 256), (255, 255, 255)); zd = ImageDraw.Draw(fb)
for j in range(2):
    for i in range(2):
        x0_, y0_ = i * 128, j * 128
        zd.rectangle([x0_, y0_ + 118, x0_ + 127, y0_ + 123], fill=(232, 230, 224))
        t_ = rng.uniform(-14, 14); w_ = (int(92 + t_), int(102 + t_), int(118 + t_ * .6))
        zd.rectangle([x0_ + 28, y0_ + 30, x0_ + 99, y0_ + 99], fill=(206, 204, 198))
        zd.rectangle([x0_ + 32, y0_ + 34, x0_ + 95, y0_ + 95], fill=w_)
        # Lichtstreifen oben am Fenster: v wächst mit der Höhe, Bildzeile 0 (glTF v = 0) liegt am Gebäudefuß, das Bild steht also auf dem Kopf
        zd.rectangle([x0_ + 32, y0_ + 85, x0_ + 95, y0_ + 95], fill=(min(255, w_[0] + 40), min(255, w_[1] + 40), min(255, w_[2] + 36)))
        zd.line([x0_ + 63, y0_ + 34, x0_ + 63, y0_ + 95], fill=(190, 188, 182), width=2)
os.makedirs('kontrolle', exist_ok=True); fb.save('kontrolle/nah_fenster.png')
puf = io.BytesIO(); fb.save(puf, 'PNG', optimize=True); png = puf.getvalue()
groesse = fern_glb.schreiben('aus/nah.glb', teile, dict(quelle='LoD2 Berlin (dl-de/zero-2-0), Funkturm und Grunewaldturm nachgebaut', kruemmung_k=KR),
                             bilder={'nah': (png, dict(fenster=dict(kachel_m=[FEN_U, FEN_V], weiss_uv=list(WEISS), hinweis='TEXCOORD_0 der Wände: u = Lage entlang der Wand / 7,2 m, v = Höhe über dem Gebäudefuß / 6,4 m; Bild x COLOR_0')))})
print('nah.glb', round(groesse / 1e6, 2), 'MB', sum(stat.values()), 'Dreiecke', stat, zahl, flush=True)
pickle.dump(grundrisse, open('zwischen/nah_grundrisse.pkl', 'wb'))
json.dump(dict(dreiecke=stat, funkturm=dict(x=fx, y=fy, z=fz, boden_nhn=funk_boden), grunewaldturm=dict(x=gx, y=gy, z=gz, boden_nhn=gboden)), open('zwischen/nah_stat.json', 'w'), indent=1)
print('FERTIG', flush=True)
