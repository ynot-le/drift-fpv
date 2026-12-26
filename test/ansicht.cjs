// Außenansichten und Drohnenmodelle im echten Spiel (gebaute Seite, Chrome mit Grafikchip):
// 1. Umschalten mit V, Knopf und Setup, gespeichert in drift-1; FPV-Kamera sitzt genau in der Drohne; Modell nur außerhalb von FPV sichtbar
// 2. Kamera nie in Wand oder Gelände: je 10 kritische Stellen in Berlin und am Teufelsberg (dicht an Wänden, am Boden, in der Kuppel),
//    je Stelle 8 Kurse, gerade und kopfüber, Verfolger und Sichtflug, für Tinywhoop, 5″ Freestyle und 7″ Long Range
// 3. Bilder jedes Modells in der Verfolgeransicht nach test/bilder/drohnen/ (zum Ansehen), dazu Sichtflug und Teufelsberg
// 4. Flughilfen in der Außenansicht: kein Punkt der Flugbahn und keine Aufprallmarke auf der Drohne (Verfolger an der Wand, Sichtflug weg vom Piloten), Ring um die kleine Drohne
// 5. Kamerawinkel beim Wechsel zwischen Acro-Drohnen in der Pause, Kamerarad nur in FPV; ganz nah an der Wand ist das ganze Modell ausgeblendet
// 6. schneller Drohnenwechsel und Kartenwechsel gleich danach ohne Seitenfehler; keine Fehler in der Konsole. Aufruf: node test/ansicht.cjs [Ordner der Seite, sonst site]
const path = require('path'), fs = require('fs'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const ordner = process.argv[2] ?? 'site', BILDER = path.join(__dirname, 'bilder/drohnen');

// Im Browser: kritische Stellen suchen und die Kamera daran prüfen
function stellenPruefen({ saat, anzahl, mitte, weite }) {
  const { drohne: L1, einstellungen: E1, kamera, karte, ansicht: A } = flugTest, welt = karte().terrain, alt = E1.profile;
  let s = saat; const zufall = () => (s = s * 16807 % 2147483647) / 2147483647, mal = (a, b) => a + (b - a) * zufall();
  const boden = (x, z, y) => welt.height(x, z, y);
  const stellen = [];
  // Startpunkte der Karte (am Teufelsberg auch die oberste Kuppel innen)
  for (const st of karte().starts ?? []) if (stellen.length < Math.ceil(anzahl / 3) && st.start) stellen.push({ name: st.label ?? 'Start', p: st.start.slice(0, 3), kurs: st.start[3] ?? 0 });
  // dicht an Wänden: frei für die Drohne, aber innerhalb von 2,5 m eine Wand. Kurs so, dass die Wand hinter der Drohne liegt
  for (let n = 0; stellen.length < anzahl - 2 && n < 40000; n++) {
    const x = mitte[0] + mal(-weite, weite), z = mitte[1] + mal(-weite, weite), y = boden(x, z, 1e4) + mal(.4, 30);
    if (welt.hit(x, y, z, .4) || !welt.hit(x, y, z, 2.5)) continue;
    let kurs = null; for (let k = 0; k < 16; k++) { const w = k * 22.5 * Math.PI / 180, hx = x + Math.sin(w) * 1.9, hz = z - Math.cos(w) * 1.9; if (welt.hit(hx, y + .6, hz, .25)) { kurs = (k * 22.5 + 180) % 360; break; } }
    if (kurs !== null) stellen.push({ name: 'Wand', p: [x, y, z], kurs });
  }
  // am Boden, knapp über dem Gelände
  for (let n = 0; stellen.length < anzahl && n < 5000; n++) { const x = mitte[0] + mal(-weite, weite), z = mitte[1] + mal(-weite, weite), y = boden(x, z, 1e4) + .25; if (!welt.hit(x, y, z, .3)) stellen.push({ name: 'Boden', p: [x, y, z], kurs: mal(0, 360) }); }
  const aus = { stellen: stellen.length, proben: 0, inWand: [], keineSicht: 0, naheAm: 0, nahSichtbar: 0, abstand: [] }; A.zeigen(true);
  const drin = (p) => welt.hit(p.x, p.y, p.z, .05) || p.y < welt.height(p.x, p.z, p.y) + .05;
  for (const st of stellen) for (const profil of ['whoop', 'acro', 'longrange']) for (const art of ['verfolger', 'sicht']) for (let k = 0; k < 8; k++) for (const kopf of [false, true]) {
    E1.profile = profil; welt.radius = L1.radius; L1.reset([st.p[0], st.p[1], st.p[2], st.kurs + k * 45]);
    if (kopf) { L1.q.multiply(L1.rotate.set(0, 0, 1, 0)); L1.w.set(9, 0, 3); L1.normal.set(0, 1, 0).applyQuaternion(L1.q); } else L1.v.set(Math.sin((st.kurs + k * 45) * Math.PI / 180) * 3, 0, -Math.cos((st.kurs + k * 45) * Math.PI / 180) * 3);
    A.neu(L1, welt, true);
    for (let f = 0; f < 24; f++) {
      A.folgen(kamera, L1, welt, 1 / 60, art); A.bewegen(L1, welt, 1 / 60, kamera); aus.proben++; if (A.zustand.nah && A.modellJetzt()?.visible) aus.nahSichtbar++;
      if (drin(kamera.position)) { if (aus.inWand.length < 12) aus.inWand.push([st.name, profil, art, k, kopf, kamera.position.toArray().map(v => +v.toFixed(2))]); else aus.inWand.push(1); break; }
      if (art === 'verfolger' && f === 23) { const l = kamera.position.distanceTo(L1.p); aus.abstand.push(l); if (l < .25) aus.naheAm++; }
    }
  }
  A.zeigen(false); E1.profile = alt; welt.radius = L1.radius; aus.abstand = [Math.min(...aus.abstand), [...aus.abstand].sort((a, b) => a - b)[aus.abstand.length >> 1], Math.max(...aus.abstand)].map(v => +v.toFixed(2));
  aus.beispiele = stellen.slice(0, 6).map(s => [s.name, s.p.map(v => +v.toFixed(1)), Math.round(s.kurs)]); return aus;
}

// Im Browser: Flughilfen in der Außenansicht. Die Drohne fliegt geradeaus (Verfolger: auf eine Wand 10 bis 14 m voraus zu, Sichtflug: vom Piloten weg),
// je Bild rechnet das Spiel Kamera und Hilfen wie im Flug. Gezählt wird jeder sichtbare Punkt im Fleck der Drohne (1,5 halbe Spannweiten + 12 px) und jede Marke,
// deren Kreis die Drohne oder den Ring berührt.
// Verfolger: Flug bis 1 m vor die Wand (dort liegt der Aufprallort im Bild auf der Drohne). halten = Bild, in dem die Drohne danach stehen bleibt
// (Physik angehalten, Spiel zeichnet weiter; negativ = so viele Bilder vor dem Ende): für das Beweisbild
function hilfenPruefen({ art, profil, saat, tempo, bilder, halten }) {
  const { drohne: L1, kamera, karte, ansicht: A, training: T } = flugTest, welt = karte().terrain;
  const e = document.querySelector('#profile'); e.value = profil; e.onchange(); flugTest.ansichtSetzen(art);
  let s = saat; const zufall = () => (s = s * 16807 % 2147483647) / 2147483647, mal = (a, b) => a + (b - a) * zufall();
  let st = null;
  for (let n = 0; !st && n < 40000; n++) {
    const x = mal(-500, 500), z = mal(-300, 600), y = welt.height(x, z, 1e4) + (art === 'sicht' ? mal(15, 45) : mal(6, 25)), k = Math.floor(mal(0, 16)) * 22.5, w = k * Math.PI / 180, dx = Math.sin(w), dz = -Math.cos(w);
    if (welt.hit(x, y, z, 1.5) || welt.hit(x - dx * 3, y + 1, z - dz * 3, 1)) continue;
    let wand = null; for (let l = .5; l <= (art === 'verfolger' ? 20 : tempo * bilder / 60 + 12); l += .5) if (welt.hit(x + dx * l, y, z + dz * l, .3) || y < welt.height(x + dx * l, z + dz * l, y) + 1) { wand = l; break; }
    if (art === 'verfolger' ? wand !== null && wand > 10 && wand < 14 : wand === null) st = { x, y, z, k, dx, dz, wand };
  }
  if (!st) return { fehler: 'keine Stelle gefunden' };
  if (art === 'verfolger') bilder = Math.round((st.wand - 1) / tempo * 60); if (halten < 0) halten += bilder;
  const aus = { stelle: [st.x, st.y, st.z, st.k, st.wand].map(v => v === null ? null : +v.toFixed(1)), bilder: 0, punkteGezeigt: 0, punkteAufDrohne: 0, markeGezeigt: 0, markeVersetzt: 0, markeAufDrohne: 0, ring: 0, spannPx: [] };
  const lies = el => { const m = /translate\(([-\d.]+)px, ?([-\d.]+)px\)(?: scale\(([\d.]+)\))?/.exec(el.style.transform); return m && [+m[1], +m[2], +(m[3] ?? 1)]; }, zu = el => !el.closest('[hidden]');
  const setzen = f => { const l = tempo * f / 60; L1.reset([st.x + st.dx * l, st.y, st.z + st.dz * l, st.k]); L1.v.set(st.dx * tempo, 0, st.dz * tempo); L1.speed = tempo; L1.motors.fill(.5); L1.normal.set(0, 1, 0).applyQuaternion(L1.q); };
  for (let f = 0; f <= bilder; f++) {
    setzen(f); if (f === 0) A.neu(L1, welt, true);
    A.folgen(kamera, L1, welt, 1 / 60, art); A.bewegen(L1, welt, 1 / 60, kamera); T.bild(1 / 60);
    const fl = A.imBild(kamera, L1); if (!fl) continue; aus.bilder++; const frei = 1.5 * fl.r + 12; if (f % 60 === 0) aus.spannPx.push(+(2 * fl.r).toFixed(1));
    if (zu(document.getElementById('drohnenRing'))) aus.ring++;
    for (const i of document.querySelectorAll('#bahn i')) { if (!zu(i)) continue; const q = lies(i); if (!q) continue; aus.punkteGezeigt++; if (Math.hypot(q[0] - fl.x, q[1] - fl.y) < frei + 6 * q[2] - .5) aus.punkteAufDrohne++; }
    // Marke: Ihr Kreis (Rand 18 px um die Mitte) muss die Drohne und den Ring (16,5 px) mit mindestens 4 px Luft freilassen
    const m = document.getElementById('marke'), ring = zu(document.getElementById('drohnenRing')); if (zu(m)) { const q = lies(m); aus.markeGezeigt++; if (zu(m.querySelector('.leit'))) aus.markeVersetzt++; if (q && Math.hypot(q[0] - fl.x, q[1] - fl.y) - 18 < Math.max(fl.r, ring ? 16.5 : 0) + 4) aus.markeAufDrohne++; }
  }
  if (halten !== undefined) { setzen(halten); L1.step = () => {}; } else L1.reset([st.x, st.y, st.z, st.k]);   // danach in sicherer Schwebe am Startpunkt
  aus.ende = { abstand: +kamera.position.distanceTo(L1.p).toFixed(1), fov: +kamera.fov.toFixed(1), mode: checkFlight().mode }; return aus;
}

(async () => {
  const s = await server(path.join(__dirname, '..', ordner)), fehler = []; let schlecht = 0;
  const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  fs.mkdirSync(BILDER, { recursive: true });
  try {
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 2 }), p = await c.newPage();
    p.on('pageerror', e => fehler.push('PAGEERR ' + e.message)); p.on('console', m => ['error', 'warning'].includes(m.type()) && !/GPU stall|GL_CLOSE_PATH|Automatic fallback/.test(m.text()) && fehler.push(m.text().slice(0, 240)));
    const laden = async karte => { await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=${karte}&test&fest`); await p.waitForFunction(() => window.checkFlight && document.querySelector('#loading').hidden, null, { timeout: 180000 }); };
    await laden('berlin');
    await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1024, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await p.waitForTimeout(300);
    // ---- 1. Umschalten
    const stand = () => p.evaluate(() => { const A = flugTest.ansicht, m = A.modellJetzt(); return { ansicht: flugTest.einstellungen.ansicht, gespeichert: JSON.parse(localStorage.getItem('drift-1') || '{}').ansicht, body: document.body.dataset.ansicht, wahl: document.querySelector('#ansicht').value, modell: !!m?.visible, kreuz: getComputedStyle(document.querySelector('#cross')).display, mode: checkFlight().mode, kamera: flugTest.kamera.position.distanceTo(flugTest.drohne.p) }; });
    await p.evaluate(() => document.querySelector('#start').click()); await p.waitForTimeout(800);
    const S = [await stand()]; for (let i = 0; i < 3; i++) { await p.keyboard.press('KeyV'); await p.waitForTimeout(400); S.push(await stand()); }
    pruefe('Taste V: FPV → Verfolger → Sichtflug → FPV, gespeichert, Modell und Fadenkreuz passend', S.map(x => x.ansicht).join() === 'fpv,verfolger,sicht,fpv' && S.every(x => x.gespeichert === x.ansicht && x.body === x.ansicht && x.wahl === x.ansicht && x.modell === (x.ansicht !== 'fpv') && (x.kreuz === 'none') === (x.ansicht !== 'fpv') && x.mode === 'fly') && S[0].kamera === 0 && S[3].kamera === 0 && S[1].kamera > 1, S);
    await p.evaluate(() => { const e = document.querySelector('#ansicht'); e.value = 'verfolger'; e.onchange({ target: e }); }); await p.waitForTimeout(300); const T = await stand();
    await p.reload(); await p.waitForFunction(() => window.checkFlight && document.querySelector('#loading').hidden, null, { timeout: 180000 }); const T2 = await stand();
    pruefe('Setup-Auswahl schaltet, Ansicht bleibt nach dem Neuladen, im Menü kein Modell', T.ansicht === 'verfolger' && T.modell && T2.ansicht === 'verfolger' && !T2.modell && T2.mode === 'menu', [T, T2]);
    // FPV bitgenau: Kamera an der Drohne, Lage wie C7 (vorher mit derselben Rechnung im Test nachgerechnet)
    await p.evaluate(() => flugTest.ansichtSetzen('fpv')); await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1024, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await p.waitForTimeout(300);
    await p.evaluate(() => document.querySelector('#start').click()); await p.waitForTimeout(1000);
    const F = await p.evaluate(() => { const k = flugTest.kamera, d = flugTest.drohne; return { gleich: k.position.equals(d.p), fov: k.fov, modell: flugTest.ansicht.modellJetzt()?.visible }; });
    pruefe('FPV: Kamera genau in der Drohne, kein Modell', F.gleich && !F.modell, F);
    await p.evaluate(() => document.querySelector('#hold').click());
    // ---- Kamerawinkel: Wechsel 5″ Freestyle → Tinywhoop in der Pause gilt sofort (auch Anzeige), das Kamerarad wirkt nur in FPV
    const W = await p.evaluate(async () => {
      const warte = ms => new Promise(r => setTimeout(r, ms)), e = document.querySelector('#pauseProfile'), rad = async () => { __s[4] = 1700; await warte(400); __s[4] = 1024; await warte(120); };
      e.value = 'acro'; e.onchange(); const acro = flugTest.kamerawinkel(); e.value = 'whoop'; e.onchange(); const whoop = flugTest.kamerawinkel(), soll = flugTest.einstellungen.winkel.whoop ?? flugTest.blatt('whoop').kamera;
      document.querySelector('#resume').click(); await warte(300); const anzeige = document.querySelector('#cameraTilt').textContent, mode = checkFlight().mode;
      flugTest.ansichtSetzen('verfolger'); const v0 = flugTest.kamerawinkel(); await rad(); const v1 = flugTest.kamerawinkel();
      flugTest.ansichtSetzen('fpv'); const f0 = flugTest.kamerawinkel(); await rad(); const f1 = flugTest.kamerawinkel();
      if (checkFlight().mode === 'fly') document.querySelector('#hold').click();
      return { acro, whoop, soll, anzeige, mode, verfolger: [v0, v1].map(Math.round), fpv: [f0, f1].map(Math.round) };
    });
    pruefe('Kamerawinkel: Acro → Tinywhoop in der Pause übernimmt den Winkel der neuen Drohne, Rad nur in FPV', W.whoop === W.soll && W.acro !== W.whoop && W.anzeige === `KAM ${W.soll}°` && W.mode === 'fly' && W.verfolger[0] === W.verfolger[1] && W.fpv[1] > W.fpv[0] + 5, W);
    // ---- Ruhe im Flug: echter Acro-Flug in der Verfolgeransicht mit Steigen, Vorwärtsflug, Rolle und Gierdrehung. Wie schnell dreht sich die Kamera,
    // verglichen mit der Drohne? (FPV dreht mit der Drohne)
    const R = await p.evaluate(() => new Promise(ok => {
      const e = document.querySelector('#profile'); e.value = 'acro'; e.onchange(); flugTest.ansichtSetzen('verfolger');
      document.querySelector('#restart').click();
      // Hebel [Gieren, Gas, Rollen, Nicken]: steigen, kurz nach vorn kippen, geradeaus, volle Rolle, geradeaus, volle Gierdrehung, geradeaus
      const folge = [[0, [1024, 1330, 1024, 1024]], [1000, [1024, 1250, 1024, 1250]], [1250, [1024, 1290, 1024, 1024]], [2500, [1024, 1290, 1684, 1024]], [3100, [1024, 1300, 1024, 1024]], [3800, [1684, 1300, 1024, 1024]], [4600, [1024, 1250, 1024, 1024]], [5600, null]];
      const t0 = performance.now(), k = flugTest.kamera, d = flugTest.drohne, vorK = k.quaternion.clone(), vorD = d.q.clone(); let vor = t0; const kam = [], dro = [], abst = [], phasen = {};
      const winkel = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a.dot(b)))) * 180 / Math.PI;
      const bild = () => {
        const jetzt = performance.now(), t = jetzt - t0, dt = (jetzt - vor) / 1000; vor = jetzt;
        const f = folge.filter(([z]) => z <= t).at(-1)[1]; if (!f || checkFlight().mode !== 'fly') { const q = (l, x) => l.length ? +[...l].sort((a, b) => a - b)[Math.floor((l.length - 1) * x)].toFixed(0) : 0; return ok({ mode: checkFlight().mode, bilder: kam.length, kameraGradJeS: { p50: q(kam, .5), p95: q(kam, .95), max: q(kam, 1) }, drohneGradJeS: { p95: q(dro, .95), max: q(dro, 1) }, abstand: [Math.min(...abst), Math.max(...abst)].map(x => +x.toFixed(2)), kmh: Math.round(d.v.length() * 3.6) }); }
        window.__s = [...f, 1024];
        if (dt > 0 && dt < .1 && t > 200) { kam.push(winkel(k.quaternion, vorK) / dt); dro.push(winkel(d.q, vorD) / dt); abst.push(k.position.distanceTo(d.p)); }
        vorK.copy(k.quaternion); vorD.copy(d.q); requestAnimationFrame(bild);
      };
      requestAnimationFrame(bild);
    }));
    await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1024, 1024]; if (checkFlight().mode === 'fly') document.querySelector('#hold').click(); });
    pruefe('Verfolger bleibt ruhig: Kamera dreht viel langsamer als die Drohne in Rolle und Gierdrehung', R.bilder > 100 && R.kameraGradJeS.p95 < R.drohneGradJeS.p95 / 3 && R.kameraGradJeS.max < 400, R);
    // ---- Flughilfen in der Außenansicht: Verfolger 7″ auf eine Wand zu (Marke kommt der Drohne nahe), Sichtflug Mini 3 und 5″ vom Piloten weg (Punkte liegen in Flugrichtung genau hinter der Drohne)
    const fliegen = async () => { if (await p.evaluate(() => checkFlight().mode) !== 'fly') { await p.evaluate(() => document.querySelector('#restart').click()); await p.waitForTimeout(300); } };
    const H = {};
    for (const [n, a] of [['verfolger', { art: 'verfolger', profil: 'longrange', saat: 7, tempo: 8 }], ['sichtMini', { art: 'sicht', profil: 'miniN', saat: 11, tempo: 12, bilder: 720 }], ['sichtWhoop', { art: 'sicht', profil: 'whoop', saat: 23, tempo: 9, bilder: 360 }]]) { await fliegen(); H[n] = await p.evaluate(hilfenPruefen, a); }
    pruefe('Flughilfen außen: kein Punkt und keine Marke auf der Drohne, Marke rückt bei Überdeckung zur Seite, Ring um die kleine Drohne im Sichtflug',
      Object.values(H).every(h => !h.fehler && h.punkteAufDrohne === 0 && h.markeAufDrohne === 0 && h.punkteGezeigt > 0) && H.verfolger.markeGezeigt > 10 && H.verfolger.markeVersetzt > 0 && H.sichtMini.ring > 0 && H.sichtWhoop.ring > 0 && H.verfolger.ring === 0, H);
    // Beweisbilder mit Anzeige: Verfolger kurz vor der Wand (Marke versetzt), Sichtflug weit weg (Ring, Punkte frei um die Drohne)
    for (const [datei, a] of [['hilfen_verfolger.png', { art: 'verfolger', profil: 'longrange', saat: 7, tempo: 8, halten: -6 }], ['hilfen_sicht.png', { art: 'sicht', profil: 'miniN', saat: 11, tempo: 12, bilder: 720, halten: 660 }]]) {
      await fliegen();
      const h = await p.evaluate(hilfenPruefen, a); await p.waitForTimeout(600); await p.screenshot({ path: path.join(BILDER, datei) });
      console.log('FOTO', datei, JSON.stringify(h.ende)); await p.evaluate(() => { delete flugTest.drohne.step; });
    }
    await p.evaluate(() => { flugTest.ansichtSetzen('verfolger'); if (checkFlight().mode === 'fly') document.querySelector('#hold').click(); });
    // ---- 2. Kritische Stellen Berlin
    const SB = await p.evaluate(stellenPruefen, { saat: 4711, anzahl: 10, mitte: [0, 150], weite: 700 });
    pruefe('Berlin: Kamera nie in Wand oder Gelände (10 Stellen × 3 Drohnen × 2 Ansichten × 8 Kurse × gerade/kopfüber), ganz nah kein Modell im Bild', SB.inWand.length === 0 && SB.stellen === 10 && SB.nahSichtbar === 0, SB);
    // ---- 3. Bilder der Modelle in der Verfolgeransicht (Berlin), dazu Sichtflug
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    const foto = async (profil, art, ort, kurs, datei, v = 2) => {
      await p.evaluate(([profil, art, ort, kurs, v]) => {
        const e = document.querySelector('#profile'); e.value = profil; e.onchange(); const { drohne: L1, ansicht: A, kamera, karte } = flugTest, welt = karte().terrain;
        L1.reset([...ort, kurs]); const w = kurs * Math.PI / 180; L1.v.set(Math.sin(w) * v, 0, -Math.cos(w) * v); L1.motors.fill(.5);
        // Sichtflug: Pilot bleibt, wo er vorher gesetzt wurde
        A.neu(L1, welt, art !== 'sicht'); A.zeigen(true); for (let i = 0; i < 40; i++) A.folgen(kamera, L1, welt, 1 / 60, art); A.bewegen(L1, welt, 1 / 60);
        if (art === 'sicht') { /* Sichtfeld folgt dem Abstand */ } else { kamera.fov = flugTest.ansicht.sichtfeld(kamera.aspect); kamera.updateProjectionMatrix(); }
        flugTest.neuZeichnen();
        const r = x => x.toArray().map(v => +v.toFixed(2));
        return { kamera: r(kamera.position), pilot: r(A.zustand.pilot), drohne: r(L1.p), fov: +kamera.fov.toFixed(1), modell: A.modellJetzt()?.visible, mode: checkFlight().mode, ansicht: flugTest.einstellungen.ansicht };
      }, [profil, art, ort, kurs, v]).then(w => console.log('FOTO', datei, JSON.stringify(w)));
      await p.waitForTimeout(500); await p.screenshot({ path: path.join(BILDER, datei) });
    };
    for (const profil of ['miniN', 'fpvN', 'acro', 'race', 'whoop', 'cinewhoop', 'longrange']) await foto(profil, 'verfolger', [140, 4, 40], 270, `verfolger_${profil}.png`);
    await foto('acro', 'verfolger', [140, .7, 40], 300, 'boden_acro.png', 1);                      // knapp über dem Boden: Bodenschatten
    await foto('whoop', 'verfolger', [140, .35, 40], 300, 'boden_whoop.png', 1);
    // Sichtflug: Pilot 3,5 m hinter dem Start, die Drohne 12 m davor in 9 m Höhe, dann knapp über dem Boden (Bodenschatten im Bild)
    const pilot = ort => p.evaluate(ort => { const { drohne: L1, ansicht: A, karte } = flugTest; L1.reset(ort); A.neu(L1, karte().terrain, true); }, ort);
    await pilot([140, 4, 40, 270]); await foto('acro', 'sicht', [128, 9, 37], 270, 'sicht_acro.png', 0);
    await pilot([140, .5, 40, 270]); await foto('acro', 'sicht', [134, .5, 41], 250, 'sicht_boden.png', 0);
    await p.evaluate(() => { const A = flugTest.ansicht; A.zeigen(false); });
    // ---- 4. Teufelsberg: kritische Stellen (Kuppel innen, Türme, Hang) und ein Bild
    // ---- Schneller Wechsel: acht Drohnen ohne Pause, im selben Augenblick die Karte wechseln (früher Seitenfehler „isReady“ und GL_INVALID_VALUE)
    const V = await p.evaluate(() => { const e = document.querySelector('#profile'); for (const pr of ['acro', 'whoop', 'cinewhoop', 'race', 'longrange', 'miniS', 'fpvS', 'acro']) { e.value = pr; e.onchange(); } const v = flugTest.ansicht.vorratJetzt(); document.querySelector('#spots [data-id="2"]').click(); return v; });
    await p.waitForFunction(() => checkFlight().place === 2 && document.querySelector('#loading').hidden, null, { timeout: 180000 }); await p.waitForTimeout(1500);
    const V2 = await p.evaluate(() => flugTest.ansicht.vorratJetzt());
    pruefe('Schneller Wechsel: Vorrat je Karte (Berlin alle gewählten Drohnen, nach dem Kartenwechsel nur die aktuelle), ohne Fehler (siehe unten)', V.profile.length >= 8 && V2.profile.length === 1 && V2.profile[0] === 'acro', [V, V2]);
    const ST = await p.evaluate(stellenPruefen, { saat: 99, anzahl: 10, mitte: [0, 0], weite: 120 });
    pruefe('Teufelsberg: Kamera nie in Wand oder Gelände (10 Stellen inklusive Startpunkte), ganz nah kein Modell im Bild', ST.inWand.length === 0 && ST.stellen === 10 && ST.nahSichtbar === 0, ST);
    const start = await p.evaluate(() => flugTest.karte().starts?.[0]?.start);
    if (start) await foto('longrange', 'verfolger', [start[0], start[1] + 3, start[2]], start[3] ?? 0, 'teufelsberg_longrange.png', 6);
    pruefe('Keine Fehler in der Konsole', fehler.length === 0, fehler.slice(0, 8));
    console.log('BILDER', fs.readdirSync(BILDER).join(' '));
  } finally { await b.close(); s.close(); }
  console.log(schlecht ? `${schlecht} FEHLER` : 'ALLES OK'); process.exitCode = schlecht ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
