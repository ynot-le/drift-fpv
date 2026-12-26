# Boden Cinque Torri, Schritt 1: Grundlagen auf dem Spielgitter (EPSG:32632, x = E - 732600, z = 5154900 - N; RAHMEN.json).
# Rasterbereich x/z -2560..2560. Zellen mit Kante auf ganzen Metern, erste Zeile = Norden (z -2560), erste Spalte = Westen (x -2560).
#   s2_10m.npz    Sentinel-2 L2A 11.08.2023 (Ersatz 21.08.2023, 21.08.2022, 10.09.2023) als Bodenreflexion B2 B3 B4 B8, 512 x 512 zu 10 m,
#                 dazu SCL und Sonnenstand der Aufnahme. Die Kanten der Sentinel-Zellen liegen genau auf den 10-m-Kanten des Spielgitters.
#   wc_10m.npy    ESA WorldCover 2021 (häufigste Klasse je 10-m-Zelle)
#   dgm_10m.npy   Höhe y (H - 2100) je 10-m-Zelle, mit Rand von 3 km für die Schattenrechnung (Zellen 812 x 812, Ursprung x/z -4060):
#                 aus gelaende/dgm_spiel.tif, sobald gelaende/FERTIG steht, außen aus TINITALY 10 m (Baustein Fern)
#   chm_1m.npy    Kronenhöhe 2021 (Region Venetien, CHM Cortina, IODL 2.0) auf 1 m, float16, 5120 x 5120 (nur Ersatz: boden_farben.py und
#                 boden_bild.py nehmen baeume.json und wald/kronen_spiel.npz des Bausteins Bäume, sobald es sie gibt)
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_grundlagen.py [s2] [wc] [dgm] [chm]
import sys, os, glob, json, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER
ROH = os.path.expanduser('~/drift/roh/cinque/')
B = ROH + 'boden/'; Z = B + 'zwischen/'; os.makedirs(Z, exist_ok=True)
teile = sys.argv[1:] or ['s2', 'wc', 'dgm', 'chm']
W = RASTER['x1'] - RASTER['x0']                                  # 5120 m
TR1 = from_origin(E0 + RASTER['x0'], N0 - RASTER['z0'], 1, 1)       # 1-m-Gitter des Rasters
TR10 = from_origin(E0 + RASTER['x0'], N0 - RASTER['z0'], 10, 10)    # 10-m-Gitter des Rasters
RAND = 3000                                                     # Rand für Schatten (m)

if 's2' in teile:
    # Szenen in Reihenfolge der Güte (im Fenster: 11.08.2023 ohne Wolken, Sonne 56,6°); Lücken (Wolke, Schatten, Schnee) aus den nächsten
    ids = ['S2A_32TQS_20230811_0_L2A', 'S2A_32TQS_20230821_0_L2A', 'S2B_32TQS_20220821_0_L2A', 'S2A_32TQS_20230910_1_L2A']
    n = W // 10; refl = np.full((4, n, n), np.nan, np.float32); scl = np.zeros((n, n), np.uint8); quelle = np.full((n, n), -1, np.int8)
    for k, sid in enumerate(ids):
        d = np.load(B + 's2/' + sid + '.npz'); t = d['transform']             # a, b, c, d, e, f (Affine)
        c0 = round((E0 + RASTER['x0'] - t[2]) / 10); r0 = round((t[5] - (N0 - RASTER['z0'])) / 10)
        r = d['refl'][:, r0:r0 + n, c0:c0 + n] + 0.1                          # Earth Search: Daten schon harmonisiert, Versatz -0,1 im STAC doppelt
        s = d['scl'][r0:r0 + n, c0:c0 + n]
        gut = np.isin(s, [4, 5, 6, 7, 2]) & np.isfinite(r).all(0) & (quelle < 0)   # Vegetation, Boden, Wasser, unklassifiziert, dunkle Flächen
        if k == 0: gut |= (quelle < 0) & np.isfinite(r).all(0) & ~np.isin(s, [8, 9, 10, 11])
        refl[:, gut] = r[:, gut]; scl[gut] = s[gut]; quelle[gut] = k
        print(sid, 'übernommen', int(gut.sum()), 'Zellen', flush=True)
    sonne = np.load(B + 's2/' + ids[0] + '.npz')['sonne']
    print('Lücken', int((quelle < 0).sum()), 'Sonne der Hauptszene', sonne, flush=True)
    np.savez_compressed(Z + 's2_10m.npz', refl=refl, scl=scl, quelle=quelle, sonne=sonne, ids=np.array(ids))

if 'wc' in teile:
    n = W // 10; ziel = np.zeros((n * 5, n * 5), np.uint8)               # erst 2 m (nächster), dann häufigste Klasse je 10 m
    with rasterio.open(B + 'worldcover/worldcover_2021.tif') as d:
        reproject(d.read(1), ziel, src_transform=d.transform, src_crs=d.crs, dst_transform=from_origin(E0 + RASTER['x0'], N0 - RASTER['z0'], 2, 2),
                  dst_crs='EPSG:32632', resampling=Resampling.nearest)
    bl = ziel.reshape(n, 5, n, 5).transpose(0, 2, 1, 3).reshape(n, n, 25)
    klassen = np.array([10, 20, 30, 40, 50, 60, 70, 80, 90, 100])
    zaehl = np.stack([(bl == k).sum(-1) for k in klassen], -1)
    wc = klassen[zaehl.argmax(-1)].astype(np.uint8)
    np.save(Z + 'wc_10m.npy', wc); np.save(Z + 'wc_anteile_10m.npy', (zaehl / 25.).astype(np.float16))
    k, c = np.unique(wc, return_counts=True); print('WorldCover im Raster %:', {int(a): round(100 * b / wc.size, 1) for a, b in zip(k, c)}, flush=True)

if 'dgm' in teile:
    # 10-m-Höhen mit Rand: innen aus dem Spiel-DGM (1 m, gemittelt), außen TINITALY (EPSG:32632, Kanten auf 10 m)
    n = (W + 2 * RAND) // 10; x0 = RASTER['x0'] - RAND
    tr = from_origin(E0 + x0, N0 - x0, 10, 10)
    h = np.full((n, n), np.nan, np.float32)
    for f in sorted(glob.glob(ROH + 'fern/roh/tin/tin_*.tif')):
        with rasterio.open(f) as d:
            a = d.read(1).astype(np.float32); a[a <= -9000] = np.nan
            reproject(a, h, src_transform=d.transform, src_crs=d.crs, dst_transform=tr, dst_crs='EPSG:32632', resampling=Resampling.bilinear,
                      src_nodata=np.nan, dst_nodata=np.nan, init_dest_nodata=False)
    h -= H0; quelle = 'TINITALY 10 m'
    spiel = ROH + 'gelaende/dgm_spiel.tif'
    if os.path.exists(ROH + 'gelaende/FERTIG') and os.path.exists(spiel):
        with rasterio.open(spiel) as d:
            a = d.read(1).astype(np.float32)
        # Pixelmitten auf ganzen Metern (-2560..2560): 10-m-Zelle = Mittel der Pixel mit Mitte in der Zelle (Kantenpixel halb)
        a = a[:W + 1, :W + 1]; m = (a[:-1, :-1] + a[1:, :-1] + a[:-1, 1:] + a[1:, 1:]) / 4          # 1-m-Zellen
        m10 = m.reshape(W // 10, 10, W // 10, 10).mean((1, 3))
        i0 = RAND // 10; h[i0:i0 + W // 10, i0:i0 + W // 10] = np.where(np.isfinite(m10), m10, h[i0:i0 + W // 10, i0:i0 + W // 10])
        quelle = 'Spiel-DGM (innen), TINITALY 10 m (Rand)'
    print('DGM 10 m', h.shape, 'Lücken', int(np.isnan(h).sum()), quelle, np.nanmin(h), np.nanmax(h), flush=True)
    np.savez_compressed(Z + 'dgm_10m.npz', h=h, x0=x0, schritt=10, quelle=quelle)

if 'chm' in teile:
    ziel = np.full((W, W), np.nan, np.float32)
    with rasterio.open('/vsizip/' + ROH + 'wald/roh/CHM_Cortina.zip/CHM_Cortina.tif') as d:
        # Fenster im Quellsystem (RDN2008 / Zone 12) mit Rand
        from rasterio.warp import transform_bounds
        from rasterio.windows import from_bounds
        l, b, r, t = transform_bounds('EPSG:32632', d.crs, E0 + RASTER['x0'] - 50, N0 - RASTER['z1'] - 50, E0 + RASTER['x1'] + 50, N0 - RASTER['z0'] + 50)
        win = from_bounds(l, b, r, t, d.transform).round_offsets().round_lengths()
        a = d.read(1, window=win).astype(np.float32); a[a <= -9000] = np.nan
        reproject(a, ziel, src_transform=d.window_transform(win), src_crs=d.crs, dst_transform=TR1, dst_crs='EPSG:32632',
                  resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
    print('CHM', ziel.shape, 'gefüllt', round(float(np.isfinite(ziel).mean()), 3), 'über 3 m', round(float((ziel > 3).mean()), 3), 'max', np.nanmax(ziel), flush=True)
    np.save(Z + 'chm_1m.npy', np.nan_to_num(np.clip(ziel, 0, 60), nan=0).astype(np.float16))
    np.save(Z + 'chm_da_1m.npy', np.isfinite(ziel))                     # Abdeckung (nur Gemeinde Cortina)
print('FERTIG')
