# Uebersicht der Rohdaten in Spielkoordinaten, klein
import numpy as np,rasterio,glob
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from scipy.ndimage import map_coordinates,gaussian_filter
from PIL import Image
import sys;sys.path.insert(0,'tools')
from umrechnung import utm
def hol(x0,x1,z0,z1,W,H,lev):
    """Luftbild-Ausschnitt in Spielkoordinaten. lev: Verkleinerung der Quelle (1,2,4..)"""
    out=np.zeros((H,W,4),np.float32);cnt=np.zeros((H,W),bool)
    X,Z=np.meshgrid(x0+(np.arange(W)+.5)*(x1-x0)/W,z0+(np.arange(H)+.5)*(z1-z0)/H)
    E,N=utm(X,Z)
    Emin=E.min()-5;Emax=E.max()+5;Nmin=N.min()-5;Nmax=N.max()+5
    px=.2*lev
    # gemeinsames Mosaik des benoetigten Fensters
    w=int((Emax-Emin)/px)+2;h=int((Nmax-Nmin)/px)+2
    M=np.zeros((4,h,w),np.uint8);E00=np.floor(Emin/px)*px;N00=np.ceil(Nmax/px)*px
    for f in sorted(glob.glob('roh/dop*.jp2')):
        with rasterio.open(f) as d:
            b=d.bounds;e0=max(E00,b.left);e1=min(E00+w*px,b.right);n1=min(N00,b.top);n0=max(N00-h*px,b.bottom)
            if e1<=e0 or n1<=n0: continue
            c0=round((e0-E00)/px);c1=round((e1-E00)/px);r0=round((N00-n1)/px);r1=round((N00-n0)/px)
            win=rasterio.windows.from_bounds(e0,n0,e1,n1,d.transform)
            M[:,r0:r1,c0:c1]=d.read(window=win,out_shape=(4,r1-r0,c1-c0),resampling=Resampling.average)
    co=np.array([(N00-N)/px-.5,(E-E00)/px-.5])
    for k in range(4): out[...,k]=map_coordinates(M[k],co,order=1 if lev>1 else 3,mode='nearest',output=np.float32)
    return out.clip(0,255)
def fertig(a,schaerfe,sig):
    a=a[...,:3]/255.
    L=a@np.array([.2126,.7152,.0722],np.float32)
    a=a*np.array([1.025,1.,.955],np.float32)                       # leichter Blaustich der Aufnahme
    s=np.clip((.30-L)/.30,0,1)[...,None]                            # Schatten zusaetzlich etwas entblaeuen
    a=a*(1+s*np.array([.05,.01,-.07],np.float32))
    a=np.clip((a-.022)/(.965-.022),0,1)                            # Dunst abziehen
    a=a+.10*(a-.5)*(1-np.abs(2*a-1))                                # sanfte Kontrastkurve
    g=(a@np.array([.2126,.7152,.0722],np.float32))[...,None];a=g+(a-g)*1.07
    l=g[...,0];d=l-gaussian_filter(l,sig);d=np.clip(d,-.10,.10)     # Schaerfung begrenzt, keine Saeume
    return (np.clip(a+schaerfe*d[...,None],0,1)*255+.5).astype(np.uint8)
if __name__=='__main__':
    a=hol(-1640,1640,-760,1240,1640,1000,8);Image.fromarray(a[...,:3].astype('uint8')).save('out/probe_fern.jpg',quality=88)
    a=hol(-150,150,-150,150,1500,1500,1);Image.fromarray(a[...,:3].astype('uint8')).save('out/probe_nah.jpg',quality=90)
