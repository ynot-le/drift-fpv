# Boden der Karte Duisburg-Nord fertigstellen: Retusche der Anlagen (falls Grundrisse vorliegen), JPG, ASTC, boden.json, karte.json,
# Waldboden-Streubild. Liest boden/out/fein_original.png, karte_original.png (boden_luftbild.py), maske.png (boden_maske.py),
# sonne.json (boden_sonne.py) und ~/drift/roh/duisburg/anlagen/grundrisse.json (Baustein Anlagen, optional).
# Ergebnis nach <assets>/boden/: fein.jpg (4096^2, Ersatz) + fein.bin (5000^2, ASTC 8x8 sRGB, alle Stufen, SHA-1 des JPG am Ende),
# karte.jpg + karte.bin (4096^2), maske.jpg + maske.bin (2048^2), waldboden_farbe.jpg/.bin (Teufelsberg, Poly Haven CC0), boden.json;
# <assets>/karte.json (Kartenbeschreibung der Daten; der Baustein Umland traegt danach nur "stile" ein).
# Aufruf auf dem mini in ~/drift/roh/duisburg/boden: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/boden_fertig.py <assets/duisburg>
import sys, os, json, hashlib, shutil, subprocess, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import H0, KARTE, FEIN, RASTER
from boden_retusche import retusche, grundrisse_laden
Image.MAX_IMAGE_PIXELS = None
ZIEL = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/drift/wt/duisburg/assets/duisburg')
B = ZIEL + '/boden/'; os.makedirs(B, exist_ok=True)
OUT = 'out/'
ASTC_SWIFT = os.path.expanduser('~/drift/wt/duisburg/tools/astc.swift')
TB = os.path.expanduser('~/drift/wt/ausbau/assets/teufelsberg/boden/')


def packen(png, jpg, binr, block=8):
    werkzeug = OUT + 'astc'
    if not os.path.exists(werkzeug): subprocess.run(['swiftc', '-O', ASTC_SWIFT, '-o', werkzeug], check=True)
    print(subprocess.run([werkzeug, str(block), png, binr + '.t'], check=True, capture_output=True, text=True).stdout.strip(), flush=True)
    with open(binr + '.t', 'ab') as g: g.write(hashlib.sha1(open(jpg, 'rb').read()).digest())
    os.replace(binr + '.t', binr)


def bild(name, rect, px, jpg_groesse, qualitaet):
    a = np.array(Image.open(OUT + name + '_original.png').convert('RGB'))
    G = grundrisse_laden()
    if G: retusche(a, rect['x0'], rect['z0'], px, G, name)
    Image.fromarray(a).save(OUT + name + '.png', compress_level=1)
    im = Image.fromarray(a)
    if im.width != jpg_groesse: im = im.resize((jpg_groesse, jpg_groesse), Image.LANCZOS)
    im.save(B + name + '.jpg', quality=qualitaet, subsampling=1, optimize=True, progressive=False)
    print(name, a.shape, 'Mittel RGB', a.reshape(-1, 3).mean(0).round(1), 'JPG %.2f MB' % (os.path.getsize(B + name + '.jpg') / 1e6), flush=True)
    del a, im
    packen(OUT + name + '.png', B + name + '.jpg', B + name + '.bin')


if __name__ == '__main__':
    teile = [a for a in sys.argv[2:]] or ['fein', 'karte', 'maske', 'rest']
    if 'fein' in teile: bild('fein', FEIN, .2, 4096, 88)
    if 'karte' in teile: bild('karte', RASTER, .5, 4096, 86)
    if 'maske' in teile:
        shutil.copy(OUT + 'maske.jpg', B + 'maske.jpg'); packen(OUT + 'maske.png', B + 'maske.jpg', B + 'maske.bin')
    if 'rest' in teile:
        # Streubild des Waldbodens wie Teufelsberg (Poly Haven forest_leaves_04, CC0): .bin traegt die SHA-1 des JPG, bleibt also gueltig
        for n in ('waldboden_farbe.jpg', 'waldboden_farbe.bin', 'waldboden_quelle.txt'): shutil.copy(TB + n, B + n)
        S = json.load(open('sonne.json')); s = S['gewaehlt']
        sonne = dict(azimut=s['azimut'], hoehe=s['hoehe'])
        J = dict(fein=dict(datei='fein.jpg', **FEIN), karte=dict(datei='karte.jpg', **RASTER), sonne=sonne)
        json.dump(J, open(B + 'boden.json', 'w'), indent=1); print('boden.json', J)
        GJ = os.path.expanduser('~/drift/roh/duisburg/gelaende/FERTIG')
        dm = 82.86                                                     # hoechster Punkt im Rechteck (DOM1, Kamin an der Kraftzentrale), gelaende_hoehe.py
        k = ZIEL + '/karte.json'; alt = json.load(open(k)) if os.path.exists(k) else {}
        karte = dict(
            name='duisburg', bezug_nhn=H0, rechteck=KARTE, fein=FEIN, raster=RASTER, sonne=sonne, sonne_herkunft=s['herkunft'],
            decke=round(dm + 150, 1), stile=alt.get('stile', []),
            quellen=[
                'Geobasis NRW: DGM1 2025 (Gelaende, Wasserspiegel), dl-de/zero-2-0',
                'Geobasis NRW: DOM1 2025 (Kronen und Bauten fuer Belagskarte und Sonnenstand), dl-de/zero-2-0',
                'Geobasis NRW: DOP10 2024, Bildflug 14.05.2024 (Luftbild), dl-de/zero-2-0',
                'OpenStreetMap-Mitwirkende (Wege, Belag, Becken, Alte Emscher), ODbL',
                'Poly Haven: forest_leaves_04 (Waldboden aus der Naehe), CC0',
            ])
        for kk, v in alt.items():
            if kk not in karte: karte[kk] = v
        json.dump(karte, open(k, 'w'), indent=1, ensure_ascii=False); print(json.dumps(karte, indent=1, ensure_ascii=False))
    print('FERTIG', flush=True)
