// Duisburg-Nord (Kartenplatz 5): Menü, Laden, Startpunkte, Platzhalter, Budget, Bildrate, Aufprall an den Anlagen, Durchflug, Kartenrand, Landen, Linie.
// node test/duisburg.cjs [--site=<ordner>] [--nur=menue,startpunkte_frei,…] [--bilder]   (Mac mini über ~/drift/sperre.sh; Bilder nach test/bilder/duisburg)
// Jeder Fall druckt OK, FEHLER oder OFFEN (Daten fehlen noch, Fall nicht prüfbar). Rückgabe 1 bei einem FEHLER. Muster: test/teufelsberg.cjs.
const fs = require('fs'), os = require('os'), path = require('path'), zlib = require('zlib'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(','), ablage = path.join(wurzel, 'test/bilder/duisburg');
const mitBildern = process.argv.includes('--bilder');
const B = 1280, H = 720, ergebnis = [];
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(22)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 1200)); };
const will = f => !nur || nur.includes(f);
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
const RECHTECK = { x0: -1000, x1: 1000, z0: -1000, z1: 1000 };

async function seite(b, port, query, fehler, nurSeitenfehler = false) {
  const p = await (await b.newContext({ viewport: { width: B, height: H }, deviceScaleFactor: 1 })).newPage();
  p.on('pageerror', e => fehler.push(e.message)); if (!nurSeitenfehler) p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(() => { if (!localStorage.getItem('drift-1')) localStorage.setItem('drift-1', JSON.stringify({ shadow: true, resolution: 90 })); });
  await p.goto(`http://127.0.0.1:${port}/index.html?${query}`);
  await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'duisburg', null, { timeout: 240000 });
  return p;
}
// Genauer Abstandstest im Browser: w8.hit sieht nur die Rasterzelle des Punkts (Prismen mit 0,25 m Rand), bei großen Radien fehlen Nachbarzellen.
// frei(x, y, z, r) prüft alle Zellen im Umkreis r: Prismen (waagrecht Abstand ≤ r zum Umriss oder drin, senkrecht überlappend), Rohre (Kapseln), Kugelschalen
const ABSTAND = () => {
  const w = karte.terrain, bo = (x, z, t, r) => { let s = false; for (let i = 0, j = t.length - 1; i < t.length; j = i++) { const [o, l] = t[i], [c, u] = t[j], f = c - o, d = u - l; if (l > z !== u > z && x < (z - l) * f / d + o) s = !s; const m = Math.min(1, Math.max(0, ((x - o) * f + (z - l) * d) / (f * f + d * d || 1))); if ((x - o - f * m) ** 2 + (z - l - d * m) ** 2 <= r * r) return true; } return s; };
  const strecke = (x, y, z, a, b) => { const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], l = ux * ux + uy * uy + uz * uz, t = l > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (y - a[1]) * uy + (z - a[2]) * uz) / l)) : 0; return Math.hypot(x - a[0] - ux * t, y - a[1] - uy * t, z - a[2] - uz * t); };
  window.frei = (x, y, z, r) => {
    for (let i = Math.floor((x - r) / 12); i <= Math.floor((x + r) / 12); i++) for (let j = Math.floor((z - r) / 12); j <= Math.floor((z + r) / 12); j++) for (const e of w.grid.get(i * 1e4 + j) ?? []) if (e.low < y + r && y - r < e.high && bo(x, z, e.points, r)) return e.name;
    for (const k of [...(w.rohre ?? []), ...(w.heldenRohre ?? [])]) if (strecke(x, y, z, k.a, k.b) < k.r + r) return k.name;   // Rohre der Anlagen und der Heldenbauten (Gichtgasleitungen, Windringe, Treppen)
    for (const k of w.kugeln ?? []) { const d = Math.hypot(x - k.mitte[0], y - k.mitte[1], z - k.mitte[2]); if (Math.abs(d - k.radius) < k.dicke / 2 + r && y > k.untenY) return k.name; }
    return '';
  };
};
const bild = async (p, name) => { const png = await p.screenshot(); if (mitBildern) { fs.mkdirSync(ablage, { recursive: true }); fs.writeFileSync(path.join(ablage, name + '.png'), png); } return PNG.sync.read(png); };
const warte = (p, ms = 300) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))))).then(() => p.waitForTimeout(ms));
const lies = d => { const f = ['', '.gz'].map(e => path.join(site, 'assets/duisburg', d + e)).find(f => fs.existsSync(f)); if (!f) return null; const r = fs.readFileSync(f); return JSON.parse((f.endsWith('.gz') ? zlib.gunzipSync(r) : r).toString()); };

// Zentripetale Catmull-Rom-Kurve (alpha 0,5) durch die Stützpunkte einer Linie, wie src/linie.js: Punkte etwa alle schritt Meter
function kurve(punkte, schritt = .5) {
  const P = [punkte[0].map((v, i) => 2 * v - punkte[1][i]), ...punkte, punkte.at(-1).map((v, i) => 2 * v - punkte.at(-2)[i])], aus = [];
  const d = (a, b) => Math.max(1e-6, Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) ** .5);
  for (let i = 1; i < P.length - 2; i++) {
    const [p0, p1, p2, p3] = [P[i - 1], P[i], P[i + 1], P[i + 2]], t0 = 0, t1 = t0 + d(p0, p1), t2 = t1 + d(p1, p2), t3 = t2 + d(p2, p3);
    const n = Math.max(2, Math.ceil(Math.hypot(p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]) / schritt));
    for (let k = 0; k < n; k++) {
      const t = t1 + (t2 - t1) * k / n, l = (a, b, ta, tb) => a.map((v, j) => (tb - t) / (tb - ta) * v + (t - ta) / (tb - ta) * b[j]);
      const a1 = l(p0, p1, t0, t1), a2 = l(p1, p2, t1, t2), a3 = l(p2, p3, t2, t3), b1 = l(a1, a2, t0, t2), b2 = l(a2, a3, t1, t3); aus.push(l(b1, b2, t1, t2));
    }
  }
  aus.push(punkte.at(-1)); return aus;
}

(async () => {
  const s = await server(site), port = s.address().port, b = await start();
  try {
    // ---------------------------------------------------------------- menue: Knopf, Platz, Fußzeile, Titel; Taste 6 aus dem Parcours; grafik=alt bleibt neu
    // Erster Start (Vorgabe beim Kartenwechsel) ist die Gichtbühne von Hochofen 5 (Hauptsitzung 24.12., 03:50 und 04:12): gewählt im Menü, oben auf der Bühne,
    // Menükamera dort (höchstens 8 m vom Start). Gilt beim Laden über die Adresse und beim Wechsel mit Taste 6
    const ersterStart = () => { const e = karte.starts[0], k = flugTest.kamera.position; return { label: e?.label, y: e && +e.start[1].toFixed(2), ueberGrund: e && +(e.start[1] - karte.terrain.height(e.start[0], e.start[2])).toFixed(1), gewaehlt: document.querySelector('#launch').selectedOptions[0]?.textContent, menuebild: !!e && Math.hypot(k.x - e.start[0], k.y - e.start[1], k.z - e.start[2]) < 8 }; };
    const gicht = e => e.label === 'Hochofen 5' && e.gewaehlt === 'Hochofen 5' && e.ueberGrund > 40 && e.menuebild;
    if (will('menue')) {
      const b1 = await start(), p = await seite(b1, port, 'map=duisburg&test&fest', []);
      const m = await p.evaluate(() => { const k = document.querySelector('#spots [data-id="5"]'); return { platz: checkFlight().place, knopf: k?.textContent.trim(), sichtbar: !!k && !k.hidden, titel: document.querySelector('#title')?.textContent, fuss: document.querySelector('footer')?.textContent ?? '', fussSichtbar: !document.querySelector('footer')?.hidden, starts: [...document.querySelectorAll('#launch option')].map(o => o.textContent) }; });
      const erster = await p.evaluate(ersterStart);
      await b1.close();
      const b2 = await start(), f2 = [], p2 = await (await b2.newContext({ viewport: { width: B, height: H } })).newPage();
      p2.on('pageerror', e => f2.push(e.message));
      await p2.goto(`http://127.0.0.1:${port}/index.html?map=parcours&test&fest`); await p2.waitForFunction(() => window.checkFlight && checkFlight().place === 4, null, { timeout: 120000 });
      await p2.keyboard.press('Digit6'); const taste = await p2.waitForFunction(() => checkFlight().place === 5 && window.karte?.id === 'duisburg' && checkFlight().grafik?.neu, null, { timeout: 240000 }).then(() => true, () => false);
      const erster6 = taste ? await p2.evaluate(ersterStart) : null;
      await b2.close();
      const b3 = await start(), p3 = await seite(b3, port, 'map=duisburg&grafik=alt&test&fest', []), alt = await p3.evaluate(() => ({ platz: checkFlight().place, neu: checkFlight().grafik.neu })); await b3.close();
      const ok = m.platz === 5 && /Duisburg/.test(m.knopf) && m.sichtbar && m.titel === 'Duisburg-Nord' && /Geobasis NRW/.test(m.fuss) && m.fussSichtbar && m.starts.length >= 5 && m.starts[0] === 'Hochofen 5' && gicht(erster) && taste && !!erster6 && gicht(erster6) && !f2.length && alt.platz === 5 && alt.neu;
      melde('menue', ok ? 'OK' : 'FEHLER', `Knopf „${m.knopf}“ ${m.sichtbar ? 'sichtbar' : 'VERBORGEN'}, Platz ${m.platz}, Titel „${m.titel}“, Fußzeile ${m.fussSichtbar ? 'sichtbar' : 'verborgen'}, Startpunkte ${m.starts.join(' · ')}; erster Start „${erster.label}“ ${gicht(erster) ? `auf der Gichtbühne (y ${erster.y}, ${erster.ueberGrund} m über Grund, gewählt, Menübild von dort)` : 'NICHT die Gichtbühne von Hochofen 5'}; Taste 6 aus dem Parcours → ${taste ? `Duisburg, erster Start „${erster6?.label}“${erster6 && gicht(erster6) ? '' : ' FALSCH'}` : 'NICHT geladen'}; grafik=alt → neu ${alt.neu}`, ok ? undefined : { m, erster, erster6, f2, alt });
    }
    const fehler = [], t0 = Date.now(), p = await seite(b, port, 'map=duisburg&test&fest', fehler), ladezeit = Date.now() - t0;
    await p.evaluate(ABSTAND);
    if (will('laedt_ohne_fehler')) melde('laedt_ohne_fehler', fehler.length ? 'FEHLER' : 'OK', `Ladezeit ${(ladezeit / 1000).toFixed(1)} s (Karte ${await p.evaluate(() => checkFlight().grafik.ladezeitMs)} ms), ${fehler.length} Konsolenfehler`, fehler.length ? fehler : undefined);
    if (will('keine_platzhalter')) { const ph = await p.evaluate(() => checkFlight().grafik.platzhalter); melde('keine_platzhalter', ph.length ? 'OFFEN' : 'OK', ph.length ? `${ph.length} Platzhalter (Lieferungen fehlen)` : 'alle Daten da', ph.length ? ph : undefined); }

    // ---------------------------------------------------------------- startpunkte_frei: kein Treffer, ≥ 0,3 m über dem Boden darunter, im Kartenrechteck. Dazu freie Bahn
    // geradeaus: in Kursrichtung mindestens 15 m ohne Aufprall (Drohnenradius) und ohne Netz im Bild (fünf Strahlen, Mitte und ± Drohnenradius, gegen die sichtbaren
    // Netze, nachdem die Kamera am Start stand und die Stufen dort gesetzt sind). Wer am Start geradeaus losfliegt, soll nicht sofort aufprallen (Möllerbunker 24.12.: 4,6 m)
    if (will('startpunkte_frei')) {
      const BAHN = 15, r = [];
      for (const i of [...Array(await p.evaluate(() => karte.starts.length)).keys()]) {
        await p.evaluate(i => { const [x, y, z, k] = karte.starts[i].start, a = k * Math.PI / 180; kameraTest([x, y, z], [x + Math.sin(a) * 100, y - 10, z - Math.cos(a) * 100], 84, .2); }, i); await warte(p, 100);
        r.push(await p.evaluate(([i, R, BAHN]) => {
          const w = karte.terrain, e = karte.starts[i], [x, y, z, kurs] = e.start, { Raycaster, Vector3 } = karte.werkzeug; let boden = w.height(x, z);
          for (let h = y - .05; h > boden; h -= .02) if (w.hit(x, h, z, .05)) { boden = h; break; }
          const a = kurs * Math.PI / 180, ux = Math.sin(a), uz = -Math.cos(a); let bahn = BAHN, was = '', bild = BAHN, bildWas = '';
          for (let s = 0; s <= BAHN; s += .05) { const px = x + ux * s, pz = z + uz * s, h = y - .155 < w.height(px, pz) ? 'Gelände' : w.hit(px, y, pz, .155); if (h) { bahn = s; was = h; break; } }
          // Treffer näher als 0,25 m zählen nicht (Drohne selbst, falls ihr Modell in der Szene steht; echtes Hindernis dort meldet schon „frei“ mit 0,3 m)
          const strahl = new Raycaster(), sichtbar = o => { while (o) { if (!o.visible) return false; o = o.parent; } return true; }; strahl.camera = flugTest.kamera; strahl.far = BAHN;
          for (const [q, v] of [[0, 0], [.155, 0], [-.155, 0], [0, .155], [0, -.155]]) {
            strahl.set(new Vector3(x - uz * q, y + v, z + ux * q), new Vector3(ux, 0, uz));
            const t = strahl.intersectObject(karte.szene, true).find(t => t.distance > .25 && sichtbar(t.object));
            if (t && t.distance < bild) { bild = t.distance; bildWas = t.object.name || t.object.parent?.name || t.object.type; }
          }
          return { label: e.label, ort: [+x.toFixed(1), +y.toFixed(1), +z.toFixed(1)], frei: !w.hit(x, y, z, .3), ueber: +(y - boden).toFixed(2), drin: x > R.x0 + 5 && x < R.x1 - 5 && z > R.z0 + 5 && z < R.z1 - 5, kurs, bahn: +bahn.toFixed(1), was, bild: +bild.toFixed(1), bildWas };
        }, [i, RECHTECK, BAHN]));
      }
      const voraus = e => e.bahn >= BAHN && e.bild >= BAHN ? `voraus frei ≥ ${BAHN} m` : `voraus nach ${Math.min(e.bahn, e.bild)} m ${e.bahn <= e.bild ? `Aufprall „${e.was}“` : `Netz „${e.bildWas}“ im Bild`}`;
      const ok = r.length >= 5 && r.every(e => e.frei && e.ueber >= .3 && e.drin && e.bahn >= BAHN && e.bild >= BAHN);
      melde('startpunkte_frei', ok ? 'OK' : 'FEHLER', r.map(e => `${e.label} (${e.ort}, Kurs ${e.kurs}) ${e.frei ? 'frei' : 'TREFFER'} ${e.ueber} m, ${voraus(e)}`).join(' · '));
    }

    // ---------------------------------------------------------------- landen: Gichtbühne von Hochofen 5 wie Gelände; hart und schnell bleibt Absturz; Höhenanzeige über der Bühne
    if (will('landen')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, e = karte.starts.find(s => /Hochofen 5/.test(s.label)); if (!e) return null;
        const pruef = (x, y, z, vx = 0, vy = -.3, vz = 0) => { const f = { p: new V(x, y, z), v: new V(vx, vy, vz), speed: Math.hypot(vx, vy, vz), normal: new V(0, 1, 0) }; const t = w.check(f); return [t || 'gelandet', +f.p.y.toFixed(3)]; };
        const [x, y, z] = e.start, o = w.height(x, z, y), auf = w.auf, gelaende = w.height(x, z);
        const sanft = pruef(x, o + .155 - .002, z), danach = pruef(x, sanft[1], z, 0, -.01), hart = pruef(x, o + .155 - .002, z, 0, -2.2), schnell = pruef(x, o + .155 - .002, z, 3, -.2);
        // 3 m unter der Bühne neben dem Ofen: Absturz an der Anlage, nicht freier Raum (die Bühne schwebt nicht)
        let unten = ''; for (let h = 1; h <= 6 && !unten; h += .5) unten = w.hit(x, o - h, z, .155);
        return { ort: [+x.toFixed(1), +o.toFixed(2), +z.toFixed(1)], auf, ueberGrund: +(o - gelaende).toFixed(1), sanft, danach, hart: hart[0], schnell: schnell[0], anzeige: +(y - w.height(x, z, y)).toFixed(2), unten };
      });
      if (!r) melde('landen', 'FEHLER', 'kein Startpunkt Hochofen 5');
      else {
        // Anzeige: Start 1,5 m über der Prismenoberkante (bodenUnter sucht mit 5 cm Kugel), die Fläche kann einige Zentimeter tiefer liegen. Unter der Bühne: nur Hinweis (Fotonetz ist eine Hülle)
        const ok = r.auf && r.ueberGrund > 20 && r.sanft[0] === 'gelandet' && r.danach[0] === 'gelandet' && r.hart !== 'gelandet' && r.schnell !== 'gelandet' && Math.abs(r.anzeige - 1.5) < .1;
        melde('landen', ok ? 'OK' : r.auf ? 'FEHLER' : 'OFFEN', `Gichtbühne (${r.ort}) Fläche „${r.auf || 'keine'}“ ${r.ueberGrund} m über Grund: sanft ${r.sanft.join(' ')}, liegt ${r.danach[0]}, 2,2 m/s Sinken ${r.hart}, 3 m/s ${r.schnell}, Anzeige am Start ${r.anzeige} m, 1–6 m darunter ${r.unten || 'frei (Bühne ohne Unterbau im Aufprall)'}`);
      }
    }

    // ---------------------------------------------------------------- aufprall_anlagen: Strahlen von außen auf jedes Teil, gezeichnete Netze (Stufe nah) gegen den Aufprall.
    // Loch im Aufprall = Strahl trifft ein Netz, der Aufprall (Radius 0) erst 0,5 m dahinter oder gar nicht. Unsichtbare Wand = Aufprall mit Drohnenradius,
    // obwohl ein Rohr mit Drohnenradius + 5 cm um den Strahl bis 0,3 m dahinter kein Netz trifft. Dazu feste Proben mitten in den massiven Heldenbauten
    // (Kamine, Gasometer, Winderhitzer, Hochöfen; Lage aus helden.json „messung“): dort muss Aufprall sein.
    // Gewertet wird der Aufprall an den Anlagen: Hält vorher eine Baumkrone, ein Stamm oder ein Gebäude des Umlands (eigene Prismen, gezeichnet von Wald und Gebäuden)
    // die Drohne auf, ist der Strahl verdeckt und zählt nicht mit. Heldenbauten (helden/) zählen als gezeichnet, ihre Netze stehen mit in der Liste, ebenso in Fassung (b)
    // die Hallen im Parkkern (helden/hallen.glb) und die Hallen des Parks ohne Fotonetz (anlagen.json „park“): Ihre Prismen heißen zwar „Gebäude“ wie die des Umlands,
    // stehen aber in helden/hallen_kollision.json bzw. der Kollision des Parks. Hält die Drohne in einem dieser Prismen, wird der Strahl wie an einer Anlage gewertet.
    // Die Grenzen (Loch 5 %, unsichtbare Wand 2 %) gelten für Strahlen mit Treffer (Netz oder Aufprall); Strahlen ohne jeden Treffer stehen nur in der Ausgabe.
    // Bei FEHLER: Beispiele zuerst, dann je Teil [Wände, Löcher, Strahlen mit Treffer]
    if (will('aufprall_anlagen')) {
      const anl = lies('anlagen/anlagen.json'), hallen = [...(lies('helden/hallen_kollision.json') ?? []), ...(anl?.park?.kollision ? lies('anlagen/' + anl.park.kollision) ?? [] : [])]
        .filter(k => Array.isArray(k?.[0]) && k[0].length > 2 && (k[3] == null || k[3] === 'Gebäude')).map(k => [k[0], k[1], k[2]]);
      const r = await p.evaluate(async hallen => {
        const w = karte.terrain, E = karte.eigenes, { Raycaster, Vector3 } = karte.werkzeug; if (!E?.wurzel) return null;
        const alle = [], aus = {}, bsp = [], vorlauf = [], BAUM = /^(Baumkrone|Baumstamm)$/, wodurch = {};
        E.wurzel.traverse(m => { if (m.isMesh && !/_mittel|_fern/.test(m.name + ' ' + (m.parent?.name ?? ''))) alle.push(m); });
        for (const q of Object.values(E.helden?.teile ?? {})) for (const m of q.nah) alle.push(m);
        // Hallen im Kern (Fassung (b), eine Stufe, immer sichtbar) gegen ihr Bild prüfen. istHalle: Punkt in einem Hallenprisma oder höchstens 0,35 m davor
        let hallenNetze = 0; E.helden?.hallen?.traverse(m => { if (m.isMesh) { alle.push(m); hallenNetze++; } });
        const hz = new Map(), bei = (x, z, u, r) => { let s = false; for (let i = 0, j = u.length - 1; i < u.length; j = i++) { const [o, l] = u[i], [c, q] = u[j], f = c - o, g = q - l; if (l > z !== q > z && x < (z - l) * f / g + o) s = !s; const m = Math.min(1, Math.max(0, ((x - o) * f + (z - l) * g) / (f * f + g * g || 1))); if ((x - o - f * m) ** 2 + (z - l - g * m) ** 2 <= r * r) return true; } return s; };
        for (const h of hallen) { const xs = h[0].map(q => q[0]), zs = h[0].map(q => q[1]); for (let i = Math.floor((Math.min(...xs) - 1) / 12); i <= Math.floor((Math.max(...xs) + 1) / 12); i++) for (let j = Math.floor((Math.min(...zs) - 1) / 12); j <= Math.floor((Math.max(...zs) + 1) / 12); j++) { const k = i * 1e4 + j; if (!hz.has(k)) hz.set(k, []); hz.get(k).push(h); } }
        const istHalle = (x, y, z) => (hz.get(Math.floor(x / 12) * 1e4 + Math.floor(z / 12)) ?? []).some(([u, lo, hi]) => y > lo - .35 && y < hi + .35 && bei(x, z, u, .35));
        // Heldennetze liegen als Int16 mit Knotenmaßstab vor (KHR_mesh_quantization): Ecken für den Abstand mit matrixWorld in Spielkoordinaten holen
        const welt = new Map();
        for (const m of alle) {
          m.geometry.computeBoundingSphere(); m.geometry.computeBoundingBox(); m.updateWorldMatrix(true, false);
          const e = m.matrixWorld.elements, eins = e.every((v, i) => Math.abs(v - (i % 5 === 0 ? 1 : 0)) < 1e-9);
          welt.set(m, eins ? { box: m.geometry.boundingBox, M: null } : { box: m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld), M: m.matrixWorld });
        }
        const strahl = new Raycaster(), trifft = (o, d, l) => { strahl.set(o, d); strahl.far = l; const t = strahl.intersectObjects(alle, false)[0]; return t ? t.distance : null; };
        // Nächstes Dreieck (Stufe nah) zu P bis zum Abstand max: Dreiecke mit Hülle weiter weg überspringen
        // Nächster Punkt auf dem Dreieck (Ericson, Real-Time Collision Detection 5.1.5), Abstand zu P
        const va = new Vector3(), vb = new Vector3(), vc = new Vector3();
        const dreieckAbstand = (P, A, B, C) => {
          const abx = B.x - A.x, aby = B.y - A.y, abz = B.z - A.z, acx = C.x - A.x, acy = C.y - A.y, acz = C.z - A.z, apx = P.x - A.x, apy = P.y - A.y, apz = P.z - A.z;
          const d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz; let qx, qy, qz;
          const bpx = P.x - B.x, bpy = P.y - B.y, bpz = P.z - B.z, d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz;
          const cpx = P.x - C.x, cpy = P.y - C.y, cpz = P.z - C.z, d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz;
          const vc_ = d1 * d4 - d3 * d2, vb_ = d5 * d2 - d1 * d6, va_ = d3 * d6 - d5 * d4;
          if (d1 <= 0 && d2 <= 0) [qx, qy, qz] = [A.x, A.y, A.z];
          else if (d3 >= 0 && d4 <= d3) [qx, qy, qz] = [B.x, B.y, B.z];
          else if (vc_ <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); [qx, qy, qz] = [A.x + abx * v, A.y + aby * v, A.z + abz * v]; }
          else if (d6 >= 0 && d5 <= d6) [qx, qy, qz] = [C.x, C.y, C.z];
          else if (vb_ <= 0 && d2 >= 0 && d6 <= 0) { const w2 = d2 / (d2 - d6); [qx, qy, qz] = [A.x + acx * w2, A.y + acy * w2, A.z + acz * w2]; }
          else if (va_ <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { const w2 = (d4 - d3) / ((d4 - d3) + (d5 - d6)); [qx, qy, qz] = [B.x + (C.x - B.x) * w2, B.y + (C.y - B.y) * w2, B.z + (C.z - B.z) * w2]; }
          else { const dn = 1 / (va_ + vb_ + vc_), v = vb_ * dn, w2 = vc_ * dn; [qx, qy, qz] = [A.x + abx * v + acx * w2, A.y + aby * v + acy * w2, A.z + abz * v + acz * w2]; }
          return Math.hypot(P.x - qx, P.y - qy, P.z - qz);
        };
        const naechstesDreieck = (P, max) => {
          let best = max;
          for (const m of alle) {
            const g = m.geometry, { box: bb, M } = welt.get(m); if (P.x < bb.min.x - best || P.x > bb.max.x + best || P.y < bb.min.y - best || P.y > bb.max.y + best || P.z < bb.min.z - best || P.z > bb.max.z + best) continue;
            const pos = g.attributes.position, idx = g.index, n = idx ? idx.count : pos.count;
            for (let i = 0; i < n; i += 3) {
              const a = idx ? idx.getX(i) : i, b = idx ? idx.getX(i + 1) : i + 1, c = idx ? idx.getX(i + 2) : i + 2;
              va.fromBufferAttribute(pos, a); vb.fromBufferAttribute(pos, b); vc.fromBufferAttribute(pos, c); if (M) { va.applyMatrix4(M); vb.applyMatrix4(M); vc.applyMatrix4(M); }
              if (Math.min(va.x, vb.x, vc.x) > P.x + best || Math.max(va.x, vb.x, vc.x) < P.x - best || Math.min(va.z, vb.z, vc.z) > P.z + best || Math.max(va.z, vb.z, vc.z) < P.z - best || Math.min(va.y, vb.y, vc.y) > P.y + best || Math.max(va.y, vb.y, vc.y) < P.y - best) continue;
              const dd = dreieckAbstand(P, va, vb, vc); if (dd < best) best = dd;
            }
          }
          return best;
        };
        for (const [name, q] of Object.entries(E.teile ?? {})) {
          if (!q.nah.length) continue;
          const box = q.box, c = box.getCenter(new Vector3()), gr = box.getSize(new Vector3()), R = Math.hypot(gr.x, gr.z) / 2 + 8; let n = 0, gleich = 0, loch = 0, wand = 0, ohne = 0, verdeckt = 0, halle = 0;
          for (const hf of [.15, .4, .7]) for (let az = 0; az < 360; az += 22.5) for (const el of [-12, 0, 12]) {
            const a = az * Math.PI / 180, e = el * Math.PI / 180, y = box.min.y + gr.y * hf, ziel = new Vector3(c.x, y, c.z);
            const o = new Vector3(c.x + Math.sin(a) * R, y - Math.sin(e) * R, c.z - Math.cos(a) * R), d = ziel.clone().sub(o), L = d.length(); d.normalize();
            if (o.y < w.height(o.x, o.z) + 1 || w.hit(o.x, o.y, o.z, .3)) continue;            // Anfang im Boden oder schon in einer Anlage
            n++; const m = trifft(o, d, L);
            let f0 = null, fd = null, was = ''; for (let s = 0; s <= L && (f0 == null || fd == null); s += .02) { const x = o.x + d.x * s, yy = o.y + d.y * s, z = o.z + d.z * s; if (yy < w.height(x, z)) break; if (fd == null) { const h = w.hit(x, yy, z, .155); if (h) { fd = s; was = h; } } if (f0 == null && w.hit(x, yy, z, 0)) f0 = s; }
            // Baum oder Gebäude des Umlands vor der Anlage: verdeckt. Halt an einer Halle (Kern oder Park, Punkt 0,3 m hinter dem Halt): wird gewertet
            const fremd = fd != null && (BAUM.test(was) || was === 'Gebäude' && !istHalle(o.x + d.x * (fd + .3), o.y + d.y * (fd + .3), o.z + d.z * (fd + .3)));
            if (fremd && (m == null || fd < m - .3)) { n--; verdeckt++; wodurch[was] = (wodurch[was] ?? 0) + 1; continue; }
            if (fd != null && was === 'Gebäude' && !fremd) halle++;
            if (m == null && f0 == null) { ohne++; continue; }
            if (m != null && (f0 == null || f0 > m + .5)) { loch++; if (bsp.length < 12) bsp.push(['loch', name, az, el, hf, m && +m.toFixed(2), f0 && +f0.toFixed(2)]); }
            else if (m != null && Math.abs(f0 - m) < .5) gleich++;
            if (fd != null && (m == null || fd < m - .3)) {
              // Aufprall vor dem Netz: Abstand des Drohnenmittelpunkts zum nächsten gezeichneten Dreieck. Dünnes (Geländer, Stangen) streift der Strahl oft nur,
              // dann liegt das Dreieck neben dem Strahl. Unsichtbare Wand = nächstes Dreieck weiter als Drohnenradius + 0,35 m
              const P = o.clone().addScaledVector(d, fd), ab = naechstesDreieck(P, 1.5);
              vorlauf.push(Math.min(ab, 9.99));
              if (ab > .155 + .35) { wand++; if (bsp.length < 12) bsp.push(['wand', name, az, el, hf, m && +m.toFixed(2), +fd.toFixed(2), +ab.toFixed(2), [P.x, P.y, P.z].map(v => +v.toFixed(1))]); }
            }
          }
          aus[name] = { n, gleich, loch, wand, ohne, verdeckt, halle };
          await new Promise(ok => setTimeout(ok, 0));
        }
        // Feste Proben mitten in den massiven Heldenbauten (Messung aus dem Laser, helden.json „messung“): Kamine auf 30 % der Höhe, Gasometer auf halber Mantelhöhe,
        // jeder Winderhitzer auf halber Höhe, Hochöfen in der Ofenachse 25 m hoch (Schacht). Ohne Messung: Mitte der Heldenteile Kamin und Gasometer auf 30 % der Höhe
        const fest = [], M = E.helden?.plan?.messung ?? {}, probe = (n, x, y, z) => fest.push([n, w.hit(x, y, z, .155) || 'frei', [x, y, z].map(v => +v.toFixed(1))]);
        for (const k of M.kamine ?? []) probe(k.name, k.x, k.boden_y + (k.spitze_y - k.boden_y) * .3, k.z);
        if (M.gasometer) probe('gasometer', M.gasometer.x, (M.gasometer.boden_y + M.gasometer.dach_rand_y) / 2, M.gasometer.z);
        for (const [i, [x, z]] of (M.winderhitzer5?.mitten ?? []).entries()) probe('winderhitzer5_' + (i + 1), x, (M.winderhitzer5.haube_y ?? 40) / 2, z);
        for (const [j, reihe] of (M.winderhitzer_nord?.reihen ?? []).entries()) for (const [i, e] of reihe.entries()) probe(`winderhitzer_nord_${j + 1}${i + 1}`, e.x, (e.boden + e.oben) / 2, e.z);
        for (const h of [M.hochofen5 && { nr: 5, ...M.hochofen5 }, ...(M.hochofen12 ?? [])].filter(Boolean)) probe('hochofen' + h.nr, h.achse[0], 25, h.achse[1]);
        if (!fest.length) for (const [n, q] of Object.entries(E.helden?.teile ?? {})) if (/kamin|gasometer/.test(n)) { const c = q.box.getCenter(new Vector3()); probe(n, c.x, q.box.min.y + (q.box.max.y - q.box.min.y) * .3, c.z); }
        vorlauf.sort((a, b) => a - b); const qn = f => vorlauf.length ? +vorlauf[Math.min(vorlauf.length - 1, Math.floor(f * vorlauf.length))].toFixed(2) : null;
        return { aus, bsp, fest, wodurch, hallenNetze, hallenPrismen: hallen.length, rohre: E.rohre?.length ?? 0, prismen: [...new Set([...w.grid.values()].flat())].length, vorlauf: { n: vorlauf.length, q50: qn(.5), q90: qn(.9), q98: qn(.98), ueber1m: vorlauf.filter(v => v > 1).length } };
      }, hallen);
      if (!r) melde('aufprall_anlagen', 'OFFEN', 'anlagen.glb fehlt – nicht prüfbar');
      else {
        const sum = Object.values(r.aus).reduce((s, e) => Object.fromEntries(Object.keys(s).map(k => [k, s[k] + e[k]])), { n: 0, loch: 0, wand: 0, gleich: 0, ohne: 0, verdeckt: 0, halle: 0 });
        const mit = sum.n - sum.ohne, pr = v => (100 * v / Math.max(1, mit)).toFixed(1).replace('.', ','), leer = r.fest.filter(f => f[1] === 'frei');
        const ok = mit > 0 && sum.wand <= mit * .02 && sum.loch <= mit * .05 && r.fest.length >= 5 && !leer.length;
        melde('aufprall_anlagen', ok ? 'OK' : 'FEHLER', `${sum.n} Strahlen an ${Object.keys(r.aus).length} Teilen, davon ${mit} mit Treffer (Netz oder Aufprall) und ${sum.ohne} ohne; ${sum.verdeckt} weitere von Bäumen oder Gebäuden des Umlands verdeckt (${Object.entries(r.wodurch).map(([k, v]) => k + ' ' + v).join(', ')}), ${sum.halle} halten an Hallen (${r.hallenPrismen} Hallenprismen, ${r.hallenNetze} Hallennetze des Kerns im Vergleich). Von den Strahlen mit Treffer: ${sum.gleich} gleich (±0,5 m), ${sum.loch} Loch im Aufprall (${pr(sum.loch)} %, Grenze 5 %), ${sum.wand} unsichtbare Wand (${pr(sum.wand)} %, Grenze 2 %; Aufprall vor dem Netz: Abstand Drohnenmitte – nächstes Dreieck in m ${JSON.stringify(r.vorlauf)}); ${r.prismen} Prismen, ${r.rohre} Rohre; Mitte massiv (${r.fest.length} Proben): ${leer.length ? 'FREI ' + leer.map(f => f[0] + ' ' + f[2].join('/')).join(', ') : r.fest.map(f => f[0] + ' ' + f[1]).join(', ')}`, ok ? undefined : { bsp: r.bsp, fest: leer, je: Object.fromEntries(Object.entries(r.aus).filter(([, e]) => e.wand || e.loch).map(([k, e]) => [k, [e.wand, e.loch, e.n - e.ohne]])) });
      }
    }

    // ---------------------------------------------------------------- durchflug_frei: unter einer Rohrbrücke hindurch (anlagen.json „durchfluege“, sonst die längste hohe Leitung), Gegenprobe durchs Rohr
    if (will('durchflug_frei')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, E = karte.eigenes, aus = [];
        // Durchflüge, deren Mitte im ausgeschnittenen Fotonetz liegt (Heldengrundriss oder Parkkern in Fassung (b)), entfallen: darüber ist kein Fotonetz mehr
        let wege = (E?.plan?.durchfluege ?? []).filter(d => d?.von?.length === 3 && d?.bis?.length === 3 && !E.helden?.geschnitten?.((d.von[0] + d.bis[0]) / 2, (d.von[1] + d.bis[1]) / 2, (d.von[2] + d.bis[2]) / 2)).map(d => ({ name: d.name, von: d.von, bis: d.bis, quelle: 'anlagen.json' }));
        if (!wege.length) {
          // Rohrleitung, die mindestens 5 m über dem Gelände waagrecht über 15 m läuft: quer darunter auf halber lichter Höhe, 30 m lang
          const kand = (E?.rohre ?? []).map(k => { const l = Math.hypot(k.b[0] - k.a[0], k.b[2] - k.a[2]), mx = (k.a[0] + k.b[0]) / 2, mz = (k.a[2] + k.b[2]) / 2, frei = k.unten - w.height(mx, mz); return { k, l, mx, mz, frei }; }).filter(e => e.l > 15 && e.frei > 5 && Math.abs(e.k.a[1] - e.k.b[1]) < 2).sort((a, c) => c.l - a.l);
          for (const e of kand.slice(0, 3)) { const ux = (e.k.b[0] - e.k.a[0]) / e.l, uz = (e.k.b[2] - e.k.a[2]) / e.l, y = w.height(e.mx, e.mz) + e.frei / 2; wege.push({ name: e.k.name, von: [e.mx + uz * 15, y, e.mz - ux * 15], bis: [e.mx - uz * 15, y, e.mz + ux * 15], rohr: [e.mx, (e.k.a[1] + e.k.b[1]) / 2, e.mz], quelle: 'rohre.json' }); }
        }
        if (!wege.length && E?.wurzel) {
          // Ohne Angaben: Durchflüge unter Brücken und Bühnen aus den Prismen suchen. Prisma mit Unterkante 5–15 m über dem Gelände und höchstens 3 m dick,
          // darunter auf halber lichter Höhe 20 m quer in vier Richtungen frei (0,455 m), und das Bild ist dort auch offen (Strahl entlang des Wegs trifft kein Netz)
          const { Raycaster, Vector3 } = karte.werkzeug, netze = []; E.wurzel.traverse(m => { if (m.isMesh && !/_mittel|_fern/.test(m.name)) netze.push(m); });
          const strahl = new Raycaster(), alle = [...new Set([...w.grid.values()].flat())];
          const kand = alle.filter(e => e.high - e.low <= 3).map(e => { const mx = e.points.reduce((t, q) => t + q[0], 0) / e.points.length, mz = e.points.reduce((t, q) => t + q[1], 0) / e.points.length, g = w.height(mx, mz); return { e, mx, mz, licht: e.low - g, g }; })
            .filter(k => k.licht > 5 && k.licht < 15 && Math.abs(k.mx) < 600 && Math.abs(k.mz) < 600);
          for (let i = 0; i < kand.length && wege.length < 3; i += Math.max(1, Math.floor(kand.length / 400))) {
            const k = kand[i], y = k.g + k.licht / 2; if (wege.some(d => Math.hypot(d.mitte[0] - k.mx, d.mitte[2] - k.mz) < 40)) continue;
            for (const az of [0, 45, 90, 135]) {
              const a = az * Math.PI / 180, ux = Math.sin(a), uz = -Math.cos(a); let gut = true;
              for (let s = -10; s <= 10 && gut; s += .25) { const x = k.mx + ux * s, z = k.mz + uz * s; if (frei(x, y, z, .455) || y - w.height(x, z) < 1.5) gut = false; }
              if (!gut) continue;
              strahl.set(new Vector3(k.mx - ux * 10, y, k.mz - uz * 10), new Vector3(ux, 0, uz)); strahl.far = 20; const bildFrei = !strahl.intersectObjects(netze, false).length;
              strahl.set(new Vector3(k.mx, y, k.mz), new Vector3(0, 1, 0)); strahl.far = k.licht; const oben = strahl.intersectObjects(netze, false).length > 0;
              if (bildFrei && oben) { wege.push({ name: k.e.name + ' (gefunden)', von: [k.mx - ux * 10, y, k.mz - uz * 10], bis: [k.mx + ux * 10, y, k.mz + uz * 10], mitte: [k.mx, y, k.mz], quelle: 'Suche in den Prismen' }); break; }
            }
          }
        }
        for (const d of wege) {
          const L = Math.hypot(d.bis[0] - d.von[0], d.bis[1] - d.von[1], d.bis[2] - d.von[2]); let treffer = '', boden = 0, decke = 0;
          for (let s = 0; s <= L; s += .1) {
            const t = s / L, x = d.von[0] + (d.bis[0] - d.von[0]) * t, y = d.von[1] + (d.bis[1] - d.von[1]) * t, z = d.von[2] + (d.bis[2] - d.von[2]) * t;
            if (!treffer && frei(x, y, z, .155 + .3)) treffer = frei(x, y, z, .155 + .3) + ' bei ' + s.toFixed(1) + ' m';
            if (y - w.height(x, z) < .5) boden++;
            for (let h = .5; h < 15; h += .25) if (w.hit(x, y + h, z, .05)) { decke++; break; }
          }
          aus.push({ name: d.name, quelle: d.quelle, laenge: +L.toFixed(1), von: d.von.map(v => +v.toFixed(1)), bis: d.bis.map(v => +v.toFixed(1)), treffer, boden, unterDach: decke, rohr: d.rohr ? w.hit(...d.rohr, .155) || 'frei' : null });
        }
        return aus;
      });
      if (!r.length) melde('durchflug_frei', 'OFFEN', 'keine Durchflüge in anlagen.json, keine Rohre, kein offener Durchflug unter einer Anlage gefunden');
      else {
        const ok = r.every(e => !e.treffer && !e.boden && e.unterDach > 0 && e.rohr !== 'frei');
        melde('durchflug_frei', ok ? 'OK' : 'FEHLER', r.map(e => `${e.name} (${e.quelle}, ${e.laenge} m von ${e.von} bis ${e.bis}): ${e.treffer || 'frei mit 0,45 m Abstand'}, ${e.unterDach} Proben unter einer Anlage${e.rohr ? ', mitten im Rohr ' + e.rohr : ''}${e.boden ? ', ' + e.boden + ' Proben am Boden' : ''}`).join(' · '));
      }
    }

    // ---------------------------------------------------------------- kartenrand: Rand und Decke sind „Kartenrand“, kurz davor nicht; Blick vom Rand ohne Himmelsloch
    if (will('kartenrand')) {
      const r = await p.evaluate(() => {
        const w = karte.terrain, V = karte.werkzeug.Vector3, probe = (x, y, z) => w.check({ p: new V(x, y, z), v: new V(1, 0, 0), speed: 1, normal: new V(0, 1, 0) }) || 'frei';
        const hoch = (x, z) => w.height(x, z) + 60;
        return { decke: w.ceiling, ost: [probe(999, hoch(999, 300), 300), probe(1000.5, hoch(999, 300), 300)], west: [probe(-999, hoch(-999, -200), -200), probe(-1000.5, hoch(-999, -200), -200)], nord: [probe(100, hoch(100, -999), -999), probe(100, hoch(100, -999), -1000.5)], sued: [probe(-300, hoch(-300, 999), 999), probe(-300, hoch(-300, 999), 1000.5)], oben: [probe(400, w.ceiling - 1, 400), probe(400, w.ceiling + .5, 400)] };
      });
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const loch = [];
      // Die Himmelsfarbe kommt aus der obersten Bildzeile. Steht direkt vor der Kamera ein Haus oder ein Baum (Meiderich am Nordrand), wäre das die Farbe der Wand
      // und jede gleichfarbige Fläche unten zählte als Loch: dann den Blick entlang des Rands versetzen, bis oben Himmel ist (blau überwiegt)
      for (const [name, x0, z0, rx, rz] of [['ost', 990, 0, 1, 0], ['west', -990, 100, -1, 0], ['nord', 0, -990, 0, -1], ['sued', 200, 990, 0, 1]]) {
        let png, px, himmel, ort;
        for (const s of [0, 150, -150, 300, -300]) {
          const x = x0 + Math.abs(rz) * s, z = z0 + Math.abs(rx) * s, y = await p.evaluate(([x, z]) => karte.terrain.height(x, z) + 5, [x, z]);
          await p.evaluate(([e, l]) => kameraTest(e, l, 60, .2), [[x, y, z], [x + rx * 100, y - 4, z + rz * 100]]); await warte(p);
          png = await bild(p, 'rand_' + name); px = (u, v) => { const i = (v * png.width + u) * 4; return [png.data[i], png.data[i + 1], png.data[i + 2]]; };
          himmel = [0, 0, 0]; for (let u = 0; u < png.width; u += 8) { const c = px(u, 2); himmel = himmel.map((h, k) => h + c[k] / (png.width / 8)); }
          ort = [x, z]; if (himmel[2] > himmel[0] + 15) break;
        }
        let n = 0, l = 0; for (let v = Math.round(png.height * .62); v < png.height; v += 3) for (let u = 0; u < png.width; u += 3) { const c = px(u, v); n++; if (Math.abs(c[0] - himmel[0]) + Math.abs(c[1] - himmel[1]) + Math.abs(c[2] - himmel[2]) < 12) l++; }
        loch.push([name + (ort[0] !== x0 || ort[1] !== z0 ? ` (${ort.join('/')})` : ''), +(100 * l / n).toFixed(2)]);
      }
      const ok = ['ost', 'west', 'nord', 'sued', 'oben'].every(k => r[k][0] === 'frei' && r[k][1] === 'Kartenrand') && loch.every(a => a[1] < .5);
      melde('kartenrand', ok ? 'OK' : 'FEHLER', `Decke y ${r.decke}; ${['ost', 'west', 'nord', 'sued', 'oben'].map(k => `${k} ${r[k].join(' → ')}`).join(', ')}; Himmelsfarbe unter dem Horizont: ${loch.map(a => a.join(' ') + ' %').join(', ')}`);
      await p.evaluate(() => document.querySelectorAll('style').forEach(s => /visibility:hidden/.test(s.textContent) && s.remove()));
    }

    // ---------------------------------------------------------------- dateien_im_budget: geladene Dateien gegen die Budgetregel aus tools/build.cjs (Grenze 80 MB)
    if (will('dateien_im_budget')) {
      const geladen = await p.evaluate(() => checkFlight().grafik.dateien ?? []), inhalt = JSON.parse(fs.readFileSync(path.join(site, 'assets/inhalt.json'), 'utf8'));
      const regel = require('../tools/build.cjs').kartenRegeln()['Duisburg-Nord'];
      if (!regel) melde('dateien_im_budget', 'FEHLER', 'keine Budgetregel „Duisburg-Nord“ in tools/build.cjs');
      else {
        const nichtGezaehlt = geladen.filter(f => !regel(f.replace(/\.gz$/, ''))), mb = geladen.reduce((a, f) => a + (inhalt[f] ?? 0), 0) / 1048576;
        const gezaehlt = Object.entries(inhalt).filter(([f]) => regel(f.replace(/\.gz$/, ''))), mbRegel = gezaehlt.reduce((a, [, b]) => a + b, 0) / 1048576, ungenutzt = gezaehlt.filter(([f]) => !geladen.includes(f)).map(([f]) => f);
        melde('dateien_im_budget', !nichtGezaehlt.length && mbRegel <= 80 ? 'OK' : 'FEHLER', `${geladen.length} Dateien geladen, ${mb.toFixed(1)} MB; Budgetregel zählt ${mbRegel.toFixed(1)} MB (Grenze 80); geladen, aber nicht gezählt: ${nichtGezaehlt.length}; gezählt, nicht geladen: ${ungenutzt.length}`, nichtGezaehlt.length || ungenutzt.length ? { nichtGezaehlt, ungenutzt } : undefined);
      }
    }

    // ---------------------------------------------------------------- budget_raster: 5 × 5 Orte, 4 Höhen, 8 Richtungen (800 Blicke), Grenzen 300 Aufrufe, 1,5 Mio. Dreiecke, 400 MB
    // Mit dem Sichtfeld des Spiels im Flug (116° waagrecht, Vorgabe in src/game.js) im Seitenverhältnis des iPhones (2556 × 1179), wie test/budget.cjs;
    // die dichtesten Blicke im Werk zusätzlich mit dem größten Sichtfeld aus dem Menü (140°). Danach wieder 1280 × 720 für die übrigen Fälle
    if (will('budget_raster')) {
      const BI = 1280, HI = Math.round(BI * 1179 / 2556), senkrecht = w => 2 * Math.atan(Math.tan(w * Math.PI / 360) / (BI / HI)) * 180 / Math.PI, aus = { max: { aufrufe: 0, dreiecke: 0, texturMB: 0 }, wo: {} };
      await p.setViewportSize({ width: BI, height: HI }); await warte(p, 200);
      const blick = async (e, l, fov, wo) => {
        await p.evaluate(([e, l, f]) => kameraTest(e, l, f, .2), [e, l, fov]);
        await p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))));
        const g = await p.evaluate(() => checkFlight().grafik);
        for (const k of ['aufrufe', 'dreiecke', 'texturMB']) if (g[k] > aus.max[k]) { aus.max[k] = g[k]; aus.wo[k] = wo; }
      };
      for (const x of [-800, -400, 0, 400, 800]) for (const z of [-800, -400, 0, 400, 800]) for (const h of [2, 20, 80, 200]) {
        const y = await p.evaluate(([x, z, h]) => { const w = karte.terrain; let y = w.height(x, z) + h; while (w.hit(x, y, z, .5) && y < w.ceiling - 5) y += 2; return Math.min(y, w.ceiling - 5); }, [x, z, h]);
        for (let r = 0; r < 8; r++) { const a = r * Math.PI / 4; await blick([x, y, z], [x + Math.sin(a) * 100, y - 12, z - Math.cos(a) * 100], senkrecht(116), [x, z, h, r * 45, 116]); }
      }
      // Dazu die dichtesten Blicke im Werk: Gichtbühne (erster Start), Cowperplatz, über dem Gasometer, Hochofen 2, Möllerbunker in alle Richtungen, 116° und 140°
      for (const [x, z, h] of [[-6.6, -12, 62], [52, -58, 3], [181, -85, 40], [70, -130, 15], [40, -200, 25]]) {
        const y = await p.evaluate(([x, z, h]) => { const w = karte.terrain; let y = w.height(x, z) + h; while (w.hit(x, y, z, .5) && y < w.ceiling - 5) y += 1; return y; }, [x, z, h]);
        for (const fov of [116, 140]) for (let r = 0; r < 8; r++) { const a = r * Math.PI / 4; await blick([x, y, z], [x + Math.sin(a) * 100, y - 20, z - Math.cos(a) * 100], senkrecht(fov), [x, z, h, r * 45, fov, 'werk']); }
      }
      await p.setViewportSize({ width: B, height: H }); await warte(p, 200);
      const ok = aus.max.aufrufe <= 300 && aus.max.dreiecke <= 1.5e6 && aus.max.texturMB <= 400;
      melde('budget_raster', ok ? 'OK' : 'FEHLER', `höchstens ${aus.max.aufrufe} Aufrufe, ${(aus.max.dreiecke / 1e6).toFixed(2)} Mio. Dreiecke, ${aus.max.texturMB} MB Textur (880 Blicke im Seitenverhältnis des iPhones, ${BI} × ${HI}, Sichtfeld 116° waagrecht, im Werk auch 140°)`, aus.wo);
    }

    // ---------------------------------------------------------------- bilder_je_sekunde: 20 s Flug ums Werk (Hochöfen, Gasometer, Bunker, Kraftzentrale)
    if (will('bilder_je_sekunde')) {
      const r = await p.evaluate(() => new Promise(fertig => {
        const w = karte.terrain, t0 = performance.now(), zeiten = []; let vor = t0;
        const schritt = jetzt => {
          const t = (jetzt - t0) / 20000, a = t * Math.PI * 2, x = Math.sin(a) * 260 + 60, z = Math.cos(a) * 230 - 90; let y = Math.max(w.height(x, z) + 18, 45 - 25 * Math.sin(a * 2)); while (w.hit(x, y, z, 1) && y < 200) y += 2;
          kameraTest([x, y, z], [x + Math.cos(a) * 60, y - 8, z - Math.sin(a) * 60], 75, .2); zeiten.push(jetzt - vor); vor = jetzt;
          if (t < 1) requestAnimationFrame(schritt); else { zeiten.shift(); const mittel = zeiten.reduce((s, v) => s + v, 0) / zeiten.length; fertig({ fps: 1000 / mittel, ms: mittel, langsam: zeiten.filter(v => v > 25).length }); }
        };
        requestAnimationFrame(schritt);
      }));
      melde('bilder_je_sekunde', r.fps >= 58 ? 'OK' : 'FEHLER', `${r.fps.toFixed(1)} Bilder/s im Mittel (${r.ms.toFixed(1)} ms), ${r.langsam} Bilder über 25 ms`);
    }

    // ---------------------------------------------------------------- linie_frei: Linienvorschläge aus src/linien/duisburg.js frei von Hindernissen: 3 m Abstand, in den engen Stücken (eng) 1,5 m
    if (will('linie_frei')) {
      let linien = null;
      try { const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, 'src/linien/duisburg.js')], bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error' }); const m = { exports: {} }; new Function('module', 'exports', out.outputFiles[0].text)(m, m.exports); linien = m.exports.default; } catch (e) { linien = null; }
      if (!linien?.length) melde('linie_frei', 'OFFEN', 'src/linien/duisburg.js fehlt');
      else {
        const aus = [];
        for (const l of linien) {
          const k = kurve(l.punkte, .5), laenge = k.reduce((s, q, i) => i ? s + Math.hypot(q[0] - k[i - 1][0], q[1] - k[i - 1][1], q[2] - k[i - 1][2]) : 0, 0);
          const bogen = [0]; for (let i = 1; i < k.length; i++) bogen.push(bogen[i - 1] + Math.hypot(k[i][0] - k[i - 1][0], k[i][1] - k[i - 1][1], k[i][2] - k[i - 1][2]));
          const r = await p.evaluate(([k, bogen, eng, R]) => {
            const w = karte.terrain; let knapp = 0, zu = [], grund = Infinity, draussen = 0;
            for (let i = 0; i < k.length; i++) {
              const [x, y, z] = k[i], s = bogen[i], schmal = eng.some(([a, b]) => s >= a && s <= b), r = schmal ? 1.5 : 3;
              if (x < R.x0 + 5 || x > R.x1 - 5 || z < R.z0 + 5 || z > R.z1 - 5 || y > w.ceiling - 5) draussen++; grund = Math.min(grund, y - w.height(x, z));
              const t = frei(x, y, z, r); if (t) { if (zu.length < 6) zu.push([+s.toFixed(0), x, y, z].map(v => +(+v).toFixed(1)).concat(t, r)); } else if (frei(x, y, z, 3)) knapp++;
            }
            return { knapp, zu, grund: +grund.toFixed(2), draussen };
          }, [k, bogen, l.eng ?? [], RECHTECK]);
          aus.push({ id: l.id, name: l.name, laenge: Math.round(laenge), punkte: k.length, ...r });
        }
        const ok = aus.every(e => !e.zu.length && e.grund >= 1.5 && !e.draussen);
        melde('linie_frei', ok ? 'OK' : 'FEHLER', aus.map(e => `${e.name} (${e.laenge} m): ${e.zu.length ? 'zu nah [Bogen, x, y, z, Hindernis, Abstand] ' + JSON.stringify(e.zu) : 'frei (3 m, in engen Stücken 1,5 m)'}, ${(100 * e.knapp / e.punkte).toFixed(1)} % in engen Stücken unter 3 m, tiefster Punkt ${e.grund} m über Grund${e.draussen ? ', ' + e.draussen + ' Punkte außerhalb' : ''}`).join(' · '));
      }
    }

    // ---------------------------------------------------------------- platzhalter: Karte ohne Anlagen bzw. ganz ohne eigene Dateien lädt trotzdem und meldet, was fehlt
    if (will('platzhalter')) {
      const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'drift-duisburg-')), aus = [];
      try {
        for (const [fall, weg, soll] of [['ohne_anlagen', ['duisburg/anlagen'], ['anlagen.glb', 'kollision.json']], ['ohne_karte', ['duisburg'], ['boden']]]) {
          const ziel = path.join(tmp, fall); fs.cpSync(site, ziel, { recursive: true, mode: fs.constants.COPYFILE_FICLONE });
          for (const w of weg) fs.rmSync(path.join(ziel, 'assets', w), { recursive: true, force: true });
          const ih = path.join(ziel, 'assets/inhalt.json'), inhalt = JSON.parse(fs.readFileSync(ih, 'utf8'));
          for (const f of Object.keys(inhalt)) if (weg.some(w => f.startsWith(w + '/'))) delete inhalt[f];
          fs.writeFileSync(ih, JSON.stringify(inhalt));
          const s2 = await server(ziel), b2 = await start(), f2 = [];
          try {
            const p2 = await seite(b2, s2.address().port, 'map=duisburg&test&fest', f2, true);
            const g = await p2.evaluate(() => new Promise(ok => { kameraTest([60, 40, 60], [0, 20, 0], 66); setTimeout(() => { const g = checkFlight().grafik; ok({ platzhalter: g.platzhalter, dreiecke: g.dreiecke, menue: !document.querySelector('#menu').hidden, starts: karte.starts.length }); }, 700); }));
            const gemeldet = soll.every(t => g.platzhalter.some(q => q.includes(t)));
            aus.push([fall, gemeldet && g.menue && g.starts >= 5 && !f2.length, { ...g, platzhalter: g.platzhalter.length > 8 ? g.platzhalter.length + ' Stück' : g.platzhalter, fehler: f2 }]);
          } catch (e) { aus.push([fall, false, { fehler: [...f2, e.message] }]); }
          finally { await b2.close(); s2.close(); fs.rmSync(ziel, { recursive: true, force: true }); }
        }
      } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
      melde('platzhalter', aus.every(a => a[1]) ? 'OK' : 'FEHLER', aus.map(([f, gut, d]) => `${f}: ${gut ? 'lädt, meldet Platzhalter' : 'FEHLER'} ${JSON.stringify(d).slice(0, 300)}`).join(' · '));
    }

    // ---------------------------------------------------------------- Ansichten zum Ansehen (nur mit --bilder)
    if (mitBildern && will('ansichten')) {
      await p.addStyleTag({ content: 'body>*:not(canvas){visibility:hidden!important}' });
      const blicke = { start_menue: null, ueberblick: [[320, 180, 260], [40, 30, -80]], cowperplatz: [[52, 0, -58], [-0.1, 32, -2.8]], gasometer: [[232, 0, -40], [181.4, 12, -85.1]] };
      blicke.start_menue = await p.evaluate(() => [karte.starts[0].eye, karte.starts[0].look]);
      for (const [name, [e, l]] of Object.entries(blicke)) {
        const [e2, l2] = await p.evaluate(([e, l]) => { const w = karte.terrain; if (e[1] === 0) e = [e[0], w.height(e[0], e[2]) + 2, e[2]]; return [e, l]; }, [e, l]);
        await p.evaluate(([e, l]) => kameraTest(e, l, 66, .2), [e2, l2]); await warte(p, 600); await bild(p, 'ansicht_' + name);
      }
      melde('ansichten', 'OK', 'Bilder in ' + path.relative(wurzel, ablage));
    }
  } finally { await b.close(); s.close(); }
  process.exit(ergebnis.some(e => e[1] === 'FEHLER') ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
