// Prüft das Verhalten der Berlin-Karte: Kollision im echten Flug, Schalter für Schatten und geplante Türme, automatische Auflösung.
const path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
(async () => {
  const s = await server(path.join(__dirname, '../site')), b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] }); let schlecht = 0;
  const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
  try {
    const p = await (await b.newContext({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 2 })).newPage(), fehler = [];
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text()));
    await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test`); await p.waitForFunction(() => window.checkFlight, null, { timeout: 120000 });
    const T = await p.evaluate(() => { checkFlight(); const h = (x, y, z) => { const t = berlinKarte.terrain.hit(x, y, z); return t ? (t.name ?? t.kind ?? true) : null; }; return { turm: h(-175, 100, 131), uhr: h(88.65, 4.5, 93.3), uhrDaneben: h(88.65, 4.5, 99), platz: h(60, 20, 45), himmel: h(0, 420, 0) }; });
    pruefe('Trefferabfrage', T.turm && T.uhr && !T.uhrDaneben && !T.platz && !T.himmel, T);
    const K = await p.evaluate(() => { const h = (x, y, z) => !!berlinKarte.terrain.hit(x, y, z); return { drin: [h(-738.5, 60, 318.3), h(-747, 54, 362), h(-767.2, 56, 579.3), h(-67.7, 50, 604.4), h(-336, 70, 573), h(-1312, 55, 1030)], daneben: [h(-713, 60, 318.3), h(-67.7, 50, 618), h(-336, 75, 578), h(-738.5, 110, 318.3)] }; });
    pruefe('Kuppeln und Turmspitzen', K.drin.every(Boolean) && !K.daneben.some(Boolean), K);
    // Bahnviadukt: auf allen Gleisen frei, auch durch die Hallen Alexanderplatz, Hackescher Markt und Jannowitzbrücke. Hallenwand und Unterbau halten
    const G = await p.evaluate(async () => {
      const { bahn } = await (await fetch('./assets/objekte/gleise.json')).json(), h = (x, y, z, r = .35) => berlinKarte.terrain.hit(x, y, z, r); let punkte = 0, zug = 0; const zu = [];
      for (const k of bahn) for (const [x, z] of k) if (Math.abs(x) < 1440 && z > -632 && z < 1188) { punkte++; const t = h(x, 10.4, z); if (t && t !== 'S-Bahn') zu.push([Math.round(x), Math.round(z), t]); if (t === 'S-Bahn') zug++; }
      return { punkte, zug, versperrt: zu.length, orte: zu.filter((_, i) => i % Math.ceil(zu.length / 8 || 1) === 0), unterbau: !!h(-59, 5, 50, .1), dach: Array.from({ length: 40 }, (_, i) => 18 + i * .25).some(y => h(-59, y, 50, .1)), seitenwand: Array.from({ length: 60 }, (_, i) => i * .5).some(t => h(-59 + t * .74, 11, 50 - t * .67, .1)) };
    });
    pruefe('Gleise durchgehend befliegbar, S-Bahn-Züge sind fest', G.versperrt === 0 && G.zug > 20 && G.unterbau && G.dach && G.seitenwand, G);
    const schalte = (id, an) => p.evaluate(([id, an]) => { const e = document.querySelector(id); e.checked = an; e.onchange({ target: e }); }, [id, an]), zahl = async () => { await p.evaluate(() => kameraTest([0, 120, -300], [60, 30, 30], 57)); await p.waitForTimeout(400); return p.evaluate(() => checkFlight().grafik); };
    const a = await zahl(); await schalte('#skyline', true); const c = await zahl(); await schalte('#skyline', false); const d = await zahl(); pruefe('Geplante Türme an und aus', c.dreiecke !== a.dreiecke && d.dreiecke === a.dreiecke, [a.dreiecke, c.dreiecke, d.dreiecke]);
    // Schatten: so umschalten wie das Einstellungsfenster, also mit dessen Schließen-Ereignis
    const bild = async (o, l, n) => { await p.evaluate(([o, l, n]) => kameraTest(o, l, 57, n), [o, l, n]); await p.waitForTimeout(350); return PNG.sync.read(await p.screenshot()).data; };
    const anders = (x, y, ab) => { let n = 0; for (let i = 0; i < x.length; i += 4) if (Math.max(Math.abs(x[i] - y[i]), Math.abs(x[i + 1] - y[i + 1]), Math.abs(x[i + 2] - y[i + 2])) > ab) n++; return +(n / x.length * 400).toFixed(2); };
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
    const schatten = async an => { await schalte('#shadow', an); await p.evaluate(() => document.querySelector('#dialog').onclose()); }, O = [140, 25, 60], L = [60, 0, 20];
    const s1 = await bild(O, L); await schatten(false); const s2 = await bild(O, L), z1 = await p.evaluate(() => checkFlight().grafik.schattenBilder); await bild([-400, 90, 200], [0, 0, 0]); const z2 = await p.evaluate(() => checkFlight().grafik.schattenBilder); await schatten(true); const s3 = await bild(O, L);
    pruefe('Schatten aus und wieder an', anders(s1, s2, 12) > .5 && anders(s1, s3, 2) < .05 && z1 === z2, { ausAnders: anders(s1, s2, 12) + ' %', wiederAnAnders: anders(s1, s3, 2) + ' %', schattenBilderBeiAus: z2 - z1 });
    // Flimmern: near .2 gegen near 2 (zehnfach genauere Tiefe). Gleiche Bilder heißt, es kämpfen keine Flächen um denselben Punkt.
    const flimmer = {}; for (const [n, o, l] of [['hochhaeuser', [308, 88, -42], [60, 40, 20]], ['turm', [-95, 220, 229], [-600, 0, -300]], ['allee', [498, 26, 121], [300, 10, 70]], ['museumsinsel', [-923, 44, 190], [-700, 5, 300]], ['platz', [115, 43, 30], [67, 36, 17]]]) flimmer[n] = anders(await bild(o, l, .2), await bild(o, l, 2), 24);
    const gegen = anders(await bild([308, 88, -42], [60, 40, 20], .0004), await bild([308, 88, -42], [60, 40, 20], 2), 24); await p.evaluate(() => kameraTest([0, 50, 0], [0, 40, 50], 57, .2));
    pruefe('Flimmern je Blickpunkt in % der Pixel (Gegenprobe mit absichtlich schlechter Tiefe muss ausschlagen)', Math.max(...Object.values(flimmer)) < .3 && gegen > 1, { ...flimmer, gegenprobe: gegen });
    // Automatische Auflösung an vier gedachten Geräten. Bildzeit rastet auf 60 Hz ein.
    const regler = await p.evaluate(() => { const A = berlinKarte.mass.constructor, hz = t => Math.max(1, Math.ceil(t / 16.67 - .05)) * 16.67, lauf = f => { const m = new A(), w = []; let spaet = 0; const N = 45 * 260; for (let i = 0; i < N; i++) { const t = f(m.stufe, i); if (t > 20 && i > 900) spaet++; if (m.messen(t + (i * 7 % 5) * .1)) w.push(+m.stufe.toFixed(2)); } return { ende: +m.stufe.toFixed(2), wechsel: w.length, kleinste: Math.min(.86, ...w), zuSpaet: +(spaet / N * 100).toFixed(1) + ' %' }; };
      return { schnell: lauf(() => 16.67), knapp: lauf(s => hz(21 * s * s)), langsam: lauf(s => hz(34 * s * s)), stromsparen: lauf(() => 33.3), wechselhaft: lauf((s, i) => hz((i % 2700 < 900 ? 26 : 15) * s * s)) }; });
    pruefe('Automatische Auflösung', regler.schnell.ende === 1 && regler.knapp.ende < .92 && regler.knapp.ende > .7 && parseFloat(regler.knapp.zuSpaet) < 3 && regler.langsam.ende < .73 && regler.stromsparen.ende > .6, regler);
    // Flug: geradeaus und sinken, bis etwas im Weg ist
    await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1500, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await p.waitForTimeout(300); await p.evaluate(() => document.querySelector('#start').click()); await p.waitForTimeout(3000);
    const bahn = []; for (const [k, w] of [[2, 1684], [2, 364], [0, 1684], [1, 1684], [3, 1684]]) { const v = await p.evaluate(() => checkFlight().position); await p.evaluate(([k, w]) => { __s = [1024, 1024, 1024, 1024, 1024]; __s[k] = w; }, [k, w]); await p.waitForTimeout(1200); const n = await p.evaluate(() => checkFlight().position); bahn.push(k + ':' + w + ' -> ' + n.map((x, i) => (x - v[i]).toFixed(1)).join(',')); }
    console.log('Steuerung', bahn);
    await p.evaluate(() => { const t = setInterval(() => { const q = checkFlight(); if (q.mode !== 'fly') return clearInterval(t); __letzte = q.position; }, 30); __s = [1024, 1684, 1024, 1024, 1024]; __s[3] = 1684; }); await p.waitForTimeout(500);
    const ende = await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 40000 }).then(() => true, () => false);
    console.log('Ende', JSON.stringify(await p.evaluate(() => ({ m: checkFlight().mode, l: window.__letzte, g: document.querySelector('#reason').textContent })))); pruefe('Aufprall beendet den Flug', ende);
    const f = await p.evaluate(() => checkFlight().grafik); pruefe('FPS gemessen', f.fps > 0, { fps: f.fps, bildzeitMs: f.bildzeitMs, stufe: f.stufe });
    pruefe('Keine Fehler', !fehler.length, fehler);
  } finally { await b.close(); s.close(); }
  process.exitCode = schlecht ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
