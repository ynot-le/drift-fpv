# Bodenbilder der Karte 6 „Paria Canyon“ (Probe, Baustein Boden, 26.12.2026) aus den beiden NAIP-Bildflügen (boden_laden.py):
#   fein:  0,5 m, x −1024 … 1024, z −2048 … 2048 (4096 × 8192, erste Zeile = z −2048 = Norden)
#   karte: 1,5 m, x/z −3072 … 3072 (4096 × 4096)
# Schritte:
#   1. Lage (einmal, aus dem Block fein): Arizona gegen Utah in der Überlappung (rund 8 m, z ≈ 26 … 41) per normierter Kreuzkorrelation der
#      hochpassgefilterten Helligkeit auf beidseits besonnten Pixeln. Verschoben wird Arizona (Utah trägt Slot und Mündung), wenn der Versatz
#      mindestens 0,5 m beträgt und die Spitze eindeutig ist (r ≥ 0,3 und 0,05 über dem besten Wert außerhalb 2,5 Pixel).
#   2. Schatten je Bildflug: dunkel (unter 0,6 × Median der Helligkeit kahler, besonnter Pixel), bläulich (B − R über −0,1) und nicht grün
#      (G nicht über R und B). Der Infrarotkanal taugt dafür nicht: Im Arizona-Bild haben Schatten NDVI 0,3 … 0,4. Kleine dunkle Lücken (bis
#      30 m²) werden geschlossen, besonnte Flecken im Schatten bleiben. Der Rand ist weich (Halbschatten).
#   3. Entschatten je Bildflug: In Schattenpixeln Mittel und Streuung der Farbe auf die der besonnten kahlen Umgebung bringen (Mittel aus 25 m,
#      in großen Schatten aus 100 bzw. 400 m; Streuung höchstens 2-fach verstärkt, Abweichung weich auf 2 Streuungen der Sonnenseite begrenzt,
#      damit Halbschatten und Lichtflecken nicht weiß werden). Das Spiel wirft eigene Schatten (Sonne aus boden.json); die Schatten des Luftbilds
#      (Utah 05.09.2021 morgens mit langen Schatten, Arizona Juli 2023 mittags mit kurzen) stören dort nur.
#   4. Farbe: Utah (blasser, rosa) per Quantilabbildung je Kanal auf Arizona (wärmer), gemessen nach dem Entschatten auf kahlen, unverschatteten
#      Pixeln beiderseits der Naht (Utah z −470 … −20, Arizona z 80 … 530) im Block karte; dieselbe Abbildung gilt für fein. Danach gleicht ein
#      weiches Farbfeld die Reststufe an der Naht aus: Verhältnis der Mittel 4 … 80 m südlich und nördlich der Naht je Spalte (über 60 m
#      geglättet), auf Utah angewandt und nach Norden über 500 m ausgeblendet.
#      Grüne Pixel (NDVI 0,12 … 0,25 weich) behalten im Utah-Teil den Farbton des Originals und nehmen nur die Helligkeit aus der Abbildung.
#   5. Naht: je Spalte über die Überlappung weich überblendet (je 1 m Abstand zu den Rändern der gültigen Daten).
#   6. fertig(): Berliner Feinschliff wie Duisburg (Dunst ab, sanfte Kurve, Sättigung, begrenzte Schärfung), fein 0,45/0,9, karte 0,35/0,8.
# Ergebnis in ~/drift/roh/paria/boden/out/: <block>_original.png (RGB), <block>_schatten.png (weiche Schattenmaske des Mosaiks, 0 … 255,
# für boden_slot.py), bild.json (Messwerte). Die Färbung von Slot, Sohle und Wänden macht boden_slot.py, das Packen boden_fertig.py.
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_bild.py [karte] [fein]
import os, sys, json, time
import numpy as np
from scipy import ndimage as nd
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import FEIN, RASTER
import boden_laden as BL
Image.MAX_IMAGE_PIXELS = None
OUT = os.path.expanduser('~/drift/roh/paria/boden/out/')
BLOECKE = {'karte': (RASTER, 1.5, .35, .8), 'fein': (FEIN, .5, .45, .9)}
LW = np.array([.2126, .7152, .0722], np.float32)
t0 = time.time()


def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def fertig(a, schaerfe, sig):
    """Berliner Farbkorrektur, unverändert aus daten/boden_lib.py (wie daten/duisburg/boden_luftbild.py); a in 0 … 255"""
    a = a[..., :3] / 255.
    L = a @ np.array([.2126, .7152, .0722], np.float32)
    a = a * np.array([1.025, 1., .955], np.float32)                       # leichter Blaustich der Aufnahme
    s = np.clip((.30 - L) / .30, 0, 1)[..., None]                            # Schatten zusätzlich etwas entbläuen
    a = a * (1 + s * np.array([.05, .01, -.07], np.float32))
    a = np.clip((a - .022) / (.965 - .022), 0, 1)                            # Dunst abziehen
    a = a + .10 * (a - .5) * (1 - np.abs(2 * a - 1))                                # sanfte Kontrastkurve
    g = (a @ np.array([.2126, .7152, .0722], np.float32))[..., None]; a = g + (a - g) * 1.07
    l = g[..., 0]; d = l - nd.gaussian_filter(l, sig); d = np.clip(d, -.10, .10)     # Schärfung begrenzt, keine Säume
    return (np.clip(a + schaerfe * d[..., None], 0, 1) * 255 + .5).astype(np.uint8)


def in_streifen(bild, schaerfe, sig, hoehe=1024, rand=16):
    H = bild.shape[0]; aus = np.zeros(bild.shape[:2] + (3,), np.uint8)
    for j in range(0, H, hoehe):
        a, b = max(0, j - rand), min(H, j + hoehe + rand)
        t = fertig(np.clip(bild[a:b] * 255, 0, 255), schaerfe, sig); h = min(hoehe, H - j)
        aus[j:j + h] = t[j - a:j - a + h]
    return aus


def zeilen(v):
    r = np.flatnonzero(v.any(1)); return r.min(), r.max() + 1


def lage():
    """Versatz Arizona gegen Utah aus dem Block fein: (dz, dx) in m mit Arizona'(z, x) = Arizona(z + dz, x + dx) ≈ Utah(z, x), r, Rest, Text."""
    s = .5; D, X = 4, 12
    ut8, vu = BL.mosaik('fein', 'ut2021'); az8, va = BL.mosaik('fein', 'az2023')
    a0 = zeilen(va)[0]; u1 = zeilen(vu)[1]
    if u1 - a0 < 3: return 0., 0., 0., 0., 'keine Überlappung'
    r0, r1 = max(0, a0 - D - 6), min(vu.shape[0], u1 + D + 6)
    ut = ut8[r0:r1].astype(np.float32) / 255; az = az8[r0:r1].astype(np.float32) / 255; vu, va = vu[r0:r1], va[r0:r1]
    del ut8, az8
    def merkmal(f, v):
        L = f[..., :3] @ LW; vf = v.astype(np.float32)
        lo = nd.gaussian_filter(L * vf, 4) / np.maximum(nd.gaussian_filter(vf, 4), 1e-3)
        ok = nd.binary_erosion(v, iterations=3) & (f[..., 2] - f[..., 0] < -.08) & (L > .3)
        return (L - lo) * v, ok
    hu, ou = merkmal(ut, vu); ha, oa = merkmal(az, va)
    tab = np.full((2 * D + 1, 2 * X + 1), np.nan)
    for dz in range(-D, D + 1):
        for dx in range(-X, X + 1):
            a = np.roll(ha, (-dz, -dx), (0, 1)); ma = np.roll(oa, (-dz, -dx), (0, 1))
            w = ma & ou; w[:D + 1] = w[-D - 1:] = False; w[:, :X + 1] = w[:, -X - 1:] = False
            if w.sum() < 3000: continue
            x, y = a[w], hu[w]; x = x - x.mean(); y = y - y.mean()
            tab[dz + D, dx + X] = float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum()))
    if np.isnan(tab).all(): return 0., 0., 0., 0., 'zu wenig besonnte Pixel'
    iz, ix = np.unravel_index(np.nanargmax(tab), tab.shape); c = tab[iz, ix]
    def sub(t, i):                      # Parabel durch das Maximum
        if i <= 0 or i >= len(t) - 1 or np.isnan(t[i - 1]) or np.isnan(t[i + 1]): return 0.
        d = t[i - 1] - 2 * t[i] + t[i + 1]; return 0. if d >= 0 else .5 * (t[i - 1] - t[i + 1]) / d
    fz = iz - D + sub(tab[:, ix], iz); fx = ix - X + sub(tab[iz, :], ix)
    gz, gx = np.meshgrid(np.arange(-D, D + 1) - (iz - D), np.arange(-X, X + 1) - (ix - X), indexing='ij')
    rest = float(np.nanmax(np.where(np.hypot(gz, gx) > 2.5, tab, np.nan)))
    zeile = ' '.join('%+.2f' % v for v in tab[iz]); spalte = ' '.join('%+.2f' % v for v in tab[:, ix])
    return float(fz * s), float(fx * s), float(c), rest, 'Spitze r %.3f bei dz %+d, dx %+d px; bester Wert außerhalb 2,5 px %.3f; r über dx: %s; r über dz: %s' % (c, iz - D, ix - X, rest, zeile, spalte)


def schatten(f, v, s):
    """Weiche Schattenmaske, harte Maske, besonnte Vegetation und Kennwerte eines Bildflugs (f: RGBN 0 … 1)."""
    R, G, B, N = f[..., 0], f[..., 1], f[..., 2], f[..., 3]
    L = f[..., :3] @ LW; ndvi = (N - R) / (N + R + 1e-3)
    kahl = v & (ndvi < .08) & (B - R < -.1)                               # besonnt und kahl: gelb-rötlich, ohne Infrarot-Überschuss
    t = .6 * float(np.median(L[kahl]))
    veg = v & (L > t) & (ndvi > .15)                                          # besonnte Vegetation (in Schatten ist der NDVI unzuverlässig)
    p = sstep(t + .06, t - .06, L) * sstep(-.10, 0., B - R) * (1 - sstep(0., .03, G - np.maximum(R, B))) * v
    hart = p > .5
    luecke = nd.binary_fill_holes(hart) & ~hart                               # kleine dunkle Lücken schließen, besonnte Flecken bleiben
    lab, n = nd.label(luecke)
    if n:
        anz = np.bincount(lab.ravel()); hell = np.bincount(lab.ravel(), L.ravel()) / np.maximum(anz, 1)
        zu = (anz * s * s < 30) & (hell < t + .1); zu[0] = False
        hart |= zu[lab]
    weich = nd.gaussian_filter(hart.astype(np.float32), max(.5, .6 / s)) * v
    return weich, hart, veg, {'schwelle_hell': round(t, 4), 'anteil_schatten': round(float(hart[v].mean()), 4), 'anteil_gruen_besonnt': round(float(veg[v].mean()), 5)}


def entschatten(f, v, hart, weich, veg, s):
    """Schattenpixel auf Mittel und Streuung der besonnten kahlen Umgebung bringen (RGB 0 … 1)."""
    rgb = f[..., :3]; k = max(1, int(round(2.0 / s))); H, W = v.shape
    assert H % k == 0 and W % k == 0
    sonne = v & ~nd.binary_dilation(hart, iterations=max(1, int(round(1.5 / s)))) & ~veg
    kern = v & nd.binary_erosion(hart, iterations=1)
    L = rgb @ LW
    def klein(a): return a.reshape(H // k, k, W // k, k, *a.shape[2:]).mean((1, 3))
    def gm(werte, gew, sig_m):
        # gewichtetes Gaußmittel; breite Filter auf einem gröberen Gitter (Faktor f, danach linear zurück), sonst dauert die Karte Minuten
        sp = sig_m / (s * k); f = max(1, int(sp // 12)); drei = werte.ndim == 3
        wv = werte * (gew[..., None] if drei else gew)
        if f > 1:
            hh, ww = gew.shape; rand = ((0, (-hh) % f), (0, (-ww) % f))
            g2 = np.pad(gew, rand, mode='edge'); w2 = np.pad(wv, rand + (((0, 0),) if drei else ()), mode='edge')
            g2 = g2.reshape(g2.shape[0] // f, f, g2.shape[1] // f, f).mean((1, 3)); w2 = w2.reshape(w2.shape[0] // f, f, w2.shape[1] // f, f, *w2.shape[2:]).mean((1, 3))
            z = nd.gaussian_filter(w2, (sp / f, sp / f, 0) if drei else sp / f, mode='nearest', truncate=3)
            n = nd.gaussian_filter(g2, sp / f, mode='nearest', truncate=3)
            z = nd.zoom(z, (f, f, 1) if drei else (f, f), order=1, grid_mode=True, mode='nearest')[:hh, :ww]
            n = nd.zoom(n, (f, f), order=1, grid_mode=True, mode='nearest')[:hh, :ww]
            return z, n
        z = nd.gaussian_filter(wv, (sp, sp, 0) if drei else sp, mode='nearest', truncate=3)
        n = nd.gaussian_filter(gew, sp, mode='nearest', truncate=3)
        return z, n
    ks, kk = klein(sonne.astype(np.float32)), klein(kern.astype(np.float32))
    kr = klein(rgb * sonne[..., None]) / np.maximum(ks, 1e-6)[..., None]; kl = klein(L * sonne) / np.maximum(ks, 1e-6); kl2 = klein(L * L * sonne) / np.maximum(ks, 1e-6)
    hr = klein(rgb * kern[..., None]) / np.maximum(kk, 1e-6)[..., None]; hl = klein(L * kern) / np.maximum(kk, 1e-6); hl2 = klein(L * L * kern) / np.maximum(kk, 1e-6)
    def stat(r, l, l2, gew, sigs):
        mr = ml = ml2 = None; ok = None
        for sg in sigs:
            zr, n = gm(r, gew, sg); zl, _ = gm(l, gew, sg); zl2, _ = gm(l2, gew, sg)
            nr, nl, nl2 = zr / np.maximum(n, 1e-9)[..., None], zl / np.maximum(n, 1e-9), zl2 / np.maximum(n, 1e-9)
            if mr is None: mr, ml, ml2, ok = nr, nl, nl2, n > .02
            else:
                mr = np.where(ok[..., None], mr, nr); ml = np.where(ok, ml, nl); ml2 = np.where(ok, ml2, nl2); ok |= n > .002
        return mr, ml, np.sqrt(np.maximum(ml2 - ml * ml, 1e-8))
    s_r, s_l, s_s = stat(kr, kl, kl2, ks, (25, 100, 400))
    h_r, h_l, h_s = stat(hr, hl, hl2, kk, (6, 20, 80))
    gross = lambda a: nd.zoom(a, (k, k, 1) if a.ndim == 3 else (k, k), order=1, grid_mode=True, mode='nearest') if k > 1 else a
    g = np.clip(s_s / h_s, 1., 2.)
    lim = 2 * s_s[..., None] * s_r / np.maximum(s_l, 1e-3)[..., None]          # zwei Streuungen der Sonnenseite je Kanal
    s_r, h_r, g, lim = gross(s_r), gross(h_r), gross(g), np.maximum(gross(lim), 1e-3)
    neu = s_r + lim * np.tanh((rgb - h_r) * g[..., None] / lim)
    w = weich[..., None]
    aus = rgb * (1 - w) + np.clip(neu, 0, 1) * w
    kennw = {'mittel_sonne_rgb': np.round(np.median(s_r[hart], 0), 3).tolist() if hart.any() else None,
             'mittel_schatten_rgb_vorher': np.round(np.median(rgb[hart], 0), 3).tolist() if hart.any() else None,
             'kontrast_faktor_median': round(float(np.median(g[hart])), 3) if hart.any() else None}
    return aus, kennw


def abbildung(von, nach):
    """Quantilabbildung je Kanal: Stützstellen (von, nach), außen linear mit begrenzter Steigung."""
    q = np.array([.5, 2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 98, 99.5])
    return [[np.percentile(von[:, c], q).tolist(), np.percentile(nach[:, c], q).tolist()] for c in range(von.shape[1])]


def anwenden(rgb, tab):
    aus = np.empty_like(rgb)
    for c, (xv, yv) in enumerate(tab):
        xv, yv = np.array(xv), np.array(yv); x = rgb[..., c]
        y = np.interp(x, xv, yv)
        su = np.clip((yv[1] - yv[0]) / max(xv[1] - xv[0], 1e-6), .3, 3); so = np.clip((yv[-1] - yv[-2]) / max(xv[-1] - xv[-2], 1e-6), .3, 3)
        y = np.where(x < xv[0], yv[0] + (x - xv[0]) * su, np.where(x > xv[-1], yv[-1] + (x - xv[-1]) * so, y))
        aus[..., c] = y
    return np.clip(aus, 0, 1)


def block(name, info):
    b, s, schaerfe, sig = BLOECKE[name]
    log(name, 'laden')
    ut8, vu = BL.mosaik(name, 'ut2021'); az8, va = BL.mosaik(name, 'az2023')
    H, W = vu.shape; z = b['z0'] + (np.arange(H) + .5) * s
    k = max(1, int(round(2.0 / s)))
    def bereich(v):
        j0, j1 = zeilen(v); j0 -= j0 % k; j1 += (-j1) % k; return j0, min(H, j1)
    (u0, u1), (a0, a1) = bereich(vu), bereich(va)
    ut = ut8[u0:u1].astype(np.float32) / 255; az = az8[a0:a1].astype(np.float32) / 255
    vu_, va_ = vu[u0:u1], va[a0:a1]
    del ut8, az8
    I = {'pixel': [W, H], 'm_je_pixel': s, 'utah_zeilen': [int(u0), int(u1)], 'arizona_zeilen': [int(a0), int(a1)]}
    # 1. Lage: Arizona verschieben (Versatz aus lage(), Block fein)
    Lg = info['lage']; dz, dx = Lg['dz_m'] / s, Lg['dx_m'] / s
    if Lg['anwenden']:
        az = np.stack([nd.shift(az[..., c], (-dz, -dx), order=1, mode='nearest') for c in range(4)], -1)
        va_ = nd.shift(va_.astype(np.float32), (-dz, -dx), order=0, mode='nearest') > .5
        log(name, 'Arizona verschoben um dz %.2f, dx %.2f Pixel' % (-dz, -dx))
    I['arizona_verschoben_px'] = [round(-dz, 2), round(-dx, 2)] if Lg['anwenden'] else [0, 0]
    # 2. + 3. Schatten je Bildflug
    erg = {}
    for flug, f, v in (('ut2021', ut, vu_), ('az2023', az, va_)):
        weich, hart, veg, kw = schatten(f, v, s)
        rgb, kw2 = entschatten(f, v, hart, weich, veg, s); kw.update(kw2)
        ruhig = v & ~veg & ~nd.binary_dilation(hart, iterations=max(1, int(round(2 / s))))   # kahl, besonnt, nicht am Schattenrand
        erg[flug] = (rgb, weich, ruhig, v); I['schatten_' + flug] = kw
        log(name, flug, json.dumps(kw, ensure_ascii=False))
    # 4. Farbe Utah -> Arizona (Abbildung aus dem Block karte, für fein übernommen)
    if name == 'karte' or 'farbabbildung' not in info:                  # endgültig aus der Karte; fein allein nur zum Ausprobieren
        zu, za = z[u0:u1], z[a0:a1]
        mu = erg['ut2021'][2] & ((zu > -470) & (zu < -20))[:, None]
        ma = erg['az2023'][2] & ((za > 80) & (za < 530))[:, None]
        info['farbabbildung'] = abbildung(erg['ut2021'][0][mu], erg['az2023'][0][ma])
        info['farbabbildung_pixel'] = [int(mu.sum()), int(ma.sum())]; info['farbabbildung_block'] = name
    rgb_u = anwenden(erg['ut2021'][0], info['farbabbildung'])
    # Grün im Utah-Teil: Farbton des Originals behalten, nur die Helligkeit aus der Abbildung (die Abbildung je Kanal macht dunkles Olivgrün sonst grell)
    ndvi_u = (ut[..., 3] - ut[..., 0]) / (ut[..., 3] + ut[..., 0] + 1e-3)
    wv = (sstep(.12, .25, ndvi_u) * erg['ut2021'][3]).astype(np.float32)[..., None]
    la, ln = erg['ut2021'][0] @ LW, rgb_u @ LW
    rgb_u = rgb_u * (1 - wv) + np.clip(erg['ut2021'][0] * (ln / np.maximum(la, 1e-3))[..., None], 0, 1) * wv
    I['utah_gruen_farbton_behalten_prozent'] = round(100 * float((wv[..., 0] > .5).mean()), 3)
    del ndvi_u, wv, la, ln
    I['mittel_utah_vorher'] = np.round(erg['ut2021'][0][erg['ut2021'][3]].mean(0), 3).tolist()
    I['mittel_utah_nachher'] = np.round(rgb_u[erg['ut2021'][3]].mean(0), 3).tolist()
    I['mittel_arizona'] = np.round(erg['az2023'][0][erg['az2023'][3]].mean(0), 3).tolist()
    log(name, 'Farbe Utah vorher', I['mittel_utah_vorher'], 'nachher', I['mittel_utah_nachher'], 'Arizona', I['mittel_arizona'])
    # Nahtzeilen je Spalte
    VU = np.zeros((H, W), bool); VU[u0:u1] = vu_; VA = np.zeros((H, W), bool); VA[a0:a1] = va_
    ja = np.where(VA.any(0), VA.argmax(0), H)                                  # erste Arizona-Zeile je Spalte
    ju = np.where(VU.any(0), H - 1 - VU[::-1].argmax(0), -1)                   # letzte Utah-Zeile je Spalte
    js = (ja + ju) / 2
    # 4b. Farbfeld an der Naht: Mittel 4 … 80 m südlich (Arizona) gegen nördlich (Utah, nach Abbildung) je Spalte
    def spaltenmittel(rgb, ok, j0, von, bis):
        jj = np.arange(j0, j0 + rgb.shape[0])[:, None]; d = (jj - js[None, :]) * s
        w = (ok & (d >= von) & (d <= bis)).astype(np.float32)
        summe = (rgb * w[..., None]).sum(0); anz = w.sum(0); sg = 60 / s
        return nd.gaussian_filter1d(summe, sg, axis=0, mode='nearest'), nd.gaussian_filter1d(anz, sg, mode='nearest')
    su_, nu_ = spaltenmittel(rgb_u, erg['ut2021'][2], u0, -80, -4)
    sa_, na_ = spaltenmittel(erg['az2023'][0], erg['az2023'][2], a0, 4, 80)
    gut = (nu_ > 20 / s) & (na_ > 20 / s)
    verh = np.where(gut[:, None], (sa_ / np.maximum(na_, 1e-6)[:, None]) / np.maximum(su_ / np.maximum(nu_, 1e-6)[:, None], 1e-3), 1.)
    verh = np.clip(verh, .8, 1.25).astype(np.float32)
    jj = np.arange(u0, u1)[:, None]; aus_ = sstep(500., 0., (js[None, :] - jj) * s).astype(np.float32)
    rgb_u = np.clip(rgb_u * (1 + (verh[None, :, :] - 1) * aus_[..., None]), 0, 1)
    I['nahtfarbe_verhaeltnis_rgb'] = {'median': np.round(np.median(verh, 0), 3).tolist(), 'min': np.round(verh.min(0), 3).tolist(), 'max': np.round(verh.max(0), 3).tolist()}
    log(name, 'Nahtfarbe Verhältnis Arizona/Utah', I['nahtfarbe_verhaeltnis_rgb'])
    # 5. Naht: je Spalte zwischen Nordrand Arizona und Südrand Utah überblenden
    m = max(1, int(round(1.0 / s)))
    lo, hi = ja + m, ju - m
    eng = hi - lo < 2; mitte = (ja + ju) / 2
    lo = np.where(eng, mitte - .5, lo); hi = np.where(eng, mitte + .5, hi)
    jj = np.arange(H)[:, None]
    wa = sstep(lo[None, :] - .5, hi[None, :] + .5, jj).astype(np.float32)
    wa = np.where(VA & ~VU, 1., np.where(VU & ~VA, 0., wa)).astype(np.float32)
    keins = ~VU & ~VA
    I['ueberlappung_m'] = {'median': round(float(np.median((ju - ja + 1) * s)), 2), 'min': round(float(((ju - ja + 1) * s).min()), 2), 'max': round(float(((ju - ja + 1) * s).max()), 2)}
    I['naht_z'] = {'x_west': round(float(b['z0'] + (js[0] + .5) * s), 1), 'x_mitte': round(float(b['z0'] + (js[W // 2] + .5) * s), 1), 'x_ost': round(float(b['z0'] + (js[-1] + .5) * s), 1)}
    I['ohne_daten_prozent'] = round(100 * float(keins.mean()), 4)
    log(name, 'Überlappung', I['ueberlappung_m'], 'Naht bei z', I['naht_z'], 'ohne Daten %', I['ohne_daten_prozent'])
    bild = np.zeros((H, W, 3), np.float32); sch = np.zeros((H, W), np.float32)
    bild[u0:u1] += rgb_u * (1 - wa[u0:u1, :, None]); sch[u0:u1] += erg['ut2021'][1] * (1 - wa[u0:u1])
    bild[a0:a1] += erg['az2023'][0] * wa[a0:a1, :, None]; sch[a0:a1] += erg['az2023'][1] * wa[a0:a1]
    del erg, ut, az, rgb_u
    # 6. Feinschliff
    aus = in_streifen(bild, schaerfe, sig)
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(aus).save(OUT + name + '_original.png', compress_level=1)
    Image.fromarray((np.clip(sch, 0, 1) * 255 + .5).astype(np.uint8)).save(OUT + name + '_schatten.png', compress_level=1)
    I['mittel_rgb_fertig'] = aus.reshape(-1, 3).mean(0).round(1).tolist()
    I['dunkel_prozent_L_unter_0_12'] = round(100 * float(((aus.astype(np.float32) / 255) @ LW < .12).mean()), 4)
    log(name, 'fertig', aus.shape, 'Mittel RGB', I['mittel_rgb_fertig'], 'dunkel %', I['dunkel_prozent_L_unter_0_12'])
    info[name] = I


if __name__ == '__main__':
    teile = sys.argv[1:] or ['karte', 'fein']
    p = os.path.join(OUT, 'bild.json'); info = json.load(open(p)) if os.path.exists(p) else {}
    dz, dx, r, rest, text = lage()
    info['lage'] = {'dz_m': round(dz, 3), 'dx_m': round(dx, 3), 'r': round(r, 4), 'rest': round(rest, 4), 'text': text,
                    'anwenden': bool(np.hypot(dz, dx) >= .5 and r >= .3 and r - rest >= .05),
                    'bedeutung': 'Arizona verschoben: neu(z, x) = alt(z + dz, x + dx), falls anwenden'}
    log('Lage Arizona gegen Utah: dz %.2f m, dx %.2f m, anwenden %s (%s)' % (dz, dx, info['lage']['anwenden'], text))
    for t in ('karte', 'fein'):
        if t in teile: block(t, info)
    info['stand'] = time.strftime('%Y-%m-%d %H:%M')
    os.makedirs(OUT, exist_ok=True); json.dump(info, open(p, 'w'), ensure_ascii=False, indent=1)
    log('FERTIG')
