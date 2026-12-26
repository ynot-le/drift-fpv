# Quellen Karte 5 „Duisburg-Nord“ (DRIFT FPV, Stand 24.12.2026)

Koordinaten überall: x = E − 345860, z = 5705560 − N, y = NHN − 26,8 (EPSG:25832, Gitternord ohne Drehung, Ursprung am Hochofen 5; `docs/VERTRAG-duisburg.md` (nicht im Repo), `daten/duisburg/RAHMEN.json`). Azimute im Spiel sind Gitter-Azimute = geografischer Azimut + 1,737° (Meridiankonvergenz am Ursprung).

Jeder Baustein führt hier einen eigenen Abschnitt und ergänzt die Übersicht um seine Zeilen. Die Rohdaten liegen nur auf dem Mac mini (nicht im Repo), die Skripte in `daten/duisburg/`.

Die App ist privat. Alles läuft offline, das Spiel ruft nichts aus dem Netz ab.

## Übersicht der Quellen

| Quelle | Lizenz | genutzt für |
|---|---|---|
| Geobasis NRW: DGM1 2025, GeoTIFF 1 km (36 Kacheln E 343–348 km, N 5703–5708 km), opengeodata.nrw.de/produkte/geobasis/hm/dgm1_tiff | dl-de/zero-2-0 | Gelände `hoehe.bin`, Wasserspiegel und Wasserumrisse, `dgm_spiel.tif` |
| Geobasis NRW: DOM1 2025, GeoTIFF 1 km (dieselben 36 Kacheln), …/hm/dom1_tiff | dl-de/zero-2-0 | Höhen der Kronen und Bauten für die Belagskarte, Kaminköpfe (Maßstab für den Sonnenstand), Schatten für den Sonnenstand, `dom_spiel.tif` |
| Geobasis NRW: DOP10 2024 RGBI, JPEG2000 1 km (9 Kacheln E 344–346 km, N 5704–5706 km), …/lusat/akt/dop/dop_jp2_f10; Bildflug 1424/24 „Duisburg Herne“ am 14.05.2024, UltraCam Eagle M3 | dl-de/zero-2-0 | Luftbilder `fein` und `karte`, NDVI (Infrarot) für die Belagskarte, Sonnenstand |
| OpenStreetMap-Mitwirkende, Overpass-Abfrage vom 23.12.2026 (Datenstand 22:48 UTC) | ODbL | Wege mit Belag und Breite, Plätze und Parkplätze, Becken (Wasserumrisse), Lauf und Verrohrungen der Alten Emscher, Namen und ungefähre Lage der Bauten in `RAHMEN.json` |
| Geobasis NRW: 3D-Mesh 2024 (Fotonetz aus Luftbildern), I3S-Paket `Mesh_1424T24_nw_2024.slpk`, opengeodata.nrw.de/produkte/geobasis/lusat/akt/3dmesh/3dmesh; Bildflug 1424/24 am 14.05.2024. Geholt nur die 1148 Blattknoten (Stufe 18) im Kasten des Parks, per HTTP-Range aus dem Paket | dl-de/zero-2-0 | Anlagen: Netze und Fototextur (`anlagen/anlagen.glb`, `atlas*_farbe`), daraus Aufprall, Landeflächen und `grundrisse.json` |
| Geobasis NRW: 3D-Messdaten Laserscanning (LAS), 4 Kacheln `3dm_32_345…346_5705…5706_1_nw.laz`, opengeodata.nrw.de/produkte/geobasis/hm/3dm_l_las/3dm_l_las; Befliegung 18.02.2025, Lage ±0,30 m, Höhe ±0,15 m, ≥ 4 Punkte/m², DHHN2016 | dl-de/zero-2-0 | Anlagen: „Vorhänge“ des Fotonetzes öffnen (unter Rohrbrücken, zwischen Winderhitzern) |
| Geobasis NRW: 3D-Gebäudemodelle LoD2 (CityGML 1.0, `creationDate` 19. und 26.01.2026), 1-km-Kacheln, …/3dg/lod2_gml/lod2_gml: 142 Kacheln bis 6 km, 1.334 bis 20,5 km (gleich verdichtet) | dl-de/zero-2-0 | Umland: Gebäude `gebaeude.glb` und `kollision.json`, Bauten in `fern/nah.glb` und `fern/skyline.glb` |
| Geobasis NRW: DGM1 und DOM1 2025 über das Gelände hinaus (106 weitere Kacheln bis 6 km; DGM1 bis 20,5 km, auf 25 m gemittelt) | dl-de/zero-2-0 | Umland: Boden und Kronenteppich in `fern/umland.glb`, ferner Boden in `skyline.glb`; Baumhöhen (DOM1 − DGM1) für `baeume.json` |
| Geobasis NRW: Digitale Orthophotos per WMS `wms_nw_dop` (Ebenen `nw_dop_rgb` und `nw_dop_cir`), abgerufen 23.12.2026 | dl-de/zero-2-0 | Umland: `fern/umland.bin` (2 m), `fern/weit.bin` (20 m), Dachfarben im Umland, NDVI für die Baumauswahl |
| Poly Haven: `forest_leaves_04` (Rob Tuytel), aus der Karte Teufelsberg übernommen | CC0 | Waldboden aus der Nähe (`waldboden_farbe`) |
| OpenStreetMap-Mitwirkende, Overpass-Abfrage vom 23.12.2026 (Datenstand 22:58 UTC; Schornsteine, Kühltürme, Gasometer, Hochöfen, Kraftwerke, Bauten ab 35 m, lange Brücken bis 20,5 km) | ODbL | Umland: Brückenbalken jenseits 6 km, Kontrolle der Wahrzeichen |
| DRIFT-Bestand: Berliner Fassaden `assets/fassaden/`, Bäume `assets/wald/` und `assets/baeume/`, Himmel `assets/himmel/` (`docs/QUELLEN-baeume-himmel.md`), Werkzeuge der Fernsicht Teufelsberg; RTIN-Verfahren nach mapbox/martini (`tools/fern/rtin.c`) | wie dort; ISC | Umland: Wandbilder, Baumarten, Netz des Umlands; Himmel und Wolken wie Berlin und Teufelsberg |
| Geobasis NRW: 3D-Messdaten Laserscanning (dieselben LAS-Kacheln wie bei den Anlagen; Auszug 1.933.760 Punkte im Kasten x −110 … 260, z −280 … 110) und DGM1 2025 | dl-de/zero-2-0 | Heldenbauten: Lage, Höhen und Maße von Hochofen 1, 2 und 5, Winderhitzern, Kaminen, Gasometer und Gichtgasleitungen |
| Poly Haven: `metal_plate_02` (Gefüge, Normale, ORM), `rust_coarse_01` (Rostfarbe, mit `stahl_rost.py` gemischt), `red_brick_03` (Ziegel) | CC0 | Heldenbauten: Stahl- und Ziegelbilder (`helden/stahl_*`, `helden/ziegel_*`) |
| Geobasis NRW: 3D-Gebäudemodelle LoD2 (wie Umland) | dl-de/zero-2-0 | Heldenbauten, Fassung (b) (Standard): 32 Hallen im Parkkern (`helden/hallen.glb`) |
| Geobasis NRW: 3D-Gebäudemodelle LoD2 (wie Umland) | dl-de/zero-2-0 | Park ohne Fotonetz (Standard): 113 Hallen außerhalb des Kerns (127 Teile) in `anlagen/park.glb` |
| Geobasis NRW: 3D-Messdaten Laserscanning (dieselben 4 LAS-Kacheln, Klassen 20 Bauwerk, 17 Brücke, 2 Boden) und DOP10 2024 (NDVI) | dl-de/zero-2-0 | Park ohne Fotonetz: 464 massive und 92 aufgeständerte Blöcke (Möllerbunker, Bunkertaschen, Mauern, Kran „Krokodil“, Rohr- und Bandbrücken, Becken) in `anlagen/park.glb`, Aufprall `park_kollision.json`, Landeflächen `park_landbar.json`, drei Durchflüge |
| OpenStreetMap-Mitwirkende (Abfrage des Bausteins Gelände) und `RAHMEN.json` | ODbL | Spiel: Lage der Startpunkte (Plätze), Namen; Ideallinien geplant gegen DOM1 und die Spielwelt |

Seit dem 24.12. (Nachbesserung Anlagen, Commit b82cf55) lädt das Spiel das 3D-Mesh (Fotonetz) nicht mehr: Der ganze Park besteht aus Heldenbauten, LoD2-Hallen und Laserblöcken. Die Fotonetz-Dateien (`anlagen.glb`, `atlas*_farbe`, `kollision.json`, `flaechen.json`) liegen weiter in `assets/duisburg/anlagen/` und kommen mit `?map=duisburg&anlagen=foto` zurück; ihre Quellen stehen unten im Abschnitt Anlagen.

Lizenztext dl-de/zero-2-0: https://www.govdata.de/dl-de/zero-2-0 (keine Namensnennung nötig; genannt wird trotzdem „Geobasis NRW“). Eigentümer laut Metadaten: Land NRW, Bezirksregierung Köln, Abteilung Geobasis NRW.

## Gelände und Boden (Baustein Rahmen, Gelände und Boden)

Skripte: `daten/duisburg/gelaende_*.py`, `boden_*.py`, Reihenfolge `gelaende_osm_wasser` → `gelaende_mosaik` → `gelaende_wasser` → `gelaende_hoehe` → `boden_luftbild` → `boden_maske` → `boden_sonne` → `boden_sonne_kamin` → `boden_fertig`.

### Dateien in `assets/duisburg/`

| Datei | Inhalt |
|---|---|
| `boden/hoehe.bin` | Höhenraster 2049 × 2049 im Meter-Gitter x, z = −1024 … 1024 (Kopf `HOEH`, 32 Byte; UInt16 mit Versatz −100 m, Schritt 0,01 m, zeilenweise als Differenz). Jeder Knoten ist das Mittel der vier DGM1-Zellen um ihn, in Wasserflächen der Wasserspiegel. Rundungsfehler höchstens 5 mm. |
| `boden/gelaende.json` | 39 Wasserflächen {name, art, umriss, hoehe, spiegel_nhn}, zusammen 16 441 m². |
| `boden/fein.bin` / `fein.jpg` | Luftbild 0,2 m für x −410 … 590, z −690 … 310 (5000² als ASTC 8×8 mit allen Stufen, JPG 4096² als Ersatz). |
| `boden/karte.bin` / `karte.jpg` | Luftbild 0,5 m für ±1024 (4096²). |
| `boden/maske.bin` / `maske.jpg` | Belagskarte 2048² für ±1024: R befestigt, G Wiese, B Waldboden. |
| `boden/waldboden_farbe.*`, `waldboden_quelle.txt` | Streubild des Waldbodens (wie Teufelsberg). |
| `boden/boden.json`, `karte.json` | Bereiche, Sonne, Decke, Quellen (der Baustein Umland trägt in `karte.json` nur „stile“ ein). |

### Verfahren

- **Gelände:** DGM1 2025 unverändert. Das DGM trägt Wasserflächen eben auf dem Spiegel; das Spiel senkt das Raster in jeder Wasserfläche um 1,2 m und zeichnet das Wasser 2 cm über dem Spiegel.
- **Becken** (Klärbecken, Kühlbecken, Teiche): Umriss aus OSM, Spiegel = Median des DGM im Umriss. Ein überdachtes Becken (OSM 440501198) bleibt draußen.
- **Alte Emscher:** OSM-Lauf von Ost nach West (flussab). Spiegel je Querschnitt = tiefster DGM-Wert ±8 m, geglättet (Median) und flussab nie steigend (isotone Regression), dann in Stücke mit höchstens 0,12 m Gefälle geteilt. Wasser = Zellen bis 18 m vom Lauf und höchstens 0,12 m über dem Spiegel. Verrohrte Stücke (OSM `tunnel=yes` oder `culvert`) bleiben trocken. Spiegel: Emscherschlucht im Osten y −2,4 … −4,1, im Park (Klarwasserkanal) y −4,15, westlich der Verrohrung y −5,7.
- **Luftbild:** DOP10 auf 0,2 m (JPEG2000-Stufe) zusammengesetzt, Farbe auf die Berliner Karten abgestimmt (`boden_lib.py`, Verstärkung R 1,02 / G 1,00 / B 0,98) und leicht nachgeschärft. Die Karte 0,5 m ist aus 0,2 m verkleinert.
- **Belagskarte:** befestigt = OSM-Wege und -Flächen mit festem Belag (Brücken, Tunnel und Wege außerhalb Ebene 0 ausgenommen) sowie graue Flächen im Bild (NDVI < 0,02, geringe Sättigung, nicht im Schatten) außerhalb der Gehölze; Wiese = NDVI ≥ 0,15 ohne Krone; Waldboden = überall unter Kronen (DOM − DGM > 2,5 m und NDVI > 0,10) und im Gehölz (ab 0,15 ha) auf beschattetem oder kahlem Boden, um einen Bildpunkt erweitert. Schwellen aus der Verteilung dieser Aufnahme: Beton und Asphalt um −0,15, Laub und Wiese 0,25 … 0,55. Anteile: befestigt 21,8 %, Wiese 18,4 %, Waldboden 36,6 %, Wasser 0,4 %, offen oder Schotter 26,6 %.
- **Sonne: Azimut 127,8° (Spiel), Höhe 47,0°.** Gemessen an den Schatten im Luftbild: Für die drei 80-m-Kamine (Kopf aus DOM1, y 82,1 … 82,9) wird für jede Sonnenhöhe die Schattenspitze auf der DOM1-Oberfläche vorhergesagt; die beste Höhe ist die mit dem schärfsten Sprung von dunkel zu hell an dieser Stelle (Kamine 47,0 / 48,25 / 47,0°). Auf der Sonnenbahn des 14.05.2024 ist das 09:07 UTC (11:07 MESZ). Gegenprobe: Die Schatten aller Bauten aus DOM1, frei nach Richtung gesucht, ergeben Azimut 128,1° (Hüttenwerk) und 129,2° (Wohnblocks Meiderich). Kontrollbilder `sonne_kamin_*.jpg` in den Rohdaten (nur auf dem Mac mini, nicht im Repo).

### Nicht echt

- **Wasserumrisse und -spiegel** sind aus DGM1 2025 und OSM abgeleitet, nicht gemessen. Der Wasserstand zum Zeitpunkt des Luftbilds (Mai 2024) kann abweichen; die Ränder folgen dem DGM-Raster (1 m).
- **Brücken** über die Alte Emscher fehlen im Gelände (das DGM zeigt die Rinne darunter).
- **Belagskarte** ist eine Schätzung aus Schwellen; unter einzelnen Bäumen und in Bunkern mit Bewuchs zeigt sie Waldboden, wo eigentlich Schotter liegt.
- **Luftbild:** Farbe angeglichen und nachgeschärft. Schatten und Kronen sind Teil des Bildes (Vormittagssonne aus Südost). Das Bild ist ein Jahr älter als DOM1 und DGM1 (2024 gegen 2025).
- **Retusche unter den Anlagen:** Wo der Baustein Anlagen ein 3D-Modell hinstellt (`anlagen/grundrisse.json`, 177 Flächen, davon 74 Löcher wie bewachsene Bunkertaschen), ist das Luftbild mit Schotter gefüllt: 7,9 ha im Bild `fein`, 8,0 ha in `karte`. Farbe aus besonntem, kahlem Boden der Umgebung (normierte Faltung 2 … 64 m), Körnung aus dem Hochpass echten Bodens 30 … 400 m daneben, Kante weich über 0,6 m (`boden_retusche.py`). Unter den Modellen ist das kaum zu sehen, es verhindert nur, dass Rohre und Dächer ein zweites Mal flach am Boden liegen. Schlagschatten der Anlagen außerhalb der Flächen bleiben im Bild.

## Anlagen (Baustein Anlagen): Fotonetz, seit 24.12. nur noch mit `?anlagen=foto`

Dieser Abschnitt beschreibt das Fotonetz, das bis zur Nachbesserung am 24.12. Standard war. Den heutigen Standard beschreibt der Abschnitt „Park ohne Fotonetz“ weiter unten.

Skripte: `daten/duisburg/anlagen/` (gerechnet auf dem Mac mini, Rohdaten und Zwischenstände nicht im Repo). Reihenfolge: `slpk_erkunden.py` → `slpk_knoten.py` → `slpk_holen.py` (mit `fernzip.py`: Blattknoten per HTTP-Range aus dem SLPK, ohne das ganze Paket zu laden) → `osm_anlagen.py` → `ndvi.py` → `anlagen_schnitt.py` → `anlagen_strahlen.py` → `blender_strahlen.py` → `anlagen_offen.py` → `anlagen_strahlen.py … mehrfach` → `blender_strahlen.py` → `anlagen_laub.py` → `blender_lod.py` → `anlagen_glb.py` → `anlagen_packen.sh` → `anlagen_kollision_ganz.sh` (ruft `anlagen_kollision.py`) → `anlagen_wege.py` → `anlagen_json.py`. Prüfung `blender_pruefen.py`, Kontrollbilder `blender_ansicht.py`, `blender_glb_ansicht.py` (Blender 5.3 ohne Fenster).

Genutzt außer 3D-Mesh und Laserscan: DGM1 2025 (Höhe über Grund), DOP10 2024 RGBI (NDVI gegen Laub), OSM (Park = Relation 9487766 als Zuschnitt; Namen und Umrisse der Bauten für die Prismennamen, Möllerbunker = Weg 24962237, Kraftzentrale = Weg 24949249).

### Dateien in `assets/duisburg/anlagen/`

| Datei | Inhalt |
|---|---|
| `anlagen.glb` | 49 Teile (100-m-Kacheln `anlage_x<i>z<j>`), je Stufe ein Netz `<teil>_nah` / `_mittel` / `_fern` in Spielkoordinaten: 213 861 / 56 942 / 18 025 Dreiecke. Normalen und UV quantisiert (KHR_mesh_quantization). 9,3 MB (gepackt 6,2 MB). |
| `atlas0_farbe` … `atlas6_farbe` (`.bin` / `.jpg`) | Fototextur in 7 Seiten 2048², ASTC 8×8 mit allen Stufen (SHA-1 des JPG am Ende), JPG als Ersatz. Bilddichte im Kern um Hochofen 5 rund 6,8 px/m, nach außen weniger. |
| `kollision.json` | 370 689 Prismen (gedrehte Rechtecke) mit Namen des Baus aus OSM, davon 117 619 mit 5. Feld `true` (landbar). 34,0 MB (gepackt 7,8 MB). |
| `flaechen.json` | 1332 landbare Flächen ab 4 m² (Vertragsform `[umriss, oberkante_y, name]`), z. B. Gichtbühne Hochofen 5 y 56,7. |
| `anlagen.json` | Vertragsform (gruppen, startpunkte, ersetzt_lod2, quellen) mit teile, stufen (nah bis 130 m, mittel bis 550 m), materialien, 5 Landeplätzen und 3 Durchflügen. `ersetzt_lod2`: die drei Kamine (DENW21ALb800002Z, DENW21AL1000UHgn, DENW21AL1000UHgm) und Kran „Krokodil“ (DENW21ALb800002N) stecken im Fotonetz. |

Für den Baustein Boden liegt in den Rohdaten (nicht im Repo) `anlagen/grundrisse.json` (165 Flächen, 105 095 m²: nach oben gewandte Flächen über DGM1 + 3 m, 1-m-Raster).

### Verfahren

- **Zuschnitt:** Park plus 25 m im Kasten x −450 … 610, z −700 … 320. Behalten wird jedes Dreieck über DGM1 + 1,5 m (steile Wände bis 0,8 m hinab). Laub fällt weg nach Farbe der Fototextur, NDVI aus DOP10 und Anteil Laub in der Umgebung, danach lose Reste (Stämme, Äste). Boden und Bäume liefern andere Bausteine.
- **Vorhänge öffnen:** Das Fotonetz spannt unter Rohrbrücken und zwischen eng stehenden Bauten Flächen bis zum Boden. Aus dem Laserscan 2025 die Bodenpunkte mit einem einzigen Echo (4,32 Mio.); vom Punkt zum Flugzeug zurück (Richtung aus Scanwinkel und Flugrichtung des Streifens) wird das Netz durchstoßen, wo es in Wirklichkeit offen war. Weg fallen steile Dreiecke (|n_y| < 0,7) bis 25 m über Grund, die mindestens zweimal in 0,75 m durchstoßen sind oder ohne Laserpunkt in 0,5 m mitten in einer Lücke der Punktsäule liegen (auch 0,6 m seitlich frei), dann lose Reste unter 2 m². Zählung (von 609 144 Dreiecken): durchstoßen 70 963, Lücke 50 002, beides 14 666, Reste 4 248. Gichtbühne und hohe Gerüste der Öfen bleiben (Grenze 25 m).
- **Baumreste** (`anlagen_laub.py`): Unter Kronen zeigt das Netz vom Mai blasse oder dunkle Schürzen bis zum Boden. Weg fallen (a) steile Dreiecke in grüner Umgebung (NDVI im Umkreis 3 m über 0,25), die Winterpulse durchstoßen (Bodenpunkte als letztes Echo eines Pulses mit mehreren Echos, Februar 2025, kahle Bäume; mindestens 2 in 0,75 m), (b) zusammenhängende Teile ohne Dach (nach oben gewandt unter 5 %) in grüner Umgebung, (c) Reste unter 2 m². Zählung (von 498 597 Dreiecken): Winterdurchstoß 16 287, Splitter ohne Dach 5765, Reste 868, zusammen 9886 m² von 231 675 m².
- **Stufen:** Blender Decimate (Verhältnis 0,45 / 0,12 / 0,03 der Feinstufe).
- **Aufprall:** Punkte auf den Dreiecken der Stufe nah (alle 0,14 m, dazu Ecken und Kantenmitten) in Säulen von 0,5 m (bis 230 m um x 60, z −90) und 0,75 m (außen). Jede Säule zerfällt in Bänder (Lücke über 1,2 m trennt), jedes Band in Scheiben von 0,5 m Höhe; Scheiben bleiben zusammen, solange keine Seite des Umrisses mehr als 0,15 m (außen 0,2 m) springt. Umriss je Gruppe = Rechteck entlang der Hauptachse der Punkte (wenn 10 % kleiner als achsparallel), Rand 0,04 m (außen 0), mindestens 0,1 m dick. Danach gierig zusammengelegt (Unter- und Oberkante ±0,15 m, dünne Platten ±0,3 m, Flächenzuwachs höchstens 10 %). Landbar: oberste Scheibe eben (unter 0,25 m hoch, mittlere |n_y| > 0,9).
- **Landeplätze und Durchflüge** (`anlagen_wege.py`): höchste ebene Stelle je Bau (Gichtbühne Hochofen 5 y 56,67, Hochofen 2 y 59,97, Dach des Gasometers y 22,55, Möllerbunker y 9,37, Kraftzentrale y 22,44), geprüft wie im Spiel (Oberkante genau unter dem Punkt, Kugel 0,3 m bis 3,55 m darüber frei). Drei Strecken unter Rohrbrücken (14–30 m, lichte Höhe 15,6–16 m), frei mit 0,455 m und mindestens 1 m von Stamm und Krone jedes Baums aus `baeume.json` (Maße wie im Spiel).
- **Prüfung** (`blender_pruefen.py`, Wertung wie `test/duisburg.cjs` „aufprall_anlagen“, nur Anlagen-Prismen): 5023 Strahlen von außen auf die 49 Teile: 22 Löcher im Aufprall (0,4 %), 57 unsichtbare Wände (1,1 %, Grenze 2 %); Abstand Drohnenmitte – nächstes Dreieck beim Aufprall vor dem Netz q50 0,28 m, q90 0,43 m, keiner über 1 m. 6000 Drohnenblicke im Werk: 0,45 % unsichtbare Wand. Strengeres eigenes Maß (Aufprall mehr als 0,3 m vor dem Netz und ein Rohr von 0,2 m um den Strahl trifft nichts): 3,5 % der Treffer von außen, 3,4 % der Drohnenblicke, meist Streifschüsse an schrägen Blechen und Rohren.

### Nicht echt

- **Fotonetz ist eine Hülle:** Hallen, Bunker und Öfen haben kein Inneres; Gitterroste, Geländer, Leitern und Seile sind verschmiert oder fehlen. Der Aufprall folgt dem Netz, nicht dem Stahl: Roste und feine Gitter sind im Aufprall zu, Öffnungen unter einer Drohnenbreite ebenso.
- **Vorhänge nicht überall weg:** Wo der Laser keinen Boden sah (über Wasser, unter dichten Leitungsbündeln, an Wänden), hängen noch Fetzen unter Rohrbrücken.
- **Laub entfernt:** Wo Bäume an oder auf den Anlagen wachsen, können Lücken im Netz sein. Kleine Baumreste ohne Winterbeleg und ohne grüne Umgebung können noch im Netz stehen.
- **Licht und Schatten der Aufnahme** (14.05.2024, Vormittag) sind in die Textur eingebrannt. Die Lichtinstallation von Jonathan Park ist nicht nachgebaut.
- **Vereinfacht:** Stufen mittel und fern sind ausgedünnt; die Textur ist gegenüber dem Original verkleinert (Budget).

## Gebäude, Bäume, Fernsicht (Baustein Umland)

Gilt für `assets/duisburg/gebaeude/**`, `assets/duisburg/baeume.json`, `assets/duisburg/fern/**` und den Schlüssel „stile“ in `karte.json`. Skripte in `daten/duisburg/` (laufen auf dem Mac mini in den Rohdaten (nicht im Repo), Aufruf steht jeweils im Kopf): `gebaeude_lesen.py` → `gebaeude_bauen.py`; `wald_standorte.py`; `fern_laden.py` → `fern_dgm.py` → `fern_lod2.py` → `fern_bilder.py` → `fern_umland.py` → `fern_nah.py` → `fern_skyline.py` → `fern_json.py` (`fern_glb.py` schreibt die GLB-Dateien, aus der Karte Teufelsberg übernommen). Spielblicke: `daten/duisburg/umland_ansichten.cjs` (nur über `~/drift/sperre.sh`, nicht im Repo). Vorbild ist in allem die Karte Teufelsberg (`docs/QUELLEN-teufelsberg.md`, Bausteine Gebäude, Wald, Fernsicht); hier steht nur, was für Duisburg anders ist.

### Quellen

| Quelle | Lizenz | Stand | genutzt für |
|---|---|---|---|
| Geobasis NRW: 3D-Gebäudemodelle LoD2 (CityGML 1.0, Höhen NHN), 1-km-Kacheln, https://www.opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/ – 9 Kacheln im Raster (E 344–346, N 5704–5706 km), 142 bis 6 km, dazu 1.334 Kacheln bis 20,5 km (gleich nach dem Laden auf Grundriss, Boden, Traufe und First verdichtet, Rohdatei gelöscht) | dl-de/zero-2-0 | `creationDate` 19. und 26.01.2026 | `gebaeude/gebaeude.glb` und `kollision.json`, Häuser, Blöcke, hohe Bauten, Brücken, Masten und Windräder in `fern/nah.glb`, Skyline in `fern/skyline.glb` |
| Geobasis NRW: DGM1 und DOM1 2025 (GeoTIFF 1 km) über das Gelände hinaus: 106 weitere Kacheln bis 6 km; DGM1 6–20,5 km gleich nach dem Laden auf 25 m gemittelt | dl-de/zero-2-0 | 2025 | Boden von `fern/umland.glb`, Kronenteppich (DOM1 − DGM1), ferner Boden in `skyline.glb`; im Raster die Baumhöhen (nDOM aus `gelaende/dgm_spiel.tif` und `dom_spiel.tif` des Bausteins Gelände) |
| Geobasis NRW: Digitale Orthophotos per WMS, https://www.wms.nrw.de/geobasis/wms_nw_dop, Ebenen `nw_dop_rgb` (umland: 16 Teilbilder 2048 m à 1024 px; weit: 16 Teilbilder 10.240 m à 1024 px) und `nw_dop_cir` (Farbinfrarot, 9 Teilbilder 1024 m à 1024 px) | dl-de/zero-2-0 | abgerufen 23.12.2026 | `fern/umland.bin` (2 m, x/z ±3072), `fern/weit.bin` (20 m, ±20.480), Dach- und Wandfarben der Fernhäuser, NDVI für die Auswahl der Baumspitzen |
| OpenStreetMap-Mitwirkende: eigene Overpass-Abfrage (Schornsteine, Kühltürme, Gasometer, Hochöfen, Kraftwerke, Bauten ab 35 m, lange Brücken bis 20,5 km) | ODbL 1.0 | Datenstand 23.12.2026 22:58 UTC | Rheinbrücken und lange Brücken jenseits 6 km als Fahrbahnbalken; Kontrolle der Wahrzeichen |
| OpenStreetMap-Mitwirkende: Abfrage des Bausteins Gelände (`osm/park.json` in den Rohdaten, nicht im Repo; siehe oben) | ODbL 1.0 | 23.12.2026 22:48 UTC | Parkgrenze (Relation 9487766, 100 ha) für die Stilwahl, Wege, Gleise und Gewässerlinien als Sperrflächen für Bäume, Industrie- und Parkflächen für die Artwahl |
| DRIFT-Bestand: Berliner Fassaden `assets/fassaden/` (Stile altbau, band, raster, rathaus; `docs/QUELLEN-fassaden.md`), Bäume `assets/wald/` und `assets/baeume/` (`docs/QUELLEN-baeume-himmel.md`) | wie dort | — | Wandbilder; Baumarten birke, robinie, pappel, eiche, strauch, jungbaum aus `wald/wald.glb`, ahorn, linde, platane aus `baeume/baeume.glb` |
| mapbox/martini (RTIN-Verfahren), https://github.com/mapbox/martini, in C nachgebaut (`tools/fern/rtin.c`) | ISC, © 2019 Mapbox | — | Netz von `umland.glb`; kein Code übernommen |

Heruntergeladen mit generischem User-Agent `drift-recherche/1.0`, ohne Konto. Rohdaten und Zwischenstände liegen nur auf dem Mac mini (nicht im Repo).

### Dateien

| Datei | Inhalt |
|---|---|
| `gebaeude/gebaeude.glb` | 4.308 Gebäude (aus 5.471 LoD2-Teilen), 127.410 Dreiecke, 70 Knoten (600-m-Kachel × Material × Bild), Materialien `dach`, `wand_altbau`, `wand_band`, `wand_raster`, `wand_rathaus`; KHR_mesh_quantization, NORMAL Int8, COLOR_0 uint8, `_SOCKEL`. 8,07 MB (im iPhone-Bau gz 3,53 MB). |
| `gebaeude/kollision.json` | 26.366 Prismen `[umriss, unten, oben]` (absolute Höhen, Teufelsberg-Format). |
| `baeume.json` | Format wie Teufelsberg: {arten, instanzen `[x, z, höhe, kronendurchmesser, art, kronenansatz(, fußY)]`, ring {innen 1024, aussen 1400}, hinweis, quellen}. 47.277 Einträge: 30.843 Bäume (davon 13.970 im Ring 1024–1400 m mit Fußhöhe als 7. Feld) und 16.434 Stück Unterholz (10.591 Sträucher, 5.843 Jungbäume, nur im Raster). Anteile an allen Einträgen: Ahorn 14,2 %, Birke 13,6 %, Linde 10,0 %, Robinie 8,3 %, Eiche 6,6 %, Platane 5,1 %, Pappel 4,4 %, Strauch 22,4 %, Jungbaum 15,4 %. Höhe (Median) Birke 12,9 m, Pappel 18,9 m, Platane 18,4 m. 1,53 MB (gz 0,51 MB). |
| `fern/umland.glb` | 110.212 Dreiecke (Boden 101.834, Randstreifen am Rasterrand 1.518, Teppich oben 6.860), 32 Meshes `umland_umland_00…15` (Bild `umland.bin`) und `umland_weit_00…15` (Bild `weit.bin`) je 22,5°-Sektor, `extras.boden` = `umland` bzw. `weit`. Vom Rasterrand ±1024 bis zum Kreis r 6000, keine Risse. 1,73 MB (gz 0,95 MB). |
| `fern/umland.bin` | DOP 2 m, x/z −3072 … 3072 (3072², ASTC 8×8 mit allen Stufen, SHA-1 der Quell-JPG am Ende), 3,15 MB |
| `fern/weit.bin` | DOP 20 m, x/z −20.480 … 20.480 (2048², ASTC 8×8), 1,40 MB |
| `fern/nah.glb` | 107.630 Dreiecke in 8 Netzen `nah_0…7` (je 45°-Sektor, ein Zeichenaufruf), Material `nah` mit eingebettetem Fensterbild (256², wie Teufelsberg): 1.067 Teile hoher Bauten (24.500 Dreiecke), 2.172 Blöcke und 2.168 Häuser (zusammen 59.800), 341 Brücken (2.500), 178 Freileitungsmasten und 1 Windrad (12.500), Waldkante (8.300). 6,12 MB (gz 1,87 MB). |
| `fern/skyline.glb` | Gebäude 52.042 Dreiecke in `skyline_0…7` (je 45°-Sektor), `bruecken_fern` (33 Brücken), ferner Boden `boden_fern_0…7` (18.000 Dreiecke, Material `boden_fern`, UV in Metern, COLOR_0 aus dem weiten Bild). Kein Teil näher als r 6000,0. 2,69 MB (gz 1,15 MB). |
| `fern/fern.json` | `kreis`, `rechtecke` (umland ±3072 @ 2 m, weit ±20.480 @ 20 m), `uv`, `fenster`, `umland_aufbau`, `farbe`, `erdkruemmung`, `dunst` (Vorschlag 0,000058 / 420 / 52.000), `fernsehturm: null`, `wahrzeichen`, `dreiecke`, `meshes`, `bytes`, `quellen`, `nicht_echt` |

Fernsicht zusammen 15,08 MB, im iPhone-Bau (gz) 8,31 MB (Richtwert Vertrag 10 MB). Keine JPG-Zwillinge im Projekt (wie Teufelsberg); `umland.jpg` und `weit.jpg` liegen auf dem Mac mini in den Rohdaten (nicht im Repo).

### Verfahren

- **Gebäude** (`gebaeude_lesen.py`, `gebaeude_bauen.py`): alle LoD2-Teile, deren Grundriss-Mitte im Raster ±1024 liegt (9 Kacheln, 5.658 Teile in 4.477 Gebäuden). Weggelassen sind Teile, die zu mehr als 50 % in der Zone des Anlagen-Mesh (`anlagen/schnitt/zone.json`, Park + 25 m, 76,3 ha; dort enthält das Mesh alles über DGM + 1,5 m, auch Hallen, Kamine und Brücken) oder in `anlagen/grundrisse.json` liegen (186 Teile), und der Kran „Krokodil“ (im LoD2 ein geschlossener Quader um das offene Portal). Eine Liste `ersetzt_lod2` in `anlagen.json` wird mitgelesen, sobald es sie gibt. Höhen aus `boden/hoehe.bin`. Jede Wand reicht 0,5 m unter das Gelände, ihr Fuß folgt dem Gelände je Meter Wand (Stücke mit höchstens 0,3 m Unterschied zusammengefasst), jede Wandecke trägt ihre Fußhöhe (`_SOCKEL`). Teile, deren Boden über dem Gelände liegt (Brücken 53001, Teile mehr als 2 m über dem Fuß ihres Gebäudes), schweben mit Unterseite und lassen den Durchflug frei: 21 Brücken. Dächer mit UV in Metern (das Spiel legt das Luftbild darauf), Wände mit COLOR_0 = Wandton / 1,25 (Alpha 190 = fensterlos) und Fassaden-UV nach Achsbreite und Geschosshöhe des Stils.
- **Stil** je Gebäude nach ALKIS-Funktion, Dachform, Höhe und Lage: Kirchen und die Bauten im Park → `rathaus` (Backstein), Schornsteine fensterlos im Backsteinverband; Wohnhäuser mit mehr als 10,5 m Traufe → `altbau` (45 %, Gründerzeit in Meiderich) oder `raster`, Hochhäuser mit Flachdach und alle übrigen Wohnhäuser → `raster`; flache Gewerbe- und Industriebauten ab 150 m² sowie alle flachen Bauten ab 400 m² → `band`, Silos und Behälter → `band` in Betongrau; öffentliche Bauten (Schulen, Ämter) `raster`, `altbau` (Steildach) oder `band` (Flachdach); Nebengebäude, Garagen und Kleinbauten → `raster`. Wandtöne Berliner Art, bei `raster` auch Klinkertöne des Ruhrgebiets. Ergebnis: raster 3.997, altbau 197, band 102, rathaus 12. Die Stile `platte` und `kirche` sind bewusst nicht dabei (zusammen 3,6 MB im Budget für 18 Bauten).
- **Kacheln:** 600 m statt der 300 m im Vertrag (das Spiel liest die Kachel nur als Namen): 70 statt rund 200 Knoten, also weniger Zeichenaufrufe. Knoten `dach__<kx>_<kz>`, `wand_<stil>__<kx>_<kz>`, mit `_karte` für Gebäude, die nicht ganz im Bild `fein` liegen (`extras.boden` = „fein“ bzw. „karte“).
- **Kollision:** je Teil ein Prisma von Fuß bis Traufe, geneigte Dächer als Bänder darüber (Teufelsberg-Format `[umriss, unten, oben]`); landbare Dächer stellt das Spiel selbst fest (`daecherLandbar`).
- **Bäume** (`wald_standorte.py`): Kronenhöhenmodell DOM1 − DGM1 (1 m, Gauß σ 1 m) aus `gelaende/dgm_spiel.tif` und `dom_spiel.tif`; Spitzen = lokale Maxima mit Fenster je Höhenklasse (3/5/7/9 m) ab 3 m, Krone je Spitze per Wasserscheide (wie Teufelsberg). Raus fallen Spitzen ohne Vegetation im Farbinfrarot (NDVI ≤ 0,10; das trifft Bauten, Anlagen, Masten), an Gebäuden (LoD2-Grundrisse + 2 m), in den Anlagen (Grundrisse, Prismen + 1,5 m), im Wasser (`gelaende.json`), über 32 m und auf befestigten Flächen (Belagskarte R > 0,5); Spitzen auf OSM-Wegen und -Gleisen rücken bis 3 m zur Seite, sonst entfällt der Baum. Art nach Lage (Mischung je Zone, dazu ein weiches Zufallsfeld für Gruppen): Hütte und Industrie (Park, OSM-Industrieflächen) Birke 42 %, Robinie 26 %, Ahorn 12 %, Pappel 8 %, Eiche 7 %; Ufer (bis 25 m vom Wasser) Pappel 32 %, Ahorn 22 %, Birke 18 %; Straßen (bis 12 m) Linde 34 %, Ahorn 24 %, Platane 20 %; Siedlung Ahorn, Birke, Linde, Robinie, Eiche gemischt. Höhe und Kronenbreite aus dem Modell. Unterholz (Strauch, Jungbaum) im verwilderten Industriewald und an Waldrändern, nicht auf Wegen, Wasser, Gebäuden. Ring außerhalb des Rasters (Chebyshev 1024 … 1400 m) wie im Raster, mit Fußhöhe aus dem DGM (7. Feld). Zuletzt fallen Bäume weg, deren Krone (Radius 0,6 × Durchmesser) näher als 2 m an eine Durchflug-Strecke aus `anlagen.json` reicht, und Bäume, deren Krone (0,45 × Durchmesser, Höhe wie im Spiel) ein Prisma der Anlagen schneidet (unter Rohrbrücken sieht das nDOM Laub neben dem Rohr). Dieselbe Regel gilt für die Heldenbauten der Hauptsitzung (`assets/duisburg/helden/kollision.json`, Rohre aus `rohre.json` mit Stamm 0,3 m und Krone 0,45 × Durchmesser, Durchflüge aus `helden.json`), sobald sie geliefert sind; bis dahin zählen nur die Anlagen. Das Spiel nimmt zusätzlich Bäume im Wasser und in Hindernissen heraus (`frei`).
- **Fernsicht** wie Teufelsberg, Fassung 2 (`docs/QUELLEN-teufelsberg.md`, Baustein Fernsicht), mit diesen Unterschieden: Umlandbild 2 m nur bis ±3072 m (dahinter das weite Bild), weites Bild 20 m bis ±20.480 m aus 16 WMS-Teilbildern; beide Bilder mit dem Farbweg des Bausteins Boden (`boden_luftbild.py`: Verstärkung und Schärfe) und je Kanal linear an das Kartenbild `karte` angeglichen (0,969 / 0,971 / 0,972), damit am Rasterrand kein Farbsprung entsteht. Am Rasterrand nimmt das Umland genau das Spielgelände (`dgm_spiel.tif`, Abweichung zu `hoehe.bin` höchstens 5 mm). Kronenteppich jenseits des Baumrings 1400 m (DOM1 − DGM1 > 8 m, 4,47 km²), Waldkante in `nah.glb`.
- **nah.glb:** je 45°-Sektor ein Netz (8 Zeichenaufrufe, Material `nah` mit Fensterbild). Darin: hohe Bauten über 35 m mit voller LoD2-Form, samt allen niedrigeren Teilen desselben Gebäudes ab 2,5 m (Kirchenschiffe, Hallen am Hochofen); Blöcke (Traufe 12–35 m, je 100-m-Feld und 3-m-Traufstufe vereinigt); Häuser und Hallen bis 12 m Traufe einzeln, nach Fläche/Abstand² bis 4,8 km (2.168 von 35.689); Brücken aus LoD2 (53001) als Platten; Freileitungsmasten (ALKIS 1251) als vier Eckstiele mit drei Traversen und Windräder (1220) mit Turm, Gondel und drei Blättern, nur bis 4,5 km; die Waldkante. Wandfarben: Wohnhäuser Putz oder Klinker mit Fensterbild, Hallen Blech, Sandwichplatten, Beton oder alter Backstein ohne Fenster, Schornsteine Beton, hohe Anlagen (Hochöfen) auch Rost; jede Wand unten dunkler (bis 7–9 m über dem Fuß), Dächer in der Farbe des Luftbilds.
- **skyline.glb** (6–20 km, rundum): Bauten über 40 m (Kamine, Kühltürme, Hochöfen in Huckingen und Walsum, Gasometer Oberhausen, Hochhäuser) mit allen Teilen ab 25 m einzeln, schlanke bis zum First, sonst bis zur Traufe; übrige Bauten als Blöcke je 200-m-Feld und 3-m-Traufstufe nach Höhe, Fläche und Abstand; 38 Windräder nachgebaut, Masten und LoD2-Brücken weggelassen; 33 lange Brücken aus OSM (über 250 m) als Fahrbahnbalken auf Uferhöhe + 2 m. Ferner Boden als Polarnetz 6–20 km aus dem DGM1 (25 m gemittelt), innen an die Umlandkante angeschlossen, Farbe je Ecke aus dem weiten Bild (80 m geglättet). Je Sektor ein Netz (8 + 8 Zeichenaufrufe im Hintergrund).
- **Erdkrümmung** in allen fern-Dateien: y = NHN − 26,8 − (x² + z²) · 0,87 / (2 · 6.371.000) (Refraktion k = 0,13): 6 km 2,5 m, 20 km 27,3 m.

### Prüfwerte

- **Im Spiel** (iPhone-Bau mit den Lieferungen aller Bausteine, 21 eigene Blicke 1280 × 720 mit Schatten über die Sperre, `umland_ansichten.cjs`, 24.12. gegen 01:30): keine Platzhalter, keine Fehler, Ladezeit 5,4 s (Mac mini). Höchstwerte 180 Zeichenaufrufe und 0,95 Mio. Dreiecke (Alte Emscher in 5 m Höhe), Texturspeicher 169 MB. Kartenrand k1–k8 (30 und 150 m): 50–92 Aufrufe, 0,32–0,61 Mio. Dreiecke; Meiderich in 8 m Höhe 162 Aufrufe, 0,91 Mio.; Fernblicke aus 60–200 m 95–150 Aufrufe, 0,53–0,91 Mio. Grenzen laut Vertrag: 300 Aufrufe, 1,5 Mio. Dreiecke, 400 MB.
- **Prüfung `test/duisburg.cjs`** auf demselben Bau mit Anlagen Stand 3: `laedt_ohne_fehler` (5,4 s), `keine_platzhalter`, `startpunkte_frei`, `landen`, `durchflug_frei` (alle drei Durchflüge frei mit 0,45 m), `linie_frei`, `dateien_im_budget`, `budget_raster` (höchstens 233 Aufrufe, 1,31 Mio. Dreiecke, 169 MB in 840 Blicken) OK. Auf dem Bau davor (Anlagen Stand 2): `kartenrand` OK, `bilder_je_sekunde` 60,0 Bilder/s (Mac mini); `aufprall_anlagen` meldet mit Bäumen FEHLER (1.327 „unsichtbare Wand“): Die Prüfung kennt nur die Anlagen-Netze als gezeichnet und zählt Treffer an Baumkronen vor den Anlagen mit; ohne `baeume.json` ist sie OK (83 von 5.148, 1,6 %). Gemeldet an Spielcode (`HINWEISE.md` in den Rohdaten, nicht im Repo).
- **Budget:** iPhone-Bau Duisburg-Nord 70,9 MB (Grenze 80 MB, mit allen Bausteinen und den mitbenutzten Dateien). Eigene Dateien im Bau (gz): Gebäude 3,96 MB (Richtwert 8), Bäume 0,51 MB (Richtwert 3), Fernsicht 8,31 MB (Richtwert 10); dazu die Berliner Stile altbau, band, raster, rathaus mit 6,1 MB, die Berlin ohnehin mitliefert.
- **Umland:** Rand gegen `hoehe.bin` höchstens 5 mm; keine offenen Innenkanten (Risse); weitester Punkt r 6000,0; Teppich nur jenseits des Baumrings. `skyline.glb`: kleinster Abstand zur Mitte 6000,0. Teile, deren Grundriss-Mitte im Raster ±1024 liegt, stehen nur in `gebaeude.glb`, alle anderen nur in `nah.glb` (keiner doppelt).
- **Bäume:** 50.598 Spitzen; verworfen 17.439 ohne Vegetation (NDVI ≤ 0,10), 1.663 an Gebäuden und Anlagen, 514 auf Wegen; 2.174 neben Wege geschoben; danach 93 entfernt (86 mit der Krone in einem Anlagen-Prisma, 7 an den drei Durchflügen unter den Rohrbrücken; Meldung der Prüfung Spielcode, Stand Anlagen 3 mit 370.689 Prismen). NDVI der behaltenen Spitzen 5/25/50/75/95 %: −0,06 / 0,33 / 0,41 / 0,48 / 0,54. Kronen über 4 m im Raster: 179,4 ha. Zonen: Siedlung 18.326, Hütte und Industrie 5.867, Straße 5.131, Ufer 1.611.
- **Kontrollbilder** (`docs/kontrolle-duisburg/umland_*.jpg`, nicht im Repo, Stand 24.12. 01:30): Kartenrand Nord aus 150 m, Meiderich aus 40 m und 8 m, Park von oben, Rundblick West aus 200 m, Kirche mit zwei Türmen hinter dem Nordrand, Hüttenwerk Bruckhausen in 3–5 km. Gefunden und behoben in diesen Blicken: Bei Gebäuden mit einem Teil über 35 m fehlten im Umland alle Teile unter 12 m (Kirchenschiff, Hallen am Hochofen; das Dach lag nur als Bild am Boden); eine große Halle hinter dem Westrand war rostrot ohne Gliederung, jetzt Blech- und Betontöne mit dunklerem Sockel; Schornsteine sind Beton statt Rost; Kirchen ohne Fensterraster.

### Nicht echt

- **Fassaden:** Berliner Stile (altbau, band, raster, rathaus), nicht die echten Duisburger Fassaden; Wandton je Gebäude aus einer Palette gewürfelt, Fenster und Geschosse nach Stil, nicht nach Lage. Kirchen und Hüttenbauten tragen den Backsteinstil `rathaus`.
- **Brücken im Raster:** LoD2-Form (Platte), ohne Geländer und Pfeilerdetails.
- **Baumarten:** je Baum aus der Lage geschätzt (Mischung je Zone mit Zufallsfeld), nicht kartiert. Weiden fehlen im Waldsatz; am Wasser stehen dafür Pappeln, Sträucher und Jungbäume. Unterholz frei gesetzt (Dichte geschätzt), nicht gemessen. Höhe und Krone sind gemessen (Laser 2025), der Kronenansatz folgt dem Modell der Art.
- **Umland und Skyline:** Wald jenseits des Baumrings als ebener Kronenteppich mit senkrechter Kante; Häuser als Klötze aus Grundriss und Traufhöhe (Walmdach als Pyramide), nur 2.168 von 35.689 Häusern bis 4,8 km stehen als Körper, die übrigen sind nur im Luftbild; Blöcke und Skyline mit geschlossenen Höfen; Wandfarben aus Paletten (Putz, Klinker, Blech, Beton, Rost an Hochöfen), Fenster als ein wiederholtes Bild, Wände unten nach einer festen Regel dunkler.
- **Masten und Windräder:** Freileitungsmasten als vier Eckstiele mit drei Traversen nach LoD2-Lage und -Höhe, ohne Leitungen; Windräder mit Turm, Gondel und drei Blättern, Ausrichtung (Südwest) und Blattstellung erfunden.
- **Brücken jenseits 6 km:** Fahrbahn als Balken auf Uferhöhe + 2 m (OSM-Lage), ohne Bögen und Pylone.
- **Weites Luftbild (20 m):** aus Bildflügen verschiedener Jahre, die Farbsprünge an den Blockgrenzen sind nicht ausgeglichen.

### Hinweise für den Zusammenbau

- **Stilliste:** `karte.json` „stile“ = `["altbau", "band", "raster", "rathaus"]`. Fehlt sie, nimmt das Spiel die Beschreibung (`rathaus, band, raster, rohbau`), und die Wände `wand_altbau` hätten keinen Stil. `boden_fertig.py` übernimmt vorhandene Schlüssel.
- **Anlagen:** `gebaeude_bauen.py` liest `anlagen.json` „ersetzt_lod2“, `anlagen/grundrisse.json` und die Mesh-Zone. Ändert der Baustein Anlagen seine Zone oder Grundrisse, `gebaeude_bauen.py` (20 s) und `wald_standorte.py` (2 min) neu laufen lassen.
- **Ring und Umland:** Baumring 1400 m wie Teufelsberg (`baeume.json` „ring“); ändert er sich, `fern_umland.py <ring_m>` und danach `fern_nah.py 30000 36000`, `fern_json.py`.
- **Erdkrümmung und Fuge** wie Teufelsberg (`docs/QUELLEN-teufelsberg.md`, Hinweise der Fernsicht): Das Umland liegt am Rasterrand 0,07–0,14 m tiefer als die Karte, ein Randstreifen deckt die Fuge.

## Heldenbauten (Helden-Agent der Hauptsitzung; Abschnitt beim Zusammenbau nachgetragen)

Ausführlich mit Messwerten und Restfehlern: `docs/BERICHT-duisburg-helden.md` (nicht im Repo). Skripte in `daten/duisburg/helden/` (Python/numpy auf dem Mac mini, Rohdaten nicht im Repo): `laser_auszug.py` → `uebersicht.py`, `seiten.py` (Bilder zum Ausmessen) → `messen.py`, `messen_cowper.py`, `messen_ho2.py` → `bauen.py` (Modelle, Verdeckung, GLB, JSON) → `stahl_rost.py`, `stahl_ton.py`, `bilder_klein.py`; Variante (b) `hallen_bauen.py`. Lader `src/karten/duisburg_helden.js`, Prüfung `test/duisburg_helden.cjs`.

### Dateien in `assets/duisburg/helden/`

| Datei | Inhalt |
|---|---|
| `helden.glb` | 10 Helden (hochofen5, hochofen12 = Hochofen 1 und 2 in einem Netz, winderhitzer5, winderhitzer_nord, kamin_a/b/c, gasometer, gichtgas_nordost, leitung_gasometer), je Stufe nah/mittel/fern ein Netz; Lagen als Int16 mit Knotenmaßstab (KHR_mesh_quantization), 8,43 MB. Verdeckung, Rost, Ruß und Farbrauschen in den Eckpunktfarben. |
| `stahl_farbe/normal/orm`, `ziegel_farbe/normal/orm` (`.bin` / `.jpg`) | Kachelbilder (Stahl 1024², Ziegel 512²), ASTC im iPhone-Bau, JPG als Ersatz |
| `helden.json` | Grundrisse mit y0/y1 (dort wird das Fotonetz beim Laden ausgeschnitten, samt Prismen und landbaren Flächen), Startpunkte, Durchflüge je Feld unter den Leitungen, Kern-Umriss für Variante (b), Messwerte, Quellen |
| `kollision.json`, `rohre.json`, `landbar.json` | Prismen, Kapseln für schräge Rohre, landbare Flächen (Aussichtsplattform Hochofen 5 y 56,40, Gasometerdach y 22,43) |
| `hallen.glb`, `hallen_kollision.json` | Fassung (b), seit 24.12. Standard (`kern.frei: true` in `helden.json`, Rückweg `?kern=foto`): 32 LoD2-Teile im Parkkern, Prismen mit Namen „Gebäude“ |

Im iPhone-Bau zusammen 5,71 MB.

### Verfahren

- **Messen:** Formen an die Laserpunkte angepasst: Kegel (Kamine), Kreis (Gasometer, Ofenkörper, Winderhitzer Nord, Rohre), Kugel an die Hauben (Winderhitzer Hochofen 5), RANSAC-Gerade (Fallrohr), kleinstes Rechteck und Höhenmedian (Plattformen), Höhenhistogramm (Bühnen). Restfehler 0,07–0,9 m.
- **Bauen:** Modelle in Python aus den Maßen erzeugt, nicht in Blender; ein Material und ein Netz je Held und Stufe.
- **Einbau:** Beim Laden schneidet `fotonetzSchneiden` das Fotonetz in den Heldengrundrissen aus (Dreieck, wenn sein Schwerpunkt im Umriss und zwischen y0 und y1 liegt), dazu die Prismen und landbaren Flächen des Fotonetzes dort.

### Nicht echt

- **Hochofen 1 und 2:** Lage, Plattformhöhen (59,72 / 59,01 m) und Gichtgasrohre sind gemessen. Gerüst und Ofenprofil sind verkleidet und im Laser kaum getroffen, deshalb in der Bauart von Hochofen 5 gebaut. Staubsack, Fallrohr und der Verbindungsbau zwischen beiden fehlen; dort steht weiter das Fotonetz.
- **Gewählte Maße:** Fallrohr Hochofen 5 mit r 1,6 m, schlanker als gemessen (1,99 m); Mantel der Winderhitzer r 4,6 m bzw. 3,55 m, weil die Mantelpunkte dünn sind.
- **Nach Bauart, nicht vermessen:** Geländer, Treppen, Leitern, Blasformen, Mannlöcher. Die Bühnen liegen in gemessenen Höhen.
- **Fehlt:** Schrägaufzug und Bandanlage an Hochofen 5 (im Laser keine Schräge zur Gicht gefunden), ein senkrechtes Rohr bei (9,69 / −36,26).
- **Sitz am Boden:** Der Fuß von Hochofen 1/2 schwebt stellenweise bis 0,57 m über dem Gelände, der Gasometer steckt 1,1 bis 1,65 m im Gelände. An dünnen Stützen von Hochofen 1 dringt die Drohne bis 2,3 m ein, bevor sie abprallt (Prüfung 24.12., offen).
- **Hallen im Kern (Fassung b, Standard):** LoD2-Kästen in einer Wandfarbe ohne Fenster und Dachrand, Dächer aus dem Luftbild; die Dächer lassen sich 0,56 bis 0,7 m tief durchfliegen, bevor der Aufprall greift. Bunker, Bandbrücken und Schrägaufzüge im Kern fehlen; außerhalb des Kerns stehen sie als Laserblöcke (Abschnitt „Park ohne Fotonetz“).
- **Fotonetz-Reste** am Gasometer sind behoben (Schnitt r 28,9 m bis y 60, Commit bae2d2c) und im Park ohne Fotonetz ohnehin weg.

## Park ohne Fotonetz (Baustein Anlagen, Nachbesserung 24.12., Standard)

Ausführlich: `docs/BERICHT-duisburg-anlagen.md` (nicht im Repo). Skripte in `daten/duisburg/anlagen/`: `park_bloecke.py` (Blöcke aus dem Laser) → `park_bauen.py` (Kopie von `helden/hallen_bauen.py`: Hallen und Blöcke kleiden, Prismen, Landeflächen) → `park_durchfluege.py` (Durchflüge unter aufgeständerten Blöcken). Gerechnet auf dem Mac mini in den Rohdaten (nicht im Repo), Aufrufe im Bericht. Lader: `src/karten/duisburg_bau.js` (Abschnitt `park` in `anlagen.json`; `?anlagen=foto` oder `park.frei: false` holt das Fotonetz zurück).

### Quellen

| Quelle | Lizenz | genutzt für |
|---|---|---|
| Geobasis NRW: 3D-Messdaten Laserscanning, 4 LAS-Kacheln `3dm_32_345…346_5705…5706_1_nw.laz` (Befliegung 18.02.2025), Klassen 20 (Bauwerk), 17 (Brücke), 2 (Boden) | dl-de/zero-2-0 | Lage, Ober- und Unterkante der Blöcke (Raster 0,5 m, um 30,75° gedreht wie die LoD2-Kanten im Werk), aufgeständert oder massiv |
| Geobasis NRW: 3D-Gebäudemodelle LoD2 (wie Umland) | dl-de/zero-2-0 | Hallen außerhalb des Kerns, die `gebaeude_bauen.py` in der Zone der Anlagen weglässt |
| Geobasis NRW: DOP10 2024 RGBI (NDVI wie `anlagen_laub.py`) | dl-de/zero-2-0 | Baumkronen, die der Laser als Bauwerk führt, fallen weg |
| Geobasis NRW: 3D-Mesh 2024 (Stufe nah) | dl-de/zero-2-0 | nur als Maske: Blöcke nur dort, wo das Fotonetz ein Bauwerk zeigt (Ruinen und Fehlklassen im Wald bleiben draußen); im Spiel nicht geladen |
| DGM1 2025 (`boden/hoehe.bin`) | dl-de/zero-2-0 | Fuß der Wände und Höhe über Grund |
| DRIFT-Bestand: Berliner Fassaden (Stil `band` ohne Fenster), Luftbild der Karte auf den Dächern | wie dort | Wände und Dächer |

### Dateien in `assets/duisburg/anlagen/`

| Datei | Inhalt |
|---|---|
| `park.glb` | 683 Teile (113 LoD2-Hallen mit 127 Teilen, 464 massive und 92 aufgeständerte Blöcke), 48.922 Dreiecke in 69 Knoten (Kacheln 150 m), 2,79 MB (gzip 0,86 MB) |
| `park_kollision.json` | 1.968 Prismen `[umriss, unten, oben, name]` (Hallen „Gebäude“, Blöcke nach Lage: Möllerbunker, Krokodil, Sinteranlage, Rohrbrücke …), geneigte Hallendächer in Streifen von 0,35 m |
| `park_landbar.json` | 392 landbare Flächen (flache Kronen ab 4 m², zusammen 25.074 m²) |
| `anlagen.json` → `park` | Dateinamen, Landeplatz `moellerbunker` (53,75 / y 8,0 / −201,75), drei Durchflüge: unter der Bandbrücke am Möllerbunker, unter der Rohrbrücke Nordost, unter der Rohrbrücke an der Emscherhalle (je 14–30 m, Decke auf 100 % der Strecke sichtbar) |

### Nicht echt

- **Blöcke statt Bauwerke:** Bunker, Mauern, Kran und Brücken sind gestufte Blöcke aus 0,5-m-Zellen (Höhen auf 2 m bzw. 1 m gerundet, Mehrheitsfilter), Beton- und Rosttöne aus einer Palette, Dächer aus dem Luftbild. Gitter, Geländer, Treppen, Leitern und Seile fehlen. Kleinere Anlagen (z. B. die Mitte des Klärbeckens) sind nur Blockformen.
- **Brücken schweben** ohne Stützen (aus dem Laser versucht und verworfen: lose Stelen ohne Deck); Decks schräg zur Werksrichtung haben gestufte Kanten.
- **Hallen:** LoD2-Kästen wie im Kern, Wandfarbe aus der Palette des Stils `band`, ohne Fenster.
- **Bäume** (`baeume.json`) sind noch gegen die Prismen des Fotonetzes freigestellt, nicht gegen `park_kollision.json`; das Spiel nimmt Bäume in Hindernissen beim Laden heraus.

## Spiel: Startpunkte, Ideallinien, Pilotenblicke (Hauptsitzung und Abschluss)

- **Startpunkte** (`src/karten/duisburg.js`): Lage aus OSM-Plätzen und `RAHMEN.json`, Höhen aus den landbaren Flächen (Aussichtsplattform Hochofen 5 y 56,40 aus dem Laser, Gasometerdach y 22,43, Mauerkrone Möllerbunker y 8,0 + 3 m), Kurs und Menüblick gewählt.
- **Ideallinien** (`src/linien/duisburg.js`): Hochofenrunde, Hüttenrunde, Kaminslalom. Verlauf erfunden (Vorschlag), geplant gegen DOM1 2025, die Prismen und die Heldenbauten; geprüft im Spiel gegen alle Hindernisse (`test/duisburg.cjs` „linie_frei“, `tools/linie_pruefen.cjs` des Strangs Linie).
- **Pilotenblicke** (`test/duisburg_ansichten.cjs`; verkleinert in `docs/bilder/duisburg/`, nicht im Repo): Bildschirmfotos des Spiels, nichts nachbearbeitet.

### Nicht echt

- Startpunkte, Kurse, Menüblicke und Linien sind Spielgestaltung, keine Wege oder Flugrouten vor Ort.
