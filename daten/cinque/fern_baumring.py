# Fernsicht Cinque Torri, Schritt 3b (Nachbesserung 24.12.2026, Mangel CT-06): Baumring außerhalb des Rasters, assets/cinque/fern/baumring.json.
# Vorher endete der Wald hart am Rasterrand (x/z ±2560), rund 110 m hinter dem Kartenrand im Osten, Westen und Süden; dahinter lag das Umland baumlos
# und glatt grün (der Kronenteppich in umland.glb ist nur eine weiche Erhebung in der Farbe des Satellitenbilds).
# Jetzt stehen Bäume bis 650 m hinter dem Rasterrand, voll dicht bis 200 m, danach ausgeblendet; im selben Band wächst der Kronenteppich des Umlands
# erst an (fern_umland.py, BAUMRING in fern_lib.py). Das Spiel zeichnet die Ringbäume wie die übrigen als Baumbild und in der Nähe als Modell
# (src/berlin.js waldBauen, Beschreibung „baumring“), ohne Aufprall (außerhalb des Kartenrands).
# Mac mini: ~/drift/venv/bin/python -I fern_baumring.py <ziel.json>      (nach fern_umland.py: die Fußhöhe kommt aus dessen Netz)
# Eingang: wald/ring.npz (Baustein Bäume: Deckung je 5-m-Zelle aus CHM 2021 Cortina und nDSM PST), ESA WorldCover 2021 (wo nicht gemessen),
#          assets/cinque/baeume.json (Arten, Höhen und Kronen der Bäume am Rasterrand), fern/zwischen/umland_netz.npz (Netz von umland.glb)
# Aufbau:
# - Dichte je Zelle = Deckung × ρ, ρ geeicht am Raster innen (Bäume je Fläche Kronendeckung im 400-m-Band am Rand, gemessene Zellen).
#   Ohne Messung Deckung = 0,58 × Baumanteil WorldCover (Eichung des Bausteins Boden, HINWEIS-boden.txt), 10 m weich.
# - Art, Höhe, Krone und Kronenansatz vom nächsten Baum des Rasters am Rand gespiegelt (gleiche Mischung wie innen), Höhe und Krone ±10 %.
# - Fußhöhe auf dem Dreiecksnetz von umland.glb (mit dessen Erdkrümmung), als 7. Feld plus die volle Krümmung, die das Spiel wieder abzieht.
import os, sys, json, math, time
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_lib as L

ZIEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../assets/cinque/fern/baumring.json')
BAEUME = os.path.join(os.path.dirname(os.path.abspath(ZIEL)), '..', 'baeume.json')
VOLL, ENDE = L.BAUMRING['voll'], L.BAUMRING['ende']
t0 = time.time()
def log(*a): print(*a, round(time.time() - t0, 1), 's', flush=True)
rng = np.random.default_rng(2412)

# ---------------------------------------------------------------- Deckung je 5-m-Zelle
r = np.load(L.ROH + 'wald/ring.npz')
dk = r['deckung'].astype(np.float32) / 255; gem = r['gemessen'].astype(bool); n5 = dk.shape[0]; g5 = -8000 + 5 * np.arange(n5)
lo = np.searchsorted(g5, -L.LOCH - ENDE - 10); hi = np.searchsorted(g5, L.LOCH + ENDE + 10)
dk = dk[lo:hi, lo:hi]; gem = gem[lo:hi, lo:hi]; g = g5[lo:hi]
X, Z = np.meshgrid(g, g); C = np.maximum(np.abs(X), np.abs(Z)) - L.LOCH
wc = (L.worldcover(X, Z) == 10).astype(np.float32)
wc = ndimage.gaussian_filter(wc, 1.0)
D = np.where(gem, dk, .58 * wc)
log('Zellen', D.shape, 'gemessen im Ring', round(float(gem[C > 0].mean()), 3), 'Deckung im Ring', round(float(D[(C > 0) & (C < ENDE)].mean()), 3))

# ---------------------------------------------------------------- Bäume des Rasters: Eichung und Spender
b = json.load(open(BAEUME)); arten = b['arten']
I = np.array([t[:6] if len(t) >= 6 else t[:5] + [t[2] * .3] for t in b['instanzen']], np.float64)
ci = np.maximum(np.abs(I[:, 0]), np.abs(I[:, 1])) - L.LOCH
band = (ci > -400) & (ci <= 0)
# Eichung: Bäume je m² Kronendeckung in gemessenen Zellen des Bands (25-m-Blöcke aus 5 × 5 Zellen)
zi = ((I[band, 1] - g[0]) / 5 + .5).astype(int); xi = ((I[band, 0] - g[0]) / 5 + .5).astype(int)
zaehl = np.zeros(D.shape, np.float32); np.add.at(zaehl, (np.clip(zi, 0, D.shape[0] - 1), np.clip(xi, 0, D.shape[1] - 1)), 1)
inn = (C > -400) & (C <= 0) & gem
k5 = lambda a: ndimage.uniform_filter(a, 5, mode='constant')
rho = float(zaehl[inn].sum() / max((D[inn] * 25).sum(), 1))
log('Eichung: Bäume', int(zaehl[inn].sum()), 'auf', round(float((D[inn] * 25).sum()) / 1e4, 1), 'ha Kronenfläche, ρ =', round(rho * 1e4, 1), 'je ha Deckung')

# ---------------------------------------------------------------- Ringbäume ziehen
w = 1 - L.smooth(VOLL, ENDE, C)
lam = np.where((C > 3) & (C < ENDE), D * rho * 25 * w, 0)
anz = rng.poisson(lam)
zz, xx = np.nonzero(anz); wie = anz[zz, xx]
x = np.repeat(g[xx].astype(np.float64), wie) + rng.uniform(-2.5, 2.5, wie.sum())
z = np.repeat(g[zz].astype(np.float64), wie) + rng.uniform(-2.5, 2.5, wie.sum())
c = np.maximum(np.abs(x), np.abs(z)) - L.LOCH
ok = (c > 2) & (c < ENDE); x, z = x[ok], z[ok]
log('Ringbäume', len(x), 'je Seite (W/O/N/S):', int((x < -L.LOCH).sum()), int((x > L.LOCH).sum()), int((z < -L.LOCH).sum()), int((z > L.LOCH).sum()))

# Spender: am Rasterrand gespiegelt, nächster Baum im Band innen
def spiegeln(a):
    s = np.sign(a); m = np.abs(a); return np.where(m > L.LOCH, s * (2 * L.LOCH - m), a)
sp = band | ((ci > -900) & (ci <= -400))
baum = cKDTree(I[sp][:, :2]); _, nb = baum.query(np.stack([spiegeln(x), spiegeln(z)], 1)); S = I[sp][nb]
f = rng.uniform(.9, 1.1, len(x))
h = S[:, 2] * f; d = S[:, 3] * rng.uniform(.9, 1.1, len(x)); art = S[:, 4].astype(int); ansatz = S[:, 5] * f
log('Arten', {arten[i]: int((art == i).sum()) for i in range(len(arten))}, 'Höhe p50/p90', np.percentile(h, [50, 90]).round(1).tolist())

# ---------------------------------------------------------------- Fußhöhe auf dem Netz von umland.glb
nz = np.load(L.FW + 'zwischen/umland_netz.npz'); P = nz['p'].astype(np.float64); F = nz['f'].astype(np.int64)
T = P[F]; cmax = np.maximum(np.abs(T[..., 0]), np.abs(T[..., 2])).min(1) - L.LOCH
F = F[cmax < ENDE + 60]; T = P[F]
B = 24.0
tx0 = np.floor(T[..., 0].min(1) / B).astype(int); tx1 = np.floor(T[..., 0].max(1) / B).astype(int)
tz0 = np.floor(T[..., 2].min(1) / B).astype(int); tz1 = np.floor(T[..., 2].max(1) / B).astype(int)
eimer = {}
for i in range(len(F)):
    for a in range(tx0[i], tx1[i] + 1):
        for c_ in range(tz0[i], tz1[i] + 1): eimer.setdefault((a, c_), []).append(i)
y = np.full(len(x), np.nan)
bx = np.floor(x / B).astype(int); bz = np.floor(z / B).astype(int)
for k in range(len(x)):
    kand = eimer.get((bx[k], bz[k]))
    if not kand: continue
    t = T[kand]; ax, az = t[:, 0, 0], t[:, 0, 2]; v0x, v0z = t[:, 1, 0] - ax, t[:, 1, 2] - az; v1x, v1z = t[:, 2, 0] - ax, t[:, 2, 2] - az
    px, pz = x[k] - ax, z[k] - az; den = v0x * v1z - v1x * v0z
    u = (px * v1z - v1x * pz) / den; v = (v0x * pz - px * v0z) / den
    drin = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    if drin.any():
        j = int(np.argmax(drin)); y[k] = t[j, 0, 1] + u[j] * (t[j, 1, 1] - t[j, 0, 1]) + v[j] * (t[j, 2, 1] - t[j, 0, 1])
weg = np.isnan(y)
log('Fußhöhe auf dem Netz:', int((~weg).sum()), 'getroffen,', int(weg.sum()), 'ohne Dreieck (weggelassen)')
x, z, h, d, art, ansatz, y = (a[~weg] for a in (x, z, h, d, art, ansatz, y))
y7 = y + (x * x + z * z) * .87 / 12742000                       # das Spiel zieht die volle Krümmung ab (waldBauen), das Netz hat sie nur in der Rampe

inst = [[round(float(a), 1), round(float(c_), 1), round(float(hh), 1), round(float(dd), 1), int(aa), round(float(an), 1), round(float(yy), 2)]
        for a, c_, hh, dd, aa, an, yy in zip(x, z, h, d, art, ansatz, y7)]
os.makedirs(os.path.dirname(os.path.abspath(ZIEL)), exist_ok=True)
json.dump(dict(arten=arten, instanzen=inst,
               hinweis=f'Baumring außerhalb des Rasters (x/z ±{L.LOCH:.0f}) bis {ENDE:.0f} m: voll dicht bis {VOLL:.0f} m, dann ausgeblendet; Felder wie baeume.json '
                       '[x, z, Höhe, Krone, Art, Kronenansatz, Fußhöhe y + volle Erdkrümmung] (daten/cinque/fern_baumring.py)',
               quellen='Deckung: wald/ring.npz (CHM 2021 Cortina, Regione del Veneto IODL 2.0; nDSM MASE/PST 2009/2010 CC BY 4.0), sonst ESA WorldCover 2021 '
                       '(CC BY 4.0); Arten und Höhen nachempfunden (gespiegelt vom Rasterrand); Fußhöhe: fern/umland.glb'),
          open(ZIEL, 'w'), separators=(',', ':'), ensure_ascii=False)
log('geschrieben', ZIEL, len(inst), 'Bäume', round(os.path.getsize(ZIEL) / 1048576, 2), 'MB')

# Kontrolle: Dichte je 20 m, Rasterrand als Rahmen
KON = L.FW + 'kontrolle/'; os.makedirs(KON, exist_ok=True)
from PIL import Image
n = int((L.LOCH + ENDE) * 2 / 20) + 1; bild = np.zeros((n, n), np.float32)
np.add.at(bild, (((z + L.LOCH + ENDE) / 20).astype(int).clip(0, n - 1), ((x + L.LOCH + ENDE) / 20).astype(int).clip(0, n - 1)), 1)
ii = ((I[:, 1] + L.LOCH + ENDE) / 20).astype(int).clip(0, n - 1), ((I[:, 0] + L.LOCH + ENDE) / 20).astype(int).clip(0, n - 1); np.add.at(bild, ii, 1)
Image.fromarray(np.clip(bild * 12, 0, 255).astype(np.uint8)).save(KON + 'baumring_dichte.png')
log('FERTIG')
