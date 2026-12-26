// Eigenes der Karte 0 „Cinque Torri“ für gelaendeKarteBauenTeile (src/berlin.js, EIGENES_BAUEN): die Felstürme aus dem Fotogrammetrie-Scan
// (Amerigo Corradetti, CC BY 4.0, ins LiDAR eingepasst), ihr Aufprall, landbare Gipfel und – falls geliefert – Lifte. Dateien unter assets/cinque/
// (docs/VERTRAG-cinque.md):
//   felsen/felsen.glb       Netze felsen_<turm>_<nah|mittel|fern> in Spielkoordinaten (tools/tuerme/glb_bauen.py). Material „fels“ ohne Bild: dann felsen/felsen_farbe,
//                           _normal, _orm (.jpg oder gepackt .bin). UV wie bildTextur (v = 0 unten), nicht gespiegelt (asset.extras.uv)
//   felsen/kollision.json   [[umriss [[x, z], …], yUnten, yOben, name?], …] wie gebaeude/kollision.json: waagrechte Scheiben der Türme, Name = Turm
//   felsen/landbar.json     [[umriss, oberkante, name?], …] landbare Flächen auf den Türmen (älterer Name gipfel.json; fehlen beide: oberste Scheibe je Turm ab 4 m²)
//   felsen/felsen.json      optional { stufen: [nah, mittel] (Grenzen in m) }
//   lifte/lifte.glb, lifte/kollision.json   optional, sonst stehen die Lifte in gebaeude/
// Fehlt etwas, bleibt das Gelände ohne Türme stehen und die Datei steht unter den Platzhaltern.
// ctx (src/berlin.js): w4, b, O, welt, welt3d, stufig, flaecheNeu, fehlt, versuch, pflicht, roh, hilfen { glbLaden, json, bildTextur, veredeln, flaecheVon, kasten … }
import { Box3, ClampToEdgeWrapping, DoubleSide, FrontSide, MeshStandardMaterial, Vector3 } from 'three';

const STUFEN = [220, 900];               // Grenzen nah → mittel → fern in m vom Mittelpunkt eines Teils (Turm)

// Liste der Hindernisse in jeder gelieferten Form: [[umriss, u, o, name?], …], { prismen: […] } oder { tuerme: [{ name, prismen: […] }] }
function prismenAus(k) {
  if (Array.isArray(k)) return k;
  if (Array.isArray(k?.prismen)) return k.prismen;
  if (Array.isArray(k?.tuerme)) return k.tuerme.flatMap(t => (t.prismen ?? []).map(p => [p[0], p[1], p[2], p[3] ?? t.name]));
  return null;
}
const gueltig = e => Array.isArray(e?.[0]) && e[0].length > 2 && e[0].every(q => Number.isFinite(q?.[0]) && Number.isFinite(q?.[1])) && Number.isFinite(e[1]) && Number.isFinite(e[2]) && e[2] > e[1];

export const bauen = async ctx => {
  const { w4, O, welt, welt3d, stufig, flaecheNeu, pflicht, versuch, fehlt, hilfen: H } = ctx, aus = { felsen: null, teile: 0, prismen: 0, gipfel: 0, lifte: 0 };
  const plan = await versuch(O + 'felsen/felsen.json', () => H.json(O + 'felsen/felsen.json')) ?? {}, grenzen = plan.stufen?.length === 2 ? plan.stufen : STUFEN;

  // ---------------------------------------------------------------- Felstürme (Bild)
  const felsen = await pflicht(O + 'felsen/felsen.glb', () => H.glbLaden(O + 'felsen/felsen.glb'));
  if (felsen) {
    // Bilder des Scans: im GLB eingebettet (glTF-UV, so wie geladen) oder daneben als JPG/ASTC (tools/astc.cjs). bildTextur dreht die Bilder (v = 0 unten);
    // felsen.glb hat seine UV schon so geschrieben (asset.extras.uv), anders als die Stationsmodelle des Teufelsbergs wird hier nichts gespiegelt
    let ohneBild = false; felsen.traverse(m => { if (m.isMesh && !m.material?.map) ohneBild = true; });
    // Normale und ORM darf die Lieferung weglassen (Budget): nur laden, was im Bau liegt, sonst zählten sie als Platzhalter
    const bild = async (name, farbe, frei) => frei && H.vorhanden && !await H.vorhanden(O + 'felsen/' + name + '.jpg') ? null
      : H.bildTextur(w4, O + 'felsen/' + name + '.jpg', { farbe, wrap: ClampToEdgeWrapping, aniso: 8, halb: !farbe }).catch(() => null);
    const [farbe, normal, orm] = ohneBild ? await Promise.all([bild('felsen_farbe', true), bild('felsen_normal', false, true), bild('felsen_orm', false, true)]) : [];
    if (ohneBild && !farbe) fehlt.push(O + 'felsen/felsen_farbe.jpg');
    // Aus der Nähe wird der Scan weich (höchstens 15 Bildpunkte je Meter): unter 45 m kommt die Struktur des Felsbilds der Wände dazu (boden/felswand, R = Helligkeit),
    // dreiseitig in 2,5 m projiziert, nur als Helligkeit über dem Scan. Fehlt das Bild, bleibt der Scan allein
    const nahBild = ctx.b?.felswand ? await H.bildTextur(w4, O + ctx.b.felswand, { farbe: false, aniso: 8 }).catch(() => null) : null;
    // Licht auf dem Dolomit (Nachbesserung 24.12., Prüfung CT-02: Schattenseiten wirkten wie dunkler Basalt, 58–61 von 255, bläulich; Fotos zeigen hellgrauen Fels).
    // 1. Licht vom Aufnahmetag aus dem Bild nehmen: Die Farbe des Scans hängt von der Ausrichtung ab (tools/tuerme/licht_messen.py, 194 000 Dreiecke der Stufe nah,
    //    je Kanal linear in der Normale: Südwände 0,222, Nordwände 0,163, Nordwest 0,149, nach oben 0,296). Die Schattenseiten im Spiel waren also doppelt dunkel.
    //    Geteilt wird durch diese Anpassung, waagrecht zu ENTLICHT[0], senkrecht zu ENTLICHT[1] (der Rest bleibt: Süd- und Nordwände sind auch echt verschieden).
    // 2. Albedo des Dolomits HELL-fach (Mittel des Bilds 0,21 linear; heller Kalk an den Türmen eher 0,3).
    // 3. Rückstrahlung von besonntem Geröll, Wiese und den Nachbartürmen: RUECK (Strahldichte, warm) aus dem unteren Halbraum, mit der Verdeckung (ORM).
    //    Die Umgebung des Spiels gibt dem ganzen Boden 0,33 (Wiese); zwischen den hellen Türmen kommt mehr zurück.
    // Werte als uniform, damit Prüfungen sie im Browser verstellen können (felsen.userData.licht)
    const LICHT = {
      uFelsFit: { value: [0.1895, 0.1748, 0.1693, 0.0191, 0.0137, 0.0126, 0.1169, 0.1337, 0.1444, 0.0377, 0.0279, 0.0197] },   // je Kanal R, G, B: K0, Kx, Ky, Kz
      uFelsEntlicht: { value: { x: .75, y: .4 } }, uFelsHell: { value: 1.3 }, uFelsRueck: { value: { x: .5, y: .46, z: .4 } }
    };
    const LICHT_KOPF = `
uniform float uFelsFit[12]; uniform vec2 uFelsEntlicht; uniform float uFelsHell; uniform vec3 uFelsRueck;
vec3 felsEntlicht(vec3 n){ vec3 k0=vec3(uFelsFit[0],uFelsFit[1],uFelsFit[2]), kx=vec3(uFelsFit[3],uFelsFit[4],uFelsFit[5]), ky=vec3(uFelsFit[6],uFelsFit[7],uFelsFit[8]), kz=vec3(uFelsFit[9],uFelsFit[10],uFelsFit[11]);
 vec3 w=clamp(k0/max(k0+kx*n.x+kz*n.z,1e-3),.5,1.7), s=clamp(k0/max(k0+ky*n.y,1e-3),.5,1.7);
 return pow(w,vec3(uFelsEntlicht.x))*pow(s,vec3(uFelsEntlicht.y))*uFelsHell; }`;
    const LICHT_FARBE = `
 diffuseColor.rgb*=felsEntlicht(inverseTransformDirection(normalize(vNormal+vec3(0.,1e-5,0.)),viewMatrix));`;
    const LICHT_ENDE = `
 { vec3 nw_=inverseTransformDirection(normal,viewMatrix); float r_=.5-.5*nw_.y;
#ifdef USE_AOMAP
   r_*=ambientOcclusion;
#endif
   outgoingLight+=diffuseColor.rgb*uFelsRueck*r_; }`;
    const nahFels = !nahBild ? { kopf: LICHT_KOPF, uniforms: LICHT, farbe: LICHT_FARBE, ende: LICHT_ENDE } : {
      kopf: LICHT_KOPF + '\nuniform sampler2D uFelsNah;', uniforms: { ...LICHT, uFelsNah: { value: nahBild } }, ende: LICHT_ENDE,
      farbe: LICHT_FARBE + `
 { float ab_=length(vWelt-cameraPosition), nah_=1.-smoothstep(8.,45.,ab_);
   vec3 n_=abs(inverseTransformDirection(normalize(vNormal+vec3(0.,1e-5,0.)),viewMatrix)); n_=pow(n_+1e-3,vec3(4.)); n_/=n_.x+n_.y+n_.z;
   vec2 u1=vec2(vWelt.z,-vWelt.y)*.4, u2=vec2(vWelt.x,-vWelt.y)*.4, u3=vWelt.xz*.4;
   vec4 d1=vec4(dFdx(u1),dFdy(u1)), d2=vec4(dFdx(u2),dFdy(u2)), d3=vec4(dFdx(u3),dFdy(u3));
   if(nah_>.002){ float h_=textureGrad(uFelsNah,u1,d1.xy,d1.zw).r*n_.x+textureGrad(uFelsNah,u2,d2.xy,d2.zw).r*n_.y+textureGrad(uFelsNah,u3,d3.xy,d3.zw).r*n_.z;
     diffuseColor.rgb*=mix(1.,.5+h_,nah_*.8); } }`
    };
    // Schürze am Fuß (Teil 1 jedes Netzes, Material „fels_schuerze“, tools/tuerme/glb_bauen.py): trägt die UV ihrer Randkante. Statt der senkrecht gestreckten
    // Randfarbe nur die weiche Farbe des Scans dort (Bild drei Stufen gröber, rund 0,8 m gemittelt) und die Struktur des Felsbilds dreiseitig in 2,5 und 7 m,
    // bis 120 m Abstand (Prüfung CT-05: glatte Vorhänge mit gestreckter Textur)
    const schuerzeFels = !nahBild ? { ...nahFels, farbe: `\n diffuseColor.rgb=diffuse*texture(map,vMapUv,3.).rgb;` + LICHT_FARBE } : {
      ...nahFels, farbe: `
 diffuseColor.rgb=diffuse*texture(map,vMapUv,3.).rgb;` + LICHT_FARBE + `
 { float ab_=length(vWelt-cameraPosition), nah_=1.-smoothstep(40.,120.,ab_);
   vec3 n_=abs(inverseTransformDirection(normalize(vNormal+vec3(0.,1e-5,0.)),viewMatrix)); n_=pow(n_+1e-3,vec3(4.)); n_/=n_.x+n_.y+n_.z;
   vec3 p_=vWelt*.4, q_=vWelt*.143+.37;
   float h_=texture(uFelsNah,vec2(p_.z,-p_.y)).r*n_.x+texture(uFelsNah,vec2(p_.x,-p_.y)).r*n_.y+texture(uFelsNah,p_.xz).r*n_.z;
   float g_=texture(uFelsNah,vec2(q_.z,-q_.y)).r*n_.x+texture(uFelsNah,vec2(q_.x,-q_.y)).r*n_.y+texture(uFelsNah,q_.xz).r*n_.z;
   diffuseColor.rgb*=mix(1.,(.5+h_)*(.6+.8*g_),nah_*.85); }`
    };
    const stoffe = new Map();
    felsen.traverse(m => {
      if (!m.isMesh) return;
      const alt = m.material, eigen = !!alt.map;
      // Dolomit ist matt: keine Spiegelung, das Umgebungslicht kommt ganz aus der Himmelsfunktion (veredeln, „matt“). Das Bild des Scans trägt schon
      // Licht und Schatten vom Tag der Aufnahme; das Spiel legt sein Licht darüber, darum wirkt die Verdeckung der ORM nur schwach
      let st = stoffe.get(alt);
      if (!st) {
        const map = eigen ? alt.map : farbe, nm = eigen ? alt.normalMap : normal, schuerze = /schuerze/.test(alt.name) && !!map;
        st = new MeshStandardMaterial({ map, normalMap: schuerze ? null : nm ?? null, roughness: 1, metalness: 0, color: map ? 0xffffff : 0xb9b4a8, side: FrontSide, shadowSide: DoubleSide });
        if (nm && eigen && alt.normalScale && !schuerze) st.normalScale.copy(alt.normalScale);
        // Verdeckung schwächer als früher (0,45): Spalten zwischen hellen Türmen bekommen Licht von den Wänden gegenüber (Blick p1 war fast schwarz)
        if (!eigen && orm && !schuerze) { st.aoMap = orm; st.aoMapIntensity = .35; }
        for (const t of [st.map, st.normalMap]) if (t) { t.anisotropy = 8; if (!t.userData.gezaehlt && t.image?.width) { t.userData.gezaehlt = 1; H.merke(t.image.width, t.image.height, 4, true); } }
        st.name = alt.name || 'fels'; st.userData.schuerze = schuerze;
        H.veredeln(st, { name: (schuerze ? 'felsS' : 'fels') + (st.normalMap ? 'N' : '') + (st.aoMap ? 'O' : '') + (nahBild ? 'D' : ''), ...(schuerze ? schuerzeFels : nahFels) }); st.userData.berlin = 1;
        stoffe.set(alt, st); if (alt.map !== map || !eigen) alt.dispose();
      }
      // Die Schürze liegt am Boden und wirft keinen eigenen Schatten (spart Zeichenaufrufe im Schattendurchgang), Schatten empfängt sie wie der Scan
      m.material = st; m.castShadow = !st.userData.schuerze; m.receiveShadow = true; m.matrixAutoUpdate = false; m.updateMatrix();
    });
    felsen.userData.licht = LICHT;
    welt3d.add(felsen); felsen.updateMatrixWorld(true);          // Lage der Netze steht am Knoten (KHR_mesh_quantization), Kästen unten brauchen die Weltlage
    // Stufen je Teil: Netze <teil>_<nah|mittel|fern>, auch wenn der Name am Elternknoten steht. Teile ohne Stufe bleiben immer sichtbar
    const je = new Map();
    felsen.traverse(m => {
      if (!m.isMesh) return;
      const t = /^(.*?)[_-](nah|mittel|fern)(?:[_.-]\d+)?$/.exec(m.name) ?? /^(.*?)[_-](nah|mittel|fern)(?:[_.-]\d+)?$/.exec(m.parent?.name ?? '');
      if (!t) return; const teil = t[1] || 'fels'; if (!je.has(teil)) je.set(teil, { nah: [], mittel: [], fern: [] }); je.get(teil)[t[2]].push(m);
    });
    for (const q of je.values()) {
      const box = new Box3(), mitte = new Vector3(); for (const m of [...q.nah, ...q.mittel, ...q.fern]) box.expandByObject(m); box.getCenter(mitte);
      const nah = q.nah.length ? q.nah : q.mittel.length ? q.mittel : q.fern, mittel = q.mittel.length ? q.mittel : nah, fern = q.fern.length ? q.fern : mittel;
      stufig.push({ mitte, stufen: [[grenzen[0] + box.getSize(new Vector3()).length() / 2, nah], [grenzen[1], mittel], [1e9, fern]] });
    }
    aus.felsen = felsen; aus.teile = je.size;
  }

  // ---------------------------------------------------------------- Aufprall und landbare Gipfel
  const liste = await pflicht(O + 'felsen/kollision.json', async () => { const k = prismenAus(await H.json(O + 'felsen/kollision.json')); if (!k?.length) throw Error('kein gültiges Verzeichnis der Felsscheiben'); return k; });
  const prismen = (liste ?? []).filter(gueltig);
  for (const [p, u, o, name] of prismen) welt.add(p, u, o, typeof name === 'string' && name ? name : 'Fels');        // Name des Turms erscheint als Grund im Flugbuch
  aus.prismen = prismen.length;
  // Landbar: geliefert (gipfel.json), sonst die oberste Scheibe je Turm, wenn sie mindestens 4 m² hat. Aufsetzen dort wie auf dem Gelände
  const gipfel = await versuch(O + 'felsen/landbar.json', async () => await H.json(O + 'felsen/landbar.json') ?? await H.json(O + 'felsen/gipfel.json'));
  const flaechen = prismenAus(gipfel) ?? (Array.isArray(gipfel?.flaechen) ? gipfel.flaechen : null);
  if (flaechen?.length) for (const f of flaechen) { if (Array.isArray(f?.[0]) && f[0].length > 2 && Number.isFinite(f[1])) { flaecheNeu(f[0], f[1], typeof f[2] === 'string' ? f[2] : 'Fels'); aus.gipfel++; } }
  else {
    const oben = new Map(); for (const e of prismen) { const n = typeof e[3] === 'string' ? e[3] : 'fels'; if (!oben.has(n) || e[2] > oben.get(n)[2]) oben.set(n, e); }
    for (const [p, , o] of oben.values()) if (H.flaecheVon(p) >= 4) { flaecheNeu(p, o, 'Fels'); aus.gipfel++; }
  }

  // ---------------------------------------------------------------- Lifte (nur wenn eigene Dateien geliefert sind)
  const lifte = await versuch(O + 'lifte/lifte.glb', () => H.glbLaden(O + 'lifte/lifte.glb'));
  if (lifte) {
    lifte.traverse(m => { if (!m.isMesh) return; if (!m.material.userData.berlin) { m.material.side = /seil|kabel/i.test(m.name + m.material.name) ? DoubleSide : m.material.side; H.veredeln(m.material, { name: 'lift' }); m.material.userData.berlin = 1; } m.castShadow = m.receiveShadow = true; });
    welt3d.add(lifte); aus.lifte = 1;
    const fest = await versuch(O + 'lifte/kollision.json', async () => prismenAus(await H.json(O + 'lifte/kollision.json')));
    for (const e of (fest ?? []).filter(gueltig)) welt.add(e[0], e[1], e[2], 'Lift');
  }
  return { ...aus, nachfuehren() {} };
};
