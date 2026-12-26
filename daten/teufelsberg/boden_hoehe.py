# Hoehenraster fuer Bild und Aufprall: boden/hoehe.bin laut docs/VERTRAG-teufelsberg.md.
# Quelle: DGM1 Berlin (Laser 11/12 2025, Geoportal Berlin, dl-de/zero-2-0), aufbereitet in zwischen/hoehen.npz
# (dgm 4000 x 4000 zu 1 m, Zelle (r, c) hat ihre Mitte bei E = 378000 + c + 0,5, N = 5820000 - r - 0,5).
# Die Rasterknoten liegen auf ganzen Metern (x/z -1024..1024, E 379576..381624, N 5818774..5816726), also genau
# zwischen vier DGM1-Punkten: Knotenwert = Mittel der vier Nachbarn (= bilineare Interpolation an der Ecke).
# Wasserflaechen = Wasserspiegel: liegt gelaende.json mit Umriss vor, werden die Knoten im See auf den Spiegel gesetzt.
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_hoehe.py [--pruefen]
import sys, os, json, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import H0, E0, N0

W = 2049; X0 = Z0 = -1024.0; SCHRITT = 1.0; VERSATZ = -100.0; SKALA = 0.01
NPZ = os.path.expanduser('~/drift/teufelsberg/zwischen/hoehen.npz')


def lade_dgm():
    M = np.load(NPZ)
    d = M['dgm'].astype(np.float64); EW, NN = int(M['EW']), int(M['NN'])
    if np.isnan(d).any():   # Luecken mit dem naechsten gemessenen Wert fuellen
        from scipy.ndimage import distance_transform_edt
        idx = distance_transform_edt(np.isnan(d), return_distances=False, return_indices=True)
        print('Luecken gefuellt:', int(np.isnan(d).sum()))
        d = d[tuple(idx)]
    return d, EW, NN


def knoten(d, EW, NN):
    """NHN an den Rasterknoten (Zeile j: z = Z0 + j, Spalte i: x = X0 + i)."""
    E = int(E0 + X0); N = int(N0 - Z0)          # Nordwestecke 379576 / 5818774
    c0 = E - EW - 1; r0 = NN - N - 1            # linke obere der vier Nachbarzellen
    a = d[r0:r0 + W + 1, c0:c0 + W + 1]
    assert a.shape == (W + 1, W + 1), a.shape
    return (a[:-1, :-1] + a[:-1, 1:] + a[1:, :-1] + a[1:, 1:]) / 4


def see_glaetten(H, pfad):
    """Knoten im Seeumriss (gelaende.json) auf den Wasserspiegel setzen."""
    if not os.path.exists(pfad): return H
    J = json.load(open(pfad))
    for w in J.get('wasser', []):
        m = knotenmaske([w['umriss']])
        H = H.copy(); H[m] = w['hoehe'] + H0; print('See', w['name'], 'Knoten', int(m.sum()), 'Spiegel y', w['hoehe'])
    return H


def knotenmaske(ringe):
    """Rasterknoten (2049 x 2049) innerhalb der Ringe [[x, z], ...] (Spielkoordinaten)."""
    from rasterio.features import rasterize
    from affine import Affine
    g = [dict(type='Polygon', coordinates=[[tuple(map(float, p)) for p in r]]) for r in ringe]
    return rasterize([(q, 1) for q in g], (W, W), transform=Affine(1, 0, X0 - .5, 0, 1, Z0 - .5), fill=0, dtype='uint8').astype(bool)


def packen(H):
    y = H - H0
    wert = np.rint((y - VERSATZ) / SKALA)
    assert wert.min() >= 0 and wert.max() <= 65535, (wert.min(), wert.max())
    wert = wert.astype(np.int64)
    dif = wert.copy(); dif[1:] = (wert[1:] - wert[:-1]) % 65536
    kopf = b'HOEH' + struct.pack('<II5f', W, W, X0, Z0, SCHRITT, VERSATZ, SKALA)
    assert len(kopf) == 32
    return kopf + dif.astype('<u2').tobytes()


def entpacken(b):
    assert b[:4] == b'HOEH'
    bw, bh = struct.unpack_from('<II', b, 4); x0, z0, s, v, k = struct.unpack_from('<5f', b, 12)
    d = np.frombuffer(b, '<u2', bw * bh, 32).reshape(bh, bw).astype(np.int64)
    w = np.cumsum(d, axis=0) % 65536
    return w * np.float64(np.float32(k)) + v, (x0, z0, s)


def probe(Y, x, z, x0=X0, z0=Z0, s=SCHRITT):
    """bilinear (das Spiel nimmt das Dreieck; fuer die Gegenprobe reicht bilinear)"""
    u = (x - x0) / s; v = (z - z0) / s; i = int(np.floor(u)); j = int(np.floor(v)); fu = u - i; fv = v - j
    return (Y[j, i] * (1 - fu) * (1 - fv) + Y[j, i + 1] * fu * (1 - fv) + Y[j + 1, i] * (1 - fu) * fv + Y[j + 1, i + 1] * fu * fv)


if __name__ == '__main__':
    ziel = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'hoehe.bin'
    d, EW, NN = lade_dgm()
    H = knoten(d, EW, NN)
    H = see_glaetten(H, 'gelaende.json')
    b = packen(H)
    open(ziel + '.t', 'wb').write(b); os.replace(ziel + '.t', ziel)
    import gzip
    print(ziel, len(b), 'Byte, gzip', len(gzip.compress(b, 9)), 'Byte')
    # Gegenprobe durch Rueckrechnung
    Y, (x0, z0, s) = entpacken(open(ziel, 'rb').read())
    assert np.abs(Y - (H - H0)).max() <= 0.0051, np.abs(Y - (H - H0)).max()
    print('Rueckrechnung max. Abweichung', round(float(np.abs(Y - (H - H0)).max()), 4), 'm')
    print('y min/max', round(float(Y.min()), 2), round(float(Y.max()), 2))
    for name, x, z, soll in [('Plateau Radomturm', -38.7, -135.5, (84.2, 84.4)), ('Drachenberg-Aussicht', 494, -611, (67.7, 68.3))]:
        v = probe(Y, x, z); print(name, x, z, 'y', round(float(v), 2), 'soll', soll, 'OK' if soll[0] <= v <= soll[1] else 'ABWEICHUNG')
