// Duell, Gefecht (docs/2026-12-24-duell-design.md, B3): MG mit Leuchtspur, Schild, Wrack, Wiedereinstieg mit Schutz; 5 Punkte oder 3:00 in der gemeinsamen Uhr.
// Punkte: eigene Abschüsse und Abstürze des Gegners (seit 25.12.: wer abstürzt, schenkt dem anderen einen Punkt; sanftes Landen ist kein Absturz).
// Über einen Treffer entscheidet das Gerät des Schützen (was es sieht: die gezeigte fremde Drohne), über Schild und Abschuss das Gerät des Getroffenen.
// Gezählt wird nur aus der Meldung des Getroffenen ({t:'abschuss'}) bzw. der eigenen Feststellung, so stehen auf beiden Geräten dieselben Zahlen.
// Nachrichten: {t:'treffer', s}, {t:'schild', w}, {t:'abschuss'}, {t:'absturz'}, {t:'ende', grund}; jede eigene trägt eine laufende Nummer nr (doppelt zählt einmal).
// Reine Logik ohne DOM und ohne Szene (Vector3 für die Rechnung); Zeit nur über jetzt() (gemeinsame Uhr, lokale ms).
import { Vector3 } from 'three';
import { GEFECHT } from './zustand.js';

const GRAD = Math.PI / 180, PERIODE = 1000 / GEFECHT.schussHz;
// Gegner gerade treffbar? Sichtbar, nicht Wrack (2), nicht Pause (4), nicht im Schutz (8)
const treffbar = g => !!g?.p && g.sichtbar !== false && !((g.f ?? 0) & 14);
// Strahl o + t·d (d normiert) gegen Kugel um c mit Radius r: kleinstes t ≥ 0 oder null
function strahlKugel(o, d, c, r) {
  const lx = c.x - o.x, ly = c.y - o.y, lz = c.z - o.z, tca = lx * d.x + ly * d.y + lz * d.z, d2 = lx * lx + ly * ly + lz * lz - tca * tca;
  if (d2 > r * r) return null; const thc = Math.sqrt(r * r - d2), t0 = tca - thc, t1 = tca + thc;
  return t0 >= 0 ? t0 : t1 >= 0 ? 0 : null;
}

export class Gefecht {
  // welt = Kollisionswelt oder () => Welt; spawnIch/spawnEr = [x, y, z, kurs]; zufall() für die Streuung (Tests: fester Startwert)
  constructor({ sitzung, welt, jetzt = () => performance.now(), spawnIch = null, spawnEr = null, zufall = Math.random }) {
    Object.assign(this, { sitzung, welt, jetzt, spawnIch, spawnEr, zufall, abos: new Map() });
    this._d = new Vector3(); this._e1 = new Vector3(); this._e2 = new Vector3(); this._v = new Vector3(); this._ende = new Vector3(); this._hoch = new Vector3();
    this.zuruecksetzen();
  }
  zuruecksetzen() {
    Object.assign(this, { los: null, ende: null, schildIch: GEFECHT.schild, schildEr: GEFECHT.schild, punkteIch: 0, punkteEr: 0, hitze: 0, ueberhitzt: false,
      wrack: false, wrackBis: 0, schutz: false, schutzBis: 0, pause: false, restMs: GEFECHT.rundeMs, vorbei: false, ergebnis: null, grund: '', sieger: null,
      naechsterSchuss: 0, letzterSchuss: -Infinity, letztesBild: null, fremdNaechster: 0, sicht: { bis: 0, frei: false }, nr: 0, gesehen: new Set() });
  }
  // LOS in lokalen ms; Ende nach GEFECHT.rundeMs
  start(umLokal) { this.zuruecksetzen(); this.los = umLokal; this.ende = umLokal + GEFECHT.rundeMs; }
  bei(art, fn) { const l = this.abos.get(art) ?? this.abos.set(art, []).get(art); l.push(fn); return () => l.splice(l.indexOf(fn) >>> 0, 1); }
  melden(art, wert) { for (const fn of this.abos.get(art) ?? []) fn(wert, this); }
  senden(obj) { obj.nr = ++this.nr; this.sitzung?.senden(obj); }
  get Welt() { return typeof this.welt === 'function' ? this.welt() : this.welt; }
  countdownMs(t = this.jetzt()) { return this.los === null ? null : Math.max(0, this.los - t); }
  // Steht die eigene Drohne? Vor LOS, im Wrack und nach dem Ende
  haelt(t = this.jetzt()) { return this.los === null || t < this.los || this.wrack || this.vorbei; }
  // Hat gerade geschossen (Bit 1 der Zustandsnachricht, für die Leuchtspur drüben)
  feuert(t = this.jetzt()) { return t - this.letzterSchuss < PERIODE * 1.6; }
  // Zustandsbits für {t:'z'}: 1 feuert, 2 Wrack, 4 Pause, 8 Schutz
  bits(pause = this.pause) { return (this.feuert() ? 1 : 0) | (this.wrack ? 2 : 0) | (pause ? 4 : 0) | (this.schutz ? 8 : 0); }
  respawnPunkt() { return this.spawnIch ? [...this.spawnIch] : null; }

  // Je Bild. kameraPos/kameraBlick (normiert) = Blick des Piloten, feuer = Taste, autofeuer = Schalter im Setup, gegner = gezeigte fremde Drohne (p, q, f, sichtbar),
  // effekte/ton freiwillig, pause = eigene Pause (unverwundbar, schießt nicht)
  bild(dt, { kameraPos = null, kameraBlick = null, feuer = false, autofeuer = false, gegner = null, effekte = null, ton = null, pause } = {}) {
    const t = this.jetzt(); if (typeof pause === 'boolean') this.pause = pause;
    if (gegner) this.gegner = gegner; if (effekte) this.effekte = effekte; if (ton) this.ton = ton; if (kameraPos) this.kameraPos = kameraPos;
    // Abkühlen über die gemeinsame Uhr, nicht über die Bildzeit (Ruckler kühlen nicht schneller)
    const sek = this.letztesBild === null ? 0 : Math.max(0, Math.min(.25, (t - this.letztesBild) / 1000)); this.letztesBild = t;
    if (this.los === null) return this;
    this.restMs = Math.max(0, this.ende - t);
    if (this.wrack && t >= this.wrackBis) {
      this.wrack = false; this.schildIch = GEFECHT.schild; this.schutz = true; this.schutzBis = t + GEFECHT.schutzMs;
      if (!this.vorbei) this.senden({ t: 'schild', w: this.schildIch }); this.melden('neu', this.respawnPunkt());
    }
    if (this.schutz && t >= this.schutzBis) this.schutz = false;
    if (!this.vorbei && t >= this.ende) this.beenden('Zeit um');
    // Abzug: Taste oder Autofeuer (Gegner im Fadenkreuz und Sicht frei). Wer schießt, verliert den Schutz
    const kann = !this.vorbei && !this.wrack && !this.pause && t >= this.los && !!kameraPos && !!kameraBlick;
    const abzug = kann && (feuer || (autofeuer && this.imKegel(kameraPos, kameraBlick, gegner, t)));
    if (abzug && !this.ueberhitzt) {
      if (this.naechsterSchuss < t - PERIODE) this.naechsterSchuss = t;
      for (let n = 0; n < 3 && t >= this.naechsterSchuss && !this.ueberhitzt; n++) { this.schiessen(kameraPos, kameraBlick, gegner, t); this.naechsterSchuss += PERIODE; }
      this.schutz = false;
    } else {
      this.hitze = Math.max(0, this.hitze - GEFECHT.kuehlungJeS * sek);
      if (this.ueberhitzt && this.hitze <= GEFECHT.wiederFreiBei) { this.ueberhitzt = false; this.melden('frei'); }
    }
    this.fremdeSpur(t, kameraPos);
    return this;
  }
  // Autofeuer: Winkel zwischen Blick und Richtung zum Gegner ≤ autofeuerGrad + Winkel der Kugel, in Reichweite, Sicht frei (Sicht 100 ms zwischengespeichert)
  imKegel(o, blick, g, t = this.jetzt()) {
    if (!treffbar(g)) return false;
    const v = this._v.subVectors(g.p, o), a = v.length(); if (a < .01 || a > GEFECHT.reichweite) return false;
    const w = Math.acos(Math.max(-1, Math.min(1, v.dot(blick) / a))) / GRAD;
    if (w > GEFECHT.autofeuerGrad + Math.atan(GEFECHT.kugel / a) / GRAD) return false;
    if (t >= this.sicht.bis) { this.sicht.bis = t + 100; this.sicht.frei = this.wand(o, v.multiplyScalar(1 / a), a - GEFECHT.kugel) === null; }
    return this.sicht.frei;
  }
  // Erster verdeckter Punkt auf dem Strahl (Abstand in m) oder null: Abtastung alle 1,5 m mit welt.hit(…, 0,05) und dem Boden
  wand(o, d, bis) {
    const w = this.Welt; if (!w) return null;
    for (let s = 1.5; s <= bis; s += 1.5) {
      const x = o.x + d.x * s, y = o.y + d.y * s, z = o.z + d.z * s;
      if (w.hit(x, y, z, .05) || y < w.height(x, z)) return s;
    }
    return null;
  }
  // Ein Schuss: Richtung mit Streuung, Treffer gegen die Kugel um den gezeigten Gegner, Leuchtspur mit Mündungsfeuer bis zum Treffer, zur Wand oder zur
  // Reichweite; am Gegner sprüht der größere Treffer-Einschlag
  schiessen(o, blick, g, t) {
    const d = this._d, e1 = this._e1, e2 = this._e2, r = Math.tan(GEFECHT.streuungGrad * GRAD) * Math.sqrt(this.zufall()), w = this.zufall() * 2 * Math.PI;
    e1.set(Math.abs(blick.y) < .9 ? 0 : 1, Math.abs(blick.y) < .9 ? 1 : 0, 0).cross(blick).normalize(); e2.crossVectors(blick, e1);
    d.copy(blick).addScaledVector(e1, r * Math.cos(w)).addScaledVector(e2, r * Math.sin(w)).normalize();
    this.hitze = Math.min(1, this.hitze + GEFECHT.hitzeJeSchuss); this.letzterSchuss = t;
    if (this.hitze >= 1 - 1e-9) { this.hitze = 1; this.ueberhitzt = true; this.melden('ueberhitzt'); }
    let bis = GEFECHT.reichweite, getroffen = false;
    if (treffbar(g)) { const k = strahlKugel(o, d, g.p, GEFECHT.kugel); if (k !== null && k <= bis) { bis = k; getroffen = true; } }
    const wand = this.wand(o, d, bis); if (wand !== null) { bis = wand; getroffen = false; }
    const von = o.clone().addScaledVector(d, .6), nach = o.clone().addScaledVector(d, bis);
    this.effekte?.schuss(von, nach, true, true); this.ton?.schuss();
    if (getroffen) { this.senden({ t: 'treffer', s: GEFECHT.schaden }); this.effekte?.einschlag(nach, true); this.ton?.treffer(); this.melden('treffer', nach); }
    else if (wand !== null) this.effekte?.einschlag(nach);
    this.melden('schuss', { von, nach, getroffen });
  }
  // Leuchtspur des Gegners mit Mündungsfeuer an seiner Drohne, solange er feuert (Bit 1): Blick seiner Drohne etwas nach oben (Kamera), zielt er ungefähr
  // auf mich, fliegt sie knapp an mir vorbei
  fremdeSpur(t, ich) {
    const g = this.gegner, fx = this.effekte; if (!fx || !g?.p || !g.q || !((g.f ?? 0) & 1) || (g.f & 2) || t < this.fremdNaechster) return;
    this.fremdNaechster = t + PERIODE;
    const d = this._d.set(0, 0, -1).applyQuaternion(g.q), hoch = this._hoch.set(0, 1, 0).applyQuaternion(g.q);
    d.multiplyScalar(Math.cos(15 * GRAD)).addScaledVector(hoch, Math.sin(15 * GRAD)).normalize();
    if (ich) {
      const v = this._v.subVectors(ich, g.p), a = v.length();
      if (a > 1 && a < GEFECHT.reichweite && v.dot(d) / a > Math.cos(20 * GRAD)) d.copy(v).add(this._e1.set(this.zufall() - .5, this.zufall() - .5, this.zufall() - .5).multiplyScalar(5)).normalize();
    }
    const wand = this.wand(g.p, d, GEFECHT.reichweite), bis = wand ?? GEFECHT.reichweite;
    fx.schuss(g.p.clone().addScaledVector(d, .6), g.p.clone().addScaledVector(d, bis), false, true);
  }
  // Eigener Aufprall: Wrack und ein Punkt für den Gegner (Wunsch vom 25.12.), {t:'absturz'}; im Wrack zählt kein zweiter. Nach GEFECHT.wrackMs meldet bild()
  // 'neu' (am eigenen Start, mit Schutz). Der Gegner zählt den Punkt selbst beim Empfang, wie beim Abschuss
  absturz() {
    if (this.los === null || this.vorbei || this.wrack) return false;
    this.punkteEr++; this.wrack = true; this.wrackBis = this.jetzt() + GEFECHT.wrackMs; this.schutz = false;
    this.senden({ t: 'absturz' }); this.melden('absturz', this.punkteEr); this.pruefen(); return true;
  }
  // Nachrichten des Gegners
  empfangen(m) {
    if (!m || typeof m !== 'object') return;
    if (m.nr !== undefined) { if (this.gesehen.has(m.nr)) return; this.gesehen.add(m.nr); }
    const t = this.jetzt();
    if (m.t === 'treffer') {
      // unverwundbar: vor LOS, nach dem Ende, im Wrack, im Schutz und in der Pause (der Schütze sieht das erst verzögert)
      if (this.los === null || t < this.los || this.vorbei || this.wrack || this.schutz || this.pause) return;
      const s = Math.max(0, Math.min(GEFECHT.schild, Number(m.s) || 0)); if (!s) return;
      this.schildIch = Math.max(0, this.schildIch - s); this.ton?.getroffen();
      const g = this.gegner, ich = this.kameraPos;
      if (g?.p && ich && this.effekte) { const v = this._v.subVectors(ich, g.p), a = v.length(); if (a > 1) this.effekte.schuss(g.p.clone().addScaledVector(v, .6 / a), g.p.clone().addScaledVector(v, (a - .5) / a), false); }
      if (this.schildIch > 0) { this.senden({ t: 'schild', w: this.schildIch }); this.melden('getroffen', this.schildIch); return; }
      this.punkteEr++; this.wrack = true; this.wrackBis = t + GEFECHT.wrackMs; this.schutz = false;
      this.senden({ t: 'schild', w: 0 }); this.senden({ t: 'abschuss' }); this.ton?.explosion(); this.melden('abgeschossen', this.punkteEr); this.pruefen();
    } else if (m.t === 'schild' && Number.isFinite(m.w)) this.schildEr = Math.max(0, Math.min(GEFECHT.schild, m.w));
    else if (m.t === 'abschuss') {
      // zählt auch kurz nach dem eigenen Ende: der Getroffene hat es vor seinem Ende festgestellt
      this.punkteIch++; this.schildEr = 0; if (this.gegner?.p) this.effekte?.explosion(this.gegner.p.clone()); this.ton?.explosion(); this.melden('abschuss', this.punkteIch); this.pruefen();
    } else if (m.t === 'absturz') {
      // Absturz des Gegners: Punkt für mich; zählt wie ein Abschuss auch kurz nach dem eigenen Ende (er hat ihn vor seinem Ende festgestellt)
      this.punkteIch++; if (this.gegner?.p) this.effekte?.explosion(this.gegner.p.clone()); this.ton?.explosion(); this.melden('gegnerAbsturz', this.punkteIch); this.pruefen();
    }
    else if (m.t === 'ende') { if (!this.vorbei) this.beenden(m.grund || 'Gegner hat beendet', null, false); }
    else if (m.t === 'aufgegeben') { if (!this.vorbei) this.beenden('Gegner hat aufgegeben', 'ich', false); }
  }
  // Fünf Punkte beenden die Runde; nach dem Ende nur das Ergebnis nachführen (späte Abschuss- oder Absturzmeldung)
  pruefen() {
    if (this.vorbei) { this.ergebnis = this.wertung(); this.melden('ergebnis', this.ergebnis); return; }
    if (this.punkteIch >= GEFECHT.siegAb || this.punkteEr >= GEFECHT.siegAb) this.beenden(GEFECHT.siegAb + ' Punkte');
  }
  wertung() {
    const sieger = this.sieger ?? (this.punkteIch > this.punkteEr ? 'ich' : this.punkteEr > this.punkteIch ? 'er' : 'keiner');
    return { sieger, punkteIch: this.punkteIch, punkteEr: this.punkteEr, grund: this.grund };
  }
  // Ende: mehr Punkte gewinnt, sonst unentschieden; sieger erzwingt den Ausgang (Aufgabe). {t:'ende'} zur Sicherheit
  beenden(grund, sieger = null, mitteilen = true) {
    if (this.vorbei) return; this.vorbei = true; this.grund = grund; this.sieger = sieger; this.ergebnis = this.wertung(); this.restMs = Math.max(0, this.ende - this.jetzt());
    if (mitteilen) this.senden({ t: 'ende', grund });
    this.melden('ende', this.ergebnis);
  }
}

// Startpunkte fürs Gefecht auf der Strecke: beide auf der Linie (dort ist überall Platz), abstand Meter auseinander um die Mitte, mit Blick zueinander.
// [0] bekommt das Gerät mit der kleineren id (es schickt auch LOS), [1] das andere und der Übungsgegner. Kürzere Linien: ein Viertel und drei Viertel
export function gefechtStarts(strecke, abstand = 120) {
  const L = strecke.laenge, a = L > abstand * 1.5 ? L / 2 - abstand / 2 : L / 4, b = L > abstand * 1.5 ? L / 2 + abstand / 2 : L * 3 / 4;
  const punkt = (s, rueck) => { const { p, t } = strecke.punktBei(s), x = rueck ? -t[0] : t[0], z = rueck ? -t[2] : t[2]; return [p[0], p[1], p[2], ((Math.atan2(x, -z) / Math.PI * 180) + 360) % 360]; };
  return [punkt(a, false), punkt(b, true)];
}
