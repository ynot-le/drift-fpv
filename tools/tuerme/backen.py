# ORM-Bild der Türme backen (für felsen.glb, UV wie der Atlas): R = Umgebungsverdeckung aus der Form des Scans (24 Strahlen je Texel in der
# Halbkugel, kosinusgewichtet, bis 6 m, gegen das Netz nah), G = Rauheit 1, B = Metall 0. Leere Texel: Push-Pull wie das Farbbild.
# Kein Normalenbild: Die Stufe nah ist schon der volle Scan der Türme (193 959 Dreiecke nach dem Schnitt, Kanten im Median 1,2 m), feinere
# Form gibt es nicht; ein Normalenbild hätte nur die Normalen des Netzes wiederholt (Probe 24.12.: Abweichung 0,0°) oder wäre erfunden.
# Aufruf: python -I backen.py <arbeitsordner> <ziel_orm.jpg> [orm_px=1024]
import sys, os, json, numpy as np, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation
A, ZO = sys.argv[1:3]
OPX = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
d = np.load(f'{A}/stufe_nah.npz'); P, F, UVc = d['P'], d['F'].astype(np.int64), d['UV']
fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
if fn[:, 2].sum() < 0: F = F[:, ::-1]; UVc = UVc[:, ::-1]; fn = -fn          # wie glb_bauen.py
vn = np.zeros_like(P)
for k in range(3): np.add.at(vn, F[:, k], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
hm = trimesh.Trimesh(P, F, process=False)
rmi = RayMeshIntersector(hm)

def texel(px):
    """Dreieck und Schwerpunktkoordinaten je Texel (Mitte) im Bild px × px; Zeile 0 = oben = v 1."""
    im = Image.new('I', (px, px), 0); z = ImageDraw.Draw(im)
    X = UVc[..., 0] * px; Y = (1 - UVc[..., 1]) * px
    for t in range(len(F)): z.polygon([(X[t, 0], Y[t, 0]), (X[t, 1], Y[t, 1]), (X[t, 2], Y[t, 2])], fill=t + 1)
    idb = np.asarray(im).astype(np.int64) - 1
    yy, xx = np.nonzero(idb >= 0); t = idb[yy, xx]
    u = (xx + .5) / px; v = 1 - (yy + .5) / px
    a, b, c = UVc[t, 0], UVc[t, 1], UVc[t, 2]
    v0, v1 = b - a, c - a; w = np.stack([u, v], 1) - a
    dd = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; dd = np.where(np.abs(dd) < 1e-18, 1e-18, dd)
    l1 = (w[:, 0] * v1[:, 1] - v1[:, 0] * w[:, 1]) / dd; l2 = (v0[:, 0] * w[:, 1] - w[:, 0] * v0[:, 1]) / dd
    bc = np.clip(np.stack([1 - l1 - l2, l1, l2], 1), 0, 1); bc /= bc.sum(1, keepdims=True)
    return yy, xx, t, bc

def push_pull(bild, maske):
    c = bild * maske[..., None]; w = maske.astype(np.float32); st = []
    while c.shape[0] > 1:
        st.append((c, w)); h2, w2 = c.shape[0] // 2, c.shape[1] // 2
        c = c.reshape(h2, 2, w2, 2, -1).sum((1, 3)); w = w.reshape(h2, 2, w2, 2).sum((1, 3))
    f = c / np.maximum(w, 1e-6)[..., None]
    for c, w in reversed(st):
        g = np.repeat(np.repeat(f, 2, 0), 2, 1); f = np.where((w > 0)[..., None], c / np.maximum(w, 1e-6)[..., None], g)
    return np.where(maske[..., None], bild, f)

stat = {}
# ---------------------------------------------------------------- ORM: Umgebungsverdeckung
yy, xx, t, bc = texel(OPX)
p = np.einsum('ni,nij->nj', bc, P[F[t]]); n = np.einsum('ni,nij->nj', bc, vn[F[t]]); n /= np.linalg.norm(n, axis=1, keepdims=True)
rng = np.random.default_rng(7); K = 24; frei = np.zeros(len(p))
a1 = np.where(np.abs(n[:, :1]) < .9, np.array([[1., 0, 0]]), np.array([[0, 1., 0]]))
e1 = np.cross(n, a1); e1 /= np.linalg.norm(e1, axis=1, keepdims=True); e2 = np.cross(n, e1)
for k in range(K):
    r1, r2 = rng.random(len(p)), rng.random(len(p))
    ph = 2 * np.pi * r1; st_ = np.sqrt(r2); ct = np.sqrt(1 - r2)                 # kosinusgewichtet
    dd = e1 * (np.cos(ph) * st_)[:, None] + e2 * (np.sin(ph) * st_)[:, None] + n * ct[:, None]
    o = p + n * .08
    loc, ri, _ = rmi.intersects_location(o, dd, multiple_hits=False)
    zu = np.zeros(len(p), bool); zu[ri[np.linalg.norm(loc - o[ri], axis=1) < 6]] = True
    frei += ~zu
ao = frei / K
orm = np.zeros((OPX, OPX, 3), np.float32); orm[yy, xx, 0] = ao * 255; orm[yy, xx, 1] = 255; orm[yy, xx, 2] = 0
maske = np.zeros((OPX, OPX), bool); maske[yy, xx] = True
aus = push_pull(orm, maske)
Image.fromarray(np.clip(np.round(aus), 0, 255).astype(np.uint8)).save(ZO, quality=92)
stat['orm'] = {'px': OPX, 'texel': int(len(p)), 'verdeckung_mittel': round(float(1 - ao.mean()), 3), 'verdeckung_p95': round(float(np.percentile(1 - ao, 95)), 3), 'jpg_kb': os.path.getsize(ZO) // 1024}
json.dump(stat, open(f'{A}/backen.json', 'w'), indent=1)
print(json.dumps(stat['orm']))
