# Fernsicht Teufelsberg, Schritt 1: Rohdaten laden (Mac mini, ~/drift/teufelsberg/fern).
# Quellen: Geoportal Berlin (dl-de/zero-2-0): DOM1 (Laser 11/12 2025), LoD2 (Stand 03/2026), TrueDOP Sommer 2025 per WMS.
# Aufruf: ~/drift/venv/bin/python -I fern_laden.py [dom|lod2|wms]   (ohne Angabe alles)
# DOM1 wird gleich nach dem Laden auf 2 m verdichtet (Maximum und Mittel je 2x2), das Text-XYZ bleibt nicht liegen.
import urllib.request, urllib.parse, zipfile, io, os, sys, json, math, time, concurrent.futures as cf
import numpy as np

W = os.path.expanduser('~/drift/teufelsberg/fern/'); R = W + 'roh/'; ALT = os.path.expanduser('~/drift/teufelsberg/roh/')
UA = {'User-Agent': 'drift-recherche/1.0'}; G = 'https://gdi.berlin.de/data/'
E0, N0 = 380600.0, 5817750.0           # Kartenmitte (x 0, z 0)
ET, NT = 380561.3, 5817885.5           # Radomturm (Bezug für Sektor der Skyline)
for d in ('dom', 'lod2', 'wms2', 'wms8'): os.makedirs(R + d, exist_ok=True)

def hol(u, f, versuche=4):
    if os.path.exists(f): return f + ' da'
    for v in range(versuche):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300); d = r.read()
            open(f + '.t', 'wb').write(d); os.rename(f + '.t', f); return f'{os.path.basename(f)} {len(d) >> 10} KB'
        except urllib.error.HTTPError as e:
            if e.code == 404: open(f + '.fehlt', 'w').write(u); return f'{os.path.basename(f)} 404'
            time.sleep(2 + 3 * v)
        except Exception: time.sleep(2 + 3 * v)
    return f'FEHLER {u}'

def abstand_rechteck(e0, n0, e1, n1, e, n):
    dx = max(e0 - e, 0, e - e1); dn = max(n0 - n, 0, n - n1); return math.hypot(dx, dn)

def dom_kacheln():
    k = []
    for e in range(372, 390, 2):
        for n in range(5808, 5826, 2):
            if abstand_rechteck(e * 1000, n * 1000, e * 1000 + 2000, n * 1000 + 2000, E0, N0) < 6050: k.append((e, n))
    return k

def im_sektor(e0, n0, e1, n1, rmin, rmax, a0, a1):
    # liegt irgendein Punkt des Rechtecks im Ringsektor um den Radomturm?
    for i in range(21):
        for j in range(21):
            e = e0 + (e1 - e0) * i / 20; n = n0 + (n1 - n0) * j / 20
            r = math.hypot(e - ET, n - NT); a = math.degrees(math.atan2(e - ET, n - NT)) % 360
            if rmin <= r <= rmax and a0 <= a <= a1: return True
    return False

def lod2_kacheln():
    k = set()
    for e in range(373, 397):
        for n in range(5805, 5832):
            if abstand_rechteck(e * 1000, n * 1000, e * 1000 + 1000, n * 1000 + 1000, E0, N0) < 6050: k.add((e, n))
            elif im_sektor(e * 1000, n * 1000, e * 1000 + 1000, n * 1000 + 1000, 5900, 15100, 38, 132): k.add((e, n))
    return sorted(k)

def dom_verdichten(e, n):
    """XYZ (1 m) -> 2-m-Gitter (Maximum, Mittel), Zeile 0 = Nordrand. Spart Platz und Zeit später."""
    ziel = R + f'dom/dom2_{e}_{n}.npz'
    if os.path.exists(ziel): return ziel + ' da'
    q = ALT + f'DOM1_{e}_{n}.zip'
    if not os.path.exists(q): q = R + f'dom/DOM1_{e}_{n}.zip'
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
    b = g.reshape(1000, 2, 1000, 2)
    with np.errstate(all='ignore'):
        mx = np.nanmax(b, axis=(1, 3)).astype(np.float32); mi = np.nanmean(b, axis=(1, 3)).astype(np.float32)
    np.savez_compressed(ziel, max=mx, mittel=mi, e=e, n=n)
    if q.startswith(R): os.remove(q)              # Rohtext nicht aufheben (Platz)
    return f'{os.path.basename(ziel)} leer {float(np.isnan(mx).mean()):.3f}'

def wms(stufe, e0, n0, e1, n1, px, f):
    u = ('https://gdi.berlin.de/services/wms/truedop_2025_sommer?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap'
         '&LAYERS=truedop_2025_sommer_rgb&STYLES=&CRS=EPSG:25833'
         f'&BBOX={e0:.1f},{n0:.1f},{e1:.1f},{n1:.1f}&WIDTH={px}&HEIGHT={px}&FORMAT=image/png&TRANSPARENT=TRUE')
    return hol(u, f)

if __name__ == '__main__':
    was = sys.argv[1:] or ['dom', 'lod2', 'wms']
    J = []
    with cf.ThreadPoolExecutor(6) as p:
        if 'dom' in was:
            dk = dom_kacheln(); print('DOM1-Kacheln', len(dk), flush=True)
            for e, n in dk:
                if not os.path.exists(ALT + f'DOM1_{e}_{n}.zip'): J.append(p.submit(hol, G + f'dom/atom/DOM1_{e}_{n}.zip', R + f'dom/DOM1_{e}_{n}.zip'))
        if 'lod2' in was:
            lk = lod2_kacheln(); print('LoD2-Kacheln', len(lk), flush=True)
            for e, n in lk: J.append(p.submit(hol, G + f'a_lod2/atom/LoD2_{e}_{n}.zip', R + f'lod2/LoD2_{e}_{n}.zip'))
        if 'wms' in was:
            # 2 m: x/z -4096..4096 in 2048-m-Teilbildern (1024 px) -> 4096 px; 8 m: x/z -20480..20480 in 8192-m-Teilbildern -> 5120 px
            for i in range(4):
                for j in range(4):
                    e0 = E0 - 4096 + 2048 * i; n1 = N0 + 4096 - 2048 * j
                    J.append(p.submit(wms, 2, e0, n1 - 2048, e0 + 2048, n1, 1024, R + f'wms2/t_{j}_{i}.png'))
            for i in range(5):
                for j in range(5):
                    e0 = E0 - 20480 + 8192 * i; n1 = N0 + 20480 - 8192 * j
                    J.append(p.submit(wms, 8, e0, n1 - 8192, e0 + 8192, n1, 1024, R + f'wms8/t_{j}_{i}.png'))
        for j in cf.as_completed(J): print(j.result(), flush=True)
    if 'dom' in was:
        with cf.ProcessPoolExecutor(4) as p:
            for r in p.map(dom_verdichten, *zip(*dom_kacheln())): print(r, flush=True)
    print('FERTIG', flush=True)
