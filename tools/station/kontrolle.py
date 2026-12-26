# Kontrollbilder Station (Blender 5.3, Cycles CPU):
# Blender -b -t 4 -P kontrolle.py -- <station_out> <gebaeude.glb|-> <ziel> <fotos> [nur=name,name]
# Spiel (x, y, z) -> Blender (x, -z, y). Panoramen: Bildmitte = Azimut 180 - versatz.
import bpy, sys, os, math, json
a = sys.argv[sys.argv.index('--') + 1:]
OUT, GEB, DST, FOT = a[:4]
NUR = a[4].split(',') if len(a) > 4 else None
os.makedirs(DST, exist_ok=True)
ST = json.load(open(OUT + '/station.json'))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 20
sc.cycles.use_denoising = True
sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
sc.view_settings.view_transform = 'Standard'


def bl(p):
    return (p[0], -p[2], p[1])


def tex_mat(name, prefix):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    def img(f, col):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{OUT}/{prefix}_{f}.jpg')
        if not col:
            t.image.colorspace_settings.name = 'Non-Color'
        return t
    tc, tn, to = img('farbe', True), img('normal', False), img('orm', False)
    nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs['Color'])
    nt.links.new(sp.outputs['Green'], b.inputs['Roughness'])
    return m


M_RADOM = tex_mat('radom', 'radom'); M_TURM = tex_mat('turm', 'turm')
M_GRAU = bpy.data.materials.new('grau'); M_GRAU.use_nodes = True
M_GRAU.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.32, 0.31, 0.29, 1)

for f in ('radome.glb', 'turm.glb', 'dach.glb'):
    bpy.ops.import_scene.gltf(filepath=f'{OUT}/{f}')
GEB_OBJ = set()
if GEB != '-' and os.path.exists(GEB):
    vor = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=GEB)
    for o in set(bpy.data.objects) - vor:
        GEB_OBJ.add(o.name)
        if o.type == 'MESH':
            o.data.materials.clear(); o.data.materials.append(M_GRAU)
for o in bpy.data.objects:
    if o.type != 'MESH' or o.name in GEB_OBJ:
        continue
    if o.name.startswith('radom_'):
        o.data.materials.clear(); o.data.materials.append(M_RADOM)
        o.hide_render = not o.name.endswith('_nah')
    elif o.name.startswith('turm_') or o.name.startswith('zaun'):
        o.data.materials.clear(); o.data.materials.append(M_TURM)
        o.hide_render = o.name.endswith('_fern')

# Welt
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True
wn = W.node_tree; bg = wn.nodes['Background']
env = wn.nodes.new('ShaderNodeTexEnvironment'); mp = wn.nodes.new('ShaderNodeMapping'); tc = wn.nodes.new('ShaderNodeTexCoord')
wn.links.new(tc.outputs['Generated'], mp.inputs['Vector']); wn.links.new(mp.outputs['Vector'], env.inputs['Vector'])
sonne = bpy.data.lights.new('sonne', 'SUN'); sonne.energy = 2.5; sonne.angle = math.radians(2)
so = bpy.data.objects.new('sonne', sonne); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(55), 0, math.radians(-200))


def welt_neutral():
    for l in list(wn.links):
        if l.to_node == bg:
            wn.links.remove(l)
    bg.inputs['Color'].default_value = (0.62, 0.68, 0.80, 1); bg.inputs['Strength'].default_value = 1.0
    so.hide_render = False


def welt_foto(datei, versatz):
    env.image = bpy.data.images.load(datei, check_existing=True)
    mp.inputs['Rotation'].default_value = (0, 0, math.radians(90 - versatz))
    wn.links.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0
    so.hide_render = True


cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam


def kamera(pos, az, pitch=0.0, pano=False, linse=24, w=1280, h=720):
    cam.location = bl(pos)
    cam.rotation_euler = (math.radians(90 + pitch), 0, math.radians(-az))
    if pano:
        cam_d.type = 'PANO'; cam_d.panorama_type = 'EQUIRECTANGULAR'
    else:
        cam_d.type = 'PERSP'; cam_d.lens = linse
    cam_d.clip_start = 0.05; cam_d.clip_end = 3000
    sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100


def render(name):
    if NUR and name not in NUR:
        return
    sc.render.filepath = f'{DST}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('BILD', name, flush=True)


P = ST['panoramen']
r = P['teufelsberg_roof']; l = P['teufelsberg_lookout']
ax = ST['turm']['achse']
lampe = bpy.data.lights.new('innen', 'POINT'); lampe.energy = 0; lo = bpy.data.objects.new('innen', lampe); sc.collection.objects.link(lo)
lo.location = bl((ax[0], 136.0, ax[1]))

# 1/2 Panoramen aus den Aufnahmepunkten (neutral und vor dem Foto)
for key, pp in (('roof', r), ('lookout', l)):
    kamera(pp['pos'], 180 - pp['versatz_grad'], pano=True, w=1600, h=800)
    welt_neutral(); render(f'pano_{key}_modell')
    welt_foto(f'{FOT}/teufelsberg_{key}.jpg', pp['versatz_grad']); render(f'pano_{key}_vor_foto')
welt_neutral()
# 3 Turm von aussen (vom Hauptdach Suedost)
import numpy as np
def ziel_az(von, nach):
    return math.degrees(math.atan2(nach[0] - von[0], -(nach[2] - von[2]))) % 360
def ziel_pitch(von, nach):
    d = math.hypot(nach[0] - von[0], nach[2] - von[2]); return math.degrees(math.atan2(nach[1] - von[1], d))
for name, von, nach, linse in (('turm_aussen', (ax[0] + 40 * math.sin(math.radians(125)), 108.0, ax[1] - 40 * math.cos(math.radians(125))), (ax[0], 121.0, ax[1]), 20),
                                ('station_ueberblick', (ax[0] + 120, 175.0, ax[1] + 90), (ax[0] - 20, 110.0, ax[1] + 30), 26),
                                ('kuppelloch_aussen', (ax[0] + 15 * math.sin(math.radians(150)), 131.5, ax[1] - 15 * math.cos(math.radians(150))), (ax[0], 132.0, ax[1]), 22),
                                # wie Commons 2016 (W. Wilmes): von schraeg unten, Kuppelring knapp ueber dem Auge, Tele
                                ('turmkuppel_wie_foto', (ax[0] + 42 * math.sin(math.radians(95)), 121.5, ax[1] - 42 * math.cos(math.radians(95))), (ax[0], 131.0, ax[1]), 55),
                                ('turmkuppel_loch_nah', (ax[0] + 24 * math.sin(math.radians(165)), 127.0, ax[1] - 24 * math.cos(math.radians(165))), (ax[0], 132.0, ax[1]), 35),
                                ('dachkuppeln_ost', (ax[0] + 45 * math.sin(math.radians(70)), 112.0, ax[1] - 45 * math.cos(math.radians(70))), (-30.0, 107.0, -128.0), 28)):
    kamera(von, ziel_az(von, nach), ziel_pitch(von, nach), linse=linse); render(name)
# 4 innen: Kuppelraum und Treppenhaus
lampe.energy = 4000
ks = ST['startpunkte_innen']['kuppelraum']
kamera((ks[0], ks[1] + 0.3, ks[2]), ks[3], 12, linse=12); render('kuppelraum_innen')
kamera((ks[0], ks[1] + 0.3, ks[2]), (ks[3] + 140) % 360, 20, linse=12); render('kuppelraum_innen_2')
lampe.energy = 0
# Treppenhaus fuer die Kontrollbilder ausleuchten (im Spiel macht das die Kern-Beleuchtung)
kern_lampen = []
for i, et in enumerate(ST['etagen']):
    for (uu, ww) in ((-1.15, 0.0), (1.9, 1.9), (-2.2, -2.3)):
        lmp = bpy.data.lights.new(f'kern{i}_{uu}', 'POINT'); lmp.energy = 120; lmp.shadow_soft_size = 0.3
        ob = bpy.data.objects.new(lmp.name, lmp); sc.collection.objects.link(ob)
        uaz_, waz_ = 60.0, 330.0
        ob.location = bl((ax[0] + uu * math.sin(math.radians(uaz_)) + ww * math.sin(math.radians(waz_)), et['boden_y'] + 3.2,
                          ax[1] - uu * math.cos(math.radians(uaz_)) - ww * math.cos(math.radians(waz_))))
tr = ST['treppe']; ecken = tr['auge_ecken_xz']
mx = sum(e[0] for e in ecken) / 4; mz = sum(e[1] for e in ecken) / 4
e2 = ST['etagen'][2]['boden_y']
# Blick vom Podest (Etage 2) ins Treppenhaus Richtung Zwischenpodest
uaz = 60.0; waz = 330.0
def lok(u, w):
    return (ax[0] + u * math.sin(math.radians(uaz)) + w * math.sin(math.radians(waz)), ax[1] - u * math.cos(math.radians(uaz)) - w * math.cos(math.radians(waz)))
p = lok(-1.15, -2.6)
kamera((p[0], e2 + 1.6, p[1]), waz, 18, linse=11); render('treppenhaus')
kamera((mx, e2 + 1.0, mz), waz, 80, linse=12); render('treppenauge_hoch')
p = lok(1.9, 1.9)
kamera((p[0], ST['etagen'][1]['boden_y'] + 1.0, p[1]), 0, 89, linse=14); render('aufzugsschacht_hoch')
# Etage 1 wie lookout, perspektivisch
lp = l['pos']
kamera(lp, 329.0, 0, linse=14); render('etage1_blick')
# 6 Ausschnitte im Panorama-Format (gleiche Projektion wie die Foto-Ausschnitte, fuer den direkten Vergleich)
def pano_ausschnitt(pp, name, az0, az1, el0, el1, w):
    breite = (az1 - az0) % 360; mitte = (az0 + breite / 2) % 360
    kamera(pp['pos'], mitte, 0, pano=True, w=w, h=int(round(w * (el1 - el0) / breite)))
    cam_d.longitude_min = -math.radians(breite / 2); cam_d.longitude_max = math.radians(breite / 2)
    cam_d.latitude_min = math.radians(el0); cam_d.latitude_max = math.radians(el1)
    welt_neutral(); lampe.energy = 0
    render(name)
    cam_d.longitude_min = -math.pi; cam_d.longitude_max = math.pi; cam_d.latitude_min = -math.pi / 2; cam_d.latitude_max = math.pi / 2


pano_ausschnitt(r, 'ausschnitt_turm_vom_dach', 266.4, 317.8, 2.1, 55.7, 1170)
pano_ausschnitt(l, 'ausschnitt_lookout_fassade', 280.0, 20.0, -20.0, 40.0, 1138)
print('FERTIG', flush=True)
