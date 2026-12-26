# Quellen Karte 4 „Parcours“ (DRIFT FPV, Stand 24.12.2026)

Der Zeitparcours ist ein erfundener Ort: ein alter Industriehof mit Hallen, Containern und einem Tunnel, auf dem eine FPV-Rennstrecke aufgebaut ist. Strecke, Tore und Hindernisse sind seit dem ersten Parcours dieselben (Code in `src/game.js`, Funktion `O7`); neu ist nur die Optik (`src/parcours.js`). Die App ist privat und läuft offline.

## Übersicht der Quellen

| Quelle | Lizenz | genutzt für |
|---|---|---|
| Poly Haven, Greg Zaal und Jarod Guest: HDRI `kloppenheim_06_puresky` (4k, veröffentlicht 26.11.2022) | CC0 | Himmel (`assets/parcours/himmel/himmel.jpg`, getont), Umgebungslicht (`umgebung.hdr`, 512 × 256), Horizontfarben für den Dunst, Richtung der Sonne |
| Poly Haven, Dimitrios Savva: `asphalt_track` | CC0 | Fahrbahn (`tex/asphalt_*`) |
| Poly Haven, Dimitrios Savva und Rico Cilliers: `concrete_floor_worn_001` | CC0 | Betonflächen des Hofs (`tex/beton_*`) |
| Poly Haven, Charlotte Baglioni: `grass_ground` | CC0 | Wiese um den Hof (`tex/gras_*`) |
| Poly Haven, Dimitrios Savva: `container_side` | CC0 | Wände der Container (`tex/container_*`, grau, im Spiel eingefärbt) |
| Poly Haven, Amal Kumar: `box_profile_metal_sheet` | CC0 | Trapezblech der Hallen und Dächer (`tex/blech_*`, grau, eingefärbt) |
| Poly Haven, Dario Barresi, Rico Cilliers und Charlotte Baglioni: `painted_metal_shutter` | CC0 | Rolltore der Hallen (`tex/rolltor_*`, grau, eingefärbt) |
| Poly Haven: `concrete_wall_008` (seit 24.12. morgens, vorher `precast_concrete_wall`, das wie Bruchstein aussah) | CC0 | Sichtbeton: Tunnelwände, Brücken, Sockel der Hallen und Masten, Stufen der Tribüne (`tex/betonwand_*`) |
| Poly Haven: `wood_planks_grey` | CC0 | Bohlen auf den Stufen der Tribüne (`tex/holz_*`) |
| Poly Haven, Rob Tuytel: `metal_plate_02` | CC0 | Stahlteile: Stützen, Masten, Poller, Riegel (`tex/stahl_*`) |
| Waldsatz dieses Projekts (`assets/wald/impostor.webp`, siehe `assets/wald/wald.json`) | eigene Arbeit (Rinden von Poly Haven, CC0) | Bäume um den Hof (`assets/parcours/baeume.webp`: je Art Vorder- und Seitenansicht) |

Geladen am 23.12.2026 (`concrete_wall_008` und `wood_planks_grey` am 24.12.) über `https://api.polyhaven.com/files/<name>` und `dl.polyhaven.org` (1k-Fassungen der Texturen, 4k-Fassung des Himmels), ohne Konto. Die Rohdaten liegen nur auf dem Mac mini (nicht im Repo).

## Aufbereitung

- `tools/parcours/polyhaven.py` lädt Farbe, Normale (OpenGL), Rauheit/Metall/Verschattung (`arm`).
- `tools/parcours/texturen.py`: Farbe mit eingerechneter Mikroverschattung, einfärbbare Sätze (Container, Blech, Rolltor) als Graustufen mit fester mittlerer Helligkeit; ORM = `arm` (R Verschattung, G Rauheit, B Metall). Beton, Betonwand und Holz auf 512 px verkleinert (Budget).
- `tools/parcours/himmel.py`: Sonne im HDR gefunden (Schwerpunkt der hellsten Pixel), Panorama so gedreht, dass die Sonne im Westnordwesten steht (Azimut 285°), mit derselben ACES-Kurve wie das Spiel getont (Belichtung 0,35) und als obere Halbkugel gespeichert (4096 × 1024). Unter dem Horizont kein Foto: dort Horizontfarbe; das Umgebungslicht bekommt unten einen warmen, dunklen Boden.
- `tools/parcours/baeume.py`: Kacheln aus dem Waldatlas, Ränder mit Blattfarbe aufgefüllt (keine dunklen Säume in kleinen Mip-Stufen).
- `tools/parcours/astc.cjs`: ASTC-Fassungen (.bin) wie `tools/astc.cjs`, Farben und Himmel 4 × 4, Normalen und ORM 8 × 8.

## Im Spiel erzeugt (keine Bilddatei)

Tornummern- und Start-/Zieltafeln (LED-Raster), Werbebanden „DRIFT FPV · ZEITPARCOURS“, Fahnen, Warnstreifen, Fensterbänder mit erleuchteten Scheiben, Fassaden der Häuser am Rand, Polster der Slalomtürme, Schriftzüge „HALLE 1–6“, Gitter des Bauzauns, Leuchtfelder der Strahler und die Bodenverschattung um alles, was auf dem Boden steht: alles als Leinwandbild beim Laden der Karte (`src/parcours.js`). Pfützen auf dem Hofbeton, das Wehen der Fahnen und die Lichtflecken der Tunnel-LEDs und Strahler rechnet der Shader bzw. sind Farbverläufe, keine Bilder. Schriften aus dem Spiel (Barlow, Mono).

## Nicht echt

- Der ganze Ort ist erfunden: kein echter Industriehof, keine echte Rennserie. Hallen, Container, Tunnel, Tribüne und Tore folgen dem alten Parcours, Farben und Materialien sind frei gewählt.
- „DRIFT FPV“, „ZEITPARCOURS“, die Hallennummern und die Bandenschrift sind Gestaltung, keine echten Marken oder Sponsoren.
- Die Sonne steht im Spiel 19° hoch (im Foto knapp 7°): flachere Sonne würde lange Schatten über den ganzen Hof legen. Richtung wie im Foto, aber das Foto wurde dafür gedreht.
- Die Häuser am Rand und ihre erleuchteten Fenster sind ausgedacht. Sie stehen wie im alten Parcours auf einem Ring, sind aber hinter den Kartenrand geschoben (einige standen vorher innerhalb und hatten keine Kollision).
- Die Bäume stammen aus dem Waldsatz des Teufelsbergs, ihre Arten sind zufällig verteilt (Nadelbäume, wo der alte Parcours Kiefern hatte).
- Bauzaun, Flutlichtmasten (32 m, hinter dem Kartenrand), Strahler an den Hallenstützen und die Pfützen sind ausgedacht.
