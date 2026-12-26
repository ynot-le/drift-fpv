# Alpenarten fuer den Waldsatz (24.12., Karte 0 "Cinque Torri"): laerche (Europaeische Laerche), zirbe (Zirbelkiefer), fichte (Gemeine Fichte)
# und latsche (Bergkiefer als Krummholz). Nadelbaeume mit Quirlen: Stamm bis in die Spitze, je Quirl 4-6 Aeste (Laerche haengend, Fichte mit
# aufgebogener Spitze, Zirbe aufsteigend), Nadelkarten entlang der Aeste, Latsche als niederliegende Staemme mit Buerstenkarten.
# Nadelkarten mit PIL gezeichnet (Laerche: Kurztriebe mit Nadelbueschel, Fichte: Zweig mit Seitenzweigen und kurzen Nadeln, Zirbe: 5-Nadel-
# Buendel, Latsche: 2-Nadel-Buendel), Rinde Poly Haven (CC0): pine_bark, bark_brown_02, bark_willow_02, knotted_pine_bark.
# Eigener Atlas (2048 x 2048, gleiche Aufteilung wie wald_arten.py: Karten 3 x 4 zu 469 x 512 links, Rindenstreifen 128 px ab x 1408),
# eigenes Material "nadel" in assets/wald/wald.glb (wald_alpen_atlas.py haengt an, bestehende Arten bleiben byte-gleich).
# Stufen nah <= 2400 / mittel <= 440 Dreiecke, latsche als Unterholz nah <= 800 / mittel <= 200. Hoehe auf 1 normiert, Fuss bei y = 0.
# Grenzen aus dem Rasterbudget (test/cinque.cjs budget_raster, 1,5 Mio. Dreiecke): Im dichten Wald stehen immer 175 Modelle (20 nah, 155 mittel),
# jedes mit Tiefenvorlauf und Farbe, die naechsten 85 dazu im Schatten. Mit 5300-5800 / 1080-1160 Dreiecken (Stand 23.12. 15:28) kamen allein
# die Modelle auf rund 650 000 Dreiecke (gemessen 0,62 Mio.), jetzt rund 250 000. Weniger Karten, dafuer laenger (gleiche Deckung), Aeste mit
# 3 statt 6 Abschnitten, in der Stufe mittel nur die 3 laengsten Aeste als Rohr (die Krone verdeckt den Rest ab 26 m).
# Nachbesserung 24.12. frueh (Pruefung CT-03, "Laerchen und Zirben wirken wie Laub-Parkbaeume, runde klumpige Kronen, Limettengruen"):
#  - Laerche schmal kegelig bis tief herab (Kronenansatz .20 statt .30), feiner heller Nadelschleier: duenne, an den Enden haengende Langtriebe
#    mit kleinen Kurztrieben und viel Luft dazwischen statt dichter Sterne; die Stufe mittel hat eigene Karten (Felder 8, 9) mit feineren Trieben,
#    sonst zeigen ihre doppelt so grossen Karten die Bueschel doppelt so gross (Blattklumpen). Farbe entsaettigt und im Bild fertig (vorher
#    toente daten/cinque/laerche_ton.py die Lieferung nach, das entfaellt).
#  - Zirbe dunkler und dichter: dunkles Blaugruen, weniger helle Nadelinnenseiten, mehr Buendel je Karte, Krone saeulenfoermig bis zum Boden.
#  - krone (Breite, auf die das Spiel die Instanz nach dem gemessenen Kronendurchmesser streckt): Huelle / 1,15 bei der Laerche, / 1,2 bei der Zirbe
#    statt / 1,3. Im Spiel stand die Huelle 1,3-mal so breit wie die gemessene Krone, junge Baeume wirkten rund (die Wasserscheide misst durch die
#    Glaettung mit 1 m eher zu breit). Fichte und Latsche unveraendert (gleiche Zufallsfolgen, gleiche Netze und Karten).
# Aufruf (Mac mini, venv): python wald_alpen.py <ordner>  -> <ordner>/{alpen.npz, atlas_alpen.png, info_alpen.json, wald_alpen.glb, karten/*.png}
# Danach: Blender wald_alpen_impostor.py, dann python wald_alpen_atlas.py.
import numpy as np, io, os, sys, json
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import ConvexHull
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from glb import glb
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/drift/roh/cinque/wald/modell'); os.makedirs(OUT + '/karten', exist_ok=True)
RINDE_ORDNER = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser('~/drift/roh/cinque/gebaeude/polyhaven')
ARTEN = ['laerche', 'zirbe', 'fichte', 'latsche']
KW, KH, RX, RW = 469, 512, 1408, 128
SLOT = {'laerche': (0, 1), 'zirbe': (2, 3), 'fichte': (4, 5), 'latsche': (6, 7), 'laerche_m': (8, 9)}   # laerche_m: Karten der Laerche in der Stufe mittel
KRONE_FAKTOR = {'laerche': 1.15, 'zirbe': 1.2}                                                          # krone = Huelle / Faktor (sonst 1,3)
RINDE = {'laerche': ('pine_bark', (.92, .80, .74)), 'zirbe': ('bark_brown_02', (.86, .84, .80)), 'fichte': ('bark_willow_02', (.84, .72, .64)), 'latsche': ('knotted_pine_bark', (.80, .78, .74))}
def karte_uv(s):
    c, r = s % 3, s // 3
    return (c * KW + 3) / 2048, (c * KW + KW - 3) / 2048, (r * KH + 3) / 2048, (r * KH + KH - 3) / 2048
STR = lambda a: ((RX + RW * ARTEN.index(a) + 3) / 2048, (RX + RW * ARTEN.index(a) + RW - 3) / 2048)
def einh(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

# ---------------------------------------------------------------- Nadelkarten (938 x 1024, Fuss unten Mitte, Zweig waechst nach oben)
def _leinwand(S=2, W=938, H=1024): im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); return im, ImageDraw.Draw(im), W * S, H * S
def _farbe(rg, basis, streu=.12):
    g = rg.uniform(1 - streu, 1 + streu); t = rg.normal(0, .05); b = np.array(basis, float) * g * np.array([1 + t, 1, 1 - t]); return tuple(int(np.clip(v, 0, 255)) for v in b) + (255,)
def _achse(rg, x0, y0, laenge, winkel, kruemm, n=40):
    t = np.linspace(0, 1, n); a = winkel + kruemm * t; dx = np.sin(a); dy = -np.cos(a); s = laenge / (n - 1)
    return x0 + np.cumsum(np.r_[0, dx[:-1]]) * s, y0 + np.cumsum(np.r_[0, dy[:-1]]) * s, a
def _im_bild(P, W, H, rand=6): return all(rand < p[0] < W - rand and rand < p[1] < H - rand for p in P)

def karte_fichte(rg):
    """Fichtenzweig: Hauptachse mit gefiederten Seitenzweigen bis an den Kartenrand, kurze steife Nadeln rundum, helle Triebspitzen."""
    im, d, W, H = _leinwand(); S = 2
    X, Y, A = _achse(rg, W / 2, H - 8, H * .93, rg.normal(0, .04), rg.normal(0, .10))
    zweige = [(X, Y, A, 1.0)]
    for i in range(3, 38):                                                         # Seitenzweige abwechselnd links/rechts, dicht
        t = i / 39; seite = 1 if i % 2 else -1; L = H * .50 * (1 - t) ** .75 + H * .07
        x1, y1, a1 = _achse(rg, X[i], Y[i], L, A[i] + seite * np.radians(rg.uniform(50, 66)), -seite * rg.uniform(.10, .30), 24); zweige.append((x1, y1, a1, .7))
        for k in range(4, 22, 3):                                                   # Zweige dritter Ordnung
            s2 = 1 if (k // 3) % 2 else -1; x2, y2, a2 = _achse(rg, x1[k], y1[k], L * .36 * (1 - k / 26), a1[k] + s2 * np.radians(52), 0, 10); zweige.append((x2, y2, a2, .5))
    for x, y, a, w in zweige: d.line(list(zip(x, y)), fill=(88, 62, 40, 255), width=max(2, int(5 * S * w)))
    for x, y, a, w in zweige:                                                      # Nadeln: kurz, dicht, beidseitig und schraeg nach vorn
        for k in range(1, len(x)):
            for _ in range(int(7 * w) + 3):
                seite = rg.choice([-1, 1]); ang = a[k] + seite * np.radians(rg.uniform(30, 80)); L = S * rg.uniform(14, 23) * (.75 + .25 * w)
                spitze = k > len(x) * .78
                c = _farbe(rg, (74, 106, 46) if spitze and rg.random() < .7 else (34, 58, 32))
                d.line([(x[k], y[k]), (x[k] + np.sin(ang) * L, y[k] - np.cos(ang) * L)], fill=c, width=S * 2)
    return im.resize((W // S, H // S), Image.LANCZOS)

def karte_laerche(rg, fern=False):
    """Laerchenzweig (Nachbesserung CT-03): duenne Langtriebe, seitlich abstehend und zum Ende haengend, daran haengende Seitentriebe (Behang),
    besetzt mit kleinen Kurztrieben (Bueschel aus 14-21 weichen Nadeln). Viel Luft zwischen den Trieben: aus der Ferne ein heller Schleier statt
    der frueheren Sterne aus 20-34 langen Nadeln (im Spiel Blattklumpen). Farbe entsaettigt und fertig (keine Nachtoenung).
    fern: Karte der Stufe mittel (im Baum fast doppelt so gross): mehr und feinere Triebe, Bueschel kleiner (im Baum gleich gross)."""
    im, d, W, H = _leinwand(); S = 2; k = .62 if fern else 1.
    X, Y, A = _achse(rg, W / 2, H - 8, H * .93, rg.normal(0, .05), rg.normal(0, .10), 60)
    zweige = [(X, Y, A, 1.)]
    n = 22 if fern else 13
    for i in range(n):
        t = .06 + .86 * (i + rg.uniform(.2, .8)) / n; j = int(t * (len(X) - 1)); seite = 1 if i % 2 else -1
        L = H * (.20 + .30 * (1 - t) ** .7) * rg.uniform(.8, 1.15) * (.9 if fern else 1.)
        x1, y1, a1 = _achse(rg, X[j], Y[j], L, A[j] + seite * np.radians(rg.uniform(52, 74)), seite * rg.uniform(.7, 1.3), 34)   # abstehend, dann haengend
        zweige.append((x1, y1, a1, .55))
        for m in range(4, 31, 3 if fern else 4):                                     # haengende Seitentriebe
            if rg.random() < .15: continue
            Lh = H * rg.uniform(.08, .17) * (1 - m / 44) * k ** .5
            zweige.append(_achse(rg, x1[m], y1[m], Lh, np.pi + seite * np.radians(rg.uniform(10, 40)), -seite * rg.uniform(0, .4), 12) + (.35,))
    for x, y, a, w in zweige: d.line(list(zip(x, y)), fill=(112, 86, 64, 255), width=max(2, int(3.2 * S * w * k)))
    for x, y, a, w in zweige:                                                      # Kurztriebe: kleine Bueschel mit etwas Abstand
        for q in range(2, len(x), 1 if w < .9 else 2):
            bx, by = x[q] + rg.normal(0, 2), y[q] + rg.normal(0, 2); basis = (80, 122, 70) if rg.random() < .72 else (98, 138, 82)
            d.ellipse([bx - 2 * S * k, by - 2 * S * k, bx + 2 * S * k, by + 2 * S * k], fill=(104, 84, 62, 255))
            for _ in range(rg.integers(14, 22)):
                ang = a[q] + rg.normal(0, 1.1); L = S * rg.uniform(10, 17) * k; e = (bx + np.sin(ang) * L, by - np.cos(ang) * L)
                if _im_bild([e], W, H): d.line([(bx, by), e], fill=_farbe(rg, basis, .10), width=S)
    return im.resize((W // S, H // S), Image.LANCZOS)

def karte_buendel(rg, nadeln, laenge, basis, hell, dicht, zweige_n, hell_anteil=.35):
    """Zirbe (5 Nadeln, lang, dunkel blaugruen mit hellen Innenseiten) und Latsche (2 Nadeln, kuerzer, dunkel): dichte, buerstenfoermige Triebe."""
    im, d, W, H = _leinwand(); S = 2; achsen = []
    for z in range(zweige_n):
        a0 = np.radians(np.linspace(-34, 34, zweige_n)[z] + rg.normal(0, 4)); L0 = H * rg.uniform(.66, .88)
        X, Y, A = _achse(rg, W / 2 + rg.normal(0, W * .03), H - 8, L0, a0, rg.normal(0, .10), 40); achsen.append((X, Y, A, 1.))
        for i in range(8, 34, 6):                                                   # kurze Seitentriebe
            seite = 1 if (i // 6) % 2 else -1; achsen.append(_achse(rg, X[i], Y[i], L0 * .30, A[i] + seite * np.radians(40), 0, 14) + (.6,))
    for X, Y, A, w in achsen: d.line(list(zip(X, Y)), fill=(96, 72, 52, 255), width=int(6 * S * w))
    for X, Y, A, w in achsen:
        for k in range(int(len(X) * .18), len(X)):                                 # Buendel ueber den groessten Teil, zur Spitze dichter
            for _ in range(max(1, int(dicht * w * (.6 + k / len(X))))):
                bx, by = X[k], Y[k]; ang = A[k] + rg.normal(0, .6) * (1.15 - .4 * k / len(X)); L = S * laenge * rg.uniform(.75, 1.15)
                c = _farbe(rg, basis, .12)
                for m in range(nadeln):
                    am = ang + (m - (nadeln - 1) / 2) * .08; e = (bx + np.sin(am) * L, by - np.cos(am) * L)
                    if not _im_bild([e], W, H): continue
                    d.line([(bx, by), e], fill=c if (m % 2 or hell is None or rg.random() > hell_anteil) else hell + (255,), width=S * 2)
    return im.resize((W // S, H // S), Image.LANCZOS)

def karten():
    k = {}
    for i in range(2):
        k[f'laerche{i}'] = karte_laerche(np.random.default_rng(101 + i)); k[f'fichte{i}'] = karte_fichte(np.random.default_rng(111 + i))
        k[f'laerche_m{i}'] = karte_laerche(np.random.default_rng(141 + i), fern=True)
        # Zirbe (CT-03): dunkler und dichter, helle Innenseiten seltener und gedaempft (vorher 44/76/58, hell 126/146/136 bei 35 %, 4 je Schritt, 6 Triebe)
        k[f'zirbe{i}'] = karte_buendel(np.random.default_rng(121 + i), 5, 44, (36, 62, 52), (86, 104, 98), 6, 8, .2)
        k[f'latsche{i}'] = karte_buendel(np.random.default_rng(131 + i), 2, 32, (34, 60, 30), None, 5, 7)
    for n, b in k.items(): b.save(f'{OUT}/karten/{n}.png')
    return k

def atlas(K):
    A = np.zeros((2048, 2048, 4), np.float32)
    for a in ARTEN + ['laerche_m']:
        for v in (0, 1):
            s_ = SLOT[a][v]; im = np.asarray(K[f'{a}{v}'].convert('RGBA')).astype(np.float32) / 255
            al = im[..., 3:]; l = np.where(im[..., :3] <= .04045, im[..., :3] / 12.92, ((im[..., :3] + .055) / 1.055) ** 2.4)
            pm = np.concatenate([l * al, al], 2).reshape(KH, 2, KW, 2, 4).mean((1, 3)); al = pm[..., 3]; c = pm[..., :3] / np.maximum(al, 1e-4)[..., None]
            ix = ndimage.distance_transform_edt(al < .35, return_indices=True)[1]; c = c[ix[0], ix[1]]; g = ndimage.gaussian_filter(c, (6, 6, 0)); dd = ndimage.distance_transform_edt(al < .35)[..., None]; c = np.where(dd > 6, g, c)
            al = np.clip(al, 0, 1); al[:2] = 0; al[:, :2] = 0; al[:, -2:] = 0; al[-1:] = 0
            c = np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055); cx, cy = s_ % 3, s_ // 3
            A[cy * KH:cy * KH + KH, cx * KW:cx * KW + KW] = np.concatenate([c, al[..., None]], 2)
    for i, a in enumerate(ARTEN):
        t, tn = RINDE[a]; im = np.asarray(Image.open(f'{RINDE_ORDNER}/{t}/{t}_diff_1k.jpg').convert('RGB').resize((RW - 10, RW), Image.LANCZOS)).astype(np.float32) / 255 * np.array(tn)
        im = np.concatenate([im[:, -5:], im, im[:, :5]], 1); A[:, RX + RW * i:RX + RW * i + RW, :3] = np.tile(im, (2048 // RW, 1, 1)); A[:, RX + RW * i:RX + RW * i + RW, 3] = 1
    A[:, RX + RW * 4:, :3] = A[:, RX + RW * 3:RX + RW * 4, :3]; A[:, RX + RW * 4:, 3] = 1          # Streifen 5 frei: Kopie (kein Ausbluten)
    o = io.BytesIO(); Image.fromarray((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8)).save(o, 'PNG', optimize=True); return o.getvalue()

# ---------------------------------------------------------------- Bauplan je Art (Masse relativ zur Hoehe 1)
# kb Kronenansatz, R groesster Kronenradius, prof Kronenprofil (t = 0 Kronenansatz .. 1 Spitze -> rel. Radius), quirl Abstand der Quirle,
# je Aeste je Quirl, neig Astneigung unten/oben (Grad), biege Kruemmung zur Astspitze (Grad), stamm Stammradius am Fuss,
# karte Kartenlaenge, n Kartenzahl nah/mittel, flach Neigung der Kartenebene zur Waagrechten (0 = waagrecht, 1 = beliebig), auf Kartenrichtung nach oben
P = {
 # Laerche (CT-03): schmaler Kegel bis tief herab (vorher kb .30, R .21, groesste Breite erst bei 12 % der Krone und runder Bauch bis 34 %)
 'laerche': dict(kb=.20, R=.19, prof=[(0, .92), (.08, 1.), (.30, .80), (.55, .56), (.80, .30), (1, .03)], quirl=.030, je=(3, 5), neig=(-14, 24), biege=-20,
                 stamm=.0105, karte=(.100, .180), n=(760, 180), flach=.85, auf=.0, schief=.10, haengen=.60, seed=5),
 # Zirbe (CT-03): saeulenfoermig und dicht bis zum Boden, oben stumpf kegelig (vorher kb .14, Eiform mit groesster Breite bei 42 %: im Spiel wie ein Oelbaum)
 'zirbe':   dict(kb=.08, R=.22, prof=[(0, .86), (.12, 1.), (.40, .95), (.64, .80), (.84, .52), (1, .14)], quirl=.036, je=(4, 6), neig=(10, 46), biege=26,
                 stamm=.0130, karte=(.150, .260), n=(840, 168), flach=1., auf=.45, schief=.14, haengen=0., seed=7),
 'fichte':  dict(kb=.10, R=.165, prof=[(0, .86), (.08, 1.), (.30, .84), (.55, .58), (.80, .28), (1, .02)], quirl=.026, je=(5, 7), neig=(-32, 34), biege=24,
                 stamm=.0100, karte=(.117, .209), n=(880, 176), flach=.55, auf=.0, schief=.05, haengen=.25, seed=9)}

def ton(art, y):
    y = np.asarray(y, float)
    if art == 'laerche': t = np.clip((y - .2) / .5, 0, 1)[..., None]; return (1 - t) * np.array([.62, .56, .52]) + t * np.array([.92, .80, .70])
    if art == 'zirbe': return np.ones(y.shape + (3,)) * .9
    return np.ones(y.shape + (3,))

def rohr(Q, r, seiten, u0, u1, kachel, tonf, ao_fn):
    """Rohr entlang Q (n x 3) mit Radien r: Ecken, Normalen, UV (Rindenstreifen), Farbe, Flaechen"""
    V, No, U, C, F = [], [], [], [], []; m = seiten; T = einh(np.gradient(Q, axis=0)) if len(Q) > 2 else einh(np.repeat((Q[1] - Q[0])[None], 2, 0))
    u = einh(np.cross(T[0], [.31, .2, .93])); v = 0.; umf = 2 * np.pi * max(r.max() * .8, .002)
    for i in range(len(Q)):
        u = einh(u - T[i] * (u @ T[i])); w = np.cross(T[i], u); a = np.arange(m + 1) / m * 2 * np.pi; n = np.cos(a)[:, None] * u + np.sin(a)[:, None] * w
        V.append(Q[i] + n * r[i]); No.append(n)
        if i: v += np.linalg.norm(Q[i] - Q[i - 1]) / umf / kachel
        U.append(np.c_[u0 + (u1 - u0) * np.arange(m + 1) / m, np.full(m + 1, v)]); C.append(np.clip(np.full((m + 1, 3), ao_fn(Q[i])) * tonf(Q[i, 1]), 0, 1))
        if i:
            b0 = (i - 1) * (m + 1); b1 = b0 + m + 1; j = np.arange(m); F.append(np.c_[b0 + j, b1 + j, b1 + j + 1]); F.append(np.c_[b0 + j, b1 + j + 1, b0 + j + 1])
    return [np.vstack(V), np.vstack(No), np.vstack(U), np.vstack(C), np.vstack(F)]

def anhaengen(M, teil):
    if not M: return [x.copy() for x in teil]
    off = len(M[0]); return [np.vstack([M[0], teil[0]]), np.vstack([M[1], teil[1]]), np.vstack([M[2], teil[2]]), np.vstack([M[3], teil[3]]), np.vstack([M[4], teil[4] + off])]

def karten_netz(art, basis, rich, roll_n, L, ao, rg, zent_fn, slot=None):
    """Karten: Fuss am Punkt basis, Laenge L entlang rich, Ebene mit Normalen roll_n (senkrecht zu rich)."""
    n = len(basis); b_ = L * (KW / KH) * .5; q = einh(np.cross(rich, roll_n))
    p0 = basis - rich * L[:, None] * .12
    V = np.stack([p0 - q * b_[:, None], p0 + q * b_[:, None], p0 + q * b_[:, None] + rich * L[:, None], p0 - q * b_[:, None] + rich * L[:, None]], 1)
    V[..., 1] = np.maximum(V[..., 1], .004)
    no = einh(.55 * zent_fn(V) + .45 * np.repeat(roll_n[:, None], 4, 1) * np.sign(np.sum(roll_n * zent_fn(basis), -1))[:, None, None] + np.array([0, .12, 0]))
    tn = np.exp(rg.normal(0, .07, n)); C = np.clip(ao[:, None, None] * tn[:, None, None] * np.ones((n, 4, 3)) * .95, 0, 1)
    ka = rg.integers(0, 2, n); sp = rg.random(n) < .5
    uv = np.array([karte_uv(SLOT[slot or art][k_]) for k_ in (0, 1)]); x0 = uv[ka, 0]; x1 = uv[ka, 1]; yo = uv[ka, 2]; yu = uv[ka, 3]
    xa = np.where(sp, x0, x1); xb = np.where(sp, x1, x0)
    U = np.stack([np.c_[xa, yu], np.c_[xb, yu], np.c_[xb, yo], np.c_[xa, yo]], 1)
    f = np.arange(n)[:, None] * 4; Fc = np.r_[f + [0, 1, 2], f + [0, 2, 3]]
    return [V.reshape(-1, 3), no.reshape(-1, 3), U.reshape(-1, 2), C.reshape(-1, 3), Fc]

def baum(art, stufe):
    p = P[art]; rg = np.random.default_rng(p['seed']); kb = p['kb']; R = p['R']; pt = np.array(p['prof']); prof = lambda t: np.interp(t, pt[:, 0], pt[:, 1])
    nah = stufe == 'nah'; u0, u1 = STR(art)
    # Stamm mit leichtem Schwung, Wurzelanlauf, bis in die Spitze
    ys = np.linspace(0, 1, 16 if nah else 5); sw = rg.normal(0, .004, 4)
    Q = np.c_[sw[0] * np.sin(ys * 5 + sw[1] * 300), ys, sw[2] * np.sin(ys * 4 + sw[3] * 300)]
    rs = p['stamm'] * (1 - ys) ** .95 * (1 + .55 * np.exp(-ys / .012)) + .0006
    zent = lambda V: einh(np.stack([V[..., 0], .45 + .5 * np.clip((V[..., 1] - kb) / (1 - kb), 0, 1), V[..., 2]], -1))
    def ao_holz(q): r = np.hypot(q[0], q[2]); return .55 + .45 * np.clip(r / (R * .8), 0, 1) if q[1] > kb * .9 else .9
    M = rohr(Q, rs, 8 if nah else 4, u0, u1, 6., lambda y: ton(art, y), ao_holz)
    # Quirle und Aeste
    yq = []; y = kb
    while y < .975: yq.append(y); y += p['quirl'] * rg.uniform(.75, 1.25) * (1 - .35 * (y - kb) / (1 - kb))
    aeste = []
    for qi, y in enumerate(yq):
        t = (y - kb) / (1 - kb); n = rg.integers(p['je'][0], p['je'][1] + 1); phi0 = rg.uniform(0, 2 * np.pi)
        for k in range(n):
            phi = phi0 + 2 * np.pi * k / n + rg.normal(0, .25); L = R * prof(t) * rg.uniform(.78, 1.18) * (1 + p['schief'] * np.cos(phi - 1.1))
            if L < .012: continue
            ne = np.radians(p['neig'][0] + (p['neig'][1] - p['neig'][0]) * t + rg.normal(0, 7)); bi = np.radians(p['biege'] * (1 - .5 * t))
            s = np.linspace(0, 1, 7); a = ne + bi * s ** 1.6 - p['haengen'] * s ** 2 * (1 - t) * .9
            dr = np.c_[np.cos(phi) * np.cos(a), np.sin(a), np.sin(phi) * np.cos(a)]; ds = L / np.cos(min(abs(ne), 1.2)) / 6
            pts = np.vstack([[0, y, 0], [0, y, 0] + np.cumsum(dr[:-1] * ds, 0)]); pts[:, 0] += np.interp(y, Q[:, 1], Q[:, 0]); pts[:, 2] += np.interp(y, Q[:, 1], Q[:, 2])
            aeste.append((pts, L, t))
    aeste.sort(key=lambda e: -e[1])
    nrohr = {'laerche': 24, 'zirbe': 22, 'fichte': 20}[art] if nah else 3
    for pts, L, t in aeste[:nrohr]:
        r0 = min(np.interp(pts[0, 1], ys, rs) * .45, .0030 * (L / R) + .0010); Qp = pts[[0, 2, 4, 6]] if nah else pts[[0, 3, 6]]; rr = np.linspace(r0, .0005, len(Qp))
        M = anhaengen(M, rohr(Qp, rr, 3, u0, u1, 6., lambda yy: ton(art, yy), ao_holz))
    # Karten entlang der Aeste, nach Astlaenge verteilt; dazu einige an der Spitze (Leittrieb)
    nk = p['n'][0 if nah else 1]; Lk = p['karte'][0 if nah else 1]; gew = np.array([e[1] for e in aeste]); gew = gew / gew.sum()
    wahl = rg.choice(len(aeste), nk - 6, p=gew); B, Rr, Nn, LL, AO = [], [], [], [], []
    for i in wahl:
        pts, L, t = aeste[i]; s = rg.uniform(.28, .98) ** .8; k = s * 6; k0 = min(int(k), 5); f = k - k0; b = pts[k0] * (1 - f) + pts[k0 + 1] * f
        tg = einh(pts[k0 + 1] - pts[k0]); rich = einh(tg + rg.normal(0, .32, 3) + np.array([0, p['auf'], 0]) - np.array([0, p['haengen'] * .5 * s, 0]))
        roll = einh(np.cross(rich, rg.normal(0, 1, 3))); oben = einh(np.array([0, 1., 0]) - rich * rich[1])
        nn_ = einh(roll * p['flach'] + oben * (1 - p['flach']) + rg.normal(0, .1, 3)); nn_ = einh(nn_ - rich * (nn_ @ rich))
        r_rel = np.hypot(b[0], b[2]) / max(R * prof((b[1] - kb) / (1 - kb)), .01)
        B.append(b); Rr.append(rich); Nn.append(nn_); LL.append(Lk * rg.uniform(.8, 1.2) * (1 - .25 * t)); AO.append((.42 + .58 * np.clip(r_rel, 0, 1.1) ** 1.1) * (.82 + .18 * t))
    for j in range(6):                                                              # Leittrieb und Spitze
        B.append(np.array([0, .955 + .006 * j, 0])); rich = einh(np.array([rg.normal(0, .35), 1., rg.normal(0, .35)])); Rr.append(rich)
        Nn.append(einh(np.cross(rich, rg.normal(0, 1, 3)))); LL.append(min(Lk * .7, p['karte'][0] * .9)); AO.append(1.)   # mittel: Spitze nicht laenger als nah (sonst Streifen ueber dem Wipfel)
    M = anhaengen(M, karten_netz(art, np.array(B), np.array(Rr), np.array(Nn), np.array(LL), np.array(AO), rg, zent, 'laerche_m' if art == 'laerche' and not nah else None))
    return M

def latsche(stufe):
    """Krummholz: 7 Staemme aus dem Fuss, erst flach liegend, dann aufsteigend; Buerstenkarten an den Triebspitzen nach oben."""
    rg = np.random.default_rng(13); nah = stufe == 'nah'; u0, u1 = STR('latsche'); M = []; spitzen = []
    for k in range(7):
        phi = 2 * np.pi * k / 7 + rg.normal(0, .3); L = rg.uniform(.26, .36); s = np.linspace(0, 1, 6 if nah else 3)
        a = np.radians(8 + 62 * s ** 1.5 + rg.normal(0, 4)); dr = np.c_[np.cos(phi) * np.cos(a), np.sin(a), np.sin(phi) * np.cos(a)]
        pts = np.vstack([[0, .02, 0], [0, .02, 0] + np.cumsum(dr[:-1] * L / (len(s) - 1), 0)]); r = np.linspace(.030, .006, len(pts))
        M = anhaengen(M, rohr(pts, r, 3, u0, u1, 3., lambda y: np.ones(3) * .8, lambda q: .55 + .3 * q[1]))
        spitzen.append(pts)
    nk = 290 if nah else 46; Lk = .30 if nah else .46; B, Rr, Nn, LL, AO = [], [], [], [], []
    for i in range(nk):
        pts = spitzen[rg.integers(len(spitzen))]; s = rg.uniform(.35, 1.); k0 = min(int(s * (len(pts) - 1)), len(pts) - 2); f = s * (len(pts) - 1) - k0
        b = pts[k0] * (1 - f) + pts[k0 + 1] * f + rg.normal(0, .05, 3); b[1] = max(b[1], .05)
        rich = einh(np.array([b[0] * 1.2, .9, b[2] * 1.2]) + rg.normal(0, .35, 3)); Rr.append(rich); B.append(b)
        Nn.append(einh(np.cross(rich, rg.normal(0, 1, 3)))); LL.append(Lk * rg.uniform(.8, 1.2)); AO.append(.45 + .55 * np.clip(b[1] / .8, 0, 1))
    zent = lambda V: einh(np.stack([V[..., 0], V[..., 1] * .6 + .2, V[..., 2]], -1))
    M = anhaengen(M, karten_netz('latsche', np.array(B), np.array(Rr), np.array(Nn), np.array(LL), np.array(AO), rg, zent))
    return M

if __name__ == '__main__':
    K = karten(); bild = atlas(K); open(f'{OUT}/atlas_alpen.png', 'wb').write(bild)
    M = {}; info = {}
    for art in ARTEN:
        for st in ('nah', 'mittel'):
            M[f'{art}_{st}'] = latsche(st) if art == 'latsche' else baum(art, st)
            nt = len(M[f'{art}_{st}'][4]); grenze = (800, 200) if art == 'latsche' else (2400, 440)
            print(art, st, 'Dreiecke', nt, 'Ecken', len(M[f'{art}_{st}'][0]), flush=True); assert nt <= grenze[0 if st == 'nah' else 1], (art, st, nt)
        v = M[art + '_nah'][0]; sk = 1 / np.percentile(v[:, 1], 99.95)
        for st in ('nah', 'mittel'): M[f'{art}_{st}'][0] = M[f'{art}_{st}'][0] * sk
        if art == 'latsche':                                                         # Krummholz: im Modell schmaler (Fernbild-Rahmen), die Instanz macht es breit
            rr = np.hypot(M[art + '_nah'][0][:, 0], M[art + '_nah'][0][:, 2]); f = min(1., .98 / (2 * np.percentile(rr, 97)))
            for st in ('nah', 'mittel'):
                M[f'{art}_{st}'][0] = M[f'{art}_{st}'][0] * np.array([f, 1, f]); M[f'{art}_{st}'][1] = einh(M[f'{art}_{st}'][1] * np.array([1 / f, 1, 1 / f]))
        v = M[art + '_nah'][0]; kb = P[art]['kb'] if art in P else 0.; hl = ConvexHull(v[v[:, 1] > min(.3, kb * .9) if art != 'latsche' else v[:, 1] > .05][:, [0, 2]]); kae = 2 * np.sqrt(hl.volume / np.pi); rr = np.hypot(v[:, 0], v[:, 2])
        info[art] = {'krone': round(float(kae / KRONE_FAKTOR.get(art, 1.3)), 3), 'krone_huelle': round(float(kae), 3), 'krone_aussen': round(float(2 * np.percentile(rr, 97)), 3), 'kronenansatz': round(float(kb * sk), 3)}
        print('  ', art, info[art], flush=True); assert info[art]['krone_aussen'] <= 1.08, (art, 'zu breit fuer den Fernbild-Rahmen 1,14')
    np.savez(f'{OUT}/alpen.npz', **{f'{k}__{i}': x for k, v in M.items() for i, x in enumerate(v)})
    json.dump(info, open(f'{OUT}/info_alpen.json', 'w'), indent=1)
    glb(f'{OUT}/wald_alpen.glb', M, {"name": "nadel", "doubleSided": True, "alphaMode": "MASK", "alphaCutoff": .42, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": .85}}, [("image/png", bild)])
    print('wald_alpen.glb', os.path.getsize(f'{OUT}/wald_alpen.glb'))
