# Fernsicht Teufelsberg, Schritt 3: Luftbilder umland (2 m, x/z ±4096, 4096 px) und weit (8 m, x/z ±20480, 5120 px).
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_bilder.py
# Quelle: WMS TrueDOP Sommer 2025 (Geoportal Berlin, dl-de/zero-2-0), Teilbilder aus fern_laden.py.
# Farbkorrektur wie Berlin (daten/boden_lib.py: fertig). Außerhalb Berlins liefert der WMS nichts: dort Farbe aus der
# Umgebung ausgebreitet (Pyramide) und leicht ins Grün-Grau des Umlands gezogen. Gepackt als ASTC 8x8 mit tools/astc.swift,
# Aufbau wie Berlin (5 x UInt32 "ASTM" ..., Stufen, am Ende SHA-1 des JPG).
import os, sys, glob, hashlib, subprocess, json
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, os.path.expanduser('~/drift/repo/daten'))
from boden_lib import fertig

W = os.path.expanduser('~/drift/teufelsberg/fern/'); os.chdir(W); os.makedirs('aus', exist_ok=True); os.makedirs('kontrolle', exist_ok=True)

import urllib.request, io
E0, N0 = 380600.0, 5817750.0
def wms_bild(e0, n0, e1, n1, px):
    u = ('https://gdi.berlin.de/services/wms/truedop_2025_sommer?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap'
         '&LAYERS=truedop_2025_sommer_rgb&STYLES=&CRS=EPSG:25833'
         f'&BBOX={e0:.1f},{n0:.1f},{e1:.1f},{n1:.1f}&WIDTH={px}&HEIGHT={px}&FORMAT=image/png&TRANSPARENT=TRUE')
    try:
        d = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'drift-recherche/1.0'}), timeout=120).read()
        return np.asarray(Image.open(io.BytesIO(d)).convert('RGBA'))
    except Exception:
        return np.zeros((px, px, 4), np.uint8)       # außerhalb Berlins: der Dienst liefert dort nichts
def teil(ordner, n, j, i):
    f = f'{ordner}/t_{j}_{i}.png'
    try: return np.asarray(Image.open(f).convert('RGBA'))
    except Exception: pass
    # Teilbild ganz oder fast ganz außerhalb Berlins: in 4 x 4 kleineren Stücken nachfragen, Fehlendes bleibt leer
    km = 8192 if n == 5 else 2048; halb = km * n / 2; e0 = E0 - halb + km * i; n1 = N0 + halb - km * j; s = km / 4
    a = np.concatenate([np.concatenate([wms_bild(e0 + s * b, n1 - s * (a + 1), e0 + s * (b + 1), n1 - s * a, 256) for b in range(4)], 1) for a in range(4)], 0)
    Image.fromarray(a).save(f); print('  nachgeladen', f, 'gültig', round(float((a[..., 3] > 127).mean()), 3), flush=True)
    return a
def mosaik(ordner, n):
    zeilen = []
    for j in range(n):
        zeilen.append(np.concatenate([teil(ordner, n, j, i) for i in range(n)], 1))
    return np.concatenate(zeilen, 0)

def fuellen(rgb, gueltig):
    """Lücken (außerhalb Berlins) mit dem Mittel der Umgebung füllen: Pyramide hinunter (gewichtet), wieder hinauf."""
    stufen = [(rgb * gueltig[..., None], gueltig.astype(np.float32))]
    while min(stufen[-1][1].shape) > 4:
        c, w = stufen[-1]; h2, w2 = c.shape[0] // 2 * 2, c.shape[1] // 2 * 2
        c = c[:h2, :w2].reshape(h2 // 2, 2, w2 // 2, 2, 3).sum((1, 3)); w = w[:h2, :w2].reshape(h2 // 2, 2, w2 // 2, 2).sum((1, 3))
        stufen.append((c, w))
    c, w = stufen[-1]; bild = c / np.maximum(w, 1e-6)[..., None]
    for c, w in reversed(stufen[:-1]):
        hoch = np.asarray(Image.fromarray(np.clip(bild, 0, 255).astype(np.uint8)).resize((c.shape[1], c.shape[0]), Image.BILINEAR), np.float32)
        hoch = ndimage.gaussian_filter(hoch, (1.5, 1.5, 0))
        eigen = c / np.maximum(w, 1e-6)[..., None]; a = np.clip(w, 0, 1)[..., None]
        bild = eigen * a + hoch * (1 - a)
    return bild

def bauen(name, ordner, n, schaerfe, sig, qualitaet, ziel=None):
    m = mosaik(ordner, n)
    if ziel and m.shape[0] != ziel: m = np.asarray(Image.fromarray(m).resize((ziel, ziel), Image.LANCZOS))   # weit: 8 m -> 20 m (25-MB-Grenze; Fassung 2 vom 23.12.: DGM-Umland und Siedlungshäuser brauchen den Platz)
    m = m.astype(np.float32); gueltig = m[..., 3] > 250
    if not gueltig.all(): gueltig = ndimage.binary_erosion(gueltig, iterations=4)       # dunkle Kante am Stadtrand weg
    print(name, m.shape, 'Anteil ohne Bild', round(1 - float(gueltig.mean()), 4), flush=True)
    rgb = m[..., :3]
    if not gueltig.all():
        voll = fuellen(rgb, gueltig)
        # außerhalb nur die Füllung (vorher: Mischung mit den schwarzen Bildpunkten -> dunkler Saum am Stadtrand);
        # die Füllung nach außen über 25 Bildpunkte leicht entsättigen und abdunkeln (Brandenburg: Wald, Felder; kein Detail)
        rand = ndimage.distance_transform_edt(~gueltig); a = np.clip(rand / 25, 0, 1)[..., None]
        g = voll.mean(-1, keepdims=True); voll = voll * (1 - a) + (g + (voll - g) * .8) * .96 * a
        rgb = np.where(gueltig[..., None], rgb, voll)
    a = fertig(rgb, schaerfe, sig)
    jpg = f'aus/{name}.jpg'; Image.fromarray(a).save(jpg, quality=qualitaet, subsampling=1, optimize=True)
    Image.fromarray(a).resize((1024, 1024 * a.shape[0] // a.shape[1]), Image.LANCZOS).save(f'kontrolle/{name}_klein.jpg', quality=85)
    return jpg

werkzeug = W + 'astc'
if not os.path.exists(werkzeug):
    subprocess.run(['swiftc', '-O', os.path.expanduser('~/drift/repo/tools/astc.swift'), '-o', werkzeug], check=True)
for name, ordner, n, sch, sig, q, ziel in [x for x in (('umland', 'roh/wms2', 4, .30, .8, 90, None), ('weit', 'roh/wms8', 5, .20, .8, 90, 2048)) if len(sys.argv) < 2 or x[0] in sys.argv[1:]]:
    jpg = bauen(name, ordner, n, sch, sig, q, ziel)
    binf = f'aus/{name}.bin'
    print(subprocess.run([werkzeug, '8', jpg, binf], check=True, capture_output=True, text=True).stdout.strip(), flush=True)
    with open(binf, 'ab') as o: o.write(hashlib.sha1(open(jpg, 'rb').read()).digest())
    print(name, 'JPG', os.path.getsize(jpg) >> 10, 'KB, bin', os.path.getsize(binf) >> 10, 'KB', flush=True)
print('FERTIG', flush=True)
