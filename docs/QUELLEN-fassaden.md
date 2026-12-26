# Quellen Fassaden

Alle Texturen in `assets/fassaden/` sind selbst erzeugt. Es wurden keine Fotos, Modelle, Texturen oder Logos Dritter geladen oder verwendet.

- 15 Stile: altbau, platte, glas, stein, band, klassik, raster, rathaus, kirche, bogen, dom, parkinn, behrens (Alexander- und Berolinahaus), kaufhaus (Galeria), rohbau (Hochhausbaustelle am Platz). Dazu `erdgeschoss` mit Läden, Hauseingängen und Schaufenstern ohne Schrift.
- Erzeugung: `tools/fassaden/modell.py` (3D-Modul in Blender, orthografisch gerendert), `textur.py` (Zusammensetzen), `erdgeschoss.py` (Bogen mit Läden und Eingängen), `abschluss.py` (fassaden.json), `kontrolle.py` (Kontrollbilder). Alle Stile auf einen Blick: docs/bilder/fassaden-stile.jpg (nicht im Repo). Die Bilder in docs/kontrolle-fassaden (nicht im Repo) zeigen noch die erste Fassung mit sechs Stilen.
- Orientierung an Bautypen rund um den Alexanderplatz nach allgemeinem Wissen, nicht nach Aufmaß: WBS-70/P2-Platte, Vorhangfassade der 60er, Muschelkalk, Altbau-Putz, Bandfenster, Rasterfassade, Sandstein, Backstein. Die Wände zeigen den Bautyp, nicht das einzelne Haus. behrens und kaufhaus sind aus der Erinnerung an die Gebäude nachgebaut, nicht nach Foto oder Aufmaß. Ladenschilder sind Gattungsnamen (Friseur, Buchhandlung), keine Marken.
- Lizenz: eigenes Werk des Projekts.

## Zum Einbau
- v = 0 ist die Unterkante des Moduls. Das Spiel lädt die Bilder vorab gespiegelt und mit `flipY` aus; Normalen im OpenGL-Sinn, `normalScale` 1.
- Farbe sRGB; Normal und ORM linear. ORM als `aoMap` + `roughnessMap` + `metalnessMap`, `roughness` = `metalness` = 1.
- Scheiben tragen einen Metallanteil. Das ist Absicht: so spiegeln sie senkrecht etwa 11 bis 22 % statt der 4 % eines reinen Nichtmetalls. Ohne `envMap` wirken sie deshalb zu dunkel.
- Weiches Himmelslicht (Schatten unter Sturz, in Loggien) ist zu 72 % in die Farbe eingerechnet. `aoMapIntensity` daher 0.5 bis 0.7.
- `anisotropy` 8 oder höher, Wiederholung `RepeatWrapping`.
- Zusatzfelder `achsen` und `geschosse` in fassaden.json: Je Gebäude um ganze Achsen und Geschosse versetzt beginnen (u + k/achsen, v + k/geschosse), dann fällt die Wiederholung nicht auf.
