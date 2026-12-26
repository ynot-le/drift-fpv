// Packt die Bilder des Parcours (assets/parcours/) als ASTC (.bin) wie tools/astc.cjs: Farben und Himmel 4×4, Normalen und ORM 8×8.
// Läuft auf dem Mac mini (ImageIO wählt die Blockgröße erst ab macOS 26): node tools/parcours/astc.cjs [assets-ordner] [--liste]
// Die letzten 20 Bytes jeder .bin sind die SHA-1 des Quellbilds, der Build erkennt Veraltetes daran (frisch in tools/astc.cjs).
const fs = require('fs'), path = require('path'), os = require('os'), crypto = require('crypto'), { execFileSync } = require('child_process');
const { frisch } = require('../astc.cjs');

const arg = process.argv.slice(2), wurzel = path.resolve(arg.find(a => !a.startsWith('--')) || path.join(__dirname, '../../assets'));
const summe = f => crypto.createHash('sha1').update(fs.readFileSync(f)).digest();
const liste = [];
const tex = path.join(wurzel, 'parcours/tex');
if (fs.existsSync(tex)) for (const n of fs.readdirSync(tex).sort()) if (n.endsWith('.jpg')) liste.push([n.endsWith('_farbe.jpg') ? 4 : 8, 'parcours/tex/' + n]);
if (fs.existsSync(path.join(wurzel, 'parcours/himmel/himmel.jpg'))) liste.push([4, 'parcours/himmel/himmel.jpg']);
const offen = liste.filter(([, n]) => !frisch(path.join(wurzel, n), path.join(wurzel, n.replace(/\.jpg$/, '.bin'))));
if (arg.includes('--liste')) { for (const [, n] of offen) console.log(n); process.exit(0); }
if (!offen.length) { console.log('Alles gepackt.'); process.exit(0); }
const bau = fs.mkdtempSync(path.join(os.tmpdir(), 'drift-astc-')), werkzeug = path.join(bau, 'astc');
execFileSync('swiftc', ['-O', path.join(__dirname, '../astc.swift'), '-o', werkzeug], { stdio: ['ignore', 'ignore', 'inherit'] });
for (const [block, n] of offen) {
  const von = path.join(wurzel, n), nach = von.replace(/\.jpg$/, '.bin');
  process.stdout.write(execFileSync(werkzeug, [String(block), von, nach]));
  fs.appendFileSync(nach, summe(von));
}
fs.rmSync(bau, { recursive: true });
