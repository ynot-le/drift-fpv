# Quellen Baustein KARTE

| Daten | Stand | Quelle | Lizenz |
|---|---|---|---|
| TrueDOP RGBI 20 cm, 4 Kacheln | Sommer 2025 | Geoportal Berlin, gdi.berlin.de/data/truedop_2025_sommer | dl-de/zero-2-0 |
| LoD2-Gebäude (CityGML), 12 Kacheln | 03/2026 | Geoportal Berlin, gdi.berlin.de/data/a_lod2 | dl-de/zero-2-0 |
| DOM1, Laserhöhen 1 m, 4 Kacheln | Laserbefliegung 2025, Serverstand 16.12.2026 | Geoportal Berlin, gdi.berlin.de/data/dom/atom/DOM1_<kachel>.zip | dl-de/zero-2-0 |
| bDOM, Höhen aus Bildern 1 m, 4 Kacheln | Bildflug 2026, Stand 27.05.2026 | Geoportal Berlin, gdi.berlin.de/data/bdom/atom/<kachel>.zip | dl-de/zero-2-0 |
| DGM1, Geländehöhe 1 m | wie geladen | Geoportal Berlin | dl-de/zero-2-0 |
| Kartendaten/berlin.json (Straßen, Viadukt, Wasser, Gleise) | vorhandene Spieldatei | aus dem bestehenden Xcode-Projekt. Übernommen: Viadukt-Umriss und Straßendurchlässe, Wasserflächen und Brücken, Gleislinien (gleise.json, die Straßenbahn am Luftbild nachgerückt), Straßenbreiten für die Belagskarte, Grundrisse von 21 Häusern mit begrüntem Dach, die im LoD2 fehlen | © OpenStreetMap-Mitwirkende, ODbL 1.0 (laut ios-original/LIESMICH.md, nicht im Repo; Nennung steht im Startbild) |

Kacheln der Höhendaten: 390_5818, 390_5820, 392_5818, 392_5820. Das DGM1 dient nur als Nullhöhe für die Dachhöhen, der Boden im Spiel ist flach, nur die Spree liegt 3,2 m tiefer.
Verarbeitung: daten/60_zusammenbau.sh, auf dem Mac mini. Die Skripte in dieser Reihenfolge:

| Skript | macht |
|---|---|
| 05_hoehen.py | DOM1 und bDOM laden, mit dem DGM1 auf ein gemeinsames 1-m-Raster bringen |
| 10_lesen.py, 20_lagekontrolle.py | LoD2 einlesen, Lage gegen die alte Spielkarte messen |
| 35_gleise.py | Gleise zu Ketten verbinden und glätten, Straßenbahn auf die Schienen im Luftbild schieben |
| 15_oberflaeche.py | Häuser mit falscher Höhe neu aufbauen, Türme aus Geschossen, 142 fehlende Bauten und Dachaufbauten ergänzen, alles aus der Höhenmessung |
| 40_gebaeude.py | Häuser, Dächer, Viadukt, Hallen, Stützen, Kollision. Stil und Farbe je Haus aus Nutzung, Höhe, Grundriss und Lage geschätzt |
| 31_sonne.py | Sonnenstand aus den Schatten im Luftbild |
| 32_boden.py, 33_boden_fein.py | Bodenbilder: kleine JPG und feine gepackte Fassung |
| 34_autos.py | Autos auf der Fahrbahn im 20-cm-Luftbild finden |
| 36_wasser.py | Spree tiefer legen, Kaimauern, Brückenplatten, Geländer, U-Bahn-Treppen |
| 37_flecken.py | Menschen, Autos, Schirme und ihre Schatten aus dem Luftbild nehmen, Belagskarte (Fahrbahn, Grün, Hausabstand), Standorte der Passanten |
| 38_leben.py | Gehstrecken der Passanten (auf sandigen Baufeldern entfallen sie), Fahrspuren für den Verkehr |
| 39_moebel.py | Ampeln, Papierkörbe, Fahrräder, Poller, Sonnenschirme nach Regeln gesetzt, nicht gemessen |
