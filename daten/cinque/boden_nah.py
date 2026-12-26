# Nahbild des Bodens von Cinque Torri (Nachbesserung 24.12.2026, Mangel CT-01): assets/cinque/boden/nahboden.jpg, 1024², kachelbar, ohne Farbe.
# Im Tiefflug waren Wiese und Geröll ein verschwommenes Farbfeld, die hellen Geröllflächen weiche Flecken, das Geröll aus der Nähe ein Trockenriss-Muster
# (Poly Haven „Gray Rocks“ in felswand.jpg, Kanal B). Das Spiel (src/berlin.js bodenMaterial, BODENNAH) nimmt aus diesem Bild nur Struktur, die Farbe
# bleibt die geeichte des Bodenbilds:
#   R = Helligkeit von Gras und Kräutern (Poly Haven „Leafy Grass“, CC0) um ihren weichen Mittelwert, um 0,5
#   G = Steine (Poly Haven „Rocks Ground 01“, CC0: kantiges helles Kalkgeröll): Helligkeit um ihren weichen Mittelwert, auf 0 … 1 gestreckt.
#       Hell = Stein oben, dunkel = Fuge. Dient zugleich als Höhe: Wo das Bodenbild Geröll und Wiese mischt, treten zuerst die hohen Steine hervor
#   B = Büschel und Flecken einer Alm von oben (Poly Haven „Aerial Grass Rock“, CC0), gleichmäßig auf 0 … 1 verteilt (Rangfolge), für Grasbüschel,
#       trockene und satte Stellen und das Rauschen an der Grenze Wiese/Geröll
# Aufruf auf dem Mac mini im Arbeitsbaum (Rohdaten der Bausteine Boden unter ~/drift/roh/cinque/boden/polyhaven/, schon geladen):
#   ~/drift/venv/bin/python -I daten/cinque/boden_nah.py bauen      (schreibt assets/cinque/boden/nahboden.jpg)
#   ~/drift/venv/bin/python -I daten/cinque/boden_nah.py farben     (Wiese und Geröll im Bodenbild: mittlere Farben für den Shader)
# Danach ASTC 8×8 wie felswand (tools/astc.swift, SHA-1 des JPG ans Ende).
import os, sys, json
import numpy as np
from PIL import Image

PH = os.path.expanduser('~/drift/roh/cinque/boden/polyhaven')
HIER = os.path.dirname(os.path.abspath(__file__))
BODEN = os.path.join(HIER, '../../assets/cinque/boden')
ZIEL = os.path.join(BODEN, 'nahboden.jpg')
GRAS, STEINE, ALM = 'leafy_grass', 'rocks_ground_01', 'aerial_grass_rock'
N = 1024


def hell(name):
    im = Image.open(os.path.join(PH, name, name + '_diff_2k.jpg')).convert('RGB')
    a = np.asarray(im, dtype=np.float64) / 255
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)              # sRGB -> linear
    return a @ np.array([.2126, .7152, .0722])


def weich(a, r):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, r / 2, mode='wrap')                                 # kachelbar: rundum fortgesetzt


def struktur(l, teil=8):
    # Helligkeit um ihren weichen Mittelwert (1/teil der Kachel): große Flecken und Kachelung weg
    return l / np.maximum(weich(l, l.shape[0] // teil), 1e-4) - 1


def rang(a):
    # gleichmäßig auf 0 … 1 (Rangfolge): Schwellen im Shader treffen dann den gewünschten Flächenanteil
    r = np.empty(a.size); r[np.argsort(a, axis=None)] = np.arange(a.size)
    return (r / (a.size - 1)).reshape(a.shape)


def bauen():
    g = struktur(hell(GRAS)); r = .5 + g / (np.std(g) * 6.0)
    s = struktur(hell(STEINE), 6); lo, hi = np.percentile(s, [1.5, 98.5]); gk = (s - lo) / (hi - lo)
    b = rang(weich(struktur(hell(ALM), 3), 6))                                    # Büschel ab rund 2 % der Kachel, Rauschen der Fotos weg
    bild = np.clip(np.stack([r, gk, b], -1) * 255 + .5, 0, 255).astype(np.uint8)
    im = Image.fromarray(bild, 'RGB').resize((N, N), Image.LANCZOS)
    im.save(ZIEL, quality=92, subsampling=0)
    a = np.asarray(im, dtype=np.float64) / 255
    print('nahboden.jpg', im.size, os.path.getsize(ZIEL), 'Mittel', a.reshape(-1, 3).mean(0).round(3), 'Streuung', a.reshape(-1, 3).std(0).round(3))


def farben():
    # Mittlere Farbe von Wiese und Geröll im feinen Bodenbild, linear wie im Shader (texture2D eines sRGB-Bilds). Maske: R Weg, G Wiese, B Waldboden
    Image.MAX_IMAGE_PIXELS = None
    plan = json.load(open(os.path.join(BODEN, 'boden.json')))
    f, k = plan['fein'], plan['maske'] if 'maske' in plan else plan['karte']
    fein = np.asarray(Image.open(os.path.join(BODEN, 'fein.jpg')).convert('RGB'), dtype=np.float32) / 255
    fein = np.where(fein <= .04045, fein / 12.92, ((fein + .055) / 1.055) ** 2.4)
    mk = Image.open(os.path.join(BODEN, 'maske.jpg')).convert('RGB')
    # Maske über den Rasterbereich, auf den Ausschnitt des feinen Bilds bringen
    mx0, mx1, mz0, mz1 = k.get('x0', -2560), k.get('x1', 2560), k.get('z0', -2560), k.get('z1', 2560)
    W, H = mk.size
    box = ((f['x0'] - mx0) / (mx1 - mx0) * W, (f['z0'] - mz0) / (mz1 - mz0) * H, (f['x1'] - mx0) / (mx1 - mx0) * W, (f['z1'] - mz0) / (mz1 - mz0) * H)
    m = np.asarray(mk.crop(tuple(int(round(v)) for v in box)).resize((fein.shape[1], fein.shape[0]), Image.BILINEAR), dtype=np.float32) / 255
    weg, wiese, wald = m[..., 0], m[..., 1], m[..., 2]
    lum = fein @ np.array([.2126, .7152, .0722], np.float32)
    gr = (fein[..., 1] - np.maximum(fein[..., 0] * .98, fein[..., 2])) / (fein.sum(-1) + .02)
    frei = (weg < .2) & (wald < .2)
    wi = frei & (wiese > .85) & (gr > .03)
    ge = frei & (wiese < .15) & (gr < .0) & (lum > np.percentile(lum[frei & (wiese < .15)], 40))
    for n, sel in (('wiese', wi), ('geroell', ge)):
        print(n, int(sel.sum()), 'Median linear', np.median(fein[sel], 0).round(4).tolist(), 'Helligkeit p10/50/90', np.percentile(lum[sel], [10, 50, 90]).round(4).tolist())


if __name__ == '__main__':
    {'bauen': bauen, 'farben': farben}[sys.argv[1]]()
