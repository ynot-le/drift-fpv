// Drohnenblatt und neue Drohnentypen. Läuft ohne Browser: node test/drohnen.cjs [--werte]
// 1. Bitgleichheit: Die alten Profile fliegen mit dem Blatt genau wie vorher. Gleiche Hebelfolge (30 s je Lauf, viele Einstellungen) durch die
//    Physik aus git (test/drohnen/alt_physik.js) und die aus src/game.js, nach jedem Schritt p, q, v, w, Motoren und Schub verglichen (Object.is).
//    Dazu die Welt (w8.check, Aufprallradius 0,155) und der Lehrer (src/vorschau.js gegen test/drohnen/alt_vorschau.js).
// 2. Plausibilität der neuen Typen: Schweben in Hebelmitte, Spitzentempo, Sprungantwort der Drehrate, Abprallen der Whoops, Radius.
// 3. Sanft landen: Aufsetzen auf Boden, Hang und Dach, Grenzen, Absturz wie bisher (zu schnell, zu schräg, Hindernis, Wasser, Kartenrand), Stehen und Abheben
//    in der Spielschleife. Schalter aus und alles, was nicht landet, bitgleich zum Stand vor dem Landen (test/drohnen/alt_drohnen.js). Gegenprüfung 25.12.:
//    Dachkante, Ufer, hohe Raten am Boden, Felswand, Hubgrenze; der Lehrer (src/vorschau.js) entscheidet wie das Spiel und steht gelandet wie die Drohne.
// --werte druckt die gemessenen Kennzahlen aller Typen (Grundlage für leistung im Blatt und docs/BERICHT-drohnen.md)
const P = require('./drohnen/physik.cjs'), { THREE } = P;
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const ALT = P.alt(), NEU = P.neu(), B = NEU.blatt, D = B.DROHNEN, ALTE = ['miniC', 'miniN', 'miniS', 'fpvN', 'fpvS', 'acro'], NEUE = Object.keys(D).filter(k => !ALTE.includes(k));

// Hebelfolge: weiche Zufallswege mit gelegentlichen Ausschlägen bis zum Anschlag, je Achse eigener Takt
function hebelFolge(saat, n, acro) {
  let s = saat >>> 0; const r = () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296;
  const ziel = [0, 0, 0, 0], h = [0, 0, 0, 0], aus = [];
  for (let i = 0; i < n; i++) {
    for (let a = 0; a < 4; a++) {
      if (r() < (a === 1 ? .004 : .006)) ziel[a] = r() < .25 ? (r() < .5 ? -1 : 1) : (r() * 2 - 1) * (acro && a === 1 ? .6 : 1);
      if (r() < .002) ziel[a] = 0;
      h[a] += (ziel[a] - h[a]) * (r() < .1 ? 1 : .03);
    }
    aus.push([h[0], h[1], h[2], h[3]].map(x => Math.max(-1, Math.min(1, x))));
  }
  return aus;
}
const gleich = (a, b) => Object.is(a, b);
function vergleicheFlug(profil, cfgMehr, saat, schritte, start) {
  const cfg = { ...P.EINSTELLUNGEN, profile: profil, ...cfgMehr }, a = new ALT.v8({ ...cfg }), b = new NEU.v8({ ...cfg }), folge = hebelFolge(saat, schritte, !ALT.R3[profil].speed);
  a.reset(start); b.reset(start);
  for (let i = 0; i < schritte; i++) {
    a.step(folge[i]); b.step(folge[i]);
    for (const k of ['p', 'v', 'w']) for (const c of ['x', 'y', 'z']) if (!gleich(a[k][c], b[k][c])) return `Schritt ${i}: ${k}.${c} ${a[k][c]} ≠ ${b[k][c]}`;
    for (const c of ['x', 'y', 'z', 'w']) if (!gleich(a.q[c], b.q[c])) return `Schritt ${i}: q.${c}`;
    for (let m = 0; m < 4; m++) if (!gleich(a.motors[m], b.motors[m])) return `Schritt ${i}: Motor ${m}`;
    if (!gleich(a.thrust, b.thrust) || !gleich(a.heading, b.heading) || !gleich(a.hold, b.hold) || !gleich(a.distance, b.distance)) return `Schritt ${i}: Schub/Kurs/Höhe/Strecke`;
  }
  return { schritte, ende: b.p.toArray().map(x => +x.toFixed(2)), kmhMax: Math.round(b.best * 3.6) };
}

// ---- 1. Bitgleichheit
{
  const varianten = [{}, { throttle: 'linear' }, { power: 70 }, { wind: 4.5 }, { rate: 900, expo: .2, center: 160, yaw: 700 }, { wind: 2, power: 85, throttle: 'linear' }], aus = {}; let fehler = '';
  for (const p of ALTE) varianten.forEach((v, i) => { const r = vergleicheFlug(p, v, 1000 + i * 17 + p.length, 10800, [3 * i, 20 + i, -5 * i, 37 * i]); if (typeof r === 'string') fehler ||= `${p} ${JSON.stringify(v)}: ${r}`; else aus[p] = (aus[p] ?? 0) + r.schritte; });
  pruefe('Alte Profile bitgleich (je 6 Läufe × 30 s, nach jedem Schritt p/q/v/w/Motoren)', !fehler, fehler || Object.entries(aus).map(([p, n]) => `${p} ${n / 360} s`).join(', '));
  // Profiltabelle R3: alte Einträge unverändert (Werte des Assistenzmodells, Namen)
  const r3 = ALTE.filter(p => JSON.stringify(ALT.R3[p]) !== JSON.stringify(Object.fromEntries(Object.entries(NEU.R3[p]).filter(([k]) => !['klasse', 'kurz'].includes(k)))));
  pruefe('Profiltabelle R3 der alten Profile unverändert', !r3.length, r3);
  // Gaskurve
  let gk = ''; for (const p of ALTE) for (const th of ['spring', 'linear']) for (const pw of [45, 70, 100]) for (let i = -1; i <= 1; i += 1 / 64) { const c = { ...P.EINSTELLUNGEN, profile: p, throttle: th, power: pw }; if (!gleich(ALT.pe(i, c), NEU.pe(i, c))) gk ||= `${p} ${th} ${pw} ${i}`; }
  pruefe('Gaskurve pe bitgleich', !gk, gk);
}
// Welt: Landen, Hang, Wasser, Hindernisse. Zustände aus einem Flug, beide Welten bekommen dieselben Prismen
{
  const bauen = W => { const w = new W(); for (const [x, z, b, h, u, o, n] of [[0, 0, 8, 8, 0, 12, 'Haus'], [20, 5, 1, 1, 3, 4, 'Mast'], [-15, -10, 30, .4, 0, 6, 'Mauer'], [7, 24, 3, 3, 9, 9.3, 'Dach']]) w.add([[x - b / 2, z - h / 2], [x + b / 2, z - h / 2], [x + b / 2, z + h / 2], [x - b / 2, z + h / 2]], u, o, n); return w; };
  const welten = [[bauen(ALT.w8), bauen(NEU.w8)]], hang = (x, z) => .08 * x + .3 * Math.sin(z * .2);
  for (const [a, b] of [[bauen(ALT.w8), bauen(NEU.w8)]]) { for (const w of [a, b]) { w.height = hang; w.neigung = (x, z) => Math.abs(x) > 30 ? 35 : 5; w.art = (x, z) => z > 40 ? 1 : 0; w.hub = 7.2; w.auf = ''; } welten.push([a, b]); }
  let n = 0, fehler = '';
  for (const [wa, wb] of welten) for (let lauf = 0; lauf < 40; lauf++) {
    const cfg = { ...P.EINSTELLUNGEN, profile: ALTE[lauf % 6] }, d = new NEU.v8(cfg), folge = hebelFolge(77 + lauf, 2400, !NEU.R3[cfg.profile].speed);
    d.reset([(lauf % 9) * 7 - 30, 1 + lauf % 4, (lauf % 7) * 9 - 25, lauf * 31]);
    for (let i = 0; i < 2400; i++) {
      d.step(folge[i]); if (i % 3) continue;
      const kopie = () => ({ p: d.p.clone(), v: d.v.clone(), speed: d.speed, normal: d.normal.clone() }), ea = kopie(), eb = kopie(), ra = wa.check(ea), rb = wb.check(eb); n++;
      if (ra !== rb || !ea.p.equals(eb.p) || !ea.v.equals(eb.v)) { fehler ||= `Lauf ${lauf} Schritt ${i}: ${ra} ≠ ${rb}`; break; }
      if (ra) break; d.p.copy(eb.p); d.v.copy(eb.v);
      for (const r of [undefined, .05, .3]) if (wa.hit(d.p.x, d.p.y, d.p.z, r) !== wb.hit(d.p.x, d.p.y, d.p.z, r)) fehler ||= `hit r=${r}`;
    }
  }
  pruefe('Welt w8 (Aufprallradius 0,155) bitgleich: check und hit', !fehler, fehler || `${n} Prüfungen`);
}
// Lehrer: Flugbahn, Auswege und Hebelhinweise der alten Profile wie vorher (Schalter „Sanft landen“ aus; an: Abschnitt 3 J und K)
{
  const VA = P.vorschauAlt(), VN = P.vorschauNeu(), welt = new NEU.w8(); for (const [x, z, b, h, u, o] of [[0, -30, 30, 4, 0, 25], [25, -10, 4, 30, 0, 15], [-20, 10, 10, 10, 0, 8]]) welt.add([[x - b / 2, z - h / 2], [x + b / 2, z - h / 2], [x + b / 2, z + h / 2], [x - b / 2, z + h / 2]], u, o, 'Wand');
  let n = 0, fehler = ''; const zahlen = (o, p = '') => o && typeof o === 'object' ? Object.entries(o).flatMap(([k, v]) => zahlen(v, p + '.' + k)) : [[p, o]];
  for (const p of ALTE) {
    const cfg = { ...P.EINSTELLUNGEN, profile: p, wind: p === 'acro' ? 2 : 0, sanftLanden: false }, modus = NEU.R3[p], d = new NEU.v8(cfg), la = new VA.Lehrer(), lb = new VN.Lehrer(), folge = hebelFolge(5 + p.length, 1800, !modus.speed);
    d.reset([0, 6, 20, 0]);
    for (let i = 0; i < 1800 && !fehler; i++) {
      d.step(folge[i]); if (i % 6) continue; n++;
      const ta = la.sehen(1 / 60, d, cfg, modus, welt, folge[i]), tb = lb.sehen(1 / 60, d, cfg, modus, welt, folge[i]), ra = la.raten(1 / 60, d, cfg, modus, welt, folge[i]), rb = lb.raten(1 / 60, d, cfg, modus, welt, folge[i]);
      const a = zahlen({ ta, ra, knapp: la.knapp, stand: la.stand, pkt: [...la.voraus.punkte] }), b = zahlen({ ta: tb, ra: rb, knapp: lb.knapp, stand: lb.stand, pkt: [...lb.voraus.punkte] });
      if (a.length !== b.length || a.some(([k, v], j) => k !== b[j][0] || !gleich(v, b[j][1]))) fehler = `${p} Schritt ${i}`;
      if (d.p.y < -5 || welt.hit(d.p.x, d.p.y, d.p.z)) d.reset([0, 6, 20, i]);
    }
    const r = VA.nachbesprechung, s = VN.nachbesprechung; // Nachbesprechung aus einem Verlauf
  }
  for (const p of ['acro', 'miniN']) { const cfg = { ...P.EINSTELLUNGEN, profile: p }; for (let f = 0; f < 40; f += 1.3) if (!gleich(VA.gashebel(f, cfg), VN.gashebel(f, cfg))) fehler ||= 'gashebel ' + f; }
  pruefe('Lehrer (src/vorschau.js) der alten Profile bitgleich', !fehler, fehler || `${n} Bilder je Profil im Vergleich`);
}

// ---- 2. Neue Typen
const cfgVon = (p, mehr) => ({ ...P.EINSTELLUNGEN, profile: p, ...mehr });
const flieg = (p, mehr = {}) => { const cfg = cfgVon(p, mehr), d = new NEU.v8(cfg); d.reset([0, 50, 0, 0]); return { d, cfg, steuer: P.pilot(NEU, cfg) }; };
const Q = (achse, w) => new THREE.Quaternion().setFromAxisAngle(achse, w), X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
function messen(p) {
  const m = {}, b = D[p];
  // Schweben: Hebel in der Mitte (Federkurve), 4 s
  { const { d } = flieg(p); for (let i = 0; i < 4 * 360; i++) d.step([0, 0, 0, 0]); m.schwebenDy = +(d.p.y - 50).toFixed(3); m.schwebenVy = +d.v.y.toFixed(3); }
  // Spitzentempo im Geradeausflug bei Vollgas: Nickwinkel so geregelt, dass die Höhe bleibt
  { const { d, steuer } = flieg(p); let neig = .6, vmax = 0; for (let i = 0; i < 20 * 360; i++) { neig = Math.max(.05, Math.min(1.45, neig + (d.v.y * .0006 + (d.p.y - 50) * .00005))); d.step(steuer(d, Q(X, -neig), 1)); if (i > 360) vmax = Math.max(vmax, Math.hypot(d.v.x, d.v.z)); } m.vmax = +vmax.toFixed(1); m.kmh = Math.round(vmax * 3.6); m.neigungGrad = Math.round(neig * 57.3); }
  // Beschleunigen aus dem Schweben: Vollgas, Höhe halten, Zeit bis 80 km/h bzw. 80 % des Spitzentempos
  { const { d, steuer } = flieg(p); let neig = .3, t80 = null; const ziel = Math.min(22.2, m.vmax * .8); for (let i = 0; i < 12 * 360 && t80 === null; i++) { neig = Math.max(.05, Math.min(1.45, neig + (d.v.y * .0006 + (d.p.y - 50) * .00005))); d.step(steuer(d, Q(X, -neig), 1)); if (Math.hypot(d.v.x, d.v.z) > ziel) t80 = (i + 1) / 360; } m.beschleunigen = [Math.round(ziel * 3.6), t80 && +t80.toFixed(2)]; m.along = t80 ? +(ziel / t80).toFixed(1) : null; }
  // Seitlich: Kurvenflug mit Schräglage 60 Grad bei halbem Spitzentempo, Höhe gehalten: größte Querbeschleunigung
  { const { d, steuer } = flieg(p); d.v.set(0, 0, -m.vmax * .5); let gas = .4, aq = 0, vq = 0; for (let i = 0; i < 6 * 360; i++) { const v = Math.hypot(d.v.x, d.v.z), kurs = Math.atan2(-d.v.x, -d.v.z), soll = Q(Y, kurs).multiply(Q(Z, -1.05)); gas = Math.max(-1, Math.min(1, gas - d.v.y * .002 - (d.p.y - 50) * .0004)); const vor = d.v.clone(); d.step(steuer(d, soll, gas, 8, 0)); const a = d.v.clone().sub(vor).multiplyScalar(360); a.y = 0; if (i > 720) { aq = Math.max(aq, a.length()); vq = v; } } m.aquer = +aq.toFixed(1); m.kurvenTempo = Math.round(vq * 3.6); }
  // Sprungantwort der Rolldrehrate: Hebel Rollen auf Anschlag, Zeit bis 63 % der Solldrehrate
  { const { d, cfg } = flieg(p); const soll = NEU.ue(1, cfg.center, cfg.rate, cfg.expo); let t63 = null, t90 = null; for (let i = 0; i < 360 && t90 === null; i++) { d.step([0, 0, -1, 0]); const w = d.w.z; if (t63 === null && w > .63 * soll) t63 = (i + 1) / 360; if (w > .9 * soll) t90 = (i + 1) / 360; } m.drehung63ms = t63 && Math.round(t63 * 1e3); m.drehung90ms = t90 && Math.round(t90 * 1e3); }
  // Ausrollen: waagerecht mit 10 m/s, Hebel in der Mitte (Schwebeschub): Zeit, bis das Tempo halbiert ist. Whoop bremst von selbst, der 7″ trägt Schwung
  { const { d, steuer } = flieg(p); d.v.set(0, 0, -10); let t = null; for (let i = 0; i < 20 * 360 && t === null; i++) { d.step(steuer(d, new THREE.Quaternion(), 0)); if (Math.hypot(d.v.x, d.v.z) < 5) t = (i + 1) / 360; } m.ausrollenS = t && +t.toFixed(2); }
  m.schubGewicht = +(4 * b.schub / (b.masse * 9.80665)).toFixed(1); m.radius = b.radius;
  return m;
}

const werte = Object.fromEntries(['acro', ...NEUE].map(p => [p, messen(p)]));
if (process.argv.includes('--werte')) console.table(werte);
for (const p of NEUE) {
  const m = werte[p];
  pruefe(`${p}: schwebt in Hebelmitte`, Math.abs(m.schwebenDy) < .5 && Math.abs(m.schwebenVy) < .2, { dy: m.schwebenDy, vy: m.schwebenVy });
}
// Spitzentempo je Typ (Bereich aus den Daten der Szene, docs/BERICHT-drohnen.md)
const TEMPO = { whoop: [40, 55], cinewhoop: [80, 100], race: [165, 195], longrange: [140, 160] };
for (const [p, [a, b]] of Object.entries(TEMPO)) pruefe(`${p}: Spitzentempo ${a}–${b} km/h`, werte[p].kmh >= a && werte[p].kmh <= b, werte[p].kmh + ' km/h');
// Drehen: Race und Whoop am schnellsten, 7″ am trägsten, der 5″ Freestyle dazwischen
const r = p => werte[p].drehung63ms;
pruefe('Ausrollen: Whoop bremst am schnellsten, 7″ und Race tragen den Schwung am längsten', werte.whoop.ausrollenS < werte.cinewhoop.ausrollenS && werte.cinewhoop.ausrollenS < werte.acro.ausrollenS && werte.acro.ausrollenS < werte.longrange.ausrollenS, Object.fromEntries(['whoop', 'cinewhoop', 'acro', 'race', 'longrange'].map(p => [p, werte[p].ausrollenS + ' s'])));
pruefe('Sprungantwort: Race und Whoop schneller als 5″ Freestyle, der schneller als Cinewhoop und 7″', r('race') < r('acro') && r('whoop') < r('acro') && r('acro') < r('cinewhoop') && r('cinewhoop') < r('longrange'), Object.fromEntries(['whoop', 'race', 'acro', 'cinewhoop', 'longrange'].map(p => [p, r(p) + ' ms'])));
// Radius aus dem Blatt in der Welt: Wand bei x = 0, Drohne knapp innerhalb und außerhalb ihres Radius
{
  const aus = {}; let ok = true;
  for (const p of ['acro', ...NEUE]) { const w = new NEU.w8(); w.add([[0, -5], [1, -5], [1, 5], [0, 5]], 0, 10, 'Wand'); w.radius = D[p].radius; const rad = D[p].radius, drin = w.hit(-rad + .01, 5, 0), frei = w.hit(-rad - .01, 5, 0); ok &&= drin === 'Wand' && frei === ''; aus[p] = rad; }
  pruefe('Aufprallradius je Typ in der Welt', ok, aus);
}
// Abprallen: Whoops prallen bei langsamem Anstoß ab, schnell und alle anderen Typen stürzen ab
{
  const wand = () => { const w = new NEU.w8(); w.add([[0, -20], [2, -20], [2, 20], [0, 20]], 0, 30, 'Wand'); w.add([[-20, -20], [20, -20], [20, -18], [-20, -18]], 0, 30, 'Mauer'); return w; };
  const anstoss = (p, tempo) => {
    const cfg = cfgVon(p), d = new NEU.v8(cfg), w = wand(); w.radius = D[p].radius; d.reset([-.8, 5, 0, 90]); d.v.set(tempo, 0, 0); const vorher = new THREE.Vector3(); let prall = 0;
    for (let i = 0; i < 3 * 360; i++) {
      vorher.copy(d.p); d.step([0, 0, 0, 0]); const t = w.check(d);
      if (t) { if (B.abprallen(d, w, vorher, t)) { prall++; continue; } return { ende: 'Absturz', an: t, prall }; }
    }
    return { ende: 'heil', prall, x: +d.p.x.toFixed(2), vx: +d.v.x.toFixed(2) };
  };
  const f = { whoopLangsam: anstoss('whoop', 2.5), whoopSchnell: anstoss('whoop', 6), cineLangsam: anstoss('cinewhoop', 1.2), cineSchnell: anstoss('cinewhoop', 3), freestyle: anstoss('acro', 1.2), race: anstoss('race', 1), longrange: anstoss('longrange', 1) };
  pruefe('Abprallen: Whoop 2,5 m/s und Cinewhoop 1,2 m/s heil, schneller und andere Typen Absturz', f.whoopLangsam.ende === 'heil' && f.whoopLangsam.prall > 0 && f.whoopLangsam.x < -D.whoop.radius && f.cineLangsam.ende === 'heil' && f.cineLangsam.prall > 0 && ['whoopSchnell', 'cineSchnell', 'freestyle', 'race', 'longrange'].every(k => f[k].ende === 'Absturz'), f);
}
// ---- 3. Sanft landen (src/drohnen.js: landen in abprallen, amBoden nach jedem Schritt; Schalter sanftLanden im Setup, Standard an)
{
  const ALTB = P.blattAlt(), VN = P.vorschauNeu(), GRAD = Math.PI / 180, alle = Object.keys(D), c5 = i => i * (.74 + .26 * i * i);
  // Welten: flach wie der Parcours; Gelände mit Hang, Wasser und Hubregel wie die Geländekarten (src/berlin.js); ein Haus mit landbarem Dach
  // (welt.height(x, z, y) und welt.auf wie die landbaren Flächen in src/berlin.js: Oberkante 1 µm über dem Prisma) und eine Mauer daneben
  const flach = () => new NEU.w8();
  const hang = (grad, wasser = false) => { const w = new NEU.w8(), k = Math.tan(grad * GRAD), l = Math.hypot(k, 1); return Object.assign(w, { height: x => k * x, neigung: () => grad, normale: () => [-k / l, 1 / l, 0], art: () => wasser ? 1 : 0, hub: 7.2, auf: '' }); };
  const haus = () => {
    const w = new NEU.w8(), O = 10 + 1e-6; w.add([[-5, -5], [5, -5], [5, 5], [-5, 5]], 0, 10, 'Gebäude'); w.add([[8, -5], [9, -5], [9, 5], [8, 5]], 0, 3, 'Mauer');
    Object.assign(w, { neigung: () => 0, normale: () => [0, 1, 0], art: () => 0, hub: 7.2, auf: '' });
    w.height = (x, z, y) => { w.auf = ''; if (y >= O && Math.abs(x) < 5 + w.radius && Math.abs(z) < 5 + w.radius) { w.auf = 'Gebäude'; return O; } return 0; }; return w;
  };
  // Drohne an ort mit Kurs (Grad), um kipp Grad nach vorn geneigt und um roll Grad gerollt, mit Tempo v und Drehrate w (Körpersystem). vorher = einen Physikschritt zurück
  const lage = (profil, welt, ort, kurs, kipp, v, w = [2, -1, 3], mehr = {}, roll = 0) => {
    const d = new NEU.v8(cfgVon(profil, mehr)); welt.radius = D[profil].radius; d.reset([...ort, kurs]);
    d.q.multiply(Q(X, -kipp * GRAD)).multiply(Q(Z, roll * GRAD)); d.normal.set(0, 1, 0).applyQuaternion(d.q); d.v.set(...v); d.w.set(...w); d.speed = d.v.length();
    return { d, vorher: d.p.clone().addScaledVector(d.v, -1 / 360) };
  };
  const nase = q => { const n = new THREE.Vector3(0, 0, -1).applyQuaternion(q); return Math.atan2(n.x, -n.z); };
  const werte = d => [...d.p.toArray(), ...d.v.toArray(), ...d.w.toArray(), ...d.q.toArray(), ...d.normal.toArray(), d.speed, d.amBodenSeit, d.amBodenZuletzt, d.gelandet];
  const gleichWerte = (a, b) => a.length === b.length && a.every((x, i) => Object.is(x, b[i]));
  // Spielschleife wie Ee in game.js: Ort vor dem Schritt (V9), Schritt (gelandet ohne Rollen und Nicken: eingangAmBoden), w8.check, bei einer Meldung abprallen
  // (darin landen), danach amBoden. Rückgabe: Absturzgrund oder ''
  const spielSchritt = (M, d, welt, hebel, vorher) => { vorher.copy(d.p); d.step(M.eingangAmBoden ? M.eingangAmBoden(d, hebel) : hebel); const t = welt.check(d); if (t && !M.abprallen(d, welt, vorher, t)) return t; M.amBoden?.(d, welt, vorher); return ''; };
  // Sinken mit vsoll m/s, Lage waagerecht mit Kurs: Acro über den Autopiloten und die Umkehr der Gaskurve, mit Hilfe über den Höhenhebel (c5 · down wie I7)
  const sinkRegler = (d, cfg, kurs) => {
    const m = NEU.R3[cfg.profile], steuer = P.pilot(NEU, cfg), eben = Q(Y, -kurs * GRAD);
    return vsoll => {
      if (!m.speed) return steuer(d, eben, VN.gashebel((9.80665 + (vsoll - d.v.y) * 8) / Math.max(.5, d.normal.y), cfg));
      let a = -1, b = 0; for (let k = 0; k < 40; k++) { const t = (a + b) / 2; if (c5(t) * m.down > vsoll) b = t; else a = t; } return [0, (a + b) / 2, 0, 0];
    };
  };

  // A. Aufsetzen, das w8.check als Absturz meldet (26° gekippt oder 2 m/s Sinken), auf Boden, Hang 15° und Dach, alle Typen: gelandet
  {
    const aus = {}; let ok = true;
    for (const p of alle) for (const [art, welt, x, z, kipp, v] of [['Boden', flach(), 3, -2, 26, [.8, -2.2, -1.2]], ['Hang 15°', hang(15), 2, 1, 10, [.5, -2, .4]], ['Dach', haus(), 1, 2, 26, [.6, -2.1, -.9]]]) {
      const R = D[p].radius, { d, vorher } = lage(p, welt, [x, welt.height(x, z, 1e3) + R - .003, z], 40, kipp, v), kurs = nase(d.q), imHaus = welt.hit(d.p.x, d.p.y, d.p.z);
      const t = welt.check(d), gelandet = !!t && B.abprallen(d, welt, vorher, t), r = { t, gelandet, ny: d.normal.y, v: d.v.length(), w: d.w.length(), kurs: (nase(d.q) - kurs) / GRAD, ueber: d.p.y - R - welt.height(d.p.x, d.p.z, d.p.y), imHaus };
      const gut = !!t && gelandet && r.ny === 1 && r.v === 0 && r.w === 0 && Math.abs(r.kurs) < 1e-9 && Math.abs(r.ueber - .002) < 1e-9 && d.gelandet === true; ok &&= gut;
      if (p === 'acro' || !gut) aus[p + ' ' + art] = { ...r, kurs: +r.kurs.toFixed(12), ueber: +r.ueber.toFixed(6) };
    }
    pruefe('Sanft landen: Boden, Hang 15° und Dach (w8.check meldet Absturz), alle Typen: gelandet, aufgerichtet, Kurs gleich, Tempo und Drehrate 0, 2 mm über der Fläche', ok, aus);
  }
  // B. Grenzen beim 5″ Freestyle auf flachem Boden: Sinken 2,5 m/s, Tempo entlang der Fläche 3 m/s, Hochachse 30° gegen die Normale. Darüber Absturz, die Drohne bleibt unberührt
  {
    const fall = (sinken, seitlich, kipp) => { const R = D.acro.radius, w = flach(), { d, vorher } = lage('acro', w, [0, R - .003, 0], 0, kipp, [seitlich, -sinken, 0]), vor = werte(d), t = w.check(d), r = !!t && B.abprallen(d, w, vorher, t); return { t, r, unberuehrt: !r && gleichWerte(vor, werte(d)) }; };
    const f = { sinken245: fall(2.45, 0, 0), sinken255: fall(2.55, 0, 0), entlang295: fall(1, 2.95, 0), entlang305: fall(1, 3.05, 0), kipp295: fall(1, 0, 29.5), kipp305: fall(1, 0, 30.5) };
    pruefe('Sanft landen: Grenzen 2,5 m/s Sinken, 3 m/s entlang, 30° gekippt (knapp darunter gelandet, knapp darüber Absturz ohne Änderung an der Drohne)',
      Object.values(f).every(e => e.t === 'Boden') && f.sinken245.r && f.entlang295.r && f.kipp295.r && f.sinken255.unberuehrt && f.entlang305.unberuehrt && f.kipp305.unberuehrt, f);
  }
  // C. Zu schnell (3 m/s Sinken), zu schräg (40°), zu viel Seitentempo (4 m/s), Hang 35° (sanft, aufrecht zur Fläche): wie vor dem Landen (test/drohnen/alt_drohnen.js),
  //    also Absturz und die Drohne unberührt, Whoops prallen ab wie vorher
  {
    const aus = {}; let ok = true;
    for (const p of alle) for (const [art, welt, x, kipp, roll, v] of [['zu schnell', flach, 0, 0, 0, [0, -3, 0]], ['zu schräg', flach, 0, 40, 0, [0, -1, 0]], ['zu viel Seitentempo', flach, 0, 0, 0, [4, -.5, 0]], ['Hang 35°', () => hang(35), 1, 0, 35, [0, -.5, 0]]]) {
      const R = D[p].radius, mk = () => { const w = welt(); return { w, ...lage(p, w, [x, w.height(x, 0) + R - .003, 0], 0, kipp, v, undefined, {}, roll) }; }, n = mk(), a = mk();
      const tn = n.w.check(n.d), ta = a.w.check(a.d), rn = !!tn && B.abprallen(n.d, n.w, n.vorher, tn), ra = !!ta && ALTB.abprallen(a.d, a.w, a.vorher, ta);
      const gut = !!tn && tn === ta && rn === ra && gleichWerte(werte(n.d), werte(a.d)) && (!!D[p].abprall || rn === false); ok &&= gut;
      if (p === 'acro' || p === 'whoop' || !gut) aus[p + ' ' + art] = [tn, rn ? 'weiter' : 'Absturz'];
    }
    pruefe('Sanft landen: zu schnell, zu schräg, zu viel Seitentempo, Hang 35° → wie vorher (Absturz, Whoops prallen ab), alle Typen bitgleich zum Stand vor dem Landen', ok, aus);
  }
  // D. Hindernis an der Landestelle (Mauer neben der Drohne), langsam gegen die Mauer, Wasser, Kartenrand: Absturz, auch sanft und aufrecht
  {
    const R = D.acro.radius, fall = (welt, ort, v) => { const { d, vorher } = lage('acro', welt, ort, 0, 0, v), t = welt.check(d); return [t, !!t && B.abprallen(d, welt, vorher, t)]; };
    const f = { mauerAmBoden: fall(haus(), [7.9, R - .003, 0], [0, -2, 0]), gegenMauer: fall(haus(), [7.9, 1.5, 0], [.8, 0, 0]), wasser: fall(hang(5, true), [1, Math.tan(5 * GRAD) + R - .003, 0], [0, -1, 0]), kartenrand: fall(flach(), [601, R - .003, 0], [0, -.5, 0]) };
    pruefe('Sanft landen: Mauer an der Landestelle, langsam gegen die Mauer, Wasser, Kartenrand → Absturz', f.mauerAmBoden.join() === 'Boden,false' && f.gegenMauer.join() === 'Mauer,false' && f.wasser.join() === 'Wasser,false' && f.kartenrand.join() === 'Kartenrand,false', f);
  }
  // E. Zufällige Berührungen (Boden, Hang 15° und 35°, Dach und Mauer, Wasser; alle Typen, Lage, Tempo, Drehrate und Eindringen zufällig) gegen den Stand vor dem Landen:
  //    Schalter aus: abprallen bitgleich, amBoden ändert nichts. Schalter an: Wo nicht gelandet wird, bitgleich (also auch Abprallen und 2-s-Zählung der Whoops).
  //    Eindringen über 2 cm in einem Schritt ist wie in w8.check Hub und landet nicht (Abschnitt I), daher 177 Landungen statt vorher über 200
  {
    let s = 4242; const zz = () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296, welten = [flach, () => hang(15), () => hang(35), haus, () => hang(5, true)];
    const n = { aus: 0, an: 0, gelandet: 0, weiter: 0, je: {} }; let fehler = '';
    for (let i = 0; i < 6000 && !fehler; i++) {
      const p = alle[i % alle.length], an = i % 2 === 1, wi = Math.floor(zz() * welten.length), R = D[p].radius, x = wi === 3 ? zz() * 15 - 6 : zz() * 20 - 10, z = wi === 3 ? zz() * 12 - 6 : zz() * 20 - 10;
      const kurs = zz() * 360, kipp = zz() < .6 ? zz() * 35 : zz() * 180, roll = zz() < .5 ? 0 : zz() * 60 - 30, v = [zz() * 6 - 3, -zz() * 4, zz() * 6 - 3], w = [zz() * 8 - 4, zz() * 8 - 4, zz() * 8 - 4], tief = zz() < .85 ? zz() * .03 : zz() * .3 - .29;
      const seit = zz() < .4 ? [zz() * .4, zz() * 3] : null;   // Whoops: letzte Berührung bis 0,4 s her (Pause ab 0,25 s), gekippt am Boden seit bis zu 3 s (2-s-Regel)
      const seite = wi === 3 && zz() < .35 ? [zz() < .5 ? 7.75 + zz() * .4 : 4.75 + zz() * .4, 1 + zz() * 1.5] : null;   // Haus: auf halber Höhe an Mauer oder Hauswand
      const mk = () => { const welt = welten[wi](), r = lage(p, welt, seite ? [seite[0], seite[1], z] : [x, welt.height(x, z, 1e3) + R - tief, z], kurs, kipp, v, w, { sanftLanden: an }, roll); r.d.elapsed = 5; if (seit) { r.d.amBodenZuletzt = 5 - seit[0]; r.d.amBodenSeit = 5 - seit[1]; } return { welt, ...r }; };
      const a = mk(), b = mk(), ta = a.welt.check(a.d), tb = b.welt.check(b.d); if (ta !== tb) { fehler = `${i}: check ${ta} ≠ ${tb}`; break; }
      if (!ta) { const vor = werte(b.d), stehtB = B.amBoden(b.d, b.welt, b.vorher); if (!an && (stehtB || !gleichWerte(vor, werte(b.d)))) fehler = `${i}: amBoden mit Schalter aus`; continue; }
      const ra = ALTB.abprallen(a.d, a.welt, a.vorher, ta), rb = B.abprallen(b.d, b.welt, b.vorher, tb); n.je[tb] = (n.je[tb] ?? 0) + 1;
      if (an && b.d.gelandet === true) { n.gelandet++; continue; }
      if (ra !== rb || !gleichWerte(werte(a.d).slice(0, -1), werte(b.d).slice(0, -1))) { fehler = `${i} ${p} Schalter ${an ? 'an' : 'aus'} ${tb}: ${ra} ≠ ${rb}`; break; }
      if (!an) { const vor = werte(b.d); if (B.amBoden(b.d, b.welt, b.vorher) || !gleichWerte(vor, werte(b.d))) { fehler = `${i}: amBoden mit Schalter aus`; break; } }
      n[an ? 'an' : 'aus']++; if (rb) n.weiter++;
    }
    pruefe('Sanft landen: zufällige Berührungen, Schalter aus bitgleich zum Stand vor dem Landen, Schalter an bitgleich, wo nicht gelandet wird', !fehler && n.aus > 1000 && n.an > 1000 && n.gelandet > 150 && n.weiter > 200 && ['Boden', 'Hang', 'Gebäude', 'Mauer', 'Wasser'].every(t => n.je[t] > 50), fehler || n);
  }
  // F. Spielschleife (Schritt, check, abprallen, amBoden), alle Typen: sanft (0,8 m/s, w8.check setzt auf), mit 2 m/s (landen) und bei 6 m/s Seitenwind aufsetzen,
  //    3 s ohne Gas stehen, 2 s Rollen und Nicken auf Anschlag ohne Gas, 1 s Gieren auf Anschlag, dann 1 s Gas: steht still und aufrecht, kippt und hüpft nicht, dreht auf der Stelle, hebt ab
  {
    const aus = {}; let ok = true;
    for (const p of alle) for (const [art, vsoll, mehr] of [['sanft', -.8, {}], ['2 m/s', -2, {}], ['Wind 6 m/s', -1, { wind: 6 }], ['Gaskurve linear', -1, { throttle: 'linear' }]]) {
      const cfg = cfgVon(p, mehr), d = new NEU.v8(cfg), welt = flach(), vorher = new THREE.Vector3(), R = D[p].radius, regel = sinkRegler(d, cfg, 40); welt.radius = R; d.reset([0, R + .8, 0, 40]);
      let ende = '', k = 0, sinken = 0; for (; k < 360 * 6 && !ende && !d.gelandet; k++) { sinken = -d.v.y; ende = spielSchritt(B, d, welt, regel(vsoll), vorher); }
      // über: landen (abprallen, 2 mm über dem Boden) oder schon w8.check (bis 1,65 m/s Sinken, 0 mm)
      const ort = d.p.clone(), seitlich = () => Math.hypot(d.p.x - ort.x, d.p.z - ort.z), r = { ende, landung: +(k / 360).toFixed(2), sinken: +sinken.toFixed(2), ueber: d.p.y - R > .001 ? 'landen' : 'w8.check', gelandet: !!d.gelandet };
      let hoch = 0, ny = 1, v = 0; const halten = (hebel, n) => { for (let i = 0; i < n && !ende; i++) { ende = spielSchritt(B, d, welt, hebel, vorher); hoch = Math.max(hoch, d.p.y - R); ny = Math.min(ny, d.normal.y); v = Math.max(v, d.v.length()); } };
      halten([0, -1, 0, 0], 360 * 3); r.stehen = { ende, seitlich: seitlich(), hoch: +hoch.toFixed(4), ny, v };
      halten([0, -1, 1, 1], 360 * 2); r.sticks = { ende, seitlich: seitlich(), hoch: +hoch.toFixed(4), ny, v };
      // Gieren: Winkel Schritt für Schritt aufsummiert, soll mindestens die Hälfte der Gierrate des Modus (Acro: Einstellung yaw, mit Hilfe: Profil, Mini 3 Cine 30°/s)
      let gedreht = 0; for (let i = 0; i < 360 && !ende; i++) { const vor = nase(d.q); halten([1, -1, 0, 0], 1); gedreht += Math.atan2(Math.sin(nase(d.q) - vor), Math.cos(nase(d.q) - vor)); }
      const gierSoll = NEU.R3[p].speed ? NEU.R3[p].yaw : cfg.yaw; r.gieren = { ende, grad: Math.round(Math.abs(gedreht) / GRAD), soll: gierSoll, seitlich: seitlich(), ny };
      for (let i = 0; i < 360 && !ende; i++) ende = spielSchritt(B, d, welt, [0, 1, 0, 0], vorher); r.gas = { ende, hoch: +(d.p.y - R).toFixed(2), gelandet: !!d.gelandet };
      const gut = !ende && r.gelandet && r.stehen.seitlich === 0 && r.stehen.hoch <= .0021 && r.stehen.v === 0 && ny === 1 && r.sticks.seitlich === 0 && r.sticks.hoch <= .0021 && r.gieren.grad >= r.gieren.soll / 2 && r.gieren.seitlich === 0 && r.gas.hoch > .5 && !r.gas.gelandet && (r.sinken <= 1.65 || r.ueber === 'landen');
      ok &&= gut; if (!gut || (art === 'sanft' && ['acro', 'whoop', 'miniN'].includes(p))) aus[p + ' ' + art] = r;
      if (art === '2 m/s') (aus['Aufsetzen mit 2 m/s'] ??= {})[p] = `${r.sinken} m/s ${r.ueber}`;
    }
    pruefe('Am Boden: alle Typen landen sanft, mit 2 m/s und bei Wind, stehen ohne Gas still, kippen und hüpfen bei Sticks auf Anschlag nicht, drehen beim Gieren auf der Stelle, heben mit Gas ab',
      ok && Object.values(aus['Aufsetzen mit 2 m/s']).filter(e => e.endsWith('landen')).length >= 9, aus);
  }
  // G. Am Hang 15° stehen bleiben (kein Rutschen), mit wenig Gas abheben (5″ Freestyle, Federkurve 0,05 über der Mitte: 10 % mehr Schub als Gewicht), Mini 3 Normal mit Höhenhebel
  {
    const aus = {};
    for (const [name, p, welt, hebel] of [['Hang 15° acro', 'acro', hang(15), [0, 1, 0, 0]], ['wenig Gas acro', 'acro', flach(), [0, .05, 0, 0]], ['Hang 15° miniN', 'miniN', hang(15), [0, 1, 0, 0]], ['Hang 15° whoop', 'whoop', hang(15), [0, .4, 0, 0]]]) {
      const cfg = cfgVon(p), d = new NEU.v8(cfg), vorher = new THREE.Vector3(), R = D[p].radius, regel = sinkRegler(d, cfg, 0); welt.radius = R; d.reset([2, welt.height(2, 0) + R + .6, 0, 0]);
      let ende = '', k = 0; for (; k < 360 * 6 && !ende && !d.gelandet; k++) ende = spielSchritt(B, d, welt, regel(-.8), vorher);
      const ort = d.p.clone(); for (let i = 0; i < 360 * 3 && !ende; i++) ende = spielSchritt(B, d, welt, [0, -1, 0, 0], vorher);
      const weg = d.p.distanceTo(ort); let t = 0; for (; t < 360 * 3 && !ende && d.p.y - R - welt.height(d.p.x, d.p.z) < .3; t++) ende = spielSchritt(B, d, welt, hebel, vorher);
      aus[name] = { ende, gelandet: k < 360 * 6, weg: +weg.toFixed(6), abheben: +(t / 360).toFixed(2) };
    }
    pruefe('Am Boden: steht am Hang 15° ohne zu rutschen, hebt auch mit wenig Gas ab (0,3 m in unter 3 s)', Object.values(aus).every(e => !e.ende && e.gelandet && e.weg < .0021 && e.abheben < 3), aus);
  }
  // H. Schalter aus in der Spielschleife: sanft aufsetzen (w8.check wie bisher), 1 s stehen, dann Rollen auf Anschlag. Schritt für Schritt bitgleich zum Stand vor dem Landen
  //    (alte Schleife ohne amBoden), der 5″ Freestyle kippt wie bisher um (Absturz „Boden“)
  {
    const aus = {}; let ok = true;
    for (const p of ['acro', 'race', 'whoop', 'cinewhoop', 'miniN', 'fpvS']) {
      const mk = () => { const cfg = cfgVon(p, { sanftLanden: false }), d = new NEU.v8(cfg), welt = flach(); welt.radius = D[p].radius; d.reset([0, D[p].radius + .8, 0, 40]); return { d, welt, vorher: new THREE.Vector3(), regel: sinkRegler(d, cfg, 40) }; };
      const a = mk(), b = mk(); let ea = '', eb = '', i = 0, abw = null;
      for (; i < 360 * 6 && !ea && !eb && abw === null; i++) {
        const hebel = i < 360 * 2 ? a.regel(-.8) : i < 360 * 3 ? [0, -1, 0, 0] : [0, -1, 1, 0];
        ea = spielSchritt(ALTB, a.d, a.welt, hebel, a.vorher); eb = spielSchritt(B, b.d, b.welt, hebel, b.vorher);
        if (!gleichWerte(werte(a.d).slice(0, -1), werte(b.d).slice(0, -1)) || b.d.gelandet !== undefined) abw = i;
      }
      aus[p] = { alt: ea || 'fliegt', neu: eb || 'fliegt', t: +(i / 360).toFixed(2), abweichung: abw }; ok &&= abw === null && ea === eb;
    }
    pruefe('Schalter aus: Spielschleife Schritt für Schritt bitgleich zum Stand vor dem Landen, der 5″ Freestyle kippt am Boden wie bisher um', ok && aus.acro.alt === 'Boden', aus);
  }
  // Welten der Gegenprüfung: Ufer (Wasser für x < 0 auf 0 m, Land ab x = 0 mit 20°), Felswand wie im Höhenraster (bis x = 0 eben, dann 87° bis 10 m;
  // welt.height wie src/berlin.js der Höchstwert aus Mitte und den Punkten im Abstand R, Normale und Neigung unter der Mitte)
  const ufer = () => {
    const w = new NEU.w8(), k = Math.tan(20 * GRAD), l = Math.hypot(k, 1), roh = x => x < 0 ? 0 : k * x;
    Object.assign(w, { hub: 7.2, auf: '', art: x => x < 0 ? 1 : 0, normale: x => x < 0 ? [0, 1, 0] : [-k / l, 1 / l, 0], neigung: x => x < 0 ? 0 : 20 }); w.height = x => { w.auf = ''; return roh(x); }; return w;
  };
  const felswand = () => {
    const w = new NEU.w8(), roh = x => x < 0 ? 0 : x < .5 ? 20 * x : 10, l = Math.hypot(20, 1), normale = x => x >= 0 && x < .5 ? [-20 / l, 1 / l, 0] : [0, 1, 0];
    Object.assign(w, { hub: 7.2, auf: '', art: () => 0, normale, neigung: x => Math.acos(normale(x)[1]) / GRAD }); w.height = x => { w.auf = ''; const R = w.radius; return Math.max(roh(x), roh(x + R), roh(x - R)); }; return w;
  };
  // I. Gegenprüfung 25.12.: Dachkante (waagerecht mit 1,5 m/s, Unterseite 1 cm unter der Dachkante, die Hubregel hebt sie aufs Dach) und Ufer (gleitet über dem
  //    Wasser heran, setzt im ersten Schritt über Land auf): landet auf der Fläche, nicht daneben (vorher hielt amBoden sie im Schritt des Aufsetzens am Ort davor
  //    fest: neben dem Dach, über dem Wasser). Gelandet ohne Gas, Rollen und Nicken auf Anschlag bei Rate 800 und 1100 °/s: hebt nicht ab, Kurs und Ort bleiben
  //    (vorher hob sie ab 800 °/s ab und überschlug sich, bei 600 °/s wanderte der Kurs um 9°/s). Felswand langsam von der Seite: Schritt für Schritt wie vor dem
  //    Landen (kein Stehen am Rand der Wand). In landen(): 3 cm Eindringen in einem Schritt bleibt „Hang“ (Hubgrenze), Mitte jenseits der Dachkante bleibt Absturz
  {
    const aus = {}; let ok = true;
    for (const p of ['acro', 'miniN', 'whoop', 'cinewhoop']) {
      const welt = haus(), R = D[p].radius, d = new NEU.v8(cfgVon(p)), vorher = new THREE.Vector3(); welt.radius = R; d.reset([5 + R + .003, 10 + 1e-6 + R - .01, 0, 0]); d.v.set(-1.5, 0, 0); d.speed = 1.5;
      let ende = ''; for (let i = 0; i < 720 && !ende; i++) ende = spielSchritt(B, d, welt, [0, 0, 0, 0], vorher);
      aus['Dachkante ' + p] = { ende, x: +d.p.x.toFixed(4), unterseite: +(d.p.y - R - 10).toFixed(4), gelandet: !!d.gelandet };
      ok &&= !ende && d.gelandet === true && d.p.x < 5 && Math.abs(d.p.y - R - 10) < 1e-3;
    }
    for (const p of ['acro', 'race']) {
      const welt = ufer(), R = D[p].radius, d = new NEU.v8(cfgVon(p)), vorher = new THREE.Vector3(); welt.radius = R; d.reset([-.002, R + .0003, 0, -90]); d.v.set(1.5, 0, 0); d.speed = 1.5;
      let ende = ''; for (let i = 0; i < 1080 && !ende; i++) ende = spielSchritt(B, d, welt, [0, -1, 0, 0], vorher);
      aus['Ufer ' + p] = { ende, x: +d.p.x.toFixed(4), gelandet: !!d.gelandet }; ok &&= !ende && d.gelandet === true && d.p.x >= 0;
    }
    for (const p of ['acro', 'race', 'whoop']) for (const rate of [800, 1100]) {
      const welt = flach(), R = D[p].radius, d = new NEU.v8(cfgVon(p, { rate, expo: 0 })), vorher = new THREE.Vector3(); welt.radius = R; d.reset([0, R, 0, 40]);
      let ende = ''; for (let i = 0; i < 360 && !ende; i++) ende = spielSchritt(B, d, welt, [0, -1, 0, 0], vorher);
      const ort = d.p.clone(); let hoch = 0, kurs = 0, alt = nase(d.q);
      for (let i = 0; i < 720 && !ende; i++) { ende = spielSchritt(B, d, welt, [0, -1, 1, 1], vorher); hoch = Math.max(hoch, d.p.y - R); const k = nase(d.q); kurs += Math.atan2(Math.sin(k - alt), Math.cos(k - alt)); alt = k; }
      aus[`Rate ${rate} ${p}`] = { ende, hochMm: +(hoch * 1000).toFixed(3), kursGrad: +(kurs / GRAD).toFixed(4), weg: +d.p.distanceTo(ort).toFixed(6) };
      ok &&= !ende && d.gelandet === true && hoch < 1e-4 && Math.abs(kurs) < 1e-6 && d.p.distanceTo(ort) < 1e-9;
    }
    for (const [name, p, h, vx] of [['1 m hoch, 2 m/s', 'acro', 1, 2], ['1 m hoch, 1 m/s', 'acro', 1, 1], ['1 m hoch, 1 m/s', 'miniN', 1, 1], ['0,3 m hoch, 0,5 m/s', 'race', .3, .5]]) {
      const mk = () => { const welt = felswand(), R = D[p].radius, d = new NEU.v8(cfgVon(p)); welt.radius = R; d.reset([-.6, h + R, 0, -90]); d.v.set(vx, 0, 0); d.speed = vx; return { d, welt, vorher: new THREE.Vector3() }; };
      const a = mk(), b = mk(); let ea = '', eb = '', i = 0, abw = null;
      for (; i < 1080 && !ea && !eb && abw === null; i++) {
        ea = spielSchritt(ALTB, a.d, a.welt, [0, 0, 0, 0], a.vorher); eb = spielSchritt(B, b.d, b.welt, [0, 0, 0, 0], b.vorher);
        if (!gleichWerte(werte(a.d).slice(0, -1), werte(b.d).slice(0, -1)) || b.d.gelandet === true) abw = i;
      }
      aus[`Felswand ${name} ${p}`] = { alt: ea || 'fliegt', neu: eb || 'fliegt', t: +(i / 360).toFixed(3), abweichung: abw }; ok &&= abw === null && ea === eb;
    }
    const R = D.acro.radius, fall = (welt, ort) => { const { d, vorher } = lage('acro', welt, ort, 0, 0, [0, -2, 0]), t = welt.check(d); return [t, !!t && B.abprallen(d, welt, vorher, t), !!d.gelandet].join(); };
    const f = aus.landen = { hub3cm: fall(hang(15), [1, Math.tan(15 * GRAD) + R - .03, 0]), hub1cm: fall(hang(15), [1, Math.tan(15 * GRAD) + R - .01, 0]), kanteMitteDraussen: fall(haus(), [5 + R / 2, 10 + 1e-6 + R - .003, 0]), kanteMitteDrinnen: fall(haus(), [5 - R / 2, 10 + 1e-6 + R - .003, 0]) };
    ok &&= f.hub3cm === 'Hang,false,false' && f.hub1cm === 'Boden,true,true' && f.kanteMitteDraussen === 'Gebäude,false,false' && f.kanteMitteDrinnen === 'Gebäude,true,true';
    pruefe('Gegenprüfung: landet an Dachkante und Ufer auf der Fläche, steht bei Rate 800 und 1100 °/s ohne Abheben und Kursdrift, Felswand wie vorher, Hubgrenze und Mitte jenseits der Kante bleiben Absturz', ok, aus);
  }
  // J. Lehrer wie Spiel (Schalter an): Drohne 3 mm in der Fläche, Sinken 1 bis 2,6 m/s, entlang 0 bis 3,1 m/s, Acro auch 20° und 35° gekippt, auf Boden, Hang 15°,
  //    Dach, Hang 35° und Wasser. Spiel: w8.check, dann abprallen (darin landen). Lehrer: Vorschau.treffer mit dem Sicherheitsabstand der Flugbahn (0,25 m).
  //    Beide müssen gleich entscheiden: Landung oder Absturz (auch auf dem Dach: der Sicherheitsabstand reicht nicht unter eine landbare Fläche)
  {
    const welten = { Boden: flach, 'Hang 15°': () => hang(15), Dach: haus, 'Hang 35°': () => hang(35), Wasser: () => hang(5, true) }, aus = { gleich: 0, landen: 0, absturz: 0 }, ungleich = [];
    for (const p of ['acro', 'miniN', 'race']) for (const [wn, wf] of Object.entries(welten)) for (const vy of [-1, -2, -2.4, -2.6]) for (const vx of [0, 2, 2.9, 3.1]) for (const kipp of !NEU.R3[p].speed ? [0, 20, 35] : [0]) {
      const cfg = cfgVon(p), mk = () => { const w = wf(), x = wn === 'Dach' ? 0 : 2, r = lage(p, w, [x, w.height(x, 0, 1e3) + D[p].radius - .003, 0], 90, kipp, [vx, vy, 0], [0, 0, 0]); r.d.elapsed = 5; return { w, ...r }; };
      const a = mk(), t = a.w.check(a.d), spiel = t && !B.abprallen(a.d, a.w, a.vorher, t) ? t : '', b = mk(), lehrer = new VN.Vorschau().beginnen(b.d, cfg, NEU.R3[p]).treffer(b.w, .25) || '';
      if (!!spiel === !!lehrer) { aus.gleich++; aus[spiel ? 'absturz' : 'landen']++; } else ungleich.push(`${p} ${wn} Sinken ${-vy} entlang ${vx} gekippt ${kipp}°: Spiel ${spiel || 'landet'}, Lehrer ${lehrer || 'landet'}`);
    }
    pruefe('Lehrer wie Spiel: landen oder Absturz gleich entschieden (Boden, Hang, Dach, steiler Hang, Wasser)', !ungleich.length && aus.landen > 60 && aus.absturz > 60, ungleich.length ? ungleich.slice(0, 8) : aus);
  }
  // K. Lehrer am Boden: Drohne gelandet (1 s sinken lassen), dann Hebel. Rollen und Nicken auf Anschlag ohne Gas (Acro, auf Boden, Hang 15° und Dach), Mini 3 Normal
  //    mit dem rechten Hebel nach vorn 1 m vor der Mauer: Schalter an steht sie (Spiel 2 s, Lehrer sagt nichts voraus), Schalter aus kippt sie wie bisher
  //    (Spiel und Lehrer: Absturz). Vollgas: Spiel und Vorhersage heben ab (nach 1 s über 1 m)
  {
    const aus = {}; let ok = true;
    for (const [name, p, x, kurs, hebel, wf] of [['Rollen und Nicken', 'acro', 0, 40, [0, -1, 1, 1], flach], ['Rollen und Nicken am Hang 15°', 'acro', 2, 40, [0, -1, 1, 1], () => hang(15)], ['Rollen auf dem Dach', 'acro', 0, 40, [0, -1, 1, 0], haus], ['Mini 3 Hebel vor, Mauer 1 m', 'miniN', 6.8, -90, [0, 0, 0, 1], haus], ['Vollgas', 'acro', 0, 40, [0, 1, 0, 0], flach]]) for (const an of [true, false]) {
      const cfg = cfgVon(p, { sanftLanden: an }), welt = wf(), R = D[p].radius, d = new NEU.v8(cfg), vorher = new THREE.Vector3(); welt.radius = R; d.reset([x, welt.height(x, 0, 1e3) + R, 0, kurs]);
      let ende = ''; for (let i = 0; i < 360 && !ende; i++) ende = spielSchritt(B, d, welt, p === 'acro' ? [0, -1, 0, 0] : [0, 0, 0, 0], vorher);
      const gelandet = d.gelandet === true, l = new VN.Lehrer(), t = l.sehen(1 / 60, d, cfg, NEU.R3[p], welt, hebel), y1 = l.voraus.punkte[3 * 9 + 1] - welt.height(x, 0, 1e3);
      for (let i = 0; i < 720 && !ende; i++) ende = spielSchritt(B, d, welt, hebel, vorher);
      const r = aus[`${name} ${an ? 'an' : 'aus'}`] = { gelandet, lehrer: t ? `${t.was} nach ${t.zeit.toFixed(2)} s` : 'nichts', spiel: ende || 'nichts', hoeheNach1s: +y1.toFixed(2) };
      ok &&= ende === '' ? !t : !!t; if (an) ok &&= gelandet;
      if (name === 'Vollgas') ok &&= !ende && !t && y1 > 1; else if (an) ok &&= !ende && !t; else ok &&= !!ende;
    }
    pruefe('Lehrer am Boden: gelandet sagt er weder Kippen noch Weg nach vorn voraus (wie das Spiel), Schalter aus wie bisher Absturz, Vollgas hebt in Spiel und Vorhersage ab', ok, aus);
  }
}
// Modelle: jeder Typ baut, höchstens 3000 Dreiecke, zwei Netze (Körper, Propeller mit Lichtern) und der Schatten, Propeller drehen mit den Motoren
{
  const M = P.modelle(), aus = {}; let ok = true;
  for (const p of Object.keys(D)) {
    const g = M.drohnenModell(p), s = M.drohnenSchatten(p), n = M.dreieckeVon(p), netze = []; g.traverse(o => o.isMesh && netze.push(o.name));
    const u = g.userData.propeller.material.userData.u, vor = [...u.uWinkel.value]; g.userData.drehen([.2, .5, .8, 1], 1 / 60);
    const dreht = u.uWinkel.value.every((w, i) => w !== vor[i]) && u.uTempo.value[3] === 1, box = new THREE.Box3().setFromObject(g).getSize(new THREE.Vector3());
    s.userData.setzen({ p: new THREE.Vector3(0, 1, 0), q: new THREE.Quaternion() }, { height: () => 0 });
    ok &&= n <= 3000 && netze.length === 2 && dreht && Array.isArray(g.userData.propeller.material.userData.u.uWinkel.value) && s.visible && Math.abs(s.material.opacity - .55 * (1 - 1 / 8)) < 1e-9;
    aus[p] = `${n} Dreiecke, ${box.x.toFixed(2)} × ${box.y.toFixed(2)} × ${box.z.toFixed(2)} m`;
  }
  pruefe('Modelle: je Typ höchstens 3000 Dreiecke, 2 Netze + Schatten, Propeller drehen', ok, aus);
}
console.log(schlecht ? `${schlecht} FEHLER` : 'ALLES OK'); process.exitCode = schlecht ? 1 : 0;
