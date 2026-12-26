// Heldenbauten Duisburg-Nord: saubere Modelle der Wahrzeichen aus assets/duisburg/helden/ (gebaut von daten/duisburg/helden/bauen.py aus den Laserpunkten
// der 3D-Messdaten NRW): Hochofen 5 mit Gerüst, Bühnen, Aussichtsplattform, Gichtgasrohr, Fallrohr und Staubsack, Hochofen 1 und 2 (Bauart wie Hochofen 5),
// die 3 + 6 Winderhitzer, die drei gemauerten Kamine, der Gasometer und die beiden großen Gichtgasleitungen auf Fachwerkstützen. Das Fotonetz (anlagen/)
// wirkt dort aus der Nähe verschmiert und wird in den Grundrissen der Helden ausgeschnitten (fotonetzSchneiden).
//   helden.glb      Netze helden_<teil>_<nah|mittel|fern> in Spielkoordinaten, je Netz ein Material (stahl oder ziegel, ohne Bilder; Eckpunktfarbe = Verdeckung,
//                   Rost, Ruß, Beton-Ton, linear, geteilt durch farbe_faktor). UV in Metern durch die Kachelgröße, v wächst nach oben wie bei bildTextur
//   <mat>_farbe/_normal/_orm.jpg (+ .bin, ASTC: Farbe 4×4, Normale und ORM 8×8; ORM: R Verdeckung, G Rauheit, B Metall), Kachelbilder (wiederholt)
//   helden.json     {gruppen:[{name, mitte, kasten, stufen}], grundrisse:[{name, umriss, y0, y1}] (Ausschnitt im Fotonetz), startpunkte:[{label, x, y, z}], durchfluege, …}
//   kollision.json  Prismen [[ [[x,z],…], yUnten, yOben, name ], …] wie anlagen/; rohre.json Kapseln [{name, a, b, r}]; landbar.json [{name, umriss, y}]
//   hallen.glb, hallen_kollision.json  nur Variante (b) „Parkkern ohne Fotonetz“ (?kern=frei): LoD2-Hallen im Kern-Umriss helden.json „kern“
// Fehlt eine Datei, fehlt nur der Teil (heldenBauen gibt dann null oder weniger zurück); das Fotonetz bleibt ohne Grundrisse ungeschnitten.
import { Box3, Vector3 } from 'three';

const STUFEN = { nah: 150, mittel: 700 };            // wie die Anlagen: Abstand zur Hülle des Teils (m)
const FELD = 12, R_DROHNE = .155;

// helden_hochofen5_nah, helden_kamin_a_mittel_1 (weitere Primitive) → [teil, stufe]
const stufeVon = n => { const t = /^helden_(.*?)_(nah|mittel|fern)(?:[_.]\d+)?$/.exec(n ?? ''); return t ? [t[1], t[2]] : null; };

function streckenAbstand(x, y, z, a, b) {
  const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], l = ux * ux + uy * uy + uz * uz;
  const t = l > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (y - a[1]) * uy + (z - a[2]) * uz) / l)) : 0;
  return Math.hypot(x - a[0] - ux * t, y - a[1] - uy * t, z - a[2] - uz * t);
}

function imVieleck(x, z, p) {
  let drin = false;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > z) !== (p[j][1] > z) && x < (p[j][0] - p[i][0]) * (z - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) drin = !drin;
  return drin;
}

// Ausschnitt-Grundrisse vorbereiten: Kasten je Umriss für den schnellen Vortest
const zonen = g => (Array.isArray(g) ? g : []).filter(z => Array.isArray(z?.umriss) && z.umriss.length > 2).map(z => {
  const xs = z.umriss.map(p => p[0]), zs = z.umriss.map(p => p[1]);
  return { ...z, y0: Number.isFinite(z.y0) ? z.y0 : -1e9, y1: Number.isFinite(z.y1) ? z.y1 : 1e9, x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs) };
});
const inZone = (zs, x, y, z) => zs.some(q => x >= q.x0 && x <= q.x1 && z >= q.z0 && z <= q.z1 && y >= q.y0 && y <= q.y1 && imVieleck(x, z, q.umriss));

export async function heldenBauen(ctx) {
  const { w4, O, b, welt, welt3d, stufen, stile, detail, dachCache, flaecheNeu, stufig, fehlt, versuch, atmen } = ctx;
  const { glbLaden, json, bildTextur, gebaeudeAnziehen, da = () => false } = ctx.hilfen;
  const H = O + 'helden/';
  if (ctx.param?.get?.('ohne')?.split(',').includes('helden')) return null;     // ?ohne=helden: Vergleich mit dem Fotonetz allein (Vorher-Blicke)
  const plan = await versuch(H + 'helden.json', () => json(H + 'helden.json'));
  if (!plan) return null;

  // ---------------------------------------------------------------- Bild: Netze, Kachelbilder, Stufen
  const wurzel = await versuch(H + 'helden.glb', () => glbLaden(H + 'helden.glb'));
  const teile = {};
  if (wurzel) {
    const je = new Map();
    wurzel.traverse(m => { if (m.isMesh) for (const st of [].concat(m.material)) { if (!je.has(st)) je.set(st, []); je.get(st).push(m); } });
    const bilder = {};
    const bild = (d, farbe) => bilder[d] ??= bildTextur(w4, d, { farbe, aniso: farbe ? 8 : 4, halb: !farbe }).then(t => t ?? (fehlt.push(d), null));
    for (const st of je.keys()) {
      const name = (st.name ?? '').toLowerCase(), e = plan.materialien?.[name] ?? {};
      const datei = art => e[art] ? H + e[art] : da(H + name + '_' + art + '.jpg') ? H + name + '_' + art + '.jpg' : null;
      const [f, n, o] = await Promise.all([[datei('farbe'), true], [datei('normal'), false], [datei('orm'), false]].map(([d, farbe]) => d ? bild(d, farbe) : null));
      if (f) { st.map = f; st.color.setScalar(Number.isFinite(plan.farbe_faktor) ? plan.farbe_faktor : 1); }   // Eckpunktfarben sind durch farbe_faktor geteilt gespeichert
      if (n) st.normalMap = n;
      if (o) { st.roughnessMap = st.metalnessMap = st.aoMap = o; st.roughness = st.metalness = 1; }
      else { st.roughness = .85; st.metalness = .15; }
      st.vertexColors = true; st.needsUpdate = true;
    }
    await atmen();
    gebaeudeAnziehen(wurzel, stufen, stile, detail, dachCache);
    welt3d.add(wurzel);
    wurzel.traverse(m => {
      if (!m.isMesh) return;
      const t = stufeVon(m.name) ?? stufeVon(m.parent?.name); if (!t) return;
      (teile[t[0]] ??= { nah: [], mittel: [], fern: [], box: new Box3() })[t[1]].push(m); teile[t[0]].box.expandByObject(m);
      if (t[1] === 'fern') m.castShadow = false;
    });
    const gruppen = Object.fromEntries((plan.gruppen ?? []).filter(g => g?.name).map(g => [g.name, g]));
    for (const [name, q] of Object.entries(teile)) {
      const box = q.box, mitte = box.getCenter(new Vector3()); mitte.distanceTo = p => box.distanceToPoint(p);
      const da_ = st => q[st].length ? q[st] : null, liste = st => st === 'nah' ? da_('nah') ?? da_('mittel') ?? q.fern : st === 'mittel' ? da_('mittel') ?? da_('fern') ?? q.nah : da_('fern') ?? da_('mittel') ?? q.nah;
      const eigen = (gruppen[name]?.stufen ?? []).filter(e => Number.isFinite(e?.[0]) && /^(nah|mittel|fern)$/.test(e[1])).sort((a, c) => a[0] - c[0]);
      const st = eigen.length ? eigen.map(([bis, n], i) => [i === eigen.length - 1 ? Math.max(bis, 1e9) : bis, liste(n)]) : [[STUFEN.nah, liste('nah')], [STUFEN.mittel, liste('mittel')], [1e9, liste('fern')]];
      stufig.push({ name: 'helden_' + name, mitte, stufen: st });
    }
  }
  await atmen();

  // ---------------------------------------------------------------- Aufprall: Prismen, Kapseln, landbare Flächen
  const kollision = await versuch(H + 'kollision.json', () => json(H + 'kollision.json'));
  let prismen = 0;
  for (const k of Array.isArray(kollision) ? kollision : []) {
    const [p, u, o, name] = k ?? [];
    if (!(Array.isArray(p) && p.length > 2 && p.every(q => Number.isFinite(q?.[0]) && Number.isFinite(q?.[1])) && o > u)) continue;
    welt.add(p, u, o, typeof name === 'string' && name ? name : 'Hüttenwerk'); prismen++;
  }
  const land = await versuch(H + 'landbar.json', () => json(H + 'landbar.json'));
  const landbar = (Array.isArray(land) ? land : []).filter(e => Array.isArray(e?.umriss) && e.umriss.length > 2 && Number.isFinite(e.y));
  for (const e of landbar) flaecheNeu(e.umriss, e.y, e.name || 'Bühne');
  const roh = await versuch(H + 'rohre.json', () => json(H + 'rohre.json'));
  const rohre = (Array.isArray(roh) ? roh : []).filter(k => [...(k?.a ?? []), ...(k?.b ?? [])].length === 6 && [...k.a, ...k.b, k.r].every(Number.isFinite) && k.r > 0);
  if (rohre.length) {
    const raster = new Map(), zelle = (i, j) => (i + 4096) * 8192 + j + 4096;
    for (const k of rohre) {
      k.name = typeof k.name === 'string' && k.name ? k.name : 'Rohrleitung'; k.unten = Math.min(k.a[1], k.b[1]) - k.r; k.oben = Math.max(k.a[1], k.b[1]) + k.r;
      for (let i = Math.floor((Math.min(k.a[0], k.b[0]) - k.r - .25) / FELD); i <= Math.floor((Math.max(k.a[0], k.b[0]) + k.r + .25) / FELD); i++)
        for (let j = Math.floor((Math.min(k.a[2], k.b[2]) - k.r - .25) / FELD); j <= Math.floor((Math.max(k.a[2], k.b[2]) + k.r + .25) / FELD); j++) { const z = zelle(i, j); if (!raster.has(z)) raster.set(z, []); raster.get(z).push(k); }
    }
    const vorher = welt.hit;
    welt.hit = (x, y, z, r = R_DROHNE) => {
      const t = vorher(x, y, z, r); if (t) return t;
      for (const k of raster.get(zelle(Math.floor(x / FELD), Math.floor(z / FELD))) ?? []) if (y > k.unten - r && y < k.oben + r && streckenAbstand(x, y, z, k.a, k.b) < k.r + r) return k.name;
      return '';
    };
    welt.heldenRohre = rohre;
  }
  await atmen();

  // ---------------------------------------------------------------- Startpunkte: Aussichtsplattform Hochofen 5 und Dach des Gasometers (gemessene Höhen)
  // ausAnlagen = true: duisburg_bau.js setzt diese Startpunkte dann nicht mehr aus anlagen.json oder seinen Landeplätzen
  for (const sp of Array.isArray(plan.startpunkte) ? plan.startpunkte : []) {
    if (![sp?.x, sp?.y, sp?.z].every(Number.isFinite)) continue;
    const s = b?.starts?.find(s => s.label === sp.label); if (!s) continue;
    if (welt.hit(sp.x, sp.y + 1.2, sp.z, .3)) continue;                       // Stelle nicht frei: Startpunkt bleibt, wie er ist
    s.ort ??= [s.x, s.z];
    Object.assign(s, { x: sp.x, z: sp.z, dach: sp.y, zurueck: 2, ausAnlagen: true, ...(s.platz && s.platzKurs != null && { kurs: s.platzKurs }), ...(s.platz && s.platzDetail && { detail: s.platzDetail }), ...(s.platz && s.platzBlick && { blick: s.platzBlick }) });
  }

  // ---------------------------------------------------------------- Variante (b) „Parkkern ohne Fotonetz“ (?kern=frei oder helden.json kern.frei)
  // Im Kern-Umriss fällt das ganze Fotonetz weg; dafür die Hallen aus den sonst weggelassenen LoD2-Teilen (daten/duisburg/helden/hallen_bauen.py),
  // gekleidet wie alle Gebäude (gebaeudeAnziehen: Stile, Dächer mit Luftbild), Prismen aus hallen_kollision.json (Name „Gebäude“).
  // Vorgabe aus helden.json (kern.frei); Rückweg per URL: ?kern=frei schaltet (b) ein, ?kern=foto (oder fotonetz) bleibt bei (a).
  const kp = ctx.param?.get?.('kern'), kern = plan.kern, kernFrei = !!kern && (kp === 'frei' || kern.frei === true) && kp !== 'foto' && kp !== 'fotonetz';
  let hallen = null, hallenPrismen = 0;
  if (kernFrei) {
    hallen = kern.hallen ? await versuch(H + kern.hallen, () => glbLaden(H + kern.hallen)) : null;
    if (hallen) { gebaeudeAnziehen(hallen, stufen, stile, detail, dachCache); welt3d.add(hallen); }
    const hk = kern.kollision ? await versuch(H + kern.kollision, () => json(H + kern.kollision)) : null;
    for (const k of Array.isArray(hk) ? hk : []) {
      const [p, u, o] = k ?? [];
      if (!(Array.isArray(p) && p.length > 2 && p.every(q => Number.isFinite(q?.[0]) && Number.isFinite(q?.[1])) && o > u)) continue;
      welt.add(p, u, o, 'Gebäude'); hallenPrismen++;                    // wie die LoD2-Gebäude im Umland (berlin.js), dieselbe Herkunft
    }
  }
  const grundrisse = zonen([...(plan.grundrisse ?? []), ...(kernFrei ? [{ name: 'kern', umriss: kern.umriss, y0: kern.y0 ?? -5, y1: kern.y1 ?? 140 }] : [])]);

  // geschnitten(x, y, z): Name der Zone, in der das Fotonetz ausgeschnitten ist ('' sonst). Für Prüfungen, z. B. Durchflüge aus
  // anlagen.json überspringen, deren Mitte dort liegt (in Variante (b) ist darüber kein Fotonetz mehr).
  return { wurzel, teile, plan, prismen, rohre, landbar, grundrisse, kernFrei, hallen, hallenPrismen, nachfuehren() {},
    geschnitten: (x, y, z) => grundrisse.find(q => x >= q.x0 && x <= q.x1 && z >= q.z0 && z <= q.z1 && y >= q.y0 && y <= q.y1 && imVieleck(x, z, q.umriss))?.name ?? '' };
}

// Fotonetz in den Grundrissen der Helden ausschneiden: Dreiecke der Anlagen (Schwerpunkt im Umriss und zwischen y0 und y1), Prismen (Mitte im Umriss,
// Höhenmitte zwischen y0 und y1) und landbare Flächen der Anlagen. Ändert wurzel, kollision und flaechen an Ort und Stelle, gibt die Zahl der Streichungen zurück.
// Aufruf in duisburg_bau.js nach `const flaechen = …` und vor dem Eintragen der Prismen: fotonetzSchneiden(helden, wurzel, kollision, flaechen)
export function fotonetzSchneiden(helden, wurzel, kollision, flaechen) {
  const zs = helden?.grundrisse ?? zonen(helden?.plan?.grundrisse), aus = { dreiecke: 0, prismen: 0, flaechen: 0 };
  if (!zs.length) return aus;
  const v = new Vector3();
  wurzel?.updateMatrixWorld(true);
  wurzel?.traverse(m => {
    if (!m.isMesh || !m.geometry?.attributes?.position) return;
    const g = m.geometry, pos = g.attributes.position, idx = g.index ? g.index.array : null, n = idx ? idx.length : pos.count;
    const box = new Box3().setFromBufferAttribute(pos).applyMatrix4(m.matrixWorld);
    if (!zs.some(q => box.max.x >= q.x0 && box.min.x <= q.x1 && box.max.z >= q.z0 && box.min.z <= q.z1 && box.max.y >= q.y0 && box.min.y <= q.y1)) return;
    const neu = [], ecke = i => (v.fromBufferAttribute(pos, idx ? idx[i] : i).applyMatrix4(m.matrixWorld), v);
    let weg = 0;
    for (let i = 0; i < n; i += 3) {
      let x = 0, y = 0, z = 0;
      for (let k = 0; k < 3; k++) { const e = ecke(i + k); x += e.x; y += e.y; z += e.z; }
      if (inZone(zs, x / 3, y / 3, z / 3)) { weg++; continue; }
      neu.push(idx ? idx[i] : i, idx ? idx[i + 1] : i + 1, idx ? idx[i + 2] : i + 2);
    }
    if (!weg) return;
    g.setIndex(neu); g.computeBoundingSphere(); g.computeBoundingBox(); aus.dreiecke += weg;
  });
  const filtern = (liste, mitte) => {
    if (!Array.isArray(liste)) return;
    const bleibt = liste.filter(e => { const m = mitte(e); return !(m && inZone(zs, m[0], m[1], m[2])); });
    aus[liste === kollision ? 'prismen' : 'flaechen'] += liste.length - bleibt.length;
    for (let i = 0; i < bleibt.length; i++) liste[i] = bleibt[i];                 // nicht push(...): Hunderttausende Prismen sprengen die Argumentliste
    liste.length = bleibt.length;
  };
  const schwer = p => Array.isArray(p) && p.length ? [p.reduce((s, q) => s + q[0], 0) / p.length, p.reduce((s, q) => s + q[1], 0) / p.length] : null;
  filtern(kollision, k => { const c = schwer(k?.[0]); return c && [c[0], (k[1] + k[2]) / 2, c[1]]; });
  filtern(flaechen, e => { const p = e?.umriss ?? e?.[0], y = e?.y ?? e?.[1], c = schwer(p); return c && [c[0], y, c[1]]; });
  return aus;
}
