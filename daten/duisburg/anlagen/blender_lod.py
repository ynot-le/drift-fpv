# Baustein Anlagen, Schritt 2: Stufen nah/mittel/fern je Kachel mit Blenders Decimate (Collapse, UV werden mitgeführt).
# Eingang: schnitt/<id>.npz (tri (n,3,3) Spielkoordinaten x,y,z; uv (n,3,2), v = 0 oben). Ausgang: lod/<id>.npz mit
#   <stufe>_pos (m,3) float32, <stufe>_uv (m,2), <stufe>_nrm (m,3), <stufe>_idx (k,3) – Ecken je Stufe geschweißt (gleiche Lage und UV).
# Aufruf: Blender -b -P blender_lod.py -- <schnitt-ordner> <ziel-ordner> <anteil_nah> <anteil_mittel> <anteil_fern>
import bpy, bmesh, sys, os, glob
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
quelle, ziel = a[0], a[1]
anteile = {'nah': float(a[2]), 'mittel': float(a[3]), 'fern': float(a[4])}
os.makedirs(ziel, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def netz(T, UV):
    """Dreiecksuppe -> Blender-Netz mit geschweißten Ecken (1 mm) und Ecken-UV."""
    P = T.reshape(-1, 3).astype(np.float64)
    key = np.round(P / .001).astype(np.int64)
    u, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    V = np.zeros((len(u), 3)); V[inv] = P
    n = len(T)
    me = bpy.data.meshes.new('k')
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
    me.loops.add(3 * n); me.loops.foreach_set('vertex_index', inv.astype(np.int32))
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, 3 * n, 3, dtype=np.int32)); me.polygons.foreach_set('loop_total', np.full(n, 3, np.int32))
    l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', UV.reshape(-1, 2).astype(np.float32).ravel())
    me.update(); me.validate(clean_customdata=False)
    return me


def auslesen(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = ob.evaluated_get(dg)
    me = oe.to_mesh()
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    if nt == 0:
        oe.to_mesh_clear(); return None
    lt = np.zeros(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', lt)
    lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
    co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers['uv'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    # Normalen je Ecke (geglättet über die Fläche, wie Blender sie rechnet)
    try:
        cn = np.zeros(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3)
    except Exception:
        cn = np.zeros(len(me.loops) * 3, np.float32); me.loops.foreach_get('normal', cn); cn = cn.reshape(-1, 3)
    oe.to_mesh_clear()
    # Ecken nach (Lage, UV) schweißen
    P = co[lv[lt]]; U = uv[lt]; N = cn[lt]
    key = np.concatenate([np.round(P / .0005).astype(np.int64), np.round(U * 65536).astype(np.int64)], 1)
    u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    Nsum = np.zeros((len(u), 3)); np.add.at(Nsum, inv, N)
    Nsum /= np.maximum(np.linalg.norm(Nsum, axis=1, keepdims=True), 1e-9)
    return P[first].astype(np.float32), U[first].astype(np.float32), Nsum.astype(np.float32), inv.reshape(-1, 3).astype(np.int32)


dateien = sorted(glob.glob(os.path.join(quelle, '*.npz')))
for i, p in enumerate(dateien):
    aus = os.path.join(ziel, os.path.basename(p))
    if os.path.exists(aus):
        continue
    q = np.load(p, allow_pickle=True)
    T = q['tri']; UV = q['uv']
    if len(T) == 0:
        continue
    # Blender: Z oben. Spiel (x, y, z) -> Blender (x, −z, y) und zurück
    TB = np.stack([T[..., 0], -T[..., 2], T[..., 1]], -1)
    me = netz(TB, UV)
    ob = bpy.data.objects.new('k', me); sc.collection.objects.link(ob)
    erg = {}
    for st, r in anteile.items():
        for m in list(ob.modifiers): ob.modifiers.remove(m)
        if r < .999:
            md = ob.modifiers.new('d', 'DECIMATE'); md.decimate_type = 'COLLAPSE'; md.ratio = r; md.use_collapse_triangulate = True
        x = auslesen(ob)
        if x is None:
            continue
        P, U, N, I = x
        erg[st + '_pos'] = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1); erg[st + '_uv'] = U; erg[st + '_nrm'] = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1); erg[st + '_idx'] = I
    np.savez_compressed(aus, bild=q['bild'], mitte=q['mitte'], **erg)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    if i % 25 == 0:
        print('LOD', i, '/', len(dateien), {k: len(v) for k, v in erg.items() if k.endswith('_idx')}, flush=True)
print('FERTIG LOD')
