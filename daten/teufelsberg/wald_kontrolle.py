# Kontrollbilder Wald Teufelsberg -> docs/kontrolle-teufelsberg/wald_*.jpg
#   wald_uebersicht.jpg  alle Stammfusspunkte (Farbe je Art) ueber dem Luftbild Sommer 2025, Rasterbereich 2048 m
#   wald_nah_<ort>.jpg   Ausschnitte 20 cm: Stammfuss (Kreuz) und Kronendurchmesser (Kreis) ueber den Kronen im Luftbild
#   wald_hoehen.jpg      Hoehenverteilung je Art (1-m-Klassen)
#   wald_arten.jpg       Render je Art (wald_impostor.py ansicht) neben einem freien Foto der Art (Wikimedia Commons)
# Aufruf (Mac mini, venv): python wald_kontrolle.py [fotos]
import os, sys, json, glob, io, urllib.request, urllib.parse, urllib.error
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import rasterio
from rasterio.merge import merge
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0
W = os.path.expanduser('~/drift/teufelsberg'); A = W + '/wald'; K = A + '/kontrolle'; os.makedirs(K, exist_ok=True)
plan = json.load(open(A + '/out/baeume.json')); ARTEN = plan['arten']; I = np.array(plan['instanzen'])
FARBE = {'kiefer': (255, 120, 30), 'eiche': (150, 70, 220), 'birke': (255, 255, 255), 'robinie': (255, 230, 0), 'pappel': (0, 200, 255), 'ahorn': (255, 40, 40), 'linde': (40, 255, 90)}
try: SCHRIFT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 22); KLEIN = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 16)
except Exception: SCHRIFT = KLEIN = ImageFont.load_default()
UA = {'User-Agent': 'drift-recherche/1.0'}
def hole(u, versuche=5):
    import time
    for k in range(versuche):
        try:
            time.sleep(2.5); return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == versuche - 1: raise
            time.sleep(15 * (k + 1))

def legende(dr, x, y):
    for k, a in enumerate(ARTEN):
        n = int((I[:, 4] == k).sum()); dr.rectangle((x, y + 26 * k, x + 18, y + 26 * k + 18), fill=FARBE[a], outline=(0, 0, 0)); dr.text((x + 26, y + 26 * k - 2), f'{a} {n}', fill=(255, 255, 255), font=SCHRIFT, stroke_width=2, stroke_fill=(0, 0, 0))

if len(sys.argv) > 1 and sys.argv[1] == 'fotos':
    # freie Fotos je Art (CC0, Public Domain, CC BY, CC BY-SA), Metadaten in fotos.json
    os.makedirs(A + '/fotos', exist_ok=True); such = {'kiefer': ['Pinus sylvestris Grunewald', 'Pinus sylvestris forest Brandenburg', 'Pinus sylvestris tree', 'Pinus sylvestris', 'Waldkiefer', 'Kiefernwald'],
            'eiche': ['Quercus robur Grunewald', 'Quercus robur forest tree summer', 'Quercus petraea tree'], 'birke': ['Betula pendula Grunewald', 'Betula pendula tree summer'],
            'robinie': ['Robinia pseudoacacia tree Berlin', 'Robinia pseudoacacia tree summer'], 'pappel': ['Populus canadensis tree', 'Populus x canadensis tree summer', 'Populus nigra tree', 'Populus x canadensis', 'Hybridpappel', 'Populus balsamifera tree'],
            'ahorn': ['Acer platanoides tree summer', 'Acer platanoides tree', 'Acer platanoides', 'Spitzahorn'], 'linde': ['Tilia cordata tree summer', 'Tilia cordata tree', 'Tilia cordata', 'Winterlinde']}
    meta = json.load(open(A + '/fotos/fotos.json')) if os.path.exists(A + '/fotos/fotos.json') else {}
    for art, qs in such.items():
        if art in meta and os.path.exists(f'{A}/fotos/{art}.jpg'): continue
        for q in qs:
            u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', format='json', generator='search', gsrnamespace=6, gsrsearch=q + ' filetype:bitmap', gsrlimit=40,
                prop='imageinfo', iiprop='url|extmetadata|size|mime', iiurlwidth=600))
            d = json.loads(hole(u))
            kand = []
            for p in (d.get('query', {}).get('pages', {}) or {}).values():
                ii = (p.get('imageinfo') or [{}])[0]; em = ii.get('extmetadata', {}); lic = em.get('LicenseShortName', {}).get('value', '')
                if ii.get('mime') != 'image/jpeg' or ii.get('height', 0) < ii.get('width', 1) * .6: continue   # moeglichst hochkant: ganzer Baum
                if not any(x in lic for x in ('CC0', 'Public domain', 'CC BY 2', 'CC BY 3', 'CC BY 4', 'CC BY-SA 2', 'CC BY-SA 3', 'CC BY-SA 4')): continue
                tl = p['title'].lower(); gut_ = any(w in tl for w in ('tree', 'baum', 'habit', 'forest', 'wald', 'solitär', 'solitaer'))
                schlecht = any(w in tl for w in ('flower', 'blossom', 'blüte', 'leaf', 'leaves', 'blatt', 'blätter', 'bark', 'rinde', 'bud', 'knospe', 'fruit', 'frucht', 'seed', 'samen', 'bee', 'bombus', 'insect', 'detail', 'close', 'drummondii', 'variegat', 'cone', 'zapfen', 'branch', 'zweig', 'herbar', 'winter', 'autumn', 'herbst', 'snow'))
                kand.append((p.get('index', 99) - 50 * gut_ + 500 * schlecht, p['title'], ii['thumburl'], lic, em.get('Artist', {}).get('value', ''), ii.get('descriptionurl', '')))
            kand = [k_ for k_ in kand if k_[0] < 400]
            if kand:
                kand.sort(); _, t, url, lic, wer, durl = kand[0]
                open(f'{A}/fotos/{art}.jpg', 'wb').write(hole(url))
                import re; wer = re.sub('<[^>]+>', '', wer).strip()
                meta[art] = dict(titel=t, lizenz=lic, urheber=wer, seite=durl, suche=q); print(art, t, lic, wer[:60], flush=True)
                json.dump(meta, open(A + '/fotos/fotos.json', 'w'), indent=1, ensure_ascii=False); break
    json.dump(meta, open(A + '/fotos/fotos.json', 'w'), indent=1, ensure_ascii=False); sys.exit()

# ---------------------------------------------------------------- Uebersicht 1 m
rgb = np.load(A + '/rgb_1m.npy'); R = 24; rgb = rgb[:, R:-R, R:-R].transpose(1, 2, 0)   # x/z -1024..1024
luft = Image.fromarray(rgb).convert('RGB'); karte = Image.fromarray((rgb * .35).astype(np.uint8)).convert('RGB'); dr = ImageDraw.Draw(karte)
for x, z, h, d, a, kb in I[np.argsort(-I[:, 2])]:   # hohe Baeume zuerst, niedrige liegen oben
    j, i = x + 1024, z + 1024; r = d / 2; dr.ellipse((j - r, i - r, j + r, i + r), fill=FARBE[ARTEN[int(a)]])
for q in (luft, karte):
    ImageDraw.Draw(q).rectangle((-900 + 1024, -950 + 1024, 900 + 1024, 950 + 1024), outline=(255, 255, 255), width=3)
im = Image.new('RGB', (2 * 1024 + 20, 1024 + 60), (250, 250, 248)); im.paste(luft.resize((1024, 1024), Image.LANCZOS), (0, 0)); im.paste(karte.resize((1024, 1024), Image.LANCZOS), (1044, 0))
dr = ImageDraw.Draw(im); legende(dr, 1064, 20)
dr.text((10, 1032), f'Links TrueDOP Sommer 2025, rechts {len(I)} Kronen (gemessener Durchmesser) nach Art. Rasterbereich x/z -1024..1024, Rechteck = fliegbares Gebiet, Norden oben', fill=(0, 0, 0), font=KLEIN)
im.save(K + '/wald_uebersicht.jpg', quality=86)

# ---------------------------------------------------------------- Ausschnitte 20 cm
dops = [rasterio.open(f) for f in sorted(glob.glob(W + '/roh/dop20rgbi_33_*_2_be_2025.jp2'))]
def ausschnitt(name, x0, z0, s, titel):
    m, _ = merge(dops, bounds=(E0 + x0, N0 - (z0 + s), E0 + x0 + s, N0 - z0), res=.2, indexes=[1, 2, 3])
    im = Image.fromarray(np.clip(m.transpose(1, 2, 0), 0, 255).astype(np.uint8)); dr = ImageDraw.Draw(im); P = 5.
    sel = (I[:, 0] > x0 - 15) & (I[:, 0] < x0 + s + 15) & (I[:, 1] > z0 - 15) & (I[:, 1] < z0 + s + 15)
    for x, z, h, d, a, kb in I[sel]:
        j, i = (x - x0) * P, (z - z0) * P; r = d / 2 * P; f = FARBE[ARTEN[int(a)]]
        dr.ellipse((j - r, i - r, j + r, i + r), outline=f, width=2); dr.line((j - 6, i, j + 6, i), fill=f, width=3); dr.line((j, i - 6, j, i + 6), fill=f, width=3)
    try:
        hz = np.load(A + '/kontrolle.npz');
    except Exception: hz = None
    legende(dr, 20, 20); dr.text((20, im.height - 34), titel + f' ({sel.sum()} Baeume, Kreis = Kronendurchmesser)', fill=(255, 255, 255), font=SCHRIFT, stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(K + f'/wald_nah_{name}.jpg', quality=85)
ausschnitt('station', -190, -250, 200, 'Station und Gipfel, x -190..10, z -250..-50')
ausschnitt('see', -680, 520, 200, 'Teufelssee, x -680..-480, z 520..720')
# Kiefernbestand: Ort mit hohem Kiefernanteil im Flachland suchen (200-m-Feld mit den meisten Kiefern)
best = None
for x0 in range(-900, 700, 100):
    for z0 in range(-900, 700, 100):
        s = (I[:, 0] > x0) & (I[:, 0] < x0 + 200) & (I[:, 1] > z0) & (I[:, 1] < z0 + 200)
        if s.sum() > 200:
            q = (I[s, 4] == 0).mean()
            if best is None or q > best[0]: best = (q, x0, z0)
ausschnitt('kiefern', best[1], best[2], 200, f'Kiefernbestand x {best[1]}..{best[1] + 200}, z {best[2]}..{best[2] + 200}')

# ---------------------------------------------------------------- Hoehenverteilung je Art
B_, H_ = 1500, 900; im = Image.new('RGB', (B_, H_), (250, 250, 248)); dr = ImageDraw.Draw(im)
dr.text((30, 14), 'Baumhoehe je Art (Laser-DOM1 - DGM1, Nov/Dez 2025), Klassen zu 1 m; Linie = Median', fill=(0, 0, 0), font=SCHRIFT)
for k, a in enumerate(ARTEN):
    h = I[I[:, 4] == k, 2]; c, kan = np.histogram(h, np.arange(0, 41)); ox, oy = 40 + (k % 4) * 365, 70 + (k // 4) * 420; w, hh = 330, 300
    dr.rectangle((ox, oy, ox + w, oy + hh), outline=(160, 160, 160))
    if c.max() > 0:
        for b, v in enumerate(c):
            bh = v / c.max() * (hh - 10); dr.rectangle((ox + b * w / 40, oy + hh - bh, ox + (b + 1) * w / 40 - 1, oy + hh), fill=tuple(int(q * .8) for q in FARBE[a]) if a != 'birke' else (150, 150, 150))
        md = float(np.median(h)); dr.line((ox + md * w / 40, oy, ox + md * w / 40, oy + hh), fill=(0, 0, 0), width=2)
        for t in (0, 10, 20, 30, 40): dr.text((ox + t * w / 40 - 6, oy + hh + 4), str(t), fill=(0, 0, 0), font=KLEIN)
        dr.text((ox + 6, oy + 6), f'{a}: {len(h)} Baeume', fill=(0, 0, 0), font=KLEIN); dr.text((ox + 6, oy + 26), f'Median {md:.1f} m, 90 % unter {np.percentile(h, 90):.1f} m', fill=(0, 0, 0), font=KLEIN)
im.save(K + '/wald_hoehen.jpg', quality=90)

# ---------------------------------------------------------------- Render je Art neben Foto
meta = json.load(open(A + '/fotos/fotos.json')) if os.path.exists(A + '/fotos/fotos.json') else {}
TW, TH = 300, 400; im = Image.new('RGB', (10 + 4 * (2 * TW + 20), 2 * (TH + 60) + 20), (250, 250, 248)); dr = ImageDraw.Draw(im)
for k, a in enumerate(ARTEN):
    ox, oy = 10 + (k % 4) * (2 * TW + 20), 10 + (k // 4) * (TH + 60)
    for q, f in enumerate((A + f'/ansicht/{a}.png', A + f'/fotos/{a}.jpg')):
        if os.path.exists(f):
            b = Image.open(f).convert('RGB'); b.thumbnail((TW, TH)); im.paste(b, (ox + q * TW + (TW - b.width) // 2, oy + (TH - b.height)))
    dr.text((ox, oy + TH + 4), f'{a}: Modell 20 m (links) / Foto (rechts)', fill=(0, 0, 0), font=KLEIN)
    if a in meta: dr.text((ox, oy + TH + 24), (meta[a]['lizenz'] + ', ' + meta[a]['urheber'])[:70], fill=(60, 60, 60), font=KLEIN)
im.save(K + '/wald_arten.jpg', quality=88)
print('fertig', sorted(os.listdir(K)))
