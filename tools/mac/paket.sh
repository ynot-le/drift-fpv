#!/bin/sh
# Packt das Spiel zum Mitnehmen für einen anderen Mac: "DRIFT am Mac.zip" im Projektordner. Vorher npm run build:mac
set -eu
cd "$(dirname "$0")/../.."
[ -f site-mac/index.html ] || { echo "Erst das Spiel bauen: npm run build:mac"; exit 1; }
tmp=$(mktemp -d); ziel="$tmp/DRIFT am Mac"; mkdir "$ziel"
cp "DRIFT am Mac starten.command" tools/mac/start.py "$ziel/"
cp -Rc site-mac "$ziel/spiel" 2>/dev/null || cp -R site-mac "$ziel/spiel"
rm -f "DRIFT am Mac.zip"; (cd "$tmp" && /usr/bin/zip -qr1 spiel.zip "DRIFT am Mac" -x '*.DS_Store'); mv "$tmp/spiel.zip" "DRIFT am Mac.zip"
rm -r "$ziel"; rmdir "$tmp"; echo "DRIFT am Mac.zip: $(du -h "DRIFT am Mac.zip" | cut -f1 | tr -d ' ')"
