# Eigener Bildatlas der Türme: Die UV-Inseln des Scans (8192², Amerigo Corradetti, CC BY 4.0) werden ohne Neuabtastung der Form
# umgepackt (gleicher Maßstab für alle Inseln, Drehung um 90° erlaubt) und ihre Bildausschnitte samt Saum ins neue Bild kopiert.
# Aufruf: python -I atlas.py <arbeitsordner> <scan_bild.jpg> [groesse=4096]
# Liest tuerme_gesamt.npz, schreibt atlas.png und tuerme_atlas.obj (gleiches Netz, neue UV; v = 0 unten wie OBJ und bildTextur).
import sys, numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
Image.MAX_IMAGE_PIXELS = None
A, BILD = sys.argv[1], sys.argv[2]
GR = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
SAUM, ABSTAND = 3.0, 2          # Saum um jede Insel in Quellpixeln (Bildrand fürs Mipmapping), Abstand der Kästen im Atlas in Pixeln
d = np.load(f'{A}/tuerme_gesamt.npz'); P, F, UV, FT, turm = d['P'], d['F'], d['UV'], d['FT'], d['turm']
quelle = Image.open(BILD).convert('RGB'); QW, QH = quelle.size
px = np.stack([UV[:, 0] * QW, (1 - UV[:, 1]) * QH], 1)            # Quellpixel, Zeile von oben
# Inseln = Zusammenhang der UV-Ecken über die Dreiecke
n = len(UV); k = np.concatenate([FT[:, [0, 1]], FT[:, [1, 2]]])
ni, lab = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), shape=(n, n)), directed=False)
benutzt = np.zeros(n, bool); benutzt[FT.ravel()] = True
ids = np.unique(lab[benutzt])
kast = []
for i in ids:
    m = (lab == i) & benutzt; q = px[m]
    x0, y0 = q.min(0) - SAUM; x1, y1 = q.max(0) + SAUM
    kast.append([i, x0, y0, x1, y1])
kast = np.array(kast)
print('Inseln', len(kast), 'Fläche der Kästen (Quellpixel²)', int(((kast[:, 3] - kast[:, 1]) * (kast[:, 4] - kast[:, 2])).sum()))

def packen(s):
    """Skyline-Packung der Kästen mit Maßstab s. Gibt Liste (x, y, w, h, gedreht) oder None."""
    w = np.ceil((kast[:, 3] - kast[:, 1]) * s).astype(int); h = np.ceil((kast[:, 4] - kast[:, 2]) * s).astype(int)
    dreh = h > w
    W = np.where(dreh, h, w) + ABSTAND; H = np.where(dreh, w, h) + ABSTAND
    if W.max() > GR: return None
    ordnung = np.argsort(-H)
    sky = [(0, GR, 0)]             # Abschnitte (x, breite, höhe)
    lage = [None] * len(kast)
    for j in ordnung:
        bw, bh = int(W[j]), int(H[j]); best = None
        for a in range(len(sky)):
            x = sky[a][0]
            if x + bw > GR: break
            # höchste Stelle unter [x, x + bw)
            y = 0; b = a
            while b < len(sky) and sky[b][0] < x + bw:
                y = max(y, sky[b][2]); b += 1
            if y + bh <= GR and (best is None or y < best[1] or (y == best[1] and x < best[0])): best = (x, y)
        if best is None: return None
        x, y = best; lage[j] = (x, y, int(w[j]), int(h[j]), bool(dreh[j]))
        # Skyline aktualisieren
        neu = []; xe = x + bw
        for (sx, sw, sh) in sky:
            se = sx + sw
            if se <= x or sx >= xe: neu.append((sx, sw, sh)); continue
            if sx < x: neu.append((sx, x - sx, sh))
            if se > xe: neu.append((xe, se - xe, sh))
        neu.append((x, bw, y + bh)); neu.sort()
        # gleiche Höhen zusammenlegen
        sky = []
        for e in neu:
            if sky and sky[-1][2] == e[2] and sky[-1][0] + sky[-1][1] == e[0]: sky[-1] = (sky[-1][0], sky[-1][1] + e[1], e[2])
            else: sky.append(e)
    return lage

lo, hi = 0.3, 3.0
beste = None
for _ in range(14):
    s = (lo + hi) / 2; l = packen(s)
    if l is None: hi = s
    else: lo, beste = s, (s, l)
s, lage = beste
print('Maßstab %.3f (Quellpixel -> Atlaspixel)' % s)
atlas = Image.new('RGB', (GR, GR), (128, 124, 118))
neuUV = np.zeros_like(UV)
for (i, x0, y0, x1, y1), (ax, ay, w, h, dreh) in zip(kast, lage):
    stueck = quelle.resize((w, h), Image.LANCZOS, box=(x0, y0, x1, y1))
    m = (lab == int(i)) & benutzt
    lx = (px[m, 0] - x0) * w / (x1 - x0); ly = (px[m, 1] - y0) * h / (y1 - y0)
    if dreh:
        stueck = stueck.transpose(Image.Transpose.ROTATE_90)       # gegen den Uhrzeigersinn: (x, y) -> (y, w - x)
        lx, ly = ly, w - lx
    atlas.paste(stueck, (ax, ay))
    neuUV[m, 0] = (ax + lx) / GR; neuUV[m, 1] = 1 - (ay + ly) / GR
atlas.save(f'{A}/atlas.png')
# Kontrolle: Texeldichte und Belegung
q = neuUV[FT] * GR; d1, d2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
p = P[F]; a3 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
print('Atlas belegt %.1f %%, %.1f px/m (Scan 7,6 px/m)' % (100 * a2.sum() / GR ** 2, np.sqrt(a2.sum() / a3.sum())))
with open(f'{A}/tuerme_atlas.obj', 'w') as o:
    o.write('# Cinque Torri, fünf Türme (Amerigo Corradetti, CC BY 4.0), Atlas-UV\n')
    o.write(''.join(f'v {a:.4f} {b:.4f} {c:.4f}\n' for a, b, c in P))
    o.write(''.join(f'vt {u:.6f} {v:.6f}\n' for u, v in neuUV))
    for t in range(1, 6):
        m = np.nonzero(turm == t)[0]
        o.write(f'usemtl t{t}\n')
        o.write(''.join(f'f {a+1}/{e+1} {b+1}/{f_+1} {c+1}/{g+1}\n' for (a, b, c), (e, f_, g) in zip(F[m], FT[m])))
np.savez(f'{A}/tuerme_atlas.npz', P=P, F=F, UV=neuUV, FT=FT, turm=turm)
