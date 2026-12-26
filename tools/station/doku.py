# Kontrollbilder fuer docs/kontrolle-teufelsberg/station_*.jpg zusammensetzen
import sys, os
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
R, F, Z = sys.argv[1], sys.argv[2], sys.argv[3]   # render, fotos, ziel
os.makedirs(Z, exist_ok=True)
def beschrift(im, txt):
    d = ImageDraw.Draw(im); d.rectangle([0, 0, 8 + 7 * len(txt), 18], fill=(0, 0, 0)); d.text((4, 3), txt, fill=(255, 255, 255)); return im
def da(n): return os.path.exists(f'{R}/{n}.png')
for key, vers in (('roof', 8.3), ('lookout', -149.0)):
    if not da(f'pano_{key}_modell'):
        continue
    f = Image.open(f'{F}/teufelsberg_{key}.jpg').convert('RGB').resize((1600, 800), Image.LANCZOS)
    a = Image.open(f'{R}/pano_{key}_modell.png').convert('RGB'); b = Image.open(f'{R}/pano_{key}_vor_foto.png').convert('RGB')
    c = Image.new('RGB', (1600, 2400))
    c.paste(beschrift(f, f'Foto Poly Haven teufelsberg_{key} (CC0)'), (0, 0)); c.paste(beschrift(a, 'Modell, gleicher Standpunkt'), (0, 800)); c.paste(beschrift(b, 'Modell vor dem Foto'), (0, 1600))
    c.resize((1200, 1800), Image.LANCZOS).save(f'{Z}/station_pano_{key}.jpg', quality=82)
# Ausschnitte Foto | Modell
for name, foto, box, groesse in (('ausschnitt_turm_vom_dach', 'teufelsberg_roof', (6251, 780, 7421, 2000), None),
                                  ('ausschnitt_lookout_fassade', 'teufelsberg_lookout', (2981, 1138, 5257, 2503), (1138, 683))):
    if not da(name):
        continue
    f = Image.open(f'{F}/{foto}.jpg').convert('RGB').crop(box)
    m = Image.open(f'{R}/{name}.png').convert('RGB')
    if groesse:
        f = f.resize(groesse, Image.LANCZOS)
    m = m.resize(f.size, Image.LANCZOS)
    c = Image.new('RGB', (f.size[0] * 2 + 10, f.size[1]), (255, 255, 255))
    c.paste(beschrift(f, 'Foto'), (0, 0)); c.paste(beschrift(m, 'Modell'), (f.size[0] + 10, 0))
    s = 1600 / c.size[0]
    c.resize((1600, int(c.size[1] * s)), Image.LANCZOS).save(f'{Z}/station_{name.replace("ausschnitt_", "")}.jpg', quality=84)
# Einzelansichten
for n in ('turm_aussen', 'station_ueberblick', 'kuppelloch_aussen', 'kuppelraum_innen', 'kuppelraum_innen_2', 'etage1_blick'):
    if da(n):
        Image.open(f'{R}/{n}.png').convert('RGB').save(f'{Z}/station_{n.replace("station_", "")}.jpg', quality=82)
# Treppenhaus dreiteilig
tl = [n for n in ('treppenhaus', 'treppenauge_hoch', 'aufzugsschacht_hoch') if da(n)]
if tl:
    ims = [Image.open(f'{R}/{n}.png').convert('RGB').resize((640, 360), Image.LANCZOS) for n in tl]
    c = Image.new('RGB', (640 * len(ims) + 10 * (len(ims) - 1), 360), (255, 255, 255))
    for i, (im, n) in enumerate(zip(ims, tl)):
        c.paste(beschrift(im, n), (i * 650, 0))
    c.save(f'{Z}/station_treppenhaus.jpg', quality=84)
print(sorted(os.listdir(Z)))
