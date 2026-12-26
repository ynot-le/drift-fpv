# Spree und Spreekanal liegen tiefer als die Stadt: Gelaende mit Aussparung, Kaimauern, Bruecken, Wasserspiegel und Gelaender.
# Wasserflaechen aus berlin.json, Bruecken aus den gemessenen Hoehen (DOM1 und bDOM: was im Wasser deutlich ueber dem Spiegel liegt
# und eine Strasse oder einen Weg traegt). Nach 05_hoehen.py auf dem mini in ~/drift-berlin: .venv/bin/python tools/36_wasser.py
# Schreibt out/karte/gelaende.glb (boden_nah, boden_mitte, boden_fern, wasser, wand_stein__kai, gelaender) und gelaende.json (Physik).
import sys,json,math,struct,numpy as np
sys.path.insert(0,'tools')
from umrechnung import utm
import shapely
from shapely import make_valid,contains_xy,constrained_delaunay_triangles as cdt
from shapely.geometry import Polygon,LineString,MultiPolygon,box,Point
from shapely.ops import unary_union,linemerge
from shapely.strtree import STRtree
from scipy.ndimage import label,binary_closing,binary_opening
TIEF,UNTEN=-3.2,-1.05                                                                  # Wasserspiegel und Unterkante der Bruecken
KARTE=box(-1640,-760,1640,1240);NAH=box(-409.6,-409.6,409.6,409.6);MITTE=box(-819.2,-819.2,819.2,819.2);WEIT=box(-6200,-5400,6200,6000)
B=json.load(open('berlin.json'));M=np.load('hoehen.npz')
teile=lambda g:[q for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and q.area>.01]
gx,gz=np.meshgrid(-1640+np.arange(3280)+.5,-760+np.arange(2000)+.5);E,N=utm(gx,gz);i,j=np.floor(5822000-N).astype(int).clip(0,3999),np.floor(E-390000).astype(int).clip(0,3999)
DGM,OBEN=M['dgm'][i,j],np.minimum(M['dom'][i,j],M['bdom'][i,j])
W=[]
for p in B['water']:
    if len(p)<4: continue
    g=make_valid(Polygon(p)).intersection(KARTE)
    if g.area<900: continue
    m=contains_xy(g,gx,gz)
    if m.any() and np.median(DGM[m])<33.6: W.append(g)
W=unary_union(W).buffer(1.2,join_style=2).buffer(-1.2,join_style=2).simplify(.35);W=unary_union([Polygon(q.exterior,[r for r in q.interiors if Polygon(r).area>40]) for q in teile(W) if q.area>900])
IN=contains_xy(W,gx,gz);pegel=np.where(gx<-130,30.8,32.4)
print('Wasser',round(W.area),'m2 in',len(teile(W)),'Flaechen')
# ---- Bruecken
wege=[(LineString(p),b,k) for p,b,k,*r in B['roads'] if len(p)>1]+[(LineString(p),3.2,2) for p,*r in B['tram'] if len(p)>1]
hoch=IN&(OBEN>pegel+np.where(gx<-130,2.1,.7))&(OBEN<pegel+9.2);hoch=binary_opening(binary_closing(hoch,np.ones((3,3))),np.ones((3,3)));lab,n=label(hoch)
from boden_lib import hol
HELL=hol(-1640,1640,-760,1240,3280,2000,4)[...,:3]@np.array([.3,.59,.11])
baum=STRtree([l for l,_,_ in wege]);BR=[];INSEL=[]
for k in range(1,n+1):
    jj,ii=np.nonzero(lab==k)
    if len(jj)<45: continue
    P=np.column_stack([gx[0,ii],gz[jj,0]]);F=unary_union([box(x-.5,z-.5,x+.5,z+.5) for x,z in P]) if len(P)<9000 else Polygon()
    tr=[wege[q] for q in baum.query(F,predicate='intersects')];tr=[(l.intersection(F.buffer(3)),b,c) for l,b,c in tr];tr=[(l,b,c) for l,b,c in tr if l.length>6]
    ufer=sorted(teile(F.buffer(2.2).difference(W)),key=lambda q:-q.area)[:2];richtung=None
    if not tr:
        a_,b_=(np.array(q.centroid.coords[0]) for q in ufer) if len(ufer)==2 and ufer[1].area>12 else (P[0],P[0]);R_=np.array(F.minimum_rotated_rectangle.exterior.coords);s_=sorted([np.hypot(*(R_[1]-R_[0])),np.hypot(*(R_[2]-R_[1]))])
        if np.hypot(*(a_-b_))>9 and F.area>90 and F.area/(s_[0]*s_[1])>.5: richtung=(b_-a_)/np.hypot(*(b_-a_))             # Steg von Ufer zu Ufer, in berlin.json ohne Weg
        else:
            if s_[1]>60 and s_[0]<26: INSEL.append(F.buffer(1.5,join_style=2).buffer(-1.2,join_style=2).simplify(1.1));print('  Mole bei',P.mean(0).round().tolist(),[round(float(v)) for v in s_])   # Schleusenmauern bleiben Land
            elif len(jj)>90: print('  ohne Weg',len(jj),P.mean(0).round().tolist(),[round(float(v)) for v in s_])
            continue
    # Hauptrichtung: laengengewichtet ueber alle Wege auf der Bruecke, grosse Strassen zaehlen mehr
    v=np.zeros(2)
    for l,b,c in tr:
        for q in getattr(l,'geoms',[l]):
            if q.geom_type!='LineString': continue
            a=np.array(q.coords);d=np.diff(a,axis=0)
            for e in d: w_=2*math.atan2(e[1],e[0]);v+=np.hypot(*e)*b*(1+(c>=2)*2)*np.array([math.cos(w_),math.sin(w_)])
    w_=math.atan2(v[1],v[0])/2;d=np.array([math.cos(w_),math.sin(w_)]) if richtung is None else richtung;q=np.array([-d[1],d[0]]);t,u=P@d,P@q
    u0,u1=np.percentile(u,[2.5,97.5])+[-.6,.6];
    # Was im Luftbild noch Wasser ist (zweite Haelfte der Muehlendammbruecke, erst danach gebaut), hat kein Bild fuer die Fahrbahn
    ub=np.arange(u0,u1,1.);lu=np.array([np.median(HELL[jj[(u>=x)&(u<x+1)],ii[(u>=x)&(u<x+1)]]) if ((u>=x)&(u<x+1)).sum()>5 else 0 for x in ub]);hk=np.flatnonzero(lu>66);hk=max(np.split(hk,np.flatnonzero(np.diff(hk)>3)+1),key=len) if len(hk) else hk
    if len(hk)>3 and lu.min()<60 and (lu<60).sum()>6: u0,u1=ub[hk[0]],ub[hk[-1]]+1;print('   ohne Bild',round((lu<60).sum()),'m Breite weggelassen')
    if u1-u0<2.2: continue
    s=np.array([d*(t.min()-14)+q*u0,d*(t.max()+14)+q*u0,d*(t.max()+14)+q*u1,d*(t.min()-14)+q*u1]);S=Polygon(s).intersection(W)
    S=unary_union([x for x in teile(S) if x.intersection(F).area>.45*x.area and x.area>30])
    if S.is_empty or F.intersection(S).area<.5*F.area: print('  verworfen',k,len(P),P.mean(0).round());continue
    BR.append(S);print('  Bruecke bei',P.mean(0).round().tolist(),'Breite',round(u1-u0,1),'Flaeche',round(S.area),'Wege',len(tr) if richtung is None else 'keine','Hoehe',round(float(np.median(OBEN[jj,ii])-pegel[jj,ii].mean()),1))
BR=unary_union(BR).buffer(.02,join_style=2).intersection(W);INSEL=unary_union(INSEL);W=W.difference(INSEL).buffer(-.01,join_style=2).buffer(.01,join_style=2);BR=BR.intersection(W);OFFEN=W.difference(BR).buffer(0);OFFEN=unary_union([q for q in teile(OFFEN) if q.area>25]);BR=unary_union([q for q in teile(W.difference(OFFEN).buffer(-.2,join_style=2).buffer(.2,join_style=2)) if q.area>20]);OFFEN=W.difference(BR).buffer(0)
print('Bruecken',len(teile(BR)),'offenes Wasser',round(OFFEN.area),'m2')
# ---- Netze
def netz(P):
    V,I,ix={},[],[]
    for q in teile(P):
        for t in cdt(q).geoms:
            c=np.array(t.exterior.coords)[:3];a=(c[1]-c[0])[0]*(c[2]-c[0])[1]-(c[1]-c[0])[1]*(c[2]-c[0])[0]
            if abs(a)<1e-5: continue
            if a>0: c=c[::-1]                                                          # von oben gesehen gegen den Uhrzeiger (x Ost, z Sued)
            for p in c: ix.append(V.setdefault((round(p[0],3),round(p[1],3)),len(V)))
    return np.array(list(V)),np.array(ix,np.uint32)
# Treppenschaechte der U-Bahn: oberste Stufe x/z, Laufrichtung nach unten, Breite, Laenge (wie in src/berlin.js, abgang)
LOECHER=[(80.72,41.25,0,4.25,9.35),(-261.2,322.7,2.262,4.5,10.5)]
LAND=WEIT.difference(OFFEN).difference(unary_union([Polygon([(x+a*math.cos(w)+t*math.sin(w),z-a*math.sin(w)+t*math.cos(w)) for a,t in ((-b/2,0),(b/2,0),(b/2,l),(-b/2,l))]) for x,z,w,b,l in LOECHER]))
OUT={}
for n,P in dict(boden_nah=NAH.intersection(LAND),boden_mitte=MITTE.difference(NAH).intersection(LAND),boden_fern=WEIT.difference(MITTE).intersection(LAND)).items():
    v,ix=netz(P);OUT[n]=dict(pos=np.column_stack([v[:,0],np.zeros(len(v)),v[:,1]]),ix=ix);print(n,len(ix)//3,'Dreiecke')
v,ix=netz(W);OUT['wasser']=dict(pos=np.column_stack([v[:,0],np.full(len(v),TIEF),v[:,1]]),ix=ix)
# Kai: Mauern, Abdecksteine, Brueckenseiten, Untersichten. uv in Modulen des Stils stein, Farbe = Faktor/1,25, vierter Wert 190 = fensterlos
FM=json.load(open('fassaden.json'))['stein'];BM,HM=FM['breite_m'],FM['hoehe_m'];K=dict(pos=[],nor=[],uv=[],col=[],ix=[]);G=dict(pos=[],uv=[],ix=[])
def viereck(p,n,uv,f):
    o=len(K['pos']);K['pos']+=[tuple(map(float,q)) for q in p];K['nor']+=[tuple(map(float,n))]*len(p);K['uv']+=[(a/BM,1-b/HM) for a,b in uv];K['col']+=[tuple(int(min(255,204*c)) for c in q)+(190,) for q in (f if isinstance(f,list) else [f]*len(p))];K['ix']+=[o,o+1,o+2,o,o+2,o+3]
STEIN,NASS,BETON,DUNKEL=(.80,.79,.76),(.40,.42,.36),(.92,.90,.86),(.26,.26,.25)
def aussen(r,loch): c=np.array(r.coords);return c if (r.is_ccw)!=loch else c[::-1]
def rand(q): yield np.array(shapely.geometry.polygon.orient(q,1).exterior.coords);yield from (np.array(r.coords) for r in shapely.geometry.polygon.orient(q,1).interiors)
KR=KARTE.exterior;lage=0.
def am_rand(p,q): return KR.distance(Point(*(p+q)/2))<.3
brand=unary_union([q.boundary for q in teile(BR)]) if not BR.is_empty else LineString()
land=lambda p,n,w=.5:not W.contains(Point(*(p+n*w)))
for q in teile(W):                                                                     # Ufermauern, auch unter den Bruecken
    for c in rand(q):
        lage=0.
        for a,b in zip(c[:-1],c[1:]):
            l=float(np.hypot(*(b-a)))
            if l<.02: continue
            d=(b-a)/l;n=np.array([-d[1],d[0]]);n=n if W.contains(Point(*((a+b)/2+n*.05))) else -n            # zum Wasser hin
            if am_rand(a,b): viereck([(a[0],0,a[1]),(b[0],0,b[1]),(b[0],TIEF,b[1]),(a[0],TIEF,a[1])],(n[0],0,n[1]),[(0,3),(l,3),(l,0),(0,0)],(.12,.14,.13));continue
            viereck([(a[0],0,a[1]),(b[0],0,b[1]),(b[0],TIEF+.75,b[1]),(a[0],TIEF+.75,a[1])],(n[0],0,n[1]),[(lage,3.2),(lage+l,3.2),(lage+l,.75),(lage,.75)],[STEIN,STEIN,NASS,NASS])
            viereck([(a[0],TIEF+.75,a[1]),(b[0],TIEF+.75,b[1]),(b[0],TIEF-.3,b[1]),(a[0],TIEF-.3,a[1])],(n[0],0,n[1]),[(lage,.75),(lage+l,.75),(lage+l,-.3),(lage,-.3)],NASS)
            lage+=l
def stuetzpunkte(c,w):                                                                 # um w nach aussen gerueckter Ring mit Gehrung (c geschlossen, n = Seite)
    P=c[:-1];m=len(P);aus=[]
    for k in range(m):
        a,b,e=P[k-1],P[k],P[(k+1)%m];u,v=b-a,e-b;u,v=u/max(np.hypot(*u),1e-9),v/max(np.hypot(*v),1e-9);nu,nv=np.array([u[1],-u[0]]),np.array([v[1],-v[0]]);s=nu+nv;L=s@s
        s=s/L*2 if L>.35 else nv;aus.append(b+s*w)
    return np.array(aus+[aus[0]])
HOCH=.11
for q in teile(OFFEN):                                                                 # Abdeckstein mit Gelaender rund um jede offene Flaeche
    for c in rand(q):
        lage=0.;c=c[np.r_[True,np.hypot(*np.diff(c,axis=0).T)>.03]]
        if len(c)<4: continue
        if np.hypot(*(c[0]-c[-1]))>1e-6: c=np.vstack([c,c[:1]])
        A_=stuetzpunkte(c,.55);I_=stuetzpunkte(c,-.07);Z_=stuetzpunkte(c,.3)
        for k in range(len(c)-1):
            a,b=c[k],c[k+1];l=float(np.hypot(*(b-a)))
            if am_rand(a,b) or l<.02: continue
            d=(b-a)/l;n=np.array([d[1],-d[0]]);uf=brand.distance(Point(*(a+b)/2))<.05;T_=(0,1,0)
            viereck([(*I_[k][:1],HOCH,I_[k][1]),(*I_[k+1][:1],HOCH,I_[k+1][1]),(*A_[k+1][:1],HOCH,A_[k+1][1]),(*A_[k][:1],HOCH,A_[k][1])],T_,[(lage,0),(lage+l,0),(lage+l,.55),(lage,.55)],BETON)
            viereck([(A_[k][0],HOCH,A_[k][1]),(A_[k+1][0],HOCH,A_[k+1][1]),(A_[k+1][0],-.05,A_[k+1][1]),(A_[k][0],-.05,A_[k][1])],(n[0],0,n[1]),[(lage,.2),(lage+l,.2),(lage+l,0),(lage,0)],BETON)
            tief=UNTEN if uf else -.16                                                  # Brueckenseite oder nur die Kante des Abdecksteins
            viereck([(I_[k][0],HOCH,I_[k][1]),(I_[k+1][0],HOCH,I_[k+1][1]),(I_[k+1][0],tief,I_[k+1][1]),(I_[k][0],tief,I_[k][1])],(-n[0],0,-n[1]),[(lage,1.2),(lage+l,1.2),(lage+l,0),(lage,0)],BETON if uf else STEIN)
            o=len(G['pos']);G['pos']+=[(Z_[k][0],HOCH,Z_[k][1]),(Z_[k+1][0],HOCH,Z_[k+1][1]),(Z_[k+1][0],HOCH+1.05,Z_[k+1][1]),(Z_[k][0],HOCH+1.05,Z_[k][1])];G['uv']+=[(lage,0),(lage+l,0),(lage+l,1.05),(lage,1.05)];G['ix']+=[o,o+1,o+2,o,o+2,o+3];lage+=l
v,ix=netz(BR) if not BR.is_empty else (np.zeros((0,2)),np.zeros(0,np.uint32));o=len(K['pos'])
for x,z in v: K['pos'].append((x,UNTEN,z));K['nor'].append((0,-1,0));K['uv'].append((x/BM,z/HM));K['col'].append(tuple(int(204*c) for c in DUNKEL)+(190,))
K['ix']+=[o+int(t) for t in ix]
OUT['wand_stein__kai']=dict(pos=np.array(K['pos']),nor=np.array(K['nor']),uv=np.array(K['uv']),col=np.array(K['col'],np.uint8),ix=np.array(K['ix'],np.uint32));OUT['gelaender']=dict(pos=np.array(G['pos']),uv=np.array(G['uv']),ix=np.array(G['ix'],np.uint32))
# ---- GLB
J=dict(asset=dict(version='2.0',generator='drift-berlin 36_wasser.py'),scene=0,scenes=[dict(nodes=[])],nodes=[],meshes=[],materials=[dict(name='platzhalter')],accessors=[],bufferViews=[],buffers=[]);bin_=b''
def feld(a,typ,ct,ziel,**k):
    global bin_
    b=a.tobytes();J['bufferViews'].append(dict(buffer=0,byteOffset=len(bin_),byteLength=len(b),target=ziel));bin_+=b+b'\0'*(-len(b)%4);J['accessors'].append(dict(bufferView=len(J['bufferViews'])-1,componentType=ct,count=len(a),type=typ,**k));return len(J['accessors'])-1
for n,o in OUT.items():
    p=o['pos'].astype(np.float32);at=dict(POSITION=feld(p,'VEC3',5126,34962,min=p.min(0).tolist(),max=p.max(0).tolist()))
    if 'nor' in o: at['NORMAL']=feld(o['nor'].astype(np.float32),'VEC3',5126,34962)
    if 'uv' in o: at['TEXCOORD_0']=feld(o['uv'].astype(np.float32),'VEC2',5126,34962)
    if 'col' in o: at['COLOR_0']=feld(o['col'],'VEC4',5121,34962,normalized=True)
    J['meshes'].append(dict(name=n,primitives=[dict(attributes=at,indices=feld(o['ix'],'SCALAR',5125,34963),material=0)]));J['nodes'].append(dict(name=n,mesh=len(J['meshes'])-1));J['scenes'][0]['nodes'].append(len(J['nodes'])-1)
J['buffers']=[dict(byteLength=len(bin_))];js=json.dumps(J,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
open('out/karte/gelaende.glb','wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(bin_))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(bin_),0x004E4942)+bin_)
ringe=lambda g:[[[[round(x,2),round(z,2)] for x,z in r.coords[:-1]] for r in [q.exterior,*q.interiors]] for q in teile(g)]
json.dump(dict(tief=TIEF,unten=UNTEN,wasser=ringe(OFFEN),bruecken=ringe(BR)),open('out/karte/gelaende.json','w'),separators=(',',':'))
print('GLB kB',round((len(js)+len(bin_))/1e3),'Kai',len(K['ix'])//3,'Gelaender',len(G['ix'])//3,'Dreiecke')
