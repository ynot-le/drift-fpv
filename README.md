# DRIFT FPV

Ein FPV-Flugsimulator an echten Orten. Berlin-Mitte, der Teufelsberg, die Cinque Torri, der Landschaftspark Duisburg-Nord und der Paria Canyon sind aus offenen Geodaten nachgebaut: amtliche Höhen-, Luftbild- und Gebäudedaten, Satellitenbilder und ein Fotogrammetrie-Scan. Geflogen wird am iPhone und am Mac mit der Fernsteuerung DJI RC-N1 oder mit einem Gamepad wie dem PS5-Controller. Ohne eines davon lassen sich nur die Menüs öffnen.

![FPV-Ansicht in Berlin-Mitte mit Fernsehturm und Fluganzeige](bilder/02-berlin-fernsehturm.jpg)

## Was es ist

- **Üben für den echten Flug:** dieselbe Fernsteuerung und dieselben Stick-Modes wie draußen, nur kosten Abstürze nichts. Die Drohne bleibt aus. Von der RC-N1 werden nur Stick- und Tastenwerte gelesen, es gehen keine Befehle an Drohne oder Kamera.
- **Eigene Flugphysik** mit 360 Rechenschritten je Sekunde. Tinywhoop, Cinewhoop, 5″ Race und 7″ Long Range haben eigene Werte für Masse, Schub, Trägheit und Luftwiderstand. Mini 3 und DJI FPV fliegen mit den Grundwerten des 5″ Freestyle und einer eigenen Flughilfe.
- **Zwei Wege zum Spielen:** als iPhone-App „DRIFT Neu“ oder am Mac in Chrome. Gebaut mit Three.js. Das Spiel braucht kein Internet.

## Karten

![Startmenü mit der Kartenauswahl](bilder/01-menue.jpg)

Es gibt sieben Karten, fünf davon zeigen echte Orte.

### Berlin-Mitte

Vom Alexanderplatz geht es am Fernsehturm vorbei die Spree entlang bis zur Museumsinsel, mit Häusern, Bäumen und Luftbild aus dem Geoportal Berlin.

![Museumsinsel mit dem Berliner Dom](bilder/03-berlin-museumsinsel.jpg)

### Teufelsberg, Berlin-Grunewald

Auf dem Trümmerberg steht die alte Abhörstation: Du kreist um die fünf Radome und steigst durchs Treppenhaus bis in die oberste Kuppel. Die Graffiti und Wandbilder der echten Station sind in diesem Repo durch schlichte Flächen ersetzt (siehe [Quellen und Lizenzen](#quellen-und-lizenzen)).

![Radome der Abhörstation auf dem Teufelsberg](bilder/04-teufelsberg.jpg)

### Cinque Torri, Dolomiten

Über Cortina d’Ampezzo stehen fünf Felstürme, deren Form aus einem Fotogrammetrie-Scan stammt: Du fliegst zwischen den Türmen hindurch und an den Wänden entlang.

![Zwischen den Felstürmen der Cinque Torri](bilder/05-cinque-torri.jpg)

### Duisburg-Nord, Landschaftspark

Du startest oben auf der Gichtbühne von Hochofen 5 im alten Hüttenwerk Meiderich. Unter dir liegen Winderhitzer, Gasleitungen und Gießhallen, vor dir der Gasometer.

![Hochofen im Landschaftspark Duisburg-Nord](bilder/06-duisburg-nord.jpg)

### Paria Canyon, Utah und Arizona

Du startest im Mündungskessel, wo der Buckskin Gulch in die Paria mündet. Von dort geht es die Paria hinab durch die Kehren oder hinauf in den engen Slot. Diese Karte ist noch eine Probe, siehe [Stand und Grenzen](#stand-und-grenzen).

<p><img src="bilder/07-paria-slot.jpg" alt="Im Slot des Buckskin Gulch" width="49%"> <img src="bilder/08-paria-kessel.jpg" alt="Mündungskessel vom Rand gesehen" width="49%"></p>

### Parcours (erfunden)

Auf einem alten Industriehof im Abendlicht stehen Hallen, Container, ein Tunnel und 23 Tore, die als Zeitstrecke dienen.

![Tore im Parcours](bilder/09-parcours.jpg)

### Wald „Kiefernhain“ (erfunden)

Ein Waldweg zwischen Kiefern: Du tauchst zwischen die Stämme ab, folgst dem Weg und steigst über die Wipfel.

![Waldweg im Kiefernhain](bilder/12-wald.jpg)

## Drohnen und Ansichten

Es gibt sieben Drohnentypen mit zusammen zehn Flugmodi, aufgeteilt in drei Gruppen. Voreingestellt ist Mini 3 · Normal.

| Gruppe | Flugmodi |
|---|---|
| Kameradrohne | Mini 3 · Cine, Normal, Sport (bis 22, 36 und 58 km/h) |
| FPV mit Hilfe | DJI FPV · Normal, Sport (bis 54 und 97 km/h) |
| Acro | Tinywhoop, Cinewhoop, 5″ Freestyle, 5″ Race, 7″ Long Range |

In den beiden Gruppen mit Hilfe bremst die Drohne, wenn du beide Sticks loslässt. Im Acro-Modus gibt es keine Hilfe: Lässt du los, bleibt die Neigung erhalten.

Es gibt drei Ansichten. Du wechselst sie mit **V** (Mac), mit dem Augen-Knopf (iPhone) oder im Setup unter **Ansicht im Flug**:

- **FPV:** aus der Drohne
- **Verfolger:** hinter der Drohne
- **Sichtflug:** vom Startpunkt auf Augenhöhe, wie beim Fliegen auf Sicht

![Verfolger-Ansicht hinter der Drohne](bilder/11-verfolger.jpg)

Drei Hilfen sind voreingestellt und lassen sich in der Pause und im Setup einzeln abschalten: der künstliche Horizont, die Flugbahn mit Marke am Aufprallort und die Hebelhilfe (nur in Mode 2 und 3). **Sanft landen** ist ebenfalls voreingestellt: Ruhiges, aufrechtes Aufsetzen zählt dann nicht als Absturz.

## Spielarten

| Spielart | Worum es geht |
|---|---|
| Freiflug | Karte und Startpunkt wählen und frei fliegen. |
| Ideallinie | Du fliegst eine vorgegebene Linie mit Ringen etwa alle 25 m. Ein Tempo-Geist und ein Bestzeit-Geist fliegen mit. Gold, Silber oder Bronze gibt es bis zum 1,05-, 1,2- oder 1,4-Fachen der Vorgabezeit, aber nur, wenn du mindestens 60 % der Zeit auf der Linie bleibst. |
| Zeitparcours | Die Strecke hat 23 Tore. **Zeitflug · 100 %** zählt die Bestzeit für jeden Flugmodus. **Training · 65 %** ist Zeitlupe: Du kannst auch nur einen von fünf Abschnitten üben und nach einem Absturz am letzten Tor weitermachen. |
| Flugschule | Sieben Übungen, von „Höhe halten“ bis „Rechtskurve“. Erst siehst du zu, dann fliegst du nach, in Zeitlupe oder in Echtzeit. Die Flugschule nutzt immer Mode 2 ohne Umkehr. |
| Duell | Gegen ein zweites iPhone oder den Übungsgegner, als Rennen oder als Gefecht. |
| Flugbuch | Jeder Flug wird auf dem Gerät gespeichert. Das Flugbuch zeigt die Abstürze je 10 Minuten Flugzeit, woran es lag und die letzten Flüge. |

Ideallinien gibt es auf sechs Karten, zusammen zwölf:

| Karte | Strecken |
|---|---|
| Berlin-Mitte | Spree-Linie, Fernsehturm-Dive |
| Teufelsberg | Radom-Runde, Turm-Durchflug |
| Cinque Torri | Durch die Türme, Vom Nuvolau zwischen die Türme, Fünf-Türme-Runde |
| Duisburg-Nord | Hochofenrunde, Hüttenrunde, Kaminslalom |
| Parcours | Tormitten |
| Wald | Waldweg |

![Ideallinie „Durch die Türme“ an den Cinque Torri mit Ring und Tempo-Geist](bilder/13-ideallinie.jpg)

### Duell

Schalte im **Setup** den Schalter **Duell mit zweitem iPhone** ein. Dann erscheint im Menü der Knopf **Duell**. Am Mac spielst du gegen den Übungsgegner.

- **Gegner:**
  - Ein zweites iPhone in der Nähe. Bei beiden muss WLAN an sein. Die iPhones verbinden sich direkt, ohne Internet und ohne Server, und brauchen dieselbe Version des Spiels (sonst zeigt die Lobby „Anderer Spielstand“).
  - Oder der **Übungsgegner** in vier Stärken: Leicht, Mittel, Schwer und Profi. Er braucht kein Netz.
- **Rennen:** Beide fliegen dieselbe Strecke und starten gemeinsam. Wer zuerst im Ziel ist, gewinnt.
- **Gefecht:** Es gibt eine Bordwaffe mit Leuchtspur und einen Schild. Punkte gibt es für Abschüsse, und stürzt eine Drohne ab, bekommt der Gegner einen Punkt. Eine Runde endet bei 5 Punkten oder nach 3 Minuten.

![Gefecht gegen den Übungsgegner in Duisburg-Nord mit Leuchtspuren und Trefferring](bilder/10-duell.jpg)

![Duell-Lobby mit Gegner, Stärke, Modus, Gebiet, Strecke und Drohne](bilder/10b-duell-lobby.jpg)

## Steuerung

### DJI RC-N1

- **Am iPhone:** Setze das iPhone in die Halterung und verbinde es mit dem passenden Handykabel oben an der RC-N1 (USB-C oder Lightning). Schalte dann die Fernsteuerung ein. Die Drohne bleibt aus und DJI Fly geschlossen. Öffne in DRIFT **Steuerung** und warte etwa sieben Sekunden. Dann steht dort „DJI RC-N1“ mit einer Frequenz in Hz.
- **Am Mac:** Schalte die RC-N1 ein und stecke sie über den USB-C-Anschluss unten am Gerät mit einem USB-Datenkabel an den Mac. Schließe vorher DJI Assistant.
- **Im Setup:**
  - Stick-Belegung Mode 1 bis 4 (voreingestellt ist Mode 2), jede Achse lässt sich umkehren. Die Flugschule nutzt immer Mode 2.
  - Gaskurve „RC-N1 · Schwebeschub mittig“ oder „FPV · linearer Knüppelweg“.
  - Die Drehrichtung des Kamerarads lässt sich umkehren.

| Mode 2 | Funktion |
|---|---|
| Links ↑ ↓ | Schub |
| Links ← → | Gieren |
| Rechts ↑ ↓ | Nicken |
| Rechts ← → | Rollen |
| Kamerarad | Blick hoch und runter |

### Gamepad

- **Am iPhone:** Unterstützt werden über Apples GameController-Schnittstelle PS5-Controller (DualSense) sowie PS4-, Xbox- und MFi-Controller. Koppeln in den iOS-Einstellungen unter Bluetooth.
- **Am Mac:** Kopple den PS5-Controller in den Systemeinstellungen unter Bluetooth. Halte dazu die PS-Taste und die Create-Taste gedrückt, bis die Lichtleiste blinkt. Oder schließe ihn mit einem USB-C-Datenkabel an. Der Browser sieht den Controller erst, wenn du im Spiel eine Taste daran drückst, am besten Kreuz: Die PS-Taste öffnet am Mac je nach Einstellung das Launchpad. Unter **Steuerung** steht dann „PS5-Controller · verbunden“. Andere Controller mit Standardbelegung, etwa von PS4 oder Xbox, sollten ebenso gehen.
- Die Sticks folgen der Stick-Belegung im Setup.
- R2 oder Steuerkreuz hoch hebt den Blick, L2 oder Steuerkreuz runter senkt ihn. R1 ist der Abzug im Duell.
- Solange ein Gamepad verbunden ist, hat es Vorrang vor der RC-N1.

![Fenster Steuerung am Mac mit verbundenem PS5-Controller und den Stickwerten](bilder/14-ps5-controller.jpg)

### Schießen im Duell

- **RC-N1 am iPhone:** Es schießen die hinteren Tasten (Fn, Foto/Video) und der Auslöser oben rechts. Bis du eine dieser Tasten zum ersten Mal drückst, schießt die Drohne von selbst, sobald der Gegner im Fadenkreuz ist. Das gilt auch nach jedem neuen Verbinden.
- **RC-N1 am Mac:** Ihre Tasten kommen dort nicht an. Es schießt die Taste **F**, und die Drohne schießt zusätzlich von selbst.
- **Gamepad:** Es schießt **R1**, am Mac auch die Taste **F**. Von selbst schießt die Drohne dann nicht.
- Mit **Setup › Autofeuer** schießt sie immer auch von selbst.

### Tastatur (am Mac)

Geflogen wird am Mac mit der RC-N1 oder einem Gamepad. Fehlt das Signal, zeigt der Startknopf „Steuerung verbinden“. Die Tastatur bedient alles andere:

| Taste | Wirkung |
|---|---|
| Enter | Flug starten, im Duell nur weiter aus der Pause |
| Esc oder Leertaste | Pause und weiter |
| R | Neustart (nicht im Duell) |
| ⌫ | in der Pause oder nach einem Absturz 3 Sekunden zurück (nicht im Duell) |
| V | Ansicht wechseln |
| F | Vollbild, im Duell Abzug |
| ? | Hilfe zur Steuerung |
| 1 bis 7 | Karte wählen (im Menü): 1 Cinque Torri, 2 Wald, 3 Teufelsberg, 4 Berlin, 5 Parcours, 6 Duisburg-Nord, 7 Paria Canyon |

## Installation

Das Repo ist privat. Wenn du eingeladen bist, kannst du es mit deinem GitHub-Konto klonen. Der Download ist rund 400 MB groß. Nach dem Klonen belegt der Ordner rund 1 GB (gut 600 MB Dateien, fast nur Kartendaten, dazu der Git-Verlauf). Mit beiden gebauten Fassungen sind es knapp 2 GB.

Vorher brauchst du:

- die Xcode Command Line Tools (`xcode-select --install`), sie bringen `git` und Python 3 mit,
- Node.js 20 oder neuer (von [nodejs.org](https://nodejs.org) oder mit `brew install node`),
- eine Anmeldung bei GitHub für das private Repo, etwa mit `gh auth login` oder GitHub Desktop.

```sh
git clone https://github.com/ynot-le/drift-fpv.git
cd drift-fpv
npm install
```

### Am Mac (Chrome)

Du brauchst:

- Google Chrome. Ist Chrome nicht installiert, öffnet sich der Standardbrowser. Der Browser muss WebGL 2 können.
- Eine RC-N1 mit USB-Datenkabel oder ein Gamepad, etwa einen PS5-Controller.

```sh
npm run build:mac
```

Der Bau schreibt den Ordner `site-mac/`. Die Warnung zum iPhone-Budget ist dabei normal.

Danach startest du das Spiel mit einem Doppelklick auf **DRIFT am Mac starten.command** im Projektordner. Oder im Terminal:

```sh
python3 tools/mac/start.py
```

Chrome öffnet `http://127.0.0.1:4175/index.html?map=berlin`. Ist der Port belegt, steht die Adresse im Terminalfenster; auf einem anderen Port beginnen Einstellungen, Bestzeiten und Flugbuch leer. Das Spiel ist nur auf diesem Rechner erreichbar. Lass das Fenster offen, solange du spielst. Beenden kannst du mit ctrl + C.

### Auf dem iPhone (Xcode)

Du brauchst:

- Einen Mac mit Xcode 16 oder neuer, erprobt mit Xcode 26.3. Ob Xcode dein iPhone unterstützt, zeigt die Geräteauswahl in Xcode.
- Ein iPhone mit iOS 17 oder neuer.
- Einen Apple Account. Ein kostenloses Personal Team reicht.

So installierst du die App:

1. Baue das Spiel für das iPhone: `npm run build:iphone`. Das schreibt den Ordner `site/`. Xcode kopiert ihn bei jedem Build in die App. Fehlt der Ordner, bricht der Build mit einem Hinweis ab.
2. Öffne `ios/DriftFPV.xcodeproj` in Xcode.
3. Wähle links das blaue Projekt und dann **Targets › DriftFPV › Signing & Capabilities**:
   - **Team:** dein Personal Team. Melde dich dafür unter **Xcode › Settings › Accounts** mit deinem Apple Account an.
   - **Automatically manage signing:** eingeschaltet lassen.
   - **Bundle Identifier:** Die vorgegebene ID `com.example.driftfpv` ist nur ein Platzhalter. Trage eine eigene, eindeutige ID ein, etwa `de.deinname.driftfpv`.
4. Schließe das iPhone per USB-Kabel an, entsperre es und bestätige **Diesem Computer vertrauen**. Wähle oben in Xcode das iPhone als Ziel und drücke **⌘R**.
5. Nur beim ersten Mal, auf dem iPhone:
   - Schalte unter **Einstellungen › Datenschutz & Sicherheit › Entwicklermodus** den Entwicklermodus ein. Das iPhone startet danach neu.
   - Öffne **Einstellungen › Allgemein › VPN und Geräteverwaltung**, wähle unter „Entwickler-App“ deinen Apple Account und tippe auf **Vertrauen**.

   Drücke danach in Xcode noch einmal **⌘R**.
6. Sobald das Menü auf dem iPhone erscheint, beende den Lauf in Xcode mit **⌘.**, zieh das Kabel ab und starte **DRIFT Neu** vom Home-Bildschirm. Den Anschluss brauchst du für die RC-N1.
7. Die App läuft im Querformat. Für das Duell erlaubst du beim ersten Mal **Lokales Netzwerk**.

Mit dem kostenlosen Personal Team läuft die Installation nach sieben Tagen ab. Schließe das iPhone dann wieder an und drücke in Xcode erneut **⌘R**.

## Quellen und Lizenzen

Die Karten beruhen auf offenen Daten. Die vollständigen Namensnennungen mit Links und Pflichtvermerken stehen in [LIZENZEN.md](LIZENZEN.md).

| Inhalt | Quellen | Lizenz |
|---|---|---|
| Berlin-Mitte | Geoportal Berlin (Luftbild TrueDOP 2025, Gebäude LoD2, Höhen DOM1, bDOM und DGM1, Baumbestand); Straßen, Wasser und Gleise aus OpenStreetMap | dl-de/zero-2-0, ODbL 1.0 |
| Teufelsberg | Geoportal Berlin (DGM1, DOM1, bDOM, TrueDOP, LoD2, ALKIS, Forstbetriebskarte); Wege aus OpenStreetMap; Panoramen und Rinden von Poly Haven | dl-de/zero-2-0, ODbL 1.0, CC0 |
| Cinque Torri | MASE Geoportale Nazionale (LiDAR); Regione del Veneto (Gelände, Gebäude, Kronenhöhen); INGV TINITALY 1.1; Copernicus Sentinel-2 und Copernicus DEM; ESA WorldCover; OpenStreetMap; Scan „Cinque Torri (Five Towers)“ von Amerigo Corradetti (Sketchfab); Texturen von Poly Haven | CC BY 4.0, IODL 2.0, Copernicus-Lizenzen, ODbL 1.0, CC0 |
| Duisburg-Nord | Geobasis NRW (DGM1, DOM1, DOP10, LoD2, 3D-Messdaten); OpenStreetMap; Texturen von Poly Haven | dl-de/zero-2-0, ODbL 1.0, CC0 |
| Paria Canyon | U.S. Geological Survey 3DEP (Höhen); USDA NAIP (Luftbild); OpenStreetMap; Poly Haven | gemeinfrei, ODbL 1.0, CC0 |
| Parcours und Wald | frei entworfen; Texturen und Himmel von Poly Haven | CC0 |
| Fassaden, Wahrzeichen, Drohnen, Menschen, Möbel | eigenes Werk des Projekts, teils auf Grundlage von CC0-Texturen von Poly Haven | – |
| Bibliotheken und Schriften | Three.js, mapbox/martini; Inter, Barlow Condensed, IBM Plex Mono | MIT, ISC, SIL OFL 1.1 (Lizenztexte in [web/licenses](web/licenses/)) |

**OpenStreetMap:** Kartendaten © OpenStreetMap-Mitwirkende ([openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)), im Spiel als „© OpenStreetMap contributors · ODbL“. Die daraus abgeleiteten Datenbanken in diesem Repo stehen unter der [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/); welche Dateien das sind, steht in [LIZENZEN.md](LIZENZEN.md).

**Teufelsberg:** Die Texturen der Station beruhen auf CC0-Panoramen von Poly Haven. Die darauf abgebildeten Graffiti und Wandbilder sind Werke der Künstlerinnen und Künstler am Teufelsberg. In diesem Repo sind sie durch schlichte Flächen ersetzt.

Die genauen Angaben zu jeder Karte stehen in den Quellenblättern. Sie stammen aus der Entwicklung; Verweise auf Unterlagen, die nicht mitgeliefert werden, sind mit „(nicht im Repo)“ gekennzeichnet.

- Berlin: [Karte](docs/QUELLEN-karte.md), [Zusammenbau](docs/QUELLEN-zusammenbau.md), [Fassaden](docs/QUELLEN-fassaden.md), [Bäume und Himmel](docs/QUELLEN-baeume-himmel.md), [Spielgrafik](docs/QUELLEN-spielgrafik.md)
- Weitere Karten: [Teufelsberg](docs/QUELLEN-teufelsberg.md), [Cinque Torri](docs/QUELLEN-cinque.md), [Duisburg-Nord](docs/QUELLEN-duisburg.md), [Paria Canyon](docs/QUELLEN-paria.md), [Parcours](docs/QUELLEN-parcours.md)

Das Eingabeformat der RC-N1 orientiert sich an den Projekten [DJI_RC-N1_SIMULATOR_FLY_DCL](https://github.com/IvanYaky/DJI_RC-N1_SIMULATOR_FLY_DCL) und, für die Tasten, [DjiMini2RCasJoystick](https://github.com/usatenko/DjiMini2RCasJoystick). Übernommen sind nur Protokollangaben, kein Code. DJI, RC-N1, Mini 3 und DJI FPV sind Marken von DJI. Dieses Projekt hat keine Verbindung zu DJI.

**Eigene Inhalte:** Code, eigene Modelle und Texturen von DRIFT FPV stehen unter keiner offenen Lizenz; alle Rechte bleiben vorbehalten. Wer etwas daraus weitergeben will, fragt bitte vorher. Daten Dritter stehen unter ihren eigenen Lizenzen (siehe oben und [LIZENZEN.md](LIZENZEN.md)).

## Stand und Grenzen

- **Paria Canyon ist eine Probe:**
  - Die Karte hat nur Gelände, Luftbild und Felsbild, also kein Wasser, keine Pflanzen und kein Umland. Die Felswände wirken im Slot teils streifig.
  - Der Slot ist zum Fliegen bis auf das 2,5-Fache verbreitert.
  - Es gibt dort noch keine Ideallinie und kein Duell, obwohl die Duell-Lobby das Gebiet anbietet.
  - Auf dem iPhone ist die Karte noch nicht vermessen.
- **RC-N1 am Mac:** Bisher nur mit einer nachgestellten Fernsteuerung geprüft, noch nicht mit einer echten.
- **Gamepad am Mac:** Bisher nur mit einem nachgestellten Controller im Browser geprüft, noch nicht mit einem echten.
- **RC-N1 an iPhones mit Lightning-Anschluss:** noch nicht erprobt.
- **Abzug an der RC-N1:** Welche Taste welches Signal liefert, steht erst nach einem Gerätetest fest. Bis dahin schießt die Drohne notfalls von selbst.
- **Gamepads:** PS4- und Xbox-Controller (am iPhone auch MFi) sind noch nicht erprobt; R1 als Abzug ist bisher nur mit einem nachgestellten Signal geprüft.
- **Duell:** Zwischen zwei iPhones schon gespielt. Der Übungsgegner weicht nicht aus und landet nicht.
- **Leistung:** Bildrate und Ladezeiten sind noch nicht für jede Karte auf dem iPhone gemessen.
- **Nachempfunden statt gemessen:**
  - Fassaden zeigen den Bautyp, nicht das einzelne Haus.
  - Stadtmöbel wie Ampeln, Papierkörbe und Poller sind nach Regeln gesetzt, nicht gemessen.
  - Genaueres steht jeweils unter „Nicht echt“ in den Quellenblättern.
