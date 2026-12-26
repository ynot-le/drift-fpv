# Autos im rohen 20-cm-Luftbild finden: zusammenhängende Flecken auf der Fahrbahn, die sich vom Asphalt ringsum abheben.
# Schreibt nur die Liste "autos" in objekte/plan.json neu: [x, z, Drehung, Form 0/1, Farbe]. Laternen und Bänke bleiben (tools/autos.py).
# Nach 40_gebaeude.py auf dem mini in ~/drift-berlin: .venv/bin/python tools/34_autos.py <baeume.json> <plan.json>   (rund 90 s)
import sys, json, math, time, numpy as np
sys.path.insert(0, 'tools')
from boden_lib import hol
from PIL import Image, ImageDraw
from scipy import ndimage as nd
K = .2; X0, X1, Z0, Z1 = -820, 820, -760, 820
def scheibe(r): y, x = np.mgrid[-r:r + 1, -r:r + 1]; return x * x + y * y <= r * r + .5
def maske(polys, form, x0, z0, wert=1):
    M = Image.new('L', (form[1], form[0]), 0); D = ImageDraw.Draw(M)
    for q in polys: D.polygon([((x - x0) / K, (z - z0) / K) for x, z in q], fill=wert)
    return np.asarray(M) > 0
def finden(strassen, haeuser, kronen, gleise, plaetze):
    from shapely.geometry import LineString, Polygon, Point, box
    from shapely.strtree import STRtree
    schienen = [LineString(p).buffer(2.6) for p in gleise] + [Polygon(p).buffer(0) for p in plaetze if len(p) > 3] ; schienen = [g for s_ in schienen for g in (s_.geoms if hasattr(s_, 'geoms') else [s_]) if not g.is_empty]; tg = STRtree(schienen)
    ls = [(LineString(p), w, a) for p, w, a, *r in strassen if a >= 2 and len(p) > 1 and not (r and r[0])]
    bahn = [l.buffer(w / 2 + 3.1, cap_style=2) for l, w, a in ls]; tb = STRtree(bahn); tl = STRtree([l for l, _, _ in ls])
    hp = [Polygon(p).buffer(.35, join_style=2) for p in haeuser]; th = STRtree(hp)
    autos = []; bilder = {}
    N = 164
    for zx in range(X0, X1, N):
        for zz in range(Z0, Z1, N):
            r = 8; x0, z0, x1, z1 = zx - r, zz - r, zx + N + r, zz + N + r; W, H = round((x1 - x0) / K), round((z1 - z0) / K); B = box(x0, z0, x1, z1)
            ring = lambda g: [list(q.exterior.coords) for q in (g.geoms if hasattr(g, 'geoms') else [g]) if q.geom_type == 'Polygon' and len(q.exterior.coords) > 3]
            st = maske([q for i in tb.query(B) for q in ring(bahn[i])], (H, W), x0, z0)
            if st.sum() < 400: continue
            st &= ~maske([q for i in th.query(B) for q in ring(hp[i])], (H, W), x0, z0); st &= ~maske([q for i in tg.query(B) for q in ring(schienen[i])], (H, W), x0, z0)
            a = hol(x0, x1, z0, z1, W, H, 1)[..., :3]
            kr = [(x, z, d) for x, z, d in kronen if x0 - 6 < x < x1 + 6 and z0 - 6 < z < z1 + 6]
            M = Image.new('L', (W, H), 0); D = ImageDraw.Draw(M)
            for x, z, d in kr: e = d * .40; D.ellipse(((x - e - x0) / K, (z - e - z0) / K, (x + e - x0) / K, (z + e - z0) / K), fill=1)
            frei = st & (np.asarray(M) == 0)
            L = a @ np.array([.30, .59, .11], np.float32); gruen = a[..., 1] - np.maximum(a[..., 0], a[..., 2])
            # Untergrund: Median der Fahrbahn auf 1 m verkleinert, Fenster 13 m
            f = 5; h, w = H // f * f, W // f * f; Lk = np.where(frei[:h, :w], L[:h, :w], np.nan).reshape(h // f, f, w // f, f); 
            with np.errstate(all='ignore'): Lk = np.nanmedian(Lk, axis=(1, 3))
            g = np.where(np.isnan(Lk), np.nan, Lk); U = nd.generic_filter(g, lambda v: np.nan if np.isnan(v).all() else np.nanmedian(v), size=13, mode='nearest'); U = np.where(np.isnan(U), np.nanmedian(g) if np.isfinite(g).any() else 90, U)
            U = nd.zoom(U, f, order=1)[:h, :w]; U = np.pad(U, ((0, H - h), (0, W - w)), mode='edge')
            bunt = a.max(-1) - a.min(-1); schw = np.where(U > 95, 24, np.where(U > 60, 17, 11))
            hellm = (L - U > schw) | ((bunt > 40) & (gruen < 4) & (L > U * .6)); dunkel = (U - L > schw * .95)
            for art, m in (('hell', hellm), ('dunkel', dunkel)):
                m = m & frei & (gruen < 9)
                m = nd.binary_closing(m, scheibe(2)); m = nd.binary_opening(m, scheibe(3))
                lab, n = nd.label(m)
                for k, s in enumerate(nd.find_objects(lab), 1):
                    if s is None: continue
                    jj, ii = np.nonzero(lab[s] == k); fl = len(jj) * K * K
                    if not 3.4 < fl < 46: continue
                    P = np.column_stack([ii + s[1].start + .5, jj + s[0].start + .5]) * K; c = P.mean(0); C = np.cov((P - c).T); ew, ev = np.linalg.eigh(C); d = ev[:, 1]
                    p_ = np.array([c[0] + x0, c[1] + z0]); from_ = tl.nearest(Point(p_)); l = ls[from_][0]; q = l.project(Point(p_)); A, E_ = l.interpolate(max(0, q - 2)), l.interpolate(min(l.length, q + 2)); sd = np.array([E_.x - A.x, E_.y - A.y]); sd /= np.linalg.norm(sd) + 1e-9
                    w0 = math.degrees(math.acos(min(1, abs(sd @ d))))
                    if w0 < 16: d = sd
                    elif w0 > 76: d = np.array([-sd[1], sd[0]])
                    t = (P - c) @ d; u = (P - c) @ np.array([-d[1], d[0]]); la, ra = np.percentile(t, [1, 99]); lu, ru = np.percentile(u, [2, 98]); Lg, Br = ra - la, ru - lu
                    if Br > 3.7 or Br < 1.25 or Lg < 3.2 or fl / max(Lg * Br, .1) < .6: continue
                    nz = max(1, round(Lg / 5.3)); 
                    if Lg / nz > 6.4 or Lg / nz < 3.2: continue
                    if nz > 4: continue
                    mu = (lu + ru) / 2
                    if art == 'dunkel' and Br > 2.15:                       # dunkler Wagen mit Schlagschatten: zur Sonne hin rücken
                        so = np.array([.7325, .68]); qv = np.array([-d[1], d[0]]); mu = (ru - .95) if so @ qv > 0 else (lu + .95)
                    for e in range(nz):
                        tm = la + Lg * (e + .5) / nz; m_ = c + d * tm + np.array([-d[1], d[0]]) * mu
                        if not (r <= m_[0] < N + r and r <= m_[1] < N + r): continue
                        sel = np.abs(t - tm) < 1.9; px = a[(P[sel, 1] / K).astype(int), (P[sel, 0] / K).astype(int)]
                        if len(px) < 30: continue
                        hl = px @ np.array([.3, .59, .11]); fa = np.median(px[hl >= np.percentile(hl, 45)], 0)
                        sch = U[int(m_[1] / K), int(m_[0] / K)] < 62           # im Schatten: Farbe auf Sonnenlicht hochrechnen
                        if sch: fa = np.clip(fa * np.array([2.75, 2.35, 1.82]), 0, 255)
                        # Ringsum muss Fahrbahn liegen, kein Grün; ein reiner Schattenfleck ist glatt und dunkel, ein Auto hat Scheiben und Dach
                        qv = np.array([-d[1], d[0]]); rand = [m_ + d * g_ + qv * h_ for g_ in np.linspace(-2.2, 2.2, 8) for h_ in (-1.5, 1.5)] + [m_ + d * g_ + qv * h_ for g_ in (-2.9, 2.9) for h_ in (-.6, 0, .6)]
                        ri = np.clip((np.array(rand) / K).astype(int), 0, [W - 1, H - 1]); gr_ = (gruen[ri[:, 1], ri[:, 0]] > 7).mean(); ab_ = st[ri[:, 1], ri[:, 0]].mean()
                        if gr_ > .3 or ab_ < .5: continue
                        if art == 'dunkel' and not sch and hl.std() < 9.5: continue
                        wert = abs(np.median(hl) - U[int(m_[1] / K), int(m_[0] / K)]) * (2 if sch else 1)
                        autos.append((wert, float(m_[0] + x0), float(m_[1] + z0), math.atan2(d[0], d[1]), fa, art, Lg / nz))
            bilder[zx, zz] = (x0, z0, L.astype(np.float32), a.astype(np.uint8), U.astype(np.float32), st)
        print(zx, len(autos), flush=True)
    autos.sort(key=lambda t: -t[0]); gut = []; zelle = {}
    for q in autos:
        k = (int(q[1] // 8), int(q[2] // 8)); d = np.array([math.sin(q[3]), math.cos(q[3])]); ok = True
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for o in zelle.get((k[0] + i, k[1] + j), []):
                    v = np.array([o[1] - q[1], o[2] - q[2]])
                    if abs(v @ d) < 4.3 and abs(v @ np.array([-d[1], d[0]])) < 1.9: ok = False
        if ok: gut.append(q); zelle.setdefault(k, []).append(q)
    # Lücken in Reihen schließen: liegt zwischen zwei erkannten Wagen derselben Reihe Unruhe statt glatter Fahrbahn, stehen dort auch welche
    def lies(x, z):
        k = ((int(math.floor(x)) - X0) // N * N + X0, (int(math.floor(z)) - Z0) // N * N + Z0); return bilder.get(k)
    neu = []
    for q in list(gut):
        d = np.array([math.sin(q[3]), math.cos(q[3])]); qv = np.array([-d[1], d[0]]); p0 = np.array(q[1:3]); best = None
        for i in range(-4, 5):
            for j in range(-4, 5):
                for o in zelle.get((int(q[1] // 8) + i, int(q[2] // 8) + j), []):
                    v = np.array(o[1:3]) - p0; t, u = v @ d, v @ qv
                    if 7.6 < t < 30 and abs(u) < .9 and abs(math.sin(o[3] - q[3])) < .12 and (best is None or t < best[0]): best = (t, u, o)
        if not best: continue
        t, u, o = best; n = round(t / 5.5) - 1
        for e in range(1, n + 1):
            m_ = p0 + d * t * e / (n + 1) + qv * u * e / (n + 1); B_ = lies(*m_)
            if B_ is None: continue
            x0, z0, L, a, U, st = B_
            def feld(lo, lu, qo, qu): G, Q_ = np.meshgrid(np.linspace(lo, lu, 18), np.linspace(qo, qu, 8)); w_ = m_ - [x0, z0] + G[..., None] * d + Q_[..., None] * qv; ii = np.clip((w_ / K).astype(int), 0, [L.shape[1] - 1, L.shape[0] - 1]); return L[ii[..., 1], ii[..., 0]], a[ii[..., 1], ii[..., 0]], st[ii[..., 1], ii[..., 0]]
            I_, F_, S_ = feld(-1.9, 1.9, -.75, .75); R1, _, s1 = feld(-1.9, 1.9, -3.6, -2.2); R2, _, s2 = feld(-1.9, 1.9, 2.2, 3.6); ruhig = min(R1.std() if s1.mean() > .6 else 99, R2.std() if s2.mean() > .6 else 99)
            if ruhig > 60 or S_.mean() < .6: continue
            stark = max(I_.std() / (ruhig + 3), abs(np.median(I_) - U[int((m_[1] - z0) / K), int((m_[0] - x0) / K)]) / 14)
            if stark < 1.5: continue
            hl = I_.ravel(); fa = np.median(F_.reshape(-1, 3)[hl >= np.percentile(hl, 45)], 0).astype(float)
            if U[int((m_[1] - z0) / K), int((m_[0] - x0) / K)] < 62: fa = np.clip(fa * np.array([2.75, 2.35, 1.82]), 0, 255)
            c_ = (10., float(m_[0]), float(m_[1]), q[3], fa, 'reihe', 4.6); k = (int(m_[0] // 8), int(m_[1] // 8)); ok = True
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for o2 in zelle.get((k[0] + i, k[1] + j), []):
                        v = np.array(o2[1:3]) - m_
                        if abs(v @ d) < 4.3 and abs(v @ qv) < 1.9: ok = False
            if ok: neu.append(c_); zelle.setdefault(k, []).append(c_)
    print('in Reihen ergänzt', len(neu)); return gut + neu
if __name__ == '__main__':
    t0 = time.time(); b = json.load(open('berlin.json')); haus = [p for p, u, o in json.load(open('out/karte/kollision.json')) if len(p) > 2 and u < 2]
    kro = [(t[0], t[1], t[3]) for t in json.load(open(sys.argv[1]))['instanzen']]
    A = finden(b['roads'], haus, kro, [p for p, *_ in b['tram'] if len(p) > 1], b['plaza']); print(len(A), 'Autos', round(time.time() - t0), 's')
    # Einzelne Querparker ohne Nachbarn sind meist Mittelstreifen, Poller oder Markierung
    from shapely.geometry import LineString, Point
    from shapely.strtree import STRtree
    ls = [LineString(p) for p, w, a, *r in b['roads'] if a >= 2 and len(p) > 1]; tb = STRtree(ls)
    def quer(q):
        l = ls[tb.nearest(Point(q[1], q[2]))]; s_ = l.project(Point(q[1], q[2])); u, v = l.interpolate(max(0, s_ - 1)), l.interpolate(min(l.length, s_ + 1)); return abs(math.sin(q[3] - math.atan2(v.x - u.x, v.y - u.y))) > .75
    def reihe(q):
        d = np.array([math.sin(q[3]), math.cos(q[3])]); qv = np.array([-d[1], d[0]])
        return any(1.9 < abs((v := np.array([o[1] - q[1], o[2] - q[2]])) @ qv) < 3.6 and abs(v @ d) < 1.6 and abs(math.sin(o[3] - q[3])) < .25 for o in A if o is not q and abs(o[1] - q[1]) < 4 and abs(o[2] - q[2]) < 4)
    n0 = len(A); A = [q for q in A if not quer(q) or reihe(q)]; print('einzelne Querparker weg', n0 - len(A), 'bleiben', len(A))
    aus = [[round(x, 1), round(z, 1), round(w, 2), i % 2 if l < 4.9 else 1, '%02x%02x%02x' % tuple(int(v) for v in f)] for i, (_, x, z, w, f, art, l) in enumerate(A)]
    # Wagen, die ineinander stünden, nur einmal setzen
    def kasten(a): b_, t_ = .86, 2.16 if a[3] else 1.94; c, s = math.cos(a[2]), math.sin(a[2]); return Polygon([(a[0] + p * c + q * s, a[1] - p * s + q * c) for p, q in ((-b_, -t_), (b_, -t_), (b_, t_), (-b_, t_))])
    from shapely.geometry import Polygon
    frei = []
    for a in aus:
        if not any(abs(a[0] - o[0][0]) < 6 and abs(a[1] - o[0][1]) < 6 and kasten(a).intersects(o[1]) for o in frei): frei.append((a, kasten(a)))
    plan = json.load(open(sys.argv[2])); plan['autos'] = [a for a, _ in frei]; print('geschrieben', len(frei)); json.dump(plan, open(sys.argv[2], 'w'), separators=(',', ':'))
