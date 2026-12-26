#!/usr/bin/python3
"""Prüft tools/mac/start.py mit einer nachgebauten RC-N1 (virtueller Anschluss). Danach optional ein echter Flug im Browser.
python3 test/mac_start.py [--offen SEKUNDEN]   hält Server und Fernsteuerung für weitere Tests offen"""
import http.client, importlib.util, json, os, pathlib, re, select, subprocess, sys, threading, time, tty
W = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('start', W / 'tools/mac/start.py'); S = importlib.util.module_from_spec(spec); sys.dont_write_bytecode = True; spec.loader.exec_module(S)
fehler = []
def pruefe(name, gut, mehr=''):
    print(('ok     ' if gut else 'FEHLER ') + name + (f'  {mehr}' if mehr else '')); gut or fehler.append(name)

# 1. Pakete: bekannte Anfrage, Antwort, Müll dazwischen, zerteilte und beschädigte Pakete
pruefe('Anfrage gleicht dem bekannten RC-N1-Paket', S.anfrage(0x34EB).hex() == '550d04330a06eb344006017424', S.anfrage(0x34EB).hex())
def antwort(w, art=1):
    n, stellen = (38, (22, 19, 13, 16, 25)) if art == 1 else (23, (17, 15, 11, 13, 19)); f = bytearray(n - 2); f[0:3] = bytes([0x55, n, 4]); f[3] = S.kopf(f[:3]); f[4:11] = bytes([6, 10, 1, 0, 0xC0, 6, art])
    for s, x in zip(stellen, w): f[s:s + 2] = x.to_bytes(2, 'little')
    return bytes(f) + S.pruefsumme(f).to_bytes(2, 'little')
w = [1024, 1500, 700, 1684, 1024]; l = S.Leser(); p = antwort(w)
pruefe('Antwort mit 38 Byte', l.lies(p) == w); pruefe('Kurzform mit 23 Byte', l.lies(antwort(w, 5)) == w)
pruefe('Müll davor und zerteilt', l.lies(b'\x55\x00\xff\x55\xcc' + p[:20]) is None and l.lies(p[20:]) == w)
k = bytearray(p); k[20] ^= 1; pruefe('beschädigtes Paket wird verworfen', S.Leser().lies(bytes(k)) is None)
pruefe('unmögliche Werte werden verworfen', S.Leser().lies(antwort([0, 1024, 1024, 1024, 1024])) is None)
# 2. Nur DJI-Geräte ansprechen
baum = [{'IORegistryEntryChildren': [{'idVendor': 0x2CA3, 'IORegistryEntryChildren': [{'IORegistryEntryChildren': [{'IOCalloutDevice': '/dev/cu.usbmodemDJI1'}]}]}, {'idVendor': 0x2341, 'USB Product Name': 'Arduino', 'IORegistryEntryChildren': [{'IOCalloutDevice': '/dev/cu.usbmodemFREMD'}]}]}, {'IOCalloutDevice': '/dev/cu.Bluetooth-Incoming-Port'}]
pruefe('findet nur den DJI-Anschluss', S.anschluesse(baum) == ['/dev/cu.usbmodemDJI1'], S.anschluesse(baum)); pruefe('echter Gerätebaum lesbar, ohne RC-N1 leer', S.anschluesse() == [])
# 3. Ganze Kette: virtueller Anschluss -> start.py -> /input
herr, knecht = os.openpty(); tty.setraw(knecht); stick, an, fragen = [1024, 1024, 1024, 1024, 1024], [True], []
def rcn1():
    rest = b''
    while True:
        if select.select([herr], [], [], .5)[0]:
            rest += os.read(herr, 4096)
            while len(rest) >= 13: fragen.append(rest[:13]); rest = rest[13:]; an[0] and os.write(herr, antwort(stick))
threading.Thread(target=rcn1, daemon=True).start()
pr = subprocess.Popen([sys.executable, '-u', str(W / 'tools/mac/start.py'), '--port', os.ttyname(knecht), '--ohne-browser', '--http', '4176'], stdout=subprocess.PIPE, text=True); zeilen = []
threading.Thread(target=lambda: [zeilen.append(z.strip()) for z in pr.stdout], daemon=True).start()
try:
    t = time.time()
    while not any('127.0.0.1' in z for z in zeilen) and time.time() - t < 8: time.sleep(.05)
    port = int(re.search(r'127\.0\.0\.1:(\d+)', ' '.join(zeilen))[1]); c = http.client.HTTPConnection('127.0.0.1', port, timeout=5); c.request('GET', '/input'); r = c.getresponse()
    def lies(sek):
        aus, ende = [], time.time() + sek
        while time.time() < ende:
            z = r.readline()
            if z.startswith(b'data: '): aus.append(json.loads(z[6:]))
        return aus
    lies(2.2); a = lies(1); pruefe('Sticks kommen an', bool(a) and a[-1][0] == stick, a[-1]); pruefe('mindestens 45 Werte je Sekunde', len(a) >= 45, f'{len(a)} je s, Anzeige {a[-1][1]} Hz')
    stick[3] = 1684; pruefe('Ausschlag kommt an', lies(.3)[-1][0][3] == 1684); stick[3] = 1024
    an[0] = False; a = lies(1.6); pruefe('Abriss wird gemeldet', a[-1] is None); an[0] = True; a = lies(3.5); pruefe('verbindet sich von selbst neu', bool(a[-1]) and a[-1][0] == stick)
    pruefe('nur Lesebefehle gesendet', all(f[8:11] == b'\x40\x06\x01' and f[4:6] == b'\x0a\x06' for f in fragen), f'{len(fragen)} Anfragen')
    def hol(p): d = http.client.HTTPConnection('127.0.0.1', port, timeout=5); d.request('GET', p); x = d.getresponse(); return x.status, x.getheader('Content-Type'), x.read()
    pruefe('Seite wird geliefert', hol('/index.html?map=berlin')[0] == 200); pruefe('iPhone-Schalter entfernt, Bilder bleiben', hol('/local.js')[2].startswith(b'window.driftImages='))
    pruefe('kein Zugriff außerhalb des Spiels', hol('/../package.json')[0] == 404 and hol('/%2e%2e/package.json')[0] == 404)
    netz = subprocess.run(['lsof', '-nP', '-a', '-p', str(pr.pid), '-iTCP', '-sTCP:LISTEN'], capture_output=True, text=True).stdout; pruefe('nur an diesem Mac erreichbar', f'127.0.0.1:{port}' in netz and '*:' not in netz)
    if '--offen' in sys.argv:
        print('OFFEN', port, flush=True); ende = time.time() + float(sys.argv[sys.argv.index('--offen') + 1]); datei = pathlib.Path(os.environ.get('STICKS', '/nirgends'))
        while time.time() < ende:
            if datei.exists(): stick[:] = json.loads(datei.read_text())
            time.sleep(.1)
finally: pr.terminate()
print('\n'.join('   | ' + z for z in zeilen if z)); print('FEHLER: ' + ', '.join(fehler) if fehler else 'ALLES OK'); sys.exit(bool(fehler))
