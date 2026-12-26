# LoD2 (Geoportal Berlin, dl-de/zero-2-0) -> lod2.pkl in Spielkoordinaten der Karte Teufelsberg
# x = E - 380600, y = NHN - 30,6, z = 5817750 - N (Gitternord, keine Drehung, siehe umrechnung.py)
# Aufruf auf dem mini in ~/drift/teufelsberg/gebaeude: ~/drift/venv/bin/python gebaeude_lesen.py
import glob, os, pickle, sys, zipfile
import numpy as np
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER
ROH = os.path.expanduser('~/drift/teufelsberg/roh')
B = '{http://www.opengis.net/citygml/building/1.0}'; G = '{http://www.opengis.net/gml}'


def ring(lr):
    a = np.array(lr.find(G + 'posList').text.split(), float).reshape(-1, 3)
    return np.column_stack([a[:, 0] - E0, a[:, 2] - H0, N0 - a[:, 1]])[:-1]


def teil(el, elter, func):
    f = el.findtext(B + 'function') or func
    o = dict(id=el.get(G + 'id'), elter=elter, func=f, dach=el.findtext(B + 'roofType'), hoehe=float(el.findtext(B + 'measuredHeight') or 0),
             name=el.findtext(G + 'name'), wand=[], dachfl=[], boden=[], schluss=[])
    for bb in el.findall(B + 'boundedBy'):
        for s in bb:
            art = {'WallSurface': 'wand', 'RoofSurface': 'dachfl', 'GroundSurface': 'boden', 'ClosureSurface': 'schluss'}.get(etree.QName(s).localname)
            if not art: continue
            for p in s.iter(G + 'Polygon'):
                o[art].append([ring(r) for r in p.iter(G + 'LinearRing')])
    return o


def kachel(fn):
    out = []
    with zipfile.ZipFile(fn) as z:
        for q in z.namelist():
            if not q.endswith(('.xml', '.gml')): continue
            root = etree.fromstring(z.read(q), etree.XMLParser(huge_tree=True))
            for b in root.iter(B + 'Building'):
                i = b.get(G + 'id'); f = b.findtext(B + 'function')
                for o in [teil(b, i, f)] + [teil(p, i, f) for p in b.iter(B + 'BuildingPart')]:
                    if not o['boden'] and not o['dachfl']: continue
                    a = np.vstack([r for q_ in (o['boden'] or o['dachfl']) for r in q_]); c = (a.min(0) + a.max(0)) / 2
                    if RASTER['x0'] <= c[0] <= RASTER['x1'] and RASTER['z0'] <= c[2] <= RASTER['z1']:
                        o['kachel'] = os.path.basename(fn); out.append(o)
    return out


if __name__ == '__main__':
    r = [o for f in sorted(glob.glob(ROH + '/LoD2_*.zip')) for o in kachel(f)]
    pickle.dump(r, open('lod2.pkl', 'wb'))
    print(len(r), 'Teile in', len({o['elter'] for o in r}), 'Gebaeuden;', sum(len(o['wand']) for o in r), 'Waende', sum(len(o['dachfl']) for o in r), 'Dachflaechen')
    from collections import Counter
    print('Kacheln', Counter(o['kachel'] for o in r)); print('Dachformen', Counter(o['dach'] for o in r)); print('Funktionen', Counter(o['func'] for o in r).most_common(20))
