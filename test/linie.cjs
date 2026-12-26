// Ideallinie (src/linie.js): Linien je Karte, Prüfung gegen die Welt, Vorgabe und Uhr, Korridor, Anzeige, Ergebnis und Flugbuch, Tasten, Zeichenaufrufe, Bildrate, Bilder.
// node test/linie.cjs [--site <ordner>] [--nur=rechnung,uhr,korridor,speicher,parcours,ohne_linien,wald,berlin,teufelsberg]   (Mac mini unter ~/drift/sperre.sh; Bilder nach test/bilder/linie)
// In drei Teilen (zuletzt 9 s, 47 s und 70 s ohne Wartezeit an der Sperre): --nur=rechnung,uhr,korridor,speicher,parcours,ohne_linien, --nur=wald (misst die Bildrate,
// daher mit SPERRE_ALLEIN=1) und --nur=berlin,teufelsberg
// Jeder Fall druckt OK oder FEHLER. Rückgabe 1 bei einem FEHLER.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright-core'), { PNG } = require('pngjs'), { server } = require('../tools/server.cjs');
const arg = k => process.argv.find(a => a.startsWith('--' + k + '='))?.slice(k.length + 3) ?? (process.argv.includes('--' + k) ? process.argv[process.argv.indexOf('--' + k) + 1] : undefined);
const wurzel = path.join(__dirname, '..'), site = path.resolve(arg('site') ?? path.join(wurzel, 'site')), nur = arg('nur')?.split(','), ablage = path.join(wurzel, 'test/bilder/linie');
const B = 1280, H = 720, ergebnis = [], PLATZ = { wald: 1, teufelsberg: 2, berlin: 3, parcours: 4 };
const melde = (fall, zustand, text, daten) => { ergebnis.push([fall, zustand]); console.log(`${zustand.padEnd(7)} ${fall.padEnd(24)} ${text}`); if (daten !== undefined) console.log('        ' + JSON.stringify(daten).slice(0, 1200)); };
const will = f => !nur || nur.includes(f);
const start = () => chromium.launch({ executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] });
let port;

// Frische Seite mit Testsignal der RC-N1 (window.hebel, 50-mal je Sekunde). mobil: Handy quer (852 × 393)
async function seite(b, karte, fehler, mobil = false) {
  const c = await b.newContext(mobil ? { viewport: { width: 852, height: 393 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true } : { viewport: { width: B, height: H }, deviceScaleFactor: 1 });
  const p = await c.newPage();
  p.on('pageerror', e => fehler.push(e.message)); p.on('console', m => m.type() === 'error' && fehler.push(m.text().slice(0, 300)));
  await p.addInitScript(platz => {
    if (!sessionStorage.vorbereitet) { localStorage.setItem('drift-1', JSON.stringify({ map: platz, shadow: true, resolution: 90 })); sessionStorage.vorbereitet = 1; }
    window.hebel = [1024, 1024, 1024, 1024, 1024]; setInterval(() => window.driftSignal?.(window.hebel, 50), 20);
  }, PLATZ[karte]);
  await p.goto(`http://127.0.0.1:${port}/index.html?test${karte === 'wald' ? '' : '&map=' + karte}`);
  await p.waitForFunction(platz => window.checkFlight && checkFlight().place === platz && !document.querySelector('#start').disabled, PLATZ[karte], { timeout: 240000 });
  return p;
}
const bild = async (p, name) => { fs.mkdirSync(ablage, { recursive: true }); await p.screenshot({ path: path.join(ablage, name + '.png') }); };
const warte = (p, ms = 250) => p.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(ok))))).then(() => p.waitForTimeout(ms));
const waehle = (p, id, profil) => p.evaluate(([id, profil]) => {
  if (profil) { const e = document.querySelector('#profile'); e.value = profil; e.onchange(); }
  const w = document.querySelector('#linie'); w.value = id; w.onchange();
}, [id, profil]);
const zustand = p => p.evaluate(() => checkFlight().linie);
const anzeige = p => p.evaluate(() => { const t = s => document.querySelector(s)?.textContent ?? null, h = document.querySelector('#linieHud');
  return { sichtbar: !!h && !h.hidden && getComputedStyle(h).display !== 'none', name: t('#linieName'), rest: t('#linieRest'), zeit: t('#linieZeit'), geist: t('#linieGeist'), geistKlasse: document.querySelector('#linieGeist')?.className, abw: t('#linieAbw'), treue: t('#linieTreue'), warnung: document.querySelector('#linieWarnung')?.hidden ? '' : t('#linieWarnung'), ungueltig: h?.classList.contains('ungueltig') }; });
const ergebnisBox = p => p.evaluate(() => { const e = document.querySelector('#linieErgebnis'); return { sichtbar: !!e && !e.hidden, medaille: e?.querySelector('.medaille')?.className, titel: e?.querySelector('strong')?.textContent, text: e?.querySelector('span')?.textContent, klein: e?.querySelector('small')?.textContent, grund: document.querySelector('#reason')?.textContent, kopf: document.querySelector('#paused')?.textContent }; });
// Fliegt die gewählte Linie mit dem Regler aus src/linie.js über das Testsignal, wie ein Mensch mit der Fernsteuerung (versatz: absichtlich daneben)
const reglerAn = (p, versatz = null) => p.evaluate(versatz => {
  clearInterval(window.__regler); const L = flugTest.linie.pruefzugang, r = L.regler(L.wahl(), L.teile().profil, flugTest.modi[flugTest.einstellungen.profile], versatz);
  const roh = x => Math.max(364, Math.min(1684, Math.round(1024 + Math.sign(x) * (Math.abs(x) * 650 + (x ? 10 : 0)))));
  window.__regler = setInterval(() => { if (checkFlight().mode !== 'fly') return; const a = r(flugTest.drohne); window.hebel = [roh(a[0]), roh(a[1]), roh(a[2]), roh(a[3]), 1024]; }, 10);
}, versatz);
const reglerAus = p => p.evaluate(() => { clearInterval(window.__regler); window.hebel = [1024, 1024, 1024, 1024, 1024]; });
const taste = (p, code) => p.keyboard.press(code);
// Bildrate über 2,5 s Spielzeit, gemessen an requestAnimationFrame
const bildrate = p => p.evaluate(() => new Promise(ok => { let n = 0; const a = performance.now(); const f = () => { n++; if (performance.now() - a < 2500) requestAnimationFrame(f); else ok(+(n * 1000 / (performance.now() - a)).toFixed(1)); }; requestAnimationFrame(f); }));
// Anteil der Bildpunkte, die sich zwischen zwei Bildschirmfotos sichtbar unterscheiden (|ΔR| + |ΔG| + |ΔB| > 30)
const unterschied = (a, b) => { let n = 0; for (let i = 0; i < a.data.length; i += 4) if (Math.abs(a.data[i] - b.data[i]) + Math.abs(a.data[i + 1] - b.data[i + 1]) + Math.abs(a.data[i + 2] - b.data[i + 2]) > 30) n++; return n / (a.width * a.height); };
const flugbuchZeile = p => p.evaluate(() => (localStorage.getItem('drift-flugbuch') ?? '').split('\n').filter(Boolean).map(x => JSON.parse(x)).at(-1) ?? null);

(async () => {
  const s = await server(site); port = s.address().port;
  try {
    // ================================================================ Parcours (alter Grafikweg, leicht): Rechnung, Uhr, Korridor, Linie durch die Tore
    if (['rechnung', 'uhr', 'korridor', 'speicher', 'parcours', 'ohne_linien'].some(will)) {
      const b = await start(), fehler = [], p = await seite(b, 'parcours', fehler);
      if (will('rechnung')) {
        const r = await p.evaluate(() => {
          const L = flugTest.linie.pruefzugang, l = { vmax: 10, aquer: 4, along: 2.5, steigen: Infinity, sinken: Infinity };
          // Gerade 100 m aus dem Stand: 4 s Anfahren auf 20 m, dann 80 m mit 10 m/s = 12 s
          const gerade = L.kurveBauen([[0, 5, 0], [0, 5, -100]]), tg = L.tempoProfil(gerade, l, 0).zeit;
          // Kreis mit 50 m (Stützpunkte alle 5,4°, dazwischen weicht die Kurve um weniger als 1 % ab): Krümmungsradius aus den Proben, Kurventempo √(aquer · R)
          const kreis = L.kurveBauen(Array.from({ length: 61 }, (_, i) => [50 * Math.sin(i / 60 * 2 * Math.PI * .9), 5, -50 * Math.cos(i / 60 * 2 * Math.PI * .9)])), m = kreis.n >> 1, vk = L.tempoProfil(kreis, { ...l, vmax: 30 }, 14.14).v[m];
          // Steigen begrenzt das Tempo in einer fast senkrechten Linie (fpvS: 15 m/s, geteilt durch den Sinus der Steigung)
          const hoch = L.kurveBauen([[0, 5, 0], [0, 105, -1], [0, 205, -2]]), lh = L.leistungVon('fpvS'), vh = Math.max(...L.tempoProfil(hoch, lh).v);
          const md = [[105, 100, .7], [105.1, 100, .7], [120, 100, .7], [120.1, 100, .9], [140, 100, .9], [140.1, 100, .9], [90, 100, .59]].map(a => L.medailleVon(...a));
          const ers = Object.fromEntries(Object.entries(L.ERSATZ).map(([k, v]) => [k, [v.vmax, v.aquer, v.along].join('/')]));
          const blatt = L.leistungVon('fpvS', { leistung: { vmax: 30, aquer: 11, along: 9.5 } });
          return { tg: +tg.toFixed(4), R: +kreis.R[m].toFixed(2), vk: +vk.toFixed(2), vh: +vh.toFixed(3), md, ers, blatt };
        });
        const ok = Math.abs(r.tg - 12) < .01 && Math.abs(r.R - 50) < 1 && Math.abs(r.vk - Math.sqrt(200)) < .2 && r.vh <= 15.01 && r.md.join() === 'gold,silber,silber,bronze,bronze,,'
          && r.ers.miniC === '6/3/2' && r.ers.fpvS === '27/10/9' && r.ers.acro === '38/18/16' && r.blatt.vmax === 30 && r.blatt.steigen === 15;
        melde('rechnung', ok ? 'OK' : 'FEHLER', `Gerade ${r.tg} s (soll 12), Kreis R ${r.R} m (soll 50), Kurventempo ${r.vk} m/s (soll 14,14), steil höchstens ${r.vh} m/s, Medaillen ${r.md.join('/')}`, ok ? undefined : r);
      }
      // Uhr und Korridor: eine Probelinie mit gleichmäßigem Tempo abfliegen (360 Schritte je Sekunde wie das Spiel), Sollzeit = Länge / Tempo
      const flug = (versatz, v = 12) => p.evaluate(([versatz, v]) => {
        const L = flugTest.linie.pruefzugang, V = flugTest.drohne.p.constructor, Q = flugTest.drohne.q.constructor;
        const st = L.aufbereiten({ id: 'probe', punkte: [[0, 5, 100], [40, 8, 60], [80, 5, 100], [120, 12, 60], [160, 5, 0], [120, 6, -40]], radius: 4 }, 'probe'), k = st.kurve;
        const lauf = new L.Lauf(st, L.tempoProfil(k, L.leistungVon('fpvN'))), q = new Q(), a = new V(), b = new V(), t0 = new V(k.tan[0], k.tan[1], k.tan[2]), n = k.n - 1, t1 = new V(k.tan[3 * n], k.tan[3 * n + 1], k.tan[3 * n + 2]);
        const ort = (s, aus) => { if (s < 0) return L.punktBei(k, 0, aus).addScaledVector(t0, s); if (s > k.laenge) return L.punktBei(k, k.laenge, aus).addScaledVector(t1, s - k.laenge);
          L.punktBei(k, s, aus); for (const w of versatz) if (s >= w[0] && s <= w[1]) aus.y += w[2]; return aus; };
        const dt = 1 / 360; let t = 0, ziel = null; ort(-3, a);
        for (let s = -3; s < k.laenge + 4; s += v * dt) { t += dt; ort(s + v * dt, b); if (lauf.schritt(a, b, t - dt, t, q)) ziel = t; if (Math.round(t / dt) % 6 === 0) lauf.fortschritt(b, 6 * dt); a.copy(b); }
        return { laenge: k.laenge, soll: k.laenge / v, zeit: lauf.zeit, zustand: lauf.zustand, gueltig: lauf.gueltig, grund: lauf.grund, treue: +lauf.treue.toFixed(3), ringe: st.ringe.length, geist: lauf.geist.length / 7, ziel };
      }, [versatz, v]);
      if (will('uhr')) {
        const r = await flug([]), r2 = await flug([], 20);
        const ok = r.zustand === 'ziel' && r.gueltig && Math.abs(r.zeit - r.soll) < .002 && Math.abs(r2.zeit - r2.soll) < .002 && r.treue === 1 && Math.abs(r.geist - r.soll * 10) <= 3;
        melde('uhr', ok ? 'OK' : 'FEHLER', `${r.laenge.toFixed(1)} m mit 12 m/s: ${r.zeit?.toFixed(4)} s (soll ${r.soll.toFixed(4)}), mit 20 m/s: ${r2.zeit?.toFixed(4)} s (soll ${r2.soll.toFixed(4)}), Treue ${r.treue}, ${r.ringe} Ringe, Geist ${r.geist} Proben`, ok ? undefined : { r, r2 });
      }
      if (will('korridor')) {
        // 9 m über der Linie um den dritten Ring (Korridor 4 m × 1,5 = 6 m), knapp daneben (5 m) zählt noch, 8 m neben dem Zielring
        const ring = (await p.evaluate(() => flugTest.linie.pruefzugang.aufbereiten({ id: 'probe', punkte: [[0, 5, 100], [40, 8, 60], [80, 5, 100], [120, 12, 60], [160, 5, 0], [120, 6, -40]] }, 'probe').ringe.map(r => r.s)));
        const weit = await flug([[ring[3] - 15, ring[3] + 15, 9]]), knapp = await flug([[ring[3] - 15, ring[3] + 15, 5]]), ziel = await flug([[ring.at(-1) - 20, ring.at(-1) + 9, 8]]);
        const ok = !weit.gueltig && weit.grund === 'Linie verlassen' && weit.zustand === 'ziel' && weit.treue < 1 && knapp.gueltig && knapp.treue < 1 && !ziel.gueltig && ziel.grund === 'Zielring verfehlt';
        melde('korridor', ok ? 'OK' : 'FEHLER', `9 m daneben: ${weit.gueltig ? 'zählt' : weit.grund} (Treue ${weit.treue}), 5 m daneben: ${knapp.gueltig ? 'zählt' : knapp.grund} (Treue ${knapp.treue}), am Ziel vorbei: ${ziel.gueltig ? 'zählt' : ziel.grund}`, ok ? undefined : { weit, knapp, ziel });
      }
      if (will('speicher')) {
        // Bestzeit nur ab 60 % Treue; Geister kompakt (Int16, Base64) und begrenzt: je Karte 8, insgesamt GEIST_ZEICHEN Zeichen, die ältesten gehen zuerst
        const r = await p.evaluate(() => {
          const L = flugTest.linie.pruefzugang, P = 'fpvS', st = { karte: 'probe', id: 'probe' }, warten = () => { const a = performance.now(); while (performance.now() - a < 2); };
          for (const k of [L.SPEICHER, L.GEISTER]) localStorage.removeItem(k);
          const geist = (n, x0 = -1025.37) => Array.from({ length: n * 7 }, (_, i) => { const j = Math.floor(i / 7), c = i % 7; return c === 0 ? +(x0 + j * 2.71).toFixed(2) : c === 1 ? +(40 + Math.sin(j / 9) * 12).toFixed(2) : c === 2 ? +(311.4 - j * 1.93).toFixed(2) : +[.012, -.707, .031, .706][c - 3].toFixed(3); });
          const lauf = (zeit, treue, n = 40) => ({ zeit, vorgabe: 10, treue, geist: geist(n) });
          const folge = [lauf(9, .05), lauf(11, 1), lauf(10.5, .3), lauf(10.8, .9)].map(l => { const m = L.merken(st, P, l); return [m.neu, L.bestzeit(st, P)?.zeit ?? null, !!L.geistVon(st, P)]; });
          const g = geist(2430), gepackt = L.geistPacken(g), zurueck = L.geistEntpacken(JSON.parse(JSON.stringify(gepackt))), abw = Math.max(...g.map((x, i) => Math.abs(x - zurueck[i])));
          const zeichen = { json: JSON.stringify(g).length, kompakt: JSON.stringify(gepackt).length };
          for (const k of [L.SPEICHER, L.GEISTER]) localStorage.removeItem(k);
          for (let i = 0; i < 12; i++) { L.merken({ karte: 'probe', id: 'l' + i }, P, lauf(10, 1)); warten(); }
          const eineKarte = Object.keys(JSON.parse(localStorage.getItem(L.GEISTER))).sort();
          for (let k = 0; k < 10; k++) for (let i = 0; i < 8; i++) { L.merken({ karte: 'k' + k, id: 'l' + i }, P, { ...lauf(10, 1), geist: geist(2430) }); warten(); }
          const alle = localStorage.getItem(L.GEISTER), zuletzt = !!L.geistVon({ karte: 'k9', id: 'l7' }, P), anzahl = Object.keys(JSON.parse(alle)).length;
          let frei = true; try { localStorage.setItem('drift-probe', 'x'.repeat(1e6)); } catch { frei = false; } localStorage.removeItem('drift-probe');      // Platz für Einstellungen und Flugbuch bleibt
          for (const k of [L.SPEICHER, L.GEISTER]) localStorage.removeItem(k);
          return { folge, abw: +abw.toFixed(4), proben: zurueck?.length / 7, zeichen, eineKarte, gesamt: alle.length, grenze: L.GEIST_ZEICHEN, zuletzt, anzahl, frei };
        });
        const folgeOk = JSON.stringify(r.folge) === JSON.stringify([[false, null, false], [true, 11, true], [false, 11, true], [true, 10.8, true]]);
        const ok = folgeOk && r.abw <= .0051 && r.proben === 2430 && r.zeichen.kompakt * 2.2 < r.zeichen.json && r.eineKarte.join() === ['l4', 'l5', 'l6', 'l7', 'l8', 'l9', 'l10', 'l11'].map(i => 'probe/' + i + '/fpvS').sort().join() && r.gesamt <= r.grenze && r.zuletzt && r.frei;
        melde('speicher', ok ? 'OK' : 'FEHLER', `Treue 5 % → keine Bestzeit, 100 % → Bestzeit, 30 % ersetzt nicht: ${folgeOk ? 'ja' : JSON.stringify(r.folge)}; Geist 2430 Proben ${r.zeichen.kompakt} statt ${r.zeichen.json} Zeichen, Abweichung ≤ ${r.abw}; 12 Geister auf einer Karte → ${r.eineKarte.length} (älteste weg), 80 große → ${r.anzahl} mit ${r.gesamt} Zeichen (Grenze ${r.grenze}), neuester da: ${r.zuletzt}, danach noch 1 MB frei: ${r.frei}`, ok ? undefined : r);
      }
      if (will('parcours')) {
        const vor = await p.evaluate(() => ({ wahl: !document.querySelector('#linieWahl').hidden, optionen: [...document.querySelectorAll('#linie option')].map(o => o.textContent) }));
        await waehle(p, 'tormitten', 'fpvS'); await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly'); await reglerAn(p);
        await p.waitForFunction(() => checkFlight().lap > 4, null, { timeout: 30000 }).catch(() => {}); await warte(p); await bild(p, 'parcours_flug');
        const r = await p.evaluate(() => ({ stand: checkFlight().linie, hud: !document.querySelector('#linieHud').hidden, race: !document.querySelector('#race').hidden, lap: checkFlight().lap, next: checkFlight().next, tore: flugTest.linie.pruefzugang.wahl()?.def.punkte.length }));
        await reglerAus(p);
        const ok = vor.wahl && vor.optionen.join('|') === 'Ohne Ideallinie|Ideallinie · Tormitten' && r.stand.anzeige && !r.hud && r.race && r.next > 1 && r.stand.aufrufe >= 2 && r.stand.aufrufe <= 6 && r.tore >= 20;
        melde('parcours', ok ? 'OK' : 'FEHLER', `Wahl „${vor.optionen.join(' / ')}“, Linie durch ${r.tore} Tore, nur Hilfe (eigene Anzeige ${r.hud ? 'an' : 'aus'}, Torrennen ${r.race ? 'an' : 'aus'}, Tor ${r.next}), ${r.stand.aufrufe} Zeichenaufrufe`, ok ? undefined : { vor, r });
      }
      if (will('ohne_linien')) {
        // Karte ohne Liniendatei: Der Muster-Import von esbuild wirft dann sofort; linienVon muss trotzdem ein Promise mit [] liefern und die Karte laden.
        // Danach Cinque Torri (Platz 0) wirklich laden: mit oder ohne src/linien/cinque.js darf das Spiel nicht in den Parcours ausweichen
        const r = await p.evaluate(async () => { const L = flugTest.linie.pruefzugang; let wurf = '', v = null; try { v = L.linienVon('gibt-es-nicht'); } catch (e) { wurf = e.message; } return { wurf, promise: v instanceof Promise, wert: v ? await v.catch(e => 'abgelehnt: ' + e.message) : null }; });
        await p.goto(`http://127.0.0.1:${port}/index.html?test&map=cinque`);
        await p.waitForFunction(() => window.checkFlight && !document.querySelector('#start').disabled && checkFlight().place === 0, null, { timeout: 240000 }).catch(() => {});
        const k = await p.evaluate(() => ({ platz: checkFlight().place, titel: document.querySelector('#title')?.textContent, hinweis: document.getElementById('hinweis')?.hidden === false ? document.getElementById('hinweis').textContent : '', strecken: checkFlight().linie.strecken, wahl: !document.querySelector('#linieWahl').hidden }));
        const ok = !r.wurf && r.promise && Array.isArray(r.wert) && !r.wert.length && k.platz === 0 && !k.hinweis && k.wahl === k.strecken.length > 0;
        melde('ohne_linien', ok ? 'OK' : 'FEHLER', `linienVon ohne Datei: ${r.wurf ? 'wirft „' + r.wurf + '“' : (r.promise ? 'Promise' : 'kein Promise') + ' mit ' + JSON.stringify(r.wert)}; ?map=cinque → Platz ${k.platz} „${k.titel}“, ${k.strecken.length} Linien, Wahl ${k.wahl ? 'da' : 'versteckt'}${k.hinweis ? ', Hinweis „' + k.hinweis + '“' : ''}`, ok ? undefined : { r, k });
      }
      melde('parcours_konsole', fehler.length ? 'FEHLER' : 'OK', `${fehler.length} Konsolenfehler`, fehler.length ? fehler : undefined);
      await b.close();
    }

    // ================================================================ Wald (alter Grafikweg): ganzer Lauf im Spiel, Anzeige, Ergebnis, Bestzeit, Flugbuch, Tasten, Bildrate
    if (will('wald')) {
      const b = await start(), fehler = [], p = await seite(b, 'wald', fehler);
      await waehle(p, 'waldweg', 'fpvS'); await warte(p, 400);
      const menue = await p.evaluate(() => ({ region: document.querySelector('#region').textContent, detail: document.querySelector('#detail').textContent, start: document.querySelector('#launch').hidden, gemerkt: JSON.parse(localStorage.getItem('drift-1')).linien }));
      await bild(p, 'wald_menue');
      melde('wald_menue', /Ideallinie/.test(menue.region) && /Vorgabe 0:1\d,\d\d/.test(menue.detail) && menue.start && menue.gemerkt?.wald === 'waldweg' ? 'OK' : 'FEHLER', `„${menue.region}“, „${menue.detail.slice(-60)}“`, menue);
      // Tempo-Geist aus der Nähe: Wer im Tempo der Vorgabe fliegt, hat ihn 0,5 bis 3 m vor sich. Dort darf er das Bild nicht füllen (unter 2,5 m weg),
      // aus 12 m muss er deutlich zu sehen sein. Kamera auf der Linie, Blick zurück auf den Geist im Startring; Bild mit und ohne Geist vergleichen
      const geistFoto = async (d, an) => {
        await p.evaluate(([d, an]) => { const L = flugTest.linie.pruefzugang, T = L.teile(), c = T.tempo.position, q = L.punktBei(L.wahl().kurve, d, c.clone());
          T.tempo.userData.stoff.uniforms.uDeck.value = an ? 1 : 0; kameraTest([q.x, q.y + .05, q.z], [c.x, c.y, c.z]); }, [d, an]);
        await warte(p, 150); return PNG.sync.read(await p.screenshot());
      };
      const nahGeist = {};
      for (const d of [1.2, 2, 4, 12]) { const mit = await geistFoto(d, true), ohne = await geistFoto(d, false), nochmal = await geistFoto(d, true); nahGeist[d] = { geist: +(unterschied(mit, ohne) * 100).toFixed(3), rauschen: +(unterschied(mit, nochmal) * 100).toFixed(3) }; if (d === 1.2 || d === 12) fs.writeFileSync(path.join(ablage, `wald_geist_${d}m.png`), PNG.sync.write(mit)); }
      await p.evaluate(() => { flugTest.linie.pruefzugang.teile().tempo.userData.stoff.uniforms.uDeck.value = 1; document.querySelector('#linie').onchange(); });
      const nahOk = nahGeist[1.2].geist <= nahGeist[1.2].rauschen + .02 && nahGeist[2].geist <= nahGeist[2].rauschen + .02 && nahGeist[12].geist >= .05 && nahGeist[12].geist > nahGeist[12].rauschen + .04;
      melde('geist_nah', nahOk ? 'OK' : 'FEHLER', `Bildanteil des Tempo-Geists aus 1,2 m ${nahGeist[1.2].geist} %, 2 m ${nahGeist[2].geist} %, 4 m ${nahGeist[4].geist} %, 12 m ${nahGeist[12].geist} % (Rauschen ${nahGeist[1.2].rauschen} %)`, nahOk ? undefined : nahGeist);
      // Ein ganzer Lauf: Start 2 m vor dem Startring, Uhr ab dem Startring, Ziel im Zielring
      await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly');
      const bereit = await zustand(p); await reglerAn(p);
      const proben = []; for (const ms of [1500, 4000, 4500]) { await p.waitForTimeout(ms); proben.push(await anzeige(p)); if (proben.length === 2) await bild(p, 'wald_flug'); }
      const gemessen = { mit: await bildrate(p), stand: await zustand(p) };
      await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 60000 }).catch(() => {});
      await reglerAus(p); await warte(p, 300);
      const lauf = await zustand(p), box = await ergebnisBox(p), modus = await p.evaluate(() => checkFlight().mode);
      const gespeichert = await p.evaluate(() => ({ best: JSON.parse(localStorage.getItem('drift-linien') || '{}'), geist: [(flugTest.linie.pruefzugang.geistVon({ karte: 'wald', id: 'waldweg' }, 'fpvS')?.length ?? 0) / 7], buch: (localStorage.getItem('drift-flugbuch') ?? '').split('\n').filter(Boolean).map(x => JSON.parse(x)).at(-1) }));
      await bild(p, 'wald_ziel');
      const hudOk = proben[0].sichtbar && proben[1].sichtbar && /^0:0\d,\d\d$/.test(proben[1].zeit) && /^[+−±]\d,\d\d s$/.test(proben[1].geist) && /^\d+,\d m$/.test(proben[1].abw) && /^\d+ %$/.test(proben[1].treue) && proben[1].name === 'Waldweg' && /%$/.test(proben[1].rest);
      melde('anzeige', hudOk ? 'OK' : 'FEHLER', `Zeit ${proben[1].zeit}, Geist ${proben[1].geist}, Abstand ${proben[1].abw}, Treue ${proben[1].treue}, Fortschritt ${proben[1].rest}`, hudOk ? undefined : proben);
      const best = gespeichert.best['wald/waldweg/fpvS'], eintrag = gespeichert.buch?.linie;
      const zielOk = modus === 'finish' && bereit.zustand === 'bereit' && lauf.zustand === 'ziel' && lauf.gueltig && lauf.zeit > lauf.vorgabe * .95 && lauf.zeit < lauf.vorgabe * 1.25 && box.sichtbar && /gold|silber|bronze/.test(box.medaille) && /Waldweg/.test(box.grund) && box.kopf === 'Ziel!';
      melde('lauf_im_spiel', zielOk ? 'OK' : 'FEHLER', `Zeit ${lauf.zeit?.toFixed(2)} s, Vorgabe ${lauf.vorgabe} s (${Math.round(lauf.zeit / lauf.vorgabe * 100)} %), Treue ${Math.round(lauf.treue * 100)} %, ${box.medaille}, „${box.titel} · ${box.text}“`, zielOk ? undefined : { lauf, box, modus });
      const speicherOk = best && Math.abs(best.zeit - lauf.zeit) < .002 && best.medaille && gespeichert.geist[0] > lauf.zeit * 9 && eintrag && eintrag.id === 'wald/waldweg' && Math.abs(eintrag.zeit - lauf.zeit) < .01 && eintrag.vorgabe === +lauf.vorgabe.toFixed(2) && eintrag.medaille === best.medaille && eintrag.treue > .6;
      melde('bestzeit_flugbuch', speicherOk ? 'OK' : 'FEHLER', `drift-linien ${JSON.stringify(best)}, Geist ${gespeichert.geist[0]} Proben, Flugbuch linie ${JSON.stringify(eintrag)}`, speicherOk ? undefined : gespeichert);
      // Neustart (R) mit Bestzeit-Geist, dann Pause und „3 s zurück“ (Rücktaste) nach dem Startring: der Lauf zählt nicht mehr
      await taste(p, 'KeyR'); await p.waitForFunction(() => checkFlight().mode === 'fly'); const neu = await zustand(p), boxWeg = !(await ergebnisBox(p)).sichtbar; await reglerAn(p);
      await p.waitForFunction(() => checkFlight().linie.zustand === 'laeuft' && checkFlight().linie.s > 60, null, { timeout: 20000 }).catch(() => {});
      const bestGeist = await p.evaluate(() => flugTest.linie.pruefzugang.teile()?.best.visible);
      await taste(p, 'Escape'); await warte(p, 150); await taste(p, 'Backspace'); await p.waitForFunction(() => checkFlight().mode === 'fly', null, { timeout: 3000 }).catch(() => {}); await warte(p, 400);
      const zurueck = await zustand(p), hudZurueck = await anzeige(p);
      await taste(p, 'Escape'); await warte(p, 200); const pause = await ergebnisBox(p); await reglerAus(p);
      const tastenOk = neu.zustand === 'bereit' && boxWeg && bestGeist && !zurueck.gueltig && zurueck.grund === '3 s zurück' && hudZurueck.ungueltig && /zählt nicht/.test(hudZurueck.warnung) && pause.sichtbar && /zählt nicht/.test(pause.klein);
      melde('tasten', tastenOk ? 'OK' : 'FEHLER', `R: neuer Lauf (${neu.zustand}), Bestzeit-Geist ${bestGeist ? 'fliegt mit' : 'fehlt'}, Rücktaste: „${hudZurueck.warnung}“, Pause: „${pause.klein}“`, tastenOk ? undefined : { neu, zurueck, hudZurueck, pause });
      // Flugmodus in der Pause wechseln: Das Ergebnis zeigt sofort die neue Vorgabe und „zählt nicht“ (nicht erst nach dem Weiterfliegen)
      await taste(p, 'KeyR'); await p.waitForFunction(() => checkFlight().mode === 'fly'); await reglerAn(p);
      await p.waitForFunction(() => checkFlight().linie.zustand === 'laeuft' && checkFlight().linie.s > 80, null, { timeout: 20000 }).catch(() => {});
      await taste(p, 'Escape'); await warte(p, 150); await reglerAus(p);
      const vorWechsel = await ergebnisBox(p);
      await p.evaluate(() => { const e = document.querySelector('#pauseProfile'); e.value = 'fpvN'; e.onchange(); }); await warte(p, 150);
      const nachWechsel = await ergebnisBox(p), standWechsel = await zustand(p), vorgabeN = await p.evaluate(() => flugTest.linie.pruefzugang.uhr(flugTest.linie.pruefzugang.lauf().vorgabe));
      await bild(p, 'wald_modus_pause');
      await p.evaluate(() => { const e = document.querySelector('#pauseProfile'); e.value = 'fpvS'; e.onchange(); });
      const wechselOk = !/zählt nicht/.test(vorWechsel.klein) && /Vorgabe 0:17,\d\d/.test(vorWechsel.klein) && !standWechsel.gueltig && standWechsel.grund === 'Flugmodus gewechselt'
        && /^Flugmodus gewechselt · zählt nicht · Vorgabe /.test(nachWechsel.klein) && nachWechsel.klein.includes('Vorgabe ' + vorgabeN) && !/^0:17/.test(vorgabeN);
      melde('modus_in_pause', wechselOk ? 'OK' : 'FEHLER', `vorher „${vorWechsel.klein}“, nach fpvN „${nachWechsel.klein}“ / „${nachWechsel.text}“`, wechselOk ? undefined : { vorWechsel, nachWechsel, standWechsel, vorgabeN });
      // Bildrate und Zeichenaufrufe: Schwebeflug am Start, einmal mit und einmal ohne den Zeichendurchgang der Linie
      await p.evaluate(() => document.querySelector('#exit').click()); await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly'); await warte(p, 500);
      const mit = await bildrate(p), m = await p.evaluate(() => ({ ...flugTest.linie.pruefzugang.messung }));
      await p.evaluate(() => flugTest.linie.pruefzugang.aus(true)); const ohne = await bildrate(p); await p.evaluate(() => flugTest.linie.pruefzugang.aus(false)); await taste(p, 'Escape');
      const rateOk = m.aufrufe >= 3 && m.aufrufe <= 6 && m.ms < 1.5 && mit >= ohne * .9 && gemessen.mit >= ohne * .85;
      melde('bildrate', rateOk ? 'OK' : 'FEHLER', `${ohne} Bilder/s ohne Linie, ${mit} mit (im Lauf ${gemessen.mit}), Linie ${m.aufrufe} Zeichenaufrufe, ${m.dreiecke} Dreiecke, ${m.ms.toFixed(3)} ms je Bild`, rateOk ? undefined : { ohne, mit, gemessen, m });
      melde('wald_konsole', fehler.length ? 'FEHLER' : 'OK', `${fehler.length} Konsolenfehler`, fehler.length ? fehler : undefined);
      await b.close();
      // Handy quer: Anzeige oben mittig, darf die Torzeit und die Knöpfe nicht verdecken
      const b2 = await start(), f2 = [], p2 = await seite(b2, 'wald', f2, true);
      await waehle(p2, 'waldweg', 'fpvS'); await p2.evaluate(() => document.querySelector('#start').click()); await p2.waitForFunction(() => checkFlight().mode === 'fly'); await reglerAn(p2); await p2.waitForTimeout(3500);
      const messen = () => p2.evaluate(() => { const r = s => { const e = document.querySelector(s); if (!e || e.hidden || getComputedStyle(e).display === 'none') return null; const b = e.getBoundingClientRect(); return b.width ? [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)] : null; };
        return { hud: r('#linieHud'), knoepfe: r('#flightButtons'), status: r('#hud .status'), teile: ['#currentMode', '#time', '#fps', '#cameraTilt'].map(r).filter(Boolean), breite: innerWidth }; });
      const lagen = { normal: await messen() }; await bild(p2, 'mobil_flug');
      // iPhone mit Notch oder Dynamic Island: Rand rund 59 px (env(safe-area-inset-left)), die Statuszeile rückt nach rechts
      await p2.addStyleTag({ content: '.mobile{--edge:59px!important}' }); await warte(p2, 100); lagen.notch = await messen(); await bild(p2, 'mobil_notch');
      await p2.setViewportSize({ width: 812, height: 375 }); await warte(p2, 300); lagen.notch812 = await messen();
      await reglerAus(p2); await b2.close();
      const ueber = (a, c) => a && c && a[0] < c[2] && c[0] < a[2] && a[1] < c[3] && c[1] < a[3];
      const frei = l => l.hud && l.hud[3] < 90 && !ueber(l.hud, l.knoepfe) && !ueber(l.hud, l.status) && !l.teile.some(t => ueber(l.hud, t));
      const mobilOk = Object.values(lagen).every(frei) && !f2.length;
      melde('mobil', mobilOk ? 'OK' : 'FEHLER', Object.entries(lagen).map(([n, l]) => `${n} ${l.breite} px: Anzeige ${JSON.stringify(l.hud)}, Status ${JSON.stringify(l.status)}${frei(l) ? '' : ' VERDECKT'}`).join(' · '), mobilOk ? undefined : { lagen, f2 });
    }

    // ================================================================ Berlin und Teufelsberg (neuer Grafikweg): Linien, Prüfung, Bilder entlang der Linien, Zeichenaufrufe; am Teufelsberg der Korridor im Spiel
    for (const [karte, linien, orte] of [['berlin', ['spree', 'turmsturz'], { spree: [40, 175, 420, 760, 1160, 1420], turmsturz: [10, 120, 260, 520] }], ['teufelsberg', ['radomrunde', 'turmdurchflug'], { radomrunde: [15, 90, 170, 250, 330], turmdurchflug: [30, 52, 62, 140] }]]) {
      if (!will(karte)) continue;
      const b = await start(), fehler = [], t0 = Date.now(), p = await seite(b, karte, fehler);
      const da = await p.evaluate(() => ({ strecken: checkFlight().linie.strecken, neu: checkFlight().grafik?.neu, optionen: [...document.querySelectorAll('#linie option')].map(o => o.textContent) }));
      const geprueft = await p.evaluate(() => { const L = flugTest.linie.pruefzugang, w = flugTest.karte().terrain; return L.strecken().map(st => { const r = L.pruefen(st, w); return { id: r.id, ok: r.ok, min: r.minAbstand, laenge: r.laenge, schlecht: r.schlecht.length, vorgabe: r.vorgabe }; }); });
      const ladeOk = da.neu && linien.every(l => da.strecken.includes(l)) && da.optionen[0] === 'Freiflug' && geprueft.every(g => g.ok);
      melde(karte + '_linien', ladeOk ? 'OK' : 'FEHLER', geprueft.map(g => `${g.id} ${g.laenge} m, frei ≥ ${g.min} m, Vorgabe fpvS ${g.vorgabe.fpvS} s / Mini Normal ${g.vorgabe.miniN} s`).join(' · ') + ` (${((Date.now() - t0) / 1000).toFixed(0)} s geladen)`, ladeOk ? undefined : { da, geprueft });
      let aufrufe = 0;
      for (const id of linien) {
        await waehle(p, id, 'fpvS'); await warte(p, 600); await bild(p, `${karte}_${id}_menue`);
        await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly');
        for (const s of orte[id]) { await p.evaluate(s => flugTest.linie.pruefzugang.vorschau(s, .7), s); await warte(p, 350); await p.evaluate(s => flugTest.linie.pruefzugang.vorschau(s, .7), s); await warte(p, 150); await bild(p, `${karte}_${id}_${String(s).padStart(4, '0')}`); aufrufe = Math.max(aufrufe, await p.evaluate(() => flugTest.linie.pruefzugang.messung.aufrufe)); }
        await taste(p, 'Escape'); await warte(p, 200); await p.evaluate(() => document.querySelector('#exit').click()); await warte(p, 200);
      }
      melde(karte + '_zeichnen', aufrufe >= 3 && aufrufe <= 6 ? 'OK' : 'FEHLER', `Linie mit höchstens ${aufrufe} Zeichenaufrufen je Bild (Budget 6)`);
      if (karte === 'teufelsberg') {
        // Korridor im Spiel: Radom-Runde mit dem Regler, auf dem flachen Schlussstück über den Dächern 9 m über der Linie (Korridor 4 m × 1,5 = 6 m)
        await waehle(p, 'radomrunde', 'fpvS'); await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly');
        await reglerAn(p, { ab: 270, bis: 400, m: 9, hoch: true });
        await p.waitForFunction(() => checkFlight().mode !== 'fly' || checkFlight().linie.s > 360, null, { timeout: 60000 }).catch(() => {});
        const daneben = await zustand(p), hudDaneben = await anzeige(p); await bild(p, 'teufelsberg_verlassen');
        await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 15000 }).catch(() => {}); if (await p.evaluate(() => checkFlight().mode === 'fly')) await taste(p, 'Escape');
        await reglerAus(p); await warte(p, 200); const boxDaneben = await ergebnisBox(p), buchDaneben = (await flugbuchZeile(p))?.linie;
        // Flugbuch: Ein Lauf, der nicht zählt, trägt gueltig: false und den Grund (sonst sähe „Ohne Wertung“ dort aus wie ein Lauf unter der Vorgabe)
        const verlOk = !daneben.gueltig && /Linie verlassen|Zielring verfehlt/.test(daneben.grund) && /Linie verlassen|Zielring verfehlt/.test(hudDaneben.warnung) && hudDaneben.ungueltig && /Ohne Wertung|zählt nicht/.test(boxDaneben.text + boxDaneben.klein)
          && buchDaneben?.gueltig === false && /Linie verlassen|Zielring verfehlt/.test(buchDaneben.grund) && buchDaneben.medaille === null;
        melde('korridor_im_spiel', verlOk ? 'OK' : 'FEHLER', `bei ${daneben.s?.toFixed(0)} m ${daneben.abw?.toFixed(1)} m neben der Linie, Anzeige „${hudDaneben.warnung}“, Ergebnis „${boxDaneben.text}“ / „${boxDaneben.klein}“, Flugbuch ${JSON.stringify(buchDaneben)}`, verlOk ? undefined : { daneben, hudDaneben, boxDaneben, buchDaneben });
        await p.evaluate(() => document.querySelector('#exit').click()); await warte(p, 200);
        // Treue unter 60 %: durchgehend 4,5 m über der Linie (Korridor 4 m, Ringe zählen bis 6 m). Der Lauf zählt, gibt aber weder Medaille noch Bestzeit samt Geist
        await waehle(p, 'radomrunde', 'fpvS'); await p.evaluate(() => document.querySelector('#start').click()); await p.waitForFunction(() => checkFlight().mode === 'fly');
        await reglerAn(p, { ab: -10, bis: 1e9, m: 4.5, hoch: true });
        await p.waitForFunction(() => checkFlight().mode !== 'fly', null, { timeout: 60000 }).catch(() => {}); if (await p.evaluate(() => checkFlight().mode === 'fly')) await taste(p, 'Escape');
        await reglerAus(p); await warte(p, 200);
        const neben = await zustand(p), boxNeben = await ergebnisBox(p), buchNeben = (await flugbuchZeile(p))?.linie;
        const gespNeben = await p.evaluate(() => ({ best: JSON.parse(localStorage.getItem('drift-linien') || '{}')['teufelsberg/radomrunde/fpvS'] ?? null, geist: !!flugTest.linie.pruefzugang.geistVon({ karte: 'teufelsberg', id: 'radomrunde' }, 'fpvS') }));
        const nebenOk = neben.zustand === 'ziel' && neben.gueltig && neben.treue < .6 && !gespNeben.best && !gespNeben.geist && /keine Bestzeit/.test(boxNeben.klein) && /medaille keine/.test(boxNeben.medaille) && buchNeben && buchNeben.medaille === null && buchNeben.gueltig === undefined;
        melde('treue_ohne_bestzeit', nebenOk ? 'OK' : 'FEHLER', `4,5 m über der Linie: ${neben.zustand === 'ziel' ? 'im Ziel' : neben.zustand}, ${neben.gueltig ? 'zählt' : neben.grund}, Treue ${Math.round(neben.treue * 100)} %, „${boxNeben.klein}“, Bestzeit ${gespNeben.best ? 'gespeichert' : 'keine'}, Geist ${gespNeben.geist ? 'gespeichert' : 'keiner'}`, nebenOk ? undefined : { neben, boxNeben, buchNeben, gespNeben });
        await p.evaluate(() => document.querySelector('#exit').click()); await warte(p, 200);
      }
      melde(karte + '_konsole', fehler.length ? 'FEHLER' : 'OK', `${fehler.length} Konsolenfehler`, fehler.length ? fehler : undefined);
      await b.close();
    }
  } finally { s.close(); }
  const schlecht = ergebnis.filter(e => e[1] === 'FEHLER').length;
  console.log(schlecht ? `${schlecht} FEHLER` : 'Alles OK'); process.exit(schlecht ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
