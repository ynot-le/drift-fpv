// Duell, Zusammenbau (docs/2026-12-24-duell-design.md, Z): verbindet Sitzung und Transport (netz.js, sitzung.js, bot.js), Gegner, Effekte und Ton,
// Rennen und Gefecht und die Oberfläche zu einem Ablauf im Spiel. game.js ruft nur die Haken anbinden, an, haelt, schritt, bild, faengt, zustand, menue.
// Netz gibt es erst, wenn die Lobby aufgeht (passenderTransport() oder der Übungsgegner), und nur, bis man sie schließt oder das Duell verlässt.
// Ablauf: Lobby → beide bereit → laden (Gebiet, Drohne, Strecke) → geladen → Countdown (Gegner und Effekte in die Szene, Drohne am Start, Physik hält)
// → LOS → Runde → Ergebnis im Pausenbild → Revanche, Zur Lobby oder Fluggebiet (= Duell verlassen). Die Lobby bleibt beim Laden auf beiden Seiten offen
// (modal: das Gebietsmenü darunter ist gesperrt) und geht erst beim Countdown zu.
// Uhr: performance.now() dieses Geräts; die Sitzung rechnet die fremden Zeiten hinein (uhr.zuLokal), Rennen und Gefecht laufen in derselben Uhr.
import { Vector3 } from 'three';
import { GRUPPEN, REIHE } from '../drohnen.js';
import { BOT, GEFECHT, lauf } from './zustand.js';
import { passenderTransport } from './netz.js';
import { Sitzung, neueId, streckenAbdruck, TEXTE } from './sitzung.js';
import { botTransport, botDrohne, botTitel } from './bot.js';
import { Gegner } from './gegner.js';
import { Effekte } from './effekte.js';
import { Ton } from './ton.js';
import { Rennen } from './rennen.js';
import { Gefecht, gefechtStarts } from './gefecht.js';
import * as UI from './oberflaeche.js';

const RUNDE = new Set(['laden', 'countdown', 'laeuft']);
const SPIEL = ['ring', 'ziel', 'ende', 'aufgegeben', 'treffer', 'schild', 'abschuss', 'absturz'];   // Nachrichten an Rennen bzw. Gefecht
const SEITE_M = 1.5;                                  // Rennen: Startplätze links und rechts des Starts
const SCHRITT_MS = 1000 / 360;                        // Physikschritt (C2 in game.js)

let spiel = null, oberflaeche = null;                 // aus anbinden
let sitzung = null, abos = [], gegnerArt = 'iphone', hinweis = '', wackelt = false;
let vorbereitet = null;                               // nach dem Laden bis zum Countdown: { nr, auftrag, strecke }
let runde = null;                                     // vom Countdown bis zum Verlassen des Ergebnisses
let profilVorher = null, intern = false, feuerTaste = false, schrittUhr = 0, neben = 0, nebenZuletzt = 0, auto = null, pruef = null;
let letztesBild = -Infinity;                          // performance.now() des letzten Bilds im Flug (bild, zustand 'fly'): stockte der eigene Faden?
let wache = 0, steuerungZuletzt = '';                 // Zeitgeber, solange die Lobby offen ist: zeichnet neu, wenn Steuersignal, Tasten oder RC-N1-Kennung kommen oder gehen
const streckenAnderer = new Map(), pos = new Vector3(), blick = new Vector3();

// ---------------------------------------------------------------- Haken für game.js

// Einmal beim Start ($o). s = { drohne, Drohne, modi, einstellungen, speichern, kamera, szene(), welt(), renderer(), einpassen(), starten(spawn),
// respawn(spawn), anhalten(zustand), zustand(), menue(), karte(platz) → Promise<geladener Platz>, platz(), karteName(platz), profil(id), steuerung, hinweis,
// drohnenModell, linie, ton(), neuZeichnen() }
export function anbinden(s) {
  spiel = s;
  const m = s.modi, profile = GRUPPEN.flatMap(([k, g]) => REIHE.filter(t => m[t]?.klasse === k)
    .map(t => ({ id: t, name: m[t].label + (m[t].speed ? '  ·  ' + Math.round(m[t].speed * 3.6) + ' km/h' : ''), gruppe: g })));
  oberflaeche = { einstellungen: s.einstellungen, speichern: s.speichern, profile };
  UI.anbinden(oberflaeche);
  UI.bei('oeffnen', w => lobbyOeffnen(w));
  UI.bei('gegner', w => lobbyOeffnen(w));
  UI.bei('schliessen', () => duellBeenden());
  UI.bei('geraet', id => sitzung?.waehle(id));
  UI.bei('modus', w => aendern({ modus: w }));
  // Anderes Gebiet: die Strecke gilt dort nicht mehr, die erste des Gebiets wird gezeigt (null)
  UI.bei('karte', platz => { const k = Number(platz); if (Number.isInteger(k)) aendern({ karte: k, linie: null }); });
  UI.bei('strecke', id => aendern({ linie: id || null }));
  UI.bei('drohne', p => aendern({ drohne: p }));
  // Stärke des Übungsgegners: steht schon in E1.botStufe (die Oberfläche speichert sie), gilt ab der nächsten Runde. Nicht über setzeLobby, die Bereitschaft bleibt
  UI.bei('staerke', () => lobbyZeichnen());
  UI.bei('bereit', an => { hinweis = ''; sitzung?.bereit(an); lobbyZeichnen(); });
  // Erst zurück in die Lobby, dann bereit: Ist der Gegner schon bereit, beginnt das Laden sofort und blendet die Lobby wieder aus.
  // Ohne Steuersignal wie „Zur Lobby“ (dort heißt „Bereit“ dann „Steuerung verbinden“): sonst begänne die Runde in der Pause
  UI.bei('revanche', () => { zurLobby(); if (steuerungStand().da) sitzung?.bereit(true); else sitzung?.zurueck(); lobbyZeichnen(); });
  UI.bei('zurueck', () => { sitzung?.zurueck(); zurLobby(); });
  Ton.anbinden(s.ton, null, (s.einstellungen.volume ?? 22) / 100);
  addEventListener('keydown', taste, true); addEventListener('keyup', taste, true);
}
// Läuft eine Runde (Countdown bis Ende)? Dann kopiert game.js die Lage vor jedem Schritt (J7) für schritt()
export const an = () => !!runde && !runde.ende;
// Steht die eigene Drohne? Countdown, Wrack, im Ziel: die Physik ruht, ohne dass sich Zeit für danach ansammelt
export function haelt() { const r = runde; return !!r && !r.ende && r.regeln.haelt(performance.now()); }
// Je Physikschritt von a nach b: Ringe des Rennens. Die Zeit des Schritts schätzt die Uhr aus den Schritten seit dem letzten Bild (1/360 s je Schritt)
export function schritt(a, b) {
  const r = runde; if (!r?.rennen || r.ende) return;
  const t = performance.now(); schrittUhr = Math.min(t, Math.max(schrittUhr, t - 150) + SCHRITT_MS);
  r.rennen.schritt(a, b, schrittUhr);
}
// Je Bild im Flug, nach der Physik und der Kamera, vor dem Zeichnen
export function bild(dt) { letztesBild = performance.now(); if (runde && !runde.ende) rundeBild(dt, false); }
// T4 im Flug: Absturz und Kartenrand werden zum Wrack, Ziel und lange Bildpause ändern nichts (die gemeinsame Uhr läuft). Pausen gehen durch (false).
// „Verbindung zur Steuerung verloren“ nach einem stockenden Faden (letztes Bild über STOCKUNG_MS her) zählt wie die lange Bildpause: Der 300-ms-Wächter
// des Steuersignals schlägt dann vor dem nächsten Bild an, obwohl das Signal gleich wieder da ist. Fehlt es wirklich, kommt T4 ein Bild später erneut
const STOCKUNG_MS = 250, STEUERUNG_WEG = 'Verbindung zur Steuerung verloren';
export function faengt(grund, absturz) {
  const r = runde; if (!r || r.ende) return false;
  if (absturz) { r.regeln.absturz(); return true; }
  if (grund === 'Ziel erreicht' || grund === 'Lange Bildpause') return true;
  if (grund === STEUERUNG_WEG && performance.now() - letztesBild > STOCKUNG_MS) return true;
  r.pauseGrund = grund; return false;
}
// y0: Zustand des Spiels. In der Pause rechnet eine Nebenschleife weiter (Uhr, Wrack, Ende, Pause-Bit an den Gegner)
export function zustand(z) {
  if (z === 'fly') letztesBild = performance.now();
  const r = runde; if (!r) return;
  if (z === 'fly') { nebenStop(); document.body.classList.add('duell'); return; }
  if (r.ende || z === 'menu') return;
  nebenStart();
  if (z === 'pause') queueMicrotask(grundZeigen);       // nach T4, das #reason für das Üben beschriftet
}
// Q7: Fluggebiet. Mitten in der Runde bekommt der Gegner „aufgegeben“; das Duell endet ganz (Lobby zu, Netz aus)
export function menue() { if (!intern && (sitzung || runde)) duellBeenden(); }

// Nur mit &test (game.js, Qo): Einblick und Hilfen für Prüfungen. ?duell=auto&gegner=bot|iphone&modus=rennen|gefecht&pilot=Name öffnet die Lobby selbst
// und meldet bereit. zielen = true richtet den Schuss auf den gezeigten Gegner statt entlang der Kamera; setzen(spawn) versetzt die eigene Drohne
export function pruefzugang(params) {
  pruef = {
    zielen: false, lauf,
    get sitzung() { return sitzung; }, get transport() { return sitzung?.transport ?? null; }, get runde() { return runde; },
    get gegner() { return runde?.gegner ?? null; }, get rennen() { return runde?.rennen ?? null; }, get gefecht() { return runde?.gefecht ?? null; },
    get effekte() { return runde?.effekte ?? null; }, get strecke() { return runde?.strecke ?? vorbereitet?.strecke ?? null; }, get szene() { return spiel?.szene() ?? null; },
    get wache() { return wache !== 0; }, get ton() { return Ton; },
    setzen: p => spiel.respawn(p)
  };
  if (params?.get?.('duell') === 'auto') autoStarten(params);
  return pruef;
}

// ---------------------------------------------------------------- Lobby und Sitzung

const pilotName = id => String(spiel.einstellungen.pilot ?? '').replace(/\s+/g, ' ').trim().slice(0, 24) || 'Pilot ' + id.slice(-4).toUpperCase();
// Lobby öffnen (Knopf im Gebietsmenü) oder den Gegner wechseln: iPhone in der Nähe oder Übungsgegner, jeder mit eigenem Transport
function lobbyOeffnen(wahl) {
  const art = wahl === 'bot' ? 'bot' : 'iphone', alt = sitzung?.lobby ?? null;
  if (sitzung && art !== gegnerArt) sitzungStoppen();
  gegnerArt = art; hinweis = '';
  if (!sitzung) sitzungStarten(alt);
  wacheStarten();                                       // der Knopf im Gebietsmenü hat die Lobby schon geöffnet
  lobbyZeichnen();
}
function sitzungStarten(alt) {
  const id = neueId(), t = gegnerArt === 'bot'
    ? botTransport({ welt: spiel.welt, Drohne: spiel.Drohne, einstellungen: spiel.einstellungen, modi: spiel.modi, linie: spiel.linie })
    : passenderTransport();
  const s = sitzung = new Sitzung({ transport: t, id, name: pilotName(id), bau: t.art }), zeichnen = () => lobbyZeichnen();
  abos = [
    ...['zustand', 'geraete', 'netz', 'fehler', 'getrennt'].map(e => s.bei(e, zeichnen)),
    // Steht das Ergebnis, zeigt es, ob Revanche noch geht (Verbindung weg oder wieder da)
    ...['zustand', 'getrennt', 'verbunden'].map(e => s.bei(e, () => { const r = runde; if (r?.ende && r.ergebnis && r.verbunden !== mitGegner()) ergebnisZeigen(r); })),
    s.bei('verbunden', () => { hinweis = ''; autoBereit(); lobbyZeichnen(); }),
    s.bei('lobby', () => { autoBereit(); lobbyZeichnen(); }),
    s.bei('stille', still => { wackelt = still; if (still && runde && !runde.ende) UI.meldung('Verbindung wackelt', 2500, 'schlecht'); lobbyZeichnen(); }),
    s.bei('laden', a => { laden(a); }),
    s.bei('countdown', ({ um }) => rundeBeginnen(um)),
    // Ende über die Sitzung, ohne dass Rennen oder Gefecht es schon wissen (Sicherheitsnetz): dann aus den eigenen Zahlen
    s.bei('ergebnis', ({ grund }) => { const r = runde; if (r && !r.regeln.vorbei) r.regeln.beenden(grund, null, false); lobbyZeichnen(); }),
    s.bei('abbruch', ({ grund, ursache }) => abbruch(grund, ursache)),
    // auch nach dem eigenen Ende: späte Zielzeit oder Abschussmeldung rechnet das Ergebnis neu
    ...SPIEL.map(art => s.bei(art, m => runde?.regeln.empfangen(m))),
    s.bei('z', (m, lokal) => runde?.gegner.aufnehmen(m, lokal))
  ];
  s.start();
  s.setzeLobby({ karte: alt?.karte ?? spiel.platz(), linie: alt?.linie ?? null, modus: alt?.modus ?? 'rennen', drohne: alt?.drohne ?? spiel.einstellungen.profile });
}
function sitzungStoppen() {
  const s = sitzung; sitzung = null;
  for (const ab of abos) ab(); abos = [];
  if (!s) return;
  if (RUNDE.has(s.zustand)) s.zurueck();                // der Gegner bekommt „aufgegeben“, bevor die Verbindung endet
  s.stop();
}
// Änderung in der Lobby: beide sind danach nicht mehr bereit (Sitzung)
function aendern(teil) { hinweis = ''; sitzung?.setzeLobby(teil); lobbyZeichnen(); }
function lobbyZeichnen() {
  const s = sitzung; if (!s) return;
  const karte = Number.isInteger(s.lobby.karte) ? s.lobby.karte : spiel.platz();
  UI.lobbyAktualisieren(s, { strecken: streckenFuer(karte), karteName: spiel.karteName(karte), fehler: hinweis || null, wackelt, gegner: gegnerArt,
    steuerung: steuerungStand(), botDrohne: gegnerArt === 'bot' ? botName(s.lobby.drohne ?? spiel.einstellungen.profile) : null });
}
// Steuersignal da (Bereit sonst gesperrt), mit 6 Werten, also mit Tasten, und von der RC-N1 (rc: Bit 64 im 6. Wert). Den 6. Wert schickt der PS5-Controller
// immer (R1 ist der Abzug), die RC-N1 erst ab dem ersten Druck einer hinteren Taste oder des Auslösers; mit 5 Werten schießt die Drohne von selbst
const steuerungStand = () => { const raw = spiel.steuerung.raw; return { da: raw != null, tasten: (raw?.length ?? 0) >= 6, rc: Number.isInteger(raw?.[5]) && (raw[5] & 64) === 64 }; };
// Anzeigename der Drohne, die der Übungsgegner zur Lobby-Drohne fliegt
const botName = drohne => spiel.modi[botDrohne(drohne, spiel.modi)?.profil]?.label ?? null;
// Mit dem Gegner verbunden (nicht suchen oder aus): im Ergebnis geht dann Revanche
const mitGegner = () => !!sitzung?.gegner && sitzung.zustand !== 'suchen' && sitzung.zustand !== 'aus';
// Lobby auf oder zu. Solange sie offen ist, schaut die Wache alle 250 ms nach der Steuerung; sie endet mit der Lobby (auch von selbst, falls die Lobby
// ohne lobbyZu zugeht) und in duellBeenden
function lobbyAuf() { UI.lobbyZeigen(true); wacheStarten(); }
function lobbyZu() { UI.lobbyZeigen(false); wacheStop(); }
function wacheStarten() {
  if (wache || typeof setInterval !== 'function') return;
  steuerungZuletzt = JSON.stringify(steuerungStand());
  wache = setInterval(() => {
    if (!sitzung || !document.querySelector('#duellLobby')?.open) return wacheStop();
    const jetzt = JSON.stringify(steuerungStand()); if (jetzt !== steuerungZuletzt) { steuerungZuletzt = jetzt; lobbyZeichnen(); }
  }, 250);
}
function wacheStop() { if (wache) clearInterval(wache); wache = 0; }
// Linien für die Lobby: im geladenen Gebiet aus linie.js, sonst die Liste aus den Liniendateien des anderen Gebiets (einmal gelesen)
function streckenFuer(karte) {
  if (karte === spiel.platz()) return spiel.linie.duellStrecken();
  if (streckenAnderer.has(karte)) return streckenAnderer.get(karte);
  streckenAnderer.set(karte, []);
  const id = spiel.linie.KENNUNG?.[karte];
  if (id) Promise.resolve(spiel.linie.linienVon(id)).then(defs => {
    streckenAnderer.set(karte, (defs ?? []).filter(d => d?.id).map(d => ({ id: d.id, name: d.name ?? d.id }))); lobbyZeichnen();
  }, () => {});
  return [];
}
function autoStarten(params) {
  const E = spiel.einstellungen, name = params.get('pilot'), modus = params.get('modus');
  E.duell = true; if (name) E.pilot = name.replace(/\s+/g, ' ').trim().slice(0, 24);
  UI.anbinden(oberflaeche);                             // liest E1 neu: Knopf und Setup-Zeile wie eingeschaltet
  auto = { modus: modus === 'rennen' || modus === 'gefecht' ? modus : null };
  lobbyAuf(); lobbyOeffnen(params.get('gegner') === 'bot' ? 'bot' : 'iphone');
  if (auto.modus) sitzung.setzeLobby({ modus: auto.modus });
  autoBereit();
}
// Testschalter: bereit bis zur ersten Runde, auch nachdem eine fremde Lobby übernommen wurde (die Sitzung nimmt dann die Bereitschaft zurück)
function autoBereit() { const s = sitzung; if (auto && s && (s.zustand === 'suchen' || s.zustand === 'verbunden') && !s.bereitIch) s.bereit(true); }
// Q7 ohne den Haken menue() (Wechsel, die das Duell selbst auslöst)
function insMenue() { if (spiel.zustand() === 'menu') return; intern = true; try { spiel.menue(); } finally { intern = false; } }

// ---------------------------------------------------------------- Laden und Rundenstart

// Beide bereit: Gebiet, Drohne und Strecke des Auftrags setzen, dann geladen(abdruck der Strecke). Die Sitzung bricht selbst ab, wenn es länger als
// LADEN_MAX_MS dauert. Die Lobby bleibt dabei offen (auch auf der Seite, die schon steht) und zeigt, worauf gewartet wird; sie sperrt das Gebietsmenü
async function laden(a) {
  const s = sitzung, nr = a.runde; auto = null; hinweis = '';
  rundeWeg(); vorbereitet = null; insMenue(); lobbyAuf(); lobbyZeichnen();
  let platz = spiel.platz();
  if (Number.isInteger(a.karte) && a.karte !== platz) {
    try { platz = await spiel.karte(a.karte); } catch (e) { console.error(e); platz = -1; }
    if (sitzung !== s || s.zustand !== 'laden' || s.runde !== nr) return;      // inzwischen abgebrochen oder neue Runde
    if (platz !== a.karte) return ladenAbbrechen(spiel.karteName(a.karte) + ' konnte nicht geladen werden');
  }
  const E = spiel.einstellungen, L = spiel.linie;
  if (a.drohne && spiel.modi[a.drohne] && a.drohne !== E.profile) { profilMerken(E.profile); spiel.profil(a.drohne); }
  // Steht eine Strecke im Auftrag, die es hier nicht gibt, hat dieses iPhone einen anderen App-Stand: abbrechen statt still die erste zu nehmen
  const st = a.linie != null ? L.duellStrecke(a.linie) : L.duellStrecke(L.duellStrecken()[0]?.id);
  if (!st) return ladenAbbrechen(a.linie != null ? TEXTE.fehlt : 'Keine Strecke in diesem Gebiet');
  L.duellModus(true); L.duellZeigen(a.modus === 'gefecht' ? null : st, 0);
  vorbereitet = { nr, auftrag: a, strecke: st };
  s.geladen(streckenAbdruck(st));                      // verschiedene Ringe drüben: die Sitzung bricht für beide ab
  lobbyZeichnen();
}
// Drohne von vor dem Duell: im Speicher und in drift-1 (E1.profilVorDuell), damit sie ein Ende der App mitten im Duell übersteht (game.js stellt sie beim
// Start zurück). Nur beim ersten Wechsel: eine zweite Lobby-Drohne ändert nicht, wohin es zurückgeht
function profilMerken(p) {
  if (profilVorher) return;
  profilVorher = p; spiel.einstellungen.profilVorDuell = p; spiel.speichern();
}
// Ohne Gebiet oder Strecke geht es nicht: Runde für beide abbrechen (der Gegner sieht denselben Grund), Lobby mit dem Grund
function ladenAbbrechen(text) { vorbereitet = null; spiel.linie.duellZeigen(null); hinweis = text; sitzung?.abbrechen(text); lobbyAuf(); lobbyZeichnen(); }
// Runde ohne Ergebnis vorbei: läuft sie, zeigt das Ergebnis „Abgebrochen“; beim Laden geht es zurück in die Lobby. Fehlt drüben die Strecke, sagt der Text hier,
// dass es das andere iPhone ist
function abbruch(grund, ursache) {
  const r = runde;
  if (r) { if (!r.ende) r.regeln.beenden(grund, 'keiner', false); return; }
  vorbereitet = null; spiel.linie.duellZeigen(null);
  hinweis = grund === 'aufgegeben' ? 'Der Gegner hat abgebrochen' : ursache === 'gegner' && grund === TEXTE.fehlt ? 'Strecke fehlt auf dem anderen iPhone · bitte beide iPhones auf denselben App-Stand bringen' : grund;
  if (spiel.zustand() === 'menu') lobbyAuf();
  lobbyZeichnen();
}
// Rennen: beide am Start, die kleinere id links, die größere rechts (je 1,5 m), wenn dort frei ist; sonst genau am Start
function rennStart(st, welt, links) {
  const [x, y, z, kurs] = st.start, w = kurs * Math.PI / 180, seite = links ? -SEITE_M : SEITE_M;
  const px = x + Math.cos(w) * seite, pz = z + Math.sin(w) * seite;          // rechts von Kurs k ist (cos k, 0, sin k)
  return welt && spiel.linie.frei(welt, px, y, pz, (welt.radius ?? .2) + .3) ? [px, y, pz, kurs] : [x, y, z, kurs];
}
// Namen des Gegners für eine Runde. erKurz steht oben in der Anzeige und in den Meldungen, wie vor den Stärken („Übungsgegner“, ein iPhone mit seinem Namen):
// .dEr ist höchstens 9em breit, und in einer Meldung stünde die Stärke zwischen deren eigenen Trennern („Absturz · Punkt für Übungsgegner · Profi · neu in 3 s“).
// erName steht an der Marke und im Ergebnis, beim Übungsgegner mit der Stärke dieser Runde (stand.stufe, gelesen beim Laden), nicht der jetzt in der Lobby
// gewählten, etwa „Übungsgegner · Profi“
const erKurz = s => s.gegner?.name || 'Gegner';
const erName = s => { const stufe = s.transport?.art === 'bot' ? s.transport.stand?.stufe : null; return stufe ? botTitel(stufe) : erKurz(s); };
// Countdown: Regeln anlegen, Gegner und Effekte in die Szene, Drohne an den Start (die Physik hält bis LOS), Lobby zu.
// Steht das Spiel nicht mehr im Gebiet des Auftrags (oder baut es gerade ein anderes), gälte die Runde in zwei Welten: dann für beide abbrechen
function rundeBeginnen(um) {
  const s = sitzung, v = vorbereitet; if (!s || !v || v.nr !== s.runde) return;
  vorbereitet = null;
  const a = v.auftrag, st = v.strecke, modus = a.modus === 'gefecht' ? 'gefecht' : 'rennen', jetzt = () => performance.now();
  if ((Number.isInteger(a.karte) && spiel.platz() !== a.karte) || !spiel.welt()) { spiel.linie.duellZeigen(null); s.abbrechen('Gebiet gewechselt'); return; }
  // Gefecht: Startplatz [0] für die kleinere id wie beim Übungsgegner (gefechtStarts); Rennen: links die kleinere id
  const erstes = !s.gegner || s.id < s.gegner.id, welt = spiel.welt();
  let regeln, spawn;
  if (modus === 'rennen') { regeln = new Rennen({ sitzung: s, strecke: st, jetzt }); spawn = rennStart(st, welt, erstes); }
  else { const [p0, p1] = gefechtStarts(st); spawn = erstes ? p0 : p1; regeln = new Gefecht({ sitzung: s, welt: spiel.welt, jetzt, spawnIch: spawn, spawnEr: erstes ? p1 : p0 }); }
  regeln.start(um);
  // Modell des Gegners: seine Drohne. Der Übungsgegner fliegt zur Lobby-Drohne die aus botDrohne (Acro-Drohnen fliegt sein Regler nicht)
  const eigene = spiel.modi[a.drohne] ? a.drohne : spiel.einstellungen.profile;
  const szene = spiel.szene(), profil = s.transport.art === 'bot' ? botDrohne(a.drohne ?? eigene, spiel.modi)?.profil ?? BOT.profil : eigene;
  const gegner = new Gegner({ szene, modell: p => spiel.drohnenModell(p, { einpassen: spiel.einpassen() }), profil }), effekte = new Effekte({ szene });
  const r = runde = { nr: s.runde, modus, strecke: st, regeln, rennen: modus === 'rennen' ? regeln : null, gefecht: modus === 'gefecht' ? regeln : null, gegner, effekte, spawn,
    ich: s.name, er: erName(s), erKurz: erKurz(s), ende: false, weg: false, ergebnis: null, zaehler: null, vorzeichnen: true, kompiliert: null, pauseGrund: '' };
  vorbereiten(r); abonnieren(r);
  Ton.lautstaerke((spiel.einstellungen.volume ?? 22) / 100);
  UI.ergebnisVerbergen(); UI.meldung(''); lobbyZu();
  document.body.classList.add('duell');
  // Ohne geladene Welt startet game.js nicht (false): Runde weg, für beide abbrechen
  if (spiel.starten(spawn) === false) { rundeWeg(); document.body.classList.remove('duell'); s.abbrechen('Gebiet gewechselt'); }
}
// Programme des Gegners schon im Countdown übersetzen (wie ansicht.js einsetzen) und bis LOS ohne Ausschnittprüfung zeichnen: Metal übersetzt erst beim
// ersten echten Zeichnen ganz, das kostete sonst mitten im Flug bis zu 0,5 s. Die Effekte zeichnen sich dafür selbst zweimal leer
function vorbereiten(r) {
  const m = r.gegner.modell, w = spiel.renderer(), sz = spiel.szene(), e = r.effekte;
  for (const o of [m?.userData.koerper, m?.userData.propeller]) if (o) o.frustumCulled = false;
  if (!w?.compileAsync) return;
  r.kompiliert = Promise.all([r.gegner.gruppe, e.linien, e.punkte, e.blitze].map(o => w.compileAsync(o, spiel.kamera, sz))).catch(() => {});
}
function vorzeichnen(r, t) {
  const g = r.gegner, m = g.modell;
  if (r.regeln.los !== null && t >= r.regeln.los) {
    r.vorzeichnen = false; for (const o of [m?.userData.koerper, m?.userData.propeller]) if (o) o.frustumCulled = true; return;
  }
  // Noch keine Probe vom Gegner: einmal je Bild 2 m hinter der Kamera mitzeichnen (gezeichnet, aber kein Pixel im Bild)
  if (!g.sichtbar && m) { const k = spiel.kamera; g.gruppe.visible = true; g.gruppe.position.set(0, 0, 2).applyQuaternion(k.quaternion).add(k.position); }
}
// Meldungen nennen den Gegner kurz (erKurz): „Absturz · Punkt für Übungsgegner · neu in 3 s“
function abonnieren(r) {
  const g = r.regeln, er = () => r.erKurz, aktiv = () => r === runde && !r.ende;
  // Nach einem Abschuss bleibt der Gegner bis zu seinem nächsten Zustand (Wrack-Bit, bis ~1 Bild + Laufzeit) treffbar: solche Nachzügler-Treffer
  // überschreiben „Abschuss!“ und die rote Marke nicht (der Gegner steht frühestens nach GEFECHT.wrackMs wieder auf)
  let abschussBis = -Infinity;
  g.bei('ende', e => rundeEnde(r, e));
  g.bei('ergebnis', e => { if (r === runde && r.ende) { r.ergebnis = e; ergebnisZeigen(r); } });   // späte Zielzeit oder Abschussmeldung
  g.bei('neu', p => { if (aktiv() && p) spiel.respawn(p); });
  if (r.rennen) {
    g.bei('absturz', () => knall(r, 'Absturz · weiter in 2 s'));
    g.bei('ziel', ms => { if (aktiv()) UI.meldung('Im Ziel · ' + uhr(ms), 4000, 'gut'); });
    g.bei('zielEr', () => { if (aktiv() && !r.rennen.imZiel) UI.meldung(er() + ' ist im Ziel', 2500, 'schlecht'); });
  } else {
    g.bei('absturz', () => knall(r, 'Absturz · Punkt für ' + er() + ' · neu in 3 s'));
    g.bei('abgeschossen', () => { if (aktiv()) UI.getroffen(0); knall(r, 'Abgeschossen von ' + er() + ' · neu in 3 s', false); });   // den Knall spielt das Gefecht selbst
    g.bei('abschuss', () => { if (aktiv()) { abschussBis = performance.now() + 1800; UI.meldung('Abschuss!', 1800, 'gut'); UI.trefferMarke(true); } });
    g.bei('treffer', () => { if (aktiv() && performance.now() >= abschussBis) { UI.meldung('Treffer!', 450, 'gut'); UI.trefferMarke(); } });
    g.bei('getroffen', schild => { if (aktiv()) UI.getroffen(schild); });
    g.bei('gegnerAbsturz', () => { if (aktiv()) UI.meldung(er() + ' ist abgestürzt · Punkt für dich', 1800, 'gut'); });
    g.bei('ueberhitzt', () => { if (aktiv()) UI.meldung('Überhitzt', 1200, 'schlecht'); });
  }
}
// Eigener Absturz oder Abschuss: Explosion am eigenen Ort (in FPV füllt der Blitz kurz das Bild), Meldung mit der Wartezeit
function knall(r, text, ton = true) {
  if (r !== runde || r.ende) return;
  r.effekte.explosion(spiel.drohne.p.clone()); if (ton) Ton.explosion(); UI.meldung(text, 2600, 'schlecht');
}
const uhr = ms => { const h = Math.floor(Math.max(0, ms) / 10 + 1e-7); return Math.floor(h / 6000) + ':' + String(Math.floor(h / 100) % 60).padStart(2, '0') + ',' + String(h % 100).padStart(2, '0'); };

// ---------------------------------------------------------------- Runde

function rundeBild(dt, pause) {
  const r = runde, s = sitzung, t = performance.now(), g = r.gegner, d = spiel.drohne;
  s?.takt();                                            // bildgenauer Wechsel auf 'laeuft'; kann die Runde auch beenden
  if (r !== runde || r.ende) return;
  // Der Gast führt LOS im Countdown mit dem Uhrabgleich nach: maßgeblich ist sitzung.um
  if (s && (s.zustand === 'countdown' || s.zustand === 'laeuft') && Number.isFinite(s.um) && r.regeln.los !== s.um) {
    r.regeln.los = s.um; if (r.gefecht) r.gefecht.ende = s.um + GEFECHT.rundeMs;
  }
  g.bild(t, dt);
  if (r.vorzeichnen) vorzeichnen(r, t);
  if (r.rennen) {
    r.rennen.bild(t); if (r.ende) return;
    spiel.linie.duellZeigen(r.strecke, Math.min(r.rennen.naechster, r.rennen.ringe - 1));
  } else {
    // Schuss von der eigenen Drohne in Blickrichtung der Kamera (Bildmitte = Fadenkreuz, auch in den Außenansichten)
    blick.set(0, 0, -1).applyQuaternion(spiel.kamera.quaternion); pos.copy(d.p);
    if (pruef?.zielen && g.sichtbar) blick.subVectors(g.p, pos).normalize();
    r.gefecht.bild(dt, { kameraPos: pos, kameraBlick: blick, feuer: !pause && feuer(), autofeuer: autofeuer(), gegner: g, effekte: r.effekte, ton: Ton, pause });
    if (r.ende) return;
  }
  r.effekte.bild(dt);
  s?.zustandSenden(d, r.regeln.bits(pause));
  if (pause) return;                                    // Anzeige, Marke und Countdown zeigt das Pausenbild nicht
  if (r.rennen) UI.hudRennen(r.rennen, r.erKurz); else UI.hudGefecht(r.gefecht, r.erKurz);
  // Marke mit dem langen Namen (Übungsgegner mit Stärke). Schild an der Marke aus den Bits der fremden Drohne: Pause (4); Schutz (8) gibt es nur im Gefecht
  UI.marke(g.sichtbar ? g.bildschirm(spiel.kamera, innerWidth, innerHeight) : null, r.er, g.f & 4 ? 'Pause' : r.gefecht && g.f & 8 ? 'Schutz' : '');
  // Gepiept wird höchstens ab 3 (ein Countdown mit Zuschlag für die Laufzeit ist etwas länger als 3 s)
  const ms = r.regeln.countdownMs(t), n = ms > 0 ? Math.min(3, Math.ceil(ms / 1000)) : 0;
  UI.countdown(ms); if (n !== r.zaehler) { r.zaehler = n; Ton.zaehlen(n); }
}
// Abzug: Bit 1 der Tasten, also R1 am PS5-Controller oder an der RC-N1 eine hintere Taste oder der Auslöser; am Mac Taste F. Autofeuer schaltet das Setup;
// ohne Tasten im Signal (5 Werte: RC-N1 vor dem ersten Tastendruck oder am Mac) ist es immer an
const feuer = () => (spiel.steuerung.tasten & 1) === 1 || feuerTaste;
const autofeuer = () => spiel.einstellungen.autofeuer === true || !((spiel.steuerung.raw?.length ?? 0) >= 6);
// Pause im Duell: Die Drohne steht, ist unverwundbar, der Gegner sieht „Pause“. Die Uhr läuft weiter, also rechnet die Runde nebenher
function nebenStart() {
  if (neben || typeof requestAnimationFrame !== 'function') return;
  nebenZuletzt = performance.now();
  const takt = () => {
    neben = 0; const r = runde, z = spiel.zustand();
    if (!r || r.ende || z === 'fly' || z === 'menu') return;
    const t = performance.now(), dt = Math.min(.15, Math.max(0, (t - nebenZuletzt) / 1000)); nebenZuletzt = t;
    rundeBild(dt, true); neben = requestAnimationFrame(takt);
  };
  neben = requestAnimationFrame(takt);
}
function nebenStop() { if (neben) cancelAnimationFrame(neben); neben = 0; }
// Überschrift der Pause: „Parcours  /  Duell · Rennen“ statt „Freiflug“, der Grund dahinter
function grundZeigen() {
  const r = runde, e = document.querySelector('#reason'); if (!r || r.ende || spiel.zustand() !== 'pause' || !e) return;
  const g = r.pauseGrund && r.pauseGrund !== 'Freiflug' ? ' · ' + r.pauseGrund : '';
  e.textContent = spiel.karteName(spiel.platz()) + '  /  Duell · ' + (r.rennen ? 'Rennen' : 'Gefecht') + g;
}
// Ende aus Rennen oder Gefecht (eigene Feststellung, Nachricht oder Abbruch): Ergebnis im Pausenbild, das Spiel hält an
function rundeEnde(r, e) {
  if (r !== runde || r.ende) return;
  r.ende = true; r.ergebnis = e; nebenStop(); feuerTaste = false; aufraeumen(r);
  UI.countdown(null); UI.meldung('');
  if (e.sieger === 'ich') Ton.sieg(); else if (e.sieger === 'er') Ton.niederlage();
  ergebnisZeigen(r);
  const z = spiel.zustand(); if (z === 'fly' || z === 'pause' || z === 'crash') spiel.anhalten('finish');
  lobbyZeichnen();
}
// Ergebnis mit dem langen Namen (erName). verbunden: noch mit dem Gegner verbunden (Revanche möglich); ändert sich das, solange das Ergebnis steht, zeigt die Sitzung es neu (abos)
function ergebnisZeigen(r) { r.verbunden = mitGegner(); UI.ergebnisZeigen(r.ergebnis, { modus: r.modus, ich: r.ich, er: r.er, verbunden: r.verbunden }); }
// Gegner und Effekte aus der Szene, am Rundenende (vor jedem Kartenwechsel nötig: die Karte gibt beim Aufräumen frei, was in ihrer Szene hängt).
// Freigegeben wird erst, wenn three mit dem Übersetzen fertig ist
function aufraeumen(r) {
  if (r.weg) return; r.weg = true;
  for (const o of [r.gegner.gruppe, r.effekte.linien, r.effekte.punkte, r.effekte.blitze]) o.removeFromParent();
  Promise.resolve(r.kompiliert).then(() => { r.gegner.entfernen(); r.effekte.entfernen(); });
  spiel.neuZeichnen();
}
// Runde ganz weg (Ergebnis verlassen, neues Laden, Duell aus): Anzeige, Ergebnis und Duellstrecke
function rundeWeg() {
  const r = runde; runde = null; nebenStop(); feuerTaste = false;
  if (!r) return;
  r.ende = true; aufraeumen(r);
  UI.hudRennen(null); UI.marke(null); UI.countdown(null); UI.meldung(''); UI.ergebnisVerbergen();
  spiel.linie.duellZeigen(null);
}
// Revanche oder Zur Lobby: Ergebnis weg, ins Gebietsmenü, Lobby offen; die Sitzung bleibt verbunden
function zurLobby() {
  rundeWeg(); document.body.classList.remove('duell'); insMenue();
  lobbyAuf(); lobbyZeichnen();
}
// Lobby geschlossen oder Fluggebiet: Runde aufgeben, Netz aus, Übungsspiel wie vorher (auch die Drohne von vor dem Duell, der Eintrag in drift-1 geht weg)
function duellBeenden() {
  sitzungStoppen(); rundeWeg();
  vorbereitet = null; auto = null; hinweis = ''; wackelt = false;
  spiel.linie.duellModus(false); document.body.classList.remove('duell'); lobbyZu();
  const p = profilVorher, E = spiel.einstellungen, gemerkt = 'profilVorDuell' in E; profilVorher = null; delete E.profilVorDuell;
  if (p && p !== E.profile && spiel.modi[p]) spiel.profil(p); else if (gemerkt) spiel.speichern();
}

// Tasten im Duell: F ist der Abzug (sonst Vollbild), kein Neustart (R), kein Rückspulen (⌫), Enter fliegt nur aus der Pause weiter (kein Übungsflug aus dem Ergebnis)
function taste(ev) {
  const r = runde; if (!r || !spiel || ev.metaKey || ev.ctrlKey || ev.altKey) return;
  const z = spiel.zustand();
  if (ev.code === 'KeyF') {
    const fliegt = z === 'fly' && !r.ende; if (!fliegt && !feuerTaste) return;      // in der Pause bleibt F der Vollbildschalter
    feuerTaste = ev.type === 'keydown' && fliegt; ev.preventDefault(); ev.stopImmediatePropagation(); return;
  }
  if (ev.type === 'keydown' && (ev.code === 'KeyR' || ev.code === 'Backspace' || (ev.code === 'Enter' && z !== 'pause'))) ev.stopImmediatePropagation();
}
