# station_skelett_textur.py <roh> <fertig>
# Hauptbau der Abhoerstation (Teil bWqZ2w): aus den Kanaelen von station.py (Stil station_skelett, Modul 20 x 17,5 m) entstehen
# zwei Wandstile, die gebaeude_bauen.py je Wandstueck nach der Hoehe zuordnet:
#   station_wandbild  Erdgeschoss 0-5 m ueber dem Bezug, Modul 80 x 5 m (4096 x 256): Mauerwerk, Gitterstuetzen
#   station_skelett   5-17,5 m, Modul 40 x 12,5 m (2048 x 640): offene Geschosse (dunkles Inneres mit gebackenem Licht und
#                     Verdeckung), Deckenkanten mit Schmutz, rostrote Stuetzen und Randtraeger, Gelaender, Bruestung aus Beton
# Geteilte Fassung: ohne Wandbilder, bemalte Innenwaende und Bruestungsschrift (Werke Dritter), alle Flaechen schlicht.
# Verwitterung (Wasser- und Rostlaeufer, Algen, Spritzschmutz) wie station_textur.py, Rauschen mit 40 m Periode (beide nahtlos).
import sys, os, json, numpy as np
from PIL import Image
from scipy import ndimage as nd
Image.MAX_IMAGE_PIXELS = None
roh, fertig = sys.argv[1:3]
stil = 'station_skelett'
Z = np.load(f'{roh}/{stil}.npz'); J = json.load(open(f'{roh}/{stil}.json')); W, H = J['breite_m'], J['hoehe_m']   # 20 x 17,5
PUTZ,BETON,FUGE,ALU,RAHMEN,STEIN,ZIEGEL,BLECH,STOFF,INNEN,EMAIL,GLAS,STUCK,LAMELLE,GRUEN,ROST = range(1,17)
def halb(x, mittel):
    x = x.astype('f4'); a, b = x.shape[0] // 2, x.shape[1] // 2
    return x.reshape(a, 2, b, 2, -1).mean((1, 3)) if mittel else x[::2, ::2]
alb = halb(Z['alb1'], True); nor0 = halb(Z['nor'], True); dat = halb(Z['dat1'], False)
licht = Z['licht'].astype('f4').mean(-1); ao = Z['ao'].astype('f4')[..., 0]; del Z
h, w = dat.shape[:2]; pxm = w / W; assert licht.shape == (h, w), (licht.shape, h, w)
mid = np.rint(dat[..., 0] * 32).astype(np.int16); rnd = dat[..., 1]; del dat
ist = lambda *m: np.isin(mid, m)
nor = np.stack([nor0[..., 0], nor0[..., 2], -nor0[..., 1]], -1); del nor0
def rausch(lo, hi, shape, groesse, anis=(1, 1), seed=0):
    """periodisches Rauschen, Wellenlaenge lo..hi Meter, Std 1; shape in Pixeln, groesse (Breite, Hoehe) in m"""
    hh, ww = shape; g = np.random.default_rng(seed + 977); f = np.fft.rfft2(g.standard_normal((hh, ww)).astype('f4'))
    fy = np.fft.fftfreq(hh, groesse[1] / hh)[:, None] * anis[1]; fx = np.fft.rfftfreq(ww, groesse[0] / ww)[None] * anis[0]; r = np.hypot(fx, fy) + 1e-9
    m = np.exp(-(1 / (hi * r)) ** 4 - (lo * r) ** 2) / r ** 1.15; m[0, 0] = 0; n = np.fft.irfft2(f * m, (hh, ww)).astype('f4'); return n / n.std()
zm = (H - (np.arange(h) + .5) / h * H)[:, None] * np.ones((1, w), 'f4')
# ---- Oberflaechen (Periode des Moduls, 20 m)
fein, mittel, gross = rausch(.012, .06, (h, w), (W, H), seed=1), rausch(.08, .6, (h, w), (W, H), seed=2), rausch(1.2, 5, (h, w), (W, H), seed=3)
rauh = np.full((h, w), .9, 'f4'); met = np.zeros((h, w), 'f4'); hoe = np.zeros((h, w), 'f4')
def setz(m, r, f=0, mi=0, g=0, zu=0, b=0):
    k = ist(m); rauh[k] = r + mittel[k] * .03
    alb[k] *= np.clip(1 + f * fein[k] + mi * mittel[k] + g * gross[k] + zu * (rnd[k] - .5), .2, 2)[:, None]; hoe[k] += b * fein[k]
setz(BETON, .9, f=.12, mi=.06, g=.04, zu=.06, b=.0018); setz(STEIN, .9, f=.07, mi=.05, g=.03, zu=.1, b=.0012); setz(FUGE, .95, f=.05, mi=.05)
setz(ROST, .8, f=.2, mi=.16, g=.08, zu=.2, b=.002); setz(LAMELLE, .7, f=.08, mi=.1, zu=.1); setz(RAHMEN, .62, f=.05, mi=.12, zu=.15)
setz(EMAIL, .72, f=.05, mi=.06, g=.05, b=.0006); setz(INNEN, .95, f=.1, mi=.08, g=.06, zu=.12); setz(STOFF, .95, f=.1, mi=.08, g=.06); setz(STUCK, .6)
# Mauerwerk (frueher Malgrund der Wandbilder), Fugen, Gelaender und Rueckwand grau im Ton des Betons, gleiche Helligkeit;
# nimmt auch die Kantenfarben der bunten Platzhalter hinter dem Gelaender weg
ton = alb[ist(BETON)].mean(0); ton = ton / ton.mean()
k = ist(BETON, STEIN, FUGE, RAHMEN, LAMELLE, STOFF); alb[k] = alb[k].mean(-1, keepdims=True) * ton
# Bruestung: Beton statt dunkelblauem Anstrich
k = ist(EMAIL); alb[k] = alb[ist(BETON)].mean(0) * .85 * np.clip(1 + .12 * fein[k] + .06 * mittel[k] + .04 * gross[k] + .06 * (rnd[k] - .5), .2, 2)[:, None]; rauh[k] = .9 + mittel[k] * .03
# Trennwaende und Rueckwand innen: schlichter Beton, so hell wie zuvor die Bilder (Leuchtdichte 0,285 linear), nach Lage im Modul
grau = np.array([.29, .285, .27], 'f4')[None, None] * np.clip(1 + .1 * mittel + .08 * gross + .06 * (rnd - .5), .6, 1.4)[..., None]
blatt = np.zeros((h, w, 3), 'f4'); bh_ = int(2.6 * pxm)
for z0 in (5.3, 10.4): r1 = int((H - z0) / H * h); blatt[r1 - bh_:r1] = grau[r1 - bh_:r1]
k = ist(STUCK); alb[k] = grau[k] * .42; k = ist(STOFF); alb[k] = alb[k] * .4 + blatt[k] * .2                     # tief drinnen: gedaempft
del grau, blatt
# Stahl: rote Farbe blaettert, darunter Rost (dunkler, brauner)
k = ist(ROST); bl = np.clip(rausch(.05, .5, (h, w), (W, H), seed=8) - .4, 0, 1.5)[k]; alb[k] = alb[k] * (1 - .5 * bl[:, None]) + np.array([.09, .045, .025], 'f4') * .5 * bl[:, None]
# ---- Licht: aussen halb eingerechnet (wie station_textur.py), innen ganz (das Spiel beleuchtet die Wand sonst wie eine Aussenflaeche)
innen = ist(INNEN, STUCK, STOFF); aussen = ~innen
offen = np.percentile(licht[ist(BETON, STEIN, EMAIL)], 90); li = licht / offen
ao = np.clip(ao / max(np.percentile(ao[aussen], 92), .5), 0, 1)
aus = alb * np.where(innen, .9 * np.clip(li * 2.2, 0, 1) ** .85, 1 + .72 * (np.clip(li, 0, 1.25) - 1))[..., None]
aok = np.where(innen, np.minimum(.25 + .75 * ao, .15 + .8 * np.clip(li * 2.2, 0, 1)), .25 + .75 * ao)
print('Licht: offen', round(float(offen), 3), 'innen Mittel', round(float(li[innen].mean()), 3), 'Albedo innen', np.round(aus[innen].mean(0), 3), 'aussen', np.round(aus[aussen].mean(0), 3))
del alb, licht, li, ao
# ---- Relief in die Normalen
g_ = nd.gaussian_filter(hoe, 1.2, mode='wrap'); dx = (np.roll(g_, -1, 1) - np.roll(g_, 1, 1)) / (2 * W / w); dy = (np.roll(g_, 1, 0) - np.roll(g_, -1, 0)) / (2 * H / h)
nor[..., 0] -= dx * nor[..., 2]; nor[..., 1] -= dy * nor[..., 2]; nor /= np.linalg.norm(nor, axis=-1, keepdims=True) + 1e-9; del g_, dx, dy, hoe
# ---- auf 80 m kacheln (4 Module); Verwitterung mit 40 m Periode
N = 4; WG = W * N
aus = np.tile(aus, (1, N, 1)); nor = np.tile(nor, (1, N, 1)); rauh = np.tile(rauh, (1, N)); met = np.tile(met, (1, N)); aok = np.tile(aok, (1, N))
mid = np.tile(mid, (1, N)); zm = np.tile(zm, (1, N)); w4 = w * N
def r40(lo, hi, anis=(1, 1), seed=0): return np.tile(rausch(lo, hi, (h, w * 2), (2 * W, H), anis, seed), (1, 2))
ist = lambda *m: np.isin(mid, m); innen = ist(INNEN, STUCK, STOFF); aussen = ~innen
zeile = lambda z: int(np.clip((H - z) / H * h, 0, h - 1))
# ---- Verwitterung: Wasser- und Rostlaeufer, Algen, Spritzschmutz (Rauschen mit 40 m Periode, beide Stile nahtlos)
def laeufer(quelle, laenge, seed):
    streif = np.clip(r40(.03, .5, (1, .02), seed=seed) * .5 + .35, 0, 1.6); out = np.zeros((h, w4), 'f4'); z = np.zeros(w4, 'f4'); ab = np.exp(-(H / h) / laenge)
    for d in range(h):
        z = np.maximum(z * ab, quelle[d] * streif[d]); out[d] = z
    return nd.gaussian_filter(out, (4, 1.2), mode='wrap')
tropf = np.zeros((h, w4), 'f4')
for zz in (4.7, 9.5, 14.55, 17.25): tropf[zeile(zz)] = 1                                  # Unterkanten von Decken, Traegern und Abdeckung
wasser = laeufer(tropf, 1.5, 5)
r_ = ist(ROST); rost_q = (np.roll(r_, 1, 0) & ~r_).astype('f4')
rost = laeufer(rost_q, 1.1, 6)
gr40 = r40(1.2, 5, seed=3); mi40 = r40(.08, .6, seed=2); fe40 = r40(.012, .06, seed=1)
schmutz = np.clip(.5 * wasser * np.clip(1 + .4 * gr40, .2, 1.8) + .2 * np.clip(1 - aok, 0, 1) * np.clip(1 + .45 * mi40, 0, 2), 0, .6) * aussen
aus = aus * (1 - schmutz[..., None]) + aus * np.array([.34, .33, .30], 'f4') * schmutz[..., None]
rk = np.clip(rost * .6, 0, .75) * aussen * ~ist(ROST); aus = aus * (1 - rk[..., None]) + np.array([.20, .085, .035], 'f4') * rk[..., None]
algen = np.clip((r40(.15, 1.5, seed=21) * .5 + .2) * (np.exp(-np.maximum(zm, 0) / .5) * .9 + .4 * wasser), 0, 1) * aussen * .4
aus = aus * (1 - algen[..., None]) + np.array([.055, .07, .035], 'f4') * algen[..., None]
spritz = np.clip(1 - zm / .5, 0, 1) * np.clip(.6 + .4 * fe40, 0, 1) * aussen * .5
aus = aus * (1 - spritz[..., None]) + np.array([.10, .085, .065], 'f4') * spritz[..., None]
rauh = np.clip(rauh + .08 * schmutz + .1 * rk, 0, 1)
# ---- Ausgabe: Erdgeschoss 0-5 m (80 m) und Skelett 5-17,5 m (40 m), Verkleinern 2:1 (flaechengemittelt, linear)
def klein(x, f=2):
    x = x if x.ndim == 3 else x[..., None]; hh, ww = x.shape[:2]
    return x.reshape(hh // f, f, ww // f, f, -1).mean((1, 3))
srgb = lambda x: np.where(x <= .0031308, 12.92 * x, 1.055 * np.clip(x, 1e-9, 1) ** (1 / 2.4) - .055)
os.makedirs(fertig, exist_ok=True); masse = {}
def ausgabe(name, r0, r1, c1, breite_m, hoehe_m, achsen):
    sl = (slice(r0, r1), slice(0, c1))
    n = klein(nor[sl]); laenge = np.linalg.norm(n, axis=-1, keepdims=True); n /= laenge
    r = klein(rauh[sl]); r = np.clip(np.sqrt(np.clip(r ** 4 + np.clip(1 - laenge, 0, .25) * .5, 0, 1)) ** .5, .045, 1)
    f = np.clip(klein(np.clip(aus[sl], 0, 1)), 0, 1)
    def jpg(x, k, q): Image.fromarray(np.clip(x * 255 + .5, 0, 255).astype('u1')).save(f'{fertig}/{name}_{k}.jpg', quality=q, subsampling=0, optimize=True)
    jpg(srgb(f), 'farbe', 90); jpg(n * .5 + .5, 'normal', 91); jpg(np.concatenate([klein(aok[sl]), r, klein(met[sl])], -1), 'orm', 88)
    masse[name] = dict(breite_m=breite_m, hoehe_m=hoehe_m, achsen=achsen, geschosse=1)
    print(name, f.shape[1], 'x', f.shape[0], 'mittlere Farbe', (srgb(f.mean((0, 1))) * 255).round())
z5 = int(round((H - 5.0) / H * h))                                              # erste Bildzeile unter 5,0 m (Zeilen laufen von oben)
assert abs((H - z5 / h * H) - 5.0) < .02, H - z5 / h * H
ausgabe('station_wandbild', z5, h, w4, WG, 5.0, 16)
ausgabe('station_skelett', 0, z5, w * 2, 2 * W, H - 5.0, 8)
json.dump(masse, open(f'{fertig}/station_hauptbau.json', 'w'), indent=1)
