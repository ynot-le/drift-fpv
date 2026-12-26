# Heldenbauten: die zwei Dreierreihen Winderhitzer nördlich von Hochofen 5 (bei Hochofen 1 und 2) aus den Laserpunkten.
# Kuppeln als lokale Höchstwerte 34–52 m im 2-m-Raster, dann je Erhitzer Kreisanpassung (kleinste Quadrate, algebraisch) im Band 24–33 m mit
# nachgeführter Mitte, Radienprofil je 2 m, Kuppelspitze, Boden, Bühnenhöhen aus dem Ring knapp außerhalb des Mantels.
# Aufruf: python -I messen_cowper.py <auszug.npz> <ziel.json>
import sys, json
import numpy as np
p = np.load(sys.argv[1])['p'][:, :3].astype(float)

def kreis(x, z):
    A = np.c_[2 * x, 2 * z, np.ones(len(x))]; s = np.linalg.lstsq(A, x * x + z * z, rcond=None)[0]
    cx, cz = s[0], s[1]; r = np.sqrt(s[2] + cx * cx + cz * cz); return cx, cz, r, np.hypot(x - cx, z - cz) - r

# Kuppeln: Höchstwerte im Bereich nördlich von Hochofen 5
sel = (p[:, 0] > 60) & (p[:, 0] < 125) & (p[:, 2] > -140) & (p[:, 2] < -80); Q = p[sel]
i = ((Q[:, 0] - 60) // 2).astype(int); j = ((Q[:, 2] + 140) // 2).astype(int)
H = np.full((33, 31), -1.0); np.maximum.at(H, (i, j), Q[:, 1])
kand = [(60 + a * 2 + 1, -140 + b * 2 + 1) for a in range(2, 31) for b in range(2, 29) if 34 < H[a, b] < 52 and H[a, b] >= H[a - 2:a + 3, b - 2:b + 3].max()]
erh = []
for (cx, cz) in kand:
    for _ in range(4):
        S = p[(p[:, 1] > 24) & (p[:, 1] < 33) & (np.hypot(p[:, 0] - cx, p[:, 2] - cz) < 4.6)]
        for (ox, oz) in kand:
            if (ox, oz) != (cx, cz) and np.hypot(ox - cx, oz - cz) > 1: S = S[np.hypot(S[:, 0] - ox, S[:, 2] - oz) > np.hypot(S[:, 0] - cx, S[:, 2] - cz)]
        cx, cz, r, res = kreis(S[:, 0], S[:, 2])
    prof = {}
    for y in range(4, 36, 2):
        B = p[(p[:, 1] >= y) & (p[:, 1] < y + 2) & (np.hypot(p[:, 0] - cx, p[:, 2] - cz) < r + .8)]
        if len(B) > 8: prof[y] = round(float(np.median(np.hypot(B[:, 0] - cx, B[:, 2] - cz))), 2)
    top = float(p[np.hypot(p[:, 0] - cx, p[:, 2] - cz) < 1.2][:, 1].max())
    boden = float(np.percentile(p[np.hypot(p[:, 0] - cx, p[:, 2] - cz) < r + 4][:, 1], 2))
    ring = p[(np.hypot(p[:, 0] - cx, p[:, 2] - cz) > r + .3) & (np.hypot(p[:, 0] - cx, p[:, 2] - cz) < r + 2.0)]
    hy = np.histogram(ring[:, 1], bins=np.arange(0, 40, 1))[0]
    mantel = [v for y, v in prof.items() if 14 <= y <= 24]
    erh.append({'x': round(float(cx), 2), 'z': round(float(cz), 2), 'r_fit_24_33': round(float(r), 2), 'rms': round(float(np.sqrt((res ** 2).mean())), 3), 'n': int(len(res)),
                'r_mantel': round(float(np.median(mantel)), 2) if mantel else None, 'oben': round(top, 2), 'boden': round(boden, 2), 'profil': prof,
                'buehnen': [int(y) for y in np.argsort(hy[5:36])[::-1][:3] + 5 if hy[y] > 40]})
# Reihen: nach Abstand gruppieren (Nachbarn < 9 m)
erh.sort(key=lambda e: (e['z'], e['x'])); reihen = []
for e in erh:
    for rr in reihen:
        if any(np.hypot(e['x'] - q['x'], e['z'] - q['z']) < 9 for q in rr): rr.append(e); break
    else: reihen.append([e])
aus = {'quelle': '3D-Messdaten NRW, Laserpunkte (auszug.npz)', 'reihen': [sorted(rr, key=lambda e: e['x']) for rr in reihen]}

# Winderhitzer an Hochofen 5: die Mäntel sind schräg von oben kaum getroffen (Kreisanpassung im Band 8–40 m schwankt zwischen 4,3 und 5,7 m),
# die Hauben dagegen gut. Kugelanpassung (soft_l1) an die Haubenpunkte über 41,5 m je Erhitzer (Startwerte aus messen.py, Nachbarpunkte ausgenommen):
# Kugelmitte = Haubenansatz, Kugelradius = Mantelradius (mit Ringbühne am Ansatz eher etwas zu groß), Scheitel = Mitte + Radius.
from scipy.optimize import least_squares
SAAT = [(28.9, -19.9), (36.8, -15.6), (44.5, -11.0)]
ho5 = []
for (cx, cz) in SAAT:
    andere = [q for q in SAAT if q != (cx, cz)]
    S = p[(p[:, 1] > 41.5) & (np.hypot(p[:, 0] - cx, p[:, 2] - cz) < 6.5)]
    for (ox, oz) in andere: S = S[np.hypot(S[:, 0] - ox, S[:, 2] - oz) > np.hypot(S[:, 0] - cx, S[:, 2] - cz)]
    S = S[S[:, 1] < np.percentile(S[:, 1], 99.5)]
    f = least_squares(lambda q: np.sqrt((S[:, 0] - q[0]) ** 2 + (S[:, 1] - q[1]) ** 2 + (S[:, 2] - q[2]) ** 2) - q[3], [cx, 44, cz, 4.5], loss='soft_l1', f_scale=.25)
    X, Y, Z, R = f.x; res = np.sqrt((S[:, 0] - X) ** 2 + (S[:, 1] - Y) ** 2 + (S[:, 2] - Z) ** 2) - R; inl = np.abs(res) < .5
    ho5.append({'x': round(float(X), 2), 'z': round(float(Z), 2), 'kugel_y': round(float(Y), 2), 'kugel_r': round(float(R), 2), 'scheitel': round(float(Y + R), 2),
                'rms_innen': round(float(np.sqrt((res[inl] ** 2).mean())), 3), 'n_innen': int(inl.sum()), 'n': int(len(S)), 'oben': round(float(S[:, 1].max()), 2)})
aus['ho5'] = ho5
for e in ho5: print('HO5-Erhitzer', e)
for rr in aus['reihen']:
    print('Reihe:', [(e['x'], e['z'], e['r_fit_24_33'], e['r_mantel'], e['rms'], e['oben'], e['buehnen']) for e in rr])

json.dump(aus, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
