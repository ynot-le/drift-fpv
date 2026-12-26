# Weg A, Schritt 2: alle Knotenseiten in großen Stücken holen und die Knoten im Park auswählen.
# Aufruf: python -I slpk_knoten.py <cache> <E0> <N0> <E1> <N1>
import gzip, json, os, pickle, struct, sys, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernzip import FernZip, verzeichnis_laden

URL = 'https://www.opengeodata.nrw.de/produkte/geobasis/lusat/akt/3dmesh/3dmesh/Mesh_1424T24_nw_2024.slpk'
cache = sys.argv[1]
E0, N0, E1, N1 = map(float, sys.argv[2:6])
z = FernZip(URL, cache)
e = z.ende()
z.verz = verzeichnis_laden(z, e)


def stuecke_holen(namen, ziel_pkl, max_luecke=65536, max_stueck=16 << 20):
    if os.path.exists(ziel_pkl):
        return pickle.load(open(ziel_pkl, 'rb'))
    lst = sorted((z.verz[n][0], z.verz[n][1], n) for n in namen)
    gruppen, g = [], []
    for l, gr, n in lst:
        if g and (l - (g[-1][0] + g[-1][1] + 600) > max_luecke or l + gr - g[0][0] > max_stueck):
            gruppen.append(g); g = []
        g.append((l, gr, n))
    if g: gruppen.append(g)
    aus = {}
    for k, g in enumerate(gruppen):
        a = g[0][0]; b = g[-1][0] + g[-1][1] + 1024
        d = z.range(a, b)
        for l, gr, n in g:
            o = l - a
            nl, xl = struct.unpack('<HH', d[o + 26:o + 30])
            s = o + 30 + nl + xl
            aus[n] = d[s:s + gr]
        if k % 20 == 0:
            print('  Stück', k, '/', len(gruppen), z.bytes_geholt / 1e6, 'MB', flush=True)
    pickle.dump(aus, open(ziel_pkl, 'wb'))
    return aus


seiten = [n for n in z.verz if n.startswith('nodepages/')]
roh = stuecke_holen(seiten, os.path.join(cache, 'nodepages.pkl'))
knoten = {}
for n, d in roh.items():
    for k in json.loads(gzip.decompress(d))['nodes']:
        knoten[k['index']] = k
print('Knoten', len(knoten))
# Tiefe je Knoten
tiefe = {0: 0}
reihe = [0]
while reihe:
    i = reihe.pop()
    for c in knoten[i].get('children', []):
        tiefe[c] = tiefe[i] + 1; reihe.append(c)
im = []
for i, k in knoten.items():
    c = k['obb']['center']; h = k['obb']['halfSize']
    r = (h[0] ** 2 + h[1] ** 2 + h[2] ** 2) ** .5
    if c[0] + r > E0 and c[0] - r < E1 and c[1] + r > N0 and c[1] - r < N1 and 'mesh' in k:
        im.append(i)
blatt = [i for i in im if not knoten[i].get('children')]
print('im Gebiet', len(im), 'davon Blätter', len(blatt))
zt = collections.Counter(tiefe.get(i, -1) for i in im)
print('Tiefen im Gebiet', sorted(zt.items()))
zb = collections.Counter(tiefe.get(i, -1) for i in blatt)
print('Tiefen der Blätter', sorted(zb.items()))
# Größen der Blätter
def gr(i, art):
    m = knoten[i]['mesh']
    r = m['geometry']['resource'] if art != 't' else m['material']['resource']
    p = {'g0': f'nodes/{r}/geometries/0.bin.gz', 'g1': f'nodes/{r}/geometries/1.bin.gz', 't': f'nodes/{r}/textures/0.jpg'}[art]
    return z.verz.get(p, (0, 0, 0))[1]
for art in ['g0', 'g1', 't']:
    print(art, 'Blätter', sum(gr(i, art) for i in blatt) / 1e6, 'MB')
vc = [knoten[i]['mesh']['geometry']['vertexCount'] for i in blatt]
print('Ecken Blätter', sum(vc), 'Dreiecke', sum(vc) // 3)
tx = collections.Counter(knoten[i]['mesh']['material'].get('texelCountHint') for i in blatt)
print('Texel', tx.most_common(8))
# lodThreshold der Blätter
lt = [knoten[i].get('lodThreshold', 0) for i in blatt]
print('lodThreshold Blätter min/median/max', min(lt), sorted(lt)[len(lt) // 2], max(lt))
hs = np.array([knoten[i]['obb']['halfSize'] for i in blatt])
print('halfSize median', np.median(hs, axis=0))
json.dump({'blatt': blatt, 'im': im, 'knoten': {i: knoten[i] for i in im}, 'tiefe': {i: tiefe.get(i, -1) for i in im}}, open(os.path.join(cache, 'auswahl.json'), 'w'))
print('geholt', z.bytes_geholt / 1e6, 'MB')
