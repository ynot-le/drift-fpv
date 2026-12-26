// Beschreibung der Karte 0 „Cinque Torri“ (Dolomiten): die fünf Felstürme über Cortina d’Ampezzo mit Nuvolau, Averau und Passo Falzarego.
// Koordinaten (docs/VERTRAG-cinque.md, RAHMEN.json): EPSG:32632 (UTM 32N, Gitternord ohne Drehung), x = E − 732600, z = 5154900 − N, y = H − 2100
// (H = Höhe über Meer). Azimut im Spiel = Gitter-Azimut = wahrer Azimut − 2,2°. Torre Grande bei x 1531, z −238, Gipfel y 262.
// Das Eigene der Karte (Felstürme aus dem Fotogrammetrie-Scan, ihre Kollision, landbare Gipfel, Lifte) baut src/karten/cinque_bau.js.
export default {
  id: 'cinque', index: 0, name: 'Cinque Torri', ordner: 'cinque/',
  rechteck: { x0: -2450, x1: 2450, z0: -1950, z1: 2450 },          // fliegbar, Kartenrand (Lagazuoi, Tofane und Col dei Bos bleiben Kulisse)
  raster: { x0: -2560, x1: 2560, z0: -2560, z1: 2560 },             // Gelände 2 m, Bäume, Bodenbild „karte“, Maske
  fein: { x0: 0, x1: 2560, z0: -1024, z1: 1024 },                    // Gelände 1 m (zweiter Block in hoehe.bin) um Türme, Hütten und Averau
  bezugNhn: 2100, bounds: [2450, 2200], center: [0, 250], ceiling: 700,
  // Gelände: Nennfehler je Stufe in m und Grenzen der Stufen in m (Vorgabe Teufelsberg [.1, .25, 1] / [300, 1000]). Im Gebirge sind die Hänge rau:
  // Die feinste Stufe bleibt um die Drohne (Bild = Aufprall), weiter draußen reichen gröbere Netze, ab 2,2 km eine vierte Stufe
  // Netze des Geländes: raues Hochgebirge braucht bei 0,1 m Nennfehler fast jeden Rasterpunkt (gemessen 23.12. am DGM: 12 Mio. Dreiecke in Stufe 0,
  // bis 3,8 Mio. gezeichnet). Mit 0,3 m (Aufprall und Bild bis 120 m), 1 m bis 400 m, 2,5 m bis 1100 m, sonst 6 m: höchstens 0,36 Mio. gezeichnet,
  // Stufe 0 nur in 8 Plätzen um die Kamera (Netzspeicher 2,6 statt 7,7 Mio. Dreiecke). Fehler im Bild ≤ 2 Pixel auf dem iPhone
  gelaende: { stufen: [.3, 1, 2.5, 6], grenzen: [120, 400, 1100], nahNachBedarf: true },
  // Hauptdurchgang bis zum Rand des Umlands (8 km um die Mitte), dahinter die Kulisse bis 45 km im Hintergrund-Durchgang
  // Sichtweiten nach fern/fern.json: Hauptdurchgang 0,2 … 12 km (Umland bis knapp über den 8-km-Kreis), Hintergrund 1,5 … 50 km (Skyline, Kulisse)
  near: .2, far: 12000, hintergrund: { radius: 8000, near: 1500, far: 50000 }, ladetext: 'CINQUE TORRI WIRD GELADEN …',
  teile: { station: false, fernsehturm: false },
  // Felsbild für steile Wände im Gelände und die Nähe der Türme (daten/cinque/felswand.py, Poly Haven „Cliff Side“, CC0): src/berlin.js bodenMaterial, cinque_bau.js
  felswand: 'boden/felswand.jpg',
  // Nahbild des Bodens (daten/cinque/boden_nah.py, Poly Haven „Leafy Grass“, „Rocks Ground 01“, „Aerial Grass Rock“, CC0): Gras, Steine und harte Geröllgrenzen im Tiefflug
  bodennah: 'boden/nahboden.jpg',
  // Baumring hinter dem Rasterrand (daten/cinque/fern_baumring.py): Wald bis 650 m über den Rand fortgesetzt, nach außen ausgedünnt, ohne Aufprall
  baumring: 'fern/baumring.json',
  stile: ['alpin_stein', 'alpin_holz', 'alpin_putz', 'alpin_mauer', 'alpin_stadel', 'alpin_beton', 'alpin_blech', 'alpin_schindel'],
  // Umgebungslicht von unten: heller Kalk, Geröll und Almwiese statt Stadtboden; Dunst klarer Bergluft (Ersatz, falls fern.json keinen Vorschlag hat)
  umgebungBoden: [.33, .33, .29], dunst: [.000025, 2000, 42000],
  // baumbilder 'wald': ferne Bäume aus dem Atlas des Waldsatzes (Lärche, Zirbe, Fichte, Latsche); mit 'baeume' stünden dort Berliner Linden
  baumsatz: 'wald', baumbilder: 'wald', sonne: { azimut: 128, hoehe: 54 },   // Ersatz, falls karte.json fehlt: klarer Sommertag, Ende Juli gegen 11 Uhr
  quellen: 'MASE/PST LiDAR (CC BY 4.0) · Regione del Veneto (IODL 2.0) · TINITALY/INGV (CC BY 4.0) · Copernicus · OpenStreetMap (ODbL) · Scan Cinque Torri: Amerigo Corradetti, Fotos Christian Leone (CC BY 4.0) · Poly Haven (CC0)',
  // Startpunkte: Lage aus OpenStreetMap und Gelände (frei von Hütten, Felsen und Bäumen), Höhe beim Laden aus dem Gelände (+1,5 m).
  // blick = Punkt, auf den die Kamera im Menü schaut (Torre Grande, Gipfel y 261,7)
  starts: [
    { label: 'Rifugio Cinque Torri', x: 1722, y: 44.5, z: -160, kurs: 292, blick: [1530.9, 200, -237.6], detail: 'Auf der Wiese vor dem Rifugio Cinque Torri. Vor dir die Torre Grande, rechts dahinter die Torre Seconda mit ihren drei Spitzen.' },
    { label: 'Rifugio Scoiattoli', x: 1170, y: 153.1, z: -128, kurs: 73, blick: [1530.9, 200, -237.6], detail: 'An der Bergstation des Sessellifts bei den Scoiattoli. Die Türme stehen 350 m vor dir, dahinter das Tal von Cortina und der Sorapiss.' },
    { label: 'Nuvolau', x: 1100, y: 470.5, z: 1300, kurs: 16, blick: [1530.9, 230, -237.6], detail: 'Auf dem Gipfel des Nuvolau neben der Hütte, 2575 m. Unter dir die Cinque Torri, gegenüber die Tofane. Nach Norden fällt die Wand steil ab.' },
    { label: 'Passo Falzarego', x: -1815, y: 5.5, z: -1175, kurs: 106, blick: [1530.9, 230, -237.6], detail: 'Auf dem Passo Falzarego, 2105 m, neben der Talstation der Seilbahn zum Lagazuoi. Die Cinque Torri liegen dreieinhalb Kilometer östlich.' },
    // Am Fuß der Türme (Suche 23.12.: flach, nächster Fels 10,6 m, in 12 von 24 Richtungen Fels bis 60 m)
    { label: 'Zwischen den Türmen', x: 1484, y: 131.4, z: -322, kurs: 159, blick: [1524, 230, -216], detail: 'Mitten zwischen den Türmen: vor dir die Torre Grande, links die Torre Seconda, rechts die Torre Latina. Erst steigen, dann durch die Lücken.' }
  ]
};
