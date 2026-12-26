# Fernsicht Cinque Torri, Schritt 1: Rohdaten für Umland und Kulisse laden (Mac mini, ~/drift/roh/cinque/fern/roh).
# Aufruf: ~/drift/venv/bin/python -I fern_laden.py [tin|cop|wc|edifici|s2 <szenen-id> …]   (ohne Angabe: tin cop wc edifici)
# Sentinel-Fenster um den Kartenursprung (x 0 / z 0): ±41 km auf 20 m (weit), ±8,2 km auf 10 m (nah)
# Quellen (alle ohne Konto):
#   TINITALY 1.1 (INGV, 10 m, CC BY 4.0) über WCS, UTM 32N, Blöcke 8 × 8 km, E 688–776 / N 5112–5200 km
#   Copernicus DEM GLO-30 (AWS-Bucket copernicus-dem-30m), Kacheln N46E011 und N46E012 ganz (Rand der Kulisse bis 45 km, Lücken)
#   ESA WorldCover 2021 v200 (10 m, CC BY 4.0, AWS-Bucket esa-worldcover), Fenster ±38 km
#   Sentinel-2 L2A (Copernicus, Earth Search / AWS-COGs): Bänder blue/green/red/nir + SCL
#   Edifici del Veneto (Regione del Veneto, IDT2, IODL 2.0), WFS-Ebene rv:edifici_veneto_feb2022, GeoJSON, lon 11,85–12,30 / lat 46,38–46,66
# Der Wert in den COGs ist Bodenreflexion × 10000. Bei „earthsearch:boa_offset_applied“ = true ist der Versatz −1000 schon abgezogen,
# dann gilt nur die Skala 1e-4 (der Versatz aus raster:bands nicht noch einmal).
import os, sys, json, time, math, urllib.request, urllib.error, concurrent.futures as cf
import numpy as np

W = os.path.expanduser('~/drift/roh/cinque/fern/'); R = W + 'roh/'
UA = {'User-Agent': 'drift-recherche/1.0'}
ET, NT = 733966.6, 5155078.4            # Torre Grande in UTM 32N (EPSG:32632), aus 46,5086° N / 12,0497° O
E0, N0 = 732600.0, 5154900.0            # Ursprung der Karte (RAHMEN.json, x 0 / z 0): Mitte der Sentinel-Fenster
for d in ('tin', 'cop', 'wc', 's2', 'edifici'): os.makedirs(R + d, exist_ok=True)
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); os.environ.setdefault('AWS_NO_SIGN_REQUEST', 'YES')
os.environ.setdefault('GDAL_HTTP_MAX_RETRY', '5'); os.environ.setdefault('GDAL_HTTP_RETRY_DELAY', '2')

def hol(u, f, versuche=5):
    if os.path.exists(f): return os.path.basename(f) + ' da'
    for v in range(versuche):
        try:
            d = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
            if d[:5] in (b'<?xml', b'<Exce', b'<ows:', b'<Serv'): raise RuntimeError(d[:300].decode('utf8', 'replace'))
            open(f + '.t', 'wb').write(d); os.rename(f + '.t', f); return f'{os.path.basename(f)} {len(d) >> 10} KB'
        except urllib.error.HTTPError as e:
            if e.code == 404: return f'{os.path.basename(f)} 404'
            time.sleep(2 + 4 * v)
        except Exception as e:
            fehler = str(e)[:200]; time.sleep(2 + 4 * v)
    return f'FEHLER {u} {fehler if "fehler" in dir() else ""}'

def tin():
    """TINITALY per WCS 2.0.1 in Blöcken 8 × 8 km (800 × 800 Zellen): E 688–776 km, N 5112–5200 km (gut ±41 km um den Kartenursprung)."""
    J = []
    e0, n0 = 688000, 5112000
    with cf.ThreadPoolExecutor(4) as p:
        for i in range(11):
            for j in range(11):
                a, b = e0 + 8000 * i, n0 + 8000 * j
                u = ('https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs?service=WCS&version=2.0.1&request=GetCoverage'
                     f'&coverageId=TINItaly_1_1__tinitaly_dem&subset=E({a},{a + 8000})&subset=N({b},{b + 8000})&format=image/tiff')
                J.append(p.submit(hol, u, R + f'tin/tin_{a // 1000}_{b // 1000}.tif'))
        for j in cf.as_completed(J): print(j.result(), flush=True)

def cop():
    J = []
    with cf.ThreadPoolExecutor(2) as p:
        for lon in (11, 12):
            n = f'Copernicus_DSM_COG_10_N46_00_E{lon:03d}_00_DEM'
            J.append(p.submit(hol, f'https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif', R + f'cop/{n}.tif'))
        for j in cf.as_completed(J): print(j.result(), flush=True)

def wc():
    """WorldCover 2021 (v200) im Fenster lon 11,55–12,55 / lat 46,15–46,87 aus den 3°-Kacheln N45E009 und N45E012."""
    import rasterio
    from rasterio.windows import from_bounds
    ziel = R + 'wc/worldcover_2021.npz'
    if os.path.exists(ziel): print('worldcover da'); return
    teile = []
    for kachel, (l0, l1) in (('N45E009', (11.55, 12.0)), ('N45E012', (12.0, 12.55))):
        u = f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{kachel}_Map.tif'
        with rasterio.open(u) as d:
            w = from_bounds(l0, 46.15, l1, 46.87, d.transform).round_offsets().round_lengths()
            a = d.read(1, window=w); tr = d.window_transform(w)
            print(kachel, a.shape, 'Klassen', np.unique(a)[:20], flush=True); teile.append((a, tr))
    h = min(t[0].shape[0] for t in teile)
    a = np.concatenate([t[0][:h] for t in teile], 1)
    np.savez_compressed(ziel, klasse=a, lon0=teile[0][1].c, lat0=teile[0][1].f, schritt=teile[0][1].a)
    print('worldcover', a.shape, flush=True)

def s2(sid):
    """Eine Szene: ±40 km auf 20 m (blue, green, red, nir, scl) und ±10 km auf 10 m (blue, green, red, nir)."""
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.enums import Resampling
    from pyproj import Transformer
    ziel = R + f's2/{sid}.npz'
    if os.path.exists(ziel): print(sid, 'da'); return
    it = json.load(urllib.request.urlopen(urllib.request.Request('https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/' + sid, headers=UA), timeout=60))
    p = it['properties']; A = it['assets']; schon = bool(p.get('earthsearch:boa_offset_applied'))
    aus = dict(id=sid, datum=p['datetime'], sonne=np.array([p.get('view:sun_elevation'), p.get('view:sun_azimuth')]), offset_schon=schon)
    with rasterio.open('/vsicurl/' + A['red']['href']) as d:
        crs = d.crs; t = Transformer.from_crs(32632, crs, always_xy=True)
    for name, halb, s, baender in (('weit', 41000, 20, ('blue', 'green', 'red', 'nir', 'scl')), ('nah', 8200, 10, ('blue', 'green', 'red', 'nir', 'scl'))):
        xs, ys = t.transform([E0 - halb, E0 + halb, E0 - halb, E0 + halb], [N0 - halb, N0 - halb, N0 + halb, N0 + halb])
        x0, x1 = math.floor(min(xs) / 20) * 20, math.ceil(max(xs) / 20) * 20; y0, y1 = math.floor(min(ys) / 20) * 20, math.ceil(max(ys) / 20) * 20
        breite, hoehe = int((x1 - x0) / s), int((y1 - y0) / s)
        for k in baender:
            with rasterio.open('/vsicurl/' + A[k]['href']) as d:
                # Fenster kann über die Kachel hinausreichen: boundless, außen 0 (= kein Wert)
                w = from_bounds(x0, y0, x1, y1, d.transform)
                a = d.read(1, window=w, out_shape=(hoehe, breite), boundless=True, fill_value=0,
                           resampling=Resampling.nearest if k == 'scl' else Resampling.average)
            if k == 'scl': aus[f'{name}_scl'] = a.astype(np.uint8)
            else:
                # als UInt16 ablegen (0 = kein Wert); Reflexion = wert * skala + versatz (fern_s2.py)
                rb = (A[k].get('raster:bands') or [{}])[0]; sk = rb.get('scale', 1e-4); vs = 0.0 if schon else rb.get('offset', 0.0)
                aus[f'{name}_{k}'] = a.astype(np.uint16); aus['skala'] = sk; aus['versatz'] = vs
                g = a[a > 0].astype(np.float32) * sk + vs
                print(sid, name, k, a.shape, 'Mittel %.4f' % (g.mean() if g.size else -1), 'leer %.3f' % float((a == 0).mean()), flush=True)
        aus[f'{name}_rahmen'] = np.array([x0, y0, x1, y1, s], np.float64)
    aus['crs'] = str(crs)
    np.savez_compressed(ziel, **aus)
    sc = aus['weit_scl']; n = sc.size
    print(sid, 'SCL ±40 km %:', {k: round(100 * float(np.isin(sc, v).sum()) / n, 2) for k, v in dict(leer=[0], wolke=[8, 9, 10], schatten=[3], schnee=[11], vegetation=[4], boden=[5], wasser=[6], dunkel=[2]).items()}, flush=True)

def edifici():
    """Gebäudeumrisse der Regione del Veneto (Carta Tecnica Regionale / DBT, Stand Februar 2022) als GeoJSON in EPSG:4326, ein Abruf
    (22.058 Umrisse; der Dienst liefert alle). Südtirol und Trentino sind nicht enthalten."""
    u = ('https://idt2-geoserver.regione.veneto.it/geoserver/wfs?service=WFS&VERSION=1.0.0&REQUEST=GetFeature&typeName=rv:edifici_veneto_feb2022'
         '&outputFormat=application/json&srsName=EPSG:4326&BBOX=11.85,46.38,12.30,46.66,EPSG:4326')
    print('edifici', hol(u, R + 'edifici/edifici.json'), flush=True)

if __name__ == '__main__':
    was = sys.argv[1:] or ['tin', 'cop', 'wc', 'edifici']
    if 's2' in was:
        for sid in was[was.index('s2') + 1:]: s2(sid)
        was = was[:was.index('s2')]
    for w_ in was: dict(tin=tin, cop=cop, wc=wc, edifici=edifici)[w_]()
    print('FERTIG', flush=True)
