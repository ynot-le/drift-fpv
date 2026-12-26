// Misst Bildzeiten auf einer festen Route in iPhone-Auflösung, ohne Bildratenbremse, dazu einen echten Flug mit
// simuliertem RC-Signal, Kollision und Kartenwechsel. node test/tempo.cjs [neu|alt] [pixeldichte]
const path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const art = process.argv[2] || 'neu', dichte = +process.argv[3] || 3, extra = process.argv[4] || '';
const route = [[115, 43, 30, 255], [40, 20, 60, 240], [-60, 8, 40, 225], [-95, 60, 229, 321], [-95, 220, 229, 321], [100, 120, -150, 200], [308, 88, -42, 260], [498, 26, 121, 284], [300, 6, 70, 284], [140, 3, 40, 270], [-400, 44, 150, 250], [-923, 44, 190, 126]];
(async () => {
  const s = await server(path.join(__dirname, '../site')), b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
  try {
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: dichte, hasTouch: true, isMobile: true }), p = await c.newPage(), fehler = new Set();
    p.on('console', m => ['error', 'warning'].includes(m.type()) && fehler.add(m.text().slice(0, 300))); p.on('pageerror', e => fehler.add('PAGEERR ' + e.message));
    await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest&grafik=${art}&${extra}`);
    await p.waitForFunction(() => window.checkFlight || /fehlgeschlagen/.test(document.querySelector('#loading').textContent), null, { timeout: 180000 });
    const w = await p.evaluate(route => new Promise(ok => {
      const N = 900, t = [], d = [], mitS = [], ohneS = [], schlimm = []; let alt = 0; const med = l => l.length ? [l.length, ...[.5, .9].map(q => +[...l].sort((a, b) => a - b)[Math.floor(l.length * q)].toFixed(1))] : 0; let i = 0, vor = performance.now();
      const bild = () => {
        const jetzt = performance.now(); const g0 = checkFlight().grafik; if (i > 30) { t.push(jetzt - vor); if (jetzt - vor > 20) schlimm.push([i, Math.round(jetzt - vor), g0.programme]); (g0.schattenBilder !== alt ? mitS : ohneS).push(jetzt - vor); } alt = g0.schattenBilder; vor = jetzt;
        if (i++ >= N) { const s = [...t].sort((a, b) => a - b), q = x => +s[Math.floor(s.length * x)].toFixed(2); const e = document.querySelector('#view').getContext('webgl2'), x = e.getExtension('WEBGL_debug_renderer_info'); return ok({ gl: e.getParameter(x.UNMASKED_RENDERER_WEBGL), bilder: s.length, mittelMs: +(t.reduce((a, b) => a + b) / t.length).toFixed(2), p50: q(.5), p95: q(.95), p99: q(.99), max: q(.9999), mitSchattenbild: med(mitS), ohne: med(ohneS), schlimm: schlimm.join(' ; '), maxAufrufe: Math.max(...d.map(a => a[0])), maxDreiecke: Math.max(...d.map(a => a[1])), ...checkFlight().grafik }); }
        const f = i / N * (route.length - 1) * .9999, k = Math.floor(f), u = f - k, a = route[k], z = route[k + 1], m = (x, y) => x + (y - x) * u, kurs = m(a[3], a[3] + ((z[3] - a[3] + 540) % 360 - 180)) * Math.PI / 180, P = [m(a[0], z[0]), m(a[1], z[1]), m(a[2], z[2])];
        kameraTest(P, [P[0] + Math.sin(kurs) * 50, P[1] - 6, P[2] - Math.cos(kurs) * 50], 57); const g = checkFlight().grafik; d.push([g.aufrufe || 0, g.dreiecke || 0]);
        requestAnimationFrame(bild);
      }; requestAnimationFrame(bild);
    }), route);
    console.log('ROUTE', JSON.stringify(w, null, 1));
    // echter Flug aus dem Startpunkt, dann geradeaus bis zum Aufprall
    await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1500, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await p.waitForTimeout(300);
    await p.evaluate(() => document.querySelector('#start').click()); await p.waitForTimeout(3000);
    const lies = () => p.evaluate(() => { const f = checkFlight(); return { mode: f.mode, pos: f.position.map(x => +x.toFixed(1)), kmh: Math.round(f.speed * 3.6), grund: document.querySelector('#reason').textContent, fps: document.querySelector('#fps').textContent, stufe: f.grafik.stufe }; });
    console.log('FLUG', JSON.stringify(await lies())); await p.evaluate(() => { __s[3] = 1684; }); await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 45000 }).catch(() => {}); console.log('DANACH', JSON.stringify(await lies()));
    console.log('PHYSIK', await p.evaluate(() => { const w = berlinKarte.terrain, n = 300000; let t = 0; const a = performance.now(); for (let i = 0; i < n; i++) if (w.hit((i * 7.31) % 1600 - 800, (i * 1.7) % 60, (i * 3.17) % 1000 - 400)) t++; return ((performance.now() - a) / n * 1000).toFixed(2) + ' Mikrosekunden je Abfrage, Treffer ' + (t / n * 100).toFixed(0) + ' %, größte Zelle ' + Math.max(...[...w.grid.values()].map(z => z.length)); }));
    await p.evaluate(() => { document.querySelector('#hold').click(); document.querySelector('#exit').click(); });
    for (const i of [4, 3, 1, 2, 3, 2, 3]) { const t = Date.now(); await p.evaluate(i => document.querySelector(`#spots [data-id="${i}"]`).click(), i); await p.waitForFunction(i => checkFlight().place === i && document.querySelector('#loading').hidden, i, { timeout: 60000 }); console.log('KARTE', i, Date.now() - t, 'ms', JSON.stringify(await p.evaluate(() => { const g = checkFlight().grafik; return [g.neu, g.leinwand, g.texturMB]; }))); await p.waitForTimeout(300); }
    console.log('FEHLER', [...fehler]);
  } finally { await b.close(); s.close(); }
})().catch(e => { console.error(e); process.exit(1); });
