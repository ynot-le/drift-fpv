// Feste Ansichten der Karte Paria Canyon (Kartenplatz 6, Probe 26.12.2026) als PNG 1280 × 720, zum Ansehen der Probe und für docs/bilder/paria.
// node test/paria_ansichten.cjs [--site=<ordner>] [--aus=<ordner>] [--nur=01_start_kessel,…] [--url=&sonne=200]   (Mac mini, Chrome ohne Fenster, über ~/drift/sperre.sh)
// Schreibt <aus>/<name>.png (Vorgabe test/bilder/paria) und werte.json (Auge, Blick, Aufrufe, Dreiecke, Textur je Blick, Platzhalter, Konsolenfehler). Muster: test/cinque_ansichten.cjs.
// Blick: eye/look in Spielkoordinaten (x = E − 423000, z = 4095400 − N, y = H − 1248); boden = eye.y über Gelände, bodenBlick = look.y über Gelände am Blickpunkt,
// bodenBlick 'auge' = look.y über Gelände am Auge (Blick in eine Wand), richtung = [Azimut, Neigung] in Grad statt look. Orte im Slot und an der Paria aus den Mittellinien
// in daten/paria/RAHMEN.json (Station s: 0 = Mündung, flussauf negativ), für den Buckskin die Achse des ausgeräumten Slots aus slot.json, wenn sie da ist (daten/paria/ oder
// ~/drift/roh/paria/gelaende/). Deren Stationen sind Bogenlängen der geglätteten Achse und liegen flussauf bis 68 m neben denen aus RAHMEN.json (Slot-Start: RAHMEN s −1488 = Achse s −1445)
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(wurzel, 'test/bilder/paria')), nur = arg('nur')?.split(',');

const rahmen = JSON.parse(fs.readFileSync(path.join(wurzel, 'daten/paria/RAHMEN.json'), 'utf8')), info = rahmen.mittellinien_info;
const slotDatei = [path.join(wurzel, 'daten/paria/slot.json'), path.join(require('os').homedir(), 'drift/roh/paria/gelaende/slot.json')].find(f => fs.existsSync(f)), slot = slotDatei && JSON.parse(fs.readFileSync(slotDatei, 'utf8'));
const linie = n => rahmen.mittellinien[n].map(([x, z], k) => [x, z, info.station0_m[n] + info.schritt_m * k]), PA = linie('paria');
const BU = slot?.achse?.length ? slot.achse.map(a => [a[0], a[1], a[2]]) : linie('buckskin');
const bei = (L, s) => L[Math.max(0, Math.min(L.length - 1, Math.round((s - L[0][2]) / info.schritt_m)))];
// Fließrichtung an Station s (aus den Punkten s ± 4 m) und die Querrichtung nach rechts (in Fließrichtung gesehen)
const lauf = (L, s) => { const a = bei(L, s - 4), b = bei(L, s + 4), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
const quer = (L, s) => { const [tx, tz] = lauf(L, s); return [-tz, tx]; };
const M = rahmen.muendung;

// 04: Wand des verbreiterten Slots bei s −1070 (in RAHMEN-Stationen zwischen zwei Brücken des Höhenmodells; ausgeräumt ist der Grund überall). Auge 1 m links der Mitte, Blick schräg voraus in die rechte Wand
const w0 = bei(BU, -1070), [wtx, wtz] = lauf(BU, -1070), [wnx, wnz] = quer(BU, -1070);
// 10: Pilotenblick im Slot bei s −600 (frei), 4 m über der Sohle, Blick 30 m voraus auf der Mittellinie; 11: ebenso in der Mitte der verbreiterten Strecke (s −2430 … −185) bei s −1300
const f0 = bei(BU, -600), f1 = bei(BU, -570), m0 = bei(BU, -1300), m1 = bei(BU, -1270);
const BLICKE = [
  { name: '01_start_kessel', start: 0, fov: 66 },                                                                                         // Menübild Mündungskessel
  { name: '02_start_slot', start: 1, fov: 66 },                                                                                           // Menübild Buckskin-Slot (Achse s −1449)
  { name: '03_start_rand', start: 2, fov: 66 },                                                                                           // Menübild Rand über dem Kessel
  { name: '04_slotwand', eye: [w0[0] - wnx, 3, w0[1] - wnz], look: [w0[0] + wnx * 8 + wtx * 6, 7, w0[1] + wnz * 8 + wtz * 6], fov: 84, boden: true, bodenBlick: 'auge' },
  { name: '05_kessel_von_oben', eye: [-20, 240, 60], look: [M.x, M.y_sohle, M.z], fov: 66 },                                                // Mündung von Südosten, 240 m über der Sohle
  // 06: Kehre der Paria bei s 1000, Auge bei s 850 6 m über der Sohle
  { name: '06_paria_kehre', eye: [bei(PA, 850)[0], 6, bei(PA, 850)[1]], look: [bei(PA, 1000)[0], 4, bei(PA, 1000)[1]], fov: 84, boden: true, bodenBlick: true },
  // 07: Bildnaht des Luftbilds (Utah 2021 0,6 m nördlich, Arizona 2023 0,3 m südlich), im Kessel bei z ≈ 29 … 50; steil von oben
  { name: '07_bildnaht_kessel', eye: [-30, 160, 80], look: [-30, 0.4, 32], fov: 66 },
  // 08: Höhennaht (Nordrand der Arizona-Daten), die Paria kreuzt sie bei s ≈ 1200 … 1300. Auge bei s 1150 8 m über der Sohle, Blick auf s 1350
  { name: '08_hoehennaht_paria', eye: [bei(PA, 1150)[0], 8, bei(PA, 1150)[1]], look: [bei(PA, 1350)[0], 4, bei(PA, 1350)[1]], fov: 84, boden: true, bodenBlick: true },
  // 09: vom Rand über dem Kessel 40 m hoch nach Osten bis zum Rasterrand (x 3072, Dunst und Ersatzring dahinter)
  { name: '09_rand_bis_rasterrand', eye: [29, 40, 35.7], richtung: [100, -2], fov: 66, boden: true },
  { name: '10_slot_flug', eye: [f0[0], 4, f0[1]], look: [f1[0], 3, f1[1]], fov: 84, boden: true, bodenBlick: 'auge' },
  { name: '11_slot_mitte', eye: [m0[0], 4, m0[1]], look: [m1[0], 3, m1[1]], fov: 84, boden: true, bodenBlick: 'auge' }
].filter(v => !nur || nur.includes(v.name));

(async () => {
  fs.mkdirSync(aus, { recursive: true });
  const s = await server(site), port = s.address().port;
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  const fehler = [], werte = {};
  try {
    const p = await (await b.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 })).newPage();
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
    await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
    await p.goto(`http://127.0.0.1:${port}/index.html?map=paria&test&fest${arg('url') ?? ''}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'paria', null, { timeout: 240000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const v of BLICKE) {
      const [e, l] = await p.evaluate(v => {
        const w = karte.terrain; if (v.start != null) return [karte.starts[v.start].eye, karte.starts[v.start].look];
        let e = v.eye, l = v.look; if (v.boden) e = [e[0], w.height(e[0], e[2]) + e[1], e[2]];
        if (v.bodenBlick === 'auge') l = [l[0], w.height(v.eye[0], v.eye[2]) + l[1], l[2]]; else if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        return [e, l];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov]);
      // mehrere Bilder zeichnen lassen, damit Schatten und Geländestufen nachgeführt sind
      for (let i = 0; i < 3; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(700);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { auge: e.map(x => +x.toFixed(1)), blick: l.map(x => +x.toFixed(1)), aufrufe: g.aufrufe, dreiecke: g.dreiecke, texturMB: g.texturMB };
      console.log(v.name.padEnd(30), JSON.stringify(werte[v.name]));
    }
    const g = await p.evaluate(() => checkFlight().grafik);
    werte.platzhalter = g.platzhalter; werte.ladezeitMs = g.ladezeitMs; werte.fehler = fehler;
    console.log('platzhalter', JSON.stringify(g.platzhalter), 'ladezeit', g.ladezeitMs, 'fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  process.exit(fehler.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
