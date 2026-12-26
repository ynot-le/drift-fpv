# Heldenbauten: Stahlbilder nachstellen und ASTC neu packen (.bin mit SHA-1 des JPG wie tools/astc.cjs).
#   farbe: Stahlbild entsättigen und abdunkeln (rostiger Hüttenstahl, nicht rotbraun wie Lack); nur einmal anwenden (Sättigung wirkt sonst mehrfach)
#   orm:   Rost ist kein Metall: Metall auf ein Fünftel, Rauheit Richtung 0,75. Wirkt nur, solange das Metall-Mittel über 0,5 liegt (mehrfach aufrufbar)
# Aufruf: python -I stahl_ton.py <ordner> <astc-werkzeug> farbe|orm [sättigung]
import sys, os, hashlib, subprocess
import numpy as np
from PIL import Image
ordner, werkzeug, was = sys.argv[1], sys.argv[2], sys.argv[3]

def packen(jpg, block):
    b = jpg[:-4] + '.bin'; subprocess.run([werkzeug, str(block), jpg, b], check=True, stdout=subprocess.DEVNULL)
    open(b, 'ab').write(hashlib.sha1(open(jpg, 'rb').read()).digest())

if was == 'farbe':
    jpg = os.path.join(ordner, 'stahl_farbe.jpg'); satt = float(sys.argv[4]) if len(sys.argv) > 4 else .62; ziel = np.array([104., 80., 66.])
    a = np.asarray(Image.open(jpg).convert('RGB'), np.float32) / 255
    lin = a ** 2.2; L = (lin * [.2126, .7152, .0722]).sum(-1, keepdims=True); lin = L + satt * (lin - L)
    s = (np.clip(lin, 0, 1) ** (1 / 2.2)) * 255; s *= ziel / s.reshape(-1, 3).mean(0)
    Image.fromarray(np.clip(s, 0, 255).astype(np.uint8)).save(jpg, quality=90); packen(jpg, 4)
    print('Stahl neu getönt, Mittel', np.asarray(Image.open(jpg)).reshape(-1, 3).mean(0).round(1))
elif was == 'orm':
    orm = os.path.join(ordner, 'stahl_orm.jpg'); o = np.asarray(Image.open(orm).convert('RGB'), np.float32) / 255
    if o[..., 2].mean() > .5:
        o[..., 1] = np.clip(.35 + .6 * o[..., 1], 0, 1); o[..., 2] = np.clip(o[..., 2] * .22, 0, 1)
        Image.fromarray(np.round(o * 255).astype(np.uint8)).save(orm, quality=92); packen(orm, 8)
        print('Stahl-ORM angepasst: Mittel', np.asarray(Image.open(orm)).reshape(-1, 3).mean(0).round(1))
    else: print('Stahl-ORM schon angepasst, Metall-Mittel', round(float(o[..., 2].mean()), 3))
