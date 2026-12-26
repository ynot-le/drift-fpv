# Weg A, Schritt 3: Geometrie (0.bin.gz, unkomprimiert) und Textur der gewählten Blattknoten holen und als npz + jpg ablegen.
# Aufruf: python -I slpk_holen.py <cache> <ziel> <E> <N> <radius>   (Blätter, deren OBB-Mitte im Kreis liegt; radius 0 = alle aus auswahl.json)
import gzip, json, os, struct, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fernzip import FernZip, verzeichnis_laden

URL = 'https://www.opengeodata.nrw.de/produkte/geobasis/lusat/akt/3dmesh/3dmesh/Mesh_1424T24_nw_2024.slpk'
cache, ziel = sys.argv[1], sys.argv[2]
E, N, R = map(float, sys.argv[3:6])
os.makedirs(ziel, exist_ok=True)
z = FernZip(URL, cache)
e = z.ende()
z.verz = verzeichnis_laden(z, e)
aw = json.load(open(os.path.join(cache, 'auswahl.json')))
kn = {int(k): v for k, v in aw['knoten'].items()}
wahl = [i for i in aw['blatt'] if R <= 0 or ((kn[i]['obb']['center'][0] - E) ** 2 + (kn[i]['obb']['center'][1] - N) ** 2) ** .5 < R]
print('Blätter', len(wahl), flush=True)


def eins(i):
    k = kn[i]
    p = os.path.join(ziel, f'{i}.npz')
    if os.path.exists(p):
        return 0
    m = k['mesh']
    rg, rt = m['geometry']['resource'], m['material']['resource']
    n0 = f'nodes/{rg}/geometries/0.bin.gz'
    l, g, _ = z.verz[n0]
    _, d = z.datei_bei(l, g)
    d = gzip.decompress(d)
    vc, fc = struct.unpack('<II', d[:8])
    o = 8
    pos = np.frombuffer(d, '<f4', vc * 3, o).reshape(-1, 3); o += vc * 12
    uv = np.frombuffer(d, '<f4', vc * 2, o).reshape(-1, 2); o += vc * 8
    nt = f'nodes/{rt}/textures/0.jpg'
    l, g, _ = z.verz[nt]
    _, t = z.datei_bei(l, g)
    open(os.path.join(ziel, f'{i}.jpg'), 'wb').write(t)
    c = np.array(k['obb']['center'])
    np.savez(p, pos=pos.astype(np.float32), uv=uv.astype(np.float32), mitte=c, obb_halb=np.array(k['obb']['halfSize']), obb_q=np.array(k['obb']['quaternion']), fc=fc)
    return len(d) + len(t)


with ThreadPoolExecutor(8) as ex:
    s = 0
    for j, r in enumerate(ex.map(eins, wahl)):
        s += r
        if j % 50 == 0:
            print(' ', j, '/', len(wahl), round(s / 1e6, 1), 'MB', flush=True)
print('fertig', round(z.bytes_geholt / 1e6, 1), 'MB geholt')
# Probe: Wertebereich der Lagen gegen OBB
i = wahl[0]
q = np.load(os.path.join(ziel, f'{i}.npz'))
print('Probe', i, 'pos min', q['pos'].min(0), 'max', q['pos'].max(0), 'obb halb', q['obb_halb'], 'mitte', q['mitte'])
