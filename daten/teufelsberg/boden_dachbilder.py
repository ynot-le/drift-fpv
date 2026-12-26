# Geteilte Fassung: bemalte Dachflaechen der Abhoerstation aus dem TrueDOP entfernen. Die Bilder sind Werke Dritter und im
# Spiel zu sehen, weil dachMaterial das Luftbild auf die Daecher legt. Vier Stellen, gemessen in fein.png (0,2 m, Pixelkanten
# ganzzahlig), angewandt nach boden_retusche.py auf fein (0,2 m) und karte (0,5 m) in gleicher Weltlage:
#   A  Dachbild Vogel und Blumen auf dem Flachdach suedlich des Turms (ganze Dachbreite): Klon entlang der Dachachse aus dem
#      Kies daneben, so laufen Bruestung und Dachkante mit; ein Stueck gespiegelt, damit nichts doppelt steht; Buntheit gedaempft
#   B  helles Quadratmuster (QR-artig) neben den Solarmodulen: glatte Fuellung vom Rand (normierte Faltung) + Kieskorn aus
#      derselben Dachflaeche; Module und ihr heller Sockel bleiben
#   C  Schriftzug mit orangem Kreis auf dem grossen dunklen Dach: wie B, die Luefter am Rand bleiben
#   D  kleine helle Platte mit blauen Linien und Flecken unter dem Dach von B (unklar, ob bemalt): nur entfaerbt
# Nicht echt: die aufgefuellten Dachflaechen (zusammen rund 1000 m2).
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

FEIN_X0, FEIN_Z0, FEIN_M = -370., -700., .2                     # Messraster (fein.png)
FENSTER = (-100., 50., -140., -10.)                             # Weltausschnitt x0, x1, z0, z1, der alle Stellen samt Rand enthaelt
welt = lambda p: (FEIN_X0 + p[0] * FEIN_M, FEIN_Z0 + p[1] * FEIN_M)

# A: Dachachse (fein-Pixel), Ursprung = Ecke der Bruestung oben links, s laengs, t quer
O = np.array([1522.9, 3047.9]); U = np.array([.951, -.310]); U /= np.linalg.norm(U); V = np.array([-U[1], U[0]])
A_S, A_T = (1.5, 80.5), (-1.5, 74.0)            # Dachbild: ganze Dachbreite (t 0..73), aus den Farben gemessen bis s 79
A_NAHT, A_VERSATZ, A_SPIEGEL = 30., 53., 130.    # s < Naht: gespiegelt aus s' = 130 - s (98..128,5); sonst aus s + 53 (81..134,5);
                                                 # sauberer Kies s 80..136, Luefter bei s 137..142
# B, C, D: Vielecke in fein-Pixeln; *_AUS bleibt, *_KORN = sauberes Muster fuer das Korn
B_VIEL = [(1767.3, 3061.8), (1845.8, 3041.8), (1869.6, 3111.9), (1791.6, 3133.2)]
B_AUS = [(1779.0, 3086.0), (1870.6, 3028.4), (1882.0, 3038.5), (1792.2, 3101.6)]
B_KORN = (1872, 3045, 1925, 3092)
C_VIEL = [(1833.5, 3256.0), (1853.0, 3238.5), (1875.5, 3237.5), (1936.5, 3252.0), (1937.0, 3269.0), (1897.0, 3278.0), (1850.0, 3293.0), (1834.0, 3266.0)]
C_KORN = (1856, 3223, 1898, 3237)
D_VIEL = [(1837.5, 3137.5), (1858.0, 3130.5), (1877.0, 3132.5), (1879.0, 3143.5), (1858.0, 3152.0), (1839.5, 3153.0)]
LW = np.array([.2126, .7152, .0722], 'f4')


def _px(w, B): return ((w[0] - B['x0']) / B['m'], (w[1] - B['z0']) / B['m'])


def _maske(viel, B, form, aa=4):
    h, w = form; pts = [_px(welt(p), B) for p in viel]
    x0, y0 = int(min(p[0] for p in pts)) - 3, int(min(p[1] for p in pts)) - 3
    x1, y1 = int(max(p[0] for p in pts)) + 4, int(max(p[1] for p in pts)) + 4
    im = Image.new('L', ((x1 - x0) * aa, (y1 - y0) * aa), 0)
    ImageDraw.Draw(im).polygon([((p[0] - x0) * aa, (p[1] - y0) * aa) for p in pts], fill=255)
    m = np.asarray(im.resize((x1 - x0, y1 - y0), Image.BOX)).astype('f4') / 255
    voll = np.zeros((h, w), 'f4'); voll[y0:y1, x0:x1] = m
    return voll


def _bilinear(img, xs, ys):
    x0 = np.floor(xs).astype(int); y0 = np.floor(ys).astype(int); fx = (xs - x0)[..., None]; fy = (ys - y0)[..., None]
    x0 = np.clip(x0, 0, img.shape[1] - 2); y0 = np.clip(y0, 0, img.shape[0] - 2)
    return img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy


def _dach_a(img, B):
    k = B['m'] / FEIN_M; rb = max(1., k)                                     # Uebergang mindestens ein Bildpunkt breit
    pe = [_px(welt(O + U * s + V * t), B) for s in (A_S[0] - 3, A_S[1] + 3) for t in (A_T[0] - 3, A_T[1] + 3)]
    x0, x1 = int(min(p[0] for p in pe)), int(max(p[0] for p in pe)) + 2
    y0, y1 = int(min(p[1] for p in pe)), int(max(p[1] for p in pe)) + 2
    yy, xx = np.mgrid[y0:y1, x0:x1].astype('f8') + .5
    fx = (B['x0'] + xx * B['m'] - FEIN_X0) / FEIN_M; fz = (B['z0'] + yy * B['m'] - FEIN_Z0) / FEIN_M
    d = np.stack([fx - O[0], fz - O[1]], -1); s = d @ U; t = d @ V
    def zurueck(s2):
        q = O[None, None] + s2[..., None] * U + t[..., None] * V
        return (FEIN_X0 + q[..., 0] * FEIN_M - B['x0']) / B['m'] - .5, (FEIN_Z0 + q[..., 1] * FEIN_M - B['z0']) / B['m'] - .5
    k1 = _bilinear(img, *zurueck(A_SPIEGEL - s)); k2 = _bilinear(img, *zurueck(s + A_VERSATZ))
    w2 = np.clip((s - (A_NAHT - 2)) / 4, 0, 1)[..., None]; klon = k1 * (1 - w2) + k2 * w2
    a = (np.clip((s - A_S[0]) / rb, 0, 1) * np.clip((A_S[1] - s) / rb + 1, 0, 1) * np.clip((t - A_T[0]) / rb + 1, 0, 1) * np.clip((A_T[1] - t) / rb + 1, 0, 1))[..., None]
    T = img[y0:y1, x0:x1] * (1 - a) + klon * a
    # Buntheit daempfen (bleicher Rand des Bilds, blaeuliche Flecken der Quelle): Helligkeitskorn bleibt, Buntheit 35 %
    dach = ((t > .5) & (t < 72.5) & (s > -3) & (s < 140)).astype('f4'); sg = 3. / B['m']
    mw = np.stack([nd.gaussian_filter(T[..., c] * dach, sg) for c in range(3)], -1) / np.maximum(nd.gaussian_filter(dach, sg), 1e-4)[..., None]
    dev = T - mw; dl = (dev @ LW)[..., None]; ruhig = mw + dl + .35 * (dev - dl)
    b_ = (np.clip((s + 3) / rb, 0, 1) * np.clip((A_S[1] + 2 - s) / rb, 0, 1) * np.clip((t + .5) / rb, 0, 1) * np.clip((73.5 - t) / rb, 0, 1))[..., None]
    img[y0:y1, x0:x1] = T * (1 - b_) + ruhig * b_
    return int((a > .5).sum())


def _fuellen(img, B, viel, aus, korn, seed):
    h, w = img.shape[:2]
    sperr = _maske(viel, B, (h, w)); m = np.clip(sperr - _maske(aus, B, (h, w)), 0, 1) if aus else sperr
    ys, xs = np.nonzero(sperr > 0); r = int(np.ceil(8 / B['m']))
    y0, y1, x0, x1 = max(ys.min() - r, 0), min(ys.max() + r, h), max(xs.min() - r, 0), min(xs.max() + r, w)
    T = img[y0:y1, x0:x1].copy(); M = m[y0:y1, x0:x1]; S = sperr[y0:y1, x0:x1] > 0
    L = T @ LW
    ring = nd.binary_dilation(S, iterations=max(1, int(round(1.2 / B['m'])))) & ~nd.binary_dilation(S, iterations=1)
    K = ((~nd.binary_dilation(S, iterations=1)) & (np.abs(L - np.median(L[ring])) < .12)).astype('f4')   # ohne Luefter, Kanten
    est = None
    for sig_m in (6., 3., 1.5, .8):                                          # normierte Faltung, von grob nach fein
        s_ = max(sig_m / B['m'], .7); wk = nd.gaussian_filter(K, s_)
        nc = np.stack([nd.gaussian_filter(T[..., c] * K, s_) for c in range(3)], -1) / np.maximum(wk, 1e-6)[..., None]
        a = np.clip(wk / .35, 0, 1)[..., None]; est = nc if est is None else nc * a + est * (1 - a)
    # Korn: Hochpass des sauberen Musters, zufaellige Flicken mit Hann-Fenster ueberlagert (Varianz erhalten)
    kx0, ky0 = _px(welt(korn[:2]), B); kx1, ky1 = _px(welt(korn[2:]), B)
    P = img[int(ky0):int(np.ceil(ky1)), int(kx0):int(np.ceil(kx1))]
    sg = max(.6 / B['m'], .8); HP = P - np.stack([nd.gaussian_filter(P[..., c], sg) for c in range(3)], -1)
    n = int(max(4, round(2.4 / B['m']))); n = min(n, HP.shape[0] - 1, HP.shape[1] - 1); n -= n % 2
    win = np.outer(np.hanning(n + 2)[1:-1], np.hanning(n + 2)[1:-1]).astype('f4')
    acc = np.zeros(T.shape, 'f4'); ww = np.zeros(T.shape[:2], 'f4'); g = np.random.default_rng(seed)
    for yy in range(-n // 2, T.shape[0], n // 2):
        for xx in range(-n // 2, T.shape[1], n // 2):
            qy, qx = g.integers(0, HP.shape[0] - n + 1), g.integers(0, HP.shape[1] - n + 1)
            a0, b0 = max(yy, 0), max(xx, 0); a1, b1 = min(yy + n, T.shape[0]), min(xx + n, T.shape[1])
            if a1 <= a0 or b1 <= b0: continue
            wi = win[a0 - yy:a1 - yy, b0 - xx:b1 - xx]
            acc[a0:a1, b0:b1] += HP[qy + a0 - yy:qy + a1 - yy, qx + b0 - xx:qx + b1 - xx] * wi[..., None]; ww[a0:a1, b0:b1] += wi ** 2
    neu = np.clip(est + acc / np.sqrt(np.maximum(ww, 1e-6))[..., None], 0, 1); a = M[..., None]
    img[y0:y1, x0:x1] = T * (1 - a) + neu * a
    return int((M > .5).sum())


def _entfaerben(img, B, viel, rest=.25):
    m = _maske(viel, B, img.shape[:2])[..., None]; L = (img @ LW)[..., None]
    img[:] = img * (1 - m) + (L + rest * (img - L)) * m
    return int((m > .5).sum())


def dachbilder(bild, x0, z0, px):
    """bild: uint8 H x W x 3, erste Zeile = z0, px Meter je Bildpunkt. Aendert bild an Ort und Stelle, gibt Bildpunkte je Stelle."""
    H, W = bild.shape[:2]
    i0, i1 = max(int((FENSTER[0] - x0) / px), 0), min(int(np.ceil((FENSTER[1] - x0) / px)), W)
    j0, j1 = max(int((FENSTER[2] - z0) / px), 0), min(int(np.ceil((FENSTER[3] - z0) / px)), H)
    if i1 <= i0 or j1 <= j0: return {}
    img = bild[j0:j1, i0:i1].astype('f4') / 255; B = dict(x0=x0 + i0 * px, z0=z0 + j0 * px, m=px)
    n = dict(A=_dach_a(img, B), B=_fuellen(img, B, B_VIEL, B_AUS, B_KORN, 11), C=_fuellen(img, B, C_VIEL, [], C_KORN, 12), D=_entfaerben(img, B, D_VIEL))
    bild[j0:j1, i0:i1] = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)
    return n
