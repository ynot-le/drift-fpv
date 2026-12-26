# Boden aufraeumen: Menschen, Autos, Schirme und deren Schlagschatten aus dem Luftbild nehmen (sie stehen als Modelle im Spiel oder fehlen),
# dazu die Belagskarte boden/maske.jpg und die Standorte der Passanten. Nach 33, 36 und 40 auf dem mini in ~/drift-berlin:
# .venv/bin/python tools/37_flecken.py plan.json [fern] [mitte]     (rund 4 Minuten)
# maske.jpg, 4096 x 2496 ueber die ganze Karte: R = Abstand zur Bordsteinkante (0,5 = Kante, 8 m Spanne, hell = Fahrbahn),
# G = Rasen und Beete, B = Abstand zur naechsten Hauswand (0 = Wand, 1 = 6 m und mehr).
import sys,os,json,math,subprocess,hashlib,time,numpy as np
sys.path.insert(0,'tools')
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from shapely.geometry import LineString,Polygon,box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from boden_lib import hol
Image.MAX_IMAGE_PIXELS=None
OUT,TMP='out/karte/boden/','out/fein/';t0=time.time()
PLAN=dict(fern=(-1640,1640,-760,1240,6560,4000),mitte=(-819.2,819.2,-819.2,819.2,8192,8192))
B=json.load(open('berlin.json'));HAUS=[Polygon(p).buffer(0) for p,u,o in json.load(open('out/karte/kollision.json')) if len(p)>2 and u<2 and o>2.2];HAUS=[h for h in HAUS if h.area>4]
WEGE=[(LineString(p),b,k) for p,b,k,f in B['roads'] if len(p)>1 and k>=2]   # auch Bruecken (f=1): dort liegt dieselbe Fahrbahn
WASSER=[Polygon(q[0],q[1:]) for q in json.load(open('out/karte/gelaende.json'))['wasser']]
PLATZ=unary_union([Polygon(p).buffer(0) for p in B['plaza'] if len(p)>3])
def flaeche(polys,x0,z0,k,form):
    M=Image.new('1',(form[1],form[0]),0);D=ImageDraw.Draw(M)
    for g in polys:
        for q in getattr(g,'geoms',[g]):
            if q.geom_type!='Polygon': continue
            D.polygon([((x-x0)/k,(z-z0)/k) for x,z in q.exterior.coords],fill=1)
            for r in q.interiors: D.polygon([((x-x0)/k,(z-z0)/k) for x,z in r.coords],fill=0)
    return np.asarray(M).copy()
LUM=np.array([.2126,.7152,.0722],np.float32)
# ---- Belagskarte, gerechnet auf 0,4 m
K=.4;X0,Z0=-1640,-760;H,W=5000,8200
roh=np.zeros((H,W,4),np.float32)
for z in range(0,H,1250): roh[z:z+1250]=hol(-1640,1640,Z0+z*K,Z0+(z+1250)*K,W,1250,2)
L=roh[...,:3]@LUM;ndvi=(roh[...,3]-roh[...,0])/(roh[...,3]+roh[...,0]+8);haus=flaeche(HAUS,X0,Z0,K,(H,W));wasser=flaeche(WASSER,X0,Z0,K,(H,W))
# Schatten macht den Index unruhig: dort strenger
gruen=(ndvi>np.where(L<46,.30,.16))&~haus&~wasser;gruen=nd.median_filter(gruen.astype(np.uint8),5).astype(bool)
frei=~haus&~gruen&~wasser;kern=flaeche([l.buffer(max(.8,b/2-.6),cap_style=2) for l,b,_ in WEGE],X0,Z0,K,(H,W));mitte_=flaeche([l.buffer(b/2,cap_style=1,join_style=1) for l,b,_ in WEGE],X0,Z0,K,(H,W));weit=flaeche([l.buffer(b/2+3.4,cap_style=1,join_style=1) for l,b,_ in WEGE],X0,Z0,K,(H,W))
platz=flaeche([PLATZ],X0,Z0,K,(H,W));Lm=nd.uniform_filter(nd.median_filter(L,7),3)
def umfeld(m,s=30): g=nd.gaussian_filter(m.astype(np.float32),s,truncate=2.5);return nd.gaussian_filter(np.where(m,Lm,0).astype(np.float32),s,truncate=2.5)/np.maximum(g,1e-4),g
Lr,gr=umfeld(kern&frei);Lw,gw=umfeld(frei&~weit&(L>52));sicher=(gr>.004)&(gw>.004)&(abs(Lr-Lw)>9)
band=weit&~kern;wahl=np.where(sicher,np.abs(Lm-Lr)<np.abs(Lm-Lw),mitte_);schatten=(Lm<64)|nd.binary_dilation(gruen,iterations=3);wahl=np.where(schatten,mitte_,wahl)          # unter Kronen und im Schatten gilt die Strassenbreite der Karte
str_=(kern|(band&wahl))&~haus&~wasser&~(platz&~mitte_);str_=nd.gaussian_filter(str_.astype(np.float32),4.5)>.5
lab,n=nd.label(str_);gross=np.bincount(lab.ravel())>250;gross[0]=False;str_=gross[lab];lab,n=nd.label(~str_);gross=np.bincount(lab.ravel())>90;str_=~(gross[lab]&~str_)
d=(nd.distance_transform_edt(str_)-nd.distance_transform_edt(~str_))*K;d=nd.gaussian_filter(d.astype(np.float32),1.6)
wand=np.minimum(nd.distance_transform_edt(~haus)*K/6,1)
aus=np.stack([np.clip(.5+d/8,0,1),nd.gaussian_filter(gruen.astype(np.float32),1.1),nd.gaussian_filter(wand.astype(np.float32),.8)],-1)
Image.fromarray((aus*255+.5).astype(np.uint8)).resize((4096,2496),Image.LANCZOS).save(OUT+'maske.jpg',quality=93,subsampling=0);print('Belag: Fahrbahn',round(str_.mean()*100,1),'% Gruen',round(gruen.mean()*100,1),'%',round(time.time()-t0),'s',flush=True)
np.savez_compressed('out/belag.npz',str=str_,gruen=gruen,haus=haus,wasser=wasser)
# ---- Flecken
leute=[]
# Am Dom liegen Reste der gruenen Kupferdaecher neben den Waenden auf dem Pflaster (das Luftbild bildet die Kuppeln leicht versetzt ab)
DOM=unary_union([h for h in HAUS if h.distance(box(-770,300,-720,350))<14 and h.area>60]);KUPFER=DOM.buffer(4.5)
def hole(F,x0,z0,k,h,w):                                                                  # Maske aus dem 0,4-m-Raster in beliebiger Aufloesung
    z=np.clip(((z0+(np.arange(h)+.5)*k-Z0)/K).astype(int),0,H-1);x=np.clip(((x0+(np.arange(w)+.5)*k-X0)/K).astype(int),0,W-1);return F[np.ix_(z,x)]
def putzen(t,x0,z0,k,rnd,sammeln):
    """t = Ausschnitt uint8 RGB, k = m je Bildpunkt. Kleine Flecken auf Pflaster und Asphalt durch den Belag ringsum ersetzen."""
    h,w=t.shape[:2];f=2 if k<.3 else 1;a=t.astype(np.float32);kl=a[:h//f*f,:w//f*f].reshape(h//f,f,w//f,f,3).mean((1,3)) if f>1 else a;kk=k*f;hh,ww=kl.shape[:2]
    st,gr,ha,wa=(hole(M,x0,z0,kk,hh,ww) for M in (str_,nd_gr,haus,wasser))
    if KUPFER.intersects(box(x0,z0,x0+w*k,z0+h*k)):
        g_=lambda F:np.pad(np.stack([nd.zoom(F[...,c],f,order=1) for c in range(F.shape[2])],-1),((0,h-hh*f),(0,w-ww*f),(0,0)),mode='edge');l=kl@LUM;tuerkis=nd.uniform_filter(kl[...,1]-kl[...,0]-.12*l,3)>3
        q=flaeche([KUPFER],x0,z0,kk,(hh,ww))&tuerkis&~gr&~ha&~wa;q=nd.binary_dilation(q,iterations=2)&~gr&~wa;w_=(~q&~gr&~ha&~wa&~tuerkis).astype(np.float32);voll,da=kl.copy(),np.zeros((hh,ww),bool)
        for s_ in (1.6,3.2,6.4,12.8): g=nd.gaussian_filter(w_,s_/kk);m=~da&(g>.06);voll[m]=(nd.gaussian_filter(kl*w_[...,None],(s_/kk,s_/kk,0))/np.maximum(g,1e-3)[...,None])[m];da|=m     # naechster freier Belag, im Schatten also verschatteter
        q=nd.gaussian_filter(q.astype(np.float32),.8)[...,None];kl=kl*(1-q)+voll*q;q,v_=g_(q),g_(voll);a=a*(1-q)+v_*q
        # Auf dem Dach selbst wirft die Kuppel im Spiel ihren eigenen Schatten: den aus dem Luftbild aufhellen, sonst ist die Haelfte schwarz
        d_=flaeche([DOM],x0,z0,kk,(hh,ww));t_=np.clip((nd.gaussian_filter(l,.7/kk)-62)/48,0,1);s_=(nd.gaussian_filter(d_.astype(np.float32),.8)*(1-t_*t_*(3-2*t_)))[...,None];a=a*(1+g_(s_)*np.array([1.6,1.3,.65],np.float32));kl=kl*(1+s_*np.array([1.6,1.3,.65],np.float32))
    l=kl@LUM;tabu=gr|nd.binary_dilation(ha,iterations=max(1,round(.6/kk)))|wa
    r=max(3,round(5.2/kk)|1);leer=np.where(tabu,np.nan,l);med=np.stack([nd.percentile_filter(np.where(tabu,255 if q else 0,kl[...,c]) if False else kl[...,c],50,size=r) for c in range(3) for q in (0,)],-1);m=med@LUM
    dunkel=(m-l>8+.10*m)&(m>30);hell=(l-m>13+.12*m)
    weg=np.zeros_like(tabu);s3=nd.generate_binary_structure(2,2)
    for art,q in (('d',dunkel),('h',hell)):
        q=q&~tabu;breit=nd.binary_opening(q,s3);q=np.where(st,nd.binary_dilation(breit,s3,iterations=1)&q,q)          # auf der Fahrbahn bleiben schmale Markierungen
        if art=='h': q=np.where(st,q,nd.binary_dilation(breit,s3)&q)                                              # helle Fugen und Baender im Pflaster ebenso
        lab,n=nd.label(q,s3);g=np.bincount(lab.ravel())*kk*kk;ok=(g>.14)&(g<(17 if art=='d' else 15));ok[0]=False;weg|=ok[lab]
        if art=='d' and sammeln:
            for s,(nr) in zip(nd.find_objects(lab),range(1,n+1)):
                if s is None or not .3<g[nr]<2.9: continue
                jj,ii=np.nonzero(lab[s]==nr);zz,xx=z0+(jj.mean()+s[0].start+.5)*kk,x0+(ii.mean()+s[1].start+.5)*kk;j_,i_=int(jj.mean())+s[0].start,int(ii.mean())+s[1].start
                if st[j_,i_] or m[j_,i_]<62: continue
                leute.append((float(xx),float(zz),float((m-l)[s][lab[s]==nr].mean()),float(g[nr])))
    weg=nd.binary_dilation(weg,s3,iterations=1);R=np.repeat(np.repeat(weg,f,0),f,1) if f>1 else weg
    R=nd.gaussian_filter(np.pad(R,((0,h-R.shape[0]),(0,w-R.shape[1])),mode='edge').astype(np.float32),.9)
    gl=nd.gaussian_filter(med,(1.2/kk,1.2/kk,0)) if kk<.9 else med;gl=np.stack([nd.zoom(gl[...,c],f,order=1) for c in range(3)],-1) if f>1 else gl;gl=np.pad(gl,((0,h-gl.shape[0]),(0,w-gl.shape[1]),(0,0)),mode='edge')
    # Korn des Belags von nebenan, damit die geflickte Stelle nicht glatt wirkt
    l0=a@LUM;korn=l0-nd.gaussian_filter(l0,1.0/k);korn=np.where(R>.02,0,np.clip(korn,-9,9));s=round(3.4/k);korn=np.roll(korn,(s,-round(s*.6)),(0,1))+.5*np.roll(korn,(-s,round(s*1.3)),(0,1));
    neu=gl+korn[...,None]*.8;R=np.clip(R*1.5,0,1)[...,None];return np.clip(a*(1-R)+neu*R+.5,0,255).astype(np.uint8),weg.mean()
nd_gr=nd.binary_dilation(gruen,iterations=1)
def schattenputz(t,x0,z0,k):
    """Im Schatten der Haeuser hellt das Spiel das Luftbild stark auf. Was dort heller, dunkler oder bunter ist als der Belag (Autos, Lieferwagen, Markisen, Sonnenflecken), leuchtet sonst als Fleck."""
    f=2 if k<.3 else 1;h,w=t.shape[:2];kl=np.zeros((h//f,w//f,3),np.float32)
    for j in range(0,h//f,512): q=t[j*f:(j+512)*f,:w//f*f].astype(np.float32);kl[j:j+512]=q[:q.shape[0]//f*f].reshape(-1,f,w//f,f,3).mean((1,3))
    kk=k*f;hh,ww=kl.shape[:2];gr,ha,wa=(hole(M,x0,z0,kk,hh,ww) for M in (nd_gr,haus,wasser));fr=~gr&~nd.binary_dilation(ha,iterations=max(1,round(.4/kk)))&~wa;l=kl@LUM;s_=4.2/kk;G=lambda F:nd.gaussian_filter(F.astype(np.float32),s_,truncate=2.6)
    sch=fr&(l<78);gT=G(fr);mu=None
    for _ in range(3):                                                                   # Mittel des verschatteten Belags ringsum, Ausreisser fallen heraus
        g=G(sch);mu=np.stack([G(kl[...,c]*sch) for c in range(3)],-1)/np.maximum(g,1e-3)[...,None];lm=mu@LUM;bunt=np.abs(kl/np.maximum(kl.sum(-1,keepdims=True),6)-mu/np.maximum(mu.sum(-1,keepdims=True),6)).sum(-1);sch=fr&(l<78)&(np.abs(l-lm)<3+.22*lm)&(bunt<.11)
    anteil=G(fr&(l<78))/np.maximum(gT,1e-3);s3=nd.generate_binary_structure(2,2);q=fr&(g>.02)&((l>1.2*lm+4)|(l<.70*lm-1)|(bunt>.12));weg=np.zeros_like(q);zahl=0
    # Breite Flecken bis 60 m2 (Lieferwagen, Markisen); dann schmale Teile eines Autos (Haube, Dach, Heck) zusammengefasst bis 14 m2, Zebrastreifen sind groesser
    for q_,a_,b_ in((nd.binary_dilation(nd.binary_opening(q,s3),s3)&q,.6,60),(nd.binary_opening(nd.binary_closing(q,s3),np.ones((2,2)))&fr,1.4,14)):
        lab,n=nd.label(q_,s3);m=np.maximum(np.bincount(lab.ravel()),1);fl=m*kk*kk;an=np.bincount(lab.ravel(),anteil.ravel())/m;ok=(fl>a_)&(fl<b_)&(an>.5);ok[0]=False;weg|=ok[lab];zahl+=int(ok.sum())
    R=nd.gaussian_filter(nd.binary_dilation(weg,s3,iterations=2).astype(np.float32),.8);print('  Schattenputz',round(float(weg.mean())*100,2),'%',zahl,'Flecken');aus=t.copy();rng=np.random.default_rng(3)
    for j in range(0,hh,512):                                                            # streifenweise zurueck in die volle Aufloesung
        b=min(hh,j+512);r=np.repeat(np.repeat(R[j:b],f,0),f,1)[...,None];v=np.repeat(np.repeat(mu[j:b],f,0),f,1);korn=nd.gaussian_filter(rng.normal(0,1,r.shape[:2]).astype(np.float32),.7)[...,None]*2.2
        z=aus[j*f:b*f,:ww*f].astype(np.float32);aus[j*f:b*f,:ww*f]=np.clip(z*(1-r)+(v+korn)*r+.5,0,255).astype(np.uint8)
    return aus
for n in sys.argv[2:] or PLAN:
    x0,x1,z0,z1,w,h=PLAN[n];k=(x1-x0)/w;bild=np.asarray(Image.open(TMP+n+'.png').convert('RGB')).copy();neu=bild.copy();T,R=1024,48;an=[]
    for j in range(0,h,T):
        for i in range(0,w,T):
            a,b,c,d_=max(0,i-R),min(w,i+T+R),max(0,j-R),min(h,j+T+R);m0=len(leute);q,q_=putzen(bild[c:d_,a:b],x0+a*k,z0+c*k,k,None,True);an.append(q_)
            tt,ss=min(T,w-i),min(T,h-j);neu[j:j+ss,i:i+tt]=q[j-c:j-c+ss,i-a:i-a+tt];xa,xb,za,zb=x0+i*k,x0+(i+tt)*k,z0+j*k,z0+(j+ss)*k
            leute[m0:]=[p+(n,) for p in leute[m0:] if xa<=p[0]<xb and za<=p[1]<zb]
        print(n,'Zeile',j,'Anteil',round(float(np.mean(an))*100,2),'%',round(time.time()-t0),'s',flush=True)
    for _ in 1,2: neu=schattenputz(neu,x0,z0,k)                                           # zweimal: was neben einer Markise stand, wird erst danach einzeln erkannt
    Image.fromarray(neu).save(TMP+n+'_rein.png',compress_level=1);print(subprocess.run([TMP+'astc','8',TMP+n+'_rein.png',OUT+n+'.bin'],check=True,capture_output=True,text=True).stdout)
    with open(OUT+n+'.bin','ab') as g: g.write(hashlib.sha1(open(OUT+n+'.jpg','rb').read()).digest())
# ---- Passanten: nur wo das feine Bild vorliegt, sonst aus dem groben. Nicht zwei auf derselben Stelle, hoechstens 2600
leute=[p for p in leute if p[4]=='mitte' or not(abs(p[0])<818 and abs(p[1])<818)];leute.sort(key=lambda p:-p[2]);zelle={};gut=[]
for p in leute:
    q=(int(p[0]//1.1),int(p[1]//1.1))
    if any((q[0]+i,q[1]+j) in zelle for i in (-1,0,1) for j in (-1,0,1)): continue
    zelle[q]=1;gut.append(p)
print('Passanten erkannt',len(leute),'einzeln',len(gut));plan=json.load(open(sys.argv[1]))
naeher=sorted(gut,key=lambda p:(math.hypot(p[0]+250,p[1]-150)>900,-p[2]));plan['menschen']=[[round(p[0],1),round(p[1],1)] for p in naeher[:2600]];json.dump(plan,open(sys.argv[1],'w'),separators=(',',':'));print('FERTIG',round(time.time()-t0),'s')
