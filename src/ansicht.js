// Ansicht im Flug (E1.ansicht): 'fpv' aus der Drohne (setzt game.js selbst, unverändert), 'verfolger' hinter und über der Drohne,
// 'sicht' vom Boden wie beim Sichtflug: fest am Startpunkt in Augenhöhe, Blick immer zur Drohne, die Brennweite wächst mit dem Abstand.
// Dazu das Modell der Drohne (src/drohne3d.js) in der Szene der Karte, nur außerhalb von FPV sichtbar, mit Bodenschatten.
// Die Kamera prüft ihren Platz an der Welt der Karte (welt.hit, welt.height): Vor Wänden, Dächern und Gelände rückt sie an die Drohne heran.
import { Vector3 } from 'three';
import { blatt } from './drohnen.js';
import { drohnenModell, drohnenSchatten } from './drohne3d.js';

export const ANSICHTEN = ['fpv', 'verfolger', 'sicht'];
export const NAMEN = { fpv: 'FPV', verfolger: 'Verfolger', sicht: 'Sichtflug' };
export const naechste = a => ANSICHTEN[(ANSICHTEN.indexOf(a) + 1) % ANSICHTEN.length];
export const gueltig = a => ANSICHTEN.includes(a) ? a : 'fpv';

const GRAD = 180 / Math.PI, OBEN = new Vector3(0, 1, 0), klemme = (x, a, b) => x < a ? a : x > b ? b : x, glatt = (a, b, x) => { const t = klemme((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const nase = new Vector3(), dach = new Vector3(), wunsch = new Vector3(), weg = new Vector3(), ziel = new Vector3(), dreh = new Vector3(), punkt = new Vector3(), blick = new Vector3(), mitte = new Vector3();
// Zustand der Kamera zwischen den Bildern
const z = { richtung: new Vector3(0, 0, -1), neigung: 0, abstand: 0, steil: .32, auge: new Vector3(), blick: new Vector3(), pilot: new Vector3(), fov: 50, frisch: true, nah: false };
// Höchste Drehrate der Verfolgerkamera um die Hochachse: 3 rad/s (172°/s), auch wenn die Flugrichtung springt (Abprallen, Wende im Stand)
const DREH_MAX = 3;
// Höhe der Kamera über der Drohne je Meter Abstand: 0,32 (gut 17°) im freien Raum, steiler bis fast senkrecht darüber, wenn hinten eine Wand steht
const STEIL = [.32, .8, 1.6, 3, 6];

// Sichtfeld der Verfolgerkamera: horizontal 85° wie eine Actionkamera, daraus das senkrechte für das Seitenverhältnis
export const sichtfeld = aspekt => 2 * Math.atan(Math.tan(42.5 / GRAD) / aspekt) * GRAD;
export const sichtfeldFuer = (art, aspekt) => art === 'sicht' ? z.fov : sichtfeld(aspekt);

// Ist dieser Punkt frei? Abstand zu Wänden, Dächern, Kuppeln und zum Boden (Gelände oder landbare Fläche darunter).
// 0,25 m: so weit reichen die Ecken der Nahebene (near 0,2) über die Kamera hinaus, und so weit trägt das 12-m-Raster von w8 in die Nachbarzelle
const frei = (welt, x, y, k) => !welt.hit(x, y, k, .25) && y > welt.height(x, k, y + .3) + .3;
// Wie weit von der Drohne a in Richtung b (Einheitsvektor), höchstens bis l, kann die Kamera stehen? Proben alle 15 cm: Die Sichtlinie
// darf Wände und Boden nur nicht berühren (3 cm, 2 cm: die Drohne fliegt dicht an Wänden und knapp über dem Boden), der Platz der Kamera
// selbst braucht den vollen Abstand von frei(). Antwort: die weiteste solche Probe vor der ersten verdeckten, sonst 0
function freiBis(welt, a, b, l) {
  const n = Math.max(2, Math.ceil(l / .15)); let gut = 0;
  for (let i = 1; i <= n; i++) {
    const s = l * i / n, x = a.x + b.x * s, y = a.y + b.y * s, k = a.z + b.z * s;
    if (welt.hit(x, y, k, .03) || y <= welt.height(x, k, y + .3) + .02) break;
    if (frei(welt, x, y, k)) gut = s;
  }
  return gut;
}
// halbe Spannweite bis zur Propellerspitze: vom Modell in der Szene, ohne passendes Modell (Prüfungen) aus dem Aufprallradius
const spann = D => modell && blatt(modell.userData.profil).modell === D.modell ? modell.userData.spann : 1.13 * D.radius;   // modell: siehe unten (Vorrat je Karte)
const ebene = (v, aus) => { const l = Math.hypot(v.x, v.z); return l > 1e-6 ? aus.set(v.x / l, 0, v.z / l) : null; };

// Beim Start, Neustart, Zurückspulen und Umschalten: Kamera springt an ihren Platz. start = true: auch den Platz des Piloten neu wählen
export function neu(d, welt, start = true) {
  z.frisch = true;
  nase.set(0, 0, -1).applyQuaternion(d.q); if (!ebene(nase, z.richtung)) z.richtung.set(0, 0, -1);
  if (start || !z.pilotGesetzt) pilotSetzen(d, welt);
}
// Pilot steht 3,5 m hinter dem Start (sonst seitlich, davor oder näher) auf dem Boden oder Dach darunter, Augen 1,7 m darüber, freie Sicht zur Drohne.
// Startet die Drohne hoch in der Luft (Berlin: 26 bis 220 m), stünde er senkrecht darunter und sähe nur den Bauch vor dem Himmel:
// dann steht er wie auf einem Dach auf Höhe des Starts, die Augen 0,5 m über der Drohne
function pilotSetzen(d, welt) {
  const p = d.p, v = z.richtung, r = { x: -v.z, z: v.x }, kandidaten = [[-3.5, 0], [-2, 0], [0, 3], [0, -3], [-2.5, 2.5], [-2.5, -2.5], [3, 0], [-1, 0], [0, 0]];
  for (const [vor, seit] of kandidaten) {
    const x = p.x + v.x * vor + r.x * seit, k = p.z + v.z * vor + r.z * seit, boden = welt.height(x, k, p.y + .5), y = p.y - boden > 4 ? p.y + .5 : boden + 1.7;
    if (!frei(welt, x, y, k)) continue;
    punkt.set(x, y, k); weg.subVectors(punkt, p); const l = weg.length(); if (l > .3) { weg.divideScalar(l); if (freiBis(welt, p, weg, l) < l - .2) continue; }   // freie Sicht von der Drohne zum Auge
    z.pilot.copy(punkt); z.pilotGesetzt = true; return;
  }
  z.pilot.set(p.x - v.x * .6, p.y + .5, p.z - v.z * .6); z.pilotGesetzt = true;
}

// Ein Bild der Außenansicht. kamera = PerspectiveCamera des Spiels, d = Drohne (v8), welt = J2.terrain, dt in s
export function folgen(kamera, d, welt, dt, art) {
  if (art === 'sicht') return sichtflug(kamera, d, welt, dt);
  const D = blatt(d.cfg.profile), g = D.radius, v = d.v, tempo = v.length(), waag = Math.hypot(v.x, v.z), drehrate = d.w.length();
  // Wohin schaut die Kamera? Bei Fahrt die Flugrichtung, langsam die Nase. In Saltos, Rollen und schnellen Drehungen bleibt sie stehen: ruhiges Bild
  nase.set(0, 0, -1).applyQuaternion(d.q); dach.set(0, 1, 0).applyQuaternion(d.q);
  const wv = glatt(1.5, 6, waag), wn = (1 - wv) * (dach.y > .35 && drehrate < 4 ? 1 : 0);
  wunsch.set(0, 0, 0); if (wv > 0) wunsch.addScaledVector(ebene(v, weg), wv); if (wn > 0 && ebene(nase, weg)) wunsch.addScaledVector(weg, wn);
  if (wunsch.lengthSq() > 1e-4) {
    // als Winkel um die Hochachse: geglättet (0,28 s) und höchstens DREH_MAX, genau umgekehrt dreht sie über die Seite
    const alt = Math.atan2(z.richtung.x, z.richtung.z); let um = Math.atan2(wunsch.x, wunsch.z) - alt; um -= Math.round(um / (2 * Math.PI)) * 2 * Math.PI;
    if (!z.frisch) um = klemme(um * (1 - Math.exp(-dt / .28)), -DREH_MAX * dt, DREH_MAX * dt);
    z.richtung.set(Math.sin(alt + um), 0, Math.cos(alt + um));
  }
  // Neigung: Steigen und Stürzen schaut die Kamera bis 35° mit, im Stand waagerecht, geglättet (0,25 s)
  const neigung = glatt(3, 12, tempo) * klemme(Math.atan2(v.y, Math.max(waag, .1)), -.6, .6);
  z.neigung = z.frisch ? neigung : z.neigung + (neigung - z.neigung) * (1 - Math.exp(-dt / .25));
  const cn = Math.cos(z.neigung), sn = Math.sin(z.neigung);
  ziel.set(z.richtung.x * cn, sn, z.richtung.z * cn);                                 // Blickrichtung
  const soll = (.35 + 6 * spann(D)) * (1 + Math.min(.3, tempo / 130));                // Abstand je nach Spannweite der Drohne (5″: 1,4 m), mit dem Tempo etwas weiter
  mitte.copy(d.p);
  // Platz prüfen: Weg von der Drohne zur Kamera frei? Sonst steiler von oben (sofort), zurück in die flache Lage weich
  let wahl = STEIL[0], best = -1;
  for (const steil of STEIL) { dreh.copy(ziel).multiplyScalar(-1).addScaledVector(OBEN, steil).normalize(); const m = freiBis(welt, mitte, dreh, soll * 1.03); if (m > best + .05) { best = m; wahl = steil; } if (m >= soll * .6) break; }
  z.steil = z.frisch || wahl > z.steil ? wahl : z.steil + (wahl - z.steil) * (1 - Math.exp(-dt / .6));
  weg.copy(ziel).multiplyScalar(-1).addScaledVector(OBEN, z.steil).normalize();        // von der Drohne zur Kamera
  const l = Math.min(soll, freiBis(welt, mitte, weg, soll * 1.03));
  z.abstand = z.frisch || l < z.abstand ? l : z.abstand + (l - z.abstand) * (1 - Math.exp(-dt / .5));   // heran sofort, zurück weich
  punkt.copy(mitte).addScaledVector(weg, z.abstand);
  // Die Kamera hängt fest am Versatz zur Drohne (kein Nachziehen: das ließe sie bei Tempo in Wände schwingen). Ruhig macht sie die geglättete Richtung
  z.auge.copy(punkt); kamera.position.copy(punkt);
  // Blickpunkt: die Drohne und etwas voraus, die Drohne sitzt so knapp unter der Bildmitte
  blick.copy(d.p).addScaledVector(ziel, soll * .45).addScaledVector(OBEN, soll * .06);
  kamera.up.copy(OBEN); kamera.lookAt(blick); z.nah = z.abstand < g * 1.8; z.frisch = false;
}

function sichtflug(kamera, d, welt, dt) {
  const D = blatt(d.cfg.profile), l = z.pilot.distanceTo(d.p);
  // Blickpunkt: die Drohne, vorgehalten um die Glättung (0,07 s): Ein schneller Vorbeiflug zieht den Blick sonst hinter der Drohne her aus dem Bild
  ziel.copy(d.p).addScaledVector(d.v, .07);
  if (z.frisch) z.blick.copy(ziel); else z.blick.lerp(ziel, 1 - Math.exp(-dt / .07));
  // Verlässt die Drohne trotzdem die mittleren 60 % des Bildes (Abprallen, harte Wende nah am Piloten), springt der Blick mit
  weg.subVectors(d.p, z.pilot); blick.subVectors(z.blick, z.pilot); if (weg.angleTo(blick) > .3 * z.fov / GRAD) z.blick.copy(ziel);
  // Brennweite: Die Drohne (Spannweite) füllt ein Achtel der Bildhöhe, je weiter weg, desto enger (bis 5°), nah höchstens 60° senkrecht.
  // Weiter wird es sofort (die Drohne kommt näher und darf nicht aus dem Bild laufen), enger weich (0,35 s)
  const fov = klemme(2 * Math.atan(8 * spann(D) / Math.max(l, .5)) * GRAD, 5, 60);
  z.fov = z.frisch || fov > z.fov ? fov : z.fov + (fov - z.fov) * (1 - Math.exp(-dt / .35));
  kamera.position.copy(z.pilot); kamera.up.copy(OBEN);
  // Senkrecht über dem Piloten wäre lookAt unbestimmt: höchstens 85° nach oben oder unten
  blick.subVectors(z.blick, z.pilot); const h = Math.hypot(blick.x, blick.z), grenze = Math.tan(85 / GRAD) * Math.max(h, 1e-3);
  if (Math.abs(blick.y) > grenze) { if (h < 1e-3) blick.x = 1e-3; blick.y = Math.sign(blick.y) * Math.tan(85 / GRAD) * Math.max(Math.hypot(blick.x, blick.z), 1e-3); }
  kamera.lookAt(blick.add(z.pilot));
  if (Math.abs(kamera.fov - z.fov) > .01) { kamera.fov = z.fov; kamera.updateProjectionMatrix(); }
  z.nah = false; z.frisch = false;
}

// ---------------------------------------------------------------- Wo steht die Drohne im Bild?
// Mitte x, y und halbe Spannweite r in Seitenpixeln (wie die Flughilfen), null hinter der Kamera. Für die Flughilfen (training.js) und den Ring im Sichtflug
const imAuge = new Vector3(), imSchirm = new Vector3();
export function imBild(kamera, d, aus = {}) {
  kamera.updateMatrixWorld(); imAuge.copy(d.p).applyMatrix4(kamera.matrixWorldInverse); if (imAuge.z > -.05) return null;
  imSchirm.copy(d.p).project(kamera); const B = innerWidth / 2, H = innerHeight / 2;
  aus.x = B + imSchirm.x * B; aus.y = H - imSchirm.y * H; aus.r = spann(blatt(d.cfg.profile)) / -imAuge.z * H / Math.tan(kamera.fov / 2 / GRAD); return aus;
}
// Ring um die Drohne, wenn sie im Bild schmaler als etwa 18 px ist (Sichtflug: Mini 3 ab rund 90 m, Tinywhoop ab 25 m): dünn, ohne Füllung,
// blendet zwischen 9 und 6 px halber Spannweite ein
let ringTeil = null; const ringStand = { an: false, t: '', o: '' }, ringOrt = {};
function ringSetzen(kamera, d) {
  ringTeil ??= typeof document < 'u' ? document.getElementById('drohnenRing') : null; if (!ringTeil) return;
  const f = sichtbar && !z.nah ? imBild(kamera, d, ringOrt) : null, an = !!f && f.r < 9 && Math.abs(f.x - innerWidth / 2) < innerWidth * .6 && Math.abs(f.y - innerHeight / 2) < innerHeight * .6;
  if (an !== ringStand.an) { ringStand.an = an; ringTeil.hidden = !an; } if (!an) return;
  const t = `translate(${f.x.toFixed(1)}px,${f.y.toFixed(1)}px)`, o = klemme((9 - f.r) / 3, 0, 1).toFixed(2);
  if (t !== ringStand.t) { ringStand.t = t; ringTeil.style.transform = t; } if (o !== ringStand.o) { ringStand.o = o; ringTeil.style.opacity = o; }
}

// ---------------------------------------------------------------- Modell in der Szene
// Je Karte ein Vorrat: Modell und Schatten eines Profils entstehen beim ersten Gebrauch und bleiben bis zum Kartenwechsel in der Szene (unsichtbar, wenn
// gerade ein anderes Profil fliegt). So bleiben ihre Programme übersetzt, und neue Profile teilen sie (gleiche Shader). Früher entstanden sie bei jedem
// Wechsel neu, das alte Programm wurde freigegeben, und das erste Bild mit dem Bodenschatten stand danach bis zu 0,5 s.
let modell = null, schatten = null, szene = null, vorrat = new Map(), offen = [], vorzeichnen = [], sichtbar = false;
// sz = J2.szene (neue Grafik) oder g0 (alte), einpassen = Berlin.einpassen oder null. Übersetzt die Shader nebenher und zeichnet neue Teile beim nächsten Bild einmal mit
export function einsetzen(sz, profil, einpassen, w4, kamera) {
  if (sz !== szene) entfernen();
  szene = sz; let paar = vorrat.get(profil);
  if (!paar) {
    paar = { modell: drohnenModell(profil, { einpassen }), schatten: drohnenSchatten(profil) }; vorrat.set(profil, paar);
    paar.modell.visible = paar.schatten.visible = false; sz.add(paar.modell, paar.schatten); vorzeichnen.push(paar);
    // Das Versprechen merken: Erst wenn three fertig ist, dürfen die Materialien freigegeben werden (sonst fragt es ein freigegebenes Programm ab)
    for (const o of [paar.modell, paar.schatten]) { const p = w4?.compileAsync?.(o, kamera, sz); if (p) offen.push(p.catch(() => {})); }
  }
  if (modell && modell !== paar.modell) modell.visible = schatten.visible = false;
  modell = paar.modell; schatten = paar.schatten; zeigen(sichtbar);
  return modell;
}
// Beim Kartenwechsel, bevor die Karte aufräumt: alle Modelle aus der Szene nehmen, freigeben, sobald three mit dem Übersetzen fertig ist.
// Das Versprechen erfüllt sich dann (höchstens nach 3 s): game.js wartet darauf, bevor es den Renderer tauscht. Sonst fragte compileAsync den schon
// freigegebenen Renderer ab („Cannot read properties of undefined (reading 'isReady')“, Kartenwechsel kurz nach dem Laden, etwa Parcours → Taste 7)
export function entfernen() {
  const alt = [...vorrat.values()], s = szene, warten = offen;
  vorrat = new Map(); offen = []; vorzeichnen = []; modell = schatten = szene = null; zeigen(false);
  for (const p of alt) s?.remove(p.modell, p.schatten);
  // Ein Fehler beim Freigeben darf den Kartenwechsel nicht abbrechen (game.js wartet hierauf): nur melden, wie vor dem Warten
  const fertig = Promise.all(warten).then(() => { for (const p of alt) { p.modell.userData.entsorgen(); p.schatten.userData.entsorgen(); } })
    .catch(e => console.warn('Ansicht: Freigeben beim Kartenwechsel fehlgeschlagen', e));
  return warten.length ? Promise.race([fertig, new Promise(ok => setTimeout(ok, 3000))]) : fertig;
}
// Einmal mitzeichnen, bevor es zählt: Metal (iPhone, Mac) übersetzt ein Programm erst beim ersten echten Zeichnen ganz, das kostete mitten im Flug bis zu 0,5 s.
// game.js ruft vor dem Zeichnen vorbereiten(kamera) und danach nachbereiten(). Was schon sichtbar ist, bleibt, wo es ist; das Übrige steht für dieses
// eine Bild 2 m hinter der Kamera (gezeichnet, aber kein Pixel im Bild). Ohne Ausschnittprüfung, damit three es wirklich zeichnet
const hinten = new Vector3(), gemerkt = [];
export function vorbereiten(kamera) {
  if (!vorzeichnen.length || !szene) return false;
  hinten.set(0, 0, 2).applyQuaternion(kamera.quaternion).add(kamera.position);
  for (const { modell: m, schatten: s } of vorzeichnen) {
    gemerkt.push([m, m.visible, m.position.clone(), s, s.visible, s.matrix.clone()]);
    if (!m.visible) { m.visible = true; m.position.copy(hinten); }
    if (!s.visible) { s.visible = true; s.matrix.makeTranslation(hinten.x, hinten.y, hinten.z); s.matrixWorldNeedsUpdate = true; }
    for (const o of [m.userData.koerper, m.userData.propeller, s]) o.frustumCulled = false;
  }
  vorzeichnen = []; return true;
}
export function nachbereiten() {
  for (const [m, mv, mp, s, sv, sm] of gemerkt) {
    m.visible = mv; m.position.copy(mp); s.visible = sv; s.matrix.copy(sm); s.matrixWorldNeedsUpdate = true;
    for (const o of [m.userData.koerper, m.userData.propeller, s]) o.frustumCulled = true;
  }
  gemerkt.length = 0;
}
export function zeigen(an) {
  sichtbar = an; if (modell) { modell.visible = an; schatten.visible = an; }
  if (!an && ringTeil && ringStand.an) { ringStand.an = false; ringTeil.hidden = true; }
}
// Jedes Bild nach der Physik und nach folgen(): Lage, Propeller, Schatten, Ring. Ganz nah (Kamera an der Wand) blendet das ganze Modell aus,
// sonst steckt das Bild im Körper oder die Propellerscheiben füllen es
export function bewegen(d, welt, dt, kamera) {
  if (!modell || !sichtbar) return;
  modell.position.copy(d.p); modell.quaternion.copy(d.q); modell.userData.drehen(d.motors, dt); modell.visible = !z.nah;
  schatten.userData.setzen(d, welt);
  if (kamera) ringSetzen(kamera, d);
}
export const modellJetzt = () => modell;
export const vorratJetzt = () => ({ profile: [...vorrat.keys()], offen: offen.length, vorzeichnen: vorzeichnen.length });
export const zustand = z;
