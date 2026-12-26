# Himmel für den Parcours aus einem Poly-Haven-HDRI (CC0, „puresky“): Sonnenstand, Hintergrundbild und Umgebungslicht.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I tools/parcours/himmel.py <hdr> <zielordner> [--belichtung 1.0] [--vorschau]
# Schreibt himmel.jpg (Hintergrund, schon mit ACES wie im Spiel getont, sRGB, nur die obere Halbkugel: Zeile 0 = Zenit, letzte Zeile = Horizont),
# umgebung.hdr (klein, für das Umgebungslicht; unter dem Horizont warmer Boden statt Spiegelung) und himmel.json (Sonne, Dunst).
# Bildlage wie EquirectangularReflectionMapping in three.js: Spalte u = atan2(z, x) / 2π + 0,5, Zeile 0 = oben.
import json, os, struct, sys
import numpy as np
from PIL import Image

arg = sys.argv[1:]
quelle, ziel = arg[0], arg[1]
belichtung = float(arg[arg.index('--belichtung') + 1]) if '--belichtung' in arg else 1.0
soll_azimut = float(arg[arg.index('--azimut') + 1]) if '--azimut' in arg else None   # Sonne dorthin drehen (Grad, 0 = Norden, 90 = Osten)
os.makedirs(ziel, exist_ok=True)


def hdr_lesen(pfad):
    with open(pfad, 'rb') as f:
        daten = f.read()
    i = 0
    while True:
        e = daten.index(b'\n', i)
        zeile = daten[i:e]
        i = e + 1
        if zeile.startswith(b'-Y') or zeile.startswith(b'+Y'):
            t = zeile.split()
            h, b = int(t[1]), int(t[3])
            break
    roh = np.frombuffer(daten, dtype=np.uint8, offset=i)
    bild = np.zeros((h, b, 4), np.uint8)
    p = 0
    for y in range(h):
        if roh[p] == 2 and roh[p + 1] == 2 and roh[p + 2] < 128:
            p += 4
            for k in range(4):
                x = 0
                kanal = bild[y, :, k]
                while x < b:
                    n = int(roh[p]); p += 1
                    if n > 128:
                        n -= 128
                        kanal[x:x + n] = roh[p]; p += 1
                    else:
                        kanal[x:x + n] = roh[p:p + n]; p += n
                    x += n
        else:                                   # ungepackte Zeile
            bild[y] = roh[p:p + 4 * b].reshape(b, 4); p += 4 * b
    e = bild[..., 3].astype(np.int32)
    f = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0)
    return (bild[..., :3].astype(np.float64) * f[..., None]).astype(np.float32)


def hdr_schreiben(pfad, rgb):
    h, b, _ = rgb.shape
    m = rgb.max(axis=2)
    man, ex = np.frexp(m)
    s = np.where(m > 1e-32, man * 256.0 / np.maximum(m, 1e-32), 0)
    rgbe = np.zeros((h, b, 4), np.uint8)
    rgbe[..., :3] = np.clip(rgb * s[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(m > 1e-32, ex + 128, 0).astype(np.uint8)
    with open(pfad, 'wb') as f:
        f.write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n' + f'-Y {h} +X {b}\n'.encode())
        f.write(rgbe.tobytes())                  # ungepackt, liest jeder Leser (auch HDRLoader in three.js)


# ACES wie three.js r180 (tonemapping_pars_fragment, ACESFilmicToneMapping), danach sRGB
EIN = np.array([[0.59719, 0.07600, 0.02840], [0.35458, 0.90834, 0.13383], [0.04823, 0.01566, 0.83777]])
AUS = np.array([[1.60475, -0.10208, -0.00327], [-0.53108, 1.10813, -0.07276], [-0.07367, -0.00605, 1.07602]])


def aces(c, bel):
    c = c * (bel / 0.6)
    c = c @ EIN
    a = c * (c + 0.0245786) - 0.000090537
    b = c * (0.983729 * c + 0.4329510) + 0.238081
    c = (a / b) @ AUS
    return np.clip(c, 0, 1)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


bild = hdr_lesen(quelle)
H, B, _ = bild.shape


def sonne_finden(bild):
    hell = bild @ np.array([0.2126, 0.7152, 0.0722])
    maske = hell > hell.max() * 0.5
    ys, xs = np.nonzero(maske)
    w = hell[ys, xs]
    return hell, maske, float((xs * w).sum() / w.sum()), float((ys * w).sum() / w.sum())


if soll_azimut is not None:
    _, _, sx0, _ = sonne_finden(bild)
    ist = ((sx0 + 0.5) / B - 0.25) * 360            # u = Azimut / 360 + 0,25
    bild = np.roll(bild, int(round((soll_azimut - ist) / 360 * B)), axis=1)
hell = bild @ np.array([0.2126, 0.7152, 0.0722])
zy, zx = np.unravel_index(np.argmax(hell), hell.shape)
# Sonnenschwerpunkt über die hellsten Pixel
maske = hell > hell.max() * 0.5
ys, xs = np.nonzero(maske)
w = hell[ys, xs]
sx, sy = float((xs * w).sum() / w.sum()), float((ys * w).sum() / w.sum())
u, v = (sx + 0.5) / B, (sy + 0.5) / H
phi = (u - 0.5) * 2 * np.pi                  # atan2(z, x)
hoehe = (0.5 - v) * 180.0                    # Grad über dem Horizont
richtung = [float(np.cos(phi) * np.cos(np.radians(hoehe))), float(np.sin(np.radians(hoehe))), float(np.sin(phi) * np.cos(np.radians(hoehe)))]
azimut = float((np.degrees(np.arctan2(richtung[0], -richtung[2])) + 360) % 360)    # 0 = Norden (-z), 90 = Osten (+x)
sonne_rgb = bild[maske].mean(axis=0)

# Horizontfarbe (1° bis 4° über dem Horizont), je Richtung gemittelt, und Gesamtmittel für den Dunst
z0, z1 = int(H * (0.5 - 4 / 180)), int(H * (0.5 - 1 / 180))
horizont = bild[z0:z1].mean(axis=0)              # B × 3
dunst_lin = np.median(horizont, axis=0)

# Hintergrund: unter dem Horizont die Horizontfarbe derselben Spalte, weich übergeblendet (der Boden des Spiels endet im Dunst)
hinter = bild.copy()
reihe = np.arange(H)[:, None]
blende = np.clip((reihe - H * 0.5) / (H * 0.012), 0, 1)[..., None]   # ab dem Horizont über gut 2° ausblenden
hinter = hinter * (1 - blende) + horizont[None, :, :] * blende
ldr = srgb(aces(hinter, belichtung))
Image.fromarray((ldr[: H // 2] * 255 + 0.5).astype(np.uint8)).save(os.path.join(ziel, 'himmel.jpg'), quality=92, subsampling=0, optimize=True)
dunst_srgb = srgb(aces(dunst_lin[None, None, :], belichtung))[0, 0]

# Umgebungslicht: unten ein warmer, dunkler Boden (Beton und Gras im Abendlicht) statt der Spiegelung des Himmels
boden = np.array([0.36, 0.30, 0.24]) * float(np.mean(bild[: H // 2] @ np.array([0.2126, 0.7152, 0.0722]))) * 0.55
um = bild.copy()
blende_u = np.clip((reihe - H * 0.5) / (H * 0.03), 0, 1)[..., None]
um = um * (1 - blende_u) + boden[None, None, :] * blende_u
fb, fh = 512, 256
# auf 512 × 256 mitteln (Blockmittel), die Sonne bleibt als helle Fläche erhalten
um_k = um.reshape(fh, H // fh, fb, B // fb, 3).mean(axis=(1, 3)).astype(np.float32)
hdr_schreiben(os.path.join(ziel, 'umgebung.hdr'), um_k)

# Dunst je Richtung für den Nebel im Spiel: 64 Farben (sRGB, getont wie der Hintergrund), Index = u * 64 wie im Bild
streifen = srgb(aces(horizont.reshape(64, B // 64, 3).mean(axis=1)[None], belichtung))[0]
# Beleuchtungsstärke auf einer waagerechten Fläche (lineare Einheiten des HDR): Himmel ohne Sonne und die Sonne senkrecht, zum Abgleich des Sonnenlichts
el = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
d_omega = (np.cos(el) * (2 * np.pi / B) * (np.pi / H))[:, None]
oben = (el > 0)[:, None] & ~maske
e_himmel = float((hell * np.sin(el)[:, None] * d_omega * oben).sum())
e_sonne = float((hell * d_omega * maske).sum())

info = {
    'quelle': os.path.basename(quelle), 'groesse': [B, H], 'belichtung': belichtung,
    'sonne': {'azimut': round(azimut, 2), 'hoehe': round(float(hoehe), 2), 'richtung': [round(x, 4) for x in richtung], 'farbe_lin': [round(float(x), 3) for x in sonne_rgb / max(sonne_rgb)], 'pixel': [round(sx, 1), round(sy, 1)]},
    'dunst_srgb': [round(float(x), 4) for x in dunst_srgb], 'horizont_srgb': ['#%02x%02x%02x' % tuple(int(round(float(c) * 255)) for c in f) for f in streifen],
    'einstrahlung': {'himmel_waagerecht': round(e_himmel, 4), 'sonne_senkrecht': round(e_sonne, 4)},
    'dunst_hex': '#%02x%02x%02x' % tuple(int(round(x * 255)) for x in dunst_srgb),
    'boden_lin': [round(float(x), 4) for x in boden]
}
json.dump(info, open(os.path.join(ziel, 'himmel.json'), 'w'), indent=1)
print(json.dumps(info))
if '--vorschau' in arg:
    Image.fromarray((ldr * 255 + 0.5).astype(np.uint8)).resize((1024, 512)).save(os.path.join(ziel, 'vorschau.jpg'), quality=85)
