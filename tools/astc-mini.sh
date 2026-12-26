#!/bin/sh
# Wie "npm run astc", aber auf dem Mac mini (ImageIO kann die Blockgröße erst ab macOS 26 wählen).
# MINI_SH führt ein Skript von stdin auf dem mini aus, PUT_SH kopiert eine Datei dorthin. Aufruf: tools/astc-mini.sh [assets-ordner]
set -eu
hier="$(cd "$(dirname "$0")" && pwd)"; wurzel="$(cd "${1:-$hier/../assets}" && pwd)"
liste="$(node "$hier/astc.cjs" "$wurzel" --liste)"
[ -n "$liste" ] || { echo "Alles gepackt."; exit 0; }
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cp "$hier/astc.cjs" "$hier/astc.swift" "$tmp/"
for f in $liste; do mkdir -p "$tmp/a/$(dirname "$f")"; cp "$wurzel/$f" "$tmp/a/$f"; done
tar cf "$tmp/hin.tar" -C "$tmp" a astc.cjs astc.swift
"$PUT_SH" "$tmp/hin.tar" drift-berlin/spiel/hin.tar >/dev/null
echo 'export PATH=/opt/homebrew/bin:$PATH; cd ~/drift-berlin/spiel && rm -rf pack && mkdir pack && cd pack && tar xf ../hin.tar && node astc.cjs a >&2 && cd a && tar cf - $(find . -name "*.bin")' | "$MINI_SH" > "$tmp/her.tar"
tar xf "$tmp/her.tar" -C "$wurzel"
echo "Gepackt: $(echo "$liste" | wc -l | tr -d ' ') Bilder"
