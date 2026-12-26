// PS5-Controller (DualSense), PS4-, Xbox- und andere Gamepads am Mac über die Gamepad-API des Browsers (Wunsch vom 26.12.: wer keine RC-N1 hat,
// fliegt am Mac mit dem Gamepad). Nur außerhalb der iPhone-App: Dort liefert ios/GamepadLink.swift dieselben Werte über window.driftSignal (src/game.js, Ne).
// Werte Zahl für Zahl wie ios/GamepadWerte.swift: [links ←→, links ↑↓, rechts ←→, rechts ↑↓, Kamerarad, Tasten], Mitte 1024, Vollausschlag ±660
// (364 … 1684), y oben = +1, 60-mal je Sekunde. Kamerarad = R2 − L2 + Steuerkreuz hoch − Steuerkreuz runter, auf ±1 begrenzt. Tasten als Bits: R1 = 1
// (Abzug im Duell), L1 = 2, Kreuz = 4, Kreis = 8, Viereck = 16, Dreieck = 32. Bit 64 ist die Kennung der RC-N1 und kommt hier nie vor.
// Chrome (ab 159 für PS- und Xbox-Controller) und Safari lesen am Mac über GameController wie die App, die Werte sind dort schon „deadzoned and
// saturated“ und gehen unverändert durch. Roh kommen sie nur über HID (siehe roh): Dann hat jeder Stick eine runde Totzone mit Umskalierung und
// Sättigung, ein ruhender Stick liefert genau 1024. Prüfung ohne Browser: test/gamepad_web.cjs, im Browser: test/gamepad_mac.cjs
export const MITTE = 1024, HUB = 660, RATE = 60;
// Totzone je Stick als Anteil des Vollausschlags. Ein ruhender Stick meldet roh selten genau 0 (die Mitte 128 von 0 … 255 ist schon 0,004,
// dazu kommen Spiel und Abnutzung). Innerhalb von 0,1 gilt der Stick als in Ruhe, danach steigt der Wert von 0 bis zum Vollausschlag am Rand
export const TOTZONE = 0.1;
// Rohe Quelle (HID): Chrome nennt dann Vendor und Product („… (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)“), Firefox beginnt mit „54c-ce6-“,
// unter Windows XInput. Über GameController fehlt die Kennung: Chrome „DualSense Wireless Controller (STANDARD GAMEPAD)“, Safari „… Extended Gamepad“
export const roh = id => /Vendor:\s*[0-9a-f]|XInput/i.test(String(id ?? '')) || /^[0-9a-f]{1,4}-[0-9a-f]{1,4}-/i.test(String(id ?? ''));

// Wie GamepadWerte.wert: −1 … 1 → 364 … 1684, kaputte Werte → Mitte. Gerechnet mit 32 Bit wie Float in Swift und von der Null weg gerundet wie .rounded()
export function wert(v) {
  if (typeof v !== 'number' || !Number.isFinite(v)) return MITTE;
  const x = Math.fround(Math.max(-1, Math.min(1, Math.fround(v))) * HUB);
  return MITTE + Math.sign(x) * Math.round(Math.abs(x));
}
// Wie GamepadWerte.probe: je Stick erst x (←→), dann y (↑↓, oben = +1), dann Kamerarad und als 6. Wert die Tasten
export const probe = (lx, ly, rx, ry, blick, tasten) => [wert(lx), wert(ly), wert(rx), wert(ry), wert(blick), tasten];
// Wie GamepadWerte.tasten: R1 = 1, L1 = 2, Kreuz = 4, Kreis = 8, Viereck = 16, Dreieck = 32
export const tasten = (r1, l1, kreuz, kreis, viereck, dreieck) => [r1, l1, kreuz, kreis, viereck, dreieck].reduce((s, an, i) => s | (an ? 1 << i : 0), 0);

// Runde Totzone eines Sticks: bis tz genau 0, danach umskaliert auf 0 … 1 in derselben Richtung, über 1 (Ecken mancher Sticks) gekappt.
// Rund statt je Achse: Ein kleiner Seitenausschlag bei vollem Gas bleibt erhalten, und die Richtung des Sticks ändert sich nicht
export function totzone(x, y, tz = TOTZONE) {
  x = Number.isFinite(x) ? x : 0; y = Number.isFinite(y) ? y : 0;
  const m = Math.hypot(x, y);
  if (m <= tz) return [0, 0];
  const f = Math.min(1, (m - tz) / (1 - tz)) / m;
  return [x * f, y * f];
}

// Anzeigename aus gamepad.id (Formen siehe roh). Mit Kennung zählen Vendor und Product, ohne Kennung (GameController) der Name: DualSense, DualShock, Xbox
export function name(id) {
  const s = String(id ?? ''), k = s.match(/Vendor:\s*([0-9a-f]{1,4})\s+Product:\s*([0-9a-f]{1,4})/i) ?? s.match(/^([0-9a-f]{1,4})-([0-9a-f]{1,4})-/i);
  const v = k ? parseInt(k[1], 16) : -1, p = k ? parseInt(k[2], 16) : -1;
  if ((v === 0x054c && (p === 0x0ce6 || p === 0x0df2)) || (!k && /dualsense/i.test(s))) return 'PS5-Controller';
  if ((v === 0x054c && (p === 0x05c4 || p === 0x09cc)) || (!k && /dualshock/i.test(s))) return 'PS4-Controller';
  if (v === 0x045e || /xbox/i.test(s)) return 'Xbox-Controller';
  return 'Gamepad';
}

// Welches Gamepad: nur eins mit Standardbelegung, das Gegenstück zu extendedGamepad in GamepadLink.swift. FPV-Sender im Joystick-Modus, eine SpaceMouse
// oder Pads ohne Standardbelegung würden falsch gelesen und sperrten die RC-N1, sie zählen nicht. Darunter das bisherige, solange es da ist, sonst das erste.
// Chrome liefert bei jeder Abfrage neue Objekte, darum zählen Platz (index) und Kennung (id)
export const gleich = (a, b) => a === b || (!!a && !!b && a.index === b.index && a.id === b.id);
export function waehlen(pads, bisher = null) {
  const da = Array.from(pads ?? []).filter(p => p && p.connected !== false && p.mapping === 'standard');
  return da.find(p => gleich(p, bisher)) ?? da[0] ?? null;
}

// Werte eines Gamepads mit Standardbelegung: Achsen 0/1 links, 2/3 rechts (unten = +1), Tasten 0 Kreuz, 1 Kreis, 2 Viereck, 3 Dreieck, 4 L1, 5 R1,
// 6/7 L2/R2 (analog), 12/13 Steuerkreuz hoch/runter. Fehlt eine Achse oder Taste, gilt sie als in Ruhe
export function werte(pad) {
  const achse = i => Number(pad.axes?.[i] ?? 0), taste = i => pad.buttons?.[i], an = i => !!taste(i)?.pressed;
  const zug = i => { const v = Number(taste(i)?.value); return Number.isFinite(v) ? v : an(i) ? 1 : 0; };
  const r = roh(pad.id), stick = (i, j) => (r ? totzone(achse(i), achse(j)) : [achse(i), achse(j)]);
  const [lx, ly] = stick(0, 1), [rx, ry] = stick(2, 3);
  return probe(lx, -ly, rx, -ry, zug(7) - zug(6) + (an(12) ? 1 : 0) - (an(13) ? 1 : 0), tasten(an(5), an(4), an(0), an(1), an(2), an(3)));
}

// Fragt die Gamepads 60-mal je Sekunde ab, solange die Seite sichtbar ist. Verdeckt (document.hidden) gehen keine Werte, dann gilt im Spiel nach 300 ms
// das Signal als verloren (wie willResign in GamepadLink.swift). signal(werte, hz) wie window.driftSignal, status(text) wie window.driftStatus:
// „<Name> · verbunden“, beim Trennen leer. Trennen oder Wechsel auf ein anderes Gamepad meldet einmal signal(null, 0), der Flug pausiert.
// verbunden() sagt, ob gerade ein Gamepad da ist: Solange hat es Vorrang vor der RC-N1 (src/game.js, Ne)
export function starten({ signal, status = () => {}, umgebung = globalThis } = {}) {
  const nav = umgebung.navigator, doc = umgebung.document;
  if (typeof nav?.getGamepads !== 'function') return { verbunden: () => false, stop() {} };
  let pad = null, uhr = 0;
  const holen = () => { try { return nav.getGamepads() ?? []; } catch { return []; } };
  // weg: Platz eines eben getrennten Gamepads. Beim Ereignis steht es womöglich noch in der Liste
  const pruefen = weg => {
    const neu = waehlen(Array.from(holen()).filter(p => p && p.index !== weg), pad), vorher = pad;
    pad = neu;
    if (!gleich(neu, vorher)) { status(neu ? name(neu.id) + ' · verbunden' : ''); if (vorher) signal(null, 0); }
    return neu;
  };
  const takt = () => { if (doc?.hidden) return; const p = pruefen(); if (p) signal(werte(p), RATE); };
  const sichtbar = () => {
    if (doc?.hidden) { if (uhr) umgebung.clearInterval(uhr); uhr = 0; }
    else if (!uhr) { uhr = umgebung.setInterval(takt, 1000 / RATE); takt(); }
  };
  const neu = () => takt(), weg = e => pruefen(e?.gamepad?.index);
  umgebung.addEventListener?.('gamepadconnected', neu); umgebung.addEventListener?.('gamepaddisconnected', weg);
  doc?.addEventListener?.('visibilitychange', sichtbar);
  sichtbar();
  return {
    verbunden: () => pad !== null,
    stop() {
      if (uhr) umgebung.clearInterval(uhr); uhr = 0;
      umgebung.removeEventListener?.('gamepadconnected', neu); umgebung.removeEventListener?.('gamepaddisconnected', weg);
      doc?.removeEventListener?.('visibilitychange', sichtbar);
    },
  };
}
