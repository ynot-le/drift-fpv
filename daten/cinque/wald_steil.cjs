// Bäume aus Felswänden nehmen (Karte 0 "Cinque Torri", Nachbesserung 24.12.2026, Prüfung CT-04): assets/cinque/baeume.json -> dieselbe Datei ohne Bäume an Steilhängen.
// wald_standorte.py prüft die Neigung am TINITALY-Raster (10 m, auf 2 m geglättet) gegen 58°. Das Spiel zeichnet das feinere Gelände aus hoehe.bin (1 m bzw. 2 m),
// dort standen 4702 von 122 368 Bäumen im Flugrechteck auf Hängen über 50°, 2084 über 60° (grüne Bäume in der Averau-Wand, Pilotenblick 14).
// Gemessen wird mit dem Gelände des Spiels (src/gelaende.js, beide Blöcke, Naht wie im Spiel):
//   dreieck = Neigung des feinsten Dreiecks unter dem Stamm (Gelaende.neigung, wie die Prüfung)
//   ecke    = Neigung der Eckennormale wie im Geländenetz (zentrale Differenz, kachelNetz), bilinear am Stamm; danach legt bodenMaterial ab 40,5° das Felsbild auf
//   umfeld  = Neigung der gemittelten Eckennormale auf einem Ring um den Stamm (Radius 0,35 x Krone, 1,5 bis 4 m): Bäume auf schmalen Bändern in der Wand
// Gestrichen wird, wenn max(dreieck, ecke) über der Grenze der Art liegt (Bäume 45°, Latsche und Grünerle 50°, sie wachsen auch im Schrofen)
// oder das Umfeld 5° darüber. Die Reihenfolge der übrigen Bäume und ihre Zahlen bleiben gleich (Text der Einträge unverändert übernommen).
// Wiederholbar: Ein zweiter Lauf streicht nichts mehr. Liste der gestrichenen Bäume (Index in der alten Liste, x, z, Art, Neigungen) nach --liste=<datei>.
// Aufruf (MacBook oder Mac mini, im Arbeitsbaum): node daten/cinque/wald_steil.cjs [--probe] [--liste=<datei.json>]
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
const GRENZE = { laerche: 45, zirbe: 45, fichte: 45, latsche: 50, strauch: 50 }, UMFELD = 5, grad = ny => Math.acos(Math.min(1, ny)) * 180 / Math.PI;

// Eckennormale wie kachelNetz in src/gelaende.js: (h(c-1) - h(c+1), 2 Schritt, h(r-1) - h(r+1)), zwischen den vier Ecken bilinear
function eckNormale(x, z) {
  const B = g.fein && g.imFeinen(x, z) ? g.fein : g, s = B.schritt, gx = (x - B.x0) / s, gz = (z - B.z0) / s, c0 = Math.floor(gx), r0 = Math.floor(gz), fx = gx - c0, fz = gz - r0, n = [0, 0, 0];
  for (const [dc, dr, w] of [[0, 0, (1 - fx) * (1 - fz)], [1, 0, fx * (1 - fz)], [0, 1, (1 - fx) * fz], [1, 1, fx * fz]]) {
    const c = c0 + dc, r = r0 + dr, a = B.wert(c - 1, r) - B.wert(c + 1, r), b = 2 * s, d = B.wert(c, r - 1) - B.wert(c, r + 1), l = Math.hypot(a, b, d);
    n[0] += a / l * w; n[1] += b / l * w; n[2] += d / l * w;
  }
  const l = Math.hypot(...n); return [n[0] / l, n[1] / l, n[2] / l];
}
function neigungen(x, z, d) {
  const e = eckNormale(x, z), r = Math.min(4, Math.max(1.5, .35 * d)), u = [...e];
  for (let k = 0; k < 8; k++) { const w = k * Math.PI / 4, q = eckNormale(x + Math.cos(w) * r, z + Math.sin(w) * r); u[0] += q[0]; u[1] += q[1]; u[2] += q[2]; }
  return { dreieck: g.neigung(x, z), ecke: grad(e[1]), umfeld: grad(u[1] / Math.hypot(...u)) };
}

const text = fs.readFileSync(datei, 'utf8'), plan = JSON.parse(text), arten = plan.arten;
// Einträge als Text: jede Instanz ist ein flaches Feld aus Zahlen
const a0 = text.indexOf('"instanzen":[') + 13, eintraege = []; let i = a0;
while (text[i] === '[') { const j = text.indexOf(']', i); eintraege.push(text.slice(i, j + 1)); i = j + 1; if (text[i] === ',') i++; }
if (text[i] !== ']' || eintraege.length !== plan.instanzen.length) throw Error('baeume.json: Einträge nicht erkannt (' + eintraege.length + ' von ' + plan.instanzen.length + ')');
const innen = (x, z) => x >= -2450 && x <= 2450 && z >= -1950 && z <= 2450, weg = [], grund = { dreieck_ecke: 0, umfeld: 0 }, je = {}, imRechteck = { vorher: 0, weg: 0 };
const behalten = plan.instanzen.map((t, k) => {
  const [x, z, h, d, nr] = t, art = arten[nr], G = GRENZE[art] ?? 45, n = neigungen(x, z, d), steil = Math.max(n.dreieck, n.ecke) > G, band = !steil && n.umfeld > G + UMFELD;
  if (innen(x, z)) imRechteck.vorher++;
  if (!steil && !band) return true;
  grund[steil ? 'dreieck_ecke' : 'umfeld']++; je[art] = (je[art] ?? 0) + 1; if (innen(x, z)) imRechteck.weg++;
  weg.push([k, x, z, art, h, +n.dreieck.toFixed(1), +n.ecke.toFixed(1), +n.umfeld.toFixed(1)]); return false;
});
const bericht = { vorher: plan.instanzen.length, gestrichen: weg.length, nachher: plan.instanzen.length - weg.length, grund, je_art: je, im_flugrechteck: imRechteck, grenzen: GRENZE, umfeld_plus: UMFELD };
console.log(JSON.stringify(bericht));
if (liste) fs.writeFileSync(liste, JSON.stringify({ ...bericht, felder: ['index_alt', 'x', 'z', 'art', 'hoehe', 'dreieck', 'ecke', 'umfeld'], weg }));
if (!probe && weg.length) {
  const neu = text.slice(0, a0) + eintraege.filter((_, k) => behalten[k]).join(',') + text.slice(i);
  JSON.parse(neu); fs.writeFileSync(datei, neu); console.log('geschrieben', datei, (neu.length / 1e6).toFixed(2), 'MB');
}
