# Strassenmoebel: Ampeln an Kreuzungen, BSR-Koerbe an Laternen, Fahrraeder an Buegeln, Poller an Platzkanten, Sonnenschirme vor Haeusern.
# Es gibt dafuer keine freien amtlichen Einzeldaten. Die Orte folgen Regeln (Kreuzung, Bordstein, Hauswand, freie Breite), sie sind also
# plausibel, nicht gemessen. Nach 38_leben.py auf dem mini in ~/drift-berlin: .venv/bin/python tools/39_moebel.py plan.json
# Schreibt in plan.json: ampeln, koerbe, raeder, poller, schirme, je [x, z, Drehung, Farbe oder nichts]
import sys,json,math,random,numpy as np
from collections import defaultdict
from scipy import ndimage as nd
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
random.seed(11);P=sys.argv[1];plan=json.load(open(P));M=np.load('out/belag.npz');K=.4;X0,Z0=-1640,-760;H,W=M['str'].shape
B=json.load(open('berlin.json'));G=json.load(open('out/karte/gleise.json'))
ij=lambda x,z:(min(H-1,max(0,int((z-Z0)/K))),min(W-1,max(0,int((x-X0)/K))))
weg=~M['str']&~M['gruen']&~M['haus']&~M['wasser'];d_str=nd.distance_transform_edt(~M['str'])*K;d_haus=nd.distance_transform_edt(~M['haus'])*K;d_frei=nd.distance_transform_edt(weg)*K
ns=np.stack(np.gradient(nd.gaussian_filter(d_str.astype(np.float32),2)),-1);nh=np.stack(np.gradient(nd.gaussian_filter(d_haus.astype(np.float32),2)),-1)      # zeigt jeweils weg von Strasse und Haus (z, x)
# Was nicht zugestellt werden darf: Baeume, Laternen, Autos, Baenke, Gleise, Laufwege der Passanten, Denkmaeler und U-Bahn-Treppen
sperre=[Point(t[0],t[1]).buffer(.9) for t in B['trees']]+[Point(p[0],p[1]).buffer(.5) for p in plan['laternen']+plan['baenke']]+[Point(p[0],p[1]).buffer(2.5) for p in plan['autos']]
sperre+=[LineString(k).buffer(2.3) for k in G['tram'] if len(k)>1]+[Point(88.65,93.3).buffer(6),Point(52.3,-3).buffer(15),Point(-350,267.3).buffer(16),Polygon([(76,36),(85,36),(85,53),(76,53)]),Point(-259,321).buffer(9),Point(-771.5,339).buffer(10)]                # zuletzt die Freitreppe am Dom
for x,z,r,l,*_ in plan['menschen']: sperre.append((LineString([(x-math.sin(r)*l/2,z-math.cos(r)*l/2),(x+math.sin(r)*l/2,z+math.cos(r)*l/2)]) if l>0 else Point(x,z)).buffer(.45))
for s in plan['verkehr']: sperre.append(LineString(s[0]).buffer(1.3))
ST=STRtree(sperre);belegt=defaultdict(list)
def frei(x,z,r):
    if not(abs(x)<1430 and -630<z<1180) or not weg[ij(x,z)] or len(ST.query(Point(x,z).buffer(r),predicate='intersects')): return False
    c=(int(x//4),int(z//4));return all(math.hypot(x-a,z-b)>r+q for i in(-1,0,1) for j in(-1,0,1) for a,b,q in belegt[c[0]+i,c[1]+j])
def setze(l,x,z,w,r,*f): belegt[int(x//4),int(z//4)].append((x,z,r));l.append([round(float(x),1),round(float(z),1),round(float(w),2),*f])
nah=lambda x,z:math.hypot(x+250,z-150)<950
# ---- Ampeln: je Zufahrt ein Mast rechts an der Haltelinie, Signal zum ankommenden Verkehr (Vorderseite = +z im Modell)
R=[(np.array(p,float),b) for p,b,k,f in B['roads'] if k>=3 and not f and len(p)>1];an=defaultdict(list)
for i,(p,b) in enumerate(R): an[round(p[0][0]),round(p[0][1])].append((i,0));an[round(p[-1][0]),round(p[-1][1])].append((i,1))
ampeln=[]
for k,w in an.items():
    if len(w)<3: continue
    arme=[]
    for i,e in w:
        p,b=R[i];p=p if e==0 else p[::-1];l=LineString(p);q=np.array(l.interpolate(min(l.length,14)).coords[0])-p[0];arme.append((p[0],q/max(np.hypot(*q),1e-6),b,l))
    kreuzt=any(abs(a[1]@c[1])<.6 for a in arme for c in arme)
    if not kreuzt: continue
    for o,d,b,l in arme:
        quer=max([c[2] for c in arme if abs(c[1]@d)<.7] or [8]);s=min(l.length*.8,quer/2+5.5);m=o+d*s;re=np.array([d[1],-d[0]])          # Fahrt gegen d, rechts davon = (dz, -dx)
        for v in np.arange(b/2+.4,b/2+6.5,.4):
            x,z=m+re*v
            if weg[ij(x,z)] and d_str[ij(x,z)]>.45:
                if frei(x,z,.3) and all(math.hypot(x-a[0],z-a[1])>7 for a in ampeln): setze(ampeln,x,z,math.atan2(d[0],d[1]),.4)
                break
# ---- Koerbe: an jeder dritten Laterne, die auf Pflaster steht
koerbe=[]
for x,z,r in plan['laternen'][::3]:
    if weg[ij(x,z)]:
        g=ns[ij(x,z)];g=g/max(np.hypot(*g),1e-6);koerbe.append([round(x+float(g[1])*.27,2),round(z+float(g[0])*.27,2),round(math.atan2(g[1],g[0]),2)])
# ---- Fahrraeder: Reihen quer zur Hauswand oder zum Bordstein
FARBEN=['1c1e22','1c1e22','2b2d31','7d8286','23405c','6e1f1d','31503a','a9adb0','c9b48c','3a2f52'];raeder=[];versuche=0;reihen=0
jj,ii=np.nonzero(weg&(((d_haus>1.3)&(d_haus<1.8)&(d_str>3.2))|((d_str>1.2)&(d_str<1.7)&(d_haus>3.4))));wahl=list(range(len(jj)));random.shuffle(wahl)
for q in wahl:
    x,z=X0+(ii[q]+.5)*K,Z0+(jj[q]+.5)*K
    if not nah(x,z) or reihen>=230: 
        if reihen>=230: break
        continue
    n=(nh if d_haus[jj[q],ii[q]]<2 else ns)[jj[q],ii[q]];l=np.hypot(*n)
    if l<.2: continue
    n=n/l;t=(n[1],-n[0]);zahl=random.randint(3,8);l0=len(raeder);schraeg=random.choice((0,0,.5,-.5))
    if any(math.hypot(x-a[0],z-a[1])<34 for a in raeder[::4]): continue
    for m in range(zahl):
        a,c=x+t[1]*.78*m,z+t[0]*.78*m
        if random.random()<.12 or not frei(a,c,.34): continue
        w=math.atan2(n[1],n[0])+schraeg+(math.pi if random.random()<.3 else 0)+random.uniform(-.06,.06);setze(raeder,a,c,w,.36,random.choice(FARBEN))
    reihen+=len(raeder)-l0>1
# ---- Poller: an Kanten von Plaetzen zur Strasse, streckenweise
PL=unary_union([Polygon(p).buffer(0) for p in B['plaza'] if len(p)>3]).buffer(1.5);poller=[]
jj,ii=np.nonzero(weg&(d_str>.5)&(d_str<.95));o=np.argsort(ii+jj*.37);tp=STRtree([g for g in getattr(PL,'geoms',[PL])]);zelle=set()
for q in o:
    x,z=X0+(ii[q]+.5)*K,Z0+(jj[q]+.5)*K
    if math.sin(x*.021+1.3)*math.sin(z*.017+.4)+.35*math.sin(x*.06+z*.05)<.18 or not nah(x,z) or not len(tp.query(Point(x,z),predicate='intersects')): continue
    if any(math.hypot(x-a,z-b)<2.3 for i in(-1,0,1) for j in(-1,0,1) for a,b in [c for c in zelle if c[0]//3==x//3+i and c[1]//3==z//3+j]) if len(zelle)<400 else any(math.hypot(x-a[0],z-a[1])<2.3 for a in poller): continue
    if frei(x,z,.2): setze(poller,x,z,0,.1);zelle.add((x,z))
# ---- Sonnenschirme mit Tisch: vor Haeusern, wo mindestens 6 m frei sind
schirme=[];jj,ii=np.nonzero(weg&(d_haus>2.6)&(d_haus<3.3)&(d_str>4.4));wahl=list(range(len(jj)));random.shuffle(wahl);gruppen=0
for q in wahl:
    if gruppen>=46: break
    x,z=X0+(ii[q]+.5)*K,Z0+(jj[q]+.5)*K
    if math.hypot(x+200,z-150)>760 or any(math.hypot(x-a[0],z-a[1])<55 for a in schirme): continue
    n=nh[jj[q],ii[q]];l=np.hypot(*n)
    if l<.2 or d_haus[ij(x+n[1]/l*3.4,z+n[0]/l*3.4)]<5.4 or not weg[ij(x+n[1]/l*4,z+n[0]/l*4)]: continue
    n=n/l;t=(n[1],-n[0]);f=random.choice(['e9e4d6','e9e4d6','f4f1ea','8f2f2a','c9bda2','3f5a4a']);l0=len(schirme)
    for m in range(random.randint(3,6)):
        a,c=x+t[1]*3.5*m,z+t[0]*3.5*m
        if frei(a,c,1.5): setze(schirme,a,c,random.random()*6.28,1.6,f)
    gruppen+=len(schirme)>l0
plan.update(ampeln=ampeln,koerbe=koerbe,raeder=raeder,poller=poller,schirme=schirme);json.dump(plan,open(P,'w'),separators=(',',':'));print({k:len(plan[k]) for k in ('ampeln','koerbe','raeder','poller','schirme')},'Fahrradreihen',reihen,'Schirmgruppen',gruppen)
