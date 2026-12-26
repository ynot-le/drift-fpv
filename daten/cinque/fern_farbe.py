# Fernsicht Cinque Torri, Schritt 2: Farbbilder für Umland und fernen Boden aus Sentinel-2 L2A (Copernicus, frei).
# Mac mini: ~/drift/venv/bin/python -I fern_farbe.py [weit] [umland]        (ohne Angabe beide)
# Ausgang (~/drift/roh/cinque/fern/aus): weit.jpg/.bin  (x/z ±40960, 20 m, 4096²),  umland.jpg/.bin (x/z ±8192, 4 m, 4096²),
#          Kontrollbilder in kontrolle/, Kennzahlen in zwischen/farbe_stat.json
# Ablauf:
# 1. Szene S2A_32TQS_20230811 (±41 km: 0,14 % Wolken), Westrand aus S2A_32TPS_20230811 (gleicher Überflug, je Band auf die
#    Hauptkachel angeglichen), Wolken und Wolkenschatten (SCL 3, 8, 9, 10, 60 m erweitert) aus S2A_32TQS_20230821, örtlich angeglichen.
# 2. Entschatten: Die Aufnahme ist um 10:18 UTC bei Sonne 56,6° / 154° (wahr) entstanden. Sen2Cor hat das L2A schon mit dem
#    Geländemodell entzerrt (Rückstrahlung von Wald und Wiese hängt nicht mehr vom Einfallswinkel ab, Steigung ≈ 0, siehe Log).
#    Übrig sind Schlagschatten und sonnenabgewandte Flanken: je Landbedeckung (ESA WorldCover 2021) und Band auf das Verhältnis
#    sonnig/Schatten gehoben und halb mit dem Umfeld gleicher Bedeckung gemischt. So beleuchtet allein die Spielsonne die Hänge.
# 2b. Steile Wände (Neigung über 48–62°) bekommen die Farbe der Fels- und Geröllflächen der Umgebung (der Satellit sieht sie kaum),
#    heller Fels wird leicht warm abgeglichen (Dolomit).
# 3. Farbe so ins Bild legen, dass bodenMaterial (src/berlin.js: entgraut, entschattet, gedeckelt, Grün betont) wieder die
#    gemessene Rückstrahlung ergibt: Umkehr des Shaders mit fester Einordnung grün/nicht grün und gedeckelter Buntheit (fern_lib).
# 4. JPG (Qualität 92) und ASTC 8×8 mit allen Stufen (tools/astc.swift, SHA-1 des JPG am Ende).
import os, sys, json, math, time
import numpy as np
from scipy import ndimage
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_lib as L

Image.MAX_IMAGE_PIXELS = None
S2 = L.FW + 'roh/s2/'; AUS = L.FW + 'aus/'; KON = L.FW + 'kontrolle/'; ZW = L.FW + 'zwischen/'
for d in (AUS, KON, ZW): os.makedirs(d, exist_ok=True)
HAUPT, WEST, ERSATZ = 'S2A_32TQS_20230811_0_L2A', 'S2A_32TPS_20230811_0_L2A', 'S2A_32TQS_20230821_0_L2A'
SONNE_H = 56.59; SONNE_AZ = 153.99 - 2.20            # Gitter-Azimut (Meridiankonvergenz 2,2°)
t0 = time.time()
def log(*a): print(*a, round(time.time() - t0, 1), 's', flush=True)


def lies(sid, teil):
    d = np.load(S2 + sid + '.npz')
    sk, vs = float(d['skala']), float(d['versatz'])
    roh = np.stack([d[f'{teil}_{k}'] for k in ('red', 'green', 'blue', 'nir')], -1)
    gueltig = (roh > 0).all(-1)
    r = roh.astype(np.float32) * sk + vs
    scl = d[f'{teil}_scl'] if f'{teil}_scl' in d.files else None
    return r, gueltig, scl, d[f'{teil}_rahmen']


def wolken(scl, px):
    if scl is None: return None
    w = np.isin(scl, (3, 8, 9, 10))
    return ndimage.binary_dilation(w, iterations=max(1, int(round(60 / px))))


def mosaik(teil, px):
    r, g, scl, rahmen = lies(HAUPT, teil); w = wolken(scl, px); ok = g & ~w if w is not None else g
    rw, gw, sw, _ = lies(WEST, teil); ww = wolken(sw, px); okw = gw & ~ww if ww is not None else gw
    beide = ok & okw
    if beide.sum() > 10000:                                           # gleicher Überflug, eigene Aerosol-Schätzung: je Band angleichen
        fak = np.array([np.median(r[..., k][beide]) / max(np.median(rw[..., k][beide]), 1e-4) for k in range(4)])
        log(teil, 'Westkachel Faktoren', np.round(fak, 4).tolist(), 'aus', int(beide.sum()), 'Punkten'); rw = rw * fak
    neu = ~ok & okw; r[neu] = rw[neu]; ok |= neu
    log(teil, 'Westkachel ergänzt', round(float(neu.mean()) * 100, 2), '%, Rest ohne Wert', round(float((~ok).mean()) * 100, 3), '%')
    re, ge, se, _ = lies(ERSATZ, teil); we = wolken(se, px); oke = ge & ~we if we is not None else ge
    # örtliche Angleichung: Verhältnis der Bänder über gemeinsame klare Bildpunkte, 2 km weich
    beide = ok & oke; sig = 2000 / px
    gew = ndimage.gaussian_filter(beide.astype(np.float32), sig)
    fak = []
    for k in range(4):
        a = ndimage.gaussian_filter(np.where(beide, r[..., k], 0), sig); b = ndimage.gaussian_filter(np.where(beide, re[..., k], 0), sig)
        fak.append(np.where(gew > 1e-3, a / np.maximum(b, 1e-4), 1.0))
    fak = np.clip(np.stack(fak, -1), .6, 1.6)
    neu = ~ok & oke; r[neu] = (re * fak)[neu]; ok |= neu
    log(teil, 'Wolken aus', ERSATZ, round(float(neu.mean()) * 100, 3), '%, Rest', round(float((~ok).mean()) * 100, 4), '%')
    if (~ok).any():
        i = ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True); r = r[tuple(i)]
    return np.clip(r, 0, 1.5), rahmen


# Landbedeckung -> Gruppe für die Entschattung: 0 Wald, 1 Wiese/Strauch, 2 Fels/Geröll, 3 Schnee/Eis, 4 Wasser, 5 Siedlung
GRUPPE = {10: 0, 20: 1, 30: 1, 40: 1, 90: 1, 95: 0, 100: 1, 60: 2, 70: 3, 80: 4, 50: 5}
NAMEN = ['wald', 'wiese', 'fels', 'schnee', 'wasser', 'siedlung']


def entschatten(R, H, px, klasse, name):
    n = L.normalen(ndimage.gaussian_filter(H, .6), px)
    s = L.sonne_vektor(SONNE_AZ, SONNE_H); cosi = (n @ s).astype(np.float32)
    schatten = L.schlagschatten(ndimage.gaussian_filter(H, .6), px, SONNE_AZ, SONNE_H, bis=3500) | (cosi < .05)
    log(name, 'Schatten (Schlagschatten oder abgewandt)', round(float(schatten.mean()) * 100, 2), '%')
    G = np.ones(klasse.shape, np.int8)
    for k, g in GRUPPE.items(): G[klasse == k] = g
    A = R[..., :3].copy(); stat = {}
    for g in range(6):
        m = G == g
        if m.sum() < 2000: continue
        st = {'anteil': round(float(m.mean()), 4)}
        sonnig = m & ~schatten & (cosi > .3); dunkel = m & schatten
        # Prüfung, ob die Hänge schon entzerrt sind: Steigung der Rückstrahlung über cos i (sonnige Punkte)
        if sonnig.sum() > 500:
            cs = cosi[sonnig]; v = R[..., 1][sonnig]
            st['steigung_gruen'] = round(float(np.polyfit(cs, v, 1)[0]), 4); st['mittel_gruen'] = round(float(v.mean()), 4)
        if g in (3, 4) or sonnig.sum() < 500 or dunkel.sum() < 200: stat[NAMEN[g]] = st; continue
        f = np.array([np.median(R[..., k][sonnig]) / max(np.median(R[..., k][dunkel]), 1e-4) for k in range(3)])
        f = np.clip(f, 1, 3); st['schatten_faktor'] = np.round(f, 3).tolist()
        for k in range(3): A[..., k][dunkel] *= f[k]
        stat[NAMEN[g]] = st
    log(name, 'Entschattung', json.dumps(stat))
    # Rest der Schatten halb mit dem Umfeld gleicher Bedeckung (120 m) mischen
    w_sch = ndimage.gaussian_filter(schatten.astype(np.float32), .7) * .5
    for g in range(6):
        m = G == g
        if m.sum() < 2000: continue
        w = (m & ~schatten).astype(np.float32); sw = ndimage.gaussian_filter(w, 120 / px)
        for k in range(3):
            umf = ndimage.gaussian_filter(np.where(m & ~schatten, A[..., k], 0), 120 / px) / np.maximum(sw, 1e-4)
            ok = m & (sw > .02)
            A[..., k][ok] = (A[..., k] * (1 - w_sch) + umf * w_sch)[ok]
    return np.clip(A, 0, 1.2), G, cosi, schatten, stat


def felswand(A, H, px, G, name):
    """Steile Wände (Neigung über 48–62°) in Felsfarbe: Von oben sieht der Satellit an einer Wand nur wenige Bildpunkte, oft mit der Farbe
    des Walds darunter oder im Schatten; über die Wand gezogen gäbe das grüne oder schwarze Wände. Felsfarbe = Mittel der Fels- und
    Geröllpunkte (WorldCover 60) im Umkreis von rund 300 m, die Helligkeit des Bilds bleibt abgeschwächt erhalten."""
    gz, gx = np.gradient(ndimage.gaussian_filter(H.astype(np.float64), .7), px)
    neig = np.degrees(np.arctan(np.hypot(gx, gz)))
    w = (L.smooth(48, 62, neig) * ~np.isin(G, (3, 4))).astype(np.float32)
    quelle = ((G == 2) & (neig < 45)).astype(np.float32)
    if quelle.sum() < 100: return A
    sg = 300 / px; nw = ndimage.gaussian_filter(quelle, sg)
    global_ = np.median(A[quelle > 0], 0)
    fels = np.stack([ndimage.gaussian_filter(A[..., k] * quelle, sg) for k in range(3)], -1) / np.maximum(nw, 1e-4)[..., None]
    g = L.smooth(.02, .2, nw)[..., None]; fels = fels * g + global_ * (1 - g)
    lA = A @ L.LUM; lf = np.maximum(fels @ L.LUM, 1e-4)
    ziel = fels * np.clip((lA / lf) ** .4, .75, 1.25)[..., None]
    log(name, 'Felswände: Anteil', round(float((w > .5).mean()) * 100, 2), '%, Felsfarbe (Mittel)', np.round(global_, 3).tolist())
    return A * (1 - w[..., None]) + ziel * w[..., None]


def bewerten(A, G):
    """Farbgebung für klaren Sommertag: Vegetation etwas satter, Weißabgleich auf hellen, leicht warmen Dolomit (1,05 : 1 : 0,91)."""
    l = (A @ L.LUM)[..., None]
    sat = np.where((G == 0) | (G == 1), 1.06, 1.0)[..., None]
    A = l + (A - l) * sat
    # heller Fels (Dolomit) soll leicht warmgrau sein: Mittel der hellen Felspunkte auf (1.03, 1.0, .94) · Helligkeit ziehen (halb)
    m = (G == 2) & (l[..., 0] > .15)
    if m.sum() > 1000:
        mittel = np.median(A[m], 0); soll = np.array([1.05, 1.0, .91]) * float(mittel @ L.LUM)
        A = A * (1 + .7 * (soll / np.maximum(mittel, 1e-4) - 1))
    return np.clip(A, 0, 1)


def speichern(A, name, q=93):
    T, K = L.shader_umkehren(A)
    a = (L.srgb(T) * 255 + .5).clip(0, 255).astype(np.uint8)
    jpg = AUS + name + '.jpg'; Image.fromarray(a).save(jpg, quality=q, subsampling=0, optimize=True)
    k = max(1, a.shape[0] // 1024)
    Image.fromarray(a[::k, ::k]).save(KON + name + '_textur.jpg', quality=88)
    # wie das Spiel es zeigt (Albedo vor Licht und Dunst), gegen das Ziel
    Ts = ndimage.zoom(T, (1 / k, 1 / k, 1), order=1) if k > 1 else T; As = ndimage.zoom(A, (1 / k, 1 / k, 1), order=1) if k > 1 else A
    R, st = L.shader_pruefen(Ts, As)
    b = lambda x: (L.srgb(np.clip(x * 2.2, 0, 1)) * 255).astype(np.uint8)
    Image.fromarray(np.concatenate([b(As), b(R)], 1)).save(KON + name + '_ziel_spiel.jpg', quality=85)
    log(name, 'Shader-Prüfung', st, 'grün', round(float(K.mean()), 3))
    log(name, 'JPG', os.path.getsize(jpg) >> 10, 'KB', L.astc_packen(jpg, AUS + name + '.bin'), 'bin', os.path.getsize(AUS + name + '.bin') >> 10, 'KB')
    return st


def kontrolle(R, A, name):
    def b(x): return (L.srgb(np.clip(x * 2.2, 0, 1)) * 255).astype(np.uint8)
    h = min(1024, R.shape[0]); k = max(1, R.shape[0] // h)
    Image.fromarray(np.concatenate([b(R[::k, ::k, :3]), b(A[::k, ::k])], 1)).save(KON + name + '_vorher_nachher.jpg', quality=85)


def weit():
    R, rahmen = mosaik('weit', 20)
    x0s, y0s, x1s, y1s, s = rahmen                                    # UTM des Fensters, 20 m
    # Spielrechteck x/z ±40960 -> Fenster: Spalte = (x + E0 - x0s) / 20 - .5 (ganzzahliger Versatz)
    c0 = int(round((-40960 + L.E0 - x0s) / 20)); r0 = int(round((y1s - (L.N0 + 40960)) / 20))
    R = R[r0:r0 + 4096, c0:c0 + 4096]; assert R.shape[:2] == (4096, 4096), R.shape
    X, Z = L.gitter(-40960, -40960, 20.0, 4096)
    H = L.Hoehen(umland=False).hoehe(X, Z); log('weit Höhen', np.nanmin(H), np.nanmax(H))
    np.save(ZW + 'weit_hoehe.npy', H)
    K = L.worldcover(X, Z)
    A, G, cosi, sch, st = entschatten(R, H, 20.0, K, 'weit')
    A = bewerten(felswand(A, H, 20.0, G, 'weit'), G); np.save(ZW + 'weit_albedo.npy', A.astype(np.float16)); np.save(ZW + 'weit_gruppe.npy', G)
    kontrolle(R, A, 'weit')
    st['shader'] = speichern(A, 'weit')
    return st


def umland():
    R, rahmen = mosaik('nah', 10)
    x0s, y0s, x1s, y1s, s = rahmen
    # Albedo auf dem 10-m-Gitter des Fensters, dann auf 4 m (x/z ±8192) umrechnen
    n, m = R.shape[:2]
    X, Z = L.gitter(x0s - L.E0, L.N0 - y1s, 10.0, n, m)
    H = L.Hoehen().hoehe(X, Z); log('umland Höhen', np.nanmin(H), np.nanmax(H))
    K = L.worldcover(X, Z)
    A, G, cosi, sch, st = entschatten(R, H, 10.0, K, 'umland')
    A = bewerten(felswand(A, H, 10.0, G, 'umland'), G)
    kontrolle(R, A, 'umland10')
    # auf 4 m: Pixelmitte x = -8192 + 4 (j + ½) -> Spalte im 10-m-Fenster
    g = -8192 + 4 * (np.arange(4096) + .5)
    cc = (g + L.E0 - x0s) / 10 - .5; rr = (y1s - (L.N0 - g)) / 10 - .5
    RR, CC = np.meshgrid(rr, cc, indexing='ij')
    A4 = np.stack([ndimage.map_coordinates(A[..., k].astype(np.float32), [RR, CC], order=3, mode='nearest') for k in range(3)], -1)
    A4 = np.clip(A4, 1e-4, 1)
    np.save(ZW + 'umland_albedo.npy', A4.astype(np.float16))
    st['shader'] = speichern(A4, 'umland')
    return st


if __name__ == '__main__':
    was = sys.argv[1:] or ['weit', 'umland']
    stat = {}
    if os.path.exists(ZW + 'farbe_stat.json'): stat = json.load(open(ZW + 'farbe_stat.json'))
    for w in was: stat[w] = dict(weit=weit, umland=umland)[w]()
    json.dump(stat, open(ZW + 'farbe_stat.json', 'w'), indent=1)
    log('FERTIG')
