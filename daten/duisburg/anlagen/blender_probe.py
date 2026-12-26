# Probebild des amtlichen Mesh in Blender: Blattknoten (npz + jpg) laden, Sonne, Kamera, rendern.
# Aufruf: Blender -b -P blender_probe.py -- <ordner> <E> <N> <aus.png> <kam_dx> <kam_dy> <kam_z> <ziel_z>
import bpy, sys, os, glob, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
ordner, E, N, aus = a[0], float(a[1]), float(a[2]), a[3]
kdx, kdy, kz, zz = map(float, a[4:8])
rad = float(a[8]) if len(a) > 8 else 1e9
zx, zy = (float(a[9]), float(a[10])) if len(a) > 10 else (0.0, 0.0)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for p in sorted(glob.glob(os.path.join(ordner, '*.npz'))):
    q = np.load(p)
    if np.hypot(q['mitte'][0] - E, q['mitte'][1] - N) > rad: continue
    pos = q['pos'].astype(np.float64) + q['mitte'] - np.array([E, N, 0])
    uv = q['uv']
    n = len(pos) // 3
    me = bpy.data.meshes.new(os.path.basename(p))
    me.vertices.add(len(pos)); me.vertices.foreach_set('co', pos.astype(np.float32).ravel())
    me.loops.add(len(pos)); me.loops.foreach_set('vertex_index', np.arange(len(pos), dtype=np.int32))
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, len(pos), 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(n, 3, np.int32))
    l = me.uv_layers.new(); l.data.foreach_set('uv', np.column_stack([uv[:, 0], 1 - uv[:, 1]]).astype(np.float32).ravel())
    me.update(); me.validate()
    ob = bpy.data.objects.new(me.name, me); sc.collection.objects.link(ob)
    mat = bpy.data.materials.new(me.name); mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']; bsdf.inputs['Roughness'].default_value = .9
    tx = mat.node_tree.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(p.replace('.npz', '.jpg'))
    mat.node_tree.links.new(tx.outputs['Color'], bsdf.inputs['Base Color'])
    me.materials.append(mat)
sun = bpy.data.lights.new('sonne', 'SUN'); sun.energy = 4; so = bpy.data.objects.new('sonne', sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(40), 0, math.radians(200))
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .65, .8, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = .8; sc.world = w
cam = bpy.data.cameras.new('k'); cam.lens = 24; co = bpy.data.objects.new('k', cam); sc.collection.objects.link(co); sc.camera = co
co.location = (kdx, kdy, kz)
d = np.array([zx, zy, zz]) - np.array([kdx, kdy, kz]); 
import mathutils
co.rotation_euler = mathutils.Vector(d).to_track_quat('-Z', 'Y').to_euler()
cam.clip_end = 3000
sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.filepath = aus
bpy.ops.render.render(write_still=True)
print('OK', aus)
