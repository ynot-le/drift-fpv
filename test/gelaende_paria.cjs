// Gelände Paria Canyon (assets/paria/boden/hoehe.bin, docs/VERTRAG-paria.md) ohne Browser: Aufbau der zwei Blöcke, Wertebereich, Kontrollpunkte, Naht zwischen feinem
// und grobem Block an allen vier Kanten (stetig, Rutschen ohne Fehlalarm), Ecken der feinsten Stufe = Raster, Kacheln, Breite, Ausgang und Durchgang des verbreiterten Buckskin-Slots
// (s −2000 bis zur Mündung s 0),
// Netzgrößen je Stufe. Muster: test/gelaende_cinque.cjs.
// node test/gelaende_paria.cjs [--hoehe=<hoehe.bin>] [--slot=<slot.json>] [--rahmen=<RAHMEN.json>]
// Achse des Slots aus slot.json des Bausteins Gelände (daten/paria/gelaende_slot.py; gesucht in daten/paria/, dann ~/drift/roh/paria/gelaende/): je 2 m
// [x, z, s, Zielsohle y, Sohle vorher y, Sohle nachher y, k, b5 vorher, b5 nachher, b20 vorher, b20 nachher, Brücke, angenommene echte Breite, Zielbreite], in den Brücken des Höhenmodells geglättet (dort liegt
// der ausgeräumte Grund bis 3,6 m neben der Mittellinie). Ohne slot.json die Mittellinie aus daten/paria/RAHMEN.json (alle 2 m, auf die Sohle gelegt). Kontrollpunkte aus RAHMEN.json
const fs = require('fs'), path = require('path');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '..'), datei = path.resolve(arg('hoehe') ?? path.join(wurzel, 'assets/paria/boden/hoehe.bin'));
const slotDatei = arg('slot') ? path.resolve(arg('slot')) : [path.join(wurzel, 'daten/paria/slot.json'), path.join(require('os').homedir(), 'drift/roh/paria/gelaende/slot.json')].find(f => fs.existsSync(f)), rahmenDatei = path.resolve(arg('rahmen') ?? path.join(wurzel, 'daten/paria/RAHMEN.json'));
const ergebnis = [], melde = (fall, ok, text, daten) => { ergebnis.push(ok); console.log(`${ok ? 'OK    ' : 'FEHLER'} ${fall.padEnd(24)} ${text}`); if (daten !== undefined) console.log('       ' + JSON.stringify(daten).slice(0, 900)); };
function modul(datei) {
  const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const zufall = (s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296)(20261226);
const lies = f => fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null;
const median = a => { const s = [...a].sort((p, q) => p - q); return s.length ? s[s.length >> 1] : NaN; }, anteil = (a, q) => { const s = [...a].sort((p, r) => p - r); return s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))] : NaN; };

const { rasterLesenAlle, Gelaende } = modul('src/gelaende.js'), karte = modul('src/karten/paria.js').default;
if (!fs.existsSync(datei)) { melde('aufbau', false, datei + ' fehlt (Baustein Gelände noch nicht geliefert)'); console.log('FEHLER'); process.exit(1); }
const roh = fs.readFileSync(datei), puffer = roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length);
const bloecke = rasterLesenAlle(puffer), [grob, fein] = bloecke, rahmen = lies(rahmenDatei), slot = slotDatei ? lies(slotDatei) : null;

// Aufbau laut Vertrag (aus der Beschreibung: grober Block über raster in 2 m, feiner über fein in 1 m): 3073 × 3073 ab (−3072, −3072) und 2049 × 4097 ab (−1024, −2048)
const R = karte.raster, Fb = karte.fein;
const soll = [{ b: (R.x1 - R.x0) / 2 + 1, h: (R.z1 - R.z0) / 2 + 1, x0: R.x0, z0: R.z0, schritt: 2 }, { b: Fb.x1 - Fb.x0 + 1, h: Fb.z1 - Fb.z0 + 1, x0: Fb.x0, z0: Fb.z0, schritt: 1 }];
const aufbau = bloecke.map(r => ({ b: r.b, h: r.h, x0: r.x0, z0: r.z0, schritt: r.schritt })), laenge = soll.reduce((s, r) => s + 32 + r.b * r.h * 2, 0);
melde('aufbau', bloecke.length === 2 && soll.every((s, i) => Object.entries(s).every(([k, v]) => aufbau[i]?.[k] === v)) && roh.length === bloecke[1].ende && roh.length === laenge,
  `${bloecke.length} Blöcke: ${aufbau.map(a => `${a.b} × ${a.h} ab (${a.x0}, ${a.z0}) je ${a.schritt} m`).join(' und ')}, ${roh.length} B (Soll ${laenge} B)`);
if (bloecke.length !== 2) { console.log('FEHLER'); process.exit(1); }
const nan = bloecke.reduce((s, r) => s + r.y.reduce((n, v) => n + (Number.isFinite(v) ? 0 : 1), 0), 0);
melde('werte_endlich', nan === 0, `${nan} nicht endliche Werte`);
// Wertebereich: Gelände im Raster liegt H 1215–1765 m (y −33 … 517, RAHMEN.json); Verbreitern senkt nur ab. Grenzen mit Spielraum
const spanne = r => { let lo = Infinity, hi = -Infinity; for (const v of r.y) { if (v < lo) lo = v; if (v > hi) hi = v; } return [lo, hi]; }, [gl, gh] = spanne(grob), [fl, fh] = spanne(fein);
melde('wertebereich', gl > -60 && gh < 600 && fl > -60 && fh < 600, `grob y ${gl.toFixed(2)} … ${gh.toFixed(2)}, fein y ${fl.toFixed(2)} … ${fh.toFixed(2)} (Grenzen −60 … 600; H = y + ${karte.bezugNhn})`);

// Rasterwert bilinear im Block, der dort gilt
const F = { x0: fein.x0, x1: fein.x0 + (fein.b - 1) * fein.schritt, z0: fein.z0, z1: fein.z0 + (fein.h - 1) * fein.schritt };
const imF = (x, z) => x >= F.x0 && x <= F.x1 && z >= F.z0 && z <= F.z1;
const rasterWert = (x, z) => {
  const r = imF(x, z) ? fein : grob, u = Math.min(r.b - 1.000001, Math.max(0, (x - r.x0) / r.schritt)), v = Math.min(r.h - 1.000001, Math.max(0, (z - r.z0) / r.schritt)), c = Math.floor(u), w = Math.floor(v), a = u - c, d = v - w;
  const y = (i, j) => r.y[j * r.b + i]; return (y(c, w) * (1 - a) + y(c + 1, w) * a) * (1 - d) + (y(c, w + 1) * (1 - a) + y(c + 1, w + 1) * a) * d;
};
const g = new Gelaende(grob, { ...karte.gelaende, fein });

// Kontrollpunkte aus RAHMEN.json (gemessen vor dem Ausräumen und Verbreitern: ±1 m, im Slot ±2 m; Mündung, Kessel und Rand ändert der Slot nicht).
// Fläche = gezeichnete feinste Stufe (Aufprall), darf zusätzlich um 0,6 m abweichen (Nennfehler 0,3 m, martini weicht etwa doppelt so weit ab)
const kontrolle = rahmen ? [{ name: 'Mündung, Sohle', x: rahmen.muendung.x, z: rahmen.muendung.z, y: rahmen.muendung.y_sohle, tol: 1, quelle: 'RAHMEN.json' },
    ...rahmen.starts.map(s => ({ name: 'Start ' + s.label, x: s.x, z: s.z, y: s.gelaende_y, tol: /Slot/.test(s.label) ? 2 : 1, quelle: 'RAHMEN.json' }))] : [];
const kp = kontrolle.map(k => { const r = rasterWert(k.x, k.z), f = g.hoehe(k.x, k.z); return { ...k, raster: +r.toFixed(2), flaeche: +f.toFixed(2), ok: Math.abs(r - k.y) <= k.tol && Math.abs(f - k.y) <= k.tol + .6 }; });
melde('kontrollpunkte', kp.length > 0 && kp.every(k => k.ok), kp.length ? kp.map(k => `${k.name} y ${k.raster} (Soll ${k.y} ± ${k.tol}, Fläche ${k.flaeche})`).join(', ') + ` · Quelle ${kp[0].quelle}` : 'keine Kontrollpunkte (achsen.json und RAHMEN.json fehlen)');

// Punkte knapp außerhalb des feinen Blocks (wenige Rundungsschritte jenseits jeder Kante und an den Ecken): Höhe endlich und gleich der Höhe an der Kante
const knapp = [], ulpX = 2 ** -42, ulpZ = 2 ** -41;
for (let k = 1; k <= 400; k++) {
  const ex = k * ulpX * (1 + k % 3), ez = k * ulpZ * (1 + k % 3);
  knapp.push([F.x0 - ex, F.z0 + k * 10.1], [F.x1 + ex, F.z1 - k * 10.1], [F.x0 + k * 5.03, F.z0 - ez], [F.x1 - k * 5.03, F.z1 + ez], [F.x0 - ex, F.z0 - ez], [F.x1 + ex, F.z1 + ez], [F.x1 + ex, F.z0 - ez], [F.x0 - ex, F.z1 + ez]);
}
const ausnahmen = []; let knappMax = 0;
for (const [x, z] of knapp) {
  try { const h = g.hoehe(x, z), n = g.neigung(x, z), d = Math.abs(h - g.hoehe(Math.max(F.x0, Math.min(F.x1, x)), Math.max(F.z0, Math.min(F.z1, z)))); if (!Number.isFinite(h) || !Number.isFinite(n)) throw Error('nicht endlich'); knappMax = Math.max(knappMax, d); }
  catch (e) { ausnahmen.push([x, z, e.message.slice(0, 60)]); }
}
melde('kante_knapp_aussen', !ausnahmen.length && knappMax < .01, `${knapp.length} Punkte knapp außerhalb der Naht: ${ausnahmen.length} Abbrüche, Höhe höchstens ${(knappMax * 1000).toFixed(2)} mm neben der Kante`, ausnahmen.length ? ausnahmen.slice(0, 4) : undefined);

// Naht: Alle vier Kanten des feinen Blocks liegen innen im groben Raster. Höhe knapp innen (fein) und knapp außen (grob) an derselben Stelle
let sprung = 0, wo = null; const naht = [];
for (let t = F.x0 + .013; t < F.x1; t += .29) naht.push([t, F.z0, 0, 1], [t, F.z1, 0, -1]);
for (let t = F.z0 + .017; t < F.z1; t += .29) naht.push([F.x0, t, 1, 0], [F.x1, t, -1, 0]);
for (const [x, z, nx, nz] of naht) { const d = Math.abs(g.hoehe(x + nx * 1e-4, z + nz * 1e-4) - g.hoehe(x - nx * 1e-4, z - nz * 1e-4)); if (d > sprung) { sprung = d; wo = [+x.toFixed(2), +z.toFixed(2)]; } }
melde('naht_stetig', sprung < .01, `${naht.length} Punkte auf der Naht, Sprung der Aufprallhöhe höchstens ${(sprung * 1000).toFixed(2)} mm bei ${JSON.stringify(wo)} (Grenze 10 mm)`);

// Rutschen quer über die Naht (0,5 m/s, 360 Schritte je Sekunde) wie w8.check: Hub schneller als 7,2 m/s auf flachem Boden wäre ein Fehlalarm „Hang“
const RD = .155, C2 = 1 / 360, HUB = 7.2, HH = (x, z) => Math.max(g.hoehe(x, z), g.hoehe(x + RD, z), g.hoehe(x - RD, z), g.hoehe(x, z + RD), g.hoehe(x, z - RD));
const abbrueche = [], rutschen = (x, z, vx, vz, n) => {
  try { let y = HH(x, z) + RD; for (let i = 0; i < n; i++) { x += vx * C2; z += vz * C2; const h = HH(x, z); if (y < h + RD) { const s = g.neigung(x, z); if (s > 30) return ['steil', s]; if ((h + RD - y) / C2 > HUB) return ['hub', s]; } y = h + RD; } return null; }
  catch (e) { abbrueche.push([x, z, e.message.slice(0, 60)]); return null; }
};
let fahrten = 0, hubFlach = 0, steil = 0; const beispiele = [];
const fahrt = (x, z, vx, vz) => { fahrten++; const a = rutschen(x, z, vx, vz, 576); if (!a) return; if (a[0] === 'steil') steil++; else if (a[1] <= 10) { hubFlach++; if (beispiele.length < 5) beispiele.push([x, z]); } };
for (let t = F.x0 + 4; t < F.x1 - 3; t += 8) for (const [x, z, vx, vz] of [[t, F.z0 - .4, 0, .5], [t, F.z0 + .4, 0, -.5], [t, F.z1 - .4, 0, .5], [t, F.z1 + .4, 0, -.5]]) fahrt(x, z, vx, vz);
for (let t = F.z0 + 4; t < F.z1 - 3; t += 8) for (const [x, z, vx, vz] of [[F.x0 - .4, t, .5, 0], [F.x0 + .4, t, -.5, 0], [F.x1 - .4, t, .5, 0], [F.x1 + .4, t, -.5, 0]]) fahrt(x, z, vx, vz);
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

// Kacheln: der feine Block deckt 4 × 8 Kacheln des groben Rasters (12 × 12), dort hat der grobe keine eigenen. Soll 112 grobe und 128 feine
const nGrob = g.kacheln.filter(Boolean).length, nFein = g.fein?.kacheln.filter(Boolean).length ?? 0;
const sollGrob = ((grob.b - 1) / 256) * ((grob.h - 1) / 256) - ((F.x1 - F.x0) / 512) * ((F.z1 - F.z0) / 512), sollFein = ((fein.b - 1) / 256) * ((fein.h - 1) / 256);
melde('kacheln', nGrob === sollGrob && nFein === sollFein, `${nGrob} grobe (Soll ${sollGrob}) und ${nFein} feine Kacheln (Soll ${sollFein})`);

// ---------------------------------------------------------------- Buckskin-Slot (Station s: 0 = Mündung, flussauf negativ). Abschnitt der Probe s −2000 … 0
// Achse alle 2 m aus slot.json, sonst die Mittellinie aus RAHMEN.json; Querrichtung aus den Nachbarpunkten ±4 m. Sohle je Station: tiefster Punkt der Fläche quer ±4 m um die Linie
const linie = name => { const m = rahmen?.mittellinien?.[name], i = rahmen?.mittellinien_info; if (!m || !i) return null; return m.map(([x, z], k) => [x, z, i.station0_m[name] + i.schritt_m * k]); };
const buck = slot?.achse?.length ? slot.achse.map(a => [a[0], a[1], a[2]]) : linie('buckskin'), achseVon = slot?.achse?.length ? 'slot.json' : 'RAHMEN.json';
const quer = (L, k) => { const a = L[Math.max(0, k - 2)], b = L[Math.min(L.length - 1, k + 2)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [-(b[1] - a[1]) / l, (b[0] - a[0]) / l]; };
const sohleBei = (x, z, [nx, nz], w = 4) => { let best = [Infinity, x, z]; for (let t = -w; t <= w; t += .25) { const px = x + nx * t, pz = z + nz * t, h = g.hoehe(px, pz); if (h < best[0]) best = [h, px, pz]; } return best; };
// Breite bei Sohle + d: vom tiefsten Punkt quer nach beiden Seiten, bis die Fläche Sohle + d erreicht (höchstens 60 m je Seite)
const breite = (h, x, z, [nx, nz], d) => { let s = 0; for (const sg of [1, -1]) { let t = 0; while (t < 60 && g.hoehe(x + sg * nx * t, z + sg * nz * t) < h + d) t += .25; s += t; } return s; };
if (!buck) melde('slot_breite', false, 'Achse des Buckskin fehlt (slot.json und RAHMEN.json)');
else {
  // Ausräumen eingesetzt: Fläche auf der Achse gleich „Sohle nachher“ aus slot.json (ohne aenderung_slot.tif lägen dort die Brücken, bis 53 m höher)
  if (slot?.achse?.length) {
    const d = slot.achse.filter(a => a[2] >= -2000 && a[2] <= 0 && Number.isFinite(a[5])).map(a => [a[2], rasterWert(a[0], a[1]) - a[5]]), ab = d.map(e => Math.abs(e[1])), weit = d.filter(e => Math.abs(e[1]) > .5);
    melde('slot_eingesetzt', d.length > 900 && anteil(ab, .95) <= .5, `${d.length} Achspunkte s −2000 … 0: Raster gegen „Sohle nachher“ (slot.json) im Median ${median(ab).toFixed(2)} m, p95 ${anteil(ab, .95).toFixed(2)} m, `
      + `höchstens ${Math.max(...ab).toFixed(2)} m; ${weit.length} Punkte über 0,5 m`, weit.length ? weit.slice(0, 12).map(([s, v]) => [s, +v.toFixed(2)]) : undefined);
  }
  // Breite auf Sohle + 5 m alle 10 m auf s −2000 … 0, bis zur Mündung (Nachbesserung 26.12.: vorher endete der Abschnitt bei s −60, die engste Stelle am Ausgang
  // s −33 … −18 fiel nicht auf). Vor dem Ausräumen Median 5,8 m, p5 2,2 m laut slot.json; b5 vorher aus slot.json, falls da
  const vorher = new Map((slot?.achse ?? []).map(e => [Math.round(e[2]), e[7]])), w5 = [], w20 = [], eng = [], faktor = [];
  buck.forEach((p, k) => {
    if (p[2] < -2000 || p[2] > 0 || k % 5) return;                     // jeder fünfte Punkt (10 m); die Achse in slot.json hat ungerade Stationen
    const n = quer(buck, k), [h, x, z] = sohleBei(p[0], p[1], n), b5 = breite(h, x, z, n, 5); w5.push(b5); w20.push(breite(h, x, z, n, 20));
    if (b5 < 5) eng.push([p[2], +b5.toFixed(2), +x.toFixed(1), +z.toFixed(1)]);
    const v = vorher.get(Math.round(p[2])); if (v > 0) faktor.push(b5 / v);
  });
  // Ziel ≥ 5 m, keine Stelle unter 5 m (slot.json nach der Nachbesserung: kleinste 6,5 m bei s −1472, p5 8,5 m); bis 2 % der Querschnitte unter 7 m
  const unter7 = w5.filter(v => v < 7).length;
  melde('slot_breite', w5.length > 190 && !eng.length && unter7 <= w5.length * .02, `${w5.length} Querschnitte s −2000 … 0 (Achse aus ${achseVon}): Breite auf Sohle + 5 m kleinste ${Math.min(...w5).toFixed(1)} m, p10 ${anteil(w5, .1).toFixed(1)}, Median ${median(w5).toFixed(1)} m `
    + `(Ziel ≥ 5 m, ${eng.length} darunter; ${unter7} unter 7 m, erlaubt ${Math.floor(w5.length * .02)}), auf + 20 m Median ${median(w20).toFixed(1)} m${faktor.length ? `, Median ${median(faktor).toFixed(2)} × vorher (slot.json: k bis 2,5, höchstens 20 m breit)` : ''}`, eng.length ? eng.slice(0, 12) : undefined);

  // Ausgang zur Paria (s −60 … 0, alle 2 m): Breite auf Sohle + 1 m und + 4 m. Vor der Nachbesserung die engste Stelle der Strecke (s −33 … −18 auf + 4 m 4,7–5,2 m,
  // auf + 1 m 2,4–3,4 m); Ziel ≥ 7 m auf + 4 m und ≥ 6 m auf + 1 m
  const ausgang = [];
  buck.forEach((p, k) => { if (p[2] < -60 || p[2] > 0) return; const n = quer(buck, k), [h, x, z] = sohleBei(p[0], p[1], n); ausgang.push([p[2], +breite(h, x, z, n, 1).toFixed(2), +breite(h, x, z, n, 4).toFixed(2)]); });
  const a1 = Math.min(...ausgang.map(e => e[1])), a4 = Math.min(...ausgang.map(e => e[2])), engA = ausgang.filter(e => e[1] < 6 || e[2] < 7);
  melde('slot_ausgang', ausgang.length >= 25 && !engA.length, `${ausgang.length} Querschnitte s −60 … 0: Breite auf Sohle + 1 m kleinste ${a1.toFixed(1)} m (bei s ${ausgang.find(e => e[1] === a1)[0]}), auf + 4 m kleinste ${a4.toFixed(1)} m (bei s ${ausgang.find(e => e[2] === a4)[0]}); Ziel ≥ 6 bzw. ≥ 7 m`, engA.length ? engA.slice(0, 12) : undefined);

  // Durchgang: Flug auf der Mittellinie 4 m über der Sohle (untere Hülle der Sohle über ±50 m, so fallen Brücken im Höhenmodell auf). Gesperrt, wo die Fläche
  // an der Linie höher als 2 m über der Hülle liegt (Brücke, Stufe, Wand im Weg). Spielraum: 2 m quer zu beiden Seiten höchstens 3,5 m über der Hülle
  const P = [], S0 = -2000, S1 = 0;
  for (let k = 0; k < buck.length; k++) {
    const p = buck[k]; if (p[2] < S0 - 50 || p[2] > S1 + 50) continue;
    const n = quer(buck, k), [h, x, z] = sohleBei(p[0], p[1], n, 1.5); P.push({ s: p[2], x, z, h, n });
  }
  const gesperrt = [], knapp2 = []; let laengste = 0, lauf = 0, n = 0;
  for (let i = 0; i < P.length; i++) {
    const q = P[i]; if (q.s < S0 || q.s > S1) continue; n++;
    let f = Infinity; for (let j = i; j >= 0 && P[j].s >= q.s - 50; j--) f = Math.min(f, P[j].h); for (let j = i; j < P.length && P[j].s <= q.s + 50; j++) f = Math.min(f, P[j].h);
    const zu = q.h > f + 2, seiten = [1, -1].map(sg => g.hoehe(q.x + sg * q.n[0] * 2, q.z + sg * q.n[1] * 2) - f);
    if (zu) { gesperrt.push([q.s, +(q.h - f).toFixed(1)]); lauf += 2; laengste = Math.max(laengste, lauf); } else lauf = 0;
    if (!zu && seiten.some(d => d > 3.5)) knapp2.push([q.s, ...seiten.map(d => +d.toFixed(1))]);
  }
  // Gesperrte Stellen zu Abschnitten zusammenfassen [von, bis, höchste Stufe über der Hülle]
  const abschnitte = []; for (const [s, d] of gesperrt) { const a = abschnitte.at(-1); if (a && s - a[1] <= 4) { a[1] = s; a[2] = Math.max(a[2], d); } else abschnitte.push([s, s, d]); }
  melde('slot_durchgang', n > 900 && !gesperrt.length && knapp2.length <= n * .05, `${n} Punkte auf s −2000 … 0 (alle 2 m, Achse aus ${achseVon}), Flughöhe Sohle + 4 m: ${gesperrt.length} gesperrt (${abschnitte.length} Abschnitte, längster ${laengste} m), `
    + `${knapp2.length} mit weniger als 2 m Platz zu einer Seite (Grenze 5 %)`, gesperrt.length || knapp2.length ? { abschnitte: abschnitte.slice(0, 16), knapp: knapp2.slice(0, 8) } : undefined);
}

// Startpunkte (Beschreibung) über dem Gelände wie startpunkteSetzen: y = höchster Punkt unter dem Drohnenradius + 1,5 m (+ hoeher). Frei in 16 Richtungen mindestens 1 m,
// in Kursrichtung mindestens 10 m (bis das Gelände unter dem Radius die Flughöhe − 0,155 m erreicht), mehr als 30 m bis zum Kartenrand. Der Browser prüft dasselbe mit der Spielwelt
{
  const HB = (x, z) => Math.max(g.hoehe(x, z), g.hoehe(x + RD, z), g.hoehe(x - RD, z), g.hoehe(x, z + RD), g.hoehe(x, z - RD)), aus = [];
  for (const st of karte.starts) {
    const y = HB(st.x, st.z) + 1.5 + (st.hoeher ?? 0), frei = (a, d) => HB(st.x + Math.sin(a) * d, st.z - Math.cos(a) * d) < y - RD;
    const weit = a => { let d = 0; while (d < 60 && frei(a, d)) d += .1; return +d.toFixed(1); }, wand = Array.from({ length: 16 }, (_, i) => weit(i * Math.PI / 8)), voraus = weit(st.kurs * Math.PI / 180);
    const rand = Math.min(karte.bounds[0] - Math.abs(st.x - karte.center[0]), karte.bounds[1] - Math.abs(st.z - karte.center[1]), karte.ceiling - y);
    aus.push({ label: st.label, y: +y.toFixed(2), naechste: Math.min(...wand), voraus, rand: Math.round(rand), ok: Math.min(...wand) >= 1 && voraus >= 10 && rand > 30 });
  }
  melde('startpunkte_gelaende', aus.length >= 3 && aus.every(e => e.ok), aus.map(e => `${e.label} y ${e.y}, Wand ≥ ${e.naechste} m, voraus ${e.voraus >= 60 ? '≥ 60' : e.voraus} m, Rand ${e.rand} m`).join(' · '));
}

// Netzgrößen je Stufe (zur Information, gezeichnet wird je Kachel nur eine Stufe; Vergleich Cinque Torri Stand 2: 4,82 / 1,22 / 0,41 / 0,12 Mio.)
const je = g.stufen.map(f => { let n = 0; for (const blk of [g, g.fein]) for (const k of blk.kacheln) if (k) n += k.netz(f).triangles.length / 3; return n; });
console.log('INFO   netze                   Dreiecke aller Kacheln je Stufe (Nennfehler ' + g.stufen.join(' / ') + ' m): ' + je.map(n => (n / 1e6).toFixed(2) + ' Mio.').join(' / '));
console.log(ergebnis.every(Boolean) ? 'ALLES OK' : 'FEHLER');
process.exit(ergebnis.every(Boolean) ? 0 : 1);
