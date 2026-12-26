// Duell, Baustein B2, ohne Browser (docs/2026-12-24-duell-design.md): Gegner (Mitte zwischen zwei Proben, Verzug, Extrapolation mit Deckel, Lage per slerp,
// Sprung beim Wiedereinstieg, Wrack, Schutz und Pause, Bildschirmort vorn, hinten und seitlich), Effekte (Spuren als Bänder mit 400 m/s, Mündungsfeuer, Funken beim Ankommen der Spur, größerer Treffer-Einschlag,
// Explosion, volle Pools) und Ton (still ohne Kontext; mit einem nachgebauten AudioContext Pegel, Dauer und Tonhöhe). Dazu die Zeichenaufrufe der sichtbaren
// Netze (Gegner ≤ 3, Effekte ≤ 3, zusammen ≤ 6) und 1000 Bilder ohne neue Objekte: three-Klassen und Typed Arrays zählen mit, die Pools bleiben dieselben.
// Aufruf: node test/duell_welt.cjs
const path = require('path'), esbuild = require('esbuild'), THREE = require('three');
const wurzel = path.join(__dirname, '..');
let schlecht = 0;
const pruefe = (n, ok, d = '') => { if (!ok) schlecht++; console.log(ok ? 'OK    ' : 'FEHLER', n, typeof d === 'string' ? d : JSON.stringify(d)); };
const nahe = (a, b, e = 1e-9) => Math.abs(a - b) <= e, r3 = v => v.toArray().map(x => +x.toFixed(4));

// three mit zählenden Klassen: Was ein Modul selbst mit new anlegt (auch über clone()), erhöht neu[Name]; ebenso Typed Arrays. three selbst zählt nicht mit
const neu = {}, zaehle = k => { neu[k] = (neu[k] ?? 0) + 1; }, Z3 = { ...THREE };
for (const [k, v] of Object.entries(THREE)) if (typeof v === 'function' && /^[A-Z]/.test(k) && v.prototype) Z3[k] = class extends v { constructor(...a) { super(...a); zaehle(k); } };
const Felder = Object.fromEntries([Float32Array, Float64Array, Uint16Array, Uint32Array, Int32Array, Uint8Array].map(T => [T.name, class extends T { constructor(...a) { super(...a); zaehle(T.name); } }]));
// ESM-Datei als CommonJS: three bleibt außen (die zählende Fassung), auch für three/examples, das mitgebündelt wird
async function esm(datei) {
  const out = await esbuild.build({ entryPoints: [path.join(wurzel, datei)], bundle: true, format: 'cjs', platform: 'neutral', write: false, logLevel: 'error',
    plugins: [{ name: 'three-aussen', setup(b) { b.onResolve({ filter: /^three$/ }, () => ({ path: 'three', external: true })); } }] });
  const m = { exports: {} };
  new Function('module', 'exports', 'require', ...Object.keys(Felder), out.outputFiles[0].text)(m, m.exports, n => n === 'three' ? Z3 : require(n), ...Object.values(Felder));
  return m.exports;
}
// Zeichenaufrufe wie three: jedes sichtbare Mesh, Points oder Line mit Ecken unter o (alle Eltern sichtbar); durchsichtig und beidseitig ohne forceSinglePass
// zeichnet three zweimal (erst Rück-, dann Vorderseite, WebGLRenderer.renderObject)
function aufrufe(o) {
  if (!o.visible) return 0; let n = 0;
  if ((o.isMesh || o.isPoints || o.isLine) && o.material?.visible !== false) {
    const g = o.geometry, c = Math.min(g.drawRange.count, g.index ? g.index.count : g.attributes.position?.count ?? 0), m = o.material;
    if (c > 0) n += m.transparent && m.side === THREE.DoubleSide && !m.forceSinglePass ? 2 : 1;
  }
  for (const k of o.children) n += aufrufe(k); return n;
}

(async () => {
  const start = Date.now();
  const { VERZUG_MS, EXTRAPOLATION_MS } = await esm('src/duell/zustand.js');
  const { Gegner } = await esm('src/duell/gegner.js'), { Effekte, TEMPO, STRICH, SPUREN, FUNKEN, BLITZE, BREITE_EIGEN, BREITE_FREMD, SPUR_MIN, SCHWANZ, BLITZ_MAX, KNALL } = await esm('src/duell/effekte.js');
  const { Ton } = await esm('src/duell/ton.js'), { drohnenModell } = await esm('src/drohne3d.js');
  pruefe('Konstanten aus src/duell/zustand.js', VERZUG_MS === 100 && EXTRAPOLATION_MS === 200 && TEMPO === 400, { VERZUG_MS, EXTRAPOLATION_MS, TEMPO, STRICH });

  // ---------- Gegner ----------
  const szene = new THREE.Scene(), g = new Gegner({ szene, modell: p => drohnenModell(p), profil: 'fpvS' });
  const probe = (k, p, { q = [0, 0, 0, 1], v = [0, 0, 0], m = .5, f = 0 } = {}) => ({ t: 'z', k, p, q, v, m, f });
  const ein = (t, p, o) => g.aufnehmen(probe(t, p, o), t), DT = 1000 / 30;
  // Gegner still an p (eine Probe, Anzeige danach): für Bits und Bildschirmort
  const setze = (p, f = 0, t = 5000) => { g.leeren(); ein(t, p, { f }); g.bild(t + VERZUG_MS + 1, 1 / 60); };
  pruefe('Gegner: ohne Probe unsichtbar, kein Zeichenaufruf', (g.bild(0, 1 / 60), !g.sichtbar && aufrufe(szene) === 0));
  {
    const a = [0, 0, 0], b = [1, 2, 3], v = b.map(x => x / (DT / 1000));
    g.leeren(); ein(1000, a, { v }); ein(1000 + DT, b, { v }); g.bild(1000 + DT / 2 + VERZUG_MS, 1 / 60);
    pruefe('Gegner: Mitte zwischen zwei Proben exakt (Tempo passend)', nahe(g.p.x, .5) && nahe(g.p.y, 1) && nahe(g.p.z, 1.5), r3(g.p));
    g.bild(1000 + DT / 4 + VERZUG_MS, 1 / 60);
    pruefe('Gegner: Viertel ebenso exakt (Hermite mit passendem Tempo = Gerade)', nahe(g.p.x, .25) && nahe(g.p.y, .5) && nahe(g.p.z, .75), r3(g.p));
    g.leeren(); ein(1000, a); ein(1000 + DT, b); g.bild(1000 + DT / 2 + VERZUG_MS, 1 / 60);
    pruefe('Gegner: Mitte exakt auch ohne gesendetes Tempo', nahe(g.p.x, .5) && nahe(g.p.y, 1) && nahe(g.p.z, 1.5), r3(g.p));
    const qb = [0, Math.SQRT1_2, 0, Math.SQRT1_2], soll = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 4);
    g.leeren(); ein(1000, a); ein(1000 + DT, a, { q: qb }); g.bild(1000 + DT / 2 + VERZUG_MS, 1 / 60); const w1 = g.q.angleTo(soll);
    g.leeren(); ein(1000, a); ein(1000 + DT, a, { q: qb.map(x => -x) }); g.bild(1000 + DT / 2 + VERZUG_MS, 1 / 60); const w2 = g.q.angleTo(soll);
    g.leeren(); ein(1000, a); ein(1000 + DT, a, { q: [0, .7071, 0, .7071] }); g.bild(1000 + DT / 2 + VERZUG_MS, 1 / 60); const w3 = g.q.angleTo(soll), l3 = g.q.length();
    pruefe('Gegner: Lage per slerp (Mitte von 0° und 90° um y = 45°, auch mit umgedrehtem Vorzeichen und gerundeten Werten)', w1 < 1e-7 && w2 < 1e-7 && w3 < 2e-4 && nahe(l3, 1, 1e-12), { w1, w2, w3 });
  }
  {
    // 30 Proben/s, Ankunft bis 60 ms verspätet, Anzeige mit 60 Bildern/s: gezeigt wird genau der Zustand von vor VERZUG_MS
    let k = 0, abw = 0, tLetzt = 0, xLetzt = 0, saat = 7; const zuf = () => ((saat = (saat * 16807) % 2147483647) / 2147483647);
    const kommt = []; for (let i = 0; i <= 60; i++) { const t = 1000 + i * DT; kommt.push([t + zuf() * 60, t]); }
    g.leeren();
    for (let j = 1000; j <= 3100; j += 1000 / 60) {
      while (k < kommt.length && kommt[k][0] <= j) { const t = kommt[k][1], x = 10 * (t - 1000) / 1000; ein(t, [x, 5, -3], { v: [10, 0, 0] }); tLetzt = t; xLetzt = x; k++; }
      g.bild(j, 1 / 60); if (j >= 1000 + VERZUG_MS && j - VERZUG_MS <= tLetzt) abw = Math.max(abw, Math.abs(g.p.x - 10 * (j - VERZUG_MS - 1000) / 1000));
    }
    pruefe('Gegner: zeigt den Zustand von vor VERZUG_MS (30 Proben/s, bis 60 ms verspätet, 60 Bilder/s)', abw < 1e-9 && k === kommt.length, { abw, proben: k });
    const bei = ms => (g.bild(tLetzt + VERZUG_MS + ms, 1 / 60), g.p.x - xLetzt);
    const e100 = bei(100), v100 = g.v.x, e200 = bei(EXTRAPOLATION_MS), e1000 = bei(1000), v1000 = g.v.x, e10000 = bei(10000);
    pruefe('Gegner: Strom reißt ab: mit 10 m/s weiter (100 ms → 1 m, 200 ms → 2 m)', nahe(e100, 1, 1e-9) && nahe(e200, 2, 1e-9) && v100 === 10, { e100, e200 });
    pruefe('Gegner: nach EXTRAPOLATION_MS stehen bleiben (Deckel 2 m, Tempo 0)', nahe(e1000, 2, 1e-9) && nahe(e10000, 2, 1e-9) && v1000 === 0, { e1000, e10000, v1000 });
    pruefe('Gegner: ältere oder doppelte Probe wird verworfen', !g.aufnehmen(probe(0, [99, 99, 99]), tLetzt - 50) && !g.aufnehmen(probe(0, [99, 99, 99]), tLetzt) && (g.bild(tLetzt + 2000), nahe(g.p.x - xLetzt, 2, 1e-9)));
  }
  {
    // Sprung: 299 m in 33 ms ist kein Flug. Die Anzeige springt, statt quer durchs Bild zu fliegen
    g.leeren(); ein(1000, [0, 5, 0]); ein(1000 + DT, [1, 5, 0], { v: [30, 0, 0] }); ein(1000 + 2 * DT, [300, 5, 0]);
    let zwischen = 0; for (let j = 1000 + 2 * DT; j < 1400; j += 1000 / 60) { if (j > 1000 + 3 * DT) ein(j, [300, 5, 0]); g.bild(j, 1 / 60); if (g.p.x > 1.5 && g.p.x < 299.5) zwischen++; }
    pruefe('Gegner: Sprung wird gesetzt, nicht durchflogen', zwischen === 0 && nahe(g.p.x, 300), { zwischen, x: g.p.x });
    // Wiedereinstieg 2 m neben dem Wrack: Puffer leer, sofort am neuen Ort und sichtbar
    g.leeren(); for (let i = 0; i < 30; i++) ein(2000 + i * DT, [50, 5, 0], { f: 2 }); g.bild(2000 + 29 * DT + 10, 1 / 60); const wrackSicht = g.sichtbar;
    ein(2000 + 30 * DT, [52, 5, 0], { f: 8 }); g.bild(2000 + 30 * DT + 5, 1 / 60);
    pruefe('Gegner: Ende des Wracks setzt ihn sofort an den neuen Ort', !wrackSicht && g.sichtbar && nahe(g.p.x, 52), { x: g.p.x, wrackSicht });
  }
  {
    setze([0, 0, -20], 0); const normal = aufrufe(szene), hell = g.hof.material.uniforms.uDeck.value;
    setze([0, 0, -20], 2); const wrack = [g.sichtbar, aufrufe(szene)];
    setze([0, 0, -20], 4); const pause = g.hof.material.uniforms.uDeck.value, pauseAuf = aufrufe(szene);
    setze([0, 0, -20], 8); const blink = []; for (let j = 0; j < 1000; j += 20) { g.bild(5000 + VERZUG_MS + j, 1 / 60); blink.push(g.hof.material.uniforms.uDeck.value); }
    setze([0, 0, -20], 1); const feuert = g.f === 1 && g.sichtbar;
    pruefe('Gegner: Modell und Hof = 3 Zeichenaufrufe, Hof voll', normal === 3 && hell === 1, { normal, hell });
    pruefe('Gegner: Wrack (Bit 2) blendet Modell und Hof aus', !wrack[0] && wrack[1] === 0, wrack);
    pruefe('Gegner: Pause (Bit 4) halbhell, Schutz (Bit 8) blinkt', pause === .5 && pauseAuf === 3 && Math.min(...blink) < .3 && Math.max(...blink) === 1, { pause, min: Math.min(...blink), wechsel: blink.filter((b, i) => i && b !== blink[i - 1]).length });
    pruefe('Gegner: f = Bits der jüngsten Probe (feuert)', feuert);
    let schatten = false; szene.traverse(o => { if (o.castShadow) schatten = true; }); pruefe('Gegner: kein Schatten', !schatten);
  }
  {
    // Bildschirmort: iPhone 852 × 393, Sichtfeld 116° quer wie im Spiel
    const B = 852, H = 393, kam = new THREE.PerspectiveCamera(2 * Math.atan(Math.tan(58 * Math.PI / 180) / (B / H)) * 180 / Math.PI, B / H, .065, 1660);
    const ort = (p, rand = 0) => { setze(p); return { ...g.bildschirm(kam, B, H, rand) }; }, w = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) < 1e-6;
    const mitte = ort([0, 0, -20]), schief = ort([-5, 2, -20]), soll = new THREE.Vector3(-5, 2, -20).project(kam);
    pruefe('Bildschirm: vorn in der Mitte, Abstand 20 m', mitte.imBild && nahe(mitte.x, B / 2, 1e-6) && nahe(mitte.y, H / 2, 1e-6) && nahe(mitte.abstand, 20, 1e-9), mitte);
    pruefe('Bildschirm: vorn schräg wie Vector3.project', schief.imBild && nahe(schief.x, (soll.x + 1) / 2 * B, 1e-6) && nahe(schief.y, (1 - soll.y) / 2 * H, 1e-6), schief);
    const faelle = [['vorn rechts außerhalb', [100, 0, -10], o => nahe(o.x, B, 1e-6) && nahe(o.y, H / 2, 1e-6) && w(o.winkel, Math.PI / 2)],
      ['vorn oben außerhalb', [0, 50, -10], o => nahe(o.y, 0, 1e-6) && nahe(o.x, B / 2, 1e-6) && w(o.winkel, 0)],
      ['seitlich rechts (Blick quer)', [20, 0, 0], o => nahe(o.x, B, 1e-6) && w(o.winkel, Math.PI / 2)],
      ['hinten rechts', [5, 0, 20], o => nahe(o.x, B, 1e-6) && nahe(o.y, H / 2, 1e-6) && w(o.winkel, Math.PI / 2)],
      ['hinten links', [-5, 0, 20], o => nahe(o.x, 0, 1e-6) && w(o.winkel, -Math.PI / 2)],
      ['hinten oben', [0, 10, 20], o => nahe(o.y, 0, 1e-6) && w(o.winkel, 0)],
      ['hinten unten', [0, -10, 20], o => nahe(o.y, H, 1e-6) && w(o.winkel, Math.PI)],
      ['genau hinten (Pfeil nach unten)', [0, 0, 20], o => nahe(o.y, H, 1e-6) && nahe(o.x, B / 2, 1e-6) && w(o.winkel, Math.PI)],
      ['hinten rechts oben, Richtung wie im Raum (4 : 3)', [4, 3, 30], o => (nahe(o.x, B, 1e-6) || nahe(o.y, 0, 1e-6)) && nahe((o.x - B / 2) / (H / 2 - o.y), 4 / 3, 1e-6)]];
    for (const [name, p, ok] of faelle) { const o = ort(p); pruefe('Bildschirm: ' + name + ' → Rand', !o.imBild && ok(o), o); }
    const eingerueckt = ort([5, 0, 20], 59); pruefe('Bildschirm: Rand eingerückt (rand = 59 px)', nahe(eingerueckt.x, B - 59, 1e-6) && nahe(eingerueckt.y, H / 2, 1e-6), eingerueckt);
    kam.position.set(10, 2, 5); kam.lookAt(30, 2, 5); const ost = ort([30, 2, 5]), nord = ort([10, 2, -20]);
    pruefe('Bildschirm: gedrehte Kamera (Blick nach Osten): Gegner im Osten mittig, im Norden links', ost.imBild && nahe(ost.x, B / 2, 1e-6) && !nord.imBild && nahe(nord.x, 0, 1e-6) && w(nord.winkel, -Math.PI / 2), { ost, nord });
  }
  {
    const alt = g.modell, e0 = alt.userData.entsorgen; let entsorgt = 0; alt.userData.entsorgen = () => { entsorgt++; e0(); };
    const w1 = g.profil('whoop'), w2 = g.profil('whoop'); setze([0, 0, -20]);
    pruefe('Gegner: Profilwechsel tauscht das Modell, das alte gibt frei, gleiches Profil baut nicht neu', w1 !== alt && w2 === w1 && !alt.parent && entsorgt === 1 && g.gruppe.children.length === 2 && aufrufe(szene) === 3, { entsorgt, kinder: g.gruppe.children.length });
  }

  // ---------- Effekte ----------
  const schritte = (e, n) => { for (let i = 0; i < n; i++) e.bild(1 / 60); };
  const sz = new THREE.Scene(), fx = new Effekte({ szene: sz }), st = () => ({ ...fx.stand() }), kopf = i => fx.lPos.array.slice(12 * i + 6, 12 * i + 9), schwanz = i => fx.lPos.array.slice(12 * i, 12 * i + 3);
  pruefe('Effekte: drei Objekte in der Szene, anfangs ohne Zeichenaufruf', sz.children.length === 3 && aufrufe(sz) === 0);
  {
    // additiv, ohne Tiefe zu schreiben, ohne Textur und Schatten; die Puffer bewegen sich, darum ohne Ausschnittprüfung
    const teile = [g.hof, fx.linien, fx.punkte, fx.blitze], textur = m => Object.values(m.uniforms ?? {}).some(u => u.value?.isTexture) || !!m.map;
    pruefe('Hof und Effekte: additiv, depthWrite aus, keine Textur, kein Schatten, ohne Ausschnittprüfung', teile.every(o => o.material.blending === THREE.AdditiveBlending && !o.material.depthWrite && !textur(o.material) && !o.castShadow && !o.frustumCulled));
  }
  const vor = []; for (let i = 0; i < 3; i++) { fx.bild(1 / 60); vor.push(aufrufe(sz)); }
  pruefe('Effekte: die ersten zwei Bilder zeichnen leer mit (Shader übersetzen), danach nichts', vor.join() === '3,3,0', vor);
  {
    fx.schuss([0, 0, 0], [0, 0, -300], false); fx.bild(.075); const k = kopf(0), s = schwanz(0), farbe = fx.lFarbe.array.slice(0, 12);
    pruefe(`Spur: nach 0,075 s Kopf bei 30 m, Schwanz ${STRICH} m dahinter (400 m/s), beide Ecken je Ende gleich`, nahe(k[2], -30, 1e-4) && nahe(s[2], -(30 - STRICH), 1e-4) && nahe(k[0], 0) && nahe(k[1], 0)
      && [0, 1, 2].every(j => fx.lPos.array[j] === fx.lPos.array[3 + j] && fx.lPos.array[6 + j] === fx.lPos.array[9 + j]), { kopf: [...k], schwanz: [...s] });
    pruefe('Spur: fremd #ff6b57 am Kopf, am Schwanz 30 % davon (bleibt bis zum Rohr zu sehen)', SCHWANZ === .3 && nahe(farbe[6], 1, 1e-6) && nahe(farbe[7], .42, 1e-6) && nahe(farbe[8], .341, 1e-6) && nahe(farbe[11], .341, 1e-6)
      && [1, .42, .341, 1, .42, .341].every((c, j) => nahe(farbe[j], c * SCHWANZ, 1e-6)), [...farbe]);
    {
      const m = fx.linien.material, b = fx.lBreite.array.slice(0, 4), r = fx.lRichtung.array.slice(0, 12), seite = [...fx.linien.geometry.attributes.seite.array.slice(0, 4)];
      pruefe('Spur: Band statt Linie (Mesh, 4 Ecken je Spur, beidseitig in einem Durchgang = 1 Aufruf), fremd 0,06 m breit, Richtung an allen Ecken, mindestens 0,35 % der Bildhöhe',
        fx.linien.isMesh && !fx.linien.isLine && m.side === THREE.DoubleSide && m.forceSinglePass === true && b.every(x => nahe(x, BREITE_FREMD, 1e-6)) && BREITE_FREMD === .06 && seite.join() === '-1,1,1,-1'
        && [0, 1, 2, 3].every(e => nahe(r[3 * e + 2], -1, 1e-6)) && m.uniforms.uMin.value === SPUR_MIN && SPUR_MIN === .0035, { b: [...b], seite, uMin: m.uniforms.uMin.value });
      pruefe('Spur: Kern genau in der Bandmitte auch beim Trapez (vQ = seite·w, vW = w, im Fragment vQ / vW)', /vQ = seite \* w; vW = w;/.test(m.vertexShader) && /abs\(vQ \/ vW\)/.test(m.fragmentShader) && !/vQuer/.test(m.vertexShader + m.fragmentShader));
    }
    pruefe('Spur: Kopf leuchtet als Punkt (Points)', fx.pGroesse.array[0] > 0 && aufrufe(sz) === 2, { groesse: +fx.pGroesse.array[0].toFixed(3), aufrufe: aufrufe(sz) });
    // dt je Bild höchstens 0,1 s (wie die Hauptschleife): in echten Bildern weiter. 0,75 s = 300 m, der Schwanz folgt 24 m dahinter (0,81 s)
    schritte(fx, 41); const k2 = kopf(0); schritte(fx, 1); const lebt = st().spuren; schritte(fx, Math.ceil(((300 + STRICH) / TEMPO - (.075 + 42 / 60)) * 60) + 1); const aus = st();
    pruefe('Spur: endet genau in nach und verlischt, wenn der Schwanz dort ist', nahe(k2[2], -300, 1e-4) && lebt === 1 && aus.spuren === 0 && aufrufe(sz) === 0, { k2: [...k2], lebt, aus });
    fx.schuss([0, 0, 0], [0, 0, -300], true); fx.schuss([0, 0, 0], [0, 0, -300], true); fx.bild(.001);
    const a1 = schwanz(1), a2 = schwanz(2), c1 = fx.lFarbe.array.slice(18, 21), b1 = fx.lBreite.array[4]; schritte(fx, 46); const e1 = kopf(1);
    pruefe('Spur: eigene beginnt 0,2 m unter der Kamera, abwechselnd links und rechts, und läuft in nach zusammen', nahe(a1[1], -.2, 1e-3) && nahe(Math.abs(a1[0]), .12, 1e-3) && Math.sign(a1[0]) === -Math.sign(a2[0]) && nahe(e1[0], 0, 1e-4) && nahe(e1[1], 0, 1e-4) && nahe(e1[2], -300, 1e-3), { a1: [...a1], a2: [...a2], e1: [...e1] });
    pruefe('Spur: eigene #d9ff43, 0,03 m breit (am Rohr schmal, weit weg greift die Mindestbreite)', nahe(c1[0], .851, 1e-6) && nahe(c1[1], 1, 1e-6) && nahe(c1[2], .263, 1e-6) && nahe(b1, BREITE_EIGEN, 1e-6) && BREITE_EIGEN === .03, { c1: [...c1], b1 });
    schritte(fx, 60);
  }
  {
    fx.schuss([0, 0, 0], [0, 0, -120], true); fx.einschlag([0, 0, -120]);
    let t = 0, erst = null, an = null; while (t < .5 && !an) { fx.bild(1 / 60); t += 1 / 60; if (st().funken) { erst = t; an = st(); } }
    pruefe('Einschlag: Funken erst, wenn die Spur ankommt (120 m = 0,3 s): 16 Funken, Blitz und Glutschein', erst >= .3 - 1e-9 && erst <= .3 + 1 / 60 + 1e-9 && an.funken === 16 && an.blitze === 2, { erst, an });
    fx.einschlag([5, 5, 5]); fx.bild(.01); const sofort = st();
    pruefe('Einschlag ohne Spur: Funken sofort', sofort.funken === 32, sofort);
    for (let i = 0; i < 60; i++) fx.bild(1 / 60); pruefe('Einschlag: nach 1 s verloschen', st().funken === 0 && aufrufe(sz) === 0, st());
    {
      // Mündungsfeuer: eigener Schuss mit muendung → Stern (Art 3) und Schein am Rohr (0,6 m vor der Kamera, 0,2 m darunter), im ersten Bild voll (Alter 0), nach 0,08 s erloschen
      for (let i = 0; i < 90; i++) fx.bild(1 / 60);
      fx.schuss([0, 0, -.6], [0, 0, -100], true, true); fx.bild(.03); const m0 = st(), arten = [], orte = [], mind = [], alter = [];
      for (let i = 0; i < BLITZE; i++) if (fx.bGroesse.array[4 * i] > 0) { arten.push(fx.bArt.array[4 * i]); orte.push([...fx.bPos.array.slice(12 * i, 12 * i + 3)].map(x => +x.toFixed(3))); mind.push(fx.bMindest.array[4 * i]); alter.push(fx.bl[11 * i + 3]); }
      for (let i = 0; i < 5; i++) fx.bild(1 / 60); const m1 = st();
      pruefe('Mündungsfeuer: Stern und Schein am Rohr, auch weit weg sichtbar (Mindestgröße), nach 0,08 s erloschen', m0.blitze === 2 && arten.sort().join() === '0,3' && orte.every(o => nahe(o[1], -.2, 1e-3) && nahe(Math.abs(o[0]), .12, 1e-3) && nahe(o[2], -.6, 1e-3)) && mind.every(x => x > 0) && alter.every(a => a === 0) && m1.blitze === 0,
        { m0, arten, orte, mind, alter, m1 });
      fx.schuss([0, 0, 0], [0, 0, -100], true); fx.bild(.001); const ohne = st().blitze;
      for (let i = 0; i < 90; i++) fx.bild(1 / 60);
      // Treffer an der Drohne: größer als an der Wand
      fx.einschlag([0, 5, -40], true); fx.bild(.001); const tr = st(), trMind = Math.max(...fx.bMindest.array);
      const artenTr = []; for (let i = 0; i < BLITZE; i++) if (fx.bGroesse.array[4 * i] > 0) artenTr.push(fx.bArt.array[4 * i]);
      // Einschlag und Mündungsfeuer tragen keine Explosions-Kennung (KNALL): nur Explosionen rücken nah dran vor die Kamera, alles andere hat eine Höchstgröße
      const mb = fx.blitze.material;
      pruefe('Blitze: Einschlag mit den Arten 0–2 (ohne Explosions-Kennung), Höchstgröße 15 % der Bildhöhe als Uniform, nur Explosionen rücken vor die Kamera',
        artenTr.length === 3 && artenTr.every(a => a < KNALL) && KNALL === 4 && BLITZ_MAX === .15 && mb.uniforms.uMax?.value === BLITZ_MAX && /knall && groesse > 1\./.test(mb.vertexShader) && /if \(!knall\) g = min\(g, uMax \* m\)/.test(mb.vertexShader),
        { artenTr, KNALL, BLITZ_MAX, uMax: mb.uniforms.uMax?.value });
      pruefe('Mündungsfeuer nur auf Wunsch; Treffer-Einschlag: 24 Funken, heller Blitz (mindestens 1,4 % der Bildhöhe), Feuerball und Ring', ohne === 0 && tr.funken === 24 && tr.blitze === 3 && nahe(trMind, .014, 1e-6), { ohne, tr, trMind });
      for (let i = 0; i < 90; i++) fx.bild(1 / 60);
      fx.schuss([0, 0, 0], [0, 0, -60], true, true); fx.einschlag([0, 0, -60], true); let t2 = 0, an2 = null; while (t2 < .4 && !an2) { fx.bild(1 / 60); t2 += 1 / 60; if (st().funken) an2 = st(); }
      pruefe('Treffer-Einschlag wartet wie an der Wand auf die Spur (60 m = 0,15 s)', t2 >= .15 - 1e-9 && t2 <= .15 + 1 / 60 + 1e-9 && an2?.funken === 24, { t2, an2 });
      for (let i = 0; i < 90; i++) fx.bild(1 / 60);
    }
    fx.explosion([0, 10, 0]); fx.bild(1 / 60); const knall = st(), knallAuf = aufrufe(sz);
    const artenKnall = []; for (let i = 0; i < BLITZE; i++) if (fx.bGroesse.array[4 * i] > 0) artenKnall.push(fx.bArt.array[4 * i]);
    pruefe('Explosion: Blitz, Feuerball und Ring mit Explosions-Kennung (Arten 4, 5, 6)', artenKnall.sort().join() === '4,5,6', { artenKnall });
    let eineSek = null; t = 1 / 60; while (st().aufrufe && t < 3) { fx.bild(1 / 60); t += 1 / 60; if (eineSek === null && t >= 1) eineSek = st(); }
    pruefe('Explosion: Blitz, Feuerball, Druckring, 40 Funken, 18 Trümmer, 2 Zeichenaufrufe', knall.blitze === 3 && knall.funken === 58 && knallAuf === 2, { knall, knallAuf });
    pruefe('Explosion: rund 1 s (Trümmer glühen bis 1,3 s nach)', eineSek?.funken > 0 && t <= 1.32 && aufrufe(sz) === 0, { eineSek, aus: +t.toFixed(3) });
  }
  {
    const arrays = [fx.lPos, fx.lRichtung, fx.lFarbe, fx.lBreite, fx.pPos, fx.pFarbe, fx.pGroesse, fx.bPos, fx.bFarbe, fx.bGroesse, fx.bArt, fx.bMindest, fx.bDrehung].map(a => [a, a.array, a.array.length]);
    let wirft = null; try { for (let i = 0; i < 1000; i++) { fx.schuss([0, 0, 0], [i, 3, -100], i % 2 === 0, true); fx.einschlag([i, 3, -100], i % 3 === 0); } for (let i = 0; i < 100; i++) fx.explosion([i, 0, 0]); fx.bild(1 / 60); } catch (e) { wirft = e; }
    const voll = st(), gleich = arrays.every(([a, ar, l]) => a.array === ar && ar.length === l);
    pruefe('Effekte: volle Pools (1000 Schüsse, 100 Explosionen in einem Bild) überschreiben das Älteste', !wirft && voll.spuren <= SPUREN && voll.funken <= FUNKEN && voll.blitze <= BLITZE && gleich && aufrufe(sz) <= 3, { voll, wirft: wirft?.message ?? null });
    fx.leeren(); fx.bild(1 / 60); fx.bild(1 / 60); pruefe('Effekte: leeren() löscht alles', st().aufrufe === 0 && aufrufe(sz) === 0, st());
  }
  {
    // Gefecht nachgestellt: beide feuern mit 12 Hz, jeder zweite Schuss trifft, jede Sekunde eine Explosion; Gegner und Effekte in einer Szene
    const ganz = new THREE.Scene(), g2 = new Gegner({ szene: ganz, modell: p => drohnenModell(p), profil: 'race' }), fx2 = new Effekte({ szene: ganz });
    let maxG = 0, maxE = 0, maxZ = 0, jetzt = 10000, standGleich = true;
    for (let i = 0; i < 360; i++, jetzt += 1000 / 60) {
      if (i % 2 === 0) g2.aufnehmen(probe(0, [30 * Math.cos(i / 60), 20, -60 + 30 * Math.sin(i / 60)], { f: 1 }), jetzt);
      if (i % 5 === 0) { fx2.schuss([0, 18, 0], [g2.p.x, g2.p.y, g2.p.z], true, true); if (i % 10 === 0) fx2.einschlag([g2.p.x, g2.p.y, g2.p.z], true); fx2.schuss(g2.p, [0, 18, 0], false, true); }
      if (i % 60 === 30) fx2.explosion(g2.p);
      g2.bild(jetzt, 1 / 60); fx2.bild(1 / 60);
      const ag = aufrufe(g2.gruppe), ae = aufrufe(fx2.linien) + aufrufe(fx2.punkte) + aufrufe(fx2.blitze); if (ae !== fx2.stand().aufrufe) standGleich = false;
      maxG = Math.max(maxG, ag); maxE = Math.max(maxE, ae); maxZ = Math.max(maxZ, aufrufe(ganz));
    }
    pruefe('Zeichenaufrufe im Gefecht: Gegner ≤ 3, Effekte ≤ 3, zusammen ≤ 6 (stand() zählt wie die Szene)', maxG <= 3 && maxE <= 3 && maxZ <= 6 && maxZ >= 5 && standGleich, { maxG, maxE, maxZ, standGleich });

    // 1000 Bilder ohne neue Objekte: Nachrichten vorher gebaut, Eingaben als Vector3 aus dem echten three (zählen nicht)
    const kam = new THREE.PerspectiveCamera(72.9, 852 / 393, .065, 1660), von = new THREE.Vector3(0, 18, 0), nach = new THREE.Vector3(), nachrichten = [];
    for (let i = 0; i < 64; i++) nachrichten.push(probe(0, [30 * Math.cos(i / 10), 20, -60 + 30 * Math.sin(i / 10)], { q: [0, Math.sin(i / 20), 0, Math.cos(i / 20)], v: [3, 0, 3], f: i % 16 === 0 ? 9 : 1 }));
    const puffer = [g2.zeiten, g2.proben, fx2.lPos.array, fx2.pPos.array, fx2.bPos.array, fx2.sp, fx2.fu, fx2.bl], kinder = ganz.children.length;
    const lauf = (n, t0) => {
      for (let i = 0; i < n; i++) {
        const j = t0 + i * 1000 / 60; if (i % 2 === 0) g2.aufnehmen(nachrichten[(i >> 1) % 64], j);
        if (i % 5 === 0) { nach.copy(g2.p); fx2.schuss(von, nach, i % 10 === 0, true); fx2.einschlag(nach, i % 10 === 0); fx2.schuss(g2.p, von, false, true); }
        if (i % 60 === 0) fx2.explosion(g2.p);
        g2.bild(j, 1 / 60); fx2.bild(1 / 60); g2.bildschirm(kam, 852, 393, 59);
      }
    };
    lauf(1000, 20000); for (const k of Object.keys(neu)) delete neu[k];
    lauf(1000, 40000);
    const gleich = puffer.every((a, i) => a === [g2.zeiten, g2.proben, fx2.lPos.array, fx2.pPos.array, fx2.bPos.array, fx2.sp, fx2.fu, fx2.bl][i]) && ganz.children.length === kinder;
    pruefe('1000 Bilder (Gegner.bild, Effekte.bild, bildschirm, Schüsse, Einschläge, Explosionen) legen keine Objekte an', !Object.keys(neu).length && gleich, { neu, gleich });
    let frei = 0, entsorgt = 0; const m = g2.modell, e0 = m.userData.entsorgen; m.userData.entsorgen = () => { entsorgt++; e0(); };
    for (const o of [g2.hof, fx2.linien, fx2.punkte, fx2.blitze]) { o.geometry.addEventListener('dispose', () => frei++); o.material.addEventListener('dispose', () => frei++); }
    g2.entfernen(); fx2.entfernen();
    pruefe('entfernen(): alles aus der Szene, Geometrie und Material frei, Modell entsorgt', ganz.children.length === 0 && frei === 8 && entsorgt === 1, { kinder: ganz.children.length, frei, entsorgt });
  }

  // ---------- Ton ----------
  {
    const alle = () => { for (const n of ['schuss', 'treffer', 'getroffen', 'explosion', 'los', 'sieg', 'niederlage']) Ton[n](); Ton.zaehlen(3); Ton.zaehlen(0); Ton.lautstaerke(.3); };
    let wirft = null; try { alle(); Ton.anbinden(null); alle(); Ton.anbinden(undefined, undefined, 2); alle(); Ton.anbinden(() => null); alle(); } catch (e) { wirft = e; }
    pruefe('Ton: ohne Kontext still, kein Fehler', !wirft, wirft?.message ?? '');
    // nachgebauter AudioContext: merkt Knoten, Verbindungen, Zeitpläne; exponentialRamp auf ≤ 0 wirft wie im Browser
    const kontext = (zustand = 'running', kaputt = false) => {
      const fehler = [], quellen = [], gains = [];
      const param = wert => ({ value: wert, min: Infinity, max: -Infinity, merke(v, t) { if (!Number.isFinite(v) || !Number.isFinite(t)) fehler.push('nicht endlich'); this.min = Math.min(this.min, v); this.max = Math.max(this.max, v); },
        setValueAtTime(v, t) { this.merke(v, t); }, linearRampToValueAtTime(v, t) { this.merke(v, t); }, setTargetAtTime(v, t) { this.merke(v, t); }, cancelScheduledValues() {},
        exponentialRampToValueAtTime(v, t) { if (!(v > 0)) { fehler.push('exponentialRamp auf ' + v); throw new RangeError('ungültig'); } this.merke(v, t); } });
      const knoten = art => ({ art, ziele: [], connect(z) { this.ziele.push(z); return z; }, disconnect() { this.ziele.length = 0; } });
      const c = { state: zustand, currentTime: 10, sampleRate: 48000, destination: knoten('ziel'),
        createGain() { const k = knoten('gain'); k.gain = param(1); gains.push(k); return k; },
        createOscillator() { if (kaputt) throw Error('kaputt'); const k = knoten('welle'); k.frequency = param(440); k.start = t => { k.an = t; }; k.stop = t => { k.aus = t; }; quellen.push(k); return k; },
        createBufferSource() { const k = knoten('rauschen'); k.start = t => { k.an = t; }; k.stop = t => { k.aus = t; }; quellen.push(k); return k; },
        createBiquadFilter() { const k = knoten('filter'); k.frequency = param(350); k.Q = param(1); return k; },
        createBuffer(n, l, r) { const d = new Float32Array(l); return { length: l, sampleRate: r, numberOfChannels: n, getChannelData: () => d }; } };
      return { c, fehler, quellen, gains };
    };
    const hoert = (fn, lautstaerke = .5) => {
      const k = kontext(); Ton.anbinden(k.c, k.c.destination, lautstaerke); fn();
      const haupt = k.gains[0], bis = haupt ? k.quellen.map(q => q.aus - k.c.currentTime) : [], nachHaupt = q => { const weg = [q]; while (weg.length) { const n = weg.pop(); if (n === haupt) return true; weg.push(...n.ziele); } return false; };
      const freq = k.quellen.flatMap(q => [q.frequency, ...q.ziele.map(z => z.frequency)]).filter(Boolean);
      return { quellen: k.quellen.length, fehler: k.fehler, haupt: haupt?.gain.value, anZiel: !!haupt?.ziele.includes(k.c.destination), alleAmZiel: k.quellen.every(nachHaupt),
        dauer: Math.max(0, ...bis), alleStop: k.quellen.every(q => Number.isFinite(q.aus)), spitze: Math.max(0, ...k.gains.slice(1).map(x => x.gain.max)),
        fMin: Math.min(...freq.map(f => f.min)), fMax: Math.max(...freq.map(f => f.max)) };
    };
    const s = hoert(() => Ton.schuss()), tr = hoert(() => Ton.treffer()), ge = hoert(() => Ton.getroffen()), ex = hoert(() => Ton.explosion());
    const za = hoert(() => Ton.zaehlen(2)), lo = hoert(() => Ton.zaehlen(0)), si = hoert(() => Ton.sieg()), ni = hoert(() => Ton.niederlage());
    const alleT = [s, tr, ge, ex, za, lo, si, ni];
    pruefe('Ton: alles über einen Hauptregler (Lautstärke 0,5) am Ziel, jede Quelle endet, keine ungültigen Rampen', alleT.every(x => x.quellen > 0 && x.haupt === .5 && x.anZiel && x.alleAmZiel && x.alleStop && !x.fehler.length), alleT.map(x => [x.quellen, x.haupt, x.fehler.length]));
    pruefe('Ton: Pegel maßvoll (jede Hüllkurve ≤ 0,85), alles nach höchstens 1,4 s aus', alleT.every(x => x.spitze <= .85 && x.dauer <= 1.4), alleT.map(x => [+x.spitze.toFixed(2), +x.dauer.toFixed(2)]));
    pruefe('Ton: MG kurz und trocken (≤ 0,1 s), Treffer hell (≥ 2 kHz, ≤ 0,15 s)', s.dauer <= .1 && tr.fMax >= 2000 && tr.dauer <= .15, { schuss: s.dauer, treffer: [tr.fMax, tr.dauer] });
    pruefe('Ton: Explosion tief und lang (bis ≤ 150 Hz, ≥ 0,8 s)', ex.fMin <= 150 && ex.dauer >= .8, { fMin: ex.fMin, dauer: ex.dauer });
    pruefe('Ton: Countdown piept 660 Hz, bei 0 „los“ höher', za.fMax === 660 && lo.fMax === 1320, { zaehlen: za.fMax, los: lo.fMax });
    const zu = kontext('closed'); Ton.anbinden(zu.c); Ton.schuss(); const kaputt = kontext('running', true); Ton.anbinden(kaputt.c); let wirft2 = null;
    try { Ton.schuss(); Ton.explosion(); Ton.sieg(); } catch (e) { wirft2 = e; }
    let spaet = null; const spaeter = kontext(); Ton.anbinden(() => spaet); Ton.schuss(); const vorher = spaeter.quellen.length; spaet = spaeter.c; Ton.schuss();
    pruefe('Ton: geschlossener oder kaputter Kontext bleibt still, später entstehender wird genutzt', zu.quellen.length === 0 && !wirft2 && vorher === 0 && spaeter.quellen.length === 2, { zu: zu.quellen.length, wirft: wirft2?.message ?? null, spaeter: spaeter.quellen.length });
    const k2 = kontext(); Ton.anbinden(k2.c, k2.c.destination, .4); Ton.schuss(); Ton.lautstaerke(.1); Ton.schuss(.3); const leise = hoert(() => Ton.schuss(.3), .5).spitze;
    pruefe('Ton: Lautstärke nachstellbar, fremder Schuss leiser', k2.gains[0].gain.value === .1 && leise < s.spitze, { haupt: k2.gains[0].gain.value, leise, laut: s.spitze });
    Ton.anbinden(null);
  }

  const sek = (Date.now() - start) / 1000;
  pruefe('Laufzeit unter 60 s', sek < 60, sek.toFixed(1) + ' s');
  console.log(schlecht ? schlecht + ' FEHLER' : 'alle Prüfungen bestanden');
  process.exit(schlecht ? 1 : 0);
})().catch(e => { console.log('FEHLER Abbruch', e.stack); process.exit(1); });
