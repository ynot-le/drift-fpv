# Prüft Höhen und Luftbild der Probe „Paria Canyon“ (Karte 6) und schreibt <roh>/pruefung_hoehen.json und Kontrollbilder nach <roh>/kontrolle/:
#   - NoData je Block, grober Block = jeder zweite Punkt des feinen (gleiche Werte erwartet)
#   - Quelle je Fläche: Gültigkeit beider Messprojekte (Übersicht 8 m), Wahl des Dienstes in der Überlappung, Messprojekte laut 3DEP-Index
#   - Naht Utah/Arizona: Höhenversatz UT − AZ in der Überlappung um 37° N auf den Originalpixeln, getrennt nach Paria-Sohle (tiefster Punkt je
#     Querprofil in beiden Projekten), Hochfläche (Neigung < 6°, > 200 m von den Linien) und gesamt; dazu die Stufe an der Umschaltlinie des Dienstes
#   - Sohlenhöhe an der Mündung, Querschnitte Buckskin (10 Stellen im Abschnitt und alle 10 m) und Paria: Breite auf +5 m und +20 m über der Sohle, Tiefe
#   - Lage des Luftbilds gegen das Gelände (Phasenkorrelation von Bildkanten und Hangneigung, nur Schätzung)
# Aufruf (Mac mini, rechenlastig): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I hoehen_pruefen.py <roh/paria>
import datetime, json, math, os, sys, zoneinfo
import numpy as np, rasterio
from scipy.ndimage import map_coordinates, gaussian_filter, binary_dilation
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gelaende_werkzeug import Gelaende, stationen, verdichten, glaetten, normalen, profile, band, breite, sohle_bruecken

ROH = os.path.abspath(sys.argv[1]); DL = os.path.join(ROH, 'dl'); KO = os.path.join(ROH, 'kontrolle'); os.makedirs(KO, exist_ok=True)
R = json.load(open(os.path.join(ROH, 'RAHMEN.json'), encoding='utf-8'))
E0, N0, H0 = R['ursprung']['E0'], R['ursprung']['N0'], R['ursprung']['H0']
if H0 is None: raise SystemExit('RAHMEN.json aus dem ersten Lauf: erst rahmen.py --hoehen')
gel = Gelaende(ROH, R); r, f = R['raster'], R['fein']
L = {k: np.array(v, float) for k, v in R['mittellinien'].items()}
S = {k: R['mittellinien_info']['station0_m'][k] + 2.0 * np.arange(len(L[k])) for k in L}
r1 = lambda v: None if v is None else round(float(v), 1)
r2 = lambda v: None if v is None else round(float(v), 2)
erg = {'stand': datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat(), 'rahmen': {'E0': E0, 'N0': N0, 'H0': H0}}


def stat(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    if not len(a): return None
    return {'n': int(len(a)), 'median': r2(np.median(a)), 'mittel': r2(a.mean()), 'p5': r2(np.percentile(a, 5)), 'p95': r2(np.percentile(a, 95)),
            'min': r2(a.min()), 'max': r2(a.max())}


# ------------------------------------------------ NoData, grob gegen fein
nd = {}
for name, a, b in (('grob', gel.grob, r), ('fein', gel.fein, f)):
    m = ~np.isfinite(a); e = {'punkte': int(a.size), 'nan_punkte': int(m.sum()), 'nan_prozent': round(100 * m.mean(), 4), 'H_min': r2(np.nanmin(a)), 'H_max': r2(np.nanmax(a))}
    if m.any():
        w, c = np.where(m); s = b['schritt']
        e['nan_grenzen_xz'] = [r1(b['x0'] + c.min() * s), r1(b['x0'] + c.max() * s), r1(b['z0'] + w.min() * s), r1(b['z0'] + w.max() * s)]
    nd[name] = e
rows = (np.arange(f['z0'], f['z1'] + 1, 2) - r['z0']) // 2; cols = (np.arange(f['x0'], f['x1'] + 1, 2) - r['x0']) // 2
d = gel.grob[np.ix_(rows, cols)] - gel.fein[::2, ::2]
nd['grob_gegen_fein'] = {'punkte': int(np.isfinite(d).sum()), 'betrag_median_m': r2(np.nanmedian(np.abs(d))), 'betrag_max_m': r2(np.nanmax(np.abs(d))),
                         'anteil_unter_1cm_prozent': round(100 * float(np.mean(np.abs(d[np.isfinite(d)]) < 0.01)), 3)}
erg['nodata'] = nd

# ------------------------------------------------ Quelle je Fläche
NA = os.path.join(DL, 'hoehen', 'naht')
gm = {}
for k in ('ut', 'az'):
    with rasterio.open(os.path.join(NA, 'gueltig_%s_8m.tif' % k)) as dd: gm[k] = dd.read(1); t8 = dd.transform
H8, W8 = gm['ut'].shape
cx = t8.c + 4 + 8 * np.arange(W8) - E0; cz = N0 - (t8.f - 4 - 8 * np.arange(H8))
X8, Z8 = np.meshgrid(cx, cz)
quelle = {}
for name, b in (('raster', r), ('fein', f)):
    m = (X8 >= b['x0']) & (X8 <= b['x1']) & (Z8 >= b['z0']) & (Z8 <= b['z1']); u = gm['ut'][m] == 1; a = gm['az'][m] == 1
    quelle[name] = {'nur_utah_prozent': round(100 * float(np.mean(u & ~a)), 2), 'nur_arizona_prozent': round(100 * float(np.mean(a & ~u)), 2),
                    'beide_prozent': round(100 * float(np.mean(u & a)), 2), 'keine_prozent': round(100 * float(np.mean(~u & ~a)), 2)}
# Grenzen der Gültigkeit je Projekt (z-Bereich der Überlappung)
ub = Z8[gm['ut'] == 1]; ab = Z8[gm['az'] == 1]
quelle['utah_gueltig_bis_z'] = r1(ub.max() if len(ub) else None); quelle['arizona_gueltig_ab_z'] = r1(ab.min() if len(ab) else None)
# Streifen (Originalpixel) und Wahl des Dienstes
st = {}
for k in ('ut', 'az'):
    with rasterio.open(os.path.join(NA, 'streifen_%s_1m.tif' % k)) as dd: st[k] = dd.read(1).astype('float64'); tS = dd.transform
SL, SO = tS.c, tS.f                                           # Pixelkanten: Mitte von Pixel (i, j) bei E = SL + 0.5 + j, N = SO − 0.5 − i
Hs, Ws = st['ut'].shape
M = {k: (v[:-1, :-1] + v[1:, :-1] + v[:-1, 1:] + v[1:, 1:]) / 4 for k, v in st.items()}   # 2×2-Mittel = Gitterpunkte E = SL + 1 + j, N = SO − 1 − i
xs = SL + 1 + np.arange(Ws - 1) - E0; zs = N0 - (SO - 1 - np.arange(Hs - 1))
# fein: Punkte des Streifens im Feinbereich
ci = np.where((xs >= f['x0']) & (xs <= f['x1']))[0]; wi = np.where((zs >= f['z0']) & (zs <= f['z1']))[0]
svc = gel.fein[np.ix_((zs[wi] - f['z0']).astype(int), (xs[ci] - f['x0']).astype(int))]
mu, ma = M['ut'][np.ix_(wi, ci)], M['az'][np.ix_(wi, ci)]
beide = np.isfinite(mu) & np.isfinite(ma) & np.isfinite(svc); verschieden = beide & (np.abs(mu - ma) > 0.05)
gleich_ut = verschieden & (np.abs(svc - mu) < 0.02); gleich_az = verschieden & (np.abs(svc - ma) < 0.02)
wahl = {'punkte_beide_gueltig_und_verschieden': int(verschieden.sum()), 'dienst_gleich_utah': int(gleich_ut.sum()), 'dienst_gleich_arizona': int(gleich_az.sum()),
        'nur_utah_gueltig_dienst_gleich_utah_prozent': None, 'nur_arizona_gueltig_dienst_gleich_arizona_prozent': None}
nu = np.isfinite(mu) & ~np.isfinite(ma) & np.isfinite(svc); na_ = ~np.isfinite(mu) & np.isfinite(ma) & np.isfinite(svc)
if nu.any(): wahl['nur_utah_gueltig_dienst_gleich_utah_prozent'] = round(100 * float(np.mean(np.abs(svc[nu] - mu[nu]) < 0.02)), 2)
if na_.any(): wahl['nur_arizona_gueltig_dienst_gleich_arizona_prozent'] = round(100 * float(np.mean(np.abs(svc[na_] - ma[na_]) < 0.02)), 2)
# Umschaltlinie: je Spalte die nördlichste Zeile, ab der der Dienst Arizona zeigt (im Feinbereich)
umsch = []
for j in range(len(ci)):
    a_ = np.where(gleich_az[:, j])[0]
    if len(a_): umsch.append(zs[wi][a_.min()])
umsch = np.array(umsch)
wahl['umschaltung_z'] = stat(umsch)
# Lage der Umschaltlinie gegen die Gültigkeitsgrenze von Utah (je Spalte südlichste gültige Utah-Zeile)
ugrenze = np.array([zs[wi][np.where(np.isfinite(mu[:, j]))[0].max()] for j in range(len(ci)) if np.isfinite(mu[:, j]).any()])
wahl['utah_gueltig_bis_z_streifen'] = stat(ugrenze)
quelle['dienst_in_ueberlappung'] = wahl
# Messprojekte laut 3DEP-Index
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
idx = json.load(open(os.path.join(DL, 'dienste', 'index_lidar.json')))
proj = []
for feat in idx['features']:
    a = feat['attributes']; g = unary_union([Polygon(ring).buffer(0) for ring in feat['geometry']['rings']])
    e = {'workunit': a['workunit'], 'projekt': a['project'], 'ql': a['ql'], 'verfahren': a['p_method'], 'dgm_m': a['dem_gsd_meters'], 'horiz_crs': a['horiz_crs'], 'vert_crs': a['vert_crs'],
         'geoid': a['geoid'], 'flug': [datetime.datetime.fromtimestamp(a['collect_start'] / 1000, datetime.timezone.utc).date().isoformat(),
                                        datetime.datetime.fromtimestamp(a['collect_end'] / 1000, datetime.timezone.utc).date().isoformat()]}
    for name, b in (('raster', r), ('fein', f)):
        B_ = box(E0 + b['x0'], N0 - b['z1'], E0 + b['x1'], N0 - b['z0']); e['anteil_%s_prozent' % name] = round(100 * g.intersection(B_).area / B_.area, 2)
    gg = g.intersection(box(E0 + r['x0'], N0 - r['z1'], E0 + r['x1'], N0 - r['z0']))
    e['z_bereich_im_raster'] = [r1(N0 - gg.bounds[3]), r1(N0 - gg.bounds[1])] if gg.area > 0 else None
    proj.append(e)
quelle['index_messprojekte'] = proj
erg['quelle'] = quelle

# ------------------------------------------------ Naht: Versatz UT − AZ in der Überlappung
du = st['ut'] - st['az']; ok = np.isfinite(du)
naht = {'gesamt': stat(du[ok])}
# Hochfläche: Neigung < 6° in beiden, > 200 m von beiden Linien
gy, gx = np.gradient(np.where(np.isfinite(st['az']), st['az'], np.nan)); neig = np.degrees(np.arctan(np.hypot(gx, gy)))
from scipy.spatial import cKDTree
baum = cKDTree(np.vstack([L['paria'], L['buckskin']]))
Xp = SL + 0.5 + np.arange(Ws) - E0; Zp = N0 - (SO - 0.5 - np.arange(Hs))
XX, ZZ = np.meshgrid(Xp[::4], Zp[::4]); dl, _ = baum.query(np.c_[XX.ravel(), ZZ.ravel()]); dl = dl.reshape(XX.shape)
hoch = ok[::4, ::4] & (neig[::4, ::4] < 6) & (dl > 200)
naht['hochflaeche'] = stat(du[::4, ::4][hoch])
# Hochfläche nach Ost-West-Dritteln (Kippung?)
drittel = {}
for i, (a, b) in enumerate(((r['x0'], -1024), (-1024, 1024), (1024, r['x1']))):
    m = hoch & (XX >= a) & (XX < b); drittel['x_%d_bis_%d' % (a, b)] = stat(du[::4, ::4][m])
naht['hochflaeche_nach_x'] = drittel
# Paria-Sohle: tiefster Punkt je Querprofil (±12 m) in beiden Projekten an jeder Linienstation in der Überlappung
Qp = L['paria']; Np = normalen(glaetten(Qp, 6.0, 2.0)); uu = np.arange(-12, 12.01, 0.25)
Xq = Qp[:, 0, None] + uu[None] * Np[:, 0, None]; Zq = Qp[:, 1, None] + uu[None] * Np[:, 1, None]
rr_ = (SO - 0.5) - (N0 - Zq); cc_ = (E0 + Xq) - (SL + 0.5)
sohle = {}
for k in ('ut', 'az'):
    v = map_coordinates(st[k], [rr_, cc_], order=1, mode='constant', cval=np.nan)
    sohle[k] = np.where(np.isfinite(v).all(1), np.nanmin(v, axis=1), np.nan)
ds = sohle['ut'] - sohle['az']; m = np.isfinite(ds)
naht['paria_sohle'] = {**(stat(ds[m]) or {}), 'stationen_m': [r1(S['paria'][m].min()), r1(S['paria'][m].max())] if m.any() else None}
# Stufe an der Umschaltlinie: je Spalte des Feinbereichs der Versatz der 2×2-Mittel an der ersten Arizona-Zeile
stufe = []
for j in range(len(ci)):
    a_ = np.where(gleich_az[:, j])[0]
    if len(a_):
        i = a_.min(); v = mu[i, j] - ma[i, j]
        if np.isfinite(v): stufe.append(v)
naht['stufe_an_umschaltlinie'] = stat(stufe)
naht['bedeutung'] = 'UT − AZ in m (positiv: Utah höher); Originalpixel beider 1-m-DGM; Utah GEOID12B, Arizona GEOID18'
erg['naht'] = naht

# ------------------------------------------------ Sohle an der Mündung
mu_ = R['muendung']; xx, zz = np.meshgrid(np.arange(-5, 5.1, .5), np.arange(-5, 5.1, .5))
hm = gel.hoehe(mu_['x'] + xx, mu_['z'] + zz)
erg['muendung'] = {'x': mu_['x'], 'z': mu_['z'], 'H_sohle_rahmen': mu_['H_sohle'], 'H_min_5m': r2(np.nanmin(hm)), 'H0': H0, 'osm_abstand_m': mu_['osm_knoten']['abstand_m']}


# ------------------------------------------------ Querschnitte
def querschnitte(k, stationen_, halb, mm, du_=0.25):
    Q = L[k]; Nrm = normalen(glaetten(Q, 6.0, 2.0)); aus = []
    for s in stationen_:
        i = int(np.argmin(np.abs(S[k] - s))); u, Hp = profile(gel, Q[i:i + 1], Nrm[i:i + 1], halb, du_); p = Hp[0]
        b = band(u, p, mm, 5.0)
        if b is None: aus.append({'station_m': float(s), 'fehlt': True}); continue
        so = b[0]; links, rechts = np.nanmax(p[u < 0]), np.nanmax(p[u > 0])
        aus.append({'station_m': float(s), 'x': r1(Q[i, 0]), 'z': r1(Q[i, 1]), 'sohle_H': r2(so), 'sohle_y': r2(so - H0),
                    'sohle_versatz_zur_linie_m': r1(b[1]), 'linie_ueber_sohle_m': r2(p[np.argmin(np.abs(u))] - so),
                    'breite_5m': r1(breite(u, p, mm, 5.0)), 'breite_20m': r1(breite(u, p, mm, 20.0)),
                    'tiefe_niedrigerer_rand_m': r1(min(links, rechts) - so), 'tiefe_hoeherer_rand_m': r1(max(links, rechts) - so), 'profil_halb_m': halb})
    return aus


ab = R['abschnitt']
qb = querschnitte('buckskin', np.arange(ab['buckskin_von_m'] + 100, ab['buckskin_bis_m'], 200), 150.0, 5.0)
qp = querschnitte('paria', [-400, -200, 0, 250, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500], 400.0, 15.0, 0.5)
dicht = querschnitte('buckskin', np.arange(ab['buckskin_von_m'], ab['buckskin_bis_m'] - 20, 10), 150.0, 5.0)


def zusammen(liste):
    b5 = [q['breite_5m'] for q in liste if not q.get('fehlt') and q['breite_5m'] is not None]
    b20 = [q['breite_20m'] for q in liste if not q.get('fehlt') and q['breite_20m'] is not None]
    t = [q['tiefe_niedrigerer_rand_m'] for q in liste if not q.get('fehlt')]
    return {'stellen': len(liste), 'breite_5m': stat(b5), 'breite_20m': stat(b20),
            'linie_abstand_zur_tiefsten_stelle_m': stat([abs(q['sohle_versatz_zur_linie_m']) for q in liste if not q.get('fehlt')]),
            'linie_ueber_sohle_m': stat([q['linie_ueber_sohle_m'] for q in liste if not q.get('fehlt')]),
            'breite_5m_offen': sum(1 for q in liste if not q.get('fehlt') and q['breite_5m'] is None),
            'breite_20m_offen': sum(1 for q in liste if not q.get('fehlt') and q['breite_20m'] is None), 'tiefe_niedrigerer_rand': stat(t),
            'anteil_breite_5m_2_bis_8_prozent': round(100 * float(np.mean([(2 <= v <= 8) for v in b5])), 1) if b5 else None}


# Sohle alle 2 m im Abschnitt: scheinbare Brücken (DGM überspannt den engen Slot) gegen die Hüllkurve
bruecken = {}
for k, (a_, b_, halb, mm) in (('buckskin', (ab['buckskin_von_m'], ab['buckskin_bis_m'], 30.0, 5.0)), ('paria', (ab['paria_von_m'], ab['paria_bis_m'], 120.0, 15.0))):
    Q = L[k]; m = (S[k] >= a_ - 60) & (S[k] <= b_ + 60); Nrm = normalen(glaetten(Q, 6.0, 2.0))[m]; Qm = Q[m]
    u, Hp = profile(gel, Qm, Nrm, halb, 0.25)
    so = np.array([(lambda b: b[0] if b else np.nan)(band(u, Hp[i], mm, 1.0)) for i in range(len(Qm))])
    hk, br = sohle_bruecken(S[k][m], so, 100.0, 3.0)
    br = [q for q in br if q[1] >= a_ and q[0] <= b_]
    hk1, br1 = sohle_bruecken(S[k][m], so, 100.0, 1.0)
    br1 = [q for q in br1 if q[1] >= a_ and q[0] <= b_]
    bruecken[k] = {'ueber_3m': {'abschnitte': len(br), 'laenge_m': r1(sum(q[1] - q[0] + 2 for q in br)), 'hoechstens_m': r1(max([q[2] for q in br], default=0.0)),
                                'liste_von_bis_hoehe': [[r1(q[0]), r1(q[1]), r1(q[2])] for q in br]},
                   'ueber_1m': {'abschnitte': len(br1), 'laenge_m': r1(sum(q[1] - q[0] + 2 for q in br1))},
                   'abschnitt_m': [a_, b_]}
erg['sohle_bruecken'] = dict(bruecken, bedeutung='Sohle (tiefster Punkt ±5 m bzw. ±15 m um die Linie, 1-m-Block, alle 2 m) gegen ihr 25-%-Quantil über 100 m; '
                                                 'Abschnitte mehr als 3 m (bzw. 1 m) darüber. Im Buckskin überspannt das DGM dort den 2–4 m schmalen Grund')

erg['querschnitte'] = {'buckskin_10_stellen': qb, 'buckskin_10_stellen_zusammen': zusammen(qb), 'buckskin_alle_10m_zusammen': zusammen(dicht),
                       'paria': qp, 'paria_zusammen': zusammen(qp),
                       'erwartung_recherche': 'Buckskin meist 2–8 m auf +5 m, 5–33 m auf +20 m, 61–116 m tief; Paria 17–46 m auf +5 m, 22–143 m auf +20 m',
                       'verfahren': 'Querprofil senkrecht zur geglätteten Mittellinie (σ 6 m), bilinear im 1-m-Block, Abtastung 0,25 m (Paria 0,5 m); Sohle = tiefster Punkt '
                                    'innerhalb 5 m (Paria 15 m) um die Linie; Breite = zusammenhängendes Band unter Sohle + 5 m bzw. + 20 m; Tiefe bis zum höchsten Punkt je Seite '
                                    'im Profil (Buckskin ±150 m, Paria ±400 m)'}

# ------------------------------------------------ Lage des Luftbilds gegen das Gelände (Schätzung)
# Je 512-m-Fenster: normierte Kreuzkorrelation (skimage match_template) zwischen der Helligkeit des Luftbilds (1 m) und einer Schummerung
# des 1-m-Blocks, Verschiebung bis ±20 m, Sonnenstand unbekannt: Azimut 90–270° in 30°-Schritten bei 50° Höhe, der beste zählt.
LB = os.path.join(DL, 'luftbild', 'luftbild_fein_0p5m.tif')
lage = None
if os.path.exists(LB):
    from skimage.feature import match_template
    with rasterio.open(LB) as dd: bild = dd.read().astype('float32')
    hell = bild.mean(0); hell = hell.reshape(hell.shape[0] // 2, 2, hell.shape[1] // 2, 2).mean((1, 3))   # 1 m, Pixelmitten auf x + 0,5, z + 0,5
    F_ = gel.fein; Fm = (F_[:-1, :-1] + F_[1:, :-1] + F_[:-1, 1:] + F_[1:, 1:]) / 4                       # Gelände an denselben Pixelmitten
    g_z, g_x = np.gradient(Fm); Hy = -g_z; Hx = g_x; nn = np.sqrt(1 + Hx ** 2 + Hy ** 2)
    def licht(az, el=50.0):
        A, E_ = math.radians(az), math.radians(el)
        return (-Hx * math.sin(A) * math.cos(E_) - Hy * math.cos(A) * math.cos(E_) + math.sin(E_)) / nn
    lichter = {az: licht(az) for az in range(90, 271, 30)}
    naht_z = [p_[1] for p_ in (R['staatsgrenze'].get('osm_linie') or [])]
    lage = {'verfahren': 'normierte Kreuzkorrelation zwischen Luftbild-Helligkeit (1 m) und Schummerung des 1-m-Blocks je 512-m-Fenster, Suche ±20 m, '
                         'Sonnenazimut 90–270° (der beste); positiv dx = Bild nach Osten verschoben, dz = nach Süden; gewertet nur Fenster mit Spitze ≥ 0,4',
            'fenster': []}
    R_ = 20
    for z0_ in range(0, Fm.shape[0] - 511, 512):
        for x0_ in range(0, Fm.shape[1] - 511, 512):
            gross = hell[z0_:z0_ + 512, x0_:x0_ + 512]
            if gross.std() < 1: continue
            best = None
            for az, li in lichter.items():
                tmpl = li[z0_ + R_:z0_ + 512 - R_, x0_ + R_:x0_ + 512 - R_]
                k = match_template(gross, tmpl)
                i, j = np.unravel_index(np.argmax(k), k.shape)
                if best is None or k[i, j] > best[0]: best = (float(k[i, j]), az, i, j, k)
            sp, az, i, j, k = best
            # Unterpixel: Parabel durch die Nachbarn
            di = 0.0 if i in (0, k.shape[0] - 1) else 0.5 * (k[i - 1, j] - k[i + 1, j]) / (k[i - 1, j] - 2 * k[i, j] + k[i + 1, j] + 1e-9)
            dj = 0.0 if j in (0, k.shape[1] - 1) else 0.5 * (k[i, j - 1] - k[i, j + 1]) / (k[i, j - 1] - 2 * k[i, j] + k[i, j + 1] + 1e-9)
            zm = f['z0'] + z0_ + 256
            lage['fenster'].append({'x0': int(f['x0'] + x0_), 'z0': int(f['z0'] + z0_), 'teil': 'Utah 2021' if zm < 40 else 'Arizona 2023',
                                    'dx': r1(j + dj - R_), 'dz': r1(i + di - R_), 'spitze': r2(sp), 'ohne_verschiebung': r2(k[R_, R_]), 'sonne_azimut': az,
                                    'am_rand': bool(i in (0, k.shape[0] - 1) or j in (0, k.shape[1] - 1))})
    for teil in ('Utah 2021', 'Arizona 2023', None):
        w = [q for q in lage['fenster'] if q['spitze'] >= 0.4 and not q['am_rand'] and (teil is None or q['teil'] == teil)]
        key = 'alle' if teil is None else teil
        if w:
            lage.setdefault('zusammen', {})[key] = {'fenster': len(w), 'dx_median': r1(np.median([q['dx'] for q in w])), 'dz_median': r1(np.median([q['dz'] for q in w])),
                                                    'dx_p10_p90': [r1(np.percentile([q['dx'] for q in w], 10)), r1(np.percentile([q['dx'] for q in w], 90))],
                                                    'dz_p10_p90': [r1(np.percentile([q['dz'] for q in w], 10)), r1(np.percentile([q['dz'] for q in w], 90))]}
erg['lage_luftbild'] = lage

# ------------------------------------------------ Bildnaht NAIP: Nordrand der Arizona-Bilder (liegen nach der Mosaikregel oben) und Südrand der Utah-Bilder
KN = os.path.join(DL, 'dienste', 'katalog_naip.json')
if os.path.exists(KN):
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    kat = json.load(open(KN)); teile = {}
    for f_ in kat['features']:
        at = f_['attributes']
        if at.get('Category') != 1: continue
        st = 'AZ' if '_030_2023' in at['Name'] or str(at.get('Year')) == '2023' else 'UT'
        teile.setdefault(st, []).append(unary_union([Polygon(ring).buffer(0) for ring in f_['geometry']['rings']]))
    az_, ut_ = unary_union(teile.get('AZ', [])), unary_union(teile.get('UT', []))
    naht = []
    for x in list(range(-3000, 3001, 250)) + [round(R['muendung']['x'])]:
        senk = LineString([(E0 + x, N0 - r['z1']), (E0 + x, N0 - r['z0'])])
        a_, u_ = senk.intersection(az_), senk.intersection(ut_)
        naht.append({'x': x, 'arizona_bild_ab_z': r1(N0 - a_.bounds[3]) if not a_.is_empty else None, 'utah_bild_bis_z': r1(N0 - u_.bounds[1]) if not u_.is_empty else None})
    erg['luftbild_naht'] = {'linie': sorted(naht, key=lambda q: q['x']), 'muendung_z': R['muendung']['z'],
                            'bedeutung': 'Bildnaht zwischen NAIP Utah 2021 (0,6 m, 05.09.2021) und Arizona 2023 (0,3 m, 14./15.07.2023): sichtbar ist Arizona ab z = arizona_bild_ab_z '
                                         '(nach Süden), nördlich davon Utah; die Utah-Bilder reichen bis utah_bild_bis_z (Überlappung zum Überblenden)'}

json.dump(erg, open(os.path.join(ROH, 'pruefung_hoehen.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ------------------------------------------------ Kontrollbilder
from PIL import Image, ImageDraw


def schummerung(a, s):
    gy_, gx_ = np.gradient(np.where(np.isfinite(a), a, np.nanmean(a)), s); az, al = math.radians(315), math.radians(45)
    hang_ = np.arctan(np.hypot(gx_, gy_)); asp = np.arctan2(-gx_, gy_)
    v = np.sin(al) * np.cos(hang_) + np.cos(al) * np.sin(hang_) * np.cos(az - asp)
    return np.clip(v * 255, 0, 255).astype('uint8')


def zeichnen(datei, grund, x0_, z0_, s, rahmen_fein=True, schnitte=True):
    im = Image.fromarray(grund).convert('RGB'); dr = ImageDraw.Draw(im)
    P = lambda x, z: ((x - x0_) / s, (z - z0_) / s)
    if rahmen_fein: dr.rectangle([P(f['x0'], f['z0']), P(f['x1'], f['z1'])], outline=(255, 210, 0), width=2)
    gr = R['staatsgrenze']['linie']; dr.line([P(*q) for q in gr], fill=(255, 255, 255), width=1)
    if R['staatsgrenze'].get('osm_linie'): dr.line([P(*q) for q in R['staatsgrenze']['osm_linie']], fill=(255, 140, 0), width=1)
    for k, farbe in (('buckskin', (230, 40, 40)), ('paria', (40, 120, 255))):
        Q = L[k]; dr.line([P(*q) for q in Q[::2]], fill=farbe, width=1)
        a, b = (ab['buckskin_von_m'], ab['buckskin_bis_m']) if k == 'buckskin' else (ab['paria_von_m'], ab['paria_bis_m'])
        m = (S[k] >= a) & (S[k] <= b); dr.line([P(*q) for q in Q[m][::2]], fill=farbe, width=3)
    if schnitte:
        for i, q in enumerate(qb):
            if not q.get('fehlt'): x, z = P(q['x'], q['z']); dr.ellipse([x - 3, z - 3, x + 3, z + 3], outline=(255, 255, 255)); dr.text((x + 4, z - 6), str(i + 1), fill=(255, 255, 255))
    for st_ in R['starts']:
        x, z = P(st_['x'], st_['z']); dr.ellipse([x - 5, z - 5, x + 5, z + 5], fill=(0, 230, 120)); a_ = math.radians(st_['kurs'])
        dr.line([(x, z), (x + 18 * math.sin(a_), z - 18 * math.cos(a_))], fill=(0, 230, 120), width=2)
    x, z = P(R['muendung']['x'], R['muendung']['z']); dr.ellipse([x - 4, z - 4, x + 4, z + 4], outline=(255, 255, 0), width=2)
    im.save(datei, quality=85)


g8 = gel.grob[::4, ::4]
zeichnen(os.path.join(KO, 'rahmen_raster.jpg'), schummerung(g8, 8.0), r['x0'], r['z0'], 8.0, schnitte=False)
f4 = gel.fein[::4, ::4]
zeichnen(os.path.join(KO, 'rahmen_fein.jpg'), schummerung(f4, 4.0), f['x0'], f['z0'], 4.0)
if os.path.exists(LB):
    with rasterio.open(LB) as dd: kl = dd.read(out_shape=(3, dd.height // 8, dd.width // 8))
    zeichnen(os.path.join(KO, 'luftbild_fein.jpg'), np.moveaxis(kl, 0, -1).copy(), f['x0'], f['z0'], 4.0)
    # Ausschnitt um die Mündung (±200 m): Luftbild 0,5 m und Schummerung 1 m (auf 0,5 m vergrößert)
    mx_, mz_ = R['muendung']['x'], R['muendung']['z']; cx0, cz0 = int(round(mx_ - 200)), int(round(mz_ - 200))
    with rasterio.open(LB) as dd:
        c0, r0 = int((cx0 - f['x0']) * 2), int((cz0 - f['z0']) * 2)
        from rasterio.windows import Window; aus_ = dd.read(window=Window(c0, r0, 800, 800))
    zeichnen(os.path.join(KO, 'muendung_luftbild.jpg'), np.moveaxis(aus_, 0, -1).copy(), cx0, cz0, 0.5)
    fi, fj = int(cz0 - f['z0']), int(cx0 - f['x0'])
    sch = schummerung(gel.fein[fi:fi + 401, fj:fj + 401], 1.0)
    zeichnen(os.path.join(KO, 'muendung_gelaende.jpg'), np.kron(sch, np.ones((2, 2), 'uint8'))[:800, :800], cx0 - 0.25, cz0 - 0.25, 0.5)
LG = os.path.join(DL, 'luftbild', 'luftbild_grob_2m.tif')
if os.path.exists(LG):
    with rasterio.open(LG) as dd: kl = dd.read(out_shape=(3, dd.height // 4, dd.width // 4))
    zeichnen(os.path.join(KO, 'luftbild_raster.jpg'), np.moveaxis(kl, 0, -1).copy(), r['x0'], r['z0'], 8.0, schnitte=False)
kurz = {k: v for k, v in erg.items() if k not in ('querschnitte',)}
print(json.dumps(kurz, ensure_ascii=False)[:5000])
print('Buckskin 10 Stellen:', [(q['station_m'], q.get('breite_5m'), q.get('breite_20m'), q.get('tiefe_niedrigerer_rand_m')) for q in qb])
print('Buckskin alle 10 m:', erg['querschnitte']['buckskin_alle_10m_zusammen'])
print('Sohle Brücken:', json.dumps(erg['sohle_bruecken'], ensure_ascii=False)[:1500])
print('Lage Luftbild:', json.dumps(erg.get('lage_luftbild', {}).get('zusammen'), ensure_ascii=False))
print('Bildnaht:', json.dumps(erg.get('luftbild_naht', {}).get('linie'), ensure_ascii=False))
print('Paria:', [(q['station_m'], q.get('breite_5m'), q.get('breite_20m'), q.get('tiefe_niedrigerer_rand_m')) for q in qp])
