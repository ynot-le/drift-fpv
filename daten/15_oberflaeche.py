# Gemessene Oberfläche gegen LoD2: DOM1 (Laser, Stand 2025) und bDOM (Bildflug, Stand 2026), beide 1 m, Geoportal Berlin, dl-de/zero-2-0.
# 1. Teile, deren Dach um mehr als 3 m danebenliegt, werden aus der Messung neu aufgebaut (ebene Flächen mit Stufen, geneigte als Netz)
# 2. Bauten, die in LoD2 ganz fehlen, kommen dazu   3. Aufbauten auf Flachdächern (Technik, Treppenhäuser) als Kästen
# Ergebnis: lod2_fein.pkl (liest 40_gebaeude.py), aufbauten.json. Laden der Rohdaten: 05_hoehen.py
import numpy as np,pickle,json,sys,math,os,shapely
sys.path.insert(0,'tools')
from collections import defaultdict
from shapely.geometry import Polygon,LineString,Point,MultiPolygon,box
from shapely.strtree import STRtree
from shapely.ops import unary_union
from shapely import make_valid,contains_xy
from shapely.affinity import affine_transform
from scipy.ndimage import grey_opening,median_filter,maximum_filter,minimum_filter,uniform_filter,binary_opening,binary_dilation,binary_erosion,distance_transform_edt,label,find_objects
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import Delaunay
from rasterio.features import shapes
from affine import Affine
from umrechnung import utm,A as RA,B as RB,TX,TZ
M=np.load('hoehen.npz');DOM,BD,DGM=[M[k].astype(np.float32) for k in('dom','bdom','dgm')]
d,b=median_filter(DOM,3),median_filter(BD,3)
S=np.where(d>maximum_filter(b,5)+3,b,d)                                             # Kranausleger stehen nur im Laserbild
S=np.where(binary_opening(np.abs(d-b)>2.5,np.ones((5,5))),b,S)                      # inzwischen gebaut oder abgerissen: der neuere Bildflug gilt
o_=grey_opening(S,size=(5,5));S=np.where(S>o_+3,o_,S)                                # Masten, Antennen, Schornsteine
_x,_z=np.meshgrid(np.arange(60,231,.5),np.arange(-125,41,.5));_E,_N=utm(_x,_z);_i,_j=np.floor(5822000-_N).astype(int),np.floor(_E-390000).astype(int);_o=grey_opening(d,size=(5,5));S[_i,_j]=_o[_i,_j]      # Rohbau am Platz: Laserbild ist scharfkantiger
SPANNE=maximum_filter(S,3)-minimum_filter(S,3)
def feld(Q,x,z):
    E,N_=utm(np.asarray(x,float),np.asarray(z,float));return Q[np.clip(np.floor(5822000-N_).astype(int),0,3999),np.clip(np.floor(E-390000).astype(int),0,3999)]
def glatt(Q,x,z):
    E,N_=utm(np.asarray(x,float),np.asarray(z,float));c=E-390000.5;r=5821999.5-N_;i,j=np.floor(r).astype(int).clip(0,3998),np.floor(c).astype(int).clip(0,3998);v,u=(r-i).clip(0,1),(c-j).clip(0,1)
    return (Q[i,j]*(1-u)+Q[i,j+1]*u)*(1-v)+(Q[i+1,j]*(1-u)+Q[i+1,j+1]*u)*v
def pz(g):
    if g.is_empty: return []
    if g.geom_type=='Polygon': return [g]
    return [q for x in getattr(g,'geoms',[]) for q in pz(x)]
gut=lambda p:p if p.is_valid else make_valid(p)
obj=pickle.load(open('lod2.pkl','rb'))
for o in obj:
    o['spiel']=True
    for k in('wand','dachfl','boden'):
        for poly in o[k]:
            for r in poly: x,z=r[:,0].copy(),r[:,2].copy();r[:,0]=RA*x+RB*z+TX;r[:,2]=-RB*x+RA*z+TZ
obj=[o for o in obj if o['elter'] not in('DEBE01AL40k0001f','DEBE01AL40k0001T')]             # Kirchhöfe von Sophien- und Parochialkirche: LoD2 macht aus den Bäumen darauf Häuser
EL=defaultdict(list)
for k,o in enumerate(obj): EL[o['elter']].append(k)
G={e:min(p[0][:,1].min() for k in ks for p in(obj[k]['boden'] or obj[k]['dachfl'])) for e,ks in EL.items()}
TURM='DEBE01YYK0000B8a';FESTE={TURM,'DEBE01ALcj000001','DEBE01YYK000006X','DEBE01YYK00000wg','DEBE01YYK00001VX','DEBE01YYK00000kr','DEBE01YYK00009vV','DEBE01YYK0001z5U','DEBE01YYK00004lV'}   # Wahrzeichen mit eigener Behandlung
# ---- Wahrzeichen von Hand: Kuppeln und Helme baut src/berlin.js, hier nur die Baukörper darunter
DOM_,HUMBOLDT,GALERIA='DEBE01YYK000000D','DEBE01AL5N30002e','DEBE01YYK000031h'
HELM={'DEBE01YYK0000080','DEBE01YYK0000047'}                                          # Sophien- und Parochialkirche: Helm und Spitze ebenfalls von dort
KUPPEL={'DEBE3DNfKjXQh90W','DEBE3DZe5I3ioLoM','DEBE3DkEireAqk2H','DEBE3DRGbwvLmxAL','DEBE3DfDgUjMn2VJ','DEBE3DzLpp1avSfB'}   # Neue Synagoge, Gendarmenmarkt (2), Bode-Museum (2), Humboldt Forum: der Turm samt Trommel kommt aus src/berlin.js
def kappe(P,hoehe):
    # Messung unter einem von Hand gebauten Turm auf das Dach daneben begrenzen, sonst steht seine grobe Hülle zusätzlich da
    E=P.bounds;X,Z=np.meshgrid(np.arange(E[0],E[2],.4),np.arange(E[1],E[3],.4));m=contains_xy(P,X,Z);E_,N_=utm(X[m],Z[m]);i,j=np.floor(5822000-N_).astype(int),np.floor(E_-390000).astype(int);S[i,j]=np.minimum(S[i,j],hoehe)
for e,x,z,r,h in(('DEBE01YYK000085g',-1312.3,1030,11.5,24.4),('DEBE01YYK00000sJ',-1331.2,845.9,11.5,23.1),('DEBE01YYK00002jp',-1196.1,11.5,18.5,25.5),('DEBE01YYK00002jp',-1127.9,50.4,12.5,25.5),(HUMBOLDT,-767.2,579.3,16.5,31.3),('DEBE01YYK00007VT',-1208.2,-324.3,9.4,21.9)): kappe(Point(x,z).buffer(r),G[e]+h)
kappe(affine_transform(box(-12,-12,12,12),[math.cos(.07),math.sin(.07),-math.sin(.07),math.cos(.07),-67.7,604.6]),G['DEBE01YYK00005yc']+30.5);SPANNE=maximum_filter(S,3)-minimum_filter(S,3)     # Turm des Alten Stadthauses
def umriss(x,z,r,h,w,unten):
    # Grundriss eines Hochhauses aus der Messung: alles höher als h im Umkreis r
    c_,s_=math.cos(w),math.sin(w);q=.5;n=int(2*r/q);u,v=np.meshgrid((np.arange(n)+.5)*q-r,(np.arange(n)+.5)*q-r);X,Z=x+u*c_-v*s_,z+u*s_+v*c_;m=binary_opening(feld(S,X,Z)-unten>h,np.ones((9,9)));l,k=label(m)
    if not k: return None
    m=l==np.argmax(np.bincount(l[l>0]));P=max((Polygon(p['coordinates'][0]) for p,_ in shapes(m.astype(np.uint8),mask=m,transform=Affine(q,0,-r,0,q,-r))),key=lambda p:p.area)
    return affine_transform(begradige([P.simplify(1.6)],3.)[0],[c_,-s_,s_,c_,x,z])
def senke(P,hoch,auf):
    E=P.buffer(5).bounds;X,Z=np.meshgrid(np.arange(E[0],E[2],.4),np.arange(E[1],E[3],.4));m=contains_xy(P.buffer(5),X,Z);E_,N_=utm(X[m],Z[m]);i,j=np.floor(5822000-N_).astype(int),np.floor(E_-390000).astype(int);S[i,j]=np.where(S[i,j]>hoch,auf,S[i,j])
# ---- Höchste LoD2-Fläche je Meter
X0,Z0,W,H=-1640,-760,3280,2000;Hm=np.full((H,W),-1,np.float32);Wer=np.full((H,W),-1,np.int32);gx,gz=np.meshgrid(X0+np.arange(W)+.5,Z0+np.arange(H)+.5)
for k,o in enumerate(obj):
    g=G[o['elter']]
    for poly in o['dachfl']:
        r=poly[0];P=gut(Polygon(r[:,[0,2]],[q[:,[0,2]] for q in poly[1:]]));a,b_,c,e=P.bounds;i0,i1,j0,j1=max(0,int(a-X0)),min(W,int(c-X0)+2),max(0,int(b_-Z0)),min(H,int(e-Z0)+2)
        if i1<=i0 or j1<=j0: continue
        m=contains_xy(P,gx[j0:j1,i0:i1],gz[j0:j1,i0:i1])
        if not m.any(): continue
        A_=np.column_stack([r[:,0]-a,r[:,2]-b_,np.ones(len(r))]);s=np.linalg.lstsq(A_,r[:,1]-g,rcond=None)[0];hh=(s[0]*(gx[j0:j1,i0:i1]-a)+s[1]*(gz[j0:j1,i0:i1]-b_)+s[2]).clip(r[:,1].min()-g,r[:,1].max()-g)
        t,u=Hm[j0:j1,i0:i1],Wer[j0:j1,i0:i1];q=m&(hh>t);t[q]=hh[q];u[q]=k
Sg=feld(S,gx,gz);Dg=feld(DGM,gx,gz);kern=(minimum_filter(Wer,3)==maximum_filter(Wer,3))&(Wer>=0);gel=np.array([G[o['elter']] for o in obj],np.float32)
ab=np.where(kern,Sg-gel[Wer]-Hm,0);n_=np.bincount(Wer[kern],minlength=len(obj));f_=np.bincount(Wer[kern],np.abs(ab[kern])>3,minlength=len(obj))
falsch=[k for k in range(len(obj)) if f_[k]>45 and f_[k]>.2*n_[k] and obj[k]['elter'] not in FESTE and obj[k]['id'] not in KUPPEL and not obj[k]['func'].startswith('51009')]
# Keile: LoD2 verbindet bei Mischdächern manchmal hohe und niedrige Kanten durch eine fast senkrechte Fläche, wo die Messung ein flaches Dach zeigt
schief=set()
for k,o in enumerate(obj):
    if k in falsch or o['elter'] in FESTE or o['id'] in KUPPEL or o['func'].startswith('51009') or max(abs(v) for p in o['dachfl'][:1] for v in p[0][0,[0,2]])>1700: continue
    for poly in o['dachfl']:
        r=poly[0]
        if np.ptp(r[:,1])<5: continue
        P=gut(Polygon(r[:,[0,2]]))
        if P.area<6: continue
        A_=np.column_stack([r[:,0]-r[0,0],r[:,2]-r[0,2],np.ones(len(r))]);s=np.linalg.lstsq(A_,r[:,1],rcond=None)[0]
        if math.hypot(s[0],s[1])<1.6: continue
        E=P.bounds;X,Z=np.meshgrid(np.arange(E[0],E[2],.5),np.arange(E[1],E[3],.5));m=contains_xy(P.buffer(-.6),X,Z)
        if m.sum()>3 and np.median(np.abs(feld(S,X[m],Z[m])-(s[0]*(X[m]-r[0,0])+s[1]*(Z[m]-r[0,2])+s[2])))>2.5: schief.add(k);break
falsch+=sorted(schief);print('davon Keile',len(schief))
print('Teile mit falschem Dach',len(falsch),'Fläche',int(sum(n_[k] for k in falsch)),'m2, davon daneben',int(sum(f_[k] for k in falsch)))
# ---- Zerlegen
def achse(P):
    w=np.zeros(90)
    for q in pz(P):
        for R in [q.exterior]+list(q.interiors):
            c=np.array(R.coords);v=np.diff(c,axis=0);l=np.hypot(*v.T);np.add.at(w,np.round(np.degrees(np.arctan2(v[:,1],v[:,0]))).astype(int)%90,l)
    w=w+np.roll(w,1)+np.roll(w,-1);k=int(w.argmax());s=[(k-1)%90,k,(k+1)%90];return math.radians(k)
def begradige(polys,grenze=1.3):
    # fast achsparallele Kanten genau achsparallel, gemeinsame Punkte bleiben gemeinsam
    V={};K=[]
    def nr(p): return V.setdefault((round(p[0],4),round(p[1],4)),len(V))
    R=[[[nr(p) for p in r.coords[:-1]] for r in [q.exterior]+list(q.interiors)] for q in polys];P=np.array(list(V.keys()));Q=P.copy()
    for ax in(0,1):
        vater=list(range(len(P)));lo,hi=P[:,ax].copy(),P[:,ax].copy()
        def f(a):
            while vater[a]!=a: vater[a]=vater[vater[a]];a=vater[a]
            return a
        E=[]
        for q in R:
            for r in q:
                for a,b in zip(r,r[1:]+r[:1]):
                    v=np.abs(P[a]-P[b]);L=math.hypot(*v)
                    if v[ax]<.24*L or (v[ax]<.3 and L>.6): E.append((-L,a,b))
        for _,a,b in sorted(E):
            a,b=f(a),f(b)
            if a!=b and max(hi[a],hi[b])-min(lo[a],lo[b])<grenze: vater[b]=a;lo[a]=min(lo[a],lo[b]);hi[a]=max(hi[a],hi[b])
        g=defaultdict(list)
        for a in range(len(P)): g[f(a)].append(a)
        for s in g.values(): Q[s,ax]=P[s,ax].mean()
    out=[]
    for q in R:
        p=[[tuple(Q[a]) for a in r] for r in q]
        try: t=gut(Polygon(p[0],[r for r in p[1:] if len(set(r))>2]))
        except Exception: t=Polygon()
        out.append(unary_union([k for k in pz(t)]) if not t.is_empty else t)
    return out
def zuordnen(L,maske):
    # freie Zellen dem nächsten Feld geben
    _,(i,j)=distance_transform_edt(L<0,return_indices=True);return np.where(maske&(L<0),L[i,j],L)
def netz(P,hf,fein):
    # Höhennetz über P: Rand fein abgetastet, innen gierig die schlechtesten Punkte dazu
    R=[]
    for r in [P.exterior]+list(P.interiors):
        c=np.array(r.coords);K=[]
        for p,q in zip(c[:-1],c[1:]):
            l=np.hypot(*(q-p));n=max(1,math.ceil(l/1.5));t=np.arange(n+1)/n;X=p+(q-p)*t[:,None];h=np.array(hf(X[:,0],X[:,1]),float);u=np.percentile(h,[12,88])
            if l>3 and u[1]-u[0]<1.7: h[:]=np.median(h);K.append([X,t,h,True])     # Traufe: gerade Linie statt Messrauschen
            else: K.append([X,t,h,False])
        for k in range(len(K)):                                                     # Ecken gehören beiden Kanten
            v_,n_=K[k-1],K[k];m=n_[2][0] if n_[3] and not v_[3] else v_[2][-1] if v_[3] and not n_[3] else (v_[2][-1]+n_[2][0])/2 if abs(v_[2][-1]-n_[2][0])<2.5 else min(v_[2][-1],n_[2][0]);v_[2][-1]=m;n_[2][0]=m
        for X,t,h,_ in K:
            n=len(t)-1;k=[0,n]
            while True:                                                             # je Kante auf wenige Stützpunkte
                hi=np.interp(t,t[k],h[k]);e=np.abs(h-hi);m=int(e.argmax())
                if e[m]<fein*1.3 or len(k)>7: break
                k=sorted(set(k+[m]))
            R+=[(X[m][0],X[m][1],h[m]) for m in k[:-1]]
    R=np.array(R);a,b,c,e=P.bounds;u,v=np.meshgrid(np.arange(a+.8,c,1.),np.arange(b+.8,e,1.));m=contains_xy(P.buffer(-.8),u,v);I=np.column_stack([u[m],v[m],hf(u[m],v[m])]) if m.any() else np.zeros((0,3))
    pkt=R.copy();grenz=max(10,P.area/(9 if fein<.8 else 22))
    for lauf in range(14):
        _,k=np.unique(np.round(pkt[:,:2],3),axis=0,return_index=True);pkt=pkt[np.sort(k)]
        T=Delaunay(pkt[:,:2])
        if not len(I) or len(pkt)-len(R)>grenz: break
        s=T.find_simplex(I[:,:2]);g=s>=0;X=T.transform[s];bc=np.einsum('ijk,ik->ij',X[:,:2],I[:,:2]-X[:,2]);bc=np.column_stack([bc,1-bc.sum(1)]);hh=(pkt[T.simplices[s],2]*bc).sum(1);e=np.where(g,np.abs(I[:,2]-hh),0)
        if e.max()<fein: break
        best={}
        for q in np.argsort(-e)[:4000]:                                             # je Dreieck der schlechteste Punkt
            if e[q]<fein: break
            best.setdefault(int(s[q]),q)
        pkt=np.vstack([pkt,I[list(best.values())]])
    D=[]
    for t in T.simplices:
        q=pkt[t]
        if abs((q[1,0]-q[0,0])*(q[2,1]-q[0,1])-(q[1,1]-q[0,1])*(q[2,0]-q[0,0]))<.02: continue
        if P.contains(Point(q[:,:2].mean(0))): D.append(q)
    return R,D
AKT='';KASTEN=[]
def band(h,b=1.3):
    """dichtestes Band der Breite b: (Mitte, Anteil); das untere gewinnt bei fast gleichem Anteil"""
    h=np.sort(h);k=np.searchsorted(h,h+b,'right')-np.arange(len(h));i=int(np.argmax(k>=.93*k.max()));return float(np.median(h[i:i+k[i]])),k[i]/len(h)
def kaesten(m,ueber,fuss,g,u,v,c_,s_):
    """Aufbauten über dem Dachband als rechteckige Kästen merken"""
    l,n=label(binary_opening(m&(ueber>1.15)&(ueber<14),np.ones((4,4))))
    for i,sl in enumerate(find_objects(l),1):
        q=l[sl]==i;A=q.sum()*.25
        if A<8: continue
        a,b=u[sl][q],v[sl][q];u0,u1=np.percentile(a,[4,96]);v0,v1=np.percentile(b,[4,96]);u0-=.4;u1+=.4;v0-=.4;v1+=.4
        if (u1-u0)*(v1-v0)>A*2.1 or min(u1-u0,v1-v0)<1.8: continue
        y=float(np.median(fuss[sl][q]))-g;KASTEN.append(dict(elter=AKT,ecken=[[round(p*c_-r*s_,2),round(p*s_+r*c_,2)] for p,r in((u0,v0),(u1,v0),(u1,v1),(u0,v1))],unten=round(y,2),oben=round(y+float(np.percentile(ueber[sl][q],60)),2)))
def zerlege(F,g,fein=.6,mind=22,steil=4.3):
    """Fläche F (Spielkoordinaten) nach gemessener Höhe zerlegen. Liefert [(Polygon, Höhe oder None, Netz, Kollision)]; Höhen absolut"""
    w=achse(F);c_,s_=math.cos(w),math.sin(w);hin=[c_,s_,-s_,c_,0,0];her=[c_,-s_,s_,c_,0,0];Fr=affine_transform(F,hin);a,b,c,e=Fr.buffer(2).bounds;q=.5
    nu,nv=int((c-a)/q)+1,int((e-b)/q)+1;u,v=np.meshgrid(a+(np.arange(nu)+.5)*q,b+(np.arange(nv)+.5)*q);x,z=u*c_-v*s_,u*s_+v*c_
    weit=contains_xy(Fr.buffer(1.6),u,v);inn=contains_xy(Fr.buffer(-.9),u,v)
    if inn.sum()<24: inn=contains_xy(Fr.buffer(-.35),u,v)
    if inn.sum()<16: return []
    Hn=feld(S,x,z);sp=feld(SPANNE,x,z);eben=inn&(sp<.38)
    def komp(m,dh,Hh):
        n=m.size;id_=np.arange(n).reshape(m.shape);E=[]
        for A_,B_ in((np.s_[:,1:],np.s_[:,:-1]),(np.s_[1:],np.s_[:-1])): k=m[A_]&m[B_]&(np.abs(Hh[A_]-Hh[B_])<dh);E.append((id_[A_][k],id_[B_][k]))
        r,k=np.concatenate([t[0] for t in E]),np.concatenate([t[1] for t in E]);_,l=connected_components(coo_matrix((np.ones(len(r),bool),(r,k)),(n,n)),directed=False);return np.where(m,l.reshape(m.shape),-1)
    L=np.full(Hn.shape,-1,int);art=[]
    l=komp(eben,.3,Hn)
    for k,n in zip(*np.unique(l[l>=0],return_counts=True)):
        if n*q*q>=mind*.55: m=l==k;L[m]=len(art);art.append(float(np.median(Hn[m])))
    if (L>=0).sum()>.5*inn.sum(): steil=min(steil,1.5)                               # Flachdachbau: Stufen sind senkrechte Wände, keine Schrägen
    rest=inn&(L<0)&(sp<steil);tief=binary_opening(rest,np.ones((7,7)));l=komp(tief,1.9,Hn)
    for k,n in zip(*np.unique(l[l>=0],return_counts=True)):
        m=l==k
        if n*q*q<mind: continue
        h=Hn[m];A_=np.column_stack([u[m],v[m],np.ones(m.sum())]);s=np.linalg.lstsq(A_,h,rcond=None)[0];r=h-A_@s
        for _ in range(3): g_=np.abs(r)<max(.35,np.median(np.abs(r))*2.5);s=np.linalg.lstsq(A_[g_],h[g_],rcond=None)[0];r=h-A_@s
        if (np.abs(r)<.5).mean()>.85: L[m]=len(art);art.append(('ebene',s));continue
        # Flachdach voller Technik: liegt fast die Hälfte in einem 1,3 m dünnen Band, ist das Band das Dach und der Rest steht als Kästen darauf (ein Netz sähe aus wie zerknülltes Papier)
        a0,d0=band(h);a1,d1=band(r);neig=math.degrees(math.atan(math.hypot(s[0],s[1])));streu=float(np.ptp(np.percentile(r,[8,92])))
        if d0>=.46 and (neig<4 or streu<2.6 or d0>=.55) or d0>=.3 and np.median(h)-g>40 and n*q*q<400: L[m]=len(art);art.append(a0);kaesten(m,Hn-a0,np.full(Hn.shape,a0),g,u,v,c_,s_)
        elif d1>=.5 and streu<3.4: t_=s+np.array([0,0,a1]);L[m]=len(art);art.append(('ebene',t_));Q_=t_[0]*u+t_[1]*v+t_[2];kaesten(m,Hn-Q_,Q_,g,u,v,c_,s_)
        else: L[m]=len(art);art.append(('netz',))
    if not art: L[inn]=0;art=[('netz',)] if np.ptp(np.percentile(Hn[inn],[10,90]))>1.2 else [float(np.median(Hn[inn]))]
    # übrige Zellen: zum ähnlichsten Feld in der Nähe, sonst zum nächsten
    ziel=zuordnen(L,weit);fr=inn&(L<0)
    if fr.any() and len(art)>1:
        best=np.full(L.shape,np.inf);wahl=ziel.copy()
        for k,t in enumerate(art):
            m=L==k;i_,j_=np.where(m)
            if not len(i_): continue
            i0,i1,j0,j1=max(0,i_.min()-9),i_.max()+10,max(0,j_.min()-9),j_.max()+10;sl=np.s_[i0:i1,j0:j1];dist,(ii,jj)=distance_transform_edt(~m[sl],return_indices=True);hk=t if isinstance(t,float) else Hn[sl][ii,jj]
            ko=np.abs(Hn[sl]-hk)*1.2+dist*q*.7;ko[dist*q>4]=np.inf;q_=ko<best[sl];best[sl][q_]=ko[q_];wahl[sl][q_]=k
        ziel=np.where(fr&np.isfinite(best),wahl,np.where(L>=0,L,-1));ziel=zuordnen(ziel,weit)
    for _ in range(2):                                                              # Ränder glätten: Mehrheit im 2,5-m-Fenster
        bw=np.zeros(L.shape);neu=ziel.copy()
        for k in np.unique(ziel[ziel>=0]):
            f=uniform_filter((ziel==k).astype(np.float32),5);m=f>bw+1e-4;bw[m]=f[m];neu[m]=k
        ziel=np.where(weit,neu,-1)
    T=Affine(q,0,a,0,q,b);PP=[(Polygon(p['coordinates'][0],p['coordinates'][1:]),int(k)) for p,k in shapes(ziel.astype(np.int32),mask=weit,transform=T)]
    geo=list(shapely.coverage_simplify([p for p,_ in PP],1.5));geo=begradige(geo);st=[]
    for p,(_,k) in zip(geo,PP):
        for r in pz(gut(p).intersection(Fr)): st.append([r,k])
    gross=[t for t in st if t[0].area>=8 and t[0].buffer(-.45).area>0] or st[:1]
    for p in [t[0] for t in st if not any(t is r for r in gross)]:                  # Splitter dem Nachbarn mit der längsten gemeinsamen Kante
        if p.area<1e-4: continue
        n=max(gross,key=lambda t:p.buffer(.03).intersection(t[0]).area);n.append(p)
    out=[]
    ebene={}
    for t in gross:
        p=unary_union([t[0]]+t[2:]) if len(t)>2 else t[0];p=p.buffer(.004,join_style=2).buffer(-.004,join_style=2) if len(t)>2 else p;t[0]=p
    # ebene Nachbarn mit fast gleicher Höhe verschmelzen
    fl=[[t[0],art[t[1]]] for t in gross if isinstance(art[t[1]],float)];sc=[[t[0],art[t[1]],t[1]] for t in gross if not isinstance(art[t[1]],float)];k=0
    while k<len(fl):
        j=next((j for j in range(len(fl)) if j!=k and abs(fl[j][1]-fl[k][1])<.7 and fl[j][0].distance(fl[k][0])<.02),None)
        if j is None: k+=1;continue
        A1,A2=fl[k][0].area,fl[j][0].area;fl[k]=[unary_union([fl[k][0],fl[j][0]]).buffer(.004,join_style=2).buffer(-.004,join_style=2),(fl[k][1]*A1+fl[j][1]*A2)/(A1+A2)];del fl[j];k=0
    heim=lambda p:affine_transform(p,her)
    for p,h in fl:
        for r in pz(p.simplify(.08)):
            if r.area>1 and h-g>1.8: out.append((heim(r),h,None,[(heim(r),0,h-g)]))
    for p,t,k in sc:
        m=(ziel==k)&inn
        if t[0]=='ebene': hf=lambda x,y,s=t[1]:s[0]*x+s[1]*y+s[2]
        else:
            Q=glatt(S,x,z);kern_=(L==k)&inn
            if kern_.sum()>30: _,(ii,jj)=distance_transform_edt(~kern_,return_indices=True);Q=np.where(kern_|(np.abs(Q-Q[ii,jj])<2.5),Q,Q[ii,jj])     # Zellen einer Hauswand nehmen die Höhe des nächsten Dachstücks, sonst hinge das Dach wie ein Tuch herunter
            _,(ii,jj)=distance_transform_edt(~m,return_indices=True);Q=Q[ii,jj]
            hf=lambda x,y,Q=Q:Q[np.floor((np.asarray(y)-b)/q).astype(int).clip(0,nv-1),np.floor((np.asarray(x)-a)/q).astype(int).clip(0,nu-1)]
        for r in pz(p.simplify(.08)):
            if r.area<2: continue
            try: R,D=netz(r,hf,fein)
            except Exception as er: print('Netz',er,round(r.area));continue
            if not D or max(t[:,2].max() for t in D)-g<2: continue
            ko=[];hh=np.where(m,Hn,np.nan);mm=contains_xy(r,u,v);lo=max(g+2,np.nanpercentile(hh[m],2));stu=2.5
            Qf=hf(u,v);n=0
            while True:
                l0=lo+n*stu;k_=mm&((Qf<l0+stu) if n==0 else (Qf>=l0)&(Qf<l0+stu))
                for s_2,w_ in shapes(k_.astype(np.uint8),mask=k_,transform=T):
                    s2=Polygon(s_2['coordinates'][0],s_2['coordinates'][1:]).simplify(.9).intersection(r)
                    for s3 in pz(s2):
                        if s3.area>3: ko.append((heim(s3),0,min(l0+stu*.55,float(np.nanmax(Qf[mm])))-g))
                n+=1
                if not (mm&(Qf>=lo+n*stu)).any() or n>60: break
            dr=lambda q3:np.column_stack([q3[:,0]*c_-q3[:,1]*s_,q3[:,2],q3[:,0]*s_+q3[:,1]*c_])
            out.append((heim(r),None,(dr(R),[dr(t) for t in D]),ko))
    return out
def tuerme(e,func,F,g):
    """Schlanke Türme in der Fläche F (Höhen aus S): ein Schaft, der unten plötzlich breiter wird. Aus der Weite je Höhe werden senkrechte Geschosse und ein Helm,
    danach steht in S an ihrer Stelle das Dach ringsum. Als Höhennetz sähe ein Turm wie eine heruntergebrannte Kerze aus."""
    w=achse(F);c_,s_=math.cos(w),math.sin(w);Fr=affine_transform(F,[c_,s_,-s_,c_,0,0]);a,b,c,d_=Fr.buffer(2).bounds;q=.5;her=[c_,-s_,s_,c_,0,0]
    nu,nv=int((c-a)/q)+1,int((d_-b)/q)+1;u,v=np.meshgrid(a+(np.arange(nu)+.5)*q,b+(np.arange(nv)+.5)*q);x,z=u*c_-v*s_,u*s_+v*c_;inn=contains_xy(Fr.buffer(1),u,v);Hr=np.where(inn,feld(S,x,z)-g,0);out=[]
    for _ in range(4):
        i=int(Hr.argmax());top=float(Hr.flat[i])
        if top<38: break
        prof=[];lv=top-.5;ruhe=0;ws=0;m=None
        while lv>2.5:
            l,_n=label(Hr>lv);m=l==l.flat[i];A=m.sum()*q*q;W=math.sqrt(A)
            if A>450: break
            if len(prof)>3:
                zu=W-prof[-4][1]
                if ruhe>=10 and zu>2 and W>1.45*ws: break                            # 5 m Schaft gesehen, jetzt kommt das Haus
                if zu<1.1: ruhe+=1;ws=W if ruhe>=10 else ws
                elif ruhe<10: ruhe=0
            prof.append((lv,W,m));lv-=.5
        while len(prof)>6 and ruhe>=10 and prof[-1][1]>1.12*ws: prof.pop()
        fuss=prof[-1][0] if prof else top;weit=prof[-1][1] if prof else 99
        lang=1
        if prof: jj,ii=np.nonzero(prof[-min(7,len(prof))][2]);lang=max(np.ptp(u[jj,ii])+q,np.ptp(v[jj,ii])+q)/(min(np.ptp(u[jj,ii]),np.ptp(v[jj,ii]))+q)
        if ruhe<10 or top-fuss<max(14,1.7*weit) or not 4<weit<15.5 or lang>1.45: Hr[binary_dilation(prof[-1][2] if prof else m,iterations=6)]=0;continue
        P_=prof[::-1];h=np.array([r[0] for r in P_]);W=median_filter(np.array([r[1] for r in P_]),5);k=[0,len(h)-1]
        while True:                                                                 # Umriss W(h) auf wenige Knicke bringen
            e_=np.abs(W-np.interp(h,h[k],W[k]));j=int(e_.argmax())
            if e_[j]<.5 or len(k)>9: break
            k=sorted(set(k+[j]))
        st=[]                                                                       # [Art, unten, oben, Weite unten, Weite oben, Maske]
        for j0,j1 in zip(k[:-1],k[1:]):
            s0=(W[j0]-W[j1])/max(h[j1]-h[j0],.5);mi=P_[(j0+j1)//2][2];art='schaft' if s0<.14 else 'dach'
            if art=='schaft': wm=float(W[j0:j1+1].mean());st.append(['schaft',h[j0],h[j1],wm,wm,mi])
            else: st.append(['dach',h[j0],h[j1],float(W[j0]),float(W[j1]),mi])
        if st[0][0]=='dach': st.insert(0,['schaft',h[0]-1,h[0],st[0][3],st[0][3],P_[0][2]])
        while len(st)>2 and st[-1][0]=='schaft' and st[-1][3]<3 and st[-2][0]=='dach': st.pop()                          # Wetterfahne und Antenne sind kein Geschoss
        r_=[]                                                                       # ein Rücksprung zwischen zwei Geschossen ist ein Absatz mit Gesims, kein umlaufendes Dach
        for t_ in st:
            if t_[0]=='schaft' and r_ and r_[-1][0]=='dach':
                d_0=len(r_)
                while r_[d_0-1][0]=='dach': d_0-=1
                r_[d_0-1][2]=(r_[d_0][1]+r_[-1][2])/2;del r_[d_0:]
            r_.append(t_)
        st=r_
        if e in HELM:
            while st[-1][0]=='dach' or st[-1][3]<4: st.pop()
        def form(m,w_):                                                             # Querschnitt in der Weite w_: Rechteck oder Achteck um die Mitte der Maske
            jj,ii=np.nonzero(m);cu,cv=u[jj,ii].mean(),v[jj,ii].mean();du,dv=np.ptp(u[jj,ii])+q,np.ptp(v[jj,ii])+q;eck=len(jj)*q*q/(du*dv)>.86;r_=min(1.35,max(.74,du/dv))**.5
            if eck: p_=[(-.5*r_,-.5/r_),(.5*r_,-.5/r_),(.5*r_,.5/r_),(-.5*r_,.5/r_)]
            else: ro=1/math.sqrt(2*math.sqrt(2));p_=[(ro*math.cos(t_),ro*math.sin(t_)) for t_ in (np.arange(8)+.5)*math.pi/4]
            return lambda f,n=0:[(cu+f*w_*x_,cv+f*w_*y_) for x_,y_ in p_]
        D=lambda p,y:np.array([p[0]*c_-p[1]*s_,y,p[0]*s_+p[1]*c_]);teile=[];j=0
        while j<len(st):
            _,h0,h1,w0,_w,mi=st[j];f=form(mi,w0);e0=f(1.);j+=1;dr=[];y=g+h1;w1=w0;r0=e0;oben=True
            while j<len(st) and st[j][0]=='dach':                                   # Dachstücke darüber bis zum nächsten Schaft oder zur Spitze
                w2=max(.02,st[j][4]);spitz=j==len(st)-1 and w2<2.8;y2=g+(top+min(3.,w2*.8) if spitz else top if j==len(st)-1 else st[j][2]);r1=f(0.) if spitz else f(w2/w0)     # die Spitze fehlt der Messung, der Filter nimmt sie weg
                for n in range(len(r0)):
                    a_,b_=r0[n],r0[(n+1)%len(r0)];a2,b2=r1[n],r1[(n+1)%len(r0)];dr.append(np.array([D(a_,y),D(b_,y),D(b2,y2)]))
                    if not spitz: dr.append(np.array([D(a_,y),D(b2,y2),D(a2,y2)]))
                r0,y,w1=r1,y2,w2;oben=not spitz;j+=1
            if oben and dr: dr+=[np.array([D(r0[0],y),D(r0[n],y),D(r0[n+1],y)]) for n in range(1,len(r0)-1)]
            P=affine_transform(Polygon(e0),her);P=P if P.exterior.is_ccw else Polygon(list(P.exterior.coords)[::-1]);nz=(np.array([D(r_,g+h1) for r_ in e0]),[t_ if np.cross(t_[1]-t_[0],t_[2]-t_[0])[1]>=0 else t_[::-1] for t_ in dr]) if dr else None
            ko=[(P,0,h1)]+([(affine_transform(Polygon(f(.62)),her),0,h1+.5*(y-g-h1))] if dr and y-g-h1>2 else []);teile.append(bauteil(e,func,g,P,g+h1,nz,ko))
        out+=teile;mw=binary_dilation(P_[0][2],iterations=3);ring=binary_dilation(mw,iterations=4)&~mw&inn;dach_=float(np.percentile(Hr[ring],70)) if ring.sum()>12 else h[0]-1;dach_=min(dach_,h[0])
        print('Turm',e,'Ort',round(float(x.flat[i])),round(float(z.flat[i])),'Fuß',round(h[0],1),'Spitze',round(top,1),'|',' '.join(f'{a_[0][0]}{a_[1]:.0f}-{a_[2]:.0f}:{a_[3]:.1f}>{a_[4]:.1f}' for a_ in st))
        Hr[mw]=np.minimum(Hr[mw],0);E_,N_=utm(x[mw],z[mw]);i_,j_=np.floor(5822000-N_).astype(int),np.floor(E_-390000).astype(int);S[i_,j_]=np.minimum(S[i_,j_],g+dach_)
    return out
NR=[0]
def bauteil(e,func,g,P,h,nz,ko):
    """Ein Feld als LoD2-Teil: Wände je Kante (außen gesehen gegen den Uhrzeigersinn), Dach, Boden"""
    wand=[];ringe=[P.exterior]+list(P.interiors)
    if nz: hoehe={(round(x,2),round(z,2)):y for x,y,z in nz[0]};ro=nz[0][:,[0,2]]
    for nr,R in enumerate(ringe):
        c=np.array(R.coords);aus=R.is_ccw!=(nr>0)
        for p,q in zip(c[:-1],c[1:]):
            l=np.hypot(*(q-p))
            if l<.04: continue
            if aus: p,q=q,p                                                          # x/z ist linkshändig: erst andersherum zeigt die Wand nach außen
            if nz is None: o=[(q[0],h,q[1]),(p[0],h,p[1])]
            else:
                dq=(q-p)/l;s=(ro-p)@dq;ab_=np.abs((ro-p)@np.array([-dq[1],dq[0]]));k=np.where((ab_<.02)&(s>-.02)&(s<l+.02))[0];k=k[np.argsort(-s[k])];o=[(p[0]+dq[0]*s[m],nz[0][m,1],p[1]+dq[1]*s[m]) for m in k]
                if len(o)<2: hh=float(nz[0][:,1].min());o=[(q[0],hh,q[1]),(p[0],hh,p[1])]
            wand.append([np.array([(p[0],g,p[1]),(q[0],g,q[1])]+o,float)])
    ri=lambda R,y:np.column_stack([np.array(R.coords)[:-1,0],np.full(len(R.coords)-1,y),np.array(R.coords)[:-1,1]])
    dachfl=[[ri(R,h) for R in ringe]] if nz is None else [[t] for t in nz[1]]
    NR[0]+=1;return dict(elter=e,id=f'{e}_dom{NR[0]}',dach='1000' if nz is None else '9999',func=func,hoehe=(h if nz is None else max(t[:,1].max() for t in nz[1]))-g,wand=wand,dachfl=dachfl,boden=[[ri(R,g) for R in ringe]],spiel=True,koll=ko,dom=True)
neu=[];weg={k for k,o in enumerate(obj) if o['id'] in KUPPEL};stat=[0,0,0]
grund=lambda o:unary_union([gut(Polygon(p[0][:,[0,2]],[r[:,[0,2]] for r in p[1:]])) for p in(o['boden'] or o['dachfl'])]).buffer(.01,join_style=2).buffer(-.01,join_style=2)
# Hochhaus an der Galeria (Rohbau fertig, in LoD2 nicht enthalten)
w_=achse(unary_union([grund(obj[k]) for k in EL[GALERIA]]));g_=G[GALERIA];HOCH=umriss(-82,-62,45,100,w_,g_);print('Hochhaus Galeria',round(HOCH.area),np.round(HOCH.exterior.coords,1).tolist())
hh_=float(np.median(feld(S,*np.array(HOCH.buffer(-4).exterior.segmentize(2).coords).T)))-g_;senke(HOCH,g_+45,g_+35.6);SPANNE=maximum_filter(S,3)-minimum_filter(S,3);Sg=feld(S,gx,gz)
for k in EL[DOM_]:
    o=obj[k];g=G[DOM_];F=grund(o);w_=achse(F)
    if F.area<2000: continue
    c_,s_=math.cos(w_),math.sin(w_);T=[(affine_transform(box(-r,-r,r,r),[c_,-s_,s_,c_,x,z]),h) for x,z,r,h in[(-782.4,306.6,7.6,43.4),(-747,362,7.6,43.4),(-732,284.2,6.3,38.6),(-703,328.4,6.3,40.4)]];X=F
    F=F.union(unary_union([t for t,_ in T]).intersection(F.buffer(1.5)));E=F.bounds;xx,zz=np.meshgrid(np.arange(E[0]-2,E[2]+2,.4),np.arange(E[1]-2,E[3]+2,.4));E_,N_=utm(xx,zz);i,j=np.floor(5822000-N_).astype(int),np.floor(E_-390000).astype(int);S[i,j]=np.minimum(S[i,j],g+32.6);SPANNE=maximum_filter(S,3)-minimum_filter(S,3)
    neu+=[bauteil(DOM_,o['func'],g,*t) for p in pz(F.difference(unary_union([t for t,_ in T]))) for t in zerlege(p,g,.8,60)]+[bauteil(DOM_,o['func'],g,q,g+h,None,[(q,0,h)]) for t,h in T for q in pz(t.intersection(F))];weg.add(k);print('Dom neu',round(X.area),round(F.area),[(round(o['hoehe'],1),o['dach'],len(o['dachfl'])) for o in neu])
for k,o in enumerate(obj):                                                          # Neue Synagoge: die beiden Ecktürme an der Straße bis unter ihre Kuppel (LoD2 kennt den rechten nur 3 m hoch)
    if o['id'] in('DEBE3DYIHbEo8Vy5','DEBE3DUO8TFzQeXH'): g=G[o['elter']];neu+=[bauteil(o['elter'],o['func'],g,q,g+30.4,None,[(q,0,30.4)]) for q in pz(grund(o))];weg.add(k)
neu.append(bauteil('NEU_HOCHHAUS','31001_2020',g_,HOCH,g_+hh_,None,[(HOCH,0,hh_)]));print('Hochhaus Höhe',round(hh_,1))
for k in falsch:
    if k in weg: continue
    o=obj[k];g=G[o['elter']];F=grund(o);AKT=o['elter'];zn=max(abs(v) for v in F.bounds)>818;TU=tuerme(o['elter'],o['func'],F,g) if o['hoehe']>0 and o['elter'] not in(DOM_,HUMBOLDT,GALERIA,'DEBE01YYK00005yc') else []
    if TU: SPANNE[:]=maximum_filter(S,3)-minimum_filter(S,3)
    T=[t for p in pz(F) if p.area>3 for t in zerlege(p,g,1.3 if zn else .65,40 if zn else 20)];A=sum(t[0].area for t in T)
    if A<.5*F.area: print('zu wenig übrig',o['elter'],o['id'],round(F.area),round(A),np.round(F.centroid.coords[0]));stat[2]+=1
    if k in schief and A<.6*F.area:                                                 # zu klein zum Zerlegen: ein flaches Dach in gemessener Höhe, oder gar kein Haus
        T=[];TU=[]
        for q in pz(F):
            E=q.bounds;X,Z=np.meshgrid(np.arange(E[0],E[2],.4),np.arange(E[1],E[3],.4));m=contains_xy(q.buffer(-.5),X,Z);m=m if m.sum()>3 else contains_xy(q,X,Z)
            if q.area>4 and m.any() and (h_:=float(np.percentile(feld(S,X[m],Z[m]),40))-g)>2.2: T.append((q,g+h_,None,[(q,0,h_)]))
    elif not T and n_[k]>f_[k]*1.3: continue
    weg.add(k);neu+=[bauteil(o['elter'],o['func'],g,*t) for t in T]+TU;stat[0]+=1;stat[1]+=len(T)
print('neu aufgebaut',stat[0],'Teile als',stat[1],'Felder, Dachdreiecke der Netze',sum(len(o['dachfl']) for o in neu if o['dach']=='9999'),'Leerstände',stat[2])
# ---- Fehlende Bauten
from boden_lib import hol
B=json.load(open('berlin.json'));foto=hol(X0,X0+W,Z0,Z0+H,W,H,8).astype(np.float32);ndvi=(foto[...,3]-foto[...,0])/(foto[...,3]+foto[...,0]+1)
hg=np.minimum(feld(d,gx,gz),feld(b,gx,gz))-Dg;sperr=unary_union([gut(Polygon(p)).buffer(4) for p in B['viaduct']]+[gut(Polygon(p)).buffer(1) for p in B['water'] if len(p)>3]+[LineString(p).buffer(7) for p,h in B['tram'] if h]+[gut(Polygon(p[0][:,[0,2]])).buffer(1.2) for e in(TURM,) for k in EL[e] for p in obj[k]['boden']])
m=(hg>2.7)&~binary_dilation(Wer>=0,iterations=2)&(ndvi<.14)&~contains_xy(sperr,gx,gz);m=binary_opening(m,np.ones((5,5)));l,n=label(m);rau=feld(SPANNE,gx,gz);zus=[]
for i,s in enumerate(find_objects(l),1):
    q=l[s]==i;A=q.sum()
    if A<60 or A>16000: continue
    if (rau[s][q]<.8).mean()<.33 or np.median(ndvi[s][q])>.1: continue
    P=unary_union([Polygon(p['coordinates'][0],p['coordinates'][1:]) for p,_ in shapes(q.astype(np.uint8),mask=q,transform=Affine(1,0,X0+s[1].start,0,1,Z0+s[0].start))]).buffer(1.2,join_style=2).buffer(-.7,join_style=2)
    for p in pz(P):
        if p.area<60 or p.buffer(-1.9).is_empty: continue
        w=achse(p.minimum_rotated_rectangle);c_,s_=math.cos(w),math.sin(w);r=begradige([affine_transform(p,[c_,s_,-s_,c_,0,0]).simplify(1.4)],2.2)[0];r=affine_transform(r,[c_,-s_,s_,c_,0,0])
        for t in pz(r):
            if t.area>55: zus.append(Polygon(t.exterior,[h for h in t.interiors if Polygon(h).area>40]))
# Begrünte Dächer fallen oben durch den Pflanzenindex: was die Kartendaten als Haus kennen und beide Messungen glatt und hoch zeigen, kommt dazu
belegt=[gut(Polygon(p[0][:,[0,2]])) for k,o in enumerate(obj) if k not in weg or o['id'] in KUPPEL for p in o['boden'] if len(p[0])>2]+[gut(Polygon(p[0][:,[0,2]])) for o in neu for p in o['boden'] if len(p[0])>2]+list(zus);tb_=STRtree(belegt);nz=len(zus)
for _,p,*_ in B['blocks']:
    P=gut(Polygon(p));f=[belegt[k] for k in tb_.query(P)];r=P.difference(unary_union(f).buffer(.5,join_style=2)) if f else P
    for q in pz(r.buffer(-1.4,join_style=2).buffer(1.4,join_style=2)):
        if q.area<60 or q.intersects(sperr): continue
        a,b_,c,e_=q.bounds;q_=contains_xy(q,gx,gz)&(gx>a)&(gx<c) if False else None;i0,i1,j0,j1=max(0,int(b_-Z0)),min(H,int(e_-Z0)+2),max(0,int(a-X0)),min(W,int(c-X0)+2);q_=contains_xy(q,gx[i0:i1,j0:j1],gz[i0:i1,j0:j1])
        if q_.sum()<45: continue
        h_=hg[i0:i1,j0:j1][q_]
        if np.median(h_)>2.7 and (h_>2.5).mean()>.8 and (rau[i0:i1,j0:j1][q_]<.9).mean()>.5: zus.append(Polygon(q.exterior,[h for h in q.interiors if Polygon(h).area>40]))
print('aus den Kartendaten ergänzt',len(zus)-nz)
# Kiosk neben dem U-Bahn-Abgang am Alexanderplatz: für die Suche oben zu klein
w_=math.radians(45.2);c_,s_=math.cos(w_),math.sin(w_);KIOSK=affine_transform(box(-4.35,-4.35,4.35,4.35),[c_,-s_,s_,c_,82.3,62.7]);zus.append(KIOSK)
# Brücken liegen höher als das Geländemodell, Baucontainer stehen auf der Fahrbahn: beides ist kein Haus
STR_=unary_union([LineString(p).buffer(b/2,cap_style=2) for p,b,k,*_ in B['roads'] if k>=2 and len(p)>1]);nz=len(zus);zus=[P for P in zus if P.intersection(STR_).area<.2*P.area];print('auf der Straße, weggelassen',nz-len(zus))
nf=0;liste=[]
for P in zus:
    g=float(np.median(feld(DGM,*np.array(P.exterior.coords).T)));AKT=e=f'NEU_{round(P.centroid.x)}_{round(P.centroid.y)}';T=zerlege(P,g,1.2 if max(abs(v) for v in P.bounds)>818 else .7,24,1.5)
    T=[t for t in T if not(t[0].area<60 and t[1] and t[1]-g>40)]                         # Kranmast und Bauaufzug am Rohbau sind kein Haus
    if not T: continue
    neu+=[bauteil(e,'31001_2020',g,*t) for t in T];nf+=1;liste.append((e,round(P.area),[round(t[1]-g,1) if t[1] else 'Netz' for t in T]))
print('fehlende Bauten ergänzt',nf);[print(*t) for t in sorted(liste,key=lambda t:-t[1])[:45]]
# ---- Aufbauten auf sonst richtigen Flachdächern
auf=list(KASTEN);print('Kästen auf neu gebauten Dächern',len(auf));flach={k for k,o in enumerate(obj) if o['dach']=='1000' and k not in weg and o['elter'] not in FESTE and not o['func'].startswith('51009')};ist=np.isin(Wer,list(flach))&kern;hoch=ist&(ab>1.2)&(ab<9);hoch=binary_opening(hoch,np.ones((3,3)));l,n=label(hoch)
for i,s in enumerate(find_objects(l),1):
    q=l[s]==i;A=q.sum()
    if A<9: continue
    k=np.bincount(Wer[s][q]).argmax();o=obj[k];x,z=gx[s][q],gz[s][q]
    if (ndvi[s][q]>.15).mean()>.4: continue                                         # Baumkrone über dem Dach
    w=ACHSE.get(k) if 'ACHSE' in globals() else None
    if w is None:
        if 'ACHSE' not in globals(): ACHSE={}
        w=ACHSE[k]=achse(unary_union([gut(Polygon(p[0][:,[0,2]])) for p in o['dachfl']]))
    c_,s_=math.cos(w),math.sin(w);u,v=x*c_+z*s_,-x*s_+z*c_;d_=ab[s][q];u0,u1=np.percentile(u,[4,96]);v0,v1=np.percentile(v,[4,96]);u0-=.6;u1+=.6;v0-=.6;v1+=.6
    if (u1-u0)*(v1-v0)>A*2.1 or min(u1-u0,v1-v0)<2: continue                        # L-Formen und schmale Brüstungen auslassen
    y=float(np.median(Hm[s][q]));auf.append(dict(elter=o['elter'],ecken=[[round(a*c_-b*s_,2),round(a*s_+b*c_,2)] for a,b in((u0,v0),(u1,v0),(u1,v1),(u0,v1))],unten=round(y,2),oben=round(y+float(np.percentile(d_,60)),2)))
print('Dachaufbauten',len(auf),'Fläche',round(sum(Polygon(a['ecken']).area for a in auf)))
json.dump(auf,open('aufbauten.json','w'))
pickle.dump([o for k,o in enumerate(obj) if k not in weg]+neu,open('lod2_fein.pkl','wb'));print('lod2_fein.pkl',len(obj)-len(weg)+len(neu),'Teile')
