# station_ansicht.py: rechtwinklige Ansicht aus einem Panorama (equirektangular) - Hilfe fuer die Graffiti der Stationsstile
# python -I station_ansicht.py <panorama.jpg> <ziel.jpg> <gier_grad> <neigung_grad> <bildwinkel_grad> [breite] [hoehe]
# gier: 0 = Bildmitte des Panoramas, positiv nach rechts. neigung: positiv nach oben.
import sys, numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
Image.MAX_IMAGE_PIXELS = None
def ansicht(P, gier, neigung, fov, b=900, h=600):
    H_, W_ = P.shape[:2]; f = (b / 2) / np.tan(np.radians(fov) / 2)
    u, v = np.meshgrid(np.arange(b) - b / 2 + .5, np.arange(h) - h / 2 + .5)
    d = np.stack([u, -v, np.full_like(u, f)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p, g = np.radians(neigung), np.radians(gier)
    y = d[..., 1] * np.cos(p) + d[..., 2] * np.sin(p); z = -d[..., 1] * np.sin(p) + d[..., 2] * np.cos(p); x = d[..., 0]
    x, z = x * np.cos(g) + z * np.sin(g), -x * np.sin(g) + z * np.cos(g)
    lon = np.arctan2(x, z); lat = np.arcsin(np.clip(y, -1, 1))
    px = (lon / (2 * np.pi) + .5) * W_ - .5; py = (.5 - lat / np.pi) * H_ - .5
    return np.stack([map_coordinates(P[..., c], [py, px], order=1, mode='wrap') for c in range(3)], -1)
if __name__ == '__main__':
    a = sys.argv; P = np.asarray(Image.open(a[1]).convert('RGB'))
    b, h = (int(a[6]), int(a[7])) if len(a) > 7 else (900, 600)
    Image.fromarray(ansicht(P, float(a[3]), float(a[4]), float(a[5]), b, h)).save(a[2], quality=90)
