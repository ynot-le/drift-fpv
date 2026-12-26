// Transporte fürs Duell (docs/2026-12-24-duell-design.md, B1). Alle haben dieselbe Form und dieselben Ereignisse wie die App-Brücke (ios/DuellNetz.swift):
//   { art, start({ id, name, v }), verbinden(id), senden(text), trennen(), stop(), bei(fn) → abmelden }
// Ereignisse an fn, immer einzeln: bereit · geraete { liste: [{ id, name, v }] } · verbunden { id, name, rolle: 'ruf'|'antwort' } (bei 'antwort' id und name leer)
//   · daten { text } · getrennt { grund } · fehler { text }. trennen meldet selbst getrennt 'trennen', die Gegenseite bekommt 'gegenseite'.
// Ereignisse kommen nie aus dem Aufruf heraus, sondern danach (wie bei der App), damit die Sitzung nicht in sich selbst zurückläuft.
// Kein Transport entsteht, solange das Duell aus ist: Z ruft passenderTransport() erst beim Öffnen der Lobby.
import { PROTOKOLL } from './zustand.js';

const GUELTIG = /^[0-9a-fA-F]{8,16}$/;            // wie DuellNetz.gueltig: 8 bis 16 Hex-Zeichen
const nachId = (a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
// Ein Abonnent mit Fehler hält die übrigen und das Protokoll nicht auf
const verteilen = (abos, e) => { for (const f of abos.slice()) try { f(e); } catch (x) { console.error(x); } };
const abmelder = (abos, fn) => { abos.push(fn); return () => { const i = abos.indexOf(fn); if (i >= 0) abos.splice(i, 1); }; };

// ---------------------------------------------------------------- iPhone: App-Brücke

// Seite → App: postMessage('duell;' + JSON), App → Seite: window.driftDuell([ereignis, …]). driftDuell gibt es nur, solange gestartet ist.
export function iosTransport() {
  const w = globalThis, abos = [], bruecke = () => w.webkit?.messageHandlers?.drift;
  let an = false;
  const post = befehl => bruecke()?.postMessage('duell;' + JSON.stringify(befehl));
  // Die App sammelt, solange ein Aufruf läuft, und schickt den Rest gebündelt: hier wieder einzeln und in derselben Reihenfolge
  const empfang = ereignisse => {
    for (let e of Array.isArray(ereignisse) ? ereignisse : [ereignisse]) {
      if (typeof e === 'string') try { e = JSON.parse(e); } catch { continue; }
      if (e && typeof e.art === 'string') verteilen(abos, e);
    }
  };
  return {
    art: 'ios',
    start({ id, name = '', v = PROTOKOLL } = {}) {
      an = true; w.driftDuell = empfang;
      if (!bruecke()) return queueMicrotask(() => verteilen(abos, { art: 'fehler', text: 'App-Brücke fehlt' }));
      post({ art: 'start', id, name, v });             // gleiche id noch einmal: die App meldet nur ihren Zustand neu
    },
    verbinden(id) { if (an) post({ art: 'verbinden', id }); },
    senden(text) { if (an) post({ art: 'senden', text }); },
    trennen() { if (an) post({ art: 'trennen' }); },
    stop() {
      if (!an) return;
      an = false; post({ art: 'stop' });
      if (w.driftDuell === empfang) delete w.driftDuell;   // was danach noch kommt, ruft die App ins Leere (driftDuell?.())
    },
    bei: fn => abmelder(abos, fn)
  };
}

// ---------------------------------------------------------------- Browser: BroadcastChannel

// Ahmt Suche, Verbinden und Trennen der App zwischen Tabs (und in Node) nach. Alle Tabs desselben Ursprungs hören denselben Kanal,
// daher trägt jede Nachricht von und an; Daten gehen nur zwischen den zwei Verbundenen. Mehrere Tabs dürfen gleichzeitig suchen.
// Jede Sekunde „da“; wer 5 s nichts sagt, fällt aus der Liste, ein Verbundener dann mit getrennt 'zeit' (wie der TCP-Keepalive der App).
const ANSAGE_MS = 1000, ABLAUF_MS = 5000, RUF_FRIST_MS = 10000;
export function kanalTransport(kanal = 'drift-duell') {
  const abos = [], geraete = new Map();             // id → { id, name, v, zuletzt }
  let bc = null, ich = null, uhr = null, frist = null, gemeldet = '';
  let peer = null, ruft = null;                     // peer = { id, rolle } nach Annahme; ruft = id, solange der eigene Anruf läuft
  const jetzt = () => performance.now();
  const melde = (e, immer = false) => queueMicrotask(() => { if (bc || immer) verteilen(abos, e); });
  const post = m => { try { bc?.postMessage(m); } catch (x) { console.error(x); } };
  const liste = () => [...geraete.values()].sort(nachId).map(({ id, name, v }) => ({ id, name, v }));
  const listeMelden = (immer = false) => {
    const l = liste(), text = JSON.stringify(l);
    if (immer || text !== gemeldet) { gemeldet = text; melde({ art: 'geraete', liste: l }); }
  };
  const ansagen = typ => ich && post({ typ, id: ich.id, name: ich.name, v: ich.v });
  // Verbindung (oder eigenen Anruf) beenden; drüben kommt 'gegenseite' an, hier grund (ohne grund still, wie stop)
  const beenden = (grund, sagen) => {
    const anderer = peer?.id ?? ruft;
    if (!anderer) return;
    if (sagen) post({ typ: 'zu', von: ich.id, an: anderer });
    peer = null; ruft = null; clearTimeout(frist); frist = null;
    if (grund) melde({ art: 'getrennt', grund });
  };
  const sehen = (id, name, v) => {
    const g = geraete.get(id);
    if (g) { g.zuletzt = jetzt(); if (name !== undefined && (g.name !== name || g.v !== v)) { g.name = name; g.v = v; listeMelden(); } }
    else if (name !== undefined) { geraete.set(id, { id, name, v, zuletzt: jetzt() }); listeMelden(); }
  };
  const pruefen = () => {
    ansagen('da');
    const t = jetzt();
    for (const [id, g] of geraete) if (t - g.zuletzt > ABLAUF_MS) geraete.delete(id);
    listeMelden();
    if (peer && !geraete.has(peer.id)) beenden('zeit', true);
  };
  const empfang = ({ data: m }) => {
    if (!ich || !m || typeof m !== 'object' || typeof m.typ !== 'string') return;
    if (m.typ === 'da' || m.typ === 'wer') {
      if (m.id === ich.id || typeof m.id !== 'string') return;
      sehen(m.id, String(m.name ?? ''), m.v | 0);
      if (m.typ === 'wer') ansagen('da');           // Neuer Tab: sofort antworten, nicht erst nach einer Sekunde
      return;
    }
    if (m.typ === 'weg') {
      if (geraete.delete(m.id)) listeMelden();
      if (peer?.id === m.id || ruft === m.id) beenden('gegenseite', false);
      return;
    }
    if (m.an !== ich.id || typeof m.von !== 'string') return;      // alles Weitere ist adressiert
    sehen(m.von);
    switch (m.typ) {
      case 'ruf':                                   // schon verbunden oder selbst am Rufen: ablehnen (wie die App)
        if (peer || ruft) return post({ typ: 'nein', von: ich.id, an: m.von });
        peer = { id: m.von, rolle: 'antwort' };
        post({ typ: 'ja', von: ich.id, an: m.von });
        return melde({ art: 'verbunden', id: '', name: '', rolle: 'antwort' });
      case 'ja':
        if (ruft !== m.von) return post({ typ: 'zu', von: ich.id, an: m.von });   // zu spät, der Anruf ist schon aufgegeben
        ruft = null; clearTimeout(frist); frist = null; peer = { id: m.von, rolle: 'ruf' };
        return melde({ art: 'verbunden', id: m.von, name: geraete.get(m.von)?.name ?? '', rolle: 'ruf' });
      case 'nein':
        if (ruft === m.von) { ruft = null; clearTimeout(frist); frist = null; melde({ art: 'getrennt', grund: 'abgelehnt' }); }
        return;
      case 'daten':
        if (peer?.id === m.von && typeof m.text === 'string') melde({ art: 'daten', text: m.text });
        return;
      case 'zu':
        if (peer?.id === m.von || ruft === m.von) beenden('gegenseite', false);
    }
  };
  const t = {
    art: 'kanal',
    start({ id, name = '', v = PROTOKOLL } = {}) {
      if (!GUELTIG.test(String(id ?? ''))) return melde({ art: 'fehler', text: 'ungültige id' }, true);
      if (ich && id === ich.id) {                   // gleiche id: nur den Zustand neu melden, wie die App
        ich.name = name; ich.v = v; ansagen('da');
        melde({ art: 'bereit' }); listeMelden(true);
        if (peer) melde({ art: 'verbunden', id: peer.rolle === 'ruf' ? peer.id : '', name: peer.rolle === 'ruf' ? geraete.get(peer.id)?.name ?? '' : '', rolle: peer.rolle });
        return;
      }
      if (ich) { beenden('neustart', true); t.stop(); }
      if (typeof BroadcastChannel !== 'function') return melde({ art: 'fehler', text: 'BroadcastChannel fehlt' }, true);
      ich = { id, name, v }; geraete.clear(); gemeldet = '';
      bc = new BroadcastChannel(kanal); bc.onmessage = empfang;
      uhr = setInterval(pruefen, ANSAGE_MS);
      globalThis.addEventListener?.('pagehide', t.stop);   // Tab zu: die anderen erfahren es sofort
      ansagen('wer');
      melde({ art: 'bereit' }); listeMelden(true);
    },
    verbinden(id) {
      if (!ich) return;
      if ((peer?.rolle === 'ruf' && peer.id === id) || ruft === id) return;   // dorthin wird schon gewählt
      if (peer || ruft) beenden('ersetzt', true);
      if (!geraete.has(id)) return melde({ art: 'getrennt', grund: 'nicht gefunden' });
      ruft = id;
      post({ typ: 'ruf', von: ich.id, an: id });
      frist = setTimeout(() => { if (ruft === id) beenden('zeit', true); }, RUF_FRIST_MS);
    },
    senden(text) { if (ich && peer) post({ typ: 'daten', von: ich.id, an: peer.id, text: String(text) }); },
    trennen() { if (ich) beenden('trennen', true); },
    stop() {
      if (!ich) return;
      beenden(null, true); ansagen('weg');
      clearInterval(uhr); uhr = null;
      globalThis.removeEventListener?.('pagehide', t.stop);
      bc.onmessage = null; bc.close(); bc = null; ich = null; geraete.clear();
    },
    bei: fn => abmelder(abos, fn)
  };
  return t;
}

// ---------------------------------------------------------------- Prüfungen: zwei direkt verbundene Enden

// paarTransport({ verzugMs, plan, jetzt }) → [a, b]. verzugMs: Zahl oder (richtung 'ab'|'ba') → ms je Nachricht; die Reihenfolge bleibt wie bei TCP,
// eine Nachricht überholt nie eine früher abgeschickte. plan(fn, ms) und jetzt() ersetzen setTimeout und die Uhr (simulierte Zeit in den Prüfungen).
// Prüfhilfen je Ende: stumm = true verschluckt dessen Daten, ohne dass jemand es merkt (Funkloch); hintergrund() wirkt wie die App im Hintergrund
// (getrennt 'hintergrund', Dienst und Suche aus, bis wieder start kommt).
export function paarTransport({ verzugMs = 0, plan = (fn, ms) => setTimeout(fn, ms), jetzt = () => performance.now() } = {}) {
  const enden = [], frei = [-Infinity, -Infinity];  // frühester nächster Zustellzeitpunkt je Richtung (0: a → b, 1: b → a)
  const verzug = von => Math.max(0, +(typeof verzugMs === 'function' ? verzugMs(von === 0 ? 'ab' : 'ba') : verzugMs) || 0);
  // fn läuft beim anderen Ende nach dem Verzug der Richtung, nie vor einer früher abgeschickten Nachricht
  const zustellen = (von, fn) => { const t = Math.max(frei[von], jetzt() + verzug(von)); frei[von] = t; plan(fn, t - jetzt()); };
  const selbst = (e, ereignis, immer = false) => plan(() => (e.lebt || immer) && verteilen(e.abos, ereignis), 0);
  const liste = e => (e.lebt ? [{ id: e.id, name: e.name, v: e.v }] : []);
  // Ende e sagt seine Leitung auf; drüben kommt 'gegenseite' nach allem, was schon unterwegs ist
  const auflegen = (e, grund) => {
    const l = e.verb?.l, o = e.anderes;
    if (!l) return;
    e.verb = null;
    if (grund) selbst(e, { art: 'getrennt', grund });
    zustellen(e.i, () => { if (o.verb?.l === l) { o.verb = null; verteilen(o.abos, { art: 'getrennt', grund: 'gegenseite' }); } });
  };
  const listeDrueben = e => { const o = e.anderes, l = liste(e); if (o.lebt) zustellen(e.i, () => o.lebt && verteilen(o.abos, { art: 'geraete', liste: l })); };
  function ende(i) {
    const e = {
      art: 'paar', i, stumm: false, lebt: false, id: '', name: '', v: PROTOKOLL, abos: [], verb: null,   // verb = { l, rolle, offen }
      get anderes() { return enden[1 - i]; },
      start({ id, name = '', v = PROTOKOLL } = {}) {
        if (!GUELTIG.test(String(id ?? ''))) return selbst(e, { art: 'fehler', text: 'ungültige id' }, true);
        if (e.lebt && id === e.id) {
          e.name = name; e.v = v;
          selbst(e, { art: 'bereit' }); selbst(e, { art: 'geraete', liste: liste(e.anderes) });
          if (e.verb?.offen) selbst(e, { art: 'verbunden', id: e.verb.rolle === 'ruf' ? e.anderes.id : '', name: e.verb.rolle === 'ruf' ? e.anderes.name : '', rolle: e.verb.rolle });
          return listeDrueben(e);
        }
        if (e.lebt) { auflegen(e, 'neustart'); e.lebt = false; listeDrueben(e); }   // andere id: neu anfangen, wie die App
        Object.assign(e, { lebt: true, id, name, v });
        selbst(e, { art: 'bereit' }); selbst(e, { art: 'geraete', liste: liste(e.anderes) });
        listeDrueben(e);
      },
      verbinden(id) {
        if (!e.lebt) return;
        const o = e.anderes;
        if (e.verb?.rolle === 'ruf' && o.id === id) return;
        if (e.verb) auflegen(e, 'ersetzt');
        if (!o.lebt || o.id !== id) return selbst(e, { art: 'getrennt', grund: 'nicht gefunden' });
        const l = {};
        e.verb = { l, rolle: 'ruf', offen: false };
        zustellen(i, () => {                         // Anruf kommt drüben an
          if (e.verb?.l !== l) return;
          if (!o.lebt) return zustellen(1 - i, () => { if (e.verb?.l === l) { e.verb = null; verteilen(e.abos, { art: 'getrennt', grund: 'nicht erreichbar' }); } });
          if (o.verb) return zustellen(1 - i, () => { if (e.verb?.l === l) { e.verb = null; verteilen(e.abos, { art: 'getrennt', grund: 'abgelehnt' }); } });
          o.verb = { l, rolle: 'antwort', offen: true };
          // Die Annahme zuerst auf den Weg bringen: was drüben gleich nach verbunden gesendet wird, kommt erst danach an (in der App beginnt das Lesen erst nach bereit)
          zustellen(1 - i, () => {                   // Annahme kommt beim Rufer an
            if (e.verb?.l !== l) return;
            e.verb.offen = true;
            verteilen(e.abos, { art: 'verbunden', id: o.id, name: o.name, rolle: 'ruf' });
          });
          verteilen(o.abos, { art: 'verbunden', id: '', name: '', rolle: 'antwort' });
        });
      },
      senden(text) {
        const l = e.verb?.offen && e.verb.l, o = e.anderes;
        if (!l || e.stumm) return;
        text = String(text);
        zustellen(i, () => { if (o.verb?.l === l) verteilen(o.abos, { art: 'daten', text }); });
      },
      trennen() { if (e.lebt) auflegen(e, 'trennen'); },
      stop() {
        if (!e.lebt) return;
        auflegen(e, null); e.lebt = false; listeDrueben(e);   // drüben: getrennt 'gegenseite', dann leere Liste
      },
      hintergrund() {
        if (!e.lebt) return;
        auflegen(e, null); e.lebt = false; listeDrueben(e);
        selbst(e, { art: 'getrennt', grund: 'hintergrund' }, true);
      },
      bei: fn => abmelder(e.abos, fn)
    };
    return e;
  }
  enden.push(ende(0), ende(1));
  return enden;
}

// ---------------------------------------------------------------- Auswahl

// In der App (web/local.js setzt driftApp, WebKit liefert die Brücke) über das iPhone, sonst zwischen Tabs
export function passenderTransport() {
  return globalThis.driftApp && globalThis.webkit?.messageHandlers?.drift ? iosTransport() : kanalTransport();
}
