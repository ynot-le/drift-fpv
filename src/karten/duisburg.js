// Beschreibung der Karte 5 „Duisburg-Nord“: Landschaftspark auf dem alten Thyssen-Hüttenwerk Meiderich (1902–1985) aus amtlichen Daten (Geobasis NRW) und OpenStreetMap.
// Koordinaten: x = E − 345860, z = 5705560 − N, y = NHN − 26,8 (Gelände am Hochofen 5 bei 0), EPSG:25832, Gitternord ohne Drehung (docs/VERTRAG-duisburg.md,
// Rahmen ~/drift/roh/duisburg/RAHMEN.json). Spiel-Azimut = Gitter-Azimut = geografischer Azimut + 1,737°.
// Das Eigene der Karte (Hochöfen, Winderhitzer, Rohrbrücken, Kamine, Gasometer, Bunker) baut src/karten/duisburg_bau.js aus den Dateien unter assets/duisburg/anlagen/.
export default {
  id: 'duisburg', index: 5, name: 'Duisburg-Nord', ordner: 'duisburg/',
  rechteck: { x0: -1000, x1: 1000, z0: -1000, z1: 1000 },           // fliegbar, Kartenrand (der ganze Park)
  raster: { x0: -1024, x1: 1024, z0: -1024, z1: 1024 },             // Gelände, Bäume, Luftbild „karte“, Maske
  bezugNhn: 26.8, bounds: [1000, 1000], center: [0, 0], ceiling: 233,   // Decke: höchster Kamin (y 82,8) + 150 m, Endwert aus karte.json „decke“
  near: .2, far: 7500, hintergrund: { radius: 6000, near: 4000, far: 30000 }, ladetext: 'DUISBURG-NORD WIRD GELADEN …',
  // Station und Fernsehturm gibt es nur am Teufelsberg
  teile: { station: false, fernsehturm: false },
  // Stile für LoD2-Gebäude, falls karte.json keine nennt (gleiche Liste wie dort): Altbau und Putz in Meiderich, Bandfassaden, große Hallen, Klinker und Kirchen
  stile: ['altbau', 'band', 'raster', 'rathaus'],
  // baumbilder wie am Teufelsberg Berlins Atlas (Birke, Robinie, Pappel des Wildwuchses fern als Ahorn und Linde)
  umgebungBoden: [.30, .30, .26], baumsatz: 'wald', baumbilder: 'baeume',
  sonne: { azimut: 127.8, hoehe: 47 },   // Ersatz, falls karte.json fehlt: Sonne wie im Luftbild (Bildflug 14.05.2024, 11:07 MESZ, Schatten nach Nordwesten), Gitter-Azimut
  quellen: 'Geobasis NRW (dl-de/zero-2-0) · OpenStreetMap (ODbL) · Poly Haven (CC0)',
  // Startpunkte: Lage aus OSM (Plätze) und RAHMEN.json, Höhe beim Laden aus dem Gelände (+1,5 m) bzw. von der landbaren Fläche darunter (dach).
  // blick = Punkt, auf den die Kamera im Menü schaut. Die Gichtbühne setzen duisburg_helden.js (gemessene Aussichtsplattform) bzw. duisburg_bau.js auf die landbare Fläche.
  // Der erste Eintrag ist der Start beim Kartenwechsel: die Gichtbühne von Hochofen 5 mit dem Blick über den Park (Hauptsitzung 24.12.); D3[5] in src/game.js nennt denselben Ort
  starts: [
    { label: 'Hochofen 5', x: -6.6, z: -12, kurs: 69, dach: 59, blick: [181.4, 10, -85.1], gicht: true, detail: 'Oben auf der Gichtbühne von Hochofen 5. Unter dir Winderhitzer, Gasleitungen und Gießhallen, vor dir der Gasometer.' },
    { label: 'Cowperplatz', x: 52, z: -58, kurs: 223, blick: [-0.1, 32, -2.8], detail: 'Auf dem Cowperplatz zwischen Hochofen 5 und den Winderhitzern. Zwischen den Kesseln hindurch und unter den Gasleitungen entlang.' },
    { label: 'Gasometer', x: 232, z: -40, kurs: 312, blick: [181.4, 12, -85.1], detail: 'Vor dem Gasometer, heute ein Tauchbecken. Einmal um den Stahlmantel und hinüber zu den Hochöfen.',
      platz: 'gasometer', platzKurs: 245, platzBlick: [-0.1, 40, -2.8], platzDetail: 'Oben auf dem Dach des Gasometers, darunter heute ein Tauchbecken. Vor dir der Kamin und die Hochöfen.' },
    { label: 'Piazza Metallica', x: 140, z: -178, kurs: 237, blick: [71.8, 30, -132.8], detail: 'Auf den gusseisernen Platten der Piazza Metallica. Vor dir Gießhalle und Hochofen 2, rechts die Gebläsehalle.' },
    // Auf der Mauerkrone steht 4,6 m voraus ein Teil des Bunkers (Prisma „Möllerbunker“): Start 3 m höher (platzHoeher), dann ist die Bahn zu Hochofen 2 frei
    { label: 'Möllerbunker', x: -30, z: -250, kurs: 126, blick: [40, 12, -200], detail: 'Am Möllerbunker mit seinen Bunkertaschen, heute Klettergarten. Durch die Taschen und hinauf zu den Hochöfen.',
      platz: 'moellerbunker', platzKurs: 176, platzHoeher: 3, platzBlick: [71.8, 35, -132.8], platzDetail: 'Über der Mauerkrone des Möllerbunkers, unter dir die Bunkertaschen des Klettergartens. Vor dir Hochofen 2.' }
  ]
};
