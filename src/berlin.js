// Neue Berlin-Karte: Luftbild, LoD2-Gebäude, Fassaden, Bäume und Himmel laut docs/VERTRAG.md.
// Der alte Spielcode ruft nur die Exporte unten auf. Fehlt eine Datei, springt ein Platzhalter ein.
import {
  ACESFilmicToneMapping, AgXToneMapping, BackSide, BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture,
  ClampToEdgeWrapping, CustomBlending, CylinderGeometry, DataTexture, DataUtils, DirectionalLight, DoubleSide, DynamicDrawUsage,
  EquirectangularReflectionMapping, Float32BufferAttribute, FloatType, Group, HalfFloatType, IcosahedronGeometry,
  InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh,
  MeshStandardMaterial, MirroredRepeatWrapping, NoColorSpace, NoToneMapping, OneFactor, PCFShadowMap, PMREMGenerator, RGBAFormat,
  RepeatWrapping, SRGBColorSpace, Scene, ShaderMaterial, ShapeUtils, SphereGeometry, Texture, Vector2, Vector3, Vector4, WebGLRenderer, ZeroFactor,
  ShaderChunk, Color, Data3DTexture, Box3, Raycaster, DepthTexture, EqualDepth, LessEqualCompare, NearestFilter, RedFormat, UnsignedShortType, WebGLRenderTarget, FrontSide, LatheGeometry, MeshBasicMaterial, NormalBlending, Sphere, CompressedTexture, PerspectiveCamera, MeshDepthMaterial, PlaneGeometry, RGBADepthPacking, RGBA_ASTC_4x4_Format, RGBA_ASTC_8x8_Format
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as Wahr from './wahrzeichen.js';
import * as Leben from './leben.js';
import * as Moebel from './moebel.js';
import { KARTEN, beschreibung } from './karten/index.js';
import { Gelaende, rasterLesenAlle } from './gelaende.js';
// Eigenes einer Geländekarte (Felsen, Industrieanlagen …): je Karte ein Bauteil src/karten/<id>_bau.js mit export const bauen = async ctx => ({ … }) oder null.
// Aufgerufen von gelaendeKarteBauenTeile nach Gebäuden und Station, vor dem Wald. Rückgabe landet in karte.eigenes; nachfuehren(kameraPosition, jetzt) läuft je Bild
import * as cinqueBau from './karten/cinque_bau.js';
import * as duisburgBau from './karten/duisburg_bau.js';
const EIGENES_BAUEN = { cinque: cinqueBau.bauen, duisburg: duisburgBau.bauen };

const param = new URLSearchParams(typeof location < 'u' ? location.search : '');
const ALT = param.get('grafik') === 'alt';
const FOLDER = './assets/';
const BERLIN = 3;
const BISHER = new Set((param.get('bisher') ?? '').split(','));   // &bisher=laub,seite,sektor,ecken,schatten schaltet einzelne Beschleunigungen ab, zum Vergleichen auf dem Gerät
const KARTE = { x0: -1640, x1: 1640, z0: -760, z1: 1240 };

export const zustand = { laedt: false };
// Karte 2 hat keine alte Fassung: auch ?grafik=alt lädt den Teufelsberg neu
export const neu = karte => !!KARTEN[karte] && (karte !== BERLIN || !ALT);
// Sichtweite und Nahgrenze der Kamera je Karte (alte Karten wie bisher)
export const sicht = (karte, istNeu) => istNeu ? beschreibung(karte) : null;
// Eigene Schalter, damit Schatten und geplante Hochhäuser der alten Karten unberührt bleiben.
export const vorgaben = { schattenNeu: true, skylineNeu: false };
export const schluessel = (name, istNeu) => istNeu ? { shadow: 'schattenNeu', skyline: 'skylineNeu' }[name] : name;

// ---------------------------------------------------------------- Renderer

// Der Tiefenpuffer-Modus ist je WebGL-Kontext fest. Beim Wechsel zwischen alter und neuer Grafik gibt es darum eine
// frische Zeichenfläche; das räumt auch den kompletten Texturspeicher der anderen Karte.
export function renderer(bisher, leinwand, istNeu, handy, bilder) {
  if (bisher && bisher.userData.neu === istNeu) return bisher;
  if (bisher) {
    if (bisher.userData.neu !== null) { for (const t of Object.values(bilder)) t?.isTexture && t.dispose(); bisher.dispose(); bisher.forceContextLoss(); }
    bisher.userData.neu = null;                             // verbraucht: scheitert der Nachfolger, braucht der nächste Versuch wieder eine frische Fläche
    const frisch = leinwand.cloneNode(false);
    leinwand.replaceWith(frisch); leinwand = frisch;
  }
  const r = istNeu
    ? new WebGLRenderer({ canvas: leinwand, antialias: true, alpha: false, stencil: false, powerPreference: 'high-performance' })
    : new WebGLRenderer({ canvas: leinwand, antialias: !handy, logarithmicDepthBuffer: true, powerPreference: 'high-performance' });
  r.userData = { neu: istNeu };
  r.shadowMap.type = PCFShadowMap; r.shadowMap.autoUpdate = false;
  if (istNeu) {
    r.toneMapping = { aces: ACESFilmicToneMapping, agx: AgXToneMapping, aus: NoToneMapping }[param.get('ton')] ?? AgXToneMapping;
    r.toneMappingExposure = +param.get('licht') || .5;
    r.info.autoReset = false;
    leinwand.addEventListener('webglcontextrestored', () => location.reload());
    const setzen = r.state.setMaterial; r.state.setMaterial = (m, gespiegelt) => { setzen(m, gespiegelt); if (nurVorn) r.state.enable(r.getContext().CULL_FACE); };
  }
  return r;
}
// Die Rückseite einer Hauswand oder eines Dachs sieht man nur in offenen Hallen und Durchgängen, also nur von nahem (gezählt an 2500 Orten: 0,09 % der Pixel).
// Bei Häuserblöcken, die mehr als 80 m entfernt sind, fällt sie weg. Das spart dem Grafikchip rund 8 %. Geschaltet wird hinter three.js: kein Material, kein Shader doppelt
let nurVorn = false;
function rueckseitenNurNah(netz) {
  const kasten = netz.geometry.boundingBox.clone().applyMatrix4(netz.matrixWorld);
  netz.onBeforeRender = (r, szene, kamera) => { nurVorn = kasten.distanceToPoint(kamera.position) > 80; };
  netz.onAfterRender = () => { nurVorn = false; };
}

// ---------------------------------------------------------------- Dateien

let inhalt;
const speicher = { bytes: 0, gepackt: 0 };                    // geschätzter Texturspeicher der neuen Karte
const vermisst = new Set();                                   // Bilder, für die es auf diesem Gerät keine lesbare Fassung gibt
let geladen = [];                                             // alle Bilder der Karte im Bau: entsorgen() gibt sie frei, auch die ohne Platz in der Szene
const merke = (b, h, byteJePixel, mips) => { speicher.bytes += b * h * byteJePixel * (mips ? 4 / 3 : 1); };
const inhaltLesen = async () => { inhalt ??= await fetch(FOLDER + 'inhalt.json').then(a => a.ok ? a.json() : {}).catch(() => ({})); };
const geholt = new Set();                                     // Dateien, die der Bau der Karte geladen hat (Budget je Karte, test/teufelsberg.cjs)
async function holen(name) {
  await inhaltLesen();
  const gezippt = name + '.gz' in inhalt;
  if (!gezippt && !(name in inhalt)) return null;
  geholt.add(name + (gezippt ? '.gz' : ''));
  const a = await fetch(FOLDER + name + (gezippt ? '.gz' : ''));
  if (!a.ok) throw Error(name + ': ' + a.status);
  return gezippt ? new Response(a.body.pipeThrough(new DecompressionStream('gzip'))) : a;
}
const json = async name => (await holen(name))?.json() ?? null;
// Liegt die Datei im Bau (auch gezippt oder als gepacktes Bild)? Für Bilder, die eine Lieferung weglassen darf, ohne dass sie als Platzhalter zählen
const vorhanden = async name => { await inhaltLesen(); const b = name.replace(/\.\w+$/, '.bin'); return [name, name + '.gz', b, b + '.gz'].some(n => n in inhalt); };
// Dasselbe ohne Warten (Duisburg-Nord): erst nach dem ersten holen/json gültig (inhalt.json gelesen)
const da = name => !!inhalt && [name, name.replace(/\.\w+$/, '.bin')].some(n => n in inhalt || n + '.gz' in inhalt);

// Bild laden, sofort auf die Grafikkarte schieben und den entpackten Speicher freigeben.
async function bildTextur(w4, name, { farbe = true, wrap = RepeatWrapping, aniso = 4, mips = true, halb = false } = {}) {
  const einstellen = t => { geladen.push(t); t.userData.gezaehlt = 1; t.flipY = false; t.wrapS = t.wrapT = wrap; t.colorSpace = farbe ? SRGBColorSpace : NoColorSpace; t.anisotropy = aniso; t.minFilter = mips ? LinearMipmapLinearFilter : LinearFilter; t.magFilter = LinearFilter; t.needsUpdate = true; t.name = name; w4.initTexture(t); return t; };
  const gepackt = name.replace(/\.\w+$/, '.bin');
  await inhaltLesen();
  if ((gepackt in inhalt || gepackt + '.gz' in inhalt) && !param.has('jpg') && w4.extensions.has('WEBGL_compressed_texture_astc')) try {
    const roh = await (await holen(gepackt)).arrayBuffer(), [kennung, block, b, h, n] = new Uint32Array(roh, 0, 5), stufen = [];
    if (kennung === 0x4d545341) {
      for (let i = 0, o = 20, w = b, v = h; i < n; i++) {
        const l = Math.ceil(w / block) * Math.ceil(v / block) * 16; stufen.push({ data: new Uint8Array(roh, o, l), width: w, height: v });
        o += l; w = Math.max(1, w >> 1); v = Math.max(1, v >> 1);
      }
      const t = new CompressedTexture(stufen, b, h, block === 8 ? RGBA_ASTC_8x8_Format : RGBA_ASTC_4x4_Format);
      // iOS: Über texStorage2D bleiben die kleineren Stufen gepackter sRGB-Bilder schwarz (gesehen im Simulator mit iOS 26.5). Während des Hochladens
      // als Video gekennzeichnet legt Three.js 0.180 jede Stufe einzeln an, das geht überall. Danach ist es wieder ein gewöhnliches Bild.
      t.isVideoTexture = true; t.update = () => {}; einstellen(t); delete t.isVideoTexture; delete t.update;
      speicher.bytes += roh.byteLength; t.userData.groesse = [b, h]; t.mipmaps = []; speicher.gepackt++;
      return t;
    }
  } catch (e) { console.warn('Berlin: ' + gepackt + ' nicht lesbar, nehme das JPG. ' + e.message); }
  const antwort = await holen(name).catch(() => null);
  if (!antwort) { vermisst.add(name); return null; }        // weder gepackt noch als JPG da, zum Beispiel iPhone-Bau auf einem Intel-Mac
  const blob = await antwort.blob();
  const opt = { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' };
  let bild = await createImageBitmap(blob, opt);
  if (halb) {
    const klein = await createImageBitmap(blob, { ...opt, resizeWidth: bild.width >> 1, resizeHeight: bild.height >> 1, resizeQuality: 'high' });
    bild.close(); bild = klein;
  }
  const t = new Texture(bild); t.generateMipmaps = mips; einstellen(t);
  merke(bild.width, bild.height, 4, mips);
  t.userData.groesse = [bild.width, bild.height];
  bild.close();
  return t;
}

// ---------------------------------------------------------------- Gemeinsame Shader-Teile

const U = {                                       // von allen Materialien geteilt
  horizont: { value: null }, hell: { value: 1.28 }, dunst: { value: new Vector4(.000105, 420, 2600, 0) },
  kontrast: { value: .42 }, zeit: { value: 0 }, korn: { value: .016 }, sonneNord: { value: new Vector3() }
};
const BILDTON = `
uniform sampler2D uHorizont; uniform float uHell, uKontrast, uZeit, uKorn; uniform vec4 uDunst;
float rausch(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 sRgb(vec3 c){ return mix(pow(max(c,0.),vec3(.41666))*1.055-.055, c*12.92, step(c,vec3(.0031308))); }
vec3 himmelTon(vec3 c){ c*=uHell; c=c*(1.+c*.16)/(1.+c*.22); return clamp(sRgb(c),0.,1.); }
vec3 look(vec3 c){ c=clamp(c,0.,1.); c=mix(c,c*c*(3.-2.*c),uKontrast); float l=dot(c,vec3(.2126,.7152,.0722)); return clamp(mix(vec3(l),c,1.12),0.,1.); }
vec3 koernung(vec3 c, vec2 px){ return c+(rausch(px+fract(uZeit)*61.)-.5)*uKorn; }
vec3 horizontFarbe(vec3 d){ return himmelTon(texture2D(uHorizont, vec2(atan(d.x,-d.z)*.1591549+.5,.5)).rgb); }
// Dunst, der nach oben dünner wird und weit draußen in den Horizont übergeht. uDunst.w = Dichte auf Höhe der Kamera, je Bild einmal gerechnet (zeichnen)
float dunst(vec3 von, vec3 bis){
  vec3 d=bis-von; float l=length(d), k=d.y/uDunst.y, w=abs(k)<.001 ? 1. : (1.-exp(-k))/k;
  float f=l/uDunst.z, t=uDunst.x*l*uDunst.w*w+f*f*f*f*f;
  return 1.-exp(-t);
}`;
const FOG_ERSATZ = `
gl_FragColor.rgb=look(gl_FragColor.rgb);
#ifndef OHNE_DUNST
{ float schleier=dunst(cameraPosition,vWelt); gl_FragColor.rgb=mix(gl_FragColor.rgb, look(horizontFarbe(vWelt-cameraPosition))*mix(vec3(.86,.95,1.05),vec3(1.),schleier), schleier); }   // dünner Dunst ist bläulich, am Horizont geht er in den Himmel über
#endif
gl_FragColor.rgb=koernung(gl_FragColor.rgb,gl_FragCoord.xy);`;
const einheitlich = { uHorizont: U.horizont, uHell: U.hell, uDunst: U.dunst, uKontrast: U.kontrast, uZeit: U.zeit, uKorn: U.korn };

const ecken = (s, vKopf, vVor, vNach) => {
  s.vertexShader = s.vertexShader
    .replace('#include <common>', '#include <common>\nvarying vec3 vWelt; uniform float uZeit;\n' + vKopf)
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + vVor)
    .replace('#include <project_vertex>', `vec4 wp_=vec4(transformed,1.);
#ifdef USE_INSTANCING
wp_=instanceMatrix*wp_;
#endif
wp_=modelMatrix*wp_; ${vNach}
vWelt=wp_.xyz; vec4 mvPosition=viewMatrix*wp_; gl_Position=projectionMatrix*mvPosition;`);
};
// Alles, was eine Ecke an die Pixel weitergibt, muss der Grafikchip zwischenspeichern, und hier sind es Hunderttausende Ecken je Bild. three.js reicht dieselbe
// Texturstelle bis zu fünfmal durch, dazu den Blickstrahl und die Stelle im Schattenbild. Eine Texturstelle genügt, der Rest folgt je Pixel aus vWelt.
// Das spart rund 10 % der Zeit je Bild und ändert nichts am Aussehen. Voraussetzung: Alle Bilder eines Materials liegen gleich (kein eigenes repeat je Bild)
const tausche = (q, a, b) => { if (!q.includes(a)) throw Error('three.js passt nicht: ' + a); return q.replace(a, b); };
const wenigerJeEcke = s => {
  let ecke = ShaderChunk.uv_pars_vertex, pixel = ShaderChunk.uv_pars_fragment;
  for (const u of ['vNormalMapUv', 'vRoughnessMapUv', 'vMetalnessMapUv', 'vAoMapUv']) {
    const alt = `varying vec2 ${u};`, oderAlt = neu => `\n#ifdef USE_MAP\n${neu}\n#else\n${alt}\n#endif\n`;
    ecke = tausche(ecke, alt, oderAlt(`vec2 ${u};`)); pixel = tausche(pixel, alt, oderAlt(`#define ${u} vMapUv`));
  }
  let v = tausche(s.vertexShader, '#include <uv_pars_vertex>', ecke), f = tausche(s.fragmentShader, '#include <uv_pars_fragment>', pixel);
  v = tausche(tausche(v, 'varying vec3 vViewPosition;', ''), 'vViewPosition = - mvPosition.xyz;', '');
  f = tausche(f, 'varying vec3 vViewPosition;', '#define vViewPosition (mat3(viewMatrix)*(cameraPosition-vWelt))');
  v = tausche(tausche(v, '#include <shadowmap_pars_vertex>', ''), '#include <shadowmap_vertex>', '');
  f = tausche(f, '#include <shadowmap_pars_fragment>', tausche(ShaderChunk.shadowmap_pars_fragment, 'varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];', 'uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ];'));
  f = tausche(f, '#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n#ifdef FLAT_SHADED\nvec3 flaeche_=normal;\n#else\nvec3 flaeche_=normalize(vNormal);\n#endif');
  s.fragmentShader = tausche(f, 'vDirectionalShadowCoord[ i ]', '(directionalShadowMatrix[ i ]*vec4(vWelt+inverseTransformDirection(flaeche_,viewMatrix)*directionalLightShadow.shadowNormalBias,1.))');
  s.vertexShader = v;
};
// Schatten: three.js holt je Pixel 17 gepackte Tiefenwerte und vergleicht sie selbst. Der Grafikchip kann das in einem Schritt für vier Nachbarn zugleich,
// fünf solche Proben sehen genauso aus und sparen 6 %. 16 Bit reichen: Die Lampe überblickt 1120 m, ein Schritt sind knapp 2 cm. Jedes iPhone kann sie weich mischen
const SCHATTENBILD = { value: null };
// Kennung der Karte, die gerade gebaut wird: Teil jedes Shader-Schlüssels, weil der Shadertext Umgebungslicht und Belichtung der Karte enthält
let kennung = 'berlin';
function schattenbildAnlegen(r, licht) {
  const n = licht.shadow.mapSize.x, tiefe = SCHATTENBILD.value = new DepthTexture(n, n, UnsignedShortType);
  tiefe.compareFunction = LessEqualCompare; tiefe.minFilter = tiefe.magFilter = LinearFilter;
  licht.shadow.map = new WebGLRenderTarget(n, n, { depthTexture: tiefe, format: RedFormat, minFilter: NearestFilter, magFilter: NearestFilter });
  r.initRenderTarget(licht.shadow.map);                                   // sonst fehlt das Bild beim ersten Zeichnen ohne Schatten
}
const hartverglichen = s => {
  s.uniforms.uSchattenbild = SCHATTENBILD;
  s.fragmentShader = tausche(tausche(s.fragmentShader, 'getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, ', 'schattenwert( directionalLightShadow.shadowBias, '),
    '#include <common>', `#include <common>
uniform highp sampler2DShadow uSchattenbild;
float schattenwert(float nach, vec4 ort){
  vec3 q=ort.xyz; q.z+=nach; if(q.x<0.||q.x>1.||q.y<0.||q.y>1.||q.z>1.) return 1.;
  vec3 w=vec3(.9,-.9,0.)/float(textureSize(uSchattenbild,0).x);
  return .2*(texture(uSchattenbild,q)+texture(uSchattenbild,q+w.xxz)+texture(uSchattenbild,q+w.yxz)+texture(uSchattenbild,q+w.xyz)+texture(uSchattenbild,q+w.yyz));
}`);
};
// Was für alle Pixel gleich gerechnet wird, steht hier fertig bereit: die Umgebungshelligkeit nach Richtung, die Farbentwicklung (AgX, sRGB, Bildlook) als
// Farbtabelle und die Dunstfarbe als Streifen. Spart rund 20 % der Zeit je Bild, das Bild bleibt gleich
const FERTIG = { tonbild: { value: null }, dunstfarbe: { value: null }, rund: '' };
// Umgebungshelligkeit als Kugelfunktion 3. Grades, 16 Farben. Entspricht dem Umgebungsbild, wie three.js es für ganz raue Flächen weichzeichnet (0,582 rad)
function umgebungAlsFunktion(werte, breite, hoehe) {
  const N = [.282095, .488603, .488603, .488603, 1.092548, 1.092548, .315392, 1.092548, .546274, .590044, 2.890611, .457046, .373176, .457046, 1.445306, .590044];
  const form = (x, y, z) => [1, y, z, x, x * y, y * z, 3 * z * z - 1, x * z, x * x - y * y, y * (3 * x * x - y * y), x * y * z, y * (5 * z * z - 1), z * (5 * z * z - 3), x * (5 * z * z - 1), z * (x * x - y * y), x * (x * x - 3 * y * y)];
  const c = N.map(() => [0, 0, 0]);
  for (let j = 0; j < hoehe; j++) {
    const el = (.5 - (j + .5) / hoehe) * Math.PI, raum = Math.cos(el) * (Math.PI / hoehe) * (2 * Math.PI / breite);
    for (let i = 0; i < breite; i++) {
      const a = ((i + .5) / breite - .5) * 2 * Math.PI, f = form(Math.cos(el) * Math.cos(a), Math.sin(el), Math.cos(el) * Math.sin(a)), q = (j * breite + i) * 4;
      for (let n = 0; n < 16; n++) for (let k = 0; k < 3; k++) c[n][k] += DataUtils.fromHalfFloat(werte[q + k]) * f[n] * N[n] * raum;
    }
  }
  const grad = n => n === 0 ? 0 : n < 4 ? 1 : n < 9 ? 2 : 3;
  const v = c.map((w, n) => `vec3(${w.map(x => (x * N[n] * Math.exp(-grad(n) * (grad(n) + 1) * .582 * .582 / 2)).toFixed(6)).join(',')})`);
  FERTIG.rund = `vec3 umgebung(vec3 n){ float x=n.x, y=n.y, z=n.z, xx=x*x, yy=y*y, zz=z*z;
 return max(${v[0]}+${v[1]}*y+${v[2]}*z+${v[3]}*x+${v[4]}*(x*y)+${v[5]}*(y*z)+${v[6]}*(3.*zz-1.)+${v[7]}*(x*z)+${v[8]}*(xx-yy)
  +${v[9]}*(y*(3.*xx-yy))+${v[10]}*(x*y*z)+${v[11]}*(y*(5.*zz-1.))+${v[12]}*(z*(5.*zz-3.))+${v[13]}*(x*(5.*zz-1.))+${v[14]}*(z*(xx-yy))+${v[15]}*(x*(xx-3.*yy)),0.); }`;
}
// AgX wie in three.js, dahinter sRGB und look(). Eingang der Tabelle ist der logarithmische Farbwert, dort ist alles glatt
const AGX_EIN = [[.856627153315983, .137318972929847, .11189821299995], [.0951212405381588, .761241990602591, .0767994186031903], [.0482516061458583, .101439036467562, .811302368396859]];
const AGX_AUS = [[1.1271005818144368, -.1413297634984383, -.14132976349843826], [-.11060664309660323, 1.157823702216272, -.11060664309660294], [-.016493938717834573, -.016493938717834257, 1.2519364065950405]];
const REC_EIN = [[.6274, .0691, .0164], [.3293, .9195, .088], [.0433, .0113, .8956]], REC_AUS = [[1.6605, -.1246, -.0182], [-.5876, 1.1329, -.1006], [-.0728, -.0083, 1.1187]];   // Spalten, wie in GLSL
const mal = (m, v) => [0, 1, 2].map(z => m[0][z] * v[0] + m[1][z] * v[1] + m[2][z] * v[2]), TABELLE = 33;
function tonbildAnlegen() {
  const n = TABELLE, d = new Uint16Array(n * n * n * 4), k1 = x => Math.min(1, Math.max(0, x)), kontrast = U.kontrast.value;
  const kurve = x => 15.5 * x ** 6 - 40.14 * x ** 5 + 31.96 * x ** 4 - 6.868 * x ** 3 + .4298 * x * x + .1191 * x - .00232;
  for (let b = 0, i = 0; b < n; b++) for (let g = 0; g < n; g++) for (let r = 0; r < n; r++, i += 4) {
    const f = mal(REC_AUS, mal(AGX_AUS, [r, g, b].map(x => kurve(x / (n - 1)))).map(x => Math.max(0, x) ** 2.2)).map(x => { x = k1(x); x = k1(x <= .0031308 ? x * 12.92 : x ** .41666 * 1.055 - .055); return x + (x * x * (3 - 2 * x) - x) * kontrast; });
    const l = f[0] * .2126 + f[1] * .7152 + f[2] * .0722; for (let k = 0; k < 3; k++) d[i + k] = DataUtils.toHalfFloat(k1(l + (f[k] - l) * 1.12)); d[i + 3] = 15360;
  }
  const t = new Data3DTexture(d, n, n, n); t.type = HalfFloatType; t.minFilter = t.magFilter = LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true; return t;
}
// look(horizontFarbe(d)) fertig nach Himmelsrichtung. Die Stelle im Streifen kommt aus x/(|x|+|z|) statt aus dem Winkel, das erspart dem Chip atan
function dunstfarbeAnlegen(daten) {
  const n = 256, d = new Uint16Array(n * 4), k1 = x => Math.min(1, Math.max(0, x)), kontrast = U.kontrast.value, farbe = new Color(), von = i => farbe.setRGB(...[0, 1, 2].map(k => daten[((i % 64 + 64) % 64) * 4 + k] / 255), SRGBColorSpace).toArray();
  for (let i = 0; i < n; i++) {
    const t = (i + .5) / n * 4 - 1, a = t < 1 ? t : 2 - t, u = (Math.atan2(a, (t < 1 ? 1 : -1) * (1 - Math.abs(a))) / (2 * Math.PI) + .5) * 64 - .5, i0 = Math.floor(u), p = von(i0), q = von(i0 + 1);
    const f = p.map((x, k) => { let c = (x + (q[k] - x) * (u - i0)) * U.hell.value; c = c * (1 + c * .16) / (1 + c * .22); c = k1(c <= .0031308 ? c * 12.92 : c ** .41666 * 1.055 - .055); return c + (c * c * (3 - 2 * c) - c) * kontrast; });
    const l = f[0] * .2126 + f[1] * .7152 + f[2] * .0722; for (let k = 0; k < 3; k++) d[i * 4 + k] = DataUtils.toHalfFloat(k1(l + (f[k] - l) * 1.12)); d[i * 4 + 3] = 15360;
  }
  const t = new DataTexture(d, n, 1, RGBAFormat, HalfFloatType); t.wrapS = RepeatWrapping; t.minFilter = t.magFilter = LinearFilter; t.needsUpdate = true; return t;
}
const vorgerechnet = (s, matt, belichtung) => {
  const spalten = [0, 1, 2].map(i => mal(AGX_EIN, REC_EIN[i]).map(x => (x * belichtung).toFixed(8)).join(','));
  s.uniforms.uTonbild = FERTIG.tonbild; s.uniforms.uDunstfarbe = FERTIG.dunstfarbe;
  let f = tausche(s.fragmentShader, '#include <common>', `#include <common>
uniform highp sampler3D uTonbild; uniform sampler2D uDunstfarbe;
vec3 dunstfarbe(vec3 d){ float a=d.x/max(abs(d.x)+abs(d.z),1e-4); return texture2D(uDunstfarbe,vec2((d.z<0.?a:2.-a)*.25+.25,.5)).rgb; }
${FERTIG.rund}
vec3 tonbild(vec3 c){ c=clamp((log2(max(mat3(${spalten.join(',')})*c,1e-10))+12.47393)/16.5,0.,1.); return texture(uTonbild,c*${((TABELLE - 1) / TABELLE).toFixed(8)}+${(.5 / TABELLE).toFixed(8)}).rgb; }`);
  f = tausche(f, '#include <lights_fragment_maps>', `
{ vec3 rund_=umgebung(inverseTransformDirection(geometryNormal,viewMatrix))*envMapIntensity; iblIrradiance+=PI*rund_;
${matt ? ' radiance+=rund_;' : ` float matt_=smoothstep(.7,.8,material.roughness); if(matt_<1.) rund_=mix(getIBLRadiance(geometryViewDir,geometryNormal,material.roughness),rund_,matt_); radiance+=rund_;`} }`);
  f = tausche(tausche(f, '#include <tonemapping_fragment>', ''), '#include <colorspace_fragment>', '');
  s.fragmentShader = tausche(tausche(f, 'gl_FragColor.rgb=look(gl_FragColor.rgb);', 'gl_FragColor.rgb=tonbild(gl_FragColor.rgb);'), 'look(horizontFarbe(vWelt-cameraPosition))', 'dunstfarbe(vWelt-cameraPosition)');
};
// Hängt Weltposition, Höhendunst, Bildlook und eigene Stücke in ein Standardmaterial ein.
function veredeln(m, { kopf = '', farbe = '', rauheit = '', normale = '', ende = '', gebacken = '', verdeckung = '', eckenfarbe = true, vKopf = '', vVor = '', vNach = '', uniforms = {}, name }) {
  const matt = m.roughness >= .8 && !m.roughnessMap;                      // ohne Spiegelung: Das Umgebungslicht kommt ganz aus umgebung()
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, einheitlich, uniforms);
    ecken(s, vKopf, vVor, vNach);
    let licht = ShaderChunk.lights_fragment_begin;
    if (gebacken) licht = licht.replace('directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap', 'directLight.color *= ( directLight.visible && receiveShadow ) ? schattenMitBild( getShadow( directionalShadowMap')
      .replace('vDirectionalShadowCoord[ i ] ) : 1.0', `vDirectionalShadowCoord[ i ] ), ${gebacken} ) : 1.0`);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWelt;\n' + BILDTON + '\nfloat schattenMitBild(float s, float g){ return 1.-(1.-s)*(1.-g)*.6; }\n' + kopf)
      .replace('#include <color_fragment>', (eckenfarbe ? '#include <color_fragment>\n' : '') + farbe)
      .replace('#include <aomap_fragment>', verdeckung ? ShaderChunk.aomap_fragment.replace('texture2D( aoMap, vAoMapUv ).r', verdeckung) : '#include <aomap_fragment>')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + rauheit)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + normale)
      .replace('#include <lights_fragment_begin>', licht)
      .replace('#include <opaque_fragment>', ende + '\n#include <opaque_fragment>')
      .replace('#include <fog_fragment>', FOG_ERSATZ);
    if (!BISHER.has('ecken')) wenigerJeEcke(s); if (!BISHER.has('schatten')) hartverglichen(s); if (FERTIG.tonbild.value) vorgerechnet(s, matt, FERTIG.belichtung);
  };
  const k = kennung; m.customProgramCacheKey = () => k + '-' + name + (matt ? '-matt' : '');
  return m;
}
// Fremde Objekte in die Bildkette der Karte einpassen (Drohnenmodell der Außenansicht): gleiches Licht, gleicher Bildton, gleicher Schatten wie die Stadt
export const einpassen = (m, name) => veredeln(m, { name });

// ---------------------------------------------------------------- Himmel und Licht

function sonnenRichtung({ azimut, hoehe }) {
  const a = azimut * Math.PI / 180, h = hoehe * Math.PI / 180;
  return new Vector3(Math.sin(a) * Math.cos(h), Math.sin(h), -Math.cos(a) * Math.cos(h));
}

let himmelRoh = null;
// Umgebung nur für einen Waldsee (Prüfung A4): Der Himmel des Spiels bis zum Horizont ergab auf dem Teufelssee einen hellen Streifen, wo in Wirklichkeit
// der dunkle Uferwald spiegelt. Vom Horizont bis etwa 10° (je Richtung 7–13°, weich auslaufend) ein dunkles Waldband, darunter dunkles Ufer
function seeUmgebung(w4) {
  if (!himmelRoh) return null;
  const { aus, breite, hoehe } = himmelRoh, neu = new Uint16Array(aus), wald = [.030, .040, .022], ufer = [.022, .026, .016];
  for (let j = 0; j < hoehe; j++) {
    const el = 90 - (j + .5) / hoehe * 180;
    for (let i = 0; i < breite; i++) {
      const a = i / breite * 2 * Math.PI, oben = 10 + 2.2 * Math.sin(a * 3 + .7) + 1.3 * Math.sin(a * 7 + 2.1) + .6 * Math.sin(a * 17), f = el < 0 ? 1 : Math.min(1, Math.max(0, (oben - el) / 2.5));
      if (!f) continue; const p = (j * breite + i) * 4, c = el < 0 ? ufer : wald;
      for (let k = 0; k < 3; k++) neu[p + k] = DataUtils.toHalfFloat(DataUtils.fromHalfFloat(aus[p + k]) * (1 - f) + c[k] * f);
    }
  }
  const equi = new DataTexture(neu, breite, hoehe, RGBAFormat, HalfFloatType);
  equi.mapping = EquirectangularReflectionMapping; equi.minFilter = equi.magFilter = LinearFilter; equi.flipY = true; equi.needsUpdate = true;
  const pm = new PMREMGenerator(w4), ziel = pm.fromEquirectangular(equi); pm.dispose(); equi.dispose(); merke(ziel.width, ziel.height, 8, false);
  return ziel;
}
async function himmelBauen(w4, szene, sonne, bilder, boden = [.36, .35, .325]) {
  const meta = await json('himmel/himmel.json'), uSonne = meta?.sonne?.u ?? .5;
  let tex = await bildTextur(w4, 'himmel/himmel.jpg', { wrap: RepeatWrapping, mips: false, aniso: 1 }), streifen;
  const az = sonne.azimut / 360;
  // Schmaler Farbstreifen knapp über dem Horizont, nach Himmelsrichtung sortiert: daraus kommt die Dunstfarbe.
  const c = document.createElement('canvas'); c.width = 64; c.height = 1;
  const x = c.getContext('2d', { willReadFrequently: true });
  if (tex) {
    const bild = await createImageBitmap(await (await holen('himmel/himmel.jpg')).blob());
    x.imageSmoothingQuality = 'high';
    const hoch = bild.height, oben = Math.round(hoch * .478), dick = Math.round(hoch * .016);
    const klein = document.createElement('canvas'); klein.width = 64; klein.height = 4;
    klein.getContext('2d').drawImage(bild, 0, oben, bild.width, dick, 0, 0, 64, 4);
    x.drawImage(klein, 0, 0, 64, 4, 0, 0, 64, 1); bild.close();
  } else { tex = bilder.citySky ?? bilder.sky; x.fillStyle = '#a8b2c5'; x.fillRect(0, 0, 64, 1); }
  const px = x.getImageData(0, 0, 64, 1).data, daten = new Uint8Array(256);
  for (let i = 0; i < 64; i++) {                  // Texel i = Azimut i/64 - 180 Grad; geglättet über Nachbarn
    const u = ((i + .5) / 64 - .5) - az + uSonne;
    for (let k = 0; k < 3; k++) {
      let s = 0; for (let n = -3; n <= 3; n++) s += px[(((Math.floor(u * 64) + n) % 64 + 64) % 64) * 4 + k];
      daten[i * 4 + k] = s / 7;
    }
    daten[i * 4 + 3] = 255;
  }
  streifen = new DataTexture(daten, 64, 1, RGBAFormat); streifen.colorSpace = SRGBColorSpace;
  streifen.wrapS = RepeatWrapping; streifen.minFilter = streifen.magFilter = LinearFilter; streifen.needsUpdate = true;
  U.horizont.value = streifen;

  const kuppel = new Mesh(new SphereGeometry(1, 48, 24), new ShaderMaterial({
    side: BackSide, depthWrite: false, depthTest: true, toneMapped: false,
    uniforms: { ...einheitlich, bild: { value: tex }, dreh: { value: uSonne - az } },
    vertexShader: 'varying vec3 vR; void main(){ vR=position; vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.); gl_Position=p.xyww; }',
    fragmentShader: `varying vec3 vR; uniform sampler2D bild; uniform float dreh; ${BILDTON}
void main(){ vec3 d=normalize(vR); float v=asin(clamp(d.y,-1.,1.))*.3183099+.5;
 vec3 c=himmelTon(texture2D(bild, vec2(atan(d.x,-d.z)*.1591549+dreh, max(v,.5))).rgb);
 c=mix(horizontFarbe(d),c,smoothstep(.0,.055,d.y));
 gl_FragColor=vec4(koernung(look(c),gl_FragCoord.xy),1.); }`
  }));
  kuppel.frustumCulled = false; kuppel.renderOrder = 50; kuppel.name = 'himmel';
  szene.add(kuppel);

  // Umgebungslicht: Sonne an die Stelle aus boden.json rollen, untere Hälfte = von der Sonne beschienener Stadtboden
  const hdr = await holen('himmel/umgebung.hdr');
  let breite = 64, hoehe = 32, quelle = null;
  if (hdr) { const d = new HDRLoader().setDataType(FloatType).parse(await hdr.arrayBuffer()); breite = d.width; hoehe = d.height; quelle = d.data; }
  const aus = new Uint16Array(breite * hoehe * 4), uEnv = (sonne.azimut - 90) / 360 + .5, versatz = Math.round((uSonne - uEnv) * breite);
  for (let j = 0; j < hoehe; j++) {
    const el = 90 - (j + .5) / hoehe * 180, unten = Math.min(1, Math.max(0, (1 - el) / 5));
    for (let i = 0; i < breite; i++) {
      const p = (j * breite + i) * 4, q = (j * breite + ((i + versatz) % breite + breite) % breite) * 4;
      for (let k = 0; k < 3; k++) {
        const h = quelle ? Math.min(6, quelle[q + k]) : [.34, .42, .6][k];
        aus[p + k] = DataUtils.toHalfFloat(h * (1 - unten) + boden[k] * unten);
      }
      aus[p + 3] = DataUtils.toHalfFloat(1);
    }
  }
  himmelRoh = { aus, breite, hoehe };             // für eigene Umgebungen einzelner Flächen (Teufelssee)
  const equi = new DataTexture(aus, breite, hoehe, RGBAFormat, HalfFloatType);
  equi.mapping = EquirectangularReflectionMapping; equi.minFilter = equi.magFilter = LinearFilter; equi.flipY = true; equi.needsUpdate = true;
  const pm = new PMREMGenerator(w4), ziel = pm.fromEquirectangular(equi);
  pm.dispose(); equi.dispose();
  szene.environment = ziel.texture; szene.environmentIntensity = 1.4;
  FERTIG.tonbild.value = null; if (w4.toneMapping === AgXToneMapping && !BISHER.has('licht')) { umgebungAlsFunktion(aus, breite, hoehe); FERTIG.tonbild.value = tonbildAnlegen(); FERTIG.dunstfarbe.value = dunstfarbeAnlegen(daten); FERTIG.belichtung = w4.toneMappingExposure; }
  merke(ziel.width, ziel.height, 8, false);
  return () => { ziel.dispose(); streifen.dispose(); FERTIG.tonbild.value?.dispose(); FERTIG.dunstfarbe.value?.dispose(); };
}

// ---------------------------------------------------------------- Boden

// R = Asphalt, G = Gras, B = Pflaster, alle auf Mittelwert 0.5 gebracht
function detailTextur(w4, bilder) {
  const N = 512, lies = (bild, mal) => {
    const c = document.createElement('canvas'); c.width = c.height = N;
    const x = c.getContext('2d', { willReadFrequently: true });
    if (mal) mal(x); else x.drawImage(bild, 0, 0, N, N);
    const d = x.getImageData(0, 0, N, N).data, g = new Float32Array(N * N);
    for (let i = 0; i < g.length; i++) g[i] = (d[i * 4] * .3 + d[i * 4 + 1] * .59 + d[i * 4 + 2] * .11) / 255;
    // grobe Helligkeitsflecken abziehen, sonst sieht man die Kachelung
    const M = 16, S = N / M, w = new Float32Array(M * M);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) w[(j / S | 0) * M + (i / S | 0)] += g[j * N + i] / (S * S);
    let streu = 0;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const a = i / S - .5, b = j / S - .5, i0 = Math.floor(a), j0 = Math.floor(b), fa = a - i0, fb = b - j0, m = (u, v) => w[((v + M) % M) * M + (u + M) % M];
      const grob = (m(i0, j0) * (1 - fa) + m(i0 + 1, j0) * fa) * (1 - fb) + (m(i0, j0 + 1) * (1 - fa) + m(i0 + 1, j0 + 1) * fa) * fb;
      g[j * N + i] = g[j * N + i] / Math.max(.02, grob) - 1; streu += g[j * N + i] ** 2;
    }
    return [g, Math.sqrt(streu / g.length)];
  };
  const pflaster = x => {
    let s = 7; const z = () => (s = s * 16807 % 2147483647) / 2147483647;
    x.fillStyle = '#6b6864'; x.fillRect(0, 0, N, N);
    for (let j = 0; j < 8; j++) for (let i = 0; i < 8; i++) {
      const h = 138 + z() * 22; x.fillStyle = `rgb(${h},${h},${h})`; x.fillRect(i * 64 + 1.5, j * 64 + 1.5, 61, 61);
      for (let k = 0; k < 130; k++) { x.fillStyle = z() < .5 ? '#00000018' : '#ffffff18'; x.fillRect(i * 64 + 2 + z() * 58, j * 64 + 2 + z() * 58, 1 + z() * 2, 1 + z() * 2); }
    }
  };
  const teile = [lies(bilder.pavement.image), lies(bilder.grass.image), lies(null, pflaster)], d = new Uint8Array(N * N * 4);
  for (let i = 0; i < N * N; i++) { for (let k = 0; k < 3; k++) d[i * 4 + k] = Math.max(0, Math.min(255, 127.5 + teile[k][0][i] / teile[k][1] * 34)); d[i * 4 + 3] = 255; }
  const t = new DataTexture(d, N, N, RGBAFormat);
  t.wrapS = t.wrapT = RepeatWrapping; t.generateMipmaps = true; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.anisotropy = 4; t.needsUpdate = true;
  merke(N, N, 4, true);
  return t;
}

const LUFTBILD = `
uniform sampler2D uBild, uDetail; uniform vec4 uRect; // x0, z0, 1/breite, 1/tiefe
float gGebacken;
vec2 bildUv(vec2 p){ return vec2((p.x-uRect.x)*uRect.z, 1.-(p.y-uRect.y)*uRect.w); }
// Schatten im Luftbild sind blaustichig und zugelaufen: aufhellen und entfärben, damit sie zum echten Licht passen
vec3 entschattet(vec3 c, float g){ float l=dot(c,vec3(.2126,.7152,.0722)); return mix(c, mix(vec3(l)*vec3(1.02,1.,.95),c,.45)*1.25+.004, g); }
// Das Luftbild ist auf volle Helligkeit gespreizt und schon von der Sonne gefärbt. Auf echte Rückstrahlung bringen: Asphalt rund 13 %,
// helle Platten rund 36 %, weiße Dächer rund 50 %. Dazu den warmen Stich der Sonne herausnehmen, den das Licht im Spiel noch einmal gibt.
vec3 gedeckelt(vec3 c){ float l=max(dot(c,vec3(.2126,.7152,.0722)),1e-3); return c*(.64*pow(l,.13))*vec3(.955,1.,1.055); }`;

// weite = bis wohin die Detailtextur trägt: je gröber das Luftbild, desto weiter
// maske (daten/37_flecken.py): R = Abstand zum Bordstein, G = Grün, B = Abstand zur Hauswand. Ohne sie entscheidet die Farbe des Luftbilds
// zwei = { bild, rect }: zweites, gröberes Luftbild außerhalb von rect (Karten mit Gelände). Deren Maske: R befestigt, G Wiese, B Waldboden
// wald = { uArt, uWaldDetail } (nur Karten mit Gelände): Anteil der Kiefern je Zelle und Detailbild der Streu für den Waldboden
// fels = Felsbild für steile Wände und Geröll (Gebirge, Beschreibung „felswand“; nur mit zwei): R Helligkeit des Felses um 0,5, G seine Höhe, B Helligkeit von Geröll um 0,5 (daten/cinque/felswand.py)
// nah = Nahbild des Bodens (Beschreibung „bodennah“, nur mit fels): R Gras, G Steine (hell = hoch), B Büschel und Flecken einer Alm (daten/cinque/boden_nah.py)
// wand = Wandfarbe (Beschreibung „wandfarbe“, nur mit fels, Paria Canyon): { satt: Anteil der Farbe des gemittelten Bodenbilds (sonst .5), ton: Farbe linear, zu einem Viertel
// beigemischt (sonst Grau .50/.48/.45) }. Ohne sie bleibt der Shader, wie er war (Vorgaben per #ifndef, andere Karten unverändert)
// farbig = Bodenbild ohne das Entsättigen bunter Reste (Beschreibung „bodenFarbig“, Paria Canyon: roter Sandstein und Waschsand sind wirklich bunt, in Berlin sind es Autos
// und Schirme) und ohne die tiefen Risse der Asphaltvorlage auch in der groben Lage (kein Asphalt in der Karte). Ohne bleibt es wie bisher
function bodenMaterial(bild, detail, rect, weite, maske, maskeRect = KARTE, zwei = null, wald = null, fels = null, nah = null, wand = null, farbig = false) {
  const m = new MeshStandardMaterial({ roughness: .94, metalness: 0, envMapIntensity: 1 }); if (maske) m.defines[zwei ? 'WALDBODEN' : 'MASKE'] = 1; if (zwei) m.defines.ZWEI = 1;
  if (maske && zwei && wald) { m.defines.WALDART = 1; if (wald.uWaldDetail.value) m.defines.WALDDETAIL = 1; }
  if (fels && zwei) m.defines.FELSWAND = 1;
  if (nah && m.defines.FELSWAND) m.defines.BODENNAH = 1;
  if (wand && m.defines.FELSWAND) { m.defines.WAND_SATT = (+wand.satt).toFixed(3); m.defines.WAND_TON = 'vec3(' + wand.ton.map(v => (+v).toFixed(3)).join(',') + ')'; }
  if (farbig) m.defines.BODEN_FARBIG = 1;
  return veredeln(m, {
    name: 'boden' + (maske ? 'M' : '') + (zwei ? 'Z' : '') + (m.defines.WALDDETAIL ? 'W' : '') + (m.defines.FELSWAND ? 'F' : '') + (m.defines.BODENNAH ? 'N' : '') + (m.defines.WAND_TON ? 'R' : '') + (m.defines.BODEN_FARBIG ? 'B' : ''), uniforms: { ...(zwei && { uBild2: { value: zwei.bild }, uRect2: { value: zwei.rect } }), ...(m.defines.WALDART && wald), ...(m.defines.FELSWAND && { uFels: { value: fels } }), ...(m.defines.BODENNAH && { uNah: { value: nah } }), uBild: { value: bild }, uDetail: { value: detail }, uRect: { value: rect }, uWeite: { value: weite }, uMaske: { value: maske }, uMaskeRect: { value: new Vector4(maskeRect.x0, maskeRect.z0, maskeRect.x1 - maskeRect.x0, maskeRect.z1 - maskeRect.z0) } }, kopf: LUFTBILD + '\nuniform float uWeite; uniform sampler2D uMaske; uniform vec4 uMaskeRect;' + (m.defines.WALDART ? '\nuniform sampler2D uArt, uWaldDetail;' : '') + (m.defines.BODENNAH ? '\nuniform sampler2D uNah;' : '') + (zwei ? `\nuniform sampler2D uBild2; uniform vec4 uRect2;
vec3 luftbild(vec2 p, float b){ vec2 f=bildUv(p), k=vec2((p.x-uRect2.x)*uRect2.z,1.-(p.y-uRect2.y)*uRect2.w); float drin=smoothstep(0.,.02,f.x)*smoothstep(1.,.98,f.x)*smoothstep(0.,.02,f.y)*smoothstep(1.,.98,f.y);
 return mix(texture2D(uBild2,k,b).rgb,texture2D(uBild,f,b).rgb,drin); }` : '') + (m.defines.FELSWAND ? `\nuniform sampler2D uFels;
// Bodenbild stark gemittelt (Stufe l im groben Bild, im feinen 1,3 Stufen höher: gleiche Weite in Metern)
vec3 luftbildWeit(vec2 p, float l){ vec2 f=bildUv(p), k=vec2((p.x-uRect2.x)*uRect2.z,1.-(p.y-uRect2.y)*uRect2.w); float drin=smoothstep(0.,.02,f.x)*smoothstep(1.,.98,f.x)*smoothstep(0.,.02,f.y)*smoothstep(1.,.98,f.y);
 return mix(textureLod(uBild2,k,l).rgb,textureLod(uBild,f,l+1.3).rgb,drin); }
vec3 felsGrad(vec2 q, vec4 d){ return textureGrad(uFels,q,d.xy,d.zw).rgb; }` : ''),
    farbe: `
 float abst=length(vWelt-cameraPosition), nahe=1./(1.+pow(abst/42.,2.)), mittel=1./(1.+pow(abst/uWeite,2.));
 vec4 dA=texture2D(uDetail,vWelt.xz*.41), dB=texture2D(uDetail,mat2(.86,.5,-.5,.86)*vWelt.xz*.097);
 vec4 dP=texture2D(uDetail,mat2(.64,.77,-.77,.64)*vWelt.xz*.208);
 // Im Nahbereich die Bildpunkte leicht verwürfeln: harte, unscharfe 20-cm-Kanten werden zu körnigen Übergängen
 vec2 ruck=(vec2(dA.r,dA.g)-.5)*.42*nahe;
 #ifdef ZWEI
 vec3 foto=luftbild(vWelt.xz+ruck,0.), grob=luftbild(vWelt.xz,2.5);
 #else
 vec3 foto=texture2D(uBild,bildUv(vWelt.xz+ruck)).rgb;
 vec3 grob=texture2D(uBild,bildUv(vWelt.xz),2.5).rgb;
 #endif
 float hell=dot(grob,vec3(.2126,.7152,.0722));
 gGebacken=1.-smoothstep(.045,.17,hell);
 float gruen=smoothstep(.0,.05,(foto.g-max(foto.r*.98,foto.b))/(foto.r+foto.g+foto.b+.02));
 #ifdef MASKE
 vec3 mk=texture2D(uMaske,vec2((vWelt.x-uMaskeRect.x)/uMaskeRect.z,1.-(vWelt.z-uMaskeRect.y)/uMaskeRect.w)).rgb;
 float kante=(mk.r-.5)*8., strasse=smoothstep(-.12,.12,kante); gruen=max(smoothstep(.3,.7,mk.g),gruen*.6*(1.-strasse));
 float platte=(1.-gruen)*(1.-strasse);
 #elif defined(WALDBODEN)
 vec3 mk=texture2D(uMaske,vec2((vWelt.x-uMaskeRect.x)/uMaskeRect.z,1.-(vWelt.z-uMaskeRect.y)/uMaskeRect.w)).rgb;
 float weg=smoothstep(.25,.75,mk.r), wald=smoothstep(.3,.7,mk.b)*(1.-weg); gruen=max(smoothstep(.3,.7,mk.g)*(1.-weg),gruen*(1.-weg));
 float platte=0.;
 #else
 float platte=(1.-gruen)*smoothstep(.27,.42,hell);
 #endif
 // Die Asphaltvorlage hat tiefe Risse: nur als feine Spuren zulassen, auf Platten gar nicht
 dA.r=max(dA.r,.40);
 #ifdef BODEN_FARBIG
 // Karten ohne Asphalt (Paria Canyon): auch die grobe Lage (10 m) ohne tiefe Risse, sonst ziehen sie dünne dunkle Linien über Sand und Fels
 dB.r=max(dB.r,.40);
 #endif
 float korn=mix(mix(dA.r,dP.b,platte*.85),dA.g,gruen)-.5, weit=(mix(dB.r,dB.g,gruen)-.5)*(1.-.75*platte);
 // Reste bunter Autos, Schirme und Absperrungen im Luftbild: auf Wegen und Straßen ist fast alles grau (nicht in Karten mit echt buntem Boden, BODEN_FARBIG)
 #ifndef BODEN_FARBIG
 float grau=dot(foto,vec3(.2126,.7152,.0722)), bunt=(max(foto.r,max(foto.g,foto.b))-min(foto.r,min(foto.g,foto.b)))/(grau+.02); foto=mix(foto,vec3(grau)*vec3(1.03,1.,.95),(1.-gruen)*(.3+.55*smoothstep(.3,.9,bunt)));
 #endif
 #ifdef BODENNAH
 // Gebirge mit Nahbild: Gras und Steine bringt das Nahbild (unten), die Berliner Vorlagen nur noch schwach
 korn*=.35; weit*=.5;
 #endif
 foto*=1.+nahe*korn*mix(1.35,1.7,gruen)+mittel*weit*.55;
 #ifdef MASKE
 // Bordstein: helle Granitkante, davor die Rinne im Schatten der Stufe. Schmaler als ein Bildpunkt wird sie blasser statt zu flimmern
 float kb=fwidth(kante)+.001, offen=(1.-gruen)*(1.-smoothstep(60.,130.,abst));
 float stein=clamp((.075+kb*.5-abs(kante+.09))/kb,0.,1.)*min(1.,.15/kb), rinne=smoothstep(.55,.0,kante)*smoothstep(-.05,.03,kante);
 foto=mix(foto,vec3(dot(foto,vec3(.2126,.7152,.0722)))*.55+vec3(.30,.29,.27)*(1.-.88*gGebacken),stein*offen*.62); foto*=1.-.34*rinne*offen*min(1.,.5/kb);
 // Wo Haus und Boden sich treffen, kommt weniger Himmelslicht an
 foto*=mix(.70,1.,smoothstep(.0,.46,mk.b));
 #endif
 #ifdef FELSWAND
 // Steile Wände im Gebirge: Das Bodenbild ist von oben aufgenommen und an steilen Hängen senkrecht verschmiert (die Wände sahen aus wie geschmolzene Kerzen).
 // Dort ein geschichtetes Felsbild seitlich projiziert, Ebenen zy und xy nach der Normale, in zwei Maßstäben (9 und 37 m) gegen Kachelmuster; dazu dunkle
 // Wasserstreifen (dasselbe Bild senkrecht gestreckt) wie an Dolomitwänden. Die Farbe kommt aus dem weit gemittelten Bodenbild, grüne Steilhänge bleiben Wiese.
 // textureGrad mit Ableitungen von außerhalb der Verzweigung: In ungleich verzweigtem Code sind Ableitungen nicht festgelegt
 vec3 nW=inverseTransformDirection(normalize(vNormal+vec3(0.,1e-5,0.)),viewMatrix);
 #ifdef BODENNAH
 // Mit Nahbild beginnt die Wand erst bei 47° (voll ab 59°): Schutthalden am Fuß der Türme (35–45°) tragen Steine von oben statt Felsschichten,
 // die dort aus der Nähe wie Trockenrisse aussahen (Mangel CT-01, Blick 11)
 float fWand=smoothstep(.68,.52,nW.y), hWand=0.;
 #else
 float fWand=smoothstep(.76,.56,nW.y), hWand=0.;
 #endif
 vec2 wQ=pow(abs(nW.xz)+1e-3,vec2(6.)); wQ/=wQ.x+wQ.y;
 vec2 qX=vec2(vWelt.z,-vWelt.y), qZ=vec2(vWelt.x,-vWelt.y); mat2 dreh=mat2(.92,.39,-.39,.92);
 vec2 a1=qX*.11, a2=qZ*.11, b1=dreh*qX*.027, b2=dreh*qZ*.027, s1=qX*vec2(.04,.0016), s2=qZ*vec2(.04,.0016);
 vec4 da1=vec4(dFdx(a1),dFdy(a1)), da2=vec4(dFdx(a2),dFdy(a2)), db1=vec4(dFdx(b1),dFdy(b1)), db2=vec4(dFdx(b2),dFdy(b2)), ds1=vec4(dFdx(s1),dFdy(s1)), ds2=vec4(dFdx(s2),dFdy(s2));
 // Geröll aus der Nähe (bis 160 m): kantige Steine von oben (Kanal B) in 2,2 und 8 m, nur wo das Bodenbild kein Grün zeigt; vorher Farbflecken ohne Form.
 // Im Mittel helligkeitsneutral, die geeichten Farben des Bodenbilds bleiben
 #ifdef BODENNAH
 // Boden aus der Nähe mit dem Nahbild (Nachbesserung 24.12., Mangel CT-01; daten/cinque/boden_nah.py, Poly Haven CC0): R Gras und Kräuter (2,4 m),
 // G Steine, hell = hoch (2,4 und 8,7 m), B Büschel und Flecken einer Alm (8,7 und 31 m). Vorher Wiese und Geröll im Tiefflug verschwommen,
 // die hellen Geröllflächen weiche Tarnflecken (das Bodenbild kommt vom 10-m-Satelliten) und das Geröll ein Trockenriss-Muster.
 // Anteil Geröll aG aus dem Farbton (Wiese und Geröll des Bodenbilds gemischt, nach boden_nah.py gemessen; der Farbton hängt nicht von der Helligkeit ab).
 // Bis 300 m hart getrennt: Stein, wo aG über 1 − Höhe der Steine samt Flecken liegt, sonst Wiese. Die Fläche bleibt im Mittel gleich, die Grenze folgt
 // den Steinen. Die Farbe wird um (Stein − Wiese) × (hart − weich) in der örtlichen Helligkeit verschoben, reine Wiesen und Geröllfelder bleiben, wie sie sind
 vec2 n1=vWelt.xz*.41, n2=dreh*vWelt.xz*.115, n3=mat2(.6,-.8,.8,.6)*vWelt.xz*.032;
 vec4 dn1=vec4(dFdx(n1),dFdy(n1)), dn2=vec4(dFdx(n2),dFdy(n2)), dn3=vec4(dFdx(n3),dFdy(n3));
 vec3 q1=textureGrad(uNah,n1,dn1.xy,dn1.zw).rgb, q2=textureGrad(uNah,n2,dn2.xy,dn2.zw).rgb, q3=textureGrad(uNah,n3,dn3.xy,dn3.zw).rgb;
 const vec3 nSt=vec3(.521,.440,.352), nWi=vec3(.0545,.0887,.0273);
 float nk=foto.g/(foto.r+foto.g+foto.b+1e-4), aR=nk<.3352?1.:clamp((.0887-.1705*nk)/max(1.142*nk-.3513,1e-4),0.,1.);
 // Wiesen weichen im Farbton etwas von der gemessenen Wiese ab (trockenes Gras, Erde; Wiese der Maske im Median 3 %, p75 14 %): Unter 8 % Geröll
 // bleibt es Wiese, bis 35 % weniger Steine, darüber der gemessene Anteil. Die Farbe bleibt im Mittel die des Bodenbilds
 float aG=aR*smoothstep(.08,.35,aR);
 #ifdef WALDBODEN
 float nWeg=weg;
 #else
 float nWeg=0.;
 #endif
 float nFrei=(1.-nWeg)*(1.-fWand), hartG=1.-smoothstep(120.,300.,abst), mitG=1.-smoothstep(40.,220.,abst), weitG=1.-smoothstep(150.,700.,abst);
 float hS=clamp(.5+(q1.g*.45+q2.g*.25+q3.b*.3-.43)*2.,0.,1.), wS=max(fwidth(hS)*.6,.02);
 // Schwelle um wS nach außen gezogen: hS erreicht 1 (geklemmt), mit aG + hS − 1 lag dort sonst auf reiner Wiese ein halber Stein (5 % der Fläche, helle Splitter)
 float tS=aG*(1.+2.*wS)-wS+hS-1., mS=mix(aG,smoothstep(-wS,wS,tS),hartG);
 float lAlt=dot(foto,vec3(.2126,.7152,.0722)), nHell=clamp(lAlt/(aR*.451+(1.-aR)*.077),.15,2.5);
 foto=max(foto+(mS-aG)*nHell*(nSt-nWi)*nFrei,foto*.25);
 gruen=mix(gruen,1.-mS,nFrei*hartG);
 // Steine: helle Flächen, dunkle Fugen, im Mittel helligkeitsneutral. Wiese: Kräuter, Büschel und Flecken, trockene Stellen gelblicher. Wege tragen Kies
 float mD=clamp(max(mS,nWeg*.8)*(1.-fWand),0.,1.), stL=1.+1.3*(q1.g-.40)+.6*(q2.g-.40)*mitG;
 float grL=1.+1.15*(q1.r-.5)+.5*(q2.b-.5)*mitG+.22*(q3.b-.5)*weitG, tr=smoothstep(.62,.95,q2.b*.45+q3.b*.55)*weitG, sa=smoothstep(.38,.08,q2.b*.45+q3.b*.55)*weitG;
 vec3 grT=mix(vec3(1.),vec3(1.12,1.02,.76),tr*.6)*mix(vec3(1.),vec3(.9,1.,.93),sa*.5);
 foto*=mix(grL*grT,vec3(stL),mD)*(1.-fWand)+fWand;
 // Beulen nur auf sichtbaren Steinen (auf der Wiese gaben die Fugen der Steinkachel ein Pflastermuster im Licht), am Rand eines Steins von 0 an:
 // Ein Sprung dort gab dunkle Umrisse. Steine ragen leicht aus der Wiese
 float mB=clamp(max(mix(aG,smoothstep(0.,.22,tS),hartG),nWeg*.8)*(1.-fWand),0.,1.);
 hWand+=((q1.g-.40)*.10+(q2.g-.40)*.30+.05)*mB;
 #else
 vec2 t1=vWelt.xz*.45, t2=dreh*vWelt.xz*.12; vec4 dt1=vec4(dFdx(t1),dFdy(t1)), dt2=vec4(dFdx(t2),dFdy(t2));
 float nahF=(1.-smoothstep(25.,160.,abst))*(1.-gruen)*(1.-fWand);
 if(nahF>.002){ float ga=felsGrad(t1,dt1).b, gb=felsGrad(t2,dt2).b; foto*=mix(1.,(.5+.75*(ga-.5)+.5*(gb-.5))*2.,nahF*.8); hWand+=((ga-.5)*.12+(gb-.5)*.4)*nahF; }
 #endif
 // Wandfarbe je Karte (Beschreibung „wandfarbe“, Paria Canyon): Anteil der Farbe des gemittelten Bodenbilds und beigemischter Ton; sonst wie bisher halb grau
 #ifndef WAND_SATT
 #define WAND_SATT .5
 #define WAND_TON vec3(.50,.48,.45)
 #endif
 if(fWand>.002){
   vec3 fa=felsGrad(a1,da1)*wQ.x+felsGrad(a2,da2)*wQ.y, fb=felsGrad(b1,db1)*wQ.x+felsGrad(b2,db2)*wQ.y;
   float streif=felsGrad(s1,ds1).r*wQ.x+felsGrad(s2,ds2).r*wQ.y, tief=smoothstep(.5,.2,streif)*.32;
   vec3 weitF=luftbildWeit(vWelt.xz,4.);
   float lw=dot(weitF,vec3(.2126,.7152,.0722)), gw=smoothstep(.0,.06,(weitF.g-max(weitF.r*.98,weitF.b))/(weitF.r+weitF.g+weitF.b+.02)), felsig=fWand*(1.-.8*gw);
   float hellW=.5+.62*(fa.r-.5)+.5*(fb.r-.5);
   vec3 wand=mix(mix(vec3(lw),weitF,WAND_SATT),WAND_TON,.25)*hellW*2.*(1.-tief);
   hWand+=((fa.g-.5)*.8+(fb.g-.5)*3.)*felsig;
   foto=mix(foto,wand,felsig); gruen*=1.-felsig;
   #ifdef WALDBODEN
   wald*=1.-felsig;
   #endif
 }
 #endif
 diffuseColor.rgb=gedeckelt(entschattet(foto,gGebacken))*mix(vec3(1.),vec3(1.12,1.18,.86),gruen);
 #ifdef WALDBODEN
 // Unter den Bäumen zeigt das Luftbild Kronen. Aus der Nähe ist dort Laub und Nadelstreu, aus der Ferne bleibt das Kronendach des Bilds.
 // Die Streu kommt erst nach entschattet()/gedeckelt() dazu: vorher nahmen beide ihr die Farbe (grauer Waldboden, Prüfung A1). Lineare Rückstrahlung 6–12 %:
 // Laub oliv-braun, Kiefernnadeln rotbraun nach dem Anteil der Kiefern (uArt aus baeume.json), nah das Streubild (Poly Haven forest_leaves_04, 1,5 m) um seinen Mittelwert
 { float nahW=1.-smoothstep(70.,260.,abst);
 #ifdef WALDART
 float kiefer=texture2D(uArt,vec2((vWelt.x-uMaskeRect.x)/uMaskeRect.z,1.-(vWelt.z-uMaskeRect.y)/uMaskeRect.w)).r;
 #else
 float kiefer=.5;
 #endif
 vec3 streu=mix(vec3(.090,.071,.036),vec3(.115,.062,.031),kiefer)*(.80+.40*dB.g)*(.88+.24*dA.r);
 #ifdef WALDDETAIL
 float nahD=1.-smoothstep(10.,38.,abst); vec3 mittelS=vec3(.2394,.1286,.0557);
 vec3 s1=texture2D(uWaldDetail,vWelt.xz*.6667).rgb/mittelS, s2=texture2D(uWaldDetail,mat2(.8,.6,-.6,.8)*vWelt.xz*.2439).rgb/mittelS;
 streu*=mix(vec3(1.),mix(s1,s2,.4),nahD*.9);
 #endif
 diffuseColor.rgb=mix(diffuseColor.rgb,streu,wald*nahW*.88); }
 #endif`,
    normale: ` normal=normalize(normal+(viewMatrix*vec4(korn*-.5*nahe,0.,weit*.5*nahe,0.)).xyz);
 #ifdef FELSWAND
 // Beulen des Felsbilds im Licht: Ableitung der Höhe im Bild (Mikkelsen, ohne Tangenten, wie three.js bumpMap), weit draußen ausgeblendet
 { vec3 pv=(viewMatrix*vec4(vWelt,1.)).xyz, sx=dFdx(pv), sy=dFdy(pv); vec2 dh=vec2(dFdx(hWand),dFdy(hWand))*(1.-smoothstep(120.,500.,abst));
   vec3 r1=cross(sy,normal), r2=cross(normal,sx); float det=dot(sx,r1); normal=normalize(abs(det)*normal-sign(det)*(dh.x*r1+dh.y*r2)); }
 #endif`,
    gebacken: 'gGebacken'
  });
}

function rechteck(x0, x1, z0, z1, y = 0) {
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute([x0, y, z0, x1, y, z0, x1, y, z1, x0, y, z1], 3));
  g.setAttribute('normal', new Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
  g.setIndex([0, 2, 1, 0, 3, 2]);
  return g;
}
// Rahmen außen minus innen aus vier Rechtecken, überlappungsfrei: keine zwei Schichten in gleicher Höhe, kein Flimmern
function rahmen(a, i) {
  if (!i) return [rechteck(a.x0, a.x1, a.z0, a.z1)];
  return [rechteck(a.x0, a.x1, a.z0, i.z0), rechteck(a.x0, a.x1, i.z1, a.z1), rechteck(a.x0, i.x0, i.z0, i.z1), rechteck(i.x1, a.x1, i.z0, i.z1)];
}
const rectVon = b => new Vector4(b.x0, b.z0, 1 / (b.x1 - b.x0), 1 / (b.z1 - b.z0));

// Gelände mit Aussparung für Spree und Spreekanal, aus daten/36_wasser.py. Fehlt die Datei, bleibt es bei der ebenen Fläche
async function gelaendeLaden() {
  const glb = await glbLaden('boden/gelaende.glb'), physik = glb && await json('boden/gelaende.json'); if (!glb || !physik) return null;
  const teil = {}; glb.traverse(m => { if (m.isMesh) { teil[m.name] = m.geometry; if (!m.geometry.attributes.normal) m.geometry.setAttribute('normal', new Float32BufferAttribute(new Float32Array(m.geometry.attributes.position.count * 3).map((_, i) => i % 3 === 1 ? 1 : 0), 3)); } });
  const drin = (x, z, ringe) => { let an = false; for (const r of ringe) for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [a, b] = r[i], [c, d] = r[j]; if ((b > z) !== (d > z) && x < (c - a) * (z - b) / (d - b) + a) an = !an; } return an; };
  // Einmal je 4-m-Feld vormerken, ob überhaupt Wasser in der Nähe ist: dann kostet die Abfrage im Flug fast nichts
  const feld = new Map(), liste = (namen) => physik[namen].map(ringe => ({ ringe, x0: Math.min(...ringe[0].map(p => p[0])), x1: Math.max(...ringe[0].map(p => p[0])), z0: Math.min(...ringe[0].map(p => p[1])), z1: Math.max(...ringe[0].map(p => p[1])) }));
  const fluss = liste('wasser'), platten = liste('bruecken'), in_ = (l, x, z) => l.some(f => x > f.x0 && x < f.x1 && z > f.z0 && z < f.z1 && drin(x, z, f.ringe));
  const art = (x, z) => in_(fluss, x, z) ? 1 : in_(platten, x, z) ? 2 : 0;
  return { teil, physik, art, frei: (x, z) => !art(x, z), feld };
}

async function bodenBauen(w4, gruppe, plan, detail, gelaende) {
  const stufen = {}, maske = plan.fern && await bildTextur(w4, 'boden/maske.jpg', { farbe: false, wrap: MirroredRepeatWrapping, aniso: 8 });
  for (const n of ['fern', 'mitte', 'nah']) {
    // Die gepackte Mitte hat schon 0,2 m je Bildpunkt, das eigene Nahbild braucht nur der kleine JPG-Ersatz
    if (n === 'nah' && stufen.mitte?.tex.userData.groesse[0] >= 8192) continue;
    const tex = plan[n] && await bildTextur(w4, 'boden/' + plan[n].datei.replace(/^.*\//, ''), { wrap: n === 'fern' ? MirroredRepeatWrapping : ClampToEdgeWrapping, aniso: 8 });
    if (tex) stufen[n] = { ...plan[n], tex };
  }
  if (!stufen.fern) {                             // Platzhalter: graue Stadt
    const t = new DataTexture(new Uint8Array([122, 120, 115, 255]), 1, 1, RGBAFormat); t.colorSpace = SRGBColorSpace; t.needsUpdate = true;
    stufen.fern = { ...KARTE, tex: t };
  }
  const draussen = { x0: -6200, x1: 6200, z0: -5400, z1: 6000 };   // überall weiter weg als die Sichtweite von 4600 m, sonst sieht man eine Kante
  let innen = null;
  for (const n of ['nah', 'mitte', 'fern']) {
    const s = stufen[n]; if (!s) continue;
    s.rect = rectVon(s); s.material = bodenMaterial(s.tex, detail, s.rect, { nah: 45, mitte: 80, fern: 150 }[n], maske);
    // Das Gelände ist in drei Ringe geteilt; fehlt das Nahbild, deckt die Mitte dessen Ring mit ab
    const eigen = gelaende && [gelaende.teil['boden_' + n], n === 'mitte' && !innen && gelaende.teil.boden_nah].filter(Boolean), stuecke = eigen?.length ? [eigen.length > 1 ? mergeGeometries(eigen) : eigen[0]] : rahmen(n === 'fern' ? draussen : s, innen);
    for (const g of stuecke) {
      const m = new Mesh(g, s.material); m.receiveShadow = true; m.renderOrder = 20; m.name = 'boden_' + n; gruppe.add(m);
    }
    innen = s;
  }
  return stufen;
}

// Wasser: dunkel, spiegelnd, bewegt. Mit Gelände liegt es 3,2 m unter der Straße, sonst als Haut auf dem Luftbild
// see = { umgebung } (Waldsee auf Karten mit Gelände): eigene Umgebung mit Uferwald, Streulicht auf ein Fünftel, kein Schattenempfang (Prüfung A4)
function wasserBauen(gruppe, flaechen, stufe, detail, gelaende, see = null) {
  let g = gelaende?.teil.wasser; const flach = !g;
  if (flach) {
    const p = [], ix = [];
    for (const f of flaechen) {
      const v = f.map(([x, z]) => new Vector2(x, z)); if (Math.abs(ShapeUtils.area(v)) < 500) continue;
      const o = p.length / 3; for (const [x, z] of f) p.push(x, 0, z);
      const dreh = ShapeUtils.area(v) > 0; for (const [a, b, c] of ShapeUtils.triangulateShape(v, [])) dreh ? ix.push(o + a, o + c, o + b) : ix.push(o + a, o + b, o + c);
    }
    if (!ix.length) return;
    g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setIndex(ix);
    g.setAttribute('normal', new Float32BufferAttribute(new Float32Array(p.length).map((_, i) => i % 3 === 1 ? 1 : 0), 3));
  }
  const m = new Mesh(g, veredeln(new MeshStandardMaterial({ roughness: .08, metalness: 0, side: DoubleSide, polygonOffset: flach, polygonOffsetFactor: -2, polygonOffsetUnits: -8, ...(see?.umgebung && { envMap: see.umgebung, envMapIntensity: 1.4 }) }), {
    name: 'wasser' + (flach ? 'F' : '') + (see ? 'S' : ''), uniforms: { uBild: { value: stufe.tex }, uDetail: { value: detail }, uRect: { value: stufe.rect } }, kopf: LUFTBILD,
    // Ohne Gelände laufen die Flächen unter Brücken durch: wo das Luftbild hell ist, bleibt der Boden sichtbar
    farbe: flach ? ` vec3 unten=texture2D(uBild,bildUv(vWelt.xz),1.5).rgb; if(dot(unten,vec3(.2126,.7152,.0722))>.12) discard;
 diffuseColor.rgb=mix(vec3(.028,.038,.028),unten*.5,.4);` : ` float trueb=texture2D(uDetail,vWelt.xz*.0061+uZeit*.0006).g; diffuseColor.rgb=mix(vec3(.024,.036,.026),vec3(.042,.052,.034),trueb);` + (see ? ' diffuseColor.rgb*=.2;' : ''),
    // Zwei Wellenzüge vom Wind und ein langer Schwell, in der Ferne geglättet, damit nichts flimmert
    normale: ` float fern=1./(1.+length(vWelt-cameraPosition)*.012);
 vec2 w1=texture2D(uDetail,vWelt.xz*.031+uZeit*vec2(.006,.004)).rg, w2=texture2D(uDetail,vWelt.zx*.083-uZeit*vec2(.009,.005)).gr;
 vec2 welle=(w1+w2-1.)*.16*fern+(w1-.5)*.03; normal=normalize((viewMatrix*vec4(welle.x,1.,welle.y,0.)).xyz);`
  }));
  m.receiveShadow = !see; m.renderOrder = 21; m.name = 'wasser'; gruppe.add(m);
  if (flach || !gelaende.teil.gelaender) return;
  // Geländer am Ufer und auf den Brücken: Stäbe gerechnet statt gezeichnet. Schmaler als ein Bildpunkt werden sie durchsichtig statt zu flimmern
  const z = new Mesh(gelaende.teil.gelaender, veredeln(new MeshStandardMaterial({ color: 0x2c3433, roughness: .6, metalness: .3, side: DoubleSide, transparent: true, depthWrite: false }), {
    name: 'gelaender', vKopf: 'varying vec2 vGel;', vVor: 'vGel=uv;', kopf: `varying vec2 vGel;
float stab(float p, float alle, float dick, float breit){ float b=max(breit,1e-4), h=dick*.5, q=abs(fract(p/alle+.5)-.5)*alle; return mix(clamp((h+b*.5-q)/b,0.,1.)*min(1.,dick/b), dick/alle, smoothstep(alle*.35,alle*.8,b)); }
float holm(float y, float mitte, float dick, float breit){ float b=max(breit,1e-4); return clamp((dick*.5+b*.5-abs(y-mitte))/b,0.,1.)*min(1.,dick/b); }`,
    farbe: ` vec2 bm=fwidth(vGel); float deck=stab(vGel.x,.125,.016,bm.x)*step(.1,vGel.y)*step(vGel.y,.98); deck=max(deck,stab(vGel.x,2.1,.055,bm.x)); deck=max(deck,max(holm(vGel.y,1.02,.06,bm.y),max(holm(vGel.y,.88,.025,bm.y),holm(vGel.y,.1,.03,bm.y)))); diffuseColor.a=deck; if(deck<.02) discard;`
  }));
  z.name = 'gelaender'; z.renderOrder = 30; z.receiveShadow = true; gruppe.add(z);
}

// ---------------------------------------------------------------- Gebäude

// Kuppeln tragen im Attribut aTon ihren Farbton und im vierten Wert die Lage zwischen zwei Rippen. Das Luftbild liefert dort nur Flecken
// auf der Oberseite, Licht und Schatten kommen aus der Form. Dächer haben das Attribut nicht, WebGL liest dann den Farbton 0.
function dachMaterial(stufe, detail) {
  const material = veredeln(new MeshStandardMaterial({ roughness: .86, metalness: 0, side: DoubleSide, shadowSide: DoubleSide }), {
    name: 'dach', uniforms: { uBild: { value: stufe.tex }, uDetail: { value: detail }, uRect: { value: stufe.rect } }, kopf: LUFTBILD + '\nvarying vec4 vTon;', vKopf: 'attribute vec4 aTon; varying vec4 vTon;', vVor: 'vTon=aTon;',
    farbe: `
 float abst=length(vWelt-cameraPosition), nahe=1./(1.+pow(abst/45.,2.));
 float korn=texture2D(uDetail,vWelt.xz*.33).g-.5;
 // Neigung aus der Fläche selbst, nicht aus der Normale: Brüstungen tragen im Modell die Normale des Dachs
 vec3 nF=normalize(cross(dFdx(vWelt),dFdy(vWelt))); nF*=dot(nF,cameraPosition-vWelt)<0.?-1.:1.;
 float flach=1.-step(.001,vTon.x+vTon.y+vTon.z), steil=flach-flach*smoothstep(.3,.62,abs(nF.y));
 // Seiten von Aufbauten und Brüstungen: Farbe der Dachfläche dahinter. Das Luftbild selbst zöge dort senkrechte Streifen
 vec3 innen=textureLod(uBild,bildUv(vWelt.xz-nF.xz*1.6),4.).rgb;
 // Steile Dachflächen mitten im Ziegelrot (Turmhelme, Mansarden, gemessene Netze) bleiben Ziegel, nur senkrechte Seiten werden neutral
 float netz=smoothstep(.08,.22,abs(nF.y))*smoothstep(.03,.085,(innen.r-innen.g)/(innen.r+innen.g+innen.b+.02));
 vec3 foto=mix(texture2D(uBild,bildUv(vWelt.xz)).rgb,innen*.85,steil);
 gGebacken=1.-smoothstep(.03,.08,dot(mix(texture2D(uBild,bildUv(vWelt.xz),2.5).rgb,innen,steil),vec3(.2126,.7152,.0722)));
 if(flach<.5){ const vec3 L=vec3(.2126,.7152,.0722); 
  float oben=dot(normalize(vNormal),(viewMatrix*vec4(0.,1.,0.,0.)).xyz), fleck=clamp(dot(foto,L)/max(dot(texture2D(uBild,bildUv(vWelt.xz),3.5).rgb,L),.02),.7,1.3);
  float lage=abs(fract(vTon.w)-.5)*2., breit=fwidth(vTon.w)*2., rippe=smoothstep(.78-breit,.94,lage)*clamp(1.2-breit*2.5,0.,1.);
  foto=vTon.rgb*mix(1.,fleck,.7*smoothstep(.32,.6,oben))*(1.-.2*rippe)*(1.+.12*korn); gGebacken=0.; }
 // Verschattete und senkrechte Flächen tragen sonst das Blau der Schatten aus dem Luftbild
 foto=mix(foto,vec3(dot(foto,vec3(.2126,.7152,.0722)))*vec3(1.04,1.,.94),max(gGebacken*.6,steil*.7*(1.-netz))); foto=mix(foto,vec3(dot(foto,vec3(.2126,.7152,.0722)))*vec3(1.03,1.,.95),.85*smoothstep(1.06,1.3,foto.b/max(max(foto.r,foto.g),.002)));
 // Ziegelreihen folgen der Höhenlinie. Nur aus der Nähe, sonst flimmern sie
 float hang=1.-smoothstep(.80,.93,abs(normalize(cross(dFdx(vWelt),dFdy(vWelt))).y)), zy=vWelt.y*4.6, ziegel=flach*hang*(1.-steil*(1.-netz))*clamp(1.-fwidth(zy)*1.6,0.,1.); foto*=1.-.30*ziegel*smoothstep(.55,1.,fract(zy))+.10*ziegel*(rausch(vec2(floor(zy),floor(dot(vWelt.xz,vec2(2.3,3.1)))))-.5);
 diffuseColor.rgb=gedeckelt(entschattet(foto,gGebacken))*(1.+korn*.6*nahe)*1.04;
 // Das Luftbild bleicht besonnte Ziegel zu Rosa aus: zurück zu gebranntem Ton
 const vec3 LU=vec3(.2126,.7152,.0722); float ton_=smoothstep(.02,.10,(foto.r-foto.g)/(foto.r+foto.g+foto.b+.02))*flach*hang, hell_=dot(diffuseColor.rgb,LU);
 // Helle Flecken mitten im Ziegeldach (Bleche, Dachfenster, überstrahlte Kanten) bekommen den Ton und die Helligkeit des Dachs ringsum
 vec3 um_=texture2D(uBild,bildUv(vWelt.xz),5.).rgb; float fleck_=smoothstep(.03,.085,(um_.r-um_.g)/(um_.r+um_.g+um_.b+.02))*flach*hang*smoothstep(1.02,1.22,dot(foto,LU)/max(dot(um_,LU),.02))*(1.-ton_);
 hell_=mix(hell_,min(hell_,1.06*dot(gedeckelt(entschattet(um_,gGebacken)),LU)),fleck_); ton_=max(ton_,fleck_);
 diffuseColor.rgb=mix(diffuseColor.rgb,vec3(1.95,.78,.48)*(.05+hell_*.32),ton_*.85);`,
    // Das Luftbild enthält die Helligkeit der Dachneigung schon: Neigung nur halb beleuchten
    normale: ' normal=normalize(mix(normal,(viewMatrix*vec4(0.,1.,0.,0.)).xyz,.55*flach));',
    gebacken: 'gGebacken'
  });
  material.userData.berlin = 1; return material;
}

// Mittlere Wandfarbe je Modul, am fertigen Bild gemessen. Fensterlose Flächen setzen damit nahtlos an die Fensterwände an
const ERSATZFARBE = { altbau: 0xcec2a8, platte: 0xb2aca0, glas: 0x6f8794, stein: 0xbeb49e, band: 0xbabab4, klassik: 0xccc1a8, raster: 0xcdc5b4, rathaus: 0x8f4c3b, kirche: 0x93604c, bogen: 0x8c715a, dom: 0xa3977f, parkinn: 0x8fa3b4, behrens: 0xcdc3ab, kaufhaus: 0xd4c7aa, rohbau: 0xa29f97 };
const ERSATZBILD = { altbau: 'wall0', platte: 'wall1', glas: 'curtain', stein: 'stone', band: 'band', klassik: 'stone', raster: 'wall1', rathaus: 'redwall', kirche: 'redwall', bogen: 'redwall', dom: 'stone', parkinn: 'curtain', behrens: 'wall1', kaufhaus: 'stone', rohbau: 'band' };
// Ziegelbauten: fensterlose Flächen bekommen einen gerechneten Verband, alle anderen Putz oder Platten (Fugenraster in m)
const FUGEN = { rathaus: [.25, .075, .5], kirche: [.25, .084, .5], bogen: [.25, .075, .5], platte: [3, 2.8, 0], stein: [1.1, .7, .5], raster: [1.45, .875, 0], klassik: [1.1, .555, .5], band: [2.7, 3.5, 0], dom: [1.5, .75, .5], glas: [1.5, 3.5, 0], parkinn: [1.5, 2.88, 0], behrens: [1.65, .9, 0], kaufhaus: [1.5, .7, 0], rohbau: [3.6, 3.7, 0] };
// Fensterlose Wände an Glasbauten sind verkleidet, nicht verglast: helles Blech statt Scheibenblau
const BLIND = { glas: 0xb4b8b6, parkinn: 0xa4adb2 };
// Erdgeschoss: so viele Fensterachsen des Moduls belegt ein Laden oder Hauseingang
const EG_ACHSEN = { altbau: 1, platte: 1, glas: 3, stein: 1, band: 3, raster: 1.5, behrens: 1.125, kaufhaus: 1 };
// Stile, die nur eine Karte hat (Ordner <karte>/fassaden/): Ersatzfarbe, falls ihre Bilder fehlen
const KARTENSTIL = { station_beton: 0x9a978f, station_blech: 0x707b82, station_putz: 0xc8c3b6, station_skelett: 0x5a4a48, station_wandbild: 0x8a8480 };
const grundfarbe = stil => ERSATZFARBE[stil] ?? KARTENSTIL[stil] ?? 0xa8a49c;

// liste = Stile der Karte (nur diese werden geladen), ordner = Kartenordner für Stile, die Berlin nicht hat. sockel: Wände tragen ihre Fußhöhe (_SOCKEL)
async function fassadenLaden(w4, bilder, fehlt, liste = Object.keys(ERSATZFARBE), ordner = '', sockel = false) {
  const oder = (name, p) => p.catch(e => { console.warn('Berlin: ' + name + ' nicht geladen, Platzhalter. ' + e.message); fehlt.push(name); return null; });
  const wo = stil => stil in ERSATZFARBE ? 'fassaden/' : ordner + 'fassaden/';
  const masse = await oder('fassaden.json', json('fassaden/fassaden.json')) ?? {}, stile = {}, bild = (name, opt, stil = '') => oder(name, bildTextur(w4, `${stil ? wo(stil) : 'fassaden/'}${name}.jpg`, opt));
  if (ordner && liste.some(n => !(n in ERSATZFARBE))) Object.assign(masse, await oder(ordner + 'fassaden.json', json(ordner + 'fassaden/fassaden.json')) ?? {});
  const eg = await bild('erdgeschoss_farbe', { aniso: 8 }), egOrm = eg && await bild('erdgeschoss_orm', { farbe: false, aniso: 4, halb: true });
  for (const stil of liste) {
    const map = await bild(stil + '_farbe', { aniso: 8 }, stil);
    const normalMap = map && await bild(stil + '_normal', { farbe: false, aniso: 8 }, stil);
    const orm = map && await bild(stil + '_orm', { farbe: false, aniso: 4, halb: true }, stil);
    const m = new MeshStandardMaterial({
      map: map ?? bilder[ERSATZBILD[stil]] ?? bilder.wall1, normalMap, roughnessMap: orm, metalnessMap: orm, aoMap: orm, aoMapIntensity: .7,
      roughness: orm ? 1 : .7, metalness: orm ? 1 : 0, vertexColors: true, side: DoubleSide, shadowSide: DoubleSide, color: 0xffffff
    });
    const q = masse[stil] ?? {}, unten = !!(egOrm && orm && EG_ACHSEN[stil]), fugen = FUGEN[stil], ziegel = fugen?.[0] === .25;
    if (unten) m.defines.ERDGESCHOSS = 1; if (sockel) m.defines.SOCKEL = 1; if (fugen) m.defines.FUGEN = 1; if (ziegel) m.defines.ZIEGEL = 1; if (['klassik', 'rathaus', 'kirche', 'dom', 'bogen'].includes(stil)) m.defines.GANZ = 1; if (stil === 'glas' || stil === 'parkinn') m.defines.SPIEGEL = 1;
    veredeln(m, {
      name: 'wand' + (orm ? 'O' : '') + (normalMap ? 'N' : ''), eckenfarbe: false,
      uniforms: {
        uRaster: { value: new Vector2(q.achsen ?? 1, q.geschosse ?? 1) }, uMass: { value: new Vector3(q.breite_m ?? 6, q.hoehe_m ?? 6.8, EG_ACHSEN[stil] ?? 1) }, uFugen: { value: new Vector3(...(fugen ?? [1, 1, 0])) },
        uGrund: { value: new Color(BLIND[stil] ?? grundfarbe(stil)).multiplyScalar(ziegel ? .95 : .9) }, ...(unten && { uEg: { value: eg }, uEgOrm: { value: egOrm } })
      },
      // Jedes Haus beginnt an einer anderen Achse und einem anderen Geschoss des Moduls; die Hausfarbe dient als Würfel.
      // Der vierte Farbwert sagt, was unten ist: 1 = Modul läuft durch, 0,75 = fensterlose Wand, 0,5 = Hauseingänge, 0,1 = Läden
      vKopf: 'uniform vec2 uRaster; uniform vec3 uMass; varying vec3 vHaus;\n#ifdef SOCKEL\nattribute float _sockel; varying float vSockel;\n#endif', vVor: `
 #ifdef SOCKEL
 vSockel=_sockel;
 #endif
 vHaus=vec3(0.);
 #ifdef USE_MAP
 vHaus=vec3(vMapUv*uMass.xy, fract(dot(floor(color.rgb*255.+.5),vec3(.6131,.3717,.8093))));
 vec2 vs_=floor(fract(vec2(dot(color.rgb,vec3(91.7,57.3,33.1)),dot(color.rgb,vec3(41.3,77.9,63.7)))*7.)*uRaster)/uRaster;
 #ifdef GANZ
 vs_.y=0.;
 #endif
 vMapUv+=vs_;
 #ifdef USE_NORMALMAP
 vNormalMapUv+=vs_;
 #endif
 #ifdef USE_ROUGHNESSMAP
 vRoughnessMapUv+=vs_; vMetalnessMapUv+=vs_; vAoMapUv+=vs_;
 #endif
 #endif`,
      kopf: `varying vec3 vHaus; uniform vec2 uRaster; uniform vec3 uMass, uGrund, uFugen; float gEigen=0.; vec3 gOrm=vec3(1.,.9,0.);
// HOCH = Meter über dem Wandfuß. Ohne Sockelhöhe (Berlin) steht der Fuß bei y = 0
#ifdef SOCKEL
varying float vSockel;
#define HOCH (vWelt.y-vSockel)
#else
#define HOCH vWelt.y
#endif
#ifdef ERDGESCHOSS
uniform sampler2D uEg, uEgOrm;
#endif
float wolke(vec2 p){ vec2 i=floor(p), f=p-i; f=f*f*(3.-2.*f); return mix(mix(rausch(i),rausch(i+vec2(1.,0.)),f.x),mix(rausch(i+vec2(0.,1.)),rausch(i+1.),f.x),f.y); }`,
      farbe: `
 #ifdef USE_MAP
 // vWand = Stelle auf der Wand in Metern. vEg = Achse und Geschoss im Erdgeschossbild, was unten ist (vierter Farbwert), Würfel des Hauses
 #ifdef USE_COLOR_ALPHA
 float art_=vColor.a;
 #else
 float art_=1.;
 #endif
 vec2 vWand=vHaus.xy; vec4 vEg=vec4(vWand/uMass.xy*uRaster/vec2(uMass.z,1.),art_,vHaus.z);
 vec2 modul=floor(vMapUv); float z1=rausch(modul+floor(vWelt.xz*.011)*7.), z2=rausch(modul.yx*1.7+3.1);
 #ifdef USE_ROUGHNESSMAP
 // Die Hausfarbe gilt für Putz und Stein, nicht für Scheiben und Rahmen
 float mauer=smoothstep(.45,.68,texture2D(roughnessMap,vRoughnessMapUv).g);
 #else
 float mauer=1.;
 #endif
 #ifdef SPIEGEL
 mauer=1.;
 #endif
 vec3 haus=vColor.rgb*1.25; diffuseColor.rgb*=mix(vec3(1.),haus,mauer)*(.94+.12*z1);
 vec2 egX=dFdx(vEg.xy), egY=dFdy(vEg.xy), meter=fwidth(vWand);
 if(vEg.z>.6 && vEg.z<.9){
  // Brandwand: Putz mit Wolken und Läufern, oder Mauerwerk
  float w=wolke(vWand*.23+vEg.w*50.)*.6+wolke(vWand*vec2(.9,.6)+9.)*.4, lauf=wolke(vec2(vWand.x*1.9+vEg.w*91.,vWand.y*.11)), fein=rausch(floor(vWand*22.))*(1.-clamp(max(meter.x,meter.y)*16.,0.,1.));
  vec3 c=uGrund*haus*(.83+.22*w+.05*smoothstep(.45,.95,lauf)*w+.07*fein);
  #ifdef FUGEN
  vec2 f=vWand/uFugen.xy; float reihe=floor(f.y); f.x+=reihe*uFugen.z; vec2 k=abs(fract(f)-.5)*uFugen.xy, rand=uFugen.xy*.5-k;
  #ifdef ZIEGEL
  float sicht=1.-clamp(max(meter.x/.25,meter.y/.075)*1.5,0.,1.), fug=1.-smoothstep(.004,.009+meter.y*.7,min(rand.x,rand.y)), stein=rausch(vec2(floor(f.x),reihe));
  c=mix(c,c*(.72+.5*stein)*mix(vec3(1.),vec3(1.06,.96,.92),step(.6,fract(stein*7.))),sicht*.85); c=mix(c,vec3(dot(c,vec3(.4)))*vec3(1.1,1.04,.95)+.05,fug*sicht*.75);
  #else
  c*=1.-.34*(1.-smoothstep(.006,.012+max(meter.x,meter.y)*.8,min(rand.x,rand.y)))*clamp(.02/max(max(meter.x,meter.y),.004),0.,1.); c*=.955+.09*rausch(floor(f)+vEg.w*17.);
  #endif
  #endif
  if(vEg.z>.8){ float t=fract(vWand.x/8.7), l=smoothstep(.0,.012+meter.x*.12,t)*(1.-smoothstep(.36,.372+meter.x*.12,t)); c*=mix(.86,1.1,l)*(1.-.35*smoothstep(.36,.366,t)*(1.-smoothstep(.366,.384+meter.x*.1,t)))*mix(.6,1.,smoothstep(1.05,1.15,HOCH)); }
  diffuseColor.rgb=c; gEigen=1.; gOrm=vec3(1.,.9,0.);
 }
 #ifdef ERDGESCHOSS
 else if(vEg.z<.6 && vEg.y<1.){
  // Drei Blöcke im Bild: Läden mit Schild, Hauseingänge, Schaufenster ohne Schrift (je Haus eine durchlaufende Reihe). Gleiche Nachbarn sind ausgeschlossen
  float nr=floor(vEg.x), glasfront=step(.17,vEg.z)*step(vEg.z,.3), wahl=mix(mod(nr*4.+floor(vEg.w*8.999)+floor(nr/9.)*2.,9.),mod(nr,3.)+floor(vEg.w*2.999)*3.,glasfront);
  vec2 drin=clamp(vec2(fract(vEg.x),vEg.y),.004,.996), feld=vec2(mod(wahl,3.)+(vEg.z>.3?3.:glasfront*6.),floor(wahl/3.)), m6=vec2(1./9.,1./3.), t=(feld+drin)*m6;
  diffuseColor.rgb=textureGrad(uEg,t,egX*m6,egY*m6).rgb; gOrm=textureGrad(uEgOrm,t,egX*m6,egY*m6).rgb; gEigen=1.;
  diffuseColor.rgb*=mix(vec3(1.),haus,(vEg.z>.3?.9:.45*(1.-glasfront*.4))*smoothstep(.45,.68,gOrm.g));
 }
 #endif
 #endif
 // Schmutz und Verschattung zum Gehweg hin, leichte Auswaschung nach oben
 diffuseColor.rgb*=mix(.74,1.,smoothstep(-.3,2.6,HOCH))*(.96+.04*smoothstep(0.,40.,HOCH));`,
      // Scheiben sind nie alle gleich: je Feld etwas anders blank
      rauheit: `
 #ifdef USE_MAP
 roughnessFactor=clamp(roughnessFactor+(z2-.5)*.10*(1.-roughnessFactor),.05,1.); roughnessFactor=mix(roughnessFactor,max(gOrm.g,.06),gEigen);
 #endif`,
      normale: ' metalnessFactor=mix(metalnessFactor,gOrm.b,gEigen); normal=normalize(mix(normal,nonPerturbedNormal,max(gEigen,.75*(1.-smoothstep(.14,.34,roughnessFactor)))));',
      verdeckung: orm ? 'mix(texture2D( aoMap, vAoMapUv ).r, gOrm.r, gEigen)' : '',
      ende: ' outgoingLight*=mix(.84,1.,smoothstep(0.,8.,HOCH));'
    });
    stile[stil] = { material: m, breite: q.breite_m ?? 6, hoehe: q.hoehe_m ?? 6.8 };
  }
  return stile;
}

function stileFreigeben(stile, bilder) {
  const spiel = new Set(Object.values(bilder ?? {}));
  for (const { material: m } of Object.values(stile)) { for (const t of Object.values(m)) if (t?.isTexture && !spiel.has(t)) t.dispose(); m.dispose(); }
}

async function glbLaden(name) {
  const a = await holen(name);
  if (!a) return null;
  const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder);
  const g = await l.parseAsync(await a.arrayBuffer(), FOLDER + name.replace(/[^/]*$/, ''));
  g.scene.updateMatrixWorld(true);
  return g.scene;
}

// Prismen aus Grundrissen, solange gebaeude.glb fehlt, und für die geplanten Hochhäuser
function prismen(liste, stile) {
  const ablage = {};
  const eintrag = (name, punkt, normale, uv) => {
    const a = ablage[name] ??= { p: [], n: [], uv: [], c: [] };
    a.p.push(...punkt); a.n.push(...normale); a.uv.push(...uv); a.c.push(.8, .8, .8);
  };
  for (const { punkte, unten = 0, oben, stil } of liste) {
    const s = stile[stil], flaeche = ShapeUtils.area(punkte.map(([x, z]) => new Vector2(x, z)));
    const p = flaeche > 0 ? punkte : [...punkte].reverse(), kachel = [Math.floor(p[0][0] / 400), Math.floor(p[0][1] / 400)].join('_');
    let weg = 0;
    const geschoss = s.hoehe / Math.max(.25, Math.round(s.hoehe / 3.4)), h = Math.max(1, Math.round((oben - unten) / geschoss)) * geschoss;
    for (let i = 0; i < p.length; i++) {
      const a = p[i], b = p[(i + 1) % p.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l < .05) continue;
      const n = [(b[1] - a[1]) / l, 0, -(b[0] - a[0]) / l], felder = Math.max(1, Math.round(l / s.breite)), u0 = 0, u1 = l < s.breite * .4 ? l / s.breite : felder;
      for (const [q, y, u] of [[a, unten, u0], [a, oben, u0], [b, oben, u1], [a, unten, u0], [b, oben, u1], [b, unten, u1]])
        eintrag(`wand_${stil}__${kachel}`, [q[0], y, q[1]], n, [u, (y - unten) / (oben - unten) * h / s.hoehe]);
      weg += l;
    }
    const v2 = p.map(([x, z]) => new Vector2(x, z));
    for (const t of ShapeUtils.triangulateShape(v2, [])) for (const k of [t[0], t[2], t[1]]) eintrag(`dach__${kachel}`, [p[k][0], oben, p[k][1]], [0, 1, 0], p[k]);
  }
  const g = new Group();
  for (const [name, a] of Object.entries(ablage)) {
    const b = new BufferGeometry();
    for (const [k, w, n] of [['position', a.p, 3], ['normal', a.n, 3], ['uv', a.uv, 2], ['color', a.c, 3]]) b.setAttribute(k, new Float32BufferAttribute(w, n));
    const m = new Mesh(b); m.name = name; g.add(m);
  }
  return g;
}

function gebaeudeAnziehen(wurzel, stufen, stile, detail, dachCache) {
  const meshes = [];
  wurzel.updateMatrixWorld(true);
  wurzel.traverse(m => {
    if (!m.isMesh) return;
    // Stilnamen mit Unterstrich (station_beton) bis zum doppelten Unterstrich lesen; sonst wie bisher das erste Wort (Berlin)
    const name = /^(dach|wand_)/.test(m.name) ? m.name : m.parent?.name ?? m.name, kurz = name.match(/^wand_([a-z]+)/)?.[1], lang = name.match(/^wand_([a-z_]+?)(?:__|$)/)?.[1], stil = lang && stile[lang] ? lang : kurz;
    m.geometry.computeBoundingBox(); m.geometry.computeBoundingSphere(); m.userData.kachel = name.split('__')[1] ?? name;
    if (name.startsWith('dach')) {
      const k = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld);
      const drin = s => s && k.min.x >= s.x0 - 1 && k.max.x <= s.x1 + 1 && k.min.z >= s.z0 - 1 && k.max.z <= s.z1 + 1;
      const wunsch = m.userData.boden ?? m.parent?.userData.boden, n = stufen[wunsch] ? wunsch : ['nah', 'mitte'].find(n => drin(stufen[n])) ?? 'fern';
      m.material = dachCache[n] ??= dachMaterial(stufen[n], detail); m.userData.art = 'dach';
    } else if (stil && stile[stil]) {
      m.material = stile[stil].material; m.userData.art = stil;
      if (!m.geometry.getAttribute('color')) m.geometry.setAttribute('color', new BufferAttribute(new Uint8Array(m.geometry.attributes.position.count * 3).fill(204), 3, true));
    } else {
      // Jedes Bild einmal zählen: Bilder aus bildTextur sind dort schon gezählt (gepackte mit ihrer echten Größe), geteilte Bilder nicht je Netz.
      // Vorher zählte jedes Stationsnetz die drei 2048er-Bilder neu (Schätzung 1531 MB statt rund 230 MB, budget_raster)
      for (const t of ['map', 'normalMap', 'roughnessMap']) { const tex = m.material[t]; if (!tex) continue; tex.anisotropy = 4; if (!tex.userData.gezaehlt) { tex.userData.gezaehlt = 1; merke(tex.image.width, tex.image.height, 4, true); } }
      if (!m.material.userData.berlin) { veredeln(m.material, { name: 'objekt' }); m.material.userData.berlin = 1; }
      m.userData.art = 'objekt';
    }
    m.castShadow = m.receiveShadow = true; m.matrixAutoUpdate = false; m.updateMatrix(); if (m.userData.art !== 'objekt' && !BISHER.has('seite')) rueckseitenNurNah(m);
    meshes.push(m);
  });
  return meshes;
}

// Gespiegelte Randhäuser hinter der Flugzone. Das Luftbild wird dort genauso gespiegelt, Dächer und Grundrisse passen also.
// Bis 300 m hinter dem Rand die echten Formen, dahinter bis 1700 m nur noch Quader in Grundriss, Höhe und Dachfarbe der Vorlage.
function kulisse(meshes, stufen, detail, haeuser) {
  const tiefe = 300, seiten = { w: [], o: [], n: [], s: [] }, v = new Vector3(), g = new Group();
  for (const m of meshes) if (m.userData.art !== 'objekt') {
    const b = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld);
    if (b.min.x < KARTE.x0 + tiefe) seiten.w.push(m); if (b.max.x > KARTE.x1 - tiefe) seiten.o.push(m);
    if (b.min.z < KARTE.z0 + tiefe) seiten.n.push(m); if (b.max.z > KARTE.z1 - tiefe) seiten.s.push(m);
  }
  const material = veredeln(new MeshStandardMaterial({ roughness: .85, vertexColors: true, side: BISHER.has('seite') ? DoubleSide : FrontSide }), {   // steht immer mindestens 200 m weit weg
    name: 'kulisse', uniforms: { uBild: { value: stufen.fern.tex }, uDetail: { value: detail }, uRect: { value: stufen.fern.rect } }, kopf: LUFTBILD + '\nvarying float vDach;',
    vKopf: 'varying float vDach;', vNach: '\n#ifdef USE_INSTANCING\n vDach=step(.5,normal.y);\n#else\n vDach=step(2.,color.r+color.g+color.b-.99);\n#endif',
    farbe: `
 if(vDach>.5) diffuseColor.rgb=texture2D(uBild,bildUv(vWelt.xz)).rgb;
 else { vec2 f=vec2(dot(vWelt.xz,vec2(.71,.7))/3.1,vWelt.y/3.3), k=fract(f), w=fwidth(f); float a=clamp(max(w.x,w.y)*1.6,0.,1.);
  float fen=step(.28,k.x)*step(k.x,.74)*step(.3,k.y)*step(k.y,.8); diffuseColor.rgb*=1.-.6*mix(fen,.23,a); }`
  });
  // Je 1640 m Rand ein eigenes Netz, damit nur gezeichnet wird, was im Blick liegt. Wände reichen etwas weiter als Dächer, sonst schwebten am Ende welche
  const abschnitte = (liste, k) => {
    const quer = k === 'w' || k === 'o' ? 0 : 2, laengs = 2 - quer, rand = { w: KARTE.x0, o: KARTE.x1, n: KARTE.z0, s: KARTE.z1 }[k], von = laengs ? KARTE.z0 : KARTE.x0, koerbe = [], nv = new Vector3();
    for (const m of liste) {
      const a = m.geometry.attributes, id = m.geometry.index, anzahl = a.position.count, q = new Float32Array(anzahl * 3), nummern = [], grenze = tiefe - (m.userData.art === 'dach') * 25, f = m.userData.art === 'dach' ? [255, 255, 255] : new Color(m.userData.art === 'glas' ? 0x7f888d : ERSATZFARBE[m.userData.art]).multiplyScalar(.78).toArray().map(x => x * 255);
      for (let i = 0; i < anzahl; i++) v.fromBufferAttribute(a.position, i).applyMatrix4(m.matrixWorld).toArray(q, i * 3);
      for (let i = 0, e = id?.count ?? anzahl; i < e; i += 3) {
        const A = id ? id.getX(i) : i, B = id ? id.getX(i + 1) : i + 1, C = id ? id.getX(i + 2) : i + 2, mitte = o => (q[A * 3 + o] + q[B * 3 + o] + q[C * 3 + o]) / 3;
        if (Math.abs(mitte(quer) - rand) > grenze) continue;
        const s = Math.max(0, Math.floor(Math.min(mitte(laengs) - von, laengs ? 0 : 3279) / 1640)), korb = koerbe[s] ??= { p: [], n: [], c: [], ix: [] }, nr = nummern[s] ??= new Int32Array(anzahl).fill(-1);
        for (const e of [A, B, C]) {
          if (nr[e] < 0) { nr[e] = korb.p.length / 3; korb.p.push(q[e * 3], q[e * 3 + 1], q[e * 3 + 2]); nv.fromBufferAttribute(a.normal, e).transformDirection(m.matrixWorld); korb.n.push(nv.x * 127, nv.y * 127, nv.z * 127); korb.c.push(f[0], f[1], f[2]); }
          korb.ix.push(nr[e]);
        }
      }
    }
    return koerbe.filter(Boolean).map(({ p, n, c, ix }) => {
      const b = new BufferGeometry(); b.setAttribute('position', new Float32BufferAttribute(p, 3)); b.setAttribute('normal', new BufferAttribute(new Int8Array(n), 3, true)); b.setAttribute('color', new BufferAttribute(new Uint8Array(c), 3, true));
      b.setIndex(new BufferAttribute(new Uint32Array(ix), 1)); b.computeBoundingSphere(); return b;
    });
  };
  const spiegel = { w: [2 * KARTE.x0, 1], o: [2 * KARTE.x1, 1], n: [2 * KARTE.z0, 0], s: [2 * KARTE.z1, 0] };
  for (const [k, liste] of Object.entries(seiten)) for (const b of abschnitte(liste, k)) {
    const m = new Mesh(b, material), [ort, inX] = spiegel[k];
    inX ? (m.scale.x = -1, m.position.x = ort) : (m.scale.z = -1, m.position.z = ort);
    m.name = 'kulisse_' + k; g.add(m);
  }
  const quader = fernhaeuser(haeuser ?? [], material); for (const m of quader) g.add(m);
  g.traverse(m => { m.matrixAutoUpdate = false; m.updateMatrix(); });
  return g;
}
// Häuser als Quader, an den vier Kartenrändern und über Eck gespiegelt. haeuser: Einträge aus gebaeude/kollision.json
function fernhaeuser(haeuser, material) {
  const alle = [], farben = [0xb3a58a, 0x9c9686, 0xa89a80, 0x8d8a84, 0xb9b0a0, 0x97826c, 0x7f888d, 0xa7a49b];
  for (const [p, unten, oben] of haeuser) {
    if (unten > 2 || oben < 5 || p.length < 3) continue;
    let f = 0, best = null; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; f += p[i][0] * q[1] - q[0] * p[i][1]; } f = Math.abs(f / 2); if (f < 120) continue;
    for (let i = 0; i < p.length; i++) {
      const q = p[(i + 1) % p.length], l = Math.hypot(q[0] - p[i][0], q[1] - p[i][1]); if (l < 2) continue; const a = (q[0] - p[i][0]) / l, b = (q[1] - p[i][1]) / l;
      let s0 = 1e9, s1 = -1e9, t0 = 1e9, t1 = -1e9; for (const [x, z] of p) { const s = x * a + z * b, t = z * a - x * b; s0 = Math.min(s0, s); s1 = Math.max(s1, s); t0 = Math.min(t0, t); t1 = Math.max(t1, t); }
      const g = (s1 - s0) * (t1 - t0); if (!best || g < best[0]) best = [g, (s0 + s1) / 2, (t0 + t1) / 2, s1 - s0, t1 - t0, a, b];
    }
    if (!best) continue; const [g, s, t, b, l, a, c] = best, k = Math.sqrt(Math.max(.45, f / g));
    alle.push({ x: s * a - t * c, z: s * c + t * a, w: Math.atan2(-c, a), b: b * k, l: l * k, h: oben, f, farbe: farben[Math.abs(Math.round(s * 7 + t * 3)) % farben.length] });
  }
  const wuerfel = new BoxGeometry(1, 1, 1).translate(0, .5, 0), id = [...wuerfel.index.array]; id.splice(18, 6); wuerfel.setIndex(id);      // ohne Unterseite
  wuerfel.setAttribute('color', new Float32BufferAttribute(new Float32Array(72).fill(1), 3));
  const netze = [], lage = new Matrix4(), dreh = new Matrix4(), f = new Color();
  for (const [a, b] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {
    const da = [];
    for (const q of alle) {
      let { x, z, w } = q; if (a) { x = 2 * (a < 0 ? KARTE.x0 : KARTE.x1) - x; w = -w; } if (b) { z = 2 * (b < 0 ? KARTE.z0 : KARTE.z1) - z; w = -w; }
      const d = Math.max(KARTE.x0 - x, x - KARTE.x1, KARTE.z0 - z, z - KARTE.z1); if (d > (a && b ? 0 : 290) && d < 1700 && (d < 900 || q.f > 250)) da.push([x, z, w, q]);
    }
    if (!da.length) continue; const m = new InstancedMesh(wuerfel, material, da.length); m.name = 'kulisse_fern';
    da.forEach(([x, z, w, q], i) => { m.setMatrixAt(i, lage.makeRotationY(w).multiply(dreh.makeScale(q.b, q.h, q.l)).setPosition(x, 0, z)); m.setColorAt(i, f.set(q.farbe).multiplyScalar(.78)); });
    m.computeBoundingSphere(); netze.push(m);
  }
  return netze;
}

// ---------------------------------------------------------------- Bäume

function ersatzBaum() {
  const p = [], n = [], c = [], dazu = (g, dx, dy, dz, farbe) => {
    g = g.toNonIndexed(); g.computeVertexNormals();
    for (let i = 0; i < g.attributes.position.count; i++) {
      p.push(g.attributes.position.getX(i) + dx, g.attributes.position.getY(i) + dy, g.attributes.position.getZ(i) + dz);
      n.push(g.attributes.normal.getX(i), g.attributes.normal.getY(i), g.attributes.normal.getZ(i)); c.push(...farbe);
    }
  };
  dazu(new CylinderGeometry(.015, .024, .4, 6), 0, .2, 0, [.16, .11, .07]);
  for (const [x, y, z, r] of [[0, .62, 0, .27], [.14, .5, .06, .2], [-.12, .52, -.08, .21], [.02, .8, .03, .18]]) dazu(new IcosahedronGeometry(r, 2), x, y, z, [.07, .13, .035]);
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('normal', new Float32BufferAttribute(n, 3)); g.setAttribute('color', new Float32BufferAttribute(c, 3));
  return new Mesh(g, new MeshStandardMaterial({ vertexColors: true, roughness: .9 }));
}

const WIND = `
#ifdef USE_INSTANCING
 float ph_=instanceMatrix[3][0]*.13+instanceMatrix[3][2]*.17, st_=max(0.,position.y-.22);
 transformed.x+=st_*.010*sin(uZeit*1.3+ph_)+st_*.004*sin(uZeit*3.7+ph_+position.y*21.+position.x*17.);
 transformed.z+=st_*.008*sin(uZeit*1.1+ph_*1.7)+st_*.004*sin(uZeit*4.1+ph_+position.z*19.);
#endif`;

// Weiche Laubkanten über die Kantenglättung. Die Deckkraft der Zeichenfläche bleibt dabei 1, sonst schimmert in WebKit die Seite durch
const LAUBKANTE = { alphaTest: .4, alphaToCoverage: true, blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor };
const drehung = i => (i * 2.399963) % 6.2831853;
// Laub lässt Sonne durch: im Gegenlicht leuchtet es, statt schwarz zu werden
// Der flache Glanz der Blattkarten bleicht sonst die Kronenränder aus; dafür scheint die Sonne grün durch die Blätter
const LAUBLICHT = `
 outgoingLight-=reflectedLight.directSpecular*.88;
 #if NUM_DIR_LIGHTS > 0
 float gegen_=pow(saturate(dot(-geometryViewDir,directionalLights[0].direction)),3.); outgoingLight+=diffuseColor.rgb*directionalLights[0].color*vec3(.30,.34,.10)*gegen_;
 #endif
 outgoingLight+=diffuseColor.rgb*vec3(.52,.56,.25)*.5;`;
const LAUBTON = ' diffuseColor.rgb=mix(vec3(dot(diffuseColor.rgb,vec3(.3,.6,.1))),diffuseColor.rgb,.74)*vec3(1.04,.98,.9);';

// Laub besteht aus vielen Blattkarten übereinander, und weil sie Löcher haben, rechnet der Grafikchip jede verdeckte Schicht voll mit. Deshalb zeichnen die
// Baummodelle erst nur ihre Tiefe und dann jedes sichtbare Pixel genau einmal. Dicht über dem Park halbiert das die Zeit je Bild, das Bild bleibt gleich.
// Beide Durchgänge müssen dieselbe Tiefe treffen: gleicher Wind, gleiche Rechnung, "invariant". Schatten wirft der Tiefendurchgang, er kennt die Löcher.
// deckung: Deckung je Mip-Stufe anheben (Laubatlas des Waldes, dessen ferne Stufen sonst unter die Schwelle fallen)
function laubTiefe(stoff, deckung = false) {
  const m = new MeshBasicMaterial({ map: stoff.map, side: DoubleSide, shadowSide: DoubleSide, alphaTest: .4, alphaToCoverage: true, colorWrite: false });
  m.onBeforeCompile = s => {
    s.uniforms.uZeit = U.zeit; ecken(s, 'invariant gl_Position;', WIND, '');
    s.fragmentShader = 'uniform sampler2D map; varying vec2 vMapUv; void main(){ float a=texture2D(map,vMapUv).a;' + (deckung ? ' vec2 gm=fwidth(vMapUv*vec2(textureSize(map,0))); float mip=max(0.,log2(max(max(gm.x,gm.y),1e-4))); a=max(a*(1.+mip*.3),textureLod(map,vMapUv,min(mip,2.5)).a);' : '') + ' a=smoothstep(.4,.4+fwidth(a),a); if(a==0.) discard; gl_FragColor=vec4(0.,0.,0.,a); }';
  };
  m.customProgramCacheKey = () => deckung ? 'wald-laubtiefe' : 'berlin-laubtiefe';
  Object.assign(stoff, { depthFunc: EqualDepth, depthWrite: false, alphaTest: 0, alphaToCoverage: false, blending: NormalBlending });
  return m;
}

class Baeume {
  // spiegel = Rechteck, an dessen Rändern Luftbild und Bäume gespiegelt weitergehen (Berlin), boden(x, z) = Geländehöhe (ohne: 0)
  constructor(instanzen, modelle, impostor, gruppe, reichweite, krone, spiegel = KARTE, boden = null) {
    this.krone = krone; this.spiegel = spiegel; this.boden = boden; this.R = reichweite; this.alle = instanzen; this.letzte = new Vector3(1e9, 0, 0); this.zellen = new Map(); this.m = new Matrix4();
    // Wie viele Bäume als Modell stehen (davon ganz fein), 175/20. Karten mit Gelände: ?modelle=<alle>,<fein> zum Messen (Prüfung T3). Weniger Modelle sparen
    // im dichten Wald 0,4–1 ms, zeigen aber Sträucher in 40–50 m als hellere Baumbilder (Bilder 23.12.), deshalb bleibt es bei 175/20
    const zahl = boden && param.get('modelle')?.split(',').map(Number); this.zahl = zahl?.length === 2 && zahl.every(n => n >= 0 && n <= 175) ? zahl : [175, 20];
    this.lod = { value: new Vector4(0, 0, 0, 0) };
    instanzen.forEach((b, i) => { const k = Math.floor(b[0] / 64) + ',' + Math.floor(b[1] / 64); this.zellen.has(k) ? this.zellen.get(k).push(i) : this.zellen.set(k, [i]); });
    this.arten = modelle.map(a => ['nah', 'mittel'].map(st => a[st].map(q => {
      const netz = (stoff, reihe) => { const n = new InstancedMesh(q.geometry, stoff, st === 'nah' ? 24 : 420); n.frustumCulled = n.visible = false; n.count = 0; n.name = 'baum_' + st; n.renderOrder = reihe; gruppe.add(n); return n; };
      const im = netz(q.material, 10), tiefe = q.material.userData.tiefe, wirft = tiefe ? netz(tiefe, 9) : im;
      im.instanceMatrix.setUsage(DynamicDrawUsage); im.receiveShadow = wirft.castShadow = true;
      if (tiefe) { wirft.instanceMatrix = im.instanceMatrix; im.userData.tiefe = wirft; }
      if (st === 'mittel') { wirft.onBeforeShadow = () => { wirft.count = im.userData.schatten; }; wirft.onAfterShadow = () => { wirft.count = im.userData.alle; }; }
      return im;
    })));
    // Den Schatten der feinen Bäume wirft ihre einfache Fassung: sie wird nur im Schattenbild gezeichnet, dort genügt der Umriss
    this.umriss = modelle.map(a => a.mittel.map(q => {
      const im = new InstancedMesh(q.geometry, q.material.userData.tiefe ?? q.material, 24); im.instanceMatrix.setUsage(DynamicDrawUsage); im.frustumCulled = false; im.castShadow = true; im.count = 0; im.userData.n = 1; im.name = 'baum_umriss'; gruppe.add(im);
      im.onBeforeShadow = () => { im.count = im.userData.n; }; im.onAfterShadow = () => { im.count = 0; }; return im;
    }));
    this.arten.forEach((a, i) => { if (this.umriss[i].length) for (const q of a[0]) (q.userData.tiefe ?? q).castShadow = false; });
    if (impostor) this.fernBauen(impostor, gruppe);
  }
  // Alle weit entfernten Bäume in wenigen Zeichenaufrufen. Jede Fläche zeigt zur Kamera und holt sich aus dem Atlas die
  // Ansicht, die zu Blickhöhe und Himmelsrichtung passt. Was gerade als Modell steht, klappt der Vertexshader weg.
  // deckung (Waldsatz): Farbe und Deckung aus einer schärferen Mip-Stufe. Der Atlas hat weißen, nicht ausgeweiteten Hintergrund und kleine Kronen je Feld,
  // in den kleinen Stufen verschwinden sonst die Kronen und nur weiße Stämme bleiben
  fernBauen({ tex, norm, plan, deckung }, gruppe) {
    // Hinter dem Kartenrand ist das Luftbild gespiegelt, die Bäume stehen dort also auch gespiegelt
    const R = 420, alle = [...this.alle], S = this.spiegel; if (S) for (const [k, rand, um] of [[0, S.x0, 1], [0, S.x1, -1], [1, S.z0, 1], [1, S.z1, -1]]) for (const b of this.alle) if ((b[k] - rand) * um < R) { const c = [...b]; c[k] = 2 * rand - b[k]; alle.push(c); }
    const flaeche = [['position', new Float32BufferAttribute([-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0], 3)], ['normal', new Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], 3)], ['uv', new Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2)]], reihe = new BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
    const el = plan.elevationen_grad.map(x => x * Math.PI / 180);
    // Karten mit Gelände (Prüfung T3): Tiefen-Vorlauf wie beim Laub der Modelle. Erst nur die Deckung ins Tiefenbild, danach Farbe und Licht genau einmal je Pixel.
    // Ohne ihn rechnet der Grafikchip jede der hintereinander stehenden Kronen eines Waldrands ganz durch (Alphatest schaltet das frühe Verwerfen ab). ?ohnevorlauf zum Vergleich
    const vorlauf = !!this.boden && !param.has('ohnevorlauf');
    const einheiten = { uLod: this.lod, uNorm: { value: norm }, uRahmen: { value: plan.rahmen_m }, uGitter: { value: new Vector2(plan.spalten, plan.zeilen) }, uEl: { value: new Vector4(...el) } };
    const vKopf = (vorlauf ? 'invariant gl_Position; ' : '') + 'attribute vec4 ort, wahl; uniform vec4 uLod, uEl; uniform float uRahmen; uniform vec2 uGitter; varying float vTon; varying vec3 vRe, vAuf, vZu;';
    const vNach = `
 vec3 mitte=vec3(ort.x,ort.z*.5+wahl.w,ort.y), zu=normalize(cameraPosition-mitte); float fl=max(length(zu.xz),1e-4); vec3 re=vec3(zu.z,0.,-zu.x)/fl, auf=cross(zu,re);
 float e=asin(clamp(zu.y,-1.,1.)), st=step((uEl.x+uEl.y)*.5,e)+step((uEl.y+uEl.z)*.5,e)+step((uEl.z+uEl.w)*.5,e);
 float cw=cos(wahl.y), sw=sin(wahl.y), az=atan(zu.x*cw+zu.z*sw, zu.z*cw-zu.x*sw), seite=mod(floor(az/1.5707963+.5),4.);
 float nr=wahl.x*16.+st*4.+seite; vec2 feld=vec2(mod(nr,uGitter.x),uGitter.y-1.-floor(nr/uGitter.x));
 wp_=vec4(mitte+(re*position.x*ort.w+auf*position.y*mix(ort.z,ort.w,fl<.97?zu.y*zu.y:0.))*uRahmen,1.);
 if(distance(ort.xy,uLod.xy)<uLod.z) wp_=vec4(0.,-50.,0.,1.);
 vTon=wahl.z; vMapUv=(feld+mix(vec2(.012),vec2(.988),uv))/uGitter; vRe=re; vAuf=auf; vZu=zu;`;
    const machStoff = () => veredeln(new MeshStandardMaterial({ map: tex, ...LAUBKANTE, roughness: .95, side: DoubleSide }), {
      name: 'baumfern' + (deckung ? 'W' : ''), uniforms: einheiten,
      vKopf, vNach,
      kopf: 'varying float vTon; varying vec3 vRe, vAuf, vZu; uniform sampler2D uNorm;',
      farbe: (deckung ? ' { vec2 gm=fwidth(vMapUv*vec2(textureSize(map,0))); float mip=max(0.,log2(max(max(gm.x,gm.y),1e-4))); vec4 sc=textureLod(map,vMapUv,min(mip,1.)); diffuseColor=vec4(diffuse*sc.rgb,opacity*min(1.,sc.a*(1.+mip*.25))); }' : '') + LAUBTON + ' diffuseColor.rgb*=mix(vec3(.86,.92,.84),vec3(1.14,1.08,.94),vTon);',
      normale: norm ? ' vec3 nB=texture2D(uNorm,vMapUv).xyz*2.-1.; normal=normalize((viewMatrix*vec4(vRe*nB.x+vAuf*nB.y+vZu*nB.z,0.)).xyz);' : ' normal=normalize((viewMatrix*vec4(vZu*.5+vec3(0.,.8,0.),0.)).xyz);',
      ende: LAUBLICHT
    });
    const stoff = machStoff();
    let tiefe = null, stoffV = null; this.vorlauf = [];
    if (vorlauf) {
      tiefe = new MeshBasicMaterial({ map: tex, side: DoubleSide, alphaTest: .4, alphaToCoverage: true, colorWrite: false });
      tiefe.onBeforeCompile = s => {
        Object.assign(s.uniforms, einheitlich, einheiten); ecken(s, vKopf, '', vNach);
        s.fragmentShader = 'uniform sampler2D map; varying vec2 vMapUv; void main(){ ' + (deckung ? 'vec2 gm=fwidth(vMapUv*vec2(textureSize(map,0))); float mip=max(0.,log2(max(max(gm.x,gm.y),1e-4))); float a=min(1.,textureLod(map,vMapUv,min(mip,1.)).a*(1.+mip*.25));' : 'float a=texture2D(map,vMapUv).a;') + ' if(a<.4) discard; gl_FragColor=vec4(0.,0.,0.,a); }';
      };
      tiefe.customProgramCacheKey = () => 'baumfern-tiefe' + (deckung ? 'W' : '');
      // Deckend schreiben wie bisher: die Kanten macht die Abdeckung aus dem Vorlauf (je Abtastpunkt gleich tief oder nicht), nicht das Mischen.
      // Nur die Quadrate bis 500 m um die Kamera bekommen den Vorlauf, dahinter bleibt das bisherige Zeichnen (kleine Bilder, sonst doppelte Ecken ohne Nutzen)
      stoffV = machStoff(); Object.assign(stoffV, { depthFunc: EqualDepth, depthWrite: false, alphaTest: 0, alphaToCoverage: false });
    }
    // In Quadraten von 800 m, damit nur gerechnet wird, was im Blick liegt. Drehung und Farbton hängen an der Nummer des Baums und nicht am Quadrat, sonst
    // spränge er beim Wechsel zwischen Modell und Baumbild
    // Bäume des Baumrings (9. Feld) in eigenen Quadraten: Sie werden nur bis 3,5 km gezeichnet, weiter weg sind sie ein bis zwei Bildpunkte groß und der
    // Kronenteppich des Umlands trägt das Bild (spart im dichtesten Blick der Karte rund 70 000 Dreiecke)
    const ganz = BISHER.has('sektor'), felder = new Map(); this.ringFelder = []; alle.forEach((b, i) => { const k = ganz ? 0 : (b[8] ? 'r' : '') + Math.floor(b[0] / 800) + ',' + Math.floor(b[1] / 800); felder.has(k) ? felder.get(k).push([b, i]) : felder.set(k, [[b, i]]); });
    for (const [k, liste] of felder) {
      const g = new InstancedBufferGeometry(), n = liste.length, a = new Float32Array(n * 4), f = new Float32Array(n * 4); let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const [name, werte] of flaeche) g.setAttribute(name, werte); g.setIndex(reihe);
      liste.forEach(([b, i], j) => { a.set([b[0], b[1], b[2], this.breite(b)], j * 4); f.set([b[7] ?? b[4], drehung(i), (i * .618) % 1, b[6] ?? 0], j * 4); x0 = Math.min(x0, b[0]); x1 = Math.max(x1, b[0]); z0 = Math.min(z0, b[1]); z1 = Math.max(z1, b[1]); y0 = Math.min(y0, b[6] ?? 0); y1 = Math.max(y1, b[6] ?? 0); });
      g.setAttribute('ort', new InstancedBufferAttribute(a, 4)); g.setAttribute('wahl', new InstancedBufferAttribute(f, 4)); g.instanceCount = n;
      g.boundingSphere = new Sphere(new Vector3((x0 + x1) / 2, 15 + (y0 + y1) / 2, (z0 + z1) / 2), Math.hypot(x1 - x0, z1 - z0, y1 - y0) / 2 + 45);
      const m = new Mesh(g, stoff); m.frustumCulled = !ganz; m.renderOrder = 15; m.name = 'baum_fern'; gruppe.add(m);
      if (tiefe) {
        const t = new Mesh(g, tiefe), v = new Mesh(g, stoffV); t.frustumCulled = v.frustumCulled = !ganz; t.renderOrder = 14; v.renderOrder = 15; t.name = 'baum_fern_tiefe'; v.name = 'baum_fern';
        t.visible = v.visible = false; gruppe.add(t, v); this.vorlauf.push({ ohne: m, t, v, kugel: g.boundingSphere });
        if (k[0] === 'r') this.ringFelder.push({ kugel: g.boundingSphere, netze: [m, t, v] });
      } else if (k[0] === 'r') this.ringFelder.push({ kugel: g.boundingSphere, netze: [m] });
    }
    this.fern = true;
  }
  breite(b) { const k = this.krone[b[4]] ?? .62; return Math.min(1.7, Math.max(.6, b[3] / b[2] / k)) * b[2]; }
  // Nur wenn sich die Kamera bewegt hat: Kacheln im Umkreis durchgehen und die beiden Modellstufen füllen
  nachfuehren(p) {
    if (this.letzte.distanceToSquared(p) < 9) return false;
    this.letzte.copy(p);
    for (const f of this.vorlauf ?? []) { const nah = f.kugel.distanceToPoint(p) < 500; f.ohne.visible = !nah; f.t.visible = f.v.visible = nah; }
    for (const f of this.ringFelder ?? []) if (f.kugel.distanceToPoint(p) > 3500) for (const n of f.netze) n.visible = false; else if (f.netze.length === 1) f.netze[0].visible = true;
    const [R1, R2] = this.R, zahl = this.arten.map(() => [0, 0]), hoehe = Math.max(0, p.y - (this.boden ? this.boden(p.x, p.z) : 0) - 15), nahe = []; let rang = 0, grenze = null; let r2 = Math.sqrt(Math.max(0, R2 * R2 - hoehe * hoehe)), modelle = 0;
    for (let i = Math.floor((p.x - r2) / 64); i <= Math.floor((p.x + r2) / 64); i++) for (let j = Math.floor((p.z - r2) / 64); j <= Math.floor((p.z + r2) / 64); j++)
      for (const k of this.zellen.get(i + ',' + j) ?? []) {
        const b = this.alle[k], d = Math.hypot(b[0] - p.x, b[1] - p.z); if (d < r2) nahe.push([d, k]);
      }
    // Nur die nächsten 85 Bäume werfen einen gerechneten Schatten, weiter weg genügt der Baumschatten im Luftbild.
    // Im dichten Park den Umkreis enger ziehen: höchstens 175 Bäume als Modell, davon 20 ganz fein. Dahinter übernimmt nahtlos das Baumbild
    const [N, F] = this.zahl; nahe.sort((a, b) => a[0] - b[0]); if (this.fern && nahe.length > N) { r2 = nahe[N][0]; nahe.length = N; }
    for (const [d, k] of nahe) {
      const b = this.alle[k], art = b[4] % this.arten.length, st = modelle < F && Math.hypot(d, hoehe) < R1 ? 0 : 1; if (zahl[art][st] >= (st ? 420 : 24)) continue;
      const w = drehung(k), breit = this.breite(b), c = Math.cos(w), s = Math.sin(w);
      this.m.set(c * breit, 0, s * breit, b[0], 0, b[2], 0, b[6] ?? 0, -s * breit, 0, c * breit, b[1], 0, 0, 0, 1);
      for (const q of this.arten[art][st]) q.setMatrixAt(zahl[art][st], this.m); if (!st) for (const q of this.umriss[art]) q.setMatrixAt(zahl[art][0], this.m);
      zahl[art][st]++; modelle += 1 - st; if (++rang === 85) grenze = zahl.map(z => z[1]);
    }
    this.arten.forEach((a, i) => a.forEach((st, k) => st.forEach(q => { q.count = zahl[i][k]; q.visible = q.count > 0; q.instanceMatrix.clearUpdateRanges(); q.instanceMatrix.addUpdateRange(0, q.count * 16); q.instanceMatrix.needsUpdate = true; if (q.userData.tiefe) q.userData.tiefe.count = q.count, q.userData.tiefe.visible = q.visible; if (k) q.userData.alle = q.count, q.userData.schatten = grenze?.[i] ?? q.count; })));
    this.umriss.forEach((a, i) => a.forEach(q => { q.userData.n = zahl[i][0]; q.count = 0; q.visible = zahl[i][0] > 0; q.instanceMatrix.needsUpdate = true; }));
    this.lod.value.set(p.x, p.z, r2, 0);
    return true;
  }
}

async function baeumeBauen(w4, gruppe, altBaeume, frei) {
  const plan = await json('baeume/baeume.json'), glb = await glbLaden('baeume/baeume.glb');
  const instanzen = (plan?.instanzen ?? altBaeume.map(([x, z], i) => { const h = 8 + (i * 7.3) % 9; return [x, z, h, h * .6, i % 3]; })).filter(b => frei(b[0], b[1]));
  const modelle = [], breiten = [];
  if (glb) for (const art of plan?.arten?.map(a => a.name ?? a) ?? ['linde', 'platane', 'ahorn']) {
    const satz = {};
    for (const st of ['nah', 'mittel']) {
      satz[st] = [];
      glb.traverse(m => {
        if (!m.isMesh || ![m.name, m.parent?.name].some(n => n?.startsWith(`${art}_${st}`))) return;
        const g = m.geometry.clone().applyMatrix4(m.matrixWorld), alt = m.material;
        if (!alt.userData.berlin) {
          const laub = alt.transparent || alt.alphaTest > 0 || /blatt|laub|leaf|krone/i.test(alt.name);
          alt.userData.berlin = 1; alt.transparent = false; alt.metalness = 0;
          if (laub) { Object.assign(alt, LAUBKANTE); alt.side = DoubleSide; alt.shadowSide = DoubleSide; alt.roughness = Math.max(.6, alt.roughness); }
          for (const t of ['map', 'normalMap', 'roughnessMap', 'aoMap']) if (alt[t]) { alt[t].anisotropy = 4; merke(alt[t].image.width, alt[t].image.height, 4, true); }
          veredeln(alt, {
            name: 'baum' + (laub ? 'L' : 'S'), vKopf: 'invariant gl_Position;', vVor: WIND, farbe: LAUBTON, normale: laub ? ' normal=normalize(vNormal);' : '',
            // Laub lässt Licht durch: Rückseiten nicht schwarz werden lassen
            ende: laub ? LAUBLICHT : ''
          });
          if (laub && alt.map && !BISHER.has('laub')) alt.userData.tiefe = laubTiefe(alt);
        }
        satz[st].push({ geometry: g, material: alt });
      });
    }
    if (satz.nah.length || satz.mittel.length) {
      if (!satz.nah.length) satz.nah = satz.mittel; if (!satz.mittel.length) satz.mittel = satz.nah;
      let x0 = 0, x1 = 0; for (const q of satz.nah) { q.geometry.computeBoundingBox(); x0 = Math.min(x0, q.geometry.boundingBox.min.x); x1 = Math.max(x1, q.geometry.boundingBox.max.x); }
      breiten.push(x1 - x0); modelle.push(satz);
    }
  }
  if (!modelle.length) { const b = ersatzBaum(); veredeln(b.material, { name: 'baumersatz', vVor: WIND }); modelle.push({ nah: [b], mittel: [b] }); breiten.push(.6); }
  const bild = plan?.impostor?.elevationen_grad?.length === 4 && await bildTextur(w4, 'baeume/' + plan.impostor.datei, { wrap: ClampToEdgeWrapping });
  const norm = bild && plan.impostor.normal && await bildTextur(w4, 'baeume/' + plan.impostor.normal, { wrap: ClampToEdgeWrapping, farbe: false, halb: true }).catch(() => { vermisst.add('baeume/' + plan.impostor.normal); return null; });   // ohne Normalen sehen ferne Bäume flacher aus, mehr nicht
  const krone = (plan?.arten ?? []).map((a, i) => plan.modell?.[a]?.krone ?? breiten[i]);
  return new Baeume(instanzen, modelle, bild ? { tex: bild, norm, plan: plan.impostor } : null, gruppe, bild ? [26, 105] : [32, 420], krone);
}

// ---------------------------------------------------------------- Autos, Laternen, Bänke

// Nur im Umkreis als Modell; weiter weg genügt das Auto im Luftbild, auf dem es genau steht.
class Streu {
  constructor(liste, geometrie, material, von, reichweite, hoechstens, gruppe) {
    this.von = von; this.R = reichweite; this.max = hoechstens; this.zellen = new Map(); this.letzte = new Vector3(1e9, 0, 0); this.m = new Matrix4(); this.f = new Color();
    for (const b of liste) { const k = Math.floor(b.x / 64) + ',' + Math.floor(b.z / 64); this.zellen.has(k) ? this.zellen.get(k).push(b) : this.zellen.set(k, [b]); }
    const im = this.im = new InstancedMesh(geometrie, material, hoechstens); im.frustumCulled = false; im.castShadow = im.receiveShadow = true; im.count = 0; im.visible = false; im.name = 'streu'; im.renderOrder = 8;
    im.instanceMatrix.setUsage(DynamicDrawUsage); im.setColorAt(0, this.f.set(1, 1, 1)); gruppe.add(im);
  }
  nachfuehren(p) {
    if (this.letzte.distanceToSquared(p) < 16) return false;
    // Ferne Fassung beginnt genau dort, wo die nahe aufhört, auch wenn diese ihre Höchstzahl erreicht hat
    this.letzte.copy(p); const treffer = [], R = this.R, h = Math.max(0, p.y - 3), von = this.von?.grenze ?? this.von;
    for (let i = Math.floor((p.x - R) / 64); i <= Math.floor((p.x + R) / 64); i++) for (let j = Math.floor((p.z - R) / 64); j <= Math.floor((p.z + R) / 64); j++)
      for (const b of this.zellen.get(i + ',' + j) ?? []) { const d = Math.hypot(b.x - p.x, b.z - p.z, h); if (d < R && d >= von) treffer.push([d, b]); }
    this.grenze = R;
    if (treffer.length > this.max) { treffer.sort((a, b) => a[0] - b[0]); this.grenze = treffer[this.max][0]; treffer.length = this.max; }
    treffer.forEach(([, b], i) => { this.im.setMatrixAt(i, this.m.makeRotationY(b.r).setPosition(b.x, 0, b.z)); this.im.setColorAt(i, b.f ? this.f.set('#' + b.f) : this.f.set(1, 1, 1)); });
    this.im.count = treffer.length; this.im.visible = treffer.length > 0; this.im.instanceMatrix.needsUpdate = this.im.instanceColor.needsUpdate = true; this.da = treffer.map(t => t[1]);
    return true;
  }
}
async function streuBauen(gruppe, welt) {
  const glb = await glbLaden('objekte/objekte.glb'), plan = await json('objekte/plan.json'); if (!glb || !plan) return [];
  const nimm = n => { let m; glb.traverse(q => { if (q.isMesh && q.name === n) m = q; }); return m; }, aus = []; aus.formen = {};
  const eck = (x, z, r, b, t) => [[-b, -t], [b, -t], [b, t], [-b, t]].map(([p, q]) => [x + p * Math.cos(r) + q * Math.sin(r), z - p * Math.sin(r) + q * Math.cos(r)]);
  // Autos: nah das volle Modell, dahinter die vereinfachte Fassung mit einem Sechstel der Dreiecke. Was in einem Haus stünde, entfällt
  const autos = (plan.autos ?? []).filter(([x, z]) => !welt.hit(x, .7, z, .5)); lackieren(autos); const kompakt = autos.filter(a => a[3] === 0), kombi = autos.filter(a => a[3] === 1), fern = !!nimm('auto_kompakt_fern'), nahe = {};
  for (const [n, liste, von, R, max, b, t, h, name] of [['auto_kompakt', kompakt, 0, fern ? 52 : 95, fern ? 14 : 36, 1, 2.15, 1.45, 'Auto'], ['auto_kombi', kombi, 0, fern ? 52 : 95, fern ? 14 : 36, 1, 2.4, 1.45, 'Auto'], ['auto_kompakt_fern', kompakt, 52, 150, 95], ['auto_kombi_fern', kombi, 52, 150, 95],
    ['laterne', plan.laternen, 0, 210, 110, .13, .13, 7.8, 'Laterne'], ['bank', plan.baenke, 0, 80, 12, .9, .33, .86, 'Bank']]) {
    const m = nimm(n); if (!m || !liste?.length) continue;
    if (!m.material.userData.berlin) { m.material.userData.berlin = 1; veredeln(m.material, { name: 'streu' }); }
    const orte = liste.map(([x, z, r, , , f]) => ({ x, z, r, f: n === 'bank' ? '8f8880' : f }));            // Bankholz vergraut aus.formen[n] = [m.geometry, m.material];
    aus.push(nahe[n] = new Streu(orte, m.geometry, m.material, nahe[n.replace('_fern', '')] ?? von, R, max, gruppe)); nahe[n].art = n; if (name) for (const o of orte) welt.add(eck(o.x, o.z, o.r, b, t), 0, h, name);
  }
  // Straßenmöbel aus src/moebel.js. Teile: Reichweite, Höchstzahl, Hindernisse als [halbe Breite, halbe Tiefe, unten, oben]
  const stoff = new MeshStandardMaterial({ vertexColors: true, roughness: .62, metalness: 0 }); veredeln(stoff, { name: 'moebel' });
  for (const [n, liste, form, R, max, fest, name] of [['ampel', plan.ampeln, Moebel.ampel, 170, 40, [[.1, .1, 0, 2.5], [.22, .2, 2.5, 3.75]], 'Ampel'], ['korb', plan.koerbe, Moebel.papierkorb, 75, 24, [], ''],
    ['rad', plan.raeder, Moebel.fahrrad, 62, 60, [[.2, .85, 0, 1.02]], 'Fahrrad'], ['poller', plan.poller, Moebel.poller, 70, 90, [], ''], ['schirm', plan.schirme, Moebel.sonnenschirm, 130, 40, [[1.35, 1.35, 2.1, 2.6], [.06, .06, 0, 2.1]], 'Sonnenschirm']]) {
    if (!liste?.length) continue;
    const orte = liste.map(([x, z, r, f]) => ({ x, z, r, f })), s = new Streu(orte, form(), stoff, 0, R, max, gruppe); s.art = n; aus.push(s);
    for (const o of orte) for (const [b, t, u, h] of fest) welt.add(eck(o.x, o.z, o.r, b, t), u, h, name);
  }
  return aus;
}
// Passanten, Verkehr und Züge (src/leben.js). Strecken und Standorte aus daten/37_flecken.py und 38_leben.py
async function lebenBauen(gruppe, streu, sonne) {
  const plan = await json('objekte/plan.json') ?? {}, gleise = await json('objekte/gleise.json') ?? {}, hilfen = { veredeln, einheitlich, bildton: BILDTON, sonne }, teile = [], form = streu.formen ?? {};
  if (plan.menschen?.length && plan.menschen[0].length > 4) teile.push(new Leben.Passanten(plan.menschen, gruppe, hilfen));
  // Weiche dunkle Flächen unter parkenden Wagen und Bänken: ohne sie schweben die Modelle
  const halb = { auto_kompakt: [.84, 1.98], auto_kombi: [.88, 2.25], auto_kompakt_fern: [.84, 1.98], auto_kombi_fern: [.88, 2.25], bank: [.85, .28] }, parkend = streu.filter(s => halb[s.art]), fleck = parkend.length && new Leben.Flecken(gruppe, 230, hilfen);
  if (fleck) teile.push({ netze: [fleck.netz], nachDem: () => fleck.setzen(parkend.flatMap(s => (s.da ?? []).map(b => [b.x, b.z, b.r, ...halb[s.art], 0]))) });
  if (plan.verkehr?.length && form.auto_kompakt) teile.push(new Leben.Verkehr(gruppe, ['auto_kompakt', 'auto_kombi'].map(n => ({ nah: form[n], fern: form[n + '_fern'] ?? form[n] })), plan.verkehr, new Leben.Flecken(gruppe, 90, hilfen, .027)));
  const zug = (teil, mass, gleis, fahrten) => teile.push(new Leben.Zuege(gruppe, teil, mass, fahrten.map(([nr, zurueck, halte, pause, v, a, ab]) => { const weg = new Leben.Weg(zurueck ? [...gleis[nr]].reverse() : gleis[nr]), p = new Leben.Fahrplan(weg.laenge, v, halte.map(([x, z]) => weg.naechster(x, z)), pause, a); return { weg, plan: p, ab: ab(p) }; }), hilfen));
  // Zur Zeit 1 (Standbild im Menü) steht ein Zug im Bahnhof Alexanderplatz, alle anderen sind verteilt
  if (gleise.bahn?.length > 3) { const halte = [[-98, -10], [-640, -78]]; zug(Wahr.sbahnTeile(8), { n: 8, takt: Wahr.WTAKT, achse: 6.05, y: Wahr.SCHIENE, halbBreite: 1.5, halbLaenge: 9.15, hoehe: 3.65, name: 'S-Bahn' }, gleise.bahn, [[3, true, halte, 24, 15, .9, p => p.halt[0] + 6], [0, true, halte, 24, 15, .9, p => p.halt[1] + 9 + p.dauer * .46], [3, true, halte, 24, 15, .9, p => p.halt[0] + 6 + p.dauer / 2], [0, true, halte, 24, 15, .9, p => p.halt[1] + 9 + p.dauer * .96]]); }
  if (gleise.tram?.length > 7) { const halte = [[102, 62.5], [-55, 96]]; zug(Wahr.strassenbahnTeile(), { n: 5, takt: Wahr.SCHRITT, achse: 2.1, y: .02, halbBreite: 1.23, halbLaenge: 3.1, hoehe: 3.5, name: 'Straßenbahn' }, gleise.tram, [[1, true, halte, 20, 9, .8, p => p.halt[1] + 4], [7, true, halte, 20, 9, .8, p => p.halt[0] - 7], [1, true, halte, 20, 9, .8, p => p.halt[1] + 4 + p.dauer / 2], [7, true, halte, 20, 9, .8, p => p.halt[0] - 7 + p.dauer / 2]]); }
  return teile;
}
// Gleise: Schotterbett als Band auf dem Viadukt (Fahrbahn y = 8,1), Schienenkörper nur in Kameranähe. Lagen aus daten/35_gleise.py
async function gleisbau(gruppe) {
  const plan = await json('objekte/gleise.json'); if (!plan) return [];
  const bett = Wahr.schotterbett(plan.bahn, 8.11); veredeln(bett.material, { name: 'gleis' }); merke(512, 512, 4, true); bett.receiveShadow = true; bett.matrixAutoUpdate = false; gruppe.add(bett);
  return [[plan.bahn, 8.3, false, 150], [plan.tram, .012, true, 70]].map(([ketten, y, rille, weite]) => {
    const joche = ketten.flatMap(k => k.slice(1).map(([x, z], i) => ({ x: (x + k[i][0]) / 2, z: (z + k[i][1]) / 2, r: Math.atan2(x - k[i][0], z - k[i][1]) })));
    const [form, material] = Wahr.gleisjoch(y, rille); veredeln(material, { name: 'gleis' }); if (rille) { material.polygonOffset = true; material.polygonOffsetFactor = material.polygonOffsetUnits = -2; }
    const s = new Streu(joche, form, material, 0, weite, 420, gruppe); s.im.castShadow = false; return s;
  });
}
// Lack nach Helligkeitsrang im Luftbild, Anteile wie auf deutschen Straßen: 28 % schwarz, 30 % grau, 14 % silber, 8 % bunt, 20 % weiß.
// Nur klar rote, gelbe und grüne Wagen behalten ihre gemessene Farbe; bläulich heißt meist: steht im Schatten unter blauem Himmel
const LACKE = [[.28, ['16171a', '1d1f22', '23262b']], [.58, ['44484d', '565b60', '6b7075']], [.72, ['9da1a4', 'b0b3b5']], [.80, ['22324c', '35506e', '5f1c1a', '2d4038']], [1.01, ['e4e4e1', 'efefed']]];
function lackieren(autos) {
  const licht = f => [0, 2, 4].reduce((s, i) => s + parseInt(f.slice(i, i + 2), 16), 0), rang = [...autos].sort((a, b) => licht(a[4]) - licht(b[4]));
  rang.forEach((a, i) => {
    const [r, g, b] = [0, 2, 4].map(k => parseInt(a[4].slice(k, k + 2), 16)); if (Math.max(r, g) - b > 55) { a[5] = a[4]; return; }
    const l = LACKE.find(([bis]) => (i + .5) / rang.length < bis)[1]; a[5] = l[Math.abs(Math.round(a[0] * 3 + a[1] * 7)) % l.length];
  });
}

// ---------------------------------------------------------------- Auflösung nach gemessener Bildzeit

// Bildrate für ?test: Median der letzten 60 Bildabstände, gilt für alte und neue Karten
export const takt = { l: [], alle: [], vor: 0, js: 0, bild(t) { if (this.vor && t - this.vor < 1000) { this.l.push(t - this.vor); if (this.l.length > 60) this.l.shift(); if (this.alle.length < 1200) this.alle.push(t - this.vor); } this.vor = t; }, get ms() { return this.l.length < 10 ? null : +[...this.l].sort((a, b) => a - b)[this.l.length >> 1].toFixed(2); }, get fps() { return this.ms ? Math.round(1000 / this.ms) : null; } };
// Bildrate im Flug fürs HUD, bei der neuen Karte mit dem Anteil der Displaypixel. In der iPhone-App geht alle 5 s eine Zeile ins
// Messprotokoll (App.swift schreibt sie in Dokumente/messung.csv): Karte;Bilder/s;Median;95 %;99 %;größte Bildzeit in ms;Bilder;Breite;Höhe;Anteil;x;y;z;
// Zeichenzeit im JavaScript in ms;Blickrichtung (0 = Norden);Blickneigung;Sekunden seit der letzten Berührung (-1 = keine). Auf dem iPhone 16 brach die
// Bildrate 16 bis 20 s nach dem Start ein, vermutlich weil iOS ohne Berührung Leistung wegnimmt. Das soll diese Spalte zeigen
const protokoll = { ab: 0, zuletzt: 0, tipp: 0, blick: new Vector3() };
if (typeof window < 'u') for (const a of ['pointerdown', 'touchstart']) window.addEventListener(a, () => { protokoll.tipp = performance.now(); }, { capture: true, passive: true });
export function bildrate(fps, w4, karte, ort, p) {
  const { width, height } = w4.domElement, anteil = Math.round(100 * width / (innerWidth * devicePixelRatio)), t = performance.now();
  if (t - protokoll.zuletzt > 2000) { protokoll.ab = t; takt.alle.length = 0; }                 // neuer Flug oder Pause: frisch anfangen
  protokoll.zuletzt = t;
  if (t - protokoll.ab > 5000 && takt.alle.length > 30) {
    const s = takt.alle.splice(0).sort((a, b) => a - b), q = f => s[Math.min(s.length - 1, Math.floor(s.length * f))].toFixed(1);
    window.webkit?.messageHandlers?.drift?.postMessage(['messung', ort, (1000 * s.length / s.reduce((a, b) => a + b)).toFixed(1), q(.5), q(.95), q(.99), q(1), s.length, width, height, anteil, ...p.toArray().map(Math.round), takt.js.toFixed(1),
      Math.round((Math.atan2(protokoll.blick.x, -protokoll.blick.z) * 180 / Math.PI + 360) % 360), Math.round(Math.asin(Math.max(-1, Math.min(1, protokoll.blick.y))) * 180 / Math.PI), protokoll.tipp ? Math.round((t - protokoll.tipp) / 1000) : -1].join(';'));
    protokoll.ab = t;
  }
  return fps + ' FPS' + (karte?.neu ? ' · ' + anteil + ' %' : '');
}
export class Aufloesung {
  // Ziel sind 60 Bilder/s, sonst der beste Tausch von Tempo gegen Schärfe. Verglichen wird mit dem Beginn des Absenkens, nicht mit dem letzten Schritt: Auf dem
  // iPhone 16 hängt nur rund die Hälfte der Bildzeit an der Pixelzahl, ein einzelner Schritt bringt dort wenig, alle zusammen viel.
  static UNTEN = .6;                                         // darunter wird es sichtbar weich und bringt kaum noch Tempo
  constructor() { this.stufe = .86; this.puffer = []; this.ruhig = 0; this.geduld = 15; this.seit = 99; this.versuch = null; this.weg = null; this.halt = 0; this.haltZeit = 0; this.pause = 40; }
  // dt = Abstand zweier Bilder in ms. Liefert true, wenn die Zeichenfläche neu gesetzt werden soll.
  messen(dt) {
    if (dt > 250) return false;                              // Pause oder Kartenwechsel
    this.puffer.push(dt); const n = this.versuch ? 15 : 30; if (this.puffer.length < n) return false;
    const s = this.puffer.sort((a, b) => a - b), mitte = s[n >> 1], gut = mitte <= 18.6 && s[Math.floor(n * .85)] <= 26, alt = this.stufe;
    this.puffer = []; this.mittel = mitte; this.seit++;
    if (this.versuch) {
      // Nach dem Erhöhen nur kurz messen. Bleiben darf es, wenn 60 halten oder es im Halten ohne Zeitverlust schärfer wird
      if (gut || !this.versuch.gut && mitte < this.haltZeit * 1.06) { this.geduld = Math.max(15, this.geduld / 2); this.seit = 0; }
      else { this.stufe = this.versuch.stufe; this.geduld = Math.min(60, this.geduld * 2); }
      this.versuch = null; this.ruhig = 0;
    } else if (gut) { this.weg = null; this.halt = 0; this.pause = 40; this.hoeher(gut, this.stufe < .72 ? 1.15 : 1.07, 1); }
    // Halten, solange sich die Lage nicht deutlich ändert. iOS kann die Leistung mitten im Flug halbieren, dann sofort neu suchen
    else if (this.halt && Math.abs(mitte / this.haltZeit - 1) < .3) { this.halt--; this.hoeher(gut, 1.15, .86); }
    else this.senken(mitte);
    return this.stufe !== alt;
  }
  hoeher(gut, faktor, grenze) {
    if (++this.ruhig <= this.geduld || this.stufe >= grenze) return;
    this.versuch = { stufe: this.stufe, gut }; this.stufe = Math.min(grenze, this.stufe * faktor); this.ruhig = 0;
  }
  senken(mitte) {
    const weg = this.weg ??= []; weg.push({ stufe: this.stufe, zeit: mitte }); this.halt = this.ruhig = 0;
    // Kurz nach dem Erhöhen schon wieder zu langsam: mit dem nächsten Versuch länger warten, sonst pumpt die Schärfe
    if (weg.length === 1 && this.seit < 30) this.geduld = Math.min(60, this.geduld * 2);
    // Fester Teil der Bildzeit, geschätzt aus Beginn und jetzt. Daraus folgt, was ganz unten überhaupt zu holen ist
    const [a] = weg, pixel = (this.stufe / a.stufe) ** 2, fest = pixel < .75 ? (mitte - a.zeit * pixel) / (1 - pixel) : 0, unten = fest + (a.zeit - fest) * (Aufloesung.UNTEN / a.stufe) ** 2;
    const nutzlos = pixel < .7 && mitte > a.zeit * (1 - .15 * (1 - pixel)), wert = (stufe, zeit) => zeit * (1.6 - .6 * stufe / a.stufe);   // Bildzeit mit Aufschlag für Unschärfe, kleiner ist besser
    if (this.stufe > Aufloesung.UNTEN && !nutzlos && wert(Aufloesung.UNTEN, unten) < wert(this.stufe, mitte)) { this.stufe = Math.max(Aufloesung.UNTEN, this.stufe * (mitte > 24 ? .82 : .91)); return; }
    // 60 sind hier nicht zu schaffen: die Stufe mit dem besten Wert behalten. Hat weniger Schärfe nichts gebracht, bleibt es scharf
    const z = nutzlos ? a : weg.reduce((x, y) => wert(y.stufe, y.zeit) < wert(x.stufe, x.zeit) ? y : x);
    this.stufe = z.stufe; this.haltZeit = z.zeit; this.halt = this.pause; this.pause = Math.min(160, this.pause * 2); this.weg = null;
  }
}

// ---------------------------------------------------------------- Karte

// o.karte = Kartenplatz im Spiel (2 Teufelsberg, 3 Berlin). Berlin baut stadtBauen, Karten mit Gelände bauen gelaendeKarteBauen
export async function bauen(o) {
  const b = beschreibung(o.karte ?? BERLIN) ?? beschreibung(BERLIN);
  const laden = document.getElementById('loading'), menue = document.getElementById('menu'), menueWeg = menue.hidden;
  menue.hidden = true; laden.hidden = false; laden.textContent = b.ladetext;
  // Auch nach einem Fehler muss das Menü zurückkommen, sonst bleibt der Ladetext für immer stehen
  try { kennung = b.id; return await (b.id === 'berlin' ? stadtBauen(o, b) : gelaendeKarteBauen(o, b)); } finally { laden.hidden = true; menue.hidden = menueWeg; laden.textContent = 'FLUGWELT WIRD GELADEN …'; }
}

// Kurze Meldung am oberen Rand, verschwindet von selbst (dauer 0 = bleibt stehen)
export function hinweis(text, dauer = 10000) {
  let e = document.getElementById('hinweis');
  if (!text) { if (e) e.hidden = true; return; }
  if (!e) {
    e = document.createElement('div'); e.id = 'hinweis'; e.setAttribute('role', 'status'); document.body.append(e);
    Object.assign(e.style, { position: 'fixed', zIndex: 60, left: '50%', top: 'max(14px, env(safe-area-inset-top))', transform: 'translateX(-50%)', width: 'max-content', maxWidth: 'min(540px, 84vw)', padding: '10px 16px', borderRadius: '10px', background: 'rgba(12,15,18,.88)', color: '#fff', font: '14px/1.4 Inter, sans-serif', textAlign: 'center' });
  }
  e.textContent = text; e.hidden = false; clearTimeout(e.uhr); if (dauer) e.uhr = setTimeout(() => { e.hidden = true; }, dauer);
}

async function stadtBauen({ w4, bilder, alt, Welt, einstellungen, handy }, b) {
  const atmen = () => new Promise(r => setTimeout(r, 0)), t0 = performance.now(), fehlt = [];
  // Jeder Teil darf scheitern, dann bleibt sein Platzhalter
  const versuch = async (name, f, sonst) => { try { return await f(); } catch (e) { console.warn('Berlin: ' + name + ' nicht geladen, Platzhalter. ' + e.message); fehlt.push(name); return sonst ? sonst() : null; } finally { await atmen(); } };
  inhalt = undefined; speicher.bytes = speicher.gepackt = 0; vermisst.clear(); geholt.clear(); const bilderDerKarte = geladen = [];
  U.dunst.value.set(.000105, 420, 2600, 0);         // Berlins Dunst: ausdrücklich je Bau, eine andere Karte kann ihn verstellt haben (auch nach einem Ladefehler)

  const szene = new Scene(), stadt = new Group(), aufraeumen = [];
  szene.matrixWorldAutoUpdate = true; szene.add(stadt);
  const plan = await versuch('boden.json', () => json('boden/boden.json')) ?? {};
  // ?sonne=<Azimut> dreht die Sonne: nur für Gegenproben (test/berlin_gleich.cjs)
  const sonne = param.has('sonne') ? { ...(plan.sonne ?? { hoehe: 46 }), azimut: +param.get('sonne') } : plan.sonne ?? { azimut: 225, hoehe: 46 }, richtung = sonnenRichtung(sonne);

  aufraeumen.push(await versuch('himmel', () => himmelBauen(w4, szene, sonne, bilder, b.umgebungBoden)));
  const licht = new DirectionalLight(0xffedd3, 7.4);
  licht.castShadow = true; licht.shadow.mapSize.set(2048, 2048); licht.shadow.radius = 1.5; szene.add(licht, licht.target); merke(2048, 2048, 4, false); if (!BISHER.has('schatten')) schattenbildAnlegen(w4, licht);

  const detail = detailTextur(w4, bilder);
  const gelaende = await versuch('gelaende', gelaendeLaden);
  const stufen = await versuch('boden', () => bodenBauen(w4, stadt, plan, detail, gelaende), () => bodenBauen(w4, stadt, {}, detail, gelaende));
  await versuch('wasser', () => wasserBauen(stadt, alt.water, stufen.fern, detail, gelaende));
  const stile = await fassadenLaden(w4, bilder, fehlt, b.stile); await atmen();
  const dachCache = {};
  let haeuser = await versuch('gebaeude', () => glbLaden('gebaeude/gebaeude.glb')), kollision = await versuch('kollision', async () => { const k = await json('gebaeude/kollision.json'); if (k && !(Array.isArray(k) && k.length && k.every(e => Array.isArray(e?.[0]) && e[0].length > 2 && e[2] > e[1]))) throw Error('kein gültiges Verzeichnis der Hindernisse'); return k; });
  if (!haeuser) {
    fehlt.push('gebaeude.glb');
    haeuser = prismen(alt.blocks.map(([id, p, h, art]) => ({ punkte: p, oben: h, stil: h > 60 ? 'glas' : art === 2 || h > 40 ? 'band' : art === 3 ? 'stein' : id % 7 === 0 ? 'raster' : art === 0 ? 'platte' : 'altbau' })), stile);
  }
  const meshes = gebaeudeAnziehen(haeuser, stufen, stile, detail, dachCache); stadt.add(haeuser);
  if (gelaende?.teil.wand_stein__kai) {
    // Die Flächen der Ufermauern laufen in der Datei andersherum als ihre Normalen, ohne Rückseiten wären sie unsichtbar
    const kai = new Group(), m = new Mesh(gelaende.teil.wand_stein__kai), ix = m.geometry.index.array; for (let i = 0; i < ix.length; i += 3) [ix[i], ix[i + 1]] = [ix[i + 1], ix[i]];
    m.name = 'wand_stein__kai'; kai.add(m); gebaeudeAnziehen(kai, stufen, stile, detail, dachCache); stadt.add(kai); }
  let hatTurm = false; haeuser.traverse(m => { if (/fernsehturm/i.test(m.name)) hatTurm = true; });
  if (!hatTurm) { const t = fernsehturm(bilder); gebaeudeAnziehen(t, stufen, stile, detail, dachCache); stadt.add(t); }
  const platz = await versuch('platz', async () => platzmoebel()); if (platz) { gebaeudeAnziehen(platz, stufen, stile, detail, dachCache); stadt.add(platz); }
  await atmen();
  const rand = await versuch('kulisse', async () => kulisse(meshes, stufen, detail, kollision)); if (rand) stadt.add(rand);
  await atmen();

  // Physik: dieselbe 12-m-Rasterwelt wie bisher, nur mit den neuen Grundrissen
  const eck = (x, z, r, n) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), z + r * Math.sin(i * 2 * Math.PI / n)]);
  const welt = new Welt(); welt.bounds = [...b.bounds]; welt.center = [...b.center]; welt.ceiling = b.ceiling;
  if (kollision) for (const [p, u, o] of kollision) welt.add(p, u, o, 'Gebäude');
  else {
    for (const [, p, h] of alt.blocks) welt.add(p, 0, h, 'Fassade');
    for (const [r, u, o] of [[13, 0, 8], [7.6, 8, 199], [15.6, 199, 229], [5.5, 229, 250], [2, 250, 368]]) welt.add(eck(-175.45, 131.35, r, 12), u, o, 'Fernsehturm');
  }

  const baeume = await versuch('baeume', () => baeumeBauen(w4, stadt, alt.trees, (x, z) => !welt.hit(x, 2, z, .1) && (!gelaende || gelaende.frei(x, z))));
  for (const [x, z, h, d] of baeume?.alle ?? []) { welt.add(eck(x, z, .3, 4), 0, h * .5, 'Baumstamm'); welt.add(eck(x, z, d * .4, 6), h * .38, h * .9, 'Baumkrone'); }

  const oben = await versuch('kuppeln', async () => kuppeln(stufen, detail, dachCache, welt)); if (oben) { gebaeudeAnziehen(oben, stufen, stile, detail, dachCache); stadt.add(oben); }
  const objekte = await versuch('objekte', () => streuBauen(stadt, welt)) ?? [], streu = [...objekte, ...await versuch('gleise', () => gleisbau(stadt)) ?? []], leben = await versuch('leben', () => lebenBauen(stadt, objekte, richtung)) ?? [], rollt = leben.filter(l => l.bild), laeuft = leben.filter(l => l.nachfuehren);
  const einzeln = await versuch('wahrzeichen', async () => wahrzeichen(welt, alt, !!kollision)); if (einzeln) { gebaeudeAnziehen(einzeln, stufen, stile, detail, dachCache); stadt.add(einzeln); }

  welt.add(eck(88.65, 93.3, 1.3, 8), 0, 3.4, 'Weltzeituhr'); welt.add(eck(88.65, 93.3, 3.35, 12), 3.3, 6.2, 'Weltzeituhr'); welt.add(eck(88.65, 93.3, .6, 6), 6, 10, 'Weltzeituhr');

  // Geplante Hochhäuser am Alexanderplatz (Schalter im Menü)
  const turmPlan = [[-84.5, -61.7, 45.4, 26.8, 146, .774, 'glas'], [157, -64, 45.5, 29.3, 130, .65, 'band'], [239, 6, 36, 32, 150, .643, 'glas'], [240, 202, 36, 35, 150, .72, 'band']]
    .map(([x, z, b, t, h, w, stil]) => ({ stil, oben: h, punkte: [[-b, -t], [b, -t], [b, t], [-b, t]].map(([p, q]) => [x + p / 2 * Math.cos(w) - q / 2 * Math.sin(w), z + p / 2 * Math.sin(w) + q / 2 * Math.cos(w)]) }));
  const tuerme = prismen(turmPlan.flatMap(t => [t, { ...t, unten: t.oben, oben: t.oben + 4, punkte: t.punkte.map(p => { const m = t.punkte.reduce((a, q) => [a[0] + q[0] / 4, a[1] + q[1] / 4], [0, 0]); return [m[0] + (p[0] - m[0]) * .6, m[1] + (p[1] - m[1]) * .6]; }) }]), stile);
  gebaeudeAnziehen(tuerme, stufen, stile, detail, dachCache); stadt.add(tuerme);
  for (const m of tuerme.children) if (m.name.startsWith('dach')) m.material = stile.platte.material;   // Luftbild zeigt dort Straße, kein Dach
  const fest = welt.hit.bind(welt); if (rollt.length) welt.hit = (x, y, zz, r = welt.radius) => { const t = fest(x, y, zz, r); if (t) return t; for (const l of rollt) { const n = l.treffer(x, y, zz, r); if (n) return n; } return t; };
  const trefferOhne = welt.hit.bind(welt), turmWelt = new Welt(); for (const t of turmPlan) turmWelt.add(t.punkte, 0, t.oben + 4, 'Hochhaus');

  // Über dem Fluss liegt der Boden 3,2 m tiefer. Wer unter die Brückenplatte fliegt, hat ebenfalls Wasser unter sich
  if (gelaende) {
    const { tief, unten, bruecken } = gelaende.physik, pruefen = welt.check.bind(welt); let y = 9;
    welt.height = (x, z) => { const a = gelaende.art(x, z); return a === 1 || a === 2 && y < unten + .5 ? tief : 0; };
    for (const [aussen] of bruecken) welt.add(aussen, unten, -.02, 'Brücke');
    welt.check = e => { y = e.p.y; const nass = welt.height(e.p.x, e.p.z) < -1; return nass && y < tief + .2 ? 'Wasser' : pruefen(e); };
  }

  szene.updateMatrixWorld(true);
  const mass = new Aufloesung(), mitte = new Vector3(1e9, 0, 0), vor = new Vector3(), rechts = new Vector3(), hoch = new Vector3(), z = new Vector3(), werte = {};
  let spanne = 0, letzteZeit = 0, warFlug = false, leinwandNeu = false;
  const karte = {
    neu: true, group: new Group(), terrain: welt, szene, mass,
    geplant(an) {
      tuerme.visible = an; mitte.x = 1e9;
      welt.hit = an ? (x, y, zz, r = welt.radius) => trefferOhne(x, y, zz, r) || turmWelt.hit(x, y, zz, r) : trefferOhne;
    },
    // Ohne Schatten werfendes Licht fällt die Abfrage aus den Shadern, sonst bliebe das letzte Schattenbild stehen
    schatten(e) { licht.castShadow = e.schattenNeu; return e.schattenNeu; },
    aufloesung(e) {
      // iPhone 16: 852 x 393 Punkte bei 3x sind 3,0 Mio. Pixel. Der Regler "Auflösung" senkt die Obergrenze.
      const regler = Math.min(1, e.resolution / (handy ? 78 : 90));
      mitte.x = 1e9;
      return Math.max(.6, Math.min(devicePixelRatio, Math.sqrt(3.05e6 / (innerWidth * innerHeight))) * regler * (param.has('fest') ? (+param.get('fest') || 100) / 100 : mass.stufe));
    },
    schattenNachfuehren(k, baeumeNeu) {
      if (!licht.castShadow) return;
      const h = Math.max(0, k.position.y), r = Math.min(330, Math.max(85, 62 + h * 1.15)), soll = Math.abs(r - spanne) > spanne * .16 ? r : spanne;
      k.getWorldDirection(vor); vor.y = 0; const l = vor.length(); l > .05 ? vor.multiplyScalar(soll * .42 * Math.min(1, l * 1.4) / l) : vor.set(0, 0, 0);
      z.set(k.position.x + vor.x, 0, k.position.z + vor.z);
      if (soll === spanne && z.distanceTo(mitte) < spanne * .2 && !(baeumeNeu && h < 25 && z.distanceTo(mitte) > 8)) return;
      spanne = soll;
      // auf Schattentexel einrasten, sonst krabbeln die Kanten beim Nachführen
      const t = 2 * spanne / 2048; rechts.set(-richtung.z, 0, richtung.x).normalize(); hoch.crossVectors(richtung, rechts).normalize();
      const a = Math.round(z.dot(rechts) / t) * t, b = Math.round(z.dot(hoch) / t) * t, c = z.dot(richtung); mitte.copy(z);
      licht.target.position.set(0, 0, 0).addScaledVector(rechts, a).addScaledVector(hoch, b).addScaledVector(richtung, c);
      licht.position.copy(licht.target.position).addScaledVector(richtung, 620);
      const s = licht.shadow, o = s.camera; o.left = o.bottom = -spanne; o.right = o.top = spanne; o.near = 60; o.far = 1180; o.updateProjectionMatrix();
      s.normalBias = t * 1.4; s.bias = -.00022; w4.shadowMap.needsUpdate = true; karte.schattenBilder = (karte.schattenBilder ?? 0) + 1;
    },
    zeichnen(r, k, fliegt) {
      const jetzt = performance.now();
      if (fliegt && warFlug && !param.has('fest') && mass.messen(jetzt - letzteZeit)) leinwandNeu = true;
      letzteZeit = jetzt; warFlug = fliegt;
      if (leinwandNeu) { leinwandNeu = false; const pr = karte.aufloesung(einstellungen); r.setPixelRatio(pr); }
      U.zeit.value = fliegt ? jetzt / 1000 % 3600 : 1;
      U.dunst.value.w = Math.exp(-Math.max(k.position.y, 0) / U.dunst.value.y); k.updateMatrixWorld();
      const b = baeume?.nachfuehren(k.position); let neuGestreut = false; for (const s of streu) neuGestreut = s.nachfuehren(k.position) || neuGestreut; for (const l of laeuft) l.nachfuehren(k.position);
      for (const l of rollt) l.bild(U.zeit.value, k.position); if (neuGestreut) for (const l of leben) l.nachDem?.(); karte.schattenNachfuehren(k, b);
      r.info.reset(); r.render(szene, k);
      werte.aufrufe = r.info.render.calls; werte.dreiecke = r.info.render.triangles;
      takt.js += (performance.now() - jetzt - takt.js) * .05; k.getWorldDirection(protokoll.blick);
    },
    werte: r => ({ aufrufe: werte.aufrufe, dreiecke: werte.dreiecke, texturMB: Math.round(speicher.bytes / 1048576), gepackteTexturen: speicher.gepackt, texturen: r.info.memory.textures, geometrien: r.info.memory.geometries, programme: r.info.programs.length, bildzeitMs: takt.ms, fps: takt.fps, schattenBilder: karte.schattenBilder, stufe: mass.stufe, leinwand: [r.domElement.width, r.domElement.height], ladezeitMs: karte.ladezeit, platzhalter: [...fehlt, ...vermisst], fehltDateien: !Object.keys(inhalt ?? {}).length }),
    entsorgen() {
      szene.traverse(m => { m.geometry?.dispose(); for (const a of [].concat(m.material ?? [])) { for (const t of Object.values(a)) t?.isTexture && t.dispose(); a.dispose(); } });
      for (const s of Object.values(stufen)) s.tex.dispose(); detail.dispose(); licht.dispose(); for (const f of aufraeumen) f?.();
      stileFreigeben(stile, bilder); for (const t of bilderDerKarte) t.dispose();
    }
  };
  karte.geplant(einstellungen.skylineNeu);
  for (const n of (param.get('ohne') ?? '').split(',')) if (n) szene.traverse(m => { if (m.name.startsWith(n)) m.visible = false, m.layers.disableAll(); });
  // Einmal alles zeichnen, solange der Ladetext steht: Shader und Geometrie liegen dann bereit, kein Ruckeln im Flug
  const kamera = new PerspectiveCamera(60, 2, 1, 5000); kamera.position.set(0, 700, 900); kamera.lookAt(0, 0, 0);
  const gekappt = [], null4 = new Matrix4(), tiefe = {}; szene.traverse(m => { if (m.isInstancedMesh && m.name !== 'kulisse_fern') { m.visible = true; m.count = 1; m.setMatrixAt(0, null4); } if (m.isMesh && m.frustumCulled) { m.frustumCulled = false; gekappt.push(m); }
    if (m.isMesh && m.castShadow && !m.material.alphaToCoverage && !m.customDepthMaterial) m.customDepthMaterial = tiefe[m.isInstancedMesh ? m.material.uuid : 'fest'] ??= new MeshDepthMaterial({ depthPacking: RGBADepthPacking }); });
  licht.position.copy(richtung).multiplyScalar(620); w4.shadowMap.enabled = true;
  await w4.compileAsync(szene, kamera);                       // übersetzt nebenher, ohne die Oberfläche anzuhalten
  // Erst ohne, dann mit Schattenbild: three stellt die Lichter erst nach dem Schattenbild ein, sonst würden dessen Shader im Flug neu übersetzt.
  // Eigene Tiefenmaterialien je Objektart aus demselben Grund: das gemeinsame von three wechselt den Shader mit der Zeichenreihenfolge.
  for (const mit of [false, true]) { w4.shadowMap.needsUpdate = mit; w4.render(szene, kamera); }
  // Ein Pixel zurücklesen wartet, bis die Grafikeinheit alles übersetzt hat. Sonst stockt das erste Bild nach dem Laden.
  { const g = w4.getContext(); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, new Uint8Array(4)); }
  aufraeumen.push(() => { for (const m of Object.values(tiefe)) m.dispose(); });
  for (const m of gekappt) m.frustumCulled = true;
  for (const q of [baeume, ...streu, ...laeuft]) q?.letzte.set(1e9, 0, 0);
  // Der iPhone-Bau enthält Luftbild und Fassaden nur gepackt (ASTC). Ohne diese Fähigkeit bleiben graue Flächen: das sagen, statt es kaputt aussehen zu lassen
  if ([...vermisst].some(n => /^(boden|fassaden)/.test(n))) hinweis(w4.extensions.has('WEBGL_compressed_texture_astc')
    ? 'Einige Bilder der Karte fehlen. Bitte die App neu installieren.'
    : 'Dieser Rechner kann Luftbild und Fassaden der iPhone-Fassung nicht anzeigen. Zum Ansehen hier: npm run build:mac, dann npm run serve:mac.', 14000);
  karte.ladezeit = Math.round(performance.now() - t0);
  return karte;
}

// Fernsehturm als Drehkörper: 368 m, Schaft mit ausgestelltem Fuß, Kugel mit Pyramiden-Edelstahl, Antenne rot-weiß
function fernsehturm(bilder) {
  const g = new Group(), X = -175.45, Z = 131.35;
  const dazu = (profil, material, uv = [1, 1], teile = 64) => {
    const geo = new LatheGeometry(profil.map(([y, r]) => new Vector2(r, y)), teile), u = geo.attributes.uv;
    for (let i = 0; i < u.count; i++) u.setXY(i, u.getX(i) * uv[0], u.getY(i) * uv[1]);
    const m = new Mesh(geo, material); m.position.set(X, 0, Z); m.name = 'fernsehturm'; g.add(m); return m;
  };
  const betonBild = new CanvasTexture(bilder.slab.image); betonBild.wrapS = betonBild.wrapT = RepeatWrapping; betonBild.colorSpace = SRGBColorSpace; betonBild.anisotropy = 4;
  // Die Betontextur ist dunkel. Auf die Helligkeit von hellem Sichtbeton bringen
  const k = document.createElement('canvas'); k.width = k.height = 32; const kx = k.getContext('2d', { willReadFrequently: true }), summe = [0, 0, 0]; kx.drawImage(bilder.slab.image, 0, 0, 32, 32);
  kx.getImageData(0, 0, 32, 32).data.forEach((w, i) => { if (i % 4 < 3) summe[i % 4] += (w / 255) ** 2.2 / 1024; });
  const beton = new MeshStandardMaterial({ map: betonBild, color: new Color().setRGB(.42 / summe[0], .415 / summe[1], .395 / summe[2]), roughness: .88 }), hell = new MeshStandardMaterial({ color: 0xc9c7c0, roughness: .6 }), dunkel = new MeshStandardMaterial({ color: 0x3a3f44, roughness: .5, metalness: .4 });
  const glas = new MeshStandardMaterial({ color: 0x1c242a, roughness: .08, metalness: .6 }), rot = new MeshStandardMaterial({ color: 0xa8261c, roughness: .55 }), weiss = new MeshStandardMaterial({ color: 0xdedcd6, roughness: .55 });
  // Normalenkarte aus flachen Pyramiden: daraus entstehen die Lichtreflexe der Kugel
  const N = 64, d = new Uint8Array(N * N * 4);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const x = (i + .5) / N - .5, y = (j + .5) / N - .5, k = .30, fuge = Math.max(Math.abs(x), Math.abs(y)) > .475;
    const n = fuge ? [0, 0] : Math.abs(x) > Math.abs(y) ? [Math.sign(x) * k, 0] : [0, Math.sign(y) * k], l = Math.hypot(...n, 1);
    d.set([(n[0] / l * .5 + .5) * 255, (n[1] / l * .5 + .5) * 255, (1 / l * .5 + .5) * 255, 255], (j * N + i) * 4);
  }
  const facetten = new DataTexture(d, N, N, RGBAFormat); facetten.wrapS = facetten.wrapT = RepeatWrapping; facetten.generateMipmaps = true; facetten.minFilter = LinearMipmapLinearFilter; facetten.magFilter = LinearFilter; facetten.anisotropy = 4; facetten.needsUpdate = true;
  const stahl = new MeshStandardMaterial({ color: 0xc3c7ca, roughness: .24, metalness: .92, normalMap: facetten });
  const schaft = []; for (let y = 0; y <= 203; y += y < 40 ? 2 : 8) schaft.push([y, 4.6 + 3.5 * (1 - y / 203) + 7.9 * Math.exp(-y / 9.5)]);
  dazu(schaft, beton, [5, 34], 72);
  const M = 213.8, R = 16, kugel = (von, bis, n, dr = 0) => Array.from({ length: n + 1 }, (_, i) => { const w = von + (bis - von) * i / n; return [M + Math.sin(w) * R, Math.max(.01, Math.cos(w) * (R + dr))]; });
  const winkel = y => Math.asin((y - M) / R);
  dazu(kugel(-Math.PI / 2 + .28, winkel(202.6), 8), stahl, [56, 5], 96);
  for (const [a, b] of [[202.6, 204.9], [206.3, 208.6]]) dazu(kugel(winkel(a), winkel(b), 3, -.35), glas, [1, 1], 72);
  dazu(kugel(winkel(204.9), winkel(206.3), 2), stahl, [56, 1], 96); dazu(kugel(winkel(208.6), Math.PI / 2 - .3, 22), stahl, [56, 13], 96);
  for (const y of [202.5, 204.9, 206.3, 208.7]) { const r = Math.cos(winkel(y)) * R; dazu([[y - .12, r - .3], [y - .12, r + .22], [y + .12, r + .22], [y + .12, r - .3]], hell, [1, 1], 72); }
  dazu([[228.6, 6.2], [229.4, 6.2], [229.6, 4.7], [250, 4.4], [250.4, 0]], hell, [1, 1], 40);
  for (const y of [232.5, 236, 239.5, 243, 246.5]) dazu([[y, 4.4], [y, 6.6], [y + .35, 6.6], [y + .35, 6.45], [y + .4, 4.4]], dunkel, [1, 1], 40);
  for (const y of [234, 237.6, 241]) for (let i = 0; i < 10; i++) { const w = i * .628 + y, m = new Mesh(new CylinderGeometry(.75, .75, .35, 14), weiss); m.rotation.set(Math.PI / 2, 0, -w + Math.PI / 2, 'YXZ'); m.rotation.set(0, -w, Math.PI / 2); m.position.set(X + Math.cos(w) * 6.3, y, Z + Math.sin(w) * 6.3); m.name = 'fernsehturm'; g.add(m); }
  const stufe = [[250, 2.6], [270, 2.2], [290, 1.75], [308, 1.35], [324, .95], [340, .62], [354, .36], [368, .16]];
  for (let i = 0; i < stufe.length - 1; i++) {
    const [y0, r0] = stufe[i], [y1, r1] = stufe[i + 1];
    for (let k = 0; k < 2; k++) { const a = y0 + (y1 - y0) * k / 2, b = y0 + (y1 - y0) * (k + 1) / 2; dazu([[a, r0], [b, r0]], (i * 2 + k) % 2 ? weiss : rot, [1, 1], 20); }
    dazu([[y1, 0], [y1, r0 + .5], [y1 + .3, r0 + .5], [y1 + .3, r1]], dunkel, [1, 1], 20);
  }
  return zusammenlegen(g);
}
// Straßenbahn, Oberleitung, Brunnen, Turmabschlüsse, Säulenhalle, Kräne und Schilder aus src/wahrzeichen.js
function wahrzeichen(welt, alt, amtlich) {
  const g = new Group(), striche = []; Wahr.neueRunde();
  // Die alten Gleispunkte liegen 0,65 m zu weit südlich, gemessen an den Schienen im Luftbild
  const gleise = (alt.tram ?? []).filter(([p, hoch]) => !hoch && p.some(([x, z]) => Math.hypot(x - 40, z - 20) < 330)).map(([p]) => p.map(([x, z]) => [x, z - .65]));
  Wahr.oberleitung(g, welt, gleise, striche); Wahr.neptunbrunnen(g, welt, striche); Wahr.voelkerbrunnen(g, welt, striche);
  Wahr.abgang(g, welt, { x: 80.72, z: 41.25, w: 0, b: 4.25, l: 9.35, stein: 0xb9b5aa, sockel: 0x62625f, tor: true }); Wahr.abgang(g, welt, { x: -261.2, z: 322.7, w: 2.262, b: 4.5, l: 10.5, stein: 0xd9d8d2, sockel: 0xcfcec8 });
  if (amtlich) { Wahr.tuerme(g, welt); Wahr.domportal(g, welt); Wahr.saeulenhalle(g, welt, [-919.5, 329.7], [-845.7, 283.2], 18.5); }
  Wahr.kran(g, welt, striche, 145.2, -21.5, 62, 2.2, 42, 0xc8371f); Wahr.kran(g, welt, striche, -79.5, -87, 124, -.5, 48);
  Wahr.mosaik(g, [[275.1, 98.2], [287.3, 107.6], [314.5, 72.1], [302.3, 62.7]], 10.4, 17.4);
  const blau = '#16457f', weiss = '#f4f5f3';
  Wahr.schilder(g, [['Alexanderplatz', -72.4, 14.2, 65.8, 25, 2.5, -.806, blau, weiss], ['Alexanderplatz', -40.1, 14.2, 40.5, 25, 2.5, 2.335, blau, weiss], ['S', -84.4, 14.2, 53.2, 2.5, 2.5, -.806, '#1f8a44', weiss], ['S', -28.3, 14.2, 52.8, 2.5, 2.5, 2.335, '#1f8a44', weiss],
    ['park inn', 44.5, 119.4, -95, 24, 4.4, -.628, '#20303c', weiss], ['park inn', 58.6, 119.4, -114.3, 24, 4.4, 2.513, '#20303c', weiss], ['U   Alexanderplatz', 80.72, 3.12, 41.05, 4.6, .6, Math.PI, blau, weiss], ['U   Alexanderplatz', 80.72, 3.12, 41.25, 4.6, .6, 0, blau, weiss], ['U', -261.9, 3.4, 327.2, .95, .95, 2.26 + Math.PI, blau, weiss, .06], ['U', -261.8, 3.4, 327.1, .95, .95, 2.26, blau, weiss, .06]]);
  // Alle Einzelstücke teilen sich wenige Oberflächen: je Oberfläche ein Zeichenaufruf statt rund 25
  const aus = zusammenlegen(g, 'wahrzeichen', [-480]); Wahr.linien(aus, striche, einheitlich, BILDTON); return aus;
}
// Weltzeituhr: fehlt in den amtlichen Gebäudedaten
function platzmoebel() {
  const g = new Group(), dazu = (geo, material, x, y, z, dreh = 0) => { const m = new Mesh(geo, material); m.position.set(x, y, z); m.rotation.y = dreh; m.name = 'platz'; g.add(m); };
  const dreher = (p, n) => { const q = new LatheGeometry(p.map(([y, r]) => new Vector2(r, y)), n).toNonIndexed(); q.computeVertexNormals(); return q; };
  const c = document.createElement('canvas'); c.width = 2048; c.height = 256; const x = c.getContext('2d');
  x.fillStyle = '#8d9091'; x.fillRect(0, 0, 2048, 256);
  const orte = ['LONDON', 'BERLIN', 'KAIRO', 'MOSKAU', 'DUBAI', 'KARATSCHI', 'ALMATY', 'HANOI', 'PEKING', 'TOKIO', 'SYDNEY', 'NOUMEA', 'WELLINGTON', 'SAMOA', 'HAWAII', 'ALASKA', 'VANCOUVER', 'DENVER', 'MEXIKO', 'HAVANNA', 'CARACAS', 'RIO', 'AZOREN', 'DAKAR'];
  for (let i = 0; i < 24; i++) {
    const u = i * 2048 / 24; x.fillStyle = i % 2 ? '#a5a7a6' : '#999c9c'; x.fillRect(u + 1.5, 3, 82.3, 250); x.fillStyle = '#b7a57c'; x.fillRect(u + 1.5, 106, 82.3, 46);
    x.fillStyle = '#26292b'; x.textAlign = 'center'; x.font = 'bold 12px Arial'; x.fillText(orte[i], u + 42, 34, 78); x.fillText('UTC ' + (i < 13 ? '+' + i : i - 24), u + 42, 62, 78); x.font = 'bold 34px Arial'; x.fillText(String((i + 13) % 24 + 1), u + 42, 141, 78); x.font = 'bold 11px Arial'; x.fillText(orte[(i * 7 + 3) % 24], u + 42, 190, 78); x.fillText(orte[(i * 11 + 5) % 24], u + 42, 215, 78);
  }
  const bild = new CanvasTexture(c); bild.colorSpace = SRGBColorSpace; bild.anisotropy = 8;
  const alu = new MeshStandardMaterial({ color: 0x9fa2a3, roughness: .42, metalness: .7 }), dunkel = new MeshStandardMaterial({ color: 0x3b3e40, roughness: .6, metalness: .4 }), tafel = new MeshStandardMaterial({ map: bild, roughness: .5, metalness: .25 });
  const deckel = new MeshStandardMaterial({ color: 0xc3bcaa, roughness: .72 }), rippe = new MeshStandardMaterial({ color: 0x8f897b, roughness: .7 }), [ux, uz] = [88.65, 93.3];
  dazu(dreher([[0, 1.5], [.18, 1.5], [.2, .78], [2.7, .74], [3.1, 1.3], [3.35, 2.9]], 24), alu, ux, 0, uz);
  dazu(dreher([[3.35, 2.9], [3.38, 3.28], [3.55, 3.3]], 24), dunkel, ux, 0, uz); dazu(new LatheGeometry([[3.55, 3.3], [5.65, 3.3]].map(([y, r]) => new Vector2(r, y)), 24), tafel, ux, 0, uz);
  dazu(dreher([[5.65, 3.3], [5.8, 3.36], [5.9, 3.3]], 24), dunkel, ux, 0, uz); dazu(dreher([[5.9, 3.3], [5.97, 3.12], [6.08, .6], [6.2, 0]], 24), deckel, ux, 0, uz); for (let i = 0; i < 24; i++) dazu(new BoxGeometry(2.6, .035, .05).rotateZ(-.042).translate(1.85, 6.045, 0).rotateY(i * Math.PI / 12 + .13), rippe, ux, 0, uz); dazu(new CylinderGeometry(.06, .08, 4, 8), dunkel, ux, 8, uz); dazu(new SphereGeometry(.42, 20, 14), alu, ux, 8.4, uz);
  [[1.1, .16, .4], [1.7, .2, 2.1], [2.3, .13, 4.4], [2.9, .24, 5.5]].forEach(([r, k, w]) => { const ring = new LatheGeometry([[-.025, r], [0, r + .03], [.025, r]].map(([y, q]) => new Vector2(q, y)), 48); ring.rotateX(.22); ring.rotateY(w); dazu(ring, alu, ux, 8.4, uz); dazu(new SphereGeometry(k, 14, 10), alu, ux + Math.cos(w) * r, 8.4 + Math.sin(w) * r * .12, uz + Math.sin(w) * r); });
  return zusammenlegen(g, 'platz');
}
// Kuppeln und Turmspitzen. LoD2 kennt nur flache oder zeltförmige Dächer: dem Dom fehlen alle Kuppeln, dem Alten Stadthaus der Turm.
// Lage, Durchmesser und Absätze aus der Höhenmessung (DOM1, siehe daten/15_oberflaeche.py), Figuren und Säulen frei nachgebildet.
function kuppeln(stufen, detail, dachCache, welt) {
  const g = new Group(), ring = (p, n = 32) => new LatheGeometry(p.map(([y, r]) => new Vector2(r, y)), n);
  const dazu = (geo, material, x, y, z, dreh = 0) => { const m = new Mesh(geo, material); m.position.set(x, y, z); m.rotation.y = dreh; g.add(m); };
  const eck = (x, z, r) => Array.from({ length: 12 }, (_, i) => [x + r * Math.cos(i * Math.PI / 6), z + r * Math.sin(i * Math.PI / 6)]);
  const stein = new MeshStandardMaterial({ color: 0x9a9284, roughness: .85 }), gold = new MeshStandardMaterial({ color: 0xcf9d3c, roughness: .35, metalness: .9 }), kupfer = new MeshStandardMaterial({ color: 0x7da394, roughness: .7 });
  const foto = n => { n = stufen[n] ? n : 'fern'; return dachCache[n] ??= dachMaterial(stufen[n], detail); };
  // Ein Feld der Trommel: Rundbogenfenster zwischen zwei Säulen
  const c = document.createElement('canvas'); c.width = 128; c.height = 256; const q = c.getContext('2d');
  q.fillStyle = '#a39b8b'; q.fillRect(0, 0, 128, 256); for (let i = 0; i < 12; i++) { q.fillStyle = i % 2 ? '#0000000c' : '#ffffff0c'; q.fillRect(0, i * 22, 128, 22); }
  q.fillStyle = '#c2bbab'; q.beginPath(); q.arc(64, 92, 31, Math.PI, 0); q.rect(33, 92, 62, 112); q.fill();
  q.fillStyle = '#23282c'; q.beginPath(); q.arc(64, 92, 24, Math.PI, 0); q.rect(40, 92, 48, 108); q.fill();
  q.fillStyle = '#6c6f6e'; for (const x of [55, 71]) q.fillRect(x, 70, 2, 130); for (const y of [112, 140, 168]) q.fillRect(40, y, 48, 2);
  for (const x of [0, 110]) { const v = q.createLinearGradient(x, 0, x + 18, 0); v.addColorStop(0, '#716a5e'); v.addColorStop(.4, '#cfc8b8'); v.addColorStop(1, '#6b6459'); q.fillStyle = v; q.fillRect(x, 26, 18, 206); q.fillStyle = '#cbc4b4'; q.fillRect(x - 2, 18, 22, 10); q.fillRect(x - 2, 232, 22, 8); }
  q.fillStyle = '#c6bfaf'; q.fillRect(0, 0, 128, 12); q.fillStyle = '#5c564c'; q.fillRect(0, 12, 128, 5);
  const bild = new CanvasTexture(c); bild.colorSpace = SRGBColorSpace; bild.wrapS = bild.wrapT = RepeatWrapping; bild.anisotropy = 8;
  const saeulen = new MeshStandardMaterial({ map: bild, roughness: .85, side: DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 });
  const flaechig = (t, ja) => { if (!ja) return t; t = t.toNonIndexed(); t.computeVertexNormals(); return t; };
  const trommel = (x, z, r, u, o, felder, kanten = 0, dreh = 0) => {
    const t = new CylinderGeometry(r, r, o - u, kanten || Math.max(24, felder), 1, true), uv = t.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setX(i, uv.getX(i) * felder);
    dazu(flaechig(t, kanten), saeulen, x, (u + o) / 2, z, dreh); dazu(flaechig(ring([[o - .1, r], [o, r * 1.06], [o + .7, r * 1.08], [o + .8, r * .9]], kanten || 32), kanten), stein, x, 0, z, dreh);
    welt.add(kanten ? Array.from({ length: kanten }, (_, i) => { const a = dreh + i * 2 * Math.PI / kanten; return [x + r * Math.sin(a), z + r * Math.cos(a)]; }) : eck(x, z, r * 1.04), u, o + .8, 'Kuppel');
  };
  // Stehende Figur: Gewand, Schultern, Kopf und ein erhobener Arm. Aus der Ferne zählt nur der Umriss
  const figur = (x, y, z, h, material, dreh = 0) => {
    dazu(ring([[y, h * .17], [y + h * .05, h * .15], [y + h * .34, h * .105], [y + h * .5, h * .085], [y + h * .66, h * .125], [y + h * .73, h * .1], [y + h * .76, h * .04], [y + h * .8, h * .055], [y + h * .86, h * .052], [y + h * .9, 0]], 9), material, x, 0, z, dreh);
    dazu(new CylinderGeometry(h * .018, h * .034, h * .36, 5).rotateZ(-.42).translate(h * .19, h * .83, 0), material, x, y, z, dreh);
  };
  // Kuppel von Traufe u bis Scheitel o, Laterne bis l, Kreuz (oder Figur) bis k
  const kuppel = (n, ton, x, z, r, u, o, rl, l, k, laterne = stein, kreuz = false) => {
    const p = [], ende = Math.acos(Math.min(.9, rl / r)); for (let i = 0; i <= 14; i++) { const a = ende * i / 14; p.push([u + (o - u) * Math.sin(a) / Math.sin(ende), r * Math.cos(a)]); }
    const schale = ring(p, r > 10 ? 48 : 32), f = new Color(ton).toArray(), bahn = schale.attributes.uv, rippen = r > 10 ? 24 : 16; schale.setAttribute('aTon', new Float32BufferAttribute(Array.from({ length: bahn.count }, (_, i) => [...f, bahn.getX(i) * rippen]).flat(), 4)); dazu(schale, foto(n), x, 0, z);
    welt.add(eck(x, z, r), u, u + (o - u) * .55, 'Kuppel'); welt.add(eck(x, z, r * .78), u + (o - u) * .5, u + (o - u) * .85, 'Kuppel'); welt.add(eck(x, z, Math.max(rl * 1.2, r * .4)), u + (o - u) * .8, l, 'Kuppel');
    if (rl > r * .3) {                                                             // breite, flache Glaslaterne
      const rund = new CylinderGeometry(rl * .96, rl * .96, l - o + .3, 32, 1, true), lage = rund.attributes.uv; for (let i = 0; i < lage.count; i++) lage.setX(i, lage.getX(i) * Math.round(rl * 4));
      dazu(rund, saeulen, x, (l + o - .3) / 2, z); dazu(ring([[l - .05, rl * .96], [l, rl * 1.06], [l + .25, rl * 1.07], [l + .35, rl * .98], [k, .05]]), laterne, x, 0, z); return;
    }
    // Laterne: Sockel, Säulenring mit Fenstern, Haube
    if (kreuz === 'figur') { dazu(ring([[o - .5, rl * 1.25], [o + .2, rl * 1.25], [o + .3, rl], [l - .3, rl * .9], [l - .2, rl * 1.1], [l, rl * 1.1], [l + .02, 0]], 16), stein, x, 0, z); figur(x, l, z, k - l, laterne, .6); return; }
    const lu = o + .45, lo = l - rl * 1.45, rund = new CylinderGeometry(rl, rl, lo - lu, 16, 1, true), lage = rund.attributes.uv; for (let i = 0; i < lage.count; i++) lage.setX(i, lage.getX(i) * 8);
    dazu(rund, saeulen, x, (lu + lo) / 2, z); dazu(ring([[o - .5, rl * 1.3], [lu - .05, rl * 1.3], [lu, rl]], 16), laterne, x, 0, z); dazu(ring([[lo - .05, rl], [lo, rl * 1.18], [lo + rl * .12, rl * 1.2], [lo + rl * .2, rl * 1.04], [lo + rl * .7, rl * .8], [lo + rl * 1.1, rl * .42], [l, .1]], 16), laterne, x, 0, z);
    if (k > l) { const h = k - l, d = Math.max(.09, h * .03); dazu(new CylinderGeometry(d, d, h, 6), gold, x, l + h / 2 - .1, z); dazu(new SphereGeometry(d * 2.6, 10, 8), gold, x, l + h * .1, z); if (kreuz) dazu(new CylinderGeometry(d, d, h * .55, 6).rotateZ(Math.PI / 2), gold, x, l + h * .66, z, .55); }
  };
  // Berliner Dom: Baukörper nach der Höhenmessung (daten/15_oberflaeche.py), Kuppelfuß bei 53 m, Schale bis 78 m, Durchmesser 41 m
  const patina = 0x93b8a9;
  trommel(-737.6, 318.3, 21.2, 32.2, 41, 28); trommel(-737.6, 318.3, 19.4, 41, 52.4, 24); kuppel('mitte', patina, -737.6, 318.3, 20.4, 53, 77.6, 3.2, 88.5, 98, kupfer, true);
  for (const [x, z, r, u, o, l, k] of [[-782.4, 306.6, 7.4, 50.2, 58.6, 63.5, 67], [-747, 362, 7.4, 50.2, 58.6, 63.5, 67], [-732, 284.2, 5.6, 43.4, 49.4, 52.6, 55], [-703, 328.4, 5.6, 45.2, 51.4, 54.8, 57.5]]) { trommel(x, z, r * .95, r > 7 ? 43.2 : u - 5.2, u - .6, 10); kuppel('mitte', patina, x, z, r, u, o, 1.1, l, k, kupfer, true); }
  // Alle übrigen Türme ebenso nach der Höhenmessung: Absätze, Durchmesser und Gesamthöhe auf etwa einen halben Meter
  // Humboldt Forum: achteckiger Unterbau mit Balustrade und Figuren an den Ecken, darauf Trommel, Kupferkuppel und Laterne mit Kreuz
  { const [x, z] = [-767.2, 579.3], r = 15.15, w = Math.PI / 12; trommel(x, z, r, 31.1, 40.8, 24, 8, w); dazu(flaechig(ring([[41.5, r * .9], [41.6, r * 1.02], [42.9, r * 1.02], [42.9, r * .98], [41.7, r * .98], [41.7, 12]], 8), true), stein, x, 0, z, w);
    dazu(ring([[41.6, 12.1], [44.5, 12.1], [44.6, 12.5], [45.1, 12.5], [45.2, 11.6]], 48), stein, x, 0, z);
    for (let i = 0; i < 8; i++) { const a = w + i * Math.PI / 4; figur(x + r * .99 * Math.sin(a), 42.9, z + r * .99 * Math.cos(a), 3.2, stein, a); }
    welt.add(eck(x, z, 12.5), 41.5, 45.2, 'Kuppel'); kuppel('mitte', 0x8d7669, x, z, 11.9, 45, 57, 2.4, 63.6, 68, gold, true); }
  // Altes Stadthaus: quadratischer Sockel, zwei Säulengeschosse, Kuppel mit der Fortuna
  { const [x, z] = [-67.7, 604.6], h = 10.6, t = new CylinderGeometry(h * Math.SQRT2, h * Math.SQRT2, 7, 4, 1, false).toNonIndexed(); t.computeVertexNormals(); t.rotateY(Math.PI / 4); dazu(t, stein, x, 30.4, z, .07); welt.add([[-h, -h], [h, -h], [h, h], [-h, h]].map(([a, b]) => [x + a, z + b]), 27, 33.9, 'Stadthaus');
    dazu(ring([[33.8, 10.1], [37.1, 10.1], [37.3, 10.3], [37.6, 10.3], [37.7, 9.3]]), stein, x, 0, z); welt.add(eck(x, z, 10.3), 33.8, 37.7, 'Stadthaus'); trommel(x, z, 9.3, 37.6, 50.4, 12); dazu(ring([[51.15, 9.8], [52.2, 9.8], [52.2, 9.5], [51.2, 9.5], [51.2, 7.5]]), stein, x, 0, z);
    trommel(x, z, 7.6, 51.2, 65.4, 10); dazu(ring([[66.1, 6.95], [66.4, 6.95], [68.1, 6.5], [68.3, 6.5], [68.35, 6.1]]), stein, x, 0, z); kuppel('mitte', 0x747b84, x, z, 6.25, 68.2, 76.9, 1.1, 77.6, 80.8, kupfer, 'figur'); }
  // Gendarmenmarkt, Deutscher und Französischer Dom: hohe Säulentrommel mit Balustrade, schmaleres Obergeschoss, Kuppel mit vergoldeter Figur
  for (const [x, z, y] of [[-1312.4, 1030, 0], [-1331.2, 845.9, -1.3]]) {
    dazu(ring([[23.9 + y, 9.8], [26.6 + y, 9.8], [26.9 + y, 9.4]]), stein, x, 0, z); trommel(x, z, 9.35, 26.8 + y, 41 + y, 12); dazu(ring([[41.75 + y, 9.75], [43.1 + y, 9.75], [43.1 + y, 9.45], [41.8 + y, 9.45], [41.8 + y, 7.2]]), stein, x, 0, z);
    trommel(x, z, 7.3, 41.8 + y, 49.2 + y, 12); kuppel('fern', patina, x, z, 6.65, 50 + y, 60.8 + y, 1.15, 62 + y, 67.8 + y, gold, 'figur'); welt.add(eck(x, z, 9.8), 23.9 + y, 26.9 + y, 'Kuppel');
  }
  // Bode-Museum: zwei Kuppeln mit breiter Glaslaterne
  trommel(-1196.1, 11.5, 16.2, 25.2, 33.4, 24); kuppel('fern', 0x85878a, -1196.1, 11.5, 15.9, 34.1, 45.7, 5.8, 47.9, 48.9);
  dazu(ring([[25.2, 9.9], [29.2, 9.9], [29.3, 10.3], [29.9, 10.4], [30, 9.3]]), stein, -1127.9, 0, 50.4); welt.add(eck(-1127.9, 50.4, 10.2), 25.2, 30, 'Kuppel'); kuppel('fern', 0x85878a, -1127.9, 50.4, 9.5, 29.9, 36.3, 4.4, 37.4, 38.2);
  // Neue Synagoge: Tambour mit sechzehn Seiten, Kuppel und zwei Ecktürme mit vergoldeten Rippen
  { const gerippt = (x, z, r, u, o, rl, l, k, n, b) => { kuppel('fern', 0xb4b5af, x, z, r, u, o, rl, l, k, gold);
      const p = Array.from({ length: 11 }, (_, i) => { const a = Math.acos(Math.min(.9, rl / r)) * i / 10; return new Vector2(r * Math.cos(a) * 1.006 + .05, u + (o - u) * Math.sin(a) / Math.sin(Math.acos(Math.min(.9, rl / r)))); });
      for (let i = 0; i < n; i++) dazu(new LatheGeometry(p, 1, i * 2 * Math.PI / n, b / r), gold, x, 0, z); dazu(ring([[u - .35, r * 1.02], [u + .12, r * 1.04], [u + .3, r * 1.005]]), gold, x, 0, z); };
    trommel(-1208.2, -324.3, 8.05, 19.5, 32.2, 16, 16, .1); gerippt(-1208.2, -324.3, 7.5, 33.1, 43.2, .75, 45.4, 50.2, 24, .24);
    for (const [x, z] of [[-1222.9, -320.2], [-1200.9, -310.6]]) gerippt(x, z, 2.2, 30.6, 33.4, .3, 34.3, 35.6, 12, .12); }
  // Sophien- und Parochialkirche: Helm und Spitze auf den gemessenen Turmgeschossen
  kuppel('fern', patina, -822.7, -390.5, 3.45, 52.3, 58, 1.05, 62.2, 67.9, kupfer, true); kuppel('fern', 0x8b8a8f, 46.3, 554.6, 4.5, 41.3, 47.2, 1.3, 53.6, 60.5, stein, true);
  // Nikolaikirche: die beiden Spitzhelme
  for (const [x, z] of [[-336.1, 572.9], [-336.1, 583.2]]) {
    for (const [o, u, h, y, n, w] of [[2.9 * Math.SQRT2, 4.95 * Math.SQRT2, 7, 50, 4, Math.PI / 4 - .03], [.1, 4.0, 33.5, 67.2, 8, Math.PI / 8 - .03]]) { const t = new CylinderGeometry(o, u, h, n, 1, true).toNonIndexed(); t.computeVertexNormals(); dazu(t, kupfer, x, y, z, w); }
    dazu(new SphereGeometry(.42, 10, 8), gold, x, 84.1, z); welt.add(eck(x, z, 4.4), 46.5, 53, 'Turmspitze'); welt.add(eck(x, z, 3), 53, 64, 'Turmspitze'); welt.add(eck(x, z, 1.5), 64, 84, 'Turmspitze');
  }
  // Rotes Rathaus: vier Uhren und der Fahnenmast
  const u = document.createElement('canvas'); u.width = u.height = 256; const w = u.getContext('2d'); w.translate(128, 128);
  w.fillStyle = '#4a2a22'; w.fillRect(-128, -128, 256, 256); w.fillStyle = '#d9d2bd'; w.beginPath(); w.arc(0, 0, 118, 0, 7); w.fill(); w.strokeStyle = '#2a2320'; w.lineWidth = 7; w.beginPath(); w.arc(0, 0, 114, 0, 7); w.stroke();
  for (let i = 0; i < 12; i++) { w.save(); w.rotate(i * Math.PI / 6); w.fillStyle = '#1f1b19'; w.fillRect(-5, -104, 10, 24); w.restore(); }
  for (const [a, l, b] of [[10.4 * Math.PI / 6, 62, 11], [4.3 * Math.PI / 3, 92, 8]]) { w.save(); w.rotate(a); w.fillStyle = '#1f1b19'; w.fillRect(-b / 2, -l, b, l + 14); w.restore(); }
  const zeit = new CanvasTexture(u); zeit.colorSpace = SRGBColorSpace; zeit.anisotropy = 4; const uhr = new MeshStandardMaterial({ map: zeit, roughness: .6 });
  for (let i = 0; i < 4; i++) { const a = .69 + i * Math.PI / 2; dazu(new PlaneGeometry(5, 5), uhr, -254.75 + Math.sin(a) * 7.12, 59, 389.05 + Math.cos(a) * 7.12, a); }
  return zusammenlegen(g, 'kuppeln', [-950, -480]);
}
// Gleiche Materialien zu je einem Zeichenaufruf verbinden
// Je Material ein Netz. Mit Grenzen (x-Werte) je Streifen eins: Was hinter der Kamera oder weitab vom Schattenbild steht, kostet dann nichts
function zusammenlegen(g, name = 'fernsehturm', grenzen = []) {
  g.updateMatrixWorld(true); const je = new Map(), aus = new Group();
  for (const m of g.children) {
    const q = (m.geometry.index ? m.geometry.toNonIndexed() : m.geometry).applyMatrix4(m.matrixWorld); let ort = 0;
    if (grenzen.length) { q.computeBoundingBox(); const x = (q.boundingBox.min.x + q.boundingBox.max.x) / 2; ort = grenzen.filter(a => x > a).length; }
    if (!je.has(m.material)) je.set(m.material, []); (je.get(m.material)[ort] ??= []).push(q);
  }
  for (const [material, streifen] of je) for (const liste of streifen) if (liste) { const m = new Mesh(mergeGeometries(liste), material); m.name = name; aus.add(m); }
  return aus;
}

export const dreiecke = (w4, karte) => karte?.neu ? karte.werte(w4).dreiecke : w4.info.render.triangles;
export function werte(w4, karte, bilder) {
  window.berlinKarte = window.karte = karte;
  if (karte?.neu) return { neu: true, ...karte.werte(w4) };
  let mb = 2048 * 2048 * 8; for (const t of Object.values(bilder)) if (t?.isTexture) mb += t.image.width * t.image.height * 16 / 3;
  const c = w4.domElement;
  return { neu: false, bildzeitMs: takt.ms, fps: takt.fps, aufrufe: w4.info.render.calls, dreiecke: w4.info.render.triangles, texturMB: Math.round(mb / 1048576), leinwand: [c.width, c.height] };
}

// ---------------------------------------------------------------- Startpunkte und Fußzeile je Karte

// Startliste einer Karte mit Beschreibung (für N8 im Spielcode). Dieselben Einträge bleiben erhalten: Nach dem Laden setzt
// startpunkteSetzen die Höhen aus dem Gelände (+1,5 m, innen +1,0 m über dem Boden), damit Startbild und Start stimmen.
// hoeher (m, frei): Start so viel weiter oben, z. B. über einer Mauerkrone mit einem Hindernis knapp voraus (Duisburg-Nord, Möllerbunker)
const startlisten = {};
const startEintrag = s => {
  const y = (s.y ?? s.dach ?? 0) + (s.innen ? 1 : 1.5) + (s.hoeher ?? 0), a = s.kurs * Math.PI / 180, blick = s.blick ?? [s.x + Math.sin(a) * 50, y, s.z - Math.cos(a) * 50];
  // Startbild knapp hinter und über dem Startpunkt: weiter zurück stünde die Kamera im Wald oder in einer Krone
  const zurueck = s.innen ? 1 : s.zurueck ?? 5, hoch = s.innen ? .3 : 2.5;
  return { label: s.label, detail: s.detail, start: [s.x, y, s.z, s.kurs], eye: [s.x - Math.sin(a) * zurueck, y + hoch, s.z + Math.cos(a) * zurueck], look: blick, quelle: s };
};
export function startliste(i) {
  const b = beschreibung(i); if (!b?.starts) return null;
  return startlisten[i] ??= b.starts.map(startEintrag);
}
// Boden unter einem Punkt: Gelände oder die Oberkante des höchsten Hindernisses darunter (Dach, Decke)
function bodenUnter(welt, x, z, von = 400) {
  const g = welt.height(x, z);
  for (let y = von; y > g; y -= .25) if (welt.hit(x, y, z, .05)) { let o = y; while (o < y + .25 && welt.hit(x, o, z, .05)) o += .02; return Math.max(g, o); }
  return g;
}
function startpunkteSetzen(i, welt, innen = []) {
  const liste = startliste(i); if (!liste) return;
  for (const e of liste) {
    const s = e.quelle, drin = s.innen && innen.find(p => p.label === s.label);
    if (drin) Object.assign(s, { x: drin.x, z: drin.z, y: drin.y, kurs: drin.kurs ?? s.kurs });
    const neu = startEintrag({ ...s, y: s.innen ? (drin ? drin.y : s.y ?? 0) : s.dach ? bodenUnter(welt, s.x, s.z, s.dach + 3) : welt.height(s.x, s.z) });
    e.start = neu.start; e.eye = neu.eye; e.look = neu.look;
  }
}
let fussVorher = null;
export function fusszeile(e, i) {
  if (!e) return; fussVorher ??= e.innerHTML;
  // Berlin zeigt die Fußzeile aus index.html, Karten mit Beschreibung ihre Quellen (Platz 0 ist seit dem 24.12.2026 Cinque Torri statt Leipzig)
  if (i === 3) { if (e.innerHTML !== fussVorher) e.innerHTML = fussVorher; e.hidden = false; return; }
  const b = beschreibung(i); e.hidden = !b?.quellen; if (b?.quellen) e.textContent = b.quellen;
}

// ---------------------------------------------------------------- Karten mit Gelände (Teufelsberg)

// Punkt in Ringen (gerade-ungerade Regel)
const imUmriss = (x, z, ring) => { let an = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [a, b] = ring[i], [c, d] = ring[j]; if ((b > z) !== (d > z) && x < (c - a) * (z - b) / (d - b) + a) an = !an; } return an; };
const kasten = ring => ({ x0: Math.min(...ring.map(p => p[0])), x1: Math.max(...ring.map(p => p[0])), z0: Math.min(...ring.map(p => p[1])), z1: Math.max(...ring.map(p => p[1])) });
// Fläche aus einem Umriss auf Höhe y (Wasser). y als Liste: eigene Höhe je Ring (Duisburg: Alte Emscher und Becken mit eigenem Spiegel)
function flaecheAus(ringe, y) {
  const p = [], ix = [];
  for (const [k, r] of ringe.entries()) {
    const v = r.map(([x, z]) => new Vector2(x, z)), o = p.length / 3, dreh = ShapeUtils.area(v) > 0, h = Array.isArray(y) ? y[k] : y; for (const [x, z] of r) p.push(x, h, z);
    for (const [a, b, c] of ShapeUtils.triangulateShape(v, [])) dreh ? ix.push(o + a, o + c, o + b) : ix.push(o + a, o + b, o + c);
  }
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setIndex(ix);
  g.setAttribute('normal', new Float32BufferAttribute(new Float32Array(p.length).map((_, i) => i % 3 === 1 ? 1 : 0), 3)); return g;
}
// Wände ohne Fußhöhe bekommen sie aus dem Gelände: Jede Ecke einer senkrechten Wand steht über ihrem Fuß
function sockelErgaenzen(wurzel, hoehe) {
  const v = new Vector3(); wurzel.updateMatrixWorld(true);
  wurzel.traverse(m => {
    if (!m.isMesh || !/^wand_/.test(m.name) && !/^wand_/.test(m.parent?.name ?? '') || m.geometry.attributes._sockel) return;
    const a = m.geometry.attributes.position, s = new Float32Array(a.count);
    for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(m.matrixWorld); s[i] = hoehe(v.x, v.z); }
    m.geometry.setAttribute('_sockel', new BufferAttribute(s, 1));
  });
}
// Kugelschalen (Radome) als Hindernis: getroffen, wer der Hülle näher als Dicke/2 + Radius kommt, über ihrer Unterkante und nicht in einem Loch.
// Löcher: Kegel (loecher) und Öffnungen (oeffnungen, docs/VERTRAG-teufelsberg.md F1): konvexe sphärische Vielecke aus Einheitsrichtungen. Offen ist die Hülle
// in Richtung d, wenn d im Vieleck liegt und von jeder Kante mindestens (r + rand) / Kugelradius im Bogenmaß entfernt ist (r = Drohnenradius, rand = halbe Strebe + Sicherheit)
function kugelTreffer(liste, x, y, z, r) {
  for (const k of liste) {
    const dx = x - k.mitte[0], dy = y - k.mitte[1], dz = z - k.mitte[2], d = Math.hypot(dx, dy, dz);
    if (Math.abs(d - k.radius) >= k.dicke / 2 + r || y < k.untenY) continue;
    if (d > 1e-6 && k.loecher.some(l => (dx * l.richtung[0] + dy * l.richtung[1] + dz * l.richtung[2]) / d > Math.cos(l.winkelGrad * Math.PI / 180))) continue;
    if (d > 1e-6 && k.oeffnungen.length) {
      const ux = dx / d, uy = dy / d, uz = dz / d, s = Math.sin(Math.min(1.5, (r + k.rand) / k.radius));
      if (k.oeffnungen.some(o => ux * o.mitte[0] + uy * o.mitte[1] + uz * o.mitte[2] > o.weit && o.kanten.every(n => ux * n[0] + uy * n[1] + uz * n[2] >= s))) continue;
    }
    return k.name;
  }
  return '';
}
// Öffnung F1 vorbereiten: Kantennormalen (Kreuzprodukt benachbarter Ecken, normiert, zur Mitte gewandt, auch bei falscher Umlaufrichtung) und ein Hüllkegel
function oeffnungVorbereiten(ecken) {
  const v = ecken.map(e => { const l = Math.hypot(e[0], e[1], e[2]); if (!(l > 0)) throw Error('Öffnung mit leerer Richtung'); return [e[0] / l, e[1] / l, e[2] / l]; });
  if (v.length < 3) throw Error('Öffnung mit weniger als 3 Ecken');
  let m = v.reduce((a, e) => [a[0] + e[0], a[1] + e[1], a[2] + e[2]], [0, 0, 0]); const ml = Math.hypot(...m) || 1; m = m.map(c => c / ml);
  const kanten = v.map((a, i) => { const b = v[(i + 1) % v.length], n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], l = Math.hypot(...n) || 1; return n.map(c => c / l); });
  if (kanten[0][0] * m[0] + kanten[0][1] * m[1] + kanten[0][2] * m[2] < 0) for (const n of kanten) { n[0] = -n[0]; n[1] = -n[1]; n[2] = -n[2]; }
  return { mitte: m, weit: Math.min(...v.map(e => e[0] * m[0] + e[1] * m[1] + e[2] * m[2])) - 1e-9, kanten, ecken: v };
}
const flaecheVon = p => Math.abs(p.reduce((s, [x, z], i) => { const [u, v] = p[(i + 1) % p.length]; return s + x * v - u * z; }, 0) / 2);
// Flache Dächer: Ein Prisma aus kollision.json ist landbar, wenn mindestens die Hälfte seiner Grundfläche als Dachfläche (Meshes dach*) flach (unter 10°)
// auf seiner Oberkante liegt (± 0,3 m). Satteldächer haben dort keine Fläche, die Kuppelstümpfe auf dem Hauptdach gehören zu ihren eigenen Prismen
function daecherLandbar(wurzel, liste, neu) {
  const FL = 12, raster = new Map(), COS = Math.cos(10 * Math.PI / 180), a = new Vector3(), b = new Vector3(), c = new Vector3();
  const prismen = liste.map(([p, u, o]) => { const e = { p, u, o, flach: 0, ...kasten(p) }; for (let i = Math.floor(e.x0 / FL); i <= Math.floor(e.x1 / FL); i++) for (let j = Math.floor(e.z0 / FL); j <= Math.floor(e.z1 / FL); j++) { const k = i * 10007 + j; if (!raster.has(k)) raster.set(k, []); raster.get(k).push(e); } return e; });
  wurzel.updateMatrixWorld(true);
  wurzel.traverse(m => {
    if (!m.isMesh || !/^dach/.test(m.name) && !/^dach/.test(m.parent?.name ?? '')) return;
    const pos = m.geometry.attributes.position, ix = m.geometry.index, n = ix ? ix.count : pos.count;
    for (let i = 0; i < n; i += 3) {
      a.fromBufferAttribute(pos, ix ? ix.getX(i) : i).applyMatrix4(m.matrixWorld); b.fromBufferAttribute(pos, ix ? ix.getX(i + 1) : i + 1).applyMatrix4(m.matrixWorld); c.fromBufferAttribute(pos, ix ? ix.getX(i + 2) : i + 2).applyMatrix4(m.matrixWorld);
      const ux = b.x - a.x, uy = b.y - a.y, uz = b.z - a.z, vx = c.x - a.x, vy = c.y - a.y, vz = c.z - a.z, nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = Math.hypot(nx, ny, nz);
      if (l < .02 || Math.abs(ny) / l < COS) continue;
      const mx = (a.x + b.x + c.x) / 3, my = (a.y + b.y + c.y) / 3, mz = (a.z + b.z + c.z) / 3;
      for (const e of raster.get(Math.floor(mx / FL) * 10007 + Math.floor(mz / FL)) ?? []) if (Math.abs(my - e.o) < .3 && mx > e.x0 && mx < e.x1 && mz > e.z0 && mz < e.z1 && imUmriss(mx, mz, e.p)) e.flach += l / 2;
    }
  });
  let zahl = 0; for (const e of prismen) if (e.flach >= .5 * flaecheVon(e.p)) { neu(e.p, e.o, 'Gebäude'); zahl++; }
  return zahl;
}
// Punkt im Umriss oder näher als r an seinem Rand (wie Bo in game.js für die Prismen)
function naheUmriss(x, z, ring, r) {
  let an = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [a, b] = ring[i], [c, d] = ring[j], fx = c - a, fz = d - b; if ((b > z) !== (d > z) && x < (z - b) * fx / fz + a) an = !an;
    const t = Math.min(1, Math.max(0, ((x - a) * fx + (z - b) * fz) / (fx * fx + fz * fz || 1))); if ((x - a - fx * t) ** 2 + (z - b - fz * t) ** 2 <= r * r) return true;
  }
  return an;
}

// Anteil der Kiefern je 8-m-Zelle des Rasters (Kanal R, weich gezeichnet), für die Farbe der Streu im Waldboden. Ohne Bäume: halb und halb
function kiefernBild(baeume, R, ablage) {
  const N = 256, sx = N / (R.x1 - R.x0), sz = N / (R.z1 - R.z0), k = new Float32Array(N * N), a = new Float32Array(N * N), nr = baeume?.artNamen?.indexOf('kiefer') ?? -1;
  for (const t of baeume?.alle ?? []) { const i = Math.floor((t[0] - R.x0) * sx), j = N - 1 - Math.floor((t[1] - R.z0) * sz); if (i < 0 || j < 0 || i >= N || j >= N) continue; a[j * N + i]++; if (t[4] === nr) k[j * N + i]++; }
  const weich = f => { const g = new Float32Array(N * N); for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { let s = 0; for (let v = -2; v <= 2; v++) for (let u = -2; u <= 2; u++) s += f[Math.min(N - 1, Math.max(0, j + v)) * N + Math.min(N - 1, Math.max(0, i + u))]; g[j * N + i] = s; } return g; };
  const ks = weich(weich(k)), as = weich(weich(a)), d = new Uint8Array(N * N * 4);
  for (let p = 0; p < N * N; p++) { d[p * 4] = Math.round(255 * (as[p] > .5 ? ks[p] / as[p] : .5)); d[p * 4 + 3] = 255; }
  const t = new DataTexture(d, N, N, RGBAFormat); t.minFilter = t.magFilter = LinearFilter; t.wrapS = t.wrapT = ClampToEdgeWrapping; t.needsUpdate = true; ablage.push(t); merke(N, N, 4, false);
  return t;
}
// Bäume einer Karte mit Gelände: Standorte aus <karte>/baeume.json, Modelle aus dem Waldsatz (assets/<satz>/), Ahorn und Linde aus Berlin
async function waldBauen(w4, gruppe, b, frei, boden, fehlt) {
  const O = b.ordner, plan = await json(O + 'baeume.json'); if (!plan?.instanzen?.length) { fehlt.push(O + 'baeume.json'); return null; }
  const satz = b.baumsatz, wald = await json(satz + '/wald.json').catch(() => null), glbWald = await glbLaden(satz + '/wald.glb').catch(() => null), glbBerlin = await glbLaden('baeume/baeume.glb').catch(() => null);
  if (!glbWald) fehlt.push(satz + '/wald.glb'); if (!wald) fehlt.push(satz + '/wald.json');
  const arten = plan.arten ?? ['kiefer', 'eiche', 'birke', 'robinie', 'pappel', 'ahorn', 'linde'], modelle = [], breiten = [], ersatz = { kiefer: 'linde', eiche: 'platane', birke: 'ahorn', robinie: 'ahorn', pappel: 'linde', ahorn: 'ahorn', linde: 'linde' };
  const holeArt = (glb, art) => {
    const satzArt = {};
    for (const st of ['nah', 'mittel']) {
      satzArt[st] = [];
      glb?.traverse(m => {
        if (!m.isMesh || ![m.name, m.parent?.name].some(n => n?.startsWith(`${art}_${st}`))) return;
        const g = m.geometry.clone().applyMatrix4(m.matrixWorld), alt = m.material;
        if (!alt.userData.berlin) {
          const laub = alt.transparent || alt.alphaTest > 0 || /blatt|laub|leaf|krone|nadel/i.test(alt.name);
          alt.userData.berlin = 1; alt.transparent = false; alt.metalness = 0;
          if (laub) { Object.assign(alt, LAUBKANTE); alt.side = DoubleSide; alt.shadowSide = DoubleSide; alt.roughness = Math.max(.6, alt.roughness); }
          for (const t of ['map', 'normalMap', 'roughnessMap', 'aoMap']) if (alt[t]) { alt[t].anisotropy = 4; merke(alt[t].image.width, alt[t].image.height, 4, true); }
          // Laub im Atlas verliert in den kleinen Mip-Stufen seine Deckung (der Mittelwert fällt unter die Schwelle, ferne Kronen verschwinden, die Stämme bleiben):
          // Deckung je Stufe anheben, wie bei Laub mit alphaToCoverage üblich
          const deckung = laub && alt.map && glb === glbWald ? ' { vec2 gm=fwidth(vMapUv*vec2(textureSize(map,0))); float mip=max(0.,log2(max(max(gm.x,gm.y),1e-4))); diffuseColor.a=max(diffuseColor.a*(1.+mip*.3),textureLod(map,vMapUv,min(mip,2.5)).a); }' : '';
          veredeln(alt, { name: (glb === glbWald ? 'wald' : 'baum') + (laub ? 'L' : 'S'), vKopf: 'invariant gl_Position;', vVor: WIND, farbe: LAUBTON + deckung, normale: laub ? ' normal=normalize(vNormal);' : '', ende: laub ? LAUBLICHT : '' });
          if (laub && alt.map && !BISHER.has('laub')) alt.userData.tiefe = laubTiefe(alt, glb === glbWald);
        }
        satzArt[st].push({ geometry: g, material: alt });
      });
    }
    if (!satzArt.nah.length) satzArt.nah = satzArt.mittel; if (!satzArt.mittel.length) satzArt.mittel = satzArt.nah;
    return satzArt.nah.length ? satzArt : null;
  };
  for (const art of arten) {
    const q = holeArt(glbWald, art) ?? holeArt(glbBerlin, art) ?? holeArt(glbBerlin, ersatz[art] ?? 'linde');
    if (!q) continue;
    let x0 = 0, x1 = 0; for (const t of q.nah) { t.geometry.computeBoundingBox(); x0 = Math.min(x0, t.geometry.boundingBox.min.x); x1 = Math.max(x1, t.geometry.boundingBox.max.x); }
    breiten.push(x1 - x0); modelle.push(q);
  }
  if (modelle.length < arten.length) { const e = ersatzBaum(); veredeln(e.material, { name: 'baumersatz', vVor: WIND }); while (modelle.length < arten.length) { modelle.push({ nah: [e], mittel: [e] }); breiten.push(.6); } }
  // Baumbilder: Atlas des Waldsatzes, Arten ohne eigenes Bild nehmen die ähnlichste
  // Ferne Bäume nehmen vorerst Berlins Baumbilder (Linde, Platane, Ahorn): Mit dem Waldatlas erscheinen sie im Spiel als weiße Stangen ohne Krone
  // (Prüfung 23.12., Seeufer). ?atlas=wald zeigt den Waldatlas zum Nachprüfen
  const berlinAtlas = (param.get('atlas') ?? b.baumbilder ?? 'baeume') !== 'wald', bPlan = berlinAtlas ? await json('baeume/baeume.json') : null, ordnerBild = berlinAtlas ? 'baeume' : satz;
  const imp = berlinAtlas ? bPlan.impostor : wald?.impostor, atlasArten = (imp?.arten ?? wald?.arten ?? []).map(a => a.name ?? a);
  const atlas = art => berlinAtlas ? ({ kiefer: 0, eiche: 1, birke: 2, robinie: 2, pappel: 0, ahorn: 2, linde: 0 }[art] ?? 0) : (i => i >= 0 ? i : Math.max(0, atlasArten.indexOf({ ahorn: 'eiche', linde: 'eiche' }[art] ?? 'eiche')))(atlasArten.indexOf(art));
  const bild = imp?.elevationen_grad?.length === 4 && await bildTextur(w4, ordnerBild + '/' + imp.datei, { wrap: ClampToEdgeWrapping }).catch(() => null);
  const norm = bild && imp.normal && await bildTextur(w4, ordnerBild + '/' + imp.normal, { wrap: ClampToEdgeWrapping, farbe: false, halb: true }).catch(() => null);
  if (!bild) fehlt.push(satz + '/impostor');
  // Siebtes Feld (F2): absolute Fußhöhe y, für Bäume außerhalb des Rasters (±1024); sonst aus dem Gelände.
  // Die Fußhöhe kommt aus dem DGM ohne Erdkrümmung, das Umland unter dem Baumring (fern/umland.glb) hat sie eingerechnet (k = 0,13): abziehen, sonst schweben die Ringbäume 0,13–0,27 m
  // Baumring (Beschreibung „baumring“, Cinque Torri): Bäume hinter dem Rasterrand bis 650 m, nach außen ausgedünnt, Fußhöhe auf dem Umland (7. Feld).
  // Ohne ihn endete der Wald hart am Rasterrand, 110 m hinter dem Kartenrand (Mangel CT-06). Arten nach Namen, die Liste kann anders geordnet sein
  const ring = b.baumring ? await json(O + b.baumring).catch(() => null) : null;
  if (b.baumring && !ring?.instanzen?.length) fehlt.push(O + b.baumring);
  const ringArt = (ring?.arten ?? []).map(a => arten.indexOf(a)), ringBaeume = (ring?.instanzen ?? []).filter(t => ringArt[t[4]] >= 0).map(t => [t[0], t[1], t[2], t[3], ringArt[t[4]], t[5], t[6]]), imRing = new Set(ringBaeume);
  const instanzen = plan.instanzen.concat(ringBaeume).filter(t => frei(t[0], t[1], Number.isFinite(t[6]) ? t[6] : undefined)).map(t => { const c = t.slice(0, 6); while (c.length < 6) c.push(t[2] * .3); c[6] = Number.isFinite(t[6]) ? t[6] - (t[0] * t[0] + t[1] * t[1]) * .87 / 12742000 : boden(t[0], t[1]); c[7] = atlas(arten[t[4]] ?? 'eiche'); if (imRing.has(t)) c[8] = 1; return c; });
  const berlinPlan = await json('baeume/baeume.json').catch(() => null), krone = arten.map((a, i) => wald?.modell?.[a]?.krone ?? berlinPlan?.modell?.[a]?.krone ?? breiten[i]);
  const fertig = new Baeume(instanzen, modelle, bild ? { tex: bild, norm, plan: imp, deckung: !berlinAtlas } : null, gruppe, bild ? [26, 105] : [32, 420], krone, null, boden);
  fertig.artNamen = arten; return fertig;
}

// Teile einer Karte mit Gelände freigeben: aus entsorgen() und nach einem Fehler beim Bau. Dann ruft game.js entsorgen() nicht auf und lädt eine andere Karte;
// ohne das blieben Texturen, Geländenetz und der Dunst des Teufelsbergs stehen (Prüfung C3)
function kartenTeileFreigeben(r, bilder) {
  for (const sz of [r.szene, r.fern]) sz?.traverse(m => { m.geometry?.dispose(); for (const a of [].concat(m.material ?? [])) { for (const t of Object.values(a)) t?.isTexture && t.dispose(); a.dispose(); } });
  r.gel?.entsorgen(); r.detail?.dispose(); r.licht?.dispose(); r.fernLicht?.dispose(); for (const f of r.aufraeumen ?? []) f?.();
  if (r.stile) stileFreigeben(r.stile, bilder); for (const t of r.bilder ?? []) t.dispose(); U.dunst.value.set(.000105, 420, 2600, 0);
}
async function gelaendeKarteBauen(o, b) {
  const reste = {};
  try { return await gelaendeKarteBauenTeile(o, b, reste); }
  catch (e) { try { kartenTeileFreigeben(reste, o.bilder); } catch (f) { console.warn(b.name + ': Aufräumen nach Fehler: ' + f.message); } throw e; }
}
async function gelaendeKarteBauenTeile({ w4, bilder, Welt, einstellungen, handy }, b, reste) {
  const atmen = () => new Promise(r => setTimeout(r, 0)), t0 = performance.now(), fehlt = [], O = b.ordner;
  // Teile, die nur der Teufelsberg hat (Station mit Radomen und Turm, Berliner Fernsehturm in der Ferne). Andere Karten schalten sie in ihrer Beschreibung ab: teile: { station: false, fernsehturm: false }
  const teile = { station: true, fernsehturm: true, ...b.teile };
  const versuch = async (name, f, sonst) => { try { return await f(); } catch (e) { console.warn(b.name + ': ' + name + ' nicht geladen, Platzhalter. ' + e.message); fehlt.push(name); return sonst ? sonst() : null; } finally { await atmen(); } };
  const pflicht = async (name, f) => { const x = await versuch(name, f); if (x == null && !fehlt.includes(name)) fehlt.push(name); return x; };
  inhalt = undefined; speicher.bytes = speicher.gepackt = 0; vermisst.clear(); geholt.clear(); const bilderDerKarte = geladen = [];
  // Klare Sommerluft: Der Dunst nimmt erst über viele Kilometer zu, der Fernsehturm in 14 km bleibt als Umriss sichtbar
  U.dunst.value.set(.000058, 420, 52000, 0);
  // Andere Luft je Karte („dunst“: [Dichte je m, Skalenhöhe in m, Weite des Horizontübergangs in m]); fern.json „vorschlag_uDunst“ geht weiter vor
  if (b.dunst?.length === 3) U.dunst.value.set(...b.dunst, 0);
  const szene = new Scene(), welt3d = new Group(), fern = new Scene(), aufraeumen = [];
  Object.assign(reste, { szene, fern, aufraeumen, bilder: bilderDerKarte });
  szene.matrixWorldAutoUpdate = true; szene.add(welt3d);
  const plan = await versuch('boden.json', () => json(O + 'boden/boden.json')) ?? {}, kplan = await versuch('karte.json', () => json(O + 'karte.json')) ?? {};
  let sonne = kplan.sonne?.hoehe ? kplan.sonne : plan.sonne?.hoehe ? plan.sonne : null; if (!sonne) { fehlt.push('sonne'); sonne = b.sonne; }
  if (param.has('sonne')) sonne = { ...sonne, azimut: +param.get('sonne') };
  const richtung = sonnenRichtung(sonne);
  aufraeumen.push(await versuch('himmel', () => himmelBauen(w4, szene, sonne, bilder, b.umgebungBoden)));
  // Hintergrund-Durchgang: Himmel, Skyline und Fernsehturm jenseits von 6 km mit eigener Tiefe (near 4 km)
  const himmel = szene.getObjectByName('himmel'); if (himmel) fern.add(himmel);
  fern.environment = szene.environment; fern.environmentIntensity = szene.environmentIntensity; fern.matrixWorldAutoUpdate = true;
  const licht = new DirectionalLight(0xffedd3, 7.4);
  licht.castShadow = true; licht.shadow.mapSize.set(2048, 2048); licht.shadow.radius = 1.5; szene.add(licht, licht.target); merke(2048, 2048, 4, false); if (!BISHER.has('schatten')) schattenbildAnlegen(w4, licht);
  const fernLicht = new DirectionalLight(0xffedd3, 7.4); fernLicht.position.copy(richtung).multiplyScalar(1000); fern.add(fernLicht, fernLicht.target);
  const detail = detailTextur(w4, bilder); Object.assign(reste, { licht, fernLicht, detail });

  // Gelände: Höhenraster, darin der Teufelssee 1,2 m eingetieft (das Raster trägt dort den Spiegel; ohne Tiefe kämpften Wasser und Boden um dieselben Pixel)
  const seePlan = await versuch('gelaende.json', () => json(O + 'boden/gelaende.json')), seen = (seePlan?.wasser ?? []).filter(w => w.umriss?.length > 2).map(w => ({ ...w, ...kasten(w.umriss) }));
  if (!seePlan) fehlt.push(O + 'boden/gelaende.json');
  // Ein Block (Teufelsberg) oder zwei: ganzes Raster und ein feiner Block um die Türme (Cinque Torri). Stufen und Grenzen der Netze aus der Beschreibung („gelaende“)
  const gel = await versuch('hoehe.bin', async () => {
    const a = await holen(O + 'boden/hoehe.bin'); if (!a) throw Error('fehlt');
    const [grob, fein] = rasterLesenAlle(await a.arrayBuffer());
    for (const r of [grob, fein]) if (r) for (const w of seen) for (let zi = Math.floor((w.z0 - r.z0) / r.schritt); zi <= Math.ceil((w.z1 - r.z0) / r.schritt); zi++) for (let xi = Math.floor((w.x0 - r.x0) / r.schritt); xi <= Math.ceil((w.x1 - r.x0) / r.schritt); xi++) {
      if (xi < 0 || zi < 0 || xi >= r.b || zi >= r.h) continue; const x = r.x0 + xi * r.schritt, z = r.z0 + zi * r.schritt;
      if (imUmriss(x, z, w.umriss) && [[1, 0], [-1, 0], [0, 1], [0, -1]].every(([a, c]) => imUmriss(x + a * 1.2, z + c * 1.2, w.umriss))) r.y[zi * r.b + xi] = Math.min(r.y[zi * r.b + xi], w.hoehe - 1.2);
    }
    return new Gelaende(grob, { ...b.gelaende, fein });
  });
  reste.gel = gel; const roh = gel ? (x, z) => gel.hoehe(x, z) : () => 0;
  const see = (x, z) => { for (const w of seen) if (x > w.x0 && x < w.x1 && z > w.z0 && z < w.z1 && imUmriss(x, z, w.umriss)) return w; return null; };
  // Boden unter der Drohne: höchster Punkt unter ihrem Aufprallradius (welt.radius, je Drohnentyp aus dem Drohnenblatt, setzt game.js)
  const welt = new Welt(), hoehe = (x, z) => { const w = see(x, z), R = welt.radius; if (w) return Math.max(w.hoehe, roh(x, z)); return Math.max(roh(x, z), roh(x + R, z), roh(x - R, z), roh(x, z + R), roh(x, z - R)); };

  // Böden: fein (0,2 m) im Stationsbereich, karte (0,5 m) im ganzen Raster. Fehlt eins, springt das andere oder ein grauer Ersatz ein
  const stufen = {};
  for (const n of ['fein', 'karte']) {
    const e = plan[n], tex = e && await versuch('boden/' + n, () => bildTextur(w4, O + 'boden/' + e.datei.replace(/^.*\//, ''), { wrap: ClampToEdgeWrapping, aniso: 8 }));
    if (tex) stufen[n] = { ...e, tex, rect: rectVon(e) }; else if (!fehlt.includes('boden/' + n)) fehlt.push('boden/' + n);
  }
  if (!stufen.karte) { const t = new DataTexture(new Uint8Array([104, 112, 84, 255]), 1, 1, RGBAFormat); t.colorSpace = SRGBColorSpace; t.needsUpdate = true; bilderDerKarte.push(t); stufen.karte = { ...b.raster, tex: t, rect: rectVon(b.raster) }; }
  stufen.fein ??= stufen.karte; stufen.fern = stufen.karte; stufen.mitte = stufen.nah = stufen.fein;    // Namen, die Dächer und Kuppeln erwarten
  const maske = await versuch('boden/maske', () => bildTextur(w4, O + 'boden/maske.jpg', { farbe: false, wrap: ClampToEdgeWrapping, aniso: 8 }));
  if (!maske && !fehlt.includes('boden/maske')) fehlt.push('boden/maske');
  // Waldboden: Streubild (Poly Haven forest_leaves_04, CC0) für den Nahbereich; Anteil der Kiefern je Zelle folgt, sobald die Bäume geladen sind
  const streuBild = maske && await versuch('boden/waldboden', () => bildTextur(w4, O + 'boden/waldboden_farbe.jpg', { aniso: 8 }));
  const waldBoden = { uArt: { value: null }, uWaldDetail: { value: streuBild || null } };
  // Felsbild für steile Wände (nur Karten mit „felswand“ in der Beschreibung, Cinque Torri): bodenMaterial legt es seitlich auf Wände, statt das Bodenbild senkrecht zu verschmieren
  const felswand = b.felswand ? await versuch(O + b.felswand, () => bildTextur(w4, O + b.felswand, { farbe: false, aniso: 8 })) : null;
  // Nahbild des Bodens (Beschreibung „bodennah“, Cinque Torri): Gras, Steine und die harte Grenze dazwischen im Tiefflug (bodenMaterial, BODENNAH)
  const bodenNah = b.bodennah && felswand ? await versuch(O + b.bodennah, () => bildTextur(w4, O + b.bodennah, { farbe: false, aniso: 8 })) : null;
  const bodenStoff = bodenMaterial(stufen.fein.tex, detail, stufen.fein.rect, 80, maske, b.raster, { bild: stufen.karte.tex, rect: stufen.karte.rect }, waldBoden, felswand, bodenNah, b.wandfarbe, b.bodenFarbig);
  if (gel) { const m = gel.netzBauen(bodenStoff); m.renderOrder = 20; welt3d.add(m); }
  else { const m = new Mesh(rechteck(b.raster.x0, b.raster.x1, b.raster.z0, b.raster.z1), bodenStoff); m.receiveShadow = true; m.renderOrder = 20; m.name = 'boden_ersatz'; welt3d.add(m); }
  await atmen();
  // Teufelssee: Wasser wie die Spree, auf dem gemessenen Spiegel. Jede Fläche auf ihrem eigenen Spiegel (Duisburg: Alte Emscher, Klär- und Kühlbecken)
  if (seen.length) await versuch('wasser', () => { const u = seeUmgebung(w4); if (u) aufraeumen.push(() => u.dispose()); return wasserBauen(welt3d, [], stufen.karte, detail, { teil: { wasser: flaecheAus(seen.map(w => w.umriss), seen.map(w => w.hoehe + .02)) } }, { umgebung: u?.texture }) ?? true; });

  // Physik: Gelände wie gezeichnet, Wasser über die Belagsabfrage, Hangregel, Hubgrenze 7,2 m/s (Eindringen geteilt durch die Zeit seit der letzten Prüfung,
  // im Spiel 2 cm je Physikschritt). Decke aus karte.json („decke“, Scheitel + 150 m), sonst aus der Beschreibung
  welt.bounds = [...b.bounds]; welt.center = [...b.center]; welt.ceiling = kplan.decke > 0 ? kplan.decke : b.ceiling;
  welt.art = (x, z) => see(x, z) ? 1 : 0; welt.neigung = (x, z) => see(x, z) || !gel ? 0 : gel.neigung(x, z); welt.normale = (x, z) => gel ? gel.normale(x, z) : [0, 1, 0]; welt.hub = 7.2;
  // Landbare Flächen: flache Dächer (Neigung unter 10°), Decken, Podeste und Kuppelboden des Turms. Sanftes Aufsetzen wie auf dem Gelände (w8.check, vorschau.js),
  // Wände, Kronen und Radome bleiben Absturz. welt.height(x, z, y) liefert die höchste Fläche unter dem Drohnenradius, deren Oberkante höchstens bei y liegt,
  // sonst das Gelände, und schreibt den Namen der Fläche nach welt.auf ('' = Gelände). Ohne y (Startpunkte, Schatten, Bäume) bleibt es beim Gelände.
  // Die Oberkante liegt 1 µm über dem Prisma: Wer auf ihr ruht, berührt das Prisma darunter nicht (Rundung).
  // Eingetragen wird mit 0,3 m Rand, so groß wie der größte Aufprallradius im Drohnenblatt: welt.height prüft danach genau mit dem Radius der fliegenden Drohne
  const FL = 12, RF = .3, flaechen = new Map(), flZelle = (i, j) => (i + 4096) * 8192 + j + 4096;
  const flaecheNeu = (p, o, name) => {
    const e = { p, o: o + 1e-6, name, ...kasten(p) };
    for (let i = Math.floor((e.x0 - RF) / FL); i <= Math.floor((e.x1 + RF) / FL); i++) for (let j = Math.floor((e.z0 - RF) / FL); j <= Math.floor((e.z1 + RF) / FL); j++) { const k = flZelle(i, j); if (!flaechen.has(k)) flaechen.set(k, []); flaechen.get(k).push(e); }
  };
  welt.auf = ''; welt.flaechen = flaechen;
  welt.height = (x, z, y) => {
    const g = hoehe(x, z), R = welt.radius; welt.auf = ''; if (!(y > g) || !flaechen.size) return g;
    let best = g; for (const e of flaechen.get(flZelle(Math.floor(x / FL), Math.floor(z / FL))) ?? []) if (e.o > best && e.o <= y && x > e.x0 - R && x < e.x1 + R && z > e.z0 - R && z < e.z1 + R && naheUmriss(x, z, e.p, R)) { best = e.o; welt.auf = e.name; }
    return best;
  };
  const kugeln = []; welt.kugeln = kugeln;
  welt.kugel = ({ name = 'Radom', mitte, radius, dicke = .3, untenY = -1e9, loecher = [], oeffnungen = [], rand = .06 }) => {
    const k = { name, mitte, radius, dicke, untenY, rand, loecher: loecher.map(l => { const [x, y, z] = l.richtung, n = Math.hypot(x, y, z) || 1; return { richtung: [x / n, y / n, z / n], winkelGrad: l.winkelGrad }; }), oeffnungen: oeffnungen.map(oeffnungVorbereiten) };
    kugeln.push(k); return k;
  };
  const fest = welt.hit.bind(welt); welt.hit = (x, y, z, r = welt.radius) => fest(x, y, z, r) || kugelTreffer(kugeln, x, y, z, r);

  // Gebäude (LoD2) mit Stationsstilen, Wände mit Fußhöhe
  const stile = reste.stile = await fassadenLaden(w4, bilder, fehlt, kplan.stile?.length ? kplan.stile : b.stile, O, true); await atmen();     // Stilliste aus karte.json, sonst aus der Beschreibung
  const dachCache = {}, haeuser = await pflicht(O + 'gebaeude/gebaeude.glb', () => glbLaden(O + 'gebaeude/gebaeude.glb'));
  if (haeuser) { sockelErgaenzen(haeuser, roh); gebaeudeAnziehen(haeuser, stufen, stile, detail, dachCache); welt3d.add(haeuser); }
  const pruefeListe = k => { if (k && !(Array.isArray(k) && k.length && k.every(e => Array.isArray(e?.[0]) && e[0].length > 2 && e[2] > e[1]))) throw Error('kein gültiges Verzeichnis der Hindernisse'); return k; };
  const kollision = await pflicht(O + 'gebaeude/kollision.json', async () => pruefeListe(await json(O + 'gebaeude/kollision.json')));
  for (const [p, u, o] of kollision ?? []) welt.add(p, u, o, 'Gebäude');
  if (haeuser && kollision) daecherLandbar(haeuser, kollision, flaecheNeu);
  await atmen();

  // Station: Radome (drei Stufen), Kugelschalen, Turm (fern, mittel, nah bis 80 m), Dachteile, Innenmaße.
  // Die Modelle tragen keine Bilder: Materialien turm und radom bekommen station/<name>_farbe/_normal/_orm.jpg (ORM: R Verdeckung, G Rauheit, B Metall).
  // Membranen und Planen sind von beiden Seiten zu sehen. Normalen und ORM in halber Größe (spart rund 65 MB Texturspeicher)
  // bildTextur dreht die Bilder (imageOrientation flipY, v = 0 unten), die Stationsmodelle haben glTF-UV (v = 0 oben): v einmal je Geometrie spiegeln.
  // Ohne das lagen alle Stationsbilder an der falschen Stelle des Atlas (Kern auf dem Dach blass statt Flaggenwand, Graffiti der Etagen vertauscht)
  const stationsBilder = {}, gespiegelt = new Set(), stationsStoff = async wurzel => {
    const je = {}; wurzel.traverse(m => { if (m.isMesh && /^(turm|radom)$/.test(m.material?.name)) (je[m.material.name] ??= []).push(m); });
    for (const [n, liste] of Object.entries(je)) {
      const [farbe, normal, orm] = stationsBilder[n] ??= await Promise.all([[n + '_farbe.jpg', true], [n + '_normal.jpg', false], [n + '_orm.jpg', false]].map(([d, f]) => bildTextur(w4, O + 'station/' + d, { farbe: f, wrap: RepeatWrapping, aniso: 8, halb: !f }).catch(() => { fehlt.push(O + 'station/' + d); return null; })));
      for (const m of liste) {
        const uv = m.geometry.attributes.uv;
        if (uv && !gespiegelt.has(m.geometry)) {
          gespiegelt.add(m.geometry); for (let i = 0; i < uv.count; i++) uv.setY(i, 1 - uv.getY(i)); uv.needsUpdate = true;
          // Die Innenseite der Radom-Membran dunkelt radome.glb selbst ab (eigenes Atlasfeld, COLOR_0 Turm 0,85, sonst 0,45; tools/station/radom.py).
          // Die frühere Abdunkelung hier über ein festes UV-Feld traf mit dem Netz vom 23.12. keine Ecke mehr und ist entfallen
        }
        const st = m.material; if (farbe) { st.map = farbe; st.color.set(0xffffff); } if (normal) st.normalMap = normal; if (orm) { st.roughnessMap = st.metalnessMap = st.aoMap = orm; st.roughness = st.metalness = 1; } st.side = DoubleSide; st.needsUpdate = true;
        // Radome: Verdeckung (Umgebungslicht und -spiegelung) zusätzlich mit der Eckenfarbe, damit die abgedunkelte Innenseite nicht wie Glas den Himmel spiegelt.
        // Erst nach den Bildern veredeln (veredeln liest roughness und roughnessMap); gebaeudeAnziehen lässt das Material danach in Ruhe
        if (n === 'radom' && !st.userData.berlin) { veredeln(st, { name: 'radom', verdeckung: 'texture2D( aoMap, vAoMapUv ).r * min( 1., vColor.r * 1.1 )' }); st.userData.berlin = 1; }
      }
    }
  };
  const stufig = [];        // [{ mitte: Vector3, stufen: [[bis, [netze]], …] }]
  const radome = !teile.station ? null : await pflicht(O + 'station/radome.glb', () => glbLaden(O + 'station/radome.glb'));
  if (radome) {
    await stationsStoff(radome); gebaeudeAnziehen(radome, stufen, stile, detail, dachCache); welt3d.add(radome);
    const je = {}; radome.traverse(m => { const t = m.isMesh && /radom_([a-z]+)_(nah|mittel|fern)/.exec(m.name + ' ' + (m.parent?.name ?? '')); if (t) ((je[t[1]] ??= { nah: [], mittel: [], fern: [] })[t[2]]).push(m); });
    for (const q of Object.values(je)) { const k = new Vector3(), box = new Box3(); for (const m of [...q.nah, ...q.mittel, ...q.fern]) box.expandByObject(m); box.getCenter(k); stufig.push({ mitte: k, stufen: [[150, q.nah.length ? q.nah : q.mittel], [700, q.mittel.length ? q.mittel : q.fern], [1e9, q.fern.length ? q.fern : q.mittel]] }); }
  }
  const schalen = !teile.station ? null : await pflicht(O + 'station/kugeln.json', () => json(O + 'station/kugeln.json'));
  for (const k of schalen ?? []) await versuch('kugeln.json ' + (k?.name ?? ''), () => welt.kugel({ name: 'Radom', mitte: k.mitte, radius: k.radius, dicke: k.dicke ?? .3, untenY: k.unten_y ?? k.untenY ?? -1e9, loecher: (k.loecher ?? []).map(l => ({ richtung: l.richtung, winkelGrad: l.winkel_grad ?? l.winkelGrad })), oeffnungen: k.oeffnungen ?? [], rand: k.rand_m ?? .06 }));
  const turm = !teile.station ? null : await pflicht(O + 'station/turm.glb', () => glbLaden(O + 'station/turm.glb'));
  if (turm) {
    sockelErgaenzen(turm, roh); await stationsStoff(turm); gebaeudeAnziehen(turm, stufen, stile, detail, dachCache); welt3d.add(turm);
    const t = { fern: [], mittel: [], nah: [] }; turm.traverse(m => { const n = m.isMesh && /turm_(fern|mittel|nah)/.exec(m.name + ' ' + (m.parent?.name ?? '')); if (n) t[n[1]].push(m); });
    const k = new Vector3(), box = new Box3(); for (const m of [...t.fern, ...t.mittel]) box.expandByObject(m); box.getCenter(k);
    stufig.push({ mitte: k, stufen: [[80, [...t.mittel, ...t.nah]], [400, t.mittel.length ? t.mittel : t.fern], [1e9, t.fern.length ? t.fern : t.mittel]] });
  }
  const turmFest = !teile.station ? null : await pflicht(O + 'station/turm_kollision.json', async () => pruefeListe(await json(O + 'station/turm_kollision.json')));
  for (const [p, u, o, name] of turmFest ?? []) welt.add(p, u, o, typeof name === 'string' ? name : 'Turm');
  // Decken, Podeste und Kuppelboden des Turms: flache Platten (höchstens 0,35 m dick, mindestens 2 m²) sind landbar; Wände, Stützen, Brüstungen und Stufen nicht
  for (const [p, u, o, name] of turmFest ?? []) if (o - u <= .35 && flaecheVon(p) >= 2) flaecheNeu(p, o, typeof name === 'string' ? name : 'Turm');
  const dach = !teile.station ? null : await pflicht(O + 'station/dach.glb', () => glbLaden(O + 'station/dach.glb'));
  if (dach) { await stationsStoff(dach); gebaeudeAnziehen(dach, stufen, stile, detail, dachCache); welt3d.add(dach); }
  const station = !teile.station ? null : await pflicht(O + 'station/station.json', () => json(O + 'station/station.json'));
  // Eigenes der Karte (EIGENES_BAUEN oben). ctx gibt die Werkzeuge des Kartenbaus weiter; LOD-Gruppen in stufig eintragen, Hindernisse in welt (add, kugel), landbare Flächen über flaecheNeu
  const eigenBau = EIGENES_BAUEN[b.id];
  const eigenes = eigenBau ? await pflicht(b.id + ' eigenes', () => eigenBau({ w4, bilder, b, O, szene, fern, welt, welt3d, stufen, stile, detail, dachCache, roh, hoehe, gel, flaecheNeu, stufig, fehlt, versuch, pflicht, atmen, aufraeumen, bilderDerKarte, licht, fernLicht, richtung, sonne, einstellungen, handy, param,
    hilfen: { glbLaden, json, holen, vorhanden, bildTextur, gebaeudeAnziehen, sockelErgaenzen, bodenMaterial, rectVon, kasten, imUmriss, naheUmriss, flaecheVon, veredeln, merke, U, da } })) : null;
  for (const g of stufig) for (const [, l] of g.stufen) for (const m of l) m.visible = false;
  await atmen();

  // Wald: Stämme und Kronen als Hindernis auf dem Gelände, keine Bäume im Wasser oder in Häusern
  const baeume = await versuch('baeume', () => waldBauen(w4, welt3d, b, (x, z, y) => !see(x, z) && !welt.hit(x, (y ?? roh(x, z)) + 2, z, .1), roh, fehlt));
  const eck = (x, z, r, n) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), z + r * Math.sin(i * 2 * Math.PI / n)]);
  waldBoden.uArt.value = kiefernBild(baeume, b.raster, bilderDerKarte);
  // Krone als Sechseck mit 0,45 × gezeichnetem Kronendurchmesser (Prüfung T6: mit 0,38 × D tauchte die Drohne sichtbar ins Laub, bevor sie aufprallte)
  // Bäume des Baumrings (9. Feld) stehen hinter dem Kartenrand: ohne Aufprall
  for (const t of baeume?.alle ?? []) { if (t[8]) continue; const [x, z, h, d, art, ansatz, g] = t, gezeichnet = (baeume.krone[art] ?? 0) * baeume.breite(t) || d; welt.add(eck(x, z, .25, 5), g - .5, g + Math.max(ansatz ?? h * .3, h * .5), 'Baumstamm'); welt.add(eck(x, z, gezeichnet * .45, 6), g + Math.max(1.5, ansatz ?? h * .38), g + h * .92, 'Baumkrone'); }

  // Fernsicht: Umland und hohe Bauten im Hauptdurchgang, Skyline und Fernsehturm im Hintergrund-Durchgang
  const fplan = await pflicht(O + 'fern/fern.json', () => json(O + 'fern/fern.json'));
  if (fplan?.dunst?.vorschlag_uDunst?.length === 3) U.dunst.value.set(...fplan.dunst.vorschlag_uDunst, 0);       // Dunst nach fern.json (Fernsehturm in 11,7 km als Umriss)
  const umland = await pflicht(O + 'fern/umland.glb', () => glbLaden(O + 'fern/umland.glb'));
  const fernBild = umland && await versuch('fern/umland', () => bildTextur(w4, O + 'fern/umland.jpg', { wrap: ClampToEdgeWrapping, aniso: 4 })), weitBild = umland && await versuch('fern/weit', () => bildTextur(w4, O + 'fern/weit.jpg', { wrap: ClampToEdgeWrapping, aniso: 2 }));
  const rechteckVon = n => fplan?.rechtecke?.[n] ? rectVon(fplan.rechtecke[n]) : rectVon({ x0: -4000, x1: 4000, z0: -4000, z1: 4000 });
  if (umland) {
    const stoff = bodenMaterial(fernBild ?? stufen.karte.tex, detail, rechteckVon('umland'), 150, null, b.raster, { bild: weitBild ?? fernBild ?? stufen.karte.tex, rect: rechteckVon('weit') }, null, felswand, bodenNah, b.wandfarbe, b.bodenFarbig);
    umland.traverse(m => { if (m.isMesh) { m.material = stoff; m.receiveShadow = true; m.castShadow = false; m.renderOrder = 21; } }); welt3d.add(umland);
  } else {
    // Ersatz ohne Loch am Rand: Ring vom Rasterrand (dessen Höhen) bis 6 km auf mittlerer Randhöhe, in einer ruhigen Wald- und Stadtfarbe (Beschreibung „umlandFarbe“, sRGB:
    // Paria Canyon in Sandfarbe)
    const R0 = b.raster, rand = [], S = 16; for (let x = R0.x0; x < R0.x1; x += S) rand.push([x, R0.z0]); for (let z = R0.z0; z < R0.z1; z += S) rand.push([R0.x1, z]); for (let x = R0.x1; x > R0.x0; x -= S) rand.push([x, R0.z1]); for (let z = R0.z1; z > R0.z0; z -= S) rand.push([R0.x0, z]);
    const mittel = rand.reduce((s, [x, z]) => s + roh(x, z), 0) / rand.length, p = [], ix = [];
    for (const [x, z] of rand) { const f = 6000 / Math.max(Math.abs(x), Math.abs(z)); p.push(x, roh(x, z) - .05, z, x * f, mittel - 2, z * f); }
    for (let i = 0, n = rand.length; i < n; i++) { const a = 2 * i, c = 2 * ((i + 1) % n); ix.push(a, a + 1, c, c, a + 1, c + 1); }
    const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setIndex(ix); g.computeVertexNormals();
    if (g.attributes.normal.getY(0) < 0) { g.setIndex(ix.map((v, i) => ix[i - i % 3 + 2 - i % 3])); g.computeVertexNormals(); }
    const farbe = new DataTexture(new Uint8Array([...(b.umlandFarbe ?? [70, 84, 58]), 255]), 1, 1, RGBAFormat); farbe.colorSpace = SRGBColorSpace; farbe.needsUpdate = true; bilderDerKarte.push(farbe);
    const stoff = bodenMaterial(farbe, detail, rectVon({ x0: -6000, x1: 6000, z0: -6000, z1: 6000 }), 150, null, b.raster, null, null, null, null, null, b.bodenFarbig); stoff.side = DoubleSide;
    const m = new Mesh(g, stoff); m.receiveShadow = true; m.renderOrder = 21; m.name = 'umland_ersatz'; welt3d.add(m);
  }
  const nah = await pflicht(O + 'fern/nah.glb', () => glbLaden(O + 'fern/nah.glb'));
  // Hohe Bauten und Stadtblöcke stehen 1,1 bis 6 km entfernt, weit außerhalb des Schattenbilds (höchstens 330 m): kein Schattenwurf, spart bis zu 138.000 Dreiecke im Schattendurchgang
  if (nah) { gebaeudeAnziehen(nah, stufen, stile, detail, dachCache); nah.traverse(m => { if (m.isMesh) m.castShadow = false; }); welt3d.add(nah); }
  const skyline = await pflicht(O + 'fern/skyline.glb', () => glbLaden(O + 'fern/skyline.glb'));
  // Ferner Boden bis 20 km (Material boden_fern, UV in Metern) bekommt das weite Luftbild, die Häuser ihre Farbe je Ecke
  const fernBoden = skyline && weitBild ? bodenMaterial(weitBild, detail, rechteckVon('weit'), 150, null, b.raster) : null;
  if (skyline) { skyline.traverse(m => { if (m.isMesh && fernBoden && /boden/.test(m.material.name)) { m.material.dispose(); m.material = fernBoden; m.castShadow = m.receiveShadow = false; return; } if (m.isMesh) { if (!m.material.userData.berlin) { m.material.vertexColors = !!m.geometry.attributes.color; veredeln(m.material, { name: 'skyline' }); m.material.userData.berlin = 1; } m.castShadow = m.receiveShadow = false; } }); fern.add(skyline); }
  // Fernsehturm wie in Berlin, an seiner echten Stelle (E 392081,1 / N 5820156,2)
  if (teile.fernsehturm) {
    const ft = fplan?.fernsehturm ?? { x: 11481.1, y: 4.4, z: -2406.2 }, turmBerlin = fernsehturm(bilder), hin = new Group(); hin.position.set(ft.x + 175.45, ft.y ?? 4.4, ft.z - 131.35); hin.add(turmBerlin); hin.updateMatrixWorld(true);
    gebaeudeAnziehen(hin, stufen, stile, detail, dachCache); hin.traverse(m => { m.castShadow = m.receiveShadow = false; }); fern.add(hin);
  }
  await atmen();

  // Startpunkte: Höhe aus dem Gelände bzw. vom Dach, innen aus station.json
  // station.json: startpunkte_innen {name: [x, y, z, azimut]}, y = Boden + 1,0 m. Die oberste Kuppel startet im Kuppelraum
  const innen = Object.entries(station?.startpunkte_innen ?? {}).map(([label, p]) => ({ label: /kuppel/.test(label) ? 'Oberste Kuppel' : label, x: p[0], y: p[1] - 1, z: p[2], kurs: p[3] })).filter(p => Number.isFinite(p.x) && Number.isFinite(p.y));
  startpunkteSetzen(b.index, welt, innen);

  szene.updateMatrixWorld(true); fern.updateMatrixWorld(true);
  const mass = new Aufloesung(), mitte = new Vector3(1e9, 0, 0), vor = new Vector3(), rechts = new Vector3(), hoch = new Vector3(), z = new Vector3(), werte = {}, fernKamera = new PerspectiveCamera(), H = b.hintergrund;
  let spanne = 0, letzteZeit = 0, warFlug = false, leinwandNeu = false;
  const karte = {
    neu: true, id: b.id, beschreibung: b, group: new Group(), terrain: welt, szene, fern, mass, gelaende: gel, baeume, starts: startliste(b.index), kugeln, station, eigenes, werkzeug: { Raycaster, Vector3, Mesh },
    geplant() {},
    schatten(e) { licht.castShadow = e.schattenNeu; return e.schattenNeu; },
    aufloesung(e) {
      const regler = Math.min(1, e.resolution / (handy ? 78 : 90)); mitte.x = 1e9;
      return Math.max(.6, Math.min(devicePixelRatio, Math.sqrt(3.05e6 / (innerWidth * innerHeight))) * regler * (param.has('fest') ? (+param.get('fest') || 100) / 100 : mass.stufe));
    },
    // Wie Berlin, aber über dem Gelände: Spanne nach Höhe über Grund, Ziel auf dem Boden vor der Kamera
    schattenNachfuehren(k, baeumeNeu) {
      if (!licht.castShadow) return;
      const h = Math.max(0, k.position.y - roh(k.position.x, k.position.z)), r = Math.min(330, Math.max(85, 62 + h * 1.15)), soll = Math.abs(r - spanne) > spanne * .16 ? r : spanne;
      k.getWorldDirection(vor); vor.y = 0; const l = vor.length(); l > .05 ? vor.multiplyScalar(soll * .42 * Math.min(1, l * 1.4) / l) : vor.set(0, 0, 0);
      z.set(k.position.x + vor.x, 0, k.position.z + vor.z); z.y = roh(z.x, z.z);
      if (soll === spanne && z.distanceTo(mitte) < spanne * .2 && !(baeumeNeu && h < 25 && z.distanceTo(mitte) > 8)) return;
      spanne = soll;
      const t = 2 * spanne / 2048; rechts.set(-richtung.z, 0, richtung.x).normalize(); hoch.crossVectors(richtung, rechts).normalize();
      const a = Math.round(z.dot(rechts) / t) * t, c2 = Math.round(z.dot(hoch) / t) * t, c = z.dot(richtung); mitte.copy(z);
      licht.target.position.set(0, 0, 0).addScaledVector(rechts, a).addScaledVector(hoch, c2).addScaledVector(richtung, c);
      licht.position.copy(licht.target.position).addScaledVector(richtung, 620);
      const s = licht.shadow, o = s.camera; o.left = o.bottom = -spanne; o.right = o.top = spanne; o.near = 60; o.far = 1180; o.updateProjectionMatrix();
      s.normalBias = t * 1.4; s.bias = -.00022; w4.shadowMap.needsUpdate = true; karte.schattenBilder = (karte.schattenBilder ?? 0) + 1;
    },
    zeichnen(r, k, fliegt) {
      const jetzt = performance.now();
      if (fliegt && warFlug && !param.has('fest') && mass.messen(jetzt - letzteZeit)) leinwandNeu = true;
      letzteZeit = jetzt; warFlug = fliegt;
      if (leinwandNeu) { leinwandNeu = false; r.setPixelRatio(karte.aufloesung(einstellungen)); }
      U.zeit.value = fliegt ? jetzt / 1000 % 3600 : 1;
      U.dunst.value.w = Math.exp(-Math.max(k.position.y, 0) / U.dunst.value.y); k.updateMatrixWorld();
      gel?.aktualisieren(k.position); eigenes?.nachfuehren?.(k.position, jetzt);
      for (const g of stufig) { const d = g.mitte.distanceTo(k.position); let gewaehlt = null; for (const [bis, l] of g.stufen) if (!gewaehlt && d < bis) gewaehlt = l; for (const [, l] of g.stufen) for (const m of l) m.visible = false; for (const m of gewaehlt ?? []) m.visible = true; }
      const bn = baeume?.nachfuehren(k.position); karte.schattenNachfuehren(k, bn);
      r.info.reset();
      fernKamera.copy(k, false); fernKamera.near = H.near; fernKamera.far = H.far; fernKamera.updateProjectionMatrix();
      r.render(fern, fernKamera);
      const auto = r.autoClear; r.autoClear = false; r.clearDepth(); r.render(szene, k); r.autoClear = auto;
      werte.aufrufe = r.info.render.calls; werte.dreiecke = r.info.render.triangles;
      takt.js += (performance.now() - jetzt - takt.js) * .05; k.getWorldDirection(protokoll.blick);
    },
    werte: r => ({ aufrufe: werte.aufrufe, dreiecke: werte.dreiecke, texturMB: Math.round(speicher.bytes / 1048576), gepackteTexturen: speicher.gepackt, texturen: r.info.memory.textures, geometrien: r.info.memory.geometries, programme: r.info.programs.length, bildzeitMs: takt.ms, fps: takt.fps, schattenBilder: karte.schattenBilder, stufe: mass.stufe, leinwand: [r.domElement.width, r.domElement.height], ladezeitMs: karte.ladezeit, platzhalter: [...fehlt, ...vermisst], fehltDateien: !Object.keys(inhalt ?? {}).length, karte: b.id, dateien: [...geholt] }),
    entsorgen() { kartenTeileFreigeben(reste, bilder); }
  };
  for (const n of (param.get('ohne') ?? '').split(',')) if (n) for (const sz of [szene, fern]) sz.traverse(m => { if (m.name.startsWith(n)) m.visible = false, m.layers.disableAll(); });
  // Einmal alles zeichnen, solange der Ladetext steht: Shader liegen dann bereit
  const kamera = new PerspectiveCamera(60, 2, 1, 30000); kamera.position.set(0, 400, 900); kamera.lookAt(0, 60, 0);
  const gekappt = [], null4 = new Matrix4(), tiefe = {};
  for (const sz of [szene, fern]) sz.traverse(m => { if (m.isInstancedMesh) { m.visible = true; m.count = 1; m.setMatrixAt(0, null4); } if (m.isMesh && !m.isBatchedMesh && m.frustumCulled) { m.frustumCulled = false; gekappt.push(m); }
    if (m.isMesh && !m.isBatchedMesh && m.castShadow && !m.material.alphaToCoverage && !m.customDepthMaterial) m.customDepthMaterial = tiefe[m.isInstancedMesh ? m.material.uuid : 'fest'] ??= new MeshDepthMaterial({ depthPacking: RGBADepthPacking }); });
  const sichtbar = []; for (const g of stufig) for (const [, l] of g.stufen) for (const m of l) { if (!m.visible) sichtbar.push(m); m.visible = true; }
  licht.position.copy(richtung).multiplyScalar(620); w4.shadowMap.enabled = true;
  await w4.compileAsync(szene, kamera); await w4.compileAsync(fern, kamera);
  for (const mit of [false, true]) { w4.shadowMap.needsUpdate = mit; w4.render(fern, kamera); w4.render(szene, kamera); }
  { const g = w4.getContext(); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, new Uint8Array(4)); }
  for (const m of sichtbar) m.visible = false;
  aufraeumen.push(() => { for (const m of Object.values(tiefe)) m.dispose(); });
  for (const m of gekappt) m.frustumCulled = true;
  baeume?.letzte.set(1e9, 0, 0);
  if ([...vermisst].some(n => /boden|fassaden/.test(n))) hinweis(w4.extensions.has('WEBGL_compressed_texture_astc') ? 'Einige Bilder der Karte fehlen. Bitte die App neu installieren.' : 'Dieser Rechner kann Luftbild und Fassaden der iPhone-Fassung nicht anzeigen. Zum Ansehen hier: npm run build:mac, dann npm run serve:mac.', 14000);
  karte.ladezeit = Math.round(performance.now() - t0);
  return karte;
}
