# EPSG:32632 (WGS 84 / UTM 32N, Gitternord) <-> Spielkoordinaten der Karte 0 "Cinque Torri".
# x = E - 732600 (Ost), z = 5154900 - N (Sued), y = H - 2100 (H = Hoehe ueber Meer, orthometrisch).
# Gitternord ohne Drehung, kein Massstab. Meridiankonvergenz am Ursprung +2,20 Grad: Gitter-Azimut = wahrer Azimut - 2,20 Grad.
# Massstab der Abbildung 1,000265 (2,7 cm je 100 m zu lang, im Spiel unsichtbar).
# Azimut im Spiel = Gitter-Azimut (Grad von Nord im Uhrzeigersinn). Funktioniert mit Zahlen und mit numpy-Feldern.
E0, N0, H0 = 732600.0, 5154900.0, 2100.0
KONVERGENZ = 2.20                                        # Grad, wahr -> Gitter: minus

RASTER = dict(x0=-2560, x1=2560, z0=-2560, z1=2560)    # Gelaende (2 m), Baeume, Bodenbild "karte", Maske
FEIN = dict(x0=0, x1=2560, z0=-1024, z1=1024)          # Gelaende 1 m um die Tuerme, feine Bodenbilder
KARTE = dict(x0=-2450, x1=2450, z0=-1950, z1=2450)     # fliegbar, Kartenrand (Lagazuoi bleibt Kulisse)


def spiel(E, N, H=H0):
    """EPSG:32632 (E, N) und Hoehe H ueber Meer -> Spielkoordinaten (x, y, z)."""
    return E - E0, H - H0, N0 - N


def utm(x, z, y=0.0):
    """Spielkoordinaten (x, z) und y -> (E, N, H)."""
    return x + E0, N0 - z, y + H0


def gitter_azimut(wahr):
    """Wahrer Azimut (Grad) -> Azimut im Spiel."""
    return (wahr - KONVERGENZ) % 360.0


if __name__ == '__main__':
    x, y, z = spiel(734130.9, 5155137.6, 2361.7)          # Torre Grande (OSM-Knoten 899332740, Hoehe PST-DTM)
    assert abs(x - 1530.9) < 1e-6 and abs(z + 237.6) < 1e-6 and abs(y - 261.7) < 1e-6
    E, N, H = utm(x, z, y)
    assert abs(E - 734130.9) < 1e-6 and abs(N - 5155137.6) < 1e-6 and abs(H - 2361.7) < 1e-6
    print('OK', round(x, 1), round(y, 1), round(z, 1))
