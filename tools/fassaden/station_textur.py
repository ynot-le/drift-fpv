# station_textur.py <stil> <roh> <fertig>
# Setzt aus den Kanaelen von station.py die Spieltexturen der Stationsstile zusammen (Vorbild textur.py):
# Oberflaechenrauschen, Wasser- und Rostlaeufer, Algen und Spritzschmutz. Ausgabe 1024², horizontal nahtlos.
# Geteilte Fassung: ohne das Graffiti-Band aus den Poly-Haven-Panoramen (die Graffiti sind Werke Dritter), die Waende bleiben schlicht.
import sys, os, json, numpy as np
from PIL import Image
from scipy import ndimage as nd
Image.MAX_IMAGE_PIXELS = None
stil, roh, fertig = sys.argv[1:4]
Z = np.load(f'{roh}/{stil}.npz'); J = json.load(open(f'{roh}/{stil}.json')); W, H = J['breite_m'], J['hoehe_m']
PUTZ,BETON,FUGE,ALU,RAHMEN,STEIN,ZIEGEL,BLECH,STOFF,INNEN,EMAIL,GLAS,STUCK,LAMELLE,GRUEN,ROST = range(1,17)
def halb(x, mittel):
    x = x.astype('f4'); n = x.shape[0] // 2
    return x.reshape(n, 2, n, 2, -1).mean((1, 3)) if mittel else x[::2, ::2]
alb = halb(Z['alb1'], True); nor0 = halb(Z['nor'], True); dat = halb(Z['dat1'], False); loc = halb(Z['loc'], False)
licht = Z['licht'].astype('f4').mean(-1); ao = Z['ao'].astype('f4')[..., 0]; h, w = dat.shape[:2]; pxm = w / W
assert licht.shape == (h, w), licht.shape
def rausch(lo, hi, anis=(1, 1), seed=0):
    """periodisches Rauschen, Wellenlaenge lo..hi Meter, Std 1"""
    g = np.random.default_rng(seed + sum(map(ord, stil))); f = np.fft.rfft2(g.standard_normal((h, w)).astype('f4'))
    fy = np.fft.fftfreq(h, H / h)[:, None] * anis[1]; fx = np.fft.rfftfreq(w, W / w)[None] * anis[0]; r = np.hypot(fx, fy) + 1e-9
    m = np.exp(-(1 / (hi * r)) ** 4 - (lo * r) ** 2) / r ** 1.15; m[0, 0] = 0; n = np.fft.irfft2(f * m, (h, w)).astype('f4'); return n / n.std()
mid = np.rint(dat[..., 0] * 32).astype(int); rnd = dat[..., 1]; rnd2 = dat[..., 2]
ist = lambda *m: np.isin(mid, m)
offen = np.percentile(licht, 90); licht = licht / offen; ao = np.clip(ao, 0, 1); ao /= max(np.percentile(ao, 92), .5); ao = np.clip(ao, 0, 1)
nor = np.stack([nor0[..., 0], nor0[..., 2], -nor0[..., 1]], -1)
zeile = lambda z: np.clip(((H - z) / H * h).astype(int) if isinstance(z, np.ndarray) else int((H - z) / H * h), 0, h - 1)   # Bildzeile zu Hoehe z (oben = H)
zm = (H - (np.arange(h) + .5) / h * H)[:, None] * np.ones((1, w), 'f4')                                                    # Hoehe je Bildpunkt in m
# ---- Oberflaechen
fein, mittel, gross = rausch(.012, .06, seed=1), rausch(.08, .6, seed=2), rausch(1.2, 5, seed=3)
streif = rausch(.45, 4, (1, .12), seed=4)                                         # senkrechte Schlieren (Ablaufspuren)
rauh = np.full((h, w), .85, 'f4'); met = np.zeros((h, w), 'f4'); hoe = np.zeros((h, w), 'f4')
def setz(m, r, me=0, f=0, mi=0, g=0, zu=0, b=0, st=0):
    k = ist(m); rauh[k] = r + (mittel[k] * .03); met[k] = me
    alb[k] *= np.clip(1 + f * fein[k] + mi * mittel[k] + g * gross[k] + zu * (rnd[k] - .5) + st * streif[k], .2, 2)[:, None]; hoe[k] += b * fein[k]
setz(PUTZ, .93, f=.04, mi=.025, g=.025, b=.0009, st=.045); setz(BETON, .9, f=.12, mi=.05, g=.03, zu=.05, b=.0018, st=.04); setz(ZIEGEL, .88, f=.08, mi=.05, g=.03, b=.0011)
setz(FUGE, .95, f=.05, mi=.05); setz(ALU, .5, .55, mi=.02, zu=.08); setz(BLECH, .7, .08, f=.02, mi=.025, g=.025, zu=.05, st=.06); setz(RAHMEN, .55)
setz(ROST, .82, 0, f=.18, mi=.14, g=.06, zu=.25, b=.0022); setz(INNEN, .92)
if stil == 'station_beton':                                                     # Kiesnester und Lunker im Sichtbeton
    k = ist(BETON); nest = np.clip(rausch(.02, .15, seed=7) - 1.6, 0, 2); alb[k] *= (1 - .25 * nest[k])[:, None]; hoe[k] -= .003 * nest[k]
if stil == 'station_putz':                                                      # Ziegel in Abplatzungen und Zumauerungen: verstaubt, nicht frisch rot
    k = ist(ZIEGEL); gr_ = alb[k].mean(-1, keepdims=True); alb[k] = (alb[k] * .55 + gr_ * .45) * .8
if stil == 'station_putz':                                                      # Putzrisse (Netz aus feinen dunklen Linien)
    k = ist(PUTZ); r_ = rausch(.03, 1.2, seed=11); riss = np.exp(-(r_ / .05) ** 2) * np.clip(rausch(.5, 3, seed=12) - .3, 0, 1); alb[k] *= (1 - .35 * riss[k])[:, None]; hoe[k] -= .0015 * riss[k]
# ---- Verwitterung: Wasser- und Rostlaeufer, Algen, Spritzschmutz
def laeufer(quelle, laenge, seed):
    streif = np.clip(rausch(.03, .5, (1, .02), seed=seed) * .5 + .35, 0, 1.6); out = np.zeros((h, w), 'f4'); z = np.zeros(w, 'f4'); ab = np.exp(-(H / h) / laenge)
    for d in range(2 * h):
        y = d % h; z = np.maximum(z * ab, quelle[y] * streif[y]); out[y] = z
    return nd.gaussian_filter(out, (5, 1.5), mode='wrap')
tropf = np.zeros((h, w), 'f4')
LINIEN = {'station_beton': [(4 * k - .42, 0, W) for k in range(1, 6)] + [(2.82, 0, W), (2.35, 13, 14.3), (9.3, 5.4, 6.6)],
          'station_blech': [(z, 0, W) for z in (0, H / 3, 2 * H / 3)],
          'station_putz': [(6.6, 3, 4.4), (6.6, 12, 13.4), (2.7, 15, 16.2), (2.25, 8.6, 9.8), (4.9, 2.1, 3.5), (13.2, 6.6, 8.8), (9.0, 16, 16.9)]}[stil]
for z, a, b in LINIEN: tropf[zeile(z), int(a * pxm):int(b * pxm)] = 1
tropf += .35 * (np.clip(rausch(.3, 2, seed=31), 1.2, 3) - 1.2) * (zm > H - .5)                # Laeufer von oben (Dachkante, falls erreicht)
wasser = laeufer(tropf, {'station_beton': 1.6, 'station_blech': 1.1, 'station_putz': 1.3}[stil], 5)
r_ = ist(ROST); rost_q = (np.roll(r_, 1, 0) & ~r_).astype('f4') + .6 * (np.roll(ist(ALU), 1, 0) & ~ist(ALU))
rost = laeufer(rost_q, {'station_beton': 1.4, 'station_blech': .45, 'station_putz': 1.2}[stil], 6)
aussen = ~ist(INNEN, GLAS)
st_w = {'station_beton': .55, 'station_blech': .35, 'station_putz': .45}[stil]
ecke = np.clip(1 - ao, 0, 1) * np.clip(1 + .45 * mittel, 0, 2)
schmutz = np.clip(st_w * wasser * np.clip(1 + .35 * gross, .2, 1.8) + .22 * ecke, 0, .65) * aussen
alb = alb * (1 - schmutz[..., None]) + alb * np.array([.34, .33, .30], 'f4') * schmutz[..., None]
rk = np.clip(rost * {'station_beton': .7, 'station_blech': .55, 'station_putz': .6}[stil], 0, .8) * aussen * ~ist(ROST)
alb = alb * (1 - rk[..., None]) + np.array([.20, .085, .035], 'f4') * rk[..., None]
algen = np.clip((rausch(.15, 1.5, seed=21) * .5 + .2) * (np.exp(-np.maximum(zm, 0) / .5) * .9 + .5 * wasser), 0, 1) * aussen * {'station_beton': .45, 'station_blech': .2, 'station_putz': .35}[stil]
alb = alb * (1 - algen[..., None]) + np.array([.055, .07, .035], 'f4') * algen[..., None]
spritz = np.clip(1 - zm / .45, 0, 1) * np.clip(.6 + .4 * fein, 0, 1) * aussen * .45                                   # Spritzwasser am Fuss
alb = alb * (1 - spritz[..., None]) + np.array([.10, .085, .065], 'f4') * spritz[..., None]
rauh = np.clip(rauh + .08 * schmutz + .1 * rk, 0, 1)
# ---- Licht einrechnen (Albedo gealterter Wandflaechen wie textur.py)
li = np.clip(licht, 0, 1.25); aus = alb * (1 + .72 * (li - 1))[..., None] * np.where(aussen, .9 * np.clip(1 + .012 * gross, .8, 1.2), 1)[..., None]
# ---- Relief in die Normalen
g = nd.gaussian_filter(hoe, 1.2, mode='wrap'); dx = (np.roll(g, -1, 1) - np.roll(g, 1, 1)) / (2 * W / w); dy = (np.roll(g, 1, 0) - np.roll(g, -1, 0)) / (2 * H / h)
nor[..., 0] -= dx * nor[..., 2]; nor[..., 1] -= dy * nor[..., 2]; nor /= np.linalg.norm(nor, axis=-1, keepdims=True) + 1e-9
# ---- Verkleinern auf 1024 (flaechengemittelt, linear)
def klein(x):
    x = x if x.ndim == 3 else x[..., None]
    return np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(np.pad(x[..., i], ((8, 8), (8, 8)), 'wrap')).astype('f4')).resize((1024, 1024), Image.BOX, box=(8, 8, 8 + w, 8 + h))) for i in range(x.shape[2])], -1)
srgb = lambda x: np.where(x <= .0031308, 12.92 * x, 1.055 * np.clip(x, 1e-9, 1) ** (1 / 2.4) - .055)
n = klein(nor); laenge = np.linalg.norm(n, axis=-1, keepdims=True); n /= laenge; aok = klein(.25 + .75 * ao)
r = klein(rauh); r = np.clip(np.sqrt(np.clip(r ** 4 + np.clip(1 - laenge, 0, .25) * .5, 0, 1)) ** .5, .045, 1)
os.makedirs(fertig, exist_ok=True)
def jpg(x, name, q): Image.fromarray(np.clip(x * 255 + .5, 0, 255).astype('u1')).save(f'{fertig}/{stil}_{name}.jpg', quality=q, subsampling=0, optimize=True)
f = np.clip(klein(np.clip(aus, 0, 1)), 0, 1)
jpg(srgb(f), 'farbe', 90); jpg(n * .5 + .5, 'normal', 91); jpg(np.concatenate([aok, r, klein(met)], -1), 'orm', 88)
json.dump(J, open(f'{fertig}/{stil}.json', 'w'))
print(stil, 'mittlere Farbe', (srgb(f.mean((0, 1))) * 255).round())
