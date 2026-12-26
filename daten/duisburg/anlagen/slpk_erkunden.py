# Weg A, Schritt 1: Ende der SLPK lesen, zentrales Verzeichnis, 3dSceneLayer.json und erste Knotenseite. Aufruf: python -I slpk_erkunden.py <cache>
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernzip import FernZip, verzeichnis_laden

URL = 'https://www.opengeodata.nrw.de/produkte/geobasis/lusat/akt/3dmesh/3dmesh/Mesh_1424T24_nw_2024.slpk'
z = FernZip(URL, sys.argv[1])
e = z.ende()
z.verz = verzeichnis_laden(z, e)
print('Einträge', len(z.verz))
arten = collections.Counter()
groessen = collections.Counter()
for n, (l, g, m) in z.verz.items():
    k = n.split('/')
    art = k[0] if len(k) < 3 else k[0] + '/*/' + '/'.join(k[2:3])
    if len(k) >= 4: art += '/' + k[3].split('.')[-2] if '.' in k[3] else ''
    arten[art] += 1; groessen[art] += g
for a, c in arten.most_common(30):
    print(f'  {a:50s} {c:8d} {groessen[a]/1e9:8.2f} GB')
print([n for n in z.verz if not n.startswith('nodes/') and not n.startswith('nodepages/')][:30])
for p in ['metadata.json', '3dSceneLayer.json.gz', 'nodepages/0.json.gz']:
    d = z.lesen(p)
    print('==', p, None if d is None else len(d))
    if d is not None:
        print(d.decode('utf-8', 'replace')[:5000])
ns = sorted(n for n in z.verz if n.startswith('nodes/0/'))
print(ns)
print('geholt', z.bytes_geholt)
