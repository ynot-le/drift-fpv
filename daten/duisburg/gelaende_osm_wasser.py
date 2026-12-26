# Gelaende: Wasserflaechen aus OSM (osm/park.json) im Rasterbereich, mit Flaeche und Lage in Spielkoordinaten.
# Polygone aus Wegen (natural=water, waterway=riverbank, landuse=basin/reservoir, water=*) und Multipolygon-Relationen.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I gelaende_osm_wasser.py ~/drift/roh/duisburg/osm/park.json [aus.json]
import json, sys, os, numpy as np
from pyproj import Transformer
from shapely.geometry import Polygon, LineString, MultiPolygon, box
from shapely.ops import linemerge, polygonize, unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, RASTER
t = Transformer.from_crs(4326, 25832, always_xy=True)
J = json.load(open(sys.argv[1]))
nodes = {e['id']: (e['lon'], e['lat']) for e in J['elements'] if e['type'] == 'node' and 'lat' in e}
ways = {e['id']: e for e in J['elements'] if e['type'] == 'way'}
def xy(nids):
    p = [nodes[n] for n in nids if n in nodes]
    if len(p) < 2: return None
    a = np.array(p); E, N = t.transform(a[:, 0], a[:, 1]); return np.c_[E - E0, N0 - N]
def ist_wasser(tg):
    return tg.get('natural') == 'water' or tg.get('waterway') in ('riverbank', 'dock') or tg.get('landuse') in ('basin', 'reservoir') or ('water' in tg and tg.get('natural') in (None, 'water'))
fenster = box(RASTER['x0'] - 200, RASTER['z0'] - 200, RASTER['x1'] + 200, RASTER['z1'] + 200)
aus = []
for e in J['elements']:
    tg = e.get('tags', {})
    if not ist_wasser(tg): continue
    if e['type'] == 'way':
        p = xy(e.get('nodes', []))
        if p is None or len(p) < 4: continue
        g = Polygon(p).buffer(0)
    elif e['type'] == 'relation':
        aussen, innen = [], []
        for m in e.get('members', []):
            if m['type'] != 'way' or m['ref'] not in ways: continue
            p = xy(ways[m['ref']].get('nodes', []))
            if p is None: continue
            (innen if m.get('role') == 'inner' else aussen).append(LineString(p))
        polys = list(polygonize(linemerge(aussen))) if aussen else []
        if not polys: continue
        g = unary_union(polys)
        if innen:
            ip = list(polygonize(linemerge(innen)))
            if ip: g = g.difference(unary_union(ip))
    else: continue
    if g.is_empty or not g.intersects(fenster): continue
    gi = g.intersection(fenster)
    aus.append(dict(typ=e['type'], id=e['id'], tags={k: v for k, v in tg.items() if k in ('name', 'natural', 'water', 'waterway', 'landuse', 'intermittent', 'basin', 'covered')},
                    flaeche=round(gi.area, 1), bbox=[round(v, 1) for v in gi.bounds], geo=gi.__geo_interface__))
aus.sort(key=lambda a: -a['flaeche'])
for a in aus: print(a['typ'][0], a['id'], a['flaeche'], 'm2', a['bbox'], a['tags'])
if len(sys.argv) > 2: json.dump(aus, open(sys.argv[2], 'w'))
