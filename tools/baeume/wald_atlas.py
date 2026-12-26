# Waldsatz fertigstellen: Impostor-Atlas (Farbe + Normale) fuer elf Arten aus imp.npz (wald_impostor.py), Laubatlas in wald.glb als WebP,
# wald.json. Muster: tools/baeume/daten.py und klein.py (Berlin, dort unveraendert).
# 23.12.: Kronenloecher im Fernbild gefuellt (Deckung aus der geglaetteten Deckung, Birke lockerer), Farbe in die leeren Flaechen ausgeweitet
# und beim WebP erhalten (exact), damit die Krone auch in den kleinen Mip-Stufen, die das Spiel selbst rechnet, deckt und nicht weiss ausblutet.
# Aufruf (Mac mini, venv): python wald_atlas.py [zielordner]   (Standard ~/drift/teufelsberg/wald/assets/wald)
import numpy as np, json, os, io, struct, sys
from PIL import Image
from scipy import ndimage
B = os.path.expanduser('~/drift/teufelsberg/wald'); MO = B + '/modell'; OUT = sys.argv[1] if len(sys.argv) > 1 else B + '/assets/wald'; os.makedirs(OUT, exist_ok=True)
ARTEN = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel', 'strauch', 'jungbaum', 'farn', 'altkiefer']   # Modelle in wald.glb
ARTEN7 = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel', 'ahorn', 'linde', 'strauch', 'jungbaum', 'farn', 'altkiefer']   # Atlas = baeume.json arten
FUELL = {'birke': (.50, .72), 'farn': (.42, .64)}   # Schwellen der geglaetteten Deckung, ab der Loecher in der Krone gefuellt werden (Vorgabe .30/.55)
EL = [4, 26, 48, 76]; KA = 256; SP = 8; QF, QN = 90, 92   # WebP-Qualitaet Farbe/Normale (Alpha verlustfrei)

def webp(img, q):
    o = io.BytesIO(); img.save(o, 'WEBP', quality=q, alpha_quality=100, method=6, exact=True); return o.getvalue()
def fuellen(a, art):
    lo, hi = FUELL.get(art, (.30, .55)); g = ndimage.gaussian_filter(a, 2.0); t = np.clip((g - lo) / (hi - lo), 0, 1); return np.maximum(a, t * t * (3 - 2 * t))

# ---------------------------------------------------------------- Impostor-Atlas
r = np.load(B + '/imp.npz'); n = 16 * len(ARTEN7); ZE = (n + SP - 1) // SP
F = np.zeros((ZE * KA, SP * KA, 4), np.float32); N = np.zeros((ZE * KA, SP * KA, 3), np.float32)
for i in range(n):
    f = r[f'f{i}']; nn = r[f'n{i}']; a = f[..., 3]; al = np.maximum(a, 1e-4)[..., None]; c = f[..., :3] / al; m = nn[..., :3] / al * 2 - 1
    ix = ndimage.distance_transform_edt(a < .3, return_indices=True)[1]; c = c[ix[0], ix[1]]; m = m[ix[0], ix[1]]
    E = np.radians(EL[i // 4 % 4]); A = (i % 4) * np.pi / 2; fw = np.array([np.cos(E) * np.sin(A), np.sin(E), np.cos(E) * np.cos(A)]); rt = np.array([np.cos(A), 0, -np.sin(A)]); up = np.cross(fw, rt)
    m = np.stack([m @ rt, m @ up, m @ fw], 2); m /= np.maximum(np.linalg.norm(m, axis=2, keepdims=True), 1e-4)
    y, x = i // SP * KA, i % SP * KA; c = np.clip(c, 0, 1); F[y:y + KA, x:x + KA, :3] = np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055)
    aa = fuellen(a, ARTEN7[i // 16]); aa[[0, -1]] = 0; aa[:, [0, -1]] = 0; F[y:y + KA, x:x + KA, 3] = aa; N[y:y + KA, x:x + KA] = m * .5 + .5
fb = Image.fromarray((F * 255 + .5).astype(np.uint8)); nb = Image.fromarray((N * 255 + .5).astype(np.uint8))
fb.save(B + '/impostor_voll.png'); nb.save(B + '/impostor_normal_voll.png')
open(OUT + '/impostor.webp', 'wb').write(webp(fb, QF)); open(OUT + '/impostor_normal.webp', 'wb').write(webp(nb, QN))
chk = np.asarray(Image.open(OUT + '/impostor.webp').convert('RGBA')).astype(float); orig = np.asarray(fb).astype(float); sichtbar = orig[..., 3] > 100
print('Impostor', fb.size, 'Farbe', os.path.getsize(OUT + '/impostor.webp'), 'Normale', os.path.getsize(OUT + '/impostor_normal.webp'),
      'Abw. Farbe (sichtbar) mittel', np.abs(chk[..., :3] - orig[..., :3])[sichtbar].mean().round(2), 'Alpha max', np.abs(chk[..., 3] - orig[..., 3]).max())

# ---------------------------------------------------------------- wald.glb: Laubatlas als WebP (EXT_texture_webp, wie Berlin nach klein.py)
d = open(MO + '/wald.glb', 'rb').read(); ln = struct.unpack('<I', d[12:16])[0]; g = json.loads(d[20:20 + ln]); bin_ = d[28 + ln:]
if g['images'][0]['mimeType'] == 'image/png':
    neu = bytearray(); bild = g['images'][0]['bufferView']
    for i, v in enumerate(g['bufferViews']):
        t = bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        if i == bild:
            im = Image.open(io.BytesIO(t)).convert('RGBA'); t = webp(im, 92)
            zur = np.asarray(Image.open(io.BytesIO(t)).convert('RGBA')).astype(int); a0 = np.asarray(im).astype(int)
            print('Laubatlas', len(bin_[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]), '->', len(t), 'Alpha gleich', bool((zur[..., 3] == a0[..., 3]).all()))
        neu += b'\0' * (-len(neu) % 4); v['byteOffset'] = len(neu); v['byteLength'] = len(t); neu += t
    neu += b'\0' * (-len(neu) % 4); g['buffers'][0]['byteLength'] = len(neu); g['images'][0]['mimeType'] = 'image/webp'
    for t in g['textures']: t['extensions'] = {'EXT_texture_webp': {'source': t.pop('source')}}
    for k in ('extensionsUsed', 'extensionsRequired'): g[k] = g.get(k, []) + ['EXT_texture_webp']
    g['asset']['generator'] = 'drift-teufelsberg wald_arten.py'
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    open(OUT + '/wald.glb', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(neu)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(neu), 0x004E4942) + neu)
for m in g['meshes']:
    acc = g['accessors'][m['primitives'][0]['indices']]; print(' ', m['name'], acc['count'] // 3, 'Dreiecke')

# ---------------------------------------------------------------- wald.json
info = json.load(open(MO + '/info.json'))
# ahorn/linde (Berliner Modelle, unveraendert): krone nach derselben Regel wie die Waldarten (flaechengleiche Kronenhuelle / 1,3)
from scipy.spatial import ConvexHull
Zb = np.load(MO + '/netze_berlin.npz')
for a_, kb_ in (('ahorn', .18), ('linde', .17)):
    v = Zb[a_ + '_nah__0']; hl = ConvexHull(v[v[:, 1] > .2][:, [0, 2]]); kae = 2 * np.sqrt(hl.volume / np.pi)
    info[a_] = {'krone': round(float(kae / 1.3), 3), 'krone_huelle': round(float(kae), 3), 'krone_berlin': {'ahorn': .795, 'linde': .726}[a_], 'kronenansatz': kb_}
plan = {"arten": ARTEN, "modell": info, "modell_hinweis": "Werte fuer alle Arten der Karte Teufelsberg (Baeume, Altkiefer, Unterholz). krone = flaechengleicher Durchmesser der Kronenhuelle (Draufsicht) / 1,3 (Hoehe 1); breite() in src/berlin.js zeichnet die Krone damit 1,3-mal so breit wie die gemessene Kronenflaeche, das Kronendach deckt dann wie im Luftbild. kronenansatz = Anteil der Hoehe. Fuer ahorn und linde auf dem Teufelsberg diese Werte statt baeume/baeume.json nehmen.",
        "impostor": {"datei": "impostor.webp", "normal": "impostor_normal.webp", "breite": SP * KA, "hoehe": ZE * KA, "spalten": SP, "zeilen": ZE, "kachel_px": KA, "rahmen_m": 1.14, "mitte_y": .5,
                     "elevationen_grad": EL, "azimute_grad": [0, 90, 180, 270], "arten": ARTEN7,
                     "index": "art*16+elevation*4+azimut; art = Index in impostor.arten (gleich artIndex in assets/teufelsberg/baeume.json); Spalte=index%8, Zeile=floor(index/8) von oben"},
        "mitbenutzt": {"datei": "../baeume/baeume.glb", "arten": ["ahorn", "linde"],
                       "hinweis": "Modelle ahorn_nah/_mittel und linde_nah/_mittel aus Berlins baeume.glb (unveraendert); ihre Fernbilder stehen in diesem Atlas (Zeilen 10-13)"},
        "unterholz": {"arten": ["strauch", "jungbaum", "farn"], "hinweis": "Unterholz (23.12.): gleiche Form wie Baeume (baeume.json arten/instanzen, Modelle <art>_nah/_mittel, Atlaszeilen); nah <= 800, mittel <= 200 Dreiecke. farn ohne Holz (Rosette aus Wedeln), krone = Durchmesser der Rosette."},
        "quellen": ["Rinde: Poly Haven (CC0) pine_bark, jolcham_oak_bark_01, bark_willow_02, bark_brown_02; Birkenrinde erzeugt",
                    "Laub, Nadeln, Verzweigung: erzeugt (tools/baeume/wald_blatt.py, wald_arten.py), nicht nach einem bestimmten Baum"]}
json.dump(plan, open(OUT + '/wald.json', 'w'), indent=1, ensure_ascii=False)
print({f: os.path.getsize(OUT + '/' + f) for f in sorted(os.listdir(OUT))})
