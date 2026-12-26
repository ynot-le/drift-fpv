# Feine Bodenbilder fuer das iPhone: mitte 8192 x 8192 (0,20 m je Bildpunkt), fern 6560 x 4000 (0,50 m).
# Nur als gepackte .bin, denn unkomprimiert braeuchten sie 490 MB Grafikspeicher. Die JPG aus 32_boden.py bleiben der
# kleine Ersatz fuer Geraete ohne ASTC; ihre SHA-1 haengt an der .bin, damit der Build sie als zusammengehoerig erkennt.
# Schreibt out/fein/<name>.png; gesaeubert und gepackt werden sie in 37_flecken.py.
# Aufruf auf dem mini in ~/drift-berlin: .venv/bin/python tools/33_boden_fein.py [fern] [mitte]
import sys,os,subprocess,numpy as np
sys.path.insert(0,'tools')
from boden_lib import hol,fertig
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
OUT='out/karte/boden/';TMP='out/fein/';os.makedirs(TMP,exist_ok=True)
subprocess.run(['swiftc','-O','tools/astc.swift','-o',TMP+'astc'],check=True)
PLAN=dict(fern=(-1640,1640,-760,1240,6560,4000,2,.35,.8),mitte=(-819.2,819.2,-819.2,819.2,8192,8192,1,.45,.9))
# Was als Modell im Spiel steht, soll nicht zusaetzlich flach auf dem Boden liegen: Dach und Schatten der Weltzeituhr durch Pflaster von nebenan ersetzen
FLICKEN=[(88.65,93.3,3.75,13.7,-3.9),(84.9,89.7,3.9,14.5,-5.0),(77.4,39.2,3.4,14.9,-3.0),(81.2,38.6,2.6,11.5,-5.0)]   # x, z, Radius, Versatz der Vorlage (alles Meter); zuletzt der Schatten des Schildtraegers am U-Bahn-Abgang
def flicken(bild,x0,x1,z0,z1):
    H,W=bild.shape[:2];p=(x1-x0)/W
    for x,z,r,dx,dz in FLICKEN:
        i,j,R_,a,b=int((x-x0)/p),int((z-z0)/p),int(r/p)+3,round(dx/p),round(dz/p)
        if not(R_<i<W-R_ and R_<j<H-R_): continue
        Y,X=np.mgrid[-R_:R_+1,-R_:R_+1];m=np.clip((r-np.hypot(X,Y)*p)/.5,0,1)[...,None]
        ziel=bild[j-R_:j+R_+1,i-R_:i+R_+1];vorlage=bild[j+b-R_:j+b+R_+1,i+a-R_:i+a+R_+1].copy()
        ziel[:]=(ziel*(1-m)+vorlage*m+.5).astype(np.uint8)
if __name__!='__main__': PLAN={};sys.argv=sys.argv[:1]
for n in sys.argv[1:] or PLAN:
    x0,x1,z0,z1,W,H,lev,sch,sig=PLAN[n];bild=np.zeros((H,W,3),np.uint8);K=2048;R=16   # in Kacheln mit Rand, sonst reicht der Speicher nicht
    for j in range(0,H,K):
        for i in range(0,W,K):
            a,b,c,d=max(0,i-R),min(W,i+K+R),max(0,j-R),min(H,j+K+R);px,pz=(x1-x0)/W,(z1-z0)/H
            t=fertig(hol(x0+a*px,x0+b*px,z0+c*pz,z0+d*pz,b-a,d-c,lev),sch,sig)
            w,h=min(K,W-i),min(K,H-j);bild[j:j+h,i:i+w]=t[j-c:j-c+h,i-a:i-a+w]
        print(n,'Zeile',j,flush=True)
    flicken(bild,x0,x1,z0,z1);Image.fromarray(bild).save(TMP+n+'.png',compress_level=1);print(n,bild.shape,bild.reshape(-1,3).mean(0).round(1),flush=True)
print('FERTIG')
