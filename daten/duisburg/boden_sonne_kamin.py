# Sonnenhoehe aus den Schattenspitzen der drei 80-m-Kamine im Luftbild fein (0,2 m), Kamin als Massstab (wie der Radomturm am Teufelsberg).
# Kaminkopf = hoechster DOM1-Punkt am Kamin (y 82,1 bis 82,9). Fuer jede Sonnenhoehe h (40 bis 56 Grad, Schritt 0,25) wird die Spitze
# vorhergesagt: Strahl vom Kopf unter h entlang der Schattenachse (Azimut + 180) bis zur DOM1-Oberflaeche (Dach oder Boden).
# Wert je h = Helligkeit 0,6 bis 2,6 m hinter der Spitze minus 0,6 bis 2,6 m davor, auf der Achse (1,6 m breit gemittelt).
# Die echte Spitze ist dunkel davor und hell dahinter: Das beste h ist die Messung. Kontrollbild je Kamin mit Spitzen fuer drei Hoehen.
# Aufruf auf dem mini in ~/drift/roh/duisburg/boden: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/boden_sonne_kamin.py <azimut>
import sys, os, json, math, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, FEIN
Image.MAX_IMAGE_PIXELS = None
az = float(sys.argv[1]) if len(sys.argv) > 1 else 127.0
M = np.load(os.path.expanduser('~/drift/roh/duisburg/zwischen/hoehen.npz')); EW, NN = int(M['EW']), int(M['NN'])
dom = M['dom'] - H0
def hdom(x, z): return float(map_coordinates(dom, [[(NN - (N0 - z)) - .5], [(E0 + x - EW) - .5]], order=1)[0])
L = np.asarray(Image.open('out/fein_original.png').convert('L')).astype(np.float32)
os.makedirs('kontrolle', exist_ok=True)
erg = []
for name, (kx, kz) in (('kamin_a', (23.5, 47.5)), ('kamin_b', (111.5, -71.5)), ('kamin_c', (169.5, -220.5))):
    # Kopf: hoechster DOM-Punkt im Umkreis 3 m
    best = max(((hdom(kx + dx, kz + dz), kx + dx, kz + dz) for dx in np.arange(-3, 3.1, .5) for dz in np.arange(-3, 3.1, .5)))
    ky, kx, kz = best
    sx, sz = -math.sin(math.radians(az)), math.cos(math.radians(az))        # Schattenrichtung (von der Sonne weg)
    dd = np.arange(5, 160, .1); xs = kx + sx * dd; zs = kz + sz * dd
    surf = map_coordinates(dom, [(NN - (N0 - zs)) - .5, (E0 + xs - EW) - .5], order=1)
    def achse(d):
        v = 0
        for q in np.linspace(-.8, .8, 5):
            x = kx + sx * d - sz * q; z = kz + sz * d + sx * q
            v = v + map_coordinates(L, [(z - FEIN['z0']) / .2 - .5, (x - FEIN['x0']) / .2 - .5], order=1)
        return v / 5
    def spitze(h):
        ray = ky - dd * math.tan(math.radians(h)); k = np.argmax(ray <= surf + .2); return float(dd[k]), float(surf[k])
    hs_ = np.arange(40, 56.01, .25); werte = []
    for h in hs_:
        p, _ = spitze(h)
        werte.append(float(achse(p + np.arange(.6, 2.61, .2)).mean() - achse(p - np.arange(.6, 2.61, .2)).mean()))
    werte = np.array(werte); i = int(np.argmax(werte)); h_mess = float(hs_[i]); p_mess, y_mess = spitze(h_mess)
    soll = {h: spitze(h)[0] for h in (44, 46, 48)}
    breit = hs_[werte >= werte[i] - 10]                                       # Spanne der fast gleich guten Hoehen
    print('%s Kopf y %.2f bei x %.1f z %.1f | beste Hoehe %.2f (Spitze %.1f m auf y %.1f, Sprung %.0f Grauwerte), fast gleich gut %.2f..%.2f'
          % (name, ky, kx, kz, h_mess, p_mess, y_mess, werte[i], breit.min(), breit.max()), flush=True)
    erg.append(dict(name=name, kopf=[round(kx, 1), round(ky, 2), round(kz, 1)], spitze_m=round(p_mess, 1), oberflaeche_y=round(y_mess, 2),
                    hoehe=round(h_mess, 2), sprung=round(werte[i], 1), spanne=[float(breit.min()), float(breit.max())]))
    spitze_m = p_mess
    # Kontrollbild: Ausschnitt um die Schattenachse
    cx, cz = kx + sx * 50, kz + sz * 50; r = 70
    i0, j0 = int((cx - r - FEIN['x0']) / .2), int((cz - r - FEIN['z0']) / .2)
    im = Image.open('out/fein_original.png').crop((i0, j0, i0 + int(2 * r / .2), j0 + int(2 * r / .2))).convert('RGB'); dr = ImageDraw.Draw(im)
    P = lambda x, z: ((x - FEIN['x0']) / .2 - i0, (z - FEIN['z0']) / .2 - j0)
    dr.line([P(kx, kz), P(kx + sx * 130, kz + sz * 130)], fill=(0, 255, 255), width=1)
    for h, v in soll.items(): x, z = P(kx + sx * v, kz + sz * v); dr.ellipse([x - 4, z - 4, x + 4, z + 4], outline=(255, 255 - 60 * (h - 44), 0), width=2)
    x, z = P(kx + sx * spitze_m, kz + sz * spitze_m); dr.rectangle([x - 5, z - 5, x + 5, z + 5], outline=(255, 0, 255), width=2)
    im.resize((700, 700), Image.LANCZOS).save('kontrolle/sonne_%s.jpg' % name, quality=85)
ok = [e['hoehe'] for e in erg if e['hoehe'] == e['hoehe']]
print('Sonnenhoehe aus den Kaminen:', ok, 'Mittel %.1f' % np.mean(ok) if ok else '')
json.dump(dict(azimut=az, kamine=erg), open('sonne_kamin.json', 'w'), indent=1)

# Wahl fuer das Spiel: Hoehe = Median der Kamine, Azimut von der Sonnenbahn des Flugtags zur selben Zeit (boden_sonne.py, sonne.json).
# Gegenprobe: Die freie Suche der Schattenrichtung in boden_sonne.py liefert Azimut 128,1 bzw. 129,2 (Spiel), passt also zur Bahn.
from boden_sonne import sonnenstand
from umrechnung import KONV
hk = float(np.median(ok)); ts = np.arange(500, 600, .1)
t = float(ts[np.argmin([abs(float(sonnenstand(t_)[1]) - hk) for t_ in ts])]); a_, e_ = sonnenstand(t); a_ = float(a_) + KONV; e_ = float(e_)
S = json.load(open('sonne.json')); S['kamine'] = erg
fr = ' und '.join('%s %.1f' % (k.capitalize(), v['frei']['azimut']) for k, v in S.items() if isinstance(v, dict) and 'frei' in v)
S['gewaehlt'] = dict(zeit_utc=round(t, 1), azimut=round(a_, 1), hoehe=round(e_, 1), herkunft=(
    'Schatten im Luftbild DOP10 2024 (Bildflug 14.05.2024): Schattenspitzen der drei 80-m-Kamine (Kopf aus DOM1, Massstab) ergeben die Hoehe %s Grad '
    '(Kamine %s); auf der Sonnenbahn des Flugtags ist das %02d:%02d UTC. Gegenprobe Schattenrichtung (DOM1-Schatten gegen Bildhelligkeit, frei gesucht): Azimut %s'
    % (('%.1f' % e_).replace('.', ','), ' / '.join(('%.2f' % h).rstrip('0').rstrip('.').replace('.', ',') for h in ok), round(t) // 60, round(t) % 60, fr.replace('.', ','))))
json.dump(S, open('sonne.json', 'w'), indent=1); print('gewaehlt:', S['gewaehlt'])
