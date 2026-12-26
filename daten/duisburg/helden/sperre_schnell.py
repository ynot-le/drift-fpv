# Hauptsitzung 24.12. 02:35: jetzt fair über ~/drift/sperre.sh (Warteschlange, wer zuerst wartet, kommt zuerst dran), damit kein Lauf verhungert.
# Aufruf unverändert: python -I sperre_schnell.py <befehl …>
import os, sys
os.execv('/bin/zsh', ['/bin/zsh', os.path.expanduser('~/drift/sperre.sh'), *sys.argv[1:]])
