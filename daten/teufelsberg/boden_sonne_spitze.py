# Schattenspitze des Radomturms im Luftbild fein (0,2 m) messen und daraus die Sonnenhoehe rechnen.
# Profil entlang der Schattenachse (Azimut + 180) ab der Turmkuppelmitte, 2 m breit; Spitze = Uebergang dunkel -> hell.
# Sonnenhoehe aus der Spitze: s = dh/tan(h) + r/sin(h) (Strahl tangential ueber die Kugel), dh = Kugelmitte - Oberflaeche an der Spitze.
import sys, os, json, math, numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter
from scipy.optimize import brentq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import spiel, E0, N0, H0, FEIN
Image.MAX_IMAGE_PIXELS = None
az = float(sys.argv[1]) if len(sys.argv) > 1 else 144.5
K = json.load(open(os.path.expanduser('~/drift/teufelsberg/zwischen/kuppeln.json')))['gross']
cx, cy, cz = spiel(K['E'], K['N'], K['mitte_nhn']); r = K['radius']
L = np.asarray(Image.open('out/fein.png').convert('L')).astype(np.float32); L = gaussian_filter(L, 1.5)
M = np.load(os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')); EW, NN = int(M['EW']), int(M['NN'])
def hoehe(k, x, z): return float(map_coordinates(M[k], [[(NN - (N0 - z)) - .5], [(E0 + x - EW) - .5]], order=1)[0]) - H0
for a in (az - 1.5, az, az + 1.5):
    sx, sz = -math.sin(math.radians(a)), math.cos(math.radians(a))
    d = np.arange(30, 80, .2); prof = np.zeros_like(d)
    for q in np.linspace(-1, 1, 5):
        x = cx + sx * d - sz * q; z = cz + sz * d + sx * q
        prof += map_coordinates(L, [(z - FEIN['z0']) / .2 - .5, (x - FEIN['x0']) / .2 - .5], order=1)
    prof /= 5
    # Spitze: erster Punkt (von innen), ab dem das Mittel der naechsten 3 m ueber der Schwelle liegt
    dunkel = np.median(prof[(d > 35) & (d < 50)]); thr = dunkel + 25
    gl = np.convolve(prof, np.ones(15) / 15, mode='same')
    i = np.argmax((gl > thr) & (d > 45)); s = float(d[i])
    x, z = cx + sx * s, cz + sz * s; dg, do = hoehe('dgm', x, z), hoehe('dom', x, z)
    print('Achse %.1f: dunkel %.0f, Spitze bei %.1f m (x %.1f z %.1f), Gelaende y %.1f, DOM y %.1f' % (a + 180 - 360, dunkel, s, x, z, dg, do))
    for name, hs in (('auf Gelaende', dg), ('auf DOM', do)):
        dh = cy - hs; f = lambda e: dh / math.tan(math.radians(e)) + r / math.sin(math.radians(e)) - s
        try: print('   Sonnenhoehe %s: %.1f Grad' % (name, brentq(f, 15, 80)))
        except ValueError: print('   keine Loesung', name)
    if a == az: print('   Profil (alle 2 m):', ' '.join('%d:%.0f' % (dd, v) for dd, v in zip(d[::10], prof[::10])))
