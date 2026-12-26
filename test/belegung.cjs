// Stick-Belegung aus dem Setup (Mode 1 bis 4, Umkehren je Achse): src/belegung.js, die Hebelhilfe in Worten (src/worte.js) und das Spiel.
// Teil 1 ohne Browser: Zuordnung je Mode nach der üblichen Funk-Belegung, Umkehr, ungültige Werte, Texte; Mode 2 ohne Umkehr Wert für Wert
// und Wort für Wort wie vorher (test/belegung/alt_worte.js = src/worte.js vor der Belegung). Mode 3 = dieselben Sätze mit getauschten Seiten.
// Teil 2 im Browser (gebaute Seite): Auswahl im Setup, gespeichert in drift-1 und nach dem Neuladen wieder da, Achsen je Mode, Stick-Anzeige
// zeigt die Hände, Texte, „Standardwerte“ lassen die Belegung stehen, Hebelhilfe und Lehre nach dem Absturz in Mode 2, 3 und 1, das Flugbuch
// zählt Mode 1 als „ohne Hebelhilfe“, der türkise Punkt im Horizont folgt der Umkehr und fehlt in Mode 1.
// Aufruf: node test/belegung.cjs [Ordner der gebauten Seite, sonst site] [--ohne-browser]
const fs = require('fs'), path = require('path'), esbuild = require('esbuild');
const wurzel = path.join(__dirname, '..'), argv = process.argv.slice(2), ohneBrowser = argv.includes('--ohne-browser'), ordner = argv.find(a => !a.startsWith('--')) ?? 'site';
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
function esm(datei) {
  const out = esbuild.buildSync({ entryPoints: [datei], bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error' });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const B = esm(path.join(wurzel, 'src/belegung.js')), W = esm(path.join(wurzel, 'src/worte.js')), A = esm(path.join(__dirname, 'belegung/alt_worte.js'));
const bel = (mode, ...um) => ({ mode, umkehr: ['Gieren', 'Schub', 'Rollen', 'Nicken'].map(a => um.includes(a)) });
// Kleiner fester Zufall, damit jeder Lauf dieselben Fälle prüft
let saat = 20261224; const zufall = () => ((saat = (saat * 1103515245 + 12345) % 2147483648) / 2147483648);
const wahl = l => l[Math.floor(zufall() * l.length)], wert = () => wahl([0, -0, .15, -.15, .151, .8, .81, 1, -1, zufall() * 2 - 1, zufall() * 2 - 1, zufall() * 2 - 1]);

// ---------- Teil 1: ohne Browser ----------
{
  // Kanäle [links ←→, links ↑↓, rechts ←→, rechts ↑↓] mit unterscheidbaren Werten; Achsen [Gieren, Schub, Rollen, Nicken]
  const L_quer = .11, L_hoch = .22, R_quer = .33, R_hoch = .44, phys = [L_quer, L_hoch, R_quer, R_hoch];
  const soll = { // aus der üblichen Belegung der Funkfernsteuerungen, nicht aus QUELLE abgeschrieben
    1: { Gieren: L_quer, Nicken: L_hoch, Rollen: R_quer, Schub: R_hoch }, // links Nicken + Gieren, rechts Gas + Rollen
    2: { Gieren: L_quer, Schub: L_hoch, Rollen: R_quer, Nicken: R_hoch }, // links Gas + Gieren, rechts Nicken + Rollen
    3: { Rollen: L_quer, Nicken: L_hoch, Gieren: R_quer, Schub: R_hoch }, // links Nicken + Rollen, rechts Gas + Gieren
    4: { Rollen: L_quer, Schub: L_hoch, Gieren: R_quer, Nicken: R_hoch }, // links Gas + Rollen, rechts Nicken + Gieren
  };
  const reihe = s => [s.Gieren, s.Schub, s.Rollen, s.Nicken];
  const je = [1, 2, 3, 4].map(m => [m, B.zuordnen(phys, bel(m), [])]);
  pruefe('Jeder Mode legt die Achsen auf die üblichen Sticks', je.every(([m, a]) => a.join() === reihe(soll[m]).join()), Object.fromEntries(je));
  let umOk = true; for (const m of [1, 2, 3, 4]) for (const [i, achse] of ['Gieren', 'Schub', 'Rollen', 'Nicken'].entries()) {
    const a = B.zuordnen(phys, bel(m, achse), []), r = reihe(soll[m]); if (a.some((v, k) => v !== (k === i ? -r[k] : r[k]))) umOk = false;
  }
  pruefe('Umkehren dreht genau die gewählte Achse, in jedem Mode', umOk);
  let gleich = true; const ziel = [9, 9, 9, 9];
  for (let n = 0; n < 20000; n++) { const p = [wert(), wert(), wert(), wert()]; B.zuordnen(p, B.STANDARD, ziel); if (!p.every((v, k) => Object.is(v, ziel[k]))) gleich = false; }
  pruefe('Mode 2 ohne Umkehr: jede Achse genau der Kanal, auch −0 (20 000 Fälle)', gleich);

  const a1 = B.aus({}), a2 = B.aus({}), a3 = B.aus({ belegung: '3', umkehrNicken: true }), a4 = B.aus({ belegung: 7, umkehrNicken: 'true', umkehrSchub: 1 }), a5 = B.aus({ belegung: 'x' });
  pruefe('Einstellungen lesen: fehlend = Mode 2, Text aus der Auswahl gilt, Unsinn = Mode 2 ohne Umkehr, gleiches Objekt solange gleich',
    a1 === a2 && B.standard(a1) && a3.mode === 3 && a3.umkehr.join() === 'false,false,false,true' && B.standard(a4) && B.standard(a5) && B.aus({ belegung: 3, umkehrNicken: true }) !== a1,
    { a1, a3, a4, a5 });
  pruefe('Hebelhilfe nur, wo Nicken und Rollen auf einem Stick liegen', [1, 2, 3, 4].map(m => B.flugseite(bel(m))).join() === ',rechts,links,');

  // Texte in Mode 2: genau die alten Fassungen aus src/game.js
  const s2 = B.STANDARD, texte = [B.stick(s2, true, false), B.stick(s2, false, false), B.stick(s2, true, true), B.stick(s2, false, true), ...B.tabelle(s2, false), ...B.tabelle(s2, true), B.hilfeSatz(s2), B.hinweis(s2)];
  pruefe('Mode 2: Stick-Beschriftung, Tabelle, Satz und Hinweis wie vorher', texte.join('|') === 'Gas · Gieren|Nick · Roll|Höhe · Drehen|Flugrichtung|Schub|Gieren|Nicken|Rollen|Steigen / Sinken|Gieren|Vorwärts / rückwärts|Seitwärts|Rechts fliegen, links Höhe und Drehung.|', texte);
  const t1 = [B.stick(bel(1), true, true), B.stick(bel(1), false, true), ...B.tabelle(bel(1), false)], t3 = [B.stick(bel(3), true, true), B.stick(bel(3), false, true), B.stick(bel(3), true, false), ...B.tabelle(bel(3, 'Nicken'), true)];
  pruefe('Mode 1 und 3: Texte folgen den Sticks, Umkehr steht in der Tabelle', t1.join('|') === 'Vorwärts · Drehen|Höhe · Seitwärts|Nicken|Gieren|Schub|Rollen' && t3.join('|') === 'Flugrichtung|Höhe · Drehen|Nick · Roll|Vorwärts / rückwärts · umgekehrt|Seitwärts|Steigen / Sinken|Gieren', { t1, t3 });
  const h = [B.hinweis(bel(3)), B.hinweis(bel(2, 'Schub')), B.hinweis(bel(4)), B.hinweis(bel(4, 'Nicken'))];
  pruefe('Hinweis im Setup, mit Umkehr: die Flugschule übernimmt sie nicht', h[0] === 'Die Flugschule bleibt bei Mode 2.' && h[1] === 'Die Flugschule bleibt bei Mode 2 ohne Umkehr.' &&
    h[2] === 'Hebelhilfe und Tipps nach dem Absturz gibt es nur in Mode 2 und 3. Die Flugschule bleibt bei Mode 2.' && /Mode 2 und 3\. Die Flugschule bleibt bei Mode 2 ohne Umkehr\.$/.test(h[3]), h);

  // Sätze: Mode 2 wie vorher, Mode 3 = Seiten getauscht, Umkehr = Richtung gespiegelt bzw. hoch/runter
  const tausch = t => t.replace(/rechte([rn]) Hebel|linke([rn]) Hebel/g, (w, r, l) => r ? `linke${r} Hebel` : `rechte${l} Hebel`);
  const runter = t => t.replace('linker Hebel hoch', 'linker Hebel runter').replace('linken Hebel oben halten', 'linken Hebel unten halten');
  const fall = () => { const kraft = wahl([0, 0, .3, .74, .75, 1, zufall()]); return { rat: { rechts: { x: wert(), y: wert(), kraft }, links: wahl([null, 0, wert(), 1]) }, acro: zufall() < .5, h: [wert(), wert(), wert(), wert()] }; };
  const fehler = { mode2: [], mode3: [], nicken: [], rollen: [], schub: [], gieren: [], lehre: [] };
  for (let n = 0; n < 30000; n++) {
    const { rat, acro, h } = fall(), alt = A.worte(rat, acro, h), y = { ...rat, rechts: { ...rat.rechts, y: -rat.rechts.y } }, x = { ...rat, rechts: { ...rat.rechts, x: -rat.rechts.x } };
    if (W.worte(rat, acro, h) !== alt || W.worte(rat, acro, h, B.STANDARD) !== alt || W.worte(rat, acro, h, bel(2)) !== alt) fehler.mode2.push({ rat, acro, h, alt, neu: W.worte(rat, acro, h) });
    if (W.worte(rat, acro, h, bel(3)) !== tausch(alt)) fehler.mode3.push({ rat, acro, h, alt, neu: W.worte(rat, acro, h, bel(3)) });
    if (W.worte(rat, acro, h, bel(2, 'Nicken')) !== A.worte(y, acro, h)) fehler.nicken.push({ rat, acro, h });
    if (W.worte(rat, acro, h, bel(2, 'Rollen')) !== A.worte(x, acro, h)) fehler.rollen.push({ rat, acro, h });
    if (W.worte(rat, acro, h, bel(2, 'Schub')) !== runter(alt)) fehler.schub.push({ rat, acro, h, alt, neu: W.worte(rat, acro, h, bel(2, 'Schub')) });
    if (W.worte(rat, acro, h, bel(2, 'Gieren')) !== alt) fehler.gieren.push({ rat, acro, h });
    const r = { ...rat, gas: wert(), hebel: h };
    if (W.lehre(r, acro) !== A.lehre(r, acro) || W.lehre(r, acro, bel(3)) !== tausch(A.lehre(r, acro)) || W.lehre(r, acro, bel(2, 'Nicken')) !== A.lehre({ ...r, rechts: y.rechts }, acro)) fehler.lehre.push({ r, acro });
  }
  pruefe('Hebelhilfe in Worten, Mode 2: Wort für Wort wie vorher (30 000 Fälle)', !fehler.mode2.length, fehler.mode2.slice(0, 2));
  pruefe('Mode 3: dieselben Sätze, nur linker und rechter Hebel getauscht', !fehler.mode3.length, fehler.mode3.slice(0, 2));
  pruefe('Umkehr Nicken / Rollen spiegelt die Richtung, Umkehr Gas sagt runter statt hoch, Gieren ändert keinen Satz', !fehler.nicken.length && !fehler.rollen.length && !fehler.schub.length && !fehler.gieren.length, { nicken: fehler.nicken.length, rollen: fehler.rollen.length, schub: fehler.schub.slice(0, 2), gieren: fehler.gieren.length });
  pruefe('Lehre nach dem Absturz: Mode 2 wie vorher, Mode 3 getauscht, Umkehr gespiegelt', !fehler.lehre.length, fehler.lehre.slice(0, 2));
  const sAlt = new A.Satz(), sNeu = new W.Satz(), sNeu3 = new W.Satz(); let satzOk = true, t = 0;
  for (let n = 0; n < 20000; n++) { const { rat, acro, h } = fall(); t += wahl([.016, .033, .1, .2, .4]); const alt = sAlt.sagen(rat, acro, h, t); if (sNeu.sagen(rat, acro, h, t) !== alt || sNeu3.sagen(rat, acro, h, t, bel(3)) !== tausch(alt)) { satzOk = false; break; } }
  pruefe('Satz im Flug (mit Mindestdauer): Mode 2 wie vorher, Mode 3 getauscht (20 000 Bilder)', satzOk);
}

// ---------- Teil 2: im Spiel ----------
(async () => {
  if (ohneBrowser) return fertig();
  const { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
  const s = await server(path.join(wurzel, ordner)), basis = `http://127.0.0.1:${s.address().port}/`, seitenfehler = [];
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  try {
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true }), p = await c.newPage();
    p.on('pageerror', e => seitenfehler.push(e.message)); p.on('console', m => m.type() === 'error' && !/404|500/.test(m.text()) && seitenfehler.push(m.text()));
    await p.addInitScript(() => { if (!sessionStorage.vorbereitet) { localStorage.clear(); sessionStorage.vorbereitet = 1; } window.hebel = [1024, 1024, 1024, 1024, 1024]; setInterval(() => window.driftSignal?.(window.hebel, 50), 20); });
    const bereit = () => p.waitForFunction(() => window.flugTest && !document.querySelector('#start').disabled, null, { timeout: 60000 });
    await p.goto(basis + 'index.html?map=parcours&test'); await bereit();
    const klick = w => p.evaluate(w => document.querySelector(w).click(), w), warten = ms => p.waitForTimeout(ms), gesetzt = () => p.evaluate(() => JSON.parse(localStorage.getItem('drift-1') ?? '{}'));
    const waehle = m => p.evaluate(m => { const e = document.querySelector('#belegung'); e.value = String(m); e.dispatchEvent(new Event('change')); }, m);
    const kreuze = (id, an) => p.evaluate(([id, an]) => { const e = document.getElementById(id); e.checked = an; e.dispatchEvent(new Event('change')); }, [id, an]);
    // Losfliegen wie web/messlauf.js: Das erste Bild nach dem Start kann so lange dauern, dass die Verbindung als verloren gilt und das Spiel pausiert
    const losfliegen = async () => {
      for (let n = 0; ; n++) {
        const [m, t] = await p.evaluate(() => [checkFlight().mode, flugTest.drohne.elapsed]); if (m === 'fly' && t > .1) return; if (n > 60) throw Error('Der Flug startet nicht: ' + m);
        if (m === 'menu' || m === 'pause') await klick(m === 'pause' ? '#resume' : '#start'); await warten(250);
      }
    };
    const achsen = async roh => { await p.evaluate(r => { window.hebel = r; }, roh); await warten(120); return p.evaluate(() => checkFlight().axes.map(v => +v.toFixed(4))); };
    const anzeige = () => p.evaluate(() => {
      const t = i => document.getElementById(i).textContent;
      return { links: t('leftStick'), rechts: t('rightStick'), kopf: t('belegungKopf'), monitor: t('belegungName'), tabelle: [1, 0, 3, 2].map(k => t('kanal' + k)), hinweis: document.getElementById('belegungHinweis').hidden ? null : t('belegungHinweis'),
        hilfe: t('assistGuide'), acro: [...document.querySelectorAll('#acroGuide p')].map(e => e.textContent), tipp: t('modeTip'), auswahl: document.querySelector('#belegung').value,
        umkehr: ['umkehrGieren', 'umkehrSchub', 'umkehrRollen', 'umkehrNicken'].map(i => document.getElementById(i).checked), knoepfe: [...document.querySelectorAll('.gate span')].map(e => e.style.transform) };
    });
    // Kanäle 330, 660, −660, 165 von der Mitte: Stickstellung 0,4923 · 1 · −1 · 0,2385
    const roh = [1354, 1684, 364, 1189, 1024], phys = [.4923, 1, -1, .2385], knoepfe = [phys[0] * 38, -phys[1] * 38, phys[2] * 38, -phys[3] * 38];
    const haende = k => { const z = k.join(' ').match(/-?[\d.]+(?=px)/g)?.map(Number) ?? []; return z.length === 4 && z.every((v, i) => Math.abs(v - knoepfe[i]) < .02); };
    const nachMode = (m, um = []) => { const q = B.QUELLE[m]; return q.map((k, a) => (um.includes(a) ? -1 : 1) * phys[k]); };

    const frisch = await anzeige(), drift1 = await gesetzt();
    pruefe('Frischer Start: Mode 2, nichts umgekehrt, Texte wie vorher', frisch.auswahl === '2' && frisch.umkehr.every(u => !u) && frisch.kopf === 'Mode 2' && frisch.monitor === 'Mode 2' && frisch.hinweis === null &&
      frisch.links === 'Höhe · Drehen' && frisch.rechts === 'Flugrichtung' && frisch.tabelle.join('|') === 'Steigen / Sinken|Gieren|Vorwärts / rückwärts|Seitwärts' && /^Für Tempo auf gleicher Höhe lässt du links los und schiebst rechts nach vorne\./.test(frisch.hilfe) &&
      /Den rechten Stick kurz nach vorn tippen/.test(frisch.acro[0]) && frisch.tipp.includes('Rechts fliegen, links Höhe und Drehung. Loslassen bremst und hält die Höhe.') && [undefined, 2].includes(drift1.belegung), { frisch, drift1: drift1.belegung });
    const ax2 = await achsen(roh), anz2 = await anzeige();
    pruefe('Mode 2: Achsen = Kanäle, Stick-Anzeige zeigt die Hände', ax2.join() === nachMode(2).join() && haende(anz2.knoepfe), { ax2, knoepfe: anz2.knoepfe });

    await klick('#settings'); const ergebnis = {};
    for (const m of [1, 3, 4]) { await waehle(m); ergebnis[m] = { achsen: await achsen(roh), anzeige: await anzeige(), gespeichert: (await gesetzt()).belegung }; }
    pruefe('Mode 1, 3, 4 im Setup: Achsen kommen von den richtigen Sticks, sofort gespeichert, Stick-Anzeige bleibt bei den Händen',
      [1, 3, 4].every(m => ergebnis[m].achsen.join() === nachMode(m).join() && ergebnis[m].gespeichert === m && haende(ergebnis[m].anzeige.knoepfe) && ergebnis[m].anzeige.kopf === 'Mode ' + m && ergebnis[m].anzeige.monitor === 'Mode ' + m),
      Object.fromEntries([1, 3, 4].map(m => [m, ergebnis[m].achsen])));
    const z3 = ergebnis[3].anzeige, z1 = ergebnis[1].anzeige;
    pruefe('Texte folgen der Belegung (Mode 3 und 1, mit Flughilfe)', z3.links === 'Flugrichtung' && z3.rechts === 'Höhe · Drehen' && z3.tipp.includes('Links fliegen, rechts Höhe und Drehung.') && z3.tabelle.join('|') === 'Vorwärts / rückwärts|Seitwärts|Steigen / Sinken|Gieren' &&
      z3.hinweis === 'Die Flugschule bleibt bei Mode 2.' && !/links los|rechts nach vorne/.test(z3.hilfe) && !/rechten Stick|linke Stick/.test(z3.acro.join(' ')) && /^Hebelhilfe und Tipps/.test(z1.hinweis) && z1.links === 'Vorwärts · Drehen' && z1.rechts === 'Höhe · Seitwärts', { z3, z1: { links: z1.links, rechts: z1.rechts, hinweis: z1.hinweis } });

    await waehle(3); await kreuze('umkehrNicken', true); const ax3n = await achsen(roh), um = await anzeige();
    await klick('#reset'); const nachReset = await p.evaluate(() => [flugTest.einstellungen.belegung, flugTest.einstellungen.umkehrNicken]); await klick('#save'); await warten(150);
    const gespeichert = await gesetzt(); await p.reload(); await bereit(); await klick('#settings'); const neu = await anzeige(); await klick('#save'); await warten(100); const ax3r = await achsen(roh);
    pruefe('Umkehr Nicken in Mode 3, bleibt nach „Standardwerte“ und nach dem Neuladen', ax3n.join() === nachMode(3, [3]).join() && um.tabelle[0] === 'Vorwärts / rückwärts · umgekehrt' && nachReset.join() === '3,true' &&
      gespeichert.belegung === 3 && gespeichert.umkehrNicken === true && neu.auswahl === '3' && neu.umkehr.join() === 'false,false,false,true' && ax3r.join() === ax3n.join(), { ax3n, nachReset, gespeichert: [gespeichert.belegung, gespeichert.umkehrNicken], neu: [neu.auswahl, neu.umkehr], ax3r });
    await klick('#settings'); await kreuze('umkehrNicken', false); await kreuze('umkehrSchub', true); const axS = await achsen(roh), curve = await p.evaluate(() => document.querySelector('#curve').textContent);
    await kreuze('umkehrSchub', false); await waehle(2); await klick('#save'); await warten(150); const zurueck = await anzeige(), axZ = await achsen(roh);
    pruefe('Umkehr Gas dreht den Schub und den Hinweis zur Gaskurve; zurück auf Mode 2 ist alles wie vorher', axS.join() === nachMode(3, [1]).join() && /nach oben drücken\.$/.test(curve) && axZ.join() === nachMode(2).join() && JSON.stringify({ ...zurueck, knoepfe: 0 }) === JSON.stringify({ ...frisch, knoepfe: 0 }), { axS, curve, axZ });

    // Absturz wie in test/flugbuch.cjs: 45 m hoch, wenig Gas und nach vorn, dann Nicken loslassen. Dieselben Achsen in jedem Mode
    const absturz = async m => {
      await p.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024]; }); await warten(100); await klick('#settings'); await waehle(m); await klick('#save'); await warten(100);
      const stell = logisch => { const q = B.QUELLE[m], r = [1024, 1024, 1024, 1024, 1024]; q.forEach((k, a) => { r[k] = logisch[a]; }); return r; };
      await p.evaluate(() => { const e = document.querySelector('#profile'); e.value = 'acro'; e.onchange(); });
      await p.evaluate(() => { window.spur = { saetze: new Set(), links: new Set(), rechts: new Set() }; window.spurTakt = setInterval(() => { const s = document.getElementById('hebelSatz'); if (!s.hidden && s.textContent) spur.saetze.add(s.textContent);
        for (const [i, n] of [['hebelLinks', 'links'], ['hebelRechts', 'rechts']]) { const e = document.getElementById(i); if (!e.hidden) spur[n].add(e.querySelector('.ich').style.transform); } }, 10); });
      await losfliegen();
      await p.evaluate(r => { flugTest.drohne.p.y += 45; window.hebel = r; }, stell([1024, 900, 1024, 1300]));
      const ab = await p.evaluate(() => flugTest.drohne.elapsed); await p.waitForFunction(ab => checkFlight().mode !== 'fly' || flugTest.drohne.elapsed - ab > .35, ab, { timeout: 15000 });
      await p.evaluate(r => { window.hebel = r; }, stell([1024, 900, 1024, 1024]));
      const tot = await p.waitForFunction(() => checkFlight().mode === 'crash', null, { timeout: 15000 }).then(() => true, () => false); await warten(150);
      const e = await p.evaluate(() => { clearInterval(spurTakt); const l = document.getElementById('lehre'), buch = (localStorage.getItem('drift-flugbuch') ?? '').split('\n').filter(Boolean).map(z => JSON.parse(z)).filter(z => z.ende === 'Absturz');
        return { saetze: [...spur.saetze], links: [...spur.links], rechts: [...spur.rechts], lehre: l.hidden ? null : l.textContent, hilfen: buch.at(-1)?.hilfen ?? null, abstuerze: buch.length }; });
      await p.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024]; }); await klick('#exit'); await warten(200); return { tot, ...e };
    };
    const k2 = await absturz(2), k3 = await absturz(3), k1 = await absturz(1);
    // Türkiser Punkt im Horizont (Acro, nichts zu retten): wohin die Hand den Flughebel schieben soll. 25° nach vorn oder zur Seite geneigt, Sticks in der Mitte
    const punkt = async (m, um, lage) => {
      await p.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024]; }); await warten(100); await klick('#settings'); await waehle(m);
      for (const k of B.SCHLUESSEL) await kreuze(k, um.includes(k));
      await klick('#save'); await warten(100); await p.evaluate(() => { const e = document.querySelector('#profile'); e.value = 'acro'; e.onchange(); }); await losfliegen();
      const r = await p.evaluate(lage => new Promise(fertig => {
        const d = flugTest.drohne, Dreh = flugTest.kamera.rotation.constructor, w = 25 * Math.PI / 180, z = document.querySelector('#lage .ziel'), l = document.getElementById('lage'), r = { lage: 0, gesehen: 0, wo: new Set() };
        d.p.y += 45; d.v.set(0, 0, 0); d.w.set(0, 0, 0); d.q.setFromEuler(lage === 'nicken' ? new Dreh(-w, 0, 0, 'YXZ') : new Dreh(0, 0, -w, 'YXZ')); d.normal.set(0, 1, 0).applyQuaternion(d.q);
        let n = 0; const t = setInterval(() => {
          if (!l.hidden) r.lage++; if (!l.hidden && !z.hidden) { r.gesehen++; r.wo.add(z.style.transform); }
          if (++n >= 40 || checkFlight().mode !== 'fly') { clearInterval(t); fertig({ lage: r.lage, gesehen: r.gesehen, wo: [...r.wo].map(s => (s.match(/-?[\d.]+(?=px)/g) ?? []).map(Number)), mode: checkFlight().mode }); }
        }, 15);
      }), lage);
      await klick('#hold'); await warten(100); await klick('#exit'); await warten(200); return r;
    };
    const n2 = await punkt(2, [], 'nicken'), n2u = await punkt(2, ['umkehrNicken'], 'nicken'), n1 = await punkt(1, [], 'nicken'), r2 = await punkt(2, [], 'rollen'), r3u = await punkt(3, ['umkehrRollen'], 'rollen');
    const nur = (r, f) => r.mode === 'fly' && r.gesehen > 5 && r.wo.length > 0 && r.wo.every(f), erst = (r, i) => r.wo[0]?.[i] ?? NaN;
    const seite = (k, s) => k.saetze.concat(k.lehre ?? []).filter(t => new RegExp(`${s}e[rn] Hebel`).test(t));
    const flugwort = s => new RegExp(`${s}er Hebel (kurz )?(nach|zurück)`);
    const hatFlug = (k, s) => k.saetze.concat(k.lehre ?? []).some(t => flugwort(s).test(t)), mitte = 'translate(0px, 0px)';
    pruefe('Absturz in Mode 2: Hebelhilfe für Nicken und Rollen nur rechts, Lehre wie bisher', k2.tot && !hatFlug(k2, 'link') && /Hebel|Gas|half/.test(k2.lehre ?? '') && k2.rechts.every(t => [mitte, 'translate(0px, -14px)'].includes(t)) && k2.links.every(t => [mitte, 'translate(0px, 6px)'].includes(t)), k2);
    pruefe('Absturz in Mode 3: dieselbe Hilfe am linken Hebel, Punkte zeigen die echten Sticks',
      k3.tot && !hatFlug(k3, 'recht') && hatFlug(k3, 'link') === hatFlug(k2, 'recht') && (k3.links.length > 0) === (k2.rechts.length > 0) && k3.links.every(t => [mitte, 'translate(0px, -14px)'].includes(t)) && k3.rechts.every(t => [mitte, 'translate(0px, 6px)'].includes(t)),
      { saetze: k3.saetze, links: k3.links, rechts: k3.rechts, lehre: k3.lehre, rechteHebel: seite(k3, 'recht'), mode2: { flug: hatFlug(k2, 'recht'), pfeil: k2.rechts.length } });
    pruefe('Absturz in Mode 1: keine Hebelhilfe und keine Lehre (Nicken und Rollen liegen auf zwei Sticks)', k1.tot && !k1.saetze.length && !k1.links.length && !k1.rechts.length && k1.lehre === null, k1);
    pruefe('Flugbuch: Mode 2 und 3 zählen „mit Hebelhilfe“, Mode 1 „ohne“ (der Schalter ist an, wirkt dort aber nicht)',
      k1.abstuerze === 3 && /hebel/.test(k2.hilfen) && /hebel/.test(k3.hilfen) && typeof k1.hilfen === 'string' && !/hebel/.test(k1.hilfen) && /horizont/.test(k1.hilfen), { k2: k2.hilfen, k3: k3.hilfen, k1: k1.hilfen, abstuerze: k1.abstuerze });
    pruefe('Punkt im Horizont, Nase unten: Mode 2 zeigt „zurück“ wie vorher, mit Umkehr Nicken gespiegelt nach vorn',
      nur(n2, ([x, y]) => y > 5 && Math.abs(x) < .5) && nur(n2u, ([x, y]) => y < -5 && Math.abs(x) < .5) && Math.abs(erst(n2, 1) + erst(n2u, 1)) < 1, { n2, n2u });
    pruefe('Punkt im Horizont, zur Seite geneigt: Mode 3 mit Umkehr Rollen zeigt zur anderen Seite als Mode 2',
      nur(r2, ([x, y]) => Math.abs(x) > 5 && Math.abs(y) < .5) && nur(r3u, ([x, y]) => Math.abs(x) > 5 && Math.abs(y) < .5) && Math.sign(erst(r2, 0)) === -Math.sign(erst(r3u, 0)), { r2, r3u });
    pruefe('Kein Punkt in Mode 1 (Nicken und Rollen auf zwei Sticks), der Horizont selbst bleibt', n1.mode === 'fly' && n1.lage > 5 && n1.gesehen === 0, n1);
    pruefe('Keine Fehler auf der Seite', !seitenfehler.length, seitenfehler.slice(0, 3));
  } finally { await b.close().catch(() => {}); s.close(); }
  fertig();
})().catch(e => { console.log('FEHLER Ablauf', e.stack); schlecht++; fertig(); });
function fertig() { console.log(schlecht ? `${schlecht} Prüfung(en) fehlgeschlagen` : 'alle Prüfungen bestanden'); process.exitCode = schlecht ? 1 : 0; }
