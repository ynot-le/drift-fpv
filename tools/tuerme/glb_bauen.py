# Baut assets/cinque/felsen/felsen.glb aus stufe_<nah|mittel|fern>.npz (bl_stufen.py), der Bodenfläche G (boden_g.npz) und dem Gelände des Spiels (hoehe.bin).
# Aufruf: python -I glb_bauen.py <arbeitsordner> <ziel.glb>   (Gelände: HOEHE_BIN oder <arbeitsordner>/hoehe_bau/neu/boden/hoehe.bin)
# Je Stufe und Turm ein Netz mit zwei Teilen: 0 = Scan (Material „fels“), 1 = Schürze an den offenen Rändern nahe am Boden (Material „fels_schuerze“,
# Auslauf ins Gelände nach gemein.auslauf: setzt die Fläche des Randdreiecks fort, bis sie im Gelände steckt, dann senkrecht bis 3 m darunter).
# Glatte Normalen (über die Lage, nicht die UV); die Schürze trägt die UV ihrer Randkante (das Spiel nimmt daraus nur die weiche Randfarbe, die Struktur
# kommt aus dem Felsbild, src/karten/cinque_bau.js). Spielkoordinaten (RAHMEN.json): x = E − 732600, y = H − 2100, z = 5154900 − N; aus Blender: x = X, y = Z, z = −Y.
# UV wie bildTextur im Spiel: v = 0 unten im Bild (nicht spiegeln). Materialien ohne Bild (felsen_farbe.jpg/.bin lädt das Spiel).
# Gepackt mit KHR_mesh_quantization und EXT_meshopt_compression (GLB_ROH=1: ohne meshopt, zum Vergleich). Kennzahlen der Schürze: <arbeitsordner>/schuerze_stat.json
import sys, os, json, struct, hashlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gemein import Gitter, TUERME, auslauf, gelaende_spiel, hoehe_bin
A, ZIEL = sys.argv[1], sys.argv[2]
E0, N0, H0 = 732600.0, 5154900.0, 2100.0
bg = np.load(f'{A}/boden_g.npz'); g = Gitter(*(float(bg[k]) for k in ('E0', 'E1', 'N0', 'N1', 'zelle'))); G = bg['G']
C, SCHUERZE = float(bg['C']), float(bg['SCHUERZE'])
def G_an(X, Y): return g.abfragen(G, X + E0, Y + N0, cval=None) - H0      # Bodenhöhe in Blender-Z
HB = hoehe_bin(A); gel = gelaende_spiel(HB)
def T_an(X, Y): return gel(X, -Y)                                          # Gelände des Spiels in Blender-Z (Spiel z = −Y)
print('Gelände', HB, hashlib.sha1(open(HB, 'rb').read()).hexdigest()[:12])
schuerze_stat = {}

def stufe_bauen(name):
    d = np.load(f'{A}/stufe_{name}.npz'); P, F, UVc, T = d['P'], d['F'].astype(np.int64), d['UV'], d['T']
    # Ausrichtung prüfen: Flächennormalen zeigen nach außen (oben im Mittel)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if fn[:, 2].sum() < 0: F = F[:, ::-1]; UVc = UVc[:, ::-1]; fn = -fn
    # glatte Normalen je Lage
    vn = np.zeros_like(P)
    for k in range(3): np.add.at(vn, F[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    # Schürze mit Auslauf an den offenen Rändern nahe am Boden
    au = auslauf(P, F, G_an, T_an)
    rk, ecke, kf, kpos = au['kanten'], au['ecke'], au['kf'], au['kpos']
    ru = np.stack([UVc[kf, kpos[:, 0]], UVc[kf, kpos[:, 1]]], 1)                       # UV der Randecken im Randdreieck
    mi, un, rv = au['mitte'], au['unten'], au['rv']
    # Normalen der Schürze je Randecke (über beide Bänder), oben die des Scans (glatter Übergang an der Schnittkante)
    pa, pb = P[rk[:, 0]], P[rk[:, 1]]; ma, mb, ua_, ub_ = mi[ecke[:, 0]], mi[ecke[:, 1]], un[ecke[:, 0]], un[ecke[:, 1]]
    n1 = np.cross(pa - pb, ma - pb) + np.cross(ma - pb, mb - pb); n2 = np.cross(ma - mb, ua_ - mb) + np.cross(ua_ - mb, ub_ - mb)
    nm = np.zeros((len(rv), 3)); nu = np.zeros((len(rv), 3))
    for k in (0, 1): np.add.at(nm, ecke[:, k], n1 + n2); np.add.at(nu, ecke[:, k], n2)
    nm /= np.maximum(np.linalg.norm(nm, axis=1, keepdims=True), 1e-12); nu /= np.maximum(np.linalg.norm(nu, axis=1, keepdims=True), 1e-12)
    # Kennzahlen: sichtbarer Teil (über dem Gelände) vorher als senkrechter Vorhang, jetzt Auslauf
    oben_ueber = P[rv, 2] - T_an(P[rv, 0], P[rv, 1]); hor = np.linalg.norm(mi[:, :2] - P[rv, :2], axis=1)
    schuerze_stat[name] = {'randkanten': int(len(rk)), 'randecken': int(len(rv)), 'laenge_m': round(float(np.linalg.norm(pb - pa, axis=1).sum()), 1),
                           'vorhang_ueber_gelaende_m': {'median': round(float(np.median(oben_ueber)), 2), 'p95': round(float(np.percentile(oben_ueber, 95)), 2), 'max': round(float(oben_ueber.max()), 2)},
                           'auslauf_waagrecht_m': {'median': round(float(np.median(hor)), 2), 'p95': round(float(np.percentile(hor, 95)), 2), 'max': round(float(hor.max()), 2)},
                           'auslauf_neigung_grad': {'median': round(float(np.median(np.degrees(np.arctan2(-au['richtung'][:, 2], np.linalg.norm(au['richtung'][:, :2], axis=1))))), 1)},
                           'senkrecht_anteil': round(float((hor < .05).mean()), 3), 'gelaende_erreicht_anteil': round(float(au['erreicht'].mean()), 4),
                           'gefaltete_kanten': int(au['gefaltet'].sum()), 'runden_entfaltet': int(au['runden']), 'enden_zusammengelegt': int(au['zusammengelegt'])}
    print(f'  {name}: Randkanten am Boden {len(rk)} (Schürze mit Auslauf)', json.dumps(schuerze_stat[name], ensure_ascii=False))
    # Ausgabe je Turm: Ecken = (Lage, UV) eindeutig; Schürze mit eigenen Ecken je Kante (UV der Kante), Lage je Randecke gemeinsam (ohne Fugen)
    netze = {}
    for i, (kname, *_r) in enumerate(TUERME):
        m = T == i + 1
        f, uvc = F[m], UVc[m]
        pos = P[f.ravel()]; nor = vn[f.ravel()]; uv = uvc.reshape(-1, 2)
        schl = np.concatenate([f.ravel()[:, None].astype(np.float64), np.round(uv * 1e6)], 1)
        _, erst, idx = np.unique(schl, axis=0, return_index=True, return_inverse=True)
        teile = [(pos[erst], nor[erst], uv[erst], idx.reshape(-1, 3), 0)]
        mk = m[kf]
        if mk.any():
            n_ = int(mk.sum()); q = np.arange(n_)
            a, b = rk[mk, 0], rk[mk, 1]; ia, ib = ecke[mk, 0], ecke[mk, 1]; ua, ub = ru[mk, 0], ru[mk, 1]
            # Reihenfolge je Kante: b, a (oben), a', b' (Ende des Auslaufs), a'', b'' (unter dem Gelände)
            Ps = np.concatenate([P[b], P[a], mi[ia], mi[ib], un[ia], un[ib]])
            Ns = np.concatenate([vn[b], vn[a], nm[ia], nm[ib], nu[ia], nu[ib]])
            Us = np.concatenate([ub, ua, ua, ub, ua, ub])
            sb, sa, sam, sbm, sau, sbu = (k * n_ + q for k in range(6))
            Is = np.concatenate([np.stack([sb, sa, sam], 1), np.stack([sb, sam, sbm], 1), np.stack([sbm, sam, sau], 1), np.stack([sbm, sau, sbu], 1)])
            teile.append((Ps, Ns, Us, Is, 1))
        netze[f'felsen_{kname}_{name}'] = teile
    return netze

def glb_schreiben(pfad, netze, extras, packen=True):
    """GLB mit KHR_mesh_quantization (Lage int16 je Netz mit gleichmäßiger Knotenskala, Normale int8, UV uint16 normiert) und, wenn packen,
    EXT_meshopt_compression (Ecken für den Grafikcache und den Abruf geordnet, Kodierung Version 0: three.js liest Decoder ab meshoptimizer 0.22)."""
    import meshoptimizer as mo
    mo.encode_vertex_version(0); mo.encode_index_version(1)
    b = bytearray(); bv = []; ac = []; ms = []; nd = []; ersatz = [0]
    def ausrichten(buf):
        while len(buf) % 4: buf.append(0)
    def view(roh, ziel=None, stride=None, art=None, n=None):
        """roh = unkomprimierte Bytes. Mit packen: komprimiert in Puffer 0, Ersatzpuffer 1 ohne Daten (fallback)."""
        if packen:
            ausrichten(b)
            if art == 'ATTRIBUTES': enc = mo.encode_vertex_buffer(np.frombuffer(roh, np.uint8).reshape(n, stride), n, stride)
            else: enc = mo.encode_index_buffer(np.frombuffer(roh, '<u2' if stride == 2 else '<u4').astype(np.uint32), n, int(np.frombuffer(roh, '<u2' if stride == 2 else '<u4').max()) + 1)
            # Probe: Rückweg muss die Bytes genau wiedergeben
            if art == 'ATTRIBUTES': zurueck = mo.decode_vertex_buffer(n, stride, enc).tobytes()          # float32-Sicht, Bytes wie kodiert
            else: zurueck = mo.decode_index_buffer(n, 4, enc).astype('<u2' if stride == 2 else '<u4').tobytes()
            if art == 'TRIANGLES':
                # der Index-Kodierer darf die Ecken eines Dreiecks drehen (Umlaufsinn bleibt): vergleichen nach Drehung auf die kleinste Ecke vorn
                def kanon(t):
                    t = np.frombuffer(t, '<u2' if stride == 2 else '<u4').reshape(-1, 3).astype(np.int64); k = np.argmin(t, 1)
                    return np.stack([t[np.arange(len(t)), k], t[np.arange(len(t)), (k + 1) % 3], t[np.arange(len(t)), (k + 2) % 3]], 1)
                gleich = np.array_equal(kanon(zurueck), kanon(roh))
            else: gleich = zurueck == roh
            if not gleich: raise SystemExit(f'meshopt: Rückweg weicht ab ({art}, Schritt {stride}, {n})')
            ext = {'buffer': 0, 'byteOffset': len(b), 'byteLength': len(enc), 'byteStride': stride, 'count': n, 'mode': art}
            b.extend(enc)
            ersatz[0] += -ersatz[0] % 4
            v = {'buffer': 1, 'byteOffset': ersatz[0], 'byteLength': len(roh), 'extensions': {'EXT_meshopt_compression': ext}}
            ersatz[0] += len(roh)
        else:
            ausrichten(b); v = {'buffer': 0, 'byteOffset': len(b), 'byteLength': len(roh)}; b.extend(roh)
        if ziel: v['target'] = ziel
        if stride and art == 'ATTRIBUTES': v['byteStride'] = stride
        bv.append(v); return len(bv) - 1
    def acc(a, ct, ty, ziel, norm=False, mm=None, stride=None, art='ATTRIBUTES', anzahl=None):
        n = len(a) if anzahl is None else anzahl
        o = {'bufferView': view(a.tobytes(), ziel, stride, art, n), 'componentType': ct, 'count': n, 'type': ty}
        if norm: o['normalized'] = True
        if mm is not None: o['min'], o['max'] = mm
        ac.append(o); return len(ac) - 1
    fehler_max = 0.0
    for name, teile in netze.items():
        # Lage int16: Mitte + gleichmäßige Skala je Netz (Knoten), für alle Teile gleich (Normalen bleiben unverzerrt)
        alle = np.concatenate([np.stack([t[0][:, 0], t[0][:, 2], -t[0][:, 1]], 1) for t in teile])
        mitte = (alle.min(0) + alle.max(0)) / 2; skala = float(np.abs(alle - mitte).max()) / 32767.0
        prims = []
        for Pb, Nb, UVb, I, mat_i in teile:
            p = np.stack([Pb[:, 0], Pb[:, 2], -Pb[:, 1]], 1)                     # Blender -> Spiel
            no = np.stack([Nb[:, 0], Nb[:, 2], -Nb[:, 1]], 1)
            nv = len(p); idx = I.astype(np.uint32).ravel()
            # Ordnung: Grafikcache, dann Abruf (Ecken in Reihenfolge der ersten Nutzung)
            cache = np.empty_like(idx); mo.optimize_vertex_cache(cache, idx, len(idx), nv)
            remap = np.empty(nv, np.uint32); neu_n = mo.optimize_vertex_fetch_remap(remap, cache, len(cache), nv)
            ok = remap != 0xFFFFFFFF
            p2 = np.zeros((neu_n, 3)); p2[remap[ok]] = p[ok]; no2 = np.zeros((neu_n, 3)); no2[remap[ok]] = no[ok]; uv2 = np.zeros((neu_n, 2)); uv2[remap[ok]] = UVb[ok]
            idx2 = remap[cache]; p, no, UVb, nv = p2, no2, uv2, neu_n
            q = np.round((p - mitte) / skala).astype(np.int16)
            fehler_max = max(fehler_max, float(np.abs(q * skala + mitte - p).max()))
            pq = np.zeros((nv, 4), '<i2'); pq[:, :3] = q
            nq = np.zeros((nv, 4), np.int8); nq[:, :3] = np.round(no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9) * 127)
            uq = np.round(np.clip(UVb, 0, 1) * 65535).astype('<u2')
            at = {'POSITION': acc(pq, 5122, 'VEC3', 34962, mm=(q.min(0).astype(int).tolist(), q.max(0).astype(int).tolist()), stride=8),
                  'NORMAL': acc(nq, 5120, 'VEC3', 34962, True, stride=4),
                  'TEXCOORD_0': acc(uq, 5123, 'VEC2', 34962, True, stride=4)}
            kurz = nv <= 65535
            ix = acc(idx2.astype('<u2' if kurz else '<u4'), 5123 if kurz else 5125, 'SCALAR', 34963, stride=2 if kurz else 4, art='TRIANGLES')
            prims.append({'attributes': at, 'indices': ix, 'material': mat_i})
        ms.append({'name': name, 'primitives': prims})
        nd.append({'name': name, 'mesh': len(ms) - 1, 'translation': [float(v) for v in mitte], 'scale': [skala] * 3})
    mat = [{'name': 'fels', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 1}},
           {'name': 'fels_schuerze', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 1}}]
    ext = ['KHR_mesh_quantization'] + (['EXT_meshopt_compression'] if packen else [])
    js = {'asset': {'version': '2.0', 'generator': 'drift-tuerme', 'extras': extras}, 'extensionsUsed': ext, 'extensionsRequired': ext,
          'scene': 0, 'scenes': [{'nodes': list(range(len(nd)))}], 'nodes': nd, 'meshes': ms, 'materials': mat, 'accessors': ac, 'bufferViews': bv}
    ausrichten(b)
    js['buffers'] = [{'byteLength': len(b)}] + ([{'byteLength': ersatz[0] + (-ersatz[0] % 4), 'extensions': {'EXT_meshopt_compression': {'fallback': True}}}] if packen else [])
    j = json.dumps(js, separators=(',', ':'), ensure_ascii=False).encode(); j += b' ' * (-len(j) % 4)
    open(pfad, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(b)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\0') + bytes(b))
    return fehler_max

netze = {}
stat = {}
for s in ('nah', 'mittel', 'fern'):
    n = stufe_bauen(s); netze.update(n)
    stat[s] = {k: int(sum(len(t[3]) for t in v)) for k, v in n.items()}
    print(s, 'Dreiecke', sum(stat[s].values()), stat[s])
extras = {'quelle': 'Cinque Torri (Five Towers), Amerigo Corradetti, Sketchfab, CC BY 4.0; eingepasst ins LiDAR-DTM MASE PST 2009/2010 (CC BY 4.0)',
          'koordinaten': 'Spiel: x = E − 732600, y = H − 2100, z = 5154900 − N (EPSG:32632)', 'uv': 'v = 0 unten im Bild (bildTextur), nicht spiegeln', 'lage': 'int16 je Netz, Mitte und Skala am Knoten',
          'teile': 'je Netz Teil 0 = Scan (fels), Teil 1 = Schürze mit Auslauf ins Gelände (fels_schuerze, UV = Randkante)'}
fehler = glb_schreiben(ZIEL, netze, extras, packen=os.environ.get('GLB_ROH') != '1')
print('Rundung der Lage höchstens', round(fehler * 1000, 2), 'mm')
json.dump(stat, open(f'{A}/glb_stat.json', 'w'), indent=1)
json.dump(schuerze_stat, open(f'{A}/schuerze_stat.json', 'w'), indent=1, ensure_ascii=False)
print('geschrieben', ZIEL, os.path.getsize(ZIEL) // 1024, 'KB')
