// Ideallinie (Wunsch vom 23.12.2026): je Karte eine vorgegebene Fluglinie, die man in bestmöglicher Zeit fliegt. Man orientiert sich immer an derselben
// Strecke; wer genau auf der Linie fliegt, erreicht die Vorgabezeit.
// Linien je Karte: src/linien/<kartenid>.js, export default [{ id, name, beschreibung, punkte: [[x, y, z], …], radius, start: { kurs } }] (docs/NACHTBAU-2412.md).
// Die Punkte sind Stützpunkte einer zentripetalen Catmull-Rom-Kurve in Spielkoordinaten, erster Punkt = Startring, letzter = Zielring. Freiwillig dazu:
// eng: [[von, bis], …] Meter entlang der Linie, in denen das Prüfwerkzeug 1,5 m statt 3 m Abstand verlangt (enge Durchflüge), oder engBei: [[x, y, z, ±m], …] um Orte herum; tore: true (Parcours: die Punkte
// folgen beim Laden den Toren des Rennens, die Linie ist dort nur Hilfe, Uhr und Wertung bleiben beim Torrennen).
// Vorgabe: Kurve alle 0,5 m abgetastet, Tempo je Punkt v = min(vmax, √(aquer · R)) mit Steig- und Sinkgrenze, dann vorwärts beschleunigen und rückwärts bremsen (along).
// Uhr ab dem Startring, Ziel im Zielring. Kontrollringe alle rund 25 m müssen im Korridor (radius × 1,5) durchflogen werden, sonst zählt der Lauf nicht.
// Gezeichnet wird in einem eigenen Durchgang nach der Welt, im alten und im neuen Grafikweg gleich: Band, Ringe, Tempo-Geist, Bestzeit-Geist = 4 Zeichenaufrufe.
// Die Farben der Shader sind fertige Bildschirmfarben (sRGB, ohne Tonwertkurve), damit das Band in beiden Grafikwegen gleich aussieht.
import { BoxGeometry, BufferGeometry, CatmullRomCurve3, DoubleSide, Float32BufferAttribute, Group, Matrix4, Mesh, PlaneGeometry, Quaternion, Scene, ShaderMaterial, TorusGeometry, Vector3 } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import * as Buch from './flugbuch.js';

export const SCHRITT = .5, RINGABSTAND = 25, ANLAUF = 2, SICHT = 200, GEIST_HZ = 10;
// Kartenplatz → Kennung der Liniendatei src/linien/<kennung>.js (Plätze wie in src/karten/index.js)
export const KENNUNG = ['cinque', 'wald', 'teufelsberg', 'berlin', 'parcours', 'duisburg'];
const PARCOURS = 4, G = 9.80665, SPEICHER = 'drift-linien', GEISTER = 'drift-linien-geist';

// ---------------------------------------------------------------- Leistung der Drohnen

// Ersatztabelle, bis die Drohnenblätter (src/drohnen.js, leistung: { vmax, aquer, along }) zusammengeführt sind. vmax m/s, aquer und along m/s².
// steigen/sinken (m/s): die Modi mit Lageregelung begrenzen die Steig- und Sinkrate (up/down in R3, src/game.js), Acro nicht.
export const ERSATZ = {
  miniC: { vmax: 6, aquer: 3, along: 2, steigen: 2, sinken: 1.5 },
  miniN: { vmax: 10, aquer: 4, along: 3, steigen: 3, sinken: 3 },
  miniS: { vmax: 16, aquer: 6, along: 5, steigen: 5, sinken: 3.5 },
  fpvN: { vmax: 15, aquer: 6, along: 6, steigen: 8, sinken: 7 },
  fpvS: { vmax: 27, aquer: 10, along: 9, steigen: 15, sinken: 10 },
  acro: { vmax: 38, aquer: 18, along: 16 }
};
// blatt = Drohnenblatt aus src/drohnen.js (freiwillig). Ohne Blatt gilt die Ersatztabelle, unbekannte Profile rechnen wie fpvN
export function leistungVon(profilId, blatt = null) {
  const l = blatt?.leistung, e = ERSATZ[profilId], basis = l ?? e ?? ERSATZ.fpvN;
  return { vmax: basis.vmax, aquer: basis.aquer, along: basis.along, steigen: l?.steigen ?? blatt?.steigen ?? e?.steigen ?? Infinity, sinken: l?.sinken ?? blatt?.sinken ?? e?.sinken ?? Infinity };
}

// ---------------------------------------------------------------- Kurve und Vorgabe

// Zentripetale Catmull-Rom-Kurve durch die Stützpunkte, gleichmäßig alle ~0,5 m abgetastet. R = Krümmungsradius (Umkreis über ±2 m)
export function kurveBauen(punkte, schritt = SCHRITT) {
  const stuetz = punkte.map(([x, y, z]) => new Vector3(x, y, z)), c = new CatmullRomCurve3(stuetz, false, 'centripetal');
  let grob = 0; for (let i = 1; i < stuetz.length; i++) grob += stuetz[i].distanceTo(stuetz[i - 1]);
  c.arcLengthDivisions = Math.max(200, Math.ceil(grob * 4));
  const laenge = c.getLength(), n = Math.max(2, Math.round(laenge / schritt) + 1), ds = laenge / (n - 1);
  const pos = new Float64Array(n * 3), tan = new Float64Array(n * 3), R = new Float64Array(n), q = new Vector3();
  for (let i = 0; i < n; i++) { c.getPointAt(i / (n - 1), q); pos[3 * i] = q.x; pos[3 * i + 1] = q.y; pos[3 * i + 2] = q.z; }
  for (let i = 0; i < n; i++) {
    const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1), x = pos[3 * b] - pos[3 * a], y = pos[3 * b + 1] - pos[3 * a + 1], z = pos[3 * b + 2] - pos[3 * a + 2], l = Math.hypot(x, y, z) || 1;
    tan[3 * i] = x / l; tan[3 * i + 1] = y / l; tan[3 * i + 2] = z / l;
  }
  const K = 4;
  for (let i = 0; i < n; i++) {
    let a = i - K, b = i + K; if (a < 0) { b -= a; a = 0; } if (b > n - 1) { a = Math.max(0, a - (b - n + 1)); b = n - 1; }
    const m = (a + b) >> 1; if (m === a || m === b) { R[i] = Infinity; continue; }
    const ax = pos[3 * m] - pos[3 * a], ay = pos[3 * m + 1] - pos[3 * a + 1], az = pos[3 * m + 2] - pos[3 * a + 2], bx = pos[3 * b] - pos[3 * m], by = pos[3 * b + 1] - pos[3 * m + 1], bz = pos[3 * b + 2] - pos[3 * m + 2];
    const kx = ay * bz - az * by, ky = az * bx - ax * bz, kz = ax * by - ay * bx, kreuz = Math.hypot(kx, ky, kz);
    R[i] = kreuz < 1e-9 ? Infinity : Math.hypot(ax, ay, az) * Math.hypot(bx, by, bz) * Math.hypot(ax + bx, ay + by, az + bz) / (2 * kreuz);
  }
  return { n, ds, laenge, pos, tan, R };
}

// Vorgabe-Tempo je Punkt und Vorgabezeit. v0 = Tempo im Startring (Anlauf aus dem Stand über ANLAUF Meter). farbe: 0 bremsen, ,5 Kurve halten, 1 Vollgas
export function tempoProfil(k, l, v0 = anlaufTempo(l)) {
  const { n, ds, tan, R } = k, v = new Float64Array(n), t = new Float64Array(n), farbe = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let g = Math.min(l.vmax, Math.sqrt(l.aquer * R[i]));
    const sy = tan[3 * i + 1];
    if (sy > .02) g = Math.min(g, l.steigen / sy); else if (sy < -.02) g = Math.min(g, l.sinken / -sy);
    v[i] = g;
  }
  v[0] = Math.min(v[0], v0);
  for (let i = 1; i < n; i++) v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * l.along * ds));
  for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * l.along * ds));
  for (let i = 1; i < n; i++) t[i] = t[i - 1] + 2 * ds / Math.max(1e-3, v[i - 1] + v[i]);
  // Farbe aus der Beschleunigung der Vorgabe: bremsen rot, Vollgas grün, Kurventempo halten gelb bis grün je nach Tempo. Über ±1,5 m geglättet, sonst flackern die Übergänge
  const roh = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const j = Math.min(n - 1, i + 1), a = j === i ? 0 : (v[j] ** 2 - v[i] ** 2) / (2 * ds);
    roh[i] = a < -.2 * l.along ? 0 : a > .2 * l.along || v[i] > .97 * l.vmax ? 1 : .5 + .5 * Math.min(1, Math.max(0, (v[i] / l.vmax - .45) / .5));
  }
  for (let i = 0; i < n; i++) { let s = 0, z = 0; for (let j = Math.max(0, i - 3); j <= Math.min(n - 1, i + 3); j++) { s += roh[j]; z++; } farbe[i] = s / z; }
  return { v, t, farbe, zeit: t[n - 1], leistung: l };
}
export const anlaufTempo = (l, weg = ANLAUF) => Math.min(l.vmax, Math.sqrt(2 * l.along * weg));

// Zeit der Vorgabe bis zum Bogen s, und umgekehrt der Bogen zur Zeit τ
export function zeitBei(k, p, s) { const f = Math.max(0, Math.min(k.n - 1, s / k.ds)), i = Math.min(k.n - 2, Math.floor(f)), u = f - i; return p.t[i] + (p.t[i + 1] - p.t[i]) * u; }
export function bogenBei(k, p, tau) {
  const t = p.t; if (tau <= 0) return 0; if (tau >= t[k.n - 1]) return k.laenge;
  let a = 0, b = k.n - 1; while (b - a > 1) { const m = (a + b) >> 1; if (t[m] <= tau) a = m; else b = m; }
  return (a + (tau - t[a]) / Math.max(1e-9, t[b] - t[a])) * k.ds;
}
const punktBei = (k, s, aus) => { const f = Math.max(0, Math.min(k.n - 1, s / k.ds)), i = Math.min(k.n - 2, Math.floor(f)), u = f - i, P = k.pos; return aus.set(P[3 * i] + (P[3 * i + 3] - P[3 * i]) * u, P[3 * i + 1] + (P[3 * i + 4] - P[3 * i + 1]) * u, P[3 * i + 2] + (P[3 * i + 5] - P[3 * i + 2]) * u); };
const tangenteBei = (k, i, aus) => aus.set(k.tan[3 * i], k.tan[3 * i + 1], k.tan[3 * i + 2]);
// Azimut (Grad von Nord im Uhrzeigersinn, Spiel: x Ost, z Süd) wie die Startpunkte der Karten
const kursVon = (x, z) => ((Math.atan2(x, -z) / Math.PI * 180) + 360) % 360;

// Eine Linie für das Spiel vorbereiten: Kurve, Ringe, Startpunkt. Wirft bei unbrauchbaren Daten
export function aufbereiten(def, kartenId = '') {
  if (!def?.id || !Array.isArray(def.punkte) || def.punkte.length < 2 || !def.punkte.every(p => p?.length === 3 && p.every(Number.isFinite))) throw Error('Linie ohne gültige Punkte: ' + (def?.id ?? '?'));
  const k = kurveBauen(def.punkte), radius = def.radius ?? 4, m = Math.max(1, Math.round(k.laenge / RINGABSTAND)), eng = [...(def.eng ?? [])];
  for (const [x, y, z, h] of def.engBei ?? []) { let b = 0, bd = Infinity; for (let i = 0; i < k.n; i++) { const d = (k.pos[3 * i] - x) ** 2 + (k.pos[3 * i + 1] - y) ** 2 + (k.pos[3 * i + 2] - z) ** 2; if (d < bd) { bd = d; b = i; } } eng.push([b * k.ds - h, b * k.ds + h]); }
  const ringe = Array.from({ length: m + 1 }, (_, j) => { const s = j * k.laenge / m, i = Math.min(k.n - 1, Math.round(s / k.ds)); return { s, i, c: punktBei(k, s, new Vector3()), n: tangenteBei(k, i, new Vector3()) }; });
  const t0 = tangenteBei(k, 0, new Vector3()), c0 = ringe[0].c, kurs = def.start?.kurs ?? kursVon(t0.x, t0.z);
  return { def, id: def.id, karte: kartenId, name: def.name ?? def.id, beschreibung: def.beschreibung ?? '', radius, kurve: k, ringe, eng, tore: !!def.tore, anlauf: def.anlauf ?? ANLAUF,
    start: [c0.x - t0.x * ANLAUF, c0.y - t0.y * ANLAUF, c0.z - t0.z * ANLAUF, kurs], profile: {} };
}
// Vorgabe je Profil, einmal gerechnet
function profilVon(st, profilId) { const l = leistungVon(profilId, datenblatt(profilId)), key = profilId + JSON.stringify(l); return st.profile[key] ??= tempoProfil(st.kurve, l, anlaufTempo(l, st.anlauf)); }

// ---------------------------------------------------------------- Lauf: Ringe, Uhr, Treue, Aufzeichnung

const _a = new Vector3(), _b = new Vector3();
export class Lauf {
  // nurAnzeige: Parcours, die Uhr gehört dem Torrennen; die Linie zeigt nur Band und Tempo-Geist
  constructor(strecke, profil, nurAnzeige = false) {
    Object.assign(this, { st: strecke, profil, nurAnzeige, zustand: 'bereit', naechster: 0, start: null, zeit: null, gueltig: true, grund: '', i: 0, s: 0, abw: 0, treueZeit: 0, gesamt: 0, verpasst: null, geist: [], zuletzt: null });
  }
  get vorgabe() { return this.profil.zeit; }
  laufzeit(t) { return this.start === null ? 0 : this.zeit ?? t - this.start; }
  verlassen(grund, s) { if (this.gueltig) { this.gueltig = false; this.grund = grund; this.verpasst = s; } }
  // Ein Physikschritt von a nach b (Zeiten t0, t1). true = Zielring durchflogen
  schritt(a, b, t0, t1, q) {
    if (this.nurAnzeige || this.zustand === 'ziel') return false;
    const r = this.st.ringe[this.naechster], da = _a.subVectors(a, r.c).dot(r.n), db = _b.subVectors(b, r.c).dot(r.n);
    if (da < 0 && db >= 0) {
      const f = da / (da - db), x = a.x + (b.x - a.x) * f - r.c.x, y = a.y + (b.y - a.y) * f - r.c.y, z = a.z + (b.z - a.z) * f - r.c.z, d = Math.hypot(x, y, z), tx = t0 + (t1 - t0) * f, R = this.st.radius;
      // Weit draußen durch die gedachte Ebene eines Rings ist kein Versuch (Linien kehren um). Verpasste Ringe meldet fortschritt()
      if (d <= R * 4) {
        const drin = d <= R * 1.5, letzter = this.naechster === this.st.ringe.length - 1;
        if (this.naechster === 0) { if (!drin) return false; this.start = tx; this.zustand = 'laeuft'; this.aufzeichnen(b, q, 0); }
        else if (!drin) this.verlassen(letzter ? 'Zielring verfehlt' : 'Linie verlassen', r.s);
        if (letzter && this.zustand === 'laeuft') { this.zeit = tx - this.start; this.zustand = 'ziel'; this.aufzeichnen(b, q, this.zeit, true); return true; }
        this.naechster++;
      }
    }
    if (this.zustand === 'laeuft') this.aufzeichnen(b, q, t1 - this.start);
    return false;
  }
  // Aufzeichnung für den Bestzeit-Geist: 10-mal je Sekunde Ort und Lage
  aufzeichnen(p, q, tau, ende = false) {
    const g = this.geist; if (!ende && g.length / 7 > tau * GEIST_HZ) return; if (g.length > 7 * 6000) return;
    g.push(+p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2), +q.x.toFixed(3), +q.y.toFixed(3), +q.z.toFixed(3), +q.w.toFixed(3));
  }
  // Einmal je Bild: nächster Punkt der Linie (lokal gesucht, die Linie darf sich kreuzen), Abweichung, Treue, verpasste Ringe
  fortschritt(p, dt) {
    const k = this.st.kurve, P = k.pos; let best = this.i, bd = Infinity;
    const such = (von, bis) => { for (let i = Math.max(0, von); i <= Math.min(k.n - 1, bis); i++) { const d = (P[3 * i] - p.x) ** 2 + (P[3 * i + 1] - p.y) ** 2 + (P[3 * i + 2] - p.z) ** 2; if (d < bd) { bd = d; best = i; } } };
    such(this.i - 60, this.i + 160);
    if (bd > 40 * 40) such(0, k.n - 1);                                // verloren (zurückgespult, weit weg): ganze Linie
    // fein zwischen den Nachbarn
    const j = best < k.n - 1 ? best : best - 1, ex = P[3 * j + 3] - P[3 * j], ey = P[3 * j + 4] - P[3 * j + 1], ez = P[3 * j + 5] - P[3 * j + 2], el = ex * ex + ey * ey + ez * ez || 1;
    const u = Math.max(0, Math.min(1, ((p.x - P[3 * j]) * ex + (p.y - P[3 * j + 1]) * ey + (p.z - P[3 * j + 2]) * ez) / el));
    this.i = best; this.s = (j + u) * k.ds;
    this.abw = Math.hypot(P[3 * j] + ex * u - p.x, P[3 * j + 1] + ey * u - p.y, P[3 * j + 2] + ez * u - p.z);
    if (this.zustand === 'laeuft' && dt > 0) { this.gesamt += dt; if (this.abw <= this.st.radius) this.treueZeit += dt; }
    // Ring umflogen: Ebene nie im Korridor gekreuzt, aber schon 12 m weiter
    while (!this.nurAnzeige && this.zustand === 'laeuft' && this.naechster < this.st.ringe.length - 1 && this.s > this.st.ringe[this.naechster].s + 12) { this.verlassen('Linie verlassen', this.st.ringe[this.naechster].s); this.naechster++; }
  }
  get treue() { return this.gesamt > 0 ? this.treueZeit / this.gesamt : 1; }
  // Abstand zum Tempo-Geist in Sekunden: + = langsamer als die Vorgabe
  geistAbstand(t) { return this.start === null ? 0 : this.laufzeit(t) - zeitBei(this.st.kurve, this.profil, this.s); }
  // Nach „3 s zurück“: der Lauf geht weiter, zählt aber nicht. Ringe ab der neuen Lage
  zurueck(p) {
    if (this.zustand !== 'laeuft') { this.i = 0; this.fortschritt(p, 0); return; }
    this.verlassen('3 s zurück', this.s); this.i = 0; this.fortschritt(p, 0);
    const j = this.st.ringe.findIndex(r => r.s > this.s - 1); this.naechster = j < 0 ? this.st.ringe.length - 1 : Math.max(1, j);
  }
}
// Medaille und Bestzeit gibt es nur ab 60 % Treue: Wer neben der Linie fliegt, ist oft schneller, fliegt aber nicht die Linie
export const TREUE_MIN = .6;
export function medailleVon(zeit, vorgabe, treue) { if (!(zeit > 0) || treue < TREUE_MIN) return null; const q = zeit / vorgabe; return q <= 1.05 ? 'gold' : q <= 1.2 ? 'silber' : q <= 1.4 ? 'bronze' : null; }
const MEDAILLE = { gold: 'Gold', silber: 'Silber', bronze: 'Bronze' };

// ---------------------------------------------------------------- Speicher: Bestzeiten und Geister

const lesen = k => { try { const v = JSON.parse(localStorage.getItem(k) || '{}'); return v && typeof v === 'object' ? v : {}; } catch { return {}; } };
const schreiben = (k, v) => { try { localStorage.setItem(k, typeof v === 'string' ? v : JSON.stringify(v)); return true; } catch { return false; } };
const schluessel = (st, profilId) => st.karte + '/' + st.id + '/' + profilId;
const zaehlt = b => b && b.zeit > 0 && !(b.treue < TREUE_MIN) ? b : null;
export const bestzeit = (st, profilId) => zaehlt(lesen(SPEICHER)[schluessel(st, profilId)] ?? null);
// Geister kompakt: Ort in Zentimetern als Schritt zur vorigen Probe, Lage in Tausendsteln, alles Int16 als Base64 (14 Byte je Probe statt rund 50 Zeichen
// JSON; genau so fein wie die Aufzeichnung). Höchstens GEIST_JE_KARTE Geister je Karte und GEIST_ZEICHEN Zeichen insgesamt, der älteste geht zuerst.
// So bleibt der Speicher für Einstellungen (drift-1) und Flugbuch immer frei
export const GEIST_JE_KARTE = 8, GEIST_ZEICHEN = 600000;
const i16 = v => Math.max(-32767, Math.min(32767, Math.round(v)));
export function geistPacken(g) {
  const n = Math.floor(g.length / 7), d = new Int16Array(n * 7), a = [g[0], g[1], g[2]], v = a.map(x => Math.round(x * 100));
  for (let i = 0; i < n; i++) {
    const o = 7 * i; for (let c = 0; c < 3; c++) { const w = Math.round(g[o + c] * 100); d[o + c] = i16(w - v[c]); v[c] += d[o + c]; }
    for (let c = 3; c < 7; c++) d[o + c] = i16(g[o + c] * 1000);
  }
  const u = new Uint8Array(d.buffer); let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
  return { am: Date.now(), n, a, d: btoa(s) };
}
export function geistEntpacken(e) {
  if (Array.isArray(e)) return e.length >= 14 ? e : null;                                      // erste Form: Zahlenliste
  if (!e || typeof e.d !== 'string' || !Array.isArray(e.a)) return null;
  try {
    const s = atob(e.d), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    const d = new Int16Array(u.buffer, 0, u.length >> 1), n = Math.floor(d.length / 7), g = new Array(n * 7), v = e.a.map(x => Math.round(x * 100));
    for (let i = 0; i < n; i++) { const o = 7 * i; for (let c = 0; c < 3; c++) { v[c] += d[o + c]; g[o + c] = v[c] / 100; } for (let c = 3; c < 7; c++) g[o + c] = d[o + c] / 1000; }
    return n >= 2 ? g : null;
  } catch { return null; }
}
const geistVon = (st, profilId) => geistEntpacken(lesen(GEISTER)[schluessel(st, profilId)]);
// Neuen Geist ablegen: je Karte und insgesamt begrenzt, notfalls weitere alte Geister opfern, zuletzt den neuen
function geistMerken(key, g) {
  const alle = lesen(GEISTER), karte = key.slice(0, key.indexOf('/') + 1), alter = k => alle[k]?.am ?? 0;
  alle[key] = geistPacken(g);
  const andere = Object.keys(alle).filter(k => k !== key).sort((a, b) => alter(a) - alter(b));
  let zuViel = andere.filter(k => k.startsWith(karte)).length + 1 - GEIST_JE_KARTE;
  for (const k of andere) if (zuViel > 0 && k.startsWith(karte)) { delete alle[k]; zuViel--; }
  for (const k of [...andere.filter(k => k in alle), key]) { const text = JSON.stringify(alle); if (text.length <= GEIST_ZEICHEN && schreiben(GEISTER, text)) return true; delete alle[k]; }
  schreiben(GEISTER, alle); return false;
}
// Gewerteter Lauf: Bestzeit und Geist ersetzen, wenn schneller und mit Treue ab 60 %. Rückgabe: vorige Bestzeit (oder null), ob neu, Medaille
function merken(st, profilId, lauf) {
  const alle = lesen(SPEICHER), key = schluessel(st, profilId), vor = zaehlt(alle[key] ?? null), medaille = medailleVon(lauf.zeit, lauf.vorgabe, lauf.treue);
  if (lauf.treue < TREUE_MIN || (vor && vor.zeit <= lauf.zeit)) return { vor, neu: false, medaille };
  alle[key] = { zeit: +lauf.zeit.toFixed(3), vorgabe: +lauf.vorgabe.toFixed(3), treue: +lauf.treue.toFixed(3), medaille, am: new Date().toISOString().slice(0, 19) + 'Z' };
  const ok = schreiben(SPEICHER, alle); if (ok) geistMerken(key, lauf.geist);
  return { vor, neu: ok, medaille };
}

// ---------------------------------------------------------------- Linien je Karte laden

const geladen = new Map();
// Alle Dateien in src/linien/ landen im Bau (esbuild sammelt den Muster-Import). Fehlt die Datei einer Karte, hat sie keine Linien.
// Der Muster-Import von esbuild wirft dann sofort und nicht erst im Promise (__glob: „Module not found in bundle“); deshalb try/catch in einer async-Funktion
async function laden(kartenId) {
  try { const m = await import(`./linien/${kartenId}.js`); return Array.isArray(m.default) ? m.default : []; }
  catch (e) { if (!/not found|failed to fetch|cannot find/i.test(e?.message ?? '')) console.warn('Ideallinie: Linien für ' + kartenId + ' nicht lesbar: ' + e?.message); return []; }
}
export function linienVon(kartenId) {
  if (!geladen.has(kartenId)) geladen.set(kartenId, laden(kartenId));
  return geladen.get(kartenId);
}
// Parcours: Punkte durch die Tormitten des Rennens, vorne der Startpunkt des Rennens. Eng (1,5 m) je Tor ±14 m: Torrahmen, Tunnel und Brücken gehören dazu
function toreAnwenden(def, parcours) {
  const tore = parcours?.tore; if (!tore?.length) return def;
  const punkte = tore.map(t => [t.x, t.y, t.z]), start = parcours.start;
  return { ...def, punkte, engBei: punkte.map(p => [...p, 14]), start: { kurs: def.start?.kurs ?? 0 }, anlauf: start ? Math.max(ANLAUF, Math.hypot(start[0] - punkte[0][0], start[1] - punkte[0][1], start[2] - punkte[0][2])) : ANLAUF };
}

// ---------------------------------------------------------------- Zeichnen

const NAH = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_vertex>`;
// Band: liegt wie eine Fahrbahn 1,1 m unter der Linie (eine Linie durch das Auge sähe man nur als Punkt). Wer genau auf der Linie fliegt, sieht es vor sich
// zusammenlaufen wie eine Straße. Mit der Entfernung etwas breiter, damit es lesbar bleibt. Steile Stücke: Querachse aus x statt aus der Senkrechten
const BAND_V = NAH + /* glsl */ `
attribute vec3 tangente; attribute float seite, bogen, farbe;
uniform float uBreite, uUnter;
varying float vSeite, vBogen, vFarbe, vAbstand;
void main() {
  vec3 quer = cross(tangente, vec3(0., 1., 0.)); float l = length(quer); quer = l > .15 ? quer / l : normalize(cross(tangente, vec3(1., 0., 0.)));
  vec3 oben = normalize(cross(quer, tangente));
  vec3 p = position - oben * uUnter; float abst = length(cameraPosition - p);
  p += quer * seite * uBreite * .5 * (1. + abst * .008);
  vSeite = seite; vBogen = bogen; vFarbe = farbe; vAbstand = abst;
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
  #include <logdepthbuf_vertex>
}`;
const FARBEN = /* glsl */ `
uniform float uS, uVoraus, uZeit, uDeck;
vec3 tempoFarbe(float f) { vec3 rot = vec3(1., .09, .05), gelb = vec3(1., .72, .04), gruen = vec3(.18, 1., .28); return f < .5 ? mix(rot, gelb, smoothstep(0., .5, f)) : mix(gelb, gruen, smoothstep(.5, 1., f)); }
float sicht(float b) { float vor = b - uS; return smoothstep(-2., 9., vor) * (1. - smoothstep(uVoraus * .62, uVoraus, vor)); }`;
const BAND_F = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_fragment>
` + FARBEN + /* glsl */ `
varying float vSeite, vBogen, vFarbe, vAbstand;
void main() {
  float a0 = sicht(vBogen); if (a0 <= .002) discard;
  float q = abs(vSeite);
  // Pfeile alle 5 m, Spitze nach vorn, wandern langsam mit der Flugrichtung
  float c = fract((vBogen + q * 1.6 - uZeit * 5.) / 5.), pfeil = smoothstep(0., .045, c) * (1. - smoothstep(.17, .24, c)) * (1. - smoothstep(.62, .78, q));
  float kern = 1. - smoothstep(.16, .3, q), saum = 1. - smoothstep(.3, 1., q), rand = smoothstep(.55, .66, q) * (1. - smoothstep(.72, .86, q));
  vec3 f = tempoFarbe(vFarbe);
  vec3 col = mix(f * .9, vec3(1.), kern * .55 + pfeil * .7);
  // direkt unter der Kamera ist das Band riesig: dort nur Kern und Pfeile, schwächer, ohne den breiten Schein und mit blassen Rändern
  // (sonst laufen in Kurven und im Sturzflug zwei kräftige Streifen von der Drohne zum unteren Bildrand)
  float nah = smoothstep(2.5, 16., vAbstand);
  float a = max(max(kern * .95, pfeil * .92) * mix(.5, 1., nah), max(saum * saum * .42 * nah, rand * .55 * mix(.2, 1., nah)));
  // weit weg dünner und blasser, sonst überstrahlt das Band die Welt
  a *= a0 * uDeck * (1. - smoothstep(140., 320., vAbstand) * .45);
  gl_FragColor = vec4(col, a);
  #include <logdepthbuf_fragment>
}`;
// Ringe: dünne Kreise quer zur Linie, Linienstärke in Bildpunkten fast gleich. Start und Ziel kariert
const RING_V = NAH + /* glsl */ `
attribute vec3 radial; attribute float aussen, bogen, art, winkel;
uniform float uRadius;
varying float vBogen, vArt, vWinkel, vAbstand, vAussen;
void main() {
  vec3 m = position, rp = m + radial * uRadius * (art > .5 ? 1.25 : 1.); float abst = length(cameraPosition - rp);
  float dicke = (art > .5 ? .2 : .07) * (1. + abst * .03);
  vec3 p = rp + radial * dicke * (aussen - .5);
  vBogen = bogen; vArt = art; vWinkel = winkel; vAbstand = abst; vAussen = aussen;
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
  #include <logdepthbuf_vertex>
}`;
const RING_F = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_fragment>
` + FARBEN + /* glsl */ `
uniform float uNaechster;
varying float vBogen, vArt, vWinkel, vAbstand, vAussen;
void main() {
  float a0 = sicht(vBogen); if (a0 <= .002) discard;
  float kante = 1. - smoothstep(.25, .5, abs(vAussen - .5));
  vec3 col = vec3(.92, .97, 1.); float a = .34;
  if (abs(vBogen - uNaechster) < .5) { col = vec3(1.); a = .78; }
  if (vArt > .5) { float feld = step(.5, fract(vWinkel * 12. / 6.2832)) ; col = vArt > 1.5 ? mix(vec3(.05), vec3(1.), feld) : mix(vec3(.85, 1., .26), vec3(1.), feld * .35); a = .92; }
  gl_FragColor = vec4(col, a * kante * a0 * uDeck);
  #include <logdepthbuf_fragment>
}`;
// Geist: kleine Drohne mit Leuchthof in einem Zeichenaufruf. Ab 14 m wächst sie mit der Entfernung, damit sie im Bild nicht verschwindet.
// Unter 7 m blendet sie aus, unter 2,5 m ist sie weg: Wer im Tempo der Vorgabe fliegt, hätte sie sonst groß mitten im Bild (den Abstand nennt die Anzeige)
const GEIST_V = NAH + /* glsl */ `
attribute float halo;
uniform vec3 uMitte;
varying vec3 vN, vBlick; varying float vHalo, vNah; varying vec2 vUv;
void main() {
  float abst = length(cameraPosition - uMitte), sk = max(1., abst / 14.);
  vHalo = halo; vUv = uv; vNah = smoothstep(2.5, 7., abst);
  if (vNah < .002) { gl_Position = vec4(0., 0., 2., 1.); return; }                 // ganz nah: gar nicht zeichnen (liegt hinter der fernen Ebene)
  if (halo > .5) { vec4 mv = viewMatrix * vec4(uMitte, 1.); mv.xy += (uv - .5) * 1.5 * sk; gl_Position = projectionMatrix * mv; }
  else { vec3 w = uMitte + ((modelMatrix * vec4(position, 1.)).xyz - uMitte) * sk; vN = normalize(mat3(modelMatrix) * normal); vBlick = normalize(cameraPosition - w); gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }
  #include <logdepthbuf_vertex>
}`;
const GEIST_F = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_fragment>
uniform vec3 uFarbe; uniform float uDeck;
varying vec3 vN, vBlick; varying float vHalo, vNah; varying vec2 vUv;
void main() {
  if (vHalo > .5) { float r = length(vUv - .5) * 2.; float a = pow(max(0., 1. - r), 2.2) * .5; if (a < .004) discard; gl_FragColor = vec4(uFarbe, a * uDeck * vNah); }
  else { float fr = pow(1. - abs(dot(normalize(vN), normalize(vBlick))), 2.); vec3 c = uFarbe * (.62 + .38 * fr) + fr * .45; gl_FragColor = vec4(c, (.78 + .22 * fr) * uDeck * vNah); }
  #include <logdepthbuf_fragment>
}`;
const gemeinsam = () => ({ uS: { value: 0 }, uVoraus: { value: SICHT }, uZeit: { value: 0 }, uDeck: { value: 1 } });

function bandBauen(st, prof, u) {
  const k = st.kurve, n = k.n, pos = new Float32Array(n * 6), tan = new Float32Array(n * 6), seite = new Float32Array(n * 2), bogen = new Float32Array(n * 2), farbe = new Float32Array(n * 2), idx = [];
  for (let i = 0; i < n; i++) for (let s = 0; s < 2; s++) {
    const v = 2 * i + s; for (let c = 0; c < 3; c++) { pos[3 * v + c] = k.pos[3 * i + c]; tan[3 * v + c] = k.tan[3 * i + c]; }
    seite[v] = s ? 1 : -1; bogen[v] = i * k.ds; farbe[v] = prof.farbe[i];
  }
  for (let i = 0; i < n - 1; i++) idx.push(2 * i, 2 * i + 1, 2 * i + 3, 2 * i, 2 * i + 3, 2 * i + 2);
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(pos, 3)); g.setAttribute('tangente', new Float32BufferAttribute(tan, 3));
  g.setAttribute('seite', new Float32BufferAttribute(seite, 1)); g.setAttribute('bogen', new Float32BufferAttribute(bogen, 1)); g.setAttribute('farbe', new Float32BufferAttribute(farbe, 1)); g.setIndex(idx);
  g.computeBoundingSphere(); g.boundingSphere.radius += 30;
  const m = new Mesh(g, new ShaderMaterial({ name: 'linie_band', vertexShader: BAND_V, fragmentShader: BAND_F, uniforms: { ...u, uBreite: { value: 1.5 }, uUnter: { value: 1.1 } }, transparent: true, depthWrite: false, side: DoubleSide, toneMapped: false }));
  m.name = 'linie_band'; m.renderOrder = 1; m.frustumCulled = false; return m;
}
function ringeBauen(st, u) {
  const N = 40, pos = [], radial = [], aussen = [], bogen = [], art = [], winkel = [], idx = [], a = new Vector3(), b = new Vector3(), hoch = new Vector3(0, 1, 0);
  st.ringe.forEach((r, j) => {
    // Achsen quer zur Linie; bei senkrechter Linie hilft x
    a.crossVectors(r.n, Math.abs(r.n.y) > .95 ? new Vector3(1, 0, 0) : hoch).normalize(); b.crossVectors(r.n, a).normalize();
    const v0 = pos.length / 3, k = j === 0 ? 1 : j === st.ringe.length - 1 ? 2 : 0;
    for (let i = 0; i <= N; i++) {
      const w = i / N * Math.PI * 2, rx = a.x * Math.cos(w) + b.x * Math.sin(w), ry = a.y * Math.cos(w) + b.y * Math.sin(w), rz = a.z * Math.cos(w) + b.z * Math.sin(w);
      for (const o of [0, 1]) { pos.push(r.c.x, r.c.y, r.c.z); radial.push(rx, ry, rz); aussen.push(o); bogen.push(r.s); art.push(k); winkel.push(w); }
      if (i < N) { const v = v0 + 2 * i; idx.push(v, v + 1, v + 3, v, v + 3, v + 2); }
    }
  });
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(pos, 3)); g.setAttribute('radial', new Float32BufferAttribute(radial, 3));
  for (const [n, w] of [['aussen', aussen], ['bogen', bogen], ['art', art], ['winkel', winkel]]) g.setAttribute(n, new Float32BufferAttribute(w, 1));
  g.setIndex(idx); g.computeBoundingSphere();
  const m = new Mesh(g, new ShaderMaterial({ name: 'linie_ringe', vertexShader: RING_V, fragmentShader: RING_F, uniforms: { ...u, uRadius: { value: st.radius }, uNaechster: { value: -1 } }, transparent: true, depthWrite: false, side: DoubleSide, toneMapped: false }));
  m.name = 'linie_ringe'; m.renderOrder = 2; m.frustumCulled = false; return m;
}
// Einfache Geist-Drohne: Rumpf, X-Arme, vier Rotorringe, Kamera vorn. Nase zeigt nach −z wie bei der Spiel-Drohne
function geistTeile() {
  const teile = [new BoxGeometry(.17, .07, .3)];
  for (const w of [Math.PI / 4, -Math.PI / 4]) teile.push(new BoxGeometry(.66, .03, .045).rotateY(w));
  for (const [x, z] of [[.233, .233], [-.233, .233], [.233, -.233], [-.233, -.233]]) teile.push(new TorusGeometry(.125, .016, 5, 22).rotateX(Math.PI / 2).translate(x, .035, z));
  teile.push(new BoxGeometry(.06, .05, .05).translate(0, .03, -.17));
  return teile;
}
// Teile zu einem Netz mit Leuchthof zusammenfassen: ein Zeichenaufruf je Geist, gleich welches Modell
function geistGeometrie(teile) {
  const gleich = teile.map(t => {
    const g = new BufferGeometry(), q = t.index ? t.toNonIndexed() : t; g.setAttribute('position', q.attributes.position.clone());
    if (q.attributes.normal) g.setAttribute('normal', q.attributes.normal.clone()); else { g.computeVertexNormals(); }
    const n = g.attributes.position.count; g.setAttribute('uv', new Float32BufferAttribute(new Float32Array(n * 2), 2)); g.setAttribute('halo', new Float32BufferAttribute(new Float32Array(n), 1)); return g;
  });
  const hof = new PlaneGeometry(1, 1).toNonIndexed(); hof.setAttribute('halo', new Float32BufferAttribute(new Float32Array(6).fill(1), 1)); gleich.push(hof);
  return mergeGeometries(gleich);
}
let geistModell = null;
// setzeGeistModell(fn): fn(profilId) → THREE.Object3D, Nase nach −z, Mitte im Ursprung, Maße in Metern (später aus src/drohnen.js). Die Netze werden zu einem zusammengefasst
export function setzeGeistModell(fn) { geistModell = typeof fn === 'function' ? fn : null; if (wahl) neuBauen(); }
function modellTeile(profilId) {
  if (!geistModell) return geistTeile();
  try {
    const o = geistModell(profilId), teile = []; if (!o) return geistTeile(); o.updateMatrixWorld(true);
    o.traverse(m => { if (m.isMesh && m.geometry?.attributes.position) teile.push(m.geometry.clone().applyMatrix4(m.matrixWorld)); });
    return teile.length ? teile : geistTeile();
  } catch (e) { console.warn('Ideallinie: Geist-Modell ' + e.message); return geistTeile(); }
}
function geistBauen(farbe, profilId, name) {
  const stoff = new ShaderMaterial({ name, vertexShader: GEIST_V, fragmentShader: GEIST_F, uniforms: { uFarbe: { value: new Vector3(...farbe) }, uDeck: { value: 1 }, uMitte: { value: new Vector3() } }, transparent: true, depthWrite: false, toneMapped: false });
  const obj = new Mesh(geistGeometrie(modellTeile(profilId)), stoff); obj.frustumCulled = false;
  obj.name = name; obj.renderOrder = 3; obj.visible = false; obj.userData.stoff = stoff; return obj;
}

// ---------------------------------------------------------------- Spiel

let spiel = null, strecken = [], wahl = null, lauf = null, teile = null, kartenId = null, bereitFuer = null, datenblatt = () => null;
const szene = new Scene(); szene.matrixWorldAutoUpdate = true;
export const messung = { aufrufe: 0, dreiecke: 0, ms: 0 };
const $ = s => document.querySelector(s);
const gezeigt = new Map(), setze = (e, was, wert) => { if (!e) return; const m = gezeigt.get(e) ?? gezeigt.set(e, {}).get(e); if (m[was] === wert) return; m[was] = wert; if (was === 'text') e.textContent = wert; else if (was === 'klasse') e.className = wert; else if (was === 'weg') e.hidden = wert; else e.style[was] = wert; };
const uhr = s => { const h = Math.floor(Math.max(0, s) * 100 + 1e-7); return Math.floor(h / 6000) + ':' + String(Math.floor(h / 100) % 60).padStart(2, '0') + ',' + String(h % 100).padStart(2, '0'); };
const komma = (x, n = 1) => x.toFixed(n).replace('.', ',');
const meter = m => m < 1000 ? Math.round(m) + ' m' : komma(m / 1000, 1) + ' km';
const profilId = () => spiel?.einstellungen.profile;
const anzeigeName = p => spiel?.modi[p]?.label ?? p;

// Einmal beim Start: s = { drohne, einstellungen, modi, parcours() → { tore, start }, rennzeit() → { t, ueben } | null, zustand() → Spielzustand, neuZeichnen(), menueNeu(), speichern() }.
// blatt(profilId) liefert nach dem Zusammenführen das Drohnenblatt aus src/drohnen.js (leistung), bis dahin gilt die Ersatztabelle
export function anbinden(s, blatt) {
  spiel = s; if (blatt) datenblatt = blatt;
  const w = $('#linie'); if (!w) return;
  w.onchange = () => { const e = spiel.einstellungen; (e.linien ??= {})[kartenId] = w.value; spiel.speichern(); waehlen(w.value); w.blur(); spiel.menueNeu?.(); };
}
// Drohnenblätter nachreichen (Hauptsitzung nach dem Zusammenführen): fn(profilId) → Blatt mit leistung { vmax, aquer, along }. Vorgaben werden neu gerechnet
export function setzeDatenblatt(fn) { datenblatt = typeof fn === 'function' ? fn : () => null; for (const st of strecken) st.profile = {}; if (wahl) neuBauen(); }
// Nach jedem Kartenwechsel. Lädt die Linien der Karte, füllt die Wahl im Menü und stellt die zuletzt gewählte wieder ein
export async function karteGeladen(platz) {
  kartenId = KENNUNG[platz] ?? null; const id = kartenId; teileWeg(); duellWeg(); wahl = lauf = null; strecken = [];
  const defs = id ? await linienVon(id) : []; if (id !== kartenId) return;
  for (const d of defs) { try { strecken.push(aufbereiten(platz === PARCOURS && d.tore ? toreAnwenden(d, spiel.parcours?.()) : d, id)); } catch (e) { console.warn('Ideallinie: ' + e.message); } }
  const w = $('#linie'), box = $('#linieWahl');
  if (w) w.replaceChildren(new Option(platz === PARCOURS ? 'Ohne Ideallinie' : 'Freiflug', ''), ...strecken.map(st => new Option('Ideallinie · ' + st.name, st.id)));
  if (box) box.hidden = !strecken.length;
  const gemerkt = spiel.einstellungen.linien?.[id] ?? ''; waehlen(strecken.some(st => st.id === gemerkt) ? gemerkt : '');
}
function waehlen(id) {
  teileWeg(); lauf = null; wahl = strecken.find(st => st.id === id) ?? null;
  const w = $('#linie'); if (w) w.value = wahl?.id ?? '';
  if (wahl) neuBauen(); spiel?.neuZeichnen?.();
}
function neuBauen() {
  teileWeg(); if (!wahl) return;
  const p = profilVon(wahl, profilId()), u = gemeinsam(), g = new Group();
  const band = bandBauen(wahl, p, u), ringe = ringeBauen(wahl, u), tempo = geistBauen([.35, .95, 1], profilId(), 'linie_geist_tempo'), best = geistBauen([1, .62, .12], profilId(), 'linie_geist_best');
  ringe.visible = !wahl.tore;                                   // Parcours: die Tore sind die Ringe
  g.visible = !duellAn;                                         // im Duell ruhen Band, Ringe und Geister der Übungslinie
  g.add(band, ringe, tempo, best); szene.add(g); teile = { g, band, ringe, tempo, best, u, profil: p, bestGeist: wahl.tore ? null : geistVon(wahl, profilId()) };
  bereitFuer = profilId(); stand0();
}
function teileWeg() {
  if (!teile) return; szene.remove(teile.g);
  teile.g.traverse(m => { if (m.isMesh) { m.geometry.dispose(); m.material.dispose(); } }); teile = null;
}
// Ruhebild im Menü: Band ab dem Start, Geister am Startring
function stand0() {
  if (!teile) return; const u = teile.u; u.uS.value = -6; u.uZeit.value = 0; u.uDeck.value = 1; teile.ringe.material.uniforms.uNaechster.value = 0;
  geistSetzen(teile.tempo, 0, teile.profil); teile.tempo.visible = !!wahl; teile.best.visible = false; teile.tempo.userData.stoff.uniforms.uMitte.value.copy(teile.tempo.position);
}

export const gewaehlt = () => wahl;
export const an = () => !!lauf && !lauf.nurAnzeige;
export const imZiel = () => !!lauf && lauf.zustand === 'ziel';
export const aktuellerLauf = () => lauf;

// Startpunkt für den Flug: die Linie startet ANLAUF Meter vor dem Startring mit Kurs entlang der Linie. Parcours behält seinen Start (Torrennen)
export function neuerLauf(start) {
  lauf = null; if (!wahl || duellAn) return start;
  if (bereitFuer !== profilId()) neuBauen();
  lauf = new Lauf(wahl, teile.profil, wahl.tore); zuletzt = null;
  if (!wahl.tore) teile.bestGeist = geistVon(wahl, profilId());
  return wahl.tore ? start : wahl.start;
}
// Menübild: Kamera hinter und über dem Start, Blick die Linie entlang. Gibt true zurück, wenn die Linie das Menü übernimmt (Text, Startpunktwahl)
export function menueAnsicht(kamera) {
  if (!wahl) return false; stand0();
  if (!wahl.tore) {
    const k = wahl.kurve, t = tangenteBei(k, 0, new Vector3()), h = Math.hypot(t.x, t.z) > .2 ? new Vector3(t.x, 0, t.z).normalize() : new Vector3(Math.sin(wahl.start[3] * Math.PI / 180), 0, -Math.cos(wahl.start[3] * Math.PI / 180));
    const c = wahl.ringe[0].c, ziel = punktBei(k, Math.min(k.laenge, 55), new Vector3());
    kamera.position.set(c.x - h.x * 15, c.y + 5, c.z - h.z * 15); kamera.lookAt(ziel.x, ziel.y - 2, ziel.z);
  }
  menueText(); return !wahl.tore;
}
// #region, #launch und #detail schreibt auch das Spiel: direkt setzen, nicht über den Zwischenspeicher von setze()
function menueText() {
  if (!wahl || wahl.tore) return;
  const p = profilVon(wahl, profilId()), b = bestzeit(wahl, profilId()), r = $('#region'), l = $('#launch'), d = $('#detail');
  if (r) { r.textContent = 'Ideallinie · ' + meter(wahl.kurve.laenge); r.hidden = false; } if (l) l.hidden = true;
  if (d) d.textContent = (wahl.beschreibung ? wahl.beschreibung + ' ' : '') + `Vorgabe ${uhr(p.zeit)} mit ${anzeigeName(profilId())}` + (b ? ` · Bestzeit ${uhr(b.zeit)}${b.medaille ? ' · ' + MEDAILLE[b.medaille] : ''}` : '');
}
// Flugmodus gewechselt: andere Vorgabe, laufender Lauf zählt nicht mehr. Ein schon gewerteter Lauf im Ziel bleibt, wie er war.
// In der Pause und nach einem Absturz gleich das Ergebnis neu schreiben, sonst stünden dort bis zum Weiterfliegen die alte Vorgabe und kein „zählt nicht“
export function profilGeaendert() {
  if (!wahl) return; const alt = lauf; neuBauen();
  if (alt && alt.zustand !== 'ziel') { lauf = new Lauf(wahl, teile.profil, wahl.tore); Object.assign(lauf, { zustand: alt.zustand, naechster: alt.naechster, start: alt.start, zeit: alt.zeit, i: alt.i, s: alt.s, abw: alt.abw, gesamt: alt.gesamt, treueZeit: alt.treueZeit, geist: alt.geist, gueltig: alt.gueltig, grund: alt.grund, verpasst: alt.verpasst }); if (alt.zustand !== 'bereit') lauf.verlassen('Flugmodus gewechselt', alt.s); }
  const z = spiel?.zustand?.();
  if (z === 'menu') menueText(); else if (z === 'pause' || z === 'crash') ergebnisZeigen();
}
// „3 s zurück“: vor den Startring zurück = neuer Lauf, sonst zählt der Lauf nicht mehr
export function zurueck() {
  if (!lauf || lauf.nurAnzeige) return; zuletzt = null;
  if (lauf.start === null || spiel.drohne.elapsed <= lauf.start) { lauf = new Lauf(wahl, teile.profil); lauf.fortschritt(spiel.drohne.p, 0); return; }
  lauf.zurueck(spiel.drohne.p);
}
export function menue() { lauf = null; zuletzt = null; stand0(); setze($('#linieHud'), 'weg', true); }

// Ein Physikschritt (360 je Sekunde). true = Zielring durchflogen
export function schritt(a, b, t0, t1) { return !!lauf && lauf.schritt(a, b, t0, t1, spiel.drohne.q); }

// Spielzustand: Anzeige nur im Flug und nur für echte Läufe (im Parcours zeigt das Torrennen die Zeit)
export function zustand(z) { setze($('#linieHud'), 'weg', !(z === 'fly' && lauf && !lauf.nurAnzeige)); if (z === 'fly') { setze($('#linieErgebnis'), 'weg', true); hudUhr = 0; } }

const _p = new Vector3(), _t = new Vector3(), _q = new Quaternion(), _m = new Matrix4(), _x = new Vector3(), _y = new Vector3(), _z = new Vector3();
// Tempo-Geist auf der Vorgabe zur Zeit tau, geneigt wie eine echte Drohne: oben = Schubrichtung aus Kurvenbeschleunigung, Längsbeschleunigung und Schwerkraft
function geistSetzen(obj, tau, p) {
  const k = wahl.kurve, s = bogenBei(k, p, tau), i = Math.min(k.n - 1, Math.round(s / k.ds)), a = Math.max(0, i - 4), b = Math.min(k.n - 1, i + 4), v = p.v[i];
  punktBei(k, s, _p); obj.position.copy(_p);
  const dt = Math.max(1e-3, (b - a) * k.ds), ax = (k.tan[3 * b] - k.tan[3 * a]) / dt * v * v, ay = (k.tan[3 * b + 1] - k.tan[3 * a + 1]) / dt * v * v, az = (k.tan[3 * b + 2] - k.tan[3 * a + 2]) / dt * v * v;
  const j = Math.min(k.n - 1, i + 1), al = j === i ? 0 : (p.v[j] ** 2 - p.v[i] ** 2) / (2 * k.ds);
  tangenteBei(k, i, _t); _y.set(ax + _t.x * al, ay + _t.y * al + G, az + _t.z * al).normalize();
  _z.copy(_t).addScaledVector(_y, -_t.dot(_y)); if (_z.lengthSq() < 1e-6) _z.set(0, 0, -1); _z.normalize().negate();   // +z = hinten
  _x.crossVectors(_y, _z).normalize(); _m.makeBasis(_x, _y, _z); obj.quaternion.setFromRotationMatrix(_m);
}
// Geist der Bestzeit: aufgezeichnete Lage, zwischen den Proben weich
function bestSetzen(obj, g, tau) {
  const n = g.length / 7, f = Math.max(0, Math.min(n - 1, tau * GEIST_HZ)), i = Math.min(n - 2, Math.floor(f)), u = f - i, A = 7 * i, B = A + 7;
  obj.position.set(g[A] + (g[B] - g[A]) * u, g[A + 1] + (g[B + 1] - g[A + 1]) * u, g[A + 2] + (g[B + 2] - g[A + 2]) * u);
  Quaternion.slerpFlat(_q, 0, g, A + 3, g, B + 3, u); obj.quaternion.set(_q.x, _q.y, _q.z, _q.w).normalize();
  return tau * GEIST_HZ <= n - 1 + 1e-6;
}

let hudUhr = 0, zuletzt = null;
// Einmal je Bild im Flug, vor dem Zeichnen
export function bild(dt) {
  if (duellTeile) duellBild(); if (duellAn) return;
  if (!lauf || !teile) return; const d = spiel.drohne, t = d.elapsed, simDt = zuletzt === null ? 0 : Math.max(0, Math.min(.2, t - zuletzt)); zuletzt = t;
  let ueben = false; if (lauf.nurAnzeige) { const r = spiel.rennzeit?.(); ueben = !!r?.ueben; lauf.start = r?.t === null || r?.t === undefined ? null : t - r.t; }
  lauf.fortschritt(d.p, simDt);
  const u = teile.u, tau = lauf.laufzeit(t); u.uS.value = lauf.s; u.uZeit.value = performance.now() / 1000 % 1000;
  teile.ringe.material.uniforms.uNaechster.value = lauf.st.ringe[lauf.naechster]?.s ?? -1;
  geistSetzen(teile.tempo, lauf.start === null ? 0 : tau, teile.profil); teile.tempo.visible = !ueben;              // Training im Parcours: eigene Zeitlupe, kein Tempo-Geist
  teile.best.visible = !!teile.bestGeist && lauf.start !== null && bestSetzen(teile.best, teile.bestGeist, tau);
  for (const g of [teile.tempo, teile.best]) g.userData.stoff.uniforms.uMitte.value.copy(g.position);
  if (lauf.nurAnzeige) return;
  hudUhr += dt; if (hudUhr < .05) return; hudUhr = 0; hudZeigen(t);
}
function hudZeigen(t) {
  const h = $('#linieHud'); if (!h) return; const st = lauf.st, l = lauf.laufzeit(t), g = lauf.geistAbstand(t), los = lauf.start !== null;
  setze($('#linieName'), 'text', st.name); setze($('#linieRest'), 'text', los ? Math.round(Math.min(1, lauf.s / st.kurve.laenge) * 100) + ' %' : 'Vorgabe ' + uhr(lauf.vorgabe));
  setze($('#linieZeit'), 'text', uhr(l));
  setze($('#linieGeist'), 'text', los ? (g > .005 ? '+' : g < -.005 ? '−' : '±') + komma(Math.abs(g), 2) + ' s' : 'Startring');
  setze($('#linieGeist'), 'klasse', !los ? '' : g > .05 ? 'hinter' : g < -.05 ? 'vor' : '');
  setze($('#linieAbw'), 'text', komma(Math.min(99.9, lauf.abw)) + ' m'); setze($('#linieAbw'), 'klasse', lauf.abw > st.radius * 1.5 ? 'weit' : lauf.abw > st.radius ? 'knapp' : '');
  setze($('#linieTreue'), 'text', Math.round(lauf.treue * 100) + ' %');
  setze($('#linieHud .lbalken i'), 'width', (Math.min(1, lauf.s / st.kurve.laenge) * 100).toFixed(1) + '%');
  setze(h, 'klasse', lauf.gueltig ? '' : 'ungueltig'); setze($('#linieWarnung'), 'weg', lauf.gueltig);
  if (!lauf.gueltig) setze($('#linieWarnung'), 'text', lauf.grund + ' · zählt nicht');
}

// Eigener Durchgang nach der Welt: Tiefe der Welt bleibt, nichts wird gelöscht. Zählt seine Zeichenaufrufe selbst (Budget: höchstens 6)
let ausgeschaltet = false;                             // nur für die Messung der Bildrate in test/linie.cjs
export function zeichnen(r, kamera) {
  if ((!teile && !duellTeile) || ausgeschaltet) return; const a = performance.now();
  const ac = r.autoClear, ar = r.info.autoReset, c0 = r.info.render.calls, d0 = r.info.render.triangles;
  r.autoClear = false; r.info.autoReset = false; r.render(szene, kamera); r.autoClear = ac; r.info.autoReset = ar;
  messung.aufrufe = r.info.render.calls - c0; messung.dreiecke = r.info.render.triangles - d0; messung.ms += (performance.now() - a - messung.ms) * .05;
}

// Halt (Pause, Absturz, Ziel), bevor das Flugbuch seine Zeile schreibt: Feld „linie“ und Ergebnis im Pausenbild.
// Zählt der Lauf nicht, steht im Flugbuch gueltig: false und der Grund dabei (zeit ist dann nur die geflogene Zeit)
export function halt(grund, absturz) {
  if (!lauf || lauf.nurAnzeige) { setze($('#linieErgebnis'), 'weg', true); return; }
  const st = lauf.st, p = profilId(), ziel = lauf.zustand === 'ziel';
  if (ziel) lauf.zeit = +lauf.zeit.toFixed(3);                  // amtliche Zeit auf die Millisekunde: Anzeige, Bestzeit und Flugbuch zeigen dieselbe Zahl
  const info = { id: st.karte + '/' + st.id, zeit: ziel ? lauf.zeit : null, vorgabe: +lauf.vorgabe.toFixed(2), treue: +lauf.treue.toFixed(3), medaille: null };
  if (!lauf.gueltig) Object.assign(info, { gueltig: false, grund: lauf.grund });
  let wertung = null;
  if (ziel && lauf.gueltig) { wertung = merken(st, p, lauf); info.medaille = wertung.medaille; teile.bestGeist = geistVon(st, p); }
  Buch.linie(info);
  ergebnisZeigen(wertung);
}
// Ergebnis im Pausenbild. Auch nach einem Wechsel des Flugmodus in der Pause (neue Vorgabe, Lauf zählt nicht mehr)
function ergebnisZeigen(m = null) {
  const box = $('#linieErgebnis'); if (!box || !lauf || lauf.nurAnzeige) return;
  const st = lauf.st, t = spiel.drohne.elapsed, p = profilId(), ziel = lauf.zustand === 'ziel';
  let titel, text, klein = '', medaille = '';
  if (ziel && lauf.gueltig) {
    m ??= { vor: null, neu: false, medaille: medailleVon(lauf.zeit, lauf.vorgabe, lauf.treue) }; medaille = m.medaille ?? 'keine';
    const q = lauf.zeit / lauf.vorgabe, diff = lauf.zeit - lauf.vorgabe;
    titel = uhr(lauf.zeit); text = `Vorgabe ${uhr(lauf.vorgabe)} · ${diff >= 0 ? '+' : '−'}${komma(Math.abs(diff), 2)} s (${Math.round(q * 100)} %) · Treue ${Math.round(lauf.treue * 100)} %`;
    klein = (m.medaille ? MEDAILLE[m.medaille] : lauf.treue < TREUE_MIN ? 'Keine Medaille und keine Bestzeit · Treue unter 60 %' : 'Keine Medaille · Bronze bis ' + uhr(lauf.vorgabe * 1.4))
      + (m.neu ? m.vor ? ` · Neue Bestzeit, ${komma(m.vor.zeit - lauf.zeit, 2)} s schneller` : ' · Erste Bestzeit' : m.vor ? ` · Bestzeit ${uhr(m.vor.zeit)}` : '');
  } else if (ziel) { titel = uhr(lauf.zeit); text = `Ohne Wertung · ${lauf.grund} bei ${meter(lauf.verpasst ?? 0)}`; klein = `Vorgabe ${uhr(lauf.vorgabe)}`; }
  else { const b = bestzeit(st, p); titel = st.name; text = lauf.start === null ? 'Noch nicht durch den Startring' : `${meter(lauf.s)} von ${meter(st.kurve.laenge)} · ${uhr(lauf.laufzeit(t))} · Geist ${lauf.geistAbstand(t) >= 0 ? '+' : '−'}${komma(Math.abs(lauf.geistAbstand(t)), 1)} s`; klein = (lauf.gueltig ? '' : lauf.grund + ' · zählt nicht · ') + `Vorgabe ${uhr(lauf.vorgabe)}` + (b ? ` · Bestzeit ${uhr(b.zeit)}` : ''); }
  setze(box, 'weg', false); setze(box, 'klasse', ziel ? 'ziel' : '');
  setze(box.querySelector('.medaille'), 'klasse', 'medaille ' + medaille); setze(box.querySelector('.medaille'), 'weg', !medaille); setze(box.querySelector('.medaille'), 'text', medaille && medaille !== 'keine' ? MEDAILLE[medaille][0] : '–');
  setze(box.querySelector('strong'), 'text', titel); setze(box.querySelector('span'), 'text', text); setze(box.querySelector('small'), 'text', klein);
}
// Überschrift im Pausenbild: „Berlin / Spree-Linie“
export const titel = grund => wahl && !wahl.tore && lauf ? wahl.name + (grund && grund !== 'Freiflug' ? ' · ' + grund : '') : grund;

// ---------------------------------------------------------------- Prüfen: Abstand zur Welt, Autopilot

// Punkt in einem Umriss oder näher als r an seinem Rand (wie die Physik der Welt, src/game.js Bo)
function nahe(x, z, pts, r) {
  let drin = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [o, l] = pts[i], [c, u] = pts[j], f = c - o, d = u - l;
    if (l > z !== u > z && x < (z - l) * f / d + o) drin = !drin;
    const m = Math.min(1, Math.max(0, ((x - o) * f + (z - l) * d) / (f * f + d * d || 1)));
    if ((x - o - f * m) ** 2 + (z - l - d * m) ** 2 <= r * r) return true;
  }
  return drin;
}
// Frei im Abstand r? welt.hit sieht nur die eigene 12-m-Zelle; die Nachbarzellen fragt diese Prüfung selbst ab. Dazu Gelände, Kartenrand und Decke
export function frei(welt, x, y, z, r) {
  if (welt.hit(x, y, z, r)) return false;
  if (welt.grid) for (let i = Math.floor((x - r) / 12); i <= Math.floor((x + r) / 12); i++) for (let j = Math.floor((z - r) / 12); j <= Math.floor((z + r) / 12); j++)
    for (const o of welt.grid.get(i * 1e4 + j) ?? []) if (o.low < y + r && y - r < o.high && nahe(x, z, o.points, r)) return false;
  if (y - welt.height(x, z) < r) return false;
  return welt.clearance({ x, y, z }) >= r;
}
export function abstand(welt, x, y, z, bis = 8) {
  if (!frei(welt, x, y, z, .02)) return 0; if (frei(welt, x, y, z, bis)) return bis;
  let a = .02, b = bis; for (let k = 0; k < 9; k++) { const m = (a + b) / 2; if (frei(welt, x, y, z, m)) a = m; else b = m; } return a;
}
// Linie gegen die Welt prüfen: überall ≥ 3 m frei, in eng-Abschnitten ≥ 1,5 m. Gibt die engsten Stellen und die Vorgabezeit je Profil zurück
export function pruefen(st, welt, profile = Object.keys(ERSATZ)) {
  const k = st.kurve, schlecht = [], engIn = s => st.eng.some(([a, b]) => s >= a && s <= b); let min = Infinity, wo = null, engMin = Infinity;
  for (let i = 0; i < k.n; i++) {
    const s = i * k.ds, x = k.pos[3 * i], y = k.pos[3 * i + 1], z = k.pos[3 * i + 2], eng = engIn(s), soll = eng ? 1.5 : 3;
    if (i % 4 === 0 || !frei(welt, x, y, z, soll)) {
      const a = abstand(welt, x, y, z, 6);
      if (eng) engMin = Math.min(engMin, a); else if (a < min) { min = a; wo = [Math.round(s), +x.toFixed(1), +y.toFixed(1), +z.toFixed(1)]; }
      if (a < soll) { const l = schlecht.at(-1); if (l && s - l.bis <= 2) { l.bis = s; if (a < l.abstand) Object.assign(l, { abstand: +a.toFixed(2), x: +x.toFixed(1), y: +y.toFixed(1), z: +z.toFixed(1), was: welt.hit(x, y, z, a + .3) || (y - welt.height(x, z) < soll ? 'Boden' : welt.clearance({ x, y, z }) < soll ? 'Rand' : 'Nachbarzelle') }); } else schlecht.push({ von: s, bis: s, abstand: +a.toFixed(2), x: +x.toFixed(1), y: +y.toFixed(1), z: +z.toFixed(1), soll, was: welt.hit(x, y, z, a + .3) || (y - welt.height(x, z) < soll ? 'Boden' : welt.clearance({ x, y, z }) < soll ? 'Rand' : 'Nachbarzelle') }); }
    }
  }
  const start = st.start, startFrei = frei(welt, start[0], start[1], start[2], .5);
  return { id: st.id, name: st.name, laenge: +k.laenge.toFixed(1), ringe: st.ringe.length, ok: !schlecht.length && startFrei, startFrei, minAbstand: min === Infinity ? null : +min.toFixed(2), wo, engMin: engMin === Infinity ? null : +engMin.toFixed(2), schlecht: schlecht.map(e => ({ ...e, von: Math.round(e.von), bis: Math.round(e.bis) })),
    vorgabe: Object.fromEntries(profile.map(p => { const l = leistungVon(p, datenblatt(p)); return [p, +tempoProfil(k, l, anlaufTempo(l, st.anlauf)).zeit.toFixed(2)]; })) };
}
// c5 aus src/game.js umkehren: Knüppelweg zu gewünschtem Anteil
const c5 = x => x * (.74 + .26 * x * x), c5inv = y => { y = Math.max(-1, Math.min(1, y)); let x = y; for (let k = 0; k < 8; k++) x -= (c5(x) - y) / (.74 + .78 * x * x); return Math.max(-1, Math.min(1, x)); };
// Regler für Autopilot und Tests: Knüppel [Gieren, Gas, Rollen, Nicken] aus Lage der Drohne und Linie, nur Modi mit Lageregelung.
// Gewünschte Geschwindigkeit = Vorgabe-Tempo entlang der Linie etwas voraus (Ausgleich der Trägheit der Lageregelung) plus Zug zur Linie (1,6/s).
// versatz: { ab, bis, m, hoch } fliegt dort absichtlich m Meter seitlich (hoch: über) neben der Linie (Prüfung „Linie verlassen“).
// blick (freiwillig, Übungsgegner zielt): d → Sollkurs (rad, Zählung wie d.heading: Math.atan2(x, −z)) oder null. Mit Zahl dreht die Nase dorthin, mit null wie bisher
// in Flugrichtung. Die Bahn folgt in beiden Fällen der Linie (vorwärts und quer rechnet der Regler über den Kurs der Drohne).
// Solange blick einen Kurs liefert, gilt BLICK (Bahn vor Blick), pruefen() garantiert nur 3 m Freiraum (eng 1,5 m):
// tempo: Wunschtempo × 0,85. Mit vollem Tempo trieb ihn das schnelle Gieren (Nase bis 180° gegen die Flugrichtung) in Kurven und im Nahkampf bis 5,4 m von der Linie.
// bedarf = |Wunsch − v| · response / accel: Verlangt der Regler mehr Beschleunigung, als die Drohne hat (über bedarfAb), dreht die Nase langsamer, ab bedarfVoll nur
//   noch mit gierMin °/s. Schnelles Gieren beim Anfahren nach einer Wende und in Kurven hob sonst die Lageregelung aus (Tormitten, Pilot umkreist ihn: bis 2,48 m
//   in einem eng-Abschnitt). Beim Einschwenken auf geradem Stück greift das nicht (stufen_zielen unverändert).
// abwAb/abwVoll: Ab 1 m neben der Linie giert er weniger und fliegt langsamer, ab 2 m giert er nicht mehr und fliegt mit (1 − langsamer) × tempo. Auf steilem Gefälle
//   fehlte sonst die Sinkrate für den Rückweg (Cinque Torri, Pilot kreuzt: bis 3,39 m über der Linie).
// Gemessen (Gegenprüfung 26.12.): Schwer und Profi gegen Piloten, die ihn kreuzen (±15 m alle 3 s), umkreisen (10 m, 2 rad/s) oder 10 m bzw. 40 m hinter ihm fliegen,
// höchstens 25 m/s; 12 Linien × 5 Drohnen, je 60 s, Röhre mit genau dem Freiraum aus pruefen() (Tormitten mit Torrahmen): vorher bis 3,39 m, eng 2,48 m, 1 Absturz
// in 480 Flügen; so höchstens 1,92 m, eng 1,17 m, keiner (Pilot ohne Tempogrenze: 2,13 m). Prüfung: stufen_zielen_linien in test/duell_regeln.cjs
const BLICK = { tempo: .85, bedarfAb: 1, bedarfVoll: 2, gierMin: 60, abwAb: 1, abwVoll: 2, langsamer: .4 };
const anteil = (x, a, b) => Math.max(0, Math.min(1, (x - a) / (b - a)));
export function regler(st, prof, modus, versatz = null, blick = null) {
  if (!modus?.speed) throw Error('Regler nur für Modi mit Lageregelung');
  const spur = new Lauf(st, prof, true), k = st.kurve, W = new Vector3(), hilf = new Vector3(), P = new Vector3(), T = new Vector3(), achsen = [0, 0, 0, 0];
  // spur hängt am Regler, damit der Lotse nach einer Umkehr mitten auf der Linie die Suche am richtigen Ort beginnen lassen kann (sonst am Anfang der Linie)
  return Object.assign(d => {
    spur.fortschritt(d.p, 0);
    const i = spur.i, lag = 1 / (modus.response ?? 2.4) + .05, vor = Math.min(k.n - 1, i + Math.round(Math.max(1, d.speed * lag) / k.ds)), v = prof.v[vor];
    punktBei(k, spur.s, P);
    if (versatz && spur.s >= versatz.ab && spur.s <= versatz.bis) { if (versatz.hoch) P.y += versatz.m; else { tangenteBei(k, i, T); const l = Math.hypot(T.x, T.z) || 1; P.x += -T.z / l * versatz.m; P.z += T.x / l * versatz.m; } }
    // Nase zum Sollkurs aus blick, sonst in Flugrichtung. Mit Sollkurs langsamer (BLICK), es wird zuerst gegiert, vorwärts und quer gelten dann für den Kurs
    // am Ende dieses Reglertakts (1/60 s): Sonst dreht der Wunsch beim schnellen Drehen mit, und die Drohne driftet von der Linie (gemessen: Gerade mit 26 m/s, Nase
    // zum Piloten 50 m seitlich, bis 1,22 m neben der Linie, so 0,74 m). Ohne Sollkurs bleibt das Wunschtempo v (bitgleich wie vorher)
    const soll = blick ? blick(d) : null, ziel = Number.isFinite(soll), bahn = ziel ? anteil(spur.abw, BLICK.abwAb, BLICK.abwVoll) : 0;
    const vw = ziel ? v * BLICK.tempo * (1 - BLICK.langsamer * bahn) : v; let h = d.heading;
    W.set(k.tan[3 * vor] * vw, k.tan[3 * vor + 1] * vw, k.tan[3 * vor + 2] * vw).addScaledVector(hilf.subVectors(P, d.p), 1.6);
    if (ziel) {
      let w = soll - h; w = Math.atan2(Math.sin(w), Math.cos(w));
      const voll = modus.yaw * Math.PI / 180, bedarf = Math.hypot(W.x - d.v.x, W.z - d.v.z) * (modus.response ?? 2.4) / modus.accel;
      const grenze = Math.min(voll, Math.max(BLICK.gierMin * Math.PI / 180, voll * (1 - anteil(bedarf, BLICK.bedarfAb, BLICK.bedarfVoll))));
      achsen[0] = c5inv(Math.max(-grenze, Math.min(grenze, w * 3)) * (1 - bahn) / voll); h += c5(achsen[0]) * modus.yaw * Math.PI / 180 / 60;
    }
    const vorw = W.x * Math.sin(h) - W.z * Math.cos(h), quer = W.x * Math.cos(h) + W.z * Math.sin(h), n = Math.max(1, Math.hypot(vorw, quer) / modus.speed);
    achsen[3] = c5inv(vorw / modus.speed / n); achsen[2] = c5inv(quer / modus.speed / n);
    achsen[1] = W.y >= 0 ? c5inv(W.y / modus.up) : c5inv(W.y / modus.down); if (achsen[1] === 0) achsen[1] = 1e-6;
    if (!ziel) { if (Math.hypot(W.x, W.z) > 1) { let w = Math.atan2(W.x, -W.z) - h; w = Math.atan2(Math.sin(w), Math.cos(w)); achsen[0] = c5inv(w * 3 / (modus.yaw * Math.PI / 180)); } else achsen[0] = 0; }
    return achsen;
  }, { spur });
}
// Autopilot mit der echten Physik (Drohne aus src/game.js, 360 Schritte je Sekunde, Aufprall wie im Spiel), Regler 60-mal je Sekunde. Vorgabe-Profil fpvS
export function autopilot(st, { Drohne, einstellungen, modi, welt, profil = 'fpvS', versatz = null, wind = 0 }) {
  const cfg = { ...einstellungen, profile: profil, wind }, d = new Drohne(cfg), l0 = leistungVon(profil, datenblatt(profil)), prof = tempoProfil(st.kurve, l0, anlaufTempo(l0, st.anlauf)), l = new Lauf(st, prof), dt = 1 / 360;
  const steuern = regler(st, prof, modi[profil], versatz), vorher = new Vector3(), hilf = new Vector3(), ebenen = { start: null, ziel: null };
  d.reset(st.start); let achsen = [0, 0, 0, 0];
  // Unabhängige Uhr: zählt nur ein Durchstoßen innerhalb des Ringradius (vorher die unendliche Ebene: Hüttenrunde und Vom Nuvolau kreuzten sie lange vor dem Ziel)
  const ebene = (r, a, b, t0) => { const da = hilf.subVectors(a, r.c).dot(r.n), db = _b.subVectors(b, r.c).dot(r.n); if (!(da < 0 && db >= 0)) return null; const f = da / (da - db); return hilf.lerpVectors(a, b, f).distanceTo(r.c) <= st.radius ? t0 + dt * f : null; };
  let grund = null, minAbst = Infinity, schritte = 0; const maxSchritte = Math.ceil((prof.zeit * 3 + 20) * 360);
  for (; schritte < maxSchritte; schritte++) {
    if (schritte % 6 === 0) { l.fortschritt(d.p, schritte ? 6 * dt : 0); achsen = steuern(d); }
    vorher.copy(d.p); d.step(achsen);
    const crash = welt.check(d); if (crash) { grund = crash; break; }
    if (schritte % 36 === 0) minAbst = Math.min(minAbst, abstand(welt, d.p.x, d.p.y, d.p.z, 3));
    ebenen.start ??= ebene(st.ringe[0], vorher, d.p, d.elapsed - dt); if (ebenen.start !== null && ebenen.ziel === null) ebenen.ziel = ebene(st.ringe.at(-1), vorher, d.p, d.elapsed - dt);
    if (l.schritt(vorher, d.p, d.elapsed - dt, d.elapsed, d.q)) break;
  }
  return { id: st.id, profil, fertig: l.zustand === 'ziel', gueltig: l.gueltig, grund: grund ?? (l.gueltig ? '' : l.grund), zeit: l.zeit === null ? null : +l.zeit.toFixed(3), vorgabe: +prof.zeit.toFixed(3),
    verhaeltnis: l.zeit === null ? null : +(l.zeit / prof.zeit).toFixed(3), treue: +l.treue.toFixed(3), medaille: l.zeit === null ? null : medailleVon(l.zeit, prof.zeit, l.treue), uhr: ebenen.start !== null && ebenen.ziel !== null ? +(ebenen.ziel - ebenen.start).toFixed(3) : null,
    minAbstand: +minAbst.toFixed(2), sekunden: +(schritte / 360).toFixed(1), verpasst: l.verpasst };
}

// ---------------------------------------------------------------- Duell (docs/2026-12-24-duell-design.md): Strecke, Band und Ringe, Lotse des Übungsgegners

// Im Duell ruhen eigener Lauf, Anzeige, Ergebnis, Bestzeiten und Geister der Übungslinie. Die Duellstrecke zeichnet nur Band und Ringe (2 Zeichenaufrufe)
let duellAn = false, duellTeile = null;
const duellIntern = new WeakMap(), duellVon = new WeakMap();      // Duellstrecke ↔ aufbereitete Linie (Kurve, Vorgabe) für duellZeigen und lotse
const innen = x => duellIntern.get(x) ?? (x?.kurve ? x : null);
// Linien des geladenen Gebiets für die Lobby
export const duellStrecken = () => strecken.map(st => ({ id: st.id, name: st.name }));
// Eine Linie als Duellstrecke, nur Zahlen: Ringe wie beim Lauf (Ring 0 = Start, letzter = Ziel), Start ANLAUF Meter vor dem Startring aus dem Stand.
// Im Parcours sind es dieselben Tormitten mit Ringen alle rund 25 m: Beide Geräte prüfen dieselben Ringe, die Torwertung bleibt dem Übungsrennen.
// Dieselbe Linie gibt immer dasselbe Objekt (Vergleich mit ===)
export function duellStrecke(id) { const st = strecken.find(s => s.id === id); return st ? duellAus(st) : null; }
function duellAus(st) {
  if (duellVon.has(st)) return duellVon.get(st);
  const k = st.kurve, hilf = new Vector3();
  const d = { id: st.id, name: st.name, karte: st.karte, radius: st.radius, start: [...st.start], laenge: k.laenge,
    ringe: st.ringe.map(r => ({ s: r.s, c: [r.c.x, r.c.y, r.c.z], n: [r.n.x, r.n.y, r.n.z] })),
    // Ort und Richtung der Linie beim Bogen s (Meter ab dem Startring)
    punktBei(s) { const i = Math.max(0, Math.min(k.n - 1, Math.round(s / k.ds))); punktBei(k, s, hilf); return { p: [hilf.x, hilf.y, hilf.z], t: [k.tan[3 * i], k.tan[3 * i + 1], k.tan[3 * i + 2]] }; },
    // Vorgabezeit in Sekunden für ein Drohnenprofil
    vorgabe: profil => profilVon(st, profil).zeit };
  duellIntern.set(d, st); duellVon.set(st, d); return d;
}
// Band und Ringe der Duellstrecke im eigenen Durchgang der Linie, der nächste Ring hervorgehoben; null nimmt sie weg. Ohne Geister und ohne #linieHud
export function duellZeigen(strecke, naechster = 0) {
  const st = strecke ? innen(strecke) : null;
  if (!st) { if (duellTeile) { duellWeg(); spiel?.neuZeichnen?.(); } return; }
  const p = profilId();
  if (!duellTeile || duellTeile.st !== st || duellTeile.profilId !== p) {
    duellWeg(); const prof = profilVon(st, p), u = gemeinsam(), g = new Group(), band = bandBauen(st, prof, u), ringe = ringeBauen(st, u);
    g.name = 'duell_linie'; g.add(band, ringe); szene.add(g);
    duellTeile = { st, g, band, ringe, u, profilId: p, spur: new Lauf(st, prof, true), naechster: -1 };
  }
  if (duellTeile.naechster !== naechster) { duellTeile.naechster = naechster; duellTeile.ringe.material.uniforms.uNaechster.value = st.ringe[naechster]?.s ?? -1; spiel?.neuZeichnen?.(); }
}
function duellWeg() {
  if (!duellTeile) return; szene.remove(duellTeile.g);
  duellTeile.g.traverse(m => { if (m.isMesh) { m.geometry.dispose(); m.material.dispose(); } }); duellTeile = null;
}
// Je Bild: Band ab der eigenen Lage. Der nächste Ring bleibt sichtbar, auch wenn man an ihm vorbeigeflogen ist und zurück muss
function duellBild() {
  const t = duellTeile, st = t.st, d = spiel?.drohne; if (!d) return;
  t.spur.fortschritt(d.p, 0);
  t.u.uS.value = Math.min(t.spur.s, (st.ringe[t.naechster]?.s ?? st.kurve.laenge) - 1); t.u.uZeit.value = performance.now() / 1000 % 1000;
}
// an: eigener Lauf, Anzeige, Ergebnis, Bestzeiten und Geister der Linie ruhen (ohne Lauf wird nichts gewertet, gemerkt oder ins Flugbuch geschrieben).
// aus: Duellstrecke weg, Übungslinie wie vorher (der nächste Start legt einen neuen Lauf an)
export function duellModus(an) {
  if (!!an === duellAn) return; duellAn = !!an; lauf = null; zuletzt = null;
  if (teile) teile.g.visible = !duellAn;
  setze($('#linieHud'), 'weg', true); setze($('#linieErgebnis'), 'weg', true);
  if (!duellAn) { duellWeg(); stand0(); }
  spiel?.neuZeichnen?.();
}
// Pendeln (Übungsgegner im Gefecht): Die Kopie des Profils im Lotsen bremst zum Ende der Linie auf endeMs ab (Verzögerung bremsen · along, Rechnung rückwärts wie in
// tempoProfil), gewendet wird wendeM vor dem Ende. Gemessen (leere Welt, alle 12 Linien, Mini 3 Cine bis DJI FPV Sport, je 120 s): Vorher wendete er erst 2 m vor dem
// Ende mit bis zu 27 m/s und schoss bis zu 39 m darüber hinaus (Teufelsberg: Baumkrone 8 m hinter dem Start); so wendet er mit höchstens 4,1 m/s, höchstens 0,2 m
// über dem Ende und an der Wende höchstens 0,9 m neben der Linie (Nachmessung 26.12.: beim Bremsen in den letzten 60 m davor auf der steilen Nuvolau-Linie bis 2,6 m,
// 3 s nach der Wende an einem echten Ende bis 2,3 m, Cinque Torri mit DJI FPV Normal; so schon vorher, auch Mittel). tempoProfil und damit die Vorgabe im
// Übungsspiel bleiben unverändert. anlaufGefaelle: Anlauf nach umkehren() auf Gefälle sanfter (siehe einrichten im Lotsen)
const PENDELN = { endeMs: 2, bremsen: .6, wendeM: 1.5, anlaufGefaelle: 1.5 };
const auslaufen = (v, ds, a) => { const n = v.length; v[n - 1] = Math.min(v[n - 1], PENDELN.endeMs); for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * a * ds)); return v; };
// Dieselbe Linie in Gegenrichtung (Übungsgegner im Gefecht: hin und zurück). Centripetal-Catmull-Rom ist umkehrbar, die Kurve bleibt dieselbe
const rueckwege = new WeakMap();
const rueckweg = st => rueckwege.get(st) ?? rueckwege.set(st, aufbereiten({ id: st.id + '-zurueck', name: st.name, punkte: [...st.def.punkte].reverse(), radius: st.radius }, st.karte)).get(st);
// Lotse des Übungsgegners: derselbe Regler wie autopilot() (60-mal je Sekunde, Physik 360-mal, Aufprall über welt.check), aber schrittweise neben dem Spiel
// und mit tempo × Vorgabe-Tempo. strecke = Duellstrecke oder aufbereitete Linie, welt = Kollisionswelt oder () => Welt (Kartenwechsel).
// schritt(sek, jeSchritt) rechnet sek Sekunden; jeSchritt(a, b) bekommt jeden Physikschritt (Ringe des Rennens). Nach dem Zielring schwebt die Drohne auf der Stelle.
// absturz = Grund aus welt.check: Die Drohne steht dann, bis neu(punkt) sie wieder einsetzt. wenden() fliegt von der jetzigen Lage aus die Linie in Gegenrichtung.
// pendeln (Gefecht): bremst zu jedem Ende der Linie ab und wendet dort selbst (PENDELN), wendungen zählt mit; ohne pendeln wie der Autopilot (Rennen: einmal ins Ziel).
// blick (Übungsgegner ab „Schwer“ im Gefecht): d → Sollkurs oder null, siehe regler. umkehren() wendet mitten auf der Linie (nur mit pendeln, siehe unten);
// bremst = ein künstliches Ende steht an, umkehrungen zählt diese Wenden (sie zählen auch in wendungen). Ohne blick und ohne umkehren bitgleich wie vorher
export function lotse(strecke, { Drohne, einstellungen, modi, welt, profil = 'fpvS', tempo = 1, versatz = null, wind = 0, pendeln = false }) {
  const hin = innen(strecke); if (!hin) throw Error('Lotse ohne Strecke');
  const cfg = { ...einstellungen, profile: profil, wind }, d = new Drohne(cfg), dt = 1 / 360, l0 = leistungVon(profil, datenblatt(profil)), vorher = new Vector3(), schweben = [0, 0, 0, 0];
  let st = hin, prof, l, steuern, achsen = [0, 0, 0, 0], n = 0, rest = 0, stopp = null;     // stopp = Bogen des künstlichen Endes (umkehren) oder null
  const o = { drohne: d, fertig: false, absturz: '', zeit: null, vorgabe: 0, soll: 0, vorwaerts: true, profil, tempo, pendeln: !!pendeln, wendungen: 0, umkehrungen: 0, bremst: false, blick: null };
  // Vorgabe der Linie mit tempo gestreckt: Der Regler liest daraus das Wunschtempo. Beim Pendeln bremst die Kopie zum Ende ab. Ein anstehendes künstliches Ende
  // fällt weg (neu, wenden, jede Wende). sAlt (Umkehr mitten auf der Linie): Bogen auf der alten Linie, die Suche auf der neuen beginnt am selben Ort, und die Kopie
  // läuft dort an: am Umkehrpunkt höchstens endeMs (das Tempo, auf das er zum künstlichen Ende bremst; bei allen Drohnen weniger als anlaufTempo), danach
  // beschleunigen mit along, auf Gefälle mit along × (1 − anlaufGefaelle × Gefälle), mindestens 10 % (Gefälle = Sinus des Neigungswinkels bergab).
  // Ohne Anlauf verlangte sie direkt nach der Wende (≤ 4 m/s) volles Linientempo (bis 27 m/s), und er trieb beim Wiederanfahren bis 5,2 m von der Linie.
  // Mit vollem along blieb er nach einer Wende vor rund 30° Gefälle bis 2,3 m über der Linie (Gegenprüfung 26.12.: Cinque Torri, Umkehr alle 1 m zwischen 30 und
  // 130 m, Tempo 0,92/0,97/1, DJI FPV Sport: bis 2,91 m, 49 von 640 Fällen über 2,5 m; die frühere Angabe 1,40 m kam aus einem 25-m-Raster). Gemessen 3 s nach
  // der Wende, so: Cinque Torri im 1-m-Raster (30 bis 400 m, FPV Normal und Sport) höchstens 0,99 m, alle 12 Linien × 5 Drohnen im 5-m-Raster höchstens 1,28 m
  const einrichten = (vorwaerts, sAlt = null) => {
    st = vorwaerts ? hin : rueckweg(hin); o.vorwaerts = vorwaerts; stopp = null; o.bremst = false; const voll = tempoProfil(st.kurve, l0, anlaufTempo(l0, st.anlauf));
    const v = pendeln ? auslaufen(voll.v.map(x => x * tempo), st.kurve.ds, PENDELN.bremsen * l0.along) : tempo === 1 ? voll.v : voll.v.map(x => x * tempo);
    prof = v === voll.v ? voll : { ...voll, v }; steuern = regler(st, prof, modi[profil], versatz, drohne => o.blick ? o.blick(drohne) : null);
    o.vorgabe = voll.zeit; o.soll = voll.zeit / tempo; o.fertig = false; o.zeit = null; n = 0; l = new Lauf(st, prof);
    if (sAlt !== null) {
      const k = st.kurve, i0 = l.i = steuern.spur.i = Math.max(0, Math.min(k.n - 1, Math.round((k.laenge - sAlt) / k.ds)));
      v[i0] = Math.min(v[i0], PENDELN.endeMs);                                                                // v = Kopie des Profils (umkehren gibt es nur mit pendeln)
      for (let i = i0 + 1; i < k.n; i++) { const a = l0.along * Math.max(.1, 1 - PENDELN.anlaufGefaelle * Math.max(0, -k.tan[3 * i + 1])); v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * a * k.ds)); }
    }
    // Mitten auf der Linie (Wiedereinstieg, Rückweg): Der Lauf läuft schon, der nächste Ring liegt voraus
    l.fortschritt(d.p, 0);
    if (l.s > st.ringe[0].s + .5) { const j = st.ringe.findIndex(r => r.s > l.s + 1); Object.assign(l, { zustand: 'laeuft', start: d.elapsed, naechster: j < 0 ? st.ringe.length - 1 : Math.max(1, j) }); }
  };
  o.neu = (punkt = hin.start, vorwaerts = true) => { d.reset(punkt); o.absturz = ''; rest = 0; achsen = [0, 0, 0, 0]; einrichten(vorwaerts); return o; };
  o.wenden = () => { einrichten(!o.vorwaerts); return o; };
  // Umkehr mitten auf der Linie (nur mit pendeln; der Übungsgegner jagt den Piloten): ein künstliches Ende in der jetzigen Richtung, so weit voraus, wie er zum
  // Abbremsen braucht (v² / (2 · bremsen · along)), dazu wendeM und 1 m. Bis dorthin bremst das Profil auf endeMs ab (Rechnung rückwärts wie auslaufen, ab dem Index
  // des künstlichen Endes; dahinter höchstens endeMs), dort wendet schritt() wie an einem echten Ende und läuft am Umkehrpunkt neu an (einrichten mit sAlt).
  // false: bremst schon, oder das echte Ende kommt vorher
  o.umkehren = () => {
    if (!pendeln || stopp !== null) return false;
    const k = st.kurve, a = PENDELN.bremsen * l0.along, s = l.s + d.speed ** 2 / (2 * a) + PENDELN.wendeM + 1;
    if (s > k.laenge - PENDELN.wendeM) return false;
    const v = prof.v, j = Math.min(k.n - 1, Math.round(s / k.ds));
    for (let i = j; i < k.n; i++) v[i] = Math.min(v[i], PENDELN.endeMs);
    for (let i = j - 1; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * a * k.ds));
    stopp = s; o.bremst = true; return true;
  };
  // Meter bis zum Ende der Linie in der jetzigen Richtung (wer den Zielring weit verfehlt, wird nie fertig)
  Object.defineProperty(o, 'rest', { get: () => st.kurve.laenge - l.s });
  o.schritt = (sek, jeSchritt) => {
    if (o.absturz) return o; const w = typeof welt === 'function' ? welt() : welt; rest = Math.min(rest + Math.max(0, sek), .25);
    while (rest >= dt) {
      rest -= dt;
      if (n % 6 === 0) {
        l.fortschritt(d.p, n ? 6 * dt : 0);
        if (pendeln && (o.fertig || st.kurve.laenge - l.s < PENDELN.wendeM)) { einrichten(!o.vorwaerts); o.wendungen++; }
        else if (stopp !== null && stopp - l.s < PENDELN.wendeM) { einrichten(!o.vorwaerts, l.s); o.wendungen++; o.umkehrungen++; }
        achsen = o.fertig ? schweben : steuern(d);
      }
      vorher.copy(d.p); d.step(achsen); n++;
      const crash = w?.check(d); if (crash) { o.absturz = crash; rest = 0; break; }
      jeSchritt?.(vorher, d.p);
      if (!o.fertig && l.schritt(vorher, d.p, d.elapsed - dt, d.elapsed, d.q)) { o.fertig = true; o.zeit = l.zeit; }
    }
    return o;
  };
  return o.neu();
}

// Nur für Testbilder: Drohne an den Bogen s der gewählten Linie setzen, Blick entlang der Linie, Lauf so, als wäre er bisher genau nach Vorgabe geflogen.
// vorsprung: der Tempo-Geist fliegt so viele Sekunden voraus (negativ: hinterher)
export function vorschau(s, vorsprung = .6, hoehe = 0) {
  if (!lauf || !wahl) return false; const d = spiel.drohne, k = wahl.kurve, p = teile.profil, i = Math.min(k.n - 1, Math.round(s / k.ds)), t = tangenteBei(k, i, new Vector3());
  punktBei(k, s, d.p); d.p.y += hoehe; d.v.set(0, 0, 0); d.w?.set(0, 0, 0);
  d.q.setFromAxisAngle(new Vector3(0, 1, 0), -Math.atan2(t.x, -t.z)); d.normal?.set(0, 1, 0); d.heading = Math.atan2(t.x, -t.z); d.hold = null;
  Object.assign(lauf, { zustand: 'laeuft', start: d.elapsed - zeitBei(k, p, s) + vorsprung, zeit: null, gueltig: true, grund: '', verpasst: null, i, s, gesamt: 1, treueZeit: 1, geist: [] });
  const j = wahl.ringe.findIndex(r => r.s > s + .5); lauf.naechster = j < 0 ? wahl.ringe.length - 1 : Math.max(1, j);
  zuletzt = null; return true;
}

// Kurzer Stand für checkFlight() (Tests)
export const stand = () => ({ gewaehlt: wahl?.id ?? null, strecken: strecken.map(st => st.id), zustand: lauf?.zustand ?? null, anzeige: !!lauf?.nurAnzeige, s: lauf ? +lauf.s.toFixed(1) : null, abw: lauf ? +lauf.abw.toFixed(2) : null,
  treue: lauf ? +lauf.treue.toFixed(3) : null, gueltig: lauf?.gueltig ?? null, grund: lauf?.grund ?? '', zeit: lauf?.zeit ?? null, start: lauf?.start ?? null, vorgabe: lauf ? +lauf.vorgabe.toFixed(2) : null, naechster: lauf?.naechster ?? null, aufrufe: messung.aufrufe });

// Für test/linie.cjs und tools/linie_pruefen.cjs
export const pruefzugang = { kurveBauen, tempoProfil, aufbereiten, Lauf, leistungVon, anlaufTempo, medailleVon, zeitBei, bogenBei, punktBei, linienVon, pruefen, autopilot, regler, vorschau, abstand, frei, ERSATZ, KENNUNG,
  merken, geistVon, geistPacken, geistEntpacken, TREUE_MIN, GEIST_JE_KARTE, GEIST_ZEICHEN, SPEICHER, GEISTER,
  strecken: () => strecken, wahl: () => wahl, lauf: () => lauf, teile: () => teile, szene, messung, waehlen: id => waehlen(id), bestzeit, uhr, aus: v => { ausgeschaltet = !!v; } };
