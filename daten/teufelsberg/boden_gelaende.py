# gelaende.json: Wasserflaechen der Karte (Teufelssee) mit Umriss aus ALKIS und Wasserspiegel.
# Umriss: ALKIS Berlin, tatsaechliche Nutzung AX_StehendesGewaesser (WFS https://gdi.berlin.de/services/wfs/alkis,
#   Ebene alkis:tatsaechlichenutzungflaechen, dl-de/zero-2-0), geladen nach roh_alkis/nutzung.json.
# Spiegel: Das DGM1 hat im See keine Messung (Laser trifft Wasser kaum), es ist dort zwischen den Ufern interpoliert
#   (NHN 30,80 bis 31,07, nicht eben). Das bDOM (Bildflug Maerz 2026) traegt den See als ebene Flaeche auf dem
#   Wasserspiegel. Genommen wird dieser ebene Wert, wenn er eben ist und nicht ueber dem tiefsten DGM1-Wert im See
#   liegt (so steht das Wasser nirgends ueber dem Ufer); sonst der 1-%-Wert des DGM1 im See.
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_gelaende.py
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import spiel, H0
from rasterio.features import rasterize
from affine import Affine
from scipy import ndimage as nd

NPZ = os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')
J = json.load(open('roh_alkis/nutzung.json'))
M = np.load(NPZ); EW, NN = int(M['EW']), int(M['NN'])
wasser = []
for f in J['features']:
    p = f['properties']
    if p['bezeich'] != 'AX_StehendesGewaesser': continue
    for poly in f['geometry']['coordinates']:
        ring = np.array(poly[0])
        x, _, z = spiel(ring[:, 0], ring[:, 1])
        if not (-1024 < x.mean() < 1024 and -1024 < z.mean() < 1024): continue
        m = rasterize([(dict(type='Polygon', coordinates=[[tuple(q) for q in ring]]), 1)], (4000, 4000),
                      transform=Affine(1, 0, EW, 0, -1, NN), fill=0, dtype='uint8').astype(bool)
        innen = nd.binary_erosion(m, iterations=4)
        dgm = M['dgm'][m]; bd = M['bdom'][innen]; bd = bd[~np.isnan(bd)]
        p1 = float(np.percentile(dgm, 1)); b25, b50, b75 = np.percentile(bd, [25, 50, 75])
        eben = b75 - b25 <= 0.02
        spiegel = float(b50) if eben and b50 <= p1 else p1
        y = round(spiegel - H0, 2)
        print('See', p['nam'] or '(ohne Namen)', 'Flaeche', int(m.sum()), 'm2', 'DGM1 im See p1/p50/max', np.percentile(dgm, [1, 50, 100]).round(2),
              'bDOM eben' if eben else 'bDOM uneben', round(float(b50), 2), '-> Spiegel NHN', round(spiegel, 2), 'y', y)
        if len(poly) > 1: print('  Inseln im Umriss werden nicht beruecksichtigt:', len(poly) - 1)
        if (x[0], z[0]) == (x[-1], z[-1]): x, z = x[:-1], z[:-1]
        wasser.append(dict(name='teufelssee', umriss=[[round(float(a), 2), round(float(b), 2)] for a, b in zip(x, z)], hoehe=y,
                           spiegel_nhn=round(spiegel, 2), dgm1_im_see_nhn=[round(p1, 2), round(float(np.median(dgm)), 2)]))
assert len(wasser) == 1, len(wasser)
out = dict(wasser=wasser, quelle='Umriss: ALKIS Berlin, tatsaechliche Nutzung AX_StehendesGewaesser (Geoportal Berlin, dl-de/zero-2-0), Stand Dez. 2026. '
           'Spiegel: ebene Wasserflaeche im bDOM (Bildflug Maerz 2026, Geoportal Berlin, dl-de/zero-2-0); das DGM1 (Laser 11/12 2025) ist im See nur interpoliert und liegt 0,15 bis 0,4 m hoeher.')
json.dump(out, open('gelaende.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('gelaende.json', len(wasser[0]['umriss']), 'Punkte, Spiegel y', wasser[0]['hoehe'])
