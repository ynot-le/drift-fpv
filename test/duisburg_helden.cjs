// Heldenbauten Duisburg-Nord (src/karten/duisburg_helden.js, assets/duisburg/helden/): laden, Aufprall = sichtbare Wand (Hochofen, Winderhitzer, Kamine,
// Gasometer) per Strahlen, Durchflug unter den Gichtgasleitungen, Landen auf der Aussichtsplattform von Hochofen 5 und dem Gasometerdach, Budget.
// node test/duisburg_helden.cjs [--site=<ordner>] [--nur=laden,aufprall,durchflug,landen,budget] [--blicke=<ordner>]   (Mac mini über ~/drift/sperre.sh)
// --blicke: zusätzlich Nahblicke auf die Helden, je Blick mit (<name>.png) und ohne Helden (<name>_vorher.png, Seite mit ?ohne=helden)
// Jeder Fall druckt OK, FEHLER oder OFFEN (Helden fehlen, Fall nicht prüfbar). Rückgabe 1 bei einem FEHLER. Muster: test/duisburg.cjs.
const fs = require('fs'), path = require('path'), zlib = require('zlib'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(',');
const ergebnis = [], will = f => !nur || nur.includes(f);
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(12)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 1500)); };
const GRENZE = { mb: 12, aufrufe: 20, dreiecke: 450000, abweichung: .2 };
const ZUSATZ = arg('url') ?? '';     // z. B. --url=&kern=frei: Variante (b) „Parkkern ohne Fotonetz“ prüfen
// Nahblicke [name, auge, ziel, Bildwinkel], y absolut; steckt das Auge in etwas, steigt es in 0,5-m-Schritten
const NAH = [
  ['h01_hochofen5_gerüst', [-30, 30, -38], [-2, 32, -12], 70], ['h02_aussichtsplattform', [8, 60, 0], [-2, 55, -13], 70],
  ['h03_winderhitzer5', [62, 14, -40], [37, 28, -16], 70], ['h04_winderhitzer_nord', [60, 18, -60], [90, 22, -105], 70],
  ['h05_kamin_b', [140, 6, -50], [113, 40, -72], 70], ['h06_gasometer', [228, 18, -50], [182, 12, -81], 70],
  ['h07_unter_gichtgasleitung', [80, 9, -18], [110, 14, -75], 75], ['h08_kamin_c', [140, 25, -195], [170, 50, -220], 70],
  ['h09_hochofen2', [28, 40, -98], [62, 42, -125], 70], ['h10_hochofen1', [115, 45, -140], [82, 45, -162], 70]
];

(async () => {
  const s = await server(site), port = s.address().port, fehler = [];
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  try {
    const p = await (await b.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 })).newPage();
    p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
    await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
    await p.goto(`http://127.0.0.1:${port}/index.html?map=duisburg&test&fest${ZUSATZ}`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'duisburg', null, { timeout: 240000 });
    const da = await p.evaluate(() => !!karte.eigenes?.helden?.wurzel);

    // ---------------------------------------------------------------- laden: Teile mit allen Stufen, keine Platzhalter der Helden, keine Konsolenfehler
    if (will('laden')) {
      const r = await p.evaluate(() => {
        const H = karte.eigenes?.helden; if (!H) return null;
        const teile = Object.fromEntries(Object.entries(H.teile).map(([n, q]) => [n, ['nah', 'mittel', 'fern'].map(s => q[s].length)]));
        // Variante: kernFrei = (b); geschnitten() an der Mitte des Durchflugs „Rohrbrücke 3“ (anlagen.json) muss in (b) „kern“ melden
        return { teile, prismen: H.prismen, rohre: H.rohre.length, landbar: H.landbar.length, platzhalter: checkFlight().grafik.platzhalter.filter(n => /helden/.test(n)), schnitt: H.plan.grundrisse?.length,
          kernFrei: !!H.kernFrei, hallen: H.hallenPrismen ?? 0, rb3: H.geschnitten?.(139.2, 9.7, -116.45) ?? null };
      });
      const ok = r && Object.keys(r.teile).length >= 8 && Object.values(r.teile).every(l => l.every(n => n > 0)) && !r.platzhalter.length && !fehler.length && (!r.kernFrei || (r.hallen > 0 && r.rb3 === 'kern'));
      melde('laden', !r ? 'OFFEN' : ok ? 'OK' : 'FEHLER', r ? `${Object.keys(r.teile).length} Teile, ${r.prismen} Prismen, ${r.rohre} Kapseln, ${r.landbar} landbare Flächen, ${fehler.length} Konsolenfehler, Variante ${r.kernFrei ? `(b) mit ${r.hallen} Hallenprismen, Rohrbrücke 3 in „${r.rb3}“` : '(a)'}` : 'Helden fehlen', r ?? fehler);
    }

    // ---------------------------------------------------------------- aufprall: waagrechte Strahlen von außen auf die Achse. Gezeichnet (Raycaster, Stufe nah) gegen Aufprall
    // mit Drohnenradius 0,155: Die Drohnenmitte soll 0,155 m vor der Wand anhalten, Abweichung höchstens 0,2 m (negativ = taucht ein, positiv = unsichtbare Wand)
    if (will('aufprall')) {
      if (!da) melde('aufprall', 'OFFEN', 'Helden fehlen');
      else {
        const r = await p.evaluate(() => {
          const w = karte.terrain, H = karte.eigenes.helden, { Raycaster, Vector3 } = karte.werkzeug, M = H.plan.messung;
          const netze = []; for (const q of Object.values(H.teile)) for (const m of q.nah) { m.updateMatrixWorld(true); netze.push(m); }
          const strahl = new Raycaster(), aus = [];
          // Strahl von außen (r + 3 m) zur Achse. Steht dort schon etwas anderes (Baum, Fotonetz), zählt der Fall als verdeckt, nicht als Fehler
          const probe = (name, x, z, r, y, winkel) => {
            const d = new Vector3(-Math.cos(winkel), 0, -Math.sin(winkel)), o = new Vector3(x + Math.cos(winkel) * (r + 3), y, z + Math.sin(winkel) * (r + 3));
            strahl.set(o, d); strahl.far = 8; const t = strahl.intersectObjects(netze, false)[0]; if (!t) return aus.push({ name, y, winkel, bild: null });
            let halt = null, was = null; for (let s = 0; s <= 8; s += .01) { const q = o.clone().addScaledVector(d, s), h = w.hit(q.x, q.y, q.z, .155); if (h) { halt = s; was = h; break; } }
            const e = { name, y: +y.toFixed(1), grad: Math.round(winkel * 180 / Math.PI), bild: +t.distance.toFixed(3), halt: halt == null ? null : +halt.toFixed(3), was, traf: t.object.name };
            if (halt != null && halt < t.distance - .155 - .5 && !/kamin|gasometer|winderhitzer|staubsack/i.test(String(was))) e.verdeckt = true;   // „Hochofen 2/5“ heißen auch Prismen des Fotonetzes
            else if (halt != null) e.abw = +((t.distance - .155) - halt).toFixed(3);
            aus.push(e);
          };
          for (const k of M.kamine) for (const y of [12, 40, 70]) for (const g of [0, 90, 300]) { const rr = k.r_unten + (k.r_oben - k.r_unten) * (y - k.boden_y) / (k.spitze_y - k.boden_y); probe(k.name, k.x, k.z, rr, y, g * Math.PI / 180); }
          const G = M.gasometer; for (const y of [3.5, 10, 17]) for (const g of [10, 60, 250]) probe('gasometer', G.x, G.z, G.r, y, g * Math.PI / 180);
          // Winderhitzer: von der Außenseite der Reihe (299°, weg vom Ofen; zum Ofen hin steht Fotonetz) und an den Enden in Reihenrichtung
          const W = M.winderhitzer5, n = W.mitten.length; for (const [i, [x, z]] of W.mitten.entries()) for (const y of [15, 33]) for (const g of [299, ...(i === 0 ? [209] : []), ...(i === n - 1 ? [29] : [])]) probe('winderhitzer', x, z, W.radius, y, g * Math.PI / 180);
          // Nordreihen: Außenseite 300° (Heißwindstutzen dort bei 8 m, deshalb 15 und 25 m); an den Reihenenden steht Fotonetz („Hochofen 2“, Gießhalle)
          for (const reihe of M.winderhitzer_nord?.reihen ?? []) for (const e of reihe) for (const y of [15, 25]) probe('winderhitzer', e.x, e.z, M.winderhitzer_nord.radius, y, 300 * Math.PI / 180);
          const O = M.hochofen5; probe('staubsack', O.staubsack[0], O.staubsack[1], 4.6, 17, 3.6); probe('staubsack', O.staubsack[0], O.staubsack[1], 4.6, 19, 2.4);
          // Hochofen 1/2: Eckstützen des Gerüsts (Kasten 0,9 m) von außen in der Diagonale, 30 m hoch; die Westecke trägt die Treppe
          for (const h of M.hochofen12 ?? []) {
            const wk = h.winkel_grad * Math.PI / 180, U = [Math.cos(wk), Math.sin(wk)], V = [-U[1], U[0]], S = h.geruest_halb;
            for (const [su, sw] of [[1, -1], [1, 1], [-1, 1]]) {
              const x = h.achse[0] + su * S * U[0] + sw * S * V[0], z = h.achse[1] + su * S * U[1] + sw * S * V[1];
              probe('hochofen' + h.nr, x, z, .45, 30, Math.atan2(su * U[1] + sw * V[1], su * U[0] + sw * V[0]));
            }
          }
          return aus;
        });
        const gemessen = r.filter(e => e.abw != null), schlimm = gemessen.filter(e => Math.abs(e.abw) > GRENZE.abweichung), ohne = r.filter(e => e.bild != null && e.halt == null), verdeckt = r.filter(e => e.verdeckt);
        const max = Math.max(...gemessen.map(e => Math.abs(e.abw)));
        melde('aufprall', !schlimm.length && !ohne.length && gemessen.length > 20 ? 'OK' : 'FEHLER', `${gemessen.length} Strahlen, größte Abweichung ${max.toFixed(3)} m (Grenze ${GRENZE.abweichung}), Mittel ${(gemessen.reduce((s, e) => s + Math.abs(e.abw), 0) / gemessen.length).toFixed(3)} m, ${ohne.length} ohne Aufprall, ${verdeckt.length} verdeckt`, [...schlimm, ...ohne, ...verdeckt].slice(0, 12));
      }
    }

    // ---------------------------------------------------------------- durchflug: unter den Gichtgasleitungen (helden.json „durchfluege“) alle 0,25 m frei (Drohnenradius)
    if (will('durchflug')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, H = karte.eigenes?.helden; if (!H) return null;
        return (H.plan.durchfluege ?? []).map(d => {
          const n = Math.ceil(Math.hypot(d.bis[0] - d.von[0], d.bis[1] - d.von[1], d.bis[2] - d.von[2]) / .25); let zu = null;
          for (let i = 0; i <= n && !zu; i++) { const t = i / n, q = d.von.map((v, k) => v + (d.bis[k] - v) * t); const h = w.hit(q[0], q[1], q[2], .155); if (h) zu = { bei: q.map(v => +v.toFixed(1)), was: h }; }
          return { name: d.name, bruecke: d.bruecke, y: d.von[1], ueberGrund: +(d.von[1] - w.height(d.von[0], d.von[2])).toFixed(1), zu };
        });
      });
      // je Leitung muss mindestens ein Feld zwischen zwei Stützen frei zu unterfliegen sein; versperrte Felder mit Ursache (Bäume gehören nicht zu den Helden)
      const je = {}; for (const e of r ?? []) (je[e.bruecke ?? e.name] ??= []).push(e);
      const ok = r && Object.keys(je).length >= 2 && Object.values(je).every(l => l.some(e => !e.zu));
      melde('durchflug', !r ? 'OFFEN' : ok ? 'OK' : 'FEHLER', r ? Object.entries(je).map(([n, l]) => `${n}: ${l.filter(e => !e.zu).length} von ${l.length} Feldern frei` + (l.some(e => e.zu) ? ' (versperrt: ' + [...new Set(l.filter(e => e.zu).map(e => e.zu.was))].join(', ') + ')' : '')).join('; ') : 'Helden fehlen', r?.filter(e => e.zu));
    }

    // ---------------------------------------------------------------- landen: Startpunkt Hochofen 5 auf der Aussichtsplattform, Gasometerdach; sanft landen, hart = Absturz
    if (will('landen')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, H = karte.eigenes?.helden; if (!H) return null;
        const pruef = (x, y, z, vx = 0, vy = -.3, vz = 0) => { const f = { p: new V(x, y, z), v: new V(vx, vy, vz), speed: Math.hypot(vx, vy, vz), normal: new V(0, 1, 0) }; const t = w.check(f); return [t || 'gelandet', +f.p.y.toFixed(3)]; };
        return ['Hochofen 5', 'Gasometer'].map(label => {
          const s = karte.starts.find(e => e.label === label), soll = H.plan.startpunkte.find(e => e.label === label); if (!s) return { label, fehlt: true };
          const [x, y, z] = s.start, o = w.height(x, z, y), auf = w.auf;
          return { label, start: [+x.toFixed(2), +y.toFixed(2), +z.toFixed(2)], flaeche: +o.toFixed(2), soll: soll?.y, auf, sanft: pruef(x, o + .155 - .002, z)[0], hart: pruef(x, o + .155 - .002, z, 0, -2.2)[0], frei: !w.hit(x, o + 1.2, z, .3) };
        });
      });
      const ok = r && r.every(e => !e.fehlt && e.auf && Math.abs(e.flaeche - e.soll) < .02 && e.sanft === 'gelandet' && e.hart !== 'gelandet' && e.frei);
      melde('landen', !r ? 'OFFEN' : ok ? 'OK' : 'FEHLER', r ? r.map(e => `${e.label}: Fläche ${e.flaeche} (soll ${e.soll}) „${e.auf}“, sanft ${e.sanft}, hart ${e.hart}`).join('; ') : 'Helden fehlen', r);
    }

    // ---------------------------------------------------------------- budget: Dateien ≤ 12 MB, zusätzliche Aufrufe ≤ 20 und Dreiecke der Stufe nah ≤ 450.000 (mit und ohne Helden gemessen)
    if (will('budget')) {
      const ordner = path.join(site, 'assets/duisburg/helden'), dateien = fs.existsSync(ordner) ? fs.readdirSync(ordner) : [];
      const mb = dateien.reduce((s, f) => s + fs.statSync(path.join(ordner, f)).size, 0) / 1e6;
      const r = da && await p.evaluate(async () => {
        const H = karte.eigenes.helden, w = H.wurzel, mutter = w.parent, aus = [];
        let nah = 0; for (const q of Object.values(H.teile)) for (const m of q.nah) nah += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3;
        // Im Prüfmodus zeichnet erst kameraTest ein neues Bild. Ruhiges Bild = ohne neues Schattenbild darin (schattenBilder zählt jedes neu gerechnete),
        // sonst zählt der Schattenpass aller Werfer mit. Erst springen (Schatten folgt), dann am selben Ort mit und ohne Helden zeichnen.
        const takt = () => new Promise(ok => requestAnimationFrame(() => ok()));
        const ruhig = async (e, l) => { for (let v = 0; v < 6; v++) { const a = checkFlight().grafik.schattenBilder; kameraTest(e, l, 84, .2); await takt(); await takt(); const g = checkFlight().grafik; if (g.schattenBilder === a) return g; } return null; };
        const sichtbar = () => { let n = 0; for (const q of Object.values(H.teile)) for (const st of ['nah', 'mittel', 'fern']) for (const m of q[st]) if (m.visible) n++; return n; };
        for (const [e, l] of [[[52, 12, -58], [-1, 30, -12]], [[-1, 58, -12.5], [120, 20, -90]], [[140, 30, -40], [60, 30, -100]], [[95, 9, -10], [180, 10, -85]], [[-40, 25, 20], [60, 30, -60]], [[60, 40, -150], [100, 20, -110]]]) {
          kameraTest(e, l, 84, .2); for (let v = 0; v < 3; v++) await takt();
          const mit = await ruhig(e, l), netze = sichtbar(); mutter.remove(w); const ohne = await ruhig(e, l); mutter.add(w); kameraTest(e, l, 84, .2); await takt();
          if (!mit || !ohne) { aus.push({ auge: e, unruhig: true }); continue; }
          // Hauptbild gemessen; im Schattenbild kommen höchstens die sichtbaren Heldennetze (je ein Aufruf) dazu
          aus.push({ auge: e, aufrufe: mit.aufrufe - ohne.aufrufe, netze, mitSchatten: mit.aufrufe - ohne.aufrufe + netze, dreiecke: mit.dreiecke - ohne.dreiecke, gesamt: [mit.aufrufe, mit.dreiecke] });
        }
        return { nah: Math.round(nah), blicke: aus };
      });
      const gut = r ? r.blicke.filter(e => !e.unruhig) : [], maxA = Math.max(0, ...gut.map(e => e.mitSchatten)), maxH = Math.max(0, ...gut.map(e => e.aufrufe)), maxD = Math.max(0, ...gut.map(e => e.dreiecke));
      const ok = r && gut.length >= 4 && mb <= GRENZE.mb && maxA <= GRENZE.aufrufe && r.nah <= GRENZE.dreiecke;
      melde('budget', !r ? 'OFFEN' : ok ? 'OK' : 'FEHLER', `Dateien ${mb.toFixed(2)} MB (≤ ${GRENZE.mb}), Stufe nah zusammen ${r?.nah} Dreiecke (≤ ${GRENZE.dreiecke}), je Blick höchstens +${maxH} Aufrufe im Hauptbild, mit Schattenbild höchstens +${maxA} (≤ ${GRENZE.aufrufe}), +${maxD} Dreiecke`, r?.blicke);
    }
    // ---------------------------------------------------------------- blicke: Nahblicke mit und ohne Helden
    const ordner = arg('blicke');
    if (ordner) {
      fs.mkdirSync(ordner, { recursive: true });
      for (const [anhang, url] of [['', ''], ['_vorher', '&ohne=helden']]) {
        const q = url ? await (await b.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 })).newPage() : p;
        if (url) {
          await q.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
          await q.goto(`http://127.0.0.1:${port}/index.html?map=duisburg&test&fest${ZUSATZ}${url}`);
          await q.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'duisburg', null, { timeout: 240000 });
        }
        await q.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
        for (const [name, e, l, f] of NAH) {
          await q.evaluate(([e, l, f]) => { const w = karte.terrain; let n = 0; while (w.hit(e[0], e[1], e[2], .5) && n++ < 80) e = [e[0], e[1] + .5, e[2]]; kameraTest(e, l, f, .2); }, [e, l, f]);
          for (let i = 0; i < 3; i++) await q.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok)))));
          await q.waitForTimeout(600); await q.screenshot({ path: path.join(ordner, name + anhang + '.png') });
        }
      }
      melde('blicke', 'OK', `${NAH.length} Nahblicke mit und ohne Helden in ${ordner}`);
    }
  } finally { await b.close(); s.close(); }
  process.exitCode = ergebnis.some(([, z]) => z === 'FEHLER') ? 1 : 0;
})();
