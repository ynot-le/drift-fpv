# Quellen Karte 0 „Cinque Torri“ (DRIFT FPV, Nachtbau 23./24.12.2026)

Ein Abschnitt je Baustein (Rahmen und Gelände, Boden, Türme, Gebäude, Wald, Fernsicht, Zusammenbau, Nachbesserung Boden und Fernsicht, Abschluss); jeder Baustein schreibt nur seinen Abschnitt. Koordinaten überall: x = E − 732600, z = 5154900 − N, y = H − 2100, EPSG:32632 (UTM 32N), Gitternord ohne Drehung (`docs/VERTRAG-cinque.md`, nicht im Repo). Kein Luftbild von AGEA, keine Google-Daten.

Die App ist privat. Alles läuft offline, das Spiel ruft nichts aus dem Netz ab.

## Baustein Rahmen und Gelände: Koordinatenrahmen, Höhenmodell, Seen

Gilt für `assets/cinque/boden/hoehe.bin`, `assets/cinque/boden/gelaende.json` und `RAHMEN.json` sowie die Zwischenstände `gelaende/dgm_spiel.tif`, `dgm_umland.tif`, `dgm_fern.tif` (Rohdaten auf dem Mac mini, nicht im Repo, für die anderen Bausteine). Skripte in `daten/cinque/` (laufen auf dem Mac mini, Aufruf im Kopf): `umrechnung.py` (Spielkoordinaten), `gelaende_pst_laden.py`, `gelaende_veneto5_laden.py`, `gelaende_tin_laden.py` (Laden), `gelaende_mosaik.py` (Zusammensetzen), `gelaende_hoehe.py` (`hoehe.bin`, `gelaende.json`), `gelaende_rahmen.py` (`RAHMEN.json`), `gelaende_kontrolle.py` (Höhen, Schummerung). Prüfung im Repo: `node test/gelaende_cinque.cjs`.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Ministero dell’Ambiente e della Sicurezza Energetica (MASE), Geoportale Nazionale: Piano Straordinario di Telerilevamento Ambientale (PST-A Estensione 2008), LiDAR-DTM 1 m, Befliegungen „Area Dolomitica“ (Vertrag 145) und „Veneto“ (Vertrag 140); 50 Kacheln 0,01° × 0,01° in EPSG:4326 | CC BY 4.0, Nennung „MASE – Geoportale Nazionale“ | Flugtage 21.05.2009 bis 13.10.2010 | Gelände 1 m in der Nordosthälfte des Rasters (56,1 %: Türme, Wiesen um die Hütten, Ra Gusela, Lagazuoi-Fuß) |
| Regione del Veneto, Infrastruttura dei Dati Territoriali (IDT2): DTM LIDAR 5 m, Provinz Belluno, Fuso 12 (EPSG:6876), ESRI-ASCII-Kacheln `12_2K_<nr>` | IODL 2.0, Nennung „Regione del Veneto – IDT2“ | Abruf 23.12.2026 | Gelände in der Südwesthälfte des Rasters (43,9 %: Passo Falzarego, Col Gallina, Croda Negra, Averau, Nuvolau), Umland bis 8 km |
| INGV: TINITALY 1.1, 10 m (Tarquini S., Isola I., Favalli M., Battistini A., Dotta G. (2023): TINITALY, a digital elevation model of Italy with a 10 meters cell size, Version 1.1, doi:10.13127/tinitaly/1.1), WCS in EPSG:32632 | CC BY 4.0 | Version 1.1 | Umland außerhalb der Veneto-Kacheln (Südtirol im Nordwesten), Kulisse bis 20 km (`dgm_fern.tif`, 30 m); im Rasterbereich 0 % |
| OpenStreetMap-Mitwirkende, eine Overpass-Abfrage (Gipfel, Hütten, Pässe, Sättel, Lifte, Seen; Rechteck 46,47–46,55° N, 11,97–12,10° O) | ODbL 1.0 | Abfrage 23.12.2026 | Lage der Türme, Hütten, Pässe, Gipfel und Lifte in `RAHMEN.json`; Umrisse von Lago de Limedes und Lago Bain de Dones |
| PROJ/pyproj | MIT | — | Umrechnung EPSG:4326 / 6876 → 32632 |

### Verarbeitung

- Alle Quellen auf die Spielgitter umgerechnet (bilinear, PST im 1-m-Raster siehe nächster Punkt): Raster 1 m (x/z −2560…2560), Umland 5 m (±8000 m), Kulisse 30 m (±20010 m). Höhen orthometrisch wie geliefert, keine Geoid-Korrektur nötig.
- **PST-DTM ohne Gittermuster (Stand 2, 24.12.):** Der Anbieter hat sein 1-m-Gitter in UTM 32N mit dem nächsten Nachbarn auf 0,00001° (0,77 × 1,11 m) umgerechnet: 23–24 % der Nachbarpixel in Ost sind exakt gleich, jede neunte Zeile des Originals fehlt. Im Gelände wurde daraus ein Sägezahn mit Rillen im Abstand von 9,3 m samt Oberwellen (im Mittel 5 cm, an steilen Hängen bis 70 cm hoch), im Streiflicht eine Schraffur. `gelaende_pst_gitter.py` gewinnt das Originalgitter zurück: Lage je Befliegung aus den doppelten Pixeln (Vertrag 145: Knoten bei E +0,86 m, N +0,07 m; Vertrag 140: +0,95 m, +0,32 m; 98–99 % der Paare bestätigen sie), je Knoten das Pixel mit der Mitte am nächsten, fehlende Knoten kubisch aus den Nachbarzeilen, dann bilinear mit festem Versatz auf das Spielgitter. Prüfung (`gelaende_kontrolle.py`): stärkste Spitze im Spektrum der PST-Blöcke von 76 auf 5,9 (Faktor über der Umgebung), Gipfel und Hütten wie Stand 1 auf ±0,1 m.
- Reihenfolge PST vor Veneto vor TINITALY. Die untere Quelle wird vor dem Einsetzen an die obere angeglichen (glattes Versatzfeld aus 16-m-Blöcken, Glättung 60 m), die Ränder über 20 m weich überblendet.
- Seen: Spiegel = 5-%-Wert der Höhen in einem Ring 0–3 m um den OSM-Umriss, Fläche innen flach auf den Spiegel gesetzt.
- `hoehe.bin`: grober Block 2 m über das ganze Raster, feiner Block 1 m um Türme, Hütten und Averau (x 0…2560, z −1024…1024), Naht linear zwischen den groben Punkten (Format in `docs/VERTRAG-cinque.md`, nicht im Repo).
- Geprüfte Höhen (Raster, Soll aus Karten/OSM): Torre Grande 2361,6 (2361,7), Nuvolau 2576,3 (2575), Averau 2645,9 (2648), Passo Falzarego 2104,3 (2105), Lagazuoi Piccolo 2778,9 (2778), Croda Negra 2517,3 (2518), Ra Gusela 2594,5 (2595), Rifugio Cinque Torri 2136,3 (2137), Rifugio Scoiattoli 2256,3 (2255), Rifugio Averau 2415,4 (2413), Rifugio Nuvolau 2573,3 (2575). Alle auf ±3 m.

### Nicht echt

- **Seetiefe erfunden:** Die Spiegel sind gemessen (Lago de Limedes 2171,7 m, Lago Bain de Dones 1889,7 m: 5-%-Wert des Uferrings, die Wasserfläche im PST-DTM liegt flach auf denselben Höhen; die 1897 m in OSM für den Bain de Dones stimmen nicht). Die Tiefe ist unbekannt, das Spiel tieft das Raster 1,2 m ein.
- **Übergänge zwischen den Quellen** angeglichen und überblendet: Auf rund 20 m entlang der Grenze PST/Veneto (diagonal durch das Raster) ist das Gelände eine Mischung, die Veneto-Seite ist auf 5 m geglättet (Felskanten dort weicher, Gipfel bis 2–3 m zu niedrig, etwa Averau).
- **Naht zwischen 2-m- und 1-m-Block**: Auf dem Rand des feinen Blocks liegen die Zwischenpunkte auf der Geraden zwischen den groben Punkten (an Felskanten bis 2,7 m vom Messwert entfernt, auf einer Linie von 1 m Breite).
- **Fehlende Zeilen im PST-DTM**: Jede neunte Zeile des Originalgitters fehlt in der Lieferung (Umrechnung des Anbieters); sie ist kubisch aus den Nachbarzeilen ergänzt (10 % der PST-Punkte).

## Baustein Boden: Bodenbilder, Maske, Sonne

Gilt für `assets/cinque/boden/karte.*`, `fein.*`, `maske.*`, `waldboden_farbe.*` und `boden.json`. Skripte in `daten/cinque/` (Mac mini, Aufruf im Kopf): `boden_s2_suche.py`, `boden_s2_laden.py` (Sentinel-2), `boden_laden.py` (WorldCover, OpenStreetMap), `boden_grundlagen.py` (alles auf das Spielgitter), `boden_farben.py` (Anteile und Farben je Belag), `boden_bild.py` (Bilder, Maske, ASTC, `boden.json`; `probe` für Ausschnitte mit Spielansicht). Rohdaten und Zwischenstände (nicht im Repo).

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Copernicus Sentinel-2 L2A (ESA), Szene `S2A_32TQS_20230811_0_L2A` (Kachel 32TQS), Bänder B2, B3, B4, B8 und Szenenklassen (SCL) mit 10 m, abgerufen als Cloud-Optimized GeoTIFF über Earth Search (Element 84, AWS Open Data, Sammlung `sentinel-2-l2a`); Suche über 39 Sommerszenen 2021–2025, gewählt die wolken- und schneefreie | Copernicus-Datenlizenz (frei, Nennung „enthält veränderte Copernicus-Sentinel-Daten 2023“) | Aufnahme 11.08.2023 vormittags (Sonne 56,6° hoch, Azimut 154°) | Farbe des Bodens je 10-m-Zelle; Anteile Baum, Wiese, Fels/Geröll je Zelle (Entmischung mit Nahinfrarot) |
| ESA WorldCover 2021 v200, 10 m (Kacheln N45E009, N45E012) | CC BY 4.0, „© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium“ | 2021 | Kronendach dort, wo es keine Kronenhöhe gibt (Südwesthälfte): Anteil Klasse „Bäume“ je Zelle, geeicht am gemessenen Teil (Deckung = 0,58 × Anteil); im Rasterbereich Wald 40 %, Grasland 44 %, offener Boden 10 %, Moos/Flechten 6 % |
| Kronenhöhe des Bausteins Bäume (`wald/kronen_spiel.npz` in den Rohdaten, nicht im Repo: CHM 2021 Cortina, Regione del Veneto, IODL 2.0; sonst nDSM aus MASE/PST-LiDAR, CC BY 4.0) | wie dort | 2009–2021 | gemessenes Kronendach (Höhe ≥ 1 m) im Bild und als Baumanteil je 10-m-Zelle |
| Baumliste des Bausteins Bäume (`baeume.json`: Lage, Höhe, Kronenbreite, Art) | wie dort | 24.12.2026 | Kronen im Bild genau unter den Bäumen des Spiels, Farbe je Art |
| Gelände des Bausteins Gelände (`dgm_spiel.tif`, 1 m) | wie dort | Stand 1 | Hangneigung, Krümmung, Falllinie: Fels ab 36–50°, Geröllstreifen und Rasenzungen in Falllinie, leichte Verdeckung in Rinnen |
| OpenStreetMap-Mitwirkende, eine Overpass-Abfrage (Rechteck 46,455–46,565° N, 11,95–12,125° O: Straßen, Wege mit `surface`/`tracktype`/`sac_scale`, Pisten, Lifte, Gebäude, Parkplätze, Gewässer, `natural=scree/bare_rock/cliff`, Landnutzung) | ODbL 1.0 | Abfrage 23.12.2026 | Straßen und Wege (Breite nach Klasse, Belag Asphalt/Kies/Erde/Fahrspur), Parkplätze, Kies um Hütten, Bäche, Seen, Pisten (glattere Wiese), Fels an Klippen |
| Poly Haven (CC0): `aerial_rocks_01`, `aerial_rocks_04`, `rocky_terrain_02`, `aerial_grass_rock` (Wiese mit Steinen, Muster der Grenze Wiese/Geröll), `rocks_ground_01`, `rocks_ground_06`, `aerial_ground_rock` (Geröll), `marble_cliff_04`, `marble_cliff_05` (Fels), je Diffusbild 2k; `forest_leaves_04` (Streubild Waldboden, dieselbe Datei wie am Teufelsberg) | CC0 1.0 | Abruf 23.12.2026 | Feinstruktur unter der 10-m-Zelle: nur Helligkeitsverlauf um den Mittelwert 1, die Farbe bleibt die des Satelliten |

### Verarbeitung

- Sentinel-2 ist bei Earth Search schon auf den neuen Nullpunkt gebracht (`boa_offset_applied`): Reflexion = Wert × 0,0001. L2A ist geländekorrigiert, eine weitere Korrektur war nicht nötig (Wiesen und Wald zeigen fast keine Abhängigkeit vom Einfallswinkel). Schlagschatten der Aufnahme aus dem DGM (0,4 % der Fläche) zählen nicht für die Farben.
- Entmischung je 10-m-Zelle (drei Endglieder aus reinen Zellen: Baum, Wiese, Fels): Baumanteil = Kronen der Baumliste, gemessenes Kronendach und (ohne Messung) WorldCover-Wald, genau so, wie das Bild sie malt; der Rest Wiese/Fels aus R, G, B, NIR. Steinanteile unter rund 10 % gehen an die Wiese (Streuung des Grasspektrums). Im Mittel Baum 25 %, Wiese 62 %, Fels/Geröll 13 %. Je Belag ein glattes Farbfeld (gewichtete Ausgleichsrechnung im Fenster σ 25 m), das die Zellfarbe zurückgibt (mittlerer Fehler 0,005 Reflexion).
- Bild: innerhalb jeder Zelle wird so viel Wiese gemalt, wie der Satellit zeigt; wo, entscheidet ein Muster aus Poly-Haven-Luftaufnahmen, Gelände (steil, Rücken, Kanten eher Stein) und Rauschen, auf Hängen in Falllinie gestreckt. Fels ab 36–50° Neigung. Kronen aus der Baumliste (Kuppel, Nadelstruktur, Farbe je Art um die Waldfarbe des Satelliten), dazu das gemessene Kronendach und in der Südwesthälfte nachempfundene Kronen nach WorldCover. Waldboden (Maske B) nur unter Bäumen der Liste und nur im Bestand (Kronendeckung im Umkreis von rund 6 m über 30–55 %), unter einzelnen Bäumen auf der Wiese bleibt Gras. Wege und Plätze aus OSM darüber.
- Das Spiel ändert die Bodenfarbe im Shader (`bodenMaterial`: Entschatten, Deckeln, Grünverstärkung, Entsättigung, Maske). Die Bilder sind mit der Umkehrung dieses Shaders vorverzerrt (10 Schritte, Restfehler unter 0,001), damit im Spiel die Reflexion des Satelliten ankommt.
- Weltkoordinaten für alle Muster: `karte` (4096², 1,25 m, ganzer Rasterbereich) und `fein` (5120², 0,5 m, x 0…2560, z −1024…1536 mit Türmen, Hütten, Averau und Nuvolau) zeigen an derselben Stelle dasselbe, ohne Naht. Das Feinbild wird mit der Maske umgekehrt, die das Spiel liest (`maske.jpg`, 1,25 m).
- ASTC 8 × 8 mit allen Mip-Stufen (`tools/astc.swift`), SHA-1 des JPG am Ende: `karte.bin` 5,3 MB, `fein.bin` 8,3 MB, `maske.bin` 5,3 MB (gezippt 2,4 MB), `waldboden_farbe.bin` 0,3 MB (8 × 8 statt 4 × 4 wie am Teufelsberg). `fein.jpg` ist für Browser ohne ASTC auf 4096 Bildpunkte verkleinert, `fein.bin` hat die volle Größe. Die JPG sind nur Ersatz für Browser ohne ASTC (`maske.jpg` mit Farbunterabtastung, 9,6 MB). Karte Cinque Torri im Bau der iPhone-Fassung damit 71,7 MB (Stand 24.12., 01:40, mit Felsen, Hütten, Bäumen und Fernsicht).

### Nicht echt

- **Kein Luftbild:** Das Bodenbild ist zusammengesetzt. Echt sind die Farben und Anteile je 10-m-Zelle (Sentinel-2), die Lage der Wege, Gebäude, Gewässer und Bäume und das Gelände. Die Verteilung innerhalb der Zelle (welcher Meter Wiese, welcher Stein ist), einzelne Steine, Geröllstreifen, Schichtbänder im Fels und Nadelstruktur sind nachempfunden.
- **Sonne frei gewählt** wie in `src/karten/cinque.js`: klarer Sommertag Ende Juli gegen 11 Uhr, Gitter-Azimut 128°, Höhe 54°. Im Bild sind keine Schatten gemalt (die zeichnet das Spiel), nur leichte Verdeckung in Rinnen.
- **Wegbreiten** nach OSM-Klasse geschätzt, wo OSM keine Breite nennt (Passstraße 6,5 m, Nebenstraße 4,5 m, Fahrweg 3,2 m, Pfad 0,9–1,2 m); Kletter- und Alpinpfade (`sac_scale` `demanding_alpine_hiking`, `difficult_alpine_hiking`) nicht gemalt.
- **Kronen** stehen genau unter den Bäumen von `baeume.json`; in der Südwesthälfte sind diese Bäume selbst nachempfunden (siehe Baustein Bäume), und weil die Liste dort dünner ist als der Wald im Satellitenbild, malt das Bild dort zusätzliche flache Kronen (ohne 3D-Baum).
- **Grasfarbe** ist die vom 11.08.2023; Pisten etwas glatter und heller als die übrige Wiese.

## Baustein Türme: Felstürme aus dem Scan

Gilt für `assets/cinque/felsen/` (`felsen.glb`, `felsen_farbe.jpg`/`.bin`, `felsen_orm.jpg`/`.bin`, `kollision.json`, `landbar.json`, `felsen.json`) und für die Absenkung des Geländes unter den Türmen (`gelaende/aenderung_tuerme.tif` in den Rohdaten, nicht im Repo, eingesetzt von `daten/cinque/gelaende_hoehe.py` in `assets/cinque/boden/hoehe.bin`; Marke `gelaende/FERTIG_TUERME`). Skripte in `tools/tuerme/` (Mac mini, Python mit `-I`, Aufruf im Kopf jeder Datei): `scan_lesen.py` (OBJ lesen), `lidar_laden.py` und `lidar_mosaik.py` (PST-LiDAR laden, auf 0,5 m), `einpassen.py` (Scan ins LiDAR), `trennen.py` und `schneiden.py` (Türme trennen, Fuß schneiden, Boden ohne Türme), `atlas.py`, `atlas_dicht.py` und `textur.py` (Farbbild), `backen.py` (Verdeckung), `bl_stufen.py` (Blender: Stufen), `glb_bauen.py` (GLB), `kollision.py` (Scheiben, landbare Flächen), `pruefen_strahlen.py` (Bild gegen Aufprall), `licht_messen.py` (Licht vom Aufnahmetag im Farbbild), `gelaende_absenken.py` (Gelände), `felsen_json.py`. Rohdaten und Zwischenstände (nicht im Repo), der Scan dort im Original unverändert.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Amerigo Corradetti: „Cinque Torri (Five Towers)“, Sketchfab, Fotogrammetrie-Modell der fünf Türme (OBJ, 1,11 Mio. Dreiecke, ein Farbbild 16384²) | CC BY 4.0, Nennung „Cinque Torri (Five Towers) by Amerigo Corradetti, licensed under CC BY 4.0“ | vom Projekt geladen, Kopie unverändert in den Rohdaten (nicht im Repo) | Form und Farbe der Torre Grande, Torre Seconda (Romana, Lusy, Barancio), Torre Latina, Torre Quarta (Alta, Bassa) und Torre Inglese |
| MASE, Geoportale Nazionale: PST-A LiDAR 2009/2010, DTM 1 m (`dtm_1x1`) und DSM erste Echos 1 m (`dsm_first_1x1`), Kacheln D46501204, D46501205, D46511204, D46511205 (Vertrag 140 Veneto), anonym über die Download-Schnittstelle von sim.mase.gov.it | CC BY 4.0, Nennung „MASE – Geoportale Nazionale“ | Befliegung 2009/2010 (Kacheldatum 29.09.2009–02.02.2010) | Einpassung des Scans (DSM), Boden ohne Türme und Fuß der Türme (DTM) |
| OpenStreetMap-Mitwirkende (über `RAHMEN.json`) | ODbL 1.0 | Abfrage 23.12.2026 | Namen der Türme |
| meshoptimizer (Arseny Kapoulkine), Python-Anbindung 0.2.30a0 | MIT | — | Packen des GLB (`EXT_meshopt_compression`, im Spiel entpackt der Decoder aus three.js) |
| Blender 5.3.1 | GPL (nur Werkzeug) | — | Vereinfachen der Stufen |

### Verarbeitung

- **Einpassung:** Die Oberseite des Scans (höchster Punkt je 1-m-Zelle) ist mit robuster Ausgleichsrechnung auf das DSM gesetzt: Drehung um die Senkrechte 2,04°, Maßstab 0,9983, Verschiebung in Lage und Höhe (Höhe −51,4 m: der Scan trägt ellipsoidische Höhen). Restfehler gegen das DSM: Median 0,36 m, 75 % der Zellen unter 1 m, 85 % unter 3 m (der Rest an Wänden und Überhängen, wo das DSM eine Zelle breit verschmiert); gegen das DTM Median 0,40 m. Spitze der Torre Grande im Scan 2361,2 m (DTM 2361,7 m, OSM 2361 m).
- **Türme trennen:** Boden ohne Türme G = DTM, in Felszellen (DTM mehr als 1 m über einer glatten Fläche) harmonisch aus dem Rand gefüllt. Die Türme hängen über G + 0,4 m zusammen; jedes Dreieck gehört dem Turm, in dessen Einzugsgebiet (Wasserscheide von den fünf Gipfeln aus) es liegt. Kleine Brocken (unter 4 m hoch oder unter 200 Dreiecken) sind weggelassen.
- **Fuß:** Der Scan ist bei G + 0,4 m geschnitten (darunter liegt im Scan die Wiese). An den offenen Rändern nahe am Boden setzt eine Schürze die Fläche des Randdreiecks nach außen fort, mindestens 35° geneigt und höchstens 1,5 m weit, bis sie 0,5 m im Gelände des Spiels steckt, und geht von dort senkrecht 3 m tiefer (`gemein.auslauf`; Nachbesserung 24.12., vorher ein senkrechter Vorhang bis G − 3 m mit senkrecht gestreckter Randfarbe). Richtungen entlang des Rands gemittelt, fast gleiche Ecken zusammengelegt: Auslauf im Median 0,68 m weit und 51° geneigt, alle Enden im Gelände; 55 von 3680 Bändern der Stufe nah kreuzen sich, alle 0,5 m unter dem Gelände. Die Schürze ist der zweite Teil jedes Netzes (Material `fels_schuerze`). Das Gelände ist unter dem Scan auf G abgesenkt (26 187 m², im Mittel 39 m, höchstens 135 m): Fuß 0,40 m über dem Gelände im Median, nirgends ein Spalt.
- **Stufen:** nah 208 679, mittel 61 463, fern 12 568 Dreiecke mit Schürze (Blender, Kantenkollaps). Die Nähte zwischen den Türmen sind beim Vereinfachen festgehalten, so wechselt jeder Turm seine Stufe einzeln ohne Risse. Lage als int16 je Netz (Rundung höchstens 1,3 mm), Normalen int8, UV uint16, gepackt mit meshopt: 2,3 MB.
- **Farbbild:** Atlas 4096² aus dem Originalbild 16384²: die 330 Inseln nach ihrer Form neu gepackt (Skyline mit Profilen je Spalte, Drehung in 90°-Schritten, nicht gespiegelt, 68 % belegt): 10,2 Bildpunkte je Meter Fels (Original 15,2). Die ungenutzten Flächen sind mit den Farben der Nachbarn gefüllt (Push-Pull), damit die Verkleinerungsstufen keine Fugen zeigen. Probe: Farbe je Dreieck gegen den ersten Atlas im Median 3 von 255. ASTC 8 × 8 mit allen Stufen (`tools/astc.swift`), SHA-1 des JPG am Ende. UV mit v = 0 unten wie `bildTextur`, das Spiel spiegelt nicht.
- **Verdeckung (`felsen_orm`):** 1024², R = Umgebungsverdeckung aus der Form des Scans (24 Strahlen je Texel, kosinusgewichtet, bis 6 m), G = Rauheit 1, B = Metall 0; ASTC 8 × 8. Kein Normalenbild: Die Stufe nah ist schon der ganze Scan der Türme (Kanten im Median 1,2 m), feinere Form gibt es nicht.
- **Aufprall:** waagrechte Scheiben von 0,25 m aus dem sichtbaren Netz (Stufe nah, Schnitt in der Scheibenmitte, innen/außen über einen senkrechten Strahl), Umriss auf 10 cm vereinfacht, Löcher durch Teilen entfernt, Teile ganz im Boden weggelassen: 6880 Scheiben (die Schürze darin ohne die Glättung, mit Dreiecken an den Übergängen zu den senkrechten Schürzen, damit jeder Schnitt geschlossen ist). Landbar sind 102 flache Felsflächen ab 2 m² (zusammen 549 m², Neigung unter 18°, mindestens 6 m über dem Boden). Prüfung `pruefen_strahlen.py` (3418 Strahlen von außen, Regel wie im Spiel): 3413 treffen Bild und Aufprall auf 0,2 m gleich, 0 unsichtbare Wände, 5 Löcher im Aufprall.

### Nicht echt

- **Fuß und Boden unter den Türmen:** Die untersten 0,4 m über dem Gelände sind gestreckte Randfarbe des Scans; die Schürze ist in der Form geschätzt (Fortsetzung der Randfläche) und trägt die weiche Randfarbe mit dem Felsbild der Wände, nicht gemessen. Der Boden unter und zwischen den Türmen ist aus dem Rand gefüllt (das LiDAR sieht dort nur die Türme), in engen Spalten also geschätzt.
- **Licht im Farbbild:** Das Bild des Scans trägt Licht und Schatten vom Tag der Aufnahme (Südwände im Bild 0,222, Nordwestwände 0,149, nach oben 0,296 linear). Das Spiel teilt den Teil heraus, der von der Ausrichtung abhängt (je Kanal linear in der Normale angepasst, `licht_messen.py`, waagrecht zu 75 %, senkrecht zu 40 %), hebt die Helligkeit des Dolomits um 30 % und gibt Rückstrahlung vom Boden dazu (Nachbesserung 24.12.). Schlagschatten der Aufnahme bleiben im Bild.
- **Weggelassen:** kleine Brocken am Fuß; drei winzige Löcher im Scan oben an den Türmen bleiben offen.
- **Aufprall angenähert:** Scheiben von 0,25 m mit 10 cm Umrissgenauigkeit; an flachen Simsen weicht er bis etwa 0,2 m vom Bild ab.

## Baustein Gebäude: Hütten, Fassaden, Lifte

Gilt für `assets/cinque/gebaeude/` (`gebaeude.glb`, `kollision.json`), `assets/cinque/fassaden/` (acht Stile `alpin_*`: `_farbe`, `_normal`, `_orm` als `.jpg` und `.bin`, `fassaden.json`) und `assets/cinque/lifte/` (`lifte.glb`, `kollision.json`). Skripte (Mac mini, Aufruf im Kopf): `daten/cinque/gebaeude_polyhaven.py` (Materialbilder laden), `tools/fassaden/alpin_textur.py` (Fassaden- und Dachstile), `daten/cinque/fassaden_astc.sh` (ASTC), `daten/cinque/gebaeude_bauen.py` (Häuser und Kollision), `daten/cinque/lifte_bauen.py` (Lifte und Kollision). Zwischenstände auf dem Mac mini, in den Rohdaten (nicht im Repo): `gebaeude/out/` (`umrisse.json`, `gebaeude.json` mit der Stilliste), `lifte/out/lifte.json` (je Lift Länge, Stützen, Höhen) und `lifte/profile.png` (Längsschnitte).

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Regione del Veneto, IDT: Edifici del Veneto (Carta Tecnica Regionale, Layer `rv:edifici_veneto_feb2022`, WFS `idt3-geoserver.regione.veneto.it`, EPSG:7795) | IODL 2.0, Nennung „Regione del Veneto – IDT“ | Februar 2022, Abruf 23.12.2026 | 177 Grundrisse im Rasterbereich |
| OpenStreetMap-Mitwirkende, eine Overpass-Abfrage (Gebäude, Hütten, Gasthäuser, Lifte mit Stützen und Stationen; Rechteck 46,47–46,56° N, 11,97–12,10° O) | ODbL 1.0 | Abfrage 23.12.2026 | 140 weitere Grundrisse (darunter Liftstationen und 30 Ruinen), Namen und Art (Hütte, Kapelle, Station, Ruine); neun Lifte: Linie, Stützen, Plätze je Sessel, Förderleistung, Fahrzeit |
| Oberfläche aus dem Baustein Wald (`kronen_spiel.npz`: CHM 2021 Cortina, Regione del Veneto, IODL 2.0; sonst nDSM aus MASE/PST-LiDAR, CC BY 4.0) | wie dort | 2009–2021 | Traufe und First von 48 Gebäuden; 39 kleine Grundrisse, die dort unter 1,8 m bleiben, sind Mauerreste |
| Gelände des Bausteins Gelände (`dgm_spiel.tif` 1 m, `dgm_umland.tif` 5 m) | wie dort | Stand 1 | Fußhöhe jeder Wandecke (`_SOCKEL`), Höhe der Stützen und Seile |
| Poly Haven: `rustic_stone_wall_02`, `old_planks_02`, `plastered_wall_02`, `medieval_wood`, `concrete_wall_004` (je 1k: Farbe, Normale GL, Rauheit, Verdeckung) | CC0 1.0 | Abruf 23.12.2026 | Grundbilder der Fassaden- und Dachstile |

### Verarbeitung

- **Edifici liegt rund 5,7 m neben dem LiDAR** (und dem Gelände daraus): Verschiebung um x +4 m, z +4 m, gefunden über die mittlere Oberflächenhöhe in 43 Grundrissen (2,2 m ohne, 2,8 m mit Verschiebung). OSM passt ohne Verschiebung. Deckt ein Edifici-Grundriss ein OSM-Gebäude zu über 30 % (62 Fälle), gibt OSM nur Namen und Art weiter.
- **Höhen:** Traufe = 5-%-Wert, First = 97-%-Wert der Oberfläche im Grundriss (0,6 m eingerückt), Traufe mindestens 2 m über dem höchsten Geländepunkt am Haus. Ohne Messung gilt eine Vorgabe nach Fläche (Traufe 2,4 / 3,0 / 5,6 / 7,5 m über dem höchsten Geländepunkt). Satteldach entlang der langen Seite des kleinsten umschließenden Rechtecks, 0,45 m Überstand mit Stirnbrett; flach, wo die Messung keinen First zeigt.
- **Bauart:** Hütten und Gasthäuser unten Bruchstein (Sockelgeschoss 2,9 m), darüber Lärchenholz oder Putz; Liftstationen Sichtbeton; kleine Bauten Stadel oder Stein; Kapellen Putz; Mauerreste Bruchstein ohne Fenster und ohne Dach (1,0–1,6 m hoch). Dächer Stehfalzblech oder Lärchenschindeln (als Wandstile `alpin_blech`, `alpin_schindel`, weil das Bodenbild keine Dächer zeigt).
- **Netze** wie am Teufelsberg: Wände 0,5 m ins Gelände, `_SOCKEL` je Ecke, Farbe je Haus (Würfel für den Modulversatz), KHR_mesh_quantization; je Stil und Viertel des Rasters (2560-m-Kachel) ein Netz (30 Netze, 10 208 Dreiecke, 0,70 MB; mit 1280-m-Kacheln waren es 89 Netze und am teuersten Blick 95 Zeichenaufrufe). Kollision 1112 Prismen (Wände bis zur Traufe, Satteldach in 1-m-Streifen).
- **Fassaden:** Module 6 × 6 m (zwei Achsen, zwei Geschosse; Stadel, Mauer und Dächer ein Feld), 512 × 512 Bildpunkte, waagrecht und senkrecht nahtlos; Fenster mit Kreuz, Klappläden, Fensterbänke, gemalte Faschen (Putz), Falze und Schindeln gezeichnet. ASTC mit allen Stufen, Farbe 4 × 4, Normale und ORM 8 × 8, SHA-1 des JPG am Ende (zusammen 6,0 MB).
- **Lifte** (5 Torri, Falzarego, Falzarego–Lagazuoi, Col Gallina, Fedare–Nuvolao, Croda Negra, Alpe Potor–Nuvolao, Cortina Skyline Cianzopè–Bai de Dones, Materialseilbahn Rifugio Cinque Torri–Nuvolau): Stützen an den Zwischenknoten der OSM-Linie (Schlepplift alle 70 m), so hoch, dass Sessel und Kabinen außerhalb der Stationen überall Bodenfreiheit haben (Sessel 2,2 m, Kabinen 3 m, Seilbahn 8 m; nahe den Stationen weniger). Seil als Parabel mit 2 % Durchhang (Seilbahn und Materialseilbahn weniger, wo nötig), zwei Stränge im Abstand der Spurweite (2er-Sessel 3,6 m, 3er 4,2 m, 4er 4,8 m, Kabinen 5,6 m, Seilbahn 9 m mit Trag- und Zugseil). Abstand der Sessel und Kabinen aus Förderleistung, Fahrzeit und Plätzen (5 Torri 33 m, Skyline 120 m). Stationen ohne Gebäude im Umkreis von 8 m bekommen Umlenkrad, Stahlgehäuse und Sockel. Seil in 16-m-Stücken (Abweichung vom Durchhang unter 5 cm). 36 444 Dreiecke in 36 Netzen; 7631 Prismen für den Aufprall (Seilstücke mit höchstens 1 m Höhenunterschied und 6 m Länge, Stützen, Arme, Rollen, Sessel, Kabinen, Stationen).

### Nicht echt

- **Bauart und Fassaden nachempfunden:** Stein, Holz, Putz, Fenster, Läden, Farben und Dachdeckung je Haus sind gewählt, nicht nach Fotos; Rifugi stehen als Stein-Holz-Hütten, Liftstationen als Betonbauten.
- **Höhen geschätzt** bei 200 von 317 Gebäuden (außerhalb der Lasermessung oder neuer als die Messung, etwa die Stationen der Cortina Skyline).
- **Dachform** überall Satteldach (zwei flache Ausnahmen); Walm-, Pult- und Krüppelwalmdächer, Gauben, Balkone und Anbauten fehlen.
- **Lifte:** Stützenhöhen, Spurweite, Durchhang, Form der Stützen, Sessel, Kabinen und Stationen nachempfunden; Sessel und Kabinen stehen still. Die Materialseilbahn hat keine Stützen (frei gespannt), der Schlepplift keine Teller.

## Baustein Wald: Bäume, Latschen, neue Nadelbäume

Gilt für `assets/cinque/baeume.json`, die neuen Arten im gemeinsamen Waldsatz `assets/wald/` (`wald.glb`: `laerche_*`, `zirbe_*`, `fichte_*`, `latsche_*` je `_nah`/`_mittel` mit Material `nadel` und eigenem Nadelbild; `impostor.webp`/`impostor_normal.webp` Zeilen 23–30; `wald.json` Arten, Modelle, Abschnitt `alpen`) und für den Kronenteppich der Fernsicht `wald/ring.npz` in den Rohdaten (nicht im Repo) (Beschreibung `ring.txt`). Skripte (Mac mini, Aufruf im Kopf): `daten/cinque/wald_chm.py` (CHM ausschneiden), `wald_blick_chm.py` (Kontrollbild), `wald_hoehe.py` (CHM und PST-nDSM im Spielgitter, Ring), `wald_standorte.py` (Bäume), `wald_kontrolle.py` (Kontrollbilder); `tools/baeume/wald_alpen.py` (Modelle), `wald_alpen_impostor.py` (Blender: Baumbilder), `wald_alpen_atlas.py` (an den Waldsatz anhängen).

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Regione del Veneto, Direzione Foreste: Kronenhöhenmodell „CHM Cortina“ (1 m, EPSG:7795; Seite `regione.veneto.it/web/agricoltura-e-foreste/chm-cortina`, Datei `CHM_Cortina.zip` über die öffentliche Freigabe auf `sharing.regione.veneto.it`) | IODL 2.0, Nennung „Regione del Veneto“ | Befliegung 2021, Datei vom 17.11.2026 | Einzelbäume (Spitze, Krone) in 59 % des Rasters (Gemeinde Cortina d’Ampezzo) |
| MASE, Geoportale Nazionale: PST-A LiDAR 2009/2010, DSM erste Echos 1 m (42 Kacheln, Download-Schnittstelle von `sim.mase.gov.it`), mit dem DTM des Bausteins Gelände | CC BY 4.0, Nennung „MASE – Geoportale Nazionale“ | 2009/2010 | nDSM = DSM − DTM, wo das CHM fehlt (weitere 6 % des Rasters); Ring bis 8 km (38 % gemessen) |
| Regione del Veneto: Carta delle categorie forestali (WFS `c0605011_categforestali_c`, `c0605021_categforestalici`, EPSG:3003) | IODL 2.0 | Abruf 23.12.2026 | Waldtyp je Fläche (Lärchen- und Zirbenwald, Fichtenwald, Latschen, Grünerlen) für Arten und Teppich |
| Copernicus Sentinel-2 L2A vom 11.08.2023 (Szene des Bausteins Boden) | Copernicus-Datenlizenz, „enthält veränderte Copernicus-Sentinel-Daten 2023“ | 2023 | NDVI: Spitzen ohne Grün (Fels, Dächer) entfallen |
| ESA WorldCover 2021 v200 | CC BY 4.0 | 2021 | Waldzellen ohne Lasermessung |
| INGV: TINITALY 1.1, 10 m | CC BY 4.0 | Version 1.1 | Höhenstufen und Steilwände für die Artwahl |
| OpenStreetMap-Mitwirkende (Overpass-Abfrage des Bausteins Gebäude) | ODbL 1.0 | Abfrage 23.12.2026 | Wege, Gewässer, Lifttrassen und Gebäude bleiben frei von Bäumen |
| Poly Haven: `pine_bark`, `knotted_pine_bark`, `bark_brown_02`, `bark_willow_02` | CC0 1.0 | Abruf 23.12.2026 | Rinde der vier neuen Arten |

### Verarbeitung

- **Einzelbäume:** lokale Höchstwerte im leicht geglätteten Kronenhöhenmodell (Fenster 3–9 m je nach Höhe), Kronen über Wasserscheiden, Kronendurchmesser aus der Kronenfläche (zwischen 0,18 × Höhe und 0,85 × Höhe + 2 m, höchstens 20 m). Spitzen ohne Grün (NDVI ≤ 0,2), über 42 m, in Steilwänden über 58° oder in Gebäuden (+ 2 m) entfallen, Spitzen auf Wegen rücken bis 3 m zur Seite.
- **Arten** nach Waldtyp der Regione, Höhenstufe (über 2080 m vor allem Lärche und Zirbe, unter 1880 m mehr Fichte), Baumhöhe und glatten Zufallsfeldern; kleine Bäume in Latschenflächen werden Latschen, in Grünerlenflächen Sträucher.
- **Latschenteppich:** In Latschen- und Grünerlenflächen mit Kronenhöhe 0,6–3,5 m steht alle 4,2 m (± 1,6 m) ein Busch, wo kein Baum näher als 2,5 m ist.
- **Ergebnis:** 146 272 Bäume und Büsche (79 794 gemessen, 34 788 nachempfunden, 31 959 Teppich, 5 in Gebäuden entfallen); Lärche 41 %, Zirbe 24 %, Fichte 13 %, Latsche 21 %, Grünerle 1 %; mittlere Höhe Lärche 14,6 m, Zirbe 11,4 m, Fichte 17,0 m. Fußhöhe aus dem Gelände des Spiels (`hoehe.bin`) wie am Teufelsberg im Raster, deshalb ohne 7. Feld.
- **Neue Arten:** Modelle aus Quirlen mit gezeichneten Nadelkarten (Lärche kegelförmig und licht, Zirbe säulenförmig und bläulich, Fichte dunkel und spitz, Latsche niederliegend); Dreiecke nah/mittel: Lärche 2112/388, Zirbe 2316/404, Fichte 2360/420, Latsche 790/176. Die erste Fassung (Lärche 5316/1076, Zirbe 5844/1116, Fichte 5828/1156) riss das Rasterbudget (`budget_raster` 1,81 Mio. Dreiecke im dichten Wald, wo immer 175 Modelle stehen, jedes mit Tiefenvorlauf); jetzt weniger, dafür längere Nadelkarten, Äste in 3 Abschnitten, in der Stufe mittel nur die 3 längsten Äste als Rohr. Baumbilder mit Blender Cycles wie bei den alten Arten (4 Höhenwinkel × 4 Richtungen) an den Atlas angehängt (jetzt 2048 × 7680, 30 Zeilen). Die alten Teile von `wald.glb` sind bytegleich, `wald.json` ist für die alten Arten gleich; die alten Atlasfelder sind beim Neuschreiben der WebP leicht verändert (mittlere Farbabweichung 1,3 von 255, Alpha gleich).
- **Ring für die Fernsicht** (`ring.npz`, 5 m, ± 8000 m): Kronenhöhe, Deckung 0–255 und gemessen ja/nein aus CHM und PST.
- **Nachbesserung 24.12. früh, Steilhänge (Prüfung CT-04):** Die Steilwand-Regel oben misst am TINITALY-Raster (10 m, geglättet); im Spiel ist das Gelände feiner, dort standen 4702 von 122 368 Bäumen im Flugrechteck auf Hängen über 50°, 2084 über 60° (grüne Bäume in der Averau-Wand). `daten/cinque/wald_steil.cjs` misst mit dem Gelände des Spiels (`hoehe.bin`, feinstes Dreieck und Eckennormale wie im Netz, dazu ein Ring um den Stamm) und streicht Lärche, Zirbe, Fichte über 45°, Latsche und Grünerle über 50°: 146 270 → 137 899 Bäume (8371 weg, 7169 davon im Flugrechteck), danach 0 über 50° und 0 über 60°.
- **Nachbesserung 24.12. früh, Aussehen (Prüfung CT-03, „Lärchen und Zirben wie Laub-Parkbäume, rund, klumpig, limettengrün“):** Lärche schmal kegelig bis tief herab (Kronenansatz 0,20 statt 0,30 der Höhe), Nadelkarten mit dünnen, an den Enden hängenden Langtrieben und kleinen Büscheln (vorher Sterne aus 20–34 langen Nadeln), die Stufe mittel mit eigenen, feineren Karten; Zirbe säulenförmig und dicht bis zum Boden, dunkel blaugrün mit seltenen hellen Innenseiten. Breite: `krone` = Hülle / 1,15 (Lärche) bzw. / 1,2 (Zirbe) statt / 1,3, im Spiel also 12 bzw. 8 % schmaler bei gleicher gemessener Krone. Gemessen im Startblick (17): Lärche im Mittel RGB 84/109/63 → 96–105/111–122/76–81 (Sättigung 0,36–0,40 → 0,32–0,33, heller), Zirbe 83/97/74 → 69–73/86–88/65–66 (dunkler). Dreiecke nah/mittel: Lärche 2192/428, Zirbe 2316/404 (Fichte, Latsche unverändert). Farben sind im Bild fertig, `daten/cinque/laerche_ton.py` tönt nicht mehr nach (`wald.json` `alpen.nachtoenen: false`); Nadelbild als WebP Güte 88 (1,37 MB, `wald.glb` bleibt mit gzip 4,1 MB).

### Nicht echt

- **Steilhänge ohne Bäume:** Über 45° (Latsche 50°) steht im Spiel kein Baum, auch wo das Kronenhöhenmodell einen gemessen hat; im Bodenbild können dort bis zu seinem nächsten Neubau noch gemalte Kronen stehen.
- **Kronenbreite der Lärche und Zirbe** im Spiel schmaler als aus der Kronenfläche gerechnet (Faktor 1,15 bzw. 1,2 statt 1,3, siehe oben), Nadelfarben frei gewählt (heller, entsättigter Sommerton) und im Spiel nachgemessen.
- **Südwesthälfte ohne Lasermessung** (Falzarego West, Fedare, Giau; 35 % des Rasters): Die Bäume dort sind nachempfunden. Dichte, Höhe, Kronenbreite und Art stammen aus gemessenen Zellen derselben Schicht (WorldCover-Klasse, Waldtyp, 100-m-Höhenband), die Lage ist zufällig.
- **Arten geschätzt:** Das Kronenhöhenmodell kennt keine Arten; sie folgen aus Waldtyp, Höhe und Zufall.
- **Modelle und Baumbilder** der vier neuen Arten sind erzeugt, nicht gescannt; Nadelfarben frei gewählt (Sommer).
- **Latschen** stehen als gleichmäßiger Teppich, nicht als gemessene Einzelbüsche.

## Baustein Fernsicht: Umland, Orte, ferne Berge

Gilt für `assets/cinque/fern/` (`fern.json`, `umland.glb`, `umland.bin`, `weit.bin`, `nah.glb`, `skyline.glb`; zusammen 14,2 MB). Skripte in `daten/cinque/` (Mac mini, Aufruf im Kopf, in dieser Reihenfolge): `fern_laden.py` (Laden), `fern_farbe.py` (Bilder), `fern_umland.py` (Umland), `fern_haeuser.py` (Häuser, von Umland und Skyline genutzt; schreibt `nah.glb`), `fern_skyline.py` (ferner Boden und Orte), `fern_packen.py` (GLBs packen), `fern_json.py` (`fern.json`, Werte für den Spielcode in `fern/FERNWERTE.json` in den Rohdaten, nicht im Repo); gemeinsame Teile in `fern_lib.py`. Rohdaten und Zwischenstände (nicht im Repo), die JPGs zu den Bildern dort in `aus/`.

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Copernicus Sentinel-2 L2A (ESA): `S2A_32TQS_20230811_0_L2A` (Hauptbild), `S2A_32TPS_20230811_0_L2A` (Westrand, gleicher Überflug, je Band angeglichen), `S2A_32TQS_20230821_0_L2A` (Wolkenlücken, 0,3 %), Bänder B2, B3, B4 und SCL; Cloud-Optimized GeoTIFF über Earth Search (Element 84, AWS Open Data) | Copernicus-Datenlizenz (frei, Nennung „enthält veränderte Copernicus-Sentinel-Daten 2023“) | Aufnahme 11.08.2023, 10:18 UTC | Farbe von Umland (`umland.bin`, x/z ±8192 m, 4 m je Bildpunkt) und fernem Boden (`weit.bin`, ±40960 m, 20 m) |
| INGV: TINITALY 1.1, 10 m (Tarquini S., Isola I., Favalli M., Battistini A., Dotta G. (2023): TINITALY, a digital elevation model of Italy with a 10 meters cell size, Version 1.1, doi:10.13127/tinitaly/1.1), WCS in EPSG:32632, 121 Blöcke 8 × 8 km (E 688–776 km, N 5112–5200 km) | CC BY 4.0 | Version 1.1 | Ferner Boden 8–44 km; Umland, wo `dgm_umland` endet |
| Copernicus DEM GLO-30, Kacheln N46E011 und N46E012 (AWS Open Data). Pflichtvermerk: „produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved“ | Copernicus-DEM-Lizenz (frei, mit Vermerk) | 2011–2015 | Nur wo TINITALY fehlt (Osttirol im Nordosten, 4 % des fernen Bodens) |
| ESA WorldCover 2021 v200, 10 m | CC BY 4.0, „© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium“ | 2021 | Landbedeckung beim Aufhellen der Schatten und für Felswände; Wald ohne Kronenmessung |
| Regione del Veneto, IDT2: Edifici del Veneto (Carta Tecnica Regionale / DBT, Stand Februar 2022), WFS-Ebene `rv:edifici_veneto_feb2022`, Rechteck lon 11,85–12,30°, lat 46,38–46,66° (22.058 Umrisse) | IODL 2.0, Nennung „Regione del Veneto – IDT2“ | Abfrage 23.12.2026 | Häuser außerhalb des Rasters: 2392 in `nah.glb` (bis 8 km), 7087 in `skyline.glb` (Cortina d’Ampezzo, San Vito, Selva, Colle Santa Lucia, Livinallongo, Alleghe; ab 60 m² bis 15 km, ab 150 m² bis 26 km) |
| Baustein Gelände: `dgm_umland.tif` (5 m) und `dgm_spiel.tif` (1 m, nur der Rasterrand) | wie dort | Stand 2 | Umland bis 8 km; am Rasterrand dieselben Höhen wie `hoehe.bin` |
| Baustein Wald: `wald/ring.npz` in den Rohdaten (nicht im Repo; Kronenhöhe und Deckung bis 8 km) | wie dort | 24.12.2026 | Kronenteppich im Umland |
| mapbox/martini (RTIN-Verfahren), in C nachgebaut (`tools/fern/rtin.c`) | ISC, © 2019 Mapbox | — | Netze von Umland und fernem Boden |
| meshoptimizer (Python-Paket) | MIT | — | Packen der GLBs (`EXT_meshopt_compression`) |
| PROJ/pyproj, rasterio/GDAL, NumPy, SciPy, Shapely | MIT / BSD | — | Umrechnung, Lesen, Rechnen |

### Verarbeitung

- Kreis 8 km um (0, 0): Innen zeichnet der Hauptdurchgang (`umland.glb`, `nah.glb`), außen der Hintergrund-Durchgang (`skyline.glb`). Das Umland reicht bis knapp über den Kreis, der ferne Boden beginnt 300–900 m davor, das Umland zeichnet darüber: keine Lücke. Im Spiel (`src/karten/cinque.js`): Hauptdurchgang `far: 12000`, `hintergrund: { radius: 8000, near: 1500, far: 50000 }`. Mit 116° Bildwinkel liegt die Bildecke 60,4° neben der Blickachse, ein near von 4000 schnitte dort den fernen Boden ab.
- Höhen: `dgm_umland` (5 m) bis 400 m vor seinem Rand, dann TINITALY (10 m, an Lücken 1,5 km weicher Übergang), sonst COP-DEM. Am Rasterrand (Abstand 2560 m in x oder z) genau `dgm_spiel` an den 2-m-Punkten wie `hoehe.bin`, Übergang über 40 m; dazu am Rand ein 8 m tiefer, zur Mitte gewandter Randstreifen gegen Spalten zu den gröberen Geländestufen.
- Erdkrümmung mit Refraktion (k = 0,13): y −= (x² + z²) · 0,87 / (2 · 6371 km), am Rasterrand 0 und auf 600 m zum vollen Wert ansteigend (kein Sprung zum Spielgelände). In 8 km 4,4 m, in 20 km 27 m, in 44 km 132 m.
- Netze: RTIN, erlaubter Fehler wächst mit dem Abstand zum fliegbaren Rechteck und wird senkrecht zur Fläche gemessen (steile Wände dürfen lotrecht um √(1 + tan²) mehr abweichen). Was von keinem Punkt über dem Rechteck zu sehen ist (25 Augen knapp über der Decke, y 760; Saum 100 m im Umland, 300 m im fernen Boden), darf 6-mal gröber sein: verdeckt sind 30 % des Umlands und 84 % des fernen Bodens. Umland aus dem 4-m-Gitter, 297.000 Dreiecke in 16 Sektoren (Fehler 3,4 m in 1 km, 17 m in 5 km Abstand); ferner Boden aus dem 20-m-Gitter, 205.000 Dreiecke statt 300.000 bei gleicher Güte im Sichtbaren (10 m in 5 km, 86 m in 40 km). Normalen aus dem Netz: Die Bilder sind entschattet, die Spielsonne formt die Hänge.
- Gepackt wie `felsen.glb`: Lage int16 je Netz mit Mitte und gleichmäßiger Skala am Knoten (Rundung höchstens 4 cm im Umland, 27 cm in der Skyline), Normalen int8, alle Ströme `EXT_meshopt_compression`. Im iPhone-Bau 2,7 statt 5,6 MB; das Packen ändert das Bild nicht (Vergleich von sechs Ansichten: im Mittel unter 0,1 Tonwert Abweichung).
- Kronenteppich im Umland: mittlere Kronenhöhe × 0,9, wo die Deckung (20 m weich) über 30–70 % steigt, ab 10–50 m außerhalb des Rasters (innen stehen die Einzelbäume). Im fernen Boden auf Wald pauschal +14 m.
- Farbe: L2A ist von Sen2Cor schon geländekorrigiert (die Rückstrahlung von Wald hängt nicht mehr vom Einfallswinkel ab). Schlagschatten und abgewandte Flanken der Aufnahme je Landbedeckung auf das Verhältnis sonnig/Schatten gehoben und halb mit dem Umfeld gemischt; steile Wände (über 48–62°) in der Farbe der Fels- und Geröllflächen im Umkreis von 300 m; heller Fels leicht warm abgeglichen (1,05 : 1 : 0,91). Danach mit der Umkehrung von `bodenMaterial` vorverzerrt (grün oder nicht grün fest aus dem geglätteten Ziel, Buntheit höchstens 1,8fach); Probe vorwärts: Helligkeit im Median 0,998 (weit) und 0,999 (Umland) des Ziels. ASTC 8 × 8 mit allen Stufen (`tools/astc.swift`), SHA-1 des JPG am Ende. Wie am Teufelsberg nur `.bin` im Repo.
- Dunst (`fern.json`, `dunst.vorschlag_uDunst` = 0,000025 / 2000 / 42000, so in `src/karten/cinque.js`): Vom Rifugio Cinque Torri aus liegen Pelmo, Sorapiss, Cristallo, Civetta, Antelao, Marmolada und Sella in 12–19 km hinter 20–29 % Dunst, die Drei Zinnen in 24 km hinter 39 %, der Rand in 44 km hinter 90 %.

### Nicht echt

- **Häuser außerhalb des Rasters:** Grundriss echt (kleinstes umschließendes Rechteck), Höhe nach der Grundfläche geschätzt (3–13,5 m, Stadel höchstens 6 m), Satteldach 25°, Wand- und Dachfarben aus einer Palette (Putz hell, creme, ocker; Stadel und kleine Häuser dunkles Holz). In der Skyline Quader mit halber Dachhöhe.
- **Wald außerhalb des Rasters** als weicher Kronenteppich statt Einzelbäumen; wo der Ring keine Messung hat (Süden und Westen), 13 m Kronenhöhe nach WorldCover angenommen.
- **Bilder** entschattet, Felswände umgefärbt und für den Spielshader vorverzerrt (Spielsonne statt Aufnahmesonne); Wolkenlücken (0,3 %) aus dem Bild vom 21.08.2023. Die Gletscher (Marmolada) zeigen den Stand vom August 2023.
- **Gipfelliste** in `fern.json` (`gipfel`): Lage ungefähr, auf den höchsten Punkt des Höhenmodells im Umkreis gesetzt, nur zur Orientierung für Ansichten.
- **Orte außerhalb von Veneto** (Südtirol, Trentino) haben keine Häuser, nur Bild und Gelände.

## Zusammenbau: Felsbild für Wände und Geröll, Korrekturen

Gilt für `assets/cinque/boden/felswand.jpg/.bin` (Skript `daten/cinque/felswand.py`, Mac mini, Rohdaten nicht im Repo), die Shaderteile `FELSWAND` in `src/berlin.js` (`bodenMaterial`), die Nahstruktur der Türme in `src/karten/cinque_bau.js` und die Lärchenfarbe im Waldsatz (`assets/wald/wald.glb` Nadelbild, `assets/wald/impostor.webp` Zeilen 23–24; Skript `daten/cinque/laerche_ton.py`, Lieferung des Bausteins Wald unverändert in den Rohdaten, nicht im Repo).

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Poly Haven: „Cliff Side“ (James Ray Cock, Jenelle van Heerden, Dario Barresi), Farbbild und Verschiebung je 2048² | CC0 | Abruf 24.12.2026 | Struktur steiler Wände im Gelände (seitlich projiziert), Feinstruktur der Türme unter 45 m |
| Poly Haven: „Gray Rocks“, Farbbild 2048² | CC0 | Abruf 24.12.2026 | Geröll aus der Nähe auf unbewachsenem Boden (von oben) |

### Verarbeitung

- `felswand.jpg` 1024²: R = Helligkeit von „Cliff Side“ geteilt durch ihren weichen Mittelwert (1/8 der Kachel, kachelbar), um 0,5; G = Verschiebung ohne die großen Wellen, auf 2–98 % gestreckt; B = Helligkeit von „Gray Rocks“ wie R. ASTC 8 × 8 mit allen Stufen, SHA-1 des JPG am Ende (0,34 MB).
- Gelände ab 41° Neigung (voll ab 56°): Statt des senkrecht verschmierten Bodenbilds die Felsstruktur in den Ebenen zy und xy nach der Normale, in 9 und 37 m, dazu dunkle Wasserstreifen (dasselbe Bild senkrecht 25-fach gestreckt) und Beulen im Licht aus G. Die Farbe kommt aus dem Bodenbild, über rund 20 m gemittelt und leicht zum hellen Kalk gezogen; grüne Steilhänge bleiben Wiese. Dasselbe im Umland (`fern/umland.glb`).
- Unbewachsener Boden bis 160 m (kein Grün im Bodenbild): kantiges Geröll von oben in 2,2 und 8 m, im Mittel helligkeitsneutral, damit die geeichten Farben des Bodenbilds bleiben (das geschichtete Bild gab von oben eine Schraffur).
- Türme: unter 45 m Abstand die Helligkeit der Struktur dreiseitig in 2,5 m über dem Scan (höchstens ±40 %), weil der Scan aus der Nähe weich wird.
- Zwei Bäume aus `baeume.json` gestrichen (vorher Index 87201 bei 1528 / −413 und 87209 bei 1492 / −392): ihr Stamm stand nach dem Absenken des Geländes unter den Türmen im Fels.
- Lärchen: Nadelkarten der Lärche im Nadelbild und ihre 16 Kacheln im Baumbildatlas je Kanal mit 0,74 / 0,84 / 0,92 multipliziert (im Mittel RGB 103/145/57 → 77/122/52), weil sie im Spiel neongelbgrün vor den Türmen standen. Rinde, Zirbe, Fichte, Latsche und das Bild der Laubbäume (auch Teufelsberg) bleiben; das Nadelbild und der Atlas sind neu als WebP (Güte 92) geschrieben, die übrigen Arten weichen dadurch im Mittel 0,6 Tonwerte ab. Überholt durch die Nachbesserung CT-03 (Abschnitt Wald): Die Lärchenfarbe kommt jetzt fertig aus `tools/baeume/wald_alpen.py`, das Skript tönt nicht mehr nach.

### Nicht echt

- **Felsstruktur an Wänden und an den Türmen aus der Nähe** ist ein Sandsteinbild aus Südafrika, das Geröll ein fremdes Steinbild (nur als Helligkeit und Höhe), nicht der Dolomit vor Ort. Lage der Bänke, Risse, Steine und Wasserstreifen ist erfunden.
- **Ideallinien** in `src/linien/cinque.js` („Durch die Türme“, „Vom Nuvolau zwischen die Türme“) sind frei gelegt, keine echten Routen.
- **Startpunkt „Zwischen den Türmen“** ist gesucht (flach, frei), kein benannter Ort.

## Nachbesserung Boden und Fernsicht (24.12., Mängel CT-01 und CT-06)

Gilt für `assets/cinque/boden/nahboden.jpg/.bin` (Skript `daten/cinque/boden_nah.py`), die Shaderteile `BODENNAH` in `src/berlin.js` (`bodenMaterial`, Beschreibung `bodennah`), den Baumring `assets/cinque/fern/baumring.json` (Skript `daten/cinque/fern_baumring.py`, im Spiel `waldBauen`, Beschreibung `baumring`) und die neu gebauten `assets/cinque/fern/umland.glb`, `nah.glb`, `fern.json` (Kronenteppich später, `fern_umland.py` → `fern_haeuser.py` → `fern_packen.py` → `fern_json.py`; Stand davor in den Rohdaten, nicht im Repo).

### Quellen

| Quelle | Lizenz | Stand | Genutzt für |
|---|---|---|---|
| Poly Haven: „Leafy Grass“, „Rocks Ground 01“, „Aerial Grass Rock“, je Farbbild 2048² (vom Baustein Boden schon geladen, in den Rohdaten, nicht im Repo) | CC0 | Abruf 23.12.2026 | Nahbild: Gras und Kräuter, kantiges Kalkgeröll, Büschel und Flecken einer Alm |
| Baustein Bäume: `wald/ring.npz` (CHM 2021 Cortina, Regione del Veneto IODL 2.0; nDSM MASE/PST 2009/2010, CC BY 4.0) | IODL 2.0 / CC BY 4.0 | 24.12.2026 | Deckung des Baumrings, wo gemessen (46 % des Rings) |
| ESA WorldCover 2021 v200 | CC BY 4.0 | Abruf 23.12.2026 (Baustein Fernsicht) | Deckung des Baumrings ohne Messung: 0,58 × Baumanteil (Eichung Baustein Boden) |

### Verarbeitung

- `nahboden.jpg` 1024², kachelbar, ohne Farbe: R = Helligkeit von „Leafy Grass“ um ihren weichen Mittelwert (um 0,5), G = Helligkeit von „Rocks Ground 01“ um ihren weichen Mittelwert, auf 1,5–98,5 % gestreckt (hell = Stein oben = hoch, dunkel = Fuge), B = „Aerial Grass Rock“ weich und nach Rang gleichmäßig auf 0 … 1 verteilt. ASTC 8 × 8 mit allen Stufen, SHA-1 des JPG am Ende (0,34 MB).
- Shader (`BODENNAH`, nur mit Felsbild): Anteil Geröll aus dem Farbton des Bodenbilds (Mischung aus Wiese, linear 0,055 / 0,089 / 0,027, und Geröll, 0,52 / 0,44 / 0,35, gemessen im feinen Bodenbild mit der Maske, `boden_nah.py farben`; Wiesen der Maske liegen im Median bei 3 %, im oberen Viertel bei 14 %: unter 8 % bleibt es Wiese, bis 35 % weniger Steine, darüber der gemessene Anteil). Bis 300 m harte Grenze: Stein, wo der Anteil über 1 − Höhe aus Steinen (2,4 und 8,7 m) und Flecken (31 m) liegt; die Farbe wird in der örtlichen Helligkeit um (Stein − Wiese) × (hart − weich) verschoben, im Mittel bleibt sie gleich. Steine bis 220 m mit hellen Flächen und dunklen Fugen, Beulen im Licht vom Rand des Steins an, Wiese mit Kräutern (2,4 m), Büscheln (8,7 m) und trockenen, gelblicheren Flecken (31 m). Die Berliner Feinvorlagen nur noch zu 35 bzw. 50 %. Wände erst ab 47° Neigung (voll ab 59°, vorher 41° / 56°): Schutthalden am Fuß der Türme tragen Steine von oben statt Felsschichten.
- Baumring: 80 868 Bäume hinter dem Rasterrand, voll dicht bis 200 m, bis 650 m ausgeblendet (West 33 421, Ost 36 958, Nord 5 227, Süd 12 741). Dichte je 5-m-Zelle = Deckung × 371 Bäume je ha Kronendeckung, geeicht an 31 365 Bäumen in gemessenen Zellen der 400 m innen am Rand. Art, Höhe, Krone und Kronenansatz vom nächsten Baum innen, am Rasterrand gespiegelt, Höhe und Krone ±10 %. Fußhöhe auf dem Dreiecksnetz von `umland.glb`, im 7. Feld plus die volle Erdkrümmung, die `waldBauen` abzieht. Kein Aufprall (außerhalb des Kartenrands). Die Ringbäume liegen in eigenen 800-m-Quadraten der Baumbilder und werden nur bis 3,5 km Abstand gezeichnet (weiter weg 1–2 Bildpunkte, dort trägt der Kronenteppich).
- Kronenteppich im Umland wächst jetzt 200–700 m hinter dem Rasterrand an (vorher 10–50 m): Dort dünnen die Ringbäume aus und tauchen mit ihren Kronen aus dem Teppich. `umland.glb` 296 630 Dreiecke (vorher 296 558).

### Nicht echt

- **Baumring:** Lage der Einzelbäume zufällig nach der Deckung je 5-m-Zelle; Art, Höhe und Krone vom gespiegelten Nachbarn innen. Nur die Deckung ist gemessen bzw. aus WorldCover geschätzt.
- **Nahbild:** Gras, Kräuter und Steine sind fremde Fotos (nur als Helligkeit), die Grenze zwischen Wiese und Geröll ist Rauschen; nur ihr Flächenanteil folgt dem Bodenbild.

## Abschluss (24.12. früh): Bäume aus dem Turmfels, Ideallinien

Gilt für `assets/cinque/baeume.json` (Skript `daten/cinque/baeume_fels.cjs`, Liste der gestrichenen Bäume `baeume_fels_liste.json` in den Rohdaten auf dem Mac mini, nicht im Repo) und `src/linien/cinque.js`. Keine neuen Quellen: Fels aus `felsen/kollision.json` (Baustein Türme), Boden aus `hoehe.bin` (Baustein Gelände), Bäume aus dem Baustein Wald.

### Verarbeitung

- **Bäume im Turmfels:** Das Kronenhöhenmodell und das LiDAR sehen auf Bändern und am Fuß der Türme Bäume. Ihre Fußhöhe nimmt das Spiel aus dem Gelände, und das liegt unter den Türmen auf dem abgesenkten Boden G. So standen Bäume im Scan, die meisten ganz im Turm, einige mit dem Stamm in der Wand oder der Krone im Fels. `baeume_fels.cjs` prüft die Stammachse ab 1 m über dem Boden (darunter liegen Schnittkante und Schürze) bis zum Kronenansatz gegen die Felsscheiben und die Krone als Kegel (unten 0,4 × Kronendurchmesser, Punkte auf 60 % des Radius). Gestrichen: 59 Stämme und 2 Kronen, 137 899 → 137 838. Reihenfolge und Text der übrigen Einträge bleiben, ein zweiter Lauf streicht nichts mehr.
- **Ideallinien:** Die Prüfung lief mit `tools/linie_pruefen.cjs` (Strang Linie) im Browser gegen die Welt des Spiels: `w.hit` samt Nachbarzellen, Gelände, Kartenrand und Decke. Sie zeigte Start und Ziel unter 3 m über dem Boden. Deshalb beginnen die Linien jetzt in der Luft (Wiese am Rifugio Cinque Torri + 5 m, Nuvolau + 6 m), das Ziel liegt 4,6 m über dem Hof zwischen den Türmen. Beide sind überall mindestens 3,8 m frei, mit dem Autopiloten (fpvS) fliegbar und kommen ohne die 1,5-m-Ausnahme für enge Durchflüge aus.

### Nicht echt

- **Bäume im Turmfels gestrichen,** auch wo das Kronenhöhenmodell oder das LiDAR dort einen Baum gemessen hat: Ob er auf einem Band des Turms oder am Fuß steht, lässt sich mit dem abgesenkten Boden nicht sauber setzen.
