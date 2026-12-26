# Licht vom Aufnahmetag im Farbbild der Türme messen: Farbe des Atlas je Dreieck der Stufe nah gegen die Flächennormale (Spielkoordinaten),
# flächengewichtet, je Kanal linear angepasst (K0 + Kx·nx + Ky·ny + Kz·nz) und mit Kugelfunktionen 2. Grades zum Vergleich.
# Die Werte K0, Kx, Ky, Kz stehen in src/karten/cinque_bau.js (uFelsFit) und nehmen dort das eingebackene Licht aus dem Bild (Nachbesserung 24.12., CT-02).
# Aufruf: python -I licht_messen.py <arbeitsordner> <felsen_farbe.jpg>   schreibt <arbeitsordner>/licht_fit.json
import sys, os, json, numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, uniform_filter
A, BILD = sys.argv[1], sys.argv[2]
d = np.load(f'{A}/stufe_nah.npz'); P, F, UV = d['P'], d['F'].astype(np.int64), d['UV']
im = np.asarray(Image.open(BILD).convert('RGB')).astype(np.float32) / 255
lin = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4)
lin = np.stack([uniform_filter(lin[..., k], 5) for k in range(3)], -1)          # 5 px gemittelt (0,5 m)
H, W, _ = lin.shape
p = P[F]; n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); a = np.linalg.norm(n, axis=1) / 2
ok = a > 1e-5; n = n[ok] / (2 * a[ok, None]); a = a[ok]; uv = UV[ok]
if np.cross(p[ok][:, 1] - p[ok][:, 0], p[ok][:, 2] - p[ok][:, 0])[:, 2].sum() < 0: n = -n     # außen
ns = np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1)                                    # Blender (X, Y, Z) -> Spiel (x, y, z) = (X, Z, −Y)
B = np.array([[1 / 3, 1 / 3, 1 / 3], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])  # Schwerpunkt und drei innere Punkte
farbe = np.zeros((len(a), 3))
for b in B:
    u = (uv * b[None, :, None]).sum(1); x = u[:, 0] * W - .5; y = (1 - u[:, 1]) * H - .5   # v = 0 unten
    for k in range(3): farbe[:, k] += map_coordinates(lin[..., k], [y, x], order=1, mode='nearest') / len(B)
L = farbe @ np.array([.2126, .7152, .0722])
def basis(n, grad):
    x, y, z = n[:, 0], n[:, 1], n[:, 2]; f = [np.ones_like(x), x, y, z]
    if grad >= 2: f += [x * y, y * z, 3 * z * z - 1, x * z, x * x - y * y]
    return np.stack(f, 1)
aus = {'dreiecke': int(len(a)), 'flaeche_m2': round(float(a.sum())), 'albedo_linear': np.round(np.average(farbe, 0, weights=a), 4).tolist()}
for grad in (1, 2):
    Bm = basis(ns, grad); w = np.sqrt(a)
    k = np.linalg.lstsq(Bm * w[:, None], farbe * w[:, None], rcond=None)[0]; fit = Bm @ k
    r2 = 1 - np.average(((farbe - fit) ** 2).sum(1), weights=a) / np.average(((farbe - np.average(farbe, 0, weights=a)) ** 2).sum(1), weights=a)
    aus[f'grad{grad}'] = {'koeffizienten_je_kanal': np.round(k.T, 4).tolist(), 'erklaert': round(float(r2), 3)}
az = (np.degrees(np.arctan2(ns[:, 0], -ns[:, 2])) + 360) % 360; wand = np.abs(ns[:, 1]) < .5
aus['waende_L'] = {f'{s:03d}': round(float(np.average(L[m], weights=a[m])), 4) for s in range(0, 360, 45) for m in [wand & (((az - s + 22.5) % 360) < 45)]}
aus['oben_L'] = round(float(np.average(L[ns[:, 1] > .7], weights=a[ns[:, 1] > .7])), 4); aus['unten_L'] = round(float(np.average(L[ns[:, 1] < -.3], weights=a[ns[:, 1] < -.3])), 4)
k1 = np.array(aus['grad1']['koeffizienten_je_kanal'])                              # (3 Kanäle, 4)
aus['uFelsFit'] = [float(v) for v in np.concatenate([k1[:, 0], k1[:, 1], k1[:, 2], k1[:, 3]])]
json.dump(aus, open(f'{A}/licht_fit.json', 'w'), indent=1)
print(json.dumps(aus, ensure_ascii=False))
