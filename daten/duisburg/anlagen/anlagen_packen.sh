#!/bin/zsh
# Baustein Anlagen: Atlanten als ASTC 8×8 packen (Format wie Berlin/F4: tools/astc.swift, SHA-1 des JPG am Ende). Läuft auf dem Mac mini.
# Aufruf: anlagen_packen.sh <ordner mit atlas*_farbe.jpg> <werkzeug-ordner>
set -eu
ordner=$1; wz=$2
mkdir -p $wz
[ -x $wz/astc ] || swiftc -O ~/drift/wt/duisburg/tools/astc.swift -o $wz/astc
for f in $ordner/*_farbe.jpg; do
  b=${f%.jpg}.bin
  $wz/astc 8 $f $b > /dev/null
  shasum -a 1 $f | cut -c1-40 | xxd -r -p >> $b
  echo "$(basename $b) $(stat -f %z $b)"
done
