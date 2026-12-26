// Flugschule (web/school.js): Signal vom RC-N1 (5 Werte, ab dem ersten Tastendruck 6 mit Kennung 64) und vom PS5-Controller (6 Werte, 6. = Tastenbits seit dem Duell)
// wird angenommen, 4 Werte ebenso, mehr als 6 oder Unsinn nicht. Ohne Browser: die Signalklasse wird aus dem fertigen Bündel gelesen.
// Dazu die Signalklasse des Spiels (V8 in src/game.js, DJI-Abzug 25.12.): tasten = 6. Wert & 63, die Kennung 64 der RC-N1 fällt dort weg und bleibt in raw.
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
console.log(fehler ? 'FEHLER: ' + fehler : 'ALLES OK', '(' + ok + ' OK)'); process.exit(fehler ? 1 : 0);
