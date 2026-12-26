// Drohnenmodelle für die Außenansicht (src/ansicht.js) und den Geist der Ideallinie: drohnenModell(profilId) → THREE.Group.
// Je Typ zwei Netze: der Körper (Eckpunktfarben, ein Material) und Propeller samt Lichtern (ein Netz; ein kleiner Shader dreht das Muster
// der Propeller nach der Motordrehzahl und blendet es bei Vollgas zur Scheibe). Dazu drohnenSchatten(profilId): ein Bodenschatten als drittes Netz.
// Achsen wie die Flugphysik (game.js v8): vorn = −z, oben = +y, rechts = +x, Ursprung im Schwerpunkt. Maße in Metern nach Herstellerangaben
// und gängigen Bauteilen (docs/BERICHT-drohnen.md). Motoren in der Reihenfolge der Physik: 0 rechts vorn, 1 links vorn, 2 links hinten, 3 rechts hinten.
import { BoxGeometry, BufferGeometry, CircleGeometry, Color, CylinderGeometry, DataTexture, DoubleSide, Float32BufferAttribute, Group, LinearFilter, Mesh, MeshBasicMaterial, MeshStandardMaterial, PlaneGeometry, RGBAFormat, SphereGeometry, Vector3 } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { blatt } from './drohnen.js';

// ---------------------------------------------------------------- Bausteine (wie src/moebel.js)
const farbig = (g, farbe) => {
  const q = g.index ? g.toNonIndexed() : g, c = new Color(farbe), n = q.attributes.position.count, f = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) f.set([c.r, c.g, c.b], i * 3);
  q.deleteAttribute('uv'); q.setAttribute('color', new Float32BufferAttribute(f, 3)); return q;
};
const bau = teile => mergeGeometries(teile.map(([g, farbe]) => farbig(g, farbe)));
const kiste = (b, h, t, x = 0, y = 0, z = 0) => new BoxGeometry(b, h, t).translate(x, y, z);
const rolle = (r, h, x = 0, y = 0, z = 0, n = 12, r2 = r) => new CylinderGeometry(r2, r, h, n, 1).translate(x, y, z);
const ring = (r, h, x, y, z, n = 18) => new CylinderGeometry(r, r, h, n, 1, true).translate(x, y, z);
const stab = (a, b, r, n = 5) => { const v = new Vector3(...a), w = new Vector3(...b), g = new CylinderGeometry(r, r, v.distanceTo(w), n, 1); g.rotateX(Math.PI / 2); g.lookAt(w.clone().sub(v)); return g.translate((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2); };
// flacher Arm von a nach b (x, z) in Höhe y
const arm = (a, b, breite, dicke, y) => { const dx = b[0] - a[0], dz = b[1] - a[1]; return new BoxGeometry(breite, dicke, Math.hypot(dx, dz)).rotateY(Math.atan2(dx, dz)).translate((a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2); };
// Linse nach vorn, um winkel Grad nach oben gekippt
const linse = (r, l, x, y, z, winkel = 0) => new CylinderGeometry(r, r * 1.08, l, 12, 1).rotateX(Math.PI / 2 + winkel * Math.PI / 180).translate(x, y, z);
const gekippt = (g, winkel, x, y, z) => g.rotateX(winkel * Math.PI / 180).translate(x, y, z);
const X8 = [1, -1, -1, 1], Y8 = [-1, -1, 1, 1];
const motorOrte = (ax, az = ax) => X8.map((s, i) => [s * ax, Y8[i] * az]);

// ---------------------------------------------------------------- Propeller und Lichter: ein Netz, aProp = (u, v, Motor, Art) mit Art 0 = Propeller, 1 = Licht
function propellerNetz(scheiben, lichter) {
  const pos = [], farbe = [], prop = [];
  const dazu = (g, c, art, k = 0, mx = 0, mz = 0, r = 1) => {
    const q = g.index ? g.toNonIndexed() : g, p = q.attributes.position.array, f = new Color(c);
    for (let i = 0; i < p.length; i += 3) { pos.push(p[i], p[i + 1], p[i + 2]); farbe.push(f.r, f.g, f.b); prop.push((p[i] - mx) / r, (p[i + 2] - mz) / r, k, art); }
  };
  for (const { x, y, z, r, farbe: c, k } of scheiben) dazu(new CircleGeometry(r, 28).rotateX(-Math.PI / 2).translate(x, y, z), c, 0, k, x, z, r);
  for (const [g, c] of lichter) dazu(g, c, 1);
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(pos, 3)); g.setAttribute('color', new Float32BufferAttribute(farbe, 3)); g.setAttribute('aProp', new Float32BufferAttribute(prop, 4));
  g.computeBoundingSphere(); return g;
}
function propellerStoff(blaetter) {
  const m = new MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: DoubleSide, toneMapped: false }), u = { uWinkel: { value: [0, 0, 0, 0] }, uTempo: { value: [0, 0, 0, 0] }, uBlaetter: { value: blaetter } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aProp; uniform float uWinkel[4]; uniform float uTempo[4]; varying vec2 vScheibe; varying float vWinkel; varying float vTempo; varying float vArt;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nint k_ = int(aProp.z + .5); vScheibe = aProp.xy; vArt = aProp.w; vWinkel = uWinkel[k_]; vTempo = uTempo[k_];');
    // Propeller: Blätter als Streifen, die mit der Drehzahl zur halbdurchsichtigen Scheibe verschwimmen, dazu der Ring der Blattspitzen und die Nabe
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uBlaetter; varying vec2 vScheibe; varying float vWinkel; varying float vTempo; varying float vArt;')
      .replace('#include <color_fragment>', `#include <color_fragment>
if (vArt < .5) {
  float r = length(vScheibe); if (r > 1.) discard;
  float a = atan(vScheibe.y, vScheibe.x) - vWinkel, blatt = pow(.5 + .5 * cos(uBlaetter * a), mix(9., 2.5, vTempo)) * smoothstep(.14, .3, r);
  float spitze = smoothstep(.88, .985, r) * (1. - smoothstep(.985, 1., r)), nabe = 1. - smoothstep(.1, .16, r);
  diffuseColor.a *= clamp(mix(.07, .2, vTempo) + blatt * mix(.62, .16, vTempo) + spitze * .3 + nabe * .85, 0., 1.);
}`);
  };
  m.userData.u = u; m.customProgramCacheKey = () => 'drohne-propeller'; return m;
}

// ---------------------------------------------------------------- Die Typen. Jede Funktion liefert { koerper: [[Geometrie, Farbe]], scheiben, lichter, blaetter, spann }
const CARBON = 0x1c1e21, CARBON2 = 0x2a2d31, SCHWARZ = 0x111214, GLAS = 0x1b2836, WEISS = 0xf4f8ff, ROT = 0xff2a3c, GRUEN = 0x34ff7a;
const VORN = [0, 1], HINTEN = [2, 3];

// Motoren: Sockel, Glocke, Mutter. h = Höhe der Glocke, y = Unterkante
function motoren(t, orte, r, h, y, glocke, sockel = SCHWARZ) {
  for (const [x, z] of orte) t.push([rolle(r * .96, h * .3, x, y + h * .15, z, 12), sockel], [rolle(r, h * .7, x, y + h * .65, z, 12), glocke], [rolle(r * .3, h * .35, x, y + h * 1.17, z, 6), 0x8b9096]);
  return y + h * 1.36;
}
const scheibenAn = (orte, y, r, farbe) => orte.map(([x, z], k) => ({ x, y, z, r, farbe, k }));

function freestyle(D) {
  const a = D.arm, o = motorOrte(a), t = [[kiste(.044, .004, .1, 0, -.007, 0), CARBON]];
  for (const [x, z] of o) t.push([arm([0, 0], [x, z], .014, .005, -.007), CARBON]);
  t.push([kiste(.036, .0025, .088, 0, .021, 0), CARBON2]);
  for (const [x, z] of [[-.015, -.035], [.015, -.035], [-.015, .035], [.015, .035]]) t.push([rolle(.0025, .027, x, .007, z, 6), 0x7a7f86]);
  t.push([kiste(.03, .01, .03, 0, .002, .006), 0x1f3326], [kiste(.019, .019, .016, 0, .006, -.043), SCHWARZ], [linse(.0062, .008, 0, .008, -.053, D.kamera), GLAS]);
  // Akku 6S 1100 mAh mit Gurt, davor die GoPro (leicht nach oben), hinten die Antenne
  t.push([kiste(.034, .031, .074, 0, .038, .006), 0x24272c], [kiste(.0345, .012, .05, 0, .041, .006), 0xe8b21c], [kiste(.036, .033, .011, 0, .038, -.004), 0xc8262b]);
  t.push([gekippt(new BoxGeometry(.062, .044, .03), 16, 0, .046, -.049), 0x18191b], [linse(.012, .008, .012, .046, -.066, 16), GLAS], [gekippt(new BoxGeometry(.03, .016, .002), 16, -.012, .056, -.064), 0x2c3e50]);
  t.push([stab([0, .024, .045], [0, .066, .078], .0018), SCHWARZ], [rolle(.004, .012, 0, .07, .081, 6), 0xc8262b]);
  const y = motoren(t, o, .014, .019, -.0045, 0x7b2fd0);
  return { koerper: t, scheiben: scheibenAn(o, y + .002, .0635, 0x2a3440), blaetter: 3, spann: a * Math.SQRT2 + .0635,
    lichter: [[kiste(.022, .003, .004, 0, -.01, .05), ROT], [kiste(.004, .003, .004, -.008, .0, -.052), WEISS], [kiste(.004, .003, .004, .008, .0, -.052), WEISS]] };
}
function race(D) {
  const a = D.arm, o = motorOrte(a), t = [[kiste(.032, .0035, .082, 0, -.004, 0), CARBON]];
  for (const [x, z] of o) t.push([arm([0, 0], [x, z], .011, .0045, -.004), CARBON]);
  t.push([kiste(.028, .002, .062, 0, .014, 0), CARBON2]);
  for (const [x, z] of [[-.012, -.026], [.012, -.026], [-.012, .026], [.012, .026]]) t.push([rolle(.002, .017, x, .005, z, 6), 0x7a7f86]);
  t.push([kiste(.018, .016, .014, 0, .005, -.036), SCHWARZ], [linse(.006, .008, 0, .007, -.045, D.kamera), GLAS]);
  t.push([kiste(.033, .027, .068, 0, .029, .006), 0x1d1f23], [kiste(.0335, .01, .046, 0, .031, .006), 0x22d3ee], [kiste(.035, .029, .01, 0, .029, -.002), SCHWARZ]);
  t.push([stab([0, .012, .036], [0, .024, .072], .0026), SCHWARZ]);
  const y = motoren(t, o, .0135, .018, -.002, 0xf06a12);
  const lichter = [];
  for (const [k, [x, z]] of o.entries()) lichter.push([arm([x * .25, z * .25], [x * .78, z * .78], .006, .003, -.0075), VORN.includes(k) ? WEISS : ROT]);
  return { koerper: t, scheiben: scheibenAn(o, y + .002, .0635, 0xff7a1a), blaetter: 3, spann: a * Math.SQRT2 + .0635, lichter };
}
function whoop(D) {
  const a = D.arm, o = motorOrte(a), rp = .0158, rd = .0185, RAHMEN = 0xe9ecef, t = [[kiste(.026, .006, .036, 0, -.003, 0), RAHMEN]];
  for (const [x, z] of o) {
    t.push([ring(rd, .012, x, 0, z, 20), RAHMEN], [arm([0, 0], [x * .72, z * .72], .008, .004, -.003), RAHMEN]);
    for (const w of [Math.PI / 4, -Math.PI / 4]) t.push([new BoxGeometry(rd * 2, .0018, .0024).rotateY(w).translate(x, -.0055, z), RAHMEN]);
  }
  t.push([new SphereGeometry(.0135, 12, 6, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, .95, 1.3).translate(0, .001, -.001), 0x2fb7ff]);
  t.push([kiste(.009, .009, .008, 0, .006, -.015), SCHWARZ], [linse(.0034, .005, 0, .007, -.02, D.kamera), GLAS]);
  t.push([kiste(.012, .007, .034, 0, -.0095, .002), 0x3a3d42], [kiste(.0125, .0035, .02, 0, -.0095, .002), 0xffd02b]);
  t.push([stab([0, .006, .014], [0, .021, .03], .0007, 4), SCHWARZ]);
  const y = motoren(t, o, .0045, .006, -.006, 0x7a7f87);
  return { koerper: t, scheiben: scheibenAn(o, Math.min(y, .004), rp, 0x30363e), blaetter: 4, spann: a * Math.SQRT2 + rd,
    lichter: [[kiste(.006, .0025, .003, 0, -.0065, -.019), WEISS], [kiste(.006, .0025, .003, 0, -.0065, .019), ROT]] };
}
function cinewhoop(D) {
  const a = D.arm, o = motorOrte(a), rp = .038, rd = .0425, t = [];
  for (const [x, z] of o) t.push([ring(rd, .03, x, .002, z, 22), 0x2b2e33], [ring(rd + .0025, .006, x, .016, z, 22), 0x3a3e44], [arm([0, 0], [x, z], .022, .003, -.013), CARBON]);
  t.push([kiste(.06, .003, .1, 0, -.013, 0), CARBON], [kiste(.042, .003, .072, 0, .011, 0), CARBON2]);
  for (const [x, z] of [[-.017, -.03], [.017, -.03], [-.017, .03], [.017, .03]]) t.push([rolle(.0025, .024, x, -.001, z, 6), 0x7a7f86]);
  // nackte GoPro auf orangem TPU-Halter, darunter die FPV-Kamera, der Akku unter dem Rahmen
  t.push([kiste(.044, .008, .032, 0, .017, -.008), 0xf27a1a], [gekippt(new BoxGeometry(.04, .03, .028), 10, 0, .036, -.01), 0x202225], [linse(.0095, .007, 0, .036, -.027, 10), GLAS]);
  t.push([kiste(.015, .015, .012, 0, -.002, -.048), SCHWARZ], [linse(.005, .006, 0, -.001, -.056, D.kamera), GLAS]);
  t.push([kiste(.032, .024, .066, 0, -.027, .002), 0x2e3136], [kiste(.0325, .009, .04, 0, -.027, .002), 0x5fd35f]);
  t.push([stab([0, .013, .034], [0, .035, .07], .0018), SCHWARZ]);
  const y = motoren(t, o, .011, .012, -.012, 0x444a52);
  return { koerper: t, scheiben: scheibenAn(o, Math.min(y, .008), rp, 0x23272c), blaetter: 3, spann: a * Math.SQRT2 + rd + .0025,
    lichter: [[kiste(.012, .003, .003, -.03, .016, -.087), WEISS], [kiste(.012, .003, .003, .03, .016, -.087), WEISS], [kiste(.012, .003, .003, -.03, .016, .087), ROT], [kiste(.012, .003, .003, .03, .016, .087), ROT]] };
}
function longrange(D) {
  const a = D.arm, o = motorOrte(a), t = [[kiste(.05, .0045, .12, 0, -.008, 0), CARBON]];
  for (const [x, z] of o) t.push([arm([0, 0], [x, z], .017, .006, -.008), CARBON]);
  t.push([kiste(.04, .003, .1, 0, .026, 0), CARBON2]);
  for (const [x, z] of [[-.017, -.042], [.017, -.042], [-.017, .042], [.017, .042]]) t.push([rolle(.0028, .032, x, .009, z, 6), 0x7a7f86]);
  t.push([kiste(.02, .02, .018, 0, .008, -.052), SCHWARZ], [linse(.0065, .008, 0, .01, -.063, D.kamera), GLAS]);
  // Li-Ionen-Akku 6S2P (blauer Schrumpfschlauch), GoPro vorn, GPS auf dem Mast, zwei lange Antennen nach hinten
  t.push([kiste(.046, .04, .074, 0, .048, .014), 0x2a62d6], [kiste(.048, .042, .012, 0, .048, .002), SCHWARZ]);
  t.push([gekippt(new BoxGeometry(.062, .044, .03), 14, 0, .051, -.044), 0x18191b], [linse(.012, .008, .012, .051, -.061, 14), GLAS]);
  t.push([stab([0, .028, .058], [0, .072, .066], .002), 0x8b9096], [kiste(.026, .008, .026, 0, .076, .066), 0x2a2a2a], [kiste(.02, .002, .02, 0, .081, .066), 0xd8d8d8]);
  for (const s of [-1, 1]) t.push([stab([s * .014, .028, .052], [s * .046, .094, .1], .0018), SCHWARZ], [rolle(.0035, .016, s * .049, .1, .104, 6), SCHWARZ]);
  const y = motoren(t, o, .018, .022, -.005, 0x2a5fd6);
  return { koerper: t, scheiben: scheibenAn(o, y + .002, .089, 0x22272e), blaetter: 3, spann: a * Math.SQRT2 + .089,
    lichter: [[kiste(.026, .003, .004, 0, -.011, .062), ROT], [kiste(.004, .003, .004, -.01, .0, -.063), WEISS], [kiste(.004, .003, .004, .01, .0, -.063), WEISS]] };
}
// DJI Mini 3: grauer Körper, Klapparme (vorn hoch, hinten tiefer), Kamera mit Gimbal unter der Nase, Zweiblattpropeller 6″ (dunkelgrau: hellgrau verschwanden sie auf hellem Pflaster)
function mini3() {
  const GRAU = 0xc9ccd0, t = [[kiste(.062, .05, .145, 0, 0, .006), GRAU], [kiste(.056, .007, .128, 0, .028, .012), 0xb3b7bc]];
  const vorn = [[.104, -.074], [-.104, -.074]], hinten = [[-.1, .086], [.1, .086]], o = [vorn[0], vorn[1], hinten[0], hinten[1]];
  for (const [x, z] of vorn) t.push([arm([Math.sign(x) * .028, -.045], [x, z], .015, .011, .012), GRAU]);
  for (const [x, z] of hinten) t.push([arm([Math.sign(x) * .028, .052], [x, z], .015, .011, -.012), GRAU]);
  t.push([kiste(.012, .026, .014, 0, -.02, -.066), 0x3a3c40], [kiste(.033, .03, .03, 0, -.034, -.078), 0x2a2b2e], [linse(.0085, .006, 0, -.034, -.095, 0), GLAS]);
  t.push([kiste(.052, .022, .048, 0, .004, .066), 0x3b3e43]);
  const t2 = []; const yv = motoren(t2, vorn, .012, .015, .016, 0x5d6166, 0x5d6166), yh = motoren(t2, hinten, .012, .015, -.008, 0x5d6166, 0x5d6166); t.push(...t2);
  for (const [x, z] of vorn) t.push([stab([x, .016, z], [x, -.008, z], .003, 5), GRAU]);
  return { koerper: t, scheiben: [...scheibenAn(vorn, yv + .002, .076, 0x6c7279), ...scheibenAn(hinten, yh + .002, .076, 0x6c7279).map((s, i) => ({ ...s, k: 2 + i }))], blaetter: 2, spann: .18,
    lichter: [[kiste(.006, .003, .006, .104, .006, -.074), ROT], [kiste(.006, .003, .006, -.104, .006, -.074), ROT], [kiste(.004, .004, .002, 0, .004, .091), GRUEN]] };
}
// DJI FPV: langer dunkler Rumpf, Akku hinten oben, Kamera mit Gimbal vorn, Lichter unter den Armen
function djifpv() {
  const RUMPF = 0x2f3236, t = [[kiste(.07, .05, .16, 0, 0, .008), RUMPF], [kiste(.062, .01, .12, 0, .028, -.01), 0x3a3e43]];
  const o = [[.104, -.084], [-.104, -.084], [-.104, .084], [.104, .084]];
  for (const [x, z] of o) t.push([arm([Math.sign(x) * .03, Math.sign(z) * .045], [x, z], .019, .014, .004), RUMPF], [kiste(.008, .022, .008, x * .93, -.012, z * .93), RUMPF]);
  t.push([kiste(.058, .034, .086, 0, .044, .038), 0x4b4f55], [kiste(.0585, .006, .07, 0, .044, .038), 0xd8d8d8]);
  t.push([kiste(.03, .03, .026, 0, -.004, -.08), 0x161616], [linse(.009, .006, 0, -.002, -.095, 0), GLAS]);
  const y = motoren(t, o, .014, .018, .011, 0x1d1f22);
  return { koerper: t, scheiben: scheibenAn(o, y + .002, .067, 0x222428), blaetter: 3, spann: .19,
    lichter: o.map(([x, z], k) => [kiste(.012, .003, .03, x * .62, -.004, z * .7), VORN.includes(k) ? 0x5ab0ff : ROT]) };
}
const TYPEN = { freestyle, race, whoop, cinewhoop, longrange, mini3, djifpv };

// ---------------------------------------------------------------- Zusammenbau
const KOERPER = new Map();
function teile(profil) {
  const D = blatt(profil), art = TYPEN[D.modell] ? D.modell : 'freestyle';
  if (!KOERPER.has(art)) { const b = TYPEN[art](D); KOERPER.set(art, { ...b, form: bau(b.koerper), propeller: propellerNetz(b.scheiben, b.lichter) }); }
  return KOERPER.get(art);
}
// einpassen(material, name): Bildkette der Karte (neue Grafik: Berlin.einpassen), sonst bleibt das Material von three
export function drohnenModell(profil, { einpassen = null } = {}) {
  const b = teile(profil), stoff = new MeshStandardMaterial({ vertexColors: true, roughness: .5, metalness: .12, side: DoubleSide });
  if (einpassen) einpassen(stoff, 'drohne');
  const koerper = new Mesh(b.form, stoff), prop = new Mesh(b.propeller, propellerStoff(b.blaetter)), g = new Group();
  koerper.name = 'drohne_koerper'; prop.name = 'drohne_propeller'; prop.renderOrder = 2; g.name = 'drohne'; g.add(koerper, prop);
  koerper.receiveShadow = !!einpassen;                                      // neue Grafik: Schatten von Häusern und Brücken fallen auch auf die Drohne (sie selbst wirft keinen)
  const u = prop.material.userData.u, richtung = [-1, 1, -1, 1];          // gegenläufig wie das Giermoment in v8 (x8 · y8)
  g.userData = {
    propeller: prop, koerper, spann: b.spann, profil,
    // motoren: Drehzahl je Motor 0 … 1 wie v8.motors. Das Muster dreht sichtbar mit 2 bis 14 Umdrehungen je Sekunde (Stroboskop), die Scheibe wird mit der Drehzahl dichter
    drehen(motoren, dt) { for (let i = 0; i < 4; i++) { const m = Math.min(1, Math.max(0, motoren[i] ?? 0)); u.uTempo.value[i] = m; u.uWinkel.value[i] = (u.uWinkel.value[i] + richtung[i] * (2 + 12 * m) * 2 * Math.PI * dt) % (2 * Math.PI); } },
    entsorgen() { stoff.dispose(); prop.material.dispose(); }
  };
  return g;
}
export const dreieckeVon = profil => { const b = teile(profil); return (b.form.attributes.position.count + b.propeller.attributes.position.count) / 3; };

// Bodenschatten: die Silhouette von oben (Propellerkreise, Arme, Rumpf), weich gerechnet, liegt flach unter der Drohne und folgt ihrem Kurs.
// Kein echter Schattenwurf: Das Schattenbild der Karten wird nur selten neu gerechnet und hinterließe Geisterschatten
const SCHATTEN = new Map();
function schattenBild(profil) {
  const D = blatt(profil), art = TYPEN[D.modell] ? D.modell : 'freestyle';
  if (SCHATTEN.has(art)) return SCHATTEN.get(art);
  const b = teile(profil), N = 64, s = b.spann * 1.25, roh = new Float32Array(N * N), daten = new Uint8Array(N * N * 4);
  const kreise = b.scheiben.map(k => [k.x, k.z, k.r]);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = ((i + .5) / N * 2 - 1) * s, z = ((j + .5) / N * 2 - 1) * s; let a = 0;
    for (const [mx, mz, r] of kreise) { const d = Math.hypot(x - mx, z - mz); if (d < r) a = Math.max(a, d < r * .25 ? .9 : .45); }
    if (Math.abs(x) < b.spann * .22 && Math.abs(z) < b.spann * .42) a = .95;
    for (const [mx, mz] of kreise) { const l = Math.hypot(mx, mz), t = Math.max(0, Math.min(1, (x * mx + z * mz) / (l * l))); if (Math.hypot(x - mx * t, z - mz * t) < b.spann * .05) a = Math.max(a, .9); }
    roh[j * N + i] = a;
  }
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {                         // weich: 5 × 5 Mittel, zum Rand hin aus
    let summe = 0, n = 0; for (let dj = -2; dj <= 2; dj++) for (let di = -2; di <= 2; di++) { const x = i + di, y = j + dj; if (x >= 0 && y >= 0 && x < N && y < N) { summe += roh[y * N + x]; n++; } }
    const w = Math.round(255 * summe / n); daten.set([w, w, w, 255], (j * N + i) * 4);
  }
  const t = new DataTexture(daten, N, N, RGBAFormat); t.minFilter = t.magFilter = LinearFilter; t.needsUpdate = true;
  const e = { textur: t, halb: s }; SCHATTEN.set(art, e); return e;
}
export function drohnenSchatten(profil) {
  const { textur, halb } = schattenBild(profil), m = new MeshBasicMaterial({ color: 0x000000, alphaMap: textur, transparent: true, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 });
  const netz = new Mesh(new PlaneGeometry(2 * halb, 2 * halb).rotateX(-Math.PI / 2), m); netz.name = 'drohne_schatten'; netz.renderOrder = 1; netz.matrixAutoUpdate = false;
  const vorn = new Vector3(), n = new Vector3(), r = new Vector3(), h = new Vector3();
  netz.userData = {
    // d = Drohne (p, q), welt = Karte (height, normale). Stärke nimmt mit der Höhe ab, ab 8 m ist er weg
    setzen(d, welt) {
      const boden = welt.height(d.p.x, d.p.z, d.p.y), hoehe = d.p.y - boden, a = Math.max(0, 1 - hoehe / 8);
      netz.visible = a > .01 && hoehe > -.05; if (!netz.visible) return;
      const no = welt.auf ? null : welt.normale?.(d.p.x, d.p.z); n.set(no?.[0] ?? 0, no?.[1] ?? 1, no?.[2] ?? 0).normalize();   // auf Dächern (welt.auf) flach
      vorn.set(0, 0, -1).applyQuaternion(d.q); if (Math.abs(vorn.y) > .9) vorn.set(0, 1, 0).applyQuaternion(d.q).multiplyScalar(-Math.sign(vorn.y));
      vorn.addScaledVector(n, -vorn.dot(n)); if (vorn.lengthSq() < 1e-6) vorn.set(0, 0, -1); vorn.normalize(); r.crossVectors(vorn, n).normalize();
      const k = 1 + hoehe * .07; h.copy(vorn).negate();
      netz.matrix.makeBasis(r.multiplyScalar(k), n, h.multiplyScalar(k)).setPosition(d.p.x, boden + .02, d.p.z); netz.matrixWorldNeedsUpdate = true;
      m.opacity = .55 * a;
    },
    entsorgen() { m.dispose(); netz.geometry.dispose(); }
  };
  return netz;
}
