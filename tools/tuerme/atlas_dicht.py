# Dichterer Bildatlas der Türme: packt die UV-Inseln des Scans nach ihrer Form statt nach ihrem Rechteck. Skyline mit Profilen: je Spalte die
# erste und letzte belegte Zeile der Insel (Bildpunktgenau, um LUECKE erweitert), Drehung um 0/90/180/270°, größte Insel zuerst, Lage mit dem
# kleinsten tiefsten Punkt. Gleicher Maßstab für alle Inseln, keine Spiegelung. Danach bekommen die vereinfachten Stufen (stufe_<nah|mittel|fern>.npz)
# ihre UV über dieselbe Abbildung je Insel (alter Atlas -> Scan -> neuer Atlas), ohne neu zu vereinfachen. Prüfung: Farbe je Dreieck neu gegen alt.
# Aufruf: python -I atlas_dicht.py <arbeitsordner> <scan_bild.jpg> [groesse=4096]
# Liest tuerme_gesamt.npz, tuerme_atlas.npz, atlas.png, stufe_*.npz; schreibt atlas.png, tuerme_atlas.npz, stufe_*.npz neu (alte als *_alt1.*)
import sys, os, json, shutil, numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import binary_dilation
Image.MAX_IMAGE_PIXELS = None
A, BILD = sys.argv[1], sys.argv[2]
GR = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
LUECKE = 3                    # Abstand je Insel im Atlas (Pixel); zwei Inseln liegen mindestens 2 × LUECKE auseinander
SAUM = 3                      # mitkopierter Rand des Scanbilds um jede Insel (Pixel)
d = np.load(f'{A}/tuerme_gesamt.npz'); P, F, UV, FT, turm = d['P'], d['F'], d['UV'], d['FT'], d['turm']
alt = np.load(f'{A}/tuerme_atlas.npz')['UV']
quelle = Image.open(BILD).convert('RGB'); QW, QH = quelle.size
src = np.stack([UV[:, 0] * QW, (1 - UV[:, 1]) * QH], 1)                 # Quellpixel (x, y von oben)
n = len(UV); k = np.concatenate([FT[:, [0, 1]], FT[:, [1, 2]]])
_, lab = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), shape=(n, n)), directed=False)
benutzt = np.zeros(n, bool); benutzt[FT.ravel()] = True
ids = np.unique(lab[benutzt]); tri_insel = lab[FT[:, 0]]
inseln = []
for i in ids:
    m = np.nonzero(tri_insel == i)[0]
    q = src[FT[m]]                                                     # (t, 3, 2) Quellpixel
    lo = q.reshape(-1, 2).min(0); hi = q.reshape(-1, 2).max(0)
    inseln.append(dict(id=int(i), tri=m, q=q, lo=lo, hi=hi, flaeche=float(np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])).sum() / 2)))
inseln.sort(key=lambda e: -(e['hi'] - e['lo']).prod())
print('Inseln', len(inseln))

def drehen(xy, w, h, r):
    """Punkte im Kasten (w × h) um r·90° gegen den Uhrzeigersinn drehen (wie PIL ROTATE_90): (x, y) -> (y, w − x)."""
    x, y = xy[..., 0], xy[..., 1]
    for _ in range(r % 4):
        x, y, w, h = y, w - x, h, w
    return np.stack([x, y], -1), w, h

def profil(q_local, w, h):
    """Insel (lokal, Atlaspixel) zeichnen, um LUECKE erweitern; je Spalte erste und letzte belegte Zeile. Ursprung der Maske = Kasten − LUECKE."""
    W_, H_ = int(np.ceil(w)) + 2 * LUECKE + 1, int(np.ceil(h)) + 2 * LUECKE + 1
    im = Image.new('L', (W_, H_), 0); z = ImageDraw.Draw(im)
    for t in q_local: z.polygon([(x + LUECKE, y + LUECKE) for x, y in t], fill=1, outline=1)
    a = binary_dilation(np.asarray(im) > 0, iterations=LUECKE)
    voll = a.any(0); oben = np.where(voll, a.argmax(0), 10 ** 6); unten = np.where(voll, H_ - a[::-1].argmax(0), -10 ** 6)
    return oben, unten

def packen(s):
    sky = np.zeros(GR, np.int64)
    lage = []
    for e in inseln:
        w0, h0 = (e['hi'] - e['lo']) * s
        best = None
        for r in range(4):
            ql, w, h = drehen((e['q'] - e['lo']) * s, w0, h0, r)
            oben, unten = profil(ql, w, h); mw = len(oben)
            if mw > GR: continue
            voll = unten > -10 ** 6
            # y(x) = max_j (sky[x + j] − oben[j]) über belegte Spalten j
            n = GR - mw + 1
            fenster = np.lib.stride_tricks.sliding_window_view(sky, mw)[:n]            # (n, mw)
            y = (fenster[:, voll] - oben[voll]).max(1); y = np.maximum(y, 0)
            tief = y + unten[voll].max()
            ok = tief <= GR
            if not ok.any(): continue
            # Bewertung: tiefster Punkt nach dem Setzen, dann verlorene Fläche über der Insel
            verlust = ((y[:, None] + oben[voll][None]) - fenster[:, voll]).sum(1)
            wert = np.where(ok, tief * GR * 4 + verlust, np.iinfo(np.int64).max)
            x = int(np.argmin(wert))
            kand = (int(wert[x]), r, x, int(y[x]), oben, unten)
            if best is None or kand[0] < best[0]: best = kand
        if best is None: return None
        _, r, x, y, oben, unten = best
        voll = unten > -10 ** 6
        sky[x:x + len(oben)][voll] = np.maximum(sky[x:x + len(oben)][voll], y + unten[voll])
        lage.append((r, x + LUECKE, y + LUECKE))                                      # Ursprung des Inselkastens (ohne Rand) im Atlas
    return lage

flaeche_q = sum(e['flaeche'] for e in inseln)
s_alt = None
lo_s, hi_s = 0.5, 0.9
beste = None
for _ in range(9):
    s = (lo_s + hi_s) / 2; l = packen(s)
    print('  Maßstab %.4f: %s' % (s, 'passt' if l else 'zu groß'), flush=True)
    if l is None: hi_s = s
    else: lo_s, beste = s, (s, l)
s, lage = beste
# ---------------------------------------------------------------- Bild und neue UV
atlas = Image.new('RGB', (GR, GR), (128, 124, 118))
neuUV = np.zeros_like(UV)
abb = {}                                                                # Insel -> (r, w0, h0, lo, ax, ay)
for e, (r, ax, ay) in zip(inseln, lage):
    lo_, hi_ = e['lo'] - SAUM / s, e['hi'] + SAUM / s                 # Quellkasten mit Saum
    w0, h0 = (hi_ - lo_) * s
    wi, hi_px = int(np.ceil(w0)), int(np.ceil(h0))
    stueck = quelle.resize((wi, hi_px), Image.LANCZOS, box=(lo_[0], lo_[1], lo_[0] + wi / s, lo_[1] + hi_px / s))
    ql, w, h = drehen((e['q'] - lo_) * s, wi, hi_px, r)
    for _ in range(r % 4): stueck = stueck.transpose(Image.Transpose.ROTATE_90)
    # Versatz zwischen Bildausschnitt (mit Saum) und Inselkasten nach der Drehung: an einer Ecke ausgerechnet
    qk, _, _ = drehen((e['q'][:1, :1] - e['lo']) * s, (e['hi'] - e['lo'])[0] * s, (e['hi'] - e['lo'])[1] * s, r)
    versatz = ql[:1, :1] - qk
    ax2, ay2 = ax - versatz[0, 0, 0], ay - versatz[0, 0, 1]
    mk = Image.new('L', stueck.size, 0); z = ImageDraw.Draw(mk)
    for t in ql: z.polygon([tuple(p) for p in t], fill=255, outline=255)
    mk = Image.fromarray((binary_dilation(np.asarray(mk) > 0, iterations=SAUM) * 255).astype(np.uint8))
    ax2, ay2 = int(round(ax2)), int(round(ay2))
    atlas.paste(stueck, (ax2, ay2), mk)
    abb[e['id']] = (r, wi, hi_px, lo_, ax2, ay2)
    vi = np.unique(FT[e['tri']])
    pl, _, _ = drehen((src[vi] - lo_) * s, wi, hi_px, r)
    neuUV[vi, 0] = (ax2 + pl[:, 0]) / GR; neuUV[vi, 1] = 1 - (ay2 + pl[:, 1]) / GR
q = neuUV[FT] * GR; d1, d2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
p3 = P[F]; a3 = np.linalg.norm(np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0]), axis=1) / 2
qa = alt[FT] * GR; e1, e2 = qa[:, 1] - qa[:, 0], qa[:, 2] - qa[:, 0]; a2a = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
stat = {'massstab': round(s, 4), 'belegt_prozent': round(100 * a2.sum() / GR ** 2, 1), 'px_je_m': round(float(np.sqrt(a2.sum() / a3.sum())), 2),
        'vorher_belegt_prozent': round(100 * a2a.sum() / GR ** 2, 1), 'vorher_px_je_m': round(float(np.sqrt(a2a.sum() / a3.sum())), 2)}
print(json.dumps(stat))
# ---------------------------------------------------------------- Stufen: alte Atlas-UV -> Insel -> Scan -> neue Atlas-UV
# Insel je Dreieck der Stufe: Kasten der Insel im alten Atlas (Kästen überlappen dort nicht)
kasten_alt = np.full((GR, GR), -1, np.int32)
for e in inseln:
    vi = np.unique(FT[e['tri']]); u = alt[vi] * GR; x0, x1 = int(np.floor(u[:, 0].min())), int(np.ceil(u[:, 0].max())); y0, y1 = int(np.floor(GR - u[:, 1].max())), int(np.ceil(GR - u[:, 1].min()))
    kasten_alt[max(y0, 0):min(y1 + 1, GR), max(x0, 0):min(x1 + 1, GR)] = e['id']
# Abbildung alt -> Scan je Insel (Ausgleich, exakt affin: Maßstab, Drehung um 90°-Schritte, Verschiebung)
alt_zu_src = {}
for e in inseln:
    vi = np.unique(FT[e['tri']]); X = np.c_[alt[vi] * GR, np.ones(len(vi))]
    M, *_ = np.linalg.lstsq(X, src[vi], rcond=None); alt_zu_src[e['id']] = M
def neu_aus_src(i, sp):
    r, wi, hi_px, lo_, ax2, ay2 = abb[i]
    pl, _, _ = drehen((sp - lo_) * s, wi, hi_px, r)
    return np.stack([(ax2 + pl[..., 0]) / GR, 1 - (ay2 + pl[..., 1]) / GR], -1)
alt_bild = np.asarray(Image.open(f'{A}/atlas.png').convert('RGB')).astype(np.float32); neu_bild = np.asarray(atlas).astype(np.float32)
def farbe(bild, uv):
    x = np.clip((uv[:, 0] * GR).astype(int), 0, GR - 1); y = np.clip(((1 - uv[:, 1]) * GR).astype(int), 0, GR - 1); return bild[y, x]
pruef = {}; neu_stufen = {}
for stufe in ('nah', 'mittel', 'fern'):
    f = f'{A}/stufe_{stufe}.npz'; dd = dict(np.load(f)); U = dd['UV']                       # (n, 3, 2)
    mitte = U.mean(1); ii = kasten_alt[np.clip(((1 - mitte[:, 1]) * GR).astype(int), 0, GR - 1), np.clip((mitte[:, 0] * GR).astype(int), 0, GR - 1)]
    if (ii < 0).any(): raise SystemExit(f'{stufe}: {int((ii < 0).sum())} Dreiecke ohne Insel')
    U2 = np.empty_like(U)
    for i in np.unique(ii):
        m = ii == i; M = alt_zu_src[int(i)]
        sp = np.c_[U[m].reshape(-1, 2) * GR, np.ones(m.sum() * 3)] @ M
        U2[m] = neu_aus_src(int(i), sp).reshape(-1, 3, 2)
    a = farbe(alt_bild, U.mean(1)); b = farbe(neu_bild, U2.mean(1))
    pruef[stufe] = {'farbe_median': round(float(np.median(np.abs(a - b).mean(1))), 1), 'farbe_p95': round(float(np.percentile(np.abs(a - b).mean(1), 95)), 1)}
    dd['UV'] = U2; neu_stufen[f] = dd
# erst alles rechnen, dann schreiben (alte Stände als *_alt1)
for f, dd in neu_stufen.items():
    if not os.path.exists(f.replace('.npz', '_alt1.npz')): shutil.copy(f, f.replace('.npz', '_alt1.npz'))
    np.savez(f, **dd)
for f in ('atlas.png', 'tuerme_atlas.npz'):
    if not os.path.exists(f'{A}/' + f.replace('.', '_alt1.')): shutil.copy(f'{A}/{f}', f'{A}/' + f.replace('.', '_alt1.'))
atlas.save(f'{A}/atlas.png'); np.savez(f'{A}/tuerme_atlas.npz', P=P, F=F, UV=neuUV, FT=FT, turm=turm)
stat['pruefung_farbe'] = pruef
json.dump(stat, open(f'{A}/atlas_dicht.json', 'w'), indent=1)
print(json.dumps(stat))
