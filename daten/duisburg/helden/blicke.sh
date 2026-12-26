#!/bin/zsh
# Heldenbauten: Vorher/Nachher-Pilotenblicke und Prüfung in einem Zug (eine Sperre). Aufruf über sperre_schnell.py im Klon ~/drift/wt/duisburg-helden.
# blicke.sh <name> [nur-blicke] [tests] [vorher: 1] [nahblicke: 1] [zusatz-url, z. B. '&kern=frei' für Variante (b)]
export PATH=$HOME/opt/node/bin:/opt/homebrew/bin:$PATH
cd ~/drift/wt/duisburg-helden || exit 1
N=${1:-lauf}; B=${2:-01_hochofen5_nah,02_hochofen5_fern,03_zwischen_winderhitzern,05_kamine,06_gasometer,11_gichtbuehne_blick,14_hochofen2,17_krokodil_kran,20_ueberflug_hochoefen,23_start_gichtbuehne,24_start_gasometer}
A=$HOME/drift/roh/duisburg/helden/bilder
mkdir -p $A/$N/nach $A/$N/vor
node test/duisburg_ansichten.cjs --aus=$A/$N/nach --nur=$B ${6:+--url=$6} > $A/$N/nach.log 2>&1
[ -n "$3" ] && node test/duisburg_helden.cjs --nur=$3 ${5:+--blicke=$A/$N/nah} ${6:+--url=$6} > $A/$N/pruef.log 2>&1
[ -n "$4" ] && node test/duisburg_ansichten.cjs --aus=$A/$N/vor --nur=$B --url='&ohne=helden' > $A/$N/vor.log 2>&1
echo fertig > $A/$N/FERTIG
