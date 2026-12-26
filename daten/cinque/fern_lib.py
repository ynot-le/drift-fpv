# Gemeinsames der Fernsicht Cinque Torri (Mac mini): Rahmen, Höhen aus allen Quellen, Erdkrümmung, Hilfen.
# Rahmen aus ~/drift/roh/cinque/RAHMEN.json (Baustein Rahmen und Gelände): EPSG:32632, x = E − 732600, z = 5154900 − N, y = H − 2100.
# Höhen (H über Meer) nach Güte: gelaende/dgm_umland.tif (5 m, x/z ±8000, Baustein Gelände) > TINITALY 1.1 (10 m, INGV, WCS-Blöcke)
#   > Copernicus DEM GLO-30 (30 m, Oberflächenmodell). Übergänge weich (Gewichte über den Abstand zum Rand der besseren Quelle).
import os, json, glob, math
import numpy as np
from scipy import ndimage

ROH = os.path.expanduser('~/drift/roh/cinque/'); FW = ROH + 'fern/'
RAHMEN = json.load(open(ROH + 'RAHMEN.json'))
E0, N0, H0 = (float(RAHMEN['ursprung'][k]) for k in ('E', 'N', 'H'))
RASTER = RAHMEN['raster']; RECHT = RAHMEN['rechteck']
LOCH = float(RASTER['x1'])                      # Rasterrand (Chebyshev), innen zeichnet das Spielgelände
KREIS = 6000.0                                  # Grenze Hauptdurchgang / Hintergrund (um x 0, z 0)
KR = 0.87 / (2 * 6371000.0)                     # Erdkrümmung mit Refraktion k = 0,13 (wie Teufelsberg)
RAMPE = 600.0                                   # Krümmung wächst vom Rasterrand über 600 m auf den vollen Wert (kein Sprung am Rand)
# Baumring (Nachbesserung 24.12., fern_baumring.py): Einzelbäume hinter dem Rasterrand, voll dicht bis 200 m, bis 650 m ausgeblendet. Der Kronenteppich
# des Umlands (fern_umland.py) wächst im selben Band erst an (200 → 700 m), vorher begann er 10–50 m hinter dem Rand
BAUMRING = dict(voll=200.0, ende=650.0, teppich=(200.0, 700.0))
R_MAX = max(math.hypot(a, b) for a in (RECHT['x0'], RECHT['x1']) for b in (RECHT['z0'], RECHT['z1'])) # weiteste Ecke des Kartenrands


def kruemmung(x, z):
    """Absenkung (m) durch Erdkrümmung, Bezug Kartenmitte. Am Rasterrand 0, nach 600 m voll (x² + z²) · k."""
    x = np.asarray(x, np.float64); z = np.asarray(z, np.float64)
    d = np.maximum(np.abs(x), np.abs(z)) - LOCH
    w = np.clip(d / RAMPE, 0, 1); w = w * w * (3 - 2 * w)
    return (x * x + z * z) * KR * w


def utm(x, z):
    return np.asarray(x, np.float64) + E0, N0 - np.asarray(z, np.float64)


def glatt(w):
    w = np.clip(w, 0, 1); return w * w * (3 - 2 * w)


class Hoehen:
    """hoehe(x, z) -> H über Meer (float32), vektoriell. quelle(x, z) -> 0 dgm_umland, 1 TINITALY, 2 COP (für Kontrollbilder)."""
    def __init__(self, umland=True, tin=True, ausgabe=True):
        import rasterio
        self.teile = []
        # TINITALY-Mosaik aus den 8-km-Blöcken (E 688–776 km, N 5112–5200 km), 10 m, Zeile 0 = Norden
        self.tin = None
        if tin:
            bl = sorted(glob.glob(FW + 'roh/tin/tin_*.tif'))
            if bl:
                es = sorted({int(os.path.basename(b).split('_')[1]) for b in bl}); ns = sorted({int(os.path.basename(b).split('_')[2][:-4]) for b in bl})
                e0, n1 = es[0] * 1000, (ns[-1] + 8) * 1000
                T = np.full(((ns[-1] - ns[0] + 8) * 100, (es[-1] - es[0] + 8) * 100), np.nan, np.float32)
                for b in bl:
                    e, n = int(os.path.basename(b).split('_')[1]), int(os.path.basename(b).split('_')[2][:-4])
                    with rasterio.open(b) as d:
                        a = d.read(1).astype(np.float32); a[a < -1000] = np.nan
                        tr = d.transform
                    r0 = int(round((n1 - tr.f) / 10)); c0 = int(round((tr.c - e0) / 10))
                    T[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a
                self.tin = dict(a=T, e0=e0, n1=n1, s=10.0)
                gueltig = np.isfinite(T)
                # Gewicht: 1 ab 1,5 km Abstand zur nächsten Lücke bzw. zum Rand, weich auf 0
                rand = np.zeros_like(gueltig); rand[1:-1, 1:-1] = gueltig[1:-1, 1:-1]
                d = ndimage.distance_transform_edt(rand) * 10.0
                self.tin['w'] = glatt(d / 1500.0).astype(np.float32)
                self.tin['a'] = np.where(gueltig, T, 0).astype(np.float32)
                if ausgabe: print('TINITALY', T.shape, 'gültig', round(float(gueltig.mean()), 3), flush=True)
        # COP-DEM GLO-30, zwei Gradkacheln (lon 11–13, lat 46–47)
        cop = sorted(glob.glob(FW + 'roh/cop/*.tif'))
        self.cop = []
        for c in cop:
            with rasterio.open(c) as d:
                self.cop.append(dict(a=d.read(1).astype(np.float32), t=d.transform))
        from pyproj import Transformer
        self.nach_geo = Transformer.from_crs(32632, 4326, always_xy=True)
        # Baustein Gelände: dgm_umland.tif (Wert = y = H − 2100), x/z ±8000, 5 m, Pixelmitte = Vielfache von 5 m + 2,5?
        self.um = None
        p = ROH + 'gelaende/dgm_umland.tif'
        if umland and os.path.exists(p):
            with rasterio.open(p) as d:
                a = d.read(1).astype(np.float32); tr = d.transform
            a[~np.isfinite(a) | (a < -3000)] = np.nan
            # Pixelmitte von Zeile 0 / Spalte 0 in Spielkoordinaten. Die Datei kann in UTM (E, N) oder in Spielkoordinaten (x, −z, Norden oben)
            # georeferenziert sein; Zeilen laufen in beiden Fällen nach Süden (+z)
            s = tr.a
            if abs(tr.c) > 1e5: x0, z0 = tr.c + tr.a / 2 - E0, N0 - (tr.f + tr.e / 2)
            elif tr.e < 0: x0, z0 = tr.c + tr.a / 2, -(tr.f + tr.e / 2)
            else: x0, z0 = tr.c + tr.a / 2, tr.f + tr.e / 2
            g = np.isfinite(a); rand = np.zeros_like(g); rand[1:-1, 1:-1] = g[1:-1, 1:-1]
            w = glatt(ndimage.distance_transform_edt(rand) * s / 400.0).astype(np.float32)
            self.um = dict(a=np.where(g, a + H0, 0).astype(np.float32), x0=x0, z0=z0, s=s, w=w)
            if ausgabe: print('dgm_umland', a.shape, 'x0', x0, 'z0', z0, 's', s, 'gültig', round(float(g.mean()), 3), flush=True)

    def _cop(self, x, z):
        E, N = utm(x, z); lon, lat = self.nach_geo.transform(E, N)
        h = np.full(np.shape(x), np.nan, np.float32)
        for c in self.cop:
            t = c['t']; col = (lon - t.c) / t.a - .5; row = (lat - t.f) / t.e - .5
            ok = (col >= 0) & (col <= c['a'].shape[1] - 1) & (row >= 0) & (row <= c['a'].shape[0] - 1)
            if ok.any(): h[ok] = ndimage.map_coordinates(c['a'], [row[ok], col[ok]], order=1, mode='nearest')
        return h

    def hoehe(self, x, z, mit_quelle=False):
        """Gewichtet: dgm_umland, wo es weiter als 400 m von seinem Rand weg ist, sonst TINITALY (1,5 km vom Rand), sonst COP-DEM."""
        x = np.asarray(x, np.float64); z = np.asarray(z, np.float64); form = x.shape; x = x.ravel(); z = z.ravel()
        h = np.zeros(x.shape); rest = np.ones(x.shape); q = np.zeros(x.shape)
        if self.um is not None:
            u = self.um; r = (z - u['z0']) / u['s']; c = (x - u['x0']) / u['s']
            ok = (r >= 0) & (r <= u['a'].shape[0] - 1) & (c >= 0) & (c <= u['a'].shape[1] - 1)
            w = np.zeros(x.shape); w[ok] = ndimage.map_coordinates(u['w'], [r[ok], c[ok]], order=1)
            hu = np.zeros(x.shape); hu[ok] = ndimage.map_coordinates(u['a'], [r[ok], c[ok]], order=1)
            h += w * hu; rest = 1 - w
        i = np.nonzero(rest > 1e-6)[0]
        if self.tin is not None and len(i):
            E, N = utm(x[i], z[i]); t = self.tin
            r = (t['n1'] - N) / t['s'] - .5; c = (E - t['e0']) / t['s'] - .5
            ok = (r >= 0) & (r <= t['a'].shape[0] - 1) & (c >= 0) & (c <= t['a'].shape[1] - 1)
            w = np.zeros(len(i)); w[ok] = ndimage.map_coordinates(t['w'], [r[ok], c[ok]], order=1)
            ht = np.zeros(len(i)); ht[ok] = ndimage.map_coordinates(t['a'], [r[ok], c[ok]], order=1)
            h[i] += rest[i] * w * ht; q[i] += rest[i] * w; rest[i] *= 1 - w
        i = np.nonzero(rest > 1e-6)[0]
        if len(i):
            hc = self._cop(x[i], z[i]).astype(np.float64)
            if np.isnan(hc).any(): hc[np.isnan(hc)] = np.nanmean(hc) if np.isfinite(hc).any() else 1500.0
            h[i] += rest[i] * hc; q[i] += rest[i] * 2
        h = h.reshape(form).astype(np.float32)
        return (h, q.reshape(form)) if mit_quelle else h


_WC = {}


def worldcover(x, z):
    """ESA WorldCover 2021 (10 m, CC BY 4.0) an Spielpunkten: Klasse (10 Baum, 20 Strauch, 30 Gras, 40 Acker, 50 bebaut, 60 karg, 70 Schnee/Eis, 80 Wasser, 90 Feuchtgebiet, 100 Moos)."""
    if not _WC:
        d = np.load(FW + 'roh/wc/worldcover_2021.npz'); _WC.update(k=d['klasse'], lon0=float(d['lon0']), lat0=float(d['lat0']), s=float(d['schritt']))
        from pyproj import Transformer
        _WC['tr'] = Transformer.from_crs(32632, 4326, always_xy=True)
    x = np.asarray(x, np.float64); z = np.asarray(z, np.float64); k = _WC['k']
    E, N = utm(x.ravel(), z.ravel()); lon, lat = _WC['tr'].transform(E, N)
    c = np.clip(((lon - _WC['lon0']) / _WC['s']).astype(np.int64), 0, k.shape[1] - 1)
    r = np.clip(((_WC['lat0'] - lat) / _WC['s']).astype(np.int64), 0, k.shape[0] - 1)
    return k[r, c].reshape(x.shape)


def gitter(x0, z0, s, n, m=None):
    """Pixelmitten eines Rasters: Zeile i -> z = z0 + s (i + ½), Spalte j -> x = x0 + s (j + ½)."""
    m = m or n
    gx = x0 + s * (np.arange(m) + .5); gz = z0 + s * (np.arange(n) + .5)
    return np.meshgrid(gx, gz)


def normalen(H, s):
    """Normalen (Spiel: x Ost, y oben, z Süd) aus einem Höhenraster (Zeile = +z)."""
    gz, gx = np.gradient(H.astype(np.float64), s)
    n = np.stack([-gx, np.ones_like(gx), -gz], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True)


def sonne_vektor(azimut_gitter, hoehe):
    a, h = math.radians(azimut_gitter), math.radians(hoehe)
    return np.array([math.sin(a) * math.cos(h), math.sin(h), -math.cos(a) * math.cos(h)])


def schlagschatten(H, s, azimut_gitter, hoehe, bis=4000.0):
    """1 = im Schlagschatten (Strahl zur Sonne trifft Gelände), Raster H (Zeile = +z), Schrittweite s."""
    a = math.radians(azimut_gitter); dx, dz = math.sin(a), -math.cos(a); t = math.tan(math.radians(hoehe))
    schatten = np.zeros(H.shape, bool); n = int(bis / s)
    hmax = float(np.nanmax(H))
    for k in range(1, n + 1):
        sx, sz = dx * k, dz * k
        V = ndimage.shift(H, (-sz, -sx), order=1, mode='nearest', prefilter=False)
        schatten |= V > H + k * s * t + 0.5
        if (H + k * s * t).min() > hmax: break
    return schatten


def augen_decke(n=5, y=760.0):
    """Augenpunkte für die Sichtbarkeit: n × n über das fliegbare Rechteck, in Spiel-y knapp über der Decke (y 700).
    Was aus tieferer Lage sichtbar ist, ist es von senkrecht darüber auch (Höhenfeld): die Decke reicht."""
    return [(x, y, z) for x in np.linspace(RECHT['x0'], RECHT['x1'], n) for z in np.linspace(RECHT['z0'], RECHT['z1'], n)]


def sichtbar(H, x0, s, augen, bis, toleranz=2.0, rand=3):
    """Sichtbarkeit je Zelle von irgendeinem Auge aus (Strahlen ab jedem Auge, Höhenwinkel gegen das bisherige Maximum).
    H: Höhen im Spiel-y mit Erdkrümmung, Zeile = z, Spalte = x, erste Zelle bei x0/z0 = x0, Schritt s. augen: (x, y, z) im Spiel.
    toleranz: m unter der Sichtlinie gelten noch als sichtbar; rand: Zellen Saum um alles Sichtbare."""
    n = H.shape[0]; V = np.zeros(H.shape, bool)
    d = np.arange(s * .75, bis, s * .75); nz = int(math.ceil(2 * math.pi * bis / s))
    for ex, ey, ez in augen:
        for a0 in range(0, nz, 256):
            az = 2 * math.pi * np.arange(a0, min(nz, a0 + 256)) / nz
            x = ex + np.sin(az)[:, None] * d[None]; z = ez - np.cos(az)[:, None] * d[None]
            fi = (z - x0) / s; fj = (x - x0) / s
            drin = (fi >= 0) & (fi <= n - 1.001) & (fj >= 0) & (fj <= n - 1.001)
            i0 = np.clip(np.floor(fi).astype(np.int64), 0, n - 2); j0 = np.clip(np.floor(fj).astype(np.int64), 0, n - 2)
            u = np.clip(fi - i0, 0, 1); v = np.clip(fj - j0, 0, 1)
            h = (H[i0, j0] * (1 - u) * (1 - v) + H[i0 + 1, j0] * u * (1 - v) + H[i0, j0 + 1] * (1 - u) * v + H[i0 + 1, j0 + 1] * u * v)
            w = (h - ey) / d[None]
            vor = np.maximum.accumulate(np.concatenate([np.full((len(az), 1), -1e9), w[:, :-1]], 1), axis=1)
            sb = (w + toleranz / d[None] >= vor) & drin
            V[np.rint(fi[sb]).astype(np.int64).clip(0, n - 1), np.rint(fj[sb]).astype(np.int64).clip(0, n - 1)] = True
    if rand: V = ndimage.binary_dilation(V, iterations=rand)
    return V


def srgb(l):
    l = np.clip(l, 0, 1); return np.where(l <= .0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - .055)


def linear(c):
    c = np.clip(c, 0, 1); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


LUM = np.array([.2126, .7152, .0722])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def boden_shader(T, grob=None):
    """Vorwärtsmodell von bodenMaterial (src/berlin.js, ohne Maske, ohne Nahdetail): Texturfarbe linear -> Albedo (diffuseColor)."""
    foto = T.astype(np.float64); grob = foto if grob is None else grob
    hell = grob @ LUM; gG = 1 - smooth(.045, .17, hell)
    gruen = smooth(0, .05, (foto[..., 1] - np.maximum(foto[..., 0] * .98, foto[..., 2])) / (foto.sum(-1) + .02))
    grau = foto @ LUM; bunt = (foto.max(-1) - foto.min(-1)) / (grau + .02)
    f = ((1 - gruen) * (.3 + .55 * smooth(.3, .9, bunt)))[..., None]
    foto = foto * (1 - f) + (grau[..., None] * np.array([1.03, 1, .95])) * f
    l = (foto @ LUM)[..., None]
    ent = (l * np.array([1.02, 1, .95])) * (1 - .45) + foto * .45
    c = foto * (1 - gG[..., None]) + (ent * 1.25 + .004) * gG[..., None]
    lc = np.maximum(c @ LUM, 1e-3)[..., None]
    c = c * (.64 * lc ** .13) * np.array([.955, 1, 1.055])
    return c * (1 + (np.array([1.12, 1.18, .86]) - 1) * gruen[..., None])


def shader_umkehren(A, kappe=1.8, schritte=5):
    """Texturfarbe T (linear) so, dass bodenMaterial ≈ A (Ziel-Albedo, linear) zeigt, aber ohne Ausreißer:
    Grün/nicht grün wird aus dem geglätteten Ziel entschieden und in der Textur mit Abstand zur Schwelle festgehalten (kein Kippen
    zwischen Nachbarn), die Buntheit wird höchstens kappe-fach der des Ziels angehoben (sonst glühen braune Wälder orange)."""
    A = np.clip(A.astype(np.float64), 1e-4, .9)
    As = ndimage.gaussian_filter(A, (1.2, 1.2, 0))
    q = (As[..., 1] - np.maximum(.98 * As[..., 0], As[..., 2])) / (As.sum(-1) + .02)
    K = (q > .012).astype(np.float64)
    G = np.array([1.12, 1.18, .86]); W1 = np.array([1.03, 1, .95]); W2 = np.array([1.02, 1, .95]); W3 = np.array([.955, 1, 1.055])
    B = A / ((1 + (G - 1) * K[..., None]) * W3)
    lE = ((B @ LUM) / .64) ** (1 / 1.13)
    E = B / (.64 * lE[..., None] ** .13)
    lA = A @ LUM; sA = np.linalg.norm(A / lA[..., None] - 1, axis=-1)
    T = E.copy()
    for _ in range(schritte):
        hell = ndimage.gaussian_filter(T @ LUM, 3.0)
        gG = 1 - smooth(.045, .17, hell)
        l1 = (lE - .004 * gG) / (1 + .25 * gG)
        F1 = (E - gG[..., None] * (.6875 * l1[..., None] * W2 + .004)) / (1 - .4375 * gG)[..., None]
        lT = np.maximum(T @ LUM, 1e-4); bunt = (T.max(-1) - T.min(-1)) / (lT + .02)
        f = (1 - K) * (.3 + .55 * smooth(.3, .9, bunt))
        Tn = (F1 - (f * l1)[..., None] * W1) / (1 - f)[..., None]
        # Buntheit deckeln
        ln = np.maximum(Tn @ LUM, 1e-4); rel = Tn / ln[..., None] - 1; sT = np.linalg.norm(rel, axis=-1)
        fak = np.minimum(1, (kappe * sA + .03) / np.maximum(sT, 1e-6))
        Tn = ln[..., None] * (1 + rel * fak[..., None])
        # Einordnung festhalten: grün mit q ≥ 0,06, sonst q ≤ −0,005 (Helligkeit bleibt)
        r, g, b = Tn[..., 0], Tn[..., 1], Tn[..., 2]; m = np.maximum(.98 * r, b); s = r + b + .02
        g_gruen = (.06 * s + m) / .94; g_nicht = (-.005 * s + m) / 1.005
        g2 = np.where(K > .5, np.maximum(g, g_gruen), np.minimum(g, g_nicht))
        Tn = np.stack([r, g2, b], -1); Tn *= (ln / np.maximum(Tn @ LUM, 1e-4))[..., None]
        T = np.clip(Tn, 0, 1)
    return T.astype(np.float32), K


def shader_pruefen(T, A):
    """Vorwärts gerechnet: wie weit liegt das Spiel (bodenMaterial) vom Ziel? Mittlere Abweichung der Helligkeit und der Farbe."""
    R = boden_shader(T.astype(np.float64), ndimage.gaussian_filter(T.astype(np.float64), (3, 3, 0)))
    lR, lA = R @ LUM, np.maximum(A @ LUM, 1e-4)
    return R, dict(hell_median=round(float(np.median(lR / lA)), 3), hell_p10_p90=[round(float(np.percentile(lR / lA, p)), 3) for p in (10, 90)],
                   farbe_median=round(float(np.median(np.linalg.norm(R / lR[..., None] - A / lA[..., None], axis=-1))), 3))


def astc_packen(jpg, binf, block=8):
    """JPG -> ASTC (tools/astc.swift wie Teufelsberg), am Ende SHA-1 des JPG."""
    import subprocess, hashlib
    werkzeug = FW + 'astc'
    quelle = os.path.expanduser('~/drift/wt/cinque/tools/astc.swift')
    if not os.path.exists(werkzeug) or os.path.getmtime(werkzeug) < os.path.getmtime(quelle):
        subprocess.run(['swiftc', '-O', quelle, '-o', werkzeug], check=True)
    out = subprocess.run([werkzeug, str(block), jpg, binf], check=True, capture_output=True, text=True).stdout.strip()
    with open(binf, 'ab') as o: o.write(hashlib.sha1(open(jpg, 'rb').read()).digest())
    return out
