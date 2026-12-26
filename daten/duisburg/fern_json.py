# Fernsicht Duisburg-Nord, Schritt 7: fern.json (Bildrechtecke, Kreis, Dunstvorschlag, Quellen, Zahlen), kein Fernsehturm.
# Mac mini: cd ~/drift/roh/duisburg/umland/fern && ~/drift/venv/bin/python -I <arbeitsbaum>/daten/duisburg/fern_json.py
import os, json
W = os.path.expanduser('~/drift/roh/duisburg/umland/fern/'); os.chdir(W)
KR = 0.87 / (2 * 6371000.0)
nah = json.load(open('zwischen/nah_stat.json')); um = json.load(open('zwischen/umland_stat.json')); sk = json.load(open('zwischen/skyline_stat.json'))
groesse = {f: os.path.getsize('aus/' + f) for f in ('umland.glb', 'umland.bin', 'weit.bin', 'nah.glb', 'skyline.glb')}
J = {
  'kreis': {'mitte': [0, 0], 'radius': 6000, 'innen': 'umland.glb, nah.glb (Hauptdurchgang, near 0,2, far 7500)',
            'aussen': 'skyline.glb (Hintergrund-Durchgang, near 4000, far 30000, danach Tiefe loeschen)'},
  'rechtecke': {'umland': {'datei': 'umland.bin', 'x0': -3072, 'x1': 3072, 'z0': -3072, 'z1': 3072, 'meter_je_bildpunkt': 2},
                'weit': {'datei': 'weit.bin', 'x0': -20480, 'x1': 20480, 'z0': -20480, 'z1': 20480, 'meter_je_bildpunkt': 20}},
  'uv': 'Luftbilder: u = (x - x0) / (x1 - x0), v = (z - z0) / (z1 - z0) aus der Weltlage, erste Bildzeile = z0 (Norden), Textur ohne flipY (bodenMaterial im Spiel). '
        'umland.glb ohne TEXCOORD_0; skyline boden_fern traegt es (= x, z). Rechteck je Node: extras.boden ("umland" | "weit").',
  'fenster': {'datei': 'nah.glb (eingebettetes PNG 256 x 256, baseColorTexture des Materials "nah", Wiederholung u/v, Mipmaps)', 'kachel_m': [7.2, 6.4],
              'uv': 'TEXCOORD_0 der Waende: u = Lage entlang der Wand / 7,2 m, v = Hoehe ueber dem Gebaeudefuss / 6,4 m; Daecher, Industrie, Bruecken, Masten und Waldkanten: (0,02 / 0,02) = weisses Feld',
              'farbe': 'Bild x COLOR_0 (glTF-Standard, linear)'},
  'umland_aufbau': {'boden': 'DGM1 NRW 2025 (am Rasterrand gleich hoehe.bin)', 'kronenteppich': 'Waldmaske DOM1 - DGM1 > 8 m ausserhalb des Baumrings (Chebyshev > 1400 m), Kronenhoehe 14-28 m, oben eben',
                    'waldkante': 'nah.glb waldkante_<sektor> (Farbe je Ecke)', 'haeuser': 'nah.glb stadt_<sektor> (Bloecke, Haeuser, Hallen), hoch_<sektor> (LoD2 ueber 35 m), bruecken_<sektor>, masten_<sektor>'},
  'farbe': 'COLOR_0 (nah.glb, skyline.glb) = Albedo linear (glTF); Daecher aus dem Luftbild, Waende aus Paletten (Putz, Klinker, Blech/Beton). Normalen Int8 (KHR_mesh_quantization).',
  'erdkruemmung': {'formel': 'y = NHN - 26,8 - (x^2 + z^2) * k', 'k': KR, 'refraktion': 0.13, 'erdradius_m': 6371000,
                   'beispiel_m': {'1 km': round(1e6 * KR, 3), '6 km': round(36e6 * KR, 2), '20 km': round(4e8 * KR, 2)}},
  'dunst': {'vorschlag_uDunst': [0.000058, 420, 52000],
            'hinweis': 'Wie Teufelsberg (0,000058; 420; 52000). Ruhrgebiet: bei Bedarf dichter (0,00008), die Bloecke in 13-20 km tragen dann kaum noch.'},
  'fernsehturm': None,
  'wahrzeichen': 'aus LoD2 (Bauten ueber 35 m bis 6 km in nah.glb hoch_*, ueber 40 m bis 20 km in skyline.glb): Hochoefen und Kraftwerke Schwelgern/Bruckhausen/Hamborn, '
                 'Kamine (bis 250 m), Gasometer Oberhausen, Kuehlturm Walsum, Huettenwerk Huckingen, Stadtwerketurm; Windraeder und Freileitungsmasten nachgebaut',
  'dreiecke': {'umland': um['dreiecke'], 'nah': sum(nah['dreiecke'].values()), 'skyline_gebaeude': sk['gebaeude'], 'skyline_boden': sk['boden']},
  'meshes': {'umland': sorted(um['meshes']), 'nah': sorted(nah['dreiecke']), 'skyline': sorted(sk['meshes'])},
  'bytes': groesse,
  'quellen': ['Geobasis NRW: DGM1 und DOM1 (Stand 2025), LoD2 (Stand 2026), DOP (WMS wms_nw_dop, Ebene nw_dop_rgb) - Datenlizenz Deutschland Zero 2.0 (dl-de/zero-2-0)',
              'OpenStreetMap-Mitwirkende (ODbL 1.0): lange Bruecken jenseits 6 km (Lage, Breite nach Strassenart)',
              'RTIN-Verfahren nach mapbox/martini (ISC-Lizenz, (c) 2019 Mapbox), in C nachgebaut (tools/fern/rtin.c)'],
  'nicht_echt': ['Umland: Wald jenseits des Baumrings als ebener Kronenteppich mit senkrechter Kante, keine Einzelbaeume',
                 'Haeuser im Umland: Kloetze aus Grundriss und Traufhoehe, Walmdach als Pyramide, Wandfarbe (Putz, Klinker, Blech) je Haus zufaellig, Fenster als ein wiederholtes Bild; '
                 'Bloecke und Skyline: Grundriss und Traufhoehe, Innenhoefe geschlossen, Wandfarben aus einer Palette',
                 'Freileitungsmasten: vier Eckstiele und drei Traversen nach LoD2-Lage und -Hoehe, ohne Leitungen; Windraeder: Turm, Gondel, drei Blaetter, Ausrichtung (Suedwest) und Blattstellung erfunden',
                 'Bruecken jenseits 6 km: Fahrbahn als Balken auf Uferhoehe + 2 m, ohne Boegen und Pylone',
                 'Luftbild weit (20 m): Bildfluege verschiedener Jahre, Farbspruenge an Blockgrenzen nicht ausgeglichen']
}
json.dump(J, open('aus/fern.json', 'w'), ensure_ascii=False, indent=1)
print(groesse, round(sum(groesse.values()) / 1e6, 2), 'MB')
