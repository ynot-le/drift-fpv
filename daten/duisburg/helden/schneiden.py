# Heldenbauten Duisburg-Nord: Fotonetz (assets/duisburg/anlagen/) in den Grundrissen der Helden ausschneiden – Offline-Fassung von fotonetzSchneiden
# (src/karten/duisburg_helden.js). Gestrichen werden Dreiecke, deren Schwerpunkt im Umriss und zwischen y0 und y1 liegt, Prismen (Mitte des Umrisses,
# Höhenmitte) und landbare Flächen der Anlagen. Alles andere bleibt Byte für Byte, nur die Indexdaten geänderter Primitive werden neu geschrieben.
# Aufruf: python -I schneiden.py <anlagen-ordner> <helden.json> <ziel-ordner>      (Ziel darf nicht der Anlagen-Ordner sein; nichts wird überschrieben)
# Läuft auf jeder späteren anlagen.glb erneut (gleiche Formate: glTF 2.0, Netze ohne Knotentransformation oder mit translation/scale/matrix).
import sys, json, struct
from pathlib import Path
import numpy as np

quelle, helden, ziel = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
assert quelle.resolve() != ziel.resolve(), 'Ziel muss ein eigener Ordner sein'
ziel.mkdir(parents=True, exist_ok=True)
zonen = []
for z in json.load(open(helden)).get('grundrisse', []):
    u = np.asarray(z['umriss'], float)
    zonen.append((u, z.get('y0', -1e9), z.get('y1', 1e9), u[:, 0].min(), u[:, 0].max(), u[:, 1].min(), u[:, 1].max(), z.get('name', '')))

def drin(x, y, z):
    """Vektorisiert: welche Punkte liegen in einer Zone (Gerade-ungerade-Regel)."""
    aus = np.zeros(len(x), bool)
    for (u, y0, y1, x0, x1, z0, z1, _) in zonen:
        m = (x >= x0) & (x <= x1) & (z >= z0) & (z <= z1) & (y >= y0) & (y <= y1)
        if not m.any(): continue
        xi, zi, inn = x[m], z[m], np.zeros(m.sum(), bool)
        for i in range(len(u)):
            a, b = u[i], u[i - 1]
            k = (a[1] > zi) != (b[1] > zi)
            with np.errstate(divide='ignore', invalid='ignore'):
                xs = (b[0] - a[0]) * (zi - a[1]) / (b[1] - a[1]) + a[0]
            inn ^= k & (xi < xs)
        aus[np.where(m)[0][inn]] = True
    return aus

# ---------------------------------------------------------------- GLB
roh = (quelle / 'anlagen.glb').read_bytes()
assert struct.unpack_from('<I', roh, 0)[0] == 0x46546C67
lj = struct.unpack_from('<I', roh, 12)[0]; gl = json.loads(roh[20:20 + lj]); lb = struct.unpack_from('<I', roh, 20 + lj)[0]; BIN = roh[28 + lj:28 + lj + lb]
TYP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
ANZ = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def lesen(i):
    a = gl['accessors'][i]; v = gl['bufferViews'][a['bufferView']]; dt = np.dtype(TYP[a['componentType']]); n = ANZ[a['type']]
    o = v.get('byteOffset', 0) + a.get('byteOffset', 0); st = v.get('byteStride', dt.itemsize * n)
    roh_ = np.frombuffer(BIN, np.uint8, count=st * (a['count'] - 1) + dt.itemsize * n, offset=o)
    out = np.lib.stride_tricks.as_strided(roh_.view(np.uint8), shape=(a['count'], dt.itemsize * n), strides=(st, 1)).copy().view(dt).reshape(a['count'], n)
    if a.get('normalized') and dt.kind in 'iu': out = out.astype(np.float32) / np.iinfo(dt).max
    return out
def matrix(nd):
    if 'matrix' in nd: return np.asarray(nd['matrix'], float).reshape(4, 4).T
    M = np.eye(4); t = nd.get('translation', [0, 0, 0]); s = nd.get('scale', [1, 1, 1]); q = nd.get('rotation', [0, 0, 0, 1])
    x, y, z, w = q; R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M[:3, :3] = R * np.asarray(s); M[:3, 3] = t; return M
# Weltmatrix je Netz (Szenenbaum ablaufen)
welt = {}
def ablaufen(i, M):
    nd = gl['nodes'][i]; M = M @ matrix(nd)
    if 'mesh' in nd: welt.setdefault(nd['mesh'], M)
    for c in nd.get('children', []): ablaufen(c, M)
for s in gl.get('scenes', [{'nodes': list(range(len(gl['nodes'])))}]):
    for i in s['nodes']: ablaufen(i, np.eye(4))
neu_idx = {}                                    # Accessor der Indizes → neue Indexdaten
weg_dreiecke = alle_dreiecke = 0
for mi, mesh in enumerate(gl['meshes']):
    M = welt.get(mi, np.eye(4))
    for pr in mesh['primitives']:
        if pr.get('mode', 4) != 4: continue
        P = lesen(pr['attributes']['POSITION']).astype(np.float64); P = P @ M[:3, :3].T + M[:3, 3]
        F = lesen(pr['indices']).reshape(-1, 3) if 'indices' in pr else np.arange(len(P)).reshape(-1, 3)
        c = P[F].mean(1); weg = drin(c[:, 0], c[:, 1], c[:, 2]); alle_dreiecke += len(F)
        if not weg.any(): continue
        weg_dreiecke += int(weg.sum()); bleibt = F[~weg].reshape(-1)
        dt = np.uint16 if len(P) < 65536 else np.uint32
        if 'indices' not in pr:
            gl['accessors'].append({'bufferView': None, 'componentType': 5123 if dt == np.uint16 else 5125, 'count': 0, 'type': 'SCALAR'}); pr['indices'] = len(gl['accessors']) - 1
        neu_idx.setdefault(pr['indices'], []).append(bleibt.astype(dt))
# Neues BIN: alle Pufferansichten in alter Reihenfolge, Indexdaten geänderter Primitive neu (eigene Ansicht, angehängt)
teile, ansichten = bytearray(), []
for v in gl['bufferViews']:
    while len(teile) % 4: teile.append(0)
    o = v.get('byteOffset', 0); stueck = BIN[o:o + v['byteLength']]; v2 = dict(v); v2['byteOffset'] = len(teile); teile.extend(stueck); ansichten.append(v2)
for ai, liste in neu_idx.items():
    daten = np.concatenate(liste); a = gl['accessors'][ai]
    while len(teile) % 4: teile.append(0)
    ansichten.append({'buffer': 0, 'byteOffset': len(teile), 'byteLength': daten.nbytes, 'target': 34963}); teile.extend(daten.tobytes())
    a.update({'bufferView': len(ansichten) - 1, 'byteOffset': 0, 'count': int(daten.size), 'componentType': 5123 if daten.dtype == np.uint16 else 5125}); a.pop('min', None); a.pop('max', None)
while len(teile) % 4: teile.append(0)
gl['bufferViews'] = ansichten; gl['buffers'] = [{'byteLength': len(teile)}]
# Nicht mehr benutzte alte Indexansichten bleiben als tote Bytes stehen, wenn sie geteilt waren; sonst leeren wir sie (Größe sparen)
benutzt = {a.get('bufferView') for a in gl['accessors']} | {im.get('bufferView') for im in gl.get('images', [])}
for i, v in enumerate(ansichten):
    if i not in benutzt: v['byteLength'] = 0
js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
# Tote Ansichten wirklich entfernen: BIN neu zusammensetzen ohne Bytes der leeren Ansichten
alt = bytes(teile); teile2 = bytearray()
for v in ansichten:
    while len(teile2) % 4: teile2.append(0)
    o = v['byteOffset']; v['byteOffset'] = len(teile2); teile2.extend(alt[o:o + v['byteLength']])
while len(teile2) % 4: teile2.append(0)
gl['buffers'] = [{'byteLength': len(teile2)}]
js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
with open(ziel / 'anlagen.glb', 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(teile2))); f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(teile2), 0x004E4942)); f.write(teile2)

# ---------------------------------------------------------------- Prismen und landbare Flächen
bericht = {'dreiecke': [weg_dreiecke, alle_dreiecke]}
def mitte(p): p = np.asarray(p, float); return p[:, 0].mean(), p[:, 1].mean()
if (quelle / 'kollision.json').exists():
    k = json.load(open(quelle / 'kollision.json'))
    c = np.array([[*mitte(e[0]), (e[1] + e[2]) / 2] for e in k]); weg = drin(c[:, 0], c[:, 2], c[:, 1])
    json.dump([e for e, w in zip(k, weg) if not w], open(ziel / 'kollision.json', 'w'), separators=(',', ':'), ensure_ascii=False); bericht['prismen'] = [int(weg.sum()), len(k)]
for datei in ('flaechen.json', 'landbar.json'):
    if not (quelle / datei).exists(): continue
    f = json.load(open(quelle / datei)); liste = f if isinstance(f, list) else f.get('flaechen', [])
    def lage(e): return (e['umriss'], e['y']) if isinstance(e, dict) else (e[0], e[1])
    c = np.array([[*mitte(lage(e)[0]), lage(e)[1]] for e in liste]) if liste else np.zeros((0, 3))
    weg = drin(c[:, 0], c[:, 2], c[:, 1]) if len(c) else np.zeros(0, bool)
    rest = [e for e, w in zip(liste, weg) if not w]
    json.dump(rest if isinstance(f, list) else {**f, 'flaechen': rest}, open(ziel / datei, 'w'), separators=(',', ':'), ensure_ascii=False); bericht[datei] = [int(weg.sum()), len(liste)]
json.dump(bericht, open(ziel / 'schnitt_bericht.json', 'w'), indent=1)
print('geschnitten', bericht, 'GLB', round((ziel / 'anlagen.glb').stat().st_size / 1e6, 2), 'MB')
