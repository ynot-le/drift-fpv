// Pilotenblicke der Karte Duisburg-Nord (Kartenplatz 5) als PNG 1280 × 720, zum Ansehen und für docs/bilder/duisburg.
// node test/duisburg_ansichten.cjs [--site=<ordner>] [--aus=<ordner>] [--nur=01_hochofen5_nah,…] [--url=&ohne=baum]   (Mac mini, Chrome ohne Fenster, über ~/drift/sperre.sh)
// Schreibt <aus>/<name>.png (Vorgabe test/bilder/duisburg) und werte.json (Auge, Aufrufe, Dreiecke, Textur je Blick, ob das Auge frei ist, Platzhalter, Konsolenfehler).
// Verkleinert nach docs/bilder/duisburg mit --docs (960 × 540 JPG über sips). Sichtfeld wie im Spiel (116° waagrecht = 84° senkrecht bei 16:9), Fernblicke enger.
// Blick: eye/look in Spielkoordinaten (x = E − 345860, z = 5705560 − N, y = NHN − 26,8); boden = eye.y über Gelände, bodenBlick = look.y über Gelände,
// richtung = [Azimut, Neigung] statt look; frei = Auge nach oben schieben, bis es 0,5 m frei ist (für Blicke dicht an den Anlagen)
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(wurzel, 'test/bilder/duisburg')), nur = arg('nur')?.split(',');

const BLICKE = [
  { name: '01_hochofen5_nah', eye: [-42, 22, 24], look: [-0.1, 30, -2.8], fov: 84, boden: true, frei: true },
  { name: '02_hochofen5_fern', eye: [-380, 25, 260], look: [-0.1, 32, -2.8], fov: 45, boden: true },
  { name: '03_zwischen_winderhitzern', eye: [40, 9, -36], richtung: [345, 4], fov: 84, boden: true, frei: true },
  { name: '04_unter_bandbruecke', eye: [80.69, 3.5, -216.4], look: [98.6, 7.5, -246.4], fov: 84 },     // Durchflug „Unter der Bandbrücke am Möllerbunker“ (anlagen.json park.durchfluege), 3 m nach dem Anfang, Blick die Strecke entlang und etwas hinauf
  { name: '05_kamine', eye: [300, 30, 120], look: [100, 55, -90], fov: 60, boden: true },
  { name: '06_gasometer', eye: [255, 26, -25], look: [182.2, 14, -80.8], fov: 84, boden: true, frei: true },     // über den Birken (in 12 m Höhe stand das Auge in einer Krone)
  { name: '07_moellerbunker', eye: [-30, 22, -262], look: [30, 2, -205], fov: 84, boden: true, bodenBlick: true, frei: true },     // über den Bunkertaschen (vom Boden aus verdeckten Bäume den Bunker)
  { name: '08_park_von_oben', eye: [140, 210, 330], look: [40, 0, -120], fov: 66 },
  { name: '09_blick_west_schwelgern', eye: [-6.6, 64, -12], look: [-3300, 40, -1450], fov: 45, frei: true },
  { name: '10_cowperplatz_boden', eye: [52, 1.7, -58], look: [-0.1, 30, -2.8], fov: 84, boden: true },
  { name: '11_gichtbuehne_blick', eye: [-6.6, 62, -12], look: [120, 20, -110], fov: 84, frei: true },
  { name: '12_kraftzentrale', eye: [135, 55, 160], look: [75, 4, 100], fov: 84, boden: true, bodenBlick: true },     // über dem Wald im Südosten, Sonne im Rücken (aus 22 m verdeckte der Wald die Halle)
  { name: '13_piazza_metallica', eye: [168, 22, -204], look: [138, 0, -176], fov: 84, boden: true, bodenBlick: true },     // die gusseisernen Platten (x 128 … 152, z −187 … −165) von Nordosten, dahinter Gießhalle und Hochofen 2
  { name: '14_hochofen2', eye: [150, 35, -40], look: [71.8, 38, -132.8], fov: 84, boden: true },
  { name: '15_alte_emscher', eye: [-262, 4, 80], look: [-140, 1, -150], fov: 84, boden: true, bodenBlick: true },          // die Rinne hinauf (Hinweis Baustein Boden)
  { name: '16_monte_schlacko', eye: [-104.2, 6, -330.6], look: [0, 35, -3], fov: 66, boden: true },
  { name: '17_krokodil_kran', eye: [-70, 32, -55], look: [-43, 8, -105], fov: 84, boden: true, bodenBlick: true },     // über den Bäumen (aus 9 m sah man nur Kronen); Kran = Laserblöcke x −81 … −5, z −142 … −72
  { name: '18_tiefflug_werk', eye: [95, 7, -10], look: [55, 6, -120], fov: 84, boden: true, frei: true },
  { name: '19_sinterplatz', eye: [-270, 28, -285], look: [-185, 1, -200], fov: 84, boden: true, bodenBlick: true },     // Reste der Sinteranlage (Laserblöcke x −262 … −116, z −264 … −144, bis 6 m hoch) von oben; aus 8 m nur Birken
  { name: '20_ueberflug_hochoefen', eye: [40, 95, 60], look: [40, 0, -130], fov: 84 },
  { name: '21_kartenrand_nord', eye: [0, 40, -960], look: [0, 0, -1260], fov: 84, boden: true, bodenBlick: true },
  { name: '22_start_cowperplatz', start: 'Cowperplatz', fov: 66 },
  { name: '23_start_gichtbuehne', start: 'Hochofen 5', fov: 66 },
  { name: '24_start_gasometer', start: 'Gasometer', fov: 66 },
  { name: '25_start_moellerbunker', start: 'Möllerbunker', fov: 66 },
  { name: '26_start_piazza', start: 'Piazza Metallica', fov: 66 }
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
    await p.goto(`http://127.0.0.1:${port}/index.html?map=duisburg&test&fest${arg('url') ?? ''}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'duisburg', null, { timeout: 240000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const v of BLICKE) {
      const [e, l, frei] = await p.evaluate(v => {
        const w = karte.terrain; let e = v.eye, l = v.look;
        if (v.start != null) { const s = karte.starts.find(s => s.label === v.start); e = s.eye; l = s.look; }   // Menübild des Startpunkts (nach Namen, die Reihenfolge ändert sich)
        if (v.boden) e = [e[0], w.height(e[0], e[2]) + e[1], e[2]]; if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        if (v.frei) { let n = 0; while (w.hit(e[0], e[1], e[2], .5) && n++ < 200) e = [e[0], e[1] + .5, e[2]]; }
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        return [e, l, !w.hit(e[0], e[1], e[2], .3)];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov]);
      // mehrere Bilder zeichnen lassen, damit Bäume, Schatten und Stufen nachgeführt sind
      for (let i = 0; i < 3; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(700);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { auge: e.map(x => +x.toFixed(1)), blick: l.map(x => +x.toFixed(1)), frei, aufrufe: g.aufrufe, dreiecke: g.dreiecke, texturMB: g.texturMB };
      console.log(v.name.padEnd(28), JSON.stringify(werte[v.name]));
    }
    const g = await p.evaluate(() => checkFlight().grafik);
    werte.platzhalter = g.platzhalter; werte.ladezeitMs = g.ladezeitMs; werte.fehler = fehler;
    console.log('platzhalter', JSON.stringify(g.platzhalter), 'ladezeit', g.ladezeitMs, 'fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  // Verkleinerte Fassung für die Doku: 960 × 540 JPG (sips, macOS)
  if (process.argv.includes('--docs')) {
    const docs = path.join(wurzel, 'docs/bilder/duisburg'); fs.mkdirSync(docs, { recursive: true });
    for (const v of BLICKE) { const q = path.join(aus, v.name + '.png'); if (fs.existsSync(q)) execFileSync('sips', ['-s', 'format', 'jpeg', '-s', 'formatOptions', '78', '-z', '540', '960', q, '--out', path.join(docs, v.name + '.jpg')], { stdio: 'ignore' }); }
  }
  process.exit(fehler.length || werte.platzhalter?.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
