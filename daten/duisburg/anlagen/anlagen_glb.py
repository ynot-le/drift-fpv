# Baustein Anlagen, Schritt 3: Teile (100-m-Felder), Texturatlanten und anlagen.glb.
# Eingang: lod/<id>.npz (Stufen nah/mittel/fern je Kachel, UV der Kachel-Textur, v = 0 oben), Fototexturen der Kacheln (mesh/blatt/<id>.jpg).
# Ausgang (Ordner ziel = assets/duisburg/anlagen/): anlagen.glb (Netze anlage_<teil>_<nah|mittel|fern>, Material atlas<n>),
#   atlas<n>_farbe.jpg (2048², UV glTF: v = 0 oben), teile.json (Zwischenstand für anlagen.json).
# Aufruf: python -I anlagen_glb.py <lod-ordner> <bild-ordner> <ziel> [seiten]
import glob, json, math, os, struct, sys
import numpy as np
from PIL import Image

lod_ordner, bild_ordner, ziel = sys.argv[1:4]
SEITEN = int(sys.argv[4]) if len(sys.argv) > 4 else 8
SEITE = 2048
FELD = 100.0
os.makedirs(ziel, exist_ok=True)
Image.MAX_IMAGE_PIXELS = None
STUFEN = ('nah', 'mittel', 'fern')


def teilname(x, z):
    return 'anlage_x%02dz%02d' % (int(math.floor((x + 550) / FELD)), int(math.floor((z + 750) / FELD)))


B = 16          # Blockgröße in Bildpunkten der Originaltextur


def bloecke(k):
    """Benutzte Teile der Kacheltextur als Rechtecke: Blöcke (16 px), die ein Dreieck berührt, 8-verbunden zusammengefasst.
    Ein Dreieck liegt immer ganz in einem Rechteck, weil seine Blöcke zusammenhängen."""
    from scipy import ndimage
    W, H = k['W'], k['H']; gw, gh = (W + B - 1) // B, (H + B - 1) // B
    m = np.zeros((gh, gw), bool)
    for st in STUFEN:
        if st not in k: continue
        UT = k[st]['uv'][k[st]['idx']] * np.array([W, H])
        x0 = np.clip((UT[:, :, 0].min(1) // B).astype(int), 0, gw - 1); x1 = np.clip((UT[:, :, 0].max(1) // B).astype(int), 0, gw - 1)
        y0 = np.clip((UT[:, :, 1].min(1) // B).astype(int), 0, gh - 1); y1 = np.clip((UT[:, :, 1].max(1) // B).astype(int), 0, gh - 1)
        sp = max(int((x1 - x0).max()), int((y1 - y0).max())) + 1
        for dx in range(min(sp, 8)):
            for dy in range(min(sp, 8)):
                w = (x0 + dx <= x1) & (y0 + dy <= y1)
                m[(y0 + dy)[w], (x0 + dx)[w]] = True
        gross = np.nonzero((x1 - x0 >= 8) | (y1 - y0 >= 8))[0]
        for t in gross:
            m[y0[t]:y1[t] + 1, x0[t]:x1[t] + 1] = True
    lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    rects = []
    for i, sl in enumerate(ndimage.find_objects(lab)):
        ys, xs = sl
        rects.append([max(0, xs.start * B - 2), max(0, ys.start * B - 2), min(W, xs.stop * B + 2), min(H, ys.stop * B + 2)])
    return rects, lab


# ---- Kacheln lesen
kacheln = []
for p in sorted(glob.glob(os.path.join(lod_ordner, '*.npz'))):
    q = np.load(p, allow_pickle=True)
    if 'nah_idx' not in q:
        continue
    k = {'id': os.path.basename(p)[:-4], 'bild': str(q['bild'])}
    for st in STUFEN:
        if st + '_idx' in q:
            k[st] = {n: q[st + '_' + n] for n in ('pos', 'uv', 'nrm', 'idx')}
    P = k['nah']['pos']; I = k['nah']['idx']
    T = P[I]
    a3 = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2
    if a3 < 1:
        continue
    k['a3'] = a3
    k['mitte'] = P.mean(0)
    k['teil'] = teilname(*k['mitte'][[0, 2]])
    with Image.open(os.path.join(bild_ordner, k['bild'])) as im:
        k['W'], k['H'] = im.size
    k['rects'], k['lab'] = bloecke(k)
    UT = k['nah']['uv'][I] * np.array([k['W'], k['H']])
    d1 = UT[:, 1] - UT[:, 0]; d2 = UT[:, 2] - UT[:, 0]
    auv = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() / 2
    k['dichte'] = math.sqrt(auv / a3)          # Bildpunkte je Meter in der Originaltextur
    kacheln.append(k)
print('Kacheln', len(kacheln), 'Fläche nah', round(sum(k['a3'] for k in kacheln)), 'm²')

# ---- Zieldichte: Kern (Hochöfen, Winderhitzer, Gießhallen) feiner
def ziel_dichte(k):
    x, y, z = k['mitte']
    d = math.hypot(x - 60, z + 80)
    return 16.0 if d < 170 else (9.0 if d < 320 else 5.0)


for k in kacheln:
    k['s'] = min(1.0, ziel_dichte(k) / max(k['dichte'], 1e-3))
flaeche = lambda f: sum(max(4, math.ceil((r[2] - r[0]) * k['s'] * f)) * max(4, math.ceil((r[3] - r[1]) * k['s'] * f)) for k in kacheln for r in k['rects'])
budget = SEITEN * SEITE * SEITE * .72
f = 1.0
while flaeche(f) > budget:
    f *= .97
for k in kacheln:
    k['s'] *= f
    k['wh'] = [(max(4, math.ceil((r[2] - r[0]) * k['s'])), max(4, math.ceil((r[3] - r[1]) * k['s']))) for r in k['rects']]
print('Skalierung global', round(f, 3), 'Fläche', round(flaeche(1.0) / 1e6, 1), 'MP von', round(budget / 1e6, 1), 'Rechtecke', sum(len(k['rects']) for k in kacheln))

# ---- Packen: Teile nacheinander, ein Teil möglichst auf einer Seite (Regal-Packer mit Rand 2 px)
teile = {}
for k in kacheln:
    teile.setdefault(k['teil'], []).append(k)
RAND = 2


class Seite:
    def __init__(self):
        self.regale = []   # [y, h, x]
        self.y = 0

    def platz(self, w, h):
        w += RAND; h += RAND
        for r in self.regale:
            if h <= r[1] and r[2] + w <= SEITE:
                p = (r[2], r[0]); r[2] += w; return p
        if self.y + h <= SEITE and w <= SEITE:
            self.regale.append([self.y, h, w]); p = (0, self.y); self.y += h; return p
        return None


import copy
seiten = [Seite()]
for name in sorted(teile, key=lambda n: -sum(w * h for k in teile[n] for w, h in k['wh'])):
    stuecke = sorted([(k, i) for k in teile[name] for i in range(len(k['rects']))], key=lambda t: -t[0]['wh'][t[1]][1])
    for k in teile[name]: k['ort'] = [None] * len(k['rects']); k['seite'] = None
    gesetzt = False
    for si, sx in enumerate(seiten):
        probe = copy.deepcopy(sx); orte = []
        for k, i in stuecke:
            o = probe.platz(*k['wh'][i])
            if o is None: break
            orte.append(o)
        if len(orte) == len(stuecke):
            seiten[si] = probe
            for (k, i), o in zip(stuecke, orte): k['ort'][i] = o; k['seite'] = si
            gesetzt = True; break
    if not gesetzt:
        sx = Seite(); seiten.append(sx); si = len(seiten) - 1
        for k, i in stuecke:
            o = sx.platz(*k['wh'][i])
            if o is None:
                sx = Seite(); seiten.append(sx); si = len(seiten) - 1; o = sx.platz(*k['wh'][i])
            if k['seite'] not in (None, si):
                raise SystemExit('Kachel über zwei Seiten verteilt: mehr Seiten oder kleinere Dichte')
            k['ort'][i] = o; k['seite'] = si
print('Seiten', len(seiten))

# ---- Atlanten zeichnen
for si in range(len(seiten)):
    im = Image.new('RGB', (SEITE, SEITE), (92, 88, 84))
    for k in kacheln:
        if k['seite'] != si: continue
        with Image.open(os.path.join(bild_ordner, k['bild'])) as src:
            src = src.convert('RGB')
            for i, r in enumerate(k['rects']):
                w, h = k['wh'][i]
                c = src.crop(tuple(r)).resize((w, h), Image.LANCZOS)
                ox, oy = k['ort'][i]
                im.paste(c.resize((w + 2, h + 2), Image.BILINEAR), (ox, oy))
                im.paste(c, (ox + 1, oy + 1))
                k['ort'][i] = (ox + 1, oy + 1)
    im.save(os.path.join(ziel, 'atlas%d_farbe.jpg' % si), quality=90, optimize=True)


# ---- Netze je Teil, Stufe und Seite
def uv_atlas(k, uv):
    W, H = k['W'], k['H']
    px = uv[:, 0] * W; py = uv[:, 1] * H
    gi = np.clip((py // B).astype(int), 0, k['lab'].shape[0] - 1); gj = np.clip((px // B).astype(int), 0, k['lab'].shape[1] - 1)
    c = k['lab'][gi, gj] - 1
    if (c < 0).any():
        # Ecke auf einem Blockrand: Nachbarblock nehmen
        for dy, dx in ((0, -1), (-1, 0), (-1, -1), (0, 1), (1, 0), (1, 1), (1, -1), (-1, 1)):
            f = c < 0
            if not f.any(): break
            c[f] = k['lab'][np.clip(gi[f] + dy, 0, k['lab'].shape[0] - 1), np.clip(gj[f] + dx, 0, k['lab'].shape[1] - 1)] - 1
    c = np.maximum(c, 0)
    R = np.array(k['rects'], np.float64)[c]; O = np.array(k['ort'], np.float64)[c]
    X = O[:, 0] + (px - R[:, 0]) * k['s']
    Y = O[:, 1] + (py - R[:, 1]) * k['s']
    return np.stack([X / SEITE, Y / SEITE], 1)


netze = []      # (name, material, P, N, UV, I)
info = {}
for name, ks in sorted(teile.items()):
    for si in sorted(set(k['seite'] for k in ks)):
        tn = name + ('' if len(set(k['seite'] for k in ks)) == 1 else 'abcdefgh'[si % 8])
        kk = [k for k in ks if k['seite'] == si]
        alle = np.concatenate([k['nah']['pos'] for k in kk])
        mitte = (alle.min(0) + alle.max(0)) / 2
        info[tn] = {'mitte': [round(float(v), 2) for v in mitte], 'radius': round(float(np.linalg.norm(alle - mitte, axis=1).max()), 1), 'dreiecke': {}}
        for st in STUFEN:
            P, N, UV, I, o = [], [], [], [], 0
            for k in kk:
                if st not in k: continue
                d = k[st]
                P.append(d['pos']); N.append(d['nrm']); UV.append(uv_atlas(k, d['uv'])); I.append(d['idx'] + o); o += len(d['pos'])
            if not P: continue
            P = np.concatenate(P); N = np.concatenate(N); UV = np.concatenate(UV); I = np.concatenate(I)
            netze.append((tn + '_' + st, 'atlas%d' % si, P, N, UV, I))
            info[tn]['dreiecke'][st] = int(len(I))


def glb(pfad, netze):
    b = bytearray(); bv = []; ac = []; ms = []; nd = []; mats = []; midx = {}

    def view(d, ziel=None, stride=None):
        while len(b) % 4: b.append(0)
        v = {"buffer": 0, "byteOffset": len(b), "byteLength": len(d)}
        if ziel: v["target"] = ziel
        if stride: v["byteStride"] = stride
        b.extend(d); bv.append(v); return len(bv) - 1

    def acc(a, ct, ty, ziel, norm=False, mm=False, stride=None):
        o = {"bufferView": view(a.tobytes(), ziel, stride), "componentType": ct, "count": len(a), "type": ty}
        if norm: o["normalized"] = True
        if mm: o["min"] = a.min(0).astype(float).tolist(); o["max"] = a.max(0).astype(float).tolist()
        ac.append(o); return len(ac) - 1

    for name, mat, P, N, UV, I in netze:
        at = {"POSITION": acc(P.astype('<f4'), 5126, "VEC3", 34962, mm=True)}
        q = np.zeros((len(N), 4), np.int8); q[:, :3] = np.round(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9) * 127)
        at["NORMAL"] = acc(q, 5120, "VEC3", 34962, True, stride=4)
        at["TEXCOORD_0"] = acc(np.clip(np.round(UV * 65535), 0, 65535).astype('<u2'), 5123, "VEC2", 34962, True)
        ix = acc(I.astype('<u2').ravel(), 5123, "SCALAR", 34963) if len(P) < 65535 else acc(I.astype('<u4').ravel(), 5125, "SCALAR", 34963)
        if mat not in midx:
            midx[mat] = len(mats); mats.append({"name": mat, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.9}, "doubleSided": True, "extras": {"textur": mat + "_farbe.jpg"}})
        ms.append({"name": name, "primitives": [{"attributes": at, "indices": ix, "material": midx[mat]}]})
        nd.append({"name": name, "mesh": len(ms) - 1})
    js = {"asset": {"version": "2.0", "generator": "drift daten/duisburg/anlagen/anlagen_glb.py", "copyright": "3D-Mesh NRW 2024 (Geobasis NRW), dl-de/zero-2-0"},
          "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"], "scene": 0,
          "scenes": [{"nodes": list(range(len(nd)))}], "nodes": nd, "meshes": ms, "materials": mats, "accessors": ac, "bufferViews": bv}
    while len(b) % 4: b.append(0)
    js["buffers"] = [{"byteLength": len(b)}]
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(pfad, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(b)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\0') + bytes(b))
    return os.path.getsize(pfad)


g = glb(os.path.join(ziel, 'anlagen.glb'), netze)
summe = {st: sum(v['dreiecke'].get(st, 0) for v in info.values()) for st in STUFEN}
json.dump({'teile': info, 'seiten': len(seiten), 'dreiecke': summe, 'glb_bytes': g}, open(os.path.join(ziel, 'teile.json'), 'w'), indent=1)
print('GLB', round(g / 1e6, 2), 'MB', 'Teile', len(info), 'Dreiecke', summe)
