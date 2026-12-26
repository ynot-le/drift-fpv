// PS5-Controller am Mac im Browser (src/gamepad.js, Wunsch vom 26.12.). Die Mac-Fassung läuft über tools/mac/start.py wie am Mac zu Hause: ohne RC-N1 schickt
// /input etwa jede Sekunde null. Das Gamepad ist nachgestellt (navigator.getGamepads: DualSense mit Standardbelegung, Ausschläge und Tasten von Hand),
// Chrome kopflos wie am Rechner (1280 × 800, ohne Berührung, also ohne „mobile“), Karte Parcours.
// Geprüft: ohne Gamepad Startsperre („Steuerung verbinden“); verbunden → „PS5-Controller“ im Menü, im Fenster Steuerung „PS5-Controller · verbunden · 60 Hz“
// mit Werten und Hinweis, Abfrage etwa 60-mal je Sekunde; Flug startet, Gas hebt die Drohne, Gieren dreht sie, die null von /input unterbricht nicht;
// Trennen pausiert sofort („Verbindung zur Steuerung verloren“), wieder verbunden geht es weiter; document.hidden stoppt Abfrage und Signal;
// Duell gegen den Übungsgegner: Lobby „Abzug: R1“, Bereit nur mit Gamepad, im Gefecht ohne R1 kein Schuss, mit R1 Schüsse und Treffer.
// Steuern und Zielen im Duell dürfen die Prüfhilfen (flugTest, duellTest.setzen, duellTest.zielen) wie in test/duell.cjs. Bilder: test/bilder/gamepad_mac_*.png
// Aufruf (Mac mini): ~/drift/sperre.sh node test/gamepad_mac.cjs [Ordner der gebauten Mac-Fassung, sonst site-mac] [--gegenprobe]
//   --gegenprobe: fpv.js ohne den Vorrang des Gamepads ausliefern. Dann muss die null von /input den Flug unterbrechen (zeigt, dass die Prüfung greift)
const fs = require('fs'), path = require('path'), { spawn } = require('child_process'), { chromium } = require('playwright-core');
const wurzel = path.join(__dirname, '..'), argv = process.argv.slice(2), ordner = path.resolve(wurzel, argv.find(a => !a.startsWith('--')) ?? 'site-mac');
const gegenprobe = argv.includes('--gegenprobe'), ablage = path.join(wurzel, 'test/bilder');
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const warten = ms => new Promise(r => setTimeout(r, ms));
const rund = (x, n = 1) => x == null ? x : +(+x).toFixed(n);

(async () => {
  if (!fs.existsSync(path.join(ordner, 'index.html'))) { console.log('FEHLER gebaute Seite fehlt: ' + ordner + ' (npm run build:mac)'); process.exit(1); }
  // start.py wie am Mac (ohne Browser), Port frei wählbar: start.py weicht selbst aus
  const py = spawn('python3', ['-u', path.join(wurzel, 'tools/mac/start.py'), '--ohne-browser', '--spiel', ordner, '--http', '4178'], { stdio: ['ignore', 'pipe', 'inherit'] });
  const zeilen = []; py.stdout.on('data', d => zeilen.push(...String(d).split('\n').filter(Boolean)));
  let basis = null;
  for (let i = 0; i < 200 && !basis; i++) { basis = zeilen.join(' ').match(/http:\/\/127\.0\.0\.1:\d+/)?.[0] ?? null; if (!basis) await warten(50); }
  if (!basis) { py.kill(); console.log('FEHLER start.py meldet keine Adresse', zeilen); process.exit(1); }
  const fehler = []; let b = null;
  const browser = async () => {
    if (b) await b.close().catch(() => {});
    b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
    const c = await b.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    // Gegenprobe: den Vorrang aus dem fertigen Bündel nehmen (onmessage beginnt dann wieder mit „let r;“)
    if (gegenprobe) await c.route('**/fpv.js', async r => {
      const a = await r.fetch(), alt = await a.text(), neu = alt.replace(/(onmessage=\w+=>\{)if\(\w+\.verbunden\(\)\)return;/, '$1');
      console.log('       Gegenprobe: Vorrang ' + (neu !== alt ? 'entfernt' : 'NICHT gefunden')); await r.fulfill({ response: a, body: neu });
    });
    await c.addInitScript(() => {
      // Nachgestelltes Gamepad wie in Chrome: jede Abfrage liefert ein neues Objekt; da erst nach padAn(true) (in Chrome: nach dem ersten Tastendruck)
      const ruhe = () => ({ pressed: false, touched: false, value: 0 });
      window.pad = { id: 'DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)', index: 0, mapping: 'standard', connected: true, timestamp: 0, axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, ruhe) };
      window.padDa = false; window.abfragen = [];
      Object.defineProperty(navigator, 'getGamepads', { configurable: true, value: () => { abfragen.push(performance.now()); return [padDa ? structuredClone({ ...pad, timestamp: performance.now() }) : null, null, null, null]; } });
      window.padAn = an => { padDa = an; const e = new Event(an ? 'gamepadconnected' : 'gamepaddisconnected'); Object.defineProperty(e, 'gamepad', { value: { index: 0, id: pad.id } }); dispatchEvent(e); };
      window.taste = (i, an) => { pad.buttons[i] = { pressed: an, touched: an, value: an ? 1 : 0 }; };
      window.versteckt = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => versteckt });
      window.verstecken = an => { versteckt = an; document.dispatchEvent(new Event('visibilitychange')); };
      // Nachrichten von /input mitschreiben (Zeit, Inhalt), dazu jeder Wechsel des Spielzustands (body data-state) mit dem Grund der Pause
      window.sse = []; const ES = window.EventSource;
      window.EventSource = class extends ES { constructor(u, o) { super(u, o); this.addEventListener('message', m => sse.push([performance.now(), m.data])); } };
      window.zustaende = [];
      addEventListener('DOMContentLoaded', () => new MutationObserver(() => zustaende.push([performance.now(), document.body.dataset.state, document.querySelector('#reason')?.textContent ?? '']))
        .observe(document.body, { attributes: true, attributeFilter: ['data-state'] }));
    });
    return c;
  };
  const seite = async (c, name) => {
    const p = await c.newPage(); p.on('pageerror', e => fehler.push(name + ': ' + e.message));
    p.on('console', m => m.type() === 'error' && !/404|500|Failed to load resource/.test(m.text()) && fehler.push(name + ': ' + m.text()));
    await p.goto(basis + '/index.html?map=parcours&test');
    await p.waitForFunction(() => window.flugTest?.karte?.() && window.duellTest && document.querySelector('#loading').hidden, null, { timeout: 120000 });
    return p;
  };
  const klick = (p, w) => p.evaluate(w => document.querySelector(w).click(), w);
  const text = (p, w) => p.evaluate(w => document.querySelector(w)?.textContent ?? null, w);
  const ruhig = (p, ms = 100) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))).then(() => warten(ms));
  const bild = async (p, name) => { fs.mkdirSync(ablage, { recursive: true }); await p.screenshot({ path: path.join(ablage, 'gamepad_mac_' + name + '.png') }); };
  const bis = async (p, fn, arg, ms = 15000) => { try { await p.waitForFunction(fn, arg, { timeout: ms, polling: 50 }); return true; } catch { return false; } };
  const menue = p => p.evaluate(() => ({ start: !document.querySelector('#start').disabled, label: document.querySelector('#startLabel').textContent, quelle: document.querySelector('#source').textContent,
    status: document.querySelector('#accessory').textContent, mobil: document.body.classList.contains('mobile'), app: !!window.driftApp, driftSignal: typeof window.driftSignal }));
  // Spielzeit der Drohne abwarten (ein langsamer Rechner hängt beim ersten Bild, darum zählt die Uhr des Spiels)
  const fliegen = (p, sek) => p.evaluate(sek => new Promise(ok => { const ab = flugTest.drohne.elapsed, t1 = performance.now() + 20000;
    const f = () => (document.body.dataset.state !== 'fly' || flugTest.drohne.elapsed - ab >= sek || performance.now() > t1 ? ok(flugTest.drohne.elapsed - ab) : requestAnimationFrame(f)); f(); }), sek);
  // Kurs der Drohne in Grad aus ihrer Lage (Blickrichtung −z, gedreht um y)
  const kurs = p => p.evaluate(() => { const { x, y, z, w } = flugTest.drohne.q; return Math.atan2(-2 * (x * z + w * y), 1 - 2 * (x * x + y * y)) * 180 / Math.PI; });

  try {
    // ================================================================ Flug am Mac
    {
      const c = await browser(), P = await seite(c, 'flug');
      await warten(2500);                                                    // start.py schickt ohne RC-N1 etwa jede Sekunde null
      const ohne = await menue(P), nullen = await P.evaluate(() => sse.filter(s => s[1] === 'null').length);
      pruefe('Mac-Fassung ohne Gamepad: kein App-Schalter, nicht „mobile“, Startsperre „Steuerung verbinden“, „Kein Steuersignal“, /input schickt null',
        !ohne.app && ohne.driftSignal === 'undefined' && !ohne.mobil && !ohne.start && ohne.label === 'Steuerung verbinden' && ohne.quelle === 'Kein Steuersignal' && ohne.status === '' && nullen >= 2, { ...ohne, nullen });
      await P.evaluate(() => padAn(true));
      const da = await bis(P, () => !document.querySelector('#start').disabled && document.querySelector('#source').textContent === 'PS5-Controller', null, 3000), mit = await menue(P);
      pruefe('Gamepad verbunden: Status „PS5-Controller · verbunden“, Menü zeigt „PS5-Controller“, „Flug starten“ frei',
        da && mit.status === 'PS5-Controller · verbunden' && mit.label === 'Flug starten' && mit.start, mit);
      const rate = await P.evaluate(() => new Promise(ok => { const n = abfragen.length; setTimeout(() => ok((abfragen.length - n) / 2), 2000); }));
      pruefe('Abfrage etwa 60-mal je Sekunde', rate >= 45 && rate <= 75, `${rate} je s`);
      // Fenster Steuerung: Name, 60 Hz, Werte; rechts hoch und R2 kommen an. Dazu der Hinweis für den ersten Tastendruck
      await klick(P, '#help'); await ruhig(P, 400);
      const st1 = await P.evaluate(() => ({ signal: document.querySelector('#testSignal').textContent, werte: document.querySelector('#values').textContent, hinweis: document.querySelector('#connection').textContent }));
      await P.evaluate(() => { pad.axes[3] = -1; pad.buttons[7] = { pressed: true, touched: true, value: 1 }; }); await ruhig(P, 300);
      const st2 = await P.evaluate(() => ({ werte: document.querySelector('#values').textContent, blick: document.querySelector('#dialInput').textContent }));
      await bild(P, 'steuerung');
      await P.evaluate(() => { pad.axes[3] = 0; taste(7, false); }); await klick(P, '#close'); await ruhig(P, 200);
      pruefe('Fenster Steuerung: „PS5-Controller · verbunden · 60 Hz“, Werte in Ruhe 1024, rechts hoch 1684, R2 = Rad 100 %, Hinweis auf den Tastendruck',
        st1.signal === 'PS5-Controller · verbunden · 60 Hz' && st1.werte === '1024 · 1024 · 1024 · 1024 · Rad 0 %' && st2.werte === '1024 · 1024 · 1024 · 1684 · Rad 100 %'
        && /Blick hoch/.test(st2.blick) && /PS5-Controller/.test(st1.hinweis) && /Taste/.test(st1.hinweis), { st1, st2 });
      // Flug: starten, kurz warten (erste Bilder), dann Gas und Gieren; dabei die null von /input zählen und jeden Wechsel des Zustands
      const tStart = await P.evaluate(() => performance.now());
      await klick(P, '#start'); const fliegt = await bis(P, () => document.body.dataset.state === 'fly', null, 3000);
      await fliegen(P, gegenprobe ? 2.5 : 1);
      // Pausen „Verbindung zur Steuerung verloren“ seit dem Start, je mit dem Abstand zur letzten null von /input davor (ms)
      const abbrueche = () => P.evaluate(t => zustaende.filter(z => z[0] > t && z[1] === 'pause' && /Verbindung zur Steuerung verloren/.test(z[2]))
        .map(z => Math.round(Math.min(...sse.filter(s => s[1] === 'null' && s[0] <= z[0]).map(s => z[0] - s[0])))), tStart);
      // Gegenprobe: ohne Vorrang löscht die erste null von /input das Signal, die Pause kommt höchstens 50 ms nach einer null
      if (gegenprobe) { const g = await abbrueche(); pruefe('Gegenprobe: ohne Vorrang unterbricht die null von /input den Flug sofort (die Prüfung greift)', fliegt && g.length > 0 && g[0] < 50, { nachNullMs: g }); }
      if (!gegenprobe) {
        const ab = await P.evaluate(() => ({ t: performance.now(), z: zustaende.length, y: flugTest.drohne.p.y }));
        await P.evaluate(() => { pad.axes[1] = -1; }); const tGas = await fliegen(P, 1.5); const y1 = await P.evaluate(() => flugTest.drohne.p.y);
        await P.evaluate(() => { pad.axes[1] = 0; }); await fliegen(P, 0.3);
        const k0 = await kurs(P); await P.evaluate(() => { pad.axes[0] = 1; }); const tGier = await fliegen(P, 1); const k1 = await kurs(P);
        await P.evaluate(() => { pad.axes[0] = 0; }); await fliegen(P, 1.2);
        const fenster = await P.evaluate(t => ({ nullen: sse.filter(s => s[0] > t && s[1] === 'null').length, wechsel: zustaende.slice(0).filter(z => z[0] > t), zustand: document.body.dataset.state, sek: (performance.now() - t) / 1000 }), ab.t);
        const dk = rund(((k1 - k0 + 540) % 360) - 180), seitStart = await abbrueche();
        pruefe(`Flug mit Gamepad ${rund(fenster.sek)} s, ${fenster.nullen} × null von /input: kein Abbruch, Zustand durchgehend „fly“`,
          fliegt && fenster.nullen >= 2 && !fenster.wechsel.length && fenster.zustand === 'fly' && !seitStart.length, { ...fenster, abbruecheSeitStart: seitStart });
        pruefe('Gas (links hoch) hebt die Drohne, Gieren (links rechts) dreht sie', y1 - ab.y >= 1 && Math.abs(dk) >= 15, { steigenM: rund(y1 - ab.y, 2), gasSek: rund(tGas, 2), drehungGrad: dk, gierSek: rund(tGier, 2) });
        await bild(P, 'flug');
        // Trennen: sofort Pause (im selben Ereignis, nicht erst nach 300 ms ohne Werte), Status leer, Weiterfliegen gesperrt
        const getrennt = await P.evaluate(() => { const t = performance.now(); padAn(false); return { sofort: document.body.dataset.state, grund: document.querySelector('#reason').textContent, status: document.querySelector('#accessory').textContent, ms: performance.now() - t }; });
        await ruhig(P, 300);
        const nachher = await P.evaluate(() => ({ weiter: !document.querySelector('#resume').disabled, quelle: document.querySelector('#source').textContent, verloren: !document.querySelector('#lost').hidden }));
        pruefe('Trennen: sofort Pause „Verbindung zur Steuerung verloren“, Status leer, „Kein Steuersignal“, Weiterfliegen gesperrt',
          getrennt.sofort === 'pause' && /Verbindung zur Steuerung verloren/.test(getrennt.grund) && getrennt.status === '' && !nachher.weiter && nachher.quelle === 'Kein Steuersignal' && nachher.verloren, { getrennt, nachher });
        await P.evaluate(() => padAn(true)); const frei = await bis(P, () => !document.querySelector('#resume').disabled, null, 3000);
        await klick(P, '#resume'); const weiter = await bis(P, () => document.body.dataset.state === 'fly', null, 3000);
        pruefe('wieder verbunden: Weiterfliegen frei, Flug geht weiter', frei && weiter, { frei, weiter, status: await text(P, '#accessory') });
        await fliegen(P, 0.5);
        // Verdeckt: das Spiel hält an („Tab verlassen“), die Abfrage steht, nach 300 ms ohne Werte ist das Signal weg. Sichtbar: Signal sofort wieder da
        const vorher = await P.evaluate(() => { const n = abfragen.length; verstecken(true); return { n, zustand: document.body.dataset.state, grund: document.querySelector('#reason').textContent }; });
        await warten(800);
        const verdeckt = await P.evaluate(n => ({ abfragen: abfragen.length - n, remote: checkFlight().remote, quelle: document.querySelector('#source').textContent }), vorher.n);
        await P.evaluate(() => verstecken(false)); const zurueck = await bis(P, () => checkFlight().remote, null, 1000);
        const sichtbar = await P.evaluate(() => new Promise(ok => { const n = abfragen.length; setTimeout(() => ok(abfragen.length - n), 500); }));
        pruefe('document.hidden: Spiel pausiert, keine Abfrage, Signal nach 300 ms weg; sichtbar: Signal sofort wieder da, Abfrage läuft',
          vorher.zustand === 'pause' && verdeckt.abfragen === 0 && !verdeckt.remote && verdeckt.quelle === 'Kein Steuersignal' && zurueck && sichtbar >= 20, { vorher, verdeckt, zurueck, sichtbarAbfragen: sichtbar });
      }
    }

    // ================================================================ Duell gegen den Übungsgegner
    if (!gegenprobe) {
      const c = await browser(), P = await seite(c, 'duell');
      await P.evaluate(() => padAn(true)); await bis(P, () => document.querySelector('#accessory').textContent === 'PS5-Controller · verbunden', null, 3000);
      await klick(P, '#settings'); await ruhig(P);
      await P.evaluate(() => {
        const d = document.querySelector('#duell'); d.checked = true; d.dispatchEvent(new Event('change'));
        const n = document.querySelector('#pilot'); n.value = 'Gamepad'; n.dispatchEvent(new Event('input')); n.dispatchEvent(new Event('change'));
      });
      await klick(P, '#save'); await ruhig(P);
      await klick(P, '#duellKnopf'); await klick(P, '#duellGegner [data-wert=bot]');
      const verbunden = await bis(P, () => duellTest.sitzung?.zustand === 'verbunden' && !!duellTest.sitzung.gegner, null, 10000);
      await klick(P, '#duellModus [data-wert=gefecht]'); await ruhig(P, 400);
      const lobby = () => P.evaluate(() => ({ aus: document.querySelector('#duellBereit').disabled, tipp: document.querySelector('#duellTipp')?.textContent ?? null }));
      const mit = await lobby();
      await P.evaluate(() => padAn(false)); const gesperrt = await bis(P, () => document.querySelector('#duellBereit').disabled, null, 2000); const ohne = await lobby();
      await P.evaluate(() => padAn(true)); const wieder = await bis(P, () => !document.querySelector('#duellBereit').disabled && document.querySelector('#duellTipp')?.textContent === 'Abzug: R1', null, 2000);
      pruefe('Lobby mit Gamepad: „Abzug: R1“, Bereit frei; Gamepad getrennt → Bereit gesperrt, wieder verbunden → frei', verbunden && !mit.aus && mit.tipp === 'Abzug: R1' && gesperrt && ohne.aus && wieder, { verbunden, mit, ohne, wieder });
      await klick(P, '#duellBereit');
      const los = await bis(P, () => duellTest.sitzung?.zustand === 'laeuft' && duellTest.runde?.modus === 'gefecht', null, 20000);
      // 18 m vor den Übungsgegner, Blick auf ihn (wie test/duell.cjs). Gezählt werden die eigenen Schüsse, im Fadenkreuz nur, wo das Autofeuer geschossen hätte
      const vorDenGegner = () => P.evaluate(() => {
        const g = duellTest.gegner.p, st = duellTest.transport.stand.drohne, v = st.v.clone(); if (v.lengthSq() < .01) v.set(0, 0, -1); v.normalize();
        const pos = st.p.clone().addScaledVector(v, 18), k = (Math.atan2(g.x - pos.x, -(g.z - pos.z)) * 180 / Math.PI + 360) % 360; duellTest.setzen([pos.x, pos.y, pos.z, k]); duellTest.zielen = true;
      });
      await P.evaluate(() => {
        window.schuesse = 0; duellTest.gefecht.bei('schuss', () => { window.schuesse++; });
        window.schussFenster = ms => new Promise(ok => {
          const g = duellTest.gefecht, t1 = performance.now() + ms, n0 = window.schuesse; let imVisier = 0, bilder = 0;
          const f = () => {
            const er = duellTest.gegner, ich = flugTest.drohne.p; bilder++;
            if (!g.wrack && !g.ueberhitzt && !g.pause && er?.sichtbar && g.imKegel(ich, er.p.clone().sub(ich).normalize(), er)) imVisier++;
            if (performance.now() < t1) requestAnimationFrame(f); else ok({ schuesse: window.schuesse - n0, imVisier, bilder });
          };
          requestAnimationFrame(f);
        });
      });
      const ohneR1 = { schuesse: 0, imVisier: 0, bilder: 0, anlaeufe: 0 }; let bereit = true;
      while (los && ohneR1.anlaeufe < 3 && !ohneR1.imVisier) {
        ohneR1.anlaeufe++;
        bereit = (await bis(P, () => !!duellTest.runde && !duellTest.runde.ende && !duellTest.gefecht.wrack && !duellTest.gefecht.ueberhitzt && !!duellTest.gegner?.sichtbar && !(duellTest.gegner.f & 14), null, 10000)) && bereit;
        await vorDenGegner(); await warten(100);
        const f = await P.evaluate(() => schussFenster(800)); ohneR1.schuesse += f.schuesse; ohneR1.imVisier += f.imVisier; ohneR1.bilder += f.bilder;
      }
      const auto = await P.evaluate(() => flugTest.einstellungen.autofeuer ?? null);
      pruefe('Gefecht mit Gamepad, Autofeuer aus: Übungsgegner im Fadenkreuz, ohne R1 kein Schuss', los && bereit && ohneR1.imVisier > 0 && ohneR1.schuesse === 0 && auto !== true, { los, bereit, ohneR1, autofeuer: auto });
      await vorDenGegner();
      const n0 = await P.evaluate(() => { taste(5, true); return window.schuesse; });
      const schiesst = await bis(P, n0 => window.schuesse > n0, n0, 5000);
      const traf = await bis(P, () => duellTest.gefecht.schildEr < 100 || duellTest.gefecht.punkteIch > 0, null, 6000);
      await bild(P, 'gefecht');
      const tr = await P.evaluate(() => ({ schuesse: window.schuesse, schildEr: duellTest.gefecht.schildEr, punkte: duellTest.gefecht.punkteIch, tasten: window.pad.buttons[5].pressed }));
      await P.evaluate(() => taste(5, false)); await warten(150); const losgelassen = await P.evaluate(() => schussFenster(700));
      await P.evaluate(() => { duellTest.zielen = false; });
      pruefe('Gefecht: R1 gedrückt → Schüsse und Treffer am Übungsgegner, losgelassen → kein Schuss', schiesst && traf && losgelassen.schuesse === 0, { schiesst, traf, ...tr, losgelassen });
      await P.keyboard.press('Escape'); await ruhig(P, 300); await klick(P, '#exit'); await ruhig(P, 300);
    }
    // Flugschule am Mac (eigenes Bündel web/school.js, Gamepad über site/gamepad.js): ohne Gamepad gesperrt, mit Gamepad frei mit dem Namen,
    // auch wenn /input in der Zeit null schickt; getrennt wieder gesperrt. Neuer Browser, weil die Seiten oben fertig sind
    if (!gegenprobe) {
      const S = await (await browser()).newPage(); S.on('pageerror', e => fehler.push('flugschule: ' + e.message));
      await S.goto(basis + '/flugschule.html'); await S.waitForFunction(() => document.querySelector('#signal') && document.querySelector('#practice'), null, { timeout: 60000 });
      const lage = () => S.evaluate(() => ({ signal: document.querySelector('#signal').textContent, gesperrt: document.querySelector('#practice').disabled, pad: typeof window.DriftPad?.starten,
        nullen: sse.filter(([, d]) => d === 'null').length }));
      await warten(500); const vor = await lage();
      await S.evaluate(() => padAn(true)); await warten(2500); const mit = await lage();                // start.py schickt in der Zeit ohne RC-N1 etwa jede Sekunde null
      await S.evaluate(() => padAn(false)); await warten(500); const weg = await lage();
      pruefe('Flugschule: ohne Gamepad gesperrt, mit Gamepad frei mit „PS5-Controller“ trotz null von /input, getrennt wieder gesperrt',
        vor.pad === 'function' && vor.gesperrt && /RC-N1 verbinden/.test(vor.signal) && !mit.gesperrt && /PS5-Controller/.test(mit.signal) && mit.nullen > vor.nullen && weg.gesperrt, { vor, mit, weg });
    }
    pruefe('keine Fehler im Browser', !fehler.length, fehler.slice(0, 5));
  } catch (e) { schlecht++; console.log('FEHLER Abbruch', e.stack ?? e); }
  finally { await b?.close().catch(() => {}); py.kill(); }
  console.log(schlecht ? 'FEHLER: ' + schlecht : 'ALLES OK'); process.exit(schlecht ? 1 : 0);
})();
