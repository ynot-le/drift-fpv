# Belagsmaske boden/maske der Karte 6 „Paria Canyon“ (Probe, Baustein Boden, 26.12.2026): 2048 × 2048 über den Rasterbereich
# (x/z −3072 … 3072, 3 m je Pixel, erste Zeile = z −3072), Kanalbelegung wie Teufelsberg und Cinque Torri (R befestigt, G Wiese, B Waldboden).
# Im Spiel (src/berlin.js bodenMaterial, Zweig WALDBODEN, weil die Karte ein zweites Bodenbild hat):
#   R → weg = smoothstep(.25, .75, R): nimmt dem Boden das Grün (auch das aus der Bildfarbe) und den Waldboden
#   G → Wiese: Gras-Detail, grüner Farbstich × (1,12; 1,18; 0,86), kein Geröll des Felsbilds aus der Nähe
#   B → Waldboden: aus der Nähe Laub- und Nadelstreu (dunkelbraun, Streubild waldboden_farbe) statt des Bilds
# Für eine Wüste mit nacktem Sandstein: überall 0. Dann bleibt es beim Bild; grün wird nur, was im Luftbild selbst grün ist (Ufergehölz,
# Wacholder), dort ohne Gras- und Streubild der Maske. Ohne Maske ginge das Spiel in den Berliner Zweig (Platten auf hellem Boden) und zeigte
# den Hinweis „Einige Bilder der Karte fehlen“. Keine Wege im Raster (der Pfad im Canyon ist die Sohle selbst).
# Ausgabe: ~/drift/roh/paria/boden/out/maske.png und maske.jpg (q90); Packen macht boden_fertig.py.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_maske.py
import os
import numpy as np
from PIL import Image
OUT = os.path.expanduser('~/drift/roh/paria/boden/out/')
N = 2048
os.makedirs(OUT, exist_ok=True)
m = np.zeros((N, N, 3), np.uint8)
Image.fromarray(m).save(OUT + 'maske.png')
Image.fromarray(m).save(OUT + 'maske.jpg', quality=90, subsampling=0, optimize=True)
a = np.asarray(Image.open(OUT + 'maske.jpg'))
print('maske', m.shape, 'JPG', os.path.getsize(OUT + 'maske.jpg'), 'Byte, Höchstwert im JPG', int(a.max()))
