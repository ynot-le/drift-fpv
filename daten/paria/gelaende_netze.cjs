// Dreiecke des Geländes der Karte 6 „Paria Canyon“ je Stufe und je Blick für mehrere Vorschläge von stufen/grenzen (Baustein Gelände, 26.12.2026).
// Rechnet mit dem Code des Spiels (src/gelaende.js, src/rtin.js, gebündelt mit esbuild wie test/gelaende_cinque.cjs):
//   1. Dreiecke je Kachel und Nennfehler mit kachelNetz (wie netzBauen, also mit den Randstreifen), Hüllkasten je Kachel (Stufe 0).
//   2. Blicke wie test/paria.cjs budget_raster: 25 Orte über dem feinen Block und 5 auf der Slot-Achse × 4 Höhen über Grund (2, 20, 80, 250 m)
//      × 8 Richtungen, Blick 100 m voraus und 12 m tiefer. Stufe je Kachel wie Gelaende.aktualisieren ohne Vorgeschichte: Stufe 0 nach waagrechtem
//      Abstand, die übrigen nach Abstand im Raum; mit nahNachBedarf höchstens 8 Kacheln (PLAETZE, beide Blöcke zusammen) in Stufe 0, die übrigen in 1.
//   3. Summe je Blick ohne Sichtkegel (alle Kacheln, obere Schranke) und mit Sichtkegel (Hüllkasten gegen die fünf Ebenen, wie perObjectFrustumCulled;
//      Sichtfeld senkrecht 66° wie budget_raster und 84° wie im Flug, Seitenverhältnis 2,17 = iPhone 16 quer).
//   Speicher des Netzes (BatchedMesh): Ecken × 24 Byte (Lage, Normale) + Indizes × 4 Byte, Stufe 0 mit nahNachBedarf nur in 8 Plätzen.
// Aufruf (Mac mini, im Arbeitsbaum): cd ~/drift/wt/canyon && node <pfad>/gelaende_netze.cjs [--hoehe=assets/paria/boden/hoehe.bin] [--slot=<slot.json>]
const fs = require('fs'), path = require('path'), os = require('os'), { createRequire } = require('module');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3);
const wurzel = process.cwd(), req = createRequire(path.join(wurzel, 'package.json'));
const datei = path.resolve(arg('hoehe') ?? path.join(wurzel, 'assets/paria/boden/hoehe.bin'));
const slotDatei = path.resolve(arg('slot') ?? path.join(os.homedir(), 'drift/roh/paria/gelaende/slot.json'));
function modul(d) {
  const out = req('esbuild').buildSync({ entryPoints: [path.join(wurzel, d)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, req); return m.exports;
}
const { rasterLesenAlle, Gelaende } = modul('src/gelaende.js'), karte = modul('src/karten/paria.js').default;
const roh = fs.readFileSync(datei), [grob, fein] = rasterLesenAlle(roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length));
const KACHEL = 256, PLAETZE = 8, t0 = Date.now(), log = (...a) => console.log(((Date.now() - t0) / 1000).toFixed(1).padStart(6) + ' s', ...a);

const VORSCHLAEGE = [
  { name: 'A Cinque', stufen: [.3, 1, 2.5, 6], grenzen: [120, 400, 1100] },
  { name: 'B mittel 1,2', stufen: [.3, 1.2, 2.5, 6], grenzen: [120, 400, 1100] },
  { name: 'C nah 100', stufen: [.3, 1, 2.5, 6], grenzen: [100, 400, 1100] },
  { name: 'D mittel 1,5', stufen: [.3, 1.5, 2.5, 6], grenzen: [120, 400, 1100] },
  { name: 'E knapp', stufen: [.3, 1.2, 3, 6], grenzen: [100, 350, 1000] },
];
const fehlerAlle = [...new Set(VORSCHLAEGE.flatMap(v => v.stufen))].sort((a, b) => a - b);
// Ein Gelände mit allen Nennfehlern als Stufen (nur für kachelNetz und die Kacheln; Grenzen hier ohne Bedeutung)
const g = new Gelaende(grob, { stufen: fehlerAlle, grenzen: fehlerAlle.slice(1).map((_, i) => 100 * (i + 1)), fein });
const bloecke = [g, g.fein], kacheln = [];
for (const blk of bloecke) blk.kacheln.forEach((k, i) => {
  if (!k) return;
  const j = Math.floor(i / blk.nx), kk = i % blk.nx, w = KACHEL * blk.schritt;
  const geos = fehlerAlle.map(f => blk.kachelNetz(k, f)), box = geos[0].boundingBox;
  kacheln.push({ fein: blk === g.fein, x0: blk.x0 + kk * w, z0: blk.z0 + j * w, w, ymin: box.min.y, ymax: box.max.y,
    dreiecke: Object.fromEntries(fehlerAlle.map((f, n) => [f, geos[n].index.count / 3])), ecken: Object.fromEntries(fehlerAlle.map((f, n) => [f, geos[n].attributes.position.count])),
    indizes: Object.fromEntries(fehlerAlle.map((f, n) => [f, geos[n].index.count])) });
  geos.forEach(q => q.dispose());
});
log(kacheln.length, 'Kacheln (', kacheln.filter(k => !k.fein).length, 'grobe,', kacheln.filter(k => k.fein).length, 'feine ), Nennfehler', fehlerAlle.join(' / '));
const jeFehler = Object.fromEntries(fehlerAlle.map(f => [f, kacheln.reduce((s, k) => s + k.dreiecke[f], 0)]));
log('Dreiecke aller Kacheln je Nennfehler (mit Randstreifen):', fehlerAlle.map(f => f + ' m: ' + (jeFehler[f] / 1e6).toFixed(2) + ' Mio.').join(', '));

// Blicke wie budget_raster
const hoehe = (x, z) => g.hoehe(x, z);
const slot = fs.existsSync(slotDatei) ? JSON.parse(fs.readFileSync(slotDatei, 'utf8')) : null;
const anStation = s => { const a = slot.achse; let b = a[0]; for (const p of a) if (Math.abs(p[2] - s) < Math.abs(b[2] - s)) b = p; return [b[0], b[1]]; };
const plaetze = [];
for (const x of [-900, -450, 0, 450, 900]) for (const z of [-1900, -950, 0, 950, 1900]) plaetze.push([x, z, x + '/' + z]);
if (slot) for (const s of [-1900, -1500, -1000, -500, -100]) { const q = anStation(s); plaetze.push([q[0], q[1], 'Slot ' + s]); }
const blicke = [];
for (const [x, z, n] of plaetze) { const y0 = hoehe(x, z); for (const h of [2, 20, 80, 250]) for (let r = 0; r < 8; r++) { const a = r * Math.PI / 4; blicke.push({ name: `${n} +${h} m ${r * 45}°`, p: [x, y0 + h, z], ziel: [x + Math.sin(a) * 100, y0 + h - 12, z - Math.cos(a) * 100] }); } }

function kegel(p, ziel, fov, aspekt) {
  const f = ziel.map((v, i) => v - p[i]), lf = Math.hypot(...f); f.forEach((v, i) => f[i] = v / lf);
  let r = [-f[2], 0, f[0]]; const lr = Math.hypot(...r); r = r.map(v => v / lr);       // rechts = f × oben
  const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  const tv = Math.tan(fov * Math.PI / 360), th = tv * aspekt;
  return k => {
    const ecken = []; for (const x of [k.x0, k.x0 + k.w]) for (const y of [k.ymin, k.ymax]) for (const z of [k.z0, k.z0 + k.w]) { const d = [x - p[0], y - p[1], z - p[2]]; ecken.push([d[0] * r[0] + d[1] * r[1] + d[2] * r[2], d[0] * u[0] + d[1] * u[1] + d[2] * u[2], d[0] * f[0] + d[1] * f[1] + d[2] * f[2]]); }
    if (ecken.every(e => e[2] < .2)) return false;
    if (ecken.every(e => e[0] > e[2] * th) || ecken.every(e => -e[0] > e[2] * th)) return false;
    if (ecken.every(e => e[1] > e[2] * tv) || ecken.every(e => -e[1] > e[2] * tv)) return false;
    return true;
  };
}
const quantil = (a, q) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
const ergebnis = [];
for (const v of VORSCHLAEGE) {
  const G = v.grenzen, n = G.length, bedarf = karte.gelaende.nahNachBedarf;
  // Speicher: Stufen 1 … n je Kachel, Stufe 0 nur in 8 Plätzen (größte Kachel)
  let ecken = 0, indizes = 0, platzE = 0, platzI = 0;
  for (const k of kacheln) v.stufen.forEach((f, s) => { if (bedarf && s === 0) { platzE = Math.max(platzE, k.ecken[f]); platzI = Math.max(platzI, k.indizes[f]); } else { ecken += k.ecken[f]; indizes += k.indizes[f]; } });
  const speicherMB = ((ecken + PLAETZE * platzE) * 24 + (indizes + PLAETZE * platzI) * 4) / 1048576;
  const summen = { alle: [], k66: [], k84: [] }; let schlimmster = null;
  for (const b of blicke) {
    const wahl = kacheln.map(k => {
      const dx = Math.max(k.x0 - b.p[0], 0, b.p[0] - k.x0 - k.w), dz = Math.max(k.z0 - b.p[2], 0, b.p[2] - k.z0 - k.w), dy = Math.max(0, b.p[1] - k.ymax, k.ymin - b.p[1]);
      const d = Math.hypot(dx, dz), dd = Math.hypot(dx, dz, dy); let s = n; for (let t = 0; t < n; t++) if ((t ? dd : d) < G[t]) { s = t; break; } return [s, d];
    });
    if (bedarf) { const nah = wahl.map((w, i) => [w[1], i]).filter((_, i) => wahl[i][0] === 0).sort((a, c) => a[0] - c[0]); nah.slice(PLAETZE).forEach(([, i]) => wahl[i][0] = 1); }
    const k66 = kegel(b.p, b.ziel, 66, 2.17), k84 = kegel(b.p, b.ziel, 84, 2.17);
    let alle = 0, s66 = 0, s84 = 0;
    kacheln.forEach((k, i) => { const d = k.dreiecke[v.stufen[wahl[i][0]]]; alle += d; if (k66(k)) s66 += d; if (k84(k)) s84 += d; });
    summen.alle.push(alle); summen.k66.push(s66); summen.k84.push(s84);
    if (!schlimmster || s84 > schlimmster[1]) schlimmster = [b.name, s84, s66, alle];
  }
  const z = a => ({ max: +(Math.max(...a) / 1e6).toFixed(3), p95: +(quantil(a, .95) / 1e6).toFixed(3), median: +(quantil(a, .5) / 1e6).toFixed(3) });
  const e = { name: v.name, stufen: v.stufen, grenzen: v.grenzen, dreiecke_mio: { ohne_kegel: z(summen.alle), kegel_66: z(summen.k66), kegel_84: z(summen.k84) },
    schlimmster_blick: { name: schlimmster[0], kegel_84_mio: +(schlimmster[1] / 1e6).toFixed(3), kegel_66_mio: +(schlimmster[2] / 1e6).toFixed(3), ohne_kegel_mio: +(schlimmster[3] / 1e6).toFixed(3) },
    netz_speicher_mb: +speicherMB.toFixed(1), alle_kacheln_je_stufe_mio: v.stufen.map(f => +(jeFehler[f] / 1e6).toFixed(2)) };
  ergebnis.push(e); log(JSON.stringify(e));
}
const ziel = path.join(os.homedir(), 'drift/roh/paria/gelaende/netze.json');
fs.writeFileSync(ziel, JSON.stringify({ stand: new Date().toISOString(), hoehe_bin: datei, blicke: blicke.length, kacheln: kacheln.length, je_fehler_mio: Object.fromEntries(fehlerAlle.map(f => [f, +(jeFehler[f] / 1e6).toFixed(3)])), vorschlaege: ergebnis }, null, 1));
log('geschrieben', ziel);
