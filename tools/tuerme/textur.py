# Farbbild der Türme für das Spiel: Atlas (atlas.py, 4096², v = 0 unten) mit Rand für die Verkleinerungsstufen.
# Genutzt sind nur die Texel unter den Dreiecken (Stufe nah, UV je Ecke); alles andere füllt ein Push-Pull-Verfahren mit den Farben der Nachbarn,
# damit die kleinen Stufen (ASTC mit allen Stufen, aus 200 m und weiter) an den Inselkanten keine grauen oder schwarzen Fugen zeigen.
# Aufruf: python -I textur.py <arbeitsordner> <ziel.jpg> [qualität]      schreibt das JPG (sRGB) und textur_stat.json
import sys, os, json, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation
A, ZIEL = sys.argv[1], sys.argv[2]; Q = int(sys.argv[3]) if len(sys.argv) > 3 else 90
Image.MAX_IMAGE_PIXELS = None
bild = np.asarray(Image.open(f'{A}/atlas.png').convert('RGB')).astype(np.float32)
H, W = bild.shape[:2]
# genutzte Texel: alle drei Stufen (die gröberen haben dieselben Inseln, aber andere Kanten)
maske_bild = Image.new('L', (W, H), 0); z = ImageDraw.Draw(maske_bild)
for stufe in ('nah', 'mittel', 'fern'):
    uv = np.load(f'{A}/stufe_{stufe}.npz')['UV']                              # (n, 3, 2), v = 0 unten
    px = uv[..., 0] * W; py = (1 - uv[..., 1]) * H                           # Bildzeile 0 = oben = v 1
    for t in range(len(uv)):
        z.polygon([(px[t, 0], py[t, 0]), (px[t, 1], py[t, 1]), (px[t, 2], py[t, 2])], fill=255, outline=255)
genutzt = np.asarray(maske_bild) > 0
halten = binary_dilation(genutzt, iterations=2)
# Push-Pull: Mittel der gehaltenen Texel je Stufe, dann von grob nach fein in die Lücken
c = bild * halten[..., None]; w = halten.astype(np.float32)
stufen = []
while c.shape[0] > 1:
    stufen.append((c, w))
    h2, w2 = c.shape[0] // 2, c.shape[1] // 2
    c = c.reshape(h2, 2, w2, 2, 3).sum((1, 3)); w = w.reshape(h2, 2, w2, 2).sum((1, 3))
farbe = c / np.maximum(w, 1e-6)[..., None]
for c, w in reversed(stufen):
    grob = np.repeat(np.repeat(farbe, 2, 0), 2, 1)
    farbe = np.where((w > 0)[..., None], c / np.maximum(w, 1e-6)[..., None], grob)
aus = np.where(halten[..., None], bild, farbe)
Image.fromarray(np.clip(np.round(aus), 0, 255).astype(np.uint8)).save(ZIEL, quality=Q, optimize=True, progressive=False)
st = {'groesse': [W, H], 'genutzt_prozent': round(float(genutzt.mean() * 100), 1), 'gehalten_prozent': round(float(halten.mean() * 100), 1), 'jpg_kb': os.path.getsize(ZIEL) // 1024, 'qualitaet': Q}
json.dump(st, open(f'{A}/textur_stat.json', 'w'), indent=1)
print(json.dumps(st))
