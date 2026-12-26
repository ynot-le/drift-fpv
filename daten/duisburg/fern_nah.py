# Fernsicht Duisburg-Nord, Schritt 5: nah.glb (Hauptdurchgang) - Bauten zwischen Rasterrand (+-1024) und 6-km-Kreis
# (nach daten/teufelsberg/fern_nah.py). Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_nah.py
# - hoch_<sektor>: LoD2-Bauten mit Teilen ueber 35 m (Hochoefen und Kraftwerke in Hamborn/Bruckhausen/Beeckerwerth, Kamine, Hochhaeuser),
#   Daecher und Waende aus LoD2, abgewandte Waende weggelassen; Industrie in Blech- und Betontoenen ohne Fenster.
# - stadt_<sektor>: Bauten mit Traufe 12-35 m als zusammengelegte Bloecke (je 100-m-Feld und 3-m-Traufstufe), dazu die
#   Siedlungs- und Gewerbebauten (Traufe bis 12 m) einzeln: Walmdach bei kleinen, fast konvexen Grundrissen, sonst flach.
# - bruecken_<sektor>: LoD2-Bruecken (53001) als Platten von der Unter- bis zur Oberkante (Beton).
# - masten_<sektor>: Freileitungsmasten (LoD2 51002_1251) als Gittermast-Andeutung (vier Eckstiele, Traversen), Windraeder (51002_1220)
#   mit Turm, Gondel und drei Blaettern (Ausrichtung erfunden: Wind aus Suedwest).
# - waldkante_<sektor>: senkrechte Kanten des Kronenteppichs aus fern_umland.py.
# Fensterbild 256 x 256 wie Teufelsberg (Material "nah", COLOR_0 x Bild). Erdkruemmung wie umland.glb.
# Ausgang: aus/nah.glb, zwischen/nah_stat.json, kontrolle/nah_fenster.png
import os, sys, math, pickle, json, zlib, io
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
from collections import defaultdict
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_glb

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.chdir(W)
E0, N0, BEZUG = 345860.0, 5705560.0, 26.8; KR = 0.87 / (2 * 6371000.0); LOCH = 1024.0; KREIS = 6000.0; UMLAND = 3072.0
ZIEL_STADT = int(sys.argv[1]) if len(sys.argv) > 1 else 30000
ZIEL_HAUS = int(sys.argv[2]) if len(sys.argv) > 2 else 32000
Image.MAX_IMAGE_PIXELS = None
LB = np.asarray(Image.open('aus/umland.jpg'), np.float32) / 255; LW = np.asarray(Image.open('aus/weit.jpg'), np.float32) / 255
def luftbild(x, z):
    """sRGB-Farbe des Luftbilds (Mittel 3 x 3) an Spielkoordinaten"""
    if abs(x) < UMLAND - 6 and abs(z) < UMLAND - 6: B, x0, s = LB, -UMLAND, 2.0
    else: B, x0, s = LW, -20480, 40960.0 / LW.shape[0]
    i = int((z - x0) / s); j = int((x - x0) / s); i = min(max(i, 1), B.shape[0] - 2); j = min(max(j, 1), B.shape[1] - 2)
    return B[i - 1:i + 2, j - 1:j + 2].reshape(-1, 3).mean(0)
lin = lambda c: np.clip(np.asarray(c, np.float32), 0, 1) ** 2.2
kr = lambda px, pz: (np.asarray(px) ** 2 + np.asarray(pz) ** 2) * KR
def spiel(E, N, H):
    x = E - E0; z = N0 - N; return np.stack([x, H - BEZUG - (x * x + z * z) * KR, z], -1)


def dreiecke(ring3, loecher=()):
    """ebenes 3D-Vieleck (mit Loechern) -> Dreiecke (k,3,3) in denselben Koordinaten"""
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
        if np.cross(p3[1] - p3[0], p3[2] - p3[0]) @ n < 0: p3 = p3[[0, 2, 1]]
        out.append(p3)
    return np.array(out).reshape(-1, 3, 3)
def aussen(tri, mitte):
    tri = np.asarray(tri, float); fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    falsch = ((tri.mean(1) - np.asarray(mitte)) * fn).sum(1) < 0; tri[falsch] = tri[falsch][:, [0, 2, 1]]; return tri

WEISS = (0.02, 0.02)
FEN_U, FEN_V = 7.2, 6.4
def fenster_uv(tri, boden):
    tri = np.asarray(tri, float); fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    h = np.hypot(fn[:, 0], fn[:, 2]) + 1e-9; tx = -fn[:, 2] / h; tz = fn[:, 0] / h
    u = (tri[..., 0] * tx[:, None] + tri[..., 2] * tz[:, None]) / FEN_U
    nhn = tri[..., 1] + BEZUG + (tri[..., 0] ** 2 + tri[..., 2] ** 2) * KR
    v = (nhn - np.asarray(boden, float).reshape(-1, 1)) / FEN_V
    return np.stack([u, v], -1)


class Netz:
    def __init__(s): s.p = []; s.c = []; s.uv = []
    def dazu(s, tri, farbe, uv=None):
        """farbe: eine Farbe (3,) oder je Ecke (k, 3, 3)"""
        if len(tri):
            f_ = np.asarray(farbe, np.float32)
            s.p.append(np.asarray(tri, float).reshape(-1, 3)); s.c.append(np.repeat(f_[None], len(tri) * 3, 0) if f_.ndim == 1 else f_.reshape(-1, 3))
            s.uv.append(np.tile(WEISS, (len(tri) * 3, 1)) if uv is None else np.asarray(uv, np.float32).reshape(-1, 2))
    def n(s): return sum(len(p) for p in s.p) // 3
    def teil(s, name, extras=None):
        if not s.p: return None
        p = np.concatenate(s.p).astype(np.float32); c = (np.concatenate(s.c) * 255 + .5).clip(0, 255).astype(np.uint8); uv = np.concatenate(s.uv).astype(np.float32)
        f = np.arange(len(p)).reshape(-1, 3)
        fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); fl = np.linalg.norm(fn, axis=1)
        ok = fl > 1e-6; f = f[ok]; fn = fn[ok] / fl[ok, None]
        n = np.zeros_like(p); n[f.ravel()] = np.repeat(fn, 3, 0)
        key = np.concatenate([np.round(p * 100).astype(np.int64), np.round(n * 127).astype(np.int64), c.astype(np.int64), np.round(uv * 512).astype(np.int64)], 1)
        u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        return dict(name=name, p=p[first], f=inv.ravel()[f], n=n[first], farbe=c[first], uv=uv[first], extras=extras or {}, material='nah')


ECKEN = np.array([[sx * 1000.0, sz * 1000.0] for sx in (-1, 1) for sz in (-1, 1)])
def wand_sichtbar(tri, mitte_xz):
    """Wanddreieck vom fliegbaren Rechteck aus sichtbar? (Normale zeigt zu mindestens einer Ecke)"""
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); m = tri.mean(1)
    return (((ECKEN[None, :, 0] - m[:, None, 0]) * fn[:, None, 0] + (ECKEN[None, :, 1] - m[:, None, 2]) * fn[:, None, 2]) > 0).any(1)
def sektor(x, z): return int(((math.degrees(math.atan2(x, -z)) + 360) % 360) // 45)
netze = defaultdict(Netz)

A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
def mitte_teil(t):
    """Mitte wie gebaeude_lesen.py (Rechteck um den Grundriss): im Raster baut der Baustein Gebaeude"""
    g = np.vstack(t['grund']) if t['grund'] else np.array([[t['e'], t['n']]])
    c = (g.min(0) + g.max(0)) / 2; return c[0] - E0, N0 - c[1]
B_ = []
for t in A:
    x, z = mitte_teil(t)
    if max(abs(x), abs(z)) <= LOCH or math.hypot(x, z) > KREIS - 20: continue
    t['x'], t['z'] = x, z; t['f4'] = (t['func'] or '')[-4:]; t['bau'] = (t['func'] or '')[:5]; B_.append(t)
del A
hoch = defaultdict(float); teile_b = defaultdict(list); traufe = defaultdict(float)
for t in B_:
    hoch[t['b']] = max(hoch[t['b']], t['first'] - t['boden']); teile_b[t['b']].append(t); traufe[t['b']] = max(traufe[t['b']], t['traufe'] - t['boden'])
print('Teile zwischen Raster und Kreis', len(B_), 'Gebaeude', len(teile_b), flush=True)

PUTZ = [(.86, .83, .76), (.90, .88, .82), (.82, .79, .72), (.88, .84, .73), (.80, .80, .78)]
KLINKER = [(.56, .31, .23), (.62, .37, .27), (.50, .30, .24), (.58, .40, .32), (.46, .30, .25)]
INDU = [(.62, .63, .64), (.52, .55, .58), (.70, .70, .68), (.46, .44, .42), (.58, .45, .36), (.66, .62, .55), (.40, .42, .45)]   # Blech, Beton, Rost
BETON = (.66, .65, .62)
# Hallen und Bloecke der Industrie: Trapezblech und Sandwichplatten (hellgrau, weissgrau, blaugrau, anthrazit), Beton, alter Backstein;
# Rost nur an hohen Anlagen (INDU). Schornsteine (1290): Beton.
HALLE = [(.74, .75, .76), (.80, .80, .78), (.64, .68, .72), (.56, .60, .64), (.40, .42, .44), (.70, .68, .62), (.60, .64, .60), (.55, .34, .26)]
KAMIN = [(.66, .65, .62), (.58, .58, .56), (.72, .71, .68)]
KIRCHE = [(.82, .80, .74), (.56, .34, .26), (.70, .69, .66), (.76, .70, .58)]        # Putz hell, Backstein, Beton, Sandstein; ohne Fensterraster
def kirche(t): return t['f4'] in ('3040', '3041', '3043', '3045')
def industrie(t): return t['f4'][:1] == '2' and t['f4'] not in ('2460', '2463', '2465') or t['bau'] in ('51002', '51003', '51006', '51009')
def wandfarbe(b, ind, art='block'):
    h_ = zlib.crc32(b.encode())
    if art == 'kamin': return KAMIN[h_ % len(KAMIN)]
    if art == 'kirche': return KIRCHE[h_ % len(KIRCHE)]
    if ind: return (INDU if art == 'hoch' else HALLE)[h_ % len(HALLE if art != 'hoch' else INDU)]
    return KLINKER[h_ % len(KLINKER)] if h_ % 100 < 40 else PUTZ[h_ % len(PUTZ)]
def schatten_wand(tri, boden, farbe, ind):
    """Farbe je Ecke: unten dunkler (Sockel, Schmutz, Verschattung), ab 7-9 m ueber dem Fuss volle Farbe"""
    tri = np.asarray(tri, float); nhn = tri[..., 1] + BEZUG + (tri[..., 0] ** 2 + tri[..., 2] ** 2) * KR
    h = nhn - np.asarray(boden, float).reshape(-1, 1); a, s_ = (.58, 9.) if ind else (.74, 7.)
    return np.asarray(farbe, np.float32)[None, None, :] * (a + (1 - a) * np.clip(h / s_, 0, 1))[..., None].astype(np.float32)
zahl = defaultdict(int)

def prisma(c, y0, y1, nur_sichtbar=True):
    wt = []
    for i in range(len(c)):
        a_, b_ = c[i], c[(i + 1) % len(c)]
        n2 = np.array([-(b_[1] - a_[1]), b_[0] - a_[0]])
        if nur_sichtbar and not (((ECKEN - (a_ + b_) / 2) @ n2) > 0).any(): continue
        A_ = [a_[0], y0 - kr(*a_), a_[1]]; B2_ = [b_[0], y0 - kr(*b_), b_[1]]; A2 = [a_[0], y1 - kr(*a_), a_[1]]; B2 = [b_[0], y1 - kr(*b_), b_[1]]
        wt += [[A_, B2_, B2], [A_, B2, A2]]
    return np.array(wt, float).reshape(-1, 3, 3)          # Ring im x/z-Bild im Uhrzeigersinn: Normalen zeigen ohne Drehen nach aussen
def deckel(c, y1):
    rt = dreiecke(np.stack([c[:, 0], np.full(len(c), y1), c[:, 1]], 1))
    if len(rt):
        rt[..., 1] -= (rt[..., 0] ** 2 + rt[..., 2] ** 2) * KR
        fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] < 0] = rt[fn[:, 1] < 0][:, [0, 2, 1]]
    return rt

# ---------------------------------------------------------------- Masten und Windraeder (eigene Modelle an LoD2-Lage und -Hoehe)
def quader(a, b, dicke):
    a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; l = np.linalg.norm(d); d /= l
    u = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(d, u); h = dicke / 2
    e = np.array([a + (su * u + sv * v) * h for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [b + (su * u + sv * v) * h for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    F = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]
    return aussen(e[np.array(F)], (a + b) / 2)
STAHL = lin((.42, .43, .44)); WEISSL = lin((.86, .87, .88))
masten = set()
for b, ps in teile_b.items():
    f = ps[0]['func'] or ''
    if not (f.endswith('1251') or f.endswith('1220')): continue
    masten.add(b)                                                              # nie als LoD2-Klotz (Gittermast waere sonst ein Turm)
    if hoch[b] < 15 or math.hypot(ps[0]['x'], ps[0]['z']) > 4500: continue
    g = np.vstack([np.vstack(p['grund']) for p in ps if p['grund']]); cx, cz = g[:, 0].mean() - E0, N0 - g[:, 1].mean()
    boden = min(p['boden'] for p in ps); h = hoch[b]; y0 = boden - BEZUG - kr(cx, cz) - 1.0; N_ = netze[f'masten_{sektor(cx, cz)}']
    if f.endswith('1251'):                                                     # Gittermast: Fuss halb so breit wie der Grundriss, oben 1,2 m
        w0 = max(2.5, min(6.0, .4 * max(np.ptp(g[:, 0]), np.ptp(g[:, 1])))); w1 = 1.0
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            N_.dazu(quader([cx + sx * w0, y0, cz + sz * w0], [cx + sx * w1, y0 + h, cz + sz * w1], .45), STAHL)
        for k, (yy, br) in enumerate(((.62, 9.0), (.78, 7.0), (.92, 5.5))):
            N_.dazu(quader([cx - br, y0 + h * yy, cz], [cx + br, y0 + h * yy, cz], .5), STAHL)
        zahl['mast'] += 1
    else:                                                                      # Windrad: Turm bis Nabe (h - Rotorradius), Gondel, drei Blaetter
        rr = max(20.0, min(60.0, h * .38)); nabe = h - rr; sw = math.radians(225.0)
        fx, fz = math.sin(sw), -math.cos(sw)                                   # Rotor blickt nach Suedwest (Spiel: Azimut 225 grob)
        N_.dazu(quader([cx, y0, cz], [cx, y0 + nabe, cz], 3.2), WEISSL)
        N_.dazu(quader([cx - fx * 3, y0 + nabe, cz - fz * 3], [cx + fx * 7, y0 + nabe, cz + fz * 7], 3.4), WEISSL)
        for k in range(3):
            a_ = math.radians(90 + 120 * k + zlib.crc32(b.encode()) % 120); qx, qz = fz, -fx
            spitze = [cx + fx * 7.5 + qx * rr * math.cos(a_), y0 + nabe + rr * math.sin(a_), cz + fz * 7.5 + qz * rr * math.cos(a_)]
            N_.dazu(quader([cx + fx * 7.5, y0 + nabe, cz + fz * 7.5], spitze, 1.6), WEISSL)
        zahl['windrad'] += 1

# ---------------------------------------------------------------- Bruecken (LoD2 53001): Platte von der Unterkante bis zur Oberkante
for t in B_:
    if t['bau'] != '53001' or not t['grund']: continue
    for g in t['grund']:
        if len(g) < 3: continue
        q = Polygon(np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)).buffer(0)
        d = math.hypot(t['x'], t['z'])
        if q.is_empty or q.area < (150 if d < 3000 else 600 if d < 4500 else 2500): continue    # kleine Unterfuehrungen weit weg sieht man nicht
        for q in getattr(q, 'geoms', [q]):
            if q.geom_type != 'Polygon': continue
            q = Polygon(q.exterior).simplify(1.0 + 1.5 * max(d - 1500, 0) / 3000, preserve_topology=True); c = np.array(q.exterior.coords)[:-1]
            if len(c) < 3: continue
            if Polygon(c).exterior.is_ccw: c = c[::-1]
            y0 = t['boden'] - BEZUG; y1 = max(t['traufe'], t['boden'] + 1.2) - BEZUG
            N_ = netze[f'bruecken_{sektor(q.centroid.x, q.centroid.y)}']; N_.dazu(prisma(c, y0, y1, False), lin(BETON))
            for k_, yy, nn in ((0, y1, 1), (1, y0, -1))[:2 if d < 2500 else 1]:
                rt = dreiecke(np.stack([c[:, 0], np.full(len(c), yy), c[:, 1]], 1))
                if len(rt):
                    rt[..., 1] -= (rt[..., 0] ** 2 + rt[..., 2] ** 2) * KR
                    fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] * nn < 0] = rt[fn[:, 1] * nn < 0][:, [0, 2, 1]]
                    N_.dazu(rt, lin(BETON) * (1 if nn > 0 else .7))
            zahl['bruecke'] += 1

# ---------------------------------------------------------------- hohe Bauten (ueber 35 m): volle LoD2-Form
fertig_b = set(masten)
for t in B_:
    if t['fl'] is None or t['b'] in masten or t['bau'] == '53001' or hoch[t['b']] <= 35 or t['first'] - t['boden'] < 2.5: continue
    alle = np.vstack([r for _, rr in t['fl'] for r in rr])
    if np.hypot(alle[:, 0] - E0, N0 - alle[:, 1]).max() > KREIS - 5: continue
    N_ = netze[f'hoch_{sektor(t["x"], t["z"])}']; ind = industrie(t)
    kb = any(kirche(p) for p in teile_b[t['b']]); blind = ind or kb
    wf = lin(wandfarbe(t['b'], ind, 'kamin' if t['f4'] == '1290' and t['first'] - t['boden'] > 30 else 'kirche' if kb else 'hoch'))
    for art, rr in t['fl']:
        if art == 'boden': continue
        r3 = [spiel(r[:, 0], r[:, 1], r[:, 2]) for r in rr]
        tri = dreiecke(r3[0], r3[1:])
        if not len(tri): continue
        if art == 'dach':
            m = tri.reshape(-1, 3).mean(0); N_.dazu(tri, lin(luftbild(m[0], m[2]) * 1.05))
        else:
            tri = tri[wand_sichtbar(tri, (t['x'], t['z']))]
            N_.dazu(tri, schatten_wand(tri, np.full(len(tri), t['boden']), wf, ind), None if blind else fenster_uv(tri, np.full(len(tri), t['boden'])))
    zahl['hoch'] += 1; fertig_b.add(t['b'])

# ---------------------------------------------------------------- Bloecke: Traufe 12-35 m, je 100-m-Feld und 3-m-Traufstufe vereinigt
sgruppen = defaultdict(list)
for b, ps in teile_b.items():
    if b in fertig_b or traufe[b] <= 12: continue
    for p in ps:
        if p['bau'] == '53001' or p['traufe'] - p['boden'] < 8 or not p['grund']: continue
        for g in p['grund']:
            if len(g) < 3: continue
            q = Polygon(np.stack([g[:, 0] - E0, N0 - g[:, 1]], 1)).buffer(0)
            if q.is_empty or q.area < 15: continue
            sgruppen[(int((p['x'] + 8000) // 100), int((p['z'] + 8000) // 100), int(p['traufe'] // 3), industrie(p))].append((q, p['traufe'], p['boden'], b))
def stadt_prismen(tol, mf):
    aus = []
    for (gx, gz, st_, ind), liste in sgruppen.items():
        U = unary_union([q.buffer(.5) for q, *_ in liste]).buffer(-.5)
        fl = sum(q.area for q, *_ in liste); h = sum(q.area * t for q, t, *_ in liste) / fl; boden = min(bo for _, _, bo, _ in liste)
        for q in getattr(U, 'geoms', [U]):
            if q.geom_type != 'Polygon': continue
            d = math.hypot(q.centroid.x, q.centroid.y)
            if q.area < mf * (d / 3000) ** 2: continue
            q = Polygon(q.exterior).simplify(tol * d / 3000, preserve_topology=True)
            if q.is_empty or q.geom_type != 'Polygon' or q.area < 20: continue
            if np.hypot(*np.array(q.exterior.coords).T).max() > KREIS - 5: continue
            aus.append((q, h, boden, liste[0][3], ind))
    return aus
def stadt_netz(prismen):
    teile = []
    for q, h, boden, b, ind in prismen:
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        teile.append((q, c, boden, b, ind, prisma(c, boden - BEZUG - 1.0, h - BEZUG), deckel(c, h - BEZUG)))
    return teile
tol, mf = 1.0, 0.0
for versuch in range(12):
    st = stadt_netz(stadt_prismen(tol, mf)); n_st = sum(len(w) + len(r) for *_, w, r in st)
    print(f'Bloecke: Toleranz {tol:.2f} (bei 3 km) Mindestflaeche {mf:.0f} (bei 3 km): {len(st)} Bloecke, {n_st} Dreiecke', flush=True)
    if n_st <= ZIEL_STADT: break
    tol *= 1.3; mf = max(mf * 1.5, 60.0)
for q, c, boden, b, ind, wt, rt in st:
    N_ = netze[f'stadt_{sektor(q.centroid.x, q.centroid.y)}']
    if len(wt): N_.dazu(wt, schatten_wand(wt, np.full(len(wt), boden), lin(wandfarbe(b, ind)), ind), None if ind else fenster_uv(wt, np.full(len(wt), boden)))
    if len(rt): N_.dazu(rt, lin(luftbild(q.centroid.x, q.centroid.y) * 1.05))
    zahl['block'] += 1

# ---------------------------------------------------------------- Haeuser und Hallen (Traufe bis 12 m), einzeln, nach Flaeche / Abstand^2
kandidaten = []
for b, ps in teile_b.items():
    if b in fertig_b or traufe[b] > 12: continue
    ps = [p for p in ps if p['bau'] != '53001']
    if not ps: continue
    d = math.hypot(ps[0]['x'], ps[0]['z'])
    if d > KREIS - 30 or d > 4800: continue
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
n_haus = 0
for gewicht, b, ps, polys, fl, tr_, d in kandidaten:
    if n_haus >= ZIEL_HAUS: break
    boden = min(p['boden'] for p in ps); first = max(p['first'] for p in ps); ind = any(industrie(p) for p in ps) and fl > 300; kb = any(kirche(p) for p in ps)
    U = unary_union([q.buffer(.2) for q in polys]).buffer(-.2); tol = 0.6 + 0.5 * max(d - 1000, 0) / 1000
    for q in getattr(U, 'geoms', [U]):
        if q.geom_type != 'Polygon' or q.area < 30: continue
        q = Polygon(q.exterior).simplify(tol, preserve_topology=True)
        if q.is_empty or q.geom_type != 'Polygon' or q.area < 25: continue
        c = np.array(q.exterior.coords)[:-1]
        if len(c) < 3: continue
        if Polygon(c).exterior.is_ccw: c = c[::-1]
        dachh = first - tr_
        walm = not ind and dachh >= 1.5 and q.area < 400 and len(c) <= 10 and q.area / max(q.convex_hull.area, 1e-6) > .9
        y0 = boden - BEZUG - 3.0; y1 = tr_ - BEZUG if walm else tr_ + .4 * max(dachh, 0) - BEZUG
        wt = prisma(c, y0, y1)
        if walm:
            ax_, az_ = q.centroid.x, q.centroid.y; sp_ = [ax_, first - BEZUG - kr(ax_, az_), az_]
            rt = np.array([[[c[i][0], y1 - kr(*c[i]), c[i][1]], [c[(i + 1) % len(c)][0], y1 - kr(*c[(i + 1) % len(c)]), c[(i + 1) % len(c)][1]], sp_] for i in range(len(c))], float)
            fn = np.cross(rt[:, 1] - rt[:, 0], rt[:, 2] - rt[:, 0]); rt[fn[:, 1] < 0] = rt[fn[:, 1] < 0][:, [0, 2, 1]]
        else: rt = deckel(c, y1)
        N_ = netze[f'stadt_{sektor(q.centroid.x, q.centroid.y)}']
        if len(wt): N_.dazu(wt, schatten_wand(wt, np.full(len(wt), boden), lin(wandfarbe(b, ind, 'kirche' if kb else 'block')), ind), None if ind or kb else fenster_uv(wt, np.full(len(wt), boden)))
        dfarbe = luftbild(q.centroid.x, q.centroid.y); l_ = float(dfarbe @ [.2126, .7152, .0722])
        if len(rt): N_.dazu(rt, lin(dfarbe * (min(.85, .30 / max(l_, 1e-3)) if walm else 1.0)))
        n_haus += len(wt) + len(rt); zahl['haus'] += 1
print('Haeuser', zahl['haus'], 'von', len(kandidaten), 'Kandidaten,', n_haus, 'Dreiecke; weiteste', round(max([k[6] for k in kandidaten[:zahl['haus']]] or [0])), 'm', flush=True)

# ---------------------------------------------------------------- schreiben
# je Sektor ein Netz (ein Zeichenaufruf): Bruecken, hohe Bauten, Masten, Bloecke, Haeuser und Waldkante zusammen (gleiches Material "nah")
je = defaultdict(list); stat = {}
for name, N_ in sorted(netze.items()):
    t = N_.teil(name)
    if t: je[int(name.rsplit('_', 1)[1])].append(t); stat[name] = len(t['f'])
if os.path.exists('zwischen/waldkante.npz'):
    K = np.load('zwischen/waldkante.npz'); KP, KN, KC, KF = K['p'], K['n'], K['farbe'], K['f']
    cx = KP[KF, 0].mean(1); cz = KP[KF, 2].mean(1); sek = ((np.degrees(np.arctan2(cx, -cz)) + 360) % 360 // 45).astype(int) % 8
    for s8 in range(8):
        sel = sek == s8
        if not sel.any(): continue
        f = KF[sel]; u, inv = np.unique(f, return_inverse=True)
        farbe = (lin(KC[u]) * 255 + .5).clip(0, 255).astype(np.uint8)
        je[s8].append(dict(p=KP[u], f=inv.reshape(-1, 3), n=KN[u], farbe=farbe, uv=np.tile(WEISS, (len(u), 1)).astype(np.float32)))
        stat[f'waldkante_{s8}'] = int(sel.sum())
teile = []
for s8, liste in sorted(je.items()):
    o = np.cumsum([0] + [len(t['p']) for t in liste])[:-1]
    teile.append(dict(name=f'nah_{s8}', p=np.concatenate([t['p'] for t in liste]).astype(np.float32), f=np.concatenate([t['f'] + k for t, k in zip(liste, o)]),
                      n=np.concatenate([t['n'] for t in liste]).astype(np.float32), farbe=np.concatenate([t['farbe'] for t in liste]),
                      uv=np.concatenate([t['uv'] for t in liste]).astype(np.float32), extras=dict(art='nah', sektor=s8), material='nah'))
rng = np.random.default_rng(7); fb = Image.new('RGB', (256, 256), (255, 255, 255)); zd = ImageDraw.Draw(fb)
for j in range(2):
    for i in range(2):
        x0_, y0_ = i * 128, j * 128
        zd.rectangle([x0_, y0_ + 118, x0_ + 127, y0_ + 123], fill=(232, 230, 224))
        t_ = rng.uniform(-14, 14); w_ = (int(92 + t_), int(102 + t_), int(118 + t_ * .6))
        zd.rectangle([x0_ + 28, y0_ + 30, x0_ + 99, y0_ + 99], fill=(206, 204, 198))
        zd.rectangle([x0_ + 32, y0_ + 34, x0_ + 95, y0_ + 95], fill=w_)
        zd.rectangle([x0_ + 32, y0_ + 85, x0_ + 95, y0_ + 95], fill=(min(255, w_[0] + 40), min(255, w_[1] + 40), min(255, w_[2] + 36)))
        zd.line([x0_ + 63, y0_ + 34, x0_ + 63, y0_ + 95], fill=(190, 188, 182), width=2)
os.makedirs('kontrolle', exist_ok=True); fb.save('kontrolle/nah_fenster.png')
puf = io.BytesIO(); fb.save(puf, 'PNG', optimize=True); png = puf.getvalue()
groesse = fern_glb.schreiben('aus/nah.glb', teile, dict(quelle='Geobasis NRW: LoD2 (dl-de/zero-2-0); Masten und Windraeder nachgebaut', kruemmung_k=KR),
                             bilder={'nah': (png, dict(fenster=dict(kachel_m=[FEN_U, FEN_V], weiss_uv=list(WEISS), hinweis='TEXCOORD_0 der Waende: u = Lage entlang der Wand / 7,2 m, v = Hoehe ueber dem Gebaeudefuss / 6,4 m; Bild x COLOR_0')))})
print('nah.glb', round(groesse / 1e6, 2), 'MB', sum(stat.values()), 'Dreiecke', stat, dict(zahl), flush=True)
json.dump(dict(dreiecke=stat, zahl=dict(zahl)), open('zwischen/nah_stat.json', 'w'), indent=1)
print('FERTIG', flush=True)
