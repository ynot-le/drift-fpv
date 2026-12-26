#!/bin/zsh
# Rohdaten -> Kartendateien, auf dem Mac mini, gut 10 Minuten ohne das Laden. Arbeitsordner ~/drift-berlin, zum Probieren DRIFT_BERLIN=<ordner>.
# Darin liegen: roh/ (laden.py, 05_hoehen.py), tools/ (daten/*.py und tools/astc.swift), berlin.json (ios-original/Kartendaten),
# fassaden.json (assets/fassaden), baeume.json (assets/baeume) und plan.json (nur Laternen und Bänke nötig, sie bleiben stehen).
# Ergebnis: out/karte/{gebaeude.glb,kollision.json,landmarken.json} -> assets/gebaeude, out/karte/boden/* und out/karte/gelaende.* -> assets/boden,
# out/karte/gleise.json und plan.json -> assets/objekte. Danach im Projekt "npm run astc" (packt maske.jpg) und "npm run build:iphone".
set -e; cd ${DRIFT_BERLIN:-~/drift-berlin}; P=~/drift-berlin/.venv/bin/python
$P tools/05_hoehen.py                                   # DOM1 und bDOM laden, mit dem DGM1 auf 1 m rastern
mkdir -p lod2 out/karte; (cd lod2; for z in ../roh/LoD2*.zip; do unzip -n -q $z; done)
$P tools/10_lesen.py; $P tools/20_lagekontrolle.py      # LoD2 einlesen, Lage gegen berlin.json messen
$P tools/35_gleise.py out/karte/gleise.json             # vor den Häusern: 40 öffnet Hallen und Bahnsteigdächer an den Gleisen
$P tools/15_oberflaeche.py                              # falsche Höhen, fehlende Häuser und Dachaufbauten aus der Höhenmessung
$P tools/40_gebaeude.py                                 # Häuser, Viadukt, Kollision; schreibt auch info.pkl für den Sonnenstand
$P tools/31_sonne.py; $P tools/32_boden.py              # Sonnenstand aus den Schatten, dann die kleinen JPG und boden.json
$P tools/33_boden_fein.py                               # feine Böden in voller Schärfe
$P tools/36_wasser.py                                   # Spree mit Kaimauern und Brücken, U-Bahn-Treppen: gelaende.glb und gelaende.json
$P tools/34_autos.py baeume.json plan.json              # Autos auf den Straßen, braucht Häuser und Baumkronen
$P tools/37_flecken.py plan.json                        # Belagskarte maske.jpg, Flecken entfernen, Standorte der Passanten, Böden packen
$P tools/38_leben.py plan.json                          # Blickrichtung, Gehstrecke und Schatten der Passanten, Fahrspuren
$P tools/39_moebel.py plan.json                         # Ampeln, Körbe, Räder, Poller, Schirme nach Regeln (nicht gemessen)
# Nur zum Ansehen (Blender, mehrere Minuten): /Applications/Blender.app/Contents/MacOS/Blender -b -P tools/50_kontrollbild.py
