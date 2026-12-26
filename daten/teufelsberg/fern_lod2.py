# Fernsicht Teufelsberg, Schritt 4: LoD2 (Geoportal Berlin, dl-de/zero-2-0, 1-km-Kacheln) lesen.
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_lod2.py
# Ausgang zwischen/lod2.pkl: je Gebäudeteil Grundriss (2D, EPSG:25833), Bodenhöhe, Traufe, First (NHN), dazu für
# hohe Bauten (> 25 m) innerhalb 6,2 km und die Wahrzeichen alle Flächen (Dach, Wand) in 3D.
import os, sys, glob, math, pickle, zipfile, time, concurrent.futures as cf
import numpy as np
from lxml import etree

W = os.path.expanduser('~/drift/teufelsberg/fern/'); os.chdir(W); os.makedirs('zwischen', exist_ok=True)
B = '{http://www.opengis.net/citygml/building/1.0}'; G = '{http://www.opengis.net/gml}'
E0, N0 = 380600.0, 5817750.0
OLYMPIA = (380538.0, 5819708.0); FUNKTURM = (383143.5, 5818601.4); FERNSEHTURM = (392081.1, 5820156.2)

def ringe(poly):
    """gml:Polygon -> [aussen, innen...] als (n,3)-Felder ohne Wiederholung des Startpunkts"""
    r = []
    for teil in (poly.find(G + 'exterior'), *poly.findall(G + 'interior')):
        if teil is None: continue
        pl = teil.find('.//' + G + 'posList')
        if pl is None:
            pts = [p.text for p in teil.iter(G + 'pos')]; a = np.array(' '.join(pts).split(), float).reshape(-1, 3) if pts else np.zeros((0, 3))
        else: a = np.array(pl.text.split(), float).reshape(-1, 3)
        if len(a) > 1 and np.allclose(a[0], a[-1]): a = a[:-1]
        if len(a) >= 3: r.append(a)
    return r

def flaechen(el):
    out = []
    for art, tag in (('dach', 'RoofSurface'), ('wand', 'WallSurface'), ('boden', 'GroundSurface'), ('zu', 'ClosureSurface')):
        for s in el.iter(B + tag):
            for p in s.iter(G + 'Polygon'):
                rr = ringe(p)
                if rr: out.append((art, rr))
    if not out:   # nur lod2Solid ohne Thematik
        for p in el.iter(G + 'Polygon'):
            rr = ringe(p)
            if rr: out.append(('wand', rr))
    return out

def lesen(datei):
    teile = []
    try:
        with zipfile.ZipFile(datei) as z:
            for q in z.namelist():
                if not q.endswith(('.xml', '.gml')): continue
                root = etree.fromstring(z.read(q), etree.XMLParser(huge_tree=True))
                for b in root.iter(B + 'Building'):
                    bid = b.get(G + 'id'); parts = list(b.iter(B + 'BuildingPart')) or [b]
                    for p in parts:
                        fl = flaechen(p)
                        if not fl: continue
                        alle = np.vstack([r for _, rr in fl for r in rr])
                        boden = [r for a, rr in fl if a == 'boden' for r in rr[:1]]
                        dach = [r for a, rr in fl if a == 'dach' for r in rr]
                        zb = float(min(r[:, 2].min() for r in boden)) if boden else float(alle[:, 2].min())
                        traufe = float(min(r[:, 2].min() for r in dach)) if dach else float(alle[:, 2].max())
                        first = float(alle[:, 2].max())
                        grund = [r[:, :2] for r in boden] if boden else []
                        cx, cy = float(alle[:, 0].mean()), float(alle[:, 1].mean())
                        mh = p.findtext(B + 'measuredHeight'); rt = p.findtext(B + 'roofType')
                        teile.append(dict(id=p.get(G + 'id'), b=bid, e=cx, n=cy, boden=zb, traufe=traufe, first=first, grund=grund,
                                          mh=float(mh) if mh else None, dachform=rt, fl=fl))
    except Exception as x:
        return datei, [], repr(x)
    # Flächen nur für hohe Bauten im 6-km-Kreis und für die Wahrzeichen behalten (Speicher)
    hoch = {}
    for t in teile: hoch[t['b']] = max(hoch.get(t['b'], 0), t['first'] - t['boden'])
    for t in teile:
        r = math.hypot(t['e'] - E0, t['n'] - N0)
        olymp = math.hypot(t['e'] - OLYMPIA[0], t['n'] - OLYMPIA[1]) < 190
        if not ((r < 6200 and hoch[t['b']] > 25) or olymp): t['fl'] = None
        t['olympia'] = olymp
        t['funkturm'] = math.hypot(t['e'] - FUNKTURM[0], t['n'] - FUNKTURM[1]) < 30
        t['fernsehturm'] = math.hypot(t['e'] - FERNSEHTURM[0], t['n'] - FERNSEHTURM[1]) < 30 and (t['first'] - t['boden']) > 15
    return datei, teile, None

if __name__ == '__main__':
    t0 = time.time(); dateien = sorted(glob.glob('roh/lod2/LoD2_*.zip')); alle = []
    with cf.ProcessPoolExecutor(6) as p:
        for datei, teile, fehler in p.map(lesen, dateien, chunksize=2):
            if fehler: print('FEHLER', datei, fehler, flush=True)
            alle.extend(teile)
    print(len(dateien), 'Kacheln,', len(alle), 'Gebäudeteile,', round(time.time() - t0), 's', flush=True)
    pickle.dump(alle, open('zwischen/lod2.pkl', 'wb'), protocol=5)
    hoch = [t for t in alle if t['fl'] is not None]
    print('mit Flächen (hoch/Wahrzeichen):', len(hoch), 'Teile von', len({t['b'] for t in hoch}), 'Gebäuden', flush=True)
    print('Funkturm-Teile', [(t['id'], round(t['first'] - t['boden'], 1)) for t in alle if t['funkturm']], flush=True)
    print('Fernsehturm-Teile', [(t['id'], round(t['first'] - t['boden'], 1), round(t['boden'], 2)) for t in alle if t['fernsehturm']], flush=True)
    # Kandidaten Grunewaldturm: 3-4,5 km Südwest, hoch und schlank
    for t in alle:
        dx, dn = t['e'] - E0, t['n'] - N0; r = math.hypot(dx, dn); az = math.degrees(math.atan2(dx, dn)) % 360
        if 3000 < r < 4700 and 190 < az < 260 and t['first'] - t['boden'] > 30:
            print('Grunewaldturm?', t['id'], t['b'], round(t['e'], 1), round(t['n'], 1), 'h', round(t['first'] - t['boden'], 1), 'Boden', round(t['boden'], 1), flush=True)
    print('FERTIG', flush=True)
