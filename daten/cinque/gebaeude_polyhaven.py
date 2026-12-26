# Laedt Materialbilder von Poly Haven (CC0, ohne Konto) fuer Huetten, Liftstationen und Rinde der Alpenbaeume (Karte 0 "Cinque Torri").
# Je Name: Farbe (diff), Normale (nor_gl, OpenGL), Rauheit (rough), Verdeckung (ao) in 1k (Rinde 1k), Dateiliste ueber https://api.polyhaven.com/files/<name>.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I daten/cinque/gebaeude_polyhaven.py ~/drift/roh/cinque/gebaeude/polyhaven
import json, os, sys, time, urllib.request
ZIEL = sys.argv[1]; UA = {'User-Agent': 'drift-recherche/1.0'}
NAMEN = ['rustic_stone_wall_02', 'castle_wall_varriation', 'old_stone_wall', 'planks_brown_10', 'old_planks_02', 'raw_plank_wall', 'medieval_wood',
         'plastered_wall_02', 'painted_plaster_wall', 'box_profile_metal_sheet', 'corrugated_iron', 'concrete_wall_004', 'rusty_metal_02',
         'pine_bark', 'knotted_pine_bark', 'bark_brown_01', 'bark_brown_02', 'bark_willow_02']
KARTEN = ['Diffuse', 'nor_gl', 'Rough', 'AO']


def holen(url):
    for v in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
        except Exception as f: print(' Fehler', f, url, flush=True); time.sleep(3 + 5 * v)
    return None


liste = {}
for n in NAMEN:
    d = os.path.join(ZIEL, n); os.makedirs(d, exist_ok=True)
    f = json.loads(holen('https://api.polyhaven.com/files/' + n) or b'{}')
    for k in KARTEN:
        e = f.get(k, {}).get('1k', {}).get('jpg') or f.get(k, {}).get('1k', {}).get('png')
        if not e: print(n, 'ohne', k); continue
        ziel = os.path.join(d, os.path.basename(e['url']))
        if not os.path.exists(ziel):
            b = holen(e['url'])
            if b: open(ziel, 'wb').write(b)
        liste.setdefault(n, {})[k] = os.path.basename(e['url'])
    print(n, liste.get(n), flush=True)
json.dump({'quelle': 'Poly Haven (https://polyhaven.com), CC0 1.0, abgerufen 24.12.2026', 'dateien': liste}, open(os.path.join(ZIEL, 'liste.json'), 'w'), indent=1)
