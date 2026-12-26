#!/bin/sh
# Doppelklick: startet das Spiel am Mac in Chrome, mit der DJI RC-N1 per USB. Zum Beenden dieses Fenster schließen.
cd "$(dirname "$0")" || exit 1
for s in start.py tools/mac/start.py; do [ -f "$s" ] && exec /usr/bin/python3 "$s" "$@"; done
echo "start.py fehlt neben dieser Datei."; exit 1
