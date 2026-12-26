# Heldenbauten Duisburg-Nord: Formen an die Laserpunkte anpassen (Kleinste Quadrate, robust), Ergebnis als JSON mit Restfehlern.
# Winderhitzer: Kugelkappe der Haube + Mantelkreis; Kamine: Kegelstumpf mit senkrechter Achse; Gasometer: Mantelkreis + Dachprofil.
# Aufruf: python -I messen.py <auszug.npz> <dgm_spiel.tif> <ziel.json>
import sys, json
import numpy as np, rasterio
from scipy.optimize import least_squares
from scipy import ndimage

p = np.load(sys.argv[1])['p']; P = p[:, :3].astype(np.float64)
with rasterio.open(sys.argv[2]) as f: dgm = f.read(1)
def boden(x, z):                                   # Gelände y an (x, z), Zellmitten x = −1499,5 + i
    i = int(np.clip(round(x + 1499.5), 0, 2999)); j = int(np.clip(round(z + 1499.5), 0, 2999)); return float(dgm[j, i])
def nahe(x, z, r, y0=-99, y1=999):
    d = np.hypot(P[:, 0] - x, P[:, 2] - z); m = (d < r) & (P[:, 1] > y0) & (P[:, 1] < y1); return P[m]
def kreis(q, a0, b0, r0):
    f = lambda t: np.hypot(q[:, 0] - t[0], q[:, 2] - t[1]) - t[2]
    e = least_squares(f, [a0, b0, r0], loss='soft_l1', f_scale=.15)
    res = f(e.x); return e.x, float(np.sqrt(np.mean(res[np.abs(res) < .6] ** 2))), int((np.abs(res) < .3).sum())
def kugel(q, a0, b0, c0, r0):
    f = lambda t: np.sqrt((q[:, 0] - t[0]) ** 2 + (q[:, 1] - t[2]) ** 2 + (q[:, 2] - t[1]) ** 2) - t[3]
    e = least_squares(f, [a0, b0, c0, r0], loss='soft_l1', f_scale=.15)
    res = f(e.x); return e.x, float(np.sqrt(np.mean(res[np.abs(res) < .6] ** 2)))
def kandidaten(x0, x1, z0, z1, hmin, abstand, s=.5):
    W, H = int((x1 - x0) / s), int((z1 - z0) / s)
    q = P[(P[:, 0] >= x0) & (P[:, 0] < x1) & (P[:, 2] >= z0) & (P[:, 2] < z1)]
    h = np.full((H, W), -9.0); np.maximum.at(h, (((q[:, 2] - z0) / s).astype(int), ((q[:, 0] - x0) / s).astype(int)), q[:, 1])
    h = ndimage.grey_closing(h, 3)
    mx = ndimage.maximum_filter(h, int(abstand / s)); j, i = np.where((h == mx) & (h > hmin))
    return sorted([(x0 + (a + .5) * s, z0 + (b + .5) * s, float(h[b, a])) for b, a in zip(j, i)], key=lambda t: -t[2])

aus = {'quelle': '3D-Messdaten NRW (Laserscanning, Kacheln 3dm_32_345_5705, 3dm_32_346_5705), Geobasis NRW, dl-de/zero-2-0', 'winderhitzer': [], 'kamine': [], 'gasometer': None}

# ---------------------------------------------------------------- Winderhitzer (Cowper): Haube als Kugelkappe, Mantel als Kreis
for gruppe, kasten in (('hochofen5', (15, 75, -50, 10)), ('hochofen2', (60, 130, -160, -70))):
    for (x, z, top) in kandidaten(*kasten, 24, 7):
        q = nahe(x, z, 9, top - 4.5, top + 1)
        if len(q) < 40: continue
        c, rms = kugel(q, x, z, top - 4, 4.5)
        a, b, cy, R = c
        if not (2 < R < 12 and np.hypot(a - x, b - z) < 6 and cy < top): continue
        # Mantel: Punkte 2–20 m unter dem Haubenansatz, radial 0,6–1,5 R
        w = nahe(a, b, R * 1.6, cy - 22, cy - 1.5); d = np.hypot(w[:, 0] - a, w[:, 2] - b); w = w[(d > R * .6) & (d < R * 1.5)]
        mantel = None
        if len(w) > 30:
            (ma, mb, mr), mrms, n = kreis(w, a, b, R); mantel = {'x': round(ma, 2), 'z': round(mb, 2), 'r': round(mr, 2), 'rms': round(mrms, 3), 'punkte': n}
        aus['winderhitzer'].append({'gruppe': gruppe, 'spitze_y': round(top, 2), 'kuppel': {'x': round(a, 2), 'z': round(b, 2), 'y': round(cy, 2), 'r': round(R, 2), 'rms': round(rms, 3), 'punkte': len(q)}, 'mantel': mantel, 'boden_y': round(boden(a, b), 2)})

# ---------------------------------------------------------------- Kamine: Kegelstumpf, senkrechte Achse (r = r0 + k·(y − 40))
for name, (x, z) in (('kamin_a', (23.5, 47.5)), ('kamin_b', (111.5, -71.5)), ('kamin_c', (169.5, -220.5))):
    q = nahe(x, z, 7, 3, 120); top = float(q[:, 1].max())
    # Kopf: höchste 1,5 m; Achse grob aus dem Kopf
    k = q[q[:, 1] > top - 1.5]; ax, az = k[:, 0].mean(), k[:, 2].mean()
    w = q[(q[:, 1] > 8) & (q[:, 1] < top - 2)]
    w = w[np.hypot(w[:, 0] - ax, w[:, 2] - az) < 6]
    f = lambda t: np.hypot(w[:, 0] - t[0], w[:, 2] - t[1]) - (t[2] + t[3] * (w[:, 1] - 40))
    e = least_squares(f, [ax, az, 3, -.02], loss='soft_l1', f_scale=.15); res = f(e.x)
    a, b, r0, kk = e.x; g = boden(a, b)
    # Kopfring: Radius aus den Kopfpunkten
    (ka, kb, kr), krms, kn = kreis(k, a, b, r0 + kk * (top - 40)) if len(k) > 12 else ((a, b, r0 + kk * (top - 40)), 0, 0)
    aus['kamine'].append({'name': name, 'x': round(a, 2), 'z': round(b, 2), 'boden_y': round(g, 2), 'spitze_y': round(top, 2), 'r_unten': round(r0 + kk * (g - 40), 2), 'r_oben': round(r0 + kk * (top - 40), 2),
                          'r_kopf': round(kr, 2), 'rms': round(float(np.sqrt(np.mean(res[np.abs(res) < .6] ** 2))), 3), 'punkte': int((np.abs(res) < .3).sum()), 'kopf_rms': round(krms, 3)})

# ---------------------------------------------------------------- Gasometer: Mantelkreis und Dachprofil
x, z = 181.4, -85.1
q = nahe(x, z, 30, -3, 40); top = float(np.percentile(q[:, 1], 99.5))
dach = q[q[:, 1] > top - 8]
ax, az = np.median(dach[:, 0]), np.median(dach[:, 2])
w = q[(q[:, 1] > 2) & (q[:, 1] < top - 6)]; d = np.hypot(w[:, 0] - ax, w[:, 2] - az); w = w[(d > 17) & (d < 27)]
(ga, gb, gr), grms, gn = kreis(w, ax, az, 22)
d = np.hypot(q[:, 0] - ga, q[:, 2] - gb)
profil = []
for r0 in np.arange(0, gr + 1.5, 1.0):
    m = (d >= r0) & (d < r0 + 1) & (q[:, 1] > 3)
    if m.sum() > 5: profil.append([round(r0 + .5, 1), round(float(np.percentile(q[m, 1], 90)), 2), int(m.sum())])
aus['gasometer'] = {'x': round(ga, 2), 'z': round(gb, 2), 'r': round(gr, 2), 'rms': round(grms, 3), 'punkte': gn, 'boden_y': round(boden(ga, gb + gr + 2), 2), 'dachprofil_r_y_n': profil}

# ---------------------------------------------------------------- Rohrbrücken: Achse in der Ebene (Hauptachse), Höhe linear, Breite aus der Querstreuung der Oberseite
aus['rohre'] = []
for name, a, b, y0, y1 in (('gichtgas_nordost', (62, -8), (152, -150), 13.5, 22), ('leitung_gasometer', (112, -17), (178, -125), 11, 17.5)):
    a = np.array(a, float); b = np.array(b, float); u = (b - a) / np.linalg.norm(b - a); n = np.array([-u[1], u[0]]); L = np.linalg.norm(b - a)
    for _ in range(3):
        d = P[:, [0, 2]] - a; t = d @ u; s_ = d @ n
        m = (t > 2) & (t < L - 2) & (np.abs(s_) < 3.5) & (P[:, 1] > y0) & (P[:, 1] < y1)
        q = P[m]; tt = t[m]; ss = s_[m]
        k = np.polyfit(tt, ss, 1); a = a + n * k[1]; u = u + n * k[0]; u /= np.linalg.norm(u); n = np.array([-u[1], u[0]])
    d = P[:, [0, 2]] - a; t = d @ u; s_ = d @ n
    m = (t > 2) & (t < L - 2) & (np.abs(s_) < 3.5) & (P[:, 1] > y0) & (P[:, 1] < y1); q = P[m]; tt = t[m]; ss = s_[m]
    # Oberkante je 2 m (90. Perzentil), dann Gerade
    st, ob = [], []
    for t0 in np.arange(0, L, 2.0):
        mm = (tt >= t0) & (tt < t0 + 2)
        if mm.sum() > 8: st.append(t0 + 1); ob.append(np.percentile(q[mm, 1], 90))
    kk = np.polyfit(st, ob, 1); rest = np.array(ob) - np.polyval(kk, st)
    breite = float(np.percentile(ss, 95) - np.percentile(ss, 5))
    aus['rohre'].append({'name': name, 'a': [round(float(a[0]), 2), round(float(a[1]), 2)], 'richtung': [round(float(u[0]), 4), round(float(u[1]), 4)], 'laenge': round(float(L), 1),
                         'oberkante_a': round(float(kk[1]), 2), 'steigung': round(float(kk[0]), 4), 'oberkante_rms': round(float(np.sqrt(np.mean(rest ** 2))), 3), 'breite': round(breite, 2),
                         'quer_mitte': round(float(np.median(ss)), 2), 'punkte': int(m.sum()), 'profil': [[round(x, 1), round(float(y), 2)] for x, y in zip(st, ob)]})
json.dump(aus, open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
print(json.dumps(aus, indent=1, ensure_ascii=False))
