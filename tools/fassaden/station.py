# Blender -b -P station.py -- <stil> <ausgabeordner>     stil: station_beton | station_blech | station_putz | station_skelett
# Fassadenmodule der Abhoerstation Teufelsberg nach Fotos vom Ort (Poly Haven teufelsberg_*, CC0; Commons).
# Gleiches Verfahren wie tools/fassaden/modell.py: 3D-Modul bauen, orthografisch Datenkanaele (Albedo, Material, Normale)
# und Himmelslicht rendern; station_textur.py setzt daraus farbe/normal/orm (1024, nahtlos) samt Verwitterung und Graffiti zusammen.
# x = entlang der Wand, z = hoch, -y = nach aussen. Wandflaeche bei y = 0. Modul 20 x 20 m, ein "Geschoss" (Graffiti nur unten).
import bpy, sys, math, random, json, os, time
import numpy as np
stil, aus = sys.argv[sys.argv.index('--')+1:][:2]
R = random.Random({'station_beton': 91, 'station_blech': 92, 'station_putz': 93, 'station_skelett': 94}[stil])
PUTZ,BETON,FUGE,ALU,RAHMEN,STEIN,ZIEGEL,BLECH,STOFF,INNEN,EMAIL,GLAS,STUCK,LAMELLE,GRUEN,ROST = range(1,17)
def lin(c): return tuple(((v/255)/12.92 if v/255<=.04045 else ((v/255+.055)/1.055)**2.4) for v in c)

class Netz:
    def __init__(s): s.v=[];s.f=[];s.m=[];s.c=[];s.uv=[]
    def quad(s,p,mid,col,rnd=None,rnd2=None,uv=((0,0),(1,0),(1,1),(0,1))):
        i=len(s.v); s.v+=p; s.f.append(tuple(range(i,i+len(p))))
        s.m.append((mid/32, R.random() if rnd is None else rnd, R.random() if rnd2 is None else rnd2))
        s.c.append(lin(col)); s.uv.append(uv if len(p)==4 else [(0,0)]*len(p))
fest, glas = Netz(), Netz()
def flaeche(x0,x1,z0,z1,y,mid,col,n=fest,**k):
    n.quad([(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)],mid,col,**k)
def box(x0,x1,z0,z1,y0,y1,mid,col,fase=0,n=fest):
    r,r2=R.random(),R.random(); f=fase
    flaeche(x0+f,x1-f,z0+f,z1-f,y0,mid,col,n,rnd=r,rnd2=r2)
    a=[(x0+f,y0,z0+f),(x1-f,y0,z0+f),(x1-f,y0,z1-f),(x0+f,y0,z1-f)]
    b=[(x0,y0+f,z0),(x1,y0+f,z0),(x1,y0+f,z1),(x0,y0+f,z1)]
    c=[(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)]
    for p,q in ((a,b),(b,c)):
        if p is a and f==0: continue
        for i in range(4):
            j=(i+1)%4; n.quad([p[i],p[j],q[j],q[i]],mid,col,rnd=r,rnd2=r2)
def ohne(rect,loecher):
    """Rechteck minus Loecher als Teilrechtecke"""
    x0,x1,z0,z1=rect
    L=[h for h in loecher if h[0]<x1-1e-6 and h[1]>x0+1e-6 and h[2]<z1-1e-6 and h[3]>z0+1e-6]
    if not L: return [rect]
    zs=sorted({z0,z1,*[min(max(v,z0),z1) for h in L for v in h[2:]]}); out=[]
    for a,b in zip(zs,zs[1:]):
        x=x0
        for h in sorted(h for h in L if h[2]<b-1e-6 and h[3]>a+1e-6):
            if h[0]>x+1e-6: out.append((x,h[0],a,b))
            x=max(x,h[1])
        if x<x1-1e-6: out.append((x,x1,a,b))
    return out
def wand(x0,x1,z0,z1,y,loecher,mid,col,r=None):
    r=R.random() if r is None else r
    for a,b,c,d in ohne((x0,x1,z0,z1),loecher): flaeche(a,b,c,d,y,mid,col,rnd=r,rnd2=r)
def platten(W,H,sx,sz,versatz,fuge,loecher,mid,col,fcol,tiefe=.015,farbe=None,x0=0,z0=0,y=0):
    wand(x0,x0+W,z0,z0+H,y+tiefe,loecher,FUGE,fcol)
    for j in range(round(H/sz)):
        o=(versatz*sx if j%2 else 0); i0=-1 if o else 0
        for i in range(i0,round(W/sx)):
            a=max(x0,x0+i*sx+o); b=min(x0+W,x0+(i+1)*sx+o)
            q=random.Random(f'{stil}/{x0:.2f}/{z0:.2f}/{i%round(W/sx)}/{j}'); r,r2=q.random(),q.random()
            f=fuge/2; c=farbe(r,r2) if farbe else col
            xa=a if (i<0) else a+f; xb=b if (o and i==round(W/sx)-1) else b-f
            for p in ohne((xa,xb,z0+j*sz+f,z0+(j+1)*sz-f),loecher):
                flaeche(*p,y,mid,c,rnd=r,rnd2=r2)
def laibung(h,y0,y1,s,mid,col):
    x0,x1,z0,z1=h; i=(x0+s,x1-s,z0+s,z1-s)
    a=[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)]
    b=[(i[0],y1,i[2]),(i[1],y1,i[2]),(i[1],y1,i[3]),(i[0],y1,i[3])]
    for k in range(4):
        j=(k+1)%4; fest.quad([a[k],a[j],b[j],b[k]],mid,col,rnd=.5,rnd2=.5)
    return i
def ziegelfarbe(a,b,c,d):
    def f(r,r2):
        q=a if r<.5 else b if r<.78 else c if r<.95 else d; e=(r2-.5)*18; return (q[0]+e,q[1]+e*.7,q[2]+e*.6)
    return f
def tuer(h,col,tief=.14):
    """Stahltuer mit Zarge, leicht eingerueckt, zwei Fuellungen"""
    x0,x1,z0,z1=h; laibung(h,0,tief,.0,BETON,(120,118,112))
    box(x0-.05,x0+.02,z0,z1+.05,-.02,tief,ROST,(96,72,56),.005); box(x1-.02,x1+.05,z0,z1+.05,-.02,tief,ROST,(96,72,56),.005); box(x0-.05,x1+.05,z1-.02,z1+.05,-.02,tief,ROST,(96,72,56),.005)
    flaeche(x0+.02,x1-.02,z0,z1-.02,tief,BLECH,col)
    for zz in (z0+.25,z0+1.25):
        box(x0+.12,x1-.12,zz,zz+.85,tief-.012,tief,BLECH,tuple(v*.92 for v in col),.004)
    box(x1-.2,x1-.1,z0+1.0,z0+1.06,tief-.06,tief,ALU,(120,120,118),.005)
def rost_rohr(x,z0,z1,d=.1,vor=.12):
    box(x-d/2,x+d/2,z0,z1,-vor,-vor+d,ROST,(112,74,52),.02)
    z=z0+.6
    while z<z1-.2: box(x-d/2-.03,x+d/2+.03,z,z+.05,-vor-.01,0,ROST,(98,66,48),.005); z+=1.8

# ------------------------------------------------------------------ Stile
def beton():
    """Sichtbeton der Stationsbauten: Schaltafeln 2,5 x 1,25 m mit Ankerloechern, Stuetzen alle 4 m,
    Deckenbaender alle 4 m, Kabeltrasse und Rohre aus Stahl (Rostquellen), eine Stahltuer."""
    W,H,g=20.,20.,4.; be=(156,153,146); fug=(78,76,72)
    def farbe(r,r2): d=(r-.5)*9; w=(r2-.5)*4; return (be[0]+d+w,be[1]+d,be[2]+d-w*1.2)
    t=(13.0,14.3,0,2.35); git=(5.4,6.6,9.3,10.1)
    platten(W,H,2.5,1.25,0,.014,[t,git],BETON,be,fug,.012,farbe)
    for j in range(round(H/1.25)):                       # Ankerloecher der Schalung
        for i in range(round(W/2.5)):
            for ax,az in ((.4,.32),(2.1,.32),(.4,.93),(2.1,.93)):
                x=i*2.5+ax; z=j*1.25+az
                if any(h[0]-.1<x<h[1]+.1 and h[2]-.1<z<h[3]+.1 for h in (t,git)): continue
                box(x-.018,x+.018,z-.018,z+.018,-.001,.02,FUGE,(58,56,54))
    for k in range(5):                                   # Stuetzen und Deckenbaender (Rohbaustruktur scheint durch)
        x=k*4.; box(x-.3,x+.3,0,H,-.06,0,BETON,(166,163,156),.012)
        z=k*g+g-.42; box(0,W,z,z+.42,-.08,0,BETON,(170,167,160),.01)
        box(0,W,z-.02,z,-.085,-.06,BETON,(120,118,112))  # Tropfkante
    box(0,W,2.92,3.0,-.16,-.04,ROST,(118,78,54),.004)   # Kabeltrasse mit Konsolen
    for k in range(10): x=k*2.+.7; box(x-.03,x+.03,2.82,3.0,-.16,0,ROST,(104,70,50))
    rost_rohr(17.3,0,H); rost_rohr(2.6,3.0,H,.08,.1)
    x0,x1,z0,z1=git; laibung(git,0,.1,0,BETON,(120,118,112)); flaeche(x0,x1,z0,z1,.3,INNEN,(28,28,28))   # Lueftungsgitter
    for k in range(8): zz=z0+.05+k*.1; fest.quad([(x0,.02,zz),(x1,.02,zz),(x1,.07,zz+.06),(x0,.07,zz+.06)],ROST,(110,76,56),rnd=.5,rnd2=.5)
    tuer(t,(98,104,100))
    return W,H,5,1

def blech():
    """Trapezblech-Verkleidung: Tafeln 1 m breit, 6,67 m lang, Rippen alle 0,25 m, Schrauben, Wassernasen an den Stoessen,
    Beulen und einzelne fehlende Tafeln mit rostiger Unterkonstruktion dahinter."""
    W,H=20.,20.; hell=(182,186,188); n_row=3; lz=H/n_row
    flaeche(0,W,0,H,.26,BETON,(62,62,60))                # Wand hinter der Verkleidung
    for k in range(10): z=k*2.+.9; box(0,W,z,z+.1,.06,.2,ROST,(112,76,54),.005)                 # Riegel
    fehlt={(4,1),(13,2),(14,2),(17,0)}
    beulen=[(R.uniform(0,W),R.uniform(0,H),R.uniform(.25,.8),R.uniform(.012,.035)) for _ in range(26)]
    def beule(x,z):
        s=0.
        for bx,bz,r,t in beulen:
            for ox in (-W,0,W):
                for oz in (-H,0,H):
                    d=math.hypot(x-bx-ox,z-bz-oz)
                    if d<r: s+=t*(.5+.5*math.cos(math.pi*d/r))
        return s
    prof=[(0,0.),(.09,0.),(.115,-.036),(.215,-.036),(.24,0.),(.25,0.)]
    for i in range(20):
        for j in range(n_row):
            if (i,j) in fehlt:
                box(i+.02,i+.98,j*lz+.3,j*lz+.32,-.04,.06,ROST,(120,80,56))                     # abgerissene Halter
                continue
            q=random.Random(f'{stil}/{i}/{j}'); r,r2=q.random(),q.random(); col=tuple(v*(.95+.08*r) for v in hell)
            z0=j*lz; z1=(j+1)*lz+.04; zs=np.linspace(z0,z1,15); vor=-.004*(j%2)
            for p in range(4):
                for (xa,ya),(xb,yb) in zip(prof,prof[1:]):
                    xa_,xb_=i+p*.25+xa,i+p*.25+xb
                    for za,zb in zip(zs,zs[1:]):
                        fest.quad([(xa_,ya+vor+beule(xa_,za),za),(xb_,yb+vor+beule(xb_,za),za),(xb_,yb+vor+beule(xb_,zb),zb),(xa_,ya+vor+beule(xa_,zb),zb)],BLECH,col,rnd=r,rnd2=r2)
            for zz in (z0+.12,z0+lz/2,z0+lz-.1):                                                   # Schrauben in den Tiefsicken
                for p in range(4): x=i+p*.25+.045; box(x-.008,x+.008,zz-.008,zz+.008,-.008,.002,ALU,(150,150,146))
        if True:
            for j in range(n_row): z=j*lz; box(0,W,z-.015,z+.035,-.05,-.004,BLECH,tuple(v*.9 for v in hell),.004)   # Wassernase am Stoss
    return W,H,10,1

def putz():
    """Heller, verschmutzter Putz der Flachbauten: Sockel, Abplatzungen mit Ziegel darunter, Stahltuer, vergittertes Fenster,
    zwei zugemauerte Fenster im Obergeschoss, Fallrohr."""
    W,H=20.,20.; p=(212,206,194); zf=ziegelfarbe((150,82,62),(134,70,54),(166,100,76),(112,64,52))
    ab=[(2.1,3.5,4.9,5.8),(11.4,13.9,.55,1.7),(16.0,16.9,9.0,10.5),(6.6,8.8,13.2,14.0),(18.2,19.4,2.8,3.4)]
    t=(8.6,9.8,0,2.25); f=(15.0,16.2,2.7,3.5); zu=[(3.0,4.4,6.6,7.9),(12.0,13.4,6.6,7.9)]
    for x0,x1,z0,z1 in ab+zu: platten(x1-x0,z1-z0,.25,.075,.5,.01,[],ZIEGEL,(150,80,60),(176,170,156),.008,zf,x0,z0,.016 if (x0,x1,z0,z1) in ab else .1)
    wand(0,W,.45,H,0,ab+[t,f]+zu,PUTZ,p)
    for x0,x1,z0,z1 in ab:                                                                         # Bruchkante des Putzes
        laibung((x0,x1,z0,z1),0,.016,0,PUTZ,tuple(v*.9 for v in p))
    for h in zu: laibung(h,0,.1,0,PUTZ,tuple(v*.88 for v in p)); box(h[0]-.05,h[1]+.05,h[2]-.06,h[2],-.03,0,BETON,(150,148,142))
    for q in ohne((0,W,0,.45),[t]): box(*q,-.025,0,PUTZ,(168,163,154))                             # Sockel
    tuer(t,(70,84,90))
    x0,x1,z0,z1=f; laibung(f,0,.2,0,PUTZ,tuple(v*.88 for v in p)); flaeche(x0,x1,z0,z1,.35,INNEN,(24,24,24))
    for k in range(6): x=x0+.1+k*(x1-x0-.2)/5; box(x-.012,x+.012,z0,z1,.05,.075,ROST,(92,64,48))
    box(x0-.06,x1+.06,z0-.07,z0,-.05,0,BETON,(150,148,142))
    rost_rohr(19.6,0,H,.11,.14)
    return W,H,4,1

def stab(p,q,b,h,zo,mid,col):
    """waagrechter Traeger unter einer Decke von p nach q (x,y), Breite b, Hoehe h, Oberkante zo"""
    dx,dy=q[0]-p[0],q[1]-p[1]; l=math.hypot(dx,dy); nx,ny=-dy/l*b/2,dx/l*b/2; zu=zo-h; r=R.random()
    A=(p[0]+nx,p[1]+ny); B=(q[0]+nx,q[1]+ny); C=(q[0]-nx,q[1]-ny); D=(p[0]-nx,p[1]-ny)
    fest.quad([(*A,zu),(*B,zu),(*C,zu),(*D,zu)],mid,col,rnd=r,rnd2=r)
    for P_,Q_ in ((A,B),(C,D)): fest.quad([(*P_,zu),(*Q_,zu),(*Q_,zo),(*P_,zo)],mid,col,rnd=r,rnd2=r)

# Hoehen des Hauptbaus ueber dem Wandbezug (unteres Zehntel des Gelaendes am Fuss, gebaeude_bauen.py), nach Commons 2022 (Abhoerstation 2)
# und Poly Haven teufelsberg_ground_1/_inner: Decke 1 4,7-5,3, Decke 2 9,9-10,4, Dachdecke 14,95-15,35, Bruestung bis 17,25, Abdeckung bis 17,4
SK_DECKEN=((4.7,5.3),(9.9,10.4),(14.95,15.35)); SK_OBEN=17.4
def skelett():
    """Hauptbau (Teil bWqZ2w): Erdgeschoss geschlossen (helles Mauerwerk, die Wandbilder setzt station_skelett_textur.py auf),
    darueber zwei offene Geschosse als Stahlskelett: Deckenkanten, rostrote Randtraeger, Gitterstuetzen alle 5 m vor der Fassade,
    Gelaender, dunkles Inneres mit Unterzuegen, Kreuzverbaenden, Innenstuetzen, bemalten Trennwaenden und Rueckwand; oben die
    Bruestung (dunkelblau, Schrift in der Textur) mit Abdeckung. Modul 20 m breit, 17,5 m hoch (nur waagrecht gekachelt)."""
    W,H,T=20.,17.5,13.
    be=(152,150,144); boden=(132,128,120); unter=(150,146,136); rost=(132,50,34); traeger=(104,48,36); weiss=(200,200,194); gel=(118,120,122)
    zf=lambda r,r2:(184+(r-.5)*26+(r2-.5)*10,170+(r-.5)*22,164+(r-.5)*20-(r2-.5)*8)                       # Bloecke rosa-grau
    platten(W,4.7,.49,.245,.5,.012,[],STEIN,(184,170,164),(150,146,140),.01,zf)
    for z0,z1 in SK_DECKEN:                                                                           # Decken: Kante, Boden, Untersicht
        flaeche(0,W,z0,z1,-.06,BETON,be)
        if z1<15: fest.quad([(0,-.06,z1),(W,-.06,z1),(W,T,z1),(0,T,z1)],INNEN,boden)
        if z0>5: fest.quad([(0,T,z0),(W,T,z0),(W,-.06,z0),(0,-.06,z0)],INNEN,unter)
    for (zb,zd),(zc,_) in zip(SK_DECKEN,SK_DECKEN[1:]):
        box(0,W,zc-.42,zc,-.04,.32,ROST,rost,.01)                                                     # Randtraeger unter der Deckenkante
        for k in range(4):                                                                            # Unterzuege quer, Laengstraeger, Kreuzverbaende
            x=2.5+5*k; stab((x,.35),(x,T),.3,.55,zc,INNEN,traeger)
            stab((x,.35),(x+5,4.6),.16,.3,zc,INNEN,traeger); stab((x+5,.35),(x,4.6),.16,.3,zc,INNEN,traeger)
        for y in (4.6,8.8): stab((0,y),(W,y),.22,.4,zc,INNEN,traeger)
        for k in range(4):                                                                            # Innenstuetzen
            x=2.5+5*k
            for y in (6.5,12.):
                box(x-.17,x+.17,zd,zc-.4,y-.17,y+.17,INNEN,(116,50,36),.01)
        flaeche(0,W,zd,zc,T,STOFF,(104,104,100))                                                      # Rueckwand (Kern), Graffiti in der Textur
        for _ in range(3):                                                                            # bemalte Trennwaende und Schutt
            x=R.uniform(0,W-6); y=R.uniform(7.5,11); b=R.uniform(3,6); h=R.uniform(1.6,2.6)
            for k in range(5):
                c=R.choice([(170,80,150),(80,160,190),(220,190,70),(90,170,90),(220,110,70),(60,60,70),(230,230,220)])
                flaeche(x+b*k/5,x+b*(k+1)/5,zd,zd+h,y,STUCK,c)                                        # bemalte Trennwand (Bild in der Textur)
            x=R.uniform(0,W-2); y=R.uniform(1.5,9); box(x,x+R.uniform(.8,1.6),zd,zd+R.uniform(.12,.5),y,y+R.uniform(.6,1.2),INNEN,(118,100,80))
        for k in range(16):                                                                           # Gelaender auf der Deckenkante
            x=k*1.25+.05; box(x,x+.06,zd,zd+1.1,-.04,.03,RAHMEN,gel,.005)
        box(0,W,zd+1.04,zd+1.1,-.06,.03,RAHMEN,gel,.005); box(0,W,zd+.12,zd+.16,-.03,.01,RAHMEN,gel); box(0,W,zd+.96,zd+1.0,-.03,.01,RAHMEN,gel)
        for k in range(int(W/.11)):
            x=k*.11+.02; box(x,x+.018,zd+.16,zd+.96,-.02,0,RAHMEN,gel)
    flaeche(0,W,15.35,17.25,-.06,EMAIL,(30,40,74))                                                    # Bruestung dunkelblau
    box(0,W,17.25,SK_OBEN,-.12,.35,BETON,(164,162,156),.01)                                           # Abdeckung
    flaeche(0,W,SK_OBEN,H,.35,BETON,(120,118,112))                                                    # (ueber dem Hauptbau, ungenutzt)
    for k in range(4):                                                                                # Gitterstuetzen vor der Fassade
        x=2.5+5*k
        box(x-.24,x-.13,0,SK_OBEN,-.52,-.2,ROST,rost,.008); box(x+.13,x+.24,0,SK_OBEN,-.52,-.2,ROST,rost,.008)
        z=.3
        while z<SK_OBEN-.2: box(x-.13,x+.13,z,z+.045,-.4,-.34,LAMELLE,weiss); z+=.32
    return W,H,4,1

W,H,ACH,GES={'station_beton':beton,'station_blech':blech,'station_putz':putz,'station_skelett':skelett}[stil]()
print('Flaechen',len(fest.f),len(glas.f),flush=True)

# ------------------------------------------------------------------ Szene (wie modell.py)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; vl=sc.view_layers[0]
def material(licht):
    m=bpy.data.materials.new('licht' if licht else 'daten'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    o=nt.nodes.new('ShaderNodeOutputMaterial')
    b=nt.nodes.new('ShaderNodeBsdfDiffuse'); nt.links.new(b.outputs[0],o.inputs[0]); b.inputs[0].default_value=(.5,.5,.5,1)
    for n in ('alb','dat','loc'):
        a=nt.nodes.new('ShaderNodeAttribute'); a.attribute_name=n
        v=nt.nodes.new('ShaderNodeOutputAOV'); v.aov_name=n; nt.links.new(a.outputs['Color'],v.inputs['Color'])
        if n=='alb': nt.links.new(a.outputs['Color'],b.inputs[0])
    return m
mat=material(False)
def objekt(n,name):
    me=bpy.data.meshes.new(name); me.from_pydata(n.v,[],n.f)
    for an,dat in (('alb',[(*c,1) for c in n.c]),('dat',[(*c,1) for c in n.m])):
        at=me.attributes.new(an,'FLOAT_COLOR','FACE'); at.data.foreach_set('color',np.array(dat,'f').ravel())
    at=me.attributes.new('loc','FLOAT_COLOR','CORNER'); at.data.foreach_set('color',np.array([(u,v,0,1) for q in n.uv for u,v in q],'f').ravel())
    me.materials.append(mat); L=[]
    for i in (-1,0,1):
        for j in ((0,) if stil=='station_skelett' else (-1,0,1)):      # Skelett: nur waagrecht (nichts ueber der Bruestung)
            o=bpy.data.objects.new(f'{name}{i}{j}',me); o.location=(i*W,0,j*H); sc.collection.objects.link(o); L.append(o)
    return L
OF=objekt(fest,'fest'); OG=objekt(glas,'glas') if glas.f else []
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=W; cam.sensor_fit='HORIZONTAL'; cam.clip_end=100
co=bpy.data.objects.new('c',cam); co.location=(W/2,-20,H/2); co.rotation_euler=(math.pi/2,0,0); sc.collection.objects.link(co); sc.camera=co
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; nt.nodes.clear()
tc=nt.nodes.new('ShaderNodeTexCoord'); sx=nt.nodes.new('ShaderNodeSeparateXYZ'); r=nt.nodes.new('ShaderNodeValToRGB'); mr=nt.nodes.new('ShaderNodeMapRange'); bg=nt.nodes.new('ShaderNodeBackground'); ow=nt.nodes.new('ShaderNodeOutputWorld')
mr.inputs[1].default_value=-1; nt.links.new(tc.outputs['Generated'],sx.inputs[0]); nt.links.new(sx.outputs[2],mr.inputs[0]); nt.links.new(mr.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],bg.inputs[0]); nt.links.new(bg.outputs[0],ow.inputs[0])
e=r.color_ramp.elements; e[0].position=.48; e[0].color=(.3,.3,.3,1); e[1].position=.52; e[1].color=(.85,.85,.85,1); q=e.new(.9); q.color=(1.5,1.5,1.5,1)
sc.render.engine='CYCLES'; c=sc.cycles
pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices()
for d in pr.devices: d.use=True
c.device='GPU'; c.pixel_filter_type='BOX'; c.use_adaptive_sampling=False; c.use_auto_tile=True; c.tile_size=1024; c.max_bounces=5; c.diffuse_bounces=5
sc.render.image_settings.media_type='MULTI_LAYER_IMAGE'; sc.render.image_settings.file_format='OPEN_EXR_MULTILAYER'; sc.render.image_settings.color_depth='32'
sc.render.resolution_percentage=100
vl.use_pass_normal=True; vl.use_pass_ambient_occlusion=True; vl.use_pass_diffuse_direct=True; vl.use_pass_diffuse_indirect=True; vl.use_pass_z=True
for n in ('alb','dat','loc'): x=vl.aovs.add(); x.name=n; x.type='COLOR'
w.light_settings.distance=1.2
def versuch():
    for i in range(6):
        try: return bpy.ops.render.render(write_still=True)
        except RuntimeError as f: print('GPU voll, neuer Versuch',i); time.sleep(20)
    raise SystemExit(3)
def rendern(name,breite,samples,glas_an,filt,denoise):
    for o in OG: o.hide_render=not glas_an
    sc.render.resolution_x=breite; sc.render.resolution_y=round(breite*H/W); c.samples=samples; c.filter_width=filt
    c.use_denoising=denoise; sc.render.filepath=f'{aus}/{stil}_{name}.exr'; t=time.time(); versuch(); print('ZEIT',name,round(time.time()-t,1),flush=True)
import OpenImageIO as oiio
def lesen(name):
    f=f'{aus}/{stil}_{name}.exr'; P=[]; N=[]
    for i in range(oiio.ImageBuf(f).nsubimages):
        b=oiio.ImageBuf(f,i,0); P.append(b.get_pixels(oiio.FLOAT)); N+=list(b.spec().channelnames)
    return np.concatenate(P,2),N
def wahl(p,n,s,k):
    i=[next(j for j,x in enumerate(n) if f'.{s}.' in x and x.endswith('.'+q)) for q in k]; return p[...,i]
def drei(p,n,s,xyz=False): return wahl(p,n,s,'XYZ' if xyz else 'RGB')
out={}
rendern('d1',4096,1,True,.01,False); p,n=lesen('d1')
out['alb1']=drei(p,n,'alb').astype('f2'); out['dat1']=drei(p,n,'dat').astype('f2'); out['loc']=drei(p,n,'loc').astype('f2'); out['nor']=drei(p,n,'Normal',True).astype('f2')
out['alb2']=out['alb1']; out['dat2']=out['dat1']
rendern('l',2048,256 if stil=='station_skelett' else 160,False,1.0,False); p,n=lesen('l')
out['ao']=p[...,[j for j,x in enumerate(n) if '.AO.' in x or 'Ambient Occlusion' in x][:1]].astype('f2')
out['licht']=(drei(p,n,'Diffuse Direct')+drei(p,n,'Diffuse Indirect')).astype('f2') if any('Diffuse Direct' in x for x in n) else (drei(p,n,'DiffDir')+drei(p,n,'DiffInd')).astype('f2')
np.savez(f'{aus}/{stil}.npz',**out); json.dump(dict(breite_m=W,hoehe_m=H,achsen=ACH,geschosse=GES),open(f'{aus}/{stil}.json','w'))
for q in ('d1','l'): os.remove(f'{aus}/{stil}_{q}.exr')
print('FERTIG',stil,len(fest.f),len(glas.f))
