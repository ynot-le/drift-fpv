# PST-LiDAR-DTM 1 m auf das Spielgitter, ohne das Gittermuster der Lieferung (Gelaende Cinque Torri, Stand 2).
# Befund 24.12.: Der Anbieter hat sein 1-m-Gitter in UTM 32N mit dem naechsten Nachbarn auf 0,00001 Grad (0,77 x 1,11 m) umgerechnet. 24 % der
# Nachbarpixel in Ost sind exakt gleich (doppelt), jede neunte Zeile des Originals fehlt. Auf Haengen wird daraus ein Saegezahn mit Rillen
# im Abstand von 9,3 m und Oberwellen (im Mittel 5 cm hoch, an steilen Haengen bis 70 cm), im Streiflicht eine Schraffur.
# Hier wird das Originalgitter zurueckgewonnen: Jedes Pixel gehoert zu dem Originalknoten, in dessen 1-m-Zelle seine Mitte liegt (je Knoten das Pixel
# mit der Mitte am naechsten am Knoten). Knoten ohne Pixel (die fehlenden Zeilen) kubisch aus den Nachbarzeilen. Danach bilinear auf das Spielgitter
# (fester Versatz, daher gleichmaessig und ohne Muster).
# Lage des Originalgitters je Befliegung (Knoten bei E = ganze Zahl + oE, N = ganze Zahl + oN) aus den exakt gleichen Nachbarpaaren:
# richtig ist die Lage, bei der Paare in derselben Zelle gleich und Paare ueber Zellgrenzen verschieden sind.
# Aufruf als Pruefung (Mac mini): ~/drift/venv/bin/python -I gelaende_pst_gitter.py <roh/cinque/gelaende> → Kennzahlen je Befliegung
import glob, json, os, sys, time
import numpy as np, rasterio
from rasterio.merge import merge
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import E0, N0

T = Transformer.from_crs(4326, 32632, always_xy=True)


def _mitten(tr, r0, r1, c0, c1):
    cc, rr = np.meshgrid(np.arange(c0, c1) + .5, np.arange(r0, r1) + .5)
    return T.transform(tr.c + cc * tr.a, tr.f + rr * tr.e)


def gitterlage(A, tr, n=700):
    """Versatz (oE, oN) des Originalgitters aus einem dicht belegten Ausschnitt; Guete = Anteil gleicher Paare in derselben Zelle."""
    g = np.isfinite(A).astype('float32'); best = None
    for r in range(0, A.shape[0] - n + 1, n // 2):                     # Ausschnitt mit den meisten Werten
        for c in range(0, A.shape[1] - n + 1, n // 2):
            s = g[r:r + n, c:c + n].mean()
            if best is None or s > best[0]: best = (s, r, c)
    _, r0, c0 = best; a = A[r0:r0 + n, c0:c0 + n]; E, N = _mitten(tr, r0, r0 + n, c0, c0 + n)
    gl = (a[:, 1:] == a[:, :-1]) & np.isfinite(a[:, 1:])
    def wert(s): return gl[s].mean() - gl[~s].mean() if s.any() and (~s).any() else -1
    oE = max(np.arange(0, 1, .01), key=lambda o: wert(np.round(E[:, 1:] - o) == np.round(E[:, :-1] - o)))
    iE = np.round(E - oE); se = iE[:, 1:] == iE[:, :-1]
    oN = max(np.arange(0, 1, .01), key=lambda o: wert(se & (np.round(N[:, 1:] - o) == np.round(N[:, :-1] - o))))
    s = se & (np.round(N[:, 1:] - oN) == np.round(N[:, :-1] - oN))
    return float(oE), float(oN), {'gleich_in_zelle': round(float(gl[s].mean()), 4), 'gleich_ueber_grenze': round(float(gl[~s].mean()), 4), 'doppelte_in_ost': round(float(gl.mean()), 4)}


def _luecken_fuellen(O):
    """Fehlende Knoten (Zeilen ohne Pixel) aus den Nachbarzeilen: kubisch (-1, 9, 9, -1)/16, sonst linear."""
    fehlt = ~np.isfinite(O); P = np.pad(O, ((2, 2), (0, 0)), constant_values=np.nan)
    o2, o1, u1, u2 = P[:-4], P[1:-3], P[3:-1], P[4:]
    kub = (-o2 + 9 * o1 + 9 * u1 - u2) / 16; lin = (o1 + u1) / 2
    neu = np.where(np.isfinite(kub), kub, lin)
    O = O.copy(); m = fehlt & np.isfinite(neu); O[m] = neu[m]
    return O, int(m.sum()), int((fehlt & ~m).sum())


def pst_auf_spielgitter(muster, x0, n, log=print, rand=3):
    """PST-Kacheln (Muster) → Gitter n x n ab x0 = z0 mit 1 m (Zeile 0 = Norden), Werte H (m ueber Meer), NaN ohne Daten. Rueckgabe: Gitter, Kennzahlen."""
    dateien = sorted(glob.glob(muster)); gruppen = {}
    for d in dateien: gruppen.setdefault(os.path.basename(d).split('_D')[0], []).append(d)
    erg = np.full((n, n), np.nan); kz = {}
    m = n + 2 * rand
    for name, liste in sorted(gruppen.items()):
        t0 = time.time(); ds = [rasterio.open(d) for d in liste]
        A, tr = merge(ds, nodata=-9999, dtype='float32'); [d.close() for d in ds]
        A = A[0].astype('float64'); A[A <= -9000] = np.nan
        oE, oN, guete = gitterlage(A, tr)
        if guete['gleich_in_zelle'] < .9: raise SystemExit('PST %s: Originalgitter nicht gefunden (%s)' % (name, guete))
        # Originalknoten: Spalte j bei E = E0 + x0 - rand + oE + j, Zeile i bei N = N0 - x0 + rand + oN - i
        El, Nt = E0 + x0 - rand + oE, N0 - x0 + rand + oN
        O = np.full((m, m), np.nan); D = np.full((m, m), np.inf)
        for r0 in range(0, A.shape[0], 400):
            r1 = min(A.shape[0], r0 + 400); v = A[r0:r1]
            if not np.isfinite(v).any(): continue
            E, N = _mitten(tr, r0, r1, 0, A.shape[1])
            fj, fi = E - El, Nt - N; j, i = np.round(fj), np.round(fi)
            ok = np.isfinite(v) & (i >= 0) & (i < m) & (j >= 0) & (j < m)
            if not ok.any(): continue
            ii, jj, vv, dd = i[ok].astype(np.int64), j[ok].astype(np.int64), v[ok], np.hypot(fj - j, fi - i)[ok]
            o = np.argsort(-dd); ii, jj, vv, dd = ii[o], jj[o], vv[o], dd[o]             # naechstes Pixel zuletzt: es gewinnt
            s = dd < D[ii, jj]; O[ii[s], jj[s]] = vv[s]; D[ii[s], jj[s]] = dd[s]
        belegt = int(np.isfinite(O).sum())
        O, gefuellt, offen = _luecken_fuellen(O)
        # bilinear aufs Spielgitter: Spielzeile r ↔ i = r + rand + oN, Spielspalte c ↔ j = c + rand - oE (fester Versatz)
        fi, fj = rand + oN, rand - oE; i0, j0 = int(np.floor(fi)), int(np.floor(fj)); a, b = fi - i0, fj - j0
        S = lambda di, dj: O[i0 + di:i0 + di + n, j0 + dj:j0 + dj + n]
        G = (1 - a) * (1 - b) * S(0, 0) + (1 - a) * b * S(0, 1) + a * (1 - b) * S(1, 0) + a * b * S(1, 1)
        neu = np.isfinite(G) & ~np.isfinite(erg); erg[neu] = G[neu]
        kz[name] = {'kacheln': len(liste), 'oE': round(oE, 2), 'oN': round(oN, 2), **guete, 'knoten_belegt': belegt, 'knoten_gefuellt': gefuellt, 'knoten_offen': offen,
                    'punkte_im_spielgitter': int(neu.sum()), 'sekunden': round(time.time() - t0, 1)}
        log('PST', name, json.dumps(kz[name]))
    return erg, kz


if __name__ == '__main__':
    ordner = sys.argv[1]
    y, kz = pst_auf_spielgitter(os.path.join(ordner, 'pst_dtm', '*DTM.tif*'), -2560, 5121)
    print(json.dumps({'gueltig_prozent': round(float(np.isfinite(y).mean() * 100), 2), 'y': [round(float(np.nanmin(y)), 2), round(float(np.nanmax(y)), 2)], **kz}))
