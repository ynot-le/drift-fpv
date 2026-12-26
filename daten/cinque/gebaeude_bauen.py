# Gebaeude Karte 0 "Cinque Torri" -> assets/cinque/gebaeude/{gebaeude.glb, kollision.json, gebaeude.json, umrisse.json}
# Format wie Teufelsberg (daten/teufelsberg/gebaeude_bauen.py, docs/VERTRAG-teufelsberg.md): Netze wand_<stil>__<kx>_<kz> (1280-m-Kacheln),
# Waende reichen 0,5 m unter das Gelaende, jede Ecke traegt ihre Fusshoehe (_SOCKEL), KHR_mesh_quantization, Kollision mit absoluten Hoehen.
# Grundrisse: Edifici del Veneto 2022 (IODL 2.0, um 4/4 m auf das LiDAR verschoben), dazu OSM-Gebaeude, die dort fehlen. Hoehen aus dem Oberflaechenmodell
# (kronen_spiel.npz: CHM 2021 bzw. nDSM PST, enthaelt die Daecher): Traufe = 5. Perzentil, First = 97. Perzentil der Dachflaeche; ohne Messung Vorgabe
# nach Groesse. Satteldach entlang der langen Seite des kleinsten umschliessenden Rechtecks, 0,45 m Ueberstand, Stirnbrett; flach, wo das Modell keinen
# First zeigt. Stile (assets/cinque/fassaden, tools/fassaden/alpin_textur.py): Sockelgeschoss Bruchstein, darueber Laerchenholz (Huetten), Putz
# (Haeuser am Pass), Stadel, Beton (Liftstationen); Dach Stehfalzblech oder Schindeln. Die Daecher sind Wand-Netze (wand_alpin_blech/_schindel):
# das Luftbild (Sentinel-2, 10 m) zeigt keine Daecher. Bauart je Haus nachempfunden (siehe docs/QUELLEN-cinque.md, "Nicht echt").
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/gebaeude_bauen.py ~/drift/roh/cinque <ausgabeordner> assets/cinque/fassaden/fassaden.json
import json, os, sys, math, hashlib, struct, collections
import numpy as np, rasterio
from shapely.geometry import shape, Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import make_valid, constrained_delaunay_triangles as cdt
from shapely.affinity import rotate
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, FEIN

R, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
UNTER, UEBER, EG = .5, .45, 2.9                                   # Waende unter das Gelaende, Dachueberstand, Hoehe Sockelgeschoss
KACHEL = 2560                                                      # Kachelgroesse der Netze: 2 x 2 im Raster (Viertel um die Mitte), hoechstens 32 Netze.
# Mit 1280 m waren es 89 Netze und am teuersten Blick 95 Zeichenaufrufe fuer 10 000 Dreiecke (budget_raster 23.12.); die Haeuser sind so klein, dass
# das Aussortieren nach Blickfeld kaum Dreiecke spart.
with rasterio.open(R + '/gelaende/dgm_spiel.tif') as r: GY = r.read(1).astype(np.float64)   # Zeile = z + 2560, Spalte = x + 2560
def gel(x, z):
    x = np.asarray(x, float); z = np.asarray(z, float); u = np.clip(x + 2560, 0, 5119.999); v = np.clip(z + 2560, 0, 5119.999)
    i = np.floor(u).astype(int); j = np.floor(v).astype(int); fu = u - i; fv = v - j
    return GY[j, i] * (1 - fu) * (1 - fv) + GY[j, i + 1] * fu * (1 - fv) + GY[j + 1, i] * (1 - fu) * fv + GY[j + 1, i + 1] * fu * fv
def zufall(i, n=0): return int(hashlib.md5(f'{i}-{n}'.encode()).hexdigest()[:8], 16) / 2**32
def pz(g):
    if g is None or g.is_empty: return []
    if g.geom_type == 'Polygon': return [g]
    return [q for x in getattr(g, 'geoms', []) for q in pz(x)]
def dreiecke(P):
    out = []
    for q in pz(P):
        if q.area < 1e-4: continue
        try: T = cdt(q)
        except Exception: continue
        out += [np.array(t.exterior.coords)[:3] for t in T.geoms]
    return out

# ---------------------------------------------------------------- Grundrisse
# Edifici liegt gegenueber dem PST-LiDAR (und dem Gelaende daraus) um rund 5,7 m versetzt: bester Abgleich der Dachhoehen innerhalb der Grundrisse
# bei x +4 m, z +4 m (43 Gebaeude mit LiDAR, mittlere nDSM-Hoehe 2,23 -> 2,80 m); OSM passt ohne Verschiebung (bester Wert -1/-1, kaum besser).
VERSATZ_EDIFICI = (4.0, 4.0)
t7 = Transformer.from_crs(7795, 32632, always_xy=True); ll = Transformer.from_crs(4326, 32632, always_xy=True)
def zu_spiel(P, t, dx=0., dz=0.):
    def ring(c): c = np.asarray(c)[:, :2]; e, n = t.transform(c[:, 0], c[:, 1]); return np.c_[e - E0 + dx, N0 - n + dz]
    return make_valid(Polygon(ring(P.exterior.coords), [ring(h.coords) for h in P.interiors])).buffer(0)
im_raster = lambda g: abs(g.centroid.x) < 2545 and abs(g.centroid.y) < 2545
haus = []
for f in json.load(open(R + '/gebaeude/roh/edifici_veneto_feb2022.json'))['features']:
    p = f['properties']
    for q in pz(shape(f['geometry'])):
        for gg in pz(zu_spiel(q, t7, *VERSATZ_EDIFICI)):
            if im_raster(gg) and gg.area >= 5: haus.append(dict(fp=gg.simplify(.15), quelle='edifici', ty=p['edi_ty'], uso=p['edi_uso'], name='', tags={}))
osm = json.load(open(R + '/osm/overpass_bauten.json'))['elements']; kn = {e['id']: (e['lon'], e['lat']) for e in osm if e['type'] == 'node' and 'lon' in e}
def osm_poly(e):
    q = [kn[i] for i in e.get('nodes', []) if i in kn]
    if len(q) < 4: return None
    lo, la = np.array(q).T; ee, nn = ll.transform(lo, la); return make_valid(Polygon(np.c_[ee - E0, N0 - nn])).buffer(0)
doppelt = 0
for e in osm:                                                                      # OSM-Gebaeude: Namen und Art an Edifici geben, fehlende ergaenzen
    t = e.get('tags', {})
    if e['type'] != 'way' or not ('building' in t or t.get('aerialway') == 'station'): continue
    g = osm_poly(e)
    if g is None or g.is_empty or not im_raster(g) or g.area < 5: continue
    treffer = [h for h in haus if h['fp'].distance(g) < 1 and h['fp'].intersection(g).area > .3 * min(g.area, h['fp'].area)]
    for h in treffer:
        h['tags'] = {**t, **h['tags']}
        if t.get('name') and not h['name']: h['name'] = t['name']
    if treffer: doppelt += 1; continue
    for gg in pz(g): haus.append(dict(fp=gg.simplify(.15), quelle='osm', ty='osm', uso=t.get('building', ''), name=t.get('name', ''), tags=dict(t)))
from shapely.strtree import STRtree
baum = STRtree([h['fp'] for h in haus])
for e in osm:                                                                      # benannte Punkte (Huetten, Gasthaeuser, Liftstationen): Haus darunter, sonst das naechste bis 12 m
    t = e.get('tags', {})
    if e['type'] != 'node' or 'lon' not in e: continue
    wichtig = t.get('tourism') in ('alpine_hut', 'hotel', 'wilderness_hut', 'guest_house', 'museum') or t.get('amenity') in ('restaurant', 'bar', 'place_of_worship') or t.get('aerialway') == 'station' or t.get('building')
    if not wichtig: continue
    ee, nn = ll.transform(e['lon'], e['lat']); p = Point(ee - E0, N0 - nn)
    if not (abs(p.x) < 2560 and abs(p.y) < 2560): continue
    j = baum.nearest(p); h = haus[j]
    if h['fp'].distance(p) > (15 if t.get('aerialway') == 'station' else 12): continue
    for k, v in t.items():
        if k == 'name' and h['name']: continue
        h['tags'].setdefault(k, v)
    if t.get('name') and not h['name']: h['name'] = t['name']
for h in haus:
    t = h['tags']; nm = h['name'].lower()
    h['huette'] = t.get('tourism') in ('alpine_hut', 'hotel', 'wilderness_hut', 'guest_house') or t.get('amenity') in ('restaurant', 'bar') or any(w in nm for w in ('rifugio', 'hotel', 'baita', 'malga', 'cason'))
    h['station'] = not h['huette'] and (t.get('aerialway') == 'station' or t.get('building') in ('train_station', 'transportation') or 'stazione' in nm or 'funivia' in nm or 'seggiovia' in nm)
    h['ruine'] = t.get('building') in ('ruins', 'collapsed') or t.get('ruins') == 'yes' or t.get('historic') == 'ruins'
    h['kirche'] = t.get('building') in ('chapel', 'church') or t.get('amenity') == 'place_of_worship'
print('Grundrisse', len(haus), collections.Counter(h['quelle'] for h in haus), 'OSM schon in Edifici', doppelt, 'mit Namen', sum(1 for h in haus if h['name']),
      'Huetten', sum(h['huette'] for h in haus), 'Stationen', sum(h['station'] for h in haus), 'Ruinen', sum(h['ruine'] for h in haus), flush=True)

# ---------------------------------------------------------------- Hoehen, Dach, Bauart
# Dachhoehen aus dem Oberflaechenmodell kronen_spiel.npz (daten/cinque/wald_hoehe.py): CHM 2021 Cortina (DSM - DTM, enthaelt die Gebaeude; an den
# Huetten wie PST, z. B. Rifugio Cinque Torri 11,6 / 11,7 m), wo es fehlt PST-LiDAR 2009/10. Neuere Bauten zeigen nur Boden und bekommen die Vorgabe.
NDSM = np.load(R + '/wald/kronen_spiel.npz')['h'].astype(np.float32)
def messung(P):
    from shapely import contains_xy
    b = P.bounds; X, Z = np.meshgrid(np.arange(math.floor(b[0]), math.ceil(b[2]) + 1), np.arange(math.floor(b[1]), math.ceil(b[3]) + 1))
    innen = P.buffer(-.6) if P.buffer(-.6).area > 4 else P; m = contains_xy(innen, X.ravel(), Z.ravel())
    if m.sum() < 3: return None
    x, z = X.ravel()[m], Z.ravel()[m]; h = NDSM[np.clip(z + 2560, 0, 5120).astype(int), np.clip(x + 2560, 0, 5120).astype(int)]
    ok = np.isfinite(h)
    if ok.mean() < .6: return None
    return (h[ok] + gel(x[ok], z[ok])), x[ok], z[ok], h[ok]
stat = collections.Counter()
for i, h in enumerate(haus):
    P = h['fp']; R_ = P.minimum_rotated_rectangle; c = np.array(R_.exterior.coords)[:4]; s1 = np.linalg.norm(c[1] - c[0]); s2 = np.linalg.norm(c[2] - c[1])
    lang = (c[1] - c[0]) / s1 if s1 >= s2 else (c[2] - c[1]) / s2; breit = min(s1, s2); laenge = max(s1, s2)
    ring = P.exterior; q = [ring.interpolate(t, normalized=True) for t in np.linspace(0, 1, max(8, int(ring.length / 1.5)), endpoint=False)]
    tg = gel([p.x for p in q], [p.y for p in q]); h['g_min'], h['g_max'] = float(tg.min()), float(tg.max()); h['bezug'] = float(np.percentile(tg, 10))
    flaeche = P.area; m = None if h['ruine'] else messung(P)
    vor_t = 2.4 if flaeche < 25 else 3.0 if flaeche < 90 else 5.6 if flaeche < 400 else 7.5
    if h['ty'] == '13': vor_t = 2.2
    if m is not None and np.percentile(m[3], 90) <= 1.8 and flaeche < 60 and not (h['huette'] or h['station'] or h['kirche'] or h['name']):
        h['ruine'] = True; stat['niedrig gemessen'] += 1                             # LiDAR zeigt hier nur Mauerreste (Stellungen, Ruinen)
    if h['ruine']:
        traufe = first = h['g_max'] + 1.0 + .6 * zufall(i, 5); dach = 'ruine'; stat['ruine'] += 1
    elif m is not None and np.percentile(m[3], 90) > 1.8:
        dsm = m[0]; traufe = float(np.percentile(dsm, 5)); first = float(np.percentile(dsm, 97)); stat['gemessen'] += 1
        traufe = min(max(traufe, h['g_max'] + 2.0), h['g_max'] + 16)
        if first - traufe < .9 and flaeche > 60: dach = 'flach'; first = max(first, traufe)
        else: dach = 'sattel'; first = min(max(first, traufe + .9), traufe + .62 * breit)
    else:
        traufe = h['g_max'] + vor_t; first = traufe + min(.55 * breit, 4.5) * (.85 + .3 * zufall(i, 3)); dach = 'sattel'; stat['vorgabe'] += 1
    h.update(traufe=traufe, first=first, dach=dach, lang=lang, mitte=np.array(R_.centroid.coords[0]), breit=breit, laenge=laenge)
    # Bauart (nachempfunden): Liftstationen Beton, Huetten Stein + Holz, Haeuser am Pass Putz, Schuppen Stadel oder Stein, Ruinen Bruchstein
    r = zufall(i, 1)
    if h['ruine']: art = 'ruine'
    elif h['station'] or h['uso'] == '12': art = 'station'
    elif h['huette']: art = 'huette' if r < .75 else 'putz'
    elif h['kirche']: art = 'kirche'
    elif h['ty'] == '13': art = 'stein'
    elif flaeche < 60: art = 'stadel' if r < .6 else 'stein'
    else: art = 'huette' if r < .6 else 'putz'
    if abs(h['mitte'][0] + 1842) < 300 and abs(h['mitte'][1] + 1185) < 300 and art == 'huette' and r < .5: art = 'putz'   # Passo Falzarego: auch Putzbauten
    h['art'] = art; h['dachstil'] = 'alpin_schindel' if (art in ('stadel', 'stein', 'kirche') and zufall(i, 2) < .6) or (art == 'huette' and zufall(i, 2) < .25) else 'alpin_blech'
    h['farbe'] = np.array([.8, .8, .8]) * (.92 + .16 * zufall(i, 4))
    h['kachel'] = f'{math.floor(h["mitte"][0] / KACHEL)}_{math.floor(h["mitte"][1] / KACHEL)}'
print('Hoehen', dict(stat), 'Bauart', collections.Counter(h['art'] for h in haus), 'Dach', collections.Counter((h['dach'], h['dachstil']) for h in haus), flush=True)

# ---------------------------------------------------------------- Dachflaeche: Hoehe je Punkt
def dachhoehe(h, x, z):
    if h['dach'] in ('flach', 'ruine'): return np.full(np.shape(x), h['first'])
    d = (np.asarray(x) - h['mitte'][0]) * -h['lang'][1] + (np.asarray(z) - h['mitte'][1]) * h['lang'][0]   # Abstand quer zum First
    return h['first'] - (h['first'] - h['traufe']) * np.abs(d) / (h['breit'] / 2)

FL = collections.defaultdict(list); KO = []; MOD = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
def masse(st): v = MOD.get(st, {}); return v.get('breite_m', 6.), v.get('hoehe_m', 6.)
def ablegen(h, stil, pos, nor, uv, sock):
    col = np.append(np.clip(h['farbe'], 0, 1) * 255, 255).round().astype(np.uint8)
    if np.cross(pos[1] - pos[0], pos[2] - pos[0]) @ nor[0] < 0: pos, uv, sock = pos[::-1], uv[::-1], sock[::-1]
    FL[(h['kachel'], 'wand_' + stil)].append((pos, nor, uv, col, sock))

def waende(h):
    P = h['fp_wand']; dachlinie = LineString([h['mitte'] - h['lang'] * 500, h['mitte'] + h['lang'] * 500])
    stile = {'huette': ('alpin_stein', 'alpin_holz'), 'putz': ('alpin_putz', 'alpin_holz'), 'stadel': ('alpin_stadel', 'alpin_stadel'), 'stein': ('alpin_stein', 'alpin_stadel'),
             'station': ('alpin_beton', 'alpin_beton'), 'kirche': ('alpin_putz', 'alpin_putz'), 'ruine': ('alpin_mauer', 'alpin_mauer')}[h['art']]
    for ring in [P.exterior] + list(P.interiors):
        c = np.array(ring.coords); u0 = 0.
        # Kanten am First teilen (Oberkante dort geknickt)
        pts = [c[0]]
        for a, b in zip(c[:-1], c[1:]):
            x_ = LineString([a, b]).intersection(dachlinie)
            if not x_.is_empty and x_.geom_type == 'Point' and h['dach'] == 'sattel':
                p = np.array(x_.coords[0])
                if .05 < np.linalg.norm(p - a) < np.linalg.norm(b - a) - .05: pts.append(p)
            pts.append(b)
        pts = np.array(pts)
        for a, b in zip(pts[:-1], pts[1:]):
            L = np.linalg.norm(b - a)
            if L < .05: continue
            d = (b - a) / L; n = np.array([d[1], -d[0]]); m = (a + b) / 2
            if P.buffer(-.01).contains(Point(m + n * .2)): n = -n
            s = np.linspace(0, L, max(2, int(L / 1.5) + 1)); gp = gel(a[0] + d[0] * s, a[1] + d[1] * s)
            unten = float(min(gp.min(), gel(m[0] + n[0] * .5, m[1] + n[1] * .5))) - UNTER
            ya, yb = float(dachhoehe(h, a[0], a[1])), float(dachhoehe(h, b[0], b[1]))
            W_ = Polygon([(0, unten), (L, unten), (L, yb), (0, ya)])
            teil = [(W_.intersection(box(-1, -1e4, L + 1, h['bezug'] + EG)), stile[0]), (W_.intersection(box(-1, h['bezug'] + EG, L + 1, 1e4)), stile[1])] if stile[0] != stile[1] else [(W_, stile[0])]
            for PP, st in teil:
                bw, bh = masse(st)
                for t in dreiecke(PP):
                    ss, y = t[:, 0], t[:, 1]; pos = np.column_stack([a[0] + d[0] * ss, y, a[1] + d[1] * ss])
                    uv = np.column_stack([(u0 + ss) / bw, (y - h['bezug']) / bh]); sock = gel(pos[:, 0], pos[:, 2])
                    ablegen(h, st, pos, np.tile([n[0], 0, n[1]], (3, 1)), uv, sock)
            u0 += L

def dach(h):
    if h['dach'] == 'ruine':                                                       # Mauerkrone ohne Ueberstand
        bw, bh = masse('alpin_mauer')
        for t in dreiecke(h['fp_wand']): ablegen(h, 'alpin_mauer', np.column_stack([t[:, 0], np.full(3, h['first']), t[:, 1]]), np.tile([0, 1., 0], (3, 1)), np.column_stack([t[:, 0] / bw, t[:, 1] / bh]), np.full(3, h['first'] - 10))
        return
    P = h['fp'].buffer(UEBER, join_style=2, mitre_limit=2.5); st = h['dachstil']; bw, bh = masse(st)
    if h['dach'] == 'flach':
        y = h['first']; y0 = h['first'] - .25
        for t in dreiecke(P): ablegen(h, st, np.column_stack([t[:, 0], np.full(3, y), t[:, 1]]), np.tile([0, 1., 0], (3, 1)), np.column_stack([t[:, 0] / bw, t[:, 1] / bh]), np.full(3, y - 10))
        kante(h, P, lambda x, z: np.full(np.shape(x), y), .3); return
    q = np.array([-h['lang'][1], h['lang'][0]])                                   # quer zum First
    for seite in (1, -1):
        halb = P.intersection(Polygon([h['mitte'] - h['lang'] * 500, h['mitte'] + h['lang'] * 500, h['mitte'] + h['lang'] * 500 + q * seite * 500, h['mitte'] - h['lang'] * 500 + q * seite * 500]))
        neig = (h['first'] - h['traufe']) / (h['breit'] / 2); N = np.array([q[0] * seite * neig, 1., q[1] * seite * neig]); N /= np.linalg.norm(N)
        for t in dreiecke(halb):
            y = dachhoehe(h, t[:, 0], t[:, 1]); pos = np.column_stack([t[:, 0], y, t[:, 1]])
            ul = (t - h['mitte']) @ h['lang']; vq = np.abs((t - h['mitte']) @ q) * math.sqrt(1 + neig * neig)
            ablegen(h, st, pos, np.tile(N, (3, 1)), np.column_stack([ul / bw, -vq / bh]), y - 10)
    kante(h, P, lambda x, z: dachhoehe(h, x, z), .22)

def kante(h, P, hf, dicke):
    """Stirnbrett unter der Dachkante (Holz)"""
    c = np.array(P.exterior.coords); bw, bh = masse('alpin_stadel'); u0 = 0.
    for a, b in zip(c[:-1], c[1:]):
        L = np.linalg.norm(b - a)
        if L < .05: continue
        d = (b - a) / L; n = np.array([d[1], -d[0]])
        if P.buffer(-.01).contains(Point((a + b) / 2 + n * .1)): n = -n
        ya, yb = float(hf(a[0], a[1])), float(hf(b[0], b[1])); A = np.array([a[0], ya, a[1]]); B = np.array([b[0], yb, b[1]])
        for tri in ((A, B, B - [0, dicke, 0]), (A, B - [0, dicke, 0], A - [0, dicke, 0])):
            pos = np.array(tri); uv = np.column_stack([(u0 + (pos[:, [0, 2]] - a) @ d) / bw, (pos[:, 1] - h['bezug']) / bh])
            ablegen(h, 'alpin_stadel', pos, np.tile([n[0], 0, n[1]], (3, 1)), uv, pos[:, 1] - 10)
        u0 += L

def kollision(h):
    def koll(Q, u, o):
        for q in pz(Q.simplify(.25)):
            if q.area < 1. or o - u < .3: continue
            if q.interiors: q = Polygon(q.exterior)
            KO.append([[[round(float(x), 1), round(float(z), 1)] for x, z in list(q.exterior.coords)[:-1]], round(float(u), 1), round(float(o), 1)])
    unten = h['g_min'] - UNTER
    koll(h['fp'], unten, h['traufe'])
    if h['dach'] in ('flach', 'ruine'): koll(h['fp'], h['traufe'], h['first']); return
    P = h['fp'].buffer(UEBER, join_style=2, mitre_limit=2.5); q = np.array([-h['lang'][1], h['lang'][0]]); n = max(2, math.ceil((h['first'] - h['traufe']) / 1.0))
    for k in range(n):                                                             # Satteldach in Streifen parallel zum First
        y0 = h['traufe'] + (h['first'] - h['traufe']) * k / n; y1 = h['traufe'] + (h['first'] - h['traufe']) * (k + 1) / n
        dq = h['breit'] / 2 * (1 - (y0 - h['traufe']) / max(h['first'] - h['traufe'], 1e-3)) + (UEBER if k == 0 else 0)
        S = Polygon([h['mitte'] - h['lang'] * 300 - q * dq, h['mitte'] + h['lang'] * 300 - q * dq, h['mitte'] + h['lang'] * 300 + q * dq, h['mitte'] - h['lang'] * 300 + q * dq])
        koll(P.intersection(S), y0 if k else y0 - .3, (y0 + y1) / 2)

for h in haus:
    innen = h['fp'].buffer(-.5, join_style=2) if h['art'] == 'ruine' else None
    h['fp_wand'] = h['fp'].difference(innen) if innen is not None and innen.area > 1 else h['fp']
    waende(h); dach(h); kollision(h)
json.dump(KO, open(OUT + '/kollision.json', 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- GLB (wie Teufelsberg: KHR_mesh_quantization, Normale int8, Farbe uint8, _SOCKEL)
ERSATZ = {'alpin_stein': (.52, .48, .42), 'alpin_holz': (.34, .27, .20), 'alpin_putz': (.78, .74, .66), 'alpin_stadel': (.38, .30, .22), 'alpin_beton': (.55, .55, .52), 'alpin_blech': (.17, .18, .19), 'alpin_schindel': (.36, .35, .33)}
J = dict(asset=dict(version='2.0', generator='drift-fpv daten/cinque/gebaeude_bauen.py', copyright='Regione del Veneto Edifici 2022 (IODL 2.0), OpenStreetMap (ODbL)'),
         extensionsUsed=['KHR_mesh_quantization'], extensionsRequired=['KHR_mesh_quantization'], scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], buffers=[])
bin_ = bytearray(); mats = {}
def bv(a, t):
    while len(bin_) % 4: bin_.append(0)
    o = len(bin_); bin_.extend(a.tobytes()); d = dict(buffer=0, byteOffset=o, byteLength=a.nbytes, target=t)
    if t == 34962 and a.ndim > 1: d['byteStride'] = max(4, a.dtype.itemsize * a.shape[1])
    J['bufferViews'].append(d); return len(J['bufferViews']) - 1
def acc(a, ct, ty, t=34962, **k): J['accessors'].append(dict(bufferView=bv(a, t), componentType=ct, count=len(a), type=ty, **k)); return len(J['accessors']) - 1
ntri = 0; tabelle = []
for (k, m), T in sorted(FL.items()):
    pos = np.vstack([t[0] for t in T]).astype(np.float32); nor = np.vstack([t[1] for t in T]); uv = np.vstack([t[2] for t in T]).astype(np.float32)
    col = np.repeat(np.array([t[3] for t in T]), 3, 0); so = np.concatenate([t[4] for t in T]).astype(np.float32)
    nq = np.zeros((len(nor), 4), np.int8); nq[:, :3] = np.round(nor / np.linalg.norm(nor, axis=1, keepdims=True) * 127)
    key = np.hstack([np.round(pos * 200).astype(np.int64), nq.astype(np.int64), np.round(uv * 2000).astype(np.int64), col.astype(np.int64), np.round(so * 100).astype(np.int64)[:, None]])
    _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); I = inv.ravel().reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    pos, nq, uv, col, so = pos[ix], nq[ix], uv[ix], col[ix], so[ix]
    if m not in mats: mats[m] = len(J['materials']); J['materials'].append(dict(name=m, pbrMetallicRoughness=dict(baseColorFactor=list(ERSATZ.get(m[5:], (.6, .6, .6))) + [1], metallicFactor=0, roughnessFactor=.9)))
    at = dict(POSITION=acc(pos, 5126, 'VEC3', min=pos.min(0).tolist(), max=pos.max(0).tolist()), NORMAL=acc(nq, 5120, 'VEC3', normalized=True), TEXCOORD_0=acc(uv, 5126, 'VEC2'),
              COLOR_0=acc(col, 5121, 'VEC4', normalized=True), _SOCKEL=acc(so.reshape(-1, 1), 5126, 'SCALAR'))
    ii = I.astype(np.uint16 if len(pos) < 65535 else np.uint32).reshape(-1, 1); idx = acc(ii, 5123 if ii.dtype == np.uint16 else 5125, 'SCALAR', 34963)
    n = f'{m}__{k}'; bx = pos.min(0), pos.max(0)
    boden = 'fein' if bx[0][0] >= FEIN['x0'] and bx[1][0] <= FEIN['x1'] and bx[0][2] >= FEIN['z0'] and bx[1][2] <= FEIN['z1'] else 'karte'
    J['meshes'].append(dict(name=n, primitives=[dict(attributes=at, indices=idx, material=mats[m])])); J['nodes'].append(dict(name=n, mesh=len(J['meshes']) - 1, extras=dict(boden=boden)))
    J['scenes'][0]['nodes'].append(len(J['nodes']) - 1); ntri += len(I); tabelle.append((n, len(I)))
while len(bin_) % 4: bin_.append(0)
J['buffers'] = [dict(byteLength=len(bin_))]; js = json.dumps(J, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
with open(OUT + '/gebaeude.glb', 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bin_)
stile = sorted({m[5:] for (k, m) in FL})
print('Dreiecke', ntri, 'Knoten', len(J['nodes']), 'GLB MB', round(os.path.getsize(OUT + '/gebaeude.glb') / 1e6, 2), 'Kollision', len(KO), 'Prismen', round(os.path.getsize(OUT + '/kollision.json') / 1e6, 2), 'MB', flush=True)
json.dump(dict(stile=stile, anzahl=len(haus), knoten=len(J['nodes']), dreiecke=ntri, bauart=dict(collections.Counter(h['art'] for h in haus)),
               hoehen=dict(stat), namen=sorted({h['name'] for h in haus if h['name']}),
               hinweis='Stile fuer karte.json/Beschreibung "stile"; Bilder in assets/cinque/fassaden. Daecher sind Wand-Netze (wand_alpin_blech, wand_alpin_schindel).'),
          open(OUT + '/gebaeude.json', 'w'), indent=1, ensure_ascii=False)
json.dump([dict(name=h['name'], art=h['art'], dach=h['dach'], traufe=round(h['traufe'], 1), first=round(h['first'], 1), ring=[[round(x, 2), round(z, 2)] for x, z in h['fp'].exterior.coords]) for h in haus],
          open(OUT + '/umrisse.json', 'w'), separators=(',', ':'))
print('Stile', stile)
