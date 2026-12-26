// App-Symbol rendern: node tools/logo/bauen.cjs [zielordner]   (braucht Google Chrome, sonst nichts)
// Ergebnis: AppIcon.appiconset mit heller, dunkler und einfärbbarer Fassung, je 1024 x 1024 ohne Alphakanal
const fs = require('fs'), path = require('path'), es = require('esbuild'), { chromium } = require('playwright-core'), { PNG } = require('pngjs');
const ziel = path.resolve(process.argv[2] ?? path.join(__dirname, '../../ios/Assets.xcassets')), satz = path.join(ziel, 'AppIcon.appiconset');
const arten = { hell: {}, dunkel: { grund: 'dunkel' }, getoent: { grund: '#000000', grau: 1 } };
const eintrag = (filename, value) => ({ ...(value && { appearances: [{ appearance: 'luminosity', value }] }), filename, idiom: 'universal', platform: 'ios', size: '1024x1024' });
(async () => {
  const js = es.buildSync({ entryPoints: [path.join(__dirname, 'szene.js')], bundle: true, write: false, format: 'iife' }).outputFiles[0].text;
  const b = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--ignore-gpu-blocklist'] });
  try {
    const p = await b.newPage(); p.on('pageerror', e => { throw e }); await p.setContent('<body></body>'); await p.addScriptTag({ content: js });
    fs.mkdirSync(satz, { recursive: true });
    for (const [name, o] of Object.entries(arten)) {
      const bild = PNG.sync.read(Buffer.from((await p.evaluate(o => window.bild(o), o)).split(',')[1], 'base64'));
      fs.writeFileSync(path.join(satz, `AppIcon-${name}.png`), PNG.sync.write(bild, { colorType: 2 }));
    }
  } finally { await b.close() }
  const info = { author: 'xcode', version: 1 }, json = (f, d) => fs.writeFileSync(f, JSON.stringify(d, null, 2) + '\n');
  json(path.join(ziel, 'Contents.json'), { info });
  json(path.join(satz, 'Contents.json'), { images: [eintrag('AppIcon-hell.png'), eintrag('AppIcon-dunkel.png', 'dark'), eintrag('AppIcon-getoent.png', 'tinted')], info });
  console.log('fertig:', satz);
})();
