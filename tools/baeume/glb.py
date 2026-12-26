# Kleiner GLB-Schreiber: ein Material, mehrere Meshes, eingebettete Texturen
import json, struct, numpy as np
def glb(pfad, meshes, material, bilder, extras=None):
    """meshes: {name:(pos,normal,uv,farbe|None,index)}; bilder: [(mime,bytes)]"""
    b=bytearray(); bv=[]; ac=[]; ms=[]; nd=[]
    def view(d,ziel=None):
        while len(b)%4: b.append(0)
        v={"buffer":0,"byteOffset":len(b),"byteLength":len(d)}
        if ziel: v["target"]=ziel
        b.extend(d); bv.append(v); return len(bv)-1
    def acc(a,ct,ty,ziel,norm=False,mm=False):
        o={"bufferView":view(a.tobytes(),ziel),"componentType":ct,"count":len(a),"type":ty}
        if norm:o["normalized"]=True
        if mm:o["min"]=a.min(0).astype(float).tolist();o["max"]=a.max(0).astype(float).tolist()
        ac.append(o); return len(ac)-1
    for n,(p,no,uv,c,i) in meshes.items():
        at={"POSITION":acc(p.astype('<f4'),5126,"VEC3",34962,mm=True)}
        q=np.zeros((len(no),4),np.int8); q[:,:3]=np.round(no/np.maximum(np.linalg.norm(no,axis=1,keepdims=True),1e-9)*127)
        k=acc(q,5120,"VEC3",34962,True); bv[ac[k]["bufferView"]]["byteStride"]=4; at["NORMAL"]=k
        at["TEXCOORD_0"]=acc(uv.astype('<f4'),5126,"VEC2",34962)
        if c is not None:
            cc=np.full((len(c),4),255,np.uint8); cc[:,:3]=np.clip(np.round(c*255),0,255); at["COLOR_0"]=acc(cc,5121,"VEC4",34962,True)
        ii=i.astype('<u4').ravel(); ix=acc(ii.astype('<u2') if len(p)<65535 else ii,5123 if len(p)<65535 else 5125,"SCALAR",34963)
        ms.append({"name":n,"primitives":[{"attributes":at,"indices":ix,"material":0}]}); nd.append({"name":n,"mesh":len(ms)-1})
    im=[{"mimeType":m,"bufferView":view(d)} for m,d in bilder]
    js={"asset":{"version":"2.0","generator":"drift-berlin"},"scene":0,"scenes":[{"nodes":list(range(len(nd)))}],"nodes":nd,"meshes":ms,"materials":[material],
        "textures":[{"source":k,"sampler":0} for k in range(len(im))],"images":im,"samplers":[{"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}],"accessors":ac,"bufferViews":bv}
    if extras: js["asset"]["extras"]=extras
    while len(b)%4: b.append(0)
    js["buffers"]=[{"byteLength":len(b)}]; j=json.dumps(js,separators=(',',':')).encode(); j+=b' '*(-len(j)%4)
    open(pfad,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+bytes(b))
