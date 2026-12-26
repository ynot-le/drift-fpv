# Kontrolle Fernsicht: Vergleichsbilder Render <-> freie Fotos (läuft nach drei panorama.py-Läufen, siehe vergleich.sh).
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I vergleich.py
# 1) fern_panorama_y142.jpg: Rundumbild vom Radomturm (y 142), Azimut-Skala, Marken an den Soll-Richtungen.
# 2) fern_vergleich_commons.jpg: Commons-Foto „Berlin Panorama Teufelsberg" (fred3rik, CC BY-SA 3.0) über dem Render,
#    gleicher Maßstab (133,6 px/°, aus der Kugel–Spitze-Strecke des Fernsehturms im Foto), am Fernsehturm ausgerichtet.
# 3) fern_vergleich_polyhaven.jpg: Poly Haven teufelsberg_lookout (Greg Zaal, CC0) über dem Render aus y 110,
#    Ausrichtung über den Sendemast Scholzplatz (Foto-Spalte 3568 = Azimut 303,4°), 22,756 px/°.
import math, json
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
K = 'kontrolle/'
def schrift(g):
    for f in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc'):   # mit Umlauten und „“
        try: return ImageFont.truetype(f, g)
        except Exception: pass
    try: return ImageFont.load_default(size=g)
    except Exception: return ImageFont.load_default()
F = json.load(open('aus/fern.json'))
TX, TZ = -38.7, -135.5
def az_von(x, z): return (math.degrees(math.atan2(x - TX, -(z - TZ))) + 360) % 360
soll = {'Fernsehturm': az_von(F['fernsehturm']['x'], F['fernsehturm']['z']), 'Funkturm': az_von(F['wahrzeichen']['funkturm']['x'], F['wahrzeichen']['funkturm']['z']),
        'Olympiastadion': az_von(F['wahrzeichen']['olympiastadion']['x'], F['wahrzeichen']['olympiastadion']['z']),
        'Grunewaldturm': az_von(F['wahrzeichen']['grunewaldturm']['x'], F['wahrzeichen']['grunewaldturm']['z'])}
print({k: round(v, 2) for k, v in soll.items()})
# 1) Rundumbild
P = Image.open(K + 'panorama_y142.png').convert('RGB'); w, h = P.size; s = w / 360.0
B = Image.new('RGB', (w, h + 70), (16, 16, 16)); B.paste(P, (0, 0)); d = ImageDraw.Draw(B); f1 = schrift(22); f2 = schrift(26)
for az in range(0, 360, 15):
    x = (az + 180) % 360 * s; d.line([(x, h), (x, h + 12)], fill=(200, 200, 200), width=2)
    d.text((x + 4, h + 12), {0: 'N 0°', 90: 'O 90°', 180: 'S 180°', 270: 'W 270°'}.get(az, f'{az}°'), fill=(220, 220, 220), font=f1)
for k, (name, az) in enumerate(soll.items()):
    x = ((az + 180) % 360) * s; yt = 30 + 38 * (k % 2); x_t = x + 5 if x < w - 420 else x - 400
    d.line([(x, yt), (x, 160)], fill=(255, 210, 0), width=2); d.text((x_t, yt), f'{name} {az:.1f}°', fill=(255, 210, 0), font=f2)
B.save(K + 'fern_panorama_y142.jpg', quality=88)
# 2) Commons-Foto gegen Render (Ausschnitt Azimut 70..83, Höhenwinkel -2..2,5 aus panorama.py)
C = Image.open('roh/commons/c00.jpg').convert('RGB'); R = Image.open(K + 'commons_render.png').convert('RGB')
sp = 133.6; ft_px = 1720; ft_kugel_zeile = 506
rw, rh = R.size; az0, lat1 = 70.0, 2.5
Y_C = 112.0   # Fotohöhe aus dem Foto geschätzt (Funkturmspitze 0,75° über der Fernsehturmkugel)
y_kugel = F['fernsehturm']['y'] + 213.8; hoehe = (y_kugel - Y_C) / math.hypot(F['fernsehturm']['x'] - TX, F['fernsehturm']['z'] - TZ)
r_kugel_zeile = (lat1 - math.degrees(hoehe)) * sp
x0 = ft_px - (soll['Fernsehturm'] - az0) * sp; y0 = ft_kugel_zeile - r_kugel_zeile
Cc = Image.new('RGB', (rw, rh), (0, 0, 0)); Cc.paste(C, (int(round(-x0)), int(round(-y0))))
V = Image.new('RGB', (rw, 2 * rh + 90), (16, 16, 16)); V.paste(Cc, (0, 30)); V.paste(R, (0, rh + 80)); d = ImageDraw.Draw(V)
d.text((8, 4), 'Foto: „Berlin Panorama Teufelsberg" (fred3rik, Wikimedia Commons, CC BY-SA 3.0), am Fernsehturm ausgerichtet, gleicher Maßstab', fill=(230, 230, 230), font=f1)
d.text((8, rh + 52), 'Render fern-Dateien (umland/nah/skyline) vom Radomturm aus y 112 (≈ Fotohöhe), Azimut 70°–83°', fill=(230, 230, 230), font=f1)
for name in ('Funkturm', 'Fernsehturm'):
    x = (soll[name] - az0) * sp; d.line([(x, rh + 80), (x, rh + 120)], fill=(255, 210, 0), width=2); d.text((x + 4, rh + 84), f'{name} {soll[name]:.1f}°', fill=(255, 210, 0), font=f1)
V.save(K + 'fern_vergleich_commons.jpg', quality=90)
# 3) Poly Haven gegen Render (Azimut 296..362, Höhenwinkel -4..6)
L = Image.open('roh/polyhaven/teufelsberg_lookout.jpg').convert('RGB'); R2 = Image.open(K + 'polyhaven_render.png').convert('RGB')
sp2 = 8192 / 360.0; a0 = 296.0
x0 = 3568 + (a0 - 303.4) * sp2; y0 = 2048 - 6 * sp2
L2 = L.crop((int(round(x0)), int(round(y0)), int(round(x0)) + R2.size[0], int(round(y0)) + R2.size[1]))
fak = 2; L2 = L2.resize((L2.size[0] * fak, L2.size[1] * fak), Image.LANCZOS); R2 = R2.resize((R2.size[0] * fak, R2.size[1] * fak), Image.LANCZOS)
rw, rh = R2.size; V = Image.new('RGB', (rw, 2 * rh + 90), (16, 16, 16)); V.paste(L2, (0, 30)); V.paste(R2, (0, rh + 80)); d = ImageDraw.Draw(V)
d.text((8, 4), 'Foto: Poly Haven „teufelsberg_lookout" (Greg Zaal, CC0), über den Sendemast Scholzplatz ausgerichtet (Azimut 303,4°)', fill=(230, 230, 230), font=f1)
d.text((8, rh + 52), 'Render vom Radomturm y 110 (≈ Fotohöhe), Azimut 296°–362°', fill=(230, 230, 230), font=f1)
for name, az in (('Sendemast Scholzplatz', 303.4), ('Glockenturm', 343.1), ('Schornstein', 353.1), ('Olympiastadion', soll['Olympiastadion'])):
    x = (az - a0) * sp2 * fak; d.line([(x, rh + 80), (x, rh + 120)], fill=(255, 210, 0), width=2); d.text((x + 4, rh + 84), f'{name} {az:.1f}°', fill=(255, 210, 0), font=f1)
V.save(K + 'fern_vergleich_polyhaven.jpg', quality=90)
print('FERTIG')
