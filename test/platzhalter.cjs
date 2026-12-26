// Lädt Berlin mit fehlenden oder beschädigten Dateien. Die Karte muss trotzdem starten, mit Boden, Häusern und Kollision, und das
// Fehlende muss in checkFlight().grafik.platzhalter stehen. Danach der Ernstfall: Die Karte lässt sich gar nicht bauen oder es gibt
// keinen neuen Grafikkontext. Dann muss der Parcours kommen, mit Meldung und bedienbarem Menü, und der zweite Versuch muss klappen.
// node test/platzhalter.cjs [fall]   (kopiert site/ dafür in einen eigenen temporären Ordner)
const path = require('path'), fs = require('fs'), os = require('os'), zlib = require('zlib'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
// Fall: [zu löschende Dateien, was mindestens als Platzhalter gemeldet werden muss]
const faelle = {
  alles: [['.'], []], boden: [['boden'], ['boden']], gebaeude: [['gebaeude'], ['gebaeude.glb']], kollision: [['gebaeude/kollision.json'], ['kollision']], fassaden: [['fassaden'], ['fassaden']],
  ein_bild: [['fassaden/platte_farbe.bin', 'fassaden/platte_farbe.jpg'], ['fassaden/platte_farbe.jpg']], baeume: [['baeume'], ['baeume']], ohne_normalen: [['baeume/impostor_normal.webp'], ['baeume/impostor_normal.webp']],
  himmel: [['himmel'], ['himmel']], objekte: [['objekte'], ['objekte']], beschaedigt: [[], ['mitte']], kollision_falsch: [[], ['kollision']]
};
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'drift-')), quelle = path.join(__dirname, '../site'), nur = process.argv[2];
  let schlecht = 0; const melde = (gut, name, ...t) => { if (!gut) schlecht++; console.log(gut ? 'OK    ' : 'FEHLER', name, ...t); };
  try {
    for (const [name, [weg, soll]] of Object.entries(faelle)) {
      if (nur && nur !== name) continue;
      const site = path.join(tmp, name); fs.cpSync(quelle, site, { recursive: true, mode: fs.constants.COPYFILE_FICLONE });
      for (const w of weg) for (const e of ['', '.gz']) fs.rmSync(path.join(site, 'assets', w + e), { recursive: true, force: true });
      if (name === 'beschaedigt') for (const d of ['boden/nah.bin', 'boden/mitte.bin', 'fassaden/glas_farbe.bin', 'fassaden/stein_farbe.bin.gz', 'fassaden/glas_farbe.bin.gz']) { const f = path.join(site, 'assets', d); if (fs.existsSync(f)) fs.writeFileSync(f, 'kaputt'); }
      if (name === 'kollision_falsch') for (const [d, t] of [['kollision.json', b => b], ['kollision.json.gz', zlib.gzipSync]]) { const f = path.join(site, 'assets/gebaeude', d); if (fs.existsSync(f)) fs.writeFileSync(f, t(Buffer.from('{"fehler":"keine Liste"}'))); }
      // Je Fall ein frischer Browser: Chrome ohne Bildschirm stürzt beim Schließen einzelner Fenster ab
      const b = await start(), s = await server(site), c = await b.newContext({ viewport: { width: 852, height: 393 } }), p = await c.newPage(), fehler = [];
      p.on('pageerror', e => fehler.push(e.message.slice(0, 200)));
      await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test&fest`);
      const da = await p.waitForFunction(() => window.checkFlight && window.kameraTest && checkFlight().grafik?.neu, null, { timeout: 60000 }).then(() => true, () => false);
      const w = da && await p.evaluate(() => new Promise(ok => { kameraTest([115, 43, 30], [67, 36, 17], 57); setTimeout(() => { const g = checkFlight().grafik, h = (x, y, z) => !!berlinKarte.terrain.hit(x, y, z); ok({ platzhalter: g.platzhalter, dreiecke: g.dreiecke, turm: h(-175, 100, 131), haus: h(-745, 20, 324) }); }, 700); }));
      const gemeldet = da && soll.every(t => w.platzhalter.some(q => q.includes(t)));
      melde(da && w.turm && w.haus && w.dreiecke > 1e5 && gemeldet && !fehler.length, name, JSON.stringify(da ? { ...w, platzhalter: w.platzhalter.length > 9 ? w.platzhalter.length + ' Stück' : w.platzhalter } : w), gemeldet ? '' : 'nicht gemeldet: ' + soll, fehler.join(' | '));
      await b.close(); s.close(); fs.rmSync(site, { recursive: true, force: true });
    }
    // Ernstfall: start = schon beim Öffnen, wechsel = aus dem Parcours heraus
    for (const [name, karte, sperre] of [['bauen_scheitert_start', 'berlin', 'bau'], ['bauen_scheitert_wechsel', 'parcours', 'bau'], ['kein_kontext_start', 'berlin', 'kontext'], ['kein_kontext_wechsel', 'parcours', 'kontext']]) {
      if (nur && nur !== name) continue;
      const b = await start(), s = await server(quelle), p = await (await b.newContext({ viewport: { width: 852, height: 393 } })).newPage(), fehler = [];
      p.on('pageerror', e => fehler.push(e.message.slice(0, 200)));
      // bau: ein Schritt ohne Platzhalter wirft (das Zurücklesen am Ende). kontext: die nächste Zeichenfläche bekommt kein WebGL
      await p.addInitScript(([sperre, sofort]) => {
        window.__sperre = sofort ? sperre : null; const hole = HTMLCanvasElement.prototype.getContext, lies = WebGL2RenderingContext.prototype.readPixels;
        HTMLCanvasElement.prototype.getContext = function (art, ...r) { if (window.__sperre === 'kontext' && art === 'webgl2') { window.__sperre = null; return null; } return hole.call(this, art, ...r); };
        WebGL2RenderingContext.prototype.readPixels = function (...a) { if (window.__sperre === 'bau' && a[2] === 1 && a[3] === 1) { window.__sperre = null; throw Error('Absicht: Bau bricht ab'); } return lies.apply(this, a); };
      }, [sperre, karte === 'berlin']);
      await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=${karte}&test&fest`); await p.waitForFunction(() => window.checkFlight, null, { timeout: 60000 });
      const berlin = () => p.evaluate(() => document.querySelector('#spots [data-id="3"]').click()), lage = () => p.evaluate(() => { const g = checkFlight(), an = q => { const e = document.querySelector(q); return !!e && !e.hidden; }; return { karte: g.place, neu: !!g.grafik?.neu, menue: an('#menu'), laden: an('#loading'), meldung: an('#hinweis') && document.querySelector('#hinweis').textContent }; });
      if (karte !== 'berlin') { await p.evaluate(a => { window.__sperre = a; }, sperre); await berlin(); await p.waitForFunction(() => { const e = document.querySelector('#hinweis'); return e && !e.hidden; }, null, { timeout: 60000 }).catch(() => {}); }
      await p.waitForTimeout(300); const nach = await lage(), gefangen = nach.karte === 4 && !nach.neu && nach.menue && !nach.laden && /Berlin/.test(nach.meldung);
      await berlin(); const zweiter = await p.waitForFunction(() => checkFlight().grafik?.neu && checkFlight().grafik.dreiecke > 1e5, null, { timeout: 60000 }).then(() => true, () => false); await p.waitForTimeout(300); const ende = await lage();
      melde(gefangen && zweiter && ende.menue && !ende.laden && !fehler.length, name, JSON.stringify({ nach, zweiterVersuch: zweiter, ende }), fehler.join(' | '));
      await b.close(); s.close();
    }
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
  process.exit(schlecht ? 1 : 0);
})();
