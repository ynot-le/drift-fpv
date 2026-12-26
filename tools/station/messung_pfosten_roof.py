# Messung der Fassadenpfosten im Panorama teufelsberg_roof (Ergebnis: Abstand ~10,3 Grad -> 35 Pfosten).
# ~/drift/venv/bin/python -I messung_pfosten_roof.py fotos/teufelsberg_roof.jpg
import math, os, sys
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
im = np.asarray(Image.open(sys.argv[1]).convert('L'), np.float32)
W = im.shape[1]; X0 = 6250; Y0 = 780
def peaks(y0, y1):
    prof = im[Y0 + y0:Y0 + y1, X0:X0 + 1170].mean(0)
    base = np.convolve(prof, np.ones(61) / 61, 'same')
    d = prof - base
    pk = [i for i in range(3, len(d) - 3) if d[i] > 18 and d[i] == d[i - 3:i + 4].max()]
    return pk
cam = (-20.3, -128.2); ax = (-38.74, -135.47)
def phi_von(x):
    az = ((X0 + x) / W * 360 - 8.3) % 360
    dx, dz = math.sin(math.radians(az)), -math.cos(math.radians(az))
    ox, oz = cam[0] - ax[0], cam[1] - ax[1]
    b = ox * dx + oz * dz; c = ox * ox + oz * oz - 8.12 ** 2; disc = b * b - c
    if disc < 0:
        return None
    t = -b - math.sqrt(disc)
    px, pz = ox + t * dx, oz + t * dz
    return math.degrees(math.atan2(pz, px)) % 360
alle = []
for (y0, y1) in ((330, 410), (620, 760), (40, 110)):
    pk = peaks(y0, y1)
    ph = [round(phi_von(x), 1) for x in pk if phi_von(x) is not None]
    print((y0, y1), pk); print('  phi', ph)
    alle += ph
np.save(os.path.expanduser('~/drift/teufelsberg/station/vorschau/phi_roof.npy'), np.array(alle))
