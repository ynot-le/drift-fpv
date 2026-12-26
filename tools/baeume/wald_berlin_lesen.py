# Liest ahorn_nah/_mittel und linde_nah/_mittel aus Berlins assets/baeume/baeume.glb (nur lesen, die Datei bleibt unveraendert), damit der
# Impostor-Atlas des Waldsatzes alle sieben Arten der Teufelsberg-Karte in der Reihenfolge von baeume.json enthaelt.
# Aufruf (Mac mini, venv): python wald_berlin_lesen.py <pfad zu baeume.glb>  -> ~/drift/teufelsberg/wald/modell/{netze_berlin.npz, atlas_berlin.png}
import sys, os, json, struct, io, hashlib
import numpy as np
from PIL import Image
B = os.path.expanduser('~/drift/teufelsberg/wald/modell'); os.makedirs(B, exist_ok=True)
pfad = sys.argv[1]; d = open(pfad, 'rb').read(); print('sha256', hashlib.sha256(d).hexdigest())
n = struct.unpack('<I', d[12:16])[0]; g = json.loads(d[20:20 + n]); binr = d[28 + n:]
TYP = {5126: ('<f4', 4), 5120: ('i1', 1), 5121: ('u1', 1), 5123: ('<u2', 2), 5125: ('<u4', 4)}; ANZ = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def lies(i):
    a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; dt, gr = TYP[a['componentType']]; k = ANZ[a['type']]
    st = v.get('byteStride', gr * k); off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    roh = np.frombuffer(binr, np.uint8, count=st * (a['count'] - 1) + gr * k, offset=off)
    out = np.lib.stride_tricks.as_strided(roh, (a['count'], gr * k), (st, 1)).copy().view(dt).reshape(a['count'], k).astype(np.float32)
    if a.get('normalized'): out /= {5120: 127., 5121: 255.}[a['componentType']]
    return out
M = {}
for m in g['meshes']:
    if m['name'] not in ('ahorn_nah', 'linde_nah', 'ahorn_mittel', 'linde_mittel'): continue
    pr = m['primitives'][0]; at = pr['attributes']
    M[m['name']] = [lies(at['POSITION']), lies(at['NORMAL']), lies(at['TEXCOORD_0']), lies(at['COLOR_0'])[:, :3], lies(pr['indices']).astype(np.int64).reshape(-1, 3)]
    print(m['name'], {k: v.shape for k, v in zip('pnucf', M[m['name']])})
np.savez(B + '/netze_berlin.npz', **{f'{k}__{i}': x for k, v in M.items() for i, x in enumerate(v)})
im = g['images'][0]; v = g['bufferViews'][im['bufferView']]
Image.open(io.BytesIO(binr[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGBA').save(B + '/atlas_berlin.png')
print('ok', im['mimeType'])
