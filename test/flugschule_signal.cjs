// Flugschule (web/school.js): Signal vom RC-N1 (5 Werte, ab dem ersten Tastendruck 6 mit Kennung 64) und vom PS5-Controller (6 Werte, 6. = Tastenbits seit dem Duell)
// wird angenommen, 4 Werte ebenso, mehr als 6 oder Unsinn nicht. Ohne Browser: die Signalklasse wird aus dem fertigen Bündel gelesen.
// Dazu die Signalklasse des Spiels (V8 in src/game.js, DJI-Abzug 25.12.): tasten = 6. Wert & 63, die Kennung 64 der RC-N1 fällt dort weg und bleibt in raw.
// Am Mac: zl() mit Gamepad über window.DriftPad (site/gamepad.js aus src/gamepad.js): Vorrang vor /input, Name für die Anzeige, in der App unverändert.
// Aufruf: node test/flugschule_signal.cjs
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'web', 'school.js'), 'utf8');
const i = src.indexOf('Qa=class{'); if (i < 0) { console.log('FEHLER Signalklasse Qa in web/school.js nicht gefunden'); process.exit(1); }
let d = 0, j = src.indexOf('{', i);
for (let k = j; k < src.length; k++) { if (src[k] === '{') d++; else if (src[k] === '}') { d--; if (!d) { j = k + 1; break; } } }
const Qa = eval('(' + src.slice(i + 3, j) + ')');
let t = 0, ok = 0, fehler = 0; const verloren = [];
const q = new Qa(() => verloren.push(t), () => t);
const pruefe = (name, werte, soll) => {
  t += 16; q.receive(werte, 60); const da = q.ready();
  if (da === soll) { ok++; console.log('OK ' + name); } else { fehler++; console.log('FEHLER ' + name + ': Signal ' + (da ? 'da' : 'weg') + ', erwartet ' + (soll ? 'da' : 'weg')); }
};
pruefe('RC-N1, 5 Werte', [1024, 1024, 1024, 1024, 1024], true);
pruefe('PS5-Controller, 6 Werte ohne Taste', [1024, 1024, 1024, 1024, 1024, 0], true);
pruefe('PS5-Controller, 6 Werte mit R1', [1024, 1300, 1024, 1024, 1024, 1], true);
pruefe('RC-N1 mit gedrückter hinterer Taste, 6 Werte (65)', [1024, 1024, 1024, 1024, 1024, 65], true);
pruefe('RC-N1 nach dem Loslassen, 6 Werte (64)', [1024, 1024, 1024, 1024, 1024, 64], true);
pruefe('4 Werte', [1024, 1024, 1024, 1024], true);
pruefe('7 Werte gelten als kaputt', [1024, 1024, 1024, 1024, 1024, 0, 0], false);
pruefe('wieder 5 Werte', [1024, 1024, 1024, 1024, 1024], true);
pruefe('Wert außerhalb 250–1800 gilt als kaputt', [100, 1024, 1024, 1024, 1024, 0], false);
const achse = (q.receive([1300, 1024, 1024, 1024, 1024, 1], 60), q.axes.some(a => Math.abs(a) > 0.3));
if (achse) { ok++; console.log('OK Achse mit 6 Werten ausgewertet'); } else { fehler++; console.log('FEHLER Achse mit 6 Werten nicht ausgewertet'); }

// ---------- Spiel: V8 aus src/game.js, von der Zeile „  V8 = class {“ bis zur nächsten Zeile „  };“ (zeilenweise, Klammern in Kommentaren stören nicht).
// Die Stick-Belegung (src/belegung.js) ist hier eine Attrappe: geprüft werden Signal und Tasten, die Achsen prüft test/belegung.cjs
const spiel = fs.readFileSync(path.join(__dirname, '..', 'src', 'game.js'), 'utf8').split('\n');
const von = spiel.findIndex(z => z.startsWith('  V8 = class {')), bis = von < 0 ? -1 : spiel.findIndex((z, k) => k > von && z === '  };');
if (von < 0 || bis < 0) { console.log('FEHLER Signalklasse V8 in src/game.js nicht gefunden'); process.exit(1); }
const klasse = spiel.slice(von, bis + 1).join('\n').replace(/^\s*V8 = /, '').replace(/;\s*$/, '');
const V8 = new Function('Belegung', 'return (' + klasse + ');')({ STANDARD: null, zuordnen: (phys, belegung, axes) => phys.forEach((p, n) => { axes[n] = p; }) });
let uhr = 0; const v8 = new V8(() => {}, () => uhr);
const tasten = (name, werte, soll) => {
  uhr += 16; v8.receive(werte, 60);
  const ist = { da: v8.ready(), tasten: v8.tasten, werte: v8.raw?.length ?? 0, sechster: v8.raw?.[5] ?? null };
  const gut = Object.entries(soll).every(([k, w]) => ist[k] === w);
  if (gut) { ok++; console.log('OK Spiel: ' + name); } else { fehler++; console.log('FEHLER Spiel: ' + name + ': ' + JSON.stringify(ist) + ', erwartet ' + JSON.stringify(soll)); }
};
tasten('RC-N1 ohne Tastendruck, 5 Werte → keine Tasten', [1024, 1024, 1024, 1024, 1024], { da: true, tasten: 0, werte: 5, sechster: null });
tasten('RC-N1, hintere Taste gedrückt (65) → Abzug, Kennung bleibt in raw', [1024, 1024, 1024, 1024, 1024, 65], { da: true, tasten: 1, werte: 6, sechster: 65 });
tasten('RC-N1, losgelassen (64) → kein Abzug, weiter 6 Werte', [1024, 1024, 1024, 1024, 1024, 64], { da: true, tasten: 0, werte: 6, sechster: 64 });
tasten('PS5-Controller, R1 (1) → Abzug', [1024, 1024, 1024, 1024, 1024, 1], { da: true, tasten: 1, sechster: 1 });
tasten('PS5-Controller, alle Tasten (63) → Bits unverändert', [1024, 1024, 1024, 1024, 1024, 63], { da: true, tasten: 63 });
tasten('PS5-Controller, keine Taste (0)', [1024, 1024, 1024, 1024, 1024, 0], { da: true, tasten: 0, werte: 6 });
tasten('wieder 5 Werte → keine Tasten', [1024, 1024, 1024, 1024, 1024], { da: true, tasten: 0, werte: 5 });
// ---------- Mac: zl() aus web/school.js, ausgeschnitten wie Qa, mit nachgestelltem DriftPad und EventSource
const zv = src.indexOf('function zl('); let zt = 0, zb = src.indexOf('{', zv);
if (zv < 0) { console.log('FEHLER zl in web/school.js nicht gefunden'); process.exit(1); }
for (let k = zb; k < src.length; k++) { if (src[k] === '{') zt++; else if (src[k] === '}') { zt--; if (!zt) { zb = k + 1; break; } } }
const ja = (name, gut, ist) => { if (gut) { ok++; console.log('OK Mac: ' + name); } else { fehler++; console.log('FEHLER Mac: ' + name + ': ' + JSON.stringify(ist)); } };
const zlMit = fenster => {
  const quellen = [], ES = class { constructor(u) { this.url = u; quellen.push(this); } }, weg = [];
  const doc = { body: { classList: { toggle() {} } }, getElementById: () => null };
  const zl = new Function('window', 'document', 'EventSource', 'Kh', 'Qa', 'return (' + src.slice(zv, zb) + ');')(fenster, doc, ES, false, Qa);
  return { s: zl(() => weg.push(1)), quellen, weg, fenster };
};
let padDa = false, pOpt = null;
const m = zlMit({ DriftPad: { starten: o => { pOpt = o; return { verbunden: () => padDa }; } } }), es = m.quellen[0], sse = d => es.onmessage({ data: JSON.stringify(d) });
const rc5 = [1024, 1300, 1024, 1024, 1024];
ja('Gamepad-Abfrage gestartet, EventSource auf ./input', !!pOpt && es?.url === './input', { pOpt: !!pOpt, url: es?.url });
sse([rc5, 60]); const r1 = m.s.ready(); sse(null); const r2 = m.s.ready();
ja('ohne Gamepad wie bisher: RC-N1 gilt, null löscht (Pause)', r1 && !r2 && m.weg.length === 1, { r1, r2, weg: m.weg.length });
padDa = true; pOpt.status('PS5-Controller \u00b7 verbunden'); pOpt.signal([1024, 1024, 1024, 1024, 1024, 0], 60); sse(null); es.onerror(); sse([rc5, 60]);
ja('mit Gamepad: frei, Name PS5-Controller; null, Fehler und RC-N1-Werte von /input ändern nichts', m.s.ready() && m.s.name === 'PS5-Controller' && m.weg.length === 1 && m.s.raw?.length === 6,
  { da: m.s.ready(), name: m.s.name, weg: m.weg.length, raw: m.s.raw });
padDa = false; pOpt.status(''); pOpt.signal(null, 0); const r3 = m.s.ready(); sse([rc5, 60]);
ja('Gamepad getrennt: einmal Pause, Name leer, danach gilt wieder die RC-N1', !r3 && m.weg.length === 2 && m.s.name === '' && m.s.ready(), { r3, weg: m.weg.length, name: m.s.name });
const ohne = zlMit({}); ohne.quellen[0].onmessage({ data: JSON.stringify([rc5, 60]) });
ja('ohne gamepad.js (Seite direkt aus web/): wie bisher nur /input', ohne.s.ready() && ohne.quellen.length === 1, { quellen: ohne.quellen.length });
let gestartet = 0; const app = zlMit({ driftApp: true, DriftPad: { starten: () => { gestartet++; return { verbunden: () => true }; } } });
ja('in der App: keine Abfrage im Browser, kein EventSource, driftSignal wie bisher', !gestartet && !app.quellen.length && typeof app.fenster.driftSignal === 'function', { gestartet, quellen: app.quellen.length });
console.log(fehler ? 'FEHLER: ' + fehler : 'ALLES OK', '(' + ok + ' OK)'); process.exit(fehler ? 1 : 0);
