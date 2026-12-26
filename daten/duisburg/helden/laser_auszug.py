# Heldenbauten Duisburg-Nord: Laserpunkte (3D-Messdaten NRW, LAZ) im Bereich der Helden ausschneiden und in Spielkoordinaten ablegen.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I laser_auszug.py <laser-ordner> <ziel.npz>
# Spiel: x = E − 345860, z = 5705560 − N, y = NHN − 26,8 (docs/VERTRAG-duisburg.md)
import sys, glob, os
import numpy as np, laspy

E0, N0, BEZUG = 345860.0, 5705560.0, 26.8
X0, X1, Z0, Z1 = -110.0, 260.0, -280.0, 110.0          # Bereich der Helden (Hochofen 5, Winderhitzer, Kamine, Gasometer, Rohrbrücken)
ordner, ziel = sys.argv[1], sys.argv[2]
teile = []
for datei in sorted(glob.glob(os.path.join(ordner, '*.laz'))):
    with laspy.open(datei) as f:
        h = f.header
        if h.maxs[0] < E0 + X0 or h.mins[0] > E0 + X1 or h.maxs[1] < N0 - Z1 or h.mins[1] > N0 - Z0:
            continue
        for p in f.chunk_iterator(2_000_000):
            x = np.asarray(p.x) - E0; z = N0 - np.asarray(p.y); y = np.asarray(p.z) - BEZUG
            m = (x >= X0) & (x <= X1) & (z >= Z0) & (z <= Z1)
            if m.any():
                teile.append(np.stack([x[m], y[m], z[m], np.asarray(p.classification)[m].astype(np.float64), np.asarray(p.intensity)[m].astype(np.float64), np.asarray(p.return_number)[m].astype(np.float64), np.asarray(p.number_of_returns)[m].astype(np.float64)], 1).astype(np.float32))
    print(datei, sum(len(t) for t in teile), flush=True)
a = np.concatenate(teile)
np.savez_compressed(ziel, p=a)
kl, n = np.unique(a[:, 3].astype(int), return_counts=True)
print('Punkte', len(a), 'Klassen', dict(zip(kl.tolist(), n.tolist())))
