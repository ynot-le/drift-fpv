#!/usr/bin/python3
"""DRIFT am Mac: liefert das Spiel nur an diesen Rechner aus und reicht die Sticks der RC-N1 weiter.

Nur Python-Bordmittel. Von der Fernsteuerung werden ausschließlich Stickwerte gelesen (dieselbe
Anfrage wie in ios/StickDecoder.swift), es gehen keine Befehle an Drohne oder Kamera.

  start.py                        sucht die RC-N1 selbst und öffnet den Browser
  start.py --port /dev/cu.xyz     festen Anschluss benutzen
  start.py --ohne-browser         nur Server (für Tests)
"""
import argparse, glob, json, os, plistlib, select, subprocess, sys, termios, threading, time, tty
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

DJI = 0x2CA3
TYP = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
       '.woff2': 'font/woff2', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.glb': 'model/gltf-binary'}


def pruefsumme(daten, wert=0x3692, polynom=0x8408):
    for b in daten:
        wert ^= b
        for _ in range(8):
            wert = (wert >> 1) ^ (polynom if wert & 1 else 0)
    return wert


def kopf(daten):
    return pruefsumme(daten, 0x77, 0x8C) & 0xFF


def anfrage(nummer):
    d = bytes([0x55, 13, 4])
    d += bytes([kopf(d), 10, 6, nummer & 255, nummer >> 8, 0x40, 6, 1])
    return d + pruefsumme(d).to_bytes(2, 'little')


class Leser:
    """Wie StickDecoder.swift: nur vollständige Pakete mit richtiger Prüfsumme."""

    def __init__(self):
        self.puffer, self.pakete, self.stickpakete = bytearray(), 0, 0

    def lies(self, daten):
        self.puffer += daten
        p, i, neu = self.puffer, 0, None
        while i + 4 <= len(p):
            if p[i] != 0x55 or p[i + 2] >> 2 != 1 or kopf(p[i:i + 3]) != p[i + 3]:
                i += 1
                continue
            n = p[i + 1] + (p[i + 2] & 3) * 256
            if n < 13:
                i += 1
                continue
            if i + n > len(p):
                break
            if pruefsumme(p[i:i + n - 2]) != int.from_bytes(p[i + n - 2:i + n], 'little'):
                i += 1
                continue
            f, i = bytes(p[i:i + n]), i + n
            self.pakete += 1
            if f[9] != 6:
                continue
            if f[10] == 5 and n >= 23:
                stellen = (17, 15, 11, 13, 19)
            elif f[10] == 1 and n == 38:
                stellen = (22, 19, 13, 16, 25)
            else:
                continue
            w = [int.from_bytes(f[s:s + 2], 'little') for s in stellen]
            if not all(250 <= x <= 1800 for x in w[:4]):
                continue
            if not 250 <= w[4] <= 1800:
                w[4] = 1024
            self.stickpakete += 1
            neu = w
        del p[:i]
        return neu


def anschluesse(baum=None):
    """Serielle Anschlüsse, die an einem DJI-Gerät hängen. Fremde Geräte werden nie angesprochen."""
    if baum is None:
        try:
            roh = subprocess.run(['/usr/sbin/ioreg', '-a', '-l', '-r', '-t', '-c', 'IOSerialBSDClient'], capture_output=True, timeout=8).stdout
            baum = plistlib.loads(roh) if roh.strip() else []
        except Exception:
            baum = []
    gefunden = []

    def geh(knoten, dji):
        if isinstance(knoten, list):
            for k in knoten:
                geh(k, dji)
            return
        name = ' '.join(str(knoten.get(k, '')) for k in ('USB Vendor Name', 'USB Product Name', 'kUSBVendorString', 'kUSBProductString'))
        dji = dji or knoten.get('idVendor') == DJI or 'DJI' in name.upper()
        ort = knoten.get('IOCalloutDevice')
        if ort and dji and ort not in gefunden:
            gefunden.append(ort)
        geh(knoten.get('IORegistryEntryChildren', []), dji)

    geh(baum, False)
    return gefunden


class Fernsteuerung(threading.Thread):
    def __init__(self, fest=None):
        super().__init__(daemon=True)
        self.fest, self.bedingung, self.wert, self.hz, self.nummer, self.text = fest, threading.Condition(), None, 0, 0, ''

    def sagen(self, text):
        if text != self.text:
            self.text = text
            print('  ' + text, flush=True)

    def melden(self, wert, hz=0):
        with self.bedingung:
            self.wert, self.hz = wert, hz
            self.nummer += 1
            self.bedingung.notify_all()

    def run(self):
        while True:
            orte = [self.fest] if self.fest else anschluesse()
            if not orte:
                self.sagen('Warte auf die RC-N1: einschalten und mit dem USB-C-Anschluss unten am Gerät an den Mac stecken. Oder einen PS5-Controller verbinden und im Spiel Kreuz drücken.')
            for ort in orte:
                try:
                    self.verbinden(ort)
                except OSError as f:
                    self.sagen(f'{ort}: {f.strerror or f}. Läuft DJI Assistant? Dann bitte schließen.')
            time.sleep(1)

    def verbinden(self, ort):
        fd = os.open(ort, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            tty.setraw(fd)
            a = termios.tcgetattr(fd)
            a[2] |= termios.CLOCAL | termios.CREAD
            a[4] = a[5] = termios.B115200
            termios.tcsetattr(fd, termios.TCSANOW, a)
            leser, nummer, start, zuletzt, marke, zahl, hz = Leser(), 0, time.monotonic(), 0.0, time.monotonic(), 0, 0
            naechste = start
            while True:
                jetzt = time.monotonic()
                if jetzt >= naechste:
                    nummer = (nummer + 1) & 0xFFFF
                    try:
                        os.write(fd, anfrage(nummer))
                    except BlockingIOError:
                        pass
                    naechste = max(naechste + 1 / 60, jetzt)
                bereit, _, _ = select.select([fd], [], [], max(0, naechste - time.monotonic()))
                if bereit:
                    try:
                        daten = os.read(fd, 4096)
                    except BlockingIOError:
                        continue
                    if not daten:
                        raise OSError(0, 'Verbindung getrennt')
                    w = leser.lies(daten)
                    if w:
                        zuletzt, zahl = time.monotonic(), zahl + 1
                        self.sagen(f'RC-N1 verbunden ({ort}).')
                        self.melden(w, hz)
                jetzt = time.monotonic()
                if jetzt - marke >= 1:
                    hz, zahl, marke = round(zahl / (jetzt - marke)), 0, jetzt
                if zuletzt and jetzt - zuletzt > 1:
                    return self.sagen('Signal der RC-N1 unterbrochen, verbinde neu.')
                if not zuletzt and jetzt - start > 3:
                    return self.sagen(f'{ort} antwortet nicht mit Stickwerten ({leser.pakete} andere Pakete). RC-N1 eingeschaltet?')
        finally:
            os.close(fd)
            self.melden(None)


def bedienung(ordner, rc):
    class Bedienung(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *_):
            pass

        def do_GET(self):
            pfad = unquote(self.path.split('?')[0])
            try:
                self.sticks() if pfad == '/input' else self.datei(pfad)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        def sticks(self):
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.close_connection, gesehen = True, -1
            while True:
                with rc.bedingung:
                    rc.bedingung.wait_for(lambda: rc.nummer != gesehen, 1)
                    gesehen, wert, hz = rc.nummer, rc.wert, rc.hz
                self.wfile.write(b'data: ' + json.dumps([wert, hz] if wert else None).encode() + b'\n\n')
                self.wfile.flush()

        def datei(self, pfad):
            ziel = (ordner / pfad.lstrip('/')).resolve()
            if ziel.is_dir():
                ziel = ziel / 'index.html'
            if ordner not in ziel.parents or not ziel.is_file():
                self.send_response(404)
                self.send_header('Content-Length', '0')
                return self.end_headers()
            daten = ziel.read_bytes()
            if ziel.name == 'local.js':   # Schalter der iPhone-App entfernen: am Mac kommen die Sticks über /input
                daten = daten.replace(b'window.driftApp=true;', b'', 1)
            self.send_response(200)
            self.send_header('Content-Type', TYP.get(ziel.suffix, 'application/octet-stream'))
            self.send_header('Content-Length', str(len(daten)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(daten)

    return Bedienung


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--port')
    a.add_argument('--ohne-browser', action='store_true')
    a.add_argument('--http', type=int, default=4175)
    a.add_argument('--spiel')
    o = a.parse_args()
    hier = Path(__file__).resolve().parent
    ordner = next((p.resolve() for p in ([Path(o.spiel)] if o.spiel else [hier / 'spiel', hier.parent.parent / 'site-mac']) if (p / 'index.html').is_file()), None)
    if not ordner:
        sys.exit('Das Spiel fehlt. Im Projektordner einmal „npm run build:mac“ ausführen.')
    rc = Fernsteuerung(o.port)
    server = None
    for nr in [o.http] + [0]:
        try:
            server = ThreadingHTTPServer(('127.0.0.1', nr), bedienung(ordner, rc))
            break
        except OSError:
            continue
    server.daemon_threads = True
    adresse = f'http://127.0.0.1:{server.server_address[1]}/index.html?map=berlin'
    print(f'\nDRIFT läuft: {adresse}\nDieses Fenster offen lassen. Beenden mit ctrl + C.\n', flush=True)
    rc.start()
    if not o.ohne_browser:
        chrome = '/Applications/Google Chrome.app'
        subprocess.run(['open', *(['-a', chrome] if os.path.isdir(chrome) else []), adresse])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nBeendet.')


if __name__ == '__main__':
    main()
