# Schreibt ~/drift/roh/cinque/RAHMEN.json: Bezugssystem, Ursprung, Bereiche und Lage der wichtigen Punkte der Karte 0 "Cinque Torri".
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/gelaende_rahmen.py <osm/punkte.json> <RAHMEN.json> [gelaende/dgm_spiel.tif]
# punkte.json = eine Overpass-Abfrage (Gipfel, Huetten, Paesse, Lifte, Seen; 23.12.2026). dgm_spiel.tif (optional): y aus dem Gelaende
# (Gipfel und Tuerme: hoechster Punkt im Umkreis von 30 m samt Lage, sonst Wert am Punkt).
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, KONVERGENZ, RASTER, FEIN, KARTE, spiel, gitter_azimut
from pyproj import Transformer

quelle, ziel = sys.argv[1], sys.argv[2]
dgm = None
if len(sys.argv) > 3:
    import rasterio
    with rasterio.open(sys.argv[3]) as f: dgm = f.read(1)


def dgm_wert(x, z, r=0):
    """y am Punkt (r = 0) oder hoechster Punkt im Umkreis r (Lage x, z dazu)."""
    c, w = int(round(x + 2560)), int(round(z + 2560))
    if not (r <= c < 5121 - r and r <= w < 5121 - r): return None
    if r == 0: return round(float(dgm[w, c]), 2), x, z
    sub = dgm[w - r:w + r + 1, c - r:c + r + 1]; i = __import__('numpy').unravel_index(sub.argmax(), sub.shape)
    return round(float(sub[i]), 2), float(c - r + i[1] - 2560), float(w - r + i[0] - 2560)
t = Transformer.from_crs(4326, 32632, always_xy=True)
el = json.load(open(quelle))['elements']


def mitte(e):
    if e['type'] == 'node': return e['lon'], e['lat']
    g = e.get('geometry') or []
    if not g: return None
    return sum(p['lon'] for p in g) / len(g), sum(p['lat'] for p in g) / len(g)


def punkt(e):
    m = mitte(e)
    if not m: return None
    E, N = t.transform(*m); tg = e.get('tags', {})
    try: Hosm = float(tg.get('ele', 'x').replace(',', '.'))
    except ValueError: Hosm = None
    x, _, z = spiel(E, N)
    r = {'name': tg.get('name'), 'osm': e['type'] + '/' + str(e['id']), 'E': round(E, 1), 'N': round(N, 1), 'x': round(x, 1), 'z': round(z, 1)}
    if dgm is not None:
        spitze = tg.get('natural') == 'peak'
        v = dgm_wert(x, z, 30 if spitze else 0)
        if v: r['y'] = v[0]; r['H_dgm'] = round(v[0] + H0, 1)
        if v and spitze: r['spitze_dgm'] = [v[1], v[2]]
    if Hosm is not None: r['H_osm'] = Hosm
    return r


def drinnen(p, b, rand=0): return b['x0'] - rand <= p['x'] <= b['x1'] + rand and b['z0'] - rand <= p['z'] <= b['z1'] + rand


tuerme, huetten, gipfel, paesse, lifte, seen = [], [], [], [], [], []
for e in el:
    tg = e.get('tags', {}); p = punkt(e)
    if not p or not p['name'] and 'aerialway' not in tg: continue
    if not drinnen(p, RASTER, 1500): continue
    if tg.get('natural') == 'peak':
        (tuerme if p['name'] and p['name'].startswith('Torre') and drinnen(p, FEIN) else gipfel).append(p)
    elif tg.get('tourism') in ('alpine_hut', 'wilderness_hut'): huetten.append(p)
    elif tg.get('mountain_pass') == 'yes' or tg.get('natural') == 'saddle': paesse.append(p)
    elif 'aerialway' in tg:
        g = e['geometry']; a = t.transform(g[0]['lon'], g[0]['lat']); b = t.transform(g[-1]['lon'], g[-1]['lat'])
        p.update(art=tg['aerialway'], von=[round(a[0] - E0, 1), round(N0 - a[1], 1)], bis=[round(b[0] - E0, 1), round(N0 - b[1], 1)]); lifte.append(p)
    elif tg.get('natural') == 'water': seen.append(p)


def kurs(von, nach):
    """Gitter-Azimut von (x, z) nach (x, z) in Grad (Nord = -z)."""
    return round(math.degrees(math.atan2(nach[0] - von[0], -(nach[1] - von[1]))) % 360, 1)


tg = next(p for p in tuerme if p['name'] == 'Torre Grande')
TG = (tg['x'], tg['z'])
# Startpunkte: Lage vorlaeufig (neben der Huette bzw. am Gipfel, frei von Gebaeuden zu pruefen), y = Gelaende + 1,5 beim Laden
starts = [
    {'label': 'Rifugio Cinque Torri', 'x': 1722.0, 'z': -160.0, 'blick': 'Torre Grande'},
    {'label': 'Rifugio Scoiattoli', 'x': 1170.0, 'z': -128.0, 'blick': 'Torre Grande'},
    {'label': 'Nuvolau', 'x': 1100.0, 'z': 1300.0, 'blick': 'Torre Grande'},
    {'label': 'Passo Falzarego', 'x': -1815.0, 'z': -1175.0, 'blick': 'Torre Grande'},
]
TS = tuple(tg.get('spitze_dgm', TG))
for s in starts:
    s['kurs'] = kurs((s['x'], s['z']), TS); s['blick'] = [TS[0], round(tg.get('y', 261.7), 1), TS[1]]
    if dgm is not None: s['gelaende_y'] = dgm_wert(s['x'], s['z'])[0]

rahmen = {
    'karte': 'cinque', 'stand': '2026-12-24', 'zustaendig': 'Strang Cinque Torri, Baustein Rahmen und Gelaende',
    'crs': 'EPSG:32632', 'crs_name': 'WGS 84 / UTM zone 32N (Gitternord, ohne Drehung, ohne Massstab)',
    'ursprung': {'E': E0, 'N': N0, 'H': H0},
    'umrechnung': {'x': 'E - %.0f' % E0, 'z': '%.0f - N' % N0, 'y': 'H - %.0f' % H0,
                   'E': 'x + %.0f' % E0, 'N': '%.0f - z' % N0, 'H': 'y + %.0f' % H0,
                   'hoehe': 'H = Hoehe ueber Meer (orthometrisch, wie PST-DTM, Veneto-DTM, TINITALY, COP-DEM)',
                   'azimut': 'Azimut im Spiel = Gitter-Azimut = wahrer Azimut - %.2f Grad' % KONVERGENZ,
                   'massstab': 'UTM-Massstab 1,000265 am Ursprung (ignoriert)',
                   'lonlat': 'pyproj Transformer.from_crs(4326, 32632, always_xy=True) -> (E, N), dann x = E - E0, z = N0 - N',
                   'python': 'daten/cinque/umrechnung.py (spiel(E, N, H) -> (x, y, z), utm(x, z, y) -> (E, N, H))'},
    'bezug_h': H0, 'meridiankonvergenz_grad': KONVERGENZ,
    'rechteck': {**KARTE, 'bedeutung': 'fliegbar, Kartenrand (Mitte x 0, z 250, halbe Seiten 2450 / 2200); Lagazuoi, Tofane, Col dei Bos bleiben Kulisse'},
    'raster': {**RASTER, 'schritt': 2.0, 'bedeutung': 'Gelaende (hoehe.bin, 2 m, gross), Baeume, Bodenbild karte, Maske; ausserhalb nur Fernsicht'},
    'fein': {**FEIN, 'schritt': 1.0, 'bedeutung': 'Gelaende 1 m (zweiter Block in hoehe.bin) um die Tuerme, Scoiattoli, Rifugio Cinque Torri, Averau; feine Bodenbilder'},
    'mitte': {'x': 0, 'z': 0, 'bedeutung': 'Mittelpunkt fuer Fern-Kreise (wie Teufelsberg)'},
    'dateien': {
        'dgm_spiel': 'gelaende/dgm_spiel.tif: Rasterbereich x/z -2560..2560, 1 m, Float32, Wert = y (H - 2100), Pixelmitte = ganze Meter, Zeile 0 = z -2560 (Norden), Spalte 0 = x -2560',
        'dgm_fern': 'gelaende/dgm_fern.tif: x/z -20010..20010, 30 m, Float32, Wert = y, sonst wie dgm_spiel',
        'dgm_umland': 'gelaende/dgm_umland.tif: x/z -8000..8000, 5 m, Float32, Wert = y (Nahkulisse Tofane, Lagazuoi, Col Gallina)',
        'fertig': 'gelaende/FERTIG (Marke, sobald alle drei geschrieben sind)'},
    'tuerme': tuerme, 'huetten': huetten, 'paesse': paesse, 'gipfel': gipfel, 'lifte': lifte, 'seen': seen,
    'starts': starts,
    'hinweis': 'Lage aus OpenStreetMap (ODbL), Abfrage 23.12.2026; y/H_dgm aus gelaende/dgm_spiel.tif (Gipfel: hoechster Punkt im Umkreis 30 m, Lage spitze_dgm). Startpunkte vorlaeufig (frei von Gebaeuden pruefen), y beim Laden = Gelaende + 1,5.',
}
json.dump(rahmen, open(ziel, 'w'), ensure_ascii=False, indent=1)
print('geschrieben', ziel, len(tuerme), 'Tuerme', len(huetten), 'Huetten', len(gipfel), 'Gipfel', len(lifte), 'Lifte', len(seen), 'Seen')
for s in starts: print(s)
