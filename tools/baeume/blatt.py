# Blender: rendert Laubbueschel je Art als Karte mit Alpha (nur Himmelslicht = Verschattung zwischen den Blaettern)
import bpy, numpy as np, math, os, sys
aus=os.path.expanduser('~/drift-berlin/baum/blatt'); os.makedirs(aus,exist_ok=True)
def umriss(art,n=72):
    th=np.linspace(-math.pi,math.pi,n,endpoint=False) # 0 = Blattspitze
    a=np.abs(th)
    if art=='linde':
        r=.52+.10*np.cos(a)+.05*np.cos(2*a); r+=.34*np.exp(-(a/.16)**2)+.10*np.exp(-(a/.5)**2)
        r-=.36*np.exp(-((a-math.pi)/.22)**2); r+=.018*np.sign(np.sin(th*26)); hell=[0,.75,1.5,2.2]
    else:
        lob={'ahorn':[(0,1.0),(.82,.95),(1.62,.72),(2.35,.42)],'platane':[(0,1.0),(.85,.88),(1.7,.6)]}[art]
        w=.27 if art=='ahorn' else .30
        r=np.full(n,.45 if art=='ahorn' else .42)
        for c,h in lob:
            r=np.maximum(r,(.45 if art=='ahorn' else .42)+(h-.42)*np.clip(1-np.abs(a-c)/w/1.9,0,1)**(1.15 if art=='ahorn' else .8))
        r-=.2*np.exp(-((a-math.pi)/.25)**2); r+=.03*np.sin(th*(19 if art=='ahorn' else 13)); hell=[c for c,_ in lob]
    ve=np.zeros(n)
    for h in hell: ve=np.maximum(ve,np.exp(-((a-h)/.06)**2))
    return np.c_[r*np.sin(th),r*np.cos(th)],ve
FARBE={'linde':((.085,.175,.028),.0),'ahorn':((.070,.150,.026),.0),'platane':((.115,.195,.040),.0)}
GR={'linde':.074,'ahorn':.080,'platane':.088}
def rot(v,ax,w):
    ax=ax/np.linalg.norm(ax); return v*math.cos(w)+np.cross(ax,v)*math.sin(w)+ax*np.dot(v,ax)*(1-math.cos(w))
def bau(art,seed):
    rg=np.random.default_rng(seed); V=[];F=[];C=[]
    uo,ve=umriss(art); n=len(uo)
    def blatt(p,ri,g):
        # Blattebene: Spitze ri, Flaeche grob zum Betrachter (-y) bzw. nach oben
        no=np.array([rg.normal(0,.55),-1+rg.normal(0,.35),rg.normal(.45,.45)]); no-=ri*np.dot(no,ri); no/=np.linalg.norm(no); q=np.cross(ri,no)
        b=len(V); f=np.array(FARBE[art][0])*np.exp(rg.normal(0,.17)); f=f*np.array([1+rg.normal(0,.13),1,1+rg.normal(0,.1)])
        fr=.28
        c0=p+ri*g*.35
        V.append(c0);C.append(f*1.25)
        for k,s in ((0,.5),(1,1.)):
            for i in range(n):
                x,y=uo[i]*s; z=-.18*(abs(x)**1.5)-.10*(y**2)*s+.02*math.sin(9*x)
                V.append(c0+(q*x+ri*y+no*z)*g); C.append(f*(1+.35*ve[i]*(1 if k==0 else .5))*(1 if k==0 else .93))
        for i in range(n):
            j=(i+1)%n; F.append((b,b+1+i,b+1+j)); F.append((b+1+i,b+1+n+i,b+1+n+j,b+1+j))
    def stiel(p0,p1,r0,r1):
        d=p1-p0; d/=np.linalg.norm(d)+1e-9; u=np.cross(d,[.3,1,.2]); u/=np.linalg.norm(u); w=np.cross(d,u); b=len(V)
        for p,r in ((p0,r0),(p1,r1)):
            for k in range(5): V.append(p+(u*math.cos(k*1.2566)+w*math.sin(k*1.2566))*r); C.append(np.array([.10,.075,.045]))
        for k in range(5): F.append((b+k,b+(k+1)%5,b+5+(k+1)%5,b+5+k))
    H=1.4
    def zweig(p,d,L,tiefe,r):
        st=max(3,int(L/.055)); s=L/st; seite=rg.choice([-1,1])
        for i in range(st):
            d=d+rg.normal(0,.07,3)+np.array([0,0,-.02*tiefe]); d/=np.linalg.norm(d); q=p+d*s; stiel(p,q,r*(1-i/st*.7),r*(1-(i+1)/st*.7)); p=q; t=(i+1)/st
            seite=-seite
            if tiefe<2 and t>(.0 if tiefe==0 else .2) and t<.93 and (tiefe==0 or i%2==0):
                q=rot(d,np.array([rg.normal(0,.5),1,rg.normal(0,.3)]),seite*rg.uniform(.6,1.05)); LL=(.60 if tiefe==0 else .24)*(1-.55*t)*rg.uniform(.75,1.2)
                zweig(p,q/np.linalg.norm(q),LL,tiefe+1,r*.5)
            if tiefe>0 or t>.75:
                for _ in range(3 if tiefe==2 and rg.random()<.5 else 2):
                    ri=rot(d,np.array([rg.normal(0,.6),1,rg.normal(0,.6)]),seite*rg.uniform(.5,1.3))+np.array([0,rg.normal(0,.25),-.28]); ri/=np.linalg.norm(ri)
                    blatt(p+ri*.02,ri,GR[art]*rg.uniform(.7,1.25))
    zweig(np.array([0,0,-.02]),np.array([rg.normal(0,.05),0,1.]),H*.83,0,.008)
    return np.array(V),F,np.array(C)
sc=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine='CYCLES'; sc.cycles.samples=64; sc.cycles.use_denoising=False
try:
    pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(d,'use',True) for d in pr.devices]; sc.cycles.device='GPU'
except Exception as e: print(e)
sc.render.film_transparent=True; sc.render.resolution_x=1280; sc.render.resolution_y=1364; sc.view_settings.view_transform='Standard'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=1.15
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=1.4; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); co.location=(0,-5,.7); co.rotation_euler=(math.pi/2,0,0); sc.camera=co
mat=bpy.data.materials.new('m'); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
o=nt.nodes.new('ShaderNodeOutputMaterial'); d=nt.nodes.new('ShaderNodeBsdfDiffuse'); t=nt.nodes.new('ShaderNodeBsdfTranslucent'); m=nt.nodes.new('ShaderNodeMixShader'); m.inputs[0].default_value=.3; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='col'
nt.links.new(at.outputs[0],d.inputs[0]); nt.links.new(at.outputs[0],t.inputs[0]); nt.links.new(d.outputs[0],m.inputs[1]); nt.links.new(t.outputs[0],m.inputs[2]); nt.links.new(m.outputs[0],o.inputs[0])
for art in ('linde','platane','ahorn'):
    for k in (0,1):
        V,F,C=bau(art,11+k*7+len(art)); 
        # in die Karte einpassen
        V[:,2]-=.05; V[:,0]-=(V[:,0].min()+V[:,0].max())/2; me=bpy.data.meshes.new('b'); me.from_pydata(V.tolist(),[],F); a=me.color_attributes.new('col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[C,np.ones(len(C))].ravel()); me.materials.append(mat)
        ob=bpy.data.objects.new('b',me); sc.collection.objects.link(ob); s=1.385/V[:,2].max(); sx=.645/abs(V[:,0]).max(); sx=min(max(sx,s*.75),s*1.3); s=min(s,sx*1.3); ob.scale=(sx,s,s)
        print(art,k,len(F),'Skala',s); sc.render.filepath=f'{aus}/{art}{k}.png'; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(ob)
