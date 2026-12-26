// Fliegt die feste Route mit normaler Bildratenbremse (60 Hz) direkt nach dem Laden und zählt zu späte Bilder.
// node test/ruckler.cjs [neu|alt] [pixeldichte] [durchgänge] [probe]     probe = künstlicher Stocker bei Bild 700 als Gegenprobe
const path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const art = process.argv[2] || 'neu', dichte = +process.argv[3] || 3, mal = +process.argv[4] || 2, probe = process.argv[5] === 'probe';
const route = [[115, 43, 30, 255], [40, 20, 60, 240], [-60, 8, 40, 225], [-95, 60, 229, 321], [100, 120, -150, 200], [308, 88, -42, 260], [498, 26, 121, 284], [300, 6, 70, 284], [140, 3, 40, 270], [-400, 44, 150, 250], [-923, 44, 190, 126]];
(async () => {
  const s = await server(path.join(__dirname, '../site'));
  try {
    for (let n = 0; n < mal; n++) {
      const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
      const p = await (await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: dichte, hasTouch: true, isMobile: true })).newPage();
      await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest&grafik=${art}`); await p.waitForFunction(() => window.checkFlight, null, { timeout: 180000, polling: 'raf' });
      const w = await p.evaluate(([route, probe]) => new Promise(ok => {
        const N = 1500, t = []; let i = 0, vor = performance.now(); const start = vor;
        const bild = jetzt => {
          if (i) t.push([jetzt - vor, i, Math.round(jetzt - start)]); vor = jetzt;
          if (i++ >= N) { const l = t.map(a => a[0]).sort((a, b) => a - b); return ok({ bilder: N, mittel: +(l.reduce((a, b) => a + b) / l.length).toFixed(2), p99: +l[Math.floor(l.length * .99)].toFixed(1), groesste: +l.at(-1).toFixed(1), zuSpaet: t.filter(a => a[0] > 25).map(([d, i, z]) => `Bild ${i} nach ${z} ms: ${Math.round(d)} ms`) }); }
          const f = i / N * (route.length - 1) * .9999, k = Math.floor(f), u = f - k, a = route[k], z = route[k + 1], m = (x, y) => x + (y - x) * u, kurs = m(a[3], a[3] + ((z[3] - a[3] + 540) % 360 - 180)) * Math.PI / 180, P = [m(a[0], z[0]), m(a[1], z[1]), m(a[2], z[2])];
          kameraTest(P, [P[0] + Math.sin(kurs) * 50, P[1] - 6, P[2] - Math.cos(kurs) * 50], 57); if (probe && i === 700) { const bis = performance.now() + 60; while (performance.now() < bis); } requestAnimationFrame(bild);
        }; requestAnimationFrame(bild);
      }), [route, probe]);
      console.log(art, JSON.stringify(w)); await b.close();
    }
  } finally { s.close(); }
})().catch(e => { console.error(e); process.exit(1); });
