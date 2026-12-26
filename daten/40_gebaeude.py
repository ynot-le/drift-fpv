# LoD2 -> gebaeude.glb, kollision.json, landmarken.json (Spielkoordinaten, Boden y=0)
import json,pickle,struct,sys,os,hashlib,math
sys.path.insert(0,'tools')
from collections import defaultdict,Counter
import numpy as np, shapely
from shapely.geometry import Polygon,LineString,Point,box,MultiPolygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import make_valid,constrained_delaunay_triangles as cdt
from umrechnung import A as RA,B as RB,TX,TZ
OUT='out/karte/';os.makedirs(OUT,exist_ok=True)
STILE=['altbau','platte','glas','stein','band','ziegel','klassik','raster','rathaus','kirche','bogen','dom','parkinn','behrens','kaufhaus','rohbau']
# Modulmasse aus fassaden.json, sonst Vorgabe. achsen = Fensterachsen je Modul
MOD={'altbau':(6.,7.2,2),'platte':(6.,5.6,2),'glas':(6.,7.,4),'stein':(6.,7.,2),'band':(6.,7.,2),'ziegel':(6.,7.2,2),'klassik':(17.6,16.2,4),'raster':(17.4,17.5,6),'rathaus':(16.8,18.,4),'kirche':(12.,14.,2),'bogen':(18.,9.,2),'dom':(15.,44.,2),'parkinn':(15.,14.4,10),'behrens':(29.7,18.,9),'kaufhaus':(24.,16.8,4),'rohbau':(28.8,18.5,4)}
GESCHOSSE={k:2 for k in STILE}|dict(behrens=5,kaufhaus=3,rohbau=5)
if os.path.exists('fassaden.json'):
    for k,v in json.load(open('fassaden.json')).items():
        if k not in MOD or not isinstance(v,dict) or 'breite_m' not in v: continue
        b,h=v['breite_m'],v['hoehe_m'];MOD[k]=(b,h,v.get('achsen') or max(1,round(b/3)));GESCHOSSE[k]=v.get('geschosse') or max(1,round(h/3.4))
    print('Module',MOD,GESCHOSSE)
def zufall(i,n=0): return int(hashlib.md5(f'{i}{n}'.encode()).hexdigest()[:8],16)/2**32
def pz(g):
    if g.is_empty: return []
    if g.geom_type=='Polygon': return [g]
    return [q for x in getattr(g,'geoms',[]) for q in pz(x)]
def gut(p): return p if p.is_valid else make_valid(p)
FEIN=os.path.exists('lod2_fein.pkl')                                                 # Ergebnis von 15_oberflaeche.py: Daecher nach Messung, fehlende Bauten ergaenzt, schon in Spielkoordinaten
obj=pickle.load(open('lod2_fein.pkl' if FEIN else 'lod2.pkl','rb'))
for o in obj:
    if o.get('spiel'): continue
    for k in ('wand','dachfl','boden'):
        for poly in o[k]:
            for r in poly:
                x,z=r[:,0].copy(),r[:,2].copy();r[:,0]=RA*x+RB*z+TX;r[:,2]=-RB*x+RA*z+TZ
EL=defaultdict(list)
for o in obj: EL[o['elter']].append(o)
TURM='DEBE01YYK0000B8a';PARKINN='DEBE01ALcj000001'
# Wahrzeichen mit eigenem Fassadenstil. Die Turmabschluesse und die Saeulenhalle baut src/wahrzeichen.js
MARIEN,RATHAUS,ALTESMUSEUM,ALEXA,NIKOLAI='DEBE01YYK000006X','DEBE01YYK00000wg','DEBE01YYK00000kr','DEBE01YYK00001Xy','DEBE01YYK00001VX'
FEST={MARIEN:'kirche',RATHAUS:'rathaus',ALTESMUSEUM:'klassik',ALEXA:'raster','DEBE01YYK000000D':'dom',NIKOLAI:'kirche','DEBE01YYK00005yc':'klassik','DEBE01YYK00009ft':'klassik','DEBE00YY2bA00020':'klassik','DEBE01YYK00003SW':'band','DEBE01YYK00004Gk':'glas','DEBE01YYK0000Apa':'glas','DEBE01YYK0000BLf':'glas','DEBE01YYK000017e':'klassik',
 # Konzerthaus, Friedrichswerdersche Kirche, Märkisches Museum; Französische, Parochial- und Sophienkirche sowie St. Hedwig sind verputzt, nicht aus Backstein; Rathaus Mitte
 'DEBE01YYK0000ESD':'klassik','DEBE01YYK00001lM':'kirche','DEBE01YYK00000th':'kirche','DEBE01YYK000000j':'klassik','DEBE01YYK0000047':'klassik','DEBE01YYK0000080':'klassik','DEBE01YYK00000AQ':'klassik','DEBE01YYK00002tM':'stein'}
HALLE=(np.array([-919.5,329.7]),np.array([-845.7,283.2]))   # Front des Alten Museums: Wand entfaellt, dahinter die Saeulenhalle
# ---- Merkmale je Gebaeude
INFO={}
def flaeche(o): return sum(Polygon(p[0][:,[0,2]]).area for p in o['boden'])
for e,os_ in EL.items():
    g=min(p[0][:,1].min() for o in os_ for p in (o['boden'] or o['dachfl']))
    haupt=[o for o in os_ if not o['func'].startswith('51009')] or os_
    F=[(flaeche(o),o) for o in haupt];S=sum(f for f,_ in F) or 1
    traufe=lambda o: min([p[0][:,1].min() for p in o['dachfl']] or [g])-g
    H=sum(f*traufe(o) for f,o in F)/S;Hmax=max(o['hoehe'] for o in haupt)
    flach=sum(f for f,o in F if o['dach']=='1000')/S
    U=unary_union([gut(Polygon(p[0][:,[0,2]])).buffer(.03,join_style=2) for o in haupt for p in o['boden']]).buffer(-.03,join_style=2)
    if U.is_empty: U=unary_union([gut(Polygon(p[0][:,[0,2]])) for o in haupt for p in o['dachfl']])
    R=U.minimum_rotated_rectangle
    try: c=np.array(R.exterior.coords);a,b=sorted([np.hypot(*(c[1]-c[0])),np.hypot(*(c[2]-c[1]))])
    except Exception: a=b=1
    m=U.centroid;big=max(F,key=lambda t:t[0])
    INFO[e]=dict(g=g,H=max(H,2.5),Hmax=Hmax,flach=flach,U=U,fl=U.area,B=a,L=b,fuell=U.area/max(a*b,1),x=m.x,z=m.y,func=big[1]['func'][-4:],dach=big[1]['dach'],nur_ueb=all(o['func'].startswith('51009') for o in os_))
PUNKTE=[((-22,-36),'kaufhaus'),((25,52),'behrens'),((112,130),'behrens'),((150,-20),'rohbau'),((-201,24),'glas'),((-162,46),'glas')]   # Kaufhof, Berolina-, Alexanderhaus, Rohbau am Platz, Neubauten am Turm
TURMPLATZ=Point(-175.45,131.35)                                                          # Umbauung des Fernsehturms: Glas unter weissen Faltdaechern
def stil(e,i):
    f,x,z,H,L,B=i['func'],i['x'],i['z'],i['H'],i['L'],i['B'];r=zufall(e);flach=i['flach']>.5;wohn=f in('1010','1110','1120','1130','1100','1022','1210')
    for p,s in PUNKTE:
        if i['U'].distance(Point(p))<.5: return s
    if e in FEST: return FEST[e]
    if i['fl']<150 and i['H']<5.6 and i['flach']>.5 and max(abs(x),abs(z))<818: return 'glas'
    if e=='NEU_HOCHHAUS': return 'raster'                                                # Hochhaus an der Galeria: helles Raster, Fassade nicht belegt
    if i['U'].distance(TURMPLATZ)<90 and H<20: return 'glas'
    if e==PARKINN: return 'band'                                                       # Sockelbau; der Turm bekommt seine eigene Haut
    if f in('3041','3040'): return 'kirche'
    if f in('3034','3016','3030','3032','3035','3090'): return 'klassik' if x<-450 and not(flach and H<9) else 'stein'
    if f in('3010','3012','3036') and not flach and H>12: return 'klassik'
    if x<-780 and z>380 and not wohn and H>13 and r<.42: return 'klassik'                # Unter den Linden, Friedrichswerder
    if -420<x<-190 and 440<z<640: return 'altbau'                   # Nikolaiviertel
    if x>930 and 270<z<510 and H>18: return 'stein'                  # Strausberger Platz / KMA Ost
    ost=x>160 and z>-420 or (x>0 and z>650) or (-700<x<-150 and z>700) or (-330<x<160 and -80<z<420) or (x>60 and z>-750 and i['L']/max(i['B'],1)>3)
    if wohn:
        if H>27: return 'platte'
        if flach and (H>27 or (L/max(B,1)>2.6 and L>30 and i['fuell']>.7 and H>12)): return 'platte'
        if flach and ost and H>12: return 'platte'
        if flach and H>11: return 'altbau' if r<.42 else 'raster' if r<.68 else 'band' if r<.82 else 'stein'
        return 'altbau'
    if flach and L/max(B,1)>3.2 and L>60 and H>18: return 'band'
    if i['Hmax']>48: return 'glas' if r<.65 else 'band'
    if f=='3021' or f=='3020' or f=='3065': return 'band' if flach or H>24 else 'raster' if r<.45 else 'altbau'
    if not flach and H>10 and x<160: return 'altbau' if r<.42 else 'klassik' if r<.56 and x<-250 else 'stein'
    if ost: return 'band' if r<.22 else 'raster' if r<.58 else 'glas' if r<.8 else 'stein'
    return 'stein' if r<.26 else 'raster' if r<.6 else 'band' if r<.7 else 'glas' if r<.88 else 'stein'
# Zielfarben der Wand in sRGB. Gespeichert wird der Faktor zur Grundfarbe des Moduls, geteilt durch 1,25 (der Shader nimmt ihn wieder mal 1,25)
GRUND={'altbau':(206,194,168),'platte':(178,172,160),'stein':(190,180,158),'band':(186,186,180),'raster':(205,197,180),'klassik':(204,193,168)}
ZIEL={'altbau':[(226,214,184),(220,206,172),(214,190,142),(226,212,166),(224,221,211),(222,218,206),(196,193,184),(176,180,164),(214,182,162),(196,150,122),(176,184,190),(150,143,131),(212,198,168),(230,224,206)],
 'platte':[(222,221,214),(196,194,188),(176,174,168),(206,195,170),(220,204,160),(212,180,148),(180,190,198),(230,228,220),(186,178,162)],
 'stein':[(198,184,154),(214,204,182),(172,169,162),(156,140,118),(188,156,134),(206,192,164),(184,176,160)],
 'band':[(222,222,217),(196,196,192),(170,160,146),(204,196,180),(132,134,136),(186,190,194)],
 'raster':[(212,203,184),(198,187,166),(222,216,202),(176,166,150),(168,122,100),(140,138,134),(206,190,160),(226,224,218)],
 'klassik':[(222,213,194),(212,202,182),(226,215,190),(200,192,176)]}
FREI={'glas':[(1,1,1),(.94,.97,1),(.9,.93,.94),(1,.98,.95)],'ziegel':[(1,1,1),(.9,.88,.86),(.97,.92,.85),(.8,.76,.74)],'rathaus':[(.86,1.25,1.25)],'kirche':[(.86,.90,.92),(.80,.82,.82)],'bogen':[(.95,.95,.95)],'dom':[(1.14,1.11,1.06)],'parkinn':[(1,1,1)],'behrens':[(1,1,1)],'kaufhaus':[(1,1,1)],'rohbau':[(1,1,1)]}
licht=lambda c:np.where(np.array(c)/255<=.04045,np.array(c)/255/12.92,((np.array(c)/255+.055)/1.055)**2.4)
TOENE={k:[tuple(licht(c)/licht(GRUND[k])) for c in v] for k,v in ZIEL.items()}|FREI
KERAMIK=[tuple(licht(c)/licht(GRUND['stein'])) for c in((214,204,182),(208,194,166),(220,211,192))]                # helle Baukeramik der Karl-Marx-Allee
EIGEN={ALEXA:tuple(licht((205,140,122))/licht(GRUND['raster'])),'DEBE01YYK00004Gk':(1.15,1.15,1.12),'DEBE01YYK000017e':tuple(licht((222,212,190))/licht(GRUND['klassik'])),'NEU_HOCHHAUS':tuple(licht((218,212,200))/licht(GRUND['raster']))}
def laeufe(U):
    out=[]
    for P in pz(U):
        for nr,R in enumerate([P.exterior]+list(P.interiors)):
            c=np.array(R.coords)[:-1]
            c=c[np.linalg.norm(c-np.roll(c,1,0),axis=1)>.02]
            if len(c)<3: continue
            e=np.roll(c,-1,0);aussen=np.sign(np.sum(c[:,0]*e[:,1]-e[:,0]*c[:,1]))*(-1 if nr else 1)
            d=np.roll(c,-1,0)-c;l=np.linalg.norm(d,axis=1);w=np.arctan2(d[:,1],d[:,0]);kv=((w-np.roll(w,1)+np.pi)%(2*np.pi)-np.pi)*aussen;kn=np.abs(kv);k=kn>np.radians(28)
            st=int(np.argmax(k)) if k.any() else 0;idx=(np.arange(len(c))+st)%len(c);grp=[]
            for q in idx:
                if k[q] or not grp: grp.append([])
                grp[-1].append(q)
            for G in grp:
                s=0;q0,q1=G[0],(G[-1]+1)%len(c);erker=len(grp)>2 and (max(kn[q0],kn[q1])<np.radians(66) or max(kv[q0],kv[q1])<-1)   # Erkerfacette oder Nische zwischen Pfeilern
                mi=(c[q0]+c[q1])/2;rid=f'{c[q0][0]:.1f}_{c[q0][1]:.1f}'                  # ein Lauf hat ein Erdgeschoss, auch wenn die Wand aus Stuecken besteht
                for q in G: out.append((c[q],d[q]/l[q],l[q],s,l[G].sum(),erker,mi,rid));s+=l[q]
    return out
for e,i in INFO.items():
    i['stil']=stil(e,i);t=KERAMIK if i['x']>930 and 270<i['z']<510 and i['H']>18 else TOENE[i['stil']];c=np.array(EIGEN.get(e) or t[int(zufall(e,1)*len(t))])*(.92+.12*zufall(e,2));i['farbe']=np.append((c.clip(0,1.25)/1.25*255).round(),255).astype(np.uint8)
    # Geschosse auf Traufhoehe einpassen
    gh=MOD[i['stil']][1]/GESCHOSSE[i['stil']];n=max(1,round(i['H']/gh));s=n*gh/i['H'];i['vs']=s if .75<s<1.35 else 1.
    m=max(abs(i['U'].bounds[0]),abs(i['U'].bounds[1]),abs(i['U'].bounds[2]),abs(i['U'].bounds[3]));i['zone']=0 if m<=409 else 1 if m<=818 else 2
    # Umriss in Laeufe zwischen scharfen Ecken zerlegen, fuer durchlaufende Fensterachsen
    i['lauf']=laeufe(i['U'])
# Ueberdachungen uebernehmen Stil und Farbe des Nachbarhauses
ids=[e for e,i in INFO.items() if not i['nur_ueb']];tu=STRtree([INFO[e]['U'] for e in ids])
for e,i in INFO.items():
    if i['nur_ueb']:
        q=tu.query(i['U'],predicate='dwithin',distance=.6)
        if len(q): j=INFO[ids[max(q,key=lambda k:INFO[ids[k]]['H'])]];i['stil'],i['farbe']=j['stil'],j['farbe']
        else: i['stil']='stein'
        i['vs']=1.
print('Gebaeude',len(INFO),Counter(i['stil'] for i in INFO.values()),'Zonen',Counter(i['zone'] for i in INFO.values()))
# Bahnhofshallen ueber dem Viadukt: an den Gleisen offen und innen durchfliegbar. Das Viaduktstueck auf der Museumsinsel steht auch in LoD2 -> doppelt, weg
GL=[LineString(p) for p in json.load(open('out/karte/gleise.json'))['bahn']];GLT=STRtree(GL);HALLEN={};DOPPELT=set();YG,LICHT=8.1,6.6
for e,i in INFO.items():
    g_=[GL[k] for k in GLT.query(i['U'],predicate='intersects')]
    if sum(l.intersection(i['U']).length for l in g_)<20 or i['Hmax']<9: continue
    if i['Hmax']<11 or e=='DEBE01YYK00004lV': DOPPELT.add(e)                             # Hackescher Markt: zweites Dach ueber der ganzen Viaduktbreite, im Luftbild nicht vorhanden
    else: HALLEN[e]=g_
HACKESCHER=next((e for e in HALLEN if math.hypot(INFO[e]['x']+657,INFO[e]['z']+76)<60),None)                                                      # Backsteinbau, keine Glashalle
print('Bahnhofshallen',[(e,round(INFO[e]['x']),round(INFO[e]['z']),round(INFO[e]['Hmax'])) for e in HALLEN],'doppeltes Viadukt',DOPPELT)
gleisraum=lambda e,w: unary_union([l.buffer(w,cap_style=2) for l in HALLEN[e]]).buffer(4).buffer(-4)      # Gleise samt Bahnsteigen dazwischen
AUF={e:gleisraum(e,2.3) for e in HALLEN}
# Bahnsteigdaecher vor den Hallen: flaches Dach auf Stuetzen statt Kasten quer ueber den Gleisen
BAHNDACH={e for e,i in INFO.items() if i['nur_ueb'] and i['Hmax']>9 and any(i['U'].distance(INFO[h]['U'])<2 for h in HALLEN)}
for e in BAHNDACH: INFO[e]['stil']='glas';INFO[e]['farbe']=np.array([204,204,200,255],np.uint8)
print('Bahnsteigdaecher',BAHNDACH)
# Prachtbauten haben Sockel und Gesims: das Modul wird als Ganzes auf die Traufhoehe gestreckt, nicht in Geschosse zerlegt
GANZ=('klassik','rathaus','kirche','dom')
def groesse(st,H):
    if st not in GANZ: return 1.
    h=MOD[st][1];n=max(1,round(H/(h*(1.5 if st=='klassik' else 1.2))));return min(1.9,max(.6,H/(n*h)))
# ---- Teile, die src/wahrzeichen.js neu aufsetzt: Rathausturm flach abschliessen, Helm der Marienkirche weglassen
for o in obj:
    if o['elter'] not in(MARIEN,RATHAUS,ALTESMUSEUM,NIKOLAI) or not o['dachfl']: continue
    if o['elter']==NIKOLAI:
        g=INFO[NIKOLAI]['g'];y=np.concatenate([p[0][:,1] for p in o['dachfl']])-g
        if y.max()>50:
            for p in o['dachfl']+o['wand']:
                for r in p: r[:,1]=np.where(r[:,1]-g>y.min()-.5,g+46.5,r[:,1])
        continue
    if o['elter']==ALTESMUSEUM:                                                          # der Kubus ueber der Rotunde steht in LoD2 als Zeltdach
        for p in o['dachfl']+o['wand']:
            for r in p: r[:,1]=np.minimum(r[:,1],INFO[ALTESMUSEUM]['g']+24.5)
        continue
    y=np.concatenate([p[0][:,1] for p in o['dachfl']])-INFO[o['elter']]['g']
    if o['elter']==RATHAUS and y.max()>80:
        for p in o['dachfl']:
            for r in p: r[:,1]=np.minimum(r[:,1],INFO[RATHAUS]['g']+y.min())
    if o['elter']==MARIEN and y.max()>70: o['dachfl']=[]
# ---- Waende
W=[]
for o in obj:
    e=o['elter'];i=INFO[e]
    if e==TURM or not o['dachfl']: continue
    if e in DOPPELT: o['weg']=True;continue
    ueb=o['func'].startswith('51009');A=flaeche(o)
    top=min(p[0][:,1].min() for p in o['dachfl'])
    o['weg']=False
    if i['zone']>0 and ((ueb and (A<25 or o['hoehe']<4.5)) or (A<14 and o['hoehe']<4)): o['weg']=True;continue
    o['falt']=ueb and i['U'].distance(TURMPLATZ)<90                                     # Faltdaecher am Fernsehturm: duenne weisse Platten entlang der Neigung
    o['halle']=ueb and A>600 and top-i['g']>6 and not o['falt']      # Bahnhofshalle: geschlossene Glaswaende
    o['schwebt']=ueb and (top-i['g']>2.6 or o['falt']) and not o['halle']
    o['uk']=top-.24 if top-i['g']<=8 and e not in BAHNDACH else top-.6 if e in BAHNDACH else i['g']+4.2               # hohe Teile sind auskragende Obergeschosse/Erker
    lo=laeufe(unary_union([gut(Polygon(p[0][:,[0,2]])) for p in o['boden']])) if o['boden'] else []
    for poly in o['wand']:
        r=poly[0];n=np.cross(np.roll(r,-1,0)-r,np.roll(r,-2,0)-r).sum(0)
        n=sum((np.cross(r[k],r[(k+1)%len(r)]) for k in range(len(r))),np.zeros(3));h=np.hypot(n[0],n[2])
        if h<1e-6: continue
        n=np.array([n[0],n[2]])/h;d=np.array([-n[1],n[0]]);q=r[:,[0,2]];s=q@d;a=q[s.argmin()];L=np.ptp(s)
        if L<.05: continue
        P=gut(Polygon(np.column_stack([s-s.min(),r[:,1]])) if len(r)>3 or True else None)
        for hole in poly[1:]: P=P.difference(gut(Polygon(np.column_stack([hole[:,[0,2]]@d-s.min(),hole[:,1]]))))
        if e==ALTESMUSEUM and L>20 and LineString(HALLE).distance(Point(a+d*L/2))<1.5: continue
        if o['falt']: P=P.difference(shapely.transform(P,lambda c:c-[0,.45]).buffer(1e-4))
        elif o['schwebt']: P=P.intersection(box(-1,o['uk'],L+1,1e4))
        if e in HALLEN:                                                                   # Stirnseite der Halle: Oeffnung ueber alle Gleise und Bahnsteige
            m_=Point(a+d*L/2);l_=min(HALLEN[e],key=m_.distance);t_=l_.project(m_);u_,v_=[np.array(l_.interpolate(t).coords[0]) for t in(max(0,t_-2),min(l_.length,t_+2))]
            if abs((v_-u_)@d)<.7*np.hypot(*(v_-u_)):
                q_=LineString([a,a+d*L]).intersection(AUF[e])
                for q in getattr(q_,'geoms',[q_]):
                    if q.length>.05: X=[(np.array(c)-a)@d for c in q.coords];P=P.difference(box(min(X)-.02,i['g']+YG,max(X)+.02,i['g']+YG+LICHT))
        if P.is_empty: continue
        W.append([e,a,d,n,L,P,'parkinn' if e==PARKINN and o['hoehe']>100 else 'falt' if o['falt'] else 'vordach' if o['schwebt'] and top-i['g']<=8 and e not in BAHNDACH else 'bogen' if e==HACKESCHER else 'halle' if o['halle'] else 'glas' if (o['hoehe']>2.2*i['H'] and o['hoehe']>50 and i['func'][0]!='3') else None,lo,o['hoehe']>100,o['hoehe'] if o['hoehe']>1.6*i['H'] else i['H'],id(o)])
# Orientierung pruefen: Normalen muessen nach aussen zeigen
t=0;k=0
for e,a,d,n,L,P,*_ in W[::50]:
    m=a+d*L/2;u=INFO[e]['U'];i1=u.contains(Point(m+n*.2));i2=u.contains(Point(m-n*.2));t+=(i2 and not i1);k+=(i1 and not i2)
print('Waende',len(W),'Normale aussen/innen',t,k)
if k>t: 
    for w in W: w[3]=-w[3]
seg=WS=[LineString([w[1],w[1]+w[2]*w[4]]) for w in W];tr=WT=STRtree(seg)
paare=tr.query(seg,predicate='dwithin',distance=.28);nb=defaultdict(list)
for a,b in paare.T:
    # Zwei Seiten desselben duennen Bauteils sind keine Innenwand, sonst klafft dort ein Schlitz (Dom, Tuerme)
    if a!=b and W[a][3]@W[b][3]<-.995 and not(W[a][10]==W[b][10] and (W[b][1]-W[a][1])@W[a][3]<-.015): nb[a].append(b)
zwilling=defaultdict(list);rang=lambda k:(W[k][6]=='halle',bool(INFO[W[k][0]]['nur_ueb']),k)   # Ueberbauungen geben nach: sonst springen ueber einem Durchgang die Fensterachsen
for a,b in paare.T:
    if a!=b and W[a][3]@W[b][3]>.9995 and abs((W[b][1]-W[a][1])@W[a][3])<.04 and rang(b)<rang(a): zwilling[a].append(b)
SELTEN=('rathaus','kirche','dom','parkinn','bogen')
OBEN={'dom':(.406,.72,.4),'kirche':(.16,.995,.5)}                                         # Ausschnitt des Moduls (v von, v bis) ueber dem ersten Modul, kleinste Hoehe als Anteil davon
FL=defaultdict(list)   # (kachel, mesh) -> Liste (pos, nor, uv, farbe)
def kachel(i,e=None,t=False):
    if e==PARKINN and not isinstance(t,str) and t: return 'landmarke_parkinn'
    gross=f"g{int(i['x']>0)}_{min(2,max(0,math.floor((i['z']+760)/670)))}"                                     # sechs grosse Kacheln (1640 x 670 m) sparen Zeichenaufrufe
    if t in('glas','band','raster'): return gross
    kx,kz=math.floor(i['x']/410),math.floor(i['z']/410)
    if i['zone']==1 and kx in(-1,0) and kz in(-1,0):   # ragt ueber nah.jpg hinaus -> naechste Aussenkachel
        if abs(i['x'])>abs(i['z']): kx=1 if i['x']>0 else -2
        else: kz=1 if i['z']>0 else -2
    if i['zone']==2: return gross
    return f'{kx}_{kz}'
def dreiecke(P):
    out=[]
    for q in pz(P):
        if q.area<1e-3: continue
        try: T=cdt(q)
        except Exception: continue
        for t in T.geoms: out.append(np.array(t.exterior.coords)[:3])
    return out
# Erdgeschoss: Alphawert der Eckenfarbe. 255 = Modul laeuft durch, 190 = fensterlose Wand, 128 = Hauseingaenge, 26 = Laeden
BR_=json.load(open('berlin.json'));STR=[LineString(p) for p,h,b,*_ in BR_['roads'] if b>=2 and len(p)>1];STB=[b for p,h,b,*_ in BR_['roads'] if b>=2 and len(p)>1];STT=STRtree(STR)
PLATZ=STRtree([gut(Polygon(p)) for p in BR_['plaza'] if len(p)>3]);egs=Counter();EGM={}
def erdgeschoss(e,i,m,n,st,rid):
    # 60 = grosse Schaufenster ohne Schrift (Warenhaus, Foyer, Gastronomie), 26 = kleine Laeden mit Schild, 128 = Haustueren, 255 = Modul laeuft durch
    if st in('behrens','kaufhaus') or e==PARKINN: return 60
    if st not in('altbau','platte','glas','stein','band','ziegel','raster') or (i['H']<6 and i['fl']>150) or i['H']<2.4: return 255
    if i['nur_ueb']: return 255
    if i['fl']<150 and i['H']<5.6 and st=='glas': return 60 if len(PLATZ.query(Point(m+n*3),predicate='intersects')) else 190
    if (e,rid) in EGM: return EGM[e,rid]
    q=Point(m);k=STT.nearest(q);dist=STR[k].distance(q);c=np.array(STR[k].interpolate(STR[k].project(q)).coords[0])-m;vorn=dist<34 and c@n>.55*dist
    mitte=math.hypot(m[0]+120,m[1]-60)<1000;amplatz=len(PLATZ.query(Point(m+n*4),predicate='intersects'))>0
    p=(.30+.30*(STB[k]==3)+.12*mitte if vorn else .45*amplatz)*dict(altbau=1.15,platte=.35,stein=1.,band=1.1,glas=1.2,raster=1.1,ziegel=.8)[st]
    modern=st in('band','glas','raster') or (st=='stein' and zufall(e,7)<.4);r=zufall(e,5)
    EGM[e,rid]=w=(60 if modern or (amplatz and zufall(e,8)<.5) else 26) if r<p else 255 if modern else 128 if vorn or (i['func'] in('1010','1110','1120','1130','1100','1022') and zufall(e,6)<.55) else 255
    return w
weg=innen=0;stat=Counter()
alle_=[e for e,i in INFO.items() if not i['nur_ueb']];tn=STRtree([INFO[e]['U'] for e in alle_]);ids_nah=lambda p:[alle_[k] for k in tn.query(p.buffer(.6))]
for j,(e,a,d,n,L,P,turm,lo,hoch,hw,_) in enumerate(W):
    i=INFO[e];fremd=False;A0=P.area
    if nb[j]:
        cut=[]
        for b in nb[j]:
            eb,ab,db,nb_,Lb,Pb,*_=W[b];s0=(ab-a)@d;sg=d@db   # ~ -1
            gb=INFO[eb]['g'];Q=shapely.transform(Pb,lambda c:np.column_stack([s0+sg*c[:,0],np.where(c[:,1]<gb+.3,min(gb,i['g'])-1,c[:,1]-gb+i['g'])]))   # Nachbar in eigener Absenkung
            if not Q.is_valid: Q=make_valid(Q)
            if eb!=e and Q.intersects(P) and Q.bounds[3]-i['g']>.5*(P.bounds[3]-i['g']): fremd=True
            cut.append(Q.buffer(-.02,join_style=2))                                        # 2 cm Ueberlappung, sonst sieht man aus der Naehe durch einen Schlitz
        try: P=P.difference(unary_union(cut))
        except Exception: P=P.buffer(0).difference(unary_union(cut).buffer(0))
    if zwilling[j]:
        cut=[]
        for b in zwilling[j]:
            eb,ab,db,nb_,Lb,Pb,*_=W[b];s0=(ab-a)@d;sg=d@db;gb=INFO[eb]['g'];Q=shapely.transform(Pb,lambda c:np.column_stack([s0+sg*c[:,0],np.where(c[:,1]<gb+.3,min(gb,i['g'])-1,c[:,1]-gb+i['g'])]))
            cut.append((Q if Q.is_valid else make_valid(Q)).buffer(-.02,join_style=2))
        P=P.buffer(0).difference(unary_union(cut).buffer(0))
    if P.is_empty: weg+=1;continue
    if fremd or len(nb[j]) or zwilling[j]: P=P.buffer(-.07,join_style=2).buffer(.07,join_style=2)                 # schmale Reste weg
    P=P.simplify(.04 if i['zone']<2 else .1)
    if P.is_empty or P.area<(.25,.5,1.5)[i['zone']]: weg+=1;continue
    innen+=A0-P.area
    halle=turm=='halle';vd_=turm in('vordach','falt');st='glas' if halle else 'band' if vd_ else turm or i['stil'];bw,bh,ax=MOD[st];gr=2. if halle else groesse(st,hw);bw*=gr;bh*=gr;achse=bw/ax
    # Lage im Umriss
    m=a+d*L/2;best=None
    for LF in (i['lauf'],lo):
        for c,dd,l,s0,LR,erk,mi,rid in LF:
            v=m-c;q=abs(v[0]*dd[1]-v[1]*dd[0])
            if q<.35 and abs(dd@d)>.98 and -.3<v@dd<l+.3 and (best is None or q<best[0]): best=(q,c,dd,s0,LR,erk,mi,rid)
        if best: break
    if best: _,c,dd,s0,LR,erk,mi,rid=best;u0=s0+(a-c)@dd;us=dd@d
    else: u0,us,LR,erk,mi,rid=0,1,L,False,m,str(j)
    erk=erk and 1.05<=LR<achse*.75 and P.bounds[3]-P.bounds[1]>6                         # Erkerfacette oder Nische zwischen Pfeilern: eine gestauchte Fensterachse statt blinder Wand
    na=1 if erk else round(LR/achse);brand=fremd and P.bounds[1]>i['g']+3 and best is not None and L>4 and (i['Hmax']<32 or P.bounds[3]-P.bounds[1]<6)
    # Prachtbauten: schmale Wandstuecke zeigen den Pfeiler des Moduls (er liegt bei u=0), damit Gesimse und Fugen durchlaufen
    ganz=st in GANZ and not brand;pfeiler=ganz and LR<achse*.62;na=max(na,1) if ganz else na
    blind=brand or (not ganz and not erk and (LR<achse*.75 or (P.bounds[3]-P.bounds[1])<1.5))
    k=na*achse/LR if na>0 else 1
    if e==ALEXA and P.bounds[1]-i['g']<40: blind=True
    blind|=vd_
    # Wandstuecke unter der Oberkante des ersten Fensters (Anbauten, Mauern vor dem Haus) zeigten abgeschnittene Fenster, sie sind jetzt fensterlos
    fo=dict(klassik=4.8,rathaus=4.8,kirche=6.).get(st) or (.84*bh/GESCHOSSE[st]/i['vs'] if st in('altbau','platte','stein','band','ziegel','raster') else 0)
    if fo and not turm and not blind and P.bounds[1]<i['g']+.7 and P.bounds[3]-i['g']<fo: blind=True;stat['niedrig']+=1
    f_=i['farbe'].copy();f_[3]=(215 if e==ALEXA else 190) if blind else 255 if halle or P.bounds[1]>i['g']+.7 or P.bounds[3]<i['g']+(2.4 if i['fl']<150 and st=='glas' else 4.5) or LR<2.4 else erdgeschoss(e,i,mi,n,st,rid);egs[int(f_[3])]+=1
    if turm: f_[:3]=255 if turm=='falt' else (96,99,104) if vd_ else 204                                                                  # eigene Haut, nicht die Farbe des Hauses
    gh=bh/GESCHOSSE[st]/(1. if st in GANZ else i['vs']);lagen=[(P,0.,0)]
    if st in('glas','parkinn','band','raster','platte') and not blind and not halle and P.bounds[3]-i['g']>(24 if st=='parkinn' else 60 if i['zone']==2 else 30 if st=='glas' else 45):
        k0,k1=int((P.bounds[1]-i['g'])/gh+.02),math.ceil((P.bounds[3]-i['g'])/gh-.02);x0_,_,x1_,_=P.bounds;lagen=[]
        for q in range(k0,k1):
            z0_,z1_=i['g']+q*gh,i['g']+(q+1)*gh;Q=P.intersection(box(x0_-1,z0_ if q>k0 else -1e3,x1_+1,z1_ if q<k1-1 else 1e4))
            if not Q.is_empty: lagen.append((Q,int(zufall(e,100+q)*ax)/ax if q else 0.,0 if q==0 else (int(zufall(e,300+q)*GESCHOSSE[st])-q%GESCHOSSE[st])*(bh/GESCHOSSE[st]),q))
    # Prachtbauten ueber der Traufe (Attika, Staffelgeschoss): das Modul finge dort wieder mit dem Sockelgeschoss an. Stattdessen die beiden Obergeschosse,
    # bei wenig Hoehe nur das oberste, unter einer Fensterhoehe glatte Wand
    if st=='klassik' and not blind and P.bounds[3]-i['g']>bh*1.01:
        x0_,_,x1_,_=P.bounds;oben=P.bounds[3]-i['g'];y_=max(bh,P.bounds[1]-i['g']);lagen=[(P.intersection(box(x0_-1,-1e3,x1_+1,i['g']+bh)),0.,0)] if P.bounds[1]<i['g']+bh-.02 else []
        rest=oben-y_;v_=1/3 if rest>.47*bh else 2/3;n_=max(1,round(rest/(bh*2/3)));h_=rest/n_;fk=(1-v_)*bh/h_          # leicht gestreckt, damit das Gesims immer oben abschliesst
        for q in range(n_):
            a_=190 if rest<.23*bh else 255;lagen.append((P.intersection(box(x0_-1,i['g']+y_,x1_+1,i['g']+y_+h_+.01*(q==n_-1))),0.,0. if a_==190 else (v_+math.ceil(y_/bh))*bh-y_*fk,1,a_,1. if a_==190 else fk));y_+=h_;stat['traufe']+=1
    # Ebenso Kirchen und Dom: weiter oben ohne den Feldsteinsockel des Moduls, am Dom das Geschoss mit den Rundbogenfenstern bis zum Gesims.
    # Alle Waende eines Turms teilen sich die Einteilung ab der Moduloberkante, damit sie an den Ecken zusammenpasst. Zu niedrige Stuecke sind glattes Mauerwerk
    if st in OBEN and not blind and P.bounds[3]-i['g']>bh*1.01:
        va,vb,kl=OBEN[st];x0_,p0_,x1_,oben=P.bounds;p0_-=i['g'];rest=oben-i['g']-bh;voll=(vb-va)*bh;n_=max(1,round(rest/voll));h_=rest/n_;a_=190 if h_<kl*voll else 255;fk=voll/h_;sockel=p0_<.9*bh
        lagen=[(P.intersection(box(x0_-1,-1e3,x1_+1,i['g']+bh)),0.,0)] if sockel else []
        for q in range(n_):
            y_=bh+q*h_;Q=P.intersection(box(x0_-1,i['g']+y_ if q or sockel else -1e3,x1_+1,i['g']+y_+h_+.01*(q==n_-1)))
            if not Q.is_empty: lagen.append((Q,0.,0. if a_==190 else (va+math.ceil(y_/bh))*bh-y_*fk,1,a_,1. if a_==190 else fk))
        stat['turm']+=1
    for Q_,du,*dv in lagen:
     glatt=blind or (len(dv)>2 and dv[2]==190);fk=dv[3] if len(dv)>3 else 1.;q_=dv[1] if len(dv)>1 else 0;dv=dv[0];f=f_ if q_==0 else np.append(f_[:3],f_[3] if blind else 190 if glatt else 255).astype(np.uint8)
     for t in dreiecke(Q_):
        s,y=t[:,0],t[:,1]-i['g'];y=np.where(y<.3,0,y)
        pos=np.column_stack([a[0]+d[0]*s,y,a[1]+d[1]*s])
        u=s/bw if glatt else (u0+us*s-LR/2)/bw if pfeiler else (u0+us*s)*k/bw                 # fensterlose Waende in wahren Metern, der Shader malt Putz oder Ziegel
        u=u+du;N=np.array([n[0],0,n[1]])
        if np.cross(pos[1]-pos[0],pos[2]-pos[0])@N<0: pos,u,y=pos[::-1],u[::-1],y[::-1]
        FL['alle' if st in SELTEN else 'west' if st=='klassik' and i['x']<-700 else 'ost' if st=='klassik' else kachel(i,e,True if hoch else st),'wand_'+st].append((pos,np.tile(N,(3,1)),np.column_stack([u,(y*(1. if blind or st in GANZ else i['vs'])*fk+dv)/bh]),f))
        stat[i['zone']]+=1
print('Erdgeschosse',dict(egs));print('Innenwaende ganz entfernt',weg,'Flaeche entfernt',round(innen),'m2; Wanddreiecke',dict(stat))
# ---- Vordaecher und Wartehallen bekommen Stuetzen, sonst schweben sie
nst=0
for o in obj:
    if not o.get('schwebt') or o.get('weg'): continue
    e=o['elter'];i=INFO[e];G=unary_union([gut(Polygon(p[0][:,[0,2]])).buffer(.02) for p in o['dachfl']])
    if (i['zone']>1 and e not in BAHNDACH) or G.is_empty or not 6<G.area<900: continue
    innen_=G.buffer(-.45,join_style=2);hoch=o['uk']-i['g'];hoch0=hoch
    for q in pz(innen_):
        R=q.exterior;n=max(4,round(R.length/7));ecken=[Point(c) for c in q.simplify(.6).exterior.coords[:-1]][:24]
        for p in ecken if len(ecken)<=n+4 else [R.interpolate(k/n,normalized=True) for k in range(n)]:
            if any(INFO[x]['U'].distance(p)<.5 for x in ids_nah(p) if e not in BAHNDACH or x in HALLEN) or len(GLT.query(p,predicate='dwithin',distance=1.9)): continue
            if o['falt']:
                r_=min(o['dachfl'],key=lambda q:Polygon(q[0][:,[0,2]]).distance(p))[0];c_=np.linalg.lstsq(np.column_stack([r_[:,0]-p.x,r_[:,2]-p.y,np.ones(len(r_))]),r_[:,1],rcond=None)[0];hoch=c_[2]-i['g']-.4
                if hoch<2: continue
            for (dx,dz),(nx,nz) in zip([(-1,1),(1,1),(1,-1),(-1,-1)],[(0,1),(1,0),(0,-1),(-1,0)]):
                a_=(p.x+dx*.11,p.y+dz*.11);b_=(p.x+(dx if nx==0 else dx)*.11,p.y+dz*.11);t_=(nz,-nx);b_=(a_[0]+t_[0]*.22,a_[1]+t_[1]*.22)
                V=np.array([[a_[0],0,a_[1]],[b_[0],0,b_[1]],[b_[0],hoch,b_[1]],[a_[0],hoch,a_[1]]])
                for tri in ((0,1,2),(0,2,3)):
                    pos=V[list(tri)];N=np.array([nx,0,nz],float)
                    if np.cross(pos[1]-pos[0],pos[2]-pos[0])@N<0: pos=pos[::-1]
                    FL[kachel(i,e,'band'),'wand_band'].append((pos,np.tile(N,(3,1)),np.zeros((3,2)),np.array([110,112,114,190],np.uint8)))
            nst+=1
print('Stuetzen unter Vordaechern',nst)
# ---- Daecher
weiss=np.array([255]*4,np.uint8);ds=Counter()
def dach(i,e,pos,N):
    pos=np.array(pos,float)
    if np.cross(pos[1]-pos[0],pos[2]-pos[0])@N<0: pos=pos[::-1]
    FL[kachel(i,e,pos[:,1].min()>100),'dach'].append((pos,np.tile(N,(3,1)),pos[:,[0,2]],weiss));ds[i['zone']]+=1
KO=[]
def ohne_loch(q):
    if not q.interiors: return [q]
    h=max(q.interiors,key=lambda r:Polygon(r).area).centroid.x;a,b,c,d=q.bounds
    return [r for t in (box(a-1,b-1,h,d+1),box(h,b-1,c+1,d+1)) for k in pz(q.intersection(t)) for r in ohne_loch(k)]
def koll(P,u,o):
    for q in [r for k in pz(P.simplify(.25)) for r in ohne_loch(k)]:
        if q.area<1.5 or o-u<.3: continue
        KO.append([[[round(float(x),1),round(float(z),1)] for x,z in list(q.exterior.coords)[:-1]],round(float(u),1),round(float(o),1)])
def halle_koll(i,GR,tr,schraeg,auf):
    # Unterbau bis zur Fahrbahn, Seitenwaende und Dachhaut; der Raum dazwischen bleibt frei
    koll(GR,0,min(tr,YG));ring=i['U'].difference(i['U'].buffer(-.6,join_style=2)).intersection(GR)
    teil=[r.intersection(h) for r in pz(ring) for h in (box(-1e4,-1e4,i['x'],i['z']),box(i['x'],-1e4,1e4,i['z']),box(-1e4,i['z'],i['x'],1e4),box(i['x'],i['z'],1e4,1e4))]
    for r in teil:
        if tr>YG: koll(r.difference(auf),YG,tr)
        if tr>YG+LICHT: koll(r.intersection(auf),YG+LICHT,tr)
    if tr>YG+1: koll(GR,tr-.5,tr)
    for P,r,hy in schraeg:
        y0,y1=r[:,1].min(),r[:,1].max();n=max(1,math.ceil((y1-y0)/1.2));x0,z0,x1,z1=P.bounds;g0=hy(0,0);gx=hy(1,0)-g0;gz=hy(0,1)-g0;gl_=math.hypot(gx,gz)
        if gl_<1e-3: koll(P,max(YG,y0-.5),y0+.1);continue
        ux,uz=gx/gl_,gz/gl_;m0=-uz*(x0+x1)/2+ux*(z0+z1)/2
        for b in range(n):
            sa,sb=[(y0+(y1-y0)*q/n-g0)/gl_ for q in(b,b+1)];S=Polygon([(ux*s-uz*(m0+v),uz*s+ux*(m0+v)) for s,v in((sa,-200),(sb,-200),(sb,200),(sa,200))]);y=y0+(y1-y0)*(b+.5)/n
            if y>YG+1: koll(P.intersection(S),max(YG,y-.9),y+.3)
for e,os_ in EL.items():
    if e==TURM: continue
    i=INFO[e];flach=defaultdict(list)
    for o in os_:
        if not o['dachfl'] or o['weg']: continue
        tr=1e9;schraeg=[]
        for P,u,h in o.get('koll') or []: koll(P,u,h)
        for poly in o['dachfl']:
            r=poly[0].copy();r[:,1]-=i['g'];P=gut(Polygon(r[:,[0,2]],[h[:,[0,2]] for h in poly[1:]]))
            if P.area<.15: continue
            # Ebene
            c=r.mean(0);_,_,vt=np.linalg.svd(r-c);N=vt[2]*(1 if vt[2][1]>0 else -1)
            if N[1]<.02: continue
            hy=lambda x,z,c=c,N=N:c[1]-(N[0]*(x-c[0])+N[2]*(z-c[2]))/N[1]
            for t in dreiecke(P if len(poly)==1 else P):
                dach(i,e,np.column_stack([t[:,0],[min(max(hy(x,z),r[:,1].min()),r[:,1].max()) for x,z in t],t[:,1]]),N)
            if o['schwebt'] :
                for t in dreiecke(P): dach(i,e,np.column_stack([t[:,0],[hy(x,z)-.45 for x,z in t] if o['falt'] else np.full(3,o['uk']-i['g']),t[:,1]]),np.array([0,-1.,0]))
            if np.ptp(r[:,1])<.15 and o['dach']=='1000': flach[round(r[:,1].mean(),1)].append(P)
            tr=min(tr,r[:,1].min());schraeg.append((P,r,hy))
        if tr>1e8 or o.get('koll'): continue
        GR=unary_union([s[0].buffer(.02) for s in schraeg])
        if o['falt']:
            for P,r,hy in schraeg:
                y0,y1=r[:,1].min(),r[:,1].max();n=max(1,math.ceil((y1-y0)/1.2));x0,z0,x1,z1=P.bounds
                for b in range(n):
                    ya,yb=y0+(y1-y0)*b/n,y0+(y1-y0)*(b+1)/n;T_=[Polygon(t) for t in dreiecke(P.segmentize(1.5))];q=unary_union([t for t in T_ if ya-1e-6<=hy(t.centroid.x,t.centroid.y)<=yb+1e-6]) if n>1 else P
                    koll(q,(ya+yb)/2-1.,(ya+yb)/2+.2)
            continue
        if o['schwebt']:
            koll(GR,o['uk']-i['g'],tr)
            if max(r[:,1].max() for _,r,_ in schraeg)-tr<.6: continue
        elif e in HALLEN: halle_koll(i,GR,tr,schraeg,gleisraum(e,1.7));continue
        else: koll(GR,0,tr)
        for P,r,hy in schraeg:
            y0,y1=r[:,1].min(),r[:,1].max()
            if y1-tr<.6: continue
            if i['zone']==2 or y1-y0<1.5:
                koll(P,tr,tr+(y0+y1)/2-tr if y1-y0<1.5 else y0+(y1-y0)*.6);continue
            n=max(2,math.ceil((y1-y0)/2.2));x0,z0,x1,z1=P.bounds
            # Gefaelle-Streifen: Flaeche oberhalb der Hoehenlinie
            g0=hy(0,0);gx=hy(1,0)-g0;gz=hy(0,1)-g0;gl=math.hypot(gx,gz)
            if gl<1e-6: koll(P,tr,y0);continue
            ux,uz=gx/gl,gz/gl
            for b in range(n):
                ya=y0+(y1-y0)*b/n;yb=y0+(y1-y0)*(b+1)/n;sa,sb=(ya-g0)/gl,(yb-g0)/gl;w=200
                px,pz_=-uz,ux;m0=px*(x0+x1)/2+pz_*(z0+z1)/2
                S=Polygon([(ux*s+px*(m0+v),uz*s+pz_*(m0+v)) for s,v in((sa,-w),(sb,-w),(sb,w),(sa,w))])
                koll(P.intersection(S),tr,(ya+yb)/2)
    if i['zone']<2:      # Attika an Flachdaechern
        for y,Ps in flach.items():
            U=unary_union([p.buffer(.03,join_style=2) for p in Ps]).buffer(-.03,join_style=2)
            for P in pz(U.simplify(.03)):
                if P.area<60 or y<6: continue
                # Wo eine Wand ueber die Dachkante hinaus weiterlaeuft, gibt es keine Attika: sie laege sonst genau auf dieser Wand und flimmerte
                rand=P.boundary.buffer(.12);hw_=[]
                for k in WT.query(rand,predicate='intersects'):
                    g_=INFO[W[k][0]]['g'];_,w0,_,w1=W[k][5].bounds
                    if w0-g_<y+.3 and w1-g_>y+.5:
                        z=WS[k].intersection(rand);hw_+=[q for q in getattr(z,'geoms',[z]) if q.length>.4]
                h=.55;ring=P.difference(P.buffer(-.3,join_style=2))
                if hw_: ring=ring.difference(unary_union([q.buffer(.33,cap_style=2) for q in hw_]))
                for Q in pz(ring):
                    if Q.area<.15: continue
                    for t in dreiecke(Q): dach(i,e,np.column_stack([t[:,0],np.full(3,y+h),t[:,1]]),np.array([0,1.,0]))
                    for R in [Q.exterior]+list(Q.interiors):
                        c=np.array(R.coords)
                        for p,q in zip(c[:-1],c[1:]):
                            l=np.hypot(*(q-p))
                            if l<.05: continue
                            nn=np.array([(q-p)[1],-(q-p)[0]])/l
                            if Q.contains(Point((p+q)/2+nn*.02)): nn=-nn
                            N=np.array([nn[0],0,nn[1]]);a_=[p[0],y,p[1]];b_=[q[0],y,q[1]];c_=[q[0],y+h,q[1]];d_=[p[0],y+h,p[1]]
                            dach(i,e,[a_,b_,c_],N);dach(i,e,[a_,c_,d_],N)
# Technik und Treppenhaeuser auf Flachdaechern, aus der Messung (15_oberflaeche.py): Kaesten, Seiten nehmen die Dachfarbe am Rand
na_=0
for a in json.load(open('aufbauten.json')) if FEIN else []:
    i=INFO[a['elter']];P=Polygon(a['ecken'])
    if i['zone']==2 and P.area<25: continue
    c=np.array(a['ecken']);y,h=a['unten'],a['oben'];m=c.mean(0);na_+=1
    for t in((0,1,2),(0,2,3)): dach(i,a['elter'],[[c[k][0],h,c[k][1]] for k in t],np.array([0,1.,0]))
    for k in range(4):
        p,q=c[k],c[(k+1)%4];n=np.array([(q-p)[1],-(q-p)[0]]);n=n/np.hypot(*n);n=n if n@((p+q)/2-m)>0 else -n;N=np.array([n[0],0,n[1]])
        dach(i,a['elter'],[[p[0],y,p[1]],[q[0],y,q[1]],[q[0],h,q[1]]],N);dach(i,a['elter'],[[p[0],y,p[1]],[q[0],h,q[1]],[p[0],h,p[1]]],N)
    koll(P,y-.3,h)
print('Dachaufbauten',na_)
print('Dachdreiecke',dict(ds),'Kollision',len(KO))
# Stadtbahn-Viadukt (Umriss aus berlin.json, im LoD2 nicht enthalten): Mauerwerk mit Strassendurchlaessen, Fahrbahn mit Luftbild
BJ=json.load(open('berlin.json'));VD=unary_union([gut(Polygon(p)) for p in BJ['viaduct']]);VP=VD.buffer(1);BR=unary_union([LineString(p).buffer(2.7,cap_style=2) for p,h in BJ['tram'] if h]);VD=VD.union(BR).buffer(6).buffer(-6);YV,YU=8.1,6.3
ST=unary_union([LineString(p).buffer(h/2+1.5,cap_style=2) for p,h,b,*_ in BJ['roads'] if b>1 and len(p)>1 and LineString(p).length>12 and isinstance(h,(int,float))])
WA=unary_union([gut(Polygon(p)) for p in BJ['water'] if len(p)>3])
# Fusswege, die das Viadukt ganz queren, gehen durch einen offenen Bogen
WEG=[]
for q in pz(unary_union([LineString(p).buffer(.3) for p,h,b,*_ in BJ['roads'] if b<=1 and len(p)>1]).intersection(VD)):
    a=q.intersection(VD.boundary.buffer(.35));a=list(getattr(a,'geoms',[a]))
    if q.area/.6<48 and any(u.distance(v)>8 for u in a for v in a): WEG.append(q.buffer(2.2,join_style=2))
# berlin.json kennt das Viadukt nur stueckweise. Wo lange Strecken nur als Gleis erfasst sind (Hackescher Markt, Holzmarktstrasse, Ostbahn), steht ebenso Mauerwerk,
# sonst schwebte die Fahrbahn. Kurze Luecken sind echte Strassendurchlaesse und bleiben offen. Am Bahnhof Alexanderplatz steht der Sockelbau aus LoD2 darunter
FUELL=VD.simplify(.15).difference(unary_union([VP,ST,WA])).buffer(-.5).buffer(.5);FUELL=unary_union([q for q in pz(FUELL) if q.area>3000]).difference(unary_union([i['U'].buffer(.3) for e,i in INFO.items() if e!=HACKESCHER and e not in DOPPELT and not i['nur_ueb'] and i['H']>4 and i['U'].intersects(VD)]))
WEG=unary_union(WEG) if WEG else Polygon();print('Viadukt: Unterbau ergaenzt',round(FUELL.area),'m2',[[round(v) for v in q.bounds] for q in pz(FUELL) if q.area>200],'Fusswege',len(pz(WEG)))
def vz(p):                                                                               # Kachel zu Eckpunkten (x, z): dieselben wie bei den Daechern, das spart Zeichenaufrufe
    p=np.asarray(p);m=np.abs(p).max(0);x,z=p.mean(0);kx,kz=math.floor(x/410),math.floor(z/410)
    if m.max()>819.2: return f'g{int(x>0)}_{min(2,max(0,math.floor((z+760)/670)))}'
    if m.max()>409.6 and kx in(-1,0) and kz in(-1,0):
        if m[0]>m[1]: kx=1 if x>0 else -2
        else: kz=1 if z>0 else -2
    return f'{kx}_{kz}'
bw,bh,ax=MOD['bogen'];zf=np.array([196,194,190,255],np.uint8);vd=0
def wandring(P,u,o,loch=False):
    global vd
    # Richtung der Langseiten dieses Stuecks; quer dazu liegen die Stirnseiten
    c0=np.array(P.exterior.coords);d0=np.diff(c0,axis=0);l0=np.hypot(*d0.T);w0=np.round(np.degrees(np.arctan2(d0[:,1],d0[:,0]))%180/4)*4;haupt=max(set(w0),key=lambda w:l0[w0==w].sum());stirn={w for w in range(-180,184,4) if 50<abs((w-haupt+90)%180-90)}
    for R in [P.exterior]+list(P.interiors):
        c=np.array(R.segmentize(60).coords);s=0
        for p,q in zip(c[:-1],c[1:]):
            l=np.hypot(*(q-p))
            if l<.05: continue
            nn=np.array([(q-p)[1],-(q-p)[0]])/l
            if P.contains(Point((p+q)/2+nn*.05)): nn=-nn
            N=np.array([nn[0],0,nn[1]])
            V=[[p[0],u,p[1]],[q[0],u,q[1]],[q[0],o,q[1]],[p[0],o,p[1]]];dr=(q-p)/l;dr=dr if dr[0]>0 or (dr[0]==0 and dr[1]>0) else -dr;wi=round(math.degrees(math.atan2(dr[1],dr[0]))/4)*4;dr=np.array([math.cos(math.radians(wi)),math.sin(math.radians(wi))]);s0,s1=p@dr/bw,q@dr/bw
            glatt=l<7 or wi in stirn;fz=zf.copy()
            if glatt: s0,s1,fz[3]=0,l/bw,190                                            # Stirnseiten an Strassen und kurze Stuecke: reines Mauerwerk
            UV=[[s0,u/bh],[s1,u/bh],[s1,o/bh],[s0,o/bh]]
            for t in((0,1,2),(0,2,3)):
                a=np.array([V[i] for i in t]);b=np.array([UV[i] for i in t])
                if np.cross(a[1]-a[0],a[2]-a[0])@N<0: a,b=a[::-1],b[::-1]
                FL['alle','wand_bogen'].append((a,np.tile(N,(3,1)),b,fz));vd+=1
            s+=l
GI=STRtree([box(x,z,x+205,z+205) for x in range(-1640,1640,205) for z in range(-820,1240,205)])
for P in pz(VD.simplify(.15)):
    wandring(P,YU,YV+.9);UNT=unary_union([P.intersection(VP).difference(unary_union([ST,WA])),P.intersection(FUELL).buffer(.02)]).difference(WEG)
    for Q in pz(UNT.buffer(-.5).buffer(.5)):
        if Q.area>30: wandring(Q,0,YU);koll(Q,0,YU)
    koll(P,YU,YV)
    I=P.buffer(-.45,join_style=2)
    for G,y,N in [(P.difference(I),YV+.9,1.),(P,YU,-1.)]+[(I,YV,1.)]:
        for gi in GI.query(G):
            for t in dreiecke(G.intersection(GI.geometries[gi])):
                a=np.column_stack([t[:,0],np.full(3,y),t[:,1]]);NN=np.array([0,N,0])
                if np.cross(a[1]-a[0],a[2]-a[0])@NN<0: a=a[::-1]
                FL[vz(t),'dach'].append((a,np.tile(NN,(3,1)),a[:,[0,2]],weiss));vd+=1
    for R in [q.exterior for q in pz(I)]:
        c=np.array(R.coords)
        for p,q in zip(c[:-1],c[1:]):
            l=np.hypot(*(q-p))
            if l<.05: continue
            nn=np.array([(q-p)[1],-(q-p)[0]])/l
            if not I.contains(Point((p+q)/2+nn*.05)): nn=-nn
            N=np.array([nn[0],0,nn[1]]);V=[[p[0],YV,p[1]],[q[0],YV,q[1]],[q[0],YV+.9,q[1]],[p[0],YV+.9,p[1]]]
            for t in((0,1,2),(0,2,3)):
                a=np.array([V[i] for i in t]);
                if np.cross(a[1]-a[0],a[2]-a[0])@N<0: a=a[::-1]
                FL[vz([p,q]),'dach'].append((a,np.tile(N,(3,1)),a[:,[0,2]],weiss));vd+=1
print('Viadukt Dreiecke',vd)
# Fernsehturm: LoD2 ist nur ein 36 m dicker Zylinder -> Kollision nach wahrem Profil
for y0,y1,r in [(0,7,15.2),(7,20,15),(20,60,11.6),(60,110,10.2),(110,160,8.7),(160,203,7),(203,207,12),(207,221,16),(221,227,12),(227,256,7),(256,310,3.2),(310,368,1.6)]:
    KO.append([[[round(-175.45+r*math.cos(t*math.pi/8),1),round(131.35+r*math.sin(t*math.pi/8),1)] for t in range(16)],y0,y1])
json.dump(KO,open(OUT+'kollision.json','w'),separators=(',',':'))
# ---- GLB
J=dict(asset=dict(version='2.0',generator='drift-fpv daten/40_gebaeude.py',copyright='Geoportal Berlin / LoD2, TrueDOP 2025, dl-de/zero-2-0'),extensionsUsed=['KHR_mesh_quantization'],extensionsRequired=['KHR_mesh_quantization'],scene=0,scenes=[dict(nodes=[])],nodes=[],meshes=[],materials=[],accessors=[],bufferViews=[],buffers=[])
bin_=bytearray();mats={}
def bv(a,t):
    while len(bin_)%4: bin_.append(0)
    o=len(bin_);bin_.extend(a.tobytes());d=dict(buffer=0,byteOffset=o,byteLength=a.nbytes,target=t)
    if t==34962: d['byteStride']=a.dtype.itemsize*a.shape[1]
    J['bufferViews'].append(d);return len(J['bufferViews'])-1
def acc(a,ct,ty,t=34962,**k): J['accessors'].append(dict(bufferView=bv(a,t),componentType=ct,count=len(a),type=ty,**k));return len(J['accessors'])-1
ntri=nv=0;tabelle=[]
for (k,m),T in sorted(FL.items()):
    pos=np.vstack([t[0] for t in T]).astype(np.float32);nor=np.vstack([t[1] for t in T]);uv=np.vstack([t[2] for t in T]).astype(np.float32);col=np.repeat(np.array([t[3] for t in T]),3,0)
    # uv von Waenden in die Naehe von 0 ziehen ist unnoetig (float32)
    nq=np.zeros((len(nor),4),np.int8);nq[:,:3]=np.round(nor/np.linalg.norm(nor,axis=1,keepdims=True)*127)
    key=np.hstack([np.round(pos*200).astype(np.int32),nq.astype(np.int32),np.round(uv*2000).astype(np.int32),col.astype(np.int32)])
    _,ix,inv=np.unique(key,axis=0,return_index=True,return_inverse=True);inv=inv.ravel()
    I=inv.reshape(-1,3);I=I[(I[:,0]!=I[:,1])&(I[:,1]!=I[:,2])&(I[:,0]!=I[:,2])]
    pos,nq,uv,col=pos[ix],nq[ix],uv[ix],col[ix]
    if m not in mats: mats[m]=len(J['materials']);J['materials'].append(dict(name=m,pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=.9)))
    at=dict(POSITION=acc(pos,5126,'VEC3',min=pos.min(0).tolist(),max=pos.max(0).tolist()),NORMAL=acc(nq,5120,'VEC3',normalized=True),TEXCOORD_0=acc(uv,5126,'VEC2'))
    if m!='dach': at['COLOR_0']=acc(col,5121,'VEC4',normalized=True)
    ii=I.astype(np.uint16 if len(pos)<65535 else np.uint32).reshape(-1,1);idx=acc(ii,5123 if ii.dtype==np.uint16 else 5125,'SCALAR',34963)
    n=f'{m}__{k}';bild='nah' if np.abs(pos[:,[0,2]]).max()<=409.6 else 'mitte' if np.abs(pos[:,[0,2]]).max()<=819.2 else 'fern'
    J['meshes'].append(dict(name=n,primitives=[dict(attributes=at,indices=idx,material=mats[m])]));J['nodes'].append(dict(name=n,mesh=len(J['meshes'])-1,extras=dict(boden=bild)))
    J['scenes'][0]['nodes'].append(len(J['nodes'])-1);ntri+=len(I);nv+=len(pos);tabelle.append((n,len(I),bild))
for b in J['bufferViews']:
    if b['target']==34963: pass
# NORMAL int8 braucht 4-Byte-Schritt
while len(bin_)%4: bin_.append(0)
J['buffers']=[dict(byteLength=len(bin_))];js=json.dumps(J,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
with open(OUT+'gebaeude.glb','wb') as f: f.write(struct.pack('<III',0x46546C67,2,28+len(js)+len(bin_))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(bin_),0x004E4942)+bin_)
print('Dreiecke',ntri,'Ecken',nv,'Nodes',len(J['nodes']),'GLB MB',round(os.path.getsize(OUT+'gebaeude.glb')/1e6,1),'Kollision MB',round(os.path.getsize(OUT+'kollision.json')/1e6,1))
pi=INFO[PARKINN];PT=[(p[0],p[2]) for o in EL[PARKINN] if o['hoehe']>100 for p in o['boden'][0][0]]
json.dump(dict(fernsehturm=dict(x=-175.45,z=131.35,im_glb=False,hinweis='LoD2 enthaelt nur einen 36 m dicken Zylinder bis 229 m, daher weggelassen; Kollision nach Profil vorhanden'),
  park_inn=dict(im_glb=True,hinweis='Turm als glatter Quader in eigenen Knoten, Sockelbau in der normalen Kachel',turm_grundriss=[[round(float(x),2),round(float(z),2)] for x,z in PT],knoten=[t[0] for t in tabelle if 'parkinn' in t[0]],x=round(pi['x'],2),z=round(pi['z'],2),hoehe=round(pi['Hmax'],1),grundriss=[[round(a,2),round(b,2)] for a,b in pz(pi['U'].simplify(.1))[0].exterior.coords[:-1]])),open(OUT+'landmarken.json','w'),indent=1)
pickle.dump({e:{k:v for k,v in i.items() if k!='lauf'} for e,i in INFO.items()},open('info.pkl','wb'))
for e,i in sorted(INFO.items(),key=lambda t:-t[1]['Hmax'])[:16]: print(e,i['func'],i['stil'],round(i['Hmax']),round(i['x']),round(i['z']),round(i['B']),round(i['L']))
for (px,pz_),s in PUNKTE: print(s,[(e,round(i['x']),round(i['z']),round(i['H'])) for e,i in INFO.items() if i['U'].distance(Point(px,pz_))<.5])
