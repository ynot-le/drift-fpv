// Ideallinien gegen die Welt prüfen (Mac mini, unter ~/drift/sperre.sh). Lädt jede Karte mit Liniendatei (src/linien/<karte>.js) im Browser und
//  1. tastet jede Linie ab: überall ≥ 3 m frei (Gebäude, Gelände, Kartenrand, Decke), in eng-Abschnitten ≥ 1,5 m,
//  2. rechnet die Vorgabezeit je Profil,
//  3. lässt den Autopiloten mit der echten Physik fliegen (Profil fpvS): fliegbar, Zeit nahe der Vorgabe, Treue.
// node tools/linie_pruefen.cjs [--site <ordner>] [--karten=berlin,teufelsberg,wald,parcours] [--profil=fpvS] [--ohne-autopilot] [--json]
// Rückgabe 1, wenn eine Linie nicht frei ist oder der Autopilot sie nicht schafft.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { server } = require('./server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3) ?? (process.argv.includes('--' + k) ? process.argv[process.argv.indexOf('--' + k) + 1] : undefined);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site'));
const PLATZ = { cinque: 0, wald: 1, teufelsberg: 2, berlin: 3, parcours: 4, duisburg: 5 }, NEU = ['cinque', 'teufelsberg', 'berlin', 'duisburg'];
const karten = (arg('karten') ?? Object.keys(PLATZ).join(',')).split(',').filter(k => fs.existsSync(path.join(wurzel, 'src/linien', k + '.js')));
const profil = arg('profil') ?? 'fpvS', autopilot = !process.argv.includes('--ohne-autopilot'), alsJson = process.argv.includes('--json');
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });

// Karte laden: map= für die neuen Karten und den Parcours, der Wald über die gespeicherte Wahl
async function laden(b, port, karte, fehler) {
  const p = await (await b.newContext({ viewport: { width: 960, height: 540 }, deviceScaleFactor: 1 })).newPage();
  p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(platz => localStorage.setItem('drift-1', JSON.stringify({ map: platz, shadow: false, resolution: 60 })), PLATZ[karte]);
  await p.goto(`http://127.0.0.1:${port}/index.html?test&fest${karte === 'wald' ? '' : '&map=' + karte}`);
  await p.waitForFunction(([platz, neu]) => window.checkFlight && checkFlight().place === platz && (!neu || checkFlight().grafik?.neu), [PLATZ[karte], NEU.includes(karte)], { timeout: 240000 });
  return p;
}

async function pruefeKarte(b, port, karte) {
  const fehler = [], p = await laden(b, port, karte, fehler);
  const r = await p.evaluate(([profil, autopilot]) => {
    const L = flugTest.linie.pruefzugang, welt = flugTest.karte().terrain;
    return L.strecken().map(st => {
      const e = L.pruefen(st, welt), t0 = performance.now();
      if (autopilot) e.autopilot = L.autopilot(st, { Drohne: flugTest.Drohne, einstellungen: flugTest.einstellungen, modi: flugTest.modi, welt, profil });
      e.ms = Math.round(performance.now() - t0); return e;
    });
  }, [profil, autopilot]);
  await p.context().close();
  return { karte, linien: r, fehler };
}

(async () => {
  if (!karten.length) { console.log('Keine Liniendateien gefunden'); process.exit(1); }
  const s = await server(site), port = s.address().port, alle = []; let schlecht = 0;
  try {
    for (const karte of karten) {
      const b = await start();                                   // je Karte ein eigener Browser (GPU-Speicher)
      try { alle.push(await pruefeKarte(b, port, karte)); } catch (e) { alle.push({ karte, linien: [], fehler: [String(e.message ?? e).slice(0, 300)] }); }
      await b.close();
      const k = alle.at(-1);
      if (k.fehler.length) { schlecht++; console.log(`FEHLER  ${karte}: ${k.fehler.join(' | ')}`); }
      for (const l of k.linien) {
        const a = l.autopilot, apOk = !a || (a.fertig && a.gueltig && !a.grund && a.verhaeltnis <= 1.25);
        if (!l.ok || !apOk) schlecht++;
        console.log(`${l.ok && apOk ? 'OK     ' : 'FEHLER '} ${karte}/${l.id} „${l.name}“ ${l.laenge} m, ${l.ringe} Ringe, kleinster Abstand ${l.minAbstand ?? '–'} m${l.wo ? ' bei ' + JSON.stringify(l.wo) : ''}${l.engMin !== null ? ', eng ' + l.engMin + ' m' : ''}${l.startFrei ? '' : ', START NICHT FREI'}`);
        console.log('        Vorgabe ' + Object.entries(l.vorgabe).map(([p, t]) => `${p} ${t.toFixed(1)} s`).join(' · '));
        for (const e of l.schlecht.slice(0, 8)) console.log(`        zu nah: ${e.von}–${e.bis} m, ${e.abstand} m statt ${e.soll} m bei (${e.x}, ${e.y}, ${e.z}) ${e.was}`);
        if (a) console.log(`        Autopilot ${a.profil}: ${a.fertig ? 'im Ziel' : 'nicht im Ziel'}${a.grund ? ' (' + a.grund + (a.verpasst !== null ? ' bei ' + Math.round(a.verpasst) + ' m' : '') + ')' : ''}, Zeit ${a.zeit ?? '–'} s, Vorgabe ${a.vorgabe} s, Verhältnis ${a.verhaeltnis ?? '–'}, Treue ${Math.round(a.treue * 100)} %, Medaille ${a.medaille ?? '–'}, Abstand min ${a.minAbstand} m, Uhr unabhängig ${a.uhr ?? '–'} s, ${l.ms} ms gerechnet`);
      }
    }
  } finally { s.close(); }
  if (alsJson) console.log(JSON.stringify(alle));
  console.log(schlecht ? `${schlecht} Linie(n) mit Fehlern` : 'Alle Linien frei und fliegbar');
  process.exit(schlecht ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
