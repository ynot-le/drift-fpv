# Radomturm der Abhoerstation Teufelsberg (LoD2-Teil U10EOy) + Kleinteile Hauptdach
# -> station/turm.glb (turm_fern, turm_mittel, turm_nah_treppe, turm_nah_kern, turm_nah_kuppelraum),
#    station/dach.glb (dach_zaun), turm_kollision.json, station.json, turm_farbe/_normal/_orm.jpg
# Aufruf (Mac mini): ~/drift/venv/bin/python tools/station/turm.py
#
# Masse: Achse = Kugelmitte Turmkuppel (Laser-DOM1), Radius 8,34 (LoD2 U10EOy, Durchmesser 16,68 m).
# Geschosse aus teufelsberg_roof (Poly Haven) gemessen: Deckenkanten bei y 106,1/111,4/116,5/121,8/126,9 -> 5 gleiche
# Geschosse von Hauptdach 101,16 bis Kuppelboden 127,2. Kern quadratisch 6,4 m (teufelsberg_lookout: Wand hinter der
# Kamera 115 Grad breit, Kamera ~1,7 m davor), Flaechennormalen 60/150/240/330 Grad. Treppe und Aufzug sind nachempfunden.
import os, sys, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import Netz, glb_schreiben, material, rauschen, normal_aus_hoehe, jpg, OUT, azvec

TEX = 2048
CX, CZ = -38.74, -135.47
RT = 8.34
E = list(np.round(np.linspace(101.16, 127.20, 6), 3))      # Ebenen: Dach, E1..E4, Kuppelboden
HG = E[1] - E[0]                                            # Geschosshoehe 5,208
DECKE = 0.30; RANDB = 0.55; RB_IN = 7.90                   # Deckenstaerke, Randbalken
K = 3.20; KI = 2.95                                          # Kern aussen/innen (halbe Kante)
BAND_U = 3.0; BAND_H = 3.05   # Aussenband: t (relativ zur Deckenoberkante) von -3,0 bis +0,05
N_ST = 35; PH_ST = 4.5   # Fassadenpfosten: 35 Stueck (Abstand ~1,46 m), gemessen im Foto roof (Mitte 10,3 Grad) und lookout (14 Pfosten, Rest 0,5 Grad)
U = azvec(60.0); W = azvec(330.0)                            # Kernachsen (x,z)
LOOK_CAM = None                                              # unten gesetzt
NSEG = 48
TUER_H = 2.30

# ------------------------------------------------------------ Atlas
R_KERN1 = [(f * 512, 0, f * 512 + 512, 384) for f in range(4)]
R_KERN0 = [(f * 512, 384, f * 512 + 512, 768) for f in range(4)]
R_BODEN = (0, 768, 512, 1280)
R_DECKE = (512, 768, 1024, 1280)
R_BETON = (1024, 768, 1536, 1280)
R_STAHL = (1536, 768, 1792, 1024)
R_HOLZ = (1792, 768, 2048, 1024)
R_MEMBRAN = (1536, 1024, 2048, 1280)
R_BRUEST = (0, 1280, 2048, 1328)
R_PLANE = (0, 1328, 2048, 1520)
R_BAND = (0, 1520, 2048, 1616)
R_ZAUN = (0, 1616, 2048, 1696)
R_ZAUN2 = (0, 1696, 1024, 1776)
R_GRAFF = [(f * 512, 1776, f * 512 + 512, 2048) for f in range(4)]
MET = {R_BETON: (6.0, 6.0), R_STAHL: (2.0, 2.0), R_HOLZ: (2.4, 2.4), R_MEMBRAN: (6.0, 4.0), R_ZAUN2: (12.0, 1.2)}
for g in R_GRAFF:
    MET[g] = (6.4, 3.4)


def ruv(reg, s, t, ms=None, mt=None, klemm=True):
    """Meter (s nach rechts, t nach oben) -> UV im Bereich reg (Bild oben = Welt oben)."""
    x0, y0, x1, y1 = reg
    if ms is None:
        ms, mt = MET[reg]
    a = np.asarray(s, float) / ms; b = np.asarray(t, float) / mt
    if klemm:
        a = np.clip(a, 0, 1); b = np.clip(b, 0, 1)
    return np.stack([(x0 + 1 + a * (x1 - x0 - 2)) / TEX, (y1 - 1 - b * (y1 - y0 - 2)) / TEX], -1)


def welt(u, w):
    return np.array([CX + u * U[0] + w * W[0], CZ + u * U[1] + w * W[1]])


def P3(xz, y):
    return np.array([xz[0], y, xz[1]])


KOL = []        # Kollisionsprismen [[ [[x,z],..], y0, y1 ], ...]


def kol(poly_xz, y0, y1):
    KOL.append([[[round(float(x), 3), round(float(z), 3)] for x, z in poly_xz], round(float(y0), 3), round(float(y1), 3)])


def quader(netz, ecken_xz, y0, y1, reg, kollision=True, deckel=True, boden=True, farbe=None, ms=None, mt=None):
    """Prisma aus 4 Ecken (xz, beliebige Lage), Seiten + Deckel/Boden, UV aus generischem Bereich."""
    e = [np.asarray(p, float) for p in ecken_xz]
    m = sum(e) / len(e)
    Q = []; UV = []; S = []
    n = len(e)
    for i in range(n):
        a, b = e[i], e[(i + 1) % n]
        L = float(np.linalg.norm(b - a))
        Q.append([P3(a, y0), P3(b, y0), P3(b, y1), P3(a, y1)])
        UV.append(ruv(reg, [0, L, L, 0], [0, 0, y1 - y0, y1 - y0], ms, mt))
        mid = (a + b) / 2 - m; S.append([mid[0], 0, mid[1]])
    if n == 4:
        if deckel:
            Q.append([P3(p, y1) for p in e]); S.append([0, 1, 0])
            d = [np.linalg.norm(e[1] - e[0]), np.linalg.norm(e[2] - e[1])]
            UV.append(ruv(reg, [0, d[0], d[0], 0], [0, 0, d[1], d[1]], ms, mt))
        if boden:
            Q.append([P3(p, y0) for p in e]); S.append([0, -1, 0])
            d = [np.linalg.norm(e[1] - e[0]), np.linalg.norm(e[2] - e[1])]
            UV.append(ruv(reg, [0, d[0], d[0], 0], [0, 0, d[1], d[1]], ms, mt))
    C = None if farbe is None else np.tile(np.asarray(farbe, float), (len(Q), 1))
    netz.quads_flach(np.array(Q), np.array(UV), C, soll=np.array(S, float))
    if kollision:
        kol(e, y0, y1)


def kbox(netz, u0, u1, w0, w1, y0, y1, reg, **kw):
    quader(netz, [welt(u0, w0), welt(u1, w0), welt(u1, w1), welt(u0, w1)], y0, y1, reg, **kw)


def obox(netz, cxz, ax, ha, hb, y0, y1, reg, **kw):
    a = np.asarray(ax, float); a /= np.linalg.norm(a); b = np.array([-a[1], a[0]]); c = np.asarray(cxz, float)
    quader(netz, [c - a * ha - b * hb, c + a * ha - b * hb, c + a * ha + b * hb, c - a * ha + b * hb], y0, y1, reg, **kw)


# ------------------------------------------------------------ Kern (aussen, mit Tueren)
FLAECHEN = [  # f, Normale, Tueren (s-Bereiche je Flaeche, s nach rechts von aussen gesehen)
    (0, W, []), (1, U, [(2.0, 3.1)]), (2, -W, [(3.3, 4.5)]), (3, -U, [])]


def flaeche_basis(nrm):
    n = np.asarray(nrm, float); rechts = np.array([n[1], -n[0]])   # (n_z, -n_x)
    links = np.array([CX, CZ]) + n * K - rechts * K
    return n, rechts, links


def kern_aussen(netz, ebene):
    """Kernwaende eines Geschosses (ebene 0..4): aussen projizierte Bereiche, innen Graffiti, Laibungen Beton."""
    y0 = E[ebene]; h = E[ebene + 1] - DECKE - y0; htot = E[ebene + 1] - y0
    for f, nrm, tueren in FLAECHEN:
        n, rechts, links = flaeche_basis(nrm)
        reg = R_KERN0[f] if ebene == 0 else R_KERN1[(f + ebene - 1) % 4]
        greg = R_GRAFF[(f + ebene) % 4]
        stuecke = []
        s_prev = 0.0
        for (s0, s1) in tueren:
            stuecke.append((s_prev, s0, 0.0, htot)); stuecke.append((s0, s1, TUER_H, htot)); s_prev = s1
        stuecke.append((s_prev, 2 * K, 0.0, htot))
        for (s0, s1, t0, t1) in stuecke:
            if s1 - s0 < 1e-3 or t1 - t0 < 1e-3:
                continue
            A = links + rechts * s0; B = links + rechts * s1
            Ai = A - n * (K - KI); Bi = B - n * (K - KI)
            # aussen
            Q = [[P3(A, y0 + t0), P3(B, y0 + t0), P3(B, y0 + t1), P3(A, y0 + t1)]]
            UV = [ruv(reg, [s0, s1, s1, s0], [t0, t0, t1, t1], 2 * K, h)]
            S = [[n[0], 0, n[1]]]
            # innen (Treppenhaus): Graffiti-Collage
            si0 = s0 - (K - KI); si1 = s1 - (K - KI)
            Q.append([P3(Bi, y0 + t0), P3(Ai, y0 + t0), P3(Ai, y0 + t1), P3(Bi, y0 + t1)])
            UV.append(ruv(greg, [2 * K - s1, 2 * K - s0, 2 * K - s0, 2 * K - s1], [t0, t0, t1, t1], 2 * K, h))
            S.append([-n[0], 0, -n[1]])
            netz.quads_flach(np.array(Q), np.array(UV), soll=np.array(S, float))
            kol([A, B, Bi, Ai], y0 + t0, y0 + t1)
        # Laibungen der Tueren
        for (s0, s1) in tueren:
            for s in (s0, s1):
                A = links + rechts * s; Ai = A - n * (K - KI)
                sgn = 1 if s == s0 else -1
                Q = [[P3(A, y0), P3(Ai, y0), P3(Ai, y0 + TUER_H), P3(A, y0 + TUER_H)]]
                netz.quads_flach(np.array(Q), np.array([ruv(R_BETON, [0, .25, .25, 0], [0, 0, TUER_H, TUER_H])]),
                                 soll=np.array([[rechts[0] * sgn, 0, rechts[1] * sgn]]))
            A = links + rechts * s0; B = links + rechts * s1; Ai = A - n * (K - KI); Bi = B - n * (K - KI)
            Q = [[P3(A, y0 + TUER_H), P3(B, y0 + TUER_H), P3(Bi, y0 + TUER_H), P3(Ai, y0 + TUER_H)]]
            netz.quads_flach(np.array(Q), np.array([ruv(R_BETON, [0, 1, 1, 0], [0, 0, .25, .25])]), soll=np.array([[0, -1.0, 0]]))
    # Ecken aussen schliessen (Wandstaerke an den Kanten ist durch die Flaechen schon dicht: Ecken als kleine Saeulen)
    for su, sw in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        kbox(netz, su * KI if su > 0 else -K, su * K if su > 0 else -KI, sw * KI if sw > 0 else -K, sw * K if sw > 0 else -KI,
             y0, E[ebene + 1], R_BETON, kollision=True, deckel=False, boden=False)


# ------------------------------------------------------------ Decken (Ring um den Kern)
def sektoren():
    """4 Sektoren: Kernkante (12 Teile) -> Bogen (12 Teile). Liefert Liste (innen[13,2], aussen[13,2])."""
    aus = []
    for f, nrm, _ in FLAECHEN:
        n, rechts, links = flaeche_basis(nrm)
        innen = np.array([links + rechts * (2 * K * i / 12) for i in range(13)])
        ang = np.arctan2(innen[:, 1] - CZ, innen[:, 0] - CX)
        a0 = ang[0]; da = (ang[-1] - a0 + np.pi) % (2 * np.pi) - np.pi   # kurzer Bogen (90 Grad)
        aa = a0 + np.linspace(0, da, 13)
        aussen = np.stack([CX + RT * np.cos(aa), CZ + RT * np.sin(aa)], -1)
        aus.append((innen, aussen))
    return aus


def rot_uv(reg, dx, dz, k, groesse=17.0):
    """Boden-/Deckenbereich: (dx,dz) relativ zur Achse, je Ebene um k*90 Grad gedreht."""
    for _ in range(k % 4):
        dx, dz = dz, -dx
    x0, y0, x1, y1 = reg
    u = (np.asarray(dx) / groesse + 0.5); v = (np.asarray(dz) / groesse + 0.5)
    return np.stack([(x0 + u * (x1 - x0)) / TEX, (y0 + v * (y1 - y0)) / TEX], -1)


def decke(netz, ebene):
    yt = E[ebene]; yb = yt - DECKE
    k = ebene - 1
    for innen, aussen in sektoren():
        Q = []; UVo = []; UVu = []
        for i in range(12):
            a, b, c, d = innen[i], innen[i + 1], aussen[i + 1], aussen[i]
            Q.append([a, b, c, d])
        Q = np.array(Q)
        top = np.concatenate([Q[..., :1], np.full(Q[..., :1].shape, yt), Q[..., 1:]], -1)
        bot = np.concatenate([Q[..., :1], np.full(Q[..., :1].shape, yb), Q[..., 1:]], -1)
        uvo = rot_uv(R_BODEN, Q[..., 0] - CX, Q[..., 1] - CZ, k)
        uvu = rot_uv(R_DECKE, Q[..., 0] - CX, Q[..., 1] - CZ, ebene - 2)
        netz.quads_flach(top, uvo, soll=np.array([0, 1.0, 0]))
        netz.quads_flach(bot, uvu, soll=np.array([0, -1.0, 0]))
        poly = list(innen) + list(aussen[::-1])
        kol(poly, yb, yt)
    # Randbalken (r 7,9..8,34, unter der Decke) und Stirnseite
    aa = np.linspace(0, 2 * np.pi, NSEG + 1)
    cs, sn = np.cos(aa), np.sin(aa)
    yr = yt - RANDB
    Q = []; UV = []; S = []; CC = []
    # Stirnseite: oberste Decke = Kuppelring (Foto 2016 W. Wilmes: dunkles, mattes Band unter der Kuppel), sonst Beton
    ring_f = (0.50, 0.46, 0.41) if ebene == 5 else (1.0, 1.0, 1.0)
    for i in range(NSEG):
        o0 = np.array([CX + RT * cs[i], CZ + RT * sn[i]]); o1 = np.array([CX + RT * cs[i + 1], CZ + RT * sn[i + 1]])
        n0 = np.array([CX + RB_IN * cs[i], CZ + RB_IN * sn[i]]); n1 = np.array([CX + RB_IN * cs[i + 1], CZ + RB_IN * sn[i + 1]])
        rd = np.array([(cs[i] + cs[i + 1]) / 2, 0, (sn[i] + sn[i + 1]) / 2])
        s0 = RT * aa[i]; s1 = RT * aa[i + 1]
        Q.append([P3(o0, yr), P3(o1, yr), P3(o1, yt + 0.05), P3(o0, yt + 0.05)]); S.append(rd); CC.append(ring_f)
        UV.append(ruv(R_BETON, [s0 % 6, s0 % 6 + .9, s0 % 6 + .9, s0 % 6], [0, 0, .6, .6]))
        Q.append([P3(n0, yr), P3(n1, yr), P3(n1, yb), P3(n0, yb)]); S.append(-rd); CC.append((1.0, 1.0, 1.0))
        UV.append(ruv(R_BETON, [0, .9, .9, 0], [0, 0, .25, .25]))
        Q.append([P3(n0, yr), P3(n1, yr), P3(o1, yr), P3(o0, yr)]); S.append(np.array([0, -1.0, 0])); CC.append(ring_f)
        UV.append(ruv(R_BETON, [0, .9, .9, 0], [0, 0, .44, .44]))
        Q.append([P3(o0, yt + 0.05), P3(o1, yt + 0.05), P3(o1, yt), P3(o0, yt)])   # (unsichtbar klein) Abschluss
        S.append(np.array([0, 1.0, 0])); UV.append(ruv(R_BETON, [0, .9, .9, 0], [0, 0, .05, .05])); CC.append(ring_f)
        kol([o0, o1, n1, n0], yr, yb)
    netz.quads_flach(np.array(Q), np.array(UV), np.array(CC, float), soll=np.array(S, float))


def balken(netz, ebene, tief):
    """Radiale Unterzuege unter der Decke der Ebene (vom Kern bis zum Randbalken)."""
    yb = E[ebene] - DECKE
    for k in range(12):
        phi = np.radians(15 + 30 * k)
        d = np.array([np.cos(phi), np.sin(phi)])
        # Abstand Achse -> Kernkante entlang d
        du = abs(d @ U); dw = abs(d @ W)
        r0 = K / max(du, dw)
        r1 = RB_IN
        c = np.array([CX, CZ]) + d * (r0 + r1) / 2
        obox(netz, c, d, (r1 - r0) / 2, 0.15, yb - tief, yb, R_BETON, deckel=False)


# ------------------------------------------------------------ Stuetzen, Bruestungen, Planen, Baender
def winkel_xz(phi, r):
    return np.array([CX + r * np.cos(phi), CZ + r * np.sin(phi)])


def stuetzen(netz, ebene):
    y0 = E[ebene]; y1 = E[ebene + 1] - RANDB
    if ebene == 0:
        konsolen(netz)   # Dachebene: keine Fassadenpfosten, erste Decke kragt vom Kern aus (Foto roof)
        return
    for k in range(N_ST):
        if ebene == 1 and k == 23:
            continue   # dieser Pfosten fehlt im Foto lookout (Luecke 296-0 Grad = doppelter Abstand)
        phi = np.radians(PH_ST + 360.0 / N_ST * k)
        c = winkel_xz(phi, 8.12)
        obox(netz, c, [np.cos(phi), np.sin(phi)], 0.08, 0.08, y0, y1, R_STAHL, deckel=False, boden=False)


def konsolen(netz):
    """Vier Kragkonsolen an den Kernecken unter der ersten Decke (Dreieck in der Ebene der Eckdiagonale)."""
    yt = E[1] - DECKE
    for az in (15.0, 105.0, 195.0, 285.0):
        d = azvec(az); t = np.array([-d[1], d[0]])
        r0 = K * math.sqrt(2) - 0.3; r1 = RB_IN - 0.2; ytief = yt - 3.0; hb = 0.22
        pts = {}
        for s_, sg in (('a', 1), ('b', -1)):
            o = t * hb * sg
            pts[s_] = [np.array([CX, CZ]) + d * r0 + o, np.array([CX, CZ]) + d * r1 + o]
        A0 = P3(pts['a'][0], ytief); A1 = P3(pts['a'][0], yt); A2 = P3(pts['a'][1], yt)
        B0 = P3(pts['b'][0], ytief); B1 = P3(pts['b'][0], yt); B2 = P3(pts['b'][1], yt)
        nd = np.array([d[0], 0, d[1]]); nt = np.array([t[0], 0, t[1]])
        unten = np.array([d[0] * 3.0, -(r1 - r0), d[1] * 3.0]); unten /= np.linalg.norm(unten)
        netz.tris_flach(np.array([[A0, A1, A2], [B0, B2, B1]]), np.array([ruv(R_BETON, [0, 0, 1], [0, 1, 1])] * 2),
                        soll=np.array([nt, -nt], float))
        netz.quads_flach(np.array([[A0, A2, B2, B0], [A0, B0, B1, A1]]),
                         np.array([ruv(R_BETON, [0, 1, 1, 0], [0, 0, .4, .4])] * 2),
                         soll=np.array([unten, -nd], float))
        for i in range(4):   # Kollision als Treppenprismen
            ra = r0 + (r1 - r0) * i / 4; rb = r0 + (r1 - r0) * (i + 1) / 4
            yu = ytief + (yt - ytief) * i / 4
            kol([np.array([CX, CZ]) + d * ra + t * hb, np.array([CX, CZ]) + d * rb + t * hb,
                 np.array([CX, CZ]) + d * rb - t * hb, np.array([CX, CZ]) + d * ra - t * hb], yu, yt)


def bruestung(netz, ebene, reg_ok=True):
    y0 = E[ebene]
    aa = np.linspace(0, 2 * np.pi, NSEG + 1)
    off = (ebene - 1) * 0.6
    for i in range(NSEG):
        a0, a1 = aa[i], aa[i + 1]
        pi0, pi1 = winkel_xz(a0, 8.09), winkel_xz(a1, 8.09)
        po0, po1 = winkel_xz(a0, 8.15), winkel_xz(a1, 8.15)
        rd = np.array([np.cos((a0 + a1) / 2), 0, np.sin((a0 + a1) / 2)])
        u0 = ((a0 / (2 * np.pi) + off) % 1.0); u1 = u0 + (a1 - a0) / (2 * np.pi)
        if u1 > 1.0:
            u0 -= u1 - 1.0; u1 = 1.0
        x0, yy0, x1, yy1 = R_BRUEST
        def uvb(uu, t): return np.stack([(x0 + np.asarray(uu) * (x1 - x0)) / TEX, (yy1 - np.asarray(t) / 1.05 * (yy1 - yy0)) / TEX], -1)
        Q = [[P3(pi1, y0), P3(pi0, y0), P3(pi0, y0 + 0.8), P3(pi1, y0 + 0.8)],
             [P3(po0, y0), P3(po1, y0), P3(po1, y0 + 0.8), P3(po0, y0 + 0.8)],
             [P3(po0, y0 + 0.8), P3(po1, y0 + 0.8), P3(pi1, y0 + 0.8), P3(pi0, y0 + 0.8)]]
        L_ = 8.15 * (a1 - a0); s0_ = (i % 4) * L_   # Aussenseite schlichter Beton (Foto roof: dort keine Bretter)
        UV = [uvb([u1, u0, u0, u1], [0, 0, .8, .8]), ruv(R_BETON, [s0_, s0_ + L_, s0_ + L_, s0_], [0, 0, .8, .8]), uvb([u0, u1, u1, u0], [.8, .8, .78, .78])]
        netz.quads_flach(np.array(Q), np.array(UV), soll=np.array([-rd, rd, [0, 1, 0]], float))
        # Handlauf
        ri0, ri1 = winkel_xz(a0, 8.10), winkel_xz(a1, 8.10); ro0, ro1 = winkel_xz(a0, 8.16), winkel_xz(a1, 8.16)
        quader(netz, [ri0, ri1, ro1, ro0], y0 + 0.97, y0 + 1.05, R_STAHL, kollision=False)
        kol([pi0, pi1, po1, po0], y0, y0 + 1.05)
    for k in range(N_ST):   # Zwischenpfosten zwischen Bruestung und Handlauf
        phi = np.radians(PH_ST + 360.0 / N_ST * (k + 0.5))
        obox(netz, winkel_xz(phi, 8.12), [np.cos(phi), np.sin(phi)], 0.025, 0.025, y0 + 0.8, y0 + 0.97, R_STAHL,
             kollision=False, deckel=False, boden=False)


def zacken(rng, n, tief_min, tief_max):
    return rng.uniform(tief_min, tief_max, n)


def planen(netz, ebene, rng, auslassen=None):
    """Zerrissene Planen innen an der Fassade (r 8,0), von der Decke herab; beidseitig."""
    ytop = E[ebene + 1] - RANDB
    st_ = 360.0 / N_ST
    for k in range(N_ST):
        a0 = np.radians(PH_ST + st_ * k + 0.7); a1 = np.radians(PH_ST + st_ * (k + 1) - 0.7)
        mitte_az = (90 + np.degrees((a0 + a1) / 2)) % 360   # math. Winkel phi (x=cos, z=sin) -> Azimut = 90 + phi
        if auslassen and any(abs(((mitte_az - a + 180) % 360) - 180) < b for a, b in auslassen):
            continue
        if rng.random() < 0.40:
            continue
        nst = 6
        aa = np.linspace(a0, a1, nst + 1)
        laenge = rng.uniform(0.8, 3.6)
        tief = laenge * (0.6 + 0.4 * rng.random(nst + 1)); tief[rng.random(nst + 1) < 0.25] *= 0.4
        Q = []; UV = []; S = []
        x0, yy0, x1, yy1 = R_PLANE
        hmax = ytop - E[ebene]
        for i in range(nst):
            p0, p1 = winkel_xz(aa[i], 8.0), winkel_xz(aa[i + 1], 8.0)
            rd = np.array([np.cos((aa[i] + aa[i + 1]) / 2), 0, np.sin((aa[i] + aa[i + 1]) / 2)])
            u0 = (aa[i] % (2 * np.pi)) / (2 * np.pi); u1 = u0 + (aa[i + 1] - aa[i]) / (2 * np.pi)
            t0a = hmax - tief[i]; t0b = hmax - tief[i + 1]
            def uvp(uu, t): return np.stack([(x0 + np.clip(uu, 0, 1) * (x1 - x0)) / TEX, (yy1 - np.clip(np.asarray(t) / hmax, 0, 1) * (yy1 - yy0)) / TEX], -1)
            q = [P3(p0, E[ebene] + t0a), P3(p1, E[ebene] + t0b), P3(p1, ytop), P3(p0, ytop)]
            uvq = uvp([u0, u1, u1, u0], [t0a, t0b, hmax, hmax])
            Q.append(q); UV.append(uvq); S.append(-rd)
            Q.append(q[::-1]); UV.append(uvq[::-1]); S.append(rd)
        netz.quads_flach(np.array(Q), np.array(UV), soll=np.array(S, float))


def aussenband(netz, ebene, rng):
    """Weisse Fassadenmembran aussen: haengt von der Deckenkante ueber das obere Drittel bis zur Haelfte des
    Geschosses darunter (Foto roof), oben straff (Kollision), unten zerrissen. Unter der ersten Decke keine."""
    if ebene == 1:
        return
    yt = E[ebene] + 0.05; ym = E[ebene] - 1.4
    aa = np.linspace(0, 2 * np.pi, NSEG * 2 + 1)
    tief = rng.uniform(1.4, 2.9, len(aa)) - DECKE
    fehlt = rng.random(NSEG * 2) < 0.10
    x0, yy0, x1, yy1 = R_BAND
    H = BAND_H
    def uvb(uu, t): return np.stack([(x0 + np.clip(uu, 0, 1) * (x1 - x0)) / TEX, (yy1 - np.clip((np.asarray(t) + BAND_U) / H, 0, 1) * (yy1 - yy0)) / TEX], -1)
    Q = []; UV = []; S = []
    for i in range(NSEG * 2):
        if fehlt[i]:
            continue
        az_i = (90 + np.degrees((aa[i] + aa[i + 1]) / 2)) % 360
        if ebene == 2 and abs(((az_i - 330 + 180) % 360) - 180) < 30:
            continue   # Foto lookout: vor Etage 1 Richtung 330 Grad haengt keine Membran
        p0, p1 = winkel_xz(aa[i], 8.42), winkel_xz(aa[i + 1], 8.42)
        rd = np.array([np.cos((aa[i] + aa[i + 1]) / 2), 0, np.sin((aa[i] + aa[i + 1]) / 2)])
        u0 = aa[i] / (2 * np.pi); u1 = aa[i + 1] / (2 * np.pi)
        tb0 = -DECKE - tief[i]; tb1 = -DECKE - tief[i + 1]
        q = [P3(p0, E[ebene] + tb0), P3(p1, E[ebene] + tb1), P3(p1, yt), P3(p0, yt)]
        uq = uvb([u0, u1, u1, u0], [tb0, tb1, 0.05, 0.05])
        Q.append(q); UV.append(uq); S.append(rd)
        xm0, ym0, xm1, ym1 = R_MEMBRAN
        Q.append(q[::-1]); UV.append(ruv(R_MEMBRAN, [0, 1.0, 1.0, 0], [BAND_H, BAND_H, tb1 + BAND_U, tb0 + BAND_U]))
        S.append(-rd)
        kol([winkel_xz(aa[i], 8.40), winkel_xz(aa[i + 1], 8.40), winkel_xz(aa[i + 1], 8.45), winkel_xz(aa[i], 8.45)], ym, yt)
    netz.quads_flach(np.array(Q), np.array(UV), soll=np.array(S, float))


# ------------------------------------------------------------ Treppenhaus (nah)
STUFEN = 14
LAUF_W0, LAUF_W1 = -1.65, 1.65
A_U = (-2.95, -1.60); B_U = (-0.70, 0.65)


def treppe(netz, ebene):
    y0 = E[ebene]; hh = HG / 2; r = hh / STUFEN; t = (LAUF_W1 - LAUF_W0) / (STUFEN - 1)
    for k in range(1, STUFEN):
        # Lauf A: von w=-1,65 (unten) nach +1,65
        w0 = LAUF_W0 + (k - 1) * t; w1 = w0 + t; yt = y0 + k * r
        kbox(netz, A_U[0], A_U[1], w0, w1, yt - 0.35, yt, R_BETON)
        # Lauf B: von w=+1,65 (Zwischenpodest) nach -1,65 (naechste Ebene)
        w1b = LAUF_W1 - (k - 1) * t; w0b = w1b - t; ytb = y0 + hh + k * r
        kbox(netz, B_U[0], B_U[1], w0b, w1b, ytb - 0.35, ytb, R_BETON)
    # Zwischenpodest
    kbox(netz, -2.95, 0.65, 1.65, 2.95, y0 + hh - 0.25, y0 + hh, R_BETON)
    # Podest + Flur der naechsten Ebene (im Kern)
    yn = E[ebene + 1]
    kbox(netz, -2.95, 0.65, -2.95, -1.65, yn - DECKE, yn, R_BETON)
    kbox(netz, 0.65, 2.95, -2.95, 0.65, yn - DECKE, yn, R_BETON)


def kern_innen(netz):
    """Schachtwaende (Aufzug offen, Tueren je Ebene) und Wand zwischen Lauf B und Flur, ueber die ganze Hoehe."""
    for i in range(5):
        kbox(netz, 0.65, 0.85, 0.65, 2.95, E[i], E[i + 1], R_GRAFF[(1 + i) % 4], deckel=(i == 4), boden=False)
        kbox(netz, 0.65, 0.85, -1.65, 0.65, E[i], E[i + 1], R_GRAFF[(2 + i) % 4], deckel=(i == 4), boden=False)
    # Schachtwand zum Flur mit Aufzugtueren
    for i in range(5):
        a = E[i]; b = E[i + 1]
        kbox(netz, 0.85, 1.35, 0.65, 0.85, a, b, R_BETON, deckel=False, boden=False)
        kbox(netz, 2.45, 2.95, 0.65, 0.85, a, b, R_BETON, deckel=False, boden=False)
        kbox(netz, 1.35, 2.45, 0.65, 0.85, a + TUER_H, b, R_BETON, deckel=(i == 4), boden=True)


def kuppelraum(netz):
    """Gelaender um die Treppen- und Schachtoeffnung im Kuppelboden."""
    y0 = E[5]
    pfad = [(-0.70, -1.65), (-2.95, -1.65), (-2.95, 2.95), (2.95, 2.95), (2.95, 0.85), (0.85, 0.85), (0.85, -1.65)]
    for (u0, w0), (u1, w1) in zip(pfad[:-1], pfad[1:]):
        a = welt(u0, w0); b = welt(u1, w1)
        L = float(np.linalg.norm(b - a)); d = (b - a) / L
        nrm = np.array([-d[1], d[0]]) * 0.025
        # Handlauf und Knieleiste
        for (ya, yb_) in ((y0 + 0.97, y0 + 1.03), (y0 + 0.47, y0 + 0.52)):
            quader(netz, [a - nrm, b - nrm, b + nrm, a + nrm], ya, yb_, R_STAHL, kollision=False)
        n_p = max(1, int(L / 1.2))
        for j in range(n_p + 1):
            c = a + (b - a) * j / n_p
            obox(netz, c, d, 0.025, 0.025, y0, y0 + 0.97, R_STAHL, kollision=False, deckel=False, boden=False)
        kol([a - nrm, b - nrm, b + nrm, a + nrm], y0, y0 + 1.03)
    # Paletten auf Etage 1 (wie im Panorama lookout) und im Kuppelraum
    for (cxz, ax, y) in ((LOOK_POS[[0, 2]] + azvec(330) * 1.6, azvec(330), E[1]), (welt(-4.2, 1.5), U, E[5]), (welt(-4.3, 0.2), W, E[5])):
        quader(netz, [cxz + np.array(p) for p in rot2(ax, [(-0.6, -0.4), (0.6, -0.4), (0.6, 0.4), (-0.6, 0.4)])], y, y + 0.14, R_HOLZ)


def rot2(ax, pts):
    a = np.asarray(ax, float); b = np.array([-a[1], a[0]])
    return [a * p[0] + b * p[1] for p in pts]


# ------------------------------------------------------------ fern
def turm_fern(netz):
    aa = np.linspace(0, 2 * np.pi, 25)
    stufen = [(E[0], E[1] - RANDB, 'offen')]
    for i in range(1, 6):
        stufen.append((E[i] - (RANDB if i == 1 else 2.3), E[i] + 0.05, 'band'))
        if i < 5:
            stufen.append((E[i] + 0.05, E[i + 1] - 2.3, 'offen'))
    Q = []; UV = []; S = []; C = []
    for (ya, yb, art) in stufen:
        r = RT + 0.05 if art == 'band' else 7.9
        for i in range(24):
            p0, p1 = winkel_xz(aa[i], r), winkel_xz(aa[i + 1], r)
            rd = np.array([np.cos((aa[i] + aa[i + 1]) / 2), 0, np.sin((aa[i] + aa[i + 1]) / 2)])
            Q.append([P3(p0, ya), P3(p1, ya), P3(p1, yb), P3(p0, yb)]); S.append(rd)
            reg = R_MEMBRAN if art == 'band' else R_BETON
            UV.append(ruv(reg, [0, 2, 2, 0], [0, 0, yb - ya, yb - ya]))
            C.append([1, 1, 1] if art == 'band' else [0.35, 0.35, 0.37])
    netz.quads_flach(np.array(Q), np.array(UV), np.array(C, float), soll=np.array(S, float))
    # Deckenkanten der offenen Geschosse als Ringe (r 7,9 -> 8,39)
    for i in range(1, 6):
        for i2 in range(24):
            p0, p1 = winkel_xz(aa[i2], 7.9), winkel_xz(aa[i2 + 1], 7.9); q0, q1 = winkel_xz(aa[i2], RT + 0.05), winkel_xz(aa[i2 + 1], RT + 0.05)
            yo_, yu_ = E[i] + 0.05, E[i] - (RANDB if i == 1 else 2.3)
            netz.quads_flach(np.array([[P3(p0, yo_), P3(p1, yo_), P3(q1, yo_), P3(q0, yo_)],
                                       [P3(p0, yu_), P3(p1, yu_), P3(q1, yu_), P3(q0, yu_)]]),
                             np.array([ruv(R_MEMBRAN, [0, 1, 1, 0], [0, 0, .4, .4])] * 2), soll=np.array([[0, 1, 0], [0, -1, 0]], float))


# ------------------------------------------------------------ Dach: Holzzaun
DACH_POLY = [[-47.78, -134.74], [-66.7, -122.36], [-54.09, -103.06], [-42.65, -110.54], [-38.32, -103.93], [-28.25, -110.48],
             [-32.59, -117.12], [-30.17, -118.7], [-26.93, -120.81], [-2.98, -136.48], [-15.64, -155.76], [-34.53, -143.41],
             [-36.48, -146.38], [-49.71, -137.69]]   # LoD2 TJbWqZ2w Dach y 101,16
ZAUN_EIN = 1.5   # Zaun steht ~1,5 m innerhalb der Dachkante (teufelsberg_roof: Kamera 1 m vor dem Zaun, dahinter Dachrand)
HINDERNIS = [((-38.74, -135.47), RT + 0.8), ((-50.28, -118.75), 8.36 + 0.6), ((-19.05, -139.23), 8.30 + 0.6)]


def zaun_stuecke():
    P = np.array(DACH_POLY); n = len(P)
    # Polygon-Umlaufsinn -> Innenrichtung
    fl = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    st = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        L = float(np.linalg.norm(b - a)); d = (b - a) / L
        innen = np.array([-d[1], d[0]]) * (1 if fl > 0 else -1)
        a2 = a + innen * ZAUN_EIN; b2 = b + innen * ZAUN_EIN
        m = int(max(1, round(L / 1.2)))
        for j in range(m):
            p = a2 + (b2 - a2) * (j + 0.5) / m
            if any(np.linalg.norm(p - np.array(c)) < r for c, r in HINDERNIS):
                continue
            if j == 0 or j == m - 1:
                if L < 2.5:
                    continue
            st.append((p, d, L / m, innen))
    return st


def zaun(netz, rng, cam):
    """Holzzaun aus Paletten (h 1,15 m) entlang der Dachkante; nahe der Panorama-Kamera eigenes Atlasfeld R_ZAUN."""
    st = zaun_stuecke()
    proj = []   # Stuecke mit Bild aus teufelsberg_roof
    for (p, d, L, innen) in st:
        dist = np.linalg.norm(p - cam[[0, 2]])
        if dist < 22 and (cam[[0, 2]] - p) @ innen > 0:
            proj.append((dist, p, d, L, innen))
    proj.sort(key=lambda t: t[0])
    proj = proj[:24]
    # Reihenfolge entlang des Zauns fuer zusammenhaengende Bildstreifen
    zuord = {}
    s = 0.0
    for (dist, p, d, L, innen) in sorted(proj, key=lambda t: (round(float(np.arctan2(*(t[1] - cam[[0, 2]]))), 1))):
        zuord[(round(p[0], 3), round(p[1], 3))] = (s, s + L); s += L
    ges = max(s, 1e-6)
    info = []
    for (p, d, L, innen) in st:
        h = 1.15 + rng.uniform(-0.08, 0.06)
        dd = d.copy()
        e = [p - dd * L / 2 - innen * 0.06, p + dd * L / 2 - innen * 0.06, p + dd * L / 2 + innen * 0.06, p - dd * L / 2 + innen * 0.06]
        y0 = 101.16
        key = (round(p[0], 3), round(p[1], 3))
        Q = []; UV = []; S = []
        for i in range(4):
            a, b = e[i], e[(i + 1) % 4]
            mid = (a + b) / 2 - p
            Q.append([P3(a, y0), P3(b, y0), P3(b, y0 + h), P3(a, y0 + h)]); S.append([mid[0], 0, mid[1]])
            LL = float(np.linalg.norm(b - a))
            if key in zuord and mid @ innen > 0:
                s0, s1 = zuord[key]
                x0, yy0, x1, yy1 = R_ZAUN
                # Innenseite: Kante e[2]->e[3] laeuft gegen d; s0 bei e[3]
                uu = [s1, s0, s0, s1]
                UV.append(np.stack([(x0 + np.array(uu) / ges * (x1 - x0)) / TEX, (yy1 - np.array([0, 0, h, h]) / 1.25 * (yy1 - yy0)) / TEX], -1))
                info.append(dict(a=[round(float(b[0]), 3), round(float(b[1]), 3)], b=[round(float(a[0]), 3), round(float(a[1]), 3)], s0=s0, s1=s1, h=h))
            else:
                o = rng.uniform(0, 10)
                UV.append(ruv(R_ZAUN2, [o, o + LL, o + LL, o], [0, 0, h, h]))
        Q.append([P3(x, y0 + h) for x in e]); S.append([0, 1, 0]); UV.append(ruv(R_HOLZ, [0, 1, 1, 0], [0, 0, .12, .12]))
        netz.quads_flach(np.array(Q), np.array(UV), soll=np.array(S, float))
        kol(e, y0, y0 + h)
    return info, ges


# ------------------------------------------------------------ Texturen
LOOK_POS = None


def tex_bauen(zaun_info, zaun_ges):
    from PIL import Image
    A = np.zeros((TEX, TEX, 3), np.float32)
    rau = np.full((TEX, TEX), 0.85, np.float32)
    hgt = np.zeros((TEX, TEX), np.float32)

    def gen(reg, farbe, var, seed, skala=40, r=0.85, hs=0.5):
        x0, y0, x1, y1 = reg
        n1 = rauschen(y1 - y0, x1 - x0, skala, seed); n2 = rauschen(y1 - y0, x1 - x0, 8, seed + 1, okt=2)
        c = np.array(farbe, np.float32)[None, None] * (1 - var + 2 * var * (0.7 * n1 + 0.3 * n2))[..., None]
        A[y0:y1, x0:x1] = c; rau[y0:y1, x0:x1] = r; hgt[y0:y1, x0:x1] = (0.6 * n2 + 0.4 * n1) * hs
        return n1
    # generische Bereiche
    gen(R_BETON, (0.50, 0.49, 0.46), 0.22, 101, 60)
    n = gen(R_STAHL, (0.36, 0.40, 0.44), 0.18, 102, 20, r=0.6)
    x0, y0, x1, y1 = R_STAHL
    rost = rauschen(y1 - y0, x1 - x0, 10, 103) > 0.62
    A[y0:y1, x0:x1][rost] = A[y0:y1, x0:x1][rost] * 0.5 + np.array([0.42, 0.22, 0.12]) * 0.5
    gen(R_HOLZ, (0.36, 0.29, 0.22), 0.25, 104, 12, r=0.9)
    x0, y0, x1, y1 = R_HOLZ
    for k in range(0, y1 - y0, 21):
        A[y0 + k:y0 + k + 3, x0:x1] *= 0.45; hgt[y0 + k:y0 + k + 3, x0:x1] = 0
    gen(R_MEMBRAN, (0.86, 0.85, 0.80), 0.15, 105, 50, r=0.75)
    gen(R_ZAUN2, (0.37, 0.30, 0.23), 0.25, 106, 12, r=0.9)
    x0, y0, x1, y1 = R_ZAUN2
    for k in range(0, y1 - y0, 13):
        A[y0 + k:y0 + k + 2, x0:x1] *= 0.4
    # Geteilte Fassung: keine Projektion der Panoramen (Graffiti und Wandbilder sind Werke Dritter). Kern, Collage,
    # Boden, Decke, Planen, Aussenband und Zaun behalten ihre Grundierung, die Bruestung wird schlichter Beton (wie R_BETON).
    for reg in R_KERN1 + R_KERN0 + R_GRAFF:
        gen(reg, (0.62, 0.61, 0.58), 0.2, 110 + reg[0] + reg[1], 50)
    gen(R_BODEN, (0.52, 0.51, 0.49), 0.25, 120, 50)
    gen(R_DECKE, (0.44, 0.42, 0.38), 0.25, 121, 60)
    gen(R_BRUEST, (0.50, 0.49, 0.46), 0.25, 122, 30)
    gen(R_PLANE, (0.80, 0.77, 0.68), 0.15, 123, 40, r=0.8)
    gen(R_BAND, (0.86, 0.85, 0.80), 0.12, 124, 40, r=0.75)
    gen(R_ZAUN, (0.37, 0.30, 0.23), 0.25, 125, 12, r=0.9)
    x0, y0, x1, y1 = R_ZAUN
    for k in range(0, y1 - y0, 13):   # Bretter wie R_ZAUN2
        A[y0 + k:y0 + k + 2, x0:x1] *= 0.4
    # Regenfahnen (A11): unter Decken- und Kuppelring auf den Aussenbaendern, unter den Bruestungen auf den Stirnseiten,
    # schwach auf allem Beton. Senkrechte Streifen, oben kraeftig, nach unten auslaufend.
    def fahnen(reg, n, staerke, oben_zeilen=None, laenge=(0.3, 1.0), breite=(1, 4), seed=0):
        x0, y0, x1, y1 = reg
        h, w = y1 - y0, x1 - x0
        f = np.zeros((h, w), np.float32); rr = np.random.default_rng(seed)
        for _ in range(n):
            x = rr.integers(0, w); bw = rr.integers(*breite)
            ys = rr.integers(0, max(1, oben_zeilen if oben_zeilen else h // 2))
            L = max(4, int(rr.uniform(*laenge) * (h - ys)))
            prof = (np.linspace(1, 0, L) ** 1.3) * rr.uniform(0.4, 1.0)
            ye = min(h, ys + L)
            f[ys:ye, x:x + bw] = np.maximum(f[ys:ye, x:x + bw], prof[:ye - ys, None])
        f = np.asarray(Image.fromarray(f).resize((max(1, w // 2), max(1, h // 2)), Image.BILINEAR).resize((w, h), Image.BILINEAR))
        A[y0:y1, x0:x1] *= (1 - staerke * f)[..., None]
        A[y0:y1, x0:x1] += (staerke * 0.25 * f)[..., None] * np.array([0.10, 0.08, 0.04], np.float32)   # braeunlich
    fahnen(R_BAND, 520, 0.42, oben_zeilen=6, laenge=(0.2, 0.9), seed=150)       # Aussenband unter dem Deckenring
    fahnen(R_MEMBRAN, 160, 0.30, oben_zeilen=8, seed=151)
    fahnen(R_PLANE, 220, 0.25, oben_zeilen=10, seed=152)
    x0, y0, x1, y1 = R_BETON
    fahnen((x0, y1 - 52, x1, y1), 260, 0.45, oben_zeilen=3, laenge=(0.4, 1.0), seed=153)   # Stirnseite (0..0,6 m) unter der Bruestung
    fahnen((x0, y0, x1, y1 - 52), 180, 0.22, laenge=(0.2, 0.7), seed=154)
    fahnen(R_BRUEST, 300, 0.30, oben_zeilen=4, seed=155)
    rau[y0:y1, x0:x1] = np.maximum(rau[y0:y1, x0:x1], 0.93)     # Beton matt (kein Glanz am Kuppelring)
    # Normalen, ORM
    hgt += rauschen(TEX, TEX, 6, 140, okt=2) * 0.25
    nrm = normal_aus_hoehe(hgt, 1.5)
    orm = np.stack([np.ones_like(rau), rau, np.zeros_like(rau)], -1)
    x0, y0, x1, y1 = R_STAHL
    orm[y0:y1, x0:x1, 2] = 0.0
    jpg(OUT + '/turm_farbe.jpg', A, 90); jpg(OUT + '/turm_normal.jpg', nrm, 90); jpg(OUT + '/turm_orm.jpg', orm, 90)


# ------------------------------------------------------------ Hauptteil
ROOF_POS = np.array([-20.3, 102.76, -128.2]); ROOF_VERSATZ = 8.3
LOOK_VERSATZ = -149.0


def main():
    global LOOK_POS
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(42)
    lp = np.array([CX, CZ]) + azvec(330.0) * 5.4   # 2,2 m vor der Kernwand (Pfosten-Fit 5,4-5,8, Kernbreite 4,9)
    LOOK_POS = np.array([lp[0], E[1] + 1.40, lp[1]])
    fern = Netz('turm_fern'); mittel = Netz('turm_mittel')
    treppe_n = Netz('turm_nah_treppe'); kern_n = Netz('turm_nah_kern'); kuppel_n = Netz('turm_nah_kuppelraum')
    zaun_n = Netz('zaun')
    turm_fern(fern)
    KOL.clear()
    for ebene in range(5):
        kern_aussen(mittel, ebene)
    for ebene in range(1, 6):
        decke(mittel, ebene)
        balken(mittel, ebene, 0.9 if ebene == 1 else 0.45)
        bruestung(mittel, ebene)
        aussenband(mittel, ebene, rng)
    for ebene in range(5):
        stuetzen(mittel, ebene)
    for ebene in range(1, 5):
        planen(mittel, ebene, rng, auslassen=[(330.0, 28.0)] if ebene == 1 else None)
    for ebene in range(5):
        treppe(treppe_n, ebene)
    kern_innen(kern_n)
    kuppelraum(kuppel_n)
    # Sockelringe der Radome (Stahlring auf der Kuppelbasis, radome.glb) als Prismen
    try:
        for kk in json.load(open(OUT + '/kugeln.json')):
            c = kk['mitte']; R_ = kk['radius']; y0 = kk['unten_y']; y1 = kk['info']['sockelring'][1]
            yc = (y1 - c[1]) / R_; rc = R_ * math.sqrt(max(0, 1 - yc * yc))
            aa = np.linspace(0, 2 * np.pi, 33)
            for i in range(32):
                pts = [(c[0] + r_ * np.cos(a_), c[2] + r_ * np.sin(a_)) for r_, a_ in ((rc - 0.12, aa[i]), (rc - 0.12, aa[i + 1]), (rc + 0.10, aa[i + 1]), (rc + 0.10, aa[i]))]
                kol(pts, y0, y1)
    except Exception as e:
        print('Sockelringe fehlen', e)
    kol_turm = list(KOL)
    KOL.clear()
    zinfo, zges = zaun(zaun_n, rng, ROOF_POS)
    kol_dach = list(KOL)
    tex_bauen(zinfo, zges)
    mats = {'*': material('turm', rau=0.85)}
    g1 = glb_schreiben(OUT + '/turm.glb', [fern, mittel, treppe_n, kern_n, kuppel_n], mats,
                       extras=dict(hinweis='Texturen station/turm_farbe.jpg, turm_normal.jpg (OpenGL), turm_orm.jpg; COLOR_0 = Faktor; UV glTF (v=0 oben, ohne flipY). turm_nah_* zusaetzlich zu turm_mittel nur bis 80 m.'))
    g2 = glb_schreiben(OUT + '/dach.glb', [zaun_n], {'*': material('turm', rau=0.9)},
                       extras=dict(hinweis='Texturen wie turm.glb (turm_*.jpg)'))
    alle = kol_turm + kol_dach
    json.dump(alle, open(OUT + '/turm_kollision.json', 'w'), separators=(',', ':'))
    zaehl = {n.name: n.ntri for n in (fern, mittel, treppe_n, kern_n, kuppel_n, zaun_n)}
    print(json.dumps(zaehl)); print('turm.glb', g1, 'dach.glb', g2, 'Prismen', len(alle))
    # station.json
    kuppelraum_start = np.array([CX, CZ]) + azvec(240.0) * 4.6
    etage_start = LOOK_POS
    hh = HG / 2
    st = dict(
        hinweis='Spielkoordinaten Teufelsberg (x = E - 380600, z = 5817750 - N, y = NHN - 30,6). Azimut = Grad von Nord im Uhrzeigersinn. '
                'turm_nah_* zusaetzlich zu turm_mittel bis 80 m, turm_mittel bis ~400 m, danach turm_fern. Kollision: turm_kollision.json (Turm + Dachzaun) '
                'und kugeln.json (Radome). Planen und herabhaengende Membranfetzen sind weich (keine Kollision).',
        turm=dict(achse=[CX, CZ], radius=RT, dach_y=E[0], kuppelboden_y=E[5], quelle_radius='LoD2 DEBE04YY50003TaW Teil U10EOy (Durchmesser 16,68 m)',
                  achse_quelle='Kugelmitte Turmkuppel aus Laser-DOM1 (LoD2-Grundriss-Mitte liegt 0,66 m daneben: -38,44/-134,89)'),
        etagen=[dict(name=nm, boden_y=E[i], decke_unten_y=round(E[i + 1] - DECKE, 3) if i < 5 else None,
                     lichte_hoehe=round(E[i + 1] - DECKE - E[i], 3) if i < 5 else None)
                for i, nm in enumerate(['Dachebene (offen, Stuetzen)', 'Etage 1 (lookout)', 'Etage 2', 'Etage 3', 'Etage 4', 'Kuppelraum'])],
        kern=dict(mitte=[CX, CZ], kante_aussen=2 * K, wand=K - KI, achse_u_az=60.0, achse_w_az=330.0,
                  tueren=[dict(flaeche_az=150.0, u=[0.1, 1.3], hoehe=TUER_H, hinweis='je Ebene; Dachebene = Zugang vom Hauptdach (Flaggenwand)'),
                          dict(flaeche_az=60.0, w=[-1.2, -0.1], hoehe=TUER_H, hinweis='je Ebene, in den Flur vor dem Aufzug')]),
        treppe=dict(art='zweilaeufig gegenlaeufig', stufen_je_lauf=STUFEN, steigung=round(hh / STUFEN, 4), auftritt=round(3.3 / 13, 4),
                    lauf_a_u=list(A_U), lauf_b_u=list(B_U), lauf_w=[LAUF_W0, LAUF_W1], laufbreite=1.35, treppenauge=0.90,
                    lichte_hoehe=round(HG - DECKE, 3), podest_w=[-2.95, -1.65], zwischenpodest_w=[1.65, 2.95],
                    auge_ecken_xz=[list(map(lambda v: round(float(v), 3), welt(u, w))) for u, w in ((-1.6, -1.65), (-0.7, -1.65), (-0.7, 1.65), (-1.6, 1.65))]),
        aufzug=dict(schacht_u=[0.85, 2.95], schacht_w=[0.85, 2.95], innen_m=[2.1, 2.1], offen=True, von_y=E[0], bis_y=E[5],
                    ecken_xz=[list(map(lambda v: round(float(v), 3), welt(u, w))) for u, w in ((0.85, 0.85), (2.95, 0.85), (2.95, 2.95), (0.85, 2.95))],
                    tuer_u=[1.35, 2.45], tuer_hoehe=TUER_H),
        kuppelloch=None,
        panoramen=dict(
            teufelsberg_lookout=dict(pos=[round(float(v), 3) for v in LOOK_POS], versatz_grad=LOOK_VERSATZ,
                                     hinweis='x_pano = (az_wahr + versatz)/360*Breite; aus GPS (4,1 m vom Turm), Kernwand hinter der Kamera und den Dachkuppeln im Bild'),
            teufelsberg_roof=dict(pos=[round(float(v), 3) for v in ROOF_POS], versatz_grad=ROOF_VERSATZ,
                                  hinweis='GPS Poly Haven; Richtung aus Turm, West-, Ost- und Britenkuppel (Abweichung < 1 Grad)')),
        startpunkte_innen=dict(
            kuppelraum=[round(float(kuppelraum_start[0]), 2), round(E[5] + 1.0, 2), round(float(kuppelraum_start[1]), 2), 150.0],
            turmetage=[round(float(etage_start[0]), 2), round(E[1] + 1.0, 2), round(float(etage_start[2]), 2), 330.0],
            treppenhaus_dach=[round(float(welt(0.7, -4.6)[0]), 2), round(E[0] + 1.0, 2), round(float(welt(0.7, -4.6)[1]), 2), 330.0]),
        startpunkte_hinweis='[x, y, z, richtung]; y = Boden + 1,0 m, richtung = Azimut',
        materialien=dict(turm='turm_farbe.jpg, turm_normal.jpg, turm_orm.jpg (turm.glb, dach.glb)',
                         radom='radom_farbe.jpg, radom_normal.jpg, radom_orm.jpg (radome.glb)'),
        dreiecke=zaehl,
    )
    try:
        kg = json.load(open(OUT + '/kugeln.json'))
        t = [k for k in kg if k['name'] == 'turm'][0]
        st['kuppelloch'] = dict(t['info']['loch'], kugel='turm')
    except Exception as e:
        print('kugeln.json fehlt?', e)
    json.dump(st, open(OUT + '/station.json', 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
