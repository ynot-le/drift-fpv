# Fit von Kameraort lookout und Pfostenzahl (beobachtete Pfosten-Azimute aus dem Panorama teufelsberg_lookout).
import math
import numpy as np
ax = np.array([-38.74, -135.47])
def azv(a): return np.array([math.sin(math.radians(a)), -math.cos(math.radians(a))])
U = azv(60); W = azv(330); K = 3.2
obs = np.array([0, 25, 43, 56, 66, 75, 293, 270, 253, 241, 232, 223, 216, 209], float)
ecken_obs = np.array([95.0, 209.0])
def az_von(c, p):
    d = p - c; return math.degrees(math.atan2(d[0], -d[1])) % 360
def adiff(a, b): return np.abs((a - b + 180) % 360 - 180)
best = []
for N in (24, 27, 28, 32, 35, 36):
    for ph in np.arange(0, 360 / N, 0.5):
        phis = np.radians(ph + np.arange(N) * 360 / N)
        cols = ax + 8.12 * np.stack([np.cos(phis), np.sin(phis)], 1)
        for du in np.arange(-2.5, 2.51, 0.25):
            for dw in np.arange(3.6, 7.01, 0.2):
                c = ax + du * U + dw * W
                A = np.array([az_von(c, p) for p in cols])
                # Kern verdeckt Saeulen hinter dem Kern (grob: Winkelbereich der Kernecken)
                e1 = az_von(c, ax + K * W - K * U); e2 = az_von(c, ax + K * W + K * U)
                lo, hi = sorted([e1, e2])
                sichtbar = A[~((A > lo) & (A < hi))] if hi - lo < 180 else A[(A >= lo) & (A <= hi)]
                if len(sichtbar) == 0:
                    continue
                err = np.mean([adiff(o, sichtbar).min() for o in obs])
                extra = np.sum((sichtbar > 297) & (sichtbar < 356))
                eck = np.mean(adiff(np.array(sorted([e1, e2])), ecken_obs))
                best.append((err + 3 * extra + 0.5 * eck, err, extra, eck, N, ph, du, dw))
best.sort(key=lambda b: b[0])
for b in best[:12]:
    print([round(float(x), 2) for x in b])
for N in (24, 27, 28, 35, 36):
    bb = [b for b in best if b[4] == N][0]
    print('bestes fuer N', N, [round(float(x), 2) for x in bb])
