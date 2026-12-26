# Luftbilder der Karte Duisburg-Nord aus DOP10 NRW 2024 (Bildflug 1424/24 Duisburg Herne, 14.05.2024, UltraCam Eagle M3, 10 cm, RGBI;
# Geobasis NRW, dl-de/zero-2-0), Kacheln in ~/drift/roh/duisburg/dop/.
#   fein:  0,20 m, x -410..590, z -690..310 (5000 x 5000) aus der JPEG2000-Stufe 0,2 m (Wavelet-Tiefpass der 10-cm-Aufnahme).
#   karte: 0,50 m, x/z -1024..1024 (4096 x 4096), aus 0,20 m flaechentreu gemittelt (Faktor 2,5).
# Der Ursprung liegt auf ganzen Metern, die Kacheln auf ganzen Kilometern: Ausschnitte ohne Umrechnung (Pixelraster des DOP).
# Farbkorrektur wie Berlin/Teufelsberg (daten/boden_lib.py, fertig()), vorher ein Abgleich auf die Berliner Aufnahme (FARBE unten):
#   Das NRW-Bild ist in den Grautoenen leicht kuehl (Schatten blaustichig) und im Gruen etwas tuerkis; ohne Abgleich wirkt es neben
#   Berlin und Teufelsberg kalt. Gemessen an Asphalt/Beton (NDVI klein, wenig Saettigung) und Vegetation beider Bildfluege (farbe.py).
# Ergebnis (ohne Retusche) in boden/out/: fein_original.png, karte_original.png, dazu fuer Maske, Sonne und Retusche die
# unkorrigierten Kanaele roh_fein.npy (RGBI 0,2 m) und roh_karte.npy (RGBI 0,5 m). Die Retusche der Anlagen und das Packen
# macht boden_fertig.py.
# Aufruf auf dem mini in ~/drift/roh/duisburg/boden: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/boden_luftbild.py [fein] [karte]
import sys, os, glob, numpy as np, rasterio
from rasterio.windows import Window
from scipy.ndimage import gaussian_filter
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, FEIN, RASTER
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/roh/duisburg/dop/')
OUT = 'out/'; os.makedirs(OUT, exist_ok=True)
PX = 0.2
# Abgleich NRW 2024 -> Berliner Aufnahme 2025 vor fertig(): Faktor je Kanal (R, G, B). Grau bleibt grau (Weissabgleich an Beton),
# das Gruen wird minimal waermer, damit Wiesen und Laub wie in Berlin wirken.
FARBE = np.array([1.02, 1.0, .98], np.float32)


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
    assert abs(e0 / PX - round(e0 / PX)) < 1e-6 and abs(n1 / PX - round(n1 / PX)) < 1e-6
    M = np.zeros((H, W, 4), np.uint8); da = np.zeros((H, W), bool)
    for f in sorted(glob.glob(ROH + 'dop10rgbi_32_*_2024.jp2')):
        with rasterio.open(f) as d:
            b = d.bounds; a0, a1, b1, b0 = max(e0, b.left), min(e1, b.right), min(n1, b.top), max(n0, b.bottom)
            if a1 <= a0 or b1 <= b0: continue
            t0 = d.transform; q = t0.a; assert abs(q - .1) < 1e-9 and abs(t0.e + .1) < 1e-9, t0
            win = Window(round((a0 - t0.c) / q), round((t0.f - b1) / q), round((a1 - a0) / q), round((b1 - b0) / q))
            h, w = round((b1 - b0) / PX), round((a1 - a0) / PX)
            t = d.read((1, 2, 3, 4), window=win, out_shape=(4, h, w))         # nutzt die JP2-Stufe 0,2 m
            c0, r0 = round((a0 - e0) / PX), round((n1 - b1) / PX)
            M[r0:r0 + h, c0:c0 + w] = t.transpose(1, 2, 0); da[r0:r0 + h, c0:c0 + w] = True
            print(' ', os.path.basename(f), 'Fenster', t.shape, flush=True)
    assert da.all(), 'Luftbild unvollstaendig'
    return M


def in_streifen(roh, schaerfe, sig, hoehe=1000, rand=16):
    H = roh.shape[0]; aus = np.zeros(roh.shape[:2] + (3,), np.uint8)
    for j in range(0, H, hoehe):
        a, b = max(0, j - rand), min(H, j + hoehe + rand)
        r = roh[a:b, :, :3].astype(np.float32) * FARBE
        t = fertig(np.clip(r, 0, 255), schaerfe, sig); h = min(hoehe, H - j)
        aus[j:j + h] = t[j - a:j - a + h]
    return aus


def fein():
    print('fein: Ausschnitt', FEIN, flush=True)
    roh = mosaik(FEIN['x0'], FEIN['x1'], FEIN['z0'], FEIN['z1']); assert roh.shape == (5000, 5000, 4)
    np.save(OUT + 'roh_fein.npy', roh)
    bild = in_streifen(roh, .45, .9); del roh
    Image.fromarray(bild).save(OUT + 'fein_original.png', compress_level=1)
    print('fein', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), flush=True)


def karte():
    print('karte: Ausschnitt', RASTER, flush=True)
    roh = mosaik(RASTER['x0'], RASTER['x1'], RASTER['z0'], RASTER['z1']); assert roh.shape == (10240, 10240, 4)
    k = np.stack([np.asarray(Image.fromarray(roh[..., c]).resize((4096, 4096), Image.BOX)) for c in range(4)], -1); del roh
    np.save(OUT + 'roh_karte.npy', k)
    bild = in_streifen(k, .35, .8)
    Image.fromarray(bild).save(OUT + 'karte_original.png', compress_level=1)
    print('karte', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), flush=True)


if __name__ == '__main__':
    for t in sys.argv[1:] or ['fein', 'karte']: globals()[t]()
    print('FERTIG', flush=True)
