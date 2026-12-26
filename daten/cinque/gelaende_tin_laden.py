# Laedt TINITALY 1.1 (INGV, 10 m, CC BY 4.0, Tarquini et al. 2023, doi:10.13127/tinitaly/1.1) per WCS 2.0.1 in Kacheln von 8 x 8 km, EPSG:32632.
# Aufruf: python -I gelaende_tin_laden.py <zielordner> <E0> <N0> <E1> <N1>   (Rechteck in UTM 32N, wird auf 8-km-Kacheln erweitert)
import os, sys, time, urllib.request
ziel = sys.argv[1]; E0, N0, E1, N1 = map(float, sys.argv[2:6]); os.makedirs(ziel, exist_ok=True)
URL = ('https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=TINItaly_1_1__tinitaly_dem'
       '&subset=E(%d,%d)&subset=N(%d,%d)&format=image/tiff')
K = 8000
for n in range(int(N0 // K) * K, int(N1), K):
    for e in range(int(E0 // K) * K, int(E1), K):
        datei = os.path.join(ziel, 'tin_%d_%d.tif' % (e // 1000, n // 1000))
        if os.path.exists(datei) and os.path.getsize(datei) > 10000: continue
        for versuch in range(5):
            try:
                d = urllib.request.urlopen(urllib.request.Request(URL % (e, e + K, n, n + K), headers={'User-Agent': 'drift-recherche/1.0'}), timeout=180).read()
                if d[:2] not in (b'II', b'MM'): raise ValueError('keine TIFF-Antwort: ' + d[:200].decode('latin1'))
                open(datei, 'wb').write(d); print(datei, len(d), flush=True); break
            except Exception as f:
                print('  Fehler', e, n, f, flush=True); time.sleep(5 + 10 * versuch)
print('fertig', flush=True)
