# Duisburg-Nord, Baustein Umland (Gebaeude, Baeume, Fernsicht), Schritt 1: Rohdaten laden (Mac mini).
# Aufruf: ~/drift/venv/bin/python -I fern_laden.py [dgm dom lod2 wms cir osm fern]   (ohne Angabe alles)
# Quellen (Datenlizenz Deutschland - Zero 2.0, ohne Konto): Geobasis NRW, https://www.opengeodata.nrw.de/produkte/geobasis/
#   DGM1/DOM1 (hm/dgm1_tiff, hm/dom1_tiff, Stand 2025), LoD2 (3dg/lod2_gml), DOP per WMS (www.wms.nrw.de/geobasis/wms_nw_dop,
#   Ebenen nw_dop_rgb und nw_dop_cir). OSM (ODbL) ueber eine Overpass-Abfrage (Landmarken bis 20 km).
# Ablage: ~/drift/roh/duisburg/umland/roh/<art>/. Schon geladene Kacheln des Bausteins Gelaende (~/drift/roh/duisburg/dgm1, dom1)
# werden mitbenutzt und nicht noch einmal geholt. Ferne Kacheln (6-20,5 km) werden gleich nach dem Laden verdichtet
# (DGM1 -> 25 m, LoD2 -> Grundriss/Boden/Traufe/First) und die Rohdatei geloescht (Platz auf dem Mac mini).
import os, sys, json, math, time, io, pickle, urllib.request, urllib.parse, concurrent.futures as cf
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W = os.path.expanduser('~/drift/roh/duisburg/umland/'); R = W + 'roh/'; IDX = W + 'index/'
GEL = os.path.expanduser('~/drift/roh/duisburg/')               # Rohdaten des Bausteins Gelaende (nur lesen)
UA = {'User-Agent': 'drift-recherche/1.0'}
NRW = 'https://www.opengeodata.nrw.de/produkte/geobasis/'
PFAD = {'dgm': 'hm/dgm1_tiff/dgm1_tiff/', 'dom': 'hm/dom1_tiff/dom1_tiff/', 'lod2': '3dg/lod2_gml/lod2_gml/'}
INDEX = {'dgm': 'hm_dgm1_tiff_dgm1_tiff.json', 'dom': 'hm_dom1_tiff_dom1_tiff.json', 'lod2': '3dg_lod2_gml_lod2_gml.json'}
NAH, FERN = 6100.0, 20600.0                                     # Umland bis 6 km (+ Rand), Skyline und ferner Boden bis 20 km
for d in ('dgm1', 'dom1', 'lod2', 'wms_umland', 'wms_weit', 'wms_cir', 'osm', 'fern_dgm', 'fern_lod2'): os.makedirs(R + d, exist_ok=True)


def hol(u, f, versuche=5):
    if os.path.exists(f): return f + ' da'
    for v in range(versuche):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300); d = r.read()
            open(f + '.t', 'wb').write(d); os.rename(f + '.t', f); return f'{os.path.basename(f)} {len(d) >> 10} KB'
        except urllib.error.HTTPError as e:
            if e.code == 404: return f'{os.path.basename(f)} 404'
            time.sleep(2 + 4 * v)
        except Exception:
            time.sleep(2 + 4 * v)
    return f'FEHLER {u}'


def namen(art):
    """Kachelname je (E-km, N-km) aus der Index-Datei des Produkts"""
    d = json.load(open(IDX + INDEX[art])); out = {}
    for ds in d['datasets']:
        for f in ds['files']:
            t = f['name'].split('_')
            try: e, n = int(t[2]), int(t[3])
            except Exception: continue
            out[(e, n)] = f['name']
    return out


def abstand(e, n):
    """Abstand der 1-km-Kachel (e, n) [km] zum Kartenursprung in m"""
    dx = max(e * 1000 - E0, 0, E0 - (e * 1000 + 1000)); dn = max(n * 1000 - N0, 0, N0 - (n * 1000 + 1000))
    return math.hypot(dx, dn)


def weiteste(e, n):
    return max(math.hypot(a - E0, b - N0) for a in (e * 1000, e * 1000 + 1000) for b in (n * 1000, n * 1000 + 1000))


def kacheln(rmin, rmax):
    k = []
    for e in range(int((E0 - rmax) // 1000) - 1, int((E0 + rmax) // 1000) + 2):
        for n in range(int((N0 - rmax) // 1000) - 1, int((N0 + rmax) // 1000) + 2):
            if abstand(e, n) < rmax and weiteste(e, n) > rmin: k.append((e, n))
    return k


def wms(ebene, e0, n0, e1, n1, px, f):
    u = ('https://www.wms.nrw.de/geobasis/wms_nw_dop?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap'
         f'&LAYERS={ebene}&STYLES=&CRS=EPSG:25832&BBOX={e0:.1f},{n0:.1f},{e1:.1f},{n1:.1f}&WIDTH={px}&HEIGHT={px}&FORMAT=image/png')
    return hol(u, f)


# ---------------------------------------------------------------- ferne Kacheln verdichten
def fern_dgm(e, n, name):
    """DGM1-Kachel 6-20 km -> Mittel je 25 m (40 x 40), Zeile 0 = Nordrand; Rohdatei weg"""
    ziel = R + f'fern_dgm/dgm25_{e}_{n}.npy'
    if os.path.exists(ziel): return 'da ' + ziel
    q = R + f'fern_dgm/{name}'
    r = hol(NRW + PFAD['dgm'] + name, q)
    if not os.path.exists(q): return r
    import rasterio
    with rasterio.open(q) as d:
        a = d.read(1).astype(np.float32); nd_ = d.nodata
    if nd_ is not None: a[a == nd_] = np.nan
    a[a < -100] = np.nan
    with np.errstate(all='ignore'):
        m = np.nanmean(a.reshape(40, 25, 40, 25), axis=(1, 3)).astype(np.float32)
    np.save(ziel, m); os.remove(q)
    return f'dgm25_{e}_{n} leer {float(np.isnan(m).mean()):.2f}'


CB = '{http://www.opengis.net/citygml/building/1.0}'; CG = '{http://www.opengis.net/gml}'
def fern_lod2(e, n, name):
    """LoD2-Kachel 6-20 km -> je Gebaeudeteil (Gebaeude-ID, Grundriss 2D, Boden, Traufe, First, Funktion), Teile ab 6 m Hoehe; Rohdatei weg"""
    ziel = R + f'fern_lod2/l2_{e}_{n}.pkl'
    if os.path.exists(ziel): return 'da ' + ziel
    q = R + f'fern_lod2/{name}'
    r = hol(NRW + PFAD['lod2'] + name, q)
    if not os.path.exists(q): return r
    from lxml import etree
    teile = []; alle = 0
    try:
        root = etree.parse(q, etree.XMLParser(huge_tree=True)).getroot()
        for b in root.iter(CB + 'Building'):
            bid = b.get(CG + 'id'); f = b.findtext(CB + 'function') or ''
            for p in (list(b.iter(CB + 'BuildingPart')) or [b]):
                pts = []; boden = []; dach = []
                for s in p.iter(CB + 'GroundSurface', CB + 'RoofSurface', CB + 'WallSurface'):
                    for pl in s.iter(CG + 'posList'):
                        a = np.array(pl.text.split(), float).reshape(-1, 3)
                        if s.tag == CB + 'GroundSurface': boden.append(a)
                        elif s.tag == CB + 'RoofSurface': dach.append(a)
                        pts.append(a)
                if not pts: continue
                alle += 1; A = np.vstack(pts); g = float((np.vstack(boden) if boden else A)[:, 2].min()); first = float(A[:, 2].max())
                traufe = float(min(d[:, 2].min() for d in dach)) if dach else first
                if first - g < 6: continue
                grund = [d[:-1, :2].astype(np.float64) for d in boden] if boden else []
                if not grund:
                    from shapely.geometry import MultiPoint
                    h = MultiPoint(A[:, :2]).convex_hull
                    if h.geom_type != 'Polygon': continue
                    grund = [np.array(h.exterior.coords)[:-1]]
                teile.append(dict(b=bid, f=(p.findtext(CB + 'function') or f)[-4:], g=g, t=traufe, h=first, grund=grund))
    except Exception as x:
        os.remove(q); return f'FEHLER {name} {x!r}'
    pickle.dump(teile, open(ziel, 'wb'), protocol=5); os.remove(q)
    return f'l2_{e}_{n} {len(teile)}/{alle} Teile'


# ---------------------------------------------------------------- OSM: eine Abfrage, Landmarken bis 20 km
def osm():
    f = R + 'osm/landmarken.json'
    if os.path.exists(f): return 'osm da'
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(E0, N0)
    a = f'(around:20500,{lat:.5f},{lon:.5f})'
    q = (f'[out:json][timeout:240];('
         f'nwr["man_made"~"^(chimney|cooling_tower|gasometer|blast_furnace|silo|water_tower|crane|flare|kiln|bridge)$"]{a};'
         f'nwr["man_made"="tower"]["height"]{a};'
         f'nwr["power"="plant"]{a};'
         f'nwr["height"](if:number(t["height"])>=35){a};'
         f'way["bridge"]["highway"~"^(motorway|trunk|primary|secondary)$"](if:length()>180){a};'
         f'way["bridge"]["railway"="rail"](if:length()>180){a};'
         f');out body geom;')
    d = urllib.parse.urlencode({'data': q}).encode()
    for v in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request('https://overpass-api.de/api/interpreter', data=d, headers=UA), timeout=300).read()
            json.loads(r); open(f, 'wb').write(r); return f'osm {len(r) >> 10} KB'
        except Exception as x:
            print('Overpass', v, repr(x)[:200], flush=True); time.sleep(30)
    return 'FEHLER osm'


if __name__ == '__main__':
    was = sys.argv[1:] or ['dgm', 'dom', 'lod2', 'wms', 'cir', 'osm', 'fern']
    t0 = time.time(); J = []
    with cf.ThreadPoolExecutor(4) as p:
        for art in ('dgm', 'dom'):
            if art not in was: continue
            nm = namen(art); k = kacheln(0, NAH); n_ = 0
            for e, n in k:
                if (e, n) not in nm: print('keine Kachel', art, e, n, flush=True); continue
                if os.path.exists(GEL + f'{art}1/{nm[(e, n)]}'): continue          # hat der Baustein Gelaende schon
                J.append(p.submit(hol, NRW + PFAD[art] + nm[(e, n)], R + f'{art}1/{nm[(e, n)]}')); n_ += 1
            print(art, 'Kacheln bis 6 km', len(k), 'zu laden', n_, flush=True)
        if 'lod2' in was:
            nm = namen('lod2'); k = kacheln(0, NAH)
            for e, n in k:
                if (e, n) in nm: J.append(p.submit(hol, NRW + PFAD['lod2'] + nm[(e, n)], R + f'lod2/{nm[(e, n)]}'))
            print('lod2 Kacheln bis 6 km', len(k), flush=True)
        if 'wms' in was:
            # umland: 2 m, x/z -4096..4096 in 4 x 4 Teilbildern zu 2048 m (1024 px); weit: 10 m, x/z -20480..20480 in 4 x 4 zu 10240 m (1024 px)
            for i in range(4):
                for j in range(4):
                    e0 = E0 - 4096 + 2048 * i; n1 = N0 + 4096 - 2048 * j
                    J.append(p.submit(wms, 'nw_dop_rgb', e0, n1 - 2048, e0 + 2048, n1, 1024, R + f'wms_umland/t_{j}_{i}.png'))
                    e0 = E0 - 20480 + 10240 * i; n1 = N0 + 20480 - 10240 * j
                    J.append(p.submit(wms, 'nw_dop_rgb', e0, n1 - 10240, e0 + 10240, n1, 1024, R + f'wms_weit/t_{j}_{i}.png'))
        if 'cir' in was:
            # Farbinfrarot 1 m fuer den Laubanteil (NDVI) der Baeume: x/z -1536..1536 in 3 x 3 Teilbildern zu 1024 m
            for i in range(3):
                for j in range(3):
                    e0 = E0 - 1536 + 1024 * i; n1 = N0 + 1536 - 1024 * j
                    J.append(p.submit(wms, 'nw_dop_cir', e0, n1 - 1024, e0 + 1024, n1, 1024, R + f'wms_cir/t_{j}_{i}.png'))
        if 'osm' in was: J.append(p.submit(osm))
        for j in cf.as_completed(J):
            r = j.result()
            if not r.endswith(' da'): print(r, flush=True)
    print('nah fertig', round(time.time() - t0), 's', flush=True)
    if 'fern' in was:
        nd = namen('dgm'); nl = namen('lod2'); k = kacheln(5800, FERN)
        print('ferne Kacheln', len(k), flush=True)
        with cf.ProcessPoolExecutor(5) as p:
            J = [p.submit(fern_dgm, e, n, nd[(e, n)]) for e, n in k if (e, n) in nd] + [p.submit(fern_lod2, e, n, nl[(e, n)]) for e, n in k if (e, n) in nl]
            for i, j in enumerate(cf.as_completed(J)):
                r = j.result()
                if i % 50 == 0 or r.startswith('FEHLER'): print(i, '/', len(J), r, round(time.time() - t0), 's', flush=True)
    print('FERTIG', round(time.time() - t0), 's', flush=True)
