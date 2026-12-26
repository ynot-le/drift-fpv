# Rastert die Oberseite des Scans (größte Höhe je Zelle, wie ein DSM von oben) im Scan-eigenen Koordinatensystem.
# Aufruf: python -I scan_raster.py <scan.npz> <ziel.npz> [zelle_m=1.0]
# Jede Fläche wird mit einem festen Muster baryzentrischer Punkte abgetastet (dicht genug für Kanten bis ~4 m).
import sys, numpy as np
d = np.load(sys.argv[1]); v, fv = d['v'], d['fv']
zelle = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
n = 8  # Unterteilung je Kante -> (n+1)(n+2)/2 Punkte je Dreieck
ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
B = np.array([[i / n, j / n, 1 - i / n - j / n] for i, j in ij], dtype=np.float32)  # (P,3)
x0, y0 = np.floor(v[:, 0].min()), np.floor(v[:, 1].min())
W = int(np.ceil((v[:, 0].max() - x0) / zelle)) + 1; H = int(np.ceil((v[:, 1].max() - y0) / zelle)) + 1
hoch = np.full(H * W, -np.inf, dtype=np.float32)
tief = np.full(H * W, np.inf, dtype=np.float32)
for s in range(0, len(fv), 100000):
    f = fv[s:s + 100000]
    P = np.einsum('pk,fkc->fpc', B, v[f].astype(np.float32)).reshape(-1, 3)
    cx = ((P[:, 0] - x0) / zelle).astype(np.int64); cy = ((P[:, 1] - y0) / zelle).astype(np.int64)
    idx = cy * W + cx
    np.maximum.at(hoch, idx, P[:, 2]); np.minimum.at(tief, idx, P[:, 2])
hoch = hoch.reshape(H, W); tief = tief.reshape(H, W)
hoch[~np.isfinite(hoch)] = np.nan; tief[~np.isfinite(tief)] = np.nan
np.savez(sys.argv[2], hoch=hoch, tief=tief, x0=x0, y0=y0, zelle=zelle)
print('Raster', W, 'x', H, 'gefüllt', np.isfinite(hoch).mean().round(3), 'z', np.nanmin(hoch), np.nanmax(hoch))
