// Prüft Vorausschau und Hebelhilfe an der echten Flugphysik des Spiels, auf der Berlin-Karte und ohne Echtzeit.
// Aufruf: node test/training.cjs [Ordner der gebauten Seite, sonst site] [Zahl der Fälle je Modus, sonst 150]
const path = require('path'), { chromium } = require('playwright-core'), { server } = require('../tools/server.cjs');
const ordner = process.argv[2] ?? 'site', faelle = +(process.argv[3] ?? 150);

// Läuft im Browser. Mensch = sieht den Hinweis, reagiert nach verzug Sekunden, drückt nur in acht Richtungen und trifft die Stärke nicht genau
function pruefung({ modusName, faelle, verzug, saat }) {
  const { Drohne, modi, einstellungen, karte, training } = flugTest, { Lehrer, Vorschau } = training.pruefzugang, welt = karte().terrain, modus = modi[modusName], acro = !modus.speed, cfg = { ...einstellungen, profile: modusName, wind: 0 };
  let s = saat; const zufall = () => (s = s * 16807 % 2147483647) / 2147483647, mal = (a, b) => a + (b - a) * zufall(), DT = 1 / 360;
  const kopie = (d, v) => { for (const k of ['p', 'v', 'q', 'w', 'normal']) d[k].copy(v[k]); d.motors.set(v.motors); for (const k of ['elapsed', 'speed', 'heading', 'hold', 'activeProfile']) d[k] = v[k]; return d; };
  const neu = () => { const d = new Drohne({ ...cfg }); d.reset([0, 50, 0, 0]); return d; };
  // Zufälliger Flug mitten in der Stadt: 1,5 s mit zufälligen Hebeln, damit Lage, Tempo und Drehung zusammenpassen
  const start = () => {
    for (;;) {
      const d = neu(), x = mal(-900, 900), z = mal(-500, 900), y = welt.height(x, z) + mal(6, 45); if (welt.hit(x, y, z, 3)) continue; d.reset([x, y, z, mal(0, 360)]);
      const h = acro ? [mal(-.3, .3), mal(-.1, .5), mal(-.35, .35), mal(.1, .5)] : [mal(-.4, .4), mal(-.3, .3), mal(-1, 1), mal(-.3, 1)], dauer = acro ? mal(.35, 1) : 1.5; let tot = false;
      for (let t = 0; t < dauer + (acro ? mal(.5, 2) : 0) && !tot; t += DT) { if (acro && t > dauer) h[0] = h[2] = h[3] = 0; d.step(h); tot = !!welt.check(d); }
      if (!tot && d.speed > 3) return { d, h };
    }
  };
  const aus = { modus: modusName, fehler1: [], fehler2: [], faelle: 0, allein: 0, gerettet: 0, zuSpaet: 0, vorwarnung: [], ebenNach: [], langsam: [], falsch: 0, gezaehlt: 0, beispiele: [] };
  // 1. Flugbahn gegen echte Physik, mit genau der Annahme der Vorausschau (Roll- und Nickhebel federn zurück)
  const v = new Vorschau(), leer = { height: () => -1e9, hit: () => '' };
  for (let i = 0; i < 300; i++) {
    const { d, h } = start(), hebel = h.slice(); v.beginnen(d, d.cfg, modus).bahn(leer, hebel, 2); const t = kopie(neu(), d), e = hebel.slice();
    for (let n = 1; n <= 720; n++) { if (acro && n % 7.2 < 1) { e[2] *= .93; e[3] *= .93; e[0] *= .985; } t.step(e); for (const [bei, ziel] of [[360, aus.fehler1], [720, aus.fehler2]]) if (n === bei) { const k = 3 * (bei / 36 - 1); ziel.push(Math.hypot(v.punkte[k] - t.p.x, v.punkte[k + 1] - t.p.y, v.punkte[k + 2] - t.p.z)); } }
  }
  // 2. Fälle, die ohne Eingriff in 6 s abstürzen: einmal nichts tun, einmal dem Hinweis folgen
  const lehrer = new Lehrer(), hand = [0, 0, 0];
  const fliegen = (von, h0, folgen) => {
    const d = kopie(neu(), von), h = h0.slice(), l = lehrer, sicht = []; l.neu(); let erster = null, gefahr = 0, eben = null, ruhe = 0;
    for (let n = 0; n < 360 * 8; n++) {
      if (n % 6 === 0) {
        l.sehen(1 / 60, d, d.cfg, modus, welt, h); const rat = l.raten(1 / 60, d, d.cfg, modus, welt, h); if (folgen) l.handMessen(1 / 60, rat, h); sicht.push(rat); if (rat?.gefahr && erster === null) erster = { t: n * DT, zeit: l.treffer?.zeit ?? 0 };
        if (folgen) {
          const r = sicht[sicht.length - 1 - Math.round(verzug * 60)], ziel = h0.slice(); if (acro) ziel[0] = ziel[2] = ziel[3] = 0;
          if (r && !r.geschafft) {
            ziel[0] = ziel[2] = ziel[3] = 0; if (r.rechts.kraft) { const w = Math.round(Math.atan2(r.rechts.x, r.rechts.y) / (Math.PI / 4)) * Math.PI / 4, k = acro ? .25 + .4 * r.rechts.kraft : 1; ziel[2] = Math.sin(w) * k; ziel[3] = Math.cos(w) * k; }
            if (r.links !== null) ziel[1] = r.links; else if (acro && r.rechts.kraft) ziel[1] = h[1]; else ziel[1] = 0;   // Gas halten, solange die Lage dran ist. Sonst federt der linke Hebel zur Mitte
          } else if (erster && n * DT - erster.t >= verzug) ziel[0] = ziel[1] = ziel[2] = ziel[3] = 0;       // auch das Loslassen braucht die Schrecksekunde
          for (let i = 0; i < 4; i++) h[i] += (ziel[i] - h[i]) * .24;                                     // der Daumen braucht rund 60 ms
        } else if (acro) { h[2] *= .94; h[3] *= .94; h[0] *= .99; }
        if (erster && eben === null && d.normal.y > .985) { ruhe++; if (ruhe > 12) eben = n * DT - erster.t; } else ruhe = 0;
      }
      d.step(h); const t = welt.check(d); if (t === 'Kartenrand') return { ende: null }; if (t) return { ende: t, t: n * DT, erster, tempo: d.speed };
    }
    return { ende: '', erster, eben, tempo: d.speed };
  };
  for (let versuch = 0; aus.faelle < faelle && versuch < faelle * 60; versuch++) {
    const { d, h } = start(), ohne = fliegen(d, h, false); if (!ohne.ende || ohne.t < 1.2) continue; aus.faelle++; aus.allein++;   // unter 1,2 s bis zum Aufprall war der Start unfair
    const mit = fliegen(d, h, true); hand[0] += lehrer.richtig; hand[1] += lehrer.falsch; hand[2] += lehrer.schreck; if (ohne.erster) aus.vorwarnung.push(ohne.t - ohne.erster.t); if (mit.ende === '') { aus.gerettet++; if (mit.eben) aus.ebenNach.push(mit.eben); aus.langsam.push(mit.tempo); }
    else if (aus.beispiele.length < 8) aus.beispiele.push(`${mit.ende} nach ${mit.t?.toFixed(1)} s, gewarnt ${mit.erster ? (mit.t - mit.erster.t).toFixed(1) + ' s vorher' : 'nie'}, Tempo am Anfang ${d.speed.toFixed(0)} am Ende ${mit.tempo?.toFixed(0)} m/s`);
  }
  // 3. Richtung: aus zufälliger Schräglage in freier Luft nur dem Hinweis folgen. Dreht der Hebel wirklich zurück?
  if (acro) for (let i = 0; i < 200; i++) {
    const d = neu(); d.reset([0, 5000, 0, mal(0, 360)]); d.q.multiply(d.rotate.set(mal(-1, 1), mal(-.2, .2), mal(-1, 1), mal(-.6, 1)).normalize()); d.step([0, 0, 0, 0]); const a0 = Math.acos(d.normal.y), h = [0, 0, 0, 0], p = new Vorschau(); if (a0 < .3) continue; aus.gezaehlt++; let t = 0, min = 9;
    for (; t < 4; t += DT) { if (Math.round(t * 360) % 6 === 0) { const r = p.beginnen(d, d.cfg, modus).waagerecht(h), k = r.rechts.kraft ? .2 + .35 * r.rechts.kraft : 0; h[2] += (r.rechts.x * k - h[2]) * .24; h[3] += (r.rechts.y * k - h[3]) * .24; } d.step(h); const a = Math.acos(Math.min(1, d.normal.y)); min = Math.min(min, a); if (a < .17 && d.w.length() < .6) break; }
    if (t >= 4) aus.falsch++; else aus.ebenNach.push(t);
  }
  aus.hand = hand; aus.vorhalt = lehrer.vorhalt; return aus;
}

(async () => {
  const s = await server(path.join(__dirname, '..', ordner)), fehler = [], mitte = (a, q = .5) => a.length ? [...a].sort((x, y) => x - y)[Math.min(a.length - 1, Math.floor(a.length * q))] : NaN, f = (x, n = 2) => x.toFixed(n);
  const b = await chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
  try {
    const modi = (process.env.MODI ?? 'acro miniN miniS fpvS').split(' '), seiten = await Promise.all(modi.map(async () => { const p = await b.newPage({ viewport: { width: 426, height: 196 } }); p.on('pageerror', e => fehler.push(e.message)); await p.goto(`http://127.0.0.1:${s.address().port}/index.html?map=berlin&test`); await p.waitForFunction(() => window.flugTest && window.checkFlight, null, { timeout: 90000 }); return p; }));
    const verzug = +(process.env.VERZUG ?? .4), werte = await Promise.all(modi.map((modusName, i) => seiten[i].evaluate(pruefung, { modusName, faelle, verzug, saat: 11 + i })));
    for (const w of werte) {
      const quote = w.gerettet / w.faelle; console.log(`${w.modus}: Vorhersage nach 1 s auf ${f(mitte(w.fehler1))} m genau (95 % ${f(mitte(w.fehler1, .95))}), nach 2 s ${f(mitte(w.fehler2))} m (95 % ${f(mitte(w.fehler2, .95))})`);
      console.log(`   ${w.faelle} sichere Abstürze: mit Hinweis und ${verzug} s Verzögerung ${w.gerettet} gerettet (${f(quote * 100, 0)} %), Warnung im Mittel ${f(mitte(w.vorwarnung), 1)} s vor dem Aufprall (5 % unter ${f(mitte(w.vorwarnung, .05), 1)} s)` + (w.gezaehlt ? `, aufgerichtet ${w.gezaehlt - w.falsch} von ${w.gezaehlt}, im Mittel nach ${f(mitte(w.ebenNach), 1)} s` : ''));
      if (process.env.BEISPIELE) console.log('   ' + w.beispiele.join('\n   '));
      if (!(mitte(w.fehler1) < 1 && mitte(w.fehler2) < 2)) fehler.push(`${w.modus}: Vorhersage zu ungenau`); if (!(quote >= .8)) fehler.push(`${w.modus}: nur ${f(quote * 100, 0)} % gerettet`); if (w.falsch) fehler.push(`${w.modus}: ${w.falsch} mal nicht aufgerichtet`);
    }
  } finally { await b.close(); s.close(); }
  console.log(fehler.length ? 'FEHLER ' + fehler.join(' | ') : 'ALLES OK'); process.exit(fehler.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
