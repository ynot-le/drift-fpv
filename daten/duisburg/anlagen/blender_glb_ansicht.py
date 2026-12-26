# Prüfbilder von anlagen.glb in Blender: Atlanten anhängen, eine Stufe zeigen, Ansichten rendern.
# Aufruf: Blender -b -P blender_glb_ansicht.py -- <anlagen-ordner> <aus-präfix> <ansichten.json> <stufe|alle> [gelaende.npz]
# ansichten.json wie blender_ansicht.py (Spielkoordinaten). Blender: X = x, Y = −z, Z = y.
import bpy, sys, os, math, json
import numpy as np
import mathutils
a = sys.argv[sys.argv.index('--') + 1:]
ordner, praefix, ansichten, stufe = a[0], a[1], json.load(open(a[2])), a[3]
gel = a[4] if len(a) > 4 else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(ordner, 'anlagen.glb'))
for ob in list(sc.objects):
    if ob.type != 'MESH':
        continue
    n = ob.name
    if stufe != 'alle' and not n.endswith('_' + stufe):
        ob.hide_render = True
    for m in ob.data.materials:
        if m and m.use_nodes and not m.get('fertig'):
            bild = os.path.join(ordner, m.name.split('.')[0] + '_farbe.jpg')
            bsdf = m.node_tree.nodes.get('Principled BSDF')
            if bsdf and os.path.exists(bild):
                tx = m.node_tree.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(bild, check_existing=True)
                uvn = m.node_tree.nodes.new('ShaderNodeUVMap')
                m.node_tree.links.new(uvn.outputs['UV'], tx.inputs['Vector'])
                m.node_tree.links.new(tx.outputs['Color'], bsdf.inputs['Base Color'])
                bsdf.inputs['Roughness'].default_value = .9
            m['fertig'] = 1
# Gelände (optional): Höhenfeld als graues Netz
if gel and os.path.exists(gel):
    q = np.load(gel); Y = q['y']; x0, z0, s = float(q['x0']), float(q['z0']), float(q['s'])
    h, w = Y.shape
    xs = x0 + np.arange(w) * s; zs = z0 + np.arange(h) * s
    X, Z = np.meshgrid(xs, zs)
    V = np.stack([X.ravel(), -Z.ravel(), Y.ravel()], 1).astype(np.float32)
    i = np.arange(h - 1)[:, None] * w + np.arange(w - 1)[None, :]
    F = np.stack([i, i + 1, i + w + 1, i + w], -1).reshape(-1, 4)
    me = bpy.data.meshes.new('gelaende'); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel().astype(np.int32))
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 4, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(len(F), 4, np.int32))
    me.update(); ob = bpy.data.objects.new('gelaende', me); sc.collection.objects.link(ob)
    mt = bpy.data.materials.new('g'); mt.use_nodes = True; mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.32, .33, .27, 1); me.materials.append(mt)
sun = bpy.data.lights.new('sonne', 'SUN'); sun.energy = 3.2; so = bpy.data.objects.new('sonne', sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(42), 0, math.radians(215))
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .66, .85, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = .7; sc.world = w
sc.view_settings.view_transform = 'Standard'
cam = bpy.data.cameras.new('k'); co = bpy.data.objects.new('k', cam); sc.collection.objects.link(co); sc.camera = co
cam.clip_end = 5000; cam.clip_start = .3
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in eng else 'BLENDER_EEVEE_NEXT'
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
