// Gelände aus einem 16-Bit-Höhenraster (assets/<karte>/boden/hoehe.bin, docs/VERTRAG-teufelsberg.md): RTIN-Kacheln (src/rtin.js) für das Bild,
// dieselben Dreiecke für den Aufprall. hoehe() liefert die Fläche der feinsten Stufe, und die Kacheln bis 200 m um die Kamera sind immer
// in dieser Stufe gezeichnet (Kachel unter der Drohne und alle bis 300 m): Was man sieht, ist auch fest.
import { BatchedMesh, BufferGeometry, BufferAttribute, Vector3 } from 'three';
import { Martini, Kachel } from './rtin.js';

// Nennfehler je Stufe in m (martini weicht real etwa doppelt so weit ab), Grenzen der Stufen in m, Länge der Randstreifen (≥ 3 × gröbster Nennfehler, dazu die echte Abweichung).
// Vorgabe für den Teufelsberg; andere Karten geben Stufen und Grenzen in ihrer Beschreibung vor („gelaende“: { stufen, grenzen }, eine Grenze weniger als Stufen)
// RAND: Fehler der Kantenpunkte. Über dem Nennfehler der feinsten Stufe, darunter dem der mittleren: Die feinste Stufe (Bild nah und Aufprall) nimmt alle
// Kantenpunkte auf, Nachbarkacheln stoßen dort mit denselben Ecken und Höhen aneinander (Prüfung 23.12.: vorher sprang die Aufprallhöhe an Kachelkanten
// um bis zu 11,7 cm und die Hubregel meldete „Hang“ auf flachem Boden). Die gröberen Stufen bleiben sparsam, ihre Fugen schließen die Randstreifen
const KACHEL = 256, STUFEN = [.1, .25, 1], GRENZE = [300, 1000], HYSTERESE = 1.15, SCHURZ = 6, RAND = .2;
// Plätze für die feinste Stufe, wenn sie nur nach Bedarf gebaut wird (nahNachBedarf): Kacheln bis zur ersten Grenze um die Kamera, an einer Ecke höchstens vier je Block
const PLAETZE = 8;

// Kopf 32 Byte klein-endig: "HOEH", Breite, Höhe (UInt32), x0, z0, Schritt, Versatz, Skala (Float32); danach UInt16 je Punkt,
// ab der zweiten Zeile als Differenz zum Wert darüber (mod 65536). y = Wert × Skala + Versatz
// ab = Byte, an dem der Block beginnt. ende = Byte nach dem Block: Dort kann ein weiterer Block folgen (Cinque Torri: 2 m für das ganze Raster, dahinter 1 m um die Türme)
export function rasterLesen(puffer, ab = 0) {
  const d = new DataView(puffer, ab), kennung = String.fromCharCode(d.getUint8(0), d.getUint8(1), d.getUint8(2), d.getUint8(3));
  if (kennung !== 'HOEH') throw Error('hoehe.bin: Kennung ' + JSON.stringify(kennung));
  const b = d.getUint32(4, true), h = d.getUint32(8, true), x0 = d.getFloat32(12, true), z0 = d.getFloat32(16, true), schritt = d.getFloat32(20, true), versatz = d.getFloat32(24, true), skala = d.getFloat32(28, true);
  if (puffer.byteLength < ab + 32 + b * h * 2) throw Error('hoehe.bin: zu kurz');
  const w = new Uint16Array(puffer.slice(ab + 32, ab + 32 + b * h * 2)), y = new Float32Array(b * h);
  for (let r = 1; r < h; r++) for (let o = r * b, c = 0; c < b; c++) w[o + c] += w[o - b + c];
  for (let i = 0; i < y.length; i++) y[i] = w[i] * skala + versatz;
  return { b, h, x0, z0, schritt, y, ende: ab + 32 + b * h * 2 };
}
// Alle Blöcke einer Datei nacheinander (ein Block = Teufelsberg)
export function rasterLesenAlle(puffer) {
  const bloecke = []; let ab = 0;
  while (ab + 32 <= puffer.byteLength && new Uint8Array(puffer, ab, 4).every((c, i) => c === 'HOEH'.charCodeAt(i))) { const r = rasterLesen(puffer, ab); bloecke.push(r); ab = r.ende; }
  if (!bloecke.length) rasterLesen(puffer);                // wirft mit der Kennung
  return bloecke;
}
// Fugen zwischen einem feinen Block und dem gröberen Raster schließen: Auf dem Rand des feinen Blocks liegen die Zwischenpunkte genau auf der Geraden
// zwischen den groben Punkten, und die groben Randpunkte bekommen die Höhe des feinen Blocks. Dann ist die Kante in beiden Netzen derselbe Streckenzug
// und die Aufprallhöhe über die Naht stetig
function nahtAngleichen(grob, fein) {
  const v = Math.round(grob.schritt / fein.schritt); if (v < 1 || Math.abs(v * fein.schritt - grob.schritt) > 1e-6) throw Error('Gelände: feiner Block passt nicht ins Raster');
  const fy = fein.y, gy = grob.y, B = fein.b, H = fein.h, c0 = Math.round((fein.x0 - grob.x0) / grob.schritt), r0 = Math.round((fein.z0 - grob.z0) / grob.schritt);
  if ((B - 1) % v || (H - 1) % v) throw Error('Gelände: feiner Block endet zwischen groben Punkten');
  const kante = (n, o, s) => { for (let i = 0; i < n - 1; i += v) { const a = fy[o + i * s], c = fy[o + (i + v) * s]; for (let k = 1; k < v; k++) fy[o + (i + k) * s] = a + (c - a) * k / v; } };
  kante(B, 0, 1); kante(B, (H - 1) * B, 1); kante(H, 0, B); kante(H, B - 1, B);
  const setze = (c, r, wert) => { if (c >= 0 && r >= 0 && c < grob.b && r < grob.h) gy[r * grob.b + c] = wert; };
  for (let i = 0; i < B; i += v) { setze(c0 + i / v, r0, fy[i]); setze(c0 + i / v, r0 + (H - 1) / v, fy[(H - 1) * B + i]); }
  for (let j = 0; j < H; j += v) { setze(c0, r0 + j / v, fy[j * B]); setze(c0 + (B - 1) / v, r0 + j / v, fy[j * B + B - 1]); }
}

export class Gelaende {
  // raster aus rasterLesen. Die Kachelgröße 256 verlangt (Breite − 1) als Vielfaches von 256.
  // stufen/grenzen: Nennfehler und Grenzen je Stufe (Vorgabe Teufelsberg). fein: zweiter Block mit kleinerem Schritt, der ganze Kacheln des Rasters deckt;
  // dort zeichnet und rechnet nur der feine Block (Cinque Torri: 1 m um die Türme im 2-m-Raster)
  // rand: Fehler der Kantenpunkte (zwischen den Nennfehlern der beiden feinsten Stufen; Vorgabe RAND, wenn er dazwischen liegt). schurz: Länge der Randstreifen
  // (mindestens SCHURZ, sonst 2,5 × gröbster Nennfehler). nahNachBedarf: die feinste Stufe nur für die Kacheln nahe der Kamera ins Netz legen (PLAETZE),
  // die anderen zeichnen dort Stufe 1. Spart bei rauem Gelände drei Viertel des Netzspeichers (Cinque Torri 23.12.: 5,3 von 7,0 Mio. Dreiecken)
  constructor(raster, { stufen = STUFEN, grenzen = GRENZE, fein = null, martini = null, rand, schurz, nahNachBedarf = false } = {}) {
    const { b, h, x0, z0, schritt, y } = raster;
    if ((b - 1) % KACHEL || (h - 1) % KACHEL) throw Error('Gelände: Raster ' + b + ' × ' + h + ' passt nicht zu Kacheln von ' + KACHEL);
    if (grenzen.length !== stufen.length - 1) throw Error('Gelände: ' + stufen.length + ' Stufen brauchen ' + (stufen.length - 1) + ' Grenzen');
    rand ??= RAND > stufen[0] && (stufen.length < 2 || RAND < stufen[1]) ? RAND : stufen.length > 1 ? Math.sqrt(stufen[0] * stufen[1]) : stufen[0] * 2;
    schurz ??= Math.max(SCHURZ, 2.5 * stufen[stufen.length - 1]);
    Object.assign(this, { b, h, x0, z0, schritt, y, stufen, grenzen, rand, schurz, nahNachBedarf: nahNachBedarf && stufen.length > 1 }); this.nx = (b - 1) / KACHEL; this.nz = (h - 1) / KACHEL;
    this.x1 = x0 + (b - 1) * schritt; this.z1 = z0 + (h - 1) * schritt; this.tri = new Int32Array(6); this.wahl = [];
    const m = martini ?? new Martini(KACHEL + 1); this.kacheln = [];
    if (fein) { nahtAngleichen(raster, fein); this.fein = new Gelaende(fein, { stufen, grenzen, martini: m, rand, schurz, nahNachBedarf }); }      // Naht zuerst, dann rechnen beide Blöcke mit denselben Randhöhen
    const w = KACHEL * schritt, f = this.fein, deckt = (i, j) => !!f && x0 + i * w >= f.x0 - 1e-6 && x0 + (i + 1) * w <= f.x1 + 1e-6 && z0 + j * w >= f.z0 - 1e-6 && z0 + (j + 1) * w <= f.z1 + 1e-6;
    // Gedeckte Kacheln bekommen keine eigene Kachel (spart Rechenzeit beim Laden und 264 KB je Kachel), dort fragt jede Abfrage den feinen Block
    this.aus = [];
    for (let j = 0; j < this.nz; j++) for (let i = 0; i < this.nx; i++) { const weg = deckt(i, j); this.kacheln.push(weg ? null : new Kachel(m, y, b, i * KACHEL, j * KACHEL, rand)); this.aus.push(weg); }
  }
  // Punkt im feinen Block (dort gelten seine Dreiecke). Wie dreieck() am Rand des Rasters festgehalten: Punkte außerhalb fragen die Randkachel.
  // Mit 1 µm Spielraum: Knapp westlich oder nördlich der Kante (x = −2e-13, aus Schritten wie −0,4 + n · 0,5/360) rundet dreieck() im groben Raster
  // genau auf die erste gedeckte Kachel, die keine eigene hat (Abbruch, test/gelaende_cinque.cjs kante_knapp_aussen). Der feine Block hält solche Punkte am Rand fest
  imFeinen(x, z) {
    const f = this.fein, e = 1e-6; if (!f) return false;
    x = x < this.x0 ? this.x0 : x > this.x1 ? this.x1 : x; z = z < this.z0 ? this.z0 : z > this.z1 ? this.z1 : z;
    return x >= f.x0 - e && x <= f.x1 + e && z >= f.z0 - e && z <= f.z1 + e;
  }
  // Rasterwert an Spalte c, Zeile r (am Rand festgehalten)
  wert(c, r) { c = c < 0 ? 0 : c >= this.b ? this.b - 1 : c; r = r < 0 ? 0 : r >= this.h ? this.h - 1 : r; return this.y[r * this.b + c]; }
  // Dreieck der feinsten Stufe unter (x, z), Ecken in Rasterspalten/-zeilen. Außerhalb: am Rand festgehalten, nicht endliche Werte (NaN) an der Ecke x0/z0
  dreieck(x, z) {
    let gx = (x - this.x0) / this.schritt, gz = (z - this.z0) / this.schritt;
    gx = gx >= 0 ? gx > this.b - 1 ? this.b - 1 : gx : 0; gz = gz >= 0 ? gz > this.h - 1 ? this.h - 1 : gz : 0;
    const i = Math.min(this.nx - 1, Math.floor(gx / KACHEL)), j = Math.min(this.nz - 1, Math.floor(gz / KACHEL)), k = this.kacheln[j * this.nx + i];
    const lx = gx - i * KACHEL, lz = gz - j * KACHEL, t = k.dreieck(lx, lz, this.stufen[0], this.tri);
    return { k, lx, lz, t };
  }
  // Höhe der sichtbaren Fläche (feinste Stufe), baryzentrisch im Dreieck
  hoehe(x, z) {
    if (this.fein && this.imFeinen(x, z)) return this.fein.hoehe(x, z);
    const { k, lx, lz, t } = this.dreieck(x, z), [ax, ay, bx, by, cx, cy] = t;
    const ha = k.hoehe(ax, ay), hb = k.hoehe(bx, by), hc = k.hoehe(cx, cy), det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    const wa = ((by - cy) * (lx - cx) + (cx - bx) * (lz - cy)) / det, wb = ((cy - ay) * (lx - cx) + (ax - cx) * (lz - cy)) / det;
    return wa * ha + wb * hb + (1 - wa - wb) * hc;
  }
  // Flächennormale des Dreiecks [nx, ny, nz], ny > 0
  normale(x, z) {
    if (this.fein && this.imFeinen(x, z)) return this.fein.normale(x, z);
    const { k, t } = this.dreieck(x, z), [ax, ay, bx, by, cx, cy] = t, s = this.schritt;
    const ux = (bx - ax) * s, uy = k.hoehe(bx, by) - k.hoehe(ax, ay), uz = (by - ay) * s, vx = (cx - ax) * s, vy = k.hoehe(cx, cy) - k.hoehe(ax, ay), vz = (cy - ay) * s;
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; if (ny < 0) { nx = -nx; ny = -ny; nz = -nz; }
    const l = Math.hypot(nx, ny, nz) || 1; return [nx / l, ny / l, nz / l];
  }
  // Neigung in Grad aus der Dreiecksnormale
  neigung(x, z) { return Math.acos(Math.min(1, this.normale(x, z)[1])) * 180 / Math.PI; }

  // Netz einer Kachel bei Nennfehler fehler: Ecken in Weltkoordinaten, Normalen aus dem Raster, Randstreifen an allen vier Kanten
  kachelNetz(k, fehler) {
    const n = new Vector3(), { vertices, triangles } = k.netz(fehler), anzahl = vertices.length / 2, rand = [[], [], [], []], max = KACHEL;
    for (let v = 0; v < anzahl; v++) { const x = vertices[2 * v], y = vertices[2 * v + 1]; if (x === 0) rand[0].push(v); if (x === max) rand[1].push(v); if (y === 0) rand[2].push(v); if (y === max) rand[3].push(v); }
    const schurz = rand.reduce((s, r) => s + r.length, 0), p = new Float32Array((anzahl + schurz) * 3), q = new Float32Array((anzahl + schurz) * 3);
    const ix = new Uint32Array(triangles.length + rand.reduce((s, r) => s + Math.max(0, r.length - 1) * 6, 0)); ix.set(triangles);
    for (let v = 0; v < anzahl; v++) {
      const c = k.c0 + vertices[2 * v], r = k.r0 + vertices[2 * v + 1];
      p[v * 3] = this.x0 + c * this.schritt; p[v * 3 + 1] = this.y[r * this.b + c]; p[v * 3 + 2] = this.z0 + r * this.schritt;
      n.set(this.wert(c - 1, r) - this.wert(c + 1, r), 2 * this.schritt, this.wert(c, r - 1) - this.wert(c, r + 1)).normalize(); n.toArray(q, v * 3);
    }
    // Randstreifen: jede Kachelkante bekommt eine senkrechte Schürze nach unten, nach außen gewandt. Sie schließt Spalten zu gröberen Nachbarn
    let o = anzahl, t = triangles.length;
    rand.forEach((liste, seite) => {
      const entlang = seite < 2 ? 1 : 0; liste.sort((a, b) => vertices[2 * a + entlang] - vertices[2 * b + entlang]); const start = o;
      for (const v of liste) { p[o * 3] = p[v * 3]; p[o * 3 + 1] = p[v * 3 + 1] - this.schurz; p[o * 3 + 2] = p[v * 3 + 2]; q[o * 3] = q[v * 3]; q[o * 3 + 1] = q[v * 3 + 1]; q[o * 3 + 2] = q[v * 3 + 2]; o++; }
      // Außen: West (-x), Ost (+x), Nord (-z), Süd (+z). Reihenfolge so, dass die Fläche nach außen zeigt
      const umkehren = seite === 0 || seite === 3;
      for (let i = 0; i + 1 < liste.length; i++) {
        const a = liste[i], b = liste[i + 1], a2 = start + i, b2 = start + i + 1;
        if (umkehren) ix.set([a, a2, b, b, a2, b2], t); else ix.set([a, b, a2, b, b2, a2], t); t += 6;
      }
    });
    const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(p, 3)); g.setAttribute('normal', new BufferAttribute(q, 3)); g.setIndex(new BufferAttribute(ix, 1));
    g.computeBoundingBox(); g.computeBoundingSphere(); return g;
  }
  // Netz der Kachel nr in Stufe s als eigene Geometrie (für Prüfungen; das Spiel zeichnet die BatchedMesh)
  kachelGeometrie(nr, s = 0) { return this.kachelNetz(this.kacheln[nr], this.stufen[s]); }
  // Geländenetz: eine BatchedMesh, Ecken in Weltkoordinaten (Batch-Matrix = Einheit), je Kachel alle Stufen als eigene Geometrie.
  // Die Quellgeometrien werden nach dem Übertrag freigegeben (vorher hielt das Gelände 26 MB doppelt), es bleiben die Hüllkästen je Kachel
  // Mit feinem Block: eine gemeinsame BatchedMesh, Kacheln des Rasters, die der feine Block deckt, fehlen darin (Einträge null).
  // nahNachBedarf: Stufe 0 liegt nicht je Kachel im Netz, sondern in PLAETZE gemeinsamen Plätzen (so groß wie die größte Kachel in Stufe 0); Anfangs zeichnet jede Kachel Stufe 1
  netzBauen(material) {
    const bloecke = this.bloecke = [this, ...(this.fein ? [this.fein] : [])], bedarf = this.nahNachBedarf;
    const teile = bloecke.map(g => g.kacheln.map((k, i) => g.aus?.[i] ? null : g.stufen.map(fehler => g.kachelNetz(k, fehler))));
    let ecken = 0, indizes = 0, anzahl = 0, platzE = 0, platzI = 0, groesste = null;
    for (const t of teile) for (const s of t) if (s) {
      anzahl++;
      s.forEach((g, n) => {
        if (bedarf && n === 0) { if (g.index.count > platzI) groesste = g; platzE = Math.max(platzE, g.attributes.position.count); platzI = Math.max(platzI, g.index.count); }
        else { ecken += g.attributes.position.count; indizes += g.index.count; }
      });
    }
    const plaetze = bedarf ? PLAETZE : 0, netz = new BatchedMesh(anzahl, ecken + plaetze * platzE, indizes + plaetze * platzI, material); netz.name = 'gelaende';
    bloecke.forEach((g, n) => {
      const t = teile[n];
      g.ids = t.map(stufen => stufen && stufen.map((q, s) => bedarf && s === 0 ? null : netz.addGeometry(q)));
      g.instanzen = g.ids.map(s => s && netz.addInstance(s[bedarf ? 1 : 0])); g.wahl = g.ids.map(() => bedarf ? 1 : 0); g.platz = g.ids.map(() => null);
      g.boxen = t.map(s => s && s[0].boundingBox.clone()); g.netz = netz; g.dreieckeJeStufe = t.map(s => s && s.map(q => q.index.count / 3));
    });
    this.plaetze = bedarf ? Array.from({ length: plaetze }, () => ({ id: netz.addGeometry(groesste, platzE, platzI), wer: null })) : null;
    for (const t of teile) for (const s of t) for (const q of s ?? []) q.dispose();
    netz.receiveShadow = true; netz.castShadow = false; netz.frustumCulled = false;     // jede Kachel wird einzeln geprüft (perObjectFrustumCulled)
    return netz;
  }
  // Stufe je Kachel nach Abstand zur Kamera: bis 300 m immer die feinste (Bild = Aufprall), bis 1000 m die mittlere, darüber die gröbste.
  // Gröber wird eine Kachel erst 15 % jenseits der Grenze, damit an der Grenze nichts flackert
  // Allgemein für n Stufen: Stufe 0 nach waagrechtem Abstand, die übrigen nach Abstand im Raum. Mit den Vorgaben genau wie vorher (0 bis 300 m, 1 bis 1000 m, sonst 2).
  // nahNachBedarf: Kacheln, die Stufe 0 verlassen, geben ihren Platz zuerst frei; neue bekommen je Aufruf höchstens zwei (je 2–8 ms), bis dahin Stufe 1
  aktualisieren(p) {
    if (!this.netz) return false; let neu = false; const G = this.grenzen, n = G.length, bloecke = this.bloecke ?? [this], P = this.plaetze, warten = [];
    for (const g of bloecke) for (let j = 0, i = 0; j < g.nz; j++) for (let k = 0; k < g.nx; k++, i++) {
      if (!g.ids[i]) continue;
      const x0 = g.x0 + k * KACHEL * g.schritt, z0 = g.z0 + j * KACHEL * g.schritt, w = KACHEL * g.schritt;
      const b = g.boxen[i], dx = Math.max(x0 - p.x, 0, p.x - x0 - w), dz = Math.max(z0 - p.z, 0, p.z - z0 - w), dy = Math.max(0, p.y - b.max.y, b.min.y - p.y);
      const d = Math.hypot(dx, dz), dd = Math.hypot(dx, dz, dy), alt = g.wahl[i], weit = t => t ? dd : d;
      let s = n; for (let t = 0; t < n; t++) if (weit(t) < G[t]) { s = t; break; }
      if (s > alt) for (let t = alt; t < s; t++) if (weit(t) < G[t] * HYSTERESE) { s = t; break; }
      if (P && s === 0 && !g.platz[i]) { warten.push([d, g, i]); s = 1; }
      if (P && s !== 0 && g.platz[i]) { g.platz[i].wer = null; g.platz[i] = null; }
      if (s !== g.wahl[i]) { g.wahl[i] = s; g.netz.setGeometryIdAt(g.instanzen[i], s === 0 && P ? g.platz[i].id : g.ids[i][s]); neu = true; }
    }
    // Nächste Kacheln zuerst
    warten.sort((a, c) => a[0] - c[0]);
    for (let z = 0, gebaut = 0; z < warten.length && gebaut < 2; z++) {
      const [, g, i] = warten[z], q = P.find(e => !e.wer); if (!q) break;
      const geo = g.kachelNetz(g.kacheln[i], g.stufen[0]); this.netz.setGeometryAt(q.id, geo); geo.dispose(); gebaut++;
      q.wer = [g, i]; g.platz[i] = q; g.wahl[i] = 0; this.netz.setGeometryIdAt(g.instanzen[i], q.id); neu = true;
    }
    if (!this.bloecke && this.fein?.aktualisieren(p)) neu = true;
    return neu;
  }
  // Höhe der gerade gezeichneten Fläche (für Prüfungen): Dreieck in der aktiven Stufe der Kachel suchen
  sichtbareHoehe(x, z) {
    if (this.fein && this.imFeinen(x, z)) return this.fein.sichtbareHoehe(x, z);
    const gx = Math.max(0, Math.min(this.b - 1, (x - this.x0) / this.schritt || 0)), gz = Math.max(0, Math.min(this.h - 1, (z - this.z0) / this.schritt || 0)), i = Math.min(this.nx - 1, Math.max(0, Math.floor(gx / KACHEL))), j = Math.min(this.nz - 1, Math.max(0, Math.floor(gz / KACHEL))), nr = j * this.nx + i;
    const k = this.kacheln[nr], t = k.dreieck(gx - i * KACHEL, gz - j * KACHEL, this.stufen[this.wahl[nr] ?? 0], new Int32Array(6)), [ax, ay, bx, by, cx, cy] = t, lx = gx - i * KACHEL, lz = gz - j * KACHEL;
    const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy), wa = ((by - cy) * (lx - cx) + (cx - bx) * (lz - cy)) / det, wb = ((cy - ay) * (lx - cx) + (ax - cx) * (lz - cy)) / det;
    return { hoehe: wa * k.hoehe(ax, ay) + wb * k.hoehe(bx, by) + (1 - wa - wb) * k.hoehe(cx, cy), stufe: this.wahl[nr] ?? 0 };
  }
  entsorgen() { this.netz?.dispose(); this.netz = null; this.plaetze = null; if (this.fein) this.fein.netz = null; }
}

export async function gelaendeLaden(puffer, wahl = {}) { const [grob, fein] = rasterLesenAlle(puffer); return new Gelaende(grob, { ...wahl, fein }); }
