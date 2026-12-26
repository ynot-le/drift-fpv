# Impostor-Atlas + Standorte -> baeume.json
import numpy as np, json, os, sys
sys.path.insert(0,os.path.expanduser('~/drift-berlin/tools')); from umrechnung import spiel
from PIL import Image
from scipy import ndimage
B=os.path.expanduser('~/drift-berlin/baum'); OUT=os.path.expanduser('~/drift-berlin/out/baeume'); r=np.load(B+'/imp.npz')
F=np.zeros((1536,2048,4),np.float32); N=np.zeros((1536,2048,3),np.float32); el=[4,26,48,76]; AZ=np.pi/2
for i in range(48):
    f=r[f'f{i}']; n=r[f'n{i}']; a=f[...,3]; al=np.maximum(a,1e-4)[...,None]; c=f[...,:3]/al; m=n[...,:3]/al*2-1
    ix=ndimage.distance_transform_edt(a<.3,return_indices=True)[1]; c=c[ix[0],ix[1]]; m=m[ix[0],ix[1]]
    c=ndimage.gaussian_filter(c,(.0,.0,0))
    E=np.radians(el[i//4%4]); A=(i%4)*AZ; fw=np.array([np.cos(E)*np.sin(A),np.sin(E),np.cos(E)*np.cos(A)]); rt=np.array([np.cos(A),0,-np.sin(A)]); up=np.cross(fw,rt)
    m=np.stack([m@rt,m@up,m@fw],2); m/=np.maximum(np.linalg.norm(m,axis=2,keepdims=True),1e-4)
    y,x=i//8*256,i%8*256; c=np.clip(c,0,1); F[y:y+256,x:x+256,:3]=np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055); aa=a.copy(); aa[[0,-1]]=0; aa[:,[0,-1]]=0; F[y:y+256,x:x+256,3]=aa; N[y:y+256,x:x+256]=m*.5+.5
Image.fromarray((F*255+.5).astype(np.uint8)).save(OUT+'/impostor.png',optimize=True); Image.fromarray((N*255+.5).astype(np.uint8)).save(OUT+'/impostor_normal.png',optimize=True)
info=json.load(open(B+'/info.json'))
# --- Standorte
rg=np.random.default_rng(7); roh=[]
def z(v):
    try: v=float(str(v).replace(',','.')); return v if v>0 else None
    except: return None
for t in('strassenbaeume','anlagenbaeume'):
    for f in json.load(open(f'{B}/roh/{t}.json')):
        g=f['geometry']['coordinates'] if f['geometry'] else None; p=f['properties']
        if g is None: continue
        while isinstance(g[0],list): g=g[0]
        x,zz=spiel(g[0],g[1])
        if -1640<=x<=1640 and -760<=zz<=1240: roh.append((x,zz,z(p['baumhoehe']),z(p['kronedurch']),z(p['stammumfg']),z(p['standalter']),p['gattung'] or '',p['art_dtsch'] or '',t))
# doppelte Standorte (< 0.8 m)
from scipy.spatial import cKDTree
P=np.array([r_[:2] for r_ in roh]); weg={max(a,b) for a,b in cKDTree(P).query_pairs(.8)}; roh=[q for i,q in enumerate(roh) if i not in weg]
kf=B+'/roh/kollision.json'; im=0
if os.path.exists(kf): # Standorte, die im Gebaeudekoerper stecken wuerden, entfallen (Boden bis unter 3 m)
    from shapely import STRtree, Polygon, Point
    g=[Polygon(k[0]).buffer(0) for k in json.load(open(kf)) if k[1]<3 and k[2]>3]; t=STRtree(g); pt=[Point(q[0],q[1]) for q in roh]; inn={int(i) for i,j in zip(*t.query(pt,predicate='within')) if g[j].exterior.distance(pt[i])>.4}; im=len(inn); roh=[q for i,q in enumerate(roh) if i not in inn]
H=np.array([q[2] or np.nan for q in roh]); K=np.array([q[3] or np.nan for q in roh]); S=np.array([q[4] or np.nan for q in roh]); J=np.array([q[5] or np.nan for q in roh]); G=np.array([q[6] for q in roh])
print('Rohwerte H',np.nanpercentile(H,[0,1,50,99,100]),'K',np.nanpercentile(K,[0,1,50,99,100]),'S',np.nanpercentile(S,[0,1,50,99,100]))
H[(H<1.5)|(H>38)]=np.nan; K[(K<.8)|(K>28)]=np.nan; S[(S<5)|(S>700)]=np.nan
fehlt=(int(np.isnan(H).sum()),int(np.isnan(K).sum()))
def fuell(Y,X,n):
    g=~np.isnan(Y)&~np.isnan(X); 
    for a in np.unique(G):
        m=g&(G==a); m=m if m.sum()>=25 else g
        k,b=np.polyfit(np.log(X[m]),np.log(Y[m]),1); sd=np.std(np.log(Y[m])-k*np.log(X[m])-b); w=np.isnan(Y)&~np.isnan(X)&(G==a); Y[w]=np.exp(k*np.log(X[w])+b+rg.normal(0,sd*.6,w.sum()))
    print(n,'noch leer',np.isnan(Y).sum())
fuell(H,S.copy(),'H aus Umfang');fuell(H,J.copy(),'H aus Alter');H0=H.copy();fuell(H,K.copy(),'H aus Krone');fuell(K,H.copy(),'K aus H')
# Rest: naechste bekannte Nachbarn
ok=~np.isnan(H)&~np.isnan(K); P=np.array([q[:2] for q in roh])
if (~ok).any():
    _,ix=cKDTree(P[ok]).query(P[~ok],5); H[~ok]=np.nanmedian(H[ok][ix],1)*np.exp(rg.normal(0,.12,(~ok).sum())); K[~ok]=np.nanmedian(K[ok][ix],1)*np.exp(rg.normal(0,.12,(~ok).sum()))
H=np.clip(H*np.exp(rg.normal(0,.03,len(H))),2,36); K=np.clip(K*np.exp(rg.normal(0,.03,len(K))),np.maximum(1,H*.16),np.minimum(26,H*1.25))
art={'Tilia':0,'Ulmus':0,'Carpinus':0,'Ostrya':0,'Fagus':0,'Betula':0,'Corylus':0,'Populus':0,'Salix':0,'Prunus':0,'Crataegus':0,'Malus':0,'Pyrus':0,'Alnus':0,'Platanus':1,'Aesculus':1,'Catalpa':1,'Quercus':1,'Paulownia':1,'Juglans':1,'Liriodendron':1,'Ailanthus':1,'Acer':2,'Liquidambar':2,'Robinia':2,'Fraxinus':2,'Sophora':2,'Styphnolobium':2,'Gleditsia':2}
I=[[round(float(q[0]),1),round(float(q[1]),1),round(float(h),1),round(float(k),1),art.get(q[6].split(' ')[0],0)] for q,h,k in zip(roh,H,K)]
I.sort(key=lambda v:(int((v[1]+760)//200),int((v[0]+1640)//200)))
json.dump({"arten":["linde","platane","ahorn"],"modell":info,"impostor":{"datei":"impostor.png","normal":"impostor_normal.png","breite":2048,"hoehe":1536,"spalten":8,"zeilen":6,"kachel_px":256,"rahmen_m":1.14,"mitte_y":.5,"elevationen_grad":el,"azimute_grad":[0,90,180,270],"index":"art*16+elevation*4+azimut; Spalte=index%8, Zeile=floor(index/8) von oben"},"instanzen":I},open(OUT+'/baeume.json','w'),separators=(',',':'))
from collections import Counter
print(len(I),'ergaenzt H,K',fehlt,Counter(v[4] for v in I),'doppelt weg',len(weg),'in Gebaeuden weg',im,'Alex',sum(abs(v[0])<410 and abs(v[1])<410 for v in I),'H med',np.median(H),'K med',np.median(K))
