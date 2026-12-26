# Blender -b -P station_kontrolle.py -- <fertig> <ausgabe_praefix>
# Kontrollbild je Stationsstil: Quader in Gebaeudegroesse mit den Spieltexturen (farbe/normal/orm), Sonne wie karte.json
# (Azimut 144,5 Grad, Hoehe 47,5 Grad), Hausfarbe (COLOR_0) wie im Spiel nur auf rauen Flaechen (Rauheit .45 bis .68).
# Ausgabe: <praefix>_station_beton.jpg, _station_blech.jpg (silbern wie der britische Turm und dunkelblau wie die Flachbauten), _station_putz.jpg
import bpy, sys, math, json, mathutils
F, aus = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
J = json.load(open(F + '/fassaden.json'))

def mat(s, ton):
    m = bpy.data.materials.new(f'{s}{ton}'); m.use_nodes = True; nt = m.node_tree; n = nt.nodes; L = nt.links.new
    b = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    def t(k, cs):
        i = n.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(f'{F}/{s}_{k}.jpg', check_existing=True); i.image.colorspace_settings.name = cs; return i
    f, o, q = t('farbe', 'sRGB'), t('orm', 'Non-Color'), t('normal', 'Non-Color')
    sp = n.new('ShaderNodeSeparateColor'); nm = n.new('ShaderNodeNormalMap'); L(o.outputs[0], sp.inputs[0])
    mr = n.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs[1].default_value = .45; mr.inputs[2].default_value = .68; L(sp.outputs[1], mr.inputs[0])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (1, 1, 1, 1); mx.inputs[7].default_value = (*ton, 1); L(mr.outputs[0], mx.inputs[0])
    mu = n.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; L(f.outputs[0], mu.inputs[6]); L(mx.outputs[2], mu.inputs[7])
    L(mu.outputs[2], b.inputs['Base Color']); L(sp.outputs[1], b.inputs['Roughness']); L(sp.outputs[2], b.inputs['Metallic']); L(q.outputs[0], nm.inputs['Color']); L(nm.outputs[0], b.inputs['Normal'])
    return m

def haus(x, y, bx, by, h, s, ton=(1, 1, 1)):
    v = []; f = []; u = []; k = [(x, y), (x + bx, y), (x + bx, y + by), (x, y + by)]; w = 0; bm, hm = J[s]['breite_m'], J[s]['hoehe_m']
    for i in range(4):
        p, q = k[i], k[(i + 1) % 4]; l = math.dist(p, q); j = len(v); v += [(*p, -.3), (*q, -.3), (*q, h), (*p, h)]; f.append((j, j + 1, j + 2, j + 3))
        u += [(w / bm, -.3 / hm), ((w + l) / bm, -.3 / hm), ((w + l) / bm, h / hm), (w / bm, h / hm)]; w += l
    me = bpy.data.meshes.new(s); me.from_pydata(v, [], f); uv = me.uv_layers.new(); uv.data.foreach_set('uv', [c for p in u for c in p]); me.materials.append(mat(s, ton))
    sc.collection.objects.link(bpy.data.objects.new(s, me))
    d = bpy.data.meshes.new('d'); d.from_pydata([(*p, h) for p in k], [], [(0, 1, 2, 3)]); g = bpy.data.materials.new('d'); g.use_nodes = True
    next(x for x in g.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs[0].default_value = (.12, .12, .115, 1); d.materials.append(g); sc.collection.objects.link(bpy.data.objects.new('d', d))
    return (x + bx / 2, y + by / 2, h / 2), (bx, by, h)

HAEUSER = {'station_beton': haus(0, 0, 40, 25, 19.4, 'station_beton'),
           'station_blech_silber': haus(150, 0, 16, 16, 13, 'station_blech', (1.02, 1.03, 1.05)),
           'station_blech_blau': haus(300, 0, 45, 30, 14.6, 'station_blech', (.16, .22, .36)),
           'station_putz': haus(450, 0, 34, 14, 6.5, 'station_putz')}
g = bpy.data.meshes.new('b'); g.from_pydata([(-500, -500, 0), (1000, -500, 0), (1000, 500, 0), (-500, 500, 0)], [], [(0, 1, 2, 3)]); m = bpy.data.materials.new('b'); m.use_nodes = True
next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs[0].default_value = (.09, .095, .07, 1); g.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('b', g))
# Sonne aus karte.json: Azimut von Norden (+Y) im Uhrzeigersinn, Osten = +X
A, E = math.radians(144.5), math.radians(47.5); zur = mathutils.Vector((math.sin(A) * math.cos(E), math.cos(A) * math.cos(E), math.sin(E)))
ld = bpy.data.lights.new('sonne', 'SUN'); ld.energy = 4.2; ld.angle = math.radians(.6); lo = bpy.data.objects.new('sonne', ld); sc.collection.objects.link(lo)
lo.rotation_euler = (-zur).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND'); bg.inputs[0].default_value = (.42, .52, .7, 1); bg.inputs[1].default_value = .9
cam = bpy.data.cameras.new('c'); cam.clip_end = 3000; o = bpy.data.objects.new('c', cam); sc.collection.objects.link(o); sc.camera = o
sc.render.engine = 'CYCLES'; c = sc.cycles; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); c.device = 'GPU'; c.samples = 80; c.use_denoising = True
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -.6
def bild(pos, ziel, fov, datei, b=1600, h=900):
    o.location = pos; o.rotation_euler = (mathutils.Vector(ziel) - mathutils.Vector(pos)).to_track_quat('-Z', 'Y').to_euler(); cam.angle = math.radians(fov)
    sc.render.resolution_x = b; sc.render.resolution_y = h; sc.render.filepath = datei; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
    bpy.ops.render.render(write_still=True)
for name, ((cx, cy, cz), (bx, by, hh)) in HAEUSER.items():
    # Blick von Suedost (Sonnenseite) schraeg auf die Ecke, Drohnenhoehe etwa 1,5 m bis halbe Hausehoehe
    d = max(bx, by, hh * 1.6) * 1.05; pos = (cx + bx / 2 + d * .55, cy - by / 2 - d * .95, 1.8 + hh * .35)
    bild(pos, (cx + bx * .12, cy - by * .1, hh * .42), 62, f'{aus}_{name}.jpg')
