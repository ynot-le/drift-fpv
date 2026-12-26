import numpy as np, rasterio, json
from PIL import Image
def lies(p):
    b=open(p,'rb').read();i=b.index(b'\n\n')+2;j=b.index(b'\n',i);t=b[i:j].split();H,W=int(t[1]),int(t[3]);d=np.frombuffer(b,np.uint8,offset=j+1);k=0
    out=np.zeros((H,W,4),np.uint8)
    for y in range(H):
        assert d[k]==2 and d[k+1]==2; k+=4
        for c in range(4):
            x=0;r=out[y,:,c]
            while x<W:
                n=int(d[k]);k+=1
                if n>128: r[x:x+n-128]=d[k];k+=1;x+=n-128
                else: r[x:x+n]=d[k:k+n];k+=n;x+=n
    e=np.ldexp(1.0,out[...,3].astype(int)-136); return (out[...,:3]*e[...,None]).astype(np.float32)
def rle(row):
    o=bytearray();x=0;W=len(row)
    while x<W:
        n=1
        while x+n<W and n<127 and row[x+n]==row[x]: n+=1
        if n>3: o+=bytes([128+n,row[x]]);x+=n;continue
        s=x
        while x<W and x-s<128:
            if x+3<W and row[x]==row[x+1]==row[x+2]==row[x+3]: break
            x+=1
        o+=bytes([x-s])+row[s:x].tobytes()
    return o
def schreib(p,a):
    H,W,_=a.shape;m=a.max(2);e=np.where(m>1e-9,np.floor(np.log2(np.maximum(m,1e-9)))+1,0);s=np.where(m>1e-9,256/np.exp2(e),0)
    q=np.zeros((H,W,4),np.uint8);q[...,:3]=np.clip(a*s[...,None],0,255);q[...,3]=np.where(m>1e-9,e+128,0)
    with open(p,'wb') as f:
        f.write(f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {H} +X {W}\n".encode())
        for y in range(H):
            f.write(bytes([2,2,W>>8,W&255]))
            for c in range(4): f.write(rle(q[y,:,c]))
a=lies('roh4k.hdr');H,W,_=a.shape
L=a@[.2126,.7152,.0722]
el=(0.5-(np.arange(H)+.5)/H)*180
y,x=np.unravel_index(np.argsort(L.ravel())[-40:],L.shape)
sy,sx=y.mean(),x.mean(); print('Sonne px',sx,sy,'Hoehe',90-sy/H*180,'max',L.max())
om=np.cos(np.radians(el))*(np.pi/H)*(2*np.pi/W)
up=el>0; cosz=np.sin(np.radians(el)).clip(0)
E=(a*(om*cosz)[:,None,None])[up].sum((0,1));print('Irradianz ges',E)
clampv=np.percentile(L[up],99.0);print('p50,p99',np.percentile(L[up],50),clampv)
d=np.minimum(a,clampv*1.5); Ed=(d*(om*cosz)[:,None,None])[up].sum((0,1));print('Irr diffus',Ed)
# Entsaettigen Violett -> natuerliches Blau
def grade(z):
    l=(z@np.array([.2126,.7152,.0722],np.float32))[...,None]
    M=np.array([[.86,.14,.0],[.05,.93,.02],[.0,.13,.87]],np.float32)
    z=z@M.T; sat=np.maximum(z[...,2]-z[...,0],0); z=z.copy(); z[...,1]+=.16*sat; z[...,0]-=.10*sat; return z
g=grade(d)
hor=g[(el>1)&(el<6)].mean((0,1)); hz=hor/hor.mean()*.55+np.array([.95,1.0,1.06])*.45; hz=hor/hor.mean()*.25+np.array([.93,1.0,1.10])*.75;hz=hz*hor.mean()*1.25; print('Horizont',hor,hz)
e=el[:,None,None]
# Dunst zum Horizont, darunter neutral
f=np.exp(-np.clip(e,0,None)/7)*.72+.05
s=g*(1-f)+hz*f
boden_dunst=hz*np.array([.93,.95,.97])
t=np.clip(-e/5,0,1);t=t*t*(3-2*t)
s=np.where(e<0,(hz*(1-.62)*0+ (g[int(H/2)-1:int(H/2)].mean((0,1))*.23+hz*.77))*(1-t)+boden_dunst*t,s)
# weicher Uebergang an der Horizontlinie
k=np.clip((e+1.5)/3.0,0,1);k=k*k*(3-2*k);m=(np.abs(e)<1.5)
s=np.where(m,s*k+hz*(1-k),s)
s=np.where(e<=-1.5,hz*(1-t)+boden_dunst*t,s).astype(np.float32)
# JPG: Belichtung, weiche Schulter
ex=.50/np.percentile((s@[.2126,.7152,.0722])[(el>25)],60)*.84
z=s*ex; thr=.42
z=np.where(z>thr,thr+(1-thr)*(1-np.exp(-(z-thr)/(1-thr)/1.35)),z)
srgb=np.where(z<=.0031308,12.92*z,1.055*np.clip(z,0,1)**(1/2.4)-.055)
srgb+= (np.random.default_rng(0).random(srgb.shape)-.5)/255
Image.fromarray((np.clip(srgb,0,1)*255+.5).astype(np.uint8)).resize((4096,2048)).save('../out/himmel/himmel.jpg',quality=93,subsampling=0)
# Umgebung: Sonne geklemmt, unten Stadtboden (Albedo ~.18, inkl. Sonnenlicht)
Eb=(g*(om*cosz)[:,None,None])[up].sum((0,1)); 
bod=np.array([.19,.185,.175])*(Eb*1.9)/np.pi
u=s.copy(); tt=np.clip(-e/8,0,1); u=np.where(e<0,u*(1-tt)+bod*tt,u)
u=u.reshape(512,H//512,1024,W//1024,3).mean((1,3)); schreib('../out/himmel/umgebung.hdr',u)
json.dump({"quelle":"kloofendal_48d_partly_cloudy_puresky (Poly Haven, CC0)","bild":{"datei":"himmel.jpg","breite":4096,"hoehe":2048},"umgebung":{"datei":"umgebung.hdr","breite":1024,"hoehe":512,"sonne_geklemmt":True},
 "sonne":{"u":round(float((sx+.5)/W),5),"v_von_oben":round(float((sy+.5)/H),5),"hoehe_grad":round(float(90-(sy+.5)/H*180),2)},
 "horizontfarbe_linear":[round(float(v),4) for v in np.minimum(hz*ex,1)],"belichtung_jpg_zu_hdr":round(float(ex),4)},open('../out/himmel/himmel.json','w'),indent=1)
print(u.shape,u.mean(),'boden',bod,'ex',ex)
