# Blender -b -P gebaeude_ansicht.py -- <gebaeude.glb> <daten> <fassaden_station> <fassaden_berlin> <ausgabe_praefix>
# 3D-Kontrolle: gebaeude.glb auf dem Gelaende (boden/hoehe.bin) mit Luftbild auf Boden und Daechern, Fassaden wie im Spiel
# (Bild v nach oben wie bildTextur mit flipY, Hausfarbe COLOR_0 * 1,25 nur auf rauen Flaechen), Sonne aus karte.json.
import bpy, sys, math, json, mathutils, numpy as np
glb, D, FS, FB, aus = sys.argv[sys.argv.index('--') + 1:][:5]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=glb)
G = np.load(D + '/gelaende.npz'); Y = G['y']; gx0, gz0, s = float(G['x0']), float(G['z0']), float(G['s']); nz, nx = Y.shape
xs = gx0 + np.arange(nx) * s; zs = gz0 + np.arange(nz) * s; X, Z = np.meshgrid(xs, zs)
V = np.column_stack([X.ravel(), -Z.ravel(), Y.ravel()])                                  # glTF (x, y, z) -> Blender (x, -z, y)
i = np.arange(nx * nz).reshape(nz, nx); F = np.column_stack([i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()])
me = bpy.data.meshes.new('gelaende'); me.from_pydata(V.tolist(), [], F.tolist()); me.update(); og = bpy.data.objects.new('gelaende', me); sc.collection.objects.link(og)
for p in me.polygons: p.use_smooth = True
lx0, lx1, lz0, lz1 = xs[0], xs[-1], zs[0], zs[-1]
def luftstoff():
    m = bpy.data.materials.new('luft'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes; L = nt.links.new; b = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    ge = n.new('ShaderNodeNewGeometry'); sp = n.new('ShaderNodeSeparateXYZ'); L(ge.outputs['Position'], sp.inputs[0])
    u = n.new('ShaderNodeMath'); u.operation = 'MULTIPLY_ADD'; u.inputs[1].default_value = 1 / (lx1 - lx0); u.inputs[2].default_value = -lx0 / (lx1 - lx0); L(sp.outputs[0], u.inputs[0])
    v = n.new('ShaderNodeMath'); v.operation = 'MULTIPLY_ADD'; v.inputs[1].default_value = 1 / (lz1 - lz0); v.inputs[2].default_value = lz1 / (lz1 - lz0); L(sp.outputs[1], v.inputs[0])
    c = n.new('ShaderNodeCombineXYZ'); L(u.outputs[0], c.inputs[0]); L(v.outputs[0], c.inputs[1])
    t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(D + '/luftbild.jpg'); t.extension = 'EXTEND'; L(c.outputs[0], t.inputs[0]); L(t.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .95; return m
LUFT = luftstoff(); me.materials.append(LUFT)
STOFFE = {}
def wandstoff(stil):
    if stil in STOFFE: return STOFFE[stil]
    F_ = FS if stil.startswith('station') else FB
    m = bpy.data.materials.new(stil); m.use_nodes = True; nt = m.node_tree; n = nt.nodes; L = nt.links.new; b = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    uv = n.new('ShaderNodeUVMap'); sp = n.new('ShaderNodeSeparateXYZ'); L(uv.outputs[0], sp.inputs[0])
    fl = n.new('ShaderNodeMath'); fl.operation = 'SUBTRACT'; fl.inputs[0].default_value = 1; L(sp.outputs[1], fl.inputs[1])
    cv = n.new('ShaderNodeCombineXYZ'); L(sp.outputs[0], cv.inputs[0]); L(fl.outputs[0], cv.inputs[1])
    def t(k, cs):
        i_ = n.new('ShaderNodeTexImage'); i_.image = bpy.data.images.load(f'{F_}/{stil}_{k}.jpg', check_existing=True); i_.image.colorspace_settings.name = cs; L(cv.outputs[0], i_.inputs[0]); return i_
    f, o, q = t('farbe', 'sRGB'), t('orm', 'Non-Color'), t('normal', 'Non-Color')
    so = n.new('ShaderNodeSeparateColor'); L(o.outputs[0], so.inputs[0]); nm = n.new('ShaderNodeNormalMap'); L(q.outputs[0], nm.inputs['Color'])
    at = n.new('ShaderNodeVertexColor'); at.layer_name = 'Color'
    hz = n.new('ShaderNodeVectorMath'); hz.operation = 'SCALE'; hz.inputs['Scale'].default_value = 1.25; L(at.outputs[0], hz.inputs[0])
    mr = n.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs[1].default_value = .45; mr.inputs[2].default_value = .68; L(so.outputs[1], mr.inputs[0])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (1, 1, 1, 1); L(mr.outputs[0], mx.inputs[0]); L(hz.outputs[0], mx.inputs[7])
    mu = n.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; L(f.outputs[0], mu.inputs[6]); L(mx.outputs[2], mu.inputs[7])
    L(mu.outputs[2], b.inputs['Base Color']); L(so.outputs[1], b.inputs['Roughness']); L(so.outputs[2], b.inputs['Metallic']); L(nm.outputs[0], b.inputs['Normal'])
    STOFFE[stil] = m; return m
import re
zahl = {}
for o in list(sc.objects):
    if o.type != 'MESH' or o.name == 'gelaende': continue
    name = o.name if re.match(r'^(dach|wand_)', o.name) else (o.parent.name if o.parent else o.name)
    w = re.match(r'^wand_([a-z_]+?)(?:__|$)', name)
    o.data.materials.clear(); o.data.materials.append(wandstoff(w.group(1)) if w else LUFT)
    zahl[w.group(1) if w else 'dach'] = zahl.get(w.group(1) if w else 'dach', 0) + 1
print('Objekte je Stoff', zahl)
A, E = math.radians(144.5), math.radians(47.5); zur = mathutils.Vector((math.sin(A) * math.cos(E), math.cos(A) * math.cos(E), math.sin(E)))
ld = bpy.data.lights.new('sonne', 'SUN'); ld.energy = 4.2; ld.angle = math.radians(.6); lo = bpy.data.objects.new('sonne', ld); sc.collection.objects.link(lo); lo.rotation_euler = (-zur).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND'); bg.inputs[0].default_value = (.42, .52, .7, 1); bg.inputs[1].default_value = .9
cam = bpy.data.cameras.new('c'); cam.clip_end = 5000; oc = bpy.data.objects.new('c', cam); sc.collection.objects.link(oc); sc.camera = oc
sc.render.engine = 'CYCLES'; c = sc.cycles; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); c.device = 'GPU'; c.samples = 64; c.use_denoising = True
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -.6
def spiel(x, y, z): return (x, -z, y)
def boden(x, z):
    u = min(max((x - gx0) / s, 0), nx - 1.001); v = min(max((z - gz0) / s, 0), nz - 1.001); i, j = int(u), int(v); fu, fv = u - i, v - j
    return Y[j, i] * (1 - fu) * (1 - fv) + Y[j, i + 1] * fu * (1 - fv) + Y[j + 1, i] * (1 - fu) * fv + Y[j + 1, i + 1] * fu * fv
def bild(pos, ziel, fov, datei, b=1600, h=900):
    oc.location = spiel(*pos); oc.rotation_euler = (mathutils.Vector(spiel(*ziel)) - mathutils.Vector(spiel(*pos))).to_track_quat('-Z', 'Y').to_euler(); cam.angle = math.radians(fov)
    sc.render.resolution_x = b; sc.render.resolution_y = h; sc.render.filepath = datei; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
    bpy.ops.render.render(write_still=True)
ANSICHTEN = json.loads(sys.argv[sys.argv.index('--') + 6]) if len(sys.argv) > sys.argv.index('--') + 6 else {
    'schraeg_suedost': ((60, 150, 40), (-55, 88, -95), 50), 'tief_hof': ((-60, 88, -20), (-60, 90, -110), 70)}
rel = lambda p: (p[0], float(boden(p[0], p[2])) + float(p[1][1:]), p[2]) if isinstance(p[1], str) else tuple(p)   # "+2" = 2 m ueber Gelaende
for k, (p, z, f) in ANSICHTEN.items(): bild(rel(p), rel(z), f, f'{aus}_{k}.jpg')
