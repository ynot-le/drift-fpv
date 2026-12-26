# Lifte Karte 0 "Cinque Torri" -> assets/cinque/lifte/{lifte.glb, kollision.json, lifte.json} (src/karten/cinque_bau.js liest lifte.glb und kollision.json)
# Linien, Stuetzen (Zwischenknoten) und Stationen aus OpenStreetMap (ODbL): alle Seilbahnen mit einem Stueck im Rasterbereich x/z -2560..2560
# (5 Torri, Falzarego, Falzarego-Lagazuoi, Col Gallina, Fedare-Nuvolao, Croda Negra, Alpe Potor-Nuvolao, Cortina Skyline, Materialseilbahn zum Nuvolau).
# Hoehen der Stuetzen, Spurweite, Durchhang, Sessel- und Kabinenabstand sind nachempfunden (siehe docs/QUELLEN-cinque.md, "Nicht echt"): Stuetzen so hoch,
# dass Sessel und Kabinen ueberall Bodenfreiheit haben; Abstand der Sessel aus Foerderleistung, Fahrzeit und Plaetzen je Sessel (OSM aerialway:*).
# Seile, Stuetzen, Sessel, Kabinen und Stationen sind Hindernisse: duenne Prismen [[umriss], yUnten, yOben, name] wie gebaeude/kollision.json.
# Netze je Lift und Material (<lift>_stahl, _seil, _sessel, _kabine, _glas, _beton); "seil" im Namen macht das Spiel beidseitig.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/lifte_bauen.py ~/drift/roh/cinque <ausgabeordner> [gebaeude/umrisse.json]
import json, os, sys, math, struct, collections, re, unicodedata
import numpy as np, rasterio
from pyproj import Transformer
from shapely.geometry import Point, Polygon
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

R, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
HAEUSER = [Polygon(u['ring']) for u in json.load(open(sys.argv[3]))] if len(sys.argv) > 3 else []
with rasterio.open(R + '/gelaende/dgm_spiel.tif') as r: GS = r.read(1).astype(np.float64)     # Zeile = z + 2560, Spalte = x + 2560
with rasterio.open(R + '/gelaende/dgm_umland.tif') as r: GU = r.read(1).astype(np.float64)    # 5 m, Zeile 0 = z -8000
def bilinear(A, u, v):
    u = np.clip(u, 0, A.shape[1] - 1.001); v = np.clip(v, 0, A.shape[0] - 1.001); i = np.floor(u).astype(int); j = np.floor(v).astype(int); fu = u - i; fv = v - j
    return A[j, i] * (1 - fu) * (1 - fv) + A[j, i + 1] * fu * (1 - fv) + A[j + 1, i] * (1 - fu) * fv + A[j + 1, i + 1] * fu * fv
def gel(x, z):
    x = np.asarray(x, float); z = np.asarray(z, float); innen = (np.abs(x) < 2559) & (np.abs(z) < 2559)
    return np.where(innen, bilinear(GS, x + 2560, z + 2560), bilinear(GU, (x + 8000) / 5, (z + 8000) / 5))

# ---------------------------------------------------------------- OSM
ll = Transformer.from_crs(4326, 32632, always_xy=True)
O = json.load(open(R + '/osm/overpass_bauten.json'))['elements']; KN = {}
for e in O:                                                                         # Knoten mit Merkmalen nicht durch die nackten aus "out skel" ersetzen
    if e['type'] == 'node' and 'lon' in e and (e['id'] not in KN or e.get('tags')): KN[e['id']] = e
def xz(n): ee, nn = ll.transform(n['lon'], n['lat']); return np.array([ee - E0, N0 - nn])
ARTEN = {  # spur: Abstand der Seilstraenge, stuetze/station: Seilhoehe ueber Grund, haengen: Seil bis Unterkante Last, frei: Bodenfreiheit der Last
    'chair_lift': dict(stuetze=10, station=4.6, haengen=2.7, frei=2.2, r=.32, seil=.045, durchhang=.02, hoch=38, spann=None),
    'gondola': dict(spur=5.6, stuetze=16, station=5.5, haengen=6.2, frei=3.0, r=.5, seil=.05, durchhang=.02, hoch=60, spann=None),
    'cable_car': dict(spur=9.0, stuetze=30, station=9.0, haengen=8.0, frei=8.0, r=.9, seil=.06, durchhang=.035, hoch=90, spann=None),
    'platter': dict(spur=2.4, stuetze=6.0, station=3.4, haengen=0.0, frei=2.6, r=.16, seil=.022, durchhang=.0, hoch=11, spann=70),
    'goods': dict(spur=2.0, stuetze=9, station=4.0, haengen=1.6, frei=2.0, r=.2, seil=.022, durchhang=.03, hoch=30, spann=420),
}
A_STATION = {k: v['station'] - v['haengen'] - .3 for k, v in ARTEN.items()}       # an der Station: Seil auf Stationshoehe, Last knapp ueber Grund
def slug(s): s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower(); return re.sub(r'[^a-z0-9]+', '_', s).strip('_')
def dauer(t):
    if not t: return None
    try:
        p = [float(x) for x in str(t).split(':')]
        return p[0] * 60 + (p[1] if len(p) > 1 else 0)
    except ValueError: return None

NAHE = dict(chair_lift=40, gondola=70, cable_car=150, platter=25, goods=40)       # Strecke ab Station bis zur vollen Bodenfreiheit
LIFTE = []
for e in O:
    t = e.get('tags', {}); a = t.get('aerialway')
    if e['type'] != 'way' or a not in ARTEN: continue
    ns = [KN[i] for i in e['nodes'] if i in KN]; P = np.array([xz(n) for n in ns])
    if len(P) < 2 or not (np.abs(P) < 2560).all(1).any(): continue
    LIFTE.append(dict(osm=e['id'], art=a, name=t.get('name') or {'goods': 'Materialseilbahn'}.get(a, a), tags=t, P=P, knoten=[n.get('tags', {}) for n in ns]))
print('Lifte', len(LIFTE), [(l['name'], l['art'], len(l['P'])) for l in LIFTE], flush=True)

# ---------------------------------------------------------------- Geometrie
NETZ = collections.defaultdict(lambda: dict(p=[], n=[], i=[], z=0)); KO = []; BERICHT = []
def netz(lift, mat, p, n, idx):
    m = NETZ[(lift, mat)]; m['p'].append(np.asarray(p, np.float32)); m['n'].append(np.asarray(n, np.float32)); m['i'].append(np.asarray(idx, np.int64) + m['z']); m['z'] += len(p)
def quader(lift, mat, mitte, ax, ay, az, hx, hy, hz):
    """Quader um mitte mit Achsen ax/ay/az (Einheitsvektoren) und halben Kantenlaengen"""
    ax, ay, az = (np.asarray(v, float) for v in (ax, ay, az)); c = np.asarray(mitte, float); P, N, I = [], [], []
    for nrm, u, v, h, hu, hv in ((ax, ay, az, hx, hy, hz), (-ax, az, ay, hx, hz, hy), (ay, az, ax, hy, hz, hx), (-ay, ax, az, hy, hx, hz), (az, ax, ay, hz, hx, hy), (-az, ay, ax, hz, hy, hx)):
        b = len(P); m_ = c + nrm * h
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)): P.append(m_ + u * hu * su + v * hv * sv); N.append(nrm)
        q = [b, b + 1, b + 2, b, b + 2, b + 3]
        if np.dot(np.cross(P[b + 1] - P[b], P[b + 2] - P[b]), nrm) < 0: q = [b, b + 2, b + 1, b, b + 3, b + 2]
        I += q
    netz(lift, mat, P, N, I)
def rohr(lift, mat, punkte, radius, seiten=3, kappen=False):
    """Rohr entlang punkte (k x 3), Normalen radial"""
    pk = np.asarray(punkte, float); k = len(pk); t = np.gradient(pk, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    hilf = np.where(np.abs(t[:, 1:2]) > .9, [[1., 0, 0]], [[0, 1., 0]]); a = np.cross(t, hilf); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(t, a)
    w = np.arange(seiten) * 2 * np.pi / seiten; rad = np.cos(w)[None, :, None] * a[:, None] + np.sin(w)[None, :, None] * b[:, None]
    P = (pk[:, None] + rad * (radius if np.ndim(radius) == 0 else np.asarray(radius)[:, None, None])).reshape(-1, 3); N = rad.reshape(-1, 3); I = []
    for i in range(k - 1):
        for s in range(seiten):
            a0 = i * seiten + s; a1 = i * seiten + (s + 1) % seiten; b0 = a0 + seiten; b1 = a1 + seiten; I += [a0, a1, b1, a0, b1, b0]
    netz(lift, mat, P, N, I)
def scheibe(lift, mat, mitte, achse, radius, dicke, seiten=12):
    achse = np.asarray(achse, float) / np.linalg.norm(achse); c = np.asarray(mitte, float)
    rohr(lift, mat, [c - achse * dicke / 2, c + achse * dicke / 2], radius, seiten)
    hilf = [1., 0, 0] if abs(achse[0]) < .9 else [0, 1., 0]; a = np.cross(achse, hilf); a /= np.linalg.norm(a); b = np.cross(achse, a)
    for s in (-1, 1):
        m_ = c + achse * s * dicke / 2; P = [m_] + [m_ + radius * (math.cos(w) * a + math.sin(w) * b) for w in np.arange(seiten) * 2 * np.pi / seiten]
        I = []
        for i in range(seiten):
            q = [0, 1 + i, 1 + (i + 1) % seiten]
            if np.dot(np.cross(P[q[1]] - P[0], P[q[2]] - P[0]), achse * s) < 0: q = [0, q[2], q[1]]
            I += q
        netz(lift, mat, P, [achse * s] * len(P), I)
def prisma(punkte_xz, u, o, name='Lift'):
    if o - u > .05: KO.append([[[round(float(x), 2), round(float(z), 2)] for x, z in punkte_xz], round(float(u), 2), round(float(o), 2), name])
def rechteck(mitte, d, hl, hq):
    """Rechteck in xz um mitte, Laengsrichtung d (2D-Einheitsvektor), halbe Laenge hl, halbe Breite hq"""
    q = np.array([-d[1], d[0]]); m_ = np.asarray(mitte, float)
    return [m_ - d * hl - q * hq, m_ + d * hl - q * hq, m_ + d * hl + q * hq, m_ - d * hl + q * hq]
def achteck(m_, r): return [(m_[0] + r * math.cos(w), m_[1] + r * math.sin(w)) for w in np.arange(8) * math.pi / 4]

# ---------------------------------------------------------------- je Lift: Stuetzen, Seilhoehen, Durchhang
def seilkurve(A, B, ya, yb, durchhang, n):
    t = np.linspace(0, 1, n); L = math.hypot(np.linalg.norm(B - A), yb - ya)
    return A[None] + (B - A)[None] * t[:, None], ya + (yb - ya) * t - 4 * durchhang * L * t * (1 - t)
def pruefen(L, P, y, spur, durchhang, need, nahe):
    """groesste Unterschreitung je Feld (Seil minus Last gegen Gelaende unter beiden Straengen), mit Lage. An den Stationen faehrt die Last auf
    Einstiegshoehe: die verlangte Bodenfreiheit waechst von 0 an der Station bis zum vollen Wert nach `nahe` Metern"""
    schlecht = []
    for i in range(len(P) - 1):
        A, B = P[i], P[i + 1]; n = max(3, int(np.linalg.norm(B - A) / 2)); xy, ys = seilkurve(A, B, y[i], y[i + 1], durchhang, n)
        d = (B - A) / np.linalg.norm(B - A); q = np.array([-d[1], d[0]]); g = np.max([gel(*(xy + q * s * spur / 2).T) for s in (-1, 0, 1)], axis=0)
        s_ab = np.linalg.norm(xy - P[0], axis=1); s_bis = np.linalg.norm(xy - P[-1], axis=1); rampe = np.clip(np.minimum(s_ab, s_bis) / nahe, 0, 1)
        f = np.where(np.minimum(s_ab, s_bis) > 6, need * rampe - (ys - g) + (A_STATION[L['art']] * (1 - rampe)), -1e9); k = int(np.argmax(f)); schlecht.append((float(f[k]), k / (n - 1)))
    return schlecht

for L in LIFTE:
    A_ = ARTEN[L['art']]; t = L['tags']; P = L['P'].copy()
    sitze = int(t.get('aerialway:occupancy', 0) or 0) or (4 if L['art'] == 'chair_lift' else 0)
    spur = A_.get('spur') or {1: 3.2, 2: 3.6, 3: 4.2, 4: 4.8, 6: 5.6, 8: 6.2}.get(sitze, 4.8)
    if A_['spann']:                                                                 # Schlepplift: Stuetzen alle <= spann m entlang der Linie
        neu = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            k = int(math.ceil(np.linalg.norm(b - a) / A_['spann']))
            for j in range(1, k + 1): neu.append(a + (b - a) * j / k)
        P = np.array(neu) if L['art'] == 'platter' else P
    # nahe beieinander liegende Knoten (Stationsumrisse) zusammenfassen
    keep = [0] + [i for i in range(1, len(P) - 1) if np.linalg.norm(P[i] - P[0]) > 12 and np.linalg.norm(P[i] - P[-1]) > 12] + [len(P) - 1]; P = P[keep]
    g = gel(P[:, 0], P[:, 1]); h = np.full(len(P), float(A_['stuetze'])); h[0] = h[-1] = A_['station']; need = A_['haengen'] + A_['frei']
    durchhang = A_['durchhang']; y = g + h
    for runde in range(80):
        s = pruefen(L, P, y, spur, durchhang, need, NAHE[L['art']]); f, k = max((v, j) for j, v in enumerate([v for v, _ in s]))
        if f <= .05: break
        tt = s[k][1]; i0, i1 = k, k + 1
        if L['art'] in ('cable_car', 'goods') and durchhang > .004: durchhang *= .7; continue
        if L['art'] == 'goods' and np.linalg.norm(P[i1] - P[i0]) > 60 and h[[i0, i1]].max() >= A_['hoch'] - .5 or (L['art'] == 'goods' and np.linalg.norm(P[i1] - P[i0]) > A_['spann']):
            neu = P[i0] + (P[i1] - P[i0]) * min(max(tt, .2), .8); P = np.insert(P, i1, neu, 0); gn = float(gel(*neu)); g = np.insert(g, i1, gn); h = np.insert(h, i1, A_['stuetze']); y = g + h; continue
        for i, w in ((i0, 1 - tt), (i1, tt)):
            if 0 < i < len(P) - 1: h[i] = min(A_['hoch'], h[i] + f * (1.2 if (i0 == 0 or i1 == len(P) - 1) else 1.0) + .3)
        if L['art'] == 'cable_car' and len(P) == 2: break
        y = g + h
    s = pruefen(L, P, y, spur, durchhang, need, NAHE[L['art']]); rest = max(v for v, _ in s)
    L.update(P=P, g=g, h=h, y=y, spur=spur, sitze=sitze, durchhang=durchhang, rest=rest)
    laenge = float(sum(np.linalg.norm(b - a) for a, b in zip(P[:-1], P[1:])))
    BERICHT.append(dict(name=L['name'], osm=L['osm'], art=L['art'], laenge_m=round(laenge), stuetzen=len(P) - 2, stuetzen_m=[round(float(v), 1) for v in h[1:-1]], spur_m=spur,
                        hoehe_tal=round(float(y[0]), 1), hoehe_berg=round(float(y[-1]), 1), durchhang=round(durchhang, 4), bodenfreiheit_fehlt_m=round(max(rest, 0), 2)))
    print(L['name'], L['art'], 'Laenge', round(laenge), 'Stuetzen', len(P) - 2, 'Hoehen', np.round(h[1:-1], 1).tolist(), 'Spur', spur, 'Durchhang', round(durchhang, 4), 'Rest', round(rest, 2), flush=True)

# ---------------------------------------------------------------- Bauen
for L in LIFTE:
    A_ = ARTEN[L['art']]; P, g, h, y, spur = L['P'], L['g'], L['h'], L['y'], L['spur']; lift = slug(L['name'])[:40] or str(L['osm'])
    rr = A_['r']; seil_r = A_['seil']
    # Richtung je Knoten (Mittel der angrenzenden Felder)
    d_feld = [(P[i + 1] - P[i]) / np.linalg.norm(P[i + 1] - P[i]) for i in range(len(P) - 1)]
    d_kn = [d_feld[0]] + [(d_feld[i - 1] + d_feld[i]) / np.linalg.norm(d_feld[i - 1] + d_feld[i]) for i in range(1, len(P) - 1)] + [d_feld[-1]]
    bergauf = 1 if y[-1] > y[0] else -1
    # Stuetzen
    for i in range(1, len(P) - 1):
        d = d_kn[i]; q = np.array([-d[1], d[0]]); x0, z0 = P[i]; fuss = g[i] - 1.5; kopf = y[i] + .9
        rohr(lift, 'stahl', [[x0, fuss, z0], [x0, kopf, z0]], np.array([rr, rr * .72]), 8)
        prisma(achteck((x0, z0), rr + .1), fuss, kopf)
        quader(lift, 'beton', [x0, g[i] - .3, z0], [d[0], 0, d[1]], [0, 1, 0], [q[0], 0, q[1]], rr * 2.2, .55, rr * 2.2)
        arm = spur / 2 + .5
        quader(lift, 'stahl', [x0, kopf + .15, z0], [q[0], 0, q[1]], [0, 1, 0], [d[0], 0, d[1]], arm, .22, .22)
        prisma(rechteck((x0, z0), q, arm, .35), kopf - .2, kopf + .45)
        if L['art'] != 'platter':
            for s in (-1, 1):                                                      # Rollenbatterien unter den Armenden, Seil laeuft darunter
                m_ = np.array([x0, 0, z0]) + np.array([q[0], 0, q[1]]) * s * spur / 2; m_[1] = y[i] + .25
                lb = 1.4 if L['art'] == 'goods' else 2.6 if L['art'] == 'chair_lift' else 4.0
                quader(lift, 'stahl', m_, [d[0], 0, d[1]], [0, 1, 0], [q[0], 0, q[1]], lb / 2, .16, .12)
                quader(lift, 'stahl', m_ + [0, .5, 0], [d[0], 0, d[1]], [0, 1, 0], [q[0], 0, q[1]], .1, .4, .1)
                prisma(rechteck(m_[[0, 2]], d, lb / 2 + .2, .3), y[i] - .1, kopf)
    # Stationen: Umlenkrad, Gehaeuse und Sockel, wenn dort kein Gebaeude steht
    for i in (0, len(P) - 1):
        d = d_kn[i] * (1 if i == 0 else -1); q = np.array([-d[1], d[0]]); x0, z0 = P[i]
        if any(hh.distance(Point(x0, z0)) < 8 for hh in HAEUSER): L.setdefault('stationen_im_haus', []).append(i); continue
        hinten = P[i] - d * 3.0; mitte = (P[i] + hinten) / 2
        scheibe(lift, 'stahl', [x0, y[i], z0], [0, 1, 0], spur / 2, .3, 16)
        quader(lift, 'stahl', [mitte[0], y[i] + .9, mitte[1]], [d[0], 0, d[1]], [0, 1, 0], [q[0], 0, q[1]], 4.2, .9, spur / 2 + .9)
        prisma(rechteck(mitte, d, 4.3, spur / 2 + 1.0), y[i] - .3, y[i] + 1.9)
        gg = gel(*np.array(rechteck(mitte, d, 4.0, spur / 2 + .6)).T)
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                c = mitte + d * s1 * 3.4 + q * s2 * (spur / 2 + .4); gc = float(gel(*c))
                rohr(lift, 'stahl', [[c[0], gc - .5, c[1]], [c[0], y[i], c[1]]], .16, 6); prisma(achteck(c, .3), gc - .5, y[i])
        quader(lift, 'beton', [mitte[0], gg.min() - .2, mitte[1]], [d[0], 0, d[1]], [0, 1, 0], [q[0], 0, q[1]], 4.6, .6, spur / 2 + 1.2)
    # Seile: je Strang Kurve ueber alle Felder, beide Straenge auf der Hoehe der Rollen
    straenge = (-1, 1) if L['art'] != 'cable_car' else (-1.08, -.92, .92, 1.08)    # Seilbahn: je Fahrbahn Trag- und Zugseil
    kurven = {}
    for s in straenge:
        pk = []
        for i in range(len(P) - 1):
            A, B = P[i], P[i + 1]; qa = np.array([-d_kn[i][1], d_kn[i][0]]); qb = np.array([-d_kn[i + 1][1], d_kn[i + 1][0]])
            n = max(3, int(np.linalg.norm(B - A) / 16) + 1); xy, ys = seilkurve(A, B, y[i], y[i + 1], L['durchhang'], n); tt = np.linspace(0, 1, n)[:, None]   # 16-m-Stuecke: Abweichung vom Durchhang unter 5 cm
            off = (qa * (1 - tt) + qb * tt) * s * spur / 2; ys = ys - (.25 if L['art'] == 'cable_car' and abs(s) > 1 else 0)
            seg = np.column_stack([xy[:, 0] + off[:, 0], ys, xy[:, 1] + off[:, 1]]); pk += list(seg if i == 0 else seg[1:])
        pk = np.array(pk); kurven[s] = pk
        rohr(lift, 'seil', pk, seil_r, 3)
        if L['art'] == 'cable_car' and abs(s) < 1: continue                         # Seilbahn: ein Prisma je Fahrbahn (aeusseres Seil, breiter)
        hq = .62 if L['art'] == 'cable_car' else .22
        if L['art'] == 'cable_car': pk = pk + np.array([-np.sign(s) * 0, 0, 0])
        # Kollision: Stuecke mit hoechstens 1 m Hoehenunterschied und 6 m Laenge
        a = 0
        while a < len(pk) - 1:
            b = a + 1; anfang = pk[a]
            while b < len(pk) - 1 and abs(pk[b + 1][1] - anfang[1]) < 1. and np.linalg.norm(pk[b + 1][[0, 2]] - anfang[[0, 2]]) < 6: b += 1
            # langes steiles Stueck feiner teilen
            sub = max(1, int(math.ceil(max(abs(pk[b][1] - anfang[1]) / 1., np.linalg.norm(pk[b][[0, 2]] - anfang[[0, 2]]) / 6))))
            for j in range(sub):
                p0 = anfang + (pk[b] - anfang) * j / sub; p1 = anfang + (pk[b] - anfang) * (j + 1) / sub; dd = p1[[0, 2]] - p0[[0, 2]]; ln = np.linalg.norm(dd)
                if ln < 1e-3: continue
                prisma(rechteck((p0[[0, 2]] + p1[[0, 2]]) / 2, dd / ln, ln / 2 + .1, hq), min(p0[1], p1[1]) - .3, max(p0[1], p1[1]) + .22)
            a = b
    # Sessel, Kabinen, Lasten entlang der Straenge
    def entlang(pk, ab):
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pk, axis=0), axis=1))]); return s_, lambda v: np.array([np.interp(v, s_, pk[:, k]) for k in range(3)])
    t = L['tags']; tdauer = dauer(t.get('aerialway:duration')); kap = float(t.get('aerialway:capacity', 0) or 0)
    laenge = sum(np.linalg.norm(b - a) for a, b in zip(P[:-1], P[1:])); v = laenge / tdauer if tdauer else (5. if L['art'] == 'gondola' else 2.3)
    if L['art'] in ('chair_lift', 'gondola'):
        plaetze = L['sitze'] or (10 if L['art'] == 'gondola' else 4); abstand = float(np.clip(v * plaetze * 3600 / kap, 10, 150)) if kap else 20.
        L['abstand'] = abstand
        for s in (-1, 1):
            pk = kurven[s]; s_, at = entlang(pk, 0); hin = (s == -1) == (bergauf > 0)    # auf einem Strang bergauf, auf dem anderen bergab
            for k_, w in enumerate(np.arange(abstand * (.3 if s < 0 else .8), s_[-1] - 6, abstand)):
                if w < 6: continue
                p = at(w); p2 = at(min(w + 1, s_[-1])); dd = (p2 - p)[[0, 2]]; dd /= np.linalg.norm(dd) + 1e-9
                if not hin: dd = -dd
                q = np.array([-dd[1], dd[0]]); D, Q = np.array([dd[0], 0, dd[1]]), np.array([q[0], 0, q[1]])
                if L['art'] == 'chair_lift':
                    breite = plaetze * .52 + .2; unten = p[1] - A_['haengen']
                    quader(lift, 'stahl', [p[0], (p[1] + unten + .5) / 2, p[2]], D, [0, 1, 0], Q, .04, (p[1] - unten - .5) / 2, .04)
                    quader(lift, 'sessel', [p[0], unten + .02, p[2]] + D * .02, D, [0, 1, 0], Q, .27, .05, breite / 2)
                    lehne = unten + .38; quader(lift, 'sessel', [p[0], lehne, p[2]] - D * .27, (D * .98 + np.array([0, .2, 0])), (np.array([0, .98, 0]) - D * .2), Q, .04, .3, breite / 2)
                    prisma(rechteck(p[[0, 2]], dd, .55, breite / 2 + .1), unten - .1, p[1] - .2)
                else:
                    unten = p[1] - A_['haengen']; hc = 2.3
                    quader(lift, 'stahl', [p[0], (p[1] + unten + hc) / 2, p[2]], D, [0, 1, 0], Q, .06, (p[1] - unten - hc) / 2, .06)
                    quader(lift, 'kabine', [p[0], unten + .55, p[2]], D, [0, 1, 0], Q, .95, .55, 1.05)
                    quader(lift, 'glas', [p[0], unten + 1.6, p[2]], D, [0, 1, 0], Q, .93, .5, 1.03)
                    quader(lift, 'kabine', [p[0], unten + 2.2, p[2]], D, [0, 1, 0], Q, .97, .1, 1.07)
                    prisma(rechteck(p[[0, 2]], dd, 1.05, 1.15), unten, p[1] - .2)
    elif L['art'] in ('cable_car', 'goods'):
        for s, anteil in ((straenge[0], .3), (straenge[-1], .7)):
            pk = kurven[s]; s_, at = entlang(pk, 0); p = at(s_[-1] * anteil); p2 = at(s_[-1] * anteil + 1); dd = (p2 - p)[[0, 2]]; dd /= np.linalg.norm(dd)
            q = np.array([-dd[1], dd[0]]); D, Q = np.array([dd[0], 0, dd[1]]), np.array([q[0], 0, q[1]]); s_q = -np.sign(s) * .08 * spur * 0
            if L['art'] == 'cable_car':
                unten = p[1] - A_['haengen']; hc = 2.7
                quader(lift, 'stahl', [p[0], p[1] - .3, p[2]], D, [0, 1, 0], Q, 2.4, .25, .5)
                quader(lift, 'stahl', [p[0], (p[1] + unten + hc) / 2, p[2]], D, [0, 1, 0], Q, .12, (p[1] - .5 - unten - hc) / 2, .5)
                quader(lift, 'kabine', [p[0], unten + .65, p[2]], D, [0, 1, 0], Q, 2.0, .65, 1.35)
                quader(lift, 'glas', [p[0], unten + 1.8, p[2]], D, [0, 1, 0], Q, 1.97, .5, 1.32)
                quader(lift, 'kabine', [p[0], unten + 2.5, p[2]], D, [0, 1, 0], Q, 2.05, .2, 1.4)
                prisma(rechteck(p[[0, 2]], dd, 2.5, 1.5), unten, p[1] + .1)
            else:
                unten = p[1] - A_['haengen']
                quader(lift, 'stahl', [p[0], (p[1] + unten + .8) / 2, p[2]], D, [0, 1, 0], Q, .04, (p[1] - unten - .8) / 2, .04)
                quader(lift, 'kabine', [p[0], unten + .4, p[2]], D, [0, 1, 0], Q, .55, .4, .45)
                prisma(rechteck(p[[0, 2]], dd, .7, .6), unten, p[1] - .1)
for b in BERICHT:
    L = next(l for l in LIFTE if l['osm'] == b['osm']); b['sessel_abstand_m'] = round(L.get('abstand', 0), 1) or None; b['station_im_gebaeude'] = len(L.get('stationen_im_haus', []))

# ---------------------------------------------------------------- GLB
FARBE = {'stahl': ((.46, .48, .50), .6, .45), 'seil': ((.16, .16, .17), .7, .5), 'sessel': ((.10, .19, .40), 0., .55), 'kabine': ((.62, .08, .06), .1, .4),
         'glas': ((.05, .07, .09), 0., .08), 'beton': ((.52, .51, .48), 0., .92)}
J = dict(asset=dict(version='2.0', generator='drift-fpv daten/cinque/lifte_bauen.py', copyright='Linien und Stationen: OpenStreetMap (ODbL); Bauform nachempfunden'),
         extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'], scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[])
bin_ = bytearray(); mats = {}
def bv(a, t):
    while len(bin_) % 4: bin_.append(0)
    o = len(bin_); bin_.extend(a.tobytes()); d = dict(buffer=0, byteOffset=o, byteLength=a.nbytes, target=t)
    if t == 34962 and a.ndim > 1: d['byteStride'] = max(4, a.dtype.itemsize * a.shape[1])
    J['bufferViews'].append(d); return len(J['bufferViews']) - 1
def acc(a, ct, ty, t=34962, **k): J['accessors'].append(dict(bufferView=bv(a, t), componentType=ct, count=len(a), type=ty, **k)); return len(J['accessors']) - 1
ntri = 0
for (lift, mat), m in sorted(NETZ.items()):
    pos = np.vstack(m['p']).astype(np.float32); nor = np.vstack(m['n']); I = np.concatenate(m['i']).reshape(-1, 3)
    nq = np.zeros((len(nor), 4), np.int8); nq[:, :3] = np.round(nor / (np.linalg.norm(nor, axis=1, keepdims=True) + 1e-12) * 127)
    if mat not in mats:
        c, met, rau = FARBE[mat]; mats[mat] = len(J['materials']); J['materials'].append(dict(name=mat, pbrMetallicRoughness=dict(baseColorFactor=list(c) + [1], metallicFactor=met, roughnessFactor=rau)))
    at = dict(POSITION=acc(pos, 5126, 'VEC3', min=pos.min(0).tolist(), max=pos.max(0).tolist()), NORMAL=acc(nq, 5120, 'VEC3', normalized=True))
    ii = I.astype(np.uint16 if len(pos) < 65535 else np.uint32).reshape(-1, 1); idx = acc(ii, 5123 if ii.dtype == np.uint16 else 5125, 'SCALAR', 34963)
    n = f'{lift}_{mat}'; J['meshes'].append(dict(name=n, primitives=[dict(attributes=at, indices=idx, material=mats[mat])])); J['nodes'].append(dict(name=n, mesh=len(J['meshes']) - 1))
    J['scenes'][0]['nodes'].append(len(J['nodes']) - 1); ntri += len(I)
while len(bin_) % 4: bin_.append(0)
J['buffers'] = [dict(byteLength=len(bin_))]; js = json.dumps(J, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
with open(OUT + '/lifte.glb', 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bin_)
json.dump(KO, open(OUT + '/kollision.json', 'w'), separators=(',', ':'))
json.dump(dict(lifte=BERICHT, dreiecke=ntri, prismen=len(KO), hinweis='Linien aus OSM; Stuetzenhoehen, Spur, Durchhang und Sesselabstand nachempfunden'), open(OUT + '/lifte.json', 'w'), indent=1, ensure_ascii=False)
je = collections.Counter()
for (lift, mat), m in NETZ.items(): je[mat] += sum(len(i) for i in m['i']) // 3
print('Dreiecke je Material', dict(je))
print('Dreiecke', ntri, 'Netze', len(J['meshes']), 'GLB MB', round(os.path.getsize(OUT + '/lifte.glb') / 1e6, 2), 'Prismen', len(KO), 'kollision MB', round(os.path.getsize(OUT + '/kollision.json') / 1e6, 2))
