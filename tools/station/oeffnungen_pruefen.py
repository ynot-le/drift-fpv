# Prueft, ob Bild und Kollision der Radome zusammenpassen (Vertrag F1).
# ~/drift/venv/bin/python tools/station/oeffnungen_pruefen.py <radome.glb> <kugeln.json> [N_Strahlen] [bild_ordner]
# Strahlen gleichmaessig auf der Kugel (Fibonacci) von der Kugelmitte gegen die Dreiecke der Stufe nah:
#   sichtbar offen  = der Strahl trifft kein Dreieck (Membran, Strebe, Fuge, Ring)
#   Drohne passt    = alle Richtungen im Winkel 0,155/R um den Strahl sind sichtbar offen
#   Kollision offen = im Kegel aus "loecher" oder im Polygon aus "oeffnungen" mit Abstand >= (0,155 + rand_m)/R zu jeder Kante
# Fehler A: Drohne passt sichtbar durch, Kollision geschlossen (unsichtbare Wand)   -> muss 0 sein
# Fehler B: Kollision offen, Strahl trifft Membran (Drohnenmitte fliegt durch Sichtbares) -> muss 0 sein
# Hinweis B_scheibe: Kollision offen, Drohnenscheibe streift Sichtbares (Fransenspitzen bis W_MAX) -> nur zur Info
# Gezaehlt nur oberhalb des Sockelrings (y > unten_y + 0,35).
import json, struct, sys, math
import numpy as np
from scipy.spatial import cKDTree
glb, kug = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 2_400_000
BILD = sys.argv[4] if len(sys.argv) > 4 else None
DROHNE = 0.155
d = open(glb, 'rb').read(); n = struct.unpack_from('<I', d, 12)[0]; js = json.loads(d[20:20 + n]); bin0 = 20 + n + 8
CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8, 5120: np.int8}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def acc(i):
    a = js['accessors'][i]; v = js['bufferViews'][a['bufferView']]; off = bin0 + v.get('byteOffset', 0) + a.get('byteOffset', 0)
    arr = np.frombuffer(d, CT[a['componentType']], a['count'] * NC[a['type']], off).reshape(a['count'], NC[a['type']])
    return arr.astype(np.float64 if a['componentType'] == 5126 else np.int64)


tris = {}
for node in js['nodes']:
    if 'mesh' not in node:
        continue
    name = node.get('name', '') + ' ' + js['meshes'][node['mesh']].get('name', '')
    k = [k for k in ('turm', 'west', 'ost', 'britisch', 'klein') if 'radom_' + k + '_nah' in name]
    if not k:
        continue
    t = np.array(node.get('translation', [0, 0, 0]))
    for prim in js['meshes'][node['mesh']]['primitives']:
        P = acc(prim['attributes']['POSITION']) + t; I = acc(prim['indices']).reshape(-1, 3); tris.setdefault(k[0], []).append(P[I])
kugeln = {k['name']: k for k in json.load(open(kug))}
i = np.arange(N) + .5; phi = np.arccos(1 - 2 * i / N); th = np.pi * (1 + 5 ** .5) * i
D = np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1)
schritt = math.sqrt(4 * math.pi / N)
baum = cKDTree(D)
ergebnis = {}


def kollision_offen(k, R, sonde=DROHNE):
    offen = np.zeros(N, bool)
    for l in k.get('loecher', []):
        r = np.array(l['richtung'], float); r /= np.linalg.norm(r)
        offen |= D @ r > math.cos(math.radians(l.get('winkel_grad', l.get('winkelGrad'))))
    rand = k.get('rand_m', 0.0)
    s = math.sin((sonde + rand) / R)
    for V in k.get('oeffnungen', []):
        V = np.array(V, float); V /= np.linalg.norm(V, axis=1, keepdims=True)
        Nn = np.cross(V, np.roll(V, -1, axis=0)); Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        c = V.mean(0); c /= np.linalg.norm(c)
        # Vorauswahl: Kegel um die Mitte
        rmax = max(np.arccos(np.clip(V @ c, -1, 1)))
        kand = np.array(baum.query_ball_point(c, 2 * math.sin(rmax / 2) + 1e-6), dtype=np.int64)
        if not len(kand):
            continue
        drin = ((D[kand] @ Nn.T) >= s).all(1)
        offen[kand[drin]] = True
    return offen


for name in ('turm', 'west', 'ost', 'britisch', 'klein'):
    if name not in tris:
        continue
    T = np.concatenate(tris[name]); k = kugeln[name]; C = np.array(k['mitte']); R = k['radius']
    V = T - C; Vn = V / np.linalg.norm(V, axis=2, keepdims=True)
    ueber = D[:, 1] * R + C[1] > k['unten_y'] + .35
    bedeckt = np.zeros(N, bool)
    mitte = Vn.mean(1); mitte /= np.linalg.norm(mitte, axis=1, keepdims=True)
    rad = np.linalg.norm(Vn - mitte[:, None], axis=2).max(1) + 1e-4
    for j, kand in enumerate(baum.query_ball_point(mitte, rad)):
        if not kand:
            continue
        dd = D[kand]; v0, v1, v2 = V[j]
        s0 = dd @ np.cross(v0, v1); s1 = dd @ np.cross(v1, v2); s2 = dd @ np.cross(v2, v0)
        drin = ((s0 >= 0) & (s1 >= 0) & (s2 >= 0)) | ((s0 <= 0) & (s1 <= 0) & (s2 <= 0))
        bedeckt[np.array(kand)[drin]] = True
    offen = ~bedeckt
    # Drohne passt: kein bedeckter Strahl im Winkel 0,155/R
    rw = DROHNE / R; sehne = 2 * math.sin(rw / 2)
    idx_b = np.where(bedeckt)[0]
    nb = cKDTree(D[idx_b])
    abst, _ = nb.query(D[offen], k=1, distance_upper_bound=sehne * 1.01)
    passt = np.zeros(N, bool); passt[np.where(offen)[0][np.isinf(abst) | (abst > sehne)]] = True
    koll = kollision_offen(k, R)
    fl = 4 * math.pi * R * R / N
    A = passt & ~koll & ueber
    B = koll & bedeckt & ueber
    Bs = koll & ~passt & ueber
    # wie test/teufelsberg.cjs radom_sichtbar_gleich: Sonde ohne Ausdehnung (r = 0) offen, Mittelstrahl trifft Netz
    Bp = kollision_offen(k, R, 0.0) & bedeckt & ueber

    def stellen(maske):
        ids = np.where(maske)[0]
        if not len(ids):
            return 0, []
        t = cKDTree(D[ids]); paare = t.query_pairs(2.2 * schritt)
        el = np.arange(len(ids))
        def f(x):
            while el[x] != x:
                el[x] = el[el[x]]; x = el[x]
            return x
        for a, b in paare:
            ra, rb = f(a), f(b); el[ra] = rb
        w = np.array([f(x) for x in range(len(ids))]); gr = {}
        for ww, x in zip(w, ids):
            gr.setdefault(ww, []).append(x)
        out = []
        for v in sorted(gr.values(), key=lambda v: -len(v))[:5]:
            m = D[v].mean(0)
            out.append((round(len(v) * fl, 4), round(math.degrees(math.atan2(m[0], -m[2])) % 360, 1), round(math.degrees(math.asin(m[1] / np.linalg.norm(m))), 1)))
        return len(gr), out
    na, ga = stellen(A); nbb, gb = stellen(B)
    r = dict(sichtbar_offen_m2=round(fl * (offen & ueber).sum(), 2), drohne_passt_m2=round(fl * (passt & ueber).sum(), 2),
             kollision_offen_m2=round(fl * (koll & ueber).sum(), 2),
             A_sichtbar_offen_aber_zu_m2=round(fl * A.sum(), 4), A_strahlen=int(A.sum()), A_stellen=na, A_groesste=ga,
             B_sichtbar_zu_aber_offen_m2=round(fl * B.sum(), 4), B_strahlen=int(B.sum()), B_stellen=nbb, B_groesste=gb,
             B_scheibe_info_m2=round(fl * Bs.sum(), 3), B_punkt_m2=round(fl * Bp.sum(), 3),
             B_punkt_prozent=round(100 * Bp.sum() / max(1, ueber.sum()), 2), oeffnungen=len(k.get('oeffnungen', [])), loecher=len(k.get('loecher', [])),
             strahlabstand_cm=round(schritt * R * 100, 2))
    ergebnis[name] = r
    print(name, json.dumps(r, ensure_ascii=False), flush=True)
    if BILD:
        # Abwicklung (Azimut x Elevation): grau = Membran, weiss = offen, gruen = Kollision offen, rot = A, blau = B
        from PIL import Image
        W_, H_ = 1440, 540
        az = (np.degrees(np.arctan2(D[:, 0], -D[:, 2])) % 360); el = np.degrees(np.arcsin(D[:, 1]))
        px = np.clip((az / 360 * W_).astype(int), 0, W_ - 1); py = np.clip(((90 - el) / 135 * H_).astype(int), 0, H_ - 1)
        img = np.full((H_, W_, 3), 40, np.uint8)
        farbe = np.where(bedeckt[:, None], np.array([150, 150, 150]), np.array([255, 255, 255]))
        farbe = np.where((koll & ~bedeckt)[:, None], np.array([60, 200, 90]), farbe)
        farbe = np.where(A[:, None], np.array([255, 0, 0]), farbe)
        farbe = np.where(B[:, None], np.array([0, 60, 255]), farbe)
        sel = el > -45
        img[py[sel], px[sel]] = farbe[sel]
        Image.fromarray(img).save(f'{BILD}/oeffnungen_{name}.png')
if BILD:
    json.dump(ergebnis, open(f'{BILD}/oeffnungen_pruefung.json', 'w'), indent=1, ensure_ascii=False)
