# Rahmen: hohe Bauten (DOM1 - DGM1 > 30 m, oertliche Maxima) im fliegbaren Rechteck; Grundlage fuer Decke und Naeherungslagen in RAHMEN.json.
# Aufruf auf dem mini: ~/drift/venv/bin/python -I rahmen_hoch.py
import numpy as np, rasterio, glob, os, sys
from rasterio.merge import merge
from scipy import ndimage as nd
R = os.path.expanduser('~/drift/roh/duisburg/')
E0, N0 = 345860, 5705560
def mos(p, e0, e1, n0, n1):
    fs = [rasterio.open(f) for f in sorted(glob.glob(R + p + '/*.tif'))]
    a, t = merge(fs, bounds=(e0, n0, e1, n1), nodata=-9999)
    a = a[0].astype(np.float64); a[a == -9999] = np.nan; return a, t
e0, e1, n0, n1 = E0 - 1000, E0 + 1000, N0 - 1000, N0 + 1000
dgm, t = mos('dgm1', e0, e1, n0, n1); dom, _ = mos('dom1', e0, e1, n0, n1)
print('shape', dgm.shape, t)
print('DGM min/p1/median/p99/max', np.nanpercentile(dgm, [0, 1, 50, 99, 100]).round(2))
print('DOM max', np.nanmax(dom), 'NaN dgm', int(np.isnan(dgm).sum()), 'NaN dom', int(np.isnan(dom).sum()))
nd_ = dom - dgm
mx = nd.maximum_filter(np.nan_to_num(nd_), size=15)
pk = (np.nan_to_num(nd_) == mx) & (np.nan_to_num(nd_) > 30)
lab, n = nd.label(pk)
rows = []
for s in nd.find_objects(lab):
    r = (s[0].start + s[0].stop) // 2; c = (s[1].start + s[1].stop) // 2
    E = t.c + c + .5; N = t.f - r - .5
    rows.append((nd_[r, c], E, N, dom[r, c], dgm[r, c]))
rows.sort(reverse=True)
for h, E, N, o, g in rows[:60]:
    print('nDOM %.1f  E %.1f N %.1f  x %.1f z %.1f  DOM %.2f DGM %.2f' % (h, E, N, E - E0, N0 - N, o, g))
