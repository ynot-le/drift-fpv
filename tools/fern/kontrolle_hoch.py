# Kontrolle Fernsicht (Hilfsskript, Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I <datei>). Liest nur, schreibt höchstens nach roh/commons.
import pickle, math
A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
TE, TN = 380561.3, 5817885.5
best = {}
for t in A:
    h = t['first'] - t['boden']
    if h < 70: continue
    r = math.hypot(t['e'] - TE, t['n'] - TN)
    if r > 15500: continue
    az = (math.degrees(math.atan2(t['e'] - TE, t['n'] - TN)) + 360) % 360
    if t['b'] not in best or best[t['b']][0] < h: best[t['b']] = (h, r, az, t['first'], t['e'], t['n'])
for b, (h, r, az, f, e, n) in sorted(best.items(), key=lambda kv: kv[1][2]):
    if r < 6200 or h > 100: print(f'{b:18s} h {h:6.1f} first {f:6.1f} r {r:7.0f} az {az:6.1f}  E {e:.0f} N {n:.0f}')
