// Paria Canyon (Kartenplatz 6, Probe 26.12.2026): Dateien, Menü, Laden, Platzhalter, Startpunkte, Budget, Durchflug des Buckskin-Slots, Kartenrand, Landen, Messung an den Starts, Bildrate.
// node test/paria.cjs [--site=<ordner>] [--assets=<assets/paria>] [--slot=<slot.json>] [--nur=dateien,menue,startpunkte_frei,…] [--bilder]   (Mac mini über ~/drift/sperre.sh; Bilder nach test/bilder/paria)
// Jeder Fall druckt OK, FEHLER oder OFFEN (Daten fehlen, Fall nicht prüfbar). Rückgabe 1 bei einem FEHLER oder OFFEN: Seit der Lieferung (26.12.2026) heißt OFFEN,
// dass im Bau etwas fehlt (Gelände, Bilder), also ein kaputter Bau. Muster: test/cinque.cjs und test/duisburg.cjs.
// Der Fall „dateien“ braucht keinen Browser (assets/paria/ und der Bau in <site>/assets). Gelände ohne Browser: test/gelaende_paria.cjs.
// Mittellinien und Starts: daten/paria/RAHMEN.json (x = E − 423000, z = 4095400 − N, y = H − 1248; Station s: 0 = Mündung, flussauf negativ). Achse des ausgeräumten Slots:
// slot.json des Bausteins Gelände (daten/paria/gelaende_slot.py; gesucht in daten/paria/, dann ~/drift/roh/paria/gelaende/), sonst die Mittellinie
const fs = require('fs'), path = require('path'), crypto = require('crypto'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(','), ablage = path.join(wurzel, 'test/bilder/paria');
const ASSETS = path.resolve(arg('assets') ?? path.join(wurzel, 'assets/paria'));
const mitBildern = process.argv.includes('--bilder');
const B = 1280, H = 720, ergebnis = [];
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(22)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 1200)); };
const will = f => !nur || nur.includes(f);
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
function modul(datei) {
  const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const beschr = modul('src/karten/paria.js').default, rahmen = (f => fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null)(path.join(wurzel, 'daten/paria/RAHMEN.json'));
// Mittellinie [x, z, s] alle 2 m (RAHMEN.json „mittellinien“, auf die Sohle gelegt)
const linie = name => { const m = rahmen?.mittellinien?.[name], i = rahmen?.mittellinien_info; if (!m || !i) return null; return m.map(([x, z], k) => [x, z, i.station0_m[name] + i.schritt_m * k]); };
const slotDatei = arg('slot') ? path.resolve(arg('slot')) : [path.join(wurzel, 'daten/paria/slot.json'), path.join(require('os').homedir(), 'drift/roh/paria/gelaende/slot.json')].find(f => fs.existsSync(f));
const slot = slotDatei ? JSON.parse(fs.readFileSync(slotDatei, 'utf8')) : null;
// Achse des Buckskin [x, z, s] je 2 m: aus slot.json (in den Brücken des Höhenmodells geglättet, dort liegt der ausgeräumte Grund bis 3,6 m neben der Mittellinie), sonst aus RAHMEN.json
const buckskin = () => slot?.achse?.length ? slot.achse.map(a => [a[0], a[1], a[2]]) : linie('buckskin'), achseVon = slot?.achse?.length ? 'slot.json' : 'RAHMEN.json';
const anStation = (L, s) => L.reduce((a, p) => Math.abs(p[2] - s) < Math.abs(a[2] - s) ? p : a);
// Ohne Gebäude, Bäume und Fernsicht (Probe): genau diese Platzhalter. Alles andere ist eine fehlende Lieferung (OFFEN) oder ein Fehler
const ERWARTET = ['paria/gebaeude/gebaeude.glb', 'paria/gebaeude/kollision.json', 'paria/baeume.json', 'paria/fern/fern.json', 'paria/fern/umland.glb', 'paria/fern/nah.glb', 'paria/fern/skyline.glb'];
const lieferung = n => /^(paria\/|boden\/|(boden|karte)\.json$|hoehe\.bin$|sonne$)/.test(n) && !ERWARTET.includes(n);

async function seite(b, port, query, fehler) {
  const p = await (await b.newContext({ viewport: { width: B, height: H }, deviceScaleFactor: 1 })).newPage();
  p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
  await p.goto(`http://127.0.0.1:${port}/index.html?${query}`);
  await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'paria', null, { timeout: 240000 });
  return p;
}
const bild = async (p, name) => { const png = await p.screenshot(); if (mitBildern) { fs.mkdirSync(ablage, { recursive: true }); fs.writeFileSync(path.join(ablage, name + '.png'), png); } return PNG.sync.read(png); };
const warte = (p, ms = 300) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))))).then(() => p.waitForTimeout(ms));

// ---------------------------------------------------------------- dateien: Kartendateien vorhanden und im Format (ohne Browser)
// karte.json, boden/boden.json, boden/gelaende.json, boden/hoehe.bin (zwei HOEH-Blöcke laut Beschreibung), Bilder als JPG und ASTC (Kopf ASTM, Länge, SHA-1 des JPG am Ende),
// dazu der Bau: jede Datei aus assets/paria/ steht in <site>/assets/inhalt.json (gepackt oder gezippt), keine veraltete .bin
function dateienPruefen() {
  const fehlt = [], falsch = [], gut = [], d = n => path.join(ASSETS, n), da = n => fs.existsSync(d(n));
  const json = n => { if (!da(n)) { fehlt.push(n); return null; } try { const j = JSON.parse(fs.readFileSync(d(n), 'utf8')); gut.push(n); return j; } catch (e) { falsch.push(n + ': ' + e.message.slice(0, 80)); return null; } };
  const gleich = (a, c) => !!a && ['x0', 'x1', 'z0', 'z1'].every(k => Math.abs(a[k] - c[k]) < 1e-6);
  const k = json('karte.json');
  if (k) {
    if (!(k.decke > 470)) falsch.push(`karte.json: decke ${k.decke} (höchster Punkt im Kartengebiet y 470)`);
    for (const n of ['rechteck', 'raster', 'fein']) if (k[n] && !gleich(k[n], beschr[n])) falsch.push(`karte.json: ${n} ${JSON.stringify(k[n])} ≠ Beschreibung ${JSON.stringify(beschr[n])}`);
    const bezug = k.bezug_nhn ?? k.bezug_h; if (bezug != null && bezug !== beschr.bezugNhn) falsch.push(`karte.json: Bezug ${bezug} ≠ ${beschr.bezugNhn}`);
  }
  const bj = json('boden/boden.json');
  if (bj) {
    // fein und karte liegen genau über Fein- und Rasterbereich (boden_bild.py); die Maske legt das Spiel immer über den Rasterbereich, ihr Eintrag zählt nicht
    for (const [n, r] of [['fein', beschr.fein], ['karte', beschr.raster]]) {
      const e = bj[n]; if (!e) { falsch.push('boden.json: ' + n + ' fehlt'); continue; }
      if (!gleich(e, r)) falsch.push(`boden.json: ${n} ${JSON.stringify([e.x0, e.x1, e.z0, e.z1])} ≠ ${JSON.stringify([r.x0, r.x1, r.z0, r.z1])}`);
      if (!e.datei || !['', '.bin'].some(x => da('boden/' + e.datei.replace(/^.*\//, '').replace(/\.\w+$/, x || '.jpg')))) falsch.push(`boden.json: ${n}.datei ${e.datei} nicht in boden/`);
    }
    const so = bj.sonne; if (!(so?.azimut >= 0 && so.azimut < 360 && so.hoehe > 5 && so.hoehe < 90)) falsch.push('boden.json: sonne ' + JSON.stringify(so));
  }
  const gj = json('boden/gelaende.json'); if (gj && !Array.isArray(gj.wasser)) falsch.push('gelaende.json: wasser ist keine Liste');
  // hoehe.bin: zwei Blöcke hintereinander, Kopf je 32 B („HOEH“, Breite, Höhe, x0, z0, Schritt, Versatz, Skala)
  if (!da('boden/hoehe.bin')) fehlt.push('boden/hoehe.bin');
  else {
    const roh = fs.readFileSync(d('boden/hoehe.bin')), soll = [[(beschr.raster.x1 - beschr.raster.x0) / 2 + 1, (beschr.raster.z1 - beschr.raster.z0) / 2 + 1, beschr.raster.x0, beschr.raster.z0, 2], [beschr.fein.x1 - beschr.fein.x0 + 1, beschr.fein.z1 - beschr.fein.z0 + 1, beschr.fein.x0, beschr.fein.z0, 1]];
    let ab = 0; const koepfe = [];
    while (ab + 32 <= roh.length && roh.toString('latin1', ab, ab + 4) === 'HOEH') { const b = roh.readUInt32LE(ab + 4), h = roh.readUInt32LE(ab + 8); koepfe.push([b, h, roh.readFloatLE(ab + 12), roh.readFloatLE(ab + 16), roh.readFloatLE(ab + 20), +roh.readFloatLE(ab + 24).toFixed(4), +roh.readFloatLE(ab + 28).toFixed(5)]); ab += 32 + b * h * 2; }
    if (koepfe.length !== 2 || ab !== roh.length || !soll.every((s, i) => s.every((v, j) => koepfe[i]?.[j] === v))) falsch.push(`hoehe.bin: ${koepfe.length} Blöcke ${JSON.stringify(koepfe)}, ${roh.length} B (Soll ${JSON.stringify(soll)}, ${soll.reduce((a, s) => a + 32 + s[0] * s[1] * 2, 0)} B)`);
    else gut.push(`hoehe.bin ${(roh.length / 1048576).toFixed(1)} MB`);
  }
  // Bilder: JPG und/oder ASTC. ASTC: 5 × UInt32 (ASTM, Block, Breite, Höhe, Stufen), Stufen bis 1 × 1, am Ende SHA-1 des JPG
  for (const n of ['fein', 'karte', 'maske', 'felswand', 'waldboden_farbe']) {
    const jpg = 'boden/' + n + '.jpg', bin = 'boden/' + n + '.bin';
    if (!da(jpg) && !da(bin)) { fehlt.push('boden/' + n + '.(jpg|bin)'); continue; }
    if (da(bin)) {
      const r = fs.readFileSync(d(bin)), [kennung, block, b, h, stufen] = [0, 4, 8, 12, 16].map(o => r.readUInt32LE(o));
      let l = 20, w = b, v = h; for (let i = 0; i < stufen; i++) { l += Math.ceil(w / block) * Math.ceil(v / block) * 16; w = Math.max(1, w >> 1); v = Math.max(1, v >> 1); }
      const voll = Math.floor(Math.log2(Math.max(b, h))) + 1, sha = da(jpg) ? r.subarray(-20).equals(crypto.createHash('sha1').update(fs.readFileSync(d(jpg))).digest()) : null;
      if (kennung !== 0x4d545341 || ![4, 8].includes(block) || stufen !== voll || r.length !== l + 20 || sha === false) falsch.push(`${bin}: Kennung ${kennung.toString(16)}, Block ${block}, ${b} × ${h}, ${stufen} Stufen (Soll ${voll}), ${r.length} B (Soll ${l + 20}), SHA-1 ${sha === null ? 'ohne JPG' : sha ? 'passt' : 'VERALTET'}`);
      else gut.push(`${n}.bin ${b} × ${h}`);
    }
  }
  // Bau: Dateien aus assets/paria/ im Inhalt der Seite (iPhone-Bau lässt JPG-Zwillinge weg, große Dateien liegen als .gz)
  const ip = path.join(site, 'assets/inhalt.json'), inhalt = fs.existsSync(ip) ? JSON.parse(fs.readFileSync(ip, 'utf8')) : null, imBau = [];
  if (inhalt && fs.existsSync(ASSETS)) {
    const alle = (o, v = '') => fs.readdirSync(o, { withFileTypes: true }).flatMap(e => e.isDirectory() ? alle(path.join(o, e.name), v + e.name + '/') : [v + e.name]);
    for (const f of alle(ASSETS).filter(f => /\.(jpg|png|json|bin|glb)$/.test(f))) {
      const n = 'paria/' + f, drin = n in inhalt || n + '.gz' in inhalt, zwilling = f.endsWith('.jpg') && [n.replace(/jpg$/, 'bin'), n.replace(/jpg$/, 'bin') + '.gz'].some(x => x in inhalt);
      if (!drin && !zwilling) imBau.push(n);
    }
    if (imBau.length) falsch.push('nicht im Bau (veraltet oder Bau zu alt): ' + imBau.join(', '));
  }
  const zustand = falsch.length ? 'FEHLER' : fehlt.length ? 'OFFEN' : 'OK';
  melde('dateien', zustand, `${gut.length} Dateien im Format (${gut.join(', ')})${fehlt.length ? `, fehlen: ${fehlt.join(', ')}` : ''}${inhalt ? '' : ', kein Bau in ' + site}`, falsch.length ? falsch : undefined);
}

(async () => {
  if (will('dateien')) dateienPruefen();
  if (nur && nur.every(f => f === 'dateien')) process.exit(ergebnis.some(e => e[1] !== 'OK') ? 1 : 0);
  const s = await server(site), port = s.address().port, b = await start();
  try {
    // ---------------------------------------------------------------- menue: Knopf 6 „Paria“ sichtbar, ?map=paria → Platz 6, Titel, Fußzeile mit den Quellen, Startliste mit dem
    // Mündungskessel vorn (gewählt, Menübild von dort), Zähler im Menü, Taste 7 aus dem Parcours, grafik=alt bleibt die neue Karte
    const ersterStart = () => { const e = karte.starts[0], k = flugTest.kamera.position; return { label: e?.label, ueberGrund: e && +(e.start[1] - karte.terrain.height(e.start[0], e.start[2])).toFixed(2), gewaehlt: document.querySelector('#launch').selectedOptions[0]?.textContent, menuebild: !!e && Math.hypot(k.x - e.start[0], k.y - e.start[1], k.z - e.start[2]) < 8 }; };
    const kessel = e => !!e && e.label === 'Mündungskessel' && e.gewaehlt === 'Mündungskessel' && Math.abs(e.ueberGrund - 1.5) < .3 && e.menuebild;
    if (will('menue')) {
      const b1 = await start(), f1 = [], p = await seite(b1, port, 'map=paria&test&fest', f1);
      const m = await p.evaluate(() => {
        const k = document.querySelector('#spots [data-id="6"]'), sichtbar = [...document.querySelectorAll('#spots button:not([hidden])')];
        return { platz: checkFlight().place, knopf: k?.textContent.trim(), sichtbar: !!k && !k.hidden && k.offsetParent !== null, gedrueckt: k?.getAttribute('aria-pressed'), titel: document.querySelector('#title')?.textContent,
          index: document.querySelector('#index')?.textContent, sollIndex: '0' + (sichtbar.findIndex(e => e.dataset.id === '6') + 1) + ' / 0' + sichtbar.length,
          fuss: document.querySelector('footer')?.textContent ?? '', fussSichtbar: !document.querySelector('footer')?.hidden, starts: [...document.querySelectorAll('#launch option')].map(o => o.textContent) };
      });
      const erster = await p.evaluate(ersterStart);
      await b1.close();
      const b2 = await start(), f2 = [], p2 = await (await b2.newContext({ viewport: { width: B, height: H } })).newPage();
      p2.on('pageerror', e => f2.push(e.message));
      await p2.goto(`http://127.0.0.1:${port}/index.html?map=parcours&test&fest`); await p2.waitForFunction(() => window.checkFlight && checkFlight().place === 4, null, { timeout: 120000 });
      // Taste 7 gleich nach dem Laden: Der Wechsel tauscht den Renderer, während three das Drohnenmodell des Parcours noch übersetzt (compileAsync aus
      // src/ansicht.js). Bis zur Nachbesserung 26.12. warf das „Cannot read properties of undefined (reading 'isReady')“; seitdem wartet L9 in src/game.js darauf
      await p2.keyboard.press('Digit7'); const taste = await p2.waitForFunction(() => checkFlight().place === 6 && window.karte?.id === 'paria' && checkFlight().grafik?.neu, null, { timeout: 240000 }).then(() => true, () => false);
      const erster7 = taste ? await p2.evaluate(ersterStart) : null;
      await b2.close();
      const b3 = await start(), p3 = await seite(b3, port, 'map=paria&grafik=alt&test&fest', []), alt = await p3.evaluate(() => ({ platz: checkFlight().place, neu: checkFlight().grafik.neu })); await b3.close();
      const ok = m.platz === 6 && m.knopf === 'Paria' && m.sichtbar && m.gedrueckt === 'true' && m.titel === 'Paria Canyon' && m.index === m.sollIndex && /USGS/.test(m.fuss) && /NAIP/.test(m.fuss) && /OpenStreetMap/.test(m.fuss) && m.fussSichtbar
        && m.starts.length >= 3 && m.starts[0] === 'Mündungskessel' && kessel(erster) && taste && kessel(erster7) && !f1.length && !f2.length && alt.platz === 6 && alt.neu;
      melde('menue', ok ? 'OK' : 'FEHLER', `Knopf „${m.knopf}“ ${m.sichtbar ? 'sichtbar' : 'VERBORGEN'}, Platz ${m.platz}, Titel „${m.titel}“, Zähler ${m.index} (Soll ${m.sollIndex}), Fußzeile ${m.fussSichtbar ? 'sichtbar' : 'verborgen'}, `
        + `Startpunkte ${m.starts.join(' · ')}; erster Start ${kessel(erster) ? 'Mündungskessel (gewählt, 1,5 m über Grund, Menübild von dort)' : 'FALSCH ' + JSON.stringify(erster)}; Taste 7 aus dem Parcours → ${taste ? (kessel(erster7) ? 'Paria Canyon, Mündungskessel' : 'Paria Canyon, erster Start FALSCH') : 'NICHT geladen'}; grafik=alt → neu ${alt.neu}`, ok ? undefined : { m, erster, erster7, f1, f2, alt });
    }
    // ---------------------------------------------------------------- menue_schmal: Menü auf dem iPhone quer (852 × 393, iPhone 16) und klein (667 × 375): alle sieben Gebietsknöpfe ganz im
    // Bild, ohne Überlappung und ohne abgeschnittenen Text (mit --bilder als menue_<breite>.png)
    if (will('menue_schmal')) {
      const aus = [];
      for (const [w, h] of [[852, 393], [667, 375]]) {
        const bb = await start(), f = [], c = await bb.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: true, hasTouch: true }), q = await c.newPage();
        q.on('pageerror', e => f.push(e.message));
        await q.goto(`http://127.0.0.1:${port}/index.html?map=paria&test&fest`);
        await q.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'paria', null, { timeout: 240000 }); await q.waitForTimeout(400);
        const r = await q.evaluate(() => {
          const k = [...document.querySelectorAll('#spots button:not([hidden])')].filter(e => e.offsetParent !== null), R = k.map(e => e.getBoundingClientRect());
          const drin = R.every(r => r.left >= 0 && r.top >= 0 && r.right <= innerWidth + .5 && r.bottom <= innerHeight + .5), ueber = [];
          for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++) if (R[i].left < R[j].right - .5 && R[j].left < R[i].right - .5 && R[i].top < R[j].bottom - .5 && R[j].top < R[i].bottom - .5) ueber.push(k[i].textContent.trim() + '/' + k[j].textContent.trim());
          return { n: k.length, drin, ueber, abgeschnitten: k.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim()), zeilen: new Set(R.map(r => Math.round(r.top))).size, index: document.querySelector('#index')?.textContent };
        });
        if (mitBildern) { fs.mkdirSync(ablage, { recursive: true }); await q.screenshot({ path: path.join(ablage, `menue_${w}.png`) }); }
        await bb.close(); aus.push({ w, h, ...r, fehler: f.length });
      }
      const ok = aus.every(r => r.n === 7 && r.drin && !r.ueber.length && !r.abgeschnitten.length && !r.fehler);
      melde('menue_schmal', ok ? 'OK' : 'FEHLER', aus.map(r => `${r.w} × ${r.h}: ${r.n} Knöpfe ${r.drin ? 'ganz im Bild' : 'NICHT ganz im Bild'} in ${r.zeilen} Zeile(n), ${r.ueber.length ? 'überlappen: ' + r.ueber.join(', ') : 'ohne Überlappung'}${r.abgeschnitten.length ? ', abgeschnitten: ' + r.abgeschnitten.join(', ') : ''}, Zähler ${r.index}`).join(' · '));
    }
    const fehler = [], t0 = Date.now(), p = await seite(b, port, 'map=paria&test&fest', fehler), ladezeit = Date.now() - t0;
    const mitGelaende = await p.evaluate(() => !!karte.gelaende);
    if (will('laedt_ohne_fehler')) {
      const g = await p.evaluate(() => ({ ms: checkFlight().grafik.ladezeitMs, kacheln: karte.gelaende ? [karte.gelaende.kacheln.filter(Boolean).length, karte.gelaende.fein?.kacheln.filter(Boolean).length ?? 0] : null }));
      // Ohne Gelände oder ohne feinen Block ist der Bau kaputt (hoehe.bin fehlt oder hat nur einen Block), auch wenn die Konsole still bleibt
      melde('laedt_ohne_fehler', fehler.length || !g.kacheln || !g.kacheln[1] ? 'FEHLER' : 'OK', `Ladezeit ${(ladezeit / 1000).toFixed(1)} s (Karte ${g.ms} ms), ${fehler.length} Konsolenfehler, Gelände ${g.kacheln ? g.kacheln.join(' grobe + ') + ' feine Kacheln' : 'FEHLT (hoehe.bin)'}`, fehler.length ? fehler : undefined);
    }
    // ---------------------------------------------------------------- platzhalter: genau die sieben erwarteten (ohne Gebäude, Bäume, Fernsicht), kein Hinweis „Bilder fehlen“
    if (will('platzhalter')) {
      const r = await p.evaluate(() => ({ ph: checkFlight().grafik.platzhalter, hinweis: (e => e && !e.hidden ? e.textContent : '')(document.querySelector('#hinweis')) }));
      const mehr = r.ph.filter(n => !ERWARTET.includes(n)), weniger = ERWARTET.filter(n => !r.ph.includes(n));
      // OFFEN: nur Lieferungen fehlen (Gelände, Bilder, Sonne). FEHLER: ein unerwarteter Platzhalter, ein erwarteter fehlt (Datei neu dazugekommen: Test nachziehen) oder ein Hinweis ohne Grund
      const zustand = weniger.length || mehr.some(n => !lieferung(n)) ? 'FEHLER' : mehr.length ? 'OFFEN' : r.hinweis ? 'FEHLER' : 'OK';
      melde('platzhalter', zustand, `${r.ph.length} Platzhalter, davon ${r.ph.length - mehr.length} von ${ERWARTET.length} erwarteten${mehr.length ? `; zusätzlich ${mehr.join(', ')}` : ''}${weniger.length ? `; erwartet, aber geladen: ${weniger.join(', ')}` : ''}${r.hinweis ? `; Hinweis „${r.hinweis}“` : ''}`);
    }

    // ---------------------------------------------------------------- startpunkte_frei: kein Treffer, ≥ 0,3 m über dem Boden, > 30 m zum Kartenrand und zur Decke; Abstand zur Wand in 16 Richtungen
    // (erste Stelle, an der das Gelände unter dem Drohnenradius die Flughöhe minus 0,155 m erreicht; höchstens 60 m) mindestens 1 m, geradeaus in Kursrichtung mindestens 10 m frei
    if (will('startpunkte_frei')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain;
        return karte.starts.map(e => {
          const [x, y, z, kurs] = e.start; let boden = w.height(x, z);
          for (let h = y - .05; h > boden; h -= .02) if (w.hit(x, h, z, .05)) { boden = h; break; }
          const frei = (a, d) => w.height(x + Math.sin(a) * d, z - Math.cos(a) * d) < y - .155 && !w.hit(x + Math.sin(a) * d, y, z - Math.cos(a) * d, .155);
          const wand = Array.from({ length: 16 }, (_, i) => { const a = i * Math.PI / 8; let d = 0; while (d < 60 && frei(a, d)) d += .1; return +d.toFixed(1); });
          const a = kurs * Math.PI / 180; let voraus = 0; while (voraus < 60 && frei(a, voraus)) voraus += .1;
          return { label: e.label, ort: [+x.toFixed(1), +y.toFixed(2), +z.toFixed(1)], kurs, frei: !w.hit(x, y, z, .3), ueber: +(y - boden).toFixed(2), rand: Math.round(w.clearance({ x, y, z })), wand, naechste: Math.min(...wand), voraus: +voraus.toFixed(1) };
        });
      });
      const ok = r.length >= 3 && r.every(e => e.frei && e.ueber >= .3 && e.rand > 30 && e.naechste >= 1 && e.voraus >= 10);
      melde('startpunkte_frei', !mitGelaende ? 'OFFEN' : ok ? 'OK' : 'FEHLER', (mitGelaende ? '' : 'ohne Gelände (hoehe.bin fehlt): ') + r.map(e => `${e.label} (${e.ort}, Kurs ${e.kurs}) ${e.frei ? 'frei' : 'TREFFER'} ${e.ueber} m über Grund${e.rand > 30 ? '' : ' RAND ' + e.rand}, Wand ≥ ${e.naechste} m, voraus ${e.voraus >= 60 ? '≥ 60' : e.voraus} m`).join(' · '),
        ok ? undefined : r.map(e => [e.label, e.wand]));
    }

    // ---------------------------------------------------------------- dateien_im_budget: geladene Dateien gegen die Budgetregel aus tools/build.cjs (gezippt, Grenze 80 MB je Karte)
    if (will('dateien_im_budget')) {
      const geladen = await p.evaluate(() => checkFlight().grafik.dateien ?? []), inhalt = JSON.parse(fs.readFileSync(path.join(site, 'assets/inhalt.json'), 'utf8'));
      const regel = require('../tools/build.cjs').kartenRegeln()['Paria Canyon'], nichtGezaehlt = geladen.filter(f => !regel(f.replace(/\.gz$/, ''))), mb = geladen.reduce((a, f) => a + (inhalt[f] ?? 0), 0) / 1048576;
      const gezaehlt = Object.entries(inhalt).filter(([f]) => regel(f.replace(/\.gz$/, ''))), mbRegel = gezaehlt.reduce((a, [, n]) => a + n, 0) / 1048576, ungenutzt = gezaehlt.filter(([f]) => !geladen.includes(f)).map(([f]) => f);
      const groesste = gezaehlt.sort((a, c) => c[1] - a[1]).slice(0, 8).map(([f, n]) => f + ' ' + (n / 1048576).toFixed(1));
      melde('dateien_im_budget', !nichtGezaehlt.length && mbRegel <= 80 ? 'OK' : 'FEHLER', `${geladen.length} Dateien geladen, ${mb.toFixed(1)} MB; Budgetregel zählt ${mbRegel.toFixed(1)} MB (Grenze 80); geladen, aber nicht gezählt: ${nichtGezaehlt.length}; gezählt, nicht geladen: ${ungenutzt.length}`, { groesste, nichtGezaehlt, ungenutzt: ungenutzt.slice(0, 12) });
    }

    // ---------------------------------------------------------------- slot_frei: Durchflug des verbreiterten Buckskin-Slots auf der Achse, s −2000 … 0 (bis zur Mündung; bis zur
    // Nachbesserung 26.12. endete er bei s −40, die engste Stelle am Ausgang blieb ungeprüft), 4 m über der Sohle mit 15 m/s
    // (w8.check wie im Spiel, Schritte ≤ 0,5 m). Sohle je Punkt = tiefster Punkt quer ±1,5 m, Flughöhe über der unteren Hülle der Sohle (±50 m): Brücken im Höhenmodell heben
    // die Sohle an und sperren den Slot. Gesperrt = Gelände an der Linie mehr als 2 m über der Hülle; Spielraum = 2 m quer beidseits höchstens 3,5 m über der Hülle (Grenze 5 % der Punkte)
    if (will('slot_frei')) {
      const L = buckskin()?.filter(q => q[2] >= -2060 && q[2] <= 20);
      if (!L || !mitGelaende) melde('slot_frei', 'OFFEN', !L ? 'Achse des Buckskin fehlt (slot.json, daten/paria/RAHMEN.json)' : 'ohne Gelände (hoehe.bin fehlt) nicht prüfbar');
      else {
        const r = await p.evaluate(L => {
          const w = karte.terrain, g = karte.gelaende, V = karte.werkzeug.Vector3;
          const P = L.map(([x, z, s], k) => {
            const a = L[Math.max(0, k - 2)], c = L[Math.min(L.length - 1, k + 2)], l = Math.hypot(c[0] - a[0], c[1] - a[1]) || 1, nx = -(c[1] - a[1]) / l, nz = (c[0] - a[0]) / l;
            let best = [Infinity, x, z]; for (let t = -1.5; t <= 1.5; t += .25) { const h = g.hoehe(x + nx * t, z + nz * t); if (h < best[0]) best = [h, x + nx * t, z + nz * t]; }
            return { s, h: best[0], x: best[1], z: best[2], nx, nz };
          });
          for (const q of P) { let f = Infinity; for (const o of P) if (Math.abs(o.s - q.s) <= 50) f = Math.min(f, o.h); q.f = f; }
          const flug = P.filter(q => q.s >= -2000 && q.s <= 0), aus = { n: flug.length, gesperrt: [], seite: 0, hindernis: [], treffer: [] };
          for (let i = 0; i < flug.length; i++) {
            const q = flug[i], y = q.f + 4, h = g.hoehe(q.x, q.z);
            if (h > y - 2) aus.gesperrt.push([q.s, +(h - q.f).toFixed(1)]);
            if ([1, -1].some(sg => g.hoehe(q.x + sg * q.nx * 2, q.z + sg * q.nz * 2) > y - .5)) aus.seite++;
            if (w.hit(q.x, y, q.z, .5)) aus.hindernis.push(q.s);
            const n = flug[i + 1]; if (!n) continue;
            const d = Math.hypot(n.x - q.x, n.z - q.z) || 1e-6, schritte = Math.max(1, Math.ceil(d / .5));
            for (let k = 0; k < schritte; k++) {
              const t = k / schritte, e = { p: new V(q.x + (n.x - q.x) * t, q.f + (n.f - q.f) * t + 4, q.z + (n.z - q.z) * t), v: new V((n.x - q.x) / d * 15, 0, (n.z - q.z) / d * 15), speed: 15, normal: new V(0, 1, 0) };
              const was = w.check(e); if (was) { aus.treffer.push([q.s, was]); break; }
            }
          }
          return aus;
        }, L);
        const abschnitte = []; for (const [s, d] of r.gesperrt) { const a = abschnitte.at(-1); if (a && s - a[1] <= 4) { a[1] = s; a[2] = Math.max(a[2], d); } else abschnitte.push([s, s, d]); }
        const ok = r.n > 900 && !r.gesperrt.length && !r.treffer.length && !r.hindernis.length && r.seite <= r.n * .05;
        melde('slot_frei', ok ? 'OK' : 'FEHLER', `${r.n} Punkte auf s −2000 … 0 (Achse aus ${achseVon}): ${r.treffer.length} Aufpralle im Durchflug (15 m/s, Sohle + 4 m), ${r.gesperrt.length} Punkte gesperrt (${abschnitte.length} Abschnitte), `
          + `${r.seite} mit weniger als 2 m Platz zu einer Seite (Grenze ${Math.floor(r.n * .05)}), ${r.hindernis.length} Hindernisse`, ok ? undefined : { abschnitte: abschnitte.slice(0, 16), treffer: r.treffer.slice(0, 12) });
      }
    }

    // ---------------------------------------------------------------- kartenrand: check() meldet den Rand erst jenseits der Grenze, die Decke ebenso; vom Rand nach außen kein Himmel unter dem Horizont
    // (Ersatzring hinter dem Rasterrand, im Dunst)
    if (will('kartenrand')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, [bx, bz] = w.bounds, [cx, cz] = w.center, aus = {};
        const probe = (x, z, y) => w.check({ p: new V(x, y ?? w.height(x, z) + 30, z), v: new V(0, 0, 0), speed: 0, normal: new V(0, 1, 0) });
        for (const [n, x, z] of [['ost', cx + bx, cz], ['west', cx - bx, cz], ['nord', cx, cz - bz], ['sued', cx, cz + bz]]) {
          const ix = Math.sign(x - cx), iz = Math.sign(z - cz); aus[n] = [probe(x - ix * 5, z - iz * 5) || 'frei', probe(x + ix * 1, z + iz * 1)];
        }
        aus.decke = [probe(cx, cz, w.ceiling - 2) || 'frei', probe(cx, cz, w.ceiling + 1), w.ceiling];
        return aus;
      });
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const loecher = [], W = await p.evaluate(() => ({ b: karte.terrain.bounds, c: karte.terrain.center }));
      for (const [name, x, z, rx, rz] of [['ost', W.c[0] + W.b[0] - 10, W.c[1], 1, 0], ['west', W.c[0] - W.b[0] + 10, W.c[1], -1, 0], ['nord', W.c[0], W.c[1] - W.b[1] + 10, 0, -1], ['sued', W.c[0], W.c[1] + W.b[1] - 10, 0, 1]]) {
        const y = await p.evaluate(([x, z]) => karte.terrain.height(x, z) + 5, [x, z]);
        await p.evaluate(([e, l]) => kameraTest(e, l, 60, .2), [[x, y, z], [x + rx * 100, y + 120, z + rz * 100]]); await warte(p);
        const oben = await bild(p, 'rand_' + name + '_himmel');
        await p.evaluate(([e, l]) => kameraTest(e, l, 60, .2), [[x, y, z], [x + rx * 100, y - 4, z + rz * 100]]); await warte(p);
        const png = await bild(p, 'rand_' + name);
        const px = (g, u, v) => { const i = (v * g.width + u) * 4; return [g.data[i], g.data[i + 1], g.data[i + 2]]; };
        let himmel = [0, 0, 0]; for (let u = 0; u < oben.width; u += 8) { const c = px(oben, u, 2); himmel = himmel.map((h, k) => h + c[k] / (oben.width / 8)); }
        let loch = 0, n = 0; for (let v = Math.round(png.height * .62); v < png.height; v += 3) for (let u = 0; u < png.width; u += 3) { const c = px(png, u, v); n++; if (Math.abs(c[0] - himmel[0]) + Math.abs(c[1] - himmel[1]) + Math.abs(c[2] - himmel[2]) < 12) loch++; }
        loecher.push([name, +(100 * loch / n).toFixed(2), Math.round(x), Math.round(z)]);
      }
      const randOk = ['ost', 'west', 'nord', 'sued'].every(n => r[n][0] === 'frei' && r[n][1] === 'Kartenrand') && r.decke[0] === 'frei' && r.decke[1] === 'Kartenrand', lochOk = loecher.every(a => a[1] < .5);
      melde('kartenrand', randOk && lochOk ? 'OK' : 'FEHLER', ['ost', 'west', 'nord', 'sued'].map(n => `${n} 5 m davor ${r[n][0]}, 1 m dahinter ${r[n][1]}`).join(' · ') + ` · Decke y ${r.decke[2]}: ${r.decke[0]} / ${r.decke[1]} · Himmel unter dem Horizont: ${loecher.map(a => `${a[0]} ${a[1]} % (${a[2]}, ${a[3]})`).join(', ')}`);
    }

    // ---------------------------------------------------------------- landen: flache Sohle im Mündungskessel sanft = gelandet, hart oder schnell = Absturz, Höhenanzeige 1,5 m; Wand über 45° = Hang
    if (will('landen')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, aus = { gelaende: !!karte.gelaende }, [sx, , sz] = karte.starts[0].start;
        const pruef = (x, y, z, vx = 0, vy = -.3, vz = 0) => { const e = { p: new V(x, y, z), v: new V(vx, vy, vz), speed: Math.hypot(vx, vy, vz), normal: new V(0, 1, 0) }; const t = w.check(e); return [t || 'gelandet', +e.p.y.toFixed(3)]; };
        let flach = null;
        for (let r = 0; r < 80 && !flach; r += 2) for (let a = 0; a < 360 && !flach; a += 15) { const x = sx + r * Math.cos(a * Math.PI / 180), z = sz + r * Math.sin(a * Math.PI / 180); if (w.neigung(x, z) < 6 && w.art?.(x, z) !== 1 && !w.hit(x, w.height(x, z) + 1, z, 1)) flach = [x, z]; }
        if (flach) {
          const [x, z] = flach, y = w.height(x, z), sanft = pruef(x, y + .155 - .002, z), danach = pruef(x, sanft[1], z, 0, -.01), hart = pruef(x, y + .155 - .002, z, 0, -2.2), schnell = pruef(x, y + .155 - .002, z, 3, -.2);
          aus.kessel = { ort: [+x.toFixed(1), +z.toFixed(1), +y.toFixed(2), +w.neigung(x, z).toFixed(1)], sanft: sanft[0], danach: danach[0], hart: hart[0], schnell: schnell[0], anzeige: +((y + 1.5) - w.height(x, z, y + 1.5)).toFixed(2) };
        }
        let wand = null;
        for (let r = 5; r < 150 && !wand; r += 2) for (let a = 0; a < 360 && !wand; a += 10) { const x = sx + r * Math.cos(a * Math.PI / 180), z = sz + r * Math.sin(a * Math.PI / 180), n = w.neigung(x, z); if (n > 45 && n < 80) wand = [x, z, n]; }
        aus.wand = wand ? [pruef(wand[0], w.height(wand[0], wand[1]) + .154, wand[1])[0], +wand[2].toFixed(1), +wand[0].toFixed(1), +wand[1].toFixed(1)] : ['keine Wand gefunden'];
        return aus;
      });
      const kOk = r.kessel && r.kessel.sanft === 'gelandet' && r.kessel.danach === 'gelandet' && r.kessel.hart !== 'gelandet' && r.kessel.schnell !== 'gelandet' && Math.abs(r.kessel.anzeige - 1.5) < .01, wOk = r.wand[0] === 'Hang';
      melde('landen', !r.gelaende ? 'OFFEN' : kOk && wOk ? 'OK' : 'FEHLER', (r.kessel ? `Kesselsohle (${r.kessel.ort}) sanft ${r.kessel.sanft}, liegt ${r.kessel.danach}, 2,2 m/s Sinken ${r.kessel.hart}, 3 m/s ${r.kessel.schnell}, Anzeige ${r.kessel.anzeige} m` : 'keine flache Sohle im Kessel gefunden')
        + ` · Wand ${r.wand.length > 1 ? `(${r.wand[2]}, ${r.wand[3]}, Neigung ${r.wand[1]}°) ${r.wand[0]}` : r.wand[0]}`);
    }

    // ---------------------------------------------------------------- budget_starts: an den drei Starts das Menübild und 8 Blickrichtungen (Sichtfeld 84° wie im Flug, 10° nach unten)
    const budget = async orte => {
      const aus = { max: { aufrufe: 0, dreiecke: 0, texturMB: 0 }, wo: {}, ueber: [], n: 0 };
      for (const [name, e, l, fov] of orte) {
        await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, fov]);
        await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))));
        const g = await p.evaluate(() => checkFlight().grafik); aus.n++;
        for (const k of ['aufrufe', 'dreiecke', 'texturMB']) if (g[k] > aus.max[k]) { aus.max[k] = g[k]; aus.wo[k] = name; }
        if (g.dreiecke > 1.5e6 || g.aufrufe > 300) aus.ueber.push([name, Math.round(g.dreiecke / 1e3), g.aufrufe]);
      }
      aus.ok = aus.max.aufrufe <= 300 && aus.max.dreiecke <= 1.5e6 && aus.max.texturMB <= 400; return aus;
    };
    if (will('budget_starts')) {
      const st = await p.evaluate(() => karte.starts.map(e => [e.label, e.start, e.eye, e.look])), orte = [];
      for (const [label, [x, y, z], eye, look] of st) {
        orte.push([label + ' Menübild', eye, look, 66]);
        for (let r = 0; r < 8; r++) { const a = r * Math.PI / 4; orte.push([label + ' ' + r * 45 + '°', [x, y, z], [x + Math.sin(a) * 100, y - 17.6, z - Math.cos(a) * 100], 84]); }
      }
      const aus = await budget(orte);
      melde('budget_starts', aus.ok ? 'OK' : 'FEHLER', `${aus.n} Blicke an ${st.length} Starts: höchstens ${aus.max.aufrufe} Aufrufe, ${(aus.max.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${aus.max.texturMB} MB Textur (Grenzen 300 / 1,5 Mio. / 400 MB)`, { wo: aus.wo, ueber: aus.ueber.slice(0, 8) });
    }
    // ---------------------------------------------------------------- budget_raster: 25 Orte über dem feinen Block und 5 im Slot × 4 Höhen (2, 20, 80, 250 m über Grund) × 8 Richtungen, Sichtfeld 66°
    if (will('budget_raster')) {
      const L = buckskin(), F = beschr.fein, orte = [], plaetze = [];
      for (const x of [-900, -450, 0, 450, 900]) for (const z of [-1900, -950, 0, 950, 1900]) plaetze.push([x, z]);
      if (L) for (const s of [-1900, -1500, -1000, -500, -100]) { const q = anStation(L, s); plaetze.push([q[0], q[1], 'Slot ' + s]); }
      for (const [x, z, n] of plaetze) {
        if (x < F.x0 || x > F.x1 || z < F.z0 || z > F.z1) continue;
        const g = await p.evaluate(([x, z]) => karte.terrain.height(x, z), [x, z]);
        for (const h of [2, 20, 80, 250]) for (let r = 0; r < 8; r++) { const a = r * Math.PI / 4, y = g + h; orte.push([(n ?? x + '/' + z) + ' +' + h + ' m ' + r * 45 + '°', [x, y, z], [x + Math.sin(a) * 100, y - 12, z - Math.cos(a) * 100], 66]); }
      }
      const aus = await budget(orte);
      melde('budget_raster', aus.ok ? 'OK' : 'FEHLER', `höchstens ${aus.max.aufrufe} Aufrufe, ${(aus.max.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${aus.max.texturMB} MB Textur (${aus.n} Blicke), ${aus.ueber.length} Blicke über 1,5 Mio. Dreiecke oder 300 Aufrufe`, { wo: aus.wo, ueber: aus.ueber.sort((a, c) => c[1] - a[1]).slice(0, 12) });
    }

    // ---------------------------------------------------------------- messung_starts: je Start 6 s Rundblick an der Startstelle (Sichtfeld 84° wie im Flug, 8° nach unten, eine volle Drehung),
    // Bildrate im Mittel und das langsamste Hundertstel, höchste Aufrufe, Dreiecke und Texturspeicher. Nur allein an der Sperre aussagekräftig (SPERRE_ALLEIN=1, wie bildrate)
    if (will('messung_starts')) {
      const st = await p.evaluate(() => karte.starts.map(e => [e.label, e.start])), aus = [];
      for (const [label, [x, y, z, kurs]] of st) {
        const r = await p.evaluate(([x, y, z, kurs]) => new Promise(fertig => {
          const t0 = performance.now(), zeiten = [], max = { aufrufe: 0, dreiecke: 0, texturMB: 0 }; let vor = t0, bilder = 0;
          const schritt = jetzt => {
            const t = (jetzt - t0) / 6000, a = (kurs + 360 * Math.min(1, t)) * Math.PI / 180, n = -8 * Math.PI / 180;
            kameraTest([x, y, z], [x + Math.sin(a) * Math.cos(n) * 50, y + Math.sin(n) * 50, z - Math.cos(a) * Math.cos(n) * 50], 84, .2);
            if (jetzt - t0 > 300) zeiten.push(jetzt - vor);
            vor = jetzt;
            // Zähler (Stand des zuletzt gezeichneten Bilds) nur jedes 15. Bild lesen: checkFlight rechnet selbst etwas
            if (++bilder % 15 === 0) { const g = checkFlight().grafik; for (const k in max) max[k] = Math.max(max[k], g[k] ?? 0); }
            if (t < 1) requestAnimationFrame(schritt);
            else { const s = [...zeiten].sort((a, b) => a - b), mittel = zeiten.reduce((a, v) => a + v, 0) / zeiten.length; fertig({ fps: 1000 / mittel, ms: mittel, p99: s[Math.floor(s.length * .99)], ...max }); }
          };
          requestAnimationFrame(schritt);
        }), [x, y, z, kurs]);
        aus.push({ label, fps: +r.fps.toFixed(1), ms: +r.ms.toFixed(1), p99: +r.p99.toFixed(1), aufrufe: r.aufrufe, dreiecke: r.dreiecke, texturMB: r.texturMB });
      }
      const ok = aus.every(e => e.fps >= 58 && e.aufrufe <= 300 && e.dreiecke <= 1.5e6 && e.texturMB <= 400);
      melde('messung_starts', ok ? 'OK' : 'FEHLER', aus.map(e => `${e.label}: ${e.fps} Bilder/s (${e.ms} ms, langsamstes Hundertstel ${e.p99} ms), höchstens ${e.aufrufe} Aufrufe, ${(e.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${e.texturMB} MB Textur`).join(' · '));
    }

    // ---------------------------------------------------------------- bildrate: 30 s Flug, erst durch den Slot (s −1500 … 0, 5 m über der Sohle, samt den ausgeräumten Brücken des
    // Höhenmodells; bis zur Nachbesserung 26.12. nur s −600 … 0 in 20 s), dann durch den Kessel die Paria hinab (s 0 … 1000, 8 m); rund 83 m/s wie vorher
    if (will('bildrate')) {
      const Lb = buckskin(), Lp = linie('paria');
      if (!Lb || !Lp) melde('bildrate', 'OFFEN', 'Mittellinien fehlen (daten/paria/RAHMEN.json)');
      else {
        const bahn = [...Lb.filter(q => q[2] >= -1500 && q[2] <= 0).map(q => [q[0], q[1], 5]), ...Lp.filter(q => q[2] > 0 && q[2] <= 1000).map(q => [q[0], q[1], 8])];
        const r = await p.evaluate(bahn => new Promise(fertig => {
          const w = karte.terrain, hoehe = bahn.map(([x, z]) => w.height(x, z)), P = bahn.map(([x, z, ueber], i) => { let f = Infinity; for (let j = Math.max(0, i - 25); j <= Math.min(bahn.length - 1, i + 25); j++) f = Math.min(f, hoehe[j]); return [x, f + ueber, z]; });
          const lang = [0]; for (let i = 1; i < P.length; i++) lang.push(lang[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][2] - P[i - 1][2]));
          const an = s => { let i = 1; while (i < P.length - 1 && lang[i] < s) i++; const t = Math.min(1, Math.max(0, (s - lang[i - 1]) / (lang[i] - lang[i - 1] || 1))); return P[i - 1].map((v, k) => v + (P[i][k] - v) * t); };
          const t0 = performance.now(), zeiten = []; let vor = t0;
          const schritt = jetzt => {
            const t = (jetzt - t0) / 30000, s = Math.min(1, t) * (lang.at(-1) - 40), e = an(s), l = an(s + 30);
            kameraTest(e, [l[0], l[1] - 1, l[2]], 84, .2); zeiten.push(jetzt - vor); vor = jetzt;
            if (t < 1) requestAnimationFrame(schritt); else { zeiten.shift(); const mittel = zeiten.reduce((a, v) => a + v, 0) / zeiten.length; fertig({ fps: 1000 / mittel, ms: mittel, langsam: zeiten.filter(v => v > 25).length, meter: Math.round(lang.at(-1)) }); }
          };
          requestAnimationFrame(schritt);
        }), bahn);
        melde('bildrate', r.fps >= 58 ? 'OK' : 'FEHLER', `${r.fps.toFixed(1)} Bilder/s im Mittel (${r.ms.toFixed(1)} ms) auf ${r.meter} m Bahn, ${r.langsam} Bilder über 25 ms`);
      }
    }
  } finally { await b.close(); s.close(); }
  process.exit(ergebnis.some(e => e[1] !== 'OK') ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
