# Kontrolle Fernsicht (Hilfsskript, Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I <datei>). Liest nur, schreibt höchstens nach roh/commons.
import pickle, math
from shapely.geometry import Polygon
A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
E0, N0 = 380600.0, 5817750.0; TX, TZ = -38.7, -135.5
def im_sektor(x, z):
    r = math.hypot(x - TX, z - TZ); az = (math.degrees(math.atan2(x - TX, -(z - TZ))) + 360) % 360
    return 5800 <= r <= 15200 and 39 <= az <= 131
n = 0; nb = 0; beisp = []
for t in A:
    x, z = t['e'] - E0, N0 - t['n']
    if t['fernsehturm'] or not t['grund'] or not im_sektor(x, z): continue
    dh = t['first'] - t['traufe']
    if dh < 8: continue
    fl = sum(Polygon(g).area for g in t['grund'] if len(g) >= 3)
    nb += 1
    if fl < 900 and t['first'] - t['boden'] > 30:
        n += 1
        if t['first'] - t['boden'] > 55: beisp.append((round(t['first'] - t['boden']), round(dh), round(fl), round(math.hypot(x, z)), t['b']))
print('Teile mit Dach > 8 m:', nb, ' davon klein (< 900 m²) und > 30 m hoch:', n)
for b in sorted(beisp, reverse=True)[:25]: print(b)
