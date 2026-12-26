# Gelaende der Karte Duisburg-Nord: boden/hoehe.bin und boden/gelaende.json laut docs/VERTRAG-duisburg.md,
# dazu fuer die anderen Bausteine gelaende/dgm_spiel.tif und gelaende/dom_spiel.tif (x/z -1500..1500, 1 m, Werte = y im Spiel).
# Quelle: DGM1/DOM1 NRW 2025 (Geobasis NRW, dl-de/zero-2-0), aufbereitet in zwischen/hoehen.npz (gelaende_mosaik.py;
# Zelle (r, c) hat ihre Mitte bei E = EW + c + 0,5, N = NN - r - 0,5). Wasser aus gelaende/wasser.json (gelaende_wasser.py).
# Die Rasterknoten liegen auf ganzen Metern (x/z -1024..1024), also genau zwischen vier DGM1-Zellen: Knotenwert = Mittel der vier
# Nachbarn (= bilineare Interpolation an der Ecke), wie beim Teufelsberg. Knoten in Wasserflaechen = Wasserspiegel.
# Aufruf auf dem mini in ~/drift/roh/duisburg: ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/gelaende_hoehe.py <assets/duisburg>
import sys, os, json, struct, gzip, numpy as np, rasterio
from rasterio.features import rasterize
from affine import Affine
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, KARTE, RASTER

W = 2049; X0 = Z0 = -1024.0; SCHRITT = 1.0; VERSATZ = -100.0; SKALA = 0.01
R = os.path.expanduser('~/drift/roh/duisburg/')
ZIEL = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/drift/wt/duisburg/assets/duisburg')
os.makedirs(ZIEL + '/boden', exist_ok=True); os.makedirs(R + 'gelaende', exist_ok=True)

M = np.load(R + 'zwischen/hoehen.npz'); EW, NN = int(M['EW']), int(M['NN'])
dgm = M['dgm'].astype(np.float64); dom = M['dom'].astype(np.float64)
RAND = dgm.shape[0] // 2; assert EW == E0 - RAND and NN == N0 + RAND and not np.isnan(dgm).any()
WJ = json.load(open(R + 'gelaende/wasser.json'))['wasser']


def zellmaske(ringe_hoehen, shape, tr):
    """Hoehe je Zelle/Knoten aus den Wasserumrissen (NaN = kein Wasser); spaeter gezeichnete Umrisse gewinnen nicht, tiefster Spiegel gilt."""
    out = np.full(shape, np.nan)
    for ring, h in ringe_hoehen:
        m = rasterize([(dict(type='Polygon', coordinates=[[tuple(map(float, p)) for p in ring + ring[:1]]]), 1)], shape, transform=tr, fill=0, dtype='uint8').astype(bool)
        out[m] = np.fmin(out[m], h)
    return out


ringe = [(w['umriss'], w['hoehe']) for w in WJ]
# --- GeoTIFFs fuer andere Bausteine: Zellen x/z -1500..1500, Werte y; dgm_spiel mit Wasser auf dem Spiegel
yz = zellmaske(ringe, dgm.shape, Affine(1, 0, -RAND, 0, 1, -RAND))
dgm_y = dgm - H0; nass = ~np.isnan(yz); dgm_y[nass] = yz[nass]
profil = dict(driver='GTiff', dtype='float32', width=dgm.shape[1], height=dgm.shape[0], count=1, crs='EPSG:25832',
              transform=Affine(1, 0, EW, 0, -1, NN), nodata=None, compress='deflate', predictor=3, tiled=True, blockxsize=256, blockysize=256)
for name, a, text in (('dgm_spiel', dgm_y, 'DGM1 NRW 2025, y = NHN - 26,8, Wasser auf dem Spiegel'), ('dom_spiel', dom - H0, 'DOM1 NRW 2025, y = NHN - 26,8')):
    with rasterio.open(R + 'gelaende/%s.tif.t' % name, 'w', **profil) as d:
        d.write(a.astype(np.float32), 1); d.update_tags(BESCHREIBUNG=text + '; Zellmitte x = E - 345860, z = 5705560 - N')
    os.replace(R + 'gelaende/%s.tif.t' % name, R + 'gelaende/%s.tif' % name)
    print(name, 'y min/max %.2f %.2f' % (a.min(), a.max()))

# --- hoehe.bin
c0 = int(E0 + X0) - EW - 1; r0 = NN - int(N0 - Z0) - 1             # linke obere der vier Nachbarzellen des Knotens (x0, z0)
a = dgm[r0:r0 + W + 1, c0:c0 + W + 1]; assert a.shape == (W + 1, W + 1)
H = (a[:-1, :-1] + a[:-1, 1:] + a[1:, :-1] + a[1:, 1:]) / 4 - H0     # y an den Knoten
yk = zellmaske(ringe, (W, W), Affine(1, 0, X0 - .5, 0, 1, Z0 - .5))   # Knoten als Zellmitten
nk = ~np.isnan(yk); H[nk] = yk[nk]
print('Knoten im Wasser', int(nk.sum()))
wert = np.rint((H - VERSATZ) / SKALA); assert wert.min() >= 0 and wert.max() <= 65535
wert = wert.astype(np.int64); dif = wert.copy(); dif[1:] = (wert[1:] - wert[:-1]) % 65536
kopf = b'HOEH' + struct.pack('<II5f', W, W, X0, Z0, SCHRITT, VERSATZ, SKALA); assert len(kopf) == 32
b = kopf + dif.astype('<u2').tobytes()
ziel = ZIEL + '/boden/hoehe.bin'; open(ziel + '.t', 'wb').write(b); os.replace(ziel + '.t', ziel)
print(ziel, len(b), 'Byte, gzip', len(gzip.compress(b, 9)), 'Byte')
# Gegenprobe durch Rueckrechnung
d = np.frombuffer(b, '<u2', W * W, 32).reshape(W, W).astype(np.int64); Y = (np.cumsum(d, axis=0) % 65536) * np.float64(np.float32(SKALA)) + VERSATZ
fehler = np.abs(Y - H).max(); assert fehler <= .0051, fehler
print('Rueckrechnung max. Abweichung %.4f m, y min/max %.2f %.2f' % (fehler, Y.min(), Y.max()))
def probe(x, z):
    u, v = x - X0, z - Z0; i, j = int(u), int(v); fu, fv = u - i, v - j
    return Y[j, i] * (1 - fu) * (1 - fv) + Y[j, i + 1] * fu * (1 - fv) + Y[j + 1, i] * (1 - fu) * fv + Y[j + 1, i + 1] * fu * fv
for name, x, z in (('Hochofen 5 (Ursprung)', 0, 0), ('Kraftzentrale', 69.7, 120.3), ('Gasometer', 181.4, -85.1), ('Sinterplatz', -194.3, -237.8), ('Alte Emscher Kern', -136.5, -148.3)):
    print('  %-24s x %7.1f z %7.1f  y %.2f' % (name, x, z, probe(x, z)))

# --- gelaende.json (Wasser nur im Rasterbereich; Umrisse auf 2 cm)
wasser = [dict(name=w['name'], art=w['art'], umriss=w['umriss'], hoehe=w['hoehe'], spiegel_nhn=w['spiegel_nhn']) for w in WJ]
quelle = ('Spiegel: DGM1 NRW 2025 (Geobasis NRW, dl-de/zero-2-0) traegt Wasserflaechen eben auf dem Spiegel; Becken und Teiche: Umriss OpenStreetMap '
          '(ODbL, Abfrage 23.12.2026), Spiegel = Median DGM1 im Becken; Alte Emscher: Mittellinie OpenStreetMap, Umriss = ebener Streifen im DGM1 '
          'in der Rinne, je Abschnitt eine Hoehe (Spiegel faellt flussab nach Westen von NHN 24,4 auf 21,1), verrohrte Stuecke ausgespart.')
json.dump(dict(wasser=wasser, quelle=quelle), open(ZIEL + '/boden/gelaende.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('gelaende.json', len(wasser), 'Wasserflaechen,', os.path.getsize(ZIEL + '/boden/gelaende.json'), 'Byte')
# hoechster Punkt im Rechteck (Decke)
k = KARTE; rr = slice(int(k['z0'] + RAND), int(k['z1'] + RAND)); cc = slice(int(k['x0'] + RAND), int(k['x1'] + RAND))
dm = dom[rr, cc] - H0; j, i = np.unravel_index(np.argmax(dm), dm.shape)
print('hoechster Punkt DOM1 im Rechteck y %.2f bei x %.1f z %.1f -> Decke %.1f' % (dm.max(), k['x0'] + i + .5, k['z0'] + j + .5, dm.max() + 150))
open(R + 'gelaende/FERTIG', 'w').write('dgm_spiel.tif dom_spiel.tif hoehe.bin gelaende.json\n')
print('FERTIG')
