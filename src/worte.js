// Die Hebelhilfe in Worten. Ohne Anzeige, damit test/training.cjs einen Menschen fliegen lassen kann, der nur den Satz liest und ihn wörtlich nimmt.
// rat kommt von Lehrer.raten(): rechts { x, y, kraft } mit kraft 0 = loslassen, links = Stellung des linken Hebels oder null. h = wie die Hebel gerade stehen
// b = Stick-Belegung (src/belegung.js): rat und h meinen immer die Achsen (rechts = Rollen/Nicken, links = Schub). Gesagt wird, welcher Hebel wohin muss:
// in Mode 3 liegen Rollen und Nicken links, eine Umkehr dreht die Richtung. Ohne b gilt Mode 2, Wort für Wort wie bisher. Mode 1 und 4 bekommen keine Hebelhilfe
import { STANDARD, flugseite } from './belegung.js';
const RICHTUNG = ['nach vorn', 'nach vorn und rechts', 'nach rechts', 'zurück und rechts', 'zurück', 'zurück und links', 'nach links', 'nach vorn und links'];
const richtung = ({ x, y, kraft }) => kraft ? (Math.round(Math.atan2(x, y) / (Math.PI / 4)) + 8) % 8 : -1, und = (...w) => w.filter(Boolean).join(', ');
export const draussen = (x, y) => Math.max(Math.abs(x), Math.abs(y)) > .15;
const gas = (soll, ist) => soll > ist + .15 ? 'mehr Gas' : soll < ist - .15 ? 'weniger Gas' : 'Gas halten';
const SEITE = { rechts: ['rechter Hebel', 'rechten Hebel'], links: ['linker Hebel', 'linken Hebel'] };
// Welche Hand: flug = Hebel mit Rollen und Nicken, gas = Hebel mit Schub (Nominativ, Akkusativ); dazu die Richtung des Flughebels nach der Umkehr
function hand(b) {
  const f = flugseite(b) ?? 'rechts', [, schub, rollen, nicken] = b.umkehr;
  return { flug: SEITE[f], gas: SEITE[f === 'rechts' ? 'links' : 'rechts'], hoch: schub ? 'runter' : 'hoch', oben: schub ? 'unten' : 'oben',
    wohin: ({ x, y, kraft }) => richtung({ x: rollen ? -x : x, y: nicken ? -y : y, kraft }) };
}

export function worte({ rechts, links }, acro, h, b = STANDARD) {
  const w = hand(b), r = w.wohin(rechts), nach = r < 0 ? '' : `${w.flug[0]} ${acro && rechts.kraft < .75 ? 'kurz ' : ''}${RICHTUNG[r]}`, l = draussen(h[0], h[1]), noch = draussen(h[2], h[3]);
  // Acro: Was noch ausgelenkt ist und losgelassen gehört, muss dastehen, sonst liest man nur "mehr Gas" und zieht weiter
  if (acro) return und(nach || (noch || links === null) && `${w.flug[1]} loslassen`, links !== null && gas(links, h[1]));
  if (links > 0) return und(nach || noch && `${w.flug[1]} loslassen`, h[1] > .8 ? `${w.gas[1]} ${w.oben} halten` : `${w.gas[0]} ${w.hoch}`);
  return nach ? und(l && `${w.gas[1]} loslassen`, nach) : l && !noch ? `${w.gas[1]} loslassen` : noch && !l ? `${w.flug[1]} loslassen` : 'beide Hebel loslassen';
}

// Der Satz im Flug. Er bleibt mindestens 0,15 s stehen, sonst liest ihn niemand, bei Nachbarrichtungen und beim Gas 0,3 s. Loslassen und Richtungswechsel dürfen nicht länger warten: 0,3 s zu lang gedrückt sind schnell 50 Grad zu viel
export class Satz {
  constructor() { this.neu(); }
  neu() { this.text = ''; this.richtung = -1; this.bis = 0; }
  sagen(rat, acro, h, jetzt, b = STANDARD) {
    const text = worte(rat, acro, h, b), r = richtung(rat.rechts), weit = Math.abs(r - this.richtung), nah = !weit || r >= 0 && this.richtung >= 0 && Math.min(weit, 8 - weit) === 1;
    if (text !== this.text && (!this.text || jetzt > this.bis - (nah ? 0 : .15))) { this.text = text; this.richtung = r; this.bis = jetzt + .3; } return this.text;
  }
}

// Nach dem Absturz: der ganze Ausweg in einem Satz. In Acro gehört das Gas dazu, kippen allein bremst kaum. r kommt von nachbesprechung()
export function lehre(r, acro, b = STANDARD) {
  if (!acro) return worte(r, false, r.hebel, b); const w = hand(b), n = w.wohin(r.rechts), g = gas(r.gas, r.hebel[1]);
  return n < 0 ? und(draussen(r.hebel[2], r.hebel[3]) && `${w.flug[1]} loslassen`, g) : `${w.flug[0]} kurz ${RICHTUNG[n]}, dann ${g}`;
}
