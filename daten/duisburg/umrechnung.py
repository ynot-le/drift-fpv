# EPSG:25832 (ETRS89 / UTM 32N, Gitternord) <-> Spielkoordinaten der Karte 5 "Duisburg-Nord" (Landschaftspark, Huettenwerk Meiderich).
# x = E - 345860 (Ost), z = 5705560 - N (Sued), y = NHN - 26,8 (Gelaende am Hochofen 5 bei y ~ 0).
# Gitternord ohne Drehung, kein Massstab. Azimut im Spiel = Gitter-Azimut = geografischer Azimut + 1,737 Grad
# (Meridiankonvergenz -1,737 am Ursprung, Laenge 6,78 E gegen Mittelmeridian 9 E). Massstab 0,99989 wird nicht ausgeglichen.
# Rahmen fuer alle Bausteine: ~/drift/roh/duisburg/RAHMEN.json (Mac mini), Vertrag docs/VERTRAG-duisburg.md.
# Funktioniert mit Zahlen und mit numpy-Feldern.
E0, N0, H0 = 345860.0, 5705560.0, 26.8
KONV = 1.737                                              # Spiel-Azimut - geografischer Azimut (Grad)

KARTE = dict(x0=-1000, x1=1000, z0=-1000, z1=1000)       # fliegbar, Kartenrand
FEIN = dict(x0=-410, x1=590, z0=-690, z1=310)            # Luftbild 0,20 m (E 345450..346450, N 5705250..5706250)
RASTER = dict(x0=-1024, x1=1024, z0=-1024, z1=1024)      # Gelaende, Baeume, Luftbild karte, Maske


def spiel(E, N, H=H0):
    """EPSG:25832 (E, N) und NHN-Hoehe H -> Spielkoordinaten (x, y, z)."""
    return E - E0, H - H0, N0 - N


def utm(x, z, y=0.0):
    """Spielkoordinaten (x, z) und y -> (E, N, NHN)."""
    return x + E0, N0 - z, y + H0


if __name__ == '__main__':
    # Kontrollpunkt Hochofen 5 (Ursprung) und Kamin an der Kraftzentrale (DOM1-Spitze)
    x, y, z = spiel(345860.0, 5705560.0, 26.8)
    assert abs(x) < 1e-9 and abs(y) < 1e-9 and abs(z) < 1e-9
    x, y, z = spiel(345883.5, 5705512.5, 109.64)
    print('Kamin Kraftzentrale', round(x, 2), round(y, 2), round(z, 2))
    assert abs(x - 23.5) < 1e-6 and abs(z - 47.5) < 1e-6 and abs(y - 82.84) < 1e-6
    E, N, H = utm(x, z, y)
    assert abs(E - 345883.5) < 1e-6 and abs(N - 5705512.5) < 1e-6 and abs(H - 109.64) < 1e-6
    print('OK')
