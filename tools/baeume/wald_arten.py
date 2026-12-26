# Waldsatz Teufelsberg: kiefer, eiche, birke, robinie, pappel als Waldbaeume (hoher Kronenansatz, schlanker Stamm),
# dazu (23.12., Rolle WALD) altkiefer (alte Kiefer mit flacher Schirmkrone, ab 20 m), jungbaum (junge Eiche/Buche 2-6 m), strauch (Faulbaum/Brombeere 0,5-2 m)
# als Unterholz und farn (Adlerfarn 0,3-0,8 m, Rosette aus Wedeln, eigener Bau). Unterholz: nah <= 800, mittel <= 200 Dreiecke.
# Verzweigung per Space Colonization wie tools/baeume/baum.py (Berlin, dort unveraendert), Laub als Bueschelkarten aus wald_blatt.py,
# Rinde je Art (Poly Haven CC0, Birke selbst erzeugt), ein Atlas fuer alle fuenf Arten, Stufen nah (<= 6000 Dreiecke) und mittel (<= 1200).
# Aufruf (Mac mini, venv): python wald_arten.py   -> ~/drift/teufelsberg/wald/{modell/wald.glb, modell/atlas.png, modell/netze.npz, modell/info.json}
# Danach: Blender wald_impostor.py, dann python wald_atlas.py.
import numpy as np, io, os, sys, json
from scipy.spatial import cKDTree, ConvexHull
from scipy import ndimage
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from glb import glb
B = os.path.expanduser('~/drift/teufelsberg/wald'); OUT = B + '/modell'; os.makedirs(OUT, exist_ok=True)
ARTEN = ['kiefer', 'eiche', 'birke', 'robinie', 'pappel']          # Blattkarten-Plaetze 0-9 und Rindenstreifen 0-4 in dieser Reihenfolge
NEU = ['altkiefer', 'jungbaum', 'strauch']                         # wie die Waldbaeume per Space Colonization; farn eigener Bau
ALLE = ARTEN + NEU + ['farn']
# Blattkarten-Platz (2 Varianten) und Rindenstreifen je Art; strauch und farn haben eigene, berechnete Karten (Plaetze 10, 11)
SLOT = {'kiefer': (0, 1), 'eiche': (2, 3), 'birke': (4, 5), 'robinie': (6, 7), 'pappel': (8, 9), 'altkiefer': (0, 1), 'jungbaum': (2, 3), 'strauch': (10, 10), 'farn': (11, 11)}
RSTR = {'kiefer': 0, 'eiche': 1, 'birke': 2, 'robinie': 3, 'pappel': 4, 'altkiefer': 0, 'jungbaum': 1, 'strauch': 3, 'farn': 4}
# kb Kronenansatz (Anteil der Hoehe), d Kronenbreite/Hoehe, prof Kronenprofil (Hoehe in der Krone -> rel. Radius), leit Leittrieb,
# ballen/brad Astpartien, auf Wuchs nach oben, haengen Zweige nach unten, rausch Unruhe, stamm Stammradius/Hoehe am Fuss, lehnen Schraeglage
P = {
 'kiefer': dict(kb=.60, d=.31, prof=[(0, .45), (.15, .80), (.38, 1.), (.62, 1.), (.82, .88), (.94, .62), (1, .32)], leit=.80, ballen=12, brad=(.085, .14), auf=.05, haengen=0., rausch=.24, stamm=.0080, lehnen=.0, seed=3, karte=(.110, .190), kart=(1300, 300), aussen=.55, klumpen=.22, schief=.14),
 'eiche':  dict(kb=.40, d=.38, prof=[(0, .42), (.14, .82), (.38, 1.), (.62, .95), (.82, .68), (.95, .32), (1, .08)], leit=.52, ballen=22, brad=(.075, .125), auf=.06, haengen=0., rausch=.32, stamm=.0095, lehnen=.0, seed=11, karte=(.100, .185), kart=(1450, 330), aussen=.5, klumpen=.20, schief=.12),
 # Birke (23.12.): lockere, haengende Krone mit tieferem Ansatz (vorher kb .40, haengen .30, dichte Kugel -> "Lolli" mit weisser Stange)
 'birke':  dict(kb=.27, d=.40, prof=[(0, .46), (.14, .80), (.36, 1.), (.60, .88), (.80, .62), (.94, .28), (1, .06)], leit=.92, ballen=36, brad=(.046, .080), auf=.0, haengen=1.0, rausch=.24, stamm=.0062, lehnen=.0, seed=13, karte=(.082, .160), kart=(1250, 290), aussen=.32, klumpen=.10, schief=.06, boden=.50, haengelaub=1.05),
 'robinie': dict(kb=.36, d=.42, prof=[(0, .46), (.16, .88), (.40, 1.), (.64, .90), (.84, .60), (.96, .25), (1, .08)], leit=.42, ballen=16, brad=(.080, .135), auf=.05, haengen=0., rausch=.36, stamm=.0088, lehnen=.05, seed=17, karte=(.100, .185), kart=(1300, 300), aussen=.5, klumpen=.24, schief=.16),
 'pappel': dict(kb=.36, d=.41, prof=[(0, .40), (.20, .80), (.45, 1.), (.70, .95), (.88, .68), (.97, .30), (1, .08)], leit=.75, ballen=26, brad=(.070, .120), auf=.25, haengen=0., rausch=.18, stamm=.0078, lehnen=.0, seed=19, karte=(.100, .185), kart=(1450, 330), aussen=.5, klumpen=.16, schief=.08),
 # Altkiefer: flache, lichte Schirmkrone aus wenigen grossen Bueschelpartien, oben am breitesten, Stamm oben fuchsrot (A10)
 'altkiefer': dict(kb=.64, d=.37, prof=[(0, .26), (.22, .62), (.48, .92), (.70, 1.), (.86, .96), (.96, .74), (1, .50)], leit=.50, ballen=8, brad=(.105, .165), auf=.16, haengen=0., rausch=.30, stamm=.0086, lehnen=.0, seed=23, karte=(.120, .200), kart=(1250, 290), aussen=.70, klumpen=.30, schief=.18),
 # Unterholz: junge Eiche/Buche (2-6 m) und Strauch (Faulbaum/Brombeere, 0,5-2 m), kleine Budgets
 'jungbaum': dict(kb=.22, d=.46, prof=[(0, .55), (.20, .92), (.45, 1.), (.70, .84), (.88, .55), (.97, .22), (1, .05)], leit=.70, ballen=9, brad=(.11, .17), auf=.08, haengen=0., rausch=.34, stamm=.0120, lehnen=.03, seed=29, karte=(.120, .200), kart=(230, 70), aussen=.50, klumpen=.22, schief=.14),
 'strauch': dict(kb=.05, d=.66, prof=[(0, .70), (.25, 1.), (.55, .96), (.80, .72), (.95, .36), (1, .10)], leit=.35, ballen=18, brad=(.10, .16), auf=.10, haengen=.35, rausch=.40, stamm=.0120, lehnen=.0, seed=31, karte=(.190, .290), kart=(260, 72), aussen=.55, klumpen=.25, schief=.0, boden=.0)}
RINDE = {'kiefer': ('pine_bark', (1.0, .96, .92)), 'eiche': ('jolcham_oak_bark_01', (.92, .92, .92)), 'birke': (None, (.92, .92, .92)), 'robinie': ('bark_willow_02', (.86, .84, .82)), 'pappel': ('bark_brown_02', (.98, .98, .96))}
# Atlas 2048 x 2048: Laubkarten 3 Spalten x 4 Zeilen zu 469 x 512 (links, 10 belegt), Rindenstreifen 5 x 128 px rechts ab x 1408 (volle Hoehe, 16 Kacheln)
KW, KH, RX, RW = 469, 512, 1408, 128
def karte_uv(s):
    c, r = s % 3, s // 3
    return (c * KW + 3) / 2048, (c * KW + KW - 3) / 2048, (r * KH + 3) / 2048, (r * KH + KH - 3) / 2048
STR = lambda a: ((RX + RW * RSTR[a] + 3) / 2048, (RX + RW * RSTR[a] + RW - 3) / 2048)

def einh(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def skelett(art):
    p = P[art]; rg = np.random.default_rng(p['seed']); kb = p['kb']; R = p['d'] / 2
    pt = np.array(p['prof']); prof = lambda t: np.interp(t, pt[:, 0], pt[:, 1])
    ph = rg.uniform(0, 6.28, (7,)); kk = p['klumpen'] / .13; kl = lambda a, t: 1 + kk * (.13 * np.sin(3 * a + ph[0] + 4 * t) + .11 * np.sin(5 * a + ph[1] - 7 * t) + .08 * np.sin(2 * a + ph[2] + 11 * t)) - .04
    n = 30000; t = rg.random(n); a = rg.uniform(0, 2 * np.pi, n); r = np.sqrt(rg.random(n))
    rr = prof(t) * R * kl(a, t) * r; A = np.c_[rr * np.cos(a), kb + t * (.985 - kb), rr * np.sin(a)]; A = A[rg.random(n) < prof(t) ** 2 * (.25 + .75 * r ** 2)]
    sf = p['schief']; A[:, 0] = A[:, 0] * (1 + sf) + sf * .35 * (A[:, 1] - kb); A[:, 2] *= 1 - .6 * sf   # einseitige Krone (Licht von einer Seite)
    nb = p['ballen']; bi = [A[0]]; D = np.full(len(A), 9.)
    for _ in range(nb - 1): D = np.minimum(D, np.linalg.norm(A - bi[-1], axis=1)); bi.append(A[np.argmax(D * rg.uniform(.55, 1, len(A)))])
    bi = np.array(bi); br = rg.uniform(*p['brad'], nb); e, j = cKDTree(bi).query(A); q = (A - bi[j]) * np.array([1, 1.35, 1]); A = A[np.linalg.norm(q, axis=1) < br[j]][:4200]
    nodes = [np.array([0., 0, 0])]; par = [-1]; st = .0125; d = einh(np.array([p['lehnen'], 1., p['lehnen'] * .4]))
    ziel = kb + (1 - kb) * p['leit'] * .75
    while nodes[-1][1] < ziel:
        d = einh(d + rg.normal(0, .035, 3) + np.array([0, .14, 0]) - np.array([nodes[-1][0] - p['lehnen'] * nodes[-1][1], 0, nodes[-1][2]]) * .5); nodes.append(nodes[-1] + d * st); par.append(len(nodes) - 2)
    N = np.array(nodes); par = list(par); lebt = np.ones(len(A), bool)
    sperr = N[:, 1] < kb * .95
    for it in range(200):
        N_ = N.copy(); N_[:len(sperr)][sperr] = 99
        tr = cKDTree(N_); di, ix = tr.query(A[lebt]); Al = A[lebt]; m = di < .30
        if not m.any(): break
        s = np.zeros_like(N); np.add.at(s, ix[m], einh(Al[m] - N[ix[m]])); w = np.unique(ix[m])
        ab = np.hypot(N[w, 0], N[w, 2]) / max(R, 1e-3)
        g = einh(einh(s[w]) + rg.normal(0, p['rausch'], (len(w), 3)) + np.array([0, p['auf'], 0]) - np.c_[0 * ab, p['haengen'] * ab ** 2, 0 * ab]); neu = N[w] + g * st
        ok = tr.query(neu)[0] > st * .55
        if not ok.any(): break
        N = np.vstack([N, neu[ok]]); par += list(w[ok]); q = np.where(lebt)[0]; lebt[q[cKDTree(neu[ok]).query(Al)[0] < .027]] = False
        if len(N) > 16000: break
    par = np.array(par); n = len(N); rad = np.zeros(n); ri = 2.35; tip = .00060; ch = [[] for _ in range(n)]
    for i in range(1, n): ch[par[i]].append(i)
    for i in range(n - 1, -1, -1): rad[i] = tip ** ri if not ch[i] else sum(rad[c] for c in ch[i])
    rad = rad ** (1 / ri); k = np.log(p['stamm'] / tip) / np.log(rad[0] / tip); rad = tip * (rad / tip) ** k
    rad *= 1 + .7 * np.exp(-N[:, 1] / .010)   # Wurzelanlauf
    return N, par, ch, rad, rg

def ketten(N, par, ch, rad):
    out = []; st = [(0, -1)]
    while st:
        s, v = st.pop(); k = [v] if v >= 0 else []; i = s
        while True:
            k.append(i)
            if not ch[i]: break
            c = sorted(ch[i], key=lambda j: -rad[j]); st += [(j, i) for j in c[1:]]; i = c[0]
        out.append(k)
    return sorted(out, key=lambda k: -rad[k[1] if len(k) > 1 else k[0]] * len(k) ** .5)

def dp(Q, eps):
    if len(Q) < 3: return list(range(len(Q)))
    a, b = Q[0], Q[-1]; ab = b - a; L = ab @ ab; t = np.clip(((Q - a) @ ab) / max(L, 1e-12), 0, 1); d = np.linalg.norm(Q - (a + t[:, None] * ab), axis=1); i = d.argmax()
    if d[i] < eps: return [0, len(Q) - 1]
    l = dp(Q[:i + 1], eps); return l + [i + x for x in dp(Q[i:], eps)[1:]]

def ton(art, y):
    """Farbe der Rinde je Hoehe (multipliziert die Textur): Kiefer unten graubraun, oben fuchsrot; Birke am Fuss schwarzborkig."""
    y = np.asarray(y, float)
    if art == 'kiefer':
        t = np.clip((y - .35) / .30, 0, 1)[..., None]; return (1 - t) * np.array([.52, .49, .47]) + t * np.array([.95, .76, .58])
    if art == 'altkiefer':
        t = np.clip((y - .38) / .22, 0, 1)[..., None]; return (1 - t) * np.array([.50, .47, .45]) + t * np.array([1., .72, .50])
    if art == 'birke':
        t = np.clip((y - .04) / .10, 0, 1)[..., None]; return (1 - t) * np.array([.26, .25, .24]) + t * np.array([.92, .92, .90])
    return np.ones(y.shape + (3,))

def holz(art, N, rad, kt, budget, eps, seiten, zent, hue, kachel=16):
    V = []; No = []; U = []; C = []; F = []; nt = 0; nv = 0; u0, u1 = STR(art)
    for z, k in enumerate(kt):
        k = np.array(k); r = rad[k].copy()
        if len(k) > 1 and z > 0: r[0] = min(r[0], r[1] * 1.15)
        Q = N[k]; s = dp(Q, eps)
        if z == 0: s = sorted(set(s) | set(np.where(Q[:, 1] < .03)[0].tolist()) | set(np.where(np.diff(Q[:, 1] // .06, prepend=-1) != 0)[0].tolist()))
        Q = Q[s]; r = r[s]; m = seiten(r.max(), z); t = 2 * m * (len(s) - 1)
        if nt + t > budget: continue
        nt += t; T = einh(np.gradient(Q, axis=0)) if len(Q) > 2 else einh(np.repeat((Q[1] - Q[0])[None], 2, 0)); u = einh(np.cross(T[0], [.31, .2, .93])); v = 0.
        umf = 2 * np.pi * max(r.max() * .8, .003)
        for i in range(len(Q)):
            u = einh(u - T[i] * (u @ T[i])); w = np.cross(T[i], u); a = np.arange(m + 1) / m * 2 * np.pi; n = np.cos(a)[:, None] * u + np.sin(a)[:, None] * w
            rr = r[i] * np.ones(m + 1)
            if z == 0 and Q[i, 1] < .02: rr = rr * (1 + .20 * np.cos(a * 5 + 1) * np.exp(-Q[i, 1] / .007))
            V.append(Q[i] + n * rr[:, None]); No.append(n)
            if i: v += np.linalg.norm(Q[i] - Q[i - 1]) / umf / kachel
            U.append(np.c_[u0 + (u1 - u0) * np.arange(m + 1) / m, np.full(m + 1, v)])
            ao = 1 - .5 * np.clip(1 - np.linalg.norm((Q[i] - zent) / hue), 0, .8) if Q[i, 1] > zent[1] - hue[1] * .8 else 1.
            C.append(np.clip(np.full((m + 1, 3), ao) * ton(art, Q[i, 1]), 0, 1))
            if i:
                b0 = nv + (i - 1) * (m + 1); b1 = b0 + m + 1; j = np.arange(m); F.append(np.c_[b0 + j, b1 + j, b1 + j + 1]); F.append(np.c_[b0 + j, b1 + j + 1, b0 + j + 1])
        nv += len(Q) * (m + 1)
    return np.vstack(V), np.vstack(No), np.vstack(U), np.vstack(C), np.vstack(F)

def laub(art, N, par, rad, n, L, rg, zent, hue, off):
    p = P[art]; kand = np.where((rad < .0026) & (N[:, 1] > p['kb'] * .92))[0]; rn = np.linalg.norm((N[kand] - zent) / hue, axis=1)
    w = .12 + np.clip(rn, 0, 1.1) ** 3; pick = []; D = np.full(len(kand), 9.); i = rg.integers(len(kand))
    for _ in range(min(n, len(kand))):
        pick.append(i); D = np.minimum(D, np.linalg.norm(N[kand] - N[kand[i]], axis=1)); i = int(np.argmax(D * w * (.75 + .25 * rg.random(len(kand)))))
    k = kand[np.array(pick)]
    if len(k) < n: k = np.r_[k, rg.choice(kand, n - len(k))]
    q_ = N[k]; bd = einh(N[k] - N[par[k]]); au = einh((q_ - zent) / hue ** 2)
    nb = 44; zz = q_[rg.choice(len(q_), nb, False)]
    for _ in range(8):
        l = cKDTree(zz).query(q_)[1]; zz = np.array([q_[l == j].mean(0) if (l == j).any() else zz[j] for j in range(nb)])
    rnk = np.clip(rn[np.searchsorted(kand, k)], 0, 1.2)
    extra = {'birke': np.c_[0 * rnk, -p.get('haengelaub', .55) * rnk ** 1.3, 0 * rnk], 'kiefer': np.c_[0 * rnk, .10 + 0 * rnk, 0 * rnk], 'altkiefer': np.c_[0 * rnk, .22 + 0 * rnk, 0 * rnk],
             'pappel': np.c_[0 * rnk, .18 + 0 * rnk, 0 * rnk], 'strauch': np.c_[0 * rnk, .12 + 0 * rnk, 0 * rnk]}.get(art, 0)
    d = einh(p['aussen'] * au + .35 * bd + rg.normal(0, .50, (n, 3)) + np.array([0, .05, 0]) + extra); q = einh(np.cross(d, rg.normal(0, 1, (n, 3))))
    l_ = L * rg.uniform(.78, 1.2, n) * (1 - .25 * np.clip(rnk, 0, 1)); b_ = l_ * (KW / KH) * .5
    p0 = q_ - d * l_[:, None] * .28; V = np.stack([p0 - q * b_[:, None], p0 + q * b_[:, None], p0 + q * b_[:, None] + d * l_[:, None], p0 - q * b_[:, None] + d * l_[:, None]], 1)
    V[..., 1] = np.maximum(V[..., 1], p['kb'] * p.get('boden', .80))
    cc = np.repeat(zz[l][:, None], 4, 1); no = einh(.52 * einh((V - zent) / hue ** 2) + .62 * einh(V - cc) + np.array([0, .10, 0]))
    rt = np.linalg.norm((V - zent) / hue, axis=2); rb = np.linalg.norm(V - cc, axis=2) / .085
    ao = (.36 + .64 * np.clip((rt - .35) / .6, 0, 1) ** 1.2) * (.62 + .38 * np.clip(rb, 0, 1)) * (.80 + .20 * np.clip((V[..., 1] - zent[1]) / hue[1] * .5 + .5, 0, 1))
    tn = np.exp(rg.normal(0, .06, nb))[l] * np.exp(rg.normal(0, .07, n)); gelb = rg.normal(0, .05, nb)[l] + rg.normal(0, .03, n)
    C = np.clip(ao[..., None] * tn[:, None, None] * np.stack([1 + gelb, np.ones(n), 1 - gelb], 1)[:, None] * .93, 0, 1)
    ka = rg.integers(0, 2, n); sp = rg.random(n) < .5
    uv = np.array([karte_uv(SLOT[art][k_]) for k_ in (0, 1)]); x0 = uv[ka, 0]; x1 = uv[ka, 1]; yo = uv[ka, 2]; yu = uv[ka, 3]
    xa = np.where(sp, x0, x1); xb = np.where(sp, x1, x0)
    U = np.stack([np.c_[xa, yu], np.c_[xb, yu], np.c_[xb, yo], np.c_[xa, yo]], 1)
    f = off + np.arange(n)[:, None] * 4; F = np.r_[f + [0, 1, 2], f + [0, 2, 3]]
    return V.reshape(-1, 3), no.reshape(-1, 3), U.reshape(-1, 2), C.reshape(-1, 3), F

def birkenrinde(rg, w=118, h=128):
    """Weisse Birkenrinde mit quer liegenden dunklen Lentizellen und einzelnen schwarzen Rautenflecken (nahtlos)."""
    b = np.ones((h, w, 3), np.float32) * np.array([.86, .85, .80]); g = ndimage.gaussian_filter(rg.normal(0, 1, (h, w)), (6, 2), mode='wrap')
    b *= (1 + .05 * g / (g.std() + 1e-6))[..., None]
    for _ in range(60):   # Lentizellen: kurze waagerechte Striche
        y, x = rg.integers(0, h), rg.integers(0, w); L = rg.integers(4, 16); t = rg.integers(1, 3); c = rg.uniform(.15, .45)
        for dy in range(t):
            for dx in range(L): b[(y + dy) % h, (x + dx) % w] = b[(y + dy) % h, (x + dx) % w] * .25 + c * .75
    for _ in range(12):   # schwarze Rautenflecken (23.12.: mehr, Stamm wirkt sonst als weisse Stange)
        y, x = rg.integers(0, h), rg.integers(0, w); s = rg.integers(4, 9)
        for dy in range(-s, s + 1):
            for dx in range(-2 * s, 2 * s + 1):
                if abs(dy) / s + abs(dx) / (2 * s) < 1: b[(y + dy) % h, (x + dx) % w] = np.array([.08, .075, .07])
    b = ndimage.gaussian_filter(b, (.6, .6, 0), mode='wrap')
    return np.clip(b, 0, 1)

def _blattform(n, L, B, spitz=.8):
    """Umriss eines Blatts entlang der Mittelrippe (Laenge L, Breite B): Liste (u, halbe Breite)."""
    u = np.linspace(0, 1, n); return u, B / 2 * np.sin(np.pi * u) ** spitz * (1 - .25 * u)

def karte_strauch(rg, W=938, H=1024, S=2):
    """Bueschelkarte Strauch: Zweig mit eiformigen Blaettern (Faulbaum) und gesaegten Fiederblaettern (Brombeere), dunkelgruen."""
    from PIL import ImageDraw
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for zw in range(5):   # fuenf Zweige aus dem Fuss, dicht belaubt (23.12.: drei Zweige wirkten im Spiel wie lose Blattbueschel)
        a0 = np.radians([-28, -14, 0, 14, 28][zw] + rg.normal(0, 3)); lz = H * S * rg.uniform(.66, .86)
        t = np.linspace(0, 1, 24); kr = float(np.clip(rg.normal(0, .25), -.15, .15))
        X = W * S / 2 + np.sin(a0 + kr * t) * lz * t; Y = H * S - np.cos(a0 + kr * t) * lz * t
        d.line(list(zip(X, Y)), fill=(64, 50, 32, 255), width=6 * S)
        for i in range(13):
            tt = .10 + .88 * i / 12 + rg.uniform(-.03, .03); k = min(int(tt * 23), 23); bx, by = X[k], Y[k]; seite = 1 if i % 2 else -1
            ang = a0 + kr * tt + seite * np.radians(rg.uniform(36, 72)); L = S * rg.uniform(140, 210) * (1 - .25 * tt); B = L * rg.uniform(.46, .60)
            fiedrig = rg.random() < .35
            u, hb = _blattform(28, L, B, .75)
            if fiedrig: hb = hb * (1 + .10 * np.sign(np.sin(u * 40)))   # gesaegt
            ex, ey = np.sin(ang), -np.cos(ang); nx, ny = -ey, ex
            P = [(bx + ex * L * uu + nx * h, by + ey * L * uu + ny * h) for uu, h in zip(u, hb)] + [(bx + ex * L * uu - nx * h, by + ey * L * uu - ny * h) for uu, h in zip(u[::-1], hb[::-1])]
            g = rg.uniform(.78, 1.15); gelb = rg.normal(0, .06)
            if min(q[0] for q in P) < 4 * S or max(q[0] for q in P) > W * S - 4 * S or min(q[1] for q in P) < 4 * S: continue   # kein am Kartenrand abgeschnittenes Blatt
            c = (int(np.clip(46 * g * (1 + gelb), 0, 255)), int(np.clip(80 * g, 0, 255)), int(np.clip(28 * g * (1 - gelb), 0, 255)), 255)
            d.polygon(P, fill=c); d.line([(bx, by), (bx + ex * L * .95, by + ey * L * .95)], fill=(min(c[0] + 22, 255), min(c[1] + 26, 255), min(c[2] + 12, 255), 255), width=2 * S)
    return im.resize((W, H), Image.LANCZOS)

def karte_farn(rg, W=938, H=1024, S=2):
    """Farnwedel (Adlerfarn): Spindel von unten nach oben, Fiedern beidseits, zur Spitze kuerzer, Fiederchen gelappt, frisches Gruen."""
    from PIL import ImageDraw
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    t = np.linspace(0, 1, 40); X = W * S / 2 + 26 * S * np.sin(t * 2.2); Y = H * S - t * (H * S - 30 * S)
    d.line(list(zip(X, Y)), fill=(92, 110, 40, 255), width=5 * S)
    for i in range(30):
        tt = .10 + .87 * i / 29; k = min(int(tt * 39), 39); bx, by = X[k], Y[k]; seite = 1 if i % 2 else -1
        Lp = S * (W * .47 * (1 - tt) ** .85 + 22); ang = seite * np.radians(62 - 18 * tt + rg.normal(0, 4))
        ex, ey = np.sin(ang), -np.cos(ang); nx, ny = -ey, ex
        n = max(4, int(Lp / (S * 16)))
        g = rg.uniform(.85, 1.12)
        for j in range(n):   # Fiederchen
            u = (j + .5) / n; px_, py_ = bx + ex * Lp * u, by + ey * Lp * u; r1 = Lp / n * .62; r2 = r1 * .48 * (1.15 - .5 * u)
            for sj in (-1, 1):
                cx, cy = px_ + sj * nx * r2 * .9 + ex * r1 * .25, py_ + sj * ny * r2 * .9 + ey * r1 * .25
                c = (int(np.clip(70 * g, 0, 255)), int(np.clip(108 * g, 0, 255)), int(np.clip(32 * g, 0, 255)), 255)
                d.ellipse([cx - r1 * .55, cy - r1 * .55, cx + r1 * .55, cy + r1 * .55], fill=c)
        d.line([(bx, by), (bx + ex * Lp, by + ey * Lp)], fill=(95, 118, 45, 255), width=3 * S)
    return im.resize((W, H), Image.LANCZOS)

def farn_netz(n_w, seg, rg):
    """Farn als Rosette aus n_w gebogenen Wedeln (Bandstreifen mit seg Abschnitten), Hoehe auf 1 normiert, Karte Platz 11."""
    V = []; No = []; U = []; C = []; F = []; x0, x1, yo, yu = karte_uv(SLOT['farn'][0]); nv = 0
    for i in range(n_w):
        ph = 2 * np.pi * i / n_w + rg.normal(0, .25); l = rg.uniform(.80, 1.15); stl = rg.uniform(.9, 1.2)
        s = np.linspace(0, 1, seg + 1); r = l * .62 * s; y = l * stl * (1.5 * s - 1.0 * s ** 2)
        sp = np.c_[r * np.cos(ph), y, r * np.sin(ph)]; tg = einh(np.gradient(sp, axis=0)); quer = einh(np.cross(tg, [0, 1, 0]) + rg.normal(0, .15, 3))
        w = .21 * l * np.sin(np.pi * np.clip(s * 1.04, 0, 1)) ** .55 + .015
        for k in range(seg + 1):
            q_ = quer[k]; V += [sp[k] - q_ * w[k] / 2, sp[k] + q_ * w[k] / 2]; nk = np.cross(q_, tg[k]); n_ = einh(nk * (1 if nk[1] > 0 else -1) + np.array([0, .35, 0])); No += [n_, n_]
            v = yu + (yo - yu) * s[k]; U += [[x0, v], [x1, v]]; ao = .55 + .45 * s[k]; C += [[ao, ao, ao]] * 2
        for k in range(seg):
            b = nv + 2 * k; F += [[b, b + 1, b + 3], [b, b + 3, b + 2]]
        nv += 2 * (seg + 1)
    V = np.array(V); V[:, 1] /= V[:, 1].max()
    return V, np.array(No), np.array(U), np.array(C), np.array(F)

def atlas():
    A = np.zeros((2048, 2048, 4), np.float32); rg = np.random.default_rng(5)
    neu = {'strauch0': karte_strauch(np.random.default_rng(41)), 'farn0': karte_farn(np.random.default_rng(43))}
    for nm, bi in neu.items(): bi.save(f'{B}/blatt/{nm}.png')
    for s_, (a, k) in enumerate([(a, k) for a in ARTEN for k in (0, 1)] + [('strauch', 0), ('farn', 0)]):
        if True:
            im = np.asarray(Image.open(f'{B}/blatt/{a}{k}.png').convert('RGBA')).astype(np.float32) / 255
            al = im[..., 3:]; l = np.where(im[..., :3] <= .04045, im[..., :3] / 12.92, ((im[..., :3] + .055) / 1.055) ** 2.4) * np.array([1.16, 1.07, 1.02])
            pm = np.concatenate([l * al, al], 2).reshape(KH, 2, KW, 2, 4).mean((1, 3)); al = pm[..., 3]; c = pm[..., :3] / np.maximum(al, 1e-4)[..., None]
            ix = ndimage.distance_transform_edt(al < .35, return_indices=True)[1]; c = c[ix[0], ix[1]]; g = ndimage.gaussian_filter(c, (6, 6, 0)); dd = ndimage.distance_transform_edt(al < .35)[..., None]; c = np.where(dd > 6, g, c)
            al = np.clip(al, 0, 1); al[:2] = 0; al[:, :2] = 0; al[:, -2:] = 0; al[-1:] = 0
            c = np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055); cx, cy = s_ % 3, s_ // 3
            A[cy * KH:cy * KH + KH, cx * KW:cx * KW + KW] = np.concatenate([c, al[..., None]], 2)
    for i, a in enumerate(ARTEN):
        t, tn = RINDE[a]
        if t: im = np.asarray(Image.open(f'{B}/roh/rinde/{t}.jpg').convert('RGB').resize((RW - 10, RW), Image.LANCZOS)).astype(np.float32) / 255 * np.array(tn)
        else: im = birkenrinde(rg, RW - 10, RW)
        print(a, t, im.mean((0, 1)).round(3))
        im = np.concatenate([im[:, -5:], im, im[:, :5]], 1); A[:, RX + RW * i:RX + RW * i + RW, :3] = np.tile(im, (2048 // RW, 1, 1)); A[:, RX + RW * i:RX + RW * i + RW, 3] = 1
    o = io.BytesIO(); Image.fromarray((np.clip(A, 0, 1) * 255 + .5).astype(np.uint8)).save(o, 'PNG', optimize=True); return o.getvalue()

# Stufen je Art: (Holzbudget, Vereinfachung, Laubkarten, Kartengroesse), Grenzen nah/mittel
def stufen(art):
    kn, km = P[art]['kart']; Ln, Lm = P[art]['karte']
    if art in ('jungbaum', 'strauch'):
        return {'nah': (220 if art == 'jungbaum' else 230, .0045, kn, Ln), 'mittel': (36, .014, km, Lm)}, (800, 200)
    return {'nah': (1500, .0030, kn, Ln), 'mittel': (240, .010, km, Lm)}, (6000, 1200)
def seiten_fn(art, st):
    if art in ('jungbaum', 'strauch'): return (lambda r, z: 5 if z == 0 else 3) if st == 'nah' else (lambda r, z: 3)
    if st == 'nah': return lambda r, z: 8 if z == 0 else 5 if r > .004 else 4 if r > .0018 else 3
    return lambda r, z: 5 if z == 0 else 3

if __name__ == '__main__':
    M = {}; info = {}
    for art in ARTEN + NEU:
        N, par, ch, rad, rg = skelett(art); kt = ketten(N, par, ch, rad); kro = N[N[:, 1] > P[art]['kb'] * 1.05]; lo, hi = np.percentile(kro, 1, 0), np.percentile(kro, 99, 0); zent = (lo + hi) / 2; zent[1] -= .01; hue = (hi - lo) / 2 * 1.08
        print(art, 'Knoten', len(N), 'Ketten', len(kt), 'Krone', lo.round(3), hi.round(3), flush=True)
        stu, grenze = stufen(art)
        for st, (bh, eps, n, L) in stu.items():
            h = holz(art, N, rad, kt[:300 if st == 'nah' else 14], bh, eps, seiten_fn(art, st), zent, hue); l = laub(art, N, par, rad, n, L, np.random.default_rng(P[art]['seed'] + 1), zent, hue, len(h[0]))
            M[f'{art}_{st}'] = [np.concatenate([a, b]) for a, b in zip(h, l)]
            print(' ', st, 'Holz', len(h[4]), 'Laub', len(l[4]), 'gesamt', len(M[f'{art}_{st}'][4]), flush=True)
            assert len(M[f'{art}_{st}'][4]) <= grenze[0 if st == 'nah' else 1], (art, st, len(M[f'{art}_{st}'][4]))
        v = M[art + '_nah'][0]; sk = 1 / np.percentile(v[:, 1], 99.95)
        for st in ('nah', 'mittel'): M[f'{art}_{st}'][0] = M[f'{art}_{st}'][0] * sk
        # krone = flaechengleicher Durchmesser der Kronenhuelle (Draufsicht) / 1,3: das Spiel zeichnet die Krone dann 1,3-mal so breit wie die
        # gemessene Kronenflaeche (Wasserscheide teilt ineinandergreifende Kronen, mit 1,3 deckt das Kronendach wie im Luftbild rund 88 %)
        v = M[art + '_nah'][0]; hl = ConvexHull(v[v[:, 1] > min(.3, P[art]['kb'] * .9)][:, [0, 2]]); kae = 2 * np.sqrt(hl.volume / np.pi); rr = np.hypot(v[:, 0], v[:, 2])
        info[art] = {'krone': round(float(kae / 1.3), 3), 'krone_huelle': round(float(kae), 3), 'krone_aussen': round(float(2 * np.percentile(rr, 97)), 3), 'kronenansatz': round(float(P[art]['kb'] * sk), 3)}
        print('  Hoehe', v[:, 1].max().round(3), info[art], flush=True)
        assert info[art]['krone_aussen'] <= 1.08, (art, 'zu breit fuer den Fernbild-Rahmen 1,14')
    # Farn: Rosette (nah 16 Wedel x 5 Abschnitte, mittel 8 x 2); krone hier = Durchmesser der Rosette (kein Kronendach)
    rgf = np.random.default_rng(37)
    for st, (nw, sg) in {'nah': (16, 5), 'mittel': (8, 2)}.items():
        M[f'farn_{st}'] = list(farn_netz(nw, sg, np.random.default_rng(37))); print('  farn', st, len(M[f'farn_{st}'][4]), 'Dreiecke', flush=True)
        assert len(M[f'farn_{st}'][4]) <= (800 if st == 'nah' else 200)
    v = M['farn_nah'][0]; hl = ConvexHull(v[:, [0, 2]]); kae = 2 * np.sqrt(hl.volume / np.pi)
    info['farn'] = {'krone': round(float(kae), 3), 'krone_huelle': round(float(kae), 3), 'krone_aussen': round(float(2 * np.percentile(np.hypot(v[:, 0], v[:, 2]), 97)), 3), 'kronenansatz': .0}
    print('  farn', info['farn'], flush=True)
    np.savez(f'{OUT}/netze.npz', **{f'{k}__{i}': x for k, v in M.items() for i, x in enumerate(v)})
    bild = atlas(); print('Atlas', len(bild)); open(f'{OUT}/atlas.png', 'wb').write(bild); json.dump(info, open(f'{OUT}/info.json', 'w'), indent=1)
    glb(f'{OUT}/wald.glb', M, {"name": "baum", "doubleSided": True, "alphaMode": "MASK", "alphaCutoff": .42, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": .85}}, [("image/png", bild)])
    print(os.path.getsize(f'{OUT}/wald.glb'))
