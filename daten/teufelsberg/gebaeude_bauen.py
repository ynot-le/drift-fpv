# Gebaeude Teufelsberg: lod2.pkl (gebaeude_lesen.py) -> out/gebaeude.glb, out/kollision.json, out/gebaeude.json
# Vorbild daten/40_gebaeude.py (Berlin), aber mit Gelaende: Waende reichen 0,5 m unter das DGM, jede Wand-Ecke traegt
# ihre Fusshoehe (_SOCKEL), Kollision mit absoluten Hoehen. Koordinaten wie umrechnung.py (keine Drehung).
# Radome: Turm-Teil U10EOy fehlt ganz (Baustein Station), die Kuppel-Zylinder West, Ost, Britischer Turm und die
# kleine Kuppel sind bei Kugelmitte - halber Radius gekappt und oben flach geschlossen.
# Hauptbau (Teil bWqZ2w): Waende je Stueck nach der Hoehe geteilt, Erdgeschoss bis Bezug + 5 m station_wandbild, darueber
# station_skelett (offene Geschosse); u laeuft durchgehend um den Grundriss (Wandbilder und Stuetzen gehen um die Ecken).
# Siedlung und uebrige Bauten im Raster hell verputzt (Berliner Stil raster), Oekowerk am Teufelssee Klinker (rathaus).
# Aufruf auf dem mini in ~/drift/teufelsberg/gebaeude: ~/drift/venv/bin/python gebaeude_bauen.py [hoehe.bin]
import json, pickle, struct, sys, os, hashlib, math
from collections import defaultdict, Counter
import numpy as np, shapely
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import make_valid, constrained_delaunay_triangles as cdt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import H0, E0, N0, FEIN, RASTER
OUT = 'out/'; os.makedirs(OUT, exist_ok=True)
HOEHE = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/drift/teufelsberg/boden/hoehe.bin')
UNTER = .5                                    # Waende reichen so weit unter das Gelaende


# ---------------------------------------------------------------- Gelaende (boden/hoehe.bin laut Vertrag)
def entpacken(b):
    assert b[:4] == b'HOEH'
    bw, bh = struct.unpack_from('<II', b, 4); x0, z0, s, v, k = struct.unpack_from('<5f', b, 12)
    d = np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64)
    return (np.cumsum(d, axis=0) % 65536) * np.float64(np.float32(k)) + v, x0, z0, s
if os.path.exists(HOEHE):
    GY, GX0, GZ0, GS = entpacken(open(HOEHE, 'rb').read()); print('Gelaende aus', HOEHE, GY.shape)
else:                                          # Ersatz: DGM1 direkt (gleiche Knoten wie boden_hoehe.py)
    import boden_hoehe as bh_
    d_, EW_, NN_ = bh_.lade_dgm(); GY = bh_.knoten(d_, EW_, NN_) - H0; GX0 = GZ0 = -1024.; GS = 1.; print('Gelaende aus hoehen.npz (Ersatz)')
def gel(x, z):
    """Gelaendehoehe y (bilinear zwischen den Rasterknoten, ausserhalb der Randwert)"""
    x = np.asarray(x, float); z = np.asarray(z, float)
    u = np.clip((x - GX0) / GS, 0, GY.shape[1] - 1.0001); v = np.clip((z - GZ0) / GS, 0, GY.shape[0] - 1.0001)
    i = np.floor(u).astype(int); j = np.floor(v).astype(int); fu = u - i; fv = v - j
    return GY[j, i] * (1 - fu) * (1 - fv) + GY[j, i + 1] * fu * (1 - fv) + GY[j + 1, i] * (1 - fu) * fv + GY[j + 1, i + 1] * fu * fv


# ---------------------------------------------------------------- Hilfen
def zufall(i, n=0): return int(hashlib.md5(f'{i}{n}'.encode()).hexdigest()[:8], 16) / 2**32
def pz(g):
    if g is None or g.is_empty: return []
    if g.geom_type == 'Polygon': return [g]
    return [q for x in getattr(g, 'geoms', []) for q in pz(x)]
def gut(p): return p if p.is_valid else make_valid(p)
def poly2(p): return gut(Polygon(p[0][:, [0, 2]], [h[:, [0, 2]] for h in p[1:]]))
def dreiecke(P):
    out = []
    for q in pz(P):
        if q.area < 1e-4: continue
        try: T = cdt(q)
        except Exception: continue
        for t in T.geoms: out.append(np.array(t.exterior.coords)[:3])
    return out


# ---------------------------------------------------------------- LoD2-Teile
obj = pickle.load(open('lod2.pkl', 'rb'))
WEG = ('U10EOy',)                                                          # Turm mit oberster Kuppel: baut der Baustein Station
KAPPE = {'2aobdn': 133.3, 'RpQ1id': 133.3, '2S0Kvv': 127.9, '50003LxK': 123.2}   # NHN der Kuppelbasis (Kugelmitte - 1/2 Radius)
def kennung(o, liste): return next((k for k in liste if o['id'].endswith(k)), None)
TURMFLAECHE = unary_union([poly2(p) for o in obj if kennung(o, WEG) for p in o['boden']])
obj = [o for o in obj if not kennung(o, WEG)]
def ableiten(o):
    o['fp'] = unary_union([poly2(p).buffer(0) for p in (o['boden'] or o['dachfl'])])
    o['g'] = min(p[0][:, 1].min() for p in (o['boden'] or o['dachfl']))
    k = kennung(o, KAPPE); o['kappe'] = KAPPE[k] - H0 if k else None
    D = []
    for p in o['dachfl']:
        r = p[0]; P = poly2(p)
        if P.area < .05: continue
        c = r.mean(0); _, _, vt = np.linalg.svd(r - c); N = vt[2] * (1 if vt[2][1] > 0 else -1)
        if N[1] < .02: continue
        D.append((P, c, N, r[:, 1].min(), r[:, 1].max(), p))
    o['ebenen'] = D
    o['top'] = o['kappe'] if o['kappe'] is not None else max((d[4] for d in D), default=o['g'] + max(o['hoehe'], 2.5))
    o['traufe'] = o['kappe'] if o['kappe'] is not None else min((d[3] for d in D), default=o['top'])
for o in obj: ableiten(o)


# Kleine Teile unter geschlossenem Kronendach: Dort stammt die LoD2-Hoehe vom Laub (im Luftbild ist kein Dach zu sehen,
# NDVI im Grundriss wie Wald). Solche Teile werden auf 3,5 m ueber ihrem Boden gestaucht (Dachform bleibt), nachempfunden.
KRONE_MAX_M2, KRONE_HOCH, KRONE_NDVI, HUETTE = 150., 6., .25, 3.5
# Laubanteil im Grundriss ab 85 %, oder ab 70 % bei mehr als 14 m Hoehe (darunter: teilweise beschattete echte Haeuser, gesehen 23.12.)
def unter_krone(anteil, hoehe): return anteil >= .85 or (anteil >= .7 and hoehe > 14)
NDVI = None
def ndvi_raster():
    """NDVI des TrueDOP 2025 in 1 m ueber dem Rasterbereich (Zeile = z + 1024, Spalte = x + 1024), sparsam gelesen"""
    import glob, rasterio
    from rasterio.windows import from_bounds
    from rasterio.enums import Resampling
    rot = np.zeros((2048, 2048), 'f4'); nir = np.zeros((2048, 2048), 'f4')
    with rasterio.Env(GDAL_CACHEMAX=128):
        for f in sorted(glob.glob(os.path.expanduser('~/drift/teufelsberg/roh/dop20rgbi_33_*_2_be_2025.jp2'))):
            with rasterio.open(f) as r:
                b = r.bounds; ea, eb = max(b.left, E0 - 1024), min(b.right, E0 + 1024); na, nb = max(b.bottom, N0 - 1024), min(b.top, N0 + 1024)
                if ea >= eb or na >= nb: continue
                w, h = int(round(eb - ea)), int(round(nb - na)); c0, r0 = int(round(ea - (E0 - 1024))), int(round((N0 + 1024) - nb))
                a = r.read([1, 4], window=from_bounds(ea, na, eb, nb, r.transform), out_shape=(2, h, w), resampling=Resampling.average).astype('f4')
                rot[r0:r0 + h, c0:c0 + w] = a[0]; nir[r0:r0 + h, c0:c0 + w] = a[1]
    return (nir - rot) / np.maximum(nir + rot, 1)
def kronenanteil(P):
    global NDVI
    from rasterio.features import geometry_mask
    from rasterio.transform import Affine
    if NDVI is None: NDVI = ndvi_raster()
    Q = P.buffer(-.4)
    if Q.is_empty or Q.area < 1: Q = P
    m = ~geometry_mask([Q], NDVI.shape, Affine(1, 0, -1024, 0, 1, -1024), all_touched=Q.area < 6)
    return float((NDVI[m] > KRONE_NDVI).mean()) if m.sum() else 0.
KRONE = []
if os.path.isdir(os.path.expanduser('~/drift/teufelsberg/roh')):
    for o in obj:
        c = o['fp'].centroid
        if o['kappe'] is not None or not (o['fp'].area < KRONE_MAX_M2 and o['top'] - o['g'] > KRONE_HOCH) or (-140 < c.x < 50 and -170 < c.y < 70): continue
        a_ = kronenanteil(o['fp'])
        if not unter_krone(a_, o['top'] - o['g']): continue
        f = HUETTE / (o['top'] - o['g']); g = o['g']
        for art in ('wand', 'dachfl', 'boden', 'schluss'):
            for p in o[art]:
                for r in p: r[:, 1] = g + (r[:, 1] - g) * f
        KRONE.append((o['id'][-8:], round(float(o['top'] - g), 1), round(a_, 2))); ableiten(o)
print('Unter Kronendach gestaucht', len(KRONE), KRONE[:12])
print('Teile', len(obj), 'gekappt', [(o['id'][-8:], round(o['kappe'] + H0, 1)) for o in obj if o['kappe'] is not None])
assert sum(o['kappe'] is not None for o in obj) == 4, 'Kuppelteile nicht gefunden'


def dachhoehe(o, x, z):
    if o['kappe'] is not None: return o['kappe']
    best = None; pt = Point(x, z)
    for P, c, N, y0, y1, _ in o['ebenen']:
        if P.distance(pt) < .3:
            y = c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]; y = min(max(y, y0), y1); best = y if best is None else max(best, y)
    return best if best is not None else o['traufe']


TEILBAUM = STRtree([o['fp'] for o in obj])
# ---------------------------------------------------------------- Gebaeude: Lage, Kachel, Stil, Farbe
EL = defaultdict(list)
for o in obj: EL[o['elter']].append(o)
STATION = box(-140, -170, 50, 70)                                         # Hochplateau mit der Abhoerstation
# Stile der Station nach Fotos vom Ort (Poly Haven teufelsberg_ground_1/_2/_roof/_inner, Commons):
# Blechverkleidung (Britischer Turm hell gewellt, Bloecke am Hauptbau dunkel blaugrau), Sichtbeton am Hauptbau,
# helle, bemalte Putz-/Mauerflaechen der Flachbauten im Hof.
HAUPTBAU, EG_HOEHE = 'bWqZ2w', 5.0                                         # Hauptbau: Teilung Erdgeschoss/Skelett ueber dem Bezug
STIL_TEIL = {'bWqZ2w': 'station_skelett', '2S0Kvv': 'station_blech', '50003LxK': 'station_blech', '50003Vwa': 'station_blech', '3mX8bd': 'station_blech', 'bj0fKQ': 'station_blech',
             'zdebyW': 'station_putz', '9G5GrJ': 'station_putz'}
STIL_GEB = {'50003R0E': 'station_putz', '500039hM': 'station_putz', '50003C8V': 'station_putz', '50003EXf': 'station_beton', '50003TaW': 'station_beton'}
# Tönung (linearer Faktor, wird als Eckenfarbe / 1,25 gespeichert): Blech hell (Britischer Turm), dunkel blaugrau (Bloecke)
TOENUNG = {'3mX8bd': (.16, .22, .36), 'bj0fKQ': (.17, .23, .37), '50003LxK': (.86, .34, .62), '50003Vwa': (.8, .8, .78), '2S0Kvv': (1.02, 1.03, 1.05)}
# Berliner Stile fuer Siedlung und Einzelhaeuser (Faktoren zur Grundfarbe des Moduls wie 40_gebaeude.py)
GRUND = {'altbau': (206, 194, 168), 'stein': (190, 180, 158), 'band': (186, 186, 180), 'raster': (205, 197, 180)}
ZIEL = {'altbau': [(226, 214, 184), (220, 206, 172), (214, 190, 142), (226, 212, 166), (224, 221, 211), (222, 218, 206), (196, 193, 184), (214, 182, 162), (212, 198, 168), (230, 224, 206), (236, 232, 222), (204, 196, 180)],
        'stein': [(198, 184, 154), (214, 204, 182), (172, 169, 162), (206, 192, 164), (184, 176, 160)],
        'band': [(222, 222, 217), (196, 196, 192), (204, 196, 180), (186, 190, 194)],
        'raster': [(222, 216, 202), (212, 203, 184), (226, 224, 218), (214, 204, 182), (230, 222, 200), (218, 206, 182), (204, 200, 190), (226, 214, 190)]}   # heller Putz
licht = lambda c: np.where(np.array(c) / 255 <= .04045, np.array(c) / 255 / 12.92, ((np.array(c) / 255 + .055) / 1.055) ** 2.4)
TOENE = {k: [tuple(licht(c) / licht(GRUND[k])) for c in v] for k, v in ZIEL.items()}
TOENE['rathaus'] = [(1., 1., 1.), (.94, .9, .88), (1.04, 1.02, .98), (.9, .9, .9)]                   # Klinker (Faktoren wie Berlins FREI)
OEKOWERK = ('50003MbD', '50003LdC', '50003Jyt', '50003MYc', '50003EAs', '50003Fm5')   # ehem. Wasserwerk Teufelssee (Funktion 2111) und Nebenbauten
MOD = {'altbau': (17., 15.6, 5, 4), 'stein': (17.5, 17.5, 5, 5), 'band': (18.9, 17.5, 14, 5),
       'station_beton': (20., 20., 5, 1), 'station_blech': (20., 20., 10, 1), 'station_putz': (20., 20., 4, 1),
       'station_skelett': (40., 12.5, 8, 1), 'station_wandbild': (80., 5., 16, 1), 'raster': (17.4, 17.5, 6, 5), 'rathaus': (16.8, 18., 4, 3)}
V0 = {'station_skelett': EG_HOEHE}                                         # Modul beginnt so hoch ueber dem Bezug
if os.path.exists('fassaden_berlin.json'):                               # echte Modulmasse aus assets/fassaden/fassaden.json
    for k, v in json.load(open('fassaden_berlin.json')).items():
        if k in MOD: MOD[k] = (v['breite_m'], v['hoehe_m'], v['achsen'], v['geschosse'])
if os.path.exists('fassaden_station.json'):
    for k, v in json.load(open('fassaden_station.json')).items():
        if k in MOD: MOD[k] = (v['breite_m'], v['hoehe_m'], v['achsen'], v['geschosse'])
WOHN = ('1000', '1010', '1020', '1021', '1022', '1024', '1110', '1120', '1121', '1130', '1131', '1210', '1220', '1310')
NEBEN = ('2460', '2461', '2463', '2464', '2465', '2723', '2720', '2721', '2741', '2612', '2523', '2081', '1610', '2513', '2143', '9998', '2070', '2000')
INFO = {}
for e, os_ in EL.items():
    U = unary_union([o['fp'].buffer(.03, join_style=2) for o in os_]).buffer(-.03, join_style=2)
    m = U.centroid; fl = U.area; haupt = max(os_, key=lambda o: o['fp'].area); f = haupt['func'][-4:]
    H = max(o['top'] - o['g'] for o in os_); Ht = max(o['traufe'] - o['g'] for o in os_)
    st = STIL_GEB.get(kennung({'id': e}, STIL_GEB)) if m.within(STATION) or kennung({'id': e}, STIL_GEB) else None
    r = zufall(e)
    if st is None:
        flach = sum(o['fp'].area for o in os_ if o['dach'] == '1000') / max(fl, 1) > .5
        if kennung({'id': e}, OEKOWERK): st = 'rathaus'                     # Klinker
        elif f in WOHN: st = 'raster'                                       # Siedlungshaeuser hell verputzt (keine Berliner Altbau-Fassade)
        elif f in NEBEN or fl < 60: st = 'raster'
        elif flach and fl > 400: st = 'band'
        else: st = 'raster' if r < .75 else 'rathaus'
    bx = U.bounds; boden = 'fein' if bx[0] >= FEIN['x0'] + 1 and bx[2] <= FEIN['x1'] - 1 and bx[1] >= FEIN['z0'] + 1 and bx[3] <= FEIN['z1'] - 1 else 'karte'
    INFO[e] = dict(U=U, x=m.x, z=m.y, fl=fl, H=H, Ht=Ht, stil=st, func=f, station=m.within(STATION), boden=boden, kachel=f'{math.floor(m.x / 300)}_{math.floor(m.y / 300)}',
                   neben=(f in NEBEN and fl < 120) or fl < 30)
    if st.startswith('station'): c = np.array((1., 1., 1.)) * (.9 + .14 * zufall(e, 2))
    elif st == 'rathaus': c = np.array(TOENE[st][int(zufall(e, 1) * len(TOENE[st]))])
    else: t = TOENE[st]; c = np.array(t[int(zufall(e, 1) * len(t))]) * (.93 + .1 * zufall(e, 2))
    INFO[e]['farbe'] = c
print('Gebaeude', len(INFO), 'Stile', Counter(i['stil'] for i in INFO.values()), 'Boden', Counter(i['boden'] for i in INFO.values()))


def stil_teil(o):
    k = kennung(o, STIL_TEIL); return STIL_TEIL[k] if k and INFO[o['elter']]['station'] else INFO[o['elter']]['stil']
def farbe_teil(o, st):
    k = kennung(o, TOENUNG); c = np.array(TOENUNG[k]) if k else INFO[o['elter']]['farbe']
    return np.append((np.clip(c, 0, 1.25) / 1.25 * 255).round(), 255).astype(np.uint8)


# Bezugshoehe fuer die Wandtextur je Teil: unteres Zehntel des Gelaendes am Fuss (Graffiti und Sockel beginnen dort)
for o in obj:
    R = o['fp'].boundary; n = max(8, int(R.length / 1.5)); q = [R.interpolate(t, normalized=True) for t in np.linspace(0, 1, n, endpoint=False)]
    t = gel([p.x for p in q], [p.y for p in q]); o['fuss'] = t
    o['bezug'] = float(np.percentile(t, 10)) if len(t) else o['g']
    o['bezug'] = max(o['bezug'], o['g']) if o['g'] > o['bezug'] + 3 else o['bezug']   # aufgestaenderte Teile (Bruecken): eigener Boden

# ---------------------------------------------------------------- Waende
FL = defaultdict(list)            # (kachel, mesh, boden) -> Liste (pos[3,3], nor[3,3], uv[3,2], farbe[4], sockel[3])
stat = Counter()


def wand_teil(o):
    e = o['elter']; i = INFO[e]; st = stil_teil(o); bw, bh, ax, ge = MOD[st]; achse = bw / ax; col = farbe_teil(o, st)
    station = st.startswith('station')
    gh = bh / ge; n_ = max(1, round((o['traufe'] - o['bezug']) / gh)); vs = n_ * gh / max(o['traufe'] - o['bezug'], 1)
    vs = vs if .75 < vs < 1.35 and not station else 1.
    haupt = o['id'].endswith(HAUPTBAU)
    if haupt: RING = max(pz(o['fp']), key=lambda q: q.area).exterior; LR = RING.length   # u durchgehend um den Grundriss
    for poly in o['wand']:
        r = poly[0]
        nn = sum((np.cross(r[k], r[(k + 1) % len(r)]) for k in range(len(r))), np.zeros(3)); h = np.hypot(nn[0], nn[2])
        if h < 1e-6: continue
        n = np.array([nn[0], nn[2]]) / h; d = np.array([n[1], -n[0]]); q = r[:, [0, 2]]; s = q @ d; a = q[s.argmin()]; L = np.ptp(s)   # d = oben x aussen: u laeuft von aussen gesehen nach rechts
        if L < .05: continue
        m = a + d * L / 2
        if o['fp'].buffer(-.01).contains(Point(m + n * .2)) and not o['fp'].buffer(-.01).contains(Point(m - n * .2)): n, d = -n, -d; s = q @ d; a = q[s.argmin()]
        P = gut(Polygon(np.column_stack([q @ d - s.min(), r[:, 1]])))
        for hole in poly[1:]: P = P.difference(gut(Polygon(np.column_stack([hole[:, [0, 2]] @ d - s.min(), hole[:, 1]]))))
        if o['kappe'] is not None: P = P.intersection(box(-1, -1e4, L + 1, o['kappe']))
        if P.is_empty: continue
        # verdeckt: aussen anliegende Nachbarteile (auch Teile, die diesen umschliessen) bis zu ihrer Dachhoehe
        ns = max(1, math.ceil(L / 1.)); ds = L / ns; verdeckt = []; frei = np.ones(ns, bool)
        for k in range(ns):
            sm = (k + .5) * ds; p = a + d * sm + n * .25; pt = Point(p); hn = None
            for j in TEILBAUM.query(pt):
                ob = obj[j]
                if ob is o or not ob['fp'].contains(pt): continue
                y = dachhoehe(ob, *p); hn = y if hn is None else max(hn, y)
            if hn is not None:
                verdeckt.append(box(sm - ds / 2 - .02, -1e4, sm + ds / 2 + .02, hn - .02)); frei[k] = False
        if verdeckt:
            try: P = P.difference(unary_union(verdeckt))
            except Exception: P = P.buffer(0).difference(unary_union(verdeckt).buffer(0))
            P = P.buffer(-.03, join_style=2).buffer(.03, join_style=2)
        if P.is_empty or P.area < .05: stat['verdeckt'] += 1; continue
        # Fuss: bis 0,5 m unter das Gelaende, wo die Wand am Boden steht
        unten = P.bounds[1]; amboden = unten < o['g'] + .3
        if amboden:
            ext = []
            for k in range(ns):
                if not frei[k]: continue
                s0, s1 = k * ds, (k + 1) * ds; ss = np.array([s0, (s0 + s1) / 2, s1]); pp = a[None] + d[None] * ss[:, None]
                t = np.minimum(gel(pp[:, 0], pp[:, 1]), gel(pp[:, 0] + n[0] * .5, pp[:, 1] + n[1] * .5)).min() - UNTER
                if t < unten: ext.append(box(s0 - .01, t, s1 + .01, unten + .05))
            if ext:
                Q = P.intersection(box(-1, unten - .01, L + 1, unten + .06))     # nur unter dem Teil der Wand, der den Boden beruehrt
                if not Q.is_empty:
                    x0_, _, x1_, _ = Q.bounds; E = unary_union(ext).intersection(box(x0_, -1e4, x1_, 1e4))
                    P = unary_union([P, E]); stat['fuss_verlaengert'] += 1
        P = P.simplify(.02)
        if P.is_empty: continue
        blind = (not station) and (i['neben'] or L < achse * .75 or o['traufe'] - o['bezug'] < 2.4)
        k_ = (max(1, round(L / achse)) * achse / L) if not blind and not station else 1.
        col_ = col.copy(); col_[3] = 190 if blind else 255
        teile = [(P, st)]; u0 = 0.
        if haupt:                                                         # Hauptbau: Erdgeschoss (Wandbilder) und offene Geschosse darueber
            p0 = RING.project(Point(a)); p1 = RING.project(Point(a + d * min(L, 2.) * .5)); mit = (p1 - p0) % LR < LR / 2
            u0 = p0 if mit else LR - p0; stat['hauptbau_' + ('mit' if mit else 'gegen') + '_ring'] += 1
            ys_ = o['bezug'] + EG_HOEHE; P = gut(P)
            teile = [(P.intersection(box(-1, -1e4, L + 1, ys_)), 'station_wandbild'), (P.intersection(box(-1, ys_, L + 1, 1e4)), 'station_skelett')]
        for PP, st_ in teile:
            bw_, bh_ = MOD[st_][:2]; v0 = V0.get(st_, 0.)
            for t in dreiecke(PP):
                s_, y = t[:, 0], t[:, 1]; pos = np.column_stack([a[0] + d[0] * s_, y, a[1] + d[1] * s_])
                u = (u0 + s_) * k_ / bw_; v = (y - o['bezug'] - v0) * vs / bh_
                sock = gel(pos[:, 0], pos[:, 2]) if amboden else np.full(3, unten)
                N = np.array([n[0], 0, n[1]])
                if np.cross(pos[1] - pos[0], pos[2] - pos[0]) @ N < 0: pos, u, v, sock = pos[::-1], u[::-1], v[::-1], sock[::-1]
                FL[(i['kachel'], 'wand_' + st_, i['boden'])].append((pos, np.tile(N, (3, 1)), np.column_stack([u, v]), col_, sock)); stat['wanddreiecke'] += 1


for o in obj:
    if o['wand']: wand_teil(o)
print('Waende', dict(stat))

# ---------------------------------------------------------------- Daecher (UV = Meter x,z, Luftbild laut boden.json)
weiss = np.array([255] * 4, np.uint8); ds_ = Counter()
def dach(i, pos, N, name='dach'):
    pos = np.array(pos, float)
    if np.cross(pos[1] - pos[0], pos[2] - pos[0]) @ N < 0: pos = pos[::-1]
    FL[(i['kachel'] if name == 'dach' else name, 'dach', i['boden'])].append((pos, np.tile(N, (3, 1)), pos[:, [0, 2]], weiss, pos[:, 1])); ds_[name] += 1
HAUPTDACH = 'bWqZ2w'
for o in obj:
    i = INFO[o['elter']]
    if o['kappe'] is not None:                                            # Kuppelzylinder: flacher Deckel an der Kuppelbasis
        for t in dreiecke(o['fp']): dach(i, np.column_stack([t[:, 0], np.full(3, o['kappe']), t[:, 1]]), np.array([0, 1., 0]))
        continue
    for P, c, N, y0, y1, p in o['ebenen']:
        hy = lambda x, z, c=c, N=N: c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]
        if o['id'].endswith(HAUPTDACH) and not TURMFLAECHE.is_empty:       # unter dem Turm: eigener Knoten (Luftbild zeigt dort den Radom)
            for t in dreiecke(P.intersection(TURMFLAECHE)): dach(i, np.column_stack([t[:, 0], [min(max(hy(x, z), y0), y1) for x, z in t], t[:, 1]]), N, 'turmboden')
            P = P.difference(TURMFLAECHE)
        for t in dreiecke(P): dach(i, np.column_stack([t[:, 0], [min(max(hy(x, z), y0), y1) for x, z in t], t[:, 1]]), N)
# Attika auf grossen Flachdaechern der Station (0,4 m hoch, 0,25 m breit), Waende darueber hinaus ohne Attika
for o in obj:
    i = INFO[o['elter']]
    if not i['station'] or o['kappe'] is not None or o['dach'] != '1000' or o['fp'].area < 60: continue
    y = o['top']; P = o['fp'].simplify(.05)
    for Q in pz(P.difference(P.buffer(-.25, join_style=2))):
        for t in dreiecke(Q): dach(i, np.column_stack([t[:, 0], np.full(3, y + .4), t[:, 1]]), np.array([0, 1., 0]))
        for R in [Q.exterior] + list(Q.interiors):
            c = np.array(R.coords)
            for p, q in zip(c[:-1], c[1:]):
                l = np.hypot(*(q - p))
                if l < .05: continue
                nn = np.array([(q - p)[1], -(q - p)[0]]) / l
                if Q.contains(Point((p + q) / 2 + nn * .02)): nn = -nn
                N = np.array([nn[0], 0, nn[1]]); a_ = [p[0], y, p[1]]; b_ = [q[0], y, q[1]]; c_ = [q[0], y + .4, q[1]]; d_ = [p[0], y + .4, p[1]]
                dach(i, [a_, b_, c_], N); dach(i, [a_, c_, d_], N)
print('Dachdreiecke', dict(ds_))

# ---------------------------------------------------------------- Kollision (absolute Hoehen)
KO = []
def ohne_loch(q):
    if not q.interiors: return [q]
    h = max(q.interiors, key=lambda r: Polygon(r).area).centroid.x; a, b, c, d = q.bounds
    return [r for t in (box(a - 1, b - 1, h, d + 1), box(h, b - 1, c + 1, d + 1)) for k in pz(q.intersection(t)) for r in ohne_loch(k)]
def koll(P, u, o_):
    for q in [r for k in pz(P.simplify(.25)) for r in ohne_loch(k)]:
        if q.area < 1. or o_ - u < .3: continue
        KO.append([[[round(float(x), 1), round(float(z), 1)] for x, z in list(q.exterior.coords)[:-1]], round(float(u), 1), round(float(o_), 1)])
for o in obj:
    GR = o['fp']
    if GR.is_empty: continue
    b = GR.bounds; xs = np.linspace(b[0], b[2], 9); zs = np.linspace(b[1], b[3], 9); X, Z = np.meshgrid(xs, zs)
    unten = min(o['g'], float(gel(X.ravel(), Z.ravel()).min()) - UNTER, float(o['fuss'].min()) - UNTER)
    if o['kappe'] is not None or not o['ebenen'] or all(np.ptp(p[0][:, 1]) < .15 for *_, p in o['ebenen']):
        koll(GR, unten, o['top']); continue
    tr = o['traufe']; koll(GR, unten, tr)
    for P, c, N, y0, y1, p in o['ebenen']:                               # geneigte Daecher in Hoehenstreifen
        if y1 - tr < .6: continue
        n = max(2, math.ceil((y1 - y0) / 2.2)); x0, z0, x1, z1 = P.bounds
        hy = lambda x, z, c=c, N=N: c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]
        g0 = hy(0, 0); gx = hy(1, 0) - g0; gz = hy(0, 1) - g0; gl = math.hypot(gx, gz)
        if gl < 1e-6: koll(P, tr, y0); continue
        ux, uz = gx / gl, gz / gl; px, pz_ = -uz, ux; m0 = px * (x0 + x1) / 2 + pz_ * (z0 + z1) / 2
        for k in range(n):
            ya = y0 + (y1 - y0) * k / n; yb = y0 + (y1 - y0) * (k + 1) / n; sa, sb = (ya - g0) / gl, (yb - g0) / gl; w = 200
            S = Polygon([(ux * s + px * (m0 + v), uz * s + pz_ * (m0 + v)) for s, v in ((sa, -w), (sb, -w), (sb, w), (sa, w))])
            koll(P.intersection(S), tr, (ya + yb) / 2)
json.dump(KO, open(OUT + 'kollision.json', 'w'), separators=(',', ':'))
print('Kollision', len(KO), 'Prismen')

# ---------------------------------------------------------------- GLB (wie Berlin: KHR_mesh_quantization, Normale int8, Farbe uint8) + _SOCKEL
J = dict(asset=dict(version='2.0', generator='drift-fpv daten/teufelsberg/gebaeude_bauen.py', copyright='Geoportal Berlin / LoD2, DGM1, dl-de/zero-2-0'),
         extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'], scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[])
bin_ = bytearray(); mats = {}
def bv(a, t):
    while len(bin_) % 4: bin_.append(0)
    o = len(bin_); bin_.extend(a.tobytes()); d = dict(buffer=0, byteOffset=o, byteLength=a.nbytes, target=t)
    if t == 34962 and a.ndim > 1: d['byteStride'] = max(4, a.dtype.itemsize * a.shape[1])
    J['bufferViews'].append(d); return len(J['bufferViews']) - 1
def acc(a, ct, ty, t=34962, **k): J['accessors'].append(dict(bufferView=bv(a, t), componentType=ct, count=len(a), type=ty, **k)); return len(J['accessors']) - 1
ntri = nv = 0; tabelle = []; namen = Counter((k, m) for (k, m, b) in FL)
for (k, m, b), T in sorted(FL.items()):
    pos = np.vstack([t[0] for t in T]).astype(np.float32); nor = np.vstack([t[1] for t in T]); uv = np.vstack([t[2] for t in T]).astype(np.float32)
    col = np.repeat(np.array([t[3] for t in T]), 3, 0); so = np.concatenate([t[4] for t in T]).astype(np.float32)
    nq = np.zeros((len(nor), 4), np.int8); nq[:, :3] = np.round(nor / np.linalg.norm(nor, axis=1, keepdims=True) * 127)
    key = np.hstack([np.round(pos * 200).astype(np.int64), nq.astype(np.int64), np.round(uv * 2000).astype(np.int64), col.astype(np.int64), np.round(so * 100).astype(np.int64)[:, None]])
    _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    I = inv.reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    pos, nq, uv, col, so = pos[ix], nq[ix], uv[ix], col[ix], so[ix]
    if m not in mats: mats[m] = len(J['materials']); J['materials'].append(dict(name=m, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=.9)))
    at = dict(POSITION=acc(pos, 5126, 'VEC3', min=pos.min(0).tolist(), max=pos.max(0).tolist()), NORMAL=acc(nq, 5120, 'VEC3', normalized=True), TEXCOORD_0=acc(uv, 5126, 'VEC2'))
    if m != 'dach': at['COLOR_0'] = acc(col, 5121, 'VEC4', normalized=True); at['_SOCKEL'] = acc(so.reshape(-1, 1), 5126, 'SCALAR')
    ii = I.astype(np.uint16 if len(pos) < 65535 else np.uint32).reshape(-1, 1); idx = acc(ii, 5123 if ii.dtype == np.uint16 else 5125, 'SCALAR', 34963)
    n = f'{m}__{k}' + ('_karte' if namen[(k, m)] > 1 and b == 'karte' else '')
    J['meshes'].append(dict(name=n, primitives=[dict(attributes=at, indices=idx, material=mats[m])])); J['nodes'].append(dict(name=n, mesh=len(J['meshes']) - 1, extras=dict(boden=b)))
    J['scenes'][0]['nodes'].append(len(J['nodes']) - 1); ntri += len(I); nv += len(pos); tabelle.append((n, len(I), b))
while len(bin_) % 4: bin_.append(0)
J['buffers'] = [dict(byteLength=len(bin_))]; js = json.dumps(J, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
with open(OUT + 'gebaeude.glb', 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bin_)
print('Dreiecke', ntri, 'Ecken', nv, 'Knoten', len(J['nodes']), 'GLB MB', round(os.path.getsize(OUT + 'gebaeude.glb') / 1e6, 2), 'Kollision MB', round(os.path.getsize(OUT + 'kollision.json') / 1e6, 2))
for t in tabelle: print('  ', t)
stile = sorted({m[5:] for (k, m, b) in FL if m.startswith('wand_')})
json.dump(dict(stile=stile, berliner_stile=[s for s in stile if not s.startswith('station')], kronendach_gestaucht=KRONE, gekappt={o['id']: round(o['kappe'] + H0, 1) for o in obj if o['kappe'] is not None},
               weggelassen=list(WEG), knoten=[dict(name=n, dreiecke=t, boden=b) for n, t, b in tabelle],
               station={e[-8:]: i['stil'] for e, i in INFO.items() if i['station']}), open(OUT + 'gebaeude.json', 'w'), indent=1, ensure_ascii=False)
print('Stile im GLB', stile)
# Umrisse je Teil fuer die Lagekontrolle (gebaeude_kontrolle.py)
json.dump([dict(id=o['id'][-8:], stil=stil_teil(o), kappe=o['kappe'] is not None, top=round(float(o['top']), 2),
                ringe=[[[round(float(x), 2), round(float(z), 2)] for x, z in R.coords] for q in pz(o['fp']) for R in [q.exterior] + list(q.interiors)]) for o in obj]
          + [dict(id='U10EOy', stil='weg', kappe=False, top=0, ringe=[[[round(float(x), 2), round(float(z), 2)] for x, z in R.coords] for q in pz(TURMFLAECHE) for R in [q.exterior]])],
          open(OUT + 'umrisse.json', 'w'), separators=(',', ':'))
