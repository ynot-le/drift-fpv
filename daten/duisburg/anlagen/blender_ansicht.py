# Ansichten der Anlagen in Blender (Prüfbilder): lädt npz-Dreiecke in Spielkoordinaten (tri (n,3,3) x,y,z; uv (n,3,2); bild) und rendert.
# Aufruf: Blender -b -P blender_ansicht.py -- <npz-ordner> <bild-ordner> <aus-präfix> <ansichten.json>
# ansichten.json: [{"name": "...", "kam": [x, y, z], "ziel": [x, y, z], "ortho": 0 | breite_m, "linse": 24}]
# Blender: X = x, Y = −z, Z = y.
import bpy, sys, os, glob, math, json
import numpy as np
import mathutils
a = sys.argv[sys.argv.index('--') + 1:]
ordner, bilder, praefix, ansichten = a[0], a[1], a[2], json.load(open(a[3]))
nur = a[4] if len(a) > 4 else None       # optional: Teilname im Dateinamen
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
mats = {}
for p in sorted(glob.glob(os.path.join(ordner, '*.npz'))):
    if nur and nur not in os.path.basename(p):
        continue
    q = np.load(p, allow_pickle=True)
    if 'tri' not in q:
        continue
    T = q['tri'].reshape(-1, 3).astype(np.float64)
    pos = np.column_stack([T[:, 0], -T[:, 2], T[:, 1]]).astype(np.float32)
    uv = q['uv'].reshape(-1, 2)
    n = len(pos) // 3
    if n == 0:
        continue
    me = bpy.data.meshes.new(os.path.basename(p))
    me.vertices.add(len(pos)); me.vertices.foreach_set('co', pos.ravel())
    me.loops.add(len(pos)); me.loops.foreach_set('vertex_index', np.arange(len(pos), dtype=np.int32))
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, len(pos), 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(n, 3, np.int32))
    l = me.uv_layers.new(); l.data.foreach_set('uv', np.column_stack([uv[:, 0], 1 - uv[:, 1]]).astype(np.float32).ravel())
    me.update(); me.validate()
    ob = bpy.data.objects.new(me.name, me); sc.collection.objects.link(ob)
    bild = str(q['bild']) if 'bild' in q else None
    if bild not in mats:
        mat = bpy.data.materials.new(bild or 'grau'); mat.use_nodes = True
        bsdf = mat.node_tree.nodes['Principled BSDF']; bsdf.inputs['Roughness'].default_value = .85
        if bild and os.path.exists(os.path.join(bilder, bild)):
            tx = mat.node_tree.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(os.path.join(bilder, bild))
            mat.node_tree.links.new(tx.outputs['Color'], bsdf.inputs['Base Color'])
        mats[bild] = mat
    me.materials.append(mats[bild])
# Boden als graue Fläche zur Orientierung
bpy.ops.mesh.primitive_plane_add(size=2400, location=(0, 0, -1.5))
sun = bpy.data.lights.new('sonne', 'SUN'); sun.energy = 4.5; so = bpy.data.objects.new('sonne', sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(42), 0, math.radians(215))
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (.6, .7, .85, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = .9; sc.world = w
cam = bpy.data.cameras.new('k'); co = bpy.data.objects.new('k', cam); sc.collection.objects.link(co); sc.camera = co
cam.clip_end = 5000; cam.clip_start = .3
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in eng else 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
for v in ansichten:
    k = v['kam']; z = v['ziel']
    co.location = (k[0], -k[2], k[1])
    d = mathutils.Vector((z[0] - k[0], -(z[2] - k[2]), z[1] - k[1]))
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if v.get('ortho'):
        cam.type = 'ORTHO'; cam.ortho_scale = v['ortho']
    else:
        cam.type = 'PERSP'; cam.lens = v.get('linse', 24)
    sc.render.resolution_x, sc.render.resolution_y = v.get('aufl', [1280, 720])
    sc.render.filepath = praefix + v['name'] + '.png'
    bpy.ops.render.render(write_still=True)
    print('OK', sc.render.filepath)
