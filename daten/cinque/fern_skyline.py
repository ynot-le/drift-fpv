# Fernsicht Cinque Torri, Schritt 4: Skyline im Hintergrund-Durchgang. Ferner Boden vom Kreis R = 8 km bis 44 km und die Orte dort als
# Klötze (Cortina d'Ampezzo, San Vito, Selva, Colle Santa Lucia, Livinallongo, Alleghe: nur Kulisse).
# Mac mini: ~/drift/venv/bin/python -I fern_skyline.py [ziel_dreiecke_boden]
# Eingang: Höhen über fern_lib.Hoehen (dgm_umland bis 8 km, TINITALY 10 m bis ±44 km, COP-DEM GLO-30 im Rest), WorldCover (Wald +14 m),
#          zwischen/weit_albedo.npy (Farbe je Ecke als Ersatz, falls weit.bin fehlt), roh/edifici (Häuser, fern_haeuser.py)
# Ausgang: aus/skyline.glb: boden_fern_00..15 (Material „boden_fern“: das Spiel legt weit.bin über x/z), skyline_haeuser_* (Farbe je Ecke)
# Aufbau:
# - RTIN auf 20 m (x/z ±40960), Fehler k × Abstand zum fliegbaren Rechteck, senkrecht zur Fläche (√(1 + tan²)), mindestens 1 m.
# - Innen beginnt der Boden 300–900 m vor dem Kreis (unter dem Umland, das darüber zeichnet): keine Lücke an der Naht. Große Dreiecke
#   aus dem Inneren fallen weg, sonst ragten sie über die Umland-Kante in den Himmel.
# - Sichtbarkeit von 25 Punkten knapp über der Decke (y 760) über dem Rechteck: Verdecktes darf 6-mal gröber sein (SICHT_FAKTOR).
# - Erdkrümmung voll (k = 0,13). Normalen aus dem Netz: Die Spielsonne formt die Berge, das Bild ist entschattet.
import os, sys, json, math, subprocess, time
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'teufelsberg'))
import fern_lib as L
import fern_glb
import fern_haeuser as FH

ZIEL = int(sys.argv[1]) if len(sys.argv) > 1 else 205000
AUS = L.FW + 'aus/'; ZW = L.FW + 'zwischen/'; KON = L.FW + 'kontrolle/'
R = 8000.0; BIS = 44000.0
NG, S, X0 = 4097, 20.0, -40960.0
RE = L.RECHT
t0 = time.time()
def log(*a): print(*a, round(time.time() - t0, 1), 's', flush=True)

g = X0 + S * np.arange(NG)
GX, GZ = [a.astype(np.float32) for a in np.meshgrid(g, g)]
R2 = np.hypot(GX, GZ).astype(np.float32)
dr = np.hypot(np.maximum(np.maximum(RE['x0'] - GX, GX - RE['x1']), 0), np.maximum(np.maximum(RE['z0'] - GZ, GZ - RE['z1']), 0)).astype(np.float32)

# ---------------------------------------------------------------- Höhen und Wald
HO = L.Hoehen()
rech = R2 < BIS + 1500                     # innen auch: Umland und Raster verdecken den fernen Boden (Sichtbarkeit)
H = np.zeros((NG, NG), np.float32); Q = np.zeros((NG, NG), np.float32)
H[rech], Q[rech] = HO.hoehe(GX[rech], GZ[rech], mit_quelle=True)
H[~rech] = float(H[rech].mean())
log('Höhen', float(H[rech].min()), float(H[rech].max()), 'Anteil COP', round(float((Q[rech] > 1.5).mean()), 3))
kl = np.zeros((NG, NG), np.uint8); kl[rech] = L.worldcover(GX[rech], GZ[rech])
wald = ndimage.gaussian_filter((kl == 10).astype(np.float32), 1.0)
H = H + 14.0 * L.smooth(.3, .7, wald) * np.clip(2 - Q, 0, 1)
log('Wald', round(float((kl[rech] == 10).mean()), 3))
del kl, wald

# ---------------------------------------------------------------- RTIN
werkzeug = L.FW + 'rtin'
H.astype(np.float32).tofile(ZW + 'sky_h.f32')
gz_, gx_ = np.gradient(H, S); NEIG = np.sqrt(1 + np.minimum(gx_ * gx_ + gz_ * gz_, 16)).astype(np.float32); del gz_, gx_
# Sichtbarkeit: Was von keinem Punkt über dem Rechteck (Decke) zu sehen ist, darf SICHT-mal gröber sein (Täler hinter den Graten)
SICHT = float(os.environ.get('SICHT_FAKTOR', '6'))
if SICHT > 1:
    HK = (H - L.H0 - L.kruemmung(GX, GZ)).astype(np.float32)
    V2 = L.sichtbar(HK[::2, ::2], X0, 2 * S, L.augen_decke(), BIS + 3000, rand=2); del HK
    ii = np.minimum((np.arange(NG) + 1) // 2, V2.shape[0] - 1); VIS = V2[ii][:, ii]; del V2
    ring_ = (R2 > R) & (R2 < BIS)
    log('Sichtbarkeit: im fernen Boden verdeckt', round(float((~VIS[ring_]).mean()) * 100, 1), '%, dort Fehler ×', SICHT)
    from PIL import Image
    Image.fromarray((VIS[::4, ::4] * 255).astype(np.uint8)).save(L.FW + 'kontrolle/skyline_sicht.png')
else: VIS = np.ones((NG, NG), bool)
FAKTOR = ndimage.minimum_filter(np.where(VIS, 1, SICHT).astype(np.float32), size=31)    # Saum 300 m: grobe Dreiecke reichen nicht ins Sichtbare
def netz(k):
    G = (np.maximum(1.0, k * dr) * NEIG * FAKTOR).astype(np.float32)
    G[R2 < R - 1200] = 1e9; G[R2 > BIS + 600] = 1e9
    G.tofile(ZW + 'sky_g.f32')
    subprocess.run([werkzeug, str(NG), ZW + 'sky_h.f32', ZW + 'sky_g.f32', ZW + 'sky_t.u32'], check=True, capture_output=True)
    T = np.fromfile(ZW + 'sky_t.u32', np.uint32).reshape(-1, 3).astype(np.int64)
    r = np.hypot(GX.ravel()[T], GZ.ravel()[T])
    return T[(r.min(1) >= R - 900) & (r.min(1) <= BIS)]
lo, hi = 1e-5, 1e-1
for it in range(14 if 'K_FEST' not in os.environ else 0):      # K_FEST: feste Fehlergrenze statt Dreieckszahl
    k = math.sqrt(lo * hi); T = netz(k)
    if len(T) > ZIEL: lo = k
    else: hi = k
k = float(os.environ.get('K_FEST', hi)); T = netz(k)
log('RTIN k', round(k, 6), 'Dreiecke', len(T), 'Fehler (lotrecht, flach) bei 5 / 10 / 20 / 40 km', [round(max(1, k * a), 1) for a in (4500, 9500, 19500, 39500)])

benutzt, inv = np.unique(T.ravel(), return_inverse=True); F = inv.reshape(-1, 3)
px = GX.ravel()[benutzt].astype(np.float64); pz = GZ.ravel()[benutzt].astype(np.float64)
py = H.ravel()[benutzt].astype(np.float64) - L.H0 - L.kruemmung(px, pz)
P = np.stack([px, py, pz], 1).astype(np.float32)
a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; ny = np.cross(b - a, c - a)[:, 1]
F[ny < 0] = F[ny < 0][:, [0, 2, 1]]
NRM = fern_glb.normalen(P, F)
# Farbe je Ecke (Ersatz ohne weit.bin): Albedo des weiten Bilds, 30 m weich, linear
alb = np.load(ZW + 'weit_albedo.npy').astype(np.float32)
alb = ndimage.gaussian_filter(alb, (1.5, 1.5, 0))
ii = (pz - (-40960)) / 20 - .5; jj = (px - (-40960)) / 20 - .5
FARBE = np.stack([ndimage.map_coordinates(alb[..., q], [ii, jj], order=1, mode='nearest') for q in range(3)], 1)
FARBE = (np.clip(FARBE, 0, 1) * 255 + .5).astype(np.uint8)
del alb

teile = []; drei_boden = 0
tm = P[F].mean(1); ang = ((np.degrees(np.arctan2(tm[:, 0], -tm[:, 2])) + 360) % 360 // 22.5).astype(int)
rr = np.hypot(tm[:, 0], tm[:, 2])
for s in range(16):
    baender = [(0, 1e9)]
    if len(np.unique(F[ang == s].ravel())) >= 65536: baender = [(0, 16000), (16000, 1e9)]
    for bnd, (r0, r1) in enumerate(baender):
        sel = (ang == s) & (rr >= r0) & (rr < r1)
        f = F[sel]
        if not len(f): continue
        u, iv = np.unique(f.ravel(), return_inverse=True)
        assert len(u) < 65536, len(u)
        teile.append(dict(name=f'boden_fern_{s:02d}_{bnd}', p=P[u], f=iv.reshape(-1, 3), n=NRM[u], farbe=FARBE[u], material='boden_fern', extras=dict(boden='weit')))
        drei_boden += len(f)
log('Boden', drei_boden, 'Dreiecke', len(teile), 'Netze')
np.savez_compressed(ZW + 'skyline_netz.npz', p=P, f=F)

# ---------------------------------------------------------------- Häuser (Kulisse)
fl = FH.flaeche_aus_netz(P, F)
t1, s1 = FH.haeuser(R, 15000, 'klotz', fl, min_flaeche=60, name='skyline_haeuser')
t2, s2 = FH.haeuser(15000, 26000, 'klotz', fl, min_flaeche=150, name='skyline_haeuser_weit')
log('Häuser', s1, s2)
teile += t1 + t2
extras = dict(kreis_m=R, bis_m=BIS, dreiecke_boden=int(drei_boden), haeuser=dict(bis15km=s1, bis26km=s2),
              erdkruemmung='y -= (x^2 + z^2) * 0.87 / (2 * 6371000)',
              quellen='TINITALY 1.1 (INGV, CC BY 4.0), Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 und © Airbus Defence and Space GmbH 2014-2018, Copernicus/EU/ESA), '
                      'dgm_umland (MASE/PST, Regione del Veneto), ESA WorldCover 2021 (CC BY 4.0), Edifici Regione del Veneto (IODL 2.0)')
groesse = fern_glb.schreiben(AUS + 'skyline.glb', teile, extras)
json.dump(dict(k=k, dreiecke_boden=int(drei_boden), haeuser=[s1, s2], mb=round(groesse / 1048576, 2), netze=len(teile)), open(ZW + 'skyline_stat.json', 'w'), indent=1)
log('skyline.glb', round(groesse / 1048576, 2), 'MB', len(teile), 'Netze')
log('FERTIG')
