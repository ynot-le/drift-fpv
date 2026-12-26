// Ideallinie am Teufelsberg (Karte 2). Koordinaten wie docs/VERTRAG-teufelsberg.md (y = NHN − 30,6). Radome aus assets/teufelsberg/station/kugeln.json:
// Turm (−38,7 | 133,4 | −135,5, r 8,6, Spitze 142), West (−49,8 | 107,2 | −118,9), Ost (−19,2 | 107,1 | −138,9), Britisch (−99,5 | 101,4 | −45,6). Hauptdach 101,2.
// Geprüft mit tools/linie_pruefen.cjs (überall ≥ 3 m frei, im Turm ≥ 1,5 m). Turm: Kern 6,4 m im Quadrat um die Achse, Dachebene 101,16–106,07 rundum offen (station.json)
export default [
  {
    id: 'radomrunde', name: 'Radom-Runde', beschreibung: 'Vom Plateau hinauf und um die Turmkuppel, über das britische Radom hinweg und über die Dächer der Station zurück.',
    radius: 4, start: { kurs: 111 },
    punkte: [[-40, 89, -176], [-24, 102, -170], [-14, 116, -156], [-12, 126, -136], [-20, 131, -117], [-38, 133, -110], [-56, 130, -112], [-70, 122, -92], [-86, 116, -66],
      [-99.5, 117, -46], [-108, 114, -26], [-92, 113, -8], [-70, 113, -16], [-50, 114, -42], [-30, 114, -68], [-12, 113, -92]]
  },
  {
    id: 'turmdurchflug', name: 'Turm-Durchflug', beschreibung: 'Vom Plateau aufs Hauptdach und durch die offene Dachebene unter dem Turm, dann über die Station hinaus zum britischen Radom.',
    radius: 3, start: { kurs: 186 }, engBei: [[-32.46, 103.3, -139.39, 22]],
    // Durchgang: unter den Querträgern (Unterkante 105,2) bleibt die Linie auf 103,3, über den Brüstungen des Hauptdachs (Oberkante 102,3) auf 104
    punkte: [[-44, 89, -178], [-45, 101, -168], [-44.12, 110.5, -158.05], [-40.41, 108.0, -152.11],
      [-38.29, 106.1, -148.72], [-36.7, 104.8, -146.18], [-35.64, 104.1, -144.48], [-34.85, 104.0, -143.21], [-33.79, 103.3, -141.51], [-32.46, 103.3, -139.39],
      [-31.14, 103.3, -137.27], [-30.08, 103.6, -135.58], [-29.28, 104, -134.3], [-27.96, 104.8, -132.18], [-24.52, 108.0, -126.67], [-20.28, 111.5, -119.89],
      [-14, 112, -104], [-24, 111, -84], [-50, 111, -64], [-78, 113, -54], [-99.5, 116.5, -46], [-116, 113, -38]]
  }
];
