# Blender -b -P modell.py -- <stil> <ausgabeordner>
# Baut ein 3D-Fassadenmodul und rendert orthografisch Datenkanaele + Himmelslicht.
# x = entlang der Wand, z = hoch, -y = nach aussen. Wandflaeche bei y = 0.
import bpy, sys, math, random, json, os, time
import numpy as np
stil, aus = sys.argv[sys.argv.index('--')+1:][:2]
R = random.Random({'platte':11,'glas':22,'stein':33,'altbau':44,'band':55,'ziegel':66,'klassik':71,'raster':72,'rathaus':73,'kirche':74,'bogen':75,'laden':76,'eingang':77,'dom':78,'parkinn':79,'behrens':80,'kaufhaus':81,'rohbau':82,'schaufenster':83}[stil])
PUTZ,BETON,FUGE,ALU,RAHMEN,STEIN,ZIEGEL,BLECH,STOFF,INNEN,EMAIL,GLAS,STUCK,LAMELLE,GRUEN = range(1,16)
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
            # ueber die Naht laufende Steine teilen sich den Zufallswert
            q=random.Random(f'{stil}/{i%round(W/sx)}/{j}'); r,r2=q.random(),q.random()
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
def profil(x0,x1,pts,mid,col,ende=True):
    r=R.random()
    for (y0,z0),(y1,z1) in zip(pts,pts[1:]):
        fest.quad([(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)],mid,col,rnd=r,rnd2=r)
    if ende:
        for x in (x0,x1): fest.quad([(x,y,z) for y,z in pts],mid,col,rnd=r,rnd2=r)
def bank(x0,x1,z,vor,tief,mid,col,dicke=.05,steig=.07):
    profil(x0,x1,[(0.02,z-dicke),(-vor+.01,z-dicke),(-vor,z),(tief,z+steig)],mid,col)

STOFFE=[(236,233,225),(228,222,208),(216,205,184),(198,186,160),(232,226,214),(146,126,106),(168,154,134),(124,132,136)]
def vorhang(x0,x1,z0,z1,y,col,welle=.14,amp=.035):
    n=max(4,int((x1-x0)/welle*6)); ph=R.random()*6; r=R.random(); wel=welle*R.uniform(.8,1.25)
    p=[(x0+(x1-x0)*i/n, y+amp*math.sin(ph+(x1-x0)*i/n/wel*6.283)+amp*.5*math.sin(ph*2+(x1-x0)*i/n/wel*2.9)) for i in range(n+1)]
    for (xa,ya),(xb,yb) in zip(p,p[1:]):
        fest.quad([(xa,ya,z0),(xb,yb,z0),(xb,yb,z1),(xa,ya,z1)],STOFF,col,rnd=r,rnd2=r)
def lamellen(x0,x1,z0,z1,y,col,teil=.08,tief=.05,offen=.5):
    r=R.random(); z=z1
    while z>z0+teil*.5:
        fest.quad([(x0,y,z-teil*(1-offen*.22)),(x1,y,z-teil*(1-offen*.22)),(x1,y+tief,z),(x0,y+tief,z)],LAMELLE,col,rnd=r,rnd2=r); z-=teil
def raum(x0,x1,z0,z1,y0,tief,oeff,hell=None):
    """geschlossener Innenraum hinter der Oeffnung"""
    g=hell or R.choice([.5,.62,.75,.85]); t=R.choice([(214,206,192),(222,220,214),(206,196,176),(190,196,198)])
    c=tuple(v*g for v in t); y1=y0+tief
    flaeche(x0,x1,z0,z1,y1,INNEN,c)
    b=(110*g,88*g,66*g)
    fest.quad([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0)],INNEN,b)
    fest.quad([(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],INNEN,c)
    for x in (x0,x1): fest.quad([(x,y0,z0),(x,y1,z0),(x,y1,z1),(x,y0,z1)],INNEN,c)
    for p in ohne((x0,x1,z0,z1),[oeff]): flaeche(*p,y0,INNEN,c)
    # Moebel als grobe dunkle Koerper
    for _ in range(R.randint(1,3)):
        w=R.uniform(.5,1.3); a=R.uniform(x0,max(x0+.01,x1-w)); h=R.uniform(.7,2.0); d=R.uniform(1.0,tief-.3)
        m=R.choice([(78,64,50),(60,62,66),(120,112,100),(84,60,50),(62,70,74),(98,92,84)])
        box(a,min(a+w,x1),z0,min(z0+h,z1),y0+d,y0+d+.4,INNEN,m)
def deko(x0,x1,z0,z1,y,art=None):
    w=x1-x0; art=art or R.choices(['leer','store','seite','halb','rollo','rollo2','bunt'],[30,18,26,9,9,3,5])[0]
    s=R.choice(STOFFE[:5])
    if art in('store','bunt'):
        vorhang(x0,x1,z0,z1,y,R.choice(STOFFE[5:]) if art=='bunt' else s)
    if art=='seite':
        a=w*R.uniform(.14,.34); b=w*R.uniform(.14,.34); c=R.choice(STOFFE)
        vorhang(x0,x0+a,z0,z1,y,c,.1); vorhang(x1-b,x1,z0,z1,y,c,.1)
        if R.random()<.45: vorhang(x0+a,x1-b,z0,z1,y+.06,STOFFE[0])
    if art=='halb':
        t=R.uniform(.35,.7); vorhang(x0,x0+w*t,z0,z1,y,s)
    if art in('rollo','rollo2'):
        t=R.uniform(.25,.8) if art=='rollo' else 1
        flaeche(x0,x1,z1-(z1-z0)*t,z1,y-.03,STOFF,R.choice([(226,222,212),(206,196,176),(190,188,184),(214,208,196)]))
    if art in('leer','seite') and R.random()<.4:   # Topfpflanzen
        for _ in range(R.randint(1,3)):
            px=R.uniform(x0+.1,x1-.2); hh=R.uniform(.15,.42)
            box(px,px+.12,z0,z0+.12,y-.04,y+.05,INNEN,(150,86,60))
            for _ in range(14):
                a=px+.06+R.uniform(-.1,.1); z=z0+.1+R.uniform(0,hh); q=R.uniform(.02,.045)
                flaeche(a-q,a+q,z-q,z+q,y-.04+R.uniform(0,.06),GRUEN,R.choice([(52,74,40),(64,88,48),(44,62,36)]))
def scheibe(x0,x1,z0,z1,y): flaeche(x0,x1,z0,z1,y,GLAS,(10,12,12),glas)
def rahmen(x0,x1,z0,z1,y,b,col,mid=RAHMEN,t=.05,fase=.012):
    box(x0,x0+b,z0,z1,y,y+t,mid,col,fase); box(x1-b,x1,z0,z1,y,y+t,mid,col,fase)
    box(x0+b,x1-b,z0,z0+b,y,y+t,mid,col,fase); box(x0+b,x1-b,z1-b,z1,y,y+t,mid,col,fase)
def fenster(r,y,teile,col,ober=0,ober_teile=None,b=.055,art=None,raumx=.5,hell=None,kaempfer=.07,tief=3.2,sprosse=0):
    x0,x1,z0,z1=r; rahmen(x0,x1,z0,z1,y,b,col)
    zi=z1-b; felder=[]
    if ober:
        zk=z1-ober; box(x0+b,x1-b,zk-kaempfer,zk,y-.02,y+.05,RAHMEN,col,.015); felder.append((zk,z1-b,ober_teile or teile)); zi=zk-kaempfer
    felder.append((z0+b,zi,teile))
    for a,c,t in felder:
        x=x0+b; ges=x1-x0-2*b; tot=sum(t)
        for i,q in enumerate(t):
            xx=x+ges*q/tot
            m=.012 if i else 0; n=.012 if i<len(t)-1 else 0
            rahmen(x+m,xx-n,a,c,y+.012,.05,col,t=.04,fase=.01)
            if i: box(x-.014,x+.014,a,c,y-.005,y+.03,RAHMEN,col,.008)
            scheibe(x+m+.045,xx-n-.045,a+.045,c-.045,y+.035)
            x=xx
    deko(x0+.03,x1-.03,z0+.06,z1-.04,y+.16,art)
    raum(x0-raumx,x1+raumx,z0-.55,z1+.2,y+.07,tief,(x0+.02,x1-.02,z0+.02,z1-.02),hell)

# ------------------------------------------------------------------ Stile
def platte():
    W,H,g=18.0,16.8,2.8; loch=[]; weiss=(228,228,224); wb=(190,183,170)
    fen=[]
    for f in range(6):
        z=f*g
        for p,(a,b) in ((0,(.75,1.65)),(0,(3.45,1.65)),(2,(.9,1.65)),(2,(3.75,1.3))):
            x=p*6+a; fen.append((x,x+b,z+.88,z+2.36,b))
        loch.append((6.18,11.82,z+.0,z+2.58))
    loch+= [h[:4] for h in fen]
    platten(W,H,6,g,0,.028,loch,BETON,wb,(74,72,69),.03)
    for x0,x1,z0,z1,b in fen:
        i=laibung((x0,x1,z0,z1),0,.14,.022,BETON,(176,170,158))
        bank(x0-.04,x1+.04,z0+.005,.05,.14,BLECH,(168,168,166))
        fenster(i,.14,[1,1] if b>1.5 else [1],weiss)
    for f in range(6):                                  # Loggien
        z=f*g; T=1.25; x0,x1=6.18,11.82; hin=(206,200,186)
        fl=[(6.6,8.6,z+.98,z+2.36),(9.5,11.3,z+.98,z+2.36),(8.6,9.5,z+.2,z+2.36)]
        wand(x0,x1,z,z+2.58,T,fl,PUTZ,hin)
        for x in (x0,x1): fest.quad([(x,0,z),(x,T,z),(x,T,z+2.58),(x,0,z+2.58)],BETON,wb)
        fest.quad([(x0,0,z+2.58),(x1,0,z+2.58),(x1,T,z+2.58),(x0,T,z+2.58)],BETON,(214,212,206))
        fest.quad([(x0,0,z+.02),(x1,0,z+.02),(x1,T,z+.02),(x0,T,z+.02)],BETON,(130,126,120))
        for q,t in zip(fl,([1,1],[1,1],[1])): fenster(q,T+.02,t,weiss,raumx=.2)
        # Trennwand, Bruestung (Waschbeton, vorgesetzt) und Handlauf
        box(8.96,9.04,z+.02,z+2.58,.1,T,PUTZ,(196,192,182)) if f%2==5 else None
        box(x0+.02,x1-.02,z+.1,z+1.0,-.07,.02,BETON,(172,152,128),.015)
        box(x0+.02,x1-.02,z+1.06,z+1.11,-.06,-.01,ALU,(160,160,158),.01)
        for k in range(5): box(x0+.2+k*1.3,x0+.24+k*1.3,z+1.0,z+1.07,-.05,-.02,ALU,(150,150,148))
        if R.random()<.6:                                # Blumenkasten
            a=R.uniform(x0+.2,x1-2.2)
            for k in range(R.randint(1,2)):
                box(a+k*1.0,a+.85+k*1.0,z+1.0,z+1.16,-.02,.16,INNEN,(120,74,52))
                for _ in range(46):
                    u=a+k*1.0+R.uniform(0,.85); v=z+1.14+R.uniform(0,.2); q=R.uniform(.025,.06)
                    fest.quad([(u-q,R.uniform(-.06,.1),v-q),(u+q,R.uniform(-.06,.1),v-q),(u+q,R.uniform(-.06,.1),v+q),(u-q,R.uniform(-.06,.1),v+q)],GRUEN,R.choice([(70,96,48),(58,84,40),(88,110,56),(150,52,50)]))
        if R.random()<.4:                                # Markise / Sichtschutz
            a=R.choice([6.3,8.8]); c=R.choice([(200,188,160),(186,188,182),(168,150,126)])
            flaeche(a,a+2.6,z+1.75+R.uniform(0,.4),z+2.5,.25,STOFF,c)
    return W,H,3,6

def glas60():
    W,H,g,a=18.0,17.5,3.5,1.5; alu=(176,178,178)
    for f in range(5):
        z=f*g
        # Bruestung: emaillierte Platten, leicht eingerueckt
        for i in range(12):
            x=i*a; box(x+.03,x+a-.03,z+.06,z+1.0,.03,.09,EMAIL,(156,168,176),.012)
        flaeche(0,W,z,z+1.06,.1,FUGE,(58,60,62)); flaeche(0,W,z+3.36,z+3.5,.1,FUGE,(58,60,62))
        box(-.0,W,z+3.34,z+3.46,.0,.1,ALU,alu)
        i=0
        while i<12:                                       # Bueros ueber 2-4 Achsen
            n=min(R.choice([2,2,3,4]),12-i); art=R.choices(['leer','vert','jal','mix'],[30,26,16,28])[0]; c=R.choice([(222,218,206),(206,204,198),(228,226,220),(196,184,160)])
            raum(i*a+.05,(i+n)*a-.05,z+.35,z+3.4,.14,4.5,(i*a+.05,(i+n)*a-.05,z+1.06,z+3.34),R.choice([.55,.7,.85]))
            for k in range(i,i+n):
                x0,x1=k*a+.05,(k+1)*a-.05; zo=z+3.34; zu=z+1.06
                rahmen(x0,x1,zu,zo,.05,.035,alu,ALU,fase=.008)
                zk=zu+.5; box(x0+.03,x1-.03,zk-.03,zk+.03,.04,.09,ALU,alu,.01)
                scheibe(x0+.03,x1-.03,zu+.03,zk-.028,.07); scheibe(x0+.03,x1-.03,zk+.028,zo-.03,.07)
                q=art if art!='mix' else R.choice(['leer','vert','jal','leer'])
                if q=='vert':
                    t=R.choice([1,1,.5,.3]); s=x0; w=.127
                    while s<x0+(x1-x0)*t-.05:
                        fest.quad([(s,.2,zu),(s+w*.8,.28,zu),(s+w*.8,.28,zo),(s,.2,zo)],STOFF,c); s+=w
                if q=='jal': lamellen(x0,x1,zo-(zo-zu)*R.choice([.2,.45,.6,1]),zo,.2,(212,212,206),.07,.04,R.choice([.2,.5,.7]))
            i+=n
    for i in range(12):                                   # vorstehende Aluminiumlisenen, an der Naht halb
        x=i*a
        for x in ([0,W] if i==0 else [x]):
            profil_v(x,.045,.16,0,H,alu)
    for f in range(5): 
        z=f*g; box(0,W,z+1.0,z+1.06,-.05,.1,ALU,alu,.012); box(0,W,z-.0,z+.06,-.03,.1,ALU,alu,.012)
    return W,H,12,5
def profil_v(x,b,t,z0,z1,col):
    r=R.random(); p=[(x-b,.1),(x-b*.7,-t),(x+b*.7,-t),(x+b,.1)]
    for (xa,ya),(xb,yb) in zip(p,p[1:]): fest.quad([(xa,ya,z0),(xb,yb,z0),(xb,yb,z1),(xa,ya,z1)],ALU,col,rnd=r,rnd2=r)

def stein():
    W,H,g,a=17.5,17.5,3.5,3.5; loch=[]; ks=(198,187,165); dk=(186,174,151)
    for f in range(5):
        for i in range(5): x=i*a+1.0; loch.append((x,x+1.5,f*g+.85,f*g+2.95))
    def farbe(r,r2): d=(r-.5)*20; w=(r2-.5)*8; return (ks[0]+d+w,ks[1]+d,ks[2]+d-w*1.4)
    platten(W,H,.875,g/6,.5,.011,loch,STEIN,ks,(120,112,98),.012,farbe)
    for k,h in enumerate(loch):
        f=k//5; i=k%5; x0,x1,z0,z1=h; y=-.07
        # Gewaende aus Werkstein, zweifach abgetreppt
        for b,yy in ((.2,-.045),(.11,-.085)):
            box(x0-b,x0+.0,z0-.02,z1+b,yy,.02,STEIN,dk,.015); box(x1,x1+b,z0-.02,z1+b,yy,.02,STEIN,dk,.015); box(x0,x1,z1,z1+b,yy,.02,STEIN,dk,.015)
        r=laibung(h,-.085,.2,.035,STEIN,dk)
        profil(x0-.26,x1+.26,[(0,z0-.16),(-.06,z0-.14),(-.08,z0-.08),(-.15,z0-.06),(-.15,z0),(.2,z0+.075)],STEIN,ks)
        if f%2==0:                                         # Verdachung
            profil(x0-.3,x1+.3,[(0,z1+.2),(-.06,z1+.22),(-.09,z1+.28),(-.2,z1+.31),(-.2,z1+.37),(0,z1+.43)],STEIN,ks)
        if f%2==1:                                         # vertieftes Bruestungsfeld als Rahmen
            for q in ((x0,x1,z0-.62,z0-.57),(x0,x1,z0-.26,z0-.21),(x0,x0+.05,z0-.57,z0-.26),(x1-.05,x1,z0-.57,z0-.26)): box(*q,-.035,.0,STEIN,dk,.01)
        fenster(r,.2,[1,1],(206,200,186),ober=.55,ober_teile=[1,1],b=.06,raumx=.6)
    z=g*3-.02
    profil(0,W,[(0,z-.02),(-.05,z),(-.07,z+.07),(-.16,z+.1),(-.16,z+.17),(0,z+.24)],STEIN,ks,False)
    for i in range(5):                                    # flache Lisenen zwischen den Achsen
        for x in ([0,W] if i==0 else [i*a]):
            for s in range(30):
                zz=s*g/6; box(x-.28 if x>0 else x,x+.28 if x<W else x,zz+.006,zz+g/6-.006,-.035,.01,STEIN,farbe(random.Random(s*7+i).random(),.5),0)
    return W,H,5,5

def altbau():
    W,H,g,a=17.0,15.6,3.9,3.4; loch=[]; p=(212,197,166); s=(224,214,194)
    for f in range(4):
        for i in range(5): x=i*a+1.08; loch.append((x,x+1.24,f*g+.85,f*g+3.1))
    wand(0,W,0,H,0,loch,PUTZ,p,.5)
    for k,h in enumerate(loch):
        f=k//5; x0,x1,z0,z1=h
        for b,yy in ((.2,-.03),(.15,-.06),(.06,-.04)):
            box(x0-b,x0,z0-.02,z1+b,yy,.01,STUCK,s,.012); box(x1,x1+b,z0-.02,z1+b,yy,.01,STUCK,s,.012); box(x0,x1,z1,z1+b,yy,.01,STUCK,s,.012)
        r=laibung(h,-.04,.17,.03,PUTZ,s)
        profil(x0-.24,x1+.24,[(0,z0-.16),(-.05,z0-.14),(-.07,z0-.08),(-.14,z0-.05),(-.14,z0)],STUCK,s)
        bank(x0-.2,x1+.2,z0+.012,.16,.17,BLECH,(140,142,142),.012,.06)
        for q in (x0-.1,x1-.06): box(q,q+.16,z0-.42,z0-.15,-.09,.0,STUCK,s,.03)   # Konsolen
        if f==1:                                           # Dreiecksgiebel
            b0,b1,zz,m=x0-.32,x1+.32,z1+.3,(x0+x1)/2; hh=.46
            profil(b0,b1,[(0,zz-.06),(-.08,zz-.03),(-.17,zz),(-.17,zz+.06),(0,zz+.09)],STUCK,s)
            for q0,q1 in (((b0,zz+.05),(m,zz+.05+hh)),((b1,zz+.05),(m,zz+.05+hh))):
                d=.1
                A=[(q0[0],-.18,q0[1]),(q1[0],-.18,q1[1]),(q1[0],-.18,q1[1]+d),(q0[0],-.18,q0[1]+d)]
                fest.quad(A,STUCK,s); fest.quad([A[3],A[2],(q1[0],0,q1[1]+d+.05),(q0[0],0,q0[1]+d+.05)],STUCK,s)
                fest.quad([A[0],A[1],(q1[0],0,q1[1]-.04),(q0[0],0,q0[1]-.04)],STUCK,s)
            fest.quad([(b0+.2,-.04,zz+.09),(b1-.2,-.04,zz+.09),(m,-.04,zz+hh)],STUCK,p)
        elif f in (0,2):
            profil(x0-.32,x1+.32,[(0,z1+.28),(-.06,z1+.3),(-.09,z1+.37),(-.2,z1+.4),(-.2,z1+.46),(0,z1+.53)],STUCK,s)
            for q in (x0-.22,x1+.06): box(q,q+.16,z1+.04,z1+.32,-.12,0,STUCK,s,.03)
        else:
            box((x0+x1)/2-.11,(x0+x1)/2+.11,z1-.0,z1+.3,-.12,0,STUCK,s,.03)
        if f in (0,2):                                     # Bruestungsfelder
            rahmen(x0+.12,x1-.12,z0-.66,z0-.24,-.03,.05,s,STUCK,.04,.01)
        fenster(r,.17,[1,1],(232,230,222),ober=.62,ober_teile=[1,1],b=.06,raumx=.6)
    for f in (1,3):
        z=f*g; profil(0,W,[(0,z-.05),(-.05,z-.03),(-.08,z+.05),(-.18,z+.08),(-.18,z+.15),(0,z+.22)],STUCK,s,False)
    return W,H,5,4

def band():
    W,H,g,a=18.9,17.5,3.5,1.35; met=(52,54,57); pl=(206,203,196)
    for f in range(5):
        z=f*g
        # Bruestungsband aus grossen Platten 2,70 x 1,50
        def farbe(r,r2): d=(r-.5)*9; return (pl[0]+d,pl[1]+d,pl[2]+d)
        platten(W,1.44,2.7,.72,0,.016,[],EMAIL,pl,(60,60,60),.03,farbe,0,z+.03)
        profil(0,W,[(.16,z+1.44),(-.04,z+1.45),(-.05,z+1.49),(.16,z+1.54)],ALU,(160,162,164),False)
        fest.quad([(0,0,z+.03),(W,0,z+.03),(W,.2,z-.0),(0,.2,z-.0)],ALU,(96,98,100)) # Sturzuntersicht
        box(0,W,z+g-.16,z+g+.0,.1,.2,ALU,met)                                       # Raffstorekasten
        zu,zo=z+1.54,z+g-.16; i=0
        while i<14:
            n=min(R.choice([2,3,3,4]),14-i); q=R.random(); t0=R.choice([.25,.4,.7,1])
            raum(i*a+.03,(i+n)*a-.03,z+.9,z+g-.05,.24,5,(i*a+.03,(i+n)*a-.03,zu,zo),R.choice([.6,.75,.9]))
            for k in range(i,i+n):
                x0,x1=k*a,(k+1)*a
                scheibe(x0+.028,x1-.028,zu+.04,zo-.02,.185)
                for x in ([0,W] if k==0 else [x0]): box(x-.028 if x>0 else 0,x+.028 if x<W else W,zu,zo,.15,.23,ALU,met,.008 if 0<x<W else 0)
                t=t0 if R.random()<.75 else R.choice([.15,.5,.9])
                if q<.28: lamellen(x0+.04,x1-.04,zo-(zo-zu)*t,zo,.09,(184,185,184),.08,.06,R.choice([.2,.45,.7]))
                elif q<.5: flaeche(x0+.03,x1-.03,zo-(zo-zu)*t,zo,.3,STOFF,R.choice([(178,177,172),(168,168,164),(188,186,178)]))
            box(0,W,zu-.01,zu+.04,.14,.23,ALU,met,.008)
            i+=n
    return W,H,14,5

def ziegel():
    W,H,g,a=16.5,14.4,3.6,3.3; loch=[]
    for f in range(4):
        for i in range(5): x=i*a+.9; loch.append((x,x+1.5,f*g+.9,f*g+2.85))
    def farbe(r,r2):
        b=(142,82,65) if r<.5 else (154,95,75) if r<.78 else (124,69,57) if r<.95 else (104,64,57)
        d=(r2-.5)*18; return (b[0]+d,b[1]+d*.7,b[2]+d*.6)
    platten(W,H,.25,.075,.5,.011,loch,ZIEGEL,None,(164,156,144),.012,farbe)
    for k,h in enumerate(loch):
        x0,x1,z0,z1=h; m=(x0+x1)/2; st=.24; n=20             # Segmentbogen
        rad=(.75**2+st**2)/(2*st); zc=z1-rad
        pt=[(x0+1.5*j/n, zc+math.sqrt(max(0,rad*rad-(x0+1.5*j/n-m)**2))) for j in range(n+1)]
        for (xa,za),(xb,zb) in zip(pt,pt[1:]):
            r=R.random(); c=farbe(r,R.random())
            fest.quad([(xa,0,za),(xb,0,zb),(xb,0,z1+.002),(xa,0,z1+.002)],FUGE,(164,156,144))
            fest.quad([(xa,-.025,za),(xb,-.025,zb),(xb,.2,zb-.03),(xa,.2,za-.03)],ZIEGEL,c,rnd=r)   # Untersicht
            # stehende Bogensteine, radial
            def o(x,z,l): d=math.hypot(x-m,z-zc); return (m+(x-m)*(1+l/d),-.025,zc+(z-zc)*(1+l/d))
            e=.1; A,B=(xa+(xb-xa)*e,za+(zb-za)*e),(xb-(xb-xa)*e,zb-(zb-za)*e)
            fest.quad([o(*A,0),o(*B,0),o(*B,.25),o(*A,.25)],ZIEGEL,c,rnd=r)
        A0=pt[0];B0=pt[-1]
        for (xa,za),(xb,zb) in zip(pt,pt[1:]): fest.quad([(xa,-.012,za),(xb,-.012,zb),*[(q[0],-.012,q[2]) for q in (o(xb,zb,.25),o(xa,za,.25))]],FUGE,(164,156,144))
        r=laibung(h,0,.2,.03,ZIEGEL,(140,72,54))
        profil(x0-.1,x1+.1,[(0,z0-.1),(-.07,z0-.1),(-.08,z0-.01),(.2,z0+.07)],STEIN,(178,170,154))
        fenster(r,.2,[1,1,1],(66,76,72),ober=.72,ober_teile=[1,1,1],b=.06,raumx=.5)
    for f in range(4):                                     # Ziegelgesims: Roll- und Laeuferschicht
        z=f*g; w=.125
        for j in range(round(W/w)):
            r=R.random(); box(j*w+.005,(j+1)*w-.005,z+.005,z+.145,-.045,.0,ZIEGEL,farbe(r,R.random()),0)
        flaeche(0,W,z,z+.15,-.03,FUGE,(140,131,118))
        for j in range(66):
            r=R.random(); box(j*.25+.005,(j+1)*.25-.005,z+.155,z+.22,-.025,.0,ZIEGEL,farbe(r,R.random()),0)
    return W,H,5,4


# ------------------------------------------------------------------ Boegen
def bogenkurve(h,art='rund',n=24,stich=.5):
    """Punkte der Bogenlinie von links nach rechts, Scheitel bei z1"""
    x0,x1,z0,z1=h; m=(x0+x1)/2; w=(x1-x0)/2
    if art=='rund': return [(m-w*math.cos(math.pi*j/n),z1-w+w*math.sin(math.pi*j/n)) for j in range(n+1)]
    if art=='spitz':                                         # gleichseitiger Spitzbogen
        zc=z1-math.sqrt(3)*w; L=[(x1+2*w*math.cos(math.pi-math.pi/3*j/(n//2)),zc+2*w*math.sin(math.pi-math.pi/3*j/(n//2))) for j in range(n//2+1)]
        return L+[(2*m-x,z) for x,z in L[::-1][1:]]
    r=(w*w+stich**2)/(2*stich); zc=z1-r; a=math.asin(min(1,w/r)) # flacher Stichbogen
    return [(m+r*math.sin(-a+2*a*j/n),zc+r*math.cos(-a+2*a*j/n)) for j in range(n+1)]
def bogen(h,tief,mid,col,art='rund',ring=.3,rcol=None,steine=13,vor=.03,stich=.5,rmid=None,farbe=None,y0=0.):
    """schliesst die Zwickel ueber einem Bogenfenster und setzt die Bogensteine"""
    x0,x1,z0,z1=h; n=steine*2; P=bogenkurve(h,art,n,stich); rmid=rmid or mid; rcol=rcol or col
    for (xa,za),(xb,zb) in zip(P,P[1:]):
        fest.quad([(xa,y0,za),(xb,y0,zb),(xb,y0,z1+.004),(xa,y0,z1+.004)],mid,col,rnd=.5,rnd2=.5)
        fest.quad([(xa,y0,za),(xb,y0,zb),(xb,tief,zb),(xa,tief,za)],mid,col,rnd=.5,rnd2=.5)
    N=[]
    for i in range(len(P)):
        a,b=P[max(0,i-1)],P[min(len(P)-1,i+1)]; l=math.hypot(b[0]-a[0],b[1]-a[1]); N.append((-(b[1]-a[1])/l,(b[0]-a[0])/l))
    if ring:
        for k in range(steine):
            i=2*k; r=R.random(); c=farbe(r,R.random()) if farbe else rcol; e=.06
            q=lambda t,d:(lambda j,f:(P[j][0]*(1-f)+P[j+1][0]*f+(N[j][0]*(1-f)+N[j+1][0]*f)*d, P[j][1]*(1-f)+P[j+1][1]*f+(N[j][1]*(1-f)+N[j+1][1]*f)*d))(min(int(t),len(P)-2),t-min(int(t),len(P)-2))
            for a,b in ((i+e,i+1),(i+1,i+2-e)):
                A,B,C,D=q(a,0),q(b,0),q(b,ring),q(a,ring); fest.quad([(A[0],y0-vor,A[1]),(B[0],y0-vor,B[1]),(C[0],y0-vor,C[1]),(D[0],y0-vor,D[1])],rmid,c,rnd=r,rnd2=.5)
            if vor>.02:
                A,B,C,D=q(i+e,ring),q(i+2-e,ring),q(i+e,0),q(i+2-e,0)
                for s0,s1 in ((A,B),(C,D)): fest.quad([(s0[0],y0-vor,s0[1]),(s1[0],y0-vor,s1[1]),(s1[0],y0,s1[1]),(s0[0],y0,s0[1])],rmid,c,rnd=r,rnd2=.5)
    return P
def steinfarbe(ks,hub=16,warm=8):
    def f(r,r2): d=(r-.5)*hub; w=(r2-.5)*warm; return (ks[0]+d+w,ks[1]+d,ks[2]+d-w)
    return f
def ziegelfarbe(a,b,c,d):
    def f(r,r2):
        q=a if r<.5 else b if r<.78 else c if r<.95 else d; e=(r2-.5)*18; return (q[0]+e,q[1]+e*.7,q[2]+e*.6)
    return f
def pilaster(x,b,z0,z1,vor,col,kann=4):
    """flacher Wandpfeiler mit Basis, Kanneluren und Kapitell"""
    d=tuple(v*.94 for v in col)
    box(x-b*1.28,x+b*1.28,z0,z0+.3,-vor*1.6,0,STEIN,col,.03); box(x-b*1.14,x+b*1.14,z0+.3,z0+.48,-vor*1.3,0,STEIN,col,.05)
    box(x-b,x+b,z0+.48,z1-.75,-vor,0,STEIN,col,.02)
    for i in range(kann):
        u=x-b+2*b*(i+.5)/kann; w=b/kann*.5; fest.quad([(u-w,-vor-.002,z0+.75),(u,-vor+.05,z0+.75),(u,-vor+.05,z1-.95),(u-w,-vor-.002,z1-.95)],STEIN,d,rnd=.4,rnd2=.5); fest.quad([(u,-vor+.05,z0+.75),(u+w,-vor-.002,z0+.75),(u+w,-vor-.002,z1-.95),(u,-vor+.05,z1-.95)],STEIN,d,rnd=.4,rnd2=.5)
        flaeche(u-w,u+w,z0+.75,z1-.95,-vor-.004,STEIN,tuple(v*.72 for v in col),rnd=.4,rnd2=.5) if False else None
    for i in range(5):                                        # Blattkranz des Kapitells
        u=x-b*1.1+2.2*b*(i+.5)/5; box(u-b*.17,u+b*.17,z1-.74,z1-.42,-vor*1.5,0,STEIN,col,.04); box(u-b*.15,u+b*.15,z1-.5,z1-.24,-vor*1.9,0,STEIN,col,.05)
    for s in (-1,1): box(x+s*b*1.05-.1,x+s*b*1.05+.1,z1-.34,z1-.12,-vor*2.1,0,STEIN,col,.05)
    box(x-b*1.36,x+b*1.36,z1-.12,z1,-vor*2.1,0,STEIN,col,.02)
def giebel(x0,x1,z,art,col,hh=.72,vor=.3):
    """Fensterverdachung: Dreieck oder Segment"""
    profil(x0,x1,[(0,z-.06),(-vor*.5,z-.02),(-vor,z+.03),(-vor,z+.11),(0,z+.15)],STEIN,col); m=(x0+x1)/2
    P=[(x0,z+.1),(m,z+.1+hh),(x1,z+.1)] if art else [(x0+(x1-x0)*j/12,z+.1+hh*.8*math.sin(math.pi*j/12)**.8) for j in range(13)]
    for (xa,za),(xb,zb) in zip(P,P[1:]):
        fest.quad([(xa,-vor,za),(xb,-vor,zb),(xb,-vor,zb+.13),(xa,-vor,za+.13)],STEIN,col,rnd=.6,rnd2=.5)
        fest.quad([(xa,-vor,za+.13),(xb,-vor,zb+.13),(xb,0,zb+.2),(xa,0,za+.2)],STEIN,col,rnd=.6,rnd2=.5); fest.quad([(xa,-vor,za),(xb,-vor,zb),(xb,-.04,zb-.07),(xa,-.04,za-.07)],STEIN,col,rnd=.6,rnd2=.5)
        fest.quad([(xa,-.04,z+.1),(xb,-.04,z+.1),(xb,-.04,max(zb-.05,z+.1)),(xa,-.04,max(za-.05,z+.1))],STEIN,tuple(v*.97 for v in col),rnd=.6,rnd2=.5)
def gewaende(h,b,vor,col):
    x0,x1,z0,z1=h
    for k,y in ((b,-vor*.6),(b*.55,-vor)):
        box(x0-k,x0,z0-.02,z1+k,y,.02,STEIN,col,.015); box(x1,x1+k,z0-.02,z1+k,y,.02,STEIN,col,.015); box(x0,x1,z1,z1+k,y,.02,STEIN,col,.015)

# ------------------------------------------------------------------ Stile der Wahrzeichen und Erdgeschosse
def klassik():
    """Museen, Schloss, Opern: Bossensockel mit Rundbogen, Hauptgeschoss mit Giebeln, Pilaster ueber zwei Geschosse"""
    W,H,a=17.6,16.2,4.4; ks=(207,195,171); dk=(197,185,160); f=steinfarbe(ks); rahm=(206,200,186)
    eg=[(i*a+1.3,i*a+3.1,.95,4.4) for i in range(4)]; og=[(i*a+1.35,i*a+3.05,6.5,9.6) for i in range(4)]; dg=[(i*a+1.42,i*a+2.98,11.95,14.1) for i in range(4)]
    platten(W,5.1,1.1,.51,.5,.05,eg,STEIN,ks,(150,139,118),.055,f); platten(W,11.1,1.1,.555,.5,.010,og+dg,STEIN,ks,(140,130,110),.008,f,0,5.1)
    box(0,W,0,.5,-.09,0,STEIN,dk,0)
    profil(0,W,[(0,4.95),(-.07,4.98),(-.11,5.07),(-.28,5.13),(-.28,5.27),(0,5.4)],STEIN,ks,False)
    for h in eg:
        r=laibung(h,0,.34,.03,STEIN,dk); bogen(h,.34,STEIN,ks,'rund',.46,dk,11,.05,farbe=steinfarbe(dk,12)); m=(h[0]+h[1])/2
        box(m-.17,m+.17,h[3]-.06,h[3]+.56,-.13,0,STEIN,ks,.04); profil(h[0]-.15,h[1]+.15,[(0,h[2]-.2),(-.1,h[2]-.16),(-.16,h[2]-.1),(-.16,h[2]),(.3,h[2]+.07)],STEIN,ks)
        fenster(r,.34,[1,1],(92,84,70),ober=.92,ober_teile=[1,1],b=.07,raumx=.6,art=R.choice(['leer','leer','seite','store']))
    for k,h in enumerate(og):
        gewaende(h,.2,.09,dk); r=laibung(h,-.09,.3,.035,STEIN,dk); giebel(h[0]-.38,h[1]+.38,h[3]+.34,k%2==0,ks)
        for s in (-1,1): x=h[0]-.2 if s<0 else h[1]+.2; box(x-.11,x+.11,h[3]+.0,h[3]+.34,-.2,0,STEIN,ks,.04)
        profil(h[0]-.34,h[1]+.34,[(0,h[2]-.16),(-.1,h[2]-.13),(-.2,h[2]-.06),(-.2,h[2]+.02),(.28,h[2]+.08)],STEIN,ks)
        for i in range(6):                                    # Balustrade unter dem Fenster
            x=h[0]+.12+(h[1]-h[0]-.24)*(i+.5)/6; box(x-.085,x+.085,5.5,6.28,-.12,-.0,STEIN,ks,.05)
        flaeche(h[0]-.05,h[1]+.05,5.45,6.32,.0,STEIN,tuple(v*.6 for v in ks)); fenster(r,.28,[1,1],rahm,ober=.8,ober_teile=[1,1],b=.065,raumx=.6)
    for h in dg:
        gewaende(h,.17,.07,dk); r=laibung(h,-.07,.26,.03,STEIN,dk); profil(h[0]-.3,h[1]+.3,[(0,h[2]-.2),(-.07,h[2]-.17),(-.15,h[2]-.1),(-.15,h[2]),(.26,h[2]+.07)],STEIN,ks)
        profil(h[0]-.26,h[1]+.26,[(0,h[3]+.2),(-.06,h[3]+.22),(-.18,h[3]+.28),(-.18,h[3]+.35),(0,h[3]+.41)],STEIN,ks); rahmen(h[0]+.02,h[1]-.02,h[2]-1.0,h[2]-.34,-.035,.05,dk,STEIN,.04,.01)
        fenster(r,.26,[1,1],rahm,ober=.62,ober_teile=[1,1],b=.06,raumx=.6)
    for i in range(4): pilaster(i*a,.38,5.4,14.8,.13,ks)
    box(0,W,14.8,15.15,-.17,0,STEIN,ks,0); box(0,W,14.97,15.15,-.2,0,STEIN,ks,0)
    for i in range(80): x=i*.22; box(x+.04,x+.18,15.5,15.66,-.28,0,STEIN,ks,.008)
    profil(0,W,[(0,15.64),(-.3,15.67),(-.34,15.74),(-.52,15.78),(-.52,15.92),(-.58,16.0),(0,16.15)],STEIN,ks,False)
    return W,H,4,3

def raster():
    """glattes Steinraster mit quadratischen Fenstern (Behrens-Bauten am Alexanderplatz, neuere Blockrandhaeuser)"""
    W,H,g,a=17.4,17.5,3.5,2.9; ks=(211,203,186); loch=[(i*a+.4,i*a+2.5,f*g+.74,f*g+3.08) for f in range(5) for i in range(6)]
    platten(W,H,1.45,.875,0,.009,loch,STEIN,ks,(146,139,124),.01,steinfarbe(ks,9,4))
    for h in loch:
        x0,x1,z0,z1=h; r=laibung(h,0,.34,.03,STEIN,(198,189,171)); bank(x0+.01,x1-.01,z0+.01,.05,.34,BLECH,(120,118,114),.012,.05)
        fenster(r,.34,R.choice([[1,1],[1,1],[1,1],[2,1]]),(70,64,57),b=.05,raumx=.35,ober=R.choice([0,0,.0]),art=R.choices(['leer','store','seite','halb','rollo','rollo2'],[42,14,14,8,16,6])[0])
    for f in range(5): profil(0,W,[(0,f*g+.3),(-.05,f*g+.31),(-.05,f*g+.42),(0,f*g+.45)],STEIN,ks,False)
    return W,H,6,5

def rathaus():
    """rote Klinker, Rundbogenfenster, Terrakottafries"""
    W,H,a=16.8,18.0,4.2; zf=ziegelfarbe((158,74,56),(170,86,63),(136,60,48),(112,50,44)); tc=(196,128,92); fu=(138,92,76)
    eg=[(i*a+1.05,i*a+3.15,.8,4.5) for i in range(4)]; og=[(i*a+.95,i*a+3.25,6.75,11.6) for i in range(4)]; dg=[(i*a+x,i*a+x+.92,13.5,16.3) for i in range(4) for x in (1.02,2.26)]
    platten(W,H,.25,.075,.5,.010,eg+og+dg,ZIEGEL,None,fu,.010,zf); box(0,W,0,.55,-.08,0,STEIN,(150,140,126),0)
    for h in eg+og:
        gross=h in og; r=laibung(h,0,.3,.03,ZIEGEL,(146,68,52)); bogen(h,.3,ZIEGEL,(156,74,56),'rund',.25,None,27,.03,farbe=zf); P=bogenkurve(h,'rund',24)
        x0,x1,z0,z1=h; w=(x1-x0)/2; m=(x0+x1)/2                  # Terrakotta-Profil um den Bogen
        for (xa,za),(xb,zb) in zip(P,P[1:]):
            q=lambda x,z,d:(m+(x-m)*(1+d/w),z1-w+(z-z1+w)*(1+d/w)); A,B,C,D=q(xa,za,.27),q(xb,zb,.27),q(xb,zb,.4),q(xa,za,.4)
            fest.quad([(A[0],-.09,A[1]),(B[0],-.09,B[1]),(C[0],-.09,C[1]),(D[0],-.09,D[1])],STEIN,tc,rnd=.5,rnd2=.5); fest.quad([(D[0],-.09,D[1]),(C[0],-.09,C[1]),(C[0],0,C[1]),(D[0],0,D[1])],STEIN,tc,rnd=.5,rnd2=.5)
        for s in (x0-.4,x1+.27): box(s,s+.13,z1-w-.24,z1-w,-.12,0,STEIN,tc,.02)
        profil(x0-.15,x1+.15,[(0,z0-.18),(-.12,z0-.14),(-.16,z0-.05),(.3,z0+.08)],STEIN,tc)
        fenster(r,.3,[1,1] if not gross else [1,1],(88,62,48),ober=w if gross else 1.0,ober_teile=[1,1],b=.08,raumx=.5,art=R.choice(['leer','seite','store']))
        if gross: box(m-.07,m+.07,z0+.05,z1-w,.22,.34,STEIN,tc,.02)
    for h in dg:
        r=laibung(h,0,.24,.02,ZIEGEL,(146,68,52)); bogen(h,.24,ZIEGEL,(156,74,56),'rund',.2,tc,9,.05,rmid=STEIN); profil(h[0]-.08,h[1]+.08,[(0,h[2]-.12),(-.1,h[2]-.1),(-.12,h[2]-.02),(.24,h[2]+.05)],STEIN,tc); fenster(r,.24,[1],(88,62,48),ober=.46,ober_teile=[1],b=.06,raumx=.4)
    for z0,z1 in ((5.35,6.3),):                                # Relieffries: flache Figurenfelder
        box(0,W,z0-.12,z0,-.12,0,STEIN,tc,.0); box(0,W,z1,z1+.12,-.16,0,STEIN,tc,.0); flaeche(0,W,z0,z1,-.02,STEIN,tuple(v*.82 for v in tc))
        for i in range(8):
            box(i*2.1-.08,i*2.1+.08,z0,z1,-.1,0,STEIN,tc,.02)
            for _ in range(7):
                x=i*2.1+R.uniform(.22,1.85); hh=R.uniform(.45,.8); b=R.uniform(.07,.13); box(x-b,x+b,z0+.03,z0+hh,-.1,0,STEIN,tc,.05); box(x-.055,x+.055,z0+hh-.02,z0+hh+.11,-.1,0,STEIN,tc,.04)
    for z in (12.35,): profil(0,W,[(0,z-.1),(-.1,z-.06),(-.2,z),(-.2,z+.12),(0,z+.22)],STEIN,tc,False)
    for i in range(4):                                          # Lisenen aus Ziegel mit Eckquadern
        x=i*a
        for j in range(round(17.0/.075)):
            z=.55+j*.075
            if 5.2<z<6.45 or z>17.1: continue
            o=.0625 if j%2 else 0
            for k in range(-2,2): u=x+k*.25+o; c=R.random(); box(max(u,x-.45)+.005,min(u+.25,x+.45)-.005,z+.005,z+.07,-.13,0,ZIEGEL,zf(c,R.random()),0)
        flaeche(x-.45,x+.45,.55,17.1,-.115,FUGE,fu)
    n=28                                                        # Rundbogenfries unter der Traufe
    for i in range(n):
        x0=i*W/n; x1=(i+1)*W/n; h=(x0+.06,x1-.06,17.05,17.5)
        for s in (x0,): box(s-.06,s+.06,16.95,17.5,-.16,0,ZIEGEL,zf(R.random(),.5),.01)
        P=bogenkurve((x0+.06,x1-.06,17.0,17.5),'rund',10)
        for (xa,za),(xb,zb) in zip(P,P[1:]): fest.quad([(xa,-.16,za),(xb,-.16,zb),(xb,-.16,17.56),(xa,-.16,17.56)],ZIEGEL,(156,74,56),rnd=.5,rnd2=.5)
    profil(0,W,[(0,17.54),(-.2,17.56),(-.3,17.66),(-.42,17.72),(-.42,17.88),(0,18.0)],STEIN,tc,False)
    return W,H,4,3

def kirche():
    """Backsteingotik: Strebepfeiler, hohe Spitzbogenfenster mit Masswerk, Feldsteinsockel"""
    W,H,a=12.0,14.0,6.0; zf=ziegelfarbe((156,92,70),(168,106,80),(134,78,62),(106,66,58)); fu=(170,160,146); sand=(188,176,152); loch=[(i*a+1.95,i*a+4.05,2.7,12.0) for i in range(2)]
    platten(W,H-1.4,.25,.084,.5,.013,loch,ZIEGEL,None,fu,.012,zf,0,1.4)
    flaeche(0,W,0,1.42,.02,FUGE,(150,143,132)); z=0.
    while z<1.36:                                              # Feldsteine
        hh=min(R.uniform(.2,.34),1.4-z); x=0.
        while x<W-.05:
            b=min(R.uniform(.25,.6),W-x); c=R.choice([(132,124,114),(150,138,124),(112,108,104),(142,120,108),(124,128,126)]); box(x+.02,x+b-.02,z+.02,z+hh-.02,-.05,.02,STEIN,c,.05); x+=b
        z+=hh
    for h in loch:
        x0,x1,z0,z1=h; m=(x0+x1)/2; w=(x1-x0)/2; r=laibung(h,0,.45,.03,ZIEGEL,(150,88,68)); bogen(h,.45,ZIEGEL,(154,92,70),'spitz',.26,None,31,.03,farbe=zf); profil(x0-.06,x1+.06,[(0,z0-.4),(-.06,z0-.36),(.45,z0+.1)],STEIN,sand)
        scheibe(x0,x1,z0,z1,.42); flaeche(x0-.3,x1+.3,z0-.2,z1+.2,1.2,INNEN,(34,38,44))
        zk=z1-math.sqrt(3)*w
        for u in (x0+(x1-x0)/3,x0+2*(x1-x0)/3): box(u-.055,u+.055,z0,zk+.55,.28,.42,STEIN,sand,.03)
        for k in range(3):                                      # kleine Spitzboegen ueber den drei Bahnen
            xa=x0+(x1-x0)*k/3; P=bogenkurve((xa+.05,xa+(x1-x0)/3-.05,zk-.6,zk+.62),'spitz',12)
            for p,q in zip(P,P[1:]): fest.quad([(p[0],.28,p[1]),(q[0],.28,q[1]),(q[0],.28,q[1]+.1),(p[0],.28,p[1]+.1)],STEIN,sand,rnd=.5,rnd2=.5)
        for (cx,cz,rr) in ((m,zk+1.12,.42),(m-.42,zk+.78,.2),(m+.42,zk+.78,.2)):
            for j in range(20): a0,a1=j*.31416,(j+1)*.31416; fest.quad([(cx+rr*math.cos(a0),.28,cz+rr*math.sin(a0)),(cx+rr*math.cos(a1),.28,cz+rr*math.sin(a1)),(cx+(rr-.09)*math.cos(a1),.28,cz+(rr-.09)*math.sin(a1)),(cx+(rr-.09)*math.cos(a0),.28,cz+(rr-.09)*math.sin(a0))],STEIN,sand,rnd=.5,rnd2=.5)
        z=z0+.5
        while z<z1: flaeche(x0,x1,z-.012,z+.012,.4,ALU,(40,42,44)); z+=.5
        for j in range(1,12): u=x0+(x1-x0)*j/12; flaeche(u-.008,u+.008,z0,z1,.405,ALU,(44,46,48))
    for i in range(2):                                          # Strebepfeiler mit Abtreppungen
        x=i*a
        for b,vor,u,o in ((.62,.75,0,5.2),(.52,.5,5.2,9.4),(.44,.28,9.4,12.6)):
            for j in range(round((o-u)/.084)):
                zz=u+j*.084
                if zz<1.4: continue
                off=.0625 if j%2 else 0
                for k in range(-3,3):
                    q0,q1=max(x+k*.25+off,x-b),min(x+(k+1)*.25+off,x+b)
                    if q1-q0>.03: box(q0+.006,q1-.006,zz+.006,zz+.078,-vor,0,ZIEGEL,zf(R.random(),R.random()),0)
            flaeche(x-b,x+b,max(u,1.4),o,-vor+.012,FUGE,fu); profil(x-b-.04,x+b+.04,[(-vor,o-.02),(-vor-.07,o),(-vor-.07,o+.06),(0,o+.55)],STEIN,sand)
        box(x-.66,x+.66,0,1.4,-.82,0,STEIN,(140,130,118),.05)
    for j in range(round(W/.25)):                               # Zahnfries und Traufgesims
        if j%2==0: box(j*.25+.01,(j+1)*.25-.01,13.0,13.22,-.1,0,ZIEGEL,zf(R.random(),R.random()),0)
    profil(0,W,[(0,13.25),(-.14,13.27),(-.14,13.5),(-.26,13.56),(-.26,13.8),(0,13.95)],ZIEGEL,(150,88,68),False)
    return W,H,2,1

def viadukt():
    """Stadtbahnbogen: Ziegelpfeiler, zwei Boegen, einer verglast, einer mit Tor"""
    W,H,a=18.0,9.0,9.0; zf=ziegelfarbe((150,112,86),(162,126,96),(126,92,74),(94,72,62)); fu=(142,130,114); sand=(176,164,142); loch=[(i*a+.85,i*a+8.15,0.,5.45) for i in range(2)]
    platten(W,H-.0,.25,.075,.5,.012,loch,ZIEGEL,None,fu,.012,zf)
    for i,h in enumerate(loch):
        x0,x1,z0,z1=h; bogen(h,.6,ZIEGEL,(146,108,84),'stich',.5,None,41,.03,stich=2.5,farbe=zf)
        flaeche(x0,x1,0,z1,1.6,INNEN,(36,34,32))
        if i==0:                                                # Laden im Bogen: Stahlsprossen und Glas
            n=6; b=(x1-x0)/n; met=(54,58,58)
            raum(x0,x1,0.02,z1,.75,4.5,(x0+.02,x1-.02,.03,z1-.02),.8)
            for k in range(n+1): box(x0+k*b-.045,x0+k*b+.045,0,z1,.46,.6,ALU,met,.01)
            for z in (.0,.55,2.5,3.9): box(x0,x1,z,z+.09,.46,.6,ALU,met,.01)
            for k in range(n):
                for za,zb in ((.64,2.5),(2.59,3.9),(3.99,z1)): scheibe(x0+k*b+.045,x0+(k+1)*b-.045,za,zb,.53)
                if k in (2,3): scheibe(x0+k*b+.045,x0+(k+1)*b-.045,.09,.55,.53)
                else: flaeche(x0+k*b,x0+(k+1)*b,.09,.55,.5,EMAIL,(74,78,76))
            for _ in range(22): u=R.uniform(x0+.3,x1-.8); box(u,u+R.uniform(.2,.6),.3,R.uniform(.6,1.8),1.0+R.random(),1.7+R.random(),INNEN,R.choice([(170,120,80),(120,130,140),(180,170,150),(140,70,60),(90,110,90)]))
        else:                                                   # Mauer mit Fenstern und zweifluegligem Holztor
            l2=[(x0+.7,x0+2.1,1.1,3.2),(x1-2.1,x1-.7,1.1,3.2),((x0+x1)/2-1.45,(x0+x1)/2+1.45,0,3.3)]
            wand(x0,x1,0,z1,.5,l2,PUTZ,(176,166,148)); 
            for q in l2[:2]: r=laibung(q,.5,.66,.02,PUTZ,(166,156,138)); fenster(r,.66,[1,1,1],(70,78,74),ober=.6,ober_teile=[1,1,1],b=.06,raumx=.3,art='leer')
            q=l2[2]; flaeche(*q,.62,BLECH,(62,84,76))
            for k in range(14): u=q[0]+(q[1]-q[0])*k/14; box(u+.01,u+.197,.03,3.27,.58,.64,RAHMEN,(66,90,82),.01)
            box((q[0]+q[1])/2-.03,(q[0]+q[1])/2+.03,0,3.27,.55,.6,RAHMEN,(54,74,68),.01)
    for i in range(2):                                          # Pfeilervorlage
        x=i*a; flaeche(x-.5,x+.5,.0,6.0,-.11,FUGE,fu)
        for j in range(80):
            off=.0625 if j%2 else 0
            for k in range(-3,3):
                q0,q1=max(x+k*.25+off,x-.5),min(x+(k+1)*.25+off,x+.5)
                if q1-q0>.03: box(q0+.006,q1-.006,j*.075+.005,j*.075+.07,-.125,0,ZIEGEL,zf(R.random(),R.random()),0)
        box(x-.6,x+.6,0,.7,-.2,0,STEIN,sand,.04); box(x-.62,x+.62,5.95,6.15,-.22,0,STEIN,sand,.03)
    profil(0,W,[(0,6.15),(-.1,6.18),(-.2,6.28),(-.34,6.34),(-.34,6.52),(0,6.66)],STEIN,sand,False)
    n=30
    for i in range(n):                                          # Konsolfries und Bruestung
        x=i*W/n; box(x-.1,x+.1,6.7,7.35,-.22,0,ZIEGEL,zf(R.random(),R.random()),.02)
    profil(0,W,[(0,7.35),(-.28,7.37),(-.34,7.5),(0,7.6)],STEIN,sand,False); profil(0,W,[(0,8.72),(-.12,8.74),(-.12,8.92),(0,9.0)],STEIN,sand,False)
    return W,H,2,1

def ladenzelle(cx,cz,st):
    """Pfeiler, Sturz und Gesims jeder Zelle. Links und rechts bleibt reine Wandflaeche"""
    wand(cx,cx+4,cz,cz+4,0,[(cx+.38,cx+3.62,cz,cz+3.1)],STEIN,st,.5)
    for x in (cx,cx+3.64): box(x,x+.36,cz,cz+.5,-.035,0,STEIN,(128,122,114),0)
    profil(cx,cx+4,[(0,cz+3.78),(-.07,cz+3.8),(-.13,cz+3.86),(-.13,cz+3.95),(0,cz+4.0)],STEIN,st,False)
def laden():
    """neun Laeden von je 4 x 4 m: Schaufenster, Tueren, Markisen, Rollladen. Schrift kommt in textur.py"""
    W=H=12.0; st=(199,193,181); dunkel=(50,52,54); hell=(176,178,178)
    art=['markise','glas','cafe','tuer','markise2','glas2','glas','rollladen','cafe2']; schild=[(150,44,38),(236,236,232),(58,44,36),(40,62,92),(62,104,66),(228,196,70),(48,50,54),(96,98,100),(214,206,190)]
    for k in range(9):
        cx,cz=(k%3)*4.,(k//3)*4.; A=art[k]; x0,x1=cx+.38,cx+3.62; zo=cz+3.1; met=hell if k in(1,5) else dunkel; ladenzelle(cx,cz,st)
        box(x0+.02,x1-.02,cz+3.16,cz+3.7,-.13,0,EMAIL,schild[k],.015)
        if A=='rollladen':
            flaeche(x0,x1,cz,zo,.18,ALU,(130,130,128))
            for j in range(31): zz=cz+j*.1; fest.quad([(x0,.12,zz),(x1,.12,zz),(x1,.16,zz+.09),(x0,.16,zz+.09)],ALU,(152,152,150),rnd=.5,rnd2=.5)
            continue
        soc=.0 if A in('cafe','cafe2') else .45
        tuer={'tuer':(1.1,2.14),'cafe':(2.1,3.2),'cafe2':(.05,1.15)}.get(A,(0.06,1.06) if k%2 else (2.18,3.18)); ta,tb=x0+tuer[0],x0+tuer[1]
        raum(x0,x1,cz+.02,zo,.5,4.2,(x0+.02,x1-.02,cz+.04,zo-.02),R.choice([.85,.95,1.05]))
        if soc: box(x0,ta,cz,cz+soc,.06,.2,STEIN,(92,88,84),.01); box(tb,x1,cz,cz+soc,.06,.2,STEIN,(92,88,84),.01)
        felder=[(x0,ta),(tb,x1)]
        for a,b in felder:
            if b-a<.15: continue
            n=max(1,round((b-a)/1.3)); box(a,b,cz+soc,cz+soc+.06,.08,.2,ALU,met,.01); box(a,b,zo-.07,zo,.08,.2,ALU,met,.01)
            for j in range(n):
                p,q=a+(b-a)*j/n,a+(b-a)*(j+1)/n; box(p,p+.05,cz+soc,zo,.08,.2,ALU,met,.01); box(q-.05,q,cz+soc,zo,.08,.2,ALU,met,.01); scheibe(p+.05,q-.05,cz+soc+.06,zo-.07,.14)
            z=cz+soc+.12                                        # Auslage
            for e in range(3 if A!='cafe' else 1):
                u=a+.08
                while u<b-.2: w=R.uniform(.1,.34); hh=R.uniform(.12,.5); box(u,min(u+w,b-.05),z,z+hh,.5+e*.25,.7+e*.25,INNEN,R.choice([(206,120,70),(226,206,170),(150,40,40),(60,96,130),(240,236,226),(96,130,80),(214,180,90),(170,150,130),(70,66,64)])); u+=w+R.uniform(.02,.1)
                z+=.62; flaeche(a,b,z-.06,z-.03,.72+e*.25,INNEN,(170,150,120))
        box(ta,ta+.07,cz,zo,.1,.22,ALU,met,.01); box(tb-.07,tb,cz,zo,.1,.22,ALU,met,.01); box(ta,tb,cz+2.3,cz+2.38,.1,.22,ALU,met,.01); box(ta,tb,zo-.07,zo,.1,.22,ALU,met,.01); box(ta,tb,cz,cz+.12,.12,.22,ALU,met,.01)
        scheibe(ta+.07,tb-.07,cz+.12,cz+2.3,.17); scheibe(ta+.07,tb-.07,cz+2.38,zo-.07,.17); box(tb-.2,tb-.16,cz+.9,cz+1.5,.04,.1,ALU,(190,190,188),.01)
        if 'markise' in A:
            c=((176,52,44),(236,230,218)) if A=='markise' else ((58,104,72),(232,230,220)); n=18
            for j in range(n):
                a,b=x0-.05+(x1-x0+.1)*j/n,x0-.05+(x1-x0+.1)*(j+1)/n; q=c[j%2]; fest.quad([(a,-1.25,cz+2.5),(b,-1.25,cz+2.5),(b,-.02,cz+3.12),(a,-.02,cz+3.12)],STOFF,q,rnd=.5,rnd2=.5); fest.quad([(a,-1.25,cz+2.3),(b,-1.25,cz+2.3),(b,-1.25,cz+2.5),(a,-1.25,cz+2.5)],STOFF,q,rnd=.5,rnd2=.5)
        if A in('cafe','cafe2'):
            for u in (x0+.4,x0+1.4,x0+2.5): box(u,u+.06,cz+1.95,cz+2.5,1.0,1.06,INNEN,(40,40,40)); box(u-.14,u+.2,cz+1.75,cz+1.95,.95,1.2,INNEN,(255,226,170),.03)
    return W,H,3,3

def eingang():
    """neun ruhige Erdgeschosszellen von 4 x 4 m: Haustueren, Fenster, Tor, Kellerfenster auf Putz"""
    W=H=12.0; p=(206,194,168); s=(220,211,192); art=['tuer','fenster','fenster','tor','fenster2','tuer2','fenster2','garage','fenster']
    for k in range(9):
        cx,cz=(k%3)*4.,(k//3)*4.; A=art[k]; m=cx+2
        loch={'tuer':[(m-.75,m+.75,cz,cz+3.1)],'tuer2':[(m-.7,m+.7,cz,cz+2.9)],'fenster':[(cx+.75,cx+1.85,cz+1.15,cz+3.05),(cx+2.35,cx+3.45,cz+1.15,cz+3.05)],'fenster2':[(m-.95,m+.95,cz+1.1,cz+3.05)],'tor':[(cx+.6,cx+3.4,cz,cz+3.35)],'garage':[(cx+.55,cx+3.45,cz,cz+2.7)]}[A]
        wand(cx,cx+4,cz,cz+4,0,loch,PUTZ,p,.5)
        for j in range(7):                                      # Putzquaderung: feine Schattenfugen
            for q in ohne((cx,cx+4,cz+.72+j*.46,cz+.745+j*.46),loch): flaeche(*q,-.001,PUTZ,tuple(v*.72 for v in p),rnd=.5,rnd2=.5)
        for q in ohne((cx,cx+4,cz,cz+.62),loch): box(*q,-.05,0,PUTZ,(150,142,128),0)
        profil(cx,cx+4,[(0,cz+3.62),(-.06,cz+3.64),(-.12,cz+3.72),(-.2,cz+3.76),(-.2,cz+3.86),(0,cz+3.96)],STUCK,s,False)
        for h in loch:
            x0,x1,z0,z1=h
            if A.startswith('fenster'):
                gew=.14
                for a,b in ((x0-gew,x0),(x1,x1+gew)): box(a,b,z0-.02,z1+gew,-.05,.01,STUCK,s,.012)
                box(x0,x1,z1,z1+gew,-.05,.01,STUCK,s,.012); r=laibung(h,-.04,.17,.03,PUTZ,s); bank(x0-.14,x1+.14,z0+.012,.14,.17,BLECH,(140,142,142),.012,.06); fenster(r,.17,[1,1],(228,226,218),ober=.5,ober_teile=[1,1],b=.06,raumx=.4)
                kx=(x0+x1)/2; box(kx-.36,kx+.36,cz+.16,cz+.46,-.052,.0,FUGE,(38,38,40),0)
                for j in range(7): box(kx-.33+j*.1,kx-.31+j*.1,cz+.16,cz+.46,-.07,-.05,ALU,(90,90,90),0)
            elif A.startswith('tuer'):
                c=(92,62,42) if A=='tuer' else (48,70,62); box(x0-.18,x0,z0,z1+.18,-.07,.01,STUCK,s,.02); box(x1,x1+.18,z0,z1+.18,-.07,.01,STUCK,s,.02); box(x0,x1,z1,z1+.18,-.07,.01,STUCK,s,.02); laibung(h,-.05,.3,.02,PUTZ,s)
                profil(x0-.3,x1+.3,[(0,z1+.2),(-.1,z1+.22),(-.28,z1+.28),(-.28,z1+.36),(0,z1+.42)],STUCK,s); zk=z1-.75; n=2
                for j in range(2):
                    a,b=x0+(x1-x0)*j/2,x0+(x1-x0)*(j+1)/2; box(a+.01,b-.01,z0+.05,zk,.26,.32,RAHMEN,c,.01); box(a+.1,b-.1,z0+.2,z0+.85,.235,.27,RAHMEN,tuple(v*1.12 for v in c),.03); box(a+.1,b-.1,z0+1.0,zk-.12,.235,.27,RAHMEN,tuple(v*.8 for v in c),.02); scheibe(a+.14,b-.14,z0+1.05,zk-.17,.23)
                box(x0,x1,zk,zk+.08,.22,.32,RAHMEN,c,.01); scheibe(x0+.06,x1-.06,zk+.08,z1-.04,.28); flaeche(x0,x1,zk,z1,.9,INNEN,(90,84,72)); box(x0-.1,x1+.1,cz,cz+.16,-.3,.1,STEIN,(150,145,136),.02); box(x1+.28,x1+.46,cz+1.3,cz+1.66,-.03,0,ALU,(190,188,180),.01)
            elif A=='tor':
                bogen((x0,x1,z0,z1),.4,PUTZ,p,'stich',.22,s,15,.05,stich=.7,rmid=STUCK); laibung(h,0,.4,.02,PUTZ,s)
                for j in range(12): a=x0+(x1-x0)*j/12; box(a+.008,a+(x1-x0)/12-.008,z0+.05,z1,.36,.42,RAHMEN,(84,58,40),.012)
                box((x0+x1)/2-.04,(x0+x1)/2+.04,z0+.05,z1,.32,.38,RAHMEN,(70,48,34),.01)
                for zz in (.5,1.5,2.5): box(x0,x1,z0+zz,z0+zz+.1,.33,.38,RAHMEN,(76,52,36),.01)
            else:
                laibung(h,0,.25,.02,PUTZ,s)
                for j in range(9): zz=z0+(z1-z0)*j/9; box(x0+.02,x1-.02,zz+.01,zz+(z1-z0)/9-.01,.22,.28,ALU,(150,152,150),.015)
    return W,H,3,3

def dom():
    """Berliner Dom: zwei Achsen mit Kolossalordnung, Attika und Balustrade"""
    W,H,a=15.0,44.0,7.5; ks=(196,184,160); dk=(186,173,148); f=steinfarbe(ks,18,10); rahm=(90,84,74)
    u=[(i*a+2.45,i*a+5.05,8.2,14.6) for i in range(2)]; o=[(i*a+2.55,i*a+4.95,18.4,25.6) for i in range(2)]; k=[(i*a+2.9,i*a+4.6,2.0,5.2) for i in range(2)]; t=[(i*a+2.7,i*a+4.8,34.2,37.4) for i in range(2)]
    platten(W,6.5,1.5,.65,.5,.07,k,STEIN,ks,(140,128,108),.07,f); platten(W,37.5,1.5,.75,.5,.016,u+o+t,STEIN,ks,(134,123,104),.01,f,0,6.5)
    box(0,W,0,1.1,-.3,0,STEIN,dk,0); profil(0,W,[(0,6.3),(-.2,6.35),(-.34,6.5),(-.5,6.6),(-.5,6.85),(0,7.1)],STEIN,ks,False)
    for h in k: r=laibung(h,0,.5,.04,STEIN,dk); bogen(h,.5,STEIN,ks,'stich',.5,dk,9,.08,stich=.4); fenster(r,.5,[1,1],rahm,b=.09,raumx=.4,art='leer')
    for i,h in enumerate(u):
        gewaende(h,.4,.2,dk); r=laibung(h,-.2,.5,.05,STEIN,dk); giebel(h[0]-.75,h[1]+.75,h[3]+.62,True,ks,1.3,.55); fenster(r,.5,[1,1],rahm,ober=1.9,ober_teile=[1,1],b=.1,raumx=.4,art='leer')
        profil(h[0]-.7,h[1]+.7,[(0,h[2]-.4),(-.2,h[2]-.35),(-.42,h[2]-.2),(-.42,h[2]),(.5,h[2]+.15)],STEIN,ks)
    for h in o:
        r=laibung(h,0,.6,.05,STEIN,dk); bogen(h,.6,STEIN,ks,'rund',.6,dk,15,.14,farbe=steinfarbe(dk,12)); m=(h[0]+h[1])/2; box(m-.28,m+.28,h[3]-.1,h[3]+.95,-.34,0,STEIN,ks,.08); fenster(r,.6,[1,1],rahm,ober=1.35,ober_teile=[1,1],b=.1,raumx=.4,art='leer')
        for zz in (h[2]+1.6,h[2]+3.2): box(h[0]+.1,h[1]-.1,zz,zz+.06,.55,.62,RAHMEN,rahm,.01)
        profil(h[0]-.5,h[1]+.5,[(0,h[2]-.45),(-.2,h[2]-.4),(-.4,h[2]-.2),(-.4,h[2]),(.6,h[2]+.15)],STEIN,ks)
    for i in range(2):                                          # Halbsaeulenpaare ueber zwei Geschosse
        for dx in (-.95,.95):
            x=i*a+dx; r=.66; zu,zo=7.1,28.2; n=20
            box(x-.95,x+.95,zu,zu+.6,-1.1,0,STEIN,ks,.04); box(x-.84,x+.84,zu+.6,zu+1.1,-1.0,0,STEIN,ks,.12)
            for j in range(n):
                w0,w1=math.pi*j/n,math.pi*(j+1)/n; e=.05 if j%2 else 0; P=[(x-(r-e)*math.cos(w),-(r-e)*math.sin(w)*1.0-.12) for w in (w0,w1)]
                fest.quad([(P[0][0],P[0][1],zu+1.1),(P[1][0],P[1][1],zu+1.1),(P[1][0],P[1][1],zo-1.9),(P[0][0],P[0][1],zo-1.9)],STEIN,tuple(v*(.8 if j%2 else 1) for v in ks),rnd=.5,rnd2=.5)
            for q in range(3):
                for j in range(6): v=x-.78+1.56*(j+.5)/6; box(v-.13,v+.13,zo-1.9+q*.5,zo-1.2+q*.5,-.9-q*.12,0,STEIN,ks,.08)
            box(x-1.0,x+1.0,zo-.32,zo,-1.15,0,STEIN,ks,.04)
    box(0,W,28.2,29.2,-.95,0,STEIN,ks,0); box(0,W,28.7,29.2,-1.0,0,STEIN,ks,0); box(0,W,29.2,30.5,-.85,0,STEIN,ks,0)
    for i in range(32): x=i*W/32; box(x+.08,x+.36,30.5,30.95,-1.2,0,STEIN,ks,.03)
    profil(0,W,[(-.8,30.9),(-1.25,30.95),(-1.35,31.1),(-1.8,31.2),(-1.8,31.55),(-1.95,31.75),(0,32.1)],STEIN,ks,False)
    for h in t: gewaende(h,.3,.15,dk); r=laibung(h,-.15,.4,.04,STEIN,dk); fenster(r,.4,[1,1],rahm,b=.09,raumx=.4,art='leer')
    for i in range(2):
        x=i*a; box(x-1.5,x+1.5,32.1,39.6,-.35,0,STEIN,ks,.05); box(x-1.1,x+1.1,33.2,38.6,-.42,0,STEIN,dk,.1)
    profil(0,W,[(0,39.3),(-.3,39.4),(-.45,39.6),(-.7,39.7),(-.7,40.0),(0,40.4)],STEIN,ks,False)
    flaeche(0,W,40.3,43.2,.35,STEIN,tuple(v*.45 for v in ks)); box(0,W,40.3,40.8,-.2,.3,STEIN,ks,.0); box(0,W,42.8,43.3,-.25,.3,STEIN,ks,.0)
    for i in range(24):
        x=i*W/24
        if i%12 in(0,11,1): continue
        box(x-.15,x+.15,40.8,42.8,-.1,.2,STEIN,ks,.1)
    for i in range(2): x=i*a; box(x-.9,x+.9,40.3,43.7,-.35,.3,STEIN,ks,.05)
    box(0,W,43.3,44.0,.0,.3,STEIN,dk,0)
    return W,H,2,1
def parkinn():
    """Hotelturm am Alexanderplatz: buendige, blaeulich-silberne Spiegelglashaut, Geschosse von 2,88 m"""
    W,H,g,a=15.0,14.4,2.88,1.5; alu=(188,194,198)
    for f in range(5):
        z=f*g
        for i in range(10):                                    # Bruestung aus hinterlegtem Glas
            x=i*a; box(x+.016,x+a-.016,z+.02,z+1.0,.02,.07,EMAIL,(150,170,186),.006)
        flaeche(0,W,z,z+1.02,.075,FUGE,(74,80,86))
        for i in range(10):
            x0,x1=i*a+.03,(i+1)*a-.03; zu,zo=z+1.03,z+2.86; raum(x0-.02,x1+.02,zu-.5,zo+.02,.12,4.,(x0,x1,zu,zo),R.choice([.5,.6,.75]))
            rahmen(x0,x1,zu,zo,.03,.028,alu,ALU,fase=.006); scheibe(x0+.026,x1-.026,zu+.026,zo-.026,.045)
            q=R.choices(['store','leer','seite','halb','rollo'],[30,26,26,10,8])[0]; deko(x0+.03,x1-.03,zu,zo,.2,q)
    for i in range(10):
        for x in ([0,W] if i==0 else [i*a]): profil_v(x,.022,.03 if i%2 else .075,0,H,alu)
    for f in range(5): z=f*g; box(0,W,z+.99,z+1.03,-.012,.08,ALU,alu,.005); box(0,W,z-.015,z+.02,-.012,.08,ALU,alu,.005)
    return W,H,10,5

def behrens():
    """Berolina- und Alexanderhaus: Muschelkalkraster, quadratische Fenster mit Sprossen, alle acht Achsen ein Treppenhaus aus Glas"""
    W,H,g,a=29.7,18.0,3.6,3.3; ks=(206,197,176); dk=(190,180,158); rahm=(96,92,84); loch=[(i*a+.48,i*a+2.82,f*g+.82,f*g+3.16) for f in range(5) for i in range(8)]; tr=(8*a+.5,8*a+2.8,-.01,H+.01)
    quad=[(h[0]+.12+j*.74,h[0]+.12+j*.74+.6,h[2]-.68,h[2]-.16) for h in loch for j in range(3)]
    platten(W,H,1.65,.9,0,.009,loch+quad+[tr],STEIN,ks,(142,134,118),.01,steinfarbe(ks,12,6))
    for q in quad: i=laibung(q,0,.05,.012,STEIN,dk); flaeche(*i,.05,STEIN,tuple(v*.93 for v in ks),rnd=.4,rnd2=.5)
    for h in loch:
        for b,yy in ((.13,-.035),): box(h[0]-b,h[0],h[2]-.02,h[3]+b,yy,.02,STEIN,dk,.012); box(h[1],h[1]+b,h[2]-.02,h[3]+b,yy,.02,STEIN,dk,.012); box(h[0],h[1],h[3],h[3]+b,yy,.02,STEIN,dk,.012)
        r=laibung(h,-.03,.22,.02,STEIN,dk); bank(h[0]-.1,h[1]+.1,h[2]+.01,.08,.2,BLECH,(128,126,120),.02,.04)
        fenster(r,.22,[1,1,1],rahm,b=.055,raumx=.3,art=R.choices(['leer','store','rollo','rollo2','halb'],[58,10,18,6,8])[0])
        for k in (1,2): zz=r[2]+(r[3]-r[2])*k/3; box(r[0]+.06,r[1]-.06,zz-.02,zz+.02,.222,.262,RAHMEN,rahm,.006)
    x0,x1=tr[:2]                                                # Treppenhaus: durchgehendes Glasband mit kleinen Scheiben
    for x in (x0,x1): fest.quad([(x,0,0),(x,.3,0),(x,.3,H),(x,0,H)],STEIN,dk)
    for f in range(5):
        z=f*g; raum(x0-.3,x1+.3,z+.02,z+g-.02,.42,3.4,(x0+.02,x1-.02,z+.04,z+g-.04),R.choice([.6,.75])); box(x0,x1,z-.1,z+.1,.36,.44,INNEN,(120,116,108))
        for k in range(4):
            for j in range(3): scheibe(x0+(x1-x0)*j/3+.03,x0+(x1-x0)*(j+1)/3-.03,z+k*g/4+.03,z+(k+1)*g/4-.03,.31)
            box(x0,x1,z+k*g/4-.025,z+k*g/4+.025,.27,.34,RAHMEN,rahm,.008)
    for j in range(4): x=x0+(x1-x0)*j/3; box(x-.03,x+.03,0,H,.26,.35,RAHMEN,rahm,0)
    for f in range(5): profil(0,8*a+.2,[(0,f*g-.04),(-.03,f*g-.03),(-.03,f*g+.05),(0,f*g+.06)],STEIN,ks,False)
    return W,H,9,5

def kaufhaus():
    """Warenhaus am Platz: heller Travertin in grossen Platten, je Achse ein hohes, tief sitzendes Glasfeld"""
    W,H,g,a=24.0,16.8,5.6,6.0; ks=(218,206,180); rahm=(58,56,54); loch=[(i*a+1.15,i*a+4.85,f*g+.75,f*g+4.65) for f in range(3) for i in range(4)]
    platten(W,H,1.5,.7,0,.010,loch,STEIN,ks,(150,140,120),.012,steinfarbe(ks,18,9))
    for n,h in enumerate(loch):
        x0,x1,z0,z1=h; r=laibung(h,0,.55,.02,STEIN,(196,184,158)); bank(x0+.02,x1-.02,z0+.01,.03,.52,BLECH,(120,118,114),.015,.05); rahmen(*r,.55,.07,rahm)
        raum(x0-.8,x1+.8,z0-.5,z1+.3,.72,5.5,(x0+.03,x1-.03,z0+.03,z1-.03),R.choice([.8,.95,1.05]))
        X=[r[0]+(r[1]-r[0])*k/3 for k in range(4)]; zk=r[2]+(r[3]-r[2])*.68
        for k in range(3):
            scheibe(X[k]+.05,X[k+1]-.05,r[2]+.07,zk-.04,.6); scheibe(X[k]+.05,X[k+1]-.05,zk+.04,r[3]-.07,.6)
            if k: box(X[k]-.035,X[k]+.035,r[2],r[3],.54,.63,RAHMEN,rahm,.01)
        box(r[0],r[1],zk-.035,zk+.035,.54,.63,RAHMEN,rahm,.01); q=R.random()
        if q<.34:                                              # heller Screen von oben
            t=R.choice([.32,.32,.68,1.]); flaeche(r[0]+.05,r[1]-.05,r[3]-(r[3]-r[2])*t,r[3]-.05,.68,STOFF,R.choice([(214,210,200),(202,200,194)]))
        elif q<.62:                                            # Warentraeger und Figuren im Verkaufsraum
            for _ in range(R.randint(3,6)): w=R.uniform(.3,.9); u=R.uniform(r[0]+.1,r[1]-.2-w); box(u,u+w,z0-.4,z0+R.uniform(.6,1.8),1.3+R.random(),1.9+R.random(),INNEN,R.choice([(190,180,164),(120,96,78),(90,104,120),(170,80,66),(226,222,212)]))
        for k in range(4): u=r[0]+.3+k*(r[1]-r[0]-.6)/3; box(u-.28,u+.28,z1+.02,z1+.1,1.2,1.35,INNEN,(255,246,226))   # Lichtleisten
    for f in range(3): z=f*g; box(0,W,z-.03,z+.03,-.0,.03,FUGE,(120,112,96),0); profil(0,W,[(0,z+.08),(-.04,z+.09),(-.04,z+.24),(0,z+.26)],STEIN,ks,False)
    return W,H,4,3

def rohbau():
    """Rohbau: Geschossdecken, Stuetzen, Absturzsicherung, Stuetzen aus Stahl, einzelne geschlossene Felder und ein Geruestfeld"""
    W,H,g,a=28.8,18.5,3.7,7.2; be=(168,165,157); be2=(150,148,142); holz=(206,170,104)
    def farbe(r,r2): d=(r-.5)*16; return (be[0]+d,be[1]+d,be[2]+d*.9)
    for f in range(5):
        z=f*g
        for i in range(8): r=R.random(); box(i*3.6,(i+1)*3.6,z+g-.34,z+g,0,.5,BETON,farbe(r,.5),0)       # Deckenrand, Schalungsstoesse
        box(0,W,z+g-.36,z+g-.33,-.0,.5,FUGE,(96,94,90),0); fest.quad([(0,.5,z+.0),(W,.5,z+.0),(W,8,z+.0),(0,8,z+.0)],BETON,be2); fest.quad([(0,.4,z+g-.34),(W,.4,z+g-.34),(W,8,z+g-.34),(0,8,z+g-.34)],BETON,(138,136,131)); flaeche(0,W,z,z+g,8.,INNEN,(58,58,58))
        for i in range(8):
            x=i*3.6
            if i%2==0: [box(max(0,q-.28),min(W,q+.28),z,z+g-.34,.55,1.1,BETON,farbe(R.random(),.5),.02) for q in ([0,W] if i==0 else [x])]
            else: box(x-.2,x+.2,z,z+g-.34,4.2,4.7,BETON,be2,.0)
        for i in range(4):
            x0,x1=i*a+.3,(i+1)*a-.3; q=R.random()
            if i==2: continue                                    # Geruestfeld, siehe unten
            if q<.16:                                            # gemauert oder betoniert, mit Oeffnung
                l=(x0+2.4,x0+3.8,z+.9,z+2.5); wand(x0,x1,z,z+g-.34,.45,[l],BETON,(176,172,163),.5); laibung(l,.45,.8,.0,BETON,be2)
            elif q<.34:                                          # Folie vor dem Wind
                u=x0
                while u<x1-.3: b=R.uniform(.6,1.1); y=.42+R.uniform(0,.12); fest.quad([(u,y,z+.1),(min(u+b,x1),y+R.uniform(-.06,.06),z+.1),(min(u+b,x1),y+.05,z+g-.4),(u,y+.05,z+g-.4)],STOFF,(206,214,216)); u+=b
            elif q<.46: vorhang(x0,x1,z,z+g-.34,.5,(220,206,160),.5,.03)                                  # Daemmung
            else:
                for _ in range(R.randint(2,7)): u=R.uniform(x0+.2,x1-.2); y=R.uniform(1.4,4); box(u-.035,u+.035,z,z+g-.34,y,y+.07,ALU,R.choice([(200,164,40),(170,60,44),(150,150,150)]),0)      # Deckenstuetzen
                for _ in range(R.randint(0,3)): u=R.uniform(x0+.3,x1-1.8); w=R.uniform(.8,1.6); box(u,u+w,z,z+R.uniform(.3,1.1),1.2,2.2,INNEN,R.choice([(206,184,132),(176,178,180),(96,120,150),(190,90,70)]))
            for zz in (.12,.55,1.02): box(x0-.3,x1+.3,z+zz-.07,z+zz+.07,.02,.05,INNEN,tuple(v*R.uniform(.86,1.06) for v in holz),0)       # Seitenschutz aus Brettern
            for k in range(4): u=x0+(x1-x0)*k/3; box(u-.025,u+.025,z,z+1.12,.05,.1,ALU,(168,150,60),0)
    x0,x1=2*a,3*a                                                # Geruest mit Netz
    for k in range(4):
        u=x0+(x1-x0)*k/3; box(u-.03,u+.03,0,H,-1.0,-.94,ALU,(172,174,172),0); box(u-.03,u+.03,0,H,-.3,-.24,ALU,(172,174,172),0)
    n=int(round(H/1.85))
    for k in range(n):
        z=k*1.85; box(x0,x1,z,z+.05,-1.0,-.25,INNEN,(170,146,104),0); box(x0,x1,z+.98,z+1.03,-1.0,-.96,ALU,(176,178,176),0); box(x0,x1,z+.5,z+.55,-1.0,-.96,ALU,(176,178,176),0)
        if k%3!=1:
            u=x0
            while u<x1-.2: b=min(1.2,x1-u); ph=R.uniform(-.05,.05); fest.quad([(u,-1.04+ph,z+.03),(u+b,-1.04-ph,z+.03),(u+b,-1.04+ph,z+1.82),(u,-1.04-ph,z+1.82)],STOFF,(150,166,156)); u+=1.2
    return W,H,4,5

def schaufenster():
    """Erdgeschoss ohne Schrift: je Reihe 12 m durchlaufend. Unten Warenhaus, Mitte Buerofoyer, oben Gastronomie"""
    W=H=12.0; st=(206,197,178); dunkel=(44,45,47); hell=(150,152,154)
    for k in range(3):
        cz=k*4.; zo=cz+3.2; met=(dunkel,hell,dunkel)[k]; w0=(st,(150,148,143),(112,108,102))[k]
        feld=[(.28,5.72),(6.28,11.72)] if k==0 else [(.18,11.82)] if k==1 else [(.25,3.75),(4.25,7.75),(8.25,11.75)]
        L=[(a,b,cz,zo) for a,b in feld]; wand(0,W,cz,cz+4,0,L,STEIN,w0,.5)
        box(0,W,zo+.06,cz+3.72,-.09,0,EMAIL,((62,60,57),(70,74,77),(52,50,48))[k],.015); profil(0,W,[(0,cz+3.78),(-.06,cz+3.8),(-.11,cz+3.87),(-.11,cz+3.94),(0,cz+4.)],STEIN,w0,False)   # Band ohne Text
        for a,b,z0,z1 in L:
            for x in (a,b): fest.quad([(x,0,cz),(x,.35,cz),(x,.35,zo),(x,0,zo)],STEIN,tuple(v*.86 for v in w0))
            fest.quad([(a,0,zo),(b,0,zo),(b,.35,zo),(a,.35,zo)],STEIN,tuple(v*.8 for v in w0))
        raum(0,W,cz+.01,zo+.3,.5,6.,(.15,W-.15,cz+.02,zo+.1),(.95,.8,.75)[k])
        for a,b,z0,z1 in L:
            n=max(1,round((b-a)/(1.8,1.48,1.17)[k])); X=[a+(b-a)*j/n for j in range(n+1)]; tuer={0:{(1,2)},1:{(3,4),(4,5)},2:{(1,2)}}[k]; s=(.12,.06,.4)[k]
            for j in range(n):
                p,q=X[j],X[j+1]; t=(j,j+1) in tuer and (k!=0 or a<1); u=.06 if t else s
                if not t and s>.1: box(p,q,cz,cz+s,.16,.3,STEIN,(78,74,70),.01)
                if t:
                    m=(p+q)/2; box(p,q,cz+2.42,cz+2.5,.16,.28,ALU,met,.01); scheibe(p+.06,m-.035,cz+.1,cz+2.42,.24); scheibe(m+.035,q-.06,cz+.1,cz+2.42,.24); box(m-.035,m+.035,cz,cz+2.42,.17,.27,ALU,met,.01); box(p,q,cz,cz+.1,.18,.27,ALU,met,.01); scheibe(p+.06,q-.06,cz+2.5,zo-.05,.24)
                    for x in (m-.12,m+.09): box(x,x+.03,cz+.85,cz+1.6,.1,.15,ALU,(196,196,194),0)
                else: scheibe(p+.03,q-.03,cz+u+.03,zo-.05,.22)
            for x in X: box(x-.03,x+.03,cz,zo,.15,.3,ALU,met,.01)
            box(a,b,zo-.06,zo,.15,.3,ALU,met,.01)
        if k==0:                                               # Auslage: Figuren, Sockel, Rueckwand in Stufen
            for a,b in feld:
                if a>1: flaeche(a,b,cz+.1,cz+2.7,1.9,INNEN,(196,188,176))
                u=a+.3
                while u<b-.5:
                    if a<1 and 1.6<u<4: u=4.; continue
                    q=R.random(); c=R.choice([(60,62,70),(160,52,46),(226,220,206),(70,92,120),(196,160,110),(44,44,46),(120,132,98)])
                    if q<.6:                                    # Figur
                        box(u+.02,u+.16,cz+.14,cz+.95,1.0,1.12,INNEN,tuple(v*.7 for v in c),.03); box(u+.2,u+.34,cz+.14,cz+.95,1.0,1.12,INNEN,tuple(v*.7 for v in c),.03); box(u-.02,u+.38,cz+.92,cz+1.55,.96,1.18,INNEN,c,.06); box(u+.11,u+.25,cz+1.58,cz+1.8,.99,1.15,INNEN,(214,190,168),.05); u+=R.uniform(.6,1.0)
                    else: w=R.uniform(.4,.8); hh=R.uniform(.35,.9); box(u,u+w,cz+.12,cz+hh,.9,1.4,INNEN,(222,218,210)); box(u+.1,u+w-.1,cz+hh,cz+hh+R.uniform(.12,.3),1.,1.25,INNEN,c,.02); u+=w+R.uniform(.3,.8)
            for j in range(9): u=.8+j*1.3; box(u-.05,u+.05,zo-.2,zo-.08,.9,1.,INNEN,(255,244,220),.01)
        if k==1:                                               # Foyer: Tresen, Saeulen, Lichtdecke
            for j in range(5): u=1.2+j*2.4; box(u-.7,u+.7,zo+.16,zo+.2,1.5,2.9,INNEN,(255,252,240))
            box(1.2,4.2,cz,cz+1.1,4.2,4.8,INNEN,(120,92,66),.02); box(8.6,10.6,cz,cz+.75,3.4,4.2,INNEN,(70,72,76),.03)
            for u in (3.4,8.2): box(u-.25,u+.25,cz,zo+.3,2.6,3.1,INNEN,(186,184,178))
        if k==2:                                               # Gastronomie: Tische, Stuehle, Lampen
            for j in range(8):
                u=.6+j*1.45; box(u,u+.7,cz+.7,cz+.75,1.3,2.,INNEN,(130,92,60)); box(u+.32,u+.38,cz,cz+.7,1.6,1.66,INNEN,(40,40,40)); box(u-.22,u-.02,cz,cz+.9,1.4,1.8,INNEN,(64,48,38),.02); box(u+.3,u+.36,cz+2.1,cz+3.3,1.6,1.64,INNEN,(40,40,40)); box(u+.18,u+.48,cz+1.95,cz+2.15,1.5,1.75,INNEN,(255,214,150),.05)
    return W,H,3,3

W,H,ACH,GES={'behrens':behrens,'kaufhaus':kaufhaus,'rohbau':rohbau,'schaufenster':schaufenster,'parkinn':parkinn,'platte':platte,'glas':glas60,'stein':stein,'altbau':altbau,'band':band,'ziegel':ziegel,'klassik':klassik,'raster':raster,'rathaus':rathaus,'kirche':kirche,'bogen':viadukt,'laden':laden,'eingang':eingang,'dom':dom}[stil]()

# ------------------------------------------------------------------ Szene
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
    me=bpy.data.meshes.new(name); me.from_pydata(n.v,[],n.f); k=[len(f) for f in n.f]
    for an,dat in (('alb',[(*c,1) for c in n.c]),('dat',[(*c,1) for c in n.m])):
        at=me.attributes.new(an,'FLOAT_COLOR','FACE'); at.data.foreach_set('color',np.array(dat,'f').ravel())
    at=me.attributes.new('loc','FLOAT_COLOR','CORNER'); at.data.foreach_set('color',np.array([(u,v,0,1) for q in n.uv for u,v in q],'f').ravel())
    me.materials.append(mat); L=[]
    for i in (-1,0,1):
        for j in (-1,0,1):
            o=bpy.data.objects.new(f'{name}{i}{j}',me); o.location=(i*W,0,j*H); sc.collection.objects.link(o); L.append(o)
    return L
OF=objekt(fest,'fest'); OG=objekt(glas,'glas')
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=W; cam.sensor_fit='HORIZONTAL'; cam.clip_end=100
co=bpy.data.objects.new('c',cam); co.location=(W/2,-20,H/2); co.rotation_euler=(math.pi/2,0,0); sc.collection.objects.link(co); sc.camera=co
# Himmelskuppel: oben hell, Boden dunkel reflektierend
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
    for i in range(6):                      # GPU wird mit anderen Laeufen geteilt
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
out={}
rendern('d1',4096,1,True,.01,False); p,n=lesen('d1'); print(n)
def drei(p,n,s,xyz=False): 
    return wahl(p,n,s,'XYZ' if xyz else 'RGB')
out['alb1']=drei(p,n,'alb').astype('f2'); out['dat1']=drei(p,n,'dat').astype('f2'); out['loc']=drei(p,n,'loc').astype('f2'); out['nor']=drei(p,n,'Normal',True).astype('f2')
rendern('d2',4096,1,False,.01,False); p,n=lesen('d2')
out['alb2']=drei(p,n,'alb').astype('f2'); out['dat2']=drei(p,n,'dat').astype('f2')
rendern('l',2048,192,False,1.0,False); p,n=lesen('l')
out['ao']=p[...,[j for j,x in enumerate(n) if '.AO.' in x or 'Ambient Occlusion' in x][:1]].astype('f2')
out['licht']=(drei(p,n,'Diffuse Direct')+drei(p,n,'Diffuse Indirect')).astype('f2') if any('Diffuse Direct' in x for x in n) else (drei(p,n,'DiffDir')+drei(p,n,'DiffInd')).astype('f2')
np.savez(f'{aus}/{stil}.npz',**out); json.dump(dict(breite_m=W,hoehe_m=H,achsen=ACH,geschosse=GES),open(f'{aus}/{stil}.json','w'))
for q in ('d1','d2','l'): os.remove(f'{aus}/{stil}_{q}.exr')
print('FERTIG',stil,len(fest.f),len(glas.f))
