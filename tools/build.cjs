// Baut das Spiel: src/ + web/ + assets/ -> site/. Aufruf: npm run build, für die App npm run build:iphone, zum Ansehen auf einem Intel-Mac npm run build:mac
const fs = require('fs'), path = require('path'), zlib = require('zlib'), esbuild = require('esbuild'), { frisch } = require('./astc.cjs');
// --ziel=site-... baut in einen anderen Ordner. Der Zielordner wird vorher geleert, deshalb sind nur Namen mit site am Anfang erlaubt
const root = path.join(__dirname, '..'), zielName = process.argv.find(a => a.startsWith('--ziel='))?.slice(7) ?? 'site', site = path.join(root, zielName);
if (!/^site[\w-]*$/.test(zielName)) { console.error('Zielordner muss mit site beginnen: ' + zielName); process.exit(1); }
const erlaubt = new Set(['.jpg', '.png', '.hdr', '.glb', '.json', '.ktx', '.astc', '.bin', '.webp']);
// Welche Dateien eine Karte lädt, aus ihrer Beschreibung (src/karten/*.js) und karte.json, so wie src/berlin.js lädt (Prüfung C4: die alte Ordnerregel zählte
// für den Teufelsberg 3,7 MB zu wenig). test/teufelsberg.cjs vergleicht die Regel mit den im Browser tatsächlich geladenen Dateien (Fall dateien_im_budget)
function beschreibungen() {
  const out = esbuild.buildSync({ entryPoints: [path.join(root, 'src/karten/index.js')], bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error' });
  const m = { exports: {} }; new Function('module', 'exports', out.outputFiles[0].text)(m, m.exports); return m.exports.KARTEN;
}
function kartenRegeln(assets = path.join(root, 'assets')) {
  const K = beschreibungen(), berlin = K[3], regeln = {};
  for (const b of Object.values(K)) {
    if (b.id === 'berlin') { regeln.Berlin = f => /^(boden|gebaeude|fassaden|baeume|objekte|himmel)\//.test(f); continue; }
    let kp = {}; try { kp = JSON.parse(fs.readFileSync(path.join(assets, b.ordner, 'karte.json'), 'utf8')); } catch (e) { /* ohne karte.json gilt die Beschreibung */ }
    // Berliner Stile kommen aus fassaden/, eigene aus <ordner>/fassaden/ (fassadenLaden). Baumbilder: Atlas laut Beschreibung (baumbilder), Modelle aus Waldsatz und Berlin
    const stile = (kp.stile?.length ? kp.stile : b.stile ?? []).filter(s => berlin.stile.includes(s)), atlas = b.baumbilder ?? 'baeume', satz = b.baumsatz ?? 'baeume';
    regeln[b.name] = f => f.startsWith(b.ordner) || f.startsWith('himmel/') || f.startsWith(satz + '/') && !/\/impostor/.test(f) || /^baeume\/baeume\.(glb|json)$/.test(f) || f.startsWith(atlas + '/impostor')
      || /^fassaden\/(fassaden\.json|erdgeschoss_(farbe|orm)\.)/.test(f) || stile.some(s => f.startsWith('fassaden/' + s + '_'));
  }
  // Zeitparcours (Platz 4, src/parcours.js): lädt nur aus parcours/ (Himmel, Umgebungslicht, Texturen, Baumbilder)
  regeln.Parcours = f => f.startsWith('parcours/');
  return regeln;
}
// Quelle des Parcours im Repo höchstens 25 MB (Auftrag Nachtbau 24.12.: JPG, ASTC, HDR zusammen)
const PARCOURS_QUELLE_MB = 25;
module.exports = { kartenRegeln };
if (require.main !== module) return;
const sammeln = (ordner, vor = '') => !fs.existsSync(ordner) ? [] : fs.readdirSync(ordner, { withFileTypes: true })
  .filter(e => !e.name.startsWith('.'))
  .flatMap(e => fs.statSync(path.join(ordner, e.name)).isDirectory() ? sammeln(path.join(ordner, e.name), vor + e.name + '/') : [vor + e.name]);

(async () => {
  const t0 = Date.now();
  fs.rmSync(site, { recursive: true, force: true });
  fs.mkdirSync(site, { recursive: true });
  fs.cpSync(path.join(root, 'web'), site, { recursive: true, filter: f => !path.basename(f).startsWith('.DS') });
  await esbuild.build({
    entryPoints: [path.join(root, 'src/game.js')], outfile: path.join(site, 'fpv.js'),
    bundle: true, format: 'iife', minify: !process.argv.includes('--lesbar'), target: ['es2022', 'safari17'],
    charset: 'utf8', legalComments: 'eof', nodePaths: [path.join(root, 'node_modules')], logLevel: 'warning'
  });
  // Gamepad am Mac auch in der Flugschule (web/school.js liest window.DriftPad): dasselbe Modul wie im Spiel als eigenes kleines Bündel
  await esbuild.build({
    entryPoints: [path.join(root, 'src/gamepad.js')], outfile: path.join(site, 'gamepad.js'), globalName: 'DriftPad',
    bundle: true, format: 'iife', minify: !process.argv.includes('--lesbar'), target: ['es2022', 'safari17'], charset: 'utf8', logLevel: 'warning'
  });
  // Nur Dateien, die das Spiel lesen kann. inhalt.json sagt dem Spiel, was da ist, ohne 404-Versuche.
  // --assets=<ordner> legt einen Zwischenstand darüber, ohne assets/ anzufassen.
  const ordner = [path.join(root, 'assets'), ...process.argv.filter(a => a.startsWith('--assets=')).map(a => a.slice(9))], herkunft = {};
  for (const o of ordner) for (const f of sammeln(o)) if (erlaubt.has(path.extname(f))) herkunft[f] = o;
  // Veraltete gepackte Bilder nie ausliefern. --iphone lässt die JPG-Zwillinge weg: das iPhone nimmt immer die gepackte Fassung.
  const pfad = f => path.join(herkunft[f], f), iphone = process.argv.includes('--iphone');
  for (const f of Object.keys(herkunft).filter(f => f.endsWith('.bin'))) {
    const jpg = f.replace(/bin$/, 'jpg');
    if (jpg in herkunft && !frisch(pfad(jpg), pfad(f))) { console.warn('veraltet, nicht übernommen: ' + f + ' (npm run astc)'); delete herkunft[f]; }
    else if (iphone && jpg in herkunft) delete herkunft[jpg];
  }
  // boden/nah.jpg gehört zum kleinen JPG-Ersatz. Die gepackte Mitte ist genauso scharf, das iPhone braucht das Nahbild nicht.
  if (iphone && 'boden/mitte.bin' in herkunft) delete herkunft['boden/nah.jpg'];
  const dateien = Object.keys(herkunft);
  const groessen = {};
  for (const f of dateien) {
    const ziel = path.join(site, 'assets', f);
    fs.mkdirSync(path.dirname(ziel), { recursive: true });
    // Große Modelle, Listen und gepackte Bilder gezippt ausliefern, wenn es mindestens 15 % spart. Das Spiel entpackt sie beim Laden (DecompressionStream, ab iOS 16.4)
    const roh = /\.(glb|json|bin)$/.test(f) && fs.statSync(pfad(f)).size > 2e5 && fs.readFileSync(pfad(f)), klein = roh && zlib.gzipSync(roh, { level: 9 });
    if (klein && klein.length < roh.length * .85) { fs.writeFileSync(ziel + '.gz', klein); groessen[f + '.gz'] = klein.length; continue; }
    fs.copyFileSync(path.join(herkunft[f], f), ziel, fs.constants.COPYFILE_FICLONE);
    groessen[f] = fs.statSync(ziel).size;
  }
  fs.mkdirSync(path.join(site, 'assets'), { recursive: true });
  fs.writeFileSync(path.join(site, 'assets/inhalt.json'), JSON.stringify(groessen));
  const mb = Object.values(groessen).reduce((a, b) => a + b, 0) / 1048576;
  console.log(`${zielName}/ fertig in ${Date.now() - t0} ms, fpv.js ${(fs.statSync(path.join(site, 'fpv.js')).size / 1048576).toFixed(2)} MB, assets ${dateien.length} Dateien ${mb.toFixed(1)} MB`);
  // Budget je Karte: eigene Ordner plus das, was sie von anderen mitbenutzt. Eine Karte lädt nur ihren Teil, darum gilt die Grenze von 80 MB je Karte
  const je = Object.entries(kartenRegeln()).map(([name, gehoert]) => [name, Object.entries(groessen).filter(([f]) => gehoert(f.replace(/\.gz$/, ''))).reduce((a, [, b]) => a + b, 0) / 1048576]);
  console.log('je Karte: ' + je.map(([n, m]) => `${n} ${m.toFixed(1)} MB`).join(', '));
  const zuGross = je.filter(([, m]) => m > 80);
  // Die Grenze gilt für das, was aufs iPhone geht (ohne JPG-Zwillinge). Andere Bauten (npm run build, build:mac) nur warnen wie vor dem Teufelsberg
  if (zuGross.length && iphone) { console.error('ABBRUCH: über dem Budget von 80 MB je Karte: ' + zuGross.map(([n]) => n).join(', ')); process.exit(1); }
  if (zuGross.length) console.warn('ACHTUNG: über dem iPhone-Budget von 80 MB je Karte (mit JPG-Zwillingen): ' + zuGross.map(([n]) => n).join(', '));
  const quelle = sammeln(path.join(root, 'assets/parcours')).reduce((a, f) => a + fs.statSync(path.join(root, 'assets/parcours', f)).size, 0) / 1048576;
  if (quelle > PARCOURS_QUELLE_MB) {
    const text = `assets/parcours ist ${quelle.toFixed(1)} MB groß, erlaubt sind ${PARCOURS_QUELLE_MB} MB`;
    if (iphone) { console.error('ABBRUCH: ' + text); process.exit(1); }
    console.warn('ACHTUNG: ' + text);
  }
})().catch(e => { console.error(e.message); process.exit(1); });
