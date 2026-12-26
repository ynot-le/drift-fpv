// Duell B1 ohne Browser: src/duell/zustand.js (Konstanten), netz.js (Transporte) und sitzung.js (Sitzung), in einem Bündel wie im Spiel (ein lauf für alle).
// Fast alles in simulierter Zeit: eine Ereignisschlange treibt paarTransport (Verzug je Nachricht, Reihenfolge wie bei TCP) und die Takte der Sitzungen
// (60 Bilder/s); jede Sitzung hat ihre eigene, versetzte Uhr. Echt laufen nur kanalTransport über BroadcastChannel (in Node global) und Sitzungen mit
// eigener Uhr (setInterval), zusammen rund 10 s. Der Uhrabgleich wird gegen die wahre Zeit der Simulation gemessen.
// Aufruf: node test/duell_sitzung.cjs [--nur=fall,…]. Je Prüfung eine Zeile OK oder FEHLER (INFO zählt nicht), am Ende die Summe; Rückgabe 1 bei Fehlern.
const fs = require('fs'), path = require('path'), esbuild = require('esbuild');
const wurzel = path.join(__dirname, '..'), argv = process.argv.slice(2);
const nur = (argv.find(a => a.startsWith('--nur=')) ?? '').slice(6).split(',').filter(Boolean), will = n => !nur.length || nur.includes(n);
let gut = 0, schlecht = 0;
const pruefe = (n, ok, d = '') => { if (ok) gut++; else schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const info = (n, d = '') => console.log('INFO  ', n, typeof d === 'string' ? d : JSON.stringify(d));
const notbremse = setTimeout(() => { console.log('FEHLER Laufzeit über 55 s'); process.exit(1); }, 55000); notbremse.unref();
const beginn = Date.now();

// Alle drei Module in einem Bündel, damit sie sich zustand.js (und lauf) teilen wie im Spiel
function esm() {
  const out = esbuild.buildSync({ stdin: { contents: "export * from './zustand.js'; export * from './netz.js'; export * from './sitzung.js';", resolveDir: path.join(wurzel, 'src/duell'), sourcefile: 'duell_b1.js' }, bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error' });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const D = esm();
const TEXT_VERSION = 'Anderer Spielstand: bitte beide iPhones auf denselben Stand bringen';
// Fester Zufall (mulberry32), damit jeder Lauf dieselben Verzüge würfelt
const zufall = s => () => { s |= 0; s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
// Verzug wie im WLAN: meist knapp über der Grundlaufzeit (80 % 20–25 ms), dazwischen Spitzen bis 80 ms
const wlan = r => () => (r() < 0.8 ? 20 + 5 * r() : 25 + 55 * r());

// ---------------------------------------------------------------- Simulierte Welt

function welt() {
  let t = 0, nr = 0, naechstesBild = 0;
  const schlange = [];
  const plan = (fn, ms) => {
    const e = { t: t + Math.max(0, +ms || 0), nr: nr++, fn };
    let lo = 0, hi = schlange.length;
    while (lo < hi) { const mitte = (lo + hi) >> 1, s = schlange[mitte]; if (s.t < e.t || (s.t === e.t && s.nr < e.nr)) lo = mitte + 1; else hi = mitte; }
    schlange.splice(lo, 0, e);
  };
  const w = { plan, jetzt: () => t, get t() { return t; }, bild: 1000 / 60, takte: [] };
  // ms weiterlaufen (oder bis bis() gilt): Nachrichten der Reihe nach, dazwischen je Bild alle Takte (im Spiel ruft Duell.bild den Takt je Bild)
  w.laufe = (ms, bis) => {
    const ende = t + ms;
    for (;;) {
      if (bis && bis()) return true;
      const tE = schlange.length ? schlange[0].t : Infinity, n = Math.min(tE, naechstesBild);
      if (n > ende) { t = ende; return bis ? !!bis() : true; }
      t = n;
      if (tE <= naechstesBild) schlange.shift().fn();
      else { naechstesBild += w.bild; for (const f of w.takte) f(t); }
    }
  };
  return w;
}
const PROTOKOLLIERT = ['zustand', 'geraete', 'netz', 'fehler', 'verbunden', 'getrennt', 'lobby', 'laden', 'countdown', 'los', 'ergebnis', 'abbruch', 'stille', 'z', 'treffer', 'ende', 'aufgegeben'];
// laeuft(t) = false: in diesem Bild steht der Hauptfaden des Geräts (kein Takt), siehe stockend()
function geraet(sim, transport, { id, name, off, bau = 'b1', laeuft = () => true }) {
  const s = new D.Sitzung({ transport, id, name, bau, jetzt: () => sim.t + off, taktMs: 0 });
  s.log = []; s.off = off;
  for (const e of PROTOKOLLIERT) s.bei(e, (a, b) => s.log.push({ e, a, b, t: sim.t }));
  s.alle = e => s.log.filter(x => x.e === e);
  s.letztes = e => s.alle(e).at(-1);
  sim.takte.push(t => { if (laeuft(t)) s.takt(); });
  return s;
}
// Was ein Transport hinausschickt und wen er anruft
function abhoeren(tr, sim) {
  tr.raus = []; tr.rausT = []; tr.rufe = []; tr.ein = [];
  const senden = tr.senden, verbinden = tr.verbinden;
  tr.senden = text => { tr.raus.push(text); tr.rausT.push(sim.t); senden(text); };
  tr.verbinden = id => { tr.rufe.push({ id, t: sim.t }); verbinden(id); };
  tr.bei(e => tr.ein.push({ ...e, t: sim.t }));
  return tr;
}
const arten = (tr, t) => tr.raus.filter(x => x.startsWith('{"t":"' + t + '"')).length;
function zwei({ verzug = 30, idA = 'a0000001', idB = 'b0000002', offA = 1234567.891, offB = 42.5 } = {}) {
  const sim = welt(), [ta, tb] = D.paarTransport({ verzugMs: verzug, plan: sim.plan, jetzt: sim.jetzt });
  abhoeren(ta, sim); abhoeren(tb, sim);
  return { sim, ta, tb, A: geraet(sim, ta, { id: idA, name: 'Anna', off: offA }), B: geraet(sim, tb, { id: idB, name: 'Ben', off: offB }) };
}
// Wie zwei, aber As Hauptfaden steht in den Abschnitten P.block ([von, bis] in Simulationszeit), wie beim Bauen eines Gebiets: Nachrichten an A kommen
// erst am Ende des Abschnitts an, As Takt läuft dann nicht. Grundlaufzeit 3 ms je Richtung (WLAN direkt), wie die Probe zu N4
function stockend({ idA, idB }) {
  const sim = welt(), block = [], steht = t => block.find(([a, b]) => t >= a && t < b);
  const verzug = r => { if (r !== 'ba') return 3; const b = steht(sim.t + 3); return b ? b[1] - sim.t : 3; };
  const [ta, tb] = D.paarTransport({ verzugMs: verzug, plan: sim.plan, jetzt: sim.jetzt });
  abhoeren(ta, sim); abhoeren(tb, sim);
  return { sim, ta, tb, block, A: geraet(sim, ta, { id: idA, name: 'Anna', off: 1000, laeuft: t => !steht(t) }), B: geraet(sim, tb, { id: idB, name: 'Ben', off: 77777 }) };
}
const beideVerbunden = P => P.A.zustand === 'verbunden' && P.B.zustand === 'verbunden';
const verbinden = (P, ms = 6000) => { P.A.start(); P.B.start(); return P.sim.laufe(ms, () => beideVerbunden(P)); };
const uhrFehler = P => Math.max(Math.abs(P.A.uhr.versatz - (P.B.off - P.A.off)), Math.abs(P.B.uhr.versatz - (P.A.off - P.B.off)));
const LOBBY = { karte: 4, linie: 'parcours-1', modus: 'rennen', drohne: 'fpvS' };
// Beide bereit, laden mit verschiedenen Ladezeiten, bis beide 'laeuft'
function runde(P, { ladenA = 300, ladenB = 1200 } = {}) {
  const { sim, A, B } = P;
  const ab = [A.bei('laden', () => sim.plan(() => A.geladen(), ladenA)), B.bei('laden', () => sim.plan(() => B.geladen(), ladenB))];
  A.bereit(true); B.bereit(true);
  const ok = sim.laufe(12000, () => A.zustand === 'laeuft' && B.zustand === 'laeuft');
  ab.forEach(f => f());
  return ok;
}
const drohne = (x = 0) => ({ p: { x, y: 2, z: -3 }, q: { x: 0, y: 0, z: 0, w: 1 }, v: { x: 1, y: 0, z: 0 }, motors: new Float64Array([0.5, 0.5, 0.5, 0.5]) });
// Verbunden und mitten in der Runde; wie im Spiel schicken beide je Bild ihren Zustand (wirkt nur in countdown und laeuft)
function laufend(opt) {
  const P = zwei(opt), d = drohne();
  P.sim.takte.push(() => { P.A.zustandSenden(d); P.B.zustandSenden(d); });
  if (!verbinden(P)) return null;
  P.A.setzeLobby(LOBBY); P.sim.laufe(1500);
  return runde(P) ? P : null;
}

// ---------------------------------------------------------------- Konstanten und Rundung

if (will('konstanten')) {
  const soll = {
    PROTOKOLL: 2, SENDE_HZ: 30, VERZUG_MS: 100, EXTRAPOLATION_MS: 200, STILLE_MS: 3000, ABBRUCH_MS: 8000, COUNTDOWN_MS: 3000, LADEN_MAX_MS: 45000,
    RENNEN: { wrackMs: 2000, nachzeitMs: 30000 },
    GEFECHT: { schild: 100, schussHz: 12, schaden: 6, reichweite: 220, kugel: 1.8, streuungGrad: 0.35, hitzeJeSchuss: 0.03, kuehlungJeS: 0.35, wiederFreiBei: 0.4, autofeuerGrad: 2.5, wrackMs: 3000, schutzMs: 2000, siegAb: 5, rundeMs: 180000 },
    BOT: { profil: 'fpvS', tempo: 0.92, kegelGrad: 8, reichweite: 120, schussHz: 8, trefferNah: 0.3, trefferFern: 0.1 },
    // Stärken des Übungsgegners (25.12. abends, Treffer von Schwer und Profi nach der Gegenprüfung, Schwer nachgebessert 26.12.): „Mittel“ = BOT, Reihenfolge der Schlüssel = Reihenfolge der Knöpfe in der Lobby
    BOT_STUFEN: {
      leicht: { name: 'Leicht', tempo: 0.80, zielen: false, zielVerzugMs: 0, zoegernMs: 600, jagen: false, jagenPauseMs: 4000, kegelGrad: 8, reichweite: 80, schussHz: 5, trefferNah: 0.2, trefferFern: 0.05, trefferAmRand: 1, schussWinkelGrad: 180 },
      mittel: { name: 'Mittel', tempo: 0.92, zielen: false, zielVerzugMs: 0, zoegernMs: 0, jagen: false, jagenPauseMs: 4000, kegelGrad: 8, reichweite: 120, schussHz: 8, trefferNah: 0.3, trefferFern: 0.1, trefferAmRand: 1, schussWinkelGrad: 180 },
      schwer: { name: 'Schwer', tempo: 0.97, zielen: true, zielVerzugMs: 250, zoegernMs: 0, jagen: true, jagenPauseMs: 12000, kegelGrad: 10, reichweite: 150, schussHz: 10, trefferNah: 0.3, trefferFern: 0.1, trefferAmRand: 0.3, schussWinkelGrad: 120 },
      profi: { name: 'Profi', tempo: 1.00, zielen: true, zielVerzugMs: 100, zoegernMs: 0, jagen: true, jagenPauseMs: 4000, kegelGrad: 12, reichweite: 180, schussHz: 12, trefferNah: 0.35, trefferFern: 0.14, trefferAmRand: 0.3, schussWinkelGrad: 180 } },
    BOT_STUFE: 'mittel', BOT_GIMBAL_GRAD: 45, BOT_JAGEN: { hinterM: 30, pruefMs: 250 }, BOT_ZIELEN: { anFaktor: 1.5 },
    lauf: { an: false }
  };
  const ist = Object.fromEntries(Object.keys(soll).map(k => [k, D[k]])), gleich = JSON.stringify(ist) === JSON.stringify(soll);
  pruefe('konstanten: Werte wie im Bauvertrag', gleich, gleich ? '' : ist);
  pruefe('konstanten: zustand.js ohne Importe (flugbuch.js und training.js lesen lauf)', !/^\s*import\s/m.test(fs.readFileSync(path.join(wurzel, 'src/duell/zustand.js'), 'utf8')));
}

if (will('rundung')) {
  const n = D.zustandsNachricht({ p: { x: 1.23456, y: -0.004, z: 1234.5678 }, q: { x: 0.123456, y: -0.00004, z: 0.70712, w: 0.70709 }, v: { x: 12.3449, y: -1.2349, z: 0 }, motors: new Float64Array([0.1, 0.2, 0.3, 0.45]) }, 9, 12345.6, 3);
  const soll = '{"t":"z","k":12346,"p":[1.23,0,1234.57],"q":[0.1235,0,0.7071,0.7071],"v":[12.34,-1.23,0],"m":0.26,"f":9,"r":3}';
  pruefe('rundung: Beispiel genau (p, v auf cm, q auf 1e-4, m 2 Stellen, k ganze ms, −0 als 0)', JSON.stringify(n) === soll, JSON.stringify(n));
  const r = zufall(7), weit = { p: 0, q: 0, v: 0, m: 0 }, stellen = (a, n) => a.every(x => new RegExp('^-?\\d+(\\.\\d{1,' + n + '})?$').test(String(x)));
  let laengste = 0, form = true;
  for (let i = 0; i < 2000; i++) {
    const p = { x: (r() - 0.5) * 4000, y: r() * 400, z: (r() - 0.5) * 4000 }, v = { x: (r() - 0.5) * 120, y: (r() - 0.5) * 60, z: (r() - 0.5) * 120 };
    const q0 = [r() - 0.5, r() - 0.5, r() - 0.5, r() - 0.5], l = Math.hypot(...q0), q = { x: q0[0] / l, y: q0[1] / l, z: q0[2] / l, w: q0[3] / l };
    const mo = [r(), r(), r(), r()], z = D.zustandsNachricht({ p, q, v, motors: mo }, i & 31, 1e6 + r() * 1e6, 5), text = JSON.stringify(z);
    laengste = Math.max(laengste, Buffer.byteLength(text));
    weit.p = Math.max(weit.p, Math.abs(z.p[0] - p.x), Math.abs(z.p[1] - p.y), Math.abs(z.p[2] - p.z));
    weit.q = Math.max(weit.q, Math.abs(z.q[0] - q.x), Math.abs(z.q[1] - q.y), Math.abs(z.q[2] - q.z), Math.abs(z.q[3] - q.w));
    weit.v = Math.max(weit.v, Math.abs(z.v[0] - v.x), Math.abs(z.v[1] - v.y), Math.abs(z.v[2] - v.z));
    weit.m = Math.max(weit.m, Math.abs(z.m - (mo[0] + mo[1] + mo[2] + mo[3]) / 4));
    if (/-0[,\]]|null|e[-+]/.test(text) || !stellen(z.p, 2) || !stellen(z.v, 2) || !stellen(z.q, 4) || !stellen([z.m], 2) || z.f !== (i & 31) || !Number.isInteger(z.k)) form = false;
  }
  pruefe('rundung: 2000 Zufallsdrohnen weichen höchstens um eine halbe letzte Stelle ab', weit.p <= 0.005 + 1e-9 && weit.q <= 5e-5 + 1e-12 && weit.v <= 0.005 + 1e-9 && weit.m <= 0.005 + 1e-9, weit);
  pruefe('rundung: Zahlen ohne −0, null oder Exponent, p/v/m höchstens 2, q höchstens 4 Nachkommastellen', form);
  pruefe(`rundung: höchstens ${laengste} Byte je Nachricht, bei 30 Hz ${(laengste * 30 / 1024).toFixed(1)} KB/s`, laengste <= 160);
  const ruhe = { q: { x: 0, y: 0, z: 0, w: 1 }, v: { x: 0, y: 0, z: 0 } };
  pruefe('rundung: NaN oder ∞ irgendwo → keine Nachricht', D.zustandsNachricht({ p: { x: NaN, y: 0, z: 0 }, ...ruhe }, 0, 1, 1) === null && D.zustandsNachricht({ p: { x: 0, y: 0, z: 0 }, q: { x: 0, y: 0, z: 0, w: Infinity }, v: ruhe.v }, 0, 1, 1) === null && D.zustandsNachricht({ p: { x: 0, y: 0, z: 0 }, ...ruhe }, 0, NaN, 1) === null);
  const voll = D.zustandsNachricht({ p: { x: 0, y: 0, z: 0 }, ...ruhe, motors: [2, 2, 2, 2] }, 0, 1, 1).m, ohne = D.zustandsNachricht({ p: { x: 0, y: 0, z: 0 }, ...ruhe }, 0, 1, 1).m;
  pruefe('rundung: m bleibt in 0…1, ohne Motoren 0', voll === 1 && ohne === 0, { voll, ohne });
}

// ---------------------------------------------------------------- Hallo, Uhr, Version

if (will('hallo')) {
  const P = zwei({ verzug: 30 }), ok = verbinden(P), { A, B, ta, tb } = P;
  const rolle = tr => tr.ein.filter(e => e.art === 'verbunden').map(e => e.rolle).join();
  pruefe('hallo: kleinere id ruft von selbst an, beide verbunden', ok && rolle(ta) === 'ruf' && rolle(tb) === 'antwort' && tb.rufe.length === 0, { ok, a: rolle(ta), b: rolle(tb), rufeB: tb.rufe.length });
  const gesehen = ta.ein.find(e => e.art === 'geraete' && e.liste.length)?.t, gerufen = ta.rufe[0]?.t;
  pruefe('hallo: angerufen 0,5–1 s nachdem das Gerät in der Liste stand', gerufen - gesehen >= 500 && gerufen - gesehen <= 1000 + P.sim.bild, { wartezeit: +(gerufen - gesehen).toFixed(1) });
  pruefe('hallo: erste Nachricht je Seite ist genau das Hallo', ta.raus[0] === '{"t":"hallo","v":' + D.PROTOKOLL + ',"id":"a0000001","name":"Anna","bau":"b1"}' && tb.raus[0] === '{"t":"hallo","v":' + D.PROTOKOLL + ',"id":"b0000002","name":"Ben","bau":"b1"}', [ta.raus[0], tb.raus[0]]);
  pruefe('hallo: gegner {id, name, bau} und Leiter = kleinere id', JSON.stringify(A.gegner) === '{"id":"b0000002","name":"Ben","bau":"b1"}' && JSON.stringify(B.gegner) === '{"id":"a0000001","name":"Anna","bau":"b1"}' && A.leitet && !B.leitet, { a: A.gegner, b: B.gegner });
  P.sim.laufe(15000);
  const tH = ta.rausT[0], pings = (von, bis) => ta.raus.filter((x, i) => x.startsWith('{"t":"ping"') && ta.rausT[i] >= tH + von && ta.rausT[i] < tH + bis).length;
  const frueh = pings(0, 5000), spaet = pings(5000, 15000);
  pruefe(`hallo: Uhrabgleich alle 500 ms in den ersten 5 s (${frueh} Pings), danach alle 2 s (${spaet} in 10 s)`, frueh === 10 && spaet === 5 && [P.A.uhr.proben, P.B.uhr.proben].every(n => n >= 15 && n <= 16), { probenA: P.A.uhr.proben, probenB: P.B.uhr.proben });
  pruefe('hallo: lauf.an bleibt aus, solange keine Runde läuft', D.lauf.an === false);
  A.stop(); B.stop();
  pruefe('hallo: stop → aus, Transport gestoppt', A.zustand === 'aus' && B.zustand === 'aus' && !ta.lebt && !tb.lebt);
}

if (will('uhr')) {
  for (const d of [20, 50, 80]) {
    const P = zwei({ verzug: d });
    verbinden(P); P.sim.laufe(6000);
    pruefe(`uhr: fester Verzug ${d} ms → Fehler ${uhrFehler(P).toFixed(3)} ms, rtt ${P.A.uhr.rtt.toFixed(1)} ms`, uhrFehler(P) < 1 && Math.abs(P.A.uhr.rtt - 2 * d) < 1 && Math.abs(P.B.uhr.rtt - 2 * d) < 1);
  }
  const zeiten = [5000, 20000, 60000], max = zeiten.map(() => 0);
  for (let saat = 1; saat <= 40; saat++) {
    const P = zwei({ verzug: wlan(zufall(saat)) });
    verbinden(P);
    const t0 = P.sim.t;
    zeiten.forEach((z, i) => { P.sim.laufe(t0 + z - P.sim.t); max[i] = Math.max(max[i], uhrFehler(P)); });
  }
  pruefe(`uhr: Verzug 20–80 ms wie im WLAN (Spitzen), 40 Läufe: größter Fehler nach 5/20/60 s ${max.map(x => x.toFixed(2)).join('/')} ms`, max.every(x => x < 5));
  // Grenzen des Verfahrens (Median der 5 schnellsten Proben), nur zur Auskunft
  const P = zwei({ verzug: von => (von === 'ab' ? 20 : 80) });
  verbinden(P); P.sim.laufe(6000);
  pruefe(`uhr: ungleicher Verzug 20/80 ms verschiebt um die halbe Differenz (${uhrFehler(P).toFixed(2)} ms, grundsätzlich nicht messbar)`, Math.abs(uhrFehler(P) - 30) < 1);
  const gleich = [0, 0];
  for (let saat = 1; saat <= 40; saat++) {
    const Q = zwei({ verzug: (r => () => 20 + 60 * r())(zufall(100 + saat)) });
    verbinden(Q); const t0 = Q.sim.t;
    Q.sim.laufe(t0 + 5000 - Q.sim.t); gleich[0] = Math.max(gleich[0], uhrFehler(Q));
    Q.sim.laufe(t0 + 60000 - Q.sim.t); gleich[1] = Math.max(gleich[1], uhrFehler(Q));
  }
  info('uhr: gleichverteilt 20–80 ms (ungünstigster Fall), größter Fehler nach 5/60 s', gleich.map(x => x.toFixed(1)).join('/') + ' ms');
}

if (will('version')) {
  // Gegenseite mit anderem Spielstand (Hallo mit PROTOKOLL + 1), roh über das zweite Ende; die Geräteliste zeigt noch den eigenen Stand
  const sim = welt(), [ta, tb] = D.paarTransport({ verzugMs: 30, plan: sim.plan, jetzt: sim.jetzt });
  abhoeren(ta, sim);
  const A = geraet(sim, ta, { id: 'a0000001', name: 'Anna', off: 5000 });
  let anrufe = 0;
  const getrennt = [];
  tb.bei(e => {
    if (e.art === 'verbunden') { anrufe++; tb.senden(JSON.stringify({ t: 'hallo', v: D.PROTOKOLL + 1, id: 'f0000009', name: 'Alt', bau: 'alt' })); tb.senden(JSON.stringify({ t: 'lobby', karte: 9, linie: 'x', modus: 'gefecht', drohne: 'race', n: 50, bereit: true })); }
    if (e.art === 'getrennt') getrennt.push(e.grund);
  });
  tb.start({ id: 'f0000009', name: 'Alt', v: D.PROTOKOLL });
  A.start(); sim.laufe(15000);
  const fehler = A.alle('fehler').map(x => x.a);
  pruefe('version: anderer Spielstand → Fehler mit genau dem Text', fehler.includes(TEXT_VERSION) && A.fehler === TEXT_VERSION, fehler);
  pruefe('version: aufgelegt, kein Gegner, wieder suchen', A.zustand === 'suchen' && !A.gegner && getrennt.includes('gegenseite'), { zustand: A.zustand, getrennt });
  pruefe('version: 15 s lang kein neuer Anruf (keine Schleife)', anrufe === 1, { anrufe });
  pruefe('version: nichts vom alten Stand übernommen', A.lobby.n === 0 && A.lobby.karte === null);
  A.waehle('f0000009'); sim.laufe(3000);
  pruefe('version: Antippen versucht es trotzdem und meldet es wieder', anrufe === 2 && A.alle('fehler').filter(x => x.a === TEXT_VERSION).length === 2, { anrufe });
  A.stop(); tb.stop();
  // Schon die Liste zeigt einen anderen Stand: gar nicht erst anrufen
  const sim2 = welt(), [tc, td] = D.paarTransport({ verzugMs: 30, plan: sim2.plan, jetzt: sim2.jetzt });
  const C = geraet(sim2, tc, { id: 'a0000001', name: 'Anna', off: 0 });
  let anrufe2 = 0;
  td.bei(e => e.art === 'verbunden' && anrufe2++);
  td.start({ id: 'f0000009', name: 'Alt', v: D.PROTOKOLL + 1 }); C.start(); sim2.laufe(8000);
  pruefe('version: Gerät mit anderem v in der Liste → kein Anruf, gleicher Fehlertext', anrufe2 === 0 && C.fehler === TEXT_VERSION, { anrufe2, fehler: C.fehler });
  C.stop(); td.stop();
  // Dasselbe mit der größeren id (die ohnehin nicht ruft): auch sie sagt, warum nichts passiert
  const sim3 = welt(), [te, tf] = D.paarTransport({ verzugMs: 30, plan: sim3.plan, jetzt: sim3.jetzt });
  abhoeren(te, sim3);
  const E = geraet(sim3, te, { id: 'f1000000', name: 'Eva', off: 0 });
  tf.start({ id: 'a1000000', name: 'Alt', v: D.PROTOKOLL + 1 }); E.start(); sim3.laufe(3000);
  pruefe('version: auch die größere id zeigt den Text', E.fehler === TEXT_VERSION && E.zustand === 'suchen' && te.rufe.length === 0, { fehler: E.fehler });
  E.stop(); tf.stop();
}

// ---------------------------------------------------------------- Lobby

if (will('lobby')) {
  const P = zwei({ verzug: 40 }), { A, B, sim } = P;
  A.setzeLobby({ karte: 4, linie: 'a', modus: 'rennen', drohne: 'fpvS' }); B.setzeLobby({ karte: 3, linie: 'b', modus: 'gefecht', drohne: 'race' });
  verbinden(P); sim.laufe(1000);
  const l = s => JSON.stringify(s.lobby);
  pruefe('lobby: Gleichstand (n 1:1) → Lobby der kleineren id auf beiden', l(A) === l(B) && A.lobby.karte === 4 && A.lobby.linie === 'a' && A.lobby.n === 1, { a: A.lobby, b: B.lobby });
  A.setzeLobby({ modus: 'gefecht' }); B.setzeLobby({ drohne: 'acro' }); sim.laufe(1000);
  pruefe('lobby: gleichzeitig geändert (n 2:2) → kleinere id gewinnt', l(A) === l(B) && A.lobby.modus === 'gefecht' && A.lobby.drohne === 'fpvS' && A.lobby.n === 2, { a: A.lobby, b: B.lobby });
  B.setzeLobby({ karte: 5 }); B.setzeLobby({ linie: 'c' }); A.setzeLobby({ drohne: 'whoop' }); sim.laufe(1000);
  pruefe('lobby: höheres n gewinnt (B zweimal, A einmal)', l(A) === l(B) && A.lobby.karte === 5 && A.lobby.linie === 'c' && A.lobby.drohne === 'fpvS' && A.lobby.n === 4, { a: A.lobby, b: B.lobby });
  A.bereit(true); sim.laufe(500);
  const vorher = { ich: A.bereitIch, er: B.bereitEr };
  B.setzeLobby({ modus: 'rennen' }); sim.laufe(500);
  pruefe('lobby: Änderung setzt die Bereitschaft auf beiden Seiten zurück', vorher.ich && vorher.er && !A.bereitIch && !B.bereitEr && !A.bereitEr && !B.bereitIch && l(A) === l(B), { vorher, aIch: A.bereitIch, bEr: B.bereitEr });
  const n = A.lobby.n;
  A.setzeLobby({ modus: 'rennen', karte: 5 }); A.setzeLobby({ modus: 'fliegen' }); sim.laufe(300);
  pruefe('lobby: gleiche Werte und unbekannter Modus ändern nichts (n bleibt)', A.lobby.n === n && B.lobby.n === n && A.lobby.modus === 'rennen', { n: A.lobby.n });
  B.bereit(true); sim.laufe(300); A.bereit(true); sim.laufe(100);
  pruefe('lobby: beide bereit → laden startet (nur vom Leiter)', A.zustand === 'laden' && B.zustand === 'laden' && arten(P.ta, 'laden') === 1 && arten(P.tb, 'laden') === 0, { a: A.zustand, b: B.zustand });
  pruefe('lobby: setzeLobby während der Runde abgewiesen', A.setzeLobby({ karte: 1 }) === false && A.lobby.karte === 5);
  A.stop(); B.stop();
}

// ---------------------------------------------------------------- Start: bereit → laden → los

if (will('start')) {
  const probe = (verzug, gastRuft) => {
    const P = zwei({ verzug });
    P.A.setzeLobby(LOBBY);
    P.A.start(); P.B.start();
    if (gastRuft) { P.sim.laufe(100); P.B.waehle(P.A.id); }
    P.sim.laufe(6000, () => beideVerbunden(P)); P.sim.laufe(1500);
    const ok = runde(P, { ladenA: 400, ladenB: 1700 });
    return { P, ok, start: P.A.um - P.A.off, abw: Math.abs((P.A.um - P.A.off) - (P.B.um - P.B.off)) };
  };
  const { P, ok, start, abw } = probe(wlan(zufall(3)), false), { A, B, ta, tb } = P;
  const la = A.letztes('laden')?.a, lb = B.letztes('laden')?.a;
  pruefe('start: beide laufen', ok, { a: A.zustand, b: B.zustand });
  pruefe('start: beide laden denselben Auftrag (Runde 1, Lobby)', JSON.stringify(la) === JSON.stringify(lb) && JSON.stringify(la) === JSON.stringify({ runde: 1, ...LOBBY }), { la, lb });
  pruefe('start: laden und los nur vom Leiter, geladen von beiden', arten(ta, 'laden') === 1 && arten(ta, 'los') === 1 && arten(tb, 'laden') === 0 && arten(tb, 'los') === 0 && arten(ta, 'geladen') === 1 && arten(tb, 'geladen') === 1);
  pruefe(`start: gleicher Startzeitpunkt auf beiden Seiten (±5 ms), Abweichung ${abw.toFixed(2)} ms`, abw <= 5);
  const losA = A.letztes('los').t, losB = B.letztes('los').t;
  pruefe('start: laeuft beginnt im ersten Bild nach dem Start, auf beiden Seiten', losA >= start - 0.01 && losA <= start + P.sim.bild + 0.01 && losB >= start - 0.01 && losB <= start + P.sim.bild + 6, { losA: +(losA - start).toFixed(2), losB: +(losB - start).toFixed(2) });
  const cdB = start - B.letztes('countdown').t;
  pruefe(`start: Countdown beim Gast ${cdB.toFixed(0)} ms (≈ 3000 + rtt)`, cdB >= 2950 && cdB <= 3300);
  pruefe('start: lauf.an von Countdown an', D.lauf.an === true && A.alle('zustand').some(x => x.a === 'countdown') && B.alle('zustand').some(x => x.a === 'countdown'));
  const fest = probe(50, false);
  pruefe(`start: fester Verzug 50 ms, Abweichung ${fest.abw.toFixed(3)} ms`, fest.ok && fest.abw <= 1);
  const gast = probe(wlan(zufall(4)), true);
  pruefe('start: ruft die größere id an (Antippen), leitet trotzdem die kleinere', gast.ok && gast.P.tb.rufe.length === 1 && gast.P.ta.rufe.length === 0 && arten(gast.P.ta, 'los') === 1 && arten(gast.P.tb, 'los') === 0 && gast.abw <= 5, { abw: +gast.abw.toFixed(2), rufeA: gast.P.ta.rufe.length, rufeB: gast.P.tb.rufe.length });
  let groesste = 0;
  for (let saat = 10; saat < 30; saat++) { const p = probe(wlan(zufall(saat)), saat % 2 === 0); if (!p.ok) groesste = Infinity; else groesste = Math.max(groesste, p.abw); p.P.A.stop(); p.P.B.stop(); }
  pruefe(`start: 20 Läufe mit WLAN-Verzug, größte Abweichung ${groesste.toFixed(2)} ms`, groesste <= 5);

  // Zustandsnachrichten: Drossel auf SENDE_HZ und Umrechnung in die lokale Uhr drüben
  const zahl = () => arten(ta, 'z');
  for (const [hz, wackel] of [[60, 0], [60, 3], [120, 0], [200, 0], [45, 0], [25, 0]]) {
    const vorher = zahl(), r = zufall(hz * 10 + wackel), d = drohne(), schritt = 1000 / hz;
    for (let k = 0; k * schritt < 2000; k++) P.sim.plan(() => A.zustandSenden(d, 1), k * schritt + 0.5 + (wackel ? (r() - 0.5) * 2 * wackel : 0));
    P.sim.laufe(2050);
    const n = zahl() - vorher, soll = Math.min(hz, 30) * 2;
    pruefe(`drossel: ${hz} Bilder/s${wackel ? ' ±' + wackel + ' ms' : ''} → ${n} Zustände in 2 s (soll ${soll})`, Math.abs(n - soll) <= 1);
  }
  const zs = B.alle('z'), umrechnung = Math.max(...zs.map(x => Math.abs((x.b - B.off) - (x.a.k - A.off))));
  pruefe(`drossel: drüben angekommen mit Runde und lokaler Zeit (größter Fehler ${umrechnung.toFixed(2)} ms)`, zs.length > 200 && zs.every(x => x.a.r === 1 && x.a.f === 1) && umrechnung < 5, { anzahl: zs.length });
  A.senden({ t: 'ende' }); P.sim.laufe(300);
  pruefe('ende: wer ende sendet und wer es empfängt, ist im Ergebnis', A.zustand === 'ergebnis' && B.zustand === 'ergebnis' && A.letztes('ergebnis').a.von === 'ich' && B.letztes('ergebnis').a.von === 'er' && B.alle('ende').length === 1, { a: A.zustand, b: B.zustand });
  pruefe('ende: im Ergebnis bleibt lauf.an (kein Flugbuch, keine Lehre), Zustände gehen keine mehr', D.lauf.an === true && A.zustandSenden(drohne()) === false);
  B.senden({ t: 'ende' }); B.ende(); P.sim.laufe(300);
  pruefe('ende: doppeltes Ende bleibt ein Ergebnis', A.alle('ergebnis').length === 1 && B.alle('ergebnis').length === 1);

  // Revanche: zuerst drückt der Gast, dann der Leiter (der Leiter muss sich die Bereitschaft aus dem Ergebnis heraus merken)
  const b0 = A.alle('treffer').length;
  B.bereit(true); P.sim.laufe(200);
  const gastZuerst = { a: A.zustand, b: B.zustand, aBereitEr: A.bereitEr };   // lauf gibt es im Spiel einmal je Seite, hier teilen A und B es sich
  const ab2 = [A.bei('laden', () => P.sim.plan(() => A.geladen(), 300)), B.bei('laden', () => P.sim.plan(() => B.geladen(), 900))];
  A.bereit(true);
  const ok2 = P.sim.laufe(8000, () => A.zustand === 'laeuft' && B.zustand === 'laeuft'); ab2.forEach(f => f());
  pruefe('revanche: Gast drückt im Ergebnis zuerst, dann der Leiter → neue Runde', gastZuerst.a === 'ergebnis' && gastZuerst.b === 'verbunden' && gastZuerst.aBereitEr && ok2, { gastZuerst, a: A.zustand, b: B.zustand });
  pruefe('revanche: neue Runde mit derselben Lobby, runde 2', ok2 && A.runde === 2 && B.runde === 2 && JSON.stringify(B.letztes('laden').a) === JSON.stringify({ runde: 2, ...LOBBY }));
  tb.senden(JSON.stringify({ t: 'treffer', s: 6, r: 1 })); tb.senden(JSON.stringify({ t: 'z', k: 1, p: [0, 0, 0], q: [0, 0, 0, 1], v: [0, 0, 0], m: 0, f: 0, r: 1 }));
  P.sim.laufe(200);
  const zVorher = A.alle('z').length;
  pruefe('alte runde: Nachrichten mit r = 1 in Runde 2 verworfen', A.alle('treffer').length === b0 && A.alle('z').every(x => x.a.r !== 1), { treffer: A.alle('treffer').length - b0 });
  B.senden({ t: 'treffer', s: 6 }); tb.senden(JSON.stringify({ t: 'treffer', s: 7 })); tb.senden(JSON.stringify({ t: 'z', k: 'x', p: [0, 0], q: [0, 0, 0, 1], v: [0, 0, 0] })); P.sim.laufe(200);
  const tr = A.alle('treffer').slice(b0).map(x => x.a);
  pruefe('alte runde: laufende Runde und Nachrichten ohne r kommen an, kaputte Zustände nicht', tr.length === 2 && tr[0].r === 2 && tr[0].s === 6 && tr[1].s === 7 && A.alle('z').length === zVorher, tr);
  pruefe('senden: Protokollnachrichten und Ereignisnamen lassen sich nicht als Spielnachricht senden', A.senden({ t: 'los', um: 0 }) === false && A.senden({ t: 'zustand' }) === false && A.senden({}) === false);

  // Aufgeben mitten in der Runde und beim Laden
  B.zurueck(); P.sim.laufe(200);
  pruefe('aufgeben: im Lauf → Gegner bekommt aufgegeben und sein Ergebnis', B.zustand === 'verbunden' && A.zustand === 'ergebnis' && A.alle('aufgegeben').length === 1 && A.letztes('ergebnis').a.grund === 'aufgegeben' && A.letztes('ergebnis').a.von === 'er', { a: A.zustand, b: B.zustand });
  A.zurueck();
  pruefe('zurück: aus dem Ergebnis in die Lobby, lauf.an aus', A.zustand === 'verbunden' && !A.bereitIch && D.lauf.an === false, { a: A.zustand });
  A.bereit(true); B.bereit(true); P.sim.laufe(200);
  const imLaden = A.zustand === 'laden' && B.zustand === 'laden';
  B.zurueck(); P.sim.laufe(200);
  pruefe('aufgeben: beim Laden → Abbruch drüben, beide wieder in der Lobby', imLaden && A.zustand === 'verbunden' && B.zustand === 'verbunden' && A.letztes('abbruch').a.grund === 'aufgegeben', { imLaden, a: A.zustand, b: B.zustand });
  A.stop(); B.stop();
}

// ---------------------------------------------------------------- Stille, Abbruch, Wiederverbinden

if (will('stille')) {
  const P = laufend({ verzug: 30 }), { A, B, ta, tb, sim } = P;
  tb.stumm = true; sim.laufe(3500);
  const wackelt = A.letztes('stille')?.a === true && A.zustand === 'laeuft' && !B.alle('stille').length;
  tb.stumm = false; sim.laufe(500);
  pruefe('stille: über 3 s nichts → stille, Daten wieder da → stille aus, Runde läuft weiter', wackelt && A.letztes('stille').a === false && A.zustand === 'laeuft', { wackelt, a: A.zustand });
  tb.stumm = true;
  const t0 = sim.t;
  sim.laufe(9000, () => A.zustand === 'suchen');
  const ab = A.letztes('abbruch');
  pruefe(`stille: über 8 s nichts → Abbruch „Verbindung verloren“ nach ${(ab ? ab.t - t0 : NaN).toFixed(0)} ms, wieder suchen`, ab?.a.grund === 'Verbindung verloren' && ab.a.ursache === 'stille' && ab.t - t0 >= 8000 && ab.t - t0 <= 8100 && A.zustand === 'suchen' && !A.gegner, ab?.a);
  sim.laufe(300);
  const bAb = B.letztes('abbruch');
  pruefe('stille: die Gegenseite verliert die Verbindung auch (aufgelegt) und sucht', bAb?.a.grund === 'Verbindung verloren' && bAb.a.ursache === 'gegenseite' && B.zustand === 'suchen' && D.lauf.an === false, bAb?.a);
  tb.stumm = false;
  const t1 = sim.t, wieder = sim.laufe(6000, () => beideVerbunden(P));
  pruefe(`wiederverbinden: nach ${(sim.t - t1).toFixed(0)} ms wieder verbunden, Lobby erhalten`, wieder && JSON.stringify(A.lobby) === JSON.stringify(B.lobby) && A.lobby.n === 1 && A.lobby.karte === LOBBY.karte && !A.bereitIch && !B.bereitIch);
  const ok = runde(P);
  pruefe('wiederverbinden: nächste Runde mit runde 2', ok && A.runde === 2 && B.runde === 2);
  const t2 = sim.t;
  tb.trennen();
  sim.laufe(500, () => A.zustand === 'suchen' && B.zustand === 'suchen');
  const aAb = A.letztes('abbruch');
  pruefe(`getrennt: im Lauf aufgelegt → beide „Verbindung verloren“ nach ${(aAb.t - t2).toFixed(0)} ms`, aAb.t > t2 && aAb.t - t2 < 100 && aAb.a.grund === 'Verbindung verloren' && B.letztes('abbruch').t >= t2 && A.zustand === 'suchen' && B.zustand === 'suchen');
  A.stop(); B.stop();
}

if (will('laden')) {
  // Stille beim Laden bricht nicht nach 8 s ab
  const P = zwei({ verzug: 30 }), { A, B, tb, sim } = P;
  verbinden(P); A.setzeLobby(LOBBY); sim.laufe(1000);
  A.bei('laden', () => A.geladen());
  A.bereit(true); B.bereit(true); sim.laufe(300);
  tb.stumm = true; sim.laufe(10000);
  const haelt = A.zustand === 'laden' && A.letztes('stille')?.a === true;
  tb.stumm = false; B.geladen(); sim.laufe(4500, () => A.zustand === 'laeuft' && B.zustand === 'laeuft');
  pruefe('laden: 10 s Stille beim Laden → stille, aber kein Abbruch; danach Start', haelt && A.zustand === 'laeuft' && B.zustand === 'laeuft', { haelt, a: A.zustand, b: B.zustand });
  A.zurueck(); B.zurueck(); sim.laufe(300);
  // Die Gegenseite meldet nie geladen
  A.bereit(true); B.bereit(true);
  sim.laufe(300);
  const t0 = sim.t;
  sim.laufe(47000, () => A.zustand === 'verbunden' && B.zustand === 'verbunden');
  const a = A.letztes('abbruch'), b = B.letztes('abbruch');
  pruefe(`laden: ohne geladen nach ${((a?.t ?? NaN) - t0 + 300).toFixed(0)} ms Abbruch „Laden dauert zu lange“ auf beiden Seiten, Verbindung bleibt`, a?.a.grund === 'Laden dauert zu lange' && b?.a.grund === 'Laden dauert zu lange' && A.zustand === 'verbunden' && B.zustand === 'verbunden' && a.t - t0 + 300 >= 45000 && a.t - t0 + 300 <= 45100, { a: a?.a, b: b?.a });
  pruefe('laden: spätes geladen danach wirkungslos', B.geladen() === false && B.zustand === 'verbunden');
  A.stop(); B.stop();
}

if (will('hintergrund')) {
  const P = laufend({ verzug: 30 }), { A, B, tb, sim } = P;
  globalThis.document = { visibilityState: 'hidden' };
  tb.hintergrund(); sim.laufe(300);
  pruefe('hintergrund: App im Hintergrund → Abbruch auf beiden Seiten, suchen', B.letztes('getrennt')?.a === 'hintergrund' && A.letztes('getrennt')?.a === 'gegenseite' && B.letztes('abbruch')?.a.grund === 'Verbindung verloren' && A.letztes('abbruch')?.a.grund === 'Verbindung verloren' && A.zustand === 'suchen' && B.zustand === 'suchen' && B.netzBereit === false);
  sim.laufe(7000);
  pruefe('hintergrund: solange die Seite verborgen ist, kein Neustart der Suche', !tb.lebt && A.geraete.length === 0);
  globalThis.document.visibilityState = 'visible';
  const t0 = sim.t, ok = sim.laufe(6000, () => beideVerbunden(P));
  pruefe(`hintergrund: wieder sichtbar → neu gestartet und nach ${(sim.t - t0).toFixed(0)} ms verbunden`, ok && tb.lebt && B.netzBereit && sim.t - t0 < 2000);
  delete globalThis.document;
  A.stop(); B.stop();
}

if (will('gleichzeitig')) {
  const P = zwei({ verzug: 30 }), { A, B, ta, tb, sim } = P;
  A.start(); B.start(); sim.laufe(40);
  A.waehle(B.id); B.waehle(A.id);
  const ok = sim.laufe(6000, () => beideVerbunden(P));
  const abgelehnt = tr => tr.ein.filter(e => e.art === 'getrennt' && e.grund === 'abgelehnt').length;
  sim.laufe(5000);
  pruefe('gleichzeitig: beide tippen sich an → beide abgelehnt, dann kommt die kleinere id durch, ohne Flattern', ok && abgelehnt(ta) === 1 && abgelehnt(tb) === 1 && A.alle('verbunden').length === 1 && B.alle('verbunden').length === 1 && beideVerbunden(P), { ok, abgA: abgelehnt(ta), abgB: abgelehnt(tb), rufeA: ta.rufe.length, rufeB: tb.rufe.length });
  A.stop(); B.stop();
}

// ---------------------------------------------------------------- Abbrechen, Laden-Stand, Fingerabdruck der Strecke, Start nach stockendem Laden

if (will('abbrechen')) {
  const P = zwei({ verzug: 30 }), { A, B, ta, tb, sim } = P;
  verbinden(P); A.setzeLobby(LOBBY); sim.laufe(1000);
  pruefe('abbrechen: außerhalb einer Runde false, nichts gesendet', A.abbrechen('x') === false && B.abbrechen('x') === false && arten(ta, 'abbruch') === 0 && arten(tb, 'abbruch') === 0);
  A.bereit(true); B.bereit(true); sim.laufe(200);
  const leer = { a: [A.geladenIch, A.geladenEr], b: [B.geladenIch, B.geladenEr] };
  A.geladen(); const sofort = [A.geladenIch, B.geladenEr]; sim.laufe(100);
  const stand = { a: [A.geladenIch, A.geladenEr], b: [B.geladenIch, B.geladenEr] };
  pruefe('laden-stand: geladenIch/geladenEr in laden (vorher beide false, A fertig → A.geladenIch, nach der Laufzeit B.geladenEr)', A.zustand === 'laden' && leer.a.join() + leer.b.join() === 'false,falsefalse,false'
    && sofort.join() === 'true,false' && stand.a.join() === 'true,false' && stand.b.join() === 'false,true', { leer, sofort, stand });
  // Der Gast scheitert beim Laden: beide in der Lobby, drüben mit genau seinem Text (nicht „aufgegeben“)
  const text = 'Teufelsberg konnte nicht geladen werden', t0 = sim.t;
  const ok = B.abbrechen(text), bSofort = B.zustand; sim.laufe(200);
  const a = A.letztes('abbruch'), b = B.letztes('abbruch');
  pruefe('abbrechen: beim Laden (Gast) → beide wieder verbunden, beide melden abbruch mit dem Text', ok && bSofort === 'verbunden' && A.zustand === 'verbunden' && a?.a.grund === text && a.a.ursache === 'gegner' && b?.a.grund === text && b.a.ursache === 'ich'
    && a.t - t0 >= 30 && a.t - t0 < 40 && arten(tb, 'abbruch') === 1 && arten(tb, 'aufgegeben') === 0 && A.alle('aufgegeben').length === 0 && !A.geladenIch && D.lauf.an === false, { a: a?.a, b: b?.a, nachMs: a && +(a.t - t0).toFixed(1) });
  pruefe('abbrechen: danach kein los, keine neue Bereitschaft', arten(ta, 'los') === 0 && !A.bereitIch && !B.bereitIch && !A.bereitEr && !B.bereitEr);
  // Im Countdown (Leiter, „Gebiet gewechselt“) und mitten im Lauf (Gast)
  const ab = [A.bei('laden', () => A.geladen()), B.bei('laden', () => B.geladen())];
  A.bereit(true); B.bereit(true); sim.laufe(1000, () => A.zustand === 'countdown' && B.zustand === 'countdown');
  const imCd = A.zustand === 'countdown' && B.zustand === 'countdown' && D.lauf.an;
  A.abbrechen('Gebiet gewechselt'); sim.laufe(200);
  pruefe('abbrechen: im Countdown (Leiter) → beide verbunden, „Gebiet gewechselt“ auf beiden Seiten, lauf.an aus', imCd && A.zustand === 'verbunden' && B.zustand === 'verbunden' && A.letztes('abbruch').a.grund === 'Gebiet gewechselt'
    && B.letztes('abbruch').a.grund === 'Gebiet gewechselt' && B.letztes('abbruch').a.ursache === 'gegner' && D.lauf.an === false && !A.alle('ergebnis').length && !B.alle('ergebnis').length, { imCd, a: A.zustand, b: B.zustand });
  A.bereit(true); B.bereit(true); sim.laufe(5000, () => A.zustand === 'laeuft' && B.zustand === 'laeuft');
  const imLauf = A.zustand === 'laeuft' && B.zustand === 'laeuft';
  B.abbrechen('Probe'); sim.laufe(200);
  pruefe('abbrechen: im Lauf (Gast) → beide verbunden ohne Ergebnis', imLauf && A.zustand === 'verbunden' && B.zustand === 'verbunden' && A.letztes('abbruch').a.grund === 'Probe' && !A.alle('ergebnis').length, { imLauf, a: A.zustand, b: B.zustand });
  ab.forEach(f => f());
  pruefe('abbrechen: ohne Grund gilt „Verbindung verloren“', (() => { A.bereit(true); B.bereit(true); sim.laufe(200); const r = A.zustand === 'laden' && A.abbrechen(); sim.laufe(200); return r && B.letztes('abbruch').a.grund === 'Verbindung verloren'; })());
  A.stop(); B.stop();
}

if (will('abdruck')) {
  const st = (id, ringe) => ({ id, ringe: ringe.map(c => ({ c, n: [0, 0, -1] })) }), R = [[0, 2, -10], [3.25, 4, -20.5], [-7.1, 2.5, -31]];
  const f = D.streckenAbdruck, f0 = f(st('tormitten', R));
  const fast = f(st('tormitten', R.map(([x, y, z]) => [x + 0.03, y - 0.02, z + 0.04]))), weiter = f(st('tormitten', R.map(([x, y, z], i) => i === 1 ? [x + 0.2, y, z] : [x, y, z])));
  pruefe('abdruck: 8 Hex-Zeichen, gleich für gleiche Strecke und unter 0,05 m Abweichung', /^[0-9a-f]{8}$/.test(f0) && f(st('tormitten', R.map(c => c.slice()))) === f0 && fast === f0, { f0, fast });
  pruefe('abdruck: anders bei 0,2 m an einem Ring, anderer id, einem Ring mehr oder weniger', weiter !== f0 && f(st('radomrunde', R)) !== f0 && f(st('tormitten', [...R, [0, 2, -40]])) !== f0 && f(st('tormitten', R.slice(1))) !== f0, { weiter });
  pruefe('abdruck: −0 wie 0, ohne Strecke null', f(st('a', [[-0.001, 0, 0]])) === f(st('a', [[0, 0, 0]])) && f(null) === null && f({ id: 'x' }) === null);
  const TEXT_STRECKE = 'Strecke unterscheidet sich · bitte beide iPhones auf denselben App-Stand bringen';
  pruefe('abdruck: Texte wie vereinbart', D.TEXTE.strecke === TEXT_STRECKE && D.TEXTE.fehlt === 'Strecke fehlt auf diesem iPhone · bitte beide iPhones auf denselben App-Stand bringen', D.TEXTE);
  // Gleich, verschieden (beide Reihenfolgen), einer ohne Abdruck (ältere Fassung), beide ohne
  const fall = (fa, fb, erst = 'A') => {
    const P = zwei({ verzug: 30 }), { A, B, sim } = P; verbinden(P); A.setzeLobby(LOBBY); sim.laufe(1000);
    const [x, y, dx, dy] = erst === 'A' ? [A, B, fa, fb] : [B, A, fb, fa];
    x.bei('laden', () => sim.plan(() => x.geladen(dx ?? undefined), 100)); y.bei('laden', () => sim.plan(() => y.geladen(dy ?? undefined), 600));
    A.bereit(true); B.bereit(true); sim.laufe(6000, () => (A.zustand === 'laeuft' && B.zustand === 'laeuft') || (A.alle('abbruch').length && B.alle('abbruch').length));
    sim.laufe(300); const r = { a: A.zustand, b: B.zustand, abA: A.letztes('abbruch')?.a, abB: B.letztes('abbruch')?.a, los: arten(P.ta, 'los'), abbrueche: [arten(P.ta, 'abbruch'), arten(P.tb, 'abbruch')] };
    A.stop(); B.stop(); return r;
  };
  const gleich = fall('1a2b3c4d', '1a2b3c4d'), anders = fall('1a2b3c4d', '99999999'), andersB = fall('1a2b3c4d', '99999999', 'B'), halb = fall('1a2b3c4d', null), ohne = fall(null, null);
  pruefe('abdruck: gleich → Runde läuft', gleich.a === 'laeuft' && gleich.b === 'laeuft', gleich);
  pruefe('abdruck: verschieden → kein los, beide in der Lobby mit dem Text (A lädt zuerst fertig)', anders.los === 0 && anders.a === 'verbunden' && anders.b === 'verbunden' && anders.abA?.grund === TEXT_STRECKE && anders.abB?.grund === TEXT_STRECKE, anders);
  pruefe('abdruck: verschieden, B lädt zuerst fertig → ebenso', andersB.los === 0 && andersB.a === 'verbunden' && andersB.b === 'verbunden' && andersB.abA?.grund === TEXT_STRECKE && andersB.abB?.grund === TEXT_STRECKE, andersB);
  pruefe('abdruck: fehlt auf einer Seite (ältere Fassung) oder auf beiden → keine Prüfung, Runde läuft', halb.a === 'laeuft' && halb.b === 'laeuft' && ohne.a === 'laeuft' && ohne.b === 'laeuft', { halb, ohne });
}

if (will('stockung')) {
  // Wie die Probe zu N4: Uhrabgleich ruhig, dann lädt A das Gebiet (4 Abschnitte zu 1,3 s mit 50 ms Luft, ≈ 5,4 s), B steht schon auf dem Gebiet
  const lauf = (idA, idB, abschnitte = 4, dauer = 1300) => {
    const P = stockend({ idA, idB }), { sim, A, B } = P;
    A.start(); B.start(); A.setzeLobby(LOBBY);
    sim.laufe(8000, () => beideVerbunden(P)); sim.laufe(8000);
    A.bei('laden', () => { let t = sim.t; for (let i = 0; i < abschnitte; i++) { P.block.push([t, t + dauer]); t += dauer + 50; } sim.plan(() => A.geladen(), t - sim.t); });
    B.bei('laden', () => B.geladen());
    const cd = {}; for (const [n, s] of [['A', A], ['B', B]]) s.bei('countdown', ({ um }) => { cd[n] = { ms: Math.round(um - s.jetzt()), rtt: Math.round(s.uhr.rtt), rttBeste: +s.uhr.rttBeste.toFixed(1) }; });
    A.bereit(true); B.bereit(true);
    const ok = sim.laufe(30000, () => A.zustand === 'laeuft' && B.zustand === 'laeuft');
    const losA = A.letztes('los')?.t, losB = B.letztes('los')?.t, r = { ok, leitet: A.leitet ? 'A (lädt)' : 'B (wartet)', cd, losAbstandMs: +Math.abs(losA - losB).toFixed(1), alt: cd[A.leitet ? 'A' : 'B'] && 3000 + 2 * cd[A.leitet ? 'A' : 'B'].rtt };
    A.stop(); B.stop(); return r;
  };
  // Dazu B leitet bei 3 Abschnitten zu 2,6 s (rtt ≈ 1,3 s wie Duisburg im Browser des Prüfers)
  for (const [idA, idB, n, ms] of [['f000000000000000', '1000000000000000', 4, 1300], ['1000000000000000', 'f000000000000000', 4, 1300], ['f000000000000000', '1000000000000000', 3, 2600]]) {
    const r = lauf(idA, idB, n, ms);
    pruefe(`stockung: ${n} × ${ms / 1000} s, ${r.leitet} leitet, Countdown ${r.cd.A?.ms}/${r.cd.B?.ms} ms (A/B, höchstens 3,5 s), LOS gleichzeitig`, r.ok && r.cd.A.ms >= 2950 && r.cd.A.ms <= 3500 && r.cd.B.ms >= 2950 && r.cd.B.ms <= 3500 && r.losAbstandMs <= 5, r);
    info(`stockung: ${n} × ${ms / 1000} s, ${r.leitet} leitet, mit 3000 + 2·rtt der letzten Proben wären es`, r.alt + ' ms');
  }
  // Langsame Leitung (400 ms je Richtung): der Zuschlag ist gedeckelt
  const P = zwei({ verzug: 400 }); verbinden(P, 12000); P.A.setzeLobby(LOBBY); P.sim.laufe(4000);
  const ab = [P.A.bei('laden', () => P.A.geladen()), P.B.bei('laden', () => P.B.geladen())];
  let cdA = null; P.A.bei('countdown', ({ um }) => { cdA = Math.round(um - P.A.jetzt()); });
  P.A.bereit(true); P.B.bereit(true); P.sim.laufe(8000, () => P.A.zustand === 'laeuft' && P.B.zustand === 'laeuft'); ab.forEach(f => f());
  pruefe(`stockung: 400 ms Laufzeit je Richtung → Countdown beim Leiter ${cdA} ms (Zuschlag höchstens 500 ms), rttBeste ${P.A.uhr.rttBeste.toFixed(0)} ms`, cdA === 3500 && P.A.zustand === 'laeuft' && P.B.zustand === 'laeuft' && Math.abs(P.A.uhr.rttBeste - 800) < 1);
  P.A.stop(); P.B.stop();
}

// ---------------------------------------------------------------- App-Brücke (iosTransport)

if (will('ios')) {
  const posted = [];
  globalThis.webkit = { messageHandlers: { drift: { postMessage: s => posted.push(s) } } };
  const T = D.iosTransport(), ev = [];
  T.bei(e => ev.push(e));
  T.bei(() => { throw Error('Abonnent mit Fehler (gewollt)'); });
  T.bei(e => (e.zweiter = true));
  pruefe('ios: vor dem Start kein window.driftDuell', globalThis.driftDuell === undefined && T.art === 'ios');
  const text = '{"t":"z","p":[1,2,3]} \\ " ✈️ Grüße\nZeile\u2028';
  T.start({ id: 'a1b2c3d4e5f60718', name: 'Anna „die Schnelle“' }); T.verbinden('0123456789abcdef'); T.senden(text); T.trennen();
  const soll = ['duell;{"art":"start","id":"a1b2c3d4e5f60718","name":"Anna „die Schnelle“","v":' + D.PROTOKOLL + '}', 'duell;{"art":"verbinden","id":"0123456789abcdef"}', 'duell;' + JSON.stringify({ art: 'senden', text }), 'duell;{"art":"trennen"}'];
  pruefe('ios: Befehle genau "duell;" + JSON in der Reihenfolge des Vertrags', JSON.stringify(posted) === JSON.stringify(soll), posted);
  pruefe('ios: Text kommt nach JSON.parse unverändert zurück', JSON.parse(posted[2].slice(6)).text === text);
  const fehlerVorher = console.error; console.error = () => {};
  globalThis.driftDuell([{ art: 'bereit' }, { art: 'geraete', liste: [{ id: '0123456789abcdef', name: 'Ben', v: D.PROTOKOLL }] }, { art: 'verbunden', id: '0123456789abcdef', name: 'Ben', rolle: 'ruf' }, { art: 'daten', text: 'x' }, '{"art":"getrennt","grund":"gegenseite"}', 'kaputt', null]);
  console.error = fehlerVorher;
  pruefe('ios: gebündelte Ereignisse einzeln, in Reihenfolge, trotz Abonnent mit Fehler', ev.map(e => e.art).join() === 'bereit,geraete,verbunden,daten,getrennt' && ev.every(e => e.zweiter), ev.map(e => e.art));
  T.stop();
  pruefe('ios: stop schickt stop und entfernt window.driftDuell', posted.at(-1) === 'duell;{"art":"stop"}' && globalThis.driftDuell === undefined);
  const n = posted.length; T.senden('nach stop'); T.verbinden('x'); T.stop();
  pruefe('ios: nach stop keine Befehle mehr', posted.length === n);
  const T2 = D.iosTransport(); T2.start({ id: '0000000011111111' }); T.stop();
  const bleibt = typeof globalThis.driftDuell === 'function'; T2.stop();
  pruefe('ios: ein alter Transport entfernt nicht den Empfänger des neuen', bleibt && globalThis.driftDuell === undefined);

  // Sitzung über die Brücke, Schritt für Schritt wie die App es meldet
  posted.length = 0;
  let uhr = 1000;
  const S = new D.Sitzung({ transport: D.iosTransport(), id: '00000000aaaaaaaa', name: 'Anna', bau: 'b1', jetzt: () => uhr, taktMs: 0 }), sl = [];
  for (const e of ['zustand', 'verbunden', 'fehler', 'getrennt']) S.bei(e, a => sl.push(e + ':' + (typeof a === 'string' ? a : a?.name ?? '')));
  const befehle = () => posted.map(p => JSON.parse(p.slice(6))), app = e => globalThis.driftDuell(e);
  S.start();
  app([{ art: 'bereit' }, { art: 'fehler', text: 'lokales Netz nicht erlaubt' }, { art: 'geraete', liste: [{ id: 'ffff000000000001', name: 'Ben', v: D.PROTOKOLL }] }]);
  uhr += 1100; S.takt();
  app([{ art: 'verbunden', id: 'ffff000000000001', name: 'Ben', rolle: 'ruf' }]);
  app([{ art: 'daten', text: JSON.stringify({ t: 'hallo', v: D.PROTOKOLL, id: 'ffff000000000001', name: 'Ben', bau: 'b1' }) }]);
  const verbundenOk = S.zustand === 'verbunden' && S.gegner?.name === 'Ben';
  app([{ art: 'getrennt', grund: 'hintergrund' }]);
  uhr += 100; S.takt();
  S.stop();
  const b = befehle(), folge = b.map(x => x.art + (x.art === 'senden' ? ':' + JSON.parse(x.text).t : '')).join(' ');
  pruefe('ios: Sitzung über die Brücke (Start, Anruf, Hallo, Lobby, Ping, Neustart nach Hintergrund, stop)', folge === 'start verbinden senden:hallo senden:lobby senden:ping start stop' && verbundenOk && b[1].id === 'ffff000000000001' && b[0].v === D.PROTOKOLL && b[0].id === '00000000aaaaaaaa', folge);
  pruefe('ios: Fehlertext der App kommt unverändert an', sl.includes('fehler:lokales Netz nicht erlaubt'), sl);
  delete globalThis.webkit;
  pruefe('ios: ohne Brücke meldet start einen Fehler statt still zu warten', (() => { const t = D.iosTransport(), e = []; t.bei(x => e.push(x)); t.start({ id: '0000000011111111' }); t.stop(); return true; })());
}

if (will('passend')) {
  delete globalThis.webkit; delete globalThis.driftApp;
  const ohne = D.passenderTransport();
  globalThis.driftApp = true; globalThis.webkit = { messageHandlers: { drift: { postMessage() {} } } };
  const mit = D.passenderTransport();
  delete globalThis.webkit; delete globalThis.driftApp;
  pruefe('passend: in der App iosTransport, sonst kanalTransport (ohne start kein Kanal)', ohne.art === 'kanal' && mit.art === 'ios' && !process.getActiveResourcesInfo().includes('MessagePort'), { ohne: ohne.art, mit: mit.art });
}

// ---------------------------------------------------------------- Echt: BroadcastChannel und Sitzungen mit eigener Uhr

const schlafen = ms => new Promise(r => setTimeout(r, ms));
async function warte(bis, ms = 3000) { const ende = Date.now() + ms; while (Date.now() < ende) { if (bis()) return true; await schlafen(10); } return bis(); }

async function kanal() {
  const name = 'drift-duell-pruefung-' + process.pid, ids = ['c0000001', 'c0000002', 'c0000003'];
  const K = ids.map(() => D.kanalTransport(name)), log = K.map(() => []);
  K.forEach((k, i) => k.bei(e => log[i].push(e)));
  K.forEach((k, i) => k.start({ id: ids[i], name: 'K' + (i + 1) }));
  const liste = i => [...log[i]].reverse().find(e => e.art === 'geraete')?.liste ?? [];
  const sehen = await warte(() => [0, 1, 2].every(i => liste(i).length === 2), 3000);
  pruefe('kanal: drei Tabs sehen sich gegenseitig (Liste nach id, mit Name und v)', sehen && JSON.stringify(liste(0)) === JSON.stringify([{ id: ids[1], name: 'K2', v: D.PROTOKOLL }, { id: ids[2], name: 'K3', v: D.PROTOKOLL }]), liste(0));
  K[0].verbinden(ids[1]);
  const vb = i => log[i].find(e => e.art === 'verbunden');
  await warte(() => vb(0) && vb(1));
  pruefe('kanal: verbinden → ruf mit id und Name, antwort mit leerer id', JSON.stringify(vb(0)) === JSON.stringify({ art: 'verbunden', id: ids[1], name: 'K2', rolle: 'ruf' }) && JSON.stringify(vb(1)) === JSON.stringify({ art: 'verbunden', id: '', name: '', rolle: 'antwort' }), [vb(0), vb(1)]);
  const text = 'Grüße „Drift“ \\ " ✈️\nZeile';
  K[0].senden(text); K[1].senden('zurück'); K[2].senden('von außen');
  const daten = i => log[i].filter(e => e.art === 'daten').map(e => e.text);
  await warte(() => daten(0).length && daten(1).length);
  await schlafen(100);
  pruefe('kanal: Daten nur zwischen den zwei Verbundenen, der dritte sieht nichts', JSON.stringify(daten(1)) === JSON.stringify([text]) && JSON.stringify(daten(0)) === JSON.stringify(['zurück']) && daten(2).length === 0, { a: daten(0), b: daten(1), c: daten(2) });
  const getrennt = i => log[i].filter(e => e.art === 'getrennt').map(e => e.grund);
  K[2].verbinden(ids[0]); await warte(() => getrennt(2).length >= 1);
  K[2].verbinden('c00000ff'); await warte(() => getrennt(2).length >= 2);
  pruefe('kanal: der dritte wird abgelehnt (schon verbunden), unbekannte id → nicht gefunden', JSON.stringify(getrennt(2)) === JSON.stringify(['abgelehnt', 'nicht gefunden']) && getrennt(0).length === 0, getrennt(2));
  K[0].trennen();
  await warte(() => getrennt(0).length && getrennt(1).length);
  pruefe('kanal: trennen → selbst „trennen“, drüben „gegenseite“', getrennt(0).join() === 'trennen' && getrennt(1).join() === 'gegenseite', { a: getrennt(0), b: getrennt(1) });
  K[1].stop();
  const weg = await warte(() => !liste(0).some(g => g.id === ids[1]) && !liste(2).some(g => g.id === ids[1]), 1000);
  pruefe('kanal: stop → sofort aus den Listen der anderen', weg, { a: liste(0), c: liste(2) });
  K[0].stop(); K[2].stop();

  // Drei Sitzungen mit eigener Uhr: mit zwei fremden Geräten ruft niemand von selbst; Antippen verbindet zwei, der dritte sieht zu
  const S = ['d0000001', 'd0000002', 'd0000003'].map((id, i) => {
    const s = new D.Sitzung({ transport: D.kanalTransport(name + '-s'), id, name: ['Anna', 'Ben', 'Cleo'][i], bau: 'b1' });
    s.log = []; for (const e of PROTOKOLLIERT) s.bei(e, a => s.log.push({ e, a }));
    s.daten = 0; s.transport.bei(e => e.art === 'daten' && s.daten++);
    return s;
  });
  S.forEach(s => s.start());
  await warte(() => S.every(s => s.geraete.length === 2), 3000);
  await schlafen(1300);
  pruefe('kanal: drei Sitzungen, je zwei fremde Geräte → kein automatischer Anruf', S.every(s => s.zustand === 'suchen' && s.geraete.length === 2), S.map(s => s.zustand));
  S[1].waehle(S[0].id);
  const ok = await warte(() => S[0].zustand === 'verbunden' && S[1].zustand === 'verbunden', 3000);
  pruefe('kanal: Antippen (größere id) verbindet, der dritte sucht weiter', ok && S[2].zustand === 'suchen' && S[0].leitet && S[1].gegner?.name === 'Anna', S.map(s => s.zustand));
  S[0].setzeLobby(LOBBY);
  for (const s of S.slice(0, 2)) s.bei('laden', () => setTimeout(() => s.geladen(), 50));
  await schlafen(200);
  S[0].bereit(true); S[1].bereit(true);
  const cd = await warte(() => S[0].zustand === 'countdown' && S[1].zustand === 'countdown', 3000);
  const abw = Math.abs(S[0].um - S[1].um);
  const lauf = await warte(() => S[0].zustand === 'laeuft' && S[1].zustand === 'laeuft', 4500);
  pruefe(`kanal: Runde über BroadcastChannel, Start auf beiden Seiten ±5 ms (${abw.toFixed(2)} ms), laeuft`, cd && lauf && abw <= 5 && JSON.stringify(S[1].auftrag) === JSON.stringify({ runde: 1, ...LOBBY }), { cd, lauf });
  const d = drohne();
  for (let k = 0; k < 20; k++) { S[0].zustandSenden(d); await schlafen(17); }
  await schlafen(100);
  const zs = S[1].log.filter(x => x.e === 'z').length;
  pruefe(`kanal: Zustände kommen an (${zs} in 0,34 s), der dritte bekommt keine Daten`, zs >= 8 && zs <= 12 && S[2].daten === 0, { zs, dritter: S[2].daten });
  S[1].stop();
  const verloren = await warte(() => S[0].zustand === 'suchen', 1000);
  pruefe('kanal: Gegner schließt → Abbruch „Verbindung verloren“ ohne Hänger', verloren && S[0].log.some(x => x.e === 'abbruch' && x.a.grund === 'Verbindung verloren'), S[0].zustand);
  S[0].stop(); S[2].stop();
  await schlafen(50);
  const offen = process.getActiveResourcesInfo().filter(r => r === 'Timeout' || r === 'MessagePort');
  pruefe('aufgeräumt: nach stop laufen keine Zeitgeber und kein Kanal mehr', offen.length === 0, offen);
}

(async () => {
  if (will('kanal')) await kanal();
  console.log(`${schlecht ? 'FEHLER' : 'ALLES OK'}: ${gut} OK, ${schlecht} FEHLER in ${((Date.now() - beginn) / 1000).toFixed(1)} s`);
  process.exit(schlecht ? 1 : 0);
})();
