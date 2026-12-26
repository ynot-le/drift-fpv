// Vorausschau: wohin fliegt die Drohne, wenn nichts passiert, und welche Hebelbewegung bringt sie heil davon?
// Vereinfachte Flugphysik aus game.js (dort 360 Schritte je Sekunde, hier 50). test/training.cjs vergleicht beide und lässt den Lehrer fliegen.
// Hebel überall in der Reihenfolge der Fernsteuerung: [drehen, Gas, rollen/seitwärts, nicken/vorwärts], je -1 bis 1
// Masse, Schub, Leerlauf, Luftwiderstand, Radius und die Trägheit der Drehung je Drohnentyp aus dem Drohnenblatt (src/drohnen.js)
import { blatt, DROHNEN, LANDEN, sanftLanden, landetSanft, traegt } from './drohnen.js';

const DT = .02, G = 9.80665, GRAD = Math.PI / 180, RADIUS = DROHNEN.acro.radius;
const klemme = (x, a, b) => x < a ? a : x > b ? b : x;
const weich = x => x * (.74 + .26 * x * x);
const drehrate = (i, mitte, max, expo) => (i * mitte + (max - mitte) * Math.abs(i) * (i * (1 - expo) + expo * i ** 5)) * GRAD;

// Gaskurve wie im Spiel: Anteil der Motordrehzahl zur Hebelstellung, und umgekehrt
function gas(i, cfg) {
  const { masse: MASSE, schub: SCHUB, leerlauf: LEERLAUF } = blatt(cfg.profile);
  if (cfg.throttle === 'linear') return LEERLAUF + (1 - LEERLAUF) * (.5 + .5 * i);
  const n = Math.sqrt(MASSE * G / (4 * SCHUB * cfg.power / 100));
  return i < 0 ? n + (n - LEERLAUF) * i : n + (1 - n) * (.64 * i + .36 * i * i);
}
export function gashebel(f, cfg) {                                        // f = Schubbeschleunigung in m/s²
  const { masse: MASSE, schub: SCHUB, leerlauf: LEERLAUF } = blatt(cfg.profile);
  const p = Math.sqrt(klemme(f, 0, 1e3) * MASSE / (4 * SCHUB * cfg.power / 100));
  if (cfg.throttle === 'linear') return klemme(2 * (p - LEERLAUF) / (1 - LEERLAUF) - 1, -1, 1);
  const n = Math.sqrt(MASSE * G / (4 * SCHUB * cfg.power / 100));
  return klemme(p < n ? (p - n) / (n - LEERLAUF) : (-.64 + Math.sqrt(.4096 + 1.44 * (p - n) / (1 - n))) / .72, -1, 1);
}

// Auswege im Acro-Modus: Neigung in Grad, Richtung zur Flugrichtung (0 = dagegen, also bremsen, 90 = nach links weg), Zusatzschub nach oben in m/s²
const AUSWEGE = [[0, 0, 0], [32, 0, 0], [56, 0, 1], [38, 90, 0], [38, -90, 0], [48, 45, 0], [48, -45, 0], [60, 90, 1], [60, -90, 1], [10, 0, 12]];
// Auswege der Modi, die sich selbst aufrichten: fertige Hebelstellungen [Gas, seitwärts, vorwärts]
const HALTUNGEN = [[0, 0, 0], [0, 0, -1], [0, -1, 0], [0, 1, 0], [0, -.8, -.8], [0, .8, -.8], [1, 0, 0], [1, 0, -1]];
const REAKTION = .35;                                                    // so lange braucht ein Mensch, bis der Hebel sich bewegt

export class Vorschau {
  constructor() { this.s = {}; this.punkte = new Float32Array(3 * 24); this.hebel = [0, 0, 0, 0]; this.lage = { tx: 0, ty: 1, tz: 0 }; }

  beginnen(d, cfg, modus) {
    const s = this.s; this.cfg = cfg; this.modus = modus; this.acro = !modus.speed; const D = this.d = blatt(cfg.profile);
    s.x = d.p.x; s.y = d.p.y; s.z = d.p.z; s.vx = d.v.x; s.vy = d.v.y; s.vz = d.v.z; s.qx = d.q.x; s.qy = d.q.y; s.qz = d.q.z; s.qw = d.q.w; s.wx = d.w.x; s.wy = d.w.y; s.wz = d.w.z;
    let f = 0; for (const m of d.motors) f += m * m; s.f = f * D.schub * (this.acro ? cfg.power / 100 : 1) / D.masse; s.t = this.geprueft = d.elapsed;
    s.kurs = d.heading; s.halt = d.hold; s.uy = 1 - 2 * (s.qx * s.qx + s.qz * s.qz);
    // Was die Drohne gerade beschleunigt, aus ihrer Neigung: so stimmt auch der erste Moment der selbst aufrichtenden Modi
    s.ax = 2 * (s.qx * s.qy - s.qw * s.qz) * s.f; s.az = 2 * (s.qy * s.qz + s.qw * s.qx) * s.f;
    // Gelandet (src/drohnen.js amBoden, Schalter „Sanft landen“): Sie steht, bis Gas sie abhebt, Rollen und Nicken wirken am Boden nicht
    this.steht = d.gelandet === true && sanftLanden(cfg);
    return this;
  }

  // Ein Schritt. Im Acro-Modus gibt lenke() Drehraten und Schub vor, sonst gelten die Hebel
  schritt(hebel, pilot) {
    const s = this.s, c = this.cfg; s.t += DT;
    if (!this.acro) {
      const m = this.modus; s.kurs += weich(hebel[0]) * m.yaw * GRAD * DT;
      const si = Math.sin(s.kurs), co = Math.cos(s.kurs), q = weich(hebel[2]), v = weich(hebel[3]), g = m.speed / Math.max(1, Math.hypot(q, v));
      let ax = ((q * co + v * si) * g - s.vx) * m.response, az = ((q * si - v * co) * g - s.vz) * m.response; const zu = Math.max(1, Math.hypot(ax, az) / m.accel); ax /= zu; az /= zu;
      if (this.steht) ax = az = s.ax = s.az = s.vx = s.vz = 0;              // gelandet: kein Weg entlang des Bodens, Gieren und Gas wirken
      if (hebel[1] !== 0) s.halt = null; else if (s.halt === null) s.halt = s.y + s.vy * .22;
      const steig = s.halt === null ? weich(hebel[1]) * (hebel[1] >= 0 ? m.up : m.down) : klemme((s.halt - s.y) * 1.75, -m.down, m.up), traege = 1 - Math.exp(-DT / this.d.hilfe.traege);
      s.ax += (ax - s.ax) * traege; s.az += (az - s.az) * traege;
      s.vx += s.ax * DT; s.vz += s.az * DT; s.vy += klemme((steig - s.vy) * 5, -7.2, m.mini ? 6 : 11) * DT;
      s.x += s.vx * DT; s.y += s.vy * DT; s.z += s.vz * DT; s.uy = 1; return;
    }
    const mitte = c.center, folge = this.d.folge;                          // 5″ Freestyle 0,36 = 1 - exp(-0,02 / 0,045): so träge folgt die Drehung dem Hebel
    let rx = -drehrate(hebel[3], mitte, c.rate, c.expo), ry = -drehrate(hebel[0], mitte * .88, c.yaw, c.expo), rz = -drehrate(hebel[2], mitte, c.rate, c.expo), schub = this.schubVon(hebel[1]);
    if (pilot) { rx = pilot.rx; ry = 0; rz = pilot.rz; schub = pilot.schub; }
    if (this.steht) rx = rz = s.wx = s.wz = 0;                             // gelandet: nur Gieren dreht sie (eingangAmBoden in src/drohnen.js)
    s.wx += (rx - s.wx) * folge; s.wy += (ry - s.wy) * folge; s.wz += (rz - s.wz) * folge; s.f += (schub - s.f) * this.d.schubFolge;
    const w = Math.hypot(s.wx, s.wy, s.wz) * DT / 2, k = w > 1e-6 ? Math.sin(w) * DT / (2 * w) : DT / 2, a = s.wx * k, b = s.wy * k, e = s.wz * k, o = Math.cos(w), { qx, qy, qz, qw } = s;
    s.qx = qx * o + qw * a + qy * e - qz * b; s.qy = qy * o + qw * b + qz * a - qx * e; s.qz = qz * o + qw * e + qx * b - qy * a; s.qw = qw * o - qx * a - qy * b - qz * e;
    if (this.steht) { const x = s.x, z = s.z; this.kraft(); s.x = x; s.z = z; s.vx = s.vz = 0; } else this.kraft();   // gelandet: Wind schiebt sie nicht
  }
  // Aufgesetzt mit „Sanft landen“, wie amBoden in src/drohnen.js: still, aufrecht mit ihrem Kurs (Acro: Lage nur noch um die Hochachse), bis Gas sie abhebt
  aufsetzen() {
    const s = this.s; s.vx = s.vz = 0; this.steht = true; if (!this.acro) return;
    const zx = 2 * (s.qx * s.qz + s.qw * s.qy), zz = 1 - 2 * (s.qx * s.qx + s.qy * s.qy), halb = Math.hypot(zx, zz) > 1e-9 ? Math.atan2(zx, zz) / 2 : Math.atan2(s.qy, s.qw);
    s.qx = s.qz = 0; s.qy = Math.sin(halb); s.qw = Math.cos(halb); s.wx = s.wz = 0; s.uy = 1;
  }
  // Schub, Luftwiderstand und Schwerkraft, wie in game.js
  kraft() {
    const s = this.s, { qx: x, qy: y, qz: z, qw: w } = s, wind = this.cfg.wind, lx = s.vx - wind * .87, lz = s.vz, { masse: MASSE, widerstand: W, anstroemung: A } = this.d;
    const a = 1 - 2 * (y * y + z * z), b = 2 * (x * y - w * z), c = 2 * (x * z + w * y), d = 2 * (x * y + w * z), e = 1 - 2 * (x * x + z * z), f = 2 * (y * z - w * x), g = 2 * (x * z - w * y), h = 2 * (y * z + w * x), i = 1 - 2 * (x * x + y * y);
    const cx = a * lx + d * s.vy + g * lz, cy = b * lx + e * s.vy + h * lz, cz = c * lx + f * s.vy + i * lz, u = Math.hypot(cx, cy, cz), k = W.rotor * s.f * MASSE;
    const fx = -cx * (W.quer * u + k) / MASSE, fy = s.f * klemme(1 - cy * A[0], A[1], A[2]) - cy * (W.hoch * u + W.hochLinear) / MASSE, fz = -cz * (W.laengs * u + k) / MASSE;
    s.vx += (a * fx + b * fy + c * fz) * DT; s.vy += (d * fx + e * fy + f * fz - G) * DT; s.vz += (g * fx + h * fy + i * fz) * DT;
    s.x += s.vx * DT; s.y += s.vy * DT; s.z += s.vz * DT; s.uy = e;
  }

  // Trifft die Drohne hier etwas? Sanftes Aufsetzen zählt nicht, dieselben Grenzen wie im Spiel (mit dem Schalter „Sanft landen“ die weiteren aus src/drohnen.js)
  // Karten mit Gelände (welt.neigung) wie w8.check in game.js: Drohnenradius aus dem Blatt (alte Profile 0,155 m, auf flachen Karten 0,16), Wasser über die Belagsabfrage art, Aufsetzen steiler als 30 Grad
  // oder schneller Hub ist ein Absturz am Hang. Hub als Geschwindigkeit: Eindringen geteilt durch die Zeit seit der letzten Prüfung (hier 1 oder 2 Schritte,
  // im Spiel jeder Schritt), Grenze welt.hub in m/s. Landbare Flächen (Dach, Decke, Kuppelboden) liefert welt.height mit der Höhe darunter, ihr Name steht in welt.auf
  treffer(welt, r) {
    const s = this.s, D = this.d, gelaende = !!welt.neigung, R = gelaende ? D.radius : D.radius + .005, dt = s.t - this.geprueft > DT ? s.t - this.geprueft : DT; this.geprueft = s.t;
    const boden = welt.height(s.x, s.z, s.y - R + (welt.hub || 0) * dt), dach = gelaende && welt.auf;
    if (s.y < boden + R) {
      const nass = !dach && (welt.art ? welt.art(s.x, s.z) === 1 : boden < -1);
      if (gelaende) { if (nass) return 'Wasser'; if (!dach && welt.neigung(s.x, s.z) > 30 || welt.hub && (boden + R - s.y) / dt > welt.hub) return dach || 'Hang'; }
      // Sanft landen (Schalter im Setup, src/drohnen.js landen/amBoden): auch bis 2,5 m/s Sinken, 3 m/s entlang, 30° gekippt kein Absturz, und gelandet
      // steht sie still. Neigung wie oben nur im Acro-Modus, Hochachse aus der Lage (wie b, e, h in kraft())
      // Nur wenn die Fläche unter der Mitte sie trägt (traegt: keine Felswand, Dachkante oder Stufe, die bloß den Rand berührt)
      const sanft = !nass && sanftLanden(this.cfg) && traegt(welt, s.x, s.z, s.y - R + (welt.hub || 0) * dt, boden), { qx, qy, qz, qw } = s;
      if ((Math.hypot(s.vx, s.vy, s.vz) > 2.7 || s.vy < -1.65 || this.acro && s.uy < .92) &&
        !(sanft && landetSanft(welt, s.x, s.z, s.vx, s.vy, s.vz, this.acro ? 2 * (qx * qy - qw * qz) : 0, this.acro ? 1 - 2 * (qx * qx + qz * qz) : 1, this.acro ? 2 * (qy * qz + qw * qx) : 0, dach)))
        return nass ? 'Wasser' : dach || 'Boden';
      s.y = boden + R; s.vy = Math.max(0, s.vy); if (sanft) this.aufsetzen();
    } else if (this.steht && s.y - R - boden > LANDEN.luft) this.steht = false;   // mit Gas abgehoben
    // Sicherheitsabstand r gilt für 0,155 m, größere Drohnen brauchen mehr. Mit „Sanft landen“ ist eine landbare Fläche unter ihr (Dach, Decke) Boden, kein
    // Hindernis: Der Abstand reicht dann nicht unter die Fläche, sonst meldete er auf und knapp über jedem Dach das Gebäude darunter
    const rr = r + (D.radius - RADIUS), y = dach && sanftLanden(this.cfg) ? Math.max(s.y, boden + rr) : s.y;
    return welt.hit(s.x, y, s.z, rr);
  }

  // Flugbahn, wenn ab jetzt nichts Neues passiert. Im Acro-Modus federn Rollen und Nicken zur Mitte zurück, Gas und Drehen bleiben.
  // Punkte alle 0,1 s in this.punkte, Rückgabe: null oder was wann getroffen wird
  bahn(welt, hebel, dauer) {
    const s = this.s, h = this.hebel; this.zahl = 0; h[0] = hebel[0]; h[1] = hebel[1]; h[2] = hebel[2]; h[3] = hebel[3];
    for (let i = 1, n = Math.round(dauer / DT); i <= n; i++) {
      if (this.acro) { h[2] *= .93; h[3] *= .93; h[0] *= .985; }
      this.schritt(h); if (i % 5 === 0 && this.zahl < 24) { const k = 3 * this.zahl++; this.punkte[k] = s.x; this.punkte[k + 1] = s.y; this.punkte[k + 2] = s.z; }
      const tempo = Math.hypot(s.vx, s.vy, s.vz); if (i % 2 === 0 || tempo > 15) { const was = this.treffer(welt, .25); if (was) return { was, zeit: i * DT, x: s.x, y: s.y, z: s.z, tempo }; }   // schnell jeden Schritt prüfen, sonst springt die Bahn über dünne Masten
    }
    return null;
  }

  // Zielneigung eines Auswegs als Richtung "oben" der Drohne in der Welt
  ziel([neigung, seite], vx, vz) {
    const l = Math.hypot(vx, vz); if (l < .8 || !neigung) return [0, 1, 0];
    const a = seite * GRAD, co = Math.cos(a), si = Math.sin(a), x = -vx / l, z = -vz / l, n = neigung * GRAD;   // gegen die Flugrichtung, dann zur Seite gedreht
    return [(x * co - z * si) * Math.sin(n), Math.cos(n), (x * si + z * co) * Math.sin(n)];
  }
  // Wie weit und um welche Achse muss sich die Drohne drehen, damit ihr "oben" zum Ziel zeigt? Ergebnis in Hebelrichtung: x rechts, y vor
  abweichung(ziel) {
    const { qx: x, qy: y, qz: z, qw: w } = this.s, [u, v, t] = ziel;
    const tx = (1 - 2 * (y * y + z * z)) * u + 2 * (x * y + w * z) * v + 2 * (x * z - w * y) * t, ty = 2 * (x * y - w * z) * u + (1 - 2 * (x * x + z * z)) * v + 2 * (y * z + w * x) * t, tz = 2 * (x * z + w * y) * u + 2 * (y * z - w * x) * v + (1 - 2 * (x * x + y * y)) * t;
    const l = Math.hypot(tx, tz); return { winkel: Math.atan2(l, ty), x: l > 1e-4 ? tx / l : 1, y: l > 1e-4 ? -tz / l : 0 };
  }
  // So viel Schub braucht es, um Sinken abzufangen, in m/s²
  schubWunsch(zusatz) { const s = this.s, max = 4 * this.d.schub * this.cfg.power / 100 / this.d.masse; return klemme((G + klemme(-2 * s.vy + zusatz, -5, 16)) / Math.max(.4, s.uy), .1 * G, max * .9); }
  schubVon(hebel) { return 4 * this.d.schub * this.cfg.power / 100 * gas(hebel, this.cfg) ** 2 / this.d.masse; }
  // Immer nur ein Schritt auf einmal: erst die Lage, dann das Gas. Über 60 Grad Neigung trägt Gas ohnehin kaum noch
  gasDran(winkel) { return winkel < .6 && this.s.uy > .42; }

  // Probiert Ausweg n ab dem gerade begonnenen Zustand. Je kleiner die Zahl, desto besser: unter 100 geht es gut aus
  probieren(welt, hebel, n, dauer, reaktion = REAKTION) {
    const s = this.s, h = this.hebel, pilot = this.pilot ??= { rx: 0, rz: 0, schub: G }; h[0] = hebel[0]; h[1] = hebel[1]; h[2] = hebel[2]; h[3] = hebel[3]; let muehe;
    if (this.acro) {
      const weg = AUSWEGE[n], ziel = this.ziel(weg, s.vx, s.vz), start = this.abweichung(ziel); muehe = start.winkel * 1.4 + weg[0] / 90 + weg[2] / 12; this.gas = 0;
      for (let i = 1, ende = Math.round(dauer / DT), ab = Math.round(reaktion / DT); i <= ende; i++) {
        if (i <= ab) this.schritt(h);
        else { const e = this.abweichung(ziel), r = Math.min(3.6, e.winkel * 6); pilot.rx = -e.y * r; pilot.rz = -e.x * r; const dran = this.gasDran(e.winkel); pilot.schub = dran ? this.schubWunsch(weg[2]) : this.schubVon(h[1]); if (dran) this.gas = Math.max(this.gas, pilot.schub); this.schritt(h, pilot); }
        if (i % 2 === 0) { const was = this.treffer(welt, i <= ab ? .25 : .55); if (was) return 100 + (dauer - i * DT) * 25 + Math.hypot(s.vx, s.vy, s.vz) * 1.5 + muehe; }
      }
      return muehe;
    }
    const [g, q, v] = HALTUNGEN[n]; muehe = Math.abs(g) * .9 + Math.abs(q) * .8 + Math.abs(v) * .5;
    for (let i = 1, ende = Math.round(dauer / DT), ab = Math.round(reaktion / DT); i <= ende; i++) {
      if (i === ab) { h[0] = 0; h[1] = g; h[2] = q; h[3] = v; }
      this.schritt(h); if (i % 2 === 0) { const was = this.treffer(welt, i <= ab ? .25 : .55); if (was) return 100 + (dauer - i * DT) * 25 + Math.hypot(s.vx, s.vy, s.vz) * 1.5 + muehe; }
    }
    return muehe;
  }

  // Welche Hebel jetzt, um Ausweg n zu fliegen? rechts {x, y, kraft}, kraft 0 = loslassen. links = Stellung des linken Hebels, null = nichts zu tun.
  // Im Acro-Modus bleibt der Gashinweis stehen, solange mehr oder weniger als Schwebegas nötig ist: der linke Hebel federt sonst zurück und die Drohne sinkt weiter
  hebelFuer(n, hebel, vorhalt = 0) {
    if (!this.acro) { const [g, q, v] = HALTUNGEN[n], k = Math.hypot(q, v); return { rechts: { x: k ? q / k : 0, y: k ? v / k : 0, kraft: Math.min(1, k) }, links: g }; }
    const weg = AUSWEGE[n]; return this.hebelZu(this.ziel(weg, this.s.vx, this.s.vz), weg[2], hebel, vorhalt);
  }
  // Der Hinweis gilt für den Moment, in dem die Hand ihn umsetzt (vorhalt). Sonst käme "loslassen" erst, wenn die Lage schon stimmt, und man schießt weit darüber hinaus.
  // Käme man bis dahin durchs Ziel oder seitlich daran vorbei, heißt es loslassen, nicht gegenlenken: sonst pendelt man. Über Kopf wechselt dagegen nur der kürzere Weg die Seite, da geht es weiter wie gedreht
  hebelZu(ziel, zusatz, hebel, vorhalt = 0) {
    const jetzt = this.abweichung(ziel); let e = jetzt, durch = false;
    for (let i = Math.round(vorhalt / DT); i-- > 0;) { this.schritt(hebel); const n = this.abweichung(ziel); durch ||= n.x * e.x + n.y * e.y < 0 && n.winkel + e.winkel < 1.5; e = n; }
    const grad = e.winkel / GRAD, soll = gashebel(this.schubWunsch(zusatz), this.cfg), ruhe = gashebel(G, this.cfg), los = grad < 9 || durch || e.x * jetzt.x + e.y * jetzt.y < .35 && e.winkel + jetzt.winkel < Math.PI;
    return { rechts: { x: e.x, y: e.y, kraft: los ? 0 : klemme(grad / 45, .35, 1) }, links: (los || this.gasDran(e.winkel)) && this.s.uy > .42 && (Math.abs(soll - ruhe) > .2 || Math.abs(soll - hebel[1]) > .25) ? soll : null, grad };
  }
  // Im Acro-Modus: zurück in die Waagerechte
  waagerecht(hebel, vorhalt) { return this.hebelZu([0, 1, 0], 0, hebel, vorhalt); }
}

// Beobachtet den Flug und sagt, was jetzt zu tun ist. Ohne Anzeige, damit test/training.cjs ihn mit der echten Flugphysik prüfen kann.
// stand: frei -> gefahr (Ausweg fliegen) -> aufrichten (zurück in die Waagerechte) -> geschafft -> frei
export class Lehrer {
  constructor() { this.voraus = new Vorschau(); this.probe = new Vorschau(); this.kosten = new Float64Array(16); this.vorhalt = .3; this.neu(); }
  neu() { this.stand = 'frei'; this.n = this.dran = this.seit = this.beiN = this.knapp = this.schief = this.eben = this.richtig = this.falsch = this.schreck = 0; this.ruhig = this.stille = this.nach = 9; this.treffer = this.hand = null; }

  // Flugbahn für dieses Bild. knapp = so lange drängt es schon, ruhig = so lange nicht mehr (Sekunden).
  // Es drängt, sobald der Aufprall näher ist als Schrecksekunde, Aufrichten und Bremsweg beim jetzigen Tempo.
  // Wer schneller reagiert, wird später gewarnt: so zieht sich die Hilfe mit dem Können zurück
  sehen(dt, d, cfg, modus, welt, hebel) {
    this.vorlauf = klemme((modus.speed ? .75 : 1.2) + 1.6 * (this.vorhalt - .3) + d.speed / (modus.speed ? 2 * modus.accel : 20), .9, 3);
    const t = this.treffer = this.voraus.beginnen(d, cfg, modus).bahn(welt, hebel, Math.max(2, this.vorlauf + .1));
    if (t && t.zeit < this.vorlauf) { this.knapp += dt; this.ruhig = 0; } else { this.knapp = 0; this.ruhig += dt; } return t;
  }

  // Wie schnell und in welche Richtung bewegt sich der rechte Hebel zuerst, wenn etwas zu tun ist? Zählt auch, wenn der Hinweis ausgeblendet ist.
  // Danach richtet sich, wie weit der Hinweis vorauseilt
  handMessen(dt, rat, h) {
    const k = Math.hypot(h[2], h[3]), x = rat?.rechts?.kraft ? rat.rechts.x : k > .25 ? -h[2] / k : 0, y = rat?.rechts?.kraft ? rat.rechts.y : k > .25 ? -h[3] / k : 0;
    if (!rat || rat.geschafft) { this.hand = null; this.stille += dt; return; }
    // Nur nach einer Pause messen. Kommt der nächste Hinweis kurz danach, bewegt sich die Hand noch wegen des vorigen, das sähe blitzschnell aus
    if (this.hand === null) this.hand = this.stille < .7 || x * x + y * y < .5 || h[2] * x + h[3] * y > .2 ? 0 : { t: 0, x: h[2], y: h[3] }; this.stille = 0; if (!this.hand) return;
    const a = this.hand, weg = (h[2] - a.x) * x + (h[3] - a.y) * y; a.t += dt; if (Math.abs(weg) < .15 && a.t < 2) return; this.hand = 0; if (a.t >= 2 || a.t < .15) return;      // unter 0,15 s reagiert niemand, das war schon unterwegs
    if (weg > 0) { this.richtig++; this.schreck += a.t; this.vorhalt += .3 * (klemme(a.t * .9, .2, .55) - this.vorhalt); } else this.falsch++;
  }

  // null = nichts zu sagen, sonst { rechts, links, gefahr } oder { geschafft }
  raten(dt, d, cfg, modus, welt, hebel) {
    const acro = !modus.speed, uy = d.normal.y, dreht = acro && Math.hypot(d.w.x, d.w.z) > 1, p = this.probe, kosten = this.kosten, zahl = acro ? AUSWEGE.length : HALTUNGEN.length, dauer = this.treffer ? Math.min(2.8, this.treffer.zeit + 1.2) : 2.2;
    const rechne = n => { kosten[n] = p.beginnen(d, cfg, modus).probieren(welt, hebel, n, dauer); }, wechsel = stand => { this.stand = stand; this.seit = this.eben = 0; };
    const bester = () => { let b = 0; for (let n = 1; n < zahl; n++) if (kosten[n] < kosten[b]) b = n; return b; };
    this.seit += dt; this.beiN += dt; this.nach += dt;
    // Außer Kontrolle: steil geneigt und im Fall, oder auf dem Kopf, auch ohne Wand voraus
    this.schief = acro && (uy < .5 && d.v.y < -3 || uy < -.2) ? this.schief + dt : 0;
    if (this.stand !== 'gefahr') {
      if (this.knapp > .06) { wechsel('gefahr'); this.beiN = 0; for (let n = 0; n < zahl; n++) rechne(n); this.n = bester(); }
      else if (this.stand === 'frei' && (this.schief > .45 || acro && this.nach < 2.5 && schraeg(d))) wechsel('aufrichten');
    } else if (this.ruhig > .18 && (!acro || this.ruhig > 1.5 || (rechne(0), kosten[0] < 100))) { this.nach = 0; wechsel(acro && (dreht || schraeg(d)) ? 'aufrichten' : 'frei'); }   // Acro: erst wenn man auch waagerecht weiterfliegen könnte, sonst geht es gleich wieder auf die Wand zu
    else {
      // Beim einmal gewählten Ausweg bleiben, solange er trägt. Hin und her hilft niemandem. Trägt er nicht mehr, alle frisch rechnen: die gemerkten Werte der anderen sind dann überholt
      rechne(this.n); if (kosten[this.n] >= 100) { for (let n = 0; n < zahl; n++) if (n !== this.n) rechne(n); } else { this.dran = (this.dran + 1) % zahl; if (this.dran !== this.n) rechne(this.dran); }
      const b = bester(); if (b !== this.n && this.beiN > .25) { rechne(b); if (kosten[b] < kosten[this.n] - (kosten[b] < 100 ? 1.2 : 8)) { this.n = b; this.beiN = 0; } }
    }
    if (this.stand === 'aufrichten') { this.eben = uy > .985 && !dreht ? this.eben + dt : 0; if (this.eben > .2) { this.nach = 9; wechsel('geschafft'); } else if (this.seit > 4 || this.seit > .6 && !dreht && !schraeg(d) && uy > .9) { this.nach = 9; wechsel('frei'); } }
    else if (this.stand === 'geschafft' && this.seit > 1) wechsel('frei');
    if (this.stand === 'frei') return null; if (this.stand === 'geschafft') return { geschafft: true };
    p.beginnen(d, cfg, modus); const rat = this.stand === 'gefahr' ? p.hebelFuer(this.n, hebel, this.vorhalt) : p.waagerecht(hebel, this.vorhalt); rat.gefahr = this.stand === 'gefahr'; return rat;
  }
}
// Schneller Vorwärtsflug ist geneigt, aber in Flugrichtung. Schräg heißt: zur Seite, nach hinten oder sehr steil
function schraeg(d) { const l = Math.hypot(d.v.x, d.v.z), { x, y, z } = d.normal, vor = l > 1.5 ? (x * d.v.x + z * d.v.z) / l : 0, quer = x * x + z * z - vor * vor; return y < .98 && (y < .64 || vor < -.17 || quer > .17 * .17 + .02); }

// Nach einem Absturz: bis wann hätte welcher Hebel noch geholfen? verlauf = Zustände der letzten 3 s (30 je Sekunde) mit Hebelstellung
export function nachbesprechung(verlauf, welt, cfg, modus) {
  const v = new Vorschau(), ende = verlauf.length - 1, zahl = modus.speed ? HALTUNGEN.length : AUSWEGE.length;
  for (let zurueck = 4; zurueck <= Math.min(ende, 84); zurueck += 2) {
    const d = verlauf[ende - zurueck]; let best = 100, n = -1;
    for (let i = 0; i < zahl; i++) { const k = v.beginnen(d, cfg, modus).probieren(welt, d.hebel, i, Math.min(2.6, zurueck / 30 + 1.1), .04); if (k < best) { best = k; n = i; } }
    if (n >= 0) { v.beginnen(d, cfg, modus).probieren(welt, d.hebel, n, Math.min(2.6, zurueck / 30 + 1.1), .04); const gas = modus.speed ? 0 : gashebel(v.gas || G, cfg); return { vorher: zurueck / 30, hebel: d.hebel, gas, ...v.beginnen(d, cfg, modus).hebelFuer(n, d.hebel) }; }
  }
  return null;
}
