# Lädt die Rohdaten der Probe „Paria Canyon“ (Karte 6) in eigene Ordner unter <roh>/dl/ (Mac mini: ~/drift/roh/paria/dl/).
# Wiederholbar: vorhandene, lesbare Dateien werden übersprungen. Kurze Pausen zwischen den Anfragen, User-Agent „drift-karte/1.0“.
# Heruntergeladenes wird nur gelesen, nie ausgeführt; dieses Skript liegt getrennt davon (Quelle daten/paria/, Kopie ~/drift/roh/paria/skripte/).
# Teile, beim ersten Lauf in dieser Reihenfolge:
#   osm       OpenStreetMap-API (ODbL): Wege 589106958 (Buckskin Gulch), 1086758235 (Paria flussauf), 682277303 (Paria flussab)
#             und alle Wege am Mündungsknoten 5600433672 -> dl/osm/
#             (danach rahmen.py: RAHMEN.json mit Ursprung, Raster- und Feinbereich)
#   dienste   Beschreibung und Katalog der Dienste für den Rasterbereich: 3DEP-Höhendienst, NAIP-Dienst, 3DEP-Index (Messprojekte,
#             1-m-Kacheln), TNM-Produktliste der 1-m-Kacheln -> dl/dienste/
#   hoehen    USGS 3DEP über 3DEPElevation/ImageServer/exportImage, EPSG:6341, Float32, bilinear. Gitterpunkte auf ganzen Metern
#             (Pixelmitte = Gitterpunkt), die Originalpixel haben ihre Mitte auf halben Metern: Der Dienst liefert so das Mittel der
#             2 × 2 Originalpixel um jeden Gitterpunkt, bei 2 m genauso (= jeder zweite Punkt des 1-m-Gitters; Probe 26.12.: ≤ 1 cm).
#             grob 2 m über den Rasterbereich, fein 1 m über den Feinbereich; Kacheln ≤ 1600 Punkte, dann je ein Mosaik
#             dl/hoehen/dgm_grob_2m.tif und dl/hoehen/dgm_fein_1m.tif (Werte = H über NAVD88 in m, NaN = keine Daten).
#   naht      Originalpixel beider Messprojekte (UT_StatewideKane_2020_A20 = UT_KaneCo_2019, AZ_CentralCoconino_B22 = AZ_CenCoconino_1_B22)
#             aus den 1-m-Kacheln (Bereichsabfragen, kein ganzer Download): Streifen z −150 … 1350 über die ganze Rasterbreite
#             (beide Projekte überlappen dort) und Gültigkeit beider Projekte im ganzen Rasterbereich aus der Übersicht 8 m -> dl/hoehen/naht/
#   luftbild  USDA NAIP über USGSNAIPPlus/ImageServer/exportImage (kostenlos; NAIP auf AWS ist Requester Pays), EPSG:6341, RGB, bilinear,
#             Bildkanten = Bereichskanten, erste Zeile = Norden (kleinstes z): grob 2 m/Pixel über den Rasterbereich, fein 0,5 m/Pixel
#             über den Feinbereich; Kacheln ≤ 2048 Pixel, Mosaike dl/luftbild/luftbild_grob_2m.tif und luftbild_fein_0p5m.tif,
#             dazu dl/luftbild/luftbild.json (Jahrgang, Auflösung, Aufnahmetag und sichtbarer Anteil je Bildkachel nach Mosaikregel des Dienstes).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten_laden.py <roh/paria> [osm] [dienste] [hoehen] [naht] [luftbild] [--ohne-mosaik]
#   --ohne-mosaik: nur Kacheln laden (Netz); das Mosaik danach mit demselben Aufruf ohne den Schalter über ~/drift/sperre.sh nice -n 10 …
import datetime, json, os, sys, time, urllib.parse, urllib.request, zoneinfo

ROH = os.path.abspath(sys.argv[1]); teile = [a for a in sys.argv[2:] if not a.startswith('--')] or ['osm', 'dienste', 'hoehen', 'naht', 'luftbild']
OHNE_MOSAIK = '--ohne-mosaik' in sys.argv[2:]
HEUTE = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat()
DL = os.path.join(ROH, 'dl')
UA = {'User-Agent': 'drift-karte/1.0'}
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); os.environ.setdefault('GDAL_HTTP_USERAGENT', 'drift-karte/1.0')
os.environ.setdefault('GDAL_HTTP_MAX_RETRY', '5'); os.environ.setdefault('GDAL_HTTP_RETRY_DELAY', '3')
HOEHE = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
NAIP = 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'
INDEX = 'https://index.nationalmap.gov/arcgis/rest/services/3DEPElevationIndex/MapServer'
TNM = 'https://tnmaccess.nationalmap.gov/api/v1/products'
KACHEL_1M = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/%s/TIFF/USGS_1M_12_%s_%s.tif'
PROJEKTE = {'ut': 'UT_StatewideKane_2020_A20', 'az': 'AZ_CentralCoconino_B22'}
t0 = time.time()


def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def holen(url, zeit=300, versuche=5, erwartet=None):
    """GET mit Wiederholung; erwartet = Anfangsbytes (z. B. TIFF), sonst Fehlerantwort des Dienstes."""
    for v in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zeit) as r:
                b = r.read()
            if erwartet and not any(b.startswith(e) for e in erwartet):
                raise ValueError('unerwartete Antwort: %r' % b[:300])
            return b
        except Exception as f:
            print('  Fehler', type(f).__name__, str(f)[:300], '- neuer Versuch', v + 1, flush=True); time.sleep(5 + 15 * v)
    raise SystemExit('aufgegeben: ' + url[:300])


def speichern(datei, b):
    os.makedirs(os.path.dirname(datei), exist_ok=True)
    neu = datei + '.neu'; open(neu, 'wb').write(b); os.replace(neu, datei)


def json_holen(datei, url, pause=1.0):
    if os.path.exists(datei):
        try:
            json.load(open(datei)); return False
        except ValueError:
            pass
    b = holen(url, erwartet=(b'{', b'['))
    d = json.loads(b)
    if isinstance(d, dict) and 'error' in d: raise SystemExit('Dienstfehler %s: %s' % (url[:200], d['error']))
    speichern(datei, b); time.sleep(pause); return True


def rahmen():
    p = os.path.join(ROH, 'RAHMEN.json')
    if not os.path.exists(p): raise SystemExit('RAHMEN.json fehlt in %s: erst rahmen.py laufen lassen' % ROH)
    return json.load(open(p, encoding='utf-8'))


def bereiche(R):
    """Gitter beider Blöcke: Name, x0, z0, Schritt, Punkte in x, Punkte in z."""
    for name, b in (('grob', R['raster']), ('fein', R['fein'])):
        s = float(b['schritt'])
        yield name, b['x0'], b['z0'], s, int(round((b['x1'] - b['x0']) / s)) + 1, int(round((b['z1'] - b['z0']) / s)) + 1


TIFF = (b'II*\x00', b'MM\x00*')


def kachel(datei, dienst, params, bbox, w, h, s, baender, pruefen):
    """Eine Kachel über exportImage laden (erster Versuch genau, danach mit 2 Pixeln Rand und Zuschnitt), Form, Lage und Inhalt prüfen.
    Der Dienst liefert gelegentlich eine letzte Zeile voller Nullen (26.12.2026 in einer feinen Höhenkachel); solche Kacheln werden neu geladen."""
    import rasterio
    from rasterio.io import MemoryFile
    from rasterio.transform import Affine
    for versuch in range(4):
        neu = False
        if not os.path.exists(datei):
            rand = 0 if versuch == 0 else 2
            bb = (bbox[0] - rand * s, bbox[1] - rand * s, bbox[2] + rand * s, bbox[3] + rand * s)
            p = {**params, 'bbox': ','.join('%.3f' % v for v in bb), 'size': '%d,%d' % (w + 2 * rand, h + 2 * rand)}
            b = holen(dienst + '/exportImage?' + urllib.parse.urlencode(p), erwartet=TIFF)
            if rand:
                with MemoryFile(b) as mf, mf.open() as d:
                    a = d.read()[:, rand:rand + h, rand:rand + w]; prof = dict(d.profile)
                for k_ in ('blockxsize', 'blockysize', 'tiled', 'interleave'): prof.pop(k_, None)
                prof.update(driver='GTiff', width=w, height=h, transform=Affine(s, 0, bbox[0], 0, -s, bbox[3]), compress='deflate')
                with MemoryFile() as mf2:
                    with mf2.open(**prof) as d2: d2.write(a)
                    b = mf2.read()
            speichern(datei, b); neu = True; time.sleep(1)
        try:
            with rasterio.open(datei) as d:
                ok = (d.width, d.height, d.count) == (w, h, baender) and abs(d.transform.c - bbox[0]) < 1e-3 and abs(d.transform.f - bbox[3]) < 1e-3 \
                    and abs(d.transform.a - s) < 1e-6 and d.crs is not None and d.crs.to_epsg() == 6341
                k = d.read() if ok else None
            grund = pruefen(k) if ok else 'Form oder Lage'
        except Exception as f:
            grund = 'unlesbar: %s' % f
        if not grund: return k, neu
        os.remove(datei); log('Kachel verworfen (%s), neuer Versuch' % grund, datei)
    raise SystemExit('Kachel %s nach 4 Versuchen falsch' % datei)


def hoehen_pruefen(k):
    if (k == 0).any(): return 'Nullwerte: %d' % int((k == 0).sum())
    if ((k > -9e5) & (k < 100)).any(): return 'Höhen unter 100 m'
    return ''


def bild_pruefen(k):
    hell = k.max(axis=0)
    if (hell.max(axis=1) == 0).any(): return 'schwarze Zeilen: %d' % int((hell.max(axis=1) == 0).sum())
    if (hell.max(axis=0) == 0).any(): return 'schwarze Spalten: %d' % int((hell.max(axis=0) == 0).sum())
    return ''

# ---------------------------------------------------------------- osm
if 'osm' in teile:
    z = os.path.join(DL, 'osm')
    for w in (589106958, 1086758235, 682277303):
        if json_holen(os.path.join(z, 'way_%d.json' % w), 'https://api.openstreetmap.org/api/0.6/way/%d/full.json' % w, pause=2): log('OSM Weg', w)
    if json_holen(os.path.join(z, 'node_5600433672_ways.json'), 'https://api.openstreetmap.org/api/0.6/node/5600433672/ways.json', pause=2): log('OSM Wege am Mündungsknoten')
    # Landesgrenze Utah/Arizona (admin_level 4) über Overpass: Sie liegt hier rund 120–130 m nördlich von 37° 00′ N
    q = '[out:json][timeout:60];way["boundary"="administrative"]["admin_level"="4"](36.985,-111.905,37.03,-111.83);out geom tags;'
    if json_holen(os.path.join(z, 'grenze_ut_az.json'), 'https://overpass-api.de/api/interpreter?' + urllib.parse.urlencode({'data': q}), pause=2): log('OSM Landesgrenze')
    for w in (589106958, 1086758235, 682277303):
        d = json.load(open(os.path.join(z, 'way_%d.json' % w)))
        way = [e for e in d['elements'] if e['type'] == 'way'][0]
        log('Weg', w, way['tags'].get('name'), 'Knoten', len(way['nodes']), 'Version', way.get('version'), way.get('timestamp'), 'Start', way['nodes'][0], 'Ende', way['nodes'][-1])

# ---------------------------------------------------------------- dienste
if 'dienste' in teile:
    R = rahmen(); E0, N0 = R['ursprung']['E0'], R['ursprung']['N0']; r = R['raster']
    hb = '%.0f,%.0f,%.0f,%.0f' % (E0 + r['x0'] - 1, N0 - r['z1'] - 1, E0 + r['x1'] + 1, N0 - r['z0'] + 1)
    z = os.path.join(DL, 'dienste')
    q = lambda **k: urllib.parse.urlencode({'where': '1=1', 'geometry': hb, 'geometryType': 'esriGeometryEnvelope', 'inSR': 6341, 'spatialRel': 'esriSpatialRelIntersects',
                                            'outFields': '*', 'returnGeometry': 'true', 'outSR': 6341, 'f': 'json', **k})
    lon0, lat0, lon1, lat1 = -111.905, 36.97, -111.83, 37.03            # Rasterbereich in Länge/Breite (großzügig)
    for datei, url in (('elevation_imageserver.json', HOEHE + '?f=json'), ('naip_imageserver.json', NAIP + '?f=json'),
                       ('katalog_hoehe.json', HOEHE + '/query?' + q()), ('katalog_naip.json', NAIP + '/query?' + q()),
                       ('index_ebenen.json', INDEX + '?f=json'), ('index_lidar_info.json', INDEX + '/24?f=json'), ('index_lidar.json', INDEX + '/24/query?' + q()),
                       ('index_1m.json', INDEX + '/1/query?' + q()),
                       ('tnm_1m.json', TNM + '?' + urllib.parse.urlencode({'datasets': 'Digital Elevation Model (DEM) 1 meter', 'bbox': '%s,%s,%s,%s' % (lon0, lat0, lon1, lat1),
                                                                            'outputFormat': 'JSON', 'max': 50}))):
        if json_holen(os.path.join(z, datei), url): log('Dienst', datei)
    kh = json.load(open(os.path.join(z, 'katalog_hoehe.json')))
    for f in kh['features']:
        a = f['attributes']
        if (a.get('LowPS') or 99) < 2: log('Höhe 1 m im Katalog:', a['OBJECTID'], a['Name'], 'Best', a['Best'], a.get('URL'))
    for f in json.load(open(os.path.join(z, 'index_lidar.json')))['features']:
        a = f['attributes']; log('Messprojekt', a['workunit'], a['ql'], a['p_method'], a['dem_gsd_meters'], 'm', 'horiz', a['horiz_crs'], 'vert', a['vert_crs'], a['geoid'])

# ---------------------------------------------------------------- hoehen
if 'hoehen' in teile:
    import numpy as np, rasterio
    from rasterio.transform import Affine
    R = rahmen(); E0, N0 = R['ursprung']['E0'], R['ursprung']['N0']
    T = 1600
    for name, x0, z0, s, nx, nz in bereiche(R):
        ordner = os.path.join(DL, 'hoehen', 'kacheln_' + name); os.makedirs(ordner, exist_ok=True)
        ziel = os.path.join(DL, 'hoehen', 'dgm_%s_%dm.tif' % (name, s))
        a = np.full((nz, nx), np.nan, 'float32'); neu = 0
        for j0 in range(0, nz, T):
            for i0 in range(0, nx, T):
                i1, j1 = min(nx, i0 + T), min(nz, j0 + T)
                bbox = (E0 + x0 + i0 * s - s / 2, N0 - (z0 + (j1 - 1) * s) - s / 2, E0 + x0 + (i1 - 1) * s + s / 2, N0 - (z0 + j0 * s) + s / 2)
                datei = os.path.join(ordner, 'k_%04d_%04d.tif' % (j0, i0))
                p = {'bboxSR': 6341, 'imageSR': 6341, 'format': 'tiff', 'pixelType': 'F32', 'noData': -999999, 'noDataInterpretation': 'esriNoDataMatchAny',
                     'interpolation': 'RSP_BilinearInterpolation', 'compression': 'LZ77', 'f': 'image'}
                k, n_ = kachel(datei, HOEHE, p, bbox, i1 - i0, j1 - j0, s, 1, hoehen_pruefen); neu += n_
                k = k[0].astype('float32'); k[~np.isfinite(k) | (k < -9e5)] = np.nan
                a[j0:j1, i0:i1] = k
        if OHNE_MOSAIK: log('Höhen', name, 'Kacheln vollständig, neue', neu); continue
        if (a == 0).any() or np.isnan(a).any(): log('Achtung: Mosaik %s hat %d Nullen und %d NaN' % (name, int((a == 0).sum()), int(np.isnan(a).sum())))
        tr = Affine(s, 0, E0 + x0 - s / 2, 0, -s, N0 - z0 + s / 2)
        with rasterio.open(ziel + '.neu.tif', 'w', driver='GTiff', width=nx, height=nz, count=1, dtype='float32', crs='EPSG:6341', transform=tr, nodata=float('nan'),
                           compress='deflate', predictor=3, tiled=True, blockxsize=512, blockysize=512, BIGTIFF='IF_SAFER') as d:
            d.write(a, 1)
            d.update_tags(inhalt='USGS 3DEP 1 m (3DEPElevation-Dienst, bilinear), Block %s der Probe Paria Canyon' % name,
                          gitter='Pixelmitte = Gitterpunkt; Spielkoordinaten x = E - %.0f, z = %.0f - N; erste Zeile z = %s, erste Spalte x = %s, Schritt %s m' % (E0, N0, z0, x0, s),
                          werte='H in m über NAVD88 (EPSG:5703), NaN = keine Daten', stand=HEUTE)
        os.replace(ziel + '.neu.tif', ziel)
        log('Höhen', name, ziel, a.shape, 'neue Kacheln', neu, 'NaN %.3f %%' % (100 * np.isnan(a).mean()), 'H %.2f … %.2f' % (np.nanmin(a), np.nanmax(a)))

# ---------------------------------------------------------------- naht
if 'naht' in teile:
    import numpy as np, rasterio
    from rasterio.transform import Affine
    from rasterio.windows import from_bounds
    R = rahmen(); E0, N0 = R['ursprung']['E0'], R['ursprung']['N0']; r = R['raster']
    z = os.path.join(DL, 'hoehen', 'naht'); os.makedirs(z, exist_ok=True)
    # Streifen auf dem Originalgitter (Pixelkanten auf ganzen Metern): ganze Rasterbreite, z −150 … 1350 (N0 + 150 … N0 − 1350)
    L, Rr = E0 + r['x0'] - 1, E0 + r['x1'] + 1; O, U = N0 + 150, N0 - 1350
    for kurz, proj in PROJEKTE.items():
        ziel = os.path.join(z, 'streifen_%s_1m.tif' % kurz)
        if not os.path.exists(ziel):
            W, H = int(Rr - L), int(O - U); a = np.full((H, W), np.nan, 'float32')
            for kachel in ('x41y410', 'x42y410'):
                with rasterio.open('/vsicurl/' + KACHEL_1M % (proj, kachel, proj)) as d:
                    l, b, rr, t = d.bounds; a0, a1 = max(L, round(l)), min(Rr, round(rr))
                    if a1 <= a0: continue
                    win = from_bounds(a0, U, a1, O, d.transform).round_offsets().round_lengths()
                    k = d.read(1, window=win).astype('float32'); k[k < -9e5] = np.nan
                    c0 = int(round(a0 - L)); a[:k.shape[0], c0:c0 + k.shape[1]] = np.where(np.isfinite(k), k, a[:k.shape[0], c0:c0 + k.shape[1]])
                    log('Streifen', kurz, kachel, k.shape)
                time.sleep(1)
            with rasterio.open(ziel + '.neu.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs='EPSG:6341', transform=Affine(1, 0, L, 0, -1, O),
                               nodata=float('nan'), compress='deflate', predictor=3, tiled=True, blockxsize=512, blockysize=512) as d:
                d.write(a, 1); d.update_tags(inhalt='Originalpixel 1-m-DGM %s (Pixelmitte auf halben Metern), GeoTIFF der Quelle sagt EPSG:26912, laut 3DEP-Index 6341' % proj)
            os.replace(ziel + '.neu.tif', ziel); log('geschrieben', ziel, 'gültig %.1f %%' % (100 * np.isfinite(a).mean()))
        # Gültigkeit im ganzen Rasterbereich aus der Übersicht (Faktor 8; Kanten 419994 + 8 k in beiden Kacheln)
        ziel = os.path.join(z, 'gueltig_%s_8m.tif' % kurz)
        if not os.path.exists(ziel):
            L8 = 419994 - 8 * int(-(-(419994 - (E0 + r['x0'] - 1)) // 8)); R8 = L8 + 8 * int(-(-(E0 + r['x1'] + 1 - L8) // 8))
            T8 = 4100006 - 8 * int((4100006 - (N0 - r['z0'] + 1)) // 8); B8 = T8 - 8 * int(-(-(T8 - (N0 - r['z1'] - 1)) // 8))
            W, H = (R8 - L8) // 8, (T8 - B8) // 8; m = np.full((H, W), 255, 'uint8')
            for kachel in ('x41y410', 'x42y410'):
                with rasterio.open('/vsicurl/' + KACHEL_1M % (proj, kachel, proj), overview_level=2) as d:
                    l, b, rr, t = d.bounds; a0, a1 = max(L8, round(l)), min(R8, round(rr))
                    if a1 <= a0: continue
                    win = from_bounds(a0, B8, a1, T8, d.transform).round_offsets().round_lengths()
                    k = d.read(1, window=win, boundless=True, fill_value=-999999)
                    c0 = (a0 - L8) // 8; w = min(k.shape[1], W - c0)
                    v = np.where(np.isfinite(k) & (k > -9e5), 1, 0).astype('uint8')[:H, :w]
                    m[:v.shape[0], c0:c0 + w] = np.where(m[:v.shape[0], c0:c0 + w] == 1, 1, v)
                time.sleep(1)
            with rasterio.open(ziel, 'w', driver='GTiff', width=W, height=H, count=1, dtype='uint8', crs='EPSG:6341', transform=Affine(8, 0, L8, 0, -8, T8), nodata=255, compress='deflate') as d:
                d.write(m, 1); d.update_tags(inhalt='1 = Daten im 1-m-DGM %s (Übersicht 8 m), 0 = keine, 255 = außerhalb der Kacheln' % proj)
            log('geschrieben', ziel, (W, H), 'gültig %.1f %%' % (100 * (m == 1).mean()))

# ---------------------------------------------------------------- luftbild
if 'luftbild' in teile:
    import numpy as np, rasterio
    from rasterio.transform import Affine
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    R = rahmen(); E0, N0 = R['ursprung']['E0'], R['ursprung']['N0']
    stufen = {'grob': (R['raster'], 2.0, 1536, 'luftbild_grob_2m.tif'), 'fein': (R['fein'], 0.5, 2048, 'luftbild_fein_0p5m.tif')}
    info = {'quelle': 'USDA NAIP über ' + NAIP + ' (exportImage, bilinear, Bänder 1–3 = RGB)', 'mosaikregel': 'Dienst: ByAttribute nach Year, Wert 3000 (neuester Jahrgang oben)',
            'stand': HEUTE, 'bloecke': {}}
    kat = json.load(open(os.path.join(DL, 'dienste', 'katalog_naip.json')))
    bild = [f for f in kat['features'] if f['attributes'].get('Category') == 1]
    bild.sort(key=lambda f: (abs(f['attributes']['Year'] - 3000), f['attributes']['OBJECTID']))
    for name, (b, s, T, datei) in stufen.items():
        ordner = os.path.join(DL, 'luftbild', 'kacheln_' + name); os.makedirs(ordner, exist_ok=True)
        L, O = E0 + b['x0'], N0 - b['z0']; W, H = int(round((b['x1'] - b['x0']) / s)), int(round((b['z1'] - b['z0']) / s))
        a = np.zeros((3, H, W), 'uint8'); neu = 0
        for j0 in range(0, H, T):
            for i0 in range(0, W, T):
                i1, j1 = min(W, i0 + T), min(H, j0 + T)
                bbox = (L + i0 * s, O - j1 * s, L + i1 * s, O - j0 * s)
                k_datei = os.path.join(ordner, 'k_%05d_%05d.tif' % (j0, i0))
                p = {'bboxSR': 6341, 'imageSR': 6341, 'format': 'tiff', 'pixelType': 'U8', 'bandIds': '0,1,2', 'renderingRule': json.dumps({'rasterFunction': 'None'}),
                     'interpolation': 'RSP_BilinearInterpolation', 'compression': 'LZ77', 'f': 'image'}
                k, n_ = kachel(k_datei, NAIP, p, bbox, i1 - i0, j1 - j0, s, 3, bild_pruefen); neu += n_
                a[:, j0:j1, i0:i1] = k
        if OHNE_MOSAIK: log('Luftbild', name, 'Kacheln vollständig, neue', neu); continue
        ziel = os.path.join(DL, 'luftbild', datei)
        with rasterio.open(ziel + '.neu.tif', 'w', driver='GTiff', width=W, height=H, count=3, dtype='uint8', crs='EPSG:6341', transform=Affine(s, 0, L, 0, -s, O),
                           compress='deflate', predictor=2, tiled=True, blockxsize=512, blockysize=512, photometric='RGB', BIGTIFF='IF_SAFER') as d:
            d.write(a)
            d.update_tags(inhalt='USDA NAIP (RGB) über den NAIP-Dienst der USGS, Block %s der Probe Paria Canyon' % name,
                          gitter='Bildkanten = Bereichskanten x %s … %s, z %s … %s; erste Zeile = Norden (kleinstes z); %s m/Pixel; x = E - %.0f, z = %.0f - N' % (b['x0'], b['x1'], b['z0'], b['z1'], s, E0, N0))
        os.replace(ziel + '.neu.tif', ziel)
        # Jahrgang je Fläche nach Mosaikregel (neuester Jahrgang zuerst): sichtbarer Anteil je Bildkachel des Dienstes
        F = box(L, O - H * s, L + W * s, O); schon = None; teile_info = []
        for f in bild:
            at = f['attributes']; g = unary_union([Polygon(ring).buffer(0) for ring in f['geometry']['rings']]).intersection(F)
            sicht = g if schon is None else g.difference(schon)
            if g.area > 0:
                teile_info.append({'name': at['Name'], 'staat': at['State'], 'jahr': at['Year'], 'aufloesung_m': at['resolution_value'],
                                   'aufnahme': datetime.datetime.fromtimestamp(at['acquisition_date'] / 1000, datetime.timezone.utc).date().isoformat(),
                                   'anteil_flaeche_prozent': round(100 * g.area / F.area, 2), 'anteil_sichtbar_prozent': round(100 * sicht.area / F.area, 2),
                                   'sichtbar_grenzen_EN': [round(v) for v in sicht.bounds] if sicht.area > 0 else None})
            schon = g if schon is None else schon.union(g)
        leer = round(100 * (a.max(0) == 0).mean(), 3)
        info['bloecke'][name] = {'datei': os.path.relpath(ziel, ROH), 'pixel': [W, H], 'm_je_pixel': s, 'x0': b['x0'], 'x1': b['x1'], 'z0': b['z0'], 'z1': b['z1'],
                                 'anteil_schwarz_prozent': leer, 'teile': teile_info}
        log('Luftbild', name, ziel, (W, H), 'neue Kacheln', neu, 'schwarz %.3f %%' % leer, [(t['staat'], t['jahr'], t['aufloesung_m'], t['anteil_sichtbar_prozent']) for t in teile_info])
    if not OHNE_MOSAIK: json.dump(info, open(os.path.join(DL, 'luftbild', 'luftbild.json'), 'w'), ensure_ascii=False, indent=1)
log('FERTIG', teile)
