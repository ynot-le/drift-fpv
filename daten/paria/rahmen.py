# Schreibt <roh>/RAHMEN.json der Probe „Paria Canyon“ (Karte 6): Bezugssystem, Ursprung, Bereiche, Mittellinien, Abschnitt, Startpunkte.
# Erster Lauf (ohne --hoehen): Ursprung aus dem OSM-Mündungsknoten 5600433672 (auf 100 m gerundet), grober Block 2 m über x/z ±3072
#   (12 × 12 Kacheln zu 512 m, 3073 × 3073 Punkte), feiner Block 1 m in ganzen 512-m-Kacheln des groben Rasters um den Probe-Abschnitt ±300 m,
#   fliegbares Rechteck, Mittellinien aus OSM (nur verdichtet), H0 noch offen.
# Zweiter Lauf (--hoehen, nach „daten_laden.py hoehen“): Mittellinien auf die Sohle gelegt (kostengünstigster Weg im 2-m-Gitter durch einen
#   Korridor um die OSM-Linie, danach je Querprofil die Mitte des Sohlbands), Mündung = Punkt, an dem die Buckskin-Sohle die Paria-Sohle erreicht,
#   H0 = Sohlenhöhe der Paria dort (ganze Meter), Startpunkte mit Geländehöhe, Decke. Ursprung und Bereiche bleiben wie im ersten Lauf.
# Stationen entlang der Linien: 0 = Mündung, flussauf negativ, flussab positiv; beide Linien in Fließrichtung.
# Aufruf (Mac mini): ~/drift/venv/bin/python -I rahmen.py <roh/paria> [--hoehen]
import datetime, json, math, os, sys, zoneinfo
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gelaende_werkzeug import Gelaende, stationen, verdichten, glaetten, normalen, profile, band, breite, sohle_bruecken
from pyproj import Proj, Transformer

ROH = os.path.abspath(sys.argv[1]); MIT_HOEHEN = '--hoehen' in sys.argv[2:]
OSM = os.path.join(ROH, 'dl', 'osm'); ZIEL = os.path.join(ROH, 'RAHMEN.json')
WEG_BUCKSKIN, WEG_PARIA_OBEN, WEG_PARIA, KNOTEN = 589106958, 1086758235, 682277303, 5600433672
HALB, KACHEL, RAND_FEIN, RECHTECK_HALB = 3072, 512, 300, 2900
ABSCHNITT = {'buckskin_von_m': -2000.0, 'buckskin_bis_m': 0.0, 'paria_von_m': -500.0, 'paria_bis_m': 2500.0}
T = Transformer.from_crs(4326, 6341, always_xy=True)
r1 = lambda v: round(float(v), 1)
r2 = lambda v: round(float(v), 2)


def weg(w):
    d = json.load(open(os.path.join(OSM, 'way_%d.json' % w)))
    knoten = {e['id']: e for e in d['elements'] if e['type'] == 'node'}
    way = [e for e in d['elements'] if e['type'] == 'way'][0]
    ll = np.array([[knoten[n]['lon'], knoten[n]['lat']] for n in way['nodes']])
    E, N = T.transform(ll[:, 0], ll[:, 1])
    return way, np.c_[E, N], ll


wb, Pb, llb = weg(WEG_BUCKSKIN); wo, Po, llo = weg(WEG_PARIA_OBEN); wp, Pp, llp = weg(WEG_PARIA)
# Richtung und Anschluss der Wege (Wasserläufe in OSM zeigen in Fließrichtung)
pruefung = {'buckskin_endet_am_muendungsknoten': wb['nodes'][-1] == KNOTEN, 'paria_flussauf_endet_am_muendungsknoten': wo['nodes'][-1] == KNOTEN,
            'paria_flussab_beginnt_am_muendungsknoten': wp['nodes'][0] == KNOTEN,
            'wege_am_knoten': [e['id'] for e in json.load(open(os.path.join(OSM, 'node_5600433672_ways.json')))['elements']]}
if not all(pruefung[k] for k in ('buckskin_endet_am_muendungsknoten', 'paria_flussauf_endet_am_muendungsknoten', 'paria_flussab_beginnt_am_muendungsknoten')):
    raise SystemExit('Wege passen nicht am Mündungsknoten zusammen: %s' % pruefung)
for w, name in ((wb, 'Buckskin Gulch'), (wo, 'Paria River'), (wp, 'Paria River')):
    if w['tags'].get('name') != name or 'waterway' not in w['tags']: raise SystemExit('Weg %d ist nicht %s (%s)' % (w['id'], name, w['tags']))
E_m, N_m = Pp[0]; lon_m, lat_m = llp[0]
E0, N0 = float(round(E_m / 100) * 100), float(round(N_m / 100) * 100)
alt = json.load(open(ZIEL, encoding='utf-8')) if os.path.exists(ZIEL) else None
if alt and (alt['ursprung']['E0'], alt['ursprung']['N0']) != (E0, N0): raise SystemExit('Ursprung weicht vom ersten Lauf ab: %s' % alt['ursprung'])
faktoren = Proj('EPSG:6341').get_factors(lon_m, lat_m)
KONV = round(faktoren.meridian_convergence, 4)                        # pyproj: Gitter-Azimut = wahrer Azimut − KONV
xz = lambda P: np.c_[P[:, 0] - E0, N0 - P[:, 1]]

# OSM-Linien in Spielkoordinaten, Stationen 0 an der Mündung
B = xz(Pb); sB = stationen(B); sB -= sB[-1]
Lo = xz(Po); P_ = np.vstack([Lo, xz(Pp)[1:]]); sP = stationen(P_) - stationen(Lo)[-1]


def im_raster(Q, k, rand=4.0):
    """Zusammenhängender Teil der Linie im Raster (rand m Abstand zur Kante), der Station 0 enthält."""
    inn = (np.abs(Q[:, 0]) <= HALB - rand) & (np.abs(Q[:, 1]) <= HALB - rand)
    i = int(np.argmin(np.abs(k)))
    if not inn[i]: raise SystemExit('Mündung außerhalb des Rasters')
    a = i
    while a > 0 and inn[a - 1]: a -= 1
    b = i
    while b < len(Q) - 1 and inn[b + 1]: b += 1
    return Q[a:b + 1], k[a:b + 1]


Bo, kBo = im_raster(*verdichten(B, sB, 2.0)); Po_, kPo = im_raster(*verdichten(P_, sP, 2.0))
# Feinbereich: ganze 512-m-Kacheln des groben Rasters um den Abschnitt ±300 m (aus den OSM-Linien, im zweiten Lauf nur geprüft)
A = np.vstack([Bo[(kBo >= ABSCHNITT['buckskin_von_m']) & (kBo <= ABSCHNITT['buckskin_bis_m'])],
               Po_[(kPo >= ABSCHNITT['paria_von_m']) & (kPo <= ABSCHNITT['paria_bis_m'])]])
FEIN = {'x0': int(math.floor((A[:, 0].min() - RAND_FEIN) / KACHEL) * KACHEL), 'x1': int(math.ceil((A[:, 0].max() + RAND_FEIN) / KACHEL) * KACHEL),
        'z0': int(math.floor((A[:, 1].min() - RAND_FEIN) / KACHEL) * KACHEL), 'z1': int(math.ceil((A[:, 1].max() + RAND_FEIN) / KACHEL) * KACHEL)}
if alt and any(alt['fein'][k] != FEIN[k] for k in FEIN): print('Hinweis: Feinbereich aus OSM wäre', FEIN, '- bleibt wie im ersten Lauf', {k: alt['fein'][k] for k in FEIN})
if alt: FEIN = {k: alt['fein'][k] for k in ('x0', 'x1', 'z0', 'z1')}
RASTER = {'x0': -HALB, 'x1': HALB, 'z0': -HALB, 'z1': HALB}
KARTE = {'x0': -RECHTECK_HALB, 'x1': RECHTECK_HALB, 'z0': -RECHTECK_HALB, 'z1': RECHTECK_HALB}
grenze = [[r1(e - E0), r1(N0 - n)] for e, n in zip(*T.transform(np.linspace(-111.91, -111.82, 10), np.full(10, 37.0)))]
grenze_osm = []
if os.path.exists(os.path.join(OSM, 'grenze_ut_az.json')):
    for e_ in json.load(open(os.path.join(OSM, 'grenze_ut_az.json')))['elements']:
        for p_ in e_.get('geometry', []):
            x_, z_ = T.transform(p_['lon'], p_['lat']); grenze_osm.append((r1(x_ - E0), r1(N0 - z_)))
    grenze_osm = [list(p_) for p_ in sorted(set(grenze_osm)) if -HALB - 600 < p_[0] < HALB + 600]

linien = {'buckskin': Bo, 'paria': Po_}; stat = {'buckskin': kBo, 'paria': kPo}
muendung = {'x': r2(E_m - E0), 'z': r2(N0 - N_m), 'herkunft': 'OSM-Knoten 5600433672 (erster Lauf, ohne Höhen)'}
H0 = None; starts = []; decke = None; sohle_info = {}; abweichung = {}
osm_linien = {k: v.copy() for k, v in linien.items()}; osm_stat = {k: v.copy() for k, v in stat.items()}

if MIT_HOEHEN:
    from scipy.ndimage import distance_transform_edt
    from scipy.spatial import cKDTree
    from skimage.graph import MCP_Geometric
    R_alt = alt or {}
    gel = Gelaende(ROH, {'raster': {**RASTER, 'schritt': 2.0}, 'fein': {**FEIN, 'schritt': 1.0}})
    r = gel.r; s2 = 2.0

    def ausschnitt(L, korridor, extra=None):
        if extra is not None and len(extra): L = np.vstack([L, extra])
        c = (L[:, 0] - r['x0']) / s2; w = (L[:, 1] - r['z0']) / s2; rand = int(korridor / s2) + 4
        return (max(0, int(c.min()) - rand), min(gel.grob.shape[1], int(c.max()) + rand + 1),
                max(0, int(w.min()) - rand), min(gel.grob.shape[0], int(w.max()) + rand + 1))

    def talweg(L, kL, korridor, ziele=None):
        """Kostengünstigster Weg im 2-m-Gitter vom ersten Punkt der Linie zum letzten (oder zum ersten erreichten Ziel) im Korridor um L.
        Kosten = 0,25 + (Höhe über dem Sohlenbezug)², Sohlenbezug = 2-%-Wert je 10 m Station, gleitender Median über 110 m."""
        c0, c1, w0, w1 = ausschnitt(L, korridor, ziele); H = gel.grob[w0:w1, c0:c1]
        Lf, kf = verdichten(L, kL, 1.0)
        ci = np.clip(np.round((Lf[:, 0] - r['x0']) / s2).astype(int) - c0, 0, c1 - c0 - 1)
        wi = np.clip(np.round((Lf[:, 1] - r['z0']) / s2).astype(int) - w0, 0, w1 - w0 - 1)
        frei = np.ones(H.shape, bool); frei[wi, ci] = False
        st = np.full(H.shape, np.nan); st[wi, ci] = kf
        dist, (iw, ic) = distance_transform_edt(frei, return_indices=True); dist *= s2; station = st[iw, ic]
        inn = (dist <= korridor) & np.isfinite(H)
        kl = np.floor((station[inn] - kf[0]) / 10).astype(int); nk = int((kf[-1] - kf[0]) // 10) + 1
        hv = H[inn]; o = np.argsort(kl, kind='stable'); kl, hv = kl[o], hv[o]
        grenzen = np.searchsorted(kl, np.arange(nk + 1))
        boden = np.array([np.percentile(hv[grenzen[i]:grenzen[i + 1]], 2) if grenzen[i + 1] > grenzen[i] else np.nan for i in range(nk)])
        mitte = kf[0] + 10 * (np.arange(nk) + .5); ok = np.isfinite(boden)
        boden = np.interp(mitte, mitte[ok], boden[ok])
        glatt = np.array([np.median(boden[max(0, i - 5):i + 6]) for i in range(nk)])
        ref = np.interp(station, mitte, glatt)
        kosten = 0.25 + np.clip(H - ref, 0, 60) ** 2
        kosten[~inn | ~np.isfinite(kosten)] = 1e6

        def tiefster(P, rad=12.0):
            c = (P[0] - r['x0']) / s2 - c0; w = (P[1] - r['z0']) / s2 - w0; n = int(rad / s2)
            a, b = int(round(w)), int(round(c)); a0, b0 = max(0, a - n), max(0, b - n)
            sub = np.where(inn[a0:a + n + 1, b0:b + n + 1], H[a0:a + n + 1, b0:b + n + 1], np.inf)
            i = np.unravel_index(np.argmin(sub), sub.shape); return (a0 + i[0], b0 + i[1])
        start = tiefster(L[0])
        if ziele is None: ende = [tiefster(L[-1])]
        else:
            ende = sorted({(int(round((z - r['z0']) / s2)) - w0, int(round((x - r['x0']) / s2)) - c0) for x, z in ziele})
            ende = [p for p in ende if 0 <= p[0] < H.shape[0] and 0 <= p[1] < H.shape[1]]
        mcp = MCP_Geometric(kosten)
        cum, _ = mcp.find_costs([start], ende, find_all_ends=False)
        e = min(ende, key=lambda p: cum[p])
        if not np.isfinite(cum[e]) or cum[e] >= 1e6: raise SystemExit('kein Weg durch den Korridor gefunden')
        weg_ = np.array(mcp.traceback(e), float)
        X = np.c_[r['x0'] + (c0 + weg_[:, 1]) * s2, r['z0'] + (w0 + weg_[:, 0]) * s2]
        return X, (r['x0'] + (c0 + e[1]) * s2, r['z0'] + (w0 + e[0]) * s2), float(cum[e])

    def sohlmitte(P, halb, mitte_max, ueber, sigma, fest_ende_m=0.0, runden=3):
        """Je Querprofil die Mitte des Sohlbands (Sohle + ueber), höchstens mitte_max verschoben; dazwischen glätten (sigma m)."""
        Q, k = verdichten(P, stationen(P), 1.0)
        for _ in range(runden):
            Nrm = normalen(glaetten(Q, 3 * sigma, 1.0)); u, Hp = profile(gel, Q, Nrm, halb, 0.25)
            neu = Q.copy(); fest = k >= k[-1] - fest_ende_m if fest_ende_m > 0 else np.zeros(len(Q), bool)
            for i in range(len(Q)):
                if fest[i]: continue
                b = band(u, Hp[i], mitte_max, ueber)
                if b is None: continue
                m = b[1] if b[2] is None or b[3] is None else (b[2] + b[3]) / 2
                neu[i] = Q[i] + np.clip(m, -mitte_max, mitte_max) * Nrm[i]
            Q = glaetten(neu, sigma, 1.0); Q, k = verdichten(Q, stationen(Q), 1.0)
        return Q

    # Paria: Talweg über die ganze Länge im Raster, dann Mitte der Sohle (Band 1,5 m über der Sohle)
    Xp, _, cp = talweg(osm_linien['paria'], osm_stat['paria'], 90.0)
    Qx, _ = verdichten(Xp, stationen(Xp), 1.0)
    Qp = sohlmitte(glaetten(Qx, 6.0, 1.0), halb=120.0, mitte_max=15.0, ueber=1.5, sigma=6.0)
    # Buckskin: Talweg bis zur Paria-Sohle (erstes erreichtes Ziel nahe dem OSM-Knoten), dann Mitte des Sohlbands (1 m), die letzten 30 m bleiben
    nah = Qp[np.hypot(Qp[:, 0] - muendung['x'], Qp[:, 1] - muendung['z']) <= 150]
    Xb, e, cb = talweg(osm_linien['buckskin'], osm_stat['buckskin'], 50.0, ziele=nah)
    iJ = int(np.argmin(np.hypot(Qp[:, 0] - e[0], Qp[:, 1] - e[1]))); J = Qp[iJ].copy()
    Qx, _ = verdichten(Xb, stationen(Xb), 1.0)
    Qb = sohlmitte(glaetten(Qx, 3.0, 1.0), halb=40.0, mitte_max=4.0, ueber=1.0, sigma=3.0, fest_ende_m=30.0)
    if np.hypot(*(Qb[-1] - J)) > 0.01: Qb = np.vstack([Qb, J])
    kp = stationen(Qp) - stationen(Qp)[iJ]; kb = stationen(Qb); kb -= kb[-1]
    linien = {}; stat = {}
    linien['paria'], stat['paria'] = verdichten(Qp, kp, 2.0)
    linien['buckskin'], stat['buckskin'] = verdichten(Qb, kb, 2.0)
    for k in linien:
        baum = cKDTree(verdichten(osm_linien[k], osm_stat[k], 0.5)[0]); d, _ = baum.query(linien[k])
        abweichung[k] = {'median': r1(np.median(d)), 'p95': r1(np.percentile(d, 95)), 'max': r1(d.max())}

    # Sohle entlang der Linien (tiefster Punkt im Querprofil nahe der Linie) und Gefälle (Fließrichtung)
    sohle = {}
    for k, (halb, mm) in (('paria', (40.0, 12.0)), ('buckskin', (15.0, 4.0))):
        Q = linien[k]; Nrm = normalen(glaetten(Q, 6.0, 2.0)); u, Hp = profile(gel, Q, Nrm, halb, 0.25)
        sohle[k] = np.array([band(u, Hp[i], mm, 1.0)[0] if band(u, Hp[i], mm, 1.0) else np.nan for i in range(len(Q))])
        ok = np.isfinite(sohle[k]); g = np.polyfit(stat[k][ok], sohle[k][ok], 1)[0] * 1000
        sohle_info[k] = {'gefaelle_m_je_km': r2(-g), 'sohle_anfang_H': r2(np.nanmedian(sohle[k][:25])), 'sohle_ende_H': r2(np.nanmedian(sohle[k][-25:])),
                         'station_anfang_m': r1(stat[k][0]), 'station_ende_m': r1(stat[k][-1]), 'fliesst_in_linienrichtung': bool(g < 0)}
    i0 = int(np.argmin(np.abs(stat['paria'])))
    H_sohle = float(np.nanmin(sohle['paria'][max(0, i0 - 2):i0 + 3]))
    H0 = float(round(H_sohle))
    muendung = {'x': r2(J[0]), 'z': r2(J[1]), 'H_sohle': r2(H_sohle), 'y_sohle': r2(H_sohle - H0),
                'herkunft': 'Punkt, an dem der Talweg des Buckskin die Paria-Sohle erreicht (2-m-Gitter, Mitte der Paria-Sohle)',
                'osm_knoten': {'id': KNOTEN, 'lat': float(lat_m), 'lon': float(lon_m), 'x': r2(E_m - E0), 'z': r2(N0 - N_m),
                               'abstand_m': r1(np.hypot(J[0] - (E_m - E0), J[1] - (N0 - N_m)))}}

    def bei(k, s):
        i = int(np.argmin(np.abs(stat[k] - s))); return linien[k][i]

    def kurs(von, nach): return round(math.degrees(math.atan2(nach[0] - von[0], -(nach[1] - von[1]))) % 360, 1)

    def breiten_an(k, s, halb=150.0, mm=5.0):
        i = int(np.argmin(np.abs(stat[k] - s))); Q = linien[k]; Nrm = normalen(glaetten(Q, 6.0, 2.0))
        u, Hp = profile(gel, Q[i:i + 1], Nrm[i:i + 1], halb, 0.25)
        return {'b5': (lambda v: None if v is None else r1(v))(breite(u, Hp[0], mm, 5.0)), 'b20': (lambda v: None if v is None else r1(v))(breite(u, Hp[0], mm, 20.0))}

    def lage(p, q, b):
        """Wo liegt b, von p in Richtung q gesehen (x/z, Nord = −z)?"""
        d = q - p; v = b - p; w = math.degrees(math.atan2(d[0] * v[1] - d[1] * v[0], d[0] * v[0] + d[1] * v[1]))
        seite = 'rechts' if w > 0 else 'links'
        return 'vor dir' if abs(w) < 30 else ('%s vor dir' % seite if abs(w) < 75 else (seite + ' neben dir' if abs(w) < 120 else seite + ' hinter dir'))

    # Start 1: Mündungskessel, breiteste Stelle der Paria-Sohle (Band 5 m) zwischen Station −60 und +60, mindestens 20 m vom Buckskin
    # (Stationen bis −10) entfernt, Blick flussab (Sehne über 60 m)
    Bk = linien['buckskin'][stat['buckskin'] <= -10]
    kand = [((breiten_an('paria', s, 120.0, 15.0)['b5'] or 0), s) for s in range(-60, 61, 4)
            if np.hypot(Bk[:, 0] - bei('paria', s)[0], Bk[:, 1] - bei('paria', s)[1]).min() >= 20]
    b5, s1 = max(kand) if kand else (None, 0)
    p1 = bei('paria', s1); q1 = bei('paria', s1 + 60)
    starts.append({'label': 'Mündungskessel', 'x': r1(p1[0]), 'z': r1(p1[1]), 'kurs': kurs(p1, q1), 'blick': [r1(q1[0]), None, r1(q1[1])],
                   'station_paria_m': float(s1), 'sohle_breite_5m': b5,
                   'detail': 'Im Kessel, wo der Buckskin Gulch in die Paria mündet. Vor dir fließt die Paria ab, der Ausgang des Slots liegt %s.'
                             % lage(p1, q1, bei('buckskin', -30))})
    # Start 2: im Buckskin-Slot rund 1,5 km vor der Mündung, Blick in Fließrichtung (Sehne über 30 m). Im engen Slot überbrückt das DGM
    # stellenweise den Grund (scheinbare Sohle 5–30 m über der Umgebung); der Start kommt an die nächste Stelle um −1500 m mit sauberer Sohle
    # (±10 m höchstens 1 m über der Hüllkurve), die Blickhöhe folgt der Hüllkurve.
    huelle_b, bruecken_b = sohle_bruecken(stat['buckskin'], sohle['buckskin'], 100.0, 3.0)
    def sauber(s):
        m = np.abs(stat['buckskin'] - s) <= 6
        return bool(np.all(np.nan_to_num(sohle['buckskin'][m] - huelle_b[m], nan=9.0) <= 1.0))
    s2 = min((s for s in np.arange(-1900.0, -1099.0, 2.0) if sauber(s)), key=lambda s: abs(s + 1500), default=None)
    if s2 is None: raise SystemExit('keine saubere Buckskin-Sohle zwischen −1900 und −1100 m')
    p2 = bei('buckskin', s2); q2 = bei('buckskin', s2 + 30); b2 = breiten_an('buckskin', s2, 60.0, 4.0)
    y_blick2 = r1(huelle_b[int(np.argmin(np.abs(stat['buckskin'] - (s2 + 30))))] - H0 + 3.0)
    starts.append({'label': 'Buckskin-Slot', 'x': r1(p2[0]), 'z': r1(p2[1]), 'kurs': kurs(p2, q2), 'blick': [r1(q2[0]), y_blick2, r1(q2[1])],
                   'station_buckskin_m': float(s2), 'breite_5m_vor_verbreiterung': b2['b5'], 'breite_20m_vor_verbreiterung': b2['b20'],
                   'detail': 'Im Buckskin Gulch, anderthalb Kilometer vor der Mündung. Die Wände stehen eng, vor dir windet sich der Slot zur Paria.'})
    # Start 3: auf dem Rand über dem Kessel. Die Mündung liegt in einer engen, 100–130 m tiefen Schlucht (Wände steigen in 25–50 m um 70–100 m):
    # Kandidaten im 4-m-Gitter im Ring 60–500 m, mindestens 40 m über der Sohle, Neigung ≤ 25°. Zuerst nur die Sicht auf die Mündung
    # (Augenhöhe 2 m, sonst 10 m, sonst 30 m über dem Boden), unter diesen die Stelle mit den meisten frei sichtbaren Linienpunkten
    # (Paria −300 … +600, Buckskin −400 … −20), bei Gleichstand die nähere.
    F = gel.fein; fb = gel.f
    gz, gx = np.gradient(F, fb['schritt']); neig = np.degrees(np.arctan(np.hypot(gx, gz)))
    gxs, gzs = np.meshgrid(np.arange(-500, 501, 4.0), np.arange(-500, 501, 4.0))
    cx, cz = J[0] + gxs.ravel(), J[1] + gzs.ravel(); dJ = np.hypot(cx - J[0], cz - J[1])
    m = (dJ >= 60) & (dJ <= 500) & (cx > fb['x0'] + 2) & (cx < fb['x1'] - 2) & (cz > fb['z0'] + 2) & (cz < fb['z1'] - 2); cx, cz = cx[m], cz[m]
    Hc = gel.hoehe(cx, cz); ng = neig[np.round(cz - fb['z0']).astype(int), np.round(cx - fb['x0']).astype(int)]
    m = (Hc - H_sohle >= 40) & (ng <= 25) & np.isfinite(Hc); cx, cz, Hc, ng = cx[m], cz[m], Hc[m], ng[m]
    ziele = [J] + [bei('paria', s) for s in range(-300, 601, 30) if s != 0] + [bei('buckskin', s) for s in range(-400, -19, 30)]
    ziele = np.array(ziele); Hz = gel.hoehe(ziele[:, 0], ziele[:, 1]) + 2.0

    def frei_sicht(x, z, h, zz, hz):
        """Für Augpunkte (x, z, h) je Ziel (zz, hz): frei, wenn das Gelände zwischen 3 m nach dem Auge und 3 m vor dem Ziel unter der Sichtlinie (+0,3 m) bleibt."""
        ergebnis = np.zeros((len(x), len(zz)), bool)
        for i in range(0, len(x), 400):
            xa, za, ha = x[i:i + 400], z[i:i + 400], h[i:i + 400]
            for j, (tx, tz) in enumerate(zz):
                L = np.hypot(tx - xa, tz - za); n = int(L.max() / 0.75) + 2; t = np.linspace(0, 1, n)[None, :]
                X = xa[:, None] + (tx - xa)[:, None] * t; Z = za[:, None] + (tz - za)[:, None] * t
                Hl = ha[:, None] + (hz[j] - ha)[:, None] * t; Hg = gel.hoehe(X, Z)
                d = L[:, None] * t; rand = (d > 3) & (d < L[:, None] - 3)
                ergebnis[i:i + 400, j] = ~np.any(rand & (Hg > Hl + 0.3), axis=1)
        return ergebnis
    auge = None
    for a_ in (2.0, 10.0, 30.0):
        sJ = frei_sicht(cx, cz, Hc + a_, ziele[:1], Hz[:1])[:, 0]
        if sJ.any(): auge = a_; break
    if auge is None: raise SystemExit('kein Randpunkt mit Sicht auf die Mündung gefunden (Auge bis 30 m)')
    sel = np.where(sJ)[0]; sicht = frei_sicht(cx[sel], cz[sel], Hc[sel] + auge, ziele, Hz)
    wert = sicht.sum(1) - np.hypot(cx[sel] - J[0], cz[sel] - J[1]) / 1000
    i3 = sel[int(np.argmax(wert))]; p3 = np.r_[cx[i3], cz[i3]]; n3 = int(sicht[int(np.argmax(wert))].sum())
    nach_hoehe = {'%d' % a_: int(frei_sicht(cx[i3:i3 + 1], cz[i3:i3 + 1], Hc[i3:i3 + 1] + a_, ziele, Hz).sum()) for a_ in (2, 10, 30, 60)}
    starts.append({'label': 'Rand über dem Kessel', 'x': r1(p3[0]), 'z': r1(p3[1]), 'kurs': kurs(p3, J), 'blick': [r1(J[0]), r2(H_sohle - H0), r1(J[1])],
                   'ueber_sohle_m': r1(Hc[i3] - H_sohle), 'neigung_grad': r1(ng[i3]), 'abstand_muendung_m': r1(np.hypot(*(p3 - J))),
                   'sicht': {'auge_ueber_boden_m': auge, 'kandidaten': int(len(cx)), 'sehen_muendung': int(len(sel)), 'sichtbare_ziele': nach_hoehe['%d' % auge], 'ziele': int(len(ziele)),
                             'sichtbare_ziele_nach_augenhoehe_m': nach_hoehe},
                   'detail': 'Auf dem Rand über dem Mündungskessel, %d m über der Sohle. Vor dir fällt die Wand zur Mündung ab, unten treffen sich Buckskin Gulch und Paria.'
                             % round(Hc[i3] - H_sohle)})
    for s_ in starts:
        s_['gelaende_y'] = r2(gel.hoehe(s_['x'], s_['z']) - H0)
        if s_['blick'][1] is None: s_['blick'][1] = r1(gel.hoehe(s_['blick'][0], s_['blick'][2]) - H0 + 3.0)
    # Decke: höchster Punkt im fliegbaren Rechteck + 150 m, auf 10 m aufgerundet (wie Cinque)
    rr = gel.grob[(KARTE['z0'] - r['z0']) // 2:(KARTE['z1'] - r['z0']) // 2 + 1, (KARTE['x0'] - r['x0']) // 2:(KARTE['x1'] - r['x0']) // 2 + 1]
    iw, ic = np.unravel_index(np.nanargmax(rr), rr.shape); Hmax = float(rr[iw, ic])
    decke = {'y': float(math.ceil((Hmax - H0 + 150) / 10) * 10), 'hoechster_punkt': {'x': float(KARTE['x0'] + 2 * ic), 'z': float(KARTE['z0'] + 2 * iw), 'H': r2(Hmax), 'y': r2(Hmax - H0)},
             'bedeutung': 'höchster Punkt im fliegbaren Rechteck + 150 m, auf 10 m aufgerundet (Vorschlag wie Cinque)'}
    # Abschnitt ±300 m muss im Feinbereich liegen
    A2 = np.vstack([linien['buckskin'][(stat['buckskin'] >= ABSCHNITT['buckskin_von_m'])], linien['paria'][(stat['paria'] >= ABSCHNITT['paria_von_m']) & (stat['paria'] <= ABSCHNITT['paria_bis_m'])]])
    pruefung['abschnitt_abstand_zum_feinrand_m'] = r1(min(A2[:, 0].min() - FEIN['x0'], FEIN['x1'] - A2[:, 0].max(), A2[:, 1].min() - FEIN['z0'], FEIN['z1'] - A2[:, 1].max()))
    pruefung['abschnitt_im_feinbereich_mit_300m'] = bool(pruefung['abschnitt_abstand_zum_feinrand_m'] >= RAND_FEIN)
    innen = lambda Q: (Q[:, 0] >= FEIN['x0']) & (Q[:, 0] <= FEIN['x1']) & (Q[:, 1] >= FEIN['z0']) & (Q[:, 1] <= FEIN['z1'])
    pruefung['feinbereich_deckt_stationen'] = {k: [r1(stat[k][innen(linien[k])].min()), r1(stat[k][innen(linien[k])].max())] for k in linien}
    pruefung['talweg_kosten'] = {'paria': r1(cp), 'buckskin': r1(cb)}
    for k, (a_, b_) in (('buckskin', (ABSCHNITT['buckskin_von_m'], ABSCHNITT['buckskin_bis_m'])), ('paria', (ABSCHNITT['paria_von_m'], ABSCHNITT['paria_bis_m']))):
        _, br = sohle_bruecken(stat[k], sohle[k], 100.0, 3.0)
        br = [q for q in br if q[1] >= a_ and q[0] <= b_]
        pruefung['sohle_bruecken_' + k] = {'abschnitte': len(br), 'laenge_m': r1(sum(q[1] - q[0] + 2 for q in br)), 'hoechstens_m': r1(max([q[2] for q in br], default=0.0)),
                                           'liste_von_bis_hoehe': [[r1(q[0]), r1(q[1]), r1(q[2])] for q in br]}
    pruefung['sohle_bruecken_bedeutung'] = ('Stellen im Probe-Abschnitt, an denen die Sohle des DGM mehr als 3 m über ihrer Umgebung liegt (25-%-Quantil über 100 m): '
                                            'im engen Buckskin überbrückt das Lidar-DGM dort den Grund (oder Klemmblöcke); Stationen in m, Höhe über der Hüllkurve in m')

rahmen = {
    'id': 'paria', 'name': 'Paria Canyon', 'ordner': 'paria/', 'karte': 'paria', 'anzeige': 'Paria Canyon', 'knopf': 'Paria', 'kartenplatz': 6, 'map': 'paria',
    'stand': datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat(), 'zustaendig': 'Workflow Paria-Probe, Baustein Daten und Rahmen',
    'lauf': 'zweiter Lauf (mit Höhen)' if MIT_HOEHEN else 'erster Lauf (nur OSM, H0 offen)',
    'crs': 'EPSG:6341', 'crs_name': 'NAD83(2011) / UTM zone 12N (Gitternord, ohne Drehung, ohne Maßstab)',
    'hoehe_crs': 'NAVD88 (EPSG:5703), Meter, orthometrisch wie USGS 3DEP',
    'ursprung': {'E0': E0, 'N0': N0, 'H0': H0, 'E': E0, 'N': N0, 'H': H0},
    'umrechnung': {'x': 'E - %.0f' % E0, 'z': '%.0f - N' % N0, 'y': 'H - %s' % ('H0' if H0 is None else '%.0f' % H0),
                   'E': 'x + %.0f' % E0, 'N': '%.0f - z' % N0, 'H': 'y + %s' % ('H0' if H0 is None else '%.0f' % H0),
                   'azimut': 'Azimut im Spiel = Gitter-Azimut = wahrer Azimut - (%.4f) Grad, also wahrer Azimut + %.2f Grad' % (KONV, -KONV),
                   'massstab': 'UTM-Maßstab %.6f am Ursprung (ignoriert)' % faktoren.meridional_scale,
                   'lonlat': 'pyproj Transformer.from_crs(4326, 6341, always_xy=True) -> (E, N), dann x = E - E0, z = N0 - N',
                   'datum': 'USGS 3DEP und NAIP tragen EPSG:26912 (NAD83 / UTM 12N) im GeoTIFF, laut 3DEP-Index beide Messprojekte EPSG:6341; Zahlen unverändert übernommen',
                   'python': 'daten/paria/umrechnung.py (spiel(E, N, H) -> (x, y, z), utm(x, z, y) -> (E, N, H), gitter_azimut(wahr))'},
    'bezug_h': H0, 'bezugNhn': H0, 'konvergenz_grad': KONV, 'meridiankonvergenz_grad': KONV,
    'rechteck': {**KARTE, 'bounds': [RECHTECK_HALB, RECHTECK_HALB], 'center': [0, 0],
                 'bedeutung': 'fliegbar, Kartenrand (Mitte x 0, z 0, halbe Seiten %d / %d); %d m innerhalb des groben Blocks' % (RECHTECK_HALB, RECHTECK_HALB, HALB - RECHTECK_HALB)},
    'raster': {**RASTER, 'schritt': 2.0, 'punkte': [2 * HALB // 2 + 1, 2 * HALB // 2 + 1], 'kacheln_512': [2 * HALB // KACHEL, 2 * HALB // KACHEL],
               'E': [E0 - HALB, E0 + HALB], 'N': [N0 - HALB, N0 + HALB],
               'bedeutung': 'grober Block 2 m (hoehe.bin Block 1), Bodenbild karte; außerhalb nichts (keine Fernkulisse, Dunst verdeckt den Rand)'},
    'fein': {**FEIN, 'schritt': 1.0, 'punkte': [FEIN['x1'] - FEIN['x0'] + 1, FEIN['z1'] - FEIN['z0'] + 1],
             'kacheln_512': [(FEIN['x1'] - FEIN['x0']) // KACHEL, (FEIN['z1'] - FEIN['z0']) // KACHEL],
             'E': [E0 + FEIN['x0'], E0 + FEIN['x1']], 'N': [N0 - FEIN['z1'], N0 - FEIN['z0']],
             'bedeutung': 'feiner Block 1 m (hoehe.bin Block 2) in ganzen 512-m-Kacheln des groben Rasters, deckt den Probe-Abschnitt ±%d m; feine Bodenbilder' % RAND_FEIN},
    'mitte': {'x': 0, 'z': 0, 'bedeutung': 'Mittelpunkt für Kreise (wie Teufelsberg/Cinque)'},
    'decke': decke,
    'muendung': muendung,
    'abschnitt': {**ABSCHNITT, 'bedeutung': 'Probe-Abschnitt in Stationen der Mittellinien (0 = Mündung, flussauf negativ): Buckskin die letzten 2 km, Paria 0,5 km flussauf bis 2,5 km flussab'},
    'mittellinien_info': {'schritt_m': 2.0, 'station0_m': {k: r1(stat[k][0]) for k in stat}, 'station_ende_m': {k: r1(stat[k][-1]) for k in stat},
                          'punkte': {k: int(len(linien[k])) for k in linien},
                          'station_bedeutung': 'Punkt i hat die Station station0_m + 2 · i (0 = Mündung, flussauf negativ, flussab positiv); beide Linien in Fließrichtung, der letzte Buckskin-Punkt ist die Mündung',
                          'herkunft': ('OSM-Wege 589106958 (Buckskin), 1086758235 + 682277303 (Paria), auf die Sohle gelegt: Talweg im 2-m-Gitter, dann Mitte des Sohlbands '
                                       '(Buckskin 1 m, Paria 1,5 m über der Sohle) aus Querprofilen im 1-m-Block, wo vorhanden' if MIT_HOEHEN else
                                       'OSM-Wege 589106958 (Buckskin), 1086758235 + 682277303 (Paria), nur verdichtet (erster Lauf)'),
                          'abweichung_zu_osm_m': abweichung or None, 'sohle': sohle_info or None, 'im_raster': 'nur der zusammenhängende Teil im Raster (4 m Abstand zur Kante)'},
    'mittellinien': {k: [[r1(a), r1(b)] for a, b in linien[k]] for k in ('buckskin', 'paria')},
    'starts': starts,
    'staatsgrenze': {'breite_grad': 37.0, 'linie': grenze, 'osm_linie': grenze_osm or None,
                     'bedeutung': 'linie = Breitenkreis 37° 00′ N; osm_linie = Landesgrenze Utah/Arizona laut OpenStreetMap (admin_level 4), hier 120–130 m nördlich davon. '
                                  'Utah nördlich (kleineres z), Arizona südlich; die Mündung liegt in Utah. Messprojekte und NAIP-Bilder enden an der vermessenen Grenze, nicht am Breitenkreis'},
    'pruefung': pruefung,
    'quellen': ['USGS 3DEP 1 m: UT_StatewideKane_2020_A20 (Messprojekt UT_KaneCo_2019, QL2) und AZ_CentralCoconino_B22 (AZ_CenCoconino_1_B22, QL1), gemeinfrei',
                'USDA NAIP über den NAIP-Dienst der USGS (Arizona 2023 0,3 m, Utah 2021 0,6 m), gemeinfrei, Nennung erbeten',
                'OpenStreetMap-Mitwirkende (ODbL): Wasserläufe Paria River und Buckskin Gulch, Landesgrenze Utah/Arizona'],
    'lizenzen': [
        {'quelle': 'USGS 3D Elevation Program (3DEP), 1-m-DGM UT_StatewideKane_2020_A20 (veröffentlicht 11.06.2021) und AZ_CentralCoconino_B22 (14.06.2024), '
                   'abgerufen über https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer; Messprojekte, Flugzeiten und Geoide aus dem 3DEP-Index '
                   '(https://index.nationalmap.gov/arcgis/rest/services/3DEPElevationIndex/MapServer, Ebene 24), Originalkacheln für die Nahtprüfung von https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/',
         'lizenz': 'gemeinfrei (US Public Domain; „free of charge and without use restrictions“; Metadaten Kane: „Use constraints: None“)',
         'url': 'https://www.usgs.gov/3d-elevation-program/about-3dep-products-services', 'nennung': 'Höhen: U.S. Geological Survey, 3D Elevation Program (3DEP)'},
        {'quelle': 'USDA National Agriculture Imagery Program (NAIP): Arizona 2023 (0,3 m), Utah 2021 (0,6 m), abgerufen über https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer',
         'lizenz': 'gemeinfrei (US Public Domain); die Metadaten bitten um Nennung des Aerial Photography Field Office',
         'url': 'https://naip-usdaonline.hub.arcgis.com/', 'nennung': 'Luftbild: USDA Farm Production and Conservation Business Center, Aerial Photography Field Office (NAIP)'},
        {'quelle': 'OpenStreetMap, Wege 589106958 (Buckskin Gulch), 1086758235 und 682277303 (Paria River), Knoten 5600433672, über https://api.openstreetmap.org/api/0.6/; '
                   'Landesgrenze Utah/Arizona (boundary=administrative, admin_level 4, Wege 386564259, 386564261, 386564269, 386564273) über https://overpass-api.de/api/interpreter',
         'lizenz': 'ODbL 1.0', 'url': 'https://www.openstreetmap.org/copyright', 'nennung': '© OpenStreetMap-Mitwirkende (ODbL)'}],
    'dateien': {'dgm_grob': 'dl/hoehen/dgm_grob_2m.tif: Rasterbereich, 2 m, Float32, Wert = H über NAVD88, Pixelmitte = Gitterpunkt, Zeile 0 = z0 (Norden), EPSG:6341',
                'dgm_fein': 'dl/hoehen/dgm_fein_1m.tif: Feinbereich, 1 m, sonst wie dgm_grob',
                'luftbild_grob': 'dl/luftbild/luftbild_grob_2m.tif: RGB, 2 m/Pixel, Bildkanten = Rasterbereich, erste Zeile = Norden',
                'luftbild_fein': 'dl/luftbild/luftbild_fein_0p5m.tif: RGB, 0,5 m/Pixel, Bildkanten = Feinbereich',
                'luftbild_info': 'dl/luftbild/luftbild.json (Jahrgang, Auflösung, Aufnahmetag je Teil)',
                'pruefung': 'pruefung_hoehen.json (NoData, Quellen je Fläche, Höhennaht Utah/Arizona, Querschnitte, Sohlbrücken, Lage und Bildnaht des Luftbilds)',
                'kontrolle': 'kontrolle/*.jpg (Schummerung und Luftbild mit Linien, Abschnitt, Starts; Ausschnitte um die Mündung)'},
    'hinweis': 'Ursprung auf 100 m gerundet nahe dem OSM-Mündungsknoten; H0 = Sohlenhöhe der Paria an der Mündung, ganze Meter. Startpunkte: y beim Laden = Gelände + 1,5 (wie Cinque).',
}


def schreiben(obj, ziel):
    """JSON mit Einrückung; reine Zahlenlisten (Punkte, bounds, blick) stehen auf einer Zeile, Punktlisten also ein Punkt je Zeile."""
    import re
    zahl = r'(?:-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|null|true|false)'
    text = json.dumps(obj, ensure_ascii=False, indent=1)
    text = re.sub(r'\[\s*(' + zahl + r'(?:,\s*' + zahl + r')*)\s*\]', lambda m: '[' + ', '.join(re.split(r',\s*', m.group(1))) + ']', text)
    open(ziel + '.neu', 'w', encoding='utf-8').write(text + '\n'); os.replace(ziel + '.neu', ziel)


schreiben(rahmen, ZIEL)
json.dump({'stand': rahmen['stand'], 'herkunft': 'OSM nur verdichtet, 2 m, gleiche Stationen-Regel', 'station0_m': {k: r1(osm_stat[k][0]) for k in osm_stat},
           'mittellinien': {k: [[r1(a), r1(b)] for a, b in osm_linien[k]] for k in osm_linien}}, open(os.path.join(ROH, 'mittellinien_osm.json'), 'w'), ensure_ascii=False)
lb = os.path.join(ROH, 'dl', 'luftbild', 'luftbild.json')
if os.path.exists(lb):
    li = json.load(open(lb, encoding='utf-8'))
    rahmen['luftbild'] = {k: [{'staat': t_['staat'], 'jahr': t_['jahr'], 'aufloesung_m': t_['aufloesung_m'], 'aufnahme': t_['aufnahme'], 'anteil_sichtbar_prozent': t_['anteil_sichtbar_prozent']}
                              for t_ in v['teile'] if t_['anteil_sichtbar_prozent'] > 0] for k, v in li['bloecke'].items()}
    rahmen['luftbild']['bedeutung'] = 'sichtbare Teile je Bild nach Mosaikregel des NAIP-Dienstes (neuester Jahrgang oben); Einzelheiten dl/luftbild/luftbild.json'
    schreiben(rahmen, ZIEL)
kurz = {k: v for k, v in rahmen.items() if k not in ('mittellinien', 'staatsgrenze')}
print(json.dumps(kurz, ensure_ascii=False, indent=1)[:6000])
