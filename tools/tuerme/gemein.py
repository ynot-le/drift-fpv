# Gemeinsame Hilfen für den Baustein Türme (Cinque Torri). Koordinaten: EPSG:25832 (E, N, H über Meer) bis zum Schluss,
# erst beim Schreiben der Spieldateien in Spielkoordinaten nach ~/drift/roh/cinque/RAHMEN.json.
import json, numpy as np
from scipy.ndimage import map_coordinates
from scipy.sparse import lil_matrix, csr_matrix
from scipy.sparse.linalg import spsolve

# Gipfel der fünf Türme im LiDAR-DTM (MASE 2009/2010, EPSG:25832) und die Namen aus OpenStreetMap
TUERME = [
    ('grande', 'Torre Grande', 734123.8, 5155116.2, 2361.7),
    ('seconda', 'Torre Seconda', 734142.2, 5155198.2, 2308.6),     # Torre Romana, Torre Lusy, Torre del Barancio
    ('latina', 'Torre Latina', 734040.8, 5155209.8, 2294.4),
    ('quarta', 'Torre Quarta', 734083.2, 5155272.8, 2269.7),        # Quarta Alta, Quarta Bassa
    ('inglese', 'Torre Inglese', 734047.8, 5155317.2, 2269.2),
]
# Arbeitsgebiet (0,5-m-Gitter) um die Türme
GEBIET = dict(E0=733940.0, E1=734260.0, N0=5155000.0, N1=5155420.0, zelle=0.5)


def einpassung_laden(pfad):
    return json.load(open(pfad))


def scan_nach_utm(e, v):
    """Scan-Ecken (x, y, z) -> (E, N, H) nach einpassung.json."""
    co, si, s = np.cos(e['th']), np.sin(e['th']), e['s']
    dx, dy = (v[:, 0] - e['xm']) * s, (v[:, 1] - e['ym']) * s
    return np.stack([co * dx - si * dy + e['tE'], si * dx + co * dy + e['tN'], (v[:, 2] - e['zm']) * s + e['tH']], 1)


class Gitter:
    """Regelmäßiges Gitter: Zeile 0 = Norden (N1), Spalte 0 = Westen (E0), Zellmitten."""
    def __init__(self, E0, E1, N0, N1, zelle):
        self.E0, self.E1, self.N0, self.N1, self.z = E0, E1, N0, N1, zelle
        self.W, self.H = int(round((E1 - E0) / zelle)), int(round((N1 - N0) / zelle))

    def mitten(self):
        E = self.E0 + (np.arange(self.W) + .5) * self.z
        N = self.N1 - (np.arange(self.H) + .5) * self.z
        return np.meshgrid(E, N)

    def index(self, E, N):
        return (self.N1 - N) / self.z - .5, (E - self.E0) / self.z - .5   # Zeile, Spalte (gebrochen)

    def abfragen(self, R, E, N, order=1, cval=np.nan):
        r, c = self.index(E, N)
        return map_coordinates(R, [r, c], order=order, mode='nearest' if cval is None else 'constant', cval=0 if cval is None else cval)


def laplace_fuellen(h, maske):
    """Füllt h in maske harmonisch (Laplace, Randwerte aus der Umgebung)."""
    H, W = h.shape
    idx = -np.ones(h.shape, dtype=np.int64)
    pos = np.argwhere(maske)
    idx[maske] = np.arange(len(pos))
    A = lil_matrix((len(pos), len(pos)))
    b = np.zeros(len(pos))
    for k, (r, c) in enumerate(pos):
        n = 0
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            rr, cc = r + dr, c + dc
            if rr < 0 or cc < 0 or rr >= H or cc >= W:
                continue
            n += 1
            if maske[rr, cc]:
                A[k, idx[rr, cc]] = -1
            else:
                b[k] += h[rr, cc]
        A[k, k] = n
    x = spsolve(csr_matrix(A), b)
    aus = h.copy()
    aus[maske] = x
    return aus


def raster_oben(P, F, gitter, n=6):
    """Oberseite (größte Höhe) und Unterseite eines Dreiecksnetzes je Gitterzelle. P (k,3) E,N,H; F (m,3)."""
    ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
    B = np.array([[i / n, j / n, 1 - i / n - j / n] for i, j in ij], dtype=np.float64)
    oben = np.full(gitter.H * gitter.W, -np.inf); unten = np.full(gitter.H * gitter.W, np.inf)
    for s in range(0, len(F), 100000):
        Q = np.einsum('pk,fkc->fpc', B, P[F[s:s + 100000]]).reshape(-1, 3)
        r = np.floor((gitter.N1 - Q[:, 1]) / gitter.z).astype(np.int64); c = np.floor((Q[:, 0] - gitter.E0) / gitter.z).astype(np.int64)
        ok = (r >= 0) & (c >= 0) & (r < gitter.H) & (c < gitter.W)
        k = r[ok] * gitter.W + c[ok]
        np.maximum.at(oben, k, Q[ok, 2]); np.minimum.at(unten, k, Q[ok, 2])
    oben = oben.reshape(gitter.H, gitter.W); unten = unten.reshape(gitter.H, gitter.W)
    oben[~np.isfinite(oben)] = np.nan; unten[~np.isfinite(unten)] = np.nan
    return oben, unten


# ---------------------------------------------------------------- Netz einer Stufe mit Schürze (alle Türme zusammen), Spielkoordinaten
E0S, N0S, H0S = 732600.0, 5154900.0, 2100.0          # RAHMEN.json: x = E − E0S, y = H − H0S, z = N0S − N


def boden_laden(A):
    bg = np.load(f'{A}/boden_g.npz')
    g = Gitter(*(float(bg[k]) for k in ('E0', 'E1', 'N0', 'N1', 'zelle')))
    return g, bg['G'], float(bg['C']), float(bg['SCHUERZE']), bg


def gelaende_spiel(pfad):
    """hoehe.bin des Spiels (docs/VERTRAG-cinque.md, beide Blöcke) -> Funktion y(x, z) in Spielkoordinaten, bilinear im feinsten Block, der den
    Punkt enthält (das Netz der feinsten Stufe weicht davon bis rund 0,6 m ab, src/gelaende.js)."""
    b = open(pfad, 'rb').read(); ab = 0; bl = []
    while ab + 32 <= len(b) and b[ab:ab + 4] == b'HOEH':
        w, h = np.frombuffer(b[ab + 4:ab + 12], '<u4'); x0, z0, s, v, k = np.frombuffer(b[ab + 12:ab + 32], '<f4')
        q = np.cumsum(np.frombuffer(b[ab + 32:ab + 32 + w * h * 2], '<u2').reshape(h, w).astype(np.int64), axis=0) % 65536
        bl.append(dict(x0=float(x0), z0=float(z0), s=float(s), y=q.astype(np.float32) * np.float32(k) + np.float32(v))); ab += 32 + w * h * 2
    bl.sort(key=lambda e: e['s'])
    def hoehe(x, z):
        x, z = np.asarray(x, np.float64), np.asarray(z, np.float64); aus = np.full(x.shape, np.nan)
        for e in bl:
            fx, fz = (x - e['x0']) / e['s'], (z - e['z0']) / e['s']; H, W = e['y'].shape
            m = np.isnan(aus) & (fx >= 0) & (fz >= 0) & (fx <= W - 1) & (fz <= H - 1)
            if m.any(): aus[m] = map_coordinates(e['y'], [fz[m], fx[m]], order=1, mode='nearest')
        return aus
    return hoehe


def hoehe_bin(A):
    """Gelände des Spiels für den Auslauf der Schürze: HOEHE_BIN oder die hoehe.bin, die gelaende_absenken.py gebaut hat (= assets/cinque/boden/hoehe.bin)."""
    import os
    return os.environ.get('HOEHE_BIN') or f'{A}/hoehe_bau/neu/boden/hoehe.bin'


# Schürze mit Auslauf (Nachbesserung 24.12., Prüfung CT-05). Vorher hing an jedem offenen Rand nahe am Boden ein senkrechter Vorhang bis G − 3 m mit
# der Farbe der Randkante (senkrecht gestreckt), über dem Gelände im Median 0,4 m, an Rinnen bis 1,8 m sichtbar, oben mit der harten Schnittkante.
# Jetzt setzt die Schürze die Fläche des Scans am Rand fort (in der Ebene des Randdreiecks nach außen, mindestens STEIL° unter der Waagrechten,
# höchstens WEIT m nach außen), bis sie UNTER m unter dem Gelände des Spiels steckt; von dort geht sie senkrecht bis TIEF m unter das Gelände
# (deckt die gröberen Geländestufen). Wände laufen so senkrecht weiter, flache Ränder (Schutt, Simse am Fuß) als Böschung ins Gelände.
# Die Richtungen sind entlang der Randkette GLAETTEN-mal mit den Nachbarn gemittelt, fast gleiche Ecken zusammengelegt und an verdrehten Bändern
# weiter gemittelt, bis sich keine Enden mehr kreuzen (gegen Keile und Falten an Splittern des Schnitts und in Innenecken).
BODENRAND, STEIL, WEIT, UNTER, TIEF, GLAETTEN = 2.5, 35.0, 1.5, .5, 3.0, 4


def auslauf(P, F, G_an, T_an, steil=STEIL, weit=WEIT, unter=UNTER, tief=TIEF, glatt=True):
    """Schürze mit Auslauf an den offenen Rändern nahe am Boden. P (n,3) Blender-Koordinaten (X = E − E0S, Y = N − N0S, Z = H − H0S),
    F (m,3) außen gegen den Uhrzeigersinn; G_an(X, Y), T_an(X, Y) -> Z (Boden ohne Türme, Gelände des Spiels).
    Rückgabe: kanten (k,2) Randkanten (a, b) wie im Dreieck, ecke (k,2) Platz von a, b in rv, kf (k,) Dreieck je Kante, kpos (k,2) Lage von a, b
    im Dreieck, rv (r,) Randecken, mitte (r,3) Ende des Auslaufs, unten (r,3) Fuß unter dem Gelände, richtung (r,3), weg (r,) Länge des Auslaufs.
    glatt=False: Richtungen ungeglättet und nichts entfaltet (für die Kollision: zusammengelegte Enden ergäben dort Schnitte mit Stichen, die
    polygonize nicht schließt; der sichtbare Teil über dem Gelände weicht dadurch nur um Zentimeter ab)."""
    ka = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); kc = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
    kf = np.concatenate([np.arange(len(F))] * 3); kp = np.concatenate([np.tile([0, 1], (len(F), 1)), np.tile([1, 2], (len(F), 1)), np.tile([2, 0], (len(F), 1))])
    sk = np.sort(ka, 1); _, inv, cnt = np.unique(sk, axis=0, return_inverse=True, return_counts=True)
    r = cnt[inv.ravel()] == 1
    rk, rc, rf, rp = ka[r], kc[r], kf[r], kp[r]
    hoch = P[rk, 2] - G_an(P[rk, 0].ravel(), P[rk, 1].ravel()).reshape(-1, 2)
    b = (hoch < BODENRAND).all(1); rk, rc, rf, rp = rk[b], rc[b], rf[b], rp[b]
    pa, pb, pc = P[rk[:, 0]], P[rk[:, 1]], P[rc]
    e = pb - pa; el = np.linalg.norm(e, axis=1); eh = e / np.maximum(el, 1e-9)[:, None]
    w = pc - pa; wp = w - np.einsum('ij,ij->i', w, eh)[:, None] * eh
    aus_e = -wp / np.maximum(np.linalg.norm(wp, axis=1), 1e-9)[:, None]                 # in der Ebene des Randdreiecks nach außen
    re = np.stack([e[:, 1], -e[:, 0], np.zeros(len(e))], 1); re /= np.maximum(np.linalg.norm(re, axis=1), 1e-9)[:, None]   # waagrecht nach außen
    rv, ecke = np.unique(rk.ravel(), return_inverse=True); ecke = ecke.reshape(-1, 2)
    d = np.zeros((len(rv), 3)); rr = np.zeros((len(rv), 3))
    for k in (0, 1): np.add.at(d, ecke[:, k], aus_e * el[:, None]); np.add.at(rr, ecke[:, k], re * el[:, None])
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; rr /= np.maximum(np.linalg.norm(rr, axis=1), 1e-9)[:, None]
    # Richtungen entlang der Randkette glätten (rund ±1 m): Am Schnitt liegen Splitter und Zickzack aus fast gleichen Ecken, deren Richtungen
    # weit auseinandergehen; ungeglättet falten sich die Bänder dort und stehen als Spitzen aus dem Gelände (Blick w5 am Fuß der Torre Inglese)
    from scipy.sparse import coo_matrix
    nb = coo_matrix((np.ones(2 * len(ecke)), (np.r_[ecke[:, 0], ecke[:, 1]], np.r_[ecke[:, 1], ecke[:, 0]])), shape=(len(rv), len(rv))).tocsr()
    for _ in range(GLAETTEN if glatt else 0):
        d = 2 * d + nb @ d; d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        rr = 2 * rr + nb @ rr; rr /= np.maximum(np.linalg.norm(rr, axis=1), 1e-9)[:, None]
    # Ecken, die fast auf einem Punkt liegen (unter 2 cm, Zickzack am Schnitt), bekommen dieselbe Richtung: sonst stünde zwischen ihnen ein Keil
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    paare = cKDTree(P[rv]).query_pairs(.02, output_type='ndarray')
    grp = connected_components(coo_matrix((np.ones(len(paare)), (paare[:, 0], paare[:, 1])), shape=(len(rv), len(rv))), directed=False)[1] if len(paare) else np.arange(len(rv))
    def schweissen(a_):
        m_ = np.zeros((grp.max() + 1, 3)); np.add.at(m_, grp, a_); return m_[grp] / np.maximum(np.linalg.norm(m_[grp], axis=1), 1e-9)[:, None]
    if glatt: d, rr = schweissen(d), schweissen(rr)
    # Länge: bis UNTER unter dem Gelände, höchstens WEIT waagrecht (und 4 m). Fällt das Gelände steiler ab, als der Auslauf geneigt ist, wird er
    # steiler (55°, 70°, senkrecht), bis er das Gelände innerhalb WEIT erreicht – sonst bliebe ein Sims über dem Hang mit einer Stufe am Ende
    s = np.arange(.05, 4.0001, .05)
    def marsch(d):
        hor = np.linalg.norm(d[:, :2], axis=1); smax = np.minimum(4.0, weit / np.maximum(hor, 1e-3))
        Q = P[rv][:, None, :] + s[None, :, None] * d[:, None, :]
        ok = (Q[..., 2] <= T_an(Q[..., 0], Q[..., 1]) - unter) & (s[None, :] <= smax[:, None] + 1e-9)
        return ok.any(1), np.where(ok.any(1), s[np.argmax(ok, 1)], smax)
    def ende(d0):
        d = d0.copy(); h = d[:, :2].copy(); hl = np.linalg.norm(h, axis=1)
        rueck = np.einsum('ij,ij->i', h, rr[:, :2]) <= 0                                 # zeigt waagrecht nach innen: waagrechte Außenrichtung nehmen
        hh = np.where((hl[:, None] > 1e-6) & ~rueck[:, None], h / np.maximum(hl, 1e-9)[:, None], rr[:, :2])
        winkel = np.degrees(np.arctan2(-d[:, 2], np.where(rueck, 0., hl)))
        flach = rueck | (winkel < steil)
        d[flach] = np.concatenate([np.cos(np.radians(steil)) * hh[flach], -np.full((flach.sum(), 1), np.sin(np.radians(steil)))], 1)
        hat, weg = marsch(d)
        hd = d[:, :2] / np.maximum(np.linalg.norm(d[:, :2], axis=1), 1e-9)[:, None]; senk = np.linalg.norm(d[:, :2], axis=1) < 1e-6; hd[senk] = rr[senk, :2]
        for w_ in (55.0, 70.0, 90.0):
            if hat.all(): break
            dn = np.concatenate([np.cos(np.radians(w_)) * hd, -np.full((len(hd), 1), np.sin(np.radians(w_)))], 1)
            neu = ~hat & (np.degrees(np.arctan2(-d[:, 2], np.linalg.norm(d[:, :2], axis=1))) < w_)
            h2, w2 = marsch(dn)
            nimm = neu & h2; d[nimm], weg[nimm], hat[nimm] = dn[nimm], w2[nimm], True
        mitte = P[rv] + weg[:, None] * d
        mitte[:, 2] = np.minimum(mitte[:, 2], T_an(mitte[:, 0], mitte[:, 1]) - unter)   # erreicht der Auslauf das Gelände nicht: Ende hinunterziehen
        return d, hat, weg, mitte
    # verdreht: Enden des Auslaufs einer Kante in umgekehrter Reihenfolge (Innenecken, Zickzack) oder Keil an einer sehr kurzen Kante (Enden über 5 cm
    # auseinander). Dort die Richtungen mit den Nachbarn weiter mitteln, bis sich nichts mehr kreuzt (höchstens 40 Runden)
    def verdreht(mitte):
        dm = mitte[ecke[:, 1]] - mitte[ecke[:, 0]]
        return ((el > .01) & (np.einsum('ij,ij->i', dm[:, :2], e[:, :2]) < 0)) | ((el <= .01) & (np.linalg.norm(dm, axis=1) > .05))
    dd, hat, weg, mitte = ende(d); runden = 0
    for runden in range(40 if glatt else 0):
        g_ = verdreht(mitte)
        if not g_.any(): break
        v_ = np.unique(ecke[g_].ravel()); nd = nb @ d
        d = d.copy(); d[v_] = d[v_] + nd[v_]; d = schweissen(d)
        dd, hat, weg, mitte = ende(d)
    # Was dann noch verdreht ist (Stufen im Gelände, spitze Innenecken): beide Enden auf ihre Mitte legen, das Band wird zum Dreieck
    zusammen = 0
    for _ in range(40 if glatt else 0):
        g_ = verdreht(mitte)
        if not g_.any(): break
        zusammen += int(g_.sum()); ia_, ib_ = ecke[g_, 0], ecke[g_, 1]; mm_ = (mitte[ia_] + mitte[ib_]) / 2; mitte[ia_] = mm_; mitte[ib_] = mm_
        mitte[:, 2] = np.minimum(mitte[:, 2], T_an(mitte[:, 0], mitte[:, 1]) - unter)
    gefaltet = verdreht(mitte)
    unten = mitte.copy(); unten[:, 2] = np.minimum(np.minimum(T_an(mitte[:, 0], mitte[:, 1]), G_an(mitte[:, 0], mitte[:, 1])) - tief, mitte[:, 2] - .5)
    return dict(kanten=rk, ecke=ecke, kf=rf, kpos=rp, rv=rv, mitte=mitte, unten=unten, richtung=dd, weg=weg, erreicht=hat, gefaltet=gefaltet, runden=runden, zusammengelegt=zusammen)


def stufe_mit_schuerze(A, name, rand_hoehe=BODENRAND, unten=None):
    """Stufe aus stufe_<name>.npz (Blender-Koordinaten) als ein Netz in Spielkoordinaten (x, y, z) mit Schürzen wie felsen.glb: an den offenen
    Rändern nahe am Boden mit Auslauf ins Gelände (auslauf()). unten = feste Unterkante in Blender-Z statt TIEF unter dem Gelände, dazu mit
    rand_hoehe > BODENRAND senkrechte Schürzen an allen übrigen offenen Rändern (für die Kollision: geschlossene Schnitte).
    Rückgabe: P (n,3), F (m,3) außen gegen den Uhrzeigersinn, T Turm je Dreieck (1…5), schuerze (bool je Dreieck)."""
    g, G, C, SCH, _ = boden_laden(A)
    d = np.load(f'{A}/stufe_{name}.npz'); P, F, T = d['P'].copy(), d['F'].astype(np.int64), d['T']
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if fn[:, 2].sum() < 0: F = F[:, ::-1]
    GA = lambda X, Y: g.abfragen(G, X + E0S, Y + N0S, cval=None) - H0S
    gel = gelaende_spiel(hoehe_bin(A)); TA = lambda X, Y: gel(X, -Y)                      # Blender (X, Y) -> Spiel (x, z) = (X, −Y)
    au = auslauf(P, F, GA, TA, glatt=rand_hoehe <= BODENRAND)
    n0, rv = len(P), au['rv']; r = len(rv)
    mi, un = au['mitte'], au['unten'].copy()
    if unten is not None: un[:, 2] = np.minimum(un[:, 2], unten)
    P = np.concatenate([P, mi, un])
    a, b = au['kanten'][:, 0], au['kanten'][:, 1]; ia, ib = au['ecke'][:, 0], au['ecke'][:, 1]
    am, bm, au_, bu = n0 + ia, n0 + ib, n0 + r + ia, n0 + r + ib
    S = [np.stack([b, a, am], 1), np.stack([b, am, bm], 1), np.stack([bm, am, au_], 1), np.stack([bm, au_, bu], 1)]
    St = [T[au['kf']]] * 4
    if rand_hoehe > BODENRAND:
        # übrige offene Ränder (Löcher im Scan höher oben): senkrecht bis unten; Ecken, die auch am Auslauf hängen, nehmen dessen Fuß
        ka = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); kt = np.concatenate([T] * 3)
        sk = np.sort(ka, 1); _, inv, cnt = np.unique(sk, axis=0, return_inverse=True, return_counts=True)
        rk = ka[cnt[inv.ravel()] == 1]; rt = kt[cnt[inv.ravel()] == 1]
        hoch = P[rk, 2] - GA(P[rk, 0].ravel(), P[rk, 1].ravel()).reshape(-1, 2)
        boden = {(int(x), int(y)) for x, y in au['kanten']}
        ok = (hoch < rand_hoehe).all(1) & np.array([(int(x), int(y)) not in boden for x, y in rk], bool)
        rk, rt = rk[ok], rt[ok]
        if len(rk):
            # Übergang Auslauf -> senkrechte Schürze: Am Ende einer Bodenkette führt der Auslauf von v über sein Ende (mitte) zum Fuß, die senkrechte
            # Schürze von v gleich zum selben Fuß. Das Dreieck (v, mitte, Fuß) schließt die Lücke, sonst blieben die Schnitte der Kollision offen
            platz_rv = {int(v): j for j, v in enumerate(rv)}
            ende = sorted({int(v) for v in rk.ravel() if int(v) in platz_rv})
            if ende:
                j_ = np.array([platz_rv[v] for v in ende]); S.append(np.stack([np.array(ende), n0 + j_, n0 + r + j_], 1)); St.append(T[np.array([np.nonzero((F == v).any(1))[0][0] for v in ende])])
            platz = {int(v): n0 + r + j for j, v in enumerate(rv)}
            ecken = np.unique(rk); eigen = [v for v in ecken if int(v) not in platz]
            Pu = P[eigen].copy(); Pu[:, 2] = np.minimum(GA(Pu[:, 0], Pu[:, 1]) - SCH, Pu[:, 2] - .5) if unten is None else unten
            for j, v in enumerate(eigen): platz[int(v)] = len(P) + j
            P = np.concatenate([P, Pu])
            a2 = np.array([platz[int(v)] for v in rk[:, 0]]); b2 = np.array([platz[int(v)] for v in rk[:, 1]])
            S += [np.stack([rk[:, 1], rk[:, 0], a2], 1), np.stack([rk[:, 1], a2, b2], 1)]; St += [rt, rt]
    S = np.concatenate(S); St = np.concatenate(St)
    F2 = np.concatenate([F, S]); T2 = np.concatenate([T, St]); sch = np.concatenate([np.zeros(len(F), bool), np.ones(len(S), bool)])
    Ps = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)        # Blender -> Spiel
    # Wicklung bleibt: Blender (X, Y, Z) -> Spiel (X, Z, −Y) ist eine Drehung (det +1)
    return Ps, F2, T2, sch
