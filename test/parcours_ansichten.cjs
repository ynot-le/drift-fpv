// Feste Ansichten des Parcours (Kartenplatz 4) als PNG 1280 × 720, für den Vorher-Nachher-Vergleich und docs/bilder/parcours.
// node test/parcours_ansichten.cjs [--site=<ordner>] [--aus=<ordner>] [--nur=01_menue,…] [--url=&…] [--schatten=0]   (Mac mini, über ~/drift/sperre.sh)
// Schreibt <aus>/<name>.png (Vorgabe test/bilder/parcours) und werte.json (Aufrufe, Dreiecke, Konsolenfehler).
// 01–06 sind die sechs Vergleichsblicke (vorher: Stand 6242e22 aus ausbau, gebaut nach site-vorher), 07–10 zusätzliche Blicke, 11–15 Nahaufnahmen.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(wurzel, 'test/bilder/parcours')), nur = arg('nur')?.split(',');

// Sichtfeld 84° senkrecht = Einstellung 116° waagrecht bei 16:9 (wie im Flug), 66° = Menübild
const BLICKE = [
  { name: '01_menue', eye: [-14, 10, 166], look: [7, 4, 125], fov: 66 },
  { name: '02_pilot_start', eye: [0, 5, 170], look: [0, 4.2, 120], fov: 84 },
  { name: '03_tunnel', eye: [0, 6.5, 22], look: [0, 4.5, -40], fov: 84 },
  { name: '04_slalom', eye: [-30, 22, -50], look: [40, 6, -150], fov: 66 },
  { name: '05_hochpunkt', eye: [175, 16, -62], look: [218, 14, 20], fov: 84 },
  { name: '06_ueberblick', eye: [-150, 140, 330], look: [110, 0, 20], fov: 55 },
  { name: '07_tribuene', eye: [22, 9, 104], look: [-34, 5, 142], fov: 66 },
  { name: '08_ziel', eye: [30, 14, 212], look: [-22, 6, 255], fov: 66 },
  { name: '09_kehre_pilot', eye: [100, 13, -175], look: [126, 9, -124], fov: 84 },
  { name: '10_bruecke_pilot', eye: [218, 6, 40], look: [218, 4, 100], fov: 84 },
  // Nahaufnahmen wie in der Prüfung vom 24.12. (Sitze, Fahnen, Slalomtürme, Tunnel innen, Hallenwand)
  { name: '11_tribuene_nah', eye: [-24, 5, 112], look: [-40, 2, 128], fov: 70 },
  { name: '12_fahnen_nah', eye: [10, 7, 101], look: [18, 7, 97], fov: 70 },
  { name: '13_slalom_nah', eye: [10, 6, -60], look: [-1, 6, -72], fov: 70 },
  { name: '14_tunnel_innen', eye: [0, 3, -4], look: [0, 3, -40], fov: 84 },
  { name: '15_halle_nah', eye: [-38, 4, -88], look: [-46, 4, -112], fov: 70 }
].filter(v => !nur || nur.includes(v.name));

(async () => {
  fs.mkdirSync(aus, { recursive: true });
  const s = await server(site), port = s.address().port;
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  const fehler = [], werte = {};
  try {
    const p = await (await b.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 })).newPage();
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
    await p.addInitScript(sch => localStorage.setItem('drift-1', JSON.stringify({ shadow: sch, schattenNeu: sch, resolution: 90, map: 4 })), arg('schatten') !== '0');
    await p.goto(`http://127.0.0.1:${port}/index.html?map=parcours&test${arg('url') ?? ''}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().place === 4 && document.querySelector('#loading').hidden, null, { timeout: 120000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    await p.evaluate(() => dispatchEvent(new Event('resize')));
    for (const v of BLICKE) {
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f), [v.eye, v.look, v.fov]);
      for (let i = 0; i < 3; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(600);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { aufrufe: g.aufrufe, dreiecke: g.dreiecke, texturMB: g.texturMB, leinwand: g.leinwand };
      console.log(v.name.padEnd(20), JSON.stringify(werte[v.name]));
    }
    werte.fehler = fehler; console.log('fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  process.exit(fehler.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
