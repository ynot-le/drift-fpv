# Passt den Scan ins LiDAR-Gelände ein (MASE PST 2009/2010, EPSG:25832): Drehung um die Hochachse, Maßstab, Verschiebung.
# Aufruf: python -I einpassen.py <scan_raster.npz> <dsm_utm.npz> <dtm_utm.npz> <ziel.json>
# Vergleich der Oberseite des Scans (größte Höhe je 1-m-Zelle) mit dem DSM First (beides „von oben gesehen“, Bäume
# inbegriffen). Robuste kleinste Quadrate (soft_l1, 1 m), danach nur die stabilen Zellen (Fels und Wiese, Abweichung
# unter 3 m) erneut. Startwert aus zwei Gipfeln (Torre Grande und dem 2294-m-Gipfel), Höhenversatz ~ Geoid (z = Ellipsoidhöhe).
import sys, json, numpy as np
from scipy.optimize import least_squares
from scipy.ndimage import map_coordinates
sr = np.load(sys.argv[1]); h = sr['hoch']; x0 = float(sr['x0']); y0 = float(sr['y0']); zs = float(sr['zelle'])
ds = np.load(sys.argv[2]); D = ds['h']; E0 = float(ds['E0']); N1 = float(ds['N1']); dz = float(ds['zelle'])
dt = np.load(sys.argv[3]); T = dt['h']
r, c = np.nonzero(np.isfinite(h))
X = x0 + (c + .5) * zs; Y = y0 + (r + .5) * zs; Z = h[r, c].astype(np.float64)
# Bezugspunkt = Mitte des Scans (entkoppelt Drehung/Maßstab von der Verschiebung)
xm, ym, zm = X.mean(), Y.mean(), Z.mean()
def abfragen(R, E, N):
    cc = (E - E0) / dz - .5; rr = (N1 - N) / dz - .5
    return map_coordinates(R, [rr, cc], order=1, mode='constant', cval=np.nan)
def trafo(p, X, Y, Z):
    th, s, tE, tN, tH = p
    co, si = np.cos(th), np.sin(th)
    dx, dy = (X - xm) * s, (Y - ym) * s
    return co * dx - si * dy + tE, si * dx + co * dy + tN, (Z - zm) * s + tH
def rest(p, X, Y, Z, R):
    E, N, H = trafo(p, X, Y, Z)
    d = H - abfragen(R, E, N)
    return np.nan_to_num(d, nan=30.0)
# Startwert: Torre Grande Scan (220.5, -153.5, 2412.9) <-> DTM (734123.8, 5155116.2, 2361.7)
tE0 = 734123.8 + (xm - 220.5); tN0 = 5155116.2 + (ym + 153.5); tH0 = 2361.7 + (zm - 2412.9)
p0 = np.array([0.0, 1.0, tE0, tN0, tH0])
# grobe Suche: Drehung -6..6 Grad, Verschiebung ±6 m
best = None
sub = np.random.default_rng(1).choice(len(X), 60000, replace=False)
for th in np.radians(np.arange(-6, 6.01, 1.0)):
    for a in range(-6, 7, 2):
        for b in range(-6, 7, 2):
            p = np.array([th, 1.0, tE0 + a, tN0 + b, tH0])
            d = rest(p, X[sub], Y[sub], Z[sub], D)
            p[4] -= np.median(d)
            d = rest(p, X[sub], Y[sub], Z[sub], D)
            m = np.median(np.abs(d))
            if best is None or m < best[0]: best = (m, p.copy())
print('grob', best[0].round(3), np.degrees(best[1][0]).round(2), best[1][2:].round(2))
p = best[1]
for runde, (verlust, skala, grenze) in enumerate([('soft_l1', 2.0, None), ('soft_l1', 1.0, 3.0), ('soft_l1', 0.5, 1.5)]):
    if grenze is None:
        m = sub
    else:
        d = rest(p, X, Y, Z, D); m = np.nonzero(np.abs(d) < grenze)[0]
        m = m[np.random.default_rng(2 + runde).choice(len(m), min(len(m), 150000), replace=False)]
    erg = least_squares(rest, p, args=(X[m], Y[m], Z[m], D), loss=verlust, f_scale=skala, x_scale=[1e-3, 1e-3, 1, 1, 1], diff_step=1e-6)
    p = erg.x
    print('Runde', runde, 'Drehung', np.degrees(p[0]).round(4), 'Maßstab', p[1].round(5), 'Versch.', p[2:].round(3), 'Zellen', len(m))
d = rest(p, X, Y, Z, D); dT = None
E, N, H = trafo(p, X, Y, Z); dT = H - abfragen(T, E, N)
a = np.abs(d)
stabil = a < 3.0
erg = {
  'quelle': 'Sketchfab „Cinque Torri (Five Towers)“, Amerigo Corradetti, CC BY 4.0; LiDAR MASE PST 2009/2010 (CC BY 4.0)',
  'crs': 'EPSG:25832', 'hoehe': 'orthometrisch (wie LiDAR)',
  'formel': 'E = cos(th)*s*(x-xm) - sin(th)*s*(y-ym) + tE; N = sin(th)*s*(x-xm) + cos(th)*s*(y-ym) + tN; H = s*(z-zm) + tH',
  'xm': xm, 'ym': ym, 'zm': zm, 'th_grad': float(np.degrees(p[0])), 'th': float(p[0]), 's': float(p[1]), 'tE': float(p[2]), 'tN': float(p[3]), 'tH': float(p[4]),
  'rest_dsm': {'zellen': int(len(d)), 'median_abs_m': float(np.nanmedian(a)), 'anteil_unter_1m': float((a < 1).mean()), 'anteil_unter_3m': float(stabil.mean()),
               'rms_stabil_m': float(np.sqrt(np.mean(d[stabil] ** 2))), 'mittel_stabil_m': float(np.mean(d[stabil]))},
  'rest_dtm': {'median_abs_m': float(np.nanmedian(np.abs(dT))), 'anteil_unter_1m': float((np.abs(dT) < 1).mean())},
}
json.dump(erg, open(sys.argv[4], 'w'), indent=1, ensure_ascii=False)
print(json.dumps(erg, indent=1, ensure_ascii=False))
