# Schreibt felsen.json (Beschreibung der Türme für Spiel und Prüfungen) aus den Stufen, der Einpassung und den Kennzahlen der anderen Schritte.
# Aufruf: python -I felsen_json.py <arbeitsordner> <ziel felsen.json> <kollision.json> <landbar.json>
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import TUERME, E0S, N0S, H0S
A, ZIEL, KOLL, LAND = sys.argv[1:5]
d = np.load(f'{A}/stufe_nah.npz'); P, F, T = d['P'], d['F'], d['T']
glb = json.load(open(f'{A}/glb_stat.json'))
ein = json.load(open(f'{A}/einpassung.json'))
koll = json.load(open(KOLL)); land = json.load(open(LAND))
tuerme = []
for i, (k, name, E, N, H, *_r) in enumerate(TUERME):
    ecken = np.unique(F[T == i + 1])
    q = P[ecken]; j = int(np.argmax(q[:, 2]))
    spitze = [round(float(q[j, 0]), 2), round(float(q[j, 2]), 2), round(float(-q[j, 1]), 2)]     # Blender -> Spiel (x, y, z)
    tuerme.append({'schluessel': k, 'name': name, 'spitze': spitze, 'hoehe_m_ue_meer': round(spitze[1] + H0S, 1),
                   'dtm_gipfel': {'x': round(E - E0S, 1), 'z': round(N0S - N, 1), 'hoehe_m_ue_meer': H},
                   'dreiecke': {s: glb[s][f'felsen_{k}_{s}'] for s in ('nah', 'mittel', 'fern')},
                   'scheiben': sum(1 for e in koll if e[3] == name), 'landbar': sum(1 for e in land if e[2] == name)})
aus = {
    'tuerme': tuerme,
    'stufen': [220, 900],
    'netze': 'felsen.glb: felsen_<schluessel>_<nah|mittel|fern>, Spielkoordinaten (x = E − 732600, y = H − 2100, z = 5154900 − N), Lage int16 je Netz '
             '(Mitte und Skala am Knoten), EXT_meshopt_compression; Nähte zwischen den Türmen beim Vereinfachen festgehalten (jede Stufe je Turm ohne Risse); '
             'je Netz zwei Teile: Scan (Material fels) und Schürze am Fuß (Material fels_schuerze, UV der Randkante); dreiecke zählt beide',
    'uv': 'v = 0 unten im Bild wie bildTextur: nicht spiegeln',
    'bilder': {'felsen_farbe': 'Atlas 4096² aus der Scan-Textur (16384²), Inseln nach Form gepackt (68 % belegt), 10,2 px/m, Ränder für die Verkleinerungsstufen gefüllt; .bin = ASTC 8×8 mit allen Stufen',
               'felsen_orm': '1024², R = Umgebungsverdeckung aus der Form (24 Strahlen je Texel, bis 6 m), G = Rauheit 1, B = Metall 0; .bin = ASTC 8×8',
               'felsen_normal': 'keins: die Stufe nah ist schon der volle Scan, feinere Form gibt es nicht'},
    'fuss': 'Scan bei G + 0,4 m geschnitten (G = Boden ohne Türme); an den offenen Rändern nahe am Boden eine Schürze mit Auslauf: setzt die Fläche des Randdreiecks '
            'nach außen fort (mindestens 35° geneigt, höchstens 1,5 m waagrecht), bis sie 0,5 m unter dem Gelände des Spiels steckt, dann senkrecht 3 m tiefer '
            '(gemein.auslauf); Gelände darunter auf G abgesenkt (gelaende/aenderung_tuerme.tif). Ändert sich hoehe.bin unter den Türmen, glb_bauen.py und kollision.py neu laufen lassen',
    'licht': 'Das Farbbild trägt Licht und Schatten vom Aufnahmetag; das Spiel rechnet es je Ausrichtung heraus (licht_messen.py, Werte uFelsFit in src/karten/cinque_bau.js)',
    'aufprall': 'kollision.json: waagrechte Scheiben 0,25 m aus dem sichtbaren Netz (Stufe nah), Umriss auf 10 cm vereinfacht, ohne Löcher; landbar.json: flache Felsflächen ab 2 m²',
    'einpassung': {'drehung_grad': round(float(ein['th_grad']), 3), 'massstab': round(float(ein['s']), 5), 'hoehe_verschiebung_m': round(float(ein['tH'] - ein['zm']), 2),
                   'rest_dsm_median_m': round(float(ein['rest_dsm']['median_abs_m']), 2), 'rest_dsm_unter_1m': round(float(ein['rest_dsm']['anteil_unter_1m']), 3),
                   'formel': ein['formel'] + ' (EPSG:25832 = EPSG:32632 auf unter 1 mm)',
                   'quelle': 'Scan per Drehung um die Senkrechte, Maßstab und Verschiebung ins PST-LiDAR (DSM erste Echos, 1 m) eingepasst'},
    'quelle': 'Cinque Torri (Five Towers), Amerigo Corradetti, Sketchfab, CC BY 4.0; Lage und Boden: LiDAR MASE PST 2009/2010 (CC BY 4.0); Namen OpenStreetMap (ODbL)',
}
# freie Bahnen zwischen den Türmen (luecken_pruefen.py), falls gerechnet: für Prüfungen und die Ideallinie
if os.path.exists(f'{A}/luecken.json'):
    lu = json.load(open(f'{A}/luecken.json'))
    aus['luecken'] = {'hinweis': lu['hinweis'], 'bahnen': lu['luecken']}
json.dump(aus, open(ZIEL, 'w'), indent=1, ensure_ascii=False)
print(json.dumps(tuerme, ensure_ascii=False))
