import * as THREE from 'three'; import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'; import { HDRLoader } from 'three/addons/loaders/HDRLoader.js'; import { ladeBaeume } from './baeume.js';
(async () => {
  const p = new URLSearchParams(location.search), r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); r.setPixelRatio(1); r.setSize(innerWidth, innerHeight); document.body.append(r.domElement);
  r.toneMapping = THREE.AgXToneMapping; r.toneMappingExposure = 1.25; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  const s = new THREE.Scene(), h = await (await fetch('/assets/himmel/himmel.json')).json();
  const sky = await new THREE.TextureLoader().loadAsync('/assets/himmel/himmel.jpg'); sky.colorSpace = THREE.SRGBColorSpace; sky.mapping = THREE.EquirectangularReflectionMapping; s.background = sky;
  const env = await new HDRLoader().loadAsync('/assets/himmel/umgebung.hdr'); env.mapping = THREE.EquirectangularReflectionMapping; s.environment = env;
  let bt = null; try { const j = await fetch('/assets/boden/boden.json'); if (j.ok) bt = await j.json(); } catch { }
  const az = +(p.get('az') ?? bt?.sonne?.azimut ?? 150) * Math.PI / 180, ph0 = (h.sonne.u - .5) * 2 * Math.PI, ph = Math.atan2(-Math.cos(az), Math.sin(az)), el = (p.get('hdrhoehe') ? h.sonne.hoehe_grad : bt?.sonne?.hoehe ?? h.sonne.hoehe_grad) * Math.PI / 180;
  s.backgroundRotation.y = s.environmentRotation.y = ph0 - ph; const L = new THREE.Vector3(Math.cos(el) * Math.cos(ph), Math.sin(el), Math.cos(el) * Math.sin(ph));
  const c = new THREE.PerspectiveCamera(+(p.get('fov') || 60), innerWidth / innerHeight, .4, 5000); const v = (p.get('cam') || '0,6,30,0,6,0').split(',').map(Number); c.position.set(v[0], v[1], v[2]); c.lookAt(v[3], v[4], v[5]); c.updateMatrixWorld();
  const sun = new THREE.DirectionalLight(0xfff1dd, 3.4); sun.target.position.set(v[3], 0, v[5]); sun.position.copy(sun.target.position).addScaledVector(L, 150); sun.castShadow = true; Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 400 }); sun.shadow.mapSize.set(4096, 4096); sun.shadow.normalBias = .15; s.add(sun, sun.target);
  const g = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x77756f, roughness: 1 })); g.receiveShadow = true; g.position.y = -.02; s.add(g);
  if (bt) for (const [k, y] of [['fern', 0], ['mitte', .12], ['nah', .24]]) { const b = bt[k], t = await new THREE.TextureLoader().loadAsync('/assets/boden/' + b.datei); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; const m = new THREE.Mesh(new THREE.PlaneGeometry(b.x1 - b.x0, b.z1 - b.z0).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: t, roughness: 1 })); m.position.set((b.x0 + b.x1) / 2, y, (b.z0 + b.z1) / 2); m.receiveShadow = true; s.add(m); }
  const G = new GLTFLoader();
  if (p.get('haus')) { const q = await G.loadAsync('/assets/gebaeude/gebaeude.glb'); q.scene.traverse(o => { if (o.isMesh) { o.material = new THREE.MeshStandardMaterial({ color: 0xb5aea3, roughness: .9, vertexColors: !!o.geometry.attributes.color }); } }); s.add(q.scene); }
  if (p.get('reihe')) { // alle Arten x Stufen nebeneinander
    const b = await ladeBaeume({ basis: '/assets/', loader: G, nahM: 9999, maxNah: 99 }); const K = b.daten; s.add(b.gruppe); b.aktualisiere(c, 1);
    const M = new THREE.Matrix4(), H = 15; b.stufen.forEach((x, a) => x.forEach((m, st) => { M.makeScale(H, H, H).setPosition((a - 1) * 36 + (st - 1) * 12, 0, 0); m.setMatrixAt(0, M); m.setColorAt(0, new THREE.Color(1, 1, 1)); m.count = 1; m.visible = true; }));
    const q = b.fern.geometry; for (let a = 0; a < 3; a++) { q.attributes.iOrt.setXYZW(a, (a - 1) * 36 + 12, 0, 0, 0); q.attributes.iMass.setXYZW(a, H, 1, a, 1); } q.instanceCount = 3;
  } else if (p.get('objekte')) { const o = await G.loadAsync('/assets/objekte/objekte.glb'); let i = 0; o.scene.children.slice().forEach(m => { m.position.x = [-3.2, 0, 3, 5.5, 8][i++]; m.traverse(x => { x.castShadow = x.receiveShadow = true; }); s.add(m); });
  } else { const b = await ladeBaeume({ basis: '/assets/', loader: G, schatten: !bt || !!p.get('schatten') }); s.add(b.gruppe); const t = performance.now(); for (let i = 0; i < 20; i++) b.aktualisiere(c, 1); window.ms = (performance.now() - t) / 20; }
  r.info.autoReset = false; r.info.reset(); r.render(s, c); window.fertig = { calls: r.info.render.calls, tris: r.info.render.triangles, ms: window.ms };
})().catch(e => { window.fertig = { fehler: String(e.stack || e) }; });
