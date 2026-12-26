// Einzelstücke der neuen Berlin-Karte, die weder im Luftbild noch in LoD2 als Körper vorkommen:
// Straßenbahn, Oberleitung, Brunnen, Bahnhofsschilder, Turmabschlüsse, Säulenhalle, Baukräne.
// Alle Lagen sind am 20-cm-Luftbild abgemessen, Maße in Metern, x = Ost, y = oben, z = Süd.
import {
  BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture, CapsuleGeometry, CircleGeometry, Color, ConeGeometry, CylinderGeometry, DoubleSide, ExtrudeGeometry, Float32BufferAttribute, FrontSide,
  Group, LatheGeometry, LineSegments, Matrix4, Mesh, MeshStandardMaterial, NoColorSpace, PlaneGeometry, Quaternion, RepeatWrapping, Euler, SRGBColorSpace, ShaderMaterial,
  Shape, SphereGeometry, TorusGeometry, Vector2, Vector3
} from 'three';
import { mergeGeometries, mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { statue } from './leben.js';

const lack = (c, n, o) => { const k = document.createElement('canvas'); k.width = c; k.height = n; o(k.getContext('2d', { willReadFrequently: true }), k); return k; };
const bild = (k, farbe = true, aniso = 8) => { const t = new CanvasTexture(k); t.colorSpace = farbe ? SRGBColorSpace : NoColorSpace; t.anisotropy = aniso; return t; };
const eck = (x, z, r, n = 12) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), z + r * Math.sin(i * 2 * Math.PI / n)]);
const dreh = (x, z, a, b, t) => [[-b, -t], [b, -t], [b, t], [-b, t]].map(([p, q]) => [x + p * Math.cos(a) + q * Math.sin(a), z - p * Math.sin(a) + q * Math.cos(a)]);

// Sammelt Teile mit Farbe je Ecke und macht daraus höchstens einen Zeichenaufruf je Oberflächenart
const ARTEN = { matt: [.86, 0], stein: [.78, 0], lack: [.42, 0], metall: [.42, .75], bronze: [.52, .45], glas: [.07, .2], wasser: [.05, 0], klar: [.04, 0] };
class Sammler {
  constructor(name, x = 0, y = 0, z = 0, w = 0) { this.name = name; this.je = {}; this.ort = new Matrix4().makeRotationY(w).setPosition(x, y, z); this.f = new Color(); this.m = new Matrix4(); }
  dazu(geo, farbe, art = 'matt', p = [0, 0, 0], r = [0, 0, 0], s = 1) {
    let g = geo.index ? geo.toNonIndexed() : geo.clone(); for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k);
    if (!g.attributes.uv) g.setAttribute('uv', new Float32BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    g.applyMatrix4(this.m.compose(new Vector3(...p), new Quaternion().setFromEuler(new Euler(...r, 'YXZ')), Array.isArray(s) ? new Vector3(...s) : new Vector3(s, s, s)));
    this.f.set(farbe); const n = g.attributes.position.count, c = new Float32Array(n * 3); for (let i = 0; i < n; i++) this.f.toArray(c, i * 3);
    g.setAttribute('color', new Float32BufferAttribute(c, 3)); (this.je[art] ??= []).push(g); return this;
  }
  dreher(p, farbe, art, ort, n = 24, kantig = false) { let g = new LatheGeometry(p.map(([y, r]) => new Vector2(Math.max(r, .001), y)), n); if (kantig) { g = g.toNonIndexed(); g.computeVertexNormals(); } return this.dazu(g, farbe, art, ort); }
  kasten(b, h, t, farbe, art, p, r) { return this.dazu(new BoxGeometry(b, h, t), farbe, art, p, r); }
  stab(a, b, r, farbe, art = 'metall', n = 6) {                                    // Rundstab zwischen zwei Punkten
    const A = new Vector3(...a), B = new Vector3(...b), d = B.clone().sub(A), l = d.length(), q = new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), d.divideScalar(l)), e = new Euler().setFromQuaternion(q, 'YXZ'), m = A.add(B).multiplyScalar(.5);
    return this.dazu(new CylinderGeometry(r, r, l, n, 1, true), farbe, art, m.toArray(), [e.x, e.y, e.z]);
  }
  fertig(gruppe) {
    for (const [art, liste] of Object.entries(this.je)) {
      const g = mergeGeometries(liste); g.applyMatrix4(this.ort); const m = new Mesh(g, material(art)); m.name = this.name; gruppe.add(m);
    }
    return gruppe;
  }
}
let vorrat = {};
const material = art => vorrat[art] ??= new MeshStandardMaterial({ vertexColors: true, roughness: ARTEN[art][0], metalness: ARTEN[art][1], side: art === 'matt' || art === 'stein' ? DoubleSide : FrontSide, ...(art === 'klar' && { transparent: true, opacity: .42, depthWrite: false }) });

// ---------------------------------------------------------------- Straßenbahn

// Niederflurzug wie in der alten Karte (fünf Wagenteile, 32,2 m), jetzt mit gewölbtem Dach, runder Front, Scheiben und Türen
const PROFIL = [[.30, 1.02], [.38, 1.15], [.75, 1.2], [1.1, 1.2], [2.5, 1.185], [2.74, 1.14], [2.95, 1.02], [3.08, .8], [3.15, .42], [3.17, 0]];
const halb = y => { for (let i = 1; i < PROFIL.length; i++) if (y <= PROFIL[i][0]) { const [a, b] = PROFIL[i - 1], [c, d] = PROFIL[i]; return b + (d - b) * (y - a) / (c - a); } return 0; };
export const SCHRITT = 6.525; const TEIL = 6.1, TH = 3.2, DRAN = [['M4', 'Falkenberg'], ['M4', 'Hackescher Markt']];

function zugBilder() {
  const W = 1024, H = 512, px = W / TEIL, py = H / TH, Y = y => H - y * py;       // vier Felder: Türteil, Fensterteil, Führerstand seitlich, Front
  const farbe = lack(W * 4, H, x => {
    for (let f = 0; f < 4; f++) {
      x.save(); x.translate(f * W, 0); x.beginPath(); x.rect(0, 0, W, H); x.clip();
      const v = x.createLinearGradient(0, 0, 0, H); v.addColorStop(0, '#f6c012'); v.addColorStop(.75, '#f2b80c'); v.addColorStop(1, '#d9a20a'); x.fillStyle = v; x.fillRect(0, 0, W, H);
      x.fillStyle = '#b9bbb9'; x.fillRect(0, 0, W, Y(2.86)); x.fillStyle = '#8f9291'; x.fillRect(0, Y(2.88), W, 4);
      x.fillStyle = '#34373a'; x.fillRect(0, Y(.46), W, H);
      x.restore();
    }
    const scheibe = (f, a, b, u, o, r = 12) => { const X = f * W; x.fillStyle = '#171b1e'; x.beginPath(); x.roundRect(X + a * px, Y(o), (b - a) * px, (o - u) * py, r); x.fill(); };
    const innen = (f, a, b, u, o, saat) => {                                       // Sitze, Haltestangen und helle Gegenfenster hinter Glas
      const X = f * W; x.save(); x.beginPath(); x.rect(X + a * px, Y(o), (b - a) * px, (o - u) * py); x.clip();
      const v = x.createLinearGradient(0, Y(o), 0, Y(u)); v.addColorStop(0, '#2b3337'); v.addColorStop(.55, '#3a4448'); v.addColorStop(1, '#1d2224'); x.fillStyle = v; x.fillRect(X + a * px, Y(o), (b - a) * px, (o - u) * py);
      x.fillStyle = '#56636a66'; x.fillRect(X + a * px, Y(o - .22), (b - a) * px, (o - u - .75) * py);
      for (let s = a + .2, i = saat; s < b; s += .82, i++) { x.fillStyle = i % 3 ? '#2d4a63' : '#5a4a3c'; x.beginPath(); x.roundRect(X + s * px, Y(u + .42), .42 * px, .5 * py, 8); x.fill(); }
      x.fillStyle = '#c99a1c'; for (let s = a + .62 + saat * .1; s < b; s += 1.64) x.fillRect(X + s * px, Y(o), 4, (o - u) * py); x.restore();
    };
    const fenster = (f, a, b, saat) => { scheibe(f, a, b, 1.06, 2.56); innen(f, a + .05, b - .05, 1.12, 2.5, saat); };
    const tuer = (f, m, b) => {
      const X = f * W; x.fillStyle = '#24282a'; x.fillRect(X + (m - b - .05) * px, Y(2.62), (2 * b + .1) * px, 2.22 * py);
      for (const s of [-1, 1]) { const a = s < 0 ? m - b : m + .02; innen(f, a + .06, a + b - .08, .62, 2.5, 1); x.fillStyle = '#f2b80c'; x.fillRect(X + (a + .02) * px, Y(.6), (b - .04) * px, .14 * py); }
      x.fillStyle = '#0e1011'; x.fillRect(X + m * px - 2, Y(2.6), 4, 2.18 * py); x.fillStyle = '#d8dad8'; x.fillRect(X + (m - b - .22) * px, Y(1.45), .09 * px, .16 * py);
    };
    const fuge = (f, a) => { x.fillStyle = '#00000055'; x.fillRect(f * W + a * px, Y(2.86), 2, 2.4 * py); };
    fenster(0, .12, 2.28, 0); tuer(0, 3.05, .66); fenster(0, 3.82, 5.98, 2); for (const a of [.06, 2.32, 3.78, 6.04]) fuge(0, a);
    fenster(1, .12, 1.98, 1); fenster(1, 2.12, 3.98, 0); fenster(1, 4.12, 5.98, 2); for (const a of [2.05, 4.05]) fuge(1, a);
    fenster(2, .12, 1.95, 1); tuer(2, 2.72, .66); fenster(2, 3.5, 4.35, 2); scheibe(2, 4.42, 5.75, 1.16, 2.56, 30); for (const a of [2.0, 3.45, 4.38]) fuge(2, a);
    x.fillStyle = '#ffb21a'; x.font = 'bold 30px Arial'; x.textBaseline = 'middle';
    // Front: Scheibe, Zielanzeige, Scheinwerfer, Stoßfänger. Breite 2,4 m auf 1024 Bildpunkte
    const fx = W / 2.4, X = 3 * W + W / 2; x.fillStyle = '#15191b'; x.beginPath(); x.roundRect(X - 1.06 * fx, Y(2.8), 2.12 * fx, 1.62 * py, [60, 60, 34, 34]); x.fill();
    const v = x.createLinearGradient(0, Y(2.5), 0, Y(1.25)); v.addColorStop(0, '#20272a'); v.addColorStop(.6, '#39444a'); v.addColorStop(1, '#1b2022'); x.fillStyle = v; x.beginPath(); x.roundRect(X - .98 * fx, Y(2.46), 1.96 * fx, 1.2 * py, 30); x.fill();
    x.fillStyle = '#5c6468'; x.fillRect(X - .5 * fx, Y(1.62), .34 * fx, .34 * py); x.fillStyle = '#0a0b0c'; x.fillRect(X - .86 * fx, Y(2.72), 1.72 * fx, .2 * py);
    x.save(); x.translate(X, Y(2.61)); x.scale(fx / py * .98, 1); x.fillStyle = '#ffa914'; x.textAlign = 'center'; x.font = 'bold 27px Arial'; x.fillText('M4  Falkenberg', 0, 1); x.restore();
    for (const s of [-1, 1]) { x.fillStyle = '#2a2d2f'; x.beginPath(); x.roundRect(X + s * .78 * fx - .24 * fx, Y(1.0), .48 * fx, .2 * py, 14); x.fill(); x.fillStyle = '#f5f7f4'; for (const q of [-.11, .07]) { x.beginPath(); x.ellipse(X + (s * .78 + q) * fx, Y(.9), .07 * fx, .065 * py, 0, 0, 7); x.fill(); } x.fillStyle = '#c4261a'; x.fillRect(X + (s * .78 + .14) * fx, Y(.95), .05 * fx, .1 * py); }
    x.fillStyle = '#26292b'; x.fillRect(X - 1.2 * fx, Y(.58), 2.4 * fx, .6 * py); x.fillStyle = '#0c0d0e'; for (const [a, b] of [[-.55, .25], [.2, .6]]) x.fillRect(X + a * fx, Y(1.4) - 3, (b - a) * fx, 5);
  });
  // G = Rauheit, B = Metall: Scheiben blank, Lack halbmatt, Dach und Schürze stumpf
  const rau = lack(W * 2, H / 2, (x, k) => {
    const q = farbe.getContext('2d').getImageData(0, 0, W * 4, H).data, z = x.createImageData(k.width, k.height);
    for (let j = 0; j < k.height; j++) for (let i = 0; i < k.width; i++) { const p = (j * 2 * W * 4 + i * 2) * 4, [r, g, b] = [q[p], q[p + 1], q[p + 2]], gelb = r - b > 60 && r > 150, dach = j < Y(2.86) / 2, glas = !gelb && !dach && j < Y(.5) / 2 && (r + g + b) < 330; z.data.set([255, glas ? 14 : gelb ? 92 : 170, glas ? 26 : 0, 255], (j * k.width + i) * 4); }
    x.putImageData(z, 0, 0);
  });
  return [bild(farbe), bild(rau, false, 4)];
}

// Ein Zug am Stück, Länge in z-Richtung, Mitte im Ursprung
function zugFormen() {
  const p = [], t = [], ix = [], ecke = (x, y, z, u, v) => (p.push(x, y, z), t.push(u, v), p.length / 3 - 1), glatt = t0 => t0 * t0 * (3 - 2 * t0);
  const schmal = s => 1 - .13 * glatt(Math.min(1, Math.max(0, (s - 4.4) / 1.7))), neigung = y => y < 1.1 ? .16 * (1.1 - y) ** 2 : .30 * (y - 1.1) + .13 * (y - 1.1) ** 2;
  const bug = (x, y) => TEIL - neigung(y) - .46 * (x / 1.045) ** 2;
  const Yt = []; for (let i = 0; i < PROFIL.length - 1; i++) { const n = i === 3 ? 4 : 1; for (let k = 0; k < n; k++) Yt.push(PROFIL[i][0] + (PROFIL[i + 1][0] - PROFIL[i][0]) * k / n); } Yt.push(3.17);
  for (let w = 0; w < 5; w++) {
    const kopf = w === 0 || w === 4, vz = w === 0 ? -1 : 1, feld = kopf ? 2 : w === 2 ? 1 : 0, mitte = (w - 2) * SCHRITT;
    const lage = s => kopf ? mitte + vz * (s - TEIL / 2) : mitte + s - TEIL / 2, st = kopf ? [0, 2.2, 4.4, 4.75, 5.1, 5.4, 5.65, 5.85, 1] : [0, TEIL];
    for (const seite of [-1, 1]) {
      const reihe = st.map((s, i) => Yt.map(y => {
        const h = halb(y), ende = kopf && i === st.length - 1, x = kopf ? h * schmal(ende ? TEIL : s) : h, ss = !kopf ? s : ende ? bug(x, y) : Math.min(s, bug(x, y));
        return ecke(seite * x, y, lage(ss), (feld + Math.min(.998, Math.max(.002, ss / TEIL))) / 4, y / TH);
      }));
      const um = seite * (kopf ? vz : 1) > 0; for (let i = 1; i < reihe.length; i++) for (let j = 1; j < Yt.length; j++) { const [a, b, c, d] = [reihe[i - 1][j - 1], reihe[i][j - 1], reihe[i][j], reihe[i - 1][j]]; um ? ix.push(a, c, b, a, d, c) : ix.push(a, b, c, a, c, d); }
    }
    if (kopf) {                                                                    // gewölbte Front
      const n = 12, gitter = Yt.map(y => Array.from({ length: n + 1 }, (_, i) => { const x = (i / n * 2 - 1) * halb(y) * schmal(TEIL); return ecke(x, y, lage(bug(x, y)), (3 + .5 + vz * x / 2.4) / 4, y / TH); }));
      for (let j = 1; j < gitter.length; j++) for (let i = 1; i <= n; i++) { const [a, b, c, d] = [gitter[j - 1][i - 1], gitter[j - 1][i], gitter[j][i], gitter[j][i - 1]]; vz > 0 ? ix.push(a, b, c, a, c, d) : ix.push(a, c, b, a, d, c); }
    }
  }
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('uv', new Float32BufferAttribute(t, 2)); g.setIndex(ix); g.computeVertexNormals();
  const s = new Sammler('strassenbahn');
  for (let w = 0; w < 5; w++) {
    const z = (w - 2) * SCHRITT, kopf = w === 0 ? 1 : w === 4 ? -1 : 0;
    s.kasten(1.9, .34, TEIL - .5 - Math.abs(kopf) * 1.1, 0x1c1e20, 'matt', [0, .3, z + kopf * .5]);
    if (w % 2 === 0) for (const a of [-.95, .95]) for (const b of [-.72, .72]) s.dazu(new CylinderGeometry(.31, .31, .13, 18), 0x4b4e50, 'metall', [b, .31, z + a + kopf * .3], [0, 0, Math.PI / 2]);
    s.kasten(1.62, .3, 3.5 - Math.abs(kopf) * .7, 0xb4b6b3, 'lack', [0, 3.27, z + kopf * .75]); s.kasten(1.36, .05, 3.2 - Math.abs(kopf) * .7, 0x8b8e8c, 'matt', [0, 3.44, z + kopf * .75]);
    for (const b of [-.5, .5]) s.kasten(.5, .06, .5, 0x5d605f, 'matt', [b, 3.47, z + kopf * .75]);
    if (w < 4) for (let k = 0; k < 4; k++) s.kasten(k % 2 ? 2.2 : 2.04, k % 2 ? 2.5 : 2.4, .115, k % 2 ? 0x2a2c2e : 0x1a1c1d, 'matt', [0, 1.72, z + TEIL / 2 + .05 + k * .108]);
  }
  for (const a of [-.5, .5]) { s.stab([a, 3.4, -.9], [a * .7, 4.25, .55], .035, 0x55595b); s.stab([a * .7, 4.25, .55], [a * .8, 5.42, -.55], .026, 0x55595b); }
  s.kasten(1.6, .05, .1, 0x3c3f41, 'metall', [0, 5.46, -.5]); s.kasten(1.6, .05, .1, 0x3c3f41, 'metall', [0, 5.46, -.72]);
  const rest = new Group(); s.fertig(rest); return [g, rest];
}

// Teile für die fahrenden Züge in leben.js: gestreckt entlang z, Mitte im Ursprung
export function strassenbahnTeile() { const [huelle, rest] = zugFormen(), [map, rau] = zugBilder(); return [[huelle, new MeshStandardMaterial({ map, roughnessMap: rau, metalnessMap: rau, roughness: 1, metalness: 1 })], ...rest.children.map(q => [q.geometry, q.material.clone()])]; }

// ---------------------------------------------------------------- Gleise

const BETT = 3.44, FELD = 2.4, HALB = .7525;
// Schotter, vier Betonschwellen und gemalte Schienen: so stimmt das Bild auch aus der Ferne, wo echte Schienenkörper nur flimmern würden
function schotterBild() {
  let saat = 11; const z = () => (saat = saat * 16807 % 2147483647) / 2147483647, u = 512 / BETT, v = 512 / FELD;
  const b = bild(lack(512, 512, x => {
    x.fillStyle = '#594d44'; x.fillRect(0, 0, 512, 512);
    const steine = (n, lage, hell) => { for (let i = 0; i < n; i++) { const [a, b] = lage(), h = hell + z() * 74 - 30, r = 2.6 + z() * 2.6, w = z() * 3; for (const d of b < 12 ? [0, 512] : b > 500 ? [0, -512] : [0]) { x.fillStyle = '#231d1966'; x.beginPath(); x.ellipse(a + 1, b + d + 1.4, r * 1.35, r, w, 0, 7); x.fill(); x.fillStyle = `rgb(${h + 13 | 0},${h | 0},${h - 12 | 0})`; x.beginPath(); x.ellipse(a, b + d, r * 1.3, r * .9, w, 0, 7); x.fill(); } } };
    steine(5200, () => [z() * 512, z() * 512], 118);
    for (const s of [-1, 1]) { const g = x.createLinearGradient(256 + (s * HALB - .42) * u, 0, 256 + (s * HALB + .42) * u, 0); g.addColorStop(0, '#6a3f2600'); g.addColorStop(.5, '#6a3f2688'); g.addColorStop(1, '#6a3f2600'); x.fillStyle = g; x.fillRect(0, 0, 512, 512); }
    for (let i = 0; i < 4; i++) {
      const m = (i + .5) * 128, b = .13 * v, l = 1.25 * u; x.fillStyle = '#2a232066'; x.fillRect(256 - l - 2, m - b - 3, 2 * l + 5, 2 * b + 8); x.fillStyle = ['#a0978a', '#968d80', '#a69d90', '#9a9185'][i]; x.beginPath(); x.roundRect(256 - l, m - b, 2 * l, 2 * b, 4); x.fill();
      for (let k = 0; k < 90; k++) { x.fillStyle = z() < .5 ? '#5b4a3c22' : '#d8d0c222'; x.fillRect(256 - l + z() * 2 * l, m - b + z() * 2 * b, 3 + z() * 22, 1 + z() * 3); }
      x.fillStyle = '#3a2c2444'; x.fillRect(256 - HALB * u - 26, m - b, 52, 2 * b); x.fillRect(256 + HALB * u - 26, m - b, 52, 2 * b);
    }
    steine(260, () => [z() * 512, (Math.floor(z() * 4) + .5) * 128 + (z() < .5 ? -1 : 1) * .125 * v], 112);
    for (const s of [-1, 1]) { const m = 256 + s * HALB * u; x.fillStyle = '#2b211b88'; x.fillRect(m - 13, 0, 26, 512); x.fillStyle = '#533828'; x.fillRect(m - 10, 0, 20, 512); for (let i = 0; i < 4; i++) { x.fillStyle = '#2e2723'; x.fillRect(m - 17, (i + .5) * 128 - 12, 34, 24); } x.fillStyle = '#6d4c38'; x.fillRect(m - 7, 0, 14, 512); x.fillStyle = '#b4b1ab'; x.fillRect(m - 4.5, 0, 9, 512); }
  }));
  b.wrapS = b.wrapT = RepeatWrapping; return b;
}
// Band mit flacher Böschung entlang der Ketten [[x, z], ...]; jede Kette liegt ein paar Millimeter höher, damit Weichen nicht flimmern
export function schotterbett(ketten, y) {
  const p = [], t = [], ix = [], Q = [[-BETT / 2, 0], [-1.32, .2], [1.32, .2], [BETT / 2, 0]];
  ketten.forEach((K, nr) => {
    let s = 0; K.forEach(([x, z], i) => {
      const a = K[Math.max(0, i - 1)], b = K[Math.min(K.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / l, nz = (b[0] - a[0]) / l;
      if (i) s += Math.hypot(x - K[i - 1][0], z - K[i - 1][1]);
      for (const [q, h] of Q) { p.push(x + nx * q, y + h + nr % 6 * .012, z + nz * q); t.push(q / BETT + .5, s / FELD); }
      if (i) for (let j = 0, o = p.length / 3 - 8; j < 3; j++) ix.push(o + j, o + j + 1, o + j + 5, o + j, o + j + 5, o + j + 4);
    });
  });
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('uv', new Float32BufferAttribute(t, 2)); g.setIndex(ix); g.computeVertexNormals();
  const m = new Mesh(g, new MeshStandardMaterial({ map: schotterBild(), roughness: .95 })); m.name = 'schotterbett'; return m;
}
// Ein Gleisjoch von 6 m als Form für viele Wiederholungen. Vignolschiene auf Schwellen (y = Schwellenoberkante) oder Rillenschiene bündig im Pflaster
export function gleisjoch(y, rille) {
  const p = [], f = [], c = new Color(), L = 3.03;
  const blech = (a, ya, b, yb, farbe) => { p.push(a, ya, L, b, yb, L, b, yb, -L, a, ya, L, b, yb, -L, a, ya, -L); c.set(farbe); for (let i = 0; i < 6; i++) f.push(c.r, c.g, c.b); };
  for (const m of [-HALB, HALB]) {
    if (rille) { const s = Math.sign(m); for (const [a, b, farbe] of [[-.034, .034, 0xaaa9a6], [-.072, -.034, 0x1b1a19], [-.095, -.072, 0x7d7a76], [.034, .05, 0x3a3835]]) { const [u, v] = [m + a * s, m + b * s]; blech(Math.min(u, v), y, Math.max(u, v), y, farbe); } continue; }
    const Q = [[-.07, 0], [-.014, .035], [-.036, .115], [-.034, .15], [.034, .15], [.036, .115], [.014, .035], [.07, 0]], F = [0x5d402f, 0x4a3225, 0x6b4d3a, 0xcfcdc8, 0x6b4d3a, 0x4a3225, 0x5d402f];
    for (let i = 1; i < Q.length; i++) blech(m + Q[i - 1][0], y + Q[i - 1][1], m + Q[i][0], y + Q[i][1], F[i - 1]);
  }
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('color', new Float32BufferAttribute(f, 3)); g.computeVertexNormals();
  return [g, new MeshStandardMaterial({ vertexColors: true, roughness: .42, metalness: .35 })];
}

// ---------------------------------------------------------------- S-Bahn

// Züge nach Art der Baureihe 481 in Weinrot und Ocker. Jeder Wagen folgt dem Gleisbogen; Höhen über Schienenoberkante, Längen in Metern
export const WTAKT = 18.46, SCHIENE = 8.45; const WAGEN = 18.1, WH = 3.7;
const WPROFIL = [[.9, 1.44], [1.0, 1.5], [1.58, 1.5], [2.62, 1.47], [2.95, 1.36], [3.2, 1.15], [3.42, .78], [3.54, .38], [3.57, 0]];
function sbahnBilder() {
  const px = 2048 / WAGEN, py = 512 / WH, Y = y => 512 - y * py, fx = 512 / 3.1, glas = [], rot = '#7b1d28', ocker = '#d3a348';
  const farbe = lack(2048, 1024, x => {
    const grund = (a, b, y0) => { x.fillStyle = '#2a2b2c'; x.fillRect(a, y0, b, 512); x.fillStyle = rot; x.fillRect(a, y0 + Y(1.5), b, .56 * py); x.fillStyle = ocker; x.fillRect(a, y0 + Y(2.86), b, 1.36 * py); x.fillStyle = '#1d1516'; x.fillRect(a, y0 + Y(1.5) - 2, b, 4); x.fillStyle = '#a9aba9'; x.fillRect(a, y0, b, Y(2.86)); x.fillStyle = '#85888766'; x.fillRect(a, y0 + Y(2.9), b, 5); };
    grund(0, 2048, 0);
    const scheibe = (a, b, u, o, y0 = 0, f = px, m = 0) => { const X = m + a * f, B = (b - a) * f, T = y0 + Y(o), H = (o - u) * py; x.fillStyle = '#0d0f11'; x.beginPath(); x.roundRect(X - 4, T - 4, B + 8, H + 8, 12); x.fill(); const v = x.createLinearGradient(0, T, 0, T + H); v.addColorStop(0, '#1f282d'); v.addColorStop(.55, '#37434a'); v.addColorStop(1, '#171c1f'); x.fillStyle = v; x.beginPath(); x.roundRect(X, T, B, H, 9); x.fill(); glas.push([X, T, B, H]); };
    const tuer = m => { x.fillStyle = '#141213'; x.fillRect((m - .72) * px, Y(2.78), 1.44 * px, 1.86 * py); for (const s of [-1, 1]) { const a = s < 0 ? m - .68 : m + .02; x.fillStyle = rot; x.fillRect(a * px, Y(1.5), .66 * px, .55 * py); x.fillStyle = ocker; x.fillRect(a * px, Y(2.74), .66 * px, 1.24 * py); scheibe(a + .12, a + .54, 1.36, 2.6); } x.fillStyle = '#d9d3c4'; x.fillRect((m + .86) * px, Y(1.86), .08 * px, .14 * py); };
    for (const m of [3.25, 9.05, 14.85]) tuer(m);
    for (const [a, b] of [[.55, 1.95], [4.5, 5.9], [6.2, 7.6], [10.5, 11.9], [12.2, 13.6], [16.15, 17.55]]) { scheibe(a, b, 1.62, 2.56); x.fillStyle = '#0d0f11'; x.fillRect(a * px, Y(2.24), (b - a) * px, 3); x.fillStyle = '#4c5a63aa'; for (let i = 0; i < 2; i++) { x.beginPath(); x.roundRect((a + .16 + i * .68) * px, Y(1.98), .42 * px, .34 * py, 6); x.fill(); } }
    x.fillStyle = '#00000040'; for (const a of [.12, 2.35, 4.15, 8.1, 9.98, 13.95, 15.75, 17.98]) x.fillRect(a * px, Y(2.86), 2, 1.92 * py);
    for (let i = 0; i < 60; i++) { x.fillStyle = '#3a2a2012'; x.fillRect(Math.random() * 2048, Y(1.5) + Math.random() * 40, 2 + Math.random() * 60, 40); }
    // Front: schwarze Maske mit Frontscheibe, Zielanzeige, Lampen und S-Bahn-Zeichen
    grund(0, 512, 512); x.fillStyle = '#121315'; x.beginPath(); x.roundRect(24, 512 + Y(3.12), 464, 1.72 * py, 46); x.fill(); scheibe(.22, 2.88, 1.62, 2.72, 512, fx);
    x.fillStyle = '#060708'; x.fillRect(120, 512 + Y(3.06), 272, .24 * py); x.fillStyle = '#ffb01e'; x.font = 'bold 27px Arial'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('S5  Strausberg', 256, 512 + Y(2.935));
    for (const s of [-1, 1]) { x.fillStyle = '#f6f4e8'; x.beginPath(); x.ellipse(256 + s * 178, 512 + Y(1.24), 22, 15, 0, 0, 7); x.fill(); x.fillStyle = '#b31a1a'; x.beginPath(); x.ellipse(256 + s * 128, 512 + Y(1.24), 14, 12, 0, 0, 7); x.fill(); }
    x.fillStyle = '#1d8a47'; x.beginPath(); x.arc(256, 512 + Y(1.26), 26, 0, 7); x.fill(); x.fillStyle = '#f4f5f2'; x.font = 'bold 40px Arial'; x.fillText('S', 256, 512 + Y(1.25));
  });
  const rau = lack(1024, 512, x => { x.fillStyle = 'rgb(255,104,0)'; x.fillRect(0, 0, 1024, 512); x.fillStyle = 'rgb(255,18,20)'; for (const [a, b, c, d] of glas) x.fillRect(a / 2, b / 2, c / 2, d / 2); });
  return [bild(farbe), bild(rau, false, 4)];
}
function wagenForm(kopf) {                                                          // Länge in z, Führerstand am Ende +z
  const p = [], t = [], ix = [], L = WAGEN / 2, ecke = (...q) => (p.push(q[0], q[1], q[2]), t.push(q[3], q[4]), p.length / 3 - 1), schraeg = y => kopf ? L - .1 - Math.max(0, y - 1.3) * .24 : L;
  for (const s of [-1, 1]) {
    const R = WPROFIL.map(([y, h]) => [ecke(s * h, y, -L, 0, .5 + .5 * y / WH), ecke(s * h, y, schraeg(y), (schraeg(y) + L) / WAGEN, .5 + .5 * y / WH)]);
    for (let j = 1; j < R.length; j++) { const [a, b, c, d] = [R[j - 1][0], R[j - 1][1], R[j][1], R[j][0]]; s > 0 ? ix.push(a, c, b, a, d, c) : ix.push(a, b, c, a, c, d); }
  }
  for (const e of [-1, 1]) {                                                        // Stirnwände: vorn das Frontbild, hinten schlichtes Grau
    const vorn = e > 0 && kopf, R = WPROFIL.map(([y, h]) => [-1, 1].map(s => ecke(s * h, y, e > 0 ? schraeg(y) : -L, vorn ? (s * h / 3.1 + .5) * .25 : .6, vorn ? .5 * y / WH : .03)));
    for (let j = 1; j < R.length; j++) { const [a, b, c, d] = [R[j - 1][0], R[j - 1][1], R[j][1], R[j][0]]; e > 0 ? ix.push(a, b, c, a, c, d) : ix.push(a, c, b, a, d, c); }
  }
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('uv', new Float32BufferAttribute(t, 2)); g.setIndex(ix); g.computeVertexNormals(); return g;
}
export function sbahnTeile(n) {
  const [map, rau] = sbahnBilder(), formen = [wagenForm(false), wagenForm(true)], teile = [], s = new Sammler('sbahn');
  for (let i = 0; i < n; i++) {
    const z = (i - (n - 1) / 2) * WTAKT, ende = i === 0 || i === n - 1; teile.push(formen[+ende].clone().applyMatrix4(new Matrix4().makeRotationY(i === 0 ? Math.PI : 0).setPosition(0, 0, z)));
    for (const u of [-6.05, 6.05]) { s.kasten(2.5, .5, 2.9, 0x232425, 'matt', [0, .52, z + u]); for (const v of [-1.1, 1.1]) for (const h of [-.7525, .7525]) s.dazu(new CylinderGeometry(.42, .42, .13, 10), 0x57504a, 'metall', [h, .42, z + u + v], [0, 0, Math.PI / 2]); }
    s.kasten(2.5, .5, 5.4, 0x38393a, 'matt', [0, .64, z]); if (i < n - 1) s.kasten(1.1, .5, .26, 0x141516, 'matt', [0, 1.25, z + WAGEN / 2 + .05]); for (const u of [-4.6, 4.6]) s.kasten(1.5, .16, 2.4, 0x9b9d9b, 'matt', [0, 3.58, z + u]);
  }
  const g = new Group(); s.fertig(g); return [[mergeGeometries(teile), new MeshStandardMaterial({ map, roughnessMap: rau, metalnessMap: rau, roughness: 1, metalness: 1 })], ...g.children.map(q => [q.geometry, q.material.clone()])];
}

// ---------------------------------------------------------------- Drähte und Gitterwerk

// Dünnes Gestänge als Linien: Ist ein Draht schmaler als ein Bildpunkt, wird er durchsichtiger statt zu flimmern.
export function linien(gruppe, strecken, einheitlich, bildton, name = 'draht') {
  const p = [], d = [], f = [], c = new Color(); for (const [a, b, dicke, farbe] of strecken) { p.push(...a, ...b); d.push(dicke, dicke); c.set(farbe).toArray(f, f.length); c.toArray(f, f.length); }
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('dicke', new Float32BufferAttribute(d, 1)); g.setAttribute('color', new Float32BufferAttribute(f, 3));
  const m = new LineSegments(g, new ShaderMaterial({
    transparent: true, depthWrite: false, toneMapped: false, uniforms: { ...einheitlich, uBildhoehe: { value: 1000 } },
    vertexShader: 'attribute float dicke; attribute vec3 color; uniform float uBildhoehe; varying vec3 vF, vWelt; varying float vDeck; void main(){ vF=color; vec4 w=modelMatrix*vec4(position,1.); vWelt=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; vDeck=clamp(dicke*projectionMatrix[1][1]*uBildhoehe*.5/max(gl_Position.w,.1),0.,1.); }',
    fragmentShader: `varying vec3 vF, vWelt; varying float vDeck; ${bildton}\nvoid main(){ vec3 c=mix(look(sRgb(vF)),look(horizontFarbe(vWelt-cameraPosition)),dunst(cameraPosition,vWelt)); gl_FragColor=vec4(c,vDeck); }`
  }));
  m.onBeforeRender = r => { m.material.uniforms.uBildhoehe.value = r.domElement.height; }; m.name = name; m.renderOrder = 60; m.frustumCulled = true; gruppe.add(m); return m;
}

// Fahrdraht über beiden Gleisen und Mittelmasten. gleise: Punktfolgen aus den alten Kartendaten
export function oberleitung(gruppe, welt, gleise, striche) {
  const s = new Sammler('mast'), grau = 0x2b2e30, hoch = 5.75, maste = [];
  for (const g of gleise) for (let i = 1; i < g.length; i++) {
    const [a, b] = [g[i - 1], g[i]], l = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(l / 16));
    for (let k = 0; k < n; k++) { const q = t => [a[0] + (b[0] - a[0]) * t, 0, a[1] + (b[1] - a[1]) * t], A = q(k / n), B = q((k + 1) / n); A[1] = B[1] = hoch; striche.push([A, B, .022, grau]); const C = [...A], D = [...B]; C[1] = D[1] = hoch + .75; const M = [(A[0] + B[0]) / 2, hoch + .34, (A[2] + B[2]) / 2]; striche.push([C, M, .016, grau], [M, D, .016, grau], [M, [M[0], hoch, M[2]], .01, grau]); }
  }
  for (const [x, z, w, arm] of [[117.1, 52.7, .683, 2.4], [92.6, 72.6, .683, 2.4], [141.8, 31.4, .72, 2.4], [67.2, 93.8, .68, 2.6]]) {
    s.dreher([[0, .16], [.5, .15], [.55, .11], [7.6, .075], [7.7, 0]], 0x4a5152, 'lack', [x, 0, z], 10); maste.push([x, z]);
    const r = [Math.sin(w), Math.cos(w)]; for (const v of [-1, 1]) { striche.push([[x, 6.6, z], [x + r[0] * arm * v, 6.5, z + r[1] * arm * v], .05, grau], [[x, 7.4, z], [x + r[0] * arm * v, 6.5, z + r[1] * arm * v], .02, grau]); }
    welt.add(eck(x, z, .2, 6), 0, 7.7, 'Mast');
  }
  s.fertig(gruppe);
}

// Turmdrehkran aus Gitterstäben: Mast, Ausleger, Gegenausleger mit Ballast, Seil
export function kran(gruppe, welt, striche, x, z, h, w, ausleger, farbe = 0xd8a514) {
  const s = new Sammler('kran', x, 0, z, w), O = new Matrix4().makeRotationY(w).setPosition(x, 0, z), v = new Vector3(), P = (a, b, c) => v.set(a, b, c).applyMatrix4(O).toArray(), L = (a, b, d = .07) => striche.push([P(...a), P(...b), d, farbe]);
  const q = .95, E = [[-q, -q], [q, -q], [q, q], [-q, q]], gurt = (a, b, d) => s.stab(a, b, d, farbe, 'lack', 5);
  for (const [a, b] of E) gurt([a, 0, b], [a, h, b], .085);
  for (let y = 0; y < h - 1; y += 1.9) for (let i = 0; i < 4; i++) { const [a, b] = E[i], [c, d] = E[(i + 1) % 4], um = Math.round(y / 1.9) % 2; L([a, y, b], [c, y, d]); um ? L([a, y, b], [c, y + 1.9, d]) : L([c, y, d], [a, y + 1.9, b]); }
  s.kasten(2.6, 1.1, 2.6, 0x8f9190, 'lack', [0, h + .5, 0]); s.kasten(1.5, 2.1, 1.7, 0xe9e9e4, 'lack', [1.5, h + 1.6, -1.3]); s.kasten(1.3, 1.0, .08, 0x1b2226, 'glas', [1.5, h + 1.9, -2.18]);
  const y0 = h + 1.6, hohe = 1.5; for (const [a, b] of [[-.75, 0], [.75, 0], [0, hohe]]) gurt([a, y0 + b, -ausleger], [a, y0 + b, 15], .07);
  for (let t = -ausleger; t < 15; t += 1.8) { const u = Math.min(15, t + 1.8), m = (t + u) / 2; for (const a of [-.75, .75]) { L([a, y0, t], [0, y0 + hohe, m]); L([0, y0 + hohe, m], [a, y0, u]); } L([-.75, y0, t], [.75, y0, t]); }
  for (const a of [-.5, .5]) gurt([a, y0, 0], [0, y0 + 7.5, 0], .07); L([0, y0 + 7.5, 0], [0, y0 + hohe, -ausleger * .68], .05); L([0, y0 + 7.5, 0], [0, y0 + hohe, 14], .05);
  s.kasten(1.5, 2.6, 2.4, 0x9a9890, 'stein', [0, y0 - .9, 13.4]); s.kasten(1.2, .4, 1.4, 0x55585a, 'lack', [0, y0 - .25, -ausleger * .55]);
  for (const a of [-.3, .3]) L([a, y0 - .4, -ausleger * .55], [0, h * .42, -ausleger * .55], .025); s.kasten(.5, .9, .5, 0xc23a22, 'lack', [0, h * .42 - .4, -ausleger * .55]); s.kasten(5, 1.0, 5, 0x9c998f, 'stein', [0, .5, 0]);
  s.fertig(gruppe); welt.add(dreh(x, z, w, 1.1, 1.1), 0, h + 3, 'Baukran'); welt.add([[-.9, -ausleger], [.9, -ausleger], [.9, 15], [-.9, 15]].map(([a, b]) => { P(a, 0, b); return [v.x, v.z]; }), y0 - .6, y0 + hohe + .3, 'Baukran');
}

// ---------------------------------------------------------------- Brunnen

// Bronzefigur, h = Höhe eines Stehenden. Sitzende haben die Sitzfläche bei y
function figur(s, x, y, z, h, w, farbe, sitzt = false, pose = {}) {
  const g = mergeVertices(statue({ sitzt, ...pose }), 1e-3); g.computeVertexNormals(); s.dazu(g, farbe, 'bronze', [x, y, z], [0, w, 0], h);
}

// striche: Wasserstrahlen als feine Linien, gezeichnet von linien()
const strahl = (striche, a, b, hoch, dicke = .035) => { const n = 9, P = t => [0, 1, 2].map(k => a[k] + (b[k] - a[k]) * t + (k === 1 ? 4 * hoch * t * (1 - t) : 0)); for (let i = 0; i < n; i++) striche.push([P(i / n), P((i + 1) / n), dicke * (1 + i * .12), 0xdfe9ea]); };
export function neptunbrunnen(gruppe, welt, striche) {
  const X = -350, Z = 267.3, s = new Sammler('neptunbrunnen', X, 0, Z), granit = 0x7d6259, hell = 0xa59c90, gruen = 0x4c6a5d;
  const umriss = (R, a) => Array.from({ length: 96 }, (_, i) => { const w = i * Math.PI / 48, d = [Math.cos(w), Math.sin(w)]; let r = 0; for (const [x, z] of [[a, a], [-a, a], [-a, -a], [a, -a]]) { const b = x * d[0] + z * d[1], q = R * R - (x * x + z * z) + b * b; if (q > 0) r = Math.max(r, b + Math.sqrt(q)); } return [d[0] * r, d[1] * r]; });
  const band = (A, ya, B, yb, farbe, art) => { const p = []; for (let i = 0; i < 96; i++) { const [a, b, c, d] = [A[i], A[(i + 1) % 96], B[(i + 1) % 96], B[i]]; p.push(a[0], ya, a[1], c[0], yb, c[1], b[0], ya, b[1], a[0], ya, a[1], d[0], yb, d[1], c[0], yb, c[1]); } const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.computeVertexNormals(); s.dazu(g, farbe, art); };
  for (const [r, y] of [[10.6, .14], [10.0, .28], [9.4, .42]]) s.dreher([[y - .14, r], [y, r - .03], [y, r - 1.2]], hell, 'stein', [0, 0, 0], 48, true);
  const a = umriss(4.75, 3.2), b = umriss(4.2, 3.2), w = umriss(4.21, 3.2), fuss = umriss(4.6, 3.2);
  band(fuss, .4, a, .62, granit, 'lack'); band(a, .62, a, 1.0, granit, 'lack'); band(a, 1.0, umriss(4.66, 3.2), 1.08, granit, 'lack'); band(umriss(4.66, 3.2), 1.08, b, 1.08, granit, 'lack'); band(b, 1.08, b, .6, granit, 'lack');
  const mitte = Array.from({ length: 96 }, () => [0, 0]); band(w, .88, mitte, .88, 0x4a4632, 'klar');
  // Felsen, Muschel und Neptun
  let z = 5; const zufall = () => (z = z * 16807 % 2147483647) / 2147483647;
  for (let i = 0; i < 26; i++) { const w0 = i * 2.4, r = 2.3 * (1 - i / 34), h = .5 + i * .1; s.dazu(new SphereGeometry(.62 + zufall() * .35, 7, 5), [0x51655a, 0x5d6f62, 0x46584f][i % 3], 'bronze', [Math.cos(w0) * r, h, Math.sin(w0) * r], [zufall() * 3, zufall() * 3, 0], [1, .8, 1]); }
  for (let i = 0; i < 9; i++) { const w0 = -1.1 + i * .275 + Math.PI * .25; s.dazu(new SphereGeometry(.5, 6, 5), gruen, 'bronze', [Math.cos(w0) * 1.5, 3.5, Math.sin(w0) * 1.5], [0, -w0, -.5], [1.5, .22, .5]); }
  s.dreher([[2.6, 1.5], [3.1, 1.25], [3.6, 1.6], [3.7, 1.2], [3.5, 0]], gruen, 'bronze', [0, 0, 0], 16); figur(s, 0, 3.75, 0, 3.6, Math.PI * .75, gruen, true, { links: 1.9, rechts: .5 }); s.stab([.2, 3.9, -1.3], [.75, 8.3, -1.75], .05, gruen, 'bronze'); for (const d of [-.24, 0, .24]) s.stab([.75 + d * .7, 8.2, -1.75 + d * .7], [.8 + d * .75, 8.95, -1.8 + d * .75], .035, gruen, 'bronze'); s.stab([.58, 8.2, -1.92], [.92, 8.2, -1.58], .04, gruen, 'bronze');
  for (const [x, zz] of [[-3.4, -4.4], [4.4, -3.3], [-4, 3.7], [3.7, 4.6]]) { s.dazu(new SphereGeometry(.7, 9, 7), gruen, 'bronze', [x, 1.0, zz], [0, 0, 0], [1.2, .6, .9]); figur(s, x, 1.3, zz, 1.5, Math.atan2(-x, -zz), gruen, true, { links: 1.2, rechts: 1.2 }); }
  for (const [x, zz, w0] of [[.3, -7.5, Math.PI], [-7.4, -1.2, -Math.PI / 2], [7.3, .7, Math.PI / 2], [-1, 7.2, 0]]) { s.dazu(new SphereGeometry(.8, 9, 7), 0x57604f, 'bronze', [x, 1.0, zz], [0, 0, 0], [1.1, .62, 1.1]); figur(s, x, 1.4, zz, 2.35, w0, gruen, true, { links: .9, rechts: -.3, kleid: true }); }
  for (const [x, zz] of [[-3.4, -4.4], [4.4, -3.3], [-4, 3.7], [3.7, 4.6]]) strahl(striche, [X + x * .86, 2.1, Z + zz * .86], [X + x * .42, 1.5, Z + zz * .42], 1.3);
  for (let i = 0; i < 6; i++) { const w0 = i * 1.047 + .4; strahl(striche, [X + Math.cos(w0) * 1.5, 3.5, Z + Math.sin(w0) * 1.5], [X + Math.cos(w0) * 3.4, .9, Z + Math.sin(w0) * 3.4], .5); }
  s.fertig(gruppe); welt.add(eck(X, Z, 7.6, 16), 0, 1.1, 'Neptunbrunnen'); welt.add(eck(X, Z, 2.6, 10), 1, 3.6, 'Neptunbrunnen'); welt.add(eck(X, Z, 1.2, 8), 3.5, 7, 'Neptunbrunnen');
}

// Brunnen der Völkerfreundschaft: Beckenrand, klares Wasser über dem Mosaik aus dem Luftbild, Innenschale und siebzehn gestaffelte Schalen
// mit gebogenen Blättern aus getriebenem Kupfer und Email. Durchmesser und Farben am 20-cm-Luftbild abgenommen
export function voelkerbrunnen(gruppe, welt, striche) {
  const X = 52.3, Z = -3, s = new Sammler('brunnen', X, 0, Z), beton = 0xb3ada2;
  s.dreher([[0, 11.6], [.44, 11.6], [.5, 11.52], [.5, 10.55], [.46, 10.48], [.02, 10.44]], beton, 'stein', [0, 0, 0], 72);
  s.dreher([[.3, 10.47], [.3, 6.2]], 0x9cc4bd, 'klar', [0, 0, 0], 64); s.dreher([[.0, 6.0], [.72, 6.25], [.92, 6.3], [.97, 6.1], [.92, 5.92], [.66, 5.7], [.5, .2]], 0x9aa886, 'lack', [0, 0, 0], 56); s.dreher([[.80, 5.85], [.80, .3]], 0xa9b98c, 'klar', [0, 0, 0], 48);
  const farben = [0x8d9458, 0xa7a866, 0x728257, 0xa0854f, 0x97a06a], kupfer = 0x6f6248;
  // Ein Blatt: spitz zulaufend, der Länge nach gekehlt und nach außen gebogen
  const blatt = (() => { const p = [], ix = [], n = 5; for (let j = 0; j <= n; j++) { const t = j / n, b = .30 * Math.sin(Math.PI * Math.min(1, .16 + t * .84)) ** .8 * (1 - t * .25); for (const k of [-1, 0, 1]) p.push(k * b, t * 1.15 - t * t * .28, t * t * .62 + (k ? .07 : 0)); } for (let j = 0; j < n; j++) for (const k of [0, 1]) { const a = j * 3 + k; ix.push(a, a + 1, a + 4, a, a + 4, a + 3, a, a + 4, a + 1, a, a + 3, a + 4); } const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setIndex(ix); const q = g.toNonIndexed(); q.computeVertexNormals(); return q; })();
  const schale = (x, y, z, r, k) => {
    s.dreher([[y - r * .62, .10], [y - r * .5, r * .34], [y - r * .2, r * .66], [y, r * .86], [y + .04, r * .83], [y - r * .16, r * .55], [y - r * .2, .01]], kupfer, 'bronze', [x, 0, z], 20); s.dreher([[y - .06, r * .78], [y - .06, .02]], 0xb9c7a6, 'klar', [x, 0, z], 18); s.stab([x, .6, z], [x, y - r * .5, z], .12, kupfer, 'bronze', 8);
    for (let i = 0; i < 11; i++) { const w = i * .5712 + k; s.dazu(blatt, farben[(k * 2 + i) % 5], 'lack', [x + Math.sin(w) * r * .62, y - r * .34, z + Math.cos(w) * r * .62], [.42 + (i % 2) * .22, w, 0], r * (.82 + .12 * (i % 3))); }
  };
  schale(0, 5.5, 0, 1.0, 0); const orte = [[0, 5.5, 0, 1]]; for (let i = 0; i < 5; i++) orte.push([Math.cos(i * 1.2566) * 1.55, 4.0 - i % 2 * .35, Math.sin(i * 1.2566) * 1.55, .95]); for (let i = 0; i < 11; i++) orte.push([Math.cos(i * .5712 + .3) * 3.5, 2.4 - i % 3 * .35, Math.sin(i * .5712 + .3) * 3.5, 1.02]);
  orte.slice(1).forEach(([x, y, z, r], i) => schale(x, y, z, r, i + 1));
  for (let i = 6; i < 17; i++) { const [x, y, z] = orte[i], l = Math.hypot(x, z); strahl(striche, [X + x * 1.2, y - .1, Z + z * 1.2], [X + x / l * 5.3, .82, Z + z / l * 5.3], .28, .045); }
  for (let i = 1; i < 6; i++) { const [x, y, z] = orte[i]; strahl(striche, [X + x * 1.4, y - .05, Z + z * 1.4], [X + x * 2.1, 2.3, Z + z * 2.1], .2); } for (let i = 0; i < 6; i++) strahl(striche, [X, 5.5, Z], [X + Math.cos(i * 1.047) * 1.3, 3.9, Z + Math.sin(i * 1.047) * 1.3], .55);
  s.fertig(gruppe); welt.add(eck(X, Z, 11.6, 16), 0, .5, 'Brunnen'); welt.add(eck(X, Z, 4.6, 12), 0, 2.5, 'Brunnen'); welt.add(eck(X, Z, 2.4, 10), 2.4, 4.3, 'Brunnen'); welt.add(eck(X, Z, 1.1, 8), 4.2, 5.8, 'Brunnen');
}

// U-Bahn-Abgang: Treppe nach unten (das Gelände ist dort ausgespart, siehe LOECHER in daten/36_wasser.py), Brüstung an drei Seiten, Schildträger.
// x, z = Mitte der obersten Stufe, w = Laufrichtung nach unten, b = lichte Breite, l = Länge der Öffnung
export function abgang(gruppe, welt, { x, z, w, b, l, stein, sockel, tor }) {
  const s = new Sammler('abgang', x, 0, z, w), n = Math.round(l / .31), tief = n * .165, kachel = 0xb9b4a6, c = Math.cos(w), q = Math.sin(w), P = (a, t) => [x + a * c + t * q, z - a * q + t * c];
  for (let i = 0; i < n; i++) { const t = l * (i + .5) / n, y = -(i + 1) * .165; s.kasten(b, .165, l / n, i % 2 ? 0x9b978f : 0xa5a199, 'stein', [0, y + .0825 - .02, t]); s.kasten(b, .025, .04, 0x6f6c66, 'stein', [0, y + .155, t - l / n / 2 + .02]); }
  for (const v of [-1, 1]) s.kasten(.1, tief + .6, l, kachel, 'stein', [v * (b / 2 + .04), -tief / 2 - .28, l / 2]); s.kasten(b, 2.4, .1, 0x1b1c1d, 'matt', [0, -tief + 1.1, l - .04]); s.kasten(b, tief - 2.2, .12, kachel, 'stein', [0, -(tief - 2.2) / 2, l - .03]);
  for (const v of [-1, 1]) { s.stab([v * (b / 2 - .12), .92, 0], [v * (b / 2 - .12), .92 - tief, l], .025, 0xa7aaab, 'metall', 6); s.kasten(.42, 1.05, l + .42, stein, 'stein', [v * (b / 2 + .21), .525, l / 2 + .21]); s.kasten(.5, .07, l + .5, sockel, 'stein', [v * (b / 2 + .21), 1.08, l / 2 + .21]); }
  s.stab([0, .92, .3], [0, .92 - tief, l], .025, 0xa7aaab, 'metall', 6); s.kasten(b + .84, 1.05, .42, stein, 'stein', [0, .525, l + .21]); s.kasten(b + .92, .07, .5, sockel, 'stein', [0, 1.08, l + .21]);
  for (const [a, t, d, e] of [[-(b / 2 + .95), l / 2 + .3, 1.06, l + 1.9], [b / 2 + .95, l / 2 + .3, 1.06, l + 1.9], [0, l + .95, b + .84, 1.06]]) s.kasten(d, .1, e, sockel, 'stein', [a, .03, t]);
  if (tor) { for (const v of [-1, 1]) s.kasten(.16, 3.5, .16, 0x4a4e51, 'lack', [v * (b / 2 + .2), 1.75, -.1]); s.kasten(b + .56, .16, .2, 0x4a4e51, 'lack', [0, 3.5, -.1]); }
  s.fertig(gruppe); for (const [a, t, d, e] of [[-(b / 2 + .21), l / 2, .25, l / 2 + .4], [b / 2 + .21, l / 2, .25, l / 2 + .4], [0, l + .21, b / 2 + .4, .25]]) { const m = P(a, t); welt.add(dreh(m[0], m[1], w, d, e), 0, 1.12, 'U-Bahn-Abgang'); } if (tor) { const m = P(0, -.1); welt.add(dreh(m[0], m[1], w, b / 2 + .3, .12), 2.75, 3.6, 'U-Bahn-Abgang'); }
}

// ---------------------------------------------------------------- Turmabschlüsse

// Marienkirche: neugotischer Helm von 1790 über dem Backsteinschaft. Rathaus: Umgang, Zinnen, Laterne, Fahnenmast.
export function tuerme(gruppe, welt) {
  const k = new Sammler('marienkirche', -358.1, 0, 160.7, .084), putz = 0xb9b7a4, kupfer = 0x7ba08d, gold = 0xd6a63e;
  const quader = (b, y0, y1, farbe, art = 'stein') => k.kasten(b, y1 - y0, b, farbe, art, [0, (y0 + y1) / 2, 0]), fialen = (n, r, y, h, farbe, w0 = 0) => { for (let i = 0; i < n; i++) { const w = w0 + i * 2 * Math.PI / n, p = [Math.cos(w) * r, 0, Math.sin(w) * r]; k.kasten(.62, h * .45, .62, farbe, 'stein', [p[0], y + h * .22, p[2]]); k.dazu(new ConeGeometry(.5, h * .6, 4), kupfer, 'lack', [p[0], y + h * .72, p[2]], [0, Math.PI / 4, 0]); } };
  quader(13.6, 48, 49.2, 0xa8a695); quader(12.6, 49.2, 50.2, putz); fialen(4, 8.6, 49.2, 8.5, putz, Math.PI / 4);
  quader(9.6, 50.2, 60, putz); for (let i = 0; i < 4; i++) for (const a of [-2.4, 0, 2.4]) { const w = i * Math.PI / 2, d = 4.83; k.dazu(new PlaneGeometry(1.15, 6.4), 0x23282b, 'glas', [Math.sin(w) * d + Math.cos(w) * a, 55, Math.cos(w) * d - Math.sin(w) * a], [0, w, 0]); k.dazu(new CylinderGeometry(.575, .575, .06, 3), 0x23282b, 'glas', [Math.sin(w) * d + Math.cos(w) * a, 58.45, Math.cos(w) * d - Math.sin(w) * a], [-Math.PI / 2, w, 0]); }
  quader(10.2, 60, 60.9, 0xa8a695); fialen(4, 6.4, 60.6, 7, putz, Math.PI / 4); fialen(4, 4.6, 60.6, 4.4, putz);
  k.dreher([[60.9, 3.9], [70.2, 3.5]], putz, 'stein', [0, 0, 0], 8, true); for (let i = 0; i < 8; i++) { const w = (i + .5) * Math.PI / 4; k.dazu(new PlaneGeometry(1.3, 6.2), 0x23282b, 'glas', [Math.sin(w) * 3.52, 65.8, Math.cos(w) * 3.52], [-.04, w, 0]); }
  k.dreher([[70.2, 3.9], [70.8, 4.0], [71, 3.5], [71.2, 3.4]], 0xa8a695, 'stein', [0, 0, 0], 8, true); fialen(8, 3.7, 70.8, 3.6, putz, Math.PI / 8);
  k.dreher([[71, 3.3], [76, 2.25], [81, 1.25], [86.6, .22], [87, .12]], kupfer, 'lack', [0, 0, 0], 8, true); k.dazu(new SphereGeometry(.42, 10, 8), gold, 'metall', [0, 87.4, 0]); k.stab([0, 87, 0], [0, 90, 0], .07, gold); k.stab([-.6, 89, 0], [.6, 89, 0], .06, gold); k.fertig(gruppe);
  welt.add(dreh(-358.3, 160.8, .07, 5.1, 5.1), 49.5, 61, 'Marienkirche'); welt.add(eck(-358.3, 160.8, 4, 8), 60.5, 71, 'Marienkirche'); welt.add(eck(-358.3, 160.8, 2.2, 8), 71, 80, 'Marienkirche'); welt.add(eck(-358.3, 160.8, .8, 6), 80, 90, 'Marienkirche');
  const A = .69, r = new Sammler('rathausturm', -254.75, 0, 389.05, A), rot = 0x824e3c, terra = 0x9f795a, dach = 0x5f7a6e; const b = 13.9;
  r.kasten(b + .9, .7, b + .9, terra, 'stein', [0, 69.5, 0]); r.kasten(b + .5, 1.1, b + .5, rot, 'stein', [0, 70.3, 0]); r.kasten(b + .9, .3, b + .9, terra, 'stein', [0, 71, 0]);
  for (let i = 0; i < 4; i++) for (let j = 0; j < 12; j++) { const w = i * Math.PI / 2, a = (j + .5) / 12 * b - b / 2; r.kasten(.62, 1.25, .5, rot, 'stein', [Math.cos(w) * a + Math.sin(w) * (b / 2 + .2), 71.7, -Math.sin(w) * a + Math.cos(w) * (b / 2 + .2)], [0, w, 0]); }
  for (const [x, z0] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const p = [x * (b / 2 - .1), 0, z0 * (b / 2 - .1)]; r.dreher([[66.5, .6], [68, 1.35], [74.6, 1.35], [74.8, 1.6], [75.3, 1.6], [75.4, 1.2], [78.6, .05]], rot, 'stein', p, 8, true); r.dreher([[75.35, 1.5], [78.9, .04]], dach, 'lack', p, 8, true); }
  r.kasten(9.4, 2.6, 9.4, rot, 'stein', [0, 72.4, 0]); r.kasten(9.9, .35, 9.9, terra, 'stein', [0, 73.85, 0]); r.dazu(new CylinderGeometry(2.0, 6.9, 3.2, 4, 1).rotateY(Math.PI / 4), dach, 'lack', [0, 75.6, 0]);
  r.dreher([[77, 2.2], [79.2, 2.1], [79.3, 2.5], [79.7, 2.5], [79.8, 1.9], [82, .25]], 0xa9a795, 'stein', [0, 0, 0], 8, true); r.dreher([[81.6, .16], [97, .07], [97.1, 0]], 0xd9d6cc, 'lack', [0, 0, 0], 8); r.fertig(gruppe);
  welt.add(dreh(-254.75, 389.05, A, 7.2, 7.2), 69, 72.4, 'Rathausturm'); welt.add(dreh(-254.75, 389.05, A, 4.9, 4.9), 72, 75.8, 'Rathausturm'); welt.add(eck(-254.75, 389.05, 2.3, 8), 75.5, 81, 'Rathausturm'); welt.add(eck(-254.75, 389.05, .3, 5), 81, 97, 'Fahnenmast');
}

// ---------------------------------------------------------------- Säulenhalle des Alten Museums

// Front von A nach B (links nach rechts von außen gesehen). Der Gebäudegenerator spart dort die Wand aus.
export function saeulenhalle(gruppe, welt, A, B, traufe) {
  const l = Math.hypot(B[0] - A[0], B[1] - A[1]), w = Math.atan2(-(B[1] - A[1]), B[0] - A[0]), s = new Sammler('saeulenhalle', A[0], 0, A[1], w), stein = 0xbdb3a0, hell = 0xcbc2b0, tief = 5.2, n = 18, feld = l / (n + 1), unten = 3.3, oben = traufe - 3.1;
  const V = (x, y, z) => [x, y, z];                                                // lokal: x entlang der Front, +z nach außen
  s.kasten(l, unten, tief, 0xa79d8b, 'stein', V(l / 2, unten / 2, -tief / 2)); s.kasten(l, oben - unten, .3, 0x9d5a48, 'stein', V(l / 2, (oben + unten) / 2, -tief + .1)); s.kasten(l, .4, tief, stein, 'stein', V(l / 2, oben + .2, -tief / 2));
  for (let i = 0; i < 7; i++) s.kasten(3.4, 7.2, .06, i === 3 ? 0x2c2622 : 0x6e4034, 'stein', V(l * (i + .5) / 7, unten + 3.6, -tief + .28));
  for (const x of [1.1, l - 1.1]) s.kasten(2.2, traufe - 3, tief, stein, 'stein', V(x, (traufe - 3) / 2, -tief / 2));
  for (let i = 1; i <= n; i++) {
    const x = i * feld; s.kasten(1.9, .28, 1.9, stein, 'stein', V(x, unten + .14, -.95)); s.dreher([[unten + .28, .88], [unten + .42, .92], [unten + .55, .8], [unten + .7, .76], [unten + 4, .74], [oben - .75, .62], [oben - .7, .7], [oben - .5, .72]], hell, 'stein', V(x, 0, -.95), 14);
    for (const v of [-1, 1]) s.dazu(new CylinderGeometry(.3, .3, 1.35, 10), hell, 'stein', V(x + v * .62, oben - .42, -.95), [Math.PI / 2, 0, 0]); s.kasten(1.66, .2, 1.5, hell, 'stein', V(x, oben - .1, -.95));
  }
  s.kasten(l + .3, 1.5, 2, stein, 'stein', V(l / 2, oben + .75, -.95)); s.kasten(l + .8, .35, 2.5, hell, 'stein', V(l / 2, oben + 2.4, -.95)); s.kasten(l + 1.1, .28, 2.8, hell, 'stein', V(l / 2, oben + 2.72, -.95)); s.kasten(l + .3, .75, 1.9, stein, 'stein', V(l / 2, oben + 1.87, -.95));
  for (let i = 0; i <= n; i += 1) { const x = i * feld + feld / 2; s.kasten(.5, .5, .5, stein, 'stein', V(x, traufe + .25, -.6)); s.dazu(new SphereGeometry(.34, 8, 6), 0x5d6157, 'bronze', V(x, traufe + .8, -.6)); s.dazu(new ConeGeometry(.5, .6, 6), 0x5d6157, 'bronze', V(x, traufe + 1.2, -.6), [0, 0, 0]); }
  const st = 11, br = l * .34; for (let i = 0; i < st; i++) s.kasten(br, unten / st, .42 * (st - i), 0xb1a895, 'stein', V(l / 2, unten * (i + .5) / st, .21 * (st - i)));
  for (const v of [-1, 1]) s.kasten(2.4, unten, 4.9, stein, 'stein', V(l / 2 + v * (br / 2 + 1.2), unten / 2, 2.45));
  s.fertig(gruppe); const P = (x, z) => [A[0] + Math.cos(w) * x + Math.sin(w) * z, A[1] - Math.sin(w) * x + Math.cos(w) * z];
  for (let i = 1; i <= n; i++) welt.add(eck(...P(i * feld, -.95), .85, 8), 0, oben, 'Säule'); welt.add([P(0, -2), P(l, -2), P(l, .2), P(0, .2)], oben, traufe, 'Altes Museum'); welt.add([P(0, -tief), P(l, -tief), P(l, .2), P(0, .2)], oben, oben + .4, 'Altes Museum'); welt.add([P(0, -tief - .2), P(l, -tief - .2), P(l, -tief + .4), P(0, -tief + .4)], 0, traufe, 'Altes Museum'); welt.add([P(0, -tief), P(l, -tief), P(l, 0), P(0, 0)], 0, unten, 'Altes Museum');
  welt.add([P(l / 2 - br / 2 - 2.4, 0), P(l / 2 + br / 2 + 2.4, 0), P(l / 2 + br / 2 + 2.4, 4.6), P(l / 2 - br / 2 - 2.4, 4.6)], 0, 1.6, 'Freitreppe'); for (const x of [1.1, l - 1.1]) welt.add([P(x - 1.1, -tief), P(x + 1.1, -tief), P(x + 1.1, 0), P(x - 1.1, 0)], 0, traufe, 'Altes Museum');
}

// ---------------------------------------------------------------- Portal des Berliner Doms

// Westfront zum Lustgarten: Bogen über zwei Geschosse, Doppelsäulen, Attika mit Figuren, Freitreppe. LoD2 zeigt dort nur einen 14 m breiten
// Rücksprung; seine Lage ist übernommen, die Gliederung frei nach dem Bauwerk in gerundeten Maßen
export function domportal(gruppe, welt) {
  const X = -769.34, Z = 337.45, w = Math.atan2(-.842, .539), s = new Sammler('domportal', X, 0, Z, w), stein = 0x958871, hell = 0xaa9e87, fugen = 0x83775f, tor = 0x33281f, figur = 0x56695f, h = 1.2;
  const wand = new Shape(); wand.moveTo(-7, h); wand.lineTo(-3.9, h); wand.lineTo(-3.9, 9.6); wand.absarc(0, 9.6, 3.9, Math.PI, 0, true); wand.lineTo(3.9, h); wand.lineTo(7, h); wand.lineTo(7, 15); wand.lineTo(-7, 15); wand.closePath();
  s.dazu(new ExtrudeGeometry(wand, { depth: 1.5, bevelEnabled: false, curveSegments: 14 }), stein, 'stein');
  for (const [r, d, t] of [[4.05, .2, 1.5], [4.55, .13, 1.5]]) s.dazu(new TorusGeometry(r, d, 5, 22, Math.PI), hell, 'stein', [0, 9.6, t]); s.kasten(.9, 1.5, .7, hell, 'stein', [0, 13.9, 1.6]);
  // Innen: drei Bronzetüren, darüber Fensterband und vergoldetes Bogenfeld
  s.kasten(7.8, 9.6 - h, .1, fugen, 'stein', [0, (9.6 + h) / 2, -.1]); s.dazu(new CircleGeometry(3.9, 22, 0, Math.PI), 0x8d7740, 'bronze', [0, 9.6, -.03]); s.dazu(new CircleGeometry(1.5, 20, 0, Math.PI), 0x5b4b2c, 'bronze', [0, 9.75, .0]);
  for (const x of [-2.55, 0, 2.55]) { const b = x ? 1.75 : 2.1, o = x ? 5.6 : 6.4; s.kasten(b + .5, o - h + .35, .16, hell, 'stein', [x, (o + h + .35) / 2, .0]); s.kasten(b, o - h, .1, tor, 'bronze', [x, (o + h) / 2, .06]); for (let i = 0; i < 4; i++) for (const v of [-1, 1]) s.kasten(b * .36, (o - h) / 4 - .25, .05, 0x46372a, 'bronze', [x + v * b * .24, h + (i + .5) * (o - h) / 4, .13]); s.kasten(b * .9, 1.9, .06, 0x23282b, 'glas', [x, 8.1, .0]); }
  s.kasten(7.8, .3, .4, hell, 'stein', [0, 9.5, .05]);
  for (const v of [-1, 1]) for (const a of [4.85, 6.35]) {
    const x = v * a; s.kasten(1.3, 1.6, 1.3, stein, 'stein', [x, h + .8, 2.15]); s.kasten(1.44, .16, 1.44, hell, 'stein', [x, h + 1.66, 2.15]);
    s.dreher([[h + 1.74, .62], [h + 1.9, .66], [h + 2.05, .56], [h + 2.2, .53], [h + 6, .52], [12.1, .45], [12.2, .52], [12.45, .5], [12.9, .72], [13.1, .74]], hell, 'stein', [x, 0, 2.15], 16); { const g = mergeVertices(statue({ rechts: v > 0 ? .9 : .2, links: v > 0 ? .2 : .9, kleid: true }), 1e-3); g.computeVertexNormals(); s.dazu(g, figur, 'bronze', [x, 15.5, 2.0], [0, 0, 0], 2.7); }
  }
  s.kasten(14.1, 1.5, 2.9, stein, 'stein', [0, 13.85, 1.3]); s.kasten(14.5, .22, 3.3, hell, 'stein', [0, 14.7, 1.4]); s.kasten(14.9, .3, 3.7, hell, 'stein', [0, 14.96, 1.5]); s.kasten(13.6, .4, 2.9, stein, 'stein', [0, 15.3, 1.3]);
  s.kasten(13, 3.3, 1.2, stein, 'stein', [0, 17.1, .5]); s.kasten(9.2, 1.7, .08, hell, 'stein', [0, 17.1, 1.12]); s.kasten(8.6, 1.2, .06, 0x77694c, 'bronze', [0, 17.1, 1.17]); s.kasten(13.5, .3, 1.7, hell, 'stein', [0, 18.85, .55]);
  for (let i = 0; i < 7; i++) s.kasten(18.4, h / 7 + .01, 5.6 - i * .36, i % 2 ? 0xa39b8a : 0x9a9281, 'stein', [0, h * (i + .5) / 7, (5.6 - i * .36) / 2]);
  s.fertig(gruppe); const P = (x, z) => [X + x * Math.cos(w) + z * Math.sin(w), Z - x * Math.sin(w) + z * Math.cos(w)], klotz = (a, b, c, d, u, o, n = 'Berliner Dom') => welt.add([P(a, c), P(b, c), P(b, d), P(a, d)], u, o, n);
  klotz(-9.2, 9.2, 0, 4.4, 0, h, 'Freitreppe'); klotz(-7, -3.9, 0, 2.8, h, 15.4); klotz(3.9, 7, 0, 2.8, h, 15.4); klotz(-3.9, 3.9, 0, 2.8, 13.3, 15.4); klotz(-6.6, 6.6, 0, 1.2, 15.4, 19); klotz(-7, -4.2, 1.5, 2.6, 15.4, 18.2); klotz(4.2, 7, 1.5, 2.6, 15.4, 18.2);
}

// ---------------------------------------------------------------- Schilder

// [Text, x, y, z, Breite, Höhe, Blickrichtung, Grundfarbe, Schriftfarbe, Mastradius?]
// Umlaufendes Mosaikband am Haus des Lehrers: frei gewürfelte Farbfelder, kein Nachbau des Kunstwerks
export function mosaik(gruppe, ecken, u, o) {
  const W = 2048, H = 128, k = lack(W, H, x => {
    let s = 11; const z = () => (s = s * 16807 % 2147483647) / 2147483647, ton = ['#3f6f9a', '#274a6b', '#c9a24a', '#b5462f', '#dcd3bd', '#7d8f6a', '#8a5a3c', '#e6c58a', '#54738a', '#9a3b2c', '#b9b3a4', '#31495a'];
    x.fillStyle = '#cfc7b2'; x.fillRect(0, 0, W, H);
    for (let i = 0; i < 260; i++) { const a = z() * W, b = z() * H, r = 12 + z() * 46, w = z() * 6.3; x.fillStyle = ton[z() * ton.length | 0]; x.globalAlpha = .75; x.beginPath(); for (let j = 0; j < 5; j++) { const q = w + j * 1.2566 + z() * .6, l = r * (.45 + z() * .75); x.lineTo(a + Math.cos(q) * l, b + Math.sin(q) * l); } x.fill(); }
    x.globalAlpha = 1; for (let j = 0; j < H; j += 4) for (let i = 0; i < W; i += 4) { const v = z(); x.fillStyle = v < .5 ? `rgba(0,0,0,${.22 * v})` : `rgba(255,255,255,${.2 * (v - .5)})`; x.fillRect(i, j, 3.4, 3.4); }
    x.fillStyle = '#d8d6cf'; x.fillRect(0, 0, W, 5); x.fillRect(0, H - 5, W, 5);
  }), p = [], n = [], t = [], l = ecken.map((a, i) => Math.hypot(ecken[(i + 1) % ecken.length][0] - a[0], ecken[(i + 1) % ecken.length][1] - a[1])), ganz = l.reduce((a, b) => a + b, 0); let s = 0;
  const m = ecken.reduce((a, [x, z]) => [a[0] + x / ecken.length, a[1] + z / ecken.length], [0, 0]);
  ecken.forEach(([x, z], i) => {
    const [x1, z1] = ecken[(i + 1) % ecken.length], d = [(x1 - x) / l[i], (z1 - z) / l[i]]; let q = [d[1], -d[0]]; if (q[0] * (x - m[0]) + q[1] * (z - m[1]) < 0) q = [-q[0], -q[1]];
    const A = [x - d[0] * .14 + q[0] * .14, z - d[1] * .14 + q[1] * .14], B = [x1 + d[0] * .14 + q[0] * .14, z1 + d[1] * .14 + q[1] * .14], a = s / ganz, b = (s += l[i]) / ganz;
    for (const [e, y, f] of [[A, u, a], [B, u, b], [B, o, b], [A, u, a], [B, o, b], [A, o, a]]) { p.push(e[0], y, e[1]); n.push(q[0], 0, q[1]); t.push(f, y === o ? 1 : 0); }
  });
  const g = new BufferGeometry(); for (const [a, v, d] of [['position', p, 3], ['normal', n, 3], ['uv', t, 2]]) g.setAttribute(a, new Float32BufferAttribute(v, d));
  const f = new Mesh(g, new MeshStandardMaterial({ map: bild(k), roughness: .55, side: DoubleSide })); f.name = 'mosaik'; gruppe.add(f);
}
export function schilder(gruppe, liste) {
  const N = liste.length, zeile = 128, k = lack(1024, zeile * N, x => {
    liste.forEach(([text, , , , b, h, , grund, schrift], i) => {
      x.fillStyle = grund; x.fillRect(0, i * zeile, 1024, zeile); x.save(); x.translate(512, i * zeile + zeile * .53); const gestreckt = b / h / 8; x.scale(1 / gestreckt, 1);
      x.fillStyle = schrift; x.textAlign = 'center'; x.textBaseline = 'middle'; let g = 92; x.font = `bold ${g}px Helvetica, Arial`; const breit = x.measureText(text).width, platz = 1024 * gestreckt * .9; if (breit > platz) x.font = `bold ${g * platz / breit}px Helvetica, Arial`; x.fillText(text, 0, 0); x.restore();
    });
  });
  const p = [], t = [], n = [], ix = [], s = new Sammler('schild');
  liste.forEach(([, x, y, z, b, h, w, , , mast], i) => {
    const c = Math.cos(w), q = Math.sin(w), o = p.length / 3; for (const [a, d, u, v] of [[-1, -1, 0, 1], [1, -1, 1, 1], [1, 1, 1, 0], [-1, 1, 0, 0]]) { p.push(x + c * a * b / 2 + q * .09, y + d * h / 2, z - q * a * b / 2 + c * .09); n.push(q, 0, c); t.push(u, 1 - (i + v * .98 + .01) / N); }
    ix.push(o, o + 1, o + 2, o, o + 2, o + 3); s.kasten(b + .1, h + .1, .16, 0x9a9d9e, 'lack', [x, y, z], [0, w, 0]); if (mast) s.stab([x, 0, z], [x, y - h / 2, z], mast, 0x7d8285, 'lack', 10);
  });
  const g = new BufferGeometry(); for (const [a, v, d] of [['position', p, 3], ['normal', n, 3], ['uv', t, 2]]) g.setAttribute(a, new Float32BufferAttribute(v, d)); g.setIndex(ix);
  const m = new Mesh(g, new MeshStandardMaterial({ map: bild(k), roughness: .4 })); m.name = 'schild'; gruppe.add(m); s.fertig(gruppe);
}

export const neueRunde = () => { vorrat = {}; };
