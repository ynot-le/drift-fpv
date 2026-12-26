// Beschreibung der Karte 2 „Teufelsberg“: Abhörstation, Trümmerberg, Drachenberg und Teufelssee aus amtlichen Daten.
// Koordinaten: x = E − 380600, z = 5817750 − N, y = NHN − 30,6 (Teufelssee bei 0), Gitternord ohne Drehung (docs/VERTRAG-teufelsberg.md).
// Das Eigene der Karte (Radome, Kugelschalen, Turm, See, Fernsicht) baut stationBauen() in src/berlin.js aus den Dateien unter assets/teufelsberg/.
export default {
  id: 'teufelsberg', index: 2, name: 'Teufelsberg', ordner: 'teufelsberg/',
  rechteck: { x0: -900, x1: 900, z0: -950, z1: 950 },              // fliegbar, Kartenrand
  raster: { x0: -1024, x1: 1024, z0: -1024, z1: 1024 },             // Gelände, Bäume, Luftbild „karte“, Maske
  bezugNhn: 30.6, bounds: [900, 950], center: [0, 0], ceiling: 300,
  near: .2, far: 7500, hintergrund: { radius: 6000, near: 4000, far: 30000 }, ladetext: 'TEUFELSBERG WIRD GELADEN …',
  // Stationsstile aus assets/teufelsberg/fassaden/, dazu die Berliner Stile, die gebaeude.glb für Siedlung und Ökowerk nutzt (wie karte.json „stile“)
  stile: ['station_beton', 'station_blech', 'station_putz', 'station_skelett', 'station_wandbild', 'band', 'raster', 'rathaus'],
  // baumbilder: Atlas der fernen Bäume ('baeume' = Berlins Bilder, 'wald' = Waldsatz); ?atlas= schaltet um
  umgebungBoden: [.27, .30, .22], baumsatz: 'wald', baumbilder: 'baeume', sonne: { azimut: 144.5, hoehe: 47.5 },   // Ersatz, falls karte.json fehlt: gemessen an den Schatten im Luftbild 11.08.2025
  quellen: 'Geoportal Berlin (dl-de/zero-2-0) · OpenStreetMap (ODbL) · Poly Haven (CC0)',
  // Startpunkte: Lage aus Luftbild und Laser-DOM (frei von Wänden und Bäumen), Höhe beim Laden aus dem Gelände (+1,5 m).
  // blick = Punkt, auf den die Kamera im Menü schaut. Innen-Startpunkte ergänzt station.json
  starts: [
    { label: 'Plateau', x: -22.5, y: 83.41, z: -166.5, kurs: 208, blick: [-38.7, 105, -135.5], detail: 'Auf dem Plateau vor dem Hauptbau. Vor dir der Radomturm mit der obersten Kuppel, rechts und links die Dachkuppeln.' },
    { label: 'Hauptdach', x: -35.5, z: -121.5, kurs: 347, blick: [-38.7, 125, -135.5], dach: 101.05, detail: 'Auf dem Flachdach des Hauptbaus zwischen den beiden Dachkuppeln. Der Turm mit der obersten Kuppel steht direkt vor dir.' },
    { label: 'Oberste Kuppel', x: -38.7, y: 129, z: -135.5, kurs: 200, innen: true, blick: [-38.7, 134, -127], detail: 'In der obersten Kuppel. Durch die zerrissene Hülle hinaus oder unten durchs Treppenhaus hinab.' },
    { label: 'Drachenberg', x: 494, y: 67.98, z: -611, kurs: 228, blick: [-38.7, 110, -135.5], detail: 'Am Aussichtspunkt auf dem Drachenberg. Über den Sattel hinüber zur Station.' },
    { label: 'Teufelssee', x: -463.5, y: .76, z: 667.5, kurs: 312, blick: [-528, 2, 610], detail: 'Am Ostufer des Teufelssees. Flach über das Wasser und dann den Hang hinauf zur Station.' }
  ]
};
