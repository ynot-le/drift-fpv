# Belagskarte boden/maske (2048 x 2048, 1 m, Rasterbereich x/z -1024..1024, erste Zeile = z -1024) laut VERTRAG-duisburg.md,
# Aufbau wie Teufelsberg (daten/teufelsberg/boden_maske.py), im Spiel der Zweig WALDBODEN von bodenMaterial (src/berlin.js):
#   R = befestigt (Strasse, Weg, Platz, Beton; 1 in der Flaeche, 0,5 an der Kante, weich auslaufend ueber 1,5 m) - dort weder Gras noch Streu
#   G = Wiese/Gras, B = Waldboden (Laub, Streu): ueberall, wo das Luftbild Baumkronen zeigt (aus der Naehe Streu statt Kronenbild).
#   Alles 0 = offener Boden (Schotter, Schlacke, Sand, Gleisbett). Wasser nicht in der Maske (gelaende.json).
# Quellen:
#   - OpenStreetMap (osm/park.json, Overpass 23.12.2026, ODbL): Wege mit Belag (surface) und Breite je Wegart, Parkplaetze, Plaetze.
#   - Luftbild DOP10 NRW 2024 (RGBI, 14.05.2024): NDVI und Farbe. Die NRW-Aufnahme hat ein anders skaliertes NIR als Berlin:
#     Beton/Asphalt NDVI um -0,15, Wiese/Laub 0,25 bis 0,55, Tal der Verteilung bei 0,05 bis 0,15 (gemessen) -> Schwellen unten.
#   - DOM1 minus DGM1 NRW 2025: Baum- und Strauchflaechen (mit Laub im Bild), Daecher und Anlagen (ohne Laub).
# Aufruf auf dem mini in ~/drift/roh/duisburg/boden: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/boden_maske.py
import sys, os, json, subprocess, hashlib, numpy as np
from scipy import ndimage as nd
from rasterio.features import rasterize
from affine import Affine
from shapely.geometry import LineString, Polygon
import warnings; warnings.filterwarnings('ignore', category=DeprecationWarning)
from pyproj import Transformer
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, RASTER
W = 2048; TR = Affine(1, 0, -1024, 0, 1, -1024)
R0 = os.path.expanduser('~/drift/roh/duisburg/')
OUT = 'out/'

# --- Grundlagen je Bildpunkt (Mitte x = -1023,5 + i, z = -1023,5 + j; deckungsgleich mit den DGM1/DOM1-Zellen) ---
M = np.load(R0 + 'zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN'])
c0, r0 = int(E0 - 1024 - EW), int(NN - (N0 + 1024))
dgm = M['dgm'][r0:r0 + W, c0:c0 + W].astype(np.float32); dom = M['dom'][r0:r0 + W, c0:c0 + W].astype(np.float32)
assert dgm.shape == (W, W)
ndom = np.nan_to_num(dom - dgm, nan=0.0)
K = np.load(OUT + 'roh_karte.npy').astype(np.float32).reshape(W, 2, W, 2, 4).mean((1, 3))     # 0,5 m -> 1 m
R_, G_, B_, I_ = K[..., 0], K[..., 1], K[..., 2], K[..., 3]
ndvi = (I_ - R_) / (I_ + R_ + 1)
L = (R_ + G_ + B_) / 3; sat = (np.max(K[..., :3], -1) - np.min(K[..., :3], -1)) / (np.max(K[..., :3], -1) + 1)
warm = R_ - B_
# Wasser (gelaende.json) bleibt leer
GJ = json.load(open(os.path.expanduser('~/drift/wt/duisburg/assets/duisburg/boden/gelaende.json')))
see = rasterize([(Polygon(w['umriss']), 1) for w in GJ['wasser']], (W, W), transform=TR, fill=0, dtype='uint8').astype(bool)

# --- OSM ---
J = json.load(open(R0 + 'osm/park.json'))
t = Transformer.from_crs(4326, 25832, always_xy=True)
knoten = {e['id']: (e['lon'], e['lat']) for e in J['elements'] if e['type'] == 'node' and 'lat' in e}
def linie(w):
    pts = [knoten[n] for n in w.get('nodes', []) if n in knoten]
    if len(pts) < 2: return None
    E, N = t.transform(*np.array(pts).T); return np.c_[E - E0, N0 - N]
FEST = {'asphalt', 'paving_stones', 'sett', 'concrete', 'cobblestone', 'paved', 'concrete:plates', 'concrete:lanes', 'unhewn_cobblestone', 'metal', 'wood', 'bricks', 'grass_paver'}
LOSE = {'ground', 'dirt', 'compacted', 'fine_gravel', 'sand', 'unpaved', 'earth', 'grass', 'gravel', 'pebblestone', 'mud', 'woodchips', 'rock'}
BREITE = dict(motorway=10, motorway_link=6, trunk=8, trunk_link=6, primary=7.5, primary_link=6, secondary=7, secondary_link=6, tertiary=6.5, tertiary_link=5,
              unclassified=5, residential=5.5, living_street=4.5, service=3.5, track=3, footway=2, cycleway=2, path=1.5, bridleway=2, steps=2, platform=3, pedestrian=4)
fest_g, lose_g, fest_kern, flaechen_fest = [], [], [], []
for w in (e for e in J['elements'] if e['type'] == 'way'):
    tg = w.get('tags', {}); hw = tg.get('highway')
    p = None
    if (tg.get('amenity') == 'parking' or tg.get('area:highway') or (hw in ('pedestrian', 'service') and tg.get('area') == 'yes') or tg.get('place') == 'square') and tg.get('parking') not in ('underground', 'multi-storey'):
        p = linie(w)
        if p is not None and len(p) >= 4 and tg.get('surface', 'asphalt') in FEST | {'asphalt'}: flaechen_fest.append((Polygon(p).buffer(0), 1))
        continue
    if hw not in BREITE or tg.get('area') == 'yes': continue
    if tg.get('tunnel') in ('yes', 'building_passage') or tg.get('bridge') in ('yes', 'viaduct') or tg.get('layer', '0') not in ('0', '-0'):
        continue                                                     # Bruecken und Tunnel liegen nicht auf dem Gelaende
    p = linie(w)
    if p is None: continue
    ln = LineString(p)
    try: b = float(str(tg.get('width', '')).replace(',', '.').split()[0])
    except (ValueError, IndexError): b = BREITE[hw]
    b = min(max(b, 1.0), 14.0)
    if hw.startswith('motorway') and tg.get('lanes'): b = max(b, 3.6 * int(tg['lanes'].split(';')[0]) + 1.5)
    sf = tg.get('surface')
    fest = sf in FEST if sf in FEST | LOSE else hw not in ('path', 'track', 'bridleway')
    (fest_g if fest else lose_g).append((ln.buffer(b / 2, cap_style=2), 1))
    if fest: fest_kern.append((ln.buffer(max(b / 2 - .5, .4), cap_style=2), 1))
ras = lambda g: rasterize(g, (W, W), transform=TR, fill=0, dtype='uint8').astype(bool) if g else np.zeros((W, W), bool)
osm_fest, osm_lose, osm_kern, osm_flaeche = ras(fest_g), ras(lose_g), ras(fest_kern), ras(flaechen_fest)
print('OSM-Wege: befestigt', len(fest_g), 'lose', len(lose_g), 'Flaechen', len(flaechen_fest), flush=True)

# --- Klassen (Schwellen fuer die NRW-Aufnahme) ---
baum = (ndom > 2.5) & (ndvi > .10)                                            # Kronen (Laser) mit Laub im Bild
dach = (ndom > 2.5) & (ndvi < .05) & ~baum                                    # Daecher, Anlagen, Bruecken
offen = ~baum & ~dach & ~see
grau = (ndvi < .02) & (sat < .16) & (L > 35)                                  # Beton, Asphalt, Pflaster, Schotter
gruen = (ndvi >= .15) & ~grau
schatten = L < 38
def teile(m, mindest):
    lab, n = nd.label(m); g = np.bincount(lab.ravel()); ok = g >= mindest; ok[0] = False; return ok[lab]
wald = nd.binary_closing(teile(nd.binary_dilation(baum, iterations=2), 1500), iterations=3)      # zusammenhaengende Gehoelze ab 0,15 ha
saum = nd.binary_dilation(osm_fest, iterations=3)
fest = osm_kern | osm_flaeche & offen | (saum & grau & offen) | teile(grau & offen & ~wald, 12)
fest = (nd.binary_opening(fest, iterations=1) | osm_kern) & ~see
lose_weg = osm_lose & ~fest & ~see
wiese = offen & gruen & ~fest & ~lose_weg & (~wald | teile(offen & gruen & wald & ~schatten, 60))
wiese = nd.binary_closing(wiese, iterations=1) & ~fest & ~lose_weg & ~see & ~dach
# Waldboden: unter allen Kronen (aus der Naehe Streu statt Kronenbild), im Gehoelz auch in Luecken und Schatten
waldboden = (baum | (wald & (schatten | ~gruen) & offen)) & ~fest & ~lose_weg & ~see
waldboden = nd.binary_dilation(waldboden, iterations=1) & ~fest & ~lose_weg & ~see & ~dach
def weich(m, breite):
    d_in = nd.distance_transform_edt(m); d_out = nd.distance_transform_edt(~m)
    sd = np.where(m, -(d_in - .5), d_out - .5)
    return np.clip(.5 - sd / breite, 0, 1)
Rk = weich(fest, 1.5)
Gk = nd.gaussian_filter(wiese.astype(np.float32), .7)
Bk = nd.gaussian_filter(waldboden.astype(np.float32), .7)
Gk *= (1 - Rk); Bk *= (1 - Rk); Gk[see] = 0; Bk[see] = 0; Rk[see] = 0
for name, m in (('befestigt', Rk > .5), ('Wiese', Gk > .5), ('Waldboden', Bk > .5), ('Wasser', see), ('offen/Schotter', (Rk <= .5) & (Gk <= .5) & (Bk <= .5) & ~see)):
    print('%-14s %5.1f %%' % (name, 100 * m.mean()))
img = (np.stack([Rk, Gk, Bk], -1) * 255 + .5).astype(np.uint8)
Image.fromarray(img).save(OUT + 'maske.png')
Image.fromarray(img).save(OUT + 'maske.jpg', quality=92, subsampling=0, optimize=True)
np.savez_compressed(OUT + 'maske_klassen.npz', fest=fest, wiese=wiese, waldboden=waldboden, lose_weg=lose_weg, see=see, baum=baum, dach=dach, wald=wald)
print('FERTIG')
