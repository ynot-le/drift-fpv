# Fernsicht Duisburg-Nord, Schritt 3: Luftbilder umland (2 m, x/z -3072..3072, 3072 px) und weit (20 m, x/z -20480..20480, 2048 px).
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_bilder.py [umland] [weit]
# Quelle: DOP NRW per WMS (www.wms.nrw.de/geobasis/wms_nw_dop, Ebene nw_dop_rgb; Geobasis NRW, dl-de/zero-2-0), Teilbilder aus fern_laden.py
# (umland: 4 x 4 zu 2048 m mit 1024 px; weit: 4 x 4 zu 10240 m mit 1024 px).
# Farbe wie der Boden der Karte (daten/duisburg/boden_luftbild.py: Abgleich FARBE, dann die Berliner Korrektur fertig()), danach je Kanal
# auf das Kartenbild (boden/out/karte_original.png, 0,5 m) im gemeinsamen Ausschnitt x/z -1024..1024 abgeglichen, damit am Rasterrand
# keine Farbkante entsteht. Gepackt als ASTC 8x8 mit tools/astc.swift wie Berlin ("ASTM", Stufen, am Ende SHA-1 des JPG).
# Das umland-Rechteck ist kleiner als am Teufelsberg (+-3072 statt +-4096): Speicher (Fernsicht ~10 MB laut Vertrag).
import os, sys, hashlib, subprocess, json
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boden_luftbild import fertig, FARBE

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.chdir(W)
for d in ('aus', 'kontrolle'): os.makedirs(d, exist_ok=True)
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/roh/duisburg/umland/roh/')
ASTC = os.path.expanduser('~/drift/wt/duisburg/tools/astc.swift')
UM = 3072


def mosaik(ordner, n=4):
    return np.concatenate([np.concatenate([np.asarray(Image.open(ROH + f'{ordner}/t_{j}_{i}.png').convert('RGB')) for i in range(n)], 1) for j in range(n)], 0)


def streifen(rgb, schaerfe, sig, hoehe=1024, rand=16):
    H = rgb.shape[0]; aus = np.zeros(rgb.shape[:2] + (3,), np.uint8)
    for j in range(0, H, hoehe):
        a, b = max(0, j - rand), min(H, j + hoehe + rand)
        t = fertig(np.clip(rgb[a:b].astype(np.float32) * FARBE, 0, 255), schaerfe, sig); h = min(hoehe, H - j)
        aus[j:j + h] = t[j - a:j - a + h]
    return aus


def abgleich(bild, px_m, x0):
    """Faktor je Kanal (linear) auf das Kartenbild im Ausschnitt -1024..1024"""
    k = np.asarray(Image.open(os.path.expanduser('~/drift/roh/duisburg/boden/out/karte_original.png')).convert('RGB'), np.float32)
    f = int(round(px_m / .5)); k = k.reshape(k.shape[0] // f, f, k.shape[1] // f, f, 3).mean((1, 3))
    a = int((-1024 - x0) / px_m); b = a + k.shape[0]; u = bild[a:b, a:b].astype(np.float32)
    lin = lambda c: (c / 255) ** 2.2
    g = lin(k).reshape(-1, 3).mean(0) / lin(u).reshape(-1, 3).mean(0)
    print('  Abgleich auf das Kartenbild (linear je Kanal)', g.round(3), flush=True)
    return (np.clip(lin(bild.astype(np.float32)) * g, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8), g.tolist()


def packen(name, a, q):
    jpg = f'aus/{name}.jpg'; Image.fromarray(a).save(jpg, quality=q, subsampling=1, optimize=True)
    Image.fromarray(a).resize((1024, 1024), Image.LANCZOS).save(f'kontrolle/{name}_klein.jpg', quality=85)
    werkzeug = W + 'astc'
    if not os.path.exists(werkzeug): subprocess.run(['swiftc', '-O', ASTC, '-o', werkzeug], check=True)
    binf = f'aus/{name}.bin'
    print(subprocess.run([werkzeug, '8', jpg, binf], check=True, capture_output=True, text=True).stdout.strip(), flush=True)
    with open(binf, 'ab') as o: o.write(hashlib.sha1(open(jpg, 'rb').read()).digest())
    print(name, a.shape, 'JPG', os.path.getsize(jpg) >> 10, 'KB, bin', os.path.getsize(binf) >> 10, 'KB', flush=True)


was = sys.argv[1:] or ['umland', 'weit']; info = {}
if 'umland' in was:
    m = mosaik('wms_umland')                                   # 4096 px, x/z -4096..4096, 2 m
    o = (4096 - UM) // 2; m = m[o:o + UM, o:o + UM]; assert m.shape[:2] == (UM, UM), m.shape
    a = streifen(m, .30, .8); a, g = abgleich(a, 2.0, -UM); info['umland'] = dict(abgleich=g)
    packen('umland', a, 90)
if 'weit' in was:
    m = mosaik('wms_weit')                                     # 4096 px, x/z -20480..20480, 10 m
    m = np.asarray(Image.fromarray(m).resize((2048, 2048), Image.LANCZOS))
    a = streifen(m, .20, .8)
    # Abgleich wie umland (Faktor aus dem umland-Lauf, sonst eigener aus dem Kartenausschnitt bei 20 m)
    g = info.get('umland', {}).get('abgleich')
    if g is None:
        try: g = json.load(open('zwischen/bilder.json'))['umland']['abgleich']
        except Exception: g = None
    if g is not None: g = np.array(g, np.float32)
    if g is None: a, g = abgleich(a, 20.0, -20480)
    else: a = (np.clip(((a.astype(np.float32) / 255) ** 2.2) * g, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8); g = g.tolist()
    info['weit'] = dict(abgleich=g)
    packen('weit', a, 90)
alt = json.load(open('zwischen/bilder.json')) if os.path.exists('zwischen/bilder.json') else {}
alt.update(info); os.makedirs('zwischen', exist_ok=True); json.dump(alt, open('zwischen/bilder.json', 'w'), indent=1)
print('FERTIG', flush=True)
