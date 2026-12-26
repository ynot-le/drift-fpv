// Lädt die Flugphysik ohne Browser: alt = Ausschnitt aus git (alt_physik.js), neu = derselbe Ausschnitt aus src/game.js mit dem Drohnenblatt.
// Dazu der Lehrer (src/vorschau.js) alt und neu und ein Autopilot für Messflüge im Acro-Modus. Für test/drohnen.cjs.
const fs = require('fs'), path = require('path'), esbuild = require('esbuild'), THREE = require('three');
const wurzel = path.join(__dirname, '../..');

const modul = (code, namen, werte) => new Function(...namen, code)(...werte);
// ESM-Datei (ohne Abhängigkeiten außer ./drohnen.js) als CommonJS laden
function esm(datei, alsText) {
  const out = esbuild.buildSync({ ...(alsText ? { stdin: { contents: alsText, resolveDir: path.join(wurzel, 'src'), sourcefile: datei } } : { entryPoints: [datei] }), bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error', external: ['three'] });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, n => n === 'three' ? THREE : require(n)); return m.exports;
}
const blatt = () => esm(path.join(wurzel, 'src/drohnen.js'));
// Drohnenblatt vor „Sanft landen“ (abprallen wie vorher, ohne landen und amBoden): Vergleich für Schalter aus und Abprallen der Whoops
const blattAlt = () => esm(path.join(__dirname, 'alt_drohnen.js'));

// Bereich der Flugphysik in game.js: von "var m8 = Math.PI / 180," bis vor "var S4 = 4," und die Welt von "var W7 = " bis vor "var b4 = {"
function ausschnitt(text) {
  const z = text.split('\n'), suche = s => { const i = z.findIndex(l => l.startsWith(s)); if (i < 0) throw Error('Marke fehlt in game.js: ' + s); return i; };
  return [...z.slice(suche('var m8 = Math.PI / 180,'), suche('var S4 = 4,')), ...z.slice(suche('var W7 = '), suche('var b4 = {'))].join('\n');
}
const ENDE = '\nreturn { v8, R3, pe, n4, C7, w8, I3, ue };';
function alt() {
  return modul(fs.readFileSync(path.join(__dirname, 'alt_physik.js'), 'utf8') + ENDE, ['F', 'E2', 'h2', 'X2'], [THREE.Vector3, THREE.Quaternion, THREE.Matrix4, THREE.Euler]);
}
function neu() {
  const B = blatt(), code = ausschnitt(fs.readFileSync(path.join(wurzel, 'src/game.js'), 'utf8'));
  return { ...modul(code + ENDE, ['F', 'E2', 'h2', 'X2', 'DROHNEN', 'D5', 'L1'], [THREE.Vector3, THREE.Quaternion, THREE.Matrix4, THREE.Euler, B.DROHNEN, B.blatt, { radius: B.DROHNEN.acro.radius }]), blatt: B };
}
const vorschauAlt = () => esm(path.join(__dirname, 'alt_vorschau.js'));
const vorschauNeu = () => esm(path.join(wurzel, 'src/vorschau.js'));

// Einstellungen wie im Spiel (game.js de, dazu Profil)
const EINSTELLUNGEN = { rate: 600, center: 110, expo: .45, yaw: 440, angle: 30, fov: 116, power: 100, wind: 0, volume: 22, resolution: 90, throttle: 'spring', hud: true, shadow: true, gimbal: -6 };

// Autopilot für Messflüge: gewünschte Lage (Quaternion) → Hebel über die Umkehrung der Ratenkurve ue
function pilot(P, cfg) {
  const { ue } = P, umkehr = (rate, mitte, max) => { let a = -1, b = 1; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (ue(m, mitte, max, cfg.expo) < rate) a = m; else b = m; } return (a + b) / 2; };
  const qe = new THREE.Quaternion(), ax = new THREE.Vector3();
  return (d, soll, gas, k = 8, gier = 0) => {
    qe.copy(d.q).invert().multiply(soll); if (qe.w < 0) { qe.x = -qe.x; qe.y = -qe.y; qe.z = -qe.z; qe.w = -qe.w; }
    const s = Math.sqrt(Math.max(0, 1 - qe.w * qe.w)), winkel = 2 * Math.acos(Math.min(1, qe.w)); ax.set(qe.x, qe.y, qe.z); if (s > 1e-9) ax.multiplyScalar(winkel / s); else ax.set(0, 0, 0);
    const r = ax.multiplyScalar(k), grenze = 12; r.x = Math.max(-grenze, Math.min(grenze, r.x)); r.y = Math.max(-grenze, Math.min(grenze, r.y + gier)); r.z = Math.max(-grenze, Math.min(grenze, r.z));
    // target = (−ue(nick), −ue(gier), −ue(roll)) in rad/s
    return [umkehr(-r.y, cfg.center * .88, cfg.yaw), gas, umkehr(-r.z, cfg.center, cfg.rate), umkehr(-r.x, cfg.center, cfg.rate)];
  };
}
const modelle = () => esm(path.join(wurzel, 'src/drohne3d.js'));
module.exports = { alt, neu, blatt, blattAlt, vorschauAlt, vorschauNeu, modelle, EINSTELLUNGEN, pilot, THREE };
