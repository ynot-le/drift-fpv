# Baustein Anlagen, Schritt 4: Aufprall (Prismen) und landbare Flächen aus der Stufe „nah“ – so, wie sie gezeichnet wird.
# Verfahren: Punkte dicht auf die Dreiecke streuen (Abstand ~0,14 m), Säulen von ZELLE m Kantenlänge, darin belegte Höhenbänder
# (Lücken unter 0,45 m geschlossen). Jedes Band bekommt den engsten Umriss aus achsparallelem Rechteck und gedrehtem Rechteck
# (Hauptachse der Punkte, + RAND): Schräge Wände werden so zu dünnen Platten statt zu Kästchen. Danach werden Nachbarn gleicher Höhe
# zusammengelegt, solange das umschließende Rechteck kaum größer wird als beide zusammen (keine L-Formen, keine Bögen).
# Oben flache Bänder (Höhenspanne der obersten 0,5 m unter 0,25 m, Normale steil) sind landbar.
# Format (Spielcode, hinweis_spielcode.md): [[ [[x,z],…], yUnten, yOben, name, landbar? ], …]
# Aufruf: python -I anlagen_kollision.py <lod-ordner> <ziel-ordner> [zelle]
import glob, json, math, os, sys
import numpy as np

lod, ziel = sys.argv[1:3]
ZELLE = float(sys.argv[3]) if len(sys.argv) > 3 else .5
DY = .25            # Höhenraster der Bänder
LUECKE = .45        # kleinere Lücken gelten als zu
RAND = float(os.environ.get('RAND', .04))   # Rand um die Punkte (negativ: Prisma etwas innerhalb der rauen Oberfläche)
ABSTAND = .14
DYM, DYF = float(os.environ.get('DYM', .15)), .08  # Höhenabweichung beim Zusammenlegen (flach: Oberkante)
DYS = float(os.environ.get('DYS', .3))               # dasselbe für dünne Platten
rng = np.random.default_rng(7)

# Benannte Teile (Absturzmeldung): Lage aus RAHMEN.json „bauten“ und Luftbild, Radius in m
NAMEN = [('Hochofen 5', 0, -3, 32), ('Hochofen 2', 72, -133, 38), ('Winderhitzer', 44, -62, 22), ('Winderhitzer', 100, -190, 24),
         ('Kamin', 23.5, 47.5, 6), ('Kamin', 111.5, -71.5, 6), ('Kamin', 169.5, -220.5, 6), ('Gasometer', 181.4, -85.1, 30),
         ('Kraftzentrale', 92, 102, 80), ('Möllerbunker', 35, -205, 120), ('Gießhalle', 106, -143, 30), ('Gebläsehalle', 183, -158, 30),
         ('Hauptschalthaus', 181, 29, 22), ('Schalthaus Ost', 177, -231, 15), ('Krokodil', -41, -95, 15), ('Emscherhalle', 415, -437, 60)]


def name_bei(x, z):
    best, bd = 'Anlage', 1e9
    for n, nx, nz, r in NAMEN:
        d = math.hypot(x - nx, z - nz)
        if d < r and d / r < bd:
            best, bd = n, d / r
    return best


# ---- Punkte streuen
P_all, N_all = [], []
for p in sorted(glob.glob(os.path.join(lod, '*.npz'))):
    q = np.load(p, allow_pickle=True)
    if 'nah_idx' not in q: continue
    V = q['nah_pos'].astype(np.float64); I = q['nah_idx']
    T = V[I]
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    cr = np.cross(e1, e2); A = np.linalg.norm(cr, axis=1) / 2
    nrm = cr / np.maximum(2 * A[:, None], 1e-12)
    n = np.maximum(1, np.ceil(A / ABSTAND ** 2).astype(int))
    rep = np.repeat(np.arange(len(T)), n)
    r1 = rng.random(len(rep)); r2 = rng.random(len(rep))
    f = r1 + r2 > 1; r1[f] = 1 - r1[f]; r2[f] = 1 - r2[f]
    pts = T[rep, 0] + e1[rep] * r1[:, None] + e2[rep] * r2[:, None]
    pts = np.concatenate([pts, T.reshape(-1, 3), ((T + np.roll(T, 1, axis=1)) / 2).reshape(-1, 3)])
    ny = np.concatenate([np.abs(nrm[rep, 1]), np.repeat(np.abs(nrm[:, 1]), 3), np.repeat(np.abs(nrm[:, 1]), 3)])
    P_all.append(pts); N_all.append(ny.astype(np.float32))
P = np.concatenate(P_all); NY = np.concatenate(N_all)
# Teilbereich (Umgebung TEIL=innen|aussen um KERN=x,z,r): im Kern feine Zellen, außen gröbere – die Dateigröße bleibt im Rahmen
if os.environ.get('TEIL'):
    kx, kz, kr = map(float, os.environ['KERN'].split(','))
    drin = np.hypot(P[:, 0] - kx, P[:, 2] - kz) < kr
    w = drin if os.environ['TEIL'] == 'innen' else ~drin
    P, NY = P[w], NY[w]
print('Punkte', len(P), flush=True)

# ---- Zellen, Bänder und Scheiben (Punkte sortiert nach Zelle, dann Höhe)
# Ein Band (zusammenhängende Höhe in einer Säule) wird in Scheiben von SH m geteilt; aufeinanderfolgende Scheiben bleiben beisammen,
# solange keine Seite des Umrisses um mehr als TOL springt (Kamine verjüngen sich, Wände neigen sich, Dächer kragen aus).
SH, TOL = float(os.environ.get('SH', .5)), float(os.environ.get('TOL', .12))
ix = np.floor(P[:, 0] / ZELLE).astype(np.int64); iz = np.floor(P[:, 2] / ZELLE).astype(np.int64); iy = np.floor(P[:, 1] / DY).astype(np.int64)
ordn = np.lexsort((P[:, 1], iz, ix))
ix, iz, iy, P, NY = ix[ordn], iz[ordn], iy[ordn], P[ordn], NY[ordn]
zelle_neu = np.ones(len(P), bool); zelle_neu[1:] = (ix[1:] != ix[:-1]) | (iz[1:] != iz[:-1])
band_neu = zelle_neu.copy(); band_neu[1:] |= np.diff(iy) * DY > LUECKE + DY
S = np.flatnonzero(band_neu); E = np.append(S[1:], len(P)); nb = len(S)
oberstes = np.append(zelle_neu[S[1:]], True)                       # letztes Band der Zelle
bid = np.repeat(np.arange(nb), E - S)
x, y, z = P[:, 0], P[:, 1], P[:, 2]
cnt = (E - S).astype(np.float64)
mx = np.add.reduceat(x, S) / cnt; mz = np.add.reduceat(z, S) / cnt
dx = x - mx[bid]; dz = z - mz[bid]
cxx = np.add.reduceat(dx * dx, S); czz = np.add.reduceat(dz * dz, S); cxz = np.add.reduceat(dx * dz, S)
th = .5 * np.arctan2(2 * cxz, cxx - czz); ct, st = np.cos(th), np.sin(th)
pu = dx * ct[bid] + dz * st[bid]; pv = -dx * st[bid] + dz * ct[bid]
yb0 = np.minimum.reduceat(y, S)
sl = np.floor((y - yb0[bid]) / SH).astype(np.int64)
sch_neu = band_neu.copy(); sch_neu[1:] |= sl[1:] != sl[:-1]
SS = np.flatnonzero(sch_neu); SE = np.append(SS[1:], len(P)); ns = len(SS)
sb = bid[SS]                                                        # Band jeder Scheibe
R_ = lambda f, a: f.reduceat(a, SS)
su0, su1, sv0, sv1 = R_(np.minimum, pu), R_(np.maximum, pu), R_(np.minimum, pv), R_(np.maximum, pv)
sx0, sx1, sz0, sz1 = R_(np.minimum, x), R_(np.maximum, x), R_(np.minimum, z), R_(np.maximum, z)
sy0, sy1 = R_(np.minimum, y), R_(np.maximum, y)
sny = np.add.reduceat(NY, SS) / (SE - SS)
letzte_scheibe = np.append(sb[1:] != sb[:-1], True)
# Scheiben zu Gruppen: neue Gruppe bei neuem Band oder wenn eine Seite (gedreht oder achsparallel) mehr als TOL streut
gruppe = np.zeros(ns, np.int64); g = -1
for k in range(ns):
    if k == 0 or sb[k] != sb[k - 1]:
        g += 1; m = [su0[k], su0[k], su1[k], su1[k], sv0[k], sv0[k], sv1[k], sv1[k], sx0[k], sx0[k], sx1[k], sx1[k], sz0[k], sz0[k], sz1[k], sz1[k]]
    else:
        w = (su0[k], su1[k], sv0[k], sv1[k], sx0[k], sx1[k], sz0[k], sz1[k])
        n_ = [min(m[2 * i], w[i]) if j == 0 else max(m[2 * i + 1], w[i]) for i in range(8) for j in (0, 1)]
        if all(n_[2 * i + 1] - n_[2 * i] <= TOL for i in range(8)): m = n_
        else:
            g += 1; m = [su0[k], su0[k], su1[k], su1[k], sv0[k], sv0[k], sv1[k], sv1[k], sx0[k], sx0[k], sx1[k], sx1[k], sz0[k], sz0[k], sz1[k], sz1[k]]
    gruppe[k] = g
GS = np.flatnonzero(np.append(True, gruppe[1:] != gruppe[:-1])); ng = len(GS)
G_ = lambda f, a: f.reduceat(a, GS)
gb = sb[GS]
u0, u1, v0, v1 = G_(np.minimum, su0) - RAND, G_(np.maximum, su1) + RAND, G_(np.minimum, sv0) - RAND, G_(np.maximum, sv1) + RAND
x0, x1, z0, z1 = G_(np.minimum, sx0) - RAND, G_(np.maximum, sx1) + RAND, G_(np.minimum, sz0) - RAND, G_(np.maximum, sz1) + RAND
y0, y1 = G_(np.minimum, sy0) - .02, G_(np.maximum, sy1) + .02


def mindest(a0, a1, m=.1):
    """Jede Ausdehnung mindestens m (dünne Bleche und Rohre verschwinden sonst beim negativen Rand)."""
    c = (a0 + a1) / 2; h = np.maximum((a1 - a0) / 2, m / 2); return c - h, c + h


u0, u1 = mindest(u0, u1); v0, v1 = mindest(v0, v1); x0, x1 = mindest(x0, x1); z0, z1 = mindest(z0, z1); y0, y1 = mindest(y0, y1)
a_obb = (u1 - u0) * (v1 - v0); a_aabb = (x1 - x0) * (z1 - z0)
# flach oben: die oberste Scheibe des obersten Bands der Zelle eben (< 0,25 m) und steil beschienen (mittlere |n_y| > 0,9)
gl = np.append(GS[1:], ns) - 1                                      # letzte Scheibe jeder Gruppe
flach = letzte_scheibe[gl] & oberstes[gb] & (sy1[gl] - sy0[gl] < .25) & (sny[gl] > .9)
gix, giz = ix[SS[GS]], iz[SS[GS]]
gct, gst, gmx, gmz = ct[gb], st[gb], mx[gb], mz[gb]
print('Bänder', nb, 'Scheiben', ns, 'Gruppen', ng, 'davon gedreht', int((a_obb < a_aabb * .9).sum()), flush=True)


def ecken_band(k):
    if a_obb[k] < a_aabb[k] * .9:
        c, s, cx, cz = gct[k], gst[k], gmx[k], gmz[k]
        return [(cx + u * c - v * s, cz + u * s + v * c) for u, v in ((u0[k], v0[k]), (u1[k], v0[k]), (u1[k], v1[k]), (u0[k], v1[k]))]
    return [(x0[k], z0[k]), (x1[k], z0[k]), (x1[k], z1[k]), (x0[k], z1[k])]


def rechteck(pts):
    """Engstes Rechteck um wenige Punkte: achsparallel oder entlang der Hauptachse; (Fläche, Ecken)."""
    n = len(pts); sx = sum(p[0] for p in pts) / n; sz = sum(p[1] for p in pts) / n
    a = b = c = 0.0
    for px, pz in pts:
        ex, ez = px - sx, pz - sz; a += ex * ex; b += ez * ez; c += ex * ez
    t = .5 * math.atan2(2 * c, a - b); co, si = math.cos(t), math.sin(t)
    us = [(px - sx) * co + (pz - sz) * si for px, pz in pts]; vs = [-(px - sx) * si + (pz - sz) * co for px, pz in pts]
    ua, ub, va, vb = min(us), max(us), min(vs), max(vs)
    xa, xb, za, zb = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    if (ub - ua) * (vb - va) < (xb - xa) * (zb - za):
        return (ub - ua) * (vb - va), [(sx + u * co - v * si, sz + u * si + v * co) for u, v in ((ua, va), (ub, va), (ub, vb), (ua, vb))]
    return (xb - xa) * (zb - za), [(xa, za), (xb, za), (xb, zb), (xa, zb)]


# ---- Zusammenlegen: Bänder in Reihenfolge (z, x); Kandidaten sind Prismen in den schon besuchten Nachbarzellen (links, oben, oben links, oben rechts)
prismen = []          # [ecken, fläche, y0, y1, flach]
in_zelle = {}
reihen = np.lexsort((y0, gix, giz))
for k in reihen:
    k = int(k); cx_, cz_ = int(gix[k]), int(giz[k])
    e_b = ecken_band(k); a_b = float(min(a_obb[k], a_aabb[k])); fl = bool(flach[k])
    best, best_zu, best_a, best_e = None, None, None, None
    for nx_, nz_ in ((cx_ - 1, cz_), (cx_, cz_ - 1), (cx_ - 1, cz_ - 1), (cx_ + 1, cz_ - 1)):
        for pid in set(in_zelle.get((nx_, nz_), ())):
            p = prismen[pid]
            dym = DYS if (y1[k] - y0[k] < .6 and p[3] - p[2] < .9) else DYM          # flache Platten (Dächer, Bleche): Treppe darf gröber sein
            if p[4] != fl or abs(p[2] - y0[k]) > dym or abs(p[3] - y1[k]) > (DYF if fl else dym): continue
            a_u, e_u = rechteck(p[0] + e_b)
            zu = a_u - p[1] - a_b
            if zu <= max(.02, .1 * a_b) and (best is None or zu < best_zu):
                best, best_zu, best_a, best_e = pid, zu, a_u, e_u
    if best is None:
        prismen.append([e_b, a_b, float(y0[k]), float(y1[k]), fl]); best = len(prismen) - 1
    else:
        p = prismen[best]; p[0] = best_e; p[1] = best_a; p[2] = min(p[2], float(y0[k])); p[3] = max(p[3], float(y1[k]))
    in_zelle.setdefault((cx_, cz_), []).append(best)
print('Prismen', len(prismen), 'davon landbar', sum(1 for p in prismen if p[4]), flush=True)

aus, landbar = [], []
for ecken, fl_a, ya, yb, fl in prismen:
    if yb - ya < .1: yb = ya + .1
    cx = sum(e[0] for e in ecken) / 4; cz = sum(e[1] for e in ecken) / 4
    n = name_bei(cx, cz)
    um = [[round(e[0], 2), round(e[1], 2)] for e in ecken]
    e = [um, round(ya, 2), round(yb, 2), n]
    if fl:
        e.append(True)
        if fl_a >= 4: landbar.append({'name': n, 'umriss': um, 'y': round(yb, 2)})
    aus.append(e)
os.makedirs(ziel, exist_ok=True)
with open(os.path.join(ziel, 'kollision.json'), 'w') as f:
    json.dump(aus, f, separators=(',', ':'), ensure_ascii=False)
with open(os.path.join(ziel, 'landbar.json'), 'w') as f:
    json.dump(landbar, f, separators=(',', ':'), ensure_ascii=False)
print('kollision.json', round(os.path.getsize(os.path.join(ziel, 'kollision.json')) / 1e6, 2), 'MB', 'landbar', len(landbar))
