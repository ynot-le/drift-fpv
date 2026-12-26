# Gelände für Prüfbilder: DGM1 -> y im Spiel auf 2-m-Gitter, x −460…620, z −720…340. Aufruf: python -I gelaende_probe.py <dgm1-ordner> <aus.npz>
import glob, os, sys
import numpy as np, rasterio
E0, N0, H0 = 345860.0, 5705560.0, 26.8
d = np.full((2000, 2000), np.nan, np.float32)
for f in glob.glob(os.path.join(sys.argv[1], 'dgm1_32_34[56]_570[56]_1_nw_2025.tif')):
    with rasterio.open(f) as r:
        a = r.read(1); t = r.transform
        c0 = int(round(t.c - 345000)); r0 = int(round(5707000 - t.f)); d[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a
s = 2.0
xs = np.arange(-460, 621, s); zs = np.arange(-720, 341, s)
X, Z = np.meshgrid(xs, zs)
E = X + E0; N = N0 - Z
j = np.clip((E - 345000).astype(int), 0, 1999); i = np.clip((5707000 - N).astype(int), 0, 1999)
np.savez_compressed(sys.argv[2], y=(d[i, j] - H0).astype(np.float32), x0=-460., z0=-720., s=s)
