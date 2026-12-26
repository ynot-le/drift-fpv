# Liest den Sketchfab-Scan „Cinque Torri (Five Towers)“ (Amerigo Corradetti, CC BY 4.0) und legt ihn als npz ab.
# Aufruf: python -I scan_lesen.py <LARGO_LR.obj> <ziel.npz>
# OBJ: nur v, vt, f (v/vt), ein Material LARGO_LR. Wir lesen selbst (schneller als trimesh, behält die UV-Indizes).
import sys, numpy as np, time
t0 = time.time()
quelle, ziel = sys.argv[1], sys.argv[2]
v, vt, fv, ft = [], [], [], []
with open(quelle, 'r') as f:
    for z in f:
        if z.startswith('v '):
            v.append(z[2:].split())
        elif z.startswith('vt '):
            vt.append(z[3:].split()[:2])
        elif z.startswith('f '):
            teile = z[2:].split()
            if len(teile) != 3:
                raise SystemExit('kein Dreieck: ' + z)
            a = [t.split('/') for t in teile]
            fv.append([a[0][0], a[1][0], a[2][0]])
            ft.append([a[0][1], a[1][1], a[2][1]])
v = np.array(v, dtype=np.float64)
vt = np.array(vt, dtype=np.float64)
fv = np.array(fv, dtype=np.int64) - 1
ft = np.array(ft, dtype=np.int64) - 1
np.savez(ziel, v=v, vt=vt, fv=fv, ft=ft)
print('Ecken', len(v), 'UV', len(vt), 'Dreiecke', len(fv), 'in', round(time.time() - t0, 1), 's')
print('min', v.min(0), 'max', v.max(0))
print('UV min', vt.min(0), 'max', vt.max(0))
