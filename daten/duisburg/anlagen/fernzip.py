# Liest einzelne Dateien aus einer entfernten ZIP64-Datei (SLPK des NRW-3D-Mesh) über HTTP-Range, ohne die 136 GB zu laden.
# Aufruf als Modul: from fernzip import FernZip; z = FernZip(url, cache_ordner); z.lesen('3dSceneLayer.json.gz')
import gzip, hashlib, json, os, struct, sys, time, urllib.request

UA = 'drift-recherche/1.0'


class FernZip:
    def __init__(self, url, cache):
        self.url, self.cache = url, cache
        os.makedirs(cache, exist_ok=True)
        self.groesse = None
        self.index = None       # [(md5, offset)] aus @specialIndexFileHASH128@
        self.bytes_geholt = 0

    def range(self, a, b):
        """Bytes a..b (einschließlich) holen, mit Wiederholung."""
        for versuch in range(6):
            try:
                r = urllib.request.Request(self.url, headers={'User-Agent': UA, 'Range': f'bytes={a}-{b}'})
                with urllib.request.urlopen(r, timeout=120) as f:
                    d = f.read()
                    if f.status != 206:
                        raise IOError('kein 206: %s' % f.status)
                    cr = f.headers.get('Content-Range', '')
                    if self.groesse is None and '/' in cr:
                        self.groesse = int(cr.split('/')[-1])
                if len(d) != b - a + 1:
                    raise IOError('kurz %d statt %d' % (len(d), b - a + 1))
                self.bytes_geholt += len(d)
                return d
            except Exception as e:
                print('  Range', a, b, 'Fehler', e, '– neu', file=sys.stderr)
                time.sleep(2 + versuch * 3)
        raise IOError('Range %d-%d gescheitert' % (a, b))

    def ende(self):
        """ZIP64-Ende lesen: Lage und Größe des zentralen Verzeichnisses."""
        p = os.path.join(self.cache, 'ende.json')
        if os.path.exists(p):
            e = json.load(open(p))
            self.groesse = e['groesse']
            return e
        self.range(0, 0)
        n = self.groesse
        schwanz = self.range(n - 65536, n - 1)
        i = schwanz.rfind(b'PK\x05\x06')
        eocd = schwanz[i:i + 22]
        _, disk, cddisk, nd, ntot, cdsize, cdoff, kl = struct.unpack('<IHHHHIIH', eocd)
        j = schwanz.rfind(b'PK\x06\x07')
        e = {'groesse': n}
        if j >= 0:
            _, d, z64off, td = struct.unpack('<IIQI', schwanz[j:j + 20])
            r64 = self.range(z64off, z64off + 56 - 1)
            sig, size, vm, vn, dn, dcd, nd64, ntot64, cdsize64, cdoff64 = struct.unpack('<IQHHIIQQQQ', r64)
            e.update(eintraege=ntot64, cd_groesse=cdsize64, cd_lage=cdoff64, zip64=True)
        else:
            e.update(eintraege=ntot, cd_groesse=cdsize, cd_lage=cdoff, zip64=False)
        json.dump(e, open(p, 'w'))
        return e

    def letzte_eintraege(self, e, n_bytes=8192):
        """Die letzten Einträge des zentralen Verzeichnisses (dort steht meist @specialIndexFileHASH128@)."""
        a = e['cd_lage'] + e['cd_groesse'] - n_bytes
        d = self.range(a, e['cd_lage'] + e['cd_groesse'] - 1)
        aus, i = [], 0
        while True:
            i = d.find(b'PK\x01\x02', i)
            if i < 0 or i + 46 > len(d):
                break
            ein = self._cd_eintrag(d, i)
            if ein:
                aus.append(ein)
            i += 4
        return aus

    @staticmethod
    def _cd_eintrag(d, i):
        try:
            (sig, vm, vn, fl, meth, t, dt, crc, csz, usz, nl, xl, kl, dn, ia, ea, lho) = struct.unpack('<IHHHHHHIIIHHHHHII', d[i:i + 46])
        except struct.error:
            return None
        name = d[i + 46:i + 46 + nl]
        x = d[i + 46 + nl:i + 46 + nl + xl]
        j = 0
        while j + 4 <= len(x):
            hid, hl = struct.unpack('<HH', x[j:j + 4])
            if hid == 1:
                q = x[j + 4:j + 4 + hl]
                k = 0
                if usz == 0xFFFFFFFF: usz = struct.unpack('<Q', q[k:k + 8])[0]; k += 8
                if csz == 0xFFFFFFFF: csz = struct.unpack('<Q', q[k:k + 8])[0]; k += 8
                if lho == 0xFFFFFFFF: lho = struct.unpack('<Q', q[k:k + 8])[0]; k += 8
            j += 4 + hl
        return {'name': name.decode('utf-8', 'replace'), 'methode': meth, 'gepackt': csz, 'roh': usz, 'lage': lho}

    def datei_bei(self, lage, groesse_hint=None):
        """Lokalen Kopf bei lage lesen und die Daten liefern (Methode 0 = gespeichert, 8 = deflate)."""
        kopf = self.range(lage, lage + 30 + 512 - 1)
        sig, vn, fl, meth, t, dt, crc, csz, usz, nl, xl = struct.unpack('<IHHHHHIIIHH', kopf[:30])
        assert sig == 0x04034b50, 'kein lokaler Kopf'
        name = kopf[30:30 + nl].decode('utf-8', 'replace')
        x = kopf[30 + nl:30 + nl + xl]
        j = 0
        while j + 4 <= len(x):
            hid, hl = struct.unpack('<HH', x[j:j + 4])
            if hid == 1:
                q = x[j + 4:j + 4 + hl]; k = 0
                if usz == 0xFFFFFFFF: usz = struct.unpack('<Q', q[k:k + 8])[0]; k += 8
                if csz == 0xFFFFFFFF: csz = struct.unpack('<Q', q[k:k + 8])[0]; k += 8
            j += 4 + hl
        if csz == 0 and groesse_hint:
            csz = groesse_hint
        a = lage + 30 + nl + xl
        if a + csz - 1 < lage + len(kopf):
            daten = kopf[a - lage:a - lage + csz]
        else:
            daten = self.range(a, a + csz - 1)
        if meth == 8:
            import zlib
            daten = zlib.decompress(daten, -15)
        return name, daten

    def hashindex_laden(self, e, eintrag):
        p = os.path.join(self.cache, 'hashindex.bin')
        if not os.path.exists(p):
            _, d = self.datei_bei(eintrag['lage'], eintrag['gepackt'])
            open(p, 'wb').write(d)
        d = open(p, 'rb').read()
        n = len(d) // 24
        self.index = (d, n)
        return n

    def suchen(self, pfad):
        """Lage des lokalen Kopfs über den MD5-Hashindex (Pfad klein, mit /)."""
        d, n = self.index
        h = hashlib.md5(pfad.lower().replace('\\', '/').encode()).digest()
        lo, hi = 0, n - 1
        while lo <= hi:
            m = (lo + hi) // 2
            k = d[m * 24:m * 24 + 16]
            if k == h:
                return struct.unpack('<Q', d[m * 24 + 16:m * 24 + 24])[0]
            if k < h: lo = m + 1
            else: hi = m - 1
        return None

    def lesen(self, pfad, entpacken=True):
        c = os.path.join(self.cache, 'dateien', pfad)
        if os.path.exists(c):
            d = open(c, 'rb').read()
        else:
            if getattr(self, 'verz', None) is not None:
                if pfad not in self.verz:
                    return None
                lage, gr, meth = self.verz[pfad]
                _, d = self.datei_bei(lage, gr)
            else:
                lage = self.suchen(pfad)
                if lage is None:
                    return None
                _, d = self.datei_bei(lage)
            os.makedirs(os.path.dirname(c), exist_ok=True)
            open(c, 'wb').write(d)
        if entpacken and pfad.endswith('.gz'):
            d = gzip.decompress(d)
        return d


def verzeichnis_laden(z, e):
    """Ganzes zentrales Verzeichnis holen (einmal, ~91 MB) und als name -> (lage, gepackt) ablegen."""
    import pickle
    p = os.path.join(z.cache, 'verzeichnis.pkl')
    if os.path.exists(p):
        return pickle.load(open(p, 'rb'))
    roh = os.path.join(z.cache, 'cd.bin')
    if not os.path.exists(roh) or os.path.getsize(roh) != e['cd_groesse']:
        with open(roh, 'wb') as f:
            a, ende, S = e['cd_lage'], e['cd_lage'] + e['cd_groesse'], 8 << 20
            while a < ende:
                b = min(ende, a + S) - 1
                f.write(z.range(a, b))
                a = b + 1
    d = open(roh, 'rb').read()
    v, i = {}, 0
    while i + 46 <= len(d):
        if d[i:i + 4] != b'PK\x01\x02':
            break
        nl, xl, kl = struct.unpack('<HHH', d[i + 28:i + 34])
        x = FernZip._cd_eintrag(d, i)
        v[x['name']] = (x['lage'], x['gepackt'], x['methode'])
        i += 46 + nl + xl + kl
    pickle.dump(v, open(p, 'wb'))
    return v
