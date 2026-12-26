import urllib.request,io,zipfile,os,json,concurrent.futures as cf
from pyproj import Transformer
R=os.path.expanduser('~/drift-berlin/roh/'); G='https://gdi.berlin.de/data/'
tx,ty=Transformer.from_crs(4326,25833,always_xy=True).transform(13.409419,52.520815)
E0,N0=tx+175.45,ty+131.35
print('Turm',tx,ty,'Ursprung',E0,N0)
x0,x1=E0-1640,E0+1640; n0,n1=N0-1240,N0+760
print('Ausdehnung',x0,x1,n0,n1)
json.dump(dict(E0=E0,N0=N0,x0=x0,x1=x1,n0=n0,n1=n1),open(R+'ursprung.json','w'))
class H(io.RawIOBase):
    def __init__(s,u): s.u=u;s.p=0;s.n=int(urllib.request.urlopen(urllib.request.Request(u,method='HEAD'),timeout=20).headers['Content-Length'])
    def seekable(s):return True
    def readable(s):return True
    def tell(s):return s.p
    def seek(s,o,w=0): s.p=[o,s.p+o,s.n+o][w]; return s.p
    def readinto(s,b):
        if s.p>=s.n:return 0
        e=min(s.n,s.p+len(b))-1
        r=urllib.request.urlopen(urllib.request.Request(s.u,headers={'Range':f'bytes={s.p}-{e}'}),timeout=60)
        assert r.status==206; d=r.read(); b[:len(d)]=d; s.p+=len(d); return len(d)
def dop(k):
    f=R+k
    if os.path.exists(f): return k+' da'
    z=zipfile.ZipFile(io.BufferedReader(H(G+'truedop_2025_sommer/atom/Mitte.zip'),1<<23))
    with z.open(k) as a,open(f+'.t','wb') as b:
        while (c:=a.read(1<<22)): b.write(c)
    os.rename(f+'.t',f); return k
def hol(u,f):
    f=R+f
    if os.path.exists(f): return f+' da'
    d=urllib.request.urlopen(u,timeout=120).read(); open(f+'.t','wb').write(d); os.rename(f+'.t',f); return f'{f} {len(d)}'
E2=range(int(x0//2000)*2,int(x1//2000)*2+1,2); N2=range(int(n0//2000)*2,int(n1//2000)*2+1,2)
J=[]
with cf.ThreadPoolExecutor(6) as p:
    for e in E2:
        for n in N2:
            J+=[p.submit(dop,f'dop20rgbi_33_{e}_{n}_2_be_2025.jp2'),p.submit(hol,G+f'dgm1/atom/DGM1_{e}_{n}.zip',f'DGM1_{e}_{n}.zip')]
    for e in range(int(x0//1000),int(x1//1000)+1):
        for n in range(int(n0//1000),int(n1//1000)+1): J.append(p.submit(hol,G+f'a_lod2/atom/LoD2_{e}_{n}.zip',f'LoD2_{e}_{n}.zip'))
    for j in cf.as_completed(J):
        try: print(j.result(),flush=True)
        except Exception as x: print('FEHLER',repr(x),flush=True)
print('FERTIG')
