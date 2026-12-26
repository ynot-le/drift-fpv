# Gegenprobe Sonnenstand nur mit Gebaeudeschatten: Schattenwerfer = LoD2-Gebaeude der Station (Hoehe aus DOM1 innerhalb der
# Dachumrisse, sonst DGM1), Empfaenger = DOM1 (auch Kronendach). Bewertet werden alle Bildpunkte bis 45 m um die Gebaeude.
# So stoeren weder Baeume als Schattenwerfer (Laser im Winter, Bild im Sommer) noch ihr Eigenschatten.
# Aufruf: ~/drift/venv/bin/python skripte/boden_sonne_bau.py   (nach boden_sonne.py, nutzt dessen Klassen)
import sys, os, json, math, numpy as np
from scipy import ndimage as nd
from rasterio.features import rasterize
from affine import Affine
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boden_sonne import Ausschnitt, sonnenstand, KONV, PX, bahn, frei
from boden_kontrolle import dachumrisse
from PIL import Image, ImageDraw
erg = {}
for name, box in (('hauptbau', (-160, 80, -280, -20)), ('britisch', (-220, 20, -170, 70))):
    A = Ausschnitt(*box)
    geb = dachumrisse(box=(box[0] + 10, box[1] - 10, box[2] + 10, box[3] - 10))
    m = rasterize([(g.buffer(.5), 1) for g in geb.values()], (A.H, A.W), transform=Affine(PX, 0, box[0], 0, PX, box[2]), fill=0, dtype='uint8').astype(bool)
    A.Hm = np.where(m, A.Hm, A.G)                              # nur Gebaeude werfen Schatten
    nah = nd.binary_dilation(m, iterations=int(45 / PX)) & ~nd.binary_dilation(m, iterations=2)
    r = 6; nah[:r] = nah[-r:] = nah[:, :r] = nah[:, -r:] = False
    Md = np.load(os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz'))
    A.Y, A.X = np.nonzero(nah); A.v = np.log(A.hell[nah] + 8)
    # Empfaenger-Hoehe: DOM (Kronendach, Daecher)
    from boden_sonne import NPZ
    A.h = A.__dict__.get('Hdom', None)
    # DOM erneut fuer die Empfaenger holen
    from scipy.ndimage import map_coordinates
    from umrechnung import E0, N0, H0
    X_, Z_ = np.meshgrid(box[0] + (np.arange(A.W) + .5) * PX, box[2] + (np.arange(A.H) + .5) * PX)
    EW, NN = int(Md['EW']), int(Md['NN'])
    dom = map_coordinates(Md['dom'], np.array([(NN - (N0 - Z_)) - .5, (E0 + X_ - EW) - .5]), order=1, mode='nearest') - H0
    A.h = dom[nah].astype(np.float32)
    print(name, 'Gebaeude', len(geb), 'Bildpunkte', len(A.v), flush=True)
    w, t, a, e = bahn(A, 8 * 60, 11 * 60, 2)
    print(name, 'nur Gebaeude, Sonnenbahn: %02d:%04.1f UTC Azimut %.1f Hoehe %.1f Wert %.3f' % (t // 60, t % 60, a, e, w), flush=True)
    wf, af, ef = frei(A, a, e)
    print(name, 'nur Gebaeude, frei: Azimut %.1f Hoehe %.1f Wert %.3f' % (af, ef, wf), flush=True)
    # Verlauf ueber die Hoehe bei festem Azimut (Trennschaerfe)
    for el in range(38, 55, 2): print('   Hoehe', el, 'Wert %.3f' % A.wert(af, el))
    erg[name] = dict(bahn=dict(zeit_utc=round(t, 1), azimut=round(a, 2), hoehe=round(e, 2), wert=round(w, 4)), frei=dict(azimut=round(af, 2), hoehe=round(ef, 2), wert=round(wf, 4)))
    if name == 'hauptbau':
        S = json.load(open('sonne.json'))
        img = np.asarray(Image.open('out/fein.png'))
        c0, r0 = round((box[0] + 370) / .2), round((box[2] + 700) / .2)
        im = img[r0:r0 + A.H * 5 // 2, c0:c0 + A.W * 5 // 2].copy()
        jj, ii = np.mgrid[0:A.H, 0:A.W]; Yall, Xall = jj.ravel(), ii.ravel()
        for (az_, el_), col in (((a, e), (255, 50, 30)), ((af, ef), (30, 200, 255))):
            Sm = A.schatten(az_, el_, Yall, Xall, dom.ravel().astype(np.float32)).reshape(A.H, A.W)
            Sm = np.kron(Sm, np.ones((5, 5), bool))[::2, ::2][:im.shape[0], :im.shape[1]]
            rand = (Sm ^ np.roll(Sm, 1, 0)) | (Sm ^ np.roll(Sm, 1, 1))
            im[rand] = col
        Image.fromarray(im).resize((im.shape[1] * 4 // 5, im.shape[0] * 4 // 5), Image.LANCZOS).save('kontrolle/boden_sonne.jpg', quality=78, optimize=True)
json.dump(erg, open('sonne_bau.json', 'w'), indent=1); print('FERTIG')
