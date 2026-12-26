# Lädt Poly-Haven-Texturen (CC0) für den Parcours: je Name Farbe, Normalen (OpenGL) und Rauheit als JPG in der gewünschten Auflösung.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I tools/parcours/polyhaven.py <zielordner> <auflösung> <name> [<name> …]
# Quelle: https://api.polyhaven.com/files/<name> (ohne Konto), Dateien von dl.polyhaven.org. Lizenz CC0.
import json, os, sys, urllib.request

ziel, aufl, namen = sys.argv[1], sys.argv[2], sys.argv[3:]
KOPF = {'User-Agent': 'drift-build'}


def holen(url, pfad):
    if os.path.exists(pfad) and os.path.getsize(pfad) > 0:
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=60) as a, open(pfad + '.teil', 'wb') as f:
        f.write(a.read())
    os.replace(pfad + '.teil', pfad)


for name in namen:
    with urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/' + name, headers=KOPF), timeout=60) as a:
        dateien = json.load(a)
    os.makedirs(os.path.join(ziel, name), exist_ok=True)
    for art, kurz in [('Diffuse', 'diff'), ('nor_gl', 'nor_gl'), ('Rough', 'rough'), ('arm', 'arm'), ('Metal', 'metal'), ('AO', 'ao')]:
        e = dateien.get(art, {}).get(aufl, {}).get('jpg')
        if not e:
            continue
        holen(e['url'], os.path.join(ziel, name, f'{name}_{kurz}_{aufl}.jpg'))
    print(name, sorted(os.listdir(os.path.join(ziel, name))))
