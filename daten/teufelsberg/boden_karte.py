# karte.json (Kartenbeschreibung der Daten, VERTRAG-teufelsberg.md) und Sonnenstand in boden.json.
# Sonne (gemessen am 22.12., boden_sonne.py, boden_sonne_bau.py, boden_sonne_spitze.py; Spiel-Azimut = Gitter-Azimut):
#   Gebaeudeschatten entlang der Sonnenbahn vom 11.08.2025: beide Ausschnitte 09:32 UTC -> Azimut 144,0, Hoehe 47,7
#   freie Anpassung an die Gebaeudeschatten: Azimut 145,0 bis 145,2, Hoehe 45,2 bis 46,8 (flaches Maximum 44 bis 50 Grad)
#   Schattenspitze des Radomturms (Scheitel 57,6 m ueber dem Plateau): 58,2 bis 59,2 m -> Hoehe 47,5 bis 47,8, Achse 144,5
#   gewaehlt: Azimut 144,5, Hoehe 47,5 (Unsicherheit etwa +-1 Grad Azimut, +-1,5 Grad Hoehe)
# Aufruf auf dem mini in ~/drift/teufelsberg/boden: ~/drift/venv/bin/python skripte/boden_karte.py
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import H0, KARTE, FEIN, RASTER
SONNE = dict(azimut=144.5, hoehe=47.5)
SCHEITEL_Y = 172.6 - H0                     # Radomturm, hoechster Punkt der Karte
karte = dict(
    name='teufelsberg', bezug_nhn=H0, rechteck=KARTE, fein=FEIN, raster=RASTER, sonne=SONNE,
    decke=round(SCHEITEL_Y + 150, 1),
    quellen=[
        'Geoportal Berlin: DGM1 Laser 11/12 2025 (Gelaende), dl-de/zero-2-0',
        'Geoportal Berlin: TrueDOP Sommer 2025, 20 cm, Bildflug 11./12.08.2025 (Luftbild), dl-de/zero-2-0',
        'Geoportal Berlin: ALKIS tatsaechliche Nutzung (Teufelssee, Wald, Siedlung), dl-de/zero-2-0',
        'Geoportal Berlin: DOM1 Laser 11/12 2025 (Kronen fuer die Belagskarte, Schatten fuer den Sonnenstand), dl-de/zero-2-0',
        'Geoportal Berlin: bDOM Bildflug Maerz 2026 (nur Wasserspiegel des Teufelssees), dl-de/zero-2-0',
        'OpenStreetMap-Mitwirkende (Wege und Belag), ODbL',
    ],
    stile=[],
    sonne_herkunft='Schatten im Luftbild 2025: Gebaeudeschatten der Station entlang der Sonnenbahn vom 11.08.2025 (09:32 UTC) und Schattenspitze des Radomturms',
)
os.makedirs('out', exist_ok=True)
json.dump(karte, open('out/karte.json', 'w'), indent=1, ensure_ascii=False)
B = json.load(open('out/boden.json')); B['sonne'] = SONNE
json.dump(B, open('out/boden.json', 'w'), indent=1)
print(json.dumps(karte, indent=1, ensure_ascii=False)); print(B)
