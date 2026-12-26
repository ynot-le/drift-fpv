// Eigenes der Karte „duisburg“ für gelaendeKarteBauenTeile (src/berlin.js, EIGENES_BAUEN): das Hüttenwerk Meiderich aus assets/duisburg/anlagen/
// (Hochöfen, Winderhitzer, Gichtgasleitungen und Rohrbrücken, Kamine, Gasometer, Möllerbunker). Formate: docs/VERTRAG-duisburg.md (Abschnitt anlagen/).
//   anlagen.glb     Netze <anlage>_<nah|mittel|fern> in Spielkoordinaten; Netze ohne Stufe sind immer sichtbar. Material = Name der Bilder anlagen/<material>_farbe/_normal/_orm
//                   (ORM: R Verdeckung, G Rauheit, B Metall, ASTC nach F4), sonst die eingebetteten Bilder. Materialname auf _gitter: Roste und Geländer mit Alphatest
//   anlagen.json    {gruppen:[{name, mitte, stufen:[[bis_m, stufe], …]}], startpunkte:[{label, x, y, z, kurs, detail}], …}; Stufen sonst nah bis 150 m, mittel bis 700 m.
//                   Dazu frei: durchfluege:[{name, von, bis}] (Strecken, die frei sein müssen, test/duisburg.cjs), materialien:{name:{farbe, normal, orm, gitter}}
//   kollision.json  Prismen [[ [[x,z],…], yUnten, yOben, name?, landbar? ], …] wie Berlin; Rundes als Vieleck
//   flaechen.json   landbare Flächen [[ [[x,z],…], oberkante_y, name ], …] (Gichtbühne, Bühnen, Bunkerdecken, Dach des Gasometers), ebenso landbar.json [{name, umriss, y}]
//                   (Lieferung 24.12.). Dazu Prismen mit landbar = true. Fehlen beide Dateien, sind auch dünne Platten (≤ 0,35 m, ≥ 2 m²) landbar wie die Turmdecken am Teufelsberg
//   anlagen.json    dazu landeplaetze:[{name, x, z, y}]: Startpunkte mit platz = name stehen dort, wenn die Stelle frei ist (sonst bleiben sie am Boden)
//   rohre.json      (frei) Kapseln [{name, a:[x,y,z], b:[x,y,z], r}] für schräge Rohre; eigenes 12-m-Raster, welt.hit erweitert wie kugelTreffer
//   anlagen.json    dazu park:{glb, kollision, landbar, frei}: Park ohne Fotonetz (Nachbesserung 24.12.). Dann statt anlagen.glb/kollision.json/flaechen.json
//                   park.glb (LoD2-Hallen außerhalb des Kerns und Laserblöcke, gebaut wie die Gebäude), park_kollision.json, park_landbar.json; ?anlagen=foto: Fotonetz
// Fehlt eine Datei, steht die Karte trotzdem (Gelände, Boden, Gebäude, Wald) und die Datei steht unter den Platzhaltern.
import { Box3, DoubleSide, Vector3 } from 'three';
import { heldenBauen, fotonetzSchneiden } from './duisburg_helden.js';

const STUFEN = { nah: 150, mittel: 700 };           // Abstand zur Hülle des Teils (m), bis zu dem die Stufe gezeichnet wird; dahinter fern (wie die Radome am Teufelsberg)
const FELD = 12;                                    // Raster der Rohre wie das der Prismen (w8.add)
const R_DROHNE = .155;
// Farbe des Fotonetzes: Wände und Untersichten stammen im Luftbild meist aus dem Schatten unter blauem Himmel (Blaustich, dunkel, matschig).
// Blaustich zu warmem Grau (Beton, Rost und Ziegel im Schatten), steile Flächen etwas entsättigt und heller, weil das Spiel sie ein zweites Mal schattiert.
// Stärken als gemeinsame Uniforms (karte.eigenes.wurzel.userData.farbe, zum Vergleichen im laufenden Spiel einstellbar); 0 = Bild wie geliefert
const FARBE = { uFnBlau: { value: .9 }, uFnWand: { value: .45 }, uFnHell: { value: .3 } };
const FOTONETZ_FARBE = `
{ vec3 c_=diffuseColor.rgb, n_=normalize(cross(dFdx(vWelt),dFdy(vWelt)));
  float l_=dot(c_,vec3(.2126,.7152,.0722)), wand_=1.-smoothstep(.45,.8,abs(n_.y)), blau_=smoothstep(-.005,.04,c_.b-max(c_.r,c_.g));
  c_=mix(c_,l_*vec3(1.1,1.,.86),clamp(blau_*uFnBlau+wand_*uFnWand,0.,1.));
  diffuseColor.rgb=c_*(1.+wand_*uFnHell); }`;

// Teil und Stufe aus dem Namen: hochofen5_nah, kamin_a_mittel_1, winderhitzer5_fern.001 → [teil, stufe]
const stufeVon = n => { const t = /^(.*?)_(nah|mittel|fern)(?:[_.].*)?$/.exec(n ?? ''); return t ? [t[1], t[2]] : null; };

// Abstand eines Punkts zur Strecke a–b (Kapsel)
function streckenAbstand(x, y, z, a, b) {
  const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], l = ux * ux + uy * uy + uz * uz;
  const t = l > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (y - a[1]) * uy + (z - a[2]) * uz) / l)) : 0;
  return Math.hypot(x - a[0] - ux * t, y - a[1] - uy * t, z - a[2] - uz * t);
}

export const bauen = async ctx => {
  const { w4, O, b, welt, welt3d, stufen, stile, detail, dachCache, flaecheNeu, stufig, fehlt, versuch, pflicht, atmen } = ctx;
  const { glbLaden, json, bildTextur, gebaeudeAnziehen, kasten, imUmriss, flaecheVon, veredeln, da = () => false } = ctx.hilfen;
  const A = O + 'anlagen/';
  const plan = await versuch(A + 'anlagen.json', () => json(A + 'anlagen.json')) ?? {};
  const grenzen = { ...STUFEN, ...plan.stufen };
  // Park ohne Fotonetz (Nachbesserung 24.12.): anlagen.json „park“ {glb, kollision, landbar}. Hallen aus LoD2 und Bauwerke aus den Laserpunkten als saubere Blöcke
  // (daten/duisburg/anlagen/park_bloecke.py, park_bauen.py) statt des Fotonetzes mit seinen Vorhängen und Splittern. ?anlagen=foto zeigt das Fotonetz wie vorher
  const ap = ctx.param?.get?.('anlagen'), park = plan.park?.glb && plan.park.frei !== false && ap !== 'foto' ? plan.park : null;
  // Im Park gelten dessen Landeplätze (gleicher Name ersetzt den des Fotonetzes) und Durchflüge (unter den Brücken aus den Laserpunkten, park_durchfluege.py)
  if (park && Array.isArray(park.landeplaetze)) plan.landeplaetze = [...(plan.landeplaetze ?? []).filter(l => !park.landeplaetze.some(p => p?.name === l?.name)), ...park.landeplaetze];
  if (park && Array.isArray(park.durchfluege)) plan.durchfluege = park.durchfluege;

  // ---------------------------------------------------------------- Bild: Modelle, Materialien, Stufen
  const wurzel = park ? await pflicht(A + park.glb, () => glbLaden(A + park.glb)) : await pflicht(A + 'anlagen.glb', () => glbLaden(A + 'anlagen.glb'));
  const teile = {};                                 // teil → { nah: [], mittel: [], fern: [], box }
  if (wurzel && park) {
    // Wie die LoD2-Gebäude gekleidet (Stil band ohne Fenster, Dächer aus dem Luftbild). Je 150-m-Kachel ein Teil (für Prüfungen), immer gezeichnet wie die Gebäude
    gebaeudeAnziehen(wurzel, stufen, stile, detail, dachCache);
    welt3d.add(wurzel);
    wurzel.traverse(m => {
      if (!m.isMesh) return;
      const k = /__(-?\d+_-?\d+)/.exec(m.name + ' ' + (m.parent?.name ?? ''))?.[1] ?? 'park';
      (teile['park_' + k] ??= { nah: [], mittel: [], fern: [], box: new Box3() }).nah.push(m); teile['park_' + k].box.expandByObject(m);
    });
  } else if (wurzel) {
    // Bilder je Material: anlagen.json „materialien“ {name: {farbe, normal, orm}} oder nach dem Materialnamen, falls die Dateien da sind.
    // bildTextur dreht die Bilder (v = 0 unten), die Modelle haben glTF-UV (v = 0 oben): v einmal je Geometrie spiegeln, wie die Stationsbilder am Teufelsberg
    const je = new Map(), gespiegelt = new Set();
    wurzel.traverse(m => { if (m.isMesh) for (const st of [].concat(m.material)) { if (!je.has(st)) je.set(st, []); je.get(st).push(m); } });
    const bilder = {};
    for (const [st, netze] of je) {
      const name = (st.name ?? '').toLowerCase(), eintrag = plan.materialien?.[name] ?? {}, gitter = /_gitter$/.test(name) || eintrag.gitter;
      const datei = (art, sonst) => eintrag[art] ? A + eintrag[art] : sonst && da(A + name + '_' + art + '.jpg') ? A + name + '_' + art + '.jpg' : null;
      const farbe = datei('farbe', !st.map), normal = datei('normal', !st.normalMap), orm = datei('orm', !st.roughnessMap);
      const [f, n, o] = await Promise.all([[farbe, true], [normal, false], [orm, false]].map(([d, istFarbe]) => !d ? null : bilder[d] ??= bildTextur(w4, d, { farbe: istFarbe, aniso: istFarbe ? 8 : 4, halb: !istFarbe }).then(t => t ?? (fehlt.push(d), null))));
      if (f || n || o) {
        for (const m of netze) { const uv = m.geometry.attributes.uv; if (uv && !gespiegelt.has(m.geometry)) { gespiegelt.add(m.geometry); for (let i = 0; i < uv.count; i++) uv.setY(i, 1 - uv.getY(i)); uv.needsUpdate = true; } }
        if (f) { st.map = f; st.color.set(0xffffff); }
        if (n) st.normalMap = n;
        if (o) { st.roughnessMap = st.metalnessMap = st.aoMap = o; st.roughness = st.metalness = 1; }
      }
      // Roste, Geländer, Leitern: Alphatest mit Kantenglättung, von beiden Seiten
      if (gitter) Object.assign(st, { alphaTest: .5, alphaToCoverage: true, transparent: false, side: DoubleSide, shadowSide: DoubleSide });
      st.needsUpdate = true;
    }
    await atmen();
    // Eigener Shader „fotonetz“ (sonst „objekt“ in gebaeudeAnziehen): Farbkorrektur oben, sonst wie alle Objekte (Dunst, Bildlook, Schatten)
    if (veredeln) for (const st of je.keys()) if (!st.userData.berlin) { veredeln(st, { name: 'fotonetz', uniforms: FARBE, kopf: 'uniform float uFnBlau, uFnWand, uFnHell;', farbe: FOTONETZ_FARBE }); st.userData.berlin = 1; }
    wurzel.userData.farbe = FARBE;                  // nicht im Rückgabewert, damit der Heldenpatch (einbau.patch) rückwärts sauber passt
    gebaeudeAnziehen(wurzel, stufen, stile, detail, dachCache);
    welt3d.add(wurzel);
    // Stufen je Teil. Der Abstand zählt zur Hülle des Teils, nicht zu seiner Mitte: Rohrbrücken und Bunker sind Hunderte Meter lang
    wurzel.traverse(m => {
      if (!m.isMesh) return;
      const t = stufeVon(m.name) ?? stufeVon(m.parent?.name); if (!t) return;
      (teile[t[0]] ??= { nah: [], mittel: [], fern: [], box: new Box3() })[t[1]].push(m); teile[t[0]].box.expandByObject(m);
      if (t[1] === 'fern') m.castShadow = false;                     // fern liegt immer außerhalb des Schattenbilds (höchstens 330 m)
    });
    // Grenzen je Gruppe aus anlagen.json „gruppen“ ([[bis_m, stufe], …]), sonst nah 150 m, mittel 700 m. Fehlt eine Stufe, springt die nächste ein
    const gruppen = Object.fromEntries((Array.isArray(plan.gruppen) ? plan.gruppen : []).filter(g => g?.name).map(g => [g.name, g]));
    for (const [name, q] of Object.entries(teile)) {
      const box = q.box, mitte = box.getCenter(new Vector3()); mitte.distanceTo = p => box.distanceToPoint(p);
      const da_ = st => q[st].length ? q[st] : null, liste = st => st === 'nah' ? da_('nah') ?? da_('mittel') ?? q.fern : st === 'mittel' ? da_('mittel') ?? da_('fern') ?? q.nah : da_('fern') ?? da_('mittel') ?? q.nah;
      const eigen = (gruppen[name]?.stufen ?? []).filter(e => Number.isFinite(e?.[0]) && /^(nah|mittel|fern)$/.test(e[1])).sort((a, c) => a[0] - c[0]);
      const st = eigen.length ? eigen.map(([bis, n], i) => [i === eigen.length - 1 ? Math.max(bis, 1e9) : bis, liste(n)]) : [[grenzen.nah, liste('nah')], [grenzen.mittel, liste('mittel')], [1e9, liste('fern')]];
      stufig.push({ name, mitte, stufen: st });
    }
  }
  await atmen();

  // Heldenbauten (saubere Modelle der Wahrzeichen, src/karten/duisburg_helden.js); schneiden unten das Fotonetz in ihren Grundrissen aus
  const helden = await heldenBauen(ctx);

  // ---------------------------------------------------------------- Aufprall: Prismen, Kapseln, landbare Flächen
  const pruefe = k => { if (!(Array.isArray(k) && k.length && k.every(e => Array.isArray(e?.[0]) && e[0].length > 2 && e[0].every(p => Number.isFinite(p?.[0]) && Number.isFinite(p?.[1])) && e[2] > e[1]))) throw Error('kein gültiges Verzeichnis der Hindernisse'); return k; };
  const kollision = park ? await pflicht(A + park.kollision, async () => pruefe(await json(A + park.kollision))) : await pflicht(A + 'kollision.json', async () => pruefe(await json(A + 'kollision.json')));
  // Landbare Flächen: Liste [[umriss, y, name], …] (Vertrag) oder [{name, umriss, y}, …] (landbar.json)
  const landListe = datei => versuch(A + datei, async () => {
    const f = await json(A + datei); if (f == null) return null;
    const l = (Array.isArray(f) ? f : f.flaechen ?? []).map(e => Array.isArray(e) ? { umriss: e[0], y: e[1], name: e[2] } : e);
    if (!l.every(e => Array.isArray(e?.umriss) && e.umriss.length > 2 && e.umriss.every(q => Number.isFinite(q?.[0]) && Number.isFinite(q?.[1])) && Number.isFinite(e.y))) throw Error('keine gültige Liste landbarer Flächen');
    return l;
  });
  const flaechen = park ? [...(await landListe(park.landbar)) ?? []] : [...(await landListe('flaechen.json')) ?? [], ...(await landListe('landbar.json')) ?? []];
  // Im Park ohne Fotonetz gibt es nichts auszuschneiden: Blöcke und Hallen lassen Helden und Kern schon beim Bau frei (park_bloecke.py, park_bauen.py)
  const geschnitten = park ? { park: true } : fotonetzSchneiden(helden, wurzel, kollision, flaechen); if (helden) console.log('Duisburg-Nord Helden: Fotonetz geschnitten', geschnitten);
  const landbar = [], landen = (p, o, n) => { flaecheNeu(p, o, n); landbar.push({ p, o, name: n, ...kasten(p) }); };
  for (const [p, u, o, name, flag] of kollision ?? []) {
    const n = typeof name === 'string' && name ? name : 'Hüttenwerk';
    welt.add(p, u, o, n);
    if (flag === true || !flaechen.length && flag !== false && o - u <= .35 && flaecheVon(p) >= 2) landen(p, o, n);
  }
  for (const e of flaechen) landen(e.umriss, e.y, typeof e.name === 'string' && e.name ? e.name : 'Bühne');
  // Kapseln: Rohre, Gichtgasleitungen, Schrägaufzug. Eigenes Raster, Treffer, wenn der Abstand zur Achse kleiner ist als Rohrradius plus Drohnenradius
  const roh = await versuch(A + 'rohre.json', () => json(A + 'rohre.json'));
  const rohre = (Array.isArray(roh) ? roh : roh?.rohre ?? []).filter(k => [...(k?.a ?? []), ...(k?.b ?? [])].length === 6 && [...k.a, ...k.b, k.r].every(Number.isFinite) && k.r > 0);
  const raster = new Map(), zelle = (i, j) => (i + 4096) * 8192 + j + 4096;
  for (const k of rohre) {
    k.name = typeof k.name === 'string' && k.name ? k.name : 'Rohrleitung'; k.unten = Math.min(k.a[1], k.b[1]) - k.r; k.oben = Math.max(k.a[1], k.b[1]) + k.r;
    for (let i = Math.floor((Math.min(k.a[0], k.b[0]) - k.r - .25) / FELD); i <= Math.floor((Math.max(k.a[0], k.b[0]) + k.r + .25) / FELD); i++)
      for (let j = Math.floor((Math.min(k.a[2], k.b[2]) - k.r - .25) / FELD); j <= Math.floor((Math.max(k.a[2], k.b[2]) + k.r + .25) / FELD); j++) { const z = zelle(i, j); if (!raster.has(z)) raster.set(z, []); raster.get(z).push(k); }
  }
  if (rohre.length) {
    const vorher = welt.hit;
    welt.hit = (x, y, z, r = R_DROHNE) => {
      const t = vorher(x, y, z, r); if (t) return t;
      for (const k of raster.get(zelle(Math.floor(x / FELD), Math.floor(z / FELD))) ?? []) if (y > k.unten - r && y < k.oben + r && streckenAbstand(x, y, z, k.a, k.b) < k.r + r) return k.name;
      return '';
    };
  }
  welt.rohre = rohre;
  await atmen();

  // ---------------------------------------------------------------- Startpunkte: Lage aus anlagen.json „startpunkte“ (gleiches label), Gichtbühne auf die landbare Fläche
  // Ein Startpunkt aus anlagen.json mit gleichem label ersetzt Lage und Kurs (y = Fläche oder Start darüber: startpunkteSetzen sucht die Fläche bis 3 m darunter).
  // Gichtbühne ohne Eintrag: die höchste landbare Fläche bis 30 m um die Lage aus der Beschreibung, mindestens 0,6 m vom Rand, 3,2 m frei darüber
  // Fläche bei o, darüber 3,5 m frei (Kugel 0,3 m ab 0,05 m über der Fläche: w8.hit zählt Prismen bis Oberkante, auch die Fläche selbst)
  const frei = (x, z, o) => welt.height(x, z, o + .01) >= o - 1e-3 && [0, .8, 1.6, 2.4, 3.2].every(h => !welt.hit(x, o + .35 + h, z, .3));
  for (const sp of Array.isArray(plan.startpunkte) ? plan.startpunkte : []) {
    const s = b.starts?.find(s => s.label === sp?.label || s.gicht && /gicht|hochofen 5/i.test(sp?.label ?? '')); if (!s || s.ausAnlagen || ![sp.x, sp.y, sp.z].every(Number.isFinite)) continue;   // schon gesetzt (Heldenbauten, gemessene Höhe)
    s.ort ??= [s.x, s.z]; Object.assign(s, { x: sp.x, z: sp.z, dach: sp.y, zurueck: 2, ...(Number.isFinite(sp.kurs) && { kurs: sp.kurs }), ...(sp.detail && { detail: sp.detail }), ausAnlagen: true });
  }
  // Startpunkte auf Landeplätzen aus anlagen.json (platz = name): nur, wenn die Stelle eine landbare Fläche hat und darüber frei ist.
  // platzHoeher (m): Start so viel über dem üblichen Schwebepunkt (1,5 m über der Fläche), wenn knapp voraus etwas steht; die Stelle muss auch dort frei sein
  for (const s of b.starts ?? []) {
    if (!s.platz || s.ausAnlagen) continue;
    const lp = (plan.landeplaetze ?? []).find(l => l?.name === s.platz && [l.x, l.y, l.z].every(Number.isFinite)), hoeher = Number.isFinite(s.platzHoeher) ? s.platzHoeher : 0;
    if (lp && frei(lp.x, lp.z, lp.y) && (!hoeher || !welt.hit(lp.x, lp.y + 1.5 + hoeher, lp.z, .3))) { s.ort ??= [s.x, s.z]; Object.assign(s, { x: lp.x, z: lp.z, dach: lp.y, zurueck: 2, ...(hoeher && { hoeher }), ...(s.platzKurs != null && { kurs: s.platzKurs }), ...(s.platzDetail && { detail: s.platzDetail }), ...(s.platzBlick && { blick: s.platzBlick }), ausAnlagen: true }); }
  }
  const gs = b.starts?.find(s => s.gicht && !s.ausAnlagen);
  if (gs) {
    gs.ort ??= [gs.x, gs.z];
    const lp = (plan.landeplaetze ?? []).find(l => /gicht/i.test(l.name ?? '') && [l.x, l.y, l.z].every(Number.isFinite));
    let stelle = lp && frei(lp.x, lp.z, lp.y) ? [lp.x, lp.z, lp.y] : null;
    if (!stelle) for (const e of [...landbar].filter(e => Math.hypot((e.x0 + e.x1) / 2 - gs.ort[0], (e.z0 + e.z1) / 2 - gs.ort[1]) < 30 && flaecheVon(e.p) >= 4).sort((a, c) => c.o - a.o)) {
      const mx = e.p.reduce((s, q) => s + q[0], 0) / e.p.length, mz = e.p.reduce((s, q) => s + q[1], 0) / e.p.length; let best = null;
      for (let x = e.x0 + .6; x <= e.x1 - .6; x += .5) for (let z = e.z0 + .6; z <= e.z1 - .6; z += .5) {
        if (![[0, 0], [.6, 0], [-.6, 0], [0, .6], [0, -.6]].every(([a, c]) => imUmriss(x + a, z + c, e.p)) || !frei(x, z, e.o)) continue;
        const d = Math.hypot(x - mx, z - mz); if (!best || d < best[3]) best = [x, z, e.o, d];
      }
      if (best) { stelle = best; break; }
    }
    if (stelle) Object.assign(gs, { x: +stelle[0].toFixed(2), z: +stelle[1].toFixed(2), dach: stelle[2], zurueck: 2 });
    else fehlt.push('gichtbühne (keine landbare Fläche)');
  }

  return {
    wurzel, teile, rohre, landbar, flaechen, plan, kollision: kollision?.length ?? 0, helden,
    park: !!park,                                   // true: Park ohne Fotonetz (Hallen und Laserblöcke), false: Fotonetz (?anlagen=foto)
    // Stufen schaltet gelaendeKarteBauenTeile über stufig, hier ist je Bild nichts zu tun
    nachfuehren() {}
  };
};
