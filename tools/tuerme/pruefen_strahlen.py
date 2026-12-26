# Prüfung „Bild gleich Aufprall“ an den Türmen (wie radom_sichtbar_gleich beim Teufelsberg), ohne Browser:
# Strahlen von außen auf jeden Turm (4 Zielhöhen, Höhenwinkel −10…60°, alle 10° rundum). Sichtbares Netz = Stufe nah mit Schürzen wie felsen.glb,
# Aufprall = Prismen aus kollision.json mit der Regel von w8.hit im Spiel (im Umriss oder näher als r an einer Kante, low < y + r, y − r < high).
# Aufruf: python -I pruefen_strahlen.py <arbeitsordner> <kollision.json>
#   gleich:            Aufprall ≤ 0,2 m vom Bild entfernt (erster Aufprallpunkt längs des Strahls liegt höchstens 0,2 m vor dem Netz,
#                      und 0,2 m hinter dem Bildtreffer – entlang der Flächennormale nach innen – ist Aufprall)
#   unsichtbare Wand:  erster Aufprallpunkt (r = 0) mehr als 0,2 m vom Netz entfernt (Abstand = kürzester von 26 Strahlen ab dem Punkt)
#   Drohne:            erster Aufprall mit r = 0,155 mehr als 0,155 + 0,2 m vom Netz entfernt
#   Loch im Aufprall:  0,2 m hinter dem Bildtreffer kein Aufprall
# Strahlen, die im Fels beginnen (anderer Turm), vor dem Treffer unter den Boden (G) tauchen oder den Fels am Boden (unter G + 0,5) treffen, zählen nicht (dort entscheidet das Gelände).
import sys, os, json, numpy as np, shapely, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import TUERME, stufe_mit_schuerze, boden_laden, E0S, N0S, H0S
A, KOLL = sys.argv[1], sys.argv[2]
P, F, T, SCH = stufe_mit_schuerze(A, 'nah')
g, G, C, SCHUERZE, bg = boden_laden(A)
GA = lambda x, z: g.abfragen(G, x + E0S, N0S - z, cval=None) - H0S
mesh = trimesh.Trimesh(P, F, process=False); rmi = RayMeshIntersector(mesh)
pr = json.load(open(KOLL))
lows = np.array([p[1] for p in pr]); highs = np.array([p[2] for p in pr])
polys = [shapely.Polygon(p[0]) for p in pr]; rands = [p.boundary for p in polys]
for p in polys: shapely.prepare(p)

def treffer(x, y, z, r):
    """Bool je Punkt: trifft ein Prisma (Spielregel)."""
    aus = np.zeros(len(x), bool)
    for i in np.nonzero((lows < y.max() + r) & (highs > y.min() - r))[0]:
        m = (lows[i] < y + r) & (y - r < highs[i]) & ~aus
        if not m.any(): continue
        x0, z0, x1, z1 = polys[i].bounds
        m &= (x > x0 - r) & (x < x1 + r) & (z > z0 - r) & (z < z1 + r)
        if not m.any(): continue
        j = np.nonzero(m)[0]
        t = shapely.contains_xy(polys[i], x[j], z[j])
        if r > 0:
            rest = j[~t]
            if len(rest): t[~t] = shapely.distance(rands[i], shapely.points(x[rest], z[rest])) <= r
        aus[j[t]] = True
    return aus

def erster(o, d, von, bis, schritt, r):
    s = np.arange(von, bis, schritt)
    if not len(s): return None
    q = o[None] + s[:, None] * d[None]
    t = treffer(q[:, 0], q[:, 1], q[:, 2], r)
    return float(s[np.argmax(t)]) if t.any() else None

RICHT = np.array([[a, b, c] for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c], float)
RICHT /= np.linalg.norm(RICHT, axis=1, keepdims=True)
def abstand_netz(p):
    """Kürzester Abstand von p zum sichtbaren Netz (26 Richtungen, gedeckelt bei 5 m)."""
    l, r, _ = rmi.intersects_location(np.repeat(p[None], len(RICHT), 0), RICHT, multiple_hits=False)
    return float(np.linalg.norm(l - p, axis=1).min()) if len(l) else 5.0

ergebnis = {}
WAENDE = []
for ti, (kname, name, *_r) in enumerate(TUERME):
    m = (T == ti + 1) & ~SCH
    Q = P[np.unique(F[m])]; c = Q.mean(0); lo, hi = Q[:, 1].min(), Q[:, 1].max()
    R = np.linalg.norm(Q[:, [0, 2]] - c[[0, 2]], axis=1).max() + 6
    O, D = [], []
    for zh in np.linspace(lo + .25 * (hi - lo), hi - 2, 4):
        for el in (-10, 0, 15, 30, 45, 60):
            for az in range(0, 360, 10):
                e, a = np.radians(el), np.radians(az)
                n = np.array([np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)])
                ziel = np.array([c[0], zh, c[2]]); o = ziel + n * (R + 4); O.append(o); D.append(-n)
    O, D = np.array(O), np.array(D)
    # Strahlen, die im Fels (eines anderen Turms) beginnen, zählen nicht: senkrecht nach oben ungerade viele Schnitte mit dem sichtbaren Netz
    _, r_hoch, _ = rmi.intersects_location(O, np.tile([0., 1., 0.], (len(O), 1)), multiple_hits=True)
    im_fels = np.bincount(r_hoch, minlength=len(O)) % 2 == 1
    O, D = O[~im_fels], D[~im_fels]
    loc, ri, tri = rmi.intersects_location(O, D, multiple_hits=False)
    dv = np.full(len(O), np.nan); dv[ri] = np.einsum('ij,ij->i', loc - O[ri], D[ri])
    tri_von = np.zeros(len(O), int); tri_von[ri] = tri
    # Rohr: 8 parallele Strahlen im Abstand 0,205 m
    q1 = np.cross(D, np.where(np.abs(D[:, 1:2]) < .9, [[0, 1, 0]], [[1, 0, 0]])); q1 /= np.linalg.norm(q1, axis=1, keepdims=True); q2 = np.cross(D, q1)
    drohr = dv.copy()
    for k in range(8):
        b = k * np.pi / 4; Ok = O + (np.cos(b) * q1 + np.sin(b) * q2) * .205
        l2, r2, _ = rmi.intersects_location(Ok, D, multiple_hits=False)
        dk = np.full(len(O), np.nan); dk[r2] = np.einsum('ij,ij->i', l2 - Ok[r2], D[r2])
        drohr = np.fmin(drohr, dk)
    n = gleich = wand = wand_drohne = loch = 0; bsp = []
    fnorm = mesh.face_normals
    for i in range(len(O)):
        if not np.isfinite(dv[i]): continue
        o, d = O[i], D[i]; hit = o + d * dv[i]
        if hit[1] < GA(np.array([hit[0]]), np.array([hit[2]]))[0] + .5: continue
        s_ = np.linspace(0, dv[i], 60); qq = o[None] + s_[:, None] * d[None]
        if (qq[:, 1] < GA(qq[:, 0], qq[:, 2])).any(): continue
        n += 1
        ok = True
        # erster Aufprall (r = 0) vor dem Bildtreffer: weiter als 0,2 m vom Netz?
        frueh = erster(o, d, max(0, dv[i] - R * 2), dv[i] - .02, .02, 0)
        if frueh is not None and abstand_netz(o + d * frueh) > .2:
            wand += 1; ok = False
            if len(bsp) < 8: bsp.append(('wand', [round(float(v), 2) for v in o + d * frueh]))
            WAENDE.append(dict(turm=kname, o=o.tolist(), d=d.tolist(), frueh=float(frueh), bild=float(dv[i])))
        # 0,2 m hinter dem Bild (Flächennormale nach innen): Aufprall?
        nf = fnorm[tri_von[i]]; innen = hit - nf * .2
        if not treffer(innen[None, 0], innen[None, 1], innen[None, 2], 0)[0]:
            loch += 1; ok = False
            if len(bsp) < 8: bsp.append(('loch', [round(float(v), 2) for v in hit]))
        gleich += ok
        fd = erster(o, d, max(0, dv[i] - R * 2), dv[i], .05, .155)
        if fd is not None and abstand_netz(o + d * fd) > .355: wand_drohne += 1
    ergebnis[kname] = dict(strahlen=n, gleich=gleich, unsichtbare_wand=wand, unsichtbare_wand_drohne=wand_drohne, loch_im_aufprall=loch, beispiele=bsp)
    print(f'{name}: {n} Strahlen, gleich {gleich}, unsichtbare Wand {wand} (Drohne {wand_drohne}), Loch {loch}  {bsp[:4]}', flush=True)
ges = {k: sum(e[k] for e in ergebnis.values()) for k in ('strahlen', 'gleich', 'unsichtbare_wand', 'unsichtbare_wand_drohne', 'loch_im_aufprall')}
print('zusammen', ges)
json.dump(WAENDE, open(f'{A}/pruefen_waende.json', 'w'))
json.dump({'je_turm': ergebnis, 'zusammen': ges}, open(f'{A}/pruefen_strahlen.json', 'w'), indent=1, ensure_ascii=False)
