# Sonnenstand der beiden NAIP-Bildflüge der Karte 6 „Paria Canyon“ aus dem Luftbild schätzen (Baustein Boden, 26.12.2026).
# Der Katalog nennt nur den Tag (Utah 05.09.2021, Arizona 14./15.07.2023), keine Uhrzeit. Verfahren: Für ein Gitter von Sonnenständen
# (Gitter-Azimut 70 … 230°, Höhe 26 … 77°) wird aus dem 3DEP-Gelände (4 m) die Beleuchtung gerechnet: Lambert max(cos i, 0) und Schlagschatten
# (Horizontwinkel je Azimut, 1000 m weit). Verglichen wird mit der Helligkeit des Luftbilds auf kahlem Boden, getrennt für den Utah-Teil
# (z < −40) und den Arizona-Teil (z > 80): Korrelation von log(Helligkeit) mit log(0,25 + Beleuchtung). Der beste Stand wird mit der
# Sonnenbahn des Aufnahmetags verglichen (NOAA-Formeln), daraus die Uhrzeit.
# Eingaben (Daten-Baustein): dl/hoehen/dgm_grob_2m.tif, dl/luftbild/luftbild_grob_2m.tif (Standardmosaik, Utah nördlich, Arizona südlich der Naht).
# Ausgabe: ~/drift/roh/paria/boden/sonne.json (je Bildflug Gitterwerte, bester Stand, Uhrzeit, wahrer und Gitter-Azimut; „gewaehlt“ für boden.json).
# Aufruf (Mac mini, ~25 s Rechnung): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I ~/drift/roh/paria/skripte/boden_sonne.py
import os, sys, json, math, datetime
import numpy as np, rasterio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import KONVERGENZ, gitter_azimut, nach_lonlat

ROH = os.path.expanduser('~/drift/roh/paria')
AUS = os.path.join(ROH, 'boden', 'sonne.json')
S = 4.0                                       # Gitterweite der Schätzung (m)


def sonnenstand(t_utc, lat, lon):
    """Wahrer Azimut (Grad von Nord im Uhrzeigersinn) und Höhe (Grad, mit Refraktion) nach den NOAA-Formeln."""
    jd = t_utc.timestamp() / 86400.0 + 2440587.5; T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360; M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T); Mr = math.radians(M)
    C = math.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(2 * Mr) * (0.019993 - 0.000101 * T) + math.sin(3 * Mr) * 0.000289
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(125.04 - 1934.136 * T))
    eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(125.04 - 1934.136 * T))
    dek = math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam)))
    y = math.tan(math.radians(eps / 2)) ** 2; L0r = math.radians(L0)
    zgl = 4 * math.degrees(y * math.sin(2 * L0r) - 2 * e * math.sin(Mr) + 4 * e * y * math.sin(Mr) * math.cos(2 * L0r)
                           - 0.5 * y * y * math.sin(4 * L0r) - 1.25 * e * e * math.sin(2 * Mr))
    minuten = t_utc.hour * 60 + t_utc.minute + t_utc.second / 60
    ha = math.radians(((minuten + zgl + 4 * lon) / 4) - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(dek) + math.cos(la) * math.cos(dek) * math.cos(ha); zen = math.acos(max(-1, min(1, cz)))
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dek) * math.cos(la))) + 180) % 360
    h = 90 - math.degrees(zen)
    h += (1.02 / math.tan(math.radians(h + 10.3 / (h + 5.11)))) / 60 if h > -0.5 else 0      # Refraktion (Bennett)
    return az, h


def laden():
    with rasterio.open(os.path.join(ROH, 'dl/hoehen/dgm_grob_2m.tif')) as d: h2 = d.read(1).astype(np.float64)
    with rasterio.open(os.path.join(ROH, 'dl/luftbild/luftbild_grob_2m.tif')) as d: b = d.read().astype(np.float64)
    h = h2[::2, ::2]                                                          # Punkte x = −3072 + 4 i (1537²)
    # Bildpunkte (2 m, Mitten −3071 + 2 k) auf die 4-m-Zellen um die Punkte 1 … 1535 mitteln
    q = b[:, 1:3071, 1:3071].reshape(3, 1535, 2, 1535, 2).mean((2, 4))
    return h, q


def horizont(h, az):
    """Höhenwinkel des Horizonts (Grad) je Punkt in Richtung des Gitter-Azimuts az, 1000 m weit (nächster Nachbar je 4-m-Schritt)."""
    dx, dz = math.sin(math.radians(az)), -math.cos(math.radians(az))
    best = np.full(h.shape, -1e9); H, W = h.shape; vorher = None
    for k in range(1, int(1000 / S) + 1):
        ox, oz = int(round(k * dx)), int(round(k * dz))
        if (ox, oz) == vorher: continue
        vorher = (ox, oz); r = S * math.hypot(ox, oz)
        if abs(ox) >= W or abs(oz) >= H: break
        ys, ye = max(0, -oz), min(H, H - oz); xs, xe = max(0, -ox), min(W, W - ox)
        np.maximum(best[ys:ye, xs:xe], (h[ys + oz:ye + oz, xs + ox:xe + ox] - h[ys:ye, xs:xe]) / r, out=best[ys:ye, xs:xe])
    return np.degrees(np.arctan(best))


def main():
    h, q = laden()
    hi = h[1:1536, 1:1536]                                                    # Punkte, zu denen das Bild passt
    gx = (h[1:-1, 2:] - h[1:-1, :-2]) / (2 * S); gz = (h[2:, 1:-1] - h[:-2, 1:-1]) / (2 * S)
    n = np.stack([-gx, np.ones_like(gx), -gz], 0); n /= np.linalg.norm(n, axis=0)      # Normale (x Ost, y oben, z Süd), Punkte 1 … 1535
    R, G, B = q; L = 0.2126 * R + 0.7152 * G + 0.0722 * B
    x = -3072 + S * np.arange(1, 1536); z = x.copy(); Z = np.broadcast_to(z[:, None], L.shape)
    kahl = (G - R < -4) & (L > 8) & (L < 250)                                 # ohne Grün und Leeres
    rng = np.random.default_rng(7)
    teile = {'ut2021': kahl & (Z < -40), 'az2023': kahl & (Z > 80)}
    proben = {k: np.flatnonzero(m.ravel()) for k, m in teile.items()}
    proben = {k: rng.choice(v, min(len(v), 250000), replace=False) for k, v in proben.items()}
    logL = np.log(np.maximum(L, 1)).ravel()
    azs = np.arange(70, 231, 4.0); hs = np.arange(26, 78, 2.5)
    erg = {k: np.zeros((len(azs), len(hs))) for k in teile}
    for i, az in enumerate(azs):
        hor = horizont(h, az)[1:1536, 1:1536].ravel()
        for j, el in enumerate(hs):
            a, e = math.radians(az), math.radians(el)
            s = np.array([math.sin(a) * math.cos(e), math.sin(e), -math.cos(a) * math.cos(e)])
            licht = (np.maximum(np.tensordot(s, n, 1), 0).ravel() * (hor < el)).astype(np.float64)
            m = np.log(0.25 + licht)
            for k, p in proben.items(): erg[k][i, j] = np.corrcoef(m[p], logL[p])[0, 1]
        print('Azimut %5.1f: Utah bestes r %.3f, Arizona %.3f' % (az, erg['ut2021'][i].max(), erg['az2023'][i].max()), flush=True)
    lon, lat = nach_lonlat(0.0, 0.0)
    tage = {'ut2021': [datetime.date(2021, 9, 5)], 'az2023': [datetime.date(2023, 7, 14), datetime.date(2023, 7, 15)]}
    aus = {'verfahren': 'Gitter-Azimut × Höhe gegen log(Helligkeit) auf kahlem Boden, Gelände 3DEP 4 m mit Schlagschatten; Uhrzeit aus der NOAA-Sonnenbahn (MST = UTC − 7)',
           'konvergenz_grad': KONVERGENZ, 'ort_lonlat': [round(lon, 5), round(lat, 5)], 'fluege': {}}
    for k, r in erg.items():
        i, j = np.unravel_index(np.argmax(r), r.shape)
        # Feiner um das Maximum: gewichtetes Mittel der Spitze (r über 99,5 % des Höchstwerts)
        w = np.clip(r - r.max() * .995, 0, None); A, E = np.meshgrid(azs, hs, indexing='ij')
        az_b, el_b = float((A * w).sum() / w.sum()), float((E * w).sum() / w.sum())
        best = None
        for tag in tage[k]:
            for minute in range(6 * 60, 18 * 60):
                t = datetime.datetime(tag.year, tag.month, tag.day, 0, 0, tzinfo=datetime.timezone.utc) + datetime.timedelta(minutes=minute + 7 * 60)
                aw, ew = sonnenstand(t, lat, lon); ag = gitter_azimut(aw)
                d = math.degrees(math.acos(min(1, math.sin(math.radians(ew)) * math.sin(math.radians(el_b)) + math.cos(math.radians(ew)) * math.cos(math.radians(el_b)) * math.cos(math.radians(ag - az_b)))))
                if best is None or d < best[0]: best = (d, tag.isoformat(), '%02d:%02d MST' % (minute // 60, minute % 60), aw, ew, ag)
        aus['fluege'][k] = {'bestes_r': round(float(r.max()), 4), 'gitter_azimut_schaetzung': round(az_b, 1), 'hoehe_schaetzung': round(el_b, 1),
                            'gitterpunkt': [float(azs[i]), float(hs[j])], 'proben': int(len(proben[k])),
                            'sonnenbahn': {'tag': best[1], 'uhrzeit': best[2], 'abstand_grad': round(best[0], 1), 'wahrer_azimut': round(best[3], 1),
                                           'hoehe': round(best[4], 1), 'gitter_azimut': round(best[5], 1)},
                            'r_tabelle': {'azimute': azs.tolist(), 'hoehen': hs.tolist(), 'r': np.round(r, 4).tolist()}}
        print(k, json.dumps({kk: v for kk, v in aus['fluege'][k].items() if kk != 'r_tabelle'}, ensure_ascii=False), flush=True)
    os.makedirs(os.path.dirname(AUS), exist_ok=True)
    json.dump(aus, open(AUS, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
