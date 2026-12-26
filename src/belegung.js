// Stick-Belegung aus dem Setup: „Stick-Belegung“ (Mode 1 bis 4) und „Umkehren“ je Achse. Gilt für jede Eingabe (RC-N1, PS5-Controller, Mac).
// Die Eingabe liefert immer die vier physischen Kanäle [links ←→, links ↑↓, rechts ←→, rechts ↑↓], das Spiel rechnet mit den Achsen
// [Gieren, Schub, Rollen, Nicken]. QUELLE[mode][achse] = Kanal, aus dem die Achse kommt.
// Mode 2 ohne Umkehr ist die DJI-Voreinstellung: Kanal = Achse, Wert für Wert und Wort für Wort wie vor dem 24.12.2026. Prüfung: test/belegung.cjs
export const QUELLE = { 1: [0, 3, 2, 1], 2: [0, 1, 2, 3], 3: [2, 3, 0, 1], 4: [2, 1, 0, 3] };
export const SCHLUESSEL = ['umkehrGieren', 'umkehrSchub', 'umkehrRollen', 'umkehrNicken'];
export const STANDARD = { mode: 2, umkehr: [false, false, false, false] };
export const gueltig = m => (QUELLE[Number(m)] ? Number(m) : 2);
export const standard = b => b.mode === 2 && !b.umkehr.some(Boolean);

// Aus den Einstellungen (E1 in src/game.js). Dasselbe Objekt, solange sich nichts ändert: Die Eingabe fragt bei jeder Probe
let merk = -1, zuletzt = STANDARD;
export function aus(e) {
  const mode = gueltig(e?.belegung); let k = mode << 4;
  for (let i = 0; i < 4; i++) if (e?.[SCHLUESSEL[i]] === true) k |= 1 << i;
  if (k !== merk) { merk = k; zuletzt = { mode, umkehr: SCHLUESSEL.map((_, i) => !!(k & 1 << i)) }; }
  return zuletzt;
}

// phys: Kanäle −1 … 1 → ziel: Achsen. Mode 2 ohne Umkehr kopiert nur (auch −0 bleibt −0)
export function zuordnen(phys, b, ziel) {
  const q = QUELLE[b.mode];
  for (let a = 0; a < 4; a++) { const v = phys[q[a]]; ziel[a] = b.umkehr[a] ? -v : v; }
  return ziel;
}

// Liegen Nicken und Rollen auf einem Stick? Mode 2 rechts, Mode 3 links. Mode 1 und 4 teilen sie auf zwei Sticks: dann keine Hebelhilfe
export const flugseite = b => (b.mode === 2 ? 'rechts' : b.mode === 3 ? 'links' : null);

// Texte. hilfe = Flugmodus mit Flughilfe (selbst aufrichtend), sonst Acro
const LANG = { acro: ['Gieren', 'Schub', 'Rollen', 'Nicken'], hilfe: ['Gieren', 'Steigen / Sinken', 'Seitwärts', 'Vorwärts / rückwärts'] };
const KURZ = { acro: ['Gieren', 'Gas', 'Roll', 'Nick'], hilfe: ['Drehen', 'Höhe', 'Seitwärts', 'Vorwärts'] };
const achseAus = (b, kanal) => QUELLE[b.mode].indexOf(kanal);

// Die Zeilen der Tabelle im Fenster „Steuerung“, in ihrer festen Reihenfolge: links ↑↓, links ←→, rechts ↑↓, rechts ←→
export function tabelle(b, hilfe) {
  return [1, 0, 3, 2].map(k => { const a = achseAus(b, k); return LANG[hilfe ? 'hilfe' : 'acro'][a] + (b.umkehr[a] ? ' · umgekehrt' : ''); });
}
// Beschriftung unter einem Stick im Menü: senkrecht · waagerecht, mit Flughilfe heißt der Stick mit Nicken und Rollen „Flugrichtung“
export function stick(b, links, hilfe) {
  if (hilfe && flugseite(b) === (links ? 'links' : 'rechts')) return 'Flugrichtung';
  const w = KURZ[hilfe ? 'hilfe' : 'acro'], k = links ? 0 : 2;
  return w[achseAus(b, k + 1)] + ' · ' + w[achseAus(b, k)];
}
// Der Satz zur Belegung im Flugmodus mit Flughilfe
export const hilfeSatz = b => ({
  1: 'Links vorwärts und drehen, rechts Höhe und seitwärts.',
  2: 'Rechts fliegen, links Höhe und Drehung.',
  3: 'Links fliegen, rechts Höhe und Drehung.',
  4: 'Links Höhe und seitwärts, rechts vorwärts und drehen.',
})[b.mode];
// Hinweis im Setup, nur wenn nicht Mode 2 ohne Umkehr. Die Flugschule (web/school.js) kennt weder Mode noch Umkehr
export function hinweis(b) {
  if (standard(b)) return '';
  return (flugseite(b) ? '' : 'Hebelhilfe und Tipps nach dem Absturz gibt es nur in Mode 2 und 3. ') + 'Die Flugschule bleibt bei Mode 2' + (b.umkehr.some(Boolean) ? ' ohne Umkehr.' : '.');
}
