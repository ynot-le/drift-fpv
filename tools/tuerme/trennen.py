# Trennt die fünf Türme vom Boden: Grundflächen (Maske je Turm) und die Bodenfläche G unter den Türmen (harmonisch aus dem DTM gefüllt).
# Aufruf: python -I trennen.py <arbeitsordner>   (liest scan.npz, einpassung.json, dtm_utm.npz; schreibt trennung.npz, bilder/trennung.png)
import sys, os, numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import TUERME, GEBIET, Gitter, einpassung_laden, scan_nach_utm, laplace_fuellen, raster_oben
A = sys.argv[1]
g = Gitter(**GEBIET)
e = einpassung_laden(f'{A}/einpassung.json')
d = np.load(f'{A}/scan.npz'); P = scan_nach_utm(e, d['v']); F = d['fv']
dt = np.load(f'{A}/dtm_utm.npz'); dg = Gitter(float(dt['E0']), float(dt['E0']) + dt['h'].shape[1] * float(dt['zelle']), float(dt['N1']) - dt['h'].shape[0] * float(dt['zelle']), float(dt['N1']), float(dt['zelle']))
EE, NN = g.mitten()
D = dg.abfragen(dt['h'], EE, NN)                           # DTM auf dem Arbeitsgitter
oben, unten = raster_oben(P, F, g)                          # Scan von oben / unten
print('DTM', np.nanmin(D), np.nanmax(D), 'Scan oben', np.nanmin(oben), np.nanmax(oben))
z = g.z
gy, gx = np.gradient(D, z)
steil = np.degrees(np.arctan(np.hypot(gx, gy))) > 55
# Saat: steile Zellen, die mit einem Turmgipfel zusammenhängen (nach Schließen über 3 m)
st = ndi.binary_closing(steil, structure=np.ones((7, 7)), iterations=1)
st = ndi.binary_fill_holes(st)
lab, n = ndi.label(st)
keep = set()
for k, name, E, N, Hg in TUERME:
    r, c = g.index(E, N); keep.add(lab[int(round(r)), int(round(c))])
keep.discard(0)
maske = np.isin(lab, list(keep))
print('Saat', maske.sum() * z * z, 'm²')
G = D.copy()
for runde in range(4):
    breit = ndi.binary_dilation(maske, iterations=int(2.0 / z))
    G = laplace_fuellen(D, breit)
    hoch = np.fmax(D, np.nan_to_num(oben, nan=-1e9)) - G
    # neu: alles, was mehr als 1,0 m über G liegt und mit der Saat zusammenhängt (über DTM und Scan, so kommen Überhänge dazu)
    kand = (hoch > 1.0) | maske
    lab2, n2 = ndi.label(kand)
    ids = np.unique(lab2[maske]); ids = ids[ids > 0]
    neu = np.isin(lab2, ids)
    # Bäume am Fuß nicht mitnehmen: Scan-Zellen, die im DTM nicht hoch sind, nur bis 3 m an die DTM-Turmfläche
    dtm_hoch = ndi.binary_fill_holes((D - G > 1.0) & neu)
    nahe = ndi.binary_dilation(dtm_hoch, iterations=int(3.0 / z))
    neu &= nahe
    neu = ndi.binary_fill_holes(neu)
    print('Runde', runde, 'Turmfläche', neu.sum() * z * z, 'm²', 'Änderung', (neu ^ maske).sum())
    if (neu ^ maske).sum() == 0: break
    maske = neu
breit = ndi.binary_dilation(maske, iterations=int(2.0 / z))
G = laplace_fuellen(D, breit)
lab, n = ndi.label(maske, structure=np.ones((3, 3)))
namen = {}
for k, name, E, N, Hg in TUERME:
    r, c = g.index(E, N); namen[k] = int(lab[int(round(r)), int(round(c))])
print('Teile', n, 'Gipfel -> Teil', namen)
for i in range(1, n + 1):
    m = lab == i
    print(' Teil', i, 'Fläche', round(m.sum() * z * z), 'm²', 'höchster Punkt über G', round(float(np.nanmax((np.fmax(D, np.nan_to_num(oben, nan=-1e9)) - G)[m])), 1))
np.savez(f'{A}/trennung.npz', G=G, D=D, oben=oben, unten=unten, maske=maske, breit=breit, lab=lab, **{k: np.float64(v) for k, v in GEBIET.items()})
# Bild: Schummerung des Scans, Türme rot, Rand der breiten Maske gelb
hs = np.nan_to_num(oben, nan=np.nanmin(oben)); gy, gx = np.gradient(hs, z)
s = np.clip((-gx * .5 + gy * .5 + 1) / np.sqrt(gx ** 2 + gy ** 2 + 1) * 180, 0, 255)
rgb = np.stack([s, s, s], -1).astype(np.uint8)
rgb[maske] = (rgb[maske] * .5 + np.array([120, 0, 0])).astype(np.uint8)
rand = breit & ~ndi.binary_erosion(breit)
rgb[rand] = [255, 220, 0]
os.makedirs(f'{A}/bilder', exist_ok=True)
Image.fromarray(rgb).save(f'{A}/bilder/trennung.png')
