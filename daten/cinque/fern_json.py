# Fernsicht Cinque Torri, Schritt 6 (nach fern_packen.py): fern.json (Bildrechtecke, Kreis, Dunstvorschlag, Erdkrümmung, Gipfel zur Orientierung, Zahlen, Quellen),
# FERNWERTE.json für den Baustein Spielcode (Durchgänge, Dunst) und die Marke FERTIG.
# Mac mini: ~/drift/venv/bin/python -I fern_json.py
import os, sys, json, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fern_lib as L

AUS = L.FW + 'aus/'; ZW = L.FW + 'zwischen/'
R = 8000; DUNST = [0.000025, 2000, 42000]
HAUPT = dict(near=0.2, far=12000); HINTERGRUND = dict(radius=R, near=1500, far=50000)
um = json.load(open(ZW + 'umland_stat.json')); sk = json.load(open(ZW + 'skyline_stat.json')); nah = json.load(open(ZW + 'nah_stat.json'))
fa = json.load(open(ZW + 'farbe_stat.json'))
DATEIEN = ('fern.json', 'umland.glb', 'umland.bin', 'weit.bin', 'nah.glb', 'skyline.glb')
groesse = {f: os.path.getsize(AUS + f) for f in DATEIEN if f != 'fern.json' and os.path.exists(AUS + f)}


def dunst(l, dy, ycam):
    k = dy / DUNST[1]; w = 1.0 if abs(k) < 1e-3 else (1 - math.exp(-k)) / k
    t = DUNST[0] * l * math.exp(-max(ycam, 0) / DUNST[1]) * w + (l / DUNST[2]) ** 5
    return 1 - math.exp(-t)


# Gipfel zur Orientierung (Ansichten, Prüfungen): ungefähre Lage und Höhe aus allgemeiner Kenntnis; genau = höchster Punkt im Höhenmodell
# im Umkreis 700 m, sonst (Höhe mehr als 40 m zu niedrig) im Umkreis 2500 m
GIPFEL = {'Tofana di Rozes': (46.5370, 12.0511, 3225), 'Tofana di Mezzo': (46.5381, 12.0700, 3244), 'Lagazuoi di Mezzo': (46.536886, 12.018864, 2774),
          'Averau': (46.5005, 12.0374, 2649), 'Nuvolau': (46.4953, 12.0456, 2575), 'Croda da Lago': (46.4833, 12.0975, 2701),
          'Sorapiss': (46.5130, 12.2130, 3205), 'Cristallo': (46.5780, 12.1950, 3221), 'Antelao': (46.4520, 12.2620, 3264),
          'Pelmo': (46.4200, 12.1350, 3168), 'Civetta': (46.3800, 12.0540, 3220), 'Marmolada (Punta Penia)': (46.4344, 11.8506, 3343),
          'Sella (Piz Boè)': (46.5103, 11.8278, 3152), 'Croda Rossa d\'Ampezzo': (46.6300, 12.1150, 3146), 'Tre Cime di Lavaredo': (46.6186, 12.3053, 2999),
          'Col di Lana': (46.4960, 11.9600, 2462)}
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32632, always_xy=True)
HO = L.Hoehen(ausgabe=False)
gipfel = {}
for n, (lat, lon, soll) in GIPFEL.items():
    E, N = tr.transform(lon, lat); x0, z0 = E - L.E0, L.N0 - N
    for rad in ((150,) if n.endswith('di Mezzo') and 'Lagazuoi' in n else (700, 2500)):
        gx, gz = np.meshgrid(np.arange(-rad, rad + 1, 10.0), np.arange(-rad, rad + 1, 10.0)); m = gx * gx + gz * gz <= rad ** 2
        h = HO.hoehe(x0 + gx[m], z0 + gz[m]); i = int(np.argmax(h))
        if h[i] > soll - 40: break
    x, z = float(x0 + gx[m][i]), float(z0 + gz[m][i])
    gipfel[n] = dict(x=round(x), z=round(z), y=round(float(h[i]) - L.H0 - float(L.kruemmung(x, z)), 1), hoehe_m=round(float(h[i])), hoehe_soll_m=soll,
                     entfernung_km=round(math.hypot(x, z) / 1000, 1))
start = (1722, 40, -160)                                                    # Rifugio Cinque Torri
for g in gipfel.values():
    l = math.dist(start, (g['x'], g['y'], g['z'])); g['dunst_vom_rifugio'] = round(dunst(l, g['y'] - start[1], start[1]), 2)

J = {
  'kreis': {'mitte': [0, 0], 'radius': R, 'innen': f"umland.glb, nah.glb (Hauptdurchgang, near {HAUPT['near']}, far {HAUPT['far']})",
            'aussen': f"skyline.glb (Hintergrund-Durchgang, near {HINTERGRUND['near']}, far {HINTERGRUND['far']}, danach Tiefe löschen)",
            'naht': 'umland.glb reicht bis knapp über den Kreis, der ferne Boden beginnt 300–900 m davor (das Umland zeichnet darüber): keine Lücke'},
  'rechtecke': {'umland': {'datei': 'umland.bin', 'x0': -8192, 'x1': 8192, 'z0': -8192, 'z1': 8192, 'meter_je_bildpunkt': 4},
                'weit': {'datei': 'weit.bin', 'x0': -40960, 'x1': 40960, 'z0': -40960, 'z1': 40960, 'meter_je_bildpunkt': 20}},
  'uv': 'Bilder: u = (x - x0) / (x1 - x0), v = (z - z0) / (z1 - z0) aus der Weltlage, erste Bildzeile = z0 (Norden), Textur ohne flipY (bodenMaterial). '
        'Kein TEXCOORD_0. umland.glb: umland.bin, außerhalb weit.bin; skyline boden_fern_*: weit.bin (extras.boden = "weit").',
  'glb': 'Lage int16 je Netz, Mitte und gleichmäßige Skala am Knoten (KHR_mesh_quantization), Normalen int8, Farbe uint8, alle Ströme EXT_meshopt_compression '
         '(fern_packen.py, wie felsen.glb; glbLaden mit MeshoptDecoder). Wer die Lage aus geometry.attributes.position liest, muss matrixWorld anwenden.',
  'bilder': {'quelle': 'Sentinel-2 L2A S2A_32TQS_20230811 (Westrand S2A_32TPS_20230811, Wolken aus S2A_32TQS_20230821)',
             'aufbereitung': 'Rückstrahlung (L2A, Sen2Cor mit Geländeentzerrung), Schlagschatten aufgehellt, Farbe so vorverzerrt, dass bodenMaterial die gemessene Albedo zeigt',
             'pruefung': {k: v.get('shader') for k, v in fa.items() if isinstance(v, dict)}},
  'umland_aufbau': {'boden': 'dgm_umland 5 m (Baustein Gelände), am Rasterrand genau hoehe.bin (dgm_spiel jeder zweite Punkt), Übergang 40 m',
                    'kronenteppich': 'wald/ring.npz (Baustein Bäume: CHM 2021 Cortina, nDSM PST 2009/2010), ohne Messung ESA WorldCover Wald × 13 m; 20 m weich, × 0,9; wächst 200–700 m außerhalb des Rasters an (davor der Baumring)',
                    'baumring': 'baumring.json (fern_baumring.py): Einzelbäume bis 650 m hinter dem Rasterrand, voll dicht bis 200 m, Dichte aus ring.npz bzw. WorldCover, Fuß auf umland.glb',
                    'netz': f"RTIN 4 m, Fehler {um['k']:.5f} × Abstand zum fliegbaren Rechteck (mindestens 0,25 m), senkrecht zur Fläche; Randstreifen 8 m am Rasterrand (zur Mitte gewandt)",
                    'haeuser': 'nah.glb: Umrisse Regione del Veneto als Klötze mit Satteldach auf dem Umland-Netz'},
  'farbe': 'COLOR_0 = Albedo linear (glTF). Häuser: Wand/Dach aus Paletten; boden_fern: Albedo des weiten Bilds (nur Ersatz, wenn weit.bin fehlt). Normalen Int8 (KHR_mesh_quantization).',
  'erdkruemmung': {'formel': 'y = H - 2100 - (x^2 + z^2) * k * rampe, rampe = 0 am Rasterrand (Chebyshev 2560), voll ab 600 m dahinter (smoothstep)',
                   'k': L.KR, 'refraktion': 0.13, 'erdradius_m': 6371000,
                   'beispiel_m': {'4 km': round(16e6 * L.KR, 2), '8 km': round(64e6 * L.KR, 2), '20 km': round(4e8 * L.KR, 1), '44 km': round(44000 ** 2 * L.KR, 1)}},
  'dunst': {'vorschlag_uDunst': DUNST,
            'hinweis': 'Klare Bergluft: Dichte 0,000025 je m auf 2100 m (Spiel-y 0), nach oben dünner (Skalenhöhe 2000 m), ab rund 30 km Übergang in den Horizont (z = 42000). '
                       'Vom Rifugio Cinque Torri aus: Gipfel in 15–20 km leicht bläulich (siehe gipfel.*.dunst_vom_rifugio), der Rand in 44 km fast ganz im Himmel.',
            'beispiele_vom_rifugio': {f'{d} km waagrecht': round(dunst(d * 1000, 0, 40), 2) for d in (2, 6, 10, 15, 20, 30, 44)}},
  'gipfel': gipfel,
  'dreiecke': {'umland': um['dreiecke'], 'nah': nah['nah']['dreiecke'] + nah['weit']['dreiecke'], 'skyline_boden': sk['dreiecke_boden'],
               'skyline_haeuser': sum(h.get('dreiecke', 0) for h in sk['haeuser'])},
  'netze': {'umland': 16, 'skyline': sk['netze']},
  'bytes': groesse,
  'quellen': ['Sentinel-2 L2A (Copernicus, ESA; Earth Search / AWS Open Data, Bedingungen: frei, vollständig und offen): S2A_32TQS_20230811_0_L2A, S2A_32TPS_20230811_0_L2A, S2A_32TQS_20230821_0_L2A',
              'TINITALY 1.1 (INGV, CC BY 4.0): Tarquini S., Isola I., Favalli M., Battistini A., Dotta G. (2023). TINITALY, a digital elevation model of Italy with a 10 meters cell size (Version 1.1). Istituto Nazionale di Geofisica e Vulcanologia (INGV). https://doi.org/10.13127/tinitaly/1.1',
              'Copernicus DEM GLO-30: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved',
              'ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, CC BY 4.0)',
              'Regione del Veneto: Edifici (Carta Tecnica Regionale / DBT, IODL 2.0), WFS idt2.regione.veneto.it, Abfrage 23.12.2026',
              'Baustein Gelände: dgm_umland, dgm_spiel (MASE/PST LiDAR CC BY 4.0, Regione del Veneto DTM 5 m IODL 2.0, TINITALY CC BY 4.0)',
              'Baustein Bäume: wald/ring.npz (CHM 2021 Cortina, Regione del Veneto IODL 2.0; nDSM MASE/PST 2009/2010 CC BY 4.0)',
              'RTIN-Verfahren nach mapbox/martini (ISC-Lizenz, (c) 2019 Mapbox), in C nachgebaut (tools/fern/rtin.c)'],
  'nicht_echt': ['Häuser außerhalb des Rasters: Grundriss echt (Rechteck darum), Höhe nach der Grundfläche geschätzt, Satteldach 25°, Wand- und Dachfarben aus einer Palette',
                 'Wald außerhalb des Rasters: bis 650 m Einzelbäume des Baumrings (Arten und Höhen vom Rasterrand gespiegelt, Lage zufällig nach der Deckung), dahinter weicher Kronenteppich; wo der Teppich keine Messung hat, Höhe 13 m angenommen; ferner Boden: Wald +14 m',
                 'Bilder entschattet und farblich vorverzerrt (Spielsonne statt Aufnahmesonne); Wolkenlücken aus einem Bild zehn Tage später',
                 'Gipfellagen in fern.json: Näherung, auf den höchsten Punkt des Höhenmodells im Umkreis 700 m gesetzt (nur zur Orientierung)'],
}
open(AUS + 'fern.json', 'w').write(json.dumps(J, ensure_ascii=False, indent=1))
groesse['fern.json'] = os.path.getsize(AUS + 'fern.json')
gesamt = sum(groesse.values())
W = {
  'stand': time.strftime('%Y-%m-%d %H:%M %Z'),
  'hintergrund': HINTERGRUND, 'haupt': HAUPT,
  'begruendung': 'Kreis 8 km = Rand von dgm_umland und ring.npz. Weiteste Ecke des fliegbaren Rechtecks 3465 m von (0, 0); der ferne Boden beginnt bei 7100 m, '
                 'also mindestens 3635 m vor der Kamera. Bei 116° waagrechtem Bildwinkel (Spiel) liegt ein Punkt in der Bildecke 60,4° neben der Blickachse: '
                 'Tiefe = Abstand × cos 60,4° = 1796 m. near 4000 schnitte dort Teile weg (Himmel sichtbar), daher near 1500. '
                 'far 50000: Boden bis 44 km um die Mitte, von der Ecke aus bis 47,7 km. Hauptdurchgang far 12000: Umland bis 8,1 km + 3,47 km.',
  'dunst': {'vorschlag_uDunst': DUNST, 'aus': 'fern.json dunst.vorschlag_uDunst (das Spiel liest es schon)'},
  'teile': {'station': False, 'fernsehturm': False},
  'dateien': sorted(groesse), 'bytes': groesse, 'mb_gesamt': round(gesamt / 1048576, 2),
  'rechtecke': J['rechtecke'],
  'sonne_der_farbe': {'szene': 'S2A_32TQS_20230811_0_L2A', 'zeit_utc': '2023-08-11T10:18', 'azimut_wahr': 153.99, 'azimut_gitter': 151.79, 'hoehe': 56.59,
                      'hinweis': 'Bilder sind entschattet; die Spielsonne darf frei gewählt werden'},
}
json.dump(W, open(L.FW + 'FERNWERTE.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({'mb_gesamt': W['mb_gesamt'], 'bytes': groesse, 'dreiecke': J['dreiecke'], 'dunst': J['dunst']['beispiele_vom_rifugio'],
                  'gipfel': {k: (v['entfernung_km'], v['hoehe_m'], v['hoehe_soll_m'], v['dunst_vom_rifugio']) for k, v in gipfel.items()}}, ensure_ascii=False))
