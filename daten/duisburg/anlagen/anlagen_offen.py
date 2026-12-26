# Baustein Anlagen, Schritt 1b: Vorhänge öffnen. Das Fotonetz schließt den Raum unter Rohrbrücken, Bandbrücken und Bühnen mit „Vorhängen“
# bis zum Boden. Der Laserscan (3D-Messdaten NRW, Flug 18.02.2025) sieht dort durch. Zwei Belege, jeder reicht:
#   A. Durchstoß: Pulse mit nur einem Echo am Boden kamen frei herunter (anlagen_strahlen.py); wo sie das Netz durchstoßen (blender_strahlen.py,
#      durchstoss.npz), stand nichts. Ein Dreieck fällt weg, wenn im Umkreis R seiner Mitte oder eines Zwischenpunkts mindestens K Durchstöße
#      liegen, die höher als UNTEN über dem Gelände sind (darunter erzeugt ein leichter Versatz Netz/Laser an Wandfüßen falsche Durchstöße).
#      Die Pulse neigen sich nur quer zur Flugrichtung (Ost-West-Streifen), Vorhänge in Nord-Süd-Richtung treffen sie kaum: dafür B.
#   B. Lücke: Das Dreieck hat keinen Laserpunkt (ohne Boden) näher als STUETZ, und in seiner Säule (0,5 m) liegt seine Mitte in einer Lücke
#      zwischen zwei Laserpunkten (unten Boden oder Bauteil, oben Rohr, Bühne, Band; Lücke ≥ LUECKE, Abstand zu beiden ≥ MARGE).
#      Steile Dreiecke brauchen die Lücke auch SEITE vor und hinter der Fläche (oben darf dort offen sein): Eine echte Wand hat innen keinen
#      Punkt unter sich, ein Vorhang hat auf beiden Seiten freie Luft.
# Beides gilt nur für steile Dreiecke (Vorhänge), deren Oberkante höchstens BIS über dem Gelände liegt: Böden aus Gitterrost (Gichtbühne,
# Podeste) lässt der Laser durch, sie sollen bleiben; die hohen Gerüste der Hochöfen bleiben, wie das Netz sie zeigt.
# Danach fallen abgerissene Reste unter REST m² weg.
# Aufruf: python -I anlagen_offen.py <schnitt-ordner> <durchstoss.npz> <laser-ordner> <dgm1-ordner> <ziel-ordner> [<prüf-ordner für die entfernten Dreiecke>]
import glob, json, os, sys
import numpy as np
import laspy, rasterio
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

quelle, durch, laser, dgm_ordner, ziel = sys.argv[1:6]
pruef = sys.argv[6] if len(sys.argv) > 6 else None
os.makedirs(ziel, exist_ok=True)
if pruef: os.makedirs(pruef, exist_ok=True)
E0, N0, H0 = 345860.0, 5705560.0, 26.8
X0, X1, Z0, Z1 = -480.0, 640.0, -740.0, 360.0
C = .5
NX, NZ = int((X1 - X0) / C), int((Z1 - Z0) / C)
R, K, UNTEN, REST = .75, 2, 1.0, 2.0
STUETZ, LUECKE, MARGE, SEITE = .5, 1.2, .3, .6
BIS = 25.0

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


# ---- A: Durchstöße
q = np.load(durch)
P = q['p'].astype(np.float64)
P = P[P[:, 1] - gel(P[:, 0], P[:, 2]) > UNTEN]
baum_d = cKDTree(P)
print('Durchstöße über', UNTEN, 'm:', len(P), flush=True)

# ---- B: Laserpunkte (alle Echos ohne Rauschen und Ersatzpunkte), Stützbaum ohne Boden, Säulenschlüssel Säule · 2000 + (y + 500)
schluessel, stuetz = [], []
for f in sorted(glob.glob(os.path.join(laser, '3dm_32_*.laz'))):
    with laspy.open(f) as lf:
        for p in lf.chunk_iterator(4_000_000):
            c = np.asarray(p.classification)
            x = np.asarray(p.x) - E0; z = N0 - np.asarray(p.y); y = np.asarray(p.z) - H0
            w = (x > X0) & (x < X1) & (z > Z0) & (z < Z1) & (c != 7) & (c != 18) & (c != 26)
            x, y, z, c = x[w], y[w], z[w], c[w]
            sp = ((z - Z0) / C).astype(np.int64) * NX + ((x - X0) / C).astype(np.int64)
            schluessel.append(sp * 2000 + (y + 500))
            g = (c == 2) | (c == 9)
            stuetz.append(np.column_stack([x[~g], y[~g], z[~g]]).astype(np.float32))
schluessel = np.sort(np.concatenate(schluessel))
baum_s = cKDTree(np.concatenate(stuetz))
print('Laserpunkte', len(schluessel), flush=True)


def luecke(x, y, z, oben_noetig):
    """Liegt y in der Säule bei (x, z) in einer Lücke zwischen Laserpunkten? oben_noetig: darüber muss ein Punkt liegen."""
    sp = np.clip(((z - Z0) / C).astype(np.int64), 0, NZ - 1) * NX + np.clip(((x - X0) / C).astype(np.int64), 0, NX - 1)
    k = sp * 2000 + (y + 500)
    pos = np.searchsorted(schluessel, k)
    unten = schluessel[np.clip(pos - 1, 0, len(schluessel) - 1)]
    oben = schluessel[np.clip(pos, 0, len(schluessel) - 1)]
    hat_u = (pos > 0) & (np.floor(unten / 2000) == sp)
    hat_o = (pos < len(schluessel)) & (np.floor(oben / 2000) == sp)
    yu = unten - sp * 2000 - 500; yo = oben - sp * 2000 - 500
    frei_u = hat_u & (y - yu >= MARGE)
    frei_o = np.where(hat_o, (yo - y >= MARGE) & (yo - yu >= LUECKE), not oben_noetig)
    return frei_u & frei_o


def reste(T, flaeche):
    """Zusammenhängende Teile (Ecken auf 2 mm verschweißt); Maske der Dreiecke in Teilen unter REST m²."""
    k = np.round(T.reshape(-1, 3) / .002).astype(np.int64)
    _, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3); n = len(T); m = inv.max() + 1
    A = sparse.coo_matrix((np.ones(3 * n), (np.repeat(np.arange(n), 3), inv.ravel())), shape=(n, m)).tocsr()
    nc, lab = connected_components(sparse.bmat([[None, A], [A.T, None]]).tocsr(), directed=False)
    lab = lab[:n]
    fl = np.bincount(lab, flaeche, minlength=nc)
    return fl[lab] < REST


stat = {'dreiecke': 0, 'durchstossen': 0, 'luecke': 0, 'beides': 0, 'reste': 0}
for p in sorted(glob.glob(os.path.join(quelle, '*.npz'))):
    q = dict(np.load(p, allow_pickle=True))
    if 'tri' not in q: continue
    T = q['tri'].astype(np.float64)
    n = len(T); stat['dreiecke'] += n
    m = T.mean(1)
    S = np.concatenate([m[:, None], (m[:, None] + T) / 2], axis=1)
    zahl = np.zeros(n, int); sup = np.full(n, np.inf)
    for s in range(4):
        zahl = np.maximum(zahl, baum_d.query_ball_point(S[:, s], R, workers=6, return_length=True))
        sup = np.minimum(sup, baum_s.query(S[:, s], k=1, distance_upper_bound=2.0, workers=6)[0])
    g = gel(m[:, 0], m[:, 2])
    tief = T[:, :, 1].max(1) - g <= BIS
    nv = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ln = np.maximum(np.linalg.norm(nv, axis=1), 1e-12)
    ny = nv[:, 1] / ln
    lh = np.maximum(np.hypot(nv[:, 0], nv[:, 2]), 1e-12); hx = nv[:, 0] / lh; hz = nv[:, 2] / lh
    steil = np.abs(ny) < .7
    mitte = luecke(m[:, 0], m[:, 1], m[:, 2], True)
    seiten = luecke(m[:, 0] + hx * SEITE, m[:, 1], m[:, 2] + hz * SEITE, False) & luecke(m[:, 0] - hx * SEITE, m[:, 1], m[:, 2] - hz * SEITE, False)
    a_weg = (zahl >= K) & steil & tief
    b_weg = (sup > STUETZ) & mitte & seiten & steil & tief
    weg = a_weg | b_weg
    fl = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
    rest = np.zeros(n, bool)
    if weg.any() and (~weg).any():
        rest[~weg] = reste(T[~weg], fl[~weg])
    stat['durchstossen'] += int(a_weg.sum()); stat['luecke'] += int(b_weg.sum()); stat['beides'] += int((a_weg & b_weg).sum()); stat['reste'] += int(rest.sum())
    weg |= rest
    name = os.path.basename(p)
    if pruef and weg.any():
        np.savez_compressed(os.path.join(pruef, name), **{k: (v[weg] if k in ('tri', 'uv', 'hag', 'farbe') else v) for k, v in q.items()})
    bleibt = ~weg
    if bleibt.any():
        np.savez_compressed(os.path.join(ziel, name), **{k: (v[bleibt] if k in ('tri', 'uv', 'hag', 'farbe') else v) for k, v in q.items()})
print(json.dumps(stat))
json.dump(stat, open(os.path.join(ziel, 'offen.json'), 'w'))
