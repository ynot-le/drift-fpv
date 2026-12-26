# Blender: vereinfachte Fassungen der beiden Automodelle für größere Entfernung, angehängt an objekte.glb
# Blender -b -P tools/auto_fern.py -- assets/objekte/objekte.glb ziel.glb
import bpy, sys, json, struct, numpy as np
quelle, ziel = sys.argv[sys.argv.index('--') + 1:][:2]
roh = open(quelle, 'rb').read(); n = struct.unpack('<I', roh[12:16])[0]; j = json.loads(roh[20:20 + n]); bl = bytearray(roh[28 + n:][:j['buffers'][0]['byteLength']])
TY = {5126: np.float32, 5120: np.int8, 5123: np.uint16, 5125: np.uint32}; NK = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}
def lies(i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; t = np.dtype(TY[a['componentType']]); k = NK[a['type']]; s = v.get('byteStride') or t.itemsize * k; o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    d = np.frombuffer(bytes(bl[o:o + s * a['count']]).ljust(s * a['count'], b'\0'), np.uint8).reshape(a['count'], s)[:, :t.itemsize * k]; return np.frombuffer(d.tobytes(), t).reshape(a['count'], k)
def ablegen(a, typ, komp, norm=False, **z):
    while len(bl) % 4: bl.append(0)
    o = len(bl); s = None; b = a.tobytes()
    if typ == 'VEC3' and komp == 5120: a4 = np.zeros((len(a), 4), np.int8); a4[:, :3] = a; b = a4.tobytes(); s = 4
    bl.extend(b); j['bufferViews'].append({'buffer': 0, 'byteOffset': o, 'byteLength': len(b), **({'byteStride': s} if s else {})}); j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': komp, 'count': len(a), 'type': typ, **({'normalized': True} if norm else {}), **z}); return len(j['accessors']) - 1
for name, ratio in (('auto_kompakt', .17), ('auto_kombi', .17)):
    m = next(m for m in j['meshes'] if m['name'] == name); p = m['primitives'][0]; P, U, I = lies(p['attributes']['POSITION']), lies(p['attributes']['TEXCOORD_0']), lies(p['indices']).reshape(-1, 3)
    me = bpy.data.meshes.new(name); me.from_pydata(P.tolist(), [], I.tolist()); uv = me.uv_layers.new(name='uv'); 
    for l in me.loops: uv.data[l.index].uv = U[l.vertex_index]
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=.0005); bpy.ops.object.mode_set(mode='OBJECT')
    d = ob.modifiers.new('d', 'DECIMATE'); d.ratio = ratio; d.use_collapse_triangulate = True; d.use_symmetry = True; d.symmetry_axis = 'X'
    bpy.ops.object.modifier_apply(modifier='d'); me = ob.data
    bpy.ops.object.shade_smooth_by_angle(angle=.7) if hasattr(bpy.ops.object, 'shade_smooth_by_angle') else None
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); uv = me.uv_layers[0].data
    ecken = {}; pos, nor, tex, ix = [], [], [], []
    for t in me.loop_triangles:
        for l, v, nn in zip(t.loops, t.vertices, t.split_normals):
            k = (v, tuple(round(c * 120) for c in nn), tuple(round(c, 4) for c in uv[l].uv))
            if k not in ecken: ecken[k] = len(pos); pos.append(me.vertices[v].co[:]); nor.append(nn[:]); tex.append(uv[l].uv[:])
            ix.append(ecken[k])
    pos, nor, tex = np.array(pos, np.float32), (np.array(nor) * 127).round().astype(np.int8), np.array(tex, np.float32); ob.select_set(False)
    print(name, len(I), '->', len(ix) // 3, 'Dreiecke', len(pos), 'Ecken')
    q = {'attributes': {'POSITION': ablegen(pos, 'VEC3', 5126, min=pos.min(0).tolist(), max=pos.max(0).tolist()), 'NORMAL': ablegen(nor, 'VEC3', 5120, True), 'TEXCOORD_0': ablegen(tex, 'VEC2', 5126)}, 'indices': ablegen(np.array(ix, np.uint16), 'SCALAR', 5123), 'material': p['material']}
    if not any(m['name'] == name + '_fern' for m in j['meshes']):
        j['meshes'].append({'name': name + '_fern', 'primitives': [q]}); j['nodes'].append({'name': name + '_fern', 'mesh': len(j['meshes']) - 1}); j['scenes'][j.get('scene', 0)]['nodes'].append(len(j['nodes']) - 1)
while len(bl) % 4: bl.append(0)
j['buffers'][0]['byteLength'] = len(bl); t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
open(ziel, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(bl)) + struct.pack('<II', len(t), 0x4E4F534A) + t + struct.pack('<II', len(bl), 0x004E4942) + bytes(bl))
