# Gelaende der Karte 0 "Cinque Torri" in Spielkoordinaten: PST-LiDAR-DTM 1 m (Kern, MASE 2009/2010), Luecken aus dem Veneto-DTM 5 m,
# Rest aus TINITALY 10 m. Im 1-m-Raster kommt das PST-DTM aus seinem zurueckgewonnenen Originalgitter (gelaende_pst_gitter.py, ohne Gittermuster, Stand 2).
# Jede schlechtere Lage wird vor dem Einsetzen an die bessere angeglichen (glatter Versatz aus der Ueberlappung, Sigma 60 m)
# und an der Grenze ueber 20 m weich eingeblendet. Seen (OSM) tragen ihren Spiegel (flach).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I gelaende_mosaik.py <roh/cinque/gelaende> <osm/punkte.json> [--nur-spiel]
#   --nur-spiel: nur dgm_spiel.tif, quelle_spiel.tif, seen.json (Umland und Fernsicht bleiben, sie nehmen das PST-DTM gemittelt)
# Schreibt in <roh/cinque/gelaende>: dgm_spiel.tif (x/z -2560..2560, 1 m), dgm_umland.tif (x/z -8000..8000, 5 m), dgm_fern.tif (x/z -20010..20010, 30 m),
# quelle_spiel.tif (1 = PST, 2 = Veneto 5 m, 3 = TINITALY; Uint8), seen.json. Werte = y = H - 2100, Pixelmitte = Gitterpunkt, Zeile 0 = Norden (kleinstes z).
import glob, json, os, sys, time
import numpy as np, rasterio
from rasterio.crs import CRS
from rasterio.merge import merge
from rasterio.transform import Affine
from rasterio.warp import reproject, Resampling
from scipy import ndimage
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0
from gelaende_pst_gitter import pst_auf_spielgitter

ordner, osm = sys.argv[1], sys.argv[2]; nur_spiel = '--nur-spiel' in sys.argv[3:]
UTM = CRS.from_epsg(32632)
t0 = time.time()
def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def gitter(x0, n, s):
    """Zielgitter: n x n Punkte ab x0 = z0 mit Schritt s (Pixelmitte = Gitterpunkt), in EPSG:32632."""
    return Affine(s, 0, E0 + x0 - s / 2, 0, -s, N0 - x0 + s / 2), (n, n)


def quellen_lesen(muster, crs=None, nodata=-9999, grenzen=None):
    dateien = sorted(glob.glob(muster))
    ds = [rasterio.open(d) for d in dateien]
    if grenzen: ds = [d for d in ds if d.bounds.left < grenzen[2] and d.bounds.right > grenzen[0] and d.bounds.bottom < grenzen[3] and d.bounds.top > grenzen[1]]
    dateien = ds
    a, tr = merge(ds, nodata=nodata, dtype='float32', bounds=grenzen)
    c = crs or ds[0].crs
    for d in ds: d.close()
    a = a[0]; a[a <= -9000] = np.nan
    log(len(dateien), 'Dateien', muster, a.shape, 'gueltig %.1f %%' % (100 * np.isfinite(a).mean()))
    return a, tr, c


def umrechnen(q, ziel, art):
    a, tr, crs = q; tr_z, form = ziel
    aus = np.full(form, np.nan, 'float32')
    reproject(a, aus, src_transform=tr, src_crs=crs, src_nodata=np.nan, dst_transform=tr_z, dst_crs=UTM, dst_nodata=np.nan, resampling=art, num_threads=8)
    return aus


def glatter_versatz(d, s, sigma_m=60.0):
    """Versatzfeld aus Differenzen d (NaN = unbekannt): Blockmittel, maskierte Glaettung, Ausbreitung in die Luecken, zurueck aufs Gitter."""
    blk = max(1, int(round(16 / s)))
    n0, n1 = d.shape; m0, m1 = (n0 + blk - 1) // blk, (n1 + blk - 1) // blk
    p = np.full((m0 * blk, m1 * blk), np.nan, 'float32'); p[:n0, :n1] = d
    p = p.reshape(m0, blk, m1, blk)
    g = np.isfinite(p); su = np.where(g, p, 0).sum((1, 3)); an = g.sum((1, 3))
    wert = np.where(an > 0, su / np.maximum(an, 1), 0).astype('float32'); maske = (an > blk * blk * .25).astype('float32')
    sig = sigma_m / (blk * s); feld = np.zeros_like(wert); rest = np.ones_like(wert, bool)
    for k in range(8):                                              # wachsende Glaettung, bis jede Zelle einen Wert hat
        z = ndimage.gaussian_filter(wert * maske, sig * 2 ** k); w = ndimage.gaussian_filter(maske, sig * 2 ** k)
        neu = rest & (w > 1e-3); feld[neu] = z[neu] / w[neu]; rest &= ~neu
        if not rest.any(): break
    feld = ndimage.zoom(feld, blk, order=1)[:n0, :n1]
    return feld


def einsetzen(gut, schlecht, s, rand_m=20.0, schrumpf_m=3.0):
    """gut hat Vorrang; schlecht fuellt die Luecken, angeglichen und weich eingeblendet. Rueckgabe: Ergebnis, Gewicht von gut."""
    g = np.isfinite(gut)
    if schrumpf_m > 0: g = ndimage.binary_erosion(g, iterations=max(1, int(round(schrumpf_m / s))))   # Raender der Lidar-Luecken sind unsicher
    d = np.where(g & np.isfinite(schlecht), gut - schlecht, np.nan); d = np.clip(d, -8, 8)
    ang = schlecht + glatter_versatz(d, s) if np.isfinite(d).any() else schlecht
    w = np.clip(ndimage.distance_transform_edt(g) * s / rand_m, 0, 1).astype('float32')
    w[~np.isfinite(ang)] = np.where(g[~np.isfinite(ang)], 1, 0)
    erg = np.where(w > 0, w * np.nan_to_num(gut) + (1 - w) * np.nan_to_num(ang), ang)
    erg[~g & ~np.isfinite(ang)] = np.nan
    return erg.astype('float32'), w


def schreiben(datei, a, x0, s, beschreibung, dtype='float32', nodata=None):
    n = a.shape[0]; neu = datei + '.neu.tif'                           # erst fertig schreiben, dann tauschen: Leser der alten Datei stoeren nicht
    tr = Affine(s, 0, x0 - s / 2, 0, s, x0 - s / 2)                  # Spielkoordinaten: Zeile 0 = kleinstes z (Norden), Spalte 0 = kleinstes x
    with rasterio.open(neu, 'w', driver='GTiff', width=n, height=n, count=1, dtype=dtype, transform=tr, compress='deflate', predictor=3 if dtype == 'float32' else 2,
                       tiled=True, blockxsize=512, blockysize=512, nodata=nodata, BIGTIFF='IF_SAFER') as f:
        f.write(a.astype(dtype), 1)
        f.update_tags(inhalt=beschreibung, koordinaten='Spielkoordinaten Karte cinque: x = E - %.0f, z = %.0f - N (EPSG:32632); Transform x/z, Pixelmitte = Gitterpunkt' % (E0, N0),
                      werte='y = H - %.0f (H orthometrisch, m)' % H0 if dtype == 'float32' else 'Quelle: 1 PST-DTM 1 m, 2 Veneto-DTM 5 m, 3 TINITALY 10 m')
    os.replace(neu, datei)
    log('geschrieben', datei, a.shape)


pst = quellen_lesen(os.path.join(ordner, 'pst_dtm', '*DTM.tif*'))
ven = quellen_lesen(os.path.join(ordner, 'veneto5', 'asc', '12_2K_*.asc'), crs=CRS.from_epsg(6876), grenzen=(2988000, 5140000, 3016000, 5166000))
tin = quellen_lesen(os.path.join(ordner, 'tin', 'tin_*.tif'))

# Seen aus OSM (Umriss in Spielkoordinaten)
t = Transformer.from_crs(4326, 32632, always_xy=True)
seen = []
for e in json.load(open(osm))['elements']:
    tg = e.get('tags', {})
    if tg.get('natural') == 'water' and e['type'] == 'way' and e.get('geometry'):
        u = [t.transform(p['lon'], p['lat']) for p in e['geometry']]
        u = [[round(E - E0, 2), round(N0 - N, 2)] for E, N in u]
        if all(-2560 < x < 2560 and -2560 < z < 2560 for x, z in u): seen.append({'name': tg.get('name') or 'see_%d' % e['id'], 'osm': 'way/%d' % e['id'], 'umriss': u})
log('Seen im Raster', [s['name'] for s in seen])


pst_kz = {}


def bauen(x0, n, s, art_fein):
    ziel = gitter(x0, n, s)
    if s == 1.0: a, k = pst_auf_spielgitter(os.path.join(ordner, 'pst_dtm', '*DTM.tif*'), x0, n, log=log); a = a.astype('float32'); pst_kz.update(k)
    else: a = umrechnen(pst, ziel, art_fein)
    b = umrechnen(ven, ziel, Resampling.bilinear if s < 5 else Resampling.average); c = umrechnen(tin, ziel, Resampling.bilinear if s < 10 else Resampling.average)
    log('Gitter', s, 'm: PST %.1f %%, Veneto %.1f %%, TIN %.1f %%' % tuple(100 * np.isfinite(v).mean() for v in (a, b, c)))
    ab, wa = einsetzen(a, b, s)
    abc, wab = einsetzen(ab, c, s, schrumpf_m=0)
    q = np.where(wa >= .5, 1, np.where(wab >= .5, 2, 3)).astype('uint8')
    return abc - H0, q


def seen_einebnen(y, x0, s):
    from skimage.measure import points_in_poly
    n = y.shape[0]
    for w in seen:
        u = np.array(w['umriss'])
        c0, c1 = int((u[:, 0].min() - x0) / s) - 6, int((u[:, 0].max() - x0) / s) + 7
        r0, r1 = int((u[:, 1].min() - x0) / s) - 6, int((u[:, 1].max() - x0) / s) + 7
        cc, rr = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
        pts = np.c_[x0 + cc.ravel() * s, x0 + rr.ravel() * s]
        innen = points_in_poly(pts, u).reshape(cc.shape)
        ring = ndimage.binary_dilation(innen, iterations=max(1, int(3 / s))) & ~innen
        sub = y[r0:r1, c0:c1]
        spiegel = float(np.percentile(sub[ring], 5)) if ring.any() else float(np.median(sub[innen]))
        sub[innen] = spiegel; w['hoehe'] = round(spiegel, 2); w.setdefault('flaeche_m2', round(float(innen.sum() * s * s)))
    return y


y1, q1 = bauen(-2560, 5121, 1.0, Resampling.bilinear)
y1 = seen_einebnen(y1, -2560, 1.0)
schreiben(os.path.join(ordner, 'dgm_spiel.tif'), y1, -2560, 1.0, 'Gelaende Rasterbereich 1 m (PST 1 m, Luecken Veneto 5 m, Rest TINITALY 10 m)')
schreiben(os.path.join(ordner, 'quelle_spiel.tif'), q1, -2560, 1.0, 'Quelle je Punkt', dtype='uint8')
json.dump({'seen': seen, 'quelle': 'Umriss OpenStreetMap (ODbL), Spiegel = 5-%-Wert eines Rings 0-3 m um den Umriss im DGM'}, open(os.path.join(ordner, 'seen.json'), 'w'), ensure_ascii=False, indent=1)
anteil = {k: round(float((q1 == v).mean() * 100), 2) for k, v in (('pst', 1), ('veneto5', 2), ('tinitaly', 3))}
log('Anteile Rasterbereich', anteil, 'y', float(np.nanmin(y1)), float(np.nanmax(y1)), 'NaN', int(np.isnan(y1).sum()))
del y1, q1
if nur_spiel:
    alt = json.load(open(os.path.join(ordner, 'mosaik.json')))
    json.dump({**alt, 'anteile_rasterbereich_prozent': anteil, 'pst_originalgitter': pst_kz, 'stand': 2}, open(os.path.join(ordner, 'mosaik.json'), 'w'), indent=1)
    log('fertig (nur Raster)'); sys.exit(0)
y5, q5 = bauen(-8000, 3201, 5.0, Resampling.average)
y5 = seen_einebnen(y5, -8000, 5.0)
schreiben(os.path.join(ordner, 'dgm_umland.tif'), y5, -8000, 5.0, 'Umland 5 m (PST gemittelt, Veneto 5 m, TINITALY 10 m)')
log('Umland y', float(np.nanmin(y5)), float(np.nanmax(y5)), 'NaN', int(np.isnan(y5).sum()))
del y5, q5
y30, q30 = bauen(-20010, 1335, 30.0, Resampling.average)
schreiben(os.path.join(ordner, 'dgm_fern.tif'), y30, -20010, 30.0, 'Fernsicht 30 m (PST, Veneto, TINITALY gemittelt)')
log('Fern y', float(np.nanmin(y30)), float(np.nanmax(y30)), 'NaN', int(np.isnan(y30).sum()))
json.dump({'anteile_rasterbereich_prozent': anteil, 'pst_originalgitter': pst_kz, 'stand': 2}, open(os.path.join(ordner, 'mosaik.json'), 'w'), indent=1)
log('fertig')
