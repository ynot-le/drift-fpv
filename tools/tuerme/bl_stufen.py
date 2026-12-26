# Blender (Hintergrund): Stufen mittel/fern der Türme aus tuerme_atlas.obj (alle Türme in einem Netz, Atlas-UV).
# Aufruf: Blender -b --factory-startup -P bl_stufen.py -- <arbeitsordner> [mittel=55000] [fern=10000]
# Nähte zwischen den Türmen (Ecken mit Dreiecken verschiedener Türme) bleiben beim Vereinfachen fest (Gruppe 'frei': Naht 0, sonst 1,
# Faktor 1000), damit Türme in verschiedenen Stufen ohne Spalt aneinanderstoßen. Ausgabe: stufe_<nah|mittel|fern>.npz
# (P Blender-Koordinaten, F Dreiecke, UV je Ecke des Dreiecks (n,3,2), T Turm 1…5 je Dreieck)
import bpy, sys, time, numpy as np
arg = sys.argv[sys.argv.index('--') + 1:]
A = arg[0]
ZIEL = {'mittel': int(arg[1]) if len(arg) > 1 else 55000, 'fern': int(arg[2]) if len(arg) > 2 else 10000}
t0 = time.time()
def log(*a): print('[stufen %.0fs]' % (time.time() - t0), *a, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=f'{A}/tuerme_atlas.obj', forward_axis='Y', up_axis='Z')
ob = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]; ob.name = 'felsen'; me = ob.data
slot_turm = np.array([int(m.name.lstrip('t').split('.')[0]) for m in me.materials])
mi = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
loops = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', loops); fv = loops.reshape(-1, 3)
turm = slot_turm[mi]; nv = len(me.vertices)
tmin = np.full(nv, 99); tmax = np.full(nv, -1)
for k in range(3): np.minimum.at(tmin, fv[:, k], turm); np.maximum.at(tmax, fv[:, k], turm)
naht = tmin != tmax
log('geladen', nv, 'Ecken', len(me.polygons), 'Dreiecke', 'Nahtecken', int(naht.sum()))
vg = ob.vertex_groups.new(name='frei')
vg.add([int(i) for i in np.nonzero(~naht)[0]], 1.0, 'REPLACE'); vg.add([int(i) for i in np.nonzero(naht)[0]], 0.0, 'REPLACE')
def ausgeben(o, name):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); m = oe.to_mesh(); m.calc_loop_triangles()
    n = len(m.vertices); P = np.zeros(n * 3); m.vertices.foreach_get('co', P)
    T = np.zeros(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('vertices', T)
    L = np.zeros(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('loops', L)
    U = np.zeros(len(m.loops) * 2); m.uv_layers[0].data.foreach_get('uv', U)
    pi = np.zeros(len(m.loop_triangles), np.int32); m.loop_triangles.foreach_get('polygon_index', pi)
    mi = np.zeros(len(m.polygons), np.int32); m.polygons.foreach_get('material_index', mi)
    np.savez(f'{A}/stufe_{name}.npz', P=P.reshape(-1, 3), F=T.reshape(-1, 3), UV=U.reshape(-1, 2)[L].reshape(-1, 3, 2), T=slot_turm[mi[pi]])
    log(name, 'Dreiecke', len(T) // 3, 'Ecken', n)
    oe.to_mesh_clear()
ausgeben(ob, 'nah')
for name, soll in ZIEL.items():
    k = ob.copy(); k.data = ob.data.copy(); k.name = 'felsen_' + name; bpy.context.scene.collection.objects.link(k)
    mod = k.modifiers.new('weniger', 'DECIMATE'); mod.decimate_type = 'COLLAPSE'; mod.ratio = soll / len(me.polygons)
    mod.vertex_group = 'frei'; mod.vertex_group_factor = 1000.0; mod.use_collapse_triangulate = True
    ausgeben(k, name)
log('fertig')
