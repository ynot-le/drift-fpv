# Belagskarte boden/maske (2048 x 2048, 1 m, Rasterbereich x/z -1024..1024, erste Zeile = z -1024) laut VERTRAG-teufelsberg.md:
#   R = befestigt (Strasse, Weg, Platz; 1 in der Flaeche, 0,5 an der Kante, weich auslaufend ueber 1,5 m)
#   G = Wiese/Gras, B = Waldboden (Laub, Nadeln); alles 0 = offener Boden/Sand. Wasser nicht in der Maske (gelaende.json).
# Quellen:
#   - ALKIS Berlin, tatsaechliche Nutzung (WFS alkis:tatsaechlichenutzungflaechen, dl-de/zero-2-0): Wald/Gehoelz, Siedlung, Verkehr.
#   - OpenStreetMap (API 0.6, map-Abfrage in vier Teilen, ODbL): Wege mit Belag (surface) und Breite je Wegart.
#   - Luftbild TrueDOP Sommer 2025 (RGBI): offene Flaechen (Plateau, Lichtungen, Gaerten) nach NDVI und Farbe:
#     gruen -> Wiese, grau -> befestigt, gelblich/braun -> Sand/offener Boden.
#   - Laser-DOM1 minus DGM1 (11/12 2025): Baum- und Strauchflaechen (nicht bDOM, das erfasst im Wald nur ein Viertel der Kronen).
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_maske.py
import sys, os, json, glob, subprocess, hashlib, numpy as np
from scipy import ndimage as nd
from rasterio.features import rasterize
from affine import Affine
from shapely.geometry import LineString, shape, Point
from shapely.ops import transform as stransform
import warnings; warnings.filterwarnings('ignore', category=DeprecationWarning)
from pyproj import Transformer
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import spiel, E0, N0
W = 2048; TR = Affine(1, 0, -1024, 0, 1, -1024)
NPZ = os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')
OUT = 'out/'

# --- Grundlagen je Bildpunkt (Mitte x = -1023,5 + i, z = -1023,5 + j; deckungsgleich mit den DGM1/DOM1-Zellen) ---
M = np.load(NPZ); EW, NN = int(M['EW']), int(M['NN'])
c0, r0 = int(E0 - 1024 - EW), int(NN - (N0 + 1024))
dgm = M['dgm'][r0:r0 + W, c0:c0 + W].astype(np.float32); dom = M['dom'][r0:r0 + W, c0:c0 + W].astype(np.float32)
assert dgm.shape == (W, W)
ndom = np.nan_to_num(dom - dgm, nan=0.0)
K = np.load(OUT + 'roh_karte.npy').astype(np.float32)                       # 0,5 m RGBI, 4096^2
K = K.reshape(W, 2, W, 2, 4).mean((1, 3))                                     # 1 m
R_, G_, B_, I_ = K[..., 0], K[..., 1], K[..., 2], K[..., 3]
ndvi = (I_ - R_) / (I_ + R_ + 1)
L = (R_ + G_ + B_) / 3; sat = (np.max(K[..., :3], -1) - np.min(K[..., :3], -1)) / (np.max(K[..., :3], -1) + 1)
warm = R_ - B_

# --- ALKIS-Nutzung ---
J = json.load(open('roh_alkis/nutzung.json'))
def flaeche(arten):
    g = []
    for f in J['features']:
        if f['properties']['bezeich'] in arten:
            geo = stransform(lambda e, n, z=None: (e - E0, N0 - n), shape(f['geometry'])); g.append((geo, 1))
    return rasterize(g, (W, W), transform=TR, fill=0, dtype='uint8').astype(bool) if g else np.zeros((W, W), bool)
wald = flaeche({'AX_Wald', 'AX_Gehoelz'})
verkehr = flaeche({'AX_Strassenverkehr', 'AX_Weg', 'AX_Platz', 'AX_Bahnverkehr'})
see = flaeche({'AX_StehendesGewaesser', 'AX_Fliessgewaesser'})
siedlung = ~wald & ~verkehr & ~see

# --- OSM-Wege ---
FEST = {'asphalt', 'paving_stones', 'sett', 'concrete', 'cobblestone', 'paved', 'concrete:plates', 'asphalt;dirt', 'unhewn_cobblestone', 'metal', 'wood'}
LOSE = {'ground', 'dirt', 'compacted', 'fine_gravel', 'sand', 'dirt/sand', 'unpaved', 'earth', 'grass', 'gravel', 'pebblestone', 'mud', 'woodchips'}
BREITE = dict(motorway=9, trunk=8, primary=7.5, secondary=7, tertiary=6.5, unclassified=5, residential=5.5, living_street=4.5,
              service=3.5, track=3, footway=2, cycleway=2, path=1.5, bridleway=2, steps=2, platform=3, pedestrian=4)
t = Transformer.from_crs(4326, 25833, always_xy=True)
knoten, wege = {}, {}
for f in sorted(glob.glob('roh_osm/teil*.json')):
    for e in json.load(open(f))['elements']:
        if e['type'] == 'node': knoten[e['id']] = (e['lon'], e['lat'])
        elif e['type'] == 'way': wege[e['id']] = e
fest_g, lose_g, fest_kern = [], [], []
for w in wege.values():
    tg = w.get('tags', {}); hw = tg.get('highway')
    if hw not in BREITE or tg.get('area') == 'yes': continue
    if tg.get('tunnel') in ('yes', 'building_passage'): continue
    pts = [knoten[n] for n in w['nodes'] if n in knoten]
    if len(pts) < 2: continue
    E, N = t.transform(*np.array(pts).T); ln = LineString(np.c_[E - E0, N0 - N])
    try: b = float(str(tg.get('width', '')).replace(',', '.').split()[0])
    except (ValueError, IndexError): b = BREITE[hw]
    b = min(max(b, 1.0), 12.0)
    sf = tg.get('surface')
    if sf in FEST: fest = True
    elif sf in LOSE: fest = False
    elif hw in ('path', 'track', 'bridleway'): fest = False
    elif hw == 'footway':
        mx, mz = ln.interpolate(.5, normalized=True).coords[0]; ii, jj = int(mx + 1024), int(mz + 1024)
        fest = not (0 <= ii < W and 0 <= jj < W and wald[jj, ii])
    else: fest = True
    (fest_g if fest else lose_g).append((ln.buffer(b / 2, cap_style=2), 1))
    if fest: fest_kern.append((ln.buffer(max(b / 2 - .5, .4), cap_style=2), 1))
ras = lambda g: rasterize(g, (W, W), transform=TR, fill=0, dtype='uint8', all_touched=False).astype(bool) if g else np.zeros((W, W), bool)
osm_fest, osm_lose, osm_kern = ras(fest_g), ras(lose_g), ras(fest_kern)
print('OSM-Wege: befestigt', len(fest_g), 'lose', len(lose_g), flush=True)

# --- Klassen ---
# Messwerte (1 m, Sommerbild): Beton Hof NDVI .01 Saettigung .09 warm 20 | Asphalt .15/.11/14 | Sand .01/.13/32 | Wiese .30 | Wald .54
baum = (ndom > 2.5) & (ndvi > .2)                                            # Kronen (Laser) mit Laub im Sommerbild
dach = (ndom > 2.5) & (ndvi < .2) & ~baum                                     # Daecher und Bauwerke
offen = ~baum & ~dach & ~see
grau = (ndvi < .2) & (sat < .16) & (warm < 26) & (L > 40)                     # Beton, Asphalt, Pflaster
gruen = (ndvi >= .24) & ~grau
schatten = L < 45
# Station: die ALKIS-Flaeche um den Radomturm ist verwildert, unter Baeumen dort Waldboden statt Rasen
stationsflaeche = np.zeros((W, W), bool)
for f in J['features']:
    g = stransform(lambda e, n, z=None: (e - E0, N0 - n), shape(f['geometry']))
    if g.contains(Point(-38.7, -135.5)) and f['properties']['bezeich'] != 'AX_Wald':
        stationsflaeche |= rasterize([(g, 1)], (W, W), transform=TR, fill=0, dtype='uint8').astype(bool)
print('Stationsflaeche', int(stationsflaeche.sum()), 'm2', flush=True)
garten = siedlung & ~stationsflaeche
def teile(m, mindest):
    lab, n = nd.label(m); g = np.bincount(lab.ravel()); ok = g >= mindest; ok[0] = False; return ok[lab]
# befestigt: OSM-Kern immer; im 3-m-Saum befestigter OSM-Wege und auf ALKIS-Verkehrsflaechen dort, wo das Bild grau zeigt;
# ausserhalb des Waldes zusammenhaengende graue Flaechen ab 12 m2 (Plateau, Hoefe, Plaetze)
saum = nd.binary_dilation(osm_fest, iterations=3)
fest = osm_kern | ((saum | verkehr) & grau & offen) | teile(grau & offen & ~wald, 12)   # im Wald nur Wege (weisser Sand der Sandgrube sieht sonst aus wie Beton)
fest = (nd.binary_opening(fest, iterations=1) | osm_kern) & ~see
lose_weg = osm_lose & ~fest & ~see
# Wiese: offene gruene Flaechen (im Wald erst ab 60 m2 zusammenhaengend, kleinere Luecken sind Waldboden), in Gaerten auch unter Baeumen
wiese = offen & gruen & ~fest & ~lose_weg & (~wald | teile(offen & gruen & wald & ~schatten, 60))
wiese |= garten & baum & ~fest & ~lose_weg
wiese = nd.binary_closing(wiese, iterations=1) & ~fest & ~lose_weg & ~see & ~dach
# Sand/offener Boden: offene helle Flaechen ohne Gruen; im Wald erst ab 25 m2
sandig = offen & ~gruen & ~grau & ~schatten & ~fest
sand = sandig & (~wald | teile(sandig & wald, 25))
# Waldboden: Rest im Wald; auf der Stationsflaeche und auf Verkehrsflurstuecken unter Baeumen (Gaerten dort: Rasen)
waldboden = (wald | ((stationsflaeche | verkehr) & (baum | schatten))) & ~fest & ~lose_weg & ~wiese & ~sand & ~see
def weich(m, breite):
    """0,5 an der Kante, linear auf 0 bzw. 1 ueber `breite` Meter (Mitte der Bildpunkte)"""
    d_in = nd.distance_transform_edt(m); d_out = nd.distance_transform_edt(~m)
    sd = np.where(m, -(d_in - .5), d_out - .5)
    return np.clip(.5 - sd / breite, 0, 1)
Rk = weich(fest, 1.5)
Gk = nd.gaussian_filter(wiese.astype(np.float32), .7)
Bk = nd.gaussian_filter(waldboden.astype(np.float32), .7)
# befestigt hat Vorrang; See ist leer
Gk *= (1 - Rk); Bk *= (1 - Rk); Gk[see] = 0; Bk[see] = 0; Rk[see] = 0
for name, m in (('befestigt', Rk > .5), ('Wiese', Gk > .5), ('Waldboden', Bk > .5), ('See', see), ('offen/Sand', (Rk <= .5) & (Gk <= .5) & (Bk <= .5) & ~see)):
    print('%-11s %5.1f %%' % (name, 100 * m.mean()))
img = (np.stack([Rk, Gk, Bk], -1) * 255 + .5).astype(np.uint8)
Image.fromarray(img).save(OUT + 'maske.png')
Image.fromarray(img).save(OUT + 'maske.jpg', quality=92, subsampling=0, optimize=True)
werkzeug = OUT + 'astc'
print(subprocess.run([werkzeug, '8', OUT + 'maske.png', OUT + 'maske.bin'], check=True, capture_output=True, text=True).stdout.strip())
with open(OUT + 'maske.bin', 'ab') as g: g.write(hashlib.sha1(open(OUT + 'maske.jpg', 'rb').read()).digest())
np.savez_compressed(OUT + 'maske_klassen.npz', fest=fest, wiese=wiese, waldboden=waldboden, lose_weg=lose_weg, see=see, baum=baum, dach=dach)
print('FERTIG')
