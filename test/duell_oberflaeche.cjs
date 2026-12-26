// Duell, Oberfläche (src/duell/oberflaeche.js, web/index.html, web/ui.css; Bauvertrag docs/2026-12-24-duell-design.md, B4).
// Teil 1 ohne Browser: Das Modul lädt ohne Seite, jede Funktion tut dort nichts, Ereignisse lassen sich an- und abmelden. Dazu die Stärke des Übungsgegners
// (25.12. abends) mit einer kleinen Ersatzseite: nur mit Übungsgegner sichtbar, Tippen speichert E1.botStufe und meldet 'staerke'. Mit derselben Ersatzseite
// der echte Zusammenbau (src/duell/index.js) in fünf kurzen Runden gegen den Übungsgegner: oben in der Anzeige und in den Meldungen heißt er kurz
// „Übungsgegner“, an der Marke und im Ergebnis mit der Stärke der Runde („Übungsgegner · Leicht“); eine neue Wahl nach dem Laden gilt erst ab der nächsten Runde.
// Teil 2 im Browser (gebaute Seite, iPhone quer 852 × 393 mit Rand 59 px): Ohne Duell ist nichts Neues zu sehen; Setup-Zeile speichert in drift-1;
// Knopf im Gebietsmenü; Lobby mit Texten, Ereignissen, Knöpfen ≥ 40 px, Tasten gehören der Lobby, Blättern bei langem Fehlertext; auf 812 × 375 ohne Blättern,
// auch mit Übungsgegner (Stufe Mittel, die längste Zeile) im Rennen und im Gefecht, die Zeile jeder Stufe einzeilig; der Name oben im Gefecht ist in allen vier
// Stufen ungekürzt; die Marke bleibt auch mit langem Namen und Schild am Rand ganz im Bild;
// Nachbesserung 25.12.: Gebietswahl meldet 'karte' (nur sichtbare Gebiete), Texte beim Laden, Abzugszeile im Gefecht (DJI-Abzug: „hintere Taste“ der RC-N1), „Übungsgegner fliegt …“,
// „Bereit“ ohne Steuersignal gesperrt, Lobby in allen vier Lagen (Rennen/Gefecht × iPhone/Übungsgegner) ohne Blättern auf 852 × 393;
// Anzeige im Rennen und im Gefecht (mit Nachzeit „noch 0:27“), Marke mit Zusatz „Pause“/„Schutz“, Randpfeil in 16 Richtungen, Countdown höchstens 3
// und Meldung verdecken weder Fadenkreuz noch #flightButtons, #hud .status, #lage oder #instruments; Ergebnis im Pausenbild ohne Übungsteile, ohne Verbindung
// ohne Revanche; Duell wieder aus = Menü wie vorher.
// Das Modul ist erst nach dem Zusammenbau im Bündel: Der Test baut es selbst (esbuild, IIFE „DuellUI“) und setzt es in die Seite.
// Bilder: test/bilder/duell_*.png. Aufruf (Mac mini): ~/drift/sperre.sh node test/duell_oberflaeche.cjs [Ordner der gebauten Seite, sonst site] [--ohne-browser]
const fs = require('fs'), path = require('path'), esbuild = require('esbuild');
const wurzel = path.join(__dirname, '..'), argv = process.argv.slice(2), ohneBrowser = argv.includes('--ohne-browser'), ordner = argv.find(a => !a.startsWith('--')) ?? 'site';
const ablage = path.join(wurzel, 'test/bilder');
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const FEHLER_NETZ = 'iOS erlaubt DRIFT Neu das lokale Netz nicht. Einstellungen › Datenschutz & Sicherheit › Lokales Netzwerk › DRIFT Neu einschalten.';
// Solange src/duell/zustand.js (B1) fehlt, gelten die Konstanten aus dem Vertrag
const ersatz = { name: 'zustand-ersatz', setup(b) {
  b.onResolve({ filter: /\/zustand\.js$/ }, a => (fs.existsSync(path.join(a.resolveDir, 'zustand.js')) ? undefined : { path: 'zustand', namespace: 'ersatz' }));
  b.onLoad({ filter: /.*/, namespace: 'ersatz' }, () => ({ contents: 'export const GEFECHT = { schild: 100, siegAb: 5, rundeMs: 180000 }; export const lauf = { an: false };', loader: 'js' }));
} };
const bauen = async (format, mehr = {}) => (await esbuild.build({ entryPoints: [path.join(wurzel, 'src/duell/oberflaeche.js')], bundle: true, format, write: false, logLevel: 'error', plugins: [ersatz], ...mehr })).outputFiles[0].text;

(async () => {
  // ---------- Teil 1: ohne Browser ----------
  {
    const m = { exports: {} }; new Function('module', 'exports', 'require', await bauen('cjs', { platform: 'neutral' }))(m, m.exports, require); const U = m.exports;
    const namen = ['anbinden', 'lobbyZeigen', 'lobbyAktualisieren', 'hudRennen', 'hudGefecht', 'marke', 'countdown', 'meldung', 'ergebnisZeigen', 'ergebnisVerbergen', 'bei', 'trefferMarke', 'getroffen'];
    pruefe('Ohne Seite: alle Funktionen aus dem Vertrag', namen.every(n => typeof U[n] === 'function'), namen.filter(n => typeof U[n] !== 'function'));
    let fehler = null;
    try {
      U.anbinden({ einstellungen: {}, speichern: () => {}, profile: [{ id: 'fpvS', name: 'DJI FPV · Sport' }] }); U.lobbyZeigen(true); U.lobbyAktualisieren(null, {}); U.lobbyAktualisieren({ zustand: 'verbunden' }, { strecken: [] });
      U.lobbyAktualisieren({ zustand: 'laden', geladenIch: true, lobby: { karte: 2 } }, { strecken: [], steuerung: { da: false, tasten: false }, botDrohne: 'DJI FPV · Sport', gegner: 'bot' });
      U.hudRennen({ naechster: 3, ringe: 23, zeitIch: 1000 }); U.hudRennen({ naechster: 3, ringe: 23, zeitIch: 1000, nachzeitBis: 5000 }); U.hudRennen(null); U.hudGefecht({ punkteIch: 1 }, 'Anna'); U.hudGefecht(null);
      U.marke({ x: 1, y: 2, imBild: true, abstand: 3 }, 'Anna'); U.marke({ x: 1, y: 2, imBild: false, abstand: 3 }, 'Anna', 'Pause'); U.marke(null); U.countdown(5600); U.countdown(2000); U.countdown(0); U.countdown(null); U.meldung('Treffer!'); U.meldung(''); U.trefferMarke(); U.trefferMarke(true); U.getroffen(40); U.getroffen();
      U.ergebnisZeigen({ sieger: 'ich', zeitIch: 1, zeitEr: 2 }, { modus: 'rennen' }); U.ergebnisZeigen({ sieger: 'ich', zeitIch: 1, zeitEr: 2 }, { modus: 'rennen', verbunden: false }); U.ergebnisVerbergen(); U.lobbyZeigen(false);
    } catch (e) { fehler = e.stack; }
    pruefe('Ohne Seite: jede Funktion tut nichts, statt zu werfen', !fehler, fehler ?? '');
    const gesehen = []; const ab = U.bei('modus', w => gesehen.push(w)); ab(); const ab2 = U.bei('karte', w => gesehen.push(w)); ab2();
    pruefe('Ereignisse: bei() gibt eine Abmeldung zurück (auch für „karte“)', typeof ab === 'function' && typeof ab2 === 'function' && !gesehen.length);
  }
  await staerkePruefen();
  const namen = await namenPruefen();
  if (ohneBrowser) return fertig();

  // ---------- Teil 2: im Browser ----------
  const { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
  const s = await server(path.join(wurzel, ordner)), basis = `http://127.0.0.1:${s.address().port}/`, seitenfehler = [];
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  try {
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true }), p = await c.newPage();
    p.on('pageerror', e => seitenfehler.push(e.message)); p.on('console', m => m.type() === 'error' && !/404|500/.test(m.text()) && seitenfehler.push(m.text()));
    await p.addInitScript(() => { if (!sessionStorage.vorbereitet) { localStorage.clear(); sessionStorage.vorbereitet = 1; } window.hebel = [1024, 1024, 1024, 1024, 1024]; setInterval(() => window.driftSignal?.(window.hebel, 50), 20); });
    await p.goto(basis + 'index.html?map=parcours&test');
    await p.waitForFunction(() => window.flugTest && !document.querySelector('#start').disabled, null, { timeout: 60000 });
    // iPhone mit Dynamic Island quer: Rand 59 px wie test/linie.cjs (env(safe-area-inset-left) gibt es im Browser nicht)
    await p.addStyleTag({ content: '.mobile{--edge:59px!important}' });
    const warten = ms => p.waitForTimeout(ms), ruhig = (ms = 120) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))).then(() => warten(ms));
    const klick = w => p.evaluate(w => document.querySelector(w).click(), w);
    const bild = async name => { fs.mkdirSync(ablage, { recursive: true }); await p.screenshot({ path: path.join(ablage, 'duell_' + name + '.png') }); };
    const ereignisse = () => p.evaluate(() => window.ereignisse.splice(0));
    // Hilfen in der Seite: sichtbares Rechteck eines Elements samt Kindern, Überdeckung, Knopfhöhen
    await p.addScriptTag({ content: `
      window.pr = {
        // Marke und Pfeil sind 0 × 0 groß und tragen nur Kinder mit position:absolute: sichtbar ist, was selbst oder mit einem Kind Fläche hat
        flaechen(e) { return [e, ...e.querySelectorAll('*')].map(k => k.getBoundingClientRect()).filter(q => q.width > 0 && q.height > 0); },
        sichtbar(e) { e = typeof e === 'string' ? document.querySelector(e) : e; if (!e || e.closest('[hidden]')) return false;
          for (let x = e; x; x = x.parentElement) { const st = getComputedStyle(x); if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false; } return pr.flaechen(e).length > 0; },
        rechteck(sel) {
          const e = typeof sel === 'string' ? document.querySelector(sel) : sel; if (!pr.sichtbar(e)) return null;
          const box = pr.flaechen(e).reduce((b, q) => b ? [Math.min(b[0], q.left), Math.min(b[1], q.top), Math.max(b[2], q.right), Math.max(b[3], q.bottom)] : [q.left, q.top, q.right, q.bottom], null);
          return box && box.map(v => Math.round(v * 10) / 10);
        },
        ueber: (a, c) => !!(a && c && a[0] < c[2] && c[0] < a[2] && a[1] < c[3] && c[1] < a[3]),
        // Fadenkreuz mit 8 px Luft: es soll frei bleiben, nicht nur knapp unberührt
        geschuetzt() { const r = s => pr.rechteck(s), k = r('#cross'); return { kreuz: k && [k[0] - 8, k[1] - 8, k[2] + 8, k[3] + 8], knoepfe: r('#flightButtons'), status: r('#hud .status'), lage: r('#lage'), instrumente: r('#instruments') }; },
        pruefen(sel, auch = {}) {
          const g = { ...pr.geschuetzt(), ...auch }, a = pr.rechteck(sel), zu = Object.entries(g).filter(([, r]) => pr.ueber(a, r)).map(([n]) => n);
          return { a, zu, fehlt: Object.entries(g).filter(([, r]) => !r).map(([n]) => n), drin: !!a && a[0] >= 0 && a[1] >= 0 && a[2] <= innerWidth && a[3] <= innerHeight };
        },
        hoehen: sel => [...document.querySelectorAll(sel)].filter(e => pr.sichtbar(e)).map(e => [e.id || e.textContent.trim().slice(0, 18), Math.round(e.getBoundingClientRect().height)]),
      };` });
    const NEU = ['#duellKnopf', '#duellSetup', '#duellLobby', '#duellHud', '#duellMarke', '#duellPfeil', '#duellCountdown', '#duellMeldung', '#duellSchild', '#duellHitze', '#duellErgebnis'];
    const neuSichtbar = () => p.evaluate(n => n.filter(s => pr.sichtbar(s)), NEU);
    const fehltIds = await p.evaluate(() => ['duell', 'pilot', 'autofeuer', 'duellHinweis', 'duellKnopf', 'duellLobby', 'duellStatus', 'duellGegner', 'duellGeraete', 'duellModus', 'duellStrecke', 'duellDrohne', 'duellBereitschaft',
      'duellBereit', 'duellSchliessen', 'duellHud', 'duellSchild', 'duellHitze', 'duellMarke', 'duellPfeil', 'duellCountdown', 'duellMeldung', 'duellErgebnis', 'duellRevanche', 'duellZurueck',
      'duellKarte', 'duellTipp', 'duellBotDrohne', 'duellStaerke', 'duellStaerkeText'].filter(i => !document.getElementById(i)));
    pruefe('Markup: alle IDs aus dem Vertrag da', !fehltIds.length, fehltIds);
    const vorher = await neuSichtbar();
    pruefe('Ohne Modul: nichts Neues zu sehen, nichts ist offen', !vorher.length, vorher);

    // Modul selbst bauen und in die Seite setzen, Ereignisse mitschreiben; speichern wie Se() in src/game.js
    await p.addScriptTag({ content: await bauen('iife', { globalName: 'DuellUI', platform: 'browser', target: ['es2022', 'safari17'] }) });
    await p.evaluate(() => {
      window.ereignisse = [];
      for (const a of ['oeffnen', 'schliessen', 'gegner', 'geraet', 'modus', 'karte', 'strecke', 'drohne', 'staerke', 'bereit', 'revanche', 'zurueck']) DuellUI.bei(a, w => ereignisse.push([a, w ?? null]));
      const E = flugTest.einstellungen, profile = [...document.querySelectorAll('#profile optgroup')].flatMap(g => [...g.children].map(o => ({ id: o.value, name: o.textContent, gruppe: g.label })));
      DuellUI.anbinden({ einstellungen: E, speichern: () => localStorage.setItem('drift-1', JSON.stringify(E)), profile });
    });
    const aus = await neuSichtbar();
    pruefe('Duell aus: im Menü kein Knopf, nichts Neues zu sehen', !aus.length, aus);

    // ---- Setup-Zeile
    await klick('#settings'); await ruhig();
    const s0 = await p.evaluate(() => ({ zeile: pr.sichtbar('#duellSetup'), an: document.querySelector('#duell').checked, mehr: pr.sichtbar('#duellMehr') }));
    await p.evaluate(() => { const e = document.querySelector('#duell'); e.checked = true; e.dispatchEvent(new Event('change')); });
    await p.evaluate(() => { const e = document.querySelector('#pilot'); e.value = '  Anna  Lena '; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); });
    await p.evaluate(() => { const e = document.querySelector('#autofeuer'); e.checked = true; e.dispatchEvent(new Event('change')); });
    const s1 = await p.evaluate(() => ({ mehr: pr.sichtbar('#duellMehr'), hinweis: document.querySelector('#duellHinweis').textContent, knopf: pr.sichtbar('#duellKnopf') || !document.querySelector('#duellKnopf').hidden,
      E: [flugTest.einstellungen.duell, flugTest.einstellungen.pilot, flugTest.einstellungen.autofeuer], gespeichert: JSON.parse(localStorage.getItem('drift-1') ?? '{}'), feld: document.querySelector('#pilot').value,
      schrift: getComputedStyle(document.querySelector('#pilot')).fontSize, hoehe: Math.round(document.querySelector('#pilot').getBoundingClientRect().height) }));
    pruefe('Setup: Zeile „Duell“ sichtbar, aus, Rest eingeklappt', s0.zeile && !s0.an && !s0.mehr, s0);
    pruefe('Setup: einschalten zeigt Pilotenname, Autofeuer und Hinweis, alles sofort in E1 und drift-1', s1.mehr && s1.knopf && s1.E.join() === 'true,Anna Lena,true' && s1.gespeichert.duell === true && s1.gespeichert.pilot === 'Anna Lena' &&
      s1.gespeichert.autofeuer === true && s1.feld === 'Anna Lena' && s1.hinweis === 'Beide iPhones mit WLAN an, nebeneinander oder im selben Netz. Die Verbindung läuft direkt, ohne Internet.', s1);
    pruefe('Setup: Namensfeld 16 px (sonst vergrößert iOS beim Tippen die Seite), mindestens 30 px hoch', s1.schrift === '16px' && s1.hoehe >= 30, { schrift: s1.schrift, hoehe: s1.hoehe });
    await p.evaluate(() => document.querySelector('#duellSetup').scrollIntoView({ block: 'center' })); await ruhig(); await bild('setup_zeile');
    await klick('#save'); await ruhig(200);

    // ---- Knopf im Gebietsmenü
    const k = await p.evaluate(() => { const r = pr.rechteck('#duellKnopf'), m = document.querySelector('#menu').getBoundingClientRect(); return { r, menue: [m.left, m.top, m.right, m.bottom].map(Math.round), text: document.querySelector('#duellKnopf').textContent.trim(), neben: pr.rechteck('#profile') }; });
    pruefe('Menü: Knopf „Duell“ neben dem Flugmodus, innerhalb des Menüs, mindestens 36 px wie die Nachbarn', !!k.r && k.text === 'Duell' && k.r[2] <= k.menue[2] + 1 && k.r[3] - k.r[1] >= 35.5, k);
    await bild('menue');

    // ---- Lobby
    const sitzung = (z = {}) => ({ zustand: 'verbunden', geraete: [{ id: 'B7E41A90', name: 'Anna' }, { id: 'C2D0F311', name: 'iPhone von Ben' }], gegner: { id: 'B7E41A90', name: 'Anna', bau: 'x' }, uhr: { rtt: 18.4, versatz: 3 },
      lobby: { karte: 4, linie: 'tormitten', modus: 'rennen', drohne: 'fpvS', n: 3 }, bereitIch: true, bereitEr: false, ...z });
    const STRECKEN = [{ id: 'tormitten', name: 'Tormitten' }, { id: 'hallenrunde', name: 'Hallenrunde' }];
    const lobby = (s, o = {}) => p.evaluate(([s, o]) => DuellUI.lobbyAktualisieren(s, { strecken: o.strecken, karteName: 'Parcours', ...o }), [s, { strecken: STRECKEN, ...o }]);
    const lobbyStand = () => p.evaluate(() => ({ offen: document.querySelector('#duellLobby').open, status: document.querySelector('#duellStatus').textContent, art: document.querySelector('#duellStatus').className,
      bereitschaft: document.querySelector('#duellBereitschaft').textContent, knopf: document.querySelector('#duellBereit').textContent, knopfAus: document.querySelector('#duellBereit').disabled,
      gegner: [...document.querySelectorAll('#duellGegner [aria-pressed=true]')].map(b => b.dataset.wert), modus: [...document.querySelectorAll('#duellModus [aria-pressed=true]')].map(b => b.dataset.wert),
      geraete: [...document.querySelectorAll('#duellGeraete button')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : '')), geraeteZu: !pr.sichtbar('#duellGeraete'),
      strecke: document.querySelector('#duellStrecke').value, drohne: document.querySelector('#duellDrohne').value,
      karte: document.querySelector('#duellKarte').selectedOptions[0]?.textContent ?? '', karteWert: document.querySelector('#duellKarte').value,
      gebiete: [...document.querySelector('#duellKarte').options].map(o => o.value + '=' + o.textContent).join('|'),
      tipp: pr.sichtbar('#duellTipp') ? document.querySelector('#duellTipp').textContent : '', tippArt: document.querySelector('#duellTipp').className,
      bot: pr.sichtbar('#duellBotDrohne') ? document.querySelector('#duellBotDrohne').textContent : '',
      gesperrt: [...document.querySelectorAll('#duellLobby :is(#duellGegner, #duellModus) button, #duellLobby select')].filter(e => e.disabled).length }));
    // Passt die Lobby ohne Blättern? Bereit sichtbar, alles innerhalb des Dialogs, kein Inhalt unter dem Rand
    const lobbyMasse = () => p.evaluate(() => { const d = document.querySelector('#duellLobby'), r = d.getBoundingClientRect(), k = document.querySelector('#duellBereit').getBoundingClientRect();
      return { hoehen: pr.hoehen('#duellLobby button, #duellLobby select'), dialog: [r.left, r.top, r.right, r.bottom].map(Math.round), scroll: [d.scrollHeight, d.clientHeight], bereitSichtbar: k.top >= r.top && k.bottom <= r.bottom,
        ohneBlaettern: d.scrollHeight <= d.clientHeight + 1, innen: r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth }; });
    await klick('#duellKnopf'); await ruhig();
    await lobby(sitzung()); await ruhig();
    const l1 = await lobbyStand(), e1 = await ereignisse();
    pruefe('Lobby: Knopf öffnet sie und meldet „oeffnen“ mit dem Gegner', l1.offen && JSON.stringify(e1) === '[["oeffnen","iphone"]]', e1);
    pruefe('Lobby: Texte für „verbunden“', l1.status === 'Verbunden mit Anna · 18 ms' && l1.art === 'verbunden' && l1.bereitschaft === 'Du: bereit · Anna: wartet' && l1.knopf === 'Nicht bereit' && !l1.knopfAus &&
      l1.gegner.join() === 'iphone' && l1.modus.join() === 'rennen' && l1.geraete.join('|') === 'Anna*|iPhone von Ben' && l1.strecke === 'tormitten' && l1.drohne === 'fpvS' && l1.karte === 'Parcours' && !l1.tipp && !l1.bot, l1);
    // Gebietswahl (N3): die sichtbaren Knöpfe aus #spots in ihrer Reihenfolge, Wert = data-id, gewählt ist lobby.karte
    const spots = await p.evaluate(() => [...document.querySelectorAll('#spots button[data-id]:not([hidden])')].map(k => k.dataset.id + '=' + k.textContent.trim()).join('|'));
    pruefe('Lobby: Gebietswahl mit den Gebieten des Menüs, gewählt ist das Gebiet der Lobby', l1.gebiete === spots && l1.gebiete.split('|').length === 7 && l1.karteWert === '4' && l1.karte === 'Parcours', { gebiete: l1.gebiete, spots, wert: l1.karteWert });
    const masse = await lobbyMasse();
    const klein = masse.hoehen.filter(([, h]) => h < 40), feld = await p.evaluate(() => ['#duellKarte', '#duellStrecke', '#duellDrohne'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width), Math.round(r.height)]; }));
    pruefe('Lobby: alle Knöpfe und Auswahlfelder mindestens 40 px hoch, Gebiet so breit und hoch wie Strecke und Drohne', !klein.length && masse.hoehen.length >= 10 && feld.every(f => f.join() === feld[1].join()) && feld[0][2] === 40, { klein, alle: masse.hoehen.length, feld });
    pruefe('Lobby: passt quer aufs iPhone (852 × 393), „Bereit“ ohne Blättern sichtbar', masse.dialog[1] >= 0 && masse.dialog[3] <= 393 && masse.bereitSichtbar && masse.ohneBlaettern, masse);
    await bild('lobby');

    // Ereignisse aus der Bedienung; dieselbe Wahl noch einmal meldet nichts. Das Gebiet kommt als Zahl (L8 im Spiel nimmt die data-id)
    await klick('#duellModus [data-wert=gefecht]'); await klick('#duellModus [data-wert=gefecht]');
    const karteWaehlen = w => p.evaluate(w => { const e = document.querySelector('#duellKarte'); e.value = w; e.dispatchEvent(new Event('change')); }, w);
    await karteWaehlen('2'); await karteWaehlen('2');
    await p.evaluate(() => { const e = document.querySelector('#duellStrecke'); e.value = 'hallenrunde'; e.dispatchEvent(new Event('change')); });
    await p.evaluate(() => { const e = document.querySelector('#duellDrohne'); e.value = 'acro'; e.dispatchEvent(new Event('change')); });
    await klick('#duellBereit'); await klick('#duellGeraete button:nth-child(2)'); await klick('#duellGeraete button:nth-child(1)');
    const e2 = await ereignisse();
    pruefe('Lobby: Modus, Gebiet (als Zahl), Strecke, Drohne, Bereit und Gerät melden je einmal', JSON.stringify(e2) === '[["modus","gefecht"],["karte",2],["strecke","hallenrunde"],["drohne","acro"],["bereit",false],["geraet","C2D0F311"]]', e2);
    // Ein verborgenes Gebiet steht nicht zur Wahl; steht die Lobby trotzdem darauf, kommt es mit dem Namen aus dem Zusammenbau dazu
    await p.evaluate(() => { document.querySelector('#spots [data-id="1"]').hidden = true; });
    await lobby(sitzung({ lobby: { karte: 2, linie: null, modus: 'rennen', drohne: 'fpvS', n: 5 } }), { karteName: 'Teufelsberg' }); const gb1 = await lobbyStand();
    await lobby(sitzung({ lobby: { karte: 1, linie: null, modus: 'rennen', drohne: 'fpvS', n: 6 } }), { karteName: 'Wald (fremd)' }); const gb2 = await lobbyStand();
    await p.evaluate(() => { document.querySelector('#spots [data-id="1"]').hidden = false; });
    await lobby(sitzung({ lobby: { karte: 2, linie: null, modus: 'rennen', drohne: 'fpvS', n: 7 } }), { karteName: 'Teufelsberg' }); const gb3 = await lobbyStand(), e2b = await ereignisse();
    pruefe('Lobby: Gebiet folgt der Sitzung, verborgene Gebiete fehlen, fremdes Gebiet mit Namen, kein Ereignis dabei', gb1.karteWert === '2' && gb1.karte === 'Teufelsberg' && !gb1.gebiete.includes('1=') && gb1.gebiete.split('|').length === 6 &&
      gb2.karteWert === '1' && gb2.karte === 'Wald (fremd)' && gb3.gebiete === spots && gb3.karteWert === '2' && !e2b.length, { gb1: gb1.gebiete, gb2: [gb2.karteWert, gb2.karte], gb3: gb3.gebiete, e2b });
    await lobby(sitzung({ bereitIch: false, bereitEr: true, lobby: { linie: 'hallenrunde', modus: 'gefecht', drohne: 'acro', n: 4 } })); await ruhig(50);
    const l2 = await lobbyStand();
    pruefe('Lobby: Stand der Sitzung gilt (Gefecht, Hallenrunde, Acro, Anna bereit)', l2.modus.join() === 'gefecht' && l2.strecke === 'hallenrunde' && l2.drohne === 'acro' && l2.bereitschaft === 'Du: nicht bereit · Anna: bereit' && l2.knopf === 'Bereit', l2);
    // Tasten gehören der Lobby: Enter startet keinen Flug, 2 wechselt nicht in den Wald; Escape schließt sie
    await p.focus('#duellBereit'); await p.keyboard.press('Enter'); await p.keyboard.press('Digit2'); await ruhig(300);
    const t1 = await p.evaluate(() => ({ modus: checkFlight().mode, ort: checkFlight().place, offen: document.querySelector('#duellLobby').open }));
    await p.keyboard.press('Escape'); await ruhig(150);
    const t2 = await p.evaluate(() => ({ modus: checkFlight().mode, offen: document.querySelector('#duellLobby').open })), e3 = await ereignisse();
    pruefe('Lobby: Tasten gehören ihr (Enter, 2), Escape schließt und meldet „schliessen“', t1.modus === 'menu' && t1.ort === 4 && t1.offen && !t2.offen && t2.modus === 'menu' && JSON.stringify(e3) === '[["bereit",true],["schliessen",null]]', { t1, t2, e3 });
    // Übungsgegner: Wahl bleibt beim nächsten Öffnen, keine Geräteliste
    await klick('#duellKnopf'); await klick('#duellGegner [data-wert=bot]'); await lobby({ zustand: 'suchen', geraete: [], gegner: null, lobby: { modus: 'rennen', linie: 'tormitten', drohne: 'fpvS' } }); await ruhig(50);
    const l3 = await lobbyStand();
    await p.evaluate(() => DuellUI.lobbyZeigen(false)); await ruhig(100); await klick('#duellKnopf'); await ruhig(50);
    const e4 = await ereignisse();
    pruefe('Lobby: Übungsgegner ohne Geräteliste, Wahl bleibt; lobbyZeigen(false) meldet kein „schliessen“', l3.gegner.join() === 'bot' && l3.geraeteZu && l3.status === 'Übungsgegner kommt …' && l3.knopfAus && l3.bereitschaft === 'Warte auf Gegner …' &&
      JSON.stringify(e4) === '[["oeffnen","iphone"],["gegner","bot"],["oeffnen","bot"]]', { l3, e4 });
    await lobby(sitzung({ zustand: 'verbunden', gegner: { id: 'b0', name: 'Übungsgegner' }, geraete: [{ id: 'b0', name: 'Übungsgegner' }], bereitIch: false }), { gegner: 'bot' }); await ruhig(50); await bild('lobby_bot');
    await klick('#duellGegner [data-wert=iphone]'); await ereignisse();

    // ---- Laden (N1): Die Lobby bleibt offen und sagt, worauf sie wartet; kein „nicht bereit / wartet“, Knopf und Wahl gesperrt
    const TB = { karte: 2, linie: 'radomrunde', modus: 'rennen', drohne: 'fpvS', n: 8 }, TB_STRECKEN = [{ id: 'radomrunde', name: 'Radom-Runde' }];
    await lobby(sitzung({ zustand: 'laden', bereitIch: false, bereitEr: false, geladenIch: false, geladenEr: false, lobby: TB }), { karteName: 'Teufelsberg', strecken: TB_STRECKEN, steuerung: { da: true, tasten: true } }); await ruhig(50);
    const la1 = await lobbyStand(); await bild('lobby_laden');
    await lobby(sitzung({ zustand: 'laden', bereitIch: false, bereitEr: false, geladenIch: true, geladenEr: false, lobby: TB }), { karteName: 'Teufelsberg', strecken: TB_STRECKEN, steuerung: { da: true, tasten: true } });
    const la2 = await lobbyStand(); await klick('#duellBereit'); const e4b = await ereignisse();
    pruefe('Laden: „Gebiet wird geladen …“, dann „Warte auf Anna …“; Knopf gesperrt mit „Lädt …“ bzw. „Wartet …“, „Beide bereit“ statt „nicht bereit / wartet“, Wahl gesperrt',
      la1.offen && la1.status === 'Gebiet wird geladen …' && la1.art === 'laden' && la1.knopf === 'Lädt …' && la1.knopfAus && la2.status === 'Warte auf Anna …' && la2.art === 'laden' && la2.knopf === 'Wartet …' && la2.knopfAus &&
      [la1, la2].every(l => l.bereitschaft === 'Beide bereit' && l.gesperrt === 7 && l.karte === 'Teufelsberg') && !e4b.length, { la1, la2, e4b });

    // ---- Vor „Bereit“: Abzug im Gefecht (S1; seit dem DJI-Abzug 25.12. auch die hinteren Tasten der RC-N1, rc), Drohne des Übungsgegners (S2), Sperre ohne Steuersignal (S9)
    const MIT_R1 = { da: true, tasten: true, rc: false }, MIT_RC = { da: true, tasten: true, rc: true }, OHNE_TASTEN = { da: true, tasten: false, rc: false }, OHNE = { da: false, tasten: false, rc: false };
    const gef = (z = {}) => sitzung({ bereitIch: false, lobby: { karte: 4, linie: 'tormitten', modus: 'gefecht', drohne: 'fpvS', n: 9 }, ...z });
    await p.evaluate(() => { flugTest.einstellungen.autofeuer = true; }); await lobby(gef(), { steuerung: MIT_R1 }); const h1 = await lobbyStand();
    await lobby(gef(), { steuerung: MIT_RC }); const h6 = await lobbyStand();
    await p.evaluate(() => { flugTest.einstellungen.autofeuer = false; }); await lobby(gef(), { steuerung: MIT_R1 }); const h2 = await lobbyStand();
    await lobby(gef(), { steuerung: MIT_RC }); await ruhig(60); const h7 = await lobbyStand(); await bild('lobby_gefecht_rc');
    await lobby(gef(), { steuerung: OHNE_TASTEN }); const h3 = await lobbyStand();
    await lobby(sitzung({ bereitIch: false }), { steuerung: MIT_R1 }); const h4 = await lobbyStand();
    await lobby(sitzung({ bereitIch: false }), { steuerung: MIT_RC }); const h9 = await lobbyStand();
    await lobby(gef(), {}); const h5 = await lobbyStand();
    // Ohne rc (Aufruf wie vor dem DJI-Abzug) bleibt es bei R1
    await lobby(gef(), { steuerung: { da: true, tasten: true } }); const h8 = await lobbyStand();
    pruefe('Gefecht: Abzugszeile „Abzug: R1 · Autofeuer an“, „Abzug: R1“, RC-N1 mit Tasten „Abzug: hintere Taste · Autofeuer an“, „Abzug: hintere Taste“, ohne Tasten „automatisch …“; im Rennen und ohne Angabe zur Steuerung keine Zeile',
      h1.tipp === 'Abzug: R1 · Autofeuer an' && h2.tipp === 'Abzug: R1' && h6.tipp === 'Abzug: hintere Taste · Autofeuer an' && h7.tipp === 'Abzug: hintere Taste' && h8.tipp === 'Abzug: R1' &&
      h3.tipp === 'Abzug: automatisch, wenn der Gegner im Fadenkreuz ist' && !h4.tipp && !h9.tipp && !h5.tipp && [h1, h2, h3, h5, h6, h7].every(h => !h.knopfAus && h.knopf === 'Bereit' && !h.tippArt),
      { h1: h1.tipp, h2: h2.tipp, h3: h3.tipp, h4: h4.tipp, h5: h5.tipp, h6: h6.tipp, h7: h7.tipp, h8: h8.tipp, h9: h9.tipp });
    await lobby(gef(), { steuerung: OHNE }); const sp1 = await lobbyStand(); await klick('#duellBereit'); const e4c = await ereignisse(); await bild('lobby_ohne_steuerung');
    await lobby(gef({ bereitIch: true }), { steuerung: OHNE }); const sp2 = await lobbyStand();
    await lobby(gef(), { steuerung: OHNE_TASTEN }); const sp3 = await lobbyStand();
    pruefe('Ohne Steuersignal: „Bereit“ gesperrt mit „Steuerung verbinden“ (tippen meldet nichts); schon bereit: zurücknehmen geht, Hinweis gelb; mit Signal wieder frei', sp1.knopfAus && sp1.knopf === 'Steuerung verbinden' && !sp1.tipp && !e4c.length &&
      !sp2.knopfAus && sp2.knopf === 'Nicht bereit' && sp2.tipp === 'Steuerung verbinden' && sp2.tippArt === 'warnung' && !sp3.knopfAus && sp3.knopf === 'Bereit', { sp1, sp2, sp3, e4c });
    const BOT = { gegner: { id: 'b0', name: 'Übungsgegner' }, geraete: [{ id: 'b0', name: 'Übungsgegner' }], bereitIch: false };
    await lobby(sitzung({ ...BOT }), { gegner: 'bot', botDrohne: 'DJI FPV · Sport', steuerung: MIT_R1 }); const b1 = await lobbyStand();
    await lobby(sitzung({ ...BOT }), { gegner: 'bot', botDrohne: null, steuerung: MIT_R1 }); const b2 = await lobbyStand();
    await lobby(sitzung(), { gegner: 'iphone', botDrohne: 'DJI FPV · Sport', steuerung: MIT_R1 }); const b3 = await lobbyStand();
    pruefe('Übungsgegner: „Übungsgegner fliegt DJI FPV · Sport“ an der Stelle der Geräteliste; ohne Angabe und gegen ein iPhone nichts', b1.bot === 'Übungsgegner fliegt DJI FPV · Sport' && b1.geraeteZu && b1.gegner.join() === 'bot' &&
      !b2.bot && !b3.bot && !b3.geraeteZu, { b1: [b1.bot, b1.gegner], b2: b2.bot, b3: b3.bot });
    // Alle vier Lagen mit den Zeilen darin: ohne Blättern auf 852 × 393, „Bereit“ sichtbar
    const lagen = {};
    for (const [name, s, o] of [
      ['lobby_rennen', sitzung({ bereitIch: false, bereitEr: true }), { gegner: 'iphone', steuerung: MIT_R1 }],
      ['lobby_gefecht', gef({ bereitEr: true }), { gegner: 'iphone', steuerung: OHNE_TASTEN }],
      ['lobby_bot_rennen', sitzung({ ...BOT, lobby: { karte: 4, linie: 'tormitten', modus: 'rennen', drohne: 'miniN', n: 10 } }), { gegner: 'bot', botDrohne: 'Mini 3 · Normal', steuerung: MIT_R1 }],
      ['lobby_bot_gefecht', gef({ ...BOT }), { gegner: 'bot', botDrohne: 'DJI FPV · Sport', steuerung: MIT_R1 }]]) {
      await lobby(s, o); await ruhig(60); lagen[name] = { ...(await lobbyMasse()), tipp: (await lobbyStand()).tipp }; await bild(name);
    }
    const eng = Object.entries(lagen).filter(([, m]) => !m.ohneBlaettern || !m.bereitSichtbar || !m.innen);
    pruefe('Lobby in allen vier Lagen (Rennen/Gefecht × iPhone/Übungsgegner) ohne Blättern auf 852 × 393, „Bereit“ sichtbar', !eng.length && !!lagen.lobby_gefecht.tipp && !!lagen.lobby_bot_gefecht.tipp,
      Object.fromEntries(Object.entries(lagen).map(([n, m]) => [n, { scroll: m.scroll, dialog: m.dialog, tipp: m.tipp }])));
    await lobby(sitzung(), { gegner: 'iphone' }); await ereignisse();
    // Lange Fehlermeldung (lokales Netz verboten) und kleineres iPhone: blättern geht, „Bereit“ bleibt erreichbar
    await lobby({ zustand: 'suchen', geraete: [], gegner: null, lobby: { modus: 'rennen', linie: 'tormitten', drohne: 'fpvS' } }, { fehler: 'lokales Netz nicht erlaubt' }); await ruhig(80);
    const f1 = await p.evaluate(() => ({ text: document.querySelector('#duellStatus').textContent, art: document.querySelector('#duellStatus').className, leer: document.querySelector('#duellGeraete').textContent }));
    pruefe('Lobby: „lokales Netz nicht erlaubt“ → Hinweis auf die iOS-Einstellung', f1.text === FEHLER_NETZ && f1.art === 'fehler' && /Noch kein iPhone gefunden/.test(f1.leer), f1);
    await bild('lobby_fehler');
    const blaettern = async () => p.evaluate(() => { const d = document.querySelector('#duellLobby'); d.scrollTop = d.scrollHeight; const r = d.getBoundingClientRect(), k = document.querySelector('#duellBereit').getBoundingClientRect();
      const st = { scroll: [d.scrollHeight, d.clientHeight, Math.round(d.scrollTop)], dialog: [r.top, r.bottom].map(Math.round), knopf: [k.top, k.bottom].map(Math.round), innen: k.top >= r.top - 1 && k.bottom <= r.bottom + 1 && r.bottom <= innerHeight && r.top >= 0 }; d.scrollTop = 0; return st; });
    const b852 = await blaettern();
    await p.setViewportSize({ width: 812, height: 375 }); await ruhig(200); await lobby(sitzung()); await ruhig(80); const b812 = await blaettern(); await bild('lobby_812');
    // iPhone 12 mini quer im Gefecht mit Abzugszeile: passt ebenfalls ohne Blättern
    await lobby(sitzung({ bereitIch: false, lobby: { karte: 4, linie: 'tormitten', modus: 'gefecht', drohne: 'fpvS', n: 11 } }), { steuerung: { da: true, tasten: false } }); await ruhig(80); const b812g = await blaettern(); await bild('lobby_812_gefecht');
    // Mit Übungsgegner auf 812 × 375 (Rand 59), Stufe Mittel mit der längsten Zeile darunter, im Rennen und im Gefecht mit Abzugszeile: ohne Blättern, die Zeile
    // der Stufe bleibt einzeilig (dafür die Regeln für höchstens 380 px Höhe in web/ui.css)
    const stufeVorher = await p.evaluate(() => { const v = flugTest.einstellungen.botStufe; flugTest.einstellungen.botStufe = 'mittel'; return v ?? null; }), bot812 = {}, stufen812 = [];
    for (const [name, s, o] of [
      ['rennen', sitzung({ ...BOT, lobby: { karte: 4, linie: 'tormitten', modus: 'rennen', drohne: 'fpvS', n: 12 } }), { gegner: 'bot', botDrohne: 'DJI FPV · Sport', steuerung: MIT_R1 }],
      ['gefecht', sitzung({ ...BOT, lobby: { karte: 4, linie: 'tormitten', modus: 'gefecht', drohne: 'fpvS', n: 13 } }), { gegner: 'bot', botDrohne: 'DJI FPV · Sport', steuerung: OHNE_TASTEN }]]) {
      await lobby(s, o); await ruhig(80);
      bot812[name] = { ...(await lobbyMasse()), ...(await p.evaluate(() => {
        const e = document.querySelector('#duellStaerkeText'), r = document.createRange(); r.selectNodeContents(e);
        return { stufe: pr.sichtbar(e) ? e.textContent : '', zeilen: new Set([...r.getClientRects()].map(q => Math.round(q.top))).size, tipp: pr.sichtbar('#duellTipp') ? document.querySelector('#duellTipp').textContent : '' };
      })) };
      await bild('lobby_812_bot_' + name);
      // Die Zeile jeder Stufe (Gegenprüfung 26.12.: neue Texte für Schwer und Profi), danach wieder Mittel
      for (const n of ['leicht', 'mittel', 'schwer', 'profi']) {
        await p.evaluate(n => { flugTest.einstellungen.botStufe = n; }, n); await lobby(s, o); await ruhig(30);
        stufen812.push({ wo: name, ...(await p.evaluate(() => {
          const e = document.querySelector('#duellStaerkeText'), r = document.createRange(); r.selectNodeContents(e);
          return { text: pr.sichtbar(e) ? e.textContent : '', zeilen: new Set([...r.getClientRects()].map(q => Math.round(q.top))).size, breite: +r.getBoundingClientRect().width.toFixed(1), spalte: +e.getBoundingClientRect().width.toFixed(1) };
        })) });
      }
      await p.evaluate(() => { flugTest.einstellungen.botStufe = 'mittel'; }); await lobby(s, o);
    }
    await p.evaluate(v => { if (v === null) delete flugTest.einstellungen.botStufe; else flugTest.einstellungen.botStufe = v; }, stufeVorher);
    const STUFEN_TEXT = ['Langsamer, zögert und schießt selten', 'Wie bisher: fliegt die Linie, schießt nur geradeaus', 'Dreht sich zu dir, jagt dich, Ausweichen hilft', 'Zielt schnell, trifft oft, Ausweichen hilft wenig'];
    pruefe('Lobby 812 × 375: die Zeile jeder Stufe einzeilig, im Rennen und im Gefecht', stufen812.length === 8 && stufen812.every((z, i) => z.zeilen === 1 && z.text === STUFEN_TEXT[i % 4] && z.breite <= z.spalte),
      stufen812.map(z => `${z.wo} ${z.text.split(',')[0]}: ${z.zeilen} Zeile(n), ${z.breite}/${z.spalte} px`).join(' · '));
    pruefe('Lobby mit Übungsgegner (Mittel) auf 812 × 375 im Rennen und im Gefecht mit Abzugszeile: ohne Blättern, „Bereit“ sichtbar, Zeile der Stufe einzeilig',
      Object.values(bot812).every(m => m.ohneBlaettern && m.bereitSichtbar && m.innen && m.zeilen === 1 && m.stufe === 'Wie bisher: fliegt die Linie, schießt nur geradeaus') && !bot812.rennen.tipp &&
      bot812.gefecht.tipp === 'Abzug: automatisch, wenn der Gegner im Fadenkreuz ist', Object.fromEntries(Object.entries(bot812).map(([n, m]) => [n, { scroll: m.scroll, dialog: m.dialog, zeilen: m.zeilen, tipp: m.tipp }])));
    await lobby(sitzung({ bereitIch: false, lobby: { karte: 4, linie: 'tormitten', modus: 'gefecht', drohne: 'fpvS', n: 14 } }), { gegner: 'iphone', steuerung: { da: true, tasten: false } }); await ruhig(80);
    // iPhone SE quer (667 × 375): eine Spalte, die Lobby muss blättern
    await p.setViewportSize({ width: 667, height: 375 }); await ruhig(200); const b667 = await blaettern();
    await p.evaluate(() => { const d = document.querySelector('#duellLobby'); d.scrollTop = d.scrollHeight; }); await ruhig(60); await bild('lobby_667_geblaettert'); await p.evaluate(() => { document.querySelector('#duellLobby').scrollTop = 0; });
    await p.setViewportSize({ width: 852, height: 393 }); await ruhig(200);
    pruefe('Lobby: mit langem Fehlertext, auf 812 × 375 (ohne Blättern, auch im Gefecht) und 667 × 375 (blättert) bleibt „Bereit“ erreichbar', b852.innen && b812.innen && b667.innen && b667.scroll[0] > b667.scroll[1] && b667.scroll[2] > 0 &&
      b812.scroll[0] <= b812.scroll[1] + 1 && b812g.scroll[0] <= b812g.scroll[1] + 1 && b812g.innen &&
      (b852.scroll[0] <= b852.scroll[1] || b852.scroll[2] > 0), { b852, b812, b812g, b667 });
    await p.evaluate(() => DuellUI.lobbyZeigen(false)); await ruhig(100); await ereignisse();

    // ---- Anzeige im Flug: echter Flug mit Testsignal; das Parcours-Rennen (#race) und die Ideallinie ruhen wie im Duell
    for (let n = 0; ; n++) {
      const [m, t] = await p.evaluate(() => [checkFlight().mode, flugTest.drohne.elapsed]); if (m === 'fly' && t > .1) break; if (n > 60) throw Error('Der Flug startet nicht: ' + m);
      if (m === 'menu' || m === 'pause') await klick(m === 'pause' ? '#resume' : '#start'); await warten(250);
    }
    const imFlug = async () => { for (let n = 0; n < 20; n++) { if (await p.evaluate(() => checkFlight().mode) === 'fly') return; await klick('#resume'); await warten(200); } };
    // Längste Statuszeile links (7″ Long Range · Acro): schmaler wird der Platz oben nicht
    await p.evaluate(() => { document.querySelector('#race').hidden = true; document.querySelector('#linieHud').hidden = true; document.querySelector('#currentMode').textContent = '7″ Long Range · Acro'; });
    const RENNEN = { naechster: 7, ringe: 23, zeitIch: 31400, zeitEr: null, platz: 1, abstandS: -2.1, imZiel: false, vorbei: false };
    const rennen = r => p.evaluate(r => DuellUI.hudRennen(r, 'Anna'), r).then(() => warten(60));
    await rennen(RENNEN); await p.evaluate(() => DuellUI.marke({ x: innerWidth * .63, y: innerHeight * .38, imBild: true, abstand: 42.4 }, 'Anna')); await imFlug(); await ruhig();
    const r1 = await p.evaluate(() => ({ text: document.querySelector('#duellHud').textContent, art: document.querySelector('#duellHud .dAbstand').className, hud: pr.pruefen('#duellHud'), marke: document.querySelector('#duellMarke b').textContent,
      schild: pr.sichtbar('#duellSchild'), kamera: pr.sichtbar('#cameraTilt'), frei: pr.geschuetzt() }));
    pruefe('Rennen: „Ring 7/23 · 0:31,40 · 1. · −2,1 s“, vorn grün, Marke „Anna · 42 m“', r1.text === 'Ring 7/23 · 0:31,40 · 1. · −2,1 s' && r1.art === 'dAbstand vor' && r1.marke === 'Anna · 42 m' && !r1.schild, r1);
    pruefe('Rennen: Anzeige verdeckt nichts (Fadenkreuz, Knöpfe, Status, Horizont, Flugdaten), Kameraneigung ruht wie bei #linieHud', !r1.hud.zu.length && !r1.hud.fehlt.length && r1.hud.drin && !r1.kamera, { anzeige: r1.hud.a, frei: r1.frei });
    await bild('hud_rennen');
    await rennen({ ...RENNEN, naechster: 12, platz: 2, abstandS: 1.234, zeitIch: 61005 });
    const r2 = await p.evaluate(() => [document.querySelector('#duellHud').textContent, document.querySelector('#duellHud .dAbstand').className]);
    await rennen({ ...RENNEN, naechster: 23, imZiel: true, zeitIch: 58210, platz: 1, abstandS: 0 });
    const r3 = await p.evaluate(() => document.querySelector('#duellHud').textContent);
    pruefe('Rennen: hinten „+1,2 s“ rot, im Ziel „Ziel“ mit Endzeit', r2[0] === 'Ring 12/23 · 1:01,00 · 2. · +1,2 s' && r2[1] === 'dAbstand hinter' && r3 === 'Ziel · 0:58,21 · 1. · ±0,0 s', { r2, r3 });
    // Marke genau auf dem Fadenkreuz: die Beschriftung darf es nicht verdecken (die Raute ist hohl)
    await p.evaluate(() => DuellUI.marke({ x: innerWidth / 2, y: innerHeight / 2, imBild: true, abstand: 18 }, 'Anna')); await ruhig(50);
    const mk = await p.evaluate(() => ({ text: pr.pruefen(document.querySelector('#duellMarke b')), kreuz: pr.geschuetzt().kreuz }));
    pruefe('Marke auf dem Gegner im Fadenkreuz: Name und Abstand stehen darüber, das Fadenkreuz bleibt frei', !mk.text.zu.includes('kreuz') && !!mk.text.a, mk);
    // Zusatz an der Marke (S8): „Pause“ gelb, „Schutz“ türkis hinter Name und Abstand, auch am Randpfeil; leer = kein Schild
    const zusatz = (z, imBild = true) => p.evaluate(([z, imBild]) => {
      DuellUI.marke({ x: imBild ? innerWidth / 2 : -500, y: innerHeight / 2, imBild, abstand: 18 }, 'Anna', z);
      const e = document.querySelector(imBild ? '#duellMarke' : '#duellPfeil'), em = e.querySelector('b em');
      // Lesbar heißt: das Schild steht ganz im Etikett, ist mindestens 12 px hoch, so breit wie sein Text und deckend
      const r = em.getBoundingClientRect(), b = e.querySelector('b').getBoundingClientRect(), st = getComputedStyle(em);
      return { text: e.querySelector('b span').textContent, zusatz: pr.sichtbar(em) ? em.textContent : '', art: em.className, farbe: st.backgroundColor, deckkraft: st.opacity,
        masse: [Math.round(r.width), Math.round(r.height)], textBreite: em.scrollWidth <= Math.ceil(r.width) + 1, imEtikett: r.top >= b.top && r.bottom <= b.bottom && r.left >= b.left && r.right <= b.right, lage: pr.pruefen(e.querySelector('b')) };
    }, [z, imBild]);
    const z1 = await zusatz('Pause'), z2 = await zusatz('Schutz'), z3 = await zusatz(''), z4 = await zusatz('Pause', false), z5 = await zusatz(undefined);
    const lesbar = z => z.deckkraft === '1' && z.masse[1] >= 12 && z.masse[0] >= 30 && z.textBreite && z.imEtikett;
    pruefe('Marke: Zusatz „Pause“ gelb, „Schutz“ türkis hinter Name und Abstand, auch am Randpfeil, lesbar (deckend, ≥ 12 px hoch, im Etikett); ohne Zusatz kein Schild; Fadenkreuz frei', z1.text === 'Anna · 18 m' &&
      z1.zusatz === 'Pause' && z1.art === 'pause' && z1.farbe === 'rgb(255, 210, 74)' && z2.zusatz === 'Schutz' && z2.art === 'schutz' && z2.farbe === 'rgb(99, 239, 239)' && [z1, z2, z4].every(lesbar) &&
      !z3.zusatz && z3.text === 'Anna · 18 m' && z4.zusatz === 'Pause' && z4.lage.drin && !z5.zusatz && ![z1, z2, z4].some(z => z.lage.zu.length), { z1, z2, z3: [z3.text, z3.zusatz], z4: [z4.zusatz, z4.masse, z4.lage], z5: z5.zusatz });
    // Marke am Rand (Gegenprüfung 26.12.): Die lange Beschriftung „Übungsgegner · Schwer · 123 m“ mit Schild „Schutz“ bleibt ganz im Bild, links bei x = 82 und rechts bei
    // W − 80 (vorher mittig, bis zu 53 px über den Rand), und rückt erst wieder in die Mitte, wenn sie dort Platz hat; die kurze „Anna · 18 m“ bleibt bei x = 100 mittig
    const amRand = (x, name, z, abstand) => p.evaluate(([x, name, z, abstand]) => {
      const X = x < 0 ? innerWidth + x : x; DuellUI.marke({ x: X, y: innerHeight * .5, imBild: true, abstand }, name, z);
      const b = document.querySelector('#duellMarke b').getBoundingClientRect();
      return { x: X, art: document.querySelector('#duellMarke').className, links: +b.left.toFixed(1), rechts: +(innerWidth - b.right).toFixed(1), breite: +b.width.toFixed(1) };
    }, [x, name, z, abstand]);
    const rand = [await amRand(82, 'Übungsgegner · Schwer', 'Schutz', 123), await amRand(-80, 'Übungsgegner · Schwer', 'Schutz', 123), await amRand(200, 'Übungsgegner · Schwer', 'Schutz', 123),
      await amRand(100, 'Anna', '', 18), await amRand(-100, 'Anna', '', 18)];
    pruefe('Marke am Rand: lange Beschriftung mit Schild ganz im Bild (links x = 82, rechts W − 80), kurze bleibt mittig', rand.every(r => r.links >= 0 && r.rechts >= 0)
      && rand[0].art === 'links' && rand[1].art === 'rechts' && rand[2].art === '' && rand[3].art === '' && rand[4].art === '' && rand[0].breite > 200, rand);
    // Nachzeit (S7): ab dem ersten Zieleinlauf „noch 0:27“ oben rechts, für den, der noch fliegt, und für den, der schon im Ziel ist; die letzten 10 s rot
    const nachzeit = (r, plus) => p.evaluate(([r, plus]) => DuellUI.hudRennen({ ...r, nachzeitBis: performance.now() + plus }, 'Anna'), [r, plus]).then(() => warten(60));
    await nachzeit({ ...RENNEN, naechster: 12, platz: 2, abstandS: 3.4, zeitIch: 41200 }, 26400);
    const n1 = await p.evaluate(() => ({ text: document.querySelector('#duellHud').textContent, art: document.querySelector('#duellHud .dNach').className, hud: pr.pruefen('#duellHud'),
      nach: pr.rechteck('#duellHud .dNach'), ring: pr.rechteck('#duellHud .dRing'), farbe: getComputedStyle(document.querySelector('#duellHud .dNach')).color }));
    await p.evaluate(() => DuellUI.marke({ x: innerWidth * .6, y: innerHeight * .4, imBild: true, abstand: 37 }, 'Anna', 'Pause')); await imFlug(); await ruhig(); await bild('hud_nachzeit');
    await nachzeit({ ...RENNEN, naechster: 23, imZiel: true, zeitIch: 58210, platz: 1, abstandS: -3.4 }, 8200);
    const n2 = await p.evaluate(() => ({ text: document.querySelector('#duellHud').textContent, art: document.querySelector('#duellHud .dNach').className, hud: pr.pruefen('#duellHud') }));
    await rennen(RENNEN); const n3 = await p.evaluate(() => ({ text: document.querySelector('#duellHud').textContent, nach: pr.rechteck('#duellHud .dNach') }));
    pruefe('Rennen: Nachzeit „noch 0:27“ oben rechts (auch im Ziel, die letzten 10 s rot), vor dem ersten Zieleinlauf keine; verdeckt nichts', n1.text === 'Ring 12/23 · noch 0:27 · 0:41,20 · 2. · +3,4 s' && n1.art === 'dNach' &&
      n1.farbe === 'rgb(255, 210, 74)' && n2.text === 'Ziel · noch 0:09 · 0:58,21 · 1. · −3,4 s' && n2.art === 'dNach knapp' && n3.text === 'Ring 7/23 · 0:31,40 · 1. · −2,1 s' && !n3.nach &&
      !n1.hud.zu.length && n1.hud.drin && !n2.hud.zu.length && !!n1.nach && n1.nach[2] > n1.ring[2], { n1, n2: [n2.text, n2.art, n2.hud.zu], n3 });

    // ---- Gefecht: Stand, Restzeit, Schild und Hitze unten rechts, Meldung unter dem Fadenkreuz
    const GEF = { punkteIch: 2, punkteEr: 1, restMs: 133000, schildIch: 64, schildEr: 38, hitze: .55, ueberhitzt: false, wrack: false, schutz: false };
    await p.evaluate(g => { DuellUI.hudGefecht(g, 'Anna'); DuellUI.marke({ x: innerWidth * .36, y: innerHeight * .42, imBild: true, abstand: 64 }, 'Anna', 'Schutz'); DuellUI.meldung('Treffer!', 20000, 'gut'); }, GEF); await imFlug(); await ruhig();
    const g1 = await p.evaluate(() => ({ text: document.querySelector('#duellHud').textContent, schild: document.querySelector('#duellSchild').textContent, hitze: document.querySelector('#duellHitze').textContent,
      fuellung: document.querySelector('#duellSchild u').style.transform, gegnerSchild: pr.sichtbar('#duellMarke .sb') && document.querySelector('#duellMarke .sb span').style.transform,
      hud: pr.pruefen('#duellHud'), sb: pr.pruefen('#duellSchild'), hb: pr.pruefen('#duellHitze'), meldung: pr.pruefen('#duellMeldung'), mt: document.querySelector('#duellMeldung').textContent }));
    pruefe('Gefecht: „Du 2 : 1 Anna · 2:13“ (angezeigt in Großbuchstaben), Schild 64, Hitze 55 %, Schild des Gegners an der Marke', g1.text === 'Du 2 : 1 Anna · 2:13' && g1.schild === 'Schild64' && g1.hitze === 'Hitze55 %' &&
      /^scaleX\(0\.640*\)$/.test(g1.fuellung) && /^scaleX\(0\.380*\)$/.test(g1.gegnerSchild) && g1.mt === 'Treffer!', g1);
    const frei = ['hud', 'sb', 'hb', 'meldung'].map(n => [n, g1[n]]).filter(([, x]) => x.zu.length || !x.drin || x.fehlt.length);
    pruefe('Gefecht: Anzeige, Schild, Hitze und Meldung verdecken nichts', !frei.length, frei.length ? frei : { hud: g1.hud.a, sb: g1.sb.a, hb: g1.hb.a, meldung: g1.meldung.a });
    // Name des Übungsgegners oben, so wie der Zusammenbau ihn in den vier Stufen weitergibt (Teil 1, echte Runden): ungekürzt in .dEr (höchstens 9em, hier 9 px Mono).
    // Gegenprobe: Der lange Name „Übungsgegner · Profi“ würde dort abgeschnitten, er steht darum nur an der Marke und im Ergebnis. hudGefecht zeichnet höchstens alle 50 ms
    const erOben = [];
    for (const [stufe, name] of Object.entries(namen?.kurz ?? {})) {
      await warten(60);
      erOben.push(await p.evaluate(([g, name, stufe]) => { DuellUI.hudGefecht(g, name); const e = document.querySelector('#duellHud .dEr');
        return { stufe, name, text: e.textContent, breite: [e.scrollWidth, e.clientWidth], ganz: e.scrollWidth <= e.clientWidth, schrift: getComputedStyle(e).fontSize }; }, [GEF, name, stufe]));
    }
    await warten(60); const lang = await p.evaluate(g => { DuellUI.hudGefecht(g, 'Übungsgegner · Profi'); const e = document.querySelector('#duellHud .dEr'); return [e.scrollWidth, e.clientWidth]; }, GEF);
    await warten(60); await p.evaluate(g => DuellUI.hudGefecht(g, 'Anna'), GEF);
    pruefe('Gefecht: Name des Übungsgegners oben in allen vier Stufen ungekürzt (852 × 393), so wie der Zusammenbau ihn weitergibt; der lange Name würde abgeschnitten',
      erOben.length === 4 && erOben.every(e => e.ganz && e.name === 'Übungsgegner' && e.text === e.name && e.schrift === '9px') && lang[0] > lang[1], { erOben, lang });
    {
      // Fadenkreuz in der Bildmitte (auch in den Außenansichten, dort fehlt #cross), Treffermarke blitzt auf und verblasst, roter Rand bei eigenem Treffer
      const z = await p.evaluate(() => {
        const r = s => { const b = document.querySelector(s)?.getBoundingClientRect(); return b ? [b.left, b.top, b.right, b.bottom].map(x => +x.toFixed(1)) : null; };
        const deckung = s => +getComputedStyle(document.querySelector(s)).opacity;
        const vorher = { treffer: deckung('#duellTreffer'), rand: deckung('#duellGetroffen') };
        DuellUI.trefferMarke(); DuellUI.getroffen(20);
        const lauf = s => document.querySelector(s).getAnimations().map(a => { a.pause(); a.currentTime = 30; return +getComputedStyle(document.querySelector(s)).opacity; })[0] ?? null;
        const an = { treffer: lauf('#duellTreffer'), rand: lauf('#duellGetroffen') };
        for (const s of ['#duellTreffer', '#duellGetroffen']) document.querySelector(s).getAnimations().forEach(a => a.finish());
        const danach = { treffer: deckung('#duellTreffer'), rand: deckung('#duellGetroffen') };
        DuellUI.trefferMarke(true); const rot = document.querySelector('#duellTreffer').className; document.querySelector('#duellTreffer').getAnimations().forEach(a => a.finish());
        return { ziel: pr.sichtbar('#duellZiel'), zr: r('#duellZiel'), mr: r('#duellMeldung'), mitte: [innerWidth / 2, innerHeight / 2], vorher, an, danach, rot };
      });
      const mittig = z.zr && Math.abs((z.zr[0] + z.zr[2]) / 2 - z.mitte[0]) < 1 && Math.abs((z.zr[1] + z.zr[3]) / 2 - z.mitte[1]) < 1;
      pruefe('Gefecht: Fadenkreuz in der Bildmitte, über der Meldung; Treffermarke und roter Rand blitzen auf und sind danach wieder unsichtbar, Abschuss rot',
        z.ziel && mittig && z.zr[3] <= z.mr[1] && z.vorher.treffer === 0 && z.vorher.rand === 0 && z.an.treffer > .9 && z.an.rand > .7 && z.danach.treffer === 0 && z.danach.rand === 0 && z.rot === 'abschuss', z);
      // Dauerbeschuss (12 Hz): ein Treffer in der Haltezeit (0,35 s) verlängert den Rand nur, höchstens kräftiger, statt ihn neu aufblitzen zu lassen;
      // erst ein Treffer im Verblassen startet ihn neu. Zeitunabhängig: die Laufzeit wird von Hand gestellt (der Mac mini ist im Gesamtlauf voll ausgelastet)
      const h = await p.evaluate(() => {
        const e = document.querySelector('#duellGetroffen'), d = () => +(+getComputedStyle(e).opacity).toFixed(3), laeufe = () => e.getAnimations();
        laeufe().forEach(a => a.cancel());
        DuellUI.getroffen(80); const a1 = laeufe()[0]; a1.currentTime = 200; const k1 = d();
        DuellUI.getroffen(40); const gleich = laeufe().length === 1 && laeufe()[0] === a1, t2 = Number(a1.currentTime), k2 = d();
        a1.currentTime = 100; DuellUI.getroffen(70); const k3 = d(), t3 = Number(a1.currentTime);
        a1.currentTime = 500; const blass = d(); DuellUI.getroffen(70); const a4 = laeufe(), neu = a4.length === 1 && a4[0] !== a1; a4[0]?.pause(); if (a4[0]) a4[0].currentTime = 0; const k4 = d();
        a4.forEach(a => a.finish()); return { k1, gleich, t2, k2, k3, t3, blass, neu, k4, aus: d() };
      });
      pruefe('Gefecht: roter Rand flackert bei Dauerbeschuss nicht (Treffer in der Haltezeit verlängern ihn, höchstens kräftiger; neu erst im Verblassen, also unter 3 Hz)',
        Math.abs(h.k1 - .56) < .02 && h.gleich && h.t2 < 20 && Math.abs(h.k2 - .78) < .02 && Math.abs(h.k3 - .78) < .02 && h.t3 < 20 && h.blass < h.k2 - .1 && h.neu && Math.abs(h.k4 - .615) < .02 && h.aus === 0, h);
      // „Bewegung reduzieren“: Treffermarke und Countdown-Zahl nur noch über die Deckkraft, ohne Zoom; sonst mit Zoom
      const zoom = () => p.evaluate(() => {
        const hat = s => document.querySelector(s).getAnimations().some(a => a.effect.getKeyframes().some(k => k.transform && k.transform !== 'none' && /scale/.test(k.transform)));
        DuellUI.trefferMarke(); DuellUI.countdown(null); DuellUI.countdown(2600); const z = { marke: hat('#duellTreffer'), zahl: hat('#duellCountdown') };
        for (const s of ['#duellTreffer', '#duellCountdown']) document.querySelector(s).getAnimations().forEach(a => a.finish()); DuellUI.countdown(null); return z;
      });
      await p.emulateMedia({ reducedMotion: 'reduce' }); const ruhigZ = await zoom(); await p.emulateMedia({ reducedMotion: 'no-preference' }); const normalZ = await zoom();
      pruefe('Gefecht: mit „Bewegung reduzieren“ springen Treffermarke und Countdown nicht auf (nur Deckkraft), sonst schon', !ruhigZ.marke && !ruhigZ.zahl && normalZ.marke && normalZ.zahl, { ruhigZ, normalZ });
    }
    await bild('hud_gefecht');
    await p.evaluate(g => DuellUI.hudGefecht({ ...g, schildIch: 18, hitze: 1, ueberhitzt: true, restMs: 21500 }, 'Anna'), GEF); await warten(80);
    await p.evaluate(g => DuellUI.hudGefecht({ ...g, schildIch: 18, hitze: 1, ueberhitzt: true, restMs: 21500 }, 'Anna'), GEF);
    const g2 = await p.evaluate(() => ({ s: document.querySelector('#duellSchild').className, h: document.querySelector('#duellHitze').className, ht: document.querySelector('#duellHitze span').textContent, r: document.querySelector('#duellHud .dRest').className }));
    pruefe('Gefecht: wenig Schild rot, Überhitzt, Restzeit unter 30 s gelb', g2.s === 'rot' && g2.h === 'heiss' && g2.ht === 'Überhitzt' && g2.r === 'dRest knapp', g2);

    // ---- Randpfeil in 16 Richtungen: nie auf Fadenkreuz, Knöpfen, Status, Horizont, Flugdaten, der Anzeige oben oder den Balken
    await p.evaluate(() => DuellUI.meldung('Abgeschossen von Anna', 20000, 'schlecht'));
    const pfeile = async () => p.evaluate(() => {
      const auch = { hud: pr.rechteck('#duellHud'), schild: pr.rechteck('#duellSchild'), hitze: pr.rechteck('#duellHitze'), meldung: pr.rechteck('#duellMeldung') }, aus = []; let gesehen = 0;
      for (let n = 0; n < 16; n++) {
        const w = n / 16 * 2 * Math.PI, x = innerWidth / 2 + Math.sin(w) * 4000, y = innerHeight / 2 - Math.cos(w) * 4000;
        DuellUI.marke({ x, y, imBild: false, abstand: 130, winkel: w }, 'Anna'); const e = pr.pruefen('#duellPfeil', auch); if (e.zu.length || !e.drin || !e.a) aus.push([n, e.a, e.zu]); else gesehen++;
      }
      return { aus, n: gesehen, marke: pr.sichtbar('#duellMarke'), meldung: auch.meldung };
    });
    const pf852 = await pfeile();
    await p.setViewportSize({ width: 812, height: 375 }); await ruhig(250); await imFlug(); const pf812 = await pfeile();
    await p.setViewportSize({ width: 852, height: 393 }); await ruhig(250); await imFlug();
    pruefe('Randpfeil: 16 Richtungen auf 852 × 393 und 812 × 375, verdeckt auch Anzeige, Balken und Meldung nicht, Raute dann weg', !pf852.aus.length && !pf812.aus.length && !pf852.marke && pf852.n === 16, { pf852, pf812 });
    await p.evaluate(() => DuellUI.marke({ x: -500, y: innerHeight * .8, imBild: false, abstand: 212 }, 'Anna')); await ruhig(); await bild('pfeil');

    // ---- Countdown über dem Fadenkreuz; „Los“ erscheint einmal und verschwindet von selbst
    await p.evaluate(() => { DuellUI.meldung(''); DuellUI.marke(null); DuellUI.hudRennen(null); }); await rennen({ ...RENNEN, naechster: 0, zeitIch: 0, abstandS: 0 });
    // Mit dem Zuschlag für die Laufzeit kann die Runde mehr als 3 s vor LOS beginnen: gezeigt wird höchstens 3 (N4)
    const c0 = await p.evaluate(() => [5600, 3200, 3000].map(ms => { DuellUI.countdown(ms); return document.querySelector('#duellCountdown').textContent; }));
    await p.evaluate(() => DuellUI.countdown(2400)); await imFlug(); await ruhig();
    const c1 = await p.evaluate(() => ({ text: document.querySelector('#duellCountdown').textContent, lage: pr.pruefen('#duellCountdown', { hud: pr.rechteck('#duellHud') }) }));
    pruefe('Countdown: höchstens „3“ (auch bei 5,6 s), groß über dem Fadenkreuz, verdeckt nichts', c0.join() === '3,3,3' && c1.text === '3' && !c1.lage.zu.length && c1.lage.drin, { c0, c1 });
    await bild('countdown');
    const c2 = await p.evaluate(() => new Promise(ok => {
      const e = document.querySelector('#duellCountdown'), s = []; DuellUI.countdown(0); s.push(pr.sichtbar(e) && e.textContent);
      setTimeout(() => { DuellUI.countdown(0); s.push(pr.sichtbar(e)); DuellUI.countdown(900); s.push(e.textContent); DuellUI.countdown(null); s.push(pr.sichtbar(e)); ok(s); }, 950);
    }));
    pruefe('Countdown: „Los“ einmal, nach 0,8 s weg (auch wenn weiter 0 kommt), neue Zahl, null blendet aus', JSON.stringify(c2) === '["Los",false,"1",false]', c2);

    // ---- Pause im Duell und Ergebnis
    await p.evaluate(() => { DuellUI.countdown(null); document.body.classList.add('duell'); }); await p.keyboard.press('Escape'); await ruhig(200);
    const pz = await p.evaluate(() => ({ modus: checkFlight().mode, hud: pr.sichtbar('#duellHud'), aus: ['#restart', '#rewind', '#retryGate', '#pauseProfile', '#adjust', '.stats'].filter(s => pr.sichtbar(s)),
      da: ['#resume', '#exit', '#paused'].filter(s => pr.sichtbar(s)) }));
    pruefe('Pause im Duell: Anzeige weg, kein Neustart, Rückspulen, Drohnenwechsel, Setup, keine Übungswerte; Weiterfliegen und Fluggebiet bleiben', pz.modus === 'pause' && !pz.hud && !pz.aus.length && pz.da.length === 3, pz);
    await bild('pause');
    await p.evaluate(() => { DuellUI.hudRennen(null); DuellUI.ergebnisZeigen({ sieger: 'ich', zeitIch: 58210, zeitEr: 60350, grund: 'Beide im Ziel' }, { modus: 'rennen', ich: 'Cleo', er: 'Anna' }); }); await ruhig();
    const er1 = await p.evaluate(() => ({ titel: document.querySelector('#duellErgebnis .dTitel').textContent, art: document.querySelector('#duellErgebnis .dArt').textContent,
      zeilen: [...document.querySelectorAll('#duellErgebnis tr')].map(z => [...z.children].map(t => t.textContent).join('|')), du: document.querySelector('#duellErgebnis tr.du .name')?.textContent,
      aus: ['#reason', '#paused', '#resume', '#restart', '#rewind', '.flugwahl', '.stats', '#adjust'].filter(s => pr.sichtbar(s)), knoepfe: pr.hoehen('#duellErgebnis button, #pause #exit'),
      block: pr.rechteck('#duellErgebnis'), weg: pr.rechteck('#exit') }));
    pruefe('Ergebnis Rennen: „Du gewinnst“, Tabelle mit Zeiten und Abstand', er1.titel === 'Du gewinnst' && er1.art === 'Parcours · Rennen · Beide im Ziel' && er1.zeilen.join(' / ') === '1.|Cleo|0:58,21| / 2.|Anna|1:00,35|+2,14 s' && er1.du === 'Cleo', er1);
    pruefe('Ergebnis: Übungsteile weg, Revanche, Zur Lobby und Fluggebiet mindestens 40 px und im Bild', !er1.aus.length && er1.knoepfe.length === 3 && er1.knoepfe.every(([, h]) => h >= 40) && !!er1.block && er1.block[1] >= 0 && er1.weg && er1.weg[3] <= 393, er1);
    await bild('ergebnis');
    await klick('#duellRevanche'); await klick('#duellZurueck'); const e5 = await ereignisse();
    pruefe('Ergebnis: Revanche und Zur Lobby melden', JSON.stringify(e5) === '[["revanche",null],["zurueck",null]]', e5);
    // Ohne Verbindung (verbunden === false): keine Revanche, „Zur Lobby“ ist der Hauptknopf, eine Zeile sagt warum; mit Verbindung und ohne Angabe wie bisher
    const ergebnisKnoepfe = () => p.evaluate(() => ({ revanche: pr.sichtbar('#duellRevanche'), zurueckGo: document.querySelector('#duellZurueck').classList.contains('go'),
      hinweis: pr.sichtbar('#duellErgebnis .dGetrennt') ? document.querySelector('#duellErgebnis .dGetrennt').textContent : '', knoepfe: pr.hoehen('#duellErgebnis button, #pause #exit'),
      block: pr.rechteck('#duellErgebnis'), weg: pr.rechteck('#exit'), zur: pr.rechteck('#duellZurueck') }));
    const RE = { sieger: 'ich', zeitIch: 58210, zeitEr: 60350, grund: 'Beide im Ziel' }, ergebnis = (r, o) => p.evaluate(([r, o]) => DuellUI.ergebnisZeigen(r, { modus: 'rennen', ich: 'Cleo', er: 'Anna', ...o }), [r, o]);
    await ergebnis(RE, { verbunden: false }); await ruhig(); const v1 = await ergebnisKnoepfe(); await bild('ergebnis_getrennt');
    await ergebnis(RE, { verbunden: true }); const v2 = await ergebnisKnoepfe();
    await ergebnis({ sieger: 'keiner', zeitIch: null, zeitEr: null, grund: 'Verbindung verloren' }, { verbunden: false }); const v3 = await ergebnisKnoepfe();
    await ergebnis(RE, {}); const v4 = await ergebnisKnoepfe();
    pruefe('Ergebnis ohne Verbindung: keine Revanche, „Zur Lobby“ Hauptknopf, Zeile „Verbindung zu Anna getrennt“ (nicht doppelt bei „Verbindung verloren“); mit Verbindung und ohne Angabe wie bisher',
      !v1.revanche && v1.zurueckGo && v1.hinweis === 'Verbindung zu Anna getrennt' && v1.knoepfe.length === 2 && v1.knoepfe.every(([, h]) => h >= 40) && !!v1.weg && v1.weg[3] <= 393 && !!v1.block && v1.block[1] >= 0 &&
      v2.revanche && !v2.zurueckGo && !v2.hinweis && !v3.revanche && v3.zurueckGo && !v3.hinweis && v4.revanche && !v4.zurueckGo && !v4.hinweis && v4.knoepfe.length === 3, { v1, v2, v3, v4 });
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'er', punkteIch: 3, punkteEr: 5, grund: '5 Punkte' }, { modus: 'gefecht', ich: 'Cleo', er: 'Anna' })); await ruhig();
    const er2 = await p.evaluate(() => ({ titel: document.querySelector('#duellErgebnis .dTitel').textContent, zeilen: [...document.querySelectorAll('#duellErgebnis tr')].map(z => [...z.children].map(t => t.textContent).join('|')) }));
    await bild('ergebnis_gefecht');
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'keiner', zeitIch: null, zeitEr: null, grund: 'Verbindung verloren' }, { modus: 'rennen', ich: '', er: 'Anna' }));
    const er3 = await p.evaluate(() => ({ titel: document.querySelector('#duellErgebnis .dTitel').textContent, zeilen: [...document.querySelectorAll('#duellErgebnis tr')].map(z => [...z.children].map(t => t.textContent).join('|')) }));
    const zeilen = () => p.evaluate(() => document.querySelector('#duellErgebnis .dTitel').textContent + ' = ' + [...document.querySelectorAll('#duellErgebnis tr')].map(z => [...z.children].map(t => t.textContent).join('|')).join(' / '));
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'ich', zeitIch: null, zeitEr: null, grund: 'Gegner hat aufgegeben' }, { modus: 'rennen', ich: 'Cleo', er: 'Anna' })); const er4 = await zeilen();
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'ich', punkteIch: 2, punkteEr: 2, grund: 'Gegner hat aufgegeben' }, { modus: 'gefecht', ich: 'Cleo', er: 'Anna' })); const er5 = await zeilen();
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'keiner', punkteIch: 1, punkteEr: 1, grund: 'Zeit um' }, { modus: 'gefecht', ich: 'Cleo', er: 'Anna' })); const er6 = await zeilen();
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'keiner', punkteIch: 0, punkteEr: 0, grund: 'Laden dauert zu lange' }, { modus: 'gefecht', ich: 'Cleo', er: 'Anna' })); const er7 = await zeilen();
    // „Gebiet gewechselt“ kommt beim anderen auch noch im Countdown an (dann steht schon eine Runde): Abbruch, kein Unentschieden
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'keiner', punkteIch: 0, punkteEr: 0, grund: 'Gebiet gewechselt' }, { modus: 'gefecht', ich: 'Cleo', er: 'Anna' })); const er8 = await zeilen();
    await p.evaluate(() => DuellUI.ergebnisZeigen({ sieger: 'keiner', zeitIch: null, zeitEr: null, grund: 'Gebiet gewechselt' }, { modus: 'rennen', ich: 'Cleo', er: 'Anna' })); const er9 = await zeilen();
    pruefe('Ergebnis Gefecht „Anna gewinnt“ 5 zu 3; Abbruch ohne Zeiten (auch „Gebiet gewechselt“); Sieg durch Aufgabe mit festen Plätzen; Gleichstand', er2.titel === 'Anna gewinnt' && er2.zeilen.join(' / ') === '1.|Anna|5 Punkte| / 2.|Cleo|3 Punkte|' &&
      er3.titel === 'Abgebrochen' && er3.zeilen.join(' / ') === '–|Du|nicht im Ziel| / –|Anna|nicht im Ziel|' && er4 === 'Du gewinnst = 1.|Cleo|nicht im Ziel| / 2.|Anna|nicht im Ziel|' &&
      er5 === 'Du gewinnst = 1.|Cleo|2 Punkte| / 2.|Anna|2 Punkte|' && er6 === 'Unentschieden = 1.|Cleo|1 Punkt| / 1.|Anna|1 Punkt|' && er7.startsWith('Abgebrochen = ') &&
      er8.startsWith('Abgebrochen = ') && er9.startsWith('Abgebrochen = '), { er2, er3, er4, er5, er6, er7, er8, er9 });
    await p.evaluate(() => { DuellUI.ergebnisVerbergen(); document.body.classList.remove('duell'); }); await ruhig();
    const nachher = await p.evaluate(() => ['#restart', '#adjust', '.stats', '#paused', '#reason'].filter(s => !pr.sichtbar(s)));
    pruefe('Ohne body.duell und Ergebnis: Pausenbild wie beim Üben', !nachher.length, nachher);
    await klick('#exit'); await ruhig(300);

    // ---- Duell wieder aus: Menü wie vorher
    await klick('#settings'); await p.evaluate(() => { const e = document.querySelector('#duell'); e.checked = false; e.dispatchEvent(new Event('change')); }); await klick('#save'); await ruhig(200);
    const wieder = await neuSichtbar(), drift1 = await p.evaluate(() => JSON.parse(localStorage.getItem('drift-1') ?? '{}'));
    pruefe('Duell wieder aus: nichts Neues im Menü, gespeichert', !wieder.length && drift1.duell === false && drift1.pilot === 'Anna Lena', { wieder, duell: drift1.duell });
    pruefe('Keine Konsolen- oder Seitenfehler', !seitenfehler.length, seitenfehler);
  } catch (e) { pruefe('Ablauf', false, e.stack); }
  finally { await b.close(); s.close(); }
  fertig();
})();
function fertig() { console.log(schlecht ? `${schlecht} FEHLER` : 'ALLES OK'); process.exitCode = schlecht ? 1 : 0; }

// ---------- Stärke des Übungsgegners (25.12. abends), noch ohne Browser ----------
// Mit einer kleinen Ersatzseite: nur, was die Oberfläche und der Zusammenbau dabei anfassen; die vier Knöpfe kommen aus web/index.html.
// Je Prüfung eine eigene Instanz der Module (frischer Zustand), die Prüfungen „Ohne Seite“ oben bleiben ohne document
class El {
  constructor(tag = 'div', id = '') {
    Object.assign(this, { tagName: tag.toUpperCase(), id, kinder: [], attr: {}, dataset: {}, style: {}, hidden: false, disabled: false, className: '', value: '', open: false, text: '', eigen: new Map() });
    this.classList = { toggle: (k, an) => { const s = new Set(this.className.split(' ').filter(Boolean)); if (an ?? !s.has(k)) s.add(k); else s.delete(k); this.className = [...s].join(' '); } };
  }
  get textContent() { return this.kinder.length ? this.kinder.map(k => (typeof k === 'string' ? k : k.textContent)).join('') : this.text; }
  set textContent(t) { this.kinder = []; this.text = String(t); }
  replaceChildren(...k) { this.kinder = k; this.text = ''; }
  append(...k) { this.kinder.push(...k); }
  setAttribute(n, w) { this.attr[n] = String(w); }
  getAttribute(n) { return this.attr[n] ?? null; }
  addEventListener() {} blur() {} showModal() { this.open = true; } close() { this.open = false; this.onclose?.(); }
  get firstElementChild() { return this.kinder.find(k => typeof k !== 'string') ?? null; }
  alle() { return this.kinder.flatMap(k => (typeof k === 'string' ? [] : [k, ...k.alle()])); }
  // „.klasse“ oder Tag unter den Kindern; sonst (etwa „i u“ in Schild und Hitze) ein festes Ersatzelement
  querySelector(s) {
    if (s.startsWith('.')) return this.alle().find(k => k.className.split(' ').includes(s.slice(1))) ?? null;
    const k = this.alle().find(k => k.tagName === s.toUpperCase()); if (k) return k;
    if (!this.eigen.has(s)) this.eigen.set(s, new El(s.split(' ').pop())); return this.eigen.get(s);
  }
}
// Die vier Knöpfe der Stärke aus web/index.html: [Wert, aria-pressed, Text]
function staerkeMarkup() {
  const html = fs.readFileSync(path.join(wurzel, 'web/index.html'), 'utf8');
  const block = /<p id="duellBotDrohne" hidden><\/p>\s*<div id="duellStaerke" role="group" aria-label="Stärke des Übungsgegners" hidden>(.*?)<\/div>\s*<p id="duellStaerkeText" hidden><\/p>/.exec(html);
  const knoepfe = [...(block?.[1] ?? '').matchAll(/<button class="schalter" data-wert="(\w+)" aria-pressed="(true|false)">([^<]+)<\/button>/g)].map(m => [m[1], m[2], m[3]]);
  const markup = knoepfe.map(k => k.join('|')).join(' · ');
  return { knoepfe, markup, markupOk: markup === 'leicht|false|Leicht · mittel|true|Mittel · schwer|false|Schwer · profi|false|Profi' };
}
async function staerkePruefen() {
  const { knoepfe, markup, markupOk } = staerkeMarkup();
  const seite = new Map(), el = id => { if (!seite.has(id)) seite.set(id, new El('div', id)); return seite.get(id); };
  const schalter = (id, liste) => el(id).replaceChildren(...liste.map(([w, an, text]) => { const b = new El('button'); b.className = 'schalter'; b.dataset.wert = w; b.setAttribute('aria-pressed', an); b.textContent = text; return b; }));
  const mit = (tag, klasse) => { const e = new El(tag); e.className = klasse; return e; };
  const vorher = { document: globalThis.document, Option: globalThis.Option, addEventListener: globalThis.addEventListener };
  globalThis.document = { querySelector: s => (/^#\w+$/.test(s) ? el(s.slice(1)) : null), createElement: t => new El(t), activeElement: null,
    querySelectorAll: s => { const m = /^#(\w+) button$/.exec(s); return m ? el(m[1]).alle().filter(k => k.tagName === 'BUTTON') : []; } };
  globalThis.Option = class extends El { constructor(text = '', value = '') { super('option'); this.textContent = text; this.value = value; } };
  globalThis.addEventListener = () => {};
  try {
    schalter('duellGegner', [['iphone', 'true', 'iPhone in der Nähe'], ['bot', 'false', 'Übungsgegner']]); schalter('duellModus', [['rennen', 'true', 'Rennen'], ['gefecht', 'false', 'Gefecht']]);
    schalter('duellStaerke', knoepfe); el('duellStaerke').hidden = el('duellStaerkeText').hidden = el('duellBotDrohne').hidden = true;
    el('duellErgebnis').replaceChildren(mit('p', 'dArt'), mit('h2', 'dTitel'), new El('tbody'));
    const code = (await esbuild.build({ stdin: { contents: "export * from './oberflaeche.js';", resolveDir: path.join(wurzel, 'src/duell'), loader: 'js' },
      bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error', plugins: [ersatz] })).outputFiles[0].text;
    const m = { exports: {} }; new Function('module', 'exports', 'require', code)(m, m.exports, require); const V = m.exports;
    const stand = () => { const box = el('duellStaerke'), z = el('duellStaerkeText'), k = box.alle();
      return { zu: box.hidden, textZu: z.hidden, text: z.textContent, gedrueckt: k.filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.wert).join(), gesperrt: k.filter(b => b.disabled).length }; };
    const tippe = (gruppe, w) => el(gruppe).alle().find(b => b.dataset.wert === w).onclick();
    const BOT = { id: 'ffffffffffffffff', name: 'Übungsgegner' }, ereignisse = [], gespeichert = [];
    V.bei('staerke', w => ereignisse.push(w));

    // Sichtbar nur mit Übungsgegner; gesperrt, solange eine Runde lädt (wie Gegner- und Moduswahl)
    const E = { duell: true }; V.anbinden({ einstellungen: E, speichern: () => gespeichert.push(JSON.stringify(E)), profile: [{ id: 'fpvS', name: 'DJI FPV · Sport' }] });
    const s0 = stand(); tippe('duellGegner', 'bot'); const s1 = stand();
    V.lobbyAktualisieren({ zustand: 'laden', lobby: {}, gegner: BOT }, { gegner: 'bot', botDrohne: 'DJI FPV · Sport' }); const s2 = stand();
    V.lobbyAktualisieren({ zustand: 'verbunden', lobby: {}, gegner: BOT }, { gegner: 'bot', botDrohne: 'DJI FPV · Sport' }); const s3 = stand();
    tippe('duellGegner', 'iphone'); const s4 = stand(); V.lobbyAktualisieren({ zustand: 'suchen', lobby: {} }, { gegner: 'iphone' }); const s5 = stand();
    V.lobbyAktualisieren({ zustand: 'verbunden', lobby: {}, gegner: BOT }, { gegner: 'bot' }); const s6 = stand();
    pruefe('stufe_sichtbar', markupOk && s0.zu && s0.textZu && !s1.zu && !s1.textZu && s1.gedrueckt === 'mittel' && s1.text === 'Wie bisher: fliegt die Linie, schießt nur geradeaus' && !s1.gesperrt
      && !s2.zu && s2.gesperrt === 4 && !s3.zu && !s3.gesperrt && s4.zu && s4.textZu && s5.zu && s5.textZu && !s6.zu && !ereignisse.length && !gespeichert.length, { markup, s0, s1, s2, s3, s4, s5, s6 });

    // Tippen: E1.botStufe setzen, Anzeige und Zeile, speichern, 'staerke' melden; dieselbe Wahl noch einmal tut nichts
    tippe('duellStaerke', 'profi'); const w1 = { ...stand(), E: E.botStufe, gespeichert: gespeichert.length, inDrift1: JSON.parse(gespeichert.at(-1) ?? '{}').botStufe, ereignisse: ereignisse.join() };
    tippe('duellStaerke', 'profi'); const w2 = { gespeichert: gespeichert.length, ereignisse: ereignisse.join() };
    tippe('duellStaerke', 'leicht'); const w3 = { ...stand(), E: E.botStufe, gespeichert: gespeichert.length, ereignisse: ereignisse.join() };
    tippe('duellStaerke', 'schwer'); const w4 = { ...stand(), E: E.botStufe };
    pruefe('stufe_waehlen', w1.E === 'profi' && w1.gedrueckt === 'profi' && w1.text === 'Zielt schnell, trifft oft, Ausweichen hilft wenig' && w1.gespeichert === 1 && w1.inDrift1 === 'profi' && w1.ereignisse === 'profi'
      && w2.gespeichert === 1 && w2.ereignisse === 'profi' && w3.E === 'leicht' && w3.gedrueckt === 'leicht' && w3.text === 'Langsamer, zögert und schießt selten' && w3.gespeichert === 2 && w3.ereignisse === 'profi,leicht'
      && w4.E === 'schwer' && w4.text === 'Dreht sich zu dir, jagt dich, Ausweichen hilft', { w1, w2, w3, w4 });

    // Gelesen wird E1.botStufe (beim Anbinden und in jeder Lobby), fehlende oder unbekannte Werte zeigen „Mittel“. Lesen schreibt nichts zurück
    let schreibt = 0; const E2 = { duell: true, botStufe: 'schwer' }; V.anbinden({ einstellungen: E2, speichern: () => schreibt++ }); const g1 = stand();
    E2.botStufe = 'profi'; V.lobbyAktualisieren({ zustand: 'verbunden', lobby: {}, gegner: BOT }, { gegner: 'bot' }); const g2 = stand();
    const E3 = { duell: true, botStufe: '__proto__' }; V.anbinden({ einstellungen: E3, speichern: () => schreibt++ }); const g3 = { ...stand(), E: E3.botStufe };
    const E4 = { duell: true }; V.anbinden({ einstellungen: E4, speichern: () => schreibt++ }); const g4 = { ...stand(), hatFeld: 'botStufe' in E4 };
    pruefe('stufe_gelesen', g1.gedrueckt === 'schwer' && g1.text === 'Dreht sich zu dir, jagt dich, Ausweichen hilft' && g2.gedrueckt === 'profi' && g3.gedrueckt === 'mittel' && g3.E === '__proto__'
      && g4.gedrueckt === 'mittel' && !g4.hatFeld && !schreibt && E2.botStufe === 'profi', { g1, g2, g3, g4, gespeichert: schreibt });
    // Name in Anzeige, Meldungen, Marke und Ergebnis: namenPruefen (echter Zusammenbau)
  } catch (e) { pruefe('Stärke ohne Browser: Ablauf', false, e.stack); }
  finally { for (const [k, v] of Object.entries(vorher)) if (v === undefined) delete globalThis[k]; else globalThis[k] = v; }
}

// ---------- Name des Übungsgegners im echten Zusammenbau (src/duell/index.js), noch ohne Browser ----------
// Fünf kurze Runden mit echter Sitzung, echtem Übungsgegner (bot.js mit eigenem Uhrwerk, also in echter Zeit) und den echten Linien vom Teufelsberg (linie.js, Physik
// wie test/duell_regeln.cjs); das Spiel ist ein Ersatz, die Seite die Ersatzseite oben. Jede Runde endet schon im Countdown, geflogen wird nicht. Geprüft wird, welchen
// Namen der Zusammenbau wohin gibt: kurz „Übungsgegner“ oben in der Anzeige (Gefecht; im Rennen steht dort kein Name) und in den Meldungen, lang mit der Stärke der
// Runde an der Marke (oder am Randpfeil) und im Ergebnis. Die Stärke ist die, die der Übungsgegner beim Aufbau der Runde gelesen hat (stand.stufe): Eine neue Wahl in
// E1 danach, noch beim Laden oder mitten in der Runde, ändert den Namen nicht, erst die nächste Runde nimmt sie. Gibt die Namen oben je Stufe zurück (Teil 2 misst sie)
async function namenPruefen() {
  const THREE = require('three'), P = require('./drohnen/physik.cjs');
  const seite = new Map(), el = id => { if (!seite.has(id)) seite.set(id, new El('div', id)); return seite.get(id); };
  const mit = (tag, klasse) => { const e = new El(tag); e.className = klasse; return e; };
  const schalter = (id, liste) => el(id).replaceChildren(...liste.map(([w, an, text]) => { const b = new El('button'); b.className = 'schalter'; b.dataset.wert = w; b.setAttribute('aria-pressed', an); b.textContent = text; return b; }));
  const tippe = (gruppe, w) => el(gruppe).alle().find(b => b.dataset.wert === w).onclick();
  const GLOBAL = ['document', 'Option', 'addEventListener', 'innerWidth', 'innerHeight', 'location', 'localStorage'], vorher = Object.fromEntries(GLOBAL.map(k => [k, globalThis[k]]));
  const koerper = new Set(), speicher = new Map();
  // Nur die Teile des Duells gibt es; linie.js findet wie in test/duell_regeln.cjs nichts (null), flugbuch.js liest location, linie.js localStorage
  globalThis.document = { querySelector: s => (/^#(duell\w*|pilot|autofeuer)$/.test(s) ? el(s.slice(1)) : null), createElement: t => new El(t), activeElement: null,
    querySelectorAll: s => { const m = /^#(\w+) button$/.exec(s); return m ? el(m[1]).alle().filter(k => k.tagName === 'BUTTON') : []; },
    body: { classList: { add: k => koerper.add(k), remove: k => koerper.delete(k), contains: k => koerper.has(k) } } };
  globalThis.Option = class extends El { constructor(text = '', value = '') { super('option'); this.textContent = text; this.value = value; } };
  globalThis.addEventListener = () => {}; globalThis.innerWidth = 852; globalThis.innerHeight = 393; globalThis.location = { search: '' };
  globalThis.localStorage = { getItem: k => speicher.get(k) ?? null, setItem: (k, v) => void speicher.set(k, String(v)), removeItem: k => void speicher.delete(k) };
  let Z = null;
  try {
    const { knoepfe } = staerkeMarkup();
    schalter('duellGegner', [['iphone', 'true', 'iPhone in der Nähe'], ['bot', 'false', 'Übungsgegner']]); schalter('duellModus', [['rennen', 'true', 'Rennen'], ['gefecht', 'false', 'Gefecht']]);
    schalter('duellStaerke', knoepfe);
    for (const id of ['duellStaerke', 'duellStaerkeText', 'duellBotDrohne', 'duellHud', 'duellMarke', 'duellPfeil', 'duellMeldung', 'duellErgebnis']) el(id).hidden = true;
    const sb = mit('i', 'sb'); sb.append(new El('span')); el('duellMarke').append(sb);              // Schild des Gegners an der Marke (marke() setzt dessen Kind)
    el('duellErgebnis').replaceChildren(mit('p', 'dArt'), mit('h2', 'dTitel'), new El('tbody'));
    const code = esbuild.buildSync({ stdin: { contents: "export * as D from './duell/index.js'; export * as L from './linie.js'; export { botTitel } from './duell/bot.js';", resolveDir: path.join(wurzel, 'src'), sourcefile: 'namen.js' },
      bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error', external: ['three'],
      alias: { 'three/examples/jsm/utils/BufferGeometryUtils.js': path.join(wurzel, 'node_modules/three/examples/jsm/utils/BufferGeometryUtils.js') } }).outputFiles[0].text;
    const m = { exports: {} }; new Function('module', 'exports', 'require', code)(m, m.exports, n => (n === 'three' ? THREE : require(n))); const { D, L, botTitel } = m.exports;

    // Das Spiel steht im Parcours (4); geladen sind schon die Linien vom Teufelsberg (2), auf dem die Runden spielen. spiel.karte hält das Laden eines Gebiets an,
    // bis die Prüfung es freigibt (gebiet())
    const F = P.neu(), E = { ...P.EINSTELLUNGEN, profile: 'fpvS', linien: {}, duell: true, pilot: 'Cleo', autofeuer: false, botStufe: 'leicht' };
    L.anbinden({ drohne: { p: new THREE.Vector3(), q: new THREE.Quaternion(), elapsed: 0 }, einstellungen: E, modi: F.R3, parcours: () => null, rennzeit: () => null, zustand: () => 'menu',
      neuZeichnen() {}, menueNeu() {}, speichern() {} }, F.blatt.blatt);
    await L.karteGeladen(2);
    const welt = new F.w8(); welt.height = () => 0;
    const szene = new THREE.Scene(), kamera = new THREE.PerspectiveCamera(70, 852 / 393, .1, 3000), KARTEN = ['Cinque Terre', 'Wald', 'Teufelsberg', 'Berlin', 'Parcours', 'Duisburg'];
    let platz = 4, zustand = 'menu', gebiet = null;
    D.anbinden({ Drohne: F.v8, modi: F.R3, einstellungen: E, speichern() {}, kamera, szene: () => szene, welt: () => welt, renderer: () => null, einpassen: () => false,
      starten: () => { zustand = 'fly'; return true; }, respawn() {}, anhalten: z => { zustand = z; }, zustand: () => zustand, menue: () => { zustand = 'menu'; },
      karte: p => new Promise(ok => { gebiet = () => { gebiet = null; platz = p; ok(p); }; }), platz: () => platz, karteName: p => KARTEN[p] ?? 'Gebiet ' + p,
      profil: id => { E.profile = id; }, steuerung: { raw: [1024, 1024, 1024, 1024, 1024, 1024], tasten: 0 }, drohnenModell: () => new THREE.Group(), linie: L, ton: () => null,
      neuZeichnen() {}, drohne: { p: new THREE.Vector3(0, 5, 0), q: new THREE.Quaternion(), v: new THREE.Vector3(), motors: [0, 0, 0, 0] } });
    Z = D.pruefzugang(new URLSearchParams());

    const warte = ms => new Promise(ok => setTimeout(ok, ms));
    const bis = async (was, f, ms = 8000) => { const t0 = Date.now(); while (!f()) { if (Date.now() - t0 > ms) throw Error('wartet vergeblich: ' + was); await warte(8); } };
    // Was die Oberfläche zeigt: Name oben (nur im Gefecht) und die ganze Anzeige, Marke oder Randpfeil, Meldung, Titel und Namen im Ergebnis
    const oben = () => ({ er: el('duellHud').querySelector('.dEr')?.textContent ?? null, text: el('duellHud').textContent });
    const marke = () => { const e = [el('duellMarke'), el('duellPfeil')].find(x => !x.hidden); return e ? e.querySelector('b span').textContent : null; };
    const melde = (art, w = 1) => { (Z.gefecht ?? Z.rennen).melden(art, w); return el('duellMeldung').textContent; };
    const ergebnis = grund => { (Z.gefecht ?? Z.rennen).beenden(grund, 'er'); const b = el('duellErgebnis');
      return { titel: b.querySelector('.dTitel').textContent, namen: b.querySelector('tbody').kinder.map(z => z.kinder[1].textContent).join(' / ') }; };
    // Bis zum Countdown der Runde nr, dann Bilder, bis der Übungsgegner zu sehen ist (er sendet ab dem Countdown)
    const countdown = async nr => { await bis('Countdown der Runde ' + nr, () => Z.runde?.nr === nr && !Z.runde.ende); await bis('Übungsgegner sichtbar', () => { D.bild(1 / 60); return Z.gegner?.sichtbar; }); };

    // Runde 1, Gefecht, gewählt ist „Leicht“. Der Pilot wählt in der Lobby den Teufelsberg, das Laden wartet auf das Gebiet. Hat der Übungsgegner die Stärke gelesen,
    // wird in E1 „Profi“ gewählt (in der Lobby ist das beim Laden gesperrt, hier geht es direkt); mitten in der Runde dann „Schwer“
    tippe('duellGegner', 'bot'); el('duellKnopf').onclick();
    await bis('verbunden', () => Z.sitzung?.zustand === 'verbunden' && !!Z.sitzung.gegner);
    tippe('duellModus', 'gefecht'); el('duellKarte').onchange({ target: { value: '2' } }); el('duellBereit').onclick();
    await bis('Stärke gelesen', () => Z.sitzung.zustand === 'laden' && Z.transport.stand.runde === Z.sitzung.runde && Z.transport.stand.stufe !== null && !!gebiet);
    const gelesen = Z.transport.stand.stufe; E.botStufe = 'profi'; gebiet();
    await countdown(1);
    const r1 = { gelesen, er: Z.runde.er, erKurz: Z.runde.erKurz, oben: oben(), marke: marke() };
    E.botStufe = 'schwer'; await warte(60); D.bild(1 / 60);                       // die Anzeige zeichnet höchstens alle 50 ms neu
    Object.assign(r1, { obenDanach: oben(), markeDanach: marke(), absturz: melde('absturz'), abgeschossen: melde('abgeschossen'), gegnerAbsturz: melde('gegnerAbsturz'), ergebnis: ergebnis('Zeit um') });
    // Runde 2: Revanche, es gilt die Wahl aus Runde 1 („Schwer“)
    el('duellRevanche').onclick(); await countdown(2);
    const r2 = { oben: oben(), marke: marke(), ergebnis: ergebnis('Zeit um') };
    // Runden 3 und 4: Zur Lobby, dort „Mittel“ bzw. „Profi“ tippen, Bereit
    el('duellZurueck').onclick(); tippe('duellStaerke', 'mittel'); const wahl3 = E.botStufe; el('duellBereit').onclick(); await countdown(3);
    const r3 = { wahl: wahl3, oben: oben(), marke: marke(), ergebnis: ergebnis('Zeit um') };
    el('duellZurueck').onclick(); tippe('duellStaerke', 'profi'); el('duellBereit').onclick(); await countdown(4);
    const r4 = { oben: oben(), marke: marke(), ergebnis: ergebnis('Zeit um') };
    // Runde 5: Rennen mit „Profi“; Anzeige oben ohne Namen, Meldung „… ist im Ziel“
    el('duellZurueck').onclick(); tippe('duellModus', 'rennen'); el('duellBereit').onclick(); await countdown(5);
    const r5 = { modus: Z.runde.modus, oben: oben(), marke: marke(), zielEr: melde('zielEr', 60000), ergebnis: ergebnis('Beide im Ziel') };
    // Zur Lobby und ✕: Duell aus, Sitzung, Übungsgegner und Wache sind weg
    el('duellZurueck').onclick(); el('duellLobby').close(); const aus = { sitzung: !!Z.sitzung, wache: Z.wache };

    const G = s => 'Übungsgegner · ' + s, anMarke = (t, s) => new RegExp('^' + G(s) + ' · [\\d,]+ k?m$').test(t ?? '');
    const gefecht = [r1, r2, r3, r4], stufen = ['Leicht', 'Schwer', 'Mittel', 'Profi'], alle = ['leicht', 'mittel', 'schwer', 'profi'].map(botTitel);
    pruefe('stufe_name', gefecht.every(r => r.oben.er === 'Übungsgegner' && !/Leicht|Mittel|Schwer|Profi/.test(r.oben.text)) && r5.modus === 'rennen' && r5.oben.er === null && !/Übungsgegner|Leicht|Mittel|Schwer|Profi/.test(r5.oben.text)
      && r1.absturz === 'Absturz · Punkt für Übungsgegner · neu in 3 s' && r1.abgeschossen === 'Abgeschossen von Übungsgegner · neu in 3 s' && r1.gegnerAbsturz === 'Übungsgegner ist abgestürzt · Punkt für dich'
      && r5.zielEr === 'Übungsgegner ist im Ziel' && gefecht.every((r, i) => anMarke(r.marke, stufen[i]) && r.ergebnis.titel === G(stufen[i]) + ' gewinnt' && r.ergebnis.namen === G(stufen[i]) + ' / Cleo')
      && anMarke(r5.marke, 'Profi') && r5.ergebnis.titel === G('Profi') + ' gewinnt' && alle.join(' | ') === ['Leicht', 'Mittel', 'Schwer', 'Profi'].map(G).join(' | ') && alle.every(t => t.length <= 24),
      { oben: [...gefecht, r5].map(r => r.oben), meldungen: [r1.absturz, r1.abgeschossen, r1.gegnerAbsturz, r5.zielEr], marke: [...gefecht, r5].map(r => r.marke), ergebnis: [...gefecht, r5].map(r => r.ergebnis), alle });
    pruefe('stufe_runde', r1.gelesen === 'leicht' && r1.er === G('Leicht') && r1.erKurz === 'Übungsgegner' && anMarke(r1.marke, 'Leicht') && anMarke(r1.markeDanach, 'Leicht') && r1.obenDanach.er === 'Übungsgegner'
      && r1.ergebnis.titel === G('Leicht') + ' gewinnt' && anMarke(r2.marke, 'Schwer') && r3.wahl === 'mittel' && anMarke(r3.marke, 'Mittel') && !aus.sitzung && !aus.wache,
      { gelesen: r1.gelesen, runde: [r1.er, r1.erKurz], marke: [r1.marke, r1.markeDanach], ergebnis: r1.ergebnis.titel, revanche: r2.marke, lobby: [r3.wahl, r3.marke], aus });
    return { kurz: { leicht: r1.oben.er, mittel: r3.oben.er, schwer: r2.oben.er, profi: r4.oben.er } };
  } catch (e) { pruefe('Name im Zusammenbau: Ablauf', false, e.stack); return null; }
  finally {
    // Auch nach einem Fehler: Duell aus (Uhrwerke von Sitzung, Übungsgegner und Wache stehen), dann die Seite wieder weg
    try { if (Z?.sitzung) el('duellLobby').onclose?.(); } catch { /* weiter aufräumen */ }
    try { Z?.sitzung?.stop(); } catch { /* schon aus */ }
    for (const [k, v] of Object.entries(vorher)) if (v === undefined) delete globalThis[k]; else globalThis[k] = v;
  }
}
