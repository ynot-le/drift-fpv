// Duell zu zweit: gemeinsame Konstanten aller Duell-Module (docs/2026-12-24-duell-design.md, Bauvertrag). Zeiten in ms, Strecken in m.
// Spielstand der Nachrichten: beide iPhones müssen gleich zählen. 2 seit 25.12.: ein Absturz gibt dem Gegner einen Punkt (Stand 1 zählte ihn nicht);
// ein iPhone mit anderem Stand wird in der Lobby mit „Anderer Spielstand …“ abgewiesen, statt mit verschiedener Zählung zu spielen
export const PROTOKOLL = 2;
export const SENDE_HZ = 30, VERZUG_MS = 100, EXTRAPOLATION_MS = 200, STILLE_MS = 3000, ABBRUCH_MS = 8000;
export const COUNTDOWN_MS = 3000, LADEN_MAX_MS = 45000;
export const RENNEN = { wrackMs: 2000, nachzeitMs: 30000 };
export const GEFECHT = { schild: 100, schussHz: 12, schaden: 6, reichweite: 220, kugel: 1.8, streuungGrad: 0.35,
  hitzeJeSchuss: 0.03, kuehlungJeS: 0.35, wiederFreiBei: 0.4, autofeuerGrad: 2.5,
  wrackMs: 3000, schutzMs: 2000, siegAb: 5, rundeMs: 180000 };
export const BOT = { profil: 'fpvS', tempo: 0.92, kegelGrad: 8, reichweite: 120, schussHz: 8, trefferNah: 0.3, trefferFern: 0.1 };
// Stärken des Übungsgegners (Wunsch vom 25.12. abends: „verschiedene Schwierigkeitsgrade …, sodass er auch stärker zurückschlägt“). „Mittel“ ist der bisherige Gegner (BOT),
// neu für alle Stufen ist nur die Hitze wie beim Menschen (GEFECHT). tempo = Anteil an der Vorgabe; zielen: dreht im Gefecht die Nase zum Piloten, und zwar zu dessen
// Lage von vor zielVerzugMs; zoegernMs: schießt erst, wenn der Pilot so lange ununterbrochen treffbar vor ihm liegt; jagen: kehrt im Gefecht um, wenn der Pilot
// hinter ihm ist. Schuss: Kegel (um die Nase, ohne Zielen um die Flugrichtung), Reichweite, Takt; Treffer trefferNah bis trefferFern über den Abstand, bei den zielenden
// Stufen am Rand des Kegels nur noch trefferAmRand davon (1 = überall gleich; src/duell/bot.js, botTrefferChance). schussWinkelGrad: schießt nur, wenn der Pilot
// höchstens so weit von der eigenen Flugrichtung weg liegt (180 = auch nach hinten; die Nase dreht trotzdem zu ihm). jagenPauseMs: kehrt zum Jagen frühestens so lange
// nach der letzten Umkehr wieder um (BOT_JAGEN). Abgestimmt (Gegenprüfung 25.12., Nachbesserung 26.12.) auf eine Leiter, die in jeder Lage gilt (17 Treffer = ein
// Abschuss, Pilot unverwundbar, je 60 s, gemittelt über bis zu zehn Startwerte; test/duell_regeln.cjs, stufen_staerker, stufen_ausweichen, stufen_reihenfolge):
//                       Leicht   Mittel   Schwer   Profi
//   3 m über der Mitte  1020 s     85 s     31 s    10,6 s   (Schwer und Profi jagen ihn, Leicht und Mittel pendeln an ihm vorbei; Leicht und Mittel ein Startwert)
//   30 m voraus, ruhig    30 s     15 s     12 s     9,3 s
//   … weicht kräftig aus   –       86 s     33 s     16 s    (±40 m quer mit 20 m/s)
//   … weicht sanft aus     –       46 s     25 s     14 s    (±20 m mit 10 m/s)
// Vorher traf Schwer je Schuss seltener als Mittel (0,135 … 0,05) und war mit dem Piloten vor sich schwächer als Mittel (30 m voraus 27 s, sanft 51 s). Jetzt trifft
// er je Schuss wie Mittel (bis 150 m), schießt aber nicht nach hinten und jagt seltener: Über der Mitte schoss er vorher die Hälfte seiner Schüsse beim Wegfliegen.
// Gewählt wird in der Lobby (E1.botStufe), gelesen zu Beginn jeder Runde (src/duell/bot.js)
export const BOT_STUFEN = {
  leicht: { name: 'Leicht', tempo: 0.80, zielen: false, zielVerzugMs: 0, zoegernMs: 600, jagen: false, jagenPauseMs: 4000, kegelGrad: 8, reichweite: 80, schussHz: 5, trefferNah: 0.2, trefferFern: 0.05, trefferAmRand: 1, schussWinkelGrad: 180 },
  mittel: { name: 'Mittel', tempo: 0.92, zielen: false, zielVerzugMs: 0, zoegernMs: 0, jagen: false, jagenPauseMs: 4000, kegelGrad: 8, reichweite: 120, schussHz: 8, trefferNah: 0.3, trefferFern: 0.1, trefferAmRand: 1, schussWinkelGrad: 180 },
  schwer: { name: 'Schwer', tempo: 0.97, zielen: true, zielVerzugMs: 250, zoegernMs: 0, jagen: true, jagenPauseMs: 12000, kegelGrad: 10, reichweite: 150, schussHz: 10, trefferNah: 0.3, trefferFern: 0.1, trefferAmRand: 0.3, schussWinkelGrad: 120 },
  profi: { name: 'Profi', tempo: 1.00, zielen: true, zielVerzugMs: 100, zoegernMs: 0, jagen: true, jagenPauseMs: 4000, kegelGrad: 12, reichweite: 180, schussHz: 12, trefferNah: 0.35, trefferFern: 0.14, trefferAmRand: 0.3, schussWinkelGrad: 180 } };
export const BOT_STUFE = 'mittel';                       // Vorgabe, auch für fehlende oder unbekannte Werte
export const BOT_GIMBAL_GRAD = 45;                       // so weit neigt er beim Zielen den Blick nach oben oder unten
export const BOT_JAGEN = { hinterM: 30, pruefMs: 250 };           // Pause zwischen zwei Umkehrungen je Stufe: jagenPauseMs
export const BOT_ZIELEN = { anFaktor: 1.5 };             // zielt erst ab Abstand ≤ reichweite × anFaktor
// Laufzeitzustand (eine Stelle für „läuft ein Duell?“), ohne weitere Importe, damit flugbuch.js und training.js es lesen können
export const lauf = { an: false };   // true von Countdown bis Ergebnis
