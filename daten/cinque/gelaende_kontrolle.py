# Kontrolle des Gelaendes: Gipfelhoehen (Maximum im Umkreis), Passhoehe, Schummerungsbilder mit Quellenkarte.
# Aufruf: python -I gelaende_kontrolle.py <roh/cinque/gelaende> <ausgabeordner>
import json, os, sys
import numpy as np, rasterio
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import spiel, H0
o, aus = sys.argv[1], sys.argv[2]; os.makedirs(aus, exist_ok=True)
with rasterio.open(os.path.join(o, 'dgm_spiel.tif')) as f: y = f.read(1)
with rasterio.open(os.path.join(o, 'quelle_spiel.tif')) as f: q = f.read(1)
X0 = -2560


def wert(x, z, r=0):
    c, rr = int(round(x - X0)), int(round(z - X0))
    if r == 0: return float(y[rr, c]) + H0, int(q[rr, c])
    sub = y[rr - r:rr + r + 1, c - r:c + r + 1]; i = np.unravel_index(np.argmax(sub), sub.shape)
    return float(sub[i]) + H0, int(q[rr - r + i[0], c - r + i[1]]), (int(c - r + i[1] + X0), int(rr - r + i[0] + X0))


soll = [('Torre Grande', 734130.9, 5155137.6, 2361.7, 30), ('Nuvolau', 733707.1, 5153585.7, 2575, 25), ('Averau', 733057.5, 5154147.4, 2648, 25),
        ('Lagazuoi Piccolo', 730321.2, 5157274.8, 2778, 40), ('Croda Negra', 732093.1, 5154426.8, 2518, 30), ('Ra Gusela', 734141.6, 5153098.8, 2595, 30)]
erg = {}
for n, E, N, h, r in soll:
    x, _, z = spiel(E, N); H, qq, lage = wert(x, z, r); erg[n] = {'soll': h, 'ist': round(H, 2), 'quelle': qq, 'lage': lage}
    print('%-18s soll %7.1f ist %7.2f  Abw %+5.2f  Quelle %d  bei %s' % (n, h, H, H - h, qq, lage))
for n, E, N, h in [('Passo Falzarego', 730757.8, 5156084.7, 2105), ('Rifugio Cinque Torri', 734354.6, 5155047.9, 2137), ('Rifugio Scoiattoli', 733741.7, 5155012.8, 2255),
                   ('Rifugio Averau', 733301.1, 5154049.1, 2413), ('Rifugio Nuvolau', 733717.7, 5153584.8, 2575)]:
    x, _, z = spiel(E, N); H, qq = wert(x, z); erg[n] = {'soll_osm': h, 'ist': round(H, 2), 'quelle': qq}
    print('%-18s OSM  %7.1f ist %7.2f  Abw %+5.2f  Quelle %d' % (n, h, H, H - h, qq))
# Gittermuster (Stand 1: Rillen aus der Umrechnung des PST-DTM): staerkste Spitze im mittleren Spektrum der PST-Bloecke, Faktor ueber dem Median der Umgebung.
# Stand 1 rund 76, ohne Muster unter 10
from scipy import ndimage
N, S = 512, 256; w1 = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N); w2 = np.outer(w1, w1); acc = np.zeros((N, N)); nb = 0
for r in range(0, y.shape[0] - N + 1, S):
    for c in range(0, y.shape[1] - N + 1, S):
        if (q[r:r + N, c:c + N] == 1).mean() < .98: continue
        b = y[r:r + N, c:c + N].astype('float64'); acc += np.abs(np.fft.fft2((b - ndimage.gaussian_filter(b, 8)) * w2)) ** 2; nb += 1
if nb:
    L = np.log(np.fft.fftshift(acc / nb) + 1e-20); R = L - ndimage.median_filter(L, size=11)
    f = np.fft.fftshift(np.fft.fftfreq(N)); R[np.hypot(*np.meshgrid(f, f, indexing='ij')) < .03] = 0
    erg['_gittermuster'] = {'bloecke': nb, 'staerkste_spitze': round(float(np.exp(R.max())), 1)}
    print('Gittermuster: staerkste Spitze %.1f (Stand 1: 76, ohne Muster unter 10) in %d Bloecken' % (np.exp(R.max()), nb))
json.dump(erg, open(os.path.join(aus, 'hoehen.json'), 'w'), ensure_ascii=False, indent=1)


def schummerung(a, s, az=315, el=40):
    gz, gx = np.gradient(a, s)
    nx, ny, nz = -gx, np.ones_like(a), -gz            # x Ost, z Sued
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    a_r, e_r = np.radians(az), np.radians(el)
    lx, ly, lz = np.sin(a_r) * np.cos(e_r), np.sin(e_r), -np.cos(a_r) * np.cos(e_r)
    return np.clip((nx * lx + ny * ly + nz * lz) / l, 0, 1)


k = 4
sh = schummerung(y[::k, ::k].astype('float64'), k)
farbe = np.stack([sh] * 3, -1)
qk = q[::k, ::k]; farbe[qk == 2] *= [1.0, .85, .7]; farbe[qk == 3] *= [.7, .8, 1.0]
Image.fromarray((farbe * 255).astype('uint8')).save(os.path.join(aus, 'schummerung_raster.png'))
c0, r0 = 2560 + 900, 2560 - 1000                      # Ausschnitt Tuerme 1 m: x 900..2100, z -1000..200
sub = y[r0:r0 + 1200, c0:c0 + 1200].astype('float64')
Image.fromarray((schummerung(sub, 1.0) * 255).astype('uint8')).save(os.path.join(aus, 'schummerung_tuerme.png'))
print('Bilder geschrieben')
