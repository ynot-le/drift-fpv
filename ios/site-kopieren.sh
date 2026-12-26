#!/bin/sh
# Xcode-Buildphase: kopiert das fertige Spiel (../site) als Ordner Site in die App.
# Anderer Ordner: Build-Einstellung DRIFT_SITE setzen (xcodebuild … DRIFT_SITE=/pfad).
set -eu
quelle="${DRIFT_SITE:-$SRCROOT/../site}"
ziel="$TARGET_BUILD_DIR/$UNLOCALIZED_RESOURCES_FOLDER_PATH/Site"
if [ ! -f "$quelle/index.html" ]; then
  echo "error: $quelle/index.html fehlt. Erst das Spiel bauen, dann die App."
  exit 1
fi
mkdir -p "$ziel"
/usr/bin/rsync -rLt --delete --delete-excluded --exclude '.*' "$quelle/" "$ziel/"
echo "Site: $(du -sh "$ziel" | cut -f1) aus $quelle"
