# Fernsicht Duisburg-Nord, Schritt 2: LoD2 (Geobasis NRW, dl-de/zero-2-0, 1-km-Kacheln) fuer Umland und Skyline zusammenfassen.
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_lod2.py
# Eingang: ../roh/lod2/LoD2_32_*.gml (bis 6,1 km, fern_laden.py), ../roh/fern_lod2/l2_*.pkl (6-20 km, schon verdichtet: nur Teile ab 6 m).
# Ausgang zwischen/lod2.pkl: je Gebaeudeteil dict(id, b, e, n, boden, traufe, first, grund, func, fl) wie Teufelsberg (EPSG:25832, NHN);
#   fl (alle Flaechen 3D) nur fuer Bauten ueber 25 m bis 6,2 km (Kamine, Hochoefen, Kuehltuerme, Hochhaeuser), sonst None.
import os, sys, glob, math, pickle, time, concurrent.futures as cf
import numpy as np
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.makedirs(W + 'zwischen', exist_ok=True); os.chdir(W)
B = '{http://www.opengis.net/citygml/building/1.0}'; G = '{http://www.opengis.net/gml}'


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
    if not out:
        for p in el.iter(G + 'Polygon'):
            rr = ringe(p)
            if rr: out.append(('wand', rr))
    return out


def lesen(datei):
    teile = []
    try:
        root = etree.parse(datei, etree.XMLParser(huge_tree=True)).getroot()
        for b in root.iter(B + 'Building'):
            bid = b.get(G + 'id'); fb = b.findtext(B + 'function') or ''; parts = list(b.iter(B + 'BuildingPart')) or [b]
            for p in parts:
                fl = flaechen(p)
                if not fl: continue
                alle = np.vstack([r for _, rr in fl for r in rr])
                boden = [r for a, rr in fl if a == 'boden' for r in rr[:1]]
                dach = [r for a, rr in fl if a == 'dach' for r in rr]
                zb = float(min(r[:, 2].min() for r in boden)) if boden else float(alle[:, 2].min())
                traufe = float(min(r[:, 2].min() for r in dach)) if dach else float(alle[:, 2].max())
                first = float(alle[:, 2].max())
                grund = [r[:, :2] for r in boden]
                if not grund:
                    from shapely.geometry import MultiPoint
                    h = MultiPoint(alle[:, :2]).convex_hull
                    if h.geom_type == 'Polygon': grund = [np.array(h.exterior.coords)[:-1]]
                teile.append(dict(id=p.get(G + 'id'), b=bid, e=float(alle[:, 0].mean()), n=float(alle[:, 1].mean()), boden=zb, traufe=traufe, first=first,
                                  grund=grund, func=(p.findtext(B + 'function') or fb), dachform=p.findtext(B + 'roofType'), fl=fl))
        del root
    except Exception as x:
        return datei, [], repr(x)
    hoch = {}
    for t in teile: hoch[t['b']] = max(hoch.get(t['b'], 0), t['first'] - t['boden'])
    for t in teile:
        r = math.hypot(t['e'] - E0, t['n'] - N0)
        if not (r < 6200 and hoch[t['b']] > 25): t['fl'] = None
    return datei, teile, None


if __name__ == '__main__':
    t0 = time.time(); dateien = sorted(glob.glob('../roh/lod2/LoD2_32_*.gml')); alle = []
    # grosse Kacheln zuerst (bis 46 MB), 4 Prozesse (Speicher: ein Baum braucht etwa das 25-fache der Datei)
    dateien.sort(key=lambda f: -os.path.getsize(f))
    with cf.ProcessPoolExecutor(4) as p:
        for datei, teile, fehler in p.map(lesen, dateien, chunksize=1):
            if fehler: print('FEHLER', datei, fehler, flush=True)
            alle.extend(teile)
    n_nah = len(alle)
    print(len(dateien), 'nahe Kacheln,', n_nah, 'Gebaeudeteile,', round(time.time() - t0), 's', flush=True)
    nah_kacheln = {os.path.basename(f)[8:16] for f in dateien}                # '345_5705'
    fern = 0
    for f in sorted(glob.glob('../roh/fern_lod2/l2_*.pkl')):
        k = os.path.basename(f)[3:-4]
        if k in nah_kacheln: continue
        for t in pickle.load(open(f, 'rb')):
            g = t['grund']
            if not g: continue
            c = np.vstack(g)
            alle.append(dict(id=None, b=t['b'], e=float(c[:, 0].mean()), n=float(c[:, 1].mean()), boden=t['g'], traufe=t['t'], first=t['h'], grund=g,
                             func=t['f'], dachform=None, fl=None)); fern += 1
    print('ferne Teile (ab 6 m)', fern, flush=True)
    pickle.dump(alle, open('zwischen/lod2.pkl', 'wb'), protocol=5)
    hoch = [t for t in alle if t['fl'] is not None]
    print('mit Flaechen (ueber 25 m bis 6,2 km):', len(hoch), 'Teile von', len({t['b'] for t in hoch}), 'Gebaeuden', flush=True)
    top = sorted(alle, key=lambda t: -(t['first'] - t['boden']))[:40]
    for t in top:
        print('hoch', t['b'], t['func'], round(t['e'] - E0), round(N0 - t['n']), 'h', round(t['first'] - t['boden'], 1), 'boden', round(t['boden'], 1), flush=True)
    print('FERTIG', round(time.time() - t0), 's', flush=True)
