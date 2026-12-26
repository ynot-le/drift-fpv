# Daten fuer die 3D-Kontrollansicht (gebaeude_ansicht.py in Blender): Gelaendeausschnitt aus boden/hoehe.bin (1 m)
# und das Luftbild (TrueDOP 2025, 20 cm) desselben Ausschnitts. Aufruf auf dem mini in ~/drift/teufelsberg/gebaeude:
# ~/drift/venv/bin/python gebaeude_ansicht_daten.py <ziel> x0 x1 z0 z1 [px_je_m]
import sys, os, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gebaeude_kontrolle import luftbild
ziel = sys.argv[1]; x0, x1, z0, z1 = map(float, sys.argv[2:6]); px = float(sys.argv[6]) if len(sys.argv) > 6 else 4
b = open(os.path.expanduser('~/drift/teufelsberg/boden/hoehe.bin'), 'rb').read(); assert b[:4] == b'HOEH'
bw, bh = struct.unpack_from('<II', b, 4); gx0, gz0, s, v, k = struct.unpack_from('<5f', b, 12)
GY = (np.cumsum(np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64), axis=0) % 65536) * np.float64(np.float32(k)) + v
i0, i1 = int((x0 - gx0) / s), int((x1 - gx0) / s) + 1; j0, j1 = int((z0 - gz0) / s), int((z1 - gz0) / s) + 1
np.savez(ziel + '/gelaende.npz', y=GY[j0:j1, i0:i1].astype('f4'), x0=gx0 + i0 * s, z0=gz0 + j0 * s, s=s)
luftbild(x0, x1, z0, z1, px).save(ziel + '/luftbild.jpg', quality=90)
print('Gelaende', GY[j0:j1, i0:i1].shape, 'Luftbild', int((x1 - x0) * px), int((z1 - z0) * px))
