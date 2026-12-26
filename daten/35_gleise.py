# Gleise für Schienenkörper und Schotterbett. Linien aus berlin.json (bisherige Kartendaten des Spiels), zu Ketten verbunden, geglättet und
# in 6-m-Stücke geteilt. Die Straßenbahn wird quer zur Fahrt auf die dunklen Schienen im 20-cm-Luftbild geschoben.
# auf dem mini: .venv/bin/python tools/35_gleise.py out/karte/gleise.json [kontrollbild.jpg]   (danach 40_gebaeude.py, es öffnet die Bahnhofshallen an den Gleisen)  ->  {"tram":[[[x,z],...],...],"bahn":[...]}
import sys, json, math, numpy as np
sys.path.insert(0, 'tools'); sys.path.insert(0, 'bau/werkzeug')
from boden_lib import hol
b = json.load(open('berlin.json')); SCHRITT = 6.0; HALB = .7525
def ketten(W):
    k = lambda p: (round(p[0] * 2), round(p[1] * 2)); an = {}; offen = set(range(len(W))); aus = []
    for i, w in enumerate(W):
        for p in (w[0], w[-1]): an.setdefault(k(p), []).append(i)
    for i0 in range(len(W)):
        if i0 not in offen: continue
        offen.discard(i0); K = [tuple(p) for p in W[i0]]
        for vorn in (0, 1):
            if vorn: K.reverse()
            while True:
                e, v = np.array(K[-1]), np.array(K[-2]); d = e - v; d = d / (np.hypot(*d) or 1); best = None; wert = .93
                for i in an.get(k(K[-1]), []):
                    if i not in offen: continue
                    w = W[i] if k(W[i][0]) == k(K[-1]) else W[i][::-1]; r = np.array(w[1]) - np.array(w[0]); c = r @ d / (np.hypot(*r) or 1)
                    if c > wert: wert = c; best = (i, w)
                if not best: break
                offen.discard(best[0]); K += [tuple(p) for p in best[1][1:]]
        aus.append(K)
    return aus
def glatt(K, schritt):
    P = [np.array(K[0], float)]
    for p in K[1:-1]:
        if np.hypot(*(np.array(p) - P[-1])) > 3: P.append(np.array(p, float))
    if len(P) > 1 and np.hypot(*(np.array(K[-1]) - P[-1])) < 3: P.pop()
    P.append(np.array(K[-1], float)); P = np.array(P); Q = [P[0]]
    for i in range(len(P) - 1):                                                     # Hermite-Bogen mit Tangenten aus den Nachbarn, Länge je Abschnitt beachtet
        a, c = P[i], P[i + 1]; l = np.hypot(*(c - a)); ta = (c - P[i - 1]) / (np.hypot(*(a - P[i - 1])) + l) * l if i else c - a; tc = (P[i + 2] - a) / (np.hypot(*(P[i + 2] - c)) + l) * l if i < len(P) - 2 else c - a
        n = max(1, int(l / 1.5))
        for t in np.arange(1, n + 1) / n: Q.append((2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * ta + (-2 * t**3 + 3 * t**2) * c + (t**3 - t**2) * tc)
    Q = np.array(Q); s = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]; n = max(1, round(s[-1] / schritt)); t = np.linspace(0, s[-1], n + 1)
    return np.column_stack([np.interp(t, s, Q[:, 0]), np.interp(t, s, Q[:, 1])])
def normale(P): d = np.gradient(P, axis=0); d /= np.hypot(*d.T)[:, None] + 1e-9; return d, np.column_stack([-d[:, 1], d[:, 0]])
KACHEL, PX, vorrat = 160, .125, {}
def hell(q):                                                                        # Helligkeit an beliebigen Punkten, Kacheln von 160 m im Vorrat
    aus = np.zeros(len(q), np.float32); k = np.floor(q / KACHEL).astype(int)
    for u, v in {tuple(t) for t in k.tolist()}:
        if (u, v) not in vorrat: n = int(KACHEL / PX) + 16; vorrat[u, v] = hol(u * KACHEL - 1, (u + 1) * KACHEL + 1, v * KACHEL - 1, (v + 1) * KACHEL + 1, n, n, 1)[..., :3].astype(np.float32) @ np.array([.3, .59, .11], np.float32)
        B = vorrat[u, v]; m = (k[:, 0] == u) & (k[:, 1] == v); w = (q[m] - np.array([u, v]) * KACHEL + 1) / PX - .5; j = np.clip(w.astype(int), 0, B.shape[0] - 2); f = w - j
        aus[m] = (B[j[:, 1], j[:, 0]] * (1 - f[:, 0]) + B[j[:, 1], j[:, 0] + 1] * f[:, 0]) * (1 - f[:, 1]) + (B[j[:, 1] + 1, j[:, 0]] * (1 - f[:, 0]) + B[j[:, 1] + 1, j[:, 0] + 1] * f[:, 0]) * f[:, 1]
    return aus
def einrasten(P):
    d, n = normale(P); S = np.arange(-4.5, 4.51, .25); ver = np.arange(-1.3, 1.301, .05); Z = np.zeros((len(P), len(ver)))
    for i, p in enumerate(P):
        fein = np.arange(-2.5, 2.501, .05); G = p + d[i] * S[:, None, None] + n[i] * fein[None, :, None]
        L = np.median(hell(G.reshape(-1, 2)).reshape(len(S), len(fein)), 0); L = L / (np.median(L) + 8)
        hol_ = lambda o: np.interp(o, fein, L)
        for q, v in enumerate(ver):
            # beide Schienen müssen dunkler sein als ihre Nachbarschaft, sonst rastet die Suche an Schatten oder Bordsteinen ein
            k1, k2 = [min(hol_(v + s * HALB - .3), hol_(v + s * HALB + .3)) - hol_(v + s * HALB) for s in (-1, 1)]; Z[i, q] = min(k1, k2, .12) + .25 * min(max(k1, k2), .12) - .012 * v * v
    # glatteste gute Spur über die ganze Kette
    G = np.zeros_like(Z); R = np.zeros(Z.shape, int); G[0] = Z[0]; kost = .35 * np.abs(ver[:, None] - ver[None, :])
    for i in range(1, len(P)): M = G[i - 1][None, :] - kost; R[i] = M.argmax(1); G[i] = Z[i] + M.max(1)
    q = int(G[-1].argmax()); o = [0] * len(P)
    for i in range(len(P) - 1, -1, -1): o[i] = q; q = R[i, q]
    v = ver[o]; v = np.convolve(np.r_[[v[0]] * 2, v, [v[-1]] * 2], np.ones(5) / 5, 'valid'); return P + n * v[:, None], v, Z[np.arange(len(P)), o]
innen = lambda P: ((np.abs(P[:, 0]) < 1500) & (P[:, 1] > -690) & (P[:, 1] < 1225)).mean() > .5
if __name__ == '__main__':
    aus = {'tram': [], 'bahn': []}; alle = []
    for K in ketten([p for p, h in b['tram'] if h and len(p) > 1]):
        P = glatt(K, SCHRITT)
        if innen(P): aus['bahn'].append(np.round(P, 2).tolist())
    for K in ketten([[(x, z - .65) for x, z in p] for p, h in b['tram'] if not h and len(p) > 1]):
        P = glatt(K, SCHRITT)
        if len(P) < 3 or not innen(P): continue
        Q, v, g = einrasten(P); alle += list(v); aus['tram'].append(np.round(Q, 2).tolist())
    json.dump(aus, open(sys.argv[1], 'w'), separators=(',', ':')); alle = np.array(alle)
    print({k: (len(v), sum(len(p) - 1 for p in v)) for k, v in aus.items()}, 'Versatz Straßenbahn Median', round(float(np.median(alle)), 2), 'Streuung', round(float(alle.std()), 2))
    if len(sys.argv) > 2:
        from PIL import Image, ImageDraw
        N = 640; T = [(130, 40, 9), (210, -60, 9), (60, 95, 9), (40, 108, 9), (-60, 90, 9), (330, -120, 9), (-380, -230, 9), (-235, -100, 9)]; B_ = Image.new('RGB', (4 * (N + 4), 2 * (N + 4)))
        for k, (x, z, r) in enumerate(T):
            I = Image.fromarray(hol(x - r, x + r, z - r, z + r, N, N, 1)[..., :3].astype('u1')); D = ImageDraw.Draw(I); f = lambda q: ((q[0] - x + r) / (2 * r) * N, (q[1] - z + r) / (2 * r) * N)
            for art, farbe in (('tram', (0, 255, 255)), ('bahn', (255, 0, 60))):
                for P in aus[art]:
                    P = np.array(P); _, n = normale(P)
                    for s in (-HALB, HALB): D.line([f(q) for q in P + n * s], fill=farbe, width=1)
            B_.paste(I, ((k % 4) * (N + 4), (k // 4) * (N + 4)))
        B_.save(sys.argv[2], quality=90)
