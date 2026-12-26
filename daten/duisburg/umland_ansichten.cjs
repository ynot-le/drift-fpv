// Prüfblicke des Bausteins Umland (Gebäude, Bäume, Fernsicht) der Karte Duisburg-Nord, PNG 1280 × 720. Vorbild test/duisburg_ansichten.cjs.
// Mac mini, nur über die Sperre: cd ~/drift/wt/duisburg && ~/drift/sperre.sh node daten/duisburg/umland_ansichten.cjs --site=<gebaut> --aus=<ordner> [--nur=a,b] [--url=&…]
// Blick: eye/look in Spielkoordinaten; boden = eye.y über Gelände, bodenBlick = look.y über Gelände, richtung = [Azimut, Neigung] (Grad, Gitternord).
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('../../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const site = path.resolve(arg('site') ?? 'site'), aus = path.resolve(arg('aus') ?? 'umland_blicke'), nur = arg('nur')?.split(',');
const BLICKE = [
  // Kartenrand in 30 m und 150 m: Anschluss Gelände/Umland, Baumring, Häuser dahinter
  { name: 'k1_rand_nord_30m', eye: [0, 30, -880], look: [0, 0, -1180], boden: true, bodenBlick: true },
  { name: 'k2_rand_nord_150m', eye: [0, 150, -880], look: [0, 0, -1500], boden: true, bodenBlick: true },
  { name: 'k3_rand_ost_30m', eye: [880, 30, 0], look: [1180, 0, 0], boden: true, bodenBlick: true },
  { name: 'k5_rand_sued_30m', eye: [0, 30, 880], look: [0, 0, 1180], boden: true, bodenBlick: true },
  { name: 'k7_rand_west_30m', eye: [-880, 30, 0], look: [-1180, 0, 0], boden: true, bodenBlick: true },
  { name: 'k8_rand_west_150m', eye: [-880, 150, 0], look: [-1500, 0, 0], boden: true, bodenBlick: true },
  // Meiderich (Wohnhäuser, Stile), Gewerbe im Osten, Kirche
  { name: 'g1_meiderich_sued_40m', eye: [300, 40, 450], richtung: [160, -12], boden: true, fov: 70 },
  { name: 'g2_meiderich_tief_8m', eye: [520, 8, 640], richtung: [30, 0], boden: true, fov: 84 },
  { name: 'g3_gewerbe_ost_25m', eye: [700, 25, -300], richtung: [100, -10], boden: true, fov: 70 },
  { name: 'g4_nordwest_wohnen_30m', eye: [-600, 30, -700], richtung: [315, -10], boden: true, fov: 70 },
  // Bäume im Park (Industriewald, Alte Emscher)
  { name: 'b1_wald_sinterplatz_6m', eye: [-300, 6, -420], richtung: [60, -2], boden: true, fov: 84 },
  { name: 'b2_alte_emscher_5m', eye: [-250, 5, 60], richtung: [100, -3], boden: true, fov: 84 },
  { name: 'b3_park_von_oben_120m', eye: [-400, 120, 300], look: [0, 0, -200], fov: 66 },
  // Fernsicht: Schwelgern im Westen, Oberhausen/Gasometer im Osten, Duisburg-Mitte im Süden
  { name: 'f1_west_schwelgern_60m', eye: [0, 60, 0], richtung: [255, -1], fov: 45 },
  { name: 'f2_ost_oberhausen_60m', eye: [0, 60, 0], richtung: [78, -1], fov: 45 },
  { name: 'f3_sued_mitte_60m', eye: [0, 60, 0], richtung: [195, -1], fov: 45 },
  { name: 'f4_nord_walsum_100m', eye: [0, 100, -600], richtung: [330, -1], fov: 45 },
  { name: 'f5_rundum_200m_west', eye: [0, 200, 0], richtung: [270, -6], fov: 84 },
  // Nahbereich hinter dem Rasterrand: Kirche mit zwei Türmen (Nord), große Halle (West), Hüttenwerk Bruckhausen (Nordwest, 3-5 km)
  { name: 'n1_kirche_nord_60m', eye: [-45, 60, -960], look: [-45, 8, -1070], fov: 70 },
  { name: 'n2_halle_west_60m', eye: [-960, 60, -40], look: [-1110, 4, -130], fov: 70 },
  { name: 'n3_huette_nordwest_150m', eye: [-900, 150, -700], richtung: [300, -3], fov: 50 },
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
      const [e, l] = await p.evaluate(v => {
        const w = karte.terrain; let e = v.eye, l = v.look;
        if (v.boden) e = [e[0], w.height(e[0], e[2]) + e[1], e[2]]; if (v.bodenBlick) l = [l[0], w.height(l[0], l[2]) + l[1], l[2]];
        if (v.richtung) { const a = v.richtung[0] * Math.PI / 180, n = v.richtung[1] * Math.PI / 180; l = [e[0] + Math.sin(a) * Math.cos(n) * 100, e[1] + Math.sin(n) * 100, e[2] - Math.cos(a) * Math.cos(n) * 100]; }
        return [e, l];
      }, v);
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, v.fov ?? 84]);
      for (let i = 0; i < 3; i++) await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(700);
      await p.screenshot({ path: path.join(aus, v.name + '.png') });
      const g = await p.evaluate(() => checkFlight().grafik);
      werte[v.name] = { auge: e.map(x => +x.toFixed(1)), blick: l.map(x => +x.toFixed(1)), aufrufe: g.aufrufe, dreiecke: g.dreiecke, texturMB: g.texturMB };
      console.log(v.name.padEnd(28), JSON.stringify(werte[v.name]));
    }
    const g = await p.evaluate(() => checkFlight().grafik);
    werte.platzhalter = g.platzhalter; werte.ladezeitMs = g.ladezeitMs; werte.fehler = fehler;
    console.log('platzhalter', JSON.stringify(g.platzhalter), 'ladezeit', g.ladezeitMs, 'fehler', JSON.stringify(fehler));
  } finally { await b.close(); s.close(); }
  fs.writeFileSync(path.join(aus, 'werte.json'), JSON.stringify(werte, null, 1));
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
