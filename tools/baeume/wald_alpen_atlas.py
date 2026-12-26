# Alpenarten an den Waldsatz anhaengen (24.12., Karte 0 "Cinque Torri"), ohne die bestehenden Arten zu aendern:
#  - impostor.webp / impostor_normal.webp: 8 Zeilen (4 Arten x 16 Felder) unten an, alte Felder aus dem verlustfreien Stand
#    ~/drift/teufelsberg/wald/impostor_voll.png (Quelle der eingecheckten Atlanten, nur gelesen); Felder je Art wie wald_atlas.py
#  - wald.glb: Netze <art>_nah/_mittel, eigenes Bild (WebP) und Material "nadel" hinten angehaengt; alte Puffer, Netze, Material bleiben byte-gleich
#  - wald.json: arten, modell, impostor (zeilen, hoehe, arten) ergaenzt
# Aufruf (Mac mini, venv): python wald_alpen_atlas.py <modellordner> <assets/wald alt> <assets/wald neu>
import numpy as np, json, os, io, struct, sys, shutil
from PIL import Image
from scipy import ndimage
MO, ALT, NEU = sys.argv[1:4]; os.makedirs(NEU, exist_ok=True)
VOLL = os.path.expanduser('~/drift/teufelsberg/wald'); ARTEN = ['laerche', 'zirbe', 'fichte', 'latsche']
EL = [4, 26, 48, 76]; KA = 256; SP = 8; QF, QN = 90, 92
FUELL = {'laerche': (.36, .60)}
def webp(img, q): o = io.BytesIO(); img.save(o, 'WEBP', quality=q, alpha_quality=100, method=6, exact=True); return o.getvalue()
def fuellen(a, art):
    lo, hi = FUELL.get(art, (.30, .55)); g = ndimage.gaussian_filter(a, 2.0); t = np.clip((g - lo) / (hi - lo), 0, 1); return np.maximum(a, t * t * (3 - 2 * t))
J0 = json.load(open(ALT + '/wald.json')); imp = J0['impostor']; alt_n = len(imp['arten']) * 16; assert imp['zeilen'] * SP >= alt_n
# ---------------------------------------------------------------- Fernbilder der Alpenarten (wie wald_atlas.py je Feld)
r = np.load(MO + '/imp_alpen.npz'); n = 16 * len(ARTEN); F = np.zeros((n // SP * KA, SP * KA, 4), np.float32); N = np.zeros((n // SP * KA, SP * KA, 3), np.float32)
for i in range(n):
    f = r[f'f{i}']; nn = r[f'n{i}']; a = f[..., 3]; al = np.maximum(a, 1e-4)[..., None]; c = f[..., :3] / al; m = nn[..., :3] / al * 2 - 1
    ix = ndimage.distance_transform_edt(a < .3, return_indices=True)[1]; c = c[ix[0], ix[1]]; m = m[ix[0], ix[1]]
    E = np.radians(EL[i // 4 % 4]); A = (i % 4) * np.pi / 2; fw = np.array([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)]); rt = np.array([np.cos(A), 0, -np.sin(A)]); up = np.cross(fw, rt)
    m = np.stack([m @ rt, m @ up, m @ fw], 2); m /= np.maximum(np.linalg.norm(m, axis=2, keepdims=True), 1e-4)
    y, x = i // SP * KA, i % SP * KA; c = np.clip(c, 0, 1); F[y:y + KA, x:x + KA, :3] = np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055)
    aa = fuellen(a, ARTEN[i // 16]); aa[[0, -1]] = 0; aa[:, [0, -1]] = 0; F[y:y + KA, x:x + KA, 3] = aa; N[y:y + KA, x:x + KA] = m * .5 + .5
neuF = (F * 255 + .5).astype(np.uint8); neuN = (N * 255 + .5).astype(np.uint8)
# ---------------------------------------------------------------- alte Felder: verlustfreier Stand, gegen die eingecheckten WebP geprueft
vf = np.asarray(Image.open(VOLL + '/impostor_voll.png').convert('RGBA')); vn = np.asarray(Image.open(VOLL + '/impostor_normal_voll.png').convert('RGB'))
cf = np.asarray(Image.open(ALT + '/impostor.webp').convert('RGBA')).astype(int); cn = np.asarray(Image.open(ALT + '/impostor_normal.webp').convert('RGB')).astype(int)
assert vf.shape == cf.shape == (imp['hoehe'], imp['breite'], 4), (vf.shape, cf.shape)
sicht = vf[..., 3] > 100
print('Quelle gegen eingecheckt: Farbe mittel', np.abs(vf[..., :3].astype(int) - cf[..., :3])[sicht].mean().round(2), 'Alpha gleich', bool((vf[..., 3] == cf[..., 3]).all()), flush=True)
# freie Felder der letzten alten Zeile? (alt_n Felder belegt). Neue Arten beginnen in einer neuen Zeile: Index = (zeilen_alt*8 // 16)...
start = imp['zeilen'] * SP; assert start % 16 == 0, 'Artindex braucht ganze 16er-Bloecke'
GF = np.vstack([vf, neuF]); GN = np.vstack([vn, neuN]); fb = Image.fromarray(GF); nb = Image.fromarray(GN)
open(NEU + '/impostor.webp', 'wb').write(webp(fb, QF)); open(NEU + '/impostor_normal.webp', 'wb').write(webp(nb, QN))
df = np.asarray(Image.open(NEU + '/impostor.webp').convert('RGBA')).astype(int); dn = np.asarray(Image.open(NEU + '/impostor_normal.webp').convert('RGB')).astype(int)
h0 = imp['hoehe']; alt_f = df[:h0]; alt_nn = dn[:h0]
pruef = {'alte_felder_farbe_mittel': float(np.abs(alt_f[..., :3] - cf[..., :3])[sicht].mean().round(3)), 'alte_felder_farbe_max': int(np.abs(alt_f[..., :3] - cf[..., :3])[sicht].max()),
         'alte_felder_alpha_gleich': bool((alt_f[..., 3] == cf[..., 3]).all()), 'alte_felder_normale_mittel': float(np.abs(alt_nn - cn)[sicht].mean().round(3)),
         'alte_felder_bytegleich_farbe': bool((alt_f == cf).all()), 'neue_felder_farbe_mittel_gegen_quelle': float(np.abs(df[h0:, :, :3] - GF[h0:, :, :3].astype(int))[GF[h0:, :, 3] > 100].mean().round(3)),
         'groesse': {'impostor.webp': os.path.getsize(NEU + '/impostor.webp'), 'impostor_normal.webp': os.path.getsize(NEU + '/impostor_normal.webp')}}
print('Atlas', fb.size, pruef, flush=True)
Image.fromarray(np.vstack([neuF])).save(MO + '/impostor_alpen.png')
# ---------------------------------------------------------------- wald.glb: anhaengen
d = open(ALT + '/wald.glb', 'rb').read(); ln = struct.unpack('<I', d[12:16])[0]; g = json.loads(d[20:20 + ln]); b0 = d[28 + ln:]
bl = struct.unpack('<I', d[20 + ln:24 + ln])[0]; b0 = d[28 + ln:28 + ln + bl]; alt_json = json.loads(d[20:20 + ln])
b = bytearray(b0)
def view(daten, ziel=None):
    while len(b) % 4: b.append(0)
    v = {"buffer": 0, "byteOffset": len(b), "byteLength": len(daten)}
    if ziel: v["target"] = ziel
    b.extend(daten); g['bufferViews'].append(v); return len(g['bufferViews']) - 1
def acc(a, ct, ty, ziel, norm=False, mm=False):
    o = {"bufferView": view(a.tobytes(), ziel), "componentType": ct, "count": len(a), "type": ty}
    if norm: o["normalized"] = True
    if mm: o["min"] = a.min(0).astype(float).tolist(); o["max"] = a.max(0).astype(float).tolist()
    g['accessors'].append(o); return len(g['accessors']) - 1
# Guete 88 (vorher 92): Die feineren Nadelkarten (CT-03) machten das Bild 1,63 statt 1,39 MB gross; damit spart gzip an wald.glb unter 15 % und der Bau
# legte es ungepackt ab (4,1 -> 5,1 MB, auch fuer den Teufelsberg). Mit 88 wieder 1,37 MB, die Deckung (Alpha) bleibt verlustfrei
atl = Image.open(MO + '/atlas_alpen.png').convert('RGBA'); bild = webp(atl, 88)
zur = np.asarray(Image.open(io.BytesIO(bild)).convert('RGBA')); print('Nadelatlas WebP', len(bild), 'Alpha gleich', bool((zur[..., 3] == np.asarray(atl)[..., 3]).all()), flush=True)
g['images'].append({"mimeType": "image/webp", "bufferView": view(bild)}); bi = len(g['images']) - 1
g['textures'].append({"sampler": 0, "extensions": {"EXT_texture_webp": {"source": bi}}}); ti = len(g['textures']) - 1
m0 = g['materials'][0]; mat = json.loads(json.dumps(m0)); mat['name'] = 'nadel'; mat['pbrMetallicRoughness']['baseColorTexture'] = {"index": ti}
g['materials'].append(mat); mi = len(g['materials']) - 1
Z = np.load(MO + '/alpen.npz'); neu_meshes = []
for art in ARTEN:
    for st in ('nah', 'mittel'):
        p, no, uv, c, i = (Z[f'{art}_{st}__{k}'] for k in range(5))
        at = {"POSITION": acc(p.astype('<f4'), 5126, "VEC3", 34962, mm=True)}
        q = np.zeros((len(no), 4), np.int8); q[:, :3] = np.round(no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9) * 127)
        k = acc(q, 5120, "VEC3", 34962, True); g['bufferViews'][g['accessors'][k]["bufferView"]]["byteStride"] = 4; at["NORMAL"] = k
        at["TEXCOORD_0"] = acc(uv.astype('<f4'), 5126, "VEC2", 34962)
        cc = np.full((len(c), 4), 255, np.uint8); cc[:, :3] = np.clip(np.round(c * 255), 0, 255); at["COLOR_0"] = acc(cc, 5121, "VEC4", 34962, True)
        ii = i.astype('<u4').ravel(); ix = acc(ii.astype('<u2') if len(p) < 65535 else ii, 5123 if len(p) < 65535 else 5125, "SCALAR", 34963)
        g['meshes'].append({"name": f'{art}_{st}', "primitives": [{"attributes": at, "indices": ix, "material": mi}]}); g['nodes'].append({"name": f'{art}_{st}', "mesh": len(g['meshes']) - 1})
        g['scenes'][0]['nodes'].append(len(g['nodes']) - 1); neu_meshes.append((f'{art}_{st}', len(ii) // 3))
while len(b) % 4: b.append(0)
g['buffers'][0]['byteLength'] = len(b)
for k in ('extensionsUsed', 'extensionsRequired'):
    if 'EXT_texture_webp' not in g.get(k, []): g[k] = g.get(k, []) + ['EXT_texture_webp']
js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
open(NEU + '/wald.glb', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(b)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(b), 0x004E4942) + bytes(b))
# Pruefung: alte Teile gleich
gleich = bytes(b[:len(b0)]) == b0 and all(g[k][:len(alt_json[k])] == alt_json[k] for k in ('meshes', 'accessors', 'bufferViews', 'materials', 'images', 'textures', 'nodes'))
print('wald.glb', os.path.getsize(ALT + '/wald.glb'), '->', os.path.getsize(NEU + '/wald.glb'), 'alte Teile byte-gleich', gleich, neu_meshes, flush=True)
# ---------------------------------------------------------------- wald.json
info = json.load(open(MO + '/info_alpen.json')); J = json.loads(json.dumps(J0))
J['arten'] = J0['arten'] + [a for a in ARTEN if a not in J0['arten']]
for a in ARTEN: J['modell'][a] = info[a]
zeilen = imp['zeilen'] + n // SP; J['impostor'].update({"hoehe": zeilen * KA, "zeilen": zeilen, "arten": imp['arten'] + ARTEN})
J['alpen'] = {"arten": ARTEN, "material": "nadel", "hinweis": "Alpenarten (24.12., Karte Cinque Torri, tools/baeume/wald_alpen.py): Nadelbaeume mit Quirlen und gezeichneten Nadelkarten, eigenes Bild und Material 'nadel' in wald.glb. "
              "latsche = Bergkiefer als Krummholz (Unterholz-Budget nah <= 800, mittel <= 200; im Modell schmal, die Instanz macht sie bis 1,7-mal so breit). Fernbilder Zeilen " + f"{imp['zeilen']}-{zeilen - 1}" + ". "
              "Farben im Bild fertig (Nachbesserung CT-03, 24.12.): daten/cinque/laerche_ton.py toent diesen Satz nicht mehr nach (nachtoenen false).",
              "nachtoenen": False}
J['quellen'] = J0['quellen'] + ["Alpenarten: Rinde Poly Haven (CC0) pine_bark, bark_brown_02, bark_willow_02, knotted_pine_bark; Nadeln und Wuchs erzeugt (tools/baeume/wald_alpen.py), nicht nach einem bestimmten Baum"]
json.dump(J, open(NEU + '/wald.json', 'w'), indent=1, ensure_ascii=False)
alt_gleich = all(J['modell'][k] == v for k, v in J0['modell'].items()) and J['impostor']['arten'][:len(imp['arten'])] == imp['arten']
pruef.update({'wald_glb_alt_gleich': gleich, 'wald_json_alt_gleich': alt_gleich, 'neue_netze': neu_meshes, 'zeilen': zeilen})
json.dump(pruef, open(MO + '/pruef_anhaengen.json', 'w'), indent=1); print('wald.json', J['arten'], 'zeilen', zeilen, 'alt gleich', alt_gleich)
