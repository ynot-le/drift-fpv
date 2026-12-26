# Setzt die LiDAR-Kacheln (EPSG:4326) zusammen und rechnet sie auf ein metrisches Gitter (UTM 32N, EPSG:25832) um.
# Aufruf: python -I lidar_mosaik.py <ordner> <muster> <ziel.npz> [zelle=0.5]
import sys, glob, numpy as np, rasterio
from rasterio.merge import merge
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
ordner, muster, ziel = sys.argv[1], sys.argv[2], sys.argv[3]
zelle = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
dateien = sorted(glob.glob(f'{ordner}/{muster}'))
quellen = [rasterio.open(f) for f in dateien]
mos, tr = merge(quellen, nodata=-9999)
crs = quellen[0].crs
print('Kacheln', len(dateien), 'Mosaik', mos.shape, crs, tr)
l, b, r, t = rasterio.transform.array_bounds(mos.shape[1], mos.shape[2], tr)
E0, N0, E1, N1 = transform_bounds(crs, 'EPSG:25832', l, b, r, t)
E0, N0 = np.ceil(E0), np.ceil(N0); E1, N1 = np.floor(E1), np.floor(N1)
W, H = int((E1 - E0) / zelle), int((N1 - N0) / zelle)
dst = np.full((H, W), np.nan, dtype=np.float32)
ttr = from_origin(E0, N1, zelle, zelle)
src = mos[0].astype(np.float32); src[src <= -9000] = np.nan
reproject(src, dst, src_transform=tr, src_crs=crs, dst_transform=ttr, dst_crs='EPSG:25832', resampling=Resampling.bilinear,
          src_nodata=np.nan, dst_nodata=np.nan)
np.savez(ziel, h=dst, E0=E0, N1=N1, zelle=zelle)
print('UTM', E0, N0, E1, N1, 'Gitter', W, H, 'gefüllt', np.isfinite(dst).mean().round(3), 'z', np.nanmin(dst), np.nanmax(dst))
