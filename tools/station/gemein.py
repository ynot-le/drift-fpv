# Gemeinsame Helfer fuer den Baustein Station (Teufelsberg): Netz, GLB-Schreiber, Panorama-Projektion.
# Spielkoordinaten: x = E - 380600, z = 5817750 - N, y = NHN - 30,6 (Gitternord, keine Drehung).
# Azimut = Grad von Nord im Uhrzeigersinn; Richtung (sin az, -cos az) in (x, z).
import json, struct, os, math
import numpy as np

ROOT = os.path.expanduser('~/drift/teufelsberg/station')
OUT = ROOT + '/out'          # fertige Assets -> assets/teufelsberg/station/
FOTOS = ROOT + '/fotos'


def spiel(E, N, H):
    return (E - 380600.0, H - 30.6, 5817750.0 - N)


def azvec(az):
    """Azimut (Grad) -> Einheitsvektor (x, z)."""
    a = np.radians(az)
    return np.array([np.sin(a), -np.cos(a)])


# ---------------------------------------------------------------- Netz
class Netz:
    """Sammelt Dreiecke: Positionen, Normalen, UV (glTF: v=0 oben), Farbe (Faktor, 1 = unveraendert)."""

    def __init__(self, name):
        self.name = name
        self.P, self.N, self.UV, self.C, self.I = [], [], [], [], []
        self.nv = 0

    def add(self, P, N, UV, I, C=None):
        P = np.asarray(P, np.float64).reshape(-1, 3)
        N = np.asarray(N, np.float64).reshape(-1, 3)
        UV = np.asarray(UV, np.float64).reshape(-1, 2)
        I = np.asarray(I, np.int64).reshape(-1, 3)
        if C is None:
            C = np.ones((len(P), 3))
        C = np.broadcast_to(np.asarray(C, np.float64), (len(P), 3)).copy() if np.ndim(C) <= 1 else np.asarray(C, np.float64)
        assert len(N) == len(P) == len(UV) == len(C)
        self.P.append(P); self.N.append(N); self.UV.append(UV); self.C.append(C); self.I.append(I + self.nv)
        self.nv += len(P)

    def tris_flach(self, T, UV, C=None, soll=None):
        """T: (n,3,3) Dreiecke, UV: (n,3,2), C: (n,3) Faktor je Dreieck oder (3,), soll: (n,3) gewuenschte
        Normalenrichtung (Wicklung wird danach gedreht). Flache Normalen."""
        T = np.array(T, np.float64).reshape(-1, 3, 3); UV = np.array(UV, np.float64).reshape(-1, 3, 2)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        if soll is not None:
            soll = np.broadcast_to(np.asarray(soll, np.float64), n.shape)
            flip = (n * soll).sum(1) < 0
            T[flip] = T[flip][:, ::-1]; UV[flip] = UV[flip][:, ::-1]; n[flip] *= -1
        l = np.linalg.norm(n, axis=1, keepdims=True)
        ok = l[:, 0] > 1e-10
        if C is not None:
            C = np.asarray(C, np.float64)
            C = C[ok] if (C.ndim > 1 and len(C) == len(T)) else np.broadcast_to(C.reshape(-1)[:3], (int(ok.sum()), 3))
        T = T[ok]; n = n[ok] / l[ok]; UV = UV[ok]
        k = len(T)
        if not k:
            return
        CC = None if C is None else np.repeat(np.asarray(C).reshape(-1, 3), 3, axis=0)
        self.add(T.reshape(-1, 3), np.repeat(n, 3, axis=0), UV.reshape(-1, 2), np.arange(3 * k).reshape(-1, 3), CC)

    def quads_flach(self, Q, UV, C=None, soll=None):
        """Q: (n,4,3) Vierecke a,b,c,d (Umlauf); UV (n,4,2); soll wie tris_flach."""
        Q = np.asarray(Q, np.float64).reshape(-1, 4, 3); UV = np.asarray(UV, np.float64).reshape(-1, 4, 2)
        T = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]], axis=0)
        U = np.concatenate([UV[:, [0, 1, 2]], UV[:, [0, 2, 3]]], axis=0)
        if C is not None and np.ndim(C) > 1:
            C = np.concatenate([C, C], axis=0)
        if soll is not None and np.ndim(soll) > 1 and len(soll) == len(Q):
            soll = np.concatenate([soll, soll], axis=0)
        self.tris_flach(T, U, C, soll)

    @property
    def ntri(self):
        return int(sum(len(i) for i in self.I))

    def arrays(self):
        if not self.P:
            return None
        return (np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.UV),
                np.concatenate(self.C), np.concatenate(self.I))


# ---------------------------------------------------------------- GLB
def glb_schreiben(pfad, netze, materialien, extras=None):
    """netze: Liste von Netz; materialien: {netzname: materialdict}. Keine Bilder (Texturen liegen als JPG daneben).
    Normale int8 normalisiert (KHR_mesh_quantization), UV float, COLOR_0 uint8 normalisiert (255 = Faktor 1)."""
    b = bytearray(); bv = []; ac = []; ms = []; nd = []; mats = []; matidx = {}

    def view(d, ziel=None, stride=None):
        while len(b) % 4:
            b.append(0)
        v = {"buffer": 0, "byteOffset": len(b), "byteLength": len(d)}
        if ziel: v["target"] = ziel
        if stride: v["byteStride"] = stride
        b.extend(d); bv.append(v); return len(bv) - 1

    def acc(a, ct, ty, ziel, norm=False, mm=False, stride=None):
        o = {"bufferView": view(a.tobytes(), ziel, stride), "componentType": ct, "count": len(a), "type": ty}
        if norm: o["normalized"] = True
        if mm:
            o["min"] = a.min(0).astype(float).tolist(); o["max"] = a.max(0).astype(float).tolist()
        ac.append(o); return len(ac) - 1

    for netz in netze:
        arr = netz.arrays()
        if arr is None:
            continue
        p, no, uv, c, ii = arr
        at = {"POSITION": acc(p.astype('<f4'), 5126, "VEC3", 34962, mm=True)}
        q = np.zeros((len(no), 4), np.int8)
        q[:, :3] = np.round(no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9) * 127)
        at["NORMAL"] = acc(q, 5120, "VEC3", 34962, True, stride=4)
        at["TEXCOORD_0"] = acc(uv.astype('<f4'), 5126, "VEC2", 34962)
        if np.abs(c - 1).max() > 1e-3:
            cc = np.full((len(c), 4), 255, np.uint8); cc[:, :3] = np.clip(np.round(c * 255), 0, 255)
            at["COLOR_0"] = acc(cc, 5121, "VEC4", 34962, True)
        iflat = ii.astype('<u4').ravel()
        if len(p) < 65535:
            ix = acc(iflat.astype('<u2'), 5123, "SCALAR", 34963)
        else:
            ix = acc(iflat, 5125, "SCALAR", 34963)
        m = materialien.get(netz.name) or materialien.get('*')
        key = json.dumps(m, sort_keys=True)
        if key not in matidx:
            matidx[key] = len(mats); mats.append(m)
        ms.append({"name": netz.name, "primitives": [{"attributes": at, "indices": ix, "material": matidx[key]}]})
        nd.append({"name": netz.name, "mesh": len(ms) - 1})
    js = {"asset": {"version": "2.0", "generator": "drift-teufelsberg-station"}, "extensionsUsed": ["KHR_mesh_quantization"],
          "extensionsRequired": ["KHR_mesh_quantization"], "scene": 0, "scenes": [{"nodes": list(range(len(nd)))}],
          "nodes": nd, "meshes": ms, "materials": mats, "accessors": ac, "bufferViews": bv}
    if extras:
        js["asset"]["extras"] = extras
    while len(b) % 4:
        b.append(0)
    js["buffers"] = [{"byteLength": len(b)}]
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(pfad, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(b)) + struct.pack('<I4s', len(j), b'JSON') + j
                + struct.pack('<I4s', len(b), b'BIN\0') + bytes(b))
    return os.path.getsize(pfad)


def material(name, rau=0.8, metall=0.0, doppelseitig=False):
    m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": metall, "roughnessFactor": rau}}
    if doppelseitig:
        m["doubleSided"] = True
    m["extras"] = {"textur": name}
    return m


# ---------------------------------------------------------------- Panorama
class Panorama:
    """Equirektangulaeres Foto mit Aufnahmepunkt (Spielkoordinaten) und Drehung: x_pano = (az_wahr + versatz)/360*W."""

    def __init__(self, pfad, pos, versatz):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        self.img = np.asarray(Image.open(pfad).convert('RGB'), np.float32) / 255.0
        self.H, self.W = self.img.shape[:2]
        self.pos = np.asarray(pos, np.float64)
        self.versatz = versatz

    def richtung(self, P):
        d = np.asarray(P, np.float64) - self.pos
        az = np.degrees(np.arctan2(d[..., 0], -d[..., 2]))
        el = np.degrees(np.arctan2(d[..., 1], np.hypot(d[..., 0], d[..., 2])))
        return az, el, np.linalg.norm(d, axis=-1)

    def farbe(self, P):
        az, el, _ = self.richtung(P)
        x = ((az + self.versatz) % 360.0) / 360.0 * self.W - 0.5
        y = (90.0 - el) / 180.0 * self.H - 0.5
        x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
        fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
        x1 = (x0 + 1) % self.W; x0 = x0 % self.W
        y1 = np.clip(y0 + 1, 0, self.H - 1); y0 = np.clip(y0, 0, self.H - 1)
        I = self.img
        return (I[y0, x0] * (1 - fx) * (1 - fy) + I[y0, x1] * fx * (1 - fy) + I[y1, x0] * (1 - fx) * fy + I[y1, x1] * fx * fy)


# ---------------------------------------------------------------- Texturen
def rauschen(h, w, skala, seed, okt=4):
    """Glattes Wertrauschen 0..1 (Summe von Oktaven, bilinear hochskaliert)."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32); amp = 1.0; tot = 0.0
    for o in range(okt):
        gh = max(2, int(h / skala * 2 ** o) + 2); gw = max(2, int(w / skala * 2 ** o) + 2)
        g = rng.random((gh, gw)).astype(np.float32)
        im = Image.fromarray(g).resize((w, h), Image.BICUBIC)
        acc += amp * np.asarray(im); tot += amp; amp *= 0.5
    acc /= tot
    return np.clip((acc - acc.min()) / max(1e-6, acc.max() - acc.min()), 0, 1)


def normal_aus_hoehe(hgt, staerke):
    """Hoehenbild (0..1) -> Normalenbild OpenGL (gruen = +v nach oben im Bild)."""
    gy, gx = np.gradient(hgt.astype(np.float32))
    n = np.stack([-gx * staerke, gy * staerke, np.ones_like(hgt)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def jpg(pfad, a, q=88):
    from PIL import Image
    Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)).save(pfad, quality=q, optimize=True)


def srgb2lin(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin2srgb(c):
    c = np.clip(np.asarray(c, np.float32), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
