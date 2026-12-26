// PS5-Controller und andere Gamepads am Mac (src/gamepad.js, Wunsch vom 26.12.), ohne Browser.
// Teil 1: Umrechnung und Tasten-Bits mit denselben Fällen wie test/gamepad.swift (ios/GamepadWerte.swift), dazu Totzone, Standardbelegung, Namen, Auswahl.
// Teil 2: Abfrage in einer nachgestellten Umgebung (Uhr, Sichtbarkeit, Ereignisse): 60 Hz, Status, Trennen und Wechsel melden einmal null, verdeckt keine Werte.
// Teil 3: Eingang des Spiels (Ne und V8 zeilenweise aus src/game.js wie in test/flugschule_signal.cjs) mit nachgestelltem EventSource: ohne Gamepad wie bisher,
//   mit Gamepad löschen und überschreiben die Nachrichten von /input (RC-N1-Werte, null, Fehler) nichts, Trennen pausiert einmal, danach gilt wieder /input;
//   Startsperre, Signalverlust und Abzug wie mit dem Gamepad in der App; in der App (driftApp) startet die Abfrage nicht.
// Mit --swift zusätzlich wert() gegen ios/GamepadWerte.swift für rund 10 000 Ausschläge, Wert für Wert gleich (braucht swiftc).
// Aufruf: node test/gamepad_web.cjs [--swift]
const fs = require('fs'), os = require('os'), path = require('path'), { execFileSync } = require('child_process'), esbuild = require('esbuild');
const wurzel = path.join(__dirname, '..');
let schlecht = 0, gut = 0;
const pruefe = (n, ok, d = '') => { if (ok) gut++; else schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, ok ? '' : typeof d === 'string' ? d : JSON.stringify(d)); };
const gleich = (n, ist, soll) => pruefe(n, JSON.stringify(ist) === JSON.stringify(soll), { ist, soll });
function esm(datei) {
  const out = esbuild.buildSync({ entryPoints: [datei], bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error' });
  const m = { exports: {} }; new Function('module', 'exports', 'require', out.outputFiles[0].text)(m, m.exports, require); return m.exports;
}
const G = esm(path.join(wurzel, 'src/gamepad.js')), Belegung = esm(path.join(wurzel, 'src/belegung.js'));
const { wert, probe, tasten } = G;
// Achse im Spiel wie V8 in src/game.js und achse() in test/gamepad.swift
const achse = w => { const s = w - 1024; return (s < 0 ? -1 : 1) * Math.min(1, Math.max(0, Math.abs(s) - 10) / 650); };
const bits = b => tasten(!!(b & 1), !!(b & 2), !!(b & 4), !!(b & 8), !!(b & 16), !!(b & 32));
// Gamepad mit Standardbelegung wie in Chrome: 4 Achsen (unten = +1), 17 Tasten { pressed, value }
const DUALSENSE = 'DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)', XBOX = 'Xbox Wireless Controller (STANDARD GAMEPAD Vendor: 045e Product: 0b13)';
function pad({ achsen = [0, 0, 0, 0], gedrueckt = {}, id = DUALSENSE, index = 0, mapping = 'standard' } = {}) {
  const buttons = Array.from({ length: 17 }, (_, i) => { const v = gedrueckt[i] ?? 0; return { pressed: v > 0, touched: v > 0, value: v }; });
  return { id, index, mapping, connected: true, timestamp: 0, axes: achsen.slice(), buttons };
}

// ---------- Teil 1: Umrechnung wie ios/GamepadWerte.swift (Fälle aus test/gamepad.swift) ----------
gleich('Mitte, keine Taste', probe(0, 0, 0, 0, 0, 0), [1024, 1024, 1024, 1024, 1024, 0]);
gleich('Vollausschlag', [wert(1), wert(-1)], [1684, 364]);
// wert() selbst hat keine Totzone (die hat werte() je Stick davor, Fälle weiter unten)
gleich('kleiner Ausschlag kommt an', [wert(0.01), wert(-0.01)], [1031, 1017]);
gleich('halber Weg', [wert(0.5), wert(-0.5)], [1354, 694]);
gleich('über 1 und kaputte Werte', [wert(1.3), wert(-7), wert(NaN), wert(Infinity)], [1684, 364, 1024, 1024]);
gleich('Reihenfolge Mode 2', probe(0.5, 1, -1, 0.3, 0, 0), [1354, 1684, 364, 1222, 1024, 0]);
gleich('Kamerarad begrenzt', [probe(0, 0, 0, 0, 2, 0)[4], probe(0, 0, 0, 0, -0.5, 0)[4], probe(0, 0, 0, 0, NaN, 0)[4]], [1684, 694, 1024]);
gleich('Tasten einzeln: R1 1, L1 2, Kreuz 4, Kreis 8, Viereck 16, Dreieck 32', [0, 1, 2, 3, 4, 5].map(i => tasten(i === 0, i === 1, i === 2, i === 3, i === 4, i === 5)), [1, 2, 4, 8, 16, 32]);
gleich('Tasten kombiniert: keine, R1+Kreuz, L1+Dreieck, Kreis+Viereck, R1+L1, alle', [
  tasten(false, false, false, false, false, false), tasten(true, false, true, false, false, false), tasten(false, true, false, false, false, true),
  tasten(false, false, false, true, true, false), tasten(true, true, false, false, false, false), tasten(true, true, true, true, true, true)], [0, 5, 34, 24, 3, 63]);
gleich('alle 64 Kombinationen ergeben je ihren eigenen Wert', Array.from({ length: 64 }, (_, i) => bits(i)), Array.from({ length: 64 }, (_, i) => i));
{
  const stellungen = [[0, 0, 0, 0, 0], [0.5, 1, -1, 0.3, 0], [-1, 1, 1, -1, 1], [0.01, -0.01, 0.37, -0.73, -0.5], [NaN, 2, -7, Infinity, 0.2]];
  let ab = 0;
  for (const s of stellungen) { const ohne = s.map(wert); for (let t = 0; t < 64; t++) { const p = probe(...s, bits(t)); if (JSON.stringify(p.slice(0, 5)) !== JSON.stringify(ohne) || p.length !== 6 || p[5] !== t) ab++; } }
  gleich(`erste 5 Werte bei ${stellungen.length} Stellungen × 64 Tastenwerten unverändert, 6. Wert = Tasten`, [ab], [0]);
}
const voll = probe(-1, 1, 1, -1, 1, 63);
gleich('im Spiel: Vollausschlag = ±1', voll.slice(0, 4).map(achse), [-1, 1, 1, -1]);
gleich('im Spiel: 6 Werte, Sticks und Kamerarad gültig, Tasten 0 … 63', [voll.length, voll.slice(0, 5).every(w => w >= 250 && w <= 1800) ? 1 : 0, voll[5] >= 0 && voll[5] <= 63 ? 1 : 0], [6, 1, 1]);

// ---------- Teil 1b: Totzone, Standardbelegung, Namen, Auswahl ----------
{
  // Ruhender Stick: 4000 feste Zufallspunkte in der Totzone (auch genau auf dem Rand) → beide Achsen genau 1024, auf beiden Sticks
  let saat = 20261226; const zufall = () => ((saat = (saat * 1103515245 + 12345) % 2147483648) / 2147483648);
  let ab = 0;
  for (let i = 0; i < 4000; i++) {
    const r = G.TOTZONE * (i % 10 === 0 ? 1 : Math.sqrt(zufall())), a = zufall() * 2 * Math.PI, x = r * Math.cos(a), y = r * Math.sin(a), w = G.werte(pad({ achsen: [x, y, y, x] }));
    if (w.slice(0, 4).some(v => v !== 1024)) ab++;
  }
  gleich(`Totzone ${G.TOTZONE}: ruhender Stick (4000 Punkte bis zum Rand, auch Mitte 128 = 0,0039) liefert genau 1024`, [ab, G.werte(pad({ achsen: [0.0039, 0.0039, -0.0039, 0.0118] })).slice(0, 4)], [0, [1024, 1024, 1024, 1024]]);
  const quer = v => G.werte(pad({ achsen: [v, 0, 0, 0] }))[0];
  gleich('knapp außerhalb der Totzone kommt ein kleiner Ausschlag an, umskaliert: 0,11 → 1031, 0,2 → 1097, 0,55 → 1354', [quer(0.11), quer(0.2), quer(0.55), quer(-0.55)], [1024 + Math.round(660 * 0.01 / 0.9), 1024 + Math.round(660 * 0.1 / 0.9), 1354, 694]);
  const reihe = Array.from({ length: 201 }, (_, i) => quer(i / 200));
  pruefe('Ausschlag steigt stetig von 1024 bis 1684 (201 Stellungen)', reihe.every((v, i) => !i || v >= reihe[i - 1]) && reihe[0] === 1024 && reihe.at(-1) === 1684, reihe.filter((_, i) => i % 20 === 0));
  // Vollausschlag je Richtung, y umgedreht (Gamepad-API: unten = +1, Spiel: oben = +1). Mode 2: links hoch = Schub, rechts hoch = Nicken vorwärts
  gleich('Vollausschlag je Richtung: links ←, links ↑ (Gas), rechts →, rechts ↓, links ↓',
    [G.werte(pad({ achsen: [-1, 0, 0, 0] }))[0], G.werte(pad({ achsen: [0, -1, 0, 0] }))[1], G.werte(pad({ achsen: [0, 0, 1, 0] }))[2], G.werte(pad({ achsen: [0, 0, 0, 1] }))[3], G.werte(pad({ achsen: [0, 1, 0, 0] }))[1]],
    [364, 1684, 1684, 364, 364]);
  const diag = G.werte(pad({ achsen: [1, 1, -0.98, -0.98] }));
  gleich('Ecken gesättigt: (1, 1) wird Betrag 1 in derselben Richtung (je Achse 0,707), auch (−0,98, −0,98)', diag.slice(0, 4), [1491, 557, 557, 1491]);
  gleich('Achsen jenseits von 1 und kaputte Achsen: gekappt bzw. Mitte', G.werte(pad({ achsen: [1.4, NaN, -3, 0] })).slice(0, 4), [1684, 1024, 364, 1024]);
  // Kamerarad aus R2 (7), L2 (6), Steuerkreuz hoch (12) und runter (13)
  const blick = g => G.werte(pad({ gedrueckt: g }))[4];
  gleich('Kamerarad: R2 voll, L2 voll, R2 halb − L2 viertel, Steuerkreuz hoch, runter, R2 + hoch begrenzt, L2 + hoch = Mitte',
    [blick({ 7: 1 }), blick({ 6: 1 }), blick({ 7: 0.5, 6: 0.25 }), blick({ 12: 1 }), blick({ 13: 1 }), blick({ 7: 1, 12: 1 }), blick({ 6: 1, 12: 1 })], [1684, 364, 1189, 1684, 364, 1684, 1024]);
  // Tasten der Standardbelegung: 5 R1, 4 L1, 0 Kreuz, 1 Kreis, 2 Viereck, 3 Dreieck; die übrigen (L2/R2, Create, Options, L3/R3, Steuerkreuz, PS) setzen kein Bit
  const knopf = i => G.werte(pad({ gedrueckt: { [i]: 1 } }))[5];
  gleich('Tasten am Gamepad: R1 1, L1 2, Kreuz 4, Kreis 8, Viereck 16, Dreieck 32', [5, 4, 0, 1, 2, 3].map(knopf), [1, 2, 4, 8, 16, 32]);
  gleich('übrige Tasten setzen kein Bit, alle zusammen 63 (nie 64, die Kennung der RC-N1)', [[6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16].map(knopf), G.werte(pad({ gedrueckt: Object.fromEntries(Array.from({ length: 17 }, (_, i) => [i, 1])) }))[5]], [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], 63]);
  const knapp = G.werte({ id: 'Pad (STANDARD GAMEPAD Vendor: 1234 Product: 0001)', index: 0, mapping: '', connected: true, axes: [0.5, -0.5], buttons: [{ pressed: true, value: 1 }] });
  gleich('Gamepad mit weniger Achsen und Tasten: fehlende gelten als in Ruhe, immer 6 Werte', knapp, [1024 + Math.round(660 * (Math.SQRT1_2 - 0.1) / 0.9 * Math.SQRT1_2), 1024 + Math.round(660 * (Math.SQRT1_2 - 0.1) / 0.9 * Math.SQRT1_2), 1024, 1024, 1024, 4]);
  // Totzone nur bei rohen Quellen (HID); über GameController (Chrome ab 159, Safari) wie in der App unverändert: 0,05 → 1057 und 0,3 → 1222 statt 1024 und 1171
  const GC = 'DualSense Wireless Controller (STANDARD GAMEPAD)', SAFARI = 'DualSense Wireless Controller Extended Gamepad';
  const quelle = id => G.werte(pad({ id, achsen: [0.05, 0, 0.3, 0] })).slice(0, 4);
  gleich('Totzone nur roh (Chrome über HID, Firefox, XInput), über GameController (Chrome, Safari) Werte wie in der App',
    [GC, SAFARI, DUALSENSE, '54c-ce6-DualSense Wireless Controller', 'Xbox 360 Controller (XInput STANDARD GAMEPAD)'].map(quelle),
    [[1057, 1024, 1222, 1024], [1057, 1024, 1222, 1024], [1024, 1024, 1171, 1024], [1024, 1024, 1171, 1024], [1024, 1024, 1171, 1024]]);
  gleich('über GameController: Ecke wie in der App voll (1684), nicht auf den Kreis gekappt', G.werte(pad({ id: GC, achsen: [1, -1, 0, 0] })).slice(0, 2), [1684, 1684]);
  // Namen aus gamepad.id
  const namen = [DUALSENSE, 'DualSense Edge Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0df2)', 'Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 05c4)',
    'Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 09cc)', XBOX, '045e-02ea-Microsoft Xbox One S Controller', 'Xbox 360 Controller (XInput STANDARD GAMEPAD)',
    '054c-0ce6-DualSense Wireless Controller', 'DualSense Wireless Controller', 'PLAYSTATION(R)3 Controller (STANDARD GAMEPAD Vendor: 054c Product: 0268)',
    '8BitDo Pro 2 (STANDARD GAMEPAD Vendor: 2dc8 Product: 6006)', '', undefined,
    'DualSense Wireless Controller (STANDARD GAMEPAD)', 'DUALSHOCK 4 Wireless Controller (STANDARD GAMEPAD)', 'Xbox Wireless Controller (STANDARD GAMEPAD)',
    'DualSense Wireless Controller Extended Gamepad', '54c-ce6-DualSense Wireless Controller', 'Unknown (STANDARD GAMEPAD)'];
  gleich('Namen: PS5 (0ce6, Edge 0df2), PS4 (05c4, 09cc), Xbox (045e oder Name), Firefox-, Safari- und GameController-Form, sonst Gamepad', namen.map(G.name),
    ['PS5-Controller', 'PS5-Controller', 'PS4-Controller', 'PS4-Controller', 'Xbox-Controller', 'Xbox-Controller', 'Xbox-Controller', 'PS5-Controller', 'PS5-Controller', 'Gamepad', 'Gamepad', 'Gamepad', 'Gamepad',
     'PS5-Controller', 'PS4-Controller', 'Xbox-Controller', 'PS5-Controller', 'PS5-Controller', 'Gamepad']);
  // Auswahl: nur mit Standardbelegung (ein FPV-Sender als Joystick nie, auch nicht als bisheriges), bisheriges behalten, sonst das erste; leere und getrennte zählen nicht
  const a = pad({ index: 0, mapping: '', id: 'roh' }), b = pad({ index: 1, id: XBOX }), c = pad({ index: 2 }), weg = { ...pad({ index: 3 }), connected: false };
  gleich('Auswahl: erstes mit Standardbelegung, bisheriges bleibt (auch als neues Objekt), ohne Standardbelegung keins, leer und getrennt zählen nicht',
    [G.waehlen([null, a, b, c])?.index, G.waehlen([a, b, c], { ...c })?.index, G.waehlen([a, b], c)?.index, G.waehlen([a]), G.waehlen([a], a), G.waehlen([null, weg]), G.waehlen(null)], [1, 2, 1, null, null, null, null]);
}

// ---------- Teil 2: Abfrage in einer nachgestellten Umgebung ----------
// Chrome liefert bei jeder Abfrage neue Objekte; Uhr, Ereignisse und Sichtbarkeit von Hand
function umgebung({ mitApi = true } = {}) {
  const u = { pads: [null, null, null, null], hidden: false, timer: new Map(), nr: 0, abfragen: 0, horcher: {}, docHorcher: {} };
  const an = h => (t, f) => (h[t] ??= new Set()).add(f), ab = h => (t, f) => h[t]?.delete(f);
  if (mitApi) u.navigator = { getGamepads: () => { u.abfragen++; return u.pads.map(p => p && structuredClone(p)); } }; else u.navigator = {};
  u.document = { get hidden() { return u.hidden; }, addEventListener: an(u.docHorcher), removeEventListener: ab(u.docHorcher) };
  u.addEventListener = an(u.horcher); u.removeEventListener = ab(u.horcher);
  u.setInterval = (f, ms) => { u.timer.set(++u.nr, { f, ms }); return u.nr; }; u.clearInterval = id => u.timer.delete(id);
  u.ticken = (k = 1) => { for (let i = 0; i < k; i++) for (const { f } of [...u.timer.values()]) f(); };
  u.feuern = (t, e) => [...(u.horcher[t] ?? [])].forEach(f => f(e));
  u.sichtbarkeit = h => { u.hidden = h; [...(u.docHorcher.visibilitychange ?? [])].forEach(f => f()); };
  u.anzahl = h => Object.values(h).reduce((s, x) => s + x.size, 0);
  return u;
}
{
  const u = umgebung(), sig = [], stat = [];
  const g = G.starten({ signal: (w, hz) => sig.push([w, hz]), status: t => stat.push(t), umgebung: u });
  const takt = [...u.timer.values()].map(t => +(1000 / t.ms).toFixed(1));
  u.ticken(30);
  gleich('ohne Gamepad: eine Abfrage mit 60 Hz läuft, kein Signal, kein Status, nicht verbunden', [takt, sig.length, stat.length, g.verbunden(), u.abfragen], [[60], 0, 0, false, 31]);
  // Chrome meldet ein Gamepad erst nach einem Tastendruck, dann mit Ereignis: sofort Status und Werte, danach je Takt ein Wert mit 60 Hz
  u.pads[0] = pad({ achsen: [0, -1, 0, 0] }); u.feuern('gamepadconnected', { gamepad: { index: 0 } });
  gleich('verbunden (Ereignis): Status „PS5-Controller · verbunden“, sofort Werte mit 60 Hz, links hoch = 1684', [stat, sig, g.verbunden()], [['PS5-Controller · verbunden'], [[[1024, 1684, 1024, 1024, 1024, 0], 60]], true]);
  sig.length = 0; u.ticken(60); u.pads[0].buttons[5] = { pressed: true, touched: true, value: 1 }; u.pads[0].axes[2] = 1; u.ticken(1);
  gleich('60 Takte → 60 Werte, danach R1 und rechts → im nächsten Takt', [sig.length, sig.at(-1)], [61, [[1024, 1684, 1684, 1024, 1024, 1], 60]]);
  // Verdeckt: keine Abfrage, keine Werte (auch nicht über Ereignisse), wieder sichtbar: sofort weiter
  sig.length = 0; const vorher = u.abfragen; u.sichtbarkeit(true); u.ticken(20); u.feuern('gamepadconnected', { gamepad: { index: 0 } });
  const verdeckt = [u.timer.size, sig.length, u.abfragen - vorher];
  u.sichtbarkeit(false); const wieder = [u.timer.size, sig.length];
  gleich('document.hidden: Abfrage steht (0 Uhren, 0 Werte, 0 Abfragen), sichtbar: Uhr läuft, sofort ein Wert', [verdeckt, wieder, stat.length], [[0, 0, 0], [1, 1], 1]);
  // Zweites Gamepad dazu: das bisherige bleibt. Erstes getrennt (beim Ereignis noch in der Liste): Wechsel → Status, einmal null, dann Werte vom Xbox-Gamepad
  u.pads[1] = pad({ index: 1, id: XBOX, gedrueckt: { 0: 1 } }); u.feuern('gamepadconnected', { gamepad: { index: 1 } }); u.ticken(3);
  const bleibt = [stat.length, sig.at(-1)[0][5]];
  sig.length = 0; u.feuern('gamepaddisconnected', { gamepad: { index: 0 } }); u.pads[0] = null; const wechsel = [stat.slice(1), sig.slice()];
  u.ticken(2);
  gleich('zweites Gamepad: bisheriges bleibt; Trennen beim Ereignis (noch gelistet) → Wechsel auf Xbox, einmal null, dann seine Werte (Kreuz = 4)',
    [bleibt, wechsel, sig.slice(1).map(s => s[0][5]), g.verbunden()], [[1, 1], [['Xbox-Controller · verbunden'], [[null, 0]]], [4, 4], true]);
  // Das erste kommt wieder (ohne Ereignis, nur in der Abfrage): Xbox bleibt. Xbox getrennt → das erste übernimmt (Wechsel)
  u.pads[0] = pad(); u.ticken(2); const nochXbox = stat.length;
  sig.length = 0; u.pads[1] = null; u.ticken(1);
  gleich('wiederkehrendes erstes Gamepad (nur über die Abfrage) übernimmt erst, wenn das Xbox-Gamepad weg ist', [nochXbox, stat.at(-1), sig], [2, 'PS5-Controller · verbunden', [[null, 0], [[1024, 1024, 1024, 1024, 1024, 0], 60]]]);
  // Getrennt, keins mehr da: Status leer, genau einmal null, danach nichts mehr
  sig.length = 0; u.pads[0] = null; u.feuern('gamepaddisconnected', { gamepad: { index: 0 } }); u.ticken(30);
  gleich('Trennen: Status leer, genau einmal signal(null, 0), danach keine Werte, nicht verbunden', [stat.at(-1), sig, g.verbunden()], ['', [[null, 0]], false]);
  g.stop();
  gleich('stop: keine Uhr, keine Horcher mehr', [u.timer.size, u.anzahl(u.horcher), u.anzahl(u.docHorcher)], [0, 0, 0]);
  // Seite schon verdeckt beim Start: erst beim Sichtbarwerden fragen
  const v = umgebung(); v.hidden = true; v.pads[0] = pad(); const vs = [];
  const gv = G.starten({ signal: w => vs.push(w), umgebung: v }); v.ticken(5); const vorSicht = [v.timer.size, vs.length]; v.sichtbarkeit(false); gv.stop();
  gleich('beim Start verdeckt: keine Uhr, keine Werte; sichtbar: sofort Werte', [vorSicht, vs.length], [[0, 0], 1]);
  const o = umgebung({ mitApi: false }), go = G.starten({ signal: () => {}, umgebung: o });
  gleich('Browser ohne Gamepad-API: nichts läuft, nie verbunden', [o.timer.size, go.verbunden(), o.anzahl(o.horcher)], [0, false, 0]);
}

// ---------- Teil 3: Eingang des Spiels (src/game.js) ----------
{
  const spiel = fs.readFileSync(path.join(wurzel, 'src/game.js'), 'utf8').split('\n');
  const von = spiel.findIndex(z => z.startsWith('  V8 = class {')), bis = von < 0 ? -1 : spiel.findIndex((z, k) => k > von && z === '  };');
  const neVon = spiel.findIndex(z => z.startsWith('function Ne(')), neBis = neVon < 0 ? -1 : spiel.findIndex((z, k) => k > neVon && z === '}');
  if (von < 0 || bis < 0 || neVon < 0 || neBis < 0) { console.log('FEHLER V8 oder Ne in src/game.js nicht gefunden'); process.exit(1); }
  const klasse = spiel.slice(von, bis + 1).join('\n').replace(/^\s*V8 = /, '').replace(/;\s*$/, ''), ne = spiel.slice(neVon, neBis + 1).join('\n');
  // Spiel in einer kleinen Welt: window, document mit #accessory, EventSource zum Nachstellen, eigene Uhr für die 300-ms-Regel von V8
  const welt = app => {
    const w = { uhr: 0, verlust: 0, gestartet: 0, quellen: [], acc: { textContent: '' }, fenster: app ? { driftApp: true } : {}, u: umgebung() };
    const dokument = { body: { classList: { toggle() {} } }, getElementById: id => (id === 'accessory' ? w.acc : null) };
    const ES = class { constructor(url) { this.url = url; w.quellen.push(this); } };
    const Pad = { ...G, starten: o => { w.gestartet++; return G.starten({ ...o, umgebung: w.u }); } };
    const Ne = new Function('Belegung', 'Pad', 'window', 'document', 'EventSource', 'M0', 'performance', `const V8 = (${klasse});\nreturn (${ne});`)(Belegung, Pad, w.fenster, dokument, ES, false, { now: () => w.uhr });
    w.e = Ne(() => w.verlust++, () => Belegung.STANDARD); w.es = w.quellen[0];
    w.sse = d => { w.uhr += 16; w.es.onmessage({ data: typeof d === 'string' ? d : JSON.stringify(d) }); };
    w.takt = (k = 1) => { for (let i = 0; i < k; i++) { w.uhr += 1000 / 60; w.u.ticken(1); } };
    // ready() zuerst: Es löscht nach 300 ms ohne Werte (Signalverlust), danach erst lesen
    w.stand = () => { const da = w.e.ready(); return { da, raw: w.e.raw, hz: w.e.hz, tasten: w.e.tasten, verlust: w.verlust }; };
    return w;
  };
  const rc = [1024, 1300, 1024, 1024, 1024];
  const w = welt(false);
  gleich('am Mac: Gamepad-Abfrage einmal gestartet, EventSource auf ./input, kein driftSignal', [w.gestartet, w.quellen.map(q => q.url), typeof w.fenster.driftSignal], [1, ['./input'], 'undefined']);
  w.sse([rc, 59]); const a1 = w.stand(); w.sse('null'); const a2 = w.stand(); w.sse([rc, 59]); w.uhr += 16; w.es.onerror(); const a3 = w.stand();
  gleich('ohne Gamepad wie bisher: RC-N1-Werte gelten, null und Fehler löschen (Pause)', [a1.raw, a1.hz, a2.raw, a2.verlust, a3.raw, a3.verlust], [rc, 59, null, 1, null, 2]);
  // FPV-Sender im Joystick-Modus (ohne Standardbelegung): gilt nicht als Gamepad, die RC-N1 über /input fliegt weiter, kein Status
  const wf = welt(false); wf.u.pads[0] = pad({ id: 'RadioMaster TX16S Joystick (Vendor: 1209 Product: 4f54)', mapping: '', achsen: [0, 0, -1, 0] });
  wf.u.feuern('gamepadconnected', { gamepad: { index: 0 } }); wf.takt(3); wf.sse([rc, 59]); const f1 = wf.stand();
  gleich('Gerät ohne Standardbelegung (FPV-Sender als Joystick): kein Gamepad, RC-N1-Werte von /input gelten, kein Status', [f1.raw, f1.verlust, wf.acc.textContent], [rc, 0, '']);
  // Startsperre: Ohne Signal ist ready() falsch; mit dem Gamepad sofort da
  const vorPad = w.e.ready(); w.u.pads[0] = pad(); w.u.feuern('gamepadconnected', { gamepad: { index: 0 } }); const mitPad = w.stand();
  gleich('Gamepad verbunden: Startsperre fällt (ready), 6 Werte mit 60 Hz, Status im #accessory', [vorPad, mitPad.da, mitPad.raw, mitPad.hz, w.acc.textContent], [false, true, [1024, 1024, 1024, 1024, 1024, 0], 60, 'PS5-Controller · verbunden']);
  // Vorrang: null etwa jede Sekunde (start.py ohne RC-N1), RC-N1-Werte, kaputte Nachricht und Fehler ändern nichts
  w.u.pads[0].axes[1] = -1; w.takt(); const soll = [1024, 1684, 1024, 1024, 1024, 0];
  const nachNull = (w.sse('null'), w.stand()), nachRc = (w.sse([rc, 60]), w.stand()), nachMuell = (w.sse('{kaputt'), w.stand()), nachFehler = (w.es.onerror(), w.stand());
  gleich('Vorrang: null, RC-N1-Werte, kaputte Nachricht und onerror von /input löschen und überschreiben das Gamepad nicht',
    [nachNull.raw, nachNull.verlust, nachRc.raw, nachMuell.raw, nachFehler.raw, nachFehler.verlust], [soll, 2, soll, soll, soll, 2]);
  // 3 s Flug mit Gamepad und null von /input jede Sekunde: kein Signalverlust
  let weg = 0; for (let i = 0; i < 180; i++) { w.takt(); if (i % 60 === 30) w.sse('null'); if (!w.e.ready()) weg++; }
  gleich('3 s mit Gamepad, dazwischen 3 × null von /input: Signal durchgehend da, kein Verlust', [weg, w.verlust], [0, 2]);
  // Abzug: R1 = Bit 1, ohne Bit 64 (sonst hielte das Duell es für die RC-N1)
  w.u.pads[0].buttons[5] = { pressed: true, touched: true, value: 1 }; w.takt(); const abzug = w.stand();
  w.u.pads[0].buttons[5] = { pressed: false, touched: false, value: 0 }; w.takt(); const los = w.stand();
  gleich('Abzug: R1 → tasten 1, 6 Werte, Bit 64 nie gesetzt; losgelassen → 0', [abzug.tasten, abzug.raw.length, abzug.raw[5] & 64, los.tasten], [1, 6, 0, 0]);
  // Verdeckt: keine Werte, nach 300 ms gilt das Signal als verloren (Pause wie bei der RC-N1); /input kommt auch dann nicht durch
  w.u.sichtbarkeit(true); w.uhr += 200; const kurz = w.e.ready(); w.sse([rc, 60]); w.uhr += 150; const lang = w.stand();
  w.u.sichtbarkeit(false); w.uhr += 1; const zurueck = w.stand();
  gleich('document.hidden: nach 200 ms noch da, nach 350 ms Signalverlust (einmal Pause), /input bleibt gesperrt; sichtbar: sofort wieder da',
    [kurz, lang.da, lang.raw, lang.verlust, zurueck.da, zurueck.raw?.length], [true, false, null, 3, true, 6]);
  // Trennen: einmal Pause, Status leer; danach gilt wieder /input
  w.takt(); const vorTrennen = w.verlust; w.u.pads[0] = null; w.u.feuern('gamepaddisconnected', { gamepad: { index: 0 } }); const getrennt = w.stand();
  w.takt(20); const still = w.stand(); w.sse([rc, 58]); const rcWieder = w.stand(); w.sse('null'); const rcNull = w.stand();
  gleich('Trennen: genau einmal Pause, #accessory leer, danach keine Gamepad-Werte; RC-N1-Werte gelten wieder, null löscht wieder',
    [getrennt.verlust - vorTrennen, getrennt.raw, w.acc.textContent, still.raw, rcWieder.raw, rcWieder.hz, rcNull.raw, rcNull.verlust - vorTrennen], [1, null, '', null, rc, 58, null, 2]);
  // In der App: keine Abfrage im Browser (sonst doppelte Eingabe), driftSignal und driftStatus wie bisher
  const app = welt(true);
  app.fenster.driftSignal([1024, 1024, 1024, 1024, 1024, 0], 60); app.fenster.driftStatus('PS5-Controller · verbunden');
  gleich('in der App: Gamepad-Abfrage nicht gestartet, kein EventSource, driftSignal und driftStatus wirken', [app.gestartet, app.quellen.length, app.u.timer.size, app.e.raw?.length, app.acc.textContent],
    [0, 0, 0, 6, 'PS5-Controller · verbunden']);
}

// ---------- Teil 4 (--swift): wert() gegen ios/GamepadWerte.swift, Wert für Wert ----------
if (process.argv.includes('--swift')) {
  const f32 = new Float32Array(1), u32 = new Uint32Array(f32.buffer), bitsVon = v => { f32[0] = v; return u32[0]; }, ausBits = b => { u32[0] = b; return f32[0]; };
  const eingaben = new Set();
  for (let k = -700; k <= 700; k++) { const b = bitsVon((k + 0.5) / 660); for (const d of [-2, -1, 0, 1, 2]) eingaben.add((b + d) >>> 0); }   // Rundungsgrenzen und Nachbarn
  for (let i = -1500; i <= 1500; i++) eingaben.add(bitsVon(i / 1000));
  for (const v of [0, -0, 1, -1, 1.3, -7, NaN, Infinity, -Infinity, 1e-30, -1e-30, 0.5, -0.5, 0.01, -0.01, 3.4e38]) eingaben.add(bitsVon(v));
  const liste = [...eingaben], d = fs.mkdtempSync(path.join(os.tmpdir(), 'gamepad-swift-'));
  try {
    fs.writeFileSync(path.join(d, 'main.swift'), 'import Foundation\nwhile let z = readLine() { print(GamepadWerte.wert(Float(bitPattern: UInt32(z)!))) }\n');
    fs.writeFileSync(path.join(d, 'ein.txt'), liste.join('\n') + '\n');
    execFileSync('swiftc', [path.join(d, 'main.swift'), path.join(wurzel, 'ios/GamepadWerte.swift'), '-o', path.join(d, 't')], { stdio: 'inherit' });
    const swift = execFileSync(path.join(d, 't'), { input: fs.readFileSync(path.join(d, 'ein.txt')) }).toString().trim().split('\n').map(Number);
    const ab = liste.map((b, i) => [ausBits(b), wert(ausBits(b)), swift[i]]).filter(([, j, s]) => j !== s);
    pruefe(`wert() gleich ios/GamepadWerte.swift für ${liste.length} Ausschläge (Rundungsgrenzen ±2 Bit, Raster 0,001, Sonderwerte)`, swift.length === liste.length && !ab.length, ab.slice(0, 5));
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
}
console.log(schlecht ? 'FEHLER: ' + schlecht : 'ALLES OK', '(' + gut + ' OK)'); process.exit(schlecht ? 1 : 0);
