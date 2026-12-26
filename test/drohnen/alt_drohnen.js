// Stand vor „Sanft landen“ (git 22a22c3, src/drohnen.js unverändert). Nur für test/drohnen.cjs (Schalter aus und Abprallen wie vorher), nie ins Spiel.
// Drohnenblatt: alle Flugwerte je Profil an einer Stelle. game.js (Klasse v8, Assistenzmodell I7, Gaskurve pe, Aufprall in w8),
// src/vorschau.js (Lehrer und Flugbahn), src/berlin.js (Trefferradius der Welt) und src/drohne3d.js (Modell) lesen nur von hier.
// Achsen der Drohne wie in game.js: x = rechts (Nicken), y = oben (Gieren), z = hinten (Rollen), vorn ist −z.
//
// Die sechs alten Profile (miniC … acro) teilen die Physik des 5″-Freestyle-Quads von früher und fliegen damit bitgenau wie vor dem Blatt
// (test/drohnen.cjs vergleicht Schritt für Schritt mit dem Stand aus git). Die neuen Typen und woher ihre Werte kommen: docs/BERICHT-drohnen.md.
//
// Felder:
//   name, kurz, familie, modus, klasse ('kamera' | 'fpv' | 'acro'), modell (Name in src/drohne3d.js), text (Eigenart in einem Satz)
//   masse kg mit Akku · schub N je Motor bei Vollgas · arm m Motorabstand zur Mitte je Achse · gierHebel m Giermoment je N Schubunterschied
//   leerlauf Anteil der Höchstdrehzahl · traegheit kg·m² um x, y, z · regler Verstärkung der Drehratenregelung 1/s je Achse
//   drehDaempfung N·m·s je Achse · motorAuf, motorAb Zeitkonstanten der Motordrehzahl in s
//   widerstand: quer, laengs, hoch = quadratisch in kg/m je Körperachse x, z, y · hochLinear kg/s · rotor = Rotorwiderstand je N Schub in s/m
//   anstroemung [je m/s, unten, oben]: Schubfaktor 1 − v_axial · je, begrenzt · radius m (Aufprall, Torrahmen, Welt)
//   hilfe (nur Kameradrohne und FPV mit Hilfe): Werte des Assistenzmodells I7, früher h5(…) in game.js
//   leistung { vmax m/s, aquer m/s², along m/s² }: was ein guter Pilot sauber ausfliegt (Vorgabezeit der Ideallinie). Alte Profile wie bisher in der Linie,
//     neue Typen im selben Verhältnis zu ihren gemessenen Grenzen wie der 5″ Freestyle (node test/drohnen.cjs --werte, docs/BERICHT-drohnen.md)
//   abprall { bis m/s, rest }: bis zu diesem Tempo prallt die Drohne von Hindernissen ab statt abzustürzen, rest = verbleibender Anteil des Tempos
//   kamera: Kamerawinkel in Grad, mit dem der Typ beim ersten Mal startet (Acro). folge, schubFolge: Vorschau (50 Schritte je s) für den Lehrer,
//     je Schritt 1 − exp(−0,02 s / τ) mit τ wie beim 5″ Freestyle aus der gemessenen Drehraten-Antwort (τ = 1,15 · t63) und den Motorzeiten (τ = 1,34 · Mittel aus motorAuf und motorAb)

const FREESTYLE = {
  masse: .735, schub: 11.2, arm: .079, gierHebel: .016, leerlauf: .07,
  traegheit: [.0033, .005, .0027], regler: [34, 23, 34], drehDaempfung: [65e-5, .0015, 65e-5], motorAuf: .018, motorAb: .025,
  widerstand: { quer: .012, laengs: .009, hoch: .015, hochLinear: .055, rotor: .012 }, anstroemung: [.011, .44, 1.12], radius: .155,
  folge: .36, schubFolge: .5
};
// Assistenzmodell: Tempo, Steigen, Sinken, Gieren °/s, Neigungsgrenze °, Beschleunigung, Ansprechen. Die übrigen Werte waren früher fest in I7
const hilfe = (mini, speed, up, down, yaw, limit, accel, response) => ({
  speed, up, down, yaw, limit, accel, response, mini,
  vorhalt: .22, halten: 1.75, hoehe: 5, sinken: 7.2, steigen: mini ? 6 : 11, lage: mini ? 6 : 9, drehMax: 5, traege: mini ? .2 : .14
});
const mini = (modus, h, leistung) => ({ name: 'Mini 3 · ' + modus, kurz: 'Mini 3', familie: 'Mini 3', modus, klasse: 'kamera', modell: 'mini3', ...FREESTYLE, hilfe: h, leistung, kamera: 30 });
const fpv = (modus, h, leistung) => ({ name: 'DJI FPV · ' + modus, kurz: 'DJI FPV', familie: 'DJI FPV', modus, klasse: 'fpv', modell: 'djifpv', ...FREESTYLE, hilfe: h, leistung, kamera: 30 });

export const DROHNEN = {
  miniC: mini('Cine', hilfe(true, 6, 2, 1.5, 30, 25, 2.4, 1.6), { vmax: 6, aquer: 3, along: 2 }),
  miniN: mini('Normal', hilfe(true, 10, 3, 3, 75, 25, 4, 2), { vmax: 10, aquer: 4, along: 3 }),
  miniS: mini('Sport', hilfe(true, 16, 5, 3.5, 130, 40, 6.2, 2.3), { vmax: 16, aquer: 6, along: 5 }),
  fpvN: fpv('Normal', hilfe(false, 15, 8, 7, 125, 38, 5.9, 2.2), { vmax: 15, aquer: 6, along: 6 }),
  fpvS: fpv('Sport', hilfe(false, 27, 15, 10, 180, 65, 10.8, 2.6), { vmax: 27, aquer: 10, along: 9 }),
  acro: {
    name: '5\u2033 Freestyle · Acro', kurz: '5\u2033 Freestyle', familie: 'Freestyle', modus: 'Acro', klasse: 'acro', modell: 'freestyle', ...FREESTYLE,
    leistung: { vmax: 38, aquer: 18, along: 16 }, kamera: 30, text: 'Der Allrounder: kräftig, gutmütig, mit GoPro obendrauf.'
  },
  // Neue Typen, alle Acro. Werte siehe docs/BERICHT-drohnen.md (Herleitung aus Herstellerdaten und Messungen der Szene)
  whoop: {
    name: 'Tinywhoop · Acro', kurz: 'Tinywhoop', familie: 'Tinywhoop', modus: 'Acro', klasse: 'acro', modell: 'whoop',
    text: '30 g mit Schutzringen: schwebt, bremst von selbst und prallt bei langsamem Anstoß ab.',
    masse: .03, schub: .29, arm: .023, gierHebel: .0045, leerlauf: .07,
    traegheit: [1.6e-5, 2.6e-5, 1.5e-5], regler: [55, 36, 55], drehDaempfung: [6.4e-6, 1.3e-5, 6e-6], motorAuf: .01, motorAb: .014,
    widerstand: { quer: .0026, laengs: .0024, hoch: .003, hochLinear: .006, rotor: .03 }, anstroemung: [.028, .44, 1.12], radius: .045,
    leistung: { vmax: 13.5, aquer: 14, along: 7 }, abprall: { bis: 3.5, rest: .35 }, kamera: 15, folge: .55, schubFolge: .71
  },
  cinewhoop: {
    name: 'Cinewhoop · Acro', kurz: 'Cinewhoop', familie: 'Cinewhoop', modus: 'Acro', klasse: 'acro', modell: 'cinewhoop',
    text: '3″ mit Schutzringen und GoPro: ruhig und schwer, für weiche Fahrten nah an Wänden.',
    masse: .35, schub: 3.9, arm: .05, gierHebel: .011, leerlauf: .07,
    traegheit: [.0012, .002, .001], regler: [24, 16, 24], drehDaempfung: [4e-4, 8e-4, 3.3e-4], motorAuf: .026, motorAb: .034,
    widerstand: { quer: .011, laengs: .01, hoch: .014, hochLinear: .03, rotor: .025 }, anstroemung: [.016, .44, 1.12], radius: .09,
    leistung: { vmax: 23, aquer: 15, along: 10 }, abprall: { bis: 1.6, rest: .25 }, kamera: 20, folge: .27, schubFolge: .39
  },
  race: {
    name: '5\u2033 Race · Acro', kurz: '5\u2033 Race', familie: 'Race', modus: 'Acro', klasse: 'acro', modell: 'race',
    text: 'Leicht, flach, enorm viel Schub: sehr direkt und schnell, verzeiht wenig.',
    masse: .48, schub: 15.3, arm: .076, gierHebel: .015, leerlauf: .07,
    traegheit: [.0021, .0034, .0018], regler: [46, 31, 46], drehDaempfung: [4.2e-4, .00103, 3.6e-4], motorAuf: .013, motorAb: .017,
    widerstand: { quer: .0085, laengs: .0062, hoch: .012, hochLinear: .045, rotor: .01 }, anstroemung: [.0095, .44, 1.12], radius: .14,
    leistung: { vmax: 47, aquer: 26, along: 27 }, kamera: 40, folge: .43, schubFolge: .63
  },
  longrange: {
    name: '7\u2033 Long Range · Acro', kurz: '7\u2033 Long Range', familie: 'Long Range', modus: 'Acro', klasse: 'acro', modell: 'longrange',
    text: 'Ein Kilo mit langen Propellern: viel Schwung, träge in Drehungen, ruhig am Berg.',
    masse: 1, schub: 13.5, arm: .111, gierHebel: .022, leerlauf: .07,
    traegheit: [.0095, .016, .0085], regler: [18, 12, 18], drehDaempfung: [.0016, .004, .0014], motorAuf: .034, motorAb: .046,
    widerstand: { quer: .0085, laengs: .0063, hoch: .012, hochLinear: .07, rotor: .01 }, anstroemung: [.012, .44, 1.12], radius: .2,
    leistung: { vmax: 41, aquer: 17, along: 14 }, kamera: 28, folge: .21, schubFolge: .31
  }
};

// Gruppen für die Auswahl im Menü, in der Pause und im Setup
export const GRUPPEN = [['kamera', 'Kameradrohne'], ['fpv', 'FPV mit Hilfe'], ['acro', 'Acro']];
// Reihenfolge in der Auswahl: in jeder Gruppe nach Größe
export const REIHE = ['miniC', 'miniN', 'miniS', 'fpvN', 'fpvS', 'whoop', 'cinewhoop', 'acro', 'race', 'longrange'];
export const blatt = profil => DROHNEN[profil] ?? DROHNEN.acro;

// Vektor aus der Welt ins Körpersystem der Drohne: mit der Lage q umgekehrt drehen (v' = v + w·t + u × t, t = 2 u × v, u = −q.xyz)
function insKoerper(q, x, y, z) {
  const ux = -q.x, uy = -q.y, uz = -q.z, tx = 2 * (uy * z - uz * y), ty = 2 * (uz * x - ux * z), tz = 2 * (ux * y - uy * x);
  return [x + q.w * tx + uy * tz - uz * ty, y + q.w * ty + uz * tx - ux * tz, z + q.w * tz + ux * ty - uy * tx];
}
// Abprallen (Typen mit abprall, also die Whoops mit ihren Schutzringen). Ruft game.js auf, wenn w8.check einen Aufprall meldet.
// Zählt nur das Tempo senkrecht zur getroffenen Fläche: Wer schräg an der Wand entlangschrammt, prallt ab, wer frontal mit mehr als abprall.bis anstößt, stürzt ab.
// Die Drohne kommt zurück an die freie Stelle vor dem Schritt (vorher), das Tempo zur Fläche wird gespiegelt und gedämpft, dazu ein kleiner Dreher wie beim echten Anstoß.
// Liegt sie gekippt am Boden (kopfüber, auf der Seite) und stößt 2 s lang ohne Pause an, ist der Flug vorbei wie bei den anderen Typen. Bis dahin lässt sie sich
// mit einer kräftigen Rolle wieder auf die Kufen drehen, wie mit dem Turtle-Modus echter Whoops.
// true = abgeprallt, weiterfliegen; false = Absturz wie bisher
export function abprallen(d, welt, vorher, was) {
  const a = blatt(d.cfg.profile).abprall; if (!a || was === 'Kartenrand' || was === 'Wasser') return false;
  const R = welt.radius, p = d.p, v = d.v, n = [0, 0, 0];
  if (welt.hit(p.x, p.y, p.z)) {
    // Hindernis: Welche Richtung des letzten Schritts führt hinein? Je Achse nur diesen Teil des Schritts gehen und prüfen
    const schritt = [p.x - vorher.x, p.y - vorher.y, p.z - vorher.z];
    for (let k = 0; k < 3; k++) {
      const q = [vorher.x, vorher.y, vorher.z]; q[k] += schritt[k];
      if (schritt[k] && welt.hit(q[0], q[1], q[2])) n[k] = -Math.sign(schritt[k]);
    }
    if (!n[0] && !n[1] && !n[2]) { const l = Math.hypot(...schritt) || 1; for (let k = 0; k < 3; k++) n[k] = -schritt[k] / l; }   // genau auf eine Ecke: zurück, woher sie kam
    p.x = vorher.x; p.y = vorher.y; p.z = vorher.z;
  } else {
    // Boden, Hang oder Dach: Fläche unter der Drohne, Normale aus dem Gelände (flach, wo die Karte keins hat)
    const g = welt.height(p.x, p.z, p.y + R), m = (!welt.auf && welt.normale?.(p.x, p.z)) || [0, 1, 0];   // auf Dächern (welt.auf) flach
    n[0] = m[0]; n[1] = m[1]; n[2] = m[2]; p.y = Math.max(p.y, g + R + .002);
    // Am Boden: Seit wann ohne Pause (Abstand unter 0,25 s) und gekippt? Aufrecht oder nach einer Pause beginnt die Zählung neu
    const t = d.elapsed, seit = t - d.amBodenZuletzt; if (d.normal.y >= .92 || !(seit >= 0 && seit < .25)) d.amBodenSeit = t; d.amBodenZuletzt = t;
    if (t - d.amBodenSeit > 2) return false;
  }
  const l = Math.hypot(n[0], n[1], n[2]) || 1; n[0] /= l; n[1] /= l; n[2] /= l;
  const hinein = -(v.x * n[0] + v.y * n[1] + v.z * n[2]); if (hinein > a.bis) return false;
  if (welt.hit(p.x, p.y, p.z)) return false;                                     // eingeklemmt: kein Platz zum Abprallen
  if (hinein > 0) {
    const k = hinein * (1 + a.rest);
    v.x += n[0] * k; v.y += n[1] * k; v.z += n[2] * k;
    // Reibung an der Fläche und ein Dreher um die Achse quer zu Fläche und Bewegung, wie es die Ringe beim Anstoß tun. Gerechnet in der Welt
    // (um waagerechte Achsen stärker als um die Hochachse), dann ins Körpersystem der Drohne gedreht, in dem v8 die Drehrate w führt
    v.x *= .85; v.y *= .85; v.z *= .85;
    const s = Math.min(9, hinein * 2.2), dreh = insKoerper(d.q, (n[2] * v.y - n[1] * v.z) * .3 * s, (n[0] * v.z - n[2] * v.x) * .1 * s, (n[1] * v.x - n[0] * v.y) * .3 * s);
    d.w.x += dreh[0]; d.w.y += dreh[1]; d.w.z += dreh[2];
  }
  d.speed = Math.hypot(v.x, v.y, v.z); return true;
}
