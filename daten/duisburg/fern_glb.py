# Kleiner glTF-2.0-Schreiber (GLB) für die Fernsicht: Positionen Float32, Normalen Int8 (KHR_mesh_quantization),
# UV Float32 (Meter), Farbe UInt8 (normiert), Indizes UInt16/UInt32. Ein Node je Mesh, Name = Mesh-Name, extras frei.
import json, struct, numpy as np

def _normalen8(n):
    n = np.asarray(n, np.float32); l = np.linalg.norm(n, axis=1, keepdims=True); n = n / np.maximum(l, 1e-9)
    q = np.clip(np.round(n * 127), -127, 127).astype(np.int8)
    return np.concatenate([q, np.zeros((len(q), 1), np.int8)], 1)      # auf 4 Byte auffüllen (Ausrichtung)

def normalen(p, f):
    """Flächengewichtete Eckennormalen."""
    n = np.zeros_like(p, dtype=np.float64)
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]; fn = np.cross(b - a, c - a)
    for k in range(3): np.add.at(n, f[:, k], fn)
    return n.astype(np.float32)

def schreiben(pfad, teile, extras_datei=None, bilder=None):
    """teile: Liste von dict(name, p[N,3], f[M,3], n=None, uv=None, farbe=None (uint8 N,3|4), extras=None, material=None)
    bilder: {materialname: (png_bytes, extras)} -> eingebettetes Bild als baseColorTexture (Wiederholung in u und v, Mipmaps)"""
    bin_ = bytearray(); views = []; acc = []; meshes = []; nodes = []; mats = {}; bilder = bilder or {}
    def view(daten, ziel=None):
        while len(bin_) % 4: bin_.append(0)
        o = len(bin_); bin_.extend(daten); v = dict(buffer=0, byteOffset=o, byteLength=len(daten))
        if ziel: v['target'] = ziel
        views.append(v); return len(views) - 1
    def accessor(a, typ, comp, normiert=False, ziel=None, grenzen=False):
        a = np.ascontiguousarray(a); d = dict(bufferView=view(a.tobytes(), ziel), componentType=comp, count=int(a.shape[0]), type=typ)
        if normiert: d['normalized'] = True
        if grenzen: d['min'] = [float(x) for x in a.min(0)]; d['max'] = [float(x) for x in a.max(0)]
        acc.append(d); return len(acc) - 1
    for t in teile:
        p = np.asarray(t['p'], np.float32); f = np.asarray(t['f'], np.int64)
        if len(f) == 0: continue
        attr = dict(POSITION=accessor(p, 'VEC3', 5126, ziel=34962, grenzen=True))
        n = t.get('n')
        if n is None: n = normalen(p, f)
        q = _normalen8(n)
        # Int8-Normalen mit 4. Byte: als VEC3 mit byteStride 4 ablegen
        idx = view(q.tobytes(), 34962); views[idx]['byteStride'] = 4
        acc.append(dict(bufferView=idx, componentType=5120, count=len(q), type='VEC3', normalized=True)); attr['NORMAL'] = len(acc) - 1
        if t.get('uv') is not None: attr['TEXCOORD_0'] = accessor(np.asarray(t['uv'], np.float32), 'VEC2', 5126, ziel=34962)
        if t.get('farbe') is not None:
            c = np.asarray(t['farbe'], np.uint8)
            if c.shape[1] == 3: c = np.concatenate([c, np.full((len(c), 1), 255, np.uint8)], 1)
            attr['COLOR_0'] = accessor(c, 'VEC4', 5121, normiert=True, ziel=34962)
        ind = f.reshape(-1)
        ia = accessor(ind.astype(np.uint16) if len(p) < 65536 else ind.astype(np.uint32), 'SCALAR', 5123 if len(p) < 65536 else 5125, ziel=34963)
        prim = dict(attributes=attr, indices=ia, mode=4)
        mname = t.get('material', 'fern')
        if mname not in mats: mats[mname] = len(mats)
        prim['material'] = mats[mname]
        meshes.append(dict(name=t['name'], primitives=[prim]))
        nd = dict(name=t['name'], mesh=len(meshes) - 1)
        if t.get('extras'): nd['extras'] = t['extras']
        nodes.append(nd)
    materials = []; images = []; textures = []
    for k in mats:
        m = dict(name=k, pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=1))
        if k in bilder:
            png, ex = bilder[k]
            images.append(dict(bufferView=view(png), mimeType='image/png', name=k)); textures.append(dict(source=len(images) - 1, sampler=0, name=k))
            m['pbrMetallicRoughness']['baseColorTexture'] = dict(index=len(textures) - 1, texCoord=0)
            if ex: m['extras'] = ex
        materials.append(m)
    while len(bin_) % 4: bin_.append(0)
    g = dict(asset=dict(version='2.0', generator='drift fern_glb.py'), extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'],
             scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
             materials=materials, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(bin_))])
    if images: g.update(images=images, textures=textures, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)])
    if extras_datei: g['extras'] = extras_datei
    js = json.dumps(g, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    with open(pfad, 'wb') as o:
        o.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        o.write(struct.pack('<II', len(js), 0x4E4F534A)); o.write(js)
        o.write(struct.pack('<II', len(bin_), 0x004E4942)); o.write(bin_)
    return 12 + 8 + len(js) + 8 + len(bin_)
