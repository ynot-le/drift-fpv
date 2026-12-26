# Luftbilder der Karte 2 aus TrueDOP Sommer 2025 (Bildflug 11./12.08.2025, 20 cm, RGBI; Geoportal Berlin, dl-de/zero-2-0).
#   fein:  0,20 m, x -370..630, z -700..300 (5000 x 5000). Genau das Pixelraster des TrueDOP, also ohne Umrechnung ausgeschnitten.
#   karte: 0,50 m, x/z -1024..1024 (4096 x 4096), aus 0,20 m flaechentreu gemittelt (Faktor 2,5).
# Radome West/Ost auf dem Hauptbau sind im TrueDOP versetzt und werden aus dem Dach aufgefuellt (boden_retusche.py).
# Geteilte Fassung: bemalte Dachflaechen der Station (Dachbild, Quadratmuster, Schriftzug) werden uebermalt (boden_dachbilder.py).
# Farbkorrektur wie Berlin (daten/boden_lib.py, fertig(): gleicher Bildflug Sommer 2025), Schaerfung wie Berlins .bin-Boeden
#   (fein wie mitte.bin 0,45/0,9, karte wie fern.bin 0,35/0,8).
# Ergebnis in out/: fein.png (5000^2, Quelle der .bin), fein.jpg (4096^2, Ersatz), karte.png/.jpg (4096^2),
#   fein.bin/karte.bin (ASTC 8x8 sRGB, alle Stufen, Kopf "ASTM", SHA-1 des JPG am Ende), boden.json,
#   dazu fuer Pruefung und Maske die unkorrigierten Kanaele roh_fein.npy (RGBI 0,2 m) und roh_karte.npy (RGBI 0,5 m).
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_luftbild.py [fein] [karte]
import sys, os, json, glob, hashlib, subprocess, numpy as np, rasterio
from rasterio.windows import Window
from scipy.ndimage import gaussian_filter
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, FEIN, RASTER
from boden_retusche import retusche
from boden_dachbilder import dachbilder
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/teufelsberg/roh/')
ASTC_SWIFT = os.path.expanduser('~/drift/repo/tools/astc.swift')
OUT = 'out/'; os.makedirs(OUT, exist_ok=True)
PX = 0.2


def fertig(a, schaerfe, sig):
    """Berliner Farbkorrektur, unveraendert aus daten/boden_lib.py"""
    a = a[..., :3] / 255.
    L = a @ np.array([.2126, .7152, .0722], np.float32)
    a = a * np.array([1.025, 1., .955], np.float32)                       # leichter Blaustich der Aufnahme
    s = np.clip((.30 - L) / .30, 0, 1)[..., None]                            # Schatten zusaetzlich etwas entblaeuen
    a = a * (1 + s * np.array([.05, .01, -.07], np.float32))
    a = np.clip((a - .022) / (.965 - .022), 0, 1)                            # Dunst abziehen
    a = a + .10 * (a - .5) * (1 - np.abs(2 * a - 1))                                # sanfte Kontrastkurve
    g = (a @ np.array([.2126, .7152, .0722], np.float32))[..., None]; a = g + (a - g) * 1.07
    l = g[..., 0]; d = l - gaussian_filter(l, sig); d = np.clip(d, -.10, .10)     # Schaerfung begrenzt, keine Saeume
    return (np.clip(a + schaerfe * d[..., None], 0, 1) * 255 + .5).astype(np.uint8)


def mosaik(x0, x1, z0, z1):
    """RGBI-Ausschnitt in 0,2 m, erste Zeile = z0 (Norden). Kanten muessen auf dem 0,2-m-Raster liegen."""
    e0, e1, n1, n0 = E0 + x0, E0 + x1, N0 - z0, N0 - z1
    W, H = round((e1 - e0) / PX), round((n1 - n0) / PX)
    assert abs(W * PX - (e1 - e0)) < 1e-6 and abs(e0 / PX - round(e0 / PX)) < 1e-6 and abs(n1 / PX - round(n1 / PX)) < 1e-6
    M = np.zeros((H, W, 4), np.uint8); da = np.zeros((H, W), bool)
    for f in sorted(glob.glob(ROH + 'dop20rgbi_33_*_2025.jp2')):
        with rasterio.open(f) as d:
            b = d.bounds; a0, a1, b1, b0 = max(e0, b.left), min(e1, b.right), min(n1, b.top), max(n0, b.bottom)
            if a1 <= a0 or b1 <= b0: continue
            t0 = d.transform; assert abs(t0.a - PX) < 1e-9 and abs(t0.e + PX) < 1e-9, t0
            win = Window(round((a0 - t0.c) / PX), round((t0.f - b1) / PX), round((a1 - a0) / PX), round((b1 - b0) / PX))
            t = d.read((1, 2, 3, 4), window=win)
            c0, r0 = round((a0 - e0) / PX), round((n1 - b1) / PX)
            M[r0:r0 + t.shape[1], c0:c0 + t.shape[2]] = t.transpose(1, 2, 0); da[r0:r0 + t.shape[1], c0:c0 + t.shape[2]] = True
            print(' ', os.path.basename(f), 'Fenster', t.shape, flush=True)
    assert da.all(), 'Luftbild unvollstaendig'
    return M


def in_streifen(roh, schaerfe, sig, hoehe=1000, rand=16):
    H = roh.shape[0]; aus = np.zeros(roh.shape[:2] + (3,), np.uint8)
    for j in range(0, H, hoehe):
        a, b = max(0, j - rand), min(H, j + hoehe + rand)
        t = fertig(roh[a:b].astype(np.float32), schaerfe, sig); h = min(hoehe, H - j)
        aus[j:j + h] = t[j - a:j - a + h]
    return aus


def packen(png, jpg, binr):
    werkzeug = OUT + 'astc'
    if not os.path.exists(werkzeug): subprocess.run(['swiftc', '-O', ASTC_SWIFT, '-o', werkzeug], check=True)
    print(subprocess.run([werkzeug, '8', png, binr], check=True, capture_output=True, text=True).stdout.strip(), flush=True)
    with open(binr, 'ab') as g: g.write(hashlib.sha1(open(jpg, 'rb').read()).digest())


def fein():
    print('fein: Ausschnitt', FEIN, flush=True)
    roh = mosaik(FEIN['x0'], FEIN['x1'], FEIN['z0'], FEIN['z1']); assert roh.shape == (5000, 5000, 4)
    np.save(OUT + 'roh_fein.npy', roh)
    bild = in_streifen(roh, .45, .9); del roh
    Image.fromarray(bild).save(OUT + 'fein_original.png', compress_level=1)      # ohne Retusche, fuer die Lagekontrolle
    retusche(bild, FEIN['x0'], FEIN['z0'], PX)
    dachbilder(bild, FEIN['x0'], FEIN['z0'], PX)
    Image.fromarray(bild).save(OUT + 'fein.png', compress_level=1)
    Image.fromarray(bild).resize((4096, 4096), Image.LANCZOS).save(OUT + 'fein.jpg', quality=88, subsampling=1, optimize=True, progressive=False)
    print('fein', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), 'JPG', round(os.path.getsize(OUT + 'fein.jpg') / 1e6, 2), 'MB', flush=True)
    del bild
    packen(OUT + 'fein.png', OUT + 'fein.jpg', OUT + 'fein.bin')


def karte():
    print('karte: Ausschnitt', RASTER, flush=True)
    roh = mosaik(RASTER['x0'], RASTER['x1'], RASTER['z0'], RASTER['z1']); assert roh.shape == (10240, 10240, 4)
    k = np.stack([np.asarray(Image.fromarray(roh[..., c]).resize((4096, 4096), Image.BOX)) for c in range(4)], -1); del roh
    np.save(OUT + 'roh_karte.npy', k)
    bild = in_streifen(k, .35, .8)
    retusche(bild, RASTER['x0'], RASTER['z0'], .5)
    dachbilder(bild, RASTER['x0'], RASTER['z0'], .5)
    Image.fromarray(bild).save(OUT + 'karte.png', compress_level=1)
    Image.fromarray(bild).save(OUT + 'karte.jpg', quality=86, subsampling=1, optimize=True, progressive=False)
    print('karte', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), 'JPG', round(os.path.getsize(OUT + 'karte.jpg') / 1e6, 2), 'MB', flush=True)
    del bild
    packen(OUT + 'karte.png', OUT + 'karte.jpg', OUT + 'karte.bin')


def boden_json():
    J = json.load(open(OUT + 'boden.json')) if os.path.exists(OUT + 'boden.json') else {}
    J['fein'] = dict(datei='fein.jpg', x0=FEIN['x0'], x1=FEIN['x1'], z0=FEIN['z0'], z1=FEIN['z1'])
    J['karte'] = dict(datei='karte.jpg', x0=RASTER['x0'], x1=RASTER['x1'], z0=RASTER['z0'], z1=RASTER['z1'])
    J.setdefault('sonne', dict(azimut=0, hoehe=0))
    json.dump(J, open(OUT + 'boden.json', 'w'), indent=1); print(J)


if __name__ == '__main__':
    teile = sys.argv[1:] or ['fein', 'karte']
    for t in teile: globals()[t]()
    boden_json(); print('FERTIG', flush=True)
