# Gelände der Probe „Paria Canyon“ (Karte 6), Schritt 3: assets/paria/boden/hoehe.bin, boden/gelaende.json und karte.json schreiben (docs/VERTRAG-paria.md).
# Eingaben (<roh>/gelaende): dgm_spiel.tif (gelaende_mosaik.py, 1 m, x/z −3072 … 3072, y = H − 1248), aenderung_*.tif (Gitter wie dgm_spiel.tif, Float32,
#   Wert = neues y, NaN = unverändert; in Namensfolge eingesetzt, hier aenderung_slot.tif aus gelaende_slot.py), slot.json, RAHMEN.json neben diesem Skript.
# hoehe.bin = zwei Blöcke im Teufelsberg-Format hintereinander (Muster daten/cinque/gelaende_hoehe.py):
#   1. grob: 3073 × 3073 Punkte, 2 m, x0 = z0 = −3072 (ganzer Rasterbereich), Versatz −100, Skala 0,02 (y −100 … 1210,7)
#   2. fein: 2049 × 4097 Punkte, 1 m, x0 = −1024, z0 = −2048 (Feinbereich), Versatz −50, Skala 0,0125 (y −50 … 769,2)
#   Je Block Kopf 32 Byte („HOEH“, Breite, Höhe, x0, z0, Schritt, Versatz, Skala), UInt16 je Punkt, ab Zeile 2 Differenz zur Zeile darüber (mod 65536).
#   Unter dem feinen Block trägt der grobe dieselben Höhen (jeder zweite Punkt des 1-m-Gitters). Alle vier Kanten des feinen Blocks liegen auf der
#   groben Kante (Zwischenpunkte linear zwischen den groben Punkten), wie nahtAngleichen im Spiel.
# Weitere Ausgaben: <roh>/gelaende/dgm_fertig.tif (1 m über den Rasterbereich, so wie das Spiel liest: im Feinbereich der feine Block, sonst der grobe
#   bilinear; für Boden B5), hoehe.json (Messwerte), daten/paria/achsen.json (Achsen und Kontrollpunkte nach dem Ausräumen).
# karte.json: Sonne als Gitter-Azimut (Hochsommer gegen Mittag: 15.07.2023, 11:46 MST, Zeit des Arizona-Bildflugs laut boden_sonne.py, NOAA-Formeln),
#   Decke = höchster Punkt im Kartengebiet + 150 m, auf 10 m aufgerundet.
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I gelaende_hoehe.py <roh/paria> <assets/paria>
import datetime, glob, gzip, hashlib, json, math, os, struct, sys, zoneinfo
import numpy as np, rasterio
from pyproj import Transformer
from scipy.ndimage import map_coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, KONVERGENZ, RASTER, FEIN as FEIN_B, KARTE, gitter_azimut, _R as R

ROH, ZIEL = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); GEL = os.path.join(ROH, 'gelaende')
os.makedirs(os.path.join(ZIEL, 'boden'), exist_ok=True)
HALB = RASTER['x1']; N1 = 2 * HALB + 1
GROB = dict(x0=RASTER['x0'], z0=RASTER['z0'], b=HALB + 1, h=HALB + 1, s=2.0, versatz=-100.0, skala=0.02)
FEIN = dict(x0=FEIN_B['x0'], z0=FEIN_B['z0'], b=FEIN_B['x1'] - FEIN_B['x0'] + 1, h=FEIN_B['z1'] - FEIN_B['z0'] + 1, s=1.0, versatz=-50.0, skala=0.0125)
assert (GROB['b'] - 1) % 256 == 0 and (FEIN['b'] - 1) % 256 == 0 and (FEIN['h'] - 1) % 256 == 0
heute = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat()

with rasterio.open(os.path.join(GEL, 'dgm_spiel.tif')) as d: y1 = d.read(1).astype('float64'); profil = d.profile
assert y1.shape == (N1, N1)
y_vor = y1.copy()
aenderungen = {}
for p in sorted(glob.glob(os.path.join(GEL, 'aenderung_*.tif'))):
    with rasterio.open(p) as d: a = d.read(1).astype('float64')
    if a.shape != y1.shape: raise SystemExit('%s: Gitter %s statt %s' % (p, a.shape, y1.shape))
    m = np.isfinite(a)
    aenderungen[os.path.basename(p)] = {'punkte': int(m.sum()), 'gesenkt_max_m': round(float((y1[m] - a[m]).max()), 2) if m.any() else 0,
                                         'angehoben_max_m': round(float((a[m] - y1[m]).max()), 2) if m.any() else 0, 'md5': hashlib.md5(open(p, 'rb').read()).hexdigest()}
    y1[m] = a[m]


def quant(y, v, s):
    w = np.round((y - v) / s)
    if w.min() < 0 or w.max() > 65535: raise SystemExit('Wertebereich: %.2f..%.2f passt nicht zu Versatz %s Skala %s' % (y.min(), y.max(), v, s))
    return w.astype(np.uint16)


def lesen_wie_spiel(w, v, s): return w.astype(np.float32) * np.float32(s) + np.float32(v)


def block(w, p):
    d = w.copy(); d[1:] = (w[1:].astype(np.int64) - w[:-1].astype(np.int64)) % 65536
    kopf = b'HOEH' + struct.pack('<II5f', p['b'], p['h'], p['x0'], p['z0'], p['s'], p['versatz'], p['skala'])
    return kopf + d.astype('<u2').tobytes()


def grobe_kante(werte):
    """Werte der groben Kante (2 m) -> 1-m-Punkte linear dazwischen."""
    a = np.empty(2 * len(werte) - 1); a[0::2] = werte; a[1::2] = (werte[:-1] + werte[1:]) / 2; return a


def verdichten2(g):
    """2-m-Gitter -> 1-m-Gitter, bilinear (gerade Punkte = Werte des 2-m-Gitters)."""
    a = np.empty((2 * g.shape[0] - 1, 2 * g.shape[1] - 1), 'float64')
    a[::2, ::2] = g; a[::2, 1::2] = 0.5 * (g[:, :-1] + g[:, 1:]); a[1::2, :] = 0.5 * (a[:-1:2, :] + a[2::2, :])
    return a


# grob: Punkte bei geraden Metern (jeder zweite Punkt des 1-m-Gitters)
yg = y1[::2, ::2]
wg = quant(yg, GROB['versatz'], GROB['skala']); gg = lesen_wie_spiel(wg, GROB['versatz'], GROB['skala']).astype('float64')
# fein: Ausschnitt, alle vier Kanten auf die grobe Kante legen
r0, c0 = FEIN['z0'] + HALB, FEIN['x0'] + HALB
yf = y1[r0:r0 + FEIN['h'], c0:c0 + FEIN['b']].copy()
gr0, gr1 = (FEIN['z0'] + HALB) // 2, (FEIN['z0'] + FEIN['h'] - 1 + HALB) // 2
gc0, gc1 = (FEIN['x0'] + HALB) // 2, (FEIN['x0'] + FEIN['b'] - 1 + HALB) // 2
kanten = {'nord': (np.s_[0, :], gg[gr0, gc0:gc1 + 1]), 'sued': (np.s_[-1, :], gg[gr1, gc0:gc1 + 1]),
          'west': (np.s_[:, 0], gg[gr0:gr1 + 1, gc0]), 'ost': (np.s_[:, -1], gg[gr0:gr1 + 1, gc1])}
naht_aenderung = {}
for k, (sl, werte) in kanten.items():
    neu = grobe_kante(werte); naht_aenderung[k] = round(float(np.abs(yf[sl] - neu).max()), 3); yf[sl] = neu
wf = quant(yf, FEIN['versatz'], FEIN['skala']); ff = lesen_wie_spiel(wf, FEIN['versatz'], FEIN['skala']).astype('float64')
naht_gelesen = max(float(np.abs(ff[sl] - grobe_kante(werte)).max()) for sl, werte in kanten.values())
quant_fehler = {'grob_max_m': round(float(np.abs(gg - yg).max()), 4), 'fein_max_m': round(float(np.abs(ff - yf).max()), 4)}

daten = block(wg, GROB) + block(wf, FEIN)
soll = 2 * 32 + 2 * (GROB['b'] * GROB['h'] + FEIN['b'] * FEIN['h'])
assert len(daten) == soll, (len(daten), soll)
ziel_bin = os.path.join(ZIEL, 'boden', 'hoehe.bin')
open(ziel_bin + '.neu', 'wb').write(daten); os.replace(ziel_bin + '.neu', ziel_bin)
gz = len(gzip.compress(daten, 9))

# Rücklesen wie src/gelaende.js rasterLesen (Differenzen aufsummieren)
def zuruecklesen(buf, ab):
    b, h, x0, z0, s, v, k = struct.unpack_from('<II5f', buf, ab + 4)
    w = np.frombuffer(buf, '<u2', b * h, ab + 32).reshape(h, b).astype(np.uint32)
    w = (np.cumsum(w, axis=0) % 65536).astype(np.float32)
    return w * np.float32(k) + np.float32(v), ab + 32 + b * h * 2


roh = open(ziel_bin, 'rb').read()
g_l, ende = zuruecklesen(roh, 0); f_l, ende2 = zuruecklesen(roh, ende)
assert ende2 == len(roh) and np.array_equal(g_l, gg.astype(np.float32)) and np.array_equal(f_l, ff.astype(np.float32)), 'Rücklesen weicht ab'

# dgm_fertig.tif: so wie das Spiel liest (fein im Feinbereich, sonst grob bilinear)
fertig = verdichten2(gg)
fertig[r0:r0 + FEIN['h'], c0:c0 + FEIN['b']] = ff
profil.update(dtype='float32', nodata=None, compress='deflate', predictor=3, tiled=True, blockxsize=512, blockysize=512)
p = os.path.join(GEL, 'dgm_fertig.tif')
with rasterio.open(p + '.neu.tif', 'w', **profil) as d:
    d.write(fertig.astype('float32'), 1)
    d.update_tags(inhalt='Gelände wie im Spiel (hoehe.bin rückgelesen): fein im Feinbereich, sonst grob bilinear', werte='y = H - %.0f' % H0,
                  aenderungen=','.join(aenderungen), stand=heute)
os.replace(p + '.neu.tif', p)
ab_quelle = fertig - y1                                                    # Abweichung des gelesenen Geländes vom eingesetzten 1-m-Gitter
im_fein = np.zeros_like(fertig, bool); im_fein[r0:r0 + FEIN['h'], c0:c0 + FEIN['b']] = True

# Decke: höchster Punkt im Kartengebiet + 150 m, auf 10 m aufgerundet
ka = np.s_[KARTE['z0'] + HALB:KARTE['z1'] + HALB + 1, KARTE['x0'] + HALB:KARTE['x1'] + HALB + 1]
kf = fertig[ka]; i_max = np.unravel_index(np.argmax(kf), kf.shape)
hoechster = {'y': round(float(kf.max()), 2), 'x': int(i_max[1] + KARTE['x0']), 'z': int(i_max[0] + KARTE['z0'])}
decke = int(math.ceil((hoechster['y'] + 150) / 10.0) * 10)


# Sonne (NOAA-Formeln, wie die Tabellen der NOAA; Refraktion für Höhen über 5°)
def sonnenstand(t_utc, lat, lon):
    jd = t_utc.timestamp() / 86400.0 + 2440587.5; T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360; M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T); Mr = math.radians(M)
    C = math.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(2 * Mr) * (0.019993 - 0.000101 * T) + math.sin(3 * Mr) * 0.000289
    om = 125.04 - 1934.136 * T; lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(om))
    eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * math.cos(math.radians(om))
    dekl = math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam)))
    yy = math.tan(math.radians(eps / 2)) ** 2; L0r = math.radians(L0)
    zgl = 4 * math.degrees(yy * math.sin(2 * L0r) - 2 * e * math.sin(Mr) + 4 * e * yy * math.sin(Mr) * math.cos(2 * L0r) - 0.5 * yy * yy * math.sin(4 * L0r) - 1.25 * e * e * math.sin(2 * Mr))
    minuten = t_utc.hour * 60 + t_utc.minute + t_utc.second / 60
    ha = math.radians(((minuten + zgl + 4 * lon) % 1440) / 4 - 180); la = math.radians(lat)
    cz = max(-1.0, min(1.0, math.sin(la) * math.sin(dekl) + math.cos(la) * math.cos(dekl) * math.cos(ha))); hoehe = 90 - math.degrees(math.acos(cz))
    if hoehe > 5: hoehe += (58.1 / math.tan(math.radians(hoehe)) - 0.07 / math.tan(math.radians(hoehe)) ** 3 + 0.000086 / math.tan(math.radians(hoehe)) ** 5) / 3600
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dekl) * math.cos(la))) + 180) % 360
    return az, hoehe


lon, lat = Transformer.from_crs(6341, 4326, always_xy=True).transform(E0, N0)
zeit = datetime.datetime(2023, 7, 15, 11, 46, tzinfo=datetime.timezone(datetime.timedelta(hours=-7)))
az_wahr, s_hoehe = sonnenstand(zeit.astimezone(datetime.timezone.utc), lat, lon)
sonne = {'azimut': round(gitter_azimut(az_wahr), 1), 'hoehe': round(s_hoehe, 1)}
dez = lambda v, n=1: ('%.*f' % (n, v)).replace('.', ',').replace('-', '−')               # Zahl im Text: Dezimalkomma, echtes Minus

karte = {
    'name': 'paria', 'bezug_h': int(round(H0)), 'bezug': 'NAVD88 (orthometrisch, wie USGS 3DEP)', 'epsg': 6341, 'ursprung': {'E': E0, 'N': N0},
    'konvergenz_grad': KONVERGENZ,
    'rechteck': dict(KARTE), 'fein': dict(FEIN_B), 'raster': dict(RASTER),
    'sonne': sonne,
    'sonne_herkunft': ('Hochsommer gegen Mittag, damit Licht bis in die Schlucht fällt: 15.07.2023 11:46 MST, die Zeit des Arizona-Bildflugs (NAIP 2023), die '
                       'daten/paria/boden_sonne.py aus dem Luftbild schätzt. Sonnenbahn nach den NOAA-Formeln am Ursprung (%s° N, %s° W): wahrer Azimut %s°, '
                       'Höhe %s°; Gitter-Azimut = wahr + %s° (Meridiankonvergenz). Geht im Spiel der Sonne aus boden.json vor.'
                       % (dez(lat, 5), dez(-lon, 5), dez(az_wahr), dez(s_hoehe), dez(-KONVERGENZ, 2))),
    'decke': decke,
    'decke_herkunft': 'höchster Punkt im Kartengebiet y %s (x %s, z %s) + 150 m, auf 10 m aufgerundet' % (dez(hoechster['y'], 2), dez(hoechster['x'], 0), dez(hoechster['z'], 0)),
    'stile': [],
    'quellen': [
        'USGS 3DEP 1 m: UT_StatewideKane_2020_A20 (Lidar UT_KaneCo_2019, QL2) und AZ_CentralCoconino_B22 (Lidar AZ_CenCoconino_1_B22, QL1), gemeinfrei; '
        'Naht überblendet, Buckskin-Slot ausgeräumt und verbreitert (daten/paria/gelaende_*.py)',
        'USDA NAIP über den NAIP-Dienst der USGS (Arizona 2023 0,3 m, Utah 2021 0,6 m), gemeinfrei, Nennung erbeten (USDA FPAC-BC APFO)',
        'OpenStreetMap-Mitwirkende (ODbL): Wasserläufe Paria River und Buckskin Gulch (Mittellinien), Landesgrenze Utah/Arizona',
        'Poly Haven: Felsbild für Wände und Boden aus der Nähe (daten/paria/felswand.py), CC0',
    ],
}
json.dump(karte, open(os.path.join(ZIEL, 'karte.json'), 'w'), ensure_ascii=False, indent=1)
gel = {'wasser': [], 'quelle': 'USGS 3DEP 1-m-DGM UT_StatewideKane_2020_A20 und AZ_CentralCoconino_B22 (gemeinfrei), Naht am Nordrand der Arizona-Daten überblendet; '
                               'Buckskin-Slot ausgeräumt und verbreitert: 2,5-fach, wo er auf Sohle + 5 m höchstens 8 m breit ist (in Brücken gegen die angenommene echte Breite, mindestens 3,5 m), breitere Stücke auf höchstens 20 m (daten/paria/gelaende_slot.py); keine Wasserflächen'}
json.dump(gel, open(os.path.join(ZIEL, 'boden', 'gelaende.json'), 'w'), ensure_ascii=False, indent=1)

# Achsen und Kontrollpunkte (nach dem Ausräumen, so wie das Spiel liest)
hoehe = lambda x, z: float(map_coordinates(fertig, [[z + HALB], [x + HALB]], order=1)[0])
slot = json.load(open(os.path.join(GEL, 'slot.json')))
A = np.array([[a[0], a[1], a[2], a[5], a[7] if a[7] is not None else np.nan, a[8] if a[8] is not None else np.nan] for a in slot['achse']], float)
mi = R['mittellinien_info']; P = np.array(R['mittellinien']['paria'], float); sP = mi['station0_m']['paria'] + mi['schritt_m'] * np.arange(len(P))
r1 = lambda v: None if not np.isfinite(v) else round(float(v), 1)
buck = [[r1(a[0]), r1(a[1]), r1(a[2]), round(hoehe(a[0], a[1]), 2), r1(a[4]), r1(a[5])] for a in A[::-5][::-1]]    # alle 10 m, letzter Punkt = Mündung
paria = []
for x, z, s in zip(P[:, 0], P[:, 1], sP):
    if s % 10 or s < -500 or s > 2500: continue
    nx = np.linspace(-4, 4, 33); i = int(np.argmin(np.abs(sP - s))); j0, j1 = max(0, i - 2), min(len(P) - 1, i + 2)
    t = P[j1] - P[j0]; t /= np.hypot(*t) or 1; n_ = np.array([-t[1], t[0]])
    so = min(hoehe(x + u * n_[0], z + u * n_[1]) for u in nx); paria.append([r1(x), r1(z), int(s), round(so, 2)])
i_slot = int(np.argmin(np.abs(A[:, 2] - (-1500)))); i_par = int(np.argmin(np.abs(sP - 1000)))
kontrolle = [{'name': 'Mündung, Sohle', 'x': R['muendung']['x'], 'z': R['muendung']['z'], 'y': round(hoehe(R['muendung']['x'], R['muendung']['z']), 2)}]
for st in R['starts']: kontrolle.append({'name': 'Start ' + st['label'], 'x': st['x'], 'z': st['z'], 'y': round(hoehe(st['x'], st['z']), 2), 'y_vorher': st['gelaende_y']})
kontrolle.append({'name': 'Buckskin-Slot s −1500 (Achse slot.json), Sohle', 'x': r1(A[i_slot, 0]), 'z': r1(A[i_slot, 1]), 'y': round(hoehe(A[i_slot, 0], A[i_slot, 1]), 2)})
kontrolle.append({'name': 'Paria s 1000, Sohle', 'x': r1(P[i_par, 0]), 'z': r1(P[i_par, 1]), 'y': [p[3] for p in paria if p[2] == 1000][0]})
achsen = {'stand': heute, 'quelle': 'daten/paria/gelaende_hoehe.py aus slot.json und RAHMEN.json, Höhen aus hoehe.bin (rückgelesen)',
          'bedeutung': {'buckskin': 'Achse nach dem Ausräumen alle 10 m: [x, z, s, Sohle y, Breite auf Sohle + 5 m vorher, nachher]; s = Bogenlänge der Achse, 0 = Mündung',
                        'paria_unten': 'Mittellinie (RAHMEN.json) alle 10 m von s −500 bis 2500: [x, z, s, Sohle y (tiefster Punkt ±4 m)]',
                        'kontrolle': 'Punkte mit Höhe der Fläche wie gelesen (y), Starts mit y_vorher aus RAHMEN.json'},
          'buckskin': buck, 'paria_unten': paria, 'kontrolle': kontrolle}
json.dump(achsen, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'achsen.json'), 'w'), ensure_ascii=False)

info = {'stand': heute, 'hoehe_bin_byte': len(daten), 'hoehe_bin_gzip9_byte': gz, 'md5': hashlib.md5(daten).hexdigest(), 'aenderungen': aenderungen,
        'grob': {k: v for k, v in GROB.items()}, 'fein': {k: v for k, v in FEIN.items()},
        'grob_y': [round(float(gg.min()), 2), round(float(gg.max()), 2)], 'fein_y': [round(float(ff.min()), 2), round(float(ff.max()), 2)],
        'H': [round(float(gg.min()) + H0, 2), round(float(gg.max()) + H0, 2)],
        'quantisierung': quant_fehler, 'naht_aenderung_m': naht_aenderung, 'naht_abweichung_gelesen_m': round(naht_gelesen, 4),
        'fertig_gegen_1m_gitter': {'fein_max_m': round(float(np.abs(ab_quelle[im_fein]).max()), 3), 'grob_p99_m': round(float(np.percentile(np.abs(ab_quelle[~im_fein]), 99)), 3),
                                   'grob_max_m': round(float(np.abs(ab_quelle[~im_fein]).max()), 3)},
        'hoechster_punkt_karte': hoechster, 'decke': decke, 'sonne': sonne, 'sonne_wahr': [round(az_wahr, 2), round(s_hoehe, 2)], 'ursprung_lonlat': [round(lon, 5), round(lat, 5)],
        'kontrolle': kontrolle}
json.dump(info, open(os.path.join(GEL, 'hoehe.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False))
