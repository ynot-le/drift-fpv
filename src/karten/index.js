// Verzeichnis der echten Karten (neuer Grafikweg). Index wie im Spiel: 0 Cinque Torri (bis 23.12.2026 Leipzig), 1 Wald, 2 Teufelsberg, 3 Berlin, 4 Parcours, 5 Duisburg-Nord, 6 Paria Canyon.
// Karten ohne Eintrag zeichnet weiter der alte Spielcode. Eine Beschreibung, die noch null ist (Karte im Bau), zählt nicht.
import berlin from './berlin.js';
import teufelsberg from './teufelsberg.js';
import cinque from './cinque.js';
import duisburg from './duisburg.js';
import paria from './paria.js';

export const KARTEN = Object.fromEntries(Object.entries({ 0: cinque, 2: teufelsberg, 3: berlin, 5: duisburg, 6: paria }).filter(([, b]) => b));
export const beschreibung = i => KARTEN[i] ?? null;
