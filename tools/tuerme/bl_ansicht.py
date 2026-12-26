# Blender (Hintergrund): Kontrollbilder von felsen.glb mit dem Atlas. Aufruf:
# Blender -b --factory-startup -P bl_ansicht.py -- <felsen.glb> <atlas.png> <ausgabeordner> <stufe> [kamera...]
# kamera = name:x,y,z:zx,zy,zz in Spielkoordinaten (x Ost, y oben, z Süd)
import bpy, sys, math, mathutils
arg = sys.argv[sys.argv.index('--') + 1:]
GLB, ATLAS, AUS, STUFE = arg[:4]
kameras = arg[4:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
img = bpy.data.images.load(ATLAS)
mat = bpy.data.materials.new('fels'); mat.use_nodes = True; nt = mat.node_tree
bsdf = nt.nodes['Principled BSDF']; tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = 1.0
for o in list(bpy.context.scene.objects):
    if o.type != 'MESH': continue
    if not o.name.endswith('_' + STUFE): bpy.data.objects.remove(o); continue
    me = o.data; me.materials.clear(); me.materials.append(mat)
    uv = me.uv_layers[0]
    for d in uv.data: d.uv = (d.uv[0], 1 - d.uv[1])        # glTF-Import spiegelt v; die Datei hat v = 0 unten
sc = bpy.context.scene; sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'METAL'; prefs.get_devices()
for d in prefs.devices: d.use = d.type == 'METAL'
sc.cycles.device = 'GPU'; sc.cycles.samples = 24; sc.render.resolution_x = 1280; sc.render.resolution_y = 720
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.55, .7, .95, 1); sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .8
sonne = bpy.data.objects.new('sonne', bpy.data.lights.new('sonne', 'SUN')); sc.collection.objects.link(sonne)
sonne.data.energy = 4.0
# Sonne aus Südost, 50° hoch (Blender: +Y = Nord)
az, h = math.radians(150), math.radians(50)
richtung = mathutils.Vector((math.sin(az) * math.cos(h), math.cos(az) * math.cos(h), math.sin(h)))
sonne.rotation_euler = richtung.to_track_quat('Z', 'Y').to_euler()
# Boden als graue Ebene
bpy.ops.mesh.primitive_plane_add(size=2000, location=(1500, 300, 120))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 24
for k in kameras:
    name, p, z = k.split(':'); p = [float(v) for v in p.split(',')]; z = [float(v) for v in z.split(',')]
    cam.location = (p[0], -p[2], p[1]); ziel = mathutils.Vector((z[0], -z[2], z[1]))
    cam.rotation_euler = (ziel - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{AUS}/{name}_{STUFE}.png'; bpy.ops.render.render(write_still=True)
    print('Bild', sc.render.filepath)
