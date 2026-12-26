# Gelände der Probe „Paria Canyon“ (Karte 6), Schritt 2: Buckskin-Slot verbreitern (2,5-fach, wo er auf Sohle + 5 m höchstens 8 m breit ist, sonst auf
# höchstens 20 m) und ausräumen (die Paria bleibt unverändert).
# Eingaben: <roh>/gelaende/dgm_spiel.tif (gelaende_mosaik.py), Mittellinien aus RAHMEN.json neben diesem Skript (rahmen.py, auf die Sohle gelegt).
# Ausgaben (<roh>/gelaende): aenderung_slot.tif (Gitter wie dgm_spiel.tif, Float32, Wert = neues y, NaN = unverändert; gelaende_hoehe.py setzt es ein),
#   slot.json (Achse, Zielsohle, Faktor, Breiten vorher/nachher, Prüfwerte), slot_achse.npy (Achse je 1 m: x, z, s, Zielsohle y).
# Verfahren (Längen in m, Stationen s entlang der Buckskin-Achse, 0 = Mündung, flussauf negativ):
#  1. Achse: Mittellinie aus RAHMEN.json (Talweg, Mitte des Sohlbands), in die tiefste Rinne quer ±6 m gelegt, wo dort die Sohle in einer
#     deutlichen Rinne (2 m tiefer als beide Profilenden, höchstens 2 m über dem laufenden Minimum) zu sehen ist (Versatz geglättet, Gauß 3 m).
#     Wo das DGM den Slot ganz überbrückt (das Lidar hat den 2–4 m schmalen Grund nicht erreicht, die Sohle liegt dort scheinbar bis 60 m hoch),
#     wird sie geglättet (Gauß 8 m), damit der ausgeräumte Grund keine Haken schlägt.
#  2. Zielsohle t(s): tiefster Punkt ±4 m quer zur Achse, laufendes Minimum flussab; Stützstellen dort, wo die Sohle höchstens 0,3 m darüber
#     liegt und keine Brücke ist (Brücke = mehr als 1 m über dem laufenden Minimum, samt 10 m Flanke), dazwischen linear: über Brücken eine
#     gleichmäßig fallende Sohle statt einer Treppe. t steigt in Fließrichtung nie.
#  3. Verbreitern: Für jede Zelle p der nächste Achspunkt c und der Abstand d per Distanztransformation (scipy distance_transform_edt mit
#     return_indices, danach auf der Achse auf 0,1 m nachgeführt) statt Normalen, damit sich an Kehren nichts überfaltet. Neue Höhe
#     y(p) = y_alt(c + (p − c) · f(d)/d) mit f(d) = d/k im Kern (bis d1 = k · a, a = halber alter Kern), dort also y_alt(c + (p − c)/k);
#     von d1 bis D = 52 m ein glatter Übergang (f' steigt von 1/k über ein Maximum zurück auf 1, f(D) = D), außen unverändert.
#     k = 2,5, wo der Slot auf Sohle + 5 m höchstens 8 m breit ist, sonst so, dass er 20 m nicht überschreitet (k = 20/b5, mindestens 1);
#     a = max(6, b5/2 + 1). k und a entlang der Achse geglättet (gleitender Median 31 m, Gauß 15 m). In Brücken ist die echte Breite unbekannt
#     (das Lidar hat den Grund nicht erreicht). Angenommen ist dort b_nat = die kleinere aus der Öffnung über der Brücke (Breite auf Brücke + 5 m,
#     gleitender Median 31 m) und der Breite der brückenfreien Nachbarn (gleitender Median, entlang der Achse dazwischen gelegt), geklemmt auf
#     3,5 … 8 m und mit Gauß 10 m geglättet (Nachbesserung 26.12.2026, Befund B1; vorher galt in Brücken fest b5 = 3 m).
#  4. Ausräumen nach dem Verbreitern, im neuen Gelände: y = min(y, t(s) + g(d)), g = 0 bis G(s) neben der Achse (ebener Grund), danach steigt
#     die Wand 6 m je m (80°). Die Grabenbreite folgt dem Faktor: Zielbreite auf Sohle + 5 m W5(s) = k · b_nat in Brücken, sonst die Breite
#     nach dem Verbreitern (höchstens 20 m), am Ausgang k · natürliche Breite; W5 nimmt entlang der Achse höchstens 0,25 m je m ab (danach Gauß 4 m),
#     damit sich der Slot an Brückenenden über rund 45 m statt sprunghaft verengt (Befund B3); G = max(3,5, W5/2 − 5/6) in Brücken samt 20 m Flanken
#     und am Ausgang, sonst wie vorher 3,5 m. Vorher galt überall fest G = 3,5 m (8,7 m auf Sohle + 5 m); schmaler als vorher wird der Graben nirgends.
#     In Brücken (samt 20 m davor und danach, weich) bis zur Höhe der Brücke über t (darüber in 10 m auslaufend), sonst
#     nur am Grund (bis 5 m neben der Achse, weich bis 8 m) und höchstens 1,5 m: das öffnet die Brücken und glättet die Sohle, ohne die
#     natürlichen Wände darüber und daneben anzufassen oder durch glatte Schnittflächen zu ersetzen.
#     Ausgang (Befund B2): Von s −95 bis −5 (ein- und ausgeblendet über 25 bzw. 10 m) wird wie in einer Brücke ausgeräumt, bis 35 m über t voll (darüber in 10 m auslaufend);
#     geschützt bleibt dort nur der Kern der Paria (bis 8 m neben ihrer Achse, weich bis 14 m). Vorher blieben die letzten rund 20 m vor der
#     Paria fast natürlich: auf Sohle + 4 m nur 4,7–5,2 m breit, die engste Stelle der Strecke.
#  5. Auslaufen: das Verbreitern flussauf von s −2370 bis −2490 (die Achse läuft am Anfang nahe am Westrand des feinen Blocks entlang; bei
#     s −2490 ist sie 60 m davon entfernt, das Band von 52 m erreicht den Rand nicht), das Ausräumen von s −2535 bis −2565 (Achse dort 12 … 20 m
#     vom Rand, außerhalb der Brücken wirkt es nur bis 8 m neben der Achse; die Sohle liegt dort schon auf t), das Verbreitern zur Mündung hin von
#     s −250 bis −120 (der Buckskin ist dort ohnehin 11–13 m breit; an der letzten Kehre vor dem Kessel gäbe das Abbilden auf den nächsten Achspunkt
#     sonst einen glatten Fächer an der Südwand). Zellen, die näher an der Paria liegen als am Buckskin, und alles bis 20 m neben der
#     Paria-Achse bleiben unverändert (weiche Übergänge über 20 bzw. 15 m); am Ausgang gilt für das Ausräumen der kleinere Schutz aus Schritt 4.
#  6. Verschiebungsfeld mit Gauß 3 m geglättet (stetig auch dort, wo an engen Innenkurven der nächste Achspunkt springt), Abtasten bilinear.
# Aufruf (Mac mini): ~/drift/sperre.sh nice -n 10 ~/drift/venv/bin/python -I gelaende_slot.py <roh/paria>
import datetime, json, os, sys, time, zoneinfo
import numpy as np, rasterio
from scipy.ndimage import distance_transform_edt, map_coordinates, gaussian_filter, gaussian_filter1d, maximum_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from umrechnung import H0, RASTER, FEIN, _R as R
from gelaende_werkzeug import stationen, verdichten, glaetten, normalen

ROH = os.path.abspath(sys.argv[1]); GEL = os.path.join(ROH, 'gelaende')
HALB = RASTER['x1']
K_MAX, B5_ZIEL_MAX, A_MIN, A_MAX, D_BAND, FELD_GLATT = 2.5, 20.0, 6.0, 12.0, 52.0, 3.0
WAND, DECKEL, GRUND_ZONE = 6.0, 1.5, (5.0, 8.0)                        # Wand 6 m je m (80°); außerhalb der Brücken höchstens 1,5 m tiefer, nur bis 5 … 8 m neben der Achse
B_NAT, GRUND_NATUR = (3.5, 8.0), 3.5                                    # angenommene echte Breite in Brücken (Sohle + 5 m); Grund überall mindestens ±3,5 m (wie vor der Nachbesserung)
VERENGUNG, W5_GLATT = 0.25, 4.0                                         # Zielbreite ändert sich entlang der Achse höchstens 0,25 m je m (Befund B3), danach Gauß 4 m
AUSGANG, AUSGANG_ENDE, HB_AUSGANG, PARIA_FREI_AUS = (-95.0, -70.0), (-5.0, -15.0), 35.0, (8.0, 14.0)   # Ausgang zur Paria (Befund B2): s, Ausräumhöhe über t, Schutz der Paria (m)
AUS_OBEN = (-2490.0, -2370.0); AUSRAEUMEN_OBEN = (-2565.0, -2535.0); AUS_MUENDUNG = (-250.0, -120.0); PARIA_VORONOI, PARIA_FREI = 20.0, (20.0, 35.0)
t0 = time.time()
log = lambda *a: print('%6.1f s' % (time.time() - t0), *a, flush=True)
sm = lambda u: np.where(u <= 0, 0.0, np.where(u >= 1, 1.0, u * u * (3 - 2 * u)))

with rasterio.open(os.path.join(GEL, 'dgm_spiel.tif')) as d: Y = d.read(1).astype('float64'); profil = d.profile
assert Y.shape == (2 * HALB + 1, 2 * HALB + 1)
# Arbeitsausschnitt im feinen Block um den Buckskin (Stationen −2632 … 0) und die Mündung
X0, X1, Z0, Z1 = FEIN['x0'], 120, -1420, 140
y0 = Y[Z0 + HALB:Z1 + HALB + 1, X0 + HALB:X1 + HALB + 1].copy()
nz, nx = y0.shape
hoehe = lambda a, x, z: map_coordinates(a, [np.asarray(z, float) - Z0, np.asarray(x, float) - X0], order=1, mode='nearest')

mi = R['mittellinien_info']
B = np.array(R['mittellinien']['buckskin'], float); sB = mi['station0_m']['buckskin'] + 2 * np.arange(len(B))
P = np.array(R['mittellinien']['paria'], float); sP = mi['station0_m']['paria'] + 2 * np.arange(len(P))
inn = (B[:, 0] >= FEIN['x0'] + 2) & (B[:, 1] >= FEIN['z0'] + 2)
s_anfang = float(sB[inn & (sB <= 0)].min())
Q, k1 = verdichten(B, sB, 1.0, von=s_anfang, bis=0.0)                  # Achse je 1 m


def querprofile(a, Q, halb, du=0.25):
    Nrm = normalen(glaetten(Q, 4.0, 1.0)); u = np.arange(-halb, halb + du / 2, du)
    X = Q[:, 0, None] + u[None] * Nrm[:, 0, None]; Z = Q[:, 1, None] + u[None] * Nrm[:, 1, None]
    return u, hoehe(a, X, Z), Nrm


def sohle_von(a, Q, halb=4.0):
    u, Pp, _ = querprofile(a, Q, halb); return Pp.min(1)


def breiten(a, Q, ueber_m, halb=40.0, mitte=3.0):
    """Breite des zusammenhängenden Bands unter (tiefster Punkt ±mitte) + ueber_m je Querprofil, NaN = offen bis zum Profilende."""
    u, Pp, _ = querprofile(a, Q, halb, 0.25); erg = []
    for i in range(len(Q)):
        p = Pp[i]; mm = np.abs(u) <= mitte; i0 = np.where(mm)[0][np.argmin(p[mm])]; g_ = p[i0] + ueber_m
        l = i0
        while l > 0 and p[l - 1] < g_: l -= 1
        r = i0
        while r < len(u) - 1 and p[r + 1] < g_: r += 1
        erg.append(np.nan if l == 0 or r == len(u) - 1 else (u[r] - u[l]) + 0.25)
    return np.array(erg)


# 1. Achse in die tiefste Rinne legen (wo innerhalb ±6 m eine deutliche Rinne zu sehen ist), nur in vollen Brücken glätten
so = sohle_von(y0, Q)
lauf = np.minimum.accumulate(so)
bruecke = (so - lauf) > 1.5
u6, P6, N6 = querprofile(y0, Q, 6.0)
imin = P6.argmin(1); so6 = P6[np.arange(len(Q)), imin]
rinne = (so6 < np.minimum(P6[:, 0], P6[:, -1]) - 2.0) & (so6 <= np.minimum.accumulate(so6) + 2.0)   # sichtbare Sohle in einer Rinne
idx = np.arange(len(Q))
versatz = gaussian_filter1d(np.interp(idx, idx[rinne], u6[imin][rinne]), 3.0)
Q1 = Q + versatz[:, None] * N6
voll = bruecke & ~rinne                                                    # volle Brücke: auch ±6 m neben der Achse keine sichtbare Sohle
gew = gaussian_filter1d(np.convolve(voll.astype(float), np.ones(11), 'same').clip(0, 1), 3.0)
Qg = glaetten(Q1, 8.0, 1.0)
Qn = Q1 + gew[:, None] * (Qg - Q1)
achse_verschoben = float(np.hypot(*(Qn - Q).T).max())
Qn, k_alt = verdichten(Qn, stationen(Qn), 1.0); kn = k_alt - k_alt[-1]   # neue Stationen (Bogenlänge, 0 = Mündung)
log('Achse', len(Qn), 'Punkte, Brücken (Sohle > 1,5 m über laufendem Minimum) %d m, davon voll (±6 m keine Sohle) %d m, Achse dort geglättet, höchstens %.1f m verschoben' % (bruecke.sum(), voll.sum(), achse_verschoben))

# 2. Zielsohle
so = sohle_von(y0, Qn)
lauf = np.minimum.accumulate(so)
hoch = (so - lauf) > 1.0
hoch_erw = np.convolve(hoch.astype(float), np.ones(21), 'same') > 0     # Brücken samt Flanken (±10 m) tragen nicht
stuetz = ~hoch_erw & (so <= lauf + 0.3)
t = np.interp(kn, kn[stuetz], so[stuetz])
t = np.minimum.accumulate(t)                                              # nie steigend in Fließrichtung
in_bruecke = gaussian_filter1d(np.convolve(((so - t) > 1.5).astype(float), np.ones(11), 'same').clip(0, 1), 3.0) > 0.3
bruecken = []
ueber = so - t; i = 0
while i < len(kn):
    if ueber[i] > 3.0:
        j = i
        while j + 1 < len(kn) and ueber[j + 1] > 3.0: j += 1
        bruecken.append([round(float(kn[i]), 1), round(float(kn[j]), 1), round(float(ueber[i:j + 1].max()), 1)]); i = j + 1
    else: i += 1
log('Zielsohle', 't(%d) = %.2f, t(0) = %.2f, Brücken über 3 m: %d, zusammen %d m, höchstens %.1f m' %
    (kn[0], t[0], t[-1], len(bruecken), sum(b[1] - b[0] + 1 for b in bruecken), max([b[2] for b in bruecken], default=0)))


# Nächster Achspunkt je Zelle: Distanztransformation mit Indizes auf dem 1-m-Gitter, danach auf der feinen Achse nachgeführt
def naechster(Lp, Ls):
    """Lp: Achse je 1 m (n × 2), Ls: Stationen. Rückgabe d, cx, cz, s je Zelle des Ausschnitts und das Gitter (gx, gz)."""
    fein_s = np.arange(Ls[0], Ls[-1] + 1e-9, 0.1)
    fx, fz = np.interp(fein_s, Ls, Lp[:, 0]), np.interp(fein_s, Ls, Lp[:, 1])
    ci, ri = np.round(fx - X0).astype(int), np.round(fz - Z0).astype(int)
    ok = (ci >= 0) & (ci < nx) & (ri >= 0) & (ri < nz)
    zelle_s = np.full((nz, nx), np.nan); best = np.full((nz, nx), np.inf)
    dd = np.hypot(fx - (ci + X0), fz - (ri + Z0))
    for a_, b_, s_, d_ in zip(ri[ok], ci[ok], fein_s[ok], dd[ok]):
        if d_ < best[a_, b_]: best[a_, b_] = d_; zelle_s[a_, b_] = s_
    _, (ir, ic) = distance_transform_edt(~np.isfinite(zelle_s), return_indices=True)
    s0 = zelle_s[ir, ic]
    gx, gz = np.meshgrid(np.arange(nx) + X0, np.arange(nz) + Z0)
    best_d = np.full((nz, nx), np.inf); best_s = s0.copy()
    for j in np.arange(-3.0, 3.01, 0.1):                                  # ±3 m um den Treffer der Distanztransformation
        sj = np.clip(s0 + j, Ls[0], Ls[-1])
        dj = np.hypot(gx - np.interp(sj, Ls, Lp[:, 0]), gz - np.interp(sj, Ls, Lp[:, 1]))
        b = dj < best_d; best_d[b] = dj[b]; best_s[b] = sj[b]
    return best_d, np.interp(best_s, Ls, Lp[:, 0]), np.interp(best_s, Ls, Lp[:, 1]), best_s, gx, gz


d_B, cx, cz, s_c, gx, gz = naechster(Qn, kn)
Qp, kp = verdichten(P, sP, 1.0, von=-700.0, bis=900.0)
d_P = naechster(Qp, kp)[0]
log('Abstände', 'Buckskin bis %.0f m, Paria bis %.0f m im Ausschnitt' % (d_B.max(), d_P.max()))
w_oben = sm((s_c - AUS_OBEN[0]) / (AUS_OBEN[1] - AUS_OBEN[0]))
w_muendung = sm((AUS_MUENDUNG[1] - s_c) / (AUS_MUENDUNG[1] - AUS_MUENDUNG[0]))
w_paria = sm((d_P - d_B) / PARIA_VORONOI) * sm((d_P - PARIA_FREI[0]) / (PARIA_FREI[1] - PARIA_FREI[0]))

# Faktor k und Kern a aus der alten Breite auf Sohle + 5 m. In Brücken die angenommene echte Breite b_nat: die kleinere aus der Öffnung über
# der Brücke und der Breite der brückenfreien Nachbarn, geklemmt auf B_NAT (das Lidar hat den Grund dort nicht erreicht, der Slot ist dort eng)
b5_alt = breiten(y0, Qn, 5.0)
b5_roh = np.where(np.isfinite(b5_alt), b5_alt, B5_ZIEL_MAX)
lauf_median = lambda v: np.array([np.median(v[max(0, i - 15):i + 16]) for i in range(len(v))])   # gleitender Median 31 m
oeffnung = lauf_median(b5_roh)                                            # in Brücken: Breite auf Brückenoberfläche + 5 m
i_nat = np.where(~in_bruecke)[0]
nachbar = np.interp(kn, kn[i_nat], [np.median(b5_roh[i_nat[np.abs(kn[i_nat] - kn[i]) <= 15]]) for i in i_nat])
b_nat = gaussian_filter1d(np.clip(np.minimum(oeffnung, nachbar), *B_NAT), 10.0)
b5_f = np.where(in_bruecke, b_nat, b5_roh)
b5_glatt = lauf_median(b5_f)
k_s = gaussian_filter1d(np.clip(B5_ZIEL_MAX / np.maximum(b5_glatt, 1e-3), 1.0, K_MAX), 15.0)
a_s = gaussian_filter1d(np.clip(b5_glatt / 2 + 1.0, A_MIN, A_MAX), 15.0)
k = np.interp(s_c, kn, k_s); a = np.interp(s_c, kn, a_s)

# 3. Verbreitern: f(d) = d/k im Kern, dann glatter Übergang bis D
d1 = k * a; D = D_BAND
u_ = np.clip((d_B - d1) / (D - d1), 0, 1)
c_ = (D - a) / (D - d1) - 1 / k - (1 - 1 / k) / 2
f = np.where(d_B <= d1, d_B / k, a + (D - d1) * (u_ / k + (1 - 1 / k) * (u_ ** 3 - u_ ** 4 / 2) + c_ * (10 * u_ ** 3 - 15 * u_ ** 4 + 6 * u_ ** 5)))
f = np.where(d_B >= D, d_B, f)
assert (c_[d_B < D] >= -1e-9).all(), 'Übergang nicht monoton'
W = w_oben * w_muendung * w_paria
faktor = np.where(d_B > 1e-6, f / np.maximum(d_B, 1e-6), 1 / k)
vx = W * (gx - cx) * (faktor - 1); vz = W * (gz - cz) * (faktor - 1)
feld_sprung = lambda: float(max(np.abs(np.diff(vx, axis=0)).max(), np.abs(np.diff(vx, axis=1)).max(), np.abs(np.diff(vz, axis=0)).max(), np.abs(np.diff(vz, axis=1)).max()))
roh_sprung = feld_sprung()
vx = gaussian_filter(vx, FELD_GLATT); vz = gaussian_filter(vz, FELD_GLATT)
glatt_sprung = feld_sprung()
# Jacobi-Determinante der Abbildung p -> p + v (≤ 0 hieße Überfaltung beim Abtasten)
jac = (1 + np.gradient(vx, axis=1)) * (1 + np.gradient(vz, axis=0)) - np.gradient(vx, axis=0) * np.gradient(vz, axis=1)
y1 = map_coordinates(y0, [gz + vz - Z0, gx + vx - X0], order=1, mode='nearest')
log('Verbreitern', 'Verschiebung höchstens %.1f m, Sprung im Feld vorher %.2f, geglättet %.2f m je Zelle, Jacobi min %.3f' % (np.hypot(vx, vz).max(), roh_sprung, glatt_sprung, jac.min()))

# 4. Ausräumen im neuen Gelände. Grabenbreite je Station aus dem Faktor: Zielbreite auf Sohle + 5 m in Brücken k · b_nat, sonst die Breite nach dem
# Verbreitern (höchstens 20 m), am Ausgang k · natürliche Breite. Entlang der Achse nimmt sie höchstens 0,25 m je m ab (Trichter an Brückenenden:
# von 20 auf 9 m über rund 45 m), dann leicht geglättet. Der breite Graben gilt nur in Brücken samt Flanken und am Ausgang; sonst bleibt der Grund ±3,5 m
# (dort wird nur die Sohle um höchstens 1,5 m geglättet, wie vor der Nachbesserung)
t_c = np.interp(s_c, kn, t)
w_ausgang = sm((kn - AUSGANG[0]) / (AUSGANG[1] - AUSGANG[0])) * sm((kn - AUSGANG_ENDE[0]) / (AUSGANG_ENDE[1] - AUSGANG_ENDE[0]))
wb_s = gaussian_filter1d(np.convolve(hoch_erw.astype(float), np.ones(21), 'same').clip(0, 1), 4.0)   # 1 in Brücken samt Flanken
b5_y1 = breiten(y1, Qn, 5.0)
w5_ziel = np.where(in_bruecke, k_s * b_nat, np.minimum(np.where(np.isfinite(b5_y1), b5_y1, B5_ZIEL_MAX), B5_ZIEL_MAX))
w5_aus = np.minimum(k_s * b5_glatt, B5_ZIEL_MAX)                          # Ausgang: k · natürliche Breite (das Verbreitern endet dort bei s −120)
w5_ziel = w5_ziel + w_ausgang * (np.maximum(w5_ziel, w5_aus) - w5_ziel)
schritt = float(np.median(np.diff(kn))); w5_kegel = w5_ziel.copy()        # kleinste Breite ≥ Ziel mit Steigung ≤ VERENGUNG (Dilatation mit Kegel)
for j in range(1, int(B5_ZIEL_MAX / VERENGUNG / schritt) + 1):
    w5_kegel[j:] = np.maximum(w5_kegel[j:], w5_ziel[:-j] - VERENGUNG * j * schritt)
    w5_kegel[:-j] = np.maximum(w5_kegel[:-j], w5_ziel[j:] - VERENGUNG * j * schritt)
w5_glatt = gaussian_filter1d(w5_kegel, W5_GLATT / schritt)
w_zone = np.maximum(wb_s, w_ausgang)                                      # Brücken samt Flanken und Ausgang
grund_s = GRUND_NATUR + w_zone * np.maximum(0.0, w5_glatt / 2 - 5.0 / WAND - GRUND_NATUR)       # halbe Grundbreite G(s), nirgends schmaler als vorher
g = WAND * np.maximum(0.0, d_B - np.interp(s_c, kn, grund_s))
w_ausgang_c = np.interp(s_c, kn, w_ausgang)
w_paria_aus = sm((d_P - PARIA_FREI_AUS[0]) / (PARIA_FREI_AUS[1] - PARIA_FREI_AUS[0]))
schutz = w_paria + w_ausgang_c * (w_paria_aus - w_paria)                  # am Ausgang bleibt nur der Kern der Paria geschützt
w_aus = sm((s_c - AUSRAEUMEN_OBEN[0]) / (AUSRAEUMEN_OBEN[1] - AUSRAEUMEN_OBEN[0])) * schutz
deckel = DECKEL * sm((GRUND_ZONE[1] - d_B) / (GRUND_ZONE[1] - GRUND_ZONE[0])) + 1e4 * np.maximum(np.interp(s_c, kn, wb_s), w_ausgang_c)
# Nur bis zur Höhe der Brücke über der Zielsohle (höchster Punkt ±2,5 m quer zur Achse im verbreiterten Gelände, über ±10 m entlang der Achse
# das Höchste, geglättet), darüber in 10 m auslaufend: die Füllung wird geöffnet, die Wände darüber bleiben (sonst schnitte der Keil steile
# Wände auf 80° zurück, auch dort, wo nicht verbreitert wird). Am Ausgang mindestens 35 m hoch (die Wände dort sind 40–100 m hoch
# und stehen am Grund 3–5 m auseinander; bis 15 m blieb der Ausgang auf Sohle + 4 m 6,5 m breit)
hb_s = gaussian_filter1d(maximum_filter1d(np.maximum(querprofile(y1, Qn, 2.5)[1].max(1) - t, 0.0), 21), 3.0)
hb_s = np.maximum(hb_s, HB_AUSGANG * w_ausgang)
rampe = sm((t_c + np.interp(s_c, kn, hb_s) + 10.0 - y1) / 10.0)
abtrag = np.minimum(y1 - np.minimum(y1, t_c + g), deckel) * rampe
y2 = y1 - w_aus * abtrag                                                  # weich ein- und ausgeblendet, nie angehoben
log('Ausräumen', 'Zellen gesenkt %d, Volumen %.0f m³, tiefste Senkung %.1f m' % ((y2 < y1 - 0.01).sum(), (y1 - y2).sum(), (y1 - y2).max()))

# Prüfung: Breiten vorher/nachher je 1 m, Sohle, Paria unverändert, Änderungen nur im Band, Wandneigung
b5_vor = breiten(y0, Qn, 5.0); b5_nach = breiten(y2, Qn, 5.0); b20_vor = breiten(y0, Qn, 20.0); b20_nach = breiten(y2, Qn, 20.0)
b1_nach = breiten(y2, Qn, 1.0); b4_nach = breiten(y2, Qn, 4.0)
so_nach = sohle_von(y2, Qn, 2.0)
geaendert = np.abs(y2 - y0) > 0.01
# Paria-Sohle (tiefster Punkt ±4 m quer zur Mittellinie, s −700 … 900) vorher und nachher
paria_sohle_vor, paria_sohle_nach = sohle_von(y0, Qp), sohle_von(y2, Qp)
gz0, gx0 = np.gradient(y0); gz2, gx2 = np.gradient(y2)
neig0 = np.degrees(np.arctan(np.hypot(gx0, gz0))); neig2 = np.degrees(np.arctan(np.hypot(gx2, gz2)))
t_zelle = np.interp(s_c, kn, t)
kern = (w_oben * w_muendung > 0.99) & (k > 2.0)
wand0 = kern & (d_B <= 15) & (y0 > t_zelle + 3) & (y0 < t_zelle + 40)       # Wände im alten Slot (Kern, bis 40 m über dem Grund)
wand2 = kern & (d_B <= 30) & (y2 > t_zelle + 3) & (y2 < t_zelle + 40)
r = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 1)
pruef = {
    'achse_verschoben_max_m': round(achse_verschoben, 1),
    'aenderung_max_abstand_achse_m': round(float(d_B[geaendert].max()), 1),
    'aenderung_bis_10m_vom_feinen_rand_zellen': int((geaendert & (gx <= FEIN['x0'] + 10)).sum()),
    'aenderung_naeher_an_paria_zellen_ausser_ausgang': int((geaendert & (d_P < d_B) & (w_ausgang_c < 0.01)).sum()),
    'aenderung_im_paria_korridor_20m_zellen_ausser_ausgang': int((geaendert & (d_P < 20) & (w_ausgang_c < 0.01)).sum()),
    'aenderung_im_paria_kern_8m_zellen': int((geaendert & (d_P < PARIA_FREI_AUS[0])).sum()),
    'paria_sohle_geaendert_max_m': round(float(np.abs(paria_sohle_nach - paria_sohle_vor).max()), 3),
    'angehoben_ueber_0_5m_zellen': int((y2 > y0 + 0.5).sum()), 'angehoben_max_m': round(float((y2 - y0).max()), 2),
    'gesenkt_max_m': round(float((y0 - y2).max()), 1), 'zellen_geaendert': int(geaendert.sum()),
    'jacobi_min': round(float(jac.min()), 3), 'jacobi_unter_0_3_zellen': int((jac < 0.3).sum()),
    'sohle_steigt_max_m_ab_s_-2400': round(float(np.max(np.diff(so_nach[(kn >= -2400)]))), 3),
    'wandneigung_grad': {'vorher_median': r(np.median(neig0[wand0])), 'vorher_p25': r(np.percentile(neig0[wand0], 25)),
                         'nachher_median': r(np.median(neig2[wand2])), 'nachher_p25': r(np.percentile(neig2[wand2], 25)),
                         'nachher_ueber_45_prozent': r(100 * (neig2[wand2] > 45).mean()),
                         'bedeutung': 'Zellen 3–40 m über der Zielsohle im Kern (k > 2), vorher bis 15 m, nachher bis 30 m neben der Achse'},
}
# Bandrand: Änderung und ihr Gefälle in Ringen um die Achse (eine Stufe oder ein Graben am Rand zeigte sich als Sprung im Gefälle der Änderung)
dd = y2 - y0; gdz, gdx = np.gradient(dd); gd = np.hypot(gdx, gdz)
voll_w = (w_oben * w_muendung * w_paria) > 0.99
pruef['bandrand'] = {'%d-%d m' % (a_, b_): {'aenderung_p99_m': r(np.percentile(np.abs(dd[voll_w & (d_B >= a_) & (d_B < b_)]), 99)),
                                            'gefaelle_der_aenderung_p99': round(float(np.percentile(gd[voll_w & (d_B >= a_) & (d_B < b_)], 99)), 3)}
                     for a_, b_ in ((34, 40), (40, 46), (46, 52), (52, 58), (58, 64))}
sel = (kn >= -2000) & (kn <= 0)                                           # Probe-Abschnitt bis zur Mündung (vorher bis s −60, der Ausgang fehlte)
q = lambda v, m: {'min': r(np.nanmin(v[m])), 'p5': r(np.nanpercentile(v[m], 5)), 'median': r(np.nanmedian(v[m])), 'p95': r(np.nanpercentile(v[m], 95)), 'max': r(np.nanmax(v[m]))}
pruef['b5_nachher_s_-2000_bis_0'] = dict(q(b5_nach, sel), unter_5m_stellen_je_m=int((b5_nach[sel] < 5).sum()))
pruef['b4_nachher_s_-2000_bis_0'] = dict(q(b4_nach, sel), engste_s=round(float(kn[sel][np.nanargmin(b4_nach[sel])]), 0))
pruef['b5_vorher_s_-2000_bis_0'] = dict(q(b5_vor, sel), bedeutung='an Brücken die Breite über der Brücke')
ohne_b = sel & ~in_bruecke; mit_b = sel & in_bruecke
annahme = np.where(in_bruecke, b_nat, b5_vor)
pruef['b_nat_in_bruecken'] = dict(q(b_nat, mit_b), bedeutung='angenommene echte Breite auf Sohle + 5 m in Brücken: kleinere aus Öffnung über der Brücke und brückenfreien Nachbarn, 3,5 … 8 m')
pruef['verhaeltnis_b5_zur_echten_breite'] = {'bruecken_median': r(np.nanmedian((b5_nach / annahme)[mit_b])), 'natur_median': r(np.nanmedian((b5_nach / annahme)[ohne_b])),
                                              'natur_b5_vorher_unter_8m_median': r(np.nanmedian((b5_nach / annahme)[ohne_b & (b5_vor < 8)])),
                                              'bedeutung': 'b5 nachher / echte Breite (in Brücken b_nat, sonst b5 vorher); Ziel 2,5, wo die echte Breite höchstens 8 m ist, sonst höchstens 20 m'}
pruef['brueckenanteil'] = {'s_-2000_bis_0': r(100 * in_bruecke[sel].mean()), 's_-2000_bis_-650': r(100 * in_bruecke[(kn >= -2000) & (kn <= -650)].mean())}
pruef['verengung_auf_16m_groesste'] = sorted(([round(float(kn[i]), 0), r(b5_nach[i]), r(b5_nach[i + 16])] for i in np.where(sel)[0][:-16]
                                              if np.isfinite(b5_nach[i]) and np.isfinite(b5_nach[i + 16])), key=lambda e: e[2] - e[1])[:6]
aus_m = (kn >= -60) & (kn <= 0)
pruef['ausgang_s_-60_bis_0'] = {'b1_min': r(np.nanmin(b1_nach[aus_m])), 'b4_min': r(np.nanmin(b4_nach[aus_m])), 'b4_min_s': round(float(kn[aus_m][np.nanargmin(b4_nach[aus_m])]), 0),
                                'b4_vorher_min': r(np.nanmin(breiten(y0, Qn, 4.0)[aus_m]))}
pruef['b20_nachher_s_-2000_bis_0'] = {'median': r(np.nanmedian(b20_nach[sel])), 'p5': r(np.nanpercentile(b20_nach[sel], 5)), 'p95': r(np.nanpercentile(b20_nach[sel], 95))}
log('Prüfung', json.dumps(pruef, ensure_ascii=False))

# Querprofile alle 100 m
tab = []
for s in list(range(-2500, -49, 100)) + [-30, -20, -10, 0]:
    i = int(np.argmin(np.abs(kn - s)))
    tab.append({'s': s, 'x': r(Qn[i, 0]), 'z': r(Qn[i, 1]), 'k': round(float(k_s[i]), 2), 'a': round(float(a_s[i]), 1), 'bruecke': bool(in_bruecke[i]),
                'sohle_vor': round(float(so[i]), 2), 'sohle_nach': round(float(so_nach[i]), 2),
                'b5_vor': r(b5_vor[i]), 'b5_nach': r(b5_nach[i]), 'b20_vor': r(b20_vor[i]), 'b20_nach': r(b20_nach[i]), 'b_nat': r(annahme[i]), 'w5_ziel': r(w5_glatt[i])})
    print('  s %5d k %.2f a %4.1f %s sohle %6.2f -> %6.2f  b5 %5s -> %5s (echt %5s, Ziel %5s)  b20 %5s -> %5s' % (s, k_s[i], a_s[i], 'B' if in_bruecke[i] else ' ', so[i], so_nach[i],
          tab[-1]['b5_vor'], tab[-1]['b5_nach'], tab[-1]['b_nat'], tab[-1]['w5_ziel'], tab[-1]['b20_vor'], tab[-1]['b20_nach']))

# Ausgabe: Änderung im ganzen Gitter (NaN = unverändert)
neu = np.full(Y.shape, np.nan, 'float32')
blk = neu[Z0 + HALB:Z1 + HALB + 1, X0 + HALB:X1 + HALB + 1]
blk[geaendert] = y2[geaendert].astype('float32')
ziel = os.path.join(GEL, 'aenderung_slot.tif')
profil.update(dtype='float32', nodata=float('nan'), compress='deflate', predictor=3, tiled=True, blockxsize=512, blockysize=512)
with rasterio.open(ziel + '.neu.tif', 'w', **profil) as d:
    d.write(neu, 1); d.update_tags(inhalt='Buckskin verbreitert und ausgeräumt (gelaende_slot.py)', werte='neues y = H - %.0f, NaN = unverändert' % H0)
os.replace(ziel + '.neu.tif', ziel)
info = {'stand': datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Berlin')).date().isoformat(),
        'verfahren': 'y(p) = y_alt(c + (p − c)·f(d)/d) mit f = d/k im Kern und glattem Übergang bis %g m, danach min(y, t(s) + g(d)) (gelaende_slot.py)' % D_BAND,
        'parameter': {'k_max': K_MAX, 'b5_ziel_max_m': B5_ZIEL_MAX, 'a_min_m': A_MIN, 'a_max_m': A_MAX, 'band_m': D_BAND, 'b_nat_m': B_NAT, 'grund_halb_min_m': GRUND_NATUR, 'verengung_m_je_m': VERENGUNG, 'w5_glaettung_m': W5_GLATT, 'wand_m_je_m': WAND, 'abtrag_ausserhalb_bruecken_max_m': DECKEL, 'abtrag_ausserhalb_bruecken_bis_m': GRUND_ZONE, 'auslauf_oben_s': AUS_OBEN,
                      'ausraeumen_oben_s': AUSRAEUMEN_OBEN, 'auslauf_muendung_s': AUS_MUENDUNG, 'ausgang_s': AUSGANG, 'ausgang_ende_s': AUSGANG_ENDE, 'ausgang_hoehe_m': HB_AUSGANG,
                      'paria_voronoi_m': PARIA_VORONOI, 'paria_frei_m': PARIA_FREI, 'paria_frei_ausgang_m': PARIA_FREI_AUS, 'feld_glaettung_m': FELD_GLATT},
        'achse_bedeutung': 'je 2 m: [x, z, s, Zielsohle y, Sohle vorher y, Sohle nachher y, k, b5 vorher, b5 nachher, b20 vorher, b20 nachher, Brücke, '
                           'angenommene echte Breite b_nat (in Brücken, sonst b5 vorher), Zielbreite des Grabens auf Sohle + 5 m (geglättet)]; s = Bogenlänge, 0 = Mündung',
        'achse': [[r(Qn[i, 0]), r(Qn[i, 1]), round(float(kn[i]), 1), round(float(t[i]), 2), round(float(so[i]), 2), round(float(so_nach[i]), 2), round(float(k_s[i]), 2),
                   r(b5_vor[i]), r(b5_nach[i]), r(b20_vor[i]), r(b20_nach[i]), int(in_bruecke[i]), r(annahme[i]), r(w5_glatt[i])] for i in range(0, len(kn), 2)],
        'bruecken_ueber_3m': bruecken, 'querprofile_100m': tab, 'pruefung': pruef}
json.dump(info, open(os.path.join(GEL, 'slot.json'), 'w'), ensure_ascii=False)
np.save(os.path.join(GEL, 'slot_achse.npy'), np.c_[Qn, kn, t])
log('geschrieben', ziel, 'Zellen', int(geaendert.sum()))
