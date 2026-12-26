// Prüft die automatische Schärfe (Klasse Aufloesung) ohne Browser an gedachten Geräten. node test/schaerfe.cjs
// Die Bildkosten bestehen aus einem festen Teil und einem, der mit der Pixelzahl wächst. Werte aus dem iPhone-Protokoll vom 19.12.2026.
const fs = require('fs'), path = require('path'), q = fs.readFileSync(path.join(__dirname, '../src/berlin.js'), 'utf8'), a = q.indexOf('class Aufloesung {');
const Aufloesung = new Function(q.slice(a, q.indexOf('\n}\n', a) + 3) + ';return Aufloesung')();
let saat = 7; const zufall = () => (saat = saat * 16807 % 2147483647) / 2147483647, fehler = [];
// faktor = Verlangsamung durch iOS oder die Szene. Schneller als 16,7 ms (60 Hz) geht es nie.
const kosten = (fest, pixel) => (s, faktor = 1) => Math.max(16.7, (fest + pixel * (s / .86) ** 2) * faktor);
// f(stufe, sekunden) -> Bildzeit in ms. ab = ab wann gemessen wird (Einschwingen zählt nicht)
function lauf(f, sekunden, { ab = 15, rauschen = .05, nur = () => true } = {}) {
  const m = new Aufloesung(), je = {}; let t = 0, bilder = 0, zeit = 0, wechsel = 0, letzte = .86;
  while (t < sekunden) { const d = f(m.stufe, t) * (1 + (zufall() - .5) * 2 * rauschen) + (zufall() < .01 ? 25 : 0); t += d / 1000; m.messen(d); if (t > ab && nur(t)) { bilder++; zeit += d; je[m.stufe.toFixed(2)] = (je[m.stufe.toFixed(2)] || 0) + d; if (m.stufe !== letzte) wechsel++; } letzte = m.stufe; }
  const anteil = g => Object.entries(je).filter(([k]) => g(+k)).reduce((s, [, v]) => s + v, 0) / zeit;
  return { fps: bilder / zeit * 1000, anteil, wechsel: wechsel / (zeit / 60000), ende: m.stufe, haupt: Object.entries(je).sort((x, y) => y[1] - x[1]).slice(0, 3).map(([k, v]) => `${k}: ${Math.round(v / zeit * 100)} %`).join(', ') };
}
function pruefe(name, r, gut, soll) { console.log(`${gut ? 'ok    ' : 'FEHLER'} ${name}\n          ${r.fps.toFixed(1)} FPS | ${r.haupt} | ${r.wechsel.toFixed(1)} Wechsel/min | Soll: ${soll}`); if (!gut) fehler.push(name); }
let r;
r = lauf(s => kosten(0, 48)(s), 300); pruefe('nur Pixel bremsen (48 ms)', r, r.fps > 40, 'über 40 FPS (ohne Absenken 20,8)');
r = lauf(s => kosten(20, 28)(s), 300); pruefe('halb fest, halb Pixel (48 ms)', r, r.fps > 27, 'über 27 FPS, Gewinn behalten (ohne Absenken 20,8)');
// iPhone 16 wie gemessen: 18 s nach jedem Start 22 ms, danach doppelt. Start alle 70 s.
const iphone = (s, t) => kosten(11.7, 10.3)(s, t % 70 < 18 ? 1 : 2);
r = lauf(iphone, 1400, { nur: t => t % 70 > 26 }); pruefe('iPhone, ab 8 s nach dem Einbruch', r, r.fps > 27, 'über 27 FPS (ohne Absenken 22,7)');
r = lauf(iphone, 1400, { nur: t => t % 70 < 18 && t % 70 > 8 }); pruefe('iPhone, schnelle Phase nach dem Start', r, r.fps > 52, 'über 52 FPS (ohne Absenken 45)');
// Kosten, gegen die weniger Pixel nicht helfen: Das Bild muss scharf bleiben
r = lauf(() => 33.3, 600, { rauschen: .02 }); pruefe('Stromsparmodus, fest 30 Bilder/s', r, r.anteil(s => s >= .8) > .9, 'über 90 % der Zeit scharf');
r = lauf(() => 22, 600); pruefe('fest 22 ms', r, r.anteil(s => s >= .8) > .9, 'über 90 % der Zeit scharf');
r = lauf(() => 44, 600); pruefe('fest 44 ms', r, r.anteil(s => s >= .8) > .9, 'über 90 % der Zeit scharf');
// Reserven nutzen und nach einer teuren Stelle wieder scharf werden
r = lauf(() => 12, 120, { ab: 60, rauschen: .02 }); pruefe('schnelles Gerät', r, r.ende === 1, 'volle Schärfe');
r = lauf((s, t) => t < 60 ? kosten(4, 40)(s) : kosten(4, 8)(s), 240, { ab: 150 }); pruefe('teure Stelle, danach günstig', r, r.anteil(s => s >= .95) > .7, 'wieder über 95 % Schärfe');
// Kein sichtbares Pumpen
r = lauf((s, t) => kosten(9, 13)(s, 1 + .15 * Math.sin(t / 3)), 600, { rauschen: .1 }); pruefe('schwankende Szene', r, r.wechsel < 14 && r.anteil(s => s >= .58) > .8 && r.fps > 52, 'unter 14 Wechsel je Minute, über 80 % der Zeit mindestens 58 % Schärfe, über 52 FPS');
console.log(fehler.length ? '\nFEHLER: ' + fehler.join(' | ') : '\nALLES OK'); process.exit(fehler.length ? 1 : 0);
