# Ergaenzt Baeume ohne Katastereintrag (Hoefe, privat) aus dem TrueDOP: gruen im Infrarot + grobe Kronentextur, ausserhalb der Gebaeude und bekannter Kronen.
import numpy as np, json, os, sys, glob, rasterio
from rasterio.features import rasterize
from rasterio.merge import merge
from rasterio.transform import from_origin
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image
sys.path.insert(0,os.path.expanduser('~/drift-berlin/tools')); from umrechnung import spiel, utm
B=os.path.expanduser('~/drift-berlin/baum'); R=.4; f=B+'/mosaik.npz'
x0,y0,x1,y1=390580,5819010,393930,5821090
if not os.path.exists(f):
    m,_=merge([rasterio.open(p) for p in sorted(glob.glob(os.path.expanduser('~/drift-berlin/roh/*.jp2')))],bounds=(x0,y0,x1,y1),res=R,resampling=rasterio.enums.Resampling.average); np.savez(f,m=m)
m=np.load(f)['m'].astype(np.float32); T=from_origin(x0,y1,R,R); H,W=m.shape[1:]
D=json.load(open(os.path.expanduser('~/drift-berlin/out/baeume/baeume.json'))); I=[v for v in D['instanzen'][:D.get('kataster',10**9)]]
ndv=(m[3]-m[0])/(m[3]+m[0]+1); L=m[:3].mean(0); g=nd.gaussian_filter
mu=nd.uniform_filter(L,9); sd=np.sqrt(np.maximum(nd.uniform_filter(L*L,9)-mu*mu,0))/(mu+10); sd=g(sd,2.5); nv=g(ndv,1.5); hell=g(L,3)
K=[k for k in json.load(open(B+'/roh/kollision.json')) if k[1]<3 and k[2]>3]
hm=rasterize([({'type':'Polygon','coordinates':[[utm(*p) for p in k[0]]+[utm(*k[0][0])]]},1) for k in K],(H,W),transform=T,dtype='uint8'); hm=nd.binary_dilation(hm,iterations=2)
px=lambda x,z:(lambda e,n:((y1-n)/R,(e-x0)/R))(*utm(x,z))
A=np.array([[*px(v[0],v[1]),v[3]/2,v[2]] for v in I]); c=A[:,:2].round().astype(int).clip(0,[H-1,W-1]); gr=(A[:,3]>9)&(A[:,2]>3)&~hm[c[:,0],c[:,1]]
q=lambda a:np.percentile(a[c[gr,0],c[gr,1]],[5,15,50,85]).round(3)
print('bekannte Kronen NDVI',q(nv),'Textur',q(sd),'Helligkeit',q(hell)); v=(nv>.25)&~hm; print('Gruen gesamt Textur',np.percentile(sd[v],[5,15,50,85]).round(3),'Hell',np.percentile(hell[v],[5,15,50,85]).round(1))
s_=np.percentile(sd[c[gr,0],c[gr,1]],14); hmax=np.percentile(hell[c[gr,0],c[gr,1]],93)
krone=(nv>.24)&(sd>s_)&(hell<hmax)&~hm; krone=nd.binary_opening(krone,iterations=3); krone=nd.binary_closing(krone,iterations=2)&~hm
bek=np.zeros((H,W),bool); yy,xx=np.ogrid[-40:41,-40:41]
for a,b,r,_ in A:
    i,j=int(a),int(b); r=(r+1.3)/R; y=slice(max(i-40,0),min(i+41,H)); x=slice(max(j-40,0),min(j+41,W)); kr=(yy*yy+xx*xx<=r*r); bek[y,x]|=kr[y.start-i+40:y.stop-i+40,x.start-j+40:x.stop-j+40]
print('Anteil bekannter Kronen erkannt',krone[c[gr,0],c[gr,1]].mean().round(2)); frei=krone&~bek; frei=nd.binary_opening(frei,iterations=4)
# Kronen setzen: groesste freie Kreise zuerst
d=nd.distance_transform_edt(frei); rg=np.random.default_rng(3); Hb,Kb=A[:,3],A[:,2]*2; neu=[]
P=np.argwhere((d>=2.0/R)&(d==nd.maximum_filter(d,5))); P=P[np.argsort(-d[P[:,0],P[:,1]]+rg.uniform(0,2,len(P)))]
bel=np.zeros((0,3)); from collections import defaultdict; Z=defaultdict(list); zs=20
for i,j in P:
    r=min(d[i,j]*R*1.12,rg.uniform(4.2,6.2)); ok=True
    for a in(-1,0,1):
        for b in(-1,0,1):
            for (ii,jj,rr) in Z[(i//zs+a,j//zs+b)]:
                if np.hypot(i-ii,j-jj)*R<.80*(r+rr): ok=False
    # 20-Zellen-Raster reicht nur fuer 8 m, daher zusaetzlich weiter schauen
    if ok: Z[(i//zs,j//zs)].append((i,j,r)); neu.append((i,j,r))
# Flaechen auffuellen: grosse Kronendaecher brauchen mehr als die Maxima
rest=frei.copy()
for i,j,r in neu:
    r_=r/R; y=slice(max(i-40,0),min(i+41,H)); x=slice(max(j-40,0),min(j+41,W)); k=(yy*yy+xx*xx<=r_*r_); rest[y,x]&=~k[y.start-i+40:y.stop-i+40,x.start-j+40:x.stop-j+40]
for _ in range(6):
    d=nd.distance_transform_edt(rest); P=np.argwhere((d>=2.2/R)&(d==nd.maximum_filter(d,21)))
    for i,j in P:
        r=min(d[i,j]*R*1.2,5.5); neu.append((i,j,r)); r_=r/R; y=slice(max(i-40,0),min(i+41,H)); x=slice(max(j-40,0),min(j+41,W)); k=(yy*yy+xx*xx<=r_*r_); rest[y,x]&=~k[y.start-i+40:y.stop-i+40,x.start-j+40:x.stop-j+40]
neu.sort(key=lambda t:-t[2]); beh=[]; C=np.array([t[:2] for t in neu],float); t_=cKDTree(C); weg=set()
for a,(i,j,r) in enumerate(neu):
    if a in weg: continue
    beh.append(neu[a]); weg|={b for b in t_.query_ball_point((i,j),15/R) if b>a and np.hypot(i-neu[b][0],j-neu[b][1])*R<.72*(r+neu[b][2])}
neu=beh
N=[]; lk,lh=np.polyfit(np.log(Kb),np.log(Hb),1)
for i,j,r in neu:
    x,z=spiel(x0+(j+.5)*R,y1-(i+.5)*R)
    if -1640<=x<=1640 and -760<=z<=1240: N.append([round(float(x),1),round(float(z),1),round(float(np.clip(np.exp(lk*np.log(2*r)+lh+rg.normal(0,.14)),3.5,25)),1),round(float(2*r),1),int(rg.choice(3,p=[.5,.12,.38]))])
N.sort(key=lambda v:(int((v[1]+760)//200),int((v[0]+1640)//200))); D['instanzen']=I+N; D['kataster']=len(I); D['hinweis']='instanzen[0..kataster-1] aus dem Baumkataster, danach aus dem Luftbild geschaetzt'
json.dump(D,open(os.path.expanduser('~/drift-berlin/out/baeume/baeume.json'),'w'),separators=(',',':')); print('Kataster',len(I),'neu',len(N),'Alex neu',sum(abs(v[0])<410 and abs(v[1])<410 for v in N),'Durchmesser',np.percentile([v[3] for v in N],[10,50,90]))
# Kontrollbild
bild=m[:3].transpose(1,2,0).copy()
from PIL import ImageDraw
im=Image.fromarray(bild.astype(np.uint8)); dr=ImageDraw.Draw(im)
for k,vs in((('cyan'),I),(('yellow'),N)):
    for v in vs: a,b=px(v[0],v[1]); r=v[3]/2/R; dr.ellipse((b-r,a-r,b+r,a+r),outline=k)
w=Image.new('RGB',(1600,800)); a,b=px(1250,50); w.paste(im.crop((int(b)-400,int(a)-400,int(b)+400,int(a)+400)),(0,0)); a,b=px(-320,220); w.paste(im.crop((int(b)-400,int(a)-400,int(b)+400,int(a)+400)),(800,0)); w.save(B+'/kontrolle.jpg',quality=88)
