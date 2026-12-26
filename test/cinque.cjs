// Cinque Torri (Kartenplatz 0): Menü, Laden, Startpunkte, Platzhalter, Budget, Bildrate, Aufprall an den Türmen, Lücke zwischen den Türmen, Kartenrand, Landen.
// node test/cinque.cjs [--site=<ordner>] [--nur=menue,startpunkte_frei,…] [--bilder]   (Mac mini über ~/drift/sperre.sh; Bilder nach test/bilder/cinque)
// Jeder Fall druckt OK, FEHLER oder OFFEN (Daten fehlen noch, Fall nicht prüfbar). Rückgabe 1 bei einem FEHLER.
// Lage der Türme: RAHMEN.json (OpenStreetMap, Spielkoordinaten x = E − 732600, z = 5154900 − N, y = H − 2100)
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(','), ablage = path.join(wurzel, 'test/bilder/cinque');
const mitBildern = process.argv.includes('--bilder');
const B = 1280, H = 720, ergebnis = [];
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(22)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 900)); };
const will = f => !nur || nur.includes(f);
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
// Gipfel der Türme [Name, x, z, y]
const TUERME = [['Torre Grande', 1530.9, -237.6, 261], ['Torre Lusy', 1560.2, -316.8, 157], ['Torre Romana', 1531.8, -293.8, 188], ['Torre del Barancio', 1548.1, -304.9, 157],
  ['Torre Quarta Bassa', 1494.4, -394.9, 146], ['Torre Quarta Alta', 1473.8, -375.4, 140], ['Torre Inglese', 1450.9, -414.4, 140], ['Torre Latina', 1446.9, -325.2, 200]];

async function seite(b, port, query, fehler) {
  const p = await (await b.newContext({ viewport: { width: B, height: H }, deviceScaleFactor: 1 })).newPage();
  p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
  await p.goto(`http://127.0.0.1:${port}/index.html?${query}`);
  await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'cinque', null, { timeout: 240000 });
  return p;
}
const bild = async (p, name) => { const png = await p.screenshot(); if (mitBildern) { fs.mkdirSync(ablage, { recursive: true }); fs.writeFileSync(path.join(ablage, name + '.png'), png); } return PNG.sync.read(png); };
const warte = (p, ms = 300) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))))).then(() => p.waitForTimeout(ms));

(async () => {
  const s = await server(site), port = s.address().port, b = await start();
  try {
    // ---------------------------------------------------------------- menue: Knopf sichtbar, Platz 0, Fußzeile mit den Quellen; grafik=alt baut trotzdem die Geländekarte
    if (will('menue')) {
      const b1 = await start(), p = await seite(b1, port, 'map=cinque&test&fest', []), m = await p.evaluate(() => {
        const k = document.querySelector('[data-id="0"]'); return { platz: checkFlight().place, knopf: k?.textContent.trim(), knopfSichtbar: !!k && !k.hidden && k.offsetParent !== null, fuss: document.querySelector('footer')?.textContent ?? '', fussSichtbar: !document.querySelector('footer')?.hidden, starts: karte.starts.map(e => e.label) };
      });
      await b1.close();
      const b2 = await start(), p2 = await seite(b2, port, 'map=cinque&grafik=alt&test&fest', []), alt = await p2.evaluate(() => ({ platz: checkFlight().place, neu: checkFlight().grafik.neu })); await b2.close();
      const ok = m.platz === 0 && /Cinque Torri/.test(m.knopf) && m.knopfSichtbar && /Corradetti/.test(m.fuss) && /OpenStreetMap/.test(m.fuss) && m.fussSichtbar && alt.platz === 0 && alt.neu;
      melde('menue', ok ? 'OK' : 'FEHLER', `Knopf „${m.knopf}“ ${m.knopfSichtbar ? 'sichtbar' : 'VERBORGEN'}, Platz ${m.platz}, Fußzeile ${m.fussSichtbar ? 'sichtbar' : 'verborgen'} (${m.fuss.slice(0, 60)}…), grafik=alt → neu ${alt.neu}, Starts ${m.starts.join(', ')}`, ok ? undefined : { m, alt });
    }
    const fehler = [], t0 = Date.now(), p = await seite(b, port, 'map=cinque&test&fest', fehler), ladezeit = Date.now() - t0;
    if (will('laedt_ohne_fehler')) {
      const g = await p.evaluate(() => ({ ms: checkFlight().grafik.ladezeitMs, kacheln: karte.gelaende ? [karte.gelaende.kacheln.length, karte.gelaende.fein?.kacheln.length ?? 0] : null, eigenes: karte.eigenes && { teile: karte.eigenes.teile, prismen: karte.eigenes.prismen, gipfel: karte.eigenes.gipfel, lifte: karte.eigenes.lifte } }));
      melde('laedt_ohne_fehler', fehler.length ? 'FEHLER' : 'OK', `Ladezeit ${(ladezeit / 1000).toFixed(1)} s (Karte ${g.ms} ms), ${fehler.length} Konsolenfehler, Gelände ${g.kacheln ? g.kacheln.join(' + ') + ' Kacheln' : 'FEHLT'}, Türme ${JSON.stringify(g.eigenes)}`, fehler.length ? fehler : undefined);
    }
    if (will('platzhalter')) { const ph = await p.evaluate(() => checkFlight().grafik.platzhalter); melde('platzhalter', ph.length ? 'OFFEN' : 'OK', ph.length ? `${ph.length} Platzhalter (Lieferungen fehlen)` : 'alle Daten da', ph.length ? ph : undefined); }

    // ---------------------------------------------------------------- startpunkte_frei: kein Treffer, ≥ 0,3 m über dem Boden darunter, in der Karte, nicht über Wasser
    if (will('startpunkte_frei')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain;
        return karte.starts.map(e => {
          const [x, y, z] = e.start; let boden = w.height(x, z);
          for (let h = y - .05; h > boden; h -= .02) if (w.hit(x, h, z, .05)) { boden = h; break; }
          return { label: e.label, y: +y.toFixed(2), frei: !w.hit(x, y, z, .3), ueber: +(y - boden).toFixed(2), rand: Math.round(w.clearance({ x, y, z })), wasser: w.art?.(x, z) === 1 };
        });
      });
      const ok = r.length >= 4 && r.every(e => e.frei && e.ueber >= .3 && e.rand > 30 && !e.wasser);
      melde('startpunkte_frei', ok ? 'OK' : 'FEHLER', r.map(e => `${e.label} ${e.frei ? 'frei' : 'TREFFER'} ${e.ueber} m${e.rand > 30 ? '' : ' RAND ' + e.rand}${e.wasser ? ' WASSER' : ''}`).join(' · '));
    }

    // ---------------------------------------------------------------- dateien_im_budget: geladene Dateien gegen die Budgetregel aus tools/build.cjs
    if (will('dateien_im_budget')) {
      const geladen = await p.evaluate(() => checkFlight().grafik.dateien ?? []), inhalt = JSON.parse(fs.readFileSync(path.join(site, 'assets/inhalt.json'), 'utf8'));
      const regel = require('../tools/build.cjs').kartenRegeln()['Cinque Torri'], nichtGezaehlt = geladen.filter(f => !regel(f.replace(/\.gz$/, ''))), mb = geladen.reduce((a, f) => a + (inhalt[f] ?? 0), 0) / 1048576;
      const gezaehlt = Object.entries(inhalt).filter(([f]) => regel(f.replace(/\.gz$/, ''))), mbRegel = gezaehlt.reduce((a, [, b]) => a + b, 0) / 1048576, ungenutzt = gezaehlt.filter(([f]) => !geladen.includes(f)).map(([f]) => f);
      const groesste = gezaehlt.sort((a, c) => c[1] - a[1]).slice(0, 8).map(([f, n]) => f + ' ' + (n / 1048576).toFixed(1));
      melde('dateien_im_budget', !nichtGezaehlt.length && mbRegel <= 80 ? 'OK' : 'FEHLER', `${geladen.length} Dateien geladen, ${mb.toFixed(1)} MB; Budgetregel zählt ${mbRegel.toFixed(1)} MB (Grenze 80); geladen, aber nicht gezählt: ${nichtGezaehlt.length}; gezählt, nicht geladen: ${ungenutzt.length}`, { groesste, nichtGezaehlt, ungenutzt });
    }

    // ---------------------------------------------------------------- aufprall_tuerme: Strahlen von außen (150 m vor dem Gipfelpunkt) auf jeden Turm, sichtbares Netz (Stufe nah)
    // gegen die Felsscheiben. Gleich = beide innerhalb 0,6 m; Loch im Aufprall = Netz getroffen, Scheibe erst 0,6 m dahinter oder gar nicht; unsichtbare Wand = Scheibe 0,6 m
    // vor dem Netz oder ohne Netz. Treffer unter Gelände + 1 m zählen nicht (dort reichen die Scheiben absichtlich unter den Boden).
    // Dazu ein Flug mit 6 m/s gegen die Torre Grande: Absturz mit dem Namen des Turms
    if (will('aufprall_tuerme')) {
      const r = await p.evaluate(TUERME => {
        const w = karte.terrain, { Raycaster, Vector3 } = karte.werkzeug, f = karte.eigenes?.felsen; if (!f) return null;
        const netze = []; f.traverse(m => { if (m.isMesh && /_nah/.test(m.name + ' ' + (m.parent?.name ?? ''))) netze.push(m); });
        if (!netze.length) f.traverse(m => { if (m.isMesh && !/_(mittel|fern)/.test(m.name + ' ' + (m.parent?.name ?? ''))) netze.push(m); });
        for (const m of netze) { m.updateMatrixWorld(true); m.geometry.computeBoundingBox(); m.geometry.computeBoundingSphere(); }
        const aus = {}, ray = new Raycaster(), L = 300, summe = { n: 0, gleich: 0, loch: 0, wand: 0 };
        // erster Punkt im Aufprall des Felsens entlang des Strahls: grob in 1-m-Schritten mit 0,5 m Radius, dann fein ohne Radius.
        // Bäume, Gebäude und Lifte stehen auch in der Welt, zählen hier aber nicht (sie haben kein Netz der Türme)
        const fels = n => !!n && !/^(Baum|Gebäude|Lift|Kartenrand)/.test(n);
        const fest = (o, d) => {
          for (let s = 0; s <= L; s += 1) if (fels(w.hit(o.x + d.x * s, o.y, o.z + d.z * s, .5))) { for (let t = Math.max(0, s - 1.5); t <= s + 1.5; t += .05) if (fels(w.hit(o.x + d.x * t, o.y, o.z + d.z * t, 0))) return t; }
          return null;
        };
        // Gipfelhöhe aus den Felsscheiben (höchste Scheibe am Gipfelpunkt und 3 m daneben); die Zahl der Tabelle gilt nur, wenn dort keine Scheibe steht
        // (Torre Quarta Bassa stand bis 24.12. mit 120 = Höhe des Fußes in der Tabelle und bekam keinen Strahl)
        const oben = (x, z) => { for (let y = 330; y > w.height(x, z); y -= .25) for (const [dx, dz] of [[0, 0], [3, 0], [-3, 0], [0, 3], [0, -3]]) if (fels(w.hit(x + dx, y, z + dz, 0))) return y; return null; };
        for (const [name, x, z, tabelle] of TUERME) {
          const g = w.height(x, z), gemessen = oben(x, z), gipfel = gemessen ?? tabelle, e = { n: 0, gleich: 0, loch: 0, wand: 0, bsp: [], gipfel: +gipfel.toFixed(1) };
          for (let y = g + 4; y < gipfel - 3; y += Math.max(4, (gipfel - g) / 8)) for (let az = 0; az < 360; az += 30) {
            const a = az * Math.PI / 180, d = new Vector3(-Math.sin(a), 0, Math.cos(a)), o = new Vector3(x - d.x * 150, y, z - d.z * 150);
            ray.set(o, d); ray.far = L; const t = ray.intersectObjects(netze, false)[0]?.distance ?? null, s = fest(o, d);
            if (t == null && s == null) continue;
            if (s != null && s < .05) continue;                    // Ursprung steckt in einem anderen Turm (Netz von innen unsichtbar): nicht zählen
            const erst = Math.min(t ?? 1e9, s ?? 1e9), hx = o.x + d.x * erst, hz = o.z + d.z * erst; if (y < w.height(hx, hz) + 1) continue;
            e.n++;
            if (t != null && s != null && Math.abs(t - s) <= .6) e.gleich++;
            else if (t != null && (s == null || s > t + .6)) { e.loch++; if (e.bsp.length < 4) e.bsp.push(['loch', Math.round(y), az, +(150 - t).toFixed(1), s && +(150 - s).toFixed(1)]); }
            else { e.wand++; if (e.bsp.length < 4) e.bsp.push(['wand', Math.round(y), az, t && +(150 - t).toFixed(1), +(150 - s).toFixed(1)]); }
          }
          aus[name] = e; for (const k of ['n', 'gleich', 'loch', 'wand']) summe[k] += e[k];
        }
        // Anflug mit 6 m/s gegen die Torre Grande auf halber Höhe, Schritte wie die Physik (1/120 s)
        const [, x, z, gipfel] = TUERME[0], y = (w.height(x, z) + gipfel) / 2, V = Vector3, d = { p: new V(x + 60, y, z), v: new V(-6, 0, 0), speed: 6, normal: new V(0, 1, 0) };
        let anflug = ''; for (let i = 0; i < 2400 && !anflug; i++) { d.p.x += d.v.x / 120; anflug = w.check(d); }
        return { aus, summe, anflug, beiX: +(d.p.x - x).toFixed(1), netze: netze.length };
      }, TUERME);
      if (!r) melde('aufprall_tuerme', 'OFFEN', 'felsen/felsen.glb fehlt – nicht prüfbar');
      else {
        // Beispiele: [Art, y, Azimut des Strahls, Abstand Netz vom Gipfelpunkt, Abstand Scheibe vom Gipfelpunkt]
        const { summe: S } = r, ok = S.n > 100 && S.loch <= S.n * .02 && S.wand <= S.n * .05 && r.anflug && r.anflug !== 'Kartenrand';
        // Jeder Turm muss Strahlen bekommen (sonst ist sein Gipfel falsch eingetragen und der Turm ungeprüft)
        const ohne = Object.entries(r.aus).filter(([, e]) => !e.n).map(([n]) => n);
        melde('aufprall_tuerme', S.n ? ok && !ohne.length ? 'OK' : 'FEHLER' : 'OFFEN', `${S.n} Strahlen auf ${r.netze} Netze: ${S.gleich} gleich, ${S.loch} Loch im Aufprall, ${S.wand} unsichtbare Wand${ohne.length ? ', OHNE Strahlen: ' + ohne.join(', ') : ''} · Anflug Torre Grande: ${r.anflug || 'KEIN Aufprall'} ${r.beiX} m vor der Achse`,
          Object.fromEntries(Object.entries(r.aus).map(([n, e]) => [n, [e.n, e.gleich, e.loch, e.wand, 'Gipfel y ' + e.gipfel, e.bsp]])));
      }
    }

    // ---------------------------------------------------------------- luecke_frei: zwischen je zwei Türmen eine gerade Bahn quer zur Verbindungslinie, 1,5 m Abstand zu jeder Felsscheibe
    // und kein sichtbares Netz im Rohr (Strahlen in der Bahn und 1,5 m daneben). Mindestens eine Lücke muss frei sein (Torre Grande / Torre Romana ist die bekannte)
    if (will('luecke_frei')) {
      const r = await p.evaluate(TUERME => {
        const w = karte.terrain, { Raycaster, Vector3 } = karte.werkzeug, f = karte.eigenes?.felsen; if (!f || !w.grid?.size) return null;
        const netze = []; f.traverse(m => { if (m.isMesh && /_nah/.test(m.name + ' ' + (m.parent?.name ?? ''))) netze.push(m); });
        if (!netze.length) f.traverse(m => { if (m.isMesh && !/_(mittel|fern)/.test(m.name + ' ' + (m.parent?.name ?? ''))) netze.push(m); });
        const paare = [[0, 2], [0, 1], [2, 3], [4, 5], [5, 7], [2, 7], [6, 4]], aus = [], ray = new Raycaster();
        // Abstand 1,5 m: w.hit sieht nur die eigene 12-m-Zelle (Scheiben sind dort mit 0,25 m Rand eingetragen); die Nachbarzellen im Umkreis fragt die Prüfung selbst ab
        const nahe = (x, z, pts, r) => {
          let drin = false;
          for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
            const [o, l] = pts[i], [c, u] = pts[j], fx = c - o, fz = u - l;
            if (l > z !== u > z && x < (z - l) * fx / fz + o) drin = !drin;
            const m = Math.min(1, Math.max(0, ((x - o) * fx + (z - l) * fz) / (fx * fx + fz * fz || 1)));
            if ((x - o - fx * m) ** 2 + (z - l - fz * m) ** 2 <= r * r) return true;
          }
          return drin;
        };
        const trifft = (x, y, z, r) => {
          if (w.hit(x, y, z, r)) return true;
          for (let i = Math.floor((x - r) / 12); i <= Math.floor((x + r) / 12); i++) for (let j = Math.floor((z - r) / 12); j <= Math.floor((z + r) / 12); j++)
            for (const o of w.grid.get(i * 1e4 + j) ?? []) if (o.low < y + r && y - r < o.high && nahe(x, z, o.points, r)) return true;
          return false;
        };
        for (const [i, j] of paare) {
          const A = TUERME[i], C = TUERME[j], l = Math.hypot(C[1] - A[1], C[2] - A[2]), qx = -(C[2] - A[2]) / l, qz = (C[1] - A[1]) / l;
          // Lage der Bahn auf der Verbindungslinie: erst die Mitte, dann t = 0,3 … 0,95 (die Mitte Grande/Romana liegt im Fuß der Torre Grande, frei ist die Bahn bei t ≈ 0,7–0,85)
          let gefunden = null, mx = 0, mz = 0;
          for (const t of [.5, .3, .35, .4, .45, .55, .6, .65, .7, .75, .8, .85, .9, .95]) {
          if (gefunden) break;
          mx = A[1] + (C[1] - A[1]) * t; mz = A[2] + (C[2] - A[2]) * t;
          for (let hoch = 6; hoch <= 60 && !gefunden; hoch += 3) {
            const y = Math.max(w.height(mx, mz), w.height(mx - qx * 40, mz - qz * 40), w.height(mx + qx * 40, mz + qz * 40)) + hoch; let frei = true, n = 0;
            for (let s = -40; s <= 40 && frei; s += .25) { n++; const x = mx + qx * s, z = mz + qz * s; if (y - w.height(x, z) < 1.5 || trifft(x, y, z, 1.5)) frei = false; }
            if (!frei) continue;
            // sichtbar frei: Strahlen entlang der Bahn in der Mitte und versetzt um 1,5 m (seitlich und oben/unten)
            const d = new Vector3(qx, 0, qz), seite = new Vector3(-qz, 0, qx);
            for (const [u, v] of [[0, 0], [1.5, 0], [-1.5, 0], [0, 1.5], [0, -1.5]]) { ray.set(new Vector3(mx - qx * 40, y + v, mz - qz * 40).addScaledVector(seite, u), d); ray.far = 80; if (ray.intersectObjects(netze, false).length) frei = false; }
            if (frei) gefunden = { y: +y.toFixed(1), ueberGrund: hoch, breite: null, n, t };
          }
          }
          // Breite der Lücke auf dieser Höhe: wie weit die Bahn seitlich verschoben werden kann
          if (gefunden) { let breite = 0; for (const sgn of [1, -1]) for (let u = .5; u < 30; u += .5) { const x0 = mx + sgn * u * (C[1] - A[1]) / l, z0 = mz + sgn * u * (C[2] - A[2]) / l; let ok = true; for (let s = -40; s <= 40 && ok; s += .5) if (w.hit(x0 + qx * s, gefunden.y, z0 + qz * s, .155)) ok = false; if (!ok) break; breite += .5; } gefunden.breite = breite + .31; }
          aus.push([A[0] + ' / ' + C[0], gefunden]);
        }
        return aus;
      }, TUERME);
      if (!r) melde('luecke_frei', 'OFFEN', 'felsen/felsen.glb oder Felsscheiben fehlen – nicht prüfbar');
      else {
        const frei = r.filter(([, g]) => g), ok = frei.length >= 1 && frei.some(([, g]) => g.breite >= 3);
        melde('luecke_frei', ok ? 'OK' : 'FEHLER', r.map(([n, g]) => `${n}: ${g ? `frei bei t ${g.t} auf y ${g.y} (${g.ueberGrund} m über Grund), Bahn ${g.breite.toFixed(1)} m breit` : 'zu'}`).join(' · '));
      }
    }

    // ---------------------------------------------------------------- kartenrand: check() meldet den Rand erst jenseits der Grenze, die Decke ebenso; vom Rand nach außen kein Himmel unter dem Horizont
    if (will('kartenrand')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, [bx, bz] = w.bounds, [cx, cz] = w.center, aus = {};
        const probe = (x, z, y) => w.check({ p: new V(x, y ?? w.height(x, z) + 30, z), v: new V(0, 0, 0), speed: 0, normal: new V(0, 1, 0) });
        for (const [n, x, z] of [['ost', cx + bx, cz], ['west', cx - bx, cz], ['nord', cx, cz - bz], ['sued', cx, cz + bz]]) {
          const ix = Math.sign(x - cx), iz = Math.sign(z - cz); aus[n] = [probe(x - ix * 5, z - iz * 5) || 'frei', probe(x + ix * 1, z + iz * 1)];
        }
        aus.decke = [probe(1100, 1300, w.ceiling - 2) || 'frei', probe(1100, 1300, w.ceiling + 1), w.ceiling];
        return aus;
      });
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const loecher = [];
      const W = await p.evaluate(() => ({ b: karte.terrain.bounds, c: karte.terrain.center }));
      for (let [name, x, z, rx, rz] of [['ost', W.c[0] + W.b[0] - 10, W.c[1], 1, 0], ['west', W.c[0] - W.b[0] + 10, W.c[1], -1, 0], ['nord', 0, W.c[1] - W.b[1] + 10, 0, -1], ['sued', 0, W.c[1] + W.b[1] - 10, 0, 1]]) {
        // Ort am Rand, an dem über 5 … 25 m nichts steht (im Wald stünde die Kamera sonst in einer Krone und hielte Laub für Himmel)
        const [qx, qz, y] = await p.evaluate(([x, z, rx, rz]) => {
          const w = karte.terrain, frei = (a, c) => { const g = w.height(a, c); for (let k = 5; k <= 25; k += 1) if (w.hit(a, g + k, c, 4)) return null; return g + 5; };
          for (const s of [0, 60, -60, 120, -120, 240, -240, 400, -400, 600, -600, 900, -900]) { const a = x + rz * s, c = z + rx * s, y = frei(a, c); if (y !== null) return [a, c, y]; }
          return [x, z, w.height(x, z) + 30];
        }, [x, z, rx, rz]);
        x = qx; z = qz;
        // Himmelsfarbe: derselbe Ort, Blick 50° nach oben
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

    // ---------------------------------------------------------------- landen: Wiese am Rifugio Cinque Torri sanft = gelandet, hart oder schnell = Absturz; Geröllhang über 30° = Hang;
    // Gipfelfläche eines Turms (felsen/gipfel.json oder oberste Scheibe) wie Gelände; Wand eines Turms bleibt Absturz
    if (will('landen')) {
      const r = await p.evaluate(TUERME => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, aus = {};
        const pruef = (x, y, z, vx = 0, vy = -.3, vz = 0) => { const e = { p: new V(x, y, z), v: new V(vx, vy, vz), speed: Math.hypot(vx, vy, vz), normal: new V(0, 1, 0) }; const t = w.check(e); return [t || 'gelandet', +e.p.y.toFixed(3)]; };
        // Wiese: flach (unter 6°), frei, kein Wasser, nahe der Hütte
        let wiese = null;
        for (let r = 5; r < 220 && !wiese; r += 3) for (let a = 0; a < 360 && !wiese; a += 10) { const x = 1754.6 + r * Math.cos(a * Math.PI / 180), z = -147.9 + r * Math.sin(a * Math.PI / 180); if (w.neigung(x, z) < 6 && w.art?.(x, z) !== 1 && !w.hit(x, w.height(x, z) + 1, z, 1)) wiese = [x, z]; }
        if (wiese) {
          const [x, z] = wiese, y = w.height(x, z), sanft = pruef(x, y + .155 - .002, z), danach = pruef(x, sanft[1], z, 0, -.01), hart = pruef(x, y + .155 - .002, z, 0, -2.2), schnell = pruef(x, y + .155 - .002, z, 3, -.2);
          aus.wiese = { ort: [+x.toFixed(1), +z.toFixed(1), +y.toFixed(2), +w.neigung(x, z).toFixed(1)], sanft: sanft[0], danach: danach[0], hart: hart[0], schnell: schnell[0], anzeige: +((y + 1.5) - w.height(x, z, y + 1.5)).toFixed(2) };
        }
        // Geröll: 33–45° im Umkreis von 400 m um die Türme
        let hang = null; for (let x = 1100; x < 1900 && !hang; x += 4) for (let z = -700; z < 100 && !hang; z += 4) { const n = w.neigung(x, z); if (n > 33 && n < 45 && w.art?.(x, z) !== 1 && !w.hit(x, w.height(x, z) + 1, z, .5)) hang = [x, z, n]; }
        aus.hang = hang ? [pruef(hang[0], w.height(hang[0], hang[1]) + .154, hang[1])[0], +hang[2].toFixed(1)] : ['kein Hang gefunden'];
        // Gipfel: landbare Flächen mit Namen Fels oder Turmname
        const alle = [...new Set([...(w.flaechen?.values() ?? [])].flat())].filter(e => e.name !== 'Gebäude' && e.name !== 'Turm');
        const gipfel = alle.sort((a, c) => c.o - a.o)[0];
        if (gipfel) {
          let st = null; for (let x = gipfel.x0 + .3; x < gipfel.x1 && !st; x += .3) for (let z = gipfel.z0 + .3; z < gipfel.z1 && !st; z += .3) if (Math.abs(w.height(x, z, gipfel.o + .01) - gipfel.o) < 1e-3 && !w.hit(x, gipfel.o + .155 + .4, z, .3)) st = [x, z];
          aus.gipfel = st ? { name: gipfel.name, ort: [+st[0].toFixed(1), +st[1].toFixed(1), +gipfel.o.toFixed(1)], sanft: pruef(st[0], gipfel.o + .155 - .002, st[1])[0], hart: pruef(st[0], gipfel.o + .155 - .002, st[1], 0, -2.2)[0] } : { name: gipfel.name, ort: 'keine freie Stelle' };
        }
        // Wand: langsam seitlich gegen die Torre Grande auf halber Höhe
        const [, tx, tz, ty] = TUERME[0], y = (w.height(tx, tz) + ty) / 2; let wand = null;
        for (let s = 40; s > 0 && !wand; s -= .05) if (w.hit(tx + s, y, tz, .155)) wand = pruef(tx + s, y, tz, -.3, 0)[0];
        aus.wand = wand ?? 'keine Scheibe'; aus.gelaende = !!karte.gelaende;
        return aus;
      }, TUERME);
      const wieseOk = r.wiese && r.wiese.sanft === 'gelandet' && r.wiese.danach === 'gelandet' && r.wiese.hart !== 'gelandet' && r.wiese.schnell !== 'gelandet' && Math.abs(r.wiese.anzeige - 1.5) < .01, hangOk = r.hang[0] === 'Hang';
      const gipfelOk = !r.gipfel || r.gipfel.sanft === 'gelandet' && r.gipfel.hart !== 'gelandet', wandOk = r.wand === 'keine Scheibe' || r.wand !== 'gelandet';
      // Ohne Gelände (hoehe.bin fehlt) gibt es keinen Hang: dann nur offen
      const zustand = wieseOk && hangOk && gipfelOk && wandOk ? r.gipfel && r.wand !== 'keine Scheibe' ? 'OK' : 'OFFEN' : wieseOk && !r.gelaende && r.hang[0] === 'kein Hang gefunden' ? 'OFFEN' : 'FEHLER';
      melde('landen', zustand, (r.wiese ? `Wiese (${r.wiese.ort}) sanft ${r.wiese.sanft}, liegt ${r.wiese.danach}, 2,2 m/s Sinken ${r.wiese.hart}, 3 m/s ${r.wiese.schnell}, Anzeige ${r.wiese.anzeige} m` : 'keine Wiese gefunden')
        + ` · Geröll ${r.hang.join(' bei ')}° · Gipfel ${r.gipfel ? `${r.gipfel.name} (${r.gipfel.ort}) sanft ${r.gipfel.sanft}, hart ${r.gipfel.hart}` : 'keine landbare Fläche (gipfel.json/kollision.json fehlen)'} · Wand ${r.wand}`);
    }

    // ---------------------------------------------------------------- budget_raster: 25 Orte (davon 5 an den Türmen) × 4 Höhen × 8 Richtungen
    if (will('budget_raster')) {
      const aus = { max: { aufrufe: 0, dreiecke: 0, texturMB: 0 }, wo: {}, ueber: [] }, orte = [];
      for (const x of [-2000, -1000, 0, 1000, 2000]) for (const z of [-1600, -700, 250, 1200, 2100]) orte.push([x, z]);
      orte.splice(12, 1, [1500, -300]); orte.splice(13, 1, [1700, -160]); orte.splice(6, 1, [1170, -128]); orte.splice(18, 1, [1100, 1300]); orte.splice(7, 1, [1420, -420]);
      for (const [x, z] of orte) for (const h of [2, 20, 80, 250]) {
        const y = await p.evaluate(([x, z, h]) => karte.terrain.height(x, z) + h, [x, z, h]);
        for (let r = 0; r < 8; r++) {
          const a = r * Math.PI / 4; await p.evaluate(([e, l]) => kameraTest(e, l, 66, .2), [[x, y, z], [x + Math.sin(a) * 100, y - 12, z - Math.cos(a) * 100]]);
          await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))));
          const g = await p.evaluate(() => checkFlight().grafik);
          for (const k of ['aufrufe', 'dreiecke', 'texturMB']) if (g[k] > aus.max[k]) { aus.max[k] = g[k]; aus.wo[k] = [x, z, h, r * 45]; }
          if (g.dreiecke > 1.5e6 || g.aufrufe > 300) aus.ueber.push([x, z, h, r * 45, Math.round(g.dreiecke / 1e3), g.aufrufe]);
        }
      }
      const ok = aus.max.aufrufe <= 300 && aus.max.dreiecke <= 1.5e6 && aus.max.texturMB <= 400;
      melde('budget_raster', ok ? 'OK' : 'FEHLER', `höchstens ${aus.max.aufrufe} Aufrufe, ${(aus.max.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${aus.max.texturMB} MB Textur (800 Blicke), ${aus.ueber.length} Blicke über 1,5 Mio. Dreiecke oder 300 Aufrufe`, { wo: aus.wo, ueber: aus.ueber.sort((a, b) => b[4] - a[4]).slice(0, 12) });
    }

    // ---------------------------------------------------------------- bildrate: 20 s Flug um die Türme, über die Wiese am Rifugio und hinauf Richtung Nuvolau
    if (will('bildrate')) {
      const r = await p.evaluate(() => new Promise(fertig => {
        const w = karte.terrain, t0 = performance.now(), zeiten = []; let vor = t0;
        const schritt = jetzt => {
          const t = (jetzt - t0) / 20000, a = t * Math.PI * 2, x = 1500 + Math.sin(a) * 260, z = -280 + Math.cos(a) * 300, y = Math.max(w.height(x, z) + 18, 200 - 120 * Math.cos(a * 2));
          kameraTest([x, y, z], [x + Math.cos(a) * 60, y - 10, z - Math.sin(a) * 60], 84, .2); zeiten.push(jetzt - vor); vor = jetzt;
          if (t < 1) requestAnimationFrame(schritt); else { zeiten.shift(); const mittel = zeiten.reduce((s, v) => s + v, 0) / zeiten.length; fertig({ fps: 1000 / mittel, ms: mittel, langsam: zeiten.filter(v => v > 25).length }); }
        };
        requestAnimationFrame(schritt);
      }));
      melde('bildrate', r.fps >= 58 ? 'OK' : 'FEHLER', `${r.fps.toFixed(1)} Bilder/s im Mittel (${r.ms.toFixed(1)} ms), ${r.langsam} Bilder über 25 ms`);
    }
  } finally { await b.close(); s.close(); }
  process.exit(ergebnis.some(e => e[1] === 'FEHLER') ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
