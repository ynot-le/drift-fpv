# Fernsicht Teufelsberg, Schritt 7: fern.json (Lage Fernsehturm, Bildrechtecke, Dunstvorschlag, Quellen, Zahlen).
# Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I fern_json.py
import os, json, pickle, math
W = os.path.expanduser('~/drift/teufelsberg/fern/'); os.chdir(W)
E0, N0, BEZUG = 380600.0, 5817750.0, 30.6; KR = 0.87 / (2 * 6371000.0)
A = pickle.load(open('zwischen/lod2.pkl', 'rb'))
ft = [t for t in A if t['fernsehturm']]; fuss = min(t['boden'] for t in ft) if ft else 34.0
x, z = 392081.1 - E0, N0 - 5820156.2; kr = (x * x + z * z) * KR
nah = json.load(open('zwischen/nah_stat.json')); um = json.load(open('zwischen/umland_stat.json')); sk = json.load(open('zwischen/skyline_stat.json'))
groesse = {f: os.path.getsize('aus/' + f) for f in ('umland.glb', 'umland.bin', 'weit.bin', 'nah.glb', 'skyline.glb')}
J = {
  'fernsehturm': {'x': round(x, 2), 'y': round(fuss - BEZUG - kr, 2), 'z': round(z, 2), 'fuss_nhn': round(fuss, 2),
                  'y_ohne_kruemmung': round(fuss - BEZUG, 2), 'kruemmung_m': round(kr, 2),
                  'hinweis': 'Mit fernsehturm() aus src/berlin.js bauen (368 m über dem Fuß), Fuß bei (x, y, z). y enthält die Erdkrümmung wie alle fern-Dateien. Im Hintergrund-Durchgang zeichnen.'},
  'kreis': {'mitte': [0, 0], 'radius': 6000, 'innen': 'umland.glb, nah.glb (Hauptdurchgang, near 0,2, far 7500)',
            'aussen': 'skyline.glb und Fernsehturm (Hintergrund-Durchgang, near 4000, far 30000, danach Tiefe löschen)'},
  'rechtecke': {'umland': {'datei': 'umland.bin', 'x0': -4096, 'x1': 4096, 'z0': -4096, 'z1': 4096, 'meter_je_bildpunkt': 2},
                'weit': {'datei': 'weit.bin', 'x0': -20480, 'x1': 20480, 'z0': -20480, 'z1': 20480, 'meter_je_bildpunkt': 20}},
  'uv': 'Luftbilder: u = (x - x0) / (x1 - x0), v = (z - z0) / (z1 - z0) aus der Weltlage, erste Bildzeile = z0 (Norden), Textur ohne flipY (bodenMaterial im Spiel). umland.glb trägt seit Fassung 2 kein TEXCOORD_0 mehr (war = x, z, doppelt); skyline boden_fern behält es. Rechteck je Node: extras.boden ("umland" | "weit").',
  'fenster': {'datei': 'nah.glb (eingebettetes PNG 256 x 256, baseColorTexture des Materials "nah", Wiederholung u/v, Mipmaps)', 'kachel_m': [7.2, 6.4],
              'uv': 'TEXCOORD_0 der Wände: u = Lage entlang der Wand / 7,2 m, v = Höhe über dem Gebäudefuß / 6,4 m (2 Fensterachsen x 2 Geschosse je Kachel); Dächer, Wahrzeichen und Waldkanten: (0,02 / 0,02) = weißes Feld',
              'farbe': 'Bild x COLOR_0 (glTF-Standard, Wand- bzw. Dachfarbe linear)', 'spiel': 'gebaeudeAnziehen nimmt nah.glb als Objekt: map aus dem GLB, keine Änderung im Spielcode nötig'},
  'umland_aufbau': {'boden': 'DGM1 (am Rasterrand gleich hoehe.bin)', 'kronenteppich': 'Waldmaske DOM1 - DGM1 > 8 m außerhalb des Baumrings (Chebyshev > 1400 m, ring.json der Rolle Wald), Kronenhöhe 14-28 m, oben eben',
                    'waldkante': 'senkrechte Kanten des Teppichs als nah.glb waldkante_<sektor> (Farbe je Ecke)', 'haeuser': 'nah.glb stadt_<sektor>: Stadtblöcke und Siedlungshäuser auf dem DGM'},
  'farbe': 'COLOR_0 (nah.glb, skyline.glb) = Albedo, linear (glTF), Dächer aus dem Luftbild, Wände aus einer Palette. Normalen Int8 (KHR_mesh_quantization).',
  'erdkruemmung': {'formel': 'y = NHN - 30,6 - (x^2 + z^2) * k', 'k': KR, 'refraktion': 0.13, 'erdradius_m': 6371000,
                   'beispiel_m': {'1 km': round(1e6 * KR, 3), '6 km': round(36e6 * KR, 2), '11,7 km (Fernsehturm)': round(kr, 2), '20 km': round(4e8 * KR, 2)}},
  'dunst': {'vorschlag_uDunst': [0.000058, 420, 52000], 'alternative_berlinluft': [0.000105, 420, 30000],
            'hinweis': 'Der Kern setzt in gelaendeKarteBauen schon uDunst = (0,000058; 420; 52000): vom Radomturm (y 142) aus liegt der Fernsehturm '
                       'bei etwa 36 % Dunst, der Boden in 20 km bei etwa 64 %. Das passt zu den fern-Dateien und wird hier empfohlen. Mit Berlins Dichte '
                       '(0,000105) und z = 30 km wären es etwa 56 % bzw. 86 % (dunstiger Sommertag). Berlins z = 2600 nicht übernehmen: dann verschwindet alles hinter ~4 km.'},
  'wahrzeichen': {'funkturm': nah['funkturm'], 'grunewaldturm': nah['grunewaldturm'],
                  'olympiastadion': {'x': round(380538 - E0, 1), 'z': round(N0 - 5819708, 1)}},
  'dreiecke': {'umland': um['dreiecke'], 'nah': sum(nah['dreiecke'].values()), 'skyline_gebaeude': sk['gebaeude'], 'skyline_boden': sk['boden']},
  'meshes': {'umland': sorted(um['meshes']), 'nah': sorted(nah['dreiecke']), 'skyline': sorted(sk['meshes'])},
  'bytes': groesse,
  'quellen': ['Geoportal Berlin: DOM1 und DGM1 (Laser 11/12 2025, je 42 Kacheln à 2 km), LoD2 (Stand 03/2026), TrueDOP Sommer 2025 (WMS truedop_2025_sommer) – Datenlizenz Deutschland Zero 2.0 (dl-de/zero-2-0)',
              'OpenStreetMap (ODbL 1.0): Grundriss, Höhe (55 m) und Plattformhöhe (36 m) des Grunewaldturms (Weg 23722446)',
              'RTIN-Verfahren nach mapbox/martini (ISC-Lizenz, (c) 2019 Mapbox), in C nachgebaut (tools/fern/rtin.c)'],
  'nicht_echt': ['Funkturm: eigenes Modell nach Maßen (147 m, Restaurant 51,5–58,5 m, Plattform 124 m, Antenne), Gitterstäbe vereinfacht',
                 'Grunewaldturm: Turm nach OSM-Angaben nachgebaut (LoD2 enthält nur 17–19 m hohe Teile), Form vereinfacht',
                 'Luftbild außerhalb Berlins (weit.bin, 58 % der Fläche): kein Bild, Farbe aus der Umgebung aufgefüllt; weit.bin nur 20 m je Bildpunkt',
                 'Umland: Wald jenseits des Baumrings als ebener Kronenteppich mit senkrechter Kante (Kronenhöhe je Gegend gemittelt, Wege unter ~20 m und Lichtungen unter 1 ha geschlossen), keine Einzelbäume',
                 'Häuser im Umland: Klötze aus Grundriss und Traufhöhe, Walmdach als Pyramide, Wandfarbe (Putz oder Klinker) je Haus zufällig, Fenster als ein wiederholtes Bild; Skyline: Grundriss und Traufhöhe, Innenhöfe geschlossen, Wandfarben aus einer Palette']
}
json.dump(J, open('aus/fern.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(J['fernsehturm'], ensure_ascii=False), groesse, sum(groesse.values()) / 1e6, 'MB')
