# Blender -b -P kontrolle.py -- <fertig> <bild.png> <abstand> [azimut]
# Alle sechs Stile als texturierte Quader mit schraeger Sonne; nur die Spieltexturen, keine Geometrie.
import bpy,sys,math,json
F,aus,D=sys.argv[sys.argv.index('--')+1:][:3]; D=float(D)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
J=json.load(open(F+'/fassaden.json')); S=['platte','glas','stein','altbau','band','ziegel']
def mat(s):
    m=bpy.data.materials.new(s); nt=m.node_tree or (setattr(m,'use_nodes',True) or m.node_tree); n=nt.nodes; L=nt.links.new; b=n.get('Principled BSDF') or next(x for x in n if x.type=='BSDF_PRINCIPLED')
    def t(k,cs):
        i=n.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(f'{F}/{s}_{k}.jpg'); i.image.colorspace_settings.name=cs; return i
    f,o,q=t('farbe','sRGB'),t('orm','Non-Color'),t('normal','Non-Color'); sp=n.new('ShaderNodeSeparateColor'); nm=n.new('ShaderNodeNormalMap')
    L(f.outputs[0],b.inputs['Base Color']); L(o.outputs[0],sp.inputs[0]); L(sp.outputs[1],b.inputs['Roughness']); L(sp.outputs[2],b.inputs['Metallic']); L(q.outputs[0],nm.inputs['Color']); L(nm.outputs[0],b.inputs['Normal']); return m
def haus(x,y,b,t,h,s):
    v=[];f=[];u=[]; k=[(x,y),(x+b,y),(x+b,y+t),(x,y+t)]; w=0; bm,hm=J[s]['breite_m'],J[s]['hoehe_m']
    for i in range(4):
        p,q=k[i],k[(i+1)%4]; l=math.dist(p,q); j=len(v); v+=[(*p,0),(*q,0),(*q,h),(*p,h)]; f.append((j,j+1,j+2,j+3)); u+=[(w/bm,0),((w+l)/bm,0),((w+l)/bm,h/hm),(w/bm,h/hm)]; w+=l
    me=bpy.data.meshes.new(s); me.from_pydata(v,[],f); uv=me.uv_layers.new(); uv.data.foreach_set('uv',[c for p in u for c in p]); me.materials.append(mat(s)); sc.collection.objects.link(bpy.data.objects.new(s,me))
    d=bpy.data.meshes.new('d'); d.from_pydata([(*p,h) for p in k],[],[(0,1,2,3)]); g=bpy.data.materials.new('d'); g.diffuse_color=(.3,.3,.3,1); d.materials.append(g); sc.collection.objects.link(bpy.data.objects.new('d',d))
nah=D<60
for i,s in enumerate(S):
    b=J[s]['breite_m']*(1 if nah else 1.5); col=i%3; row=i//3
    if nah: haus((i-2.95)*21.5,0,20.5,14,J[s]['hoehe_m']*1.25,s)
    else: haus((i-3)*37+2,(i%2)*6,35,14,J[s]['hoehe_m']*(1.5 if i%2 else 2),s)
g=bpy.data.meshes.new('b'); g.from_pydata([(-500,-500,0),(500,-500,0),(500,500,0),(-500,500,0)],[],[(0,1,2,3)]); m=bpy.data.materials.new('b'); m.use_nodes=True; next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED').inputs[0].default_value=(.16,.16,.155,1); g.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('b',g))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; sky=nt.nodes.new('ShaderNodeTexSky')
sky.sun_elevation=math.radians(33); sky.sun_rotation=math.radians(112); sky.sun_disc=True
bg=next(x for x in nt.nodes if x.type=='BACKGROUND'); nt.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.16
cam=bpy.data.cameras.new('c'); cam.clip_end=3000; o=bpy.data.objects.new('c',cam); sc.collection.objects.link(o); sc.camera=o
sc.render.engine='CYCLES'; c=sc.cycles; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); c.device='GPU'; c.samples=96; c.use_denoising=True
sc.view_settings.view_transform='AgX'; sc.view_settings.exposure=-1.15
import mathutils
def bild(pos,ziel,fov,datei,b=1600,h=740):
    o.location=pos; o.rotation_euler=(mathutils.Vector(ziel)-mathutils.Vector(pos)).to_track_quat('-Z','Y').to_euler(); cam.angle=math.radians(fov); sc.render.resolution_x=b; sc.render.resolution_y=h; sc.render.filepath=datei; sc.render.image_settings.file_format='JPEG'; bpy.ops.render.render(write_still=True)
if nah:
    bild((-34,-30,11),(-30,0,10.5),88,aus+'_a.jpg'); bild((34,-30,11),(30,0,10.5),88,aus+'_b.jpg')
else: bild((-72,-100,24),(-58,0,14),68,aus+'_a.jpg'); bild((72,-100,24),(58,0,14),68,aus+'_b.jpg')
