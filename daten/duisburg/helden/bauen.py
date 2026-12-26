# Heldenbauten Duisburg-Nord: saubere Modelle der Wahrzeichen (Hochofen 5 mit Gerüst, Gichtbühne, Fallrohr und Staubsack, Hochofen 1 und 2, Winderhitzer,
# drei gemauerte Kamine, Gasometer, Gichtgasleitungen auf Fachwerkstützen) aus den Messwerten in mess.json, mess_cowper.json und mess_ho2.json
# (messen.py, messen_cowper.py, messen_ho2.py; Laserpunkte 3D-Messdaten NRW).
# Ausgabe: helden.glb (Netze helden_<teil>_<nah|mittel|fern>, Materialien stahl/ziegel/beton ohne Bilder; Eckpunktfarbe = Umgebungsverdeckung,
# Rost- und Rußverlauf), kollision.json (Prismen wie anlagen/), rohre.json (Kapseln), landbar.json ({name, umriss, y}), helden.json.
# Koordinaten = Spiel (x Ost, y oben, z Süd; docs/VERTRAG-duisburg.md). UV in Metern (Kachelbilder), v wächst nach oben (das Spiel dreht die Bilder nicht weiter).
# Aufruf (Mac mini): ~/drift/venv/bin/python -I bauen.py <mess.json> <dgm_spiel.tif> <ziel-ordner>
import sys, os, json, math, struct
from pathlib import Path
import numpy as np, rasterio

MESS = json.load(open(sys.argv[1]))
_mc = Path(sys.argv[1]).with_name('mess_cowper.json'); MESS_COWPER = json.load(open(_mc)) if _mc.exists() else None   # messen_cowper.py (zwei Reihen bei Hochofen 1/2)
_mh = Path(sys.argv[1]).with_name('mess_ho2.json'); MESS_HO12 = json.load(open(_mh)) if _mh.exists() else None        # messen_ho2.py (Hochofen 1 und 2: Plattform, Ofen, Bühnen, Rohre)
with rasterio.open(sys.argv[2]) as f: DGM = f.read(1)
ZIEL = Path(sys.argv[3]); ZIEL.mkdir(parents=True, exist_ok=True)
STUFEN = ('nah', 'mittel', 'fern')
UVS = {'stahl': 3.0, 'ziegel': 1.0, 'beton': 2.0}     # Kachelgröße der Bilder in Metern (Stahl 3 m: Rostflecken wiederholen sich sonst sichtbar; Ziegel 1 m)
RNG = np.random.default_rng(5)

def boden(x, z):
    i = int(np.clip(round(x + 1499.5), 0, 2999)); j = int(np.clip(round(z + 1499.5), 0, 2999)); return float(DGM[j, i])

def norm(v): v = np.asarray(v, float); return v / np.linalg.norm(v)

# ------------------------------------------------------------------------------------------------ Sammelbehälter
class Eimer:
    def __init__(s): s.P, s.N, s.UV, s.T, s.F, s.n = [], [], [], [], [], 0
    def add(s, P, N, UV, F, tint):
        P = np.asarray(P, float).reshape(-1, 3); s.P.append(P); s.N.append(np.asarray(N, float).reshape(-1, 3)); s.UV.append(np.asarray(UV, float).reshape(-1, 2))
        s.T.append(np.tile(np.asarray(tint, float), (len(P), 1))); s.F.append(np.asarray(F, np.int64).reshape(-1, 3) + s.n); s.n += len(P)
    def fertig(s):
        if not s.n: return None
        return dict(P=np.concatenate(s.P), N=np.concatenate(s.N), UV=np.concatenate(s.UV), T=np.concatenate(s.T), F=np.concatenate(s.F))

KOLL, ROHRE, LAND, SCHNITT = [], [], [], []

class Bau:
    """Ein Teil in einer Stufe. lod: 2 nah, 1 mittel, 0 fern. Aufprall nur in der Stufe nah aufzeichnen (gleiche Maße wie das Bild)."""
    def __init__(s, teil, stufe, name):
        s.teil, s.stufe, s.name, s.lod, s.eimer = teil, stufe, name, {'nah': 2, 'mittel': 1, 'fern': 0}[stufe], {}
    def e(s, m): return s.eimer.setdefault(m, Eimer())
    def seg(s, n): return max(6, int(n * (1, .5, .25)[2 - s.lod]) // 2 * 2) if s.lod < 2 else n
    def dy(s): return (2.5, 6.0, 1e9)[2 - s.lod]

    # ---------------------------------------------------------------- Aufprall
    def prisma(s, umriss, y0, y1, name=None, landbar=False):
        if s.lod == 2: KOLL.append([[[round(float(x), 3), round(float(z), 3)] for x, z in umriss], round(float(y0), 3), round(float(y1), 3), name or s.name] + ([True] if landbar else []))
    def kapsel(s, a, b, r, name=None):
        if s.lod == 2: ROHRE.append({'name': name or s.name, 'a': [round(float(v), 3) for v in a], 'b': [round(float(v), 3) for v in b], 'r': round(float(r), 3)})
    def landen(s, umriss, y, name):
        if s.lod == 2: LAND.append({'name': name, 'umriss': [[round(float(x), 3), round(float(z), 3)] for x, z in umriss], 'y': round(float(y), 3)})

    # ---------------------------------------------------------------- Grundformen
    def zyl(s, cx, cz, y0, y1, r0, r1, seg=32, m='stahl', tint=(1, 1, 1), oben=True, unten=False, koll=True, name=None, innen=False, a0=0.0):
        seg = s.seg(seg); nr = max(1, int(math.ceil((y1 - y0) / s.dy())))
        th = a0 + np.linspace(0, 2 * np.pi, seg + 1); ys = np.linspace(y0, y1, nr + 1); rs = np.linspace(r0, r1, nr + 1)
        dr = (r1 - r0) / max(1e-6, (y1 - y0)); sg = -1 if innen else 1
        T, Y = np.meshgrid(th, ys); R = np.meshgrid(th, rs)[1]
        P = np.stack([cx + R * np.cos(T), Y, cz + R * np.sin(T)], -1).reshape(-1, 3)
        N = np.stack([np.cos(T), np.full_like(T, -dr), np.sin(T)], -1).reshape(-1, 3) * sg
        ra = (r0 + r1) / 2; UV = np.stack([T * ra / UVS[m], Y / UVS[m]], -1).reshape(-1, 2)
        F = []
        for k in range(nr):
            for j in range(seg):
                a = k * (seg + 1) + j; b = a + 1; c = a + seg + 1; d = c + 1; F += [(a, c, b), (b, c, d)]
        s.e(m).add(P, N, UV, F, tint)
        for flag, yy, rr, ny in ((oben, y1, r1, 1), (unten, y0, r0, -1)):
            if flag: s.scheibe(cx, cz, yy, rr, seg, m, tint, ny, a0)
        if koll and s.lod == 2:
            # Prismen je Abschnitt; Vieleck auf dem Kreis (innen) mit dem größeren Radius des Abschnitts → höchstens r·(1 − cos(π/n)) innerhalb der Haut
            n = 16 if max(r0, r1) < 6 else 40; schritte = max(1, int(math.ceil(abs(r1 - r0) / .1)))
            for k in range(schritte):
                ya, yb = y0 + (y1 - y0) * k / schritte, y0 + (y1 - y0) * (k + 1) / schritte; rr = max(r0 + (r1 - r0) * k / schritte, r0 + (r1 - r0) * (k + 1) / schritte)
                s.prisma([(cx + rr * math.cos(t), cz + rr * math.sin(t)) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)], ya, yb, name)

    def scheibe(s, cx, cz, y, r, seg, m, tint, ny=1, a0=0.0):
        th = a0 + np.linspace(0, 2 * np.pi, seg + 1)
        P = np.concatenate([[[cx, y, cz]], np.stack([cx + r * np.cos(th), np.full_like(th, y), cz + r * np.sin(th)], -1)])
        N = np.tile([0, ny, 0], (len(P), 1)); UV = P[:, [0, 2]] / UVS[m]
        F = [(0, j + 2, j + 1) if ny > 0 else (0, j + 1, j + 2) for j in range(seg)]
        s.e(m).add(P, N, UV, F, tint)

    def ring(s, cx, cz, y, r_innen, r_aussen, seg, m, tint, ny=1):
        th = np.linspace(0, 2 * np.pi, seg + 1)
        P = np.concatenate([np.stack([cx + r_innen * np.cos(th), np.full_like(th, y), cz + r_innen * np.sin(th)], -1), np.stack([cx + r_aussen * np.cos(th), np.full_like(th, y), cz + r_aussen * np.sin(th)], -1)])
        N = np.tile([0, ny, 0], (len(P), 1)); UV = P[:, [0, 2]] / UVS[m]; F = []
        for j in range(seg):
            a, b, c, d = j, j + 1, j + seg + 1, j + seg + 2; F += [(a, c, b), (b, c, d)]
        s.e(m).add(P, N, UV, F, tint)

    def kuppel(s, cx, cz, y0, r, h, seg=32, m='stahl', tint=(1, 1, 1), koll=True, name=None):
        seg = s.seg(seg); R = (r * r + h * h) / (2 * h); yc = y0 + h - R; fmax = math.asin(min(1, r / R)) if h < r else math.pi / 2
        if h >= r: R, yc = r, y0
        nf = max(3, int((8, 5, 3)[2 - s.lod] * fmax / (math.pi / 2)) + 1)
        th = np.linspace(0, 2 * np.pi, seg + 1); ph = np.linspace(0, fmax, nf + 1)
        T, PH = np.meshgrid(th, ph)
        N = np.stack([np.sin(PH) * np.cos(T), np.cos(PH), np.sin(PH) * np.sin(T)], -1).reshape(-1, 3)
        P = np.array([cx, yc, cz]) + N * R
        UV = np.stack([T.reshape(-1) * r / UVS[m], (y0 + (fmax - PH.reshape(-1)) * R) / UVS[m]], -1)
        F = []
        for k in range(nf):
            for j in range(seg):
                a = k * (seg + 1) + j; b = a + 1; c = a + seg + 1; d = c + 1; F += [(a, b, c), (b, d, c)]
        s.e(m).add(P, N, UV, F, tint)
        if koll and s.lod == 2:
            for k in range(12):
                ya = y0 + h * k / 12; yb = y0 + h * (k + 1) / 12; rr = math.sqrt(max(0, R * R - (yb - yc) ** 2)) if k < 11 else math.sqrt(max(0, R * R - (ya + (yb - ya) * .7 - yc) ** 2))
                s.prisma([(cx + rr * math.cos(t), cz + rr * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 16, endpoint=False)], ya, yb, name)

    def rohr(s, a, b, r, seg=20, m='stahl', tint=(1, 1, 1), kappen=(True, True), koll=True, name=None, dl=None, flansch=0.0):
        a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; L = float(np.linalg.norm(d)); d /= L
        e1 = np.cross(d, [0, 1, 0]); e1 = norm(e1) if np.linalg.norm(e1) > 1e-6 else norm(np.cross(d, [1, 0, 0])); e2 = np.cross(e1, d)
        seg = s.seg(seg); nl = max(1, int(math.ceil(L / (dl or (2.5, 6, 1e9)[2 - s.lod]))))
        th = np.linspace(0, 2 * np.pi, seg + 1); ts = np.linspace(0, L, nl + 1)
        T, TT = np.meshgrid(th, ts)
        N = (np.cos(T)[..., None] * e1 + np.sin(T)[..., None] * e2).reshape(-1, 3)
        P = (a + TT[..., None] * d).reshape(-1, 3) + N * r
        UV = np.stack([T.reshape(-1) * r / UVS[m], TT.reshape(-1) / UVS[m]], -1)
        F = []
        for k in range(nl):
            for j in range(seg):
                q = k * (seg + 1) + j; F += [(q, q + 1, q + seg + 1), (q + 1, q + seg + 2, q + seg + 1)]
        s.e(m).add(P, N, UV, F, tint)
        for flag, p0, sgn in ((kappen[0], a, -1), (kappen[1], b, 1)):
            if flag:
                ring = p0 + (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2) * r
                PP = np.concatenate([[p0], ring]); NN = np.tile(d * sgn, (len(PP), 1)); UU = np.stack([PP @ e1, PP @ e2], -1) / UVS[m]
                s.e(m).add(PP, NN, UU, [(0, j + 1, j + 2) for j in range(seg)], tint)
        if flansch and s.lod == 2:                          # Flansche: kurze, dickere Ringe alle `flansch` m
            for t in np.arange(flansch / 2, L - .3, flansch):
                s.rohr(a + d * t, a + d * (t + .16), r + .09, seg, m, tuple(np.asarray(tint) * .82), (True, True), koll=False, dl=1e9)
        if koll: s.kapsel(a, b, r, name)

    def kasten(s, c, u, v, w, hu, hv, hw, m='stahl', tint=(1, 1, 1), koll=True, name=None, landbar=False, kappen=True, zelle=None):
        """Quader: Mitte c, Achsen u, v, w (orthonormal), halbe Kanten hu, hv, hw. Flächen bei Bedarf unterteilt (Umgebungsverdeckung)."""
        c = np.asarray(c, float); u, v, w = norm(u), norm(v), norm(w); z = zelle or (2.5, 1e9, 1e9)[2 - s.lod]
        for (n_, a1, a2, h0, h1, h2) in ((u, v, w, hu, hv, hw), (-u, w, v, hu, hw, hv), (v, w, u, hv, hw, hu), (-v, u, w, hv, hu, hw), (w, u, v, hw, hu, hv), (-w, v, u, hw, hv, hu)):
            if not kappen and abs(np.dot(n_, u)) > .99: continue
            n1, n2 = max(1, int(math.ceil(2 * h1 / z))), max(1, int(math.ceil(2 * h2 / z)))
            A, B = np.meshgrid(np.linspace(-h1, h1, n1 + 1), np.linspace(-h2, h2, n2 + 1))
            P = c + n_ * h0 + A.reshape(-1, 1) * a1 + B.reshape(-1, 1) * a2
            # UV: waagrechte Fläche → x/z; senkrechte → (waagrechte Richtung, y)
            if abs(n_[1]) > .7: UV = P[:, [0, 2]] / UVS[m]
            else:
                hr = norm(np.cross([0, 1, 0], n_)); UV = np.stack([P @ hr, P[:, 1]], -1) / UVS[m]
            F = []
            for j in range(n2):
                for i in range(n1):
                    q = j * (n1 + 1) + i; F += [(q, q + 1, q + n1 + 1), (q + 1, q + n1 + 2, q + n1 + 1)]
            s.e(m).add(P, np.tile(n_, (len(P), 1)), UV, F, tint)
        if koll and s.lod == 2:
            # Prisma: Umriss der Grundfläche (Achsen u, w waagrecht angenommen; bei schrägen Balken die Hülle der 8 Ecken in der Ebene)
            ecken = np.array([c + su * hu * u + sv * hv * v + sw * hw * w for su in (-1, 1) for sv in (-1, 1) for sw in (-1, 1)])
            umr = huelle(ecken[:, [0, 2]]); s.prisma(umr, ecken[:, 1].min(), ecken[:, 1].max(), name, landbar)

    def balken(s, a, b, br, ho, m='stahl', tint=(1, 1, 1), koll=True, name=None, oben=(0, 1, 0), kappen=True):
        a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; L = float(np.linalg.norm(d)); d /= L
        e1 = np.cross(oben, d); e1 = norm(e1) if np.linalg.norm(e1) > 1e-6 else norm(np.cross([1, 0, 0], d)); e2 = np.cross(d, e1)
        senkrecht = abs(d[1]) > .97
        s.kasten((a + b) / 2, d, e2, e1, L / 2, ho / 2, br / 2, m, tint, koll=False, kappen=kappen, zelle=(3.0, 1e9, 1e9)[2 - s.lod])
        if koll and s.lod == 2:
            if senkrecht or abs(d[1]) < .03:     # senkrecht oder waagrecht: ein Prisma genügt
                ecken = np.array([a + sv * ho / 2 * e2 + sw * br / 2 * e1 for sv in (-1, 1) for sw in (-1, 1)] + [b + sv * ho / 2 * e2 + sw * br / 2 * e1 for sv in (-1, 1) for sw in (-1, 1)])
                s.prisma(huelle(ecken[:, [0, 2]]), ecken[:, 1].min(), ecken[:, 1].max(), name)
            else:                                  # schräg: Kapsel mit dem halben Querschnitt
                s.kapsel(a, b, min(br, ho) / 2, name)

    def stab(s, a, b, d=.05, m='stahl', tint=(.7, .66, .62)):
        s.balken(a, b, d, d, m, tint, koll=False, kappen=False)

    def platte(s, mitte, u, hu, hw, y, dicke=.25, m='stahl', tint=(.8, .76, .72), name=None, landbar=True, land_name=None):
        """Waagrechte Bühne (Rost) mit Oberkante y: Mitte (x, z), Richtung u in der Ebene."""
        u = norm([u[0], 0, u[1]]); w = np.cross(u, [0, 1, 0])
        c = np.array([mitte[0], y - dicke / 2, mitte[1]])
        s.kasten(c, u, [0, 1, 0], w, hu, dicke / 2, hw, m, tint, koll=True, name=name)
        if landbar and land_name:
            s.landen([tuple((c + su * hu * u + sw * hw * w)[[0, 2]]) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))], y, land_name)

    def gelaender(s, punkte, y, zu=False, hoehe=1.1):
        if s.lod < 2: return
        pk = [np.asarray(p, float) for p in punkte] + ([np.asarray(punkte[0], float)] if zu else [])
        for p, q in zip(pk[:-1], pk[1:]):
            L = float(np.linalg.norm(q - p)); n = max(1, int(math.ceil(L / 1.6)))
            for i in range(n + (0 if zu else 1)):
                t = p + (q - p) * i / n; s.stab([t[0], y, t[1]], [t[0], y + hoehe, t[1]], .05)
            for hh in (hoehe, hoehe * .5):
                s.stab([p[0], y + hh, p[1]], [q[0], y + hh, q[1]], .05)
            # Handlauf als dünnes Prisma (sichtbar = Aufprall)
            s.prisma(huelle(np.array([[p[0], p[1]], [q[0], q[1]], [p[0] + .03, p[1] + .03], [q[0] + .03, q[1] + .03]])), y + hoehe - .05, y + hoehe + .03, 'Geländer')

    def leiter(s, x, z, nx, nz, y0, y1, korb=True, tint=(.45, .42, .4), einzug=0.0):
        """Steigleiter an einer Wand: Fuß (x, z) auf der Wand, Außenrichtung (nx, nz); Korb ab 3 m.
        einzug: um so viel Meter rückt die Leiter bis y1 nach innen (kegelige Kamine: r_unten − r_oben), sonst steht sie oben frei."""
        if s.lod < 2: return
        n = norm([nx, 0, nz]); q = np.cross([0, 1, 0], n)
        p0 = np.array([x, 0, z]) + n * .2
        P = lambda yy, d=0.0: p0 + n * d - n * einzug * (yy - y0) / max(1e-6, y1 - y0) + np.array([0, yy, 0])
        for sgn in (-1, 1):
            s.stab(P(y0) + q * sgn * .23, P(y1) + q * sgn * .23, .06, tint=tint)
        for yy in np.arange(y0 + .3, y1, .3):
            s.stab(P(yy) - q * .23, P(yy) + q * .23, .035, tint=tint)
        if korb:
            bogen = [n * .45 + .4 * (math.cos(t) * q + math.sin(t) * n) for t in np.linspace(0, np.pi, 7)]
            for yy in np.arange(y0 + 3, y1, 1.2):
                for a_, b_ in zip(bogen[:-1], bogen[1:]): s.stab(P(yy) + a_, P(yy) + b_, .04, tint=tint)
            for k in (1, 3, 5):
                s.stab(P(y0 + 3) + bogen[k], P(y1) + bogen[k], .035, tint=tint)

    def fachwerk_stuetze(s, fuss, achse, quer, breite, y_kopf, name='Rohrbrücke', tint=(.85, .8, .76)):
        """Portalstütze aus Profilen: zwei Beine, Riegel oben und alle 5 m, Kreuzverbände. fuss = (x, z) Mitte, quer = Richtung der Breite."""
        q = norm([quer[0], 0, quer[1]]); g = boden(*fuss) - .3
        for sgn in (-1, 1):
            p = np.array([fuss[0], 0, fuss[1]]) + q * sgn * breite / 2
            s.balken([p[0], g, p[2]], [p[0], y_kopf, p[2]], .42, .42, tint=tint, name=name)
            if s.lod >= 1: s.kasten([p[0], g + .35, p[2]], q, [0, 1, 0], np.cross(q, [0, 1, 0]), .7, .35, .7, 'beton', (1, 1, 1), name=name)
        l = np.array([fuss[0], 0, fuss[1]]) - q * breite / 2; r = np.array([fuss[0], 0, fuss[1]]) + q * breite / 2
        s.balken([l[0], y_kopf - .25, l[2]], [r[0], y_kopf - .25, r[2]], .5, .5, tint=tint, name=name)
        if s.lod >= 1:
            ys = list(np.arange(g + 5, y_kopf - 2.5, 5.0)) + [y_kopf - .5]
            for y_ in ys[:-1]: s.balken([l[0], y_, l[2]], [r[0], y_, r[2]], .25, .25, tint=tint, name=name)
            for ya, yb in zip([g + .5] + ys[:-1], ys):
                s.balken([l[0], ya, l[2]], [r[0], yb, r[2]], .16, .16, tint=tint, koll=s.lod == 2, name=name)
                if s.lod == 2: s.balken([r[0], ya, r[2]], [l[0], yb, l[2]], .16, .16, tint=tint, name=name)

def huelle(pk):
    """Konvexe Hülle (x, z), gegen den Uhrzeigersinn."""
    pk = sorted(set((round(float(x), 4), round(float(z), 4)) for x, z in pk))
    if len(pk) < 3: return pk
    kr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    un, ob = [], []
    for p in pk:
        while len(un) >= 2 and kr(un[-2], un[-1], p) <= 0: un.pop()
        un.append(p)
    for p in reversed(pk):
        while len(ob) >= 2 and kr(ob[-2], ob[-1], p) <= 0: ob.pop()
        ob.append(p)
    return un[:-1] + ob[:-1]

def rechteck(mitte, u, hu, hw):
    u = norm([u[0], u[1]]); w = np.array([-u[1], u[0]]); m = np.asarray(mitte, float)
    return [tuple(m + su * hu * u + sw * hw * w) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

def kreis_umriss(x, z, r, n=24): return [(x + r * math.cos(t), z + r * math.sin(t)) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]

# ------------------------------------------------------------------------------------------------ Farben (Tönung je Bauteil, mit der Bildfarbe multipliziert)
ROST, DUNKEL, HELL, GRAU = (1.0, .96, .94), (.58, .55, .54), (1.1, .98, .88), (.78, .76, .74)

# ================================================================================================ Hochofen 5
A5 = np.array([-1.41, -11.41]); W5 = math.radians(30.5); U5 = np.array([math.cos(W5), math.sin(W5)]); V5 = np.array([-U5[1], U5[0]])
def p5(u, w): return A5 + u * U5 + w * V5
BUEHNEN5 = [(19.5, 8.5), (23.5, 8.5), (35.5, 7.5), (43.0, 7.5), (47.5, 8.5), (52.5, 6.5)]    # (Höhe, halbe Seite) der Bühnen im Gerüst; Spitzen im Höhenhistogramm
OBEN5 = 56.40                                                                                  # Aussichtsplattform, Median der Laserpunkte 56,12…56,40
STAPEL5 = (-2.74, -15.65, 1.91, 59.8)                                                           # senkrechtes Gichtgasrohr durch die Plattform (Kreis r 1,91)
STAUB5 = (-19.6, -40.6)                                                                          # Staubsack (Kreise 4,4…5,1 m bei y 4…10)
FALL_A = np.array([-16.2, 22.0, -37.4]); FALL_D = norm([0.489, 0.681, 0.545])                   # Fallrohr: Gerade aus RANSAC (300 Punkte, 43°)

def hochofen5(B):
    g = 0.3
    # Ofen: Gestell und Rast (Gießbühne bei 8,5), Schacht verjüngt, Gichtkegel, Gichtverschluss
    ax, az = A5
    B.zyl(ax, az, g, 8.5, 5.6, 5.6, 40, 'beton', GRAU, oben=False, name='Hochofen 5')
    B.zyl(ax, az, 8.5, 15.0, 5.0, 5.5, 40, 'stahl', DUNKEL, oben=False, name='Hochofen 5')
    B.zyl(ax, az, 15.0, 19.0, 5.5, 5.7, 40, 'stahl', DUNKEL, oben=False, name='Hochofen 5')
    B.zyl(ax, az, 19.0, 40.0, 5.7, 4.1, 40, 'stahl', ROST, oben=False, name='Hochofen 5')
    B.zyl(ax, az, 40.0, 43.5, 4.1, 2.6, 32, 'stahl', ROST, oben=False, name='Hochofen 5')
    B.zyl(ax, az, 43.5, 47.5, 2.6, 2.6, 24, 'stahl', DUNKEL, oben=True, name='Hochofen 5')
    if B.lod >= 1:
        # Kühlkästen-Bänder und Windring (Heißwind ringsum) mit Blasformen
        for y in np.arange(21, 40, 3.0):
            r = 5.7 - (y - 19) * (1.6 / 21); B.zyl(ax, az, y, y + .25, r + .08, r + .06, 40, 'stahl', DUNKEL, oben=False, koll=False)
        th = np.linspace(0, 2 * np.pi, (24, 12)[2 - B.lod] + 1); RW = 7.6; yW = 16.8
        for t0, t1 in zip(th[:-1], th[1:]):
            B.rohr([ax + RW * math.cos(t0), yW, az + RW * math.sin(t0)], [ax + RW * math.cos(t1), yW, az + RW * math.sin(t1)], .75, 14, 'stahl', ROST, (False, False), name='Windring')
        for t in np.linspace(0, 2 * np.pi, 12, endpoint=False):
            a = [ax + RW * math.cos(t), yW - .5, az + RW * math.sin(t)]; b = [ax + 5.9 * math.cos(t), 11.0, az + 5.9 * math.sin(t)]
            B.rohr(a, b, .22, 10, 'stahl', DUNKEL, (False, True), koll=B.lod == 2, name='Blasform')
    # Gerüst: vier Eckstützen (Kasten 0,9 m) bis zur Plattform, Riegel je Bühne, Kreuzverbände in den Feldern
    S = 7.6
    ecken = [p5(su * S, sw * S) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for e in ecken:
        B.balken([e[0], g, e[1]], [e[0], 52.5, e[1]], .9, .9, tint=ROST, name='Hochofen 5')
        if B.lod >= 1: B.kasten([e[0], g + .6, e[1]], [U5[0], 0, U5[1]], [0, 1, 0], [V5[0], 0, V5[1]], .9, .6, .9, 'beton', GRAU, name='Hochofen 5')
    ebenen = [8.5] + [h for h, _ in BUEHNEN5]
    for i in range(4):
        a, b = ecken[i], ecken[(i + 1) % 4]
        for y in ebenen:
            B.balken([a[0], y - .35, a[1]], [b[0], y - .35, b[1]], .45, .7, tint=ROST, name='Hochofen 5')
        if B.lod >= 1:
            for ya, yb in zip(ebenen[:-1], ebenen[1:]):
                if yb - ya < 3: continue
                B.balken([a[0], ya, a[1]], [b[0], yb - .7, b[1]], .28, .28, tint=DUNKEL, name='Hochofen 5')
                if B.lod == 2: B.balken([b[0], ya, b[1]], [a[0], yb - .7, a[1]], .28, .28, tint=DUNKEL, name='Hochofen 5')
    # Bühnen rund um den Ofen: Rahmen aus vier Platten mit Loch für den Ofen (Ofenradius in der Höhe + 0,5 m)
    def rad(y): return 5.7 if y < 19 else (5.7 - (y - 19) * 1.6 / 21 if y < 40 else (4.1 - (y - 40) * 1.5 / 3.5 if y < 43.5 else 2.6))
    for (y, h) in BUEHNEN5:
        if y == 47.5: continue
        ri = rad(y) + .5; brt = (h - ri) / 2
        if brt < .4: continue
        for su, sw, hu_, hw_ in ((0, -1, h, brt), (0, 1, h, brt), (-1, 0, brt, ri), (1, 0, brt, ri)):
            m = p5(su * (ri + brt), sw * (ri + brt))
            B.platte(m, U5, hu_, hw_, y, .22, name='Bühne', land_name=None, landbar=False)
        B.gelaender([p5(su * h, sw * h) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))], y, zu=True)
    # Gichtbühne 47,5 als großer Boden (landbar), Aussichtsplattform 56,40 (gemessen 10,28 × 11,1 m, 30,5°)
    B.platte(p5(0, 0), U5, 8.5, 8.5, 47.5, .3, name='Gichtbühne', land_name=None, landbar=False)
    B.platte(p5(0, 0), U5, 5.14, 5.55, OBEN5, .35, tint=(.85, .8, .76), name='Aussichtsplattform', land_name='Aussichtsplattform Hochofen 5')
    for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        e = p5(su * 4.8, sw * 5.2); B.balken([e[0], 52.2, e[1]], [e[0], OBEN5 - .35, e[1]], .6, .6, tint=ROST, name='Hochofen 5')
        if B.lod >= 1:
            f = p5(su * 4.8, -sw * 5.2) if su > 0 else p5(-su * 4.8, sw * 5.2)
            B.balken([e[0], 52.6, e[1]], [f[0], OBEN5 - .6, f[1]], .22, .22, tint=DUNKEL, name='Hochofen 5')
    B.gelaender(rechteck(p5(0, 0), U5, 5.14, 5.55), OBEN5, zu=True)
    B.gelaender(rechteck(p5(0, 0), U5, 8.5, 8.5), 47.5, zu=True)
    # Treppe (Wendel als Zickzack) an der Westecke vom Boden bis zur Plattform: Läufe zwischen den Bühnen
    if B.lod >= 1:
        tr = p5(-S - 1.6, -S + 2.0); ebenen_t = [g] + [8.5] + [h for h, _ in BUEHNEN5] + [OBEN5]
        for i, (ya, yb) in enumerate(zip(ebenen_t[:-1], ebenen_t[1:])):
            sgn = 1 if i % 2 == 0 else -1
            a = tr + V5 * (-2.4 * sgn); b = tr + V5 * (2.4 * sgn)
            B.balken([a[0], ya, a[1]], [b[0], yb, b[1]], 1.0, .25, tint=DUNKEL, name='Treppe')
            B.platte(tr + V5 * 3.2 * sgn, U5, .6, .6, yb, .15, tint=DUNKEL, name='Treppe', landbar=False)
            if B.lod == 2:
                for sw in (-.5, .5):
                    a2 = a + U5 * sw; b2 = b + U5 * sw
                    B.stab([a2[0], ya + 1.0, a2[1]], [b2[0], yb + 1.0, b2[1]], .05)
        B.balken([tr[0] - U5[0] * .7, g, tr[1] - U5[1] * .7], [tr[0] - U5[0] * .7, OBEN5, tr[1] - U5[1] * .7], .25, .25, tint=DUNKEL, name='Treppe')
    # Gichtgas: senkrechtes Sammelrohr durch die Plattform (gemessen), zwei Steigrohre vom Gichtkegel, Hosenrohr ins Fallrohr
    sx, sz, sr, sy = STAPEL5
    B.zyl(sx, sz, 43.0, sy - .6, sr, sr, 28, 'stahl', ROST, oben=False, name='Gichtgasrohr')
    B.kuppel(sx, sz, sy - .6, sr, .6, 28, 'stahl', DUNKEL, name='Gichtgasrohr')
    if B.lod >= 1:
        for y in (46.0, 50.5, 54.5):
            B.zyl(sx, sz, y, y + .2, sr + .12, sr + .12, 28, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
    for su in (-1, 1):
        f = A5 + U5 * su * 2.3
        B.rohr([f[0], 42.5, f[1]], [f[0], 52.5, f[1]], .85, 18, 'stahl', ROST, (False, False), name='Steigrohr', flansch=3.0)
        B.rohr([f[0], 52.5, f[1]], [sx, 53.5, sz], .85, 18, 'stahl', ROST, (False, False), name='Steigrohr')
        if B.lod >= 1: B.kuppel(f[0], f[1], 52.5, .86, .86, 16, 'stahl', ROST, koll=False)
    t_oben = (52.0 - FALL_A[1]) / FALL_D[1]; F_oben = FALL_A + FALL_D * t_oben
    B.rohr([sx, 52.0, sz], F_oben, 1.35, 22, 'stahl', ROST, (False, False), name='Hosenrohr')
    B.rohr(FALL_A, F_oben, 1.6, 24, 'stahl', ROST, (False, True), name='Fallrohr', flansch=6.0)
    if B.lod >= 1: B.kuppel(F_oben[0], F_oben[2], F_oben[1] - 1.6, 1.62, 1.62, 22, 'stahl', ROST, koll=False)
    # Staubsack: Beine, Trichter, Mantel, Haube, Einlauf des Fallrohrs
    bx, bz = STAUB5; gb = boden(bx, bz)
    for t in np.linspace(0, 2 * np.pi, 6, endpoint=False):
        B.balken([bx + 3.6 * math.cos(t), gb, bz + 3.6 * math.sin(t)], [bx + 3.6 * math.cos(t), 12.5, bz + 3.6 * math.sin(t)], .55, .55, tint=DUNKEL, name='Staubsack')
    B.zyl(bx, bz, 7.5, 12.0, 1.0, 4.6, 32, 'stahl', DUNKEL, oben=False, unten=True, name='Staubsack')
    B.zyl(bx, bz, 12.0, 21.5, 4.6, 4.6, 36, 'stahl', ROST, oben=False, name='Staubsack')
    B.zyl(bx, bz, 21.5, 25.5, 4.6, 1.7, 32, 'stahl', ROST, oben=True, name='Staubsack')
    if B.lod >= 1:
        for y in (12.0, 16.8, 21.5): B.zyl(bx, bz, y - .12, y + .12, 4.72, 4.72, 36, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
        B.platte((bx, bz), U5, 5.6, 5.6, 12.0, .2, name='Staubsack', landbar=False)
        B.gelaender(rechteck((bx, bz), U5, 5.6, 5.6), 12.0, zu=True)
        B.leiter(bx + 4.6 * math.cos(2.2), bz + 4.6 * math.sin(2.2), math.cos(2.2), math.sin(2.2), 12.0, 21.5)
    # Grundriss zum Ausschneiden aus dem Fotonetz: Gerüst (ganze Höhe), Staubsack, Fallrohr-Band
    if B.lod == 2:
        SCHNITT.append({'name': 'hochofen5_geruest', 'umriss': rechteck(A5, U5, S + 3.2, S + 1.2), 'y0': 1.2, 'y1': 62})
        SCHNITT.append({'name': 'hochofen5_oben', 'umriss': rechteck(A5, U5, 9.5, 9.5), 'y0': 26, 'y1': 62})
        SCHNITT.append({'name': 'staubsack5', 'umriss': kreis_umriss(bx, bz, 6.2, 16), 'y0': 1.2, 'y1': 33})
        fa, fb = np.array([FALL_A[0], FALL_A[2]]), np.array([F_oben[0], F_oben[2]]); fu = norm(fb - fa)
        SCHNITT.append({'name': 'fallrohr5', 'umriss': rechteck((fa + fb) / 2, fu, np.linalg.norm(fb - fa) / 2 + 1, 2.6), 'y0': 18, 'y1': 58})

# ================================================================================================ Hochofen 1 und 2
# Bauart wie Hochofen 5 (gleiche Hütte, gleiche Achsrichtung 30° wie alle Winderhitzerreihen); aus dem Laser (messen_ho2.py): Ofenachse
# (Kreis bei 46–50 m), Höhe der oberen Plattform, Bühnenhöhen (Spitzen im Höhenhistogramm), die Rohre über der Plattform.
# Gerüst und Ofenmantel sind im Laser kaum getroffen (verkleidet): halbe Gerüstseite 7,0 m, Ofenprofil von Hochofen 5 mit der Höhe gestreckt.
def hochofen12(B, liste):
    for H in liste:
        nr = H['nr']; name = f'Hochofen {nr}'; A = np.array(H['achse']); W = math.radians(30.5)
        U = np.array([math.cos(W), math.sin(W)]); V = np.array([-U[1], U[0]])
        def pp(u, w, A=A, U=U, V=V): return A + u * U + w * V
        OBEN = H['oben']; k = OBEN / OBEN5; g = 0.3; S = 7.0; ax, az = A
        def rad(y):   # Ofenradius in der Höhe (Profil Hochofen 5, gestreckt)
            y = y / k; return 5.7 if y < 19 else (5.7 - (y - 19) * 1.6 / 21 if y < 40 else (4.1 - (y - 40) * 1.5 / 3.5 if y < 43.5 else 2.6))
        B.zyl(ax, az, g, 8.5 * k, 5.6, 5.6, 40, 'beton', GRAU, oben=False, name=name)
        B.zyl(ax, az, 8.5 * k, 15.0 * k, 5.0, 5.5, 40, 'stahl', DUNKEL, oben=False, name=name)
        B.zyl(ax, az, 15.0 * k, 19.0 * k, 5.5, 5.7, 40, 'stahl', DUNKEL, oben=False, name=name)
        B.zyl(ax, az, 19.0 * k, 40.0 * k, 5.7, 4.1, 40, 'stahl', ROST, oben=False, name=name)
        B.zyl(ax, az, 40.0 * k, 43.5 * k, 4.1, 2.6, 32, 'stahl', ROST, oben=False, name=name)
        B.zyl(ax, az, 43.5 * k, 47.5 * k, 2.6, 2.6, 24, 'stahl', DUNKEL, oben=True, name=name)
        if B.lod >= 1:
            for y in np.arange(21 * k, 40 * k, 3.0):
                r = rad(y); B.zyl(ax, az, y, y + .25, r + .08, r + .06, 40, 'stahl', DUNKEL, oben=False, koll=False)
            th = np.linspace(0, 2 * np.pi, (24, 12)[2 - B.lod] + 1); RW = 7.6; yW = 16.8 * k
            for t0, t1 in zip(th[:-1], th[1:]):
                B.rohr([ax + RW * math.cos(t0), yW, az + RW * math.sin(t0)], [ax + RW * math.cos(t1), yW, az + RW * math.sin(t1)], .75, 14, 'stahl', ROST, (False, False), name='Windring')
        # Bühnen: gemessene Höhen; die nächste an 47,5·k ist die Gichtbühne (voller Boden), die oberste unter der Plattform trägt die Pfosten
        bue = [y for y in H['buehnen'] if 12 < y < OBEN - 1.5]
        gicht = min(bue, key=lambda y: abs(y - 47.5 * k)) if bue else 47.5 * k
        top = max(bue) if bue else OBEN - 4
        ecken = [pp(su * S, sw * S) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for e in ecken:
            B.balken([e[0], g, e[1]], [e[0], top, e[1]], .9, .9, tint=ROST, name=name)
            if B.lod >= 1: B.kasten([e[0], g + .6, e[1]], [U[0], 0, U[1]], [0, 1, 0], [V[0], 0, V[1]], .9, .6, .9, 'beton', GRAU, name=name)
        ebenen = [8.5 * k] + bue
        for i in range(4):
            a_, b_ = ecken[i], ecken[(i + 1) % 4]
            for y in ebenen: B.balken([a_[0], y - .35, a_[1]], [b_[0], y - .35, b_[1]], .45, .7, tint=ROST, name=name)
            if B.lod >= 1:
                for ya, yb in zip(ebenen[:-1], ebenen[1:]):
                    if yb - ya < 3: continue
                    B.balken([a_[0], ya, a_[1]], [b_[0], yb - .7, b_[1]], .28, .28, tint=DUNKEL, name=name)
                    if B.lod == 2: B.balken([b_[0], ya, b_[1]], [a_[0], yb - .7, a_[1]], .28, .28, tint=DUNKEL, name=name)
        for y in bue:
            if y == gicht: continue
            h = S + .9 if y < 40 * k else S - .1; ri = rad(y) + .5; brt = (h - ri) / 2
            if brt < .4: continue
            for su, sw, hu_, hw_ in ((0, -1, h, brt), (0, 1, h, brt), (-1, 0, brt, ri), (1, 0, brt, ri)):
                B.platte(pp(su * (ri + brt), sw * (ri + brt)), U, hu_, hw_, y, .22, name='Bühne', land_name=None, landbar=False)
            B.gelaender([pp(su * h, sw * h) for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))], y, zu=True)
        B.platte(pp(0, 0), U, S + .9, S + .9, gicht, .3, name='Gichtbühne', land_name=None, landbar=False)
        B.gelaender(rechteck(pp(0, 0), U, S + .9, S + .9), gicht, zu=True)
        # obere Plattform (gemessene Höhe), vier Pfosten von der obersten Bühne
        B.platte(pp(0, 0), U, 5.14, 5.55, OBEN, .35, tint=(.85, .8, .76), name='Plattform', land_name=f'Plattform Hochofen {nr}')
        for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            e = pp(su * 4.8, sw * 5.2); B.balken([e[0], top - .3, e[1]], [e[0], OBEN - .35, e[1]], .6, .6, tint=ROST, name=name)
        B.gelaender(rechteck(pp(0, 0), U, 5.14, 5.55), OBEN, zu=True)
        if B.lod >= 1:   # Treppe an der Westecke
            tr = pp(-S - 1.6, -S + 2.0); ebenen_t = [g, 8.5 * k] + bue + [OBEN]
            for i, (ya, yb) in enumerate(zip(ebenen_t[:-1], ebenen_t[1:])):
                sgn = 1 if i % 2 == 0 else -1; a_ = tr + V * (-2.4 * sgn); b_ = tr + V * (2.4 * sgn)
                B.balken([a_[0], ya, a_[1]], [b_[0], yb, b_[1]], 1.0, .25, tint=DUNKEL, name='Treppe')
                B.platte(tr + V * 3.2 * sgn, U, .6, .6, yb, .15, tint=DUNKEL, name='Treppe', landbar=False)
            B.balken([tr[0] - U[0] * .7, g, tr[1] - U[1] * .7], [tr[0] - U[0] * .7, OBEN, tr[1] - U[1] * .7], .25, .25, tint=DUNKEL, name='Treppe')
        # Gichtgas: gemessene Rohre über der Plattform (Kreise 61–64 m) vom Gichtkegel an, sonst zwei Steigrohre bis 3 m über die Plattform
        rohre = H.get('rohre') or [{'x': float(pp(su * 2.3, 0)[0]), 'z': float(pp(su * 2.3, 0)[1]), 'r': .85, 'oben': OBEN + 3.0} for su in (-1, 1)]
        for r_ in rohre:
            rr = min(max(r_['r'], .8), 1.4)
            B.zyl(r_['x'], r_['z'], 43.0 * k, r_['oben'] - .6, rr, rr, 22, 'stahl', ROST, oben=False, name='Gichtgasrohr')
            B.kuppel(r_['x'], r_['z'], r_['oben'] - .6, rr, .6, 22, 'stahl', DUNKEL, name='Gichtgasrohr')
            if B.lod >= 1:
                for y in (gicht + 1.5, OBEN - 2.5): B.zyl(r_['x'], r_['z'], y, y + .2, rr + .12, rr + .12, 22, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
        if B.lod == 2:
            SCHNITT.append({'name': f'hochofen{nr}_geruest', 'umriss': rechteck(A, U, S + 3.2, S + 1.2), 'y0': 1.2, 'y1': 66})
            SCHNITT.append({'name': f'hochofen{nr}_oben', 'umriss': rechteck(A, U, 9.5, 9.5), 'y0': 26, 'y1': 66})

HO12 = []
if MESS_HO12:
    for nr, key in ((2, 'ho2'), (1, 'ho1')):
        e = MESS_HO12.get(key)
        if not e: continue
        o = e['ofen'][0] if e.get('ofen') else {'x': e['geruest']['mitte'][0], 'z': e['geruest']['mitte'][1]}
        HO12.append({'nr': nr, 'achse': [o['x'], o['z']], 'oben': e['plattform']['y'], 'buehnen': e['buehnen'], 'rohre': e.get('rohre_oben') or []})

# ================================================================================================ Winderhitzer (Cowper) an Hochofen 5
COWPER5 = [(28.9, -19.9), (36.8, -15.6), (44.5, -11.0)]; R_COW = 4.1; Y_HAUBE = 43.6      # erste Messung (Ringe 40–46 m), ersetzt durch die Kugeln unten
if MESS_COWPER and MESS_COWPER.get('ho5'):
    # Haubenkugeln (messen_cowper.py): Radius 4,81–5,18 schließt die Ringbühne am Ansatz ein → Mantel 4,6; Haubenansatz = Scheitel − Radius
    COWPER5 = [(e['x'], e['z']) for e in MESS_COWPER['ho5']]; R_COW = 4.6; Y_HAUBE = round(float(np.median([e['scheitel'] for e in MESS_COWPER['ho5']])) - R_COW, 2)

def winderhitzer5(B):
    u = norm(np.array(COWPER5[-1]) - np.array(COWPER5[0])); w = np.array([-u[1], u[0]])
    for i, (x, z) in enumerate(COWPER5):
        g = boden(x, z) - .3
        B.zyl(x, z, g, 2.2, R_COW + .35, R_COW + .35, 40, 'beton', GRAU, oben=True, name='Winderhitzer')
        B.zyl(x, z, 2.2, Y_HAUBE, R_COW, R_COW, 40, 'stahl', ROST if i != 1 else HELL, oben=False, name='Winderhitzer')
        B.kuppel(x, z, Y_HAUBE, R_COW, R_COW, 40, 'stahl', ROST, name='Winderhitzer')
        B.zyl(x, z, Y_HAUBE + R_COW - .15, Y_HAUBE + R_COW + .55, .55, .55, 14, 'stahl', DUNKEL, oben=True, name='Winderhitzer')
        if B.lod >= 1:
            for y in np.arange(5.0, Y_HAUBE, 4.6):     # Blechschüsse / Versteifungsringe
                B.zyl(x, z, y, y + .18, R_COW + .06, R_COW + .06, 40, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
            # Ringbühnen bei 24,6 und am Haubenansatz
            for y in (24.6 + .06 * (i % 2), Y_HAUBE + .06 * (i % 2)):     # Nachbarbühnen überlappen: leicht versetzt gegen Flimmern
                B.ring(x, z, y, R_COW, R_COW + 1.3, B.seg(40), 'stahl', (.8, .76, .72)); B.ring(x, z, y - .2, R_COW, R_COW + 1.3, B.seg(40), 'stahl', (.6, .56, .52), ny=-1)
                B.zyl(x, z, y - .2, y, R_COW + 1.3, R_COW + 1.3, 40, 'stahl', (.6, .56, .52), oben=False, koll=False)
                if B.lod == 2:
                    th = np.linspace(0, 2 * np.pi, 25); B.gelaender([(x + (R_COW + 1.25) * math.cos(t), z + (R_COW + 1.25) * math.sin(t)) for t in th], y)
                    B.prisma(kreis_umriss(x, z, R_COW + 1.3, 20), y - .2, y, 'Bühne')
            B.leiter(x + R_COW * w[0], z + R_COW * w[1], w[0], w[1], 2.2, Y_HAUBE)
        # Heißwindstutzen zum Sammelrohr (Seite zum Ofen)
        hs = np.array([x, z]) - w * (R_COW + .2)
        B.rohr([x - w[0] * (R_COW - .3), 9.0, z - w[1] * (R_COW - .3)], [x - w[0] * (R_COW + 3.2), 9.0, z - w[1] * (R_COW + 3.2)], .75, 16, 'stahl', DUNKEL, (False, False), name='Heißwindleitung')
    # Heißwindleitung entlang der Reihe zum Ofen, auf Stützen
    a = np.array(COWPER5[-1]) - w * (R_COW + 3.2) + u * 3; b = np.array(COWPER5[0]) - w * (R_COW + 3.2) - u * 4
    B.rohr([a[0], 9.0, a[1]], [b[0], 9.0, b[1]], .95, 22, 'stahl', ROST, (True, False), name='Heißwindleitung', flansch=6.0)
    ofen = A5 + 7.6 * norm(b - A5)
    B.rohr([b[0], 9.0, b[1]], [b[0], 16.8, b[1]], .95, 22, 'stahl', ROST, (False, False), name='Heißwindleitung')
    B.rohr([b[0], 16.8, b[1]], [ofen[0], 16.8, ofen[1]], .95, 22, 'stahl', ROST, (False, False), name='Heißwindleitung', flansch=5.0)
    if B.lod >= 1: B.kuppel(b[0], b[1], 16.8 - .96, .97, .97, 16, 'stahl', ROST, koll=False)
    for t in np.linspace(0, 1, 5):
        p = a + (b - a) * t; B.balken([p[0], boden(*p) - .3, p[1]], [p[0], 8.05, p[1]], .5, .5, tint=DUNKEL, name='Heißwindleitung')
    # Verbindungssteg auf Haubenhöhe zwischen den Erhitzern
    for (x0, z0), (x1, z1) in zip(COWPER5[:-1], COWPER5[1:]):
        m = (np.array([x0, z0]) + np.array([x1, z1])) / 2 + w * (R_COW - .3)
        B.platte(m, u, 2.6, .6, Y_HAUBE, .18, tint=(.7, .66, .62), name='Steg', landbar=False)
    if B.lod == 2:
        for x, z in COWPER5: SCHNITT.append({'name': 'winderhitzer5', 'umriss': kreis_umriss(x, z, R_COW + 1.6, 20), 'y0': 1.2, 'y1': 52})
        c0, c1 = np.array(COWPER5[0]), np.array(COWPER5[-1])
        SCHNITT.append({'name': 'winderhitzer5', 'umriss': rechteck((c0 + c1) / 2, u, np.linalg.norm(c1 - c0) / 2 + R_COW + 1.2, R_COW + 1.2), 'y0': 1.2, 'y1': 52})
        SCHNITT.append({'name': 'heisswind5', 'umriss': rechteck((a + b) / 2, u, np.linalg.norm(b - a) / 2 + 1, 1.6), 'y0': 7.5, 'y1': 10.5})

# ================================================================================================ Winderhitzer nördlich (zwei Dreierreihen bei Hochofen 1 und 2), Maße aus messen_cowper.py
R_NORD = 3.55     # Mantel: Median der Profile 14–24 m 3,44–3.66, Kreisanpassung 24–33 m 3,63–3,75 (dort mit Bühnen)

def winderhitzer_nord(B, reihen):
    for reihe in reihen:
        P = [np.array([e['x'], e['z']]) for e in reihe]; u = norm(P[-1] - P[0]); w = np.array([-u[1], u[0]])
        for i, e in enumerate(reihe):
            x, z, top = e['x'], e['z'], e['oben']; yh = top - R_NORD; g = boden(x, z) - .3; d = .06 * (i % 2)     # Nachbarbühnen leicht versetzt (kein Flimmern)
            B.zyl(x, z, g, 1.8, R_NORD + .3, R_NORD + .3, 40, 'beton', GRAU, oben=True, name='Winderhitzer')
            B.zyl(x, z, 1.8, yh, R_NORD, R_NORD, 40, 'stahl', (ROST, HELL, (.92, .86, .82))[i % 3], oben=False, name='Winderhitzer')
            B.kuppel(x, z, yh, R_NORD, R_NORD, 40, 'stahl', ROST, name='Winderhitzer')
            B.zyl(x, z, top - .12, top + .45, .45, .45, 12, 'stahl', DUNKEL, oben=True, name='Winderhitzer')
            if B.lod >= 1:
                for y in np.arange(4.4, yh, 4.6): B.zyl(x, z, y, y + .16, R_NORD + .05, R_NORD + .05, 40, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
                for y in (13.0 + d, 31.0 + d):
                    B.ring(x, z, y, R_NORD, R_NORD + .95, B.seg(40), 'stahl', (.8, .76, .72)); B.ring(x, z, y - .18, R_NORD, R_NORD + .95, B.seg(40), 'stahl', (.6, .56, .52), ny=-1)
                    B.zyl(x, z, y - .18, y, R_NORD + .95, R_NORD + .95, 40, 'stahl', (.6, .56, .52), oben=False, koll=False)
                    B.prisma(kreis_umriss(x, z, R_NORD + .95, 20), y - .18, y, 'Bühne')
                    if B.lod == 2:
                        th = np.linspace(0, 2 * np.pi, 25); B.gelaender([(x + (R_NORD + .9) * math.cos(t), z + (R_NORD + .9) * math.sin(t)) for t in th], y)
                B.leiter(x + R_NORD * w[0], z + R_NORD * w[1], w[0], w[1], 1.8, yh)
                # Heißwindstutzen und Brennschacht-Anschluss (Seite −w), kurz
                B.rohr([x - w[0] * (R_NORD - .3), 8.0, z - w[1] * (R_NORD - .3)], [x - w[0] * (R_NORD + 2.0), 8.0, z - w[1] * (R_NORD + 2.0)], .6, 14, 'stahl', DUNKEL, (False, True), name='Heißwindleitung')
            if B.lod == 2: SCHNITT.append({'name': 'winderhitzer_nord', 'umriss': kreis_umriss(x, z, R_NORD + 1.5, 20), 'y0': 1.2, 'y1': top + 2.5})
        if B.lod == 2:   # Hülle der ganzen Reihe: zwischen den Erhitzern hängen sonst Fotonetz-Fahnen
            SCHNITT.append({'name': 'winderhitzer_nord', 'umriss': rechteck((P[0] + P[-1]) / 2, u, np.linalg.norm(P[-1] - P[0]) / 2 + R_NORD + 1.2, R_NORD + 1.2), 'y0': 1.2, 'y1': max(e['oben'] for e in reihe) + 2.5})
        if B.lod >= 1:   # Stege zwischen den Hauben
            for a_, b_ in zip(P[:-1], P[1:]):
                m = (a_ + b_) / 2 + w * (R_NORD - .6); B.platte(m, u, 1.6, .5, 31.0, .16, tint=(.7, .66, .62), name='Steg', landbar=False)

# ================================================================================================ Kamine
def kamin(B, k):
    x, z, y0, y1, r0, r1 = k['x'], k['z'], k['boden_y'] - .5, k['spitze_y'], k['r_unten'], k['r_oben']
    r_at = lambda y: r0 + (r1 - r0) * (y - y0) / (y1 - y0)
    B.zyl(x, z, y0, y0 + 3.2, r0 + .45, r0 + .45, 40, 'beton', GRAU, oben=True, name='Kamin')           # Sockel
    # Schaft in Abschnitten (Rußverlauf in den Eckpunktfarben), Kopf mit Auskragung, Kopfband
    B.zyl(x, z, y0 + 3.2, y1 - 1.6, r_at(y0 + 3.2), r_at(y1 - 1.6), 40, 'ziegel', (1, 1, 1), oben=False, name='Kamin')
    B.zyl(x, z, y1 - 1.6, y1, r_at(y1 - 1.6) + .18, r_at(y1) + .18, 40, 'ziegel', (.8, .78, .76), oben=False, name='Kamin')
    ri = r_at(y1) - .45
    B.ring(x, z, y1, ri, r_at(y1) + .18, B.seg(40), 'ziegel', (.35, .33, .32))
    if B.lod >= 1:
        B.zyl(x, z, y1 - 6, y1, ri, ri, 32, 'ziegel', (.12, .11, .11), oben=False, innen=True, koll=False)
        B.scheibe(x, z, y1 - 6, ri, B.seg(32), 'ziegel', (.05, .05, .05))
        for y in np.arange(y0 + 8, y1 - 3, 6.0):     # Stahlbänder
            B.zyl(x, z, y, y + .12, r_at(y) + .035, r_at(y + .12) + .035, 40, 'stahl', (.42, .38, .36), oben=True, unten=True, koll=False)
        B.zyl(x, z, y1 - 2.2, y1 - 1.9, r_at(y1 - 2.2) + .25, r_at(y1 - 1.9) + .25, 40, 'stahl', (.42, .38, .36), oben=True, unten=True, koll=False)
    # Steigleiter (Westseite) mit Rückenschutz
    t = math.radians(200); B.leiter(x + r_at(y0 + 3.2) * math.cos(t), z + r_at(y0 + 3.2) * math.sin(t), math.cos(t), math.sin(t), y0 + 3.2, y1 - 1.0, einzug=r_at(y0 + 3.2) - r_at(y1 - 1.0))
    if B.lod == 2: SCHNITT.append({'name': k['name'], 'umriss': kreis_umriss(x, z, r0 + 1.4, 20), 'y0': 1.0, 'y1': 90})

# ================================================================================================ Gasometer
def gasometer(B, G):
    x, z, r = G['x'], G['z'], G['r']; g = G['boden_y'] - .4
    prof = G['dachprofil_r_y_n']; y_mitte = max(p[1] for p in prof if p[0] < 8)
    Rk = 17.5 ** 2 / (2 * (y_mitte - 21.21)); y_rand = y_mitte - r * r / (2 * Rk)           # Kugelkappe des Dachs aus dem Profil (22,43 Mitte, 21,21 bei r 17,5)
    B.zyl(x, z, g, .9, r + .5, r + .5, 64, 'beton', GRAU, oben=True, name='Gasometer')
    B.zyl(x, z, .9, y_rand, r, r, 72, 'stahl', (.7, .68, .68), oben=False, name='Gasometer')
    B.kuppel(x, z, y_rand, r, y_mitte - y_rand, 72, 'stahl', (.7, .64, .6), name='Gasometer')
    # Ständer (senkrechte Rippen) und Ringe
    n = (32, 16, 0)[2 - B.lod]
    for t in np.linspace(0, 2 * np.pi, n, endpoint=False):
        c = np.array([x + (r + .28) * math.cos(t), 0, z + (r + .28) * math.sin(t)]); nn = np.array([math.cos(t), 0, math.sin(t)]); tt = np.array([-math.sin(t), 0, math.cos(t)])
        B.kasten([c[0], (.9 + y_rand + .5) / 2, c[2]], nn, [0, 1, 0], tt, .28, (y_rand + .5 - .9) / 2, .22, 'stahl', DUNKEL, koll=True, name='Gasometer')
    if B.lod >= 1:
        for y in (6.5, 13.5):
            B.zyl(x, z, y, y + .35, r + .1, r + .1, 72, 'stahl', DUNKEL, oben=True, unten=True, koll=False)
        # Umgang oben mit Geländer
        B.ring(x, z, y_rand, r, r + 1.3, B.seg(72), 'stahl', (.75, .7, .66)); B.ring(x, z, y_rand - .25, r, r + 1.3, B.seg(72), 'stahl', (.5, .46, .44), ny=-1)
        B.zyl(x, z, y_rand - .25, y_rand, r + 1.3, r + 1.3, 72, 'stahl', (.5, .46, .44), oben=False, koll=False)
        if B.lod == 2:
            B.gelaender([(x + (r + 1.25) * math.cos(t), z + (r + 1.25) * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 49)], y_rand)
            for t0, t1 in zip(np.linspace(0, 2 * np.pi, 41)[:-1], np.linspace(0, 2 * np.pi, 41)[1:]):
                q = [(x + rr * math.cos(t), z + rr * math.sin(t)) for rr, t in ((r - .05, t0), (r + 1.3, t0), (r + 1.3, t1), (r - .05, t1))]
                B.prisma(q, y_rand - .25, y_rand, 'Gasometer'); B.landen(q, y_rand, 'Umgang Gasometer')
        # Treppe außen (gerade Läufe an der Wand, Westseite)
        for i, y in enumerate(np.arange(.9, y_rand - 1, 4.0)):
            t0 = math.radians(170 + (i % 2) * 8); t1 = math.radians(178 - (i % 2) * 8)
            a = [x + (r + 1.0) * math.cos(t0), y, z + (r + 1.0) * math.sin(t0)]; b = [x + (r + 1.0) * math.cos(t1), min(y + 4.0, y_rand), z + (r + 1.0) * math.sin(t1)]
            B.balken(a, b, .9, .22, tint=DUNKEL, name='Treppe')
        # Dachaufbau (weiße Kuppel im Luftbild, Nordrand)
        B.zyl(x + 1.5, z - r + 4.0, y_rand + .8, y_rand + 1.8, 1.6, 1.6, 24, 'beton', (1.2, 1.2, 1.2), oben=False, name='Gasometer')
        B.kuppel(x + 1.5, z - r + 4.0, y_rand + 1.8, 1.6, 1.4, 24, 'beton', (1.25, 1.25, 1.25), name='Gasometer')
    # Landbar: Mitte des Dachs (Kappe weicht bis r 6 m höchstens 0,15 m ab)
    B.landen(kreis_umriss(x, z, 6.0, 16), y_mitte, 'Dach Gasometer')
    # Schnitt bis r + 6,2 m und y 60: rund um den Mantel stehen im Fotonetz Baumkronen als flache Wände bis y 28,4 (Laser r 25 … 29 m:
    # Klasse 1, fast nur Mehrfachechos), sichtbar vom Start auf dem Dach; die echten Bäume setzt wald_standorte.py.
    if B.lod == 2: SCHNITT.append({'name': 'gasometer', 'umriss': kreis_umriss(x, z, r + 6.2, 40), 'y0': 1.0, 'y1': 60})
    G['dach_mitte_y'] = y_mitte; G['dach_rand_y'] = y_rand

# ================================================================================================ Gichtgasleitungen auf Fachwerkstützen
def rohrbruecke(B, R, rohre, knoten, stuetzen=18.0):
    a = np.array(R['a']); u = np.array(R['richtung']); n = np.array([-u[1], u[0]])
    t0, t1 = knoten[0][0], knoten[-1][0]
    top = lambda t: float(np.interp(t, [k[0] for k in knoten], [k[1] for k in knoten]))
    r_max = max(rr for _, rr, _ in rohre)
    achse = lambda t, rr: top(t) - 2 * r_max + rr                                  # alle Rohre liegen auf Sätteln über dem Riegel bei top − 2·r_max − 0,35
    for (q, rr, tint) in rohre:
        for i, ((ta, _), (tb, _)) in enumerate(zip(knoten[:-1], knoten[1:])):
            pa = a + u * ta + n * q; pb = a + u * tb + n * q
            B.rohr([pa[0], achse(ta, rr), pa[1]], [pb[0], achse(tb, rr), pb[1]], rr, 28 if rr > 1 else 16, 'stahl', tint, (i == 0, i == len(knoten) - 2), name='Gichtgasleitung', flansch=7.5 if rr > .8 else 0)
            if i > 0 and B.lod >= 1:                                                # Stoß an einem Knick: Flanschpaar verdeckt die Fuge
                B.rohr([pa[0] - u[0] * .2, achse(ta, rr), pa[1] - u[1] * .2], [pa[0] + u[0] * .2, achse(ta, rr), pa[1] + u[1] * .2], rr + .12, 28 if rr > 1 else 16, 'stahl', tuple(np.asarray(tint) * .8), (True, True), koll=False, dl=1e9)
    # Stützen
    breite = max(abs(q) + rr for q, rr, _ in rohre) * 2 + .6
    for t in np.arange(t0 + 3, t1 - 1, stuetzen):
        p = a + u * t; yk = top(t) - 2 * r_max - .35
        B.fachwerk_stuetze(p, u, n, breite, yk, name='Rohrbrücke')
        # Sattel unter jedem Rohr
        for q, rr, _ in rohre:
            s_ = p + n * q; B.kasten([s_[0], yk + .2, s_[1]], [n[0], 0, n[1]], [0, 1, 0], [u[0], 0, u[1]], rr * .6, .2, .2, 'stahl', DUNKEL, koll=True, name='Rohrbrücke')
    # Laufsteg neben dem größten Rohr (nur nah, mit Geländer)
    if B.lod == 2:
        q = max(rohre, key=lambda e: e[1]); seite = 1 if q[0] >= 0 else -1; off = q[0] + seite * (q[1] + .65)
        pa = a + u * t0 + n * off; pb = a + u * t1 + n * off; yk = top((t0 + t1) / 2) - 2 * r_max - .05
        m = (pa + pb) / 2; B.platte(m, u, (t1 - t0) / 2, .4, yk + .35, .08, tint=(.6, .56, .52), name='Rohrbrücke', landbar=False)
        B.gelaender([pa + n * seite * .38, pb + n * seite * .38], yk + .35)
        SCHNITT.append({'name': R['name'], 'umriss': rechteck(a + u * (t0 + t1) / 2, u, (t1 - t0) / 2 + 1.5, breite / 2 + 1.8), 'y0': 1.0, 'y1': top((t0 + t1) / 2) + 1.5})
        # Durchflüge quer unter der Leitung, je Feld zwischen zwei Stützen in der Mitte, 4 m unter dem Riegel, 2,5 m über den Ausschnitt hinaus
        R['durchfluege'] = []
        for k, t in enumerate(np.arange(t0 + 3, t1 - 1 - stuetzen, stuetzen)):
            tm = t + stuetzen / 2; pm = a + u * tm; y = round(top(tm) - 2 * r_max - .35 - 4.0, 2); w = breite / 2 + 4.3
            R['durchfluege'].append({'name': f"Unter der Gichtgasleitung {R['name']}, Feld {k + 1}", 'bruecke': R['name'], 'von': [round(float(pm[0] - n[0] * w), 2), y, round(float(pm[1] - n[1] * w), 2)], 'bis': [round(float(pm[0] + n[0] * w), 2), y, round(float(pm[1] + n[1] * w), 2)]})

# ================================================================================================ Teile bauen
TEILE = []
def teil(name, anzeige, fn, *arg):
    for st in STUFEN:
        B = Bau(name, st, anzeige); fn(B, *arg)
        TEILE.append((name, st, {m: e.fertig() for m, e in B.eimer.items()}))

M = MESS
teil('hochofen5', 'Hochofen 5', hochofen5)
if HO12: teil('hochofen12', 'Hochofen', hochofen12, HO12)
teil('winderhitzer5', 'Winderhitzer', winderhitzer5)
if MESS_COWPER: teil('winderhitzer_nord', 'Winderhitzer', winderhitzer_nord, MESS_COWPER['reihen'])
for k in M['kamine']: teil(k['name'], 'Kamin', kamin, k)
teil('gasometer', 'Gasometer', gasometer, M['gasometer'])
R1, R2 = M['rohre']
teil('gichtgas_nordost', 'Gichtgasleitung', rohrbruecke, R1, [(-1.55, 1.25, ROST), (1.55, 1.25, (.9, .82, .76))], [(4, 19.87), (129, 19.87), (134, 18.6), (162, 18.6)], 18.0)
teil('leitung_gasometer', 'Gichtgasleitung', rohrbruecke, R2, [(-.5, 1.2, ROST), (1.55, .45, DUNKEL)], [(3, 16.5), (122, 16.45)], 16.0)

# ------------------------------------------------------------------------------------------------ Umgebungsverdeckung: Strahlen durch ein Belegungsgitter (0,3 m) der nahen Netze und des Geländes, je Teil ein eigenes Gitter
VX = .3
NAH = [(n, g) for (n, st, d) in TEILE if st == 'nah' for g in d.values() if g is not None]
def gitter(lo, hi):
    dim = np.ceil((hi - lo) / VX).astype(int); belegt = np.zeros(dim, bool)
    for _, g in NAH:
        P, F = g['P'], g['F']; A, Bv, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        tmin = np.minimum(np.minimum(A, Bv), C); tmax = np.maximum(np.maximum(A, Bv), C); sel0 = (tmax >= lo).all(1) & (tmin <= hi).all(1)
        if not sel0.any(): continue
        A, Bv, C = A[sel0], Bv[sel0], C[sel0]
        lmax = np.maximum(np.linalg.norm(Bv - A, axis=1), np.linalg.norm(C - A, axis=1)); k = np.clip(np.ceil(lmax / (VX * .5)).astype(int), 1, 300)
        for kk in np.unique(k):
            sel = k == kk; ii, jj = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1)); m = (ii + jj) <= kk; s1 = (ii[m] / kk)[None, :, None]; s2 = (jj[m] / kk)[None, :, None]
            for c0 in range(0, int(sel.sum()), 4000):
                a_, b_, c_ = A[sel][c0:c0 + 4000], Bv[sel][c0:c0 + 4000], C[sel][c0:c0 + 4000]
                Q = a_[:, None] + (b_ - a_)[:, None] * s1 + (c_ - a_)[:, None] * s2
                idx = np.floor((Q.reshape(-1, 3) - lo) / VX).astype(int); idx = idx[(idx >= 0).all(1) & (idx < dim).all(1)]
                belegt[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    xs = lo[0] + (np.arange(dim[0]) + .5) * VX; zs = lo[2] + (np.arange(dim[2]) + .5) * VX
    gi = np.clip(np.round(xs + 1499.5).astype(int), 0, 2999); gj = np.clip(np.round(zs + 1499.5).astype(int), 0, 2999)
    yb = np.floor((DGM[np.ix_(gj, gi)].T - lo[1]) / VX).astype(int)
    belegt |= np.arange(dim[1])[None, :, None] <= yb[:, None, :]
    return belegt, dim

# Richtungen: 14 auf der Halbkugel (kosinusgewichtet), je Eckpunkt zufällig gedreht
def ao(P, N, belegt, dim, lo):
    rnd = np.random.default_rng(7); K = 14; out = np.zeros(len(P))
    u1 = (np.arange(K) + .5) / K; u2 = (np.arange(K) * .618034) % 1
    rr = np.sqrt(u1); ph = 2 * np.pi * u2; Dl = np.stack([rr * np.cos(ph), np.sqrt(1 - u1), rr * np.sin(ph)], -1)   # lokal: y = Normale
    for s0 in range(0, len(P), 20000):
        p = P[s0:s0 + 20000]; n = N[s0:s0 + 20000]
        t1 = np.cross(n, [0, 1, 0]); bad = np.linalg.norm(t1, axis=1) < 1e-3; t1[bad] = np.cross(n[bad], [1, 0, 0]); t1 /= np.linalg.norm(t1, axis=1)[:, None]; t2 = np.cross(t1, n)
        rot = rnd.uniform(0, 2 * np.pi, len(p)); c, s = np.cos(rot)[:, None], np.sin(rot)[:, None]; t1, t2 = t1 * c + t2 * s, -t1 * s + t2 * c
        frei = np.zeros(len(p))
        for d in Dl:
            D = t1 * d[0] + n * d[1] + t2 * d[2]; offen = np.ones(len(p), bool); gewicht = np.ones(len(p))
            for st in np.arange(.45, 7.0, .35):
                q = np.floor((p + D * st - lo) / VX).astype(int); ok = (q >= 0).all(1) & (q < dim).all(1)
                hit = np.zeros(len(p), bool); hit[ok] = belegt[q[ok, 0], q[ok, 1], q[ok, 2]]
                gewicht = np.where(offen & hit, st / 7.0, gewicht); offen &= ~hit
            frei += np.where(offen, 1.0, gewicht * .6)
        out[s0:s0 + 20000] = frei / K
    return out

# Rauschen für Farbschwankungen (Wert-Rauschen auf 6-m-Gitter)
GIT = RNG.uniform(.74, 1.16, (64, 32, 64)); GIT2 = RNG.uniform(.9, 1.08, (64, 32, 64))
def rauschen(P, sk=6.0):
    q = (P - [-60, -5, -260]) / sk; i = np.floor(q).astype(int); f = q - i; out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * GIT[(i[:, 0] + dx) % 64, (i[:, 1] + dy) % 32, (i[:, 2] + dz) % 64]
    return out

GITTER = {}
for (name, st, d) in TEILE:
    if st == 'nah':
        P = np.concatenate([g['P'] for g in d.values() if g is not None]); lo = P.min(0) - 8; hi = P.max(0) + 8; lo[1] = min(lo[1], -3)
        GITTER[name] = (*gitter(lo, hi), lo); print('Gitter', name, GITTER[name][1], flush=True)
for (name, st, d) in TEILE:
    for m, g in d.items():
        if g is None: continue
        a = ao(g['P'], g['N'], *GITTER[name]) if st != 'fern' else np.full(len(g['P']), .82)
        a = np.clip(.28 + .72 * a, 0, 1) ** 1.15
        c = g['T'] * a[:, None]
        r = (rauschen(g['P']) * rauschen(g['P'] * 3.1, 6.0))[:, None]; c = c * r
        if m == 'ziegel':                 # Ruß nach oben (letzte 18 m dunkler), leichter Schmutz am Fuß
            y = g['P'][:, 1]; top = y.max() if y.max() > 60 else 82
            russ = np.clip((y - (top - 20)) / 20, 0, 1); c = c * (1 - .62 * russ ** 1.4)[:, None] * [1, .97, .95]
        if m == 'stahl':                  # Rostverlauf: unten bräunlich-dunkler (Spritzwasser, Staub), oben etwas heller
            y = g['P'][:, 1]; c = c * (1 - .22 * np.clip(1 - y / 6, 0, 1))[:, None] * [1, .96, .93]
        g['C'] = np.clip(c, 0, 1)

# Ein Material je Teil und Stufe (spart Zeichenaufrufe, auch im Schattenbild): Kamine ganz im Ziegelbild, alles andere im Stahlbild. Fremde Stücke
# bekommen ihren Ton über die Eckpunktfarbe (Beton grau, Eisen am Kamin dunkel); Eckpunktfarben reichen dafür bis FAKTOR (Materialfarbe im Spiel).
FAKTOR = 3.0
def mittel_linear(m):
    from PIL import Image
    a = np.asarray(Image.open(ZIEL / f'{m}_farbe.jpg').convert('RGB'), np.float32) / 255; return (a ** 2.2).reshape(-1, 3).mean(0)
ML = {m: mittel_linear(m) for m in ('stahl', 'ziegel')}
TON = {'beton': np.array([.17, .162, .148]), 'stahl': np.array([.075, .058, .05]), 'ziegel': ML['ziegel']}   # lineare Grundfarbe fremder Stücke
def zusammen(gs):
    o, F = 0, []
    for g in gs: F.append(g['F'] + o); o += len(g['P'])
    return {k: np.concatenate([g[k] for g in gs]) for k in ('P', 'N', 'UV', 'C')} | {'F': np.concatenate(F)}
for i, (name, st, d) in enumerate(TEILE):
    haupt = 'ziegel' if name.startswith('kamin') else 'stahl'; gs = []
    for m, g in d.items():
        if g is None: continue
        g = dict(g)
        if m != haupt:
            g['C'] = g['C'] * np.minimum(FAKTOR, TON[m] / ML[haupt]); g['UV'] = g['UV'] * UVS[m] / UVS[haupt]
        gs.append(g)
    TEILE[i] = (name, st, {haupt: zusammen(gs)} if gs else {})

# ------------------------------------------------------------------------------------------------ GLB schreiben
def glb(pfad, teile):
    bin_, views, accs, meshes, nodes = bytearray(), [], [], [], []
    def view(data, target=None):
        while len(bin_) % 4: bin_.append(0)
        o = len(bin_); bin_.extend(data); views.append({'buffer': 0, 'byteOffset': o, 'byteLength': len(data), **({'target': target} if target else {})}); return len(views) - 1
    def acc(arr, typ, ct, norm_=False, minmax=None, target=34962, stride=None):
        v = view(arr.tobytes(), target); a = {'bufferView': v, 'componentType': ct, 'count': int(arr.shape[0]), 'type': typ}
        if stride: views[v]['byteStride'] = stride
        if norm_: a['normalized'] = True
        if minmax is not None: a['min'] = [int(x) for x in minmax[0]]; a['max'] = [int(x) for x in minmax[1]]
        accs.append(a); return len(accs) - 1
    mats = ['stahl', 'ziegel', 'beton']
    for (name, st, d) in teile:
        prims = []
        # Lagen als Int16 (KHR_mesh_quantization): je Netz Mitte und ein gleicher Maßstab am Knoten, Schritt höchstens 2,6 mm (168-m-Leitung)
        alle = [g['P'] for g in d.values() if g is not None]
        if alle:
            lo = np.min([q.min(0) for q in alle], 0); hi = np.max([q.max(0) for q in alle], 0)
            mitte_ = (lo + hi) / 2; mass = max(float((hi - lo).max()) / 2, 1e-3) * 1.0001
        for m, g in d.items():
            if g is None: continue
            P, N, UV, C, F = g['P'].astype(np.float32), g['N'], g['UV'].astype(np.float32), g['C'], g['F']
            # Umlaufsinn nach der gewünschten Normalen richten
            fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); falsch = (fn * (N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]])).sum(1) < 0
            F = F.copy(); F[falsch] = F[falsch][:, [0, 2, 1]]
            Nn = (N / np.maximum(1e-9, np.linalg.norm(N, axis=1))[:, None]); Nq = np.round(Nn * 127).astype(np.int8); Nq4 = np.zeros((len(Nq), 4), np.int8); Nq4[:, :3] = Nq
            Cq = np.zeros((len(C), 4), np.uint8); Cq[:, :3] = np.round(np.clip(C / FAKTOR, 0, 1) * 255); Cq[:, 3] = 255   # linear, im Spiel mal FAKTOR (Materialfarbe)
            # ein Primitiv je Netz (ein Zeichenaufruf); ab 65536 Eckpunkten UInt32-Indizes (WebGL 2)
            for (s0, s1) in [(0, len(F))]:
                FF = F[s0:s1]; vmin, vmax = FF.min(), FF.max() + 1
                idx = (FF - vmin).astype(np.uint16 if vmax - vmin < 65536 else np.uint32).reshape(-1)
                Pq = np.zeros((vmax - vmin, 4), np.int16); Pq[:, :3] = np.round((g['P'][vmin:vmax] - mitte_) / mass * 32767)
                ap = acc(Pq, 'VEC3', 5122, norm_=True, minmax=(Pq[:, :3].min(0), Pq[:, :3].max(0)), stride=8)
                an = acc(Nq4[vmin:vmax].copy(), 'VEC3', 5120, norm_=True, stride=4)
                at = acc(UV[vmin:vmax], 'VEC2', 5126); ac = acc(Cq[vmin:vmax], 'VEC4', 5121, norm_=True)
                ai = acc(idx, 'SCALAR', 5123 if idx.dtype == np.uint16 else 5125, target=34963)
                prims.append({'attributes': {'POSITION': ap, 'NORMAL': an, 'TEXCOORD_0': at, 'COLOR_0': ac}, 'indices': ai, 'material': mats.index(m)})
        if prims:
            meshes.append({'name': f'helden_{name}_{st}', 'primitives': prims})
            nodes.append({'name': f'helden_{name}_{st}', 'mesh': len(meshes) - 1, 'translation': [float(v) for v in mitte_], 'scale': [mass] * 3})
    while len(bin_) % 4: bin_.append(0)
    gl = {'asset': {'version': '2.0', 'generator': 'DRIFT Heldenbauten (daten/duisburg/helden/bauen.py)'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
          'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
          'materials': [{'name': m, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 1.0, 'roughnessFactor': 1.0}} for m in mats],
          'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(bin_)}]}
    js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
    with open(pfad, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_))); f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(bin_), 0x004E4942)); f.write(bin_)

glb(ZIEL / 'helden.glb', TEILE)

# ------------------------------------------------------------------------------------------------ JSON
dreiecke = {}
for (name, st, d) in TEILE: dreiecke.setdefault(st, {})[name] = int(sum(len(g['F']) for g in d.values() if g is not None))
gruppen = []
for name in dict.fromkeys(n for n, _, _ in TEILE):
    P = np.concatenate([g['P'] for (n, st, d) in TEILE if n == name and st == 'nah' for g in d.values() if g is not None])
    gruppen.append({'name': name, 'mitte': [round(float(v), 2) for v in (P.min(0) + P.max(0)) / 2], 'kasten': [[round(float(v), 2) for v in P.min(0)], [round(float(v), 2) for v in P.max(0)]], 'stufen': [[100, 'nah'], [600, 'mittel'], [1e9, 'fern']]})
G = M['gasometer']
plan = {
    'stand': '24.12.2026 Nachtbau, Heldenbauten',
    'gruppen': gruppen,
    'materialien': {m: {'farbe': f'{m}_farbe.jpg', 'normal': f'{m}_normal.jpg', 'orm': f'{m}_orm.jpg', 'kachel_m': UVS[m]} for m in ('stahl', 'ziegel')},
    'farbe_faktor': FAKTOR,
    'grundrisse': [{**s_, 'umriss': [[round(float(x), 2), round(float(z), 2)] for x, z in s_['umriss']]} for s_ in SCHNITT],
    'startpunkte': [{'label': 'Hochofen 5', 'x': -1.0, 'y': OBEN5, 'z': -12.5, 'hinweis': 'Aussichtsplattform, Laser-Median 56,40 (Fotonetz 56,71)'},
                    {'label': 'Gasometer', 'x': round(G['x'], 2), 'y': round(G['dach_mitte_y'], 2), 'z': round(G['z'], 2), 'hinweis': 'Dachmitte (Kugelkappe 22,43 Mitte, Rand %.2f)' % G['dach_rand_y']}],
    'durchfluege': [d for R in (R1, R2) for d in R['durchfluege']],
    # Variante (b) „Parkkern ohne Fotonetz“ (?kern=frei): dort fällt das ganze Fotonetz weg, statt seiner stehen die Helden und die
    # Hallen aus den weggelassenen LoD2-Teilen (hallen_bauen.py → hallen.glb, hallen_kollision.json). Umriss: Cowperplatz, Hochöfen 1/2/5,
    # Gasometer, Kamine A und B; Kamin C und Möllerbunker bleiben draußen.
    'kern': {'umriss': [[-45, 60], [50, 70], [130, -20], [225, -40], [225, -120], [130, -185], [95, -200], [40, -185], [-45, -60]],
             'y0': -5, 'y1': 140, 'hallen': 'hallen.glb', 'kollision': 'hallen_kollision.json',
             'frei': os.environ.get('KERN_FREI', '1') != '0'},          # Standard (b): Entscheidung der Hauptsitzung 24.12. nach Blick 10/22; KERN_FREI=0 baut (a)
    'dreiecke': dreiecke,
    'messung': {'winderhitzer5': {'mitten': COWPER5, 'radius': R_COW, 'haube_y': Y_HAUBE},
                **({'winderhitzer5_kuppeln': MESS_COWPER['ho5']} if MESS_COWPER and MESS_COWPER.get('ho5') else {}),
                **({'winderhitzer_nord': {'radius': R_NORD, 'reihen': [[{k: e[k] for k in ('x', 'z', 'r_fit_24_33', 'rms', 'n', 'r_mantel', 'oben', 'boden', 'buehnen')} for e in rr] for rr in MESS_COWPER['reihen']]}} if MESS_COWPER else {}), 'kamine': M['kamine'], 'gasometer': {k: v for k, v in G.items() if k != 'dachprofil_r_y_n'}, 'rohre': [{k: v for k, v in R.items() if k not in ('profil', 'durchfluege')} for R in (R1, R2)],
                **({'hochofen12': [{**h, 'winkel_grad': 30.5, 'geruest_halb': 7.0, 'hinweis': 'Bauart Hochofen 5, Höhen mit Plattform/56,40 gestreckt; Gerüst und Mantel im Laser kaum getroffen'} for h in HO12]} if HO12 else {}),
                'hochofen5': {'achse': A5.tolist(), 'winkel_grad': 30.5, 'plattform_y': OBEN5, 'buehnen': BUEHNEN5, 'gichtgasrohr': STAPEL5, 'staubsack': STAUB5, 'fallrohr': {'a': FALL_A.tolist(), 'richtung': FALL_D.round(4).tolist()}}},
    'quellen': ['3D-Messdaten NRW (Laserscanning) und DGM1 NRW, Geobasis NRW, Datenlizenz Deutschland – Zero – Version 2.0', 'Poly Haven (CC0): metal_plate_02 (Gefüge, Normale, ORM), rust_coarse_01 (Rostfarbe, gemischt mit stahl_rost.py), red_brick_03 (Ziegel)'],
}
json.dump(plan, open(ZIEL / 'helden.json', 'w'), ensure_ascii=False, indent=1)
json.dump(KOLL, open(ZIEL / 'kollision.json', 'w'), separators=(',', ':'), ensure_ascii=False)
json.dump(ROHRE, open(ZIEL / 'rohre.json', 'w'), separators=(',', ':'), ensure_ascii=False)
json.dump(LAND, open(ZIEL / 'landbar.json', 'w'), ensure_ascii=False, indent=0)
print('Dreiecke', {st: sum(v.values()) for st, v in dreiecke.items()}, dreiecke['nah'])
print('Prismen', len(KOLL), 'Kapseln', len(ROHRE), 'Landbar', len(LAND), 'GLB', round((ZIEL / 'helden.glb').stat().st_size / 1e6, 2), 'MB')
