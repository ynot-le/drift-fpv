// App-Symbol DRIFT: Fernsehturmkugel, Flugstreifen (drei Bänder wie die Bildmarke) und FPV-Drohne
import * as T from 'three';
const V = (x, y, z) => new T.Vector3(x, y, z), farbe = c => new T.Color(c);
window.bild = async (o = {}) => {
  o = { px: 2048, roll: -13, streifen: 3, drohne: 1, grund: 'farbe', glanz: .6, ...o };
  const r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(o.px, o.px, false); r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.06; r.setClearColor(0, 0);
  const s = new T.Scene(), k = new T.PerspectiveCamera(27, 1, .1, 60);
  k.position.set(.1, o.ky ?? .5, o.kz ?? 10.9); k.up.set(Math.sin(o.roll * Math.PI / 180), Math.cos(o.roll * Math.PI / 180), 0); k.lookAt(o.mx ?? .22, o.my ?? -.34, 0);

  // Studio: Lichtflächen, die sich in den Stahlpyramiden spiegeln
  const st = new T.Scene(); st.background = farbe('#0a1c24');
  const flaeche = (c, i, b, h, p) => { const m = new T.Mesh(new T.PlaneGeometry(b, h), new T.MeshBasicMaterial({ color: farbe(c).multiplyScalar(i), side: 2 })); m.position.copy(p); m.lookAt(0, 0, 0); st.add(m) };
  flaeche('#ffffff', 9, 6, 5, V(-6, 6, 5)); flaeche('#bff4ff', 3.2, 3, 9, V(8, 2, 2)); flaeche('#65f8f2', 2.2, 10, 2.5, V(0, 1, -9)); flaeche('#ffffff', 2.2, 12, 4, V(0, 9, -2)); flaeche('#d9ff43', 3.2, 9, 2.2, V(1, -3.4, 5.5));
  const pm = new T.PMREMGenerator(r); s.environment = pm.fromScene(st, .012).texture;
  const licht = new T.DirectionalLight('#fff6e6', 2.6); licht.position.set(-4, 5, 5); s.add(licht);
  const gruen = new T.PointLight('#d9ff43', 5, 6); gruen.position.set(-.3, -1.9, 1.5); s.add(gruen);

  const turm = new T.Group(); s.add(turm);
  const stahl = new T.MeshStandardMaterial({ color: '#dfe7ea', metalness: 1, roughness: .3, flatShading: true });
  const beton = new T.MeshStandardMaterial({ color: '#b4c0c3', metalness: 0, roughness: .7, envMapIntensity: .55 });
  const dunkel = new T.MeshStandardMaterial({ color: '#0b151a', metalness: .6, roughness: .22 });
  const rot = new T.MeshStandardMaterial({ color: '#e2362b', roughness: .45 }), weiss = new T.MeshStandardMaterial({ color: '#f5f7f6', roughness: .45 });
  // Kugel aus Pyramiden
  const ku = (la, lo, R = 1) => V(R * Math.cos(la) * Math.cos(lo), R * Math.sin(la), R * Math.cos(la) * Math.sin(lo));
  const n = 44, z = 27, pos = [], band = [-.40, -.16];
  for (let i = 0; i < z; i++) {
    const a = -Math.PI / 2 + Math.PI * i / z, b = -Math.PI / 2 + Math.PI * (i + 1) / z, mi = (a + b) / 2;
    if (mi > band[0] - .03 && mi < band[1] + .03) continue;
    for (let j = 0; j < n; j++) {
      const u = 2 * Math.PI * (j + (i % 2) / 2) / n, w = u + 2 * Math.PI / n, e = [ku(a, u), ku(a, w), ku(b, w), ku(b, u)], sp = ku(mi, (u + w) / 2, o.spitz ?? 1.010);
      for (let q = 0; q < 4; q++) for (const p of [e[(q + 1) % 4], e[q], sp]) pos.push(p.x, p.y, p.z);
    }
  }
  const kg = new T.BufferGeometry(); kg.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); kg.computeVertexNormals(); turm.add(new T.Mesh(kg, stahl));
  turm.add(new T.Mesh(new T.SphereGeometry(.972, 96, 64), dunkel));
  for (const la of [band[0] - .035, (band[0] + band[1]) / 2, band[1] + .035]) { const m = new T.Mesh(new T.TorusGeometry(Math.cos(la) * 1.012, .019, 12, 160), weiss); m.rotation.x = Math.PI / 2; m.position.y = Math.sin(la) * 1.012; turm.add(m) }
  let saat = 7; const zufall = () => (saat = saat * 16807 % 2147483647) / 2147483647;
  for (const [la, an] of [[band[0] + .062, 72], [band[1] - .062, 72]]) for (let j = 0; j < an; j++) { if (zufall() < .22) continue; const u = 2 * Math.PI * j / an, f = new T.Mesh(new T.PlaneGeometry(.058, .05), new T.MeshBasicMaterial({ color: farbe('#ffd58a').multiplyScalar(.55 + .75 * zufall()) })); f.position.copy(ku(la, u, .985)); f.lookAt(f.position.clone().multiplyScalar(2)); turm.add(f) }
  const zyl = (ro, ru, y0, y1, m) => { const g = new T.Mesh(new T.CylinderGeometry(ro, ru, y1 - y0, 64), m); g.position.y = (y0 + y1) / 2; turm.add(g) };
  zyl(.27, .50, -9, -.93, beton); zyl(.36, .29, -1.06, -.9, beton);
  zyl(.40, .46, .86, 1.04, beton); zyl(.30, .30, 1, 1.86, weiss); for (let i = 0; i < 4; i++) zyl(.415, .415, 1.10 + i * .2, 1.15 + i * .2, dunkel);
  zyl(.22, .30, 1.84, 1.94, weiss); for (let i = 0; i < 9; i++) zyl(.155 - i * .011, .166 - i * .011, 1.92 + i * .34, 2.26 + i * .34, i % 2 ? weiss : rot);

  // Flugbahn: hinter der Kugel los, links herum, vorn nach rechts auf die Kamera zu
  const bahn = t => { const w = T.MathUtils.lerp(-1.15, o.ende ?? -5.27, t), R = 1.40 + .62 * t ** 1.8; return V(R * Math.cos(w), .66 - 1.62 * t ** 1.25, R * Math.sin(w)) };
  const tang = t => bahn(Math.min(1, t + .002)).sub(bahn(Math.max(0, t - .002))).normalize();
  const leucht = new T.Group(); s.add(leucht);
  const teile = o.streifen === 3 ? [[-1, -.32, 0], [-.12, .42, .07], [.62, 1, .19]] : [[-1, 1, 0]];
  for (const [l0, l1, ab] of teile) {
    const p = [], c = [], ix = [], N = 260, v = V(0, 0, 0), c0 = farbe('#8fd321'), c1 = farbe('#d9ff43'), c2 = farbe('#f2ffb4'), f = farbe();
    for (let i = 0; i <= N; i++) {
      const t = ab + (1.0 - ab) * i / N, g = bahn(t), ta = tang(t), au = V(g.x, 0, g.z).normalize(), quer = au.clone().multiplyScalar(o.neig ?? .3).add(V(0, -.95, 0)); quer.addScaledVector(ta, -quer.dot(ta)).normalize();
      const breite = (o.breite ?? .22) * T.MathUtils.smoothstep(t, ab - .02, .62) ** .8 * (1 - .25 * T.MathUtils.smoothstep(t, .82, 1));
      for (const l of [l0, l1]) { v.copy(g).addScaledVector(quer, l * breite); p.push(v.x, v.y, v.z) }
      f.copy(c0).lerp(c1, Math.min(1, t * 1.7)).lerp(c2, T.MathUtils.smoothstep(t, .8, 1) * .25); for (let q = 0; q < 2; q++) c.push(f.r, f.g, f.b);
      if (i < N) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p, 3)); g.setAttribute('color', new T.Float32BufferAttribute(c, 3)); g.setIndex(ix);
    const band3 = new T.Mesh(g, new T.MeshBasicMaterial({ vertexColors: true, side: 2, toneMapped: false })); band3.renderOrder = 10; leucht.add(band3);
  }
  // Drohne am Kopf der Bahn
  if (o.drohne) {
    const d = new T.Group(), hell = new T.MeshStandardMaterial({ color: '#f6f8f7', roughness: .34, metalness: .05 }), carbon = new T.MeshStandardMaterial({ color: '#10181c', roughness: .35, metalness: .5 });
    const mesh = (g, m, x = 0, y = 0, zz = 0) => { const q = new T.Mesh(g, m); q.position.set(x, y, zz); d.add(q); return q };
    const form = new T.Shape(); form.moveTo(-.2, -.5); form.lineTo(.2, -.5); form.lineTo(.27, -.2); form.lineTo(.22, .46); form.lineTo(-.22, .46); form.lineTo(-.27, -.2); form.closePath();
    const ko = new T.ExtrudeGeometry(form, { depth: .2, bevelEnabled: true, bevelSize: .05, bevelThickness: .06, bevelSegments: 5 }); ko.rotateX(Math.PI / 2); mesh(ko, hell, 0, .2, 0);
    mesh(new T.SphereGeometry(.15, 32, 24), carbon, 0, .12, -.55); mesh(new T.SphereGeometry(.09, 32, 24), new T.MeshBasicMaterial({ color: '#65f8f2' }), 0, .14, -.64);
    mesh(new T.BoxGeometry(.28, .17, .62), carbon, 0, .34, .02); mesh(new T.BoxGeometry(.3, .19, .1), new T.MeshBasicMaterial({ color: '#d9ff43', toneMapped: false }), 0, .34, .05);
    for (const [x, q] of [[-.82, -.66], [.82, -.66], [-.82, .66], [.82, .66]]) {
      const L = Math.hypot(x, q), arm = mesh(new T.BoxGeometry(.2, .1, L), hell, x / 2, .04, q / 2); arm.rotation.y = Math.atan2(x, q);
      mesh(new T.CylinderGeometry(.13, .13, .22, 32), hell, x, .13, q);
      mesh(new T.CylinderGeometry(.56, .56, .012, 72), new T.MeshBasicMaterial({ color: '#d9ff43', transparent: true, opacity: .42, depthWrite: false, toneMapped: false }), x, .27, q);
      const ring = mesh(new T.TorusGeometry(.56, .042, 12, 96), new T.MeshBasicMaterial({ color: '#e6ff6e', toneMapped: false }), x, .27, q); ring.rotation.x = Math.PI / 2;
    }
    const kopf = bahn(1), ta = tang(1), innen = V(-kopf.x, 0, -kopf.z).normalize(), hoch = V(0, 1, 0).multiplyScalar(.62).addScaledVector(innen, .5).add(V(0, 0, o.kipp ?? 1.8)).normalize();
    d.position.copy(kopf).addScaledVector(ta, .34); d.up.copy(hoch); const ziel = d.position.clone().sub(ta); d.lookAt(ziel); d.scale.setScalar(o.dgr ?? .58); s.add(d); d.name = 'drohne';
  }
  r.render(s, k);
  const c = document.createElement('canvas'); c.width = c.height = o.px; const x = c.getContext('2d'), P = o.px;
  if (o.grund === 'farbe') {
    const g = x.createLinearGradient(0, 0, P * .5, P); g.addColorStop(0, '#1f7482'); g.addColorStop(.46, '#0e3440'); g.addColorStop(1, '#050d12'); x.fillStyle = g; x.fillRect(0, 0, P, P);
    const h = x.createRadialGradient(P * .5, P * .4, 0, P * .5, P * .4, P * .62); h.addColorStop(0, 'rgba(101,248,242,.34)'); h.addColorStop(.55, 'rgba(60,170,180,.10)'); h.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = h; x.fillRect(0, 0, P, P);
  } else if (o.grund === 'abend') {
    x.save(); x.translate(P / 2, P / 2); x.rotate(-o.roll * Math.PI / 180 * -1); x.translate(-P / 2, -P / 2);
    const g = x.createLinearGradient(0, -P * .15, 0, P * 1.05); for (const [a, c] of [[0, '#07202a'], [.38, '#125b69'], [.66, '#3fb9bb'], [.80, '#b5f3d4'], [.86, '#f3ffc0']]) g.addColorStop(a, c); x.fillStyle = g; x.fillRect(-P, -P, 3 * P, 3 * P); x.restore();
  } else if (o.grund === 'dunkel') {
    const g = x.createLinearGradient(0, 0, P * .5, P); g.addColorStop(0, '#0d3640'); g.addColorStop(.5, '#06171d'); g.addColorStop(1, '#010405'); x.fillStyle = g; x.fillRect(0, 0, P, P);
  } else if (o.grund !== 'leer') { x.fillStyle = o.grund; x.fillRect(0, 0, P, P) }
  x.drawImage(r.domElement, 0, 0);
  // Leuchten nur vom Streifen, von Turm und Drohne richtig verdeckt
  if (o.glanz) {
    const decke = new T.MeshBasicMaterial({ colorWrite: false }); s.traverse(m => { if (m.isMesh && m.parent !== leucht) { m.visible = !m.material.transparent; m.material = decke } }); r.setClearColor(0, 0); r.render(s, k);
    x.globalCompositeOperation = 'lighter'; for (const [b, a] of [[P * .010, .55], [P * .05, .8]]) { x.filter = `blur(${b}px)`; x.globalAlpha = o.glanz * a; x.drawImage(r.domElement, 0, 0) }
    x.filter = 'none'; x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.drawImage(r.domElement, 0, 0);
  }
  const e = document.createElement('canvas'); e.width = e.height = 1024; const y = e.getContext('2d'); y.imageSmoothingQuality = 'high'; if (o.grau) y.filter = 'grayscale(1) contrast(1.12)'; y.drawImage(c, 0, 0, 1024, 1024); r.dispose(); r.forceContextLoss();
  return e.toDataURL('image/png');
};
