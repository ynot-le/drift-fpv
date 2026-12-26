# Heldenbauten: Vorher/Nachher-Bilder nebeneinander (links ohne Helden = nur Fotonetz, rechts mit Helden), je Blick ein kleines JPG.
# Aufruf: python -I vergleich.py <vorher-ordner> <nachher-ordner> <ziel-ordner> [breite je Bild, Standard 640] [beschriftung links] [beschriftung rechts]
# (vorher = nachher: Nahblicke mit <name>_vorher.png daneben; Variante (a)/(b): z. B. „(a) Helden + Fotonetz“ „(b) Helden + Hallen, Kern ohne Fotonetz“)
import sys, os
from PIL import Image, ImageDraw
vor, nach, ziel = sys.argv[1:4]; b = int(sys.argv[4]) if len(sys.argv) > 4 else 640
links = sys.argv[5] if len(sys.argv) > 5 else 'vorher: Fotonetz'; rechts = sys.argv[6] if len(sys.argv) > 6 else 'nachher: Heldenbauten'
os.makedirs(ziel, exist_ok=True)
# Liegen beide im selben Ordner (Nahblicke aus test/duisburg_helden.cjs --blicke), heißt das Vorher-Bild <name>_vorher.png
gleich = os.path.abspath(vor) == os.path.abspath(nach)
for n in sorted(os.listdir(nach)):
    if not n.endswith('.png') or n.endswith('_vorher.png'): continue
    v = os.path.join(vor, n[:-4] + '_vorher.png' if gleich else n)
    if not os.path.exists(v): continue
    a, c = Image.open(v).convert('RGB'), Image.open(os.path.join(nach, n)).convert('RGB')
    h = round(a.height * b / a.width); a, c = a.resize((b, h), Image.LANCZOS), c.resize((b, h), Image.LANCZOS)
    m = Image.new('RGB', (2 * b + 6, h), (255, 255, 255)); m.paste(a, (0, 0)); m.paste(c, (b + 6, 0))
    d = ImageDraw.Draw(m)
    for x, t in ((8, links), (b + 14, rechts)):
        d.rectangle([x - 4, 6, x + 7 * len(t) + 4, 22], fill=(0, 0, 0)); d.text((x, 9), t, fill=(255, 255, 255))
    m.save(os.path.join(ziel, n[:-4] + '.jpg'), quality=80)
    print(n[:-4], os.path.getsize(os.path.join(ziel, n[:-4] + '.jpg')))
