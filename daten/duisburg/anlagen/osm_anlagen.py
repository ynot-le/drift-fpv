# OSM-Objekte der Hüttenanlage aus der Overpass-Antwort des Rahmens (osm/park.json) suchen: Hochöfen, Kamine, Gasometer, Bunker, Rohre …
# Aufruf: python -I osm_anlagen.py <park.json> <aus.json>
import json, sys
from pyproj import Transformer
t = Transformer.from_crs(4326, 25832, always_xy=True)
d = json.load(open(sys.argv[1]))
knoten = {e['id']: (e['lon'], e['lat']) for e in d['elements'] if e['type'] == 'node'}
wege = {e['id']: e for e in d['elements'] if e['type'] == 'way'}
aus = []
SCHL = ('man_made', 'building', 'historic', 'industrial', 'tourism', 'leisure', 'name', 'disused', 'ruins', 'tower:type', 'bridge', 'railway', 'power', 'sport', 'amenity', 'height', 'substance', 'location')
for e in d['elements']:
    tg = e.get('tags', {})
    if not tg: continue
    if e['type'] == 'node' and not any(k in tg for k in ('man_made', 'historic', 'name', 'tourism', 'height')): continue
    hat = {k: v for k, v in tg.items() if any(k.startswith(s) for s in SCHL)}
    if not hat: continue
    if e['type'] == 'node':
        pts = [knoten[e['id']]]
    elif e['type'] == 'way':
        pts = [knoten[n] for n in e.get('nodes', []) if n in knoten]
    else:
        pts = []
        for m in e.get('members', []):
            if m['type'] == 'way' and m['ref'] in wege:
                pts += [knoten[n] for n in wege[m['ref']].get('nodes', []) if n in knoten]
    if not pts: continue
    xy = [t.transform(lo, la) for lo, la in pts]
    E = sum(p[0] for p in xy) / len(xy); N = sum(p[1] for p in xy) / len(xy)
    aus.append({'typ': e['type'], 'id': e['id'], 'E': round(E, 1), 'N': round(N, 1), 'tags': hat, 'umriss': [[round(a, 2), round(b, 2)] for a, b in xy] if e['type'] != 'node' else None})
json.dump(aus, open(sys.argv[2], 'w'), ensure_ascii=False)
# Kurzliste im Kerngebiet
for a in aus:
    if 345300 < a['E'] < 346700 and 5705000 < a['N'] < 5706400:
        tg = a['tags']
        if any(k in tg for k in ('man_made', 'historic', 'name', 'height', 'tower:type', 'disused:man_made', 'building')) and (tg.get('building') not in (None,) or 'man_made' in tg or 'name' in tg or 'historic' in tg):
            print(a['typ'][0], a['id'], a['E'], a['N'], {k: v for k, v in tg.items() if k not in ('source',)})
