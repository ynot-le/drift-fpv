// Prüfansichten der Fernsicht (Fassung 2): Kartenrand k1-k9 wie Prüfung A2, Seeufer, Hochhaus, Siedlung, Radomturm. Nach ansichten_pruef.cjs der Prüfung.
// Vorbild test/teufelsberg_ansichten.cjs. Sichtfeld wie im Spiel: Einstellung fov 116 (waagrecht) -> 84 Grad senkrecht bei 16:9.
// Mac mini, nur über die Sperre: cd <kopie> && nohup ~/drift/sperre.sh node tools/fern/fern_ansichten.cjs --site=site --aus=<ordner> [--url=&atlas=wald] [--nur=a,b] > <log> 2>&1 &
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..', '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), aus = path.resolve(arg('aus') ?? path.join(__dirname, 'aus/a')), nur = arg('nur')?.split(','), zusatz = arg('url') ?? '';
const F = 84;
// boden: eye.y über Gelände; bodenBlick: look.y über Gelände; richtung: [azimut, neigung] statt look (Grad, Azimut von Gitternord im Uhrzeigersinn)
const BLICKE = [
  // Kartenrand in 30 m und 150 m (wie Prüfung A2, k1-k9)
  { name: 'k1_rand_nord_30m', eye: [0, 30, -880], look: [0, 0, -1180], boden: true, bodenBlick: true },
  { name: 'k2_rand_nord_150m', eye: [0, 150, -880], look: [0, 0, -1500], boden: true, bodenBlick: true },
  { name: 'k3_rand_ost_30m', eye: [880, 30, 0], look: [1180, 0, 0], boden: true, bodenBlick: true },
  { name: 'k4_rand_ost_150m', eye: [880, 150, 0], look: [1500, 0, 0], boden: true, bodenBlick: true },
  { name: 'k5_rand_sued_30m', eye: [0, 30, 930], look: [0, 0, 1230], boden: true, bodenBlick: true },
  { name: 'k6_rand_sued_150m', eye: [0, 150, 930], look: [0, 0, 1550], boden: true, bodenBlick: true },
  { name: 'k7_rand_west_30m', eye: [-880, 30, 0], look: [-1180, 0, 0], boden: true, bodenBlick: true },
  { name: 'k8_rand_west_150m', eye: [-880, 150, 0], look: [-1500, 0, 0], boden: true, bodenBlick: true },
  { name: 'k9_ecke_nordost_150m', eye: [880, 150, -930], look: [1300, 0, -1350], boden: true, bodenBlick: true },
  // Seeufer
  { name: 'see08_wie_ansicht', eye: [-470, 3, 650], look: [-580, 2, 560], fov: 66 },
  { name: 'see08_stangen_zoom', eye: [-470, 3, 650], richtung: [335, 1], fov: 18 },
  { name: 'see15_ufer_12m', eye: [-455, 12, 690], look: [-560, 0, 580], fov: 66 },
  // Hochhäuser mit Fensterbild, Siedlung, Grunewald vom Turm
  { name: 'h1_hochhaus_nordost_150m', eye: [600, 150, -600], richtung: [55, -2], boden: true, fov: 30 },
  { name: 'h2_siedlung_nord_60m', eye: [0, 60, -900], richtung: [0, -5], boden: true, fov: 50 },
  { name: 'h3_westend_ost_40m', eye: [880, 40, -300], richtung: [80, -3], boden: true, fov: 40 },
  { name: 'g1_grunewald_turm', eye: [-38.7, 145, -135.5], richtung: [215, -4], fov: 70 },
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
    await p.goto(`http://127.0.0.1:${port}/index.html?map=teufelsberg&test&fest${zusatz}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'teufelsberg', null, { timeout: 240000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const v of BLICKE) {
      const [e, l, h] = await p.evaluate(v => {
        const w = karte.terrain; let e = v.eye, l = v.look; const h = w.height(e[0], e[2]);
        if (v.boden) e = [e[0], h + e[1], e[2]];
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        else if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        return [e, l, h];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov ?? F]);
      for (let i = 0; i < 4; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(800);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { auge: e.map(x => +x.toFixed(2)), blick: l.map(x => +x.toFixed(2)), grund: +h.toFixed(2), aufrufe: g.aufrufe, dreiecke: g.dreiecke };
      console.log(v.name.padEnd(28), JSON.stringify(werte[v.name]));
    }
    const g = await p.evaluate(() => checkFlight().grafik);
    werte.platzhalter = g.platzhalter; werte.fehler = fehler;
    console.log('platzhalter', JSON.stringify(g.platzhalter), 'fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
