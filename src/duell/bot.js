// Übungsgegner (docs/2026-12-24-duell-design.md, B3): ein Transport wie in netz.js, hinter dem kein zweites iPhone steht, sondern ein Gegner im selben Gerät.
// Er meldet sich als Gerät „Übungsgegner“ und antwortet der Sitzung (src/duell/sitzung.js) wie eine Gegenseite: Hallo, Pong auf jeden Ping, übernimmt jede Lobby
// und ist sofort bereit, meldet geladen, sobald die Strecke der Runde da ist, und schickt ab LOS-Ankündigung 30-mal je Sekunde seinen Zustand.
// Er fliegt eine eigene Drohne mit dem Lotsen der Ideallinie (lotse aus src/linie.js: derselbe Regler wie der Autopilot), und zwar die Drohne der Lobby (botDrohne),
// und spielt nach denselben Regeln wie ein Mensch (Rennen und Gefecht aus rennen.js und gefecht.js): im Rennen einmal ins Ziel, im Gefecht auf der Linie hin und
// zurück (der Lotse bremst vor jedem Ende ab und wendet). Er nimmt Treffer, explodiert, steigt nach dem Wrack mit Schutz wieder ein und schießt zurück, wenn der Pilot vor ihm im Kegel liegt
// (Treffer zufällig nach botTrefferChance mit den Werten der Stufe, fester Startwert über saat). Uhr = jetzt der Sitzung, der Versatz ist also 0.
// Stärke (BOT_STUFEN in zustand.js): stufe (Name oder () => Name) oder sonst einstellungen.botStufe, gelesen zu Beginn jeder Runde; stand.stufe nennt die der Runde.
// Leicht zögert vor dem ersten Schuss, Mittel ist der bisherige Gegner, Schwer und Profi drehen im Gefecht die Nase zum Piloten (Lage von vor zielVerzugMs) und
// kehren um, wenn der Pilot weit hinter ihnen ist (BOT_JAGEN, Pause je Stufe); je weiter die Nase am Piloten vorbeizeigt, desto seltener treffen sie (trefferAmRand),
// Ausweichen lohnt sich also. Schwer schießt nicht nach hinten (schussWinkelGrad). Hitze wie beim Menschen (GEFECHT): Dauerfeuer überhitzt, dann Pause bis wiederFreiBei.
// Wie bei den echten Transporten kommt nichts aus dem Aufruf heraus: Antworten und Ereignisse folgen danach (Microtask).
// takt: true = eigenes Uhrwerk alle 16 ms; false = der Aufrufer ruft ticken() selbst (je Bild oder in Prüfungen mit simulierter Zeit).
import { Vector3, Quaternion } from 'three';
import { PROTOKOLL, SENDE_HZ, BOT, GEFECHT, BOT_STUFEN, BOT_STUFE, BOT_GIMBAL_GRAD, BOT_JAGEN, BOT_ZIELEN } from './zustand.js';
import { Rennen } from './rennen.js';
import { Gefecht, gefechtStarts } from './gefecht.js';
import { zustandsNachricht } from './sitzung.js';

// Größte gültige id: Der Pilot hat immer die kleinere, ruft also an, leitet die Runde und schickt LOS
export const BOT_ID = 'ffffffffffffffff', BOT_NAME = 'Übungsgegner';
const LADEN_MS = 250, NACHLAUF_MS = 1500, GRAD = Math.PI / 180, VORHALT_S = 1 / 3;          // VORHALT_S: Zielen, siehe zielKurs
const PERIODE = 1000 / SENDE_HZ, SPIEL = PERIODE / 4;          // Sendetakt wie zustandSenden der Sitzung
const verteilen = (abos, e) => { for (const f of abos.slice()) try { f(e); } catch (x) { console.error(x); } };
const zufallAus = saat => { let s = saat >>> 0; return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; };

// Höchstes Tempo für BOT.profil (Anteil an dessen Vorgabe), wenn er für eine Drohne ohne Lageregelung einspringt. 1 = genau die Vorgabe von DJI FPV Sport, die der
// Autopilot auf allen Linien fliegt (tools/linie_pruefen.cjs); schneller verlangt die Kurve mehr Querbeschleunigung, als die Drohne hat (aquer 10, accel 10,8 m/s²).
// Für die Stufen gilt es im Verhältnis zu „Mittel“, höchstens aber 1 (siehe botDrohne): Leicht 0,8 / 0,92 ≈ 0,87, Mittel, Schwer und Profi 1
export const BOT_TEMPO_MAX = 1;
// Gültiger Name einer Stärke: nur Text. Fehlende, unbekannte oder geerbte Werte (etwa '__proto__') und alles andere (etwa ein Array ['profi'] aus einem kaputten
// Speicherstand, das Object.hasOwn sonst als 'profi' gelten ließe) ergeben die Vorgabe BOT_STUFE
export const botStufe = wert => (typeof wert === 'string' && Object.hasOwn(BOT_STUFEN, wert) ? wert : BOT_STUFE);
// Anzeigename in Flug und Ergebnis, etwa „Übungsgegner · Profi“
export const botTitel = stufe => BOT_NAME + ' · ' + BOT_STUFEN[botStufe(stufe)].name;
// Drohne und Tempo des Übungsgegners zur Drohne der Lobby (modi = R3 aus src/game.js). Gleiche Drohne für beide: Kann der Regler sie fliegen (Modus mit Lageregelung,
// speed), fliegt er genau sie mit stufe.tempo × Vorgabe. Acro-Drohnen (5″ Freestyle, Race, Whoop …) fliegt der Regler nicht: Dann fliegt er BOT.profil, so schnell,
// dass er etwa die Zeit Vorgabe(Drohne) / stufe.tempo braucht, höchstens BOT_TEMPO_MAX × min(1, stufe.tempo / BOT.tempo). Die Obergrenze im Verhältnis zu „Mittel“
// hält Leicht auch dort langsamer, wo DJI FPV Sport die Vorgabe der Lobby-Drohne gar nicht schafft (Acro, Race, Long Range auf allen Linien: vorher flogen dort alle
// vier Stufen mit 1,0, jetzt Leicht 0,87); Mittel bleibt genau wie vorher. strecke (Duellstrecke, freiwillig) liefert die Vorgaben; ohne sie gilt die Obergrenze.
// Unbekannte oder fehlende Drohne: BOT.profil mit stufe.tempo. stufe = Werte aus BOT_STUFEN (oder ihr Name); ohne sie „Mittel“, also genau wie vorher mit BOT.tempo
export function botDrohne(drohne, modi, strecke = null, stufe = BOT_STUFEN[BOT_STUFE]) {
  const w = typeof stufe === 'string' ? BOT_STUFEN[botStufe(stufe)] : stufe ?? BOT_STUFEN[BOT_STUFE];
  if (modi?.[drohne]?.speed) return { profil: drohne, tempo: w.tempo };
  if (!modi?.[drohne]) return { profil: BOT.profil, tempo: w.tempo };
  const eigen = strecke?.vorgabe?.(BOT.profil), fremd = strecke?.vorgabe?.(drohne), grenze = BOT_TEMPO_MAX * Math.min(1, w.tempo / BOT.tempo);
  const tempo = eigen > 0 && fremd > 0 ? Math.min(grenze, w.tempo * eigen / fremd) : grenze;
  return { profil: BOT.profil, tempo };
}

// Schussgeometrie (rein, auch für Prüfungen): Liegt der Pilot an p treffbar vor der Drohne d ({ p, v, q, heading, speed })? { a: Abstand in m, grad: Winkel in °
// zwischen Nase bzw. Flugrichtung und Pilot } oder null. In Reichweite der Stufe w; ohne Zielen ein Kegel um die Flugrichtung (wie bisher), mit Zielen waagerecht
// um die Nase f = (sin h, 0, −cos h) und senkrecht bis BOT_GIMBAL_GRAD (so weit neigt er den Blick). Zustand des Piloten und Sicht prüft der Transport (treffbar)
const _v = new Vector3(), _blick = new Vector3();
export function botTreffbar(w, d, p) {
  const v = _v.subVectors(p, d.p), a = v.length(); if (a < 1 || a > w.reichweite) return null;
  let grad;
  if (w.zielen) {
    const h = d.heading, waag = Math.hypot(v.x, v.z);
    if (Math.abs(Math.atan2(v.y, waag)) / GRAD > BOT_GIMBAL_GRAD || waag < 1e-6) return null;
    grad = Math.acos(Math.max(-1, Math.min(1, (v.x * Math.sin(h) - v.z * Math.cos(h)) / waag))) / GRAD;
    // nicht nach hinten (schussWinkelGrad unter 180): Winkel zwischen Flugrichtung und Pilot, waagerecht; im Stand gilt die Grenze nicht
    if (w.schussWinkelGrad < 180 && d.speed > 2) { let x = Math.atan2(v.x, -v.z) - Math.atan2(d.v.x, -d.v.z); x = Math.atan2(Math.sin(x), Math.cos(x)); if (Math.abs(x) > w.schussWinkelGrad * GRAD) return null; }
  } else {
    if (d.speed > 2) _blick.copy(d.v).normalize(); else _blick.set(0, 0, -1).applyQuaternion(d.q);
    grad = Math.acos(Math.max(-1, Math.min(1, v.dot(_blick) / a))) / GRAD;
  }
  return grad > w.kegelGrad ? null : { a, grad };
}
// Trefferchance eines Schusses (rein): trefferNah bis trefferFern über den Abstand a. Die zielenden Stufen verlieren dazu mit dem Zielfehler grad (Winkel zwischen
// Nase und Pilot): in der Mitte des Kegels die volle Chance, am Rand nur noch trefferAmRand davon, dazwischen linear. Wer ausweicht, liegt öfter am Rand: Die Nase
// folgt ihm mit zielVerzugMs und dem Gierregler (Gegenprüfung 25.12., Pilot 30 m voraus, ±40 m quer mit 20 m/s: Schwer trifft 0,37-mal so oft wie ohne Ausweichen,
// vorher 0,52, Profi 0,58-mal, vorher 0,81). Leicht und Mittel (trefferAmRand 1): nur der Abstand, wie bisher
export function botTrefferChance(w, a, grad) {
  const p = w.trefferNah + (w.trefferFern - w.trefferNah) * Math.min(1, a / w.reichweite);
  return w.trefferAmRand < 1 ? p * (1 - (1 - w.trefferAmRand) * Math.min(1, grad / w.kegelGrad)) : p;
}

// strecke: Duellstrecke, (auftrag) => Duellstrecke oder null (dann linie.duellStrecke(auftrag.linie)); linie = Modul src/linie.js (duellStrecke, lotse).
// stufe: Name aus BOT_STUFEN oder () => Name, geht vor einstellungen.botStufe (E1.botStufe aus der Lobby); beides zu Beginn jeder Runde gelesen
export function botTransport({ welt, Drohne, einstellungen, modi, strecke = null, linie = null, jetzt = () => performance.now(), takt = true,
  saat = (Math.random() * 2 ** 32) >>> 0, name = BOT_NAME, stufe = null } = {}) {
  const abos = [], zufall = zufallAus(saat), blick = new Vector3(), weg = new Vector3();
  let an = false, verbunden = false, hallo = false, uhrwerk = null, letzterTick = null, runde = null;
  const melde = e => queueMicrotask(() => { if (an) verteilen(abos, e); });
  const schicke = obj => melde({ art: 'daten', text: JSON.stringify(obj) });
  const leeren = () => { verbunden = hallo = false; runde = null; };

  // ---------------------------------------------------------------- Runde
  // Die Strecke gibt es erst, wenn das Gebiet geladen ist: bis dahin fragt ticken() nach, dann geladen (die Sitzung bricht selbst nach LADEN_MAX_MS ab)
  function streckeVon(a) {
    const st = (typeof strecke === 'function' ? strecke(a) : strecke) ?? linie?.duellStrecke?.(a.linie ?? linie?.duellStrecken?.()[0]?.id);
    if (!st || (a.linie != null && st.id !== a.linie)) return null;
    // noch die Linien des alten Gebiets: warten (karte = Platz wie linie.KENNUNG oder die Kennung selbst)
    const karte = typeof a.karte === 'number' ? linie?.KENNUNG?.[a.karte] : a.karte;
    return typeof karte === 'string' && typeof st.karte === 'string' && st.karte && karte !== st.karte ? null : st;
  }
  function aufbauen(r) {
    const st = streckeVon(r.auftrag); if (!st) return false;
    r.strecke = st;
    const sitzung = { senden: obj => schicke({ ...obj, r: r.nr }) };      // Meldungen der Regeln laufen mit der Runde zur Sitzung
    // Stärke der Runde (gilt bis zu ihrem Ende, eine neue Wahl in der Lobby ab der nächsten). Drohne der Lobby; ohne Wahl die des Piloten (der Zusammenbau wechselt dann nicht)
    const e = typeof einstellungen === 'function' ? einstellungen() : einstellungen, wahl = typeof stufe === 'function' ? stufe() : stufe;
    r.stufe = botStufe(wahl ?? e?.botStufe); r.werte = BOT_STUFEN[r.stufe];
    const { profil, tempo } = botDrohne(r.auftrag.drohne ?? e?.profile, modi, st, r.werte);
    r.profil = profil; r.tempo = tempo;
    r.lotse = linie.lotse(st, { Drohne, einstellungen: e, modi, welt, profil, tempo, pendeln: r.modus === 'gefecht' });
    if (r.modus === 'gefecht' && r.werte.zielen) r.lotse.blick = d => zielKurs(r, d);
    if (r.modus === 'rennen') {
      r.spiel = r.rennen = new Rennen({ sitzung, strecke: st, jetzt }); r.lotse.neu(st.start, true);
      r.rennen.bei('neu', p => r.lotse.neu(p, true));
    } else {
      // Startpunkt [1] mit Blick zum Piloten: Er fliegt die Linie zuerst rückwärts, ihm entgegen; nach dem Wrack von dort wieder
      const [a, b] = gefechtStarts(st);
      r.spiel = r.gefecht = new Gefecht({ sitzung, welt, jetzt, spawnIch: b, spawnEr: a, zufall }); r.lotse.neu(b, false);
      r.gefecht.bei('neu', p => r.lotse.neu(p, false));
    }
    if (r.los !== null) r.spiel.start(r.los);
    return true;
  }
  function laden(m) {
    if (!linie?.lotse) return schicke({ t: 'abbruch', runde: m.runde, grund: 'Übungsgegner ohne Lotsen' });
    runde = { nr: m.runde, auftrag: m, modus: m.modus === 'gefecht' ? 'gefecht' : 'rennen', strecke: null, profil: null, tempo: null, lotse: null, spiel: null, rennen: null, gefecht: null,
      geladenAb: jetzt() + LADEN_MS, geladen: false, los: null, faellig: -Infinity, vorbeiSeit: null, spieler: null, naechsterSchuss: 0, schuesse: 0, treffer: 0,
      // Stärke (aufbauen), Lagen des Piloten der letzten Sekunde (Zielen), eigene Hitze, Zögern, Jagen
      stufe: null, werte: null, verlauf: [], hitze: 0, ueberhitzt: false, letzterSchuss: -Infinity, imKegelSeit: null, jagdAb: 0, umkehrZeit: -Infinity, umkehrungen: 0 };
  }
  // LOS in derselben Uhr wie die Sitzung
  function los(m) {
    const r = runde; if (!r || m.runde !== r.nr || r.los !== null || !Number.isFinite(m.um)) return;
    r.los = m.um; r.spiel?.start(m.um);
  }

  // Physik seit dem letzten Tick; das Rennen bekommt jeden Physikschritt mit seiner Zeit (Ringzeit genauer als ein Tick). Im Gefecht wendet der Lotse selbst (pendeln)
  function fliegen(r, t, sek) {
    let ts = t - sek * 1000;
    r.lotse.schritt(sek, r.rennen ? (a, b) => { ts += 1000 / 360; r.rennen.schritt(a, b, Math.min(ts, t)); } : null);
    if (r.lotse.absturz) r.spiel.absturz();
  }
  // Pilot da (Zielen, Jagen): Zustand jünger als 500 ms, weder Wrack (2) noch Pause (4); mit Schutz (8) ist er da, nur treffen geht dann nicht
  const pilotDa = (s, t) => !!s && t - s.zeit <= 500 && !(s.f & 6);
  // Ziel beim Zielen: Lage des Piloten von vor zielVerzugMs (jüngste so alte Lage, sonst die älteste der letzten Sekunde)
  function zielLage(r, t) {
    const v = r.verlauf, grenze = t - r.werte.zielVerzugMs;
    for (let i = v.length - 1; i >= 0; i--) if (v[i].zeit <= grenze) return v[i].p;
    return v[0]?.p ?? r.spieler.p;
  }
  // Sollkurs für den Regler (Zählung wie d.heading) zum Ziel, oder null: Pilot nicht da oder weiter als reichweite × anFaktor, dann Nase in Flugrichtung.
  // Gepeilt wird aus der eigenen Lage in VORHALT_S: Der Gierregler (3/s) hinkt einem Ziel, das durch den eigenen Flug seitlich wandert, sonst um 1/3 s hinterher
  // (gemessen: Gerade mit 26 m/s, Pilot schwebt 50 m seitlich, Profi erst nach 1,18 s im Kegel, so nach 0,85 s). Die Bewegung des Piloten bleibt ungeschätzt
  function zielKurs(r, d) {
    const s = r.spieler, t = jetzt(); if (!pilotDa(s, t)) return null;
    const z = zielLage(r, t); if (d.p.distanceTo(z) > r.werte.reichweite * BOT_ZIELEN.anFaktor) return null;
    const dx = z.x - (d.p.x + d.v.x * VORHALT_S), dz = z.z - (d.p.z + d.v.z * VORHALT_S);
    return Math.hypot(dx, dz) < 1 ? null : Math.atan2(dx, -dz);
  }
  // Liegt der Pilot treffbar vor ihm (botTreffbar mit den Werten der Stufe), ist sein Zustand jünger als 500 ms, ist er weder Wrack (2) noch in Pause (4) oder im
  // Schutz (8), und ist die Sicht frei? { a, grad } oder null
  function treffbar(r, t) {
    const s = r.spieler, d = r.lotse.drohne;
    if (!s || t - s.zeit > 500 || (s.f & 14)) return null;
    const z = botTreffbar(r.werte, d, s.p); if (!z) return null;
    return r.gefecht.wand(d.p, weg.subVectors(s.p, d.p).multiplyScalar(1 / z.a), z.a - GEFECHT.kugel) === null ? z : null;
  }
  // Schuss, wenn der Pilot treffbar vor ihm liegt (mit zoegernMs erst, wenn er es so lange ununterbrochen ist), im Takt der Stufe und nicht überhitzt. Ob er trifft,
  // entscheidet der Zufall (botTrefferChance: Abstand, bei den zielenden Stufen auch der Zielfehler); der Treffer geht wie bei einem Menschen als {t:'treffer'} an den
  // Getroffenen, der entscheidet.
  // Jeder Schuss heizt um hitzeJeSchuss, bei 1 ist er überhitzt (wie Gefecht.schiessen). true = geschossen
  function schiessen(r, t) {
    const w = r.werte;
    if (!w.zoegernMs && (t < r.naechsterSchuss || r.ueberhitzt)) return false;
    const z = treffbar(r, t);
    if (!z) { r.imKegelSeit = null; return false; }
    r.imKegelSeit ??= t;
    if (t - r.imKegelSeit < w.zoegernMs || t < r.naechsterSchuss || r.ueberhitzt) return false;
    const g = r.gefecht;
    r.naechsterSchuss = t + 1000 / w.schussHz; r.letzterSchuss = g.letzterSchuss = t; g.schutz = false; r.schuesse++;
    r.hitze = Math.min(1, r.hitze + GEFECHT.hitzeJeSchuss); if (r.hitze >= 1 - 1e-9) { r.hitze = 1; r.ueberhitzt = true; }
    if (zufall() < botTrefferChance(w, z.a, z.grad)) { r.treffer++; g.senden({ t: 'treffer', s: GEFECHT.schaden }); }
    return true;
  }
  // Abkühlen in jedem Tick ohne Schuss: wenn seit dem letzten Schuss mehr als ein Schusstakt vergangen ist (er feuert nicht mehr) oder er überhitzt ist.
  // Die Hitze der Gefecht-Instanz taugt dafür nicht, deren bild() kühlt ohne Abzug in jedem Bild
  function kuehlen(r, t, sek) {
    if (!(r.hitze > 0) || !(r.ueberhitzt || t - r.letzterSchuss > 1000 / r.werte.schussHz)) return;
    r.hitze = Math.max(0, r.hitze - GEFECHT.kuehlungJeS * sek);
    if (r.ueberhitzt && r.hitze <= GEFECHT.wiederFreiBei) r.ueberhitzt = false;
  }
  // Jagen (Schwer, Profi): alle pruefMs; ist der Pilot da, fliegt er selbst schneller als 3 m/s und liegt der Pilot mehr als hinterM hinter ihm (entlang der eigenen
  // Flugrichtung), kehrt er auf der Linie um, frühestens jagenPauseMs der Stufe nach der letzten Umkehr (gezählt ab der Wende selbst)
  function jagen(r, t) {
    const lo = r.lotse;
    if (lo.umkehrungen !== r.umkehrungen) { r.umkehrungen = lo.umkehrungen; r.umkehrZeit = t; }
    if (!r.werte.jagen || t < r.jagdAb) return;
    r.jagdAb = t + BOT_JAGEN.pruefMs;
    const s = r.spieler, d = lo.drohne;
    if (!pilotDa(s, t) || !(d.speed > 3) || t - r.umkehrZeit < r.werte.jagenPauseMs || lo.bremst) return;
    if (weg.subVectors(s.p, d.p).dot(blick.copy(d.v).normalize()) < -BOT_JAGEN.hinterM) lo.umkehren();
  }
  // Ein Tick: geladen melden, ab LOS fliegen, Regeln je Bild, Schüsse, Zustand im Sendetakt
  function ticken() {
    if (!an) return;
    const t = jetzt(), sek = letzterTick === null ? 0 : Math.max(0, Math.min(.25, (t - letzterTick) / 1000)); letzterTick = t;
    const r = runde; if (!r) return;
    if (!r.spiel && !aufbauen(r)) return;
    if (!r.geladen && t >= r.geladenAb) { r.geladen = true; schicke({ t: 'geladen', runde: r.nr }); }
    if (r.los === null) return;
    const ab = Math.min(sek, Math.max(0, (t - r.los) / 1000));        // nur die Zeit nach LOS
    if (r.rennen) { r.rennen.bild(t); if (!r.rennen.haelt(t) && ab > 0) fliegen(r, t, ab); }
    else {
      const d = r.lotse.drohne; r.gefecht.bild(sek, { kameraPos: d.p, gegner: r.spieler });
      let schuss = false;
      if (!r.gefecht.haelt(t) && ab > 0) { fliegen(r, t, ab); schuss = schiessen(r, t); jagen(r, t); } else r.imKegelSeit = null;
      if (!schuss) kuehlen(r, t, sek);
    }
    if (r.spiel.vorbei && r.vorbeiSeit === null) r.vorbeiSeit = t;
    if (r.vorbeiSeit !== null && t - r.vorbeiSeit > NACHLAUF_MS) return;
    if (t + SPIEL < r.faellig) return;
    r.faellig = t - r.faellig > PERIODE ? t + PERIODE : r.faellig + PERIODE;
    const z = zustandsNachricht(r.lotse.drohne, r.spiel.bits(false), t, r.nr); if (z) schicke(z);
  }

  // ---------------------------------------------------------------- Nachrichten der Sitzung
  function empfang(text) {
    let m; try { m = JSON.parse(text); } catch { return; }
    if (!m || typeof m.t !== 'string') return;
    switch (m.t) {
      case 'hallo': if (!hallo) { hallo = true; schicke({ t: 'hallo', v: PROTOKOLL, id: BOT_ID, name, bau: String(m.bau ?? '') }); } return;
      case 'ping': return schicke({ t: 'pong', a: m.a, b: jetzt() });
      // Jede Lobby übernehmen und bereit melden (gleiches n, gleiche Werte); so auch nach jeder Änderung und für die Revanche
      case 'lobby': return schicke({ t: 'lobby', karte: m.karte ?? null, linie: m.linie ?? null, modus: m.modus, drohne: m.drohne ?? null, n: m.n | 0, bereit: true });
      case 'laden': return laden(m);
      case 'los': return los(m);
      case 'abbruch': if (runde && m.runde === runde.nr) runde = null; return;
      case 'pong': case 'geladen': return;
    }
    const r = runde; if (!r?.spiel || (m.r !== undefined && m.r !== r.nr)) return;
    if (m.t === 'z') {
      // Zustand des Piloten: Ziel der Schüsse (Wrack, Pause und Schutz über die Bits)
      if (!Array.isArray(m.p) || m.p.length !== 3 || !Array.isArray(m.q) || m.q.length !== 4) return;
      const s = r.spieler ??= { p: new Vector3(), q: new Quaternion(), f: 0, sichtbar: true, zeit: 0 };
      s.p.fromArray(m.p); s.q.fromArray(m.q); s.f = m.f | 0; s.zeit = jetzt();
      // Verlauf der letzten Sekunde fürs Zielen; Einträge älter als 1 s werden wiederverwendet
      const v = r.verlauf; while (v.length > 1 && v[1].zeit <= s.zeit - 1000) v.shift();
      const e = v.length > 1 && v[0].zeit < s.zeit - 1000 ? v.shift() : { zeit: 0, p: new Vector3() };
      e.zeit = s.zeit; e.p.copy(s.p); v.push(e); return;
    }
    r.spiel.empfangen(m);
  }

  // ---------------------------------------------------------------- Transport (Form wie netz.js)
  return {
    art: 'bot',
    // Ein zweiter start meldet nur den Zustand neu (wie die anderen Transporte)
    start() {
      if (!an) { an = true; leeren(); }
      if (takt && !uhrwerk) uhrwerk = setInterval(ticken, 16);
      melde({ art: 'bereit' }); melde({ art: 'geraete', liste: [{ id: BOT_ID, name, v: PROTOKOLL }] });
      if (verbunden) melde({ art: 'verbunden', id: BOT_ID, name, rolle: 'ruf' });
    },
    // Die Sitzung ruft den Übungsgegner an. Ein anderes Gerät gibt es hier nicht: Wie bei netz.js endet dann eine bestehende Verbindung mit „ersetzt“
    verbinden(id) {
      if (!an) return;
      if (id === BOT_ID) { if (verbunden) return; leeren(); verbunden = true; return melde({ art: 'verbunden', id: BOT_ID, name, rolle: 'ruf' }); }
      if (verbunden) { leeren(); melde({ art: 'getrennt', grund: 'ersetzt' }); }
      melde({ art: 'getrennt', grund: 'nicht gefunden' });
    },
    senden(text) { if (an && verbunden) queueMicrotask(() => { if (an && verbunden) empfang(String(text)); }); },
    trennen() { if (!an || !verbunden) return; leeren(); melde({ art: 'getrennt', grund: 'trennen' }); },
    stop() { if (!an) return; leeren(); an = false; clearInterval(uhrwerk); uhrwerk = null; letzterTick = null; },
    bei(fn) { abos.push(fn); return () => { const i = abos.indexOf(fn); if (i >= 0) abos.splice(i, 1); }; },
    ticken,
    // Blick hinein (Prüfungen, Anzeige): Stärke, Drohne mit Profil und Tempo (botDrohne), Lotse, Regeln, Schusszähler und Hitze der laufenden Runde
    get stand() {
      const r = runde;
      return { verbunden, hallo, runde: r?.nr ?? null, modus: r?.modus ?? null, geladen: !!r?.geladen, los: r?.los ?? null, strecke: r?.strecke ?? null, drohne: r?.lotse?.drohne ?? null,
        profil: r?.profil ?? null, tempo: r?.tempo ?? null, lotse: r?.lotse ?? null, rennen: r?.rennen ?? null, gefecht: r?.gefecht ?? null, schuesse: r?.schuesse ?? 0, treffer: r?.treffer ?? 0,
        stufe: r?.stufe ?? null, hitze: r?.hitze ?? 0, ueberhitzt: !!r?.ueberhitzt };
    }
  };
}
