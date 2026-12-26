# Blender: Fernbilder (Farbe+Alpha, Normalen im Kameraraum) aus den nahen Baeumen
import bpy, numpy as np, os, math
B=os.path.expanduser('~/drift-berlin/baum'); os.makedirs(B+'/imp',exist_ok=True); Z=np.load(B+'/netze.npz'); KA=256; RAHMEN=1.14
EL=[4,26,48,76]
sc=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine='CYCLES'; sc.cycles.samples=48; sc.cycles.use_denoising=False; sc.cycles.transparent_max_bounces=64; sc.cycles.pixel_filter_type='BOX'
sc.cycles.device='CPU'
sc.render.film_transparent=True; sc.render.resolution_x=sc.render.resolution_y=KA; sc.view_settings.view_transform='Raw'; sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_mode='RGBA'
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=RAHMEN; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
img=bpy.data.images.load(B+'/atlas.png')
def mat(normal):
    m=bpy.data.materials.new('m'); m.use_nodes=True; n=m.node_tree; n.nodes.clear(); L=n.links.new
    o=n.nodes.new('ShaderNodeOutputMaterial'); e=n.nodes.new('ShaderNodeEmission'); t=n.nodes.new('ShaderNodeBsdfTransparent'); x=n.nodes.new('ShaderNodeMixShader'); i=n.nodes.new('ShaderNodeTexImage'); i.image=img; g=n.nodes.new('ShaderNodeMath'); g.operation='GREATER_THAN'; g.inputs[1].default_value=.42
    L(i.outputs[1],g.inputs[0]); L(g.outputs[0],x.inputs[0]); L(t.outputs[0],x.inputs[1]); L(e.outputs[0],x.inputs[2]); L(x.outputs[0],o.inputs[0])
    a=n.nodes.new('ShaderNodeAttribute'); a.attribute_name='nrm' if normal else 'col'
    if normal: L(a.outputs[1],e.inputs[0])
    else:
        v=n.nodes.new('ShaderNodeVectorMath'); v.operation='MULTIPLY'; L(a.outputs[1],v.inputs[0]); L(i.outputs[0],v.inputs[1]); L(v.outputs[0],e.inputs[0])
    return m
mf,mn=mat(0),mat(1)
for ai,art in enumerate(('linde','platane','ahorn')):
    p,no,uv,c,f=[Z[f'{art}_nah__{i}'] for i in range(5)]
    um=lambda v:np.c_[v[:,0],-v[:,2],v[:,1]]  # glTF -> Blender
    me=bpy.data.meshes.new(art); me.from_pydata(um(p).tolist(),[],f.tolist()); ul=me.uv_layers.new(name='u'); ul.data.foreach_set('uv',np.c_[uv[:,0],1-uv[:,1]][f.ravel()].ravel())
    for n,w in (('col',c),('nrm',no/np.linalg.norm(no,axis=1,keepdims=True)*.5+.5)):
        a=me.color_attributes.new(n,'FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[w,np.ones(len(w))].ravel())
    ob=bpy.data.objects.new(art,me); sc.collection.objects.link(ob)
    for e,el in enumerate(EL):
        for k in range(4):
            E=math.radians(el); A=k*math.pi/2 # Richtung Baum->Kamera in glTF: (cosE sinA, sinE, cosE cosA)
            d=np.array([math.cos(E)*math.sin(A),-math.cos(E)*math.cos(A),math.sin(E)]); co.location=(np.array([0,0,.5])+d*6).tolist(); co.rotation_euler=(math.pi/2-E,0,A)
            for n,m in (('f',mf),('n',mn)):
                me.materials.clear(); me.materials.append(m); sc.render.filepath=f'{B}/imp/{n}_{ai*16+e*4+k}.exr'; bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ob)
