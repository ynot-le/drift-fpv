# Erste Erkundung des Scans: Teile (zusammenhängende Netze), Größen, Höhenverteilung, Kanten.
import sys, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
d = np.load(sys.argv[1])
v, fv = d['v'], d['fv']
n = len(v)
kanten = np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]])
g = coo_matrix((np.ones(len(kanten)), (kanten[:, 0], kanten[:, 1])), shape=(n, n))
k, lab = connected_components(g, directed=False)
print('Teile', k)
gross = np.bincount(lab)
reihen = np.argsort(-gross)
for i in reihen[:15]:
    m = lab == i
    print(i, gross[i], 'min', v[m].min(0).round(1), 'max', v[m].max(0).round(1))
# Kantenlängen
e = np.linalg.norm(v[fv[:, 1]] - v[fv[:, 0]], axis=1)
print('Kantenlänge Median', np.median(e).round(3), 'p5', np.percentile(e, 5).round(3), 'p95', np.percentile(e, 95).round(3))
# Höhenhistogramm (3. Achse)
h, b = np.histogram(v[:, 2], bins=30)
for hh, bb in zip(h, b): print(round(bb, 1), hh)
# Offene Kanten (Rand)
kk = np.sort(kanten, axis=1)
u, c = np.unique(kk, axis=0, return_counts=True)
print('Randkanten', (c == 1).sum(), 'mehrfach', (c > 2).sum())
