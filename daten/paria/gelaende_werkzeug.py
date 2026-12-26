# Gemeinsame Helfer für rahmen.py und hoehen_pruefen.py (Probe „Paria Canyon“, Karte 6):
# Höhenblöcke lesen und abtasten, Linien verdichten und glätten, Querprofile und Breiten über der Sohle.
# Spielkoordinaten: x = E − E0, z = N0 − N (RAHMEN.json); Höhen hier als H über NAVD88 (nicht y).
import os
import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates


class Gelaende:
    """Beide Höhenblöcke (dl/hoehen/dgm_grob_2m.tif, dgm_fein_1m.tif) im Rahmen-Gitter; NaN = keine Daten."""

    def __init__(self, roh, R):
        import rasterio
        self.R = R
        with rasterio.open(os.path.join(roh, 'dl', 'hoehen', 'dgm_grob_2m.tif')) as d: self.grob = d.read(1).astype('float64')
        with rasterio.open(os.path.join(roh, 'dl', 'hoehen', 'dgm_fein_1m.tif')) as d: self.fein = d.read(1).astype('float64')
        self.r, self.f = R['raster'], R['fein']
        for a, b in ((self.grob, self.r), (self.fein, self.f)):
            soll = (int(round((b['z1'] - b['z0']) / b['schritt'])) + 1, int(round((b['x1'] - b['x0']) / b['schritt'])) + 1)
            if a.shape != soll: raise SystemExit('Höhenblock %s statt %s' % (a.shape, soll))

    def hoehe(self, x, z, nur_grob=False):
        """Bilinear abgetastete Höhe H an (x, z); im Feinbereich (mit 1 m Abstand zum Rand) aus dem feinen Block, sonst aus dem groben."""
        x = np.asarray(x, float); z = np.asarray(z, float); x, z = np.broadcast_arrays(x, z)
        out = np.full(x.shape, np.nan)
        f, r = self.f, self.r
        inn = np.zeros(x.shape, bool) if nur_grob else (x >= f['x0'] + 1) & (x <= f['x1'] - 1) & (z >= f['z0'] + 1) & (z <= f['z1'] - 1)
        if inn.any():
            out[inn] = map_coordinates(self.fein, [(z[inn] - f['z0']) / f['schritt'], (x[inn] - f['x0']) / f['schritt']], order=1, mode='constant', cval=np.nan)
        aus = ~inn
        if aus.any():
            out[aus] = map_coordinates(self.grob, [(z[aus] - r['z0']) / r['schritt'], (x[aus] - r['x0']) / r['schritt']], order=1, mode='constant', cval=np.nan)
        return out


def stationen(P):
    """Bogenlänge entlang der Linie P (n × 2) ab dem ersten Punkt."""
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def verdichten(P, s, schritt=2.0, von=None, bis=None):
    """Linie P mit Stationen s auf Stationen k · schritt (ganze Vielfache) zwischen von und bis umlegen (linear)."""
    a = s[0] if von is None else max(von, s[0]); b = s[-1] if bis is None else min(bis, s[-1])
    k = np.arange(np.ceil(a / schritt - 1e-9), np.floor(b / schritt + 1e-9) + 1) * schritt
    return np.c_[np.interp(k, s, P[:, 0]), np.interp(k, s, P[:, 1])], k


def glaetten(P, sigma_m, schritt):
    """Gauß-Glättung entlang der Linie (gleichabständige Punkte), Endpunkte bleiben fest."""
    if sigma_m <= 0 or len(P) < 5: return P.copy()
    Q = np.c_[gaussian_filter1d(P[:, 0], sigma_m / schritt, mode='nearest'), gaussian_filter1d(P[:, 1], sigma_m / schritt, mode='nearest')]
    Q[0], Q[-1] = P[0], P[-1]
    return Q


def normalen(P):
    """Einheitsnormalen (nach links in Laufrichtung, x/z-Ebene) aus zentralen Differenzen."""
    t = np.gradient(P, axis=0); t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    return np.c_[t[:, 1], -t[:, 0]]


def profile(gel, P, Nrm, halb, du, nur_grob=False):
    """Querprofile: Höhe an P + u · N für u = −halb … halb (Schritt du). Rückgabe u (m) und H (Punkte × u)."""
    u = np.arange(-halb, halb + du / 2, du)
    X = P[:, 0, None] + u[None, :] * Nrm[:, 0, None]; Z = P[:, 1, None] + u[None, :] * Nrm[:, 1, None]
    return u, gel.hoehe(X, Z, nur_grob=nur_grob)


def band(u, p, mitte_max, ueber):
    """Sohle eines Querprofils p(u): tiefster Punkt innerhalb |u| ≤ mitte_max, dann das zusammenhängende Band unter Sohle + ueber
    (Ränder linear zwischen den Abtastpunkten). Rückgabe (sohle, u_sohle, u_links, u_rechts); Rand None, wenn das Band das Profilende erreicht."""
    m = np.abs(u) <= mitte_max
    if not np.isfinite(p[m]).any(): return None
    i = np.where(m)[0][np.nanargmin(p[m])]; s = p[i]; g = s + ueber
    j = i
    while j > 0 and np.isfinite(p[j - 1]) and p[j - 1] < g: j -= 1
    links = None if j == 0 or not np.isfinite(p[j - 1]) else u[j] - (g - p[j]) / (p[j - 1] - p[j]) * (u[j] - u[j - 1])
    k = i
    while k < len(p) - 1 and np.isfinite(p[k + 1]) and p[k + 1] < g: k += 1
    rechts = None if k == len(p) - 1 or not np.isfinite(p[k + 1]) else u[k] + (g - p[k]) / (p[k + 1] - p[k]) * (u[k + 1] - u[k])
    return s, u[i], links, rechts


def breite(u, p, mitte_max, ueber):
    """Breite des Bands über der Sohle (m) oder None (offen bis zum Profilende)."""
    b = band(u, p, mitte_max, ueber)
    if b is None or b[2] is None or b[3] is None: return None
    return b[3] - b[2]


def sohle_bruecken(s, sohle, fenster_m=100.0, schwelle=3.0):
    """Scheinbare Sohle über der Umgebung, etwa wo das DGM einen engen Slot in halber Höhe überbrückt (Lidar erreicht den Grund nicht):
    Hüllkurve = 25-%-Quantil der Sohle in ±fenster_m/2; Stellen mit Sohle − Hüllkurve > schwelle werden zu Abschnitten zusammengefasst.
    Rückgabe (huelle, [(von_m, bis_m, hoechstens_ueber_huelle_m), …])."""
    s = np.asarray(s, float); sohle = np.asarray(sohle, float); n = len(s)
    h = max(1, int(round(fenster_m / 2 / np.median(np.diff(s)))))
    huelle = np.array([np.nanpercentile(sohle[max(0, i - h):i + h + 1], 25) for i in range(n)])
    ueber = sohle - huelle; m = np.nan_to_num(ueber, nan=0.0) > schwelle
    teile = []; i = 0
    while i < n:
        if m[i]:
            j = i
            while j + 1 < n and m[j + 1]: j += 1
            teile.append((float(s[i]), float(s[j]), float(np.nanmax(ueber[i:j + 1])))); i = j + 1
        else:
            i += 1
    return huelle, teile
