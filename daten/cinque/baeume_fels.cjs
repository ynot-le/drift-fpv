// Bäume aus dem Fels der Türme nehmen (Karte 0 "Cinque Torri", Abschluss 24.12.2026): assets/cinque/baeume.json -> dieselbe Datei ohne Bäume, deren Stamm
// in einer Felsscheibe der Türme steht oder deren Krone deutlich in den Fels ragt (Prüfung nach der Nachbesserung: Stämme im Turmfels, Kronen im Fels).
// Die Bäume kommen aus dem Kronenhöhenmodell und dem PST-LiDAR; am Turmfuß und auf Bändern der Türme stehen sie auf dem abgesenkten Boden G und damit im Scan.
// Fels = felsen/kollision.json (waagrechte Scheiben 0,25 m aus dem sichtbaren Netz, wie der Aufprall im Spiel), Boden = Gelände des Spiels (src/gelaende.js).
//   Stamm:  Achse vom Boden + 1 m (darunter liegen Schnittkante G + 0,4 m und Schürze, --ab=<m>) bis zum Kronenansatz (6. Feld)
//   Krone:  Kegel vom Kronenansatz bis zur Spitze, unten 0,4 × Kronendurchmesser (wie gezeichnet, Nadelbäume), Punkte auf 60 % des Kegelradius in 8 Richtungen
//           und auf der Achse; ein Punkt im Fels heißt: die Krone steckt mindestens 40 % ihres Radius tief im Fels
// Wiederholbar: ein zweiter Lauf streicht nichts mehr. Reihenfolge und Text der übrigen Einträge bleiben (wie daten/cinque/wald_steil.cjs).
// Aufruf (Mac mini oder MacBook, im Arbeitsbaum): node daten/cinque/baeume_fels.cjs [--probe] [--ab=1] [--liste=<datei.json>]
const fs = require('fs'), path = require('path');
const wurzel = path.join(__dirname, '../..'), datei = path.join(wurzel, 'assets/cinque/baeume.json');
const probe = process.argv.includes('--probe'), liste = process.argv.find(a => a.startsWith('--liste='))?.slice(8);
function modul(d) {
  const out = require(path.join(wurzel, 'node_modules/esbuild')).buildSync({ entryPoints: [path.join(wurzel, d)], bundle: true, format: 'cjs', platform: 'node', write: false, absWorkingDir: wurzel, nodePaths: [path.join(wurzel, 'node_modules')], logLevel: 'silent' });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const { rasterLesenAlle, Gelaende } = modul('src/gelaende.js'), karte = modul('src/karten/cinque.js').default;
const roh = fs.readFileSync(path.join(wurzel, 'assets/cinque/boden/hoehe.bin')), [grob, fein] = rasterLesenAlle(roh.buffer.slice(roh.byteOffset, roh.byteOffset + roh.length));
const g = new Gelaende(grob, { ...karte.gelaende, fein });

// Felsscheiben in ein 4-m-Raster eintragen (nach Umriss-Kasten)
const Z = 4, raster = new Map(), scheiben = JSON.parse(fs.readFileSync(path.join(wurzel, 'assets/cinque/felsen/kollision.json'), 'utf8'));
let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
for (const [p, u, o, name] of scheiben) {
  const xs = p.map(q => q[0]), zs = p.map(q => q[1]), s = { p, u, o, name: name || 'Fels' };
  const a = Math.min(...xs), b = Math.max(...xs), c = Math.min(...zs), d = Math.max(...zs); x0 = Math.min(x0, a); x1 = Math.max(x1, b); z0 = Math.min(z0, c); z1 = Math.max(z1, d);
  for (let i = Math.floor(a / Z); i <= Math.floor(b / Z); i++) for (let j = Math.floor(c / Z); j <= Math.floor(d / Z); j++) { const k = i + ',' + j; if (!raster.has(k)) raster.set(k, []); raster.get(k).push(s); }
}
// Punkt im Umriss (ohne Rand), wie Bo in src/game.js mit r = 0
const drin = (x, z, pts) => { let w = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) { const [o, l] = pts[i], [c, u] = pts[j]; if (l > z !== u > z && x < (z - l) * (c - o) / (u - l) + o) w = !w; } return w; };
const imFels = (x, y, z) => { for (const s of raster.get(Math.floor(x / Z) + ',' + Math.floor(z / Z)) ?? []) if (s.u <= y && y <= s.o && drin(x, z, s.p)) return s.name; return ''; };

const text = fs.readFileSync(datei, 'utf8'), plan = JSON.parse(text), arten = plan.arten;
const a0 = text.indexOf('"instanzen":[') + 13, eintraege = []; let i = a0;
while (text[i] === '[') { const j = text.indexOf(']', i); eintraege.push(text.slice(i, j + 1)); i = j + 1; if (text[i] === ',') i++; }
if (text[i] !== ']' || eintraege.length !== plan.instanzen.length) throw Error('baeume.json: Einträge nicht erkannt (' + eintraege.length + ' von ' + plan.instanzen.length + ')');

const weg = [], je = { stamm: 0, krone: 0 }, rand = 12, STAMM_AB = +(process.argv.find(a => a.startsWith('--ab='))?.slice(5) ?? 1);
const behalten = plan.instanzen.map((t, k) => {
  const [x, z, h, d, nr, ansatz] = t;
  if (x < x0 - rand || x > x1 + rand || z < z0 - rand || z > z1 + rand) return true;
  const boden = g.hoehe(x, z), oben = Math.max(1, ansatz ?? h * .3);
  let grund = '', wo = null;
  for (let y = boden + STAMM_AB; y <= boden + Math.max(STAMM_AB, oben) && !grund; y += .25) { const n = imFels(x, y, z); if (n) { grund = 'stamm'; wo = [n, +(y - boden).toFixed(2)]; } }
  const r0 = .4 * d;
  for (let f = 0; f <= .9 && !grund; f += .15) {
    const y = boden + oben + (h - oben) * f, r = r0 * (1 - f) * .6;
    for (let a = -1; a < 8 && !grund; a++) { const w = a * Math.PI / 4, px = a < 0 ? x : x + Math.cos(w) * r, pz = a < 0 ? z : z + Math.sin(w) * r, n = imFels(px, y, pz); if (n) { grund = 'krone'; wo = [n, +(y - boden).toFixed(2)]; } }
  }
  if (!grund) return true;
  je[grund]++; weg.push([k, x, z, arten[nr], h, d, grund, ...wo]); return false;
});
const bericht = { vorher: plan.instanzen.length, gestrichen: weg.length, nachher: plan.instanzen.length - weg.length, je_grund: je, fels_kasten: [x0, x1, z0, z1].map(v => +v.toFixed(1)) };
console.log(JSON.stringify(bericht));
for (const e of weg) console.log('  ' + JSON.stringify(e));
if (liste) fs.writeFileSync(liste, JSON.stringify({ ...bericht, felder: ['index_alt', 'x', 'z', 'art', 'hoehe', 'krone', 'grund', 'turm', 'hoehe_ueber_boden'], weg }));
if (!probe && weg.length) {
  const neu = text.slice(0, a0) + eintraege.filter((_, k) => behalten[k]).join(',') + text.slice(i);
  JSON.parse(neu); fs.writeFileSync(datei, neu); console.log('geschrieben', datei, (neu.length / 1e6).toFixed(2), 'MB');
}
