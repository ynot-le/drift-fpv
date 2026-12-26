# Kontrolle Fernsicht (Hilfsskript, Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I <datei>). Liest nur, schreibt höchstens nach roh/commons.
import json, urllib.request, urllib.parse, io, time
from PIL import Image, ImageDraw
L = json.load(open('roh/commons/liste.json'))
wahl = [o for o in L if o['t'].startswith('File:View from Teufelsberg Berlin 2021-11-10') or o['t'] in ('File:Berlin Panorama Teufelsberg.jpg', 'File:View Berlin Teufelsberg.jpg', 'File:Panorama blick vom teufelsberg.jpg')]
def hol(url, ziel):
    r = urllib.request.Request(url, headers={'User-Agent': 'drift-recherche/1.0'})
    d = urllib.request.urlopen(r, timeout=60).read(); open(ziel, 'wb').write(d); return d
bilder = []
for i, o in enumerate(wahl):
    ziel = 'roh/commons/c%02d.jpg' % i
    try: d = hol(o['thumb'], ziel)
    except Exception as ex: print('Fehler', o['t'], ex); continue
    im = Image.open(io.BytesIO(d)).convert('RGB'); bilder.append((i, o, im)); print(i, o['t'], im.size, o['cam'], o['fl'], o['datum'], o['lic'], o['art'], flush=True)
    time.sleep(.5)
# Kontaktbogen
B = 600; zeilen = []
for i, o, im in bilder:
    t = im.copy(); t.thumbnail((B, B)); zeilen.append((i, t))
H = sum(t.size[1] + 18 for _, t in zeilen); K = Image.new('RGB', (B, H), (0, 0, 0)); y = 0; dr = ImageDraw.Draw(K)
for i, t in zeilen: dr.text((4, y + 2), 'c%02d' % i, fill=(255, 255, 0)); K.paste(t, (0, y + 18)); y += t.size[1] + 18
K.save('roh/commons/bogen.jpg', quality=85); json.dump([dict(i=i, **o) for i, o, _ in bilder], open('roh/commons/wahl.json', 'w'), ensure_ascii=False, indent=1)
