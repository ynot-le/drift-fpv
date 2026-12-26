// Bildzeiten der Außenansichten mit Drohnenmodell, wie test/tempo.cjs: iPhone-Auflösung (852 × 393 bei Pixeldichte 3 = 2556 × 1179),
// ohne Bildratenbremse, feste Auflösung. Die Drohne fliegt eine feste Route (Berlin: die Route aus tempo.cjs, Teufelsberg: Runde um die Station).
// Läufe je Karte: Verfolger (5″), FPV auf derselben Route, Sichtflug direkt nach einem Wechsel der Drohne (dort stand das Bild früher 0,5 s, als der
// Bodenschatten zum ersten Mal ins Bild kam), Sichtflug Tinywhoop, Verfolger 7″ direkt nach dem Wechsel, und FPV → Verfolger mitten im Flug.
// Gezählt werden alle Bilder ab dem ersten nach dem Wechsel; p50/p95/p99 wie bisher ab Bild 31. Hänger = Bild über 50 ms.
// Aufruf: node test/ansicht_tempo.cjs [berlin,teufelsberg] [pixeldichte]
const path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const karten = (process.argv[2] || 'berlin,teufelsberg').split(','), dichte = +process.argv[3] || 3;
const BERLIN = [[115, 43, 30, 255], [40, 20, 60, 240], [-60, 8, 40, 225], [-95, 60, 229, 321], [-95, 220, 229, 321], [100, 120, -150, 200], [308, 88, -42, 260], [498, 26, 121, 284], [300, 6, 70, 284], [140, 3, 40, 270], [-400, 44, 150, 250], [-923, 44, 190, 126]];

// vorher = Drohnen, die vor dem Lauf gewählt werden (wie im Menü), warte = Pause danach in ms, umschalten = { bei: Bild, art } Ansicht mitten im Flug wechseln
function messen({ route, art, N, profil, vorher = [], warte = 0, umschalten = null }) {
  return new Promise(ok => {
    const { drohne: L1, ansicht: A, kamera, karte, einstellungen: E1 } = flugTest, welt = karte().terrain, t = [], d = [], spitzen = [];
    const e = document.querySelector('#profile'); for (const pr of [...vorher, profil]) { e.value = pr; e.onchange(); } flugTest.neuZeichnen();
    let i = 0, vor = 0, letzt = null, jetzt_ = art, nachUm = [];
    const bild = () => {
      const jetzt = performance.now(); if (i > 0) { const ms = jetzt - vor; t.push(ms); if (ms > 50) spitzen.push([i, Math.round(ms)]); if (umschalten && i > umschalten.bei && i <= umschalten.bei + 30) nachUm.push(ms); } vor = jetzt;
      if (i++ >= N) {
        A.zeigen(false); const s = t.slice(30).sort((a, b) => a - b), q = x => +s[Math.floor(s.length * x)].toFixed(2), g = checkFlight().grafik, r = x => +x.toFixed(1);
        return ok({ art: umschalten ? art + '→' + umschalten.art : art, bilder: t.length, erste30MaxMs: r(Math.max(...t.slice(0, 30))), ersteMs: r(t[0]), mittelMs: +(s.reduce((a, b) => a + b) / s.length).toFixed(2), p50: q(.5), p95: q(.95), p99: q(.99), max: r(Math.max(...t)),
          spitzen, nachUmschaltenMaxMs: umschalten ? r(Math.max(...nachUm)) : undefined, maxAufrufe: Math.max(...d.map(a => a[0])), maxDreiecke: Math.max(...d.map(a => a[1])), texturMB: g.texturMB, programme: g.programme, leinwand: g.leinwand, vorrat: A.vorratJetzt() });
      }
      if (umschalten && i === umschalten.bei) { jetzt_ = umschalten.art; letzt = null; }
      const f = i / N * (route.length - 1) * .9999, k = Math.floor(f), u = f - k, a = route[k], z = route[k + 1], m = (x, y) => x + (y - x) * u, kurs = m(a[3], a[3] + ((z[3] - a[3] + 540) % 360 - 180));
      const P = [m(a[0], z[0]), m(a[1], z[1]), m(a[2], z[2])], w = kurs * Math.PI / 180;
      L1.p.set(...P); L1.q.setFromAxisAngle({ x: 0, y: 1, z: 0, isVector3: true }, -w); L1.v.set(Math.sin(w) * 18, 0, -Math.cos(w) * 18); L1.w.set(0, 0, 0); L1.motors.fill(.55); L1.normal.set(0, 1, 0).applyQuaternion(L1.q);
      if (jetzt_ === 'fpv') { A.zeigen(false); kamera.position.copy(L1.p); kamera.quaternion.copy(L1.q); kamera.fov = 2 * Math.atan(Math.tan(E1.fov * Math.PI / 360) / kamera.aspect) * 180 / Math.PI; kamera.updateProjectionMatrix(); }
      else { if (letzt === null) { A.zeigen(true); A.neu(L1, welt, true); } A.folgen(kamera, L1, welt, 1 / 60, jetzt_); A.bewegen(L1, welt, 1 / 60, kamera); if (letzt === null && jetzt_ !== 'sicht') { kamera.fov = A.sichtfeld(kamera.aspect); kamera.updateProjectionMatrix(); } }
      letzt = P; flugTest.neuZeichnen(); const g = checkFlight().grafik; d.push([g.aufrufe || 0, g.dreiecke || 0]);
      requestAnimationFrame(bild);
    };
    setTimeout(() => { vor = performance.now(); requestAnimationFrame(bild); }, warte);
  });
}

(async () => {
  const s = await server(path.join(__dirname, '../site')), fehler = new Set(); let schlecht = 0;
  try {
    for (const karte of karten) {
      // je Karte ein frischer Browser: nach dem Schließen einer Berlin-Seite stürzte Chrome beim nächsten Kontext ab
      const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
      const c = await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: dichte, hasTouch: true, isMobile: true }), p = await c.newPage();
      p.on('console', m => ['error', 'warning'].includes(m.type()) && !/GPU stall|GL_CLOSE_PATH|Automatic fallback/.test(m.text()) && fehler.add(m.text().slice(0, 300))); p.on('pageerror', e => fehler.add('PAGEERR ' + e.message));
      await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=${karte}&test&fest`);
      await p.waitForFunction(() => window.checkFlight && document.querySelector('#loading').hidden, null, { timeout: 180000 });
      // Teufelsberg: Runde um die Station in 12 m über dem Gelände, Kurs entlang der Runde
      const route = karte === 'berlin' ? BERLIN : await p.evaluate(() => { const w = flugTest.karte().terrain, r = []; for (let i = 0; i <= 12; i++) { const a = i / 12 * 2 * Math.PI, x = Math.cos(a) * 95, z = Math.sin(a) * 95; r.push([x, w.height(x, z) + 12, z, (Math.atan2(-Math.sin(a), Math.cos(a)) * 180 / Math.PI + 360) % 360]); } return r; });
      const LAEUFE = [
        { art: 'verfolger', profil: 'acro', warte: 1000 },                        // wie im Menü gewählt und gestartet
        { art: 'fpv', profil: 'acro' },
        { art: 'sicht', profil: 'acro', vorher: ['whoop'] },                      // Wechsel unmittelbar vor dem Sichtflug (früher 0,5 s Hänger)
        { art: 'sicht', profil: 'whoop' },
        { art: 'verfolger', profil: 'longrange' },                                // neues Modell ohne Pause
        { art: 'fpv', profil: 'acro', umschalten: { bei: 300, art: 'verfolger' } } // mitten im Flug umschalten
      ];
      for (const l of LAEUFE) {
        const w = await p.evaluate(messen, { route, N: 900, ...l });
        console.log('TEMPO', karte, l.profil, JSON.stringify(w));
        if (w.spitzen.length) { schlecht++; console.log('FEHLER Hänger über 50 ms', karte, w.art, l.profil, JSON.stringify(w.spitzen)); }
      }
      await b.close();
    }
    console.log('KONSOLE', [...fehler]); if (fehler.size) { schlecht++; console.log('FEHLER Meldungen in der Konsole'); }
  } finally { s.close(); }
  console.log(schlecht ? `${schlecht} FEHLER` : 'ALLES OK'); process.exitCode = schlecht ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
