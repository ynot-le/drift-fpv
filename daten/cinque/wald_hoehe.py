# Kronenhoehe im Spielgitter fuer Karte 0 "Cinque Torri" (Baustein Baeume):
#   kronen_spiel.npz : 1 m, x/z -2560..2560, Pixelmitte auf ganzen Metern wie gelaende/dgm_spiel.tif (Zeile 0 = z -2560, Spalte 0 = x -2560).
#                      h = Hoehe ueber Gelaende (float16, NaN = keine Messung), quelle 1 = CHM 2021 Cortina, 2 = nDSM PST 2009/2010
#   ring.npz         : Kronenteppich fuer den Baustein Fern, 5 m, x/z -8000..8000 (Pixelmitte -8000 + 5 k), siehe ring.txt
# Quellen: CHM 2021 Cortina (Regione del Veneto, Direzione Foreste, IODL 2.0; wald_chm.py) wo gemessen; sonst (SW-Haelfte: Falzarego-Westseite,
# Fedare, Giau) nDSM = DSM First - DTM aus dem MASE/PST-LiDAR 2009/2010 (CC BY 4.0, Kacheln 0,01 Grad, 1e-5 Grad).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/wald_hoehe.py ~/drift/roh/cinque/wald ~/drift/roh/cinque/gelaende/pst_dtm
import glob, os, sys, time
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import Affine
from rasterio.crs import CRS
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W, DTM = sys.argv[1], sys.argv[2]; t0 = time.time()
UTM = CRS.from_epsg(32632); N1 = 5121
T1 = Affine(1, 0, E0 - 2560.5, 0, -1, N0 + 2560.5)                   # Spielgitter 1 m
N5 = 3201; T5 = Affine(5, 0, E0 - 8002.5, 0, -5, N0 + 8002.5)        # Ring 5 m


def umbilden(src, st, scrs, dt, n, art=Resampling.bilinear):
    out = np.full((n, n), np.nan, np.float32)
    reproject(src.astype(np.float32), out, src_transform=st, src_crs=scrs, dst_transform=dt, dst_crs=UTM, src_nodata=np.nan, dst_nodata=np.nan, resampling=art)
    return out


# ---------------------------------------------------------------- CHM 2021 (1 m)
c = np.load(W + '/chm_fein.npz'); tc = Affine(1, 0, float(c['e_links']), 0, -1, float(c['n_oben'])); crs12 = CRS.from_epsg(int(c['crs']))
H = umbilden(c['h'], tc, crs12, T1, N1); Q = np.where(np.isfinite(H), 1, 0).astype(np.uint8)
print('CHM 2021 im Spielgitter', round(float(np.isfinite(H).mean()), 3), round(time.time() - t0, 1), 's', flush=True)

# ---------------------------------------------------------------- PST: DSM First - DTM je Kachel
P = np.full((N1, N1), np.nan, np.float32); nk = 0; fehlt = []
for f in sorted(glob.glob(W + '/pst_dsm/*_DSMFirst.tiff')):
    g = os.path.join(DTM, os.path.basename(f).replace('_DSMFirst.tiff', '_DTM.tiff'))
    if not os.path.exists(g): fehlt.append(os.path.basename(f)); continue
    with rasterio.open(f) as a, rasterio.open(g) as b:
        assert a.transform == b.transform and a.shape == b.shape, (f, a.transform, b.transform)
        s = a.read(1).astype(np.float32); t = b.read(1).astype(np.float32); ok = (s > -9000) & (t > -9000)
        nd = np.where(ok, np.clip(s - t, 0, 80), np.nan); o = umbilden(nd, a.transform, a.crs, T1, N1)
    m = np.isfinite(o) & ~np.isfinite(P); P[m] = o[m]; nk += 1
print('PST-Kacheln', nk, 'ohne DTM', fehlt, 'Abdeckung', round(float(np.isfinite(P).mean()), 3), round(time.time() - t0, 1), 's', flush=True)
lu = ~np.isfinite(H) & np.isfinite(P); H[lu] = P[lu]; Q[lu] = 2
print('zusammen gemessen', round(float(np.isfinite(H).mean()), 3), 'davon PST', round(float(lu.mean()), 3), flush=True)
# Vergleich im Ueberlapp (Plausibilitaet: Waldzuwachs 2009 -> 2021, Fehler der Verfahren)
ov = (Q == 1) & np.isfinite(P); a_, b_ = H[ov], P[ov]; wald = (a_ > 3) | (b_ > 3)
print('Ueberlapp', int(ov.sum()), 'Deckung >3 m CHM', round(float((a_ > 3).mean()), 3), 'PST', round(float((b_ > 3).mean()), 3),
      'mittl. Diff im Wald (CHM - PST)', round(float(np.nanmean(a_[wald] - b_[wald])), 2), flush=True)
np.savez_compressed(W + '/kronen_spiel.npz', h=H.astype(np.float16), quelle=Q, x0=-2560, z0=-2560, schritt=1.0)

# ---------------------------------------------------------------- Ring fuer die Fernsicht (5 m, x/z -8000..8000)
r = np.load(W + '/chm_5m.npz'); t5 = Affine(5, 0, float(r['e_links']), 0, -5, float(r['n_oben']))
gem = r['gemessen'].astype(np.float32); ok5 = gem > .5
mit = umbilden(np.where(ok5, r['mittel'].astype(np.float32), np.nan), t5, crs12, T5, N5)
dek = umbilden(np.where(ok5, r['deckung'].astype(np.float32), np.nan), t5, crs12, T5, N5)
qu = np.where(np.isfinite(dek), 1, 0).astype(np.uint8)
# im Rasterbereich aus dem 1-m-Gitter (dort auch die PST-Flaechen): 5 x 5 Bloecke um die Ringpunkte
i0 = (8000 - 2560) // 5; n_ = 5120 // 5 + 1                      # Ringpunkte x = -2560 .. 2560 (Pixelmitten)
Hp = np.pad(H, 2, constant_values=np.nan); Qp = np.pad(Q, 2)
bl = np.lib.stride_tricks.sliding_window_view(Hp, (5, 5))[::5, ::5][:n_, :n_]; bq = np.lib.stride_tricks.sliding_window_view(Qp, (5, 5))[::5, ::5][:n_, :n_]
gm = np.isfinite(bl).mean((2, 3)); baum = np.nan_to_num(bl, nan=0.) > 3; nb = baum.sum((2, 3))
d1 = nb / np.maximum(np.isfinite(bl).sum((2, 3)), 1); m1 = np.where(nb > 0, np.where(baum, np.nan_to_num(bl, nan=0.), 0).sum((2, 3)) / np.maximum(nb, 1), 0)
q1 = np.where(gm > .5, np.where((bq == 2).sum((2, 3)) > (bq == 1).sum((2, 3)), 2, 1), 0)
sl = (slice(i0, i0 + n_), slice(i0, i0 + n_)); ok1 = gm > .5
mit[sl] = np.where(ok1, m1, mit[sl]); dek[sl] = np.where(ok1, d1, dek[sl]); qu[sl] = np.where(ok1, q1, qu[sl])
np.savez_compressed(W + '/ring.npz', hoehe=np.where(np.isfinite(dek), mit, np.nan).astype(np.float16), deckung=np.nan_to_num(dek * 255, nan=0).round().astype(np.uint8),
                    gemessen=(qu > 0), quelle=qu, x0=-8000, z0=-8000, schritt=5.0)
open(W + '/ring.txt', 'w').write(
    'ring.npz (Baustein Baeume, 24.12.2026) fuer den Baustein Fern: Kronenteppich ausserhalb des Baumrasters.\n'
    'Gitter: 5 m, x/z -8000..8000 (Pixelmitte -8000 + 5 k, k = 0..3200), Zeile = z (Zeile 0 = z -8000 = Norden), Spalte = x. Spielkoordinaten wie RAHMEN.json.\n'
    'hoehe   : mittlere Kronenhoehe der Baumzellen (> 3 m) ueber Gelaende in m (float16), NaN = keine Messung\n'
    'deckung : Anteil der Flaeche mit Kronen > 3 m, 0..255 (= 0..100 %), 0 auch ohne Messung\n'
    'gemessen: True, wo gemessen; quelle 1 = CHM 2021 Cortina (Regione del Veneto, IODL 2.0), 2 = nDSM MASE/PST 2009/2010 (CC BY 4.0)\n'
    'Das CHM deckt nur die Gemeinde Cortina d\'Ampezzo (Norden, Osten). Sueden/Westen ausserhalb x/z +-2560 ohne Messung: dort WorldCover/Waldkarte nehmen.\n'
    'Im Raster (x/z +-2560) stehen die Einzelbaeume in assets/cinque/baeume.json; den Teppich dort nicht zeichnen.\n')
print('Ring', mit.shape, 'gemessen', round(float((qu > 0).mean()), 3), 'Deckung mittel (gemessen)', round(float(dek[qu > 0].mean()), 3), 'Zeit', round(time.time() - t0), 's')
