# Slot, Sohle und Wände im Bodenbild der Karte 6 „Paria Canyon“ färben (Probe, Baustein Boden, 26.12.2026; Rezept B5).
# Eingaben: ~/drift/roh/paria/boden/out/<block>_original.png und <block>_schatten.png (boden_bild.py), das fertige Gelände
# ~/drift/roh/paria/gelaende/dgm_fertig.tif (1-m-Gitter über den Rasterbereich, y = H − 1248; solange es fehlt: dgm_spiel.tif mit allen
# aenderung_*.tif, sonst das rohe 3DEP-DGM) und die Slot-Achse ~/drift/roh/paria/gelaende/slot.json (je 2 m: x, z, s, …, Sohle nachher, …).
# Warum: Das Spiel nimmt an Wänden ab 41° Neigung nicht das Bild an der Stelle, sondern das stark gemittelte Bodenbild (src/berlin.js
# luftbildWeit, rund 20 m im feinen, 24 m im groben Bild) mal Felsbild. Dunkle oder kalte Pixel nahe der Wand färben sie also mit.
# Und die Sohle des verbreiterten Slots (2,5-fach, wo er höchstens 8 m breit ist, sonst höchstens 20 m) liegt im Bild dort, wo vorher Rand und schmale Schlucht waren.
#   1. Wände (Neigung 38 … 52°, voll ab 52°): Farbe der Schicht aus den besonnten Hängen (20 … 60°, nicht verschattet, nicht grün) desselben
#      Höhenbands (3 m) im ganzen Raster, mit der Helligkeitsstruktur des Bilds (Verhältnis zur örtlichen Helligkeit hoch 0,5). Verschattete
#      Wandpixel ganz, besonnte zu 30 %.
#   2. Slot-Sohle: bis 40 m um die Achse (s −2600 … 0) überall, wo das Gelände unter Sohle + 2 m liegt: Waschsand sRGB 196/158/118 (Rezept;
#      die gemessene, besonnte Paria-Sohle im Arizona-Bild, rund 166/134/86, wirkt neben dem orangen Sandstein oliv und steht nur in slot.json),
#      Flecken ±5 % in 2 … 6 m, an der Achse × 0,9; Rand weich (1,5 m im feinen Bild, 3 Pixel in der Karte).
#   2b. Paria-Sohle (Mittellinie aus RAHMEN.json, bis 60 m, Gelände unter Sohle + 1,5 m): im Utah-Teil ganz (dort lag sie im Morgenschatten),
#      über ± 15 m um die Naht in die echte Sohle des Arizona-Bilds überblendet; im Arizona-Teil nur, wo das Luftbild Schatten hatte.
#   3. Restschwarz: Pixel mit Helligkeit unter 0,10 (Rezept: Kessel L < 0,08) aus der Umgebung gefüllt.
# Ausgabe: out/<block>.png und out/slot.json (Schichtfarben, Flächen, Eingaben).
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_slot.py [karte] [fein]
import os, sys, json, glob, time, hashlib
import numpy as np, rasterio
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import FEIN, RASTER, H0
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/roh/paria/')
OUT = ROH + 'boden/out/'
GEL = ROH + 'gelaende/'
BLOECKE = {'karte': (RASTER, 1.5), 'fein': (FEIN, .5)}
LW = np.array([.2126, .7152, .0722], np.float32)
SAND_REZEPT = np.array([196, 158, 118], np.float32) / 255
t0 = time.time()


def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()


def gelaende():
    """1-m-Gitter y über den Rasterbereich (6145², Punkte x, z = −3072 … 3072) und Herkunft."""
    p = GEL + 'dgm_fertig.tif'
    if os.path.exists(p):
        with rasterio.open(p) as d: y = d.read(1).astype(np.float32)
        return y, {'datei': p, 'md5': md5(p)}
    p = GEL + 'dgm_spiel.tif'
    if os.path.exists(p):
        with rasterio.open(p) as d: y = d.read(1).astype(np.float32)
        her = {'datei': p, 'md5': md5(p), 'aenderungen': []}
        for a in sorted(glob.glob(GEL + 'aenderung_*.tif')):
            with rasterio.open(a) as d: n = d.read(1)
            m = ~np.isnan(n); y[m] = n[m]; her['aenderungen'].append({'datei': a, 'md5': md5(a), 'zellen': int(m.sum())})
        her['hinweis'] = 'vorläufig: dgm_fertig.tif fehlte, dgm_spiel.tif mit Änderungen'
        return y, her
    with rasterio.open(ROH + 'dl/hoehen/dgm_grob_2m.tif') as d: g = d.read(1).astype(np.float32)
    y = nd.zoom(g, 2, order=1)[:6145, :6145] - H0
    with rasterio.open(ROH + 'dl/hoehen/dgm_fein_1m.tif') as d: f = d.read(1).astype(np.float32) - H0
    y[1024:1024 + 4097, 2048:2048 + 2049] = f
    return y, {'datei': 'roh: dl/hoehen/dgm_grob_2m.tif + dgm_fein_1m.tif', 'hinweis': 'vorläufig: ohne Slot-Verbreiterung'}


def an_pixel(gitter, b, s, H, W, ordnung=1):
    """Gitterwerte (1 m, Punkte ab −3072) an den Pixelmitten des Blocks."""
    x = b['x0'] + (np.arange(W) + .5) * s + 3072; z = b['z0'] + (np.arange(H) + .5) * s + 3072
    out = np.empty((H, W), np.float32)
    for j0 in range(0, H, 1024):
        zz = z[j0:j0 + 1024]
        Z, X = np.meshgrid(zz, x, indexing='ij')
        out[j0:j0 + 1024] = nd.map_coordinates(gitter, [Z.ravel(), X.ravel()], order=ordnung, mode='nearest').reshape(Z.shape)
    return out


def neigung(y):
    gz, gx = np.gradient(y)
    return np.degrees(np.arctan(np.hypot(gx, gz))).astype(np.float32)


def schichten(bild, sch, yp, ng, s):
    """Farbe je Höhenband (3 m) aus besonnten, nicht grünen Hängen 20 … 60°."""
    R, G = bild[..., 0], bild[..., 1]; L = bild @ LW
    m = (ng > 20) & (ng < 60) & (sch < .25) & (G - R < 0) & (L > .25) & (L < .95)
    y0, y1 = np.floor(yp.min() / 3) * 3, np.ceil(yp.max() / 3) * 3 + 3
    kanten = np.arange(y0, y1 + 1e-6, 3.0); n = len(kanten) - 1
    idx = np.clip(((yp[m] - y0) // 3).astype(int), 0, n - 1)
    tab = np.full((n, 3), np.nan, np.float32); anz = np.bincount(idx, minlength=n)
    werte = bild[m]
    for i in range(n):
        if anz[i] >= 150: tab[i] = np.median(werte[idx == i], 0)
    ok = ~np.isnan(tab[:, 0])
    if not ok.any(): raise SystemExit('keine besonnten Hänge für die Schichtfarben')
    mitte = (kanten[:-1] + kanten[1:]) / 2
    for c in range(3): tab[:, c] = np.interp(mitte, mitte[ok], tab[ok, c])
    tab = nd.median_filter(tab, size=(3, 1), mode='nearest')
    return {'y0': float(y0), 'schritt': 3.0, 'farben': np.round(tab, 4).tolist(), 'anzahl': anz.tolist()}


def sandfarbe(bild, sch, yp, ng, b, s, achse_paria):
    """Median der besonnten, flachen Paria-Sohle im Arizona-Teil (z > 60, bis 12 m über der Achse, 12 m um die Achse)."""
    if achse_paria is None: return SAND_REZEPT, 0
    H, W = yp.shape
    x = b['x0'] + (np.arange(W) + .5) * s; z = b['z0'] + (np.arange(H) + .5) * s
    baum = cKDTree(achse_paria[:, :2])
    Z, X = np.meshgrid(z, x, indexing='ij')
    sel = (Z > 60) & (ng < 6) & (sch < .2)
    pts = np.c_[X[sel], Z[sel]]; d, i = baum.query(pts, distance_upper_bound=12)
    ok = np.isfinite(d)
    werte = bild[sel][ok]; G, R = werte[:, 1], werte[:, 0]
    werte = werte[(G - R < 0) & (werte @ LW > .3)]
    if len(werte) < 2000: return SAND_REZEPT, len(werte)
    return np.median(werte, 0), len(werte)


def flecken(H, W, s, saat):
    """Weiche Flecken 2 … 6 m, Mittel 0, Streuung 1."""
    rng = np.random.default_rng(saat); f = np.zeros((H, W), np.float32)
    for gr in (2., 4., 6.):
        k = max(1, int(round(gr / s / 2)))
        r = rng.standard_normal((H // k + 2, W // k + 2)).astype(np.float32)
        r = nd.zoom(nd.gaussian_filter(r, 1), k, order=1)[:H, :W]
        f += r / (r.std() + 1e-6)
    return (f - f.mean()) / (f.std() + 1e-6)


def block(name, info, y1m, achse, achse_paria):
    b, s = BLOECKE[name]
    bild = np.asarray(Image.open(OUT + name + '_original.png').convert('RGB'), dtype=np.float32) / 255
    sch = np.asarray(Image.open(OUT + name + '_schatten.png'), dtype=np.float32) / 255
    H, W = sch.shape
    ng1 = neigung(nd.gaussian_filter(y1m, .7))
    yp = an_pixel(y1m, b, s, H, W); ng = an_pixel(ng1, b, s, H, W)
    I = {'pixel': [W, H]}
    # 1. Schichtfarben (einmal aus der Karte, auch für fein)
    if 'schichten' not in info: info['schichten'] = schichten(bild, sch, yp, ng, s)
    S = info['schichten']; tab = np.array(S['farben'], np.float32)
    iy = np.clip((yp - S['y0']) / S['schritt'] - .5, 0, len(tab) - 1)
    i0 = np.floor(iy).astype(int); i1 = np.minimum(i0 + 1, len(tab) - 1); f = (iy - i0)[..., None]
    farbe = tab[i0] * (1 - f) + tab[i1] * f
    L = bild @ LW; Lo = nd.gaussian_filter(L, 6 / s)
    struktur = np.clip((L / np.maximum(Lo, 1e-3)) ** .5, .7, 1.3)[..., None]
    steil = sstep(38, 52, ng)
    a = (steil * (.3 + .7 * np.clip(sch * 1.5, 0, 1)))[..., None]
    neu = bild * (1 - a) + np.clip(farbe * struktur, 0, 1) * a
    I['wand_anteil_prozent'] = round(100 * float((steil > .5).mean()), 3)
    I['wand_verschattet_prozent'] = round(100 * float(((steil > .5) & (sch > .5)).mean()), 3)
    # 2. Slot-Sohle
    if achse is not None:
        if 'sand_gemessen' not in info:                                     # nur zum Vergleich (QUELLEN.txt)
            gem, n = sandfarbe(neu, sch, yp, ng, b, s, achse_paria)
            info['sand_gemessen'] = {'srgb': np.round(gem * 255, 1).tolist(), 'proben': int(n), 'block': name,
                                     'herkunft': 'besonnte, flache Paria-Sohle im Arizona-Bild (z > 60, bis 12 m um die Achse)'}
        info['sand'] = {'srgb': np.round(SAND_REZEPT * 255, 1).tolist(),
                        'herkunft': 'Rezept B5 (Waschsand); die gemessene Paria-Sohle (sand_gemessen) wirkt neben dem orangen Sandstein oliv'}
        sand = SAND_REZEPT
        x = b['x0'] + (np.arange(W) + .5) * s; z = b['z0'] + (np.arange(H) + .5) * s
        baum = cKDTree(achse[:, :2]); sohle = np.zeros((H, W), np.float32); dist = np.full((H, W), np.inf, np.float32)
        for j0 in range(0, H, 1024):
            Z, X = np.meshgrid(z[j0:j0 + 1024], x, indexing='ij')
            d, i = baum.query(np.c_[X.ravel(), Z.ravel()], distance_upper_bound=40)
            ok = np.isfinite(d); sl = np.zeros(d.shape, np.float32); sl[ok] = achse[i[ok], 3]
            dist[j0:j0 + 1024] = d.reshape(Z.shape); sohle[j0:j0 + 1024] = sl.reshape(Z.shape)
        boden = np.isfinite(dist) & (yp < sohle + 2.0)
        rand = 1.5 / s if name == 'fein' else 3.0
        weich = nd.gaussian_filter(boden.astype(np.float32), rand / 2) * sstep(40, 30, np.where(np.isfinite(dist), dist, 99))
        I['slot_sohle_m2'] = round(float(boden.sum() * s * s), 0)
        # 2b. Paria-Sohle im Utah-Teil: dort lag sie am Morgen ganz im Schatten, entschattet wird sie braunorange wie der Fels ringsum; als Waschsand
        #     wie die Slot-Sohle, über die Naht (± 15 m) in die echte, helle Sohle des Arizona-Bilds überblendet
        if achse_paria is not None:
            NB = json.load(open(OUT + 'bild.json'))[name]['naht_z']
            naht = lambda xx: np.interp(xx, [b['x0'], (b['x0'] + b['x1']) / 2, b['x1']], [NB['x_west'], NB['x_mitte'], NB['x_ost']])
            P = achse_paria[(achse_paria[:, 0] > b['x0'] - 60) & (achse_paria[:, 0] < b['x1'] + 60) & (achse_paria[:, 1] > b['z0'] - 60) & (achse_paria[:, 1] < b['z1'] + 60)]
            if len(P) > 10:
                yl = nd.map_coordinates(y1m, [P[:, 1] + 3072, P[:, 0] + 3072], order=1, mode='nearest')
                yl = nd.uniform_filter1d(nd.minimum_filter1d(yl, 11, mode='nearest'), 21, mode='nearest')
                bp = cKDTree(P); dp = np.full((H, W), np.inf, np.float32); sp_ = np.zeros((H, W), np.float32)
                for j0 in range(0, H, 1024):
                    Z, X = np.meshgrid(z[j0:j0 + 1024], x, indexing='ij')
                    d, i = bp.query(np.c_[X.ravel(), Z.ravel()], distance_upper_bound=60)
                    ok = np.isfinite(d); sl = np.zeros(d.shape, np.float32); sl[ok] = yl[i[ok]]
                    dp[j0:j0 + 1024] = d.reshape(Z.shape); sp_[j0:j0 + 1024] = sl.reshape(Z.shape)
                pboden = np.isfinite(dp) & (yp < sp_ + 1.5)
                nz = naht(x)[None, :]
                utah = sstep(nz + 15, nz - 15, z[:, None])                                         # Utah-Teil ganz, im Arizona-Teil nur Schatten
                wp = nd.gaussian_filter(pboden.astype(np.float32), rand / 2) * sstep(60, 50, np.where(np.isfinite(dp), dp, 99)) * np.maximum(utah, np.clip(sch * 1.5, 0, 1))
                I['paria_sohle_utah_m2'] = round(float(((wp > .5) & (utah > .5)).sum() * s * s), 0)
                I['paria_sohle_arizona_schatten_m2'] = round(float(((wp > .5) & (utah <= .5)).sum() * s * s), 0)
                weich = np.maximum(weich, wp)
        fl = flecken(H, W, s, 11 if name == 'fein' else 12)
        nahe = sstep(3.0, 0.0, np.where(np.isfinite(dist), dist, 99))
        sandbild = sand[None, None, :] * (1 + .05 * fl[..., None]) * (1 - .1 * nahe[..., None])
        neu = neu * (1 - weich[..., None]) + np.clip(sandbild, 0, 1) * weich[..., None]
        I['sohle_sand_weich_m2'] = round(float(weich.sum() * s * s), 0)
    # 3. Restschwarz
    L2 = neu @ LW; dunkel = L2 < .10
    if dunkel.any():
        w = (~dunkel).astype(np.float32); sg = 5 / s
        z_ = nd.gaussian_filter(neu * w[..., None], (sg, sg, 0)); n_ = nd.gaussian_filter(w, sg)
        neu[dunkel] = (z_ / np.maximum(n_, 1e-6)[..., None])[dunkel]
    I['restschwarz_prozent'] = round(100 * float(dunkel.mean()), 4)
    aus = (np.clip(neu, 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(aus).save(OUT + name + '.png', compress_level=1)
    I['mittel_rgb'] = aus.reshape(-1, 3).mean(0).round(1).tolist()
    log(name, json.dumps(I, ensure_ascii=False))
    info[name] = I


if __name__ == '__main__':
    teile = sys.argv[1:] or ['karte', 'fein']
    y1m, her = gelaende(); log('Gelände', her.get('datei'), her.get('hinweis', ''))
    achse = achse_paria = None
    if os.path.exists(GEL + 'slot.json'):
        A = json.load(open(GEL + 'slot.json'))
        achse = np.array([[p[0], p[1], p[2], p[5]] for p in A['achse']], np.float64)        # x, z, s, Sohle nachher
        her['slot'] = {'datei': GEL + 'slot.json', 'md5': md5(GEL + 'slot.json'), 'punkte': len(achse)}
    R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'RAHMEN.json')))
    if isinstance(R.get('mittellinien'), dict) and 'paria' in R['mittellinien']: achse_paria = np.array(R['mittellinien']['paria'], np.float64)
    p = OUT + 'slot.json'; info = json.load(open(p)) if os.path.exists(p) and 'karte' not in teile else {}
    info['gelaende'] = her
    for t in ('karte', 'fein'):
        if t in teile: block(t, info, y1m, achse, achse_paria)
    info['stand'] = time.strftime('%Y-%m-%d %H:%M')
    json.dump(info, open(p, 'w'), ensure_ascii=False, indent=1)
    log('FERTIG')
