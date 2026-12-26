// Erzeugt zu den großen Bildern in assets/ gepackte Fassungen (<name>.bin, ASTC). Das Spiel nimmt sie, wenn das Gerät
// ASTC kann (iPhone, M-Macs), und sonst das JPG. Nur Veraltetes wird neu gepackt.
// node tools/astc.cjs [ordner] [--liste]     --liste nennt nur, was zu packen wäre
// Die letzten 20 Bytes jeder .bin sind die SHA-1 des Quellbilds. So erkennt der Build Veraltetes auch nach git checkout.
const fs = require('fs'), path = require('path'), os = require('os'), crypto = require('crypto'), { execFileSync } = require('child_process');
const summe = f => crypto.createHash('sha1').update(fs.readFileSync(f)).digest();
const frisch = (jpg, bin) => fs.existsSync(bin) && fs.readFileSync(bin).subarray(-20).equals(summe(jpg));
module.exports = { frisch };

if (require.main === module) {
  // 4x4 ist viermal so groß wie 8x8. Es bekommen nur Farben und die Normalen der häufigsten Fassaden, sonst zeigen deren Fensterrahmen aus der Nähe Blöcke
  const FEIN = /^(stein|altbau|platte|raster|behrens|kaufhaus)_normal\.jpg$/;
  const arg = process.argv.slice(2), wurzel = path.resolve(arg.find(a => !a.startsWith('--')) || path.join(__dirname, '../assets'));
  // Je Karte: Berlin (boden/, fassaden/) und Teufelsberg (teufelsberg/boden/, teufelsberg/fassaden/, Stationsbilder)
  const liste = ['fern', 'mitte', 'maske'].map(n => [8, `boden/${n}.jpg`]).concat(['fein', 'karte', 'maske'].map(n => [8, `teufelsberg/boden/${n}.jpg`]));
  // Teufelsberg: Streubild des Waldbodens und Stationsbilder (Turm, Radome; Prüfung T4: als RGBA8 rund 64 MB Grafikspeicher). Farbe 4×4, Normalen und ORM 8×8
  for (const ordner of ['teufelsberg/boden', 'teufelsberg/station']) {
    const f = path.join(wurzel, ordner);
    if (fs.existsSync(f)) for (const n of fs.readdirSync(f)) if (n.endsWith('.jpg') && (ordner.endsWith('station') || n.startsWith('waldboden_'))) liste.push([n.endsWith('_farbe.jpg') ? 4 : 8, ordner + '/' + n]);
  }
  for (const ordner of ['fassaden', 'teufelsberg/fassaden']) {
    const f = path.join(wurzel, ordner);
    if (fs.existsSync(f)) for (const n of fs.readdirSync(f)) if (n.endsWith('.jpg')) liste.push([n.endsWith('_farbe.jpg') || FEIN.test(n) ? 4 : 8, ordner + '/' + n]);
  }
  const offen = liste.filter(([, n]) => fs.existsSync(path.join(wurzel, n)) && !frisch(path.join(wurzel, n), path.join(wurzel, n.replace(/\.jpg$/, '.bin'))));
  if (arg.includes('--liste')) { for (const [, n] of offen) console.log(n); return; }
  if (!offen.length) { console.log('Alles gepackt.'); return; }
  const bau = fs.mkdtempSync(path.join(os.tmpdir(), 'drift-astc-')), werkzeug = path.join(bau, 'astc');
  execFileSync('swiftc', ['-O', path.join(__dirname, 'astc.swift'), '-o', werkzeug], { stdio: ['ignore', 'ignore', 'inherit'] });
  for (const [block, n] of offen) {
    const von = path.join(wurzel, n), nach = von.replace(/\.jpg$/, '.bin');
    process.stdout.write(execFileSync(werkzeug, [String(block), von, nach]));
    fs.appendFileSync(nach, summe(von));
  }
  fs.rmSync(bau, { recursive: true });
}
