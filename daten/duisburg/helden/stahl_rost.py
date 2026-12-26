# Heldenbauten: Stahlbild aus zwei Poly-Haven-Bildern (CC0) mischen: Gefüge und Blechstöße aus metal_plate_02, Farbe und große Rostflecken
# aus rust_coarse_01. Ergebnis kachelbar (beide Bilder kacheln, gleiche Pixelzahl), mittlere Farbe auf Hüttenrost gezogen, dann ASTC 4×4.
# Aufruf: python -I stahl_rost.py <metal_plate_02/diff.jpg> <rust_coarse_01/diff.jpg> <ziel stahl_farbe.jpg> <astc-werkzeug> [mittel r g b]
import sys, hashlib, subprocess
import numpy as np
from PIL import Image
platte, rost, ziel, werkzeug = sys.argv[1:5]
mittel = np.array([float(v) for v in sys.argv[5:8]]) if len(sys.argv) > 7 else np.array([106., 72., 55.])
A = Image.open(platte).convert('RGB'); n = min(A.size[0], 1024); A = np.asarray(A.resize((n, n), Image.LANCZOS), np.float32) / 255
R = np.asarray(Image.open(rost).convert('RGB').resize((n, n), Image.LANCZOS), np.float32) / 255
lin = lambda a: a ** 2.2
LA = (lin(A) * [.2126, .7152, .0722]).sum(-1, keepdims=True); LA = LA / LA.mean()
# Gefüge der Platte (Stöße, Kratzer) gedämpft auf die Rostfarbe legen; dunkle Stöße bleiben sichtbar
mix = lin(R) * np.clip(LA, 0, 3) ** .75
s = np.clip(mix, 0, 1) ** (1 / 2.2) * 255
s *= mittel / s.reshape(-1, 3).mean(0)
Image.fromarray(np.clip(s, 0, 255).astype(np.uint8)).save(ziel, quality=90)
b = ziel[:-4] + '.bin'; subprocess.run([werkzeug, '4', ziel, b], check=True, stdout=subprocess.DEVNULL)
open(b, 'ab').write(hashlib.sha1(open(ziel, 'rb').read()).digest())
print('Stahlbild gemischt', n, 'px, Mittel', np.asarray(Image.open(ziel)).reshape(-1, 3).mean(0).round(1))
