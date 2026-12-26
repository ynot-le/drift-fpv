// Stand vor der Stick-Belegung (src/worte.js bis 24.12.2026, a069c46). Nur für test/belegung.cjs: Mode 2 muss Wort für Wort so bleiben
// Die Hebelhilfe in Worten. Ohne Anzeige, damit test/training.cjs einen Menschen fliegen lassen kann, der nur den Satz liest und ihn wörtlich nimmt.
// rat kommt von Lehrer.raten(): rechts { x, y, kraft } mit kraft 0 = loslassen, links = Stellung des linken Hebels oder null. h = wie die Hebel gerade stehen
const RICHTUNG = ['nach vorn', 'nach vorn und rechts', 'nach rechts', 'zurück und rechts', 'zurück', 'zurück und links', 'nach links', 'nach vorn und links'];
const richtung = ({ x, y, kraft }) => kraft ? (Math.round(Math.atan2(x, y) / (Math.PI / 4)) + 8) % 8 : -1, und = (...w) => w.filter(Boolean).join(', ');
export const draussen = (x, y) => Math.max(Math.abs(x), Math.abs(y)) > .15;
const gas = (soll, ist) => soll > ist + .15 ? 'mehr Gas' : soll < ist - .15 ? 'weniger Gas' : 'Gas halten';

export function worte({ rechts, links }, acro, h) {
  const r = richtung(rechts), nach = r < 0 ? '' : `rechter Hebel ${acro && rechts.kraft < .75 ? 'kurz ' : ''}${RICHTUNG[r]}`, l = draussen(h[0], h[1]), noch = draussen(h[2], h[3]);
  // Acro: Was noch ausgelenkt ist und losgelassen gehört, muss dastehen, sonst liest man nur "mehr Gas" und zieht weiter
  if (acro) return und(nach || (noch || links === null) && 'rechten Hebel loslassen', links !== null && gas(links, h[1]));
  if (links > 0) return und(nach || noch && 'rechten Hebel loslassen', h[1] > .8 ? 'linken Hebel oben halten' : 'linker Hebel hoch');
  return nach ? und(l && 'linken Hebel loslassen', nach) : l && !noch ? 'linken Hebel loslassen' : noch && !l ? 'rechten Hebel loslassen' : 'beide Hebel loslassen';
}

// Der Satz im Flug. Er bleibt mindestens 0,15 s stehen, sonst liest ihn niemand, bei Nachbarrichtungen und beim Gas 0,3 s. Loslassen und Richtungswechsel dürfen nicht länger warten: 0,3 s zu lang gedrückt sind schnell 50 Grad zu viel
export class Satz {
  constructor() { this.neu(); }
  neu() { this.text = ''; this.richtung = -1; this.bis = 0; }
  sagen(rat, acro, h, jetzt) {
    const text = worte(rat, acro, h), r = richtung(rat.rechts), weit = Math.abs(r - this.richtung), nah = !weit || r >= 0 && this.richtung >= 0 && Math.min(weit, 8 - weit) === 1;
    if (text !== this.text && (!this.text || jetzt > this.bis - (nah ? 0 : .15))) { this.text = text; this.richtung = r; this.bis = jetzt + .3; } return this.text;
  }
}

// Nach dem Absturz: der ganze Ausweg in einem Satz. In Acro gehört das Gas dazu, kippen allein bremst kaum. r kommt von nachbesprechung()
export function lehre(r, acro) {
  if (!acro) return worte(r, false, r.hebel); const n = richtung(r.rechts), g = gas(r.gas, r.hebel[1]);
  return n < 0 ? und(draussen(r.hebel[2], r.hebel[3]) && 'rechten Hebel loslassen', g) : `rechter Hebel kurz ${RICHTUNG[n]}, dann ${g}`;
}
