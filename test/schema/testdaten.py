"""Legt die Probedateien für seite.js an: testdaten.py <site-ordner>"""
import hashlib, json, os, struct, subprocess, sys, zlib
ziel = sys.argv[1]; p = lambda *x: os.path.join(ziel, *x)
def schreibe(name, daten):
    with open(p(name), 'wb') as f: f.write(daten)
block = os.urandom(1 << 20); n = 80; h = hashlib.sha256()
with open(p('gross.bin'), 'wb') as f:
    for i in range(n):
        b = block[i:] + block[:i]; h.update(b); f.write(b)
    h.update(b'Ende!'); f.write(b'Ende!')
summe = (sum(block) * n + sum(b'Ende!')) & 0xffffffff
def bild(g):
    stueck = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + stueck(b'IHDR', struct.pack('>2I5B', g, g, 8, 2, 0, 0, 0)) + stueck(b'IDAT', zlib.compress((b'\0' + bytes([200, 60, 30]) * g) * g)) + stueck(b'IEND', b'')
schreibe('probe.png', bild(4096))
subprocess.run(['sips', '-s', 'format', 'jpeg', p('probe.png'), '--out', p('probe.jpg')], check=True, stdout=subprocess.DEVNULL)
schreibe('probe.png', bild(64))
schreibe('probe.hdr', b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 32 +X 64\n' + bytes([128, 128, 128, 131]) * 2048)
pos = struct.pack('<9f', 0, 0, 0, 1, 0, 0, 0, 1, 0); uv = struct.pack('<6f', 0, 0, 1, 0, 0, 1); png = bild(64)
roh = pos + uv + png; roh += b'\0' * (-len(roh) % 4)
g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
 "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "material": 0}]}],
 "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}], "textures": [{"source": 0}], "images": [{"bufferView": 2, "mimeType": "image/png"}],
 "buffers": [{"byteLength": len(roh)}], "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 24}, {"buffer": 0, "byteOffset": 60, "byteLength": len(png)}],
 "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]}, {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"}]}
j = json.dumps(g).encode(); j += b' ' * (-len(j) % 4)
schreibe('probe.glb', struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(roh)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(roh), b'BIN\0') + roh)
schreibe('leer.wasm', b'\0asm\1\0\0\0'); schreibe('leer.txt', b''); schreibe('.versteckt', b'x'); schreibe('Grüße a.txt', b'x')
aussen = os.path.join(os.path.dirname(os.path.abspath(ziel)), 'geheim.txt')
open(aussen, 'w').write('geheim')
os.symlink(aussen, p('link.txt')); os.symlink(os.path.dirname(aussen), p('linkordner'))
schreibe('schema.html', b'<!doctype html><meta charset=utf-8><body><script type=module crossorigin src=seite.js></script>')
json.dump({"gross": n * (1 << 20) + 5, "summe": summe, "sha": h.hexdigest(), "mime": {
 "index.html": "text/html; charset=utf-8", "fpv.js": "text/javascript; charset=utf-8", "ui.css": "text/css; charset=utf-8", "erwartet.json": "application/json; charset=utf-8",
 "probe.glb": "model/gltf-binary", "probe.hdr": "image/vnd.radiance", "probe.jpg": "image/jpeg", "probe.png": "image/png", "inter.woff2": "font/woff2", "leer.wasm": "application/wasm"}}, open(p('erwartet.json'), 'w'))
