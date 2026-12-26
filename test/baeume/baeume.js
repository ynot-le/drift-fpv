// Baeume fuer DRIFT FPV: drei Stufen (nah / mittel / Fernbild), instanziert.
// const b = await ladeBaeume({ basis:'assets/', loader: gltfLoader }); scene.add(b.gruppe); je Bild: b.aktualisiere(camera, zeitSek)
import { BufferAttribute, BufferGeometry, Color, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, LinearMipmapLinearFilter, Matrix4, Mesh, MeshStandardMaterial, NoColorSpace, Sphere, SRGBColorSpace, TextureLoader, Vector3, DoubleSide, FrontSide, Frustum, DynamicDrawUsage } from 'three';

const DURCHLICHT = /* glsl */`
#if NUM_DIR_LIGHTS > 0
  { // Gegenlicht scheint durch das Laub
    vec3 L = directionalLights[0].direction;
    float g = pow( saturate( dot( -geometryViewDir, L ) ), 3.0 ) * 0.35 + 0.10 * saturate( -dot( normal, L ) * 0.5 + 0.5 );
    reflectedLight.directDiffuse += laub * g * directionalLights[0].color * diffuseColor.rgb * vec3( 1.15, 1.2, 0.55 ) * RECIPROCAL_PI;
  }
#endif`;

/** Material aus baeume.glb anpassen: Kugelnormalen auf Rueckseiten nicht umdrehen, Alpha in der Ferne stabil, Durchlicht, Wind. */
export function laubMaterial(m, uniforms = { uZeit: { value: 0 } }) {
  m.side = DoubleSide; m.alphaTest = 0.42; m.transparent = false; m.metalness = 0; m.roughness = 0.85; m.envMapIntensity = m.envMapIntensity ?? 1;
  m.onBeforeCompile = s => {
    s.uniforms.uZeit = uniforms.uZeit;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uZeit;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        #ifdef USE_INSTANCING
        { float ph = instanceMatrix[3].x * .13 + instanceMatrix[3].z * .17; float k = position.y * position.y * .006;
          transformed.x += k * ( sin( uZeit * 1.3 + ph ) + .4 * sin( uZeit * 3.7 + ph * 2. + position.y * 9. ) ); transformed.z += k * cos( uZeit * 1.1 + ph * 1.7 ); }
        #endif`);
    s.fragmentShader = s.fragmentShader
      .replace('#include <map_fragment>', `#include <map_fragment>
        float laub = step( vMapUv.x, .6249 );
        { vec2 t = vMapUv * 2048.; float l = .5 * log2( max( dot( dFdx( t ), dFdx( t ) ), dot( dFdy( t ), dFdy( t ) ) ) ); diffuseColor.a *= 1. + max( 0., l ) * .13;
          // Karten, die man von der Kante sieht, ausblenden
          vec3 fn = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) ); diffuseColor.a *= mix( 1., smoothstep( .10, .40, abs( dot( fn, normalize( vViewPosition ) ) ) ), laub ); }`)
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize( vNormal ); nonPerturbedNormal = normal;')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor *= .3;')
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>' + DURCHLICHT);
  };
  m.customProgramCacheKey = () => 'laub1'; m.needsUpdate = true; return m;
}

/** Fernbild: Karte dreht sich zur Kamera, waehlt Ansicht nach Hoehenwinkel und Drehung. Attribute iOrt (x,y,z,gier) und iMass (hoehe, kronenfaktor, art, ton). */
export function impostorMaterial(farbe, normale, d) {
  const m = new MeshStandardMaterial({ map: farbe, roughness: .85, metalness: 0, alphaTest: .42, side: FrontSide });
  const I = d.impostor, E = I.elevationen_grad.map(x => x * Math.PI / 180);
  m.onBeforeCompile = s => {
    s.uniforms.uNormale = { value: normale };
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
      attribute vec4 iOrt; attribute vec4 iMass; varying vec2 vI; varying vec3 vR; varying vec3 vU; varying vec3 vF; varying float vTon;`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = vec3( 0., 0., 1. );')
      .replace('#include <begin_vertex>', `
        vec3 mitte = iOrt.xyz + vec3( 0., iMass.x * ${I.mitte_y.toFixed(2)}, 0. ); vec3 f = normalize( cameraPosition - mitte );
        vec3 r = cross( vec3( 0., 1., 0. ), f ); float rl = length( r ); r = rl > 1e-3 ? r / rl : vec3( 1., 0., 0. ); vec3 u = cross( f, r );
        float el = asin( clamp( f.y, -1., 1. ) ); float e = el < ${((E[0] + E[1]) / 2).toFixed(4)} ? 0. : el < ${((E[1] + E[2]) / 2).toFixed(4)} ? 1. : el < ${((E[2] + E[3]) / 2).toFixed(4)} ? 2. : 3.;
        float a = mod( floor( ( atan( f.x, f.z ) - iOrt.w ) / 1.5707963 + .5 ), 4. ); float idx = iMass.z * 16. + e * 4. + a;
        float ce = cos( el ), se = sin( el ); float b = iMass.x * iMass.y; float ho = sqrt( ce * ce * iMass.x * iMass.x + se * se * b * b );
        vec3 transformed = mitte + ( r * position.x * b + u * position.y * ho ) * ${I.rahmen_m.toFixed(3)};
        vI = ( vec2( mod( idx, 8. ), floor( idx / 8. ) ) + vec2( position.x + .5, .5 - position.y ) * .992 + .004 ) / vec2( 8., 6. );
        vR = mat3( viewMatrix ) * r; vU = mat3( viewMatrix ) * u; vF = mat3( viewMatrix ) * f; vTon = iMass.w;`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D uNormale; varying vec2 vI; varying vec3 vR; varying vec3 vU; varying vec3 vF; varying float vTon;')
      .replace('#include <map_fragment>', `diffuseColor = texture2D( map, vI ); diffuseColor.rgb *= vTon; float laub = smoothstep( .0, .03, diffuseColor.g - diffuseColor.r );
        { vec2 t = vI * vec2( 2048., 1536. ); float l = .5 * log2( max( dot( dFdx( t ), dFdx( t ) ), dot( dFdy( t ), dFdy( t ) ) ) ); diffuseColor.a *= 1. + max( 0., l ) * .12; }`)
      .replace('#include <normal_fragment_begin>', 'vec3 nm = texture2D( uNormale, vI ).xyz * 2. - 1.; vec3 normal = normalize( nm.x * vR + nm.y * vU + nm.z * vF ); vec3 nonPerturbedNormal = normal;')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor *= .3;')
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>' + DURCHLICHT);
  };
  m.customProgramCacheKey = () => 'fernbaum1'; return m;
}

export async function ladeBaeume({ basis = 'assets/', loader, nahM = 55, mittelM = 190, maxNah = 24, maxMittel = 130, schatten = true, anisotropie = 4, kante = false } = {}) {
  const T = new TextureLoader(), lade = u => new Promise((ok, no) => T.load(u, ok, undefined, no));
  const d = await (await fetch(basis + 'baeume/baeume.json')).json();
  const [g, farbe, normale] = await Promise.all([loader.loadAsync(basis + 'baeume/baeume.glb'), lade(basis + 'baeume/' + d.impostor.datei), lade(basis + 'baeume/' + d.impostor.normal)]);
  farbe.colorSpace = SRGBColorSpace; normale.colorSpace = NoColorSpace;
  for (const t of [farbe, normale]) { t.flipY = false; t.minFilter = LinearMipmapLinearFilter; t.anisotropy = anisotropie; t.needsUpdate = true; }
  const gruppe = new Group(); gruppe.name = 'baeume'; const uniforms = { uZeit: { value: 0 } };
  let mat; const netz = {}; g.scene.traverse(o => { if (o.isMesh) { netz[o.name] = o; mat ??= laubMaterial(o.material, uniforms); } });
  if (mat.map) mat.map.anisotropy = anisotropie; mat.alphaToCoverage = kante;
  const N = d.instanzen.length, ton = i => { const h = Math.sin(i * 127.1) * 43758.5453; return h - Math.floor(h); };
  const stufen = d.arten.map(a => ['nah', 'mittel'].map(s => { const n = s === 'nah' ? maxNah : maxMittel, m = new InstancedMesh(netz[`${a}_${s}`].geometry, mat, n); m.name = `${a}_${s}`; m.count = 0; m.frustumCulled = false; m.castShadow = schatten; m.receiveShadow = true; m.instanceMatrix.setUsage(DynamicDrawUsage); m.setColorAt(0, new Color(1, 1, 1)); gruppe.add(m); return m; }));
  const q = new InstancedBufferGeometry(); q.setAttribute('position', new BufferAttribute(new Float32Array([-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0]), 3)); q.setAttribute('uv', new BufferAttribute(new Float32Array(8), 2)); q.setIndex([0, 1, 2, 0, 2, 3]);
  const ort = new InstancedBufferAttribute(new Float32Array(N * 4), 4), mass = new InstancedBufferAttribute(new Float32Array(N * 4), 4); ort.setUsage(DynamicDrawUsage); mass.setUsage(DynamicDrawUsage); q.setAttribute('iOrt', ort); q.setAttribute('iMass', mass); q.instanceCount = 0;
  const fern = new Mesh(q, impostorMaterial(farbe, normale, d)); fern.material.alphaToCoverage = kante; fern.frustumCulled = false; fern.name = 'baeume_fern'; gruppe.add(fern);
  const kr = d.arten.map(a => d.modell[a].krone), M = new Matrix4(), P = new Matrix4(), F = new Frustum(), S = new Sphere(new Vector3(), 1), C = new Color(), kam = new Vector3();
  const B = d.instanzen.map(([x, z, h, k, a], i) => ({ x, z, h, b: k / kr[a], a, w: ton(i) * Math.PI * 2, t: .86 + .26 * ton(i + .5) }));
  function aktualisiere(camera, zeit = 0) {
    uniforms.uZeit.value = zeit; camera.getWorldPosition(kam); P.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse); F.setFromProjectionMatrix(P);
    const n = stufen.map(() => [0, 0]); let f = 0; const nah2 = nahM * nahM, mi2 = mittelM * mittelM;
    for (let i = 0; i < N; i++) {
      const b = B[i], dx = b.x - kam.x, dy = b.h * .5 - kam.y, dz = b.z - kam.z, e = dx * dx + dy * dy + dz * dz;
      S.center.set(b.x, b.h * .5, b.z); S.radius = Math.max(b.h, b.b) * .75 + (e < nah2 ? 12 : 0); if (!F.intersectsSphere(S)) continue;
      // kleine Baeume frueher vereinfachen
      const s = e * Math.max(1, 144 / (b.h * b.h)); const st = s < nah2 && n[b.a][0] < maxNah ? 0 : s < mi2 && n[b.a][1] < maxMittel ? 1 : 2;
      if (st < 2) { const m = stufen[b.a][st], j = n[b.a][st]++, c = Math.cos(b.w) * b.b, si = Math.sin(b.w) * b.b; M.set(c, 0, si, b.x, 0, b.h, 0, 0, -si, 0, c, b.z, 0, 0, 0, 1); m.setMatrixAt(j, M); m.setColorAt(j, C.setScalar(b.t)); }
      else { const o = f * 4; ort.array[o] = b.x; ort.array[o + 1] = 0; ort.array[o + 2] = b.z; ort.array[o + 3] = b.w; mass.array[o] = b.h; mass.array[o + 1] = b.b / b.h; mass.array[o + 2] = b.a; mass.array[o + 3] = b.t; f++; }
    }
    stufen.forEach((p, a) => p.forEach((m, s) => { m.count = n[a][s]; m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; }));
    q.instanceCount = f; ort.clearUpdateRanges(); mass.clearUpdateRanges(); ort.addUpdateRange(0, f * 4); mass.addUpdateRange(0, f * 4); ort.needsUpdate = mass.needsUpdate = true;
  }
  return { gruppe, aktualisiere, stufen, fern, daten: d };
}
