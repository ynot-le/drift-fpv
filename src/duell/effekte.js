// Effekte im Duell (docs/2026-12-24-duell-design.md, Baustein B2): Leuchtspuren, Mündungsfeuer, Funken, Blitz und Explosion. Alles liegt in festen Pools
// und braucht zusammen höchstens 3 Zeichenaufrufe: ein Mesh aus Bändern für die Spuren, Points für Funken, Glut und die Köpfe der Geschosse, ein Mesh aus
// Billboards für Blitze, Mündungsfeuer, Feuerbälle und Druckringe. Additiv und ohne Tiefe zu schreiben (die Welt verdeckt sie weiter), ohne Texturen, ohne
// Schatten. Ein leerer Pool ist unsichtbar und kostet keinen Aufruf. Keine Allokation je Bild; ist ein Pool voll, wird das älteste Teil überschrieben.
// Die Farben sind fertige Bildschirmfarben (sRGB, ohne Tonwertkurve) wie in src/linie.js, damit beide Grafikwege gleich aussehen.
// Sichtbarkeit (25.12.): Eine Spur ist ein Band mit hellem Kern und farbigem Schein, nicht mehr eine 1-Pixel-Linie; es dreht sich zur Kamera und bleibt
// auch weit weg mindestens SPUR_MIN der Bildhöhe breit, läuft nach hinten nur bis SCHWANZ aus und fliegt mit 400 statt 600 m/s, damit man sie vom Rohr
// bis zum Ziel sieht. Mündungsfeuer und Einschlagblitze haben eine Mindestgröße auf dem Schirm und zeigen sich im ersten Bild voll (frisch: Alter −1).
import { AdditiveBlending, BufferAttribute, BufferGeometry, DoubleSide, DynamicDrawUsage, Mesh, Points, ShaderMaterial, Vector2 } from 'three';

export const TEMPO = 400, STRICH = 24;            // Leuchtspur in m/s (gezeigt, die Wertung ist sofort), sichtbare Länge in m; bei 60 Bildern/s 6,7 m je Bild
export const SPUREN = 64, FUNKEN = 512, BLITZE = 64;
export const BREITE_EIGEN = .03, BREITE_FREMD = .06, SPUR_MIN = .0035;    // halbe Breite des Bandes in m; mindestens je Seite dieser Teil der Bildhöhe
export const SCHWANZ = .3;                        // Helligkeit am Schwanz im Verhältnis zum Kopf: die Spur bleibt bis zum Rohr zu sehen
export const BLITZ_MAX = .15;                     // Einschlag und Mündungsfeuer: halbe Größe höchstens dieser Teil der Bildhöhe (nah dran füllt kein Blitz das Bild)
export const KNALL = 4;                           // Art + KNALL: Teil einer Explosion; nur diese rücken in FPV vor die Kamera und haben keine Höchstgröße
const KOEPFE = SPUREN, PUNKTE = KOEPFE + FUNKEN;  // die ersten 64 Punkte sind die Köpfe der Spuren, danach Funken und Glut
const SP = 12, FU = 10, BL = 11;                  // Zahlen je Spur, Funke, Blitz im Zustand
const EIGEN = [.851, 1, .263], FREMD = [1, .42, .341];   // #d9ff43, #ff6b57
const G = 9.80665;
const endlich = (a, b, c) => Number.isFinite(a + b + c);
const X = v => v?.x ?? v?.[0], Y = v => v?.y ?? v?.[1], Z = v => v?.z ?? v?.[2];
let saat = 20261225;                              // fester Zufall: gleiche Funken in jedem Lauf (Prüfungen)
const zufall = () => (saat = (saat * 1664525 + 1013904223) >>> 0) / 4294967296;

const KOPF = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_vertex>`;
const FUSS = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_fragment>`;
// Spur als Band: je Ende zwei Ecken, quer zur Flugrichtung und zum Blick versetzt (Billboard um die Längsachse). Breite in m, aber mindestens uMin der
// Bildhöhe je Seite: Meter je Pixel sind 2·Tiefe / (P11·Höhe), mal uMin·Höhe Pixel ergibt 2·uMin·Tiefe / P11. Kopf hell, Schwanz mit SCHWANZ der Farbe.
// Die halbe Breite w ist je Ende verschieden (Trapez): vQ = seite·w und vW = w sind auf dem ebenen Band linear, vQ / vW ist darum genau die Lage quer zum
// Band (−1 … 1) und der Kern liegt in der Mitte. Mit seite allein knickte er an der Diagonale zur Seite
const SPUR_V = KOPF + /* glsl */ `
uniform float uMin;
attribute vec3 farbe, richtung; attribute float seite, breite; varying vec3 vFarbe; varying float vQ, vW;
void main() {
  vFarbe = farbe; vQ = 0.; vW = 1.;
  if (breite <= 0.) { gl_Position = vec4(0., 0., 2., 1.); return; }                         // frei: hinter der fernen Ebene
  vec4 mv = modelViewMatrix * vec4(position, 1.);
  vec3 d = (modelViewMatrix * vec4(richtung, 0.)).xyz, q = cross(d, mv.xyz); float lq = length(q);
  q = lq > 1e-6 ? q / lq : vec3(1., 0., 0.);
  float w = max(breite, 2. * uMin * max(.05, -mv.z) / projectionMatrix[1][1]);
  mv.xyz += q * seite * w; vQ = seite * w; vW = w;
  gl_Position = projectionMatrix * mv;
  #include <logdepthbuf_vertex>
}`;
// Quer zum Band: weißer Kern in der Mitte, farbiger Schein nach außen
const SPUR_F = FUSS + /* glsl */ `
varying vec3 vFarbe; varying float vQ, vW;
void main() {
  float x = min(1., abs(vQ / vW)), kern = exp(-x * x * 30.), schein = exp(-x * x * 4.) * (1. - x);
  vec3 c = vFarbe * (schein * .9 + kern * .5) + vec3(kern * .8 * max(vFarbe.r, max(vFarbe.g, vFarbe.b)));
  if (c.r + c.g + c.b < .004) discard; gl_FragColor = vec4(c, 1.);
  #include <logdepthbuf_fragment>
}`;
// Punkte: Größe in Metern, auf dem Schirm mindestens 2 px (weit weg sonst unsichtbar). uHoehe = Pixel der Zeichenfläche, aus onBeforeRender
const PUNKT_V = KOPF + /* glsl */ `
uniform float uHoehe;
attribute vec3 farbe; attribute float groesse; varying vec3 vFarbe;
void main() {
  vFarbe = farbe;
  if (groesse <= 0.) { gl_Position = vec4(0., 0., 2., 1.); gl_PointSize = 1.; return; }      // frei: hinter der fernen Ebene
  vec4 mv = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * mv;
  gl_PointSize = clamp(groesse * projectionMatrix[1][1] * uHoehe * .5 / max(.05, -mv.z), 2., 64.);
  #include <logdepthbuf_vertex>
}`;
const PUNKT_F = FUSS + /* glsl */ `
varying vec3 vFarbe;
void main() { float a = max(0., 1. - length(gl_PointCoord - .5) * 2.); a *= a; if (a < .004) discard; gl_FragColor = vec4(vFarbe, a);
  #include <logdepthbuf_fragment>
}`;
// Billboards: Art 0 Blitz (weicher Ball), 1 Feuerball (voller), 2 Druckring, 3 Mündungsfeuer (Kern mit vier Strahlen, gedreht um drehung); Art + KNALL
// = Teil einer Explosion. Liegt eine Explosion fast in der Kamera (die eigene in FPV), rückt ihr Blitz 0,6 m vor sie und füllt kurz den Schirm, statt
// hinter der nahen Ebene zu verschwinden; Feuerball und Ring entfallen dort (sonst 1 s Schirm in Orange). Das gilt nur für Explosionen: Einschläge
// wachsen auch über 1 m und blieben sonst nah dran als weißer Schirm stehen. mindest > 0: halbe Größe mindestens dieser Teil der Bildhöhe (wie bei den
// Spuren); alles außer Explosionen höchstens uMax (BLITZ_MAX) der Bildhöhe
const BLITZ_V = KOPF + /* glsl */ `
uniform float uMax;
attribute vec2 ecke; attribute vec3 farbe; attribute float groesse, art, mindest, drehung;
varying vec2 vEcke; varying vec3 vFarbe; varying float vArt;
void main() {
  bool knall = art > 3.5; float a = knall ? art - 4. : art;
  vEcke = ecke; vFarbe = farbe; vArt = a;
  vec4 mv = modelViewMatrix * vec4(position, 1.); if (knall && groesse > 1. && length(mv.xyz) < 1.5) { if (a > .5) { gl_Position = vec4(0., 0., 2., 1.); return; } mv.xyz = vec3(0., 0., -.6); }
  float m = 2. * max(.05, -mv.z) / projectionMatrix[1][1], g = mindest > 0. ? max(groesse, mindest * m) : groesse, c = cos(drehung), s = sin(drehung);
  if (!knall) g = min(g, uMax * m);
  mv.xy += mat2(c, s, -s, c) * ecke * g; gl_Position = projectionMatrix * mv;
  #include <logdepthbuf_vertex>
}`;
const BLITZ_F = FUSS + /* glsl */ `
varying vec2 vEcke; varying vec3 vFarbe; varying float vArt;
void main() {
  float r = length(vEcke), k = max(0., 1. - r), a;
  if (vArt < .5) a = k * k;
  else if (vArt < 1.5) a = k * (.35 + .65 * k);
  else if (vArt < 2.5) a = smoothstep(.6, .85, r) * (1. - smoothstep(.85, 1., r));
  else { vec2 e = abs(vEcke); a = max(exp(-r * r * 9.), max(exp(-e.x * 15.) * (1. - e.y) * (1. - e.y), exp(-e.y * 15.) * (1. - e.x) * (1. - e.x)) * .95); }
  if (a < .004) discard; gl_FragColor = vec4(vFarbe, a);
  #include <logdepthbuf_fragment>
}`;
const stoff = (name, vertexShader, fragmentShader, uniforms = {}) => new ShaderMaterial({ name, vertexShader, fragmentShader, uniforms, transparent: true, depthWrite: false, blending: AdditiveBlending, toneMapped: false });
const puffer = (g, name, n, k) => { const a = new BufferAttribute(new Float32Array(n * k), k); a.setUsage(DynamicDrawUsage); g.setAttribute(name, a); return a; };

export class Effekte {
  // szene: Szene der Karte (oder eine Funktion, die sie liefert)
  constructor({ szene } = {}) {
    this.szene = typeof szene === 'function' ? szene() : szene ?? null;
    this.sp = new Float64Array(SPUREN * SP); this.fu = new Float64Array(FUNKEN * FU); this.bl = new Float64Array(BLITZE * BL);
    this.naechsteSpur = 0; this.naechsterFunke = 0; this.naechsterBlitz = 0; this.links = false; this._rx = this._ry = this._rz = 0;
    // je Spur vier Ecken: Schwanz links, Schwanz rechts, Kopf rechts, Kopf links (seite −1, 1, 1, −1); position ist der Punkt auf der Achse
    const gl = new BufferGeometry(); this.lPos = puffer(gl, 'position', SPUREN * 4, 3); this.lRichtung = puffer(gl, 'richtung', SPUREN * 4, 3);
    this.lFarbe = puffer(gl, 'farbe', SPUREN * 4, 3); this.lBreite = puffer(gl, 'breite', SPUREN * 4, 1);
    const seite = new Float32Array(SPUREN * 4), lIdx = new Uint16Array(SPUREN * 6);
    for (let i = 0; i < SPUREN; i++) { seite.set([-1, 1, 1, -1], i * 4); lIdx.set([0, 1, 2, 0, 2, 3].map(k => 4 * i + k), i * 6); }
    gl.setAttribute('seite', new BufferAttribute(seite, 1)); gl.setIndex(new BufferAttribute(lIdx, 1));
    const gp = new BufferGeometry(); this.pPos = puffer(gp, 'position', PUNKTE, 3); this.pFarbe = puffer(gp, 'farbe', PUNKTE, 3); this.pGroesse = puffer(gp, 'groesse', PUNKTE, 1);
    const gb = new BufferGeometry(); this.bPos = puffer(gb, 'position', BLITZE * 4, 3); this.bFarbe = puffer(gb, 'farbe', BLITZE * 4, 3);
    this.bGroesse = puffer(gb, 'groesse', BLITZE * 4, 1); this.bArt = puffer(gb, 'art', BLITZE * 4, 1);
    this.bMindest = puffer(gb, 'mindest', BLITZE * 4, 1); this.bDrehung = puffer(gb, 'drehung', BLITZE * 4, 1);
    const ecke = new Float32Array(BLITZE * 8), idx = new Uint16Array(BLITZE * 6);
    for (let i = 0; i < BLITZE; i++) { ecke.set([-1, -1, 1, -1, 1, 1, -1, 1], i * 8); idx.set([0, 1, 2, 0, 2, 3].map(k => 4 * i + k), i * 6); }
    gb.setAttribute('ecke', new BufferAttribute(ecke, 2)); gb.setIndex(new BufferAttribute(idx, 1));
    // Die Bänder drehen sich zur Kamera, ihre Vorderseite wechselt dabei: beidseitig in einem Durchgang (sonst zeichnete three sie zweimal)
    const spurStoff = stoff('duell_spuren', SPUR_V, SPUR_F, { uMin: { value: SPUR_MIN } }); spurStoff.side = DoubleSide; spurStoff.forceSinglePass = true;
    this.linien = new Mesh(gl, spurStoff); this.linien.name = 'duell_spuren';
    this.punkte = new Points(gp, stoff('duell_funken', PUNKT_V, PUNKT_F, { uHoehe: { value: 1000 } })); this.punkte.name = 'duell_funken';
    this.blitze = new Mesh(gb, stoff('duell_blitze', BLITZ_V, BLITZ_F, { uMax: { value: BLITZ_MAX } })); this.blitze.name = 'duell_blitze';
    const flaeche = new Vector2(), u = this.punkte.material.uniforms.uHoehe;
    this.punkte.onBeforeRender = r => { r.getDrawingBufferSize(flaeche); if (u.value !== flaeche.y) { u.value = flaeche.y; this.punkte.material.uniformsNeedUpdate = true; } };
    // Die Teile bewegen sich im Puffer, eine feste Hülle stimmte nie: keine Ausschnittprüfung. Leere Pools sind unsichtbar
    [this.linien, this.punkte, this.blitze].forEach((o, i) => { o.frustumCulled = false; o.renderOrder = 6 + i; o.visible = false; this.szene?.add(o); });
    // Die ersten zwei Bilder zeichnen alle drei leer mit: Metal übersetzt ein Programm erst beim ersten Zeichnen ganz (bis 0,5 s), so geschieht es im Countdown
    this.vorzeichnen = 2; this.aktiv = false; this.warAktiv = [false, false, false];
    this._stand = { spuren: 0, funken: 0, blitze: 0, aufrufe: 0 };
  }

  // Leuchtspur von → nach (Vector3 oder [x, y, z]); eigen = eigener Schuss (#d9ff43), sonst fremd (#ff6b57). Sie fliegt mit 600 m/s und endet in nach.
  // Eigene Schüsse kommen aus der Kamera, dort sähe man die Spur nur als Punkt im Fadenkreuz. Darum beginnen sie 0,2 m darunter, abwechselnd 0,12 m
  // links und rechts, und laufen in nach zusammen. muendung = mit Mündungsfeuer am Anfang (das Gefecht bei jedem Schuss, die Prüfungen ohne)
  schuss(von, nach, eigen = false, muendung = false) {
    let ax = X(von), ay = Y(von), az = Z(von); const bx = X(nach), by = Y(nach), bz = Z(nach);
    if (!endlich(ax, ay, az) || !endlich(bx, by, bz)) return;
    let dx = bx - ax, dy = by - ay, dz = bz - az, l = Math.hypot(dx, dy, dz); if (l < .05) return;
    if (eigen) {
      dx /= l; dy /= l; dz /= l;
      let rx = -dz, rz = dx; const rl = Math.hypot(rx, rz); if (rl < .05) { rx = 1; rz = 0; } else { rx /= rl; rz /= rl; }   // rechts = Blick × oben
      const ux = -rz * dy, uy = rz * dx - rx * dz, uz = rx * dy, seite = (this.links = !this.links) ? -.12 : .12;         // hoch = rechts × Blick
      ax += rx * seite - ux * .2; ay -= uy * .2; az += rz * seite - uz * .2;
      dx = bx - ax; dy = by - ay; dz = bz - az; l = Math.hypot(dx, dy, dz);
    }
    const i = this.naechsteSpur, o = i * SP, s = this.sp; this.naechsteSpur = (i + 1) % SPUREN;
    s[o] = ax; s[o + 1] = ay; s[o + 2] = az; s[o + 3] = dx / l; s[o + 4] = dy / l; s[o + 5] = dz / l; s[o + 6] = l; s[o + 7] = 0; s[o + 8] = eigen ? 0 : 1; s[o + 9] = 1; s[o + 10] = 0;
    s[o + 11] = eigen ? BREITE_EIGEN : BREITE_FREMD;
    if (muendung) this.muendungAn(ax, ay, az, eigen);
    this.aktiv = true;
  }
  // Mündungsfeuer: Stern mit vier Strahlen in zufälliger Drehung und ein weicher Schein, 60 bis 80 ms. Das eigene sitzt 0,6 m vor der Kamera am Rohr
  // (in FPV unten links oder rechts im Bild), das fremde vor der Drohne des Gegners: größer und auch weit weg mindestens gut 1 % der Bildhöhe
  muendungAn(x, y, z, eigen) {
    const dreh = zufall() * Math.PI;
    if (eigen) { this.blitz(x, y, z, .06, .036, .03, 3, 1, .009, dreh); this.blitz(x, y, z, .08, .07, .055, 0, .45, .007, 0); }
    else { this.blitz(x, y, z, .06, .22, .18, 3, 1, .012, dreh); this.blitz(x, y, z, .08, .4, .3, 0, .5, .009, 0); }
    this.aktiv = true;
  }

  // Funken am Einschlag (treffer = an der Drohne des Gegners, sonst Wand oder Boden). Fliegt gerade eine Spur genau dorthin, sprühen sie erst, wenn sie
  // ankommt (die Wertung ist sofort, das Bild nicht)
  einschlag(punkt, treffer = false) {
    const x = X(punkt), y = Y(punkt), z = Z(punkt); if (!endlich(x, y, z)) return;
    const s = this.sp;
    for (let n = 1; n <= SPUREN; n++) {
      const o = ((this.naechsteSpur - n + SPUREN) % SPUREN) * SP; if (!s[o + 9] || s[o + 10] || TEMPO * s[o + 7] >= s[o + 6]) continue;
      const l = s[o + 6]; if (Math.hypot(s[o] + s[o + 3] * l - x, s[o + 1] + s[o + 4] * l - y, s[o + 2] + s[o + 5] * l - z) < .5) { s[o + 10] = treffer ? 2 : 1; return; }
    }
    this.funkenAn(x, y, z, treffer);
  }
  // Wand: 16 Funken, ein Blitz (mindestens 0,7 % der Bildhöhe) und ein schwacher Glutschein. Treffer: 24 größere Funken, ein heller Blitz (mindestens
  // 1,4 %), ein kleiner Feuerball und ein Ring, damit man auf 100 m sieht, dass es gesessen hat
  funkenAn(x, y, z, treffer = false) {
    const n = treffer ? 24 : 16, v0 = treffer ? 6 : 4, v1 = treffer ? 16 : 12, leben = treffer ? .25 : .18, groesse = treffer ? .09 : .07;
    for (let k = 0; k < n; k++) { this.richtung(v0 + zufall() * v1); this.funke(x, y, z, this._rx, this._ry, this._rz, leben + zufall() * .3, groesse + zufall() * .06, 0); }
    if (treffer) { this.blitz(x, y, z, .1, .7, 1.8, 0, 1.2, .014, 0); this.blitz(x, y, z, .24, .3, 1.1, 1, .8, 0, 0); this.blitz(x, y, z, .22, .3, 1.7, 2, .55, 0, 0); }
    else { this.blitz(x, y, z, .08, .45, 1.1, 0, 1, .007, 0); this.blitz(x, y, z, .3, .2, .8, 1, .32, 0, 0); }
    this.aktiv = true;
  }

  // Explosion: Blitz, Feuerball, Druckring, Funken und glühende Trümmer, rund 1 s
  explosion(punkt) {
    const x = X(punkt), y = Y(punkt), z = Z(punkt); if (!endlich(x, y, z)) return;
    this.blitz(x, y, z, .14, 4, 5.5, KNALL, 1); this.blitz(x, y, z, .9, 1.2, 4.6, KNALL + 1, 1); this.blitz(x, y, z, .5, 1, 9, KNALL + 2, .7);
    for (let k = 0; k < 40; k++) { this.richtung(8 + zufall() * 20); this.funke(x, y, z, this._rx, this._ry, this._rz, .3 + zufall() * .5, .06 + zufall() * .05, 0); }
    for (let k = 0; k < 18; k++) { this.richtung(3 + zufall() * 9); this.funke(x, y, z, this._rx, this._ry + 3, this._rz, .8 + zufall() * .5, .1 + zufall() * .07, 1); }
    this.aktiv = true;
  }

  // Zufällige Richtung in der Kugel mal Tempo, nach _rx, _ry, _rz (ohne Allokation)
  richtung(tempo) {
    let x, y, z, l; do { x = zufall() * 2 - 1; y = zufall() * 2 - 1; z = zufall() * 2 - 1; l = x * x + y * y + z * z; } while (l > 1 || l < 1e-4);
    l = tempo / Math.sqrt(l); this._rx = x * l; this._ry = y * l; this._rz = z * l;
  }
  // art 0 = Funke (heiß, bremst stark), 1 = Glut/Trümmer (fällt, kühlt ab)
  funke(x, y, z, vx, vy, vz, leben, groesse, art) {
    const o = this.naechsterFunke * FU, f = this.fu; this.naechsterFunke = (this.naechsterFunke + 1) % FUNKEN;
    f[o] = x; f[o + 1] = y; f[o + 2] = z; f[o + 3] = vx; f[o + 4] = vy; f[o + 5] = vz; f[o + 6] = 0; f[o + 7] = leben; f[o + 8] = groesse; f[o + 9] = art;
  }
  // art 0 = Blitz, 1 = Feuerball, 2 = Druckring, 3 = Mündungsfeuer; g0 → g1 Größe (halbe Breite in m) über das Leben, staerke = Helligkeit,
  // mindest = halbe Größe mindestens als Teil der Bildhöhe (0 = ohne), drehung im Bogenmaß
  blitz(x, y, z, leben, g0, g1, art, staerke, mindest = 0, drehung = 0) {
    const o = this.naechsterBlitz * BL, b = this.bl; this.naechsterBlitz = (this.naechsterBlitz + 1) % BLITZE;
    b[o] = x; b[o + 1] = y; b[o + 2] = z; b[o + 3] = -1; b[o + 4] = leben; b[o + 5] = g0; b[o + 6] = g1; b[o + 7] = art; b[o + 8] = staerke; b[o + 9] = mindest; b[o + 10] = drehung;
  }

  // Einmal je Bild vor dem Zeichnen, dt in s
  bild(dt) {
    const st = this._stand;
    if (!this.aktiv && !this.vorzeichnen && !this.linien.visible && !this.punkte.visible && !this.blitze.visible) { st.spuren = st.funken = st.blitze = st.aufrufe = 0; return; }
    dt = Number.isFinite(dt) ? Math.min(.1, Math.max(0, dt)) : 0;
    const s = this.sp, lp = this.lPos.array, lr = this.lRichtung.array, lf = this.lFarbe.array, lb = this.lBreite.array, pp = this.pPos.array, pf = this.pFarbe.array, pg = this.pGroesse.array;
    let spuren = 0, funken = 0, blitze = 0;
    for (let i = 0; i < SPUREN; i++) {
      const o = i * SP, v = 12 * i, w = 4 * i; let an = s[o + 9] > 0, kopf = 0, schwanz = 0;
      if (an) {
        s[o + 7] += dt; const l = s[o + 6], weg = TEMPO * s[o + 7]; kopf = Math.min(l, weg); schwanz = Math.min(l, Math.max(0, weg - STRICH));
        if (weg >= l && s[o + 10]) { const treffer = s[o + 10] === 2; s[o + 10] = 0; this.funkenAn(s[o] + s[o + 3] * l, s[o + 1] + s[o + 4] * l, s[o + 2] + s[o + 5] * l, treffer); }
        if (schwanz >= l) { s[o + 9] = 0; an = false; }
      }
      if (an) {
        const c = s[o + 8] ? FREMD : EIGEN; spuren++;
        // Ecken 0 und 1 am Schwanz (SCHWANZ der Farbe), 2 und 3 am Kopf (Farbe); alle mit derselben Richtung und Breite
        for (let k = 0; k < 3; k++) {
          const t = s[o + k] + s[o + 3 + k] * schwanz, h = s[o + k] + s[o + 3 + k] * kopf, r = s[o + 3 + k];
          lp[v + k] = lp[v + 3 + k] = t; lp[v + 6 + k] = lp[v + 9 + k] = h; lr[v + k] = lr[v + 3 + k] = lr[v + 6 + k] = lr[v + 9 + k] = r;
          lf[v + k] = lf[v + 3 + k] = c[k] * SCHWANZ; lf[v + 6 + k] = lf[v + 9 + k] = c[k];
        }
        lb[w] = lb[w + 1] = lb[w + 2] = lb[w + 3] = s[o + 11];
        // Kopf als leuchtender Punkt, solange das Geschoss fliegt (am Ziel übernehmen die Funken); der fremde etwas größer
        const fliegt = kopf < s[o + 6];
        for (let k = 0; k < 3; k++) { pp[3 * i + k] = lp[v + 6 + k]; pf[3 * i + k] = fliegt ? c[k] * .85 + .15 : 0; }
        pg[i] = fliegt ? (s[o + 8] ? .55 : .45) : 0;
      } else {
        lb[w] = lb[w + 1] = lb[w + 2] = lb[w + 3] = 0; for (let k = 0; k < 12; k++) lf[v + k] = 0;
        pf[3 * i] = pf[3 * i + 1] = pf[3 * i + 2] = 0; pg[i] = 0;
      }
    }
    const f = this.fu, zaehFunke = Math.exp(-2.2 * dt), zaehGlut = Math.exp(-.6 * dt);
    for (let j = 0; j < FUNKEN; j++) {
      const o = j * FU, w = KOEPFE + j;
      if (f[o + 7] > 0) { f[o + 6] += dt; if (f[o + 6] >= f[o + 7]) f[o + 7] = 0; }
      if (!(f[o + 7] > 0)) { pf[3 * w] = pf[3 * w + 1] = pf[3 * w + 2] = 0; pg[w] = 0; continue; }
      const art = f[o + 9], z = art ? zaehGlut : zaehFunke, a = f[o + 6] / f[o + 7]; funken++;
      f[o + 3] *= z; f[o + 4] = f[o + 4] * z - G * (art ? 1 : .6) * dt; f[o + 5] *= z;
      f[o] += f[o + 3] * dt; f[o + 1] += f[o + 4] * dt; f[o + 2] += f[o + 5] * dt;
      pp[3 * w] = f[o]; pp[3 * w + 1] = f[o + 1]; pp[3 * w + 2] = f[o + 2];
      if (art) { const h = (1 - a) ** 1.2; pf[3 * w] = (1 - .45 * a) * h; pf[3 * w + 1] = (.55 - .45 * a) * h; pf[3 * w + 2] = (.18 - .15 * a) * h; pg[w] = f[o + 8]; }
      else { const h = (1 - a) ** 1.5; pf[3 * w] = h; pf[3 * w + 1] = (.93 - .4 * a) * h; pf[3 * w + 2] = (.65 - .55 * a) * h; pg[w] = f[o + 8] * (1 - .5 * a); }
    }
    const b = this.bl, bp = this.bPos.array, bf = this.bFarbe.array, bg = this.bGroesse.array, ba = this.bArt.array, bm = this.bMindest.array, bd = this.bDrehung.array;
    for (let i = 0; i < BLITZE; i++) {
      const o = i * BL, v = 4 * i;
      if (b[o + 4] > 0) { b[o + 3] = b[o + 3] < 0 ? 0 : b[o + 3] + dt; if (b[o + 3] >= b[o + 4]) b[o + 4] = 0; }   // frisch: das erste Bild zeigt ihn voll
      let gr = 0, r = 0, g = 0, bl = 0, mi = 0;
      if (b[o + 4] > 0) {
        const a = b[o + 3] / b[o + 4], art = b[o + 7], st = b[o + 8]; blitze++; mi = b[o + 9];
        gr = b[o + 5] + (b[o + 6] - b[o + 5]) * (1 - (1 - a) * (1 - a));
        if (art === 0) { const h = (1 - a) ** 2 * st; r = h; g = .96 * h; bl = .85 * h; }
        else if (art === 1) { const h = (1 - a) ** 1.3 * st; r = (1 - .3 * a) * h; g = (.78 - .58 * a) * h; bl = (.4 - .35 * a) * h; }
        else if (art === 2) { const h = (1 - a) ** 2 * st; r = h; g = .7 * h; bl = .4 * h; }
        else { const h = (1 - a) ** 1.5 * st; r = h; g = .88 * h; bl = .55 * h; }
      }
      for (let k = 0; k < 4; k++) {
        const e = v + k; bp[3 * e] = b[o]; bp[3 * e + 1] = b[o + 1]; bp[3 * e + 2] = b[o + 2]; bf[3 * e] = r; bf[3 * e + 1] = g; bf[3 * e + 2] = bl; bg[e] = gr; ba[e] = b[o + 7]; bm[e] = mi; bd[e] = b[o + 10];
      }
    }
    // Hochladen nur, was lebt oder gerade erloschen ist
    const vor = this.vorzeichnen > 0, l0 = spuren > 0, l1 = spuren + funken > 0, l2 = blitze > 0, was = this.warAktiv;
    if (l0 || was[0]) { this.lPos.needsUpdate = true; this.lRichtung.needsUpdate = true; this.lFarbe.needsUpdate = true; this.lBreite.needsUpdate = true; }
    if (l1 || was[1]) { this.pPos.needsUpdate = true; this.pFarbe.needsUpdate = true; this.pGroesse.needsUpdate = true; }
    if (l2 || was[2]) { this.bPos.needsUpdate = true; this.bFarbe.needsUpdate = true; this.bGroesse.needsUpdate = true; this.bArt.needsUpdate = true; this.bMindest.needsUpdate = true; this.bDrehung.needsUpdate = true; }
    this.linien.visible = l0 || vor; this.punkte.visible = l1 || vor; this.blitze.visible = l2 || vor;
    was[0] = l0; was[1] = l1; was[2] = l2;
    if (vor) this.vorzeichnen--;
    this.aktiv = spuren + funken + blitze > 0;
    st.spuren = spuren; st.funken = funken; st.blitze = blitze; st.aufrufe = +this.linien.visible + +this.punkte.visible + +this.blitze.visible;
  }

  // Zahl der lebenden Teile und der Zeichenaufrufe im letzten Bild (immer dasselbe Objekt)
  stand() { return this._stand; }
  // Alles weg (neue Runde)
  leeren() {
    this.sp.fill(0); this.fu.fill(0); this.bl.fill(0); this.aktiv = true;   // ein Bild noch rechnen: schreibt die Puffer leer, danach unsichtbar
  }
  entfernen() {
    for (const o of [this.linien, this.punkte, this.blitze]) { o.removeFromParent(); o.geometry.dispose(); o.material.dispose(); }
    this.aktiv = false; this.vorzeichnen = 0;
  }
}
