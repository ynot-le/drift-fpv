# EPSG:25833 (ETRS89 / UTM 33N, Gitternord) <-> Spielkoordinaten der Karte 2 "Teufelsberg".
# x = E - 380600 (Ost), z = 5817750 - N (Sued), y = NHN - 30,6 (Teufelssee bei y = 0).
# Gitternord ohne Drehung, kein Massstab (Abweichung zu geografisch Nord 1,4 Grad, im Spiel unsichtbar).
# Azimut im Spiel = Gitter-Azimut (Grad von Nord im Uhrzeigersinn).
# Funktioniert mit Zahlen und mit numpy-Feldern.
E0, N0, H0 = 380600.0, 5817750.0, 30.6

KARTE = dict(x0=-900, x1=900, z0=-950, z1=950)        # fliegbar, Kartenrand
FEIN = dict(x0=-370, x1=630, z0=-700, z1=300)         # Luftbild 0,20 m
RASTER = dict(x0=-1024, x1=1024, z0=-1024, z1=1024)   # Gelaende, Baeume, Luftbild karte


def spiel(E, N, H=H0):
    """EPSG:25833 (E, N) und NHN-Hoehe H -> Spielkoordinaten (x, y, z)."""
    return E - E0, H - H0, N0 - N


def utm(x, z, y=0.0):
    """Spielkoordinaten (x, z) und y -> (E, N, NHN)."""
    return x + E0, N0 - z, y + H0


if __name__ == '__main__':
    # Kontrollpunkt Radomturm (Kugelmitte aus der Laser-Messung, Entwurf 22.12.)
    x, y, z = spiel(380561.3, 5817885.5, 164.0)
    print('Radomturm', round(x, 2), round(y, 2), round(z, 2))
    assert abs(x + 38.7) < 1e-6 and abs(z + 135.5) < 1e-6 and abs(y - 133.4) < 1e-6
    E, N, H = utm(x, z, y)
    assert abs(E - 380561.3) < 1e-6 and abs(N - 5817885.5) < 1e-6 and abs(H - 164.0) < 1e-6
    # Fernsehturm laut Vertrag: E 392081,1 / N 5820156,2 -> x 11481,1, z -2406,2
    x, y, z = spiel(392081.1, 5820156.2)
    assert abs(x - 11481.1) < 1e-6 and abs(z + 2406.2) < 1e-6
    print('OK')
