// Duell, Regeln, Strecke und Übungsgegner ohne Browser (Baustein B3, docs/2026-12-24-duell-design.md): Gefecht und Rennen mit gemeinsamer Uhr, die Zusätze in
// src/linie.js mit echten Linien (Parcours, Teufelsberg), der Lotse mit der echten Flugphysik (v8 und w8 aus src/game.js wie test/drohnen/physik.cjs) und der
// Übungsgegner gegen eine echte Sitzung (src/duell/sitzung.js). Uhr und Zustellung sind simuliert, der Lauf braucht rund 40 s (davon gut 20 s für
// stufen_zielen_linien: 240 Flüge zu 30 s auf allen 12 Linien, und gut 10 s für die Reihen über mehrere Startwerte in stufen_staerker und stufen_ausweichen).
// Aufruf: node test/duell_regeln.cjs [--nur=gefecht,rennen,linie,lotse,bot,stufen]. Jeder Fall druckt OK oder FEHLER, Rückgabe 1 bei einem FEHLER.
// stufen: die vier Stärken des Übungsgegners (BOT_STUFEN, 25.12. abends), gegen einen unverwundbaren Piloten (siehe botStufenPruefen).
const fs = require('fs'), path = require('path'), esbuild = require('esbuild'), THREE = require('three');
const wurzel = path.join(__dirname, '..'), nur = process.argv.find(a => a.startsWith('--nur='))?.slice(6).split(','), will = f => !nur || nur.includes(f);
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const nahe = (a, b, e) => Math.abs(a - b) <= e;

// Alle Module in einem Bündel wie im Spiel (eine Instanz je Modul). flugbuch.js liest location beim Laden, linie.js fragt das DOM ab (ohne Seite: nichts da)
globalThis.location ??= { search: '' }; globalThis.document ??= { querySelector: () => null };
const ablage = new Map(); globalThis.localStorage = { getItem: k => ablage.get(k) ?? null, setItem: (k, v) => void ablage.set(k, String(v)), removeItem: k => void ablage.delete(k) };   // Bestzeiten der Linie
function esm(quelle) {
  const out = esbuild.buildSync({ stdin: { contents: quelle, resolveDir: path.join(wurzel, 'src'), sourcefile: 'duell_regeln.js' }, bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error',
    external: ['three'], alias: { 'three/examples/jsm/utils/BufferGeometryUtils.js': path.join(wurzel, 'node_modules/three/examples/jsm/utils/BufferGeometryUtils.js') } });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, n => n === 'three' ? THREE : require(n)); return m.exports;
}
const da = f => fs.existsSync(path.join(wurzel, 'src/duell', f)), mitSitzung = da('sitzung.js') && da('bot.js');
const M = esm(`export * as L from './linie.js'; export * as R from './duell/rennen.js'; export * as G from './duell/gefecht.js'; export * as Z from './duell/zustand.js';`
  + (mitSitzung ? ` export * as B from './duell/bot.js'; export * as N from './duell/netz.js'; export * as S from './duell/sitzung.js';` : ''));
const { L, R, G, Z } = M, { GEFECHT, RENNEN, BOT } = Z;
const P = require('./drohnen/physik.cjs'), F = P.neu();                 // echte Drohne v8, Modi R3, Welt w8 aus src/game.js
const { Vector3, Quaternion } = THREE;
// Gemeinsame Uhr der Prüfung (ms) und fester Zufall
const uhr = { t: 0 }, jetzt = () => uhr.t;
const zufallAus = saat => { let s = saat >>> 0; return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; };
// Leere Welt mit Boden auf 0 (w8 aus game.js), wahlweise mit einer Wand
const leereWelt = () => { const w = new F.w8(); w.height = () => 0; return w; };
// Effekte und Ton nur mitschreiben
const mitschrift = () => { const e = { schuesse: [], einschlaege: [], explosionen: [], toene: [] }; return { e, fx: { schuss: (a, b, eigen) => e.schuesse.push({ a: a.clone(), b: b.clone(), eigen }), einschlag: p => e.einschlaege.push(p.clone()), explosion: p => e.explosionen.push(p.clone()) },
  ton: new Proxy({}, { get: (_, k) => () => e.toene.push(k) }) }; };

// ================================================================ Gefecht
if (will('gefecht')) {
  // Zwei Geräte A und B, Nachrichten als JSON über eine Warteschlange (wie über das Netz). gA = was A von B sieht, gB umgekehrt (ohne Verzug)
  const paar = (welt = leereWelt()) => {
    const post = [], kanal = an => ({ senden: obj => post.push([an, JSON.parse(JSON.stringify(obj))]) });
    const a = new G.Gefecht({ sitzung: kanal('b'), welt, jetzt, spawnIch: [0, 10, 0, 0], spawnEr: [0, 10, -50, 180], zufall: zufallAus(1) });
    const b = new G.Gefecht({ sitzung: kanal('a'), welt, jetzt, spawnIch: [0, 10, -50, 180], spawnEr: [0, 10, 0, 0], zufall: zufallAus(2) });
    const gA = { p: new Vector3(0, 10, -50), q: new Quaternion(), f: 0, sichtbar: true }, gB = { p: new Vector3(0, 10, 0), q: new Quaternion(), f: 0, sichtbar: true };
    const zustellen = () => { while (post.length) { const [an, m] = post.shift(); (an === 'a' ? a : b).empfangen(m); } };
    const posA = new Vector3(0, 10, 0), blickA = new Vector3(0, 0, -1), posB = new Vector3(0, 10, -50), blickB = new Vector3(0, 0, 1);
    // Ein Bild auf beiden Geräten: Bits wie über {t:'z'}, dann Zustellung
    const bild = (optA = {}, optB = {}, ms = 1000 / 60) => {
      uhr.t += ms; gA.f = b.bits(); gB.f = a.bits();
      a.bild(ms / 1000, { kameraPos: posA, kameraBlick: blickA, gegner: gA, ...optA }); b.bild(ms / 1000, { kameraPos: posB, kameraBlick: blickB, gegner: gB, ...optB }); zustellen();
    };
    uhr.t = 10000; a.start(uhr.t + 1000); b.start(uhr.t + 1000); bild({}, {}, 1000);
    return { a, b, gA, gB, bild, zustellen, post, posA, blickA, posB };
  };
  const bisAbschuss = (s, feuerA = true) => { let n = 0; const p0 = s.a.punkteIch; while (s.a.punkteIch === p0 && n++ < 600) s.bild({ feuer: feuerA }); return n; };
  {
    const s = paar(), { e, fx, ton } = mitschrift();
    s.bild({ feuer: true, effekte: fx, ton });
    pruefe('gefecht_schaden', s.b.schildIch === GEFECHT.schild - GEFECHT.schaden && s.a.schildEr === s.b.schildIch && e.schuesse.length === 1 && e.schuesse[0].eigen && e.toene.includes('treffer'),
      { schildB: s.b.schildIch, schildErA: s.a.schildEr, schuesse: e.schuesse.length, toene: e.toene });
  }
  {
    // Dauerfeuer überhitzt nach 34 Schüssen (0,03 je Schuss, beim Feuern keine Kühlung), danach kein Schuss bis 0,4; Kühlung 0,35 je s
    const s = paar(), { e, fx } = mitschrift(); s.gA.p.set(0, 10, -150); s.gA.sichtbar = false;
    let n = 0; while (!s.a.ueberhitzt && n++ < 600) s.bild({ feuer: true, effekte: fx });
    const schuesse = e.schuesse.length, t0 = uhr.t;
    for (let i = 0; i < 30; i++) s.bild({ feuer: true, effekte: fx });
    const waehrend = e.schuesse.length - schuesse;
    while (s.a.ueberhitzt && uhr.t - t0 < 5000) s.bild({ feuer: true, effekte: fx });
    const frei = (uhr.t - t0) / 1000, soll = (1 - GEFECHT.wiederFreiBei) / GEFECHT.kuehlungJeS;
    s.bild({ feuer: true, effekte: fx });
    pruefe('gefecht_ueberhitzung', schuesse === 34 && waehrend === 0 && nahe(frei, soll, .05) && e.schuesse.length > schuesse, { schuesse, waehrendUeberhitzt: waehrend, freiNachS: +frei.toFixed(3), sollS: +soll.toFixed(3), dauerfeuerS: +(n / 60).toFixed(2) });
  }
  {
    // Abschuss: B zählt selbst (eigene Feststellung), A nur aus {t:'abschuss'}; Wrack 3 s, dann Wiedereinstieg mit Schutz 2 s am eigenen Start
    const s = paar(), neu = []; s.b.bei('neu', p => neu.push([uhr.t, p]));
    const n = bisAbschuss(s), tAb = uhr.t;
    const gleich = s.a.punkteIch === 1 && s.b.punkteEr === 1 && s.a.punkteEr === 0 && s.b.punkteIch === 0;
    pruefe('gefecht_abschuss_beidseitig', gleich && s.b.wrack && s.a.schildEr === 0 && n <= 17 * 5 + 2, { bilder: n, A: [s.a.punkteIch, s.a.punkteEr], B: [s.b.punkteIch, s.b.punkteEr], wrackB: s.b.wrack });
    // im Wrack zählt kein Treffer
    s.a.senden({ t: 'treffer', s: 6 }); s.zustellen(); const imWrack = s.b.schildIch;
    while (s.b.wrack && uhr.t - tAb < 4000) s.bild();
    const wrackMs = uhr.t - tAb;
    pruefe('gefecht_wrack_3s', nahe(wrackMs, GEFECHT.wrackMs, 20) && imWrack === 0 && neu.length === 1 && neu[0][1].join() === s.b.spawnIch.join() && s.b.schutz && s.b.schildIch === 100 && s.a.schildEr === 100,
      { wrackMs: Math.round(wrackMs), neu: neu.map(x => x[1]), schutz: s.b.schutz, schildB: s.b.schildIch, schildErA: s.a.schildEr });
    // Schutz: A sieht Bit 8 und trifft nicht; ein verspäteter Treffer zählt drüben auch nicht. Nach 2 s wieder verwundbar
    const tSchutz = uhr.t; let treffer = 0; s.a.bei('treffer', () => treffer++);
    while (uhr.t - tSchutz < GEFECHT.schutzMs - 20) { s.bild({ feuer: true }); s.a.senden({ t: 'treffer', s: 6 }); s.zustellen(); }
    const trefferImSchutz = treffer, schildNachSchutz = s.b.schildIch;
    while (s.b.schutz && uhr.t - tSchutz < 3000) s.bild();
    const schutzMs = uhr.t - tSchutz;
    for (let i = 0; i < 6; i++) s.bild({ feuer: true });
    pruefe('gefecht_schutz_2s', nahe(schutzMs, GEFECHT.schutzMs, 20) && trefferImSchutz === 0 && schildNachSchutz === 100 && s.b.schildIch < 100, { schutzMs: Math.round(schutzMs), trefferImSchutz, schildNachSchutz, schildDanach: s.b.schildIch });
  }
  {
    // Ende bei 5 Abschüssen: beide Seiten gleich, A gewinnt
    const s = paar(); let ende = 0; s.a.bei('ende', () => ende++); s.b.bei('ende', () => ende++);
    for (let k = 0; k < 5; k++) { bisAbschuss(s); while (s.b.wrack || s.b.schutz) s.bild(); }
    const ea = s.a.ergebnis, eb = s.b.ergebnis;
    pruefe('gefecht_ende_5', s.a.vorbei && s.b.vorbei && ea?.sieger === 'ich' && eb?.sieger === 'er' && ea.punkteIch === 5 && eb.punkteEr === 5 && ea.punkteEr === 0 && ende === 2, { a: ea, b: eb });
  }
  {
    // Ende nach 3:00 in der gemeinsamen Uhr; 1:0 gewinnt, 1:1 unentschieden
    const s = paar(); bisAbschuss(s);
    while (!s.a.vorbei && uhr.t < s.a.los + GEFECHT.rundeMs + 1000) s.bild({}, {}, 250);
    const ea = s.a.ergebnis, eb = s.b.ergebnis;
    pruefe('gefecht_ende_zeit', ea?.grund === 'Zeit um' && eb?.grund === 'Zeit um' && ea.sieger === 'ich' && eb.sieger === 'er' && s.a.restMs === 0 && nahe(uhr.t - s.a.los, GEFECHT.rundeMs, 250), { a: ea, b: eb, nachMs: uhr.t - s.a.los });
    const u = paar(); bisAbschuss(u);
    while (u.b.wrack || u.b.schutz) u.bild();
    let n = 0; const p0 = u.b.punkteIch; while (u.b.punkteIch === p0 && n++ < 600) u.bild({}, { feuer: true });
    while (!u.a.vorbei && uhr.t < u.a.los + GEFECHT.rundeMs + 1000) u.bild({}, {}, 250);
    pruefe('gefecht_unentschieden', u.a.ergebnis?.sieger === 'keiner' && u.b.ergebnis?.sieger === 'keiner' && u.a.ergebnis.punkteIch === 1 && u.a.ergebnis.punkteEr === 1, { a: u.a.ergebnis, b: u.b.ergebnis });
  }
  {
    // Abschuss kurz vor dem Ende, Meldung kommt erst nach dem Ende drüben an: zählt trotzdem auf beiden Seiten
    const s = paar(); for (let i = 0; i < 16; i++) { s.a.senden({ t: 'treffer', s: 6 }); s.zustellen(); }
    uhr.t = s.a.los + GEFECHT.rundeMs - 5; s.a.senden({ t: 'treffer', s: 6 }); s.b.empfangen(JSON.parse(JSON.stringify(s.post.pop()[1])));
    const spaet = s.post.splice(0); uhr.t += 10; s.a.bild(0, {}); s.b.bild(0, {});
    for (const [an, m] of spaet) (an === 'a' ? s.a : s.b).empfangen(m); s.zustellen();
    pruefe('gefecht_spaete_meldung', s.a.vorbei && s.b.vorbei && s.a.ergebnis.punkteIch === 1 && s.b.ergebnis.punkteEr === 1 && s.a.ergebnis.sieger === 'ich' && s.b.ergebnis.sieger === 'er', { a: s.a.ergebnis, b: s.b.ergebnis });
  }
  {
    // Absturz (Wunsch vom 25.12.): ein Punkt für den Gegner auf beiden Seiten, im Wrack kein zweiter, Meldungen mit dem neuen Stand
    const s = paar(), mA = [], mB = []; s.a.bei('absturz', p => mA.push(p)); s.b.bei('gegnerAbsturz', p => mB.push(p));
    s.bild(); const erster = s.a.absturz(), zweiter = s.a.absturz(); s.zustellen();
    const eins = { erster, zweiter, A: [s.a.punkteIch, s.a.punkteEr], B: [s.b.punkteIch, s.b.punkteEr], mA, mB, wrack: s.a.wrack };
    pruefe('gefecht_absturz_punkt', erster && !zweiter && eins.A.join() === '0,1' && eins.B.join() === '1,0' && mA.join() === '1' && mB.join() === '1' && s.a.wrack && !s.a.vorbei, eins);
    // jeder Absturz nach dem Wiedereinstieg zählt (auch im Schutz: der schützt nur vor Treffern); fünf beenden die Runde mit „5 Punkte“, danach zählt keiner mehr
    for (let k = 1; k < 5; k++) { while (s.a.wrack) s.bild(); s.a.absturz(); s.zustellen(); }
    const ea = s.a.ergebnis, eb = s.b.ergebnis, danach = s.a.absturz();
    pruefe('gefecht_absturz_ende_5', s.a.vorbei && s.b.vorbei && ea?.sieger === 'er' && eb?.sieger === 'ich' && ea.punkteEr === 5 && eb.punkteIch === 5 && ea.punkteIch === 0 && ea.grund === '5 Punkte' && eb.grund === '5 Punkte' && !danach && s.a.punkteEr === 5,
      { a: ea, b: eb, danach });
    // Absturz kurz vor dem Ende, die Meldung kommt erst nach dem Ende drüben an: zählt trotzdem auf beiden Seiten (wie ein später Abschuss)
    const u = paar(); uhr.t = u.a.los + GEFECHT.rundeMs - 5; u.a.absturz(); const spaet = u.post.splice(0); uhr.t += 10; u.a.bild(0, {}); u.b.bild(0, {});
    for (const [an, m] of spaet) (an === 'a' ? u.a : u.b).empfangen(m); u.zustellen();
    pruefe('gefecht_absturz_spaet', u.a.vorbei && u.b.vorbei && u.a.ergebnis.punkteEr === 1 && u.b.ergebnis.punkteIch === 1 && u.a.ergebnis.sieger === 'er' && u.b.ergebnis.sieger === 'ich', { a: u.a.ergebnis, b: u.b.ergebnis });
  }
  {
    // Autofeuer: Gegner 3° neben dem Fadenkreuz (Kegel 2,5° + Winkel der Kugel = 4,56° auf 50 m) feuert, 6° nicht, hinter einer Wand nicht
    const auf = (grad, welt) => { const s = paar(welt), { e, fx } = mitschrift(); s.gA.p.set(50 * Math.sin(grad * Math.PI / 180), 10, -50 * Math.cos(grad * Math.PI / 180)); for (let i = 0; i < 12; i++) s.bild({ autofeuer: true, effekte: fx }); return e.schuesse.length; };
    const wand = leereWelt(); wand.add([[-20, -25], [20, -25], [20, -24], [-20, -24]], 0, 40, 'Wand');
    const a3 = auf(3), a6 = auf(6), aw = auf(0, wand);
    pruefe('gefecht_autofeuer_kegel', a3 >= 2 && a6 === 0 && aw === 0, { schuesse3Grad: a3, schuesse6Grad: a6, hinterWand: aw, kegelGrad: +(GEFECHT.autofeuerGrad + Math.atan(GEFECHT.kugel / 50) * 180 / Math.PI).toFixed(2) });
  }
  {
    // Sicht: Wand 25 m vor A, Gegner 50 m dahinter. Kein Treffer, die Leuchtspur endet an der Wand
    const wand = leereWelt(); wand.add([[-20, -25], [20, -25], [20, -24], [-20, -24]], 0, 40, 'Wand');
    const s = paar(wand), { e, fx } = mitschrift(); let treffer = 0; s.a.bei('treffer', () => treffer++);
    for (let i = 0; i < 12; i++) s.bild({ feuer: true, effekte: fx });
    const ende = e.schuesse.map(x => +x.b.distanceTo(s.posA).toFixed(1));
    pruefe('gefecht_sicht_wand', treffer === 0 && s.b.schildIch === 100 && ende.length >= 2 && ende.every(d => d >= 24 && d <= 27) && e.einschlaege.length === e.schuesse.length, { treffer, schildB: s.b.schildIch, spurEndeM: ende.slice(0, 4) });
    const frei = paar(), m2 = mitschrift(); for (let i = 0; i < 12; i++) frei.bild({ feuer: true, effekte: m2.fx });
    pruefe('gefecht_sicht_frei', frei.b.schildIch < 100 && m2.e.schuesse.every(x => nahe(x.b.distanceTo(frei.posA), 50 - GEFECHT.kugel, .5)), { schildB: frei.b.schildIch, spurEndeM: m2.e.schuesse.slice(0, 3).map(x => +x.b.distanceTo(frei.posA).toFixed(2)) });
  }
  {
    // Pause: unverwundbar, schießt nicht. Wer schießt, verliert den Schutz. Doppelt Zugestelltes zählt einmal
    const s = paar(); s.bild({}, { pause: true }); for (let i = 0; i < 20; i++) s.bild({ feuer: true }, { pause: true, feuer: true });
    const inPause = s.b.schildIch, bSchuss = s.a.schildEr;
    const t = paar(); Object.assign(t.b, { schutz: true, schutzBis: uhr.t + 5000 }); t.bild({}, { feuer: true });
    const u = paar(); u.a.senden({ t: 'treffer', s: 6 }); const m = JSON.parse(JSON.stringify(u.post[0][1])); u.zustellen(); u.b.empfangen(m); u.zustellen();
    pruefe('gefecht_pause_schutz_doppelt', inPause === 100 && bSchuss === 100 && !t.b.schutz && u.b.schildIch === 94, { schildInPause: inPause, schildAvonB: bSchuss, schutzNachSchuss: t.b.schutz, einmalGezaehlt: u.b.schildIch });
  }
  {
    // Startpunkte fürs Gefecht auf der Strecke: 120 m auseinander, mit Blick zueinander
    const st = { laenge: 400, punktBei: s => ({ p: [0, 5, -s], t: [0, 0, -1] }) }, [a, b] = G.gefechtStarts(st);
    pruefe('gefecht_starts', a.join() === '0,5,-140,0' && b.join() === '0,5,-260,180', { a, b });
  }
}

// ================================================================ Rennen
if (will('rennen')) {
  // Gerade Probestrecke nach −z: Ring k bei z = −25·k, Radius 4 (Fang 6 m), Start 2 m davor
  const probe = { id: 'probe', name: 'Probe', radius: 4, start: [0, 5, 2, 0], laenge: 200, ringe: Array.from({ length: 9 }, (_, k) => ({ s: 25 * k, c: [0, 5, -25 * k], n: [0, 0, -1] })) };
  const paar = (strecke = probe) => {
    const post = [], kanal = an => ({ senden: obj => post.push([an, JSON.parse(JSON.stringify(obj))]) });
    const a = new R.Rennen({ sitzung: kanal('b'), strecke, jetzt }), b = new R.Rennen({ sitzung: kanal('a'), strecke, jetzt });
    const zustellen = () => { while (post.length) { const [an, m] = post.shift(); (an === 'a' ? a : b).empfangen(m); } };
    uhr.t = 50000; a.start(51000); b.start(51000); return { a, b, zustellen, post };
  };
  // Fliegt von a nach b in Schritten von 0,5 m (je Schritt 1/360 s weiter auf der Uhr)
  const flug = (r, von, nach, zustellen) => { const A = new Vector3(...von), B = new Vector3(...nach), n = Math.ceil(A.distanceTo(B) / .5), p = A.clone(), q = new Vector3(); for (let i = 1; i <= n; i++) { q.lerpVectors(A, B, i / n); uhr.t += 1000 / 360; r.schritt(p, q); p.copy(q); } zustellen?.(); };
  {
    const s = paar(); flug(s.a, [0, 5, 2], [0, 5, -10]); const vorLos = s.a.naechster;
    uhr.t = 51000; flug(s.a, [0, 5, 2], [0, 5, -30]); const nach01 = s.a.naechster;
    // Ring 2 (z −50) 8 m daneben umfliegen, dann durch Ring 3: zählt nicht, der nächste bleibt Ring 2
    flug(s.a, [0, 5, -30], [8, 5, -45]); flug(s.a, [8, 5, -45], [8, 5, -55]); const daneben = s.a.naechster;
    flug(s.a, [8, 5, -55], [0, 5, -60]); flug(s.a, [0, 5, -60], [0, 5, -80]); const durch3 = s.a.naechster, tDurch3 = s.a.rennzeit();
    // zurück (von hinten durch die Ebene zählt nicht) und mittig durch Ring 2, dann noch einmal durch Ring 3
    flug(s.a, [0, 5, -80], [3, 5, -45]); const zurueck = s.a.naechster; flug(s.a, [3, 5, -45], [3, 5, -78]);
    pruefe('rennen_reihenfolge', vorLos === 0 && nach01 === 2 && daneben === 2 && durch3 === 2 && zurueck === 2 && s.a.naechster === 4, { vorLos, nach01, daneben, durch3, zurueck, danach: s.a.naechster });
    pruefe('rennen_verfehlt_zaehlt_nicht', daneben === 2 && s.a.ringIch[2] > tDurch3, { ring2Ms: s.a.ringIch[2], erstDurchRing3Ms: Math.round(tDurch3) });
  }
  {
    // Zielzeit = Zieldurchstoß − LOS in der gemeinsamen Uhr; Wrack hält die Uhr nicht an; Respawn am letzten Ring mit Kurs entlang der Strecke
    const s = paar(), neu = []; s.a.bei('neu', p => neu.push(p));
    uhr.t = 51000; flug(s.a, [0, 5, 2], [0, 5, -60], s.zustellen);
    s.a.absturz(); const tAb = uhr.t; while (!neu.length && uhr.t - tAb < 3000) { uhr.t += 1000 / 60; s.a.bild(); }
    const wrackMs = uhr.t - tAb, rz = s.a.rennzeit();
    pruefe('rennen_respawn_letzter_ring', neu.length === 1 && neu[0].join() === '0,5,-50,0' && nahe(wrackMs, RENNEN.wrackMs, 20) && nahe(rz, uhr.t - 51000, 1), { neu, wrackMs: Math.round(wrackMs), rennzeit: Math.round(rz) });
    // Kurs aus der Ringnormalen: Strecke nach +x = 90°, nach +z = 180°
    const quer = { ...probe, ringe: [{ s: 0, c: [0, 5, 0], n: [1, 0, 0] }, { s: 25, c: [25, 5, 0], n: [1, 0, 0] }] }, q = new R.Rennen({ strecke: quer, jetzt }); q.start(uhr.t - 10); q.naechster = 1;
    const sued = { ...probe, ringe: [{ s: 0, c: [0, 5, 0], n: [0, 0, 1] }, { s: 25, c: [0, 5, 25], n: [0, 0, 1] }] }, w = new R.Rennen({ strecke: sued, jetzt }); w.start(uhr.t - 10); w.naechster = 1;
    pruefe('rennen_respawn_kurs', q.respawnPunkt()[3] === 90 && w.respawnPunkt()[3] === 180 && new R.Rennen({ strecke: probe, jetzt }).respawnPunkt().join() === probe.start.join(), { ost: q.respawnPunkt(), sued: w.respawnPunkt() });
    let soll = null; s.a.bei('ziel', () => { soll = Math.round(uhr.t - 51000); });
    s.a.bild(); flug(s.a, [0, 5, -50], [0, 5, -210], s.zustellen); const zeit = s.a.zeitIch;
    pruefe('rennen_zielzeit', s.a.imZiel && Math.abs(zeit - soll) <= 3 && s.b.zeitEr === zeit && s.b.imZielEr && !s.a.vorbei, { zeit, soll, zeitErB: s.b.zeitEr });
  }
  {
    // Platz und Abstand: A an Ring 2 bei 10 s, B bei 12 s; dann A an Ring 3 bei 20 s, B noch nicht: bei 23 s live −3 s / +3 s
    const s = paar(); s.a.empfangen({ t: 'ring', k: 0, um: 100, nr: 1 }); s.b.empfangen({ t: 'ring', k: 0, um: 150, nr: 1 });
    Object.assign(s.a, { naechster: 3 }); s.a.ringIch.set([150, 5000, 10000], 0); s.b.empfangen({ t: 'ring', k: 1, um: 5000, nr: 2 }); s.b.empfangen({ t: 'ring', k: 2, um: 10000, nr: 3 });
    Object.assign(s.b, { naechster: 3 }); s.b.ringIch.set([100, 5500, 12000], 0); s.a.empfangen({ t: 'ring', k: 1, um: 5500, nr: 2 }); s.a.empfangen({ t: 'ring', k: 2, um: 12000, nr: 3 });
    uhr.t = 51000 + 15000; s.a.bild(); s.b.bild(); const gleich = [s.a.platz, +s.a.abstandS.toFixed(3), s.b.platz, +s.b.abstandS.toFixed(3)];
    s.a.naechster = 4; s.a.ringIch[3] = 20000; s.b.empfangen({ t: 'ring', k: 3, um: 20000, nr: 4 });
    uhr.t = 51000 + 23000; s.a.bild(); s.b.bild(); const live = [s.a.platz, +s.a.abstandS.toFixed(3), s.b.platz, +s.b.abstandS.toFixed(3)];
    pruefe('rennen_platz_abstand', gleich.join() === '1,-2,2,2' && live.join() === '1,-3,2,3', { ringGleich: gleich, live });
  }
  {
    // Nachzeit: A im Ziel, B nicht. 30 s später ist das Rennen aus: A gewinnt, B „nicht im Ziel“; eine Zielzeit innerhalb der Frist, die spät ankommt, zählt noch
    const s = paar(); uhr.t = 51000; flug(s.a, [0, 5, 2], [0, 5, -210], s.zustellen); const za = s.a.zeitIch;
    const frist = 51000 + za + RENNEN.nachzeitMs; uhr.t = frist - 1; s.a.bild(); s.b.bild(); s.zustellen(); const vorher = s.a.vorbei || s.b.vorbei;
    uhr.t = frist; s.a.bild(); s.b.bild(); s.zustellen();
    const ea = s.a.ergebnis, eb = s.b.ergebnis;
    pruefe('rennen_nachzeit', !vorher && s.a.vorbei && s.b.vorbei && ea.sieger === 'ich' && ea.zeitEr === null && eb.sieger === 'er' && eb.zeitIch === null && eb.zeitEr === za && ea.grund === 'Gegner nicht im Ziel' && eb.grund === 'Nicht im Ziel', { a: ea, b: eb });
    s.a.empfangen({ t: 'ziel', zeit: za + RENNEN.nachzeitMs - 2, nr: 999 });
    const spaet = s.a.ergebnis; s.a.empfangen({ t: 'ziel', zeit: za + RENNEN.nachzeitMs + 500, nr: 1000 });
    pruefe('rennen_nachzeit_spaete_zielzeit', spaet.zeitEr === za + RENNEN.nachzeitMs - 2 && spaet.sieger === 'ich' && s.a.ergebnis.zeitEr === null, { spaet, zuSpaet: s.a.ergebnis });
  }
  {
    // Beide im Ziel: schnellere Zeit gewinnt, auf beiden Seiten gleich; gleiche Millisekunde unentschieden
    const s = paar(); uhr.t = 51000; const pa = [0, 5, 2], pz = [0, 5, -210];
    flug(s.a, pa, pz); const ta = uhr.t; uhr.t = 51000; flug(s.b, pa, pz); uhr.t = ta + 1500; s.zustellen(); s.a.bild(); s.b.bild();
    pruefe('rennen_beide_im_ziel', s.a.vorbei && s.b.vorbei && s.a.ergebnis.sieger === 'keiner' && s.b.ergebnis.sieger === 'keiner' && s.a.ergebnis.zeitIch === s.b.ergebnis.zeitEr, { a: s.a.ergebnis, b: s.b.ergebnis });
    const u = paar(); uhr.t = 51000; flug(u.a, pa, pz); uhr.t = 51000 + 700; flug(u.b, pa, pz); u.zustellen(); u.a.bild(); u.b.bild();
    pruefe('rennen_schneller_gewinnt', u.a.ergebnis?.sieger === 'ich' && u.b.ergebnis?.sieger === 'er' && u.b.ergebnis.zeitIch - u.a.ergebnis.zeitIch === 700, { a: u.a.ergebnis, b: u.b.ergebnis });
  }
  {
    // N5 (Teil B, 25.12.): A ist nach 20 s im Ziel, B noch bei Ring 0; 10 s später verlässt A das Duell ({t:'aufgegeben'}). Die Zeiten entscheiden: A gewinnt auch bei B.
    // Gegenproben: Wer nicht im Ziel war und aufgibt, verliert; wer selbst schon im Ziel ist, gewinnt bei Aufgabe des anderen wie bisher
    const s = paar(); uhr.t = 51000 + 20000; s.b.empfangen({ t: 'ziel', zeit: 20000, nr: 1 }); uhr.t += 10000; s.b.bild(); const offen = !s.b.vorbei;
    s.b.empfangen({ t: 'aufgegeben' }); const nachZiel = s.b.ergebnis;
    const u = paar(); uhr.t = 51000 + 15000; u.b.bild(); u.b.empfangen({ t: 'aufgegeben' }); const ohneZiel = u.b.ergebnis;
    const w = paar(); uhr.t = 51000; flug(w.b, [0, 5, 2], [0, 5, -210]); w.b.empfangen({ t: 'aufgegeben' }); const selbstImZiel = w.b.ergebnis;
    pruefe('rennen_aufgabe_nach_ziel', offen && nachZiel?.sieger === 'er' && nachZiel.zeitEr === 20000 && nachZiel.zeitIch === null && nachZiel.grund === 'Gegner hat das Duell verlassen'
      && ohneZiel?.sieger === 'ich' && ohneZiel.zeitIch === null && ohneZiel.grund === 'Gegner hat aufgegeben' && selbstImZiel?.sieger === 'ich' && selbstImZiel.zeitIch === w.b.zeitIch && selbstImZiel.zeitIch > 0,
      { nachZiel, ohneZiel, selbstImZiel });
  }
  {
    // Schnittstelle 6: nachzeitBis = LOS + erste Zielzeit + RENNEN.nachzeitMs in lokaler Zeit, auf beiden Seiten gleich, vorher null; genau dann endet das Rennen
    const ohneLos = new R.Rennen({ strecke: probe, jetzt }).nachzeitBis, s = paar(); const vorZiel = [s.a.nachzeitBis, s.b.nachzeitBis];
    uhr.t = 51000; flug(s.a, [0, 5, 2], [0, 5, -210], s.zustellen); const za = s.a.zeitIch, soll = 51000 + za + RENNEN.nachzeitMs, bis = [s.a.nachzeitBis, s.b.nachzeitBis];
    uhr.t = soll - 1; s.a.bild(); s.b.bild(); const offen = !s.a.vorbei && !s.b.vorbei; uhr.t = soll; s.a.bild(); s.b.bild();
    // B kommt zuerst ins Ziel: die Frist ab seiner Zeit, auf A aus der Nachricht {t:'ziel'}
    const u = paar(); uhr.t = 51000 + 500; flug(u.b, [0, 5, 2], [0, 5, -210], u.zustellen); const zb = u.b.zeitIch;
    pruefe('rennen_nachzeit_bis', ohneLos === null && vorZiel.every(v => v === null) && bis.every(v => v === soll) && offen && s.a.vorbei && s.b.vorbei && s.b.ergebnis.grund === 'Nicht im Ziel'
      && u.a.nachzeitBis === 51000 + zb + RENNEN.nachzeitMs && u.b.nachzeitBis === u.a.nachzeitBis,
      { ohneLos, vorZiel, nachzeitBis: bis, soll, zielA: za, endeBeiSoll: s.a.vorbei, zielB: zb, bisA: u.a.nachzeitBis });
  }
}

// ================================================================ Zusätze in src/linie.js mit echten Linien
// Tore des Parcours aus src/game.js (M8), wie Linie.anbinden sie im Spiel bekommt
const tore = (() => { const t = fs.readFileSync(path.join(wurzel, 'src/game.js'), 'utf8'), i = t.indexOf('M8 = ['), j = t.indexOf('],\n  O2 =', i); return new Function('return ' + t.slice(i + 5, j + 1))().map(([x, y, z]) => ({ x, y, z })); })();
const drohneSpiel = { p: new Vector3(), q: new Quaternion(), elapsed: 0 }, einstellungen = { profile: 'fpvS', linien: {} };
L.anbinden({ drohne: drohneSpiel, einstellungen, modi: F.R3, parcours: () => ({ tore, start: [0, 5, 170, 0] }), rennzeit: () => null, zustand: () => 'menu', neuZeichnen() {}, menueNeu() {}, speichern() {} }, F.blatt.blatt);
const opt = { Drohne: F.v8, einstellungen: P.EINSTELLUNGEN, modi: F.R3 };
// Alle Linien aller Karten (Platz 0 … 5) wie im Spiel: { platz, id, st: Duellstrecke, innen: aufbereitete Linie }. Lädt jede Karte; danach ist Duisburg (5) geladen
const alleLinien = async () => { const r = []; for (let platz = 0; platz < 6; platz++) { await L.karteGeladen(platz); for (const innen of L.pruefzugang.strecken()) r.push({ platz, id: innen.id, st: L.duellStrecke(innen.id), innen }); } return r; };
const MIT_LAGEREGELUNG = Object.keys(F.R3).filter(k => F.R3[k].speed);
// Leere Welt ohne Kartenrand, Decke und Boden (Linien liegen teils außerhalb ±600 m)
const weiteWelt = () => Object.assign(new F.w8(), { height: () => -1e4, bounds: [1e6, 1e6], ceiling: 1e6 });
// Röhre = die schlechteste Welt, die pruefen() noch zulässt (Gegenprüfung 25.12.): alle 2 m Quader 3 m neben, über und unter der Linie, in eng-Abschnitten 1,5 m.
// Jeder Quader hält zu allen Linienpunkten im Umkreis von 14 m mindestens soll − 0,05 m, sonst fällt er weg (Kurven, Kreuzungen)
function roehre(innen) {
  const k = innen.kurve, engIn = s => innen.eng.some(([a, b]) => s >= a && s <= b), w = weiteWelt(), P = new Vector3(), T = new Vector3(), N = new Vector3();
  for (let s = 0; s <= k.laenge; s += 2) {
    const soll = engIn(s) ? 1.5 : 3, i = Math.round(s / k.ds); P.fromArray(k.pos, 3 * i); T.set(k.tan[3 * i], 0, k.tan[3 * i + 2]).normalize(); N.set(-T.z, 0, T.x);
    const rechteck = (q, laenge, breite) => [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => [P.x + N.x * (q + v * breite / 2) + T.x * u * laenge / 2, P.z + N.z * (q + v * breite / 2) + T.z * u * laenge / 2]);
    for (const [flaeche, unten, oben, name] of [[rechteck(soll + .5, 2, 1), P.y - soll - 3, P.y + soll + 3, 'Wand'], [rechteck(-soll - .5, 2, 1), P.y - soll - 3, P.y + soll + 3, 'Wand'],
      [rechteck(0, 2, 2 * soll), P.y + soll, P.y + soll + 3, 'Decke'], [rechteck(0, 2, 2 * soll), P.y - soll - 3, P.y - soll, 'Boden']]) {
      const t = weiteWelt(); t.add(flaeche, unten, oben, name); let frei = true;
      for (let j = 0; j < k.n && frei; j++) {
        const x = k.pos[3 * j], y = k.pos[3 * j + 1], z = k.pos[3 * j + 2];
        if (Math.abs(x - P.x) <= 14 && Math.abs(y - P.y) <= 14 && Math.abs(z - P.z) <= 14) frei = L.pruefzugang.frei(t, x, y, z, (engIn(j * k.ds) ? 1.5 : 3) - .05);
      }
      if (frei) w.add(flaeche, unten, oben, name);
    }
  }
  return w;
}
// Abstand zur Linie wie der Lauf im Spiel (sucht um den letzten Ort, verloren auf der ganzen Linie): spur.abw in m, spur.s = Bogen. Nach jedem Bild fortschritt(p, 0)
const spurAuf = (innen, p) => { const n = innen.kurve.n, sp = new L.Lauf(innen, { v: new Float64Array(n), t: new Float64Array(n), zeit: 1 }, true); sp.fortschritt(p, 0); return sp; };

(async () => {
  const strecken = {};
  if (will('linie') || will('lotse') || will('bot') || will('stufen')) {
    // innen = aufbereitete Linie, wie autopilot() sie nimmt
    const innen = id => L.pruefzugang.strecken().find(s => s.id === id);
    await L.karteGeladen(4); strecken.parcours = { liste: L.duellStrecken(), st: L.duellStrecke('tormitten'), innen: innen('tormitten') };
    await L.karteGeladen(2); strecken.teufelsberg = { liste: L.duellStrecken(), radom: L.duellStrecke('radomrunde'), turm: L.duellStrecke('turmdurchflug'), innen: innen('radomrunde') };
  }
  if (will('linie')) {
    const p = strecken.parcours, st = p.st, r0 = st.ringe[0], rz = st.ringe.at(-1);
    pruefe('linie_parcours_strecke', p.liste.length === 1 && p.liste[0].id === 'tormitten' && p.liste[0].name === 'Tormitten' && st.ringe.length === Math.max(1, Math.round(st.laenge / 25)) + 1
      && r0.c.join() === '0,5,148' && rz.c.join() === '-22,5,255' && st.start.map(v => +v.toFixed(1)).join() === '0,5,150,0' && Array.isArray(r0.n) && r0.n.length === 3,
      { liste: p.liste, ringe: st.ringe.length, laenge: +st.laenge.toFixed(1), start: st.start.map(v => +v.toFixed(2)), ring0: r0.c, ziel: rz.c });
    const t = strecken.teufelsberg, pb = t.radom.punktBei(0), pm = t.radom.punktBei(t.radom.laenge / 2);
    pruefe('linie_teufelsberg_strecken', t.liste.map(x => x.id).join() === 'radomrunde,turmdurchflug' && t.radom.start[3] === 111 && t.turm.start[3] === 186 && t.radom.radius === 4 && t.turm.radius === 3
      && t.radom.ringe.length === Math.round(t.radom.laenge / 25) + 1 && pb.p.every((v, i) => nahe(v, t.radom.ringe[0].c[i], 1e-6)) && nahe(Math.hypot(...pm.t), 1, 1e-6) && t.radom.vorgabe('fpvS') > 10,
      { radom: { ringe: t.radom.ringe.length, laenge: +t.radom.laenge.toFixed(1), start: t.radom.start.map(v => +v.toFixed(1)), vorgabe: +t.radom.vorgabe('fpvS').toFixed(2) }, turm: { ringe: t.turm.ringe.length, start: t.turm.start.map(v => +v.toFixed(1)) } });
    pruefe('linie_gleiches_objekt', L.duellStrecke('radomrunde') === t.radom && L.duellStrecke('gibtsnicht') === null);
    // Duellmodus: Übungslinie gewählt → im Duell ruhen Lauf und Geister, nur Band und Ringe der Duellstrecke; danach wie vorher
    einstellungen.linien.teufelsberg = 'radomrunde'; await L.karteGeladen(2); const Z0 = L.pruefzugang, szene = Z0.szene;
    const radom = L.duellStrecke('radomrunde'), uebung = Z0.teile();
    const vorher = { start: L.neuerLauf([1, 2, 3, 4]), lauf: !!Z0.lauf() };
    L.duellModus(true);
    const imDuell = { start: L.neuerLauf([1, 2, 3, 4]).join(), lauf: Z0.lauf(), sichtbar: uebung.g.visible, an: L.an() };
    L.duellZeigen(radom, 3); drohneSpiel.p.set(...radom.punktBei(40).p); L.bild(1 / 60);
    const gruppe = szene.children.find(c => c.name === 'duell_linie'), ringe = gruppe?.children.find(c => c.name === 'linie_ringe'), band = gruppe?.children.find(c => c.name === 'linie_band');
    const u = { naechster: ringe?.material.uniforms.uNaechster.value, uS: band?.material.uniforms.uS.value, kinder: gruppe?.children.map(c => c.name) };
    drohneSpiel.p.set(...radom.punktBei(140).p); L.bild(1 / 60); const uVorbei = band?.material.uniforms.uS.value;
    L.duellZeigen(null); const weg = !szene.children.some(c => c.name === 'duell_linie');
    L.duellZeigen(radom, 0); L.duellModus(false);
    const danach = { weg: !szene.children.some(c => c.name === 'duell_linie'), sichtbar: uebung.g.visible, start: L.neuerLauf([1, 2, 3, 4]), lauf: !!Z0.lauf() };
    pruefe('linie_duellmodus', vorher.lauf && vorher.start[3] === 111 && imDuell.start === '1,2,3,4' && imDuell.lauf === null && !imDuell.sichtbar && !imDuell.an
      && u.kinder?.join() === 'linie_band,linie_ringe' && nahe(u.naechster, radom.ringe[3].s, 1e-6) && nahe(u.uS, 40, .6) && nahe(uVorbei, radom.ringe[3].s - 1, 1e-6) && weg && danach.weg && danach.sichtbar && danach.start[3] === 111 && danach.lauf,
      { vorher, imDuell, uniforms: u, uSHinterRing3: uVorbei, danach });
  }
  if (will('lotse')) {
    // Lotse = Autopilot schrittweise: mit tempo 1 auf die Millisekunde dieselbe Zeit; mit BOT.tempo rund Vorgabe / BOT.tempo. Leere Welt (Boden 0) und echte Physik
    const welt = leereWelt();
    for (const [name, st, innen] of [['radomrunde', strecken.teufelsberg.radom, strecken.teufelsberg.innen], ['tormitten', strecken.parcours.st, strecken.parcours.innen]]) {
      const a = L.autopilot(innen, { ...opt, welt, profil: 'fpvS' });
      const o = L.lotse(st, { ...opt, welt, profil: 'fpvS', tempo: 1 }); for (let k = 0; !o.fertig && !o.absturz && k < 60 * 300; k++) o.schritt(1 / 60);
      // jeSchritt bekommt jeden Physikschritt (6 je 1/60 s)
      const b = L.lotse(st, { ...opt, welt, profil: BOT.profil, tempo: BOT.tempo }); let schritte = 0, bilder = 0; for (; !b.fertig && !b.absturz && bilder < 60 * 300; bilder++) b.schritt(1 / 60, () => schritte++);
      const q = b.zeit / b.soll;
      pruefe('lotse_' + name, a.fertig && o.fertig && +o.zeit.toFixed(3) === a.zeit && b.fertig && !b.absturz && q > .97 && q < 1.1 && Math.abs(schritte - bilder * 6) <= 6,
        { autopilot: a.zeit, lotse1: o.zeit === null ? null : +o.zeit.toFixed(3), lotseBot: b.zeit === null ? null : +b.zeit.toFixed(2), vorgabe: +b.vorgabe.toFixed(2), soll: +b.soll.toFixed(2), verhaeltnis: +q.toFixed(3), physikschritte: schritte, bilder });
    }
    // Absturz: eine Wand quer über die Linie hält den Lotsen an; neu() setzt ihn an den Start, wenden() fliegt die Linie zurück
    const st = strecken.teufelsberg.radom, w = leereWelt(), { p: m, t: r } = st.punktBei(60), l = Math.hypot(r[0], r[2]), tx = r[0] / l, tz = r[2] / l;
    w.add([[-1, -30], [1, -30], [1, 30], [-1, 30]].map(([a, b]) => [m[0] + tx * a - tz * b, m[2] + tz * a + tx * b]), 0, 300, 'Wand');      // quer zur Linie
    const o = L.lotse(st, { ...opt, welt: () => w, profil: 'fpvS', tempo: BOT.tempo }); for (let k = 0; !o.absturz && k < 60 * 60; k++) o.schritt(1 / 60);
    const grund = o.absturz, steht = o.drohne.p.clone(); o.schritt(1); const ruht = o.drohne.p.distanceTo(steht);
    o.neu(); const amStart = o.drohne.p.toArray().join() === st.start.slice(0, 3).join() && !o.absturz;
    const z = L.lotse(st, { ...opt, welt: leereWelt(), profil: 'fpvS', tempo: BOT.tempo }); for (let k = 0; !z.fertig && k < 60 * 300; k++) z.schritt(1 / 60);
    z.wenden(); for (let k = 0; !z.fertig && !z.absturz && k < 60 * 300; k++) z.schritt(1 / 60);
    const zurueck = z.drohne.p.distanceTo(new Vector3(...st.ringe[0].c));
    pruefe('lotse_absturz_neu_wenden', grund === 'Wand' && ruht === 0 && amStart && z.fertig && !z.vorwaerts && zurueck < 6, { absturz: grund, ruht, amStart, rueckwegFertig: z.fertig, abstandZumStartM: +zurueck.toFixed(2) });

    // S4 (Teil B, 25.12.): Gefecht = pendeln. Die Baumkrone am Teufelsberg steht 8 m hinter dem Anfang der Radom-Runde (Wrack bei −47,5 | 87,4 | −178,1 im Spiel).
    // Hier als Quader in der leeren Welt. Altes Wenden (bot.js vor Teil B: erst bei rest < 2 m) fliegt hinein, der pendelnde Lotse bremst vorher ab und wendet
    const baum = () => { const w = leereWelt(), [x, y, z] = [-47.5, 87.4, -178.1]; w.add([[x - 1.5, z - 1.5], [x + 1.5, z - 1.5], [x + 1.5, z + 1.5], [x - 1.5, z + 1.5]], y - 3, y + 4, 'Baumkrone'); return w; };
    const enden = st => [st.punktBei(0), st.punktBei(st.laenge)].map(({ p, t }, i) => ({ p: new Vector3(...p), t: new Vector3(...t).multiplyScalar(i ? 1 : -1) }));
    // fliegt sek Sekunden wie der Übungsgegner im Gefecht (Start [1], rückwärts, Wrack 3 s, dann neu). Überschießen = wie weit hinter einem Linienende (nur nahe am Ende)
    const pendelFlug = (st, welt, { profil = 'fpvS', tempo = BOT.tempo, pendeln = true, sek = 60 } = {}) => {
      const [, b] = G.gefechtStarts(st), lo = L.lotse(st, { ...opt, welt, profil, tempo, pendeln }), E = enden(st), r = new Vector3();
      lo.neu(b, false); const e = { abstuerze: [], wendungen: 0, ueber: -Infinity, vWende: 0 }; let wrack = 0, w0 = 0;
      for (let k = 0; k < sek * 60; k++) {
        if (wrack > 0) { if (--wrack === 0) lo.neu(b, false); continue; }
        lo.schritt(1 / 60); const d = lo.drohne;
        if (lo.absturz) { e.abstuerze.push({ t: +(k / 60).toFixed(1), grund: lo.absturz, p: d.p.toArray().map(v => +v.toFixed(1)) }); wrack = 180; continue; }
        if (!pendeln && (lo.fertig || lo.rest < 2)) { lo.wenden(); e.wendungen++; }
        if (lo.wendungen > w0) { w0 = lo.wendungen; e.wendungen++; e.vWende = Math.max(e.vWende, d.speed); }
        for (const en of E) if (r.subVectors(d.p, en.p).lengthSq() < 225) e.ueber = Math.max(e.ueber, r.dot(en.t));
      }
      e.ueber = +e.ueber.toFixed(2); e.vWende = +e.vWende.toFixed(1); return e;
    };
    const alt = pendelFlug(st, baum(), { pendeln: false }), neu = pendelFlug(st, baum());
    pruefe('lotse_pendeln_baumkrone', alt.abstuerze.length >= 2 && alt.abstuerze[0].grund === 'Baumkrone' && !neu.abstuerze.length && neu.wendungen >= 2 && neu.ueber <= .5 && neu.vWende <= 5,
      { altesWenden: { abstuerze: alt.abstuerze.slice(0, 3), ueberM: alt.ueber }, pendeln: neu });
    // Alle Drohnen mit Lageregelung (BOT.tempo und 1,0 wie der Übungsgegner „Profi“) und DJI FPV Sport mit 0,5 (Acro-Ersatz) auf zwei Linien: höchstens 0,5 m über
    // das Ende, Wenden mit höchstens 5 m/s. Gewendet wird überall außer mit Mini 3 · Cine auf dem Parcours (in 90 s kein Ende, je Tempo einmal)
    const reihe = [];
    for (const [name, s2] of [['radomrunde', st], ['tormitten', strecken.parcours.st]]) for (const [profil, tempo] of [['miniC', BOT.tempo], ['miniN', BOT.tempo], ['miniS', BOT.tempo], ['fpvN', BOT.tempo], ['fpvS', BOT.tempo], ['fpvS', .5],
      ['miniC', 1], ['miniN', 1], ['miniS', 1], ['fpvN', 1], ['fpvS', 1]]) {
      const e = pendelFlug(s2, leereWelt(), { profil, tempo, sek: 90 }); reihe.push({ linie: name, profil, tempo, ...e, abstuerze: e.abstuerze.length });
    }
    pruefe('lotse_pendeln_alle', reihe.every(e => !e.abstuerze && e.ueber <= .5 && e.vWende <= 5) && reihe.filter(e => e.wendungen > 0).length >= reihe.length - 2,
      reihe.map(e => `${e.linie}/${e.profil}@${e.tempo}: ${e.wendungen}× ${e.ueber} m ${e.vWende} m/s${e.abstuerze ? ' ABSTURZ' : ''}`).join(' · '));
    // Ohne pendeln (Rennen) bleibt der Lotse der Autopilot: gleiche Zeit wie oben (lotse_radomrunde), keine Wendung
    const r1 = L.lotse(st, { ...opt, welt: leereWelt(), profil: 'fpvS', tempo: 1 }); for (let k = 0; !r1.fertig && k < 60 * 300; k++) r1.schritt(1 / 60);
    pruefe('lotse_rennen_unveraendert', r1.fertig && +r1.zeit.toFixed(3) === L.autopilot(strecken.teufelsberg.innen, { ...opt, welt: leereWelt(), profil: 'fpvS' }).zeit && r1.wendungen === 0 && !r1.pendeln,
      { zeit: +r1.zeit.toFixed(3), wendungen: r1.wendungen });

    // Umkehr mitten auf der Linie (Gegenprüfung 25.12., B2). Vorher verlangte das Profil direkt nach der Wende (≤ 4 m/s) volles Linientempo, und er trieb beim
    // Wiederanfahren von der Linie weg (hier bis 3,4 m, 174 von 353 Umkehrungen über 1,5 m; in der Gegenprüfung bis 5,2 m); jetzt läuft er am Umkehrpunkt an. Alle 12 Linien × 5 Drohnen mit Lageregelung, Tempo 1 wie „Profi“, je 60 s pendeln ab dem
    // Start des Übungsgegners, leere Welt. umkehren() 4 … 8,5 s nach jeder Wende, sobald er schneller als 3 m/s fliegt (wie jagen() in bot.js). Je Umkehr: Tempo an der
    // Wende, Abstand zur Linie beim Bremsen und in den 3 s nach der Wende. Zum Vergleich die echten Enden (dort gilt die Grenze der Linienregel, 3 m)
    const linien = await alleLinien(), umWenden = [], endWenden = [], abstuerze = [], PAUSEN = [4, 5.5, 7, 8.5];
    for (const lin of linien) for (const profil of MIT_LAGEREGELUNG) {
      const [, b] = G.gefechtStarts(lin.st), lo = L.lotse(lin.st, { ...opt, welt: weiteWelt(), profil, tempo: 1, pendeln: true }); lo.neu(b, false);
      const spur = spurAuf(lin.innen, lo.drohne.p); let w0 = 0, u0 = 0, tWende = 0, k = 0, bremsen = 0, wende = null;
      for (let f = 1; f <= 60 * 60 && !lo.absturz; f++) {
        lo.schritt(1 / 60); spur.fortschritt(lo.drohne.p, 0); const t = f / 60, d = lo.drohne;
        if (lo.wendungen > w0) {
          const um = lo.umkehrungen > u0; w0 = lo.wendungen; u0 = lo.umkehrungen; tWende = t;
          wende = { wo: `${lin.id}/${profil} s ${spur.s.toFixed(0)}`, v: d.speed, bremsen: um ? bremsen : null, nach: 0, bis: t + 3 }; (um ? umWenden : endWenden).push(wende);
        }
        if (wende && t <= wende.bis) wende.nach = Math.max(wende.nach, spur.abw);
        if (lo.bremst) bremsen = Math.max(bremsen, spur.abw);
        else if (t - tWende >= PAUSEN[k % PAUSEN.length] && d.speed > 3 && lo.umkehren()) { k++; bremsen = spur.abw; }
      }
      if (lo.absturz) abstuerze.push(`${lin.id}/${profil} ${lo.absturz}`);
    }
    const hoechst = (xs, f) => xs.reduce((m, e) => (e[f] > (m?.[f] ?? -1) ? e : m), null), kurz = (e, f) => e ? `${e[f].toFixed(2)} (${e.wo})` : '-';
    const [vU, nU, bU, nE] = [hoechst(umWenden, 'v'), hoechst(umWenden, 'nach'), hoechst(umWenden, 'bremsen'), hoechst(endWenden, 'nach')];
    pruefe('lotse_umkehr_alle', linien.length === 12 && umWenden.length >= 300 && !abstuerze.length && vU.v <= 4.5 && nU.nach <= 1.5 && bU.bremsen <= 3 && nE.nach <= 3,
      { linien: linien.length, umkehrungen: umWenden.length, echteEnden: endWenden.length, abstuerze, vWendeMax: kurz(vU, 'v'), nachDerWendeMax: kurz(nU, 'nach'), ueber1_5: umWenden.filter(e => e.nach > 1.5).length,
        beimBremsenMax: kurz(bU, 'bremsen'), echteEndenNachDerWendeMax: kurz(nE, 'nach') });

    // Umkehr vor steilem Gefälle (Gegenprüfung 26.12.): Auf cinque_tuerme und cinque_runde steigt die Linie zwischen s = 20 und 110 m um rund 30° an (bis 38°). Kehrt er dort um, fährt
    // er nach der Wende bergab an. Mit vollem along blieb er dabei bis 2,3 m über der Linie (bis 2,91 m Abstand, 49 von 640 Fällen über 2,5 m; lotse_umkehr_alle
    // trifft solche Stellen nur selten), mit dem sanften Anlauf auf Gefälle (PENDELN.anlaufGefaelle in src/linie.js) höchstens 1 m. Fein gerastert: ab dem Start
    // vorwärts, umkehren() bei s = 40, 42, … 90 m, DJI FPV Normal und Sport, Tempo 0,92/0,97/1, leere Welt; Abstand zur Linie in den 3 s nach der Wende
    const steil = [];
    for (const lin of linien.filter(l => ['cinque_tuerme', 'cinque_runde'].includes(l.id))) for (const profil of ['fpvN', 'fpvS']) for (const tempo of [.92, .97, 1]) for (let sAuf = 40; sAuf <= 90; sAuf += 2) {
      const lo = L.lotse(lin.st, { ...opt, welt: weiteWelt(), profil, tempo, pendeln: true }), k = lin.innen.kurve, spur = spurAuf(lin.innen, lo.drohne.p);
      for (let f = 0; f < 60 * 30 && k.laenge - lo.rest < sAuf && !lo.wendungen && !lo.absturz; f++) lo.schritt(1 / 60);
      if (lo.wendungen || lo.absturz || !lo.umkehren()) continue;
      let tWende = null, nach = 0;
      for (let f = 0; f < 60 * 25 && !lo.absturz && (tWende === null || f - tWende <= 3 * 60); f++) {
        lo.schritt(1 / 60); spur.fortschritt(lo.drohne.p, 0);
        if (tWende === null && lo.umkehrungen) tWende = f;
        if (tWende !== null) nach = Math.max(nach, spur.abw);
      }
      steil.push({ wo: `${lin.id}/${profil}@${tempo} s ${sAuf}`, nach, gewendet: tWende !== null, absturz: lo.absturz });
    }
    const nS = hoechst(steil, 'nach');
    pruefe('lotse_umkehr_steil', steil.length >= 250 && steil.every(e => e.gewendet && !e.absturz) && nS.nach <= 1.5,
      { umkehrungen: steil.length, nachDerWendeMax: kurz(nS, 'nach'), ueber1: steil.filter(e => e.nach > 1).length, abstuerze: steil.filter(e => e.absturz).map(e => e.wo) });

    // Umkehr im Turm-Durchflug (eng 31 … 75 m) in der Röhre (dort 1,5 m, sonst 3 m): ab dem Start der Linie fliegen, umkehren() bei s = 0, 4, … 84 m, danach 5 s.
    // Gemessen: Abstürze und kleinster Abstand zu den Quadern ab der Wende (Aufprall bei 0,155 m). Ohne den Anlauf: 2 Abstürze (miniS), kleinster Abstand 0,20 m
    const turm = linien.find(l => l.id === 'turmdurchflug'), rw = roehre(turm.innen), eng = [];
    for (const profil of MIT_LAGEREGELUNG) for (let sAuf = 0; sAuf <= 84; sAuf += 4) {
      const lo = L.lotse(turm.st, { ...opt, welt: rw, profil, tempo: 1, pendeln: true }), k = turm.innen.kurve;
      for (let f = 0; f < 60 * 30 && k.laenge - lo.rest < sAuf && !lo.wendungen && !lo.absturz; f++) lo.schritt(1 / 60);
      if (lo.absturz) { eng.push({ wo: `${profil} s ${sAuf}`, absturz: 'vorher ' + lo.absturz, frei: 0 }); continue; }
      if (lo.wendungen || !lo.umkehren()) continue;
      let tWende = null, frei = Infinity, sWende = null;
      for (let f = 0; f < 60 * 25 && !lo.absturz && (tWende === null || f - tWende <= 5 * 60); f++) {
        lo.schritt(1 / 60); const p = lo.drohne.p;
        if (tWende === null && lo.umkehrungen) { tWende = f; sWende = lo.vorwaerts ? k.laenge - lo.rest : lo.rest; }        // Bogen auf der Linie in Hinrichtung
        if (tWende !== null) frei = Math.min(frei, L.pruefzugang.abstand(rw, p.x, p.y, p.z, 3));
      }
      eng.push({ wo: `${profil} s ${sAuf}`, absturz: lo.absturz, frei, sWende, gewendet: tWende !== null });
    }
    const engAb = eng.filter(e => e.absturz), engMin = eng.filter(e => !e.absturz).sort((a, b) => a.frei - b.frei), imEng = eng.filter(e => e.gewendet && turm.innen.eng.some(([a, b]) => e.sWende >= a && e.sWende <= b)).length;
    pruefe('lotse_umkehr_eng', eng.length >= 80 && eng.every(e => e.gewendet || e.absturz) && imEng >= 40 && !engAb.length && engMin[0].frei >= .4,
      { umkehrungen: eng.length, wendeImEngAbschnitt: imEng, abstuerze: engAb.map(e => `${e.wo}: ${e.absturz}`), kleinsterAbstand: engMin.slice(0, 3).map(e => `${e.frei.toFixed(2)} m (${e.wo})`).join(' · ') });
  }
  if (will('bot')) await botPruefen();
  if (will('bot') && mitSitzung) await botDrohnePruefen(strecken);
  if (will('stufen') && mitSitzung) await botStufenPruefen();
  console.log(schlecht ? `${schlecht} FEHLER` : 'Alles OK');
  process.exit(schlecht ? 1 : 0);
})().catch(e => { console.log('FEHLER Abbruch', e.stack); process.exit(1); });

// ================================================================ Übungsgegner gegen eine Sitzung (src/duell/sitzung.js)
async function botPruefen() {
  if (!mitSitzung) return pruefe('bot_sitzung', false, 'src/duell/sitzung.js oder bot.js fehlt');
  const { B, S } = M, ruhe = () => new Promise(r => setImmediate(r)), welt = leereWelt();
  await L.karteGeladen(4); uhr.t = 1e6;                              // Parcours geladen: Die Radomrunde (Teufelsberg) gibt es erst nach dem Laden der Runde
  const bot = B.botTransport({ welt: () => welt, Drohne: F.v8, einstellungen: P.EINSTELLUNGEN, modi: F.R3, linie: L, jetzt, takt: false, saat: 7 });
  const roh = []; bot.bei(e => { if (e.art === 'daten') roh.push([uhr.t, JSON.parse(e.text)]); });       // alles, was der Übungsgegner schickt
  const s = new S.Sitzung({ transport: bot, id: '0123456789abcdef', name: 'Probe', bau: 'b3-probe', jetzt, taktMs: 0 });
  const ereignisse = []; for (const e of ['zustand', 'verbunden', 'laden', 'countdown', 'los', 'ergebnis', 'abbruch', 'getrennt', 'fehler']) s.bei(e, a => ereignisse.push([uhr.t, e, a]));
  // Zusammenbau wie Z: Spielnachrichten an die Regeln, bei countdown die Regeln anlegen, je Bild Regeln und eigener Zustand (der Pilot steht im Rennen still)
  let spiel = null, bauen = null, feuer = false;
  const gegner = { p: new Vector3(), q: new Quaternion(), f: 0, sichtbar: true }, ich = new Vector3(0, 5, 170), blickIch = new Vector3(0, 0, -1);
  const ichDrohne = { p: ich, q: new Quaternion(), v: new Vector3(), motors: [.5, .5, .5, .5] };
  for (const art of ['ring', 'ziel', 'ende', 'aufgegeben', 'treffer', 'schild', 'abschuss', 'absturz']) s.bei(art, m => spiel?.empfangen(m));
  s.bei('z', m => { gegner.p.fromArray(m.p); gegner.q.fromArray(m.q); gegner.f = m.f; });
  // laden wie Z: Gebiet laden (hier 2 s), dann geladen()
  let ladeAb = null, tGeladen = null; s.bei('laden', a => { ladeAb = uhr.t + (L.KENNUNG[a.karte] === L.pruefzugang.strecken()[0]?.karte ? 0 : 2000); }); s.bei('countdown', ({ um }) => { spiel = bauen(um); });
  const zLaden = () => { if (ladeAb !== null && uhr.t >= ladeAb) { ladeAb = null; L.karteGeladen(s.auftrag.karte).then(() => { tGeladen = uhr.t; s.geladen(); }); } };
  const takt = async (ms = 1000 / 60, je) => {
    uhr.t += ms; zLaden(); s.takt(); bot.ticken(); je?.();
    if (spiel instanceof R.Rennen) spiel.bild(); else if (spiel) { if (feuer) blickIch.subVectors(gegner.p, ich).normalize(); spiel.bild(ms / 1000, { kameraPos: ich, kameraBlick: blickIch, feuer, gegner }); }
    s.zustandSenden(ichDrohne, spiel?.bits() ?? 0); await ruhe();
  };
  const bis = async (fn, maxMs, ms, je) => { const t0 = uhr.t; while (!fn() && uhr.t - t0 < maxMs) await takt(ms, je); return fn(); };
  const zVomBot = (von, bis = Infinity) => roh.filter(([t, m]) => m.t === 'z' && t >= von && t < bis);

  // Hallo, Uhrabgleich: Die Sitzung ruft den Übungsgegner an (kleinere id), Gegner mit Namen und gleichem Bau, Versatz 0
  const t0 = uhr.t; s.start(); await ruhe();
  const verbunden = await bis(() => s.zustand === 'verbunden' && s.uhr.proben > 0, 5000);
  pruefe('bot_hallo', verbunden && s.leitet && s.gegner?.id === B.BOT_ID && s.gegner.name === 'Übungsgegner' && s.gegner.bau === 'b3-probe' && s.geraete.length === 1 && Math.abs(s.uhr.versatz) < 1 && bot.stand.hallo,
    { zustand: s.zustand, gegner: s.gegner, versatz: s.uhr.versatz, proben: s.uhr.proben, nachMs: Math.round(uhr.t - t0) });

  // Lobby: übernimmt die Wahl des Piloten und ist bereit; bereit → laden → geladen (beide) → los → countdown → laeuft
  s.setzeLobby({ karte: 2, linie: 'radomrunde', modus: 'rennen', drohne: 'fpvS' }); await takt();
  const lobby = { bereitEr: s.bereitEr, n: s.lobby.n, linie: s.lobby.linie, bereitIch: s.bereitIch };
  bauen = um => { const r = new R.Rennen({ sitzung: s, strecke: L.duellStrecke('radomrunde'), jetzt }); r.start(um); return r; };
  s.bereit(true);
  // Solange das Gebiet lädt, gibt es die Strecke nicht: Der Übungsgegner wartet mit geladen
  await bis(() => false, 1500); const wartet = { zustand: s.zustand, geladen: bot.stand.geladen, strecke: bot.stand.strecke };
  const laeuft = await bis(() => s.zustand === 'laeuft', 8000), st = L.duellStrecke('radomrunde');
  const cd = ereignisse.find(e => e[1] === 'countdown')?.[2], vorlauf = cd ? cd.um - tGeladen : null;
  pruefe('bot_lobby_laden_los', lobby.bereitEr && !lobby.bereitIch && lobby.n === 1 && wartet.zustand === 'laden' && !wartet.geladen && wartet.strecke === null
    && laeuft && bot.stand.geladen && bot.stand.modus === 'rennen' && bot.stand.strecke === st && bot.stand.los === cd.um && vorlauf >= Z.COUNTDOWN_MS && vorlauf < Z.COUNTDOWN_MS + 50,
    { lobby, waehrendLaden: { ...wartet, strecke: wartet.strecke?.id ?? null }, zustand: s.zustand, runde: s.runde, losMinusGeladenMs: vorlauf && Math.round(vorlauf) });

  // Rennen: fliegt allein ins Ziel, Ringe der Reihe nach, Zeit rund Vorgabe / BOT.tempo (plus Anlauf aus dem Stand); Zustand 30-mal je s
  const tLos = cd.um, imZiel = await bis(() => spiel.imZielEr, 60000);
  const zeitEr = spiel.zeitEr, soll = st.vorgabe(BOT.profil) / BOT.tempo * 1000, ringe = [...spiel.ringEr], z10 = zVomBot(tLos + 2000, tLos + 12000);
  pruefe('bot_rennen_ziel', imZiel && ringe.every((v, i) => Number.isFinite(v) && (i === 0 || v > ringe[i - 1])) && zeitEr / soll > .97 && zeitEr / soll < 1.12 && bot.stand.rennen.zeitIch === zeitEr,
    { zeitEr, sollMs: Math.round(soll), verhaeltnis: +(zeitEr / soll).toFixed(3), ringe: ringe.length });
  pruefe('bot_zustand_30hz', z10.length >= 297 && z10.length <= 303 && z10.every(([, m]) => m.r === s.runde && m.p.length === 3 && m.q.length === 4 && (m.f & ~16) === 0) && zVomBot(tLos + zeitEr + 100).every(([, m]) => m.f & 16),
    { je10s: z10.length, beispiel: z10[0]?.[1] });
  const nachzeit = await bis(() => s.zustand === 'ergebnis', RENNEN.nachzeitMs + 5000, 100);
  const eIch = spiel.ergebnis, eBot = bot.stand.rennen.ergebnis;
  pruefe('bot_rennen_ende', nachzeit && eIch?.sieger === 'er' && eIch.grund === 'Nicht im Ziel' && eIch.zeitEr === zeitEr && eBot?.sieger === 'ich' && eBot.grund === 'Gegner nicht im Ziel'
    && ereignisse.some(e => e[1] === 'ergebnis'), { ich: eIch, bot: eBot, zustand: s.zustand });

  // Gefecht als Revanche (anderer Modus): Start [1] mit Blick zum Piloten, schießt zurück, nimmt Treffer, explodiert, steigt mit Schutz wieder ein
  const [A, Bp] = G.gefechtStarts(st), bStart = new Vector3(...Bp.slice(0, 3));
  bauen = um => { const g = new G.Gefecht({ sitzung: s, welt, jetzt, spawnIch: A, spawnEr: Bp, zufall: zufallAus(3) }); g.start(um); return g; };
  ich.set(...A.slice(0, 3)); s.setzeLobby({ modus: 'gefecht' }); await takt(); s.bereit(true);
  const countdown = await bis(() => s.zustand === 'countdown', 3000); await takt();
  const amStart = bot.stand.drohne?.p.distanceTo(bStart), kurs = bot.stand.drohne && +(bot.stand.drohne.heading * 180 / Math.PI + 360).toFixed(1) % 360;
  const laeuft2 = await bis(() => s.zustand === 'laeuft', 5000);
  pruefe('bot_gefecht_start', countdown && laeuft2 && bot.stand.modus === 'gefecht' && spiel instanceof G.Gefecht && amStart < .01 && nahe(kurs, Bp[3], .5), { amStartM: amStart, kurs, soll: +Bp[3].toFixed(1), runde: s.runde });
  // 30 m vor ihm (Flugrichtung): er schießt mit BOT.schussHz, trifft mit trefferNah…trefferFern; der Pilot zählt die Treffer selbst
  const voraus = new Vector3(), vorIhm = () => { const d = bot.stand.drohne; if (d.speed > 2) voraus.copy(d.v).normalize(); else voraus.set(0, 0, -1).applyQuaternion(d.q); ich.copy(d.p).addScaledVector(voraus, 30); };
  const tFeuer = uhr.t; await bis(() => false, 3000, 1000 / 60, vorIhm);
  const schuesse = bot.stand.schuesse, treffer = bot.stand.treffer, schild = spiel.schildIch, zFeuer = zVomBot(tFeuer, uhr.t).filter(([, m]) => m.f & 1).length;
  pruefe('bot_schiesst_zurueck', schuesse >= 20 && schuesse <= 25 && treffer >= 2 && treffer <= 12 && schild === 100 - 6 * treffer && zFeuer > 30 && bot.stand.gefecht.schildEr === schild,
    { schuesse, treffer, schildPilot: schild, schildBeimBot: bot.stand.gefecht.schildEr, zMitFeuerbit: zFeuer });
  // Seitlich (außerhalb seines Kegels) auf ihn feuern bis zum Abschuss: zählt auf beiden Seiten gleich, Wrack-Bit, Drohne steht
  const seite = new Vector3(), daneben = () => { const d = bot.stand.drohne; voraus.copy(d.v).normalize(); seite.crossVectors(voraus, new Vector3(0, 1, 0)).normalize(); ich.copy(d.p).addScaledVector(seite, 40); };
  feuer = true; const tAb0 = uhr.t, trefferVorher = bot.stand.treffer;
  const ab = await bis(() => spiel.punkteIch === 1, 6000, 1000 / 60, () => { if (!bot.stand.gefecht.wrack) daneben(); });
  feuer = false; const tAb = uhr.t, g = bot.stand.gefecht, wo = bot.stand.drohne.p.clone();
  pruefe('bot_nimmt_treffer_explodiert', ab && g.punkteEr === 1 && g.wrack && g.schildIch === 0 && spiel.schildEr === 0 && bot.stand.treffer === trefferVorher,
    { nachMs: Math.round(tAb - tAb0), punktePilot: spiel.punkteIch, punkteEr: g.punkteEr, wrack: g.wrack, botTrafSeitlich: bot.stand.treffer - trefferVorher });
  ich.set(A[0], A[1] + 150, A[2]);                                    // weit weg: er schießt nicht, der Schutz bleibt
  await bis(() => false, 1000);
  const steht = bot.stand.drohne.p.distanceTo(wo), zWrack = zVomBot(tAb + 100, uhr.t), neu = await bis(() => !bot.stand.gefecht.wrack, 3000);
  const wrackMs = uhr.t - tAb, beiNeu = bot.stand.drohne.p.distanceTo(bStart); await takt(); await takt(); await takt();
  const zSchutz = zVomBot(uhr.t - 60).at(-1)?.[1];
  pruefe('bot_wiedereinstieg', steht === 0 && zWrack.length > 20 && zWrack.every(([, m]) => m.f & 2) && neu && nahe(wrackMs, GEFECHT.wrackMs, 60) && beiNeu < .5 && (zSchutz?.f & 8) && bot.stand.gefecht.schutz && spiel.schildEr === 100,
    { stehtM: steht, zImWrack: zWrack.length, wrackMs: Math.round(wrackMs), abstandZumStartM: +beiNeu.toFixed(3), bits: zSchutz?.f, schildEr: spiel.schildEr });

  // Aufgeben: Der Übungsgegner gewinnt, schickt danach nur noch kurz Zustände; stop() beendet ihn still
  const tAuf = uhr.t; s.zurueck(); await bis(() => false, 3000);
  const eb = bot.stand.gefecht.ergebnis, danach = zVomBot(tAuf + 1600).length;
  s.stop(); await ruhe();
  pruefe('bot_aufgegeben_stop', eb?.sieger === 'ich' && eb.grund === 'Gegner hat aufgegeben' && danach === 0 && s.zustand === 'aus' && !bot.stand.verbunden, { ergebnisBot: eb, zNachEnde: danach, zustand: s.zustand });
}

// ================================================================ Drohne des Übungsgegners (S2, Schnittstelle 7: botDrohne in src/duell/bot.js)
async function botDrohnePruefen(strecken) {
  const { B, S } = M, R3 = F.R3, alle = Object.keys(R3), V = (st, k) => st.vorgabe(k);
  // Alle Drohnen der App auf zwei Linien: mit Lageregelung (speed) dieselbe Drohne mit BOT.tempo; Acro: BOT.profil mit BOT.tempo · V(BOT.profil) / V(Drohne),
  // höchstens BOT_TEMPO_MAX. zuV = Zeit des Übungsgegners / Vorgabe der Lobby-Drohne: 1 / BOT.tempo = 1,087, an der Obergrenze mehr
  const zeilen = [], falsch = [];
  for (const [name, st] of [['radomrunde', strecken.teufelsberg.radom], ['tormitten', strecken.parcours.st]]) for (const k of alle) {
    const b = B.botDrohne(k, R3, st), geregelt = !!R3[k].speed;
    const soll = geregelt ? { profil: k, tempo: BOT.tempo } : { profil: BOT.profil, tempo: Math.min(B.BOT_TEMPO_MAX, BOT.tempo * V(st, BOT.profil) / V(st, k)) };
    const zuV = V(st, b.profil) / b.tempo / V(st, k);
    if (b.profil !== soll.profil || !nahe(b.tempo, soll.tempo, 1e-12) || !(b.tempo > 0 && b.tempo <= B.BOT_TEMPO_MAX) || zuV < 1 / BOT.tempo - 1e-9) falsch.push({ name, k, b, soll });
    zeilen.push(`${name}/${k}: ${b.profil}@${b.tempo.toFixed(3)} zuV ${zuV.toFixed(3)}`);
  }
  // Ohne Strecke: Acro an der Obergrenze; unbekannte oder fehlende Drohne, fehlende Modi: BOT-Werte
  const ohne = alle.map(k => B.botDrohne(k, R3)), rest = [B.botDrohne('gibtsnicht', R3), B.botDrohne(null, R3), B.botDrohne(undefined, R3), B.botDrohne('fpvS', null)];
  pruefe('bot_drohne_alle', alle.length === 10 && !falsch.length && ohne.every((b, i) => R3[alle[i]].speed ? b.profil === alle[i] && b.tempo === BOT.tempo : b.profil === BOT.profil && b.tempo === B.BOT_TEMPO_MAX)
    && rest.every(b => b.profil === BOT.profil && b.tempo === BOT.tempo), { falsch, zeilen: zeilen.join(' · ') });

  // Der Übungsgegner fliegt sie wirklich (bot.js → lotse): frische Sitzung, Lobby mit der Drohne, LOS, dann fliegen (leere Welt, der Pilot steht am Start)
  const ruhe = () => new Promise(r => setImmediate(r)), welt = leereWelt(), st = L.duellStrecke('radomrunde');
  const runde = async (drohne, modus, maxMs) => {
    const bot = B.botTransport({ welt: () => welt, Drohne: F.v8, einstellungen: P.EINSTELLUNGEN, modi: R3, linie: L, jetzt, takt: false, saat: 11 });
    const s = new S.Sitzung({ transport: bot, id: '0123456789abcdef', name: 'Probe', bau: 'b3-probe', jetzt, taktMs: 0 });
    const ich = { p: new Vector3(0, 5, 170), q: new Quaternion(), v: new Vector3(), motors: [.5, .5, .5, .5] };
    s.bei('laden', a => { L.karteGeladen(a.karte).then(() => s.geladen()); });
    const takt = async () => { uhr.t += 1000 / 60; s.takt(); bot.ticken(); s.zustandSenden(ich, 0); await ruhe(); };
    const bis = async (fn, ms) => { const t0 = uhr.t; while (!fn() && uhr.t - t0 < ms) await takt(); return fn(); };
    s.start(); await ruhe(); await bis(() => s.zustand === 'verbunden' && s.uhr.proben > 0, 5000);
    s.setzeLobby({ karte: 2, linie: 'radomrunde', modus, drohne }); await takt(); s.bereit(true);
    const los = await bis(() => s.zustand === 'laeuft', 10000), t0 = uhr.t; let wrack = 0, war = false;
    const fertig = await bis(() => { const g = bot.stand.gefecht; if (g?.wrack && !war) wrack++; war = !!g?.wrack; return modus === 'rennen' ? bot.stand.rennen?.imZiel : false; }, maxMs);
    const sd = bot.stand, e = { drohne, modus, los, profil: sd.profil, tempo: sd.tempo, cfg: sd.lotse?.drohne?.cfg?.profile, pendeln: sd.lotse?.pendeln, wendungen: sd.lotse?.wendungen,
      absturz: sd.lotse?.absturz || '', wrack, zeit: sd.rennen?.zeitIch ?? null, flugS: +((uhr.t - t0) / 1000).toFixed(1), fertig };
    s.stop(); bot.stop(); await ruhe(); return e;
  };
  await L.karteGeladen(2);
  const mini = await runde('miniN', 'rennen', 70000), whoop = await runde('whoop', 'rennen', 50000), acro = await runde('acro', 'gefecht', 30000);
  const zuSoll = (e, k) => e.zeit / (V(st, k) / BOT.tempo * 1000), tWhoop = B.botDrohne('whoop', R3, st).tempo;
  pruefe('bot_fliegt_lobbydrohne', mini.los && mini.fertig && mini.profil === 'miniN' && mini.cfg === 'miniN' && mini.tempo === BOT.tempo && mini.pendeln === false && zuSoll(mini, 'miniN') > .97 && zuSoll(mini, 'miniN') < 1.12
    && whoop.fertig && whoop.profil === BOT.profil && whoop.cfg === BOT.profil && nahe(whoop.tempo, tWhoop, 1e-12) && tWhoop < B.BOT_TEMPO_MAX && zuSoll(whoop, 'whoop') > .97 && zuSoll(whoop, 'whoop') < 1.12
    && acro.los && acro.profil === BOT.profil && acro.tempo === B.BOT_TEMPO_MAX && acro.pendeln === true && acro.wendungen >= 1 && !acro.wrack && !acro.absturz,
    { miniN: { ...mini, zuSoll: +zuSoll(mini, 'miniN').toFixed(3), vorgabe: +V(st, 'miniN').toFixed(2) }, whoop: { ...whoop, zuSoll: +zuSoll(whoop, 'whoop').toFixed(3), vorgabe: +V(st, 'whoop').toFixed(2) }, acro });

  // Je Stärke (Gegenprüfung 25.12., B3): Gegen Acro, Race und Long Range schafft BOT.profil die Vorgabe auf keiner Linie, die Obergrenze griff für jede Stärke, alle vier
  // flogen mit 1,0. Jetzt gilt sie im Verhältnis zu „Mittel“. Alle 10 Drohnen der Lobby auf allen 12 Linien und ohne Strecke: Leicht streng langsamer als Mittel,
  // Mittel ≤ Schwer ≤ Profi, mit Lageregelung genau stufe.tempo, Mittel genau wie bisher (Rechnung wie in bot_drohne_alle)
  const { BOT_STUFEN } = Z, NAMEN = ['leicht', 'mittel', 'schwer', 'profi'], linien = await alleLinien(), fehler = [], tempi = {};
  for (const lin of [...linien, { id: 'ohne', st: null }]) for (const k of alle) {
    const t = NAMEN.map(n => B.botDrohne(k, R3, lin.st, BOT_STUFEN[n]).tempo), mittelBisher = R3[k].speed ? BOT.tempo : lin.st ? Math.min(B.BOT_TEMPO_MAX, BOT.tempo * V(lin.st, BOT.profil) / V(lin.st, k)) : B.BOT_TEMPO_MAX;
    tempi[lin.id + '/' + k] = t.map(x => x.toFixed(3)).join(' ');
    if (!(t[0] < t[1] && t[1] <= t[2] && t[2] <= t[3]) || !nahe(t[1], mittelBisher, 1e-12) || t.some(x => !(x > 0 && x <= B.BOT_TEMPO_MAX))
      || (R3[k].speed && NAMEN.some((n, i) => t[i] !== BOT_STUFEN[n].tempo))) fehler.push(lin.id + '/' + k + ': ' + tempi[lin.id + '/' + k]);
  }
  await L.karteGeladen(2);
  pruefe('bot_drohne_stufen', linien.length === 12 && Object.keys(tempi).length === 13 * alle.length && !fehler.length,
    { fehler, 'Leicht Mittel Schwer Profi': ['waldweg/race', 'turmsturz/acro', 'radomrunde/cinewhoop', 'turmsturz/cinewhoop', 'ohne/longrange', 'spree/fpvS'].map(k => `${k} ${tempi[k]}`).join(' · ') });
}

// ================================================================ Stärken des Übungsgegners (BOT_STUFEN in src/duell/zustand.js, 25.12. abends)
// Gegen eine frische Sitzung wie botDrohnePruefen. Der Pilot ist dabei unverwundbar (keine eigenen Regeln, Bits 0): stand.treffer zählt jeden Treffer des
// Übungsgegners, ohne dass Wrack, Schutz oder das Ende bei 5 Punkten die Zahl deckeln (mit echten Regeln ist die Runde gegen „Profi“ nach Sekunden vorbei).
// Ob ein Schuss trifft, entscheidet sein eigener Zufall (Startwert saat, ein Zug je Schuss); Grenzen auf Trefferzahlen gelten deshalb über mehrere Startwerte (SAATEN)
// und liegen mindestens zwei Standardabweichungen vom Mittel entfernt (Streuung gemessen über 200 Startwerte, Gegenprüfung 25.12.).
// „Seitlich“, „voraus“ und „neben der Mitte“ auf einer geraden Linie (1200 m, 10 m hoch, nach Norden; die leere Welt dafür mit Kartenrand bei ±1000 m statt
// ±600 | ±530 m), sonst auf echten Linien: Rennen auf der Radom-Runde,
// Jagen auf dem Waldweg (auf der Radom-Runde, einer Schleife, läge ein Punkt 80 m weiter auf der Linie nicht hinter ihm)
async function botStufenPruefen() {
  const { B, S } = M, R3 = F.R3, { BOT_STUFEN, BOT_STUFE } = Z, NAMEN = ['leicht', 'mittel', 'schwer', 'profi'];
  // Math.random braucht hier nur die Sitzung (Rufabstand 500 … 1000 ms): fest je Probe, sonst begänne die Runde je Lauf ein paar Bilder früher oder später
  const zufallVorher = Math.random, zufallFest = saat => { let z = saat >>> 0; Math.random = () => (z = (Math.imul(z, 1664525) + 1013904223) >>> 0) / 4294967296; };
  const ruhe = () => new Promise(r => setImmediate(r)), welt = Object.assign(leereWelt(), { bounds: [1000, 1000] }), GRAD = Math.PI / 180, MS = 1000 / 60;
  const winkel = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) / GRAD, kursZu = (von, zu) => Math.atan2(zu.x - von.x, -(zu.z - von.z));
  const gerade = L.aufbereiten({ id: 'gerade', name: 'Gerade', punkte: Array.from({ length: 13 }, (_, i) => [0, 10, 600 - 100 * i]), radius: 4 }, ''), gk = gerade.kurve;
  Object.assign(gerade, { laenge: gk.laenge, punktBei: s => { const i = Math.max(0, Math.min(gk.n - 1, Math.round(s / gk.ds))); return { p: [gk.pos[3 * i], gk.pos[3 * i + 1], gk.pos[3 * i + 2]], t: [gk.tan[3 * i], gk.tan[3 * i + 1], gk.tan[3 * i + 2]] }; } });
  // Abstand zur Linie: nächster Punkt, alle 0,5 m abgetastet
  const linienPunkte = st => { const n = Math.ceil(st.laenge / .5), a = new Float64Array(3 * (n + 1)); for (let i = 0; i <= n; i++) a.set(st.punktBei(Math.min(st.laenge, i * .5)).p, 3 * i); return a; };
  const naechster = (pts, p) => { let b = Infinity, j = 0; for (let i = 0; i < pts.length; i += 3) { const q = (pts[i] - p.x) ** 2 + (pts[i + 1] - p.y) ** 2 + (pts[i + 2] - p.z) ** 2; if (q < b) { b = q; j = i / 3; } } return { m: Math.sqrt(b), s: j * .5 }; };
  // Frische Sitzung gegen einen Übungsgegner bis LOS (raum = seine Kollisionswelt). Je Bild: Uhr, Sitzung, Übungsgegner, je() (Messung, Lage des Piloten), Zustand des Piloten
  // mit den Bits bits(t) (gesendet(z): ging er raus? g.sendet = false: keiner mehr, der zuletzt gesendete veraltet).
  // Die Uhr beginnt jedes Mal bei 100 s (wie paar() oben bei 50 s), der Zufall der Sitzung mit demselben Startwert: Schuss- und Kühltakt zählen in Bildern, 12 Hz sind
  // genau 5 Bilder zu 1000/60 ms, und ob die Summe dann schon reicht, hinge sonst an der Rundung der Uhr, also an allem, was vorher lief (Profi mit 83 oder 100 ms Abstand)
  const gegen = async ({ stufe, einstellungen = P.EINSTELLUNGEN, strecke = null, karte = 2, linie = 'radomrunde', modus = 'gefecht', drohne = 'fpvS', saat = 23, raum = welt, bits = () => 0 } = {}) => {
    uhr.t = 100000; zufallFest(7);
    const bot = B.botTransport({ welt: () => raum, Drohne: F.v8, einstellungen, modi: R3, linie: L, strecke, jetzt, takt: false, saat, stufe });
    const s = new S.Sitzung({ transport: bot, id: '0123456789abcdef', name: 'Probe', bau: 'b3-probe', jetzt, taktMs: 0 });
    const ich = { p: new Vector3(0, 3000, 0), q: new Quaternion(), v: new Vector3(), motors: [.5, .5, .5, .5] };            // weit oben: außer Reichweite
    const roh = []; bot.bei(e => { if (e.art === 'daten') roh.push(JSON.parse(e.text)); });
    s.bei('laden', a => { L.karteGeladen(a.karte).then(() => s.geladen()); });
    const g = { bot, s, ich, roh, je: null, gesendet: null };
    g.takt = async () => { uhr.t += MS; s.takt(); bot.ticken(); g.je?.(); const z = g.sendet === false ? null : s.zustandSenden(ich, bits(uhr.t)); g.gesendet?.(z); await ruhe(); };
    g.bis = async (fn, ms) => { const t0 = uhr.t; while (!fn() && uhr.t - t0 < ms) await g.takt(); return fn(); };
    g.runde = async () => { const nr = s.runde; s.bereit(true); return g.bis(() => s.zustand === 'laeuft' && s.runde !== nr, 10000); };
    g.weg = async () => { s.stop(); bot.stop(); await ruhe(); };
    s.start(); await ruhe(); await g.bis(() => s.zustand === 'verbunden' && s.uhr.proben > 0, 5000);
    s.setzeLobby({ karte, linie, modus, drohne }); await g.takt();
    g.los = await g.runde(); return g;
  };
  // Pilot 30 m vor ihm in Flugrichtung (wie bot_schiesst_zurueck)
  const voraus = new Vector3(), vorIhm = (g, m = 30) => { const d = g.bot.stand.drohne; if (d.speed > 2) voraus.copy(d.v).normalize(); else voraus.set(0, 0, -1).applyQuaternion(d.q); g.ich.p.copy(d.p).addScaledVector(voraus, m); };
  // Pilot wie vorIhm, dazu m quer (rechts der Flugrichtung, waagerecht)
  const seite = new Vector3(), quer = (g, m) => { seite.set(-voraus.z, 0, voraus.x).normalize(); g.ich.p.addScaledVector(seite, m); };
  // Startwerte für Reihen (der erste ist der übliche); Kurs der Flugrichtung (Zählung wie heading)
  const SAATEN = [23, 1, 2, 3, 4, 5, 6, 7, 8, 9], kursVon = v => Math.atan2(v.x, -v.z), { BOT_GIMBAL_GRAD } = Z;
  await L.karteGeladen(2);

  {
    // Tabelle: Reihenfolge der Knöpfe, „Mittel“ = bisheriger Gegner, nach oben nie schwächer; unbekannte Werte ergeben die Vorgabe, auch alles, was kein Text ist
    // (ein Array ['profi'] aus einem kaputten Speicherstand ließ Object.hasOwn als 'profi' gelten). Treffer je Schuss nach oben nie seltener (seit 26.12. auch Schwer gegen
    // Mittel, stufen_reihenfolge); nur die zielenden Stufen verlieren am Rand des Kegels (trefferAmRand unter 1). Nur Schwer schießt nicht nach hinten
    // (schussWinkelGrad 120), und er jagt seltener als Profi (jagenPauseMs)
    const W = NAMEN.map(n => BOT_STUFEN[n]), stetig = (f, streng, ws = W) => ws.every((w, i) => !i || (streng ? w[f] > ws[i - 1][f] : w[f] >= ws[i - 1][f]));
    const paare = [[BOT_STUFEN.leicht, BOT_STUFEN.mittel], [BOT_STUFEN.schwer, BOT_STUFEN.profi]];
    const ok = Object.keys(BOT_STUFEN).join() === NAMEN.join() && ['tempo', 'kegelGrad', 'reichweite', 'schussHz', 'trefferNah', 'trefferFern'].every(f => BOT_STUFEN.mittel[f] === BOT[f])
      && stetig('tempo', true) && stetig('schussHz', true) && ['reichweite', 'kegelGrad'].every(f => stetig(f, false))
      && paare.every(ws => ['trefferNah', 'trefferFern', 'trefferAmRand'].every(f => stetig(f, false, ws))) && W.every(w => w.trefferFern <= w.trefferNah && w.trefferAmRand > 0 && w.trefferAmRand <= 1)
      && ['trefferNah', 'trefferFern'].every(f => stetig(f, false)) && W.map(w => w.schussWinkelGrad).join() === '180,180,120,180'
      && BOT_STUFEN.schwer.jagenPauseMs > BOT_STUFEN.profi.jagenPauseMs && BOT_STUFEN.profi.jagenPauseMs >= 4000
      && W.map(w => w.trefferAmRand < 1).join() === 'false,false,true,true' && W.map(w => w.zielen).join() === 'false,false,true,true' && W.map(w => w.jagen).join() === 'false,false,true,true' && W.map(w => w.zoegernMs).join() === '600,0,0,0'
      && BOT_STUFEN.schwer.zielVerzugMs === 250 && BOT_STUFEN.profi.zielVerzugMs === 100 && BOT_STUFE === 'mittel'
      && ['quatsch', undefined, null, '__proto__', 'toString', 'constructor', ['profi'], { toString: () => 'profi' }, 7].every(w => B.botStufe(w) === 'mittel') && NAMEN.every(n => B.botStufe(n) === n)
      && B.botTitel('profi') === 'Übungsgegner · Profi' && B.botTitel('quatsch') === 'Übungsgegner · Mittel'
      && NAMEN.every(n => B.botDrohne('fpvS', R3, null, BOT_STUFEN[n]).tempo === BOT_STUFEN[n].tempo) && B.botDrohne('fpvS', R3).tempo === BOT.tempo;
    pruefe('stufen_tabelle', ok, NAMEN.map(n => { const w = BOT_STUFEN[n]; return `${n}: ${w.tempo} ${w.kegelGrad}° ${w.reichweite} m ${w.schussHz} Hz ${w.trefferNah}…${w.trefferFern}` + (w.trefferAmRand < 1 ? ` am Rand ×${w.trefferAmRand}` : '') + (w.zielen ? ` zielt (${w.zielVerzugMs} ms)` : '') + (w.zoegernMs ? ` zögert ${w.zoegernMs} ms` : '') + (w.jagen ? ` jagt (alle ${w.jagenPauseMs / 1000} s)` : '') + (w.schussWinkelGrad < 180 ? ` schießt bis ${w.schussWinkelGrad}°` : ''); }).join(' · '));
  }
  {
    // Schussgeometrie und Trefferchance als reine Funktionen (botTreffbar, botTrefferChance; Gegenprüfung 25.12., B4 und B10). Drohne bei (0, 10, 0), Nase nach Norden;
    // sie fliegt mit 20 m/s nach Norden (Nase = Flugrichtung) oder nach Osten (90° daneben). Je Stufe: Kegel 1° innen und außen, Reichweite ± 1 m, mit Zielen um die Nase,
    // sonst um die Flugrichtung, senkrecht bis BOT_GIMBAL_GRAD ± 1° und 5 m vor und 10 m über ihm (63°); Chance über Abstand und Zielfehler (Mitte, halber Kegel, Rand)
    const q0 = new Quaternion(), NORD = new Vector3(0, 0, -20), OST = new Vector3(20, 0, 0), zeilen = {}, fehler = [];
    const bei = (grad, a) => new Vector3(a * Math.sin(grad * GRAD), 10, -a * Math.cos(grad * GRAD)), steil = grad => new Vector3(0, 10 + 30 * Math.tan(grad * GRAD), -30);
    for (const n of NAMEN) {
      const w = BOT_STUFEN[n], k = w.kegelGrad, T = (v, p) => B.botTreffbar(w, { p: new Vector3(0, 10, 0), v, q: q0, heading: 0, speed: v.length() }, p), C = (a, grad) => B.botTrefferChance(w, a, grad);
      const lage = { innen: T(NORD, bei(k - 1, 30)), aussen: T(NORD, bei(k + 1, 30)), inReichweite: T(NORD, bei(0, w.reichweite - 1)), zuWeit: T(NORD, bei(0, w.reichweite + 1)),
        vorDerNase: T(OST, bei(0, 30)), inFlugrichtung: T(OST, bei(90, 30)), steilUnter: T(NORD, steil(BOT_GIMBAL_GRAD - 1)), steilUeber: T(NORD, steil(BOT_GIMBAL_GRAD + 1)),
        ueberIhm: T(NORD, new Vector3(0, 20, -5)) };
      const soll = { innen: true, aussen: false, inReichweite: true, zuWeit: false, vorDerNase: w.zielen, inFlugrichtung: !w.zielen, steilUnter: w.zielen, steilUeber: false, ueberIhm: false };
      for (const [f, z] of Object.entries(lage)) if (!!z !== soll[f]) fehler.push(`${n} ${f}: ${z ? 'treffbar' : 'nicht treffbar'}`);
      if (!lage.innen || !nahe(lage.innen.a, 30, 1e-9) || !nahe(lage.innen.grad, k - 1, 1e-6)) fehler.push(`${n} innen: ${JSON.stringify(lage.innen)}`);
      const p30 = w.trefferNah + (w.trefferFern - w.trefferNah) * 30 / w.reichweite, r = w.trefferAmRand;
      const chance = { nah: C(0, 0), bei30: C(30, 0), halberKegel: C(30, k / 2), rand: C(30, k), amEnde: C(w.reichweite, 0), weiter: C(2 * w.reichweite, 0) };
      const sollC = { nah: w.trefferNah, bei30: p30, halberKegel: p30 * (1 + r) / 2, rand: p30 * r, amEnde: w.trefferFern, weiter: w.trefferFern };
      for (const [f, c] of Object.entries(chance)) if (!nahe(c, sollC[f], 1e-12)) fehler.push(`${n} Chance ${f}: ${c} statt ${sollC[f]}`);
      zeilen[n] = Object.entries(chance).map(([f, c]) => `${f} ${c.toFixed(4)}`).join(' ');
    }
    pruefe('stufen_schuss', !fehler.length, { fehler, ...zeilen });
  }
  {
    // Eine Stelle E1.botStufe, gelesen zu Beginn jeder Runde: Wechsel gilt ab der nächsten (Revanche), die laufende behält ihre; die Option stufe geht vor
    const E = { ...P.EINSTELLUNGEN, botStufe: 'profi' }, g = await gegen({ einstellungen: E });
    const erste = { los: g.los, stufe: g.bot.stand.stufe, tempo: g.bot.stand.tempo };
    E.botStufe = 'leicht'; await g.bis(() => false, 500); const waehrend = g.bot.stand.stufe;
    g.s.zurueck(); await g.takt(); const zweite = { los: await g.runde(), stufe: g.bot.stand.stufe, tempo: g.bot.stand.tempo };
    const ohneFeld = g.roh.length > 0 && g.roh.every(m => !Object.keys(m).some(k => /stufe/i.test(k))); await g.weg();
    const h = await gegen({ einstellungen: { ...P.EINSTELLUNGEN, botStufe: 'profi' }, stufe: 'schwer' }), vorrang = h.bot.stand.stufe; await h.weg();
    const f = await gegen({ einstellungen: () => ({ ...P.EINSTELLUNGEN, botStufe: 'leicht' }), stufe: () => 'profi' }), alsFunktion = f.bot.stand.stufe; await f.weg();
    const u = await gegen({ einstellungen: { ...P.EINSTELLUNGEN, botStufe: '__proto__' } }), unbekannt = u.bot.stand.stufe; await u.weg();
    pruefe('stufen_einstellung', erste.los && erste.stufe === 'profi' && erste.tempo === 1 && waehrend === 'profi' && zweite.los && zweite.stufe === 'leicht' && zweite.tempo === .8
      && vorrang === 'schwer' && alsFunktion === 'profi' && unbekannt === 'mittel' && ohneFeld, { erste, waehrendDerRunde: waehrend, revanche: zweite, optionVorEinstellung: vorrang, alsFunktion, unbekannt, nachrichtenOhneStufe: ohneFeld });
  }
  {
    // Rennen auf der Radom-Runde (leere Welt): Zeit rund Vorgabe / tempo, je stärker, desto schneller. Gezielt wird nur im Gefecht (Gegenprüfung 25.12., B5): Der Pilot
    // schwebt 20 m neben der Linie (bei einem Viertel), die Nase bleibt trotzdem in Flugrichtung (größter Winkel ab 5 m/s)
    const st = L.duellStrecke('radomrunde'), zeilen = {}, { p: pv, t: tv } = st.punktBei(st.laenge / 4), neben = new Vector3(pv[0] - 20 * tv[2], pv[1], pv[2] + 20 * tv[0]);
    for (const n of NAMEN) {
      const g = await gegen({ stufe: n, modus: 'rennen' }); let nase = 0; g.ich.p.copy(neben);
      g.je = () => { const d = g.bot.stand.drohne; if (d.speed > 5) nase = Math.max(nase, winkel(d.heading, kursVon(d.v))); };
      const ziel = await g.bis(() => g.bot.stand.rennen?.imZiel, 60000); g.je = null;
      const zeit = g.bot.stand.rennen?.zeitIch ?? null, soll = st.vorgabe('fpvS') / BOT_STUFEN[n].tempo * 1000;
      zeilen[n] = { ziel, zeit, sollMs: Math.round(soll), verhaeltnis: zeit === null ? null : +(zeit / soll).toFixed(3), naseGrad: +nase.toFixed(1) }; await g.weg();
    }
    const z = NAMEN.map(n => zeilen[n].zeit);
    pruefe('stufen_rennen_tempo', NAMEN.every(n => zeilen[n].ziel && zeilen[n].verhaeltnis >= .97 && zeilen[n].verhaeltnis <= 1.12 && zeilen[n].naseGrad <= 10) && z.every((v, i) => !i || v < z[i - 1]), zeilen);
  }
  {
    // Zielen: Nach 2 s Flug schwebt der Pilot 50 m seitlich (quer zur Flugrichtung). Leicht und Mittel schießen nur geradeaus, Schwer und Profi drehen die Nase zu ihm
    const zeilen = {};
    for (const n of NAMEN) {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade' }), w = BOT_STUFEN[n]; await g.bis(() => false, 2000);
      const d0 = g.bot.stand.drohne, v = d0.v.clone().setY(0).normalize(); g.ich.p.copy(d0.p).addScaledVector(new Vector3(-v.z, 0, v.x), 50);
      const s0 = g.bot.stand.schuesse, t0 = uhr.t; let im = null, abw = 0, rest = 0;
      g.je = () => { const d = g.bot.stand.drohne, a = winkel(d.heading, kursZu(d.p, g.ich.p)); if (im === null && a <= w.kegelGrad) im = uhr.t - t0; rest = a; abw = Math.max(abw, Math.hypot(d.p.x, d.p.y - 10)); };
      await g.bis(() => false, 2000); g.je = null;
      zeilen[n] = { schuesse: g.bot.stand.schuesse - s0, imKegelNachMs: im === null ? null : Math.round(im), restGrad: +rest.toFixed(1), neben: +abw.toFixed(2) }; await g.weg();
    }
    pruefe('stufen_zielen', zeilen.leicht.schuesse === 0 && zeilen.mittel.schuesse === 0 && zeilen.schwer.imKegelNachMs !== null && zeilen.schwer.imKegelNachMs <= 1500
      && zeilen.profi.imKegelNachMs !== null && zeilen.profi.imKegelNachMs <= 1000 && zeilen.schwer.schuesse > 0 && zeilen.profi.schuesse > 0 && NAMEN.every(n => zeilen[n].neben <= 1), zeilen);
  }
  {
    // Zögern: Der Pilot taucht 30 m vor ihm auf (t0 = erster Zustand dort, der rausgeht). Leicht schießt erst nach zoegernMs, Mittel sofort. Danach (Gegenprüfung 25.12.,
    // B6): 500 ms weiter vor ihm, 100 ms daneben (30 m quer, außerhalb des Kegels), wieder vor ihm: Das Zögern beginnt neu (erster Schuss frühestens zoegernMs nach dem
    // ersten Zustand dort; ohne Rücksetzen schösse Leicht sofort)
    const zeilen = {}, ersterSchuss = async (g, lage) => {
      const s0 = g.bot.stand.schuesse; let t0 = null, tSchuss = null;
      g.je = () => { if (tSchuss === null && g.bot.stand.schuesse > s0) tSchuss = uhr.t; lage(); };
      g.gesendet = z => { if (z && t0 === null) t0 = uhr.t; };
      lage(); await g.bis(() => tSchuss !== null, 2000); g.je = g.gesendet = null;
      return t0 === null || tSchuss === null ? null : Math.round(tSchuss - t0);
    };
    for (const n of ['leicht', 'mittel']) {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade' }); await g.bis(() => false, 2000);
      zeilen[n] = { ersterSchussNachMs: await ersterSchuss(g, () => vorIhm(g)) };
      g.je = () => vorIhm(g); await g.bis(() => false, 500); g.je = () => { vorIhm(g); quer(g, 30); }; await g.bis(() => false, 100);
      zeilen[n].wiederNachMs = await ersterSchuss(g, () => vorIhm(g)); await g.weg();
    }
    const L0 = zeilen.leicht, M0 = zeilen.mittel, zoegern = BOT_STUFEN.leicht.zoegernMs;
    pruefe('stufen_zoegern', L0.ersterSchussNachMs !== null && nahe(L0.ersterSchussNachMs, zoegern, 40) && L0.wiederNachMs !== null && L0.wiederNachMs >= zoegern - 40 && L0.wiederNachMs <= zoegern + 250
      && M0.ersterSchussNachMs !== null && M0.ersterSchussNachMs >= 0 && M0.ersterSchussNachMs <= 40 && M0.wiederNachMs !== null && M0.wiederNachMs <= 1000 / BOT_STUFEN.mittel.schussHz + 40, zeilen);
  }
  {
    // Hitze wie beim Menschen: Dauerfeuer auf den Piloten 30 m voraus überhitzt nach ceil(1 / hitzeJeSchuss) Schüssen, dann Pause bis wiederFreiBei, dann wieder Feuer
    const zeilen = {};
    for (const n of ['mittel', 'profi']) {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade' }); await g.bis(() => false, 1000);
      const zeiten = []; let k0 = g.bot.stand.schuesse, maxHitze = 0, ueber = false;
      g.je = () => { vorIhm(g); for (const k = g.bot.stand.schuesse; k0 < k; k0++) zeiten.push(uhr.t); maxHitze = Math.max(maxHitze, g.bot.stand.hitze); ueber ||= g.bot.stand.ueberhitzt; };
      await g.bis(() => false, 8000); g.je = null;
      const i = zeiten.findIndex((t, j) => j && t - zeiten[j - 1] > 500);
      zeilen[n] = { salve: i < 0 ? zeiten.length : i, pauseS: i < 0 ? null : +((zeiten[i] - zeiten[i - 1]) / 1000).toFixed(3), danach: i < 0 ? 0 : zeiten.length - i, maxHitze: +maxHitze.toFixed(3), ueberhitzt: ueber,
        abstandMs: i > 1 ? Math.round((zeiten[i - 1] - zeiten[0]) / (i - 1)) : null };
      await g.weg();
    }
    // Abkühlen ohne Überhitzung (Gegenprüfung 25.12., B6): 15 Schüsse (Hitze 0,45), dann 1,5 s daneben (30 m quer): Er kühlt, obwohl er nie überhitzt war
    {
      const g = await gegen({ stufe: 'mittel', strecke: gerade, linie: 'gerade' }); await g.bis(() => false, 1000);
      const s0 = g.bot.stand.schuesse; g.je = () => vorIhm(g); await g.bis(() => g.bot.stand.schuesse - s0 >= 15, 5000);
      const nach15 = g.bot.stand.hitze; g.je = () => { vorIhm(g); quer(g, 30); }; await g.bis(() => false, 1500); g.je = null;
      zeilen.abkuehlen = { schuesse: g.bot.stand.schuesse - s0, nach15: +nach15.toFixed(3), nach1_5s: +g.bot.stand.hitze.toFixed(3) }; await g.weg();
    }
    const salve = Math.ceil(1 / GEFECHT.hitzeJeSchuss), pause = (1 - GEFECHT.wiederFreiBei) / GEFECHT.kuehlungJeS, ak = zeilen.abkuehlen;
    pruefe('stufen_hitze', ['mittel', 'profi'].every(n => Math.abs(zeilen[n].salve - salve) <= 1 && zeilen[n].pauseS !== null && nahe(zeilen[n].pauseS, pause, .15) && zeilen[n].danach > 0 && zeilen[n].ueberhitzt && zeilen[n].maxHitze === 1)
      && ak.schuesse === 15 && nahe(ak.nach15, 15 * GEFECHT.hitzeJeSchuss, 1e-6) && ak.nach1_5s <= .05, { sollSalve: salve, sollPauseS: +pause.toFixed(3), ...zeilen });
  }
  // Treffer je Lage und Stufe (Mittel über die Startwerte) für stufen_reihenfolge: über der Mitte (stufen_staerker), 30 m voraus ruhig, kräftig, sanft (stufen_ausweichen)
  const leiter = { ueber: {}, ruhig: {}, kraeftig: {}, sanft: {} };
  {
    // Stärker (Gegenprüfung 25.12., B8): 60 s Gefecht gegen einen Piloten, der nicht schießt, 3 m über der Mitte der Linie. Zeit bis zum Abschuss = 17 Treffer (Schild 100,
    // 6 je Treffer) × 60 s / Treffer in 60 s. Soll: Schwer 25 … 35 s über zehn Startwerte, Profi 8 … 12 s über fünf (Mittel solcher Reihen über 200 Startwerte: Schwer
    // 31,0 ± 1,1 s, vor dem 26.12. 30,1 ± 2,0 s; Profi 10,0 ± 0,4 s). Leicht und Mittel mit dem Startwert 23 wie bisher (1 und 12 Treffer, 1020 s und 85 s), Mittel mindestens 1,5-mal so lange wie
    // Schwer (Mittel einzeln über 20 Startwerte 60 … 146 s). 25 m neben der Mitte (Startwert 23) treffen nur die zielenden Stufen, Profi öfter als Schwer
    const mitte = gerade.punktBei(gerade.laenge / 2).p, ABSCHUSS = Math.ceil(GEFECHT.schild / GEFECHT.schaden), zeilen = { ueber: {}, neben: {} }, REIHE = { leicht: 1, mittel: 1, schwer: 10, profi: 5 };
    const lauf = async (n, p, saat) => {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade', saat }); g.ich.p.set(...p);
      await g.bis(() => false, 60000); const e = { schuesse: g.bot.stand.schuesse, treffer: g.bot.stand.treffer }; await g.weg(); return e;
    };
    for (const n of NAMEN) {
      const e = []; for (const saat of SAATEN.slice(0, REIHE[n])) e.push(await lauf(n, [mitte[0], mitte[1] + 3, mitte[2]], saat));
      const treffer = e.reduce((s, x) => s + x.treffer, 0) / e.length;
      zeilen.ueber[n] = { treffer: e.map(x => x.treffer).join(','), schuesse: e[0].schuesse, abschussS: treffer ? +(ABSCHUSS * 60 / treffer).toFixed(1) : Infinity }; leiter.ueber[n] = treffer;
      zeilen.neben[n] = await lauf(n, [mitte[0] + 25, mitte[1], mitte[2]], 23);
    }
    const T = n => zeilen.ueber[n].abschussS, [l2, m2, s2, p2] = NAMEN.map(n => zeilen.neben[n].treffer);
    pruefe('stufen_staerker', T('leicht') > T('mittel') && T('mittel') >= 1.5 * T('schwer') && T('schwer') >= 25 && T('schwer') <= 35 && T('profi') >= 8 && T('profi') <= 12
      && l2 === 0 && m2 === 0 && s2 > 0 && p2 > s2,
      { abschussS: Object.fromEntries(NAMEN.map(n => [n, T(n)])), ueberDerMitte: NAMEN.map(n => `${n} ${zeilen.ueber[n].treffer}/${zeilen.ueber[n].schuesse}`).join(' · '),
        nebenDerMitte: NAMEN.map(n => `${n} ${zeilen.neben[n].treffer}/${zeilen.neben[n].schuesse}`).join(' · ') });
  }
  {
    // Treffer und Ausweichen (Gegenprüfung 25.12., B4, B7, B9): Pilot 30 m voraus, ruhig oder quer zur Schusslinie hin und her, kräftig (±40 m mit 20 m/s) oder sanft
    // (±20 m mit 10 m/s), je 60 s. (a) Trefferquote ruhig = botTrefferChance bei 30 m ± 0,04 (Leicht und Mittel über drei Startwerte, Schwer und Profi über fünf; die
    // Streuung der Quote ist dabei höchstens 0,015). (b) Treffer beim Ausweichen / ruhig, gemittelt über fünf Startwerte: Schwer kräftig höchstens 0,45 und sanft 0,6,
    // Profi 0,65 und 0,8 (Mittel solcher Reihen über 200 Startwerte: Schwer 0,37 ± 0,02 und 0,48 ± 0,02, Profi 0,58 ± 0,02 und 0,67 ± 0,02; vorher 0,52/0,69 und
    // 0,81/0,95). Zielen ohne Verzug (Gegenprüfung, M07) trifft beim Ausweichen viel öfter. Mittel (Vergleich in stufen_reihenfolge) wie Schwer und Profi mit allen drei
    // Arten über fünf Startwerte
    const zeilen = {}, ARTEN = { ruhig: [0, 0], kraeftig: [40, 20], sanft: [20, 10] }, alle = n => BOT_STUFEN[n].zielen || n === 'mittel';
    const hinUndHer = (t, amp, v) => { if (!amp) return 0; const T = 4 * amp / v, x = ((t / 1000) % T) / T; return amp * (x < .25 ? 4 * x : x < .75 ? 2 - 4 * x : 4 * x - 4); };
    for (const n of NAMEN) for (const art of alle(n) ? Object.keys(ARTEN) : ['ruhig']) {
      const reihe = zeilen[n + '_' + art] = [], [amp, v] = ARTEN[art];
      for (const saat of SAATEN.slice(0, alle(n) ? 5 : 3)) {
        const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade', saat }); await g.bis(() => false, 2000);
        const t0 = uhr.t, s0 = g.bot.stand.schuesse, k0 = g.bot.stand.treffer;
        g.je = () => { vorIhm(g); quer(g, hinUndHer(uhr.t - t0, amp, v)); };
        g.je(); await g.bis(() => false, 60000); g.je = null;
        reihe.push({ schuesse: g.bot.stand.schuesse - s0, treffer: g.bot.stand.treffer - k0 }); await g.weg();
      }
    }
    const summe = (n, f) => zeilen[n + '_ruhig'].reduce((s, e) => s + e[f], 0);
    const quote = Object.fromEntries(NAMEN.map(n => [n, { ist: +(summe(n, 'treffer') / summe(n, 'schuesse')).toFixed(4), soll: +B.botTrefferChance(BOT_STUFEN[n], 30, 0).toFixed(4) }]));
    pruefe('stufen_treffer', NAMEN.every(n => nahe(quote[n].ist, quote[n].soll, .04)), quote);
    const GRENZE = { schwer: { kraeftig: .45, sanft: .6 }, profi: { kraeftig: .65, sanft: .8 } }, anteil = {};
    for (const [n, g] of Object.entries(GRENZE)) for (const art of Object.keys(g)) anteil[n + '_' + art] = +(zeilen[n + '_' + art].reduce((s, e, i) => s + e.treffer / zeilen[n + '_ruhig'][i].treffer, 0) / 5).toFixed(3);
    pruefe('stufen_ausweichen', Object.entries(GRENZE).every(([n, g]) => Object.entries(g).every(([art, x]) => anteil[n + '_' + art] <= x)),
      { anteil, grenze: GRENZE, treffer: Object.fromEntries(Object.entries(zeilen).map(([k, r]) => [k, r.map(e => `${e.treffer}/${e.schuesse}`).join(' ')])) });
    for (const [k, r] of Object.entries(zeilen)) { const [n, art] = k.split('_'); leiter[art][n] = r.reduce((s, e) => s + e.treffer, 0) / r.length; }
  }
  {
    // Reihenfolge in jeder Lage (Gegenprüfung 26.12.): Eine stärkere Stufe trifft nie seltener als die schwächere, gemessen über der Mitte und mit dem Piloten 30 m vor
    // ihm, ruhig und ausweichend (Mittelwerte aus stufen_staerker und stufen_ausweichen; Leicht nur über der Mitte und ruhig). Vorher war Schwer mit dem Piloten vor
    // sich schwächer als Mittel (ruhig 38 gegen 72 Treffer in 60 s, sanft 20 gegen 22), weil er je Schuss seltener traf
    const lagen = Object.entries(leiter).map(([lage, t]) => ({ lage, t, ok: NAMEN.filter(n => t[n] !== undefined).every((n, i, ns) => !i || t[n] >= t[ns[i - 1]]) }));
    pruefe('stufen_reihenfolge', lagen.length === 4 && lagen.every(l => l.ok && l.t.mittel !== undefined && l.t.schwer !== undefined && l.t.profi !== undefined) && leiter.ruhig.leicht !== undefined,
      Object.fromEntries(lagen.map(l => [l.lage, NAMEN.filter(n => l.t[n] !== undefined).map(n => `${n} ${+l.t[n].toFixed(1)}`).join(' ≤ ') + (l.ok ? '' : ' FALSCH')])));
  }
  {
    // Schutz (8), Wrack (2), Pause (4) und alter Zustand (Gegenprüfung 25.12., B5): Im Schutz zielt und jagt er, schießt aber nicht; bei Wrack und Pause und mit einem Zustand
    // älter als 500 ms tut er nichts davon. Gerade Linie; nach 2 s Flug sendet der Pilot die Bits f, bei „alt“ nur noch einen Zustand, dann keinen mehr. Gemessen ab 0,6 s
    // danach: (1) Pilot 30 m voraus, Schüsse bis 3 s; (2) Pilot fest 50 m seitlich, kleinster Winkel Nase–Pilot bis 2 s; (3) Pilot fest 80 m hinter ihm, Umkehrungen in 8 s
    // und Aufrufe von umkehren()
    const ARTEN = [['frei', 0, true], ['schutz', 8, true], ['wrack', 2, true], ['pause', 4, true], ['alt', 0, false]], zeilen = {};
    for (const n of ['mittel', 'schwer', 'profi']) for (const [art, f, sendet] of ARTEN) for (const teil of BOT_STUFEN[n].zielen ? ['voraus', 'seitlich', 'hinten'] : ['voraus']) {
      let bits = 0; const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade', bits: () => bits }); await g.bis(() => false, 2000);
      const d0 = g.bot.stand.drohne, v0 = d0.v.clone().setY(0).normalize(), lo = g.bot.stand.lotse, z = zeilen[n + '_' + art] ??= {};
      if (teil === 'voraus') g.je = () => vorIhm(g); else g.ich.p.copy(d0.p).addScaledVector(teil === 'hinten' ? v0 : new Vector3(-v0.z, 0, v0.x), teil === 'hinten' ? -80 : 50);
      bits = f; g.je?.(); let raus = false; g.gesendet = x => { raus ||= !!x; }; await g.bis(() => raus, 500); g.gesendet = null; if (!sendet) g.sendet = false;
      const umkehren = lo.umkehren, u0 = lo.umkehrungen; let aufrufe = 0; lo.umkehren = (...a) => { aufrufe++; return umkehren.apply(lo, a); };
      await g.bis(() => false, 600); const s1 = g.bot.stand.schuesse, a1 = aufrufe, lage = g.je; let minW = Infinity;
      g.je = () => { lage?.(); const d = g.bot.stand.drohne; minW = Math.min(minW, winkel(d.heading, kursZu(d.p, g.ich.p))); };
      await g.bis(() => false, teil === 'voraus' ? 2400 : teil === 'seitlich' ? 1400 : 7400); g.je = null; lo.umkehren = umkehren;
      if (teil === 'voraus') z.schuesse = g.bot.stand.schuesse - s1;
      else if (teil === 'seitlich') z.winkel = +minW.toFixed(1);
      else Object.assign(z, { umkehrungen: lo.umkehrungen - u0, aufrufe: aufrufe - a1 });
      await g.weg();
    }
    const ok = Object.entries(zeilen).every(([k, z]) => {
      const [n, art] = k.split('_'), frei = art === 'frei', zielt = frei || art === 'schutz';
      if (frei ? !(z.schuesse > 0) : z.schuesse !== 0) return false;
      if (!BOT_STUFEN[n].zielen) return true;
      return zielt ? z.winkel <= BOT_STUFEN[n].kegelGrad && z.umkehrungen >= 1 : z.winkel >= 3 * BOT_STUFEN[n].kegelGrad && z.aufrufe === 0 && (art === 'alt' || z.umkehrungen === 0);
    });
    pruefe('stufen_bits', ok, zeilen);
  }
  {
    // Reichweite, Gimbal und Zielweite im Flug (Gegenprüfung 25.12., B4 und B10), gerade Linie, nach 2 s Flug je 3 s: Pilot 100 m voraus (Leicht 0 Schüsse, Mittel mehr),
    // 165 m voraus (Schwer 0, Profi mehr), 20 m voraus und 40 m über ihm (63°: Schwer und Profi 0 Schüsse), fest 250 m seitlich und 60 m voraus (weiter als
    // reichweite × anFaktor von Schwer, näher als die von Profi): Schwer behält die Nase in Flugrichtung (größter Winkel ab 5 m/s), Profi dreht sie zum Piloten
    const zeilen = {}, FAELLE = [['leicht', 'voraus100'], ['mittel', 'voraus100'], ['schwer', 'voraus165'], ['profi', 'voraus165'], ['schwer', 'hoch'], ['profi', 'hoch'], ['schwer', 'weit'], ['profi', 'weit']];
    for (const [n, art] of FAELLE) {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade' }); await g.bis(() => false, 2000);
      const d0 = g.bot.stand.drohne, v0 = d0.v.clone().setY(0).normalize(), s0 = g.bot.stand.schuesse; let nase = 0, zumPiloten = Infinity;
      const lage = { voraus100: () => vorIhm(g, 100), voraus165: () => vorIhm(g, 165), hoch: () => { vorIhm(g, 20); g.ich.p.y += 40; }, weit: null }[art];
      if (!lage) g.ich.p.copy(d0.p).addScaledVector(v0, 60).addScaledVector(new Vector3(-v0.z, 0, v0.x), 250);
      g.je = () => { lage?.(); const d = g.bot.stand.drohne; if (d.speed > 5) nase = Math.max(nase, winkel(d.heading, kursVon(d.v))); zumPiloten = Math.min(zumPiloten, winkel(d.heading, kursZu(d.p, g.ich.p))); };
      g.je(); await g.bis(() => false, 3000); g.je = null;
      zeilen[n + '_' + art] = { schuesse: g.bot.stand.schuesse - s0, naseZurFlugrichtung: +nase.toFixed(1), naseZumPiloten: +zumPiloten.toFixed(1) }; await g.weg();
    }
    pruefe('stufen_reichweite', zeilen.leicht_voraus100.schuesse === 0 && zeilen.mittel_voraus100.schuesse > 0 && zeilen.schwer_voraus165.schuesse === 0 && zeilen.profi_voraus165.schuesse > 0
      && zeilen.schwer_hoch.schuesse === 0 && zeilen.profi_hoch.schuesse === 0 && zeilen.schwer_weit.naseZurFlugrichtung <= 10 && zeilen.profi_weit.naseZumPiloten <= BOT_STUFEN.profi.kegelGrad, zeilen);
  }
  {
    // Jagen auf dem Waldweg: Nach 3 s Flug schwebt der Pilot auf der Linie 80 m hinter ihm. Schwer und Profi bremsen, wenden und kommen zurück; Leicht und Mittel nicht
    await L.karteGeladen(1); const st = L.duellStrecke('waldweg'), pts = linienPunkte(st), zeilen = {};
    for (const n of NAMEN) {
      const g = await gegen({ stufe: n, karte: 1, linie: 'waldweg' }); await g.bis(() => false, 3000);
      const lo = g.bot.stand.lotse, d0 = g.bot.stand.drohne, sBot = naechster(pts, d0.p).s, sPilot = lo.vorwaerts ? sBot - 80 : sBot + 80; g.ich.p.set(...st.punktBei(sPilot).p);
      const t0 = uhr.t, u0 = lo.umkehrungen; let tUmkehr = null, vUmkehr = null, nah = Infinity, abw = 0, kaputt = false;
      g.je = () => {
        const d = g.bot.stand.drohne; if (tUmkehr === null && lo.umkehrungen > u0) { tUmkehr = uhr.t - t0; vUmkehr = d.speed; }
        nah = Math.min(nah, d.p.distanceTo(g.ich.p)); abw = Math.max(abw, naechster(pts, d.p).m); kaputt ||= !!g.bot.stand.gefecht?.wrack || !!lo.absturz;
      };
      await g.bis(() => false, 15000); g.je = null;
      zeilen[n] = { umkehrungen: lo.umkehrungen - u0, umkehrNachMs: tUmkehr === null ? null : Math.round(tUmkehr), vUmkehr: vUmkehr === null ? null : +vUmkehr.toFixed(2), naechsterM: +nah.toFixed(1), neben: +abw.toFixed(2), kaputt,
        hinterM: +(sPilot - sBot).toFixed(1) };
      await g.weg();
    }
    pruefe('stufen_jagen', ['schwer', 'profi'].every(n => { const z = zeilen[n]; return z.umkehrungen >= 1 && z.umkehrNachMs <= 8000 && z.vUmkehr <= 5 && z.naechsterM < 40 && z.neben <= 1.5 && !z.kaputt; })
      && zeilen.leicht.umkehrungen === 0 && zeilen.mittel.umkehrungen === 0, zeilen);
    await L.karteGeladen(2);
  }
  {
    // Jagen nur schneller als 3 m/s und frühestens jagenPauseMs nach der letzten Wende (Gegenprüfung 25.12., B5): gerade Linie, der Pilot schwebt ab LOS immer 80 m hinter ihm
    // (entgegen der Flugrichtung, im Stand entgegen der Nase), 20 s. Jeder Aufruf von umkehren() mit Tempo und Abstand zur letzten Wende
    const zeilen = {}, hinten = new Vector3();
    for (const n of ['schwer', 'profi']) {
      const g = await gegen({ stufe: n, strecke: gerade, linie: 'gerade' }), lo = g.bot.stand.lotse, umkehren = lo.umkehren, aufrufe = [];
      let wende = -Infinity, u = lo.umkehrungen;
      lo.umkehren = (...a) => { aufrufe.push({ v: g.bot.stand.drohne.speed, seitWendeMs: uhr.t - wende }); return umkehren.apply(lo, a); };
      g.je = () => {
        const d = g.bot.stand.drohne; if (lo.umkehrungen !== u) { u = lo.umkehrungen; wende = uhr.t; }
        if (d.speed > 2) hinten.copy(d.v).normalize(); else hinten.set(0, 0, -1).applyQuaternion(d.q); g.ich.p.copy(d.p).addScaledVector(hinten, -80);
      };
      g.je(); await g.bis(() => false, 20000); g.je = null; lo.umkehren = umkehren;
      zeilen[n] = { aufrufe: aufrufe.length, umkehrungen: lo.umkehrungen, kleinstesTempo: +Math.min(...aufrufe.map(a => a.v)).toFixed(2), kuerzesterAbstandMs: Math.round(Math.min(...aufrufe.map(a => a.seitWendeMs))) };
      await g.weg();
    }
    pruefe('stufen_jagen_regeln', ['schwer', 'profi'].every(n => zeilen[n].umkehrungen >= 2 && zeilen[n].kleinstesTempo > 3 && zeilen[n].kuerzesterAbstandMs >= BOT_STUFEN[n].jagenPauseMs), zeilen);
  }
  {
    // Zielen auf allen 12 Linien (Gegenprüfung 25.12., B1): Mit vollem Tempo trieb ihn das Gieren zum Piloten bis 5,4 m von der Linie, und in der Röhre stürzten Schwer
    // und Profi mehrmals je Minute ab. Schwer und Profi (zielen und jagen) mit fpvS und miniS (dort war es am schlimmsten) gegen einen Piloten am Start des Menschen
    // (gefechtStarts[0]): nah (schwebt 5 m neben der Linie), kreisend (10 m um den Start, 15 m/s), ausweichend (15 m vor ihm, quer ±20 m mit 20 m/s), je 30 s.
    // Dazu (Gegenprüfung 26.12.) zwei Piloten, die an ihm dranbleiben, höchstens 25 m/s schnell: kreuzt (quer über ihn hinweg, ±15 m alle 3 s) und umkreist
    // (10 m um ihn, 2 rad/s). Gegen sie trieb er vor BLICK in src/linie.js bis 3,39 m von der Linie, in eng-Abschnitten bis 2,48 m, und stürzte in der Röhre ab.
    // Schießen muss er nur gegen die ersten drei: Einen so nahen, schnellen Piloten bekommt er oft gar nicht in den Kegel (ohneSchuss, 26.12.: 16 von 96 Flügen, 13 davon
    // Schwer, der 0,25 s zu spät sieht und nicht nach hinten schießt, 10 mit der Mini 4 Pro, 130 °/s Gieren)
    // Welt: die Röhre (3 m, eng 1,5 m). Auf Tormitten die leere Welt: Dort liegen eng-Abschnitte an beiden Enden, und schon das Pendeln ohne Zielen stürzt dort nach
    // der Wende am Startring an der 1,5-m-Wand ab (1,35 m neben der Linie, miniS, fpvN und fpvS mit Tempo 0,8 bis 1, auch vor dieser Änderung; Mittel mit Torrahmen
    // bis 2,16 m). Fehler: Absturz, Wrack, mehr als 2,5 m neben der Linie, in eng-Abschnitten mehr als 1,5 m. Die echte Welt (Teufelsberg, Duisburg, Cinque Torri)
    // prüft test/duell.cjs (welt)
    const linien = await alleLinien(), zeilen = [], vorn = new Vector3(), quer = new Vector3(), ziel = new Vector3(), dreieck = x => (x < .25 ? 4 * x : x < .75 ? 2 - 4 * x : 4 * x - 4);
    const hin = (p, t) => { const d = ziel.clone().sub(p), l = d.length(), s = 25 / 60; if (!t || l <= s) p.copy(ziel); else p.addScaledVector(d, s / l); };   // höchstens 25 m/s
    for (const lin of linien) {
      await L.karteGeladen(lin.platz);
      const raum = lin.id === 'tormitten' ? weiteWelt() : roehre(lin.innen), engIn = s => lin.innen.eng.some(([a, b]) => s >= a && s <= b);
      const [a] = G.gefechtStarts(lin.st), P0 = new Vector3(a[0], a[1], a[2]), h = a[3] * Math.PI / 180, N0 = new Vector3(Math.cos(h), 0, Math.sin(h));
      const PILOTEN = {
        nah: p => p.copy(P0).addScaledVector(N0, 5),
        kreis: (p, t) => p.set(P0.x + 10 * Math.cos(1.5 * t), P0.y, P0.z + 10 * Math.sin(1.5 * t)),
        ausweichen: (p, t, d) => {
          if (d.speed > 2) vorn.copy(d.v).normalize(); else vorn.set(0, 0, -1).applyQuaternion(d.q);
          quer.set(-vorn.z, 0, vorn.x).normalize(); p.copy(d.p).addScaledVector(vorn, 15).addScaledVector(quer, 20 * dreieck((t % 4) / 4));
        },
        kreuzt: (p, t, d) => {
          if (d.speed > 2) vorn.copy(d.v).setY(0).normalize(); else vorn.set(0, 0, -1).applyQuaternion(d.q).setY(0).normalize();
          quer.set(-vorn.z, 0, vorn.x); ziel.copy(d.p).addScaledVector(quer, 15 * dreieck((t % 3) / 3)); hin(p, t);
        },
        umkreist: (p, t, d) => { ziel.set(d.p.x + 10 * Math.cos(2 * t), d.p.y, d.p.z + 10 * Math.sin(2 * t)); hin(p, t); } };
      for (const n of ['schwer', 'profi']) for (const drohne of ['fpvS', 'miniS']) for (const [pilot, lage] of Object.entries(PILOTEN)) {
        const g = await gegen({ stufe: n, karte: lin.platz, linie: lin.id, drohne, raum }), lo = g.bot.stand.lotse, t0 = uhr.t, spur = spurAuf(lin.innen, g.bot.stand.drohne.p);
        const z = { wo: `${lin.id}/${drohne}/${n}/${pilot}`, abw: 0, eng: 0, abstuerze: [], wracks: 0 }; let war = false, warA = '';
        g.je = () => {
          const d = g.bot.stand.drohne; lage(g.ich.p, (uhr.t - t0) / 1000, d); spur.fortschritt(d.p, 0); z.abw = Math.max(z.abw, spur.abw); if (engIn(spur.s)) z.eng = Math.max(z.eng, spur.abw);
          const w = !!g.bot.stand.gefecht?.wrack; if (w && !war) z.wracks++; war = w;
          if (lo.absturz && lo.absturz !== warA) z.abstuerze.push(`${lo.absturz} bei ${((uhr.t - t0) / 1000).toFixed(1)} s`); warA = lo.absturz;
        };
        lage(g.ich.p, 0, g.bot.stand.drohne); await g.bis(() => false, 30000); g.je = null;
        Object.assign(z, { schuesse: g.bot.stand.schuesse, umkehrungen: lo.umkehrungen }); zeilen.push(z); await g.weg();
      }
    }
    await L.karteGeladen(2);
    const max = f => zeilen.reduce((m, z) => (z[f] > m[f] ? z : m)), kaputt = zeilen.filter(z => z.abstuerze.length || z.wracks), A = max('abw'), E = max('eng');
    pruefe('stufen_zielen_linien', zeilen.length === 240 && !kaputt.length && A.abw <= 2.5 && E.eng <= 1.5 && zeilen.filter(z => !/\/(kreuzt|umkreist)$/.test(z.wo)).every(z => z.schuesse > 0) && zeilen.filter(z => z.umkehrungen > 0).length >= 48,
      { laeufe: zeilen.length, abstuerze: kaputt.map(z => `${z.wo}: ${z.abstuerze.join(', ') || z.wracks + ' Wrack'}`), groessterAbstand: `${A.abw.toFixed(2)} m (${A.wo})`,
        engMax: `${E.eng.toFixed(2)} m (${E.wo})`, ueber2m: zeilen.filter(z => z.abw > 2).map(z => `${z.wo} ${z.abw.toFixed(2)}`).join(' · '),
        jeStufe: Object.fromEntries(['schwer', 'profi'].map(n => [n, +Math.max(...zeilen.filter(z => z.wo.includes('/' + n + '/')).map(z => z.abw)).toFixed(2)])),
        jePilot: Object.fromEntries(Object.keys(zeilen.reduce((o, z) => ({ ...o, [z.wo.split('/')[3]]: 1 }), {})).map(p => [p, +Math.max(...zeilen.filter(z => z.wo.endsWith('/' + p)).map(z => z.abw)).toFixed(2)])),
        mitUmkehr: zeilen.filter(z => z.umkehrungen > 0).length, schuesse: zeilen.reduce((s, z) => s + z.schuesse, 0), ohneSchuss: zeilen.filter(z => !z.schuesse).map(z => z.wo).join(' · ') });
  }
  Math.random = zufallVorher;
}
