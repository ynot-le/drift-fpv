# NDVI aus dem Luftbild DOP10 2024 (RGBI, JPEG2000), verkleinert auf 0,5 m: E 345000..347000, N 5704000..5707000.
# Aufruf: python -I ndvi.py <dop-ordner> <aus.npz>
import glob, os, sys
import numpy as np
import rasterio
from rasterio.enums import Resampling
dop, aus = sys.argv[1:3]
E_a, N_a, S = 345000.0, 5707000.0, 0.5
nd = np.full((int(3000 / S), int(2000 / S)), np.nan, np.float32)
for f in sorted(glob.glob(os.path.join(dop, 'dop10rgbi_32_34[56]_570[456]_1_nw_2024.jp2'))):
    with rasterio.open(f) as r:
        n = int(round(r.width * r.res[0] / S))
        a = r.read(out_shape=(r.count, n, n), resampling=Resampling.average).astype(np.float32)
        t = r.transform
    R, G, B, I = a[0], a[1], a[2], a[3]
    v = (I - R) / np.maximum(I + R, 1)
    c0 = int(round((t.c - E_a) / S)); r0 = int(round((N_a - t.f) / S))
    nd[r0:r0 + n, c0:c0 + n] = v
    print(os.path.basename(f), float(np.nanmean(v)), flush=True)
np.savez_compressed(aus, ndvi=nd, E_a=E_a, N_a=N_a, S=S)
