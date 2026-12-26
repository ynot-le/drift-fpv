# LoD2 CityGML -> kompakte Zwischendatei (lokale Koordinaten: x Ost, z Sued, y Hoehe NHN)
import glob,pickle,sys
from multiprocessing import Pool
import numpy as np
from lxml import etree
E0,N0=392256.516,5820287.539
B='{http://www.opengis.net/citygml/building/1.0}';G='{http://www.opengis.net/gml}'
X0,X1,Z0,Z1=-1640,1640,-760,1240
def ring(lr):
    a=np.array(lr.find(G+'posList').text.split(),float).reshape(-1,3)
    return np.column_stack([a[:,0]-E0,a[:,2],N0-a[:,1]])[:-1]
def teil(el,elter,func):
    f=el.findtext(B+'function') or func
    o=dict(id=el.get(G+'id'),elter=elter,func=f,dach=el.findtext(B+'roofType'),hoehe=float(el.findtext(B+'measuredHeight') or 0),
           name=el.findtext(G+'name'),wand=[],dachfl=[],boden=[],schluss=[])
    for bb in el.findall(B+'boundedBy'):
        for s in bb:
            art={'WallSurface':'wand','RoofSurface':'dachfl','GroundSurface':'boden','ClosureSurface':'schluss'}.get(etree.QName(s).localname)
            if not art: continue
            for p in s.iter(G+'Polygon'):
                o[art].append([ring(r) for r in p.iter(G+'LinearRing')])
    return o
def datei(fn):
    out=[]
    for ev,b in etree.iterparse(fn,tag=B+'Building',huge_tree=True):
        i=b.get(G+'id');f=b.findtext(B+'function')
        for o in [teil(b,i,f)]+[teil(p,i,f) for p in b.iter(B+'BuildingPart')]:
            if not o['boden'] and not o['dachfl']: continue
            a=np.vstack([r for q in (o['boden'] or o['dachfl']) for r in q])
            c=(a.min(0)+a.max(0))/2
            if X0<=c[0]<=X1 and Z0<=c[2]<=Z1: out.append(o)
        b.clear()
    return out
if __name__=='__main__':
    with Pool(8) as p: r=[o for l in p.map(datei,sorted(glob.glob('lod2/*.xml'))) for o in l]
    pickle.dump(r,open('lod2.pkl','wb'))
    print(len(r),'Objekte',sum(len(o['wand']) for o in r),'Waende',sum(len(o['dachfl']) for o in r),'Dachflaechen')
    for o in sorted(r,key=lambda o:-o['hoehe'])[:25]:
        a=np.vstack(o['boden'][0]+o['dachfl'][0]); print(o['id'],o['func'],o['dach'],o['hoehe'],o['name'],a.mean(0).round(1),len(o['wand']),len(o['dachfl']))
