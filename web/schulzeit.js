// Zählt in der Flugschule die Zeit, in der du selbst fliegst, fürs Flugbuch (src/flugbuch.js). Vorfliegen und Countdown zählen nicht
(() => {
  const cockpit = document.querySelector('#cockpit'), phase = document.querySelector('#phase'), count = document.querySelector('#count'), app = window.driftApp && window.webkit?.messageHandlers?.drift, tag = t => new Date(t).toISOString().slice(0, 19) + 'Z'; let ab = 0;
  const pruefen = (ende = false) => {
    const fliegt = !ende && !cockpit.hidden && !phase.classList.contains('demo') && !count.textContent, jetzt = Date.now(); if (fliegt === !!ab) return; if (fliegt) { ab = jetzt; return; }
    const sek = (jetzt - ab) / 1000, e = { flug: tag(ab), ab: tag(ab), karte: 'Flugschule', modus: 'acro', sek: +sek.toFixed(1), ende: 'Übung' }; ab = 0; if (sek < 1) return;
    const text = JSON.stringify(e); if (app) app.postMessage('flug;' + text); else try { localStorage.setItem('drift-flugbuch', (localStorage.getItem('drift-flugbuch') ?? '') + text + '\n'); } catch { }
  };
  for (const e of [cockpit, phase, count]) new MutationObserver(() => pruefen()).observe(e, { attributes: true, childList: true });
  addEventListener('pagehide', () => pruefen(true));
})();
