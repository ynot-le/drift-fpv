# Lizenzen und Namensnennungen

DRIFT FPV ist ein Three.js-Spiel in einer Swift-Hülle (iPhone-App „DRIFT Neu“). Die Karten beruhen zu einem großen Teil auf offenen Daten und Bildern Dritter. Diese Datei nennt für alle fremden Inhalte im Repository Werk, Urheber, Quelle, Lizenz, Änderungen und den vom Anbieter verlangten Vermerk. Herkunft und Verarbeitung im Einzelnen stehen in `docs/QUELLEN-*.md`. Im Spiel nennt die Fußzeile jeder Karte ihre Quellen (`quellen` in `src/karten/*.js`).

Stand: 26.12.2026.

## Eigene Inhalte

- Programmcode, eigene 3D-Modelle, Texturen, Fassaden, Bäume, Figuren, App-Symbole und Texte sind **nicht frei lizenziert**. Alle Rechte liegen beim Besitzer dieses Repositorys. Weitergabe, Veröffentlichung oder Nutzung außerhalb dieses Repositorys nur nach Rückfrage.
- Daten und Werke Dritter bleiben unter ihren eigenen Lizenzen. Der Vorbehalt oben gilt für sie nicht. Das betrifft vor allem die aus OpenStreetMap abgeleiteten Datenbanken (ODbL 1.0, siehe [OpenStreetMap](#openstreetmap-odbl-10)) und alle Teile unter CC BY 4.0 (Scan der Cinque Torri, MASE, TINITALY, ESA WorldCover). Für sie gelten die jeweiligen Lizenzen ohne zusätzliche Einschränkungen.
- Keine der genannten Stellen (Behörden, Copernicus-Programm, Regione del Veneto, MASE, INGV, USGS, USDA, Poly Haven, Urheber der Werke) hat dieses Projekt geprüft oder billigt es.
- Marken: DJI, DJI FPV, DJI Mini 3, DJI Fly und RC-N1 sind Marken von DJI. Der Schriftzug „park inn“ am Hotel am Alexanderplatz (`src/berlin.js`, Fassadenstil `parkinn`) zeigt eine Marke ihres Inhabers. PlayStation, PS4, PS5 und DualSense sind Marken von Sony Interactive Entertainment. Weitere genannte Namen (etwa Xbox, Galeria) gehören ebenfalls ihren Inhabern. Copernicus ist eine Marke der Europäischen Union, WorldDEM eine Marke der Airbus Defence and Space GmbH. DRIFT FPV ist ein privates Projekt ohne Verbindung zu DJI oder anderen Markeninhabern.

## Karten und Geodaten

### Berlin (Alexanderplatz, alte und neue Karte)

| Werk / Datensatz | Urheber / Anbieter, Quelle | Lizenz | Im Repo, Änderungen | Vermerk |
|---|---|---|---|---|
| TrueDOP Sommer 2025 (DOP20RGBI), ATKIS-DGM1, DOM1, bDOM, 3D-Gebäudemodelle LoD2 (Stand 03/2026), Baumbestand Berlin | Senatsverwaltung für Stadtentwicklung, Bauen und Wohnen Berlin, Geoportal Berlin: https://gdi.berlin.de/data/truedop_2025_sommer/atom/, …/data/dgm1/atom/, …/data/dom/atom/, …/data/bdom/atom/, …/data/a_lod2/atom/, WFS https://gdi.berlin.de/services/wfs/baumbestand | [dl-de/zero-2-0][dlzero] | `assets/boden/` (Luftbild zugeschnitten, Menschen, Autos und Schirme entfernt, Belagskarte, Gelände), `assets/gebaeude/` (LoD2; Häuser mit falscher Höhe nach DOM1 und bDOM neu aufgebaut, 142 fehlende Bauten ergänzt), `assets/baeume/baeume.json` (Kataster, Bäume ohne Eintrag aus dem Luftbild geschätzt), `assets/objekte/plan.json` (Autos und Passanten nach dem Luftbild) | nicht verlangt („Jede Nutzung ist ohne Einschränkungen oder Bedingungen zulässig.“); genannt: „Geoportal Berlin, dl-de/zero-2-0“ |
| Kartendaten Berlin (Straßen, Blöcke, Grün, Wasser, Bäume, Straßenbahn, Plätze, Viadukt) | OpenStreetMap-Mitwirkende, https://www.openstreetmap.org | [ODbL 1.0][odbl] | `ios/Kartendaten/berlin.json`, Objekt `b4` in `src/game.js`; daraus Gleise, Wasser, Brücken, Viadukt, Straßenbreiten, 21 Grundrisse, Laternen, Bänke und Fahrspuren | siehe [OpenStreetMap](#openstreetmap-odbl-10) |

### Teufelsberg

| Werk / Datensatz | Urheber / Anbieter, Quelle | Lizenz | Im Repo, Änderungen | Vermerk |
|---|---|---|---|---|
| ATKIS-DGM1, TrueDOP Sommer 2025 (Download und WMS), DOM1, bDOM, LoD2, ALKIS Berlin (tatsächliche Nutzung), Umweltatlas „Alters- und Bestandesstruktur der Wälder – Forstbetriebskarte 2014“ | Senatsverwaltung für Stadtentwicklung, Bauen und Wohnen Berlin, Geoportal Berlin: Downloads wie bei Berlin, WFS https://gdi.berlin.de/services/wfs/alkis und https://gdi.berlin.de/services/wfs/ua_forstbetriebskarte_2014, WMS https://gdi.berlin.de/services/wms/truedop_2025_sommer | [dl-de/zero-2-0][dlzero] | `assets/teufelsberg/boden/` (Gelände, Luftbilder mit übermalten Dachbildern, Belagskarte, Teufelssee), `gebaeude/` und `station/` (LoD2, Radom-Kugeln), `fern/` (Umland, Kronenteppich, Skyline), `baeume.json` (Standorte, Höhen, Baumarten) | nicht verlangt; genannt: „Geoportal Berlin, dl-de/zero-2-0“ |
| Wege mit Belag, Wasserflächen, Grunewaldturm (Weg 23722446) | OpenStreetMap-Mitwirkende (API 0.6, Abruf 22.12.2026) | [ODbL 1.0][odbl] | Belagskarte, baumfreie Flächen, Grundriss und Höhe des Grunewaldturms | siehe [OpenStreetMap](#openstreetmap-odbl-10) |

Die Panoramen vom Teufelsberg (Greg Zaal) stehen unter [Poly Haven](#poly-haven-cc0).

### Cinque Torri (Dolomiten)

**3D-Scan „Cinque Torri (Five Towers)“**

- Urheber: Amerigo Corradetti (Sketchfab: amergeo, https://sketchfab.com/amergeo); Fotos: Christian Leone (laut Modellbeschreibung „Photo acquisition by Christian Leone“).
- Quelle: https://sketchfab.com/3d-models/cinque-torri-five-towers-8ba1f5f8f5864a94b4571b47835fe69a (Fotogrammetrie, 1,11 Mio. Dreiecke, Farbbild 16384²).
- Lizenz: [CC BY 4.0][ccby]; Sketchfab: „Author must be credited. Commercial use is allowed.“
- Im Repo: `assets/cinque/felsen/` (`felsen.glb`, `felsen_farbe.*`, `felsen_orm.*`, `kollision.json`, `landbar.json`, `felsen.json`) und die Absenkung des Geländes unter den Türmen in `assets/cinque/boden/hoehe.bin`.
- Verändert: ins LiDAR-Oberflächenmodell eingepasst (Drehung 2,04°, Maßstab 0,9983, Verschiebung), in die einzelnen Türme getrennt, kleine Brocken weggelassen, Fuß geschnitten und mit einer Schürze ins Gelände geführt, in drei Stufen vereinfacht (208 679, 61 463 und 12 568 Dreiecke), Farbbild als Atlas 4096² neu gepackt, Verdeckungsbild (ORM) berechnet, mit meshopt gepackt, Aufprall- und Landeflächen daraus abgeleitet. Im Spiel wird das Licht der Aufnahme teilweise herausgerechnet und der Fels aufgehellt.
- Vermerk (Sketchfab gibt keinen festen Wortlaut vor; Form nach CC BY 4.0 mit Titel, Urheber, Quelle, Lizenz und Hinweis auf Änderungen):
  „Cinque Torri (Five Towers)“ von Amerigo Corradetti, Fotos Christian Leone, https://sketchfab.com/3d-models/cinque-torri-five-towers-8ba1f5f8f5864a94b4571b47835fe69a, lizenziert unter CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), für DRIFT FPV verändert.

| Werk / Datensatz | Urheber / Anbieter, Quelle | Lizenz | Im Repo, Änderungen | Vermerk |
|---|---|---|---|---|
| Piano Straordinario di Telerilevamento Ambientale (PST-A), LiDAR 2009/2010: DTM 1 m und DSM erste Echos 1 m (Befliegungen „Area Dolomitica“ und „Veneto“) | Ministero dell’Ambiente e della Sicurezza Energetica (MASE), Geoportale Nazionale: https://gn.mase.gov.it/portale/distribuzione-dati-pst, Abruf über https://sim.mase.gov.it/pst/ | [CC BY 4.0][ccby] | `assets/cinque/boden/hoehe.bin` (56 % des Rasters), Einpassung des Scans, Kronen- und Gebäudehöhen, wo das Kronenhöhenmodell der Region fehlt (`assets/cinque/baeume.json`, Kronenteppich in `assets/cinque/fern/`); umgerechnet, Gittermuster entfernt, mit den Daten der Region zusammengesetzt | Kein fester Wortlaut; das Portal verlangt die Nennung der Urheberschaft („con obbligo della citazione della paternità del dato“). Genannt: „MASE – Geoportale Nazionale, PST-A LiDAR 2009/2010, CC BY 4.0, verändert“ |
| DTM LIDAR 5 m („Quadro Unione DTM 5 metri da voli Lidar“), Gebäude „Edifici del Veneto“ (Carta Tecnica Regionale, Stand Februar 2022) | Regione del Veneto, Direzione Pianificazione Territoriale, Geoportal IDT2: https://idt2.regione.veneto.it (Downloader, WFS-Ebene `rv:edifici_veneto_feb2022`) | [IODL 2.0][iodl] | Gelände der Südwesthälfte und des Umlands (`boden/hoehe.bin`, `fern/umland.glb`), 177 Grundrisse in `assets/cinque/gebaeude/gebaeude.glb`, vereinfachte Häuser in `fern/nah.glb` und `fern/skyline.glb` | „Regione del Veneto – L.R. n. 28/76 – Formazione della Carta Tecnica Regionale“ (Pflichtvermerk laut https://idt2.regione.veneto.it/condizioni_utilizzo_geoportale/) |
| Kronenhöhenmodell „CHM Cortina“ (Befliegung 2021, 1 m), „Carta delle categorie forestali“ | Regione del Veneto, Direzione Foreste, Programmazione e Gestione faunistico-venatoria, Unità Organizzativa Foreste, Selvicoltura ed Economia montana: https://www.regione.veneto.it/web/agricoltura-e-foreste/chm-cortina, WFS `c0605011_categforestali_c`, `c0605021_categforestalici` | [IODL 2.0][iodl] (laut https://www.regione.veneto.it/web/agricoltura-e-foreste/ricerca-forestale-e-cartografia) | Einzelbäume und Waldarten in `assets/cinque/baeume.json`, Kronenteppich in `fern/umland.glb` und `fern/baumring.json`, Trauf- und Firsthöhen von 48 Gebäuden | Die Seite verlangt eine Quellenangabe, lässt den Wortlaut aber offen. Genannt wird die dort angegebene zuständige Stelle: „Fonte: Regione del Veneto – Direzione Foreste, Programmazione e Gestione faunistico-venatoria, Unità Organizzativa Foreste, Selvicoltura ed Economia montana“ |
| TINITALY 1.1, Geländemodell Italiens mit 10 m | Istituto Nazionale di Geofisica e Vulcanologia (INGV): https://tinitaly.pi.ingv.it/ | [CC BY 4.0][ccby] | Umland außerhalb der Daten der Region und Kulisse bis 44 km (`fern/umland.glb`, `fern/skyline.glb`), Höhenstufen für die Baumarten; umgerechnet, angeglichen, vereinfacht | verlangtes Zitat: „Tarquini S., I. Isola, M. Favalli, A. Battistini, G. Dotta (2023). TINITALY, a digital elevation model of Italy with a 10 meters cell size (Version 1.1). Istituto Nazionale di Geofisica e Vulcanologia (INGV). https://doi.org/10.13127/tinitaly/1.1“ |
| Copernicus Sentinel-2 L2A, Szenen `S2A_32TQS_20230811_0_L2A`, `S2A_32TPS_20230811_0_L2A`, `S2A_32TQS_20230821_0_L2A` | ESA im Copernicus-Programm der EU; abgerufen als Cloud-Optimized GeoTIFF über Earth Search (Element 84, AWS Open Data): https://registry.opendata.aws/sentinel-2-l2a-cogs/ | Copernicus-Daten, frei und offen ([Sentinel Data Legal Notice][sentinel]) | Bodenfarben in `assets/cinque/boden/karte.*` und `fein.*`, Anteile Baum, Wiese und Fels je Zelle (Entmischung mit Nahinfrarot), NDVI für `baeume.json`, Farbe von `fern/umland.bin` und `fern/weit.bin`; Szenen angeglichen, Schatten gehoben, steile Wände umgefärbt | „Contains modified Copernicus Sentinel data 2023“ (deutsch: „Enthält veränderte Copernicus-Sentinel-Daten 2023“) |
| ESA WorldCover 10 m 2021 v200 (Kacheln N45E009, N45E012) | ESA und WorldCover-Konsortium: https://esa-worldcover.org/en/data-access | [CC BY 4.0][ccby] | Kronendach ohne Lasermessung in `boden/` und `baeume.json`, Baumring `fern/baumring.json`, Landbedeckung beim Aufhellen der Fernbilder; Klassenanteile je Zelle, geeicht | „© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium“; Zitat: „Zanaga, D., Van De Kerchove, R., Daems, D., De Keersmaecker, W., Brockmann, C., Kirches, G., Wevers, J., Cartus, O., Santoro, M., Fritz, S., Lesiv, M., Herold, M., Tsendbazar, N.E., Xu, P., Ramoino, F., Arino, O., 2022. ESA WorldCover 10 m 2021 v200. https://doi.org/10.5281/zenodo.7254221“ |
| Copernicus DEM GLO-30 (Copernicus WorldDEM-30), Kacheln N46E011, N46E012 | DLR e.V. und Airbus Defence and Space GmbH, bereitgestellt im Copernicus-Programm durch EU und ESA; Abruf über AWS Open Data: https://registry.opendata.aws/copernicus-dem/ | [Licence for the use of the Copernicus WorldDEM-30][copdem] | nur ferner Boden in Osttirol (4 % des fernen Bodens in `fern/skyline.glb`); umgerechnet, vereinfacht | „produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved“. Dazu der verlangte Satz: „The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30“. Wer die Datei weitergibt, gibt beide Sätze mit. |
| Gipfel, Hütten, Pässe, Lifte, Seen, Wege, Straßen, Pisten, Gebäude | OpenStreetMap-Mitwirkende (Overpass, 23.12.2026) | [ODbL 1.0][odbl] | Lage und Namen der Türme, Seeumrisse, Wege und Straßen im Bodenbild, 140 Grundrisse, neun Lifte, baumfreie Flächen | siehe [OpenStreetMap](#openstreetmap-odbl-10) |

### Duisburg-Nord (Landschaftspark)

| Werk / Datensatz | Urheber / Anbieter, Quelle | Lizenz | Im Repo, Änderungen | Vermerk |
|---|---|---|---|---|
| DGM1 und DOM1 2025, DOP10 2024 (Bildflug 1424/24) und DOP-WMS, 3D-Mesh 2024, 3D-Messdaten Laserscanning 2025, 3D-Gebäudemodelle LoD2 (Januar 2026) | Land NRW, Bezirksregierung Köln, Geobasis NRW: https://www.opengeodata.nrw.de/produkte/geobasis/, WMS https://www.wms.nrw.de/geobasis/wms_nw_dop | [dl-de/zero-2-0][dlzero] | `assets/duisburg/boden/`, `gebaeude/`, `fern/`, `anlagen/` (Netz und Fototextur aus dem 3D-Mesh, mit dem Laserscan unter Rohrbrücken geöffnet), `helden/` (Lage, Höhen und Maße von Hochöfen, Winderhitzern, Kaminen und Gasometer), `baeume.json`; zugeschnitten, vereinfacht, umgerechnet | nicht verlangt („Jede Nutzung ist ohne Einschränkungen oder Bedingungen zulässig.“, https://www.bezreg-koeln.nrw.de/system/files/media/document/file/lizenzbedingungen_geobasis_nrw.pdf); genannt: „Geobasis NRW, dl-de/zero-2-0“ |
| Wege, Belag, Plätze, Becken, Alte Emscher, Namen der Bauten, Parkumriss (Relation 9487766), lange Brücken | OpenStreetMap-Mitwirkende (Overpass, 23.12.2026) | [ODbL 1.0][odbl] | Belagskarte, Wasserflächen, Namen, Startpunkte, Brücken im Umland | siehe [OpenStreetMap](#openstreetmap-odbl-10) |

### Paria Canyon (Buckskin Gulch)

| Werk / Datensatz | Urheber / Anbieter, Quelle | Lizenz | Im Repo, Änderungen | Vermerk |
|---|---|---|---|---|
| 3DEP-Geländemodell 1 m, Projekte UT_StatewideKane_2020_A20 und AZ_CentralCoconino_B22 | U.S. Geological Survey, 3D Elevation Program: https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer | gemeinfrei (US Public Domain; Metadaten: „Use constraints: None“) | `assets/paria/boden/hoehe.bin`; Naht zwischen Utah und Arizona überblendet, Slot des Buckskin Gulch ausgeräumt und bis zum 2,5-Fachen verbreitert | nicht verlangt. Mit Dank in der von der USGS erbetenen Form ([Crediting USGS][usgs]): „3DEP 1-meter DEM courtesy of the U.S. Geological Survey“ |
| NAIP-Luftbilder Arizona 2023 (0,3 m) und Utah 2021 (0,6 m) | USDA, Aerial Photography Field Office (heute im Farm Production and Conservation Business Center); abgerufen über https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer | gemeinfrei (US Public Domain) | `assets/paria/boden/fein.*` und `karte.*`; Schatten aufgehellt, Utah an Arizona angeglichen, Wände und Slotsohle neu eingefärbt | nicht verlangt; die NAIP-Metadaten bitten um Nennung (Wortlaut eines NAIP-Datensatzes von 2021: „The USDA-FSA Aerial Photography Field Office asks to be credited in derived products.“). Mit Dank genannt: „Luftbild: USDA Farm Production and Conservation Business Center, Aerial Photography Field Office (NAIP)“; Vermerk des Abrufdienstes: „USGS, USDA, The National Map: Orthoimagery“ |
| Mittellinien Buckskin Gulch (Weg 589106958) und Paria River (Wege 1086758235, 682277303), Mündung (Knoten 5600433672), Landesgrenze Utah/Arizona (nur zur Prüfung) | OpenStreetMap-Mitwirkende (API 0.6 und Overpass, 25.12.2026) | [ODbL 1.0][odbl] | Achse des Slots, Gelände und Bodenbild entlang der Achse | siehe [OpenStreetMap](#openstreetmap-odbl-10) |

## OpenStreetMap (ODbL 1.0)

Kartendaten © OpenStreetMap-Mitwirkende. Die Daten sind unter der Open Database License 1.0 verfügbar: https://www.openstreetmap.org/copyright, Lizenztext https://opendatacommons.org/licenses/odbl/1-0/.

Vermerk für Dateien und Bilder mit OSM-Anteil: „© OpenStreetMap-Mitwirkende, verfügbar unter der Open Database License (ODbL) 1.0, https://www.openstreetmap.org/copyright“.

- **Weitergabe unter gleichen Bedingungen:** Die Dateien der Liste A sind aus OpenStreetMap abgeleitete Datenbanken und stehen unter der ODbL 1.0, auch für alle, die sie aus diesem Repository erhalten. Wer sie verändert, mit anderem verbindet oder weitergibt, darf das Ergebnis nur unter der ODbL 1.0 weitergeben (ODbL 4.4) und keine zusätzlichen Bedingungen oder technischen Sperren hinzufügen (ODbL 4.7). Der Rechtevorbehalt für eigene Inhalte gilt für diese Daten nicht. In `src/game.js` gilt das nur für das Objekt `b4`, nicht für den übrigen Code.
- **Erzeugte Werke:** In die Dateien der Liste B sind OSM-Daten eingeflossen (Bilder, Masken, Modelle, Startpunkte). Für sie gilt der Vermerk oben (ODbL 4.3).
- **Zugang zu den Daten:** Die abgeleiteten Datenbanken der Liste A liegen vollständig im Repository. Die OSM-Auszüge der Karten Teufelsberg, Cinque Torri, Duisburg-Nord und Paria Canyon liegen nicht bei; das Verfahren liegt bei (Skripte in `daten/` und `tools/`, Abfragen in `docs/QUELLEN-*.md`, ODbL 4.6 b).

**Liste A – abgeleitete Datenbanken (OSM-Inhalte in Datenform)**

| Datei | OSM-Inhalt |
|---|---|
| `ios/Kartendaten/berlin.json` | Berliner Kartendaten des alten Spiels: Straßen, Blöcke, Grün, Wasser, Bäume, Bäche, Straßenbahn, Plätze, Viadukt |
| `src/game.js`, Objekt `b4` | dieselben Berliner Daten, in den alten Spielcode eingebettet |
| `assets/objekte/gleise.json` | Gleislinien, die Straßenbahn auf das Luftbild verschoben |
| `assets/objekte/plan.json` | Laternen, Bänke und Fahrspuren aus den Straßen; Ampeln, Körbe, Räder, Poller und Schirme nach Regeln an den Straßen gesetzt |
| `assets/boden/gelaende.json` | Wasserflächen und Brücken |
| `assets/gebaeude/kollision.json` | Aufprall von Viadukt und 21 Grundrissen |
| `assets/teufelsberg/fern/fern.json` | Lage des Grunewaldturms (Weg 23722446) |
| `assets/cinque/boden/gelaende.json` | Umrisse von Lago de Limedes und Lago Bain de Dones (Wege 38322023, 320859749) |
| `assets/cinque/felsen/felsen.json` | Namen der Türme |
| `assets/cinque/gebaeude/kollision.json`, `assets/cinque/lifte/kollision.json` | Aufprall der 140 OSM-Grundrisse und der Lifte |
| `assets/duisburg/boden/gelaende.json` | Umrisse der Becken und Teiche, Mittellinie der Alten Emscher |
| `assets/duisburg/anlagen/anlagen.json`, `kollision.json`, `flaechen.json` | Parkumriss (Relation 9487766), Namen der Bauten |
| `assets/duisburg/fern/fern.json` | lange Brücken jenseits von 6 km |
| `daten/duisburg/RAHMEN.json` | Namen der Bauten und ihre ungefähre Lage (Mitte der OSM-Umrisse, mit Kennung) |
| `daten/paria/RAHMEN.json`, `daten/paria/slot.json`, `daten/paria/achsen.json` | Mittellinien von Buckskin Gulch und Paria River, Mündung, Landesgrenze; Achse des Slots daraus |

**Liste B – erzeugte Werke mit OSM-Anteil**

| Karte | Dateien |
|---|---|
| Berlin | `assets/gebaeude/gebaeude.glb` (Viadukt, 21 Grundrisse), `assets/boden/gelaende.glb` (Spree, Kaimauern, Brücken), `assets/boden/maske.*` (Belagskarte nach Straßenbreiten) |
| Teufelsberg | `assets/teufelsberg/boden/maske.*` (Wege), `assets/teufelsberg/baeume.json` (Wege und Wasser frei), `assets/teufelsberg/fern/nah.glb` (Grunewaldturm nach Grundriss, Höhe 55 m und Plattform 36 m aus OSM) |
| Cinque Torri | `assets/cinque/boden/hoehe.bin` (Seen eben), `karte.*`, `fein.*`, `maske.*` (Wege, Straßen, Pisten, Bäche, Seen), `assets/cinque/baeume.json` (Wege, Wasser, Lifte und Gebäude frei), `assets/cinque/gebaeude/gebaeude.glb`, `assets/cinque/lifte/lifte.glb`, Startpunkte in `src/karten/cinque.js` |
| Duisburg-Nord | `assets/duisburg/boden/hoehe.bin` und `maske.*` (Wasser, Wege, Belag), `assets/duisburg/baeume.json` (Wege, Gleise, Gewässer, Industrieflächen, Parkumriss), `assets/duisburg/fern/skyline.glb` (Brücken), Startpunkte in `src/karten/duisburg.js` |
| Paria Canyon | `assets/paria/boden/` (Gelände und Bodenbild entlang der Achse), Startpunkte in `src/karten/paria.js` |

## Poly Haven (CC0)

Alle folgenden Bilder stammen von Poly Haven (https://polyhaven.com) und stehen unter [CC0 1.0][cc0] ([Lizenzseite][ph]). Eine Namensnennung ist nicht nötig; die Urheber werden trotzdem genannt. Einzelseite je Bild: `https://polyhaven.com/a/<Name>`.

| Verwendung im Repo | Name (Urheber) | Änderungen |
|---|---|---|
| Himmel der Karten, `assets/himmel/` | `kloofendal_48d_partly_cloudy_puresky` (Greg Zaal, Jarod Guest) | Farbe und Horizont bearbeitet, Umgebungslicht daraus |
| Himmel des Parcours, `assets/parcours/himmel/` | `kloppenheim_06_puresky` (Greg Zaal, Jarod Guest) | getönt, Umgebungslicht 512 × 256 |
| Alte Spielgrafik und Flugschule, eingebettet in `web/local.js` (Namen in `src/game.js`, `web/school.js`) | `asphalt_02`, `red_brick_03`, `aerial_grass_rock`, `brown_mud_leaves_01` (Rob Tuytel), `forest_ground_04` (Rob Tuytel, Rico Cilliers), `concrete_wall_004` (Dario Barresi, Charlotte Baglioni); Himmel `sky`: `kloofendal_48d_partly_cloudy_puresky` (Greg Zaal, Jarod Guest) | Texturen auf 768 × 768 verkleinert, Himmel auf 2048 × 1024 |
| Bäume Berlin, `assets/baeume/` | `bark_willow_02` (Charlotte Baglioni), `bark_platanus` (Dimitrios Savva), `bark_brown_02` (Rob Tuytel) | Rinde auf eigene Baummodelle gelegt |
| Waldsatz, `assets/wald/` | `pine_bark`, `knotted_pine_bark` (Dimitrios Savva), `jolcham_oak_bark_01` (Charlotte Baglioni), `bark_willow_02`, `bark_brown_02` | Rinde auf eigene Baummodelle gelegt |
| Waldboden, `assets/{teufelsberg,cinque,duisburg,paria}/boden/waldboden_farbe.*` | `forest_leaves_04` (Rob Tuytel) | unverändert, als ASTC gepackt |
| Station Teufelsberg, `assets/teufelsberg/station/`, `assets/teufelsberg/fassaden/station_*` | Panoramen `teufelsberg_roof`, `teufelsberg_lookout`, `teufelsberg_inner`, `teufelsberg_ground_1`, `teufelsberg_ground_2` (Greg Zaal) | Ausschnitte auf eigene Modelle projiziert, Maße des Turms daraus; abgebildete Graffiti und Wandbilder ersetzt (siehe unten) |
| Bodenbild Cinque Torri, `assets/cinque/boden/karte.*`, `fein.*` | `aerial_rocks_01`, `aerial_rocks_02`, `aerial_rocks_04`, `aerial_grass_rock`, `aerial_ground_rock` (Rob Tuytel), `rocky_terrain_02`, `rocky_terrain_03`, `marble_cliff_04`, `marble_cliff_05` (Amal Kumar) | nur als Helligkeitsmuster, die Farbe kommt von Sentinel-2 |
| Nahboden Cinque Torri, `assets/cinque/boden/nahboden.*` | `leafy_grass` (Charlotte Baglioni), `rocks_ground_01`, `aerial_grass_rock` (Rob Tuytel) | als Strukturbild ohne Farbe in drei Kanälen gemischt |
| Felsbild, `assets/cinque/boden/felswand.*`, `assets/paria/boden/felswand.*` | `cliff_side` (James Ray Cock, Jenelle van Heerden, Dario Barresi), `gray_rocks` (Dimitrios Savva, Cinque Torri), `gravelly_sand` (Dario Barresi, Paria) | in Kanäle gemischt, Farbe aus dem Bodenbild |
| Alpine Fassaden, `assets/cinque/fassaden/alpin_*` | `rustic_stone_wall_02` (Amal Kumar), `old_planks_02`, `medieval_wood` (Rob Tuytel), `plastered_wall_02` (Charlotte Baglioni), `concrete_wall_004` (Dario Barresi, Charlotte Baglioni) | zu acht Stilen zusammengesetzt |
| Heldenbauten Duisburg, `assets/duisburg/helden/stahl_*`, `ziegel_*` | `metal_plate_02`, `red_brick_03` (Rob Tuytel), `rust_coarse_01` (Dimitrios Savva, Rico Cilliers) | Stahl und Rost gemischt |
| Parcours, `assets/parcours/tex/` | `asphalt_track`, `container_side` (Dimitrios Savva), `concrete_floor_worn_001` (Dimitrios Savva, Rico Cilliers), `grass_ground` (Charlotte Baglioni), `box_profile_metal_sheet` (Amal Kumar), `painted_metal_shutter` (Dario Barresi, Rico Cilliers, Charlotte Baglioni), `concrete_wall_008` (Dario Barresi, Charlotte Baglioni), `wood_planks_grey`, `metal_plate_02` (Rob Tuytel) | 1k, teils grau zum Einfärben, Verschattung eingerechnet |

**Graffiti am Teufelsberg:** Die Panoramen von Greg Zaal sind CC0, die darauf abgebildeten Graffiti und Wandbilder aber Werke der Künstlerinnen und Künstler am Teufelsberg. In diesem Repository sind sie durch neutrale Flächen ersetzt: in `assets/teufelsberg/station/turm_*` und `radom_*` (Farbe und ORM) sowie in `assets/teufelsberg/fassaden/station_{beton,blech,putz,skelett}_farbe.*` und `_orm.*` und in `station_wandbild_*` (Farbe, ORM, Normalen); zusammen 34 Dateien. Die bemalten Dachflächen im Luftbild (`assets/teufelsberg/boden/fein.*`, `karte.*`) sind übermalt. Die Werkzeuge in `tools/station/`, `tools/fassaden/` und `daten/teufelsberg/` erzeugen diese Fassung. Damit entfällt auch die nach Fotos nachgemalte Schrift an der Brüstung des Hauptbaus.

## Software und Schriften

| Werk | Urheber, Quelle | Lizenz | Im Repo | Vermerk |
|---|---|---|---|---|
| three.js 0.180.0 | three.js authors, https://github.com/mrdoob/three.js (npm `three`) | MIT, [`web/licenses/Three.txt`](web/licenses/Three.txt) | gebündelt in `web/school.js`; das Spiel lädt `three` samt Beispielmodulen beim Bau über npm (nicht im Repo), darunter den meshopt-Decoder (MIT, Copyright (C) 2016-2024 Arseny Kapoulkine) | „Copyright © 2010-2025 three.js authors“ |
| martini (RTIN-Geländenetz) | Mapbox, https://github.com/mapbox/martini | ISC, [`web/licenses/martini.txt`](web/licenses/martini.txt) | `src/rtin.js`: Code angepasst, Lizenztext im Dateikopf; `tools/fern/rtin.c`: nur das Verfahren in C nachgebaut, kein Code übernommen | „Copyright (c) 2019, Mapbox“ |
| Barlow Condensed | The Barlow Project Authors, https://github.com/jpt/barlow | [SIL OFL 1.1][ofl], [`web/licenses/BarlowCondensed.txt`](web/licenses/BarlowCondensed.txt) | `web/barlow.woff2` | „Copyright 2017 The Barlow Project Authors (https://github.com/jpt/barlow)“ |
| Inter | The Inter Project Authors, https://github.com/rsms/inter | [SIL OFL 1.1][ofl], [`web/licenses/Inter.txt`](web/licenses/Inter.txt) | `web/inter.woff2` | „Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter)“ |
| IBM Plex Mono | IBM Corp., https://github.com/IBM/plex | [SIL OFL 1.1][ofl] mit Reserved Font Name „Plex“, [`web/licenses/IBMPlexMono.txt`](web/licenses/IBMPlexMono.txt) | `web/mono.woff2` | „Copyright © 2017 IBM Corp. with Reserved Font Name "Plex"“ |
| Vorbild für die RC-N1-Auswertung | IvanYaky, https://github.com/IvanYaky/DJI_RC-N1_SIMULATOR_FLY_DCL | [Apache-2.0][apache] | kein Code übernommen. Übernommen sind nur Protokollangaben (Paketaufbau, Prüfsummen mit den Startwerten 0x77 und 0x3692, Leseanfrage 06/01 für die Sticks, Byte-Lagen, Wertebereich 364–1024–1684) in `ios/StickDecoder.swift` und `ios/GamepadWerte.swift`. Den Befehl 06/24 der Vorbilder sendet DRIFT nicht. | nicht verlangt; genannt aus Dank |
| Vorbild für die Tasten der RC-N1 | usatenko, https://github.com/usatenko/DjiMini2RCasJoystick (angeregt von https://github.com/hjstn/miniDjiController, ebenfalls Apache-2.0) | [Apache-2.0][apache] | kein Code übernommen; übernommen sind Tastenbelegung und Befehl 06/27 in `ios/StickDecoder.swift` | nicht verlangt; genannt aus Dank |
| Bau- und Testwerkzeuge esbuild 0.28.2, pngjs 7.0.0 (MIT), playwright-core 1.66.1 (Apache-2.0) | npm-Registry https://registry.npmjs.org (laut `package-lock.json`) | MIT, [Apache-2.0][apache] | nicht im Repo; nur in `package.json` und `package-lock.json` genannt und bei `npm install` geladen | – |

## Nur angesehen oder als Werkzeug benutzt (nicht im Repo)

- Fotos von Wikimedia Commons (Teufelsberg, Baumarten; CC0, CC BY, CC BY-SA; Einzelnachweise in `docs/QUELLEN-teufelsberg.md`): nur als Vorlage für Form, Maß und Farbe angesehen. Kein Bildinhalt im Repository; Kontrollbilder mit Ausschnitten sind nicht enthalten.
- macOS-Systemschriften (Helvetica, Arial, Arial Bold): nur zum Malen frei erfundener Ladenschilder (`tools/fassaden/textur.py`) und für Kontrollbögen (`tools/fern/vergleich*.py`) benutzt; keine Schriftdatei im Repository.
- Werkzeuge zur Aufbereitung: Blender, meshoptimizer, PROJ/pyproj, GDAL/rasterio, NumPy, SciPy, Shapely.

[ccby]: https://creativecommons.org/licenses/by/4.0/deed.de
[odbl]: https://opendatacommons.org/licenses/odbl/1-0/
[iodl]: https://www.dati.gov.it/iodl/2.0/
[dlzero]: https://www.govdata.de/dl-de/zero-2-0
[cc0]: https://creativecommons.org/publicdomain/zero/1.0/
[ph]: https://polyhaven.com/license
[sentinel]: https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice
[copdem]: https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf
[usgs]: https://www.usgs.gov/information-policies-and-instructions/crediting-usgs
[ofl]: https://scripts.sil.org/OFL
[apache]: https://www.apache.org/licenses/LICENSE-2.0
