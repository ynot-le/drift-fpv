// Feste Ansichten und Pilotenblicke der Karte Cinque Torri (Kartenplatz 0) als PNG 1280 × 720, für Fotovergleiche und docs/bilder/cinque.
// node test/cinque_ansichten.cjs [--site=<ordner>] [--aus=<ordner>] [--nur=01_anflug_tuerme,…] [--url=&sonne=200]   (Mac mini, Chrome ohne Fenster, über ~/drift/sperre.sh)
// Schreibt <aus>/<name>.png (Vorgabe test/bilder/cinque) und werte.json (Aufrufe, Dreiecke, Textur je Blick, Platzhalter, Konsolenfehler).
// Die verkleinerten JPGs in docs/bilder/cinque sind daraus mit Pillow gemacht (960 × 540, je unter 150 KB).
// Blick: eye/look in Spielkoordinaten (x = E − 732600, z = 5154900 − N, y = H − 2100); boden = eye.y über Gelände, bodenBlick = look.y über Gelände,
// richtung = [Azimut, Neigung] in Grad statt look. Sichtfeld 84° senkrecht wie im Spiel (116° waagrecht bei 16:9), Übersichten enger.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(wurzel, 'test/bilder/cinque')), nur = arg('nur')?.split(',');

const BLICKE = [
  { name: '01_anflug_tuerme', eye: [1880, 25, -60], look: [1530.9, 170, -260], fov: 84, boden: true },
  // Lücke Torre Grande / Torre Romana (felsen.json „luecken“: frei bei x 1531, y 166, z −277, Bahn in x-Richtung); vorher stand die Kamera 3 m vor dem Fuß der Torre Grande
  { name: '02_zwischen_den_tuermen', eye: [1600, 167, -278], look: [1460, 165, -276.5], fov: 84 },
  { name: '03_wand_torre_grande', eye: [1580, 190, -228], look: [1550, 196, -232], fov: 84 },                                 // Ostwand, 20 m davor (Turm reicht bis x 1557)
  { name: '04_rifugio_cinque_torri', eye: [1800, 14, -110], look: [1754.6, 4, -147.9], fov: 84, boden: true, bodenBlick: true },
  { name: '05_rifugio_scoiattoli', eye: [1205, 12, -80], look: [1141.7, 5, -112.8], fov: 84, boden: true, bodenBlick: true },
  { name: '06_sessellift', eye: [900, 30, -470], look: [1124.2, 10, -129.3], fov: 84, boden: true, bodenBlick: true },        // Sessellift „5 Torri“ hinauf zu den Scoiattoli
  { name: '07_richtung_tofana', eye: [1580, 60, -120], look: [1348.4, 1000, -3338.8], fov: 66, boden: true },
  { name: '08_richtung_marmolada', eye: [1100, 480, 1310], look: [-13555.8, 1243, 8635], fov: 45 },
  { name: '09_vom_nuvolau', eye: [1100, 476, 1290], look: [1530.9, 140, -237.6], fov: 66 },
  { name: '10_tiefflug_wiese', eye: [1700, 3, -40], look: [1530.9, 120, -237.6], fov: 84, boden: true },
  { name: '11_tiefflug_geroell', eye: [1450, 6, -170], richtung: [130, -6], fov: 84, boden: true },
  { name: '12_passo_falzarego', eye: [-1815, 6, -1175], look: [-1841.7, 650, -2158.9], fov: 84, boden: true },              // Seilbahn zum Lagazuoi
  { name: '13_ueberblick', eye: [2400, 520, 400], look: [1500, 120, -300], fov: 55 },
  { name: '14_averau', eye: [300, 360, 300], look: [457.5, 548, 752.6], fov: 66 },
  { name: '15_richtung_cortina', eye: [2300, 120, -500], look: [7823.1, -876, -3981.4], fov: 55, boden: true },
  { name: '16_richtung_pelmo_civetta', eye: [1600, 80, 300], look: [5200, 900, 11000], fov: 55, boden: true },
  { name: '17_start_menue', start: 0, fov: 66 },
  { name: '18_kartenrand_nord', eye: [800, 60, -1940], look: [1348.4, 900, -3338.8], fov: 84, boden: true },
  { name: '19_richtung_antelao_sorapiss', eye: [1700, 300, -250], look: [16000, 1100, 2500], fov: 45 },
  { name: '20_gipfel_torre_grande', eye: [1531, 268, -240], richtung: [200, -35], fov: 84 },
  { name: '21_torre_latina_quarta', eye: [1380, 40, -470], look: [1460, 110, -360], fov: 84, boden: true },
  { name: '22_hang_unter_nuvolau', eye: [1050, 15, 700], look: [1107.1, 474, 1314.3], fov: 84, boden: true }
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
    await p.goto(`http://127.0.0.1:${port}/index.html?map=cinque&test&fest${arg('url') ?? ''}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'cinque', null, { timeout: 240000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const v of BLICKE) {
      const [e, l] = await p.evaluate(v => {
        const w = karte.terrain; if (v.start != null) return [karte.starts[v.start].eye, karte.starts[v.start].look];
        let e = v.eye, l = v.look; if (v.boden) e = [e[0], w.height(e[0], e[2]) + e[1], e[2]]; if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        return [e, l];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov]);
      // mehrere Bilder zeichnen lassen, damit Bäume, Schatten und Stufen nachgeführt sind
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
