#!/bin/sh
# lauf.sh <arbeitsordner> <node_modules> : baut die Probeseite und prüft den Schema-Handler in WebKit (macOS).
set -eu
hier="$(cd "$(dirname "$0")" && pwd)"; wurzel="$hier/../.."; arbeit="$1"; module="$2"
rm -rf "$arbeit/probe"; mkdir -p "$arbeit/probe"
cp -R "$wurzel/ios-original/Site" "$arbeit/probe/site"
python3 "$hier/testdaten.py" "$arbeit/probe/site"
NODE_PATH="$module" "$module/.bin/esbuild" "$hier/seite.js" --bundle --format=esm --log-level=warning --outfile="$arbeit/probe/site/seite.js"
cp "$hier/pruefe.swift" "$arbeit/main.swift"
swiftc -O -swift-version 5 "$arbeit/main.swift" "$wurzel/ios/SiteSchemeHandler.swift" -o "$arbeit/pruefe"
"$arbeit/pruefe" "$arbeit/probe/site" schema.html
