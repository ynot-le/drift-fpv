# Fuenf Radome der Abhoerstation Teufelsberg -> station/radome.glb, kugeln.json, radom_farbe/_normal/_orm.jpg
# Aufruf (Mac mini): ~/drift/venv/bin/python tools/station/radom.py
# Masse: Laser-DOM1 (Kugel angepasst, zwischen/kuppeln.json), Kuppelbasis laut VERTRAG-teufelsberg.md,
# Turmkuppel-Boden aus turm.py (Kuppelboden y 127,2).
# Dachkuppeln (West, Ost), Britischer Turm, kleine Kuppel: geodaetisches Dreiecksnetz, Ikosaeder-Frequenz 6 bzw. 3
# (gezaehlt auf Commons "Solitary radome ... May 2025": ~10 Knotenreihen vom Scheitel bis zum Aequator), leicht verrueckte
# Knoten (Commons "Geodesic (7402543426)").
# Turmkuppel: Goldberg-Polyeder GP(3,0) = 80 Sechsecke + 12 Fuenfecke mit genieteten Stossfugen (Commons 2016 W. Wilmes,
# 2022 G. Klack: ~8 Zellen ueber die sichtbare Haelfte, ~17 rundum am Aequator), fast unversehrt; Einflugloch und zwei Risse.
#
# Oeffnungen (Vertrag F1): Jede sichtbar offene Stelle steht als konvexes sphaerisches Polygon in kugeln.json "oeffnungen"
# (Einheitsvektoren ab Kugelmitte, gegen den Uhrzeigersinn von aussen), dazu "rand_m". Offen fuer die Kollision ist, was im
# Polygon mindestens (0,155 + rand_m)/Radius von jeder Kante entfernt liegt. Das Bild haelt sich daran:
#   - Fehlende Bahn = ganzes Feld zwischen den Streben offen. Am Rand bleibt ein durchgehender Membranstreifen bis
#     W_MIN = rand_m + 0,012 m (so passt die Drohne sichtbar nie in den gesperrten Rand) und einzelne schmale Fransen bis
#     hoechstens W_MAX = rand_m + 0,07 m (so liegt im fuer die Drohne offenen Bereich nie Membran: 0,155 + rand_m = 0,235 m;
#     und der Saum, den nur ein Punkt ohne Ausdehnung als offen saehe, bleibt klein, test/teufelsberg.cjs radom_sichtbar_gleich).
#   - Teilweise gerissene Bahn = geschlossen; nur schmale Schlitze (<= 0,12 m breit), durch die die Drohne nicht passt.
# Pruefung: tools/station/oeffnungen_pruefen.py (Strahltest gegen radome.glb, Stufe nah).
import os, sys, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import Netz, glb_schreiben, material, Panorama, rauschen, normal_aus_hoehe, jpg, OUT, FOTOS, azvec

TEX = 2048
KUPPELN = [  # name, mitte (x,y,z), radius, unten_y (Kuppelbasis), frequenz, schaden, variante, drehung
    dict(name='turm', mitte=(-38.74, 133.42, -135.47), r=8.58, unten=127.20, f=3, schaden='turm', var='hell', dreh=0.0,
         loch=dict(az=150.0, el=-15.5)),
    dict(name='west', mitte=(-49.82, 107.15, -118.93), r=8.74, unten=102.70, f=6, schaden='mittel', var='bemalt', dreh=140.0,
         fleck=dict(az=255.0, el=-6.0, r=15.0)),
    dict(name='ost', mitte=(-19.24, 107.14, -138.92), r=8.75, unten=102.70, f=6, schaden='stark', var='bemalt', dreh=0.0,
         fleck=dict(az=60.0, el=-4.0, r=15.0)),
    dict(name='britisch', mitte=(-99.45, 101.39, -45.58), r=8.11, unten=97.30, f=6, schaden='mittel', var='hell', dreh=70.0),
    dict(name='klein', mitte=(-121.0, 94.10, -13.5), r=3.06, unten=92.60, f=3, schaden='wenig', var='hell', dreh=200.0),
]
SOCKEL = 0.30   # Stahlring auf der Kuppelbasis
STREBE = (0.09, 0.07)   # radial, tangential (m)
DROHNE = 0.155
RAND_M = 0.08                 # halbe Strebenbreite 0,035 + Sicherheitsrand
W_MIN = RAND_M + 0.012        # durchgehender Membranstreifen am Oeffnungsrand
W_MAX = RAND_M + 0.07         # laengste Franse (< DROHNE + RAND_M)
INNEN_F = {"turm": 0.85}      # Eckenfarbe der Membran-Innenseite (sonst 0,45): dunkler als aussen, Verdeckung im Spiel
INNEN_F0 = 0.45
ROOF_CAM = (-20.3, 102.76, -128.2)   # Aufnahmepunkt teufelsberg_roof (GPS Poly Haven, Kamera 1,6 m ueber Dach 101,16)
ROOF_VERSATZ = 8.3                     # x_pano = az_wahr + 8,3 (aus Turm-, West-, Ost- und Britenkuppel-Richtung)

# Atlas-Bereiche (Pixel): obere Haelfte Kugelkarte "bemalt" (Zeilen 0..~680 genutzt), untere "hell" (Zeilen 1024..~1790);
# Zeilen 820..1023: Stahl, (frei: alte Innenseite), Sockel; Zeilen 1830..2040: Stossfuge Turmkuppel, Innenseite (neu)
B_STAHL = (0, 830, 600, 1020)
B_SOCKEL = (1420, 830, 2040, 1020)
B_NAHT = (0, 1830, 600, 2040)
B_INNEN = (620, 1830, 1400, 2040)   # nicht mehr im alten Feld (620,830,1400,1020): das Spiel dunkelt jenes zusaetzlich ab


def uvpix(x, y):
    return np.stack([np.asarray(x) / TEX, np.asarray(y) / TEX], -1)


def normiere(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ------------------------------------------------------------ geodaetisches Netz
def ikosaeder():
    t = 1 / math.sqrt(5); rr = 2 / math.sqrt(5)
    V = [(0, 1, 0)] + [(rr * math.sin(math.radians(72 * k)), t, -rr * math.cos(math.radians(72 * k))) for k in range(5)] + \
        [(rr * math.sin(math.radians(36 + 72 * k)), -t, -rr * math.cos(math.radians(36 + 72 * k))) for k in range(5)] + [(0, -1, 0)]
    V = np.array(V)
    F = []
    for k in range(5):
        a, b = 1 + k, 1 + (k + 1) % 5; c, d = 6 + k, 6 + (k + 1) % 5
        F += [(0, a, b), (a, c, b), (b, c, d), (11, d, c)]
    F = np.array(F)
    for i, (a, b, c) in enumerate(F):
        n = np.cross(V[b] - V[a], V[c] - V[a])
        if np.dot(n, V[a] + V[b] + V[c]) < 0:
            F[i] = (a, c, b)
    return V, F


def geodaet(freq, seed, jitter=0.10):
    V0, F0 = ikosaeder()
    pts = {}; P = []; T = []

    def idx(p):
        p = p / np.linalg.norm(p); k = tuple(np.round(p, 6))
        if k not in pts:
            pts[k] = len(P); P.append(p)
        return pts[k]
    for a, b, c in F0:
        A, B, C = V0[a], V0[b], V0[c]
        g = {}
        for i in range(freq + 1):
            for j in range(freq + 1 - i):
                g[i, j] = idx(A + (B - A) * i / freq + (C - A) * j / freq)
        for i in range(freq):
            for j in range(freq - i):
                T.append((g[i, j], g[i + 1, j], g[i, j + 1]))
                if i + j < freq - 1:
                    T.append((g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
    P = np.array(P); T = np.array(T)
    if jitter > 0:
        rng = np.random.default_rng(seed)
        kante = 1.107 / freq
        d = rng.normal(0, 1, P.shape); d -= (d * P).sum(1, keepdims=True) * P
        d *= (jitter * kante / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)) * rng.random((len(P), 1))
        d[np.abs(P[:, 1]) > 0.999] = 0
        P = P + d; P /= np.linalg.norm(P, axis=1, keepdims=True)
    return P, T


def kappen(P, T, yc):
    """Knoten unter yc (Einheitskugel) auf den Schnittkreis ziehen; Dreiecke ganz darunter weg."""
    unter = P[:, 1] < yc
    rc = math.sqrt(max(0.0, 1 - yc * yc))
    Q = P.copy()
    h = np.hypot(P[unter, 0], P[unter, 2]); h[h < 1e-9] = 1
    Q[unter, 0] = P[unter, 0] / h * rc; Q[unter, 2] = P[unter, 2] / h * rc; Q[unter, 1] = yc
    keep = ~unter[T].all(1)
    T = T[keep]
    A = np.linalg.norm(np.cross(Q[T[:, 1]] - Q[T[:, 0]], Q[T[:, 2]] - Q[T[:, 0]]), axis=1)
    T = T[A > 1e-5]
    return Q, T, unter


def auf_schnitt(D, yc):
    """Richtungen unter yc auf den Schnittkreis ziehen (wie kappen)."""
    D = np.array(D, np.float64)
    u = D[..., 1] < yc
    if u.any():
        rc = math.sqrt(max(0.0, 1 - yc * yc))
        h = np.hypot(D[..., 0], D[..., 2]); h = np.where(h < 1e-9, 1, h)
        D[..., 0] = np.where(u, D[..., 0] / h * rc, D[..., 0]); D[..., 2] = np.where(u, D[..., 2] / h * rc, D[..., 2])
        D[..., 1] = np.where(u, yc, D[..., 1])
    return D


def richt(az, el):
    a, e = math.radians(az), math.radians(el)
    return np.array([math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e)])


def azel(D):
    az = np.degrees(np.arctan2(D[..., 0], -D[..., 2])) % 360
    el = np.degrees(np.arcsin(np.clip(D[..., 1], -1, 1)))
    return az, el


# ------------------------------------------------------------ sphaerische Polygone
def poly_ccw(V):
    """Ecken (k,3) -> gegen den Uhrzeigersinn von aussen gesehen (um ihre Mitte sortiert)."""
    V = normiere(V); c = normiere(V.mean(0))
    e1 = normiere(V[0] - (V[0] @ c) * c); e2 = np.cross(c, e1)
    L = V - np.outer(V @ c, c)
    o = np.argsort(np.arctan2(L @ e2, L @ e1))
    V = V[o]
    if np.dot(np.cross(V[0], V[1]), V[2]) < 0:
        V = V[::-1]
    return V


def kanten_n(V):
    """Nach innen zeigende Normalen der Grosskreise je Kante (Polygon gegen den Uhrzeigersinn von aussen)."""
    return normiere(np.cross(V, np.roll(V, -1, axis=0)))


def konvex(V):
    N = kanten_n(V)
    return bool(((V @ N.T) > -1e-9).all())


def innenradius(V, c):
    """Winkelabstand (rad) von c zur naechsten Kante."""
    return float(np.arcsin(np.clip(kanten_n(V) @ c, -1, 1)).min())


def inkreis(V):
    """Mitte des groessten Inkreises (grob: Gradientenaufstieg ueber die Mitte)."""
    c = normiere(V.mean(0)); N = kanten_n(V)
    for it in range(400):
        d = N @ c; j = np.argsort(d)[:2]
        g = N[j[0]] if d[j[1]] - d[j[0]] > 1e-4 else normiere(N[j[0]] + N[j[1]])
        g = g - (g @ c) * c
        c = normiere(c + g * 2e-3 * (1 - it / 400))
    return c


def huelle(pts):
    """Konvexe Huelle (Gnomon-Ebene um die Mitte), gegen den Uhrzeigersinn von aussen."""
    c = normiere(pts.mean(0)); e1, e2 = tangente(c)
    g = pts / (pts @ c)[:, None]
    xy = np.stack([g @ e1, g @ e2], 1)
    o = sorted(range(len(xy)), key=lambda i: (xy[i, 0], xy[i, 1]))
    def kreuz(o_, a, b): return (xy[a, 0] - xy[o_, 0]) * (xy[b, 1] - xy[o_, 1]) - (xy[a, 1] - xy[o_, 1]) * (xy[b, 0] - xy[o_, 0])
    lo = []
    for i in o:
        while len(lo) >= 2 and kreuz(lo[-2], lo[-1], i) <= 0:
            lo.pop()
        lo.append(i)
    hi = []
    for i in reversed(o):
        while len(hi) >= 2 and kreuz(hi[-2], hi[-1], i) <= 0:
            hi.pop()
        hi.append(i)
    return poly_ccw(pts[lo[:-1] + hi[:-1]])


def schnitt_halbraeume(c, normalen):
    """Konvexes Polygon {x: n.x >= 0 fuer alle n} um c (Gnomon-Ebene, Sutherland-Hodgman), gegen den Uhrzeigersinn."""
    e1, e2 = tangente(c)
    poly = [np.array(p, float) for p in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for n in normalen:
        a, b, d = n @ e1, n @ e2, n @ c
        f = lambda p: a * p[0] + b * p[1] + d
        neu = []
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            fp, fq = f(p), f(q)
            if fp >= 0:
                neu.append(p)
            if (fp >= 0) != (fq >= 0):
                neu.append(p + (q - p) * fp / (fp - fq))
        poly = neu
    V = np.array([normiere(c + p[0] * e1 + p[1] * e2) for p in poly])
    keep = [0]
    for i in range(1, len(V)):
        if np.linalg.norm(V[i] - V[keep[-1]]) > 1e-6:
            keep.append(i)
    if len(keep) > 1 and np.linalg.norm(V[keep[-1]] - V[keep[0]]) < 1e-6:
        keep.pop()
    return poly_ccw(V[keep])


def tangente(c):
    a = np.array([0.0, 1.0, 0.0]) if abs(c[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = normiere(np.cross(a, c)); e2 = np.cross(c, e1)
    return e1, e2


def strahl_t(c, U, N, w):
    """Laenge (rad) der Grosskreisbogen ab c in Richtungen U (n,3) bis zum Abstand w (rad oder (n,)) von der naechsten
    Kante des konvexen Polygons mit Innennormalen N (m,3)."""
    A = N @ c                       # (m,)
    B = U @ N.T                     # (n,m)
    s = np.sin(np.broadcast_to(np.asarray(w, np.float64), (len(U),)))[:, None]
    K = np.hypot(A[None], B)
    phi = np.arctan2(B, A[None])
    t = phi + np.arccos(np.clip(s / K, -1, 1))
    t = np.where(B < -1e-12, t, np.inf)
    return np.clip(t.min(1), 0, None)


def bogen(c, U, t):
    return np.cos(t)[..., None] * c + np.sin(t)[..., None] * U


# ------------------------------------------------------------ Textur
def kugelkarte_uv(D, k, innen=False):
    """Richtungen (n,3,3) je Dreieck -> UV im Atlas; Nahtkorrektur je Dreieck."""
    az, el = azel(D)
    az = (az + k['dreh']) % 360
    u = az / 360.0
    span = u.max(1) - u.min(1)
    naht = span > 0.5
    if naht.any():
        uu = u[naht]; uu = np.where(uu < 0.5, uu + 1, uu)
        uu -= np.maximum(0, uu.max(1, keepdims=True) - 0.999)
        u[naht] = uu
    if innen:
        x0, y0, x1, y1 = B_INNEN
        return uvpix(x0 + u * (x1 - x0), y0 + (90 - el) / 180 * (y1 - y0))
    v = (90 - el) / 180 * 1024 + (0 if k['var'] == 'bemalt' else 1024)
    return uvpix(u * TEX, v)


def textur_bauen(ost):
    """Atlas radom_*: obere Haelfte Kugelkarte "bemalt" (staerker verschmutzt), untere hell. Geteilte Fassung ohne Graffiti
    (Werke Dritter): das Foto teufelsberg_roof liefert nur noch die Lage der fehlenden Bahnen der Ostkuppel (loch, sicht)."""
    from PIL import Image
    H2 = 1024
    yy, xx = np.mgrid[0:H2, 0:TEX].astype(np.float32)
    az = (xx + 0.5) / TEX * 360.0; el = 90.0 - (yy + 0.5) / H2 * 180.0
    # Regenfahnen: senkrechte Streifen, unter Nieten/Fugen und zum Sockel hin kraeftiger (Fotos 2016/2022)
    def fahnen(seed):
        rr = np.random.default_rng(seed)
        f = np.zeros((H2, TEX), np.float32)
        for _ in range(260):
            x = rr.integers(0, TEX); w = rr.integers(1, 4); y0 = rr.integers(80, 700); L = rr.integers(40, 260)
            prof = np.linspace(1, 0, L) ** 1.5 * rr.uniform(0.3, 1.0)
            y1 = min(H2, y0 + L)
            f[y0:y1, x:x + w] = np.maximum(f[y0:y1, x:x + w], prof[:y1 - y0, None])
        return np.asarray(Image.fromarray(f).resize((TEX // 2, H2 // 2), Image.BILINEAR).resize((TEX, H2), Image.BILINEAR))
    # Grundmembran: helles Grau-Weiss, Schmutz, Schlieren nach unten
    def membran(seed, schmutz):
        n1 = rauschen(H2, TEX, 160, seed); n2 = rauschen(H2, TEX, 40, seed + 1)
        streif = rauschen(H2 // 16, TEX, 6, seed + 2, okt=3)
        streif = np.asarray(Image.fromarray(streif.astype(np.float32)).resize((TEX, H2), Image.BICUBIC))
        tief = np.clip((10 - el) / 60, 0, 1)   # unten schmutziger
        dunkel = schmutz * (0.10 * n1 + 0.05 * n2 + 0.10 * tief * streif + 0.08 * tief) + 0.10 * schmutz * fahnen(seed + 5) * (0.4 + tief)
        base = np.array([0.92, 0.92, 0.90], np.float32)
        c = base[None, None] * (1 - dunkel[..., None])
        c[..., 1] *= 1 + 0.02 * tief * n1       # leicht gruenlich unten (Algen)
        c[..., 2] *= 1 - 0.03 * tief * n1
        return np.clip(c, 0, 1)
    bemalt = membran(11, 1.3); hell = membran(21, 0.9)
    # Projektion teufelsberg_roof -> Ostkuppel (nur dunkle Stellen = fehlende Bahnen)
    pano = Panorama(FOTOS + '/teufelsberg_roof.jpg', ROOF_CAM, ROOF_VERSATZ)
    C = np.array(ost['mitte']); R = ost['r']
    D = np.stack([np.sin(np.radians(az)) * np.cos(np.radians(el)), np.sin(np.radians(el)),
                  -np.cos(np.radians(az)) * np.cos(np.radians(el))], -1)
    P = C + R * D
    zu = pano.pos - P
    cosi = (D * zu).sum(-1) / np.linalg.norm(zu, axis=-1)
    sicht = (cosi > 0.25) & (el > -30) & (el < 60)
    farb = pano.farbe(P[sicht])
    lum = farb @ np.array([0.3, 0.59, 0.11], np.float32)
    sat = farb.max(-1) - farb.min(-1)
    dkl = np.zeros((H2, TEX), np.float32); dkl[sicht] = (lum < 0.33) & (sat < 0.2)
    from scipy.ndimage import uniform_filter
    dicht = uniform_filter(dkl, 15)
    loch = np.zeros((H2, TEX), bool); loch[sicht] = (dicht[sicht] > 0.5)
    atlas = np.zeros((TEX, TEX, 3), np.float32)
    atlas[:H2] = bemalt; atlas[H2:] = hell
    rau = np.full((TEX, TEX), 0.72, np.float32)
    ao = np.ones((TEX, TEX), np.float32)
    sat_all = atlas.max(-1) - atlas.min(-1)
    rau -= 0.15 * np.clip(sat_all * 3, 0, 1)   # Farbe glaenzt etwas mehr
    hgt = rauschen(TEX, TEX, 24, 31, okt=3) * 0.6 + rauschen(TEX, TEX, 6, 32, okt=2) * 0.4

    def fuell(box, farbe, rau_w, rs, hg=None):
        x0, y0, x1, y1 = box
        n = rauschen(y1 - y0, x1 - x0, 20, rs)
        atlas[y0:y1, x0:x1] = np.array(farbe, np.float32)[None, None] * (0.85 + 0.3 * n[..., None])
        rau[y0:y1, x0:x1] = rau_w
        hgt[y0:y1, x0:x1] = n * 0.3 if hg is None else hg
        return n
    fuell(B_STAHL, (0.80, 0.80, 0.78), 0.55, 41)
    x0, y0, x1, y1 = B_STAHL; hb = (y1 - y0) / 4
    for band, f in ((1, 0.62), (2, 0.38), (3, 0.62)):
        atlas[int(y0 + band * hb):int(y0 + (band + 1) * hb), x0:x1] *= f
    atlas[y0:y0 + 50, x0:x0 + 60] = np.array([0.18, 0.18, 0.17])   # Knoten dunkel
    # altes Innenfeld neutral lassen (wird nicht mehr benutzt)
    atlas[830:1020, 620:1400] = 0.5
    # Sockelring: dunkler, matter Stahl mit Rost- und Regenspuren (Foto 2016: dunkles Band unter der Kuppel)
    n = fuell(B_SOCKEL, (0.36, 0.34, 0.31), 0.93, 43)
    x0, y0, x1, y1 = B_SOCKEL
    rost = rauschen(y1 - y0, x1 - x0, 12, 44) > 0.6
    atlas[y0:y1, x0:x1][rost] = atlas[y0:y1, x0:x1][rost] * 0.6 + np.array([0.33, 0.20, 0.12]) * 0.4
    atlas[y0:y0 + 14, x0:x1] *= 1.35                 # helle Oberkante (Foto)
    # Stossfuge Turmkuppel: dunkle Lasche mit Nietreihe (Foto 2016: Punktreihen entlang der Fugen)
    x0, y0, x1, y1 = B_NAHT
    fuell(B_NAHT, (0.30, 0.28, 0.25), 0.85, 45)
    ym = (y0 + y1) // 2
    for xx_ in range(x0 + 6, x1 - 6, 18):
        atlas[ym - 5:ym + 5, xx_ - 4:xx_ + 4] = np.array([0.52, 0.50, 0.46])
        hgt[ym - 5:ym + 5, xx_ - 4:xx_ + 4] = 0.8
    # Innenseite: dunkler und fleckig (Wasserraender, Schimmel, Laufspuren); Abdunkelung im Spiel ueber die Eckenfarbe
    x0, y0, x1, y1 = B_INNEN
    hI, wI = y1 - y0, x1 - x0
    nI = fuell(B_INNEN, (0.70, 0.69, 0.66), 0.92, 46)
    gross = rauschen(hI, wI, 40, 47, okt=3); fein = rauschen(hI, wI, 8, 48, okt=2)
    flecken = np.clip((gross - 0.55) * 4, 0, 1) * (0.6 + 0.4 * fein)
    rand = np.clip(1 - np.abs(gross - 0.55) * 25, 0, 1) * 0.5          # Wasserraender
    lauf = np.zeros((hI, wI), np.float32); rr = np.random.default_rng(49)
    for _ in range(140):
        xq = rr.integers(0, wI); yq = rr.integers(0, hI - 20); L = rr.integers(15, 90)
        lauf[yq:yq + L, xq:xq + 2] = np.maximum(lauf[yq:yq + L, xq:xq + 2], np.linspace(1, 0, L)[:hI - yq, None][:L] * rr.uniform(0.3, 0.9))
    dunk = np.clip(0.45 * flecken + 0.25 * rand + 0.25 * lauf + 0.15 * (1 - nI), 0, 0.85)
    farbeI = atlas[y0:y1, x0:x1] * (1 - dunk[..., None])
    gruen = np.clip((rauschen(hI, wI, 25, 50) - 0.6) * 3, 0, 1) * flecken
    farbeI = farbeI * (1 - 0.5 * gruen[..., None]) + np.array([0.20, 0.24, 0.16]) * 0.5 * gruen[..., None]
    atlas[y0:y1, x0:x1] = farbeI
    ao[y0:y1, x0:x1] = 1 - 0.45 * dunk
    nrm = normal_aus_hoehe(hgt, 1.2)
    orm = np.stack([ao, rau, np.zeros_like(rau)], -1)
    os.makedirs(OUT, exist_ok=True)
    jpg(OUT + '/radom_farbe.jpg', atlas, 90); jpg(OUT + '/radom_normal.jpg', nrm, 90); jpg(OUT + '/radom_orm.jpg', orm, 90)
    return loch, sicht


# ------------------------------------------------------------ Bausteine
def strebenbox(A, B, C, R, dr, dt, box=B_STAHL, seiten=(0, 1, 2, 3), r_mitte=None):
    """Streben (Kanten A-B, Weltpunkte auf der Kugel um C) als Quader; Seiten 0 aussen-rechts .. (radial, tangential)."""
    m = (A + B) / 2
    rad = m - C; rad /= np.linalg.norm(rad, axis=1, keepdims=True)
    if r_mitte is not None:
        A = C + normiere(A - C) * r_mitte; B = C + normiere(B - C) * r_mitte
    ax = B - A; L = np.linalg.norm(ax, axis=1, keepdims=True); ax /= np.maximum(L, 1e-9)
    tg = np.cross(ax, rad); tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
    ecken = []
    for sr, st in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        o = rad * (sr * dr / 2) + tg * (st * dt / 2)
        ecken.append((A + o, B + o))
    Q = []; UV = []; S = []
    x0, y0, x1, y1 = box
    for s in seiten:
        (a0, b0), (a1, b1) = ecken[s], ecken[(s + 1) % 4]
        Q.append(np.stack([a0, a1, b1, b0], 1))
        vy = y0 + (y1 - y0) * (s + np.array([0.1, 0.9, 0.9, 0.1])) / 4
        ux = np.array([x0 + 10, x0 + 10, x1 - 10, x1 - 10], float)
        UV.append(np.broadcast_to(uvpix(ux, vy), (len(A), 4, 2)))
        S.append((a0 + a1) / 2 - (A + B) / 2 * 0 - A)
    return np.concatenate(Q), np.concatenate(UV), np.concatenate(S)


def ring(C, r_in, r_out, y0, y1, nseg, netz, farbe=None):
    """Sockelring (Hohlzylinder) mit Aussen-, Innen- und Oberseite."""
    a = np.linspace(0, 2 * np.pi, nseg + 1)
    cs, sn = np.cos(a), np.sin(a)
    x0, yy0, x1, yy1 = B_SOCKEL
    Q = []; U = []; S = []
    for i in range(nseg):
        def p(r, y, k): return np.array([C[0] + r * cs[k], y, C[2] + r * sn[k]])
        rd = np.array([np.cos((a[i] + a[i + 1]) / 2), 0, np.sin((a[i] + a[i + 1]) / 2)])
        S += [rd, -rd, np.array([0, 1.0, 0])]
        u0 = x0 + (x1 - x0) * i / nseg; u1 = x0 + (x1 - x0) * (i + 1) / nseg
        Q.append([p(r_out, y0, i), p(r_out, y0, i + 1), p(r_out, y1, i + 1), p(r_out, y1, i)])
        U.append(uvpix([u0, u1, u1, u0], [yy1, yy1, yy0, yy0]))
        Q.append([p(r_in, y0, i + 1), p(r_in, y0, i), p(r_in, y1, i), p(r_in, y1, i + 1)])
        U.append(uvpix([u1, u0, u0, u1], [yy1, yy1, yy0, yy0]))
        Q.append([p(r_out, y1, i), p(r_out, y1, i + 1), p(r_in, y1, i + 1), p(r_in, y1, i)])
        U.append(uvpix([u0, u1, u1, u0], [yy0, yy0, yy0 + 8, yy0 + 8]))
    netz.quads_flach(np.array(Q), np.array(U), soll=np.array(S))


def unterteile(A, B, Cc, f):
    """Dreieck (Einheitsvektoren) in f*f Teildreiecke auf der Kugel."""
    pts = {}
    for i in range(f + 1):
        for j in range(f + 1 - i):
            pts[i, j] = normiere(A + (B - A) * i / f + (Cc - A) * j / f)
    T = []
    for i in range(f):
        for j in range(f - i):
            T.append((pts[i, j], pts[i + 1, j], pts[i, j + 1]))
            if i + j < f - 1:
                T.append((pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]))
    return np.array(T)


def membran(netz, D, k, col, innen_f, zwei=True):
    """Membrandreiecke (Richtungen (n,3,3)) aussen auf R, innen auf R - 0,02 (eigenes Innenfeld, dunklere Ecken)."""
    if not len(D):
        return
    C = np.array(k['mitte'], float); R = k['r']
    radial = D.mean(1)
    netz.tris_flach(C + D * R, kugelkarte_uv(D, k), col, soll=radial)
    if zwei:
        netz.tris_flach(C + D * (R - 0.02), kugelkarte_uv(D, k, innen=True), np.asarray(col) * innen_f, soll=-radial)


def zaehne(n, rng):
    """Fransen: Breite des Membranrests je Strahl (m). Durchgehender Streifen knapp ueber W_MIN, dazu unregelmaessig
    verteilte einzelne Spitzen (nie zwei nebeneinander) von 1,5 bis 5,5 cm; nie unter W_MIN, nie ueber W_MAX."""
    w = W_MIN + 0.004 * rng.random(n)
    spitze = rng.random(n) < 0.25
    spitze &= ~np.roll(spitze, 1)
    w[spitze] += 0.015 + 0.04 * rng.random(int(spitze.sum())) ** 1.5
    return np.minimum(w, W_MAX)


def ringflaeche(netz, k, c, aussen, loch, w_m, n_th, n_r, col, innen_f, rng=None, zwei=True, extra=()):
    """Membran zwischen dem Rand des Feldes `aussen` (konvex, Kanten = Streben/Fugen) und dem um w_m (m, je Strahl)
    nach innen versetzten konvexen Polygon `loch` (beide enthalten c). w_m: Zahl oder 'zaehne'.
    Strahlen gleichmaessig + durch alle Ecken (Ecken bleiben exakt)."""
    R = k['r']
    e1, e2 = tangente(c)
    ecken = [v for v in list(aussen) + list(loch) + list(extra)]
    th_e = []
    for v in ecken:
        q = v - (v @ c) * c
        if np.linalg.norm(q) > 1e-9:
            th_e.append(math.atan2(q @ e2, q @ e1))
    th = np.sort(np.concatenate([np.linspace(-np.pi, np.pi, n_th, endpoint=False), np.array(th_e)]))
    th = th[np.concatenate([[True], np.diff(th) > 1e-4])]
    U = np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2
    t_out = strahl_t(c, U, kanten_n(aussen), 0.0)
    if isinstance(w_m, str):
        W = zaehne(len(th), rng)
    else:
        W = np.full(len(th), float(w_m))
    Nl = kanten_n(loch); Na = kanten_n(aussen)
    t_in = np.minimum(strahl_t(c, U, Nl, W / R), t_out)
    # Wechsel zwischen "Rand des Lochs" und "Feldrand im Loch" (Zellen, die das Loch nur teilweise fuellen): genau am
    # Uebergang einen Strahl einfuegen, sonst schneidet die Sehne dazwischen Membran in den offenen Bereich.
    def frei_(th_, w_):
        u_ = (math.cos(th_) * e1 + math.sin(th_) * e2)[None]
        return float(strahl_t(c, u_, Nl, w_ / R)[0] - strahl_t(c, u_, Na, 0.0)[0])
    neu_th, neu_w = [], []
    nn = len(th)
    for i in range(nn):
        j = (i + 1) % nn
        fi = t_in[i] < t_out[i] - 1e-7; fj = t_in[j] < t_out[j] - 1e-7
        if fi != fj:
            a_, b_ = th[i], th[j] + (2 * np.pi if j == 0 else 0)
            w_ = W[i] if fi else W[j]
            lo_, hi_ = (a_, b_) if fi else (b_, a_)
            for _ in range(40):
                mid = (lo_ + hi_) / 2
                if frei_(mid, w_) < 0:
                    lo_ = mid
                else:
                    hi_ = mid
            neu_th.append((lo_ + np.pi) % (2 * np.pi) - np.pi); neu_w.append(w_)
    if neu_th:
        th = np.concatenate([th, neu_th]); W = np.concatenate([W, neu_w])
        o = np.argsort(th); th = th[o]; W = W[o]
        U = np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2
        t_out = strahl_t(c, U, Na, 0.0)
        t_in = np.minimum(strahl_t(c, U, Nl, W / R), t_out)
    T = np.linspace(0, 1, n_r + 1)
    tt = t_in[:, None] + (t_out - t_in)[:, None] * T[None]          # (n,n_r+1)
    Pd = bogen(c, U[:, None, :], tt)                                  # (n,n_r+1,3)
    tris = []
    n = len(th)
    for i in range(n):
        j = (i + 1) % n
        for r_ in range(n_r):
            a, b, cc, d = Pd[i, r_], Pd[j, r_], Pd[j, r_ + 1], Pd[i, r_ + 1]
            tris.append((a, b, cc)); tris.append((a, cc, d))
    D = np.array(tris)
    ok = np.linalg.norm(np.cross(D[:, 1] - D[:, 0], D[:, 2] - D[:, 0]), axis=1) > 1e-9
    D = D[ok]
    membran(netz, D, k, np.broadcast_to(np.asarray(col, float), (len(D), 3)) if np.ndim(col) else np.full((len(D), 3), col),
            innen_f, zwei)
    return len(D)


def schlitz(c, e, laenge, breite, n=10):
    """Schmaler Riss (konvexe Linse) um c entlang der Tangente e."""
    f = np.cross(c, e)
    s = np.linspace(-0.5, 0.5, n)
    seite = breite / 2 * np.sin(np.pi * (s + 0.5)) ** 0.7
    pts = [c + e * (sv * laenge) + f * w for sv, w in zip(s, seite)] + [c + e * (sv * laenge) - f * w for sv, w in zip(s[::-1], seite[::-1])]
    pts = [normiere(p) for p in pts]
    # doppelte Enden entfernen
    V = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - V[-1]) > 1e-6:
            V.append(p)
    if np.linalg.norm(V[-1] - V[0]) < 1e-6:
        V.pop()
    return poly_ccw(np.array(V))


def polygon_json(V):
    return [[round(float(x), 6) for x in v] for v in V]


# ------------------------------------------------------------ Dreieckskuppeln (West, Ost, Britischer Turm, klein)
def dreieck_kuppel(k, loch_maske, sicht_maske, stufe):
    C = np.array(k['mitte'], float); R = k['r']
    f = k['f'] if stufe != 'fern' else max(2, k['f'] // 2)
    seed = sum(map(ord, k['name']))
    P, T = geodaet(f, seed=seed + (0 if stufe != 'fern' else 7), jitter=0.10 if stufe != 'fern' else 0.05)
    yc = (k['unten'] + SOCKEL - C[1]) / R
    Q, T, unter = kappen(P, T, yc)
    netz = Netz(f"radom_{k['name']}_{stufe}")
    D3 = Q[T]
    cen = D3.mean(1); cen /= np.linalg.norm(cen, axis=1, keepdims=True)
    az_c, el_c = azel(cen)
    hoch = (cen[:, 1] - yc) / (1 - yc)
    p_weg, p_riss = {'wenig': (0.01, 0.03), 'mittel': (0.025, 0.06), 'stark': (0.04, 0.08)}[k['schaden']]
    unten_f = {'wenig': 0.06, 'mittel': 0.18, 'stark': 0.28}[k['schaden']]
    rr = np.random.default_rng(seed * 3 + 1)
    zufall = rr.random(len(T))
    pw = p_weg + unten_f * np.clip(1 - hoch * 2.2, 0, 1) * 0.6
    pr = p_riss + unten_f * np.clip(1 - hoch * 2.0, 0, 1) * 0.5
    zustand = np.where(zufall < pw, 2, np.where(zufall < pw + pr, 1, 0))
    nfl = {'wenig': 0, 'mittel': 2, 'stark': 3}[k['schaden']]
    flecken = []
    for _ in range(nfl):
        flecken.append((rr.uniform(0, 360), rr.uniform(-22, 12), rr.uniform(7, 14 if k['schaden'] == 'stark' else 11)))
    if k.get('fleck'):
        flecken.append((k['fleck']['az'], k['fleck']['el'], k['fleck']['r']))
    for fa, fe, fr in flecken:
        Lf = richt(fa, fe)
        wink = np.degrees(np.arccos(np.clip(cen @ Lf, -1, 1)))
        im = wink < fr
        zz = rr.random(len(T))
        zustand[im & (zz < 0.65)] = 2
        zustand[im & (zz >= 0.65) & (zz < 0.9)] = np.maximum(zustand[im & (zz >= 0.65) & (zz < 0.9)], 1)
    if k['var'] == 'bemalt' and k['name'] == 'ost' and loch_maske is not None:
        azl = (az_c + k['dreh']) % 360
        px = np.clip((azl / 360 * TEX).astype(int), 0, TEX - 1); py = np.clip(((90 - el_c) / 180 * 1024).astype(int), 0, 1023)
        sm = sicht_maske[py, px]
        dunkelanteil = np.zeros(len(T))
        for i in np.where(sm)[0]:
            x0 = px[i]; y0 = py[i]
            w = loch_maske[max(0, y0 - 12):y0 + 12, max(0, x0 - 12):x0 + 12]
            dunkelanteil[i] = w.mean() if w.size else 0
        zustand[sm] = np.where(dunkelanteil[sm] > 0.7, 2, np.where(dunkelanteil[sm] > 0.45, 1, 0))
    # Scheitel bleibt zu (Aufprallprobe im Spieltest), zu kleine Restfelder am Sockel bleiben zu
    zustand[el_c > 72] = 0
    oeffnungen = []
    # Streben (alle bleiben stehen: Membran reisst, das Netz haelt)
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); E.sort(1); E = np.unique(E, axis=0)
    if stufe == 'nah':
        A = C + Q[E[:, 0]] * R; B = C + Q[E[:, 1]] * R
        Qs, Us, Ss = strebenbox(A, B, C, R, *STREBE)
        netz.quads_flach(Qs, Us, soll=Ss)
        kn = np.unique(E.ravel()); Pn = C + Q[kn] * (R + STREBE[0] / 2)
        rad = Q[kn]; t1 = np.cross(rad, [0, 1, 0]); t1[np.linalg.norm(t1, axis=1) < 1e-6] = [1, 0, 0]
        t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(rad, t1)
        s = 0.07; top = Pn + rad * 0.035
        ring4 = [Pn + t1 * s, Pn + t2 * s, Pn - t1 * s, Pn - t2 * s]
        x0, y0, x1, y1 = B_STAHL
        uvk = uvpix([x0 + 15, x0 + 45, x0 + 30], [y0 + 10, y0 + 10, y0 + 40])
        Tk = []; Sk = []
        for i in range(4):
            Tk.append(np.stack([ring4[i], ring4[(i + 1) % 4], top], 1))
            Sk.append((ring4[i] + ring4[(i + 1) % 4]) / 2 - Pn + rad * 0.02)
        Tk = np.concatenate(Tk); Sk = np.concatenate(Sk)
        netz.tris_flach(Tk, np.broadcast_to(uvk, (len(Tk), 3, 2)), soll=Sk)
    elif stufe == 'mittel':
        A = C + Q[E[:, 0]] * (R + 0.03); B = C + Q[E[:, 1]] * (R + 0.03)
        m = (A + B) / 2; rad = m - C; rad /= np.linalg.norm(rad, axis=1, keepdims=True)
        ax = B - A; ax /= np.linalg.norm(ax, axis=1, keepdims=True); tg = np.cross(ax, rad) * 0.05
        Qm = np.stack([A - tg, A + tg, B + tg, B - tg], 1)
        x0, y0, x1, y1 = B_STAHL
        netz.quads_flach(Qm, np.broadcast_to(uvpix([x0, x0, x1, x1], [y0, y1, y1, y0]), (len(Qm), 4, 2)), soll=rad)
    # Membranbahnen
    farbe_panel = 0.90 + 0.12 * rr.random(len(T))
    inf = INNEN_F.get(k['name'], INNEN_F0)
    ganz = np.where((zustand == 0) | ((zustand == 1) & (stufe != 'nah')))[0]
    membran(netz, Q[T[ganz]], k, np.repeat(farbe_panel[ganz][:, None], 3, 1), inf, zwei=(stufe != 'fern'))
    if stufe == 'nah':
        rz = np.random.default_rng(seed * 7 + 3)
        for pi in np.where(zustand == 2)[0]:
            V = poly_ccw(Q[T[pi]])
            c = inkreis(V)
            ringflaeche(netz, k, c, V, V, 'zaehne', 40, 1, farbe_panel[pi], inf, rng=rz)
            if innenradius(V, c) * R > 0.05:
                oeffnungen.append(V)
        for pi in np.where(zustand == 1)[0]:
            # geschlossen, mit 1-2 schmalen Schlitzen (<= 0,12 m, Drohne passt nicht)
            V = poly_ccw(Q[T[pi]]); c = inkreis(V); ri = innenradius(V, c) * R
            loecher = []
            for _ in range(1):
                if ri < 0.25 or rz.random() < 0.45:
                    break
                e1, e2 = tangente(c); a_ = rz.uniform(0, np.pi)
                e = math.cos(a_) * e1 + math.sin(a_) * e2
                cs = normiere(c + (rz.uniform(-0.3, 0.3) * e1 + rz.uniform(-0.3, 0.3) * e2) * ri / R)
                if innenradius(V, cs) * R < 0.22:
                    cs = c
                L = min(1.6 * (innenradius(V, cs) * R - 0.12), rz.uniform(0.5, 1.1))
                loecher.append(schlitz(cs, e, L / R, rz.uniform(0.04, 0.11) / R, n=6))
            if not loecher:
                membran(netz, Q[T[[pi]]], k, np.full((1, 3), farbe_panel[pi]), inf)
                continue
            # Bahn um den (ersten) Schlitz als Ring, Rest unveraendert
            ringflaeche(netz, k, normiere(loecher[0].mean(0)), V, loecher[0], 0.0, 8, 1, farbe_panel[pi], inf)
    # Sockelring
    rc = R * math.sqrt(max(0, 1 - yc * yc))
    nseg = 64 if stufe == 'nah' else (32 if stufe == 'mittel' else 16)
    ring(C, rc - 0.12, rc + 0.10, k['unten'], k['unten'] + SOCKEL, nseg, netz)
    return netz, dict(oeffnungen=oeffnungen, fehlend=int((zustand == 2).sum()), gerissen=int((zustand == 1).sum()), loch=None)


# ------------------------------------------------------------ Turmkuppel: Goldberg-Polyeder
def goldberg(freq):
    """GP(freq,0) als Dual des geodaetischen Netzes: Zellmitten = Knoten, Zellecken = Dreiecksmitten."""
    P, T = geodaet(freq, seed=0, jitter=0.0)
    Vg = normiere(P[T].mean(1))
    zellen = [[] for _ in range(len(P))]
    for ti, tri in enumerate(T):
        for i in tri:
            zellen[i].append(ti)
    for i in range(len(P)):
        lst = np.array(zellen[i]); c = P[i]
        e1, e2 = tangente(c)
        L = Vg[lst] - np.outer(Vg[lst] @ c, c)
        zellen[i] = list(lst[np.argsort(np.arctan2(L @ e2, L @ e1))])
    kanten = {}
    for ti, tri in enumerate(T):
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            kanten.setdefault((min(a, b), max(a, b)), []).append(ti)
    return P, T, Vg, zellen, kanten


def drehung_auf(v, w_unten, L):
    """Drehmatrix: v -> L, Tangente v->w_unten -> lokal senkrecht nach unten bei L."""
    t1 = normiere(w_unten - (w_unten @ v) * v); F1 = np.stack([v, t1, np.cross(v, t1)], 1)
    d = normiere(np.array([0, -1.0, 0]) - (-L[1]) * L); F2 = np.stack([L, d, np.cross(L, d)], 1)
    return F2 @ F1.T


def turm_kuppel(k, stufen):
    C = np.array(k['mitte'], float); R = k['r']
    P0, T0, Vg0, zellen, kanten = goldberg(k['f'])
    V0, _ = ikosaeder()
    fuenf = {int(np.argmax(P0 @ v)) for v in V0}                          # Zellen der 12 Fuenfecke
    # Einflugloch: Dreieck ueber drei Sechseckzellen um eine Zellecke t*, Unterkante waagrecht
    nach = {}
    for (a, b), ts in kanten.items():
        if len(ts) == 2:
            nach.setdefault(ts[0], []).append(ts[1]); nach.setdefault(ts[1], []).append(ts[0])
    kand = [ti for ti, tri in enumerate(T0) if not (set(tri) & fuenf)]
    zentren = normiere(np.array([V0[a] + V0[b] + V0[c] for a, b, c in ikosaeder()[1]]))
    tstar = max(kand, key=lambda ti: (Vg0[ti] @ zentren.T).max())
    L = richt(k['loch']['az'], k['loch']['el'])
    M = drehung_auf(Vg0[tstar], Vg0[nach[tstar][0]], L)
    P = P0 @ M.T; Vg = Vg0 @ M.T
    v = Vg[tstar]
    zell3 = list(T0[tstar])
    m_far = []
    for zi in zell3:
        lst = zellen[zi]; j = lst.index(tstar)
        m_far.append(Vg[lst[(j + len(lst) // 2) % len(lst)]])
    # Lochpolygon: Kanten durch die drei Fugenenden w (senkrecht zu v->w), an den fernen Zellecken m gekappt.
    # So liegt keine Ecke einer Nachbarzelle im Loch (bei unregelmaessigen Sechsecken liegt w nicht genau auf m_a-m_b).
    w3 = [Vg[n] for n in nach[tstar]]
    P_loch = schnitt_halbraeume(v, [normiere(v - (v @ w) * w) for w in w3] + [normiere(v - (v @ m) * m) for m in m_far])
    c_loch = inkreis(P_loch)
    assert konvex(P_loch)
    yc = (k['unten'] + SOCKEL - C[1]) / R
    rz = np.random.default_rng(77)
    # Risse: zwei Zellen (Sechsecke) mit konvexem Riss, sichtbar aus Nordost/Ost (Ansichten 02, 03, 12) und von innen
    az_z, el_z = azel(P)
    rissziele = [(95.0, 22.0, (0.55, 0.78)), (215.0, 33.0, (0.32, 0.46))]
    risse = {}
    for az_t, el_t, (r0, r1) in rissziele:
        cand = [i for i in range(len(P)) if i not in fuenf and i not in zell3 and el_z[i] > 5 and el_z[i] < 50]
        zi = min(cand, key=lambda i: np.linalg.norm(P[i] - richt(az_t, el_t)))
        Vz = poly_ccw(Vg[zellen[zi]])
        cz = inkreis(Vz); riz = innenradius(Vz, cz) * R
        e1, e2 = tangente(cz)
        cm = normiere(cz + (rz.uniform(-0.25, 0.25) * e1 + rz.uniform(-0.25, 0.25) * e2) * (riz - r1 - 0.3) / R)
        winkel = 2 * np.pi * np.arange(7) / 7 + rz.uniform(-0.3, 0.3, 7)
        pts = np.array([normiere(cm + (math.cos(a_) * e1 + math.sin(a_) * e2) * rz.uniform(r0, r1) / R) for a_ in winkel])
        Vr = huelle(pts)
        assert konvex(Vr)
        risse[zi] = Vr
    netze = []
    info = None
    for stufe in stufen:
        netz = Netz(f"radom_{k['name']}_{stufe}")
        rr = np.random.default_rng(311)
        farbe = 0.92 + 0.08 * rr.random(len(P))
        inf = INNEN_F.get('turm', INNEN_F0)
        zwei = stufe == 'nah'
        unt = {'nah': 2, 'mittel': 1, 'fern': 1}[stufe]
        n_th = {'nah': 1, 'mittel': 0.5, 'fern': 0.25}[stufe]
        for zi, lst in enumerate(zellen):
            Vz = Vg[lst]
            if (Vz[:, 1] < yc).all() and P[zi][1] < yc:
                continue
            Vc = poly_ccw(Vz)
            col = farbe[zi]
            if zi in zell3:
                cz = normiere(np.array([v] + [p for p in Vc if (kanten_n(P_loch) @ p).min() > -1e-6]).mean(0))
                ringflaeche(netz, k, cz, Vc, P_loch, 'zaehne' if stufe == 'nah' else W_MIN, int(96 * n_th), 3 if stufe == 'nah' else 1,
                            col, inf, rng=rz, zwei=zwei)
                continue
            if zi in risse:
                Vr = risse[zi]
                ringflaeche(netz, k, normiere(Vr.mean(0)), Vc, Vr, 'zaehne' if stufe == 'nah' else W_MIN, int(96 * n_th), 3 if stufe == 'nah' else 1,
                            col, inf, rng=rz, zwei=zwei)
                continue
            cz = normiere(Vc.mean(0))
            D = np.concatenate([unterteile(cz, Vc[i], Vc[(i + 1) % len(Vc)], unt) for i in range(len(Vc))])
            D = auf_schnitt(D, yc)
            D = D[~(D[..., 1] <= yc + 1e-9).all(1)]
            membran(netz, D, k, np.full((len(D), 3), col), inf, zwei)
        # Stossfugen
        if stufe != 'fern':
            A = []; B = []
            Nl = kanten_n(P_loch)
            for (a, b), ts in kanten.items():
                if len(ts) != 2:
                    continue
                pa, pb = Vg[ts[0]], Vg[ts[1]]
                mid = normiere(pa + pb)
                if (Nl @ mid).min() > math.sin(W_MIN / R):
                    continue          # Fuge im Einflugloch: mit der Membran weggerissen
                nseg = 3 if stufe == 'nah' else 1
                for s in range(nseg):
                    q0 = normiere(pa + (pb - pa) * s / nseg); q1 = normiere(pa + (pb - pa) * (s + 1) / nseg)
                    if q0[1] < yc and q1[1] < yc:
                        continue
                    if q0[1] < yc or q1[1] < yc:
                        lo, hi = (q0, q1) if q0[1] < yc else (q1, q0)
                        tt = (yc - lo[1]) / (hi[1] - lo[1]); lo = normiere(lo + (hi - lo) * tt)
                        q0, q1 = lo, hi
                    A.append(q0); B.append(q1)
            A = np.array(A); B = np.array(B)
            if stufe == 'nah':
                # aussen: Lasche 6 cm breit, 2,5 cm hoch; innen: Flansch 3 cm, 10 cm tief
                Qs, Us, Ss = strebenbox(C + A * R, C + B * R, C, R, 0.035, 0.06, box=B_NAHT, seiten=(3, 0, 1), r_mitte=R + 0.011)
                netz.quads_flach(Qs, Us, soll=Ss)
                Qs, Us, Ss = strebenbox(C + A * R, C + B * R, C, R, 0.10, 0.03, box=B_NAHT, seiten=(1, 2, 3), r_mitte=R - 0.07)
                netz.quads_flach(Qs, Us, np.full((len(Qs), 3), 0.7), soll=Ss)
            else:
                Ap = C + A * (R + 0.02); Bp = C + B * (R + 0.02)
                m = (Ap + Bp) / 2; rad = normiere(m - C)
                ax = normiere(Bp - Ap); tg = np.cross(ax, rad) * 0.045
                Qm = np.stack([Ap - tg * 1.6, Ap + tg * 1.6, Bp + tg * 1.6, Bp - tg * 1.6], 1)
                x0, y0, x1, y1 = B_NAHT
                netz.quads_flach(Qm, np.broadcast_to(uvpix([x0, x0, x1, x1], [y0, y1, y1, y0]), (len(Qm), 4, 2)), soll=rad)
        rc = R * math.sqrt(max(0, 1 - yc * yc))
        nseg = 64 if stufe == 'nah' else (32 if stufe == 'mittel' else 16)
        ring(C, rc - 0.12, rc + 0.10, k['unten'], k['unten'] + SOCKEL, nseg, netz)
        netze.append(netz)
    # Kollision: Einflugloch als Kegel (Inkreis des offenen Bereichs) und alle Oeffnungen als Polygone
    frei = innenradius(P_loch, c_loch) - (DROHNE + RAND_M) / R
    info = dict(richtung=[round(float(x), 4) for x in c_loch], winkel_grad=round(math.degrees(frei), 2),
                durchmesser_m=round(2 * R * math.sin(frei), 2), mitte_y=round(float(C[1] + R * c_loch[1]), 2),
                sichtbar_durchmesser_m=round(2 * R * math.sin(innenradius(P_loch, c_loch)), 2),
                unterkante_y=round(float(C[1] + R * np.sin(np.arcsin(c_loch[1]) - innenradius(P_loch, c_loch))), 2))
    oeffnungen = [P_loch] + list(risse.values())
    return netze, dict(oeffnungen=oeffnungen, fehlend=1, gerissen=len(risse), loch=info,
                       zellen=dict(gesamt=len(zellen), fuenfecke=len(fuenf)))


def main():
    os.makedirs(OUT, exist_ok=True)
    ost = [k for k in KUPPELN if k['name'] == 'ost'][0]
    loch, sicht = textur_bauen(ost)
    netze = []; kugeln = []; zaehl = {}
    for k in KUPPELN:
        if k['name'] == 'turm':
            nz, info = turm_kuppel(k, ('nah', 'mittel', 'fern'))
            for n in nz:
                netze.append(n); zaehl[n.name] = n.ntri
        else:
            for stufe in ('nah', 'mittel', 'fern'):
                n, li = dreieck_kuppel(k, loch, sicht, stufe)
                netze.append(n); zaehl[n.name] = n.ntri
                if stufe == 'nah':
                    info = li
        for V in info['oeffnungen']:
            assert konvex(V), k['name']
            assert np.dot(np.cross(V[0], V[1]), V[2]) > 0
        lo = []
        if info['loch']:
            lo.append(dict(richtung=info['loch']['richtung'], winkel_grad=info['loch']['winkel_grad']))
        kugeln.append(dict(name=k['name'], mitte=[round(v, 3) for v in k['mitte']], radius=k['r'], dicke=0.10,
                           unten_y=k['unten'], loecher=lo, rand_m=RAND_M,
                           oeffnungen=[polygon_json(V) for V in info['oeffnungen']],
                           info=dict(scheitel_y=round(k['mitte'][1] + k['r'], 2), sockelring=[k['unten'], k['unten'] + SOCKEL],
                                     bahnen_fehlend=info['fehlend'], bahnen_gerissen=info['gerissen'], loch=info['loch'],
                                     netz='Goldberg GP(3,0), Sechsecke und 12 Fuenfecke' if k['name'] == 'turm' else f"Ikosaeder-Dreiecke, Frequenz {k['f']}",
                                     oeffnungen_regel='offen, wenn Richtung im Polygon und Winkelabstand zu jeder Kante >= (0,155 + rand_m)/radius')))
    mats = {'*': material('radom', rau=0.75, doppelseitig=False)}
    groesse = glb_schreiben(OUT + '/radome.glb', netze, mats, extras=dict(
        hinweis='Texturen station/radom_farbe.jpg, radom_normal.jpg (OpenGL), radom_orm.jpg; COLOR_0 = Faktor (255 = 1); UV glTF (v=0 oben, ohne flipY). '
                'Membran-Innenseite im Atlasfeld (620,1830)-(1400,2040), schon abgedunkelt ueber COLOR_0.'))
    json.dump(kugeln, open(OUT + '/kugeln.json', 'w'), indent=1)
    # station.json: Kuppelloch nachziehen (sonst erst mit turm.py)
    try:
        st = json.load(open(OUT + '/station.json'))
        t = [k for k in kugeln if k['name'] == 'turm'][0]
        st['kuppelloch'] = dict(t['info']['loch'], kugel='turm')
        json.dump(st, open(OUT + '/station.json', 'w'), indent=1, ensure_ascii=False)
    except Exception as e:
        print('station.json nicht aktualisiert:', e)
    print(json.dumps(zaehl, indent=0)); print('radome.glb', groesse)
    for kk in kugeln:
        print(kk['name'], 'Oeffnungen', len(kk['oeffnungen']), 'Loch', kk['info']['loch'])


if __name__ == '__main__':
    main()
