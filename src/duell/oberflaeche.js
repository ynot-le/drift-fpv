// Duell, Oberfläche (docs/2026-12-24-duell-design.md, B4): Setup-Zeile, Knopf im Gebietsmenü, Lobby, Anzeige im Flug und Ergebnis im Pausenbild.
// Nur Seitenelemente aus web/index.html, kein Netz und keine Spiellogik: Was der Spieler bedient, geht als Ereignis über bei(art, fn) an den Zusammenbau.
// Ohne Seite (Node-Prüfungen) tut jede Funktion nichts, statt zu werfen. Namen kommen auch vom anderen iPhone: nur als Text einsetzen, nie als HTML.
// Prüfung: test/duell_oberflaeche.cjs (Mac mini, Bilder test/bilder/duell_*.png)
import { GEFECHT } from './zustand.js';
import { botStufe } from './bot.js';

const $ = s => (typeof document === 'undefined' ? null : document.querySelector(s));
const $$ = s => (typeof document === 'undefined' ? [] : [...document.querySelectorAll(s)]);
// Nur echte Änderungen gehen ans Seitenbild (wie training.js und linie.js): Anzeige, Marke und Pfeil laufen jedes Bild
const gezeigt = new WeakMap();
const setze = (e, was, wert) => {
  if (!e) return; let m = gezeigt.get(e); if (!m) gezeigt.set(e, (m = {})); if (m[was] === wert) return; m[was] = wert;
  if (was === 'text') e.textContent = wert; else if (was === 'klasse') e.className = wert; else if (was === 'weg') e.hidden = wert; else e.style[was] = wert;
};
const neu = (tag, klasse = '', text = '') => { const e = document.createElement(tag); if (klasse) e.className = klasse; if (text) e.textContent = text; return e; };
const komma = (x, n = 1) => x.toFixed(n).replace('.', ',');
// m:ss,hh wie die Uhr der Ideallinie (uhr in src/linie.js), hier aus Millisekunden der gemeinsamen Uhr
const uhr = ms => { const h = Math.floor(Math.max(0, ms) / 10 + 1e-7); return Math.floor(h / 6000) + ':' + String(Math.floor(h / 100) % 60).padStart(2, '0') + ',' + String(h % 100).padStart(2, '0'); };
const restzeit = ms => { const s = Math.ceil(Math.max(0, ms) / 1000 - 1e-7); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const meter = m => (!(m >= 0) ? '' : m < 999.5 ? Math.round(m) + ' m' : komma(m / 1000, 1) + ' km');
const zahl = x => (typeof x === 'number' && Number.isFinite(x) ? x : null);
const nameVon = (n, ersatz) => String(n ?? '').replace(/\s+/g, ' ').trim().slice(0, 24) || ersatz;
// Wie der Geist der Ideallinie: + = dahinter (rot), − = davor (grün); src/duell/rennen.js rechnet abstandS genauso (+ = ich hinten)
const abstandText = s => (Math.abs(s) < .05 ? '±0,0 s' : (s > 0 ? '+' : '−') + komma(Math.abs(s)) + ' s');
const FEHLER_NETZ = 'iOS erlaubt DRIFT Neu das lokale Netz nicht. Einstellungen › Datenschutz & Sicherheit › Lokales Netzwerk › DRIFT Neu einschalten.';
const fehlerText = f => (/lokales Netz nicht erlaubt/i.test(String(f)) ? FEHLER_NETZ : String(f));

// ---------------------------------------------------------------- Ereignisse
const abos = new Map();
// Bedienereignisse: 'oeffnen' (Wert: gewählter Gegner), 'schliessen', 'gegner' ('iphone'|'bot'), 'geraet' (id), 'modus' ('rennen'|'gefecht'),
// 'karte' (Gebiet als Zahl = data-id des Knopfs in #spots), 'strecke' (id), 'drohne' (Profil), 'staerke' ('leicht'|'mittel'|'schwer'|'profi', schon in E1.botStufe
// gespeichert), 'bereit' (true|false), 'revanche', 'zurueck'.
// Gibt eine Funktion zum Abmelden zurück
export const bei = (art, fn) => { if (!abos.has(art)) abos.set(art, new Set()); abos.get(art).add(fn); return () => abos.get(art).delete(fn); };
// Ein Abonnent mit Fehler hält die übrigen nicht auf
function melden(art, wert) { for (const fn of [...(abos.get(art) ?? [])]) try { fn(wert); } catch (e) { console.error('Duell, Ereignis ' + art, e); } }
// Das Spiel hört alle Tasten am Fenster mit (Enter startet einen Flug, 1 bis 6 wechseln die Karte). Solange die Lobby offen ist, gehören sie ihr;
// Escape schließt sie trotzdem, das ist die eingebaute Aufgabe des Dialogs. Enter auf einem eigenen Knopf löst nur den Knopf aus (wie Buch.tasten)
function lobbyTasten(ev) { if ($('#duellLobby')?.open) ev.stopImmediatePropagation(); }
function eigeneTaste(ev) { if (ev.code === 'Enter' || ev.code === 'Space') ev.stopPropagation(); }

// ---------------------------------------------------------------- Setup und Lobby
let spiel = null, gegnerWahl = 'iphone', bereitZuletzt = false, lobbyZuletzt = {}, karteZuletzt = '', stillZu = false, geraeteStand = '', streckenStand = '', gebieteStand = '', botStand = '';
const pilotname = v => String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, 24);

// Einmal beim Start (darf wiederholt werden, liest E1 dann neu): einstellungen = E1, speichern = Se, profile = [{ id, name, gruppe? }] für die Drohnenwahl.
// E1.duell schaltet Knopf und Lobby frei, E1.pilot ist der Pilotenname (leer = Vorgabe des Zusammenbaus), E1.autofeuer der Schalter im Setup,
// E1.botStufe die Stärke des Übungsgegners (Wahl in der Lobby, fehlt sie: BOT_STUFE)
export function anbinden({ einstellungen, speichern = () => {}, profile = [] } = {}) {
  spiel = { einstellungen: einstellungen ?? {}, speichern };
  const e = spiel.einstellungen, setup = $('#duellSetup'); if (!setup) return;
  const an = $('#duell'), pilot = $('#pilot'), auto = $('#autofeuer');
  an.checked = e.duell === true; pilot.value = pilotname(e.pilot); auto.checked = e.autofeuer === true; setup.hidden = false;
  an.onchange = () => { e.duell = an.checked; sichtbar(); spiel.speichern(); };
  pilot.oninput = () => { e.pilot = pilotname(pilot.value); };
  pilot.onchange = () => { e.pilot = pilotname(pilot.value); pilot.value = e.pilot; spiel.speichern(); };
  pilot.onkeydown = k => { if (k.key === 'Enter') pilot.blur(); };                      // „Fertig“ auf der iPhone-Tastatur schließt sie
  auto.onchange = () => { e.autofeuer = auto.checked; spiel.speichern(); };
  drohnenListe(profile); sichtbar();

  const lobby = $('#duellLobby'), knopf = $('#duellKnopf');
  knopf.onclick = () => { lobbyZeigen(true); melden('oeffnen', gegnerWahl); };
  $('#duellSchliessen').onclick = () => lobby.close();
  // Schließen durch den Spieler (✕ oder Escape) meldet 'schliessen', lobbyZeigen(false) nicht: dann lädt gerade die Runde
  lobby.onclose = () => { if (stillZu) stillZu = false; else melden('schliessen'); if (document.activeElement === knopf) knopf.blur(); };
  for (const b of $$('#duellGegner button')) b.onclick = () => { const w = b.dataset.wert; if (w === gegnerWahl) return; gegnerWahl = w; gedrueckt('#duellGegner', w); geraeteZeigen(null, true); botZeigen(null); staerkeZeigen(w === 'bot'); melden('gegner', w); };
  // Stärke des Übungsgegners: eine Stelle (E1.botStufe), gespeichert wie der Autofeuer-Schalter; dieselbe Wahl noch einmal meldet nichts
  for (const b of $$('#duellStaerke button')) b.onclick = () => { const w = botStufe(b.dataset.wert); if (w === botStufe(e.botStufe)) return; e.botStufe = w; staerkeZeigen(gegnerWahl === 'bot'); spiel.speichern(); melden('staerke', w); };
  staerkeZeigen(gegnerWahl === 'bot');
  // Dieselbe Wahl noch einmal tippen meldet nichts: setzeLobby nähme sonst beiden die Bereitschaft
  for (const b of $$('#duellModus button')) b.onclick = () => { const w = b.dataset.wert; if (w === lobbyZuletzt.modus) return; lobbyZuletzt.modus = w; gedrueckt('#duellModus', w); melden('modus', w); };
  // Gebiet als Zahl wie L8(platz) im Spiel; der Zusammenbau setzt dazu die Strecke zurück (aendern({ karte, linie: null }))
  $('#duellKarte').onchange = ev => { const k = Number(ev.target.value); if (!Number.isInteger(k) || k === lobbyZuletzt.karte) return; lobbyZuletzt.karte = k; melden('karte', k); };
  $('#duellStrecke').onchange = ev => { lobbyZuletzt.linie = ev.target.value; melden('strecke', ev.target.value); };
  $('#duellDrohne').onchange = ev => { lobbyZuletzt.drohne = ev.target.value; melden('drohne', ev.target.value); };
  $('#duellBereit').onclick = () => melden('bereit', !bereitZuletzt);
  $('#duellRevanche').onclick = () => melden('revanche'); $('#duellZurueck').onclick = () => melden('zurueck');
  for (const k of [knopf, $('#duellRevanche'), $('#duellZurueck')]) k.addEventListener('keydown', eigeneTaste);
  addEventListener('keydown', lobbyTasten, true);
}
// Ist das Duell aus, bleibt im Menü alles wie beim Üben: kein Knopf, im Setup nur der Schalter
function sichtbar() { const an = spiel?.einstellungen.duell === true, mehr = $('#duellMehr'), k = $('#duellKnopf'); if (mehr) mehr.hidden = !an; if (k) k.hidden = !an; }
function gedrueckt(gruppe, wert) { for (const b of $$(gruppe + ' button')) b.setAttribute('aria-pressed', String(b.dataset.wert === wert)); }
// Gruppen wie die Flugmodus-Auswahl (#profile), sofern die Liste sie mitbringt
function drohnenListe(profile) {
  const s = $('#duellDrohne'); if (!s) return; const gruppen = new Map(), teile = [];
  for (const p of profile ?? []) {
    if (!p || p.id == null) continue; const o = new Option(String(p.name ?? p.id), String(p.id));
    if (!p.gruppe) { teile.push(o); continue; }
    let g = gruppen.get(p.gruppe); if (!g) { g = document.createElement('optgroup'); g.label = String(p.gruppe); gruppen.set(p.gruppe, g); teile.push(g); } g.append(o);
  }
  s.replaceChildren(...teile);
}

// Lobby öffnen oder schließen. Offen zu öffnen schadet nicht (der Knopf öffnet selbst und meldet 'oeffnen')
export function lobbyZeigen(an) {
  const d = $('#duellLobby'); if (!d) return;
  if (an) { if (!d.open) { d.showModal(); d.scrollTop = 0; } } else if (d.open) { stillZu = true; d.close(); }
}

// Nach jedem Ereignis der Sitzung. Liest zustand, geraete, gegner, lobby, bereitIch, bereitEr, uhr.rtt, in 'laden' auch geladenIch.
// Zusätzlich (freiwillig): fehler = Text des Fehlers ('fehler' der Sitzung oder des Transports), wackelt = 'stille' der Sitzung, gegner = 'iphone'|'bot' setzt die Wahl,
// steuerung = { da, tasten, rc } (Steuersignal da; Signal mit 6 Werten, also mit Abzug; rc: von der RC-N1, Abzug an den hinteren Tasten, sonst R1 am PS5-Controller)
// für die Abzugszeile und die Sperre von „Bereit“ (fehlt sie, gilt beides nicht),
// botDrohne = Anzeigename der Drohne, die der Übungsgegner fliegt (oder null)
export function lobbyAktualisieren(sitzung, { strecken = [], karteName = '', fehler = null, wackelt = false, gegner = null, steuerung = null, botDrohne = null } = {}) {
  const d = $('#duellLobby'); if (!d) return;
  if (gegner === 'iphone' || gegner === 'bot') gegnerWahl = gegner;
  const s = sitzung ?? {}, z = s.zustand ?? 'aus', l = s.lobby ?? {}, bot = gegnerWahl === 'bot', f = fehler ?? s.fehler ?? null;
  const er = s.gegner ? nameVon(s.gegner.name, bot ? 'Übungsgegner' : 'Gegner') : null, offen = z === 'aus' || z === 'suchen' || z === 'verbunden';
  const geladen = s.geladenIch === true, ohneSteuerung = steuerung?.da === false;
  if (karteName) karteZuletzt = String(karteName);

  let text = 'Startet …', art = '';
  if (f) { text = fehlerText(f); art = 'fehler'; }
  else if (z === 'suchen') { text = bot ? 'Übungsgegner kommt …' : 'Suche iPhone in der Nähe …'; art = 'suchen'; }
  else if (z === 'verbunden') {
    if (wackelt) { text = 'Verbindung wackelt'; art = 'wackelt'; }
    else { const rtt = zahl(s.uhr?.rtt); text = 'Verbunden mit ' + (er ?? 'Gegner') + (!bot && rtt > 0 ? ' · ' + Math.round(rtt) + ' ms' : ''); art = 'verbunden'; }
  } else if (z === 'laden') { text = geladen ? 'Warte auf ' + (er ?? 'Gegner') + ' …' : 'Gebiet wird geladen …'; art = 'laden'; }
  else if (z === 'countdown' || z === 'laeuft') { text = 'Runde läuft'; art = 'verbunden'; }
  else if (z === 'ergebnis') { text = 'Runde vorbei'; art = 'verbunden'; }
  const st = $('#duellStatus'); st.textContent = text; st.className = art;

  gedrueckt('#duellGegner', gegnerWahl); for (const b of $$('#duellGegner button')) b.disabled = !offen;
  geraeteZeigen(s, offen); botZeigen(bot && botDrohne ? String(botDrohne) : null); staerkeZeigen(bot, offen);
  lobbyZuletzt = { modus: l.modus ?? 'rennen', karte: Number.isInteger(l.karte) ? l.karte : null, linie: l.linie == null ? '' : String(l.linie), drohne: l.drohne == null ? '' : String(l.drohne) };
  gedrueckt('#duellModus', lobbyZuletzt.modus); for (const b of $$('#duellModus button')) b.disabled = !offen;
  gebieteZeigen(lobbyZuletzt.karte, karteName, offen);
  const sel = $('#duellStrecke'), schluessel = JSON.stringify((strecken ?? []).map(x => [x.id, x.name]));
  if (schluessel !== streckenStand) {
    streckenStand = schluessel;
    sel.replaceChildren(...(strecken?.length ? strecken.map(x => new Option(String(x.name ?? x.id), String(x.id))) : [new Option('Keine Strecke in diesem Gebiet', '')]));
  }
  if (sel.value !== lobbyZuletzt.linie && lobbyZuletzt.linie) sel.value = lobbyZuletzt.linie;
  sel.disabled = !offen || !strecken?.length;
  const dr = $('#duellDrohne'); if (lobbyZuletzt.drohne && dr.value !== lobbyZuletzt.drohne) dr.value = lobbyZuletzt.drohne; dr.disabled = !offen;

  // Beim Laden sind beide bereit (die Sitzung setzt die Bereitschaft dafür schon zurück); der Knopf sagt, worauf es wartet
  const ich = !!s.bereitIch; bereitZuletzt = ich;
  $('#duellBereitschaft').textContent = z === 'laden' ? 'Beide bereit' : er ? `Du: ${ich ? 'bereit' : 'nicht bereit'} · ${er}: ${s.bereitEr ? 'bereit' : 'wartet'}` : 'Warte auf Gegner …';
  const b = $('#duellBereit');
  if (z === 'laden') { b.disabled = true; b.textContent = geladen ? 'Wartet …' : 'Lädt …'; }
  // Ohne Steuersignal begänne die Runde in der Pause „Verbindung zur Steuerung verloren“: Bereit erst mit Signal, wie „Flug starten“ im Gebietsmenü
  else if (ohneSteuerung && !ich) { b.disabled = true; b.textContent = 'Steuerung verbinden'; }
  else { b.disabled = z !== 'verbunden' || !s.gegner; b.textContent = ich ? 'Nicht bereit' : 'Bereit'; }
  b.classList.toggle('go', !ich || z === 'laden');
  // Zweite Zeile unten links: Steuerung fehlt, obwohl schon bereit (zurücknehmen geht); sonst im Gefecht der Abzug: R1 am PS5-Controller, die hinteren Tasten
  // an der RC-N1 (rc), sobald eine davon einmal gedrückt war. Ohne Tasten im Signal (5 Werte) schießt die Drohne von selbst, sobald der Gegner im Fadenkreuz ist
  let tipp = '', warnung = false;
  if (ohneSteuerung && ich && offen) { tipp = 'Steuerung verbinden'; warnung = true; }
  else if (lobbyZuletzt.modus === 'gefecht' && steuerung && !ohneSteuerung) {
    tipp = 'Abzug: ' + (steuerung.tasten ? (steuerung.rc ? 'hintere Taste' : 'R1') + (spiel?.einstellungen.autofeuer === true ? ' · Autofeuer an' : '') : 'automatisch, wenn der Gegner im Fadenkreuz ist');
  }
  const tp = $('#duellTipp'); if (tp) { tp.textContent = tipp; tp.hidden = !tipp; tp.classList.toggle('warnung', warnung); }
}
// Gebiete wie im Gebietsmenü: die sichtbaren Knöpfe in #spots (Wert = data-id, Name = Text des Knopfs). Steht die Lobby auf einem Gebiet, das hier fehlt,
// kommt es mit dem Namen aus dem Zusammenbau dazu. Neu gebaut wird nur, wenn sich die Liste ändert
function gebieteZeigen(karte, name, offen) {
  const sel = $('#duellKarte'); if (!sel) return;
  const liste = $$('#spots button[data-id]:not([hidden])').map(k => [Number(k.dataset.id), k.textContent.replace(/\s+/g, ' ').trim()]).filter(([id, n]) => Number.isInteger(id) && n);
  if (Number.isInteger(karte) && !liste.some(([id]) => id === karte)) liste.push([karte, String(name || 'Gebiet ' + karte)]);
  const stand = JSON.stringify(liste);
  if (stand !== gebieteStand) { gebieteStand = stand; sel.replaceChildren(...liste.map(([id, n]) => new Option(n, String(id)))); }
  if (Number.isInteger(karte) && sel.value !== String(karte)) sel.value = String(karte);
  sel.disabled = !offen || !liste.length;
}
// Übungsgegner: welche Drohne er fliegt, an der Stelle der Geräteliste (null blendet aus)
function botZeigen(drohne) {
  const e = $('#duellBotDrohne'); if (!e) return; const stand = drohne ?? '';
  if (stand !== botStand) { botStand = stand; e.replaceChildren(...(drohne ? ['Übungsgegner fliegt ', neu('b', '', drohne)] : [])); }
  e.hidden = !drohne;
}
// Stärke des Übungsgegners unter seiner Drohne: vier Knöpfe und eine Zeile, was die gewählte Stufe tut. Nur mit Übungsgegner sichtbar; gesperrt wie die übrigen
// Wahlknöpfe, solange eine Runde lädt oder läuft (die Wahl gälte ohnehin erst für die nächste). Die Zeile passt auf 812 × 375 in eine Zeile (test/duell_oberflaeche.cjs);
// „Ausweichen hilft“ wie gemessen: Wer kräftig ausweicht, wird von Schwer nur noch gut ein Drittel so oft getroffen, von Profi mehr als halb so oft (zustand.js, BOT_STUFEN)
const STAERKE_TEXT = { leicht: 'Langsamer, zögert und schießt selten', mittel: 'Wie bisher: fliegt die Linie, schießt nur geradeaus',
  schwer: 'Dreht sich zu dir, jagt dich, Ausweichen hilft', profi: 'Zielt schnell, trifft oft, Ausweichen hilft wenig' };
function staerkeZeigen(an, offen = true) {
  const box = $('#duellStaerke'); if (!box) return; const zeile = $('#duellStaerkeText'), w = botStufe(spiel?.einstellungen.botStufe);
  gedrueckt('#duellStaerke', w); for (const b of $$('#duellStaerke button')) b.disabled = !offen;
  setze(box, 'weg', !an); setze(zeile, 'text', STAERKE_TEXT[w]); setze(zeile, 'weg', !an);
}
// Gefundene iPhones als Wahlknöpfe; der verbundene ist gedrückt. Neu gebaut wird nur, wenn sich Liste oder Verbindung ändern
function geraeteZeigen(s, offen) {
  const box = $('#duellGeraete'); if (!box) return; box.hidden = gegnerWahl !== 'iphone'; if (!s) { geraeteStand = ''; return; }
  const verbunden = s.gegner?.id ?? null, liste = (s.geraete ?? []).filter(g => g && g.id != null && g.id !== '');
  if (s.gegner && verbunden && !liste.some(g => g.id === verbunden)) liste.unshift(s.gegner);       // Antwortende kennen den Rufer erst nach dem Hallo
  const stand = JSON.stringify([liste.map(g => [g.id, g.name]), verbunden, offen]); if (stand === geraeteStand) return; geraeteStand = stand;
  if (!liste.length) { box.replaceChildren(neu('p', '', 'Noch kein iPhone gefunden. Auf dem anderen iPhone ebenfalls „Duell“ öffnen.')); return; }
  box.replaceChildren(...liste.map(g => {
    const k = neu('button', 'schalter', nameVon(g.name, 'iPhone')); k.setAttribute('aria-pressed', String(g.id === verbunden)); k.disabled = !offen;
    k.onclick = () => { if (g.id !== verbunden) melden('geraet', g.id); }; return k;
  }));
}

// ---------------------------------------------------------------- Anzeige im Flug
let hudArt = '', hudUhr = -1e9, schildEr = null;
// Inhalt von #duellHud je Modus. Die Trenner „ · “ zeigt das Raster nicht, sie stehen nur im Text (Vorlesen, Prüfungen lesen textContent).
// Rennen: .dNach (Nachzeit) steht rechts in der oberen Zeile und ist leer, solange noch keiner im Ziel ist; ihr Trenner ist dann ebenfalls leer
function geruest(art) {
  const h = $('#duellHud'); if (!h || hudArt === art) return h; hudArt = art; const tr = () => neu('i', '', ' · ');
  h.replaceChildren(...(art === 'rennen'
    ? [neu('span', 'dRing'), neu('i', 'dNachTr'), neu('span', 'dNach'), tr(), neu('strong', 'dZeit'), tr(), neu('b', 'dPlatz'), tr(), neu('b', 'dAbstand')]
    : [neu('span', 'dIch', 'Du'), ' ', neu('strong', 'dStand'), ' ', neu('span', 'dEr'), tr(), neu('b', 'dRest')]));
  h.className = art; gezeigt.delete(h); return h;
}
// Seltener als jedes Bild: 20-mal je Sekunde reicht für Uhr und Stand (wie #linieHud)
const gedrosselt = art => { const t = performance.now(); if (hudArt === art && t - hudUhr < 50) return true; hudUhr = t; return false; };
// Fadenkreuz, Treffermarke und roter Rand gibt es nur im Gefecht
const GEFECHT_ZIEL = ['#duellZiel', '#duellTreffer', '#duellGetroffen'];
function flugAus() { hudArt = ''; schildEr = null; for (const s of ['#duellHud', '#duellSchild', '#duellHitze', '#duellMarke', '#duellPfeil', ...GEFECHT_ZIEL]) setze($(s), 'weg', true); }

// Je Bild im Rennen (null blendet alles aus). Liest naechster, ringe (Zahl oder Liste), zeitIch (ms, läuft bis zum Ziel), platz, abstandS (s, + = ich hinten), imZiel,
// nachzeitBis (performance.now()-Zeit, zu der die Nachzeit nach dem ersten Zieleinlauf endet, sonst null): dann „noch 0:27“ oben rechts, für beide Piloten.
// gegnerName wie im Vertrag, hier nicht gezeigt: Der Name steht an seiner Marke, die Anzeige oben bleibt dafür schmal (Statuszeile links, Knöpfe rechts)
export function hudRennen(rennen, gegnerName) {
  if (!rennen) return flugAus(); if (gedrosselt('rennen')) return;
  const h = geruest('rennen'); if (!h) return; schildEr = null; setze(h, 'weg', false); setze($('#duellSchild'), 'weg', true); setze($('#duellHitze'), 'weg', true); for (const s of GEFECHT_ZIEL) setze($(s), 'weg', true);
  const n = typeof rennen.ringe === 'number' ? rennen.ringe : rennen.ringe?.length ?? 0, k = Math.max(0, Math.min(n, rennen.naechster ?? 0));
  const ziel = !!rennen.imZiel || (n > 0 && k >= n), a = zahl(rennen.abstandS), p = rennen.platz === 1 || rennen.platz === 2 ? rennen.platz : null;
  const bis = zahl(rennen.nachzeitBis), rest = bis === null ? null : bis - performance.now(), nach = h.querySelector('.dNach');
  setze(h.querySelector('.dNachTr'), 'text', rest === null ? '' : ' · ');
  setze(nach, 'text', rest === null ? '' : 'noch ' + restzeit(rest)); setze(nach, 'klasse', 'dNach' + (rest !== null && rest <= 10000 ? ' knapp' : ''));
  setze(h.querySelector('.dRing'), 'text', ziel ? 'Ziel' : `Ring ${k}/${n}`);
  setze(h.querySelector('.dZeit'), 'text', uhr(zahl(rennen.zeitIch) ?? 0));
  setze(h.querySelector('.dPlatz'), 'text', p ? p + '.' : '–'); setze(h.querySelector('.dPlatz'), 'klasse', 'dPlatz' + (p === 1 ? ' vorn' : ''));
  const ab = h.querySelector('.dAbstand'); setze(ab, 'text', a === null ? '' : abstandText(a)); setze(ab, 'klasse', 'dAbstand' + (a === null || Math.abs(a) < .05 ? '' : a > 0 ? ' hinter' : ' vor'));
}

// Je Bild im Gefecht (null blendet alles aus). Liest punkteIch, punkteEr, restMs, schildIch, schildEr, hitze (0 … 1), ueberhitzt, wrack, schutz
export function hudGefecht(gefecht, gegnerName = '') {
  if (!gefecht) return flugAus(); schildEr = zahl(gefecht.schildEr); if (gedrosselt('gefecht')) return;
  const h = geruest('gefecht'); if (!h) return; setze(h, 'weg', false);
  const rest = zahl(gefecht.restMs) ?? 0, max = GEFECHT.schild || 100;
  setze(h.querySelector('.dStand'), 'text', `${gefecht.punkteIch ?? 0} : ${gefecht.punkteEr ?? 0}`);
  setze(h.querySelector('.dEr'), 'text', nameVon(gegnerName, 'Gegner'));
  setze(h.querySelector('.dRest'), 'text', restzeit(rest)); setze(h.querySelector('.dRest'), 'klasse', 'dRest' + (rest <= 30000 ? ' knapp' : ''));
  // Schild und Hitze unten rechts: Balken nur über transform, das kostet je Bild kaum etwas
  const schild = Math.max(0, Math.min(max, zahl(gefecht.schildIch) ?? max)), sb = $('#duellSchild'), hb = $('#duellHitze');
  setze(sb, 'weg', false); setze(hb, 'weg', false); for (const s of GEFECHT_ZIEL) setze($(s), 'weg', false);
  setze(sb?.querySelector('b'), 'text', gefecht.wrack ? '0' : String(Math.round(schild)));
  setze(sb?.querySelector('i u'), 'transform', `scaleX(${(gefecht.wrack ? 0 : schild / max).toFixed(3)})`);
  setze(sb, 'klasse', gefecht.wrack ? 'wrack' : gefecht.schutz ? 'schutz' : schild <= max * .25 ? 'rot' : schild <= max * .5 ? 'knapp' : '');
  const hitze = Math.max(0, Math.min(1, zahl(gefecht.hitze) ?? 0));
  setze(hb?.querySelector('span'), 'text', gefecht.ueberhitzt ? 'Überhitzt' : 'Hitze');
  setze(hb?.querySelector('b'), 'text', Math.round(hitze * 100) + ' %');
  setze(hb?.querySelector('i u'), 'transform', `scaleX(${hitze.toFixed(3)})`);
  setze(hb, 'klasse', gefecht.ueberhitzt ? 'heiss' : hitze >= .75 ? 'warm' : '');
}

// „Bewegung reduzieren“ (iOS, Bedienungshilfen): Element.animate fragt das nicht ab, darum hier; dann nur Deckkraft, kein Zoom
const wenigBewegung = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null;
// Treffermarke am Fadenkreuz: vier Striche blitzen auf und verblassen (0,3 s), beim Abschuss rot und länger. Nur im Gefecht (sonst ist sie verborgen)
let trefferLauf = null, randLauf = null, randK = 0;
export function trefferMarke(abschuss = false) {
  const e = $('#duellTreffer'); if (!e || e.hidden) return;
  setze(e, 'klasse', abschuss ? 'abschuss' : ''); trefferLauf?.cancel?.();
  const bild = wenigBewegung?.matches ? [{ opacity: 1 }, { opacity: 1, offset: .3 }, { opacity: 0 }]
    : [{ opacity: 1, transform: 'scale(1.45)' }, { opacity: 1, transform: 'scale(1)', offset: .3 }, { opacity: 0, transform: 'scale(1)' }];
  trefferLauf = e.animate?.(bild, { duration: abschuss ? 650 : 300, easing: 'ease-out' }) ?? null;
}
// Selbst getroffen: der Bildrand glüht rot auf, hält 0,35 s und verblasst in 0,45 s, kräftiger, je weniger Schild bleibt; schild = verbliebener Schild
// (0 = abgeschossen). Treffer in der Haltezeit verlängern sie nur (höchstens kräftiger) statt neu aufzublitzen: Dauerbeschuss mit 12 Hz flackert so nicht,
// und neu aufblitzen kann der Rand höchstens alle 0,35 s, also unter 3 Blitzen je Sekunde (WCAG 2.3.1)
export const RAND_HALTEN = 350, RAND_AUS = 450;
const randBild = k => [{ opacity: k }, { opacity: k, offset: RAND_HALTEN / (RAND_HALTEN + RAND_AUS), easing: 'ease-out' }, { opacity: 0 }];
export function getroffen(schild = null) {
  const e = $('#duellGetroffen'); if (!e || e.hidden) return;
  const s = zahl(schild), k = s === null ? .8 : .45 + .55 * (1 - Math.max(0, Math.min(1, s / (GEFECHT.schild || 100))));
  const l = randLauf, t = l?.playState === 'running' ? Number(l.currentTime) : NaN;
  if (t < RAND_HALTEN) { if (k > randK) { randK = k; l.effect?.setKeyframes?.(randBild(k)); } l.currentTime = 0; return; }
  l?.cancel?.(); randK = k;
  randLauf = e.animate?.(randBild(k), { duration: RAND_HALTEN + RAND_AUS }) ?? null;
}

// Raute mit Name und Abstand über dem Gegner, sonst Randpfeil in seiner Richtung. g = Gegner.bildschirm(kamera, innerWidth, innerHeight)
// ({ x, y, imBild, abstand, winkel? }); null blendet beides aus (kein Gegner, Wrack, Menü). zusatz aus den Bits der fremden Drohne: 'Pause' (4) oder
// 'Schutz' (8) steht als farbiges Schild hinter Name und Abstand (in beiden Fällen verpuffen Treffer), '' für nichts
const ZUSATZ = { Pause: 'pause', Schutz: 'schutz' };
// Halbe Breite der Beschriftung, gemessen nur, wenn sich Text oder Zusatz ändern (0 = nicht sichtbar, dann beim nächsten Mal noch einmal)
let markeMass = { text: null, halb: 0 };
function beschriften(e, text, zusatz) {
  setze(e.querySelector('b span'), 'text', text);
  const z = e.querySelector('b em'), art = ZUSATZ[zusatz] ?? '';
  setze(z, 'text', art ? zusatz : ''); setze(z, 'klasse', art); setze(z, 'weg', !art);
}
export function marke(g, name = '', zusatz = '') {
  const m = $('#duellMarke'), pf = $('#duellPfeil'); if (!m || !pf) return;
  if (!g || zahl(g.x) === null || zahl(g.y) === null) { setze(m, 'weg', true); setze(pf, 'weg', true); return; }
  const text = nameVon(name, 'Gegner') + (meter(g.abstand) ? ' · ' + meter(g.abstand) : ''), W = innerWidth, H = innerHeight;
  if (g.imBild) {
    setze(pf, 'weg', true); setze(m, 'weg', false);
    setze(m, 'transform', `translate(${g.x.toFixed(1)}px,${g.y.toFixed(1)}px)`);
    beschriften(m, text, zusatz);
    // Am Rand rückt die Beschriftung nach innen, sobald sie mittig über der Raute aus dem Bild ragte (halbe Breite, mindestens 80 px; vorher fest 80 px, lange Namen wie
    // „Übungsgegner · Schwer“ mit Schild standen dann bis zu 53 px über den Rand), oben unter die Raute (dort stehen Anzeige und Knöpfe)
    const art = text + '|' + zusatz;
    if (markeMass.text !== art) { const b = m.querySelector('b')?.offsetWidth ?? 0; markeMass = { text: b ? art : null, halb: b / 2 }; }
    const rand = Math.max(80, markeMass.halb + 4);
    setze(m, 'klasse', (g.x < rand ? 'links' : g.x > W - rand ? 'rechts' : '') + (g.y < 90 ? ' unten' : ''));
    const s = m.querySelector('.sb'); setze(s, 'weg', schildEr === null);
    if (schildEr !== null) setze(s.firstElementChild, 'transform', `scaleX(${(Math.max(0, Math.min(1, schildEr / (GEFECHT.schild || 100)))).toFixed(3)})`);
    return;
  }
  // Randpfeil auf einer Ellipse um die Bildmitte: Die Ecken mit Statuszeile, Flugknöpfen, Horizont und Balken bleiben frei, auch auf dem iPhone quer
  const cx = W / 2, cy = H / 2; let dx = g.x - cx, dy = g.y - cy; if (Math.hypot(dx, dy) < 1) { dx = 0; dy = 1; }
  const a = cx * .78, b = cy * .5, k = 1 / Math.sqrt((dx / a) ** 2 + (dy / b) ** 2), x = cx + dx * k, y = cy + dy * k;
  setze(m, 'weg', true); setze(pf, 'weg', false);
  setze(pf, 'transform', `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`); setze(pf, 'klasse', x < cx ? '' : 'links');
  setze(pf.querySelector('svg'), 'transform', `rotate(${(zahl(g.winkel) ?? Math.atan2(dx, -dy)).toFixed(3)}rad)`);
  beschriften(pf, text, zusatz);
}

// Großer Countdown über dem Fadenkreuz: restMs > 0 → 3, 2, 1; danach (0 oder weniger) einmal „Los“ für 0,8 s, auch wenn weiter 0 kommt
// (Rennen.countdownMs() bleibt nach LOS bei 0); null → sofort weg. Mehr als 3 zeigt er nicht: Der Zuschlag für die Laufzeit (2·rtt) verlängert nur die „3“
let losUhr = 0, losStand = 0;   // 0 = noch nicht, 1 = „Los“ steht, 2 = schon wieder weg
export function countdown(restMs) {
  const e = $('#duellCountdown'); if (!e) return;
  if (restMs === null || restMs === undefined || !(restMs > -800)) { clearTimeout(losUhr); losStand = 0; setze(e, 'weg', true); return; }
  if (restMs > 0) { clearTimeout(losUhr); losStand = 0; zahlZeigen(e, String(Math.min(3, Math.ceil(restMs / 1000))), ''); return; }
  if (losStand) return;
  losStand = 1; zahlZeigen(e, 'Los', 'los'); losUhr = setTimeout(() => { losStand = 2; setze(e, 'weg', true); }, 800);
}
// Jede neue Zahl springt kurz auf (Web Animations, ohne Umbau des Seitenbilds)
function zahlZeigen(e, text, klasse) {
  const neuText = gezeigt.get(e)?.text !== text || e.hidden;
  setze(e, 'text', text); setze(e, 'klasse', klasse); setze(e, 'weg', false);
  if (neuText) e.animate?.(wenigBewegung?.matches ? [{ opacity: .3 }, { opacity: 1 }] : [{ transform: 'translateX(-50%) scale(1.35)', opacity: .3 }, { transform: 'translateX(-50%) scale(1)', opacity: 1 }],
    { duration: 320, easing: 'cubic-bezier(.2,.8,.2,1)' });
}

// Kurze Meldung unter dem Fadenkreuz („Treffer!“, „Abgeschossen von Anna“, „Neu in 3 s“). art (freiwillig): 'gut' grün, 'schlecht' rot; leerer Text blendet aus
let meldeUhr = 0;
export function meldung(text, ms = 1800, art = '') {
  const e = $('#duellMeldung'); if (!e) return; clearTimeout(meldeUhr);
  if (!text) { setze(e, 'weg', true); return; }
  setze(e, 'text', String(text)); setze(e, 'klasse', art === 'gut' || art === 'schlecht' ? art : ''); setze(e, 'weg', false);
  meldeUhr = setTimeout(() => setze(e, 'weg', true), ms);
}

// ---------------------------------------------------------------- Ergebnis im Pausenbild
// ergebnis aus Rennen ({ sieger, zeitIch, zeitEr, grund }, Zeiten in ms, null = nicht im Ziel) oder Gefecht ({ sieger, punkteIch, punkteEr, grund });
// ich und er sind die Pilotennamen. Sichtbar ist der Block, solange #pause offen ist; im Ergebnis blendet ui.css die Übungsteile aus.
// verbunden === false: keine Revanche (der Knopf fehlt, „Zur Lobby“ ist der Hauptknopf und sucht dort neu), dazu eine Zeile, warum. Der Zusammenbau ruft
// ergebnisZeigen erneut, wenn sich die Verbindung ändert, solange das Ergebnis steht; fehlt verbunden, bleibt es bei beiden Knöpfen wie bisher
export function ergebnisZeigen(ergebnis, { modus = 'rennen', ich = '', er = '', verbunden } = {}) {
  const box = $('#duellErgebnis'); if (!box || !ergebnis) return;
  const gefecht = modus === 'gefecht', du = nameVon(ich, 'Du'), der = nameVon(er, 'Gegner'), grund = ergebnis.grund ? String(ergebnis.grund) : '', sieger = ergebnis.sieger;
  const entschieden = sieger === 'ich' || sieger === 'er';   // dann stehen die Plätze fest, auch bei gleichem Stand oder Sieg durch Aufgabe ohne Zielzeit
  // Abbruch statt Ende: die Gründe aus TEXTE in src/duell/sitzung.js (Verbindung verloren, Laden dauert zu lange, Kennung, Spielstand, Strecke) und aus
  // src/duell/index.js („Gebiet gewechselt“ kommt drüben auch noch im Countdown an, „… konnte nicht geladen werden“)
  const abbruch = /verbindung|dauert zu lange|kennung|spielstand|strecke|gewechselt|geladen werden/i.test(grund), getrennt = verbunden === false;
  const rev = $('#duellRevanche'), zur = $('#duellZurueck'), hinweis = box.querySelector('.dGetrennt');
  if (rev) rev.hidden = getrennt; if (zur) zur.classList.toggle('go', getrennt);
  // Steht der Abbruch schon im Grund („Verbindung verloren“), sagt die Zeile nichts Neues
  if (hinweis) { const zeigen = getrennt && !/verbindung/i.test(grund); hinweis.textContent = zeigen ? 'Verbindung zu ' + der + ' getrennt' : ''; hinweis.hidden = !zeigen; }
  const titel = sieger === 'ich' ? 'Du gewinnst' : sieger === 'er' ? der + ' gewinnt' : abbruch ? 'Abgebrochen' : gefecht ? 'Unentschieden' : 'Ohne Sieger';
  box.querySelector('.dArt').textContent = [karteZuletzt, gefecht ? 'Gefecht' : 'Rennen', grund].filter(Boolean).join(' · ');
  box.querySelector('.dTitel').textContent = titel;
  let reihe;
  if (gefecht) {
    const pI = Math.max(0, Math.round(zahl(ergebnis.punkteIch) ?? 0)), pE = Math.max(0, Math.round(zahl(ergebnis.punkteEr) ?? 0));
    reihe = [{ name: du, du: true, p: pI }, { name: der, p: pE }];
    if (sieger === 'er' || (sieger !== 'ich' && pE > pI)) reihe.reverse();
    reihe = reihe.map((r, i) => [entschieden ? i + 1 + '.' : r.p === reihe[0].p ? '1.' : '2.', r.name, r.p + (r.p === 1 ? ' Punkt' : ' Punkte'), '', r.du]);
  } else {
    const a = { name: du, du: true, t: zahl(ergebnis.zeitIch) }, b = { name: der, t: zahl(ergebnis.zeitEr) };
    reihe = sieger === 'er' ? [b, a] : sieger === 'ich' ? [a, b] : [a, b].sort((x, y) => (x.t ?? Infinity) - (y.t ?? Infinity));
    const erst = reihe[0].t;
    reihe = reihe.map((r, i) => [entschieden || r.t !== null ? i + 1 + '.' : '–', r.name, r.t === null ? 'nicht im Ziel' : uhr(r.t), i && r.t !== null && erst !== null ? '+' + komma((r.t - erst) / 1000, 2) + ' s' : '', r.du]);
  }
  box.querySelector('tbody').replaceChildren(...reihe.map(([platz, name, wert, abstand, du]) => {
    const z = neu('tr', du ? 'du' : ''); z.append(neu('td', 'platz', platz), neu('td', 'name', name), neu('td', 'wert', wert), neu('td', 'abstand', abstand)); return z;
  }));
  box.className = sieger === 'ich' ? 'sieg' : sieger === 'er' ? 'niederlage' : ''; box.hidden = false;
}
export function ergebnisVerbergen() { const box = $('#duellErgebnis'); if (box) box.hidden = true; }
