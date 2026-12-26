# Vergleicht LoD2-Grundrisse mit den Grundrissen des Spiels (berlin.json) und misst Versatz, Massstab, Drehung
import json,pickle,sys
import numpy as np
from shapely.geometry import Polygon
from shapely.strtree import STRtree
from shapely import make_valid
from shapely.ops import unary_union
d=json.load(open('berlin.json'));o=pickle.load(open('lod2.pkl','rb'))
def poly(r):
    p=Polygon(r); return p if p.is_valid else make_valid(p)
A=[poly(b[1]) for b in d['blocks']]
grp={}
for q in o:
    for p in q['boden']: grp.setdefault(q['elter'],[]).append(poly(p[0][:,[0,2]]))
B=[unary_union(v) for v in grp.values()]
def fit(s,t,w=None):
    # Aehnlichkeit s->t
    w=np.ones(len(s)) if w is None else w
    ms=(s*w[:,None]).sum(0)/w.sum();mt=(t*w[:,None]).sum(0)/w.sum();a=s-ms;b=t-mt
    c=(w*(a[:,0]*b[:,0]+a[:,1]*b[:,1])).sum();e=(w*(a[:,0]*b[:,1]-a[:,1]*b[:,0])).sum();n=(w*(a**2).sum(1)).sum()
    p,q=c/n,e/n;R=np.array([[p,-q],[q,p]]);return R,mt-R@ms
def info(R,t,txt): print(f'{txt}: Versatz im Ursprung ({t[0]:.2f},{t[1]:.2f}) m, Massstab {np.hypot(R[0,0],R[1,0]):.6f}, Drehung {np.degrees(np.arctan2(R[1,0],R[0,0])):.4f} Grad')
from shapely.affinity import affine_transform
R,t=np.eye(2),np.zeros(2)
for it in range(8):
    C=[affine_transform(p,[R[0,0],R[0,1],R[1,0],R[1,1],t[0],t[1]]) for p in A]
    tr=STRtree(B);S=[];T=[];I=[]
    for i,c in enumerate(C):
        if c.area<60: continue
        best=None
        for j in tr.query(c):
            x=c.intersection(B[j]).area/c.union(B[j]).area
            if best is None or x>best[0]: best=(x,j)
        if best and best[0]>(.45 if it==0 else .8): S.append(A[i].centroid.coords[0]);T.append(B[best[1]].centroid.coords[0]);I.append(best[0])
    S=np.array(S);T=np.array(T);w=np.ones(len(S))
    if it==0: print('Roh: Paare',len(S),'Median IoU',np.median(I).round(3),'Versatz Median',np.median(T-S,0).round(2),'Betrag median/p95',np.percentile(np.linalg.norm(T-S,axis=1),[50,95]).round(2))
    for _ in range(20):
        R,t=fit(S,T,w);e=np.linalg.norm(S@R.T+t-T,axis=1);w=1/np.maximum(e,.2)
info(R,t,f'berlin.json -> LoD2 ({len(S)} Paare, IoU median {np.median(I):.3f}, Restfehler median {np.median(e):.2f} p90 {np.percentile(e,90):.2f} m)')
info(np.linalg.inv(R),-np.linalg.inv(R)@t,'Umkehrung LoD2 -> berlin.json')
json.dump({'R':R.tolist(),'t':t.tolist()},open('lage.json','w'))
for p in [(-1600,-700),(1600,-700),(-1600,1200),(1600,1200),(-175.45,131.35),(51.7,-106.1)]:
    p=np.array(p);print('Abweichung bei',p,(R@p+t-p).round(2))
