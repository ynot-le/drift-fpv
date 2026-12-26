# Heldenbauten: Kachelbilder eines Satzes auf 512² verkleinern (Ziegel, Beton; der Stahl bleibt 1024²) und ASTC neu packen.
# Aufruf: python -I bilder_klein.py <ordner> <astc-werkzeug> <satz> [<satz> …]
import sys, hashlib, subprocess
import numpy as np
from PIL import Image
ordner, werkzeug = sys.argv[1], sys.argv[2]
for satz in sys.argv[3:]:
    for art, block in (('farbe', 4), ('normal', 8), ('orm', 8)):
        jpg = f'{ordner}/{satz}_{art}.jpg'; b = Image.open(jpg).convert('RGB')
        if b.size[0] <= 512: continue
        k = b.resize((512, 512), Image.LANCZOS)
        if art == 'normal':
            n = np.asarray(k, np.float32) / 127.5 - 1; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
            k = Image.fromarray(np.clip((n + 1) * 127.5, 0, 255).astype(np.uint8))
        k.save(jpg, quality=92 if art != 'farbe' else 90)
        binp = jpg[:-4] + '.bin'; subprocess.run([werkzeug, str(block), jpg, binp], check=True, stdout=subprocess.DEVNULL)
        open(binp, 'ab').write(hashlib.sha1(open(jpg, 'rb').read()).digest())
        print(satz, art, 'neu 512²', flush=True)
