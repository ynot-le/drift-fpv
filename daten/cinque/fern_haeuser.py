# Fernsicht Cinque Torri: Häuser außerhalb des Rasters als Klötze (Kulisse), aus den Gebäudeumrissen der Regione del Veneto.
# Quelle: Carta Tecnica Regionale / DBT „Edifici“ (Regione del Veneto, IODL 2.0), WFS idt2.regione.veneto.it, Abfrage 23.12.2026
#         (roh/edifici/edifici.json, Rechteck lon 11,85–12,30, lat 46,38–46,66). Höhen gibt es dort nicht: erfunden nach der Grundfläche.
# Modul: haeuser(r0, r1, form, flaeche) -> Netze für fern_glb (nah.glb: Rasterrand bis Kreis R, skyline.glb: R bis 25 km)
# Aufruf (Mac mini): ~/drift/venv/bin/python -I fern_haeuser.py      -> aus/nah.glb (Häuser im Umland auf dem Netz von umland.glb)
# Form: kleinstes umschließendes Rechteck, Satteldach 25° längs der langen Seite (Ampezzaner Häuser und Stadel), Wände bis 1 m unter
#       den tiefsten Punkt des Netzes, Traufe über dem höchsten. Farbe je Haus aus einer kleinen Palette (Putz hell/creme/ocker,
#       dunkles Holz bei Stadeln und kleinen Häusern; Dach dunkelgrau, braun, rotbraun, Blech), Wahl fest aus der Lage (kein Zufall je Lauf).
# nah bis 4,5 km: Ecken je Fläche (scharfe Kanten), dahinter gemeinsame Ecken (14 je Haus); skyline: Quader (8 Ecken, Oberkante dunkel).
import os, sys, json, math
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'teufelsberg'))
import fern_lib as L

QUELLE = L.FW + 'roh/edifici/edifici.json'
NEIGUNG = math.tan(math.radians(25))
WAND = np.array([[.56, .52, .44], [.63, .61, .56], [.52, .40, .25], [.58, .55, .50], [.17, .11, .065]])   # linear
DACH = np.array([[.075, .072, .07], [.11, .085, .065], [.17, .075, .05], [.21, .22, .23]])


def flaeche_aus_netz(P, F):
    """Höhe y des Netzes (mit Erdkrümmung) an Punkten x, z: Dreieck über KD-Baum der Schwerpunkte suchen, baryzentrisch."""
    C = P[F].mean(1)[:, [0, 2]]; baum = cKDTree(C)
    def f(x, z):
        q = np.stack([np.asarray(x, np.float64), np.asarray(z, np.float64)], 1); _, idx = baum.query(q, k=32)
        out = np.full(len(q), np.nan)
        for j in range(idx.shape[1]):
            t = idx[:, j]; A = P[F[t, 0]].astype(np.float64); B = P[F[t, 1]].astype(np.float64); Cc = P[F[t, 2]].astype(np.float64)
            v0 = B[:, [0, 2]] - A[:, [0, 2]]; v1 = Cc[:, [0, 2]] - A[:, [0, 2]]; v2 = q - A[:, [0, 2]]
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-9, 1e-9, den)
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            drin = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & np.isnan(out)
            out[drin] = (A[:, 1] + u * (B[:, 1] - A[:, 1]) + v * (Cc[:, 1] - A[:, 1]))[drin]
            if not np.isnan(out).any(): break
        return out
    return f


_ALLE = {}


def umrisse():
    """Alle Häuser als Rechtecke in Spielkoordinaten: dict(ecken[N,4,2], flaeche[N], mitte[N,2], typ[N])"""
    if _ALLE: return _ALLE
    import shapely
    from shapely.geometry import shape
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, 32632, always_xy=True)
    j = json.load(open(QUELLE))
    ecken, fl, typ, kenn = [], [], [], []
    for ft in j['features']:
        g = ft.get('geometry')
        if not g: continue
        s = shape(g)
        teile = list(getattr(s, 'geoms', [s]))
        p = max(teile, key=lambda q: q.area)
        lon, lat = np.array(p.exterior.coords)[:, 0], np.array(p.exterior.coords)[:, 1]
        E, N = tr.transform(lon, lat); x = E - L.E0; z = L.N0 - N
        q = shapely.Polygon(np.stack([x, z], 1))
        if not q.is_valid: q = q.buffer(0)
        if q.is_empty or q.area < 12: continue
        r = q.minimum_rotated_rectangle
        c = np.array(r.exterior.coords)[:4]
        if len(c) < 4: continue
        ecken.append(c); fl.append(q.area)
        pr = ft.get('properties', {})
        typ.append(1 if (pr.get('edi_ty') == '13' or pr.get('edi_uso') == '95') else 0)
        kenn.append(str(ft.get('id', '')))
    e = np.array(ecken, np.float64)
    _ALLE.update(ecken=e, flaeche=np.array(fl), mitte=e.mean(1), typ=np.array(typ, np.int8))
    return _ALLE


def _hash(x, z, salz):
    v = np.sin(x * 12.9898 + z * 78.233 + salz * 37.719) * 43758.5453
    return v - np.floor(v)


def haeuser(r0, r1, form, flaeche, min_flaeche=0.0, name='haeuser', sektoren=4):
    """Häuser mit Mitte im Abstand r0 ≤ r < r1 um (0, 0), alle Ecken außerhalb des Rasters, Grundfläche ≥ min_flaeche.
    form: 'flach' (Ecken je Fläche, Satteldach), 'kompakt' (gemeinsame Ecken, Satteldach), 'klotz' (Quader, Dach als dunkle Oberkante).
    flaeche(x, z) -> y des Bodennetzes, auf dem sie stehen (mit Erdkrümmung)."""
    a = umrisse(); e, fl, m, ty = a['ecken'], a['flaeche'], a['mitte'], a['typ']
    r = np.hypot(m[:, 0], m[:, 1]); ch = np.abs(e).max(2).min(1)                 # Chebyshev der nächsten Ecke
    w = (ch > L.LOCH + 2) & (r >= r0) & (r < r1) & (fl >= min_flaeche)
    e, fl, m, ty = e[w], fl[w], m[w], ty[w]
    if not len(e): return [], dict(anzahl=0)
    # Höhe der Traufe nach Fläche, ±12 % fest aus der Lage
    h = np.select([fl < 30, fl < 80, fl < 200, fl < 600], [3.0, 5.5, 8.0, 10.5], 13.5) * (.88 + .24 * _hash(m[:, 0], m[:, 1], 1))
    h = np.where(ty == 1, np.minimum(h, 6.0), h)
    # Bodenhöhe an den Ecken aus dem Netz
    y = flaeche(e[..., 0].ravel(), e[..., 1].ravel()).reshape(-1, 4)
    ok = np.isfinite(y).all(1); e, fl, m, ty, h, y = e[ok], fl[ok], m[ok], ty[ok], h[ok], y[ok]
    unten = y.min(1) - 1.0; traufe = y.max(1) + h
    # lange Seite: Kante 0-1 oder 1-2
    l01 = np.linalg.norm(e[:, 1] - e[:, 0], axis=1); l12 = np.linalg.norm(e[:, 2] - e[:, 1], axis=1)
    rot = l01 < l12                                         # dann First parallel zu 1-2: Ecken um eins drehen
    e = np.where(rot[:, None, None], np.roll(e, -1, axis=1), e)
    kurz = np.minimum(l01, l12); first = traufe + NEIGUNG * kurz / 2
    # Farben
    holz = (ty == 1) | (fl < 45)
    wi = np.where(holz, 4, (_hash(m[:, 0], m[:, 1], 2) * 4).astype(int).clip(0, 3))
    di = (_hash(m[:, 0], m[:, 1], 3) * 4).astype(int).clip(0, 3); di = np.where(holz, 0, di)
    cw = WAND[wi]; cd = DACH[di]
    n = len(e)
    # Ecken unten/oben (Traufe), Firstpunkte über den Mitten der kurzen Seiten (0-3 und 1-2 sind kurz nach dem Drehen)
    b = np.concatenate([e, unten[:, None, None].repeat(4, 1)], 2)[..., [0, 2, 1]]      # (n, 4, 3) x, y, z
    t = np.concatenate([e, traufe[:, None, None].repeat(4, 1)], 2)[..., [0, 2, 1]]
    f0 = (e[:, 0] + e[:, 3]) / 2; f1 = (e[:, 1] + e[:, 2]) / 2
    F0 = np.stack([f0[:, 0], first, f0[:, 1]], 1); F1 = np.stack([f1[:, 0], first, f1[:, 1]], 1)
    teile = []
    if form == 'flach':
        # je Fläche eigene Ecken: 4 Wände (je 4), 2 Dachflächen (je 4), 2 Giebel (je 3) = 30 Ecken, 14 Dreiecke
        P = []; C = []; T = []
        for i in range(4):
            j = (i + 1) % 4
            P += [b[:, i], b[:, j], t[:, j], t[:, i]]; C += [cw] * 4
        # Dachflächen: Traufe 0-1 mit First, Traufe 2-3 mit First
        P += [t[:, 0], t[:, 1], F1, F0]; C += [cd] * 4
        P += [t[:, 2], t[:, 3], F0, F1]; C += [cd] * 4
        P += [t[:, 3], t[:, 0], F0]; C += [cw] * 3
        P += [t[:, 1], t[:, 2], F1]; C += [cw] * 3
        P = np.stack(P, 1); C = np.stack(C, 1)                                          # (n, 30, 3)
        q = [(0, 1, 2), (0, 2, 3)]
        tri = [(4 * w_ + a_, 4 * w_ + b_, 4 * w_ + c_) for w_ in range(6) for a_, b_, c_ in q] + [(24, 25, 26), (27, 28, 29)]
    elif form == 'klotz':
        # 8 Ecken: 4 unten (Wandfarbe), 4 oben auf halber Dachhöhe (Dachfarbe), 10 Dreiecke
        o = np.concatenate([e, ((traufe + first) / 2)[:, None, None].repeat(4, 1)], 2)[..., [0, 2, 1]]
        P = np.concatenate([b, o], 1); C = np.concatenate([cw[:, None].repeat(4, 1), cd[:, None].repeat(4, 1)], 1)
        tri = [(i, (i + 1) % 4, 4 + (i + 1) % 4) for i in range(4)] + [(i, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4, 5, 6), (4, 6, 7)]
    else:
        # 14 Ecken: 4 unten, 4 Traufe (Wandfarbe), 4 Traufe (Dachfarbe), 2 First
        P = np.concatenate([b, t, t, F0[:, None], F1[:, None]], 1)
        C = np.concatenate([cw[:, None].repeat(8, 1), cd[:, None].repeat(6, 1)], 1)
        tri = [(i, (i + 1) % 4, 4 + (i + 1) % 4) for i in range(4)] + [(i, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
        tri += [(8, 9, 13), (8, 13, 12), (10, 11, 12), (10, 12, 13), (7, 4, 12), (5, 6, 13)]
    tri = np.array(tri, np.int64); nv = P.shape[1]
    # Erdkrümmung ist im Bodennetz schon drin (unten/traufe hängen daran); Richtung der Dreiecke nach außen ausrichten
    Pa = P.reshape(-1, 3).astype(np.float32); Ca = C.reshape(-1, 3)
    Fa = (tri[None] + nv * np.arange(n)[:, None, None]).reshape(-1, 3)
    mitte3 = np.repeat(np.stack([m[:, 0], (unten + first) / 2, m[:, 1]], 1), len(tri), 0)
    A, B, Cc = Pa[Fa[:, 0]], Pa[Fa[:, 1]], Pa[Fa[:, 2]]; nrm = np.cross(B - A, Cc - A)
    falsch = np.einsum('ij,ij->i', nrm, (A + B + Cc) / 3 - mitte3) < 0
    Fa[falsch] = Fa[falsch][:, [0, 2, 1]]
    # Netze nach Sektoren (Vorgabe 4 = Viertel: wenige Zeichenaufrufe, trotzdem Sichtprüfung) und je < 65536 Ecken
    ang = ((np.degrees(np.arctan2(m[:, 0], -m[:, 1])) + 360) % 360 // (360 / sektoren)).astype(int)
    import fern_glb
    for s in range(sektoren):
        hs = np.nonzero(ang == s)[0]
        if not len(hs): continue
        for k0 in range(0, len(hs), 65535 // nv):
            hh = hs[k0:k0 + 65535 // nv]
            vi = (hh[:, None] * nv + np.arange(nv)[None]).ravel()
            fi = Fa.reshape(n, len(tri), 3)[hh].reshape(-1, 3)
            neu = np.full(n * nv, -1, np.int64); neu[vi] = np.arange(len(vi))
            p_ = Pa[vi]; f_ = neu[fi]
            nn = fern_glb.normalen(p_, f_)
            teile.append(dict(name=f'{name}_{s:02d}_{k0 // (65535 // nv)}', p=p_, f=f_, n=nn, farbe=(np.clip(Ca[vi], 0, 1) * 255 + .5).astype(np.uint8), material='haus'))
    stat = dict(anzahl=int(n), dreiecke=int(n * len(tri)), flaeche_m2=int(fl.sum()), hoehe_mittel=round(float(h.mean()), 1), stadel=int(holz.sum()))
    return teile, stat


if __name__ == '__main__':
    import fern_glb
    a = umrisse()
    r = np.hypot(a['mitte'][:, 0], a['mitte'][:, 1]); ch = np.abs(a['ecken']).max(2).min(1)
    print('Umrisse', len(r), 'im Raster', int((ch <= L.LOCH + 2).sum()), 'nah', int(((ch > L.LOCH + 2) & (r < 8000)).sum()),
          '8-15 km', int(((r >= 8000) & (r < 15000)).sum()), '15-25 km', int(((r >= 15000) & (r < 25000)).sum()), '25-40 km', int(((r >= 25000) & (r < 40000)).sum()), flush=True)
    for gr in (0, 50, 100, 150, 250):
        print('ab', gr, 'm²: 8-40 km', int(((r >= 8000) & (r < 40000) & (a['flaeche'] >= gr)).sum()))
    d = np.load(L.FW + 'zwischen/umland_netz.npz'); fl_ = flaeche_aus_netz(d['p'], d['f'])
    # bis 4,5 km mit scharfen Kanten, dahinter gemeinsame Ecken (halbe Datei)
    t1, s1 = haeuser(0, 4500, 'flach', fl_, name='nah_haeuser')
    t2, s2 = haeuser(4500, 8000, 'kompakt', fl_, min_flaeche=20, name='nah_haeuser_weit')
    st = dict(nah=s1, weit=s2)
    gr_ = fern_glb.schreiben(L.FW + 'aus/nah.glb', t1 + t2, dict(quelle='Regione del Veneto, Edifici (IODL 2.0); Höhen und Farben erfunden', **st))
    json.dump(st, open(L.FW + 'zwischen/nah_stat.json', 'w'), indent=1)
    print('nah.glb', round(gr_ / 1048576, 2), 'MB', st, len(t1 + t2), 'Netze', flush=True)
