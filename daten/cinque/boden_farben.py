# Boden Cinque Torri, Schritt 2: Farben je Belag aus Sentinel-2 (10 m), entmischt nach Anteilen.
# Ein 10-m-Bildpunkt mischt Wald, Wiese und Fels/Geröll. Je Zelle: Anteile f_T (Baum/Latsche), f_V (Wiese), f_R (Fels, Geröll, Weg),
# dann je Belag ein glattes Farbfeld (Bodenreflexion B4/B3/B2 = linear R/G/B) aus einer gewichteten Ausgleichsrechnung im Fenster (σ 25 m),
# so dass die Mischung der Belagsfarben das Satellitenbild wieder ergibt. Damit malt das Bodenbild später scharfe Grenzen (Kronen aus dem CHM,
# Wiese/Fels aus Gelände und Muster) und behält trotzdem die echten Farben und ihre Verläufe.
#   Baumanteil: so, wie boden_bild.py Kronen malt: Kronen der Baumliste (baeume.json) und gemessenes Kronendach (wald/kronen_spiel.npz, >= 1 m),
#   ohne Messung (Südwesthälfte) zusätzlich WorldCover-Wald (geeicht am gemessenen Teil, gespeichert als f_zusatz). Kleine Steinanteile gehen an die Wiese.
#   Schatten der Aufnahme (Sonne 56,6° / Gitter 151,8°, Schlagschatten und Eigenschatten aus dem DGM, SCL 2/3) zählen nicht für die Farben.
# Ergebnis: zwischen/farben_10m.npz (Gitter 512 x 512 wie s2_10m) mit f (3, n, n), C (3 Belage, 3 Kanäle, n, n), f_zusatz, endglieder, schatten.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_farben.py
import os, sys, numpy as np
from scipy import ndimage as nd
from scipy.optimize import nnls
Z = os.path.expanduser('~/drift/roh/cinque/boden/zwischen/')
s = np.load(Z + 's2_10m.npz'); refl = s['refl'].astype(np.float64); scl = s['scl']; el, az = s['sonne']
n = refl.shape[1]
X = np.stack([refl[2], refl[1], refl[0], refl[3]])                 # R, G, B, NIR
ndvi = (X[3] - X[0]) / (X[3] + X[0] + 1e-6)

# --- Schatten der Aufnahme aus dem 10-m-DGM (mit 3 km Rand) ---
D = np.load(Z + 'dgm_10m.npz'); h = D['h'].astype(np.float64); rand = int((-D['x0'] - 2560) // 10)
hs = nd.gaussian_filter(h, .7)
gz, gx = np.gradient(hs, 10.)
azg = np.radians(az - 2.2); elr = np.radians(el)
sx, sz, sy = np.sin(azg) * np.cos(elr), -np.cos(azg) * np.cos(elr), np.sin(elr)          # Richtung zur Sonne (x Ost, z Süd)
nrm = np.sqrt(gx ** 2 + gz ** 2 + 1)
cosi = (-gx * sx - gz * sz + sy) / nrm
schlag = np.zeros_like(h, bool)
dx, dz = sx / np.hypot(sx, sz), sz / np.hypot(sx, sz); tanel = np.tan(elr)
ii, jj = np.meshgrid(np.arange(h.shape[1]), np.arange(h.shape[0]))
for k in range(1, 300):                                             # bis 3 km zur Sonne hin
    d = k * 10.
    hp = nd.map_coordinates(h, [jj + dz * k, ii + dx * k], order=1, mode='nearest')
    schlag |= hp > h + d * tanel + 1.0
schatten_g = (schlag | (cosi < .08))[rand:rand + n, rand:rand + n]
schatten = schatten_g | np.isin(scl, [2, 3])
print('Schatten der Aufnahme: %.1f %% (Schlagschatten %.1f %%, SCL %.1f %%)' % (100 * schatten.mean(), 100 * schatten_g.mean(), 100 * np.isin(scl, [2, 3]).mean()), flush=True)

# --- Baumanteil: Kronen der Baumliste des Bausteins Bäume (baeume.json: x, z, Höhe, Kronenbreite, Art) als Scheiben auf 1 m, so wie
#     boden_bild.py sie malt (Radius 0,96 x halbe Kronenbreite). So passen Anteile, Farben und gemalte Kronen überall zusammen, auch dort,
#     wo die Bäume nachempfunden sind. Ersatz ohne Liste: Kronenhöhe (wald/kronen_spiel.npz) bzw. eigenes CHM-Stück ---
bq = [q for q in (os.path.expanduser('~/drift/wt/cinque/assets/cinque/baeume.json'), os.path.expanduser('~/drift/roh/cinque/wald/out/baeume.json')) if os.path.exists(q)]
kq = os.path.expanduser('~/drift/roh/cinque/wald/kronen_spiel.npz')
if bq:
    import json
    I = np.array([e[:4] for e in json.load(open(bq[0]))['instanzen']], np.float64)
    dek = np.zeros((5120, 5120), bool)
    for x, z, hb, kb in I:
        r = max(kb * .5, .4) * .96; i0, i1 = int(np.floor(x - r + 2560)), int(np.ceil(x + r + 2560)); j0, j1 = int(np.floor(z - r + 2560)), int(np.ceil(z + r + 2560))
        i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, 5119), min(j1, 5119)
        if i1 < i0 or j1 < j0: continue
        xi = np.arange(i0, i1 + 1) - 2560 + .5 - x; zj = np.arange(j0, j1 + 1) - 2560 + .5 - z
        dek[j0:j1 + 1, i0:i1 + 1] |= (zj[:, None] ** 2 + xi[None, :] ** 2) <= r * r
    print('Kronen der Liste %s (%d Bäume): Deckung %.3f' % (bq[0], len(I), dek.mean()), flush=True)
    if os.path.exists(kq):                                       # dazu das gemessene Kronendach (Kronenhöhe >= 1 m), so wie boden_bild.py es malt
        hk = np.load(kq)['h'][:5120, :5120]; dek |= np.nan_to_num(hk.astype(np.float32)) >= 1.0; del hk
    baum10 = dek.reshape(n, 10, n, 10).mean((1, 3)); da10 = np.ones((n, n), bool)
    print('Baumanteil (Liste und gemessenes Kronendach) %.3f' % dek.mean(), flush=True); del dek
    # Ohne Messung der Kronenhöhe (Südwesthälfte) ist die Liste dünner als der echte Wald: dort Kronendach nach WorldCover (Klasse Bäume,
    # geglättet), geeicht am gemessenen Teil (Kronendeckung je Anteil WorldCover-Baum). boden_bild.py malt diesen Zusatz als Kronen ohne Listenbaum
    mess10 = (np.load(kq)['quelle'][:5120, :5120] > 0).reshape(n, 10, n, 10).mean((1, 3)) if os.path.exists(kq) else np.zeros((n, n))
    wca = np.load(Z + 'wc_anteile_10m.npy').astype(np.float64)[..., 0]; wct = nd.gaussian_filter(wca, 1.0)
    gm = (mess10 > .95) & (wct > .6)
    eich = float(baum10[gm].mean() / wct[gm].mean()) if gm.sum() > 100 else .7
    zusatz = (1 - mess10) * np.clip(eich * wct - baum10, 0, 1)
    baum10 = np.clip(baum10 + zusatz, 0, 1)
    print('Ohne Messung: Kronendach nach WorldCover x %.2f, Zusatz im Mittel %.3f (in Zellen ohne Messung %.3f)' % (eich, zusatz.mean(), zusatz[mess10 < .05].mean()), flush=True)
elif os.path.exists(kq):
    k = np.load(kq); hk = k['h'][:5120, :5120].astype(np.float32)
    baum10 = (hk >= 1.0).reshape(n, 10, n, 10).mean((1, 3)); da10 = np.isfinite(hk).reshape(n, 10, n, 10).mean((1, 3)) > .95
    print('Baumanteil aus kronen_spiel.npz, gemessen %.2f' % da10.mean(), flush=True); del hk
else:
    chm = np.load(Z + 'chm_1m.npy').astype(np.float32); da = np.load(Z + 'chm_da_1m.npy')
    baum10 = (chm >= 1.0).reshape(n, 10, n, 10).mean((1, 3)); da10 = da.reshape(n, 10, n, 10).mean((1, 3)) > .95
    del chm, da

# --- Endglieder aus reinen Zellen ---
frei = ~schatten
T = np.median(X[:, frei & da10 & (baum10 > .92)], 1)
V = np.median(X[:, frei & da10 & (baum10 < .02) & (ndvi > .72)], 1)
hell = X[1] > np.percentile(X[1][frei], 97)
R = np.median(X[:, frei & (ndvi < .10) & hell], 1)
E = np.stack([T, V, R], 1)                                             # (4 Kanäle, 3 Endglieder)
print('Endglieder R G B NIR:\n  Baum ', T.round(4), '\n  Wiese', V.round(4), '\n  Fels ', R.round(4), flush=True)

# --- Anteile je Zelle ---
f = np.zeros((3, n, n))
w = np.array([1., 1., 1., .35])                                     # NIR weniger stark (Wiesen unterscheiden sich darin stark)
Ew = E * w[:, None]; gross = 4.                                     # Summe = 1 als schwere Zusatzzeile
A = np.vstack([Ew, gross * np.ones((1, 3))])
for j in range(n):
    for i in range(n):
        x = X[:, j, i] * w
        if da10[j, i]:
            fT = min(baum10[j, i], 1.)
            A2 = np.vstack([Ew[:, 1:], gross * np.ones((1, 2))]); b2 = np.concatenate([x - fT * Ew[:, 0], [gross * (1 - fT)]])
            fv, _ = nnls(A2, b2); f[:, j, i] = [fT, fv[0], fv[1]]
        else:
            fv, _ = nnls(A, np.concatenate([x, [gross]])); f[:, j, i] = fv
f = np.clip(f, 0, None); f /= f.sum(0, keepdims=True) + 1e-9
# In Schattenzellen sind die Anteile unsicher: aus den Nachbarn (normierte Faltung), Baumanteil aus dem CHM bleibt
g = (~schatten).astype(np.float64)
nf = lambda a: nd.gaussian_filter(a * g, 2.5) / (nd.gaussian_filter(g, 2.5) + 1e-6)
q = f[1] / (f[1] + f[2] + 1e-9)                                     # Wiese an der Nicht-Baum-Fläche
fT = np.where(schatten & ~da10, nf(f[0]), f[0]); q = np.where(schatten, nf(q), q)
# Wo Kronen fast die ganze Zelle decken, ist die Teilung Wiese/Fels des kleinen Rests unsicher: dort aus den Nachbarn (gewichtet mit dem Rest)
rest = np.clip(1 - fT, 0, 1); qn = nd.gaussian_filter(q * rest, 1.5) / (nd.gaussian_filter(rest, 1.5) + 1e-6)
q = (q * rest + qn * .15) / (rest + .15)
f = np.stack([fT, q * (1 - fT), (1 - q) * (1 - fT)])
# Kleine Steinanteile (unter rund 10 %) sind meist Streuung des Wiesenspektrums (trockenes Gras ist heller), keine Steine: sie gehen an die Wiese,
# deren Farbfeld die Helligkeit dann mitnimmt. Sonst läge über jeder Alm ein gleichmäßiges Salz aus Steinchen
fr = f[2] * (lambda t: t * t * (3 - 2 * t))(np.clip((f[2] - .04) / .12, 0, 1))
f = np.stack([f[0], f[1] + f[2] - fr, fr])
print('Anteile im Mittel: Baum %.2f Wiese %.2f Fels/Geröll %.2f' % tuple(f.reshape(3, -1).mean(1)), flush=True)

# --- Farbfelder je Belag: gewichtete Ausgleichsrechnung im Fenster, Vorwert = Endglied ---
sig, lam = 2.5, .08                                                  # 25 m; lam = Gewicht des Vorwerts (Anteil-Quadrate)
G = lambda a: nd.gaussian_filter(a, sig, mode='nearest')
M = np.zeros((n, n, 3, 3)); b = np.zeros((n, n, 3, 3))           # M[...,c,d], b[...,c,kanal]
for c in range(3):
    for d in range(3): M[..., c, d] = G(f[c] * f[d] * g)
for c in range(3):
    for k in range(3): b[..., c, k] = G(f[c] * X[k] * g)
Mreg = M + lam * np.eye(3)
breg = b + lam * E[:3].T[None, None]                                 # E[:3].T: (Belag, Kanal)
C = np.linalg.solve(Mreg, breg)                                      # (n, n, Belag, Kanal)
C = np.clip(C, .005, .8).transpose(2, 3, 0, 1)                      # (Belag, Kanal, n, n)
# Wo ein Belag in der Umgebung kaum vorkommt, ist sein Feld unsicher: zum Vorwert hin, je nach Gewicht; dann in einen glaubhaften Bereich
gew = np.stack([G(f[c] * g) for c in range(3)])                      # Anteil des Belags im Fenster
for c in range(3):
    v = E[:3, c][:, None, None]; s = ss_ = np.clip((gew[c] - .03) / .17, 0, 1)
    C[c] = v + (C[c] - v) * s
    C[c] = np.clip(C[c], v * .55, v * 1.7)                           # Helligkeit je Kanal höchstens -45 % / +70 % vom Endglied
# Farbton: Wiese und Bäume grün (G über R und B), Fels neutral bis warm
for c in (0, 1):
    C[c][0] = np.minimum(C[c][0], C[c][1] * .92); C[c][2] = np.minimum(C[c][2], C[c][1] * .72)
C[2][2] = np.minimum(C[2][2], C[2][1] * .98); C[2][0] = np.clip(C[2][0], C[2][1] * .97, C[2][1] * 1.2)
C = C.astype(np.float32)
rueck = np.einsum('cjk,cdjk->djk', f, C)
fehler = np.abs(rueck - X[:3])[:, ~schatten].mean(1)
print('Rückrechnung mittlerer Fehler R G B:', fehler.round(4), flush=True)
for c, nm in enumerate(('Baum', 'Wiese', 'Fels')):
    m = f[c] > .5
    print('  %s Farbe (Median, Anteil > 0,5): %s' % (nm, np.median(C[c][:, m], 1).round(4)), flush=True)
np.savez_compressed(Z + 'farben_10m.npz', f=f.astype(np.float32), C=C, f_zusatz=(zusatz if bq else np.zeros((n, n))).astype(np.float32), endglieder=E.astype(np.float32), schatten=schatten,
                    ndvi=ndvi.astype(np.float32), chm_da=da10, baum_chm=baum10.astype(np.float32))
print('FERTIG')
