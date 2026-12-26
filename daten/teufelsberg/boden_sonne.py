# Sonnenstand des Luftbilds (TrueDOP Sommer 2025, Bildflug 11./12.08.2025) aus den Schatten im Bild.
# 1. Oberflaeche aus Laser-DOM1 (11/12 2025, 1 m) um die Station, Schatten fuer einen Sonnenstand per Strahl zur Sonne.
# 2. Vergleich mit der Bildhelligkeit auf unbewachsenen Flaechen (NDVI klein: Daecher, Plateau, Wege), Mass wie Berlin
#    (daten/31_sonne.py): Trennschaerfe hell/dunkel zwischen gerechnetem Schatten und Nicht-Schatten.
# 3. Suche a) entlang der Sonnenbahn am Flugtag (nur die Uhrzeit ist frei), b) frei in Azimut und Hoehe als Gegenprobe,
#    je fuer zwei Ausschnitte: Hauptbau mit Radomturm, und der Britische Turm mit den Bauten im Sueden.
# 4. Schattenspitze des Radomturms: Kugel (Mitte NHN 164,0, r 8,58, Scheitel 57,6 m ueber dem Plateau) - die gerechnete
#    Spitze fuer den Sonnenstand und die gemessene Spitze im Bild (Helligkeitsprofil entlang der Schattenrichtung).
# Azimut im Spiel = Gitter-Azimut = geografischer Azimut + 1,396 Grad (Meridiankonvergenz am Radomturm).
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_sonne.py
import sys, os, json, math, numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, spiel
KONV = 1.396
LAT, LON = 52.49801, 13.24053
NPZ = os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')
KUP = json.load(open(os.path.expanduser('~/drift/teufelsberg/zwischen/kuppeln.json')))
PX = 0.5


def sonnenstand(tag_utc_min, jahr=2025, monat=8, tag=11, lat=LAT, lon=LON):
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
        c0, r0 = round((x0 + 1024) / PX), round((z0 + 1024) / PX)
        I = np.asarray(R[r0:r0 + H, c0:c0 + W]).astype(np.float32)
        s.hell = I[..., :3].mean(-1); s.ndvi = (I[..., 3] - I[..., 0]) / (I[..., 3] + I[..., 0] + 1)
        X, Z = np.meshgrid(x0 + (np.arange(W) + .5) * PX, z0 + (np.arange(H) + .5) * PX)
        Md = np.load(NPZ); EW, NN = int(Md['EW']), int(Md['NN'])
        co = np.array([(NN - (N0 - Z)) - .5, (E0 + X - EW) - .5])
        s.Hm = map_coordinates(Md['dom'], co, order=1, mode='nearest').astype(np.float32) - H0      # Oberflaeche y
        s.G = map_coordinates(Md['dgm'], co, order=1, mode='nearest').astype(np.float32) - H0       # Gelaende y
        m = (s.ndvi < .12) & (s.hell > 8); r = 6; m[:r] = m[-r:] = m[:, :r] = m[:, -r:] = False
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


def bahn(A, t0=6 * 60, t1=15 * 60, schritt=4):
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


def spitze(A, az, el, name='gross'):
    """Radomturm: gerechnete Schattenspitze (Kugel) und gemessene aus dem Bildprofil."""
    k = KUP[name]; cx, cy, cz = spiel(k['E'], k['N'], k['mitte_nhn']); r = k['radius']
    sx, sz = -math.sin(math.radians(az)), math.cos(math.radians(az))       # Schattenrichtung (weg von der Sonne)
    t = math.tan(math.radians(el))
    # gerechnet: entlang der Schattenrichtung der letzte Punkt, den die Kugel noch abschattet (Strahl ueber die Kugel)
    d = np.arange(0, 160, .1); px = cx + sx * d; pz = cz + sz * d
    ii = (px - A.x0) / PX - .5; jj = (pz - A.z0) / PX - .5
    hs = map_coordinates(A.Hm, [jj, ii], order=1, mode='nearest')
    # Abstand des Strahls von Punkt (d, hs) zur Sonne von der Kugelmitte: Strahl liegt in der senkrechten Ebene
    u = np.array([-math.cos(math.radians(el)), math.sin(math.radians(el))])          # (entlang d, Hoehe) zur Sonne
    rel = np.stack([d - 0, hs - cy], -1); proj = rel @ u; naechst = rel - proj[:, None] * u[None]
    im_schatten = (np.hypot(naechst[:, 0], naechst[:, 1]) < r) & (proj < 0)
    soll = float(d[im_schatten].max()) if im_schatten.any() else float('nan')
    # gemessen: Helligkeit entlang der Linie (3 m breit), Schatten = unter der Schwelle zwischen hell und dunkel
    quer = np.linspace(-1.5, 1.5, 7); hb = np.zeros_like(d)
    for q in quer:
        hb += map_coordinates(gaussian_filter(A.hell, 1), [(pz + sx * q - A.z0) / PX - .5, (px - sz * q - A.x0) / PX - .5], order=1, mode='nearest')
    hb /= len(quer)
    return soll, d, hb, hs


if __name__ == '__main__':
    tm = np.arange(5 * 60, 17 * 60, 60); az, el = sonnenstand(tm)
    print('Sonnenbahn 11.08.2025 (UTC, geogr. Azimut, Hoehe):', [(int(a // 60), round(float(b), 1), round(float(c), 1)) for a, b, c in zip(tm, az, el)])
    ergebnis = {}
    for name, box in (('hauptbau', (-160, 80, -280, -20)), ('britisch', (-220, 20, -170, 70))):
        A = Ausschnitt(*box)
        w, t, a, e = bahn(A)
        print(name, 'Sonnenbahn: beste Zeit %02d:%04.1f UTC  Azimut(Spiel) %.1f  Hoehe %.1f  Wert %.3f' % (t // 60, t % 60, a, e, w), flush=True)
        wf, af, ef = frei(A, a, e)
        print(name, 'frei: Azimut %.1f Hoehe %.1f Wert %.3f' % (af, ef, wf), flush=True)
        ergebnis[name] = dict(bahn=dict(zeit_utc=round(t, 1), azimut=round(a, 2), hoehe=round(e, 2), wert=round(w, 4)), frei=dict(azimut=round(af, 2), hoehe=round(ef, 2), wert=round(wf, 4)))
    # gemeinsamer Wert: Mittel der Bahnzeiten beider Ausschnitte (gewichtet mit dem Wert)
    w1, w2 = ergebnis['hauptbau']['bahn']['wert'], ergebnis['britisch']['bahn']['wert']
    t = (ergebnis['hauptbau']['bahn']['zeit_utc'] * w1 + ergebnis['britisch']['bahn']['zeit_utc'] * w2) / (w1 + w2)
    az, el = sonnenstand(t); az = float(az) + KONV; el = float(el)
    A = Ausschnitt(-160, 80, -280, -20)
    soll, d, hb, hs = spitze(A, az, el)
    # gemessene Spitze: vom Turm weg der letzte Punkt, an dem die Helligkeit unter der Mitte zwischen Schatten- und Lichtwert liegt
    dunkel = np.percentile(hb[(d > 20) & (d < soll - 3)], 50) if soll == soll else np.nan
    hell_ = np.percentile(hb[(d > soll + 3) & (d < soll + 25)], 50) if soll == soll else np.nan
    schw = (dunkel + hell_) / 2; im = (hb < schw) & (d > 15) & (d < soll + 25)
    gemessen = float(d[im].max()) if im.any() else float('nan')
    print('Radomturm-Schattenspitze: gerechnet %.1f m, gemessen %.1f m (Schwelle %.1f, dunkel %.1f, hell %.1f)' % (soll, gemessen, schw, dunkel, hell_))
    # Hoehe aus der gemessenen Spitze: Kugel-Tangente s = dh/tan(el) + r/sin(el), dh = Kugelmitte - Oberflaeche an der Spitze
    k = KUP['gross']; cy = k['mitte_nhn'] - H0; hsp = float(np.interp(gemessen, d, hs)); dh = cy - hsp; r = k['radius']
    from scipy.optimize import brentq
    f = lambda e_: dh / math.tan(math.radians(e_)) + r / math.sin(math.radians(e_)) - gemessen
    try: el_mess = brentq(f, 15, 75)
    except ValueError: el_mess = float('nan')
    print('Sonnenhoehe aus gemessener Spitze: %.1f Grad (Oberflaeche an der Spitze y %.1f, Hoehenunterschied zur Kugelmitte %.1f m)' % (el_mess, hsp, dh))
    ergebnis['gewaehlt'] = dict(zeit_utc=round(t, 1), azimut=round(az, 1), hoehe=round(el, 1))
    ergebnis['radomturm_spitze'] = dict(gerechnet_m=round(soll, 1), gemessen_m=round(gemessen, 1), hoehe_aus_spitze=round(el_mess, 1), oberflaeche_y=round(hsp, 1))
    json.dump(ergebnis, open('sonne.json', 'w'), indent=1)
    np.savez('out/sonne_profil.npz', d=d, hb=hb, hs=hs, soll=soll, gemessen=gemessen, schw=schw)
    print(json.dumps(ergebnis, indent=1)); print('FERTIG')
