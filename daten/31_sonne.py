# Sonnenstand aus den Schatten im Luftbild schaetzen: Hoehenkarte aus LoD2, Schatten je Azimut/Hoehe rechnen, mit Bildhelligkeit vergleichen
import pickle,json,sys,numpy as np
sys.path.insert(0,'tools')
from rasterio.features import rasterize
from affine import Affine
from scipy.ndimage import map_coordinates
from umrechnung import A,B,TX,TZ
from boden_lib import hol
obj=pickle.load(open('lod2.pkl','rb'));info=pickle.load(open('info.pkl','rb'))
def lauf(cx,cz,r=400):
    n=2*r;sh=[]
    for o in obj:
        if o['elter']=='DEBE01YYK0000B8a' or o['elter'] not in info: continue                        # Fernsehturm, dazu Scheinbauten, die 15_oberflaeche.py weglaesst
        g=info[o['elter']]['g']
        for p in o['dachfl']:
            x,z=A*p[0][:,0]+B*p[0][:,2]+TX,-B*p[0][:,0]+A*p[0][:,2]+TZ
            if abs(x.mean()-cx)<r+150 and abs(z.mean()-cz)<r+150: sh.append((dict(type='Polygon',coordinates=[list(zip(x,z))+[(x[0],z[0])]]),float(p[0][:,1].mean()-g)))
    sh.sort(key=lambda t:t[1]);H=rasterize(sh,(n,n),transform=Affine(1,0,cx-r,0,1,cz-r),fill=0,dtype='float32')
    I=hol(cx-r,cx+r,cz-r,cz+r,n,n,4);hell=I[...,:3].mean(-1);ndvi=(I[...,3]-I[...,0])/(I[...,3]+I[...,0]+1)
    M=(H==0)&(ndvi<.12);M[:20]=M[-20:]=M[:,:20]=M[:,-20:]=False
    Y,X=np.nonzero(M);v=np.log(hell[M]+8)
    def wert(az,el):
        dx,dz=np.sin(np.radians(az)),-np.cos(np.radians(az));t=np.tan(np.radians(el));S=np.zeros(len(X),bool)
        for k in np.arange(1.5,140/t,1.5):
            xx=(X+dx*k).astype(int);yy=(Y+dz*k).astype(int);ok=(xx>=0)&(xx<n)&(yy>=0)&(yy<n)
            q=np.zeros(len(X),bool);q[ok]=H[yy[ok],xx[ok]]>k*t;S|=q
        return (v[~S].mean()-v[S].mean())*np.sqrt(S.mean()*(1-S.mean()))/v.std() if S.any() else 0
    best=max((wert(a,e),a,e) for a in range(90,271,10) for e in range(25,64,6))
    for st in (4,1.5,.5): 
        _,a,e=best;best=max((wert(a+i*st,e+j*st),a+i*st,e+j*st) for i in range(-2,3) for j in range(-2,3))
    return best
r=[]
for c in [(0,0),(-900,200),(900,200),(-400,-300)]:
    b=lauf(*c);r.append(b);print(c,'Korrelation %.3f Azimut %.1f Hoehe %.1f'%b,flush=True)
json.dump(r,open('sonne.json','w'))
