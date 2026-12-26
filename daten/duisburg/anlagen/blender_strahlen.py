# Baustein Anlagen, Schritt 1b: Laserstrahlen gegen das Fotonetz. Wo ein Puls, der frei bis zum Boden kam, ein Dreieck des Netzes durchstößt,
# stand dort im Februar 2025 nichts: Vorhang unter einer Rohrbrücke, Laub, Füllung eines Gerüsts. Gespeichert wird jeder Durchstoß.
# Aufruf: Blender -b -P blender_strahlen.py -- <schnitt-ordner> <strahlen.npz> <ziel.npz> [max_laenge_m]
# Ergebnis: p (n,3) Durchstoßpunkt (Spiel), k (n,) Kachelnummer (Reihenfolge der sortierten npz), i (n,) Dreieck in der Kachel.
import sys, os, glob
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
quelle, strahlen, ziel = a[0], a[1], a[2]
L = float(a[3]) if len(a) > 3 else 45.0
dateien = [p for p in sorted(glob.glob(os.path.join(quelle, '*.npz')))]
V, start, kachel = [], [0], []
for p in dateien:
    T = np.load(p, allow_pickle=True)['tri'].astype(np.float64)
    V.append(T.reshape(-1, 3)); start.append(start[-1] + len(T))
V = np.concatenate(V)
n = len(V) // 3
baum = BVHTree.FromPolygons([tuple(v) for v in V], [(3 * f, 3 * f + 1, 3 * f + 2) for f in range(n)], all_triangles=True, epsilon=0.0)
start = np.array(start)
print('Dreiecke', n, flush=True)
q = np.load(strahlen); O = q['o'].astype(np.float64); D = q['d'].astype(np.float64)
P, F = [], []
for s in range(len(O)):
    d = Vector(D[s]); o = Vector(O[s]) + d * .05
    rest = L
    for _ in range(12):
        loc, nrm, idx, dist = baum.ray_cast(o, d, rest)
        if idx is None: break
        P.append(tuple(loc)); F.append(idx)
        o = loc + d * .01; rest -= dist + .01
        if rest <= 0: break
    if s % 1000000 == 0: print('Strahl', s, 'Durchstöße', len(P), flush=True)
P = np.array(P, np.float32).reshape(-1, 3); F = np.array(F, np.int64)
k = np.searchsorted(start, F, side='right') - 1
np.savez(ziel, p=P, k=k.astype(np.int32), i=(F - start[k]).astype(np.int32), dateien=np.array([os.path.basename(p) for p in dateien]))
print('Durchstöße', len(P))
