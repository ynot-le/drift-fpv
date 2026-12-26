# Hochofen 1 und 2 aus den Laserpunkten vermessen (Spielkoordinaten): obere Plattform (Höhe, Lage), Gerüst (Ecken-Suche),
# Ofenkreise je Höhenband, Bühnenhöhen, Rohre über der Plattform. Schreibt mess_ho2.json neben mess.json.
# Aufruf: python -I messen_ho2.py <auszug.npz> <ziel.json> [name:x:z …]   (Vorgabe ho2:61:-125 ho1:82:-164)
import sys, json, math
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull

p = np.load(sys.argv[1])['p'][:, :3].astype(float)
ziel = sys.argv[2]
ofen_liste = [(a.split(':')[0], float(a.split(':')[1]), float(a.split(':')[2])) for a in (sys.argv[3:] or ['ho2:61:-125', 'ho1:82:-164'])]
alle = {}

def kreis(xy, start, r0):
    f = lambda v: np.hypot(xy[:, 0] - v[0], xy[:, 1] - v[1]) - v[2]
    s = least_squares(f, [start[0], start[1], r0], loss='soft_l1', f_scale=0.3)
    res = f(s.x); return s.x, float(np.sqrt(np.mean(np.clip(res, -1.5, 1.5) ** 2))), int((np.abs(res) < 0.6).sum())

def rechteck(xy):
    H = xy[ConvexHull(xy).vertices]; best = None
    for i in range(len(H)):
        d = H[(i + 1) % len(H)] - H[i]; d /= np.linalg.norm(d); n = np.array([-d[1], d[0]])
        a, b = H @ d, H @ n; A = (a.max() - a.min()) * (b.max() - b.min())
        if best is None or A < best[0]: best = (A, d, n, a.min(), a.max(), b.min(), b.max())
    A, d, n, a0, a1, b0, b1 = best
    return d * (a0 + a1) / 2 + n * (b0 + b1) / 2, d, a1 - a0, b1 - b0

def messen(name, X0, Z0):
    m = (np.abs(p[:, 0] - X0) < 25) & (np.abs(p[:, 2] - Z0) < 25)
    q = p[m]; out = {}
    print('---', name, len(q), 'Punkte')
    # 1) obere Plattform: Punkte 58,5–60,5 m nahe der Spitze; Höhe = Median, Umriss = kleinstes Rechteck der dichten Zellen
    k = (q[:, 1] > 58.5) & (q[:, 1] < 60.6) & (np.hypot(q[:, 0] - X0, q[:, 2] - Z0) < 11)
    s = q[k]
    zellen = {}
    for x, y, z in s: zellen.setdefault((int(x // 1), int(z // 1)), []).append(y)
    dicht = np.array([(a + .5, b + .5) for (a, b), v in zellen.items() if len(v) >= 3])
    c, d, la, lb = rechteck(dicht)
    w = math.degrees(math.atan2(d[1], d[0])) % 90
    out['plattform'] = {'mitte': c.round(2).tolist(), 'winkel': round(w, 1), 'seiten': [round(la, 2), round(lb, 2)],
                        'y': round(float(np.median(s[:, 1])), 2), 'y10': round(float(np.percentile(s[:, 1], 10)), 2), 'punkte': int(len(s))}
    print('Plattform', out['plattform'])

    # Achsen des Gerüsts (Winkel der Plattform)
    W = math.radians(w); U = np.array([math.cos(W), math.sin(W)]); V = np.array([-U[1], U[0]])

    # 2) Gerüst: Eckstützen suchen. Für jede halbe Seite S die Punkte 20–52 m nahe den vier Ecklinien zählen (Mitte aus der Plattform)
    best = None
    for cx in np.arange(c[0] - 3, c[0] + 3.01, .5):
        for cz in np.arange(c[1] - 3, c[1] + 3.01, .5):
            for S in np.arange(5.5, 10.01, .25):
                n = 0
                for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    e = np.array([cx, cz]) + su * S * U + sw * S * V
                    kk = (np.hypot(q[:, 0] - e[0], q[:, 2] - e[1]) < .9) & (q[:, 1] > 20) & (q[:, 1] < 52)
                    n += min(int(kk.sum()), 400)
                if best is None or n > best[0]: best = (n, cx, cz, S)
    n, cx, cz, S = best
    out['geruest'] = {'mitte': [round(cx, 2), round(cz, 2)], 'halb': round(S, 2), 'punkte_ecken': n}
    print('Gerüst', out['geruest'])

    # 3) Ofen: Kreis je Höhenband innerhalb des Gerüsts, Ecken (1,5 m) ausgenommen
    A = np.array([cx, cz]); ofen = []
    for y0 in range(10, 50, 4):
        kk = (q[:, 1] >= y0) & (q[:, 1] < y0 + 4) & (np.hypot(q[:, 0] - cx, q[:, 2] - cz) < S - .8)
        xy = q[kk][:, [0, 2]]
        if len(xy) < 40: continue
        lu, lv = (xy - A) @ U, (xy - A) @ V
        xy = xy[(np.abs(np.abs(lu) - S) > 1.5) | (np.abs(np.abs(lv) - S) > 1.5)]
        (x, z, r), rms, nin = kreis(xy, A, 4.5)
        if 2 < r < 8 and np.hypot(x - cx, z - cz) < 3: ofen.append({'y': y0 + 2, 'x': round(float(x), 2), 'z': round(float(z), 2), 'r': round(float(r), 2), 'rms': round(rms, 3), 'n': nin})
    out['ofen'] = ofen
    for e in ofen: print('Ofen', e)

    # 4) Bühnen: Höhenhistogramm im Gerüst (0,5 m), Spitzen über dem 1,5-fachen Median
    kk = (np.abs((q[:, [0, 2]] - A) @ U) < S + .5) & (np.abs((q[:, [0, 2]] - A) @ V) < S + .5) & (q[:, 1] > 8)
    h, e = np.histogram(q[kk][:, 1], bins=np.arange(8, 62, .5)); med = np.median(h)
    spitzen = [round(float(e[i] + .25), 2) for i in range(1, len(h) - 1) if h[i] >= h[i - 1] and h[i] > h[i + 1] and h[i] > 1.8 * med and h[i] > 60]
    out['buehnen'] = spitzen; print('Bühnen', spitzen, 'Median je 0,5 m', med)

    # 5) über der Plattform: Kreise der Rohre in 61–64 m (Haufen je 3 m)
    oben = q[(q[:, 1] > 60.8) & (np.hypot(q[:, 0] - cx, q[:, 2] - cz) < S + 4)]
    rohre = []
    rest = oben.copy()
    for _ in range(4):
        if len(rest) < 25: break
        # dichtester Haufen
        zellen = {}
        for i, (x, y, z) in enumerate(rest): zellen.setdefault((int(x // 3), int(z // 3)), []).append(i)
        key = max(zellen, key=lambda t: len(zellen[t])); mid = rest[zellen[key]][:, [0, 2]].mean(0)
        nah = np.hypot(rest[:, 0] - mid[0], rest[:, 2] - mid[1]) < 3.5
        xy = rest[nah][:, [0, 2]]
        if len(xy) < 20: break
        (x, z, r), rms, nin = kreis(xy, mid, 1.5)
        if .4 < r < 3.5: rohre.append({'x': round(float(x), 2), 'z': round(float(z), 2), 'r': round(float(r), 2), 'oben': round(float(rest[nah][:, 1].max()), 2), 'rms': round(rms, 3), 'n': nin})
        rest = rest[~nah]
    out['rohre_oben'] = rohre
    for e in rohre: print('Rohr', e)
    return out

for name, x, z in ofen_liste: alle[name] = messen(name, x, z)
json.dump(alle, open(ziel, 'w'), ensure_ascii=False, indent=1, default=float)
print('geschrieben', ziel)
