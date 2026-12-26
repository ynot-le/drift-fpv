// Prüft den Zeitparcours (Kartenplatz 4) in neuer Grafik:
// - Tore und Kollisionswelt wie im alten Stand (6242e22): Torliste, Anzahl und Prüfsumme aller Hindernisse, gleiche Welt auch mit ?parcours=alt
// - sichtbar = Aufprall: jede Ecke eines Hindernisses hat eine sichtbare Ecke daneben, und jede sichtbare Fläche liegt an einem Hindernis
// - Rennen vom Start bis ins Ziel über einen Testhaken (die Drohne fährt durch alle Tormitten): gültige Zeit, Bestzeit, Zeit auf den Tafeln,
//   das grüne Tor wandert Tor für Tor mit
// - Aufprall im echten Flug (Containerwand), Zurückspulen, Training läuft mit 65 % Tempo
// - Nahe Ebene der Kamera: liegt an jeder Stelle, an die die Drohne darf, ganz im freien Raum (Prüfung P1), auch im Bild: 17 cm vor der Tunnelwand
//   zeigt der rechte Bildrand Wand und nicht die Welt dahinter (Vergleich mit einer Aufnahme mit 4 mm Nahgrenze)
// - nach dem Zieleinlauf Starttafel weiß, Zieltafel leuchtend (P5), Horizontstreifen ohne Zickzack (P6), ohne Himmel kommt die alte Optik (P7)
// - keine Konsolenfehler, Budget (≤ 200 Zeichenaufrufe, ≤ 0,8 Mio. Dreiecke) und Bildrate (60 Bilder/s) bei 2556 × 1179
// node test/parcours.cjs [--site=<ordner>] [--schnappschuss]   (Mac mini, über ~/drift/sperre.sh). --schnappschuss gibt nur die Kollisionswelt aus
// (so entstand WELT_ALT unten).
const fs = require('fs'), path = require('path'), crypto = require('crypto'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const site = path.resolve(arg('site') ?? path.join(__dirname, '../site'));

// Tore wie in 6242e22 (src/game.js, M8): x, y, z, Breite, Höhe
const TORE_ALT = [[0, 5, 148, 14, 9], [0, 5, 96, 12, 8], [0, 11, 50, 12, 8], [0, 6, 2, 11, 7], [0, 4, -32, 10, 6], [18, 5, -72, 12, 8], [-12, 7, -122, 12, 8],
  [12, 9, -165, 13, 9], [60, 12, -183, 13, 9], [108, 12, -166, 12, 8], [126, 8, -124, 11, 7], [126, 5, -80, 9, 6], [152, 6, -46, 11, 7], [194, 10, -36, 12, 8],
  [218, 19, 2, 12, 9], [218, 6, 55, 11, 7], [218, 4, 94, 9, 6], [218, 11, 142, 12, 8], [195, 17, 183, 12, 8], [151, 20, 195, 13, 9], [58, 20, 195, 14, 10],
  [7, 11, 218, 11, 7], [-22, 5, 255, 10, 7]];
// Kollisionswelt des alten Stands: unveränderter Arbeitsbaum auf 6242e22 mit node tools/build.cjs --ziel=site-vorher gebaut, dann dieser Test mit --site=site-vorher --schnappschuss
const WELT_ALT = { anzahl: 3575, sha1: 'ca953fd0310a3686691c1865378631c68aca98eb', namen: { Baumkrone: 500, Baumstamm: 500, 'Br\xFCcke': 2, Container: 1380, Dach: 6, Fahne: 56, Halle: 30, Mast: 14,
  Pfeiler: 108, Poller: 138, Querbalken: 4, Slalompylon: 35, Torrahmen: 432, Torschild: 23, 'Trib\xFCne': 343, Tunnelwand: 4 } };

const welt = () => {
  // Alle Hindernisse der Karte, je eines (das Raster führt sie in mehreren Zellen), gerundet und sortiert
  const karte = flugTest.karte(); const alle = new Set(); for (const l of karte.terrain.grid.values()) for (const e of l) alle.add(e);
  const r = v => +v.toFixed(5);
  return [...alle].map(e => JSON.stringify([e.name, r(e.low), r(e.high), e.points.map(([x, z]) => [r(x), r(z)])])).sort();
};
const zusammenfassen = liste => {
  const namen = {}; for (const z of liste) { const n = JSON.parse(z)[0]; namen[n] = (namen[n] ?? 0) + 1; }
  return { anzahl: liste.length, sha1: crypto.createHash('sha1').update(liste.join('\n')).digest('hex'), namen };
};

(async () => {
  const s = await server(site), port = s.address().port, url = q => `http://127.0.0.1:${port}/index.html?map=parcours&test${q ?? ''}`;
  // Je Seite ein eigener Browser: Chrome stürzt beim Schließen eines Kontexts mit laufendem WebGL gelegentlich ab (wie in test/unveraendert.cjs)
  const starte = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
  const browser = new Set(); let schlecht = 0; const fehler = [];
  const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
  const seite = async (umgebung, q, einstellungen = {}) => {
    const b = await starte(); browser.add(b);
    const p = await (await b.newContext(umgebung)).newPage(); p.schliessen = () => (browser.delete(b), b.close());
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
    await p.addInitScript(e => { if (!sessionStorage.getItem('geladen')) { localStorage.clear(); localStorage.setItem('drift-1', JSON.stringify({ map: 4, profile: 'miniN', ...e })); sessionStorage.setItem('geladen', '1'); } }, einstellungen);
    await p.goto(url(q));
    await p.waitForFunction(() => window.checkFlight && checkFlight().place === 4 && document.querySelector('#loading').hidden, null, { timeout: 120000 });
    await p.evaluate(() => checkFlight());
    return p;
  };
  try {
    const rechner = { viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 };
    if (process.argv.includes('--schnappschuss')) {
      const p = await seite(rechner, '');
      console.log(JSON.stringify(zusammenfassen(await p.evaluate(welt)))); return;
    }
    // 1. Neue Grafik aktiv, Tore und Kollisionswelt wie früher
    const p = await seite(rechner, '');
    const art = await p.evaluate(() => { const g = checkFlight().grafik, karte = flugTest.karte(); return { parcours: !!karte.parcours, platzhalter: g.platzhalter, ladezeitMs: g.ladezeitMs, gepackt: g.gepackteTexturen, texturMB: g.texturMB }; });
    pruefe('Neue Grafik geladen, ohne fehlende Dateien', art.parcours && Array.isArray(art.platzhalter) && !art.platzhalter.length, art);
    const tore = await p.evaluate(() => flugTest.karte().tore);
    pruefe('Tore an denselben Stellen, gleiche Größe und Reihenfolge', JSON.stringify(tore) === JSON.stringify(TORE_ALT), tore.length + ' Tore');
    const neuWelt = await p.evaluate(welt), neu = zusammenfassen(neuWelt);
    const q = await seite(rechner, '&parcours=alt'), altWelt = await q.evaluate(welt), altBild = await q.evaluate(() => !flugTest.karte().parcours);
    await q.schliessen();
    pruefe('Kollisionswelt gleich der alten Optik (?parcours=alt)', altBild && altWelt.length === neuWelt.length && altWelt.every((z, i) => z === neuWelt[i]), { neu: neu.anzahl, alt: altWelt.length });
    pruefe('Kollisionswelt gleich dem Stand 6242e22 (Anzahl, Prüfsumme, je Name)', neu.sha1 === WELT_ALT.sha1 && neu.anzahl === WELT_ALT.anzahl && JSON.stringify(Object.entries(neu.namen).sort()) === JSON.stringify(Object.entries(WELT_ALT.namen).sort()),
      { neu: [neu.anzahl, neu.sha1], vorher: [WELT_ALT.anzahl, WELT_ALT.sha1], namen: neu.namen });

    // 2. Sichtbar = Aufprall. Vorwärts: jede Ecke eines Hindernisses hat eine sichtbare Ecke im Umkreis von 10 cm (ohne Bäume und Containerrippen:
    // Bäume sind Bilder, die Rippen zeigt das Wellblech; die Sitze sind seit P4 dabei). Rückwärts: jede Ecke einer festen sichtbaren Fläche
    // liegt höchstens 10 cm neben einem Hindernis (ohne Boden, Bäume, Kulisse hinter dem Kartenrand, Lichtflecken, Schein der Tor-LEDs und Himmel)
    const sicht = await p.evaluate(() => {
      const karte = flugTest.karte(), ohne = new Set(['parcours_gras', 'parcours_beton', 'parcours_asphalt', 'parcours_farbe', 'parcours_baum', 'parcours_kulisse', 'parcours_zaun', 'parcours_torGlimmen', 'parcours_licht', 'parcours_himmel']);
      const raster = new Map(), schluessel = (x, y, z) => Math.round(x / .25) + ',' + Math.round(y / .25) + ',' + Math.round(z / .25);
      let ecken = 0, fern = [];
      for (const m of karte.group.children) {
        if (!m.isMesh || ohne.has(m.name)) continue;
        const a = m.geometry.attributes.position;
        for (let i = 0; i < a.count; i++) {
          const x = a.getX(i), y = a.getY(i), z = a.getZ(i);
          (raster.get(schluessel(x, y, z)) ?? raster.set(schluessel(x, y, z), []).get(schluessel(x, y, z))).push([x, y, z]);
          if (m.name === 'parcours_led' && y < 0.05) continue;                                     // Leuchtstreifen im Boden
          if (karte.terrain.clearance({ x, y, z }) < 0) continue;                                  // jenseits des Kartenrands (Dächer der Häuser am Rand)
          ecken++; if (!karte.terrain.hit(x, y, z, 0.1)) fern.push([m.name.slice(9), +x.toFixed(2), +y.toFixed(2), +z.toFixed(2)]);
        }
      }
      const nah = (x, y, z) => { for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (let k = -1; k <= 1; k++) for (const [a, b, c] of raster.get((Math.round(x / .25) + i) + ',' + (Math.round(y / .25) + j) + ',' + (Math.round(z / .25) + k)) ?? []) if (Math.hypot(a - x, b - y, c - z) < 0.1) return true; return false; };
      const alle = new Set(); for (const l of karte.terrain.grid.values()) for (const e of l) alle.add(e);
      let kaesten = 0; const fehlt = [];
      for (const e of alle) {
        if (/^Baum/.test(e.name)) continue;
        const p = e.points, w = Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]), t = Math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1]);
        if (e.name === 'Container' && Math.min(w, t) < 0.11) continue;                             // Rippen
        kaesten++;
        for (const [x, z] of p) for (const y of [e.low, e.high]) if (!nah(x, y, z)) { fehlt.push([e.name, +x.toFixed(2), +y.toFixed(2), +z.toFixed(2)]); break; }
      }
      // Sitze (P4): senkrecht über drei Punkten der Sitzfläche (Mitte und 30 cm links und rechts, 10 cm vor der Mitte, die Lehne ist hinten bei −x) muss
      // eine sichtbare Fläche liegen, höchstens 8 cm unter der Oberkante des Kastens. Gesucht wird in den Dreiecken der Sitze, nicht nur an ihren Ecken
      const dreiecke = [];
      for (const m of karte.group.children) if (m.name === 'parcours_sitz') {
        const a = m.geometry.attributes.position, ix = m.geometry.index, n = ix ? ix.count : a.count;
        for (let i = 0; i < n; i += 3) { const j = [0, 1, 2].map(k => ix ? ix.getX(i + k) : i + k); dreiecke.push(j.map(q => [a.getX(q), a.getY(q), a.getZ(q)])); }
      }
      const obenBei = (px, pz, lo, hi) => {
        let oben = -Infinity;
        for (const [[x0, y0, z0], [x1, y1, z1], [x2, y2, z2]] of dreiecke) {
          if (Math.min(x0, x1, x2) > px || Math.max(x0, x1, x2) < px || Math.min(z0, z1, z2) > pz || Math.max(z0, z1, z2) < pz) continue;
          const d = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2); if (Math.abs(d) < 1e-9) continue;                 // senkrechte Fläche
          const l0 = ((z1 - z2) * (px - x2) + (x2 - x1) * (pz - z2)) / d, l1 = ((z2 - z0) * (px - x2) + (x0 - x2) * (pz - z2)) / d, l2 = 1 - l0 - l1;
          if (l0 < -1e-6 || l1 < -1e-6 || l2 < -1e-6) continue;
          const y = l0 * y0 + l1 * y1 + l2 * y2; if (y > lo && y <= hi + 1e-4) oben = Math.max(oben, y);
        }
        return oben;
      };
      let sitze = 0, sitzLuecke = 0;
      for (const e of alle) {
        const p = e.points, w = Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]), t = Math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1]);
        if (e.name !== 'Trib\xFCne' || Math.abs(w - 0.82) > 0.01 || Math.abs(t - 0.86) > 0.01) continue;
        sitze++; const mx = (p[0][0] + p[2][0]) / 2, mz = (p[0][1] + p[2][1]) / 2;
        for (const dz of [-0.3, 0, 0.3]) sitzLuecke = Math.max(sitzLuecke, e.high - obenBei(mx + 0.1, mz + dz, e.low, e.high));
      }
      return { ecken, fern: fern.length, fernBeispiele: fern.slice(0, 6), kaesten, fehlt: fehlt.length, fehltBeispiele: fehlt.slice(0, 6), sitze, sitzLuecke: +sitzLuecke.toFixed(3) };
    });
    pruefe('Sichtbar = Aufprall: jedes Hindernis ist zu sehen', sicht.fehlt === 0, { kaesten: sicht.kaesten, ohneSicht: sicht.fehlt, beispiele: sicht.fehltBeispiele });
    pruefe('Sichtbar = Aufprall: nichts Festes steht ohne Kollision', sicht.fern === 0, { ecken: sicht.ecken, ohneKollision: sicht.fern, beispiele: sicht.fernBeispiele });
    pruefe('Sitze der Tribüne sichtbar bis fast zur Oberkante der Kollision (höchstens 8 cm Mulde)', sicht.sitze === 336 && sicht.sitzLuecke <= 0.081, { sitze: sicht.sitze, groessteLueckeM: sicht.sitzLuecke });

    // 2b. Nahe Ebene (P1): an Orten direkt am Aufprallradius vor Wänden, in alle Richtungen, bei 90°, 116° und 140° waagrechtem Sichtfeld und den
    // Seitenverhältnissen von Rechner (16:9) und iPhone (2556 × 1179): 7 × 7 Punkte auf der Nahebene, keiner in einem Hindernis oder unter dem Boden
    const nah = await p.evaluate(async () => {
      const k = flugTest.kamera, karte = flugTest.karte(), w = karte.terrain, R = w.radius ?? 0.155, bild = () => new Promise(r => requestAnimationFrame(r));
      // Orte: von frei aus auf die Wand zu, bis die Trefferabfrage der Drohne anschlägt, dann 1 mm zurück
      const anWand = (start, d) => { const q = [...start]; for (let i = 0; i < 30000 && !w.hit(q[0] + d[0] * 1e-3, q[1] + d[1] * 1e-3, q[2] + d[2] * 1e-3); i++) for (let j = 0; j < 3; j++) q[j] += d[j] * 1e-3; return q; };
      const orte = [['Tunnel rechts', anWand([0, 3, -19], [1, 0, 0])], ['Tunnel links', anWand([0, 3, -12], [-1, 0, 0])], ['Container', anWand([3, 1.5, 70], [0, 0, -1])],
        ['Tunnel 2', anWand([218, 3, 87], [1, 0, 0])], ['Pfosten Tor 1', anWand([0, 5, 96], [1, 0, 0])], ['Halle', anWand([-35, 4, -110], [-1, 0, 0])], ['Boden', [0, R + 0.001, 160]], ['Brücke unten', anWand([0, 6, -19], [0, 1, 0])]];
      const frei = orte.map(([n, q]) => [n, !w.hit(...q), +q.map(v => v.toFixed(3)).join(',')]);
      // Im Spiel gesetzt? kameraTest mit Sichtfeld 140°, ein Bild später muss near der Grenze entsprechen
      const vf = (h, a) => 2 * Math.atan(Math.tan(h * Math.PI / 360) / a) * 180 / Math.PI;
      kameraTest([0, 3, -19], [0, 3, -40], vf(140, k.aspect)); await bild(); await bild();
      const gesetzt = { near: k.near, soll: karte.nahGrenze(k.fov, k.aspect, R) };
      const Q = k.quaternion.clone(), v = k.position.clone(); let schlecht = [], proben = 0, groessteNah = 0, kleinsteNah = 1;
      for (const a of [1280 / 720, 2556 / 1179]) for (const h of [90, 116, 140]) {
        const fv = vf(h, a), n = karte.nahGrenze(fv, a, R), tv = Math.tan(fv * Math.PI / 360), th = tv * a; groessteNah = Math.max(groessteNah, n); kleinsteNah = Math.min(kleinsteNah, n);
        for (const [name, q] of orte) for (let gier = 0; gier < 360; gier += 15) for (const nick of [-60, -30, 0, 30, 60]) {
          Q.setFromAxisAngle(v.set(0, 1, 0), gier * Math.PI / 180); const N = k.quaternion.clone().setFromAxisAngle(v.set(1, 0, 0), nick * Math.PI / 180); Q.multiply(N);
          for (let i = 0; i <= 6; i++) for (let j = 0; j <= 6; j++) {
            v.set((i / 3 - 1) * n * th, (j / 3 - 1) * n * tv, -n).applyQuaternion(Q); proben++;
            const x = q[0] + v.x, y = q[1] + v.y, z = q[2] + v.z, wand = w.hit(x, y, z, 0);
            if (wand || y < 0) schlecht.length < 6 && schlecht.push([name, h, gier, nick, wand || 'Boden']), schlecht.n = (schlecht.n ?? 0) + 1;
          }
        }
      }
      return { frei, gesetzt, proben, schlecht: schlecht.n ?? 0, beispiele: schlecht, nahBereich: [+kleinsteNah.toFixed(4), +groessteNah.toFixed(4)], radius: R };
    });
    pruefe('Nahe Ebene: liegt an allen Wandorten in jeder Richtung im freien Raum (90/116/140°, 16:9 und iPhone)', nah.frei.every(f => f[1]) && Math.abs(nah.gesetzt.near - nah.gesetzt.soll) < 1e-6 && nah.schlecht === 0, nah);
    // Im Bild: Kamera 17 cm vor der Tunnelwand (wie in der Prüfung), Blick entlang der Wand. Rechter Bildrand mit der Nahgrenze des Spiels gegen 4 mm
    await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' }); await p.evaluate(() => dispatchEvent(new Event('resize')));
    const aufnahme = async (h, nahe, datei) => {
      await p.evaluate(([h, nahe]) => { const k = flugTest.kamera, karte = flugTest.karte(); karte.nahGrenzeTest = nahe; kameraTest([6.98, 3, -12], [6.98, 3, -40], 2 * Math.atan(Math.tan(h * Math.PI / 360) / k.aspect) * 180 / Math.PI); }, [h, nahe]);
      for (let i = 0; i < 4; i++) await p.evaluate(() => new Promise(r => requestAnimationFrame(r)));
      const png = await p.screenshot(); if (datei) { fs.mkdirSync(path.dirname(datei), { recursive: true }); fs.writeFileSync(datei, png); }
      return PNG.sync.read(png);
    };
    const rand = (a, b) => { let s = 0, n = 0; for (let y = 0; y < a.height; y++) for (let x = Math.floor(a.width * 0.85); x < a.width; x++) { const i = (y * a.width + x) * 4; s += Math.abs(a.data[i] - b.data[i]) + Math.abs(a.data[i + 1] - b.data[i + 1]) + Math.abs(a.data[i + 2] - b.data[i + 2]); n += 3; } return +(s / n).toFixed(2); };
    const bilder = path.join(__dirname, 'bilder/parcours'), nahWerte = {};
    for (const h of [116, 140]) {
      const spiel = await aufnahme(h, null, path.join(bilder, `nah_tunnel_fov${h}_spiel.png`)), ref = await aufnahme(h, 0.004), alt12 = await aufnahme(h, 0.12, path.join(bilder, `nah_tunnel_fov${h}_vorher_0.12.png`));
      nahWerte[h] = { spielGegenRef: rand(spiel, ref), vorherGegenRef: rand(alt12, ref) };
    }
    await p.evaluate(() => { flugTest.karte().nahGrenzeTest = null; });
    pruefe('Nahe Ebene im Bild: rechter Rand 17 cm vor der Tunnelwand zeigt Wand (wie mit 4 mm Nahgrenze, mit 0,12 m nicht)', Object.values(nahWerte).every(w => w.spielGegenRef < 2 && w.vorherGegenRef > 8), nahWerte);
    // Horizontstreifen (P6): Bahnen im Dunst kamen vom Zickzack benachbarter Einträge (im Foto zweite Differenz bis 33/255, Sprung bis 32/255).
    // Geglättet: zweite Differenz höchstens 6/255; was an Sprung bleibt, ist der gleichmäßige Verlauf zur Sonnenseite (höchstens 16/255 je 5,6°)
    const hz = await p.evaluate(() => {
      const d = flugTest.karte().horizont.image.data, n = d.length / 4, v = (k, c) => d[((k + n) % n) * 4 + c]; let sprung = 0, kruemmung = 0;
      for (let k = 0; k < n; k++) for (let c = 0; c < 3; c++) { sprung = Math.max(sprung, Math.abs(v(k, c) - v(k + 1, c))); kruemmung = Math.max(kruemmung, Math.abs(v(k - 1, c) - 2 * v(k, c) + v(k + 1, c))); }
      return { sprung, kruemmung };
    });
    pruefe('Horizontstreifen geglättet (zweite Differenz ≤ 6/255, Sprung ≤ 16/255)', hz.kruemmung <= 6 && hz.sprung <= 16, hz);
    const T = await p.evaluate(() => { const h = (x, y, z) => flugTest.karte().terrain.hit(x, y, z) || ''; return { tunnelwand: h(7.9, 3, -19), torpfosten: h(7.28, 3, 148), torMitte: h(0, 5, 148), container: h(6.1, 2, 59), halle: h(-60, 5, -110), pylon: h(-1, 5, -72), tribuene: h(-35, 2, 128), bruecke: h(0, 8.6, -19), schild: h(0, 12, 148) }; });
    pruefe('Trefferabfrage an Hindernissen', T.tunnelwand === 'Tunnelwand' && T.torpfosten === 'Torrahmen' && !T.torMitte && T.container === 'Container' && T.halle === 'Halle' && T.pylon === 'Slalompylon' && T.tribuene === 'Trib\xFCne' && T.bruecke === 'Br\xFCcke' && T.schild === 'Torschild', T);

    // 3. Rennen: Fernsteuerung simulieren, starten, Drohne mit 45 m/s auf der Linie durch alle Tormitten führen
    await p.evaluate(() => { window.__s = [1024, 1024, 1024, 1024, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await p.waitForTimeout(300);
    const fuehren = (punkte, v) => p.evaluate(([punkte, v]) => {
      const D = flugTest.drohne, laengen = [0]; for (let i = 1; i < punkte.length; i++) laengen.push(laengen[i - 1] + Math.hypot(...punkte[i].map((a, k) => a - punkte[i - 1][k])));
      let s = 0;
      D.step = function () {
        s += v / 360; let i = 1; while (i < punkte.length - 1 && laengen[i] < s) i++;
        const a = punkte[i - 1], b2 = punkte[i], l = laengen[i] - laengen[i - 1], f = Math.min(1, (s - laengen[i - 1]) / l), r = b2.map((x, k) => (x - a[k]) / l);
        this.p.set(a[0] + (b2[0] - a[0]) * f, a[1] + (b2[1] - a[1]) * f, a[2] + (b2[2] - a[2]) * f); this.v.set(r[0] * v, r[1] * v, r[2] * v); this.speed = v;
        this.elapsed += 1 / 360; this.distance += v / 360; this.best = Math.max(this.best, v);
      };
    }, [punkte, v]);
    await p.evaluate(() => { document.querySelector('#racing').value = 'race'; document.querySelector('#racing').onchange?.(); });
    await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly', null, { timeout: 10000 });
    const v = 45, letzte = TORE_ALT.at(-1), vor = TORE_ALT.at(-2), aus = [letzte[0] + (letzte[0] - vor[0]) * 0.5, letzte[1], letzte[2] + (letzte[2] - vor[2]) * 0.5];
    await fuehren([[0, 5, 170], ...TORE_ALT.map(t => t.slice(0, 3)), aus], v);
    const folge = [], tafeln = [];
    for (let i = 0; i < 900; i++) {
      const z = await p.evaluate(() => ({ m: checkFlight().mode, n: checkFlight().next, h: flugTest.karte().hervorgehoben, a: flugTest.karte().anzeige }));
      if (folge.at(-1)?.[1] !== z.h) folge.push([z.n, z.h]);
      if (i % 40 === 0) tafeln.push(z.a[0]);
      if (z.m !== 'fly') break;
      await p.waitForTimeout(50);
    }
    const r = await p.evaluate(() => ({ mode: checkFlight().mode, lap: checkFlight().lap, clean: checkFlight().clean, next: checkFlight().next, ergebnis: document.querySelector('#runResult').textContent, grund: document.querySelector('#paused').textContent, best: localStorage.getItem('drift-circuit-v1-miniN'), anzeige: flugTest.karte().anzeige }));
    const laenge = TORE_ALT.slice(1).reduce((s, t, i) => s + Math.hypot(t[0] - TORE_ALT[i][0], t[1] - TORE_ALT[i][1], t[2] - TORE_ALT[i][2]), 0), soll = laenge / v;
    pruefe('Rennen bis ins Ziel mit gültiger Zeit', r.mode === 'finish' && r.clean && r.next === 23 && Math.abs(r.lap - soll) < 0.05 && /Bestzeit/.test(r.ergebnis) && Math.abs(+r.best - r.lap) < 1e-9, { ...r, soll: +soll.toFixed(3) });
    const zehntel = t => Math.floor(t * 10 + 1e-6);
    const farbe = await p.evaluate(() => flugTest.karte().tafelSchluessel);
    // P5: Beim Zieleinlauf bleibt die Zeit im selben Zehntel, nur die Farbe wechselt (Starttafel wird weiß, Zieltafel leuchtet „IM ZIEL“). Ohne Farbe im
    // Schlüssel wurde die Starttafel nicht neu gezeichnet und blieb gelbgrün
    pruefe('Nach dem Ziel: Starttafel weiß, Zieltafel leuchtet (Farbe gehört zum Schlüssel der Tafel)', farbe[0].endsWith('|ZEIT|false') && farbe[1].endsWith('|IM ZIEL|true'), farbe);
    pruefe('Zeit auf Start- und Zieltafel', r.anzeige.every(a => a.startsWith(Math.floor(zehntel(r.lap) / 600) + ':' + String(Math.floor(zehntel(r.lap) / 10) % 60).padStart(2, '0') + ',' + zehntel(r.lap) % 10)) && tafeln.some(a => /^0:\d\d,\d/.test(a)), { ende: r.anzeige, unterwegs: tafeln.slice(0, 5) });
    const reihe = folge.map(f => f[1]);
    pruefe('Grünes Tor wandert Tor für Tor mit', reihe.length === 24 && reihe.every((h, i) => h === i) && folge.every(([n, h]) => n === undefined || n === h), reihe.join(','));

    // 4. Aufprall im echten Flug: neues Rennen, auf 3 m Höhe in die Containerwand vor Tor 2
    await p.evaluate(() => document.querySelector('#restart').click()); await p.waitForFunction(() => checkFlight().mode === 'fly', null, { timeout: 10000 });
    await fuehren([[0, 5, 170], [0, 3, 70], [0, 3, 30]], 20);
    await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 20000 });
    const crash = await p.evaluate(() => ({ mode: checkFlight().mode, grund: document.querySelector('#reason').textContent, z: checkFlight().position[2], next: checkFlight().next, h: flugTest.karte().hervorgehoben, zurueck: !document.querySelector('#rewind').hidden }));
    pruefe('Aufprall an der Containerwand', crash.mode === 'crash' && /Container/.test(crash.grund) && crash.z > 59 && crash.next === 2 && crash.h === 2, crash);
    await p.evaluate(() => { const D = flugTest.drohne; D.step = function () { this.elapsed += 1 / 360; }; });
    if (crash.zurueck) {
      await p.evaluate(() => document.querySelector('#rewind').click()); await p.waitForTimeout(400);
      const z = await p.evaluate(() => ({ mode: checkFlight().mode, next: checkFlight().next, h: flugTest.karte().hervorgehoben }));
      pruefe('Zurückspulen setzt Tor und Flug zurück', z.mode === 'fly' && z.next === z.h && z.next <= 2, z);
    } else pruefe('Zurückspulen angeboten', false, crash);

    // 5. Training: 65 % Tempo (Spielzeit gegen echte Zeit), Kapitel startet am Kapiteltor. Erst Pause (Esc), dann über »Fluggebiet« ins Menü
    if (await p.evaluate(() => checkFlight().mode === 'fly')) await p.keyboard.press('Escape');
    await p.evaluate(() => document.querySelector('#exit').click()); await p.waitForFunction(() => checkFlight().mode === 'menu', null, { timeout: 5000 });
    const t2 = await p.evaluate(() => {
      document.querySelector('#racing').value = 'learn'; document.querySelector('#racing').onchange?.(); document.querySelector('#chapter').value = '5'; document.querySelector('#chapter').onchange?.();
      return { mode: checkFlight().mode, h: flugTest.karte().hervorgehoben, tafel: flugTest.karte().anzeige };
    });
    await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly', null, { timeout: 10000 });
    const tr = await p.evaluate(async () => { const a = [performance.now(), flugTest.drohne.elapsed]; await new Promise(r => setTimeout(r, 3000)); return { echt: (performance.now() - a[0]) / 1000, spiel: flugTest.drohne.elapsed - a[1], next: checkFlight().next, h: flugTest.karte().hervorgehoben, pos: checkFlight().position }; });
    pruefe('Training: Kapitel 5 und 65 % Tempo', t2.mode === 'menu' && t2.h === 0 && /START/.test(t2.tafel[0]) && tr.next === 5 && tr.h === 5 && Math.abs(tr.spiel / tr.echt - 0.65) < 0.08, { menue: t2, ...tr, anteil: +(tr.spiel / tr.echt).toFixed(3) });
    await p.schliessen();

    // 6. Budget und Bildrate wie auf dem iPhone 16 quer (852 × 393, dreifache Pixeldichte = 2556 × 1179), volle Auflösung (&fest)
    const h = await seite({ viewport: { width: 852, height: 393 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, '&fest');
    await h.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' }); await h.evaluate(() => dispatchEvent(new Event('resize')));
    const blicke = [[[-14, 10, 166], [7, 4, 125], 66], [[0, 5, 170], [0, 4.2, 120], 84], [[0, 6.5, 22], [0, 4.5, -40], 84], [[-30, 22, -50], [40, 6, -150], 66], [[175, 16, -62], [218, 14, 20], 84],
      [[-150, 140, 330], [110, 0, 20], 55], [[22, 9, 104], [-34, 5, 142], 66], [[30, 14, 212], [-22, 6, 255], 66], [[100, 13, -175], [126, 9, -124], 84], [[218, 6, 40], [218, 4, 100], 84], [[90, 300, 30], [90, 0, 29], 84]];
    const budget = [];
    for (const [o, l, f] of blicke) budget.push(await h.evaluate(async ([o, l, f]) => {
      const bild = () => new Promise(r => requestAnimationFrame(r));
      for (let i = 0; i < 12; i++) { kameraTest(o, l, f); await bild(); }
      const g = checkFlight().grafik; return { aufrufe: g.aufrufe, dreiecke: g.dreiecke, leinwand: g.leinwand, texturMB: g.texturMB };
    }, [o, l, f]));
    // Rennflug wie im Spiel: Drohne fliegt mit 45 m/s durch alle Tormitten und schaut in Flugrichtung, Kamera, Schatten, Tafeln und LEDs laufen mit.
    // Ohne Bildratenbremse: die Bildzeit ist das, was ein Bild wirklich kostet
    await h.evaluate(() => { window.__s = [1024, 1024, 1024, 1024, 1024]; setInterval(() => driftSignal(__s, 50), 20); }); await h.waitForTimeout(300);
    await h.evaluate(() => { document.querySelector('#racing').value = 'race'; document.querySelector('#racing').onchange?.(); document.querySelector('#start').click(); });
    await h.waitForFunction(() => checkFlight().mode === 'fly', null, { timeout: 10000 });
    const flug = await h.evaluate(([punkte, v]) => new Promise(ok => {
      const D = flugTest.drohne, L = [0]; for (let k = 1; k < punkte.length; k++) L.push(L[k - 1] + Math.hypot(...punkte[k].map((a, j) => a - punkte[k - 1][j])));
      let s = 0;
      D.step = function () {
        s = Math.min(L.at(-1), s + v / 360); let k = 1; while (k < punkte.length - 1 && L[k] < s) k++;
        const a = punkte[k - 1], b = punkte[k], l = L[k] - L[k - 1], f = Math.min(1, (s - L[k - 1]) / l), r = b.map((x, j) => (x - a[j]) / l), kurs = Math.atan2(-r[0], -r[2]);
        this.p.set(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f); this.v.set(r[0] * v, r[1] * v, r[2] * v); this.speed = v;
        this.q.set(0, Math.sin(kurs / 2), 0, Math.cos(kurs / 2)); this.elapsed += 1 / 360; this.distance += v / 360;
      };
      const zeiten = [], last = [], beginn = performance.now(); let i = 0, vor = beginn;
      const bild = () => {
        const jetzt = performance.now(); if (i > 30) zeiten.push(jetzt - vor); vor = jetzt; i++;
        if (i % 10 === 0) { const g = flugTest.karte().werte({ domElement: document.querySelector('#view'), info: { memory: {}, programs: [] } }); last.push([g.aufrufe || 0, g.dreiecke || 0]); }
        if (checkFlight().mode !== 'fly' || performance.now() - beginn > 60000) {
          const z = [...zeiten].sort((a, b) => a - b), q = x => +z[Math.floor(z.length * x)].toFixed(2);
          return ok({ bilder: z.length, p50: q(.5), p95: q(.95), mittel: +(zeiten.reduce((a, b) => a + b) / zeiten.length).toFixed(2), maxAufrufe: Math.max(...last.map(x => x[0])), maxDreiecke: Math.max(...last.map(x => x[1])), ende: checkFlight().mode, tore: checkFlight().next });
        }
        requestAnimationFrame(bild);
      };
      requestAnimationFrame(bild);
    }), [[[0, 5, 170], ...TORE_ALT.map(t => t.slice(0, 3)), [-37, 5, 274]], 45]);
    const maxA = Math.max(flug.maxAufrufe, ...budget.map(w => w.aufrufe)), maxD = Math.max(flug.maxDreiecke, ...budget.map(w => w.dreiecke));
    pruefe('Budget: höchstens 200 Zeichenaufrufe und 0,8 Mio. Dreiecke je Bild', maxA <= 200 && maxD <= 800000, { maxAufrufe: maxA, maxDreiecke: maxD, blicke: budget.map(w => w.aufrufe + '/' + w.dreiecke), texturMB: budget[0].texturMB });
    pruefe('Bildrate 60/s bei 2556 × 1179 im Rennflug (Median der Bildzeit ≤ 16,7 ms)', budget[0].leinwand[0] === 2556 && budget[0].leinwand[1] === 1179 && flug.ende === 'finish' && flug.p50 <= 16.7, { leinwand: budget[0].leinwand, ...flug });
    await h.schliessen();

    // 7. Rückfall (P7): fehlt der Himmel, kommt die alte Optik mit Warnung, Karte und Rennen bleiben bedienbar
    const fb = await starte(); browser.add(fb);
    const fp = await (await fb.newContext(rechner)).newPage(), warnungen = [];
    // Die absichtlich gesperrte Datei meldet Chrome als Ladefehler, das zählt hier nicht
    fp.on('pageerror', e => fehler.push(e.message)); fp.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|ERR_FAILED/.test(m.text())) fehler.push(m.text().slice(0, 300)); if (m.type() === 'warning') warnungen.push(m.text().slice(0, 200)); });
    await fp.route(/parcours\/himmel\/himmel\.json/, r => r.abort());
    await fp.addInitScript(() => { localStorage.clear(); localStorage.setItem('drift-1', JSON.stringify({ map: 4, profile: 'miniN' })); });
    await fp.goto(url(''));
    await fp.waitForFunction(() => window.checkFlight && checkFlight().place === 4 && document.querySelector('#loading').hidden, null, { timeout: 120000 });
    const rueck = await fp.evaluate(() => ({ neu: !!flugTest.karte().parcours, menue: !document.querySelector('#menu').hidden, tore: flugTest.karte().group.children.filter(m => /^rim/.test(m.name)).length }));
    pruefe('Ohne Himmel: alte Optik mit Warnung statt grauer neuer Optik', !rueck.neu && rueck.menue && rueck.tore > 0 && warnungen.some(w => /alte Optik/.test(w)), { ...rueck, warnungen: warnungen.filter(w => /Parcours/.test(w)) });
    browser.delete(fb); await fb.close();
    pruefe('Keine Konsolenfehler', !fehler.length, fehler.slice(0, 5));
  } finally { for (const b of browser) await b.close(); s.close(); }
  process.exitCode = schlecht ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
