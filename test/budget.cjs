// Rastert die ganze Karte ab: Zeichenaufrufe und Dreiecke in allen Flughöhen, mit dem üblichen und dem größten Sichtfeld
// (Menü: 90 bis 140 Grad waagerecht). Aufruf: node test/budget.cjs [Raster in Metern, sonst 400]. Endet mit Fehler, wenn das Budget aus VERTRAG.md nicht reicht.
// Laub läuft zweimal durch: erst nur die Tiefe, dann die Farbe. Das spart Zeit (gemessen), deshalb zählt der Tiefendurchgang hier nicht mit
const path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const HOEHEN = [3, 12, 20, 45, 90, 150, 250, 400], GRENZE = [300, 1.5e6], schritt = +(process.argv[2] ?? 400), senkrecht = w => 2 * Math.atan(Math.tan(w * Math.PI / 360) / (852 / 393)) * 180 / Math.PI;
(async () => {
  const s = await server(path.join(__dirname, '../site')); let drueber = 0, b = null;
  try {
    for (const winkel of [116, 140]) {
      b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
      const p = await (await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true })).newPage(); await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest`); await p.waitForFunction(() => window.checkFlight, null, { timeout: 120000 });
      const w = await p.evaluate(async ([fov, schritt, HOEHEN]) => {
        checkFlight(); const vorab = []; berlinKarte.szene.traverse(m => m.isInstancedMesh && m.material.colorWrite === false && vorab.push(m)); const einfach = () => checkFlight().grafik.dreiecke - vorab.reduce((n, m) => n + (m.visible ? m.count * m.geometry.index.count / 3 : 0), 0), bild = () => new Promise(f => requestAnimationFrame(f)), aus = [];
        for (const y of HOEHEN) for (let x = -1400; x <= 1400; x += schritt) for (let z = -600; z <= 1160; z += schritt) {
          if (berlinKarte.terrain.hit(x, y, z, 2)) continue;
          for (const [a, c] of [[60, 0], [0, 60], [-60, 0], [0, -60], [45, 45], [-45, -45]]) for (const tief of y > 60 ? [6, 45] : [6]) { kameraTest([x, y, z], [x + a, y - tief, z + c], fov); await bild(); await bild(); await bild(); const g = checkFlight().grafik; aus.push([g.aufrufe, einfach(), x, y, z, a, c, tief]); }
        }
        return aus;
      }, [senkrecht(winkel), schritt, HOEHEN]);
      const q = (f, i, t) => { const v = w.filter(f).map(a => a[i]).sort((a, b) => a - b); return v[Math.floor((v.length - 1) * t)]; }, zeile = f => [0, 1].map(i => [.5, .95, 1].map(t => q(f, i, t)).join(' / ')).join('  Dreiecke ');
      console.log(`Sichtfeld ${winkel} Grad, ${w.length} Ansichten, Mitte / 95 % / höchstens: Aufrufe`, zeile(() => true));
      for (const y of HOEHEN) console.log(`  Höhe ${y} m: Aufrufe`, zeile(a => a[3] === y));
      const n = w.filter(a => a[0] > GRENZE[0] || a[1] > GRENZE[1]).length; drueber += n;
      console.log('  über dem Budget', n, '\n  meiste Aufrufe', JSON.stringify([...w].sort((a, b) => b[0] - a[0]).slice(0, 4)), '\n  meiste Dreiecke', JSON.stringify([...w].sort((a, b) => b[1] - a[1]).slice(0, 6)));
      await b.close(); b = null;
    }
  } finally { await b?.close().catch(() => {}); s.close(); }
  console.log(drueber ? `BUDGET ÜBERSCHRITTEN in ${drueber} Ansichten` : 'Budget eingehalten'); process.exitCode = drueber ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
