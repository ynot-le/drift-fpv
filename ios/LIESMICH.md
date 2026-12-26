# DRIFT Neu auf dem iPhone

**DRIFT Neu** ist die iPhone-App des Spiels. Sie enthält alle Karten, Texturen, Flugmodelle und die Flugschule und läuft nach der Installation lokal, ohne Server und ohne Netz. Geflogen wird mit der Fernsteuerung DJI RC-N1 oder mit einem Gamepad. Ohne gültiges Signal kannst du die Menüs und die Diagnose öffnen.

## Was du brauchst

- einen Mac mit Xcode und Node.js (für `npm`)
- ein iPhone mit iOS 17 oder neuer; die App läuft nur auf dem iPhone und nur im Querformat
- einen Apple Account für das Signieren in Xcode; ein kostenloses Personal Team genügt
- zum Fliegen die RC-N1 mit ihrem Handykabel oder ein Gamepad (PS5, PS4, Xbox oder MFi)

## Installieren

1. Im Projektordner `npm install` und danach `npm run build:iphone` ausführen. Das legt den Ordner **site** neben **ios** an. Xcode kopiert ihn bei jedem Build in die App (`site-kopieren.sh`). Fehlt `site/index.html`, bricht der Build mit einem Hinweis ab. Nach Änderungen am Spiel `npm run build:iphone` erneut ausführen.
2. Öffne **ios/DriftFPV.xcodeproj**. Lass die Ordner **ios** und **site** nebeneinander liegen.
3. Öffne in Xcode das blaue Projekt und unter **Targets → DriftFPV → Signing & Capabilities** das Menü **Team**. Wähle dein eigenes Team. Falls nötig, melde dich unter **Xcode → Settings → Accounts** mit deinem Apple Account an. **Automatically manage signing** bleibt aktiv.
4. Ersetze im selben Bereich den **Bundle Identifier** `com.example.driftfpv` durch eine eigene, eindeutige ID, zum Beispiel `de.deinname.driftfpv`. Die vorgegebene ID ist nur ein Platzhalter.
5. Schließe das entsperrte iPhone per USB-Datenkabel am Mac an. Bestätige bei Bedarf **Diesem Computer vertrauen**. Wähle oben in Xcode das iPhone als Zielgerät und drücke **⌘R**. Falls Xcode dazu auffordert, aktiviere unter **Einstellungen → Datenschutz & Sicherheit → Entwicklermodus** den Entwicklermodus und folge den Hinweisen auf dem iPhone. Meldet das iPhone beim ersten Start einen „nicht vertrauenswürdigen Entwickler“: **Einstellungen → Allgemein → VPN und Geräteverwaltung →** dein Apple Account **→ Vertrauen**, danach in Xcode noch einmal **⌘R**.
6. Sobald das Menü auf dem iPhone erscheint, beende den Lauf in Xcode mit **⌘.**, zieh das Kabel ab und starte **DRIFT Neu** vom Home-Bildschirm. Der Anschluss des iPhones wird für die RC-N1 gebraucht.

Mit einem kostenlosen Personal Team kann nach sieben Tagen eine erneute Installation nötig sein. Ob deine Xcode-Version dein iPhone unterstützt, zeigt die Geräteauswahl in Xcode. [Apple-Kompatibilität](https://developer.apple.com/xcode/system-requirements/) · [Gerät vorbereiten](https://developer.apple.com/documentation/xcode/running-your-app-in-simulator-or-on-a-device) · [Personal Team](https://developer.apple.com/support/compare-memberships/)

In der App liefert `SiteSchemeHandler.swift` die Dateien unter `drift://app/` aus, ohne Server und ohne Netz. Schema und Host nicht ändern, sonst sind die gespeicherten Bestzeiten weg. Das App-Symbol liegt in `Assets.xcassets` (hell, dunkel, einfärbbar). Neu rendern: im Projektordner `node tools/logo/bauen.cjs`, die Szene steht in `tools/logo/szene.js`.

## RC-N1 verbinden

Lass die Drohne ausgeschaltet und schließe DJI Fly. Setze das iPhone in die Halterung, verbinde es mit dem passenden Handykabel oben an der RC-N1 (USB-C oder Lightning; Lightning ist noch nicht erprobt) und schalte die Fernsteuerung ein. Öffne **Steuerung** in DRIFT. Warte etwa sieben Sekunden.

- **DJI RC-N1** und eine Frequenz in Hz bedeuten, dass gültige Daten eintreffen. Prüfe, ob beide Sticks getrennt reagieren. Die vier Werte stehen für links horizontal, links vertikal, rechts horizontal und rechts vertikal. Die Mitte liegt bei etwa 1024. Prüfe das Kamerarad getrennt.
- **Kein RC-Signal** bedeutet, dass der Flug gesperrt bleibt. Unter **Steuerung** siehst du, ob iOS Zubehör meldet, ob sich ein Kanal öffnen lässt und ob Stickdaten ankommen. Verbinde das Kabel einmal neu. Wenn sich der Status nicht ändert, hilft der genaue Text dieser Anzeige bei der Fehlersuche.
- Bei Signalverlust pausiert das Spiel. Sobald wieder Daten eintreffen, kannst du den Flug bewusst fortsetzen.
- **Abzug im Duell:** Die hinteren Tasten und der Auslöser schießen, sobald eine davon einmal gedrückt wurde. Vorher wird automatisch geschossen, ebenso nach jedem neuen Verbinden (Kabel, Kontrollzentrum, App im Hintergrund, Signal unterbrochen) und solange die Fernsteuerung keine Tasten meldet. Mit **Setup › Autofeuer** schießt die Drohne zusätzlich von selbst. Bei „Paket 01/38“ werden die Tasten zehnmal je Sekunde gelesen (kurz halten statt antippen), dort schießt vermutlich auch die Rückkehrtaste. Die Statuszeile unter **Steuerung** zeigt die Paketart („Paket 05/26“, „Paket 01/38“, bei beiden Wegen „Paket 01/38 + 05/26“), die Rohbytes der Tasten („Roh …“, „27/58 …“ oder „27 ohne Antwort“) und beim Drücken „Taste 0x…“. Schießt eine Taste nicht, drück sie in allen drei Stellungen des Modusschalters (C, N, S) und fotografiere die Zeile dabei ab. Das hilft bei der Fehlersuche.

Der iPhone-Zugang hängt von den durch iOS und DJI freigegebenen [Zubehörprotokollen](https://developer.apple.com/documentation/externalaccessory/) ab. Die App prüft drei DJI-Kanäle und liest nur Stick- und Tastendaten. Sie sendet keine Flugbefehle. Die Direktverbindung am oberen Anschluss ist experimentell.

## Gamepad

Statt der RC-N1 geht ein PS5-Controller (DualSense) oder ein PS4-, Xbox- oder MFi-Gamepad. Koppeln in den iOS-Einstellungen unter **Bluetooth**. Solange ein Gamepad verbunden ist, hat es Vorrang vor der RC-N1. Das Kamerarad liegt auf R2 oder Steuerkreuz hoch (Blick hoch) und L2 oder Steuerkreuz runter (Blick runter). R1 ist der Abzug im Duell. Welche Achse auf welchem Stick liegt, stellst du im Spiel unter **Setup › Stick-Belegung** ein.

## Duell

Für das Duell sucht DRIFT Neu ein zweites iPhone in der Nähe und verbindet sich direkt damit, ohne Internet. Hat iOS den Zugriff auf das lokale Netz abgelehnt: **Einstellungen › Datenschutz & Sicherheit › Lokales Netzwerk › DRIFT Neu** einschalten. Beide iPhones brauchen denselben Stand des Spiels, sonst meldet die Lobby „Anderer Spielstand“.

## Erste Runde

Wähle **Parcours → Training · 65 % → 5″ Freestyle · Acro**. In der Voreinstellung (Mode 2) kippt der rechte Stick die Drohne nach vorn und zur Seite. Mit links regelst du Schub und Drehung. Beim Loslassen bleibt die Neigung im Acro-Modus erhalten. Mit dem Kamerarad veränderst du den Blickwinkel. Für die Grundlagen kannst du in der Flugschule die sieben Übungen erst ansehen und dann nachfliegen.

Die 23 Tore schließen Start und Ziel ein. Folge der leuchtenden Markierung. Bei einem verpassten Tor führt der Pfeil zur Anflugseite zurück. Im Training kannst du die gesamte Strecke oder einen von fünf späteren Abschnitten wählen. Nach einem Crash kannst du nach dem letzten geschafften Tor wieder einsetzen.

Im **Zeitflug · 100 %** startet die Uhr im Starttor und stoppt im Ziel. Nur ein vollständiger Durchgang ohne Rücksprung, Wiedereinstieg oder Moduswechsel zählt für die persönliche Bestzeit des jeweiligen Flugmodus. Die Bestzeiten werden auf dem Gerät gespeichert.

## Quellen

Kartendaten © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), abgeleitete Datenbanken unter [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) im Ordner Kartendaten. Berlin: Luftbild, Gebäude und Bäume aus dem [Geoportal Berlin](https://gdi.berlin.de) unter Datenlizenz Deutschland Zero 2.0, Häuserhöhen und Grundrisse amtlich, Fassaden nach Bautyp nachempfunden. Die vier optionalen Berliner Hochhäuser beruhen auf Planungen. Teufelsberg: Gelände, Luftbild, Gebäude und Bäume aus dem [Geoportal Berlin](https://gdi.berlin.de) unter Datenlizenz Deutschland Zero 2.0, Wege aus OpenStreetMap (ODbL), Radome und Turm nach Messung nachgebaut und nach CC0-Panoramen von [Poly Haven](https://polyhaven.com/license) texturiert; die Graffiti und Wandbilder der echten Station sind in diesem Repo durch schlichte Flächen ersetzt. Der Parcours und der Wald sind frei entworfen. Texturen von [Poly Haven](https://polyhaven.com/license) unter CC0. Das Geländenetz nutzt angepassten Code von [mapbox/martini](https://github.com/mapbox/martini) (ISC, Lizenztext im Kopf von `src/rtin.js`). Die Quellen aller Karten, auch Cinque Torri, Duisburg-Nord und Paria Canyon, stehen in `docs/QUELLEN-*.md`. Lizenztexte für Three.js, Inter, Barlow Condensed, IBM Plex Mono und mapbox/martini stehen in `web/licenses`, nach dem Bau in `site/licenses`. Das Eingabeformat orientiert sich am [RC-N1-Referenzprojekt](https://github.com/IvanYaky/DJI_RC-N1_SIMULATOR_FLY_DCL). Alle Lizenzen und Namensnennungen stehen in `LIZENZEN.md` im Projektordner.
