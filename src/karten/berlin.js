// Beschreibung der Berlin-Karte (Alexanderplatz bis Museumsinsel). Werte exakt wie vor dem Umbau, siehe docs/VERTRAG.md.
// Das Berlin-Eigene (Fernsehturm, Weltzeituhr, Kuppeln, Wahrzeichen, Kulisse, Fernhäuser, Bahn, Spree, alte OSM-Daten) baut
// stadtBauen() in src/berlin.js; es läuft nur für diese Beschreibung (id 'berlin').
export default {
  id: 'berlin', index: 3, name: 'Berlin', ordner: '',
  rechteck: { x0: -1640, x1: 1640, z0: -760, z1: 1240 },          // Luftbild, Maske und gespiegelte Kulisse
  bezugNhn: null, bounds: [1440, 910], center: [0, 278], ceiling: 475,
  near: .2, far: 4600, ladetext: 'BERLIN WIRD GELADEN …',
  stile: ['altbau', 'platte', 'glas', 'stein', 'band', 'klassik', 'raster', 'rathaus', 'kirche', 'bogen', 'dom', 'parkinn', 'behrens', 'kaufhaus', 'rohbau'],
  umgebungBoden: [.36, .35, .325], baumsatz: 'baeume', alteFassung: true,
  quellen: '© OpenStreetMap contributors · ODbL'
};
