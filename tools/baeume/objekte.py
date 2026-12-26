# Strassenobjekte, selbst modelliert: zwei Autos, Laterne, Bank. Laengsachse z (vorn = +z), Fuss y=0, Meter. Ein Material mit Farbpalette.
import numpy as np, io, os, sys
from PIL import Image
from scipy.interpolate import PchipInterpolator
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from glb import glb
OUT=os.path.expanduser('~/drift-berlin/out/objekte')
PAL={'lack':((.80,.80,.80),.28,.15),'glas':((.018,.022,.026),.06,0),'plast':((.022,.022,.023),.65,0),'reifen':((.016,.016,.017),.9,0),'felge':((.50,.51,.52),.35,.8),'licht':((.26,.29,.32),.08,.3),'rot':((.32,.012,.010),.2,0),'schild':((.72,.72,.70),.5,0),'mast':((.16,.17,.17),.5,.5),'holz':((.27,.155,.075),.75,0),'leuchte':((.80,.79,.74),.4,0),'fuge':((.05,.05,.05),.8,0),'chrom':((.6,.6,.6),.2,1.)}
NAM=list(PAL); U=lambda m:((NAM.index(m)+.5)/16,.5)
class Netz:
    def __init__(s): s.t=[]; s.m=[]; s.g=[]
    def tri(s,a,b,c,m,g=0):
        a,b,c=map(lambda v:np.asarray(v,float),(a,b,c))
        if np.linalg.norm(np.cross(b-a,c-a))>1e-8: s.t.append((a,b,c)); s.m.append(m); s.g.append(g)
    def quad(s,a,b,c,d,m,g=0): s.tri(a,b,c,m,g); s.tri(a,c,d,m,g)
    def kasten(s,mi,ma,m,g=1):
        x0,y0,z0=mi;x1,y1,z1=ma; P=lambda i,j,k:(x1 if i else x0,y1 if j else y0,z1 if k else z0)
        for q in [((0,0,1),(1,0,1),(1,1,1),(0,1,1)),((1,0,0),(0,0,0),(0,1,0),(1,1,0)),((1,0,1),(1,0,0),(1,1,0),(1,1,1)),((0,0,0),(0,0,1),(0,1,1),(0,1,0)),((0,1,1),(1,1,1),(1,1,0),(0,1,0)),((0,0,0),(1,0,0),(1,0,1),(0,0,1))]: s.quad(*[P(*c) for c in q],m,g)
    def rohr(s,P,r,n,m,g=2,ende=True):
        P=np.asarray(P,float); T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]; u=np.cross(T[0],[.3,.1,.9]); R=[]
        for p,t,q in zip(P,T,r):
            u=u-t*(u@t); u/=np.linalg.norm(u); w=np.cross(t,u); a=np.arange(n)/n*2*np.pi; R.append(p+(np.cos(a)[:,None]*u+np.sin(a)[:,None]*w)*q)
        for A,B in zip(R,R[1:]):
            for i in range(n): j=(i+1)%n; s.quad(A[i],A[j],B[j],B[i],m,g)
        if ende:
            for i in range(1,n-1): s.tri(R[-1][0],R[-1][i],R[-1][i+1],m,g+50)
    def fertig(s,winkel=38):
        T=np.array(s.t); n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); A=np.linalg.norm(n,axis=1); e=n/A[:,None]; d={}; 
        for i,t in enumerate(T):
            for k in range(3): d.setdefault((tuple(np.round(t[k],4)),s.g[i]),[]).append(i)
        V=[];N=[];UV=[];F=[];ix={}
        for i,t in enumerate(T):
            f=[]
            for k in range(3):
                ke=(tuple(np.round(t[k],4)),s.g[i]); l=[j for j in d[ke] if e[j]@e[i]>np.cos(np.radians(winkel))]; q=sum(n[j] for j in l); q/=np.linalg.norm(q); key=(ke[0],tuple(np.round(q,2)),s.m[i])
                if key not in ix: ix[key]=len(V); V.append(t[k]); N.append(q); UV.append(U(s.m[i]))
                f.append(ix[key])
            F.append(f)
        return np.array(V),np.array(N),np.array(UV),None,np.array(F)
def rad(M,x,z,R,sx,br=.20,n=15):
    y=R; a=np.arange(n)/n*2*np.pi; K=lambda r,xx:np.c_[np.full(n,xx),y+r*np.sin(a),z+r*np.cos(a)]
    xa=x; xi=x-sx*br; ringe=[(K(R*.93,xi),'reifen'),(K(R,xi+sx*.02),'reifen'),(K(R,xa-sx*.025),'reifen'),(K(R*.94,xa),'reifen'),(K(R*.70,xa-sx*.004),'reifen'),(K(R*.665,xa-sx*.006),'felge'),(K(R*.60,xa-sx*.035),'felge')]
    for (A,_),(B,m) in zip(ringe,ringe[1:]):
        for i in range(n):
            j=(i+1)%n; q=(A[i],A[j],B[j],B[i]); M.quad(*(q if sx<0 else q[::-1]),m,3)
    L=ringe[-1][0]; c=np.array([xa-sx*.06,y,z])
    for i in range(n): q=(c,L[i],L[(i+1)%n]); M.tri(*(q if sx<0 else (q[0],q[2],q[1])),'plast',4)
    for k in range(5):
        w=k/5*2*np.pi+.3; d=np.array([0,np.sin(w),np.cos(w)]); p=np.array([0,np.cos(w),-np.sin(w)]); o=np.array([xa-sx*.018,y,z]); q=(o+d*R*.02+p*.035,o+d*R*.02-p*.035,o+d*R*.64-p*.028+[0,0,0],o+d*R*.64+p*.028); M.quad(*(q if sx<0 else q[::-1]),'felge',5)
def auto(sp):
    M=Netz(); f=lambda k:PchipInterpolator(*np.array(sorted(sp[k])).T); top,belt,wb=f('top'),f('belt'),f('wb'); zv,zh=sp['vorn'],sp['hinten']; R=sp['R']; Ra=R+.045
    sb,rf,rr,hb=sp['scheibe'] # Scheibenfuss, Dach vorn, Dach hinten, Heckscheibe unten
    st=set(np.round([p[0] for p in sp['top']],3))|{sb,rf,rr,hb}|set(sp['saeulen'])
    for zc in (zv,zh): 
        st={s for s in st if abs(s-zc)>Ra+.03 or s in(sb,rf,rr,hb)}|{round(zc+Ra*np.sin(w),3) for w in np.radians([-90,-66,-42,-15,15,42,66,90])}|{round(zc-Ra-.005,3),round(zc+Ra+.005,3)}
    Z=sorted(st); zmin,zmax=Z[0],Z[-1]; yb=sp['boden']; S=[]
    for z in Z:
        t,b,w=float(top(z)),float(belt(z)),float(wb(z)); e=min(zmax-z,z-zmin); hub=.16*np.exp(-e/.07); y0=yb+hub*.6
        for zc in (zv,zh):
            if abs(z-zc)<=Ra+1e-6: y0=max(y0,R+np.sqrt(max(Ra**2-(z-zc)**2,0)))
        ge=1. if rr<=z<=rf else (sb-z)/(sb-rf) if rf<z<sb else (z-hb)/(rr-hb) if hb<z<rr else 0.; aus=.022 if any(abs(z-zc)<Ra+.02 for zc in(zv,zh)) else 0
        w2=w+.035+aus*.4; y2=min(b-.02,max(y0+.06,yb+.40)); y1=y0+.55*(y2-y0) if y0>yb+.2 else yb+.13+hub*.3; y1=min(y1,y2-.01)
        dach=sp['dach']; H=t-b
        fl=[(w-.035,b+.22*H),(w-.10,b+.42*H),(w*.80,b+.62*H),(w*.74,b+.70*H),(w*.42,b+.92*H),(0,t)]
        gh=[(w-.045,b+.022),(dach+.045,t-.125),(dach,t-.055),(dach-.055,t-.030),(dach*.5,t-.006),(0,t)]
        P=[(0,y0),(w-.05+aus,y0),(w+.018+aus,y1),(w2,y2),(w,b)]+[((1-ge)*a[0]+ge*c[0],(1-ge)*a[1]+ge*c[1]) for a,c in zip(fl,gh)]
        S.append(np.array([(x,y,z) for x,y in P]))
    s0,s1=sp['seitenglas']; 
    for i in range(len(Z)-1):
        zm=(Z[i]+Z[i+1])/2; A,B=S[i],S[i+1]
        for k in range(10):
            m='lack'
            if k==0: m='plast'
            elif k==1: m='plast' if not any(abs(zm-zc)<Ra for zc in(zv,zh)) or sp['suv'] else 'lack'
            elif k==5 and s0<zm<s1: m='plast' if any(abs(zm-p)<.05 for p in sp['saeulen_mitte']) else 'glas'
            elif k in(8,9) and (rf<zm<sb or hb<zm<rr): m='glas'
            elif k==7 and hb<zm<rr: m='lack'
            if k in(3,4) and zm>sp['licht_v']+(.12 if k==4 else 0): m='licht'
            if k in(2,3) and zm<sp['licht_h'] : m='rot' if k==3 else 'lack'
            for sx in(1,-1):
                q=[A[k],A[k+1],B[k+1],B[k]]; q=[v*[sx,1,1] for v in q]; M.quad(*(q if sx>0 else q[::-1]),m,0 if m in('lack','plast') else 1)
    for e,v in((S[0],-1),(S[-1],1)): # Abschluss vorn/hinten
        for k in range(10):
            c0=e[k]*[0,1,1]; c1=e[k+1]*[0,1,1]; m='plast' if k in((0,1,2) if v>0 else (0,1)) else 'lack'
            for sx in(1,-1):
                q=[c0,e[k]*[sx,1,1],e[k+1]*[sx,1,1],c1]; M.quad(*(q if sx*v>0 else q[::-1]),m,0)
    for zc in(zv,zh):
        for sx in(1,-1): rad(M,sx*(float(wb(zc))+.018),zc,R,sx)
    # Kennzeichen, Spiegel, Griffe, Fugen
    M.kasten((-.26,sp['ks'][0]-.055,zmax-.01),(.26,sp['ks'][0]+.055,zmax+.012),'schild'); M.kasten((-.26,sp['ks'][1]-.055,zmin-.014),(.26,sp['ks'][1]+.055,zmin+.01),'schild')
    M.kasten((-.44,.552,zmax-.02),(.44,.590,zmax+.008),'plast')
    for sx in(1,-1):
        zs=rf+.62*(sb-rf); x=float(wb(zs)); y=float(belt(zs)); a,b=sorted((sx*(x-.03),sx*(x+.14))); M.kasten((a,y+.04,zs-.03),(b,y+.145,zs+.05),'lack' ,6)
        for zf in sp['fugen']:
            i=int(np.argmin(abs(np.array(Z)-zf))); z=zf; pr=[np.array([np.interp(z,Z,[s[k][c] for s in S]) for c in(0,1)]) for k in(2,3,4)]
            for p,q in zip(pr,pr[1:]):
                v=[(sx*(p[0]+.003),p[1],z-.005),(sx*(p[0]+.003),p[1],z+.005),(sx*(q[0]+.003),q[1],z+.005),(sx*(q[0]+.003),q[1],z-.005)]; M.quad(*(v if sx<0 else v[::-1]),'fuge',7)
        for zg in sp['griffe']:
            x=float(wb(zg))+.02; y=float(belt(zg))-.09; a,b=sorted((sx*(x-.02),sx*(x+.022))); M.kasten((a,y-.013,zg-.09),(b,y+.013,zg+.09),'lack',8)
    # Innenraum unsichtbar (dunkles Glas)
    return M.fertig()
kompakt=dict(top=[(2.14,.60),(2.11,.69),(2.02,.78),(1.75,.885),(1.3,.965),(.98,1.02),(.60,1.235),(.25,1.395),(-.4,1.455),(-1.1,1.435),(-1.62,1.365),(-1.80,1.18),(-1.96,1.00),(-2.07,.90),(-2.13,.72)],
 belt=[(2.14,.50),(2.11,.58),(2.0,.69),(1.7,.80),(1.0,.895),(0,.93),(-1.3,.965),(-1.9,.94),(-2.07,.84),(-2.13,.64)],
 wb=[(2.14,.58),(2.11,.67),(2.0,.765),(1.75,.825),(1.3,.85),(.6,.862),(0,.865),(-.9,.865),(-1.5,.845),(-1.95,.79),(-2.07,.74),(-2.13,.66)],
 vorn=1.31,hinten=-1.31,R=.318,boden=.17,scheibe=(.98,.25,-1.62,-1.96),dach=.585,saeulen=[.76,-.17,-.27,-1.02,-1.42],saeulen_mitte=[-.22],seitenglas=(-1.42,.76),licht_v=1.72,licht_h=-1.80,ks=(.46,.60),fugen=[.80,-.22,-1.0],griffe=[-.08,-.86],suv=False)
kombi=dict(top=[(2.36,.60),(2.33,.69),(2.22,.79),(1.95,.89),(1.12,1.02),(.70,1.24),(.32,1.395),(-.35,1.455),(-1.2,1.45),(-2.02,1.38),(-2.16,1.22),(-2.28,1.00),(-2.36,.90),(-2.40,.72)],
 belt=[(2.36,.50),(2.33,.58),(2.22,.69),(1.9,.80),(1.1,.90),(0,.935),(-1.3,.965),(-2.1,.955),(-2.34,.86),(-2.40,.64)],
 wb=[(2.36,.56),(2.33,.66),(2.2,.78),(1.9,.845),(1.4,.872),(.6,.885),(0,.888),(-1.0,.888),(-1.7,.87),(-2.2,.82),(-2.34,.77),(-2.40,.68)],
 vorn=1.42,hinten=-1.44,R=.335,boden=.17,scheibe=(1.12,.32,-2.02,-2.28),dach=.60,saeulen=[.88,-.16,-.26,-1.10,-1.18,-1.92],saeulen_mitte=[-.21,-1.14],seitenglas=(-1.92,.88),licht_v=1.92,licht_h=-2.10,ks=(.46,.62),fugen=[.92,-.21,-1.06],griffe=[-.07,-.92],suv=False)
def laterne():
    M=Netz(); M.rohr([(0,0,0),(0,.9,0)],[.095,.09],10,'mast',ende=True); M.rohr([(0,.9,0),(0,7.2,0)],[.066,.045],10,'mast')
    M.rohr([(0,7.1,0),(0,7.45,.06),(0,7.68,.28),(0,7.76,.62)],[.034,.032,.03,.028],7,'mast')
    P=[(.55,.045),(.75,.12),(1.05,.135),(1.25,.09)]; o=[[(-w,7.72+.012*z,z),(w,7.72+.012*z,z),(w*.7,7.80+.012*z,z),(-w*.7,7.80+.012*z,z)] for z,w in P]
    for a,b in zip(o,o[1:]):
        for k in range(4): j=(k+1)%4; M.quad(a[k],a[j],b[j],b[k],'leuchte' if k==0 else 'mast',9+k)
    M.quad(*o[0][::-1],'mast',20); M.quad(*o[-1],'mast',21); M.kasten((.085,.45,-.04),(.10,.75,.04),'plast'); return M.fertig()
def bank():
    M=Netz()
    for x in(-.75,.75):
        for a,b in(((0,.20),(.42,.17)),((0,-.20),(.42,-.20)),((.42,-.20),(.86,-.31))):
            (y0,z0),(y1,z1)=a,b; h=.022; q=lambda sx:[(x+sx*.03,y0,z0-h),(x+sx*.03,y0,z0+h),(x+sx*.03,y1,z1+h),(x+sx*.03,y1,z1-h)]; A,B=q(-1),q(1); M.quad(*A,'mast',1); M.quad(*B[::-1],'mast',1)
            for k in range(4): j=(k+1)%4; M.quad(A[j],A[k],B[k],B[j],'mast',1)
        M.kasten((x-.03,.395,-.21),(x+.03,.425,.22),'mast')
    for z in(-.16,-.045,.07,.185): M.kasten((-.9,.425,z-.048),(.9,.462,z+.048),'holz')
    for y,z in((.56,-.222),(.68,-.252),(.80,-.282)): M.kasten((-.9,y-.047,z-.004),(.9,y+.047,z+.030),'holz')
    return M.fertig()
N={'auto_kompakt':auto(kompakt),'auto_kombi':auto(kombi),'laterne':laterne(),'bank':bank()}
for k,v in N.items(): print(k,len(v[4]),'Dreiecke',len(v[0]),'Punkte',v[0].min(0).round(2),v[0].max(0).round(2))
def png(f):
    a=np.zeros((8,128,3),np.uint8)
    for i,m in enumerate(NAM): a[:,i*8:i*8+8]=f(*PAL[m])
    o=io.BytesIO(); Image.fromarray(a).save(o,'PNG'); return o.getvalue()
s=lambda c:(np.where(np.array(c)<=.0031308,12.92*np.array(c),1.055*np.array(c)**(1/2.4)-.055)*255+.5).astype(np.uint8)
glb(OUT+'/objekte.glb',N,{"name":"objekte","pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicRoughnessTexture":{"index":1},"metallicFactor":1,"roughnessFactor":1}},[("image/png",png(lambda c,r,m:s(c))),("image/png",png(lambda c,r,m:np.array([255,r*255,m*255]).astype(np.uint8)))]); print(os.path.getsize(OUT+'/objekte.glb'))
