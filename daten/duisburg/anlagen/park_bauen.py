# Nachbesserung Anlagen (24.12.), Park ohne Fotonetz: Hallen aus LoD2 und Bauwerke aus dem Laser als saubere Blöcke für den ganzen Park außerhalb des
# Kerns (der Kern bleibt bei den Heldenbauten: helden/hallen.glb). Kopie von daten/duisburg/helden/hallen_bauen.py (selbst Kopie von gebaeude_bauen.py;
# Wände, Dächer mit Luftbild, Kollision unverändert). Geändert:
#   - Auswahl: die LoD2-Teile, die gebaeude_bauen.py im Park weglässt (Anlagen-Grundrisse, Mesh-Zone), deren Mitte NICHT im Kern liegt, ohne Kran und
#     Brücken (53001_*) und ohne Teile, die zu mehr als 60 % in einem Heldengrundriss liegen; dazu die Blöcke aus park_bloecke.py (Laserpunkte:
#     Möllerbunker, Bunkertaschen, Mauern, Kran „Krokodil“, Rohr- und Bandbrücken, Becken), auch im Kern zwischen den Helden.
#   - Blöcke: Stil band ohne Fensterraster, massive Teile in Betontönen, aufgeständerte in Rost- und Stahltönen
#   - Kacheln 150 m (Sichtkegel), Prismen mit Namen (Hallen „Gebäude“ wie im Umland, Blöcke nach der Lage), landbare Kronen (flach, ≥ 4 m²)
# Aufruf auf dem Mac mini in einem eigenen Ordner mit lod2.pkl (und fassaden_berlin.json) aus ~/drift/roh/duisburg/umland/gebaeude:
#   ~/drift/venv/bin/python -I park_bauen.py <hoehe.bin> <helden.json> <bloecke.pkl>   → out/gebaeude.glb, out/kollision.json, out/landbar.json, out/gebaeude.json
import json, pickle, struct, sys, os, hashlib, math, glob
from collections import defaultdict, Counter
import numpy as np, shapely
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import make_valid, constrained_delaunay_triangles as cdt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # umrechnung.py liegt in daten/duisburg/
from umrechnung import H0, E0, N0, FEIN, RASTER
OUT = 'out/'; os.makedirs(OUT, exist_ok=True)
ROH = os.path.expanduser('~/drift/roh/duisburg/')
HOEHE = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/drift/wt/duisburg/assets/duisburg/boden/hoehe.bin')
UNTER = .5                                    # Waende reichen so weit unter das Gelaende
KACHEL = 150.                                 # Kachel der Knoten <mesh>__<kx>_<kz> (Sichtkegel schneidet ganze Kacheln weg)


# ---------------------------------------------------------------- Gelaende (boden/hoehe.bin laut Vertrag, sonst DGM1 direkt)
def entpacken(b):
    assert b[:4] == b'HOEH'
    bw, bh = struct.unpack_from('<II', b, 4); x0, z0, s, v, k = struct.unpack_from('<5f', b, 12)
    d = np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64)
    return (np.cumsum(d, axis=0) % 65536) * np.float64(np.float32(k)) + v, x0, z0, s
def dgm_knoten():
    """Ersatz ohne hoehe.bin: Knoten auf ganzen Metern x/z -1024..1024 = Mittel der vier DGM1-Zellen (wie hoehe.bin)"""
    import rasterio
    M = np.full((3000, 3000), np.nan, np.float32)                         # Zellen E 344000..347000, N 5707000..5704000 (Zeile 0 = Norden)
    for e in range(344, 347):
        for n in range(5704, 5707):
            f = glob.glob(ROH + f'dgm1/dgm1_32_{e}_{n}_1_nw_*.tif')[0]
            with rasterio.open(f) as d: a = d.read(1)
            M[(5707 - n - 1) * 1000:(5707 - n) * 1000, (e - 344) * 1000:(e - 343) * 1000] = a
    # Knoten x (E = E0 + x) liegt zwischen Zellspalte c-1 und c mit c = E - 344000; z (N = N0 - z) zwischen Zeile r-1 und r mit r = 5707000 - N
    c = int(E0 - 1024 - 344000); r = int(5707000 - (N0 + 1024))
    A = M[r - 1:r + 2049, c - 1:c + 2049]
    return (A[:-1, :-1] + A[1:, :-1] + A[:-1, 1:] + A[1:, 1:]) / 4 - H0
if os.path.exists(HOEHE):
    GY, GX0, GZ0, GS = entpacken(open(HOEHE, 'rb').read()); GELAENDE = HOEHE; print('Gelaende aus', HOEHE, GY.shape)
else:
    GY = dgm_knoten().astype(np.float64); GX0 = GZ0 = -1024.; GS = 1.; GELAENDE = 'DGM1-Kacheln (Ersatz)'; print('Gelaende aus DGM1 (Ersatz, hoehe.bin fehlt)', GY.shape)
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


# ---------------------------------------------------------------- LoD2-Teile, ohne Anlagen
obj = pickle.load(open('lod2.pkl', 'rb'))
ERSETZT, ANL_UMRISSE, ANL_QUELLE = set(), [], []
for f in (os.path.expanduser('~/drift/wt/duisburg/assets/duisburg/anlagen/anlagen.json'), ROH + 'anlagen/anlagen.json'):
    try: ERSETZT |= set(json.load(open(f)).get('ersetzt_lod2') or [])
    except Exception: pass
ANL_QUELLE.append('ersetzt_lod2 (%d)' % len(ERSETZT))
try:
    for g in json.load(open(ROH + 'anlagen/grundrisse.json')):
        P = gut(Polygon(g['umriss']))
        if P.area > 1: ANL_UMRISSE.append(P)
    ANL_QUELLE.append('grundrisse.json (%d Umrisse)' % len(ANL_UMRISSE))
except Exception as x:
    print('grundrisse.json fehlt:', x)
try:
    zr = json.load(open(ROH + 'anlagen/schnitt/zone.json'))['zone_utm']
    for r in zr: ANL_UMRISSE.append(gut(Polygon([(e - E0, N0 - n) for e, n in r])))
    ANL_QUELLE.append('Mesh-Zone (%d Ring, %.1f ha)' % (len(zr), sum(Polygon(r).area for r in zr) / 1e4))
except Exception as x:
    print('zone.json fehlt:', x)
ANL_QUELLE = ', '.join(ANL_QUELLE)
ANL = unary_union(ANL_UMRISSE) if ANL_UMRISSE else None
WEG_FUNK = ('51002_1330',)                                                 # Kran Krokodil: LoD2-Quader 87 x 57 x 32 m um ein offenes Portal
def fp_von(o): return unary_union([poly2(p).buffer(0) for p in (o['boden'] or o['dachfl'])])
weg = Counter()
def bleibt(o):
    if o['id'] in ERSETZT or o['elter'] in ERSETZT: weg['ersetzt_lod2'] += 1; return False
    if o['func'] in WEG_FUNK: weg['kran'] += 1; return False
    if ANL is not None:
        P = fp_von(o)
        if P.area > 0 and P.intersection(ANL).area > .5 * P.area: weg['grundrisse'] += 1; return False
    return True
# Auswahl: was gebaeude_bauen.py im Park weglässt, außerhalb des Kerns (dort helden/hallen.glb) und ohne Heldenbauten; dazu die Laserblöcke
HELDEN = json.load(open(sys.argv[2]))
KERN = gut(Polygon(HELDEN['kern']['umriss']))
HELD_GR = unary_union([gut(Polygon(g['umriss'])) for g in HELDEN.get('grundrisse', [])])
def halle(o):
    if bleibt(o): return False
    if o['func'] in WEG_FUNK or o['func'].startswith('53001'): return False
    P = fp_von(o)
    if P.is_empty or KERN.contains(P.centroid): return False
    if P.intersection(HELD_GR).area > .6 * P.area: weg['held'] += 1; return False
    return True
obj = [o for o in obj if halle(o)]
print('Hallen im Park außerhalb des Kerns:', len(obj), 'Teile', Counter(o['func'] for o in obj).most_common(8))
LASER = pickle.load(open(sys.argv[3], 'rb'))
for o in LASER:
    o['boden'] = [[np.asarray(r, float) for r in p] for p in o['boden']]; o['dachfl'] = [[np.asarray(r, float) for r in p] for p in o['dachfl']]
    o['wand'] = [[np.asarray(r, float) for r in p] for p in o['wand']]
obj += LASER
print('Laserblöcke:', len(LASER), Counter(o['art'] for o in LASER))
print('Anlagen:', ANL_QUELLE, '; weggelassen', dict(weg), '; bleiben', len(obj), 'Teile')


def ableiten(o):
    o['fp'] = fp_von(o)
    o['g'] = min(p[0][:, 1].min() for p in (o['boden'] or o['dachfl']))
    D = []
    for p in o['dachfl']:
        r = p[0]; P = poly2(p)
        if P.area < .05: continue
        c = r.mean(0); _, _, vt = np.linalg.svd(r - c); N = vt[2] * (1 if vt[2][1] > 0 else -1)
        if N[1] < .02: continue
        D.append((P, c, N, r[:, 1].min(), r[:, 1].max(), p))
    o['ebenen'] = D
    o['top'] = max((d[4] for d in D), default=o['g'] + max(o['hoehe'], 2.5))
    o['traufe'] = min((d[3] for d in D), default=o['top'])
for o in obj: ableiten(o)
obj = [o for o in obj if not o['fp'].is_empty and o['fp'].area > .2]


def dachhoehe(o, x, z):
    best = None; pt = Point(x, z)
    for P, c, N, y0, y1, _ in o['ebenen']:
        if P.distance(pt) < .3:
            y = c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]; y = min(max(y, y0), y1); best = y if best is None else max(best, y)
    return best if best is not None else o['traufe']


# Gelaende am Fuss je Teil (Rand alle 1,5 m), schwebende Teile (Bruecken, Hochstrassen, Teile auf Stuetzen): Boden > 2 m ueber dem Gelaende
for o in obj:
    R = o['fp'].boundary; n = max(8, int(R.length / 1.5)); q = [R.interpolate(t, normalized=True) for t in np.linspace(0, 1, n, endpoint=False)]
    t = gel([p.x for p in q], [p.y for p in q]); o['fuss'] = t
    o['schwebt'] = bool(o['func'].startswith('53001') or o['g'] > float(np.median(t)) + 2.0)
    o['bezug'] = float(np.percentile(t, 10)) if len(t) else o['g']
    if o['schwebt'] or o['g'] > o['bezug'] + 3: o['bezug'] = o['g']     # aufgestaenderte Teile: eigener Boden
TEILBAUM = STRtree([o['fp'] for o in obj])


# ---------------------------------------------------------------- Park (OSM-Relation 9487766) fuer die Huettenbauten
PARK = None
try:
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, 25832, always_xy=True)
    J = json.load(open(ROH + 'osm/park.json')); el = J['elements'] if isinstance(J, dict) else J
    nodes = {e['id']: (e['lon'], e['lat']) for e in el if e['type'] == 'node' and 'lat' in e}
    ways = {e['id']: e for e in el if e['type'] == 'way'}
    for e in el:
        if e['type'] == 'relation' and e['id'] == 9487766:
            ringe = []
            for m in e.get('members', []):
                if m['type'] == 'way' and m['ref'] in ways and m.get('role', 'outer') in ('outer', ''):
                    ll = [nodes[k] for k in ways[m['ref']].get('nodes', []) if k in nodes]
                    if len(ll) > 1:
                        E, N = tr.transform(*np.array(ll).T); ringe.append(LineString(np.c_[E - E0, N0 - N]))
            from shapely.ops import polygonize, linemerge
            PARK = unary_union(list(polygonize(linemerge(unary_union(ringe)))))
    print('Park', 'gefunden, Flaeche %.1f ha' % (PARK.area / 1e4) if PARK is not None and not PARK.is_empty else 'nicht gefunden')
except Exception as x:
    print('Park nicht lesbar:', x)
if PARK is None or PARK.is_empty: PARK = box(-260, -700, 1000, 260)      # Ersatz: grob die Huettenflaeche


# ---------------------------------------------------------------- Gebaeude: Lage, Kachel, Stil, Farbe
EL = defaultdict(list)
for o in obj: EL[o['elter']].append(o)
# Zielfarben der Wand (sRGB), gespeichert als Faktor zur Grundfarbe des Moduls / 1,25 (der Shader nimmt ihn wieder mal 1,25), wie Berlin.
GRUND = {'altbau': (206, 194, 168), 'platte': (178, 172, 160), 'band': (186, 186, 180), 'raster': (205, 197, 180)}
ZIEL = {'altbau': [(226, 214, 184), (220, 206, 172), (214, 190, 142), (224, 221, 211), (222, 218, 206), (196, 193, 184), (214, 182, 162), (196, 150, 122), (212, 198, 168), (230, 224, 206)],
        'platte': [(222, 221, 214), (196, 194, 188), (176, 174, 168), (206, 195, 170), (220, 204, 160), (186, 178, 162), (230, 228, 220)],
        'band': [(222, 222, 217), (196, 196, 192), (170, 160, 146), (204, 196, 180), (132, 134, 136), (186, 190, 194), (150, 158, 160)],
        # Ruhrgebiet: viel heller Putz, dazu Klinker und Backstein (rotbraun bis dunkelbraun) der Siedlungen
        'raster': [(212, 203, 184), (198, 187, 166), (222, 216, 202), (226, 224, 218), (206, 190, 160), (176, 166, 150), (140, 138, 134),
                   (168, 122, 100), (150, 92, 70), (134, 82, 64), (158, 104, 80), (120, 84, 70)]}
licht = lambda c: np.where(np.array(c) / 255 <= .04045, np.array(c) / 255 / 12.92, ((np.array(c) / 255 + .055) / 1.055) ** 2.4)
TOENE = {k: [tuple(licht(c) / licht(GRUND[k])) for c in v] for k, v in ZIEL.items()}
TOENE['rathaus'] = [(1., 1., 1.), (.94, .9, .88), (1.04, 1.02, .98), (.9, .9, .9), (.84, .8, .8)]      # Backstein (Faktoren wie Teufelsberg)
TOENE['kirche'] = [(.86, .90, .92), (.80, .82, .82)]
BLECH = [tuple(licht(c) / licht(GRUND['band'])) for c in ((122, 86, 64), (100, 94, 88), (112, 98, 84), (132, 100, 78))]   # Blech der Werkshallen (sRGB): Rost, Dunkelgrau, Braungrau
BETON = [tuple(licht(c) / licht(GRUND['band'])) for c in ((158, 154, 146), (140, 137, 130), (170, 164, 152), (126, 122, 116))]   # Laserblöcke massiv (Bunker, Mauern): Beton
STAHL = [tuple(licht(c) / licht(GRUND['band'])) for c in ((118, 84, 62), (104, 78, 60), (96, 90, 84), (128, 94, 70))]       # Laserblöcke aufgeständert (Brücken, Kran): Rost, Stahl
MOD = {'altbau': (17., 15.6, 5, 4), 'platte': (18., 16.8, 6, 6), 'band': (18.9, 17.5, 14, 5), 'raster': (17.4, 17.5, 6, 5), 'rathaus': (16.8, 18., 4, 3), 'kirche': (12., 14., 2, 1)}
if os.path.exists('fassaden_berlin.json'):                               # echte Modulmasse aus assets/fassaden/fassaden.json
    for k, v in json.load(open('fassaden_berlin.json')).items():
        if k in MOD: MOD[k] = (v['breite_m'], v['hoehe_m'], v['achsen'], v['geschosse'])
WOHN = ('1000', '1010', '1020', '1021', '1022', '1023', '1024', '1100', '1110', '1120', '1121', '1122', '1123', '1130', '1131', '1210', '1220')
NEBEN = ('1310', '1311', '1312', '1313', '2460', '2461', '2462', '2463', '2464', '2465', '2700', '2720', '2723', '2724', '2726', '2740', '2612', '2523', '2513', '2512', '9998')
KIRCHE = ('3040', '3041', '3043', '3045')
INFO = {}
for e, os_ in EL.items():
    U = unary_union([o['fp'].buffer(.03, join_style=2) for o in os_]).buffer(-.03, join_style=2)
    m = U.centroid; fl = U.area; haupt = max(os_, key=lambda o: o['fp'].area); f = haupt['func'][-4:]; fk = haupt['func']
    H = max(o['top'] - o['bezug'] for o in os_); Ht = max(o['traufe'] - o['bezug'] for o in os_)
    flach = sum(o['fp'].area for o in os_ if o['dach'] == '1000') / max(fl, 1) > .5
    r = zufall(e); park = PARK.contains(m)
    bauwerk = fk.startswith('5')                                         # Bauwerke: Kamine, Silos, Masten, Bruecken, Ueberdachungen
    laser = haupt.get('kachel') == 'laser'
    if laser: st = 'band'                                                 # Laserblöcke: Wand ohne Fenster wie die Werkshallen
    elif bauwerk:
        st = 'rathaus' if fk.endswith('1290') else 'band' if fk.startswith('51003') else 'raster'
    elif f in KIRCHE and H > 9: st = 'rathaus'                            # Kirchen: Backstein (eigener Stil kirche kostet 1,5 MB fuer drei Bauten)
    elif park: st = 'band'                                                 # Kern des Hüttenwerks: Gieß- und Werkshallen sind blechverkleidet (Stil band, dunkle Töne unten), kein Backstein
    elif f in WOHN:
        if flach and Ht > 14: st = 'raster'                               # Hochhaeuser der 60er/70er: Raster (platte kostet 2,1 MB fuer 15 Bauten)
        elif Ht > 10.5: st = 'altbau' if r < .45 else 'raster'
        else: st = 'raster'
    elif f in NEBEN or fl < 60: st = 'raster'
    elif flach and fl > 400: st = 'band'
    elif f.startswith('2'): st = 'band' if (flach and fl > 150) else 'raster'
    elif f.startswith('3'): st = 'raster' if r < .6 else 'altbau' if not flach else 'band'
    else: st = 'raster'
    bx = U.bounds; boden = 'fein' if bx[0] >= FEIN['x0'] + 1 and bx[2] <= FEIN['x1'] - 1 and bx[1] >= FEIN['z0'] + 1 and bx[3] <= FEIN['z1'] - 1 else 'karte'
    # fensterlos: Nebengebaeude, Bauwerke (ausser Silos mit Band), Huettenbauten ohne Geschosse; Kamine mit gerechnetem Backsteinverband
    blind = bauwerk or (f in NEBEN and fl < 120) or fl < 30 or park or laser   # Werkshallen und Blöcke ohne Fensterraster (Blechwand, Beton)
    INFO[e] = dict(U=U, x=m.x, z=m.y, fl=fl, H=H, Ht=Ht, stil=st, func=fk, park=park, boden=boden, kachel=f'{math.floor(m.x / KACHEL)}_{math.floor(m.y / KACHEL)}', blind=blind, laser=laser)
    t = TOENE[st]
    if laser: c = np.array((BETON if haupt['art'] == 'massiv' else STAHL)[int(zufall(e, 1) * 4)]) * (.94 + .08 * zufall(e, 2))   # Beton grau, Stahl rostbraun
    elif st == 'band' and park: c = np.array(BLECH[int(zufall(e, 1) * len(BLECH))]) * (.92 + .1 * zufall(e, 2))   # Werkshallen: Blech rostbraun bis dunkelgrau
    elif st == 'raster' and park: c = np.array(TOENE['raster'][7 + int(zufall(e, 1) * 5)])                      # Huettenbauten: Backsteintoene
    elif st == 'raster' and bauwerk: c = np.array((.62, .62, .6))                                             # Ueberdachungen, Masten: Beton/Blech grau
    elif st == 'band' and bauwerk: c = np.array((.75, .74, .72)) * (.9 + .15 * zufall(e, 2))                   # Silos, Behaelter
    else: c = np.array(t[int(zufall(e, 1) * len(t))]) * (.93 + .1 * zufall(e, 2))
    INFO[e]['farbe'] = c
print('Gebaeude', len(INFO), 'Stile', Counter(i['stil'] for i in INFO.values()), 'Boden', Counter(i['boden'] for i in INFO.values()), 'Park', sum(i['park'] for i in INFO.values()))


def farbe_teil(o):
    c = INFO[o['elter']]['farbe']
    return np.append((np.clip(c, 0, 1.25) / 1.25 * 255).round(), 255).astype(np.uint8)


# ---------------------------------------------------------------- Waende
FL = defaultdict(list)            # (kachel, mesh, boden) -> Liste (pos[3,3], nor[3,3], uv[3,2], farbe[4], sockel[3])
stat = Counter()


def wand_teil(o):
    e = o['elter']; i = INFO[e]; st = i['stil']; bw, bh, ax, ge = MOD[st]; achse = bw / ax; col = farbe_teil(o)
    gh = bh / ge; n_ = max(1, round((o['traufe'] - o['bezug']) / gh)); vs = n_ * gh / max(o['traufe'] - o['bezug'], 1)
    vs = vs if .75 < vs < 1.35 else 1.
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
        if P.is_empty: continue
        # verdeckt: aussen anliegende Nachbarteile (auch Teile, die diesen umschliessen) bis zu ihrer Dachhoehe
        ns = max(1, math.ceil(L / 1.)); ds = L / ns; verdeckt = []; frei = np.ones(ns, bool)
        for k in range(ns):
            sm = (k + .5) * ds; p = a + d * sm + n * .25; pt = Point(p); hn = None
            for j in TEILBAUM.query(pt):
                ob = obj[j]
                if ob is o or not ob['fp'].contains(pt) or ob['schwebt']: continue
                y = dachhoehe(ob, *p); hn = y if hn is None else max(hn, y)
            if hn is not None:
                verdeckt.append(box(sm - ds / 2 - .02, -1e4, sm + ds / 2 + .02, hn - .02)); frei[k] = False
        if verdeckt:
            try: P = P.difference(unary_union(verdeckt))
            except Exception: P = P.buffer(0).difference(unary_union(verdeckt).buffer(0))
            P = P.buffer(-.03, join_style=2).buffer(.03, join_style=2)
        if P.is_empty or P.area < .05: stat['verdeckt'] += 1; continue
        # Fuss: bis 0,5 m unter das Gelaende, wo die Wand am Boden steht (nicht bei schwebenden Teilen)
        unten = P.bounds[1]; amboden = (not o['schwebt']) and unten < o['g'] + .3
        if amboden:
            # je Meter die tiefste Gelaendehoehe am Fuss (Wandlinie und 0,5 m davor) - 0,5 m; benachbarte Meter mit hoechstens 0,3 m
            # Unterschied zu einem Stueck zusammengelegt (flaches Gelaende: ein Rechteck je Wand statt einer Treppe aus Meterstuecken)
            ext = []; st_ = None
            for k in range(ns + 1):
                t = None
                if k < ns and frei[k]:
                    s0, s1 = k * ds, (k + 1) * ds; ss = np.array([s0, (s0 + s1) / 2, s1]); pp = a[None] + d[None] * ss[:, None]
                    t = np.minimum(gel(pp[:, 0], pp[:, 1]), gel(pp[:, 0] + n[0] * .5, pp[:, 1] + n[1] * .5)).min() - UNTER
                    if t >= unten: t = None
                if st_ is not None and (t is None or max(st_[2], t) - min(st_[1], t) > .3):
                    ext.append(box(st_[0] - .01, st_[1], k * ds + .01, unten + .05)); st_ = None
                if t is not None: st_ = [k * ds, t, t] if st_ is None else [st_[0], min(st_[1], t), max(st_[2], t)]
            if ext:
                Q = P.intersection(box(-1, unten - .01, L + 1, unten + .06))     # nur unter dem Teil der Wand, der den Boden beruehrt
                if not Q.is_empty:
                    x0_, _, x1_, _ = Q.bounds; E = unary_union(ext).intersection(box(x0_, -1e4, x1_, 1e4))
                    P = unary_union([P, E]); stat['fuss_verlaengert'] += 1
        P = P.simplify(.02)
        if P.is_empty: continue
        blind = i['blind'] or L < achse * .75 or o['traufe'] - o['bezug'] < 2.4
        k_ = (max(1, round(L / achse)) * achse / L) if not blind else 1.
        col_ = col.copy(); col_[3] = 190 if blind else 255
        for t in dreiecke(P):
            s_, y = t[:, 0], t[:, 1]; pos = np.column_stack([a[0] + d[0] * s_, y, a[1] + d[1] * s_])
            u = s_ * k_ / bw; v = (y - o['bezug']) * vs / bh
            sock = gel(pos[:, 0], pos[:, 2]) if amboden else np.full(3, unten)
            N = np.array([n[0], 0, n[1]])
            if np.cross(pos[1] - pos[0], pos[2] - pos[0]) @ N < 0: pos, u, v, sock = pos[::-1], u[::-1], v[::-1], sock[::-1]
            FL[(i['kachel'], 'wand_' + st, i['boden'])].append((pos, np.tile(N, (3, 1)), np.column_stack([u, v]), col_, sock)); stat['wanddreiecke'] += 1


for o in obj:
    if o['wand']: wand_teil(o)
print('Waende', dict(stat))

# ---------------------------------------------------------------- Daecher (UV = Meter x,z, Luftbild laut boden.json); schwebende Teile auch unten zu
weiss = np.array([255] * 4, np.uint8); ds_ = Counter()
def dach(i, pos, N, name='dach'):
    pos = np.array(pos, float)
    if np.cross(pos[1] - pos[0], pos[2] - pos[0]) @ N < 0: pos = pos[::-1]
    FL[(i['kachel'], 'dach', i['boden'])].append((pos, np.tile(N, (3, 1)), pos[:, [0, 2]], weiss, pos[:, 1])); ds_[name] += 1
for o in obj:
    i = INFO[o['elter']]
    for P, c, N, y0, y1, p in o['ebenen']:
        hy = lambda x, z, c=c, N=N: c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]
        for t in dreiecke(P): dach(i, np.column_stack([t[:, 0], [min(max(hy(x, z), y0), y1) for x, z in t], t[:, 1]]), N)
    if o['schwebt']:                                                      # Unterseite von Bruecken und aufgestaenderten Teilen
        for t in dreiecke(o['fp']): dach(i, np.column_stack([t[:, 0], np.full(3, o['g']), t[:, 1]]), np.array([0, -1., 0]), 'unterseite')
print('Dachdreiecke', dict(ds_))

# ---------------------------------------------------------------- Kollision (absolute Hoehen)
KO = []
def ohne_loch(q):
    if not q.interiors: return [q]
    h = max(q.interiors, key=lambda r: Polygon(r).area).centroid.x; a, b, c, d = q.bounds
    return [r for t in (box(a - 1, b - 1, h, d + 1), box(h, b - 1, c + 1, d + 1)) for k in pz(q.intersection(t)) for r in ohne_loch(k)]
def koll(P, u, o_):
    # Laserblöcke: Umriss genau wie gezeichnet (schon gerade, schmale Bunkerwände ab 0,1 m²); Hallen wie im Umland vereinfacht (0,25 m, ab 1 m²)
    gen, mind = (.02, .1) if LASER_JETZT[0] else (.25, 1.)
    for q in [r for k in pz(P.simplify(gen)) for r in ohne_loch(k)]:
        if q.area < mind or o_ - u < .3: continue
        KO.append([[[round(float(x), 1), round(float(z), 1)] for x, z in list(q.exterior.coords)[:-1]], round(float(u), 1), round(float(o_), 1), NAME_JETZT[0]])
NAMEN = [('Hochofen 5', 0, -3, 32), ('Hochofen 2', 72, -133, 38), ('Winderhitzer', 44, -62, 22), ('Winderhitzer', 100, -190, 24), ('Kraftzentrale', 92, 102, 80),
         ('Möllerbunker', 35, -250, 120), ('Gießhalle', 106, -143, 30), ('Gebläsehalle', 183, -158, 30), ('Hauptschalthaus', 181, 29, 22), ('Schalthaus Ost', 177, -231, 15),
         ('Krokodil', -41, -95, 45), ('Sinteranlage', -200, -230, 80), ('Emscherhalle', 415, -437, 60), ('Klärbecken', -96, -132, 25)]
def name_bei(x, z, art='massiv'):
    best, bd = 'Rohrbrücke' if art == 'hoch' else 'Anlage', 1e9     # ohne benannten Ort: aufgeständert = Rohr- oder Bandbrücke
    for n, nx, nz, r in NAMEN:
        d = math.hypot(x - nx, z - nz)
        if d < r and d / r < bd: best, bd = n, d / r
    return best
NAME_JETZT = ['Gebäude']; LASER_JETZT = [False]; LAND = []
BAND = .35                                                            # Höhe der Dachstreifen (m)
for o in obj:
    GR = o['fp']
    if GR.is_empty: continue
    NAME_JETZT[0] = name_bei(GR.centroid.x, GR.centroid.y, o.get('art')) if INFO[o['elter']]['laser'] else 'Gebäude'
    LASER_JETZT[0] = INFO[o['elter']]['laser']
    if all(np.ptp(p[0][:, 1]) < .15 for *_, p in o['ebenen']) and o['ebenen']:      # flache Krone/flaches Dach: landbar
        for q in pz(GR.simplify(.2)):
            if q.area >= 4: LAND.append(dict(name=NAME_JETZT[0], umriss=[[round(float(x), 2), round(float(z), 2)] for x, z in list(q.exterior.coords)[:-1]], y=round(float(o['top']), 2)))
    if o['schwebt']: unten = o['g'] - .1
    else:
        b = GR.bounds; xs = np.linspace(b[0], b[2], 9); zs = np.linspace(b[1], b[3], 9); X, Z = np.meshgrid(xs, zs)
        unten = min(o['g'], float(gel(X.ravel(), Z.ravel()).min()) - UNTER, float(o['fuss'].min()) - UNTER)
    if not o['ebenen'] or all(np.ptp(p[0][:, 1]) < .15 for *_, p in o['ebenen']):
        koll(GR, unten, o['top']); continue
    # Geneigte Dächer der Hallen: Streifen von BAND m, Prisma bis zur Oberkante des Streifens (das Fotonetz-Prüfmaß „Loch im Aufprall“ 0,5 m:
    # Prismen bis zur Mitte wie im Umland ließen bis 1,1 m Dach ohne Aufprall). Dächer, die kaum über die Traufe steigen, deckt das Hauptprisma
    tr = o['traufe']; flach = max([y1 for *_, y1, p in o['ebenen'] if y1 - tr < .3], default=tr); koll(GR, unten, max(tr, flach))
    for P, c, N, y0, y1, p in o['ebenen']:                               # geneigte Daecher in Hoehenstreifen
        if y1 - tr < .3: continue
        n = max(1, math.ceil((y1 - y0) / BAND)); x0, z0, x1, z1 = P.bounds
        hy = lambda x, z, c=c, N=N: c[1] - (N[0] * (x - c[0]) + N[2] * (z - c[2])) / N[1]
        g0 = hy(0, 0); gx = hy(1, 0) - g0; gz = hy(0, 1) - g0; gl = math.hypot(gx, gz)
        if gl < 1e-6: koll(P, tr, y0); continue
        ux, uz = gx / gl, gz / gl; px, pz_ = -uz, ux; m0 = px * (x0 + x1) / 2 + pz_ * (z0 + z1) / 2
        for k in range(n):
            ya = y0 + (y1 - y0) * k / n; yb = y0 + (y1 - y0) * (k + 1) / n; sa, sb = (ya - g0) / gl, (yb - g0) / gl; w = 200
            S = Polygon([(ux * s + px * (m0 + v), uz * s + pz_ * (m0 + v)) for s, v in ((sa, -w), (sb, -w), (sb, w), (sa, w))])
            koll(P.intersection(S), tr, yb)
json.dump(KO, open(OUT + 'kollision.json', 'w'), separators=(',', ':'), ensure_ascii=False)
json.dump(LAND, open(OUT + 'landbar.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print('landbar', len(LAND))
print('Kollision', len(KO), 'Prismen')

# ---------------------------------------------------------------- GLB (wie Berlin: KHR_mesh_quantization, Normale int8, Farbe uint8) + _SOCKEL
J = dict(asset=dict(version='2.0', generator='drift-fpv daten/duisburg/anlagen/park_bauen.py (Kopie von helden/hallen_bauen.py)', copyright='Geobasis NRW / LoD2, DGM1, 3D-Messdaten, dl-de/zero-2-0'),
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
stile = sorted({m[5:] for (k, m, b) in FL if m.startswith('wand_')})
json.dump(dict(stile=stile, gelaende=GELAENDE, anlagen=ANL_QUELLE, weggelassen=dict(weg), teile=len(obj), gebaeude=len(INFO), dreiecke=ntri, kollision=len(KO),
               stil_anzahl=dict(Counter(i['stil'] for i in INFO.values())), knoten=[dict(name=n, dreiecke=t, boden=b) for n, t, b in tabelle],
               schwebend=[o['id'] for o in obj if o['schwebt']]), open(OUT + 'gebaeude.json', 'w'), indent=1, ensure_ascii=False)
print('Stile im GLB', stile)
# Umrisse je Teil fuer die Lagekontrolle und fuer die Baeume (keine Baeume in Gebaeuden)
json.dump([dict(id=o['id'], stil=INFO[o['elter']]['stil'], top=round(float(o['top']), 2), unten=round(float(o['g']), 2), schwebt=o['schwebt'],
                ringe=[[[round(float(x), 2), round(float(z), 2)] for x, z in R.coords] for q in pz(o['fp']) for R in [q.exterior] + list(q.interiors)]) for o in obj],
          open(OUT + 'umrisse.json', 'w'), separators=(',', ':'))
