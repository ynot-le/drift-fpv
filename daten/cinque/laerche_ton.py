# Lärchen im gemeinsamen Waldsatz dunkler und weniger gelb (Zusammenbau Cinque Torri, 24.12.2026).
# Im Spiel standen die Lärchen hellgelbgrün wie Neonfarbe vor den Türmen (Pilotenblicke 04, 13, 17 Start Rifugio Cinque Torri); echte Lärchen sind Ende Juli
# frisch hellgrün, aber deutlich satter. Das Skript multipliziert die Nadelkarten der Lärche im Nadelbild von wald.glb (Bild 1, Material „nadel“, nur
# Lärche, Zirbe, Fichte, Latsche, also nur Cinque Torri) und die Zeilen der Lärche im Baumbildatlas impostor.webp (nur Cinque Torri nutzt den Waldatlas,
# baumbilder 'wald') mit TON. Rinde, die übrigen Arten und Bild 0 (Laubbäume, auch Teufelsberg) bleiben unberührt; Bild 0 behält seine Bytes.
# Idempotent: Die Lieferung des Bausteins Wald liegt unverändert unter ~/drift/roh/cinque/zusammenbau/wald_vorher/ und ist die Quelle; getoent.json dort
# merkt sich die SHA-1 der getönten Dateien. Hat der Baustein Wald eine Datei neu gebaut (SHA-1 weder getönt noch bekannt), wird sie die neue Quelle.
# Ab der Nachbesserung CT-03 (24.12. früh) überholt: wald_alpen.py zeichnet die Lärchen gleich in der richtigen Farbe, das Skript bricht dann ab (alpen.nachtoenen).
# Aufruf (Mac mini, im Arbeitsbaum): ~/drift/venv/bin/python -I daten/cinque/laerche_ton.py [assets/wald]
import hashlib, io, json, os, shutil, struct, sys
import numpy as np
from PIL import Image

TON = np.array([0.74, 0.84, 0.92])   # je Kanal im sRGB-Wert: im Bild etwa 26 % weniger Rot, 16 % weniger Grün, 8 % weniger Blau
GUETE = 92                            # WebP verlustbehaftet wie geliefert (VP8 + ALPH)
ORDNER = sys.argv[1] if len(sys.argv) > 1 else 'assets/wald'
VORHER = os.path.expanduser('~/drift/roh/cinque/zusammenbau/wald_vorher')


def sha(pfad):
    return hashlib.sha1(open(pfad, 'rb').read()).hexdigest()


def sichern():
    os.makedirs(VORHER, exist_ok=True)
    marke = os.path.join(VORHER, 'getoent.json'); getoent = json.load(open(marke)) if os.path.exists(marke) else None
    neu = False
    for n in ('wald.glb', 'impostor.webp'):
        hier, dort = os.path.join(ORDNER, n), os.path.join(VORHER, n)
        # neue Quelle: noch keine Kopie, oder die Datei im Waldsatz ist weder die getönte noch die gesicherte (neu gebaut)
        if not os.path.exists(dort) or (getoent is not None and sha(hier) not in (getoent.get(n), sha(dort))):
            shutil.copy2(hier, dort); neu = True; print(n, 'als neue Quelle gesichert')
    if neu or not os.path.exists(os.path.join(VORHER, 'wald.json')):
        shutil.copy2(os.path.join(ORDNER, 'wald.json'), os.path.join(VORHER, 'wald.json'))


def merken():
    json.dump({n: sha(os.path.join(ORDNER, n)) for n in ('wald.glb', 'impostor.webp')}, open(os.path.join(VORHER, 'getoent.json'), 'w'), indent=1)


def glb_lesen(pfad):
    b = open(pfad, 'rb').read()
    assert b[:4] == b'glTF'
    lj = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + lj])
    lb = struct.unpack('<I', b[20 + lj:24 + lj])[0]
    return j, b[28 + lj:28 + lj + lb]


def glb_schreiben(pfad, j, ansichten):
    # Pufferansichten in der alten Reihenfolge neu hintereinanderlegen (Grenzen auf 4 Byte), Puffer 0 neu messen
    teile, pos = [], 0
    for i, bv in enumerate(j['bufferViews']):
        d = ansichten[i]
        rest = (-pos) % 4
        if rest: teile.append(b'\0' * rest); pos += rest
        bv['byteOffset'] = pos; bv['byteLength'] = len(d)
        teile.append(d); pos += len(d)
    rest = (-pos) % 4
    if rest: teile.append(b'\0' * rest); pos += rest
    j['buffers'][0]['byteLength'] = pos
    binaer = b''.join(teile)
    js = json.dumps(j, separators=(',', ':'), ensure_ascii=False).encode('utf8')
    js += b' ' * ((-len(js)) % 4)
    gesamt = 12 + 8 + len(js) + 8 + len(binaer)
    with open(pfad, 'wb') as f:
        f.write(b'glTF' + struct.pack('<II', 2, gesamt))
        f.write(struct.pack('<I', len(js)) + b'JSON' + js)
        f.write(struct.pack('<I', len(binaer)) + b'BIN\0' + binaer)


def zugriff(j, binaer, i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    dt = np.dtype({5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[a['componentType']])
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); st = bv.get('byteStride', 0) or n * dt.itemsize
    roh = np.frombuffer(binaer, np.uint8, a['count'] * st, off).reshape(a['count'], st)[:, :n * dt.itemsize].copy()
    x = roh.view(dt).reshape(a['count'], n).astype(np.float64)
    if a.get('normalized') and dt != np.float32: x /= np.iinfo(dt).max
    return x


def webp(bild):
    puffer = io.BytesIO(); bild.save(puffer, 'WEBP', quality=GUETE, method=6, exact=True); return puffer.getvalue()


def toenen(rgba, maske):
    a = rgba.astype(np.float64)
    a[..., :3][maske] = np.clip(a[..., :3][maske] * TON, 0, 255)
    return np.round(a).astype(np.uint8)


def nadelbild():
    j, binaer = glb_lesen(os.path.join(VORHER, 'wald.glb'))
    mat = [i for i, m in enumerate(j['materials']) if m.get('name') == 'nadel']; assert len(mat) == 1, 'Material nadel fehlt'
    tex = j['materials'][mat[0]]['pbrMetallicRoughness']['baseColorTexture']['index']
    bildnr = j['textures'][tex]['extensions']['EXT_texture_webp']['source']
    bv = j['bufferViews'][j['images'][bildnr]['bufferView']]
    bild = Image.open(io.BytesIO(binaer[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']])).convert('RGBA')
    A = np.asarray(bild); H, W = A.shape[:2]
    # Fläche der Lärche: Dreiecke der Netze laerche_* (UV wie glTF, v = 0 oben); nur die Nadelkarten links (u < 0,6), nicht der Rindenstreifen
    maske = np.zeros((H, W), bool)
    for n in j['nodes']:
        if 'mesh' not in n or not n.get('name', '').startswith('laerche_'): continue
        for p in j['meshes'][n['mesh']]['primitives']:
            if p.get('material') != mat[0]: continue
            uv = zugriff(j, binaer, p['attributes']['TEXCOORD_0'])
            ix = zugriff(j, binaer, p['indices']).astype(int).ravel()
            for t in ix.reshape(-1, 3):
                q = uv[t]
                if q[:, 0].max() >= 0.6 or q[:, 1].max() > 1: continue
                x0, y0 = q.min(0); x1, y1 = q.max(0)
                maske[int(y0 * H):int(np.ceil(y1 * H)) + 1, int(x0 * W):int(np.ceil(x1 * W)) + 1] = True
    maske &= A[..., 3] > 0
    neu = webp(Image.fromarray(toenen(A, maske), 'RGBA')); vorher = bv['byteLength']
    ansichten = []
    for i, b in enumerate(j['bufferViews']):
        o = b.get('byteOffset', 0); ansichten.append(neu if i == j['images'][bildnr]['bufferView'] else binaer[o:o + b['byteLength']])
    glb_schreiben(os.path.join(ORDNER, 'wald.glb'), j, ansichten)
    print('wald.glb: Nadelbild', W, 'x', H, 'Lärche', int(maske.sum()), 'Bildpunkte getönt,', vorher, '->', len(neu), 'Bytes')


def atlas():
    imp = json.load(open(os.path.join(VORHER, 'wald.json')))['impostor']
    arten = [a['name'] if isinstance(a, dict) else a for a in imp['arten']]
    k = arten.index('laerche'); je = len(imp['elevationen_grad']) * len(imp['azimute_grad']); px = imp['kachel_px']; sp = imp['spalten']
    bild = Image.open(os.path.join(VORHER, imp['datei'])).convert('RGBA'); A = np.asarray(bild)
    maske = np.zeros(A.shape[:2], bool)
    for i in range(k * je, (k + 1) * je):
        z, s = divmod(i, sp); maske[z * px:(z + 1) * px, s * px:(s + 1) * px] = True
    maske &= A[..., 3] > 0
    neu = webp(Image.fromarray(toenen(A, maske), 'RGBA'))
    open(os.path.join(ORDNER, imp['datei']), 'wb').write(neu)
    print(imp['datei'] + ': Lärche Kacheln', k * je, '…', (k + 1) * je - 1, int(maske.sum()), 'Bildpunkte getönt,', os.path.getsize(os.path.join(VORHER, imp['datei'])), '->', len(neu), 'Bytes')


if __name__ == '__main__':
    # Seit der Nachbesserung CT-03 (24.12. früh) bringt tools/baeume/wald_alpen.py die Lärchenfarbe fertig mit (entsättigt, im Spiel gemessen);
    # wald.json trägt dann alpen.nachtoenen = false. Nachtönen würde sie ein zweites Mal abdunkeln, und nadelbild() schriebe den alten Stand zurück.
    if json.load(open(os.path.join(ORDNER, 'wald.json'))).get('alpen', {}).get('nachtoenen') is False:
        print('wald.json: alpen.nachtoenen = false, Farben schon im Bild, nichts zu tun'); sys.exit(0)
    sichern(); nadelbild(); atlas(); merken()
