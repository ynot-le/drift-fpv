# Felsbild für steile Wände und Geröll im Gelände von Cinque Torri (Zusammenbau, 24.12.2026): assets/cinque/boden/felswand.jpg
# Quellen: Poly Haven „Cliff Side“ (CC0; James Ray Cock, Jenelle van Heerden, Dario Barresi), geschichteter Fels, und „Gray Rocks“ (CC0), kantiges Geröll;
# beide nahtlos kachelbar.
# Das Spiel nimmt nur die Struktur, die Farbe bleibt die des Bodenbilds (src/berlin.js bodenMaterial, FELSWAND):
#   R = Helligkeit des Farbbilds geteilt durch ihren weichen Mittelwert (Kachelung und große Helligkeitsflecken weg), um 0,5
#   G = Verschiebungsbild (Höhe), auf 0 … 1 gestreckt, für die Beulen im Licht
#   B = Helligkeit des Geröllbilds („Gray Rocks“) um 0,5, wie R gerechnet: von oben auf unbewachsenem Boden (das geschichtete R gäbe dort Schraffur)
# Aufruf auf dem Mac mini (Rohdaten unter ~/drift/roh/cinque/felswand/):
#   ~/drift/venv/bin/python -I daten/cinque/felswand.py laden     (Poly Haven, 2k, JPG/PNG)
#   ~/drift/venv/bin/python -I daten/cinque/felswand.py bauen     (schreibt assets/cinque/boden/felswand.jpg, 1024²)
# Danach ASTC 8×8 wie die Fassaden (daten/cinque/fassaden_astc.sh): tools/astc.swift, SHA-1 des JPG ans Ende.
import os, sys, json, urllib.request
import numpy as np
from PIL import Image

ROH = os.path.expanduser('~/drift/roh/cinque/felswand')
HIER = os.path.dirname(os.path.abspath(__file__))
ZIEL = os.path.join(HIER, '../../assets/cinque/boden/felswand.jpg')
NAME = 'cliff_side'
GEROELL = 'gray_rocks'
N = 1024


def holen(url):
    # Poly Haven weist Pythons Kennung ab: allgemeine Kennung ohne Angaben zur Person
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Werkzeug)'}), timeout=60)


def laden():
    os.makedirs(ROH, exist_ok=True)
    for name, arten in [(NAME, [('Diffuse', 'jpg'), ('Displacement', 'png')]), (GEROELL, [('Diffuse', 'jpg')])]:
        with holen('https://api.polyhaven.com/files/' + name) as a:
            d = json.load(a)
        for art, form in arten:
            url = d[art]['2k'][form]['url']
            ziel = os.path.join(ROH, os.path.basename(url))
            if not os.path.exists(ziel):
                with holen(url) as a, open(ziel, 'wb') as f:
                    f.write(a.read())
            print(art, ziel, os.path.getsize(ziel))


def kanal(datei):
    im = Image.open(os.path.join(ROH, datei))
    a = np.asarray(im.convert('I;16') if im.mode.startswith('I') else im.convert('L'), dtype=np.float64)
    return a / (65535.0 if a.max() > 255 else 255.0)


def weich(a, r):
    # Mittelwert über r Bildpunkte, kachelbar (das Bild wird für den Filter rundum fortgesetzt)
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, r / 2, mode='wrap')


def struktur(l):
    # Helligkeit um ihren weichen Mittelwert (1/8 der Kachel), Streuung auf ±0,16 um 0,5
    m = weich(l, l.shape[0] // 8)
    s = l / np.maximum(m, 1e-3) - 1
    return 0.5 + s / (np.std(s) * 6.0)


def bauen():
    l = kanal(NAME + '_diff_2k.jpg')
    hoch = kanal(NAME + '_disp_2k.png')
    r = struktur(l)
    # G: Höhe ohne die großen Wellen (sonst kippt die ganze Kachel im Licht), auf 2 … 98 % gestreckt
    h = hoch - weich(hoch, hoch.shape[0] // 4)
    lo, hi = np.percentile(h, [2, 98])
    g = (h - lo) / (hi - lo)
    b = struktur(kanal(GEROELL + '_diff_2k.jpg'))
    bild = np.stack([r, g, b], -1)
    bild = np.clip(bild * 255 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(bild, 'RGB').resize((N, N), Image.LANCZOS)
    os.makedirs(os.path.dirname(ZIEL), exist_ok=True)
    im.save(ZIEL, quality=92, subsampling=0)
    a = np.asarray(im, dtype=np.float64) / 255
    print('felswand.jpg', im.size, os.path.getsize(ZIEL), 'Mittel', a.reshape(-1, 3).mean(0).round(3), 'Streuung', a.reshape(-1, 3).std(0).round(3))


if __name__ == '__main__':
    {'laden': laden, 'bauen': bauen}[sys.argv[1]]()
