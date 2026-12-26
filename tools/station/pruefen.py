# Pruefung der Station-Assets: Budgets, Treppenmasse, freie Flugwege, Startpunkte, Kuppelloch.
# ~/drift/venv/bin/python tools/station/pruefen.py <station_out>
import sys, json, struct, math
import numpy as np
O = sys.argv[1]
st = json.load(open(O + '/station.json')); kg = json.load(open(O + '/kugeln.json')); kol = json.load(open(O + '/turm_kollision.json'))
R = 0.155
fehler = []


def glb_dreiecke(p):
    d = open(p, 'rb').read(); n = struct.unpack('<I', d[12:16])[0]; j = json.loads(d[20:20 + n])
    return {m['name']: j['accessors'][m['primitives'][0]['indices']]['count'] // 3 for m in j['meshes']}


t = glb_dreiecke(O + '/turm.glb'); r = glb_dreiecke(O + '/radome.glb'); z = glb_dreiecke(O + '/dach.glb')
nah = sum(v for k, v in t.items() if k.startswith('turm_nah')) + t['turm_mittel']
print('Turm nah (mittel + nah_*)', nah, '<= 120000', '| mittel', t['turm_mittel'], '<= 25000', '| fern', t['turm_fern'], '<= 2000')
for k, v in r.items():
    grenze = 25000 if k.endswith('_nah') else (4000 if k.endswith('_mittel') else 800)
    if v > grenze:
        fehler.append(f'{k} {v} > {grenze}')
print('Radome', r); print('Dach', z)
if nah > 120000 or t['turm_mittel'] > 25000 or t['turm_fern'] > 2000:
    fehler.append('Turm-Budget')

polys = [(np.array(p, float), a, b) for p, a, b in kol]


def drin(pt, rad=R):
    x, y, zz = pt
    for P, a, b in polys:
        if y < a - rad or y > b + rad:
            continue
        mn = P.min(0) - rad; mx = P.max(0) + rad
        if x < mn[0] or x > mx[0] or zz < mn[1] or zz > mx[1]:
            continue
        # Punkt im Polygon oder naeher als rad am Rand
        n = len(P); inside = False
        for i in range(n):
            (x1, z1), (x2, z2) = P[i], P[(i + 1) % n]
            if (z1 > zz) != (z2 > zz) and x < (x2 - x1) * (zz - z1) / (z2 - z1 + 1e-12) + x1:
                inside = not inside
        if inside:
            return True
        for i in range(n):
            p1, p2 = P[i], P[(i + 1) % n]; d = p2 - p1; L = d @ d
            tt = 0 if L < 1e-12 else np.clip(((np.array([x, zz]) - p1) @ d) / L, 0, 1)
            if np.linalg.norm(np.array([x, zz]) - (p1 + d * tt)) < rad:
                return True
    return False


def weg(punkte, name, schritt=0.1):
    pts = []
    for a, b in zip(punkte[:-1], punkte[1:]):
        a = np.array(a, float); b = np.array(b, float); n = max(2, int(np.linalg.norm(b - a) / schritt))
        pts += [a + (b - a) * i / n for i in range(n + 1)]
    treffer = [p for p in pts if drin(p)]
    print(f'{name}: {len(pts)} Punkte, Treffer {len(treffer)}' + (f' erster {np.round(treffer[0], 2)}' if treffer else ''))
    if treffer:
        fehler.append(name)


ax = st['turm']['achse']; E = [e['boden_y'] for e in st['etagen']]
U = np.array([math.sin(math.radians(60)), -math.cos(math.radians(60))]); W = np.array([math.sin(math.radians(330)), -math.cos(math.radians(330))])
def welt(u, w, y): xz = np.array(ax) + u * U + w * W; return (xz[0], y, xz[1])
# Aufzugsschacht senkrecht (Mitte) vom Dach bis in den Kuppelraum
weg([welt(1.9, 1.9, E[0] + 0.5), welt(1.9, 1.9, E[5] + 3.0)], 'Aufzugsschacht senkrecht')
# Treppenauge senkrecht
weg([welt(-1.15, 0.0, E[0] + 0.5), welt(-1.15, 0.0, E[5] + 3.0)], 'Treppenauge senkrecht')
# Zugang vom Hauptdach: durch die Flaggentuer in den Kern und den Schacht hoch
weg([welt(0.7, -6.0, E[0] + 1.2), welt(0.7, -2.3, E[0] + 1.2), welt(1.9, -2.3, E[0] + 1.2), welt(1.9, 1.9, E[0] + 1.2), welt(1.9, 1.9, E[5] + 2.0)], 'Dach -> Tuer -> Schacht -> Kuppelraum')
# Etage 1: Tuer -> Podest -> Treppenauge
weg([welt(0.7, -5.5, E[1] + 1.2), welt(0.7, -2.3, E[1] + 1.2), welt(-1.15, -2.3, E[1] + 1.2)], 'Etage 1 Tuer -> Podest')
# Kuppelloch: von aussen in die Kuppel
t_k = [k for k in kg if k['name'] == 'turm'][0]; L = np.array(t_k['loecher'][0]['richtung']); C = np.array(t_k['mitte'])
aussen = C + L * (t_k['radius'] + 6); innen = C + L * 2.0
weg([aussen, innen, (C[0], innen[1], C[2])], 'Kuppelloch aussen -> innen (Prismen)')
# Kugelschale: Schnittpunkt im Loch?
for s in np.linspace(0, 1, 200):
    p = aussen + (innen - aussen) * s; d = np.linalg.norm(p - C)
    if abs(d - t_k['radius']) < t_k['dicke'] / 2 + R:
        ang = math.degrees(math.acos(np.clip((p - C) @ L / d, -1, 1)))
        if ang > t_k['loecher'][0]['winkel_grad']:
            fehler.append('Kuppelloch Kugel'); print('Kugeltreffer bei', np.round(p, 2), ang); break
else:
    pass
print('Kuppelloch: Durchmesser', t_k['info']['loch']['durchmesser_m'], 'm, Mitte', round(t_k['info']['loch']['mitte_y'] - t_k['unten_y'], 2), 'm ueber Kuppelboden')
# Startpunkte innen frei und >= 0,3 m ueber Boden
for k, v in st['startpunkte_innen'].items():
    p = (v[0], v[1], v[2])
    if drin(p):
        fehler.append('Start ' + k)
    # Boden darunter
    for dy in np.arange(0, 3, 0.02):
        if drin((v[0], v[1] - dy, v[2]), rad=0.0):
            print(f'Start {k}: frei={not drin(p)}, Boden {dy:.2f} m darunter'); break
    # Kugelschale?
    for kk in kg:
        d = np.linalg.norm(np.array(p) - np.array(kk['mitte']))
        if abs(d - kk['radius']) < kk['dicke'] / 2 + R and p[1] > kk['unten_y']:
            fehler.append('Start in Kugelschale ' + k)
tr = st['treppe']
print('Treppe: Auge', tr['treppenauge'], 'Lauf', tr['laufbreite'], 'lichte Hoehe', tr['lichte_hoehe'], 'Steigung', tr['steigung'], 'Auftritt', tr['auftritt'])
# lichte Hoehe ueber den Laeufen (Mitte Lauf A und B)
for nm, u in (('A', -2.275), ('B', -0.025)):
    minfrei = 99
    for e in range(5):
        for w in np.linspace(-1.5, 1.5, 7):
            # Stufenoberkante finden
            for dy in np.arange(0, 5.3, 0.02):
                if drin(welt(u, w, E[e] + dy), rad=0.0):
                    continue
                y0 = E[e] + dy
                if not drin(welt(u, w, y0 - 0.03), rad=0.0):
                    continue
                for h in np.arange(0.05, 6, 0.05):
                    if drin(welt(u, w, y0 + h), rad=0.0):
                        minfrei = min(minfrei, h); break
                break
    print(f'Lauf {nm}: kleinste lichte Hoehe {minfrei:.2f} m')
    if minfrei < 2.2:
        fehler.append('lichte Hoehe ' + nm)
print('FEHLER' if fehler else 'ALLES OK', fehler)
