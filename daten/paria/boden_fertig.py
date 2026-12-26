# Boden der Karte 6 „Paria Canyon“ fertigstellen (Probe, Baustein Boden, 26.12.2026; Rezept B4 und B6): JPG, ASTC, boden.json, Maske, Felsbild,
# Streubild des Waldbodens, QUELLEN.txt und FERTIG.
# Liest aus ~/drift/roh/paria/boden/: out/fein.png und out/karte.png (boden_slot.py nach boden_bild.py), out/maske.png und maske.jpg (boden_maske.py),
# out/bild.json, out/slot.json, sonne.json (boden_sonne.py), die Poly-Haven-Bilder (felswand.py) und den Waldboden aus <arbeitsbaum>/assets/cinque/boden
# (JPG und ASTC 8×8) und assets/teufelsberg/boden (Quellentext).
# Ergebnis in <arbeitsbaum>/assets/paria/boden/:
#   fein.jpg  2048 × 4096 (q88, Ersatz ohne ASTC)   fein.bin  4096 × 8192 (ASTC 8×8 sRGB, 14 Stufen, SHA-1 des JPG am Ende)
#   karte.jpg 2048 × 2048 (q86)                     karte.bin 4096 × 4096 (ASTC 8×8, 13 Stufen)
#   maske.jpg 2048 × 2048 (q90, überall 0)          maske.bin (ASTC 8×8, 12 Stufen)
#   felswand.jpg 1024 × 1024 (q92, 4:4:4)           felswand.bin (ASTC 8×8, 11 Stufen)
#   waldboden_farbe.jpg/.bin (aus Cinque Torri, byte-gleich), waldboden_quelle.txt (Teufelsberg, mit Nachtrag), boden.json
# Danach ~/drift/roh/paria/boden/QUELLEN.txt und FERTIG.
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_fertig.py [<arbeitsbaum>] [fein karte maske felswand rest]
import os, sys, json, hashlib, shutil, subprocess, struct, time
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import FEIN, RASTER, KONVERGENZ
Image.MAX_IMAGE_PIXELS = None
arg = sys.argv[1:]
WT = arg.pop(0) if arg and arg[0].startswith('/') else os.path.expanduser('~/drift/wt/canyon')
TEILE = arg or ['fein', 'karte', 'maske', 'felswand', 'rest']
ROH = os.path.expanduser('~/drift/roh/paria/')
BOD = ROH + 'boden/'
OUT = BOD + 'out/'
B = WT + '/assets/paria/boden/'
CINQUE = WT + '/assets/cinque/boden/'
TEUFELSBERG = WT + '/assets/teufelsberg/boden/'
os.makedirs(B, exist_ok=True)
t0 = time.time()


STAND = '26.12.2026'                                                            # die Uhr des Mac mini geht einen Tag nach (zeigt 25.12.)


def log(*a): print('%6.1f s' % (time.time() - t0), *a, flush=True)


def de(v, n=1):
    """Zahl mit Dezimalkomma und echtem Minuszeichen, Tausender mit schmalem Abstand."""
    t = ('{:,.%df}' % n).format(abs(v)).replace(',', '\u202f').replace('.', ',')
    return ('−' if v < 0 else '') + t


def sha1(p): return hashlib.sha1(open(p, 'rb').read()).digest()


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''): h.update(c)
    return h.hexdigest()


def werkzeug():
    w, q = OUT + 'astc', WT + '/tools/astc.swift'
    if not os.path.exists(w) or os.path.getmtime(w) < os.path.getmtime(q): subprocess.run(['swiftc', '-O', q, '-o', w], check=True)
    return w


def pruefen_bin(binr, jpg, w, h, block=8):
    """Kopf ASTM, Block, Breite, Höhe, Stufen; Länge = Kopf + alle Stufen + 20; am Ende die SHA-1 des JPG."""
    d = open(binr, 'rb').read()
    kenn, blk, bw, bh, st = d[:4], *struct.unpack('<4I', d[4:20])
    soll, b_, h_ = 20, w, h
    for _ in range(st):
        soll += ((b_ + block - 1) // block) * ((h_ + block - 1) // block) * 16; b_, h_ = max(1, b_ // 2), max(1, h_ // 2)
    stufen_soll = int(np.floor(np.log2(max(w, h)))) + 1
    ok = kenn == b'ASTM' and (blk, bw, bh, st) == (block, w, h, stufen_soll) and len(d) == soll + 20 and d[-20:] == sha1(jpg)
    if not ok: raise SystemExit('ASTC falsch: %s (Kopf %s %d %d %d %d, Länge %d statt %d, SHA-1 %s)' % (binr, kenn, blk, bw, bh, st, len(d), soll + 20, d[-20:] == sha1(jpg)))
    return {'block': blk, 'breite': bw, 'hoehe': bh, 'stufen': st, 'byte': len(d), 'grafikspeicher_mb': round((soll - 20) / 2 ** 20, 2)}


def packen(png, jpg, binr, w, h, block=8):
    r = subprocess.run([werkzeug(), str(block), png, binr + '.t'], check=True, capture_output=True, text=True)
    log(r.stdout.strip())
    with open(binr + '.t', 'ab') as g: g.write(sha1(jpg))
    os.replace(binr + '.t', binr)
    return pruefen_bin(binr, jpg, w, h, block)


def bild(name, jpg_wh, q):
    p = OUT + name + '.png'
    if not os.path.exists(p): raise SystemExit('fehlt: %s (erst boden_bild.py und boden_slot.py)' % p)
    im = Image.open(p).convert('RGB'); w, h = im.size
    j = im.resize(jpg_wh, Image.LANCZOS) if im.size != jpg_wh else im
    j.save(B + name + '.jpg', quality=q, subsampling=1, optimize=True, progressive=False)
    log(name, im.size, 'JPG', j.size, '%.2f MB' % (os.path.getsize(B + name + '.jpg') / 1e6))
    del im, j
    return packen(p, B + name + '.jpg', B + name + '.bin', w, h)


def maske():
    shutil.copy(OUT + 'maske.jpg', B + 'maske.jpg')
    w, h = Image.open(OUT + 'maske.png').size
    return packen(OUT + 'maske.png', B + 'maske.jpg', B + 'maske.bin', w, h)


def felswand():
    import felswand as F
    F.bauen(B, OUT + 'felswand.png')
    return packen(OUT + 'felswand.png', B + 'felswand.jpg', B + 'felswand.bin', 1024, 1024)


def rest(info):
    # Streubild des Waldbodens: Pflicht, sobald eine Maske da ist (sonst Hinweis „Einige Bilder der Karte fehlen“); bei Paria unsichtbar (Maske B = 0)
    for n in ('waldboden_farbe.jpg', 'waldboden_farbe.bin'):
        shutil.copy(CINQUE + n, B + n)
    if sha1(CINQUE + 'waldboden_farbe.jpg') != sha1(TEUFELSBERG + 'waldboden_farbe.jpg'): raise SystemExit('Waldboden-JPG von Cinque und Teufelsberg verschieden')
    if open(B + 'waldboden_farbe.bin', 'rb').read()[-20:] != sha1(B + 'waldboden_farbe.jpg'): raise SystemExit('waldboden_farbe.bin nicht frisch')
    info['waldboden_farbe'] = pruefen_bin(B + 'waldboden_farbe.bin', B + 'waldboden_farbe.jpg', 1024, 1024)
    text = open(TEUFELSBERG + 'waldboden_quelle.txt', encoding='utf-8').read().rstrip('\n')
    text += ('\n\nNachtrag Karte 6 „Paria Canyon“ (26.12.2026, daten/paria/boden_fertig.py): waldboden_farbe.jpg byte-gleich übernommen (sha1 %s); '
             'waldboden_farbe.bin aus assets/cinque/boden, dort ASTC 8×8 mit 11 Stufen (%d Byte, SHA-1 des JPG am Ende), nicht 4×4 wie oben. '
             'In Paria unsichtbar: die Maske ist überall 0 (kein Waldboden), das Spiel lädt das Bild aber, sobald eine Maske da ist.\n'
             % (sha1(B + 'waldboden_farbe.jpg').hex(), os.path.getsize(B + 'waldboden_farbe.bin')))
    open(B + 'waldboden_quelle.txt', 'w', encoding='utf-8').write(text)
    # Sonne: Bildflug Arizona auf der Sonnenbahn (boden_sonne.py)
    S = json.load(open(BOD + 'sonne.json')); az, ut = S['fluege']['az2023']['sonnenbahn'], S['fluege']['ut2021']['sonnenbahn']
    sonne = {'azimut': round(az['gitter_azimut'], 1), 'hoehe': round(az['hoehe'], 1)}
    tag = lambda t: '.'.join(reversed(t.split('-')))
    herkunft = ('aus dem Luftbild geschätzt (daten/paria/boden_sonne.py, Schatten und Schattierung gegen das Gelände): Arizona-Bildflug %s, %s, '
                'wahrer Azimut %s°, Gitter-Azimut %s° (Gitter = wahr + %s°), Höhe %s°. Der Utah-Bildflug (Slot und Kessel) zeigt %s, %s, Gitter-Azimut %s°, '
                'Höhe %s°; seine Schatten sind im Bodenbild entfernt. Gewählt die hohe Arizona-Sonne: sie steht fast in Richtung der Slot-Achse (rund 144°) '
                'und lässt Licht in die Schlucht.' % (tag(az['tag']), az['uhrzeit'], de(az['wahrer_azimut']), de(az['gitter_azimut']), de(-KONVERGENZ, 2), de(az['hoehe']),
                                                     tag(ut['tag']), ut['uhrzeit'], de(ut['gitter_azimut']), de(ut['hoehe'])))
    mw, mh = Image.open(B + 'maske.jpg').size
    J = {'fein': {'datei': 'fein.jpg', **FEIN}, 'karte': {'datei': 'karte.jpg', **RASTER}, 'maske': {'datei': 'maske.jpg', **RASTER},
         'sonne': sonne, 'sonne_herkunft': herkunft,
         'aufloesung': {'fein': (FEIN['x1'] - FEIN['x0']) / Image.open(OUT + 'fein.png').size[0], 'karte': (RASTER['x1'] - RASTER['x0']) / Image.open(OUT + 'karte.png').size[0],
                        'maske': (RASTER['x1'] - RASTER['x0']) / mw}}
    json.dump(J, open(B + 'boden.json', 'w'), ensure_ascii=False, indent=1)
    log('boden.json', json.dumps(J, ensure_ascii=False))
    info['boden.json'] = J


def quellen(info):
    K = json.load(open(ROH + 'dl/luftbild_boden/katalog.json'))
    BI = json.load(open(OUT + 'bild.json')); SL = json.load(open(OUT + 'slot.json')); LZ = json.load(open(ROH + 'dl/polyhaven/lizenzen.json'))
    z = ['Quellen und Bearbeitung des Bodens der Karte 6 „Paria Canyon“ (Probe), Baustein Boden, Stand %s (daten/paria/boden_*.py, felswand.py)' % STAND, '',
         'Luftbild: USDA NAIP über den USGS-Dienst https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer (exportImage,',
         '  Mosaikregel LockRaster je Bildflug, 4 Kanäle RGB + nahes Infrarot, ohne Darstellungsfunktion, bilinear, EPSG:6341). Gemeinfrei (USDA Farm',
         '  Production and Conservation Business Center), Nennung erbeten: „USDA NAIP“. Skript daten/paria/boden_laden.py, Kacheln unter ~/drift/roh/paria/dl/luftbild_boden/.']
    import boden_laden as BL
    I = BL.ids()
    for flug, ids_ in I.items():
        for f in K['features']:
            a = f['attributes']
            if a['OBJECTID'] in ids_:
                z.append('  %s: Bild %d %s (%s %d), Aufnahme %s, %s m' % (flug, a['OBJECTID'], a['Name'], a['State'], a['Year'],
                                                                          time.strftime('%d.%m.%Y', time.gmtime(a['acquisition_date'] / 1000)), de(a['resolution_value'])))
    z += ['  Utah (nördlich) trägt Slot und Mündung, Arizona (südlich) die Paria flussab; die gültigen Daten überlappen nur 9 … 10 m (z ≈ 22 … 45 im Block fein).',
          '',
          'Bearbeitung (daten/paria/boden_bild.py, Messwerte ~/drift/roh/paria/boden/out/bild.json):',
          '  Lage: Arizona gegen Utah per Kreuzkorrelation in der Überlappung: dz %s m, dx %s m, r %s (bester Wert außerhalb 2,5 Pixel %s), %s.'
          % (de(BI['lage']['dz_m'], 2), de(BI['lage']['dx_m'], 2), de(BI['lage']['r'], 3), de(BI['lage']['rest'], 3), 'Arizona verschoben' if BI['lage']['anwenden'] else 'nicht verschoben'),
          '  Kein Abgleich gegen das Gelände: ein möglicher Versatz Bild gegen Gelände von rund 1 m (Daten-Baustein) bleibt.']
    for blk in ('karte', 'fein'):
        if blk not in BI: continue
        I_ = BI[blk]; v = I_.get('nahtfarbe_verhaeltnis_rgb', {}).get('median', [1, 1, 1]); u = I_['ueberlappung_m']; n_ = I_['naht_z']
        z.append('  %s (%d × %d, %s m): Schatten entfernt Utah %s %%, Arizona %s %% der Pixel; Farbe Utah → Arizona (Quantile, dann Nahtfeld, Verhältnis '
                 'Arizona/Utah im Median R %s, G %s, B %s); Überlappung %s … %s m; Naht bei z %s (West), %s (Mitte), %s (Ost)'
                 % (blk, I_['pixel'][0], I_['pixel'][1], de(I_['m_je_pixel']), de(100 * I_['schatten_ut2021']['anteil_schatten']), de(100 * I_['schatten_az2023']['anteil_schatten']),
                    de(v[0], 3), de(v[1], 3), de(v[2], 3), de(u['min']), de(u['max']), de(n_['x_west']), de(n_['x_mitte']), de(n_['x_ost'])))
    sand = SL.get('sand', {}).get('srgb', [0, 0, 0]); gem = SL.get('sand_gemessen', {}).get('srgb', [0, 0, 0])
    z += ['', 'Färbung (daten/paria/boden_slot.py, Messwerte out/slot.json), Gelände: %s %s' % (SL['gelaende'].get('datei'), SL['gelaende'].get('hinweis', '')),
          '  Schichtfarben je 3-m-Höhenband aus besonnten Hängen 20 … 60° (Block karte), auf Wände ab 38° Neigung gelegt (verschattete ganz, besonnte zu 30 %).',
          '  Sohle des Slots (bis 40 m um die Achse aus gelaende/slot.json, unter Sohle + 2 m) und Sohle der Paria (bis 60 m um die Mittellinie aus RAHMEN.json,',
          '  unter Sohle + 1,5 m; im Utah-Teil ganz, über ± 15 m um die Naht ausgeblendet, im Arizona-Teil nur im Schatten des Luftbilds):',
          '  Waschsand sRGB %d/%d/%d (Rezept B5), Flecken ± 5 %% in 2 … 6 m,' % tuple(sand),
          '  an der Slot-Achse × 0,9. Zum Vergleich gemessen: besonnte Paria-Sohle im Arizona-Bild sRGB %d/%d/%d (%s Proben), wirkt neben dem Fels oliv.'
          % (*gem, de(SL.get('sand_gemessen', {}).get('proben', 0), 0))]
    for blk in ('karte', 'fein'):
        if blk in SL:
            e = SL[blk]
            z.append('  %s: Wände %s %% der Pixel (davon verschattet %s %%), Slot-Sohle %s m², Paria-Sohle Utah %s m², Arizona (Schatten) %s m², Restschwarz %s %%, Mittel sRGB %s'
                     % (blk, de(e['wand_anteil_prozent']), de(e['wand_verschattet_prozent']), de(e.get('slot_sohle_m2', 0), 0), de(e.get('paria_sohle_utah_m2', 0), 0),
                        de(e.get('paria_sohle_arizona_schatten_m2', 0), 0), de(e['restschwarz_prozent'], 3), '/'.join(de(c, 0) for c in e['mittel_rgb'])))
    z += ['', 'Nicht echt (gemalt oder ersetzt): alle entfernten Schatten (Farbe und Streuung aus der besonnten Umgebung), die Wandfarben (Schichtfarben),',
          '  die Sohle des Slots (Waschsand; der Slot ist im Gelände verbreitert: 2,5-fach, wo er höchstens 8 m breit ist, sonst auf höchstens 20 m) und der Paria',
          '  (Utah-Teil, Schatten im Arizona-Teil), Restschwarz unter 10 %',
          '  Helligkeit (aus der Umgebung gefüllt), die Farbe des Utah-Teils (auf Arizona abgeglichen) und der 1-m-Streifen um die Naht.', '',
          'Maske (daten/paria/boden_maske.py): überall 0, kein Weg, keine Wiese, kein Waldboden.', '',
          'Felsbild felswand.jpg (daten/paria/felswand.py), Poly Haven, CC0 1.0 (Lizenz je Bild auf seiner Seite geprüft):']
    for k in ('cliff_side', 'gravelly_sand'):
        e = LZ[k]; z.append('  %s „%s“ von %s, %s, %s m' % ('R, G:' if k == 'cliff_side' else 'B:   ', e['name'], ', '.join(e['autoren']), e['seite'], de(e['groesse_mm'][0] / 1000, 2)))
    z += ['Streubild Waldboden: „Forest Leaves 04“ von Rob Tuytel, Poly Haven, CC0 1.0 (aus assets/cinque/boden, siehe waldboden_quelle.txt).', '',
          'Dateien (assets/paria/boden, nur die des Bodens):']
    for n in sorted(os.listdir(B)):
        if n in ('hoehe.bin', 'gelaende.json'): continue                            # Baustein Gelände
        z.append('  %-22s %10d Byte  md5 %s' % (n, os.path.getsize(B + n), md5(B + n)))
    open(BOD + 'QUELLEN.txt', 'w', encoding='utf-8').write('\n'.join(z) + '\n')
    log('QUELLEN.txt', len(z), 'Zeilen')


if __name__ == '__main__':
    p = OUT + 'fertig.json'; info = json.load(open(p)) if os.path.exists(p) else {}
    if 'fein' in TEILE: info['fein'] = bild('fein', (2048, 4096), 88)
    if 'karte' in TEILE: info['karte'] = bild('karte', (2048, 2048), 86)
    if 'maske' in TEILE: info['maske'] = maske()
    if 'felswand' in TEILE: info['felswand'] = felswand()
    if 'rest' in TEILE:
        rest(info); quellen(info)
        G = json.load(open(OUT + 'slot.json'))['gelaende']
        open(BOD + 'FERTIG', 'w', encoding='utf-8').write('Boden Paria fertig, Stand %s, %s Uhr (Uhr des Mac mini). Gelände für die Färbung: %s (md5 %s).\n'
                                                          'Ändert sich das Gelände (dgm_fertig.tif, slot.json): boden_slot.py und boden_fertig.py neu laufen lassen.\n'
                                                          % (STAND, time.strftime('%H:%M'), G.get('datei'), G.get('md5')))
    info['stand'] = time.strftime('%Y-%m-%d %H:%M')
    json.dump(info, open(p, 'w'), ensure_ascii=False, indent=1)
    for k, v in info.items():
        if isinstance(v, dict) and 'grafikspeicher_mb' in v: log(k, v)
    log('FERTIG')
