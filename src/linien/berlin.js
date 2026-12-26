// Ideallinien in Berlin (Karte 3). Koordinaten wie docs/VERTRAG.md (x Ost, z Süd, Straße y = 0, Spree-Wasser −3,2 m).
// Fernsehturm x −175,45, z 131,35 (Schaft bis 199 m, Kugel 199–229 m, Pavillon am Fuß bis 30 m). Geprüft mit tools/linie_pruefen.cjs (überall ≥ 3 m frei).
export default [
  {
    id: 'spree', name: 'Spree-Linie', beschreibung: 'Vom Alexanderplatz über den Bahnhof, dicht am Fernsehturm vorbei, über das Forum hinab auf die Spree, an Dom und Museumsinsel entlang und unter der Stadtbahn hindurch.',
    radius: 4, start: { kurs: 245 },
    punkte: [[100, 32, 30], [40, 40, 58], [-50, 40, 92], [-125, 40, 128], [-160, 40, 152], [-192, 38, 158], [-260, 34, 200], [-350, 30, 255], [-450, 28, 310], [-540, 26, 352], [-595, 22, 372],
      [-628, 16, 386], [-654, 8, 366], [-670, 6, 330], [-692, 6, 285], [-715, 6, 238], [-745, 6, 190], [-778, 6, 150], [-805, 6, 112], [-840, 5, 84], [-885, 4, 66], [-935, 3.5, 46], [-975, 3, 30],
      [-1010, 1.5, 17], [-1045, 1.5, 4], [-1085, 3, -10]]
  },
  {
    id: 'turmsturz', name: 'Fernsehturm-Dive', beschreibung: 'Über der Kugel starten, in einer Spirale um den Schaft hinabstürzen, über dem Pavillon abfangen und über das Forum bis an die Spree.',
    radius: 4, start: { kurs: 116 },
    punkte: [[-175.4, 252, 89.3], [-147.2, 240, 103.1], [-137.4, 222, 131.3], [-150, 200, 156.8], [-175.4, 176, 165.3], [-198.1, 150, 154], [-206.4, 124, 131.3], [-196.7, 98, 110.1],
      [-175.4, 74, 101.3], [-154.2, 54, 110.1], [-143.4, 44, 131.3], [-150, 40, 156.8], [-215, 37, 200], [-280, 33, 238], [-360, 30, 280], [-450, 28, 322], [-540, 26, 355], [-595, 22, 374],
      [-628, 16, 389], [-640, 8, 400]]
  }
];
