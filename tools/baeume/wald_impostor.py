# Blender: Fernbilder (Farbe+Alpha, Normalen) fuer den Waldsatz, Muster tools/baeume/impostor.py (Berlin, unveraendert).
# Elf Arten in der Reihenfolge von assets/teufelsberg/baeume.json: kiefer, eiche, birke, robinie, pappel (wald_arten.py),
# ahorn, linde (aus Berlins baeume.glb gelesen, wald_berlin_lesen.py), strauch, jungbaum, farn, altkiefer (wald_arten.py, 23.12.).
# 4 Hoehenwinkel x 4 Richtungen, 256 px.
# 23.12.: Fuer die Fernbilder sind die Staemme der Waldarten dunkler (Rinde x DUNKEL, Schatten unter dem Kronendach) und unterhalb
# des Kronenansatzes schmaler (x 0,55): in kleinen Mip-Stufen standen sie sonst als helle, zu breite Stangen. Kiefernnormalen flacher.
# Aufruf: nice -n 10 Blender -b -t 4 --python wald_impostor.py -- [impostor|ansicht]
#   impostor -> ~/drift/teufelsberg/wald/imp/{f,n}_<i>.exr und imp.npz
#   ansicht  -> ~/drift/teufelsberg/wald/ansicht/<art>.png (Kontrollbild je Art, 20 m hoher Baum, Sonne wie Berlin)
import bpy, numpy as np, os, math, sys
B = os.path.expanduser('~/drift/teufelsberg/wald'); MO = B + '/modell'
modus = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'impostor'
ARTEN = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel', 'ahorn', 'linde', 'strauch', 'jungbaum', 'farn', 'altkiefer']
BERLIN = ('ahorn', 'linde')
import json as _json
INFO = _json.load(open(MO + '/info.json'))
DUNKEL = {'kiefer': .55, 'altkiefer': .55, 'eiche': .60, 'birke': .45, 'robinie': .60, 'pappel': .60, 'jungbaum': .60, 'strauch': .70, 'farn': 1.}
FLACH = {'kiefer': .60, 'altkiefer': .60}   # Normalen der Nadeln Richtung oben: flaches, ruhiges Kronendach von oben
Z = dict(np.load(MO + '/netze.npz')); Zb = dict(np.load(MO + '/netze_berlin.npz'))
KA = 256; RAHMEN = 1.14; EL = [4, 26, 48, 76]
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.use_denoising = False; sc.cycles.transparent_max_bounces = 64
if os.environ.get('WALD_GPU') == '1':   # Standard CPU: die GPU teilen sich mehrere Bausteine (Metal lief am 22.12. aus dem Speicher)
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; sc.cycles.device = 'GPU'
    except Exception as e: print(e)
else: sc.cycles.device = 'CPU'
bilder = {'wald': bpy.data.images.load(MO + '/atlas.png'), 'berlin': bpy.data.images.load(MO + '/atlas_berlin.png')}
def netz(art):
    q = Zb if art in BERLIN else Z; return [q[f'{art}_nah__{i}'] for i in range(5)]
um = lambda v: np.c_[v[:, 0], -v[:, 2], v[:, 1]]  # glTF -> Blender
def objekt(art, nrm=True, fern=True):
    p, no, uv, c, f = netz(art); f = f.reshape(-1, 3).astype(int)
    if fern and art not in BERLIN:
        p = p.copy(); c = c.copy(); no = no.copy(); rinde = uv[:, 0] > .687; kb = INFO[art]['kronenansatz']
        c[rinde] *= DUNKEL[art]
        st = rinde & (p[:, 1] < kb * .97); band = np.floor(p[:, 1] / .01).astype(int)
        for b in np.unique(band[st]):
            m = st & (band == b); cx, cz = p[m, 0].mean(), p[m, 2].mean(); p[m, 0] = cx + (p[m, 0] - cx) * .55; p[m, 2] = cz + (p[m, 2] - cz) * .55
        if art in FLACH: no[~rinde] = no[~rinde] / np.maximum(np.linalg.norm(no[~rinde], axis=1, keepdims=True), 1e-9) + np.array([0, FLACH[art], 0])
    me = bpy.data.meshes.new(art); me.from_pydata(um(p).tolist(), [], f.tolist()); ul = me.uv_layers.new(name='u'); ul.data.foreach_set('uv', np.c_[uv[:, 0], 1 - uv[:, 1]][f.ravel()].ravel())
    werte = [('col', c)] + ([('nrm', no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9) * .5 + .5)] if nrm else [])
    for n, w in werte:
        a = me.color_attributes.new(n, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[w, np.ones(len(w))].ravel())
    ob = bpy.data.objects.new(art, me); sc.collection.objects.link(ob); return ob, me

if modus == 'impostor':
    os.makedirs(B + '/imp', exist_ok=True)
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
    mats = {k: (mat(0, im), mat(1, im)) for k, im in bilder.items()}
    NUR = [a for a in os.environ.get('NUR', '').split(',') if a]   # NUR=strauch,...: nur diese Arten neu rechnen, die uebrigen Bilder in imp/ bleiben
    for ai, art in enumerate(ARTEN):
        if NUR and art not in NUR: continue
        ob, me = objekt(art); mf, mn = mats['berlin' if art in BERLIN else 'wald']
        for e, el in enumerate(EL):
            for k in range(4):
                E = math.radians(el); A = k * math.pi / 2
                d = np.array([math.cos(E) * math.sin(A), -math.cos(E) * math.cos(A), math.sin(E)]); co.location = (np.array([0, 0, .5]) + d * 6).tolist(); co.rotation_euler = (math.pi / 2 - E, 0, A)
                for n, m in (('f', mf), ('n', mn)):
                    me.materials.clear(); me.materials.append(m); sc.render.filepath = f'{B}/imp/{n}_{ai * 16 + e * 4 + k}.exr'; bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(ob); print('fertig', art, flush=True)
    r = {}
    for n in 'fn':
        for i in range(16 * len(ARTEN)):
            im = bpy.data.images.load(f'{B}/imp/{n}_{i}.exr'); a = np.empty(KA * KA * 4, np.float32); im.pixels.foreach_get(a); r[f'{n}{i}'] = a.reshape(KA, KA, 4)[::-1]; bpy.data.images.remove(im)
    np.savez(B + '/imp.npz', **r); print('imp.npz', len(r))

else:   # Ansicht je Art: 20 m hoher Baum vor Himmel, Sonne Azimut 132,9 Grad, Hoehe 45 Grad (wie Berlin), Kamera in 1,7 m Augenhoehe
    os.makedirs(B + '/ansicht', exist_ok=True)
    sc.cycles.samples = 64; sc.render.film_transparent = False; sc.render.resolution_x = 600; sc.render.resolution_y = 800; sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
    hdr = os.path.expanduser('~/drift/repo/assets/himmel/umgebung.hdr')
    if os.path.exists(hdr):
        tx = nt.nodes.new('ShaderNodeTexEnvironment'); tx.image = bpy.data.images.load(hdr); nt.links.new(tx.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0
    else: bg.inputs[0].default_value = (.55, .7, .95, 1)
    sl = bpy.data.lights.new('s', 'SUN'); sl.energy = 4.0; sl.angle = math.radians(1.5); so = bpy.data.objects.new('s', sl); sc.collection.objects.link(so)
    az, hh = math.radians(132.9), math.radians(45.)
    so.rotation_euler = (math.pi / 2 - hh, 0, math.pi - az)   # Licht faellt aus Richtung az (von Nord im Uhrzeigersinn), Blender y = Nord
    bo = bpy.data.meshes.new('b'); bo.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)]); bob = bpy.data.objects.new('b', bo); sc.collection.objects.link(bob)
    bm = bpy.data.materials.new('bm'); bm.use_nodes = True; bm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.12, .11, .07, 1); bm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1; bo.materials.append(bm)
    cam = bpy.data.cameras.new('c'); cam.lens = 30; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    def baummat(img):
        m = bpy.data.materials.new('t'); m.use_nodes = True; n = m.node_tree; L = n.links.new; p = n.nodes['Principled BSDF']
        i = n.nodes.new('ShaderNodeTexImage'); i.image = img; a = n.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'col'
        v = n.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY'; L(a.outputs[1], v.inputs[0]); L(i.outputs[0], v.inputs[1]); L(v.outputs[0], p.inputs['Base Color'])
        g = n.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .42; L(i.outputs[1], g.inputs[0]); L(g.outputs[0], p.inputs['Alpha'])
        p.inputs['Roughness'].default_value = .8
        try: p.inputs['Subsurface Weight'].default_value = 0.
        except Exception: pass
        try: p.inputs['Transmission Weight'].default_value = .0
        except Exception: pass
        return m
    tm = {k: baummat(im) for k, im in bilder.items()}
    for ai, art in enumerate(ARTEN):
        ob, me = objekt(art, nrm=False, fern=False); me.materials.append(tm['berlin' if art in BERLIN else 'wald']); gr = {'strauch': 3, 'farn': 1.5, 'jungbaum': 6}.get(art, 20); ob.scale = (gr, gr, gr)
        co.location = (0, -34 * gr / 20, 1.7 * min(1, gr / 20) if gr < 20 else 1.7)
        co.rotation_euler = (math.radians(90 + 13), 0, 0) if gr == 20 else (math.radians(90 - 2), 0, 0)
        sc.render.filepath = f'{B}/ansicht/{art}.png'; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(ob); print('ansicht', art, flush=True)
