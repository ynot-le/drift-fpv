// Töne im Duell (docs/2026-12-24-duell-design.md, Baustein B2): nur WebAudio-Synthese aus Rauschen und Oszillatoren, keine Tondateien.
// anbinden(ctx, ziel, lautstaerke): ctx = AudioContext des Spiels (be.ctx) oder eine Funktion, die ihn liefert (er entsteht erst beim ersten Flug);
// ziel = Knoten für alles (Vorgabe ctx.destination); lautstaerke 0 … 1 wie E1.volume / 100. Ohne ctx bleibt alles still, kein Aufruf wirft:
// Ton ist Beiwerk und darf den Flug nie stören. Pegel maßvoll: das MG kurz und trocken, die Explosion tief, der Treffer hell; alles klingt in höchstens 1,4 s aus.

let quelle = null, zielQuelle = null, pegel = .22, ctx = null, haupt = null, rauschen = null;

function bereit() {
  try {
    const c = typeof quelle === 'function' ? quelle() : quelle;
    if (!c || c.state === 'closed' || typeof c.createGain !== 'function') return null;
    if (c !== ctx || !haupt) {
      const z = (typeof zielQuelle === 'function' ? zielQuelle() : zielQuelle) ?? c.destination, h = c.createGain();
      h.gain.value = pegel; h.connect(z);
      // 1 s weißes Rauschen, in Schleife gespielt: ein Puffer für alle Knalle
      const n = Math.max(1, Math.round(c.sampleRate || 44100)), b = c.createBuffer(1, n, c.sampleRate || 44100), d = b.getChannelData(0);
      for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
      ctx = c; haupt = h; rauschen = b;
    }
    return ctx;
  } catch { return null; }
}
// Hüllkurve: in a s auf spitze, dann exponentiell bis t + dauer auf fast null (exponentialRamp verträgt keine 0)
function huelle(c, t, a, spitze, dauer) {
  const g = c.createGain(), p = g.gain; p.setValueAtTime(.0001, t); p.linearRampToValueAtTime(spitze, t + a); p.exponentialRampToValueAtTime(.0001, t + dauer);
  g.connect(haupt); return g;
}
function welle(c, t, art, f0, f1, a, spitze, dauer) {
  const o = c.createOscillator(); o.type = art; o.frequency.setValueAtTime(f0, t); if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(f1, t + dauer);
  o.connect(huelle(c, t, a, spitze, dauer)); o.start(t); o.stop(t + dauer + .02);
}
function stoss(c, t, filter, f0, f1, q, a, spitze, dauer) {
  const s = c.createBufferSource(), f = c.createBiquadFilter(); s.buffer = rauschen; s.loop = true;
  f.type = filter; f.Q.value = q; f.frequency.setValueAtTime(f0, t); if (f1 !== f0) f.frequency.exponentialRampToValueAtTime(f1, t + dauer);
  s.connect(f); f.connect(huelle(c, t, a, spitze, dauer)); s.start(t, Math.random() * .9); s.stop(t + dauer + .02);
}
const spiele = fn => { const c = bereit(); if (!c) return; try { fn(c, c.currentTime + .005); } catch { /* still bleiben */ } };

export const Ton = {
  anbinden(c, ziel, lautstaerke) {
    try { haupt?.disconnect(); } catch { /* alter Kontext schon zu */ }
    quelle = c ?? null; zielQuelle = ziel ?? null; ctx = haupt = rauschen = null;
    if (Number.isFinite(lautstaerke)) pegel = Math.min(1, Math.max(0, lautstaerke));
  },
  // Lautstärke 0 … 1 (wie E1.volume / 100), auch im Lauf
  lautstaerke(x) { if (!Number.isFinite(x)) return; pegel = Math.min(1, Math.max(0, x)); try { if (haupt) haupt.gain.value = pegel; } catch { /* egal */ } },
  // MG: kurzer, trockener Knall, jedes Mal etwas anders, damit Dauerfeuer nicht wie eine Säge klingt. staerke < 1 für fremde Schüsse aus der Ferne
  schuss(staerke = 1) {
    const k = Math.min(1, Math.max(0, +staerke || 0)); if (!k) return;
    spiele((c, t) => { const v = .94 + Math.random() * .12; stoss(c, t, 'bandpass', 2100 * v, 900 * v, .9, .001, .42 * k, .055); welle(c, t, 'triangle', 150 * v, 55, .001, .3 * k, .06); });
  },
  // Treffer am Gegner: hell und kurz, zwei Glöckchen und ein Klick
  treffer() { spiele((c, t) => { welle(c, t, 'sine', 2400, 2300, .002, .2, .08); welle(c, t + .012, 'sine', 3600, 3500, .002, .1, .06); stoss(c, t, 'highpass', 5000, 5000, .7, .001, .08, .02); }); },
  // selbst getroffen: dumpfer Schlag
  getroffen() { spiele((c, t) => { stoss(c, t, 'lowpass', 1100, 260, .8, .002, .45, .18); welle(c, t, 'sine', 120, 55, .003, .32, .16); }); },
  // Explosion: tiefes Grollen, Rauschen fällt von 1,4 kHz auf 120 Hz, darunter ein Sinus von 62 auf 28 Hz, vorn ein kurzer Krach
  explosion() { spiele((c, t) => { stoss(c, t, 'lowpass', 1400, 120, .7, .004, .8, 1.3); welle(c, t, 'sine', 62, 28, .006, .65, .8); stoss(c, t, 'bandpass', 2600, 1200, 1.2, .001, .25, .07); }); },
  // Countdown: 3, 2, 1 kurzer Piep, 0 = los
  zaehlen(n) { if (!(n > 0)) { Ton.los(); return; } spiele((c, t) => welle(c, t, 'sine', 660, 660, .004, .28, .14)); },
  los() { spiele((c, t) => { welle(c, t, 'sine', 1320, 1320, .004, .3, .45); welle(c, t, 'triangle', 660, 660, .004, .1, .45); }); },
  // aufsteigender Dur-Dreiklang bzw. fallende Terzen
  sieg() { spiele((c, t) => { const f = [523.25, 659.25, 783.99, 1046.5]; for (let i = 0; i < 4; i++) welle(c, t + i * .11, 'triangle', f[i], f[i], .006, .22, i === 3 ? .55 : .16); }); },
  niederlage() { spiele((c, t) => { const f = [392, 311.13, 261.63]; for (let i = 0; i < 3; i++) welle(c, t + i * .2, 'triangle', f[i], i === 2 ? f[i] * .94 : f[i], .01, .2, i === 2 ? .6 : .24); }); }
};
