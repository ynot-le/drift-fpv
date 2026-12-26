# Passanten und fliessender Verkehr: gibt den im Luftbild erkannten Standorten (37_flecken.py) Blickrichtung, Gehstrecke und Schatten
# und sucht auf den Hauptstrassen lange Fahrspuren. Nach 34_autos.py auf dem mini in ~/drift-berlin: .venv/bin/python tools/38_leben.py plan.json
# menschen: [x, z, Richtung, Strecke (0 = steht), Schattengrenze, Seite]: besonnt, wo (s - Grenze) * Seite > 0, s = Weg ab Streckenmitte
# verkehr: [[Punkte der Spur], Tempo m/s, Zahl der Wagen]. Geparkte Autos, die auf einer Spur stuenden, fallen aus der Liste autos
import sys,json,math,random,numpy as np
sys.path.insert(0,'tools')
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from shapely.geometry import LineString,Point
from shapely.ops import substring
from shapely.strtree import STRtree
random.seed(7);P=sys.argv[1];plan=json.load(open(P));B=np.load('out/belag.npz');K=.4;X0,Z0=-1640,-760;H,W=B['str'].shape
weg=~B['str']&~B['gruen']&~B['haus']&~B['wasser'];weg=nd.binary_erosion(weg,iterations=2)
feld=lambda F,x,z:F[min(H-1,max(0,int((z-Z0)/K))),min(W-1,max(0,int((x-X0)/K)))]
# Haushoehen auf 1 m fuer die Frage, ob dort die Sonne hinkommt (Azimut 132,9 Grad, Hoehe 45 Grad)
hoehe=Image.new('F',(3280,2000),0);D=ImageDraw.Draw(hoehe)
for p,u,o in sorted((q for q in json.load(open('out/karte/kollision.json')) if len(q[0])>2),key=lambda q:q[2]): D.polygon([(x-X0,z-Z0) for x,z in p],fill=float(o))
hoehe=np.asarray(hoehe);SX,SZ=math.sin(math.radians(132.9)),-math.cos(math.radians(132.9));st=np.arange(1.,130.)
def sonne(x,z):
    i,j=np.clip((x+SX*st-X0).astype(int),0,3279),np.clip((z+SZ*st-Z0).astype(int),0,1999);return not (hoehe[j,i]>st+1.).any()
aus=[]
for x,z,*_ in plan['menschen']:
    if not feld(weg,x,z): continue
    best=(0,0,0,0)
    if random.random()<.64:
        for _ in range(14):
            a=random.random()*math.tau;dx,dz=math.sin(a),math.cos(a);v=[0,0]
            for q,s_ in ((0,1),(1,-1)):
                while v[q]<21 and feld(weg,x+dx*s_*(v[q]+.5),z+dz*s_*(v[q]+.5)): v[q]+=.5
            l=sum(v)
            if l>best[0]: best=(l,a,(v[0]-v[1])/2,0)
    l,a,m,_=best
    if l<7: aus.append([round(x,1),round(z,1),round(random.random()*math.tau,2),0,-99 if sonne(x,z) else 99,1]);continue
    l=min(l-.8,36);x,z=x+math.sin(a)*m,z+math.cos(a)*m;s_=np.linspace(-l/2,l/2,13);h=[sonne(x+math.sin(a)*s,z+math.cos(a)*s) for s in s_]
    if all(h): g,q=-99,1
    elif not any(h): g,q=99,1
    else:
        # eine Schattengrenze: die Aufteilung mit den wenigsten Fehlern
        e=[(sum(h[i]!=((i>=k)==(q>0)) for i in range(13)),k,q) for k in range(14) for q in (1,-1)];_,k,q=min(e);g=float(s_[k]-1.4) if k<13 else 99.
    aus.append([round(x,1),round(z,1),round(a,2),round(float(l),1),round(g,1),q])
# Auf eingezaeunten Baufeldern (Molkenmarkt, Leipziger Strasse, Marx-Engels-Forum) waren die Flecken Bagger und Steine, keine Passanten.
# Man erkennt sie am gelblichen Sand auf mehr als 1500 m2; der Alexanderplatz ist aehnlich hell, aber gepflastert, und bleibt deshalb aussen vor
Image.MAX_IMAGE_PIXELS=None;t=nd.uniform_filter(np.asarray(Image.open('out/fein/fern_rein.png').convert('RGB').resize((1640,1000),Image.BOX)).astype(np.float32),(5,5,0))
halb=lambda n:np.asarray(Image.fromarray(B[n].astype(np.uint8)*255).resize((1640,1000),Image.BOX))>127
sand=~halb('str')&~halb('haus')&~halb('wasser')&(t[...,0]-t[...,2]>38)&(t.mean(2)>150)&(t[...,1]-(t[...,0]+t[...,2])/2<8);sand=nd.binary_opening(nd.binary_closing(sand,iterations=2),iterations=4)
lab,n=nd.label(sand);gross=np.bincount(lab.ravel())*4>1500;gross[0]=False;sand=nd.binary_dilation(nd.binary_fill_holes(gross[lab]),iterations=4)
bau=lambda x,z:math.hypot(x-40,z-10)>150 and sand[min(999,max(0,int((z-Z0)/2))),min(1639,max(0,int((x-X0)/2)))]
vorher=len(aus);aus=[p for p in aus if not bau(p[0],p[1])];print('auf Baufeldern weggelassen',vorher-len(aus))
plan['menschen']=aus;print('Passanten',len(aus),'gehend',sum(p[3]>0 for p in aus),'ganz in der Sonne',sum(p[4]==-99 for p in aus))
# ---- Fahrspuren: Hauptstrassen zu langen Ketten verbinden
R=[(np.array(p,float),b) for p,b,k,f in json.load(open('berlin.json'))['roads'] if k>=3 and len(p)>1];frei=set(range(len(R)));ketten=[]
key=lambda p:(round(p[0],1),round(p[1],1));an={}
for i,(p,b) in enumerate(R): an.setdefault(key(p[0]),[]).append((i,0));an.setdefault(key(p[-1]),[]).append((i,1))
def richt(p,ende): q=(p[0]-p[min(len(p)-1,1)]) if ende==0 else (p[-1]-p[max(0,len(p)-2)]);return q/max(np.hypot(*q),1e-9)
for i in sorted(frei,key=lambda i:-LineString(R[i][0]).length):
    if i not in frei: continue
    frei.discard(i);k,b=R[i][0],[R[i][1]]
    for _ in range(2):
        while True:
            d=richt(k,1);w=[(float(-richt(R[j][0],e)@d),j,e) for j,e in an.get(key(k[-1]),[]) if j in frei and abs(R[j][1]-b[-1])<4.5]
            if not w or max(w)[0]<.86: break
            _,j,e=max(w);frei.discard(j);q=R[j][0] if e==0 else R[j][0][::-1];k=np.vstack([k,q[1:]]);b.append(R[j][1])
        k=k[::-1]
    ketten.append((LineString(k),float(np.median(b))))
alle=STRtree([LineString(p) for p,_ in R]);spuren=[]
def stueck(l):                                                                         # nur innerhalb der Karte, an den Enden etwas kuerzer
    c=[p for p in (l.interpolate(s) for s in np.arange(0,l.length,6.)) if abs(p.x)<1560 and -700<p.y<1180];return c
for l,b in sorted(ketten,key=lambda q:-q[0].length):
    if l.length<230: continue
    stimmen=0;n=0
    for s in np.linspace(.1,.9,9)*l.length:
        p=l.interpolate(s);q=l.interpolate(min(l.length,s+3));d=np.array([q.x-p.x,q.y-p.y]);d/=np.hypot(*d)+1e-9;li=np.array([d[1],-d[0]])          # links der Fahrtrichtung (x Ost, z Sued)
        for w,sg in ((li,1),(-li,-1)):
            s_=LineString([(p.x+w[0]*6,p.y+w[1]*6),(p.x+w[0]*30,p.y+w[1]*30)])
            for j in alle.query(s_,predicate='intersects'):
                c=R[j][0];e=c[-1]-c[0];e=e/(np.hypot(*e)+1e-9)
                if abs(e@d)>.95: stimmen+=sg;n+=1;break
    einbahn=n>=5;vor=1 if stimmen>=0 else -1;k=l if vor>0 else LineString(list(l.coords)[::-1])
    for seite,off in ([(1,-b*.24),(1,b*.24)] if einbahn and b>8.5 else [(1,0)] if einbahn else [(1,b*.25),(-1,b*.25)]):
        q=k if seite>0 else LineString(list(k.coords)[::-1]);o=q.offset_curve(-off) if abs(off)>.1 else q                      # Rechtsverkehr: nach rechts versetzt
        if o.geom_type!='LineString' or o.length<200: continue
        c=stueck(o)
        if len(c)<34: continue
        c=np.array([(p.x,p.y) for p in c]);c=nd.uniform_filter1d(c,3,axis=0,mode='nearest')
        wl=np.unwrap(np.arctan2(*np.diff(c,axis=0).T));
        if np.abs(np.diff(wl)).max()>.75: continue
        L_=len(c)*6.;spuren.append([[[round(float(x),1),round(float(z),1)] for x,z in c],round(random.uniform(9.5,13),1),max(1,round(L_/165))])
plan['verkehr']=spuren;print('Spuren',len(spuren),'Wagen',sum(s[2] for s in spuren),'laengste',max(len(s[0])*6 for s in spuren) if spuren else 0)
tb=STRtree([LineString(s[0]) for s in spuren]);n0=len(plan['autos']);plan['autos']=[a for a in plan['autos'] if not len(tb.query(Point(a[0],a[1]).buffer(2.1),predicate='intersects'))];print('Autos auf Fahrspuren entfernt',n0-len(plan['autos']),'bleiben',len(plan['autos']))
json.dump(plan,open(P,'w'),separators=(',',':'))
