# Kontrolle Fernsicht: Rundumbild (equirektangular, 360° x ±12°) vom Radomturm mit Blender/Cycles.
# Mac mini: cd ~/drift/teufelsberg/fern && nice -n 10 ~/drift/blender/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
#             --python panorama.py -- <y> <ausgabe.png> [breite]
# Lädt aus/umland.glb, aus/nah.glb, aus/skyline.glb (Bildrechtecke aus fern.json), dazu das Kartengebiet x/z ±1024 als
# grobes DOM-Netz (nur für dieses Bild, im Spiel baut das der Kern) und einen einfachen Fernsehturm an fern.json.fernsehturm.
# Blender: X = x, Y = -z, Z = y (glTF-Import). Bildmitte = Norden, Osten rechts (wird beim Auswerten geprüft).
import bpy, sys, os, json, math
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; Y = float(a[0]); AUS = a[1]; BREITE = int(a[2]) if len(a) > 2 else 7200
# optional: Azimut von/bis (Grad, Norden 0, Osten +), Höhenwinkel von/bis -> Ausschnitt; BREITE = Bildpunkte je 360°
LON = (float(a[3]), float(a[4])) if len(a) > 4 else (-180.0, 180.0); LAT = (float(a[5]), float(a[6])) if len(a) > 6 else (-12.0, 12.0)
KX, KZ = (float(a[7]), float(a[8])) if len(a) > 8 else (-38.7, -135.5)      # Kamera x/z (Standard: Radomturm)
W = os.path.expanduser('~/drift/teufelsberg/fern/'); F = json.load(open(W + 'aus/fern.json'))
TX, TZ = -38.7, -135.5
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def bildmaterial(name, bild, r):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(W + 'aus/' + bild); t.interpolation = 'Cubic'
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 1.0
    return m
def uv_setzen(ob, r):
    me = ob.data
    if not me.uv_layers: me.uv_layers.new()
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    mw = np.array(ob.matrix_world); co = co @ mw[:3, :3].T + mw[:3, 3]
    li = np.zeros(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', li)
    x = co[li, 0]; z = -co[li, 1]
    u = (x - r['x0']) / (r['x1'] - r['x0']); v = 1 - (z - r['z0']) / (r['z1'] - r['z0'])
    me.uv_layers.active.data.foreach_set('uv', np.stack([u, v], 1).ravel())
def farbmaterial(name, attr):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    c = nt.nodes.new('ShaderNodeVertexColor'); c.layer_name = attr; nt.links.new(c.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .9; return m

MU = bildmaterial('umland', 'umland.jpg', F['rechtecke']['umland']); MW = bildmaterial('weit', 'weit.jpg', F['rechtecke']['weit'])
for datei in ('umland.glb', 'nah.glb', 'skyline.glb'):
    vorher = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=W + 'aus/' + datei)
    for ob in set(bpy.data.objects) - vorher:
        if ob.type != 'MESH': continue
        boden = ob.get('boden')
        if datei == 'skyline.glb' and ob.data.color_attributes:          # wie im Spiel: Skyline samt fernem Boden mit COLOR_0
            ob.data.materials.clear(); ob.data.materials.append(farbmaterial('farbe_' + ob.name, ob.data.color_attributes[0].name))
        elif boden in ('umland', 'weit'):
            uv_setzen(ob, F['rechtecke'][boden]); ob.data.materials.clear(); ob.data.materials.append(MU if boden == 'umland' else MW)
        elif ob.data.color_attributes:
            ob.data.materials.clear(); ob.data.materials.append(farbmaterial('farbe_' + ob.name, ob.data.color_attributes[0].name))

# Kartengebiet ±1024 als grobes Netz aus DOM1 (8 m), um den Turm herum auf das Plateau gekappt
H = np.nan_to_num(np.load(os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz'))['dom'], nan=60.)
H8 = H.reshape(500, 8, 500, 8).mean((1, 3))                      # 8-m-Blöcke (Blender hat kein scipy)
g = np.arange(-1024, 1025, 8.0); X, Z = np.meshgrid(g, g)
h = H8[np.clip(np.round((Z + 2249.5 - 3.5) / 8).astype(int), 0, 499), np.clip(np.round((X + 2599.5 - 3.5) / 8).astype(int), 0, 499)]
naehe = np.hypot(X - TX, Z - TZ) < 40; h[naehe] = np.minimum(h[naehe], 116.0)
y = h - 30.6 - (X * X + Z * Z) * F['erdkruemmung']['k']
n = len(g); verts = [(float(X.flat[i]), float(-Z.flat[i]), float(y.flat[i])) for i in range(n * n)]
faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
me = bpy.data.meshes.new('karte'); me.from_pydata(verts, [], faces); ob = bpy.data.objects.new('karte', me); sc.collection.objects.link(ob)
for p in me.polygons: p.use_smooth = True
uv_setzen(ob, F['rechtecke']['umland']); me.materials.append(MU)

# Fernsehturm (einfach): Schaft, Kugel, Antenne
ft = F['fernsehturm']; fx, fy, fz = ft['x'], ft['y'], ft['z']
grau = bpy.data.materials.new('turm'); grau.use_nodes = True; grau.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.55, .55, .55, 1)
def zyl(r1, r2, y0, y1):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r1, radius2=r2, depth=y1 - y0, location=(fx, -fz, fy + (y0 + y1) / 2))
    bpy.context.object.data.materials.append(grau)
zyl(8, 5, 0, 40); zyl(5, 4.6, 40, 203); zyl(4.6, 4.4, 228, 250); zyl(2.6, .2, 250, 368)
bpy.ops.mesh.primitive_uv_sphere_add(radius=16, location=(fx, -fz, fy + 213.8)); bpy.context.object.data.materials.append(grau)

# Licht, Himmel, Kamera
w = bpy.data.worlds.new('himmel'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (.62, .74, .92, 1); bg.inputs['Strength'].default_value = .8
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(55), 0, math.radians(200))); bpy.context.object.data.energy = 3.5
cam = bpy.data.cameras.new('pano'); cam.type = 'PANO'
try: cam.panorama_type = 'EQUIRECTANGULAR'
except Exception: cam.cycles.panorama_type = 'EQUIRECTANGULAR'
for k, v in (('latitude_min', LAT[0]), ('latitude_max', LAT[1]), ('longitude_min', LON[0]), ('longitude_max', LON[1])):
    try: setattr(cam, k, math.radians(v))
    except Exception: setattr(cam.cycles, k, math.radians(v))
cam.clip_start = 1; cam.clip_end = 40000
co = bpy.data.objects.new('pano', cam); sc.collection.objects.link(co); sc.camera = co
co.location = (KX, -KZ, Y); co.rotation_euler = (math.radians(90), 0, 0)      # Blick nach +Y = Norden
sc.render.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.use_denoising = False; sc.cycles.device = 'CPU'
sc.render.resolution_x = int(round(BREITE * (LON[1] - LON[0]) / 360)); sc.render.resolution_y = int(round(BREITE * (LAT[1] - LAT[0]) / 360)); sc.render.resolution_percentage = 100
sc.render.filepath = AUS; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
print('FERTIG', AUS)
