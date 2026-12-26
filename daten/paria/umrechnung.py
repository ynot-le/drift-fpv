# EPSG:6341 (NAD83(2011) / UTM 12N, Gitternord) <-> Spielkoordinaten der Karte 6 „Paria Canyon“ (Probe).
# x = E − E0 (Ost), z = N0 − N (Süd), y = H − H0 (H = Höhe über NAVD88 in m, orthometrisch wie USGS 3DEP).
# Gitternord ohne Drehung, kein Maßstab. Meridiankonvergenz am Ursprung KONVERGENZ (pyproj, Vorzeichen wie Cinque):
# Gitter-Azimut = wahrer Azimut − KONVERGENZ. Paria liegt westlich des Mittelmeridians 111° W, KONVERGENZ ist negativ (−0,52°):
# wahr Nord zeigt im Spiel auf Gitter-Azimut +0,52°.
# Azimut im Spiel = Gitter-Azimut (Grad von Nord im Uhrzeigersinn, Nord = −z). Funktioniert mit Zahlen und mit numpy-Feldern.
# Die Rahmenwerte stehen in RAHMEN.json neben diesem Skript (geschrieben von rahmen.py, Kopie von ~/drift/roh/paria/RAHMEN.json).
# USGS 3DEP und NAIP tragen in ihren GeoTIFFs „NAD83 / UTM 12N“ (EPSG:26912); laut 3DEP-Index sind beide Messprojekte in EPSG:6341.
# Die Zahlen werden unverändert übernommen (keine Datumsverschiebung, vom Höhendienst genauso gehandhabt, Prüfung 26.12.2026).
import json, math, os

_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'RAHMEN.json')
if not os.path.exists(_DATEI):
    raise SystemExit('RAHMEN.json fehlt neben umrechnung.py (%s); erst rahmen.py laufen lassen und die Datei daneben legen' % _DATEI)
with open(_DATEI, encoding='utf-8') as _f:
    _R = json.load(_f)
E0, N0 = float(_R['ursprung']['E0']), float(_R['ursprung']['N0'])
H0 = None if _R['ursprung'].get('H0') is None else float(_R['ursprung']['H0'])   # im ersten Lauf von rahmen.py noch offen
KONVERGENZ = float(_R['konvergenz_grad'])                                        # Grad, wahr -> Gitter: minus
RASTER = {k: _R['raster'][k] for k in ('x0', 'x1', 'z0', 'z1')}                  # grober Block 2 m (hoehe.bin Block 1), Bodenbild „karte“
FEIN = {k: _R['fein'][k] for k in ('x0', 'x1', 'z0', 'z1')}                      # feiner Block 1 m (hoehe.bin Block 2), feine Bodenbilder
KARTE = {k: _R['rechteck'][k] for k in ('x0', 'x1', 'z0', 'z1')}                 # fliegbar, Kartenrand
CRS = _R['crs']


def spiel(E, N, H=None):
    """EPSG:6341 (E, N) und Höhe H über NAVD88 -> Spielkoordinaten (x, y, z). Ohne H ist y = None."""
    if H is None:
        return E - E0, None, N0 - N
    if H0 is None:
        raise SystemExit('H0 steht noch nicht in RAHMEN.json (rahmen.py mit Höhen laufen lassen)')
    return E - E0, H - H0, N0 - N


def utm(x, z, y=None):
    """Spielkoordinaten (x, z) und y -> (E, N, H); ohne y ist H = None."""
    if y is None:
        return x + E0, N0 - z, None
    if H0 is None:
        raise SystemExit('H0 steht noch nicht in RAHMEN.json')
    return x + E0, N0 - z, y + H0


def gitter_azimut(wahr):
    """Wahrer Azimut (Grad) -> Azimut im Spiel (Gitter-Azimut)."""
    return (wahr - KONVERGENZ) % 360.0


def wahrer_azimut(gitter):
    """Azimut im Spiel (Gitter-Azimut, Grad) -> wahrer Azimut."""
    return (gitter + KONVERGENZ) % 360.0


def kurs(von, nach):
    """Azimut im Spiel von (x, z) nach (x, z) in Grad (Nord = −z, Ost = +x)."""
    return math.degrees(math.atan2(nach[0] - von[0], -(nach[1] - von[1]))) % 360.0


_T = {}


def aus_lonlat(lon, lat, H=None):
    """Länge/Breite (WGS 84 bzw. NAD83(2011), Unterschied hier rund 1 m) -> Spielkoordinaten (x, y, z)."""
    if 'hin' not in _T:
        from pyproj import Transformer
        _T['hin'] = Transformer.from_crs(4326, 6341, always_xy=True)
    E, N = _T['hin'].transform(lon, lat)
    return spiel(E, N, H)


def nach_lonlat(x, z):
    """Spielkoordinaten (x, z) -> (Länge, Breite)."""
    if 'her' not in _T:
        from pyproj import Transformer
        _T['her'] = Transformer.from_crs(6341, 4326, always_xy=True)
    E, N, _ = utm(x, z)
    return _T['her'].transform(E, N)


if __name__ == '__main__':
    m = _R['muendung']
    E, N, _ = utm(m['x'], m['z'])
    x, _, z = spiel(E, N)
    assert abs(x - m['x']) < 1e-9 and abs(z - m['z']) < 1e-9
    if H0 is not None:
        x, y, z = spiel(E, N, H0 + 12.5)
        assert abs(y - 12.5) < 1e-9
        assert abs(utm(x, z, y)[2] - (H0 + 12.5)) < 1e-9
    # OSM-Knoten der Mündung (5600433672, 37,0015701° N, 111,8659052° W) muss nahe der Mündung liegen
    x, _, z = aus_lonlat(-111.8659052, 37.0015701)
    assert math.hypot(x - m['x'], z - m['z']) < 80, (x, z, m)
    assert abs(gitter_azimut(wahrer_azimut(123.4)) - 123.4) < 1e-9
    assert abs(gitter_azimut(0.0) - (-KONVERGENZ % 360)) < 1e-9
    print('OK', CRS, 'E0', E0, 'N0', N0, 'H0', H0, 'Konvergenz', KONVERGENZ, 'OSM-Mündung', round(x, 1), round(z, 1), 'Mündung', m['x'], m['z'])
