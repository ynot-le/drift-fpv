# Baumbilder für den Parcours: aus dem Fernbild-Atlas des Waldes (assets/wald/impostor.webp, eigene Arbeit, siehe assets/wald/wald.json)
# je Art die Seitenansicht von vorn und von der Seite (Elevation 4°, Azimut 0° und 90°). Ergebnis assets/parcours/baeume.webp, 4×4 Kacheln zu 256 px:
# Kachel = Art * 2 + Ansicht, Spalte = Kachel % 4, Zeile = Kachel // 4 von oben. Reihenfolge der Arten wie ARTEN unten (src/parcours.js zählt mit).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I tools/parcours/baeume.py assets/wald assets/parcours
import json, os, sys
import numpy as np
from PIL import Image

quelle, ziel = sys.argv[1], sys.argv[2]
info = json.load(open(os.path.join(quelle, 'wald.json')))['impostor']
ARTEN = ['kiefer', 'altkiefer', 'eiche', 'birke', 'pappel', 'ahorn', 'linde', 'robinie']
atlas = Image.open(os.path.join(quelle, info['datei'])).convert('RGBA')
k, spalten = info['kachel_px'], info['spalten']
neu = Image.new('RGBA', (4 * k, 4 * k), (0, 0, 0, 0))
for a, art in enumerate(ARTEN):
    for ansicht in range(2):
        i = info['arten'].index(art) * 16 + 0 * 4 + ansicht
        kachel = atlas.crop((i % spalten * k, i // spalten * k, i % spalten * k + k, i // spalten * k + k))
        n = a * 2 + ansicht
        neu.paste(kachel, (n % 4 * k, n // 4 * k))
# Farbe unter durchsichtigen Pixeln mit der Farbe der nächsten Blätter auffüllen (Pyramide, von fein nach grob), sonst säumen die kleineren Mip-Stufen das Laub dunkel
a = np.asarray(neu.getchannel('A')).astype(np.float32) / 255
c = np.asarray(neu.convert('RGB')).astype(np.float32)
m = (a > 0.03).astype(np.float32)
ergebnis, fehlt = c.copy(), m == 0
cc, mm = c * m[..., None], m
while cc.shape[0] > 1 and fehlt.any():
    h, w = cc.shape[0] // 2, cc.shape[1] // 2
    cc = cc.reshape(h, 2, w, 2, 3).sum((1, 3)); mm = mm.reshape(h, 2, w, 2).sum((1, 3))
    f = c.shape[0] // h
    farbe = np.repeat(np.repeat(cc / np.maximum(mm, 1e-6)[..., None], f, 0), f, 1)
    da = np.repeat(np.repeat(mm > 0, f, 0), f, 1)
    wahl = fehlt & da
    ergebnis[wahl] = farbe[wahl]; fehlt &= ~da
voll = Image.fromarray(np.dstack([ergebnis, a * 255]).round().clip(0, 255).astype(np.uint8), 'RGBA')
voll.save(os.path.join(ziel, 'baeume.webp'), quality=88, method=6)
print('baeume.webp', voll.size, os.path.getsize(os.path.join(ziel, 'baeume.webp')))
