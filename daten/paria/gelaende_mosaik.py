# Gelände der Probe „Paria Canyon“ (Karte 6), Schritt 1: ein 1-m-Gitter über den ganzen Rasterbereich mit weicher Naht der beiden Messprojekte.
# Eingaben (<roh> = ~/drift/roh/paria, geladen von daten_laden.py): dl/hoehen/dgm_grob_2m.tif (2 m, Rasterbereich), dl/hoehen/dgm_fein_1m.tif
#   (1 m, Feinbereich), dl/hoehen/naht/streifen_{ut,az}_1m.tif (Originalpixel beider 1-m-DGM, Streifen z −150 … 1350 über die ganze Rasterbreite).
# Ausgaben (<roh>/gelaende): dgm_spiel.tif (6145 × 6145 Punkte, 1 m, x/z −3072 … 3072, Zeile 0 = z −3072 (Norden), Wert y = H − H0, Float32;
#   außerhalb des Feinbereichs aus dem 2-m-Block bilinear verdichtet, die geraden Punkte sind genau die Werte des 2-m-Blocks),
#   quelle_spiel.tif (UInt8: 1 Utah UT_StatewideKane_2020_A20, 2 Arizona AZ_CentralCoconino_B22, 3 Naht, beide gemischt), mosaik.json (Messwerte).
# Naht: Der Höhendienst nimmt Arizona, wo es Daten hat. Die Grenze liegt deshalb weder bei 37° N noch an der Landesgrenze, sondern am schrägen
#   Nordrand der Arizona-Daten (z ≈ 86 … 1045); Utah reicht überall 99 m weiter nach Süden. Über einen Streifen von 3 bis 43 m südlich dieses Rands
#   wird je Punkt von Utah auf Arizona überblendet (smoothstep, Werte aus den Originalpixeln beider Projekte, Mittel 2 × 2 wie der Dienst).
#   Von 4 m nördlich bis 3 m südlich des Rands gilt Utah allein: Der Dienst mischt dort Pixel beider Projekte (an Felswänden bis 51 m daneben).
#   Der gemessene Versatz Utah − Arizona ist klein (Hochfläche −2 cm, Paria-Sohle −21 cm), an senkrechten Wänden liegen die Wände der beiden
#   Projekte bis einige Meter auseinander; die Überblendung führt beides ohne Stufe ineinander.
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I gelaende_mosaik.py <roh/paria>
import datetime, json, os, sys, time, zoneinfo
import numpy as np, rasterio
from rasterio.transform import Affine
from scipy.ndimage import distance_transform_edt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0, H0, RASTER, FEIN

ROH = os.path.abspath(sys.argv[1]); AUS = os.path.join(ROH, 'gelaende'); os.makedirs(AUS, exist_ok=True)
HALB = RASTER['x1']; N = 2 * HALB + 1                                   # 6145 Punkte je Richtung
NAHT_AB, NAHT_LANG, NORD_RAND = 3.0, 40.0, 4.0                          # Überblendung 3 … 43 m südlich des Arizona-Rands, Utah allein ab 4 m nördlich
t0 = time.time()
log = lambda *a: print('%6.1f s' % (time.time() - t0), *a, flush=True)


def lesen(name):
    with rasterio.open(os.path.join(ROH, 'dl', 'hoehen', name)) as d: return d.read(1).astype('float64'), d.transform


G, tg = lesen('dgm_grob_2m.tif'); F, tf = lesen('dgm_fein_1m.tif')
assert G.shape == (HALB + 1, HALB + 1) and F.shape == (FEIN['z1'] - FEIN['z0'] + 1, FEIN['x1'] - FEIN['x0'] + 1), (G.shape, F.shape)
assert np.isfinite(G).all() and np.isfinite(F).all(), 'NaN in den Höhenblöcken'
# 1-m-Gitter: grob bilinear verdichten (gerade Punkte = 2-m-Werte), dann den feinen Block einsetzen


def verdichten2(g):
    """2-m-Gitter -> 1-m-Gitter, bilinear (gerade Punkte = Werte des 2-m-Gitters)."""
    a = np.empty((2 * g.shape[0] - 1, 2 * g.shape[1] - 1), 'float64')
    a[::2, ::2] = g; a[::2, 1::2] = 0.5 * (g[:, :-1] + g[:, 1:]); a[1::2, :] = 0.5 * (a[:-1:2, :] + a[2::2, :])
    return a


y = verdichten2(G)
fr, fc = FEIN['z0'] + HALB, FEIN['x0'] + HALB
grob_gegen_fein = float(np.abs(y[fr:fr + F.shape[0]:2, fc:fc + F.shape[1]:2] - F[::2, ::2]).max())
y[fr:fr + F.shape[0], fc:fc + F.shape[1]] = F
log('1-m-Gitter', y.shape, 'grob gegen fein (gerade Punkte) höchstens %.3f m' % grob_gegen_fein)

# Streifen: Originalpixel (Mitte auf halben Metern) -> Gitterpunkte auf ganzen Metern, Mittel 2 × 2
with rasterio.open(os.path.join(ROH, 'dl', 'hoehen', 'naht', 'streifen_ut_1m.tif')) as d: ut, tu = d.read(1).astype('float64'), d.transform
with rasterio.open(os.path.join(ROH, 'dl', 'hoehen', 'naht', 'streifen_az_1m.tif')) as d: az, ta = d.read(1).astype('float64'), d.transform
assert tu == ta and abs(tu.c - (E0 - HALB - 1)) < 1e-6 and ut.shape[1] == N + 1, (tu, ut.shape)
z_oben = int(round(N0 - tu.f))                                          # z der Pixeloberkante der ersten Zeile (−150)
mittel = lambda a: 0.25 * (a[:-1, :-1] + a[1:, :-1] + a[:-1, 1:] + a[1:, 1:])
gu, ga = mittel(ut), mittel(az); del ut, az
zs0 = z_oben + 1; zs = zs0 + np.arange(gu.shape[0])                     # Gitter-z der Streifenzeilen (−149 … 1349)
vu, va = np.isfinite(gu), np.isfinite(ga)
r0 = zs0 + HALB                                                          # erste Zeile des Streifens im 1-m-Gitter
dienst = y[r0:r0 + gu.shape[0]].copy()
log('Streifen', gu.shape, 'z %d … %d' % (zs[0], zs[-1]), 'Utah gültig %.1f %%, Arizona %.1f %%' % (100 * vu.mean(), 100 * va.mean()))

# Abstand zum Nordrand der Arizona-Daten: positiv in Arizona, negativ nördlich davon
d_az = distance_transform_edt(va) - distance_transform_edt(~va)
d_ut = distance_transform_edt(vu)                                       # Abstand zum Südrand der Utah-Daten (in Utah)
w = np.clip((d_az - NAHT_AB) / NAHT_LANG, 0, 1); w = w * w * (3 - 2 * w)
band = (d_az >= -NORD_RAND) & (d_az <= NAHT_AB + NAHT_LANG + 1.5) & vu
ueberlappung_knapp = int((band & va & (d_ut < 1.5)).sum())               # Utah endet im Band? (Soll 0: Utah reicht 99 m weiter)
neu = np.where(va, gu + w * (ga - gu), gu)
# Prüfung an den Bandkanten: dort muss der Mischwert dem Dienst entsprechen (Dienst = Mittel 2 × 2 bis auf 1 cm)
# (Feinbereich: alle Punkte; außerhalb nur die geraden Punkte, die ungeraden sind dort aus dem 2-m-Block verdichtet)
gerade = np.zeros(gu.shape, bool); gerade[(zs % 2 == 0), :] = True; gerade[:, 1::2] = False
im_fein = np.zeros(gu.shape, bool); im_fein[(zs >= FEIN['z0']) & (zs <= FEIN['z1']), fc:fc + F.shape[1]] = True
zaehlt = im_fein | gerade
innen_kante = band & zaehlt & (d_az >= NAHT_AB + NAHT_LANG) & (d_az <= NAHT_AB + NAHT_LANG + 1.5)
nord_kante = band & zaehlt & (d_az <= -NORD_RAND + 1.0)
kante = {'sued_m': float(np.abs(neu - dienst)[innen_kante].max()), 'nord_m': float(np.abs(neu - dienst)[nord_kante].max())}
aenderung = np.where(band & zaehlt, neu - dienst, 0.0)
y[r0:r0 + gu.shape[0]] = np.where(band, neu, dienst)
# Außerhalb des Feinbereichs die ungeraden Punkte wieder aus den geraden (wie im groben Block), damit das 1-m-Gitter dort einheitlich verdichtet ist
yv = verdichten2(y[::2, ::2]); fein_m = np.zeros((N, N), bool); fein_m[fr:fr + F.shape[0], fc:fc + F.shape[1]] = True
y[~fein_m] = yv[~fein_m]; del yv
log('Naht', 'Punkte im Band %d, Änderung gegen den Dienst: Median %.3f m, p99 %.2f m, höchstens %.1f m; Bandkanten %s' %
    (band.sum(), np.median(np.abs(aenderung[band & zaehlt])), np.percentile(np.abs(aenderung[band & zaehlt]), 99), np.abs(aenderung).max(), kante))

# Sprung quer zum Arizona-Rand vorher (Dienst) und nachher: je Spalte Sprung der ersten Differenz an der Randzeile gegen das Mittel der beiden
# Nachbardifferenzen (ein Versatz der Projekte erscheint dort ganz), nur flache Stellen (< 20°). Feinbereich je 1 m, ganzes Raster je 2 m (gerade Punkte)
gz, gx = np.gradient(dienst); neig = np.degrees(np.arctan(np.hypot(gx, gz)))
ys = y[r0:r0 + gu.shape[0]]


def spruenge(schritt, spalten):
    vor, nach = [], []
    zeilen = np.arange(0, gu.shape[0]) if schritt == 1 else np.where(zs % 2 == 0)[0]
    for c in spalten:
        v = va[zeilen, c]
        if not v.any(): continue
        j = int(np.argmax(v))
        if j < 2 or j > len(zeilen) - 2: continue
        i = zeilen[j - 2:j + 2]
        if neig[i[0]:i[-1] + 1, c].max() >= 20: continue
        for Y, liste in ((dienst, vor), (ys, nach)):
            h = Y[i, c]; dd = np.diff(h); liste.append(abs(dd[1] - 0.5 * (dd[0] + dd[2])))
    return vor, nach


q = lambda v, p: round(float(np.percentile(v, p)), 3) if len(v) else None
sprung = {}
for name, schritt, spalten in (('fein_1m', 1, range(fc, fc + F.shape[1])), ('raster_2m', 2, range(0, N, 2))):
    vor, nach = spruenge(schritt, spalten)
    sprung[name] = {'spalten': len(vor), 'vorher_m': {'median': q(vor, 50), 'p95': q(vor, 95), 'max': q(vor, 100)},
                    'nachher_m': {'median': q(nach, 50), 'p95': q(nach, 95), 'max': q(nach, 100)}}
sprung['bedeutung'] = ('Sprung der Höhe an der Randzeile der Arizona-Daten gegen den Verlauf daneben (erste Differenz an der Randzeile minus Mittel der Nachbardifferenzen), '
                       'flache Stellen unter 20°: vorher steckt dort der Versatz der Projekte, nachher nur noch die Rauheit des Geländes')
# Versatz Utah − Arizona auf der Hochfläche (flach, Überlappung) und Neigung des Mischwerts
flach = vu & va & (neig < 10)
versatz = {'hochflaeche_n': int(flach.sum()), 'median_m': q((gu - ga)[flach], 50), 'p5_m': q((gu - ga)[flach], 5), 'p95_m': q((gu - ga)[flach], 95)}
log('Sprung', sprung, 'Versatz', versatz)

# Quelle je Punkt
quelle = np.empty((N, N), 'uint8'); zz = np.arange(N) - HALB
quelle[zz < zs[0]] = 1; quelle[zz > zs[-1]] = 2
qs = np.where(va, 2, 1).astype('uint8'); qs[band & (w < 1) & (w > 0)] = 3; qs[band & ((w == 0) | ~va)] = 1
quelle[r0:r0 + gu.shape[0]] = qs
anteil = {k: round(100 * float((quelle == v).mean()), 2) for k, v in (('utah', 1), ('arizona', 2), ('naht', 3))}
fq = quelle[fr:fr + F.shape[0], fc:fc + F.shape[1]]
anteil_fein = {k: round(100 * float((fq == v).mean()), 2) for k, v in (('utah', 1), ('arizona', 2), ('naht', 3))}

# Schreiben: y = H − H0, Pixelmitte = Gitterpunkt
yy = (y - H0).astype('float32')
profil = dict(driver='GTiff', width=N, height=N, count=1, crs='EPSG:6341', transform=Affine(1, 0, E0 - HALB - 0.5, 0, -1, N0 + HALB + 0.5),
              compress='deflate', tiled=True, blockxsize=512, blockysize=512)
ziel = os.path.join(AUS, 'dgm_spiel.tif')
with rasterio.open(ziel + '.neu.tif', 'w', dtype='float32', predictor=3, nodata=float('nan'), **profil) as d:
    d.write(yy, 1)
    d.update_tags(inhalt='Gelände Paria Canyon (Probe), 1-m-Gitter über den Rasterbereich, Naht Utah/Arizona überblendet (gelaende_mosaik.py)',
                  gitter='Pixelmitte = Gitterpunkt; x = E - %.0f, z = %.0f - N; erste Zeile z = %d (Norden), erste Spalte x = %d, Schritt 1 m' % (E0, N0, -HALB, -HALB),
                  werte='y = H - %.0f (H in m über NAVD88)' % H0)
os.replace(ziel + '.neu.tif', ziel)
ziel = os.path.join(AUS, 'quelle_spiel.tif')
with rasterio.open(ziel + '.neu.tif', 'w', dtype='uint8', nodata=0, **profil) as d:
    d.write(quelle, 1); d.update_tags(werte='1 Utah (UT_StatewideKane_2020_A20), 2 Arizona (AZ_CentralCoconino_B22), 3 Naht (beide überblendet)')
os.replace(ziel + '.neu.tif', ziel)
info = {'stand': datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat(), 'gitter': {'punkte': [N, N], 'x0': -HALB, 'z0': -HALB, 'schritt': 1.0, 'werte': 'y = H - %.0f' % H0},
        'y_bereich': [round(float(yy.min()), 2), round(float(yy.max()), 2)], 'H_bereich': [round(float(y.min()), 2), round(float(y.max()), 2)],
        'grob_gegen_fein_m': round(grob_gegen_fein, 4),
        'naht': {'regel': 'Arizona-Rand = erster gültiger Arizona-Punkt (Mittel 2 × 2 aller vier Pixel gültig); Utah allein von %g m nördlich bis %g m südlich, '
                          'smoothstep auf Arizona bis %g m südlich' % (NORD_RAND, NAHT_AB, NAHT_AB + NAHT_LANG),
                 'punkte_im_band': int(band.sum()), 'utah_endet_im_band_punkte': ueberlappung_knapp,
                 'aenderung_gegen_dienst_m': {'median': q(np.abs(aenderung[band & zaehlt]), 50), 'p99': q(np.abs(aenderung[band & zaehlt]), 99), 'max': round(float(np.abs(aenderung).max()), 2)},
                 'bandkanten_abweichung_m': {k: round(v, 4) for k, v in kante.items()},
                 'arizona_rand_z': {'x_%d' % x: float(zs[int(np.argmax(va[:, x + HALB]))]) for x in range(-3000, 3001, 500)},
                 'utah_ende_z': {'x_%d' % x: float(zs[len(zs) - 1 - int(np.argmax(vu[::-1, x + HALB]))]) for x in range(-3000, 3001, 500)},
                 'sprung': sprung, 'versatz_ut_minus_az': versatz},
        'quelle_prozent': {'raster': anteil, 'fein': anteil_fein}}
json.dump(info, open(os.path.join(AUS, 'mosaik.json'), 'w'), ensure_ascii=False, indent=1)
log('fertig', json.dumps(info, ensure_ascii=False))
