# Lagekontrolle Gebaeude: Dachumrisse aus gebaeude.glb (LoD2) ueber dem TrueDOP Sommer 2025 (20 cm)
# Bild 1: Station 260 x 260 m in 20 cm (Umriss je Stil gefaerbt, gekappte Kuppelteile und Radom-Kugeln eingezeichnet)
# Bild 2: ganzer Rasterbereich x/z -1024..1024 in 1 m mit allen Umrissen
# Aufruf auf dem mini in ~/drift/teufelsberg/gebaeude: ~/drift/venv/bin/python gebaeude_kontrolle.py <zielordner>
import sys, os, json, struct, glob, math
import numpy as np, rasterio
from rasterio.windows import from_bounds
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0
ZIEL = sys.argv[1] if len(sys.argv) > 1 else 'kontrolle'; os.makedirs(ZIEL, exist_ok=True)
ROH = os.path.expanduser('~/drift/teufelsberg/roh/')


def glb(fn):
    b = open(fn, 'rb').read(); n = struct.unpack_from('<I', b, 12)[0]; J = json.loads(b[20:20 + n]); B = b[20 + n + 8:]
    def lies(i):
        a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; t = {5126: 'f4', 5125: 'u4', 5123: 'u2', 5121: 'u1', 5120: 'i1'}[a['componentType']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]; st = v.get('byteStride', 0) or np.dtype(t).itemsize * k
        raw = np.frombuffer(B, np.uint8, a['count'] * st, v.get('byteOffset', 0)).reshape(a['count'], st)
        return raw[:, :np.dtype(t).itemsize * k].copy().view(t).reshape(a['count'], k)
    out = {}
    for m in J['meshes']:
        p = m['primitives'][0]; out[m['name']] = (lies(p['attributes']['POSITION']), lies(p['indices']).ravel().reshape(-1, 3))
    return out


def luftbild(x0, x1, z0, z1, px):
    """TrueDOP-Kacheln (RGB) fuer das Rechteck in Spielkoordinaten, px = Bildpunkte je Meter"""
    E_a, E_b, N_a, N_b = x0 + E0, x1 + E0, N0 - z1, N0 - z0; w, h = int((x1 - x0) * px), int((z1 - z0) * px); bild = np.zeros((h, w, 3), np.uint8)
    for f in sorted(glob.glob(ROH + 'dop20rgbi_33_*_2_be_2025.jp2')):
        with rasterio.open(f) as r:
            b = r.bounds; ea, eb, na, nb = max(E_a, b.left), min(E_b, b.right), max(N_a, b.bottom), min(N_b, b.top)
            if ea >= eb or na >= nb: continue
            win = from_bounds(ea, na, eb, nb, r.transform); ow, oh = int(round((eb - ea) * px)), int(round((nb - na) * px))
            a = r.read([1, 2, 3], window=win, out_shape=(3, oh, ow), resampling=rasterio.enums.Resampling.average)
            c0 = int(round((ea - E_a) * px)); r0 = int(round((N_b - nb) * px))
            bild[r0:r0 + oh, c0:c0 + ow] = np.moveaxis(a, 0, -1)[:h - r0, :w - c0]
    return Image.fromarray(bild)


def umrisse(M):
    """Kanten der Dachdreiecke, die nur zu einem Dreieck gehoeren (= Umriss), je Knoten"""
    out = []
    for name, (p, I) in M.items():
        if not name.startswith('dach'): continue
        e = np.sort(np.vstack([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]), axis=1)
        # gleiche Lagen zusammenfassen (Ecken sind je Dreieck dupliziert, wenn Normale/UV abweichen)
        key = np.round(p[:, [0, 2]] * 20).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); e = np.sort(inv.ravel()[e], axis=1)
        e = e[e[:, 0] != e[:, 1]]; u, c = np.unique(e, axis=0, return_counts=True); rep = {}
        for k, i in enumerate(inv.ravel()): rep.setdefault(i, k)
        for a, b in u[c == 1]: out.append((p[rep[a]][[0, 2]], p[rep[b]][[0, 2]], name))
    return out


def versatz(UM, x0=-170, x1=90, z0=-190, z1=70, px=5, such=3.):
    """Lage der LoD2-Grundrisse gegen das Luftbild: Kanten der Gebaeudemaske gegen Helligkeitskanten des TrueDOP,
    Kreuzkorrelation im Fenster +-such m. Rueckgabe (dx, dz) in m (positiv: Luftbild liegt weiter in +x/+z) und Guete."""
    from scipy import ndimage as nd
    A = np.asarray(luftbild(x0, x1, z0, z1, px).convert('L'), 'f4'); m = Image.new('L', A.shape[::-1], 0); d = ImageDraw.Draw(m)
    for t in UM:
        if t['stil'] == 'weg': continue
        for k, R in enumerate(t['ringe'][:1]): d.polygon([((x - x0) * px, (z - z0) * px) for x, z in R], fill=255)
    M = np.asarray(m, 'f4') / 255
    ka = np.hypot(nd.sobel(nd.gaussian_filter(A, 1.5), 0), nd.sobel(nd.gaussian_filter(A, 1.5), 1)); km = np.hypot(nd.sobel(nd.gaussian_filter(M, 1.5), 0), nd.sobel(nd.gaussian_filter(M, 1.5), 1))
    ka = (ka - ka.mean()) / ka.std(); km = (km - km.mean()) / km.std(); r = int(such * px); best = (-1e9, 0, 0); werte = {}
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            v = float((ka[r + dy:ka.shape[0] - r + dy, r + dx:ka.shape[1] - r + dx] * km[r:km.shape[0] - r, r:km.shape[1] - r]).mean()); werte[dx, dy] = v
            if v > best[0]: best = (v, dx, dy)
    null = werte[0, 0]
    return best[1] / px, best[2] / px, best[0], null


if __name__ == '__main__':
    M = glb('out/gebaeude.glb'); UM = json.load(open('out/umrisse.json'))
    FARBE = {'station_beton': (255, 230, 0), 'station_blech': (90, 170, 255), 'station_putz': (255, 140, 60), 'weg': (255, 40, 200)}
    U = [(np.array(a), np.array(b), t['stil'], t['kappe']) for t in UM for R in t['ringe'] for a, b in zip(R, R[1:])]
    kugeln = {'turm': (380561.3, 5817885.5, 8.58), 'west': (380550.2, 5817868.9, 8.74), 'ost': (380580.8, 5817888.9, 8.75), 'britisch': (380500.6, 5817795.6, 8.11), 'klein': (380479.0, 5817763.5, 3.06)}
    try: f = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 26)
    except OSError: f = ImageFont.load_default()
    # Bild 1: Station
    x0, x1, z0, z1, px = -170, 90, -190, 70, 5
    im = luftbild(x0, x1, z0, z1, px).convert('RGB'); d = ImageDraw.Draw(im)
    P = lambda q: ((q[0] - x0) * px, (q[1] - z0) * px)
    for a, b, n, k in U:
        if x0 - 5 < a[0] < x1 + 5 and z0 - 5 < a[1] < z1 + 5: d.line([P(a), P(b)], fill=(255, 255, 255) if k else FARBE.get(n, (200, 255, 120)), width=3 if k else 2)
    for k, (E, N, r) in kugeln.items():
        c = P((E - E0, N0 - N)); d.ellipse([c[0] - r * px, c[1] - r * px, c[0] + r * px, c[1] + r * px], outline=(0, 230, 255), width=2); d.text((c[0] + r * px + 4, c[1] - 12), k, fill=(0, 230, 255), font=f)
    d.rectangle([0, 0, 1300, 70], fill=(0, 0, 0)); d.text((12, 8), 'Grundrisse gebaeude.glb auf TrueDOP 2025 (20 cm): gelb Beton, blau Blech, orange Putz, weiss gekappt,', fill=(255, 255, 255), font=f)
    d.text((12, 38), 'magenta Turm U10EOy (weggelassen), tuerkis Radom-Kugeln (DOM1). x -170..90, z -190..70, Norden oben', fill=(255, 255, 255), font=f)
    vx, vz, g, g0 = versatz(UM); print(f'Versatz Luftbild gegen Grundrisse: dx {vx:+.1f} m, dz {vz:+.1f} m (Korrelation {g:.3f}, ohne Versatz {g0:.3f})')
    d.text((12, 1300 - 34), f'Gemessener Versatz Luftbild gegen LoD2-Grundrisse (Kantenkorrelation): dx {vx:+.1f} m, dz {vz:+.1f} m', fill=(255, 255, 255), font=f)
    im.save(ZIEL + '/gebaeude_lage_station.jpg', quality=88)
    # Bild 2: ganzer Rasterbereich, 1 m
    x0, x1, z0, z1, px = -1024, 1024, -1024, 1024, 1
    im = luftbild(x0, x1, z0, z1, px).convert('RGB'); d = ImageDraw.Draw(im)
    for a, b, n, k in U: d.line([P(a), P(b)], fill=FARBE.get(n, (255, 230, 0)) if n.startswith('station') else (255, 230, 0), width=1)
    d.rectangle([P((-900, -950)), P((900, 950))], outline=(255, 80, 80), width=2); d.rectangle([P((-370, -700)), P((630, 300))], outline=(80, 200, 255), width=2)
    d.text((12, 8), 'Alle Gebaeude (gelb), Kartenrand (rot), Feinbereich 20 cm (blau)', fill=(255, 255, 255), font=f)
    im.save(ZIEL + '/gebaeude_lage_raster.jpg', quality=85)
    print('fertig', len(U), 'Umrisskanten')
