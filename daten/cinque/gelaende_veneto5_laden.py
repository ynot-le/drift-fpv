# Laedt das DTM 5 m der Region Venetien (aus LiDAR, harmonisiert, Flug 2021 fuer Cortina; IODL 2.0, Quelle "Regione del Veneto")
# ueber den IDT2-Downloader (Bereich "Modelli digitali" -> "DTM LIDAR 5M"): Liste der Kacheln der Provinz Belluno, dann je Kachel ein ZIP mit ESRI-ASCII.
# Kacheln 2 x 2 km in RDN2008 / Zone 12 (E-N) = EPSG:6876, Name 12_2K_<nr>. Die Nummern laufen zeilenweise von Nord nach Sued, innerhalb einer Zeile
# um 1 je 2 km nach Osten; die Zeilen sind verschieden lang (Provinzumriss). Darum: je Zeile eine Kachel raten, am Kopf (xllcenter/yllcenter) die
# wahre Lage lesen und die Nummer nachfuehren. Gespeichert wird jede Kachel unter ihrem Namen; index.json = {Name: [x, y]}.
# Aufruf: python -I gelaende_veneto5_laden.py <zielordner> <x0> <y0> <x1> <y1>  (EPSG:6876)
import http.cookiejar, io, json, os, sys, time, urllib.request, zipfile
ziel = sys.argv[1]; x0, y0, x1, y1 = map(float, sys.argv[2:6]); os.makedirs(ziel, exist_ok=True)
B = 'https://idt2.regione.veneto.it/idt'
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op.addheaders = [('User-Agent', 'drift-recherche/1.0'), ('X-Requested-With', 'XMLHttpRequest')]


def holen(url, zeit=180):
    for v in range(5):
        try: return op.open(url, timeout=zeit).read()
        except Exception as f: print('  Fehler', f, flush=True); time.sleep(5 + 15 * v)
    raise SystemExit('aufgegeben: ' + url)


holen(B + '/downloader/download')
liste = json.loads(holen(B + '/download/layerDownload/getDtmLidar5ByProvincia?idProvincia=025&formatoFile=ZIP'))['result']['data']
nr_id = {int(e['percorsoFile'].split('_')[-1]): e['idPol'] for e in liste}
ipfad = os.path.join(ziel, 'index.json')
index = json.load(open(ipfad)) if os.path.exists(ipfad) else {}
# schon vorhandene Dateien einlesen (Kopf)
for n in os.listdir(ziel):
    if n.endswith('.asc') and n[:-4] not in index:
        k = dict(l.split()[:2] for l in open(os.path.join(ziel, n), encoding='latin1').read(400).splitlines()[:6])
        index[n[:-4]] = [round(float(k['xllcenter']) - 2.5), round(float(k['yllcenter']) - 2.5)]
lage = {tuple(v): k for k, v in index.items()}


def laden(nr):
    name = '12_2K_%04d' % nr
    if name in index: return index[name]
    if nr not in nr_id: return None
    z = zipfile.ZipFile(io.BytesIO(holen(B + '/download/layerDownload/downloadDtmLidar5?dataDtmLidarId=' + nr_id[nr])))
    roh = z.read([n for n in z.namelist() if n.endswith('.asc')][0])
    k = dict(l.split()[:2] for l in roh[:400].decode('latin1').splitlines()[:6])
    xy = [round(float(k['xllcenter']) - 2.5), round(float(k['yllcenter']) - 2.5)]
    open(os.path.join(ziel, name + '.asc'), 'wb').write(roh); index[name] = xy; lage[tuple(xy)] = name
    json.dump(index, open(ipfad, 'w')); print(name, xy, flush=True); return xy


fehlt = []
for ky in range(int(y1 // 2000) * 2000, int(y0) - 1, -2000):          # Nord nach Sued
    # Zeilenversatz: aus einer schon bekannten Kachel der Zeile, sonst raten (rund 33 Nummern je Zeile)
    bek = [(v[0], int(k.split('_')[-1])) for k, v in index.items() if v[1] == ky]
    if bek: off = bek[0][1] - bek[0][0] // 2000
    else:
        off = 226 - 3002000 // 2000 - 33 * (ky - 5152000) // 2000
        for versuch in range(8):
            nr = off + int(x0 // 2000) + 2
            xy = laden(nr)
            if xy is None: off += 1; continue
            off += (int(x0 // 2000) + 2) - xy[0] // 2000
            if xy[1] != ky: off += 33 * (xy[1] - ky) // 2000; continue
            break
    for kx in range(int(x0 // 2000) * 2000, int(x1), 2000):
        if (kx, ky) in lage: continue
        xy = laden(off + kx // 2000)
        if xy != [kx, ky]: fehlt.append((kx, ky, xy))
print('fertig;', len(index), 'Kacheln; nicht gefunden:', fehlt, flush=True)
