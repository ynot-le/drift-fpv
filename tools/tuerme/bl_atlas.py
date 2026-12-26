# Blender (Hintergrund): Türme aus tuerme_gesamt.obj -> eigener Bildatlas 4096² (gebacken aus der 8K-Textur des Scans) und Stufen mittel/fern.
# Aufruf: Blender -b --factory-startup -P bl_atlas.py -- <arbeitsordner> <scan_bild.jpg> [atlasgroesse=4096] [mittel=55000] [fern=10000]
# Nähte zwischen den Türmen (Ecken, an denen Dreiecke verschiedener Türme hängen) bleiben beim Vereinfachen fest (Gewicht 0, Faktor 1000),
# damit benachbarte Türme in verschiedenen Stufen ohne Spalt aneinanderstoßen. Ausgabe: atlas.png, stufe_<nah|mittel|fern>.npz
import bpy, bmesh, sys, os, time, numpy as np
arg = sys.argv[sys.argv.index('--') + 1:]
A, BILD = arg[0], arg[1]
GROESSE = int(arg[2]) if len(arg) > 2 else 4096
ZIEL = {'mittel': int(arg[3]) if len(arg) > 3 else 55000, 'fern': int(arg[4]) if len(arg) > 4 else 10000}
t0 = time.time()
def log(*a): print('[atlas %.0fs]' % (time.time() - t0), *a, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=f'{A}/tuerme_gesamt.obj', forward_axis='Y', up_axis='Z')
ob = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
ob.name = 'felsen'; me = ob.data
log('geladen', len(me.vertices), 'Ecken', len(me.polygons), 'Flächen', 'Materialien', [m.name for m in me.materials])
# Turm je Fläche aus dem Materialnamen t1..t5
turm_von_slot = [int(m.name.lstrip('t').split('.')[0]) for m in me.materials]
mi = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
turm = np.array(turm_von_slot)[mi]
# Nahtecken
nv = len(me.vertices); loops = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', loops)
ls = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', ls)
lt = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
assert (lt == 3).all()
fv = loops.reshape(-1, 3)
tmin = np.full(nv, 99); tmax = np.full(nv, -1)
for k in range(3):
    np.minimum.at(tmin, fv[:, k], turm); np.maximum.at(tmax, fv[:, k], turm)
naht = tmin != tmax
log('Nahtecken', int(naht.sum()))
vg = ob.vertex_groups.new(name='frei')
vg.add([int(i) for i in np.nonzero(~naht)[0]], 1.0, 'REPLACE')
vg.add([int(i) for i in np.nonzero(naht)[0]], 0.0, 'REPLACE')
# Atlas-UV: Kopie der Scan-UV, Inseln neu gepackt
uv_scan = me.uv_layers[0]; uv_scan.name = 'scan'
uv_atlas = me.uv_layers.new(name='atlas')
me.uv_layers.active = uv_atlas
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
# UV-Auswahl wie Netzauswahl (Sync), dann nimmt pack_islands alle Inseln
bpy.context.scene.tool_settings.use_uv_select_sync = True
bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, rotate_method='ANY', scale=True, merge_overlap=False, margin_method='FRACTION', margin=0.0025, shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
log('gepackt')
# Füllgrad und Texeldichte im Atlas
u = np.zeros(len(me.loops) * 2); uv_atlas.data.foreach_get('uv', u); u = u.reshape(-1, 3, 2) * GROESSE
p = np.zeros(nv * 3); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)[fv]
a3 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
d1, d2 = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
log('Atlas belegt %.1f %%, %.1f px/m' % (100 * a2.sum() / GROESSE ** 2, np.sqrt(a2.sum() / a3.sum())))
# Backen: Emission aus dem Scanbild (UV scan) in den Atlas (aktive UV atlas)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'METAL'; prefs.get_devices()
for d in prefs.devices: d.use = d.type == 'METAL'
sc.cycles.device = 'GPU'; sc.cycles.samples = 4; sc.cycles.use_denoising = False
img_scan = bpy.data.images.load(BILD); img_scan.colorspace_settings.name = 'sRGB'
img = bpy.data.images.new('atlas', GROESSE, GROESSE, alpha=False, float_buffer=False); img.colorspace_settings.name = 'sRGB'
mat = bpy.data.materials.new('fels'); mat.use_nodes = True; nt = mat.node_tree
for n in list(nt.nodes): nt.nodes.remove(n)
uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'scan'
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img_scan; tex.interpolation = 'Cubic'
em = nt.nodes.new('ShaderNodeEmission'); out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(uvn.outputs['UV'], tex.inputs['Vector']); nt.links.new(tex.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
ziel = nt.nodes.new('ShaderNodeTexImage'); ziel.image = img; nt.nodes.active = ziel; ziel.select = True
me.materials.clear(); me.materials.append(mat)
uv_atlas.active_render = True; me.uv_layers.active = uv_atlas
sc.render.bake.margin = 24; sc.render.bake.margin_type = 'EXTEND'
bpy.ops.object.bake(type='EMIT', margin=24, use_clear=True)
img.filepath_raw = f'{A}/atlas.png'; img.file_format = 'PNG'; img.save()
log('gebacken')
# Stufen: nah = Scan, mittel und fern vereinfacht (Nähte fest)
def ausgeben(o, name):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); m = oe.to_mesh()
    m.calc_loop_triangles()
    n = len(m.vertices); P = np.zeros(n * 3); m.vertices.foreach_get('co', P)
    T = np.zeros(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('vertices', T)
    L = np.zeros(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('loops', L)
    U = np.zeros(len(m.loops) * 2); m.uv_layers['atlas'].data.foreach_get('uv', U)
    # Turm je Dreieck: über die Ecken (Nahtecken ausgenommen) – Gewicht der Gruppe 'frei' ist nach dem Vereinfachen noch da
    poly = np.zeros(len(m.loop_triangles), np.int32); m.loop_triangles.foreach_get('polygon_index', poly)
    np.savez(f'{A}/stufe_{name}.npz', P=P.reshape(-1, 3), F=T.reshape(-1, 3), UV=U.reshape(-1, 2)[L].reshape(-1, 3, 2))
    log(name, 'Dreiecke', len(T) // 3, 'Ecken', n)
    oe.to_mesh_clear()
ausgeben(ob, 'nah')
for name, soll in ZIEL.items():
    kopie = ob.copy(); kopie.data = ob.data.copy(); kopie.name = 'felsen_' + name; sc.collection.objects.link(kopie)
    mod = kopie.modifiers.new('weniger', 'DECIMATE'); mod.decimate_type = 'COLLAPSE'
    mod.ratio = soll / len(me.polygons); mod.vertex_group = 'frei'; mod.vertex_group_factor = 1000.0; mod.use_collapse_triangulate = True
    ausgeben(kopie, name)
log('fertig')
