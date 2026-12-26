# Boden Cinque Torri, Schritt 3: Bodenbilder „karte“ (4096², Rasterbereich, 1,25 m) und „fein“ (5120², x 0..2560, z -1024..1536, 0,5 m),
# Belagskarte „maske“ (4096², R befestigt/Weg/Gebäude, G Wiese, B Waldboden) und boden.json. Es gibt kein freies Luftbild (AGEA nur mit Formular):
# Das Bild wird aus echten Daten zusammengesetzt und an keiner Stelle frei gemalt:
#   - Farbe im Großen: Sentinel-2 L2A vom 11.08.2023, je Belag entmischt (boden_farben.py), also echte Bodenreflexion je 10 m.
#   - Kronen: Bäume aus baeume.json (Baustein Bäume, ausgefranste Kuppeln, Farbe je Art), gemessenes Kronendach (wald/kronen_spiel.npz),
#     ohne Messung zusätzlich nachempfundene Kronen nach WorldCover. Waldboden in der Maske nur unter Bäumen der Liste.
#   - Wiese gegen Fels/Geröll: Wiesenanteil der Satellitenzelle, verteilt nach Gelände (steil, Rücken, Kanten = Stein; auf Hängen in Falllinie
#     gestreckt) und einem Muster aus Luftaufnahmen (Poly Haven, CC0); Gelände = gelaende/dgm_spiel.tif mit den aenderung_*.tif der Bausteine.
#   - Wege, Straßen, Plätze, Pisten, Gewässer aus OpenStreetMap; Hütten und Liftstationen bekommen einen Kiessaum.
#   - feine Struktur: Poly-Haven-Bilder (CC0) als Relief der Farbe (Mittel 1), Geröllfahnen in Falllinie, Schichtbänder im Fels.
# Licht: keine Schatten im Bild, nur leichte Verdeckung in Rinnen. Das Bild ist so gerechnet, dass der Bodenshader des Spiels
# (bodenMaterial in src/berlin.js, Weg WALDBODEN: entschattet, gedeckelt, Grünverstärkung, Entfärbung nicht grüner Flächen) wieder die
# Reflexion des Satelliten liefert (Umkehrung je Bildpunkt, „vorverzerrt“).
# Aufruf auf dem mini: ~/drift/venv/bin/python -I boden_bild.py [karte] [fein] [packen] | probe x0 z0 breite px
# (karte schreibt auch die Maske und muss vor fein laufen; probe schreibt aus/probe.png und die Spielansicht aus/probe_spiel.jpg)
import sys, os, json, time, hashlib, subprocess, numpy as np
from scipy import ndimage as nd
from PIL import Image
from PIL import ImageFile
ImageFile.MAXBLOCK = 1 << 27                        # große JPEGs mit optimize=True (sonst „Suspension not allowed here“)
import rasterio
from rasterio.features import rasterize
from affine import Affine
from shapely.geometry import LineString, Polygon, MultiPolygon
from shapely.ops import unary_union
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER, FEIN
Image.MAX_IMAGE_PIXELS = None
ROH = os.path.expanduser('~/drift/roh/cinque/'); B = ROH + 'boden/'; Z = B + 'zwischen/'; PH = B + 'polyhaven/'
WT = os.path.expanduser('~/drift/wt/cinque/'); OUT = WT + 'assets/cinque/boden/'; os.makedirs(OUT, exist_ok=True)
ARB = B + 'aus/'; os.makedirs(ARB, exist_ok=True)
STUFEN = {'karte': dict(x0=-2560, x1=2560, z0=-2560, z1=2560, b=4096, h=4096),
          # Feinbild 0,5 m über die Türme, Hütten, Averau und Nuvolau (bis z 1536, über den 1-m-Geländeblock hinaus; Budget 80 MB je Karte)
          'fein': dict(x0=0, x1=2560, z0=-1024, z1=1536, b=5120, h=5120)}
MASKE = dict(x0=-2560, x1=2560, z0=-2560, z1=2560, b=4096, h=4096)
SONNE = dict(azimut=128, hoehe=54)              # wie src/karten/cinque.js: klarer Sommertag Ende Juli gegen 11 Uhr (Gitter-Azimut)
t0 = time.time()
log = lambda *a: print('%6.1f s' % (time.time() - t0), *a, flush=True)
ss = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - .055)
LUM = np.array([.2126, .7152, .0722], np.float32)


# ---------------------------------------------------------------- Gelände (1 m, Pixelmitten auf ganzen Metern -2560..2560)
def gelaende():
    q = ROH + 'gelaende/dgm_spiel.tif'; fertig = os.path.exists(q) and (os.path.exists(ROH + 'gelaende/FERTIG') or os.environ.get('BODEN_DGM') == '1')
    cache = Z + ('gelaende_1m.npz' if fertig else 'gelaende_1m_vorlaeufig.npz')
    import glob
    aend = sorted(glob.glob(ROH + 'gelaende/aenderung_*.tif')) if fertig else []          # Änderungen anderer Bausteine (Türme aus dem DGM geschnitten …)
    if os.path.exists(cache) and (not fertig or os.path.getmtime(cache) > max(os.path.getmtime(f) for f in [q] + aend)):
        G = dict(np.load(cache)); G['quelle'] = str(G['quelle']); return G
    if fertig:
        with rasterio.open(q) as d: y = d.read(1).astype(np.float32)
        for f in aend:                                                                     # wie gelaende_hoehe.py: Wert = neues y, NaN = unverändert
            with rasterio.open(f) as d: a = d.read(1).astype(np.float32)
            if a.shape == y.shape: y = np.where(np.isfinite(a), a, y); log('Gelände: Änderung', os.path.basename(f), int(np.isfinite(a).sum()), 'Punkte')
        quelle = 'gelaende/dgm_spiel.tif' + ''.join(' + ' + os.path.basename(f) for f in aend)
    else:                                                            # vorläufig: TINITALY 10 m, kubisch auf 1 m
        D = np.load(Z + 'dgm_10m.npz'); h = D['h']; x0 = float(D['x0'])
        k = np.arange(-2560, 2561, dtype=np.float32); jj, ii = np.meshgrid((k - (x0 + 5)) / 10, (k - (x0 + 5)) / 10, indexing='ij')
        y = nd.map_coordinates(h, [jj, ii], order=3).astype(np.float32); quelle = 'TINITALY 10 m (vorläufig)'
    assert y.shape == (5121, 5121), y.shape
    y = np.where(np.isfinite(y), y, nd.generic_filter(np.nan_to_num(y), np.max, 3)).astype(np.float32)
    g1 = nd.gaussian_filter(y, .8); gz, gx = np.gradient(g1)
    hang = np.degrees(np.arctan(np.hypot(gx, gz))).astype(np.float16)
    g4 = nd.gaussian_filter(y, 4.); fz, fx = np.gradient(g4); fl = np.hypot(fx, fz) + 1e-6
    G = dict(y=y, hang=hang, fx=(-fx / fl).astype(np.float16), fz=(-fz / fl).astype(np.float16),
             kr_f=nd.laplace(nd.gaussian_filter(y, 1.5)).astype(np.float16), kr_g=nd.laplace(nd.gaussian_filter(y, 6.)).astype(np.float16),
             tpi=(y - nd.gaussian_filter(y, 15.)).astype(np.float16), quelle=quelle)
    np.savez(cache, **G); log('Gelände', quelle, 'gespeichert'); return G


def probe(f, x, z, x0, z0, s, order=1):
    return nd.map_coordinates(f, [(z - z0) / s, (x - x0) / s], order=order, mode='nearest', prefilter=order > 1).astype(np.float32)


# ---------------------------------------------------------------- Rauschen und Muster im Weltraum (Karte und Fein gleich)
_GIT = {}
def gitter(saat, n=256):
    if saat not in _GIT: _GIT[saat] = np.random.default_rng(saat).random((n, n)).astype(np.float32)
    return _GIT[saat]


def rauschen(x, z, skala, saat, okt=1):
    s, a, t = 0, 1., 0
    for o in range(okt):
        f = 2 ** o
        s = s + a * nd.map_coordinates(gitter(saat * 31 + o), [z / skala * f + 37.1 * o, x / skala * f + 11.3 * o], order=1, mode='grid-wrap')
        t += a; a *= .5
    return s / t


_SPL = {}
def glatt_rauschen(x, z, skala, saat, okt=1):
    """wie rauschen, aber kubisch interpoliert (für Verläufe)"""
    s, a, t = 0, 1., 0
    for o in range(okt):
        f = 2 ** o; k = saat * 31 + o
        if k not in _SPL: _SPL[k] = nd.spline_filter(gitter(k), mode='grid-wrap')
        s = s + a * nd.map_coordinates(_SPL[k], [z / skala * f + 37.1 * o, x / skala * f + 11.3 * o], order=3, mode='grid-wrap', prefilter=False)
        t += a; a *= .5
    return s / t


def hash2(a, b, s):
    h = (a.astype(np.uint64) * np.uint64(0x9E3779B1) ^ b.astype(np.uint64) * np.uint64(0x85EBCA77) ^ np.uint64(s * 0xC2B2AE3D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15); h = (h * np.uint64(0x2C1B3C6D)) & np.uint64(0xFFFFFFFF); h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & np.uint64(0xFFFFFFFF); h ^= h >> np.uint64(15)
    return (h & np.uint64(0xFFFFFF)).astype(np.float32) / 16777216.


def zellen(x, z, zelle, saat):
    """Abstand zum nächsten Kronenmittelpunkt (gestreute Punkte je Zelle), geteilt durch den Kronenradius: < 1 = in der Krone"""
    ci, cj = np.floor(x / zelle).astype(np.int64), np.floor(z / zelle).astype(np.int64)
    best = np.full(x.shape, 9., np.float32); rang = np.zeros(x.shape, np.float32)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            a, b = ci + di, cj + dj
            px = (a + hash2(a, b, saat)) * zelle; pz = (b + hash2(a, b, saat + 1)) * zelle
            r = zelle * (.38 + .3 * hash2(a, b, saat + 2))
            d = np.hypot(x - px, z - pz) / r
            neu = d < best; best = np.where(neu, d, best); rang = np.where(neu, hash2(a, b, saat + 3), rang)
    return best, rang


_KLUT = None
def kronen_feld(x, z):
    """Nachempfundene Kronen: Worley-Zellen 5,2 m, Größe je Zelle verschieden, ausgefranste Ränder (Feld kn, Abstand d, Zufall je Zelle)"""
    d, r = zellen(x, z, 5.2, 11)
    kn = 1 - d + .25 * (rauschen(x, z, 3., 5) - .5) + .16 * (rauschen(x, z, 1.1, 6) - .5) + .14 * (r - .5)
    return kn, d, r


def kronen_schwelle(ziel):
    """Schwelle für das Kronenfeld kn, so dass der Flächenanteil kn > Schwelle dem Baumanteil entspricht (einmal ausgemessen)"""
    global _KLUT
    if _KLUT is None:
        g = np.arange(0, 600, .5, dtype=np.float32); x, z = np.meshgrid(g + 7000, g - 9000)
        kn = kronen_feld(x, z)[0].ravel()
        _KLUT = np.quantile(kn, np.linspace(0, 1, 201))
    return np.interp(1 - np.clip(ziel, 0, 1), np.linspace(0, 1, 201), _KLUT)


# ---------------------------------------------------------------- Bäume des Bausteins Bäume (baeume.json): Kronen genau dort, wo das Spiel Bäume stellt
_BM = None
def baumliste():
    global _BM
    if _BM is None:
        from scipy.spatial import cKDTree
        for q in (WT + 'assets/cinque/baeume.json', ROH + 'wald/out/baeume.json'):
            if os.path.exists(q): break
        else: _BM = False; return _BM
        J = json.load(open(q)); I = np.array([e[:6] for e in J['instanzen']], np.float32)
        _BM = dict(I=I, arten=J['arten'], baum=cKDTree(I[:, :2].astype(np.float64)), quelle=q)
        log('Bäume', len(I), J['arten'], q)
    return _BM


# Kronen je Art relativ zur Waldfarbe des Satelliten (Helligkeit, Ton): Lärche im Sommer hell und gelbgrün, Fichte und Zirbe dunkel
ARTFAKTOR = dict(laerche=(1.28, 1.30, 1.05), zirbe=(.88, .90, .92), fichte=(.78, .80, .84), latsche=(.92, .95, .92), strauch=(1.20, 1.22, 1.0))


def kronen_aus_liste(x, z):
    """Deckung (0..1), Kuppel (0..1, Mitte 1), Art-Farbe (3, h, b), Rang und Waldboden-Anteil aus den nächsten Bäumen"""
    Bm = baumliste(); I = Bm['I']; n = len(I); sh = x.shape
    d, idx = Bm['baum'].query(np.c_[x.ravel(), z.ravel()].astype(np.float64), k=6, distance_upper_bound=7.0, workers=-1)
    gilt = idx < n; idx = np.where(gilt, idx, 0)
    r = np.maximum(I[idx, 3] * .5, .4); hb = I[idx, 2]
    # Kronenrand ausgefranst (Äste, Lücken): Abstand mit Rauschen im Weltraum verzerrt, sonst wären es Scheiben wie mit dem Zirkel
    fr = (1 + .30 * (rauschen(x, z, .8, 91) - .5) + .22 * (rauschen(x, z, 2.1, 92) - .5)).ravel()[:, None]
    u = np.where(gilt, d / r * fr, 9.)
    deck = ss(1.06, .86, u); kup = np.sqrt(np.clip(1 - u * u, 0, 1))
    oben = np.where(deck > .02, hb + kup * r * .6, -1e9)
    k = np.argmax(oben, 1); a = np.arange(len(k))
    deck_max = deck.max(1); kup_t = kup[a, k]; i_t = idx[a, k]
    art = I[i_t, 4].astype(int)
    tab = np.array([ARTFAKTOR.get(nm, (1., 1., 1.)) for nm in Bm['arten']], np.float32)
    farbe = tab[art].T.reshape(3, *sh)
    rang = hash2(i_t.astype(np.int64), np.zeros_like(i_t, dtype=np.int64), 5).reshape(sh)
    boden = np.array([0. if nm in ('latsche', 'strauch') else 1. for nm in Bm['arten']], np.float32)[art].reshape(sh)
    return deck_max.reshape(sh), kup_t.reshape(sh), farbe, rang, boden


# ---------------------------------------------------------------- Bildvorlagen (Poly Haven, CC0): Relief um Mittel 1, je Ausgabeauflösung gefiltert
_TEX = {}
def vorlage(name, meter, px, hoch=6.):
    """Bild linear, je Kanal durch das Mittel geteilt und durch den eigenen Verlauf (σ = Seite/hoch), auf ~px/2 je Bildpunkt verkleinert"""
    k = (name, px)
    if k in _TEX: return _TEX[k]
    a = np.asarray(Image.open(PH + name + '/' + name + '_diff_2k.jpg').convert('RGB'), np.float32) / 255.
    n0 = a.shape[0]; n = int(min(n0, max(32, round(meter / (px / 2)))))
    if n < n0: a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((n, n), Image.LANCZOS), np.float32) / 255.
    a = lin(a).astype(np.float32); a /= a.reshape(-1, 3).mean(0)
    if hoch: a /= np.stack([nd.gaussian_filter(a[..., c], n / hoch, mode='wrap') for c in range(3)], -1)
    _TEX[k] = dict(a=a, n=n, m=meter); return _TEX[k]


def lesen(T, x, z, dreh, versatz=(0, 0)):
    c, s = np.cos(dreh), np.sin(dreh)
    u = ((c * x - s * z) / T['m'] + versatz[0]) * T['n']; v = ((s * x + c * z) / T['m'] + versatz[1]) * T['n']
    return np.stack([nd.map_coordinates(T['a'][..., k], [v, u], order=1, mode='grid-wrap') for k in range(3)], 0)


def gemischt(namen, x, z, px, saat, skala=300.):
    """mehrere Vorlagen über ein weiches Rauschen gemischt (Wiederholung bricht auf), je zwei Drehungen"""
    w = [glatt_rauschen(x, z, skala, saat + i, 2) ** 3 for i in range(len(namen))]; ws = sum(w) + 1e-6
    out = 0
    for i, (n, m) in enumerate(namen):
        T = vorlage(n, m, px)
        r = .5 * lesen(T, x, z, .7 + 1.9 * i, (.13 * i, .71)) + .5 * lesen(T, x, z, 2.3 + 1.1 * i, (.57, .29 * i))
        out = out + r * (w[i] / ws)
    return out


# ---------------------------------------------------------------- OpenStreetMap
_OSM = None
def osm():
    global _OSM
    if _OSM: return _OSM
    J = json.load(open(B + 'osm/wege.json')); t = Transformer.from_crs(4326, 32632, always_xy=True)
    knoten = {}; wege = {}; rel = []
    for e in J['elements']:
        if e['type'] == 'node': knoten[e['id']] = (e['lon'], e['lat'])
        elif e['type'] == 'way': wege[e['id']] = e
        elif e['type'] == 'relation': rel.append(e)
    ids = list(knoten); ll = np.array([knoten[i] for i in ids]); E, N = t.transform(ll[:, 0], ll[:, 1])
    P = {i: (e - E0, N0 - n) for i, e, n in zip(ids, E, N)}
    def linie(w): return [P[n] for n in w['nodes'] if n in P]
    def ringe(teile):                                               # Wege zu geschlossenen Ringen zusammensetzen
        teile = [list(p) for p in teile if len(p) >= 2]; fertig = []
        while teile:
            r = teile.pop()
            while r[0] != r[-1]:
                for k, p in enumerate(teile):
                    if p[0] == r[-1]: r += p[1:]; teile.pop(k); break
                    if p[-1] == r[-1]: r += p[::-1][1:]; teile.pop(k); break
                else: break
            if r[0] == r[-1] and len(r) >= 4: fertig.append(r)
        return fertig
    flaechen = []                                                    # (tags, Polygon)
    for w in wege.values():
        tg = w.get('tags', {}); p = linie(w)
        if len(p) >= 4 and w['nodes'][0] == w['nodes'][-1] and tg and 'highway' not in tg or (tg.get('area') == 'yes' and len(p) >= 4):
            try: flaechen.append((tg, Polygon(p).buffer(0)))
            except Exception: pass
    for r in rel:
        tg = r.get('tags', {})
        if tg.get('type') not in ('multipolygon', 'boundary'): continue
        aus = ringe([linie(wege[m['ref']]) for m in r['members'] if m['type'] == 'way' and m['role'] in ('outer', '') and m['ref'] in wege])
        ein = ringe([linie(wege[m['ref']]) for m in r['members'] if m['type'] == 'way' and m['role'] == 'inner' and m['ref'] in wege])
        if not aus: continue
        try:
            g = unary_union([Polygon(a).buffer(0) for a in aus])
            if ein: g = g.difference(unary_union([Polygon(a).buffer(0) for a in ein]))
            flaechen.append((tg, g))
        except Exception: pass
    linien = [(w.get('tags', {}), LineString(linie(w))) for w in wege.values() if len(linie(w)) >= 2 and w.get('tags')]
    _OSM = dict(flaechen=flaechen, linien=linien); log('OSM', len(flaechen), 'Flächen', len(linien), 'Linien'); return _OSM


# Breite je Wegart (m) und Belag: a = Asphalt, k = Kies/Schotter hell, e = Erde/Pfad, r = Fahrspur (zwei Spuren mit Grasmitte)
def wegart(tg):
    hw = tg.get('highway'); sf = tg.get('surface', ''); tt = tg.get('tracktype', '')
    if hw is None or tg.get('area') == 'yes' or tg.get('tunnel') == 'yes': return None
    try: br = float(str(tg.get('width', '')).replace(',', '.').split()[0])
    except (ValueError, IndexError): br = None
    fest = sf in ('asphalt', 'paved', 'concrete', 'concrete:lanes', 'paving_stones', 'sett', 'cobblestone')
    if hw in ('primary', 'secondary', 'tertiary', 'primary_link', 'secondary_link'): return (br or {'primary': 7., 'secondary': 6.5}.get(hw, 5.5), 'a')
    if hw in ('unclassified', 'residential', 'service', 'living_street', 'road'):
        return (br or (4.5 if hw != 'service' else 3.5), 'a' if (fest or not sf and hw != 'service') else 'k')
    if hw == 'track':
        if fest: return (br or 3.2, 'a')
        return (br or 3.2, 'r' if tt in ('grade4', 'grade5') or sf == 'grass' else 'k')
    if hw in ('path', 'footway', 'bridleway', 'cycleway', 'steps'):
        sc = tg.get('sac_scale', '')
        if sc in ('demanding_alpine_hiking', 'difficult_alpine_hiking'): return None   # Kletterpfade: im Bild kaum zu sehen
        return (br or (1.2 if hw == 'footway' else .9 if sc in ('alpine_hiking', 'demanding_mountain_hiking') else 1.1), 'k' if sf in ('gravel', 'fine_gravel', 'compacted') else 'e')
    return None


def osm_raster(st, x0, z0, b, h):
    """Bedeckung je Bildpunkt (0..1, kantengeglättet) der Wegarten und Flächen in diesem Ausschnitt"""
    px = (st['x1'] - st['x0']) / st['b']; TRa = Affine(px, 0, x0, 0, px, z0)
    O = osm(); rand = 30; box = Polygon([(x0 - rand, z0 - rand), (x0 + b * px + rand, z0 - rand), (x0 + b * px + rand, z0 + h * px + rand), (x0 - rand, z0 + h * px + rand)])
    R = {}
    def bed(geoms, alle=False):
        g = [(gg, 1) for gg in geoms if not gg.is_empty and gg.intersects(box)]
        if not g: return np.zeros((h, b), np.float32)
        # vierfach überabgetastet, dann gemittelt: weiche Kanten
        k = 2
        a = rasterize(g, (h * k, b * k), transform=Affine(px / k, 0, x0, 0, px / k, z0), fill=0, dtype='uint8', all_touched=alle).astype(np.float32)
        return a.reshape(h, k, b, k).mean((1, 3))
    for art in ('a', 'k', 'e', 'r'):
        gg = []; mitte = []
        for tg, ln in O['linien']:
            w = wegart(tg)
            if not w or w[1] != art or not ln.intersects(box): continue
            br = max(w[0], .5)
            gg.append(ln.buffer(br / 2, cap_style=1, join_style=1))
            if art == 'r': mitte.append(ln.buffer(.45, cap_style=1))
        R['weg_' + art] = bed(gg)
        if art == 'r': R['weg_r_mitte'] = bed(mitte)
    def fl(pruef): return bed([g for tg, g in O['flaechen'] if pruef(tg)])
    R['parkplatz'] = fl(lambda t: t.get('amenity') == 'parking' or t.get('highway') in ('service',) and t.get('area') == 'yes')
    R['gebaeude'] = fl(lambda t: 'building' in t)
    # Kies nur um Hütten, Gasthäuser, Liftstationen und große Bauten; Stadel und Heuschober auf der Wiese bekommen nur einen schmalen Tritt
    gross = lambda tg, g: g.area > 150 or any(k in tg for k in ('tourism', 'amenity', 'aerialway', 'shop')) or tg.get('building') in ('hotel', 'commercial', 'retail', 'train_station', 'transportation', 'service')
    geb = [(gross(tg, g), g) for tg, g in O['flaechen'] if 'building' in tg and g.intersects(box)]
    R['gebaeude_saum'] = bed([g.buffer(3.5 if gr else .8) for gr, g in geb])
    R['wasser'] = fl(lambda t: t.get('natural') == 'water' or 'water' in t and t.get('natural') != 'wetland')
    R['piste'] = fl(lambda t: t.get('piste:type') == 'downhill')
    R['geroell'] = fl(lambda t: t.get('natural') == 'scree')
    R['fels'] = fl(lambda t: t.get('natural') == 'bare_rock')
    R['latsche'] = fl(lambda t: t.get('natural') in ('scrub', 'heath'))
    gg = [ln.buffer(3.0) for tg, ln in O['linien'] if tg.get('natural') == 'cliff' and ln.intersects(box)]
    R['fels'] = np.maximum(R['fels'], bed(gg))
    gg = [ln.buffer(1.2) for tg, ln in O['linien'] if tg.get('waterway') in ('stream', 'river') and ln.intersects(box)]
    R['bach'] = bed(gg)
    return R


# ---------------------------------------------------------------- Umkehrung des Bodenshaders (src/berlin.js, bodenMaterial, Weg WALDBODEN)
def shader_vor(t, mg, mr, hell=None):
    """Bildfarbe t (linear, 3 x n) -> Reflexion im Spiel ohne Detailrauschen. mg/mr: Maske G (Wiese), R (Weg)."""
    s = t.sum(0) + .02
    g0 = ss(0, .05, (t[1] - np.maximum(t[0] * .98, t[2])) / s)
    weg = ss(.25, .75, mr); gr = np.maximum(ss(.3, .7, mg) * (1 - weg), g0 * (1 - weg))
    grau = np.tensordot(LUM, t, 1); bunt = (t.max(0) - t.min(0)) / (grau + .02)
    k = (1 - gr) * (.3 + .55 * ss(.3, .9, bunt))
    f1 = t * (1 - k) + (grau * np.array([1.03, 1., .95], np.float32)[:, None]) * k
    hell = grau if hell is None else hell
    gG = 1 - ss(.045, .17, hell)
    l1 = np.tensordot(LUM, f1, 1)
    e = f1 * (1 - gG) + ((l1 * np.array([1.02, 1., .95], np.float32)[:, None]) * .55 + f1 * .45) * 1.25 * gG + .004 * gG
    le = np.maximum(np.tensordot(LUM, e, 1), 1e-3)
    d = e * (.64 * le ** .13) * np.array([.955, 1., 1.055], np.float32)[:, None]
    return d * (1 + gr * (np.array([1.12, 1.18, .86], np.float32)[:, None] - 1))


def shader_umkehr(A, mg, mr):
    """Reflexion A (3, h, b, linear) -> Bildfarbe t, so dass shader_vor(t) ≈ A. Die Helligkeit für „entschattet“ nimmt der Shader
    aus einer gröberen Stufe (Mip +2,5): hier wie dort geglättet."""
    sh = A.shape; t = np.clip((A / .64) ** (1 / 1.13), 1e-4, 1)
    fl = lambda a: a.reshape(3, -1)
    for it in range(10):
        hell = nd.gaussian_filter(np.tensordot(LUM, t, 1), 2.5).reshape(-1)
        F = shader_vor(fl(t), mg.reshape(-1), mr.reshape(-1), hell).reshape(sh)
        t = np.clip(t * (A / np.maximum(F, 1e-5)) ** .85, 1e-4, 1)
    hell = nd.gaussian_filter(np.tensordot(LUM, t, 1), 2.5).reshape(-1)
    F = shader_vor(fl(t), mg.reshape(-1), mr.reshape(-1), hell).reshape(sh)
    return t, float(np.abs(F - A).mean())


# ---------------------------------------------------------------- Zusammensetzen eines Ausschnitts
FARBE = dict(asphalt=np.array([.085, .087, .090]), kies=np.array([.33, .315, .285]), erde=np.array([.165, .145, .118]),
             markierung=np.array([.55, .55, .53]), wasser=np.array([.035, .055, .060]))


def ausschnitt(st, G, F, CH, r0, r1, c0=0, c1=None):
    """Bildzeilen r0..r1 (und Spalten c0..c1) der Stufe st: Reflexion (3, h, b) linear und Maske (3, h, b)"""
    c1 = st['b'] if c1 is None else c1
    px = (st['x1'] - st['x0']) / st['b']
    xs = st['x0'] + (np.arange(c0, c1) + .5) * px; zs = st['z0'] + (np.arange(r0, r1) + .5) * px
    x, z = np.meshgrid(xs.astype(np.float32), zs.astype(np.float32)); h, b = x.shape
    # Gelände
    y = probe(G['y'], x, z, -2560, -2560, 1.)
    hang = probe(G['hang'], x, z, -2560, -2560, 1.); krf = probe(G['kr_f'], x, z, -2560, -2560, 1.); krg = probe(G['kr_g'], x, z, -2560, -2560, 1.)
    tpi = probe(G['tpi'], x, z, -2560, -2560, 1.); fx = probe(G['fx'], x, z, -2560, -2560, 1.); fz = probe(G['fz'], x, z, -2560, -2560, 1.)
    # Satellit (10 m, Zellmitten bei -2555 + 10 i)
    f = np.stack([probe(F['f'][k], x, z, -2555, -2555, 10., 1) for k in range(3)])
    C = np.stack([np.stack([probe(F['C'][c, k], x, z, -2555, -2555, 10., 3) for k in range(3)]) for c in range(3)])
    C = np.clip(C, .004, .8)
    # Kronen (CHM 1 m, Zellmitten bei -2559,5 + i)
    chm = probe(CH['chm'], x, z, CH['o'], CH['o'], 1.); da = probe(CH['da'], x, z, CH['o'], CH['o'], 1.) > .5
    O = osm_raster(st, st['x0'] + c0 * px, st['z0'] + r0 * px, b, h)

    # --- Bäume und Latschen: Kronen aus der Baumliste (sonst CHM/Satellit) ---
    BM = baumliste()
    if BM:                                                                           # Kronen der Liste, dazu das gemessene Kronendach ohne Listenbaum
        baum_l, kup, artf, rang, unter_wald = kronen_aus_liste(x, z)
        krone_chm = ss(1.0, 2.6, chm) * da
        # Zusatz ohne Messung (WorldCover-Wald ohne Listenbaum): Kronen aus Zellen (Worley), Dichte nach dem Anteil der Satellitenzelle
        fz = np.clip(probe(F['f_zusatz'], x, z, -2555, -2555, 10., 1), 0, 1) if 'f_zusatz' in F else np.zeros_like(x)
        kn, d, rang_s = kronen_feld(x, z); schwelle = kronen_schwelle(fz)
        krone_syn = ss(schwelle - .05, schwelle + .05, kn) * ss(.02, .08, fz) * (1 - ss(48, 62, hang)) * (1 - da)
        baum = np.maximum(np.maximum(baum_l, krone_chm), krone_syn); anteil_l = baum_l / np.maximum(baum, 1e-3)
        anteil_s = np.clip(krone_syn - np.maximum(baum_l, krone_chm), 0, 1) / np.maximum(baum, 1e-3)
        rel = kup; hoch = np.ones_like(baum)
    else:
        krone_chm = ss(1.0, 2.6, chm)
        kn, d, rang = kronen_feld(x, z)
        ziel = np.clip(f[0], 0, 1)
        schwelle = kronen_schwelle(ziel)
        krone_syn = ss(schwelle - .05, schwelle + .05, kn) * ss(.03, .12, ziel)
        baum = np.where(da, krone_chm, krone_syn) * (1 - ss(48, 62, hang))
        hoch = np.where(da, ss(3.5, 7., chm), .8 + .2 * rang)
        rel = np.clip(1 - d, 0, 1); artf = None; unter_wald = hoch; baum_l = baum
    # --- Wiese gegen Fels/Geröll ---
    qv = np.clip(f[1] / (f[1] + f[2] + 1e-4), 0, 1)
    # Muster der Grenze Wiese/Stein aus echten Luftaufnahmen (Poly Haven): „Steinigkeit“ = hell und wenig grün. Wo die Satellitenzelle
    # x % Wiese zeigt, wird Wiese, was in der Aufnahme am wenigsten steinig ist – so bekommen die Grenzen die Formen echter Almböden
    muster_t = gemischt([('aerial_rocks_01', 80.), ('aerial_rocks_04', 80.)], x, z, px, 101, 400.)
    Lm = np.tensordot(LUM, muster_t, 1); ge = (muster_t[1] - .5 * (muster_t[0] + muster_t[2])) / (Lm + .05)
    muster = nd.gaussian_filter(np.log(Lm + .05) - 1.6 * ge, max(.6, .5 / px))
    gel = (np.clip(hang, 0, 60) - 28) / 12. + krg * -6. + krf * -1.5 + tpi * .25    # steil, Rücken, Kanten: eher Fels
    gel = gel - nd.gaussian_filter(gel, 6. / px)                                     # nur innerhalb der 10-m-Zelle verteilen, der Anteil bleibt
    ra = (glatt_rauschen(x, z, 9., 7, 2) - .5) * 2
    fl = 0
    for k in range(-5, 6):                                                           # Streifen in Falllinie (Geröllrinnen, Rasenzungen)
        fl = fl + rauschen(x + fx * k * 2.4, z + fz * k * 2.4, 3.2, 8)
    fl = (fl / 11 - .5) * 2 / .29
    sh = ss(14., 30., hang)
    ra = ra * (1 - sh) + fl * .37 * sh
    muster = muster * (1 - .45 * sh)
    from scipy.special import ndtr
    kal = st.get('kal') or dict(m=float(muster.std()), mm=float(muster.mean()), g=float(gel.std()), r=float(ra.std()))
    P = .6 * (muster - kal['mm']) / kal['m'] + .35 * gel / kal['g'] + .2 * ra / kal['r']
    kal.setdefault('p', float(P.std())); st['kal'] = kal
    P = ndtr(P / kal['p'])                                                           # etwa gleichverteilt 0..1 (Maße aus dem Eichfenster)
    wiese = ss(-.14, .14, qv - P)
    wiese = np.clip(wiese + .7 * O['piste'] * ss(.25, .5, qv), 0, 1)
    nicht_wiese = 1 - wiese
    fels = ss(36, 50, hang) * nicht_wiese
    fels = np.maximum(fels, O['fels'] * ss(25, 40, hang) * nicht_wiese)
    geroell = nicht_wiese - fels

    # --- Farben (Reflexion, linear) ---
    CT, CV, CR = C[0], C[1], C[2]
    # Wiese: Relief aus Luftaufnahmen von Almwiesen mit Steinen; Pisten glatter und etwas heller
    dw = gemischt([('aerial_rocks_01', 80.), ('rocky_terrain_02', 90.), ('aerial_grass_rock', 15.), ('aerial_rocks_04', 80.)], x, z, px, 211, 260.)
    dw = 1 + (dw - 1) * (.85 - .35 * O['piste'])[None]
    tw = (1 + .16 * (glatt_rauschen(x, z, 40., 21, 3) - .5) * 2)[None]               # Flecken (trocken/feucht) unterhalb der Satellitenzelle
    trocken = ss(.5, 1., tpi) * .08                                                  # Rücken gelblicher
    col_w = CV * dw * tw * (1 + np.array([.10, .04, -.10], np.float32)[:, None, None] * trocken * 6)
    col_w *= (1 + .06 * O['piste'])[None]
    # einzelne Blöcke in der Wiese (Felssturz um die Türme, Lesesteine): Dichte nach Steinanteil der Satellitenzelle
    ds, rs = zellen(x, z, 3.2, 71)
    stein = ss(.32, .22, ds) * (rs < .04 + .30 * np.clip(1 - qv, 0, 1) ** 2) * ss(.6, .3, px)
    col_w = col_w * (1 - stein[None]) + CR * (.55 + .3 * rs)[None] * stein[None]
    # Geröll: hell, körnig, in Falllinie gestreift
    # Vorlagen mit Steinen von 0,3–3 m (Luftaufnahmen); Nahaufnahmen (Zentimetersteine) mitteln sich bei 0,5 m zu einer glatten Fläche
    dg = gemischt([('aerial_rocks_02', 50.), ('aerial_ground_rock', 20.), ('rocky_terrain_03', 90.)], x, z, px, 307, 150.)
    dg = np.tensordot(np.ones(3) / 3, dg, 1)[None] * .7 + dg * .3                   # Steine grau, Farbe aus dem Satelliten
    dg = np.clip(1 + (dg - 1) * 2.0, .3, 2.2)
    st_r = 0
    L = 14. if px < .5 else 22.
    for k in range(-6, 7):                                                           # Richtungsweichzeichnen von Rauschen entlang der Falllinie
        st_r = st_r + rauschen(x + fx * k * L / 6, z + fz * k * L / 6, 1.6 if px < .5 else 2.5, 41)
    st_r = (st_r / 13 - .5) * 2
    if px < .7:                                                                      # Blöcke 0,8 und 1,7 m mit dunkleren Fugen (nur im Feinbild)
        dm, rm = zellen(x, z, 1.7, 77); dm2, rm2 = zellen(x + 13.1, z - 7.7, .8, 78)
        mosaik = (.84 + .32 * rm) * (1 - .25 * ss(.72, 1.0, dm)) * (.92 + .16 * rm2) * (1 - .12 * ss(.75, 1.0, dm2))
        kal.setdefault('mos', float(mosaik.mean())); mosaik = mosaik / kal['mos']   # Mittel 1: Karte und Feinbild bleiben gleich hell
    else:
        mosaik = 1.
    col_g = CR * dg * (1 + .14 * st_r)[None] * (1 + .10 * (glatt_rauschen(x, z, 25., 43, 2) - .5) * 2)[None] * np.asarray(mosaik)[None]
    # Fels: graues, verwittertes Dolomitgestein, Schichtbänder, dunkle Wasserstreifen in Falllinie
    dfe = gemischt([('marble_cliff_05', 20.), ('marble_cliff_04', 13.)], x, z, px, 401, 120.)
    dfe = np.tensordot(np.ones(3) / 3, dfe, 1)[None] * .6 + dfe * .4
    schritt_y = px * np.tan(np.radians(np.clip(hang, 0, 80)))                     # Höhe je Bildpunkt (gegen Flimmern der Bänder)
    yb = y + 2.5 * (glatt_rauschen(x, z, 60., 47, 2) - .5)
    band = (rauschen(yb * 0 + 0, yb, 1.7, 49) - .5) * ss(3., 1., schritt_y) + (rauschen(yb * 0 + 3, yb, 5.5, 50) - .5) * ss(8., 2.5, schritt_y)
    wst = 0
    for k in range(-6, 7):
        wst = wst + rauschen(x + fx * k * 4, z + fz * k * 4, 3.0, 53)
    wst = np.clip((wst / 13 - .5) * 3.5, -1, 1)
    grau_f = np.tensordot(LUM, CR, 1)[None]
    col_f = (CR * .55 + grau_f * .45) * .86 * dfe * (1 + .22 * band)[None] * (1 - .16 * np.clip(wst, 0, 1) * ss(40, 60, hang))[None]
    # Bäume: Kronen mit Relief; Latschen dunkler und dichter
    # Die Satellitenfarbe des Waldes enthält die Schatten im Bestand; besonnte Kronen sind heller (Schatten zeichnet das Spiel selbst).
    # Mit Baumliste: Farbe der Art, im Großen nach dem Satelliten (Verhältnis zum Mittel der Waldfarbe)
    if artf is not None:
        nadel = 1 + .20 * (rauschen(x, z, .55, 81) - .5) * 2 + .10 * (rauschen(x, z, 1.4, 82) - .5) * 2
        col_l = CT * 1.0 * artf * (.68 + .52 * rel)[None] * (1 + .14 * (rang - .5))[None] * nadel[None]
        col_c = CT * .95 * (1 + .25 * (glatt_rauschen(x, z, 2.2, 83) - .5) * 2)[None] * nadel[None]
        col_s = CT * .95 * (.72 + .5 * np.clip(1 - d, 0, 1))[None] * (1 + .12 * (rang_s - .5))[None] * nadel[None]
        anteil_c = np.clip(1 - anteil_l - anteil_s, 0, 1)
        col_b = col_l * anteil_l[None] + col_c * anteil_c[None] + col_s * anteil_s[None]
    else:
        col_b = CT * 1.55 * (.72 + .56 * rel)[None] * (1 + .12 * (rang - .5))[None] * (1 - .18 * (1 - hoch))[None]
    w_b = baum; w_rest = 1 - w_b
    A = col_b * w_b[None] + (col_w * wiese[None] + col_g * geroell[None] + col_f * fels[None]) * w_rest[None]
    # leichte Verdeckung in Rinnen und Mulden (kein Sonnenschatten)
    rinne = np.clip(-(krg * 40 + tpi * .15), 0, 1)
    A *= (1 - .10 * rinne)[None]
    # Bäche: feuchter, dunkler Saum
    A *= (1 - .25 * O['bach'] * (1 - w_b))[None]

    # --- Wege und Plätze ---
    weg = np.zeros((h, b), np.float32)
    k_kies = np.clip(O['weg_k'] + O['parkplatz'] * 0 + O['gebaeude_saum'] * .85, 0, 1)
    asph = np.clip(O['weg_a'] + O['parkplatz'] * .6, 0, 1)
    kiesf = FARBE['kies'][:, None, None] * (.75 * dg + .25) * (1 + .08 * (rauschen(x, z, .9, 61) - .5))[None]
    erdef = np.where((geroell + fels > wiese)[None], CR * 1.07 * (.8 * dg + .2), FARBE['erde'][:, None, None] * (.7 * dw + .3))
    asphf = FARBE['asphalt'][:, None, None] * (1 + .12 * (rauschen(x, z, .7, 63) - .5) + .06 * (glatt_rauschen(x, z, 9., 64) - .5))[None]
    spur = O['weg_r'] * (1 - .8 * O['weg_r_mitte'])
    for maske, farbe in ((O['weg_e'], erdef), (spur, erdef), (k_kies, kiesf), (np.clip(O['parkplatz'] * .4, 0, 1), kiesf), (asph, asphf)):
        A = A * (1 - maske[None]) + farbe * maske[None]
        weg = np.maximum(weg, maske)
    if px < .5:                                                                      # Randlinien der Passstraße (nur im Feinbild sichtbar)
        pass
    A = A * (1 - O['wasser'][None]) + FARBE['wasser'][:, None, None] * O['wasser'][None]

    # --- Maske: R befestigt/Weg, G Wiese, B Waldboden (unter Kronen) ---
    mr = np.clip(np.maximum(weg, O['gebaeude']), 0, 1)
    mg = np.clip(wiese * w_rest * (1 - weg), 0, 1)
    # Waldboden nur unter Bäumen, die das Spiel auch stellt, und nur im Bestand: unter einzelnen Bäumen auf der Wiese bleibt Gras
    dicht = nd.gaussian_filter(baum_l, 6. / px)
    mb = np.clip(ss(.35, .75, baum_l) * unter_wald * ss(.30, .55, dicht) * (1 - weg), 0, 1)
    return A.astype(np.float32), np.stack([mr, mg, mb]).astype(np.float32), dict(baum=baum, wiese=wiese, fels=fels, geroell=geroell)


_G = None
def daten():
    global _G
    G = _G = gelaende(); log('Gelände aus', G['quelle'])
    G = {k: (v.astype(np.float32) if isinstance(v, np.ndarray) and v.dtype == np.float16 else v) for k, v in G.items()}
    F = dict(np.load(Z + 'farben_10m.npz'))
    F['CT_mittel'] = np.median(F['C'][0].reshape(3, -1)[:, F['f'][0].ravel() > .5], 1).astype(np.float32)
    kq = ROH + 'wald/kronen_spiel.npz'                                               # Kronenhöhe des Bausteins Bäume (Pixelmitte auf ganzen Metern)
    if os.path.exists(kq):
        h = np.load(kq)['h'].astype(np.float32); CH = dict(chm=np.nan_to_num(h), da=np.isfinite(h).astype(np.float32), o=-2560.)
    else:
        CH = dict(chm=np.load(Z + 'chm_1m.npy').astype(np.float32), da=np.load(Z + 'chm_da_1m.npy').astype(np.float32), o=-2559.5)
    return G, F, CH


def stufe(name, streifen=384, probe_r=None):
    st = STUFEN[name]; G, F, CH = daten()
    H, W = st['h'], st['b']
    bild = np.zeros((H, W, 3), np.uint8); mk = np.zeros((H, W, 3), np.uint8)
    fehler = []
    zeilen = range(0, H, streifen) if probe_r is None else [probe_r]
    px = (st['x1'] - st['x0']) / st['b']
    # Eichfenster an den Türmen: Streuung der Musterfelder, für alle Streifen dieser Stufe gleich (keine Nähte)
    kx0, kz0 = 1400 - 256 * px, -300 - 256 * px
    ke = dict(x0=kx0, x1=kx0 + 512 * px, z0=kz0, z1=kz0 + 512 * px, b=512, h=512)
    ausschnitt(ke, G, F, CH, 0, 512); st['kal'] = ke['kal']; log(name, 'Eichung', st['kal'])
    rand = int(np.ceil(22 / px))
    # Das Spiel liest die Maske aus maske.jpg (1,25 m, bilinear). Für andere Stufen als die Karte rechnet die Umkehrung mit genau dieser Maske
    mspiel = None
    if name != 'karte' and os.path.exists(ARB + 'maske.png'):
        mspiel = np.asarray(Image.open(ARB + 'maske.png').convert('RGB'), np.float32).transpose(2, 0, 1) / 255.
        mpx = (MASKE['x1'] - MASKE['x0']) / MASKE['b']
    for r0 in zeilen:
        r1 = min(H, r0 + streifen)
        A, M, _ = ausschnitt(st, G, F, CH, r0 - rand, r1 + rand)
        A, M = A[:, rand:-rand], M[:, rand:-rand]
        if mspiel is not None:
            xs = st['x0'] + (np.arange(W) + .5) * px; zs = st['z0'] + (np.arange(r0, r1) + .5) * px; xx, zz = np.meshgrid(xs, zs)
            M = np.stack([probe(mspiel[k], xx, zz, MASKE['x0'] + mpx / 2, MASKE['z0'] + mpx / 2, mpx) for k in range(3)])
        t, e = shader_umkehr(A, M[1], M[0]); fehler.append(e)
        bild[r0:r1] = (np.clip(srgb(t.reshape(3, r1 - r0, W)), 0, 1) * 255 + .5).astype(np.uint8).transpose(1, 2, 0)
        if mk is not None: mk[r0:r1] = (M * 255 + .5).astype(np.uint8).transpose(1, 2, 0)
        log(name, 'Zeilen', r0, r1, 'Umkehrfehler %.4f' % e)
    return bild, mk


def spielansicht(bild, mk, st, ziel, G=None):
    """Kontrollbild von oben, wie es das Spiel ungefähr zeigt: Shader vorwärts (Reflexion), dazu Sonne aus boden.json auf dem DGM und Himmelslicht"""
    t = lin(bild.astype(np.float32) / 255.).transpose(2, 0, 1)
    m = mk.astype(np.float32).transpose(2, 0, 1) / 255.
    A = shader_vor(t.reshape(3, -1), m[1].reshape(-1), m[0].reshape(-1), nd.gaussian_filter(np.tensordot(LUM, t, 1), 2.5).reshape(-1)).reshape(t.shape)
    G = G or gelaende(); px = (st['x1'] - st['x0']) / st['b']
    xs = st['x0'] + (np.arange(st['b']) + .5) * px; zs = st['z0'] + (np.arange(st['h']) + .5) * px
    x, z = np.meshgrid(xs, zs); y = probe(G['y'].astype(np.float32), x, z, -2560, -2560, 1.)
    gz, gx = np.gradient(y, px); nrm = np.sqrt(gx ** 2 + gz ** 2 + 1)
    az, el = np.radians(SONNE['azimut']), np.radians(SONNE['hoehe'])
    sx, sz, sy = np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)
    cosi = np.clip((-gx * sx - gz * sz + sy) / nrm, 0, 1)
    sonne = np.array([1., .929, .827], np.float32)[:, None, None]                   # 0xffedd3
    L = A * (7.4 / np.pi * cosi[None] * sonne + .8 * ((1 + 1 / nrm) / 2)[None] * np.array([.85, .95, 1.1], np.float32)[:, None, None])
    k = .30 / max(float(np.median(np.tensordot(LUM, L, 1))), 1e-4)                 # Belichtung wie eine Kamera: Median auf 0,30
    Image.fromarray((agx(L * k) * 255 + .5).astype(np.uint8).transpose(1, 2, 0)).save(ziel, quality=90)


def agx(c):
    """AgX wie three.js (r180): c linear sRGB (3, ...) nach Belichtung -> sRGB 0..1"""
    sh = c.shape; c = c.reshape(3, -1).astype(np.float64)
    zu2020 = np.array([[.6274, .3293, .0433], [.0691, .9195, .0113], [.0164, .0880, .8956]])
    ein = np.array([[.856627153315983, .137318972929847, .11189821299995], [.0951212405381588, .761241990602591, .0767994186031903],
                    [.0482516061458583, .101439036467562, .811302368396859]]).T
    aus = np.array([[1.1271005818144368, -.1413297634984383, -.14132976349843826], [-.11060664309660323, 1.157823702216272, -.11060664309660294],
                    [-.016493938717834573, -.016493938717834257, 1.2519364065950405]]).T
    von2020 = np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]])
    c = ein @ (zu2020 @ c)
    c = np.clip((np.log2(np.maximum(c, 1e-10)) + 12.47393) / (4.026069 + 12.47393), 0, 1)
    x2 = c * c; x4 = x2 * x2
    c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + .4298 * x2 + .1191 * c - .00232
    c = von2020 @ np.maximum(aus @ c, 0) ** 2.2
    return np.clip(c, 0, 1).reshape(sh).astype(np.float32)


def vorschau(bild, mk, st, breite, ziel):
    """Spielansicht verkleinert auf breite Bildpunkte"""
    f = breite / st['b']; b, h = breite, round(st['h'] * f)
    k = dict(st, b=b, h=h)
    spielansicht(np.array(Image.fromarray(bild).resize((b, h), Image.LANCZOS)), np.array(Image.fromarray(mk).resize((b, h), Image.BILINEAR)), k, ziel, _G)


def packen(png, jpg, binr, block=8):
    werkzeug = ARB + 'astc'
    if not os.path.exists(werkzeug): subprocess.run(['swiftc', '-O', WT + 'tools/astc.swift', '-o', werkzeug], check=True)
    tmp = ARB + os.path.basename(binr) + '.neu'                                     # erst fertig schreiben, dann tauschen (andere bauen gleichzeitig)
    print(subprocess.run([werkzeug, str(block), png, tmp], check=True, capture_output=True, text=True).stdout.strip(), flush=True)
    with open(tmp, 'ab') as g: g.write(hashlib.sha1(open(jpg, 'rb').read()).digest())
    os.replace(tmp, binr)


def jpg_speichern(bild, ziel, **opt):
    """JPEG erst neben den Zwischenständen schreiben, dann in einem Zug an seinen Platz (andere Bausteine bauen gleichzeitig)"""
    tmp = ARB + os.path.basename(ziel) + '.neu.jpg'; Image.fromarray(bild).save(tmp, **opt); os.replace(tmp, ziel)


def boden_json():
    J = dict(fein=dict(datei='fein.jpg', **{k: STUFEN['fein'][k] for k in ('x0', 'x1', 'z0', 'z1')}),
             karte=dict(datei='karte.jpg', **{k: STUFEN['karte'][k] for k in ('x0', 'x1', 'z0', 'z1')}),
             maske=dict(datei='maske.jpg', **{k: MASKE[k] for k in ('x0', 'x1', 'z0', 'z1')}),
             sonne=SONNE, sonne_herkunft='frei gewählt wie src/karten/cinque.js (kein Luftbild, keine Schatten im Bild): klarer Sommertag Ende Juli gegen 11 Uhr, Gitter-Azimut 128°, Höhe 54°',
             aufloesung=dict(karte=1.25, fein=.5, maske=1.25))
    json.dump(J, open(ARB + 'boden.json.neu', 'w'), indent=1, ensure_ascii=False); os.replace(ARB + 'boden.json.neu', OUT + 'boden.json'); log('boden.json', J)


if __name__ == '__main__':
    a = sys.argv[1:] or ['karte', 'fein', 'packen']
    if a[0] == 'probe':                                                              # Probe: Ausschnitt um (x0, z0) mit Breite und Bildpunktgröße
        x0, z0, br, px = map(float, a[1:5]); n = int(br / px)
        STUFEN['probe'] = dict(x0=x0, x1=x0 + br, z0=z0, z1=z0 + br, b=n, h=n)
        bild, mk = stufe('probe', streifen=n)
        Image.fromarray(bild).save(ARB + 'probe.png'); log('Probe', bild.shape, 'Mittel', bild.reshape(-1, 3).mean(0).round(1))
        spielansicht(bild, mk, STUFEN['probe'], ARB + 'probe_spiel.jpg', _G)
        sys.exit(0)
    if 'karte' in a:
        bild, mk = stufe('karte')
        Image.fromarray(bild).save(ARB + 'karte.png', compress_level=1)
        jpg_speichern(bild, OUT + 'karte.jpg', quality=88, subsampling=1, optimize=True)
        Image.fromarray(mk).save(ARB + 'maske.png', compress_level=1)
        jpg_speichern(mk, OUT + 'maske.jpg', quality=82, subsampling=2, optimize=True)   # nur Ersatz für Browser ohne ASTC (fein gemustert, sonst 23 MB)
        log('karte', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), 'JPG %.1f MB' % (os.path.getsize(OUT + 'karte.jpg') / 1e6))
        vorschau(bild, mk, STUFEN['karte'], 2048, ARB + 'karte_spiel.jpg'); del bild, mk
    if 'fein' in a:
        bild, mk = stufe('fein')
        Image.fromarray(bild).save(ARB + 'fein.png', compress_level=1)
        jpg_speichern(np.asarray(Image.fromarray(bild).resize((4096, round(4096 * bild.shape[0] / bild.shape[1])), Image.LANCZOS)), OUT + 'fein.jpg', quality=88, subsampling=1, optimize=True)
        log('fein', bild.shape, 'Mittel RGB', bild.reshape(-1, 3).mean(0).round(1), 'JPG %.1f MB' % (os.path.getsize(OUT + 'fein.jpg') / 1e6))
        vorschau(bild, mk, STUFEN['fein'], 4000, ARB + 'fein_spiel.jpg'); del bild, mk
    if 'packen' in a:
        for e in ('jpg', 'bin'):                                                     # Streubild des Waldbodens wie am Teufelsberg (Poly Haven forest_leaves_04, CC0)
            q = WT + 'assets/teufelsberg/boden/waldboden_farbe.' + e
            if e == 'jpg' and os.path.exists(q) and not os.path.exists(OUT + 'waldboden_farbe.jpg'): open(OUT + 'waldboden_farbe.jpg', 'wb').write(open(q, 'rb').read())
        wj, wb = OUT + 'waldboden_farbe.jpg', OUT + 'waldboden_farbe.bin'               # nur packen, wenn das ASTC fehlt oder nicht zum JPG passt
        if os.path.exists(wj) and (not os.path.exists(wb) or open(wb, 'rb').read()[-20:] != hashlib.sha1(open(wj, 'rb').read()).digest()): packen(wj, wj, wb)
        for n in ('karte', 'fein', 'maske'):
            if os.path.exists(ARB + n + '.png') and os.path.exists(OUT + n + '.jpg'): packen(ARB + n + '.png', OUT + n + '.jpg', OUT + n + '.bin')
    boden_json(); log('FERTIG')
