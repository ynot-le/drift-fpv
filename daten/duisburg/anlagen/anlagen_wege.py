# Baustein Anlagen, Schritt 4b: aus kollision.json (so, wie das Spiel prallt und landet)
#   landeplaetze.json  höchste landbare Stelle je Bau: oben flaches Prisma (5. Feld true), im Umkreis 0,75 m eben (± 0,15 m) und nichts darüber
#   durchfluege.json   Strecken unter Rohr- und Bandbrücken, die mit 0,6 m Abstand frei sind (Prüfung durchflug_frei in test/duisburg.cjs)
# Aufruf: python -I anlagen_wege.py <aus-ordner> <dgm1-ordner> <osm_anlagen.json> [<baeume.json>]
#   Mit baeume.json (Baustein Umland) halten die Durchflüge 1 m Abstand zu Stamm und Krone jedes Baums (Maße wie berlin.js: Krone = Sechseck mit
#   0,45 · gezeichneter Breite, gezeichnet = Durchmesser begrenzt auf 0,6 … 1,7 · Kronenmaß der Art · Höhe; Kronenmaße aus wald.json/baeume.json).
import glob, json, math, os, sys
from collections import defaultdict
import numpy as np
import rasterio
from scipy import ndimage

aus, dgm_ordner, osm_pfad = sys.argv[1:4]
baeume_pfad = sys.argv[4] if len(sys.argv) > 4 else None
E0, N0, H0 = 345860.0, 5705560.0, 26.8
X0, X1, Z0, Z1 = -480.0, 640.0, -740.0, 360.0
C = .5
NX, NZ = int((X1 - X0) / C), int((Z1 - Z0) / C)

E_a, N_a = 345000.0, 5707000.0
dgm = np.full((2000, 2000), np.nan, np.float32)
for f in glob.glob(os.path.join(dgm_ordner, 'dgm1_32_34[56]_570[56]_1_nw_2025.tif')):
    with rasterio.open(f) as r:
        a = r.read(1).astype(np.float32); t = r.transform
        c0 = int(round(t.c - E_a)); r0 = int(round(N_a - t.f))
        dgm[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a


def gel(x, z):
    fx = np.asarray(x) + E0 - E_a - .5; fy = N_a - (N0 - np.asarray(z)) - .5
    x0 = np.clip(np.floor(fx).astype(int), 0, 1998); y0 = np.clip(np.floor(fy).astype(int), 0, 1998)
    tx = np.clip(fx - x0, 0, 1); ty = np.clip(fy - y0, 0, 1)
    return dgm[y0, x0] * (1 - tx) * (1 - ty) + dgm[y0, x0 + 1] * tx * (1 - ty) + dgm[y0 + 1, x0] * (1 - tx) * ty + dgm[y0 + 1, x0 + 1] * tx * ty - H0


K = json.load(open(os.path.join(aus, 'kollision.json')))
Q = np.array([[min(p[0] for p in e[0]), max(p[0] for p in e[0]), min(p[1] for p in e[0]), max(p[1] for p in e[0]), e[1], e[2], 1.0 if len(e) > 4 and e[4] is True else 0.0] for e in K])
print('Prismen', len(Q))

# ---- Raster 0,5 m: höchste Oberkante (und ob landbar), tiefste Unterkante
oben = np.full((NZ, NX), -1e9, np.float32); oben_l = np.zeros((NZ, NX), bool); unten = np.full((NZ, NX), 1e9, np.float32)
for x0, x1, z0, z1, y0, y1, fl in Q:
    j0, j1 = int(np.floor((x0 - X0) / C)), int(np.ceil((x1 - X0) / C)); i0, i1 = int(np.floor((z0 - Z0) / C)), int(np.ceil((z1 - Z0) / C))
    if j1 <= 0 or i1 <= 0 or j0 >= NX or i0 >= NZ: continue
    j0, i0 = max(j0, 0), max(i0, 0)
    sub = oben[i0:i1, j0:j1]; neu = y1 > sub
    oben_l[i0:i1, j0:j1][neu] = fl > 0; sub[neu] = y1
    np.minimum(unten[i0:i1, j0:j1], y0, out=unten[i0:i1, j0:j1])
xs = X0 + (np.arange(NX) + .5) * C; zs = Z0 + (np.arange(NZ) + .5) * C
G = gel(xs[None, :].repeat(NZ, 0), zs[:, None].repeat(NX, 1)).astype(np.float32)

# ---- Prismen-Raster 2 m (für genaue Prüfungen)
PG = np.array([e[0] for e in K], dtype=np.float64)              # (n, 4, 2), konvexe Vierecke
raster = defaultdict(list)
for n_, (x0, x1, z0, z1, y0, y1, fl) in enumerate(Q):
    for a in range(int(math.floor(x0 / 2)), int(math.floor(x1 / 2)) + 1):
        for b in range(int(math.floor(z0 / 2)), int(math.floor(z1 / 2)) + 1):
            raster[(a, b)].append(n_)


def im_vieleck(n_, x, z):
    p = PG[n_]; q = np.roll(p, -1, 0)
    k = (q[:, 0] - p[:, 0]) * (z - p[:, 1]) - (q[:, 1] - p[:, 1]) * (x - p[:, 0])
    return bool((k >= -1e-9).all() or (k <= 1e-9).all())


def platz_pruefen(x, z):
    """Wie das Spiel (duisburg_bau.js frei): Oberkante o des höchsten Prismas genau unter (x, z), landbar; Kugel 0,3 m bei o + 0,35 … 3,55 trifft nichts."""
    um = [n_ for a in (int(math.floor(x / 2)) - 1, int(math.floor(x / 2)), int(math.floor(x / 2)) + 1)
          for b in (int(math.floor(z / 2)) - 1, int(math.floor(z / 2)), int(math.floor(z / 2)) + 1) for n_ in raster.get((a, b), ())]
    um = list(set(um))
    unter = [n_ for n_ in um if Q[n_, 0] <= x <= Q[n_, 1] and Q[n_, 2] <= z <= Q[n_, 3] and im_vieleck(n_, x, z)]
    if not unter: return None
    t = max(unter, key=lambda n_: Q[n_, 5])
    o = float(Q[t, 5])
    if Q[t, 6] < 1: return None
    for n_ in um:
        x0, x1, z0, z1, y0, y1, _ = Q[n_]
        if y1 <= o + .05 or y0 >= o + .35 + 3.2 + .3: continue
        dx = max(x0 - x, 0, x - x1); dz = max(z0 - z, 0, z - z1)
        if dx * dx + dz * dz <= .3 * .3 + 1e-9: return None
    return o


# ---- Landeplätze
eben = oben_l.copy()
for di in (-1, 0, 1):
    for dj in (-1, 0, 1):
        v = np.roll(np.roll(oben, di, 0), dj, 1); vl = np.roll(np.roll(oben_l, di, 0), dj, 1)
        eben &= vl & (np.abs(v - oben) < .15)
# (name, Mitte x, z, Umkreis r oder OSM-Umriss, Höhe über Grund von, bis)
osm = {e['id']: e for e in json.load(open(osm_pfad))}
import shapely
from shapely.geometry import Polygon
PLAETZE = [('gichtbuehne', -0.1, -2.8, 25, 2, 1e9), ('hochofen_2', 71.8, -132.8, 30, 2, 1e9), ('gasometer', 181.4, -85.1, 22, 2, 1e9),
           ('moellerbunker', 39.5, -200.6, 24962237, 5, 16), ('kraftzentrale', 69.7, 120.3, 24949249, 2, 1e9)]
plaetze = []
X, Z = np.meshgrid(xs, zs)
for name, cx, cz, r, hmin, hmax in PLAETZE:
    if r > 1000:      # OSM-Umriss
        um = np.array(osm[r]['umriss']); um = np.column_stack([um[:, 0] - E0, N0 - um[:, 1]])
        drin = shapely.contains_xy(Polygon(um), X, Z)
    else:
        drin = np.hypot(X - cx, Z - cz) < r
    w = eben & drin & (oben - G > hmin) & (oben - G < hmax)
    if not w.any(): print('kein Platz', name); continue
    y = oben[w]; hoechst = y.max()
    if r > 1000:
        # lange Bauten (Bunker, Halle): nahe der Mitte des Umrisses, höchstens 1,5 m unter der höchsten Stelle, in ebener Umgebung
        k = np.flatnonzero(w.ravel())[(y >= hoechst - 1.5)]
        dicht = ndimage.uniform_filter(eben.astype(np.float32), 7).ravel()[k]
        if (dicht >= .9).any(): k = k[dicht >= .9]
        ii, jj = np.divmod(k, NX)
        folge = k[np.argsort(np.hypot(xs[jj] - cx, zs[ii] - cz), kind='stable')]
    else:
        # Bühne oben auf dem Bau: unter den höchsten die Stelle mit den meisten ebenen Nachbarn (Mitte der Bühne)
        k = np.flatnonzero(w.ravel())[(y >= hoechst - .3)]
        dicht = ndimage.uniform_filter(eben.astype(np.float32), 7).ravel()[k]
        folge = k[np.argsort(-dicht, kind='stable')]
    gefunden = None
    for b in folge[:2000]:
        i, j = divmod(int(b), NX)
        o = platz_pruefen(float(xs[j]), float(zs[i]))
        if o is not None: gefunden = (i, j, o); break
    if gefunden is None: print('kein freier Platz', name); continue
    i, j, o = gefunden
    plaetze.append({'name': name, 'x': round(float(xs[j]), 2), 'y': o, 'z': round(float(zs[i]), 2), 'ueber_grund': round(float(o - G[i, j]), 1)})
json.dump(plaetze, open(os.path.join(aus, 'landeplaetze.json'), 'w'), ensure_ascii=False, indent=1)
print('Landeplätze', json.dumps(plaetze, ensure_ascii=False))

# ---- Durchflüge: Zellen mit Überbau, lichte Höhe ≥ 4 m; je Gruppe eine Strecke quer darunter auf halber lichter Höhe
def frei(x, y, z, r):
    for a in range(int(math.floor((x - r) / 2)), int(math.floor((x + r) / 2)) + 1):
        for b in range(int(math.floor((z - r) / 2)), int(math.floor((z + r) / 2)) + 1):
            for n_ in raster.get((a, b), ()):
                x0, x1, z0, z1, y0, y1, _ = Q[n_]
                if y0 - r < y < y1 + r:
                    dx = max(x0 - x, 0, x - x1); dz = max(z0 - z, 0, z - z1)
                    if dx * dx + dz * dz <= r * r: return False
    return True


# Bäume (Stamm, Krone) als senkrechte Zylinder in einem 4-m-Raster, eingetragen mit 1,6 m Rand
BAUM = defaultdict(list)
# Kronenmaß je Art wie im Spiel (wald.json vor baeume/baeume.json)
KRONE = {'kiefer': .345, 'eiche': .401, 'birke': .361, 'robinie': .452, 'pappel': .41, 'altkiefer': .44, 'jungbaum': .471, 'strauch': .71,
         'farn': 1.112, 'ahorn': .638, 'linde': .592, 'platane': .895}
if baeume_pfad:
    _bj = json.load(open(baeume_pfad)); arten = _bj.get('arten', [])
    for t in _bj.get('instanzen', []):
        bx, bz, h, d = t[0], t[1], t[2], t[3]; ans = t[5] if len(t) > 5 else None; g0 = t[6] if len(t) > 6 else float(gel(bx, bz))
        if not (X0 - 20 < bx < X1 + 20 and Z0 - 20 < bz < Z1 + 20): continue
        k_ = KRONE.get(arten[t[4]] if len(t) > 4 and t[4] < len(arten) else '', .62); gez = min(max(d, .6 * k_ * h), 1.7 * k_ * h) if h > 0 else d
        for (r_, u_, o_) in ((.25, g0 - .5, g0 + max(ans if ans is not None else h * .3, h * .5)),
                             (.45 * gez, g0 + max(1.5, ans if ans is not None else h * .38), g0 + h * .92)):
            for a_ in range(int(math.floor((bx - r_ - 1.6) / 4)), int(math.floor((bx + r_ + 1.6) / 4)) + 1):
                for b_ in range(int(math.floor((bz - r_ - 1.6) / 4)), int(math.floor((bz + r_ + 1.6) / 4)) + 1):
                    BAUM[(a_, b_)].append((bx, bz, r_, u_, o_))
    print('Bäume aus', os.path.basename(baeume_pfad), sum(len(v) for v in BAUM.values()), 'Einträge', flush=True)


def baum_frei(x, y, z, r):
    for bx, bz, r_, u_, o_ in BAUM.get((int(math.floor(x / 4)), int(math.floor(z / 4))), ()):
        if u_ - r < y < o_ + r and math.hypot(x - bx, z - bz) < r_ + r: return False
    return True


licht = np.where(unten < 1e8, unten - G, 0)
ueber = (licht >= 4) & (oben < 1e8)
lab, n = ndimage.label(ueber, structure=np.ones((3, 3)))
kand = []
for k, sl in enumerate(ndimage.find_objects(lab), 1):
    m = lab[sl] == k
    if m.sum() < 12: continue
    ii, jj = np.nonzero(m); ii = ii + sl[0].start; jj = jj + sl[1].start
    P = np.column_stack([xs[jj], zs[ii]]); c = P.mean(0)
    u, s, vt = np.linalg.svd(P - c, full_matrices=False)
    achse = vt[0]; quer = np.array([-achse[1], achse[0]])
    if s[0] < 2 * max(s[1], 1e-6): continue                  # langgestreckt (Brücke), nicht flächig (Dach)
    for t in np.linspace(-.3, .3, 7) * (s[0] / math.sqrt(len(P)) * 2):
        mx, mz = c + achse * t
        i, j = int((mz - Z0) / C), int((mx - X0) / C)
        if not (0 <= i < NZ and 0 <= j < NX) or not ueber[i, j]: continue
        kand.append((float(licht[i, j]), mx, mz, quer, k))
kand.sort(key=lambda e: -e[0])
wege, gruppen = [], set()
for lh, mx, mz, quer, k in kand:
    if k in gruppen or any(math.hypot(mx - w_['mitte'][0], mz - w_['mitte'][1]) < 60 for w_ in wege): continue
    for L in (30, 24, 18, 14):
        s = np.linspace(-L / 2, L / 2, int(L / .25) + 1)
        px = mx + quer[0] * s; pz = mz + quer[1] * s
        g = gel(px, pz)
        y = float(gel(mx, mz)) + lh / 2
        if (y - g < 1.2).any(): continue
        if all(frei(px[q], y, pz[q], .6) and baum_frei(px[q], y, pz[q], 1.0) for q in range(len(s))):
            wege.append({'name': 'Unter der Rohrbrücke %d' % (len(wege) + 1), 'von': [round(float(px[0]), 2), round(y, 2), round(float(pz[0]), 2)],
                         'bis': [round(float(px[-1]), 2), round(y, 2), round(float(pz[-1]), 2)], 'mitte': [round(mx, 1), round(mz, 1)], 'lichte_hoehe': round(lh, 1)})
            gruppen.add(k); break
    if len(wege) >= 3: break
json.dump([{k: v for k, v in w_.items() if k in ('name', 'von', 'bis')} for w_ in wege], open(os.path.join(aus, 'durchfluege.json'), 'w'), ensure_ascii=False, indent=1)
print('Durchflüge', json.dumps(wege, ensure_ascii=False))
