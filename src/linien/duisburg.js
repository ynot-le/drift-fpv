// Ideallinien Duisburg-Nord (Kartenplatz 5), Format src/linie.js: Stützpunkte [x, y, z] einer zentripetalen Catmull-Rom-Kurve in Spielkoordinaten
// (x = E − 345860, z = 5705560 − N, y = NHN − 26,8, Gelände am Hochofen 5 bei 0), erster Punkt = Startring, letzter = Zielring, Korridor radius in Metern.
//
// Hochofenrunde (Nachtbau 24.12.2026): gelegt im Raster der Hütte, das um 30,5° gedreht ist (a längs der Cowper-Reihen nach OSO, p quer dazu nach NNO;
// Ursprung westlicher Winderhitzer der südlichen Reihe von Hochofen 1/2: x = 74,7 + 0,862 a + 0,507 p, z = −94,66 + 0,507 a − 0,862 p).
// Lagen und Höhen aus den Heldenbauten (assets/duisburg/helden/helden.json „messung“): Aussichtsplattform Hochofen 5 y 56,40, Kuppeln der
// Winderhitzer bis rund 48 (Ringbühne mit Geländer bis 43,7),
// Gichtgasleitung Nordost Oberkante 20,2 (in Feld 3 darunter von y 5 bis 14,5 mit 3 m frei), Leitung zum Gasometer Oberkante 16,6 (in Feld 1 darunter
// y 5 bis 11 frei, über ihr ab 20,7), Gasometer r 22,7 bis y 23,6, Kamin bei Gebläsehalle/Schalthaus Ost 82,5 hoch; Hallen zwischen den Leitungen bis
// rund 10 m, westlich der Piazza bis 22 m. Geprüft gegen die Welt des Spiels in Fassung (b) „Parkkern ohne Fotonetz“: Prismen, Rohre, Bäume und Gelände
// aus dem Spiel ausgelesen und je 0,5 m abgetastet (Rohre als Kapseln mit echtem Abstand, denn frei() sieht ein Rohr nur in der eigenen 12-m-Zelle),
// dazu tools/linie_pruefen.cjs im Spiel (24.12., 05:46): frei ≥ 3,4 m (knappste Stelle am Startring über der Plattform), keine engen Stellen,
// 42 Ringe, Autopilot fpvS 65,25 s bei Vorgabe 63,91 s (Verhältnis 1,021, Treue 100 %, Gold), fpvN 87,70 / 84,23 s und Mini Cine 196,28 / 195,76 s
// ebenfalls Gold; kleinster Abstand zu einem Rohr 5,1 m (unter der Gasometer-Leitung).
//
// Hüttenrunde und Kaminslalom (Kartenstrang): geplant gegen DOM1 NRW 2025 und die Prismen aus anlagen/kollision.json (höchster Punkt im Umkreis 4,2 m
// plus 3,4 m, mindestens 2,5 m über Grund), geprüft im Spiel mit test/duisburg.cjs (linie_frei: 3 m Abstand zu allen Hindernissen, auch zu Gebäuden,
// Bäumen und den Heldenbauten; über der Gichtbühne 1,5 m höher als geplant, sonst käme die Hüttenrunde dem Gichtgasrohr von Hochofen 5 auf 3 m nahe).
// Unter Rohrbrücken hindurch führen diese beiden Linien nicht: das DOM zeigt dort nur die Oberkante (die Hochofenrunde nutzt die Felder der Heldenbauten).
// Am 24.12. mit den Heldenbauten in Fassung (b) nachgeprüft (tools/linie_pruefen.cjs): frei ≥ 3,42 m bzw. ≥ 3,92 m, Autopilot fpvS Gold.
export default [
  {
    id: 'hochofenrunde',
    name: 'Hochofenrunde',
    beschreibung: 'Von der Gichtbühne von Hochofen 5 über die Winderhitzer hinab, unter beiden Gichtgasleitungen hindurch, anderthalbmal um den Gasometer, um den Kamin an der Gebläsehalle, tief über die Piazza Metallica und an Hochofen 2 vorbei zum Cowperplatz.',
    // Start 4 m über der Aussichtsplattform (Anlauf ≥ 3 m vom Geländer), über die Lücke zwischen dem zweiten und dritten Winderhitzer (y 52), unter der
    // Nordost-Leitung in Feld 3 (y 10) und der Gasometer-Leitung in Feld 1 (y 8,5) quer hindurch, anderthalb Runden um den Gasometer von y 17,5 auf 28,5
    // (Westseite über der Leitung), den Kamin bei Gebläsehalle/Schalthaus Ost im Dreiviertelbogen mit rund 15 m Abstand, Piazza Metallica auf y 9, über die
    // Hallen am Ende der Nordost-Leitung in den Gang zwischen den Cowper-Reihen von Hochofen 1/2, zwischen Hochofen 1 und 2 hindurch, westlich um Hochofen 2
    // und an der Reihe vorbei zum Cowperplatz (Ziel auf y 11 am Startpunkt „Cowperplatz“).
    punkte: [
      [-2.1, 60.4, -10.4], [5.5, 61.8, -9.5], [22.3, 57, -9.5], [41.6, 52, -13.2], [48.6, 48, -20.7], [56.6, 34, -33.4], [66.5, 18, -47.3],
      [77.4, 11.5, -55.9], [89.7, 10, -52.2], [102.3, 12.5, -39], [118.3, 8.5, -29.6], [129.4, 14, -21.9], [144.4, 18.5, -25.8], [165.2, 17.5, -51.9],
      [189.8, 17.5, -49.6], [209.7, 18.5, -64.7], [221.3, 23.5, -88.5], [199.4, 24.5, -110.1], [173.7, 25, -113], [154.1, 25.5, -97.4], [149.8, 26, -72.5],
      [165.5, 26.5, -52.3], [189.8, 27, -49.6], [209.7, 27.5, -64.7], [218.1, 28, -88], [206.8, 28.5, -112.1], [194.4, 29, -140.3], [199.1, 30, -183.9],
      [192.8, 28, -216.6], [179.1, 27, -232.8], [159.3, 26, -230.6], [150, 22, -212.8], [144.2, 19, -193], [138.3, 9, -173.3], [136.6, 16, -160.4],
      [134.6, 24.5, -145.3], [128.2, 27.5, -130.5], [118.3, 28, -115.5], [104.1, 28, -105.2], [90, 28, -108.9], [81, 28, -121.1], [72.8, 27, -138.7],
      [57.3, 26, -147.8], [42, 25, -141.7], [32.2, 24, -128.9], [33, 22, -114.5], [46.2, 19, -97.5], [59.7, 16, -84.9], [59.5, 13, -68.8], [52, 11, -58.1]
    ],
    radius: 4,
    start: { kurs: 97 }
  },
  {
    id: 'huettenrunde',
    name: 'Hüttenrunde',
    beschreibung: 'Über den Cowperplatz, einmal um Hochofen 5, hinauf über die Gichtbühne und im Sturzflug über Krokodil und Möllerbunker zur Piazza Metallica.',
    punkte: [
      [82, 35.1, -80], [50, 22.6, -62], [15, 28.1, -60], [-22, 22.7, -64], [-58, 24.3, -36], [-62, 13.1, 4], [-36, 26.3, 36], [4, 31.1, 40], [42, 34.6, 18],
      [80, 46.2, -20], [52, 62, -48], [8, 67.5, -12], [-40, 48, -48], [-30, 30, -120], [20, 20, -170], [70, 19.5, -235], [130, 18.7, -200]
    ],
    radius: 4,
    start: { kurs: 241 }
  },
  {
    id: 'kaminslalom',
    name: 'Kaminslalom',
    beschreibung: 'Links am Kamin der Kraftzentrale vorbei, die Gasleitung entlang, rechts am zweiten Kamin vorbei, über den Gasometer und einmal um den dritten Kamin.',
    punkte: [
      [-20, 19.2, 80], [5, 26, 45], [35, 30.3, 15], [85, 32.1, -20], [130, 32.5, -70], [165, 32.3, -100], [200, 31.3, -112], [207, 26, -155], [194, 26, -205],
      [180, 26, -250], [150, 33.6, -247], [138, 21.9, -215], [135, 14.6, -185]
    ],
    radius: 4,
    start: { kurs: 36 }
  }
];
