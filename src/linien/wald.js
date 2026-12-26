// Ideallinie im Wald (Karte 1, Kiefernhain): den Waldweg entlang in 3,6 m Höhe, am Ende über die Wipfel hinaus.
// Punkte aus der Wegformel der Karte (x = t(z), Boden auf dem Weg ±0,6 m), alle 14 m. Die Kiefern stehen überall mehr als 3 m weg (tools/linie_pruefen.cjs)
export default [
  {
    id: 'waldweg', name: 'Waldweg', beschreibung: 'Zwischen den Kiefern den Weg entlang und zum Schluss steil über die Wipfel.', radius: 3.5, start: { kurs: 347 },
    punkte: [[0, 3.6, 140], [-3.2, 3.6, 126], [-7, 3.7, 112], [-10.8, 3.7, 98], [-13, 3.7, 84], [-12.6, 3.6, 70], [-10, 3.5, 56], [-6.5, 3.5, 42], [-3.3, 3.6, 28], [-0.8, 3.6, 14],
      [1.6, 3.6, 0], [4.5, 3.6, -14], [8.3, 3.5, -28], [12.8, 3.4, -42], [16.9, 3.5, -56], [19.1, 3.7, -70], [18.2, 3.8, -84], [13.7, 3.8, -98], [6.2, 3.7, -112], [-2.7, 3.6, -126],
      [-11, 3.7, -140], [-16.9, 3.8, -154], [-19.2, 3.8, -168], [-18.1, 3.7, -182], [-9.4, 6.9, -212], [-4.9, 12.9, -228], [-1.5, 20, -244], [0.9, 27, -258], [3.2, 32, -270]]
  }
];
