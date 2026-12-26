# Boden Cinque Torri: Sentinel-2-L2A-Szenen für die Farbe des Bodenbilds suchen (Copernicus, frei; STAC Earth Search, ohne Konto).
# Gesucht: Spätsommer (Juli bis September), wolken- und schneearm über den Cinque Torri. Ergebnis: Liste nach Wolken- und Schneeanteil der Kachel,
# die eigentliche Prüfung im Kartenausschnitt macht boden_s2_laden.py mit dem SCL-Band.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_s2_suche.py <zielordner>
import sys, os, json, urllib.request
ZIEL = sys.argv[1]; os.makedirs(ZIEL, exist_ok=True)
URL = 'https://earth-search.aws.element84.com/v1/search'
PUNKT = {'type': 'Point', 'coordinates': [12.035, 46.507]}          # zwischen Cinque Torri und Averau
gefunden = []
for jahr in (2021, 2022, 2023, 2024, 2025):
    body = {'collections': ['sentinel-2-l2a'], 'intersects': PUNKT, 'datetime': f'{jahr}-07-01T00:00:00Z/{jahr}-09-30T23:59:59Z',
            'query': {'eo:cloud_cover': {'lt': 25}}, 'limit': 200}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'drift-recherche/1.0'})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    for f in r['features']:
        p = f['properties']
        gefunden.append(dict(id=f['id'], datum=p['datetime'], wolken=p.get('eo:cloud_cover'), schnee=p.get('s2:snow_ice_percentage'),
                             kachel=p.get('s2:mgrs_tile') or p.get('mgrs:utm_zone'), sonne_hoehe=90 - p.get('view:sun_elevation', 0) if False else p.get('view:sun_elevation'),
                             sonne_azimut=p.get('view:sun_azimuth'), baseline=p.get('s2:processing_baseline'),
                             assets={k: v['href'] for k, v in f['assets'].items() if k in ('red', 'green', 'blue', 'nir', 'scl', 'visual', 'rededge1', 'swir16')}))
gefunden.sort(key=lambda g: (g['wolken'] or 0) + 3 * (g['schnee'] or 0))
json.dump(gefunden, open(os.path.join(ZIEL, 'szenen.json'), 'w'), indent=1)
for g in gefunden[:40]:
    print(g['datum'][:10], g['id'], 'Wolken %.2f' % (g['wolken'] or 0), 'Schnee %.2f' % (g['schnee'] or 0), 'Sonne', g['sonne_hoehe'], g['sonne_azimut'])
print(len(gefunden), 'Szenen')
