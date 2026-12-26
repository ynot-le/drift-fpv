// Duell im Browser (docs/2026-12-24-duell-design.md, Z): das ganze Spiel, gebaute Seite, iPhone quer 852 × 393.
// zwei: zwei Seiten im selben Kontext auf dem Parcours, verbunden über den BroadcastChannel (kanalTransport): Setup-Schalter, Lobby, Verbinden, Bereit über
//   die Knöpfe; Rennen und Gefecht je einmal mit echtem Countdown, Senden und Treffern. Geprüft: fremde Drohne auf beiden Seiten am richtigen Ort (≤ 1,5 m,
//   verglichen mit dem Ort, den die andere Seite VERZUG_MS vorher hatte), Treffer senkt den Schild drüben, Abschüsse auf beiden Seiten gleich gezählt,
//   Ergebnis auf beiden Seiten gleich, keine Flugbuchzeile im Duell, Trennen (Seite zu) → „Verbindung verloren“, danach normal weiter üben.
// aus: Duell aus → kein BroadcastChannel, keine Befehle „duell;“ an die App-Brücke, Übungsflug mit Flugbuchzeile wie vorher.
// solo: Übungsgegner über den Testschalter ?duell=auto (Gefecht), sein Ort, Treffer, Aufgeben über „Fluggebiet“.
// gebiet: A auf dem Parcours, B auf dem Teufelsberg, Bs Lobby gilt. Wer wartet, hat die Lobby offen, Maus und Tasten auf Gebiete und „Flug starten“ wirken nicht.
//   Wechselt B beim Warten trotzdem das Gebiet (Umgehung über den Knopf-Haken), brechen beide beim Countdown mit „Gebiet gewechselt“ ab. Danach lädt B,
//   A wartet und beginnt (Umgehung) einen Übungsflug: der endet beim Countdown als „Neustart“, beide fliegen im selben Gebiet, die Runde kommt nicht ins Flugbuch.
// rcn1: Signal mit 5 Werten wie die RC-N1: ohne Signal ist Bereit gesperrt (Wache der Lobby), im Gefecht schießt sie von selbst auf den Übungsgegner.
//   Mit 6 Werten wie die RC-N1 nach dem ersten Tastendruck (64 Kennung, 65 gedrückt): Lobby „Abzug: hintere Taste“ (ohne Bit 64 wie vom PS5-Controller „Abzug: R1“),
//   im Gefecht ohne Autofeuer-Schalter nur von Hand (ohne Druck kein Schuss, auch mit dem Gegner im Fadenkreuz).
//   Vorher eine Strecke im Auftrag, die es nicht gibt (wie bei einem anderen App-Stand): Abbruch mit „Strecke fehlt …“ statt still der ersten Strecke.
// neuladen: Cinewhoop mit 27°, Lobby-Drohne Race; die Seite lädt mitten in der Runde neu → wieder Cinewhoop mit 27°; ebenso nach „Fluggebiet“.
// stau: Übungsgegner, Rennen. Der Faden steht 700 ms im Countdown und 350 ms im Flug → keine Pause; 600 ms ohne Signal → Pause „Verbindung …“.
//   Danach Revanche ohne Signal → nur Lobby („Steuerung verbinden“), mit Signal Bereit → neue Runde.
// welt: Übungsgegner Schwer und Profi mit simulierter Uhr gegen die Kollisionswelt von Teufelsberg, Duisburg und Cinque Torri (Zielen, Jagen): kein Absturz, nicht anstoßen.
// Steuern und Zielen dürfen die Prüfhilfen (flugTest, duellTest.setzen, duellTest.zielen); Lobby, Countdown, Netz und Treffer laufen echt.
// Bilder: test/bilder/duell_e2e_*.png. Aufruf (Mac mini): ~/drift/sperre.sh node test/duell.cjs [Ordner der gebauten Seite, sonst site] [--nur=zwei,aus,solo,gebiet,rcn1,neuladen,stau,welt]
const fs = require('fs'), path = require('path');
const wurzel = path.join(__dirname, '..'), argv = process.argv.slice(2), ordner = argv.find(a => !a.startsWith('--')) ?? 'site';
const nur = argv.find(a => a.startsWith('--nur='))?.slice(6).split(','), will = f => !nur || nur.includes(f);
const ablage = path.join(wurzel, 'test/bilder'), VERZUG_MS = 100, t0 = Date.now();
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const warten = ms => new Promise(r => setTimeout(r, ms));
const rund = (x, n = 2) => x == null ? x : +(+x).toFixed(n);

(async () => {
  const { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
  const s = await server(path.join(wurzel, ordner)), basis = `http://127.0.0.1:${s.address().port}/index.html?map=parcours&test`;
  const fehler = [];
  // Je Teil ein eigener Browser: Schließt man einen Kontext mit zwei WebGL-Seiten (Metal), stürzt das kopflose Chrome des Mac mini beim nächsten newContext ab.
  // Kontext wie ein iPhone quer; Testsignal mit 6 Werten (6. = Tasten, R1 = 1), werte: 5 wie die RC-N1 vor dem ersten Tastendruck; signalAus = true hält es an. Zählt neue
  // BroadcastChannel und Befehle an eine (falsche) App-Brücke
  let b = null;
  const kontext = async ({ bruecke = false, werte = 6 } = {}) => {
    if (b) await b.close().catch(() => {});
    b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true });
    await c.addInitScript(([bruecke, werte]) => {
      if (!localStorage.getItem('duell-pruefung')) { localStorage.clear(); localStorage.setItem('duell-pruefung', '1'); }
      window.hebel = [1024, 1024, 1024, 1024, 1024, 0].slice(0, werte); window.signalAus = false;
      setInterval(() => { if (!window.signalAus) window.driftSignal?.(window.hebel, 50); }, 20);
      const BC = window.BroadcastChannel; window.kanaele = 0;
      if (BC) window.BroadcastChannel = class extends BC { constructor(n) { super(n); window.kanaele++; } };
      if (bruecke) { window.befehle = []; window.webkit = { messageHandlers: { drift: { postMessage: m => window.befehle.push(String(m)) } } }; }
    }, [bruecke, werte]);
    return c;
  };
  const seite = async (c, name, url = basis) => {
    const p = await c.newPage(); p.on('pageerror', e => fehler.push(name + ': ' + e.message));
    p.on('console', m => m.type() === 'error' && !/404|500|Failed to load resource/.test(m.text()) && fehler.push(name + ': ' + m.text()));
    await p.goto(url);
    await p.waitForFunction(() => window.flugTest && window.duellTest && !document.querySelector('#start').disabled, null, { timeout: 120000 });
    await p.addStyleTag({ content: '.mobile{--edge:59px!important}' });          // Rand des iPhones mit Dynamic Island (wie test/duell_oberflaeche.cjs)
    return p;
  };
  const klick = (p, w) => p.evaluate(w => document.querySelector(w).click(), w);
  const ruhig = (p, ms = 100) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))).then(() => warten(ms));
  const bild = async (p, name) => { fs.mkdirSync(ablage, { recursive: true }); await p.screenshot({ path: path.join(ablage, 'duell_e2e_' + name + '.png') }); };
  const bis = async (p, fn, arg, ms = 15000) => { try { await p.waitForFunction(fn, arg, { timeout: ms, polling: 50 }); return true; } catch { return false; } };
  const zustand = p => p.evaluate(() => duellTest.sitzung?.zustand ?? null);
  const buch = p => p.evaluate(() => (localStorage.getItem('drift-flugbuch') ?? '').split('\n').filter(Boolean).length);
  const zeilenAb = (p, n) => p.evaluate(n => (localStorage.getItem('drift-flugbuch') ?? '').split('\n').filter(Boolean).slice(n).map(z => JSON.parse(z)), n);
  // Duell im Setup einschalten, Pilotenname setzen
  const einschalten = async (p, name) => {
    await klick(p, '#settings'); await ruhig(p);
    await p.evaluate(name => {
      const d = document.querySelector('#duell'); d.checked = true; d.dispatchEvent(new Event('change'));
      const n = document.querySelector('#pilot'); n.value = name; n.dispatchEvent(new Event('input')); n.dispatchEvent(new Event('change'));
    }, name);
    await klick(p, '#save'); await ruhig(p);
  };
  // Ereignisse der Sitzung je Seite: Countdown mit Restzeit bis LOS (ms), Abbrüche mit Grund
  const sitzungLog = p => p.evaluate(() => {
    window.slog = []; const s = duellTest.sitzung;
    s.bei('countdown', ({ um }) => slog.push({ e: 'countdown', t: performance.now(), restMs: Math.round(um - performance.now()) }));
    s.bei('abbruch', a => slog.push({ e: 'abbruch', grund: a.grund, ursache: a.ursache }));
    s.bei('laden', a => slog.push({ e: 'laden', karte: a.karte }));
  });
  // Mitte eines Elements für einen echten Mausklick, dazu was dort obenauf liegt (bedienbar: ein Knopf oder eine Auswahl der Lobby, dann wird dort nicht geklickt)
  const mitte = (p, w) => p.evaluate(w => {
    const q = document.querySelector(w).getBoundingClientRect(), x = q.x + q.width / 2, y = q.y + q.height / 2, e = document.elementFromPoint(x, y);
    return { w, x, y, trifft: e ? e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') : null, inLobby: !!e?.closest('#duellLobby'), bedienbar: !!e?.closest('button,select,input,a,label,summary') };
  }, w);
  // Ort der eigenen Drohne (A) und der gezeigten fremden (B) mitschreiben, Zeit als Epoche (beide Seiten im selben Prozess)
  const mitschreiben = (p, was) => p.evaluate(was => {
    window.spur = []; const t1 = performance.now() + 2200;
    const f = () => { const t = performance.now(), d = was === 'ich' ? flugTest.drohne.p : duellTest.gegner?.p; if (d && (was === 'ich' || duellTest.gegner.sichtbar)) spur.push([performance.timeOrigin + t, d.x, d.y, d.z]); if (t < t1) requestAnimationFrame(f); };
    requestAnimationFrame(f);
  }, was);
  // Für jede gezeigte Probe: Ort der anderen Seite VERZUG_MS vorher (linear zwischen ihren Bildern) → größte und mittlere Abweichung
  const abweichung = (eigen, gezeigt) => {
    const d = [];
    for (const [t, x, y, z] of gezeigt.slice(10)) {
      const ziel = t - VERZUG_MS, j = eigen.findIndex(e => e[0] >= ziel); if (j < 1) continue;
      const a = eigen[j - 1], c = eigen[j], u = (ziel - a[0]) / Math.max(1e-6, c[0] - a[0]);
      d.push(Math.hypot(x - (a[1] + (c[1] - a[1]) * u), y - (a[2] + (c[2] - a[2]) * u), z - (a[3] + (c[3] - a[3]) * u)));
    }
    return { n: d.length, max: rund(Math.max(...d)), mittel: rund(d.reduce((s, x) => s + x, 0) / Math.max(1, d.length)) };
  };
  const weg = sp => sp.length > 1 ? rund(Math.hypot(sp.at(-1)[1] - sp[0][1], sp.at(-1)[2] - sp[0][2], sp.at(-1)[3] - sp[0][3]), 1) : 0;

  try {
    // ================================================================ zwei Seiten
    if (will('zwei')) {
      const c = await kontext(), A = await seite(c, 'A'), B = await seite(c, 'B');
      const vorher = await A.evaluate(() => ({ knopf: !document.querySelector('#duellKnopf').hidden, kanaele: window.kanaele, sitzung: !!duellTest.sitzung, lauf: duellTest.lauf.an }));
      pruefe('Start: Duell aus, kein Knopf, kein Kanal, keine Sitzung', !vorher.knopf && !vorher.kanaele && !vorher.sitzung && !vorher.lauf, vorher);
      const zeilen0 = await buch(A);
      // Setup-Schalter und Pilotenname über die Seite
      for (const [p, name] of [[A, 'Anna'], [B, 'Ben']]) {
        await klick(p, '#settings'); await ruhig(p);
        await p.evaluate(name => {
          const d = document.querySelector('#duell'); d.checked = true; d.dispatchEvent(new Event('change'));
          const n = document.querySelector('#pilot'); n.value = name; n.dispatchEvent(new Event('input')); n.dispatchEvent(new Event('change'));
        }, name);
        await klick(p, '#save'); await ruhig(p);
      }
      const an = await A.evaluate(() => ({ knopf: !document.querySelector('#duellKnopf').hidden, E: [flugTest.einstellungen.duell, flugTest.einstellungen.pilot], kanaele: window.kanaele }));
      pruefe('Setup: Schalter an zeigt „Duell“ im Gebietsmenü, Name gesetzt, noch kein Kanal', an.knopf && an.E.join() === 'true,Anna' && !an.kanaele, an);

      // Lobby: Knopf öffnet sie, die Seiten finden sich und verbinden sich von selbst (genau ein fremdes Gerät)
      await klick(A, '#duellKnopf'); await klick(B, '#duellKnopf');
      const verbunden = (await bis(A, () => duellTest.sitzung?.zustand === 'verbunden' && duellTest.sitzung.uhr.proben >= 3, null, 20000))
        && (await bis(B, () => duellTest.sitzung?.zustand === 'verbunden' && duellTest.sitzung.uhr.proben >= 3, null, 10000));
      await ruhig(A, 300);
      const lobby = await Promise.all([A, B].map(p => p.evaluate(() => ({ offen: document.querySelector('#duellLobby').open, status: document.querySelector('#duellStatus').textContent, kanaele: window.kanaele,
        art: duellTest.transport?.art, gegner: duellTest.sitzung?.gegner?.name, versatz: duellTest.sitzung?.uhr.versatz, rtt: duellTest.sitzung?.uhr.rtt, leitet: duellTest.sitzung?.leitet }))));
      pruefe('Lobby: offen, über den Kanal verbunden, Namen gegenseitig, genau einer leitet', verbunden && lobby.every(l => l.offen && l.art === 'kanal' && l.kanaele === 1) && lobby[0].gegner === 'Ben' && lobby[1].gegner === 'Anna'
        && /^Verbunden mit Ben/.test(lobby[0].status) && /^Verbunden mit Anna/.test(lobby[1].status) && lobby[0].leitet !== lobby[1].leitet, lobby);
      await bild(A, 'lobby');
      const ids = await Promise.all([A, B].map(p => p.evaluate(() => duellTest.sitzung.id))), aKlein = ids[0] < ids[1];

      // ---------------------------------------------------------------- Rennen
      const runde = async (modus) => {
        if (modus) { await klick(A, `#duellModus [data-wert=${modus}]`); await ruhig(A, 300); }
        await klick(A, '#duellBereit'); await ruhig(A, 200); await klick(B, '#duellBereit');
        const cd = (await bis(A, () => duellTest.sitzung?.zustand === 'countdown', null, 15000)) && (await bis(B, () => duellTest.sitzung?.zustand === 'countdown', null, 5000));
        await warten(400);
        const imCountdown = await Promise.all([A, B].map(p => p.evaluate(() => ({ modus: checkFlight().mode, haelt: duellTest.runde?.regeln.haelt(), lauf: duellTest.lauf.an, duell: document.body.classList.contains('duell'),
          zahl: document.querySelector('#duellCountdown').textContent, lobby: document.querySelector('#duellLobby').open, um: duellTest.sitzung.um, timeOrigin: performance.timeOrigin }))));
        const los = (await bis(A, () => duellTest.sitzung?.zustand === 'laeuft', null, 8000)) && (await bis(B, () => duellTest.sitzung?.zustand === 'laeuft', null, 3000));
        // gemeinsamer Start: LOS auf beiden Seiten als Epoche
        const umA = imCountdown[0].timeOrigin + (await A.evaluate(() => duellTest.sitzung.um)), umB = imCountdown[1].timeOrigin + (await B.evaluate(() => duellTest.sitzung.um));
        return { cd, los, imCountdown, startAbstandMs: rund(Math.abs(umA - umB), 1) };
      };
      const r1 = await runde(null);
      pruefe('Rennen: beide bereit → laden → Countdown → LOS, Drohne steht im Countdown, Lobby zu, Duell-Pausenbild', r1.cd && r1.los && r1.imCountdown.every(z => z.modus === 'fly' && z.haelt && z.lauf && z.duell && !z.lobby && /^[123]$/.test(z.zahl))
        && r1.startAbstandMs < 15, r1);
      const st = await A.evaluate(() => ({ ringe: duellTest.strecke.ringe.length, id: duellTest.strecke.id, start: duellTest.strecke.start, spawn: duellTest.runde.spawn }));
      const stB = await B.evaluate(() => ({ spawn: duellTest.runde.spawn }));
      const seitlich = Math.hypot(st.spawn[0] - stB.spawn[0], st.spawn[2] - stB.spawn[2]);
      pruefe('Rennen: beide am Start der Strecke, 3 m nebeneinander (oder genau am Start, wo es eng ist)', (Math.abs(seitlich - 3) < .3 || seitlich < .3) && Math.hypot(st.spawn[0] - st.start[0], st.spawn[2] - st.start[2]) <= 1.6,
        { strecke: st.id, ringe: st.ringe, abstandM: rund(seitlich), A: st.spawn.map(x => rund(x, 1)), B: stB.spawn.map(x => rund(x, 1)) });

      // A fliegt los (Nicken), B schwebt: beide Seiten schreiben 2,2 s mit
      await A.evaluate(() => { window.hebel[3] = 1024 + 380; });
      await Promise.all([mitschreiben(A, 'ich'), mitschreiben(B, 'gegner')]);
      await warten(900); await bild(B, 'hud_rennen'); await warten(1500);
      await A.evaluate(() => { window.hebel[3] = 1024; });
      const spurA = await A.evaluate(() => spur), spurB = await B.evaluate(() => spur);
      const ortAB = abweichung(spurA, spurB);
      pruefe('Rennen: B zeigt A am richtigen Ort (≤ 1,5 m zu A vor VERZUG_MS), A ist dabei geflogen', ortAB.n > 40 && ortAB.max <= 1.5 && weg(spurA) > 3, { ...ortAB, wegA: weg(spurA) });
      // umgekehrt: A zeigt B (B schwebt am Start)
      const ortBA = await A.evaluate(() => duellTest.gegner.p.toArray()), ichB = await B.evaluate(() => flugTest.drohne.p.toArray());
      const dBA = Math.hypot(ortBA[0] - ichB[0], ortBA[1] - ichB[1], ortBA[2] - ichB[2]);
      pruefe('Rennen: A zeigt B am richtigen Ort (≤ 1,5 m)', dBA <= 1.5, { abstandM: rund(dBA) });
      const hudR = await B.evaluate(() => ({ hud: document.querySelector('#duellHud').textContent, marke: !document.querySelector('#duellMarke').hidden || !document.querySelector('#duellPfeil').hidden }));
      pruefe('Rennen: Anzeige „Ring … · Zeit · Platz“ und Marke des Gegners', /^Ring \d+\/\d+ · \d:\d\d,\d\d · ([12]\.|–)/.test(hudR.hud) && hudR.marke, hudR);

      // Durch alle Ringe: vor den nächsten Ring setzen, mit 12 m/s hindurch (die Ringwertung, das Senden und das Ziel laufen echt)
      const durch = p => p.evaluate(async () => {
        const r = duellTest.rennen, st = duellTest.strecke, d = flugTest.drohne, t0 = performance.now(); let versuche = 0;
        while (!r.imZiel && !r.vorbei && performance.now() - t0 < 30000) {
          if (r.wrack) { await new Promise(ok => setTimeout(ok, 100)); continue; }
          const k = r.naechster, g = st.ringe[k], n = g.n, kurs = (Math.atan2(n[0], -n[2]) * 180 / Math.PI + 360) % 360;
          duellTest.setzen([g.c[0] - n[0] * .8, g.c[1] - n[1] * .8, g.c[2] - n[2] * .8, kurs]); d.v.set(n[0] * 12, n[1] * 12, n[2] * 12); versuche++;
          const t1 = performance.now(); while (r.naechster === k && !r.wrack && performance.now() - t1 < 1500) await new Promise(ok => setTimeout(ok, 20));
        }
        return { imZiel: r.imZiel, zeit: r.zeitIch, versuche, ringe: r.ringe };
      });
      const zielA = await durch(A);
      const zwischen = await B.evaluate(() => ({ platz: duellTest.rennen.platz, zielEr: duellTest.rennen.imZielEr, zeitEr: duellTest.rennen.zeitEr, naechsterEr: duellTest.rennen.naechsterEr }));
      const zielB = await durch(B);
      await bis(A, () => duellTest.runde?.ende, null, 5000); await bis(B, () => duellTest.runde?.ende, null, 5000); await ruhig(A, 300);
      const ergR = await Promise.all([A, B].map(p => p.evaluate(() => ({ e: duellTest.runde?.ergebnis, modus: checkFlight().mode, titel: document.querySelector('#duellErgebnis .dTitel').textContent,
        zeigt: !document.querySelector('#duellErgebnis').hidden, art: document.querySelector('#duellErgebnis .dArt').textContent, zeilen: [...document.querySelectorAll('#duellErgebnis tr')].map(z => z.textContent) }))));
      pruefe('Rennen: A und B fliegen durch alle Ringe ins Ziel, B erfährt As Zielzeit', zielA.imZiel && zielB.imZiel && zwischen.zielEr && zwischen.zeitEr === zielA.zeit && zwischen.platz === 2,
        { zielA, zielB, zwischen });
      const [eA, eB] = ergR.map(x => x.e);
      pruefe('Rennen: Ergebnis auf beiden Seiten gleich (Sieger, beide Zeiten), Pausenbild mit „Du gewinnst“ / „Anna gewinnt“', !!eA && !!eB && eA.sieger === 'ich' && eB.sieger === 'er' && eA.zeitIch === eB.zeitEr && eA.zeitEr === eB.zeitIch
        && eA.grund === 'Beide im Ziel' && eB.grund === 'Beide im Ziel' && ergR.every(x => x.modus === 'finish' && x.zeigt) && ergR[0].titel === 'Du gewinnst' && ergR[1].titel === 'Anna gewinnt', ergR);
      await bild(A, 'ergebnis');

      // ---------------------------------------------------------------- Gefecht
      await klick(A, '#duellZurueck'); await klick(B, '#duellZurueck'); await ruhig(A, 300);
      const zurueck = await Promise.all([A, B].map(p => p.evaluate(() => ({ modus: checkFlight().mode, lobby: document.querySelector('#duellLobby').open, z: duellTest.sitzung?.zustand, lauf: duellTest.lauf.an, duell: document.body.classList.contains('duell') }))));
      pruefe('Zur Lobby: Gebietsmenü mit offener Lobby, weiter verbunden, kein Duell-Lauf', zurueck.every(z => z.modus === 'menu' && z.lobby && z.z === 'verbunden' && !z.lauf && !z.duell), zurueck);
      const r2 = await runde('gefecht');
      const gf = await Promise.all([A, B].map(p => p.evaluate(() => ({ modus: duellTest.runde?.modus, spawn: duellTest.runde?.spawn, ich: flugTest.drohne.p.toArray(), gegner: duellTest.gegner?.p.toArray(), sichtbar: duellTest.gegner?.sichtbar, L: duellTest.strecke.laenge }))));
      const dA = Math.hypot(...gf[0].gegner.map((v, i) => v - gf[1].ich[i])), dB = Math.hypot(...gf[1].gegner.map((v, i) => v - gf[0].ich[i])), auseinander = Math.hypot(...gf[0].ich.map((v, i) => v - gf[1].ich[i]));
      pruefe('Gefecht: Countdown und LOS, beide an ihren Starts (gefechtStarts), fremde Drohne auf beiden Seiten am richtigen Ort (≤ 1,5 m)', r2.cd && r2.los && gf.every(g => g.modus === 'gefecht' && g.sichtbar) && dA <= 1.5 && dB <= 1.5 && auseinander > 50,
        { abstandAzeigtB: rund(dA), abstandBzeigtA: rund(dB), auseinanderM: rund(auseinander, 1), startAbstandMs: r2.startAbstandMs });
      // A setzt sich 15 m vor B auf die Linie (dort ist frei) und zielt auf die gezeigte Drohne, Abzug R1 (6. Wert des Testsignals)
      const L = gf[0].L, sB = L > 180 ? (aKlein ? L / 2 + 60 : L / 2 - 60) : (aKlein ? L * 3 / 4 : L / 4), sA = aKlein ? sB - 15 : sB + 15;
      await A.evaluate(([sA]) => { const p = duellTest.strecke.punktBei(sA).p, g = duellTest.gegner.p, kurs = (Math.atan2(g.x - p[0], -(g.z - p[2])) * 180 / Math.PI + 360) % 360; duellTest.setzen([...p, kurs]); duellTest.zielen = true; }, [sA]);
      await warten(400); await A.evaluate(() => { window.hebel[5] = 1; });
      const getroffen = await bis(B, () => duellTest.gefecht.schildIch < 100, null, 6000);
      await warten(700);
      const schild = { B: await B.evaluate(() => duellTest.gefecht.schildIch), A_sieht: await A.evaluate(() => duellTest.gefecht.schildEr), hitzeA: rund(await A.evaluate(() => duellTest.gefecht.hitze)) };
      await bild(A, 'hud_gefecht');
      pruefe('Gefecht: Treffer senkt den Schild drüben, A sieht denselben Schild', getroffen && schild.B < 100 && Math.abs(schild.A_sieht - schild.B) <= 6, schild);
      const ab1 = (await bis(A, () => duellTest.gefecht.punkteIch >= 1, null, 8000)) && (await bis(B, () => duellTest.gefecht.punkteEr >= 1, null, 3000));
      const punkte1 = { A: await A.evaluate(() => [duellTest.gefecht.punkteIch, duellTest.gefecht.punkteEr]), B: await B.evaluate(() => [duellTest.gefecht.punkteIch, duellTest.gefecht.punkteEr, duellTest.gefecht.wrack]) };
      pruefe('Gefecht: Abschuss auf beiden Seiten gezählt (A 1 : 0, B 0 : 1, B im Wrack)', ab1 && punkte1.A.join() === '1,0' && punkte1.B.slice(0, 2).join() === '0,1' && punkte1.B[2], punkte1);
      // Weiter bis 5 Abschüsse; im Wrack und im Schutz des Gegners Feuer los lassen (sonst überhitzt das MG nur)
      const tEnde = Date.now() + 70000;
      while (Date.now() < tEnde && !(await A.evaluate(() => !duellTest.runde || duellTest.runde.ende))) {
        await A.evaluate(() => { const f = duellTest.gegner?.f ?? 0; window.hebel[5] = f & 10 ? 0 : 1; }); await warten(80);
      }
      await A.evaluate(() => { window.hebel[5] = 0; duellTest.zielen = false; });
      await bis(B, () => duellTest.runde?.ende, null, 5000); await ruhig(A, 300);
      const ergG = await Promise.all([A, B].map(p => p.evaluate(() => ({ e: duellTest.runde?.ergebnis, modus: checkFlight().mode, titel: document.querySelector('#duellErgebnis .dTitel').textContent }))));
      const [gA, gB] = ergG.map(x => x.e);
      pruefe('Gefecht: 5 Punkte beenden die Runde, Ergebnis auf beiden Seiten gleich', !!gA && !!gB && gA.sieger === 'ich' && gB.sieger === 'er' && gA.punkteIch === 5 && gB.punkteEr === 5 && gA.punkteEr === gB.punkteIch
        && gA.grund === '5 Punkte' && gB.grund === '5 Punkte' && ergG[0].titel === 'Du gewinnst' && ergG[1].titel === 'Anna gewinnt' && ergG.every(x => x.modus === 'finish'), ergG);
      await bild(B, 'ergebnis_gefecht');
      const zeilen1 = await buch(A);
      pruefe('Flugbuch: keine Zeile aus dem Duell (Rennen und Gefecht)', zeilen1 === zeilen0, { vorher: zeilen0, nachher: zeilen1 });

      // ---------------------------------------------------------------- Trennen
      await klick(A, '#duellRevanche'); await ruhig(A, 150); await klick(B, '#duellRevanche');
      const r3 = (await bis(A, () => duellTest.sitzung?.zustand === 'laeuft', null, 15000)) && (await bis(B, () => duellTest.sitzung?.zustand === 'laeuft', null, 3000));
      await warten(500); const tZu = Date.now(); await B.close();
      const verloren = await bis(A, () => duellTest.runde?.ende && duellTest.runde.ergebnis?.grund === 'Verbindung verloren', null, 12000);
      await ruhig(A, 200);
      const nachZu = await A.evaluate(() => ({ titel: document.querySelector('#duellErgebnis .dTitel').textContent, modus: checkFlight().mode, z: duellTest.sitzung?.zustand, lauf: duellTest.lauf.an,
        revancheWeg: document.querySelector('#duellRevanche').hidden }));
      pruefe('Trennen: Seite B zu → A zeigt „Abgebrochen“ (Verbindung verloren), ohne Revanche, sucht wieder', r3 && verloren && nachZu.titel === 'Abgebrochen' && nachZu.modus === 'finish' && nachZu.z === 'suchen' && !nachZu.lauf && nachZu.revancheWeg,
        { revanche: r3, nachMs: Date.now() - tZu, ...nachZu });
      // ohne Hänger: Fluggebiet → Menü, Netz aus, Übungsflug wie immer (mit Flugbuchzeile)
      await klick(A, '#exit'); await ruhig(A, 300);
      const menue = await A.evaluate(() => ({ modus: checkFlight().mode, sitzung: !!duellTest.sitzung, lauf: duellTest.lauf.an, duell: document.body.classList.contains('duell'), lobby: document.querySelector('#duellLobby').open,
        linieDuell: !!flugTest.linie.pruefzugang.szene.getObjectByName('duell_linie'), gegner: !!duellTest.szene?.getObjectByName('duell_gegner'), spuren: !!duellTest.szene?.getObjectByName('duell_spuren') }));
      await klick(A, '#start'); const fliegt = await bis(A, () => checkFlight().mode === 'fly' && flugTest.drohne.elapsed > 1.2, null, 8000);
      await A.keyboard.press('Escape'); await ruhig(A, 300);
      const ueben = await A.evaluate(() => ({ modus: checkFlight().mode, grund: document.querySelector('#reason').textContent }));
      const zeilen2 = await buch(A);
      pruefe('Danach: Fluggebiet führt ins Menü, Netz und Duell aus, Gegner und Effekte aus der Szene, Übungsflug mit Flugbuchzeile', menue.modus === 'menu' && !menue.sitzung && !menue.lauf && !menue.duell && !menue.lobby && !menue.linieDuell && !menue.gegner && !menue.spuren
        && fliegt && ueben.modus === 'pause' && zeilen2 === zeilen1 + 1, { menue, fliegt, ueben, zeilen: [zeilen1, zeilen2] });
    }

    // ================================================================ Duell aus
    if (will('aus')) {
      const c = await kontext({ bruecke: true }), P = await seite(c, 'aus');
      await klick(P, '#settings'); await ruhig(P); const setup = await P.evaluate(() => ({ an: document.querySelector('#duell').checked })); await klick(P, '#save'); await ruhig(P);
      await klick(P, '#start'); const fliegt = await bis(P, () => checkFlight().mode === 'fly' && flugTest.drohne.elapsed > 1, null, 8000);
      await P.keyboard.press('Escape'); await ruhig(P, 300); await klick(P, '#exit'); await ruhig(P, 300);
      const aus = await P.evaluate(() => ({ kanaele: window.kanaele, duell: window.befehle.filter(b => b.startsWith('duell;')).length, flug: window.befehle.filter(b => b.startsWith('flug;')).length, knopf: !document.querySelector('#duellKnopf').hidden,
        sitzung: !!duellTest.sitzung, bruecke: typeof window.driftDuell, modus: checkFlight().mode, lauf: duellTest.lauf.an }));
      pruefe('Duell aus: kein BroadcastChannel, kein Befehl „duell;“ an die App, kein Knopf; der Übungsflug steht im Flugbuch (über die App)', !setup.an && fliegt && !aus.kanaele && !aus.duell && aus.flug === 1 && !aus.knopf && !aus.sitzung && aus.bruecke === 'undefined' && aus.modus === 'menu' && !aus.lauf, aus);
    }

    // ================================================================ Übungsgegner
    if (will('solo')) {
      const c = await kontext(), P = await seite(c, 'solo', basis + '&duell=auto&gegner=bot&modus=gefecht&pilot=Solo');
      const los = await bis(P, () => duellTest.sitzung?.zustand === 'laeuft', null, 20000);
      const st = await P.evaluate(() => ({ art: duellTest.transport?.art, gegner: duellTest.sitzung?.gegner?.name, modus: duellTest.runde?.modus, name: duellTest.sitzung?.name, kanaele: window.kanaele, lobby: document.querySelector('#duellLobby').open }));
      pruefe('Übungsgegner: Testschalter öffnet die Lobby, meldet bereit, die Runde läuft (ohne Kanal)', los && st.art === 'bot' && st.gegner === 'Übungsgegner' && st.modus === 'gefecht' && st.name === 'Solo' && !st.kanaele && !st.lobby, st);
      // Ort: gezeigt gegen seine echte Drohne VERZUG_MS vorher (gleiche Uhr)
      await P.evaluate(() => {
        window.botSpur = []; window.zeigSpur = []; const t1 = performance.now() + 2500;
        const f = () => { const t = performance.now(), d = duellTest.transport.stand.drohne, g = duellTest.gegner; if (d) botSpur.push([t, d.p.x, d.p.y, d.p.z]); if (g?.sichtbar) zeigSpur.push([t, g.p.x, g.p.y, g.p.z]); if (t < t1) requestAnimationFrame(f); };
        requestAnimationFrame(f);
      });
      await warten(1500); await bild(P, 'solo'); await warten(1200);
      const ort = abweichung(await P.evaluate(() => botSpur), await P.evaluate(() => zeigSpur)), wegBot = weg(await P.evaluate(() => botSpur));
      pruefe('Übungsgegner: fliegt und wird am richtigen Ort gezeigt (≤ 1,5 m)', ort.n > 40 && ort.max <= 1.5 && wegBot > 5, { ...ort, wegBotM: wegBot });
      await P.evaluate(() => { duellTest.zielen = true; window.hebel[5] = 1; });
      const traf = await bis(P, () => duellTest.gefecht.schildEr < 100 || duellTest.gefecht.punkteIch > 0, null, 10000);
      await P.evaluate(() => { window.hebel[5] = 0; duellTest.zielen = false; });
      const tr = await P.evaluate(() => ({ schildEr: duellTest.gefecht.schildEr, botSchild: duellTest.transport.stand.gefecht?.schildIch, punkte: duellTest.gefecht.punkteIch, schuesseBot: duellTest.transport.stand.schuesse }));
      pruefe('Übungsgegner: nimmt Treffer (sein Schild sinkt auf beiden Seiten gleich)', traf && (tr.schildEr < 100 || tr.punkte > 0) && Math.abs((tr.botSchild ?? 100) - tr.schildEr) <= 6, tr);
      // Ein Treffer kurz nach dem Abschuss (der Gegner meldet sein Wrack erst mit dem nächsten Zustand) lässt „Abschuss!“ und die rote Marke stehen
      const nachAb = await P.evaluate(() => { duellTest.gefecht.melden('abschuss'); duellTest.gefecht.melden('treffer'); return { klasse: document.querySelector('#duellTreffer').className, meldung: document.querySelector('#duellMeldung').textContent }; });
      pruefe('Gefecht: ein Nachzügler-Treffer gleich nach dem Abschuss überschreibt „Abschuss!“ und die rote Marke nicht', nachAb.klasse === 'abschuss' && nachAb.meldung === 'Abschuss!', nachAb);
      // Eigener Absturz (Wunsch vom 25.12.): ein Punkt für den Übungsgegner, auf beiden Seiten gezählt, Meldung mit seinem Namen
      await bis(P, () => !duellTest.gefecht.wrack && !duellTest.runde?.ende, null, 5000);
      const vorAb = await P.evaluate(() => ({ er: duellTest.gefecht.punkteEr, bot: duellTest.transport.stand.gefecht?.punkteIch ?? null }));
      const abgestuerzt = await P.evaluate(() => duellTest.gefecht.absturz()), meldungAb = await P.evaluate(() => document.querySelector('#duellMeldung').textContent);
      const zaehlt = await bis(P, n => duellTest.transport.stand.gefecht?.punkteIch === n, (vorAb.bot ?? -9) + 1, 3000);
      const nachAbsturz = await P.evaluate(() => ({ er: duellTest.gefecht.punkteEr, bot: duellTest.transport.stand.gefecht?.punkteIch ?? null }));
      pruefe('Übungsgegner: eigener Absturz gibt ihm einen Punkt (auf beiden Seiten), Meldung „Absturz · Punkt für Übungsgegner · neu in 3 s“',
        abgestuerzt && zaehlt && nachAbsturz.er === vorAb.er + 1 && nachAbsturz.bot === vorAb.bot + 1 && meldungAb === 'Absturz · Punkt für Übungsgegner · neu in 3 s', { vorAb, nachAbsturz, meldungAb });
      await bis(P, () => !duellTest.gefecht.wrack, null, 5000);
      await P.keyboard.press('Escape'); await ruhig(P, 300);
      const pause = await P.evaluate(() => ({ modus: checkFlight().mode, grund: document.querySelector('#reason').textContent, bits: duellTest.gefecht.bits() }));
      await klick(P, '#exit'); await ruhig(P, 400);
      const ende = await P.evaluate(() => ({ modus: checkFlight().mode, sitzung: !!duellTest.sitzung, lauf: duellTest.lauf.an, profil: flugTest.einstellungen.profile }));
      pruefe('Übungsgegner: Pause zeigt „Duell · Gefecht“ und schickt das Pause-Bit, Fluggebiet beendet das Duell', pause.modus === 'pause' && /Duell · Gefecht/.test(pause.grund) && (pause.bits & 4) === 4 && ende.modus === 'menu' && !ende.sitzung && !ende.lauf, { pause, ende });
    }
    // ================================================================ Gebietswechsel beim Warten, Flugbuch mit offenem Übungsflug
    if (will('gebiet')) {
      const c = await kontext(), A = await seite(c, 'A'), B = await seite(c, 'B', basis.replace('map=parcours', 'map=teufelsberg'));
      await einschalten(A, 'Anna'); await einschalten(B, 'Ben');
      // B öffnet zuerst und ändert die Lobby zweimal (n = 3): sein Gebiet gilt, gleich welche id kleiner ist
      await klick(B, '#duellKnopf'); await bis(B, () => duellTest.sitzung?.zustand === 'suchen', null, 5000);
      await B.evaluate(() => { duellTest.sitzung.setzeLobby({ modus: 'gefecht' }); duellTest.sitzung.setzeLobby({ modus: 'rennen' }); });
      await klick(A, '#duellKnopf');
      const verbunden = (await bis(A, () => duellTest.sitzung?.zustand === 'verbunden' && duellTest.sitzung.uhr.proben >= 3, null, 20000))
        && (await bis(B, () => duellTest.sitzung?.zustand === 'verbunden' && duellTest.sitzung.uhr.proben >= 3, null, 10000));
      await ruhig(A, 300);
      const l0 = await Promise.all([A, B].map(p => p.evaluate(() => ({ karte: duellTest.sitzung.lobby.karte, platz: checkFlight().place, wache: duellTest.wache, auswahl: document.querySelector('#duellKarte')?.value ?? null }))));
      pruefe('Gebiet: verbunden, Bs Gebiet (Teufelsberg, 2) gilt, A steht auf dem Parcours (4), Wache der Lobby läuft', verbunden && l0.every(l => l.karte === 2 && l.wache) && l0[0].platz === 4 && l0[1].platz === 2, l0);
      await sitzungLog(A); await sitzungLog(B);

      // ---------------------------------------------------------------- Runde 1: B wartet, A lädt; B versucht Gebiet und Start, dann die Umgehung
      await klick(A, '#duellBereit'); await ruhig(A, 150); await klick(B, '#duellBereit');
      const wartet = await bis(B, () => duellTest.sitzung?.zustand === 'laden' && duellTest.sitzung.geladenIch, null, 5000);
      const ziele = [await mitte(B, '#spots button[data-id="4"]'), await mitte(B, '#start')];
      for (const z of ziele) if (!z.bedienbar) await B.mouse.click(z.x, z.y);
      await B.evaluate(() => document.activeElement?.blur?.()); for (const k of ['Digit5', 'Enter', 'KeyR']) await B.keyboard.press(k);
      await warten(250);
      const warteB = await B.evaluate(() => ({ z: duellTest.sitzung.zustand, lobby: document.querySelector('#duellLobby').open, modus: checkFlight().mode, platz: checkFlight().place,
        status: document.querySelector('#duellStatus').textContent, bereitAus: document.querySelector('#duellBereit').disabled, wache: duellTest.wache }));
      const laedtA = await A.evaluate(() => ({ z: duellTest.sitzung.zustand, geladen: duellTest.sitzung.geladenIch, lobby: document.querySelector('#duellLobby').open, status: document.querySelector('#duellStatus').textContent }));
      await bild(B, 'gebiet_wartet');
      pruefe('Gebiet: B wartet mit offener Lobby; Mausklick auf Gebiet und „Flug starten“, Tasten 5, Enter und R ändern nichts (Menü gesperrt); A lädt mit offener Lobby',
        wartet && warteB.z === 'laden' && warteB.lobby && warteB.modus === 'menu' && warteB.platz === 2 && warteB.bereitAus && warteB.wache && laedtA.lobby && laedtA.z === 'laden'
        && ziele.every(z => z.inLobby && !z.trifft?.startsWith('button#spots') && z.trifft !== 'button#start'), { warteB, laedtA, ziele });
      // Umgehung (nur Prüfung): der Haken des Gebietsknopfs lädt den Parcours, während A noch lädt
      await B.evaluate(() => document.querySelector('#spots button[data-id="4"]').onclick());
      const ab = (await bis(B, () => slog.some(x => x.e === 'abbruch'), null, 30000)) && (await bis(A, () => slog.some(x => x.e === 'abbruch'), null, 5000));
      await ruhig(A, 300);
      const nachAb = await Promise.all([A, B].map(p => p.evaluate(() => ({ z: duellTest.sitzung?.zustand, ab: slog.find(x => x.e === 'abbruch'), lobby: document.querySelector('#duellLobby').open,
        status: document.querySelector('#duellStatus').textContent, platz: checkFlight().place, modus: checkFlight().mode, ergebnis: duellTest.runde?.ergebnis?.grund ?? null, lauf: duellTest.lauf.an,
        titel: duellTest.runde ? document.querySelector('#duellErgebnis .dTitel').textContent : null, revanche: duellTest.runde ? !document.querySelector('#duellRevanche').hidden : null }))));
      pruefe('Gebiet: B wechselt beim Warten trotzdem das Gebiet → beim Countdown „Gebiet gewechselt“ auf beiden Seiten, beide verbunden, B in der Lobby mit dem Grund; A (schon im Countdown) sieht „Abgebrochen“',
        ab && nachAb.every(x => x.ab?.grund === 'Gebiet gewechselt' && x.z === 'verbunden' && !x.lauf) && nachAb[1].ab.ursache === 'ich' && nachAb[0].ab.ursache === 'gegner'
        && nachAb[1].lobby && nachAb[1].platz === 4 && nachAb[1].modus === 'menu' && /Gebiet gewechselt/.test(nachAb[1].status) && (nachAb[0].titel === null || nachAb[0].titel === 'Abgebrochen'), nachAb);
      if (await A.evaluate(() => !!duellTest.runde)) { await klick(A, '#duellZurueck'); await ruhig(A, 300); }

      // ---------------------------------------------------------------- Runde 2: A wartet (jetzt auf dem Teufelsberg), B lädt; A beginnt beim Warten einen Übungsflug
      await A.evaluate(() => { slog.length = 0; }); await B.evaluate(() => { slog.length = 0; });
      const zeilen0 = await buch(A);
      await klick(A, '#duellBereit'); await ruhig(A, 150); await klick(B, '#duellBereit');
      const wartetA = await bis(A, () => duellTest.sitzung?.zustand === 'laden' && duellTest.sitzung.geladenIch, null, 5000);
      const warteA = await A.evaluate(() => ({ lobby: document.querySelector('#duellLobby').open, modus: checkFlight().mode, platz: checkFlight().place, status: document.querySelector('#duellStatus').textContent }));
      // Umgehung (nur Prüfung): „Flug starten“ über den Haken des Knopfs; A schwebt, bis der Countdown kommt
      await A.evaluate(() => { window.uebAb = performance.now(); document.querySelector('#start').onclick(); });
      const uebt = await bis(A, () => checkFlight().mode === 'fly' && !duellTest.lauf.an, null, 3000);
      const lauf = (await bis(A, () => duellTest.sitzung?.zustand === 'laeuft', null, 60000)) && (await bis(B, () => duellTest.sitzung?.zustand === 'laeuft', null, 5000));
      await warten(1200);
      const imFlug = await Promise.all([A, B].map(p => p.evaluate(() => ({ platz: checkFlight().place, modus: checkFlight().mode, strecke: duellTest.strecke?.id, ich: flugTest.drohne.p.toArray(), gegner: duellTest.gegner?.p.toArray(),
        sichtbar: duellTest.gegner?.sichtbar, lobby: document.querySelector('#duellLobby').open, wache: duellTest.wache, countdown: slog.find(x => x.e === 'countdown')?.restMs }))));
      const dAB = Math.hypot(...imFlug[0].gegner.map((v, i) => v - imFlug[1].ich[i])), dBA = Math.hypot(...imFlug[1].gegner.map((v, i) => v - imFlug[0].ich[i]));
      pruefe('Gebiet: A wartet mit offener Lobby, B lädt; beide fliegen im Teufelsberg dieselbe Strecke, fremde Drohne am richtigen Ort (≤ 1,5 m), Lobby und Wache zu',
        wartetA && warteA.lobby && warteA.platz === 2 && lauf && imFlug.every(x => x.platz === 2 && x.modus === 'fly' && !x.lobby && !x.wache && x.sichtbar) && imFlug[0].strecke === imFlug[1].strecke && dAB <= 1.5 && dBA <= 1.5,
        { warteA, strecke: imFlug.map(x => x.strecke), dAB: rund(dAB), dBA: rund(dBA) });
      pruefe(`Gebiet: Countdown nach dem Laden ${imFlug.map(x => x.countdown).join('/')} ms (A/B, höchstens 3,5 s)`, imFlug.every(x => Number.isFinite(x.countdown) && x.countdown <= 3510 && x.countdown >= 2500), imFlug.map(x => x.countdown));
      // In der Runde 3 s vorwärts: steht davon etwas im Flugbuch?
      await A.evaluate(() => { window.hebel[3] = 1024 + 300; }); await warten(3000); await A.evaluate(() => { window.hebel[3] = 1024; });
      const wegA = await A.evaluate(() => +flugTest.drohne.distance.toFixed(1)), offen = await A.evaluate(() => localStorage.getItem('drift-flug-offen'));
      const geschwebt = await A.evaluate(() => +((slog.find(x => x.e === 'countdown').t - uebAb) / 1000).toFixed(2));
      const neu = await zeilenAb(A, zeilen0);
      await A.keyboard.press('Escape'); await ruhig(A, 300); await klick(A, '#exit'); await ruhig(A, 300);
      const nachExit = await zeilenAb(A, zeilen0), aus = await A.evaluate(() => ({ modus: checkFlight().mode, sitzung: !!duellTest.sitzung, wache: duellTest.wache, lobby: document.querySelector('#duellLobby').open }));
      const bEnde = await bis(B, () => duellTest.runde?.ende && duellTest.sitzung?.zustand === 'suchen', null, 12000); await ruhig(B, 300);
      const bSieht = await B.evaluate(() => ({ modus: checkFlight().mode, z: duellTest.sitzung?.zustand, grund: duellTest.runde?.ergebnis?.grund, titel: document.querySelector('#duellErgebnis .dTitel').textContent,
        revancheWeg: document.querySelector('#duellRevanche').hidden, zurLobby: !document.querySelector('#duellZurueck').hidden }));
      pruefe('Gebiet: A verlässt das Duell → B sieht das Ergebnis (aufgegeben), Revanche weg, sobald die Verbindung fehlt; „Zur Lobby“ bleibt', bEnde && bSieht.modus === 'finish' && bSieht.revancheWeg && bSieht.zurLobby, bSieht);
      pruefe('Flugbuch: Übungsflug vom Warten endet beim Countdown als „Neustart“ (geschwebt), die Duellrunde (3 s vorwärts) und ihre Pause stehen nicht darin',
        uebt && wegA > 5 && neu.length === 1 && neu[0].ende === 'Neustart' && Math.abs(neu[0].sek - geschwebt) < .5 && neu[0].meter < 3 && !offen && nachExit.length === 1 && aus.modus === 'menu' && !aus.sitzung && !aus.wache && !aus.lobby,
        { uebt, wegA, geschwebt, neu, offen, nachExit: nachExit.length, aus });
      await klick(A, '#start'); const fliegt = await bis(A, () => checkFlight().mode === 'fly' && flugTest.drohne.elapsed > 1.2, null, 8000);
      await A.keyboard.press('Escape'); await ruhig(A, 300);
      const danach = await zeilenAb(A, zeilen0);
      pruefe('Flugbuch: danach ein Übungsflug wie immer (Zeile „Pause“)', fliegt && danach.length === 2 && danach[1].ende === 'Pause', danach.map(z => [z.ende, z.sek]));
    }

    // ================================================================ RC-N1 (5 Werte): Bereit nur mit Signal, im Gefecht Autofeuer; mit Tasten (6 Werte) von Hand
    if (will('rcn1')) {
      const c = await kontext({ werte: 5 }), P = await seite(c, 'rcn1');
      await einschalten(P, 'Cleo');
      await klick(P, '#duellKnopf'); await klick(P, '#duellGegner [data-wert=bot]');
      const da = await bis(P, () => duellTest.sitzung?.zustand === 'verbunden' && !!duellTest.sitzung.gegner, null, 10000);
      await klick(P, '#duellModus [data-wert=gefecht]'); await ruhig(P, 400);
      const knopf = () => P.evaluate(() => ({ aus: document.querySelector('#duellBereit').disabled, text: document.querySelector('#duellBereit').textContent, tipp: document.querySelector('#duellTipp')?.textContent ?? null, wache: duellTest.wache }));
      const mit = await knopf();
      await P.evaluate(() => { window.signalAus = true; }); const gesperrt = await bis(P, () => document.querySelector('#duellBereit').disabled, null, 2000); const ohne = await knopf();
      await P.evaluate(() => { window.signalAus = false; }); const frei = await bis(P, () => !document.querySelector('#duellBereit').disabled, null, 2000); const wieder = await knopf();
      pruefe('RC-N1: Bereit mit Signal frei (Abzug „automatisch“), Signal weg → gesperrt, wieder da → frei; die Wache der Lobby zeichnet nach', da && !mit.aus && /automatisch/.test(mit.tipp ?? '') && mit.wache && gesperrt && ohne.aus && frei && !wieder.aus,
        { mit, ohne, wieder });
      // Erster Druck einer hinteren Taste: Ab dann schickt die RC-N1 6 Werte (Bit 64 Kennung, Bit 1 gedrückt), die Wache zeichnet die Lobby neu. 6 Werte ohne Bit 64
      // wie vom PS5-Controller zeigen R1, wieder 5 Werte (wie nach einer neuen Verbindung) „automatisch“
      const tipp = text => bis(P, text => document.querySelector('#duellTipp')?.textContent === text, text, 2000);
      await P.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024, 65]; }); const rcDruck = await tipp('Abzug: hintere Taste');
      await P.evaluate(() => { window.hebel[5] = 64; }); await warten(400); const rcLos = await knopf();
      await P.evaluate(() => { window.hebel[5] = 0; }); const ps5 = await tipp('Abzug: R1');
      await P.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024]; }); const fuenf = await tipp('Abzug: automatisch, wenn der Gegner im Fadenkreuz ist');
      pruefe('RC-N1 mit Tasten: 6. Wert 65 → Lobby „Abzug: hintere Taste“, losgelassen (64) bleibt es dabei; 6 Werte ohne Bit 64 (PS5) → „Abzug: R1“; wieder 5 Werte → „automatisch …“',
        rcDruck && rcLos.tipp === 'Abzug: hintere Taste' && !rcLos.aus && ps5 && fuenf, { rcDruck, rcLos, ps5, fuenf });
      // Strecke, die es auf diesem iPhone nicht gibt: kein Flug auf einer anderen Strecke, Lobby mit Hinweis
      await P.evaluate(() => duellTest.sitzung.setzeLobby({ linie: 'gibt-es-nicht' })); await ruhig(P, 300);
      await klick(P, '#duellBereit');
      const fehlt = await bis(P, () => duellTest.sitzung?.zustand === 'verbunden' && /Strecke fehlt/.test(document.querySelector('#duellStatus').textContent), null, 8000);
      const fehltStand = await P.evaluate(() => ({ z: duellTest.sitzung.zustand, status: document.querySelector('#duellStatus').textContent, lobby: document.querySelector('#duellLobby').open, runde: !!duellTest.runde, lauf: duellTest.lauf.an }));
      pruefe('Strecke fehlt: unbekannte Strecke im Auftrag → Abbruch beim Laden, Lobby mit „Strecke fehlt auf diesem iPhone …“, keine Runde', fehlt && fehltStand.lobby && !fehltStand.runde && !fehltStand.lauf, fehltStand);
      await P.evaluate(() => duellTest.sitzung.setzeLobby({ linie: null })); await ruhig(P, 300);
      // Countdown mit Zuschlag: beste Laufzeit 220 ms angenommen → 3000 + 440 ms. Angezeigt und gepiept wird trotzdem ab 3 (nicht 4)
      await P.evaluate(() => {
        Object.defineProperty(duellTest.sitzung.uhr, 'rttBeste', { get: () => 220, set() {}, configurable: true });
        window.zaehlt = []; const T = duellTest.ton, alt = T.zaehlen; T.zaehlen = n => { zaehlt.push(n); return alt.call(T, n); };
        // formel: Startzeit minus jetzt, als die Sitzung sie festlegt; rest: was davon bleibt, wenn die Runde aufgebaut ist (nach rundeBeginnen)
        window.cdFormel = null; window.cdRest = null; window.zahlen = new Set();
        const s = duellTest.sitzung, cd = s._countdown; s._countdown = function (um) { cdFormel = Math.round(um - this.jetzt()); return cd.call(this, um); };
        s.bei('countdown', ({ um }) => { cdRest = Math.round(um - performance.now()); });
        const e = document.querySelector('#duellCountdown'); new MutationObserver(() => { const z = e.textContent.trim(); if (z) zahlen.add(z); }).observe(e, { childList: true, subtree: true, characterData: true });
      });
      await klick(P, '#duellBereit');
      const los = await bis(P, () => duellTest.sitzung?.zustand === 'laeuft', null, 20000); await warten(400);
      const cd = await P.evaluate(() => ({ formelMs: cdFormel, restMs: cdRest, ton: zaehlt.slice(), zahlen: [...zahlen] }));
      pruefe(`Countdown mit Zuschlag ${cd.formelMs} ms (3000 + 2 × 220), nach dem Aufbau noch ${cd.restMs} ms: Ton zählt ${cd.ton.join(', ')}, angezeigt ${cd.zahlen.join(', ')}`,
        los && Math.abs(cd.formelMs - 3440) <= 1 && cd.restMs > 3000 && cd.ton.join() === '3,2,1,0' && !cd.zahlen.includes('4') && cd.zahlen.includes('3'), cd);
      // 18 m vor den Übungsgegner setzen, Blick auf ihn; der Schuss zielt auf die gezeigte Drohne (zielen). Kein R1, keine Taste F
      const vorDenGegner = () => P.evaluate(() => {
        const g = duellTest.gegner.p, st = duellTest.transport.stand.drohne, v = st.v.clone(); if (v.lengthSq() < .01) v.set(0, 0, -1); v.normalize();
        const pos = st.p.clone().addScaledVector(v, 18), kurs = (Math.atan2(g.x - pos.x, -(g.z - pos.z)) * 180 / Math.PI + 360) % 360; duellTest.setzen([pos.x, pos.y, pos.z, kurs]); duellTest.zielen = true;
      });
      await vorDenGegner();
      const traf = await bis(P, () => duellTest.gefecht.schildEr < 100 || duellTest.gefecht.punkteIch > 0, null, 6000);
      const tr = await P.evaluate(() => ({ autofeuer: flugTest.einstellungen.autofeuer ?? null, werte: window.hebel.length, schildEr: duellTest.gefecht.schildEr, punkte: duellTest.gefecht.punkteIch, hitze: +duellTest.gefecht.hitze.toFixed(2) }));
      await P.evaluate(() => { duellTest.zielen = false; });
      pruefe('RC-N1: 5 Werte, Autofeuer im Setup aus → schießt im Gefecht von selbst und trifft den Übungsgegner', los && traf && tr.autofeuer !== true && tr.werte === 5, tr);
      // Handbetrieb: Mit Tasten von der RC-N1 (6 Werte) gilt der Schalter im Setup (aus). Die Drohne schießt dann nicht mehr von selbst, auch nicht mit dem Übungsgegner
      // im Fadenkreuz (je Bild geprüft wie beim Autofeuer mit Gefecht.imKegel), sondern nur, solange eine Taste gedrückt ist (65). Gezählt werden die eigenen Schüsse
      // (Ereignis „schuss“). Vorher Wrack, Überhitzung und Schutz des Gegners abwarten; ein Wrack mitten im Druck dauert 3 s, darum bis zu 5 s für den ersten Schuss
      await P.evaluate(() => {
        window.schuesse = 0; duellTest.gefecht.bei('schuss', () => { window.schuesse++; });
        window.fenster = ms => new Promise(ok => {
          const g = duellTest.gefecht, t1 = performance.now() + ms, n0 = window.schuesse; let imVisier = 0, bilder = 0;
          const f = () => {
            // im Fadenkreuz zählt nur, wo das Autofeuer geschossen hätte: eigene Drohne nicht im Wrack, nicht überhitzt, nicht in der Pause
            const er = duellTest.gegner, ich = flugTest.drohne.p; bilder++;
            if (!g.wrack && !g.ueberhitzt && !g.pause && er?.sichtbar && g.imKegel(ich, er.p.clone().sub(ich).normalize(), er)) imVisier++;
            if (performance.now() < t1) requestAnimationFrame(f); else ok({ schuesse: window.schuesse - n0, imVisier, bilder });
          };
          requestAnimationFrame(f);
        });
        window.hebel = [1024, 1024, 1024, 1024, 1024, 64];
      });
      // Bis zu drei Anläufe, falls der Gegner im Fenster nie im Fadenkreuz war (etwa weil die eigene Drohne beim Versetzen gleich abstürzt); Schüsse zählen aus allen
      const ohneDruck = { schuesse: 0, imVisier: 0, bilder: 0, anlaeufe: 0 }; let schussbereit = true;
      while (ohneDruck.anlaeufe < 3 && !ohneDruck.imVisier) {
        ohneDruck.anlaeufe++;
        schussbereit = (await bis(P, () => !!duellTest.runde && !duellTest.runde.ende && !duellTest.gefecht.wrack && !duellTest.gefecht.ueberhitzt && !!duellTest.gegner?.sichtbar && !(duellTest.gegner.f & 14), null, 10000)) && schussbereit;
        await vorDenGegner(); await warten(100);
        const f = await P.evaluate(() => fenster(800)); ohneDruck.schuesse += f.schuesse; ohneDruck.imVisier += f.imVisier; ohneDruck.bilder += f.bilder;
      }
      const n0 = await P.evaluate(() => window.schuesse);
      await P.evaluate(() => { window.hebel[5] = 65; }); const mitDruck = await bis(P, n0 => window.schuesse > n0, n0, 5000);
      await P.evaluate(() => { window.hebel[5] = 64; }); await warten(150); const losgelassen = await P.evaluate(() => fenster(700));
      await P.evaluate(() => { window.hebel = [1024, 1024, 1024, 1024, 1024]; duellTest.zielen = false; });
      pruefe('RC-N1 mit Tasten, Autofeuer aus: Übungsgegner im Fadenkreuz, ohne Druck (64) kein Schuss; gedrückt (65) schießt sie, losgelassen wieder nicht',
        schussbereit && ohneDruck.imVisier > 0 && ohneDruck.schuesse === 0 && mitDruck && losgelassen.schuesse === 0, { schussbereit, ohneDruck, mitDruck, losgelassen });
      await P.keyboard.press('Escape'); await ruhig(P, 300); await klick(P, '#exit'); await ruhig(P, 300);
      const ende = await P.evaluate(() => ({ sitzung: !!duellTest.sitzung, wache: duellTest.wache }));
      pruefe('RC-N1: Fluggebiet beendet das Duell, keine Wache mehr', !ende.sitzung && !ende.wache, ende);
    }

    // ================================================================ Neu laden mitten im Duell: Drohne und Kamerawinkel von vorher
    if (will('neuladen')) {
      const c = await kontext(), P = await seite(c, 'neuladen');
      const bereit = () => P.waitForFunction(() => window.flugTest && window.duellTest && !document.querySelector('#start').disabled, null, { timeout: 120000 });
      const stand = () => P.evaluate(() => { const g = JSON.parse(localStorage.getItem('drift-1') || '{}'); return { profil: flugTest.einstellungen.profile, winkel: flugTest.einstellungen.angle, kamera: checkFlight().cameraAngle,
        auswahl: document.querySelector('#profile').value, gespeichert: [g.profile, g.angle], vorDuell: 'profilVorDuell' in g || 'profilVorDuell' in flugTest.einstellungen }; });
      // Vorher: Cinewhoop mit eigenem Kamerawinkel 27° (Vorgabe 20°)
      await P.evaluate(() => { const s = document.querySelector('#profile'); s.value = 'cinewhoop'; s.dispatchEvent(new Event('change')); });
      await klick(P, '#settings'); await ruhig(P);
      await P.evaluate(() => { const w = document.querySelector('#angle'); w.value = '27'; w.dispatchEvent(new Event('input')); });
      await klick(P, '#save'); await ruhig(P);
      await einschalten(P, 'Cleo');
      const vorher = await stand();
      const duell = async () => {
        await klick(P, '#duellKnopf'); await klick(P, '#duellGegner [data-wert=bot]');
        await bis(P, () => duellTest.sitzung?.zustand === 'verbunden' && !!duellTest.sitzung.gegner, null, 10000);
        await P.evaluate(() => { const s = document.querySelector('#duellDrohne'); s.value = 'race'; s.dispatchEvent(new Event('change')); }); await ruhig(P, 200);
        await P.evaluate(() => { if (!duellTest.sitzung.bereitIch) document.querySelector('#duellBereit').click(); });
        return bis(P, () => duellTest.sitzung?.zustand === 'laeuft', null, 20000);
      };
      const los = await duell(); await warten(500);
      const imDuell = await stand();
      await P.reload(); await bereit(); await ruhig(P, 300);
      const danach = await stand();
      await P.reload(); await bereit(); await ruhig(P, 300);
      const nochmal = await stand();
      pruefe('Neu laden: im Duell Race (40°) und gemerkte Drohne in drift-1; nach dem Neuladen wieder Cinewhoop mit 27°, Eintrag weg; ein normaler Start ändert nichts',
        vorher.profil === 'cinewhoop' && vorher.winkel === 27 && !vorher.vorDuell && los && imDuell.profil === 'race' && imDuell.winkel === 40 && imDuell.vorDuell
        && danach.profil === 'cinewhoop' && danach.winkel === 27 && danach.kamera === 27 && danach.auswahl === 'cinewhoop' && danach.gespeichert.join() === 'cinewhoop,27' && !danach.vorDuell
        && JSON.stringify(nochmal) === JSON.stringify(danach), { vorher, imDuell, danach, nochmal });
      // Der gewöhnliche Weg: Pause und Fluggebiet
      const los2 = await duell(); await warten(300);
      await P.keyboard.press('Escape'); await ruhig(P, 300); await klick(P, '#exit'); await ruhig(P, 300);
      const verlassen = await stand();
      await klick(P, '#start'); await bis(P, () => checkFlight().mode === 'fly', null, 8000); await warten(300);
      const flug = await P.evaluate(() => flugTest.drohne.cfg.profile);
      pruefe('Neu laden: Fluggebiet stellt ebenso Cinewhoop mit 27° her (Eintrag weg), der Übungsflug danach fliegt Cinewhoop', los2 && verlassen.profil === 'cinewhoop' && verlassen.winkel === 27 && !verlassen.vorDuell && flug === 'cinewhoop', { verlassen, flug });
    }
    // ================================================================ Stockender Faden im Duell ist kein Verlust der Steuerung
    if (will('stau')) {
      const c = await kontext(), P = await seite(c, 'stau', basis + '&duell=auto&gegner=bot&modus=rennen&pilot=Stau');
      const stau = ms => P.evaluate(ms => new Promise(ok => requestAnimationFrame(() => { const t = performance.now(); while (performance.now() - t < ms); ok(); })), ms);
      const lage = () => P.evaluate(() => ({ modus: checkFlight().mode, z: duellTest.sitzung?.zustand, grund: document.querySelector('#reason').textContent }));
      const cd = await bis(P, () => duellTest.sitzung?.zustand === 'countdown' && checkFlight().mode === 'fly', null, 20000);
      await stau(700); await ruhig(P, 300); const imCountdown = await lage();
      const los = await bis(P, () => duellTest.sitzung?.zustand === 'laeuft', null, 6000); await warten(300);
      await stau(350); await ruhig(P, 300); const imFlug = await lage();
      await P.evaluate(() => { window.signalAus = true; }); const pause = await bis(P, () => checkFlight().mode === 'pause', null, 3000); const weg = await lage();
      await P.evaluate(() => { window.signalAus = false; });
      pruefe('Stau: 700 ms im Countdown und 350 ms im Flug → keine Pause; 600 ms ohne Signal → Pause „Verbindung zur Steuerung verloren“',
        cd && los && imCountdown.modus === 'fly' && imFlug.modus === 'fly' && pause && /Verbindung zur Steuerung verloren/.test(weg.grund), { imCountdown, imFlug, weg });
      // Revanche ohne Steuersignal: wie „Zur Lobby“ (verbunden, nicht bereit, „Steuerung verbinden“), sonst begänne die Runde in der Pause; mit Signal dann Bereit
      await P.evaluate(() => duellTest.rennen.beenden('Probe'));
      const ergebnis = await bis(P, () => duellTest.runde?.ende && checkFlight().mode === 'finish' && !document.querySelector('#duellRevanche').hidden, null, 5000);
      await P.evaluate(() => { window.signalAus = true; }); await warten(600);
      await klick(P, '#duellRevanche'); await ruhig(P, 400);
      const ohne = await P.evaluate(() => ({ z: duellTest.sitzung?.zustand, bereit: duellTest.sitzung?.bereitIch, lobby: document.querySelector('#duellLobby').open, modus: checkFlight().mode,
        aus: document.querySelector('#duellBereit').disabled, text: document.querySelector('#duellBereit').textContent }));
      await P.evaluate(() => { window.signalAus = false; });
      const frei = await bis(P, () => !document.querySelector('#duellBereit').disabled, null, 3000);
      await klick(P, '#duellBereit');
      const neu = await bis(P, () => ['countdown', 'laeuft'].includes(duellTest.sitzung?.zustand), null, 10000);
      pruefe('Revanche ohne Signal: nur in die Lobby (verbunden, nicht bereit, Knopf „Steuerung verbinden“); Signal wieder da → Bereit → neue Runde',
        ergebnis && ohne.z === 'verbunden' && !ohne.bereit && ohne.lobby && ohne.modus === 'menu' && ohne.aus && /Steuerung verbinden/.test(ohne.text) && frei && neu, { ergebnis, ohne, frei, neu });
    }
    // ================================================================ Übungsgegner in der echten Welt (Gegenprüfung 25.12., B12)
    // test/duell_regeln.cjs prüft Zielen und Jagen in leerer Welt und in der Röhre, die pruefen() gerade noch zulässt; hier dieselben Stärken gegen die
    // Kollisionswelt der Karten (flugTest.karte().terrain). src/duell/bot.js und sitzung.js kommen als eigenes Bündel in die Seite: Sitzung und Übungsgegner mit
    // simulierter Uhr (60 Bilder je Sekunde, so schnell die Seite rechnet), Lotse, Linien und Drohne aus der Seite. Je Linie Schwer und Profi mit fpvS, 60 s: der
    // Pilot schwebt 20 s nah (5 m neben der Linie an seinem Start), 20 s daneben (20 m) und 20 s auf der Linie 60 m hinter dem Übungsgegner (er kehrt um).
    // Gemessen je Bild: Abstand zum nächsten Hindernis (pruefzugang.abstand, Aufprall bei 0,155 m) und zur Linie. Fehler: Absturz oder Wrack, Abstand unter 0,3 m
    if (will('welt')) {
      const buendel = require('esbuild').buildSync({ stdin: { contents: "export { botTransport } from './duell/bot.js'; export { Sitzung } from './duell/sitzung.js'; export { gefechtStarts } from './duell/gefecht.js'; export { Vector3, Quaternion } from 'three';",
        resolveDir: path.join(wurzel, 'src'), sourcefile: 'gegner_welt.js' }, bundle: true, format: 'iife', globalName: 'gegnerWelt', platform: 'browser', write: false, logLevel: 'error' }).outputFiles[0].text;
      const c = await kontext(), zeilen = [], tWelt = Date.now(); let P = null;
      for (const [karte, platz, linien] of [['teufelsberg', 2, ['turmdurchflug', 'radomrunde']], ['duisburg', 5, ['kaminslalom']], ['cinque', 0, ['cinque_runde']]]) {
        const url = `http://127.0.0.1:${s.address().port}/index.html?test&map=${karte}`;
        if (!P) P = await seite(c, 'welt', url); else { await P.goto(url); await bis(P, () => window.flugTest && window.duellTest && !document.querySelector('#start').disabled, null, 120000); }
        const da = await bis(P, ([platz, id]) => checkFlight().place === platz && checkFlight().grafik?.neu && !!flugTest.linie.duellStrecke(id), [platz, linien[0]], 120000);
        if (!da) { zeilen.push({ wo: karte, fehlt: true }); continue; }
        await P.addScriptTag({ content: buendel });
        for (const id of linien) for (const stufe of ['schwer', 'profi']) zeilen.push(await P.evaluate(async ({ id, platz, stufe }) => {
          const { botTransport, Sitzung, gefechtStarts, Vector3, Quaternion } = window.gegnerWelt, Lin = flugTest.linie, Z = Lin.pruefzugang, welt = flugTest.karte().terrain;
          const st = Lin.duellStrecke(id), innen = Z.strecken().find(x => x.id === id), n = innen.kurve.n, engIn = x => innen.eng.some(([a, b]) => x >= a && x <= b);
          const uhr = { t: 100000 }, jetzt = () => uhr.t, zufall = Math.random; let saat = 7;
          // Zustellung über Microtasks wie in bot.js (queueMicrotask): je Bild leerlaufen lassen; alle 60 Bilder kurz an die Seite zurückgeben
          const kanal = new MessageChannel(), frei = () => new Promise(r => { kanal.port1.onmessage = () => r(); kanal.port2.postMessage(0); });
          const ruhe = async f => { for (let i = 0; i < 24; i++) await null; if (f % 60 === 0) await frei(); };
          Math.random = () => (saat = (Math.imul(saat, 1664525) + 1013904223) >>> 0) / 4294967296;
          try {
            const bot = botTransport({ welt: () => welt, Drohne: flugTest.Drohne, einstellungen: flugTest.einstellungen, modi: flugTest.modi, linie: Lin, jetzt, takt: false, saat: 23, stufe });
            const s = new Sitzung({ transport: bot, id: '0123456789abcdef', name: 'Probe', bau: 'welt', jetzt, taktMs: 0 });
            const ich = { p: new Vector3(0, 3000, 0), q: new Quaternion(), v: new Vector3(), motors: [.5, .5, .5, .5] };
            let f = 0, je = null;
            const takt = async () => { uhr.t += 1000 / 60; s.takt(); bot.ticken(); je?.(); s.zustandSenden(ich, 0); await ruhe(++f); };
            const bis = async (fn, ms) => { const t0 = uhr.t; while (!fn() && uhr.t - t0 < ms) await takt(); return fn(); };
            s.bei('laden', () => queueMicrotask(() => s.geladen()));
            s.start(); await ruhe(0); await bis(() => s.zustand === 'verbunden' && s.uhr.proben > 0, 5000);
            s.setzeLobby({ karte: platz, linie: id, modus: 'gefecht', drohne: 'fpvS' }); await takt();
            const nr = s.runde; s.bereit(true); const los = await bis(() => s.zustand === 'laeuft' && s.runde !== nr, 10000);
            const lo = bot.stand.lotse, d = bot.stand.drohne, [a] = gefechtStarts(st), h = a[3] * Math.PI / 180, A = new Vector3(a[0], a[1], a[2]), N = new Vector3(Math.cos(h), 0, Math.sin(h));
            const spur = new Lin.Lauf(innen, { v: new Float64Array(n), t: new Float64Array(n), zeit: 1 }, true); spur.fortschritt(d.p, 0);
            const z = { wo: `${id}/${stufe}`, los, abstuerze: [], wracks: 0, frei: Infinity, freiWo: '', abw: 0, eng: 0 }, t0 = uhr.t; let war = false, warA = '', hinten = null;
            je = () => {
              const t = (uhr.t - t0) / 1000;
              if (t < 20) ich.p.copy(A).addScaledVector(N, 5); else if (t < 40) ich.p.copy(A).addScaledVector(N, -20);
              else { if (hinten === null) hinten = Math.max(5, Math.min(st.laenge - 5, lo.vorwaerts ? spur.s - 60 : spur.s + 60)); ich.p.fromArray(st.punktBei(hinten).p); }
              spur.fortschritt(d.p, 0); z.abw = Math.max(z.abw, spur.abw); if (engIn(spur.s)) z.eng = Math.max(z.eng, spur.abw);
              const w = !!bot.stand.gefecht?.wrack; if (w && !war) z.wracks++; war = w;
              if (lo.absturz && lo.absturz !== warA) z.abstuerze.push(`${lo.absturz} bei ${t.toFixed(1)} s, s ${spur.s.toFixed(0)}`); warA = lo.absturz;
              if (!w && !lo.absturz) { const m = Z.abstand(welt, d.p.x, d.p.y, d.p.z, 3); if (m < z.frei) { z.frei = m; z.freiWo = `${t.toFixed(1)} s, s ${spur.s.toFixed(0)}`; } }
            };
            await bis(() => false, 60000); je = null;
            Object.assign(z, { schuesse: bot.stand.schuesse, umkehrungen: lo.umkehrungen, wendungen: lo.wendungen, frei: +z.frei.toFixed(2), abw: +z.abw.toFixed(2), eng: +z.eng.toFixed(2) });
            s.stop(); bot.stop(); await ruhe(1); return z;
          } finally { Math.random = zufall; }
        }, { id, platz, stufe }));
      }
      const kaputt = zeilen.filter(z => z.fehlt || !z.los || z.abstuerze.length || z.wracks || z.frei < .3), knapp = [...zeilen].filter(z => !z.fehlt).sort((x, y) => x.frei - y.frei)[0];
      pruefe('Übungsgegner Schwer und Profi in der echten Welt (Turm-Durchflug, Radom-Runde, Kaminslalom, Cinque-Runde, je 60 s): kein Absturz, Abstand zu Hindernissen ≥ 0,3 m',
        zeilen.length === 8 && !kaputt.length && zeilen.every(z => z.schuesse > 0 && z.umkehrungen > 0),
        { sekunden: Math.round((Date.now() - tWelt) / 1000), kaputt: kaputt.map(z => z.wo), knappster: knapp && `${knapp.frei} m (${knapp.wo}, ${knapp.freiWo})`,
          zeilen: zeilen.map(z => z.fehlt ? `${z.wo}: Karte nicht geladen` : `${z.wo}: frei ≥ ${z.frei} m, Linie ≤ ${z.abw} m (eng ${z.eng}), ${z.schuesse} Schüsse, ${z.umkehrungen} Umkehr, ${z.wendungen} Wenden${z.abstuerze.length ? ', ' + z.abstuerze.join(' · ') : ''}${z.wracks ? ', ' + z.wracks + ' Wrack' : ''}`) });
    }
    pruefe('Keine Seiten- oder Konsolenfehler', !fehler.length, fehler.slice(0, 8));
  } catch (e) { pruefe('Ablauf', false, e.stack); }
  finally { await b?.close().catch(() => {}); s.close(); }
  console.log(schlecht ? `${schlecht} FEHLER` : 'ALLES OK', `(${Math.round((Date.now() - t0) / 1000)} s)`);
  process.exitCode = schlecht ? 1 : 0;
})();
