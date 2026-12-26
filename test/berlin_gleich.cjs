// Berlin bildgleich: zwei Bauten (Ausgangsstand und Umbau) an denselben Kamerapunkten, Pixel für Pixel.
// node test/berlin_gleich.cjs --basis <site-ordner> --neu <site-ordner> [--query-neu=sonne=200] [--query=…] [--nur=<name>]
// Gleich heißt je Bild: mittlere Abweichung ≤ 0,1 (Kanalwerte 0–255) und 99,9-%-Wert ≤ 2. Rückgabe 0 nur, wenn alle Punkte gleich sind.
// Gegenprobe: mit --query-neu=sonne=200 (verschobene Sonne) oder --query-neu=licht=.53 muss der Test scheitern.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), basis = path.resolve(arg('basis') ?? path.join(wurzel, 'site')), neu = path.resolve(arg('neu') ?? path.join(wurzel, 'site'));
const extra = arg('query') ?? '', extraNeu = arg('query-neu') ?? '', nur = arg('nur'), ablage = path.join(wurzel, 'test/bilder/berlin_gleich');
const B = 1280, H = 720, MITTEL = .1, Q999 = 2;
// 16 Punkte aus test/bilder.cjs, dazu 4 Bodenpunkte (Fußgängerhöhe, Spreeufer, Park, Allee)
const senkrecht = 2 * Math.atan(Math.tan(50 * Math.PI / 180) / (852 / 393)) * 180 / Math.PI;
const vonStart = ([x, y, z, k], neigung) => { const a = k * Math.PI / 180, n = neigung * Math.PI / 180; return { eye: [x, y, z], look: [x + Math.sin(a) * Math.cos(n) * 50, y + Math.sin(n) * 50, z - Math.cos(a) * Math.cos(n) * 50], fov: senkrecht }; };
const PUNKTE = {
  alexanderplatz_43m: vonStart([115, 43, 30, 255], -8), hochhaeuser_88m: vonStart([308, 88, -42, 260], -10), fernsehturm_220m: vonStart([-95, 220, 229, 321], -12),
  karl_marx_allee_26m: vonStart([498, 26, 121, 284], -6), tiefflug_3m: vonStart([70, 3, 60, 250], 3), museumsinsel_44m: vonStart([-923, 44, 190, 126], -8),
  weltzeituhr_6m: { eye: [104, 6, 108], look: [80, 6, 84], fov: 57 }, platz_oben: { eye: [72, 90, 45], look: [71, 0, 44], fov: 57 },
  fernsehturm_kugel: { eye: [-120, 214, 175], look: [-175, 214, 131], fov: 57 }, altbau_14m: { eye: [-30, 14, -250], look: [-75, 9, -335], fov: 57 },
  insel_oben: { eye: [-850, 190, 300], look: [-850, 0, 235], fov: 60 }, rathaus_40m: { eye: [-120, 42, 250], look: [-245, 34, 345], fov: 57 },
  dom_60m: { eye: [-870, 62, 400], look: [-735, 48, 318], fov: 57 }, dom_nah: { eye: [-800, 72, 262], look: [-738, 62, 318], fov: 57 },
  stadthaus_60m: { eye: [-190, 62, 520], look: [-68, 46, 604], fov: 57 }, menue: { eye: [261, 152, -204], look: [-78, 100, 125], fov: 66 },
  boden_alex_1m: { eye: [40, 1.6, 70], look: [0, 1.2, 40], fov: 60 }, boden_spree_2m: { eye: [-600, 2.2, 330], look: [-660, 1, 300], fov: 60 },
  boden_park_2m: { eye: [-300, 2, 120], look: [-340, 3, 160], fov: 60 }, boden_allee_2m: { eye: [400, 2, 100], look: [300, 4, 80], fov: 60 }
};
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
async function aufnehmen(ordner, query) {
  const s = await server(ordner), b = await start(), bilder = {}, fehler = [];
  try {
    const p = await (await b.newContext({ viewport: { width: B, height: H }, deviceScaleFactor: 1 })).newPage();
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
    await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
    await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest&${query}`); await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu, null, { timeout: 180000 });
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    for (const [name, { eye, look, fov }] of Object.entries(PUNKTE)) {
      if (nur && !name.includes(nur)) continue;
      await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [eye, look, fov]);
      await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
      await p.waitForTimeout(350);
      bilder[name] = PNG.sync.read(await p.screenshot());
    }
  } finally { await b.close(); s.close(); }
  return { bilder, fehler };
}
(async () => {
  const a = await aufnehmen(basis, extra), n = await aufnehmen(neu, extra + '&' + extraNeu); let schlecht = 0;
  fs.mkdirSync(ablage, { recursive: true });
  for (const name of Object.keys(a.bilder)) {
    const x = a.bilder[name].data, y = n.bilder[name].data, haeufig = new Uint32Array(256); let summe = 0, zahl = 0;
    for (let i = 0; i < x.length; i++) { if ((i & 3) === 3) continue; const d = Math.abs(x[i] - y[i]); haeufig[d]++; summe += d; zahl++; }
    let q = 0; for (let k = 0, bis = zahl * .999; k < 256; k++) { bis -= haeufig[k]; if (bis <= 0) { q = k; break; } }
    const mittel = summe / zahl, gut = mittel <= MITTEL && q <= Q999; if (!gut) schlecht++;
    console.log(gut ? 'GLEICH ' : 'ANDERS ', name.padEnd(22), 'mittel', mittel.toFixed(4), '99,9 %', q);
    if (!gut) { const o = new PNG({ width: B * 2 + 8, height: H }); PNG.bitblt(a.bilder[name], o, 0, 0, B, H, 0, 0); PNG.bitblt(n.bilder[name], o, 0, 0, B, H, B + 8, 0); fs.writeFileSync(path.join(ablage, name + '_vergleich.png'), PNG.sync.write(o)); }
  }
  for (const [w, f] of [['basis', a.fehler], ['neu', n.fehler]]) if (f.length) console.log('Fehler im Protokoll', w, f.slice(0, 5));
  console.log(schlecht ? `ABWEICHUNG an ${schlecht} von ${Object.keys(a.bilder).length} Punkten` : `BERLIN GLEICH an ${Object.keys(a.bilder).length} Punkten`);
  process.exitCode = schlecht || a.fehler.length || n.fehler.length ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
