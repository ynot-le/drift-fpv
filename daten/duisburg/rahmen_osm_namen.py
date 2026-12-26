# Rahmen: Liste auffaelliger Bauten und Gewaesser aus osm/park.json (Overpass 23.12.2026) mit Lage in EPSG:25832.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I rahmen_osm_namen.py ~/drift/roh/duisburg/osm/park.json
import json, sys, numpy as np
from pyproj import Transformer
t = Transformer.from_crs(4326, 25832, always_xy=True)
J = json.load(open(sys.argv[1]))
nodes = {}
for e in J['elements']:
    if e['type'] == 'node' and 'lat' in e: nodes[e['id']] = (e['lon'], e['lat'])
ways = {e['id']: e for e in J['elements'] if e['type'] == 'way'}
def mitte(e):
    if e['type'] == 'node': p = [nodes.get(e['id'])]
    elif e['type'] == 'way': p = [nodes[n] for n in e.get('nodes', []) if n in nodes]
    else:
        p = []
        for m in e.get('members', []):
            if m['type'] == 'way' and m['ref'] in ways: p += [nodes[n] for n in ways[m['ref']].get('nodes', []) if n in nodes]
            elif m['type'] == 'node' and m['ref'] in nodes: p.append(nodes[m['ref']])
    p = [q for q in p if q]
    if not p: return None
    a = np.array(p); E, N = t.transform(a[:, 0], a[:, 1]); return E.mean(), N.mean(), E.min(), E.max(), N.min(), N.max()
keys = ('man_made', 'historic', 'building', 'tourism', 'leisure', 'water', 'natural', 'waterway', 'landuse', 'railway', 'bridge', 'height')
for e in J['elements']:
    tg = e.get('tags', {})
    if not tg: continue
    nm = tg.get('name', '') + ' ' + tg.get('description', '')
    interessant = any(k in nm.lower() for k in ('hochofen', 'gasometer', 'kamin', 'schornstein', 'kraftzentrale', 'möller', 'moeller', 'gieß', 'winderhitzer', 'cowper', 'landschaftspark', 'emscher', 'erzbunker', 'bunker', 'sinter', 'klär', 'becken', 'piazza', 'hüttenwerk', 'kokerei', 'gebläse', 'magazin', 'schalthaus', 'pumpe', 'ingenhammshof', 'meiderich')) \
        or tg.get('man_made') in ('chimney', 'gasometer', 'tower', 'works', 'storage_tank', 'silo', 'pipeline', 'bunker_silo', 'kiln', 'water_tower', 'crane', 'blast_furnace') \
        or tg.get('historic') in ('industrial', 'monument', 'memorial', 'technical_monument') or tg.get('water') or tg.get('waterway')
    if not interessant: continue
    m = mitte(e)
    if not m: continue
    print(e['type'][0], e['id'], '%.1f %.1f  [%.0f..%.0f x %.0f..%.0f]' % m, {k: v for k, v in tg.items() if k in keys + ('name', 'height', 'ele', 'description', 'heritage', 'start_date', 'tower:type', 'building:levels')})
