# Kontrollbilder des Bodens der Karte 6 „Paria Canyon“ (Probe, Baustein Boden, 26.12.2026).
# Vorher = Standardmosaik des NAIP-Diensts (Daten-Baustein, dl/luftbild/luftbild_fein_0p5m.tif bzw. luftbild_grob_2m.tif), nachher = Bodenbild.
# Ausschnitte (Spielkoordinaten): Mündungskessel, Buckskin-Slot um s −1500, Bildnaht im Kessel, Paria-Kehre im Arizona-Teil, Übersichten.
# Ausgabe: ~/drift/roh/paria/boden/kontrolle/*.jpg (je unter 400 KB). Aufruf (Mac mini):
#   ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_kontrolle.py [stufe]   (stufe = original | fertig, Vorgabe fertig = out/<block>.png)
import os, sys
import numpy as np, rasterio
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import FEIN, RASTER
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/roh/paria/')
OUT = ROH + 'boden/out/'
KON = ROH + 'boden/kontrolle/'
AUSSCHNITTE = {   # name: (block, x0, x1, z0, z1)
    'muendung': ('fein', -250, 250, -250, 250),
    'slot': ('fein', -780, -380, -1250, -850),
    'naht': ('fein', -300, 300, -40, 110),
    'paria_az': ('fein', 250, 750, 150, 650),
    'slot_oben': ('fein', -1000, -600, -1450, -1050),
}


def laden(stufe):
    b = {}
    for n in ('fein', 'karte'):
        p = OUT + (n + '_original.png' if stufe == 'original' else n + '.png')
        if not os.path.exists(p): p = OUT + n + '_original.png'
        if os.path.exists(p): b[n] = np.asarray(Image.open(p).convert('RGB'))
    with rasterio.open(ROH + 'dl/luftbild/luftbild_fein_0p5m.tif') as d: v = {'fein': d.read().transpose(1, 2, 0)}
    with rasterio.open(ROH + 'dl/luftbild/luftbild_grob_2m.tif') as d: v['karte'] = d.read().transpose(1, 2, 0)
    return b, v


def ausschnitt(a, blk, x0, x1, z0, z1):
    r = FEIN if blk == 'fein' else RASTER; H, W = a.shape[:2]
    s = (r['x1'] - r['x0']) / W
    i0, i1 = int(round((x0 - r['x0']) / s)), int(round((x1 - r['x0']) / s)); j0, j1 = int(round((z0 - r['z0']) / s)), int(round((z1 - r['z0']) / s))
    return a[max(0, j0):j1, max(0, i0):i1]


def speichern(im, pfad, grenze=400_000):
    for q in (86, 80, 74, 68, 60):
        im.save(pfad, quality=q, optimize=True)
        if os.path.getsize(pfad) <= grenze: break
    return os.path.getsize(pfad)


def paar(links, rechts, titel, breite=1400):
    h = max(links.shape[0], rechts.shape[0]); w = links.shape[1] + rechts.shape[1] + 8
    M = Image.new('RGB', (w, h + 22), (255, 255, 255))
    M.paste(Image.fromarray(links), (0, 22)); M.paste(Image.fromarray(rechts), (links.shape[1] + 8, 22))
    ImageDraw.Draw(M).text((4, 4), titel, fill=(0, 0, 0))
    if M.width > breite: M = M.resize((breite, round(M.height * breite / M.width)), Image.LANCZOS)
    return M


def main(stufe):
    os.makedirs(KON, exist_ok=True)
    b, v = laden(stufe)
    for name, (blk, x0, x1, z0, z1) in AUSSCHNITTE.items():
        if blk not in b: continue
        n = ausschnitt(b[blk], blk, x0, x1, z0, z1); a = ausschnitt(v[blk], blk, x0, x1, z0, z1)
        if a.shape != n.shape: a = np.asarray(Image.fromarray(a).resize((n.shape[1], n.shape[0]), Image.LANCZOS))
        g = speichern(paar(a, n, '%s: links Standardmosaik NAIP, rechts Bodenbild (%s) | x %d … %d, z %d … %d' % (name, stufe, x0, x1, z0, z1)), KON + name + '.jpg')
        print(name, n.shape, g, 'Byte')
    if 'karte' in b:
        k = Image.fromarray(b['karte']).resize((1024, 1024), Image.LANCZOS); print('uebersicht_karte', speichern(k, KON + 'uebersicht_karte.jpg'))
        kv = Image.fromarray(v['karte']).resize((1024, 1024), Image.LANCZOS)
        print('uebersicht_karte_vergleich', speichern(paar(np.asarray(kv), np.asarray(k), 'Rasterbereich 6,1 km: links Standardmosaik, rechts Bodenbild karte', 2048), KON + 'uebersicht_karte_vergleich.jpg'))
    if 'fein' in b:
        f = Image.fromarray(b['fein']).resize((640, 1280), Image.LANCZOS); fv = Image.fromarray(v['fein']).resize((640, 1280), Image.LANCZOS)
        print('uebersicht_fein', speichern(paar(np.asarray(fv), np.asarray(f), 'Feinbereich 2 × 4 km: links Standardmosaik, rechts Bodenbild fein', 1288), KON + 'uebersicht_fein.jpg'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'fertig')
