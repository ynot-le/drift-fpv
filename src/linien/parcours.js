// Ideallinie im Parcours (Karte 4): durch die Mitten der Tore. Hier bleibt das Torrennen die Wertung, die Linie hilft beim Finden der Bahn
// und zeigt mit dem Tempo-Geist das Vorgabe-Tempo. tore: true = die Punkte folgen beim Laden den Toren des Rennens (src/game.js M8), damit
// die Linie zu einem umgebauten Parcours passt. Die Punkte unten sind der Stand vom 23.12.2026 und gelten nur, wenn es keine Tore gibt.
export default [
  {
    id: 'tormitten', name: 'Tormitten', beschreibung: 'Durch die Mitte jedes Tors, im Tempo der Vorgabe.', radius: 4, start: { kurs: 0 }, tore: true,
    punkte: [[0, 5, 148], [0, 5, 96], [0, 11, 50], [0, 6, 2], [0, 4, -32], [18, 5, -72], [-12, 7, -122], [12, 9, -165], [60, 12, -183], [108, 12, -166], [126, 8, -124], [126, 5, -80],
      [152, 6, -46], [194, 10, -36], [218, 19, 2], [218, 6, 55], [218, 4, 94], [218, 11, 142], [195, 17, 183], [151, 20, 195], [58, 20, 195], [7, 11, 218], [-22, 5, 255]]
  }
];
