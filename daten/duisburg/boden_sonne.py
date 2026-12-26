# Sonnenstand des Luftbilds DOP10 NRW 2024 (Bildflug 14.05.2024) aus den Schatten im Bild, Vorgehen wie Teufelsberg
# (daten/teufelsberg/boden_sonne.py, boden_sonne_bau.py, boden_sonne_spitze.py):
# 1. Oberflaeche aus DOM1 2025 (1 m) als Schattenwerfer, je Sonnenstand Schatten per Strahl zur Sonne (Schritt 0,5 m).
# 2. Vergleich mit der Bildhelligkeit auf unbewachsenen Flaechen (NDVI klein; Schwelle fuer die NRW-Aufnahme neu bestimmt, ihr NIR
#    ist anders skaliert als in Berlin): Trennschaerfe hell/dunkel zwischen gerechnetem Schatten und Nicht-Schatten.
# 3. Suche a) entlang der Sonnenbahn am Flugtag (nur die Uhrzeit ist frei), b) frei in Azimut und Hoehe als Gegenprobe,
#    je fuer zwei Ausschnitte: Huettenwerk (Kamine, Hochoefen, Kraftzentrale) und Wohnblocks in Meiderich (einfache Daecher).
# 4. Schattenspitzen der drei 80-m-Kamine im Luftbild fein (0,2 m): gemessene Laenge -> Sonnenhoehe, Kamin als Massstab
#    (Hoehe aus DOM1, Spitze auf dem Boden/Dach aus DOM1).
# Azimut im Spiel = Gitter-Azimut = geografischer Azimut + 1,737 Grad (Meridiankonvergenz am Ursprung).
# Aufruf auf dem mini in ~/drift/roh/duisburg/boden: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/boden_sonne.py
import sys, os, json, math, numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, KONV, FEIN, RASTER
LAT, LON = 51.48017, 6.78021
NPZ = os.path.expanduser('~/drift/roh/duisburg/zwischen/hoehen.npz')
PX = 0.5
TAG = (2024, 5, 14)
NDVI_KAHL = .0            # NRW 2024: Beton/Asphalt NDVI um -0,15, Wiese/Laub ab 0,25 (gemessen)


def sonnenstand(tag_utc_min, jahr=TAG[0], monat=TAG[1], tag=TAG[2], lat=LAT, lon=LON):
    """NOAA-Naeherung: (geografischer Azimut, Hoehe) in Grad fuer Minuten nach 0 Uhr UTC."""
    a = (14 - monat) // 12; y = jahr + 4800 - a; m = monat + 12 * a - 3
    jdn = tag + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    jd = jdn - .5 + np.asarray(tag_utc_min, float) / 1440.
    T = (jd - 2451545.) / 36525.
    L0 = np.radians((280.46646 + T * (36000.76983 + T * .0003032)) % 360)
    M = np.radians(357.52911 + T * (35999.05029 - .0001537 * T))
    e = .016708634 - T * (.000042037 + .0000001267 * T)
    C = np.sin(M) * (1.914602 - T * (.004817 + .000014 * T)) + np.sin(2 * M) * (.019993 - .000101 * T) + np.sin(3 * M) * .000289
    om = np.radians(125.04 - 1934.136 * T)
    lam = np.radians(np.degrees(L0) + C - .00569 - .00478 * np.sin(om))
    eps = np.radians(23 + (26 + (21.448 - T * (46.815 + T * (.00059 - T * .001813))) / 60) / 60 + .00256 * np.cos(om))
    dek = np.arcsin(np.sin(eps) * np.sin(lam))
    yy = np.tan(eps / 2) ** 2
    eot = 4 * np.degrees(yy * np.sin(2 * L0) - 2 * e * np.sin(M) + 4 * e * yy * np.sin(M) * np.cos(2 * L0) - .5 * yy * yy * np.sin(4 * L0) - 1.25 * e * e * np.sin(2 * M))
    ha = np.radians((np.asarray(tag_utc_min, float) + eot + 4 * lon) / 4 - 180)
    phi = np.radians(lat)
    el = np.degrees(np.arcsin(np.sin(phi) * np.sin(dek) + np.cos(phi) * np.cos(dek) * np.cos(ha)))
    az = (np.degrees(np.arctan2(np.sin(ha), np.cos(ha) * np.sin(phi) - np.tan(dek) * np.cos(phi))) + 180) % 360
    return az, el


class Ausschnitt:
    def __init__(s, x0, x1, z0, z1):
        s.x0, s.z0 = x0, z0; W, H = round((x1 - x0) / PX), round((z1 - z0) / PX); s.W, s.H = W, H
        R = np.load('out/roh_karte.npy', mmap_mode='r')     # 0,5 m, Zeile 0 = z -1024
        c0, r0 = round((x0 - RASTER['x0']) / PX), round((z0 - RASTER['z0']) / PX)
        I = np.asarray(R[r0:r0 + H, c0:c0 + W]).astype(np.float32)
        s.hell = I[..., :3].mean(-1); s.ndvi = (I[..., 3] - I[..., 0]) / (I[..., 3] + I[..., 0] + 1)
        X, Z = np.meshgrid(x0 + (np.arange(W) + .5) * PX, z0 + (np.arange(H) + .5) * PX)
        Md = np.load(NPZ); EW, NN = int(Md['EW']), int(Md['NN'])
        co = np.array([(NN - (N0 - Z)) - .5, (E0 + X - EW) - .5])
        s.Hm = map_coordinates(Md['dom'], co, order=1, mode='nearest').astype(np.float32) - H0      # Oberflaeche y
        s.G = map_coordinates(Md['dgm'], co, order=1, mode='nearest').astype(np.float32) - H0       # Gelaende y
        m = (s.ndvi < NDVI_KAHL) & (s.hell > 8); r = 6; m[:r] = m[-r:] = m[:, :r] = m[:, -r:] = False
        s.Y, s.X = np.nonzero(m); s.v = np.log(s.hell[m] + 8); s.h = s.Hm[m]
        print('Ausschnitt', x0, x1, z0, z1, 'Bildpunkte unbewachsen', len(s.v), flush=True)

    def schatten(s, az, el, Y=None, X=None, h=None):
        Y = s.Y if Y is None else Y; X = s.X if X is None else X; h = s.h if h is None else h
        dx, dz = math.sin(math.radians(az)), -math.cos(math.radians(az)); t = math.tan(math.radians(el))
        S = np.zeros(len(X), bool); hmax = float(s.Hm.max())
        for k in np.arange(1., (hmax - h.min()) / t / PX + 2, 1.):
            xx = np.rint(X + dx * k).astype(int); yy = np.rint(Y + dz * k).astype(int)
            ok = (xx >= 0) & (xx < s.W) & (yy >= 0) & (yy < s.H)
            q = np.zeros(len(X), bool); q[ok] = s.Hm[yy[ok], xx[ok]] > h[ok] + .3 + k * PX * t; S |= q
        return S

    def wert(s, az, el):
        S = s.schatten(az, el)
        if not S.any() or S.all(): return 0.
        p = S.mean(); return float((s.v[~S].mean() - s.v[S].mean()) * math.sqrt(p * (1 - p)) / s.v.std())


def bahn(A, t0=6 * 60, t1=16 * 60, schritt=4):
    best = None
    for tm in np.arange(t0, t1, schritt):
        az, el = sonnenstand(tm); w = A.wert(az + KONV, el)
        if best is None or w > best[0]: best = (w, tm)
    for st in (1, .25):
        w0, tm0 = best
        for tm in np.arange(tm0 - 4 * st, tm0 + 4.01 * st, st):
            az, el = sonnenstand(tm); w = A.wert(az + KONV, el)
            if w > best[0]: best = (w, tm)
    w, tm = best; az, el = sonnenstand(tm)
    return w, float(tm), float(az + KONV), float(el)


def frei(A, az0, el0):
    best = (A.wert(az0, el0), az0, el0)
    for st in (4, 1.5, .5, .2):
        _, a, e = best
        best = max([(A.wert(a + i * st, e + j * st), a + i * st, e + j * st) for i in range(-2, 3) for j in range(-2, 3)])
    return best


if __name__ == '__main__':
    tm = np.arange(5 * 60, 18 * 60, 60); az, el = sonnenstand(tm)
    print('Sonnenbahn 14.05.2024 (UTC, geogr. Azimut, Hoehe):', [(int(a // 60), round(float(b), 1), round(float(c), 1)) for a, b, c in zip(tm, az, el)])
    ergebnis = {}
    for name, box in (('huettenwerk', (-120, 260, -320, 160)), ('meiderich', (60, 560, 380, 880))):
        A = Ausschnitt(*box)
        w, t, a, e = bahn(A)
        print(name, 'Sonnenbahn: beste Zeit %02d:%04.1f UTC  Azimut(Spiel) %.1f  Hoehe %.1f  Wert %.3f' % (t // 60, t % 60, a, e, w), flush=True)
        wf, af, ef = frei(A, a, e)
        print(name, 'frei: Azimut %.1f Hoehe %.1f Wert %.3f' % (af, ef, wf), flush=True)
        for de in (-6, -3, 0, 3, 6): print('   Hoehe %.1f Wert %.3f' % (ef + de, A.wert(af, ef + de)))
        ergebnis[name] = dict(bahn=dict(zeit_utc=round(t, 1), azimut=round(a, 2), hoehe=round(e, 2), wert=round(w, 4)), frei=dict(azimut=round(af, 2), hoehe=round(ef, 2), wert=round(wf, 4)))
    w1, w2 = ergebnis['huettenwerk']['bahn']['wert'], ergebnis['meiderich']['bahn']['wert']
    t = (ergebnis['huettenwerk']['bahn']['zeit_utc'] * w1 + ergebnis['meiderich']['bahn']['zeit_utc'] * w2) / (w1 + w2)
    az, el = sonnenstand(t); ergebnis['bahn_gemeinsam'] = dict(zeit_utc=round(t, 1), azimut=round(float(az) + KONV, 2), hoehe=round(float(el), 2))
    json.dump(ergebnis, open('sonne.json', 'w'), indent=1)
    print(json.dumps(ergebnis, indent=1)); print('FERTIG')
