// Flughilfen und Flugbuch. Drei Hilfen, jede einzeln abschaltbar (Pause und Setup):
// horizont = künstlicher Horizont, flugbahn = Punkte voraus und Marke am Aufprallort, hebel = welcher Hebel wohin, wenn es eng wird.
// Gezeichnet wird mit verschobenen Seitenelementen statt in WebGL: gestochen scharf, auch wenn das Spiel die Schärfe senkt.
import { Vector3 } from 'three';
import { Lehrer, Vorschau, nachbesprechung } from './vorschau.js';
import * as Buch from './flugbuch.js';
import { Satz, draussen, lehre, worte } from './worte.js';
import { imBild } from './ansicht.js';
import { aus as belegungAus, flugseite, STANDARD } from './belegung.js';

export const vorgaben = { horizont: true, flugbahn: true, hebel: true };
const $ = s => document.querySelector(s), GRAD = Math.PI / 180, HILFEN = Object.keys(vorgaben), PUNKTE = 6, komma = x => x.toFixed(1).replace('.', ',');   // toLocaleString lädt beim ersten Mal die Sprachdaten: 15 ms Hänger genau beim ersten Aufprallhinweis
const lehrer = new Lehrer(), lot = new Vorschau(), satz = new Satz(), ort = new Vector3(), auge = new Vector3(), fleck = {};
let spiel = null, teile = null, brenzlig = false;
// Nur echte Änderungen gehen ans Seitenbild, sonst rechnet der Browser jedes Mal neu
const gezeigt = new Map(), stand = e => gezeigt.get(e) ?? gezeigt.set(e, {}).get(e);
const setze = (e, was, wert) => { const m = stand(e); if (m[was] === wert) return; m[was] = wert; if (was === 'text') e.textContent = wert; else if (was === 'klasse') e.className = wert; else if (was === 'weg') e.hidden = wert; else e.style[was] = wert; };

// Einmal beim Start des Spiels. s = { drohne, einstellungen, modi, achsen, kamera, verlauf, karte(), ort(), speichern() }
export function anbinden(s) {
  spiel = s; const h = $('#hilfen'); if (!h) return; const hebel = e => ({ alles: e, pfeil: e.querySelector('.pfeil'), ring: e.querySelector('.ring'), ich: e.querySelector('.ich') });
  teile = { alles: h, lage: $('#lage'), himmel: $('#lage .himmel'), zeiger: $('#lage .zeiger'), ziel: $('#lage .ziel'), bahn: $('#bahn'), punkte: [...document.querySelectorAll('#bahn i')], marke: $('#marke'), markeText: $('#marke b'), leit: $('#marke .leit'), rand: $('#rand'), links: hebel($('#hebelLinks')), rechts: hebel($('#hebelRechts')), satz: $('#hebelSatz') };
  for (const k of document.querySelectorAll('[data-hilfe]')) { k.addEventListener(k.matches('input') ? 'change' : 'click', () => schalten(k.dataset.hilfe, !s.einstellungen[k.dataset.hilfe])); k.addEventListener('click', e => e.detail && k.blur()); Buch.tasten(k); }   // nach einem Mausklick gehören Enter und Leertaste wieder dem Spiel
  $('#reset')?.addEventListener('click', () => { Object.assign(s.einstellungen, vorgaben); schalterZeigen(); });                // Standardwerte, gespeichert wird beim Schließen
  schalterZeigen(); Buch.einrichten();
}
export function schalten(name, an) { if (!HILFEN.includes(name)) return; spiel.einstellungen[name] = an; spiel.speichern(); schalterZeigen(); }
function schalterZeigen() { for (const k of document.querySelectorAll('[data-hilfe]')) { const an = !!spiel.einstellungen[k.dataset.hilfe]; if (k.matches('input')) k.checked = an; else k.setAttribute('aria-pressed', String(an)); } }

const offenLassen = () => { if (brenzlig) Buch.momentOffen(); brenzlig = false; };
export const neuerFlug = () => { offenLassen(); Buch.neuerFlug(); };
// Das Spiel wechselt den Zustand: 'fly' beginnt einen Abschnitt im Flugbuch, alles andere blendet die Hilfen aus.
// Ins Flugbuch kommen nur Hilfen, die wirken: In Mode 1 und 4 gibt es keine Hebelhilfe, der Flug zählt dort als „ohne“
export function zustand(z) {
  if (!spiel || !teile) return; const e = spiel.einstellungen, an = HILFEN.filter(n => e[n] && (n !== 'hebel' || flugseite(belegungAus(e))));
  if (z === 'fly') { Buch.beginnen(spiel.ort(), e.profile, an.join(' '), spiel.drohne, lehrer); lehrer.neu(); satz.neu(); brenzlig = false; }
  if (z === 'fly' || z === 'menu') $('#bilanz').hidden = $('#lehre').hidden = true;
  gezeigt.clear(); teile.alles.hidden = z !== 'fly' || !an.length; for (const t of [teile.lage, teile.bahn, teile.marke, teile.rand, teile.links.alles, teile.rechts.alles, teile.satz]) t.hidden = true;
}
// Das Spiel hält an: Pause, Absturz oder Ziel. Zeile ins Flugbuch, Bilanz und Lehre ins Pausenfenster
export function halt(grund, absturz, ziel) {
  if (!spiel || !teile) return; const rand = grund === 'Kartenrand', echt = absturz && !rand; if (!echt) offenLassen(); brenzlig = false;
  const zeile = Buch.beenden(echt ? 'Absturz' : ziel ? 'Ziel' : rand ? 'Kartenrand' : 'Pause', echt ? grund : undefined), b = $('#bilanz'), l = $('#lehre');
  b.textContent = zeile ? Buch.bilanz(echt) : ''; b.hidden = !b.textContent; l.hidden = true; if (!echt) return;
  const { verlauf, einstellungen: e, modi } = spiel, modus = modi[e.profile], r = nachbesprechung(verlauf, spiel.karte().terrain, e, modus), bel = belegungAus(e);
  // Mode 1 und 4 verteilen Nicken und Rollen auf zwei Sticks; dafür gibt es keinen Satz
  l.textContent = !flugseite(bel) ? '' : r ? `Das hätte gereicht: ${lehre(r, !modus.speed, bel)}, spätestens ${komma(r.vorher)} s vorher.` : verlauf.length > 80 ? 'Hier half kein Hebel mehr. Früher Tempo herausnehmen.' : ''; l.hidden = !l.textContent;
}

// Jedes Bild im Flug, bevor gezeichnet wird
export function bild(dt) {
  const karte = spiel?.karte(); if (!karte || !teile) return; const { drohne: d, einstellungen: e, modi, achsen, kamera } = spiel, welt = karte.terrain, modus = modi[e.profile], acro = !modus.speed;
  Buch.bild(dt, d, d.p.y - welt.height(d.p.x, d.p.z, d.p.y), achsen);
  // Der Lehrer rechnet immer mit, auch wenn alle Hilfen aus sind: daraus kennt das Flugbuch brenzlige Momente und deine Reaktion
  const treffer = lehrer.sehen(dt, d, e, modus, welt, achsen), rat = lehrer.raten(dt, d, e, modus, welt, achsen); lehrer.handMessen(dt, rat, achsen);
  if (!brenzlig && lehrer.knapp > .06) { brenzlig = true; Buch.moment(false); } else if (brenzlig && lehrer.ruhig > 1) { brenzlig = false; Buch.moment(true); }
  if (teile.alles.hidden) return;
  const b = belegungAus(e), hilft = e.hebel && flugseite(b);
  setze(teile.lage, 'weg', !e.horizont); if (e.horizont) horizont(d, acro && hilft && !rat ? amHebel(lot.beginnen(d, e, modus).abweichung([0, 1, 0]), b) : null);
  flugbahn(e.flugbahn, kamera, treffer, d.speed, e.ansicht && e.ansicht !== 'fpv' ? d : null); hebelhilfe(hilft ? rat : null, achsen, acro, b);
}
// Richtung der Achsen → Richtung der Hand: Bei Umkehr Rollen oder Nicken liegt die Achse andersherum am Stick, wie beim Pfeil der Hebelhilfe
const amHebel = (s, b) => b.umkehr[2] || b.umkehr[3] ? { ...s, x: b.umkehr[2] ? -s.x : s.x, y: b.umkehr[3] ? -s.y : s.y } : s;

// Lage der Drohne selbst, nicht der Kamera. (tx, ty, tz) = wo "oben" liegt, aus Sicht der Drohne. soll = dorthin den Flughebel (Mode 2 rechts, Mode 3 links), um waagerecht zu werden;
// in Mode 1 und 4 gibt es den Punkt nicht. Solange der Pfeil etwas sagt, schweigt dieser Punkt
function horizont(d, soll) {
  const t = teile, { x, y, z, w } = d.q, tx = 2 * (x * y + w * z), ty = 1 - 2 * (x * x + z * z), tz = 2 * (y * z - w * x), rollen = Math.atan2(-tx, ty) / GRAD, neigung = Math.acos(Math.max(-1, Math.min(1, ty))) / GRAD, dreh = `rotate(${(-rollen).toFixed(1)}deg)`;
  setze(t.himmel, 'transform', `${dreh} translateY(${(-44 * tz).toFixed(1)}px)`); setze(t.zeiger, 'transform', dreh);
  setze(t.lage, 'klasse', neigung < (stand(t.lage).klasse === 'eben' ? 8 : 6) ? 'eben' : '');                              // etwas Spielraum, sonst flackert es am Grenzwert
  const k = soll && neigung > 8 ? 10 + 22 * Math.min(1, neigung / 70) : 0; setze(t.ziel, 'weg', !k); if (k) setze(t.ziel, 'transform', `translate(${(soll.x * k).toFixed(1)}px,${(-soll.y * k).toFixed(1)}px)`);
}
// aussen = Drohne, wenn die Kamera außen steht (Verfolger, Sichtflug). Dann beginnt die Bahn an der Drohne und die Kamera schaut auf sie: Punkte und Marke
// halten Abstand zu dem Fleck, den die Drohne im Bild einnimmt (anderthalb halbe Spannweiten und 12 px), sonst verdecken sie gerade die kleine Drohne im Sichtflug
function flugbahn(an, kamera, treffer, tempo, aussen) {
  const t = teile, b = lehrer.voraus, eng = treffer && (treffer.zeit < 2 || lehrer.knapp > 0), zeigen = an && (eng || tempo > (stand(t.bahn).weg === false ? 2 : 3)); setze(t.bahn, 'weg', !zeigen); if (!zeigen) return;
  kamera.updateMatrixWorld(); const B = innerWidth / 2, H = innerHeight / 2, f = aussen && imBild(kamera, aussen, fleck), frei = f ? 1.5 * f.r + 12 : 0;
  // Ort im Bild (ort.x, ort.y in Seitenpixeln danach), null hinter der Kamera oder außerhalb
  const schirm = (x, y, z) => { auge.set(x, y, z).applyMatrix4(kamera.matrixWorldInverse); ort.set(x, y, z).project(kamera); if (auge.z > -.6 || Math.abs(ort.x) > 1.05 || Math.abs(ort.y) > 1.05) return false; ort.x = B + ort.x * B; ort.y = H - ort.y * H; return true; };
  const stelle = (e, x, y, s) => setze(e, 'transform', `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) scale(${s.toFixed(2)})`);
  for (let i = 0; i < PUNKTE; i++) {
    const k = 3 * (i + 1) - 1, e = t.punkte[i];
    if (k >= b.zahl || !schirm(b.punkte[3 * k], b.punkte[3 * k + 1], b.punkte[3 * k + 2])) { setze(e, 'weg', true); continue; }
    const s = Math.max(.45, Math.min(1.6, 9 / -auge.z)), drauf = !!f && Math.hypot(ort.x - f.x, ort.y - f.y) < frei + 6 * s; setze(e, 'weg', drauf); if (!drauf) stelle(e, ort.x, ort.y, s);
  }
  setze(t.bahn, 'klasse', eng ? lehrer.knapp > 0 ? 'rot' : 'eng' : ''); if (!eng) { setze(t.marke, 'weg', true); setze(t.rand, 'weg', true); return; }
  const imBildMarke = schirm(treffer.x, treffer.y, treffer.z), text = `${treffer.was} ${komma(treffer.zeit)} s`; setze(t.marke, 'weg', !imBildMarke); setze(t.rand, 'weg', imBildMarke);
  if (imBildMarke) {
    // Liegt die Marke auf der Drohne, rückt sie gerade so weit nach außen, dass ihr Kreis die Drohne (und den Ring um die kleine Drohne, 15 px) mit 8 px
    // Luft freilässt: von der Drohne weg, sonst nach oben. Ein Strich zeigt zum Aufprallort, höchstens bis an die Drohne; die Schrift steht auf der Seite weg von ihr
    let x = ort.x, y = ort.y, leit = 0, winkel = 0, seite = x > B * 1.55;
    if (f) { const dx = x - f.x, dy = y - f.y, l = Math.hypot(dx, dy), rand = Math.max(f.r, 15), soll = rand + 26; if (l < soll) { const ux = l > 3 ? dx / l : 0, uy = l > 3 ? dy / l : -1; x = f.x + ux * soll; y = f.y + uy * soll; leit = Math.max(4, soll - 18 - Math.max(l, rand + 2)); winkel = Math.atan2(-uy, -ux) / GRAD; seite = ux < -.3 || (ux <= .3 && x > B * 1.55); } }
    stelle(t.marke, x, y, 1); setze(t.leit, 'weg', !leit); if (leit) setze(t.leit, 'transform', `rotate(${winkel.toFixed(0)}deg) translateX(18px) scaleX(${leit.toFixed(0)})`);
    setze(t.marke, 'klasse', seite ? 'links' : ''); setze(t.markeText, 'text', text); return;
  }
  // Der Aufprallort ist nicht im Bild, etwa beim Sinken, seitwärts oder rückwärts: Dann steht die Warnung am Bildrand, auf der Seite, wo es knallt
  const { x, y, z } = auge, hinten = z > Math.hypot(x, y), quer = Math.abs(x) * H > Math.abs(y) * B;
  setze(t.rand, 'klasse', hinten || !quer && y < 0 ? 'unten' : !quer ? 'oben' : x < 0 ? 'links' : 'rechts'); setze(t.rand, 'text', hinten ? 'Hinter dir: ' + text : text);
}
function hebelhilfe(rat, h, acro, b = STANDARD) {
  // Die selbst aufrichtenden Modi rechnen damit, dass der linke Hebel losgelassen ist (links = 0). Steht er noch draußen, muss er mit ins Bild
  const t = teile, rechts = rat && !rat.geschafft, los = !acro && rat?.links === 0, links = rechts && rat.links !== null && (!los || draussen(h[0], h[1]));
  // rechts/links meinen die Achsen (Rollen und Nicken / Schub). Gezeigt wird am Hebel, der sie trägt: Mode 3 tauscht die Seiten, eine Umkehr dreht die Richtung
  const tausch = flugseite(b) === 'links', flug = tausch ? t.links : t.rechts, gashebel = tausch ? t.rechts : t.links, [sg, ss, sr, sn] = b.umkehr.map(u => u ? -1 : 1);
  setze(t.satz, 'weg', !rat); setze(flug.alles, 'weg', !rechts); setze(gashebel.alles, 'weg', !links); if (!rat) { satz.neu(); return; }
  if (rat.geschafft) { setze(t.satz, 'klasse', 'gut'); setze(t.satz, 'text', 'Waagerecht'); return; }
  // Pfeil = dorthin drücken, Ring = hier halten oder loslassen, grüner Punkt = so steht der Hebel jetzt
  const zeig = (e, x, y, kraft, ringY, eigenX, eigenY) => { setze(e.alles, 'klasse', kraft ? 'hebel' : 'hebel halten'); if (kraft) setze(e.pfeil, 'transform', `rotate(${Math.round(Math.atan2(x, y) / GRAD)}deg) scaleY(${(.6 + .4 * kraft).toFixed(2)})`); else setze(e.ring, 'transform', `translateY(${(-ringY * 34).toFixed(0)}px)`); setze(e.ich, 'transform', `translate(${(eigenX * 34).toFixed(0)}px,${(-eigenY * 34).toFixed(0)}px)`); };
  zeig(flug, sr * rat.rechts.x, sn * rat.rechts.y, rat.rechts.kraft, 0, sr * h[2], sn * h[3]); if (links) { const weg = rat.links - h[1]; zeig(gashebel, 0, ss * Math.sign(weg), los || Math.abs(weg) < .15 ? 0 : Math.min(1, Math.abs(weg)), ss * rat.links, sg * h[0], ss * h[1]); }
  setze(t.satz, 'klasse', rat.gefahr ? 'gefahr' : ''); setze(t.satz, 'text', satz.sagen(rat, acro, h, performance.now() / 1e3, b));
}

// Für test/training.cjs und test/flugbuch.cjs
export const pruefzugang = { Lehrer, Vorschau, Satz, nachbesprechung, worte, lehre, Buch, lehrer, hebel: () => spiel.achsen };
