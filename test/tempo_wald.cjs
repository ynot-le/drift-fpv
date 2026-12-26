// Bildzeit ohne VSync an den teuersten Waldblicken (Prüfung T3), Messweise wie test/tempo.cjs: iPhone-Leinwand 852 × 393 @3, 220 Bilder je Blick.
// KARTE=berlin für die teuersten Berlin-Blicke zum Vergleich. ZUSATZ=&ohnevorlauf hängt an die Adresse an, AUS=baum_fern,baum_nah blendet Teile aus (Kostenanteil).
// Aufruf (Mac mini, über die Sperre): ~/drift/sperre.sh node test/tempo_wald.cjs   Vorlage: Prüfskript tempo_tb.cjs der Technikprüfung vom 22.12.
const { chromium } = require('playwright-core'), path = require('path'), fs = require('fs');
const { server } = require(path.join(process.cwd(), 'tools/server.cjs'));
(async () => {
  const s = await server(path.join(process.cwd(), 'site')), b = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
  try {
    const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 3, hasTouch: true, isMobile: true }), p = await c.newPage(), fehler = [];
    p.on('console', m => ['error', 'warning'].includes(m.type()) && fehler.push(m.text().slice(0, 200))); p.on('pageerror', e => fehler.push('PAGEERR ' + e.message));
    await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=${process.env.KARTE||'teufelsberg'}&test&fest${process.env.ZUSATZ||''}`);
    await p.waitForFunction(() => window.checkFlight || /fehlgeschlagen/.test(document.querySelector('#loading').textContent), null, { timeout: 180000 });
    const ok = await p.waitForFunction(z => checkFlight().place === z && (window.karte ?? window.berlinKarte)?.terrain, process.env.KARTE === 'berlin' ? 3 : 2, { timeout: 60000 }).then(() => true).catch(() => false);
    console.log('GELADEN', ok, JSON.stringify(await p.evaluate(() => ({ place: checkFlight().place, id: window.karte?.id, laden: document.querySelector('#loading').textContent.slice(0, 120), hidden: document.querySelector('#loading').hidden, grafik: checkFlight().grafik }))));
    if (!ok) return;
    globalThis.K = 1;
    const blicke = process.env.KARTE === 'berlin' ? [['b_dreiecke_1', null, [-1000, 3, -200], [-955, -3, -155]], ['b_dreiecke_2', null, [-1000, 3, -200], [-940, -3, -200]], ['b_aufrufe_1', null, [-600, 250, -200], [-555, 205, -155]], ['b_aufrufe_2', null, [-600, 250, 200], [-540, 244, 200]], ['b_aufrufe_3', null, [-200, 250, 600], [-200, 244, 540]]] : [['teuer_dreiecke_1', -400, 800, 20, 45], ['teuer_dreiecke_2', -400, 800, 2, 45], ['teuer_dreiecke_3', -400, 0, 2, 45], ['teuer_dreiecke_4', -400, 0, 20, 45], ['teuer_dreiecke_5', 0, 0, 20, 0], ['teuer_aufrufe_1', -800, 800, 2, 45], ['teuer_aufrufe_3', -800, -800, 20, 135],
      ['station_von_sued', null, [-20, 90, -170], [-38.7, 110, -135.5]], ['turm_fernsicht', null, [-38.7, 150, -135.5], [11481, 150, -2406]], ['kuppelraum', null, [-38, 130, -136], [-38, 128, -120]], ['plateau_tief', null, [-22.5, 85.5, -166.5], [-38.7, 100, -135.5]]];
    for (const bl of blicke) {
      const r = await p.evaluate(([bl, aus]) => new Promise(ok => {
        let e, l; if (bl[1] === null) { e = bl[2]; l = bl[3]; } else { const [, x, z, h, kurs] = bl, a = kurs * Math.PI / 180, y = (window.karte ?? window.berlinKarte).terrain.height(x, z) + h; e = [x, y, z]; l = [x + Math.sin(a) * 100, y - 12, z - Math.cos(a) * 100]; }
        const N = 260, t = []; let i = 0, vor = performance.now();
        const bild = () => { const j = performance.now(); if (i > 40) t.push(j - vor); vor = j; kameraTest(e, l, 57); if (i === 20 && aus) flugTest.karte().szene.traverse(o => { if (aus.includes(o.name)) o.visible = false; }); if (i++ >= N) { const s = [...t].sort((a, b) => a - b), q = x => +s[Math.floor(s.length * x)].toFixed(2); const g = checkFlight().grafik; return ok({ p50: q(.5), p95: q(.95), max: q(.999), aufrufe: g.aufrufe, dreiecke: g.dreiecke, stufe: g.stufe, leinwand: g.leinwand, texturMB: g.texturMB }); } requestAnimationFrame(bild); };
        requestAnimationFrame(bild);
      }), [bl, process.env.AUS ? process.env.AUS.split(',') : null]);
      console.log('BLICK', bl[0].padEnd(18), JSON.stringify(r));
    }
    const lade = await p.evaluate(() => karte.werte ? karte.werte(document.querySelector('#view')) : null).catch(() => null);
    console.log('WERTE', JSON.stringify(lade)?.slice(0, 600));
    console.log('FEHLER', JSON.stringify(fehler.slice(0, 5)));
  } finally { await b.close(); s.close(); }
})();
