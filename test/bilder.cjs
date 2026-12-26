// Gleiche Kamerapunkte, alte gegen neue Grafik. node test/bilder.cjs [neu|alt|beide] [filter] [--query=x=y&…]
// Ergebnis: test/bilder/<punkt>_<alt|neu>.png, <punkt>_vergleich.png (alt links, neu rechts), werte.json
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const ziel = path.join(__dirname, 'bilder'); fs.mkdirSync(ziel, { recursive: true });
const arg = process.argv.slice(2), extra = arg.find(a => a.startsWith('--query='))?.slice(8) ?? '', frei = arg.filter(a => !a.startsWith('--'));
const art = ['neu', 'alt'].includes(frei[0]) ? [frei[0]] : ['alt', 'neu'], filter = frei.find(a => !['neu', 'alt', 'beide'].includes(a));
// start = [x, y, z, Kurs] aus dem Spiel; Blick wie beim Start mit leichter Neigung nach unten
const punkte = {
  alexanderplatz_43m: { start: [115, 43, 30, 255], neigung: -8 },
  hochhaeuser_88m: { start: [308, 88, -42, 260], neigung: -10 },
  fernsehturm_220m: { start: [-95, 220, 229, 321], neigung: -12 },
  karl_marx_allee_26m: { start: [498, 26, 121, 284], neigung: -6 },
  tiefflug_3m: { start: [70, 3, 60, 250], neigung: 3 },
  museumsinsel_44m: { start: [-923, 44, 190, 126], neigung: -8 },
  weltzeituhr_6m: { eye: [104, 6, 108], look: [80, 6, 84], fov: 57 },
  platz_oben: { eye: [72, 90, 45], look: [71, 0, 44], fov: 57 },
  fernsehturm_kugel: { eye: [-120, 214, 175], look: [-175, 214, 131], fov: 57 },
  altbau_14m: { eye: [-30, 14, -250], look: [-75, 9, -335], fov: 57 },
  insel_oben: { eye: [-850, 190, 300], look: [-850, 0, 235], fov: 60 },
  rathaus_40m: { eye: [-120, 42, 250], look: [-245, 34, 345], fov: 57 },
  dom_60m: { eye: [-870, 62, 400], look: [-735, 48, 318], fov: 57 },
  dom_nah: { eye: [-800, 72, 262], look: [-738, 62, 318], fov: 57 },
  stadthaus_60m: { eye: [-190, 62, 520], look: [-68, 46, 604], fov: 57 },
  menue: { eye: [261, 152, -204], look: [-78, 100, 125], fov: 66 }
};
const GL = `(() => { const P = WebGL2RenderingContext.prototype; window.__d = { c: 0, t: 0 };
 for (const [n, f] of [['drawElements', a => a[0] === 4 ? a[1] / 3 : 0], ['drawArrays', a => a[0] === 4 ? a[2] / 3 : 0], ['drawElementsInstanced', a => a[1] / 3 * a[4]], ['drawArraysInstanced', a => a[2] / 3 * a[3]]]) { const o = P[n]; P[n] = function (...a) { __d.c++; __d.t += f(a); return o.apply(this, a); }; } })()`;
(async () => {
  const s = await server(path.join(__dirname, '../site'));
  const alle = [];
  try {
    for (const v of art) {
      // Je Grafik ein frischer Browser: auf dem Mac mini beendete sich Chrome beim Schließen der alten Karte
      const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
      const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 2 }), p = await c.newPage(), fehler = new Set();
      p.on('console', m => ['error', 'warning'].includes(m.type()) && fehler.add(m.text().slice(0, 400))); p.on('pageerror', e => fehler.add('PAGEERR ' + e.message));
      await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 120 })); });
      await p.addInitScript(GL);
      const t0 = Date.now(); await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest&grafik=${v}&${extra}`);
      await p.waitForFunction(() => window.checkFlight || /fehlgeschlagen/.test(document.querySelector('#loading').textContent), null, { timeout: 180000 });
      console.log(v, 'geladen nach', Date.now() - t0, 'ms'); await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      for (const [name, q] of Object.entries(punkte)) {
        if (filter && !name.includes(filter)) continue;
        let { eye, look, fov } = q;
        if (q.start) { const [x, y, z, k] = q.start, a = k * Math.PI / 180, n = q.neigung * Math.PI / 180; eye = [x, y, z]; look = [x + Math.sin(a) * Math.cos(n) * 50, y + Math.sin(n) * 50, z - Math.cos(a) * Math.cos(n) * 50]; fov = 2 * Math.atan(Math.tan(50 * Math.PI / 180) / (852 / 393)) * 180 / Math.PI; }
        await p.evaluate(([e, l, f]) => { __d.c = __d.t = 0; kameraTest(e, l, f); }, [eye, look, fov]);
        await p.waitForFunction(() => __d.c > 0); await p.waitForTimeout(500);
        const w = await p.evaluate(() => ({ gl: { ...__d }, ...checkFlight().grafik }));
        await p.screenshot({ path: path.join(ziel, `${name}_${v}.png`) });
        alle.push({ punkt: name, grafik: v, ...w }); console.log(name, v, JSON.stringify({ aufrufe: w.aufrufe, dreiecke: w.dreiecke, inklSchatten: w.gl, texturMB: w.texturMB, leinwand: w.leinwand }));
      }
      if (v === 'neu') console.log('Platzhalter:', await p.evaluate(() => checkFlight().grafik.platzhalter));
      if (fehler.size) { alle.push({ grafik: v, fehler: [...fehler] }); console.log('FEHLER', [...fehler].join('\n').slice(0, 3000)); }
      await b.close();
    }
  } finally { s.close(); }
  if (art.length === 2) for (const n of Object.keys(punkte)) {
    const [A, B] = ['alt', 'neu'].map(v => path.join(ziel, `${n}_${v}.png`)); if (!fs.existsSync(A) || !fs.existsSync(B)) continue;
    const a = PNG.sync.read(fs.readFileSync(A)), d = PNG.sync.read(fs.readFileSync(B)), o = new PNG({ width: a.width * 2 + 8, height: a.height });
    PNG.bitblt(a, o, 0, 0, a.width, a.height, 0, 0); PNG.bitblt(d, o, 0, 0, d.width, d.height, a.width + 8, 0); fs.writeFileSync(path.join(ziel, n + '_vergleich.png'), PNG.sync.write(o));
  }
  if (!filter) fs.writeFileSync(path.join(ziel, 'werte.json'), JSON.stringify(alle, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
