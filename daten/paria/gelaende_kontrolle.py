# Kontrollbilder des Geländes der Probe „Paria Canyon“ (Karte 6): Querprofile des Buckskin alle 100 m vorher/nachher (1:1), Schummerung
# des Slots vorher/nachher, Naht Utah/Arizona im Kessel und an der Paria, Sohle entlang der Achse.
# Eingaben (<roh>/gelaende): dgm_spiel.tif (vorher), dgm_fertig.tif (nachher, gelaende_hoehe.py; fehlt es: dgm_spiel.tif + aenderung_*.tif),
#   slot_achse.npy (gelaende_slot.py), quelle_spiel.tif.
# Ausgaben: <ausgabe>/*.png (volle Größe) und mit --klein=<ordner> verkleinerte JPG (je ≤ 400 KB) für docs/kontrolle-paria/.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I gelaende_kontrolle.py <roh/paria> <ausgabe> [--klein=<ordner>]
import glob, json, os, sys
import numpy as np, rasterio
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import RASTER, FEIN
from gelaende_werkzeug import glaetten, normalen

ROH = os.path.abspath(sys.argv[1]); GEL = os.path.join(ROH, 'gelaende'); AUS = os.path.abspath(sys.argv[2]); os.makedirs(AUS, exist_ok=True)
KLEIN = next((a.split('=', 1)[1] for a in sys.argv[3:] if a.startswith('--klein=')), None)
HALB = RASTER['x1']
with rasterio.open(os.path.join(GEL, 'dgm_spiel.tif')) as d: y0 = d.read(1).astype('float64')
if os.path.exists(os.path.join(GEL, 'dgm_fertig.tif')):
    with rasterio.open(os.path.join(GEL, 'dgm_fertig.tif')) as d: y1 = d.read(1).astype('float64')
else:
    y1 = y0.copy()
    for p in sorted(glob.glob(os.path.join(GEL, 'aenderung_*.tif'))):
        with rasterio.open(p) as d: a = d.read(1).astype('float64')
        m = np.isfinite(a); y1[m] = a[m]
with rasterio.open(os.path.join(GEL, 'quelle_spiel.tif')) as d: quelle = d.read(1)
A = np.load(os.path.join(GEL, 'slot_achse.npy')); Qa, sa, ta = A[:, :2], A[:, 2], A[:, 3]
hoehe = lambda a, x, z: map_coordinates(a, [np.asarray(z, float) + HALB, np.asarray(x, float) + HALB], order=1, mode='nearest')
try: schrift = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 13)
except Exception: schrift = ImageFont.load_default()
bilder = []


def speichern(img, name):
    p = os.path.join(AUS, name + '.png'); img.save(p, optimize=True); bilder.append((img, name))


def schummerung(a, az=315.0, el=45.0):
    gz, gx = np.gradient(a); nx, ny, nz = -gx, np.ones_like(a), -gz; l = np.sqrt(nx * nx + ny * ny + nz * nz)
    ar, er = np.radians(az), np.radians(el); lx, ly, lz = np.sin(ar) * np.cos(er), np.sin(er), -np.cos(ar) * np.cos(er)
    return np.clip((nx * lx + ny * ly + nz * lz) / l, 0, 1)


# 1. Querprofile alle 100 m (Achse nach gelaende_slot.py), Höhe über der Zielsohle, 1:1, ±60 m, vorher grau, nachher rot
Nrm = normalen(glaetten(Qa, 4.0, 1.0)); u = np.arange(-60, 60.01, 0.25)
stellen = list(range(-2500, -99, 100))
PW, PH, M = 250, 210, 2.0                                                 # Feld je Profil, 2 px je m
spalten = 5; zeilen = (len(stellen) + spalten - 1) // spalten
img = Image.new('RGB', (spalten * PW, zeilen * PH + 24), 'white'); dr = ImageDraw.Draw(img)
dr.text((6, 4), 'Buckskin-Querprofile alle 100 m (Blick flussab, links = linke Seite), Höhe über der Zielsohle, 1:1, ±60 m; grau vorher, rot nachher', fill='black', font=schrift)
tabelle = []
for n, s in enumerate(stellen):
    i = int(np.argmin(np.abs(sa - s))); X = Qa[i, 0] + u * Nrm[i, 0]; Z = Qa[i, 1] + u * Nrm[i, 1]
    p0 = hoehe(y0, X, Z) - ta[i]; p1 = hoehe(y1, X, Z) - ta[i]
    ox, oy = (n % spalten) * PW, 24 + (n // spalten) * PH
    for v in range(0, 101, 20): dr.line([(ox + 5, oy + PH - 10 - v * M * 0.95), (ox + PW - 5, oy + PH - 10 - v * M * 0.95)], fill=(235, 235, 235))
    dr.line([(ox + PW / 2, oy + 18), (ox + PW / 2, oy + PH - 10)], fill=(235, 235, 235))
    for p, farbe in ((p0, (150, 150, 150)), (p1, (210, 30, 30))):
        pts = [(ox + PW / 2 + uu * M * 0.95, oy + PH - 10 - min(max(v, -2), 100) * M * 0.95) for uu, v in zip(u, p)]
        dr.line(pts, fill=farbe, width=2 if farbe[0] > 200 else 1)

    def br(p, h):
        mm = np.abs(u) <= 4; i0 = np.where(mm)[0][np.argmin(p[mm])]; g = p[i0] + h; l = i0
        while l > 0 and p[l - 1] < g: l -= 1
        r = i0
        while r < len(u) - 1 and p[r + 1] < g: r += 1
        return None if l == 0 or r == len(u) - 1 else round(float(u[r] - u[l]) + 0.25, 1)
    t5 = (br(p0, 5), br(p1, 5), br(p0, 20), br(p1, 20)); tabelle.append([s] + list(t5))
    dr.text((ox + 6, oy + 2), 's %d: b5 %s→%s, b20 %s→%s m' % ((s,) + t5), fill='black', font=schrift)
speichern(img, 'querprofile_buckskin')

# 2. Schummerung vorher/nachher: ganzer Slot (1 m) und zwei Ausschnitte (3 px je m)
def paar(xa, xb, za, zb, name, sk=1, achse=True):
    a0 = schummerung(y0[za + HALB:zb + HALB + 1, xa + HALB:xb + HALB + 1]); a1 = schummerung(y1[za + HALB:zb + HALB + 1, xa + HALB:xb + HALB + 1])
    im = np.concatenate([a0, np.ones((a0.shape[0], 6)), a1], 1)
    bild = Image.fromarray((im * 255).astype('uint8')).convert('RGB')
    if sk != 1: bild = bild.resize((im.shape[1] * sk, im.shape[0] * sk), Image.LANCZOS)
    d = ImageDraw.Draw(bild)
    if achse:
        for j in range(0, len(Qa), 100):
            x, z = Qa[j]
            if xa <= x <= xb and za <= z <= zb:
                for off in (0, a0.shape[1] + 6):
                    q = ((x - xa + off) * sk, (z - za) * sk); d.ellipse([q[0] - 2, q[1] - 2, q[0] + 2, q[1] + 2], outline=(255, 40, 40)); d.text((q[0] + 4, q[1] - 6), '%d' % sa[j], fill=(255, 40, 40), font=schrift)
    d.text((6, 4), 'vorher', fill=(255, 255, 0), font=schrift); d.text(((a0.shape[1] + 12) * sk, 4), 'nachher', fill=(255, 255, 0), font=schrift)
    speichern(bild, name)


paar(-1040, 60, -1440, 90, 'schummerung_slot_ganz')
paar(-700, -480, -1120, -880, 'schummerung_slot_1500', 3)
paar(-520, -300, -700, -460, 'schummerung_slot_800', 3)
paar(-260, 80, -160, 120, 'schummerung_muendung', 2, achse=False)

# 3. Naht Utah/Arizona: Schummerung mit Quelle (Utah neutral, Arizona leicht warm, Naht blau) an der Paria (Station ≈ 1250) und im Westen
def naht(xa, xb, za, zb, name, sk=2):
    a1 = schummerung(y1[za + HALB:zb + HALB + 1, xa + HALB:xb + HALB + 1]); a0 = schummerung(y0[za + HALB:zb + HALB + 1, xa + HALB:xb + HALB + 1])
    q = quelle[za + HALB:zb + HALB + 1, xa + HALB:xb + HALB + 1]
    rgb = np.stack([a1] * 3, -1); rgb[q == 2] *= [1.0, .93, .85]; rgb[q == 3] *= [.8, .9, 1.0]
    im = np.concatenate([np.stack([a0] * 3, -1), np.ones((a0.shape[0], 6, 3)), rgb], 1)
    bild = Image.fromarray((np.clip(im, 0, 1) * 255).astype('uint8')).resize((im.shape[1] * sk, im.shape[0] * sk), Image.LANCZOS)
    d = ImageDraw.Draw(bild); d.text((6, 4), 'Dienst (harte Umschaltung)', fill=(255, 255, 0), font=schrift); d.text(((a0.shape[1] + 12) * sk, 4), 'nachher, blau = Überblendung, warm = Arizona', fill=(255, 255, 0), font=schrift)
    speichern(bild, name)


naht(330, 730, 260, 560, 'naht_paria')
naht(-1024, -624, 480, 780, 'naht_west')

# 4. Sohle entlang der Achse vorher/nachher
so0 = np.array([hoehe(y0, Qa[i, 0] + np.arange(-4, 4.01, .5) * Nrm[i, 0], Qa[i, 1] + np.arange(-4, 4.01, .5) * Nrm[i, 1]).min() for i in range(len(Qa))])
so1 = np.array([hoehe(y1, Qa[i, 0] + np.arange(-2, 2.01, .5) * Nrm[i, 0], Qa[i, 1] + np.arange(-2, 2.01, .5) * Nrm[i, 1]).min() for i in range(len(Qa))])
W_, H_ = 1400, 420; img = Image.new('RGB', (W_, H_), 'white'); dr = ImageDraw.Draw(img)
px = lambda s: 30 + (s - sa[0]) / (0 - sa[0]) * (W_ - 50); py = lambda v: H_ - 24 - v / 60 * (H_ - 50)
for v in range(0, 61, 10): dr.line([(30, py(v)), (W_ - 20, py(v))], fill=(232, 232, 232)); dr.text((4, py(v) - 7), str(v), fill='black', font=schrift)
for s in range(-2600, 1, 200):
    if s >= sa[0]: dr.line([(px(s), 26), (px(s), H_ - 24)], fill=(232, 232, 232)); dr.text((px(s) - 14, H_ - 20), str(s), fill='black', font=schrift)
dr.line(list(zip(px(sa), py(np.clip(so0, 0, 60)))), fill=(150, 150, 150)); dr.line(list(zip(px(sa), py(so1))), fill=(210, 30, 30), width=2)
dr.text((34, 4), 'Buckskin-Sohle entlang der Achse (y über Bezug 1248 m): grau vorher (Brücken des DGM bis 60 m), rot nachher', fill='black', font=schrift)
speichern(img, 'sohle_buckskin')
json.dump({'querprofile': [dict(zip(['s', 'b5_vor', 'b5_nach', 'b20_vor', 'b20_nach'], t)) for t in tabelle]}, open(os.path.join(AUS, 'kontrolle.json'), 'w'), ensure_ascii=False, indent=1)

if KLEIN:
    os.makedirs(KLEIN, exist_ok=True)
    for bild, name in bilder:
        b = bild.convert('RGB'); breite = min(b.width, 1600)
        if b.width > breite: b = b.resize((breite, round(b.height * breite / b.width)), Image.LANCZOS)
        for q in (85, 78, 70, 60, 50):
            p = os.path.join(KLEIN, name + '.jpg'); b.save(p, quality=q, optimize=True)
            if os.path.getsize(p) <= 400 * 1024: break
        print(name, b.size, os.path.getsize(p) // 1024, 'KB')
print('Bilder', [n for _, n in bilder])
