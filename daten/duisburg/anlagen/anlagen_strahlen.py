# Baustein Anlagen, Schritt 1b (Vorbereitung): Laserstrahlen, die frei bis zum Boden kamen.
# 3D-Messdaten NRW (Flug 18.02.2025): Bodenpunkte (Klasse 2) mit nur einem Echo – der ganze Puls erreichte den Boden, auf seinem Weg stand nichts.
# Richtung zum Sensor aus Scanwinkel (ganze Grad, positiv = rechts der Flugrichtung) und Flugrichtung des Streifens (Ausgleich Lage über GPS-Zeit).
# Aufruf: python -I anlagen_strahlen.py <laser-ordner> <ziel.npz> [einfach|mehrfach]
#   mehrfach: Bodenpunkte als letztes Echo eines Pulses mit mehreren Echos (im Februar unter kahlen Bäumen: der Puls streifte Äste und kam
#   trotzdem bis zum Boden). Damit öffnet anlagen_laub.py die Schürzen unter Baumkronen, die das Fotonetz vom Mai als Wand zeigt.
# Ergebnis: o (n,3) Anfang in Spielkoordinaten (x, y, z), d (n,3) Einheitsrichtung zum Sensor.
import glob, os, sys
import numpy as np
import laspy

laser, ziel = sys.argv[1:3]
ART = sys.argv[3] if len(sys.argv) > 3 else 'einfach'
E0, N0, H0 = 345860.0, 5705560.0, 26.8
X0, X1, Z0, Z1 = -480.0, 640.0, -740.0, 360.0
O, D = [], []
for f in sorted(glob.glob(os.path.join(laser, '3dm_32_*.laz'))):
    a = laspy.read(f)
    c = np.asarray(a.classification); nr = np.asarray(a.number_of_returns); sid = np.asarray(a.point_source_id)
    t = np.asarray(a.gps_time); E = np.asarray(a.x); N = np.asarray(a.y); H = np.asarray(a.z); ang = np.asarray(a.scan_angle_rank).astype(np.float64)
    richtung = {}
    for s in np.unique(sid):
        w = np.flatnonzero(sid == s)
        if len(w) < 10000: continue
        # Punkte mit gleichem Scanwinkel liegen auf einer Linie parallel zur Flugbahn: Ausgleich nur über den häufigsten Winkel des Streifens
        wk, nk = np.unique(ang[w], return_counts=True)
        w = w[ang[w] == wk[nk.argmax()]]
        if len(w) < 1000: continue
        tt = t[w] - t[w].mean()
        if np.ptp(tt) < 1: continue
        vx = np.polyfit(tt, E[w], 1)[0]; vy = np.polyfit(tt, N[w], 1)[0]; v = np.hypot(vx, vy)
        if v > 30: richtung[int(s)] = (vx / v, vy / v)
    x = E - E0; z = N0 - N
    echo = (nr == 1) if ART == 'einfach' else (nr > 1) & (np.asarray(a.return_number) == nr)
    w = (c == 2) & echo & (x > X0) & (x < X1) & (z > Z0) & (z < Z1) & np.isin(sid, list(richtung))
    ux = np.zeros(len(c)); uy = np.zeros(len(c))
    for s, (a_, b_) in richtung.items():
        k = sid == s; ux[k] = a_; uy[k] = b_
    tn = np.tan(np.radians(ang))
    # zum Sensor: senkrecht nach oben minus tan(Winkel) · rechts; rechts = (uy, −ux) in (E, N). Spiel: x = E, z = −N
    dE = -tn * uy; dN = tn * ux
    d = np.column_stack([dE, np.ones(len(c)), -dN])[w]
    d /= np.linalg.norm(d, axis=1)[:, None]
    O.append(np.column_stack([x[w], H[w] - H0, z[w]]).astype(np.float32)); D.append(d.astype(np.float32))
    print(os.path.basename(f), 'Streifen', {k: tuple(round(v, 3) for v in r) for k, r in richtung.items()}, 'Strahlen', int(w.sum()), flush=True)
O = np.concatenate(O); D = np.concatenate(D)
np.savez(ziel, o=O, d=D)
print('Strahlen gesamt', len(O))
