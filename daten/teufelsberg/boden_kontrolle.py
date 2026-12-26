# Kontrollbilder und Pruefwerte des Bausteins Boden (Karte 2 Teufelsberg).
#   lage:   LoD2-Dachumrisse der Station (LoD2_380_5817) auf dem Luftbild fein, Versatz per Kantenvergleich (soll <= 0,4 m);
#           Radommitten aus zwischen/kuppeln.json gegen die hellen Kreise im Bild.
#   sonne:  gerechnete Schattengrenzen fuer den gewaehlten Sonnenstand (und die freie Anpassung) ueber dem Luftbild.
#   hoehe:  Schummerung von boden/hoehe.bin mit Seeumriss, Kontrollpunkten, Kartenrand und Feinbereich.
# Bilder klein (<= 400 KB) nach kontrolle/boden_*.jpg. Aufruf: ~/drift/venv/bin/python skripte/boden_kontrolle.py [lage] [sonne] [hoehe]
import sys, os, json, math, zipfile, numpy as np
from lxml import etree
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates, sobel
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import spiel, E0, N0, H0, FEIN, KARTE, RASTER
Image.MAX_IMAGE_PIXELS = None
os.makedirs('kontrolle', exist_ok=True)
ROH = os.path.expanduser('~/drift/teufelsberg/roh/')
KUP = json.load(open(os.path.expanduser('~/drift/teufelsberg/zwischen/kuppeln.json')))
# Werte aus dem Entwurf (22.12.), die Datei kuppeln.json hat fuer "klein" eine misslungene Kugelanpassung (r 46 m)
KLEIN_ENTWURF = dict(E=380479.0, N=5817763.5, radius=3.06)
PXF = 0.2
B_ = '{http://www.opengis.net/citygml/building/1.0}'; G_ = '{http://www.opengis.net/gml}'


def fein_bild():
    f = 'out/fein_original.png' if os.path.exists('out/fein_original.png') else 'out/fein.png'   # Lagekontrolle ohne Retusche
    return np.asarray(Image.open(f))


def ausschnitt(bild, x0, x1, z0, z1):
    c0, c1 = round((x0 - FEIN['x0']) / PXF), round((x1 - FEIN['x0']) / PXF)
    r0, r1 = round((z0 - FEIN['z0']) / PXF), round((z1 - FEIN['z0']) / PXF)
    return bild[r0:r1, c0:c1]


def dachumrisse(datei='LoD2_380_5817.zip', box=(-160, 110, -260, 20)):
    """Aussenkanten der Dachflaechen (2D, Spielkoordinaten) je Gebaeude im Kasten."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    ringe = []; gebaeude = {}
    with zipfile.ZipFile(ROH + datei) as z:
        for q in z.namelist():
            if not q.endswith('.xml'): continue
            root = etree.fromstring(z.read(q), etree.XMLParser(huge_tree=True))
            for b in root.iter(B_ + 'Building'):
                bid = b.get(G_ + 'id'); polys = []
                for r in b.iter(B_ + 'RoofSurface'):
                    for pl in r.iter(G_ + 'posList'):
                        p = np.array(pl.text.split(), float).reshape(-1, 3)
                        x, _, zz = spiel(p[:, 0], p[:, 1])
                        if len(p) >= 4:
                            pg = Polygon(np.c_[x, zz]).buffer(0)
                            if pg.area > .05: polys.append(pg)
                if not polys: continue
                u = unary_union(polys).buffer(.05).buffer(-.05)
                c = u.centroid
                if not (box[0] < c.x < box[1] and box[2] < c.y < box[3]): continue
                gebaeude[bid] = u
    return gebaeude


def kanten_versatz(L, x0, z0, linien, schritt=.1, weit=2.0):
    """Versatz (dx, dz) in m, bei dem die Linien am staerksten auf Bildkanten liegen."""
    g = gaussian_filter(L, 1.0); gm = np.hypot(sobel(g, 0), sobel(g, 1))
    pts = []
    for ln in linien:
        c = np.asarray(ln.coords);
        for a, b in zip(c[:-1], c[1:]):
            n = max(2, int(np.hypot(*(b - a)) / .1)); t = np.linspace(0, 1, n, endpoint=False)
            pts.append(a[None] + t[:, None] * (b - a)[None])
    P = np.vstack(pts)
    best = None; tab = {}
    for dz in np.arange(-weit, weit + 1e-9, schritt):
        for dx in np.arange(-weit, weit + 1e-9, schritt):
            v = map_coordinates(gm, [(P[:, 1] + dz - z0) / PXF - .5, (P[:, 0] + dx - x0) / PXF - .5], order=1, mode='nearest').mean()
            tab[(round(dx, 2), round(dz, 2))] = v
            if best is None or v > best[0]: best = (v, dx, dz)
    v0 = tab[(0.0, 0.0)] if (0.0, 0.0) in tab else None
    return best, v0, len(P)


def radom_ring(L, x0, z0, cx, cz, r, weit=3.0):
    """Kreis mit Radius r (+-0,6 m), dessen Rand am staerksten auf Bildkanten liegt (Helligkeitsmitte waere zur Sonne verschoben)."""
    g = gaussian_filter(L, 1.0); gm = np.hypot(sobel(g, 0), sobel(g, 1))
    w = np.linspace(0, 2 * np.pi, 400, endpoint=False); best = None
    for rr in np.arange(r - .6, r + .61, .2):
        for dz in np.arange(-weit, weit + 1e-9, .1):
            for dx in np.arange(-weit, weit + 1e-9, .1):
                X = cx + dx + rr * np.cos(w); Z = cz + dz + rr * np.sin(w)
                v = map_coordinates(gm, [(Z - z0) / PXF - .5, (X - x0) / PXF - .5], order=1, mode='nearest').mean()
                if best is None or v > best[0]: best = (v, cx + dx, cz + dz, rr)
    return best[1], best[2], best[3]


def radom_mitte(L, x0, z0, cx, cz, r):
    """Mitte des hellen Kreises: Schwerpunkt der hellen Bildpunkte im Umkreis r + 3 m, dann Kreisanpassung an die Kante."""
    win = r + 3; H, W = L.shape
    jj, ii = np.mgrid[0:H, 0:W]; X = x0 + (ii + .5) * PXF; Z = z0 + (jj + .5) * PXF
    m = np.hypot(X - cx, Z - cz) < win
    v = L[m]; thr = (np.percentile(v, 90) + np.percentile(v, 30)) / 2
    hell = m & (L > thr)
    # groesste zusammenhaengende helle Flaeche nahe der Mitte
    from scipy import ndimage as nd
    lab, n = nd.label(hell);
    if n == 0: return None
    s = nd.sum(hell, lab, range(1, n + 1)); k = int(np.argmax(s)) + 1; q = lab == k
    q = nd.binary_fill_holes(q)
    mx, mz = X[q].mean(), Z[q].mean(); rr = math.sqrt(q.sum() * PXF * PXF / math.pi)
    return mx, mz, rr


def lage():
    bild = fein_bild(); box = (-160, 110, -260, 20)
    A = ausschnitt(bild, *box).astype(np.float32); L = A @ np.array([.2126, .7152, .0722], np.float32)
    geb = dachumrisse(box=box)
    linien = []
    for u in geb.values():
        for p in (u.geoms if hasattr(u, 'geoms') else [u]):
            linien.append(p.exterior)
            linien += list(p.interiors)
    (v, dx, dz), v0, n = kanten_versatz(L, box[0], box[2], linien)
    print('LoD2-Dachkanten Station: %d Gebaeude, %d Punkte; bester Versatz dx %.1f m, dz %.1f m (Betrag %.2f m), Kantenstaerke %.1f, bei 0: %.1f'
          % (len(geb), n, dx, dz, math.hypot(dx, dz), v, v0))
    # Radome
    erg = {}
    kup = {k: dict(E=v_['E'], N=v_['N'], radius=v_['radius']) for k, v_ in KUP.items()}
    kup['klein_entwurf'] = KLEIN_ENTWURF
    for name, k in kup.items():
        cx, _, cz = spiel(k['E'], k['N'], 0); r = min(k['radius'], 12)
        m = radom_ring(L, box[0], box[2], cx, cz, k['radius'] if k['radius'] < 12 else KLEIN_ENTWURF['radius'])
        if m is None: print('Radom', name, 'kein heller Kreis'); continue
        mx, mz, rr = m; erg[name] = dict(soll=[round(cx, 2), round(cz, 2)], bild=[round(mx, 2), round(mz, 2)], abstand=round(math.hypot(mx - cx, mz - cz), 2), radius_bild=round(rr, 2), radius_soll=k['radius'])
        print('Radom %-14s Mitte soll x %.2f z %.2f, Kreis im Bild x %.2f z %.2f -> Abstand %.2f m, Radius Bild %.2f (soll %.2f)' % (name, cx, cz, mx, mz, math.hypot(mx - cx, mz - cz), rr, k['radius']))
    # Bild: Ausschnitt, Umrisse rot, Kreise cyan, gemessene Mitten gelb
    s = 2  # 0,1 m je Bildpunkt fuer die Zeichnung? nein: 0,2 m, Ausschnitt 1350 x 1400 -> auf 1000 verkleinern
    im = Image.fromarray(ausschnitt(bild, *box)); d = ImageDraw.Draw(im)
    P = lambda x, z: ((x - box[0]) / PXF, (z - box[2]) / PXF)
    for ln in linien:
        d.line([P(x, z) for x, z in ln.coords], fill=(255, 40, 40), width=2)
    for name, e in erg.items():
        cx, cz = e['soll']; r = e['radius_soll'] if e['radius_soll'] < 12 else KLEIN_ENTWURF['radius']
        (a, b), rp = P(cx, cz), r / PXF
        d.ellipse([a - rp, b - rp, a + rp, b + rp], outline=(0, 230, 255), width=2)
        mx, mz = e['bild']; a, b = P(mx, mz); d.line([a - 8, b, a + 8, b], fill=(255, 230, 0), width=2); d.line([a, b - 8, a, b + 8], fill=(255, 230, 0), width=2)
    im = im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS)
    im.save('kontrolle/boden_lage.jpg', quality=78, optimize=True)
    # Nahbild Hauptbau 1:1 (0,2 m)
    box2 = (-80, 0, -175, -95); im2 = Image.fromarray(ausschnitt(bild, *box2)); d2 = ImageDraw.Draw(im2)
    P2 = lambda x, z: ((x - box2[0]) / PXF, (z - box2[2]) / PXF)
    for ln in linien: d2.line([P2(x, z) for x, z in ln.coords], fill=(255, 40, 40), width=1)
    for name, e in erg.items():
        cx, cz = e['soll']; r = e['radius_soll'] if e['radius_soll'] < 12 else KLEIN_ENTWURF['radius']
        (a, b), rp = P2(cx, cz), r / PXF; d2.ellipse([a - rp, b - rp, a + rp, b + rp], outline=(0, 230, 255), width=1)
    im2.save('kontrolle/boden_lage_nah.jpg', quality=80, optimize=True)
    json.dump(dict(lod2=dict(versatz_dx=round(dx, 2), versatz_dz=round(dz, 2), betrag=round(math.hypot(dx, dz), 2), gebaeude=len(geb)), radome=erg), open('kontrolle/lage.json', 'w'), indent=1)


def sonne():
    from boden_sonne import Ausschnitt
    S = json.load(open('sonne.json')); box = (-160, 80, -280, -20)
    A = Ausschnitt(*box)
    jj, ii = np.mgrid[0:A.H, 0:A.W]; Y, X = jj.ravel(), ii.ravel(); h = A.Hm.ravel()
    bild = fein_bild(); im = Image.fromarray(ausschnitt(bild, *box)).resize((A.W * 2, A.H * 2), Image.LANCZOS)   # 0,25 m
    rgb = np.asarray(im).astype(np.float32)
    farben = {'gewaehlt': (255, 60, 40), 'frei': (40, 200, 255)}
    for name, (az, el) in (('frei', (S['hauptbau']['frei']['azimut'], S['hauptbau']['frei']['hoehe'])), ('gewaehlt', (S['gewaehlt']['azimut'], S['gewaehlt']['hoehe']))):
        M = A.schatten(az, el, Y, X, h).reshape(A.H, A.W)
        M2 = np.repeat(np.repeat(M, 2, 0), 2, 1)
        rand = M2 ^ np.roll(M2, 1, 0) | M2 ^ np.roll(M2, 1, 1)
        rgb[rand] = farben[name]
    Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).save('kontrolle/boden_sonne.jpg', quality=78, optimize=True)


def hoehe():
    from boden_hoehe import entpacken
    Y, _ = entpacken(open('hoehe.bin', 'rb').read())
    gy, gx = np.gradient(Y)
    az, el = math.radians(315), math.radians(45)
    sch = np.clip(math.sin(el) + math.cos(el) * (-gx * math.sin(az) + gy * math.cos(az)) / np.sqrt(1 + gx * gx + gy * gy) * 1.0, 0, 1)
    farbe = np.clip((Y - Y.min()) / (Y.max() - Y.min()), 0, 1)
    rgb = np.stack([.35 + .55 * farbe, .45 + .35 * farbe, .35 + .2 * (1 - farbe)], -1) * (.35 + .65 * sch[..., None])
    im = Image.fromarray((rgb * 255).clip(0, 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS); d = ImageDraw.Draw(im)
    P = lambda x, z: ((x + 1024) / 2, (z + 1024) / 2)
    d.rectangle([P(KARTE['x0'], KARTE['z0']), P(KARTE['x1'], KARTE['z1'])], outline=(255, 255, 255), width=2)
    d.rectangle([P(FEIN['x0'], FEIN['z0']), P(FEIN['x1'], FEIN['z1'])], outline=(255, 200, 0), width=2)
    G = json.load(open('gelaende.json'))
    for w in G['wasser']: d.line([P(x, z) for x, z in w['umriss'] + w['umriss'][:1]], fill=(40, 120, 255), width=3)
    for x, z in ((-38.7, -135.5), (494, -611), (-530, 610)):
        a, b = P(x, z); d.ellipse([a - 5, b - 5, a + 5, b + 5], outline=(255, 0, 0), width=2)
    im.save('kontrolle/boden_hoehe.jpg', quality=80, optimize=True)


if __name__ == '__main__':
    for t in sys.argv[1:] or ['lage', 'sonne', 'hoehe']: globals()[t]()
    print('FERTIG')
