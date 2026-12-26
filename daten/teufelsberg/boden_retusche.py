# Retusche der Luftbilder: Radome West und Ost auf dem Hauptbau.
# Im TrueDOP 2025 liegen die hellen Kuppeln West und Ost 2,5 bis 3,7 m nach Suedost versetzt und gestreckt (Kantenvergleich in
# boden_kontrolle.py); Laser-DOM1 und bDOM bestaetigen die Kugelmitten aus zwischen/kuppeln.json auf 0,3 m. Im Spiel steht das
# 3D-Radom an der gemessenen Stelle; ohne Retusche bliebe daneben eine weisse Sichel auf dem Dach, und durch die zerrissenen
# Bahnen saehe man auf der Kappe (Dachflaeche unter der Kuppel, Textur aus dem Luftbild) das Kuppeldach von oben.
# Darum wird die Flaeche beider Kuppeln (gemessene Lage und Lage im Bild, je + 0,5 m) innerhalb des Dachumrisses (LoD2, 0,4 m
# Abstand zur Dachkante) aus dem umgebenden Dach aufgefuellt: normierte Faltung nur ueber Dachbildpunkte ausserhalb der Kuppeln
# (oertliche Dachfarbe), dazu feines Helligkeitskorn in der Staerke des Dachs.
# Turm-, Britischer und kleiner Radom liegen auf 0,3 bzw. 1,2 m richtig und bleiben unveraendert.
# Nicht echt: die aufgefuellte Dachflaeche (zusammen rund 500 m2).
import os, json, math, numpy as np
from scipy.ndimage import gaussian_filter, binary_dilation
from rasterio.features import rasterize
from affine import Affine
from shapely.geometry import Point
from umrechnung import spiel
KUP = json.load(open(os.path.expanduser('~/drift/teufelsberg/zwischen/kuppeln.json')))
# Lage der Kuppeln im Luftbild (Kreis an den Bildkanten, boden_kontrolle.py lage, 0,2-m-Bild ohne Retusche)
IM_BILD = {'west': (-47.42, -116.43, 9.14), 'ost': (-16.54, -136.42, 9.35)}
_dach = None


def dach():
    """Dachumriss des Hauptbaus (Vereinigung aller LoD2-Dachflaechen des Gebaeudes mit den Kuppeln West/Ost)."""
    global _dach
    if _dach is None:
        from boden_kontrolle import dachumrisse
        k = KUP['west']; wx, _, wz = spiel(k['E'], k['N'], 0)
        geb = dachumrisse(box=(-160, 110, -260, 20))
        _dach = next(g for g in geb.values() if g.buffer(1).contains(Point(wx, wz)))
    return _dach


def retusche(bild, x0, z0, px, rand=.5, seed=7):
    """bild: uint8 H x W x 3, erste Zeile = z0, px Meter je Bildpunkt. Aendert bild an Ort und Stelle, gibt die Maske zurueck."""
    H, W = bild.shape[:2]; rng = np.random.default_rng(seed); gesamt = np.zeros((H, W), bool)
    D = dach(); innen = D.buffer(-.4)
    for name, (bx, bz, br) in IM_BILD.items():
        k = KUP[name]; cx, _, cz = spiel(k['E'], k['N'], 0); r = k['radius']
        w = max(r, br) + 7
        i0, i1 = int((min(cx, bx) - w - x0) / px), int(math.ceil((max(cx, bx) + w - x0) / px))
        j0, j1 = int((min(cz, bz) - w - z0) / px), int(math.ceil((max(cz, bz) + w - z0) / px))
        if i1 <= 0 or j1 <= 0 or i0 >= W or j0 >= H: continue
        i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, W), min(j1, H)
        jj, ii = np.mgrid[j0:j1, i0:i1]; X = x0 + (ii + .5) * px; Z = z0 + (jj + .5) * px
        kreis = (np.hypot(X - cx, Z - cz) < r + rand) | (np.hypot(X - bx, Z - bz) < br + rand)
        tr = Affine(px, 0, x0 + i0 * px, 0, px, z0 + j0 * px)
        auf_dach = rasterize([(innen, 1)], (j1 - j0, i1 - i0), transform=tr, fill=0, dtype='uint8').astype(bool)
        m = kreis & auf_dach
        teil = bild[j0:j1, i0:i1].astype(np.float32) / 255
        bekannt = (auf_dach & ~kreis).astype(np.float32)                    # Dach ausserhalb beider Kuppelkreise
        voll = np.full(teil.shape, np.nan, np.float32)
        for sig in (.6, 1.2, 2.4, 4.8, 9.6):                                  # normierte Faltung, kleinste tragfaehige Weite
            w = gaussian_filter(bekannt, sig / px)
            v = np.stack([gaussian_filter(teil[..., c] * bekannt, sig / px) for c in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
            neu = m & np.isnan(voll[..., 0]) & (w > .08); voll[neu] = v[neu]
        rest = m & np.isnan(voll[..., 0])
        if rest.any(): voll[rest] = np.nanmedian(teil[bekannt > 0], 0)
        L = teil @ np.array([.2126, .7152, .0722], np.float32)
        ring = binary_dilation(m, iterations=max(2, int(2.5 / px))) & ~binary_dilation(m, iterations=1) & auf_dach & ~kreis
        sd = (L - gaussian_filter(L, 1.5))[ring].std() * .8
        korn = gaussian_filter(rng.normal(0, 1, L.shape).astype(np.float32), .6); korn /= korn[m].std() + 1e-6
        voll[m] = np.clip(voll[m] + (korn[m] * sd)[:, None], 0, 1)
        bild[j0:j1, i0:i1][m] = (voll[m] * 255 + .5).astype(np.uint8)
        gesamt[j0:j1, i0:i1] |= m
        print('  Retusche', name, 'Flaeche %.0f m2' % (m.sum() * px * px), flush=True)
    return gesamt
