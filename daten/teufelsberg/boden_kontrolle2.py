# Uebersichtsbilder: Luftbild karte mit Kartenrand (weiss), Feinbereich (gelb), Teufelssee (blau); Belagskarte neben dem Luftbild.
import sys, os, json, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import KARTE, FEIN
Image.MAX_IMAGE_PIXELS = None
k = Image.open('out/karte.jpg').resize((1024, 1024), Image.LANCZOS); d = ImageDraw.Draw(k)
P = lambda x, z: ((x + 1024) / 2, (z + 1024) / 2)
d.rectangle([P(KARTE['x0'], KARTE['z0']), P(KARTE['x1'], KARTE['z1'])], outline=(255, 255, 255), width=2)
d.rectangle([P(FEIN['x0'], FEIN['z0']), P(FEIN['x1'], FEIN['z1'])], outline=(255, 210, 0), width=2)
for w in json.load(open('gelaende.json'))['wasser']: d.line([P(x, z) for x, z in w['umriss'] + w['umriss'][:1]], fill=(60, 140, 255), width=2)
k.save('kontrolle/boden_luftbild.jpg', quality=80, optimize=True)
m = Image.open('out/maske.jpg'); f = Image.open('out/karte.jpg')
a = m.resize((700, 700), Image.NEAREST); b = f.resize((700, 700), Image.LANCZOS)
o = Image.new('RGB', (1400, 700)); o.paste(b, (0, 0)); o.paste(a, (700, 0)); o.save('kontrolle/boden_maske.jpg', quality=80, optimize=True)
# Ausschnitt Station 400 m: Luftbild, Maske, Mischung
bx = (-240, 160, -340, 60); c = lambda im, s: im.crop((int((bx[0] + 1024) * s), int((bx[2] + 1024) * s), int((bx[1] + 1024) * s), int((bx[3] + 1024) * s)))
lb = c(f, 2).resize((600, 600), Image.LANCZOS); mk = c(m, 1).resize((600, 600), Image.NEAREST)
mix = Image.blend(lb, mk, .45); o = Image.new('RGB', (1200, 600)); o.paste(lb, (0, 0)); o.paste(mix, (600, 0)); o.save('kontrolle/boden_maske_station.jpg', quality=80, optimize=True)
print('FERTIG')
