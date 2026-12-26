# textur.py <stil> <roh> <fertig>: setzt aus den gerenderten Kanaelen die Spieltexturen zusammen
import sys, json, numpy as np
from PIL import Image
from scipy import ndimage as nd
stil,roh,fertig=sys.argv[1:4]; Z=np.load(f'{roh}/{stil}.npz'); J=json.load(open(f'{roh}/{stil}.json')); W,H=J['breite_m'],J['hoehe_m']
PUTZ,BETON,FUGE,ALU,RAHMEN,STEIN,ZIEGEL,BLECH,STOFF,INNEN,EMAIL,GLAS,STUCK,LAMELLE,GRUEN = range(1,16)
A={k:Z[k].astype('f4') for k in Z.files}; h,w=A['dat1'].shape[:2]; rng=np.random.default_rng(abs(hash(stil))%1 + len(stil)*7)
def rausch(lo,hi,anis=(1,1),seed=0):
    """periodisches Rauschen, Wellenlaenge lo..hi Meter, Std 1"""
    g=np.random.default_rng(seed+sum(map(ord,stil))); f=np.fft.rfft2(g.standard_normal((h,w)).astype('f4'))
    fy=np.fft.fftfreq(h,H/h)[:,None]*anis[1]; fx=np.fft.rfftfreq(w,W/w)[None]*anis[0]; r=np.hypot(fx,fy)+1e-9
    m=np.exp(-(1/(hi*r))**4-(lo*r)**2)/r**1.15; m[0,0]=0; n=np.fft.irfft2(f*m,(h,w)).astype('f4'); return n/n.std()
mid=np.rint(A['dat1'][...,0]*32).astype(int); rnd=A['dat1'][...,1]; rnd2=A['dat1'][...,2]
mi2=np.rint(A['dat2'][...,0]*32).astype(int)
ist=lambda *m: np.isin(mid,m)
gl=ist(GLAS)
def hoch(x): return np.stack([nd.zoom(x[...,i],(h/x.shape[0],w/x.shape[1]),order=1,mode='grid-wrap',grid_mode=True) for i in range(x.shape[2])],-1)
licht=A['licht'].mean(-1,keepdims=True); ao=A['ao'][...,:1]
offen=np.percentile(licht,90); licht=hoch(licht)[...,0]/offen; ao=np.clip(hoch(ao)[...,0],0,1); ao/=max(np.percentile(ao,92),.5); ao=np.clip(ao,0,1)
nor=np.stack([A['nor'][...,0],A['nor'][...,2],-A['nor'][...,1]],-1)
alb=A['alb1'].copy()
# ---- Oberflaechen
fein,mittel,gross=rausch(.012,.06,seed=1),rausch(.08,.6,seed=2),rausch(1.2,5,seed=3)
rauh=np.full((h,w),.85,'f4'); met=np.zeros((h,w),'f4'); hoe=np.zeros((h,w),'f4')
def setz(m,r,me=0,f=0,mi=0,g=0,zu=0,b=0):
    """Rauheit, Metall, Farbrauschen fein/mittel/gross, Zufall je Bauteil, Reliefhoehe in m"""
    k=ist(m); rauh[k]=r+(mittel[k]*.03); met[k]=me
    alb[k]*=np.clip(1+f*fein[k]+mi*mittel[k]+g*gross[k]+zu*(rnd[k]-.5),.2,2)[:,None]; hoe[k]+=b*fein[k]
setz(PUTZ,.93,f=.03,mi=.022,g=.028,b=.0007); setz(STUCK,.88,f=.02,mi=.03,g=.02,zu=.05,b=.0004)
setz(BETON,.9,f=.11,mi=.035,g=.03,zu=.10,b=.0016); setz(STEIN,.72,f=.06,mi=.05,g=.02,zu=.03,b=.0008)
setz(ZIEGEL,.88,f=.07,mi=.05,g=.025,b=.0011); setz(FUGE,.95,f=.05,mi=.05)
setz(ALU,.42,.75,mi=.012,g=.012,zu=.07); setz(BLECH,.45,.6,mi=.06); setz(RAHMEN,.38,mi=.02,zu=.04)
setz(EMAIL,.22 if stil=='glas' else .14 if stil=='parkinn' else .55,.45 if stil=='parkinn' else 0,mi=.012,g=.02,zu=.10 if stil in('glas','parkinn') else .05,b=.0000); setz(LAMELLE,.5,zu=.06); setz(STOFF,.9); setz(GRUEN,.8,zu=.5)
if stil=='stein':                                   # Muschelkalk: Poren und Schalenreste
    k=ist(STEIN); por=np.clip(rausch(.02,.12,(.6,1.4),seed=9)-1.1,0,2); alb[k]*=(1-.22*por[k])[:,None]; hoe[k]-=.0022*por[k]
if stil in('klassik','dom'):                         # Sandstein: Schichtung und dunkle Patina auf Vorspruengen
    k=ist(STEIN); schicht=rausch(.015,.2,(.15,1.6),seed=21); alb[k]*=(1+.045*schicht[k])[:,None]
    if stil=='dom': pat=np.clip(rausch(.6,4,(1.5,.5),seed=22)*.5+.4,0,1.3); alb[k]*=(1-.26*pat[k])[:,None]
if stil=='laden':                                   # Schilder: frei erfundene, allgemeine Aufschriften
    from PIL import ImageDraw, ImageFont
    S=np.zeros((h,w),'f4'); ff=['/System/Library/Fonts/Helvetica.ttc','/System/Library/Fonts/Supplemental/Arial Bold.ttf']
    def schrift(g,i): 
        for f in ([ff[1],ff[0]] if i%2 else ff):
            try: return ImageFont.truetype(f,g)
            except OSError: pass
        return ImageFont.load_default()
    T=['BLUMEN','Optik am Platz','Café','Apotheke','Obst & Gemüse','FRISEUR','Buchhandlung','SCHLÜSSELDIENST','Eiscafé']; hell=[1,0,1,1,1,0,1,1,0]; B=Image.new('L',(w,h)); Z2=ImageDraw.Draw(B)
    for k,t in enumerate(T):
        cx,cz=(k%3)*4.,(k//3)*4.; g=int(.34*h/H); fnt=schrift(g,k)
        while Z2.textlength(t,font=fnt)>2.85/W*w: g-=1; fnt=schrift(g,k)   # das Schild ist rund 3,2 m breit
        a=Z2.textbbox((0,0),t,font=fnt); Z2.text(((cx+2)/W*w-(a[0]+a[2])/2,(H-cz-3.43)/H*h-(a[1]+a[3])/2),t,font=fnt,fill=255)
    S=np.asarray(B).astype('f4')/255*ist(EMAIL); ziel=np.zeros((h,w,3),'f4')
    for k in range(9): y0,y1=int((H-(k//3)*4.-4)/H*h),int((H-(k//3)*4.)/H*h); ziel[y0:y1,int((k%3)*4./W*w):int(((k%3)*4.+4)/W*w)]=(.82,.80,.74) if hell[k] else (.05,.05,.06)
    alb=alb*(1-S[...,None])+ziel*S[...,None]
if stil=='platte':                                  # Waschbeton: Einzelkiesel
    k=ist(BETON); s=rausch(.02,.045,seed=12); alb[k]*=(1+.07*np.tanh(s[k]))[:,None]
# ---- Verwitterung: Ablagerung in Ecken, Laeufer unter Baenken und Gesimsen
aussen=ist(PUTZ,BETON,STEIN,ZIEGEL,STUCK,FUGE)|(ist(EMAIL) if stil not in('glas','parkinn') else False)
# Kanten, an denen Wasser abtropft: Oberflaeche, deren Normale nach unten zeigt oder Bauteil endet
tr=ist(BLECH,STUCK,STEIN,ALU) if stil not in('stein',) else (nor[...,1]>.4)
vor=np.roll(tr,1,0)&~tr&aussen
streif=np.clip(rausch(.03,.5,(1,.02),seed=5)*.5+.35,0,1.6)
lauf=np.zeros((h,w),'f4'); z=np.zeros(w,'f4'); ab=np.exp(-(H/h)/.55)
for d in range(2*h):
    y=d%h; z=np.maximum(z*ab,vor[y]*streif[y]); lauf[y]=z
lauf=nd.gaussian_filter(lauf,(6,2),mode='wrap')
staerke={'platte':.42,'altbau':.34,'stein':.38,'ziegel':.30,'band':.20,'glas':0,'parkinn':0,'klassik':.40,'raster':.26,'rathaus':.28,'kirche':.34,'bogen':.46,'laden':.16,'eingang':.36,'dom':.52,'behrens':.30,'kaufhaus':.22,'rohbau':.30,'schaufenster':.12}[stil]
ecke=np.clip(1-ao,0,1)*np.clip(1+.45*mittel,0,2)
schmutz=np.clip(staerke*lauf*np.clip(1+.35*gross,.2,1.8)+.22*ecke,0,.6)*aussen
alb=alb*(1-schmutz[...,None])+alb*np.array([.36,.34,.31],'f4')*schmutz[...,None]
# ---- Innenraum hinter Glas
inn=A['alb2'].copy(); s=np.isin(mi2,[STOFF]); inn[s]*=(1+.10*(A['dat2'][...,1][s]-.5))[:,None]
raumt=np.isin(mi2,[INNEN]); inn[raumt]=inn[raumt]*.75+inn[raumt].mean(-1,keepdims=True)*.25
li=np.clip(licht,0,1.25)
innen=inn*(np.clip(licht*1.05,0.02,1.1)**1.25*np.where(raumt,.60,1)*{'glas':.40,'band':.46,'laden':1.15,'bogen':.9,'parkinn':.26,'schaufenster':1.0,'kaufhaus':.62,'behrens':.55}.get(stil,.62))[...,None]
innen*=np.array({'glas':(.95,1.0,1.02),'parkinn':(.86,.98,1.10),'band':(.88,.98,.98)}.get(stil,(.97,1,.98)),'f4')
aus=alb*(1+.72*(li-1))[...,None]*np.where(aussen,{'ziegel':.95,'band':.80,'rathaus':.98,'kirche':.95,'bogen':.95,'klassik':.90,'raster':.90,'laden':.9,'behrens':.90,'kaufhaus':.92,'rohbau':.92,'schaufenster':.9}.get(stil,.84)*np.clip(1+.035*gross,.8,1.2),1)[...,None]   # Albedo echter, gealterter Wandflaechen
# Glas: gewuenschter Spiegelanteil bei senkrechtem Blick ueber Metallanteil abgebildet
for _k in [{'parkinn':.48,'glas':.66,'band':.75}.get(stil)]:          # grosse Spiegelfassaden: einzelne helle Vorhaenge ergeben aus der Ferne Rauschen, darum ruhiger
    if _k: _m=innen[gl].mean(0); innen=_m+(innen-_m)*_k
innen+=np.array([.013,.015,.016],'f4')                 # Staubfilm auf der Scheibe, nie ganz schwarz
F0={'glas':.32,'parkinn':.56,'band':.22,'platte':.13,'laden':.07,'raster':.15,'behrens':.15,'kaufhaus':.17,'schaufenster':.09}.get(stil,.11); L=innen.mean(-1)
# 0.04(1-m)+b m=F0 ; b(1-m)=L  -> nach m aufloesen
m=np.full((h,w),.5,'f4')
for _ in range(60): m=.5*m+.5*np.clip((F0-.04*(1-m))/np.clip(L/(1-m),1e-3,1),0,.85)
F=innen/(1-m)[...,None]
aus[gl]=np.clip(F[gl],0,1); met[gl]=m[gl]; rauh[gl]=.08+.02*np.clip(np.abs(mittel[gl]),0,2)
# Scheibe: leichte Schraegstellung und Woelbung, jede Spiegelung etwas anders
u,v=A['loc'][...,0],A['loc'][...,1]
nor[gl,0]=((rnd-.5)*.035+.020*(2*u-1)**3)[gl]+.0025*gross[gl]; nor[gl,1]=((rnd2-.5)*.030+.020*(2*v-1)**3)[gl]+.0025*np.roll(gross,999,1)[gl]; nor[gl,2]=1
# ---- Relief in die Normalen
g=nd.gaussian_filter(hoe,1.2,mode='wrap'); dx=(np.roll(g,-1,1)-np.roll(g,1,1))/(2*W/w); dy=(np.roll(g,1,0)-np.roll(g,-1,0))/(2*H/h)
if stil in('glas','parkinn'):                       # Blechplatten minimal bauchig
    k=ist(EMAIL); nor[k,0]+=(rnd[k]-.5)*.02; nor[k,1]+=(rnd2[k]-.5)*.02
nor[...,0]-=np.where(gl,0,dx*nor[...,2]); nor[...,1]-=np.where(gl,0,dy*nor[...,2])
k=ist(LAMELLE); nor[k,0]*=.2; nor[k,1]*=.2; nor[k,2]=1   # Lamellen flacher, sonst Flimmern in der Ferne
nor/=np.linalg.norm(nor,axis=-1,keepdims=True)+1e-9
# ---- Verkleinern auf 1024 (flaechengemittelt, linear)
def klein(x):
    x=x if x.ndim==3 else x[...,None]
    return np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(np.pad(x[...,i],((8,8),(8,8)),'wrap')).astype('f4')).resize((1024,1024),Image.BOX,box=(8,8,8+w,8+h))) for i in range(x.shape[2])],-1)
srgb=lambda x: np.where(x<=.0031308,12.92*x,1.055*np.clip(x,1e-9,1)**(1/2.4)-.055)
gk=klein(gl.astype('f4')); aok=klein(np.where(gl,1,.25+.75*ao)); n=klein(nor); laenge=np.linalg.norm(n,axis=-1,keepdims=True); n/=laenge
r=klein(rauh); r=np.clip(np.sqrt(np.clip(r**4+(1-gk)*np.clip(1-laenge,0,.25)*.5,0,1))**.5,.045,1)
def jpg(x,name,q): Image.fromarray(np.clip(x*255+.5,0,255).astype('u1')).save(f'{fertig}/{stil}_{name}.jpg',quality=q,subsampling=0,optimize=True)
f=np.clip(klein(np.clip(aus,0,1)),0,1)
jpg(srgb(f),'farbe',90); jpg(n*.5+.5,'normal',91); jpg(np.concatenate([aok,r,klein(met)],-1),'orm',88)
print(stil,'mittlere Farbe',(srgb(f.mean((0,1)))*255).round(),'Glas',round(float(gl.mean()),3),'Licht',round(float(licht.min()),3))
