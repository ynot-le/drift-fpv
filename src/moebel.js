// Straßenmöbel der neuen Berlin-Karte: Ampel, BSR-Papierkorb, Fahrrad am Bügel, Poller, Sonnenschirm mit Tisch und Stühlen.
// Jede Form ist ein einziges Netz mit Eckpunktfarben (Vorderseite = +z, Fuß bei y = 0). Standorte aus daten/39_moebel.py.
import { BoxGeometry, Color, ConeGeometry, CylinderGeometry, Float32BufferAttribute, TorusGeometry, Vector3 } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const bau = teile => mergeGeometries(teile.map(([g, farbe]) => {
  const q = g.index ? g.toNonIndexed() : g, c = new Color(farbe), n = q.attributes.position.count, f = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) f.set([c.r, c.g, c.b], i * 3);
  q.deleteAttribute('uv'); q.setAttribute('color', new Float32BufferAttribute(f, 3)); return q;
}));
const kiste = (b, h, t, x, y, z) => new BoxGeometry(b, h, t).translate(x, y, z);
const rohr = (r, u, o, n = 8, x = 0, z = 0, r2 = r) => new CylinderGeometry(r2, r, o - u, n, 1).translate(x, (u + o) / 2, z);
const stab = (a, b, r, n = 5) => { const v = new Vector3(...a), w = new Vector3(...b), g = new CylinderGeometry(r, r, v.distanceTo(w), n, 1, true); g.rotateX(Math.PI / 2); g.lookAt(w.clone().sub(v)); return g.translate((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2); };

export function ampel() {
  const grau = 0x6d7372, dunkel = 0x1e2122, t = [[rohr(.07, 0, 3.75), grau], [rohr(.11, 0, .5), grau], [kiste(.30, .92, .20, 0, 3.12, .16), dunkel], [kiste(.44, 1.06, .02, 0, 3.12, .06), dunkel]];
  // Tageslicht: alle Lampen wirken matt. Blende über jeder Linse
  for (const [y, f] of [[3.41, 0x9c1a12], [3.12, 0x5f4310], [2.83, 0x14724a]]) t.push([new CylinderGeometry(.095, .095, .02, 12).rotateX(Math.PI / 2).translate(0, y, .265), f], [kiste(.23, .015, .13, 0, y + .115, .32), dunkel]);
  // Fußgängerampel quer dazu, darunter der gelbe Anforderungskasten
  t.push([kiste(.18, .52, .24, .17, 2.42, 0), dunkel], [new CylinderGeometry(.085, .085, .02, 10).rotateZ(Math.PI / 2).translate(.265, 2.54, 0), 0x9c1a12], [new CylinderGeometry(.085, .085, .02, 10).rotateZ(Math.PI / 2).translate(.265, 2.30, 0), 0x123f2c], [kiste(.09, .17, .10, .09, 1.08, 0), 0xd9a512]);
  return bau(t);
}
export function papierkorb() {
  const o = 0xe8611c;
  return bau([[new CylinderGeometry(.205, .165, .56, 10).scale(1, 1, .82).translate(0, .80, .06), o], [new CylinderGeometry(.215, .215, .06, 10).scale(1, 1, .82).translate(0, 1.16, .06), o], [new CylinderGeometry(.16, .16, .10, 8).scale(1, 1, .82).translate(0, 1.12, .06), 0x17181a], [kiste(.17, .13, .012, 0, .84, .222), 0xf2efe8]]);
}
export const poller = () => bau([[rohr(.055, 0, .86), 0x3a3e40], [rohr(.06, .86, .92, 8, 0, 0, .04), 0x3a3e40], [rohr(.0575, .68, .76), 0xdad8d0]]);
export function fahrrad() {
  const reifen = 0x17181a, t = [], weiss = 0xffffff, chrom = 0x8c9092;
  for (const z of [-.53, .53]) { t.push([new TorusGeometry(.325, .021, 4, 16).rotateY(Math.PI / 2).translate(0, .346, z), reifen], [new TorusGeometry(.295, .009, 3, 14).rotateY(Math.PI / 2).translate(0, .346, z), chrom], [stab([-.04, .346, z], [.04, .346, z], .02), chrom]); for (let i = 0; i < 3; i++) { const w = i * Math.PI / 3 + z; t.push([stab([0, .346 - Math.cos(w) * .29, z - Math.sin(w) * .29], [0, .346 + Math.cos(w) * .29, z + Math.sin(w) * .29], .004, 3), chrom]); } }
  const tret = [0, .29, -.06], sitz = [0, .79, -.22], oben = [0, .84, .34], unten = [0, .68, .39], hinten = [0, .346, -.53], vorn = [0, .346, .53];
  for (const [a, b, r] of [[tret, sitz, .017], [tret, unten, .02], [sitz, oben, .016], [hinten, tret, .012], [hinten, sitz, .011], [unten, oben, .02], [vorn, unten, .014]]) t.push([stab(a, b, r), weiss]);
  t.push([kiste(.13, .05, .25, 0, .95, -.26), 0x141516], [stab(sitz, [0, .94, -.25], .013), chrom], [stab(oben, [0, 1.0, .31], .013), chrom], [stab([-.28, 1.02, .24], [.28, 1.02, .24], .012), chrom], [stab([0, 1.0, .31], [0, 1.02, .24], .012), chrom], [kiste(.05, .04, .30, 0, .72, -.62), 0x2a2c2e]);
  for (const s of [-1, 1]) t.push([stab([s * .26, 1.02, .25], [s * .29, 1.015, .12], .016), 0x141516], [kiste(.09, .02, .06, s * .1, .29 + s * .12, -.06 + s * .1), 0x2a2c2e]);
  t.push([new TorusGeometry(.09, .008, 3, 12).rotateY(Math.PI / 2).translate(.035, .29, -.06), chrom], [stab([.16, 0, -.34], [.16, .78, -.34], .024), 0x9a9d9e], [stab([.16, 0, .34], [.16, .78, .34], .024), 0x9a9d9e], [stab([.16, .78, -.35], [.16, .78, .35], .024), 0x9a9d9e]);
  return bau(t);
}
export function sonnenschirm() {
  const holz = 0x6b5236, dunkel = 0x2c2e2f, tuch = 0xffffff, t = [[rohr(.028, 0, 2.72, 6), holz], [rohr(.28, 0, .09, 8), dunkel]];
  const dach = new ConeGeometry(1.72, .52, 8, 1, true).translate(0, 2.50, 0), innen = dach.toNonIndexed(), p = innen.attributes.position.array;
  for (let i = 0; i < p.length; i += 9) for (let k = 0; k < 3; k++) { const h = p[i + 3 + k]; p[i + 3 + k] = p[i + 6 + k]; p[i + 6 + k] = h; } innen.computeVertexNormals(); innen.translate(0, -.012, 0);
  t.push([dach, tuch], [innen, 0xb9b4a8], [new CylinderGeometry(1.72, 1.70, .13, 8, 1, true).translate(0, 2.18, 0), tuch]);
  t.push([new CylinderGeometry(.36, .36, .03, 12).translate(.62, .735, .1), 0x7c7a74], [rohr(.025, 0, .72, 5, .62, .1), dunkel], [rohr(.17, 0, .02, 8, .62, .1), dunkel]);
  for (const [x, z, w] of [[.02, .16, Math.PI / 2], [.98, .72, -2.5], [.78, -.62, -.25]]) {
    const teile = [kiste(.42, .035, .42, 0, .45, 0), kiste(.42, .40, .03, 0, .70, -.20)]; for (const [a, b] of [[-.18, -.18], [.18, -.18], [-.18, .18], [.18, .18]]) teile.push(kiste(.025, .44, .025, a, .22, b));
    for (const g of teile) t.push([g.rotateY(w).translate(x, 0, z), 0x57483a]);
  }
  return bau(t);
}
