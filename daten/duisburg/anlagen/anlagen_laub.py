# Baustein Anlagen, Schritt 1c: Baumreste aus dem Fotonetz. Das Netz vom Mai 2024 zeigt unter Baumkronen „Schürzen“: senkrechte, blasse
# Flächen vom Kronenrand bis zum Boden (der Zuschnitt nimmt nur das grüne Dach der Krone weg). Drei Belege:
#   A. Durchstoß im Winter: Bodenpunkte, die das letzte Echo eines Pulses mit mehreren Echos sind (Februar 2025, kahle Bäume: der Puls streifte
#      Äste und kam bis zum Boden; anlagen_strahlen.py … mehrfach, blender_strahlen.py). Ein steiles Dreieck in grüner Umgebung (NDVI im Umkreis
#      3 m über ND_UM) fällt weg, wenn im Umkreis R seiner Mitte oder eines Zwischenpunkts mindestens K solche Durchstöße liegen.
#      Gitter ohne Grün daneben bleiben (auch durch Roste kommt ein Puls mit mehreren Echos zum Boden).
#   B. Splitter ohne Dach: zusammenhängende Teile (Ecken auf 2 mm verschweißt), deren nach oben gewandte Fläche unter DACH liegt und deren
#      Umgebung grün ist (flächengewichteter NDVI im Umkreis 3 m über ND_TEIL). Ein Bau hat ein Dach, ein Rest einer Krone nicht.
#   C. Danach abgerissene Reste unter REST m².
# Aufruf: python -I anlagen_laub.py <schnitt-ordner> <durchstoss_mehrfach.npz> <ndvi.npz> <dgm1-ordner> <ziel-ordner> [<prüf-ordner>]
import glob, json, os, sys
import numpy as np
import rasterio
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

quelle, durch, ndvi_pfad, dgm_ordner, ziel = sys.argv[1:6]
pruef = sys.argv[6] if len(sys.argv) > 6 else None
os.makedirs(ziel, exist_ok=True)
if pruef: os.makedirs(pruef, exist_ok=True)
E0, N0, H0 = 345860.0, 5705560.0, 26.8
R, K, UNTEN = .75, 2, 1.0
ND_UM, STEIL, BIS = .25, .8, 30.0
DACH, ND_TEIL = .05, .2
REST = 2.0

E_a, N_a = 345000.0, 5707000.0
dgm = np.full((2000, 2000), np.nan, np.float32)
for f in glob.glob(os.path.join(dgm_ordner, 'dgm1_32_34[56]_570[56]_1_nw_2025.tif')):
    with rasterio.open(f) as r:
        a = r.read(1).astype(np.float32); t = r.transform
        c0 = int(round(t.c - E_a)); r0 = int(round(N_a - t.f))
        dgm[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a


def gel(x, z):
    """Gelände y (Spiel) an Spielkoordinaten, bilinear."""
    fx = x + E0 - E_a - .5; fy = N_a - (N0 - z) - .5
    x0 = np.clip(np.floor(fx).astype(int), 0, 1998); y0 = np.clip(np.floor(fy).astype(int), 0, 1998)
    tx = np.clip(fx - x0, 0, 1); ty = np.clip(fy - y0, 0, 1)
    return dgm[y0, x0] * (1 - tx) * (1 - ty) + dgm[y0, x0 + 1] * tx * (1 - ty) + dgm[y0 + 1, x0] * (1 - tx) * ty + dgm[y0 + 1, x0 + 1] * tx * ty - H0


# ---- NDVI im Umkreis 3 m (Höchstwert), DOP10 2024
_nd = np.load(ndvi_pfad); ND = ndimage.median_filter(np.nan_to_num(_nd['ndvi'], nan=0.), size=3)
S_, NE, NN = float(_nd['S']), float(_nd['E_a']), float(_nd['N_a'])
ND3 = ndimage.maximum_filter(ND, size=int(round(3 / S_)) * 2 + 1)


def nd3(x, z):
    E = x + E0; N = N0 - z
    i = np.clip(((NN - N) / S_).astype(int), 0, ND.shape[0] - 1); j = np.clip(((E - NE) / S_).astype(int), 0, ND.shape[1] - 1)
    return ND3[i, j]


# ---- alle Kacheln lesen
dateien = sorted(glob.glob(os.path.join(quelle, '*.npz')))
kacheln, T_all, kid = [], [], []
for n_, p in enumerate(dateien):
    q = dict(np.load(p, allow_pickle=True))
    if 'tri' not in q or len(q['tri']) == 0: continue
    kacheln.append((p, q)); T_all.append(q['tri'].astype(np.float64)); kid.append(np.full(len(q['tri']), len(kacheln) - 1))
T = np.concatenate(T_all); kid = np.concatenate(kid); n = len(T)
lok = np.concatenate([np.arange(len(t)) for t in T_all])
nv = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); fl = np.linalg.norm(nv, axis=1) / 2
ny = np.abs(nv[:, 1]) / np.maximum(2 * fl, 1e-12)
m = T.mean(1); g = gel(m[:, 0], m[:, 2]); um = nd3(m[:, 0], m[:, 2])
print('Dreiecke', n, flush=True)

# ---- A: Durchstöße der Winterpulse
q = np.load(durch); P = q['p'].astype(np.float64)
P = P[P[:, 1] - gel(P[:, 0], P[:, 2]) > UNTEN]
baum = cKDTree(P)
S = np.concatenate([m[:, None], (m[:, None] + T) / 2], axis=1)
zahl = np.zeros(n, int)
for s in range(4): zahl = np.maximum(zahl, baum.query_ball_point(S[:, s], R, workers=6, return_length=True))
a_weg = (zahl >= K) & (ny < STEIL) & (um > ND_UM) & (T[:, :, 1].max(1) - g <= BIS)
print('Durchstöße', len(P), 'A', int(a_weg.sum()), flush=True)


def teile(maske):
    """Zusammenhängende Teile der Dreiecke in maske (Ecken auf 2 mm verschweißt): Nummer je Dreieck (−1 außerhalb), Anzahl."""
    idx = np.flatnonzero(maske); lab = np.full(n, -1)
    if not len(idx): return lab, 0
    k = np.round(T[idx].reshape(-1, 3) / .002).astype(np.int64)
    _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel()
    A = sparse.coo_matrix((np.ones(3 * len(idx)), (np.repeat(np.arange(len(idx)), 3), inv)), shape=(len(idx), inv.max() + 1)).tocsr()
    nc, l_ = connected_components(sparse.bmat([[None, A], [A.T, None]]).tocsr(), directed=False)
    lab[idx] = l_[:len(idx)]
    return lab, nc


# ---- B: Splitter ohne Dach in grüner Umgebung
bleibt = ~a_weg
lab, nc = teile(bleibt)
w = lab >= 0
f_t = np.bincount(lab[w], fl[w], nc); d_t = np.bincount(lab[w], fl[w] * (ny[w] > .5), nc); g_t = np.bincount(lab[w], fl[w] * um[w], nc) / np.maximum(f_t, 1e-9)
splitter_t = (d_t < DACH * f_t) & (g_t > ND_TEIL)
b_weg = w & splitter_t[np.maximum(lab, 0)]
print('B Teile', int(splitter_t.sum()), 'Dreiecke', int(b_weg.sum()), 'Fläche', round(float(fl[b_weg].sum())), 'm²', flush=True)

# ---- C: Reste
bleibt &= ~b_weg
lab, nc = teile(bleibt)
w = lab >= 0
f_t = np.bincount(lab[w], fl[w], nc)
c_weg = w & (f_t[np.maximum(lab, 0)] < REST)
weg = a_weg | b_weg | c_weg
stat = {'dreiecke': n, 'winterdurchstoss': int(a_weg.sum()), 'splitter_ohne_dach': int(b_weg.sum()), 'reste': int(c_weg.sum()),
        'flaeche_weg_m2': round(float(fl[weg].sum())), 'flaeche_m2': round(float(fl.sum()))}
print(json.dumps(stat), flush=True)
for k_, (p, q) in enumerate(kacheln):
    sel = kid == k_; wk = np.zeros(len(q['tri']), bool); wk[lok[sel]] = weg[sel]
    name = os.path.basename(p)
    if pruef and wk.any():
        np.savez_compressed(os.path.join(pruef, name), **{k: (v[wk] if k in ('tri', 'uv', 'hag', 'farbe') else v) for k, v in q.items()})
    if (~wk).any():
        np.savez_compressed(os.path.join(ziel, name), **{k: (v[~wk] if k in ('tri', 'uv', 'hag', 'farbe') else v) for k, v in q.items()})
json.dump(stat, open(os.path.join(ziel, 'laub.json'), 'w'))
