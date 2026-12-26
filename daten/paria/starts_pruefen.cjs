// Startpunkte der Karte 6 „Paria Canyon“ prüfen und den Start im Buckskin-Slot mittig legen (Zusammenbau der Probe, 26.12.2026).
// Liest assets/paria/boden/hoehe.bin (beide Blöcke, wie das Spiel über src/gelaende.js), die Slot-Achse aus daten/paria/slot.json und die Starts aus src/karten/paria.js.
// Gemessen wie test/gelaende_paria.cjs (startpunkte_gelaende): Flughöhe = höchster Punkt unter dem Drohnenradius (0,155 m) + 1,5 m (+ hoeher); Wand = erste Stelle in einer
// von 16 Richtungen, an der das Gelände unter dem Radius die Flughöhe minus Radius erreicht (bis 60 m); voraus = dasselbe in Kursrichtung.
// Menübild: Auge 5 m hinter dem Start und 2,5 m höher (startEintrag in src/berlin.js), Sichtlinie Auge → blick muss über dem Gelände bleiben.
// Suche im Slot: Achse zwischen --von und --bis (Stationen von slot.json, ohne Angabe s −1500 … −1400; im Zusammenbau −1600 … −1300), quer ±2,5 m; Kurs zum Achspunkt 25 m flussab, blick = Achse 30 m flussab, 3 m über der Sohle.
// Bewertung: Menübild frei, voraus ≥ 40 m, dann größter kleinster Wandabstand (mittig), bei Gleichstand mehr Luft voraus.
// Aufruf (Mac mini, im Arbeitsbaum): node daten/paria/starts_pruefen.cjs [--hoehe=…] [--slot=…] [--von=-1500 --bis=-1400]   (unter ~/drift/sperre.sh nice -n 10; rund 5 s)
const fs = require('fs'), path = require('path');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = path.join(__dirname, '../..');
function modul(datei) {
  const out = require('esbuild').buildSync({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const { rasterLesenAlle, Gelaende } = modul('src/gelaende.js'), karte = modul('src/karten/paria.js').default;
const roh = fs.readFileSync(path.resolve(arg('hoehe') ?? path.join(wurzel, 'assets/paria/boden/hoehe.bin')));
const [grob, fein] = rasterLesenAlle(roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length)), g = new Gelaende(grob, { ...karte.gelaende, fein });
const slot = JSON.parse(fs.readFileSync(path.resolve(arg('slot') ?? path.join(wurzel, 'daten/paria/slot.json')), 'utf8')), A = slot.achse;   // je 2 m [x, z, s, …, Sohle nachher (5), …]
const RD = .155, HB = (x, z) => Math.max(g.hoehe(x, z), g.hoehe(x + RD, z), g.hoehe(x - RD, z), g.hoehe(x, z + RD), g.hoehe(x, z - RD));
const rund = (v, n = 1) => +v.toFixed(n);

// Messung an einem Ort mit Kurs (Grad, 0 = −z) und Blickpunkt
function messen(x, z, kurs, blick, hoeher = 0) {
  const y = HB(x, z) + 1.5 + hoeher, frei = (a, d) => HB(x + Math.sin(a) * d, z - Math.cos(a) * d) < y - RD;
  const weit = a => { let d = 0; while (d < 60 && frei(a, d)) d += .1; return rund(d); };
  const wand = Array.from({ length: 16 }, (_, i) => weit(i * Math.PI / 8)), a = kurs * Math.PI / 180, voraus = weit(a);
  // Menübild wie startEintrag: Auge 5 m zurück, 2,5 m höher; Sichtlinie alle 0,25 m mindestens 0,3 m über dem Gelände
  const auge = [x - Math.sin(a) * 5, y + 2.5, z + Math.cos(a) * 5], ziel = blick ?? [x + Math.sin(a) * 50, y, z - Math.cos(a) * 50];
  const l = Math.hypot(ziel[0] - auge[0], ziel[1] - auge[1], ziel[2] - auge[2]); let sicht = l, augeFrei = HB(auge[0], auge[2]) < auge[1] - .3;
  for (let t = 0; t < l; t += .25) { const f = t / l, px = auge[0] + (ziel[0] - auge[0]) * f, py = auge[1] + (ziel[1] - auge[1]) * f, pz = auge[2] + (ziel[2] - auge[2]) * f; if (g.hoehe(px, pz) > py - .3) { sicht = t; break; } }
  return { x: rund(x, 2), z: rund(z, 2), boden: rund(y - 1.5 - hoeher, 2), y: rund(y, 2), kurs: rund(kurs), wand, naechste: Math.min(...wand), voraus, auge: auge.map(v => rund(v, 2)), augeFrei, sicht: rund(sicht), sichtFrei: sicht >= l - .3 };
}

// 1. die Starts der Beschreibung
console.log('Starts laut src/karten/paria.js:');
for (const s of karte.starts) { const m = messen(s.x, s.z, s.kurs, s.blick, s.hoeher ?? 0); console.log(' ', s.label.padEnd(22), JSON.stringify({ ...m, wand: undefined }), 'Wand je 22,5°', m.wand.join(' ')); }

// 2. Suche im Slot
const kursZu = (x, z, p) => (Math.atan2(p[0] - x, -(p[1] - z)) * 180 / Math.PI + 360) % 360;
const bei = s => A.reduce((a, p) => Math.abs(p[2] - s) < Math.abs(a[2] - s) ? p : a);
const kandidaten = [];
for (const p of A) {
  if (p[2] < -1600 || p[2] > -1300) continue;
  const v = bei(p[2] - 4), n = bei(p[2] + 4), l = Math.hypot(n[0] - v[0], n[1] - v[1]) || 1, qx = -(n[1] - v[1]) / l, qz = (n[0] - v[0]) / l;
  const ziel = bei(p[2] + 25), b = bei(p[2] + 30), blick = [rund(b[0], 1), rund(b[5] + 3, 1), rund(b[1], 1)];
  for (let t = -2.5; t <= 2.5; t += .25) {
    const x = p[0] + qx * t, z = p[1] + qz * t, m = messen(x, z, kursZu(x, z, ziel), blick);
    kandidaten.push({ s: p[2], quer: t, blick, ...m });
  }
}
const gut = kandidaten.filter(k => k.augeFrei && k.sichtFrei && k.voraus >= 40).sort((a, b) => b.naechste - a.naechste || b.voraus - a.voraus);
console.log(`Slot: ${kandidaten.length} Orte auf s −1600 … −1300 geprüft, ${gut.length} mit freiem Menübild und ≥ 40 m voraus. Die besten:`);
for (const k of gut.slice(0, 8)) console.log('  s', k.s, 'quer', k.quer, JSON.stringify({ ...k, wand: undefined, s: undefined, quer: undefined }), 'Wand je 22,5°', k.wand.join(' '));
// Fenster um den bisherigen Ort (Vorgabe s −1500 … −1400, Stationen von slot.json; der Start aus RAHMEN.json liegt bei s −1451): je Station der mittigste Ort
const von = +(arg('von') ?? -1500), bis = +(arg('bis') ?? -1400), besteJe = new Map();
for (const k of gut) if (k.s >= von && k.s <= bis && !besteJe.has(k.s)) besteJe.set(k.s, k);
console.log(`Je Station auf s ${von} … ${bis} der mittigste Ort (frei, ≥ 40 m voraus):`);
for (const k of [...besteJe.values()].sort((a, b) => a.s - b.s)) console.log('  s', k.s, 'quer', k.quer, JSON.stringify({ ...k, wand: undefined, s: undefined, quer: undefined }), 'Wand je 22,5°', k.wand.join(' '));
