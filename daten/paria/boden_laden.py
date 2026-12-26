# Luftbild der Karte 6 „Paria Canyon“ (Probe) je Bildflug laden: USDA NAIP über den NAIP-Dienst der USGS (USGSNAIPPlus/ImageServer, exportImage),
# Rohwerte aller vier Kanäle (R, G, B, NIR; Rasterfunktion None), bilinear, EPSG:6341. Gemeinfrei, Nennung erbeten (USDA FPAC-BC APFO).
# Warum je Bildflug: Der Standard des Dienstes legt den neuesten Jahrgang oben auf (Arizona 2023 über Utah 2021) und schneidet hart. Die Bildnaht
# läuft mitten durch den Mündungskessel (z ≈ 22 … 37). Mit beiden Bildern getrennt (esriMosaicLockRaster) lassen sich Lage, Farbe und Schatten
# angleichen und in der Überlappung (nur rund 8 m) weich überblenden (boden_bild.py).
#   ut2021: Utah 2021 (0,6 m, 05.09.2021), Kacheln m_3711157_se_12_060_20210905, m_3711158_sw_12_060_20210905
#   az2023: Arizona 2023 (0,3 m, 14./15.07.2023), Kacheln m_3611101_ne, m_3611102_nw, m_3711157_se, m_3711158_sw (_12_030_2023071x)
# Blöcke (Bildkanten = Bereichskanten, Pixel sind Flächen, erste Zeile = kleinstes z = Norden):
#   fein:  0,5 m, x −1024 … 1024, z −2048 … 2048 (4096 × 8192), Utah bis z +120, Arizona ab z −120
#   karte: 1,5 m, x/z −3072 … 3072 (4096 × 4096), ebenso
# Ablage: ~/drift/roh/paria/dl/luftbild_boden/ (katalog.json, <flug>_<block>_<zeile>_<spalte>.tif). Downloads nur lesen, nie ausführen.
# Kacheln zu 1024 Pixeln (der Dienst brach am 26.12. größere Anfragen nach rund 100 s mit 504 ab); die ersten vier Kacheln zu 2048 Pixeln
# (Utah, fein, z < 0) werden weiter benutzt. Reihenfolge: zuerst die Zeilen an der Naht, dann nach außen.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_laden.py [katalog] [laden] [pruefen]
import os, sys, json, time, urllib.parse, urllib.request, datetime, zoneinfo
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, RASTER, FEIN

ROH = os.path.expanduser('~/drift/roh/paria')
DL = os.path.join(ROH, 'dl/luftbild_boden')
NAIP = 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'
UA = {'User-Agent': 'drift-karte/1.0'}
TIFF = (b'II*\x00', b'MM\x00*')
HEUTE = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat()
BLOECKE = {'fein': (FEIN, 0.5), 'karte': (RASTER, 1.5)}
# Bildflüge: Staat, Jahr, Zeilenbereich in z (Utah reicht bis z ≈ 14 … 60 nach Süden, Arizona ab z ≈ −2 … 44 nach Norden; großzügig)
FLUEGE = {'ut2021': ('UT', 2021, None, 120.0), 'az2023': ('AZ', 2023, -120.0, None)}
T = 1024
T_ALT = 2048                                   # Kachelgröße der ersten Ladung (vier Kacheln Utah fein), wird weiter gelesen
t0 = time.time()


def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def holen(url, zeit=300, versuche=6, erwartet=None):
    """GET mit Wiederholung (der Dienst antwortet gelegentlich mit 502); erwartet = Anfangsbytes, sonst Fehlerantwort."""
    for v in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zeit) as r:
                b = r.read()
            if erwartet and not any(b.startswith(e) for e in erwartet):
                raise ValueError('unerwartete Antwort: %r' % b[:300])
            return b
        except Exception as f:
            log('  Fehler', type(f).__name__, str(f)[:200], '- neuer Versuch', v + 1); time.sleep(5 + 20 * v)
    raise SystemExit('aufgegeben: ' + url[:300])


def katalog():
    r = RASTER
    hb = '%.0f,%.0f,%.0f,%.0f' % (E0 + r['x0'], N0 - r['z1'], E0 + r['x1'], N0 - r['z0'])
    q = urllib.parse.urlencode({'geometry': hb, 'geometryType': 'esriGeometryEnvelope', 'inSR': 6341, 'outSR': 6341, 'spatialRel': 'esriSpatialRelIntersects',
                                'where': 'Category=1', 'outFields': 'OBJECTID,Name,State,Year,acquisition_date,resolution_value', 'returnGeometry': 'true', 'f': 'json'})
    b = holen(NAIP + '/query?' + q, erwartet=(b'{',)); d = json.loads(b)
    if 'error' in d: raise SystemExit('Dienstfehler: %s' % d['error'])
    os.makedirs(DL, exist_ok=True); open(os.path.join(DL, 'katalog.json'), 'wb').write(b)
    for f in d['features']:
        a = f['attributes']
        log('  ', a['OBJECTID'], a['Name'], a['State'], a['Year'], datetime.datetime.fromtimestamp(a['acquisition_date'] / 1000, datetime.timezone.utc).date(), a['resolution_value'])


def ids():
    d = json.load(open(os.path.join(DL, 'katalog.json')))
    aus = {}
    for flug, (staat, jahr, _, _) in FLUEGE.items():
        aus[flug] = sorted(f['attributes']['OBJECTID'] for f in d['features'] if f['attributes']['State'] == staat and f['attributes']['Year'] == jahr)
        if not aus[flug]: raise SystemExit('kein Bild für %s im Katalog' % flug)
    return aus


def breite(datei):
    """Breite einer geladenen Kachel in Pixeln (0, wenn unlesbar)."""
    try:
        import rasterio
        with rasterio.open(datei) as d: return d.width
    except Exception:
        return 0


def kacheln(block, flug, alle=False):
    """Kacheln eines Bildflugs: (Datei, Zeilen j0..j1, Spalten i0..i1) im Pixelgitter des Blocks, die Zeilen an der Naht zuerst.
    Liegt eine Kachel ganz in einer schon geladenen 2048er-Kachel, kommt diese (einmal) an ihre Stelle. Ob eine Datei eine 2048er-Kachel ist,
    entscheidet ihre Breite: die Namen der 2048er- und der 1024er-Kacheln an Vielfachen von 2048 sind gleich (am 26.12. lud die Karte Utah deshalb
    die Zeilen 0 … 2048 erst in 1024er-, dann in zwei 2048er-Kacheln; die Gegenprobe gegen das Standardmosaik zeigte keine Abweichung)."""
    b, s = BLOECKE[block]; W, H = round((b['x1'] - b['x0']) / s), round((b['z1'] - b['z0']) / s)
    _, _, za, zb = FLUEGE[flug]
    ja = 0 if za is None else max(0, int(np.floor((za - b['z0']) / s)))
    jb = H if zb is None else min(H, int(np.ceil((zb - b['z0']) / s)))
    zeilen = list(range(ja, jb, T))
    if zb is not None: zeilen.reverse()                     # Utah: von Süden (Naht) nach Norden
    schon = set()
    for j0 in zeilen:
        for i0 in range(0, W, T):
            ja2, ia2 = j0 - j0 % T_ALT, i0 - i0 % T_ALT
            alt = os.path.join(DL, '%s_%s_%05d_%05d.tif' % (flug, block, ja2, ia2))
            if ja2 >= ja and ja2 + T_ALT <= jb and ia2 + T_ALT <= W and os.path.exists(alt) and breite(alt) == T_ALT:
                if alt not in schon: schon.add(alt); yield alt, ja2, ja2 + T_ALT, ia2, ia2 + T_ALT
                continue
            yield os.path.join(DL, '%s_%s_%05d_%05d.tif' % (flug, block, j0, i0)), j0, min(jb, j0 + T), i0, min(W, i0 + T)


def gueltig_soll(block, flug, j0, j1):
    """Zeilen, die sicher ganz im Bildflug liegen (Utah nördlich z −60, Arizona südlich z +120): dort darf kein Pixel leer sein."""
    b, s = BLOECKE[block]
    z = b['z0'] + (np.arange(j0, j1) + .5) * s
    return z < -60 if flug == 'ut2021' else z > 120


def laden():
    import rasterio
    from rasterio.io import MemoryFile
    from rasterio.transform import Affine
    I = ids(); log('Bildflüge', I)
    for block, (b, s) in BLOECKE.items():
        L, O = E0 + b['x0'], N0 - b['z0']
        for flug in FLUEGE:
            regel = json.dumps({'mosaicMethod': 'esriMosaicLockRaster', 'lockRasterIds': I[flug]})
            for datei, j0, j1, i0, i1 in kacheln(block, flug):
                w, h = i1 - i0, j1 - j0; bbox = (L + i0 * s, O - j1 * s, L + i1 * s, O - j0 * s)
                for versuch in range(4):
                    if not os.path.exists(datei):
                        rand = 0 if versuch == 0 else 2
                        bb = (bbox[0] - rand * s, bbox[1] - rand * s, bbox[2] + rand * s, bbox[3] + rand * s)
                        p = {'bbox': ','.join('%.3f' % v for v in bb), 'bboxSR': 6341, 'imageSR': 6341, 'size': '%d,%d' % (w + 2 * rand, h + 2 * rand),
                             'format': 'tiff', 'pixelType': 'U8', 'renderingRule': json.dumps({'rasterFunction': 'None'}), 'mosaicRule': regel,
                             'interpolation': 'RSP_BilinearInterpolation', 'compression': 'LZ77', 'f': 'image'}
                        z = time.time(); by = holen(NAIP + '/exportImage?' + urllib.parse.urlencode(p), erwartet=TIFF)
                        if rand:
                            with MemoryFile(by) as mf, mf.open() as d:
                                a = d.read()[:, rand:rand + h, rand:rand + w]; prof = dict(d.profile)
                            for k in ('blockxsize', 'blockysize', 'tiled', 'interleave'): prof.pop(k, None)
                            prof.update(driver='GTiff', width=w, height=h, transform=Affine(s, 0, bbox[0], 0, -s, bbox[3]), compress='deflate')
                            with MemoryFile() as mf2:
                                with mf2.open(**prof) as d2: d2.write(a)
                                by = mf2.read()
                        open(datei + '.neu', 'wb').write(by); os.replace(datei + '.neu', datei)
                        log(os.path.basename(datei), '%d x %d' % (w, h), '%.1f MB' % (len(by) / 1e6), '%.0f s' % (time.time() - z)); time.sleep(1)
                    grund = ''
                    try:
                        with rasterio.open(datei) as d:
                            ok = (d.width, d.height, d.count) == (w, h, 4) and abs(d.transform.c - bbox[0]) < 1e-3 and abs(d.transform.f - bbox[3]) < 1e-3 \
                                and abs(d.transform.a - s) < 1e-6 and d.crs is not None and d.crs.to_epsg() == 6341
                            a = d.read() if ok else None
                        if not ok: grund = 'Form oder Lage'
                        else:
                            leer = a.max(0) == 0; soll = gueltig_soll(block, flug, j0, j1)
                            if leer[soll].any(): grund = 'leere Pixel im sicheren Bereich: %d' % int(leer[soll].sum())
                            elif leer.all(): grund = 'ganz leer'
                    except Exception as f:
                        grund = 'unlesbar: %s' % f
                    if not grund: break
                    os.remove(datei); log('Kachel verworfen (%s), neuer Versuch' % grund, os.path.basename(datei))
                else:
                    raise SystemExit('Kachel %s nach 4 Versuchen falsch' % datei)


def mosaik(block, flug):
    """Bild eines Bildflugs über den ganzen Block (uint8, H × W × 4, außerhalb 0) und Maske der gültigen Pixel."""
    import rasterio
    b, s = BLOECKE[block]; W, H = round((b['x1'] - b['x0']) / s), round((b['z1'] - b['z0']) / s)
    a = np.zeros((H, W, 4), np.uint8)
    for datei, j0, j1, i0, i1 in kacheln(block, flug):
        with rasterio.open(datei) as d: a[j0:j1, i0:i1] = d.read().transpose(1, 2, 0)
    return a, a.max(2) > 0


def pruefen():
    """Gegenprobe: außerhalb der Naht müssen beide Bildflüge zusammen das Standardmosaik des Daten-Bausteins ergeben (dl/luftbild/*.tif, RGB)."""
    import rasterio
    for block, datei in (('fein', 'luftbild_fein_0p5m.tif'), ('karte', None)):
        ut, vu = mosaik(block, 'ut2021'); az, va = mosaik(block, 'az2023')
        b, s = BLOECKE[block]; z = b['z0'] + (np.arange(ut.shape[0]) + .5) * s
        beide = vu & va; zz = np.broadcast_to(z[:, None], beide.shape)
        log(block, 'Utah gültig %.1f %%, Arizona %.1f %%, beide %.2f %% (z %.1f … %.1f), keins %.3f %%' % (
            100 * vu.mean(), 100 * va.mean(), 100 * beide.mean(), zz[beide].min(), zz[beide].max(), 100 * (~vu & ~va).mean()))
        # Überlappung je 512-m-Spalte: Nordrand Arizona, Südrand Utah
        for i in range(0, ut.shape[1], ut.shape[1] // 8):
            sp = slice(i, i + ut.shape[1] // 8); x = b['x0'] + (i + ut.shape[1] // 16) * s
            zu = zz[:, sp][vu[:, sp]].max(); za = zz[:, sp][va[:, sp]].min()
            log('   x %6.0f: Arizona ab z %.1f, Utah bis z %.1f, Überlappung %.1f m' % (x, za, zu, zu - za))
        if datei:
            with rasterio.open(os.path.join(ROH, 'dl/luftbild', datei)) as d: std = d.read().transpose(1, 2, 0)
            nur_u = vu & ~va; nur_a = va & ~vu
            for n, m, q in (('Utah', nur_u, ut), ('Arizona', nur_a, az)):
                diff = np.abs(std[m].astype(int) - q[m][:, :3].astype(int))
                log('  Standardmosaik gegen %s: mittlere Abweichung %s, Anteil > 2: %.4f %%' % (n, diff.mean(0).round(3), 100 * (diff.max(1) > 2).mean()))


if __name__ == '__main__':
    for t in sys.argv[1:] or ['katalog', 'laden', 'pruefen']: globals()[t]()
    log('FERTIG')
