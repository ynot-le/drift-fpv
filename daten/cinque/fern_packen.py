# Packt die Fernsicht-GLBs (geschrieben mit daten/teufelsberg/fern_glb.py) kleiner fürs iPhone, ohne das Bild zu ändern:
# Lage int16 je Netz (Mitte und gleichmäßige Skala am Knoten, KHR_mesh_quantization; Normalen bleiben unverzerrt), Normalen int8, Farbe uint8,
# Ecken für Grafikcache und Abruf geordnet, alle Ströme mit EXT_meshopt_compression (Kodierung wie tools/tuerme/glb_bauen.py:
# Ecken Version 0, Indizes Version 1; three.js liest das mit MeshoptDecoder, src/berlin.js glbLaden). Rückweg wird je Strom geprüft.
# Mac mini: ~/drift/venv/bin/python -I fern_packen.py            (Schritt 5: aus/umland.glb, nah.glb, skyline.glb an Ort und Stelle)
#           ~/drift/venv/bin/python -I fern_packen.py <ein.glb> <aus.glb>
import sys, json, struct
import numpy as np
import meshoptimizer as mo

KOMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
ANZ = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def lesen(pfad):
    d = open(pfad, 'rb').read()
    marke, _, _ = struct.unpack_from('<III', d, 0); assert marke == 0x46546C67, 'kein GLB'
    jl, _ = struct.unpack_from('<II', d, 12); js = json.loads(d[20:20 + jl])
    bl, _ = struct.unpack_from('<II', d, 20 + jl)
    return js, d[28 + jl:28 + jl + bl]


def feld(js, b, i):
    a = js['accessors'][i]; v = js['bufferViews'][a['bufferView']]
    typ = np.dtype(KOMP[a['componentType']]); k = ANZ[a['type']]; n = a['count']
    schritt = v.get('byteStride', typ.itemsize * k)
    o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.array(np.ndarray((n, k), typ, buffer=b, offset=o, strides=(schritt, typ.itemsize)))


def packen(ein, aus):
    js, b = lesen(ein)
    assert not js.get('images'), 'Bilder im GLB: nicht vorgesehen'
    mo.encode_vertex_version(0); mo.encode_index_version(1)
    bin_ = bytearray(); bv = []; ac = []; ersatz = [0]

    def ausrichten():
        while len(bin_) % 4: bin_.append(0)

    def strom(roh, n, schritt, art, ziel):
        """roh = Bytes ungepackt (n Einträge à schritt). Gepackt in Puffer 0, Ersatzpuffer 1 ohne Daten (fallback)."""
        if art == 'ATTRIBUTES':
            enc = mo.encode_vertex_buffer(np.frombuffer(roh, np.uint8).reshape(n, schritt), n, schritt)
            gleich = mo.decode_vertex_buffer(n, schritt, enc).tobytes() == roh
        else:
            t = np.frombuffer(roh, '<u2' if schritt == 2 else '<u4')
            enc = mo.encode_index_buffer(t.astype(np.uint32), n, int(t.max()) + 1)
            z = mo.decode_index_buffer(n, 4, enc).astype(np.int64).reshape(-1, 3); r = t.astype(np.int64).reshape(-1, 3)

            def kanon(q):        # der Kodierer darf die Ecken eines Dreiecks drehen (Umlaufsinn bleibt)
                k = np.argmin(q, 1); j = np.arange(len(q))
                return np.stack([q[j, k], q[j, (k + 1) % 3], q[j, (k + 2) % 3]], 1)
            gleich = np.array_equal(kanon(z), kanon(r))
        if not gleich: raise SystemExit(f'meshopt: Rückweg weicht ab ({art}, Schritt {schritt}, {n})')
        ausrichten()
        ext = {'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(enc), 'byteStride': schritt, 'count': n, 'mode': art}
        bin_.extend(enc)
        ersatz[0] += -ersatz[0] % 4
        v = {'buffer': 1, 'byteOffset': ersatz[0], 'byteLength': len(roh), 'target': ziel, 'extensions': {'EXT_meshopt_compression': ext}}
        if art == 'ATTRIBUTES': v['byteStride'] = schritt
        ersatz[0] += len(roh); bv.append(v); return len(bv) - 1

    def acc(arr, comp, typ, schritt, art='ATTRIBUTES', norm=False, mm=None):
        n = len(arr) if art == 'ATTRIBUTES' else arr.size
        o = {'bufferView': strom(np.ascontiguousarray(arr).tobytes(), n, schritt, art, 34962 if art == 'ATTRIBUTES' else 34963),
             'componentType': comp, 'count': n, 'type': typ}
        if norm: o['normalized'] = True
        if mm is not None: o['min'], o['max'] = mm
        ac.append(o); return len(ac) - 1

    meshes = []; nodes = []; fehler = 0.0; stat = {'netze': 0, 'ecken': 0, 'dreiecke': 0}
    for nd in js['nodes']:
        me = js['meshes'][nd['mesh']]; assert len(me['primitives']) == 1
        pr = me['primitives'][0]; at = pr['attributes']
        p = feld(js, b, at['POSITION']).astype(np.float64)
        nrm = feld(js, b, at['NORMAL']).astype(np.int8)
        col = feld(js, b, at['COLOR_0']).astype(np.uint8) if 'COLOR_0' in at else None
        assert set(at) <= {'POSITION', 'NORMAL', 'COLOR_0'}, at
        idx = feld(js, b, pr['indices']).astype(np.uint32).ravel(); nv = len(p)
        # Ordnung: Grafikcache, dann Abruf (Ecken in Reihenfolge der ersten Nutzung)
        cache = np.empty_like(idx); mo.optimize_vertex_cache(cache, idx, len(idx), nv)
        remap = np.empty(nv, np.uint32); neu = mo.optimize_vertex_fetch_remap(remap, cache, len(cache), nv)
        ok = remap != 0xFFFFFFFF
        def umordnen(a):
            z = np.zeros((neu,) + a.shape[1:], a.dtype); z[remap[ok]] = a[ok]; return z
        p, nrm = umordnen(p), umordnen(nrm); col = umordnen(col) if col is not None else None
        idx2 = remap[cache]
        # Lage int16: Mitte + gleichmäßige Skala
        mitte = (p.min(0) + p.max(0)) / 2; skala = float(np.abs(p - mitte).max()) / 32767.0
        q = np.round((p - mitte) / skala).astype(np.int16)
        fehler = max(fehler, float(np.abs(q * skala + mitte - p).max()))
        pq = np.zeros((neu, 4), '<i2'); pq[:, :3] = q
        nq = np.zeros((neu, 4), np.int8); nq[:, :3] = nrm[:, :3]
        a2 = {'POSITION': acc(pq, 5122, 'VEC3', 8, mm=(q.min(0).astype(int).tolist(), q.max(0).astype(int).tolist())),
              'NORMAL': acc(nq, 5120, 'VEC3', 4, norm=True)}
        if col is not None:
            c4 = col if col.shape[1] == 4 else np.concatenate([col, np.full((neu, 1), 255, np.uint8)], 1)
            a2['COLOR_0'] = acc(c4.astype(np.uint8), 5121, 'VEC4', 4, norm=True)
        kurz = neu <= 65535
        ix = acc(idx2.astype('<u2' if kurz else '<u4'), 5123 if kurz else 5125, 'SCALAR', 2 if kurz else 4, art='TRIANGLES')
        meshes.append({'name': me['name'], 'primitives': [{'attributes': a2, 'indices': ix, 'mode': 4, 'material': pr['material']}]})
        n2 = {k: v for k, v in nd.items() if k not in ('mesh', 'translation', 'scale', 'rotation', 'matrix')}
        assert not any(k in nd for k in ('translation', 'scale', 'rotation', 'matrix')), 'Knoten mit eigener Lage: nicht vorgesehen'
        n2.update(mesh=len(meshes) - 1, translation=[float(v) for v in mitte], scale=[skala] * 3); nodes.append(n2)
        stat['netze'] += 1; stat['ecken'] += int(neu); stat['dreiecke'] += len(idx2) // 3
    ext = ['KHR_mesh_quantization', 'EXT_meshopt_compression']
    g = {'asset': {'version': '2.0', 'generator': 'drift fern_packen.py'}, 'extensionsUsed': ext, 'extensionsRequired': ext,
         'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes, 'materials': js['materials'],
         'accessors': ac, 'bufferViews': bv}
    if 'extras' in js: g['extras'] = js['extras']
    ausrichten()
    g['buffers'] = [{'byteLength': len(bin_)}, {'byteLength': ersatz[0] + (-ersatz[0] % 4), 'extensions': {'EXT_meshopt_compression': {'fallback': True}}}]
    j = json.dumps(g, separators=(',', ':'), ensure_ascii=False).encode(); j += b' ' * (-len(j) % 4)
    with open(aus, 'wb') as o:
        o.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(bin_)))
        o.write(struct.pack('<II', len(j), 0x4E4F534A)); o.write(j)
        o.write(struct.pack('<II', len(bin_), 0x004E4942)); o.write(bytes(bin_))
    stat['rundung_lage_max_m'] = round(fehler, 4); stat['bytes'] = 28 + len(j) + len(bin_)
    return stat


def gepackt(pfad):
    js, _ = lesen(pfad); return 'EXT_meshopt_compression' in js.get('extensionsUsed', [])


if __name__ == '__main__':
    if len(sys.argv) == 3: print(sys.argv[2], packen(sys.argv[1], sys.argv[2]), flush=True)
    else:
        # Schritt 5 der Fernsicht: aus/umland.glb, nah.glb, skyline.glb an Ort und Stelle packen, die ungepackte Fassung bleibt in zwischen/
        import os, shutil
        FW = os.path.expanduser('~/drift/roh/cinque/fern/')
        for n in ('umland', 'nah', 'skyline'):
            ein = FW + f'aus/{n}.glb'
            if gepackt(ein): print(n, 'schon gepackt'); continue
            roh = FW + f'zwischen/{n}_ungepackt.glb'; shutil.copyfile(ein, roh)
            print(n, packen(roh, ein + '.neu'), flush=True); os.replace(ein + '.neu', ein)
