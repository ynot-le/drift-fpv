# Zusammenbau der Berlin-Karte: Quellen, Ablauf, Messwerte (19.12.2026)

## Quellen
Die Rohdaten stehen in QUELLEN-karte, die Bilder in QUELLEN-fassaden und QUELLEN-baeume-himmel, Autos, Laternen und Bänke in QUELLEN-spielgrafik. Im Zusammenbau kommt hinzu:

| Teil | Quelle | Lizenz |
|---|---|---|
| S-Bahn, Straßenbahnen, Gleiskörper, Oberleitung, Kräne, Brunnen, Schilder, Turmabschlüsse, Säulenhalle, Domportal, Kuppeln und Helme | selbst modelliert (src/wahrzeichen.js, src/berlin.js), ohne Vorlagen und ohne Logos. Maße der Kuppeln aus DOM1 und bDOM | eigen |
| Passanten, fließender Verkehr | Figuren selbst modelliert (src/leben.js), Standorte aus Flecken im TrueDOP, Fahrspuren aus berlin.json | eigen, dl-de/zero-2-0, ODbL 1.0 |
| Ampeln, Papierkörbe, Fahrräder, Poller, Schirme | selbst modelliert (src/moebel.js), Orte nach Regeln gesetzt | eigen |
| Höhen, 142 fehlende Bauten, Dachaufbauten | DOM1 und bDOM, 21 Grundrisse aus berlin.json | dl-de/zero-2-0, ODbL 1.0 |
| Gleise, Straßenbreiten, Wasser, Brücken, Viadukt | berlin.json aus dem bestehenden Xcode-Projekt | © OpenStreetMap-Mitwirkende, ODbL 1.0 (Nennung steht im Startbild) |

## Ablauf
1. Karte aus Rohdaten: `daten/60_zusammenbau.sh` auf dem Mac mini, gut 10 Minuten ohne das Laden der Rohdaten.
2. Neue oder geänderte Bilder packen: `tools/astc-mini.sh`. Die beiden Böden packt schon Schritt 1. Neue Baumbilder vorher mit `tools/baeume/klein.py` verkleinern.
3. `npm run build:iphone` schreibt `site/`. Xcode kopiert `site/` bei jedem Bau in die App.
4. Vorschau auf einem Mac ohne ASTC (Intel): `npm run build:mac`, dann `npm run serve:mac`.

Geprüft am 19.12.2026 in einem leeren Ordner, in dem nur die Rohdaten, die Skripte, berlin.json, fassaden.json, baeume.json und eine plan.json mit Laternen und Bänken lagen. Das ganze Skript lief in gut 10 Minuten durch, sein Ergebnis liegt in assets/.

## Aufgeräumt am 20.12.2026
Rohdaten, Zwischenstände, Blender und die Python-Umgebung sind auf Wunsch vom Mac mini gelöscht. Für eine Änderung an der Karte `~/drift-berlin` neu anlegen: Python 3.13 mit numpy, scipy, shapely, rasterio, pyproj, pillow und lxml (über `uv`), dann `daten/laden.py` (rund 600 MB, entpackt rund 1 GB), dann Schritt 1. Blender braucht nur, wer Fassaden oder Bäume ändert. `daten/mac-mini-kleinteile.tgz` (nicht im Repo) enthält die kleinen Hilfsskripte und Zwischenwerte, die nur dort lagen.

Ohne Mac mini gehen Änderungen in `src/` (Licht, Farben, Menschen, Möbel, Wahrzeichen), solange keine neuen Bilder zu packen sind.

**Neues Gebiet:** Die Skripte sind auf Berlin-Mitte (3,3 x 2,0 km) eingestellt. Anzupassen sind Ursprung und Kacheln in `laden.py`, `05_hoehen.py`, `10_lesen.py`, `umrechnung.py`, `tools/baeume/wfs.py` und `luftbild_baeume.py`, dazu die Sonderfälle einzelner Orte in `15_oberflaeche.py`, `36_wasser.py` und `40_gebaeude.py`. Neu zu bauen sind die Wahrzeichen (`src/wahrzeichen.js`) und die Straßendaten (bisher `berlin.json`). Wiederverwendbar sind Fassaden, Bäume, Autos, Menschen, Himmel und die ganze Darstellung. Außerhalb Berlins zuerst prüfen, ob Luftbild, 3D-Gebäude und Höhen frei zu laden sind.

## Messwerte am Endstand (iPhone-Bau)
| Größe | Vorgabe | gemessen |
|---|---|---|
| Zeichenaufrufe je Bild | höchstens 300 | höchstens 280 bei 116 Grad, 289 bei 140 Grad (Median 133 und 155) |
| Dreiecke je Bild | höchstens 1,5 Mio | höchstens 1,42 Mio bei 116 Grad, 1,44 Mio bei 140 Grad (Median 0,67 und 0,73 Mio), ohne den Tiefendurchgang des Laubs |
| Texturspeicher | höchstens 400 MB | 201 MB |
| Dateien im iPhone-Bau | höchstens 80 MB | 74,1 MB |
| Bildzeit auf fester Route, Chrome auf dem Mac mini M4, 2556 x 1179 | 16,7 ms | im Mittel 5,1 ms, 95 % unter 10,3 ms, größte 25,5 ms |
| Verspätete Bilder bei 60 Hz, ebenda | keine | keine in zwei Läufen zu 1500 Bildern |
| Karte laden, ebenda | ohne Vorgabe | 1,2 s |

Zeichenaufrufe und Dreiecke: `test/budget.cjs 250` über die ganze Karte, acht Höhen von 3 bis 400 m, je sechs Richtungen, Schattenbild eingerechnet. Die Höchstwerte der Dreiecke stammen aus einem feineren Durchlauf mit 5016 Ansichten je Bildwinkel rund um die teuersten Stellen. Üblich sind 116 Grad Bildwinkel, 140 Grad ist der größte im Menü. Der Spielraum ist mit Absicht klein: Wer Modelle ergänzt, lässt den Test danach laufen.

## Im iPhone-16-Simulator (iOS 26.5, auf einem M4)
| | gemessen |
|---|---|
| Berlin laden, drei frische Installationen | 4,2 s, die Bedienung steht dabei höchstens 1,0 s still (vor der Nachbesserung rund 6 s und 5 s) |
| Allererster Start auf einem frischen Gerät | einmal rund 10 s, davon 1,5 s Stillstand |
| Spätere Kartenwechsel nach Berlin | 1,3 bis 1,6 s |
| Flug über den Alexanderplatz, viermal 16 s | im Mittel 16,7 ms je Bild, 95 % unter 18 ms, größtes 26 ms |
| Texturspeicher, Platzhalter | 201 MB, keine |

Der Simulator rechnet mit der Grafikeinheit des Macs. Über Bildrate, Wärme und Akku auf dem Telefon sagt das nichts, das geht nur mit Gerät und Signatur.

`test/webkit.swift` lädt denselben Bau auf dem Mac über `drift://app/`, ohne Grafikfehler und ohne Platzhalter.

Nach Änderungen an Texturen oder Shadern trotzdem dort nachsehen: Er zeigte einen Fehler, den weder Chrome noch WebKit auf dem Mac zeigten (schwarze Fassaden, weil die kleineren Stufen gepackter Bilder fehlten).
`xcodebuild -project ios/DriftFPV.xcodeproj -target DriftFPV -sdk iphonesimulator -arch arm64 CODE_SIGNING_ALLOWED=NO SYMROOT=<ordner> OBJROOT=<ordner> build`, dann `xcrun simctl install` und `launch`.

## Was nicht echt ist
- Fassaden zeigen den Bautyp, nicht das einzelne Haus. Fensterteilung, Läden, Schilder und Farben sind erfunden, die Zahl der Geschosse ist aus der Höhe gerechnet. Amtlich sind Umriss, Höhe und Dachform.
- Die Hochhausbaustelle am Alexanderplatz und der Neubau neben dem Kaufhaus haben gemessene Umrisse und Höhen. Wie ihre Fassaden aussehen, war nicht zu belegen, sie sind angenommen.
- Domportal, Säulenhalle des Alten Museums, die Turmaufsätze von Marienkirche und Rotem Rathaus und die Brunnen sind freie Nachbauten in gerundeten Maßen. Bei Kuppeln und Kirchturmhelmen stimmen Höhe, Durchmesser und Absätze mit der Messung überein, die Gliederung (Säulen, Fenster, Figuren, Rippen) ist angenommen. Das Mosaikband am Haus des Lehrers zeigt frei gewürfelte Farbfelder, nicht das Kunstwerk.
- Ampeln, Papierkörbe, Fahrräder, Poller und Schirme folgen Regeln (Kreuzung, Bordstein, Hauswand), sie sind nicht gemessen.
- Passanten stehen dort, wo im Sommer 2025 im Luftbild Flecken in Personengröße waren, auf eingezäunten Baufeldern wurden sie weggelassen. Richtung und Gehstrecke sind erfunden, durch Passanten fliegt man hindurch.
- Geparkte Autos stehen dort, wo im Luftbild welche standen. Busse, Schiffe und einzelne Reste sind nur im Luftbild und damit flach.
- Jenseits des Kartenrands sind Häuser und Bäume gespiegelt, weiter hinten nur Quader.
- Straßenbahnschienen liegen stellenweise bis rund 0,5 m neben denen im Luftbild.
- Dicht über dem Boden ist das Luftbild mit 20 cm je Bildpunkt weich. Platten, Asphalt und Wiese bekommen dort eine gerechnete Feinstruktur, Fahrbahnmarkierungen bleiben unscharf.

Bilder (nicht im Repo): docs/bilder/vergleich-alt-neu-1.jpg bis -4.jpg (gleiche Kamerapunkte alt gegen neu), spiel-*.jpg, iphone-simulator.jpg, fassaden-stile.jpg.
