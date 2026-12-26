# Quellen und Einbau: Spielgrafik

Dieser Baustein hat keine Daten aus dem Netz geladen, nur npm-Pakete. Alles andere sind vorhandene Dateien oder eigene Modelle.

| Teil | Quelle | Lizenz |
|---|---|---|
| `three` 0.180.0 (im Spiel enthalten) | npm | MIT, Text in web/licenses/Three.txt |
| `esbuild` 0.28.2, `pngjs` 7.0.0 (nur Bau und Test) | npm | MIT |
| `playwright-core` 1.66.1 (nur Test) | npm | Apache-2.0 |
| assets/objekte/plan.json: Autos | erkannt auf TrueDOP Sommer 2025 (daten/34_autos.py) | dl-de/zero-2-0 |
| assets/objekte/plan.json: Laternen und Bänke (tools/autos.py), dazu Wasserflächen | Straßen und Wasser aus den Kartendaten des alten Spiels (ios-original/Kartendaten/berlin.json, nicht im Repo) | © OpenStreetMap-Mitwirkende, ODbL 1.0 (Nennung steht im Startbild) |
| Feine Bodenstruktur im Nahbereich | vorhandene Poly-Haven-Texturen im Spielcode | CC0 |
| Menschen, fahrende Autos (src/leben.js), Ampeln, Körbe, Räder, Poller, Schirme (src/moebel.js) | selbst gebaut. Standorte der Passanten aus dunklen Flecken im TrueDOP Sommer 2025, Möbel nach Regeln gesetzt | eigen, Standorte dl-de/zero-2-0 |
| Fernsehturm, Kuppeln, Turmhelme, Uhren, Weltzeituhr, Brunnen, Straßenbahn, S-Bahn, Kräne | selbst gebaut in src/berlin.js und src/wahrzeichen.js. Lage am Luftbild gemessen, Traufen aus LoD2. Kuppeln und Kirchturmhelme folgen in Höhe, Durchmesser und Absätzen DOM1 und bDOM, die übrigen Gesamthöhen sind aus dem Gedächtnis gerundet | eigen, Maße dl-de/zero-2-0 |

## Bauen
- `npm install`, `npm run build`: src + web + assets nach site/. Andere Datenstände probeweise: `node tools/build.cjs --assets=<ordner>`.
- `npm run build:iphone`: wie oben, lässt aber die JPG weg, die gepackt vorliegen (74 statt 107 MB). Diesen Bau in das Xcode-Projekt nehmen.
- `npm run build:mac` und `npm run serve:mac`: Vorschau auf einem Mac ohne ASTC (Intel), eigener Ordner site-mac/ mit allen JPG. Der iPhone-Bau zeigt dort graue Flächen und sagt das beim Start.
- Texturen packen (ASTC, spart etwa zwei Drittel Grafikspeicher): nur auf dem Mac mini, `MINI_SH=… PUT_SH=… tools/astc-mini.sh`. Schickt nur geänderte Bilder. Jede `.bin` trägt die Prüfsumme ihres JPG; passt sie nicht, nimmt der Bau das JPG.

## Schalter in der Adresse
`?map=berlin` startet in Berlin, `&grafik=alt` zeigt die alte Karte, `&test` blendet Messwerte ein (auch `window.checkFlight()`), `&fest` schaltet die automatische Auflösung ab, `&jpg` ignoriert gepackte Texturen, `&ohne=baeume,objekte` lässt Teile weg, `&ton=aces` und `&licht=1.2` ändern die Belichtung.

## Tests (immer `CI=1`, Server nur auf 127.0.0.1)
| Befehl | prüft |
|---|---|
| `node test/bilder.cjs [neu\|alt\|beide] [punkt]` | gleiche Kamerapunkte alt gegen neu, Bilder in test/bilder |
| `node test/funktion.cjs` | Kollision, Gleise frei befliegbar, Schalter, Flimmern, automatische Auflösung, Steuerung per RC-Signal, Aufprall |
| `node test/tempo.cjs [neu\|alt]` | Bildzeiten auf fester Route, Physik, Kartenwechsel |
| `node test/ruckler.cjs [neu\|alt]` | verspätete Bilder bei 60 Hz |
| `node test/budget.cjs [Raster in m]` | Zeichenaufrufe und Dreiecke über die ganze Karte, acht Höhen von 3 bis 400 m, sechs Blickrichtungen, 116 und 140 Grad Bildwinkel. Endet mit Fehler, wenn das Budget reißt |
| `node test/platzhalter.cjs` | Start mit fehlenden oder beschädigten Dateien, Fehler beim Kartenwechsel |
| `node test/unveraendert.cjs` (nicht im Repo) | alle anderen Karten Pixel für Pixel gegen ios-original (nicht im Repo), Rechner- und Handydarstellung |
| `test/webkit.swift` | Start in WebKit über `drift://app/`, Übersetzen siehe Kopf der Datei |

## Zu wissen
- Neue und alte Karten laufen in getrennten Grafik-Kontexten, weil der logarithmische Tiefenpuffer nur beim Anlegen gewählt werden kann. Beim Wechsel wird die Leinwand ersetzt.
- Änderungen an Texturen oder Shadern immer auch im iPhone-Simulator ansehen, siehe QUELLEN-zusammenbau.md.
- Im Luftbild stehen die Schatten des Aufnahmetags schon drin. Der echte Schatten wird dort gedämpft, sonst läge er doppelt.
- Fassaden sind nach Gebäudetyp verteilt und zeigen nicht das einzelne Haus. Wandstile lassen sich in daten/40_gebaeude.py ändern.
