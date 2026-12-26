import json, struct, sys
import numpy as np
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
for p in sys.argv[1:]:
    d = open(p, 'rb').read()
    assert d[:4] == b'glTF'
    n = struct.unpack('<I', d[12:16])[0]; j = json.loads(d[20:20 + n])
    bo = 20 + n; bl = struct.unpack('<I', d[bo:bo + 4])[0]; binb = d[bo + 8:bo + 8 + bl]
    print(p.split('/')[-1], 'ext', j.get('extensionsUsed'), j.get('extensionsRequired'), 'buffer', j['buffers'][0]['byteLength'], len(binb))
    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        cnt = a['count'] * NC[a['type']]
        arr = np.frombuffer(binb, CT[a['componentType']], cnt, off)
        assert off + arr.nbytes <= bv.get('byteOffset', 0) + bv['byteLength'], 'bv ueberlauf'
        return a, arr.reshape(a['count'], NC[a['type']])
    for m in j['meshes']:
        for pr in m['primitives']:
            a, pos = acc(pr['attributes']['POSITION'])
            assert 'min' in a and 'max' in a
            assert np.allclose(pos.min(0), a['min'], atol=1e-3) and np.allclose(pos.max(0), a['max'], atol=1e-3), 'min/max'
            ai, idx = acc(pr['indices'])
            assert idx.max() < len(pos), 'index'
            info = [m['name'], len(pos), ai['count'] // 3]
            for k_, v in pr['attributes'].items():
                aa, arr = acc(v)
                assert aa['count'] == len(pos), k_
                if k_ == 'NORMAL':
                    assert aa.get('normalized') and aa['componentType'] == 5120
                if k_ == 'TEXCOORD_0':
                    info.append(f'uv {arr.min():.3f}..{arr.max():.3f}')
                if k_ == 'COLOR_0':
                    info.append(f'col {aa["componentType"]} norm {aa.get("normalized")}')
            assert np.isfinite(pos).all()
            mat = j['materials'][pr['material']] if 'material' in pr else None
            info.append(mat['name'] if mat else '-'); info.append(json.dumps(mat.get('extras')) if mat else '')
            print('  ', info)
