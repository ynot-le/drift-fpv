# LoD2-Teile der Station in Spielkoordinaten ausgeben (x = E-380600, z = 5817750-N, y = NHN-30.6)
import zipfile, glob, os, json, sys
import numpy as np
from lxml import etree
ROH = os.path.expanduser('~/drift/teufelsberg/roh')
B = '{http://www.opengis.net/citygml/building/1.0}'; G = '{http://www.opengis.net/gml}'
ZIEL = set(sys.argv[1:]) or {'DEBE04YY50003TaW', 'DEBE04YY50003R0E', 'DEBE04YY500039hM'}
def spiel(p): return np.c_[p[:, 0] - 380600, p[:, 2] - 30.6, 5817750 - p[:, 1]]
aus = {}
for f in sorted(glob.glob(ROH + '/LoD2_*.zip')):
    with zipfile.ZipFile(f) as z:
        for q in z.namelist():
            if not q.endswith('.xml'): continue
            root = etree.fromstring(z.read(q), etree.XMLParser(huge_tree=True))
            for b in root.iter(B + 'Building'):
                bid = b.get(G + 'id')
                if bid not in ZIEL: continue
                teile = list(b.iter(B + 'BuildingPart')) or [b]
                for p in teile:
                    pid = p.get(G + 'id') or bid
                    fl = []
                    for s in p.iter():
                        t = etree.QName(s).localname
                        if t in ('RoofSurface', 'WallSurface', 'GroundSurface', 'ClosureSurface'):
                            for pl in s.iter(G + 'posList'):
                                pts = spiel(np.array(pl.text.split(), float).reshape(-1, 3))
                                fl.append({'art': t, 'pts': np.round(pts, 3).tolist()})
                    allp = np.vstack([np.array(x['pts']) for x in fl])
                    info = dict(gebaeude=bid, datei=os.path.basename(f), dach=p.findtext(B + 'roofType'),
                                h=p.findtext(B + 'measuredHeight'),
                                x=[round(allp[:, 0].min(), 2), round(allp[:, 0].max(), 2)],
                                y=[round(allp[:, 1].min(), 2), round(allp[:, 1].max(), 2)],
                                z=[round(allp[:, 2].min(), 2), round(allp[:, 2].max(), 2)],
                                n={k: sum(1 for x in fl if x['art'] == k) for k in ('RoofSurface', 'WallSurface', 'GroundSurface', 'ClosureSurface')},
                                flaechen=fl)
                    aus[pid] = info
                    print(pid[-8:], bid[-4:], info['datei'], 'Dach', info['dach'], 'h', info['h'], 'x', info['x'], 'y', info['y'], 'z', info['z'], info['n'])
json.dump(aus, open(os.path.expanduser('~/drift/teufelsberg/station/lod2_teile.json'), 'w'))
