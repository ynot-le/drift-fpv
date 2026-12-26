# blender -b -P 50_kontrollbild.py -- <ausgabeordner> ; Kontrollansichten der Karte (Cycles)
import bpy,json,math,os,sys
from mathutils import Vector
K=os.path.expanduser('~/drift-berlin/');G=K+'out/karte/';FA=K+'out/fassaden/'
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=G+'gebaeude.glb')
BO=json.load(open(G+'boden/boden.json'))
def mat(name): 
    m=bpy.data.materials.new(name);m.use_nodes=True;return m,m.node_tree.nodes,m.node_tree.links
def bild(p,srgb=True):
    i=bpy.data.images.load(p,check_existing=True);i.colorspace_settings.name='sRGB' if srgb else 'Non-Color';return i
def bodenmat(k):
    b=BO[k];m,n,l=mat('boden_'+k);t=n.new('ShaderNodeTexImage');t.image=bild(G+'boden/'+b['datei']);t.extension='EXTEND'
    g=n.new('ShaderNodeNewGeometry');s=n.new('ShaderNodeSeparateXYZ');c=n.new('ShaderNodeCombineXYZ');l.new(g.outputs['Position'],s.inputs[0])
    for a,x0,x1,o in (('X',b['x0'],b['x1'],0),('Y',-b['z1'],-b['z0'],1)):
        r=n.new('ShaderNodeMapRange');r.clamp=False;r.inputs[1].default_value=x0;r.inputs[2].default_value=x1;l.new(s.outputs[a],r.inputs[0]);l.new(r.outputs[0],c.inputs[o])
    l.new(c.outputs[0],t.inputs[0]);p=n['Principled BSDF'];l.new(t.outputs[0],p.inputs['Base Color']);p.inputs['Roughness'].default_value=.9;return m
bm={k:bodenmat(k) for k in('fern','mitte','nah')}
FARB=dict(altbau=(.62,.55,.42),platte=(.6,.6,.58),glas=(.25,.33,.38),stein=(.55,.5,.43),band=(.5,.5,.5),ziegel=(.36,.14,.09))
def wandmat(st):
    m,n,l=mat('w_'+st);p=n['Principled BSDF'];vc=n.new('ShaderNodeVertexColor');mx=n.new('ShaderNodeMix');mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=1
    l.new(vc.outputs[0],mx.inputs[7]);f=FA+st+'_farbe.jpg'
    if os.path.exists(f):
        t=n.new('ShaderNodeTexImage');t.image=bild(f);l.new(t.outputs[0],mx.inputs[6])
        nt=n.new('ShaderNodeTexImage');nt.image=bild(FA+st+'_normal.jpg',False);nm=n.new('ShaderNodeNormalMap');l.new(nt.outputs[0],nm.inputs[1]);l.new(nm.outputs[0],p.inputs['Normal'])
        o=n.new('ShaderNodeTexImage');o.image=bild(FA+st+'_orm.jpg',False);q=n.new('ShaderNodeSeparateColor');l.new(o.outputs[0],q.inputs[0]);l.new(q.outputs[1],p.inputs['Roughness']);l.new(q.outputs[2],p.inputs['Metallic'])
    else:
        # Platzhalter: Fensterraster aus den UV (2 Achsen, 2 Geschosse)
        uv=n.new('ShaderNodeUVMap');br=n.new('ShaderNodeMapping');br.inputs['Scale'].default_value=(2,2,1);l.new(uv.outputs[0],br.inputs[0]);s=n.new('ShaderNodeSeparateXYZ');l.new(br.outputs[0],s.inputs[0]);ms=[]
        for a in'XY':
            fr=n.new('ShaderNodeMath');fr.operation='FRACT';l.new(s.outputs[a],fr.inputs[0]);c=n.new('ShaderNodeMath');c.operation='COMPARE';c.inputs[1].default_value=.5;c.inputs[2].default_value=.22 if a=='X' else .28;l.new(fr.outputs[0],c.inputs[0]);ms.append(c)
        k=n.new('ShaderNodeMath');k.operation='MULTIPLY';l.new(ms[0].outputs[0],k.inputs[0]);l.new(ms[1].outputs[0],k.inputs[1])
        w=n.new('ShaderNodeMix');w.data_type='RGBA';w.inputs[6].default_value=(*FARB[st],1);w.inputs[7].default_value=(.05,.07,.09,1);l.new(k.outputs[0],w.inputs[0]);l.new(w.outputs[2],mx.inputs[6]);p.inputs['Roughness'].default_value=.7
    l.new(mx.outputs[2],p.inputs['Base Color']);return m
wm={s:wandmat(s) for s in FARB}
for o in [o for o in sc.objects if o.type=='MESH']:
    s=o.name.split('__')[0];o.data.materials.clear();o.data.materials.append(bm[o.get('boden','fern')] if s=='dach' else wm[s[5:]])
for y,k in((-.06,'fern'),(-.03,'mitte'),(0,'nah')):
    b=BO[k];me=bpy.data.meshes.new(k);v=[(b['x0'],-b['z1'],y),(b['x1'],-b['z1'],y),(b['x1'],-b['z0'],y),(b['x0'],-b['z0'],y)];me.from_pydata(v,[],[(0,1,2,3)]);me.materials.append(bm[k]);ob=bpy.data.objects.new(k,me);sc.collection.objects.link(ob)
az,el=BO['sonne']['azimut'],BO['sonne']['hoehe'];L=bpy.data.lights.new('s','SUN');L.energy=4.2;L.angle=.01;L.color=(1,.94,.85);lo=bpy.data.objects.new('s',L);sc.collection.objects.link(lo)
a,e=math.radians(az),math.radians(el);lo.rotation_euler=Vector((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e))).to_track_quat('Z','Y').to_euler()
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.45,.62,.9,1);w.node_tree.nodes['Background'].inputs[1].default_value=.4
sc.render.engine='CYCLES';sc.cycles.samples=32;sc.cycles.use_denoising=True
try:
    pr=bpy.context.preferences.addons['cycles'].preferences;pr.compute_device_type='METAL';pr.get_devices()
    for d in pr.devices: d.use=True
    sc.cycles.device='GPU'
except Exception as x: print('CPU',x)
sc.view_settings.view_transform='AgX';sc.render.resolution_x=1440;sc.render.resolution_y=810;sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=88
c=bpy.data.cameras.new('c');c.clip_end=6000;co=bpy.data.objects.new('c',c);sc.collection.objects.link(co);sc.camera=co
ANS=dict(alex=((330,190,330),(20,15,-10),28),platz=((165,14,60),(0,25,-60),22),kma=((250,70,190),(900,5,350),28),altbau=((-250,110,-150),(-900,0,-420),30),uebersicht=((900,700,1300),(-100,0,0),30),bahn=((70,55,330),(-60,5,0),24),schlucht=((-420,45,-215),(-800,0,-330),24))
nur=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for k,(p,z,f) in ANS.items():
    if nur and k not in nur: continue
    P=Vector((p[0],-p[2],p[1]));Z=Vector((z[0],-z[2],z[1]));co.location=P;co.rotation_euler=(Z-P).to_track_quat('-Z','Y').to_euler();c.lens=f
    sc.render.filepath=G+'bild_'+k+'.jpg';
    try: bpy.ops.render.render(write_still=True)
    except RuntimeError: sc.cycles.device='CPU';bpy.ops.render.render(write_still=True)
