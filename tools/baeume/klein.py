# Baumbilder verlustfrei kleiner machen (WebP statt PNG, spart rund 5 MB, Bildpunkt für Bildpunkt gleich). Letzter Schritt nach baum.py, imp_atlas.py und daten.py:
# python tools/baeume/klein.py <ordner mit baeume.glb, baeume.json und den beiden Baumbildern>
import sys,io,json,struct,os,numpy as np
from PIL import Image
O=sys.argv[1].rstrip('/')+'/'
def webp(roh):
    b=Image.open(io.BytesIO(roh));b=b if b.mode in('RGB','RGBA') else b.convert('RGBA');o=io.BytesIO();b.save(o,'WEBP',lossless=True,quality=100,method=6,exact=True);o=o.getvalue()
    assert np.array_equal(np.asarray(b),np.asarray(Image.open(io.BytesIO(o)).convert(b.mode))),'nicht verlustfrei'
    print(len(roh),'->',len(o));return o
j=json.load(open(O+'baeume.json'));I=j['impostor']
for k in('datei','normal'):
    if I[k].endswith('.png'): open(O+I[k][:-3]+'webp','wb').write(webp(open(O+I[k],'rb').read()));os.remove(O+I[k]);I[k]=I[k][:-3]+'webp'
json.dump(j,open(O+'baeume.json','w'),separators=(',',':'))
d=open(O+'baeume.glb','rb').read();n=struct.unpack('<I',d[12:16])[0];g=json.loads(d[20:20+n]);bin_=d[28+n:]
if g['images'][0]['mimeType']=='image/png':
    neu=bytearray();bild=g['images'][0]['bufferView']
    for i,v in enumerate(g['bufferViews']):
        t=bin_[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']];t=webp(t) if i==bild else t
        neu+=b'\0'*(-len(neu)%4);v['byteOffset']=len(neu);v['byteLength']=len(t);neu+=t
    neu+=b'\0'*(-len(neu)%4);g['buffers'][0]['byteLength']=len(neu);g['images'][0]['mimeType']='image/webp'
    for t in g['textures']: t['extensions']={'EXT_texture_webp':{'source':t.pop('source')}}
    for k in('extensionsUsed','extensionsRequired'): g[k]=g.get(k,[])+['EXT_texture_webp']
    js=json.dumps(g,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    open(O+'baeume.glb','wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(neu))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(neu),0x004E4942)+neu)
print({f:os.path.getsize(O+f) for f in sorted(os.listdir(O))})
