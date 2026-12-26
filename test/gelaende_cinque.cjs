// Gelände Cinque Torri (assets/cinque/boden/hoehe.bin, docs/VERTRAG-cinque.md) ohne Browser: Aufbau der zwei Blöcke, Gipfel- und Passhöhen am Raster
// und an der gezeichneten Fläche (feinste Stufe = Aufprall), Naht zwischen feinem und grobem Block (stetig, Rutschen ohne Fehlalarm), Seen, Netzgrößen.
// node test/gelaende_cinque.cjs [--hoehe=<hoehe.bin>]
const fs = require('fs'), path = require('path');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), datei = path.resolve(arg('hoehe') ?? path.join(wurzel, 'assets/cinque/boden/hoehe.bin'));
const ergebnis = [], melde = (fall, ok, text, daten) => { ergebnis.push(ok); console.log(`${ok ? 'OK    ' : 'FEHLER'} ${fall.padEnd(24)} ${text}`); if (daten !== undefined) console.log('       ' + JSON.stringify(daten).slice(0, 900)); };
function modul(datei) {
  const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const zufall = (s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296)(20261224);

const { rasterLesenAlle, Gelaende } = modul('src/gelaende.js'), karte = modul('src/karten/cinque.js').default;
const roh = fs.readFileSync(datei), puffer = roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length);
const bloecke = rasterLesenAlle(puffer), [grob, fein] = bloecke;

// Aufbau laut Vertrag
const soll = [{ b: 2561, h: 2561, x0: -2560, z0: -2560, schritt: 2 }, { b: 2561, h: 2049, x0: 0, z0: -1024, schritt: 1 }];
const aufbau = bloecke.map(r => ({ b: r.b, h: r.h, x0: r.x0, z0: r.z0, schritt: r.schritt }));
melde('aufbau', bloecke.length === 2 && soll.every((s, i) => Object.entries(s).every(([k, v]) => aufbau[i]?.[k] === v)) && roh.length === bloecke[1].ende,
  `${bloecke.length} Blöcke: ${aufbau.map(a => `${a.b} × ${a.h} ab (${a.x0}, ${a.z0}) je ${a.schritt} m`).join(' und ')}, ${(roh.length / 1048576).toFixed(1)} MB`);
const nan = bloecke.reduce((s, r) => s + r.y.reduce((n, v) => n + (Number.isFinite(v) ? 0 : 1), 0), 0);
melde('werte_endlich', nan === 0, `${nan} nicht endliche Werte`);

// Rasterwert (Block, der dort gilt) und höchster Punkt im Umkreis
const blockAn = (x, z) => fein && x >= fein.x0 && x <= fein.x0 + (fein.b - 1) * fein.schritt && z >= fein.z0 && z <= fein.z0 + (fein.h - 1) * fein.schritt ? fein : grob;
const rasterWert = (x, z) => { const r = blockAn(x, z), c = Math.round((x - r.x0) / r.schritt), w = Math.round((z - r.z0) / r.schritt); return r.y[w * r.b + c]; };
const hoechster = (x, z, rad) => { let m = -Infinity, wo = null; for (let dz = -rad; dz <= rad; dz++) for (let dx = -rad; dx <= rad; dx++) { const v = rasterWert(x + dx, z + dz); if (v > m) { m = v; wo = [x + dx, z + dz]; } } return [m, wo]; };
const g = new Gelaende(grob, { ...karte.gelaende, fein });
const BEZUG = 2100;
// [Name, x, z (OSM bzw. Spitze aus RAHMEN.json), Soll H, Suchradius m]; Gipfel = höchster Punkt im Umkreis, Pass = Wert am Punkt.
// Die Torre Grande steht nicht mehr im Raster (Türme aus dem Scan, Gelände darunter abgesenkt): Sie prüft unten torre_grande_im_scan
const punkte = [['Nuvolau', 1107.1, 1314.3, 2575, 25], ['Averau', 457.5, 752.6, 2648, 25], ['Passo Falzarego', -1842.2, -1184.7, 2105, 0]];
const hoehen = punkte.map(([n, x, z, h, rad]) => {
  const [m, wo] = rad ? hoechster(x, z, rad) : [rasterWert(x, z), [x, z]], flaeche = g.hoehe(wo[0], wo[1]);
  return { n, soll: h, raster: +(m + BEZUG).toFixed(2), flaeche: +(flaeche + BEZUG).toFixed(2), wo, ok: Math.abs(m + BEZUG - h) <= 3 && Math.abs(flaeche + BEZUG - h) <= 3 };
});
// Fläche = gezeichnete feinste Stufe (Nennfehler der Karte, martini weicht an Spitzen auch weiter ab), sie ist zugleich der Aufprall
melde('gipfel_und_pass', hoehen.every(h => h.ok), hoehen.map(h => `${h.n} ${h.raster.toFixed(1)} (Soll ${h.soll}, Fläche ${h.flaeche.toFixed(1)})`).join(', ') + '; Grenze ±3 m für Raster und Fläche');
// Torre Grande: Spitze im Scan (felsen/felsen.json) auf ±3 m beim Gipfel des DGM (2361,7 m), im Raster nur der Boden darunter (sonst stünde ein Höhenfeld-Turm im Scan)
{
  const fj = path.join(path.dirname(datei), '../felsen/felsen.json'), tg = fs.existsSync(fj) ? JSON.parse(fs.readFileSync(fj, 'utf8')).tuerme?.find(t => t.schluessel === 'grande') : null;
  const [boden] = hoechster(1530.9, -237.6, 30), scan = tg?.hoehe_m_ue_meer ?? NaN, soll = 2361.7;
  melde('torre_grande_im_scan', Math.abs(scan - soll) <= 3 && boden + BEZUG < soll - 50, `Spitze im Scan ${scan} m (Soll ${soll}), höchster Rasterpunkt im Umkreis 30 m ${(boden + BEZUG).toFixed(1)} m (Turm herausgeschnitten, Grenze Soll − 50 m)`);
}

// Punkte knapp außerhalb des feinen Blocks (x knapp unter 0, z knapp unter −1024): Dort rundet die Rasterspalte auf die erste gedeckte Kachel.
// Solche Werte entstehen beim Abtasten in Schritten (−100 + n × 0,1 trifft 0 nicht genau). Höhe muss endlich sein und zur Naht passen
const knapp = [];
for (let k = 1; k <= 400; k++) { const e = k * 7e-16; knapp.push([-e, -1000 + k * 5], [k * 6.3, -1024 - e * 16], [-e, -1024 - e * 16], [2560 - k * 6.3, 1024 + e * 16]); }
const ausnahmen = []; let knappMax = 0;
for (const [x, z] of knapp) {
  try { const h = g.hoehe(x, z), n = g.neigung(x, z), d = Math.abs(h - g.hoehe(Math.max(0, x), Math.max(-1024, Math.min(1024, z)))); if (!Number.isFinite(h) || !Number.isFinite(n)) throw Error('nicht endlich'); knappMax = Math.max(knappMax, d); }
  catch (e) { ausnahmen.push([x, z, e.message.slice(0, 60)]); }
}
melde('kante_knapp_aussen', !ausnahmen.length && knappMax < .01, `${knapp.length} Punkte knapp außerhalb der Naht: ${ausnahmen.length} Abbrüche, Höhe höchstens ${(knappMax * 1000).toFixed(2)} mm neben der Naht`, ausnahmen.length ? ausnahmen.slice(0, 4) : undefined);

// Naht: an den Linien x = 0 und z = ±1024 liegen grobes und feines Netz auf demselben Streckenzug. Höhe knapp innen und knapp außen
let sprung = 0, wo = null;
const naht = [];
for (let t = 0.013; t < 2560; t += .29) naht.push([t, -1024, 0, 1], [t, 1024, 0, -1]);
for (let t = -1024 + .017; t < 1024; t += .29) naht.push([0, t, 1, 0]);
for (const [x, z, nx, nz] of naht) { const d = Math.abs(g.hoehe(x + nx * 1e-4, z + nz * 1e-4) - g.hoehe(x - nx * 1e-4, z - nz * 1e-4)); if (d > sprung) { sprung = d; wo = [x, z]; } }
melde('naht_stetig', sprung < .01, `${naht.length} Punkte auf der Naht, Sprung der Aufprallhöhe höchstens ${(sprung * 1000).toFixed(2)} mm bei ${JSON.stringify(wo)} (Grenze 10 mm)`);

// Rutschen quer über die Naht (0,5 m/s, 360 Schritte je Sekunde) wie w8.check: Hub schneller als 7,2 m/s auf flachem Boden wäre ein Fehlalarm „Hang“
const R = .155, C2 = 1 / 360, HUB = 7.2, H = (x, z) => Math.max(g.hoehe(x, z), g.hoehe(x + R, z), g.hoehe(x - R, z), g.hoehe(x, z + R), g.hoehe(x, z - R));
const rutschen = (x, z, vx, vz, n) => {
  try { let y = H(x, z) + R; for (let i = 0; i < n; i++) { x += vx * C2; z += vz * C2; const h = H(x, z); if (y < h + R) { const s = g.neigung(x, z); if (s > 30) return ['steil', s]; if ((h + R - y) / C2 > HUB) return ['hub', s]; } y = h + R; } return null; }
  catch (e) { abbrueche.push([x, z, e.message.slice(0, 60)]); return null; }
};
let fahrten = 0, hubFlach = 0, steil = 0; const beispiele = [], abbrueche = [];
for (let t = 4; t < 2556; t += 8) for (const [x, z, vx, vz] of [[t, -1024.4, 0, .5], [t, -1023.6, 0, -.5], [t, 1023.6, 0, .5], [t, 1024.4, 0, -.5]]) {
  fahrten++; const a = rutschen(x, z, vx, vz, 576); if (!a) continue; if (a[0] === 'steil') steil++; else if (a[1] <= 10) { hubFlach++; if (beispiele.length < 5) beispiele.push([x, z]); }
}
for (let t = -1020; t < 1020; t += 8) for (const [x, z, vx, vz] of [[-.4, t, .5, 0], [.4, t, -.5, 0]]) {
  fahrten++; const a = rutschen(x, z, vx, vz, 576); if (!a) continue; if (a[0] === 'steil') steil++; else if (a[1] <= 10) { hubFlach++; if (beispiele.length < 5) beispiele.push([x, z]); }
}
melde('rutschen_ueber_naht', hubFlach === 0 && !abbrueche.length, `${fahrten} Fahrten über die Naht: ${hubFlach} Fehlalarme „Hang“ auf flachem Boden (≤ 10°), ${steil} echte Hänge über 30°, ${abbrueche.length} Abbrüche`, beispiele.length || abbrueche.length ? { beispiele, abbrueche: abbrueche.slice(0, 4) } : undefined);

// Ecken der feinsten Stufe = Rasterwerte (Bild und Aufprall auf denselben Punkten), Stichprobe in beiden Blöcken
let maxEcke = 0, ecken = 0;
for (const blk of [g, g.fein]) for (const k of blk.kacheln) {
  if (!k) continue; if (zufall() > .15) continue;
  const { vertices } = k.netz(blk.stufen[0]);
  for (let v = 0; v < vertices.length / 2; v += 11) {
    const c = k.c0 + vertices[2 * v], w = k.r0 + vertices[2 * v + 1], x = blk.x0 + c * blk.schritt, z = blk.z0 + w * blk.schritt;
    if (blk === g && g.imFeinen(x, z)) continue;
    maxEcke = Math.max(maxEcke, Math.abs(g.hoehe(x, z) - blk.y[w * blk.b + c])); ecken++;
  }
}
melde('ecken_gleich_raster', maxEcke < 1e-3, `${ecken} Netzecken der feinsten Stufe, Abweichung höchstens ${(maxEcke * 1000).toFixed(3)} mm`);

// Seen: Raster im Umriss auf dem Spiegel (das Spiel tieft es beim Laden 1,2 m ein)
const plan = JSON.parse(fs.readFileSync(path.join(path.dirname(datei), 'gelaende.json'), 'utf8'));
const imUmriss = (x, z, u) => { let innen = false; for (let i = 0, j = u.length - 1; i < u.length; j = i++) { const [xi, zi] = u[i], [xj, zj] = u[j]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) innen = !innen; } return innen; };
const seen = plan.wasser.map(w => {
  const xs = w.umriss.map(p => p[0]), zs = w.umriss.map(p => p[1]); let n = 0, abw = 0;
  for (let z = Math.ceil(Math.min(...zs)); z <= Math.max(...zs); z += 2) for (let x = Math.ceil(Math.min(...xs)); x <= Math.max(...xs); x += 2) if (imUmriss(x, z, w.umriss) && imUmriss(x + 2, z, w.umriss) && imUmriss(x - 2, z, w.umriss) && imUmriss(x, z + 2, w.umriss) && imUmriss(x, z - 2, w.umriss)) { n++; abw = Math.max(abw, Math.abs(rasterWert(x, z) - w.hoehe)); }
  return { name: w.name, hoehe: w.hoehe, punkte: n, abw: +abw.toFixed(3) };
});
melde('seen_auf_spiegel', seen.length > 0 && seen.every(s => s.punkte > 10 && s.abw < .05), seen.map(s => `${s.name} y ${s.hoehe}: ${s.punkte} Punkte, Abweichung ${s.abw} m`).join('; '));

// Netzgrößen je Stufe (zur Information, gezeichnet wird je Kachel nur eine Stufe)
const je = g.stufen.map(f => { let n = 0; for (const blk of [g, g.fein]) for (const k of blk.kacheln) if (k) n += k.netz(f).triangles.length / 3; return n; });
console.log('INFO   netze                   Dreiecke aller Kacheln je Stufe (Nennfehler ' + g.stufen.join(' / ') + ' m): ' + je.map(n => (n / 1e6).toFixed(2) + ' Mio.').join(' / '));
console.log(ergebnis.every(Boolean) ? 'ALLES OK' : 'FEHLER');
process.exit(ergebnis.every(Boolean) ? 0 : 1);
