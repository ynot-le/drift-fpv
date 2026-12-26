// Gelände (src/gelaende.js, src/rtin.js) und Physik auf dem Gelände.
// node test/gelaende.cjs [--site <ordner>] [--ohne-browser]
// Ohne Browser: hoehe_an_rasterpunkten, bild_gleich_aufprall (alle Kacheln, feinste Stufe, Strahl gegen das gezeichnete Netz), kanten_dicht (Aufprallhöhe stetig
// über Kachelkanten), rutschen_ueber_kanten (Hubregel wie w8.check: kein „Hang“ auf flachem Boden, Gegenprobe Hang über 30°), vorschau_wie_spiel (Hubregel
// und landbare Flächen in src/vorschau.js mit der Zeit seit der letzten Prüfung).
// Mit Browser (Teufelsberg geladen): bild_gleich_aufprall im Spiel (1000 Punkte ≤ 60 m um die Kamera), hang_absturz, plateau_landung, wasser_ueber_art.
const fs = require('fs'), path = require('path');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site'));
const ergebnis = [], melde = (fall, ok, text, daten) => { ergebnis.push(ok); console.log(`${ok ? 'OK    ' : 'FEHLER'} ${fall.padEnd(24)} ${text}`); if (daten !== undefined) console.log('       ' + JSON.stringify(daten).slice(0, 900)); };

// src/gelaende.js als CommonJS bündeln (three aus node_modules)
function modul(datei = 'src/gelaende.js') {
  const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
// Zufall mit festem Startwert: jede Prüfung sieht dieselben Punkte
const zufall = (s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296)(20261223);

function ohneBrowser() {
  const { rasterLesen, Gelaende } = modul(), THREE = require('three');
  const roh = fs.readFileSync(path.join(wurzel, 'assets/teufelsberg/boden/hoehe.bin')), r = rasterLesen(roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length));
  // Bezugswerte aus der Lieferung des Bodens (DGM1, FERTIG_HOEHEN): Plateau, Drachenberg, Teufelssee
  const bezug = [['Plateau', -38.7, -135.5, 84.39, .03], ['Drachenberg', 494, -611, 67.95, .03], ['Teufelssee', -528, 610, .05, .01]];
  const g = new Gelaende(r), werte = bezug.map(([n, x, z, soll, tol]) => { const c = Math.round(x - r.x0), zr = Math.round(z - r.z0), ist = r.y[zr * r.b + c]; return [n, +ist.toFixed(3), Math.abs(ist - soll) <= tol]; });
  // An jeder Ecke der feinsten Stufe ist hoehe() genau der Rasterwert, auch auf Kachelkanten (dort nimmt die feinste Stufe alle Rasterpunkte auf).
  // Zwischen den Ecken liegt die Fläche des Dreiecks (Abweichung zum Raster wird berichtet)
  let ecken = 0, maxEcke = 0, maxRaster = 0, maxKante = 0;
  for (const k of g.kacheln) {
    const { vertices } = k.netz(.1);
    for (let v = 0; v < vertices.length / 2; v += 7) {
      const c = k.c0 + vertices[2 * v], zr = k.r0 + vertices[2 * v + 1], x = r.x0 + c * r.schritt, z = r.z0 + zr * r.schritt;
      const d = Math.abs(g.hoehe(x, z) - r.y[zr * r.b + c]);
      if (vertices[2 * v] % 256 === 0 || vertices[2 * v + 1] % 256 === 0) maxKante = Math.max(maxKante, d); else { maxEcke = Math.max(maxEcke, d); ecken++; }
    }
  }
  for (let i = 0; i < 20000; i++) { const c = Math.floor(zufall() * r.b), zr = Math.floor(zufall() * r.h); maxRaster = Math.max(maxRaster, Math.abs(g.hoehe(r.x0 + c, r.z0 + zr) - r.y[zr * r.b + c])); }
  melde('hoehe_an_rasterpunkten', werte.every(w => w[2]) && maxEcke < 1e-4 && maxKante < 1e-4, `Bezug ${werte.map(w => w[0] + ' ' + w[1]).join(', ')}; ${ecken} Netzecken Abweichung ${maxEcke.toExponential(1)} m, auf Kachelkanten ${maxKante.toExponential(1)} m; zwischen den Ecken bis ${maxRaster.toFixed(2)} m zum Raster (Nennfehler 0,1 m)`);
  // Kachelkanten: beide Nachbarn haben in der feinsten Stufe alle 257 Kantenpunkte, die Aufprallhöhe ist über die Kante stetig
  let sprung = 0, kantenPunkte = Infinity;
  for (const k of g.kacheln) { const { vertices } = k.netz(.1); let n = 0; for (let v = 0; v < vertices.length / 2; v++) if (vertices[2 * v] === 0) n++; kantenPunkte = Math.min(kantenPunkte, n); }
  for (let e = 1; e < g.nx; e++) { const kante = r.x0 + e * 256 * r.schritt; for (let t = r.z0 + .013; t < g.z1; t += .37) sprung = Math.max(sprung, Math.abs(g.hoehe(kante - 1e-6, t) - g.hoehe(kante, t)), Math.abs(g.hoehe(t, kante - 1e-6) - g.hoehe(t, kante))); }
  melde('kanten_dicht', sprung < 1e-3 && kantenPunkte === 257, `Sprung der Aufprallhöhe an Kachelkanten höchstens ${(sprung * 1000).toFixed(3)} mm (vorher bis 117 mm), mindestens ${kantenPunkte} von 257 Kantenpunkten je Kachel im Netz`);
  // Rutschen mit Bodenkontakt quer über jede Kachelkante (0,5 m/s, 360 Schritte je Sekunde), Physik wie w8.check: Höhe = Maximum über den Drohnenradius,
  // Hang über 30° oder Hub schneller als 7,2 m/s (Eindringen / Zeit seit der letzten Prüfung) ist Absturz „Hang“
  const R = .155, C2 = 1 / 360, HUB = 7.2, H = (x, z) => Math.max(g.hoehe(x, z), g.hoehe(x + R, z), g.hoehe(x - R, z), g.hoehe(x, z + R), g.hoehe(x, z - R));
  const rutschen = (x, z, vx, vz, schritte) => {
    let y = H(x, z) + R;
    for (let i = 0; i < schritte; i++) { x += vx * C2; z += vz * C2; const h = H(x, z); if (y < h + R) { if (g.neigung(x, z) > 30) return ['steil', g.neigung(x, z)]; if ((h + R - y) / C2 > HUB) return ['hub', g.neigung(x, z)]; } y = h + R; }
    return null;
  };
  let fahrten = 0, hubFlach = 0, hubAlle = 0, steil = 0; const beispiele = [];
  for (let e = 1; e < g.nx; e++) {
    const kante = r.x0 + e * 256 * r.schritt;
    for (let t = r.z0 + 4; t < g.z1 - 4; t += 8) for (const [x, z, vx, vz] of [[kante - .4, t, .5, 0], [kante + .4, t, -.5, 0], [t, kante - .4, 0, .5], [t, kante + .4, 0, -.5]]) {
      fahrten++; const a = rutschen(x, z, vx, vz, 576); if (!a) continue;
      if (a[0] === 'steil') steil++; else { hubAlle++; if (a[1] <= 10) { hubFlach++; if (beispiele.length < 5) beispiele.push([x, z, +a[1].toFixed(1)]); } }
    }
  }
  // Gegenprobe: ruhiges Aufsetzen auf einem Hang von 33–36° bleibt Absturz
  let hang = null; for (let x = -900; x < 900 && !hang; x += 3) for (let z = -900; z < 900 && !hang; z += 3) { const n = g.neigung(x, z); if (n > 33 && n < 36) hang = [x, z, +n.toFixed(1)]; }
  melde('rutschen_ueber_kanten', !hubAlle && hang && g.neigung(hang[0], hang[1]) > 30, `${fahrten} Fahrten mit 0,5 m/s über Kachelkanten: ${hubFlach} „Hang“ durch Hub auf flachem Boden (vorher bis 70 je Kante), ${hubAlle} durch Hub insgesamt, ${steil} an Hängen über 30°; Gegenprobe ${hang ? hang[2] + '° bei (' + hang[0] + ', ' + hang[1] + ') → Hang' : 'kein Hang gefunden'}`, beispiele.length ? beispiele : undefined);
  // Strahl von oben gegen das Netz der feinsten Stufe (das gezeichnet wird) und hoehe() (die der Aufprall nimmt)
  const netz = g.netzBauen(new THREE.MeshBasicMaterial()), strahl = new THREE.Raycaster(), unten = new THREE.Vector3(0, -1, 0), netze = {};
  let max = 0, n = 0, ohne = 0;
  for (let i = 0; i < 3000; i++) {
    const x = r.x0 + 1 + zufall() * (g.x1 - r.x0 - 2), z = r.z0 + 1 + zufall() * (g.z1 - r.z0 - 2), nr = Math.floor((z - r.z0) / 256) * g.nx + Math.floor((x - r.x0) / 256);
    const m = netze[nr] ??= new THREE.Mesh(g.kachelGeometrie(nr, 0)); strahl.set(new THREE.Vector3(x, 400, z), unten);
    const t = strahl.intersectObject(m)[0]; if (!t) { ohne++; continue; }
    max = Math.max(max, Math.abs(t.point.y - g.hoehe(x, z))); n++;
  }
  melde('bild_gleich_aufprall', max <= .01 && !ohne, `${n} Strahlen gegen das Netz der feinsten Stufe: höchstens ${(max * 100).toFixed(2)} cm Abstand zu hoehe()${ohne ? ', ' + ohne + ' ohne Treffer' : ''}`);
  netz.dispose(); for (const m of Object.values(netze)) m.geometry.dispose();
  // Speicher (Prüfung C6): nach dem Netzbau hält das Gelände keine Quellgeometrien mehr, nur die Hüllkästen
  melde('netz_ohne_kopien', !g.geometrien && g.boxen?.length === g.kacheln.length, `Quellgeometrien ${g.geometrien ? 'noch da' : 'freigegeben'}, ${g.boxen?.length} Hüllkästen; hoehe(NaN, 0) = ${g.hoehe(NaN, 0).toFixed(2)} (vorher Ausnahme)`);
  vorschauWieSpiel();
}

// src/vorschau.js gegen die Regeln aus w8.check: Hub als Geschwindigkeit über die Zeit seit der letzten Prüfung, Drohnenradius 0,155, landbare Fläche (welt.auf)
function vorschauWieSpiel() {
  const { Vorschau } = modul('src/vorschau.js'), DACH = 20;
  // Kleine Welt: ebenes Gelände auf 0, ein Flachdach 10 × 10 m auf 20 m (landbar „Gebäude“), daneben eine Wand bis 25 m
  const welt = { auf: '', hub: 7.2, neigung: () => 0, art: () => 0, hit: (x, y, z, r) => (Math.abs(x) < 5 + r && Math.abs(z) < 5 + r && y - r < DACH) || (x > 8 - r && x < 9 + r && y - r < 25) ? 'Gebäude' : '',
    height(x, z, y) { this.auf = ''; if (y >= DACH && Math.abs(x) < 5.155 && Math.abs(z) < 5.155) { this.auf = 'Gebäude'; return DACH; } return 0; } };
  const cfg = { power: 100, throttle: 'linear', wind: 0, center: 200, rate: 600, expo: .3, yaw: 200 }, modus = { speed: 0 };
  const lauf = (y, vy, vx = 0, x = 0, schritte = 120) => {
    const v = new Vorschau(), d = { p: { x, y, z: 0 }, v: { x: vx, y: vy, z: 0 }, q: { x: 0, y: 0, z: 0, w: 1 }, w: { x: 0, y: 0, z: 0 }, motors: [.54, .54, .54, .54], elapsed: 0, heading: 0, hold: null };
    v.beginnen(d, cfg, modus); for (let i = 1; i <= schritte; i++) { v.s.vy = vy; v.s.vx = vx; v.s.x += vx * .02; v.s.y += vy * .02; v.s.t += .02; if (i % 2 === 0) { const w = v.treffer(welt, .155); if (w) return w; } }
    return 'frei ' + v.s.y.toFixed(3);
  };
  const a = lauf(DACH + .6, -1.2), b = lauf(DACH + .6, -2.5), c = lauf(DACH - 3, 0, .8, 7.5), e = lauf(.6, -1.2, 0, 20);
  melde('vorschau_wie_spiel', /^frei 20\.155/.test(a) && b === 'Gebäude' && c === 'Gebäude' && /^frei 0\.155/.test(e), `Dach sanft (1,2 m/s) → ${a}, Dach hart (2,5 m/s) → ${b}, langsam gegen die Wand → ${c}, Gelände sanft → ${e}`);
}

async function mitBrowser() {
  const { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
  const s = await server(site), b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  try {
    const p = await (await b.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 })).newPage(), fehler = [];
    p.on('pageerror', e => fehler.push(e.message));
    await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=teufelsberg&test&fest`);
    await p.waitForFunction(() => window.checkFlight && checkFlight().grafik?.neu && window.karte?.id === 'teufelsberg', null, { timeout: 240000 });     // window.karte setzt erst checkFlight
    // bild_gleich_aufprall im Spiel: Kamera an drei Orten, je 1000 Punkte im Umkreis von 60 m, Strahl gegen das gezeichnete Geländenetz
    const r = await p.evaluate(async () => {
      const { Raycaster, Vector3, Mesh } = karte.werkzeug, g = karte.gelaende, w = karte.terrain, aus = [];
      // Die Kachel, wie sie gerade gezeichnet wird (aktive Stufe), als eigenes Netz: ein Strahl gegen die ganze BatchedMesh prüft alle Kacheln
      const netze = {}, gezeichnet = (x, zz) => { const i = Math.floor((x - g.x0) / 256 / g.schritt), j = Math.floor((zz - g.z0) / 256 / g.schritt), nr = j * g.nx + i; return netze[nr + '_' + g.wahl[nr]] ??= new Mesh(g.kachelGeometrie(nr, g.wahl[nr])); };
      let s = 7; const z = () => (s = (s * 16807) % 2147483647) / 2147483647;
      for (const [cx, cz, h] of [[-38.7, -170, 15], [300, 200, 8], [-470, 640, 5]]) {
        const y = w.height(cx, cz) + h; kameraTest([cx, y, cz], [cx + 40, y - 10, cz + 10], 66, .2);
        await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))));
        let max = 0, maxWelt = 0, ohne = 0, grob = 0; const strahl = new Raycaster();
        for (let i = 0; i < 1000; i++) {
          const a = z() * Math.PI * 2, d = Math.sqrt(z()) * 60, x = cx + Math.cos(a) * d, zz = cz + Math.sin(a) * d;
          if (w.art(x, zz)) continue;                                // Wasser: dort gilt der Spiegel
          strahl.set(new Vector3(x, 400, zz), new Vector3(0, -1, 0)); const t = strahl.intersectObject(gezeichnet(x, zz))[0];
          if (!t) { ohne++; continue; }
          max = Math.max(max, Math.abs(t.point.y - g.hoehe(x, zz))); maxWelt = Math.max(maxWelt, Math.abs(t.point.y - w.height(x, zz)));
          if (g.sichtbareHoehe(x, zz).stufe) grob++;
        }
        aus.push({ ort: [cx, cz], max: +max.toFixed(3), maxWelt: +maxWelt.toFixed(3), ohne, grob });
      }
      return aus;
    });
    melde('bild_gleich_aufprall', r.every(e => e.max <= .05 && !e.ohne && !e.grob), r.map(e => `(${e.ort}) ${(e.max * 100).toFixed(1)} cm, mit Drohnenradius ${(e.maxWelt * 100).toFixed(1)} cm${e.grob ? ', ' + e.grob + ' Punkte in gröberer Stufe' : ''}`).join(' · '));
    const q = await p.evaluate(() => {
      const w = karte.terrain, V = karte.werkzeug.Vector3, aus = {};
      const probe = (x, z, vy = -.3, sink = .001) => w.check({ p: new V(x, w.height(x, z) + .155 - sink, z), v: new V(0, vy, 0), speed: Math.abs(vy), normal: new V(0, 1, 0) });
      const suche = (von, bis, pruef) => { for (let x = -900; x < 900; x += 4) for (let z = -900; z < 900; z += 4) { const n = w.neigung(x, z); if (n >= von && n <= bis && !w.art(x, z) && !w.hit(x, w.height(x, z) + 1, z, .6) && pruef(x, z)) return [x, z, +n.toFixed(1)]; } return null; };
      const hang = suche(34, 36, () => true), flach = suche(0, 10, (x, z) => Math.hypot(x + 30, z + 150) < 60) ?? suche(0, 10, () => true);
      aus.hang = hang && [...hang, probe(hang[0], hang[1])];
      aus.flach = flach && [...flach, probe(flach[0], flach[1]) || 'Landung', probe(flach[0], flach[1], -1.2) || 'Landung', probe(flach[0], flach[1], 0, .06)];
      aus.see = [w.art(-528, 610), +w.height(-528, 610).toFixed(2), probe(-528, 610), w.art(-463.5, 667.5), probe(-463.5, 667.5) || 'Landung'];
      return aus;
    });
    melde('hang_absturz', q.hang?.[3] === 'Hang', q.hang ? `ruhiges Aufsetzen bei ${q.hang[2]}° (${q.hang[0]}, ${q.hang[1]}) → ${q.hang[3] || 'Landung'}` : 'kein Hang mit 35° gefunden');
    melde('plateau_landung', q.flach?.[3] === 'Landung' && q.flach[4] === 'Landung' && q.flach[5] === 'Hang', q.flach ? `${q.flach[2]}° (${q.flach[0]}, ${q.flach[1]}): sanft → ${q.flach[3]}, 1,2 m/s → ${q.flach[4]}, 6 cm Hub in einem Schritt → ${q.flach[5] || 'Landung'}` : 'keine flache Stelle');
    melde('wasser_ueber_art', q.see[0] === 1 && q.see[2] === 'Wasser' && q.see[3] === 0 && q.see[4] === 'Landung', `See: art ${q.see[0]}, Spiegel ${q.see[1]} m, Aufsetzen → ${q.see[2]}; Ufer: art ${q.see[3]}, Aufsetzen → ${q.see[4]}`);
    if (fehler.length) melde('keine_fehler', false, fehler.join(' | '));
  } finally { await b.close(); s.close(); }
}

(async () => {
  ohneBrowser();
  if (!process.argv.includes('--ohne-browser')) await mitBrowser();
  process.exit(ergebnis.every(Boolean) ? 0 : 1);
})().catch(e => { console.error(e); process.exit(1); });
