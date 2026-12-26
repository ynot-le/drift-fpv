# alpin_textur.py <polyhaven-ordner> <ausgabe assets/cinque/fassaden>
# Fassaden- und Dachstile der Huetten in den Dolomiten (Karte 0 "Cinque Torri"), Format wie assets/teufelsberg/fassaden (station_textur.py):
# <stil>_farbe.jpg (sRGB), <stil>_normal.jpg (Tangentenraum, OpenGL), <stil>_orm.jpg (R Verdeckung, G Rauheit, B Metall), 512 x 512, horizontal und
# vertikal nahtlos; fassaden.json mit breite_m, hoehe_m, achsen, geschosse. Module 6 x 6 m: 2 Achsen x 2 Geschosse zu 3 m (Waende), 1 x 1 (Stadel, Daecher).
#   alpin_stein    Bruchsteinmauer (Sockelgeschoss der Huetten), Holzfenster mit Klappladen
#   alpin_holz     dunkle senkrechte Laerchenbretter (Obergeschosse, Giebel), Fenster mit Klappladen
#   alpin_putz     heller Kalkputz mit gemalten Fensterfaschen (Haeuser am Passo Falzarego)
#   alpin_mauer    Bruchstein ohne Fenster (Ruinen, Stellungen aus dem Ersten Weltkrieg)
#   alpin_stadel   Stadel/Heustadel: grob gesaegte Bretter mit Fugen, ohne Fenster
#   alpin_beton    Sichtbeton der Liftstationen mit breitem Fensterband
#   alpin_blech    Stehfalzdach, anthrazit (u entlang First, v entlang Gefaelle)
#   alpin_schindel Laerchenschindeln, vergraut (u entlang First, v entlang Gefaelle)
# ASTC (.bin, Farbe 4x4, Normale/ORM 8x8, SHA-1 des JPG am Ende) packt daten/cinque/fassaden_astc.sh mit tools/astc.swift.
# Grundbilder Poly Haven (CC0): rustic_stone_wall_02, old_planks_02, plastered_wall_02, medieval_wood, concrete_wall_004; Fenster, Laeden,
# Falze und Schindeln gezeichnet (nachempfunden, keine bestimmte Huette).
import sys, os, json, numpy as np
from PIL import Image
from scipy import ndimage as nd
PH, AUS = sys.argv[1:3]; os.makedirs(AUS, exist_ok=True)
G = 512; W = H = 6.0; PX = G / W                                                   # 85 px je m (Teufelsberg-Stationen 51 px je m); klein fuer das 80-MB-Budget
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda x: np.where(x <= .0031308, 12.92 * x, 1.055 * np.clip(x, 1e-9, 1) ** (1 / 2.4) - .055)
def lade(name, art, kachel):
    """Poly-Haven-Bild als Kachel (kachel x kachel ueber das Modul), 1024 x 1024"""
    f = f'{PH}/{name}/{name}_{art}_1k.jpg'; im = Image.open(f).convert('RGB').resize((G // kachel, G // kachel), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255; return np.tile(a, (kachel, kachel, 1))
def rausch(lo, hi, seed, anis=(1, 1)):
    g = np.random.default_rng(seed); f = np.fft.rfft2(g.standard_normal((G, G)).astype('f4'))
    fy = np.fft.fftfreq(G, W / G)[:, None] * anis[1]; fx = np.fft.rfftfreq(G, W / G)[None] * anis[0]; r = np.hypot(fx, fy) + 1e-9
    m = np.exp(-(1 / (hi * r)) ** 4 - (lo * r) ** 2) / r ** 1.1; m[0, 0] = 0; n = np.fft.irfft2(f * m, (G, G)).astype('f4'); return n / n.std()
Y, X = np.mgrid[0:G, 0:G]; XM = (X + .5) / PX; YM = H - (Y + .5) / PX                 # Meter im Modul (y nach oben, 0 = Fuss)
def kasten(x0, y0, x1, y1): return (XM >= x0) & (XM < x1) & (YM >= y0) & (YM < y1)
def weich(m, s=1.): return nd.gaussian_filter(m.astype(np.float32), s, mode='wrap')

def fenster(alb, hoe, rau, met, ao, laden_farbe, rahmen_farbe, seed, breite=.82, hoch=1.05, bruestung=.95, laden=True, faschen=None, achsen=2, geschosse=2):
    """Fenster je Achse und Geschoss: Laibung (Schatten), Rahmen mit Kreuz, Glas (glatt, dunkel), Klappladen beidseits, Fensterbank"""
    rg = np.random.default_rng(seed); aw = W / achsen; gh = H / geschosse
    for a in range(achsen):
        for g in range(geschosse):
            cx = aw * (a + .5); y0 = gh * g + bruestung; x0, x1 = cx - breite / 2, cx + breite / 2; y1 = y0 + hoch
            if faschen is not None:                                                # gemalte Faschen um das Fenster (Putz)
                fm = kasten(x0 - .14, y0 - .14, x1 + .14, y1 + .14) & ~kasten(x0, y0, x1, y1); alb[fm] = alb[fm] * .35 + np.array(faschen) * .65
            loch = kasten(x0, y0, x1, y1); lai = kasten(x0 - .03, y0 - .03, x1 + .03, y1 + .03)
            hoe[lai] = -.06; ao[lai] *= .55
            glas = kasten(x0 + .07, y0 + .07, x1 - .07, y1 - .07); rahmen = loch & ~glas
            kreuz = glas & ((np.abs(XM - cx) < .028) | (np.abs(YM - (y0 + hoch * .62)) < .028)); rahmen |= kreuz; glas &= ~kreuz
            alb[rahmen] = rahmen_farbe; rau[rahmen] = .6; hoe[rahmen] = -.02; ao[rahmen] = .8
            spiegel = .5 + .5 * np.clip((YM - y0) / hoch, 0, 1)                    # Himmel oben heller im Glas
            alb[glas] = np.array([.018, .022, .028])[None] + (np.array([.05, .06, .075]) * spiegel[glas, None]); rau[glas] = .08; met[glas] = 0; hoe[glas] = -.05; ao[glas] = .9
            bank = kasten(x0 - .06, y0 - .07, x1 + .06, y0 + .0); alb[bank] = np.array([.42, .40, .37]); hoe[bank] = .03; rau[bank] = .75
            if laden:
                for s in (-1, 1):                                                  # Klappladen, offen, mit schraegen Brettern
                    lx0 = x0 - .45 if s < 0 else x1 + .02; lm = kasten(lx0, y0 - .02, lx0 + .43, y1 + .02)
                    t = laden_farbe * rg.uniform(.92, 1.08); streif = (np.floor((XM + YM * .6) / .09) % 2)[lm]
                    alb[lm] = t * (.9 + .12 * streif[:, None]); hoe[lm] = .025; rau[lm] = .55; ao[lm] *= .95
                    rand = lm & ~kasten(lx0 + .04, y0 + .02, lx0 + .39, y1 - .02); alb[rand] *= .8
                    ao[kasten(lx0 - .02, y0 - .04, lx0 + .45, y0 + 0.)] *= .8
    return alb, hoe, rau, met, ao

def fertig(stil, alb, hoe, rau, met, ao, nor_tex=None, stark=1.):
    """Normale aus Hoehe (m) und Grundbild, Bilder schreiben"""
    g = nd.gaussian_filter(hoe, .8, mode='wrap'); dx = (np.roll(g, -1, 1) - np.roll(g, 1, 1)) * PX / 2; dy = (np.roll(g, 1, 0) - np.roll(g, -1, 0)) * PX / 2
    n = np.stack([-dx * stark, -dy * stark, np.ones_like(g)], -1)
    if nor_tex is not None:
        t = nor_tex * 2 - 1; n[..., 0] += t[..., 0] * .8; n[..., 1] += t[..., 1] * .8
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    def jpg(x, name, q): Image.fromarray(np.clip(x * 255 + .5, 0, 255).astype('u1')).save(f'{AUS}/{stil}_{name}.jpg', quality=q, subsampling=0, optimize=True)
    jpg(srgb(np.clip(alb * (.55 + .45 * ao[..., None]), 0, 1)), 'farbe', 90); jpg(n * .5 + .5, 'normal', 91); jpg(np.stack([ao, np.clip(rau, .04, 1), met], -1), 'orm', 88)
    print(stil, 'mittlere Farbe', (srgb(alb.mean((0, 1))) * 255).round(), 'Rauheit', rau.mean().round(2), flush=True)

MASSE = {}
def wand(stil, grund, kachel, ton, rau0, laden_farbe, rahmen_farbe, seed, fenster_an=True, faschen=None, achsen=2, geschosse=2, **kw):
    alb = lin(lade(grund, 'diff', kachel)) * np.array(ton); nt = lade(grund, 'nor_gl', kachel); rr = lade(grund, 'rough', kachel)[..., 0]
    try: ao = lade(grund, 'ao', kachel)[..., 0] * .6 + .4
    except Exception: ao = np.ones((G, G), np.float32)
    hoe = np.zeros((G, G), np.float32); rau = np.clip(rau0 + (rr - rr.mean()) * .5, .3, 1); met = np.zeros((G, G), np.float32)
    alb *= (1 + .06 * rausch(.3, 3, seed))[..., None]                                # grosse Flecken (Verwitterung)
    alb *= np.clip(1 - .18 * np.clip(rausch(.05, 1.5, seed + 1, (1, .1)), 0, 3) * (YM / H) ** 0, .6, 1)[..., None]   # Laeufer
    if fenster_an: alb, hoe, rau, met, ao = fenster(alb, hoe, rau, met, ao, np.array(laden_farbe), np.array(rahmen_farbe), seed, faschen=faschen, achsen=achsen, geschosse=geschosse, **kw)
    fertig(stil, alb, hoe, rau, met, ao, nt); MASSE[stil] = dict(breite_m=W, hoehe_m=H, achsen=achsen, geschosse=geschosse)

GRUEN, BRAUN, ROT = lin(np.array([.20, .33, .22])), lin(np.array([.30, .20, .12])), lin(np.array([.52, .14, .10]))
wand('alpin_stein', 'rustic_stone_wall_02', 2, (1.0, .98, .95), .88, GRUEN, lin(np.array([.80, .78, .72])), 11)
wand('alpin_holz', 'old_planks_02', 4, (.92, .86, .80), .82, GRUEN, lin(np.array([.86, .84, .78])), 12)
wand('alpin_putz', 'plastered_wall_02', 2, (1.04, 1.02, .98), .90, BRAUN, lin(np.array([.30, .20, .13])), 13, faschen=lin(np.array([.78, .76, .70])))
wand('alpin_mauer', 'rustic_stone_wall_02', 2, (.92, .92, .90), .92, GRUEN, GRUEN, 16, fenster_an=False, achsen=1, geschosse=1)
wand('alpin_stadel', 'medieval_wood', 2, (.80, .74, .68), .86, BRAUN, BRAUN, 14, fenster_an=False, achsen=1, geschosse=1)
wand('alpin_beton', 'concrete_wall_004', 2, (1.0, 1.0, 1.0), .86, BRAUN, lin(np.array([.20, .21, .22])), 15, laden=False, breite=2.2, hoch=1.2, bruestung=1.0)

# ---------------------------------------------------------------- Stehfalzdach (anthrazit): Falze alle 0,5 m quer zum First (u = konstant)
rg = np.random.default_rng(21); alb = np.ones((G, G, 3), np.float32) * lin(np.array([.20, .21, .22])); hoe = np.zeros((G, G), np.float32)
falz = (XM % .5); hoe += .022 * np.exp(-((falz - .25) / .012) ** 2) * 0 + .025 * (np.minimum(falz, .5 - falz) < .012)
bahn = np.floor(XM / .5); alb *= (1 + .05 * np.sin(bahn * 12.9898) * 0 + .04 * (rg.random(int(W / .5) + 1)[bahn.astype(int)] - .5))[..., None]
alb *= (1 + .07 * rausch(.2, 2, 22) + .05 * rausch(.02, .2, 23))[..., None]
rost = np.clip(rausch(.05, .8, 24, (.15, 1)) - 1.6, 0, 1) * .5; alb = alb * (1 - rost[..., None]) + lin(np.array([.30, .17, .10])) * rost[..., None]
rau = np.clip(.42 + .1 * rausch(.1, 1, 25) + .3 * rost, .25, .9); met = np.clip(.65 - rost, 0, 1); ao = np.clip(1 - 2.5 * (np.minimum(falz, .5 - falz) < .02) * .15, .6, 1).astype(np.float32)
fertig('alpin_blech', alb, hoe, rau, met, ao, None, 1.2); MASSE['alpin_blech'] = dict(breite_m=W, hoehe_m=H, achsen=1, geschosse=1)

# ---------------------------------------------------------------- Laerchenschindeln (vergraut): Reihen 0,12 m (v), Breiten 0,08-0,20 m, versetzt
holz = lin(lade('medieval_wood', 'diff', 4)).mean(-1, keepdims=True) * np.array([1., .97, .92]); alb = np.zeros((G, G, 3), np.float32); hoe = np.zeros((G, G), np.float32)
reihe = np.floor(YM / .12).astype(int); rg = np.random.default_rng(31); nr = reihe.max() + 1
grenzen = {r: np.cumsum(rg.uniform(.08, .2, 80)) + rg.uniform(0, .2) for r in range(nr)}
jd = np.zeros((G, G), np.int32); ton = np.zeros((G, G), np.float32)
for r in range(nr):
    m = reihe == r; gx = np.searchsorted(grenzen[r], XM[m] % W); jd[m] = gx; ton[m] = np.random.default_rng(1000 + r * 97 + 0).random(100)[gx % 100]
alb = holz * (.62 + .45 * ton[..., None]) * (1 + .06 * rausch(.3, 3, 32))[..., None]
inrow = (YM % .12) / .12; hoe = .012 * inrow; ao = .55 + .45 * np.clip(inrow * 3, 0, 1)                 # unten an jeder Reihe Schatten der Reihe darueber
fuge = np.zeros((G, G), bool)
for r in range(nr):
    m = reihe == r; k = np.abs(((XM[m] % W)[:, None] - grenzen[r][None, :])).min(1) < .006; fuge[np.nonzero(m)[0][k], np.nonzero(m)[1][k]] = True
alb[fuge] *= .45; ao[fuge] *= .6; hoe[fuge] -= .004
flechte = np.clip(rausch(.03, .4, 33) - 1.4, 0, 1) * .6; alb = alb * (1 - flechte[..., None]) + lin(np.array([.55, .55, .42])) * flechte[..., None]
fertig('alpin_schindel', alb, hoe, np.clip(.86 + .06 * rausch(.1, 1, 34), .6, 1), np.zeros((G, G), np.float32), ao.astype(np.float32), None, 1.); MASSE['alpin_schindel'] = dict(breite_m=W, hoehe_m=H, achsen=1, geschosse=1)
json.dump(MASSE, open(f'{AUS}/fassaden.json', 'w'), indent=1)
print('fassaden.json', list(MASSE))
