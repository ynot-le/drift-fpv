// Beschreibung der Karte 6 „Paria Canyon“ (Probe vom 26.12.2026, Utah/Arizona): die letzten 2 km des Buckskin-Slots, der Mündungskessel und die Paria
// 0,5 km flussauf bis 2,5 km flussab. Koordinaten (docs/VERTRAG-paria.md, daten/paria/umrechnung.py, RAHMEN.json): EPSG:6341 (NAD83(2011) / UTM 12N),
// Gitternord ohne Drehung, x = E − 423000, z = 4095400 − N, y = H − 1248 (H über NAVD88). Azimut im Spiel = Gitter-Azimut = wahrer Azimut + 0,52°
// (Meridiankonvergenz −0,52°). Mündung bei x −51, z 4, Sohle y 0,4.
// Nur Gelände, Luftbild und Felsbild: Gebäude, Bäume, Wasser und Fernsicht fehlen absichtlich (7 erwartete Platzhalter, test/paria.cjs), den Rand verdeckt der Dunst.
// Der Buckskin-Slot ist im Gelände ausgeräumt und verbreitert (daten/paria/gelaende_slot.py): 2,5-fach, wo er auf Sohle + 5 m höchstens 8 m breit ist (in den
// Brücken des Höhenmodells gegen eine angenommene echte Breite von 3,5 … 8 m, also mindestens 8,75 m), breitere Stücke auf höchstens 20 m. Die Paria ist so
// breit wie gemessen. Kein eigenes Bauteil (paria_bau.js).
export default {
  id: 'paria', index: 6, name: 'Paria Canyon', ordner: 'paria/',
  rechteck: { x0: -2900, x1: 2900, z0: -2900, z1: 2900 },          // fliegbar, Kartenrand 172 m innerhalb des groben Blocks
  raster: { x0: -3072, x1: 3072, z0: -3072, z1: 3072 },             // Gelände 2 m, Bodenbild „karte“, Maske
  fein: { x0: -1024, x1: 1024, z0: -2048, z1: 2048 },                // Gelände 1 m (zweiter Block in hoehe.bin), Bodenbild „fein“: Slot, Kessel und Paria-Kehren
  // Decke: höchster Punkt im Kartengebiet (y 470) + 150 m, aufgerundet (RAHMEN.json); karte.json „decke“ geht vor
  bezugNhn: 1248, bounds: [2900, 2900], center: [0, 0], ceiling: 630,
  // Netze des Geländes wie Cinque Torri (0,3 m Nennfehler bis 120 m, 1 m bis 400 m, 2,5 m bis 1100 m, sonst 6 m; feinste Stufe nur in 8 Plätzen um die Kamera).
  // Gemessen am fertigen Gelände (daten/paria/gelaende_netze.cjs, 960 Blicke über dem feinen Block und im Slot): höchstens 0,44 Mio. Dreiecke im Sichtfeld 84°
  // (0,58 Mio. ohne Sichtkegel), Netzspeicher 74,6 MB; im Spiel test/paria.cjs budget_raster. Spielraum falls nötig: [.3, 1.2, 3, 6] / [100, 350, 1000] (0,36 Mio.)
  gelaende: { stufen: [.3, 1, 2.5, 6], grenzen: [120, 400, 1100], nahNachBedarf: true },
  // Keine Kulisse: Hauptdurchgang bis hinter den Ersatzring (6 km), im Hintergrund nur der Himmel
  near: .2, far: 7500, hintergrund: { radius: 6000, near: 4000, far: 30000 }, ladetext: 'PARIA CANYON WIRD GELADEN …',
  // Station und Fernsehturm gibt es nur am Teufelsberg
  teile: { station: false, fernsehturm: false },
  // Felsbild für steile Wände und den Boden aus der Nähe (daten/paria/felswand.py: Poly Haven „Cliff Side“ und „Gravelly Sand“, CC0): src/berlin.js bodenMaterial.
  // wandfarbe: Wände nehmen die Farbe des gemittelten Bodenbilds ganz (satt 1 statt 0,5) und mischen zu einem Viertel rotbraunen Navajo-Sandstein bei (linear, statt Grau wie in Cinque Torri)
  felswand: 'boden/felswand.jpg', wandfarbe: { satt: 1, ton: [.42, .22, .13] },
  // bodenFarbig: das Bodenbild behält seine Farben. Sonst entsättigt bodenMaterial alles Nichtgrüne um 30–85 % (in Berlin Reste von Autos und Schirmen), und Waschsand
  // sRGB 196/158/118 würde grau-beige (etwa 170/162/154), Sandstein 182/104/68 graurosa (etwa 136/121/115). Gilt auch für den Ersatzring hinter dem Rasterrand
  bodenFarbig: true,
  // Umgebungslicht von unten: roter Sandstein und Waschsand werfen warmes Licht in die Schatten der Schlucht (nahe am Mittel des Bodenbilds, linear .47/.27/.12)
  umgebungBoden: [.42, .26, .14],
  // Ohne Gebäude: keine Fassadenstile laden (ohne die Liste lüde fassadenLaden alle Berliner Stile)
  stile: [],
  // Ersatzring hinter dem Rasterrand in Sandfarbe statt Olivgrün; trockener Dunst, der den Rand des Rasters (3 km um die Mündung) und das Ende des Rings verschluckt
  umlandFarbe: [150, 112, 84], dunst: [.0003, 900, 8000],
  // Ersatz, falls weder karte.json noch boden.json eine Sonne nennen (Gitter-Azimut), gleich der Sonne dort: Arizona-Bildflug 15.07.2023 11:46 MST (wahr 143,2°, Höhe 71,4°;
  // boden_sonne.py schätzt aus dem Luftbild, gelaende_hoehe.py rechnet nach NOAA nach). Sie steht fast in der Richtung der Slot-Achse und lässt Licht bis auf die Sohle.
  // Der Utah-Bildflug (05.09.2021 09:34 MST, 117,6° / 40,5°) ließe den Slot dunkel
  sonne: { azimut: 143.7, hoehe: 71.4 },
  quellen: 'USGS 3DEP (Lidar Utah 2019, Arizona 2022, gemeinfrei) · USDA NAIP (Arizona 2023, Utah 2021, gemeinfrei) · OpenStreetMap (ODbL) · Poly Haven (CC0)',
  // Startpunkte aus RAHMEN.json: Lage auf den Mittellinien (OpenStreetMap, auf die Sohle gelegt), Höhe beim Laden aus dem Gelände (+1,5 m, Rand +15 m darüber).
  // Der erste Eintrag ist der Start beim Kartenwechsel; D3[6] in src/game.js nennt denselben Ort. blick = Punkt, auf den die Kamera im Menü schaut
  starts: [
    { label: 'Mündungskessel', x: -36.8, y: 0.41, z: 16.4, kurs: 120.4, blick: [14.9, 3.2, 46.7], detail: 'Im Mündungskessel, wo der Buckskin Gulch in die Paria mündet. Vor dir fließt die Paria in die erste Kehre, hinter dir liegt der Ausgang des Slots.' },
    // Mitten im Slot auf der Achse des ausgeräumten Slots (slot.json s −1449, natürlicher Grund zwischen zwei Brücken des Höhenmodells; Mittellinie in RAHMEN.json s −1488):
    // Wand in 16 Richtungen ≥ 3,5 m, voraus 49 m frei (daten/paria/starts_pruefen.cjs; vorher x −578, z −959,7: 2,9 m). Kurs zur Achse 25 m flussab, blick 30 m flussab
    { label: 'Buckskin-Slot', x: -576.1, y: 7.12, z: -958.9, kurs: 118.7, blick: [-550.7, 10.1, -943.7], detail: 'Im Buckskin Gulch, anderthalb Kilometer vor der Mündung. Vor dir windet sich der Slot zur Paria, für den Flug etwa zweieinhalbmal so breit wie in echt.' },
    // 102 m über der Sohle, 86 m von der Mündung; erst 10–30 m über dem Rand sieht man in den Kessel (RAHMEN.json „sicht“). Menübild 30° nach unten über die Mündung
    // hinweg auf den Ausgang des Slots und den Rand gegenüber (vorher steil, 53°, auf die Mündung: nur Wände)
    { label: 'Rand über dem Kessel', x: 29, y: 102.23, z: 35.7, kurs: 293.1, hoeher: 15, blick: [-90, 44, -15], detail: 'Über dem Ostrand des Mündungskessels, gut 100 m über der Sohle. Vor dir mündet der Buckskin Gulch in die Paria, rechts kommt sie aus dem Norden.' }
  ]
};
