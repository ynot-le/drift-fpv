# Laedt das LiDAR-DTM 1 m (MASE, Piano Straordinario di Telerilevamento 2009/2010, CC BY 4.0) fuer ein Laengen/Breiten-Rechteck.
# Weg wie die Web-App https://sim.mase.gov.it/pst/ (Konfiguration cdn/6/config.json): Kachelindex aus dem FeatureServer
# "Grigliato_lidar" (Ebene 2 = Griglia 1x1), dann Warenkorb mit hoechstens 20 Kacheln je Anfrage, warten, ZIP laden, GeoTIFF auspacken.
# Aufruf: python -I gelaende_pst_laden.py <zielordner> <lon0> <lat0> <lon1> <lat1> [ebene=dtm_1x1]
import json, os, sys, time, io, zipfile, urllib.request, urllib.parse

ziel, lon0, lat0, lon1, lat1 = sys.argv[1], *map(float, sys.argv[2:6])
ebene = sys.argv[6] if len(sys.argv) > 6 else 'dtm_1x1'
os.makedirs(ziel, exist_ok=True)
UA = {'User-Agent': 'drift-recherche/1.0'}
INDEX = 'https://gis.platform.sim.mase.gov.it/portalgis/rest/services/Hosted/Grigliato_lidar/FeatureServer/2/query'
BASIS = 'https://sim.mase.gov.it/core/api/esri/api/v1/downloads'


def holen(url, daten=None, kopf=None, zeit=120):
    for versuch in range(5):
        try:
            req = urllib.request.Request(url, data=daten, headers={**UA, **(kopf or {})})
            return urllib.request.urlopen(req, timeout=zeit).read()
        except Exception as f:
            print('  Fehler', type(f).__name__, f, '- neuer Versuch', versuch + 1, flush=True); time.sleep(5 + 10 * versuch)
    raise SystemExit('aufgegeben: ' + url)


q = {'where': '1=1', 'geometry': '%f,%f,%f,%f' % (lon0, lat0, lon1, lat1), 'geometryType': 'esriGeometryEnvelope', 'inSR': '4326',
     'spatialRel': 'esriSpatialRelIntersects', 'outFields': '*', 'returnGeometry': 'false', 'f': 'json', 'resultRecordCount': '2000'}
idx = json.loads(holen(INDEX + '?' + urllib.parse.urlencode(q)))
json.dump(idx, open(os.path.join(ziel, 'index.json'), 'w'))
kacheln = [f['attributes'] for f in idx.get('features', []) if f['attributes'].get('risoluzion') == 1]
print('Kacheln im Index', len(kacheln), flush=True)
vorhanden = set(os.listdir(ziel))
offen = [a for a in kacheln if not any(a['tavola'] in n for n in vorhanden)]
print('davon zu laden', len(offen), flush=True)
for i in range(0, len(offen), 20):
    teil = offen[i:i + 20]
    auftrag = {'canale': 'PST2', 'prodotto': 'LIDAR_2014', 'layer': ebene, 'metadataList': [],
               'tileList': [{'fid': str(a['fid']), 'tavola': a['tavola'], 'regione': a['regione'], 'contratto': str(a['contratto'])} for a in teil]}
    sid = json.loads(holen(BASIS, json.dumps(auftrag).encode(), {'Content-Type': 'application/json'}))['idSessione']
    for k in range(90):
        st = json.loads(holen(BASIS + '/' + sid, zeit=60))
        if st.get('status') == 'ready' and st.get('urls'): break
        time.sleep(8)
    for u in st.get('urls', []):
        weg = u.split('/api/v1/downloads/')[1]
        z = zipfile.ZipFile(io.BytesIO(holen(BASIS + '/' + weg, zeit=900)))
        for n in z.namelist():
            if n.lower().endswith(('.tif', '.tiff')):
                open(os.path.join(ziel, os.path.basename(n)), 'wb').write(z.read(n))
    print('Paket', i // 20 + 1, '/', (len(offen) + 19) // 20, st.get('status'), st.get('reason'), 'Dateien', len(os.listdir(ziel)), flush=True)
print('fertig', flush=True)
