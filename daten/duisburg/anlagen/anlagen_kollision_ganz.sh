#!/bin/zsh
# Baustein Anlagen: Aufprall in zwei Teilen – Kern des Hüttenwerks (Hochöfen, Winderhitzer, Gießhallen, Bunker) mit 0,5-m-Zellen,
# außen mit 0,75-m-Zellen – und zusammenfügen. Aufruf: anlagen_kollision_ganz.sh <lod-ordner> <ziel-ordner>
set -eu
lod=$1; ziel=$2; wz=${0:A:h}
py=~/drift/venv/bin/python
tmp=$ziel/.kollision_teile; mkdir -p $tmp/innen $tmp/aussen
KERN=${KERN:-60,-90,230}
TEIL=innen KERN=$KERN TOL=0.15 DYM=0.15 DYS=0.3 RAND=0.04 $py -I $wz/anlagen_kollision.py $lod $tmp/innen 0.5 | tail -2
TEIL=aussen KERN=$KERN TOL=0.2 DYM=0.2 DYS=0.3 RAND=0.0 $py -I $wz/anlagen_kollision.py $lod $tmp/aussen 0.75 | tail -2
$py -I -c "
import json, sys
t = sys.argv[1]
for n in ('kollision.json', 'landbar.json'):
    a = json.load(open(t + '/innen/' + n)) + json.load(open(t + '/aussen/' + n))
    json.dump(a, open(sys.argv[2] + '/' + n, 'w'), separators=(',', ':'), ensure_ascii=False)
    print(n, len(a))
" $tmp $ziel
rm -rf $tmp
