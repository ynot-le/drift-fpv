// Selbstmessung auf dem echten iPhone: schwebt ohne Berührung und ohne Fernsteuerung und schreibt mit, was ein Bild kostet. Lädt nur mit
// ?messlauf=<name> (App: Startargument --seite "map=berlin&test&messlauf=<name>"). Ergebnisse gehen als "messung;lauf;…" ins Messprotokoll.
//   verlauf   60 s Schweben am Alexanderplatz, alle 2 s eine Zeile: Wann bricht die Bildrate ein?
//   ursache   Schweben, bis sie einbricht. Dann abwechselnd nichts tun (Kontrolle) und 500 ms nicht zeichnen, ohne Berührung, zuletzt um einen Tipp bitten,
//             ohne Pause: Was macht es wieder schnell? Hilft die Ruhe, senkt iOS den Takt nach Dauerlast. Hilft nur der Tipp, hängt es an der Berührung.
//             Reichen 500 ms nicht, folgen zwei Versuche mit 2 s. Im Flug wurde es etwa alle 150 s von selbst wieder schnell, daher die Kontrolle
//   rundflug  fliegt eine feste Strecke ab, unabhängig von den Sticks: ein aufgezeichneter Flug vom 19.12.2026 (22:36 Uhr), danach die drei langsamsten Stellen über den Parks.
//             Zwei Fassungen lassen sich so auf derselben Strecke vergleichen, mit &bisher=laub,seite,sektor kommt das alte Zeichnen dazu
//   wechsel   schwebt und wechselt alle 2 s die Arbeitsweise, vier Runden lang: Läuft die nächste Zeichnung schon, während Grafikchip und Bildübergabe noch
//             am vorigen Bild arbeiten? Danach einmal ohne Anzeigen, mit leerer Szene und ganz ohne Zeichnen: Was kostet allein die Übergabe? Rund 60 s
//   bilder    macht an festen Stellen je ein Bild vom echten Gerät (App: Dokumente/bild_<nr>.jpg) und misst dort 1,2 s lang die Bildzeit
//   hilfen    steht leicht pendelnd vor einer Hauswand, so dass alle Flughilfen zugleich im Bild sind und sich bewegen, und wechselt alle 2 s: ohne, nur Horizont, alle. Was kosten sie an
//             Bildzeit, frisch und nach dem Einbruch? Rund 50 s
//   kosten    Schweben, bis sie eingebrochen ist, dann werden Teile einzeln abgeschaltet: Was spart wie viel?
// Zusätze: &glatt=0 ohne Kantenglättung, &halb nur jedes zweite Bild, &fest=60 feste Schärfe in Prozent, &sekunden=20 kürzer, &ruhe=0,500,p3000 Ruhepausen in ms (0 = Kontrolle, p = Pause des Spiels),
// &tippen=180 so viele Sekunden auf den Tipp warten,
// &vorlauf zeichnet das nächste Bild, während der Grafikchip noch am vorigen arbeitet, &anstoss schickt die Zeichenbefehle sofort los, &deckend Leinwand ohne Durchsicht und Knöpfe ohne Weichzeichner,
// &probe tut so, als wäre die Bildrate eingebrochen, und tippt selbst (zum Prüfen des Ablaufs auf dem Mac).
(() => {
  const param = new URLSearchParams(location.search), name = param.get('messlauf'), warte = ms => new Promise(r => setTimeout(r, ms));
  const schreib = (...w) => { const z = ['messung', 'lauf', name, ...w].join(';'); console.log(z); window.webkit?.messageHandlers?.drift?.postMessage(z); };
  const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t, o) { return g.call(this, t, { ...o, ...(param.get('glatt') === '0' && { antialias: false }), ...(param.has('deckend') && { alpha: false }) }); };
  if (param.has('deckend')) document.head.insertAdjacentHTML('beforeend', '<style>button{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}</style>');
  // Bildabstand und reine JavaScript-Zeit je Bild mitschreiben, nur für Bilder, in denen das Spiel zeichnet. Muss vor dem Spiel laufen
  const bilder = [], js = []; let vor = 0, gezeichnet = false; const raf0 = window.requestAnimationFrame.bind(window), kanal = new MessageChannel(), reihe = [];
  kanal.port1.onmessage = () => { const [f, t] = reihe.shift(); f(t); };
  const art = { vorlauf: param.has('vorlauf'), anstoss: param.has('anstoss') }, raf = f => art.vorlauf ? raf0(t => { reihe.push([f, t]); kanal.port2.postMessage(0); }) : param.has('halb') ? raf0(() => raf0(f)) : raf0(f);
  window.requestAnimationFrame = f => raf(t => { const a = performance.now(); gezeichnet = false; f(t); if (!gezeichnet) return; if (vor) bilder.push(a - vor); vor = a; js.push(performance.now() - a); });
  const q = (l, p) => { const s = [...l].sort((a, b) => a - b); return s.length ? s[Math.min(s.length - 1, Math.floor(s.length * p))].toFixed(1) : ''; }, mittel = l => l.length ? (l.reduce((a, b) => a + b) / l.length).toFixed(2) : '';
  const werte = () => { const w = [q(bilder, .5), q(bilder, .95), mittel(bilder), mittel(js), bilder.length]; bilder.length = js.length = 0; return w; };

  async function los() {
    while (!window.checkFlight || !document.querySelector('#loading').hidden || document.querySelector('#menu').hidden) await warte(100);
    checkFlight(); const karte = window.berlinKarte, zeichnen = karte.zeichnen; let R, start, malen = zeichnen;
    // Die App meldet ohne Fernsteuerung regelmäßig "kein Signal", das würde den Flug anhalten
    const signal = window.driftSignal; hebel = [1024, 1024, 1024, 1024, 1024]; window.driftSignal = () => {}; setInterval(() => signal(hebel, 60), 16);
    karte.zeichnen = (r, k, f) => { R = r; gezeichnet = true; malen(r, k, f); if (art.anstoss) r.getContext().flush(); };
    await warte(500); document.querySelector('#start').click(); start = performance.now();
    // Der Flug beginnt erst, wenn Sticksignale ankommen, und ein langes erstes Bild kann ihn gleich wieder anhalten
    for (let n = 0; !R || checkFlight().mode !== 'fly'; n++) { if (n > 40) throw Error('Der Flug startet nicht: ' + checkFlight().mode); await warte(300); const m = checkFlight().mode; if (m !== 'fly') document.querySelector(m === 'pause' ? '#resume' : '#start').click(); }
    await warte(1200);
    const gl = R.getContext(), sek = () => Math.round((performance.now() - start) / 1000), weiter = () => { if (checkFlight().mode === 'fly') return; schreib('weiter', sek(), document.querySelector('#reason').textContent.trim()); document.querySelector('#resume').click(); vor = 0; };
    schreib('beginn', checkFlight().mode, gl.drawingBufferWidth, gl.drawingBufferHeight, gl.getParameter(gl.SAMPLES) + 'x');
    // Ein langes Einzelbild (neue Shader) hält das Spiel an. Dann weiterfliegen und von vorn messen, sonst stünde hier nichts oder Falsches
    const ruhig = async ms => { for (const bis = performance.now() + ms; performance.now() < bis;) { await warte(Math.min(200, Math.max(1, bis - performance.now()))); if (checkFlight().mode !== 'fly') { weiter(); return false; } } return true; };
    const messe = async (ms, vorlauf = 700) => { for (let n = 0; n < 6; n++) { if (!await ruhig(vorlauf)) continue; werte(); if (await ruhig(ms)) return werte(); } throw Error('Das Spiel hält immer wieder an'); };
    const verlauf = async bis => { werte(); while (sek() < bis) { await warte(2000); weiter(); schreib('verlauf', sek(), ...werte()); } };
    if (name.startsWith('verlauf')) await verlauf(+param.get('sekunden') || 60);
    else if (name === 'wechsel') {
      const stil = document.createElement('style'); stil.textContent = '#hud,#flightButtons{display:none!important}';
      const V = [['normal', {}], ['Vorlauf', { vorlauf: true }], ['Vorlauf mit Anstoß', { vorlauf: true, anstoss: true }], ['Anstoß', { anstoss: true }]], summe = V.map(() => [[], []]);
      const teil = async (was, an) => { Object.assign(art, { vorlauf: false, anstoss: false }, an); const w = await messe(1600, 400); schreib('wechsel', was, sek(), ...w); return +w[2]; };
      for (let r = 0; r < (+param.get('runden') || 5); r++) for (let i = 0; i < V.length; i++) { const n = (i + r) % V.length, ms = await teil(...V[n]); summe[n][+(sek() > 20)].push(ms); }
      document.head.append(stil); await teil('ohne Anzeigen', {}); await teil('ohne Anzeigen, Vorlauf mit Anstoß', { vorlauf: true, anstoss: true }); stil.remove();
      const px = new Uint8Array(4), l = []; malen = (r, k, f) => { const a = performance.now(); zeichnen(r, k, f); const m = performance.now(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); l.push([m - a, performance.now() - a]); }; await teil('synchron', {}); schreib('synchron', mittel(l.map(x => x[0])), mittel(l.map(x => x[1])), l.length);
      const szene = karte.szene, kinder = [...szene.children]; malen = (r, k, f) => { for (const c of kinder) c.visible = false; r.render(szene, k); for (const c of kinder) c.visible = true; }; await teil('leere Szene', {}); malen = () => {}; await teil('gar nicht zeichnen', {}); malen = zeichnen;
      V.forEach(([was], i) => schreib('ergebnis', was, ...summe[i].map(mittel)));
    }
    else if (name === 'hilfen') {
      // Drohne festhalten, mit 14 m/s auf ein Haus in 24 m Entfernung zu: Flugbahn, Marke, Hebel, Satz und Horizont sind dann alle zu sehen
      const { drohne: d, einstellungen: e, training: t, kamera } = flugTest, Dreh = kamera.rotation.constructor, W = Math.PI / 180, V = [['ohne', []], ['nur Horizont', ['horizont']], ['alle', ['horizont', 'flugbahn', 'hebel']]], summe = V.map(() => [[], [], [], []]);
      // Mode 2 ohne Umkehr, wie die Pendel unten gedacht sind (hebel[2] Rollen, hebel[3] Nicken); auch das ohne zu speichern
      Object.assign(e, { belegung: 2, umkehrGieren: false, umkehrSchub: false, umkehrRollen: false, umkehrNicken: false });
      // Lage, Tempo und Hebel pendeln leicht. Stünde alles still, änderte sich an den Anzeigen nichts, und die Messung käme zu günstig heraus
      let n = 0; e.profile = 'acro'; d.p.set(-377, 14, 100); d.v.set(0, 0, -14); d.w.set(0, 0, 0);
      d.step = () => { const s = ++n / 360; d.q.setFromEuler(new Dreh((-22 + 3 * Math.sin(3 * s)) * W, 0, 4 * Math.sin(2 * s) * W, 'YXZ')); d.normal.set(0, 1, 0).applyQuaternion(d.q); d.v.z = -14 + .5 * Math.sin(2.3 * s); d.speed = d.v.length(); hebel[2] = 1024 + Math.round(70 * Math.sin(5 * s)); hebel[3] = 1024 + Math.round(70 * Math.cos(4 * s)); };
      // Schalten ohne zu speichern, sonst blieben die Einstellungen nach der Messung so
      const zeige = namen => { for (const k of ['horizont', 'flugbahn', 'hebel']) e[k] = namen.includes(k); t.zustand('fly'); };
      for (let r = 0; r < (+param.get('runden') || 8); r++) for (let i = 0; i < V.length; i++) { const k = (i + r) % V.length; zeige(V[k][1]); const w = await messe(1500, 400), spaet = +(sek() > 20); schreib('hilfen', V[k][0], sek(), ...w); summe[k][spaet].push(+w[2]); summe[k][2 + spaet].push(+w[3]); }
      V.forEach(([was], i) => schreib('ergebnis', was, ...summe[i].map(mittel)));                          // Bildzeit frisch, Bildzeit später, JavaScript frisch, JavaScript später
    }
    else if (name === 'bilder') {
      // x, Höhe, z, Blickrichtung, Neigung: Start, Parks mit nahen Bäumen, Ufermauer, offene Bahnhofshalle, Schatten im Hof und auf der Straße, Überblick
      const orte = [[115, 43, 30, 255, -6], [-485, 43, 436, 242, -46], [-324, 24, 121, 8, -47], [-324, 5, 121, 20, -4], [525, 5, 952, 85, -24], [-567, 12, -81, 337, -11], [-658, 30, 496, 165, -29], [-60, 8, 40, 225, -4], [-192, 307, 111, 154, -57]];
      let ort = orte[0], knipsen = null;
      malen = (r, k, f) => {
        k.position.set(...ort.slice(0, 3)); k.quaternion.setFromEuler(new k.rotation.constructor(ort[4] * Math.PI / 180, -ort[3] * Math.PI / 180, 0, 'YXZ')); zeichnen(r, k, f);
        if (knipsen) { const d = r.domElement.toDataURL('image/jpeg', .82).split(',')[1]; window.webkit?.messageHandlers?.drift?.postMessage(`bild;${knipsen};${d}`); knipsen = null; }
      };
      for (let i = 0; i < orte.length; i++) { ort = orte[i]; const w = await messe(1200, 900); schreib('ort', i, ...ort, ...w); knipsen = (param.get('bisher') ? 'alt' : 'neu') + i; while (knipsen) await warte(50); vor = 0; }
    }
    else if (name === 'rundflug') {
      // Alle 5,3 s ein Punkt: x, Höhe, z, Blickrichtung und Neigung in Grad
      const P = [[115, 43, 30, 255, -6], [67, 55, 43, 255, -46], [-81, 67, 82, 255, -39], [-251, 63, 66, 256, -35], [-369, 43, 140, 224, -37], [-466, 11, 200, 287, 5], [-534, 34, 132, 262, 6], [-603, 69, 202, 280, -25], [-720, 53, 214, 339, -65],
        [-820, 31, 121, 320, -22], [-934, 12, 57, 376, -56], [-877, 20, 26, 380, -6], [-760, 50, 210, 340, -20], [-637, 82, 405, 324, -42], [-485, 43, 436, 242, -46], [-400, 35, 280, 300, -30], [-324, 24, 121, 368, -47], [-198, 53, 193, 362, 4], [-217, 162, 141, 415, 10]];
      const schild = document.createElement('div'); schild.textContent = 'Messflug läuft von selbst, bitte nicht tippen'; schild.style.cssText = 'position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:99;padding:5px 12px;border-radius:8px;background:#06111b;color:#fff;font:600 13px system-ui;pointer-events:none'; document.body.append(schild);
      const S = 5300, ab = performance.now(), lage = () => Math.min(P.length - 1.001, (performance.now() - ab) / S), alle = [[], []];
      malen = (r, k, f) => {
        const u = lage(), i = Math.floor(u), t = u - i, p = n => P[Math.max(0, Math.min(P.length - 1, i + n))];
        const w = n => { const [a, b, c, d] = [p(-1)[n], p(0)[n], p(1)[n], p(2)[n]]; return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t); };
        k.position.set(w(0), Math.max(3, w(1)), w(2)); k.quaternion.setFromEuler(new k.rotation.constructor(w(4) * Math.PI / 180, -w(3) * Math.PI / 180, 0, 'YXZ')); zeichnen(r, k, f);
      };
      werte(); while (lage() < P.length - 1.01) { await warte(S / 2); weiter(); const spaet = performance.now() - ab > 22000; for (const b of bilder) alle[+spaet].push(b); schreib('verlauf', sek(), ...werte(), lage().toFixed(1), gl.drawingBufferWidth); }
      const rate = l => (1000 * l.length / l.reduce((a, b) => a + b, 0)).toFixed(1); schreib('ergebnis', rate(alle[0]), rate(alle[1]), rate(alle.flat()), q(alle.flat(), .95), q(alle.flat(), .99));
    }
    else if (name === 'ursache') {
      const probe = param.has('probe'), tafel = document.createElement('div'), sag = t => { tafel.textContent = t; tafel.hidden = !t; }, anfang = +(await messe(6000, 1500))[2], frisch = Math.min(anfang, +param.get('schnell') || (param.has('probe') ? 999 : 26));
      tafel.style.cssText = 'position:fixed;left:50%;top:22%;transform:translateX(-50%);z-index:99;padding:14px 22px;border-radius:12px;background:#06111bee;color:#fff;font:600 19px system-ui;text-align:center;pointer-events:none'; sag(''); document.body.append(tafel);
      schreib('ursache', anfang > 30 ? 'schon am Anfang langsam' : 'frisch', sek(), anfang);
      // Eingebrochen heißt: drei Sekunden am Stück brauchen die Bilder mindestens 1,35-mal so lange wie am Anfang
      const einbruch = async () => { for (let mal = 0, bis = sek() + (probe ? 2 : 60); mal < 3;) { if (sek() > bis) return probe; await warte(1000); weiter(); const w = werte(); schreib('verlauf', sek(), ...w); mal = +w[2] > frisch * 1.35 ? mal + 1 : 0; } return true; };
      const zahl = {}, danach = async (art, was, vorher) => { const w = +(await messe(3000, 600))[2], gut = w < frisch * 1.2, z = zahl[art] ??= [0, 0]; schreib('ursache', was, sek(), vorher, w, gut ? 'wieder schnell' : 'bleibt langsam'); z[0] += gut; z[1]++; return gut; };
      if (!await einbruch()) { schreib('ursache', 'kein Einbruch', sek()); zahl['Kein Einbruch'] = ['', '']; }
      else {
        let vorher; const anzeigen = document.createElement('style'); anzeigen.textContent = '#hud,#flightButtons{display:none!important}';
        const ruhen = (param.get('ruhe') || '0,500,0,500').split(','); let half = false;
        for (let i = 0; i < ruhen.length; i++) {
          const pause = ruhen[i][0] === 'p', ms = +ruhen[i].replace('p', ''); if (!await einbruch()) break;
          vorher = +(await messe(1500, 0))[2];
          if (pause) { document.querySelector('#hold').click(); await warte(ms); document.querySelector('#resume').click(); vor = 0; }
          else if (ms) { malen = () => { gezeichnet = false; }; document.head.append(anzeigen); await warte(ms); malen = zeichnen; anzeigen.remove(); vor = 0; }
          const gut = await danach(pause ? 'Spielpause' : ms ? 'Ruhepause' : 'ohne Eingriff', ms ? `${pause ? 'Spielpause' : 'Ruhe'} ${ms} ms ohne Berührung` : 'Kontrolle ohne Eingriff', vorher); half ||= ms && gut;
          if (i === 3 && !param.has('ruhe') && !half) ruhen.push('2000', '2000');
        }
        if (await einbruch()) {
          vorher = +(await messe(1500, 0))[2]; sag('Bitte jetzt einmal hier auf den Bildschirm tippen'); if (probe) setTimeout(() => dispatchEvent(new Event('pointerdown')), 1500);
          let getippt = false; const tipp = new Promise(r => addEventListener('pointerdown', () => { getippt = true; r(); }, { capture: true, once: true }));
          for (const bis = performance.now() + (+param.get('tippen') || 40) * 1000; !getippt && performance.now() < bis;) { werte(); await Promise.race([tipp, warte(1000)]); if (!getippt) vorher = +werte()[2]; } sag('');
          if (getippt) await danach('Tippen', 'Tippen ohne Pause', vorher); else schreib('ursache', 'kein Tipp', sek());
        }
      }
      sag('Danke! ' + Object.entries(zahl).map(([k, [a, b]]) => b ? `${k}: ${a} von ${b} wieder schnell` : k).join(' · ')); await warte(probe ? 500 : 6000);
    } else {
      await verlauf(+param.get('sekunden') || 30);
      const sichtbar = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; }, netze = muster => { const l = []; karte.szene.traverse(o => { if (o.isMesh && sichtbar(o) && muster.test(o.name || [].concat(o.material)[0].name || o.parent?.name || '')) l.push(o); }); return l; };
      const aus = muster => () => { const l = netze(muster); l.forEach(o => { o.visible = false; }); return () => l.forEach(o => { o.visible = true; }); };
      const stil = css => () => { const e = document.createElement('style'); e.textContent = css; document.head.append(e); return () => e.remove(); };
      const pr = R.getPixelRatio(), schaerfe = f => () => { R.setPixelRatio(pr * f); return () => R.setPixelRatio(pr); };
      const sonne = karte.szene.children.find(o => o.isDirectionalLight);
      const versuche = [
        ['Schärfe 70 %', schaerfe(.7)], ['Schärfe 50 %', schaerfe(.5)],
        ['ohne Anzeigen', stil('#hud,#flightButtons{display:none!important}')], ['Knopf ohne Weichzeichner', stil('button{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}')],
        ['ohne nahe Bäume', aus(/^baum_(nah|mittel)/)], ['ohne ferne Bäume', aus(/^baum_fern/)], ['ohne Kulisse', aus(/^kulisse/)],
        ['ohne Dächer und Wände', aus(/^(dach|wand|kuppel)/)], ['ohne Menschen und Verkehr', aus(/passant|auto|bahn|bus|tram|zug|rad/i)],
        ['ohne Schatten', () => { sonne.castShadow = false; return () => { sonne.castShadow = true; }; }],
        ['leere Szene', aus(/./)], ['gar nicht zeichnen', () => { malen = () => {}; return () => { malen = zeichnen; }; }]
      ];
      // Reine Rechenzeit von Grafikaufrufen plus Grafikchip, ohne Warten auf den Bildschirm
      const px = new Uint8Array(4), l = []; malen = (r, k, f) => { const a = performance.now(); zeichnen(r, k, f); const m = performance.now(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); l.push([m - a, performance.now() - a]); };
      await messe(2500); schreib('synchron', mittel(l.map(x => x[0])), mittel(l.map(x => x[1])), l.length); malen = zeichnen;
      // Nur im langsamen Zustand zählt, was es bringt. Ist es von selbst wieder schnell, höchstens 25 s auf den nächsten Einbruch warten
      const langsam = async () => { for (const bis = sek() + 25; !param.has('probe') && sek() < bis;) if (+(await messe(1000, 0))[2] > 30) return; };
      for (const [was, an] of versuche) {
        await langsam(); const vorher = await messe(1300, 300), zurueck = an(), w = await messe(1700, was === 'ohne Schatten' ? 2000 : 900); zurueck();
        schreib('kosten', was, sek(), vorher[2], w[2], (vorher[2] - w[2]).toFixed(1), vorher[3], w[3]);
      }
    }
    schreib('fertig', sek()); document.querySelector('#hold').click(); document.title = 'Messlauf fertig';
  }
  addEventListener('load', () => los().catch(e => schreib('fehler', String(e.message).replace(/[;\n]/g, ' '))));
})();
