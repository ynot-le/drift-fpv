// Duell, Rennen auf Zeit (docs/2026-12-24-duell-design.md, B3): dieselbe Strecke für beide, gemeinsamer Start. Jedes Gerät prüft nur seine eigenen Ringe und misst
// in der gemeinsamen Uhr (jetzt = lokale ms, über die Sitzung abgeglichen): Zeit = Zieldurchstoß − LOS. Pause, Ruckler und Absturz halten die Uhr nicht an.
// Nachrichten: {t:'ring', k, um} bei jedem Ring (k = Ringnummer, um = Rennzeit in ms seit LOS, also uhrunabhängig), {t:'ziel', zeit} im Ziel, {t:'ende', grund}
// zur Sicherheit am Schluss. Jede eigene Nachricht trägt eine laufende Nummer nr, doppelt Zugestelltes zählt nur einmal.
// Reine Logik ohne DOM und ohne Szene: schritt() je Physikschritt, bild() je Bild, empfangen() für die Nachrichten des Gegners (leitet der Zusammenbau weiter).
import { RENNEN } from './zustand.js';

// Kurs wie die Startpunkte der Karten: Grad von Nord (−z) im Uhrzeigersinn
const kursVon = (x, z) => ((Math.atan2(x, -z) / Math.PI * 180) + 360) % 360;

export class Rennen {
  // strecke = Duellstrecke aus src/linie.js (duellStrecke), jetzt() = gemeinsame Uhr in lokalen ms
  constructor({ sitzung, strecke, jetzt = () => performance.now() }) {
    this.sitzung = sitzung; this.strecke = strecke; this.jetzt = jetzt;
    // Ringe für den Ebenentest einmal als Zahlen: Mitte, Normale, Fangradius² (1,5 × Radius wie der Lauf der Linie)
    this.R = strecke.ringe.map(r => ({ cx: r.c[0], cy: r.c[1], cz: r.c[2], nx: r.n[0], ny: r.n[1], nz: r.n[2] }));
    this.fang2 = (1.5 * strecke.radius) ** 2; this.ringe = this.R.length; this.abos = new Map();
    this.zuruecksetzen();
  }
  zuruecksetzen() {
    Object.assign(this, { los: null, naechster: 0, naechsterEr: 0, zeitIch: 0, zeitEr: null, imZiel: false, imZielEr: false, wrack: false, wrackBis: 0,
      platz: 1, abstandS: 0, vorbei: false, ergebnis: null, nr: 0, gesehen: new Set(), grund: '', sieger: null });
    this.ringIch = new Float64Array(this.ringe).fill(NaN); this.ringEr = new Float64Array(this.ringe).fill(NaN);
  }
  // LOS in lokalen ms (Sitzung: uhr.zuLokal(um)); vorher zählt kein Ring
  start(umLokal) { this.zuruecksetzen(); this.los = umLokal; }
  bei(art, fn) { const l = this.abos.get(art) ?? this.abos.set(art, []).get(art); l.push(fn); return () => l.splice(l.indexOf(fn) >>> 0, 1); }
  melden(art, wert) { for (const fn of this.abos.get(art) ?? []) fn(wert, this); }
  senden(obj) { obj.nr = ++this.nr; this.sitzung?.senden(obj); }
  // Rennzeit in ms seit LOS (läuft auch im Wrack und in der Pause)
  rennzeit(t = this.jetzt()) { return this.los === null ? 0 : Math.max(0, t - this.los); }
  // Countdown: ms bis LOS, danach 0
  countdownMs(t = this.jetzt()) { return this.los === null ? null : Math.max(0, this.los - t); }
  // Steht die eigene Drohne? Vor LOS, im Wrack, im Ziel und nach dem Ende
  haelt(t = this.jetzt()) { return this.los === null || t < this.los || this.wrack || this.imZiel || this.vorbei; }
  // Zustandsbits für {t:'z'}: 2 Wrack, 4 Pause, 16 im Ziel
  bits(pause = false) { return (this.wrack ? 2 : 0) | (pause ? 4 : 0) | (this.imZiel ? 16 : 0); }

  // Je Physikschritt von a nach b (Vector3 o. Ä.): nur der nächste Ring zählt, nur von vorn und nur innerhalb 1,5 × Radius.
  // Daneben zählt nicht, man muss zurück und noch einmal durch. t = Zeit des Schritts in lokalen ms, sonst jetzt(). true = Ring durchflogen
  schritt(a, b, t) {
    if (this.los === null || this.vorbei || this.imZiel || this.wrack) return false;
    const k = this.naechster, r = this.R[k]; if (!r) return false;
    const da = (a.x - r.cx) * r.nx + (a.y - r.cy) * r.ny + (a.z - r.cz) * r.nz, db = (b.x - r.cx) * r.nx + (b.y - r.cy) * r.ny + (b.z - r.cz) * r.nz;
    if (!(da < 0 && db >= 0)) return false;
    const f = da / (da - db), x = a.x + (b.x - a.x) * f - r.cx, y = a.y + (b.y - a.y) * f - r.cy, z = a.z + (b.z - a.z) * f - r.cz;
    if (x * x + y * y + z * z > this.fang2) return false;
    const jetzt = t ?? this.jetzt(); if (jetzt < this.los) return false;
    const ms = Math.round(jetzt - this.los); this.ringIch[k] = ms; this.naechster = k + 1;
    this.senden({ t: 'ring', k, um: ms });
    if (k === this.ringe - 1) { this.imZiel = true; this.zeitIch = ms; this.senden({ t: 'ziel', zeit: ms }); this.melden('ziel', ms); this.pruefen(jetzt); }
    else this.melden('ring', k);
    return true;
  }
  // Eigener Aufprall: Wrack RENNEN.wrackMs, dann meldet bild() 'neu' mit respawnPunkt(). Kein Rückspulen, die Uhr läuft weiter
  absturz() {
    if (this.los === null || this.vorbei || this.imZiel || this.wrack) return false;
    this.wrack = true; this.wrackBis = this.jetzt() + RENNEN.wrackMs; this.melden('absturz'); return true;
  }
  // [x, y, z, kurs] in der Mitte des zuletzt durchflogenen Rings, Blick entlang der Strecke; vor dem Startring der Start
  respawnPunkt() {
    const k = this.naechster - 1, st = this.strecke; if (k < 0) return [...st.start];
    const r = st.ringe[k], w = st.ringe[k + 1];
    // fast senkrechte Linie: Kurs zum nächsten Ring
    const [x, z] = Math.hypot(r.n[0], r.n[2]) > .2 || !w ? [r.n[0], r.n[2]] : [w.c[0] - r.c[0], w.c[2] - r.c[2]];
    return [r.c[0], r.c[1], r.c[2], kursVon(x, z)];
  }
  // Nachrichten des Gegners
  empfangen(m) {
    if (!m || typeof m !== 'object') return;
    if (m.nr !== undefined) { if (this.gesehen.has(m.nr)) return; this.gesehen.add(m.nr); }
    if (m.t === 'ring' && Number.isInteger(m.k) && m.k >= 0 && m.k < this.ringe && Number.isFinite(m.um)) {
      this.ringEr[m.k] = m.um; this.naechsterEr = Math.max(this.naechsterEr, m.k + 1);
    } else if (m.t === 'ziel' && Number.isFinite(m.zeit)) {
      this.zeitEr = Math.round(m.zeit); this.imZielEr = true; this.naechsterEr = this.ringe; this.ringEr[this.ringe - 1] = this.zeitEr;
      this.melden('zielEr', this.zeitEr); this.pruefen();
    } else if (m.t === 'ende') { if (!this.vorbei) this.beenden(m.grund || 'Gegner hat beendet', null, false); }
    // Aufgabe: Wer nicht im Ziel war, hat verloren. War der Gegner schon im Ziel (er wartet nur noch auf mich), entscheiden die Zeiten:
    // Meine Rennzeit liegt dann schon über seiner, er hat gewonnen
    else if (m.t === 'aufgegeben') { if (!this.vorbei) this.beenden(this.imZielEr ? 'Gegner hat das Duell verlassen' : 'Gegner hat aufgegeben', this.imZielEr ? null : 'ich', false); }
  }
  // Je Bild: Wrack vorbei, Rennzeit, Platz und Abstand, Nachzeit
  bild(jetzt = this.jetzt()) {
    if (this.los === null) return this;
    if (this.wrack && jetzt >= this.wrackBis) { this.wrack = false; this.melden('neu', this.respawnPunkt()); }
    if (!this.imZiel) this.zeitIch = this.rennzeit(jetzt);
    this.stand(this.rennzeit(jetzt)); if (!this.vorbei) this.pruefen(jetzt);
    return this;
  }
  // Platz aus dem Ringfortschritt; Abstand in s am letzten Ring, den beide durchflogen haben, live wachsend, solange der Führende schon weiter ist (+ = ich hinten)
  stand(t) {
    const ich = this.naechster, er = this.naechsterEr, k = Math.min(ich, er) - 1, d = k >= 0 ? this.ringIch[k] - this.ringEr[k] : 0;
    let g = Number.isFinite(d) ? d : 0;
    if (ich > er) g = Math.min(g, -(t - this.ringIch[er])); else if (er > ich && Number.isFinite(this.ringEr[ich])) g = Math.max(g, t - this.ringEr[ich]);
    this.abstandS = g / 1000;
    this.platz = this.imZiel && this.imZielEr ? (this.zeitIch <= this.zeitEr ? 1 : 2) : ich !== er ? (ich > er ? 1 : 2) : g <= 0 ? 1 : 2;
  }
  // Wer zuerst im Ziel ist, hat gewonnen, sobald der andere auch da ist oder RENNEN.nachzeitMs danach. Spät eintreffende Zielzeiten aus der Frist zählen noch
  // (das Ergebnis wird dann neu gerechnet und als 'ergebnis' gemeldet)
  pruefen(t = this.jetzt()) {
    if (this.vorbei) { if (this.ergebnis) { this.ergebnis = this.wertung(); this.melden('ergebnis', this.ergebnis); } return; }
    if (this.imZiel && this.imZielEr) return this.beenden('Beide im Ziel');
    const erst = this.erstesZiel(); if (erst !== null && this.rennzeit(t) >= erst + RENNEN.nachzeitMs) this.beenden(this.imZiel ? 'Gegner nicht im Ziel' : 'Nicht im Ziel');
  }
  erstesZiel() { const a = this.imZiel ? this.zeitIch : Infinity, b = this.imZielEr ? this.zeitEr : Infinity, m = Math.min(a, b); return m === Infinity ? null : m; }
  // Ende der Nachzeit in lokaler Zeit (dieselbe Uhr wie jetzt(), im Spiel performance.now(), ms): LOS + erste Zielzeit + RENNEN.nachzeitMs; null, solange keiner im Ziel ist.
  // Bis dahin muss der andere im Ziel sein (Anzeige „noch 0:24“); pruefen() beendet das Rennen genau zu dieser Zeit
  get nachzeitBis() { const erst = this.erstesZiel(); return this.los === null || erst === null ? null : this.los + erst + RENNEN.nachzeitMs; }
  wertung() {
    const erst = this.erstesZiel(), frist = erst === null ? -1 : erst + RENNEN.nachzeitMs;
    const ich = this.imZiel && this.zeitIch <= frist ? this.zeitIch : null, er = this.imZielEr && this.zeitEr <= frist ? this.zeitEr : null;
    const sieger = this.sieger ?? (ich !== null && (er === null || ich < er) ? 'ich' : er !== null && (ich === null || er < ich) ? 'er' : 'keiner');
    return { sieger, zeitIch: ich, zeitEr: er, grund: this.grund };
  }
  // Ende (eigene Feststellung oder Nachricht). sieger erzwingt den Ausgang (Aufgabe), sonst entscheiden die Zeiten. Gleiche Millisekunde = unentschieden
  beenden(grund, sieger = null, mitteilen = true) {
    if (this.vorbei) return; this.vorbei = true; this.grund = grund; this.sieger = sieger; this.ergebnis = this.wertung();
    if (mitteilen) this.senden({ t: 'ende', grund });
    this.melden('ende', this.ergebnis);
  }
}
