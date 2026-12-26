# Retusche der Luftbilder unter den Industrieanlagen (Abschnitt boden/ im Vertrag): Was der Baustein Anlagen als 3D-Modell baut
# (Hochoefen, Winderhitzer, Bunker, Rohrbruecken, Gasometer ...), soll im Boden nicht ein zweites Mal als Dach oder Rohr erscheinen.
# Grundflaechen aus ~/drift/roh/duisburg/anlagen/grundrisse.json ([{name, umriss:[[x,z],...], art:"beton"|"schotter"|"rost", loch?}]).
# Eine Flaeche in einer groesseren gilt als Loch (Luftbild bleibt), ausser "loch": false.
# Fuellung (alle Flaechen gemeinsam, damit kein Flickenteppich entsteht):
#   1. Grundfarbe: normierte Faltung ueber besonnten, kahlen Boden (ausserhalb aller Grundflaechen + 0,4 m, DOM1 - DGM1 unter 1,5 m,
#      nicht gruen, heller als das 35. Perzentil), auf 2-m-Gitter, kleinste tragfaehige Weite zuerst (2 bis 64 m).
#   2. Koernung: Hochpass der Helligkeit (Bild minus Weichzeichnung 2 m) von besonntem Boden 30 bis 400 m daneben (zufaelliger, fester
#      Versatz je Flaeche, erster passender aus 64 Vorschlaegen). So bleibt echtes Schotterkorn, auch mitten im Werk.
#   3. Farbe nach Art: beton halb entsaettigt, schotter wie die Umgebung, rost leicht rotbraun.
#   4. Kante weich ueber 0,6 m.
# Nicht echt: die gefuellten Flaechen (Summe steht im Protokoll und in docs/QUELLEN-duisburg.md).
import os, json, numpy as np
from scipy.ndimage import gaussian_filter, binary_dilation, distance_transform_edt, map_coordinates
from rasterio.features import rasterize
from rasterio.enums import MergeAlg
from shapely.strtree import STRtree
from affine import Affine
from shapely.geometry import Polygon
from umrechnung import E0, N0, H0

GR = os.path.expanduser('~/drift/roh/duisburg/anlagen/grundrisse.json')
NPZ = os.path.expanduser('~/drift/roh/duisburg/zwischen/hoehen.npz')
VERSATZ = [(70, 0), (0, 70), (-70, 0), (0, -70), (50, 50), (-50, 50), (50, -50), (-50, -50), (110, 30), (-30, 110), (-110, -30), (30, -110), (140, 0), (0, 140), (-140, 0), (0, -140)]


def _grob(a, f):
    """Blockmittel f x f (Rand mit dem letzten Wert aufgefuellt)."""
    if f == 1: return a.astype(np.float32)
    h, w = a.shape[:2]; H2, W2 = -(-h // f) * f, -(-w // f) * f
    a = np.pad(a, [(0, H2 - h), (0, W2 - w)] + [(0, 0)] * (a.ndim - 2), mode='edge')
    return a.reshape(H2 // f, f, W2 // f, f, *a.shape[2:]).mean((1, 3)).astype(np.float32)


def grundrisse_laden():
    if not os.path.exists(GR): print('  keine anlagen/grundrisse.json: Boden ohne Retusche', flush=True); return []
    G = [g for g in json.load(open(GR)) if len(g.get('umriss', [])) >= 3]
    print('  Grundrisse der Anlagen:', len(G), flush=True); return G


def _ndom(x0, z0, px, H, W):
    M = np.load(NPZ); EW, NN = int(M['EW']), int(M['NN'])
    X = x0 + (np.arange(W) + .5) * px; Z = z0 + (np.arange(H) + .5) * px
    ci = (E0 + X - EW) - .5; rj = (NN - (N0 - Z)) - .5
    nd_ = (M['dom'] - M['dgm']).astype(np.float32)
    out = np.empty((H, W), np.float32)
    for j0 in range(0, H, 1024):
        jj = np.arange(j0, min(H, j0 + 1024))
        R_, C_ = np.meshgrid(rj[jj], ci, indexing='ij')
        out[jj] = map_coordinates(nd_, [R_, C_], order=1, mode='nearest')
    return out


def retusche(bild, x0, z0, px, G, name='', rand=.4, seed=11):
    """bild: uint8 H x W x 3, erste Zeile = z0, px Meter je Bildpunkt. Aendert bild an Ort und Stelle, gibt die Maske zurueck."""
    H, W = bild.shape[:2]; rng = np.random.default_rng(seed)
    polys = [(Polygon(g['umriss']).buffer(0), g.get('art', 'schotter')) for g in G]; loch = [g.get('loch') for g in G]
    rahmen = Polygon([(x0, z0), (x0 + W * px, z0), (x0 + W * px, z0 + H * px), (x0, z0 + H * px)])
    behalten = [k for k, p in enumerate(polys) if not p[0].is_empty and p[0].intersects(rahmen)]
    polys = [polys[k] for k in behalten]; loch = [loch[k] for k in behalten]
    if not polys: return np.zeros((H, W), bool)
    baum = STRtree([p for p, _ in polys]); innen = set()
    for k, (p, _) in enumerate(polys):
        if loch[k] is True or loch[k] is None and any(j != k and polys[j][0].area > p.area and polys[j][0].contains(p.representative_point())
                                                      for j in baum.query(p)): innen.add(k)          # "loch": true/false in der Datei geht vor
    # Arbeitsausschnitt: Huelle aller Flaechen + 120 m (Quelle fuer Farbe und Korn)
    b0 = min(p.bounds[0] for p, _ in polys) - 120; b1 = min(p.bounds[1] for p, _ in polys) - 120
    b2 = max(p.bounds[2] for p, _ in polys) + 120; b3 = max(p.bounds[3] for p, _ in polys) + 120
    i0, i1 = max(0, int((b0 - x0) / px)), min(W, int((b2 - x0) / px) + 1); j0, j1 = max(0, int((b1 - z0) / px)), min(H, int((b3 - z0) / px) + 1)
    h, w = j1 - j0, i1 - i0; tr = Affine(px, 0, x0 + i0 * px, 0, px, z0 + j0 * px)
    nummer = rasterize([(p.buffer(rand), k + 1) for k, (p, _) in enumerate(polys)], (h, w), transform=tr, fill=0, dtype='int32')
    # grundrisse.json kennt keine Loecher: Innenringe stehen als eigene Flaechen darin (am 24.12.: 74 von 177, davon 63 in der
    # groessten Flaeche, meist bewachsene Bunkertaschen). Darum gerade-ungerade-Regel: Ein Bildpunkt wird gefuellt, wenn er in einer ungeraden Zahl von Flaechen liegt.
    ringe = [p.buffer(-rand) if k in innen else p.buffer(rand) for k, (p, _) in enumerate(polys)]
    zahl = rasterize([(r, 1) for r in ringe if not r.is_empty], (h, w), transform=tr, fill=0, dtype='int32', merge_alg=MergeAlg.add)
    alle = zahl % 2 == 1
    ndom = _ndom(x0 + i0 * px, z0 + j0 * px, px, h, w)
    f = bild[j0:j1, i0:i1].astype(np.float32) / 255; L = f @ np.array([.2126, .7152, .0722], np.float32)
    hoch = L - gaussian_filter(L, 2 / px)                                   # Koernung (Hochpass 2 m)
    gruen = f[..., 1] - (f[..., 0] + f[..., 2]) / 2 > .02
    boden = ~binary_dilation(alle, iterations=max(1, int(.4 / px))) & (ndom < 1.5) & ~gruen
    quelle = boden & (L > np.percentile(L[boden], 35))                      # besonnt, ohne Schlagschatten
    # 1. Grundfarbe auf 2-m-Gitter
    fg = max(1, int(round(2 / px))); pg = px * fg
    qf = quelle.astype(np.float32); tg = _grob(f * qf[..., None], fg); wg = _grob(qf, fg)
    voll = np.full(tg.shape, np.nan, np.float32)
    for sig in (2, 4, 8, 16, 32, 64):
        wv = gaussian_filter(wg, sig / pg)
        v = np.stack([gaussian_filter(tg[..., c], sig / pg) for c in range(3)], -1) / np.maximum(wv, 1e-6)[..., None]
        neu = np.isnan(voll[..., 0]) & (wv > .04); voll[neu] = v[neu]
    voll = np.where(np.isnan(voll), np.nanmedian(voll.reshape(-1, 3), 0), voll)
    jj, ii = np.nonzero(alle)
    basis = np.stack([map_coordinates(voll[..., c], [(jj + .5) / fg - .5, (ii + .5) / fg - .5], order=1, mode='nearest') for c in range(3)], -1)
    # 2. Koernung: je Flaeche 64 feste Versaetze 30..400 m, erster mit besonntem Boden an der Quelle
    n = len(polys); r_ = rng.uniform(30, 400, (n + 1, 64)); a_ = rng.uniform(0, 2 * np.pi, (n + 1, 64))
    dj = np.round(r_ * np.sin(a_) / px).astype(np.int64); di = np.round(r_ * np.cos(a_) / px).astype(np.int64)
    lab = nummer[jj, ii]; korn = np.zeros(len(jj), np.float32); offen = np.ones(len(jj), bool)
    for c in range(64):
        k = np.nonzero(offen)[0]
        if not len(k): break
        sj = jj[k] + dj[lab[k], c]; si = ii[k] + di[lab[k], c]
        ok = (sj >= 0) & (sj < h) & (si >= 0) & (si < w); ok[ok] = quelle[sj[ok], si[ok]]
        korn[k[ok]] = hoch[sj[ok], si[ok]]; offen[k[ok]] = False
    korn = np.clip(korn, -.15, .15)
    # 3. Farbe nach Art
    art = np.array(['schotter'] + [a for _, a in polys])[lab]
    g_ = (basis @ np.array([.2126, .7152, .0722], np.float32))[:, None]
    basis = np.where((art == 'beton')[:, None], g_ + (basis - g_) * .5, basis)
    basis = np.where((art == 'rost')[:, None], basis * np.array([1.06, .99, .92], np.float32), basis)
    neu = np.clip(basis + korn[:, None], 0, 1)
    # 4. weiche Kante
    a = np.clip(distance_transform_edt(alle)[jj, ii] * px / .6, 0, 1)[:, None]
    f[jj, ii] = f[jj, ii] * (1 - a) + neu * a
    bild[j0:j1, i0:i1] = (f * 255 + .5).astype(np.uint8)
    gesamt = np.zeros((H, W), bool); gesamt[j0:j1, i0:i1] = alle
    print('  Retusche %s: %d Grundflaechen (%d davon Loecher), %.0f m2 gefuellt, Korn ohne Quelle %.1f %%' % (name, n, len(innen), alle.sum() * px * px, 100 * offen.mean()), flush=True)
    return gesamt
