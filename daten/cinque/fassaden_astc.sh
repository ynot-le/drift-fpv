#!/bin/zsh
# Packt die Fassadenbilder von Cinque Torri (assets/cinque/fassaden/*.jpg) wie tools/astc.cjs: ASTC mit allen Stufen, Farbe 4x4, Normale und ORM 8x8,
# am Ende die SHA-1 des JPG (daran erkennt der Bau Veraltetes). tools/astc.cjs kennt den Ordner noch nicht; Aufruf auf dem Mac mini im Arbeitsbaum:
#   zsh daten/cinque/fassaden_astc.sh
set -e
cd "$(dirname "$0")/../.."
bau=$(mktemp -d)
swiftc -O tools/astc.swift -o "$bau/astc" 2>/dev/null
for jpg in assets/cinque/fassaden/*.jpg; do
  bin="${jpg%.jpg}.bin"
  case "$jpg" in *_farbe.jpg) block=4 ;; *) block=8 ;; esac
  "$bau/astc" $block "$jpg" "$bin"
  shasum -a 1 "$jpg" | cut -d' ' -f1 | xxd -r -p >> "$bin"
done
rm -rf "$bau"
ls -la assets/cinque/fassaden/*.bin | awk '{s+=$5} END {print NR " Dateien, " s " Bytes"}'
