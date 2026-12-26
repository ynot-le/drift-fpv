# Kronenhoehenmodell CHM 2021 Cortina (Regione del Veneto, Direzione Foreste, IODL 2.0) fuer Karte 0 "Cinque Torri" ausschneiden.
# Quelle: CHM_Cortina.zip (CHM_Cortina.tif, 20639 x 23695, 1 m, Float32, RDN2008 / Zone 12 (E-N) = EPSG:7795, NoData -9999),
# oeffentliche Freigabe https://sharing.regione.veneto.it/index.php/s/dfCMbwxMZDMYxd7 (abgerufen 23.12.2026).
# Liest das TIFF direkt aus dem ZIP (/vsizip/, zeilenweise), schreibt
#   chm_fein.npz : 1-m-Ausschnitt im Gitter der Quelle um den Rasterbereich (Spiel x/z -2560..2560 + 140 m), Hoehe float16, NaN = keine Messung
#   chm_5m.npz   : 5-m-Bloecke im Gitter der Quelle fuer die Fernsicht (Spiel x/z -8100..8100): mittlere Kronenhoehe der Baumzellen (> 3 m),
#                  Deckung (Anteil > 3 m), Maximum, Anteil gemessen
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/wald_chm.py ~/drift/roh/cinque/wald
import os, sys, time
import numpy as np, rasterio
from rasterio.windows import Window
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W = sys.argv[1]; Q = '/vsizip/' + W + '/roh/CHM_Cortina.zip/CHM_Cortina.tif'
zu12 = Transformer.from_crs(32632, 7795, always_xy=True)


def fenster(r, halb):
    """Spielrechteck x/z -halb..halb -> Pixelfenster (Zeile, Spalte) der Quelle, auf die Quelle begrenzt."""
    x = np.r_[np.linspace(-halb, halb, 41), np.full(41, halb), np.linspace(halb, -halb, 41), np.full(41, -halb)]
    z = np.r_[np.full(41, -halb), np.linspace(-halb, halb, 41), np.full(41, halb), np.linspace(halb, -halb, 41)]
    e, n = zu12.transform(x + E0, N0 - z)
    t = r.transform; c0 = int(np.floor((e.min() - t.c) / t.a)); c1 = int(np.ceil((e.max() - t.c) / t.a))
    r0 = int(np.floor((n.max() - t.f) / t.e)); r1 = int(np.ceil((n.min() - t.f) / t.e))
    c0, r0 = max(c0, 0), max(r0, 0); c1, r1 = min(c1, r.width), min(r1, r.height)
    return r0, r1, c0, c1


t0 = time.time()
with rasterio.open(Q) as r:
    T = r.transform; print(r.crs.to_epsg(), r.width, r.height, T, flush=True)
    F = fenster(r, 2700); G = fenster(r, 8100)
    # Grosses Fenster auf 5-m-Bloecke ausrichten (relativ zur Quelle), feines liegt darin
    G = (G[0] // 5 * 5, -(-G[1] // 5) * 5, G[2] // 5 * 5, -(-G[3] // 5) * 5); G = (G[0], min(G[1], r.height // 5 * 5), G[2], min(G[3], r.width // 5 * 5))
    print('fein', F, 'gross', G, flush=True)
    nb_r, nb_c = (G[1] - G[0]) // 5, (G[3] - G[2]) // 5
    mittel = np.zeros((nb_r, nb_c), np.float32); deck = np.zeros((nb_r, nb_c), np.float32); hoch = np.zeros((nb_r, nb_c), np.float32); gem = np.zeros((nb_r, nb_c), np.float32)
    fein = np.full((F[1] - F[0], F[3] - F[2]), np.nan, np.float16)
    STK = 500
    for a in range(G[0], G[1], STK):
        b = min(a + STK, G[1]); d = r.read(1, window=Window(G[2], a, G[3] - G[2], b - a)).astype(np.float32)
        ok = d > -9000; d = np.where(ok, np.clip(d, 0, 70), np.nan)
        # feiner Ausschnitt
        ra, rb = max(a, F[0]), min(b, F[1])
        if ra < rb: fein[ra - F[0]:rb - F[0]] = d[ra - a:rb - a, F[2] - G[2]:F[3] - G[2]].astype(np.float16)
        k = d.reshape((b - a) // 5, 5, nb_c, 5); okk = ok.reshape(k.shape); baum = np.nan_to_num(k, nan=0.) > 3
        i0 = (a - G[0]) // 5; i1 = i0 + (b - a) // 5
        gem[i0:i1] = okk.mean((1, 3)); n_b = baum.sum((1, 3)); deck[i0:i1] = n_b / np.maximum(okk.sum((1, 3)), 1)
        mittel[i0:i1] = np.where(n_b > 0, np.where(baum, np.nan_to_num(k, nan=0.), 0).sum((1, 3)) / np.maximum(n_b, 1), 0)
        hoch[i0:i1] = np.nan_to_num(k, nan=0.).max((1, 3))
        print('Zeilen', a, b, round(time.time() - t0, 1), 's', flush=True)
np.savez_compressed(W + '/chm_fein.npz', h=fein, zeile0=F[0], spalte0=F[2], e_links=T.c + F[2] * T.a, n_oben=T.f + F[0] * T.e, crs=7795)
np.savez_compressed(W + '/chm_5m.npz', mittel=mittel.astype(np.float16), deckung=deck.astype(np.float16), hoch=hoch.astype(np.float16), gemessen=gem.astype(np.float16),
                    e_links=T.c + G[2] * T.a, n_oben=T.f + G[0] * T.e, schritt=5.0, crs=7795)
g = np.isfinite(fein.astype(np.float32))
print('fein', fein.shape, 'gemessen', round(g.mean(), 3), 'ueber 3 m', round(float((fein.astype(np.float32)[g] > 3).mean()), 3), 'Zeit', round(time.time() - t0), 's')
