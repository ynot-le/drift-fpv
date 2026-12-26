// Duell-Sitzung über einem Transport aus netz.js (docs/2026-12-24-duell-design.md, B1): Hallo mit Versionsprüfung, Uhrabgleich, Lobby,
// Rundenstart (bereit → laden → geladen → los → countdown → laeuft → ergebnis), Zustandsnachrichten und Wächter für Stille und Abbruch.
// Beide Geräte sprechen dasselbe Protokoll. Das Gerät mit der kleineren id (Zeichenkettenvergleich) leitet: es ruft von selbst an, sobald genau
// ein fremdes Gerät in der Liste steht, und schickt laden und los. Zeiten sind ms der eigenen Uhr jetzt(); die fremde Uhr kennt man nur über
// uhr.versatz (fremd − lokal). Alles Zeitabhängige passiert in takt(): von selbst alle taktMs (nur zwischen start und stop) und gern zusätzlich
// je Bild, damit 'laeuft' bildgenau beginnt. taktMs 0 = keine eigene Uhr (Prüfungen mit simulierter Zeit rufen takt selbst).
//
// Ereignisse über bei(name, fn):
//   zustand (neu, alt) · geraete (liste) · netz (true = Dienst bereit) · fehler (text, '' = behoben) · verbunden (gegner, nach dem Hallo)
//   getrennt (grund) · lobby (lobby, auch wenn sich nur die Bereitschaft ändert) · laden (auftrag { runde, karte, linie, modus, drohne }, danach geladen())
//   countdown ({ runde, um }) · los ({ runde, um }) mit um in lokaler Uhr; beim Gast wird um im Countdown um wenige ms nachgeführt, maßgeblich ist das um
//   aus los (oder sitzung.um) · ergebnis ({ grund, von: 'ich'|'er', runde })
//   abbruch ({ grund, ursache }): Runde ohne Ergebnis vorbei, ursache 'ich' (abbrechen), 'gegner', 'zeit' oder die des Verbindungsverlusts
//   stille (true: über STILLE_MS nichts gehört, „Verbindung wackelt“; false: es kommt wieder etwas)
// Spielnachrichten (alles außer dem Sitzungsprotokoll) gehen unter ihrem t an fn(nachricht, lokalMs), lokalMs = uhr.zuLokal(k), ohne k die Empfangszeit.
// Sie zählen nur von laden bis ergebnis und nur mit r = runde (senden und zustandSenden setzen r; ohne r gilt die laufende Runde).
import { PROTOKOLL, SENDE_HZ, STILLE_MS, ABBRUCH_MS, COUNTDOWN_MS, LADEN_MAX_MS, lauf } from './zustand.js';

export const TEXTE = {
  version: 'Anderer Spielstand: bitte beide iPhones auf denselben Stand bringen',
  verloren: 'Verbindung verloren',
  laden: 'Laden dauert zu lange',
  aufgegeben: 'aufgegeben',
  kennung: 'Beide Geräte haben dieselbe Kennung',
  strecke: 'Strecke unterscheidet sich · bitte beide iPhones auf denselben App-Stand bringen',
  fehlt: 'Strecke fehlt auf diesem iPhone · bitte beide iPhones auf denselben App-Stand bringen'
};
const PROTOKOLLTEILE = new Set(['hallo', 'ping', 'pong', 'lobby', 'laden', 'geladen', 'los', 'abbruch']);
const EREIGNISSE = new Set(['zustand', 'geraete', 'netz', 'fehler', 'verbunden', 'getrennt', 'lobby', 'laden', 'countdown', 'los', 'ergebnis', 'abbruch', 'stille']);
const RUNDE = new Set(['laden', 'countdown', 'laeuft']);        // Zustände, in denen eine Runde läuft
const MODI = ['rennen', 'gefecht'], FELDER = ['karte', 'linie', 'modus', 'drohne'];
const NEUSTART = new Set(['hintergrund', 'stop', 'neustart']);   // danach sucht der Transport nicht mehr von selbst
const PROBEN = 32, BESTE = 5;                                   // Uhrabgleich: Fenster der letzten 32 Proben (~1 min), davon die 5 mit kleinster Laufzeit
const PING_ANFANG_MS = 500, PING_MS = 2000, ANFANG_MS = 5000;
const LOS_ZUSCHLAG_MS = 500;                                    // Start = jetzt + COUNTDOWN_MS + 2·rtt der besten Proben, der Zuschlag höchstens so viel
const RUF_ABSTAND_MS = 2000, RUF_FRIST_MS = 12000, SUCHE_NEU_MS = 5000;
const PERIODE = 1000 / SENDE_HZ, SPIEL = PERIODE / 4;           // ein Bild etwas zu früh zählt noch, sonst würde aus 30 Hz bei 60 Bildern/s 20 Hz

const nachId = (a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
const median = a => { const s = a.slice().sort((x, y) => x - y), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };
const gleicheLobby = (a, b) => FELDER.every(k => a[k] === b[k]);
const zahlen = (a, n) => Array.isArray(a) && a.length === n && a.every(Number.isFinite);
const zustandGueltig = n => Number.isFinite(n.k) && zahlen(n.p, 3) && zahlen(n.q, 4) && zahlen(n.v, 3);
const sichtbar = () => globalThis.document?.visibilityState !== 'hidden';
const rund = (x, f) => Math.round(x * f) / f;
const kurz = name => Array.from(String(name ?? '')).slice(0, 24).join('');   // Pilotname wie in der App: höchstens 24 Zeichen, Emoji ganz

// 16 Hex-Zeichen, neu je Sitzung: zwei Tabs oder ein neuer Start sind verschiedene Geräte (die App verlangt 8 bis 16 Hex-Zeichen)
export function neueId() {
  const b = new Uint8Array(8);
  if (globalThis.crypto?.getRandomValues) globalThis.crypto.getRandomValues(b); else for (let i = 0; i < 8; i++) b[i] = Math.random() * 256;
  return Array.from(b, x => x.toString(16).padStart(2, '0')).join('');
}

// Zustandsnachricht { t:'z', k, p, q, v, m, f, r }: k ms der eigenen Uhr, p und v auf cm, q auf 1e-4, m = mittlerer Motorwert 0…1 (2 Stellen), f = Bits,
// r = Runde. ziel wird wiederverwendet (30-mal je s). null, wenn etwas nicht endlich ist: lieber eine Nachricht auslassen als die Drohne drüben in den Ursprung setzen.
export function zustandsNachricht(drohne, bits, k, runde, ziel = { t: 'z', k: 0, p: [0, 0, 0], q: [0, 0, 0, 1], v: [0, 0, 0], m: 0, f: 0, r: 0 }) {
  const { p, q, v } = drohne, mo = drohne.motors;
  if (!Number.isFinite(p.x + p.y + p.z + q.x + q.y + q.z + q.w + v.x + v.y + v.z + k)) return null;
  const m = mo ? (mo[0] + mo[1] + mo[2] + mo[3]) / 4 : 0;
  ziel.t = 'z'; ziel.k = Math.round(k);
  ziel.p[0] = rund(p.x, 100); ziel.p[1] = rund(p.y, 100); ziel.p[2] = rund(p.z, 100);
  ziel.q[0] = rund(q.x, 1e4); ziel.q[1] = rund(q.y, 1e4); ziel.q[2] = rund(q.z, 1e4); ziel.q[3] = rund(q.w, 1e4);
  ziel.v[0] = rund(v.x, 100); ziel.v[1] = rund(v.y, 100); ziel.v[2] = rund(v.z, 100);
  ziel.m = Number.isFinite(m) ? rund(Math.min(1, Math.max(0, m)), 100) : 0;
  ziel.f = bits | 0; ziel.r = runde;
  return ziel;
}

// Fingerabdruck einer Duellstrecke (linie.js duellStrecke) für 'geladen': FNV-1a über id, Ringzahl und Ringmitten auf 0,1 m, 8 Hex-Zeichen.
// Gleicher App-Stand ergibt auf beiden iPhones denselben Wert (die Ringe entstehen nur aus den Liniendaten); null ohne Strecke
export function streckenAbdruck(st) {
  if (!st || !Array.isArray(st.ringe)) return null;
  const z = x => String(Math.round((Number(x) || 0) * 10) || 0);    // || 0: −0 und NaN schreiben sich als 0
  const text = String(st.id ?? '') + '|' + st.ringe.length + '|' + st.ringe.map(r => (r?.c ?? []).slice(0, 3).map(z).join(',')).join(';');
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  return (h >>> 0).toString(16).padStart(8, '0');
}

export class Sitzung {
  constructor({ transport, id = neueId(), name = '', bau = '', jetzt = () => performance.now(), taktMs = 50 } = {}) {
    this.transport = transport; this.id = String(id); this.name = kurz(name); this.bau = String(bau);
    this.jetzt = jetzt; this.taktMs = taktMs;
    this.zustand = 'aus';
    this.geraete = [];                        // [{ id, name, v }] ohne das eigene Gerät, nach id
    this.gegner = null;                       // { id, name, bau } nach dem Hallo
    // rtt = Median der letzten 5 Laufzeiten (Anzeige), rttBeste = Median der 5 schnellsten, die auch den Versatz bestimmen (Startzeit)
    const uhr = this.uhr = { versatz: 0, rtt: 0, rttBeste: 0, proben: 0, zuLokal: f => f - uhr.versatz, zuFremd: l => l + uhr.versatz };
    this.lobby = { karte: null, linie: null, modus: 'rennen', drohne: null, n: 0 };
    this.bereitIch = false; this.bereitEr = false;
    this.runde = 0; this.auftrag = null; this.um = null;   // um = lokaler Startzeitpunkt der laufenden Runde
    this.grund = ''; this.fehler = ''; this.netzBereit = false;
    this._abos = new Map(); this._proben = [];
    this._z = { t: 'z', k: 0, p: [0, 0, 0], q: [0, 0, 0, 1], v: [0, 0, 0], m: 0, f: 0, r: 0 };
    this._verbindung = null;                  // Transport verbunden (Hallo vielleicht noch offen)
    this._ruft = null; this._wunsch = null; this._gesperrt = new Set();
    this._letzte = 0; this._still = false; this._seitHallo = 0; this._naechsterPing = 0; this._faellig = -Infinity;
    this._rufAb = 0; this._letzterRuf = -Infinity; this._neuSuchen = 0; this._uhrwerk = null; this._geraeteText = '';
    this._ladenSeit = 0; this._geladenIch = false; this._geladenEr = false; this._losWartet = null; this._aufgelegt = false; this._umFremd = null;
    this._abdruckIch = null; this._abdruckEr = null;      // Fingerabdruck der Strecke aus 'geladen' (null: keiner, ältere Fassung)
    transport.bei(e => this._ereignis(e));
  }

  get leitet() { return !!this.gegner && this.id < this.gegner.id; }
  // Beim Laden: selbst fertig bzw. der Gegner fertig (sonst false)
  get geladenIch() { return this.zustand === 'laden' && this._geladenIch; }
  get geladenEr() { return this.zustand === 'laden' && this._geladenEr; }

  bei(name, fn) {
    let l = this._abos.get(name);
    if (!l) this._abos.set(name, (l = []));
    l.push(fn);
    return () => { const i = l.indexOf(fn); if (i >= 0) l.splice(i, 1); };
  }

  start() {
    if (this.zustand !== 'aus') return;
    this.fehler = ''; this._geraeteText = '';
    this._setze('suchen');
    if (this.taktMs > 0) this._uhrwerk = setInterval(() => this.takt(), this.taktMs);
    this._neuSuchen = this.jetzt() + SUCHE_NEU_MS;
    this.transport.start({ id: this.id, name: this.name, v: PROTOKOLL });
  }

  stop() {
    if (this.zustand === 'aus') return;
    clearInterval(this._uhrwerk); this._uhrwerk = null;
    this.transport.stop();
    this._verbindung = null; this.gegner = null; this._ruft = null; this._wunsch = null; this._losWartet = null;
    this.bereitIch = this.bereitEr = false; this._still = false; this.netzBereit = false;
    this._uhrLeeren();
    this._setze('aus');
  }

  // Gerät aus der Liste anrufen (Antippen), gleich welche id kleiner ist; null vergisst den Wunsch. Ein Wunsch wird wiederholt, bis die Verbindung steht.
  waehle(id) {
    if (this.zustand === 'aus' || RUNDE.has(this.zustand)) return false;
    if (id == null) { this._wunsch = null; return true; }
    id = String(id);
    if (this.gegner?.id === id) return true;
    this._wunsch = id; this._gesperrt.delete(id);
    this._fehler('');
    this._rufe(id, this.jetzt());
    return true;
  }

  // Ändert die Lobby (karte, linie, modus, drohne; nur einfache Werte), erhöht n, sendet und setzt beide Bereitschaften zurück. Gleiche Werte: nichts.
  setzeLobby(teil) {
    if (RUNDE.has(this.zustand) || !teil) return false;
    const neu = { ...this.lobby };
    let anders = false;
    for (const k of FELDER) {
      if (!(k in teil) || (teil[k] ?? null) === neu[k] || (k === 'modus' && !MODI.includes(teil.modus))) continue;
      neu[k] = teil[k] ?? null; anders = true;
    }
    if (!anders) return true;
    if (this.zustand === 'ergebnis') this._zurLobby();
    neu.n = this.lobby.n + 1;
    this.lobby = neu; this.bereitIch = this.bereitEr = false;
    this._lobbySenden();
    this._melde('lobby', this.lobby);
    return true;
  }

  // Bereitschaft für die laufende Lobby; schon vor der Verbindung möglich. Aus dem Ergebnis heraus ist bereit(true) die Revanche.
  bereit(an = true) {
    an = !!an;
    if (an && this.zustand === 'ergebnis') this._zurLobby();
    if (this.zustand !== 'suchen' && this.zustand !== 'verbunden') return false;
    if (an !== this.bereitIch) { this.bereitIch = an; this._lobbySenden(); this._melde('lobby', this.lobby); }
    this._startPruefen();
    return true;
  }

  // Z meldet: Gebiet, Strecke und Drohne des Auftrags sind gesetzt. abdruck = streckenAbdruck(strecke): Weicht er drüben ab, bricht die Runde auf
  // beiden Seiten mit TEXTE.strecke ab. Ohne Abdruck (oder ohne den des Gegners, ältere Fassung) wird nicht verglichen
  geladen(abdruck = null) {
    if (this.zustand !== 'laden' || this._geladenIch) return false;
    this._geladenIch = true; this._abdruckIch = typeof abdruck === 'string' && abdruck ? abdruck : null;
    this._senden(this._abdruckIch ? { t: 'geladen', runde: this.runde, strecke: this._abdruckIch } : { t: 'geladen', runde: this.runde });
    if (this._streckePruefen()) this._losPruefen();
    return true;
  }

  // Runde von hier aus ohne Ergebnis beenden (Laden gescheitert, Gebiet gewechselt): der Gegner bekommt { t:'abbruch', grund } und zeigt denselben Grund,
  // beide sind danach wieder in der Lobby (Ereignis 'abbruch' auf beiden Seiten). Außerhalb einer Runde: false
  abbrechen(grund) { return this._abbruchSenden(String(grund || TEXTE.verloren), 'ich'); }

  // Spielnachricht (JSON) mit r = runde. Wer { t:'ende' } schickt, ist selbst im Ergebnis, wie der Empfänger.
  senden(obj) {
    if (!this.gegner || !obj || typeof obj.t !== 'string' || PROTOKOLLTEILE.has(obj.t) || EREIGNISSE.has(obj.t)) return false;
    this.transport.senden(JSON.stringify({ ...obj, r: this.runde }));
    if (obj.t === 'ende') this._beenden(String(obj.grund ?? 'ende'), 'ich');
    return true;
  }

  // Eigene Drohne (p, q, v, motors) und Bits (1 feuert, 2 Wrack, 4 Pause, 8 Schutz, 16 im Ziel); darf je Bild kommen, gesendet wird im Mittel SENDE_HZ.
  zustandSenden(drohne, bits = 0) {
    if ((this.zustand !== 'countdown' && this.zustand !== 'laeuft') || !this.gegner) return false;
    const t = this.jetzt();
    if (t + SPIEL < this._faellig) return false;
    if (!zustandsNachricht(drohne, bits, t, this.runde, this._z)) return false;
    // Fest im Takt weiterzählen hält den Mittelwert; wer über eine Periode hinterher ist (Ruckler, erste Nachricht), fängt neu an
    this._faellig = t - this._faellig > PERIODE ? t + PERIODE : this._faellig + PERIODE;
    this.transport.senden(JSON.stringify(this._z));
    return true;
  }

  // Eigene Feststellung: die Runde ist vorbei (Ziel, Zeit, Abschüsse). Schickt nichts; Gefecht und Rennen melden das Ende selbst.
  ende(grund = 'ende') { return this._beenden(String(grund), 'ich'); }

  // Zurück in die Lobby: aus dem Ergebnis oder mitten aus einer Runde (dann bekommt der Gegner { t:'aufgegeben' })
  zurueck() {
    if (RUNDE.has(this.zustand)) { this.senden({ t: 'aufgegeben' }); this.grund = TEXTE.aufgegeben; }
    else if (this.zustand !== 'ergebnis') return false;
    this._zurLobby();
    return true;
  }

  takt() {
    if (this.zustand === 'aus') return;
    const t = this.jetzt();
    // Der Gast führt den Start im Countdown mit dem weiterlaufenden Uhrabgleich nach: beim los zählen dann ~6 Proben mehr
    if (this.zustand === 'countdown' && this._umFremd !== null) this.um = this.uhr.zuLokal(this._umFremd);
    this._losZeit(t);
    if (this.zustand === 'laden' && t - this._ladenSeit > LADEN_MAX_MS) this._abbruchSenden(TEXTE.laden, 'zeit');
    if (this._verbindung) {
      if (this.gegner && t >= this._naechsterPing) this._ping(t);
      const still = t - this._letzte;
      if (!this._still && still > STILLE_MS) { this._still = true; this._melde('stille', true); }
      // Beim Laden darf die Gegenseite länger hängen (große Karte), abgebrochen wird dann erst nach LADEN_MAX_MS
      if (still > (this.zustand === 'laden' ? LADEN_MAX_MS : ABBRUCH_MS)) this._trennen('stille');
    } else if (this.zustand === 'suchen') {
      if (this._ruft && t - this._ruft.seit > RUF_FRIST_MS) this._ruft = null;
      this._rufen(t);
      // Dienst und Suche können ausfallen (WLAN weg, App im Hintergrund): ein neuer start heilt das, bei gleicher id meldet er nur den Zustand
      if (!this._ruft && t >= this._neuSuchen && sichtbar()) {
        this._neuSuchen = t + SUCHE_NEU_MS;
        this.transport.start({ id: this.id, name: this.name, v: PROTOKOLL });
      }
    }
  }

  // ---------------------------------------------------------------- intern

  _melde(name, a, b) {
    const l = this._abos.get(name);
    if (l) for (const fn of l.slice()) try { fn(a, b); } catch (x) { console.error(x); }
  }
  _setze(z) {
    const alt = this.zustand;
    if (alt === z) return;
    this.zustand = z;
    lauf.an = z === 'countdown' || z === 'laeuft' || z === 'ergebnis';   // „von Countdown bis Ergebnis“: auch das Ergebnisbild zählt nicht als Übungsflug
    this._melde('zustand', z, alt);
  }
  _senden(obj) { this.transport.senden(JSON.stringify(obj)); }
  _fehler(text) {
    if (text === this.fehler) return;
    this.fehler = text;
    this._melde('fehler', text);
  }
  _uhrLeeren() { this._proben.length = 0; this.uhr.versatz = 0; this.uhr.rtt = 0; this.uhr.rttBeste = 0; this.uhr.proben = 0; }

  _ereignis(e) {
    if (this.zustand === 'aus' || !e) return;
    switch (e.art) {
      case 'bereit': if (!this.netzBereit) { this.netzBereit = true; this._melde('netz', true); } return;
      case 'geraete': return this._geraeteSetzen(e.liste);
      case 'verbunden': return this._verbunden(e);
      case 'daten': return this._daten(e.text);
      case 'getrennt': return this._getrennt(String(e.grund ?? ''));
      case 'fehler': return this._fehler(String(e.text ?? ''));
    }
  }

  _geraeteSetzen(liste) {
    const l = (Array.isArray(liste) ? liste : []).filter(g => g && typeof g.id === 'string' && g.id && g.id !== this.id)
      .map(g => ({ id: g.id, name: String(g.name ?? ''), v: Number(g.v) || 0 })).sort(nachId);
    const text = JSON.stringify(l);
    if (text === this._geraeteText) return;
    this._geraeteText = text; this.geraete = l;
    this._melde('geraete', l);
    this._rufen(this.jetzt());
  }

  // Automatisch ruft nur die kleinere id, und nur bei genau einem fremden Gerät; ein Wunsch aus waehle gilt auch mit mehreren.
  // Erst nach 0,5–1 s und höchstens alle 2 s, damit gleichzeitiges Anrufen (beide abgelehnt) sich auflöst (Ergänzung der Swift-Seite)
  _rufen(t) {
    if (this.zustand !== 'suchen' || this._verbindung || this._ruft) return;
    let ziel = null, abstand = RUF_ABSTAND_MS;
    if (this._wunsch && this.geraete.some(g => g.id === this._wunsch)) {
      ziel = this._wunsch;
      if (this.id > ziel) abstand += 1000;           // haben beide sich gewählt, kommt die kleinere id zuerst durch
    } else if (this.geraete.length === 1) {
      const g = this.geraete[0];
      // Anderer Spielstand schon in der Liste: nicht anrufen, aber auf beiden Seiten sagen, warum nichts passiert
      if (g.v && g.v !== PROTOKOLL) { if (!this._gesperrt.has(g.id)) { this._gesperrt.add(g.id); this._fehler(TEXTE.version); } }
      else if (this.id < g.id && !this._gesperrt.has(g.id)) ziel = g.id;
    }
    if (!ziel) { this._rufAb = 0; return; }
    if (!this._rufAb) this._rufAb = t + 500 + 500 * Math.random();
    if (t >= this._rufAb && t >= this._letzterRuf + abstand) this._rufe(ziel, t);
  }
  _rufe(id, t) { this._ruft = { id, seit: t }; this._letzterRuf = t; this._rufAb = 0; this.transport.verbinden(id); }

  _verbunden(e) {
    if (this._verbindung) return;                    // erneut gemeldet (zweiter start): die Verbindung steht schon
    this._verbindung = { rolle: e.rolle === 'ruf' ? 'ruf' : 'antwort', id: String(e.id ?? ''), name: String(e.name ?? '') };
    this._ruft = null; this._aufgelegt = false;
    this._letzte = this.jetzt(); this._still = false;
    this._senden({ t: 'hallo', v: PROTOKOLL, id: this.id, name: this.name, bau: this.bau });
  }

  _getrennt(grund) {
    this._aufgelegt = false;
    if (NEUSTART.has(grund)) {
      this._neuSuchen = 0;                            // beim nächsten Takt neu starten, sobald die Seite sichtbar ist
      if (this.netzBereit) { this.netzBereit = false; this._melde('netz', false); }
    }
    if (grund === 'ersetzt' && this._ruft) { if (this._verbindung) this._verloren(grund); return; }   // der neue Anruf läuft schon
    if (this._verbindung) return this._verloren(grund);
    this._ruft = null;                                // eigener Anruf gescheitert: _rufen versucht es nach der Wartezeit wieder
    if (grund !== 'trennen') this._melde('getrennt', grund);   // 'trennen' ist nur das Echo des eigenen Auflegens
  }

  _trennen(ursache) { this.transport.trennen(); this._verloren(ursache); this._aufgelegt = true; }

  // Verbindung weg (getrennt, Stille, Hallo abgelehnt): läuft eine Runde, endet sie mit „Verbindung verloren“; dann wieder suchen
  _verloren(ursache) {
    const imSpiel = RUNDE.has(this.zustand);
    this._verbindung = null; this.gegner = null; this._losWartet = null;
    this.bereitIch = this.bereitEr = false; this._rufAb = 0;
    if (this._still) { this._still = false; this._melde('stille', false); }
    this._uhrLeeren();
    if (imSpiel) this.grund = TEXTE.verloren;
    if (this.zustand !== 'aus') this._setze('suchen');
    if (imSpiel) this._melde('abbruch', { grund: TEXTE.verloren, ursache });
    this._melde('getrennt', ursache);
  }

  _daten(text) {
    // Daten vor verbunden kommen von der App nie; ein anderer Transport (Übungsgegner) darf es, dann gilt die Verbindung ab hier
    // Nach dem eigenen Auflegen kommt bis zum getrennt noch Verspätetes: das zählt nicht
    if (!this._verbindung) { if (this.zustand !== 'suchen' || this._aufgelegt) return; this._verbunden({ rolle: 'antwort' }); }
    const t = this.jetzt();
    this._letzte = t;
    if (this._still) { this._still = false; this._melde('stille', false); }
    let n;
    try { n = JSON.parse(text); } catch { return; }
    if (!n || typeof n !== 'object' || typeof n.t !== 'string') return;
    if (n.t === 'hallo') return this._hallo(n, t);
    if (!this.gegner) return;                        // vor dem Hallo gilt nichts
    switch (n.t) {
      case 'ping': return this._senden({ t: 'pong', a: n.a, b: t });
      case 'pong': return this._pong(n, t);
      case 'lobby': return this._lobbyEmpfangen(n);
      case 'laden': return this._ladenEmpfangen(n);
      case 'geladen':
        if (this.zustand !== 'laden' || n.runde !== this.runde || this._geladenEr) return;
        this._geladenEr = true; this._abdruckEr = typeof n.strecke === 'string' && n.strecke ? n.strecke : null;
        if (this._streckePruefen()) this._losPruefen();
        return;
      case 'los': return this._losEmpfangen(n);
      case 'abbruch': if (RUNDE.has(this.zustand) && n.runde === this.runde) this._abbrechen(String(n.grund ?? TEXTE.verloren), 'gegner'); return;
    }
    if (EREIGNISSE.has(n.t)) return;                 // Namen der Sitzungsereignisse sind keine Spielnachrichten
    if (!RUNDE.has(this.zustand) && this.zustand !== 'ergebnis') return;
    if (n.r !== undefined && n.r !== this.runde) return;   // aus einer alten Runde
    if (n.t === 'z' && !zustandGueltig(n)) return;
    this._melde(n.t, n, Number.isFinite(n.k) ? this.uhr.zuLokal(n.k) : t);
    if (n.t === 'ende') this._beenden(String(n.grund ?? 'ende'), 'er');
    else if (n.t === 'aufgegeben') { if (this.zustand === 'laden') this._abbrechen(TEXTE.aufgegeben, 'gegner'); else this._beenden(TEXTE.aufgegeben, 'er'); }
  }

  _hallo(n, t) {
    if (this.gegner) return;
    if (n.v !== PROTOKOLL) {                          // nicht wieder von selbst anrufen, sonst endet es in einer Schleife
      if (typeof n.id === 'string') this._gesperrt.add(n.id);
      this._wunsch = null;
      this._fehler(TEXTE.version);
      return this._trennen('version');
    }
    if (typeof n.id !== 'string' || !n.id || n.id === this.id) { this._fehler(TEXTE.kennung); return this._trennen('kennung'); }
    this.gegner = { id: n.id, name: kurz(n.name), bau: String(n.bau ?? '') };
    this._wunsch = null; this.bereitEr = false;
    this._fehler('');
    this._uhrLeeren(); this._seitHallo = t;
    this._setze('verbunden');
    this._melde('verbunden', this.gegner);
    this._lobbySenden();
    this._ping(t);
  }

  // Uhrabgleich: Probe = b − (a + rtt/2); versatz = Median der 5 Proben mit kleinster Laufzeit (verspätete Pakete fallen heraus), rtt = Median der letzten 5,
  // rttBeste = Median der Laufzeiten jener 5 schnellsten Proben: Ein Hauptfaden, der beim Laden sekundenlang steht, verlängert sie nicht
  _ping(t) {
    this._senden({ t: 'ping', a: t });
    this._naechsterPing = t + (t - this._seitHallo < ANFANG_MS ? PING_ANFANG_MS : PING_MS);
  }
  _pong(n, t) {
    const a = Number(n.a), b = Number(n.b), rtt = t - a;
    if (!Number.isFinite(a) || !Number.isFinite(b) || rtt < 0 || rtt > ABBRUCH_MS) return;
    const pr = this._proben;
    pr.push({ rtt, v: b - (a + rtt / 2) });
    if (pr.length > PROBEN) pr.shift();
    const beste = pr.slice().sort((x, y) => x.rtt - y.rtt).slice(0, BESTE);
    this.uhr.versatz = median(beste.map(p => p.v));
    this.uhr.rttBeste = median(beste.map(p => p.rtt));
    this.uhr.rtt = median(pr.slice(-BESTE).map(p => p.rtt));
    this.uhr.proben = pr.length;
    if (this._losWartet) { const l = this._losWartet; this._losWartet = null; this._losEmpfangen(l); }
  }

  _lobbySenden() {
    if (!this.gegner) return;
    const l = this.lobby;
    this._senden({ t: 'lobby', karte: l.karte, linie: l.linie, modus: l.modus, drohne: l.drohne, n: l.n, bereit: this.bereitIch });
  }
  // Höheres n gewinnt, bei Gleichstand die Lobby der kleineren id. Wer eine fremde Lobby übernimmt, ist nicht mehr bereit (das galt den alten Werten);
  // die Gegenseite hat dasselbe beim Ändern schon angenommen. Läuft gerade eine Runde, gilt das erst für die nächste.
  _lobbyEmpfangen(n) {
    const m = this.lobby, vorher = [m, this.bereitIch, this.bereitEr];
    const fremd = { karte: n.karte ?? null, linie: n.linie ?? null, modus: MODI.includes(n.modus) ? n.modus : m.modus, drohne: n.drohne ?? null, n: Math.max(0, n.n | 0) };
    if (fremd.n > m.n || (fremd.n === m.n && this.gegner.id < this.id && !gleicheLobby(fremd, m))) { this.lobby = fremd; this.bereitIch = false; }
    this.bereitEr = !!n.bereit && fremd.n === this.lobby.n && gleicheLobby(fremd, this.lobby);
    if (this.lobby !== vorher[0] || this.bereitIch !== vorher[1] || this.bereitEr !== vorher[2]) this._melde('lobby', this.lobby);
    this._startPruefen();
  }

  _startPruefen() {
    if (this.zustand !== 'verbunden' || !this.leitet || !this.bereitIch || !this.bereitEr) return;
    const l = this.lobby, a = { runde: this.runde + 1, karte: l.karte, linie: l.linie, modus: l.modus, drohne: l.drohne };
    this._senden({ t: 'laden', ...a });
    this._ladenBeginnen(a);
  }
  // Der Auftrag gilt, wie er im laden steht, auch wenn sich die Lobby gleichzeitig ändert
  _ladenEmpfangen(n) {
    if (this.leitet || (this.zustand !== 'verbunden' && this.zustand !== 'ergebnis')) return;
    this._ladenBeginnen({ runde: n.runde | 0, karte: n.karte ?? null, linie: n.linie ?? null, modus: MODI.includes(n.modus) ? n.modus : this.lobby.modus, drohne: n.drohne ?? null });
  }
  _ladenBeginnen(a) {
    this.runde = a.runde; this.auftrag = a; this.um = null; this._umFremd = null; this.grund = '';
    this.bereitIch = this.bereitEr = false;
    this._geladenIch = this._geladenEr = false; this._abdruckIch = this._abdruckEr = null; this._losWartet = null; this._ladenSeit = this.jetzt();
    this._setze('laden');
    this._melde('laden', a);
  }

  // Start = jetzt + COUNTDOWN_MS + 2·rttBeste (höchstens LOS_ZUSCHLAG_MS) in der Uhr des Leiters; der Gast rechnet es in seine Uhr um.
  // rttBeste statt rtt: Stand ein Hauptfaden beim Laden, sind die letzten Laufzeiten lang, und der Countdown begänne bei 5 oder 6
  _losPruefen() {
    if (this.zustand !== 'laden' || !this.leitet || !this._geladenIch || !this._geladenEr) return;
    const um = this.jetzt() + COUNTDOWN_MS + Math.min(2 * this.uhr.rttBeste, LOS_ZUSCHLAG_MS);
    this._senden({ t: 'los', runde: this.runde, um });
    this._countdown(um);
  }
  _losEmpfangen(n) {
    if (this.leitet || this.zustand !== 'laden' || n.runde !== this.runde || !Number.isFinite(n.um)) return;
    if (!this.uhr.proben) { this._losWartet = n; return this._ping(this.jetzt()); }   // ohne Uhrabgleich kein Startzeitpunkt: erst eine Probe
    this._umFremd = n.um;
    this._countdown(this.uhr.zuLokal(n.um));
  }
  _countdown(um) {
    this.um = um; this._faellig = -Infinity;
    this._setze('countdown');
    this._melde('countdown', { runde: this.runde, um });
    this._losZeit(this.jetzt());
  }
  _losZeit(t) {
    if (this.zustand === 'countdown' && t >= this.um) { this._setze('laeuft'); this._melde('los', { runde: this.runde, um: this.um }); }
  }

  _beenden(grund, von) {
    if (this.zustand !== 'countdown' && this.zustand !== 'laeuft') return false;
    this.grund = grund;
    this._setze('ergebnis');
    this._melde('ergebnis', { grund, von, runde: this.runde });
    return true;
  }
  // Beide haben geladen und je einen Abdruck geschickt, die verschieden sind: Abbruch auf beiden Seiten (beide stellen es fest, der zweite Abbruch kommt
  // drüben schon in der Lobby an und zählt nicht). true = weiter zum Start
  _streckePruefen() {
    if (!this._geladenIch || !this._geladenEr || !this._abdruckIch || !this._abdruckEr || this._abdruckIch === this._abdruckEr) return true;
    this._abbruchSenden(TEXTE.strecke, 'strecke');
    return false;
  }
  _abbruchSenden(grund, ursache) {
    if (!RUNDE.has(this.zustand)) return false;
    this._senden({ t: 'abbruch', runde: this.runde, grund });
    this._abbrechen(grund, ursache);
    return true;
  }
  // Runde ohne Ergebnis vorbei, die Verbindung bleibt (Laden zu lang, Gegner beim Laden gegangen)
  _abbrechen(grund, ursache) {
    if (!RUNDE.has(this.zustand)) return;
    this.grund = grund;
    this._zurLobby();
    this._melde('abbruch', { grund, ursache });
  }
  // bereitEr bleibt: wer im Ergebnis schon Revanche gedrückt hat, meldet das kein zweites Mal (ohne das wartete der Leiter ewig auf ihn)
  _zurLobby() {
    this.bereitIch = false; this._losWartet = null;
    this._setze(this.gegner ? 'verbunden' : 'suchen');
  }
}
