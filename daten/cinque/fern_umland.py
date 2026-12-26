# Fernsicht Cinque Torri, Schritt 3: Umland im Hauptdurchgang vom Rasterrand (x/z ±2560) bis knapp über den Kreis R = 8 km.
# Mac mini: ~/drift/venv/bin/python -I fern_umland.py [ziel_dreiecke]
# Eingang: gelaende/dgm_umland.tif (5 m), gelaende/dgm_spiel.tif (1 m; Rasterrand wie hoehe.bin = jeder zweite Punkt), TINITALY/COP
#          über fern_lib.Hoehen (am Kreis dieselben Höhen wie die Skyline), wald/ring.npz (Kronenteppich, Baustein Bäume),
#          ESA WorldCover 2021 (Wald, wo der Teppich keine Messung hat), tools/fern/rtin.c
# Ausgang: fern/aus/umland.glb (Sektoren, ohne UV: das Spiel legt umland.bin/weit.bin über x/z), fern/zwischen/umland_netz.npz
#          (Ecken mit Höhe ohne Erdkrümmung und Dreiecke: Fuß der Häuser), fern/zwischen/umland_stat.json, kontrolle/umland_*.png
# Aufbau:
# - Boden: Gelände, am Rasterrand genau das Spielgelände, Übergang über 40 m. Erdkrümmung (k = 0,13) wächst vom Rand über 600 m an.
# - Wald als weicher Kronenteppich: mittlere Kronenhöhe × 0,9 dort, wo die Deckung (20 m geglättet) über 30–70 % steigt;
#   am Rasterrand wächst er erst 200–700 m außerhalb an (innen stehen die Einzelbäume des Spiels, davor die des Baumrings, fern_baumring.py).
# - Sichtbarkeit von 25 Punkten knapp über der Decke (y 760) über dem Rechteck: Verdecktes darf 6-mal gröber sein (SICHT_FAKTOR).
# - RTIN mit Fehlergrenze k × Abstand zum fliegbaren Rechteck (mindestens 0,25 m), senkrecht zur Fläche gemessen (an steilen Wänden
#   darf der lotrechte Fehler um √(1 + tan² Neigung) größer sein), k so, dass das Ziel an Dreiecken erreicht wird.
# - Innen am Rasterrand ein 8 m tiefer Randstreifen (zur Mitte gewandt): verdeckt Spalten zu den gröberen Stufen des Spielgeländes.
# - Normalen aus dem Netz (flächengewichtet): Die Bilder sind entschattet, die Spielsonne formt die Hänge.
import os, sys, json, math, subprocess, time
import numpy as np
from scipy import ndimage
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'teufelsberg'))
import fern_lib as L
import fern_glb

ZIEL = int(sys.argv[1]) if len(sys.argv) > 1 else 290000
AUS = L.FW + 'aus/'; ZW = L.FW + 'zwischen/'; KON = L.FW + 'kontrolle/'
for d in (AUS, ZW, KON): os.makedirs(d, exist_ok=True)
R = 8000.0; LOCH = L.LOCH
NG, S, X0 = 4097, 4.0, -8192.0
RE = L.RECHT
t0 = time.time()
def log(*a): print(*a, round(time.time() - t0, 1), 's', flush=True)

g = X0 + S * np.arange(NG)
GX, GZ = [a.astype(np.float32) for a in np.meshgrid(g, g)]
CHEB = np.maximum(np.abs(GX), np.abs(GZ)); R2 = np.hypot(GX, GZ).astype(np.float32)
dr = np.hypot(np.maximum(np.maximum(RE['x0'] - GX, GX - RE['x1']), 0), np.maximum(np.maximum(RE['z0'] - GZ, GZ - RE['z1']), 0)).astype(np.float32)

# ---------------------------------------------------------------- Boden
HO = L.Hoehen()
rech = R2 < R + 700
H = np.full((NG, NG), np.nan, np.float32); H[rech] = HO.hoehe(GX[rech], GZ[rech])
H[~rech] = np.nanmean(H[rech])
log('Boden', np.nanmin(H[rech]), np.nanmax(H[rech]))
import rasterio
with rasterio.open(L.ROH + 'gelaende/dgm_spiel.tif') as d: Y1 = d.read(1).astype(np.float32)
band = (CHEB <= LOCH + 48) & (CHEB >= LOCH - 8)
D1 = ndimage.map_coordinates(Y1, [np.clip(GZ[band] + 2560, 0, 5120), np.clip(GX[band] + 2560, 0, 5120)], order=1, mode='nearest') + L.H0
w = np.clip((CHEB[band] - LOCH) / 40, 0, 1); w = w * w * (3 - 2 * w)
abw_rand = float(np.abs(D1 - H[band])[CHEB[band] <= LOCH + .01].max())
H[band] = D1 * (1 - w) + H[band] * w
log('Rasterrand: größte Abweichung dgm_umland gegen Spielgelände', round(abw_rand, 2), 'm')
del Y1, D1

# ---------------------------------------------------------------- Kronenteppich (5-m-Gitter des Rings)
r = np.load(L.ROH + 'wald/ring.npz')
hk = r['hoehe'].astype(np.float32); dk = r['deckung'].astype(np.float32) / 255; gem = r['gemessen'].astype(bool)
n5 = hk.shape[0]; g5 = -8000 + 5 * np.arange(n5)
X5, Z5 = np.meshgrid(g5, g5)
ohne = ~gem
kl = np.zeros(hk.shape, np.uint8); kl[ohne] = L.worldcover(X5[ohne], Z5[ohne])
dw = (kl == 10).astype(np.float32)
d = np.where(gem, dk, dw); h = np.where(gem & np.isfinite(hk), hk, 13.0); h = np.where(np.isfinite(h), h, 0)
A_ = ndimage.gaussian_filter(h * d, 4.0); B_ = ndimage.gaussian_filter(d, 4.0)       # 20 m weich: Volumen, die Kanten zeigt das Bild
kh = A_ / np.maximum(B_, 1e-3) * .9 * L.smooth(.3, .7, B_)
ch5 = np.maximum(np.abs(X5), np.abs(Z5))
# Hinter dem Rasterrand stehen bis 650 m Einzelbäume (fern_baumring.py, Baumring): der Teppich wächst erst dort an, wo sie ausdünnen (vorher 10–50 m)
kh *= L.smooth(LOCH + L.BAUMRING['teppich'][0], LOCH + L.BAUMRING['teppich'][1], ch5)
log('Teppich: Anteil Fläche (Ring außerhalb des Rasters)', round(float((kh > 3)[ch5 > LOCH].mean()), 3), 'Höhe 50/90 %', np.percentile(kh[kh > 3], [50, 90]).round(1),
    'gemessen', round(float(gem[ch5 > LOCH].mean()), 3))
K4 = ndimage.map_coordinates(kh.astype(np.float32), [(GZ + 8000) / 5, (GX + 8000) / 5], order=1, mode='constant', cval=0).astype(np.float32)
HB = H.copy()                                                             # Boden ohne Teppich (für Häuser)
H = H + K4
del X5, Z5, kl, dw, d, h, A_, B_, hk, dk

# ---------------------------------------------------------------- RTIN
werkzeug = L.FW + 'rtin'; quelle = os.path.expanduser('~/drift/wt/cinque/tools/fern/rtin.c')
if not os.path.exists(werkzeug) or os.path.getmtime(werkzeug) < os.path.getmtime(quelle):
    subprocess.run(['clang', '-O3', '-o', werkzeug, quelle, '-lm'], check=True)
H.astype(np.float32).tofile(ZW + 'rtin_h.f32')
ia = int((-LOCH - X0) / S); ib = int((LOCH - X0) / S)
gz_, gx_ = np.gradient(ndimage.gaussian_filter(H, 1.5), S); NEIG = np.sqrt(1 + np.minimum(gx_ * gx_ + gz_ * gz_, 16)).astype(np.float32); del gz_, gx_
# Sichtbarkeit: Was von keinem Punkt über dem Rechteck (Decke) zu sehen ist, darf SICHT-mal gröber sein (Rückseiten, Mulden hinter Graten)
SICHT = float(os.environ.get('SICHT_FAKTOR', '6'))
if SICHT > 1:
    HK = (H - L.H0 - L.kruemmung(GX, GZ)).astype(np.float32)
    V2 = L.sichtbar(HK[::2, ::2], X0, 2 * S, L.augen_decke(), 12500.0, rand=2); del HK
    ii = np.minimum((np.arange(NG) + 1) // 2, V2.shape[0] - 1); VIS = V2[ii][:, ii]; del V2
    ring_ = (CHEB > LOCH) & (R2 < R)
    log('Sichtbarkeit: im Umland verdeckt', round(float((~VIS[ring_]).mean()) * 100, 1), '%, dort Fehler ×', SICHT)
    from PIL import Image
    Image.fromarray((VIS[::4, ::4] * 255).astype(np.uint8)).save(KON + 'umland_sicht.png')
else: VIS = np.ones((NG, NG), bool)
FAKTOR = ndimage.minimum_filter(np.where(VIS, 1, SICHT).astype(np.float32), size=51)    # Saum 100 m: grobe Dreiecke reichen nicht ins Sichtbare
def grenze(k):
    G = (np.maximum(.25, k * dr) * NEIG * FAKTOR).astype(np.float32)
    G[(CHEB >= LOCH) & (CHEB <= LOCH + 8)] = .15
    G[R2 > R + 400] = 1e9
    G[CHEB < LOCH] = 1e9
    for i in (ia, ib):
        G[ia:ib + 1:8, i] = 0; G[i, ia:ib + 1:8] = 0                     # Rand alle 32 m fest
    return G
def netz(k):
    grenze(k).tofile(ZW + 'rtin_g.f32')
    subprocess.run([werkzeug, str(NG), ZW + 'rtin_h.f32', ZW + 'rtin_g.f32', ZW + 'rtin_t.u32'], check=True, capture_output=True)
    T = np.fromfile(ZW + 'rtin_t.u32', np.uint32).reshape(-1, 3).astype(np.int64)
    cx = GX.ravel()[T].mean(1); cz = GZ.ravel()[T].mean(1)
    T = T[np.maximum(np.abs(cx), np.abs(cz)) > LOCH]
    rr = np.hypot(GX.ravel()[T], GZ.ravel()[T]); return T[rr.min(1) < R]
lo, hi = 1e-5, 1e-2
for it in range(12 if 'K_FEST' not in os.environ else 0):      # K_FEST: feste Fehlergrenze statt Dreieckszahl
    k = math.sqrt(lo * hi); T = netz(k)
    if len(T) > ZIEL: lo = k
    else: hi = k
k = float(os.environ.get('K_FEST', hi)); T = netz(k); log('RTIN k', round(k, 6), 'Dreiecke', len(T), 'Fehler bei 1 / 3 / 5 km', [round(max(.25, k * a), 2) for a in (1000, 3000, 5000)])

# ---------------------------------------------------------------- Ecken, Erdkrümmung, Normalen
benutzt, inv = np.unique(T.ravel(), return_inverse=True); F = inv.reshape(-1, 3)
px = GX.ravel()[benutzt].astype(np.float64); pz = GZ.ravel()[benutzt].astype(np.float64); ph = H.ravel()[benutzt].astype(np.float64)
py = ph - L.H0 - L.kruemmung(px, pz)
P = np.stack([px, py, pz], 1).astype(np.float32)
# Ausrichtung: Normale nach oben (y > 0)
a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; ny = np.cross(b - a, c - a)[:, 1]
F[ny < 0] = F[ny < 0][:, [0, 2, 1]]
NRM = fern_glb.normalen(P, F); NRM /= np.linalg.norm(NRM, axis=1, keepdims=True)
ch_ = np.maximum(np.abs(P[F][..., 0]), np.abs(P[F][..., 2]))
log('Ecken', len(P), 'Dreiecke', len(F), '; Dreiecke mit Ecke im Raster (muss 0 sein):', int((ch_ < LOCH - .01).any(1).sum()))

# Randstreifen am Rasterrand
kk = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); ks = np.sort(kk, 1)
ku, kc = np.unique(ks, axis=0, return_counts=True); einmal = ku[kc == 1]
che = np.maximum(np.abs(P[einmal][..., 0]), np.abs(P[einmal][..., 2]))
innen = (np.abs(che - LOCH) < .01).all(1)
# nur Kanten, die wirklich auf einer Seite des Quadrats liegen (beide Ecken gleiche Seite)
e = einmal[innen]; pa, pb = P[e[:, 0]], P[e[:, 1]]
gleich = ((np.abs(pa[:, 0] - pb[:, 0]) < .01) & (np.abs(np.abs(pa[:, 0]) - LOCH) < .01)) | ((np.abs(pa[:, 2] - pb[:, 2]) < .01) & (np.abs(np.abs(pa[:, 2]) - LOCH) < .01))
e = e[gleich]
n0 = len(P); un = np.unique(e.ravel()); neu = {int(v): n0 + i for i, v in enumerate(un)}
P2 = P[un].copy(); P2[:, 1] -= 8.0
SF = []
for va, vb in e:
    a_, b_ = int(va), int(vb); a2, b2 = neu[a_], neu[b_]
    SF.append((a_, b_, b2)); SF.append((a_, b2, a2))
SF = np.array(SF, np.int64)
PA = np.concatenate([P, P2]); NA = np.concatenate([NRM, NRM[un]])
a, b, c = PA[SF[:, 0]], PA[SF[:, 1]], PA[SF[:, 2]]; n_ = np.cross(b - a, c - a); m_ = (a + b + c) / 3
falsch = (n_[:, 0] * -m_[:, 0] + n_[:, 2] * -m_[:, 2]) < 0
SF[falsch] = SF[falsch][:, [0, 2, 1]]
pa, pb = P[e[:, 0]], P[e[:, 1]]; seiten = {}
for nm, m_s in (('west', np.abs(pa[:, 0] + LOCH) + np.abs(pb[:, 0] + LOCH) < .02), ('ost', np.abs(pa[:, 0] - LOCH) + np.abs(pb[:, 0] - LOCH) < .02),
                ('nord', np.abs(pa[:, 2] + LOCH) + np.abs(pb[:, 2] + LOCH) < .02), ('sued', np.abs(pa[:, 2] - LOCH) + np.abs(pb[:, 2] - LOCH) < .02)):
    seiten[nm] = round(float(np.linalg.norm((pa[m_s] - pb[m_s])[:, [0, 2]], axis=1).sum()))
log('Randstreifen', len(e), 'Kanten, Länge je Seite (soll je', int(2 * LOCH), 'm):', seiten)
FA = np.concatenate([F, SF])

# ---------------------------------------------------------------- Sektoren (16 × 22,5°), je < 65536 Ecken
tm = PA[FA].mean(1); ang = (np.degrees(np.arctan2(tm[:, 0], -tm[:, 2])) + 360) % 360
sek = (ang // 22.5).astype(int)
teile = []; dreiecke = 0
for s in range(16):
    f = FA[sek == s]
    if not len(f): continue
    u, iv = np.unique(f.ravel(), return_inverse=True)
    if len(u) >= 65536: raise SystemExit('Sektor zu groß')
    teile.append(dict(name=f'umland_{s:02d}', p=PA[u], f=iv.reshape(-1, 3), n=NA[u], material='umland'))
    dreiecke += len(f)
extras = dict(kreis_m=R, raster_m=LOCH, erdkruemmung='y -= (x^2 + z^2) * 0.87 / (2 * 6371000) * Rampe (0 am Rasterrand, voll nach 600 m)',
              dreiecke=int(dreiecke), quellen='Gelände: dgm_umland (MASE/PST LiDAR CC BY 4.0, Regione del Veneto IODL 2.0, TINITALY CC BY 4.0); Teppich: ring.npz (CHM Cortina, nDSM PST), ESA WorldCover 2021')
groesse = fern_glb.schreiben(AUS + 'umland.glb', teile, extras)
log('umland.glb', round(groesse / 1048576, 2), 'MB', dreiecke, 'Dreiecke', len(teile), 'Netze')
np.savez_compressed(ZW + 'umland_netz.npz', p=P, f=F, h_boden=HB.ravel()[benutzt].astype(np.float32))
np.savez_compressed(ZW + 'umland_boden.npz', hb=HB.astype(np.float32), k4=K4.astype(np.float16), x0=X0, s=S)
json.dump(dict(k=k, dreiecke=int(dreiecke), ecken=int(len(PA)), randstreifen=int(len(e)), abw_rand_m=abw_rand, mb=round(groesse / 1048576, 2)), open(ZW + 'umland_stat.json', 'w'), indent=1)

# Kontrolle: Netzdichte und Teppich
k_ = 8; dichte = np.zeros((NG // k_ + 1, NG // k_ + 1), np.float32)
ti = ((tm[:len(F), 2] - X0) / S / k_).astype(int); tj = ((tm[:len(F), 0] - X0) / S / k_).astype(int)
np.add.at(dichte, (ti, tj), 1)
bild = np.clip(np.log1p(dichte) / np.log1p(dichte.max()) * 255, 0, 255).astype(np.uint8)
tep = np.clip(K4[::k_, ::k_] * 8, 0, 255).astype(np.uint8)
Image.fromarray(np.concatenate([bild, tep[:bild.shape[0], :bild.shape[1]]], 1)).save(KON + 'umland_dichte_teppich.png')
log('FERTIG')
