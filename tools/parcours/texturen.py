# Bereitet die Poly-Haven-Texturen (CC0, 1k) für den Parcours auf: je Satz <kurz>_farbe.jpg (sRGB, Mikro-Verschattung eingerechnet,
# einfärbbare Sätze grau mit mittlerer Helligkeit), <kurz>_normal.jpg (OpenGL) und <kurz>_orm.jpg (R Verschattung, G Rauheit, B Metall).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I tools/parcours/texturen.py <rohordner> <zielordner>
# Danach packt tools/parcours/astc.cjs die JPG als ASTC (.bin). Quellen und Lizenz: docs/QUELLEN-parcours.md
import os, sys
import numpy as np
from PIL import Image

roh, ziel = sys.argv[1], sys.argv[2]
os.makedirs(ziel, exist_ok=True)

# kurz: (Poly-Haven-Name, einfärbbar, Helligkeitsziel der Graufassung, Kantenlänge in Pixeln)
SAETZE = {
    'asphalt': ('asphalt_track', False, None, 1024),
    'beton': ('concrete_floor_worn_001', False, None, 512),
    'gras': ('grass_ground', False, None, 1024),
    'container': ('container_side', True, 0.62, 1024),
    'blech': ('box_profile_metal_sheet', True, 0.66, 1024),
    'rolltor': ('painted_metal_shutter', True, 0.70, 512),
    'betonwand': ('concrete_wall_008', False, None, 512),       # Sichtbeton (bis 24.12. precast_concrete_wall: sah aus wie Bruchstein)
    'holz': ('wood_planks_grey', False, None, 512),            # Bohlen der Tribüne
    'stahl': ('metal_plate_02', False, None, 512),
}


def lesen(name, art, kante, modus='RGB'):
    p = os.path.join(roh, name, f'{name}_{art}_1k.jpg')
    if not os.path.exists(p):
        return None
    im = Image.open(p).convert(modus)
    if im.size[0] != kante:
        im = im.resize((kante, kante), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def schreiben(arr, pfad, q=90):
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(pfad, quality=q, subsampling=0, optimize=True)


for kurz, (name, faerbbar, ziel_hell, kante) in SAETZE.items():
    farbe, normal, arm = lesen(name, 'diff', kante), lesen(name, 'nor_gl', kante), lesen(name, 'arm', kante)
    if farbe is None:
        print('fehlt', name); continue
    f = lin(farbe)
    if arm is not None:
        f = f * (0.35 + 0.65 * arm[..., :1])          # Mikro-Verschattung in die Farbe, die Verschattung der Karte kommt extra
    if faerbbar:
        g = f @ np.array([0.2126, 0.7152, 0.0722])
        g = g / max(1e-4, float(np.median(g))) * ziel_hell
        f = np.repeat(g[..., None], 3, axis=2)
    schreiben(srgb(f), os.path.join(ziel, kurz + '_farbe.jpg'))
    if normal is not None:
        schreiben(normal, os.path.join(ziel, kurz + '_normal.jpg'), 92)
    if arm is not None:
        schreiben(arm, os.path.join(ziel, kurz + '_orm.jpg'), 90)
    print(kurz, name, kante)
