# Baeume: Verzweigung per Space Colonization, Laub als Bueschelkarten, Atlas, GLB
import numpy as np, io, os, sys, json, urllib.request
from scipy.spatial import cKDTree
from scipy import ndimage
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from glb import glb
B=os.path.expanduser('~/drift-berlin/baum'); OUT=os.path.expanduser('~/drift-berlin/out/baeume')
ARTEN=['linde','platane','ahorn']
P={ # Kronenansatz, Kronendurchmesser, Profil (Hoehe in Krone -> rel. Radius)
 'linde':  dict(ballen=52,kb=.17,d=.66,prof=[(0,.42),(.12,.80),(.32,1.),(.55,.92),(.78,.64),(.93,.32),(1,.08)],leit=.82,seed=5),
 'platane':dict(ballen=44,kb=.20,d=.84,prof=[(0,.35),(.15,.72),(.40,.98),(.62,1.),(.82,.78),(.95,.42),(1,.12)],leit=.45,seed=21),
 'ahorn':  dict(ballen=48,kb=.18,d=.74,prof=[(0,.45),(.14,.84),(.36,1.),(.60,.95),(.80,.72),(.94,.38),(1,.10)],leit=.62,seed=34)}
def einh(v): return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def skelett(art):
    p=P[art]; rg=np.random.default_rng(p['seed']); kb=p['kb']; R=p['d']/2
    pt=np.array(p['prof']); prof=lambda t:np.interp(t,pt[:,0],pt[:,1])
    # klumpige Huelle
    ph=rg.uniform(0,6.28,(7,)); kl=lambda a,t:1+.11*np.sin(3*a+ph[0]+4*t)+.10*np.sin(5*a+ph[1]-7*t)+.08*np.sin(2*a+ph[2]+11*t)-.04
    n=26000; t=rg.random(n); a=rg.uniform(0,2*np.pi,n); r=np.sqrt(rg.random(n))
    rr=prof(t)*R*kl(a,t)*r; A=np.c_[rr*np.cos(a),kb+t*(.985-kb),rr*np.sin(a)]; A=A[rg.random(n)<prof(t)**2*(.25+.75*r**2)]
    # Ballen: Luecken zwischen Astpartien
    nb=p['ballen']; bi=[A[0]]; D=np.full(len(A),9.)
    for _ in range(nb-1): D=np.minimum(D,np.linalg.norm(A-bi[-1],axis=1)); bi.append(A[np.argmax(D*rg.uniform(.55,1,len(A)))])
    bi=np.array(bi); br=rg.uniform(.066,.112,nb)*(p['d']/.72)**.5; e,j=cKDTree(bi).query(A); q=(A-bi[j])*np.array([1,1.35,1]); A=A[np.linalg.norm(q,axis=1)<br[j]][:4200]
    nodes=[np.array([0.,0,0])]; par=[-1]; st=.0125; d=np.array([0,1.,0])
    while nodes[-1][1]<kb+(1-kb)*p['leit']*.75:
        d=einh(d+rg.normal(0,.045,3)+np.array([0,.12,0])-np.array([nodes[-1][0],0,nodes[-1][2]])*.6); nodes.append(nodes[-1]+d*st); par.append(len(nodes)-2)
    N=np.array(nodes); par=list(par); lebt=np.ones(len(A),bool)
    sperr=N[:,1]<kb*.95
    for it in range(170):
        N_=N.copy(); N_[:len(sperr)][sperr]=99
        tr=cKDTree(N_); di,ix=tr.query(A[lebt]); Al=A[lebt]; m=di<.30
        if not m.any(): break
        s=np.zeros_like(N); np.add.at(s,ix[m],einh(Al[m]-N[ix[m]])); w=np.unique(ix[m]); g=einh(einh(s[w])+rg.normal(0,.18,(len(w),3))+np.array([0,.10,0])); neu=N[w]+g*st
        ok=tr.query(neu)[0]>st*.55; 
        if not ok.any(): break
        N=np.vstack([N,neu[ok]]); par+=list(w[ok]); q=np.where(lebt)[0]; lebt[q[cKDTree(neu[ok]).query(Al)[0]<.027]]=False
        if len(N)>16000: break
    par=np.array(par); n=len(N); rad=np.zeros(n); ri=2.35; tip=.00085; ch=[[] for _ in range(n)]
    for i in range(1,n): ch[par[i]].append(i)
    for i in range(n-1,-1,-1): rad[i]=tip**ri if not ch[i] else sum(rad[c] for c in ch[i])
    rad=rad**(1/ri); ziel=.0165 if art!='platane' else .020; k=np.log(ziel/tip)/np.log(rad[0]/tip); rad=tip*(rad/tip)**k
    # Wurzelanlauf
    rad*=1+.9*np.exp(-N[:,1]/.012)
    return N,par,ch,rad,rg
def ketten(N,par,ch,rad):
    out=[]; st=[(0,-1)]
    while st:
        s,v=st.pop(); k=[v] if v>=0 else []; i=s
        while True:
            k.append(i)
            if not ch[i]: break
            c=sorted(ch[i],key=lambda j:-rad[j]); st+=[(j,i) for j in c[1:]]; i=c[0]
        out.append(k)
    return sorted(out,key=lambda k:-rad[k[1] if len(k)>1 else k[0]]*len(k)**.5)
def dp(Q,eps):
    if len(Q)<3: return list(range(len(Q)))
    a,b=Q[0],Q[-1]; ab=b-a; L=ab@ab; t=np.clip(((Q-a)@ab)/max(L,1e-12),0,1); d=np.linalg.norm(Q-(a+t[:,None]*ab),axis=1); i=d.argmax()
    if d[i]<eps: return [0,len(Q)-1]
    l=dp(Q[:i+1],eps); return l+[i+x for x in dp(Q[i:],eps)[1:]]
STR=lambda a:((1280+256*ARTEN.index(a)+5)/2048,(1280+256*ARTEN.index(a)+251)/2048)
def holz(art,N,rad,kt,budget,eps,seiten,zent,hue):
    V=[];No=[];U=[];C=[];F=[];nt=0;nv=0; u0,u1=STR(art)
    for z,k in enumerate(kt):
        k=np.array(k); r=rad[k].copy()
        if len(k)>1 and z>0: r[0]=min(r[0],r[1]*1.15)
        Q=N[k]; s=dp(Q,eps); 
        if z==0: # Stamm: unten genauer
            s=sorted(set(s)|set(np.where(Q[:,1]<.03)[0][::1].tolist()))
        Q=Q[s]; r=r[s]; m=seiten(r.max(),z); t=2*m*(len(s)-1)
        if nt+t>budget: continue
        nt+=t; T=einh(np.gradient(Q,axis=0)) if len(Q)>2 else einh(np.repeat((Q[1]-Q[0])[None],2,0)); u=einh(np.cross(T[0],[.31,.2,.93])); v=0.
        umf=2*np.pi*max(r.max()*.8,.004)
        for i in range(len(Q)):
            u=einh(u-T[i]*(u@T[i])); w=np.cross(T[i],u); a=np.arange(m+1)/m*2*np.pi; n=np.cos(a)[:,None]*u+np.sin(a)[:,None]*w
            rr=r[i]*np.ones(m+1)
            if z==0 and Q[i,1]<.02: rr=rr*(1+.22*np.cos(a*5+1)*np.exp(-Q[i,1]/.008))
            V.append(Q[i]+n*rr[:,None]); No.append(n)
            if i: v+=np.linalg.norm(Q[i]-Q[i-1])/umf/8
            U.append(np.c_[u0+(u1-u0)*np.arange(m+1)/m,np.full(m+1,v)]); ao=1-.5*np.clip(1-np.linalg.norm((Q[i]-zent)/hue),0,.8) if Q[i,1]>zent[1]-hue[1]*.8 else 1.
            C.append(np.full((m+1,3),ao))
            if i:
                b0=nv+(i-1)*(m+1); b1=b0+m+1; j=np.arange(m); F.append(np.c_[b0+j,b1+j,b1+j+1]); F.append(np.c_[b0+j,b1+j+1,b0+j+1])
        nv+=len(Q)*(m+1)
    return np.vstack(V),np.vstack(No),np.vstack(U),np.vstack(C),np.vstack(F)
def laub(art,N,par,rad,n,L,rg,zent,hue,off):
    kand=np.where((rad<.0030)&(N[:,1]>P[art]['kb']*.9))[0]; rn=np.linalg.norm((N[kand]-zent)/hue,axis=1)
    # weit verteilte Auswahl, aussen dichter
    w=.12+np.clip(rn,0,1.1)**3; pick=[]; D=np.full(len(kand),9.); i=rg.integers(len(kand))
    for _ in range(min(n,len(kand))):
        pick.append(i); D=np.minimum(D,np.linalg.norm(N[kand]-N[kand[i]],axis=1)); i=int(np.argmax(D*w*(.75+.25*rg.random(len(kand)))))
    k=kand[np.array(pick)]
    if len(k)<n: k=np.r_[k,rg.choice(kand,n-len(k))]
    p=N[k]; bd=einh(N[k]-N[par[k]]); au=einh((p-zent)/hue**2)
    # Ballen fuer Volumen
    nb=44; z=p[rg.choice(len(p),nb,False)]
    for _ in range(8):
        l=cKDTree(z).query(p)[1]; z=np.array([p[l==j].mean(0) if (l==j).any() else z[j] for j in range(nb)])
    d=einh(.55*au+.35*bd+rg.normal(0,.50,(n,3))+np.array([0,.05,0])); q=einh(np.cross(d,rg.normal(0,1,(n,3))))
    l_=L*rg.uniform(.78,1.2,n)*(1-.25*np.clip(rn[np.searchsorted(kand,k)],0,1)); b_=l_*.94*.5
    p0=p-d*l_[:,None]*.28; V=np.stack([p0-q*b_[:,None],p0+q*b_[:,None],p0+q*b_[:,None]+d*l_[:,None],p0-q*b_[:,None]+d*l_[:,None]],1)
    V[...,1]=np.maximum(V[...,1],P[art]['kb']*.62)
    cc=np.repeat(z[l][:,None],4,1); no=einh(.52*einh((V-zent)/hue**2)+.62*einh(V-cc)+np.array([0,.10,0]))
    rt=np.linalg.norm((V-zent)/hue,axis=2); rb=np.linalg.norm(V-cc,axis=2)/.085
    ao=(.36+.64*np.clip((rt-.35)/.6,0,1)**1.2)*(.62+.38*np.clip(rb,0,1))*(.80+.20*np.clip((V[...,1]-zent[1])/hue[1]*.5+.5,0,1))
    ton=np.exp(rg.normal(0,.06,nb))[l]*np.exp(rg.normal(0,.07,n)); gelb=rg.normal(0,.05,nb)[l]+rg.normal(0,.03,n)
    C=np.clip(ao[...,None]*ton[:,None,None]*np.stack([1+gelb,np.ones(n),1-gelb],1)[:,None]*.93,0,1)
    ka=rg.integers(0,2,n); ai=ARTEN.index(art); sp=rg.random(n)<.5; x0=(ka*640+3)/2048; x1=(ka*640+637)/2048; xa=np.where(sp,x0,x1); xb=np.where(sp,x1,x0); yo=(ai*682+3)/2048; yu=(ai*682+680)/2048
    U=np.stack([np.c_[xa,np.full(n,yu)],np.c_[xb,np.full(n,yu)],np.c_[xb,np.full(n,yo)],np.c_[xa,np.full(n,yo)]],1)
    f=off+np.arange(n)[:,None]*4; F=np.r_[f+[0,1,2],f+[0,2,3]]
    return V.reshape(-1,3),no.reshape(-1,3),U.reshape(-1,2),C.reshape(-1,3),F
def atlas():
    A=np.zeros((2048,2048,4),np.float32)
    for i,a in enumerate(ARTEN):
        for k in (0,1):
            im=Image.open(f'{B}/blatt/{a}{k}.png').convert('RGBA'); im=np.asarray(im).astype(np.float32)/255
            al=im[...,3:]; l=np.where(im[...,:3]<=.04045,im[...,:3]/12.92,((im[...,:3]+.055)/1.055)**2.4)*np.array([1.16,1.07,1.02])
            pm=np.concatenate([l*al,al],2).reshape(682,2,640,2,4).mean((1,3)); al=pm[...,3]; c=pm[...,:3]/np.maximum(al,1e-4)[...,None]
            ix=ndimage.distance_transform_edt(al<.35,return_indices=True)[1]; c=c[ix[0],ix[1]]; g=ndimage.gaussian_filter(c,(6,6,0)); d=ndimage.distance_transform_edt(al<.35)[...,None]; c=np.where(d>6,g,c)
            al=np.clip(al,0,1); al[:2]=0; al[:,:2]=0; al[:,-2:]=0; al[-1:]=0
            c=np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055); A[i*682:i*682+682,k*640:k*640+640]=np.concatenate([c,al[...,None]],2)
    for i,(a,t,ton) in enumerate([('linde','bark_willow_02',(.80,.80,.80)),('platane','bark_platanus',(1.02,1.,.95)),('ahorn','bark_brown_02',(.86,.86,.86))]):
        f=f'{B}/roh/{t}.jpg'
        if not os.path.exists(f):
            kopf={"User-Agent":"tex-fetch"}; j=json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{t}',headers=kopf),timeout=30))
            dk=[k for k in j if k.lower() in('diffuse','diff','col_1','col1')][0]; open(f,'wb').write(urllib.request.urlopen(urllib.request.Request(j[dk]['1k']['jpg']['url'],headers=kopf),timeout=40).read())
        im=np.asarray(Image.open(f).convert('RGB').resize((246,256),Image.LANCZOS)).astype(np.float32)/255*np.array(ton); print(t,im.mean((0,1)))
        im=np.concatenate([im[:,-5:],im,im[:,:5]],1); A[:,1280+256*i:1536+256*i,:3]=np.tile(im,(8,1,1)); A[:,1280+256*i:1536+256*i,3]=1
    o=io.BytesIO(); Image.fromarray((np.clip(A,0,1)*255+.5).astype(np.uint8)).save(o,'PNG',optimize=True); return o.getvalue()
M={};info={}
for art in ARTEN:
    N,par,ch,rad,rg=skelett(art); kt=ketten(N,par,ch,rad); kro=N[N[:,1]>P[art]['kb']*1.1]; lo,hi=np.percentile(kro,1,0),np.percentile(kro,99,0); zent=(lo+hi)/2; zent[1]-=.01; hue=(hi-lo)/2*1.08
    print(art,'Knoten',len(N),'Ketten',len(kt),'Krone',lo,hi)
    for st,(bh,eps,n,L) in {'nah':(1990,.0030,1990,.098),'mittel':(260,.010,465,.180)}.items():
        if st=='nah': s=lambda r,z:10 if z==0 else 6 if r>.006 else 4 if r>.0028 else 3
        else: s=lambda r,z:6 if z==0 else 3
        h=holz(art,N,rad,kt[:260 if st=='nah' else 16],bh,eps,s,zent,hue); l=laub(art,N,par,rad,n,L,np.random.default_rng(P[art]['seed']+1),zent,hue,len(h[0]))
        M[f'{art}_{st}']=[np.concatenate([a,b]) for a,b in zip(h,l)]
        print(' ',st,'Holz',len(h[4]),'Laub',len(l[4]),'gesamt',len(M[f'{art}_{st}'][4]))
    v=M[art+'_nah'][0]; sk=1/np.percentile(v[:,1],99.95)
    for st in('nah','mittel'): M[f'{art}_{st}'][0]=M[f'{art}_{st}'][0]*sk
    v=M[art+'_nah'][0]; rr=np.hypot(v[:,0],v[:,2]); info[art]={'krone':round(float(2*np.percentile(rr,97)),3),'kronenansatz':P[art]['kb']}
    print('  Hoehe',v[:,1].max(),info[art])
np.savez(f'{B}/netze.npz',**{f'{k}__{i}':x for k,v in M.items() if 'nah' in k for i,x in enumerate(v)})
bild=atlas(); print('Atlas',len(bild)); open(f'{B}/atlas.png','wb').write(bild); json.dump(info,open(f'{B}/info.json','w'))
glb(f'{OUT}/baeume.glb',M,{"name":"baum","doubleSided":True,"alphaMode":"MASK","alphaCutoff":.42,"pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicFactor":0,"roughnessFactor":.85}},[("image/png",bild)])
print(os.path.getsize(f'{OUT}/baeume.glb'))
