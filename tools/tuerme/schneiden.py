# Schneidet die fünf Türme aus dem eingepassten Scan: Bodenfläche G (DTM, nur unter dem Fels harmonisch gefüllt), Schnitt bei G + C,
# Aufteilung auf die Türme (Wasserscheide von den fünf Gipfeln aus), Schürze am Schnittrand bis G − SCHUERZE.
# Aufruf: python -I schneiden.py <arbeitsordner>   (liest scan.npz, einpassung.json, trennung.npz; schreibt tuerme.npz, boden_g.npz, bilder/)
import sys, os, json, numpy as np
from scipy import ndimage as ndi
from skimage.segmentation import watershed
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import TUERME, GEBIET, Gitter, einpassung_laden, scan_nach_utm, laplace_fuellen
A = sys.argv[1]
C, SCHUERZE = 0.4, 3.0          # Schürze 3 m tief: wo das DTM am Fuß tiefer liegt als G (Rinnen), bleibt kein Spalt (Prüfung 24.12.: bis 2,6 m)
g = Gitter(**GEBIET); z = g.z
t = np.load(f'{A}/trennung.npz'); D, oben, maske = t['D'], t['oben'], t['maske']
G0 = t['G']
# 1) Fels im DTM = mehr als 1 m über der ersten Bodenfläche, um 1 m verbreitert (Verschmierung der Wände im 1-m-Raster). Nur dort wird G gefüllt,
#    sonst gilt das DTM (Boden in den Lücken zwischen den Türmen bleibt echt)
fels = (D - G0 > 1.0) & ndi.binary_dilation(maske, iterations=int(2 / z))
fels = ndi.binary_dilation(fels, iterations=int(1.0 / z))
lab, n = ndi.label(fels); gr = ndi.sum(fels, lab, range(1, n + 1)) * z * z
fels = np.isin(lab, 1 + np.nonzero(gr > 30)[0])
G = laplace_fuellen(D, fels)
# 2) Wasserscheide: Höhe über G, Marken an den fünf Gipfeln
ueber = np.fmax(D, np.nan_to_num(oben, nan=-1e9)) - G
turmflaeche = ndi.binary_fill_holes((ueber > C) & ndi.binary_dilation(fels, iterations=int(1.5 / z)))
marken = np.zeros(D.shape, np.int32)
for i, (k, name, E, N, Hg) in enumerate(TUERME):
    r, c = g.index(E, N); marken[int(round(r)) - 2:int(round(r)) + 3, int(round(c)) - 2:int(round(c)) + 3] = i + 1
zone = ndi.binary_dilation(turmflaeche, iterations=int(4 / z))
wasser = watershed(-np.nan_to_num(ueber, nan=0), marken, mask=zone)
for i, (k, *_r) in enumerate(TUERME):
    print(k, 'Fläche', round(((wasser == i + 1) & turmflaeche).sum() * z * z), 'm²')
# 3) Scan in EPSG:25832, f = H − G − C je Ecke (außerhalb der Zone −1)
e = einpassung_laden(f'{A}/einpassung.json')
d = np.load(f'{A}/scan.npz'); P = scan_nach_utm(e, d['v']); UV = d['vt']; FV = d['fv']; FT = d['ft']
Gv = g.abfragen(G, P[:, 0], P[:, 1])
zv = g.abfragen(zone.astype(np.float32), P[:, 0], P[:, 1], order=0, cval=0) > .5
f = np.where(zv & np.isfinite(Gv), P[:, 2] - Gv - C, -1.0)
# 4) Dreiecke am Nullschnitt von f teilen (neue Ecken je Kante geteilt, damit der Rand dicht bleibt)
fa = f[FV]
alle = (fa > 0).all(1); keine = (fa <= 0).all(1); gemischt = ~alle & ~keine
print('Dreiecke ganz oben', alle.sum(), 'geschnitten', gemischt.sum())
neuP, neuUV, kantenP, kantenUV = [], [], {}, {}
def kp(a, b):
    k = (min(a, b), max(a, b))
    if k not in kantenP:
        s = f[a] / (f[a] - f[b]); kantenP[k] = len(P) + len(neuP); neuP.append(P[a] + s * (P[b] - P[a]))
    return kantenP[k]
def kuv(a, b, ua, ub):
    k = (min(a, b), max(a, b), min(ua, ub), max(ua, ub))
    if k not in kantenUV:
        s = f[a] / (f[a] - f[b]); kantenUV[k] = len(UV) + len(neuUV); neuUV.append(UV[ua] + s * (UV[ub] - UV[ua]))
    return kantenUV[k]
FV2, FT2 = [FV[alle]], [FT[alle]]
zusatzV, zusatzT = [], []
for j in np.nonzero(gemischt)[0]:
    v = FV[j]; u = FT[j]; o = f[v] > 0
    # drehen, so dass die Sonderecke vorne steht
    if o.sum() == 1:
        i = int(np.argmax(o)); a, b, c = v[i], v[(i + 1) % 3], v[(i + 2) % 3]; ua, ub, uc = u[i], u[(i + 1) % 3], u[(i + 2) % 3]
        ab, ac = kp(a, b), kp(a, c); uab, uac = kuv(a, b, ua, ub), kuv(a, c, ua, uc)
        zusatzV.append([a, ab, ac]); zusatzT.append([ua, uab, uac])
    else:
        i = int(np.argmin(o)); a, b, c = v[i], v[(i + 1) % 3], v[(i + 2) % 3]; ua, ub, uc = u[i], u[(i + 1) % 3], u[(i + 2) % 3]
        ab, ac = kp(a, b), kp(a, c); uab, uac = kuv(a, b, ua, ub), kuv(a, c, ua, uc)
        zusatzV += [[ab, b, c], [ab, c, ac]]; zusatzT += [[uab, ub, uc], [uab, uc, uac]]
P = np.concatenate([P, np.array(neuP).reshape(-1, 3)]); UV = np.concatenate([UV, np.array(neuUV).reshape(-1, 2)])
FV2 = np.concatenate(FV2 + [np.array(zusatzV, dtype=np.int64).reshape(-1, 3)]); FT2 = np.concatenate(FT2 + [np.array(zusatzT, dtype=np.int64).reshape(-1, 3)])
# 5) Zusammenhang, kleine Teile weg (unter 4 m Höhe über G oder unter 200 Dreiecken)
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
nv = len(P); ka = np.concatenate([FV2[:, [0, 1]], FV2[:, [1, 2]], FV2[:, [2, 0]]])
k, lv = connected_components(coo_matrix((np.ones(len(ka)), (ka[:, 0], ka[:, 1])), shape=(nv, nv)), directed=False)
lf = lv[FV2[:, 0]]
Gp = g.abfragen(G, P[:, 0], P[:, 1])
halten = np.zeros(k, bool)
for i in np.unique(lf):
    m = lf == i; vv = np.unique(FV2[m])
    hoch = np.nanmax(P[vv, 2] - Gp[vv])
    if m.sum() >= 200 and hoch > 4: halten[i] = True
print('Teile', len(np.unique(lf)), 'behalten', halten.sum())
FV2, FT2, lf = FV2[halten[lf]], FT2[halten[lf]], lf[halten[lf]]
# 6) Zuordnung zu den Türmen: Wasserscheide am Schwerpunkt; ein Teil gehört ganz zu dem Turm, auf den die meisten seiner Dreiecke fallen
S = P[FV2].mean(1)
w = g.abfragen(wasser.astype(np.float32), S[:, 0], S[:, 1], order=0, cval=0).astype(int)
turm = np.zeros(len(FV2), int)
for i in np.unique(lf):
    m = lf == i; b = np.bincount(w[m], minlength=6); b[0] = 0
    turm[m] = int(np.argmax(b))
    if b[1:].max() < .97 * m.sum():
        print('  Teil', i, 'über mehrere Türme:', b.tolist(), '-> je Dreieck')
        turm[m] = np.where(w[m] > 0, w[m], int(np.argmax(b)))
# 6b) Gesamtnetz (alle Türme, ohne Schürzen) für Blender: OBJ in Blender-Koordinaten X = E − 732600, Y = N − 5154900, Z = H − 2100,
#     Gruppen t1…t5 = Türme (Materialien), dazu Löcher des Scans messen (Randschleifen, die nicht am Schnitt liegen)
E0, N0, H0 = 732600.0, 5154900.0, 2100.0
vv, fvn = np.unique(FV2, return_inverse=True); fvn = fvn.reshape(-1, 3)
tt, ftn = np.unique(FT2, return_inverse=True); ftn = ftn.reshape(-1, 3)
Pg = P[vv]; UVg = UV[tt]
with open(f'{A}/tuerme_gesamt.obj', 'w') as o:
    o.write('# Cinque Torri, fünf Türme aus dem Scan (Amerigo Corradetti, CC BY 4.0), eingepasst in EPSG:32632\n')
    o.write(''.join(f'v {p[0] - E0:.4f} {p[1] - N0:.4f} {p[2] - H0:.4f}\n' for p in Pg))
    o.write(''.join(f'vt {u[0]:.6f} {u[1]:.6f}\n' for u in UVg))
    for i in range(1, 6):
        m = np.nonzero(turm == i)[0]
        o.write(f'usemtl t{i}\n')
        o.write(''.join(f'f {a+1}/{d+1} {b+1}/{e+1} {c+1}/{f_+1}\n' for (a, b, c), (d, e, f_) in zip(fvn[m], ftn[m])))
np.savez(f'{A}/tuerme_gesamt.npz', P=Pg - np.array([E0, N0, H0]), F=fvn, UV=UVg, FT=ftn, turm=turm)   # Blender-Koordinaten wie das OBJ
ka = np.concatenate([fvn[:, [0, 1]], fvn[:, [1, 2]], fvn[:, [2, 0]]])
sk = np.sort(ka, 1); u_, inv_, cnt_ = np.unique(sk, axis=0, return_inverse=True, return_counts=True)
rk = ka[cnt_[inv_.ravel()] == 1]
hG = Pg[rk, 2] - g.abfragen(G, Pg[rk, 0].ravel(), Pg[rk, 1].ravel()).reshape(-1, 2)
loch = ~(np.abs(hG - C) < .05).all(1)
nach = {int(a): int(b) for a, b in rk[loch]}
gesehen = set(); schleifen = []
for a in list(nach):
    if a in gesehen: continue
    s_ = [a]; gesehen.add(a); b = nach.get(a)
    while b is not None and b not in gesehen and len(s_) < 100000:
        s_.append(b); gesehen.add(b); b = nach.get(b)
    schleifen.append(s_)
umf = sorted([(float(np.linalg.norm(np.diff(Pg[s_ + [s_[0]]], axis=0), axis=1).sum()), len(s_), float(np.mean(Pg[s_, 2] - g.abfragen(G, Pg[s_, 0], Pg[s_, 1])))) for s_ in schleifen], reverse=True)
print('Löcher', len(schleifen), 'größte (Umfang m, Kanten, Höhe über G):', [(round(a, 1), b, round(c, 1)) for a, b, c in umf[:12]])
print('Löcher mit Umfang < 6 m:', sum(1 for a, *_ in umf if a < 6), 'Summe Umfang', round(sum(a for a, *_ in umf), 1))
# 7) Randkanten (Schnittrand) und Schürze bis G − SCHUERZE
aus = {}
for i, (kname, name, E, N, Hg) in enumerate(TUERME):
    m = turm == i + 1
    fv, ft = FV2[m], FT2[m]
    ka = np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]]); kt = np.concatenate([ft[:, [0, 1]], ft[:, [1, 2]], ft[:, [2, 0]]])
    sk = np.sort(ka, 1); u, inv, cnt = np.unique(sk, axis=0, return_inverse=True, return_counts=True)
    rand = cnt[inv.ravel()] == 1
    rk, rt = ka[rand], kt[rand]
    # nur Ränder am Schnitt (beide Ecken auf G + C ± 5 cm); Löcher des Scans bleiben
    hG = P[rk, 2] - g.abfragen(G, P[rk, 0].ravel(), P[rk, 1].ravel()).reshape(-1, 2)
    schnitt = (np.abs(hG - C) < .05).all(1)
    rk, rt = rk[schnitt], rt[schnitt]
    # Schürze: je Randkante ein Viereck nach unten, Ecken unten = gleiche Lage, Höhe G − SCHUERZE, gleiche UV
    ecken = np.unique(rk)
    unten = {int(v): len(P) + j for j, v in enumerate(ecken)}
    Pu = P[ecken].copy(); Pu[:, 2] = g.abfragen(G, Pu[:, 0], Pu[:, 1]) - SCHUERZE
    P = np.concatenate([P, Pu])
    # Kante (a, b) läuft im Dreieck gegen den Uhrzeigersinn (von außen gesehen); die Schürze liegt außen: (b, a, a', b')
    sv = [[b, a, unten[a]] for a, b in rk] + [[b, unten[a], unten[b]] for a, b in rk]
    st = [[ub, ua, ua] for ua, ub in rt] + [[ub, ua, ub] for ua, ub in rt]
    fv = np.concatenate([fv, np.array(sv, dtype=np.int64).reshape(-1, 3)]); ft = np.concatenate([ft, np.array(st, dtype=np.int64).reshape(-1, 3)])
    print(kname, 'Dreiecke', len(fv), 'davon Schürze', len(sv), 'Randkanten Schnitt', len(rk), 'Löcher-Randkanten', int((~schnitt).sum()))
    aus[kname] = (fv, ft)
# kompakt speichern: je Turm eigene Ecken- und UV-Liste
paket = {}
for kname, (fv, ft) in aus.items():
    vv, fvn = np.unique(fv, return_inverse=True); tt, ftn = np.unique(ft, return_inverse=True)
    paket[kname + '_P'] = P[vv]; paket[kname + '_F'] = fvn.reshape(-1, 3); paket[kname + '_UV'] = UV[tt]; paket[kname + '_FT'] = ftn.reshape(-1, 3)
    # Fläche und Texeldichte (Originaltextur 8192²)
    p = P[vv][fvn.reshape(-1, 3)]; a3 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    q = UV[tt][ftn.reshape(-1, 3)] * 8192; d1, d2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
    print(f'  {kname}: Oberfläche {a3.sum():.0f} m², Texel in 8K {a2.sum():.0f} ({np.sqrt(a2.sum() / a3.sum()):.1f} px/m)')
np.savez(f'{A}/tuerme.npz', **paket)
np.savez(f'{A}/boden_g.npz', G=G, fels=fels, turmflaeche=turmflaeche, wasser=wasser, zone=zone, C=C, SCHUERZE=SCHUERZE, **{k: np.float64(v) for k, v in GEBIET.items()})
rgb = np.zeros(D.shape + (3,), np.uint8)
farben = np.array([[0, 0, 0], [220, 60, 60], [60, 160, 220], [80, 200, 80], [230, 180, 40], [180, 80, 220]], np.uint8)
rgb[:] = farben[wasser] // 3
rgb[turmflaeche] = farben[wasser[turmflaeche]]
Image.fromarray(rgb).save(f'{A}/bilder/tuerme_flaechen.png')
