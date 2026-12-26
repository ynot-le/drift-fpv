# Höhen laden und rastern: DOM1 (Laser, Befliegung 2025) und bDOM (aus dem Bildflug 2026), dazu das Geländemodell DGM1 aus laden.py.
# Quelle Geoportal Berlin, https://gdi.berlin.de/data/dom/atom/ und https://gdi.berlin.de/data/bdom/atom/, Lizenz dl-de/zero-2-0.
# Läuft auf dem mini in ~/drift-berlin: .venv/bin/python tools/05_hoehen.py [ziel.npz]. Was schon in roh/ liegt, wird nicht neu geladen.
# Ergebnis hoehen.npz: dom, bdom, dgm mit 4000 x 4000 Werten zu 1 m, EPSG:25833, Zeile 0 = Nordrand 5822000, Spalte 0 = Ostwert 390000
import os, sys, zipfile, urllib.request, numpy as np
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
KACHELN = [f'{e}_{n}' for e in (390, 392) for n in (5818, 5820)]
LADEN = [(f'https://gdi.berlin.de/data/dom/atom/DOM1_{k}.zip', f'roh/dom/DOM1_{k}.zip') for k in KACHELN] + [(f'https://gdi.berlin.de/data/bdom/atom/{k}.zip', f'roh/bdom/bDOM_{k}.zip') for k in KACHELN]
def hol(a):
    u, f = a
    if os.path.exists(f): return f + ' da'
    os.makedirs(os.path.dirname(f), exist_ok=True); d = urllib.request.urlopen(u, timeout=180).read(); open(f + '.t', 'wb').write(d); os.rename(f + '.t', f); return f'{f} {len(d)}'
def lies(f):
    with zipfile.ZipFile(f) as z: t = z.read(next(q for q in z.namelist() if q.endswith('.xyz'))).decode('ascii', 'ignore')
    return np.array((t.replace(',', '.') if ',' in t[:200] else t).split(), np.float64).reshape(-1, 3)
if __name__ == '__main__':
    with ThreadPoolExecutor(4) as p:
        for q in p.map(hol, LADEN): print(q, flush=True)
    M = {k: np.full((4000, 4000), np.nan, np.float32) for k in ('dom', 'bdom', 'dgm')}; F = [(f'roh/{k}/{n}_{t}.zip', k) for k, n in (('dom', 'DOM1'), ('bdom', 'bDOM')) for t in KACHELN] + [(f'roh/DGM1_{t}.zip', 'dgm') for t in KACHELN]
    with ProcessPoolExecutor(4) as p:
        for (f, k), a in zip(F, p.map(lies, [f for f, _ in F])):
            c, r = np.floor(a[:, 0] - 390000).astype(int), np.floor(5822000 - a[:, 1] - 1e-6).astype(int); ok = (c >= 0) & (c < 4000) & (r >= 0) & (r < 4000); M[k][r[ok], c[ok]] = a[ok, 2]; print(f, len(a), flush=True)
    for k, v in M.items(): print(k, 'ohne Wert', round(float(np.isnan(v).mean()), 5), 'Höhe 1/50/99 %', np.nanpercentile(v, [1, 50, 99]).round(1))
    np.savez(sys.argv[1] if len(sys.argv) > 1 else 'hoehen.npz', **M); print('FERTIG')
