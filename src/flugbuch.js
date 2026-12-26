// Flugbuch. Jeder Abschnitt vom Losfliegen bis zu Pause, Absturz oder Ziel ist eine Zeile. Zeilen werden nur angehängt, nie geändert.
// Flugzeit, Abstürze und Fortschritt rechnet die Ansicht jedes Mal frisch daraus, gespeichert wird keine Summe.
// iPhone: Dokumente/flugbuch.jsonl (App.swift hängt an und liefert die Datei aus), am Mac der Speicher des Browsers.
import { DROHNEN } from './drohnen.js';
import { lauf as duell } from './duell/zustand.js';

const $ = s => document.querySelector(s), SPEICHER = 'drift-flugbuch', OFFEN = 'drift-flug-offen', BLOCK = 600;
const MESSLAUF = new URLSearchParams(location.search).has('messlauf');            // Selbstmessungen (web/messlauf.js) sind keine Flüge: dann bleibt das Flugbuch unberührt
const app = () => window.driftApp && window.webkit?.messageHandlers?.drift, zeit = (t = Date.now()) => new Date(t).toISOString().slice(0, 19) + 'Z';
const zahl = (x, n = 0) => x.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n });
export const dauer = s => s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')} min` : `${Math.floor(s / 3600)} h ${String(Math.floor(s / 60) % 60).padStart(2, '0')} min`;
// Flugmodus-Familien: alle Drohnen ohne Hilfe (5″ Freestyle, Race, Whoops, 7″) fliegen Acro und zählen zusammen. In der Liste steht dann der Typ dabei
const FAMILIEN = { acro: 'Acro', mini: 'Mini 3', fpv: 'DJI FPV' }, familie = m => m === 'acro' || DROHNEN[m]?.klasse === 'acro' ? 'acro' : /^mini/.test(m) ? 'mini' : /^fpv/.test(m) ? 'fpv' : null;
const typ = m => m !== 'acro' && DROHNEN[m]?.klasse === 'acro' ? ` · ${DROHNEN[m].kurz}` : '';

let zeilen = [], offen = null, flug = null;

const lesen = text => text.split('\n').flatMap(z => { try { const e = JSON.parse(z); return e?.ab && e.sek >= 0 ? [e] : []; } catch { return []; } });
export async function laden() {
  // Die App wurde mitten im Flug beendet? Der Abschnitt liegt alle 10 s als Zwischenstand bereit
  const rest = lesen(localStorage.getItem(OFFEN) ?? '')[0]; localStorage.removeItem(OFFEN);
  if (!app()) zeilen = lesen(localStorage.getItem(SPEICHER) ?? '').concat(zeilen);
  else {
    const hole = async name => { try { const r = await fetch('./' + name, { cache: 'no-store' }); return r.ok ? await r.text() : r.status === 404 ? '' : null; } catch { return null; } };
    const neu = zeilen, text = await hole('flugbuch.jsonl'); zeilen = lesen(text ?? '');
    // Einmalig: die Flüge aus der Zeit vor dem Flugbuch stehen im Messprotokoll. Wie sie endeten, weiß dort niemand. Nur was vor dem ersten eigenen Flug endete, sonst zählte es doppelt.
    // Bei einem Lesefehler (null) nichts übernehmen, der nächste Start versucht es wieder
    if (text !== null && !zeilen.some(z => z.quelle)) {
      const ab = Math.min(...zeilen.concat(neu).filter(z => z.karte !== 'Flugschule').map(z => Date.parse(z.ab)));
      for (const e of ausMessprotokoll(await hole('messung.csv') ?? '')) if (Date.parse(e.ab) + e.sek * 1e3 <= ab) anhaengen(e);
    }
    for (const e of neu) if (!zeilen.some(z => z.ab === e.ab)) zeilen.push(e);
  }
  if (rest && !zeilen.some(z => z.ab === rest.ab)) anhaengen(rest);
  anzeigen();
}
export function anhaengen(e) {
  zeilen.push(e); const text = JSON.stringify(e);
  if (app()) app().postMessage('flug;' + text);
  else try { localStorage.setItem(SPEICHER, (localStorage.getItem(SPEICHER) ?? '') + text + '\n'); } catch { }
}

// Kartenplatz 2 war bis zum 22.12.2026 das Betonwerk, seit dem 23.12.2026 (Berliner Zeit) ist es der Teufelsberg. Alte Flüge behalten ihren Namen
const TEUFELSBERG_AB = Date.parse('2026-12-23T00:00:00+01:00');
// Kartenplatz 0 war bis zum 23.12.2026 Leipzig, ab dem 24.12.2026 sind es die Cinque Torri. Platz 5 (Duisburg-Nord) gibt es seit dem 24.12.2026,
// Platz 6 (Paria Canyon) seit dem 26.12.2026. Vorher gab es keinen Platz 6, ältere Flüge behalten ihre Namen
const CINQUE_AB = Date.parse('2026-12-24T00:00:00+01:00');
export const kartenname = (index, zeitpunkt) => +index === 2 && zeitpunkt < TEUFELSBERG_AB ? 'Betonwerk' : +index === 0 && zeitpunkt < CINQUE_AB ? 'Leipzig'
  : ['Cinque Torri', 'Wald', 'Teufelsberg', 'Berlin', 'Parcours', 'Duisburg-Nord', 'Paria Canyon'][index] ?? 'Berlin';

// Messprotokoll: alle 5 s eine Zeile je Flug. Lücken über 9 s trennen Abschnitte. Messläufe (Zeilen "lauf") und stehende Drohnen zählen nicht.
// Den Flugmodus verraten nur Tempo über 28 m/s oder Neigung über 45 Grad: beides kann hier allein Acro
export function ausMessprotokoll(text) {
  const t = p => Date.parse(p[0]), alle = text.split('\n').map(z => z.split(';')).filter(p => t(p) > 0), lauf = alle.filter(p => p[1] === 'lauf').map(t), aus = []; let a = null;
  const fertig = () => {
    if (!a) return; const { von, bis, p } = a, orte = new Set(p.map(q => q.slice(11, 14).join())), messung = lauf.filter(l => l > von - 15e3 && l < bis + 15e3).length;
    if (messung > 3 || p.length > 3 && orte.size < 3) return; let meter = 0, acro = false, hoch = 0;
    for (let i = 1; i < p.length; i++) { const d = Math.hypot(p[i][11] - p[i - 1][11], p[i][12] - p[i - 1][12], p[i][13] - p[i - 1][13]), v = d / Math.max(1, (t(p[i]) - t(p[i - 1])) / 1e3); if (v < 45) { meter += d; acro ||= v > 28; } hoch = Math.max(hoch, +p[i][12] || 0); acro ||= Math.abs(p[i][16]) > 45 && p[i].length > 20; }
    aus.push({ flug: zeit(von - 5e3), ab: zeit(von - 5e3), karte: kartenname(p[0][1], von), modus: acro ? 'acro' : 'unbekannt', sek: Math.round((bis - von) / 1e3) + 5, meter: Math.round(meter), hoch: Math.round(hoch), ende: 'unbekannt', quelle: 'Messprotokoll' });
  };
  for (const p of alle) { if (!/^\d+$/.test(p[1]) || p.length < 14) continue; if (!a || t(p) - a.bis > 9e3) { fertig(); a = { von: t(p), p: [] }; } a.bis = t(p); a.p.push(p); }
  fertig(); return aus;
}

// Laufender Abschnitt
export function neuerFlug() { if (offen) beenden('Neustart'); flug = null; }
// Duell-Runden (vom Countdown bis zum Ergebnis) sind keine Übungsflüge: keine Zeile, keine Bilanz. Ein noch offener Übungsflug endet beim Countdown
// wie bei jedem neuen Start mit „Neustart“ (zählt in der Auswertung wie eine Pause, nicht als Absturz); bild zählt im Duell nichts
export function beginnen(karte, modus, hilfen, d, lehrer) { if (MESSLAUF) return; if (offen) beenden('Neustart'); if (duell.an) return; offen = { ab: Date.now(), karte, modus, hilfen, sek: 0, meter: 0, v: 0, hoch: 0, weg: d.distance, lehrer, brenzlig: 0, gerettet: 0, gesichert: 0, ruhe: 0 }; flug ??= zeit(offen.ab); }
export function bild(dt, d, hoehe, hebel) {
  const o = offen; if (!o || duell.an) return;
  // Abgestellt ist nicht geflogen: steht die Drohne und bewegt sich kein Hebel, zählt die Zeit nach 10 s nicht weiter
  o.ruhe = d.speed > .3 || hebel.some(x => Math.abs(x) > .05) ? 0 : o.ruhe + dt; if (o.ruhe > 10) return;
  o.sek += dt; const w = d.distance - o.weg; if (w > 0) o.meter += w; o.weg = d.distance;
  if (d.speed > o.v) o.v = d.speed; if (hoehe > o.hoch) o.hoch = hoehe;
  if (o.sek - o.gesichert > 10) { o.gesichert = o.sek; try { localStorage.setItem(OFFEN, JSON.stringify(zeile('unterbrochen'))); } catch { } }
}
export function moment(gerettet) { if (offen) offen[gerettet ? 'gerettet' : 'brenzlig']++; }
// Ideallinie (src/linie.js): { id, zeit, vorgabe, treue, medaille } des laufenden Abschnitts, steht als Feld „linie“ in seiner Zeile.
// Zählt der Lauf nicht (Linie verlassen, 3 s zurück, Flugmodus gewechselt), kommen gueltig: false und grund dazu
export function linie(angaben) { if (offen) offen.linie = angaben; }
export function momentOffen() { if (offen) offen.brenzlig--; }                    // angehalten, bevor es entschieden war: zählt weder als abgefangen noch als Absturz
function zeile(ende, an) {
  const o = offen, e = { flug, ab: zeit(o.ab), karte: o.karte, modus: o.modus, sek: +o.sek.toFixed(1), meter: Math.round(o.meter), kmh: Math.round(o.v * 3.6), hoch: Math.round(o.hoch), ende };
  if (an) e.an = an; if (o.brenzlig) { e.brenzlig = o.brenzlig; e.gerettet = o.gerettet; } if (o.hilfen) e.hilfen = o.hilfen; if (o.linie) e.linie = o.linie;
  const l = o.lehrer; if (l && l.richtig + l.falsch) e.hand = [l.richtig, l.falsch, +l.schreck.toFixed(2)]; return e;                       // erster Hebel: richtig, falsch, Summe der Sekunden bis zum richtigen
}
export function beenden(ende, an) {
  if (!offen) return null; const e = offen.sek < .5 && ende !== 'Absturz' ? null : zeile(ende, an); offen = null; localStorage.removeItem(OFFEN); if (e) { anhaengen(e); anzeigen(); } return e;
}

// Alle Zahlen aus den Zeilen. Abstürze kennt erst das Flugbuch, ältere Abschnitte zählen nur bei Zeit und Strecke
export function auswerten(alle, art = null) {
  const z = alle.filter(e => !art || familie(e.modus) === art).sort((a, b) => a.ab < b.ab ? -1 : 1), a = { sek: 0, meter: 0, kmh: 0, fluege: 0, tage: 0, abstuerze: 0, bekannt: 0, ohne: 0, laengste: 0, seit: 0, schule: 0, brenzlig: 0, gerettet: 0, an: {}, bloecke: [], heute: 0, mit: [0, 0], allein: [0, 0] };
  const fluege = new Set(), tage = new Set(), tag = t => new Date(t).toDateString(), heute = tag(Date.now());
  for (const e of z) {
    a.sek += e.sek; a.meter += e.meter ?? 0; a.kmh = Math.max(a.kmh, e.kmh ?? 0); tage.add(tag(e.ab)); if (tag(e.ab) === heute) a.heute += e.sek;
    if (e.karte === 'Flugschule') { a.schule += e.sek; continue; }
    fluege.add(e.flug); if (e.quelle) continue;
    a.bekannt += e.sek; a.seit += e.sek; a.laengste = Math.max(a.laengste, a.seit); a.brenzlig += e.brenzlig ?? 0; a.gerettet += e.gerettet ?? 0;
    const art = /hebel/.test(e.hilfen) ? a.mit : a.allein; art[0] += e.sek; if (e.ende === 'Absturz') art[1]++;
    if (e.ende === 'Absturz') { a.abstuerze++; a.ohne = a.seit; a.seit = 0; a.an[e.an] = (a.an[e.an] ?? 0) + 1; const b = Math.floor((a.bekannt - .01) / BLOCK); a.bloecke[b] = (a.bloecke[b] ?? 0) + 1; }
  }
  // Reaktion: die letzten rund 20 Male gegen alles davor
  a.hand = [0, 0, 0]; a.handDavor = [0, 0, 0]; for (const e of z.filter(e => e.hand).reverse()) { const h = a.hand[0] + a.hand[1] < 20 ? a.hand : a.handDavor; e.hand.forEach((x, i) => { h[i] += x; }); }
  const voll = Math.floor(a.bekannt / BLOCK); a.voll = voll; a.rest = a.bekannt - voll * BLOCK; a.bloecke = Array.from({ length: voll + 1 }, (_, i) => a.bloecke[i] ?? 0);
  const n = Math.min(3, Math.floor(voll / 2)), mittel = (von, bis) => a.bloecke.slice(von, bis).reduce((s, x) => s + x, 0) / Math.max(1, bis - von);
  if (n) { a.zuletzt = mittel(voll - n, voll); a.davor = mittel(voll - 2 * n, voll - n); a.spanne = n * BLOCK / 60; }
  a.fluege = fluege.size; a.tage = tage.size; return a;
}

// Ein Satz fürs Pausenfenster. Nach einem Absturz zählt nur derselbe Flugmodus: in Mini 3 stürzt man viel seltener ab als in Acro
export function bilanz(absturz) {
  const art = absturz ? familie(zeilen.at(-1)?.modus) : null, a = auswerten(zeilen, art), in_ = art ? ` in ${FAMILIEN[art]}` : ''; if (!a.sek) return '';
  if (!absturz) return `Heute ${dauer(a.heute)} geflogen · insgesamt ${dauer(a.sek)}`;
  if (a.abstuerze < 2) return `Erster gezählter Absturz${in_} · nach ${dauer(a.ohne)}`;
  return `Absturz Nr. ${a.abstuerze}${in_} · ${dauer(a.ohne)} seit dem letzten` + (a.ohne >= a.laengste && a.ohne > 20 ? ' · deine längste Zeit ohne Absturz' : a.laengste > a.ohne ? ` · Bestwert ${dauer(a.laengste)}` : '');
}

// Wird es besser? Abstürze sind selten und streuen stark. Geurteilt wird erst, wenn gleiches Können so einen Unterschied in höchstens 5 von 100 Fällen ergäbe
const glueck = (a, b) => { let p = 0, k = 1; for (let i = 0; i <= Math.min(a, b); i++) { p += k; k *= (a + b - i) / (i + 1); } return p / 2 ** (a + b); };
export function urteil(a, gemischt) {
  if (gemischt) return 'Wähle oben einen Flugmodus, dann siehst du hier, ob du sicherer wirst.';
  if (a.zuletzt === undefined) return `Ab 20 Minuten siehst du hier, ob du sicherer wirst. Noch ${dauer(Math.max(1, 2 * BLOCK - a.bekannt))}.`;
  const { zuletzt: z, davor: d, mit: m, allein: o } = a, n = a.spanne * 60 / BLOCK, klar = glueck(Math.round(z * n), Math.round(d * n)) < .05;
  return `Zuletzt ${zahl(z, 1)} ${z === 1 ? 'Absturz' : 'Abstürze'} je 10 Minuten, davor ${zahl(d, 1)}. ` + (klar ? z < d ? 'Du wirst sicherer.' : 'Das sind mehr als vorher.' : z === d ? 'Das ist gleich.' : 'Der Unterschied kann noch Zufall sein.')
    // Erst mit je 10 Minuten lohnt der Vergleich. Das Fliegen ohne Hebelhilfe zeigt das eigene Können
    + (m[0] >= BLOCK && o[0] >= BLOCK ? ` Mit Hebelhilfe ${zahl(m[1] / m[0] * BLOCK, 1)}, ohne ${zahl(o[1] / o[0] * BLOCK, 1)}.` : '');
}

// ---- Ansicht ----
let wahl;
export const tasten = knopf => knopf.addEventListener('keydown', e => { if (e.code === 'Enter' || e.code === 'Space') e.stopPropagation(); });   // der Knopf löst selbst aus, das Spiel soll die Taste nicht auch noch bekommen
export function einrichten() {
  const d = $('#flugbuch'); if (!d) return;
  // Das Spiel hört alle Tasten am Fenster mit. Solange das Buch offen ist, gehören sie dem Buch, und Enter auf dem Knopf öffnet es, statt loszufliegen
  addEventListener('keydown', e => { if (d.open && e.key !== 'Escape') e.stopImmediatePropagation(); }, true); tasten($('#buch'));
  $('#buch').onclick = () => { wahl = undefined; zeichnen(); d.showModal(); d.scrollTop = 0; }; $('#buchZu').onclick = () => d.close(); if (!MESSLAUF) laden();
}
function anzeigen() { const k = $('#buchZeit'); if (k) { const s = zeilen.reduce((a, e) => a + e.sek, 0); k.textContent = s ? dauer(s) : ''; } if ($('#flugbuch')?.open) zeichnen(); }
const el = (art, text, klasse) => { const e = document.createElement(art); if (text !== undefined) e.textContent = text; if (klasse) e.className = klasse; return e; };
function zeichnen() {
  const arten = Object.keys(FAMILIEN).filter(f => zeilen.some(e => familie(e.modus) === f)); if (wahl === undefined) wahl = arten.length > 1 ? familie(zeilen.at(-1).modus) : null;
  $('#buchArt').replaceChildren(...(arten.length > 1 ? [null, ...arten] : []).map(f => { const b = el('button', f ? FAMILIEN[f] : 'Alle'); b.setAttribute('aria-pressed', String(f === wahl)); b.onclick = () => { wahl = f; zeichnen(); $('#buchArt [aria-pressed=true]').focus(); }; return b; }));
  const a = auswerten(zeilen, wahl), frueher = a.bekannt < a.sek - a.schule - 1, kachel = (wert, name, klein) => { const k = el('div'); k.append(el('strong', wert), el('span', name)); if (klein) k.append(el('small', klein)); return k; };
  $('#buchLeer').hidden = !!a.sek; $('#buchInhalt').hidden = !a.sek; if (!a.sek) return;
  const reaktion = ([r, f, s]) => [r ? zahl(s / r, 2) + ' s' : '–', `${Math.round(r / (r + f) * 100)} % gleich richtig`], [jetzt, richtig] = reaktion(a.hand), davor = a.handDavor[0] + a.handDavor[1] >= 10 ? ` · davor ${reaktion(a.handDavor)[0]}` : '';
  $('#buchKacheln').replaceChildren(
    kachel(dauer(a.sek), 'Flugzeit', `${zahl(a.fluege)} ${a.fluege === 1 ? 'Flug' : 'Flüge'} an ${a.tage} ${a.tage === 1 ? 'Tag' : 'Tagen'} · ${zahl(a.meter / 1000, 1)} km` + (a.schule > 30 ? ` · ${dauer(a.schule)} Flugschule` : '')),
    kachel(a.bekannt ? zahl(a.abstuerze) : '–', a.abstuerze === 1 ? 'Absturz' : 'Abstürze', !a.bekannt ? frueher ? 'wird ab jetzt gezählt' : 'zählt beim freien Fliegen' : frueher ? `in ${dauer(a.bekannt)}, davor nicht gezählt` : a.abstuerze ? `im Schnitt alle ${dauer(a.bekannt / a.abstuerze)}` : ''),
    kachel(a.laengste ? dauer(a.laengste) : '–', 'längste Zeit ohne Absturz', a.seit > 1 ? `gerade ${dauer(a.seit)}` : ''),
    kachel(jetzt, 'bis zum richtigen Hebel', a.hand[0] + a.hand[1] ? richtig + davor : 'misst sich bei Gefahr von selbst'));
  verlauf(a);
  const top = Object.entries(a.an).sort((x, y) => y[1] - x[1]).slice(0, 4), max = top[0]?.[1];
  $('#buchUrsachen').replaceChildren(...(top.length ? top.map(([n, k]) => { const r = el('li'), b = el('i'); b.style.width = `${k / max * 100}%`; r.append(el('span', n), b, el('b', String(k))); return r; }) : [el('li', frueher ? 'Seit dem Flugbuch noch kein Absturz' : 'Noch kein Absturz', 'leer')]));
  $('#buchBrenzlig').textContent = a.brenzlig ? `${a.brenzlig} ${a.brenzlig === 1 ? 'brenzliger Moment' : 'brenzlige Momente'}, ${a.gerettet} davon abgefangen (${Math.round(a.gerettet / a.brenzlig * 100)} %)` : '';
  $('#buchListe').replaceChildren(...zeilen.filter(e => !wahl || familie(e.modus) === wahl).slice(-12).reverse().map(e => {
    const r = el('tr'), w = new Date(e.ab); r.append(el('td', w.toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })), el('td', e.karte + typ(e.modus)), el('td', dauer(e.sek)), el('td', e.ende === 'Absturz' ? `Absturz · ${e.an}` : e.ende === 'unbekannt' ? '' : e.ende)); return r; }));
}
// Säulen: Abstürze in je 10 Minuten Flugzeit. Wird es viel, fasst eine Säule mehrere Blöcke zusammen und zeigt den Schnitt
function verlauf(a) {
  const platz = $('#buchVerlauf'), je = Math.max(1, Math.ceil(a.voll / 24)), werte = []; for (let i = 0; i < a.voll; i += je) { const t = a.bloecke.slice(i, Math.min(a.voll, i + je)); werte.push(t.reduce((s, x) => s + x, 0) / t.length); }
  const offenerRest = a.rest > 30 ? a.bloecke[a.voll] : null, n = werte.length + (offenerRest === null ? 0 : 1), B = 340, H = 118, UNTEN = 18, LINKS = 22, oben = Math.max(2, ...werte, offenerRest ?? 0), stufe = oben <= 4 ? 1 : oben <= 10 ? 2 : oben <= 25 ? 5 : 10, max = Math.ceil(oben / stufe) * stufe;
  const x = i => LINKS + 4 + (B - LINKS - 8) / Math.max(n, 8) * i, breit = Math.min(22, (B - LINKS - 8) / Math.max(n, 8) - 2), y = w => 8 + (H - UNTEN - 8) * (1 - w / max), teile = [];
  for (let w = 0; w <= max; w += Math.max(stufe, max / 4 > stufe ? stufe * 2 : stufe)) teile.push(`<line x1="${LINKS}" x2="${B}" y1="${y(w)}" y2="${y(w)}" class="${w ? 'gitter' : 'null'}"/><text x="${LINKS - 6}" y="${y(w) + 3.5}" text-anchor="end">${w}</text>`);
  const saeule = (i, w, offen) => { const h = y(0) - y(w), r = Math.min(4, h), p = x(i), von = i * je * BLOCK / 60, text = `${zahl(w, je > 1 ? 1 : 0)} ${w === 1 ? 'Absturz' : 'Abstürze'} ${offen ? `in den letzten ${dauer(a.rest)} (läuft noch)` : `${je > 1 ? 'je 10 Minuten ' : ''}von Minute ${von} bis ${von + je * 10}`}`;
    teile.push(`<g><title>${text}</title><rect x="${p - 1}" y="8" width="${breit + 2}" height="${y(0) - 8}" fill="transparent"/>${h > 0 ? `<path class="${offen ? 'offen' : 'saeule'}" d="M${p} ${y(0)}V${y(w) + r}q0 ${-r} ${r} ${-r}H${p + breit - r}q${r} 0 ${r} ${r}V${y(0)}Z"/>` : `<circle class="${offen ? 'offen' : 'saeule'}" cx="${p + breit / 2}" cy="${y(0) - 3}" r="2"/>`}</g>`); };
  werte.forEach((w, i) => saeule(i, w)); if (offenerRest !== null) saeule(werte.length, offenerRest, true);
  if (werte.length) teile.push(`<text x="${x(0)}" y="${H - 4}">Anfang</text>`); if (n > 4) teile.push(`<text x="${x(n - 1) + breit}" y="${H - 4}" text-anchor="end">jetzt</text>`);
  platz.innerHTML = `<svg viewBox="0 0 ${B} ${H}" role="img" aria-label="Abstürze je 10 Minuten Flugzeit">${teile.join('')}</svg>`;
  for (const g of platz.querySelectorAll('g')) g.onclick = () => { $('#buchTrend').textContent = g.querySelector('title').textContent; };
  $('#buchTrend').textContent = urteil(a, !wahl && new Set(zeilen.map(e => familie(e.modus)).filter(Boolean)).size > 1);
}
