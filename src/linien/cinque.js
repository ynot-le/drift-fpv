// Ideallinien der Karte 0 „Cinque Torri“ (Vorschläge des Kartenstrangs, 24.12.2026). Spielkoordinaten wie src/karten/cinque.js (x = E − 732600, z = 5154900 − N, y = H − 2100).
// Gelegt am Netz der Türme (felsen.glb, Stufe nah) und am Boden ohne Türme, Spline zentripetal Catmull-Rom. Geprüft am 24.12. gegen die Lieferung
// (boden/hoehe.bin, felsen/gebaeude/lifte kollision.json, baeume.json; Bäume mit ganzer Krone bis zur Spitze gerechnet):
//   „Durch die Türme“  Fels ≥ 4,2 m, Boden ≥ 7,3 m, Bäume ≥ 5,3 m, Gebäude und Lifte weiter weg als der Fels
//   „Vom Nuvolau“      Fels ≥ 4,1 m, Boden ≥ 3,7 m, Bäume ≥ 5,7 m (Start und Ziel lagen am Boden, siehe unten)
// Engste Stelle: die Lücke zwischen Torre Grande und Torre Seconda auf y 170 (rund 16 m breit), darum Korridor 3 m.
// Nachgebessert nach tools/linie_pruefen.cjs (Mac mini, 24.12.): Das Werkzeug verlangt auch an Start und Ziel 3 m Abstand und einen freien Startpunkt 2 m vor
// dem Startring; Start und Ziel lagen 1,6–2 m über dem Boden. „Durch die Türme“: Start von 1722 | 46,4 | −160 nach 1730 | 66 | −155, 25 m über der Wiese vor dem
// Rifugio (die Linie stieg dort mit rund 65° fast senkrecht an, aus dem Cockpit war am Start kein Band zu sehen; jetzt 29°, Band bis in die Lücke sichtbar). „Vom Nuvolau“:
// Start y 472,5 → 476, die letzten beiden Punkte je 3 m höher, Lage unverändert. Ergebnis von tools/linie_pruefen.cjs danach (Abstand wie im Spiel, Autopilot fpvS):
//   „Durch die Türme“   827 m, kleinster Abstand 3,9 m (Torre Grande in der Lücke), Autopilot 38,9 s zu Vorgabe 37,2 s (1,046), Treue 100 %, Gold
//   „Vom Nuvolau“       2384 m, kleinster Abstand 3,8 m (Torre Grande in der Lücke), Autopilot 97,5 s zu Vorgabe 92,6 s (1,053), Treue 100 %, Silber
//   „Fünf-Türme-Runde“  1516 m, kleinster Abstand 4,9 m (Torre Quarta), Autopilot 63,0 s zu Vorgabe 61,1 s (1,031), Treue 100 %, Gold
export default [
  {
    id: 'cinque_tuerme', name: 'Durch die Türme',
    beschreibung: 'Vom Rifugio Cinque Torri hinauf in die Lücke zwischen Torre Grande und Torre Seconda, durch den Hof zwischen den Türmen nach Norden, außen an der Torre Quarta vorbei und über die Wiese zurück zur Hütte.',
    punkte: [[1730, 66, -155], [1712, 80, -172], [1660, 120, -215], [1610, 165, -252], [1583, 170, -263], [1545.5, 170, -277.2], [1508, 172, -291], [1489, 175, -309.5], [1500, 172, -340],
      [1520, 165, -372], [1535, 150, -405], [1565, 130, -440], [1620, 110.5, -380], [1640, 134.5, -300], [1700, 96, -218], [1728, 57, -182]],
    radius: 3, start: { kurs: 312 }
  },
  {
    id: 'cinque_nuvolau', name: 'Vom Nuvolau zwischen die Türme',
    beschreibung: 'Vom Gipfel des Nuvolau über die Nordwand hinab, über die Almen westlich an den Türmen vorbei, im Bogen um die Torre Inglese und von Osten durch die Lücke zwischen Torre Grande und Torre Seconda. Landung im Hof zwischen den Türmen.',
    punkte: [[1100, 476, 1300], [1130, 429, 1150], [1200, 313.2, 850], [1280, 199, 480], [1330, 135.5, 150], [1370, 156, -120], [1390, 160.5, -330], [1420, 109.8, -470],
      [1520, 93.9, -480], [1600, 115.1, -400], [1612, 166, -300], [1583, 170, -263], [1545.5, 170, -277.2], [1508, 168, -291], [1492, 146.3, -312], [1484, 136.4, -322]],
    radius: 3, start: { kurs: 11 }
  },
  {
    // Neu (Strang Ideallinie, 24.12.): Runde um und zwischen allen fünf Türmen mit 60–100 s für fpvS. „Durch die Türme“ berührt Latina und Inglese nicht und dauert 38 s.
    // Rifugio → Lücke Grande/Seconda → Hof → nach Norden zwischen Quarta und Seconda hinaus → außen um Seconda → Ostseite → 8–10 m an der Südwand der Torre Grande
    // → Südwestecke → Westseite von Grande, Latina, Quarta und Inglese → über die Wiese hinab nach Norden, Ziel über dem Wald (Kronen bis 25 m, Linie 35 m über dem Boden),
    // die Tofana di Rozes (1342 | 1123 | −3358, fern/fern.json) genau voraus. Gelegt mit Höhentabelle und waagrechten Abstandsschnitten durch felsen/kollision.json.
    id: 'cinque_runde', name: 'Fünf-Türme-Runde',
    beschreibung: 'Vom Rifugio Cinque Torri durch die Lücke zwischen Torre Grande und Torre Seconda, durch den Hof hinaus und einmal um die fünf Türme, zuletzt über die Wiese hinab auf die Tofane zu.',
    punkte: [[1724, 62, -160], [1702, 82, -177], [1665, 110, -208], [1615, 158, -250], [1585, 169, -264], [1545, 171, -278], [1510, 172, -292],
      [1500, 165, -320], [1508, 152, -360], [1525, 135, -405], [1560, 122, -432], [1605, 125, -400], [1620, 138, -330], [1612, 145, -262], [1588, 146, -205],
      [1560, 147, -178], [1500, 150, -173], [1455, 155, -178], [1421, 163, -212], [1416, 164, -290], [1413, 158, -365], [1414, 140, -430], [1418, 112, -495],
      [1420, 75, -560], [1420, 58, -620], [1418, 42, -680], [1416, 30, -735], [1415, 22, -785]],
    radius: 3, start: { kurs: 308 }
  }
];
