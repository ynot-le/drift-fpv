// Zeitparcours (Karte 4) in neuer Grafik: alter Industriehof im Abendlicht. Tore mit schwarzem Rahmen und LED-Kanten (das nächste leuchtet grün),
// Start- und Zielbogen mit Zeitanzeige, Hallen aus Trapezblech, Container, Tunnel aus Beton, Asphalt mit Markierung, Himmel aus einem HDR-Foto.
// Strecke, Tore, Rennen und Kollision bleiben die alten: bauen() lässt O7 aus game.js unverändert laufen und schreibt dabei mit, was O7 baut.
// Daraus entsteht die neue Optik, Kasten für Kasten an derselben Stelle wie in der Kollisionswelt (sichtbar = Aufprall). Neue Teile ohne
// Kollision liegen flach auf Flächen (Markierung, Tore der Hallen, Schrift) oder außerhalb der erreichbaren Fläche (Häuser am Rand).
// ?parcours=alt zeigt die alte Optik. Bilder in assets/parcours/ (Quellen: docs/QUELLEN-parcours.md, Aufbereitung: tools/parcours/).
import {
  ACESFilmicToneMapping, AdditiveBlending, BackSide, BufferAttribute, BufferGeometry, CanvasTexture, ClampToEdgeWrapping, Color, CompressedTexture, DataTexture,
  DirectionalLight, DoubleSide, EquirectangularReflectionMapping, FogExp2, Group, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshBasicMaterial, MeshStandardMaterial,
  NoColorSpace, PCFShadowMap, PCFSoftShadowMap, PMREMGenerator, PerspectiveCamera, RGBAFormat, RGBA_ASTC_4x4_Format, RGBA_ASTC_8x8_Format, RedFormat, RepeatWrapping,
  SRGBColorSpace, Scene, ShaderMaterial, SphereGeometry, Texture, UnsignedByteType, Vector3
} from 'three';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { Aufloesung, takt } from './berlin.js';

const param = new URLSearchParams(typeof location < 'u' ? location.search : '');
export const alt = () => param.get('parcours') === 'alt';
const ORDNER = './assets/';

// Licht: Sonne aus der Richtung des Himmelsbilds (Azimut aus himmel.json), aber höher als im Foto, damit die Schatten den Hof nicht ganz zudecken
const SONNE_HOEHE = 19, SONNE_STAERKE = 13, SONNE_FARBE = [1, 0.8, 0.6], NEBEL_DICHTE = 0.0015;
// Nahe Ebene der Kamera: höchstens wie in der alten Optik (0,065 m), und immer so nah, dass die ganze Nahebene innerhalb des Aufprallradius liegt.
// Sonst schneidet sie Wände ab, an die die Drohne noch heran darf, und man sieht am Bildrand nach draußen (Prüfung P1: mit 0,12 m bei 116° bis 0,23 m seitlich)
const NAH_MAX = 0.065, NAH_MIN = 0.01, RADIUS_STANDARD = 0.155;
export function nahGrenze(fovSenkrecht, seitenverhaeltnis, radius = RADIUS_STANDARD) {
  const tv = Math.tan(fovSenkrecht * Math.PI / 360), th = tv * seitenverhaeltnis;
  return Math.min(NAH_MAX, Math.max(NAH_MIN, 0.95 * radius / Math.sqrt(1 + th * th + tv * tv)));
}
// Materialsätze aus assets/parcours/tex (je Farbe, Normale, ORM). betonwand ist seit dem 24.12. Sichtbeton (concrete_wall_008), holz die Bohlen der Tribüne
const SAETZE = ['gras', 'beton', 'asphalt', 'blech', 'container', 'rolltor', 'betonwand', 'stahl', 'holz'];
// Farben der Tor-LEDs (Anzeigewerte): nächstes Tor wie bisher grün (xe), Ziel orange, übrige cyan (x5), durchflogene fast aus
const LED = { naechstes: [0.88, 1, 0.27], ziel: [1, 0.45, 0.2], offen: [0.21, 0.86, 0.89], vorbei: [0.3, 0.38, 0.44] };

// ---------------------------------------------------------------- Dateien

let inhalt = null;
async function holen(name) {
  inhalt ??= await fetch(ORDNER + 'inhalt.json').then(a => a.ok ? a.json() : {}).catch(() => ({}));
  const gz = name + '.gz' in inhalt;
  if (!gz && !(name in inhalt)) return null;
  const a = await fetch(ORDNER + name + (gz ? '.gz' : ''));
  if (!a.ok) throw Error(name + ': ' + a.status);
  return gz ? new Response(a.body.pipeThrough(new DecompressionStream('gzip'))) : a;
}

// Bild laden wie in berlin.js: gepackt (ASTC, .bin) wenn das Gerät es kann, sonst JPG/WebP. Fehlt beides, kommt null (Material ohne Bild).
// Alles, was beim Hochladen gilt (Farbraum, Ränder, Filter), steht hier: danach sind die Daten freigegeben, ein späteres needsUpdate ginge ins Leere
async function bild(r, name, z, { farbe = true, randS = RepeatWrapping, randT = RepeatWrapping, aniso = z.aniso } = {}) {
  const fertig = t => {
    t.flipY = false; t.wrapS = randS; t.wrapT = randT; t.colorSpace = farbe ? SRGBColorSpace : NoColorSpace; t.anisotropy = aniso; t.premultiplyAlpha = false;
    t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.needsUpdate = true; t.name = name; z.texturen.push(t); return t;
  };
  const gepackt = name.replace(/\.\w+$/, '.bin');
  if (r.extensions.has('WEBGL_compressed_texture_astc') && !param.has('jpg')) try {
    const a = await holen(gepackt);
    if (a) {
      const roh = await a.arrayBuffer(), [kennung, block, b, h, n] = new Uint32Array(roh, 0, 5), stufen = [];
      if (kennung === 0x4d545341) {
        for (let i = 0, o = 20, w = b, v = h; i < n; i++) {
          const l = Math.ceil(w / block) * Math.ceil(v / block) * 16; stufen.push({ data: new Uint8Array(roh, o, l), width: w, height: v });
          o += l; w = Math.max(1, w >> 1); v = Math.max(1, v >> 1);
        }
        const t = fertig(new CompressedTexture(stufen, b, h, block === 8 ? RGBA_ASTC_8x8_Format : RGBA_ASTC_4x4_Format));
        // iOS: wie in berlin.js jede Stufe einzeln hochladen (als Video gekennzeichnet), sonst bleiben kleine Stufen gepackter sRGB-Bilder schwarz
        t.isVideoTexture = true; t.update = () => {}; r.initTexture(t); delete t.isVideoTexture; delete t.update; t.mipmaps = [];
        z.bytes += roh.byteLength; z.gepackt++;
        return t;
      }
    }
  } catch (e) { console.warn('Parcours: ' + gepackt + ' nicht lesbar, nehme das JPG. ' + e.message); }
  const a = await holen(name).catch(() => null);
  if (!a) { z.fehlt.push(name); return null; }
  const bitmap = await createImageBitmap(await a.blob(), { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const t = fertig(new Texture(bitmap)); r.initTexture(t);
  z.bytes += bitmap.width * bitmap.height * 4 * 4 / 3; bitmap.close();
  return t;
}

// Leinwand-Bild (Schilder, Fahnen, Fenster …), oben im Bild = oben auf der Fläche
function leinwand(b, h, malen) {
  const c = document.createElement('canvas'); c.width = b; c.height = h; malen(c.getContext('2d'), b, h, zufall(b * 7 + h));
  return c;
}
function leinwandBild(c, z, { farbe = true, wiederholen = true } = {}) {
  const t = new CanvasTexture(c); t.colorSpace = farbe ? SRGBColorSpace : NoColorSpace; t.wrapS = t.wrapT = wiederholen ? RepeatWrapping : ClampToEdgeWrapping;
  t.anisotropy = z.aniso; z.texturen.push(t); z.bytes += c.width * c.height * 4 * 4 / 3;
  return t;
}
function zufall(s = 1) { return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; }

// ---------------------------------------------------------------- Geometrie

const farbe = (hex, k = 1) => new Color(hex).multiplyScalar(k);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const kreuz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const einheit = a => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

// Sammelt die Dreiecke eines Materials, am Ende ein Mesh. uv in Metern, geteilt durch den Maßstab des Materials (Meter je Bildwiederholung)
class Topf {
  constructor(massstab = 1) { this.m = massstab; this.p = []; this.n = []; this.uv = []; this.c = []; this.i = []; this.extra = {}; }
  get zahl() { return this.p.length / 3; }
  punkt(p, n, uv, f, roh) { const s = roh ? 1 : 1 / this.m; this.p.push(p[0], p[1], p[2]); this.n.push(n[0], n[1], n[2]); this.uv.push(uv[0] * s, uv[1] * s); this.c.push(f.r, f.g, f.b); }
  // Vier Ecken gegen den Uhrzeigersinn von vorn gesehen. f: eine Farbe oder vier (Verlauf, z. B. für Lichtflecken)
  viereck(e, uv, f, { n = einheit(kreuz(sub(e[1], e[0]), sub(e[3], e[0]))), roh = false, extra } = {}) {
    const o = this.zahl;
    for (let k = 0; k < 4; k++) this.punkt(e[k], Array.isArray(n[0]) ? n[k] : n, uv[k], Array.isArray(f) ? f[k] : f, roh);
    if (extra) for (const [name, werte] of Object.entries(extra)) (this.extra[name] ??= []).push(...werte);
    this.i.push(o, o + 1, o + 2, o, o + 2, o + 3);
  }
  // Waagerechte Fläche nach oben, Ecken in beliebiger Drehrichtung (konvex), uv = Welt x/z
  flaeche(punkte, y, f) {
    const o = this.zahl, e = punkte.map(([x, z]) => [x, y, z]);
    let summe = 0; for (let k = 0; k < e.length; k++) { const a = e[k], b = e[(k + 1) % e.length]; summe += a[0] * b[2] - b[0] * a[2]; }
    if (summe > 0) e.reverse();                                 // von oben gesehen gegen den Uhrzeigersinn
    for (const p of e) this.punkt(p, [0, 1, 0], [p[0], p[2]], f);
    for (let k = 1; k < e.length - 1; k++) this.i.push(o, o + k, o + k + 1);
  }
  geometrie() {
    if (!this.i.length) return null;
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(this.p), 3));
    g.setAttribute('normal', new BufferAttribute(new Float32Array(this.n), 3));
    g.setAttribute('uv', new BufferAttribute(new Float32Array(this.uv), 2));
    g.setAttribute('color', new BufferAttribute(new Float32Array(this.c), 3));
    for (const [name, werte] of Object.entries(this.extra)) g.setAttribute(name, new BufferAttribute(new Float32Array(werte), werte.length / this.zahl));
    g.setIndex(this.zahl > 65535 ? new BufferAttribute(new Uint32Array(this.i), 1) : new BufferAttribute(new Uint16Array(this.i), 1));
    g.computeBoundingSphere();
    return g;
  }
}

// Kasten wie box()/H4 in game.js: Mitte x/z, Unterkante y, Breite w entlang a = (cos s, sin s), Tiefe t entlang b = (−sin s, cos s).
// wahl(seite) mit seite 'a+', 'a-', 'b+', 'b-', 'oben', 'unten' liefert null (weglassen), {topf, f} oder für Seiten eine Liste von Bändern [{bis, topf, f}].
// {uv: [u0, v0, u1, v1]} legt ein Bild über die ganze Fläche statt Welt-Koordinaten in Metern.
function kasten(x, y, z, w, h, t, s, wahl) {
  const c = Math.cos(s), sn = Math.sin(s), A = [c, 0, sn], B = [-sn, 0, c];
  const P = (i, j, yy) => [x + i * w / 2 * c - j * t / 2 * sn, yy, z + i * w / 2 * sn + j * t / 2 * c];
  const seiten = [['a+', A, [1, 1], [1, -1]], ['a-', [-A[0], 0, -A[2]], [-1, -1], [-1, 1]], ['b+', B, [-1, 1], [1, 1]], ['b-', [-B[0], 0, -B[2]], [1, -1], [-1, -1]]];
  for (const [name, n, l, r] of seiten) {
    let w8 = wahl(name); if (!w8) continue;
    const baender = Array.isArray(w8) ? w8 : [{ ...w8, bis: y + h }], rv = [n[2], 0, -n[0]];
    let unten = y;
    for (const band of baender) {
      const oben = Math.min(y + h, band.bis); if (oben <= unten + 1e-4) continue;
      const e = [P(l[0], l[1], unten), P(r[0], r[1], unten), P(r[0], r[1], oben), P(l[0], l[1], oben)];
      if (band.uv) { const [u0, v0, u1, v1] = band.uv; band.topf.viereck(e, [[u0, v0], [u1, v0], [u1, v1], [u0, v1]], band.f, { n, roh: true }); }
      else { const u0 = e[0][0] * rv[0] + e[0][2] * rv[2], u1 = e[1][0] * rv[0] + e[1][2] * rv[2]; band.topf.viereck(e, [[u0, unten], [u1, unten], [u1, oben], [u0, oben]], band.f, { n }); }
      unten = oben;
    }
  }
  for (const [name, yy, ecken, n] of [['oben', y + h, [[-1, 1], [1, 1], [1, -1], [-1, -1]], [0, 1, 0]], ['unten', y, [[-1, -1], [1, -1], [1, 1], [-1, 1]], [0, -1, 0]]]) {
    const w8 = wahl(name); if (!w8) continue;
    const e = ecken.map(([i, j]) => P(i, j, yy));
    if (w8.uv) { const [u0, v0, u1, v1] = w8.uv; w8.topf.viereck(e, [[u0, v0], [u1, v0], [u1, v1], [u0, v1]], w8.f, { n, roh: true }); }
    else w8.topf.viereck(e, e.map(p => [p[0], p[2]]), w8.f, { n });
  }
}

// Linienzug versetzt um d (links positiv), mit runden Außenecken und gekürzten Innenecken. Liefert eine Liste von Teilstücken [[x, z], …]
function versetzt(punkte, d) {
  const teile = [], seg = [];
  for (let k = 1; k < punkte.length; k++) {
    const [ax, az] = punkte[k - 1], [bx, bz] = punkte[k], l = Math.hypot(bx - ax, bz - az); if (l < 0.01) continue;
    const nx = (bz - az) / l, nz = -(bx - ax) / l;                          // links von der Fahrtrichtung (wie u(d, l) in game.js)
    seg.push({ a: [ax + nx * d, az + nz * d], b: [bx + nx * d, bz + nz * d], n: [nx, nz], dir: [(bx - ax) / l, (bz - az) / l], l, p: [bx, bz] });
  }
  let linie = [seg[0].a];
  for (let k = 0; k < seg.length; k++) {
    const s = seg[k], t = seg[k + 1];
    if (!t) { linie.push(s.b); break; }
    const kreuzung = s.dir[0] * t.dir[1] - s.dir[1] * t.dir[0];     // > 0: Linkskurve (x nach rechts, z nach unten gesehen)
    const aussen = Math.sign(kreuzung) * Math.sign(d) < 0 || Math.abs(kreuzung) < 1e-3;
    if (aussen) {
      linie.push(s.b);
      const w0 = Math.atan2(s.n[1], s.n[0]), w1 = Math.atan2(t.n[1], t.n[0]); let dw = w1 - w0;
      while (dw > Math.PI) dw -= 2 * Math.PI; while (dw < -Math.PI) dw += 2 * Math.PI;
      const schritte = Math.ceil(Math.abs(dw) / 0.12);
      for (let i = 1; i < schritte; i++) { const w = w0 + dw * i / schritte; linie.push([s.p[0] + Math.cos(w) * d, s.p[1] + Math.sin(w) * d]); }
      linie.push(t.a);
    } else {
      // Innen: Schnittpunkt der beiden versetzten Geraden, sonst Knick am Eckpunkt
      const den = s.dir[0] * t.dir[1] - s.dir[1] * t.dir[0], qx = t.a[0] - s.a[0], qz = t.a[1] - s.a[1];
      const u = (qx * t.dir[1] - qz * t.dir[0]) / den, v = (qx * s.dir[1] - qz * s.dir[0]) / den;
      if (u > 0 && u < s.l && -v > -1e-6 && -v < t.l) linie.push([s.a[0] + s.dir[0] * u, s.a[1] + s.dir[1] * u]);
      else { linie.push(s.b); teile.push(linie); linie = [t.a]; }
    }
  }
  teile.push(linie);
  return teile;
}
// Band der Breite b entlang eines Linienzugs (waagerecht auf Höhe y). Mit strich = [an, aus] gestrichelt
function band(topf, linie, b, y, f, strich, roh) {
  let weg = 0;
  for (let k = 1; k < linie.length; k++) {
    const [ax, az] = linie[k - 1], [bx, bz] = linie[k], l = Math.hypot(bx - ax, bz - az); if (l < 1e-4) continue;
    const nx = (bz - az) / l * b / 2, nz = -(bx - ax) / l * b / 2;
    const stuecke = [];
    if (strich) { const [an, aus] = strich, p = an + aus; for (let s = Math.ceil(weg / p) * p - p; s < weg + l; s += p) { const s0 = Math.max(s, weg), s1 = Math.min(s + an, weg + l); if (s1 > s0 + 0.05) stuecke.push([s0 - weg, s1 - weg]); } }
    else stuecke.push([0, l]);
    for (const [s0, s1] of stuecke) {
      const P = (s, q) => [ax + (bx - ax) * s / l + nx * q, y, az + (bz - az) * s / l + nz * q];
      const e = [P(s0, -1), P(s1, -1), P(s1, 1), P(s0, 1)];
      const uv = roh ? [[0, 0], [1, 0], [1, 1], [0, 1]] : e.map(p => [p[0], p[2]]);
      if (einheit(kreuz(sub(e[1], e[0]), sub(e[3], e[0])))[1] < 0) { e.reverse(); uv.reverse(); }
      topf.viereck(e, uv, f, { n: [0, 1, 0], roh });
    }
    weg += l;
  }
}

// ---------------------------------------------------------------- Bilder aus Leinwand

const SCHRIFT = "Race, 'Arial Narrow', Arial, sans-serif", ZIFFERN = "Mono, Menlo, 'Courier New', monospace";
function ledRaster(g, b, h, schritt = 4) {
  // Leuchtpunkte einer LED-Tafel: dunkle Fugen zwischen den Punkten
  g.fillStyle = 'rgba(0,0,0,0.42)';
  for (let x = 0; x < b; x += schritt) g.fillRect(x, 0, 1, h);
  for (let y = 0; y < h; y += schritt) g.fillRect(0, y, b, 1);
}
function torSchilder() {
  // 4 × 8 Zellen zu 256 × 128: Tornummern 1–21 (Zelle = Nummer − 1)
  return leinwand(1024, 1024, (g) => {
    g.fillStyle = '#050607'; g.fillRect(0, 0, 1024, 1024);
    for (let p = 1; p <= 31; p++) {
      const x = (p - 1) % 4 * 256, y = Math.floor((p - 1) / 4) * 128;
      g.fillStyle = '#0b0e10'; g.fillRect(x + 6, y + 6, 244, 116);
      g.save(); g.shadowColor = 'rgba(160,240,255,0.9)'; g.shadowBlur = 14; g.fillStyle = '#eefbff';
      g.font = `italic 800 104px ${SCHRIFT}`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(p).padStart(2, '0'), x + 128, y + 68); g.restore();
      g.fillStyle = '#35dce2'; g.fillRect(x + 6, y + 112, 244, 6);
    }
    ledRaster(g, 1024, 1024);
  });
}
function anzeige(text, unten, grell) {
  // Start-/Zieltafel 1024 × 256: groß die Zeit oder START/ZIEL, darunter klein, was gerade gilt
  return (g, b, h) => {
    g.fillStyle = '#040506'; g.fillRect(0, 0, b, h);
    g.fillStyle = '#0a0d0f'; g.fillRect(8, 8, b - 16, h - 16);
    g.save(); g.textAlign = 'center'; g.textBaseline = 'middle';
    g.shadowColor = grell ? 'rgba(224,255,68,0.95)' : 'rgba(255,255,255,0.8)'; g.shadowBlur = 22;
    g.fillStyle = grell ? '#e0ff44' : '#f4f7f8';
    g.font = /\d/.test(text) ? `700 150px ${ZIFFERN}` : `italic 800 168px ${SCHRIFT}`;
    g.fillText(text, b / 2, h * 0.47);
    g.restore();
    if (unten) { g.fillStyle = '#35dce2'; g.font = `600 30px ${SCHRIFT}`; g.textAlign = 'center'; g.fillText(unten, b / 2, h - 26); }
    ledRaster(g, b, h, 4);
  };
}
function schriftzuege() {
  // 2 × 4 Zellen zu 512 × 128, weiß auf durchsichtig: HALLE 1–6, DRIFT FPV, ZEITPARCOURS
  const texte = ['HALLE 1', 'HALLE 2', 'HALLE 3', 'HALLE 4', 'HALLE 5', 'HALLE 6', 'DRIFT FPV', 'ZEITPARCOURS'];
  return leinwand(1024, 512, (g) => {
    g.textAlign = 'center'; g.textBaseline = 'middle';
    texte.forEach((t, k) => { const x = k % 2 * 512, y = Math.floor(k / 2) * 128; g.fillStyle = '#f2f0ea'; g.font = `italic 800 ${t.length > 9 ? 84 : 100}px ${SCHRIFT}`; g.fillText(t, x + 256, y + 68, 492); });
  });
}
function banner() {
  // Bande 2048 × 128 (wiederholbar): DRIFT FPV · ZEITPARCOURS, dunkelblau mit grüner und cyanfarbener Kante
  return leinwand(2048, 128, (g, b, h) => {
    g.fillStyle = '#0c1824'; g.fillRect(0, 0, b, h);
    g.fillStyle = '#e0ff44'; g.fillRect(0, 0, b, 9); g.fillStyle = '#35dce2'; g.fillRect(0, h - 9, b, 9);
    g.textBaseline = 'middle';
    for (let k = 0; k < 2; k++) {
      const x = k * 1024;
      g.fillStyle = '#ffffff'; g.font = `italic 800 74px ${SCHRIFT}`; g.fillText('DRIFT', x + 60, h / 2 + 2);
      g.fillStyle = '#e0ff44'; g.fillText('FPV', x + 300, h / 2 + 2);
      g.fillStyle = '#c9d6df'; g.font = `600 46px ${SCHRIFT}`; g.fillText('ZEITPARCOURS · 23 TORE', x + 500, h / 2 + 3);
      g.fillStyle = '#e0ff44'; g.beginPath(); g.moveTo(x + 990, 30); g.lineTo(x + 1010, 30); g.lineTo(x + 990, 98); g.lineTo(x + 970, 98); g.fill();
    }
  });
}
function fahne() {
  // Zwei Fahnen nebeneinander, links cyan, rechts grün, je 256 × 768 = 1,68 × 5 m (Fahne von 5 bis 10 m Höhe). Der Mast läuft mitten durch,
  // darum keine Schrift: dunkles Tuch, weißer Rand, Farbstreifen genau dort, wo die drei Riegel der Kollision sitzen (ab 5,3/6,65/8,0 m, je 0,72 m)
  return leinwand(512, 768, (g, B, h) => {
    for (const [k, farbe] of [[0, '#35dce2'], [1, '#e0ff44']]) {
      const x0 = k * 256, b = 256, zeile = y => (10 - y) / 5 * h;
      const verlauf = g.createLinearGradient(0, 0, 0, h); verlauf.addColorStop(0, '#152c40'); verlauf.addColorStop(1, '#0a1520');
      g.fillStyle = verlauf; g.fillRect(x0, 0, b, h);
      g.strokeStyle = 'rgba(255,255,255,0.8)'; g.lineWidth = 6; g.strokeRect(x0 + 12, 12, b - 24, h - 24);
      // schräge Fahrtstriche im oberen Feld, links und rechts vom Mast
      g.fillStyle = farbe; for (const [m, r] of [[0.5, -1], [0.5, 1]]) for (let i = 0; i < 3; i++) {
        const xm = x0 + b * m + r * (34 + i * 26), y0 = zeile(9.75), y1 = zeile(8.95);
        g.beginPath(); g.moveTo(xm, y0); g.lineTo(xm + r * 14, y0); g.lineTo(xm + r * 2, y1); g.lineTo(xm - r * 12, y1); g.fill();
      }
      for (const y of [5.3, 6.65, 8.0]) {
        g.fillStyle = farbe; g.fillRect(x0, zeile(y + 0.72), b, zeile(y) - zeile(y + 0.72));
        g.fillStyle = 'rgba(0,0,0,0.22)'; g.fillRect(x0, zeile(y) - 7, b, 7); g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(x0, zeile(y + 0.72), b, 4);
      }
    }
  });
}
function warnstreifen() {
  return leinwand(256, 256, (g, b) => {
    g.fillStyle = '#151515'; g.fillRect(0, 0, b, b); g.fillStyle = '#f0b41c';
    for (let r = -2 * b; r <= 2 * b; r += 64) { g.beginPath(); g.moveTo(r, 0); g.lineTo(r + 32, 0); g.lineTo(r + 32 + b, b); g.lineTo(r + b, b); g.fill(); }
  });
}
function fenster(licht) {
  // Fensterband 512 × 256 = 6 m × 3 m: Pfosten alle 1,5 m, Kämpfer bei zwei Dritteln. licht: nur die erleuchteten Scheiben (Leuchtbild)
  return leinwand(512, 256, (g, b, h, z) => {
    g.fillStyle = licht ? '#000' : '#2a2e32'; g.fillRect(0, 0, b, h);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) {
      const x = i * 128 + 7, y = j ? 92 : 7, w = 114, hh = j ? 157 : 78, an = z() < 0.38;
      if (licht) { if (an) { const v = g.createLinearGradient(0, y, 0, y + hh); v.addColorStop(0, '#ffd9a0'); v.addColorStop(1, '#c9884a'); g.fillStyle = v; g.fillRect(x, y, w, hh); } continue; }
      const v = g.createLinearGradient(0, y, 0, y + hh); v.addColorStop(0, '#5d6f7d'); v.addColorStop(1, '#1d2730'); g.fillStyle = v; g.fillRect(x, y, w, hh);
    }
  });
}
function fassade(licht) {
  // Hausfassade 512 × 512 = 12 m × 12 m, 4 Geschosse mit je 4 Fenstern und hellem Gesims, einige Fenster erleuchtet
  return leinwand(512, 512, (g, b, h, z) => {
    g.fillStyle = licht ? '#000' : '#cfc9bd'; g.fillRect(0, 0, b, h);
    if (!licht) for (let j = 0; j < 4; j++) { g.fillStyle = '#e6e1d6'; g.fillRect(0, j * 128 + 118, b, 10); g.fillStyle = 'rgba(0,0,0,0.12)'; g.fillRect(0, j * 128 + 128, b, 6); }
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
      const x = i * 128 + 30, y = j * 128 + 30, an = z() < 0.22;
      if (licht) { if (an) { g.fillStyle = z() < 0.5 ? '#ffcf8f' : '#f5e3c0'; g.fillRect(x, y, 68, 76); } continue; }
      g.fillStyle = '#6f695f'; g.fillRect(x - 5, y - 5, 78, 86); g.fillStyle = '#2a3238'; g.fillRect(x, y, 68, 76);
      g.fillStyle = 'rgba(255,255,255,0.10)'; g.fillRect(x, y, 68, 30); g.fillStyle = '#5b554c'; g.fillRect(x + 32, y, 4, 76);
    }
  });
}
function polster() {
  // Polster der Slalomtürme 256 × 256 je Seite: Naht am Rand, zur Mitte hin etwas heller
  return leinwand(256, 256, (g, b) => {
    const v = g.createRadialGradient(b / 2, b / 2, 10, b / 2, b / 2, b * 0.75); v.addColorStop(0, '#ffffff'); v.addColorStop(1, '#c9c9c9');
    g.fillStyle = v; g.fillRect(0, 0, b, b);
    g.strokeStyle = 'rgba(20,20,20,0.55)'; g.lineWidth = 5; g.strokeRect(14, 14, b - 28, b - 28);
    g.strokeStyle = 'rgba(0,0,0,0.25)'; g.lineWidth = 10; g.strokeRect(0, 0, b, b);
  });
}

function zaunBild() {
  // Bauzaun-Feld 512 × 256 = 3,5 × 2 m: Rahmen aus verzinktem Rohr (4 cm), Gitter 10 × 25 cm, dazwischen durchsichtig
  return leinwand(512, 256, (g, b, h) => {
    g.clearRect(0, 0, b, h); g.fillStyle = '#a3a9ac';
    for (let x = 8; x < b - 4; x += 15) g.fillRect(x, 0, 2, h);
    for (let y = 10; y < h - 4; y += 32) g.fillRect(0, y, b, 2);
    g.fillStyle = '#b8bec1'; g.fillRect(0, 0, b, 7); g.fillRect(0, h - 7, b, 7); g.fillRect(0, 0, 7, h); g.fillRect(b - 7, 0, 7, h);
    g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(0, 5, b, 2); g.fillRect(5, 0, 2, h);
  });
}
function strahlerBild() {
  // Strahlerkopf 256 × 128: dunkles Gehäuse, 4 × 2 Leuchtfelder mit hellem Kern
  return leinwand(256, 128, (g, b, h) => {
    g.fillStyle = '#16191b'; g.fillRect(0, 0, b, h);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) {
      const x = 10 + i * 61, y = 10 + j * 56, v = g.createRadialGradient(x + 26, y + 24, 2, x + 26, y + 24, 34);
      v.addColorStop(0, '#ffffff'); v.addColorStop(0.45, '#ffe9c4'); v.addColorStop(1, '#8a6c45');
      g.fillStyle = v; g.fillRect(x, y, 52, 48);
    }
  });
}

// ---------------------------------------------------------------- Shader-Teile

const U = { horizont: { value: null }, zeit: { value: 0 }, nebelDichte: { value: NEBEL_DICHTE } };
// Nebel in der Farbe des Horizonts in Blickrichtung (Streifen aus himmel.json), wie three.js nach Tonung und Farbraum gemischt.
// hoehenAO: Wände werden zum Boden hin im Umgebungslicht dunkler (Kontaktschatten ohne Nachbearbeitung)
const RAUSCHEN_GLSL = `
  float rauschen(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    vec4 h = fract(sin(vec4(dot(i, vec2(127.1, 311.7)), dot(i + vec2(1.0, 0.0), vec2(127.1, 311.7)), dot(i + vec2(0.0, 1.0), vec2(127.1, 311.7)), dot(i + vec2(1.0, 1.0), vec2(127.1, 311.7)))) * 43758.5453);
    return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y);
  }`;
// nass: Pfützen und feuchte Stellen (Rauheit fast null, Normalen glatt, Rand dunkler), Wert = Rauschfrequenz je Bildwiederholung.
// welle: Fahnentuch weht (Attribut welle = Abstand vom Mast). Ausschlag höchstens 4,5 cm, also innerhalb der Kästen der Kollision (Tuch 12 cm, Riegel 16 cm dick);
// die Schattierung folgt einer stärkeren Welle (nur Normale), damit das Tuch nach Stoff aussieht
const WELLE_GLSL = `
  float wa = abs(welle), wHuelle = min(1.0, wa / 0.84);
  float wPhase = 3.6 * wa - 3.4 * zeit + 0.8 * position.y + 0.37 * position.x;`;
function anpassen(m, { hoehenAO = 0, makro = 0, fugen = 0, nass = 0, welle = false } = {}) {
  m.onBeforeCompile = s => {
    s.uniforms.horizont = U.horizont;
    if (welle) {
      s.uniforms.zeit = U.zeit;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float welle;\nuniform float zeit;')
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
          { ${WELLE_GLSL}
            float sx = sign(welle) * (wa < 0.84 ? 1.0 / 0.84 : 0.0), dx = 0.045 * (sx * sin(wPhase) + wHuelle * cos(wPhase) * (3.6 * sign(welle) + 0.37)), dy = 0.045 * wHuelle * cos(wPhase) * 0.8;
            objectNormal = normalize(objectNormal + vec3(-dx, -dy, 0.0) * objectNormal.z * 3.0); }`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          { ${WELLE_GLSL} transformed.z += 0.045 * wHuelle * sin(wPhase); }`);
    }
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vNebelRichtung;\nvarying float vWeltY;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\nvNebelRichtung = (vec4(mvPosition.xyz, 0.0) * viewMatrix).xyz;\nvWeltY = (modelMatrix * vec4(transformed, 1.0)).y;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D horizont;\nvarying vec3 vNebelRichtung;\nvarying float vWeltY;' + (makro ? RAUSCHEN_GLSL : ''))
      .replace('#include <fog_fragment>', `#ifdef USE_FOG
        vec3 nebelR = normalize(vNebelRichtung);
        float nebelAnteil = 1.0 - exp(-fogDensity * fogDensity * vFogDepth * vFogDepth);
        gl_FragColor.rgb = mix(gl_FragColor.rgb, texture2D(horizont, vec2(atan(nebelR.x, -nebelR.z) * 0.1591549 + 0.25, 0.5)).rgb, nebelAnteil);
      #endif`);
    if (hoehenAO) s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
      reflectedLight.indirectDiffuse *= mix(${hoehenAO.toFixed(3)}, 1.0, smoothstep(0.0, 1.6, vWeltY));`);
    // Großflächige Abwechslung gegen sichtbare Wiederholung: dasselbe Bild 8-mal größer darübergemischt
    if (makro) s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', `float nass = 0.0;
      #ifdef USE_MAP
        vec4 sampledDiffuseColor = texture2D(map, vMapUv);
        vec3 grob = texture2D(map, vMapUv * 0.123 + vec2(0.37, 0.11)).rgb;
        float flecken = rauschen(vMapUv * 0.17) * 0.62 + rauschen(vMapUv * 0.61 + 7.3) * 0.38;
        sampledDiffuseColor.rgb = mix(sampledDiffuseColor.rgb, grob, ${makro.toFixed(2)}) * mix(0.74, 1.16, flecken) * mix(vec3(1.0), vec3(1.06, 1.0, 0.9), rauschen(vMapUv * 0.09 + 3.1));
        ${fugen ? `vec2 fw = fwidth(vMapUv) * ${fugen.toFixed(2)} / 6.0, q = abs(fract(vMapUv * ${fugen.toFixed(2)} / 6.0) - 0.5);
        float fuge = max(smoothstep(0.5 - 0.0016 - fw.x * 1.5, 0.5 - 0.0004, q.x), smoothstep(0.5 - 0.0016 - fw.y * 1.5, 0.5 - 0.0004, q.y)) * (1.0 - clamp(max(fw.x, fw.y) * 40.0, 0.0, 1.0));
        sampledDiffuseColor.rgb *= 1.0 - 0.5 * fuge;` : ''}
        ${nass ? `float pf = rauschen(vMapUv * ${nass.toFixed(3)} + 17.1) * 0.7 + rauschen(vMapUv * ${(nass * 3.1).toFixed(3)} + 4.7) * 0.3;
        nass = smoothstep(0.785, 0.8, pf);
        sampledDiffuseColor.rgb *= mix(1.0, 0.78, smoothstep(0.74, 0.79, pf));` : ''}
        diffuseColor *= sampledDiffuseColor;
      #endif`);
    if (makro && nass) s.fragmentShader = s.fragmentShader
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n  roughnessFactor = mix(roughnessFactor, 0.12, nass);')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n  normal = normalize(mix(normal, nonPerturbedNormal, nass));');
  };
  m.customProgramCacheKey = () => 'parcours' + hoehenAO + '/' + makro + '/' + fugen + '/' + nass + '/' + welle;
  return m;
}

const NEBEL_GLSL = `
  vec3 nebelR = normalize(vNebel);
  float nebelAnteil = 1.0 - exp(-nebelDichte * nebelDichte * vTiefe * vTiefe);`;
// Tor-LEDs: Farbe je Tor aus Uniform-Listen (hervorheben() setzt sie), ohne Tonung, damit das Grün satt bleibt
function ledMaterial(n, glimmen) {
  return new ShaderMaterial({
    uniforms: { farben: { value: Array.from({ length: n }, () => new Vector3()) }, staerke: { value: new Array(n).fill(0) }, horizont: U.horizont, nebelDichte: U.nebelDichte },
    vertexShader: `
      attribute float tor; ${glimmen ? 'attribute float weich;' : 'attribute vec2 groesse;'}
      uniform vec3 farben[${n}]; uniform float staerke[${n}];
      varying vec3 vFarbe; varying vec3 vNebel; varying float vTiefe; varying float vWeich; varying vec2 vUv; varying vec2 vGroesse;
      void main() {
        int i = int(tor + 0.5);
        vFarbe = farben[i] * staerke[i];
        vWeich = ${glimmen ? 'weich' : '1.0'}; vUv = uv; vGroesse = ${glimmen ? 'vec2(1.0)' : 'groesse'};
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vNebel = (vec4(mv.xyz, 0.0) * viewMatrix).xyz; vTiefe = -mv.z;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      uniform sampler2D horizont; uniform float nebelDichte;
      varying vec3 vFarbe; varying vec3 vNebel; varying float vTiefe; varying float vWeich; varying vec2 vUv; varying vec2 vGroesse;
      void main() {
        ${NEBEL_GLSL}
        ${glimmen
          ? 'gl_FragColor = vec4(vFarbe * vWeich * vWeich * 0.55 * (1.0 - nebelAnteil), 1.0);'
          : `vec2 d = min(vUv, vGroesse - vUv); float rand = min(d.x, d.y), fw = fwidth(rand) + 1e-4;
        float kern = smoothstep(0.085 - fw, 0.105 + fw, rand), licht = mix(mix(0.05, 1.0, kern), 0.62, clamp(fw * 5.0, 0.0, 1.0));
        vec3 farbe = vFarbe * licht + vec3(0.012) + vFarbe * kern * kern * 0.18;
        gl_FragColor = vec4(mix(farbe, texture2D(horizont, vec2(atan(nebelR.x, -nebelR.z) * 0.1591549 + 0.25, 0.5)).rgb, nebelAnteil * 0.7), 1.0);`}
      }`,
    ...(glimmen ? { transparent: true, depthWrite: false, blending: AdditiveBlending, side: DoubleSide } : {}),
    toneMapped: false, fog: false
  });
}
// Himmel: Kuppel um die Kamera, oben das getonte Foto (sRGB-Werte direkt ausgeben), unten die Horizontfarbe
function himmelMaterial(himmelBild) {
  return new ShaderMaterial({
    uniforms: { himmel: { value: himmelBild }, horizont: U.horizont },
    vertexShader: `varying vec3 vRichtung; void main() { vRichtung = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `
      uniform sampler2D himmel; uniform sampler2D horizont; varying vec3 vRichtung;
      void main() {
        vec3 d = normalize(vRichtung);
        float u = atan(d.x, -d.z) * 0.1591549 + 0.25, h = asin(clamp(d.y, -1.0, 1.0)) * 0.6366198;
        vec3 rand = texture2D(horizont, vec2(u, 0.5)).rgb;
        vec2 uv = vec2(fract(u), clamp(h, 0.0005, 0.9995)), dx = dFdx(uv), dy = dFdy(uv);
        dx.x -= floor(dx.x + 0.5); dy.x -= floor(dy.x + 0.5);                 // Naht bei u = 0/1 ohne Mip-Sprung
        vec3 c = textureGrad(himmel, uv, dx, dy).rgb;
        // Dunst über dem Horizont: bis 7° Höhe weich in die Nebelfarbe, wie ferne Luft vor dem Foto
        gl_FragColor = vec4(mix(rand, c, smoothstep(0.0, 0.078, h) * smoothstep(-0.01, 0.03, h)), 1.0);
      }`,
    depthWrite: false, depthTest: false, toneMapped: false, fog: false, side: BackSide
  });
}

// ---------------------------------------------------------------- Bau

// Schreibt die Aufrufe von O7 an box/tree/floor/strip/quad und world.add mit, nur die äußersten (box ruft intern quad und floor)
function mitschreiben(n) {
  const liste = []; let tiefe = 0;
  for (const name of ['box', 'tree', 'floor', 'strip', 'quad']) {
    const f = n[name].bind(n);
    n[name] = (...a) => { if (!tiefe) liste.push([name, a]); tiefe++; try { return f(...a); } finally { tiefe--; } };
  }
  const add = n.world.add.bind(n.world);
  n.world.add = (...a) => { if (!tiefe) liste.push(['add', a]); return add(...a); };
  return liste;
}

// o: { w4, szene, ve, O7, H4, O2, einstellungen, handy }. Liefert die Karte für game.js (J2): terrain, group und die Zeichenschnittstelle
export async function bauen(o) {
  const laden = document.getElementById('loading'), menue = document.getElementById('menu'), menueWeg = menue?.hidden;
  if (laden) { menue.hidden = true; laden.hidden = false; laden.textContent = 'PARCOURS WIRD GELADEN …'; }
  try { return await parcoursBauen(o); }
  finally { if (laden) { laden.hidden = true; menue.hidden = menueWeg; laden.textContent = 'FLUGWELT WIRD GELADEN …'; } }
}

async function parcoursBauen({ w4, szene, ve, O7, H4, O2, einstellungen, handy }) {
  const t0 = performance.now();
  // 1. Alter Aufbau: Kollisionswelt genau wie bisher, die Optik von O7 wird nicht gebaut
  const alt = new ve(), liste = mitschreiben(alt), wegwerf = {};
  O7(alt, { rect: H4 }, wegwerf);
  for (const t of Object.values(wegwerf)) t?.dispose?.();
  const welt = alt.world;

  // 2. Dateien
  const z = { texturen: [], bytes: 0, gepackt: 0, fehlt: [], aniso: Math.min(handy ? 4 : 8, w4.capabilities.getMaxAnisotropy()) };
  const satz = async (kurz, farbig = true) => {
    const [f, n, orm] = await Promise.all([bild(w4, `parcours/tex/${kurz}_farbe.jpg`, z, { farbe: farbig }), bild(w4, `parcours/tex/${kurz}_normal.jpg`, z, { farbe: false }), bild(w4, `parcours/tex/${kurz}_orm.jpg`, z, { farbe: false })]);
    return { f, n, orm };
  };
  const schriften = document.fonts?.load ? Promise.all([`italic 800 100px Race`, `700 100px Mono`, `600 40px Race`].map(f => document.fonts.load(f).catch(() => null))) : null;
  const [info, umgebungRoh, himmelBild, baumBild, T] = await Promise.all([
    holen('parcours/himmel/himmel.json').then(a => a?.json()).catch(() => null),
    holen('parcours/himmel/umgebung.hdr').then(a => a?.arrayBuffer()).catch(() => null),
    bild(w4, 'parcours/himmel/himmel.jpg', z, { farbe: false, randT: ClampToEdgeWrapping, aniso: 1 }),
    bild(w4, 'parcours/baeume.webp', z, { randS: ClampToEdgeWrapping, randT: ClampToEdgeWrapping }),
    Promise.all(SAETZE.map(k => satz(k))).then(l => Object.fromEntries(SAETZE.map((k, i) => [k, l[i]]))),
    Promise.race([schriften, new Promise(r => setTimeout(r, 1500))])
  ]);

  // Horizontstreifen für Nebel und Himmel (64 Farben je Richtung, sRGB-Werte, nicht umgerechnet). Geglättet (Gauß, σ = 2,5 Einträge = 14°, ringsum):
  // Nachbarn sprangen im Foto um bis zu 25/255, das gab senkrechte helle und dunkle Bahnen im Dunst über dem Rand (Prüfung P6)
  const streifen = info?.horizont_srgb ?? Array(64).fill('#b9b4a8'), N = streifen.length;
  const roh = streifen.map(h => { const c = parseInt(h.slice(1), 16); return [c >> 16 & 255, c >> 8 & 255, c & 255]; });
  const gewicht = Array.from({ length: 15 }, (_, i) => Math.exp(-((i - 7) ** 2) / (2 * 2.5 * 2.5))), summe = gewicht.reduce((a, b) => a + b);
  const hz = new Uint8Array(N * 4);
  for (let k = 0; k < N; k++) for (let c = 0; c < 3; c++) hz[k * 4 + c] = Math.round(gewicht.reduce((a, g, i) => a + g * roh[(k + i - 7 + N) % N][c], 0) / summe);
  for (let k = 0; k < N; k++) hz[k * 4 + 3] = 255;
  const horizont = new DataTexture(hz, N, 1, RGBAFormat, UnsignedByteType);
  horizont.wrapS = RepeatWrapping; horizont.magFilter = horizont.minFilter = LinearFilter; horizont.needsUpdate = true; z.texturen.push(horizont);
  U.horizont.value = horizont;

  // Umgebungslicht aus dem HDR (vorgefiltert), sonst ein schlichtes Himmel-Boden-Licht
  let umgebung = null;
  if (umgebungRoh) try {
    const hdr = new HDRLoader().parse(umgebungRoh), t = new DataTexture(hdr.data, hdr.width, hdr.height, RGBAFormat, hdr.type);
    t.mapping = EquirectangularReflectionMapping; t.colorSpace = NoColorSpace; t.magFilter = t.minFilter = LinearFilter; t.flipY = true; t.needsUpdate = true;
    const pm = new PMREMGenerator(w4); umgebung = pm.fromEquirectangular(t).texture; pm.dispose(); t.dispose();
    z.bytes += 256 * 256 * 6 * 8 * 1.5;
  } catch (e) { console.warn('Parcours: Umgebungslicht fehlt. ' + e.message); z.fehlt.push('umgebung.hdr'); }
  else z.fehlt.push('umgebung.hdr');
  // Ohne Himmel, Umgebungslicht oder mit vielen fehlenden Bildern wäre die neue Optik grau und flach: dann lieber die alte (game.js fängt den Fehler und baut sie, Prüfung P7)
  if (!info || !himmelBild || !umgebung || z.fehlt.length > 3) {
    for (const t of z.texturen) t.dispose();
    umgebung?.dispose();
    throw Error('Dateien fehlen: ' + [!info && 'himmel.json', ...z.fehlt].filter(Boolean).join(', '));
  }

  // 3. Materialien. Maßstab = Meter je Bildwiederholung
  const std = (opt, satzT, extra = {}) => {
    const m = new MeshStandardMaterial({ vertexColors: true, ...opt });
    if (satzT) { if (satzT.f) m.map = satzT.f; if (satzT.n) m.normalMap = satzT.n; if (satzT.orm) { m.roughnessMap = satzT.orm; if (opt.metalness) m.metalnessMap = satzT.orm; } }
    return anpassen(m, extra);
  };
    const M = {
    gras: std({ roughness: 1, metalness: 0 }, T.gras, { makro: 0.35 }),
    beton: std({ roughness: 1, metalness: 0, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }, T.beton, { makro: 0.3, fugen: 4.5, nass: 0.9 }),
    asphalt: std({ roughness: 1, metalness: 0, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 }, T.asphalt, { makro: 0.25 }),
    farbe: std({ roughness: 0.62, metalness: 0, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6 }, { n: T.asphalt.n }),
    blech: std({ roughness: 1, metalness: 0.15 }, T.blech, { hoehenAO: 0.55 }),
    dach: std({ roughness: 1, metalness: 0.4 }, T.blech),
    container: std({ roughness: 1, metalness: 0.1 }, T.container, { hoehenAO: 0.55 }),
    rolltor: std({ roughness: 1, metalness: 0.15, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 }, T.rolltor, { hoehenAO: 0.6 }),
    betonwand: std({ roughness: 1, metalness: 0 }, T.betonwand, { hoehenAO: 0.5 }),
    holz: std({ roughness: 1, metalness: 0 }, T.holz, { hoehenAO: 0.6 }),
    stahl: std({ roughness: 1, metalness: 0.3 }, T.stahl, { hoehenAO: 0.6 }),
    lack: std({ roughness: 0.5, metalness: 0.05 }, null, { hoehenAO: 0.6 }),
    schwarz: std({ roughness: 0.55, metalness: 0.1, color: 0xffffff }, { n: T.stahl.n }, { hoehenAO: 0.7 }),
    metall: std({ roughness: 0.32, metalness: 1 }, null),
    sitz: std({ roughness: 0.42, metalness: 0 }, null, { hoehenAO: 0.6 }),
    glas: std({ roughness: 0.18, metalness: 0.15, emissive: 0xffffff, emissiveIntensity: 1.6 }, null),
    kulisse: std({ roughness: 0.9, metalness: 0, emissive: 0xffffff, emissiveIntensity: 1.3 }, null),
    polster: std({ roughness: 0.62, metalness: 0 }, null, { hoehenAO: 0.6 }),
    banner: std({ roughness: 0.7, metalness: 0, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 }, null),
    fahne: std({ roughness: 0.75, metalness: 0 }, null, { welle: true }),
    zaun: std({ roughness: 0.55, metalness: 0.6, alphaTest: 0.5, alphaToCoverage: true, side: DoubleSide }, null),
    // Lichtflecken (Tunnel-LEDs, Strahler an den Hallen): Verlauf in den Eckfarben, addiert, ohne Tonung und Nebel
    licht: new MeshBasicMaterial({ vertexColors: true, transparent: true, blending: AdditiveBlending, depthWrite: false, toneMapped: false, fog: false, side: DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8 }),
    warn: std({ roughness: 0.55, metalness: 0.1 }, null, { hoehenAO: 0.6 }),
    schrift: std({ roughness: 0.6, metalness: 0, alphaTest: 0.5, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6 }, null),
    baum: std({ roughness: 0.85, metalness: 0, alphaTest: 0.45, alphaToCoverage: true, map: baumBild }, null),
    led: new MeshBasicMaterial({ vertexColors: true, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6 }),
    schild: new MeshBasicMaterial({ toneMapped: false }),
    strahler: new MeshBasicMaterial({ toneMapped: false, color: new Color(1.6, 1.5, 1.35) }),
    uhrStart: new MeshBasicMaterial({ toneMapped: false }),
    uhrZiel: new MeshBasicMaterial({ toneMapped: false })
  };
  M.dach.map = T.blech.f; M.dach.normalMap = T.blech.n;
  M.led.onBeforeCompile = anpassen(new MeshBasicMaterial()).onBeforeCompile; M.led.customProgramCacheKey = () => 'parcours-led';
  for (const k of ['schild', 'uhrStart', 'uhrZiel', 'strahler']) { M[k].onBeforeCompile = M.led.onBeforeCompile; M[k].customProgramCacheKey = M.led.customProgramCacheKey; }
  for (const m of [M.blech, M.dach, M.container, M.rolltor, M.stahl, M.betonwand]) m.normalScale.set(1, 1);
  M.gras.normalScale.set(0.7, 0.7); M.asphalt.normalScale.set(0.9, 0.9);
  // Bilder aus der Leinwand
  const L = {
    schilder: leinwandBild(torSchilder(), z, { wiederholen: false }), banner: leinwandBild(banner(), z), fahne: leinwandBild(fahne(), z, { wiederholen: false }),
    warn: leinwandBild(warnstreifen(), z), fenster: leinwandBild(fenster(false), z), fensterLicht: leinwandBild(fenster(true), z),
    fassade: leinwandBild(fassade(false), z), fassadeLicht: leinwandBild(fassade(true), z), polster: leinwandBild(polster(), z), schrift: leinwandBild(schriftzuege(), z, { wiederholen: false }),
    zaun: leinwandBild(zaunBild(), z), strahler: leinwandBild(strahlerBild(), z, { wiederholen: false })
  };
  M.zaun.map = L.zaun; M.strahler.map = L.strahler;
  M.schild.map = L.schilder; M.banner.map = L.banner; M.fahne.map = L.fahne; M.warn.map = L.warn; M.glas.map = L.fenster; M.glas.emissiveMap = L.fensterLicht;
  M.kulisse.map = L.fassade; M.kulisse.emissiveMap = L.fassadeLicht; M.polster.map = L.polster; M.schrift.map = L.schrift;
  const uhren = {
    start: { c: leinwand(1024, 256, anzeige('START', 'ZEITPARCOURS', true)), text: 'START|' }, ziel: { c: leinwand(1024, 256, anzeige('ZIEL', 'ZEITPARCOURS', false)), text: 'ZIEL|' }
  };
  for (const [k, u] of Object.entries(uhren)) { u.t = leinwandBild(u.c, z, { wiederholen: false }); M[k === 'start' ? 'uhrStart' : 'uhrZiel'].map = u.t; }

  // Töpfe (je Material ein Mesh). Maßstab in Metern je Bild
  const toepfe = {
    gras: new Topf(7), beton: new Topf(4.5), asphalt: new Topf(6), farbe: new Topf(6), blech: new Topf(2.4), dach: new Topf(3), container: new Topf(2.6),
    rolltor: new Topf(1), betonwand: new Topf(2.7), stahl: new Topf(1.6), holz: new Topf(1.5), lack: new Topf(1), schwarz: new Topf(1.5), metall: new Topf(1), sitz: new Topf(1),
    glas: new Topf(1), kulisse: new Topf(12), polster: new Topf(1), banner: new Topf(1), fahne: new Topf(1), warn: new Topf(1.2), schrift: new Topf(1),
    baum: new Topf(1), zaun: new Topf(1), led: new Topf(1), schild: new Topf(1), strahler: new Topf(1), uhrStart: new Topf(1), uhrZiel: new Topf(1), torLed: new Topf(1),
    torGlimmen: new Topf(1), licht: new Topf(1)
  };
  const weiss = farbe(0xffffff);

  // 4. Aus der Mitschrift bauen
  const ao = { punkte: [], baeume: [] };                     // Grundrisse für die Bodenverschattung
  const linie = [];                                          // Mittellinie der Strecke (aus den Streifen der Fahrbahn)
  let halle = -1, pfeiler = 0;
  const hallen = [
    { blech: 0x8d969b, akzent: 0xd8562a }, { blech: 0x3a4248, akzent: 0xe0ff44 }, { blech: 0xb9b3a5, akzent: 0xd8562a },
    { blech: 0x5a6d7c, akzent: 0xf0ede6 }, { blech: 0x7b4a36, akzent: 0xf0ede6 }, { blech: 0x9aa49b, akzent: 0xd8562a }
  ];
  const hallenDaten = [];
  // Containerfarben: kräftig wie bisher, aber in echten Containertönen
  const containerFarbe = { 0x068489: 0x2d6f66, 0xf65832: 0xb0482a, 0x405579: 0x3c5878, 0x266682: 0x285c86, 0x238692: 0x2a7473, 0xf37f31: 0xc0662c };
  const R = zufall(4711);
  const pts = (x, z0, w, t, s) => H4(x, z0, w, t, s);
  for (const [art, a] of liste) {
    if (art === 'floor') {
      const [ecken, y, mat] = a;
      if (mat === 'grass') toepfe.gras.flaeche(ecken, y, new Color(0.55, 1, 0.62));
      else toepfe.beton.flaeche(ecken, y, weiss);
      continue;
    }
    if (art === 'tree') { baum(toepfe.baum, a, R); ao.baeume.push(a); continue; }
    if (art === 'strip') {
      const [p0, p1, w, , mat] = a;
      if (mat === 'pavement' && w === 18) { if (!linie.length || linie.at(-1)[0] !== p0[0] || linie.at(-1)[1] !== p0[1]) linie.push(p0); linie.push(p1); }
      continue;                                              // Markierungen baut strecke() neu, mit runden Ecken
    }
    if (art === 'quad') { schildBauen(a); continue; }
    if (art === 'add') continue;                             // Torschild: kommt mit dem Schild (quad) davor
    const [x, y, zz, w, h, t, f, name = '', mat = 'flat', s = 0] = a;
    // Häuser am Rand haben schon im alten Parcours keine Kollision (ohne Namen). Einige standen innerhalb des Kartenrands, man flog durch sie hindurch.
    // Jetzt stehen alle jenseits des Rands (vom Mittelpunkt aus nach außen geschoben): sichtbar = Aufprall, die Kollisionswelt bleibt, wie sie war
    if (mat === 'wall1') { const [hx, hz] = hinterDenRand(x, zz, w / 2, t / 2); kulisse(hx, y, hz, w, h, t, s); continue; }
    if (y < 0.3) ao.punkte.push(pts(x, zz, w, t, s));
    if (name === 'Halle' && mat === 'slab') { halle++; hallenBauen(halle, x, zz, w, h, t); continue; }
    // Dach: Kante als helles Attikablech mit dunkler Fuge unten (die Dachplatte steht 0,3 m über, das ist die Attika)
    if (name === 'Dach') { kasten(x, y, zz, w, h, t, s, k => k === 'oben' ? { topf: toepfe.dach, f: farbe(0x5d6064) } : k === 'unten' ? { topf: toepfe.lack, f: farbe(0x2a2d30) } : [{ bis: y + 0.08, topf: toepfe.lack, f: farbe(0x2b2e31) }, { bis: y + h, topf: toepfe.metall, f: farbe(0x9ea3a6) }]); continue; }
    if (name === 'Halle' && mat === 'wall2') { fensterband(x, y, zz, w, h, t, s); continue; }
    if (name === 'Halle') { const hf = hallen[halle] ?? hallen[0]; kasten(x, y, zz, w, h, t, s, () => ({ topf: toepfe.lack, f: farbe(hf.akzent, 0.85) })); continue; }
    if (name === 'Pfeiler') { kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : { topf: toepfe.stahl, f: farbe(0x3b4146) }); if (++pfeiler % 2) strahler(x, zz, h); continue; }
    if (name === 'Container') { containerTeil(x, y, zz, w, h, t, f, s); continue; }
    if (name === 'Poller') { kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : { topf: toepfe.stahl, f: farbe(0x2c3135) }); continue; }
    // Leuchtring der Poller: früher 2 cm breiter als der Poller und ohne Kollision, jetzt nur 0,5 cm darüber (sichtbar = Aufprall)
    if (!name && w === 0.46 && h === 0.25) { kasten(x, y, zz, 0.43, h, 0.43, s, k => k === 'unten' ? { topf: toepfe.stahl, f: farbe(0x2c3135) } : k === 'oben' ? { topf: toepfe.stahl, f: farbe(0x34393d) } : { topf: toepfe.led, f: new Color(1, 0.82, 0.55) }); continue; }
    if (name === 'Br\xFCcke') { kasten(x, y, zz, w, h, t, s, k => k === 'b+' || k === 'b-' ? [{ bis: y + 0.12, topf: toepfe.stahl, f: farbe(0x34393d) }, { bis: y + h - 0.12, topf: toepfe.banner, f: weiss, uv: [0, 0, w / 22, 1] }, { bis: y + h, topf: toepfe.stahl, f: farbe(0x34393d) }] : { topf: toepfe.betonwand, f: farbe(0xd2cec6) }); continue; }
    if (name === 'Tunnelwand') { kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : { topf: toepfe.betonwand, f: farbe(0xe2ded6) }); continue; }
    if (name === 'Querbalken') { kasten(x, y, zz, w, h, t, s, () => ({ topf: toepfe.warn, f: weiss })); continue; }
    if (!name && f === 0x35dce2) { tunnelLicht(x, y, zz, h, t); continue; }
    if (name === 'Slalompylon') { const orange = f !== 0xf5f2e7; faskasten(x, y, zz, w, h, t, s, 0.065, toepfe.polster, orange ? farbe(0xe8622c) : farbe(0xf2f0ea)); continue; }
    if (name === 'Mast') { kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : { topf: toepfe.stahl, f: farbe(0x2d3236) }); continue; }
    if (name === 'Fahne') { fahneTeil(x, y, zz, w, h, t, f, s); continue; }
    if (name === 'Trib\xFCne') { tribuene(x, y, zz, w, h, t, f, s); continue; }
    if (name === 'Torrahmen') { torTeil(x, y, zz, w, h, t, f, mat, s); continue; }
    kasten(x, y, zz, w, h, t, s, () => ({ topf: toepfe.lack, f: farbe(f) }));       // Übriges wie bisher als lackierter Kasten
  }
  strecke(linie);
  torLeuchten();
  zaunUndMasten();
  bodenVerschattung();

  // ---- Teile

  function hallenBauen(nr, x, zz, w, h, t) {
    const hf = hallen[nr] ?? hallen[0], sockel = 1.1;
    hallenDaten.push({ x, z: zz, w, h, t });
    kasten(x, 0, zz, w, h, t, 0, k => k === 'oben' || k === 'unten' ? null : [{ bis: sockel, topf: toepfe.betonwand, f: farbe(0xd0ccc4) }, { bis: h, topf: toepfe.blech, f: farbe(hf.blech) }]);
    // Rolltore und Schriftzug an den Stirnseiten (b±), flach auf der Wand
    for (const seite of [1, -1]) {
      const zw = zz + seite * (t / 2 + 0.03), breite = w, tore2 = Math.max(1, Math.min(6, Math.floor(breite / 24)));
      for (let k = 0; k < tore2; k++) {
        const mx = x - breite / 2 + breite * (k + 0.5) / tore2, b2 = Math.min(6, breite * 0.3), hoehe = Math.min(5.6, h * 0.42);
        const e = seite > 0 ? [[mx - b2 / 2, 0.02, zw], [mx + b2 / 2, 0.02, zw], [mx + b2 / 2, hoehe, zw], [mx - b2 / 2, hoehe, zw]] : [[mx + b2 / 2, 0.02, zw], [mx - b2 / 2, 0.02, zw], [mx - b2 / 2, hoehe, zw], [mx + b2 / 2, hoehe, zw]];
        toepfe.rolltor.viereck(e, [[0, 0], [b2 / 3, 0], [b2 / 3, hoehe / 3], [0, hoehe / 3]], farbe(nr % 2 ? 0x9fa6aa : 0x6f7a80), { n: [0, 0, seite] });
      }
      const sb = Math.min(14, breite * 0.5), sh = sb / 4, sy = Math.min(h - sh - 0.6, h * 0.42 + 1.2);
      if (sy > 2) {
        const cell = nr, u0 = cell % 2 * 0.5, v1 = 1 - Math.floor(cell / 2) * 0.25, e = seite > 0 ? [[x - sb / 2, sy, zw + 0.02], [x + sb / 2, sy, zw + 0.02], [x + sb / 2, sy + sh, zw + 0.02], [x - sb / 2, sy + sh, zw + 0.02]] : [[x + sb / 2, sy, zw - 0.02], [x - sb / 2, sy, zw - 0.02], [x - sb / 2, sy + sh, zw - 0.02], [x + sb / 2, sy + sh, zw - 0.02]];
        toepfe.schrift.viereck(e, [[u0, v1 - 0.25], [u0 + 0.5, v1 - 0.25], [u0 + 0.5, v1], [u0, v1]], weiss, { n: [0, 0, seite], roh: true });
      }
    }
  }
  function fensterband(x, y, zz, w, h, t, s) {
    // Glas nur nach außen (die Innenseite steckt in der Halle), Brüstung und Sturz aus Stahl
    const h8 = hallenDaten.at(-1), aussen = h8 && x > h8.x ? 'a+' : 'a-';
    kasten(x, y, zz, w, h, t, s, k => k === aussen ? { topf: toepfe.glas, f: weiss, uv: [0, 0, t / 6, h / 3] } : k === 'oben' || k === 'unten' || k[0] === 'b' ? { topf: toepfe.stahl, f: farbe(0x3d4348) } : null);
  }
  function tunnelLicht(x, y, zz, h, t) {
    // LED-Leiste der Tunnelwand: bisher ein Kasten 12,5 cm vor der Wand, jetzt flach auf der Wand (Innenseite bei ±7,15 m)
    const mitteX = x > 100 ? 218 : 0, seite = Math.sign(x - mitteX), wx = x + seite * 0.04, n = [-seite, 0, 0];
    const e = seite > 0 ? [[wx, y, zz - t / 2], [wx, y, zz + t / 2], [wx, y + h, zz + t / 2], [wx, y + h, zz - t / 2]] : [[wx, y, zz + t / 2], [wx, y, zz - t / 2], [wx, y + h, zz - t / 2], [wx, y + h, zz + t / 2]];
    toepfe.led.viereck(e, [[0, 0], [1, 0], [1, 1], [0, 1]], new Color(0.25, 0.9, 1), { n, roh: true });
    // Schein der Leiste: auf der Wand darüber und darunter, auf dem Boden von der Wand bis zur Tunnelmitte, an den Enden weich auslaufend.
    // Nur Licht (addiert, ohne Kollision), der Tunnelboden lag vorher im Schatten der Brücke fast schwarz (Prüfung P2)
    // Der Lichttopf zeichnet beide Seiten, die Drehrichtung der Ecken ist hier gleich
    const L = (k, a) => new Color(0.32, 0.78, 1).multiplyScalar(k * a), z0 = zz - t / 2, z1 = zz + t / 2, rand = Math.min(1.6, t / 4), uv = [[0, 0], [1, 0], [1, 1], [0, 1]];
    const abschnitte = [[z0, 0.25], [z0 + rand, 1], [z1 - rand, 1], [z1, 0.25]], xw = x + seite * 0.05, xm = xw - seite * 3.4;
    for (let i = 0; i < 3; i++) {
      const [za, ka] = abschnitte[i], [zb, kb] = abschnitte[i + 1];
      // Wand: über der Leiste (bis 1,5 m höher) und darunter (bis zum Boden)
      for (const [ya, yb, sa, sb] of [[y + h, y + h + 1.5, 1, 0], [0.05, y, 0.25, 1]])
        toepfe.licht.viereck([[wx, ya, za], [wx, ya, zb], [wx, yb, zb], [wx, yb, za]], uv, [L(ka, 0.05 * sa), L(kb, 0.05 * sa), L(kb, 0.05 * sb), L(ka, 0.05 * sb)], { n, roh: true });
      // Boden: von der Wand (hell) bis zur Mitte des Tunnels, wo sich die Scheine beider Seiten treffen
      // Beide Seiten enden genau in der Mitte mit gleicher Stärke, sonst bleibt dort eine dunkle Naht
      for (const [xa, xb, sa, sb] of [[xw, xm, 0.045, 0.024], [xm, mitteX, 0.024, 0.014]])
        toepfe.licht.viereck([[xa, 0.02, za], [xa, 0.02, zb], [xb, 0.02, zb], [xb, 0.02, za]], uv, [L(ka, sa), L(kb, sa), L(kb, sb), L(ka, sb)], { n: [0, 1, 0], roh: true });
    }
  }
  function strahler(x, zz, h) {
    // Flachstrahler oben an jeder zweiten Hallenstütze, 1 cm vor der Außenseite der Stütze (Kasten der Kollision 0,84 × 1 m), dazu ein warmer Lichtfleck
    // auf dem Boden davor. Ersetzt die Lichtmasten aus dem Auftrag: freistehende Masten wären neue Hindernisse (Kollisionsliste muss gleich bleiben)
    const h8 = hallenDaten.at(-1); if (!h8) return;
    const aussen = Math.sign(x - h8.x) || 1, fx = x + aussen * 0.43, y0 = h - 1.6, n = [aussen, 0, 0];
    const e = aussen > 0 ? [[fx, y0, zz + 0.4], [fx, y0, zz - 0.4], [fx, y0 + 0.4, zz - 0.4], [fx, y0 + 0.4, zz + 0.4]] : [[fx, y0, zz - 0.4], [fx, y0, zz + 0.4], [fx, y0 + 0.4, zz + 0.4], [fx, y0 + 0.4, zz - 0.4]];
    toepfe.strahler.viereck(e, [[0, 0], [1, 0], [1, 1], [0, 1]], weiss, { n, roh: true });
    const warm = k => new Color(1, 0.72, 0.42).multiplyScalar(k), mx = x + aussen * 5.5, ring = 10;
    for (let k = 0; k < ring; k++) {
      const a = k / ring * 2 * Math.PI, b = (k + 1) / ring * 2 * Math.PI, P = w => [mx + Math.cos(w) * 6.5, 0.025, zz + Math.sin(w) * 4.2];
      toepfe.licht.viereck([[mx, 0.025, zz], P(b), P(a), [mx, 0.025, zz]], [[0, 0], [1, 0], [1, 1], [0, 1]], [warm(0.03), warm(0), warm(0), warm(0.03)], { n: [0, 1, 0], roh: true });
    }
  }
  function faskasten(x, y, z, w, h, t, s, c, topf, f) {
    // Kasten mit abgeschrägten Kanten (Fase c) innerhalb des Kastens der Kollision: Achteck im Grundriss, oben und unten um c eingezogen.
    // Jede Ecke des Kastens hat eine sichtbare Ecke im Abstand c·√2 (bei 6,5 cm also 9,2 cm). Übereinander gestapelt gibt das die Fugen zwischen den Polstern
    const co = Math.cos(s), si = Math.sin(s), P = (i, j, yy) => [x + i * co - j * si, yy, z + i * si + j * co];
    const achteck = (W, T, d) => [[W, -T + d], [W, T - d], [W - d, T], [-W + d, T], [-W, T - d], [-W, -T + d], [-W + d, -T], [W - d, -T]];
    const mitte = achteck(w / 2, t / 2, c), innen = achteck(w / 2 - c, t / 2 - c, c);
    const lagen = [[innen, y, 0], [mitte, y + c, 0.035], [mitte, y + h - c, 0.965], [innen, y + h, 1]];
    // u: Hauptflächen von 0,04 bis 0,96, Fasen am Rand des Polsterbilds (dort ist die Naht)
    const uLauf = k => k % 2 ? [0.985, 1] : [0.04, 0.96];
    for (let L = 0; L < 3; L++) {
      const [ra, ya, va] = lagen[L], [rb, yb, vb] = lagen[L + 1];
      for (let k = 0; k < 8; k++) {
        const k2 = (k + 1) % 8, [u0, u1] = uLauf(k);
        topf.viereck([P(...ra[k2], ya), P(...ra[k], ya), P(...rb[k], yb), P(...rb[k2], yb)], [[u0, va], [u1, va], [u1, vb], [u0, vb]], f, { roh: true });
      }
    }
    topf.flaeche(innen.map(([i, j]) => { const p = P(i, j, 0); return [p[0], p[2]]; }), y + h, f);
  }
  function sitz(x, y, zz, w, h, t, s, c) {
    // Sitzschale im Kasten der Kollision (0,82 × 0,52 × 0,86, Tribüne steigt nach −x): dunkler Fuß, Schale bis 0,44 m, Lehne hinten bis zur vollen Höhe.
    // Unsichtbar bleiben 8 cm über der Sitzfläche; vorher war die Schale 0,26 m hoch und darüber 26 cm unsichtbar (Prüfung P4). Armlehnen bis oben
    // (erster Versuch) ließen die Sitze wie Kisten aussehen
    const b = t * 0.94, f = k => k === 'unten' ? null : { topf: toepfe.sitz, f: c }, f2 = k => k === 'unten' ? null : { topf: toepfe.sitz, f: c.clone().multiplyScalar(0.45) };
    kasten(x - 0.03, y, zz, w - 0.06, 0.34, b - 0.04, s, f2);                                       // Fuß, vorn 6 cm und seitlich 2 cm eingerückt
    kasten(x, y + 0.34, zz, w, 0.1, b, s, f);                                                       // Schale
    kasten(x - w / 2 + 0.06, y + 0.44, zz, 0.12, h - 0.44, b, s, f);                                // Lehne
  }
  function zaunUndMasten() {
    // Hinter dem Kartenrand (ohne Kollision, wie die Häuser): Bauzaun 1 m jenseits des Rands, damit man sieht, wo das Fluggebiet endet, und an den Ecken und
    // Seiten Flutlichtmasten mit leuchtenden Köpfen. Beides steht außerhalb der erreichbaren Fläche (clearance < 0)
    const [cx, cz] = welt.center, [bx, bz] = welt.bounds, x0 = cx - bx - 1, x1 = cx + bx + 1, z0 = cz - bz - 1, z1 = cz + bz + 1;
    const fuss = farbe(0x8f8b84), stuetze = farbe(0x8d9396);
    for (const [ax, az, ex, ez] of [[x0, z0, x1, z0], [x1, z0, x1, z1], [x1, z1, x0, z1], [x0, z1, x0, z0]]) {
      const l = Math.hypot(ex - ax, ez - az), n = Math.round(l / 3.5), dx = (ex - ax) / n, dz = (ez - az) / n, s = Math.atan2(dz, dx);
      for (let i = 0; i < n; i++) {
        const px = ax + dx * i, pz = az + dz * i, qx = px + dx, qz = pz + dz;
        toepfe.zaun.viereck([[px, 0.18, pz], [qx, 0.18, qz], [qx, 2.18, qz], [px, 2.18, pz]], [[0, 0], [1, 0], [1, 1], [0, 1]], weiss, { roh: true });
        kasten(px, 0, pz, 0.7, 0.16, 0.22, s, k => k === 'unten' ? null : { topf: toepfe.lack, f: fuss });
      }
    }
    // Flutlichtmasten: 32 m, Kopf mit 4 × 2 Strahlern zur Mitte gedreht
    const mx = [x0 - 6, cx, x1 + 6], mz = [z0 - 6, cz, z1 + 6];
    for (const px of mx) for (const pz of mz) {
      if (px === cx && pz === cz) continue;
      const s = Math.atan2(cz - pz, cx - px), hoehe = 32;
      kasten(px, 0, pz, 0.9, 1.2, 0.9, s, k => k === 'unten' ? null : { topf: toepfe.betonwand, f: farbe(0xc9c5bd) });
      kasten(px, 1.2, pz, 0.45, hoehe - 1.2, 0.45, s, k => k === 'unten' ? null : { topf: toepfe.stahl, f: stuetze });
      kasten(px, hoehe, pz, 4.6, 0.25, 0.5, s + Math.PI / 2, k => k === 'unten' ? null : { topf: toepfe.stahl, f: stuetze });
      // Kopf: Rückseite dunkel, Vorderseite (zur Mitte) leuchtet, leicht nach unten geneigt
      const vx = Math.cos(s), vz = Math.sin(s), qx = -vz, qz = vx, kopf = (q, yy, v) => [px + qx * q + vx * v, yy, pz + qz * q + vz * v];
      const e = [kopf(2.2, hoehe + 0.3, 0.35), kopf(-2.2, hoehe + 0.3, 0.35), kopf(-2.2, hoehe + 2.4, 0.15), kopf(2.2, hoehe + 2.4, 0.15)];
      toepfe.strahler.viereck(e, [[0, 0], [1, 0], [1, 1], [0, 1]], weiss, { roh: true });
      toepfe.schwarz.viereck([e[1], e[0], e[3], e[2]].map(p => [p[0] - vx * 0.12, p[1], p[2] - vz * 0.12]), [[0, 0], [1, 0], [1, 1], [0, 1]], farbe(0x1c1f21), { roh: true });
    }
  }
  function containerTeil(x, y, zz, w, h, t, f, s) {
    const c = farbe(containerFarbe[f] ?? f);
    if (w === 12) kasten(x, y, zz, w, h, t + 0.06, s, k => k === 'oben' || k === 'unten' ? null : { topf: toepfe.container, f: c });
    else if (w > 12) kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : { topf: k === 'oben' ? toepfe.container : toepfe.stahl, f: k === 'oben' ? c.clone().multiplyScalar(0.8) : c.clone().multiplyScalar(0.7) });
    // Rippen (0,105 m) zeigt das Bild der Containerwand, die Kollision bleibt
  }
  function fahneTeil(x, y, zz, w, h, t, f, s) {
    // Tuch (1,68 × 5 m) und die drei Riegel (1,74 × 0,72 m, je 3 cm breiter und 2 cm dicker) zeigen dasselbe Bild: eine Fahne mit Farbstreifen.
    // Alle Flächen fein unterteilt und mit dem Abstand vom Mast (Attribut welle), der Shader lässt Tuch und Riegel gemeinsam wehen (Prüfung P2: starre Tafeln)
    const k = x < 0 ? 0 : 0.5, tuch = h === 5, sp = 8, zl = tuch ? 16 : 2, topf = toepfe.fahne;
    const v = yy => (yy - 5) / 5, uKante = [k + 0.12, tuch ? v(6.3) : v(y + h / 2)];          // Ränder: Farbe des Tuchs zwischen den Streifen bzw. des Streifens
    const xs = Array.from({ length: sp + 1 }, (_, i) => x - w / 2 + w * i / sp), ys = Array.from({ length: zl + 1 }, (_, j) => y + h * j / zl);
    const viereck = (e, uv, n) => topf.viereck(e, uv, weiss, { n, roh: true, extra: { welle: e.map(p => p[0] - x) } });
    for (const q of [1, -1]) {
      const zq = zz + q * t / 2;
      for (let i = 0; i < sp; i++) for (let j = 0; j < zl; j++) {
        const [xa, xb] = q > 0 ? [xs[i], xs[i + 1]] : [xs[i + 1], xs[i]], u = xx => k + 0.5 * (q > 0 ? xx - xs[0] : xs[sp] - xx) / w;
        viereck([[xa, ys[j], zq], [xb, ys[j], zq], [xb, ys[j + 1], zq], [xa, ys[j + 1], zq]], [[u(xa), v(ys[j])], [u(xb), v(ys[j])], [u(xb), v(ys[j + 1])], [u(xa), v(ys[j + 1])]], [0, 0, q]);
      }
    }
    const kante = [uKante, uKante, uKante, uKante];
    for (let j = 0; j < zl; j++) for (const q of [1, -1]) {                                       // Außenkanten links und rechts
      const xq = x + q * w / 2, a = zz + q * t / 2, b = zz - q * t / 2;
      viereck([[xq, ys[j], a], [xq, ys[j], b], [xq, ys[j + 1], b], [xq, ys[j + 1], a]], kante, [q, 0, 0]);
    }
    for (let i = 0; i < sp; i++) for (const [yy, q] of [[y + h, 1], [y, -1]]) {                   // oben und unten
      const [xa, xb] = q > 0 ? [xs[i], xs[i + 1]] : [xs[i + 1], xs[i]];
      viereck([[xa, yy, zz + t / 2], [xb, yy, zz + t / 2], [xb, yy, zz - t / 2], [xa, yy, zz - t / 2]], kante, [0, q, 0]);
    }
  }
  function tribuene(x, y, zz, w, h, t, f, s) {
    if (w === 1.65) {
      // Stufe aus Sichtbeton, oben Bohlen aus Holz, vorn an der untersten die Bande
      const beton = { topf: toepfe.betonwand, f: farbe(0xd8d4cc) };
      kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : k === 'oben' ? { topf: toepfe.holz, f: farbe(0xd6cfc4, 1.8) } : k === 'a+' && h < 1.5 ? [{ bis: 0.05, ...beton }, { bis: 0.95, topf: toepfe.banner, f: weiss, uv: [0, 0, t / 14, 1] }, { bis: h, ...beton }] : beton);
      return;
    }
    sitz(x, y, zz, w, h, t, s, f === 0x35dce2 ? farbe(0x1f8fa6) : farbe(0xdfe3e4));
  }
  function torTeil(x, y, zz, w, h, t, f, mat, s) {
    if (mat.startsWith('rim')) {
      // LED-Profil: uv in Metern ab der Flächenecke, groesse = Fläche, daraus rechnet der Shader den Abstand zum Rand (Gehäuse dunkel, Kern hell)
      const nr = +mat.slice(3), topf = toepfe.torLed, vorher = topf.zahl, groessen = [];
      kasten(x, y, zz, w, h, t, s, k => { const g = k[0] === 'a' ? [t, h] : k[0] === 'b' ? [w, h] : [w, t]; groessen.push(g); return { topf, f: weiss, uv: [0, 0, g[0], g[1]] }; });
      (topf.extra.tor ??= []).push(...Array(topf.zahl - vorher).fill(nr));
      (topf.extra.groesse ??= []).push(...groessen.flatMap(g => [...g, ...g, ...g, ...g]));
      return;
    }
    if (mat === 'hazard') { kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : k === 'oben' ? { topf: toepfe.schwarz, f: farbe(0x1a1c1e) } : { topf: toepfe.warn, f: weiss }); return; }
    if (h === 0.23) { kasten(x, y, zz, w, h, t, s, () => ({ topf: toepfe.metall, f: farbe(0xb9bec2) })); return; }    // Schellen
    if (h === 0.38) { kasten(x, y, zz, w, h, t, s, () => ({ topf: toepfe.lack, f: f === 0xf5f2e7 ? farbe(0xf2f2ee) : farbe(0x111315) })); return; }   // Zielflagge
    kasten(x, y, zz, w, h, t, s, k => k === 'unten' && y < 0.1 ? null : { topf: toepfe.schwarz, f: farbe(0x16181a) });
  }
  function schildBauen([name, p0, p1, p2, p3]) {
    // Torschild (Kollision R × 0,14 von T bis T + 1,65): schwarzer Kasten, vorn und hinten die LED-Tafel
    const mx = (p0[0] + p1[0]) / 2, mz = (p0[2] + p1[2]) / 2, breite = Math.hypot(p1[0] - p0[0], p1[2] - p0[2]), s = Math.atan2(p1[2] - p0[2], p1[0] - p0[0]);
    const T0 = p0[1], hoehe = p3[1] - p0[1];
    let topf = toepfe.schild, uv = [0, 0, 1, 1];
    if (name === 'startSign') topf = toepfe.uhrStart; else if (name === 'endSign') topf = toepfe.uhrZiel;
    else { const p = +name.slice(6) - 1, u0 = p % 4 * 0.25, v1 = 1 - Math.floor(p / 4) * 0.125; uv = [u0 + 0.004, v1 - 0.125 + 0.006, u0 + 0.25 - 0.004, v1 - 0.006]; }
    kasten(mx, T0, mz, breite, hoehe, 0.14, s, k => k[0] === 'b' ? { topf, f: weiss, uv } : { topf: toepfe.schwarz, f: farbe(0x101214) });
  }
  function hinterDenRand(x, zz, hw, ht) {
    const [cx, cz] = welt.center, [bx, bz] = welt.bounds, rand = 6, l = Math.hypot(x - cx, zz - cz) || 1, dx = (x - cx) / l, dz = (zz - cz) / l;
    const draussen = t => { const px = x + dx * t, pz = zz + dz * t; return Math.abs(px - cx) - hw > bx + rand || Math.abs(pz - cz) - ht > bz + rand; };
    let t = 0; while (!draussen(t) && t < 400) t += 1;
    return [x + dx * t, zz + dz * t];
  }
  function kulisse(x, y, zz, w, h, t, s) {
    const c = farbe([0xb9b0a0, 0x9a8f82, 0xa35a43, 0x8f969b, 0xc4b59c, 0x7d8a92, 0xb78b6a][Math.floor(R() * 7)]);
    kasten(x, y, zz, w, h, t, s, k => k === 'unten' ? null : k === 'oben' ? { topf: toepfe.lack, f: farbe(0x3e3f40) } : { topf: toepfe.kulisse, f: c });
  }
  function baum(topf, [x, zz, h, kiefer], r) {
    // Zwei gekreuzte Bilder aus dem Waldatlas (Kachel = Art * 2 + Ansicht), Rahmen 1,14 × Höhe, Fuß bei −0,07 × Höhe
    const art = kiefer ? Math.floor(r() * 2) : 2 + Math.floor(r() * 6), w0 = r() * Math.PI, rahmen = h * 1.14, y0 = -0.07 * h;
    for (let ansicht = 0; ansicht < 2; ansicht++) {
      const k = art * 2 + ansicht, u0 = k % 4 * 0.25, v1 = 1 - Math.floor(k / 4) * 0.25, w = w0 + ansicht * Math.PI / 2, dx = Math.cos(w) * rahmen / 2, dz = Math.sin(w) * rahmen / 2;
      const e = [[x - dx, y0, zz - dz], [x + dx, y0, zz + dz], [x + dx, y0 + rahmen, zz + dz], [x - dx, y0 + rahmen, zz - dz]];
      // Normale wie auf einer Kugel um die Krone: rundes Licht statt flacher Bilder
      const n = e.map(p => einheit([p[0] - x, (p[1] - h * 0.55) * 0.8 + h * 0.35, p[2] - zz]));
      const uv = [[u0 + 0.002, v1 - 0.25], [u0 + 0.248, v1 - 0.25], [u0 + 0.248, v1], [u0 + 0.002, v1]];
      topf.viereck(e, uv, weiss, { n, roh: true });
      topf.viereck([e[1], e[0], e[3], e[2]], [uv[1], uv[0], uv[3], uv[2]], weiss, { n: [n[1], n[0], n[3], n[2]], roh: true });
    }
  }
  function strecke(pkt) {
    if (pkt.length < 2) return;
    // Fahrbahn: Rechtecke je Abschnitt und runde Ecken (Scheiben), alles in Welt-uv, Überlappung fällt nicht auf
    const grau = new Color(1.35, 1.35, 1.35);
    for (let k = 1; k < pkt.length; k++) band(toepfe.asphalt, [pkt[k - 1], pkt[k]], 18, -0.008, grau);
    for (let k = 1; k < pkt.length - 1; k++) toepfe.asphalt.flaeche(Array.from({ length: 28 }, (_, i) => [pkt[k][0] + 9 * Math.cos(i / 28 * 2 * Math.PI), pkt[k][1] + 9 * Math.sin(i / 28 * 2 * Math.PI)]), -0.008, grau);
    // Randlinien weiß (± 8,6 m), LED-Streifen cyan gestrichelt (± 8,1 m) wie bisher
    for (const d of [-8.6, 8.6]) for (const teil of versetzt(pkt, d)) band(toepfe.farbe, teil, 0.2, 0.006, farbe(0xe9e7df));
    for (const d of [-8.1, 8.1]) for (const teil of versetzt(pkt, d)) band(toepfe.led, teil, 0.32, 0.01, new Color(0.2, 0.85, 1), [2, 2], true);
    // Pfeile in Flugrichtung alle 16 m in der Mitte
    for (let k = 1; k < pkt.length; k++) {
      const [ax, az] = pkt[k - 1], [bx, bz] = pkt[k], l = Math.hypot(bx - ax, bz - az); if (l < 12) continue;
      const dx = (bx - ax) / l, dz = (bz - az) / l, nx = dz, nz = -dx;
      for (let s = 8; s < l - 6; s += 16) for (const seite of [-1, 1]) {
        const P = (v, q) => [ax + dx * (s + v) + nx * q, az + dz * (s + v) + nz * q];
        const flaeche = [P(0, seite * 0.2), P(-1.6, seite * 2.0), P(-2.35, seite * 2.0), P(-0.75, seite * 0.2)];
        toepfe.farbe.flaeche(flaeche, 0.012, farbe(0xe0ff44, 0.8));
      }
    }
  }
  function bodenVerschattung() {
    // Dunkle Säume um alles, was auf dem Boden steht: Grundrisse in ein Bild, weichgezeichnet, als aoMap (zweite uv) auf Gras, Beton und Asphalt
    const N = 1024, X0 = -130, Z0 = -290, BX = 480, BZ = 640;
    const c = leinwand(N, N, (g) => {
      g.fillStyle = '#fff'; g.fillRect(0, 0, N, N); g.fillStyle = '#000';
      for (const p of ao.punkte) { g.beginPath(); p.forEach(([x, zz], k) => g[k ? 'lineTo' : 'moveTo']((x - X0) / BX * N, (zz - Z0) / BZ * N)); g.closePath(); g.fill(); }
      g.fillStyle = 'rgba(0,0,0,0.35)';
      for (const [x, zz, h] of ao.baeume) { g.beginPath(); g.arc((x - X0) / BX * N, (zz - Z0) / BZ * N, h * 0.22 / BX * N, 0, 2 * Math.PI); g.fill(); }
    });
    const roh = c.getContext('2d').getImageData(0, 0, N, N).data, a = new Float32Array(N * N), b = new Float32Array(N * N);
    for (let i = 0; i < N * N; i++) a[i] = roh[i * 4] / 255;
    const unschaerfe = (von, nach, r, quer) => {
      for (let j = 0; j < N; j++) {
        let summe = 0; const at = i => von[quer ? i * N + j : j * N + i];
        for (let i = -r; i <= r; i++) summe += at(Math.min(N - 1, Math.max(0, i)));
        for (let i = 0; i < N; i++) { nach[quer ? i * N + j : j * N + i] = summe / (2 * r + 1); summe += at(Math.min(N - 1, i + r + 1)) - at(Math.max(0, i - r)); }
      }
    };
    for (let k = 0; k < 3; k++) { unschaerfe(a, b, 3, false); unschaerfe(b, a, 3, true); }
    const daten = new Uint8Array(N * N);
    for (let i = 0; i < N * N; i++) daten[i] = Math.round(255 * (1 - 0.62 * (1 - a[i])));
    const t = new DataTexture(daten, N, N, RedFormat, UnsignedByteType);
    t.wrapS = t.wrapT = ClampToEdgeWrapping; t.magFilter = LinearFilter; t.minFilter = LinearMipmapLinearFilter; t.generateMipmaps = true; t.channel = 1; t.flipY = false; t.needsUpdate = true;
    z.texturen.push(t); z.bytes += N * N * 4 / 3;
    for (const k of ['gras', 'beton', 'asphalt', 'farbe']) {
      const tp = toepfe[k], uv1 = [];
      for (let i = 0; i < tp.zahl; i++) uv1.push((tp.p[i * 3] - X0) / BX, (tp.p[i * 3 + 2] - Z0) / BZ);
      tp.extra.uv1 = uv1; M[k].aoMap = t; M[k].aoMapIntensity = 1;
    }
  }
  function torLeuchten() {
    // Schein um die LED-Kante jedes Tors, vor und hinter dem Rahmen: drei Rechtecke (innen, Kante, außen), zur Kante hin hell.
    // Maße wie in O7: Pfostenmitte bei ±(w + M) / 2, Balkenmitte M / 2 unter und über der Öffnung; seitlich (c, s), Flugrichtung (s, −c)
    const M = 0.56;
    for (const g of O2) {
      const { i, x, y, z: gz, w, h, s, c } = g, unten = y - h / 2 - M / 2, oben = y + h / 2 + M / 2, halb = (w + M) / 2;
      for (const seite of [-1, 1]) {
        const tiefe = seite * 0.42, P = (q, v) => [x + q * c + s * tiefe, v, gz + q * s - c * tiefe];
        const ring = d => [[-halb - d, unten - d], [halb + d, unten - d], [halb + d, oben + d], [-halb - d, oben + d]];
        const ringe = [ring(-0.8), ring(0), ring(0.9)], weich = [0, 1, 0];
        for (let r = 0; r < 2; r++) for (let k = 0; k < 4; k++) {
          const a = ringe[r][k], b = ringe[r][(k + 1) % 4], a2 = ringe[r + 1][k], b2 = ringe[r + 1][(k + 1) % 4];
          toepfe.torGlimmen.viereck([P(a[0], a[1]), P(b[0], b[1]), P(b2[0], b2[1]), P(a2[0], a2[1])], [[0, 0], [1, 0], [1, 1], [0, 1]], weiss,
            { n: [0, 1, 0], roh: true, extra: { tor: [i, i, i, i], weich: [weich[r], weich[r], weich[r + 1], weich[r + 1]] } });
        }
      }
    }
  }

  // 5. Meshes
  const group = new Group(); group.name = 'parcours';
  const schattenfrei = new Set(['gras', 'beton', 'asphalt', 'farbe', 'led', 'torGlimmen', 'schrift', 'banner', 'rolltor', 'kulisse', 'glas', 'schild', 'uhrStart', 'uhrZiel', 'licht', 'strahler', 'zaun']);
  const torLedMat = ledMaterial(32, false), torGlimmenMat = ledMaterial(32, true);
  M.torLed = torLedMat; M.torGlimmen = torGlimmenMat;
  let dreiecke = 0;
  for (const [k, tp] of Object.entries(toepfe)) {
    const g = tp.geometrie(); if (!g) continue;
    const m = new Mesh(g, M[k]); m.name = 'parcours_' + k; m.frustumCulled = k !== 'gras';
    m.castShadow = !schattenfrei.has(k); m.receiveShadow = !['led', 'torLed', 'torGlimmen', 'schild', 'uhrStart', 'uhrZiel', 'licht', 'strahler'].includes(k);
    if (k === 'torGlimmen') m.renderOrder = 2;
    group.add(m); dreiecke += g.index.count / 3;
  }
  // Himmel
  const kuppel = new Mesh(new SphereGeometry(1400, 48, 24), himmelBild ? himmelMaterial(himmelBild) : new MeshBasicMaterial({ color: 0x9fb4c8, depthWrite: false, fog: false }));
  kuppel.renderOrder = -10; kuppel.frustumCulled = false; kuppel.name = 'parcours_himmel'; group.add(kuppel);
  // Sonne: Azimut wie im Himmelsbild, Höhe SONNE_HOEHE
  const az = (info?.sonne?.azimut ?? 285) * Math.PI / 180, el = SONNE_HOEHE * Math.PI / 180;
  const richtung = new Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)).normalize();
  const sonne = new DirectionalLight(new Color(...SONNE_FARBE), SONNE_STAERKE);
  sonne.castShadow = true; sonne.shadow.mapSize.set(2048, 2048); sonne.shadow.bias = -0.0002; sonne.shadow.radius = 2;
  sonne.name = 'parcours_sonne'; group.add(sonne, sonne.target);
  const nebel = new FogExp2(0x9a9a98, NEBEL_DICHTE);

  // Tor-LEDs schalten: nächstes grün und pulsierend, Ziel orange, offene cyan, durchflogene dunkel
  let naechstes = 0, letzteUhr = '';
  const torZahl = O2.length, ledU = torLedMat.uniforms, glimmU = torGlimmenMat.uniforms;
  function hervorheben(n) {
    naechstes = n;
    for (let i = 0; i < 32; i++) {
      const [f, s, g] = i === n ? [LED.naechstes, 1, 1] : i < n ? [LED.vorbei, 0.5, 0] : i === torZahl - 1 ? [LED.ziel, 0.85, 0.32] : [LED.offen, 0.62, 0.2];
      ledU.farben.value[i].set(...f); ledU.staerke.value[i] = s; glimmU.farben.value[i].set(...f); glimmU.staerke.value[i] = g;
    }
  }
  hervorheben(0);
  group.userData.hervorheben = hervorheben;
  function tafel(u, text, unten, grell) {
    // Die Farbe gehört zum Schlüssel: fiel der Zieleinlauf in dieselbe Zehntelsekunde wie die letzte Anzeige, blieb die Starttafel sonst gelbgrün (Prüfung P5)
    const schluessel = text + '|' + unten + '|' + !!grell;
    if (u.schluessel === schluessel) return;
    u.schluessel = schluessel; u.text = text + '|' + unten; anzeige(text, unten, grell)(u.c.getContext('2d'), u.c.width, u.c.height); u.t.needsUpdate = true;
  }
  const zeitText = t => { const z10 = Math.floor(Math.max(0, t) * 10 + 1e-6); return Math.floor(z10 / 600) + ':' + String(Math.floor(z10 / 10) % 60).padStart(2, '0') + ',' + z10 % 10; };

  // 6. Licht, Nebel, Himmel und Schatten in der Szene des Spiels
  const mass = new Aufloesung(), mitte = new Vector3(1e9, 0, 0), vor = new Vector3(), rechts = new Vector3(), hoch = new Vector3(), ziel = new Vector3(), werte = {};
  let spanne = 0, letzteZeit = 0, warFlug = false, ausgeblendet = [];
  const karte = {
    neu: false, parcours: true, group, terrain: welt, sicht: { near: NAH_MAX, far: 1700 }, kuppel, sonne, nahGrenze,
    tore: O2.map(g => [g.x, g.y, g.z, g.w, g.h]), get hervorgehoben() { return naechstes; }, get anzeige() { return [uhren.start.text, uhren.ziel.text]; },
    get tafelSchluessel() { return [uhren.start.schluessel, uhren.ziel.schluessel]; }, horizont, nahGrenzeTest: null,
    // Licht und Hintergrund des Spiels gegen die eigenen tauschen (game.js ruft das nach Hintergrund und Nebel auf)
    einrichten(sz) {
      ausgeblendet = sz.children.filter(m => (m.isLight || m.isHemisphereLight) && !group.children.includes(m) && m.visible);
      for (const l of ausgeblendet) l.visible = false;
      sz.background = null; sz.fog = nebel; sz.environment = umgebung; sz.environmentIntensity = 1;
      w4.toneMapping = ACESFilmicToneMapping; w4.toneMappingExposure = info?.belichtung ?? 0.35; w4.shadowMap.type = handy ? PCFShadowMap : PCFSoftShadowMap;   // iPhone: Hardware-Filter reicht und spart Rechenzeit
      spanne = 0; mitte.x = 1e9;
    },
    hervorheben,
    // Start- und Zieltafel: Zeit in Zehnteln, ohne Rennen START/ZIEL
    uhr(rennen, zeit) {
      let a, b;
      if (!rennen) { a = ['START', 'ZEITPARCOURS', true]; b = ['ZIEL', 'ZEITPARCOURS', false]; }
      else {
        const t = zeitText(rennen.elapsed(zeit)), fertig = rennen.stop !== null, laeuft = rennen.start !== null;
        a = laeuft ? [t, rennen.practice ? 'TRAINING' : 'ZEIT', !fertig] : ['START', rennen.practice ? 'TRAINING' : 'ZEITFLUG', true];
        b = laeuft ? [t, fertig ? 'IM ZIEL' : 'ZEIT', fertig] : ['ZIEL', 'ZEITPARCOURS', false];
      }
      if (letzteUhr === a.join() + b.join()) return;
      letzteUhr = a.join() + b.join(); tafel(uhren.start, ...a); tafel(uhren.ziel, ...b);
    },
    schatten(e) { sonne.castShadow = e.schattenNeu !== false; spanne = 0; return sonne.castShadow; },
    aufloesung(e) {
      const regler = Math.min(1, e.resolution / (handy ? 78 : 90)); mitte.x = 1e9;
      return Math.max(.6, Math.min(devicePixelRatio, Math.sqrt(3.05e6 / (innerWidth * innerHeight))) * regler * (param.has('fest') ? (+param.get('fest') || 100) / 100 : mass.stufe));
    },
    // Schattenkamera folgt der Kamera wie im Gelände von berlin.js, Spanne nach Flughöhe, auf ganze Schattenpixel gerastert (kein Flimmern)
    schattenNachfuehren(k) {
      if (!sonne.castShadow) return;
      const h = Math.max(0, k.position.y), r = Math.min(240, Math.max(70, 52 + h * 1.25)), soll = Math.abs(r - spanne) > spanne * .16 ? r : spanne;
      k.getWorldDirection(vor); vor.y = 0; const l = vor.length(); l > .05 ? vor.multiplyScalar(soll * .42 * Math.min(1, l * 1.4) / l) : vor.set(0, 0, 0);
      ziel.set(k.position.x + vor.x, 0, k.position.z + vor.z);
      if (soll === spanne && ziel.distanceTo(mitte) < spanne * .2) return;
      spanne = soll;
      const t = 2 * spanne / 2048; rechts.set(-richtung.z, 0, richtung.x).normalize(); hoch.crossVectors(richtung, rechts).normalize();
      const a = Math.round(ziel.dot(rechts) / t) * t, c2 = Math.round(ziel.dot(hoch) / t) * t, c = ziel.dot(richtung); mitte.copy(ziel);
      sonne.target.position.set(0, 0, 0).addScaledVector(rechts, a).addScaledVector(hoch, c2).addScaledVector(richtung, c);
      sonne.position.copy(sonne.target.position).addScaledVector(richtung, 420);
      const s = sonne.shadow, o = s.camera; o.left = o.bottom = -spanne; o.right = o.top = spanne; o.near = 40; o.far = 900; o.updateProjectionMatrix();
      s.normalBias = t * 1.2; w4.shadowMap.needsUpdate = true; karte.schattenBilder = (karte.schattenBilder ?? 0) + 1;
    },
    zeichnen(r, k, fliegt) {
      const jetzt = performance.now();
      // Nahe Ebene nach Sichtfeld, Seitenverhältnis und Aufprallradius der Drohne (welt.radius setzt der Strang Drohnen je Profil, sonst 0,155 m)
      const nah = karte.nahGrenzeTest ?? nahGrenze(k.fov, k.aspect, welt.radius ?? RADIUS_STANDARD);   // nahGrenzeTest: nur für test/parcours.cjs
      if (Math.abs(k.near - nah) > 1e-6) { k.near = nah; k.updateProjectionMatrix(); }
      U.zeit.value = (jetzt / 1000) % 3600;
      if (fliegt && warFlug && !param.has('fest') && mass.messen(jetzt - letzteZeit)) r.setPixelRatio(karte.aufloesung(einstellungen));
      letzteZeit = jetzt; warFlug = fliegt;
      const puls = 1 + 0.16 * Math.sin(jetzt / 1000 * 5.5);
      if (naechstes < 32) { ledU.staerke.value[naechstes] = puls; glimmU.staerke.value[naechstes] = 0.85 + 0.3 * (puls - 1) / 0.16; }
      kuppel.position.copy(k.position);
      karte.schattenNachfuehren(k);
      r.info.reset(); r.render(szene, k);
      werte.aufrufe = r.info.render.calls; werte.dreiecke = r.info.render.triangles;
    },
    werte: r => ({
      aufrufe: werte.aufrufe, dreiecke: werte.dreiecke, texturMB: Math.round((z.bytes + 2048 * 2048 * 4) / 1048576), gepackteTexturen: z.gepackt, texturen: r.info.memory.textures,
      geometrien: r.info.memory.geometries, programme: r.info.programs?.length, bildzeitMs: takt.ms, fps: takt.fps, schattenBilder: karte.schattenBilder, stufe: mass.stufe,
      leinwand: [r.domElement.width, r.domElement.height], ladezeitMs: karte.ladezeit, platzhalter: z.fehlt, karte: 'parcours', dreieckeGebaut: dreiecke
    }),
    entsorgen() {
      group.removeFromParent();
      group.traverse(m => { if (m.isMesh) { m.geometry.dispose(); m.material.dispose(); } });
      for (const t of z.texturen) t.dispose();
      umgebung?.dispose(); sonne.shadow.map?.dispose();
      for (const l of ausgeblendet) l.visible = true;
      ausgeblendet = [];
      if (szene.environment === umgebung) szene.environment = null;
      if (szene.fog === nebel) szene.fog = null;
    }
  };
  karte.uhr(null);

  // Shader vorab übersetzen, solange der Ladetext steht
  try {
    const probe = new Scene(); probe.fog = nebel; probe.environment = umgebung; probe.add(group);
    const kamera = new PerspectiveCamera(70, 2, NAH_MAX, 1700); kamera.position.set(0, 60, 300); kamera.lookAt(60, 0, 0);
    const vorher = [w4.toneMapping, w4.shadowMap.enabled]; w4.toneMapping = ACESFilmicToneMapping; w4.shadowMap.enabled = true;
    await w4.compileAsync(probe, kamera);
    [w4.toneMapping, w4.shadowMap.enabled] = vorher;
    probe.remove(group);
  } catch (e) { console.warn('Parcours: Shader nicht vorab übersetzt. ' + e.message); }
  karte.ladezeit = Math.round(performance.now() - t0);
  return karte;
}
