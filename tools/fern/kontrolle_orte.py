# Kontrolle Fernsicht (Hilfsskript, Mac mini: cd ~/drift/teufelsberg/fern && ~/drift/venv/bin/python -I <datei>). Liest nur, schreibt höchstens nach roh/commons.
import json, math, time, urllib.request, urllib.parse
from pyproj import Transformer
T = Transformer.from_crs('EPSG:4326', 'EPSG:25833', always_xy=True)
E0, N0 = 380600.0, 5817750.0; TX, TZ = 380561.3 - E0, N0 - 5817885.5
pe, pn = T.transform(13.240499, 52.498039); print('PolyHaven-Punkt E/N', round(pe, 1), round(pn, 1), 'x/z', round(pe - E0, 1), round(N0 - pn, 1))
def az(e, n, ve, vn): return (math.degrees(math.atan2(e - ve, n - vn)) + 360) % 360, math.hypot(e - ve, n - vn)
fragen = ['Glockenturm, Olympiapark Berlin', 'Scholzplatz, Berlin', 'Steglitzer Kreisel', 'Heizkraftwerk Reuter West', 'Kraftwerk Reuter, Berlin', 'Heizkraftwerk Charlottenburg', 'Teltower Damm Berlin', 'Rathaus Schöneberg']
for q in fragen:
    u = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode(dict(q=q, format='json', limit=1))
    r = urllib.request.Request(u, headers={'User-Agent': 'drift-recherche/1.0'})
    try: d = json.load(urllib.request.urlopen(r, timeout=20))
    except Exception as ex: d = []; print(q, 'Fehler', ex)
    if d:
        e, n = T.transform(float(d[0]['lon']), float(d[0]['lat']))
        a1, r1 = az(e, n, pe, pn); a2, r2 = az(e, n, TX + E0, N0 - TZ)
        print(f'{q[:34]:34s} {d[0]["display_name"][:50]:50s} E {e:.0f} N {n:.0f}  az(PH) {a1:6.1f} r {r1:6.0f}  az(Turm) {a2:6.1f}')
    else: print(q, 'nichts')
    time.sleep(1.2)
for name, e, n in (('Fernsehturm', 392081.1, 5820156.2), ('Funkturm', 383143.5, 5818601.4), ('Olympiastadion', 380538, 5819708), ('Grunewaldturm', 377533.2, 5815755.2)):
    a1, r1 = az(e, n, pe, pn); print(f'{name:34s} az(PH) {a1:6.1f} r {r1:6.0f}')
