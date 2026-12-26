# Quellen und Einbau: Bäume, Himmel, Straßenobjekte

| Teil | Quelle | Lizenz |
|---|---|---|
| Baumstandorte, Höhen, Kronen | Geoportal Berlin, WFS `baumbestand` (strassenbaeume, anlagenbaeume), abgerufen 19.12.2026 | dl-de/zero-2.0 |
| Bäume ohne Katastereintrag (Höfe, privat) | aus TrueDOP Sommer 2025 geschätzt (tools/baeume/luftbild_baeume.py) | dl-de/zero-2.0 |
| Himmel | Poly Haven `kloofendal_48d_partly_cloudy_puresky` (Greg Zaal, Jarod Guest), 4k HDR, Farbe und Horizont bearbeitet | CC0 |
| Rinden | Poly Haven `bark_willow_02`, `bark_platanus`, `bark_brown_02`, 1k | CC0 |
| Laub, Baum- und Objektmodelle | selbst erzeugt (tools/baeume/*.py) | eigen |

## Einbau
- Lage: umgerechnet mit `spiel(E,N)` aus daten/umrechnung.py (korrigierte Formel). `instanzen[0..kataster-1]` stammen aus dem Kataster, der Rest ist aus dem Luftbild geschätzt (Art und Höhe dort nicht amtlich).
- Arten: alle Gattungen sind auf drei Modelle verteilt, auch die wenigen Nadelbäume.
- `test/baeume/baeume.js` (nur noch für die Vorschau der Modelle, das Spiel nutzt `Baeume` in src/berlin.js): `ladeBaeume({basis, loader})` liefert `{gruppe, aktualisiere(camera, zeit)}`. Höchstens 7 Draw Calls je Durchlauf. Ohne diese Material-Anpassung werden Blattrückseiten dunkel, weil Three.js Normalen dort umdreht.
- Instanzen: Höhe = `hoehe`, Breite = `kronendurchmesser / modell[art].krone`.
- Fernbild-Index: `art*16 + elevation*4 + azimut`, 8 Spalten x 6 Zeilen, Zeile 0 oben, Textur mit `flipY=false`. Die Kachel zeigt `rahmen_m` Meter um `mitte_y` eines 1 m hohen Baums. `impostor_normal.webp`: Normalen im Raum der Karte (rechts, oben, zum Betrachter), linear.
- Himmel drehen: `phi0=(sonne.u-0.5)*2*PI; phi=atan2(-cos(azimut), sin(azimut)); scene.backgroundRotation.y = scene.environmentRotation.y = phi0-phi`. Geprüft mit test/baeume.
- `umgebung.hdr` enthält die Sonne nur geklemmt, das direkte Licht kommt vom DirectionalLight (Vorschau: 3,4 bei Belichtung 1,25, AgX).
- `objekte.glb`: `auto_kompakt`, `auto_kombi`, `laterne`, `bank`; ein Material, vorn = +z, Fuß y=0. Lack ist weiß, über `instanceColor` tönen (tönt das ganze Auto leicht mit).
- Die Schatten der Bäume stehen schon im Luftbild; Baumschatten auf dem Boden daher nur nah oder gar nicht werfen.

## Neu bauen (Mac mini, Rohdaten nicht im Repo)
`wfs.py`, `blatt.py` (Blender), `baum.py`, `impostor.py` und `imp_atlas.py` (Blender), `daten.py`, `luftbild_baeume.py`, `objekte.py`, zuletzt `klein.py` (PNG verlustfrei in WebP, spart 5,4 MB); Himmel: `himmel.py`. Vorschau: `test/baeume/schuss.cjs`.
