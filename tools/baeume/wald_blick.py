# Blender: Waldansicht aus den echten Daten (Kontrolle, kein Spielbestandteil). Gelaende DGM1 (1 m) mit Luftbild TrueDOP 2025 (0,5 m),
# alle Baeume aus baeume.json mit den Modellen des Waldsatzes (ahorn/linde aus Berlin) und derselben Breitenregel wie src/berlin.js breite():
#   breite = clamp(D / H / krone, 0,6 .. 1,7) * H.  Sonne Azimut 132,9 Grad, Hoehe 45 Grad wie Berlin.
# Vorbereitung (venv): WALD_FELD=berg python wald_blick.py vorbereiten <x0> <z0> <groesse>  -> ~/drift/teufelsberg/wald/blick/berg.npz, berg_boden.jpg
# Render: WALD_FELD=berg [WALD_BELICHTUNG=1.2] nice -n 10 Blender -b -t 4 --python wald_blick.py -- <name> <kx> <ky> <kz> <ziel_x> <ziel_y> <ziel_z> [linse]
# Unter Kronen (CHM > 3 m) zeigt das Luftbild die Kronen, nicht den Boden: dort wird der Boden zu Streu (braun) abgedunkelt.
import os, sys, json, math
import numpy as np
B = os.path.expanduser('~/drift/teufelsberg/wald'); O = B + '/blick'; os.makedirs(O, exist_ok=True); FELD = os.environ.get('WALD_FELD', 'feld')
ARTEN = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel', 'ahorn', 'linde']

if len(sys.argv) > 1 and sys.argv[1] == 'vorbereiten':
    import rasterio, glob
    from rasterio.merge import merge
    from PIL import Image
    E0, N0, H0 = 380600., 5817750., 30.6
    x0, z0, s = (float(v) for v in sys.argv[2:5])
    M = np.load(os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')); EW, NN = int(M['EW']), int(M['NN'])
    c0 = int(x0 - (EW - E0)); r0 = int(z0 - (N0 - NN)); n = int(s) + 1
    dgm = M['dgm'][r0:r0 + n, c0:c0 + n].astype(np.float32) - H0          # Punkt (i, j) bei x = x0 + j + .5, z = z0 + i + .5
    dops = [rasterio.open(f) for f in sorted(glob.glob(os.path.expanduser('~/drift/teufelsberg/roh/dop20rgbi_33_*_2_be_2025.jp2')))]
    m, _ = merge(dops, bounds=(E0 + x0, N0 - (z0 + s), E0 + x0 + s, N0 - z0), res=.5, indexes=[1, 2, 3])
    rgb = np.clip(m.transpose(1, 2, 0), 0, 255).astype(np.float32); K = np.load(B + '/kontrolle.npz')
    chm = K['chm'].astype(np.float32)[int(z0) + 1024:int(z0 + s) + 1024, int(x0) + 1024:int(x0 + s) + 1024]
    w = np.clip((np.repeat(np.repeat(chm, 2, 0), 2, 1)[:rgb.shape[0], :rgb.shape[1]] - 3) / 4, 0, 1)[..., None]
    hell = rgb.mean(2, keepdims=True) / 90; streu = np.array([62, 50, 36], np.float32) * (.75 + .5 * np.clip(hell, 0, 1))
    Image.fromarray(np.clip(rgb * (1 - w) + streu * w, 0, 255).astype(np.uint8)).save(O + f'/{FELD}_boden.jpg', quality=92)
    pl = json.load(open(B + '/out/baeume.json')); I = np.array(pl['instanzen'])
    sel = (I[:, 0] > x0 + 2) & (I[:, 0] < x0 + s - 2) & (I[:, 1] > z0 + 2) & (I[:, 1] < z0 + s - 2); I = I[sel]
    j = np.clip(np.round(I[:, 0] - x0 - .5).astype(int), 0, n - 1); i = np.clip(np.round(I[:, 1] - z0 - .5).astype(int), 0, n - 1)
    np.savez(O + f'/{FELD}.npz', dgm=dgm, x0=x0, z0=z0, s=s, baeume=I, fuss=dgm[i, j])
    print('Feld', dgm.shape, 'Baeume', len(I), 'Hoehen', dgm.min(), dgm.max()); sys.exit()

import bpy
argv = sys.argv[sys.argv.index('--') + 1:]
name = argv[0]; kam = [float(v) for v in argv[1:4]]; ziel = [float(v) for v in argv[4:7]]; linse = float(argv[7]) if len(argv) > 7 else 24
F = np.load(O + f'/{FELD}.npz'); dgm = F['dgm']; x0, z0, s = float(F['x0']), float(F['z0']), float(F['s']); I = F['baeume']; fuss = F['fuss']
info = json.load(open(B + '/assets/wald/wald.json'))['modell']
Z = dict(np.load(B + '/modell/netze.npz')); Zb = dict(np.load(B + '/modell/netze_berlin.npz'))
sp = lambda x, y, z: (x, -z, y)   # Spiel (x Ost, y oben, z Sued) -> Blender (x Ost, y Nord, z oben)
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('WALD_SAMPLES', '48')); sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = float(os.environ.get('WALD_BELICHTUNG', '0')); sc.cycles.max_bounces = 4; sc.cycles.transparent_max_bounces = 24
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
hdr = os.path.expanduser('~/drift/repo/assets/himmel/umgebung.hdr')
if os.path.exists(hdr):
    tx = nt.nodes.new('ShaderNodeTexEnvironment'); tx.image = bpy.data.images.load(hdr); nt.links.new(tx.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .9
sl = bpy.data.lights.new('s', 'SUN'); sl.energy = 4.2; sl.angle = math.radians(1.0); so = bpy.data.objects.new('s', sl); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(45.), 0, math.pi - math.radians(132.9))
# Gelaende mit Luftbild
n = dgm.shape[0]; jj, ii = np.meshgrid(np.arange(n), np.arange(n)); X = x0 + jj + .5; Zs = z0 + ii + .5
V = np.c_[X.ravel(), Zs.ravel() * -1, dgm.ravel()]; q = (ii[:-1, :-1] * n + jj[:-1, :-1]).ravel(); Fc = np.c_[q, q + n, q + n + 1, q + 1]
me = bpy.data.meshes.new('boden'); me.from_pydata(V.tolist(), [], Fc.tolist())
uv = np.c_[(X.ravel() - x0) / s, 1 - (Zs.ravel() - z0) / s]; ul = me.uv_layers.new(name='u'); ul.data.foreach_set('uv', uv[Fc.ravel()].ravel())
bo = bpy.data.objects.new('boden', me); sc.collection.objects.link(bo); me.shade_smooth() if hasattr(me, 'shade_smooth') else None
bm = bpy.data.materials.new('bm'); bm.use_nodes = True; p = bm.node_tree.nodes['Principled BSDF']; t = bm.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(O + f'/{FELD}_boden.jpg')
bm.node_tree.links.new(t.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = 1.; me.materials.append(bm)
# Wasser (Teufelssee) als Flaeche bei y = 0, wo das DGM am Seespiegel liegt
if (dgm < .3).any():
    wm = bpy.data.meshes.new('w'); wm.from_pydata([(x0, -z0, .05), (x0 + s, -z0, .05), (x0 + s, -z0 - s, .05), (x0, -z0 - s, .05)], [], [(0, 1, 2, 3)]); wo = bpy.data.objects.new('w', wm); sc.collection.objects.link(wo)
    wmat = bpy.data.materials.new('wm'); wmat.use_nodes = True; pw = wmat.node_tree.nodes['Principled BSDF']; pw.inputs['Base Color'].default_value = (.02, .03, .025, 1); pw.inputs['Roughness'].default_value = .05; wm.materials.append(wmat)
# Baeume
bilder = {'wald': bpy.data.images.load(B + '/modell/atlas.png'), 'berlin': bpy.data.images.load(B + '/modell/atlas_berlin.png')}
def baummat(img):
    m = bpy.data.materials.new('t'); m.use_nodes = True; nn = m.node_tree; L = nn.links.new; p = nn.nodes['Principled BSDF']
    i = nn.nodes.new('ShaderNodeTexImage'); i.image = img; a = nn.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'col'
    v = nn.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY'; L(a.outputs[1], v.inputs[0]); L(i.outputs[0], v.inputs[1]); L(v.outputs[0], p.inputs['Base Color'])
    g = nn.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .42; L(i.outputs[1], g.inputs[0]); L(g.outputs[0], p.inputs['Alpha']); p.inputs['Roughness'].default_value = .8
    return m
tm = {k: baummat(im) for k, im in bilder.items()}
meshes = {}
for ai, art in enumerate(ARTEN):
    for st in ('nah', 'mittel'):
        qq = Z if ai < 5 else Zb
        if f'{art}_{st}__0' not in qq: continue
        pp, no, uvv, c, f = [qq[f'{art}_{st}__{k}'] for k in range(5)]; f = f.reshape(-1, 3).astype(int)
        mm = bpy.data.meshes.new(f'{art}_{st}'); mm.from_pydata(np.c_[pp[:, 0], -pp[:, 2], pp[:, 1]].tolist(), [], f.tolist())
        u2 = mm.uv_layers.new(name='u'); u2.data.foreach_set('uv', np.c_[uvv[:, 0], 1 - uvv[:, 1]][f.ravel()].ravel())
        ca = mm.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', np.c_[c, np.ones(len(c))].ravel()); mm.materials.append(tm['wald' if ai < 5 else 'berlin'])
        meshes[(ai, st)] = mm
rg = np.random.default_rng(1); kx, ky, kz = kam
for k, ((x, z, h, d, a, kb), y) in enumerate(zip(I, fuss)):
    a = int(a); kr = info[ARTEN[a]]['krone']; br = min(1.7, max(.6, d / h / kr)) * h
    st = 'nah' if math.dist((x, y + h * .6, z), (kx, ky, kz)) < 120 else 'mittel'
    ob = bpy.data.objects.new(f'b{k}', meshes.get((a, st)) or meshes[(a, 'nah')]); sc.collection.objects.link(ob)
    ob.location = (x, -z, y); ob.scale = (br, br, h); ob.rotation_euler = (0, 0, rg.uniform(0, 2 * math.pi))
cam = bpy.data.cameras.new('c'); cam.lens = linse; cam.clip_end = 5000; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
co.location = sp(*kam); d = np.array(sp(*ziel)) - np.array(sp(*kam)); co.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), -d[2]), 0, math.atan2(d[1], d[0]) - math.pi / 2)
sc.render.filepath = f'{O}/{name}.png'; bpy.ops.render.render(write_still=True); print('fertig', name, len(I), 'Baeume')
