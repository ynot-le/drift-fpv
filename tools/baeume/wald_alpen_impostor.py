# Blender: Fernbilder (Farbe+Alpha, Normalen) der Alpenarten (wald_alpen.py), gleiche Einstellungen wie wald_impostor.py (Teufelsberg, unveraendert):
# 4 Hoehenwinkel x 4 Richtungen, 256 px, Rahmen 1,14, Stamm fuer die Fernbilder dunkler und unterhalb des Kronenansatzes schmaler.
# Aufruf: nice -n 10 Blender -b -t 4 --python wald_alpen_impostor.py -- <modellordner> [impostor|ansicht]
#   impostor -> <modellordner>/imp/{f,n}_<i>.exr und imp_alpen.npz (i = art*16 + elevation*4 + azimut, art in der Reihenfolge laerche, zirbe, fichte, latsche)
#   ansicht  -> <modellordner>/ansicht/<art>.png (Kontrollbild je Art, Sonne wie Berlin)
import bpy, numpy as np, os, math, sys, json
arg = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MO = arg[0] if arg else os.path.expanduser('~/drift/roh/cinque/wald/modell'); modus = arg[1] if len(arg) > 1 else 'impostor'
ARTEN = ['laerche', 'zirbe', 'fichte', 'latsche']
INFO = json.load(open(MO + '/info_alpen.json'))
DUNKEL = {'laerche': .55, 'zirbe': .55, 'fichte': .55, 'latsche': .70}
FLACH = {'fichte': .35, 'zirbe': .45}
Z = dict(np.load(MO + '/alpen.npz')); KA = 256; RAHMEN = 1.14; EL = [4, 26, 48, 76]
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.use_denoising = False; sc.cycles.transparent_max_bounces = 64; sc.cycles.device = 'CPU'
bild = bpy.data.images.load(MO + '/atlas_alpen.png')
um = lambda v: np.c_[v[:, 0], -v[:, 2], v[:, 1]]  # glTF -> Blender
def objekt(art, nrm=True, fern=True):
    p, no, uv, c, f = [Z[f'{art}_nah__{i}'] for i in range(5)]; f = f.reshape(-1, 3).astype(int)
    if fern:
        p = p.copy(); c = c.copy(); no = no.copy(); rinde = uv[:, 0] > .687; kb = INFO[art]['kronenansatz']
        c[rinde] *= DUNKEL[art]
        st = rinde & (p[:, 1] < kb * .97) & (np.hypot(p[:, 0], p[:, 2]) < .03); band = np.floor(p[:, 1] / .01).astype(int)
        for b in np.unique(band[st]):
            m = st & (band == b); cx, cz = p[m, 0].mean(), p[m, 2].mean(); p[m, 0] = cx + (p[m, 0] - cx) * .55; p[m, 2] = cz + (p[m, 2] - cz) * .55
        if art in FLACH: no[~rinde] = no[~rinde] / np.maximum(np.linalg.norm(no[~rinde], axis=1, keepdims=True), 1e-9) + np.array([0, FLACH[art], 0])
    me = bpy.data.meshes.new(art); me.from_pydata(um(p).tolist(), [], f.tolist()); ul = me.uv_layers.new(name='u'); ul.data.foreach_set('uv', np.c_[uv[:, 0], 1 - uv[:, 1]][f.ravel()].ravel())
    werte = [('col', c)] + ([('nrm', no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9) * .5 + .5)] if nrm else [])
    for n, w in werte:
        a = me.color_attributes.new(n, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[w, np.ones(len(w))].ravel())
    ob = bpy.data.objects.new(art, me); sc.collection.objects.link(ob); return ob, me

if modus == 'impostor':
    os.makedirs(MO + '/imp', exist_ok=True)
    sc.cycles.samples = 48; sc.cycles.pixel_filter_type = 'BOX'
    sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = KA; sc.view_settings.view_transform = 'Raw'; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = RAHMEN; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    def mat(normal, img):
        m = bpy.data.materials.new('m'); m.use_nodes = True; n = m.node_tree; n.nodes.clear(); L = n.links.new
        o = n.nodes.new('ShaderNodeOutputMaterial'); e = n.nodes.new('ShaderNodeEmission'); t = n.nodes.new('ShaderNodeBsdfTransparent'); x = n.nodes.new('ShaderNodeMixShader'); i = n.nodes.new('ShaderNodeTexImage'); i.image = img; g = n.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .42
        L(i.outputs[1], g.inputs[0]); L(g.outputs[0], x.inputs[0]); L(t.outputs[0], x.inputs[1]); L(e.outputs[0], x.inputs[2]); L(x.outputs[0], o.inputs[0])
        a = n.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'nrm' if normal else 'col'
        if normal: L(a.outputs[1], e.inputs[0])
        else:
            v = n.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY'; L(a.outputs[1], v.inputs[0]); L(i.outputs[0], v.inputs[1]); L(v.outputs[0], e.inputs[0])
        return m
    mf, mn = mat(0, bild), mat(1, bild)
    for ai, art in enumerate(ARTEN):
        ob, me = objekt(art)
        for e, el in enumerate(EL):
            for k in range(4):
                E = math.radians(el); A = k * math.pi / 2
                d = np.array([math.cos(E) * math.sin(A), -math.cos(E) * math.cos(A), math.sin(E)]); co.location = (np.array([0, 0, .5]) + d * 6).tolist(); co.rotation_euler = (math.pi / 2 - E, 0, A)
                for n, m in (('f', mf), ('n', mn)):
                    me.materials.clear(); me.materials.append(m); sc.render.filepath = f'{MO}/imp/{n}_{ai * 16 + e * 4 + k}.exr'; bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(ob); print('fertig', art, flush=True)
    r = {}
    for n in 'fn':
        for i in range(16 * len(ARTEN)):
            im = bpy.data.images.load(f'{MO}/imp/{n}_{i}.exr'); a = np.empty(KA * KA * 4, np.float32); im.pixels.foreach_get(a); r[f'{n}{i}'] = a.reshape(KA, KA, 4)[::-1]; bpy.data.images.remove(im)
    np.savez(MO + '/imp_alpen.npz', **r); print('imp_alpen.npz', len(r))
else:   # Ansicht: vier Arten nebeneinander vor Himmel (20 m Baum, Latsche 2 m), Sonne Azimut 132,9, Hoehe 45 Grad, dazu Nahansicht je Art
    os.makedirs(MO + '/ansicht', exist_ok=True)
    sc.cycles.samples = 48; sc.render.film_transparent = False; sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.55, .7, .95, 1); bg.inputs[1].default_value = .9
    sl = bpy.data.lights.new('s', 'SUN'); sl.energy = 4.0; sl.angle = math.radians(1.5); so = bpy.data.objects.new('s', sl); sc.collection.objects.link(so)
    az, hh = math.radians(132.9), math.radians(45.); so.rotation_euler = (math.pi / 2 - hh, 0, math.pi - az)
    bo = bpy.data.meshes.new('b'); bo.from_pydata([(-300, -300, 0), (300, -300, 0), (300, 300, 0), (-300, 300, 0)], [], [(0, 1, 2, 3)]); bob = bpy.data.objects.new('b', bo); sc.collection.objects.link(bob)
    bm = bpy.data.materials.new('bm'); bm.use_nodes = True; bm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.16, .17, .08, 1); bm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1; bo.materials.append(bm)
    m = bpy.data.materials.new('t'); m.use_nodes = True; n = m.node_tree; L = n.links.new; p = n.nodes['Principled BSDF']
    i = n.nodes.new('ShaderNodeTexImage'); i.image = bild; a = n.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'col'
    v = n.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY'; L(a.outputs[1], v.inputs[0]); L(i.outputs[0], v.inputs[1]); L(v.outputs[0], p.inputs['Base Color'])
    g = n.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .42; L(i.outputs[1], g.inputs[0]); L(g.outputs[0], p.inputs['Alpha']); p.inputs['Roughness'].default_value = .8
    cam = bpy.data.cameras.new('c'); cam.lens = 35; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    obs = []
    for k, art in enumerate(ARTEN):
        ob, me = objekt(art, nrm=False, fern=False); me.materials.append(m); gr = 2.5 if art == 'latsche' else 20; ob.scale = (gr * (1.6 if art == 'latsche' else 1), gr * (1.6 if art == 'latsche' else 1), gr); ob.location = ((k - 1.5) * 13, 0, 0); obs.append(ob)
    sc.render.resolution_x = 1600; sc.render.resolution_y = 900
    co.location = (0, -58, 9); co.rotation_euler = (math.radians(90 - 2), 0, 0); sc.render.filepath = f'{MO}/ansicht/alle.png'; bpy.ops.render.render(write_still=True)
    sc.render.resolution_x = 900; sc.render.resolution_y = 900
    for k, art in enumerate(ARTEN):                                               # nah: 6 m vor dem Baum in Kronenhoehe (wie die Drohne)
        x = (k - 1.5) * 13; hz = 1.3 if art == 'latsche' else 9
        co.location = (x + 2, -7 if art != 'latsche' else -3.5, hz); co.rotation_euler = (math.radians(90 - (6 if art != 'latsche' else 25)), 0, math.radians(15)); sc.render.filepath = f'{MO}/ansicht/{art}_nah.png'; bpy.ops.render.render(write_still=True)
    print('ansicht fertig', flush=True)
