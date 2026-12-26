// Feste Ansichten der Teufelsberg-Karte (Kartenplatz 2) als PNG 1280 × 720, für Fotovergleiche und docs/bilder/teufelsberg.
// node test/teufelsberg_ansichten.cjs [--site=<ordner>] [--aus=<ordner>] [--nur=01_plateau,12_hauptdach] [--url=&modelle=120,14]   (Mac mini, Chrome ohne Fenster, über ~/drift/sperre.sh)
// Schreibt <aus>/<name>.png (Vorgabe test/bilder/teufelsberg) und werte.json (Aufrufe, Dreiecke, Textur je Blick, Platzhalter, Konsolenfehler).
// Die verkleinerten JPGs in docs/bilder/teufelsberg sind daraus mit Pillow gemacht (960 × 540, je unter 150 KB). 01–15 feste Ansichten, 16–23 Pilotenblicke.
// Blick: eye/look in Spielkoordinaten (docs/VERTRAG-teufelsberg.md); boden = eye.y über Gelände, bodenBlick = look.y über Gelände.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(wurzel, 'test/bilder/teufelsberg')), nur = arg('nur')?.split(',');

const BLICKE = [
  { name: '01_plateau', eye: [-9.8, 1.7, -170], look: [-38.7, 108, -135.5], fov: 66, boden: true },
  { name: '02_radome_nah', eye: [8, 110, -150], look: [-28, 111, -132], fov: 66 },
  { name: '03_turm_aussen', eye: [25, 122, -190], look: [-38.7, 117, -135.5], fov: 55 },
  { name: '04_turmetage_innen', eye: [-41.44, 107.97, -140.15], look: [-49.8, 106.5, -118.9], fov: 75 },          // wie Poly Haven teufelsberg_lookout
  { name: '05_kuppelraum', eye: [-42.72, 128.7, -133.17], look: [-37.7, 131.6, -124.5], fov: 75 },
  { name: '06_treppenhaus', eye: [-39.58, 107.9, -132.33], look: [-41.98, 110.4, -136.49], fov: 75 },
  { name: '07_drachenberg', eye: [494, 1.7, -611], look: [-38.7, 110, -135.5], fov: 40, boden: true },
  { name: '08_teufelssee', eye: [-470, 3, 650], look: [-580, 2, 560], fov: 66 },
  { name: '09_waldtiefflug', eye: [150, 3, -350], look: [60, 3, -330], fov: 66, boden: true, bodenBlick: true },
  { name: '10_skyline_fernsehturm', eye: [-38.7, 145, -135.5], look: [11481, 60, -2406], fov: 30 },
  { name: '11_ueberflug_300m', eye: [250, 300, 250], look: [-38.7, 80, -135.5], fov: 66, boden: true },          // 300 m über Grund, über der Flugdecke y 292
  { name: '12_hauptdach', eye: [-20.3, 102.76, -128.2], look: [-38.74, 116, -135.47], fov: 75 },                  // wie Poly Haven teufelsberg_roof
  { name: '13_britischer_turm', eye: [-70, 100, -12], look: [-99.45, 100, -45.58], fov: 66 },
  { name: '14_kuppelloch_aussen', eye: [-30.74, 129, -121.62], look: [-38.74, 131.3, -135.47], fov: 66 },
  { name: '15_teufelssee_ufer', eye: [-455, 12, 690], look: [-560, 0, 580], fov: 66 },
  // Pilotenblicke (23.12.): Sichtfeld wie im Spiel (Einstellung 116° waagrecht = 84° senkrecht bei 16:9), Lagen wie in der Prüfung vom 23.12.
  // (Vorher-Bilder dort: w3, w2, w5, k5, k4, s1, f1b); richtung = [Azimut, Neigung] in Grad statt look
  { name: '16_waldtiefflug_3m', eye: [200, 3, -150], look: [140, 3, -170], fov: 84, boden: true, bodenBlick: true },
  { name: '17_waldtiefflug_10m', eye: [650, 10, 50], look: [560, 5, -10], fov: 84, boden: true, bodenBlick: true },
  { name: '18_waldrand_drachenberg', eye: [494, 5, -611], richtung: [300, -3], fov: 84, boden: true },
  { name: '19_kartenrand_sued_30m', eye: [0, 30, 930], look: [0, 0, 1230], fov: 84, boden: true, bodenBlick: true },
  { name: '20_kartenrand_ost_150m', eye: [880, 150, 0], look: [1500, 0, 0], fov: 84, boden: true, bodenBlick: true },
  { name: '21_seeufer_1_5m', eye: [-463.5, 1.5, 667.5], look: [-560, 1, 600], fov: 84, boden: true },
  { name: '22_hauptbau_12m', eye: [-25, 12, -190], look: [-38, 93, -160], fov: 84, boden: true },
  { name: '23_landung_hauptdach', eye: [-33.5, 103.4, -113.5], look: [-37.5, 100.2, -126.5], fov: 84 }        // 2,4 m über dem Dach, Blick auf den Landeplatz vor dem Turm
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
    await p.goto(`http://127.0.0.1:${port}/index.html?map=teufelsberg&test&fest${arg('url') ?? ''}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'teufelsberg', null, { timeout: 240000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const v of BLICKE) {
      const [e, l] = await p.evaluate(v => {
        const w = karte.terrain; let e = v.eye, l = v.look; if (v.boden) e = [e[0], w.height(e[0], e[2]) + e[1], e[2]]; if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        return [e, l];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov]);
      // mehrere Bilder zeichnen lassen, damit Bäume, Schatten und Stufen nachgeführt sind
      for (let i = 0; i < 3; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(700);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { auge: e.map(x => +x.toFixed(1)), aufrufe: g.aufrufe, dreiecke: g.dreiecke, texturMB: g.texturMB };
      console.log(v.name.padEnd(24), JSON.stringify(werte[v.name]));
    }
    const g = await p.evaluate(() => checkFlight().grafik);
    werte.platzhalter = g.platzhalter; werte.ladezeitMs = g.ladezeitMs; werte.fehler = fehler;
    console.log('platzhalter', JSON.stringify(g.platzhalter), 'ladezeit', g.ladezeitMs, 'fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  process.exit(fehler.length || werte.platzhalter?.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
