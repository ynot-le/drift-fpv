# Quellen Karte 2 „Teufelsberg“ (DRIFT FPV, Stand 23.12.2026, nach der Nachbesserung)

Diese Datei führt die Quellenblätter der fünf Bausteine (Boden, Gebäude, Station, Wald, Fernsicht) und des Zusammenbaus zusammen; die Teilblätter `QUELLEN-teufelsberg-<baustein>.md` der Nacht zum 23.12. sind vollständig hier aufgegangen und gelöscht. Koordinaten überall: x = E − 380600, z = 5817750 − N, y = NHN − 30,6, Gitternord ohne Drehung (`docs/VERTRAG-teufelsberg.md`, nicht im Repo). Die Kontrollbilder der Bausteine liegen in `docs/kontrolle-teufelsberg/` (nicht im Repo), die Ansichten aus dem Spiel in `docs/bilder/teufelsberg/` (nicht im Repo; 01–15 feste Ansichten, 16–23 Pilotenblicke, `vorher_nachher_*.jpg` Stand 2174fd3 gegen heute).

Die App ist privat. Alles läuft offline, das Spiel ruft nichts aus dem Netz ab.

In dieser geteilten Fassung sind die Graffiti und Wandbilder der Station ersetzt, siehe [Graffiti und Wandbilder](#graffiti-und-wandbilder-werke-dritter).

## Übersicht der Quellen

| Quelle | Lizenz | genutzt für |
|---|---|---|
| Geoportal Berlin (GDI Berlin): DGM1, DOM1 (Laser 11/12 2025), bDOM (Bildflug März 2026) | dl-de/zero-2-0 | Gelände, Teufelssee-Spiegel, Baumstandorte und -höhen (Raster und Ring bis ±1400 m), Unterholz-Standorte, Radom-Kugeln, Umland-Boden (DGM1, 42 Kacheln) und Kronenteppich (DOM1 − DGM1) |
| Geoportal Berlin: TrueDOP 20 cm Sommer 2025 (Bildflug 11./12.08.2025), WMS TrueDOP 2 m / 20 m | dl-de/zero-2-0 | Luftbilder fein/karte, Umland und weites Luftbild, Dachfarben der Siedlungshäuser, Sonnenstand aus Schatten |
| Geoportal Berlin: LoD2 (Gebäude 3D) | dl-de/zero-2-0 | Gebäude der Station und Siedlung, Hochbauten, Siedlungshäuser, Skyline, Olympiastadion |
| Geoportal Berlin: ALKIS tatsächliche Nutzung | dl-de/zero-2-0 | Teufelssee-Umriss, Wald, Siedlung (Belagskarte) |
| Geoportal Berlin: Forstbetriebskarte 2014 (WFS) | dl-de/zero-2-0 | Baumarten je Bestand |
| OpenStreetMap-Mitwirkende | ODbL | Wege und Belag (auch: Unterholz frei auf Wegen), Grunewaldturm, Abgleich der Fernsicht |
| Poly Haven, Greg Zaal: Panoramen `teufelsberg_roof`, `_lookout`, `_inner`, `_ground_1`, `_ground_2` (06.11.2016) | CC0 | Graffiti und Wandbilder (Turm, Radome, Fassadenstile, neu `station_skelett` und `station_wandbild` am Hauptbau), Maße des Turms, Fotovergleich |
| Poly Haven: Rindentexturen `pine_bark`, `jolcham_oak_bark_01`, `bark_willow_02`, `bark_brown_02`; Streu `forest_leaves_04` (Rob Tuytel) | CC0 | Rinde von Kiefer, Eiche, Robinie, Pappel (Birke berechnet); Waldboden aus der Nähe |
| Wikimedia Commons (Einzelnachweise in den Abschnitten unten) | CC0, CC BY, CC BY-SA | nur angesehen und für Richtungs-, Größen-, Form- und Zellvergleiche genutzt (u. a. Zellen der Turmkuppel gezählt, Brüstungsschrift des Hauptbaus nachgemalt); kein Bildinhalt im Spiel. Ausschnitte stehen nur in Kontrollbildern (mit Nennung) |
| mapbox/martini | ISC | RTIN-Verfahren für das Geländenetz (`src/rtin.js`, Lizenzkopf in der Datei) |
| Berlin-Karte dieses Projekts | siehe `docs/QUELLEN-*.md` | Himmel (`assets/himmel`), Berliner Fassadenstile `band`, `raster`, `rathaus`, Ahorn und Linde aus `assets/baeume`, Berliner Baumbilder für ferne Bäume, Fernsehturm-Modell |

## Graffiti und Wandbilder: Werke Dritter

**Geteilte Fassung:** In diesem Repository sind alle Graffiti, Wandbilder, die gemalte Brüstungsschrift und die bemalten Dachflächen im Luftbild durch schlichte Flächen ersetzt (`assets/teufelsberg/station/turm_*`, `radom_*`, `assets/teufelsberg/fassaden/station_*`, `assets/teufelsberg/boden/fein.*`, `karte.*`; die Werkzeuge in `tools/station/`, `tools/fassaden/` und `daten/teufelsberg/` sind entsprechend angepasst). Die folgenden Angaben und die Hinweise „nur privat“ weiter unten beschreiben die Entwicklungsfassung.

Die Graffiti und Wandbilder im Spiel (Turmetagen, Treppenhaus, Kuppeln, Brüstungen, Holzzaun, Graffiti-Band der Stationsstile, die sieben großen Wandbilder im Erdgeschoss des Hauptbaus und die bemalten Trennwände der offenen Geschosse) stammen aus den CC0-Panoramen von Poly Haven. Das Foto ist CC0, die abgebildeten Werke sind es nicht: Sie gehören den Künstlerinnen und Künstlern am Teufelsberg. Die Brüstungsschrift des Hauptbaus („STOP ☮ WAR“, CBK, FUN …) ist nach Commons-Fotos von 2022 (CC BY-SA 4.0, nur angesehen) nachgemalt. **Privat in Ordnung; vor jeder Weitergabe oder Veröffentlichung der App ersetzen.** Wo Graffiti auf Flächen liegen, die kein Foto zeigt (Rückseiten, andere Etagen, Treppenhaus, Rest der Kuppeln), sind es versetzte Kopien der sichtbaren.

## Nicht echt (Zusammenfassung)

Was erfunden, geschätzt oder nachempfunden ist. Die genaue Beschreibung steht im Abschnitt des jeweiligen Bausteins.

| Teil | Was nicht echt ist |
|---|---|
| Boden | Radome West und Ost im Luftbild aus der Dachfarbe aufgefüllt (TrueDOP zeigt sie 2,5–3,7 m versetzt); Seespiegel aus dem bDOM (DGM1 hat im See keine Messung); Belagskarte abgeleitet, nicht vermessen; Waldbodenfarbe aus dem Kiefernanteil gerechnet, Streubild aus der Nähe ist Poly-Haven-Laub, nicht vom Teufelsberg |
| Gebäude | Stationsstile (Beton, Blech, Putz) als 20-m-Module nachempfunden; Hauptbau: offenes Skelett der Obergeschosse nur gemalt (keine Tiefe, Wände und Aufprall bleiben geschlossen), Wandbilder im Erdgeschoss aus den Panoramen zusammengesetzt, Brüstungsschrift nachgemalt und alle 40 m wiederholt, Brüstung rundum dunkelblau (Foto: eine Längsseite hell); Siedlung und Ökowerk mit Berliner Stilen `raster`/`rathaus`; 94 kleine LoD2-Teile unter Kronendach auf 3,5 m gestaucht |
| Station | Treppenhaus, Aufzug, Türen, Kern und Kuppelraum nach Vorgaben gebaut, nicht nach Plänen; Turmkuppel als Goldberg-Netz GP(3,0) aus Fotos gezählt (Zellen im Bild etwa 25 % zu groß); Einflugloch und zwei Risse der Turmkuppel erfunden (die Fotos 2016/2022 zeigen keins); Lage der Löcher der übrigen Radome zufällig; Regen- und Schmutzfahnen nachempfunden; Holzzaun geschätzt |
| Wald | Baumformen erzeugt, nicht gemessen; Art je Baum nur statistisch aus der Forstkarte 2014 (im Ring ±1024…1400 m feste Mischung); Unterholz (Strauch, Jungbaum, Farn) statistisch in Kronenlücken und an Waldrändern gesetzt, Totholz fehlt; Schirmkrone nur bei Altkiefern; Ahorn und Linde mit Berliner Straßenbaumformen |
| Fernsicht | Funkturm und Grunewaldturm nachgebaut; Wald jenseits ±1400 m als ebener Kronenteppich mit gemittelter Höhe und glatter Kante; Siedlungshäuser als Klötze mit Pyramidendach (2.455 von 10.275), Stadt und Skyline nur Grundriss und Traufhöhe; Fensterbild erfunden (eine Kachel für alle Hochbauten); außerhalb Berlins kein Luftbild (Farbe aufgefüllt) |
| Zusammenbau (Spiel) | Ferne Bäume (Baumbilder ab etwa 105 m) zeigen Berlins Baumbilder (Linde, Platane, Ahorn) statt des Waldatlas; der Teufelssee spiegelt ein gerechnetes dunkles Uferwaldband statt der echten Umgebung; Fernsehturm ist das Berliner Modell an der echten Stelle; Himmel, Wolken und Belichtung sind Berlins (Sommer), der Sonnenstand ist am Teufelsberg gemessen; der Teufelssee ist im Geländeraster 1,2 m eingetieft, damit Wasser und Boden nicht um dieselben Pixel kämpfen |

## Zusammenbau (23.12.2026, mit Nachbesserung)

Was das Spiel aus den Lieferungen macht. Der volle Stand steht im IST-Abschnitt von `docs/VERTRAG-teufelsberg.md` (nicht im Repo).

- **Stilliste:** `assets/teufelsberg/karte.json` → `stile` = `station_beton`, `station_blech`, `station_putz`, `station_skelett`, `station_wandbild`, `band`, `raster`, `rathaus` (genau die Wandstile in `gebaeude.glb`). Das Spiel liest die Liste aus `karte.json`, die Kartenbeschreibung `src/karten/teufelsberg.js` trägt dieselbe Liste als Ersatz. `altbau` und `stein` lädt der Teufelsberg nicht mehr.
- **Sonne:** 144,5° / 47,5° aus `karte.json` (Baustein Boden, Schatten im Luftbild vom 11.08.2025).
- **Ferne Bäume:** Vorgabe bleibt Berlins Atlas, `?atlas=wald` zeigt den Waldatlas. Mit dem neuen Waldatlas (11 Arten) sind die weißen Stangen am Seeufer weg (`docs/kontrolle-teufelsberg/wald_spiel_seeufer_vorher.jpg`/`_nachher.jpg`, nicht im Repo), dafür wirken die Kiefern- und Altkiefernbilder aus dem Tiefflug wie graue Rauchwolken: dunkle, fast ungesättigte, geschlossene Kronenflächen ohne Nadelrand. Mit Berlins Atlas erscheinen Strauch, Jungbaum, Farn und Altkiefer in der Ferne als (kleine) Linden.
- **Radome:** Die Öffnungen jeder Kuppel stehen in `station/kugeln.json` („oeffnungen“, Vertrag F1); sichtbar offen = für die Drohne offen (Strahltest mit 10 Mio. Strahlen, 0 Abweichungen). Die Innenseite der Membran ist in `radome.glb` selbst abgedunkelt; die frühere Abdunkelung im Spiel ist entfallen.
- **Waldboden und Teufelssee:** Waldboden als Streu (siehe Boden), Teufelssee mit eigener Umgebung (dunkles Uferwaldband bis rund 10° über dem Horizont, Streulicht 1/5) statt Himmelsspiegel. Berlin und die Spree sind davon nicht berührt.
- **Ringbäume:** Ihre Fußhöhe (7. Feld in `baeume.json`) kommt aus dem DGM ohne Erdkrümmung, das Umland hat sie eingerechnet; das Spiel zieht deshalb (x² + z²) · 0,87 / (2 · 6.371.000) ab (bei 1400 m 0,13 m, in der Ecke 0,27 m).
- **Fotovergleich:** `docs/bilder/teufelsberg/vergleich_*.jpg` (nicht im Repo) stellt Ausschnitte der CC0-Panoramen `teufelsberg_roof` und `teufelsberg_lookout` neben das Spielbild (Spielbild noch Stand 2174fd3, vor der Nachbesserung). `vorher_nachher_*.jpg` (nicht im Repo) zeigen sechs Verbesserungen der Nachbesserung mit gleicher Kamera.
- **Bildlage der Stationsmodelle:** `turm.glb`, `radome.glb` und `dach.glb` haben glTF-UV (v = 0 oben), das Spiel lädt Bilder gedreht (v = 0 unten) und spiegelt v deshalb einmal je Geometrie (`stationsStoff` in `src/berlin.js`).

## Baustein Boden: Gelände, Luftbild, Belagskarte, Sonne, Waldboden

Gilt für `assets/teufelsberg/boden/**` und `assets/teufelsberg/karte.json`. Skripte: `daten/teufelsberg/umrechnung.py` und `daten/teufelsberg/boden_*.py` (laufen auf dem Mac mini in den Rohdaten (nicht im Repo), Aufruf steht jeweils im Kopf). Koordinaten nach `docs/VERTRAG-teufelsberg.md` (nicht im Repo): x = E − 380600, z = 5817750 − N, y = NHN − 30,6, Gitternord ohne Drehung.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Geoportal Berlin, DGM1 (Laserscanning), Kacheln `DGM1_{378,380}_{5816,5818}.zip`, https://gdi.berlin.de/data/dgm1/atom/ | dl-de/zero-2-0 | Befliegung 11/12 2025 | `hoehe.bin` (Gelände für Bild und Aufprall), Gegenprobe |
| Geoportal Berlin, TrueDOP Sommer 2025, 20 cm RGBI, `dop20rgbi_33_{378,380}_{5816,5818}_2_be_2025.jp2` aus https://gdi.berlin.de/data/truedop_2025_sommer/atom/West.zip | dl-de/zero-2-0 | Bildflug 11./12.08.2025 | `fein`, `karte` (Luftbild), NDVI für die Belagskarte, Sonnenstand aus den Schatten |
| Geoportal Berlin, ALKIS Berlin, WFS https://gdi.berlin.de/services/wfs/alkis, Ebene `alkis:tatsaechlichenutzungflaechen` | dl-de/zero-2-0 | abgerufen 22.12.2026 | Teufelssee-Umriss (`gelaende.json`), Wald/Gehölz, Siedlung, Verkehrsflächen (`maske`) |
| Geoportal Berlin, DOM1 (Laser), `DOM1_*.zip`, https://gdi.berlin.de/data/dom/atom/ | dl-de/zero-2-0 | 11/12 2025 | Kronen und Dächer für die Belagskarte (DOM1 − DGM1), Schattenrechnung für den Sonnenstand |
| Geoportal Berlin, bDOM (Bildflug), `bDOM_*.zip`, https://gdi.berlin.de/data/bdom/atom/ | dl-de/zero-2-0 | Bildflug März 2026 | nur der Wasserspiegel des Teufelssees (dort ebene Fläche). Nicht für den Wald. |
| Geoportal Berlin, LoD2, `LoD2_380_5817.zip`, https://gdi.berlin.de/data/a_lod2/atom/ | dl-de/zero-2-0 | 03/2026 | Lagekontrolle (Dachkanten auf dem Luftbild), Dachumriss für die Retusche |
| OpenStreetMap-Mitwirkende, API 0.6 `map.json` in vier Teilen über dem Rasterbereich | ODbL 1.0 | abgerufen 22.12.2026 | Wege mit Belag (`surface`) und Breite für `maske` (R und Sandwege) |
| `zwischen/kuppeln.json` (Kugeln an Laser-DOM1 angepasst, Erkundung 22.12.) | eigene Messung aus DOM1 | 22.12.2026 | Radom-Lage für Prüfung und Retusche |
| Poly Haven, Rob Tuytel: „Forest Leaves 04“ (https://polyhaven.com/a/forest_leaves_04), `forest_leaves_04_diff_1k.jpg` 1024², sha1 14da3e6c98b4820690870b356c574e846c4fcdca, unverändert | CC0 1.0 | abgerufen 23.12.2026 | `boden/waldboden_farbe.jpg` und `.bin` (ASTC 4×4): Streu im Wald aus der Nähe (bis 38 m, Kachel 1,5 m und 4,1 m gedreht, um den Mittelwert geteilt, die Farbe kommt aus der Streu-Rechnung) |

Heruntergeladen mit generischem User-Agent `drift-recherche/1.0`; Rohdaten liegen nur auf dem Mac mini (nicht im Repo).

### Dateien

| Datei | Inhalt |
|---|---|
| `boden/hoehe.bin` | 2049 × 2049, 1 m, x/z −1024…1024, UInt16 in 1-cm-Stufen, Versatz −100, Zeilen-Differenz (Kopf laut Vertrag). Knotenwert = Mittel der vier DGM1-Zellen um den ganzen Meter (DGM1-Punkte liegen auf halben Metern). Teufelssee eben auf y 0,05. 8,4 MB, gzip 2,9 MB. sha1 `16dc5e71…`. |
| `boden/gelaende.json` | `wasser`: Teufelssee, Umriss aus ALKIS (60 Punkte), `hoehe` 0,05 (Spiegel NHN 30,65), dazu `spiegel_nhn` und `dgm1_im_see_nhn` zur Nachvollziehbarkeit; `quelle`. |
| `boden/fein.bin` / `fein.jpg` | 0,20 m, x −370…630, z −700…300. `.bin` 5000 × 5000 ASTC 8×8, 13 Stufen; `.jpg` 4096 × 4096 (Ersatz). Ausschnitt genau im Pixelraster des TrueDOP, ohne Umrechnung. |
| `boden/karte.bin` / `karte.jpg` | 0,50 m, x/z −1024…1024, 4096 × 4096, ASTC 8×8, 13 Stufen. Aus 0,20 m flächentreu gemittelt (Faktor 2,5). |
| `boden/maske.bin` / `maske.jpg` | 2048 × 2048, 1 m, Rasterbereich. R = befestigt (1 in der Fläche, 0,5 an der Kante, weich über 1,5 m), G = Wiese/Gras, B = Waldboden, alles 0 = Sand/offener Boden. Anteile: befestigt 2,6 %, Wiese 18,0 %, Waldboden 71,7 %, Sand/offen 7,2 %, See 0,6 % (leer). |
| `boden/boden.json` | `fein`, `karte` (Datei, Rechteck), `sonne` {azimut 144,5, hoehe 47,5}. |
| `karte.json` | Felder laut Vertrag; `decke` 292,0 (Turmkuppel-Scheitel y 142,0 + 150 m); `stile` leer (trägt der Zusammenbau ein); zusätzlich `sonne_herkunft`. |

Alle `.bin`-Bilder: Kopf 5 × UInt32 („ASTM“, Block 8, Breite, Höhe, Stufen), gepackt mit `tools/astc.swift` aus dem verlustfreien PNG, am Ende die SHA-1 des danebenliegenden JPG (`tools/astc.cjs` meldet alle drei als frisch).

### Verarbeitung

- **Farbe:** Berliner Korrektur `fertig()` aus `daten/boden_lib.py` unverändert übernommen (gleicher Bildflug Sommer 2025); Schärfung wie Berlins gepackte Böden (fein 0,45/0,9 wie `mitte.bin`, karte 0,35/0,8 wie `fern.bin`). Menschen, Autos und Zelte bleiben im Bild.
- **Belagskarte:** ALKIS gibt Wald, Siedlung, Verkehr und See; Laser-DOM1 − DGM1 > 2,5 m mit Laub im Sommerbild = Krone. Offene Flächen nach dem Sommerbild (gemessen: Beton NDVI 0,01, Asphalt 0,15, Sand 0,01 mit warmem Ton, Wiese 0,30, Wald 0,54): grau = befestigt, grün = Wiese (im Wald erst ab 60 m² zusammenhängend), hell ohne Grün = Sand (im Wald ab 25 m²). OSM-Wege: befestigt (asphalt, paving_stones, sett, concrete, …; ohne Angabe Straßen und Fußwege außerhalb des Waldes) als Kern plus graue Bildpunkte im 3-m-Saum; lose Wege (ground, dirt, compacted, sand, …; ohne Angabe path, track, bridleway, Fußwege im Wald) als Sand. Auf der Stationsfläche (ALKIS „Fläche gemischter Nutzung“ um den Radomturm) und auf Verkehrsflurstücken unter Bäumen Waldboden, in Gärten unter Bäumen Rasen.
- **Waldboden (23.12.):** Die Streufarbe ist gerechnet, nicht fotografiert: Kiefernanteil je 8-m-Zelle aus `baeume.json` (Kiefer rotbraun, Laub olivbraun), gemischt nach dem Entschatten des Luftbilds. Das Streubild aus der Nähe ist Laub aus Poly Haven, nicht vom Teufelsberg.
- **Sonne:** Schatten der Stationsgebäude (LoD2-Umrisse, Höhe aus DOM1) gerechnet und mit der Bildhelligkeit verglichen, entlang der Sonnenbahn vom 11.08.2025 und frei. Spiel-Azimut = Gitter-Azimut = geografischer Azimut + 1,396° (Meridiankonvergenz am Radomturm).

### Prüfwerte (22.12.2026)

| Prüfung | Soll | Ist |
|---|---|---|
| Plateau am Radomturm x −38,7 z −135,5 | y 84,2–84,4 | 84,39 (Rückrechnung aus `hoehe.bin`, in Python und in Node gelesen); Roh-DGM1 aus dem ZIP 84,384 |
| Drachenberg-Aussicht x 494 z −611 | y ≈ 68,0 | 67,95 (Roh-DGM1 67,950) |
| Teufelssee | ≈ 0 | 0,05 (eben, 23.876 Knoten) |
| Rückrechnung `hoehe.bin` | ≤ 0,005 m | 0,005 m (Rundung auf 1 cm) |
| LoD2-Dachkanten der Station (6 Gebäude, 15.329 Kantenpunkte) auf `fein` | ≤ 0,4 m | bester Versatz 0,14 m (dx −0,1, dz −0,1) |
| Radom Turm (oberste Kuppel) | Mitte auf hellem Kreis | 0,28 m (Kreis an den Bildkanten), Radius im Bild 8,38 (Laser 8,58) |
| Radom Britischer Turm | dto. | 0,14 m |
| Radom klein | dto. | 1,17 m zum Entwurfswert E 380479,0 / N 5817763,5 (in `kuppeln.json` steht für „klein“ eine misslungene Anpassung mit r 46 m, deren Mitte 2,3 m daneben liegt; die Kappe im DOM1 bestätigt den Entwurfswert) |
| Radom West / Ost (Hauptdach) | dto. | 3,5 / 3,7 m: Im TrueDOP sind beide Kuppeln nach Südost versetzt und gestreckt (unvollständige True-Ortho-Entzerrung der weißen, texturlosen Kuppeln). DOM1-Kappe 0,3 m und bDOM-Kappe 1,1 m neben den Laser-Mitten, die Laser-Lage stimmt also. Darum Retusche (unten). |
| Farbnaht fein ↔ karte | unsichtbar | fein auf 0,5 m gemittelt gegen karte: Mittel 0,05 Stufen (0–255), mittlerer Betrag 1,2 (nur Schärfung), an allen vier Rändern gleich |
| OSM-Wege auf dem Luftbild | Wege liegen auf den hellen Wegen | visuell auf 1–2 m (`boden_wege.jpg`); keine Verschiebung angebracht |
| Neigung im fliegbaren Gebiet (Information für die Hangregel) | – | Median 4°, 90 % unter 17°, 99 % unter 30°, Anteil über 30° 1,0 %, steilste Stelle 69° an der Plateaukante (x 12, z −169) |
| Sonne | – | Gebäudeschatten entlang der Sonnenbahn: beide Ausschnitte (Hauptbau mit Radomturm; Britischer Turm mit Südbauten) 09:32 UTC → Azimut 144,0, Höhe 47,7; frei 145,0–145,2 / 45,2–46,8; Schattenspitze Radomturm 58,2–59,2 m vom Kuppelmittelpunkt → Höhe 47,5–47,8 (Oberfläche an der Spitze aus DOM1). **Gewählt 144,5 / 47,5**, Unsicherheit etwa ±1° Azimut, ±1,5° Höhe. Mit Baumschatten (Laser im Winter) lag die freie Höhe 4° tiefer, deshalb zählen nur Gebäudeschatten. |

Kontrollbilder in `docs/kontrolle-teufelsberg/` (nicht im Repo): `boden_hoehe.jpg` (Schummerung, Kartenrand weiß, Feinbereich gelb, See blau, Prüfpunkte rot), `boden_luftbild.jpg`, `boden_lage.jpg` und `boden_lage_nah.jpg` (LoD2-Dachkanten rot, Radom-Kreise cyan, gemessene Mitten gelb), `boden_radome.jpg` (fünf Kuppeln vergrößert, cyan Laser-Lage, rot Kreis im Bild), `boden_sonne.jpg` (gerechnete Gebäudeschatten, rot Sonnenbahn-Lösung, cyan freie Lösung), `boden_maske.jpg`, `boden_maske_station.jpg`, `boden_retusche.jpg` (vorher/nachher), `boden_wege.jpg` (OSM-Wege rot befestigt, gelb lose, auf dem Luftbild: Drachenberg-Wiese und Sandgrube).

### Nicht echt

- **Retusche Hauptdach:** Die Flächen der Radome West und Ost (gemessene Lage und Lage im Bild, je + 0,5 m, nur innerhalb des LoD2-Dachumrisses mit 0,4 m Abstand zur Kante, zusammen rund 660 m²) sind in `fein` und `karte` aus der umgebenden Dachfarbe aufgefüllt (normierte Faltung, feines Helligkeitskorn). Grund: Die 3D-Radome stehen an der gemessenen Stelle; sonst bliebe eine weiße Sichel neben ihnen, und durch zerrissene Bahnen sähe man das Kuppeldach von oben. Die Schatten der Kuppeln auf dem Dach sind echt und bleiben.
- **Seespiegel:** Das DGM1 hat im Teufelssee keine Messung (zwischen den Ufern interpoliert, NHN 30,80–31,07, nicht eben). Genommen ist die ebene Wasserfläche des bDOM (März 2026, NHN 30,65), die unter dem tiefsten DGM1-Wert im See liegt, damit das Wasser nirgends über dem Ufer steht.
- **Belagskarte:** abgeleitet (Klassen aus Nutzung, Laser und Bildfarbe), nicht vermessen. Unter dichtem Laub sind Wege nur aus OSM bekannt; ihre Lage kann um einige Meter vom Bild abweichen.

### Hinweise für andere Bausteine

- Die Rasterknoten von `hoehe.bin` liegen auf ganzen Metern, die DGM1-Punkte auf halben; das Raster ist darum um bis zu 1 cm glatter als das DGM1 an Kanten (Mittel aus vier Punkten).
- Der Wasserspiegel steht in `hoehe.bin` und in `gelaende.json` auf derselben Höhe (y 0,05). Die Wasserfläche darum leicht anheben oder mit Polygon-Versatz zeichnen, sonst flimmert sie gegen das Gelände.
- Für Lagekontrollen ohne Retusche liegt auf dem Mac mini in den Rohdaten (nicht im Repo) `boden/out/fein_original.png` (0,2 m, 5000², gleiche Farbkorrektur).
- Kleine OSM-Gewässer (Teich am Berg 502 m², Froschteich, Reinwasserbehälter, Teiche am Ökowerk) sind im Luftbild nicht als Wasser zu sehen (unter Bäumen bzw. abgedeckt) und deshalb kein Wasser im Spiel; die Fenn-Tümpel liegen am Südrand außerhalb des fliegbaren Gebiets.
- `zwischen/kuppeln.json` „klein“ ist eine Fehlanpassung (r 46,13, Mitte NHN 78,4). Richtig sind die Entwurfswerte E 380479,0 / N 5817763,5, Kugelmitte NHN 124,7, r 3,06 (DOM1-Kappe bestätigt).

## Baustein Gebäude und Fassadenstile

Nachbesserung 23.12. nach der Prüfung (A3 Hauptbau wie im Foto, A9 Siedlung und Ökowerk): neue Stile `station_skelett` und `station_wandbild` für den Hauptbau, Siedlung und übrige Bauten mit den Berliner Stilen `raster` (heller Putz) und `rathaus` (Klinker) statt `altbau`/`stein`.

Gilt für `assets/teufelsberg/gebaeude/**`, `assets/teufelsberg/fassaden/**` und die Bilder `docs/kontrolle-teufelsberg/gebaeude_*` (nicht im Repo).
Koordinaten wie `daten/teufelsberg/umrechnung.py`: x = E − 380600, z = 5817750 − N, y = NHN − 30,6, Gitternord, keine Drehung.

### Skripte (laufen auf dem Mac mini in den Rohdaten, nicht im Repo; Aufruf steht jeweils im Kopf)

| Skript | Aufgabe |
|---|---|
| `daten/teufelsberg/gebaeude_lesen.py` | LoD2-CityGML der neun Kacheln lesen (Gebäude und Gebäudeteile, Wand-, Dach-, Boden-, Abschlussflächen) → `lod2.pkl` |
| `daten/teufelsberg/gebaeude_bauen.py` | `lod2.pkl` + `boden/hoehe.bin` → `out/gebaeude.glb`, `out/kollision.json`, `out/gebaeude.json` (Übersicht), `out/umrisse.json` (für die Kontrolle) |
| `daten/teufelsberg/gebaeude_kontrolle.py` | Grundrisse über dem TrueDOP (Station 20 cm, Rasterbereich 1 m) und gemessener Lageversatz |
| `daten/teufelsberg/gebaeude_ansicht_daten.py`, `gebaeude_ansicht.py` | 3D-Kontrolle in Blender: GLB auf dem Gelände mit Luftbild, Fassaden wie im Spiel |
| `tools/fassaden/station.py` | Blender: Fassadenmodul je Stationsstil (Geometrie, Datenkanäle, Himmelslicht); seit 23.12. auch `station_skelett` (Hauptbau, Modul 20 × 17,5 m, 13 m tief) |
| `tools/fassaden/station_skelett_textur.py` | Kanäle von `station_skelett` → `station_skelett_*` (offene Geschosse, 40 × 12,5 m, 2048 × 640) und `station_wandbild_*` (Erdgeschoss, 80 × 5 m, 4096 × 256), Wandbilder, Schrift, Verwitterung; schreibt `station_hauptbau.json` (Maße für `fassaden.json`) |
| `tools/fassaden/station_textur.py` | Kanäle → `<stil>_farbe/_normal/_orm.jpg` (1024², nahtlos), Verwitterung, Graffiti-Band |
| `tools/fassaden/station_ansicht.py` | rechtwinklige Ansicht aus einem Panorama (für die Graffiti-Ausschnitte) |
| `tools/fassaden/station_kontrolle.py` | Blender: Kontrollbild je Stil (Quader in Gebäudegröße, Sonne aus `karte.json`) |

ASTC: `tools/astc.swift` unverändert (im eigenen Ordner übersetzt), Farbe 4×4, Normalen und ORM 8×8, am Ende jeder `.bin` die SHA-1 des danebenliegenden JPG (Format wie `tools/astc.cjs`). Die beiden neuen Stile sind mit `node tools/astc.cjs` in der eigenen Kopie gepackt (gleiche Regel); `node tools/astc.cjs --liste` meldet im Projekt für `teufelsberg/fassaden` nichts Veraltetes.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Geoportal Berlin, 3D-Gebäudemodelle LoD2, Kacheln `LoD2_{379,380,381}_{5816,5817,5818}.zip`, https://gdi.berlin.de/data/a_lod2/atom/ | dl-de/zero-2-0 | 03/2026 | alle Gebäude (Grundriss, Wände, Dachflächen, Dachform, Funktion) |
| `assets/teufelsberg/boden/hoehe.bin` (Baustein Boden, aus DGM1 11/12 2025) | dl-de/zero-2-0 | 22.12.2026 | Wandfuß 0,5 m unter Gelände, `_SOCKEL`, Unterkante der Kollision |
| Geoportal Berlin, TrueDOP Sommer 2025, 20 cm RGBI, `dop20rgbi_33_*_2_be_2025.jp2` aus https://gdi.berlin.de/data/truedop_2025_sommer/atom/West.zip | dl-de/zero-2-0 | Bildflug 11./12.08.2025 | NDVI (Rot/Infrarot, auf 1 m gemittelt) für die Kronendach-Prüfung kleiner Teile; Kontrolle (Lagebild, Lagemessung, 3D-Kontrolle) |
| Poly Haven, Greg Zaal: „Teufelsberg Ground 1“ (https://polyhaven.com/a/teufelsberg_ground_1), „Teufelsberg Ground 2“ (https://polyhaven.com/a/teufelsberg_ground_2), „Teufelsberg Inner“ (https://polyhaven.com/a/teufelsberg_inner), „Teufelsberg Lookout“ (https://polyhaven.com/a/teufelsberg_lookout), „Teufelsberg Roof“ (https://polyhaven.com/a/teufelsberg_roof); Panoramen 8192 × 4096 (JPG, heruntergeladen vom Baustein Station in die Rohdaten, nicht im Repo) | CC0 | veröffentlicht Nov./Dez. 2017 | Graffiti-Band der drei Stationsstile, Wandbilder im Erdgeschoss und bemalte Innenwände des Hauptbaus (Ausschnitte siehe unten; Roof nur angesehen); Sichtvorlage für Wellblech, Verkleidung, Putz, Stützen |
| Wikimedia Commons, Kategorie „Teufelsberg listening station“ (Liste `commons.json` in den Rohdaten, nicht im Repo) | gemischt (CC0, CC BY, CC BY-SA) | – | nur angesehen (Farben, Wellblech des britischen Turms, dunkle Verkleidung der Flachbauten). Kein Bildinhalt übernommen |
| Wikimedia Commons, für den Hauptbau angesehen: Gunnar Klack, „2022-09-26-Teufelsberg-Abhoerstation-1“ bis „-4“ (https://commons.wikimedia.org/wiki/File:2022-09-26-Teufelsberg-Abhoerstation-1.jpg usw.); Trommelrevolver, „Etagen der Militäreinrichtung & Abhörstation Teufelsberg“ (2012); Sarahmirk, „Former Teufelsberg Listening Station“ (2017); Jedesto, „Teufelsberg Listening Station“ (2020) | CC BY-SA 4.0 | 2012–2022 | nur angesehen: Aufbau des Hauptbaus (geschlossenes Erdgeschoss, zwei offene Geschosse, Brüstung), Stützenraster rund 5 m, Farben, Schriftzug „STOP ☮ WAR“ auf dunkelblauer Brüstung (nachgemalt, siehe unten). Kein Bildinhalt übernommen |
| Berliner Fassadenstile `raster`, `rathaus`, `band` (`assets/fassaden`, siehe `QUELLEN-fassaden.md`) | eigene Arbeit | – | Siedlung am Nordrand (heller Putz), Ökowerk (Klinker), Sportanlagen und übrige Bauten im Raster. Bis 22.12. `altbau`/`stein`, seit 23.12. nicht mehr geladen |
| Schrift „Arial Rounded MT Bold“ (macOS, `/System/Library/Fonts/Supplemental`) | Systemschrift | – | nur als Pinselschrift in die Brüstung gemalt (Bild, keine Schriftdatei im Projekt) |

**Die Graffiti sind Werke Dritter** (Künstlerinnen und Künstler am Teufelsberg). Das Foto ist CC0, die abgebildeten Wandbilder sind es nicht unbedingt: **nur privat verwenden**, nicht veröffentlichen.

Graffiti-Ausschnitte (Ansicht 1500 × 1000 aus dem Panorama, Gier/Neigung/Bildwinkel in Grad, Ausschnitt relativ, Höhe im Modul vor dem Ausgleich auf 20 m Bandlänge):

| Stil | Panorama | Gier, Neigung, Winkel | Ausschnitt x0,y0,x1,y1 | Höhe |
|---|---|---|---|---|
| station_blech | ground_1 | −80, 8, 46 | 0 .03 .93 .52 | 3,2 m |
| station_blech | ground_2 (Wellblech am britischen Turm) | 108, 8, 46 | .38 .2 .56 .75 | 5,0 m |
| station_blech | ground_1 („Teufelsberg“) | −45, 8, 46 | .52 .02 .95 .76 | 4,4 m |
| station_blech | inner | −78, −6, 46 | 0 .12 .79 .86 | 2,8 m |
| station_beton | inner | −118, −6, 56 | 0 .2 1 .87 | 2,8 m |
| station_beton | ground_2 | −165, 4, 46 | .46 .3 .75 .5 | 2,8 m |
| station_beton | inner | 72, −4, 56 | 0 .27 .68 .66 | 2,3 m |
| station_putz | ground_2 | 160, 4, 46 | .25 .2 .88 .7 | 4,2 m |
| station_putz | ground_2 | −128, 4, 36 | .5 .33 .93 .6 | 2,6 m |
| station_putz | ground_1 | 8, 2, 40 | .3 .26 .72 .75 | 2,8 m |
| station_putz | ground_2 | 160, 4, 46 | 0 .2 .24 .72 | 3,4 m |

Gewählt wurden nur Stellen ohne Pflanzen, Autos oder Möbel davor. Die Stücke laufen als geschlossenes Band um (0,3 m Überblendung, auch über den Modulrand).

Hauptbau (`station_skelett_textur.py`, Ansicht 1500 × 1000): Wandbilder im Erdgeschoss je 4,5 m hoch ab 0,1 m über dem Bezug, sieben Stücke mit gleichen Lücken Mauerwerk (je 4,2 m) im 80-m-Modul, Kanten 0,06 m weich; nur auf Mauerwerk und Fugen, die Gitterstützen bleiben davor. Innenwände (Trennwände und Rückwand der offenen Geschosse) 2,6 m hoch, gedämpft (Trennwände 0,42, Rückwand 0,2 Anteil):

| Stil | Panorama | Gier, Neigung, Winkel | Ausschnitt x0,y0,x1,y1 | Höhe |
|---|---|---|---|---|
| station_wandbild | ground_1 | −95, 8, 46 | 0 .05 1 .64 | 4,5 m |
| station_wandbild | lookout | −158, −8, 64 | 0 .14 1 .95 | 4,5 m |
| station_wandbild | ground_1 | −62, 6, 46 | .52 .02 .88 .84 | 4,5 m |
| station_wandbild | inner | −140, −6, 60 | .04 .22 1 .86 | 4,5 m |
| station_wandbild | lookout | 152, −8, 64 | .4 .15 1 .9 | 4,5 m |
| station_wandbild | ground_2 | 172, 6, 40 | 0 .24 .6 .86 | 4,5 m |
| station_wandbild | ground_1 | −128, 8, 50 | .52 .14 1 .68 | 4,5 m |
| station_skelett (innen) | inner | 60, −4, 60 | .18 .3 1 .72 | 2,6 m |
| station_skelett (innen) | inner | −140, −6, 60 | .04 .3 .9 .8 | 2,6 m |
| station_skelett (innen) | inner | 10, −4, 60 | .25 .25 .75 .6 | 2,6 m |

### Gemessen und übernommen

- Grundrisse, Wand- und Dachgeometrie, Dachformen, Traufen und Firste: LoD2 unverändert (nur gekappt und verdeckte Wandteile entfernt, siehe unten).
- Turm-Zylinder `DEBE…U10EOy` (LoD2 bis NHN 171,7) ganz weggelassen (baut der Baustein Station). Sein Grundriss liegt ganz im Hauptbau; dessen Dach (y 101,16) deckt ihn. Dieses Stück Dach steht als eigener Knoten `dach__turmboden` im GLB.
- Kuppel-Zylinder flach gekappt (Höhen aus dem Auftrag, NHN): West `2aobdn` und Ost `RpQ1id` 133,3; britischer Turm `2S0Kvv` 127,9; kleine Kuppel `50003LxK` 123,2. Alle übrigen Teile mit Dachform 5000 („Mischform“) behalten ihr Dach.
- Wände ragen 0,5 m unter das Gelände (`hoehe.bin`), jede Wandecke trägt ihre Fußhöhe als `_SOCKEL` (am Boden = Gelände an der Ecke, sonst Unterkante des Wandstücks).
- Kollision wie Berlin (`[[x,z]…], yUnten, yOben` absolut), Unterkante am Gelände − 0,5 m.

### Nachempfunden (keine Messung)

- Die drei Stationsstile als Fassadenmodul 20 × 20 m: `station_beton` (Schaltafeln 2,5 × 1,25 m, Stützen und Deckenbänder alle 4 m, Kabeltrasse, Rohre, Lüftungsgitter, Stahltür), `station_blech` (Trapezblech, Rippen 0,25 m, drei Tafelreihen, Beulen, Schrauben, Wassernasen, vier fehlende Tafeln mit rostiger Unterkonstruktion), `station_putz` (heller Putz, Sockel, Abplatzungen mit Ziegel, zwei zugemauerte Fenster, vergittertes Fenster, Stahltür, Fallrohr). Lage von Türen und Fenstern frei gewählt.
- **Hauptbau** (Teil `bWqZ2w` des Gebäudes `50003TaW`, Grundriss 1559 m², Umfang 191,1 m, 14 Wände, Oberkante y 101,16 = 17,4 m über dem Bezug 83,77): `gebaeude_bauen.py` teilt jedes Wandstück bei Bezug + 5,0 m. Darunter `station_wandbild` (Erdgeschoss geschlossen, Mauerwerk mit großen Wandbildern über die ganze Höhe), darüber `station_skelett` (Modul beginnt bei Bezug + 5 m). u läuft durchgehend um den Grundriss (alle 14 Wände in Ringrichtung, Naht an der Ecke x −49,7 z −137,7), damit gehen Stützen, Brüstung und Wandbilder um die Ecken weiter. Wände und Kollision bleiben geschlossen (kein Innenflug); die offenen Geschosse sind nur gemalt.
- `station_skelett` (Blender-Modul 20 × 17,5 m, 13 m tief, als 40-m-Streifen verwendet): Decken bei 4,7–5,3, 9,9–10,4 und 14,95–15,35 m mit schmutziger Stirnkante, rostroter Randträger, Hauptträger mit Kreuzverbänden, Innenstützen, dunkle Rückwand, bunt bemalte Trennwände, Schutt, Geländer 1,1 m (Pfosten 1,25 m, Stäbe 0,11 m), Gitterstützen alle 5 m (rostrote Gurte, helle Sprossen alle 0,32 m), Brüstung 15,35–17,25 m dunkelblau, Abdeckung bis 17,4 m. Licht gebacken (Himmel, 256 Proben), Inneres dunkel mit Verdeckung. Schrift auf der Brüstung je 40 m nachgemalt: „STOP ☮ WAR“ 1,15 m hoch, dazu „CBK“, „FUN“, „TEUFELSBERG“, „ANY TIME“ (rot) mit Pinselrauschen. Wasser- und Rostläufer, Algen, Spritzschmutz mit 40 m Periode.
- `station_wandbild`: dieselben Kanäle, Erdgeschoss 0–5 m, rosa-graue Blocksteine (0,49 × 0,245 m), Stützen wie oben, sieben Wandbilder (Tabelle oben) im 80-m-Modul; am Hauptbau (191 m Umfang) kommt jedes Bild zwei- bis dreimal vor, nie zweimal auf derselben Seite hintereinander.
- Zuordnung der Stile zu den übrigen Stationsteilen nach Luftbild und Fotos: Beton = übrige Teile des Gebäudes `50003TaW` und `50003EXf`; Blech = britischer Turm `2S0Kvv`, kleine Kuppel `50003LxK`, `50003Vwa`, Flachbauten `3mX8bd` und `bj0fKQ`; Putz = `50003R0E`, `500039hM`, `50003C8V`, Teile `zdebyW` und `9G5GrJ`.
- Hausfarben (COLOR_0, wirken nur auf raue Flächen): Flachbauten `3mX8bd`/`bj0fKQ` dunkel blaugrau (0,16 0,22 0,36 bzw. 0,17 0,23 0,37), kleine Kuppel magenta (0,86 0,34 0,62), `50003Vwa` grau (0,8 0,8 0,78), britischer Turm silbern (1,02 1,03 1,05). Graffiti haben Rauheit 0,42 und bleiben ungetönt.
- Attika 0,4 m hoch, 0,25 m breit auf flachen Stationsdächern ab 60 m² (nicht auf gekappten Teilen).
- Übrige Gebäude (seit 23.12., Prüfung A9): Wohnbauten, Nebengebäude und Kleinstbauten Berliner `raster` (heller Putz, acht helle Zieltöne, sRGB-Mittel 0,78 bis 0,87, statt der Altbau-Fassaden), große Flachbauten über 400 m² `band`, sonstige Funktionen `raster` (75 %) oder `rathaus` (Klinker, 25 %). Ökowerk am Teufelssee (ehemaliges Wasserwerk, Funktion 2111, Gebäude `50003MbD`, `50003LdC`, `50003Jyt` und die Nebenbauten `50003MYc`, `50003EAs`, `50003Fm5`) immer `rathaus` (Klinker, Tönung 0,88–1,04). Die Rettungsstation `50003Aip` am Ostufer (61 m², LoD2 27,4 m) war schon vorher auf 3,5 m gestaucht (Kronendach) und ist jetzt `raster` statt rosa Altbau.
- **Kleine Teile unter Kronendach:** Bei Teilen unter 150 m² und mehr als 6 m Höhe außerhalb der Station stammt die LoD2-Höhe oft vom Laub darüber (im Luftbild ist kein Dach zu sehen, Beispiele bis 27 m hohe „Schuppen“). Liegt der Laubanteil im Grundriss (NDVI > 0,25) bei mindestens 85 %, oder bei mindestens 70 % und mehr als 14 m Höhe, wird das Teil auf 3,5 m über seinem Boden gestaucht (Dachform bleibt). Das betrifft 94 Teile (vorher 6,1 bis 27,4 m). Die Schwellen sind an Luftbild-Ausschnitten gewählt: Bei 60 bis 66 % Laub standen echte, teils überwachsene Häuser.

### Prüfwerte (23.12.2026)

| Wert | |
|---|---|
| LoD2 gelesen | 1159 Teile in 628 Gebäuden (davon 1158 im GLB, Turm weggelassen) |
| `gebaeude.glb` | 32 551 Dreiecke, 51 025 Ecken, 83 Knoten, 1,82 MB (vorher 32 524 / 50 970 / 94 / 1,84 MB); Stile je Teil `raster` 1089, `rathaus` 24, `station_putz` 19, `band` 14, `station_beton` 6, `station_blech` 5, Hauptbau 1 Teil (`station_skelett` + `station_wandbild`); Gebäude: `raster` 611, `rathaus` 9 (6 Ökowerk), `band` 3 |
| Wände | 24 844 Dreiecke, 2415 Wandstücke bis unter das Gelände verlängert, 986 ganz verdeckte Wandstücke entfernt, Hauptbau 14 Wände in Ringrichtung; Fuß überall unter dem Gelände, an 547 von 50 970 Ecken mehr als 3 m tief (Hang, LoD2-Boden unter dem DGM), unsichtbar |
| Dächer | 7662 Dreiecke + 49 im Knoten `dach__turmboden`; Dachtextur `fein` für 15 Gebäude, `karte` für 613 |
| `kollision.json` | 3528 Prismen, 0,29 MB, alle gültig (≥ 3 Ecken, yOben > yUnten), y 0,9 bis 102,7 |
| Lage gegen Luftbild | Kantenkorrelation Grundrisse gegen TrueDOP (Station, 0,2 m Schritte, ± 3 m): Versatz dx 0,0 m, dz 0,0 m. Gegenprobe: um ± 1 m verschobene Grundrisse werden mit genau ∓ 1,0 m erkannt |
| Laden wie im Spiel | `GLTFLoader` aus three 0.180 lädt das GLB ohne Fehler; alle Wände haben `_sockel`, `color` (RGBA), `uv`; alle Knoten `extras.boden` |
| Fassaden | 3 Stile × 3 Bilder 1024², JPG zusammen 2,2 MB; ASTC: Farbe 1,37 MB, Normale/ORM je 0,34 MB, zusammen 6,2 MB Grafikspeicher. Neu: `station_skelett` 2048 × 640 (JPG 0,97 MB, ASTC 1,75 + 0,44 + 0,44 MB), `station_wandbild` 4096 × 256 (JPG 0,83 MB, ASTC 1,40 + 0,35 + 0,35 MB); `fassaden.json` um beide ergänzt (40 × 12,5 m, 8 Achsen; 80 × 5 m, 16 Achsen). `karte.json` → `stile`: station_beton, station_blech, station_putz, station_skelett, station_wandbild, band, raster, rathaus |
| Im Spiel (23.12., eigene Kopie, `npm run build:iphone`, Chrome über die Sperre) | Teufelsberg 65,0 MB je Karte (Basis ohne Änderung 63,2 MB, Grenze 80). 15 Blicke (01, 03, 11, 12, Hauptbau aus 12 und 25 m und in Augenhöhe, Plateau rundum aus 30 m, Ökowerk, Siedlung): keine Platzhalter, keine Konsolenfehler, 65–158 Aufrufe, höchstens 1,30 Mio. Dreiecke. Gleiche Blicke auf der Basis: 01 98 statt 89 Aufrufe, Siedlung 76 statt 65 (weniger Stile je Kachel). `texturMB` 1535 gegen 1531 auf der Basis (der hohe Wert besteht schon ohne diese Änderung) |
| Berlin | `test/berlin_gleich.cjs` Basis gegen eigene Kopie: BERLIN GLEICH an 20 Punkten (Mittel 0,0000) |
| `test/teufelsberg.cjs` (Auswahl, eigene Kopie) | OK: laedt_ohne_fehler (1,7 s), keine_platzhalter, startpunkte_frei, aufprall (Wand = Gebäude), dateien_im_budget (65,0 MB), innenflug (312 Bahnpunkte, 0 Treffer). budget_raster: 179 Aufrufe, 1,33 Mio. Dreiecke, aber 1535 MB Textur über der Grenze 400; die Basis ohne diese Änderung misst in denselben Blicken 1531 MB (ASTC vorhanden, 38 gepackte Bilder), der Überhang stammt nicht aus den Gebäuden |
| Wandrichtung | u läuft von außen gesehen nach rechts (Schrift in den Graffiti nicht gespiegelt, in `gebaeude_3d_ost_hang.jpg` geprüft; am Hauptbau Brüstungsschrift im Spiel lesbar, `gebaeude_hauptbau_nordwest_12m.jpg`) |

Kontrollbilder in `docs/kontrolle-teufelsberg/` (nicht im Repo), neu am 23.12. aus dem Spiel: `gebaeude_hauptbau_blick01_plateau.jpg`, `gebaeude_hauptbau_blick12_hauptdach.jpg`, `gebaeude_hauptbau_nordwest_12m.jpg`, `gebaeude_hauptbau_suedwest_25m.jpg`, `gebaeude_hauptbau_eg_augenhoehe.jpg`, `gebaeude_plateau_rundum_30m.jpg` (vier Richtungen), `gebaeude_hauptbau_texturen.jpg` (beide neuen Farbbilder), `gebaeude_oekowerk_30m.jpg`, `gebaeude_oekowerk_ost_20m.jpg`, `gebaeude_siedlung_12m.jpg`, `gebaeude_siedlung_60m.jpg`. Stand 22.12. (vor der Nachbesserung: Hauptbau noch `station_beton`, Siedlung `altbau`/`stein`): `gebaeude_lage_station.jpg` (Grundrisse je Stil, gekappte Teile, Turm, Radom-Kugeln über dem Luftbild, gemessener Versatz), `gebaeude_lage_raster.jpg` (alle Gebäude, Kartenrand, Feinbereich), `gebaeude_stil_station_beton.jpg`, `gebaeude_stil_station_blech_silber.jpg`, `gebaeude_stil_station_blech_blau.jpg`, `gebaeude_stil_station_putz.jpg`, `gebaeude_3d_schraeg_suedost.jpg`, `gebaeude_3d_ost_hang.jpg`, `gebaeude_3d_brit_hof.jpg`, `gebaeude_3d_hang_nord.jpg`.

### Grenzen

- Das Graffiti-Band der drei alten Stationsstile wiederholt sich alle 20 m; an langen Wänden (Flachbauten) ist dasselbe Stück zwei- bis dreimal zu sehen. Der Shader verschiebt das Modul je Gebäude um ganze Achsen. Am Hauptbau gilt das nicht mehr (80-m-Modul, sieben Wandbilder).
- Hauptbau: Die offenen Geschosse sind gemalt (kein echter Raum, aus der Nähe flach, keine Parallaxe), die Schrift wiederholt sich alle 40 m (fünfmal rundum; im Foto steht „STOP ☮ WAR“ am Südwestgiebel). Das Wandbild über die ganze Giebelhöhe (Foto 2022, Südwestgiebel) ist nicht nachgebaut. Die Brüstung ist rundum dunkelblau; im Foto 2022 („Abhoerstation-2“) ist sie an der Längsseite hell mit Graffiti. Die Wandbilder sind Werke Dritter: nur privat.
- `berlin.js` kennt für `station_skelett` und `station_wandbild` keine Kartenfarbe (`KARTENSTIL`), ohne Bilder gilt die allgemeine Ersatzfarbe.
- Kleingartenlauben (Kolonie südöstlich) stehen nicht im LoD2 und fehlen.
- Die Kronendach-Stauchung ist eine Schätzung: Teile mit 60 bis 70 % Laub (teils echte Häuser, teils Schuppen) bleiben wie im LoD2.

## Baustein Station: Radome, Turm, Treppenhaus, Kuppelraum

Gilt für `assets/teufelsberg/station/` (radome.glb, turm.glb, dach.glb, kugeln.json, turm_kollision.json, station.json, radom_*.jpg, turm_*.jpg). Skripte: `tools/station/` (gemein.py, radom.py, turm.py, kontrolle.py, pruefen.py, oeffnungen_pruefen.py, lod2_dump.py). Zwischenstände nur auf dem Mac mini (nicht im Repo).

### Maße (amtlich, dl-de/zero-2-0)

| Quelle | Lizenz | genutzt für |
|---|---|---|
| Geoportal Berlin, DOM1 (Laser Nov/Dez 2025), aufbereitet in `zwischen/kuppeln.json` | Datenlizenz Deutschland – Zero 2.0 | Mitte, Radius und Scheitel der Radome (Kugel angepasst, Rest 2–20 cm) |
| Geoportal Berlin, LoD2 (Kachel 380_5817, Gebäude DEBE04YY50003TaW) | Datenlizenz Deutschland – Zero 2.0 | Turmradius 8,34 m (Teil U10EOy), Hauptdach y 101,16 und Dachumriss (Teil TJbWqZ2w) für den Holzzaun |

### Fotos vom Ort

| Datei | Urheber, Datum | Lizenz | genutzt für |
|---|---|---|---|
| Poly Haven `teufelsberg_lookout` (8K, getontes JPG), https://polyhaven.com/a/teufelsberg_lookout | Greg Zaal, 06.11.2016 | CC0 | auf Kern, Boden, Decke, Brüstung und Planen der Etage 1 projiziert; Aufnahmepunkt und Drehung in `station.json` |
| Poly Haven `teufelsberg_roof` (8K, getontes JPG), https://polyhaven.com/a/teufelsberg_roof | Greg Zaal, 06.11.2016 | CC0 | Graffiti-Farbschicht der Ostkuppel (auf alle Kuppeln verteilt), Kernwände der Dachebene (Flagge, Totenkopf), Außenband des Turms, Holzzaun; gemessen: Geschosshöhen, Abstand der Fassadenpfosten (10,3 Grad → 35 Pfosten), auskragende erste Decke ohne Pfosten auf der Dachebene |
| Poly Haven `teufelsberg_inner`, `_ground_1`, `_ground_2` | Greg Zaal, 06.11.2016 | CC0 | nur angesehen: zeigen die Halle im Hauptgebäude, dessen Außenwände und den Hof (Baustein Gebäude), keine Flächen der Station |
| Commons „Solitary radome at Field Station Berlin at Teufelsberg – May 2025“ | LR.127, 27.05.2025 | CC BY 4.0 | nur angesehen: Frequenz des geodätischen Netzes (~10 Knotenreihen bis zum Äquator → Ikosaeder-Frequenz 6), Sockelring, Schäden unten |
| Commons „Geodesic (7402543426)“ | Michael Day, 31.05.2012 | CC BY 2.0 | nur angesehen: unregelmäßige Panele (Knoten leicht verrückt) |
| Commons „Graffiti dome (Unsplash)“ | Samuel Zeller, 23.07.2016 | CC0 | nur angesehen |
| Commons „Die Kuppel auf dem Teufelsberg – 52927976898“ | Werner Wilmes, 11.03.2016 | CC BY 2.0 | nur angesehen: Zellmuster der Turmkuppel gezählt (~8 Zellen über die sichtbare Hälfte, ~17 am Umfang → Goldberg-Netz GP(3,0)), Kuppel ohne Loch, dunkler matter Ring darunter, Fransen der Außenbänder |
| Commons „Etagen der Militäreinrichtung & Abhörstation Teufelsberg“ | Trommelrevolver, 17.05.2012 | CC BY-SA 4.0 | nur angesehen (offene Etagen) |
| Commons „Lift Teufelsberg Radargebäude DenisApel“ | Denis Apel, 08.03.2008 | CC BY-SA 2.0 de | nur angesehen (Aufzugsschacht) |
| Commons „Berlin Teufelsberg NSA Field Station, look down from big tower – panoramio“ | mlaiacker, 2004 | CC BY-SA 3.0 | nur angesehen |
| Commons „2022-09-26-Teufelsberg-Abhoerstation-1…4“ | Gunnar Klack, 26.09.2022 | CC BY-SA 4.0 | nur angesehen: Sechs-/Fünfeckmuster der Turmkuppel bestätigt, Kuppel weitgehend heil; Dachkuppeln mit Dreiecksnetz |
| Commons „Listening station dome – Teufelsberg“, „Former Teufelsberg Listening Station“ | Sarahmirk, 07.04.2017 | CC BY-SA 4.0 | nur angesehen |
| Commons „Teufelsberg Listening Station“ | Jedesto, 06.08.2020 | CC BY-SA 4.0 | nur angesehen |

In den Texturen stecken nur die beiden CC0-Panoramen. Die Commons-Fotos dienten nur als Vorlage für Form und Maß und sind nicht im Spiel.

**Graffiti sind Werke Dritter.** Sie sind über die CC0-Fotos ins Spiel gekommen; privat in Ordnung, vor einer Weitergabe der App ersetzen.

### Radome: Öffnungen und Prüfung (Stand 23.12.2026)

Jede sichtbar offene Stelle steht nach Vertrag F1 in `kugeln.json` unter `oeffnungen` (konvexe sphärische Vielecke = ganzes Feld zwischen den Streben bzw. Fugen), `rand_m` 0,08. Fehlende Bahn: Feld ganz offen, am Rand ein durchgehender Membranstreifen bis rand_m + 1,2 cm, einzelne Fransen bis rand_m + 7 cm (also nie Membran dort, wo die Drohne offen hat: 0,155 + rand_m = 0,235 m). Halb gerissene Bahnen sind zu (Schlitze ≤ 0,12 m). Kegel (`loecher`) nur noch an der Turmkuppel (Einflugloch, für `station.json`).

Strahltest `tools/station/oeffnungen_pruefen.py` (10 Mio. Fibonacci-Strahlen auf `radome.glb`, Stufe nah, Drohne r = 0,155 m, gezählt ab 0,35 m über der Unterkante). A = Drohne passt sichtbar durch, Kollision zu; B = Kollision offen, Strahl trifft Membran. Punktsonde = Anteil der Hülle, den eine Sonde ohne Ausdehnung offen fände, obwohl Membran sichtbar ist (Fransensaum; Maß wie `radom_sichtbar_gleich`).

| Kuppel | Öffnungen | sichtbar offen | Kollision offen | A | B | Punktsonde |
|---|---|---|---|---|---|---|
| Turm | 3 + 1 Kegel | 20,5 m² | 17,4 m² | 0 | 0 | 0,06 % |
| West | 40 | 31,6 m² | 13,3 m² | 0 | 0 | 0,45 % |
| Ost | 61 | 50,9 m² | 22,6 m² | 0 | 0 | 0,71 % |
| Britischer Turm | 42 | 28,9 m² | 11,6 m² | 0 | 0 | 0,52 % |
| klein | 8 | 2,2 m² | 0,4 m² | 0 | 0 | 0,49 % |

`test/teufelsberg.cjs` auf eigener Kopie (Mac mini): radom_sichtbar_gleich OK (unsichtbare Wand 0 überall; Loch im Aufprall 2/4/10/5/6 von 1368, Grenze 1 %), innenflug, aufprall, kugel_oeffnung OK, dateien_im_budget 64,4 MB. `tools/station/pruefen.py` ALLES OK (Kuppelloch Ø 3,65 m, Mitte 3,9 m über dem Kuppelboden). Kontrollbilder: `docs/kontrolle-teufelsberg/station_*.jpg` (nicht im Repo; Foto-Vergleich, Spielansichten 02/03/05/12/14, Öffnungskarten Turm/Ost).

### Nicht echt (nachempfunden oder geschätzt)

- **Treppenhaus und Aufzug im Kern**: Lage, Laufrichtung, Podeste, Türen und der offene Schacht (2,1 × 2,1 m) sind nach den Vorgaben gebaut (gegenläufige Treppe, Auge 0,9 m, Lauf 1,35 m, 14 Steigungen je Lauf), nicht nach Plänen. Die Innenwände tragen Kopien der sichtbaren Kerngraffiti.
- **Kern**: quadratisch 6,4 m mit Flächen nach 60/150/240/330 Grad, aus den Panoramen geschätzt (Breite ±0,5 m, Drehung ±5 Grad).
- **Geschosshöhen**: 5 gleiche Geschosse (5,21 m) aus den Deckenkanten im Panorama `teufelsberg_roof` (Messung 106,1/111,4/116,5/121,8/126,9, Abweichung ≤ 0,3 m). Kuppelboden y 127,2 daraus abgeleitet.
- **Turmachse** = Kugelmitte der Turmkuppel aus dem Laser (−38,74/−135,47); die LoD2-Grundrissmitte liegt 0,66 m daneben.
- **Fassadenpfosten**: 35 Stück je Geschoss, aus beiden Panoramen gemessen (roof: Abstand in der Bildmitte; lookout: 14 sichtbare Pfosten, Restfehler 0,5 Grad, ein Pfosten fehlt dort im Foto). Phase ±2 Grad.
- **Kragkonsolen** unter der ersten Decke an den vier Kernecken: Lage nach dem Foto roof, Form geschätzt.
- **Außenbänder** (weiße Fassadenmembran): hängen nach dem Foto roof von jeder Deckenkante 1,4–2,9 m herab, unter der ersten Decke keins, vor Etage 1 Richtung 300–360 Grad keins (Foto lookout); Rissränder zufällig.
- **Brüstung**: 0,8 m Beton mit Handlauf (innen Bretter und Graffiti aus dem Foto lookout, außen schlichter Beton); im Foto roof wirkt sie auf der Südostseite offener.
- **Turmradius**: LoD2 8,34 m; das Foto roof passt eher zu ~7,9 m (Turm im Bild ~5 % schmaler) – nicht angepasst.
- **Unterzüge, Randbalken, Planen innen**: Form nach den Fotos, Zahl und Lage geschätzt; Planen und Fetzen zufällig verteilt.
- **Aufnahmepunkt lookout**: 5,4 m von der Turmachse Richtung 330 Grad, 1,4 m über Etage 1 (GPS ±5 m; aus Kernwand und Pfosten eingepasst, die beiden Hinweise widersprechen sich um ~0,5 m).
- **Turmkuppel-Netz**: Goldberg-Polyeder GP(3,0) mit 92 Zellen (80 Sechsecke, 12 Fünfecke), Frequenz aus den Fotos 2016/2022 gezählt (±1 Stufe; GP(4,0) mit 162 Zellen wäre feiner). Lage der Fünfecke und Drehung des Netzes geschätzt. Fugen als schmale Rippe außen, Flansch innen.
- **Kuppelschäden**: Auf den Fotos 2016 und 2022 hat die Turmkuppel kein sichtbares Loch. Das Einflugloch ist für den Innenflug erfunden: Dreieck über drei Zellen um eine Netzecke, Ränder durch die Fugenenden, Richtung 150 Grad (zum Hauptdach), für die Drohne Ø 3,65 m (Inkreis), sichtbar 4,1 m, Mitte 3,9 m über dem Kuppelboden. Dazu zwei kleine Risse (Richtung 95 und 215 Grad, 0,6–1,5 m), ebenfalls erfunden. Dachkuppeln und Britischer Turm: fehlende Bahnen vor allem unten (Fotos 2016/2025), Lage zufällig (Ostkuppel im sichtbaren Teil nach den dunklen Stellen im Foto), Ostkuppel stark, Westkuppel und Britischer Turm mittel, kleine Kuppel wenig. Halb gerissene Bahnen bleiben zu und haben nur schmale Schlitze (≤ 0,12 m). Die Fransen sind wegen der Kollision nur ein schmaler Saum (siehe unten). Die echten Löcher sind 2016 andere als heute.
- **Innenseite der Membran**: eigenes Atlasfeld (px 620–1400 × 1830–2040) mit Flecken, Wasserrändern und Laufspuren, über die Eckenfarbe abgedunkelt (Turm 0,85, übrige Kuppeln 0,45; Turm bis zum Abschluss am 23.12. 0,68, der Kuppelraum war damit fast schwarz). Das Spiel muss sie nicht mehr selbst abdunkeln.
- **Kuppelring und Schmutzfahnen**: Ring unter der Turmkuppel dunkel und matt (Eckenfarbe 0,50/0,46/0,41, Rauheit ≥ 0,93, kein Metall), nach den Fotos 2016/2022. Regen- und Schmutzfahnen unter Ringen, Brüstungen, Bändern und am Sockel der Kuppeln: Lage und Stärke zufällig.
- **Graffiti auf verdeckten Flächen** (Rückseiten, andere Etagen, Rest der Kuppeln) sind versetzte Kopien der sichtbaren Graffiti.
- **Holzzaun**: Verlauf 1,5 m innerhalb der LoD2-Dachkante geschätzt (im Panorama steht die Kamera 1 m davor), Höhe 1,15 m.

## Baustein Wald

Gilt für `assets/wald/**` (wald.glb, wald.json, impostor.webp, impostor_normal.webp), `assets/teufelsberg/baeume.json` und die Bilder `docs/kontrolle-teufelsberg/wald_*` (nicht im Repo).
Koordinaten wie `daten/teufelsberg/umrechnung.py`: x = E − 380600, z = 5817750 − N, y = NHN − 30,6, Gitternord, keine Drehung.
Berlins Bäume (`assets/baeume/*`) sind unverändert (sha256 vor und nach der Arbeit gleich, siehe Prüfwerte).

Ergänzt in der Nacht zum 23.12.2026 (Abschnitt „Ergänzung 23.12.“ unten): Waldatlas fürs Spiel (A8), Unterholz (A1), Wald über den Rasterrand bis ±1400 m (A2), Altkiefer mit Schirmkrone (A10). `baeume.json` hat seitdem elf Arten und für den Ring ein 7. Feld (Fußhöhe y, VERTRAG F2, nicht im Repo).

### Skripte (laufen auf dem Mac mini in den Rohdaten, nicht im Repo; Aufruf steht jeweils im Kopf)

Reihenfolge: `wald_blatt` → `wald_arten` → `wald_berlin_lesen` → `wald_impostor impostor` → `wald_atlas` → `wald_standorte` → `wald_ergaenzen` → `wald_kontrolle_unterholz` → `wald_impostor ansicht` → `wald_kontrolle fotos` → `wald_kontrolle` → `wald_blick`. `wald_standorte` schreibt `wald/out/baeume.json` (sieben Arten, nur Raster), `wald_ergaenzen` macht daraus die ausgelieferte `baeume.json`.

| Skript | Aufgabe |
|---|---|
| `tools/baeume/wald_blatt.py` (Blender) | Blatt- und Nadelkarten je Art, zwei Varianten (Eiche gelappt, Birke dreieckig doppelt gesägt, Pappel dreieckig mit langem Stiel, Robinie gefiedert, Kiefer Nadelbüschel) |
| `tools/baeume/wald_arten.py` | Astgerüst (Space Colonization wie `tools/baeume`), Holz, Laub, Textur-Atlas, LOD `nah`/`mittel`, `wald.glb` (PNG), `info.json` (Kronenbreite und Kronenansatz der Modelle). Prüft die Dreiecksgrenzen. |
| `tools/baeume/wald_berlin_lesen.py` | liest `ahorn_*` und `linde_*` samt Atlas aus Berlins `assets/baeume/baeume.glb` (nur lesen) für die Impostoren |
| `tools/baeume/wald_impostor.py` (Blender) | `impostor`: 11 Arten × 16 Ansichten (Farbe + Normale; seit 23.12. Stämme dunkler und schmaler, Kiefernnormalen flacher); `ansicht`: Einzelbaum je Art für den Fotovergleich |
| `tools/baeume/wald_atlas.py` | Impostor-Atlas 2048 × 5632 (seit 23.12., vorher 2048 × 3584) als WebP, Kronenlöcher gefüllt, Farbe in leere Flächen ausgeweitet; `wald.glb` mit WebP-Textur (`EXT_texture_webp` wie Berlin), `wald.json` |
| `daten/teufelsberg/wald_standorte.py` | Baumstandorte, Höhe, Kronendurchmesser, Art, Kronenansatz → `baeume.json`, `statistik.json` |
| `daten/teufelsberg/wald_ergaenzen.py` | (23.12.) Kronenansatz aus den neuen Modellen, hohe Kiefern → `altkiefer`, Unterholz (`strauch`, `jungbaum`, `farn`) aus Kronenlücken und Waldrändern, Ring 1024–1400 m mit Fußhöhe → `baeume.json`, `ring.json`, `statistik_wf7.json` |
| `daten/teufelsberg/wald_kontrolle_unterholz.py` | (23.12.) Kontrollbilder `wald_unterholz*.jpg` und `wald_ring.jpg` |
| `daten/teufelsberg/wald_kontrolle.py` | Kontrollbilder; Modus `fotos` holt Vergleichsfotos von Commons |
| `tools/baeume/wald_blick.py` (Blender) | Waldansichten aus den echten Daten (DGM1 + Luftbild + alle Bäume mit derselben Breitenregel wie das Spiel) |

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Geoportal Berlin, DOM1 (Laser), https://gdi.berlin.de/data/dom/atom/ (aufbereitet in `zwischen/hoehen.npz`) | dl-de/zero-2-0 | Befliegung 11/12 2025 | Kronenhöhenmodell DOM1 − DGM1: Spitzen, Höhe, Kronendurchmesser |
| Geoportal Berlin, DGM1 (Laser), https://gdi.berlin.de/data/dgm1/atom/ | dl-de/zero-2-0 | 11/12 2025 | Gelände für das Kronenhöhenmodell, Gelände der Waldansichten |
| Geoportal Berlin, bDOM (Bildflug), https://gdi.berlin.de/data/bdom/atom/ | dl-de/zero-2-0 | Bildflug März 2026 | Nadel/Laub je Baum: Im März sind Laubkronen kahl, der Bildabgleich findet dort fast nur den Boden. Verhältnis (bDOM − DGM) / Höhe: reine Kiefernbestände Median 0,94, Laubbestände 0,16 |
| Geoportal Berlin, TrueDOP Sommer 2025, 20 cm RGBI, `dop20rgbi_33_*_2_be_2025.jp2`, https://gdi.berlin.de/data/truedop_2025_sommer/atom/West.zip | dl-de/zero-2-0 | Bildflug 11./12.08.2025 | NDVI > 0,10 (auf 1 m gemittelt) = Vegetation; Kontrollbilder; Boden der Waldansichten |
| Geoportal Berlin, LoD2, `LoD2_*.zip`, https://gdi.berlin.de/data/a_lod2/atom/ | dl-de/zero-2-0 | 03/2026 | Gebäudegrundrisse (GroundSurface, sonst Hülle des Teils) + 2 m frei von Bäumen |
| Umweltatlas Berlin, Forstbetriebskarte 2014 („Alters- und Bestandesstruktur der Wälder“), WFS https://gdi.berlin.de/services/wfs/ua_forstbetriebskarte_2014, Ebene `c_hauptbaumarten` (125 Flächen im Raster, 94 mit Baumarten) | dl-de/zero-2-0 | Forsteinrichtung 2014, abgerufen 22.12.2026 | Baumarten je Bestand mit Mischanteil, Brusthöhendurchmesser und Höhe für Oberstand, Unterstand, zweite Schicht und Überhälter. `a_mischbaumarten` abgerufen, aber nicht genutzt (nur Verwaltungsschlüssel) |
| OpenStreetMap-Mitwirkende, API 0.6 `map` in vier Teilen über dem Rasterbereich | ODbL 1.0 | abgerufen 22.12.2026 | Wege (`highway`, Puffer je Typ) und Wasserflächen frei von Bäumen |
| `assets/teufelsberg/boden/gelaende.json` (Baustein Boden, Teufelssee aus ALKIS) | dl-de/zero-2-0 | 22.12.2026 | Teufelssee frei von Bäumen (Seefläche 32.425 m²) |
| Poly Haven: `pine_bark`, `jolcham_oak_bark_01`, `bark_willow_02`, `bark_brown_02` (je 1k, nur Farbe), https://polyhaven.com/textures | CC0 | – | Rinde Kiefer, Eiche, Robinie, Pappel (Birke: eigene Rinde, berechnet) |
| Berlins `assets/baeume/baeume.glb` (`ahorn_nah/_mittel`, `linde_nah/_mittel`, Atlas), siehe `QUELLEN-baeume-himmel.md` | eigene Arbeit | unverändert | Ahorn und Linde: Modelle bleiben in `baeume.glb`, ihre Impostoren stehen zusätzlich im Waldatlas |
| `assets/himmel/umgebung.hdr` (nur gelesen), siehe `QUELLEN-baeume-himmel.md` | – | – | Himmelslicht der Impostoren und Ansichten |

Vergleichsfotos (nur in `wald_arten.jpg`, nicht im Spiel), Wikimedia Commons:

| Art | Datei | Urheber | Lizenz |
|---|---|---|---|
| Kiefer | [Mushroom collector in a forest, south of Berlin in Brandenburg, 2012-10-21 140012.jpg](https://commons.wikimedia.org/wiki/File:Mushroom_collector_in_a_forest,_south_of_Berlin_in_Brandenburg,_2012-10-21_140012.jpg) | onnola | CC BY-SA 2.0 |
| Eiche | [ID 267601 Eiche 294A7217 St Peter Kammersberg.jpg](https://commons.wikimedia.org/wiki/File:ID_267601_Eiche_294A7217_St_Peter_Kammersberg.jpg) | Christian Pirkl | CC BY-SA 4.0 |
| Birke | [Moscow - 2026 - Betula in Kolomenskoe (panorama).jpg](https://commons.wikimedia.org/wiki/File:Moscow_-_2026_-_Betula_in_Kolomenskoe_(panorama).jpg) | Юрий Д.К. | CC BY 4.0 |
| Robinie | [Friedhof Rumbg Robinie Berlin-Frf-2014 1471-1351-120.jpg](https://commons.wikimedia.org/wiki/File:Friedhof_Rumbg_Robinie_Berlin-Frf-2014_1471-1351-120.jpg) | Lotse | CC BY-SA 3.0 |
| Pappel | [MD.CR.Măgdăcești - 7 plopi de Canada - jun 2017 - 02.jpg](https://commons.wikimedia.org/wiki/File:MD.CR.M%C4%83gd%C4%83ce%C8%99ti_-_7_plopi_de_Canada_-_jun_2017_-_02.jpg) | Gikü | CC0 |
| Ahorn | [Acer platanoides 15-p.bot-a.platanoides-077.jpg](https://commons.wikimedia.org/wiki/File:Acer_platanoides_15-p.bot-a.platanoides-077.jpg) | Gilles Ayotte | CC BY-SA 4.0 |
| Linde | [Moscow - 2025 - Kremlin Embankment3.jpg](https://commons.wikimedia.org/wiki/File:Moscow_-_2025_-_Kremlin_Embankment3.jpg) | Юрий Д.К. | CC BY 4.0 |

Heruntergeladen mit generischem User-Agent `drift-recherche/1.0`; Rohdaten nur auf dem Mac mini (nicht im Repo).

### Verarbeitung

- **Standorte:** Kronenhöhenmodell DOM1 − DGM1 (1 m), Gauß σ 1 m. Spitzen = lokale Maxima mit Scheibenfenster 3/5/7/9 m für die Höhenklassen 4–10/10–18/18–26/über 26 m. Krone je Spitze per Wasserscheide (über 2 m); zur Krone zählen Zellen über halber Baumhöhe und höchstens 0,5 h von der Spitze. Kronendurchmesser D = 2·√(Fläche/π), begrenzt auf max(1,5 m; 0,18 h) bis min(0,85 h + 2 m; 24 m). Höhe = Maximum des ungeglätteten Modells im 3 × 3-Fenster, höchstens geglättet + 3 m.
- **Frei:** kein Baum ohne Vegetation im Sommerbild, in LoD2-Grundrissen + 2 m, auf Wasser. Spitzen auf Wegen werden bis 3 m an den nächsten freien Punkt geschoben, sonst entfällt der Baum. Gegenprobe am fertigen Stammfuß: entfällt im Seeumriss + 0,5 m und auf befestigter Fläche der Belagskarte des Bausteins Boden (`maske`, R > 0,5).
- **Art:** Je Baum gewichtete Wahl aus dem Bestand der Forstbetriebskarte: Mischanteil × Schichtgewicht (Oberstand 1,0, zweite Schicht 0,30, Unterstand 0,12, Überhälter 0,12) × Passung der gemessenen Höhe zur Höhe der Art in dieser Schicht (logarithmische Normalverteilung, Breite 0,30) × Nadel/Laub-Passung aus dem bDOM × weiches Zufallsfeld je Art (σ ≈ 14 m, damit Arten in Gruppen stehen). Außerhalb der Bestände: nächster Bestand bis 60 m, sonst Siedlungsmischung (Ahorn, Linde, Birke, Robinie, Eiche). Artschlüssel: GKI/DGS → Kiefer; Ei/SEI/TEI/REI → Eiche; GBI/EB → Birke; ROB → Robinie; Pappeln → Pappel; Ahorne und Esche → Ahorn; Linden, Buchen, Hainbuche und übrige Laubbäume → Linde.
- **Kronenansatz** = Kronenansatz des Modells der Art × Höhe (Kiefer 0,574, Eiche 0,393, Birke 0,409, Robinie 0,356, Pappel 0,356; Ahorn 0,18 und Linde 0,17 wie Berlins Modelle). Damit passen Bild und Aufprallkörper zusammen.
- **Modelle:** Höhe 1 m, Fuß bei y = 0, ein Material (`MASK`, Schwelle 0,42), eine Textur 2048² (Blatt- und Nadelkarten 3 × 4, Rindenstreifen). Sommerlaub je Art, Rinde mit Höhenverlauf (Kiefer unten graubraun, oben fuchsrot; Birke mit dunklem Fuß).
- **Kronenbreite:** `krone` in `wald.json` = flächengleicher Durchmesser der Kronenhülle in Draufsicht ÷ 1,3. `breite()` in `src/berlin.js` zeichnet die Krone damit 1,3-mal so breit wie die gemessene Kronenfläche. Grund: Kreise mit dem gemessenen D decken nur 67 % des Waldes (die Wasserscheide teilt jede Lücke zwischen den Kronen auf, die Krone zählt nur über halber Höhe). Gemessen: Faktor 1,15 → 79 %, 1,25 → 85 %, 1,35 → 90 % Deckung, außerhalb des Waldes 0,8–4,4 % mehr Fläche. Gewählt 1,3.
- **Impostoren:** 7 Arten in der Reihenfolge von `baeume.json` (Index = artIndex × 16 + Elevation × 4 + Azimut), Elevationen 4/26/48/76°, Azimute 0/90/180/270°, Kachel 256 px, Rahmen 1,14 m, Mitte 0,5. Farbe WebP q90, Normale WebP q92, Alpha verlustfrei.

### Prüfwerte (22./23.12.2026)

| Prüfung | Soll | Ist |
|---|---|---|
| Bäume im Raster x/z −1024…1024 | – | 47.469 (50.822 Spitzen; 459 ohne Vegetation, 374 an Gebäuden, 165 auf Weg/Wasser entfallen, 1.951 vom Weg geschoben, Gegenprobe am Stammfuß: 4 im See, 1 auf Belag entfallen); 145,9 je ha auf 325,3 ha Wald |
| Stammfuß auf befestigter Fläche (`boden/maske`, R > 0,5) | 0 | 0 |
| Stammfuß im Teufelssee (`boden/gelaende.json`) | 0 | 0; kleinster Abstand Stamm–Ufer 0,53 m |
| Stammfuß in Gebäuden (`gebaeude/kollision.json`, 3.792 Umrisse) | 0 | 0; unter 1 m Abstand 0, unter 2 m 10 |
| Stammfuß unter Krone im Luftbild | Kreuz in der Krone | ja (`wald_nah_station.jpg`, `wald_nah_see.jpg`, `wald_nah_kiefern.jpg`, 20 cm) |
| Artenanteile gegen Forstkarte (Hauptbestand, Flächenanteil) | ähnlich | Kiefer 30,6 % (Karte 43,7), Eiche 23,4 (27,5), Birke 17,4 (13,3), Robinie 7,9 (4,0), Pappel 1,6 (1,8), Ahorn 13,8 (6,5), Linde 5,3 (3,2). Weniger Kiefer, weil Kiefern breitere Kronen haben (weniger Stämme je Fläche) und Unterstand und Siedlung Laubbäume beitragen |
| Teufelsberg (300 m um die Station) | Laubwald (Bestände 0111-a/b: Robinie, Birke, Bergahorn, Pappel, Linde) | Ahorn 37,8 %, Robinie 29,4, Birke 18,5, Pappel 9,3, Linde 3,8, Eiche 0,9, Kiefer 0,4 (3.660 Bäume) |
| Höhe je Art (5/25/50/75/95 %) | Forstkarte 2014 + 11 Jahre | Kiefer 13,2/20,7/23,6/25,4/28,3 m; Eiche 10,0/17,5/21,0/24,1/27,9; Birke 8,5/15,7/19,9/23,5/27,6; Robinie 9,9/14,0/16,9/19,6/23,9; Pappel 10,6/18,4/21,9/24,7/29,2; Ahorn 8,0/12,8/17,0/20,7/25,9; Linde 7,5/14,0/19,3/22,8/27,7 |
| Kronendurchmesser (5/50/95 %) | – | Kiefer 4,9/7,7/12,2 m; Eiche 4,4/7,6/12,8; Birke 4,1/7,4/12,8; Robinie 4,1/7,3/12,0; Pappel 4,5/8,1/13,8; Ahorn 3,7/7,3/12,6; Linde 4,1/7,7/13,5 |
| Dreiecke `nah` | ≤ 6000 | Kiefer 4.100, Eiche 4.400, Birke 4.298, Robinie 4.096, Pappel 4.400 |
| Dreiecke `mittel` | ≤ 1200 | Kiefer 840, Eiche 898, Birke 870, Robinie 830, Pappel 900 |
| Dateigrößen | schlank | `wald.glb` 2.544.988 B, `impostor.webp` 660.824 B, `impostor_normal.webp` 1.151.046 B, `wald.json` 2.398 B, `baeume.json` 1.439.782 B |
| Verlust durch WebP | klein | Farbe mittlerer Fehler 2,5/255, Alpha exakt |
| sha256 `assets/baeume/*` vorher = nachher | gleich | gleich: `baeume.glb` 375590901d50…ddb7, `baeume.json` 0cbd6c2f5084…69b3, `impostor_normal.webp` 387af71041c6…9cec, `impostor.webp` 12277f62cf63…9d34 |

Kontrollbilder in `docs/kontrolle-teufelsberg/` (nicht im Repo): `wald_uebersicht.jpg` (links Luftbild, rechts alle Kronen mit gemessenem Durchmesser nach Art), `wald_nah_station.jpg`, `wald_nah_see.jpg`, `wald_nah_kiefern.jpg` (20 cm, Kreuz = Stammfuß, Kreis = Krone), `wald_hoehen.jpg` (Höhenverteilung je Art), `wald_arten.jpg` (Modell 20 m neben Foto), `wald_blick_*.jpg` (Blender-Ansichten aus den echten Daten: Überflug am Berg, Überflug Kiefernwald, im Kiefernwald, im Laubwald am Berg).

### Ergänzung 23.12.2026 (Waldatlas, Unterholz, Ring, Altkiefer)

Die Tabellen oben beschreiben den Stand vom 22.12. Seit der Ergänzung gilt zusätzlich bzw. abweichend:

**Arten in `baeume.json` (Index = artIndex):** 0 kiefer, 1 eiche, 2 birke, 3 robinie, 4 pappel, 5 ahorn, 6 linde, 7 strauch, 8 jungbaum, 9 farn, 10 altkiefer. Atlas `impostor.arten` hat dieselbe Reihenfolge (2048 × 5632, 8 × 22 Kacheln, 176 Felder). `wald.glb` enthält `<art>_nah/_mittel` für alle außer ahorn/linde (weiter aus Berlins `baeume.glb`). Instanzen im Ring tragen ein 7. Feld: Fußhöhe y (VERTRAG F2, nicht im Repo); im Raster fehlt es wie bisher.

**Quellen:** keine neuen. Für den Ring dieselben Daten wie im Raster: DOM1, DGM1 und bDOM aus `zwischen/hoehen.npz` (reicht bis x 1400, z 1750), TrueDOP Sommer 2025 (NDVI), LoD2 (Kacheln aus den Rohdaten des Bausteins Fernsicht, nicht im Repo, nur gelesen; Quelle und Lizenz wie oben, dl-de/zero-2-0). Nichts heruntergeladen.

**Verarbeitung:**

- **Fernbilder (A8):** Im Spiel standen ferne Birken als weiße Stangen ohne Krone (Seeufer, Prüfung 23.12.). Gemessen war das kein Mip-Problem der Krone (Deckung in den Mip-Stufen 1–5 je Art 0,98–1,10 der vollen Auflösung), sondern ein zu heller, zu breiter Stamm unter einer hohen, gleichfarbigen Krone. Geändert: Stämme der Waldarten in den Fernbildern dunkler (Rinde × 0,45 Birke, × 0,55 Kiefer, × 0,60 Laubbäume) und unter dem Kronenansatz auf 0,55 der Breite verschmälert; Löcher in der Krone aus der geglätteten Deckung gefüllt (Birke lockerer), Farbe in die leeren Flächen ausgeweitet und beim WebP erhalten (`exact`), Farbe unter Alpha 0 grün (0,26/0,33/0,15). Birke: Kronenansatz 0,277 statt 0,409, hängende, lockere Krone (`haengen` 1,0), dunkler Stammfuß, 12 statt 5 dunkle Rindenflecken.
- **Füllgrad des Atlasfelds:** Ziel war 34–41 % wie Berlins Atlas. Erreicht: Kiefer 0,10–0,11, Altkiefer 0,12–0,13, Eiche 0,14–0,18, Birke 0,11–0,17, Robinie 0,16–0,21, Pappel 0,14–0,19, Strauch 0,31–0,32, Jungbaum 0,17, Farn 0,12 (Ahorn 0,36–0,38 und Linde 0,30–0,35 wie Berlin). Grund: Der Atlas hat einen gemeinsamen, quadratischen Rahmen (`rahmen_m` 1,14 × Baumhöhe für Breite und Höhe), Waldbäume sind schmal (Krone 0,35–0,45 der Höhe, Straßenbäume 0,6–0,8). Mehr Füllung geht nur mit einem eigenen waagerechten Rahmen je Art im Shader (`fernBauen`, Rolle KERN). Ein engerer gemeinsamer Rahmen schneidet Ahorn und Linde bei 76° ab, deshalb bleibt 1,14.
- **Altkiefer (A10):** Kiefern über 18–24 m (Schwelle je Baum zufällig) werden `altkiefer`: Schirmkrone (Profil am breitesten bei 70 % der Kronenhöhe, Kronenansatz 0,615), oberer Stamm ab 38 % der Höhe fuchsrot. Im Raster 10.268 Altkiefern, 4.272 Kiefern.
- **Unterholz (A1):** Kronenhöhenmodell (1 m) in Klassen: Wald (über 4 m), Lücke (unter 3 m, Waldanteil im 31-m-Fenster ≥ 35 %), Waldrand (bis 10 m vom Offenland, Offenland = unter 2 m und Waldanteil unter 25 %). Dichte je m² (× Zufallsfeld σ 5 m für Gruppen): Strauch unter Dach 0,009 + 0,008 × Kiefernanteil, Lücke 0,030, Rand 0,035; Jungbaum unter Dach 0,008 + 0,004 × Kiefernanteil, Lücke 0,014, Rand 0,010; Farn nur in Lücken außerhalb von Wiesen (0,028) und lichtem Kiefernwald. Ausgelegt auf eine freie Sicht von etwa 30 m in 1 m und 50 m in 2 m Höhe (Stämme, Jungbäume, Sträucher × Breite × 0,6 Deckung). Frei: Wege (OSM + 2 m), Belag der Bodenkarte (R > 0,25, + 1 m), See + 2 m, Gebäude, Offenland, Plateau (260 m um die Station, wo das Kronenmodell unter 4 m liegt), mindestens 0,8 m zu jedem Stamm. Höhen: Strauch 0,5–2,2 m (Breite 0,9–1,3 × Höhe), Jungbaum 2–6,5 m (Breite 0,5–0,7 × Höhe), Farn 0,3–0,85 m (Rosette 1,4–1,9 × Höhe). Kronenansatz aus den Modellen (Strauch 0,047, Jungbaum 0,214, Farn 0). Modelle: Strauch eigenes Astgerüst mit eigener Blattkarte (fünf Zweige mit eiförmigen und gesägten Blättern wie Faulbaum und Brombeere, Deckung der Karte 0,35, kein Blatt am Kartenrand abgeschnitten), Jungbaum Astgerüst wie eine junge Eiche mit Eichenlaub, Farn Rosette aus gebogenen Wedeln (eigene Wedelkarte, nur Laub).
- **Ring (A2):** dieselben Regeln wie im Raster (Spitzen, Wasserscheide, Höhe, Kronendurchmesser, NDVI > 0,10, LoD2 + 2 m frei) für alle Spitzen mit max(|x|, |z|) 1024–1400. Fußhöhe y = DGM1 (bilinear) − 30,6. Art: Nadel, wenn (bDOM − DGM)/Höhe > 0,62 (Kiefer, über 18–24 m Altkiefer), sonst Laubmischung Eiche 30 %, Ahorn 22 %, Birke 18 %, Linde 13 %, Robinie 10 %, Pappel 7 % (ohne Forstkarte). Grenzen in `ring.json` für die Rolle FERN (`{"innen":1024,"aussen":1400}`), die dort ihr Gelände ohne gebackene Kronen zeigen sollte.

**Prüfwerte (23.12.2026):**

| Prüfung | Soll | Ist |
|---|---|---|
| Instanzen `baeume.json` | – | 156.588: 47.469 Bäume im Raster (wie bisher), 77.023 Unterholz, 32.096 Ring; 5.075.773 B (gzip im Spiel) |
| Unterholz | – | Strauch 41.468 (127,5 je ha Wald), Jungbaum 28.925 (88,9), Farn 6.630 (20,4); Höhe 5/50/95 %: Strauch 0,85/1,42/2,2 m, Jungbaum 2,23/3,69/6,15 m, Farn 0,39/0,60/0,81 m |
| Unterholz auf OSM-Weg / Belag (R > 0,5) / See / Gebäude / Plateau | 0 | 0 / 0 / 0 / 0 / 0 |
| Kleinster Abstand Unterholz – Stamm | ≥ 0,8 m | 0,81 m |
| Ring | max(\|x\|,\|z\|) 1024–1400, 7 Felder | 1024,1–1399,9, alle mit Fußhöhe (−1,4 … 38,6 m); 34.598 Spitzen, 2.401 an Gebäuden, 101 ohne Vegetation entfallen; Nadelanteil 44,4 %; Höhe 5/50/95 % 9,0/21,3/28,4 m |
| Dreiecke neue Modelle | nah ≤ 800, mittel ≤ 200 (Unterholz); ≤ 6000/1200 (Bäume) | Strauch 748/180, Jungbaum 676/176, Farn 160/32; Altkiefer 4.000/820; Birke 3.996/818 |
| Dateigrößen | Karte ≤ 80 MB | `impostor.webp` 1.391.426 B, `impostor_normal.webp` 1.808.290 B, `wald.glb` 2.998.204 B, `wald.json` 3.305 B; Karte Teufelsberg im iPhone-Bau 64,6 MB (Regel aus `tools/build.cjs`) |
| Texturspeicher | – | +27 MB durch den größeren Atlas (1.585 statt 1.558 MB laut Spielzähler im selben Code) |
| Bildzeit (Mac mini M4, 2556 × 1179, Stufe 0,86, ohne VSync, `?atlas=wald`, Spielcode Stand 23.12. nachts, alter gegen neuen Waldsatz; Schwankung zwischen zwei Läufen mit gleichen Daten ±5–10 %) | teuerste Waldblicke höchstens +25 % | ausgelieferter Stand, p50 in ms alt → neu: teuer_aufrufe_1 8,1 → 9,8 (+21 %; p95 11,6 → 14,6, +26 %), teuer_dreiecke_1–5 7,8/6,3/6,4/8,0/6,2 → 8,2/6,9/6,8/8,2/7,6 (höchstens +23 %), teuer_aufrufe_3 6,5 → 6,8, Kiefer 5 m 4,7 → 5,0, Kiefer 10 m 6,5 → 6,7, Laubhang 3 m 7,8 → 9,2 (+18 %), Birken 8 m 6,7 → 5,2, Kiefern Nord 60 m 5,1 → 5,0, Rand Nord 30 m 6,2 → 6,3, Rand West 30 m 0,5 → 4,4 (vorher fast leer, jetzt Ringwald). Mit der lockereren Strauchkarte davor: teuer_aufrufe_1 9,4, Laubhang 8,3 |
| Ansichten im Spiel (`?atlas=wald`, 15 Blicke, keine Platzhalter, keine Fehler) | keine weißen Stangen ohne Krone | Seeufer: weiße Stangen am Gegenufer weg (`wald_spiel_seeufer_vorher/nachher.jpg`, `wald_spiel_see08_vorher/nachher.jpg`); Birkenstämme stehen jetzt unter tief ansetzenden Kronen |
| Ladezeit Karte (Mac mini, Spielzähler) | – | 1,56 → 2,0–2,15 s (3,3-mal so viele Instanzen) |
| `test/teufelsberg.cjs` (Standardatlas) auf dem Endstand in einer Kopie | OK | laedt_ohne_fehler, keine_platzhalter, startpunkte_frei, aufprall, dateien_im_budget (64,6 MB), baum_kollision_passt (48/50), rand_ohne_loch, bilder_je_sekunde (60/s): alle OK |
| `test/berlin_gleich.cjs` (Bau mit altem gegen Bau mit neuem Waldsatz) | gleich | BERLIN GLEICH an 20 Punkten |
| sha256 `assets/baeume/*` vorher = nachher | gleich | gleich (Werte wie oben) |

Kontrollbilder der Ergänzung: `wald_atlas_neu.jpg` (je Art 4°, 48°, 76° und 4° als Mip 3), `wald_unterholz.jpg` (Kiefernwald Nord) und `wald_unterholz_see.jpg` (am Teufelssee): Luftbild 1 m, Bäume weiß, Strauch orange, Jungbaum gelb, Farn violett; `wald_ring.jpg` (Ring grün, Raster beige, über der Kronenhöhe); `wald_spiel_*.jpg` (Spiel mit `?atlas=wald`).

### Nicht echt

- **Baumformen:** erzeugt (Space Colonization), nicht gemessen. Die Einzelbäume sind gleichmäßiger und dichter als echte: Im Vergleich mit den Fotos sind die Kronen zu kugelig und zu dunkel. Seit 23.12. hat die Birke eine lockere, hängende Krone mit tiefem Ansatz und hohe Kiefern (über 18–24 m) als `altkiefer` eine flache Schirmkrone; die jüngere `kiefer` bleibt rundlich. Im geschlossenen Bestand (`wald_blick_*`) fällt das weniger auf.
- **Art je Baum:** nur Nadel/Laub ist gemessen (bDOM März 2026). Die Laubart wird aus den Beständen der Forstbetriebskarte 2014 gezogen: Die Anteile stimmen je Bestand, die einzelne Eiche oder Birke steht aber nicht dort, wo sie wirklich steht. Die Karte ist 12 Jahre alt.
- **Ahorn und Linde** nutzen Berlins Straßenbaum-Modelle mit tiefem Kronenansatz (0,18/0,17). Im Wald stehen sie dadurch breiter und tiefer beastet als echte Waldbäume.
- **Stammfuß** steht senkrecht unter der Kronenspitze. Schräge Stämme und Kronen, die zur Seite wachsen, sind nicht nachgebildet. Am Weg liegt der Fuß bis 3 m versetzt.
- **Unterholz (seit 23.12.):** Orte sind abgeleitet (Kronenlücken und Waldränder aus DOM1 − DGM1, Kiefernanteil des Kronendachs), die Dichte ist geschätzt, nicht gemessen: Unter 4 m sieht der Laser die Sträucher nicht sicher, das Luftbild nicht unter dem Kronendach. Totholz fehlt weiter. Die Modelle sind schlank und locker (nah ≤ 800 Dreiecke): Aus der Nähe wirken Strauch und Jungbaum wie lose Blattbüschel, nicht wie geschlossene Büsche.
- **Kronenbreite** ist um den Faktor 1,3 aufgerundet, damit das Kronendach dicht wie im Luftbild wirkt (siehe Verarbeitung).
- **Ring 1024–1400 m:** Standorte, Höhe und Krone gemessen wie im Raster, die Laubart aber nur aus einer festen Mischung (keine Forstkarte für den Ring abgerufen), keine OSM-Wege: Ein Stamm kann am Straßenrand stehen, wo im Raster der Weg frei bliebe. Die Fußhöhe kommt aus dem DGM1; weicht das Gelände des Bausteins Fernsicht davon ab, schweben oder sinken die Bäume um diesen Betrag.
- **Füllgrad der Fernbilder** bleibt bei schmalen Waldbäumen unter dem Berliner Wert (siehe Ergänzung), die Krone füllt ihr Feld nur in der Höhe.

## Baustein Fernsicht

Gilt für `assets/teufelsberg/fern/**`. Skripte: `daten/teufelsberg/fern_*.py`, `tools/fern/rtin.c`, `tools/fern/panorama.py`, `tools/fern/vergleich.py`/`vergleich.sh`, neu `tools/fern/fern_ansichten.cjs` (Spielblicke, nur über die Sperre) und `tools/fern/vergleich_bogen.py` (Vorher/Nachher-Bögen) (laufen auf dem Mac mini in den Rohdaten (nicht im Repo), Aufruf steht jeweils im Kopf). Koordinaten nach `docs/VERTRAG-teufelsberg.md` (nicht im Repo): x = E − 380600, z = 5817750 − N, y = NHN − 30,6, Gitternord ohne Drehung. Alle Teile liegen in Spielkoordinaten an ihrer echten Stelle (nicht skaliert), **mit Erdkrümmung** (siehe unten).

**Fassung 2 (Prüfung A2 und A9):** Das Umland ist keine geglättete DOM-Haut mit Rampe mehr. Der Boden kommt jetzt aus dem DGM1 (eben, Normalen fast senkrecht). Wald jenseits des Baumrings ist ein ebener Kronenteppich mit steiler Kante. Siedlungen und Stadt stehen als Klötze auf dem DGM. Hohe Bauten und Häuser haben ein Fensterbild. Reihenfolge der Läufe: `fern_dgm.py` (einmal) → `fern_bilder.py weit` → `fern_umland.py` → `fern_nah.py` → `fern_skyline.py` → `fern_json.py`.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Geoportal Berlin, DGM1 (Laser), 42 Kacheln à 2 km `DGM1_<E>_<N>.zip`, https://gdi.berlin.de/data/dgm1/atom/ (die vier Kacheln der Kartenmitte aus den Rohdaten des Bausteins Boden, nicht im Repo) | dl-de/zero-2-0 | Befliegung 11/12 2025 | **neu:** Boden von `umland.glb` (Mittel je 2 m, `fern_dgm.py`), Bezug der Kronenhöhe (DOM1 − DGM1); am Rasterrand ±1024 genau `hoehen.npz` (Baustein Boden) |
| Geoportal Berlin, DOM1 (Laser), dieselben 42 Kacheln `DOM1_<E>_<N>.zip`, https://gdi.berlin.de/data/dom/atom/ | dl-de/zero-2-0 | Befliegung 11/12 2025 | Waldmaske (DOM1 − DGM1 > 8 m) und Kronenhöhe des Teppichs; nicht mehr als Bodenfläche |
| Geoportal Berlin, LoD2, 319 Kacheln à 1 km `LoD2_<E>_<N>.zip`, https://gdi.berlin.de/data/a_lod2/atom/ (CityGML 1.0, Höhen NHN) | dl-de/zero-2-0 | 03/2026 | `nah.glb` (Olympiastadion, hohe Bauten, Stadtblöcke, **neu:** Siedlungshäuser), Gebäude aus der Waldmaske, `skyline.glb`, Fuß von Funkturm und Fernsehturm |
| Geoportal Berlin, WMS TrueDOP Sommer 2025, https://gdi.berlin.de/services/wms/truedop_2025_sommer, Ebene `truedop_2025_sommer_rgb` | dl-de/zero-2-0 | Bildflug 08/2025 | `umland.bin` (16 Teilbilder 2048 m à 1024 px → 2 m), `weit.bin` (25 Teilbilder 8192 m à 1024 px → 8 m, **für die 25-MB-Grenze auf 20 m verkleinert**, Fassung 1: 10 m), Dachfarben, Farbe der Waldkanten. Sechs Teilbilder ganz außerhalb Berlins liefert der Dienst nicht („Unable to create this mosaic“), auch nicht in 16 Stücken. |
| OpenStreetMap-Mitwirkende, API 0.6 (Weg 23722446 „Grunewaldturm“: Grundriss, `height` 55, `ele` 78, `viewpoint:height` 36, Farben) und Nominatim (Lageprüfung) | ODbL 1.0 | abgerufen 22.12.2026 | Grunewaldturm (LoD2 hat dort nur 17–19 m hohe Teile), Kontrolle der Lage von Funkturm und Olympiastadion |
| mapbox/martini (RTIN-Verfahren), https://github.com/mapbox/martini | ISC, © 2019 Mapbox | — | Verfahren in C nachgebaut (`tools/fern/rtin.c`) und um eine ortsabhängige Fehlergrenze erweitert; kein Code übernommen |
| Poly Haven `teufelsberg_lookout` (Greg Zaal), Tonemapped JPG 8192 × 4096 | CC0 | Aufnahme 06.11.2016 | nur Kontrolle (Richtung und Winkel), liegt nur auf dem Mac mini |
| Wikimedia Commons „Berlin Panorama Teufelsberg.jpg“ (fred3rik, 08.06.2009), https://commons.wikimedia.org/wiki/File:Berlin_Panorama_Teufelsberg.jpg | CC BY-SA 3.0 | — | nur Kontrolle (Ausschnitt in `docs/kontrolle-teufelsberg/fern_vergleich_commons.jpg`, nicht im Repo, Namensnennung im Bild) |
| Wikimedia Commons, Kategorie „Views from Teufelsberg“ (56 Dateien gesichtet, u. a. CC0-Telefotos von Leonhard Lenz) | je Datei | — | gesichtet; die Telefotos zeigen nur Wald im Nebel, nicht genutzt |

Heruntergeladen mit generischem User-Agent `drift-recherche/1.0`; Rohdaten und Zwischenstände liegen nur auf dem Mac mini (nicht im Repo; darunter 42 × `dgm2_<E>_<N>.npz`). Die DGM1-Zips (je 16–19 MB) sind nach dem Verdichten gelöscht. Das Fensterbild in `nah.glb` ist selbst gezeichnet (`fern_nah.py`), ohne fremde Vorlage.

### Dateien (`assets/teufelsberg/fern/`)

| Datei | Inhalt |
|---|---|
| `umland.glb` | 104.286 Dreiecke (Boden 87.663, Randstreifen 2.000, Teppich oben 14.623), 32 Meshes `umland_umland_00…15` (Bild `umland.bin`) und `umland_weit_00…15` (Bild `weit.bin`), je 22,5°-Sektor; `extras.boden` = `umland` bzw. `weit`, Material `umland_umland` bzw. `umland_weit`. Vom Rasterrand x/z ±1024 bis zum Kreis r 6000 (am Kreis geschnitten, max r 6000,0). Am Rasterrand ein 3 m tiefer Randstreifen zur Kartenmitte (1.000 Kanten). POSITION float, NORMAL int8. **Kein TEXCOORD_0 mehr** (das Spiel färbt über die Weltlage, die UV wäre doppelt). 1,70 MB. |
| `umland.bin` | unverändert: TrueDOP 2 m, x/z −4096…4096, 4096 × 4096, ASTC 8×8, 13 Stufen, Berlin-Format (`ASTM`-Kopf, SHA-1 der Quell-JPG am Ende). 5,59 MB. |
| `weit.bin` | TrueDOP **20 m**, x/z −20480…20480, **2048 × 2048**, ASTC 8×8, 12 Stufen, Schärfe 0,20. 58 % der Fläche liegen außerhalb Berlins: dort aufgefüllt (siehe „Nicht echt“). 1,40 MB. |
| `nah.glb` | 192.940 Dreiecke, Material `nah` mit eingebettetem Fensterbild (siehe unten). `wahrzeichen_funkturm` (3.588), `wahrzeichen_olympiastadion` (14.972), `wahrzeichen_grunewaldturm` (116); `hoch_0…7` (71.969): LoD2 voll für Bauten > 35 m (1.608 Teile), Bauten mit Traufe > 25 m und Höhe ≤ 35 m als Block (831); `stadt_0…7` (88.125): Stadtblöcke (Traufe 12–25 m, 4.026 Blöcke, 48.124 Dreiecke) und **neu** Siedlungshäuser (Traufe ≤ 12 m, 2.455 Häuser, 40.001 Dreiecke); **neu** `waldkante_0…7` (14.170): Kanten des Kronenteppichs. Alles außerhalb x/z ±1024 und innerhalb r 6000; Gebäude, die in das Raster ±1040 reichen, fehlen hier (stehen in `gebaeude.glb`). COLOR_0 (linear), TEXCOORD_0 (Fensterbild). 10,45 MB. |
| `skyline.glb` | Gebäude 6–15 km im Sektor 40°–130° vom Radomturm: `skyline_<band>_<sektor>` (Band 0: 6–8 km, 1: 8–10,5 km, 2: 10,5–15 km; Sektor 0: 40–70°, 1: 70–100°, 2: 100–130°), 82.751 Dreiecke (davon 1.250 für 251 Turmhelme); ferner Boden `boden_fern_0…7` (r 6000…20000, 1°-Schritte, 24 Ringe, 18.000 Dreiecke, `extras.boden` = `weit`, UV = Meter, dazu COLOR_0 aus dem weit-Bild (80 m geglättet), innerster Ring = Höhe der neuen Umlandkante (DGM), 30 m Randstreifen nach unten). Kein Teil näher als r 6000,0. Fernsehturm fehlt mit Absicht. Mit gleichen Einstellungen neu gebaut (Toleranz 3,92, Mindestfläche 390). 3,91 MB. |
| `fern.json` | `fernsehturm` {x 11481,1, y −5,37, z −2406,2, fuss_nhn 34,63, y_ohne_kruemmung 4,03}, `kreis`, `rechtecke` {umland 2 m, weit **20 m**}, `uv`, **`fenster`**, **`umland_aufbau`**, `farbe`, `erdkruemmung`, `dunst` (Vorschlag), `wahrzeichen`, `dreiecke`, `meshes`, `bytes`, `quellen`, `nicht_echt`. |

Zusammen 23,05 MB (Fassung 1: 23,1 MB), Grenze 25 MB. Keine JPG-Zwillinge im Projekt (Platz); `umland.jpg`/`weit.jpg` liegen auf dem Mac mini in den Rohdaten (nicht im Repo).

### Verarbeitung

- **Erdkrümmung** (alle fern-Dateien und `fern.json.fernsehturm.y`): y = NHN − 30,6 − (x² + z²) · 0,87 / (2 · 6.371.000), Refraktion k = 0,13. 1 km: 0,07 m, 1,4 km: 0,13 m, 6 km: 2,5 m, 11,7 km (Fernsehturm): 9,4 m, 20 km: 27,3 m. Bei x = z = 0 null.
- **Umland-Boden (Fassung 2):** DGM1 je 2 m gemittelt, Lücken mit dem nächsten Wert gefüllt, auf das 4-m-Raster mit leichter, mit dem Abstand wachsender Glättung (σ = 0,006 · Abstand, 2…16 m). Am Rasterrand (bis 48 m dahinter) genau das DGM aus `hoehen.npz` (über 40 m eingeblendet), damit Umland und Karte ohne Stufe aneinanderliegen. Keine Rampe, keine Häuser- oder Kronenhaut. Normalen aus der 24 m geglätteten Fläche, Neigung × 0,35 (fast senkrecht: das Luftbild trägt die Schatten schon). Netz: RTIN 4097² (4 m, Ursprung −8192) mit Fehlergrenze max(0,6 m; k · Abstand), bis r 4 km höchstens 1,5 m (die Häuser in `nah.glb` stehen auf dem DGM), sonst 4 m; unter dem Teppich 3–4 m; im Baumring (Rasterrand bis Ring + 60 m) 0,35 m, erste 8 m 0,15 m. Erzwungene Punkte auf ±1024 (alle 64 Zellen) und ±4096 (alle 256).
- **Kronenteppich:** Waldmaske im 2-m-Raster aus DOM1 − DGM1 > 8 m, ohne LoD2-Gebäude (+ 4 m) und ohne Flächen mit mehr als 4 % Gebäudeanteil im Umkreis von 45 m (Gärten, Straßenbäume); Öffnen mit Scheibe r 4 (schmaler als 16 m fällt weg), Schließen mit Scheibe r 6 (Wege bis ~20 m zu), Waldstücke ab 1,5 ha, Lichtungen unter 1 ha zu. Nur jenseits des Baumrings der Rolle Wald (Chebyshev > 1400 m, aus `ring.json` bzw. Vorgabe; `fern_umland.py <ring_m>` oder `$RING_JSON`). Kronenhöhe = gemittelte Höhe der Kronen (Gauß 75 m) × 0,92, 14…28 m. Umrisse vektorisiert, nach Abstand vereinfacht (bis 2,5 km 2,5 m, bis 4 km 4,5 m, danach 7 m), am 128-m-Gitter in Stücke geteilt (exakter Schnitt; `clip_by_rect` gab bei Zellen ohne Randlinie mitunter die ganze Zelle zurück und legte so Teppich in den Baumring) und mit Constrained Delaunay trianguliert. Oberseite = 32 m geglätteter Boden + Kronenhöhe, Normale senkrecht, Farbe = Luftbild (wie der Boden). 24,7 km² Teppich.
- **Waldkante:** senkrecht von Boden − 2 m − 2,5 · Fehlergrenze bis zur Oberseite, an denselben Ecken wie die Oberseite (keine Spalten). Liegt in `nah.glb` (`waldkante_<45°-Sektor>`), nicht in `umland.glb`: Das Spiel legt auf `umland.glb` das Luftbild nach x/z, an einer senkrechten Wand ergäbe das senkrechte Streifen. Farbe je Ecke aus dem 12 m geglätteten Luftbild 3 m im Wald, unten dunkler; Normalen gemittelt und nach oben geneigt (Laub streut Licht). Schnittlinien (128-m-Gitter, Bandgrenzen 2,5/4 km) tragen keine Kante; Kanten, die von keiner Ecke des fliegbaren Rechtecks (±900/±950) aus zu sehen sind, fallen weg.
- **Luftbilder:** gültig = Alpha > 250, 4 Bildpunkte abgetragen; außerhalb mit einer gewichteten Pyramide aus der Umgebung gefüllt, nach außen über 25 Bildpunkte leicht entsättigt (× 0,8) und abgedunkelt (× 0,96). Danach Berlins Farbweg (`daten/boden_lib.py`), JPG q 90, ASTC 8×8 mit `tools/astc.swift`.
- **nah, hohe Bauten:** LoD2-Flächen trianguliert (Constrained Delaunay in der Flächenebene, Ausrichtung nach Newell-Normale). Ab 2,5 km fallen Wände weg, deren Normale mehr als ~117° vom Teufelsberg weg zeigt. Blöcke: Grundrisse je Gebäude vereinigt, 1,5 m vereinfacht, Höfe geschlossen, Wand von Boden − 1 m bis zur flächengemittelten Traufe, flaches Dach. Wände (außer Olympiastadion) mit Fenster-UV.
- **Stadt:** Übrige LoD2-Bauten mit Traufe 12–25 m (Teile ab 8 m), jetzt ab dem Rasterrand (Fassung 1: ab 76 m dahinter), je 100-m-Feld und 3-m-Traufstufe vereinigt, Höfe zu, vereinfacht mit 4,3 m · Abstand/3 km, kleine Blöcke unter 202 m² · (Abstand/3 km)² verworfen (Zielzahl 50.000 Dreiecke), Wände bis 2,5 km alle, danach nur zur Kartenmitte gewandte. Wände mit Fenster-UV.
- **Siedlungshäuser (neu):** LoD2-Bauten mit Traufe ≤ 12 m, Höhe ≤ 35 m, Grundriss ≥ 40 m², bis 4,5 km, nach Fläche/Abstand² geordnet, bis 40.000 Dreiecke (2.455 von 10.275 Häusern, die großen und nahen zuerst). Teile je Haus vereinigt, vereinfacht (0,6 m + 0,5 m je km über 1 km). Wand von Boden − 3 m; Walmdach als Pyramide (Dachhöhe ≥ 1,5 m, Grundriss < 400 m², ≤ 10 Ecken, fast konvex), sonst Flachdach auf Traufe + 0,4 · Dachhöhe. Wand hell verputzt (5 Töne) oder Klinker (4 Töne, ~30 %, je Haus fest über CRC32), Dach = Luftbildfarbe, auf höchstens 30 % Helligkeit abgedunkelt. Nur Wände, die vom fliegbaren Rechteck aus zu sehen sind.
- **Funkturm:** eigenes Modell nach Maßen (Fuß NHN 53,16 aus LoD2 → y 22,07; Spitze 146,8 m; Restaurant 51,5–58,6 m mit Glasband; Plattform 123,6–125,4 m mit Geländer; Antenne rot-weiß); Stahlgitter aus vier Eckstielen, Kreuzstreben und Riegeln je 7 m.
- **Grunewaldturm:** nach OSM (Grundriss 591,7 m², Mitte E 377533,2 / N 5815755,2 → x −3066,8, z 1994,8; Fuß NHN 77,5): Sockel bis 9 m, Achteck bis 36 m (Aussichtsebene), Kranz, Achteck bis 46 m, Spitzhelm bis 55 m, Backsteinfarbe.
- **Skyline:** LoD2-Teile im Sektor (Azimut 39–131°, 5,8–15,2 km vom Radomturm, Fernsehturm-Teile ausgenommen) je 200-m-Feld und 3-m-Traufstufe vereinigt, vereinfacht (Toleranz 3,9 m · (1 + (d − 6 km)/3 km)), kleine niedrige Teile verworfen (Fläche < 390 m² · (d/6 km)²), Wände nur zur Teufelsberg-Seite, Dach in Luftbildfarbe, Wand aus einer Palette × 0,7. Türme mit hohem Dach (251 Stück) bekommen einen Helm als Pyramide.
- **Ferner Boden:** Höhe im 200-m-Raster aus LoD2-Bodenhöhen (Median je Feld) im Sektor, sonst DOM-Fläche, sonst aufgefüllt (NHN 38); innerster Ring = Höhe der Umlandkante.

### Fensterbild (`nah.glb`, Ladeformat)

- Material `nah`: `pbrMetallicRoughness.baseColorTexture` {index 0, texCoord 0}, Bild eingebettet (bufferView, `image/png`, 256 × 256), Sampler mag LINEAR, min LINEAR_MIPMAP_LINEAR, wrapS/wrapT REPEAT. `material.extras.fenster` = {`kachel_m` [7,2, 6,4], `weiss_uv` [0,02, 0,02], `hinweis`}. Dasselbe steht in `fern.json.fenster`.
- Eine Kachel = 2 Fensterachsen à 3,6 m × 2 Geschosse à 3,2 m; Wand weiß, Fenster blaugrau mit leichter Streuung, heller Rahmen, Lichtstreifen oben im Glas, Geschossband. Auf der Wand: Brüstung 0,75 m, Sturz 2,5 m.
- TEXCOORD_0 der Wände: u = Lage entlang der Wand / 7,2 m, v = Höhe über dem Gebäudefuß (NHN) / 6,4 m. Dächer, Wahrzeichen und Waldkanten: (0,02 / 0,02) = weißes Feld, also nur COLOR_0. Bildzeile 0 (glTF v = 0) liegt am Gebäudefuß, das Bild ist darum auf dem Kopf gezeichnet.
- Farbe = Bild × COLOR_0 (glTF-Standard). Im Spiel nimmt `gebaeudeAnziehen` die Meshes von `nah.glb` (Namen ohne `dach`/`wand_`) als Objekt: glTF-Material mit `map` bleibt, Anisotropie 4, `merke` zählt das Bild einmal (256², 0,26 MB), `veredeln(…, 'objekt')`. **Keine Änderung im Spielcode nötig.** Ein Material für alle `nah`-Meshes.

### Prüfwerte

- `umland.glb`: Dreiecke mit Ecke in der Aussparung 0, über die ±4096-Grenze 0, offene Kanten innen (Risse) 0, max r 6000,0; Teppich-Stücke im Baumring 0, Teppich-Ecken mit Chebyshev < Ring − 0,5 m: 0. Dreiecke je Ring (km 1–1,5/1,5–2/2–3/3–4/4–5/5–6): 39.602 / 28.134 / 15.001 / 9.913 / 4.822 / 6.814. Boden gegen DGM1 (2-m-Mittel) an 26 Stichpunkten quer zu x = 0 bei z 1100 und 1300: Abweichung im Mittel 0,12 m, höchstens 0,53 m. DGM-NHN im Umland 1/50/99 %: 29,4 / 42,0 / 68,1 m. Waldmaske: Kronen > 8 m auf 34,7 % der Umlandfläche jenseits des Rings, Teppich auf 16,6 %; Kronenhöhe 10/50/90 %: 15,4 / 18,2 / 20,0 m.
- Waldkante 14.170 Dreiecke, 30.142 Ecken, alle Ecken mit Oberseite; 4.355 abgewandte Kantenstücke entfernt.
- `skyline.glb`: kleinster Abstand zur Mitte 6000,0. `nah.glb`: alle Teile außerhalb ±1024 und innerhalb r 6000.
- **Im Spiel** (eigene Arbeitskopie (nicht im Repo) = Stand des Repos mit den neuen fern-Dateien, `npm run build:iphone`: Teufelsberg 62,5 MB, Berlin 74,1 MB; Blicke über die Sperre mit `tools/fern/fern_ansichten.cjs`): 16 Blicke (k1–k9 wie die Prüfung, Seeufer see08/see15, Hochhaus, Siedlung, Westend, Radomturm → Grunewaldturm), keine Platzhalter, keine Fehler. Höchstwerte: 112 Aufrufe, 0,92 Mio. Dreiecke (Radomturm-Blick); Randblicke k1–k9 35–85 Aufrufe, 0,17–0,72 Mio. Dreiecke; Seeufer bis 94 Aufrufe, 0,83 Mio. Dreiecke. Die Prüfung fand in Fassung 2 zuerst eine Naht bei x = 0 im Süden (Teppichzellen im Baumring, siehe Kronenteppich); behoben, Strahltest und Profil bestätigen den freien Ring. Gegenüber Fassung 1: Umland −38.643 Dreiecke, nah +54.326 Dreiecke und +8 Meshes (`waldkante_*`).
- Ältere Prüfwerte (Richtungen vom Radomturm, Poly Haven, Commons) gelten weiter, die Lage der Wahrzeichen ist unverändert: Fernsehturm 78,85°, Funkturm 74,5°, Olympiastadion 359,3°, Grunewaldturm 234,9° (Soll 78,9° / 74,6° / 359,3° / 234,8°).
- **Kontrollbilder Fassung 2** (`docs/kontrolle-teufelsberg/`, nicht im Repo): `fern_rand_30m_vorher_nachher.jpg` und `fern_rand_150m_vorher_nachher.jpg` (Blicke k1–k9 und Seeufer, links Prüfstand 2174fd3, rechts Fassung 2 im Stand des Repos am 23.12. früh; rechts stecken auch Änderungen anderer Rollen, z. B. der Wald am Seeufer), `fern_umland_boden_wald.jpg` (Schummerung des DGM-Bodens, grün = Kronenteppich, Kreis r 6000, Aussparung ±1024 und Baumring frei), `fern_fenster.png` (Fensterkachel), `fern_siedlung_nord_60m.jpg`, `fern_hochhaus_nordost_150m.jpg`. Die Bilder `fern_umland_schummerung.png`, `fern_umland_netz_ecke.png` und `fern_rand_ost_y70.jpg` zeigen noch Fassung 1 (DOM-Haut); Panorama- und Vergleichsbilder gelten weiter.

### Nicht echt

- **Funkturm:** eigenes Modell nach Maßen, nicht nach Plänen. Gitter vereinfacht (vier Eckstiele, eine Kreuzstrebe je Feld), Restaurant und Plattform als Prismen.
- **Grunewaldturm:** nach OSM-Angaben nachgebaut (Umriss, Höhe, Aussichtshöhe, Farbe), Form vereinfacht (Achtecke, Spitzhelm), keine Fenster, kein Treppenturm.
- **Luftbild außerhalb Berlins** (`weit.bin`, 58 % der Fläche, ab ~6 km im Westen/Südwesten): kein Bild, Farbe aus der Umgebung aufgefüllt (unscharfe Flächen ohne Felder, Wege, Orte); `weit.bin` nur 20 m je Bildpunkt.
- **Wald im Umland:** ebener Kronenteppich mit senkrechter Kante statt Einzelbäumen; Kronenhöhe je Gegend gemittelt; Wege unter ~20 m und Lichtungen unter 1 ha geschlossen; die Kante ist eine Wand mit Farbverlauf, kein Laub.
- **Häuser im Umland:** Klötze aus Grundriss und Traufhöhe, Walmdach als Pyramide, sonst flach; Wandfarbe (Putz oder Klinker) je Haus zufällig gewählt, nicht echt; Fenster als ein wiederholtes Bild für alle Bauten. Von 10.275 Siedlungshäusern stehen 2.455 (die großen und nahen); die übrigen sind nur im Luftbild.
- **Skyline, Blöcke und Stadt:** nur Grundriss und Traufhöhe (keine Dachformen außer den Turmhelmen), Innenhöfe geschlossen, Nachbarn gleicher Traufstufe zusammengelegt, abgewandte Wände fehlen, Wandfarbe aus einer Palette statt echter Fassaden.
- **Ferner Boden außerhalb von DOM und LoD2:** Höhe aufgefüllt (NHN ~38), keine echten Hügel in Brandenburg.

### Hinweise für den Zusammenbau

- Bildwahl je Node über `extras.boden`. Erste Bildzeile = z0 (Norden), u = (x − x0)/(x1 − x0) wie Berlins Bodenbilder. Der Spielcode löst das schon so (`bodenMaterial`, Weltlage `vWelt.xz`); `umland.glb` braucht dafür keine UV.
- `umland.glb` und `nah.glb` im Hauptdurchgang (near 0,2, far 7500), `skyline.glb` und Fernsehturm im Hintergrund (near 4000, far 30000, danach Tiefe löschen). Nichts überspannt den 6-km-Kreis.
- Der Fernsehturm aus `fernsehturm()` muss an (11481,1 / −5,37 / −2406,2) stehen; y enthält 9,4 m Erdkrümmung. Wer ohne Krümmung baut: `y_ohne_kruemmung` 4,03 und in allen fern-Dateien die Krümmung zurückrechnen.
- Dunst: Der Kern setzt in `gelaendeKarteBauen` schon `uDunst = (0,000058, 420, 52000)`; passt weiter (Fernsehturm ~36 %, Boden in 20 km ~64 % vom Radomturm).
- **Baumring:** Der Teppich beginnt bei Chebyshev 1400 (Vorgabe = `ring.json` der Rolle Wald, {innen 1024, aussen 1400}). Zwischen 1024 und 1400 trägt das Umland nur den DGM-Boden mit Luftbild; dort stehen die Ringbäume der Rolle Wald (`baeume.json`, 7. Feld fussY). Ändert Wald den Ring, `fern_umland.py <ring_m>` (oder `RING_JSON=<pfad>`) und danach `fern_nah.py` neu laufen lassen (Waldkante).
- **Fuge und Fußhöhe am Ring:** `umland.glb` trägt die Erdkrümmung, die Karte ±1024 nicht: am Rasterrand liegt das Umland 0,07 m (Seitenmitte) bis 0,14 m (Ecke) tiefer, bei 1400 m 0,13 m, in der Ringecke 0,27 m. Ringbäume mit fussY aus dem DGM ohne Krümmung schweben dort um diesen Betrag; der 3-m-Randstreifen deckt die Fuge am Rasterrand.
- Im Spielcode ist die Fernsicht schon eingebaut: Bilder werden als `fern/umland.jpg`/`fern/weit.jpg` angefragt und auf ASTC-Geräten als `.bin` geladen. JPG-Zwillinge fehlen absichtlich (25-MB-Grenze); `umland.jpg`/`weit.jpg` liegen auf dem Mac mini in den Rohdaten (nicht im Repo), die SHA-1 in den `.bin` passt zu genau diesen JPGs.
- COLOR_0 ist lineare Albedo (glTF), `vertexColors: true`; Dächer stammen aus dem Luftbild. `boden_fern_*` bekommen im Spielcode das weit-Bild über `bodenMaterial`.
- `nah.glb` wirft im Spiel keinen Schatten (`castShadow = false` nach `gebaeudeAnziehen`); das gilt auch für `waldkante_*`. Materialnamen wie bisher: `umland_umland`, `umland_weit`, `nah`, `skyline`, `boden_fern`; neu ist nur das Bild am Material `nah`.
