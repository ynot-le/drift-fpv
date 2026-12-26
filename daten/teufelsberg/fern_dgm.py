# Fernsicht Teufelsberg, Schritt 1b: DGM1 (Geländeoberfläche ohne Bäume und Häuser) für das Umland laden.
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_dgm.py
# Quelle: Geoportal Berlin, ATKIS DGM1 (1 m, Blattschnitt 2 km, dl-de/zero-2-0), https://gdi.berlin.de/data/dgm1/atom/
# Gleiche 42 Kacheln wie das DOM (fern_laden.dom_kacheln, alles bis 6 km um die Kartenmitte). Jede Kachel wird gleich
# nach dem Laden auf 2 m verdichtet (Mittel je 2 x 2) und als roh/dgm/dgm2_<E>_<N>.npz abgelegt; das Text-XYZ bleibt nicht liegen.
import os, sys, zipfile, concurrent.futures as cf
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fern_laden import hol, dom_kacheln, G, R, ALT

os.makedirs(R + 'dgm', exist_ok=True)

def verdichten(e, n):
    ziel = R + f'dgm/dgm2_{e}_{n}.npz'
    if os.path.exists(ziel): return ziel + ' da'
    q = ALT + f'DGM1_{e}_{n}.zip'
    if not os.path.exists(q): q = R + f'dgm/DGM1_{e}_{n}.zip'
    if not os.path.exists(q): return f'FEHLT {q}'
    with zipfile.ZipFile(q) as z:
        nm = next(x for x in z.namelist() if x.endswith(('.xyz', '.txt')))
        t = z.read(nm)
    if b',' in t[:300]: t = t.replace(b',', b'.')
    a = np.fromstring(t, dtype=np.float64, sep=' '); del t
    a = a[: a.size // 3 * 3].reshape(-1, 3)
    g = np.full((2000, 2000), np.nan, np.float32)
    c = np.floor(a[:, 0] - e * 1000).astype(np.int32); r = np.floor(n * 1000 + 2000 - a[:, 1]).astype(np.int32)
    ok = (c >= 0) & (c < 2000) & (r >= 0) & (r < 2000); g[r[ok], c[ok]] = a[ok, 2]; del a
    with np.errstate(all='ignore'):
        mi = np.nanmean(g.reshape(1000, 2, 1000, 2), axis=(1, 3)).astype(np.float32)
    np.savez_compressed(ziel, mittel=mi, e=e, n=n)
    if q.startswith(R): os.remove(q)
    return f'{os.path.basename(ziel)} leer {float(np.isnan(mi).mean()):.3f}'

if __name__ == '__main__':
    k = dom_kacheln(); print('DGM1-Kacheln', len(k), flush=True)
    with cf.ThreadPoolExecutor(6) as p:
        J = [p.submit(hol, G + f'dgm1/atom/DGM1_{e}_{n}.zip', R + f'dgm/DGM1_{e}_{n}.zip') for e, n in k
             if not os.path.exists(ALT + f'DGM1_{e}_{n}.zip') and not os.path.exists(R + f'dgm/dgm2_{e}_{n}.npz')]
        for j in cf.as_completed(J): print(j.result(), flush=True)
    with cf.ProcessPoolExecutor(4) as p:
        for r in p.map(verdichten, *zip(*k)): print(r, flush=True)
    print('FERTIG', flush=True)
