# Felsbild für die Steilwände und den Boden aus der Nähe in der Karte 6 „Paria Canyon“ (Probe, Baustein Boden, 26.12.2026): assets/paria/boden/felswand.jpg
# Kanalbelegung wie Cinque Torri (docs/VERTRAG-cinque.md, daten/cinque/felswand.py), ohne Farbe (NoColorSpace), 1024², nahtlos kachelbar:
#   R = Helligkeit des geschichteten Felses geteilt durch ihren weichen Mittelwert, um 0,5 (Wände ab 41° Neigung, seitlich projiziert, 9 und 37 m;
#       dasselbe Bild senkrecht gestreckt gibt die dunklen Wasserstreifen, hier der Wüstenlack an den Sandsteinwänden)
#   G = Verschiebungsbild (Höhe) ohne große Wellen, auf 0 … 1 gestreckt (Beulen der Wand im Licht)
#   B = Helligkeit des Bodens von oben um 0,5, wie R gerechnet: unbewachsener Boden bis 160 m (2,2 und 8,3 m), hier Sand mit Kies der Wüste statt
#       des kantigen Gerölls der Dolomiten
# Das Spiel nimmt nur die Struktur, die Farbe kommt aus dem Bodenbild (src/berlin.js bodenMaterial, FELSWAND).
# Quellen (Poly Haven, CC0 1.0, Lizenz je Bild auf seiner Seite geprüft, Liste in ~/drift/roh/paria/dl/polyhaven/lizenzen.json):
#   WAND  „Cliff Side“ (James Ray Cock, Jenelle van Heerden, Dario Barresi; geschichteter Sedimentfels, 1,83 m)
#   BODEN „Gravelly Sand“ (Dario Barresi; Sand mit feinem Kies, 2,48 m). Gewählt nach der Übersicht (vergleich): gleichmäßig und ohne sichtbare
#         Wiederholung; „Sandy Gravel 02“ zeigt große Flecken, die sich beim Kacheln wiederholen, „Rock Boulder Cracked“ ein auffälliges Rissnetz.
# Weitere Kandidaten werden mitgeladen und in der Übersicht verglichen (vergleich).
# Aufruf auf dem Mac mini (Rohdaten unter ~/drift/roh/paria/dl/polyhaven/, nur lesen):
#   ~/drift/venv/bin/python -I felswand.py laden        (API, Lizenzprüfung, 2k Diffuse und Displacement)
#   ~/drift/venv/bin/python -I felswand.py vergleich    (Übersicht ~/drift/roh/paria/boden/kontrolle/felswand_kandidaten.jpg)
#   ~/drift/venv/bin/python -I felswand.py bauen <assets/paria/boden>   (felswand.jpg 1024²)
# boden_fertig.py ruft bauen() selbst auf und packt danach ASTC 8×8 mit tools/astc.swift und der SHA-1 des JPG am Ende.
import os, sys, json, re, urllib.request
import numpy as np
from PIL import Image

ROH = os.path.expanduser('~/drift/roh/paria/dl/polyhaven')
KONTROLLE = os.path.expanduser('~/drift/roh/paria/boden/kontrolle')
WAND = 'cliff_side'
BODEN = 'gravelly_sand'
KANDIDATEN = {'cliff_side': ('Diffuse', 'Displacement'), 'worn_rock_natural_01': ('Diffuse', 'Displacement'), 'dark_rock_02': ('Diffuse', 'Displacement'),
              'sandy_gravel_02': ('Diffuse',), 'gravelly_sand': ('Diffuse',), 'rock_boulder_cracked': ('Diffuse',)}
N = 1024
UA = {'User-Agent': 'drift-karte/1.0'}


def holen(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120)


def laden():
    os.makedirs(ROH, exist_ok=True)
    liz = {}
    for name, arten in KANDIDATEN.items():
        with holen('https://api.polyhaven.com/info/' + name) as a: info = json.load(a)
        with holen('https://api.polyhaven.com/files/' + name) as a: d = json.load(a)
        # Die API trägt keine Lizenz; die Seite des Bilds nennt sie maschinenlesbar (JSON-LD „license“)
        with holen('https://polyhaven.com/a/' + name) as a: seite = a.read().decode('utf-8', 'replace')
        lz = re.findall(r'"license":"(https://creativecommons\.org/[^"]+)"', seite)
        if not lz or 'publicdomain/zero/1.0' not in lz[0]: raise SystemExit('Lizenz nicht CC0: %s %s' % (name, lz))
        dateien = {}
        for art in arten:
            form = 'png' if art == 'Displacement' else 'jpg'
            url = d[art]['2k'][form]['url']; ziel = os.path.join(ROH, os.path.basename(url))
            if not os.path.exists(ziel):
                with holen(url) as a, open(ziel + '.neu', 'wb') as f: f.write(a.read())
                os.replace(ziel + '.neu', ziel)
            dateien[art] = os.path.basename(ziel)
            print(name, art, ziel, os.path.getsize(ziel), flush=True)
        liz[name] = {'name': info['name'], 'autoren': info['authors'], 'lizenz': lz[0], 'seite': 'https://polyhaven.com/a/' + name,
                     'groesse_mm': info.get('dimensions'), 'dateien': dateien}
    json.dump(liz, open(os.path.join(ROH, 'lizenzen.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({k: (v['name'], v['lizenz']) for k, v in liz.items()}, ensure_ascii=False, indent=1))


def kanal(datei):
    im = Image.open(os.path.join(ROH, datei))
    a = np.asarray(im.convert('I;16') if im.mode.startswith('I') else im.convert('L'), dtype=np.float64)
    return a / (65535.0 if a.max() > 255 else 255.0)


def weich(a, r):
    # Mittelwert über r Bildpunkte, kachelbar (das Bild wird für den Filter rundum fortgesetzt)
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, r / 2, mode='wrap')


def struktur(l):
    # Helligkeit um ihren weichen Mittelwert (1/8 der Kachel), Streuung auf ±0,16 um 0,5 (wie Cinque)
    m = weich(l, l.shape[0] // 8)
    s = l / np.maximum(m, 1e-3) - 1
    return 0.5 + s / (np.std(s) * 6.0)


def hoehe(h):
    # G: Höhe ohne die großen Wellen (sonst kippt die ganze Kachel im Licht), auf 2 … 98 % gestreckt
    h = h - weich(h, h.shape[0] // 4)
    lo, hi = np.percentile(h, [2, 98])
    return (h - lo) / (hi - lo)


def datei(name, art):
    return json.load(open(os.path.join(ROH, 'lizenzen.json')))[name]['dateien'][art]


def vergleich():
    from PIL import ImageDraw
    os.makedirs(KONTROLLE, exist_ok=True)
    S = 384; reihen = []
    for name, arten in KANDIDATEN.items():
        bilder = [Image.open(os.path.join(ROH, datei(name, 'Diffuse'))).convert('RGB').resize((S, S), Image.LANCZOS)]
        r = struktur(kanal(datei(name, 'Diffuse')))
        bilder.append(Image.fromarray((np.clip(r, 0, 1) * 255).astype(np.uint8)).resize((S, S), Image.LANCZOS))
        if 'Displacement' in arten:
            bilder.append(Image.fromarray((np.clip(hoehe(kanal(datei(name, 'Displacement'))), 0, 1) * 255).astype(np.uint8)).resize((S, S), Image.LANCZOS))
        # 2 × 2 gekachelt und senkrecht gestreckt (so erscheinen die Wasserstreifen an der Wand)
        k = np.tile(np.clip(r, 0, 1), (2, 2))
        bilder.append(Image.fromarray((k * 255).astype(np.uint8)).resize((S, S), Image.LANCZOS))
        reihen.append((name, bilder))
    M = Image.new('RGB', (4 * S, len(reihen) * (S + 18)), (255, 255, 255)); d = ImageDraw.Draw(M)
    for j, (name, bilder) in enumerate(reihen):
        d.text((4, j * (S + 18) + 3), name + ': Farbe | R-Struktur | G-Höhe | R 2×2 gekachelt', fill=(0, 0, 0))
        for i, b in enumerate(bilder): M.paste(b, (i * S, j * (S + 18) + 18))
    M.save(os.path.join(KONTROLLE, 'felswand_kandidaten.jpg'), quality=82)
    print('Übersicht', os.path.join(KONTROLLE, 'felswand_kandidaten.jpg'))


def bauen(ziel, png=None):
    r = struktur(kanal(datei(WAND, 'Diffuse')))
    g = hoehe(kanal(datei(WAND, 'Displacement')))
    b = struktur(kanal(datei(BODEN, 'Diffuse')))
    n = min(r.shape[0], b.shape[0])
    if b.shape != r.shape:
        b = np.asarray(Image.fromarray(b.astype(np.float32), 'F').resize(r.shape[::-1], Image.LANCZOS), dtype=np.float64)
    bild = np.clip(np.stack([r, g, b], -1) * 255 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(bild, 'RGB').resize((N, N), Image.LANCZOS)
    os.makedirs(ziel, exist_ok=True)
    pfad = os.path.join(ziel, 'felswand.jpg')
    im.save(pfad, quality=92, subsampling=0)
    if png: im.save(png)                                                       # verlustfrei, Vorlage für das ASTC (boden_fertig.py)
    a = np.asarray(im, dtype=np.float64) / 255
    print('felswand.jpg', im.size, os.path.getsize(pfad), 'Mittel', a.reshape(-1, 3).mean(0).round(3), 'Streuung', a.reshape(-1, 3).std(0).round(3), flush=True)
    # Kachelbarkeit: Sprung an der Bildkante gegen Sprung im Inneren
    for k, n_ in enumerate('RGB'):
        rand = np.abs(a[0, :, k] - a[-1, :, k]).mean() + np.abs(a[:, 0, k] - a[:, -1, k]).mean()
        innen = np.abs(a[1:, :, k] - a[:-1, :, k]).mean() + np.abs(a[:, 1:, k] - a[:, :-1, k]).mean()
        print('  %s: Kante %.4f, innen %.4f' % (n_, rand, innen))


if __name__ == '__main__':
    teil = sys.argv[1]
    if teil == 'bauen': bauen(sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser('~/drift/wt/canyon/assets/paria/boden'))
    else: {'laden': laden, 'vergleich': vergleich}[teil]()
