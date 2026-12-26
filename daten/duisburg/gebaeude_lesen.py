# Duisburg-Nord, Baustein Umland: LoD2 (Geobasis NRW, dl-de/zero-2-0) im Rasterbereich -> lod2.pkl in Spielkoordinaten.
# x = E - 345860, y = NHN - 26,8, z = 5705560 - N (Gitternord, keine Drehung, siehe umrechnung.py)
# Liest die 1-km-Kacheln E 344-346, N 5704-5706 aus ~/drift/roh/duisburg/umland/roh/lod2 (fern_laden.py).
# Aufruf auf dem Mac mini in ~/drift/roh/duisburg/umland/gebaeude: ~/drift/venv/bin/python -I gebaeude_lesen.py
import glob, os, pickle, sys
import numpy as np
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER
ROH = os.path.expanduser('~/drift/roh/duisburg/umland/roh/lod2')
B = '{http://www.opengis.net/citygml/building/1.0}'; G = '{http://www.opengis.net/gml}'; GEN = '{http://www.opengis.net/citygml/generics/1.0}'


def ring(lr):
    pl = lr.find(G + 'posList')
    if pl is not None: a = np.array(pl.text.split(), float).reshape(-1, 3)
    else: a = np.array(' '.join(p.text for p in lr.iter(G + 'pos')).split(), float).reshape(-1, 3)
    return np.column_stack([a[:, 0] - E0, a[:, 2] - H0, N0 - a[:, 1]])[:-1]


def teil(el, elter, func, name):
    f = el.findtext(B + 'function') or func
    o = dict(id=el.get(G + 'id'), elter=elter, func=f, dach=el.findtext(B + 'roofType'), hoehe=float(el.findtext(B + 'measuredHeight') or 0),
             name=el.findtext(G + 'name') or name, wand=[], dachfl=[], boden=[], schluss=[])
    for bb in el.findall(B + 'boundedBy'):
        for s in bb:
            art = {'WallSurface': 'wand', 'RoofSurface': 'dachfl', 'GroundSurface': 'boden', 'ClosureSurface': 'schluss'}.get(etree.QName(s).localname)
            if not art: continue
            for p in s.iter(G + 'Polygon'):
                o[art].append([ring(r) for r in p.iter(G + 'LinearRing')])
    return o


def kachel(fn):
    out = []
    root = etree.parse(fn, etree.XMLParser(huge_tree=True)).getroot()
    for b in root.iter(B + 'Building'):
        i = b.get(G + 'id'); f = b.findtext(B + 'function'); nm = b.findtext(G + 'name')
        teile = list(b.iter(B + 'BuildingPart'))
        for o in ([teil(b, i, f, nm)] if not teile else []) + [teil(p, i, f, nm) for p in teile]:
            if not o['boden'] and not o['dachfl']: continue
            a = np.vstack([r for q_ in (o['boden'] or o['dachfl']) for r in q_]); c = (a.min(0) + a.max(0)) / 2
            if RASTER['x0'] <= c[0] <= RASTER['x1'] and RASTER['z0'] <= c[2] <= RASTER['z1']:
                o['kachel'] = os.path.basename(fn); out.append(o)
    return out


if __name__ == '__main__':
    dateien = [f for e in range(344, 347) for n in range(5704, 5707) for f in glob.glob(ROH + f'/LoD2_32_{e}_{n}_1_NW.gml')]
    assert len(dateien) == 9, dateien
    r = [o for f in dateien for o in kachel(f)]
    pickle.dump(r, open('lod2.pkl', 'wb'))
    print(len(r), 'Teile in', len({o['elter'] for o in r}), 'Gebaeuden;', sum(len(o['wand']) for o in r), 'Waende', sum(len(o['dachfl']) for o in r), 'Dachflaechen')
    from collections import Counter
    print('Kacheln', Counter(o['kachel'] for o in r)); print('Dachformen', Counter(o['dach'] for o in r)); print('Funktionen', Counter(o['func'] for o in r).most_common(40))
    hoch = sorted(r, key=lambda o: -max([p[0][:, 1].max() for p in o['dachfl'] + o['wand']] or [0]))[:25]
    for o in hoch:
        a = np.vstack([p[0] for p in o['dachfl'] + o['wand']]); c = a.mean(0)
        print('  hoch', o['id'], o['func'], o['dach'], 'x', round(c[0], 1), 'z', round(c[2], 1), 'y', round(a[:, 1].min(), 1), '..', round(a[:, 1].max(), 1))
