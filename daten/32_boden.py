# Bodentexturen fern/mitte/nah aus TrueDOP, dezent korrigiert
import sys,json,os,numpy as np
sys.path.insert(0,'tools')
from boden_lib import hol,fertig
from PIL import Image
OUT='out/karte/boden/';os.makedirs(OUT,exist_ok=True)
R=json.load(open('sonne.json'));w=[r for r in R if r[0]>.4] or R
J={}
for n,(x0,x1,z0,z1,W,H,lev,sch,sig,q) in dict(fern=(-1640,1640,-760,1240,4096,2498,4,.35,.8,86),mitte=(-819.2,819.2,-819.2,819.2,4096,4096,2,.4,.8,86),nah=(-409.6,409.6,-409.6,409.6,4096,4096,1,.55,1.,90)).items():
    a=fertig(hol(x0,x1,z0,z1,W,H,lev),sch,sig);Image.fromarray(a).save(OUT+n+'.jpg',quality=q,subsampling=1,optimize=True,progressive=False)
    J[n]=dict(datei=n+'.jpg',x0=x0,x1=x1,z0=z0,z1=z1);print(n,a.shape,round(os.path.getsize(OUT+n+'.jpg')/1e6,1),'MB',a.reshape(-1,3).mean(0).round(1),flush=True)
g=np.array([r[0] for r in w]);J['sonne']=dict(azimut=round(float((g*[r[1] for r in w]).sum()/g.sum()),1),hoehe=round(float((g*[r[2] for r in w]).sum()/g.sum()),1))
json.dump(J,open(OUT+'boden.json','w'),indent=1);print(J)
