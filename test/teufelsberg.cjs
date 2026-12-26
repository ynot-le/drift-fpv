// Teufelsberg (Kartenplatz 2): Laden, Menü, Startpunkte, Platzhalter, Budget, Bildrate, Aufprall, Innenflug, Kartenrand, Bäume.
// node test/teufelsberg.cjs [--site <ordner>] [--nur=menue,startpunkte_frei,…] [--bilder]   (Mac mini; Bilder nach test/bilder/teufelsberg)
// Jeder Fall druckt OK, FEHLER oder OFFEN (Daten fehlen noch, Fall nicht prüfbar). Rückgabe 1 bei einem FEHLER.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(','), ablage = path.join(wurzel, 'test/bilder/teufelsberg');
const mitBildern = process.argv.includes('--bilder');
const B = 1280, H = 720, ergebnis = [];
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(22)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 900)); };
const will = f => !nur || nur.includes(f);
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });

async function seite(b, port, query, fehler) {
  const p = await (await b.newContext({ viewport: { width: B, height: H }, deviceScaleFactor: 1 })).newPage();
  p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
  await p.goto(`http://127.0.0.1:${port}/index.html?${query}`);
  await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'teufelsberg', null, { timeout: 240000 });
  return p;
}
const bild = async (p, name) => { const png = await p.screenshot(); if (mitBildern) { fs.mkdirSync(ablage, { recursive: true }); fs.writeFileSync(path.join(ablage, name + '.png'), png); } return PNG.sync.read(png); };
const warte = (p, ms = 300) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))))).then(() => p.waitForTimeout(ms));

(async () => {
  const s = await server(site), port = s.address().port, b = await start();
  try {
    // ---------------------------------------------------------------- menue + laedt_ohne_fehler
    if (will('menue')) {
      const b1 = await start(), p = await seite(b1, port, 'map=teufelsberg&test&fest', []), m = await p.evaluate(() => ({ platz: checkFlight().place, knopf: document.querySelector('[data-id="2"]')?.textContent.trim(), fuss: document.querySelector('footer')?.textContent ?? '', fussSichtbar: !document.querySelector('footer')?.hidden }));
      await b1.close();
      // ?map=teufelsberg&grafik=alt: eigener Browser nach der Hauptseite (zwei Karten gleichzeitig sprengen den GPU-Speicher)
      const b2 = await start(), f2 = [], p2 = await seite(b2, port, 'map=teufelsberg&grafik=alt&test&fest', f2), alt = await p2.evaluate(() => ({ platz: checkFlight().place, neu: checkFlight().grafik.neu })); await b2.close();
      const ok = m.platz === 2 && /Teufelsberg/.test(m.knopf) && /Geoportal/.test(m.fuss) && m.fussSichtbar && alt.platz === 2 && alt.neu;
      melde('menue', ok ? 'OK' : 'FEHLER', `Knopf „${m.knopf}“, Platz ${m.platz}, Fußzeile ${m.fussSichtbar ? 'sichtbar' : 'verborgen'}, grafik=alt → neu ${alt.neu}`, ok ? undefined : { m, alt });
    }
    const fehler = [], t0 = Date.now(), p = await seite(b, port, 'map=teufelsberg&test&fest', fehler), ladezeit = Date.now() - t0;
    if (will('laedt_ohne_fehler')) melde('laedt_ohne_fehler', fehler.length ? 'FEHLER' : 'OK', `Ladezeit ${(ladezeit / 1000).toFixed(1)} s (Karte ${await p.evaluate(() => checkFlight().grafik.ladezeitMs)} ms), ${fehler.length} Konsolenfehler`, fehler.length ? fehler : undefined);
    if (will('keine_platzhalter')) { const ph = await p.evaluate(() => checkFlight().grafik.platzhalter); melde('keine_platzhalter', ph.length ? 'OFFEN' : 'OK', ph.length ? `${ph.length} Platzhalter (Lieferungen fehlen)` : 'alle Daten da', ph.length ? ph : undefined); }

    // ---------------------------------------------------------------- startpunkte_frei: kein Treffer, ≥ 0,3 m über dem Boden darunter
    if (will('startpunkte_frei')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain;
        return karte.starts.map(e => {
          const [x, y, z] = e.start; let boden = w.height(x, z);
          for (let h = y - .05; h > boden; h -= .02) if (w.hit(x, h, z, .05)) { boden = h; break; }
          return { label: e.label, y: +y.toFixed(2), frei: !w.hit(x, y, z, .3), ueber: +(y - boden).toFixed(2) };
        });
      });
      const ok = r.length >= 5 && r.every(e => e.frei && e.ueber >= .3);
      melde('startpunkte_frei', ok ? 'OK' : 'FEHLER', r.map(e => `${e.label} ${e.frei ? 'frei' : 'TREFFER'} ${e.ueber} m`).join(' · '));
    }

    // ---------------------------------------------------------------- aufprall: Hang, Wand Hauptbau, Radom Turm, Baumstamm, Wasser
    if (will('aufprall')) {
      // Hauptbau: das größte Prisma mit Oberkante am Hauptdach (101,2 m) aus kollision.json, Probe 3 m unter dem Dach in seiner Mitte
      const kdatei = ['', '.gz'].map(e => path.join(site, 'assets/teufelsberg/gebaeude/kollision.json' + e)).find(f => fs.existsSync(f));
      let wand = null;
      if (kdatei) {
        const roh = fs.readFileSync(kdatei), liste = JSON.parse((kdatei.endsWith('.gz') ? require('zlib').gunzipSync(roh) : roh).toString());
        const flaeche = pts => Math.abs(pts.reduce((s, [x, z], i) => { const [u, v] = pts[(i + 1) % pts.length]; return s + x * v - u * z; }, 0) / 2);
        const haupt = liste.filter(([, , o]) => o > 99 && o < 103).sort((a, c) => flaeche(c[0]) - flaeche(a[0]))[0];
        if (haupt) { const n = haupt[0].length; wand = [haupt[0].reduce((s, q) => s + q[0], 0) / n, haupt[2] - 3, haupt[0].reduce((s, q) => s + q[1], 0) / n]; }
      }
      const r = await p.evaluate(wand => {
        const w = karte.terrain, g = karte.gelaende, d = flugTest.drohne, V = karte.werkzeug.Vector3, aus = {};
        const probe = (x, y, z, vy = -.3, speed = .3) => w.check({ p: new V(x, y, z), v: new V(0, vy, 0), speed, normal: new V(0, 1, 0) });
        // Hang: steilste Stelle bei 35 ± 5 Grad im Wald westlich des Plateaus
        let hang = null; for (let x = -400; x < 300 && !hang; x += 3) for (let z = -500; z < 200 && !hang; z += 3) { const n = w.neigung(x, z); if (n > 33 && n < 40 && !w.art(x, z) && !w.hit(x, w.height(x, z) + 1, z, .5)) hang = [x, z, n]; }
        aus.hang = hang ? [probe(hang[0], w.height(hang[0], hang[1]) + .154, hang[1]), +hang[2].toFixed(1)] : ['kein Hang gefunden'];
        // flach und ruhig: Landung (kein Absturz)
        let flach = null; for (let x = 450; x < 560 && !flach; x += 2) for (let z = -650; z < -560 && !flach; z += 2) if (w.neigung(x, z) < 8 && !w.hit(x, w.height(x, z) + 1, z, .5)) flach = [x, z];
        const fl = flach && { p: new V(flach[0], w.height(flach[0], flach[1]) + .154, flach[1]), v: new V(0, -.3, 0), speed: .3, normal: new V(0, 1, 0) };
        aus.landung = flach ? [w.check(fl) || 'gelandet', +(fl.p.y - w.height(flach[0], flach[1])).toFixed(3)] : ['keine flache Stelle'];
        // Hub: schnelles Anheben um mehr als 2 cm in einem Physikschritt
        aus.hub = flach ? probe(flach[0], w.height(flach[0], flach[1]) + .155 - .06, flach[1], 0, 1) : 'keine flache Stelle';
        aus.wasser = [w.art(-528, 610), probe(-528, w.height(-528, 610) + .154, 610)];
        aus.radom = karte.kugeln.length ? karte.kugeln.map(k => [k.name, probe(k.mitte[0], k.mitte[1] + k.radius, k.mitte[2], -.3, .3), w.hit(k.mitte[0], k.mitte[1] + k.radius + 2, k.mitte[2], .155)]) : 'keine Kugelschalen';
        aus.wand = wand ? w.hit(...wand, .155) || 'Mitte des Hauptbaus frei (' + wand.map(v => v.toFixed(1)) + ')' : 'kollision.json fehlt';
        const baum = karte.baeume?.alle.find(t => Math.hypot(t[0] - 100, t[1] + 300) < 200 && t[2] > 12);
        aus.stamm = baum ? w.hit(baum[0], baum[6] + 1, baum[1], .155) : 'kein Baum';
        return aus;
      }, wand);
      const ok = r.hang[0] === 'Hang' && r.landung[0] === 'gelandet' && r.hub === 'Hang' && r.wasser[0] === 1 && r.wasser[1] === 'Wasser' && /Baum/.test(r.stamm) && (typeof r.radom === 'string' || r.radom.every(k => k[1] === 'Radom' && !k[2])) && /Gebäude|Turm/.test(r.wand);
      const offen = typeof r.radom === 'string' || !/Gebäude|Turm/.test(r.wand);
      melde('aufprall', ok ? 'OK' : offen && r.hang[0] === 'Hang' && r.landung[0] === 'gelandet' && r.wasser[1] === 'Wasser' ? 'OFFEN' : 'FEHLER', `Hang ${r.hang.join(' bei ')}°, Landung ${r.landung.join(' / ')} m, Hub ${r.hub}, Wasser ${r.wasser.join('/')}, Stamm ${r.stamm}, Wand ${r.wand}`, r.radom);
    }

    // ---------------------------------------------------------------- landen: Hauptdach, Kuppelboden, Turmdecke wie Gelände; Wand bleibt Absturz; Höhenanzeige über der Fläche
    if (will('landen')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, aus = {}, alle = [...new Set([...(w.flaechen?.values() ?? [])].flat())];
        const pruef = (x, y, z, vx = 0, vy = -.3, vz = 0) => { const e = { p: new V(x, y, z), v: new V(vx, vy, vz), speed: Math.hypot(vx, vy, vz), normal: new V(0, 1, 0) }; const t = w.check(e); return [t || 'gelandet', +e.p.y.toFixed(3)]; };
        // freie Stelle auf einer landbaren Fläche: Höhe dort = Oberkante, darüber 0,4 m frei
        const stelle = (name, o) => { for (const e of alle) { if (e.name !== name || Math.abs(e.o - o) > .05) continue; for (let x = e.x0 + .5; x < e.x1; x += .5) for (let z = e.z0 + .5; z < e.z1; z += .5) if (Math.abs(w.height(x, z, e.o + .01) - e.o) < 1e-3 && w.auf === name && !w.hit(x, e.o + .155 + .4, z, .3)) return [x, z, e.o, e]; } return null; };
        for (const [fall, name, o] of [['hauptdach', 'Gebäude', 101.2], ['kuppelboden', 'Turm', 127.2], ['turmdecke', 'Turm', 111.576]]) {
          const st = stelle(name, o); if (!st) { aus[fall] = null; continue; }
          const [x, z, y] = st, sanft = pruef(x, y + .155 - .002, z), danach = pruef(x, sanft[1], z, 0, -.01), hart = pruef(x, y + .155 - .002, z, 0, -2.2), schnell = pruef(x, y + .155 - .002, z, 3, -.2);
          aus[fall] = { ort: [+x.toFixed(1), +z.toFixed(1), +y.toFixed(2)], sanft, danach, hart: hart[0], schnell: schnell[0], anzeige: +((y + 1.5) - w.height(x, z, y + 1.5)).toFixed(2) };
        }
        // Wand des Hauptbaus: Kantenmitte, 0,1 m außerhalb, 3 m unter dem Dach langsam dagegen; am Dachrand 5 cm zu tief (Hub) ebenfalls Absturz
        const haupt = alle.filter(e => e.name === 'Gebäude' && Math.abs(e.o - 101.2) < .05).sort((a, b) => (b.x1 - b.x0) * (b.z1 - b.z0) - (a.x1 - a.x0) * (a.z1 - a.z0))[0];
        if (haupt) {
          const P = haupt.p, n = P.length, mx = P.reduce((s, q) => s + q[0], 0) / n, mz = P.reduce((s, q) => s + q[1], 0) / n; let wand = null;
          for (let i = 0; i < n && !wand; i++) { const a = P[i], b = P[(i + 1) % n], kx = (a[0] + b[0]) / 2, kz = (a[1] + b[1]) / 2, l = Math.hypot(kx - mx, kz - mz), x = kx + (kx - mx) / l * .1, z = kz + (kz - mz) / l * .1; if (!w.hit(x, haupt.o - 3, z, 0) && w.hit(x, haupt.o - 3, z, .155)) wand = [x, z]; }
          if (wand) { aus.wand = pruef(wand[0], haupt.o - 3, wand[1], .3, 0)[0]; aus.dachkante = pruef(wand[0], haupt.o + .155 - .05, wand[1], .3, 0)[0]; }
        }
        // Höhenanzeige an den Startpunkten Hauptdach und Oberste Kuppel (game.js B8: y − height(x, z, y))
        aus.starts = karte.starts.filter(e => /Hauptdach|Kuppel/.test(e.label)).map(e => [e.label, +(e.start[1] - w.height(e.start[0], e.start[2], e.start[1])).toFixed(2)]);
        return aus;
      });
      const ok = ['hauptdach', 'kuppelboden', 'turmdecke'].every(f => r[f] && r[f].sanft[0] === 'gelandet' && r[f].danach[0] === 'gelandet' && r[f].hart !== 'gelandet' && r[f].schnell !== 'gelandet' && Math.abs(r[f].anzeige - 1.5) < .01)
        && r.wand === 'Gebäude' && r.dachkante === 'Gebäude' && r.starts.every(([, a]) => a > .9 && a < 1.6);
      melde('landen', ok ? 'OK' : 'FEHLER', ['hauptdach', 'kuppelboden', 'turmdecke'].map(f => r[f] ? `${f} (${r[f].ort}) sanft ${r[f].sanft.join(' ')}, liegt ${r[f].danach[0]}, 2,2 m/s Sinken ${r[f].hart}, 3 m/s ${r[f].schnell}, Anzeige ${r[f].anzeige} m` : f + ' keine Stelle').join(' · ') + ` · Wand langsam ${r.wand}, Dachkante 5 cm zu tief ${r.dachkante} · Anzeige am Start ${r.starts.map(s => s.join(' ')).join(', ')}`);
    }

    // ---------------------------------------------------------------- kugel_oeffnung: Öffnungen nach F1 an einer erzeugten Kuppel (Kegel bleiben gültig)
    if (will('kugel_oeffnung')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, M = [600, 300, 600], R = 10, rad = a => a * Math.PI / 180, ecke = a => [Math.sin(rad(20)) * Math.cos(rad(a)), Math.sin(rad(20)) * Math.sin(rad(a)), Math.cos(rad(20))];
        const k = w.kugel({ name: 'Probe', mitte: M, radius: R, dicke: .3, untenY: -1e9, oeffnungen: [[ecke(90), ecke(210), ecke(330)]], rand: .06, loecher: [{ richtung: [1, 0, 0], winkelGrad: 10 }] });
        // Punkt auf der Hülle in Richtung: von der Öffnungsmitte (0, 0, 1) um a Grad zur Kantenmitte (Richtung −y, Kante zwischen 210° und 330°) gekippt
        const auf = a => [M[0], M[1] - Math.sin(rad(a)) * R, M[2] + Math.cos(rad(a)) * R], frei = a => w.hit(...auf(a), .155) || 'frei';
        const aus = { mitte: frei(0), innen8: frei(7), rand9: frei(9.3), aussen: frei(14), membran: w.hit(M[0], M[1] + R, M[2], .155) || 'frei', kegel: w.hit(M[0] + R, M[1], M[2], .155) || 'frei', innenRaum: w.hit(M[0], M[1], M[2] + 5, .155) || 'frei' };
        karte.kugeln.splice(karte.kugeln.indexOf(k), 1); return aus;
      });
      const ok = r.mitte === 'frei' && r.innen8 === 'frei' && r.rand9 === 'Probe' && r.aussen === 'Probe' && r.membran === 'Probe' && r.kegel === 'frei' && r.innenRaum === 'frei';
      melde('kugel_oeffnung', ok ? 'OK' : 'FEHLER', `Öffnung (Dreieck, 20° Umkreis, Inkreis ~10°): Mitte ${r.mitte}, 7° ${r.innen8}, 9,3° (unter Drohnenradius + Rand an der Kante) ${r.rand9}, 14° ${r.aussen}; Membran ${r.membran}, Kegelloch ${r.kegel}, Kugelinneres ${r.innenRaum}`);
    }

    // ---------------------------------------------------------------- radom_sichtbar_gleich: Strahlen von außen auf jede Hülle, sichtbare Netzflächen (Stufe nah) gegen die Kugelschale.
    // Sichtbar offen (ein Rohr mit Drohnenradius + 5 cm um den Strahl trifft kein Netz) ⇒ frei; Strahl trifft die Membran ⇒ Treffer. Offen, solange kugeln.json keine Öffnungen hat
    if (will('radom_sichtbar_gleich')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, { Raycaster, Vector3 } = karte.werkzeug, aus = {}, netze = {};
        karte.szene.traverse(m => { const t = m.isMesh && /radom_([a-z]+)_nah/.exec(m.name + ' ' + (m.parent?.name ?? '')); if (t) (netze[t[1]] ??= []).push(m); });
        const nahe = (k) => Object.entries(netze).map(([n, l]) => { const b = new karte.werkzeug.Vector3(); let s = 0; for (const m of l) { m.geometry.computeBoundingSphere(); b.add(m.geometry.boundingSphere.center.clone().applyMatrix4(m.matrixWorld)); s++; } b.multiplyScalar(1 / s); return [b.distanceTo(new Vector3(...k.mitte)), n, l]; }).sort((a, b) => a[0] - b[0])[0];
        for (const k of karte.kugeln) {
          const [, name, l] = nahe(k), M = k.mitte, R = k.radius, rohr = .155 + .05; let n = 0, gleich = 0, unsichtbareWand = 0, lochImAufprall = 0; const bsp = [];
          for (let el = -10; el <= 80; el += 5) for (let az = 0; az < 360; az += 5) {
            const e = el * Math.PI / 180, a = az * Math.PI / 180, nv = new Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)); if (M[1] + nv.y * R < k.untenY + .5) continue; n++;
            const o = new Vector3(...M).addScaledVector(nv, R + 3), d = nv.clone().negate(), q1 = new Vector3().crossVectors(d, Math.abs(d.y) < .9 ? new Vector3(0, 1, 0) : new Vector3(1, 0, 0)).normalize(), q2 = new Vector3().crossVectors(d, q1);
            const trifft = v => new Raycaster(v, d, 0, 4.5).intersectObjects(l, false)[0]?.distance ?? null, mitte = trifft(o);
            let rohrFrei = mitte == null; for (let i = 0; i < 8 && rohrFrei; i++) { const b = i * Math.PI / 4; if (trifft(o.clone().addScaledVector(q1, Math.cos(b) * rohr).addScaledVector(q2, Math.sin(b) * rohr)) != null) rohrFrei = false; }
            let fest = null; for (let s = 1.5; s <= 4.5; s += .01) if (w.hit(o.x + d.x * s, o.y + d.y * s, o.z + d.z * s, 0) === k.name) { fest = s; break; }
            let festDrohne = false; for (let s = 1.5; s <= 4.5 && !festDrohne; s += .02) if (w.hit(o.x + d.x * s, o.y + d.y * s, o.z + d.z * s, .155) === k.name) festDrohne = true;
            if (mitte != null && fest != null && Math.abs(mitte - fest) < .4) gleich++; else if (mitte != null && fest == null) { lochImAufprall++; if (bsp.length < 6) bsp.push(['loch', el, az]); }
            if (rohrFrei && festDrohne) { unsichtbareWand++; if (bsp.length < 6) bsp.push(['wand', el, az]); }
          }
          aus[name] = { n, gleich, unsichtbareWand, lochImAufprall, oeffnungen: k.oeffnungen.length, loecher: k.loecher.length, bsp };
        }
        return aus;
      });
      const mitOeffnungen = Object.values(r).some(e => e.oeffnungen), ok = Object.values(r).every(e => !e.unsichtbareWand && e.lochImAufprall <= e.n * .01);
      melde('radom_sichtbar_gleich', ok ? 'OK' : mitOeffnungen ? 'FEHLER' : 'OFFEN', Object.entries(r).map(([n, e]) => `${n}: ${e.unsichtbareWand} unsichtbare Wand, ${e.lochImAufprall} Loch im Aufprall von ${e.n} (${e.oeffnungen} Öffnungen)`).join(' · ') + (mitOeffnungen ? '' : ' – kugeln.json ohne Öffnungen (F1)'), ok ? undefined : Object.fromEntries(Object.entries(r).map(([n, e]) => [n, e.bsp])));
    }

    // ---------------------------------------------------------------- dateien_im_budget: tatsächlich geladene Dateien gegen die Budgetregel aus tools/build.cjs
    if (will('dateien_im_budget')) {
      const geladen = await p.evaluate(() => checkFlight().grafik.dateien ?? []), inhalt = JSON.parse(fs.readFileSync(path.join(site, 'assets/inhalt.json'), 'utf8'));
      const regel = require('../tools/build.cjs').kartenRegeln().Teufelsberg, nichtGezaehlt = geladen.filter(f => !regel(f.replace(/\.gz$/, ''))), mb = geladen.reduce((a, f) => a + (inhalt[f] ?? 0), 0) / 1048576;
      const gezaehlt = Object.entries(inhalt).filter(([f]) => regel(f.replace(/\.gz$/, ''))), mbRegel = gezaehlt.reduce((a, [, b]) => a + b, 0) / 1048576, ungenutzt = gezaehlt.filter(([f]) => !geladen.includes(f)).map(([f]) => f);
      melde('dateien_im_budget', !nichtGezaehlt.length && mb <= 80 ? 'OK' : 'FEHLER', `${geladen.length} Dateien geladen, ${mb.toFixed(1)} MB (Grenze 80); Budgetregel zählt ${mbRegel.toFixed(1)} MB; geladen, aber nicht gezählt: ${nichtGezaehlt.length}; gezählt, nicht geladen: ${ungenutzt.length}`, nichtGezaehlt.length || ungenutzt.length ? { nichtGezaehlt, ungenutzt } : undefined);
    }

    // ---------------------------------------------------------------- innenflug: senkrecht durch den offenen Aufzugsschacht, hinaus durchs Kuppelloch (Maße aus station.json)
    if (will('innenflug')) {
      const r = await p.evaluate(() => {
        const st = karte.station, w = karte.terrain, k = karte.kugeln.find(k => k.name === 'turm' || /turm/i.test(k.name)) ?? karte.kugeln[0];
        if (!st?.aufzug?.ecken_xz || !st.kuppelloch || !k) return null;
        const e = st.aufzug.ecken_xz, c = [e.reduce((s, p) => s + p[0], 0) / e.length, e.reduce((s, p) => s + p[1], 0) / e.length], aus = { schacht: 0, loch: 0, n: 0, daneben: [] };
        for (let y = st.aufzug.von_y + .5; y < st.aufzug.bis_y - .4; y += .1) { aus.n++; if (w.hit(c[0], y, c[1], .155)) aus.schacht++; }
        // Mit Öffnungen nach F1 (kugeln.json): durch die Mitte der sichtbaren Öffnung, die der Richtung aus station.json am nächsten liegt
        const norm = v => { const l = Math.hypot(...v); return v.map(x => x / l); }, mal = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        const oe = (k.oeffnungen ?? []).map(o => o.ecken ?? o).filter(e => e?.length >= 3).map(e => ({ e, c: norm(e.reduce((s, v) => [s[0] + v[0], s[1] + v[1], s[2] + v[2]], [0, 0, 0])) }));
        const beste = oe.length ? oe.reduce((a, b) => mal(b.c, st.kuppelloch.richtung) > mal(a.c, st.kuppelloch.richtung) ? b : a) : null;
        const [dx, dy, dz] = beste ? beste.c : st.kuppelloch.richtung, R = k.radius; aus.oeffnung = !!beste;
        for (let t = -1.5; t <= 1.5; t += .05) { aus.n++; if (w.hit(k.mitte[0] + dx * (R + t), k.mitte[1] + dy * (R + t), k.mitte[2] + dz * (R + t), .155)) aus.loch++; }
        // 0,3 m neben der Bahn: hinter der Schachtecke in der Wand, und auf der Hülle knapp neben dem Loch
        const ecke = e[0], l = Math.hypot(ecke[0] - c[0], ecke[1] - c[1]), f = (l + .3) / l;
        aus.daneben.push(w.hit(c[0] + (ecke[0] - c[0]) * f, (st.aufzug.von_y + st.aufzug.bis_y) / 2, c[1] + (ecke[1] - c[1]) * f, .155) || '');
        // Auf der Hülle knapp neben dem Loch: am Knoten einer Ecke der Öffnung (dort laufen Streben zusammen), ohne Öffnungen 4° außerhalb des Kegels
        let n;
        if (beste) { const v = beste.e[0]; n = norm([v[0] + (v[0] - beste.c[0]) * .05, v[1] + (v[1] - beste.c[1]) * .05, v[2] + (v[2] - beste.c[2]) * .05]); }
        else { const a = (st.kuppelloch.winkel_grad + 4) * Math.PI / 180, q = Math.hypot(dx, dz), seit = [-dz / q, 0, dx / q]; n = norm([dx * Math.cos(a) + seit[0] * Math.sin(a), dy * Math.cos(a), dz * Math.cos(a) + seit[2] * Math.sin(a)]); }
        aus.daneben.push(w.hit(k.mitte[0] + n[0] * R, k.mitte[1] + n[1] * R, k.mitte[2] + n[2] * R, .155) || '');
        return aus;
      });
      if (!r) melde('innenflug', 'OFFEN', 'station.json oder Kugelschalen fehlen – nicht prüfbar');
      else melde('innenflug', !r.schacht && !r.loch && r.daneben.every(Boolean) ? 'OK' : 'FEHLER', `${r.n} Bahnpunkte: Schacht ${r.schacht}, ${r.oeffnung ? 'sichtbare Öffnung (F1)' : 'Kuppelloch (Kegel)'} ${r.loch} Treffer; daneben: ${r.daneben.map(d => d || 'frei').join(', ')}`);
    }

    // ---------------------------------------------------------------- baum_kollision_passt: Strahl gegen Modell und gegen Aufprallkörper
    if (will('baum_kollision_passt')) {
      const r = await p.evaluate(async () => {
        const w = karte.terrain, B = karte.baeume; if (!B) return null;
        const { Raycaster, Vector3 } = karte.werkzeug, mitte = [60, -330];
        const nahe = B.alle.filter(t => t[2] > 6).map(t => [Math.hypot(t[0] - mitte[0], t[1] - mitte[1]), t]).sort((a, c) => a[0] - c[0]).slice(0, 50).map(e => e[1]);
        const k = flugTest.kamera, aus = [];
        for (const t of nahe) {
          const y = t[6] + 1, von = new Vector3(t[0] - 3, y, t[1]);
          kameraTest([von.x, y, von.z], [t[0], y, t[1]], 60, .2); await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)));
          karte.szene.traverse(m => { if (m.isInstancedMesh) m.boundingSphere = null; });          // Hülle der Instanzen ist vom Laden veraltet
          const r = new Raycaster(von, new Vector3(1, 0, 0), 0, 3.5), h = r.intersectObject(karte.szene, true).find(i => i.object.isInstancedMesh || /baum/i.test(i.object.material?.name ?? ''));
          let fest = null; for (let s = 0; s <= 3.5; s += .02) if (w.hit(von.x + s, y, von.z, 0)) { fest = s; break; }
          aus.push([h ? +h.distance.toFixed(2) : null, fest]);
        }
        return aus;
      });
      if (!r) melde('baum_kollision_passt', 'OFFEN', 'keine Bäume geladen');
      else {
        const gut = r.filter(([m, f]) => m != null && f != null && Math.abs(m - f) <= .3).length, ohneModell = r.filter(([m]) => m == null).length;
        melde('baum_kollision_passt', gut >= r.length * .9 ? 'OK' : 'FEHLER', `${gut}/${r.length} Stämme: Modell und Aufprall auf 0,3 m gleich (${ohneModell} ohne Modelltreffer)`, gut >= r.length * .9 ? undefined : r);
      }
    }

    // ---------------------------------------------------------------- rand_ohne_loch: Blick vom Rand in 5 m Höhe, kein Himmel unter dem Horizont
    if (will('rand_ohne_loch')) {
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const aus = [];
      for (const [name, x, z, rx, rz] of [['ost', 890, 0, 1, 0], ['west', -890, 100, -1, 0], ['nord', 0, -940, 0, -1], ['sued', 200, 940, 0, 1]]) {
        const y = await p.evaluate(([x, z]) => karte.terrain.height(x, z) + 5, [x, z]);
        await p.evaluate(([e, l]) => kameraTest(e, l, 60, .2), [[x, y, z], [x + rx * 100, y - 4, z + rz * 100]]); await warte(p);
        const png = await bild(p, 'rand_' + name);
        // Himmelsfarbe aus der obersten Zeile; unter dem Horizont (Neigung −2,3°, Horizont knapp über der Mitte) darf sie nicht vorkommen
        const px = (u, v) => { const i = (v * png.width + u) * 4; return [png.data[i], png.data[i + 1], png.data[i + 2]]; };
        let himmel = [0, 0, 0]; for (let u = 0; u < png.width; u += 8) { const c = px(u, 2); himmel = himmel.map((h, k) => h + c[k] / (png.width / 8)); }
        let loch = 0, n = 0; for (let v = Math.round(png.height * .62); v < png.height; v += 3) for (let u = 0; u < png.width; u += 3) { const c = px(u, v); n++; if (Math.abs(c[0] - himmel[0]) + Math.abs(c[1] - himmel[1]) + Math.abs(c[2] - himmel[2]) < 12) loch++; }
        aus.push([name, +(100 * loch / n).toFixed(2)]);
      }
      melde('rand_ohne_loch', aus.every(a => a[1] < .5) ? 'OK' : 'FEHLER', aus.map(a => `${a[0]} ${a[1]} % himmelsfarben`).join(' · '));
    }

    // ---------------------------------------------------------------- bild_gleich_aufprall (auch in test/gelaende.cjs, hier mit der echten Karte): sichtbare Stufe unter der Kamera
    if (will('budget_raster')) {
      const aus = { max: { aufrufe: 0, dreiecke: 0, texturMB: 0 }, wo: {} };
      for (const x of [-800, -400, 0, 400, 800]) for (const z of [-800, -400, 0, 400, 800]) for (const h of [2, 20, 80, 250]) {
        const y = await p.evaluate(([x, z, h]) => karte.terrain.height(x, z) + h, [x, z, h]);
        for (let r = 0; r < 8; r++) {
          const a = r * Math.PI / 4; await p.evaluate(([e, l]) => kameraTest(e, l, 66, .2), [[x, y, z], [x + Math.sin(a) * 100, y - 12, z - Math.cos(a) * 100]]);
          await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))));
          const g = await p.evaluate(() => checkFlight().grafik);
          for (const k of ['aufrufe', 'dreiecke', 'texturMB']) if (g[k] > aus.max[k]) { aus.max[k] = g[k]; aus.wo[k] = [x, z, h, r * 45]; }
        }
      }
      const ok = aus.max.aufrufe <= 300 && aus.max.dreiecke <= 1.5e6 && aus.max.texturMB <= 400;
      melde('budget_raster', ok ? 'OK' : 'FEHLER', `höchstens ${aus.max.aufrufe} Aufrufe, ${(aus.max.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${aus.max.texturMB} MB Textur (800 Blicke)`, aus.wo);
    }

    // ---------------------------------------------------------------- bilder_je_sekunde: 20 s Flug über Station, Wald und See
    if (will('bilder_je_sekunde')) {
      const r = await p.evaluate(() => new Promise(fertig => {
        const w = karte.terrain, t0 = performance.now(), zeiten = []; let vor = t0;
        const schritt = jetzt => {
          const t = (jetzt - t0) / 20000, a = t * Math.PI * 2, x = Math.sin(a) * 520 - 100, z = Math.cos(a) * 420 - 150, y = Math.max(w.height(x, z) + 25, 110 - 40 * Math.sin(a * 2));
          kameraTest([x, y, z], [x + Math.cos(a) * 60, y - 8, z - Math.sin(a) * 60], 75, .2); zeiten.push(jetzt - vor); vor = jetzt;
          if (t < 1) requestAnimationFrame(schritt); else { zeiten.shift(); const mittel = zeiten.reduce((s, v) => s + v, 0) / zeiten.length; fertig({ fps: 1000 / mittel, ms: mittel, langsam: zeiten.filter(v => v > 25).length }); }
        };
        requestAnimationFrame(schritt);
      }));
      melde('bilder_je_sekunde', r.fps >= 58 ? 'OK' : 'FEHLER', `${r.fps.toFixed(1)} Bilder/s im Mittel (${r.ms.toFixed(1)} ms), ${r.langsam} Bilder über 25 ms`);
    }

    // ---------------------------------------------------------------- Ansichten zum Ansehen (nur mit --bilder)
    if (mitBildern && will('ansichten')) {
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const blicke = { plateau: [[-20.2, 87.4, -162.2], [-38.7, 105, -135.5]], start_menue: null, ueberblick: [[300, 220, 300], [-40, 80, -130]], drachenberg: [[494, 70, -611], [-38.7, 110, -135.5]], see: [[-463, 3, 667], [-528, 2, 610]], tiefflug_wald: [[150, 0, -350], [60, 0, -330]], hauptdach: [[-35.5, 103, -121.5], [-38.7, 125, -135.5]], fernsicht_osten: [[-38.7, 150, -135.5], [11481, 150, -2406]] };
      // Startbild wie im Menü: erster Startpunkt (Plateau) mit eye/look aus der Startliste
      blicke.start_menue = await p.evaluate(() => [karte.starts[0].eye, karte.starts[0].look]);
      for (const [name, [e, l]] of Object.entries(blicke)) {
        const [e2, l2] = await p.evaluate(([e, l]) => { const w = karte.terrain; if (e[1] === 0) { e = [e[0], w.height(e[0], e[2]) + 2, e[2]]; l = [l[0], w.height(l[0], l[2]) + 3, l[2]]; } return [e, l]; }, [e, l]);
        await p.evaluate(([e, l]) => kameraTest(e, l, 66, .2), [e2, l2]); await warte(p, 600); await bild(p, 'ansicht_' + name);
      }
      melde('ansichten', 'OK', 'Bilder in ' + path.relative(wurzel, ablage));
    }
  } finally { await b.close(); s.close(); }
  process.exit(ergebnis.some(e => e[1] === 'FEHLER') ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
