# Schreibt assets/cinque/boden/hoehe.bin und gelaende.json aus dgm_spiel.tif (1 m, x/z -2560..2560) und seen.json.
# hoehe.bin = zwei Bloecke im Teufelsberg-Format hintereinander (docs/VERTRAG-cinque.md):
#   1. grob: 2561 x 2561 Punkte, Schritt 2 m, x0 = z0 = -2560 (ganzer Rasterbereich), Versatz -500, Skala 0,02
#   2. fein: 2561 x 2049 Punkte, Schritt 1 m, x0 = 0, z0 = -1024 (Feinbereich um die Tuerme), Versatz -250, Skala 0,0125
# Je Block: Kopf 32 Byte ("HOEH", Breite, Hoehe, x0, z0, Schritt, Versatz, Skala), UInt16 je Punkt, ab Zeile 2 Differenz zur Zeile darueber (mod 65536).
# Die Randpunkte des feinen Blocks, die an grobe Kacheln stossen, liegen genau auf der groben Kante (linear zwischen den groben Punkten):
# Aufprallhoehe und Bild sind ueber die Naht stetig (Abweichung hoechstens eine halbe Skala = 6 mm).
# Aenderungen anderer Bausteine: <roh/cinque/gelaende>/aenderung_<baustein>.tif (Gitter wie dgm_spiel.tif, Float32, Wert = neues y, NaN = unveraendert)
# werden in Namensfolge eingesetzt (docs/VERTRAG-cinque.md, „Gelaende aendern“).
# Aufruf: python -I gelaende_hoehe.py <roh/cinque/gelaende> <assets/cinque/boden>
import glob, json, os, struct, sys
import numpy as np, rasterio
ordner, ziel = sys.argv[1], sys.argv[2]; os.makedirs(ziel, exist_ok=True)
with rasterio.open(os.path.join(ordner, 'dgm_spiel.tif')) as f: y1 = f.read(1).astype('float64')
assert y1.shape == (5121, 5121)
aenderungen = {}
for d in sorted(glob.glob(os.path.join(ordner, 'aenderung_*.tif'))):
    with rasterio.open(d) as f: a = f.read(1).astype('float64')
    if a.shape != y1.shape: raise SystemExit('%s: Gitter %s statt %s' % (d, a.shape, y1.shape))
    m = np.isfinite(a); aenderungen[os.path.basename(d)] = {'punkte': int(m.sum()), 'groesste_m': round(float(np.abs(a[m] - y1[m]).max()), 2) if m.any() else 0}
    y1[m] = a[m]
X0 = -2560
GROB = dict(x0=-2560, z0=-2560, b=2561, h=2561, s=2.0, versatz=-500.0, skala=0.02)
FEIN = dict(x0=0, z0=-1024, b=2561, h=2049, s=1.0, versatz=-250.0, skala=0.0125)


def quant(y, v, s):
    w = np.round((y - v) / s)
    if w.min() < 0 or w.max() > 65535: raise SystemExit('Wertebereich: %.2f..%.2f passt nicht zu Versatz %s Skala %s' % (y.min(), y.max(), v, s))
    return w.astype(np.uint16)


def lesen_wie_spiel(w, v, s): return w.astype(np.float32) * np.float32(s) + np.float32(v)


def block(w, p):
    d = w.copy(); d[1:] = (w[1:].astype(np.int64) - w[:-1].astype(np.int64)) % 65536
    kopf = b'HOEH' + struct.pack('<II5f', p['b'], p['h'], p['x0'], p['z0'], p['s'], p['versatz'], p['skala'])
    return kopf + d.astype('<u2').tobytes()


# grob: Punkte bei geraden Metern (jeder zweite Punkt des 1-m-Gitters)
yg = y1[::2, ::2]
wg = quant(yg, GROB['versatz'], GROB['skala']); gg = lesen_wie_spiel(wg, GROB['versatz'], GROB['skala']).astype('float64')
# fein: Ausschnitt; Naht an x = 0 und z = -1024 / 1024 auf die grobe Kante legen
r0, c0 = FEIN['z0'] - X0, FEIN['x0'] - X0
yf = y1[r0:r0 + FEIN['h'], c0:c0 + FEIN['b']].copy()


def grobe_kante(werte):
    """Werte der groben Kante (2 m) -> 1-m-Punkte linear dazwischen."""
    a = np.empty(2 * len(werte) - 1); a[0::2] = werte; a[1::2] = (werte[:-1] + werte[1:]) / 2; return a


gr0, gr1, gc0 = (FEIN['z0'] - X0) // 2, (FEIN['z0'] + FEIN['h'] - 1 - X0) // 2, (FEIN['x0'] - X0) // 2
gc1 = (FEIN['x0'] + FEIN['b'] - 1 - X0) // 2
vorher = {'nord': yf[0].copy(), 'sued': yf[-1].copy(), 'west': yf[:, 0].copy()}
yf[0, :] = grobe_kante(gg[gr0, gc0:gc1 + 1])
yf[-1, :] = grobe_kante(gg[gr1, gc0:gc1 + 1])
yf[:, 0] = grobe_kante(gg[gr0:gr1 + 1, gc0])
naht = {k: round(float(np.abs(v - (yf[0] if k == 'nord' else yf[-1] if k == 'sued' else yf[:, 0])).max()), 3) for k, v in vorher.items()}
wf = quant(yf, FEIN['versatz'], FEIN['skala']); ff = lesen_wie_spiel(wf, FEIN['versatz'], FEIN['skala']).astype('float64')
# Kontrolle Naht: feine Randpunkte gegen die grobe Kante (wie gelesen)
abw = max(np.abs(ff[0] - grobe_kante(gg[gr0, gc0:gc1 + 1])).max(), np.abs(ff[-1] - grobe_kante(gg[gr1, gc0:gc1 + 1])).max(), np.abs(ff[:, 0] - grobe_kante(gg[gr0:gr1 + 1, gc0])).max())
daten = block(wg, GROB) + block(wf, FEIN)
open(os.path.join(ziel, 'hoehe.bin'), 'wb').write(daten)
import gzip
gz = len(gzip.compress(daten, 9))
seen = json.load(open(os.path.join(ordner, 'seen.json')))['seen']
wasser = [{'name': s['name'].lower().replace(' ', '_').replace("'", ''), 'anzeige': s['name'], 'osm': s['osm'], 'umriss': s['umriss'], 'hoehe': s['hoehe'], 'flaeche_m2': s['flaeche_m2']} for s in seen]
json.dump({'wasser': wasser, 'quelle': 'Umriss OpenStreetMap (ODbL, Abfrage 23.12.2026), Spiegel = 5-%-Wert eines Rings 0-3 m um den Umriss im Gelaende (PST-DTM 1 m bzw. Veneto-DTM 5 m); im Raster flach auf dem Spiegel'},
          open(os.path.join(ziel, 'gelaende.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps({'hoehe_bin_mb': round(len(daten) / 1048576, 2), 'gzip_mb': round(gz / 1048576, 2), 'aenderungen': aenderungen, 'naht_aenderung_m': naht, 'naht_abweichung_gelesen_m': round(float(abw), 4),
                  'grob_y': [round(float(gg.min()), 2), round(float(gg.max()), 2)], 'fein_y': [round(float(ff.min()), 2), round(float(ff.max()), 2)],
                  'seen': [(w['name'], w['hoehe'], w['flaeche_m2']) for w in wasser]}, ensure_ascii=False))
