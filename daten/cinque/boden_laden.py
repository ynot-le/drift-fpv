# Boden Cinque Torri: frei ladbare Grundlagen ohne Konto in eigene Ordner unter ~/drift/roh/cinque/boden/ (Teil „Boden“).
#   worldcover/  ESA WorldCover 10 m 2021 v200 (CC BY 4.0), Fenster aus den Kacheln N45E009 und N45E012 (COG im AWS-Bucket esa-worldcover)
#   osm/wege.json  OpenStreetMap (ODbL) über Overpass: Wege, Straßen, Pisten, Lifte, Natur- und Nutzungsflächen, Gewässer, Gebäude; eine Abfrage
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_laden.py <roh-ordner> [worldcover] [osm]
import sys, os, json, time, urllib.request, urllib.parse, numpy as np, rasterio
from rasterio.windows import from_bounds
ROH = sys.argv[1]; teile = sys.argv[2:] or ['worldcover', 'osm']
BOX = (11.95, 46.455, 12.125, 46.565)                       # lon/lat wie die Sentinel-Ausschnitte (boden_s2_laden.py)
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')

if 'worldcover' in teile:
    z = os.path.join(ROH, 'worldcover'); os.makedirs(z, exist_ok=True)
    # Raster 1/12000 Grad; das Fenster wird aus beiden Kacheln an der Grenze 12° O zusammengesetzt
    px = 1 / 12000; W = round((BOX[2] - BOX[0]) / px); H = round((BOX[3] - BOX[1]) / px)
    ziel = np.zeros((H, W), np.uint8)
    for kachel in ('N45E009', 'N45E012'):
        url = f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{kachel}_Map.tif'
        with rasterio.open(url) as d:
            l, b, r, t = d.bounds
            a0, a1 = max(BOX[0], l), min(BOX[2], r)
            if a1 <= a0: continue
            win = from_bounds(a0, BOX[1], a1, BOX[3], d.transform).round_offsets().round_lengths()
            a = d.read(1, window=win)
            c0 = round((a0 - BOX[0]) / px); ziel[:a.shape[0], c0:c0 + a.shape[1]] = a[:H, :W - c0]
            print(kachel, a.shape, flush=True)
    tr = rasterio.transform.from_origin(BOX[0], BOX[3], px, px)
    with rasterio.open(os.path.join(z, 'worldcover_2021.tif'), 'w', driver='GTiff', width=W, height=H, count=1, dtype='uint8', crs='EPSG:4326', transform=tr, compress='deflate') as d:
        d.write(ziel, 1)
    k, n = np.unique(ziel, return_counts=True); print('WorldCover Klassen %:', {int(a): round(100 * b / ziel.size, 2) for a, b in zip(k, n)}, flush=True)

if 'osm' in teile:
    z = os.path.join(ROH, 'osm'); os.makedirs(z, exist_ok=True)
    s, w, n, e = BOX[1], BOX[0], BOX[3], BOX[2]
    q = f"""[out:json][timeout:180][bbox:{s},{w},{n},{e}];
(
  way[highway]; way[aerialway]; way["piste:type"]; relation["piste:type"];
  way[natural]; relation[natural]; way[landuse]; relation[landuse]; way[landcover];
  way[waterway]; way[water]; relation[water]; way[building]; way[amenity]; way[leisure]; way[man_made]; way[historic]; way[barrier]; way[tourism];
);
out body;
>;
out skel qt;"""
    req = urllib.request.Request('https://overpass-api.de/api/interpreter', data=urllib.parse.urlencode({'data': q}).encode(),
                                 headers={'User-Agent': 'drift-recherche/1.0'})
    t0 = time.time(); r = urllib.request.urlopen(req, timeout=240).read()
    open(os.path.join(z, 'wege.json'), 'wb').write(r)
    J = json.loads(r); el = J['elements']
    print('OSM', len(el), 'Elemente', round(len(r) / 1e6, 1), 'MB', round(time.time() - t0), 's', flush=True)
print('FERTIG')
