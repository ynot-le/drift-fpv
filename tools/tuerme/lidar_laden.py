# Lädt LiDAR-Kacheln (MASE PST, CC BY 4.0) für die Türme: DTM und DSM First/Last 1 m, anonym über die API der Web-App.
# Aufruf: python -I lidar_laden.py <zielordner> <layer> <lon0,lat0,lon1,lat1>     layer z. B. dtm_1x1, dsm_first_1x1, dsm_last_1x1
# Vorbild: Recherche 22.12. (pst_bulk.py). Kachelindex aus Grigliato_lidar/FeatureServer/2.
import json, sys, time, urllib.request, urllib.parse, zipfile, io, os
ziel, layer, box = sys.argv[1], sys.argv[2], sys.argv[3]
UA = {'User-Agent': 'drift-recherche/1.0'}
os.makedirs(ziel, exist_ok=True)
idx = 'https://gis.platform.sim.mase.gov.it/portalgis/rest/services/Hosted/Grigliato_lidar/FeatureServer/2/query'
q = urllib.parse.urlencode({'geometry': box, 'geometryType': 'esriGeometryEnvelope', 'inSR': '4326', 'spatialRel': 'esriSpatialRelIntersects',
                           'outFields': '*', 'returnGeometry': 'false', 'f': 'json'})
r = json.load(urllib.request.urlopen(urllib.request.Request(idx + '?' + q, headers=UA), timeout=60))
kacheln = [f['attributes'] for f in r.get('features', [])]
for a in kacheln: print({k: a[k] for k in a if k in ('fid', 'tavola', 'regione', 'contratto', 'risoluzion')})
kacheln = [a for a in kacheln if a.get('risoluzion') == 1]
base = 'https://sim.mase.gov.it/core/api/esri/api/v1/downloads'
payload = {'canale': 'PST2', 'prodotto': 'LIDAR_2014', 'layer': layer,
           'tileList': [{'fid': str(a['fid']), 'tavola': a['tavola'], 'regione': a['regione'], 'contratto': str(a['contratto'])} for a in kacheln], 'metadataList': []}
req = urllib.request.Request(base, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', **UA})
sid = json.load(urllib.request.urlopen(req, timeout=120))['idSessione']
for k in range(60):
    st = json.load(urllib.request.urlopen(urllib.request.Request(f'{base}/{sid}', headers=UA), timeout=60))
    if st.get('status') == 'ready' and st.get('urls'): break
    time.sleep(10)
print('Status', st.get('status'), st.get('reason'))
for u in st.get('urls', []):
    pfad = u.split('/api/v1/downloads/')[1]
    daten = urllib.request.urlopen(urllib.request.Request(f'{base}/{pfad}', headers=UA), timeout=600).read()
    z = zipfile.ZipFile(io.BytesIO(daten))
    for nm in z.namelist():
        if nm.lower().endswith(('.tif', '.tiff')):
            n = os.path.join(ziel, layer + '_' + os.path.basename(nm))
            open(n, 'wb').write(z.read(nm)); print('geschrieben', n)
