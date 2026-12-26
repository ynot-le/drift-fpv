# Boden Cinque Torri: Ausschnitte der Sentinel-2-L2A-Szenen laden (Copernicus Sentinel data, frei; COGs bei AWS über Earth Search, ohne Konto).
# Bänder blue/green/red/nir (10 m) und SCL (Szenenklassen, 20 m) im Fenster um die Karte, als Bodenreflexion (Skalierung und Versatz aus dem STAC-Eintrag).
# Ergebnis je Szene: <ziel>/<id>.npz mit refl (4, H, W) float32 [B2, B3, B4, B8], scl (H, W) uint8 auf 10 m, transform, crs, sonne (Höhe, Azimut).
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_s2_laden.py <ziel> <szenen-id> [...]
import sys, os, json, urllib.request, numpy as np, rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from pyproj import Transformer
ZIEL = sys.argv[1]; os.makedirs(ZIEL, exist_ok=True)
BOX = (11.95, 46.455, 12.125, 46.565)                       # lon/lat, großzügig um das Kartengebiet (5 x 5 km) samt Rand
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); os.environ.setdefault('AWS_NO_SIGN_REQUEST', 'YES')
ITEM = 'https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/'
for sid in sys.argv[2:]:
    aus = os.path.join(ZIEL, sid + '.npz')
    if os.path.exists(aus): print(sid, 'schon da'); continue
    it = json.load(urllib.request.urlopen(urllib.request.Request(ITEM + sid, headers={'User-Agent': 'drift-recherche/1.0'}), timeout=60))
    p = it['properties']; A = it['assets']
    with rasterio.open('/vsicurl/' + A['red']['href']) as d:
        crs = d.crs; t = Transformer.from_crs(4326, crs, always_xy=True)
        xs, ys = t.transform([BOX[0], BOX[2], BOX[0], BOX[2]], [BOX[1], BOX[1], BOX[3], BOX[3]])
        x0, x1 = np.floor(min(xs) / 20) * 20, np.ceil(max(xs) / 20) * 20; y0, y1 = np.floor(min(ys) / 20) * 20, np.ceil(max(ys) / 20) * 20
        win = from_bounds(x0, y0, x1, y1, d.transform).round_offsets().round_lengths(); tr = d.window_transform(win)
    baender = []
    for k in ('blue', 'green', 'red', 'nir'):
        with rasterio.open('/vsicurl/' + A[k]['href']) as d:
            a = d.read(1, window=win).astype(np.float32)
        rb = (A[k].get('raster:bands') or [{}])[0]; sk, vs = rb.get('scale', 1e-4), rb.get('offset', 0.0)
        a = np.where(a == 0, np.nan, a * sk + vs); baender.append(a)
        print(sid, k, a.shape, 'Skala', sk, 'Versatz', vs, 'Mittel %.4f' % np.nanmean(a), flush=True)
    with rasterio.open('/vsicurl/' + A['scl']['href']) as d:
        w2 = from_bounds(x0, y0, x1, y1, d.transform).round_offsets().round_lengths()
        scl = d.read(1, window=w2, out_shape=baender[0].shape, resampling=Resampling.nearest)
    n = scl.size; zaehl = {k: round(100 * float(np.isin(scl, v).sum()) / n, 2) for k, v in dict(wolke=[8, 9, 10], schatten=[3], schnee=[11], vegetation=[4], boden=[5], wasser=[6]).items()}
    print(sid, 'SCL im Fenster %:', zaehl, flush=True)
    np.savez_compressed(aus, refl=np.stack(baender), scl=scl, transform=np.array(tr)[:6], crs=str(crs), sonne=np.array([p.get('view:sun_elevation'), p.get('view:sun_azimuth')]),
                        datum=p['datetime'], scl_anteile=json.dumps(zaehl))
print('FERTIG')
