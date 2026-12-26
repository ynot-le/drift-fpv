// Was sich auf der neuen Berlin-Karte bewegt: Passanten, fließender Verkehr, S-Bahn und Straßenbahn.
// Passanten laufen ganz auf der Grafikkarte, Wagen und Züge brauchen je Bild nur wenige Zahlen. Das Schattenbild der Sonne wird
// nur nachgeführt, wenn die Kamera wandert; alles Bewegte trägt seinen Schatten deshalb selbst, als flache Fläche am Boden.
import {
  BufferAttribute, BufferGeometry, Color, DoubleSide, DynamicDrawUsage, Float32BufferAttribute, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial,
  PlaneGeometry, ShaderMaterial, Vector3, Vector4
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// ---------------------------------------------------------------- Passanten

// Teile einer Figur: 0 Oberteil, 1 Hose, 2 Haut, 3 Haar, 4 Schuhe, 5 Rucksack, 6 Rock oder Mantel, 7 langes Haar. Zweiter Wert: 0 Rumpf, ±1 Bein, ±2 Arm
// grob: Fassung für weiter weg, knapp ein Drittel der Dreiecke
function menschForm(grob = false) {
  const p = [], t = [], ix = [];
  const rohr = (ringe, n, teil, glied = 0, deckel = 3) => {
    if (grob) { if (teil === 2 && glied) return; n = teil === 5 || teil > 5 ? 4 : 5; if (ringe.length > 3) ringe = ringe.filter((_, i) => i % 2 === 0 || i === ringe.length - 1); deckel &= teil === 3 || teil === 0 && !glied ? 2 : 0; }                         // ringe: [x, y, z, rx, rz] von unten nach oben
    const o = p.length / 3;
    for (const [x, y, z, a, b] of ringe) for (let i = 0; i < n; i++) { const w = (i + .5) / n * 2 * Math.PI; p.push(x + a * Math.sin(w), y, z + b * Math.cos(w)); t.push(teil, glied); }
    for (let j = 1; j < ringe.length; j++) for (let i = 0; i < n; i++) { const a = o + (j - 1) * n + i, b = o + (j - 1) * n + (i + 1) % n; ix.push(a, b, b + n, a, b + n, a + n); }
    for (const [an, j, um] of [[deckel & 1, 0, 1], [deckel & 2, ringe.length - 1, 0]]) if (an) for (let i = 1; i < n - 1; i++) { const a = o + j * n; um ? ix.push(a, a + i + 1, a + i) : ix.push(a, a + i, a + i + 1); }
  };
  for (const s of [-1, 1]) {
    rohr([[s * .085, .05, -.015, .042, .05], [s * .088, .30, -.02, .056, .064], [s * .09, .50, 0, .058, .062], [s * .092, .72, .008, .078, .084], [s * .088, .92, 0, .088, .10]], 7, 1, s, 0);
    rohr([[s * .088, .0, .045, .045, .125], [s * .088, .055, .04, .044, .12], [s * .088, .10, -.005, .04, .058]], 7, 4, s, 3);
    rohr([[s * .268, .80, .035, .028, .034], [s * .262, .87, .025, .033, .042], [s * .25, .95, .012, .027, .03]], 5, 2, s * 2, 1);
    rohr([[s * .252, .94, .012, .035, .036], [s * .238, 1.15, -.01, .044, .047], [s * .215, 1.33, -.005, .054, .058], [s * .175, 1.455, 0, .05, .055]], 6, 0, s * 2, 2);
  }
  rohr([[0, .84, 0, .10, .085], [0, .90, 0, .165, .118], [0, 1.02, .004, .150, .108]], 9, 1, 0, 1);
  rohr([[0, .95, .002, .163, .118], [0, 1.10, .006, .150, .106], [0, 1.28, .008, .182, .122], [0, 1.40, 0, .188, .110], [0, 1.47, -.006, .120, .085], [0, 1.50, -.01, .062, .058]], 10, 0, 0, 2);
  rohr([[0, 1.47, -.008, .054, .054], [0, 1.56, .004, .052, .054]], 7, 2, 0, 0);
  rohr([[0, 1.535, .012, .040, .050], [0, 1.575, .010, .066, .080], [0, 1.635, .006, .076, .094], [0, 1.70, .0, .074, .092], [0, 1.748, -.006, .045, .058]], 8, 2);
  rohr([[0, 1.60, -.034, .070, .072], [0, 1.67, -.018, .083, .092], [0, 1.725, -.008, .078, .096], [0, 1.772, -.012, .036, .05]], 8, 3);
  rohr([[0, 1.02, -.175, .125, .05], [0, 1.10, -.195, .15, .085], [0, 1.30, -.19, .145, .08], [0, 1.42, -.155, .10, .045]], 6, 5);
  rohr([[0, .50, 0, .215, .185], [0, .74, 0, .20, .165], [0, .98, 0, .172, .128]], 9, 6, 0, 0);
  rohr([[0, 1.36, -.095, .075, .035], [0, 1.50, -.085, .088, .058], [0, 1.64, -.045, .086, .078]], 7, 7, 0, 1);
  const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3)); g.setAttribute('teil', new Float32BufferAttribute(t, 2)); g.setIndex(ix); g.computeVertexNormals(); return g;
}
// Dieselbe Figur als Standbild: Beine und Arme am Rechner gebeugt, ohne Rucksack. Höhe 1, Standfläche oder Sitzfläche bei y = 0
export function statue({ sitzt = false, rechts = .2, links = .2, kleid = false } = {}) {
  const g = menschForm().toNonIndexed(), p = g.attributes.position.array, t = g.attributes.teil.array, aus = [];
  const beugen = (i, y, w) => { const a = p[i + 1] - y, b = p[i + 2], c = Math.cos(w), s = Math.sin(w); p[i + 1] = y + a * c + b * s; p[i + 2] = b * c - a * s; };
  const weich = (a, b, x) => { const u = Math.max(0, Math.min(1, (x - a) / (b - a))); return u * u * (3 - 2 * u); };
  for (let i = 0, k = 0; i < p.length; i += 3, k += 2) {
    const glied = t[k + 1]; if (Math.abs(glied) === 1 && sitzt) { const y = p[i + 1]; beugen(i, .49, -1.45 * weich(.56, .44, y)); beugen(i, .90, 1.45 * weich(.97, .80, y)); }
    if (Math.abs(glied) === 2) { const y = p[i + 1]; beugen(i, 1.16, .5 * weich(1.2, 1.08, y)); beugen(i, 1.42, glied > 0 ? links : rechts); }
  }
  for (let i = 0; i < p.length; i += 9) { const teil = t[i / 3 * 2]; if (teil === 5 || teil === 6 && (!kleid || sitzt) || teil === 7 && !kleid) continue; for (let j = 0; j < 9; j += 3) aus.push(p[i + j] / 1.76, (p[i + j + 1] - (sitzt ? .82 : 0)) / 1.76, p[i + j + 2] / 1.76); }
  const q = new BufferGeometry(); q.setAttribute('position', new Float32BufferAttribute(aus, 3)); return q;
}
// Weg und Schritt eines Passanten. iOrt: x, z, Richtung, Strecke (0 = steht), iArt: Würfel, Schattengrenze, Seite, Größe
const GANG = `
attribute vec4 iOrt, iArt; uniform vec3 uSonne;
float wuerfel(float n){ return fract(iArt.x*n+iArt.x*iArt.x*17.31); }
float gang, schritt, weg, blick;
void gehen(){
  gang=step(.5,iOrt.w); float v=1.05+.5*wuerfel(7.3), l=max(iOrt.w,.01), m=mod(uZeit*v+iArt.x*397.,2.*l), hin=step(m,l);
  weg=gang*(mix(2.*l-m,m,hin)-.5*l); blick=iOrt.z+(1.-hin)*gang*3.14159; schritt=uZeit*v*4.4+iArt.x*91.;
}
vec2 stelle(){ return iOrt.xy+vec2(sin(iOrt.z),cos(iOrt.z))*weg; }`;
const FARBEN = {
  OBEN: [0x1b1d22, 0x23314a, 0x8f9499, 0xd9d6cf, 0x6b2f2b, 0x3d4a3a, 0x2f2f33, 0x9a8463, 0x4f6f93, 0xb8452f, 0x15171a, 0x6a6f78], HOSE: [0x1a1c21, 0x27354c, 0x2c2c2e, 0x4b5a70, 0x7d7362, 0x14161a],
  HAAR: [0x1d1612, 0x3a281b, 0x5b4229, 0x8c6d45, 0x121011, 0x8d8a86], HAUT: [0xd9a98c, 0xc08c6b, 0x8a5c41, 0xe0b59c], SCHUH: [0x17171a, 0xcfcdc8, 0x3a2c22], SACK: [0x1c2026, 0x3b4a3c, 0x7a2d28, 0x35465e]
};
const tabelle = (n, l) => `const vec3 ${n}[${l.length}]=vec3[${l.length}](${l.map(h => { const c = new Color(h); return `vec3(${[c.r, c.g, c.b].map(v => v.toFixed(4)).join()})`; }).join()});`;

export class Passanten {
  constructor(liste, gruppe, { veredeln, einheitlich, bildton, sonne }, { hoechstens = 300, reichweite = 190 } = {}) {
    this.alle = liste.map(([x, z, r, l, g, q], i) => ({ x, z, r, l, g, q, w: (i * .61803398875 + .137) % 1 })); this.max = hoechstens; this.R = reichweite; this.letzte = new Vector3(1e9, 0, 0); this.zellen = new Map();
    for (const b of this.alle) { const k = Math.floor(b.x / 64) + ',' + Math.floor(b.z / 64); this.zellen.has(k) ? this.zellen.get(k).push(b) : this.zellen.set(k, [b]); }
    this.ort = new InstancedBufferAttribute(new Float32Array(hoechstens * 4), 4).setUsage(DynamicDrawUsage); this.art = new InstancedBufferAttribute(new Float32Array(hoechstens * 4), 4).setUsage(DynamicDrawUsage);
    const uSonne = { value: sonne };
    // ab: so viele der nächsten Passanten zeigt schon die feine Form, die grobe lässt sie weg
    const stoff = ab => veredeln(new MeshStandardMaterial({ roughness: .88, metalness: 0 }), {
      name: 'mensch', uniforms: { uSonne, uAb: ab }, kopf: 'varying vec3 vTon;', farbe: ' diffuseColor.rgb=vTon;',
      vKopf: `attribute vec2 teil; uniform float uAb; varying vec3 vTon; ${GANG}\n${Object.entries(FARBEN).map(([n, l]) => tabelle(n, l)).join('\n')}
void beugen(inout vec3 p, inout vec3 n, float y, float w){ float c=cos(w), s=sin(w); p.y-=y; p=vec3(p.x,p.y*c+p.z*s,p.z*c-p.y*s); p.y+=y; n=vec3(n.x,n.y*c+n.z*s,n.z*c-n.y*s); }`,
      vVor: `
 gehen(); vec3 nn=normal; float seite=sign(teil.y), welle=sin(schritt)*seite, rock=step(wuerfel(3.7),.2), was=teil.x;
 if(abs(teil.y)==1.){
  float ober=smoothstep(.95,.80,transformed.y), unter=smoothstep(.56,.44,transformed.y);
  beugen(transformed,nn,.49,gang*unter*-1.05*max(0.,cos(schritt)*seite)*.9); beugen(transformed,nn,.90,gang*ober*.44*welle);
 }
 if(abs(teil.y)==2.){ float handy=step(.80,wuerfel(5.1))*(1.-gang)*step(0.,seite); beugen(transformed,nn,1.42,-gang*.38*welle+handy*.55); if(handy>.5&&was==2.) transformed+=vec3(-.06,.16,.14); }
 if(was==5.&&wuerfel(9.1)>.26||was==6.&&rock<.5||was==7.&&wuerfel(4.3)>.42) { transformed=vec3(0.,1.2,0.); }
 if(was==6.&&gang>.5) transformed.z+=(1.-smoothstep(.5,.9,transformed.y))*.05*sin(schritt*2.);
 transformed.y+=gang*.018*abs(cos(schritt)); transformed*=iArt.w*vec3(mix(.95,1.16,wuerfel(11.7)),1.,mix(.95,1.18,wuerfel(11.7)));
 float dreh_=blick+(1.-gang)*.12*sin(uZeit*.6+iArt.x*50.), c_=cos(dreh_), s_=sin(dreh_); vec2 st_=stelle();
 transformed=vec3(transformed.x*c_+transformed.z*s_+st_.x,transformed.y,transformed.z*c_-transformed.x*s_+st_.y); nn=vec3(nn.x*c_+nn.z*s_,nn.y,nn.z*c_-nn.x*s_);
 transformedNormal=normalMatrix*nn; vNormal=normalize(transformedNormal);
 int oben_=int(wuerfel(13.3)*11.99), hose_=int(wuerfel(19.9)*5.99), haar_=int(wuerfel(23.1)*5.99), haut_=int(pow(wuerfel(29.7),1.6)*3.99);
 vTon=was<.5?OBEN[oben_]:was<1.5?HOSE[hose_]:was<2.5?HAUT[haut_]:was<3.5?HAAR[haar_]:was<4.5?SCHUH[int(wuerfel(31.1)*2.99)]:was<5.5?SACK[int(wuerfel(37.3)*3.99)]:was<6.5?mix(HOSE[hose_],OBEN[(oben_+3)%12],.6):HAAR[haar_];
 if(rock>.5&&was==1.&&position.y<.6) vTon=mix(HAUT[haut_],vec3(.02),.35);
 if(float(gl_InstanceID)<uAb) transformed=vec3(0.,-9.,0.);`
    });
    const huelle = g => { const q = new InstancedBufferGeometry(); q.index = g.index; for (const [n, a] of Object.entries(g.attributes)) q.setAttribute(n, a); q.setAttribute('iOrt', this.ort); q.setAttribute('iArt', this.art); q.instanceCount = 1; return q; };
    this.ab = { value: 0 }; const [koerper, fern] = [[false, { value: 0 }], [true, this.ab]].map(([grob, ab]) => { const k = new Mesh(huelle(menschForm(grob)), stoff(ab)); k.receiveShadow = true; k.renderOrder = 9; k.name = 'passanten'; return k; }); this.koerper = koerper; this.fern = fern;
    // Schlagschatten als Scherenschnitt auf dem Pflaster, vom Fuß weg in Sonnenrichtung
    const flach = new PlaneGeometry(1.1, 1.06); flach.translate(0, .5, 0);
    const s = new ShaderMaterial({
      transparent: true, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6, side: DoubleSide, uniforms: { ...einheitlich, uSonne },
      vertexShader: `uniform float uZeit; ${GANG} varying vec3 vWelt; varying vec3 vRiss;
void main(){ gehen(); vec2 f=-normalize(uSonne.xz); float lang=1.76*iArt.w*length(uSonne.xz)/uSonne.y, an=step(0.,(weg-iArt.y)*iArt.z);
 vec2 q=stelle()+f*(position.y*lang-.02)+vec2(-f.y,f.x)*position.x*iArt.w; vWelt=vec3(q.x,.02,q.y); vRiss=vec3(position.x,position.y,gang*abs(sin(schritt))*abs(sin(blick-atan(f.x,f.y))));
 gl_Position=an>.5?projectionMatrix*viewMatrix*vec4(vWelt,1.):vec4(2.,2.,2.,1.); }`,
      fragmentShader: `varying vec3 vWelt, vRiss; ${bildton}
float stab(vec2 p, vec2 a, vec2 b, float r){ vec2 d=p-a, e=b-a; return length(d-e*clamp(dot(d,e)/dot(e,e),0.,1.))-r; }
void main(){ vec2 p=vec2(vRiss.x,vRiss.y*1.76); float s=.05+.17*vRiss.z;
 float d=min(stab(p,vec2(0.,1.66),vec2(0.,1.62),.085), stab(p,vec2(0.,1.34),vec2(0.,1.0),.165)); d=min(d,min(stab(p,vec2(-.06,.9),vec2(-s,.02),.07),stab(p,vec2(.06,.9),vec2(s,.02),.07))); d=min(d,min(stab(p,vec2(-.17,1.38),vec2(-.24,.9),.045),stab(p,vec2(.17,1.38),vec2(.24,.9),.045)));
 float weich=.02+.035*vRiss.y+fwidth(p.y)*.6, a=.56*(1.-smoothstep(-weich,weich,d))*(1.-dunst(cameraPosition,vWelt)); if(a<.01) discard; gl_FragColor=vec4(.018,.024,.038,a); }`
    });
    const schatten = this.schatten = new Mesh(huelle(flach), s); schatten.renderOrder = 22; schatten.name = 'passanten_schatten';
    for (const q of [koerper, fern, schatten]) { q.frustumCulled = false; q.matrixAutoUpdate = false; gruppe.add(q); }
  }
  sichtbar(n, nah) { this.ab.value = nah; for (const [q, k] of [[this.koerper, nah], [this.fern, n > nah ? n : 0], [this.schatten, n]]) { q.geometry.instanceCount = k; q.visible = k > 0; } }
  nachfuehren(p) {
    if (this.letzte.distanceToSquared(p) < 36) return false; this.letzte.copy(p);
    const treffer = [], R = this.R, h = Math.max(0, p.y - 2);
    for (let i = Math.floor((p.x - R) / 64); i <= Math.floor((p.x + R) / 64); i++) for (let j = Math.floor((p.z - R) / 64); j <= Math.floor((p.z + R) / 64); j++)
      for (const b of this.zellen.get(i + ',' + j) ?? []) { const d = Math.hypot(b.x - p.x, b.z - p.z, h); if (d < R) treffer.push([d, b]); }
    treffer.sort((a, b) => a[0] - b[0]); if (treffer.length > this.max) treffer.length = this.max; let nah = 0; while (nah < Math.min(60, treffer.length) && treffer[nah][0] < 40) nah++;
    treffer.forEach(([, b], i) => { this.ort.setXYZW(i, b.x, b.z, b.r, b.l); this.art.setXYZW(i, b.w, b.g, b.q, b.w > .94 ? .74 : .93 + .12 * ((b.w * 7.7) % 1)); });
    this.ort.needsUpdate = this.art.needsUpdate = true; this.sichtbar(treffer.length, nah); return true;
  }
}

// ---------------------------------------------------------------- Flache Schatten unter Wagen

// Ein weicher, abgerundeter Fleck je Wagen. orte: [x, z, Drehung, halbe Breite, halbe Länge, Versatz weg von der Sonne]
export class Flecken {
  constructor(gruppe, hoechstens, { einheitlich, bildton, sonne }, y = .025) {
    const g = new InstancedBufferGeometry(), e = new PlaneGeometry(2, 2); g.index = e.index; g.setAttribute('position', e.attributes.position); this.max = hoechstens;
    this.a = new InstancedBufferAttribute(new Float32Array(hoechstens * 4), 4).setUsage(DynamicDrawUsage); this.b = new InstancedBufferAttribute(new Float32Array(hoechstens * 2), 2).setUsage(DynamicDrawUsage); g.setAttribute('iA', this.a); g.setAttribute('iB', this.b); g.instanceCount = 1;
    this.netz = new Mesh(g, new ShaderMaterial({
      transparent: true, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6, side: DoubleSide, uniforms: { ...einheitlich, uSonne: { value: sonne } },
      vertexShader: `attribute vec4 iA; attribute vec2 iB; uniform vec3 uSonne; varying vec3 vWelt; varying vec4 vF;
void main(){ vec2 h=vec2(iA.w,iB.x), s=-normalize(uSonne.xz)*iB.y, p=position.xy*(h+.45); float c=cos(iA.z), q=sin(iA.z); vF=vec4(p,h);
 vWelt=vec3(iA.x+p.x*c+p.y*q+s.x*.5,${y.toFixed(3)},iA.y-p.x*q+p.y*c+s.y*.5); gl_Position=projectionMatrix*viewMatrix*vec4(vWelt,1.); }`,
      fragmentShader: `varying vec3 vWelt; varying vec4 vF; ${bildton}
void main(){ vec2 q=abs(vF.xy)-vF.zw+.35; float d=length(max(q,0.))+min(max(q.x,q.y),0.)-.35, a=.72*(1.-smoothstep(-.42,.34,d))*(1.-dunst(cameraPosition,vWelt)); if(a<.01) discard; gl_FragColor=vec4(.014,.018,.026,a); }`
    }));
    this.netz.frustumCulled = false; this.netz.matrixAutoUpdate = false; this.netz.renderOrder = 22; this.netz.name = 'fleck'; gruppe.add(this.netz);
  }
  setzen(liste) { const n = Math.min(this.max, liste.length); for (let i = 0; i < n; i++) { const [x, z, r, b, l, v] = liste[i]; this.a.setXYZW(i, x, z, r, b); this.b.setXY(i, l, v); } this.a.needsUpdate = this.b.needsUpdate = true; this.netz.geometry.instanceCount = n; this.netz.visible = n > 0; }
}

// ---------------------------------------------------------------- Wege und Fahrpläne

class Weg {
  constructor(punkte) { this.p = punkte; this.l = [0]; for (let i = 1; i < punkte.length; i++) this.l.push(this.l[i - 1] + Math.hypot(punkte[i][0] - punkte[i - 1][0], punkte[i][1] - punkte[i - 1][1])); this.laenge = this.l.at(-1); this.i = 1; }
  ort(s, aus) {
    const l = this.l; s = Math.max(0, Math.min(this.laenge, s)); let a = 1, b = l.length - 1; while (a < b) { const m = (a + b) >> 1; l[m] < s ? a = m + 1 : b = m; }
    const f = (s - l[a - 1]) / Math.max(1e-6, l[a] - l[a - 1]), p = this.p[a - 1], q = this.p[a]; aus[0] = p[0] + (q[0] - p[0]) * f; aus[1] = p[1] + (q[1] - p[1]) * f; return aus;
  }
  naechster(x, z) { let best = 1e18, s = 0; this.p.forEach(([a, b], i) => { const d = (a - x) ** 2 + (b - z) ** 2; if (d < best) { best = d; s = this.l[i]; } }); return s; }
}
// Strecke nach Zeit mit Halten: anfahren, rollen, bremsen, warten
class Fahrplan {
  constructor(laenge, v, halte, pause, a) {
    const punkte = [0, ...halte.filter(h => h > v * v / a && h < laenge - v * v / a).sort((p, q) => p - q), laenge]; this.teile = []; let t = 0;
    for (let i = 1; i < punkte.length; i++) {
      const s0 = punkte[i - 1], d = punkte[i] - s0, an = i > 1 ? v / a : 0, ab = i < punkte.length - 1 ? v / a : 0, roll = (d - v * an / 2 - v * ab / 2) / v;
      this.teile.push({ t, s0, an, ab, roll, v, a }); t += an + roll + ab; if (ab) { this.halt ??= []; this.halt.push(t); t += pause; }
    }
    this.dauer = t;
  }
  ort(t) {
    t = ((t % this.dauer) + this.dauer) % this.dauer; let q = this.teile[0]; for (const e of this.teile) if (e.t <= t) q = e;
    let d = t - q.t, s = q.s0; const x = Math.min(d, q.an); if (q.an) s += q.a * x * x / 2; d -= x; const y = Math.min(Math.max(d, 0), q.roll); s += q.v * y; d -= y; const z = Math.min(Math.max(d, 0), q.ab); return s + q.v * z - (q.ab ? q.a * z * z / 2 : 0);
  }
}

// ---------------------------------------------------------------- Züge

// Ein Zug ist ein einziges Netz; jede Ecke weiß, zu welchem Wagen sie gehört, und folgt dessen Lage auf dem Gleis
export class Zuege {
  // teile: [[Geometrie, Material]], gestreckt entlang z um den Ursprung. fahrten: [{ weg, plan, ab (Zeitversatz) }]
  constructor(gruppe, teile, { n, takt, achse, y, halbBreite, halbLaenge, hoehe, name, fleck }, fahrten, hilfen) {
    Object.assign(this, { n, takt, achse, y, fahrten, halbBreite, halbLaenge, hoehe, name, fleck }); this.lage = Array.from({ length: n * fahrten.length }, () => new Vector4(0, -99, 0, 0)); this.netze = [];
    const uGlied = { value: this.lage };
    for (const [geo, mat] of teile) {
      const z = geo.attributes.position.array, gl = new Float32Array(z.length / 3), g = new InstancedBufferGeometry(), neu = new Float32Array(z);
      for (let i = 0; i < gl.length; i++) { const k = Math.max(0, Math.min(n - 1, Math.round(z[i * 3 + 2] / takt + (n - 1) / 2))); gl[i] = k; neu[i * 3 + 2] -= (k - (n - 1) / 2) * takt; }
      g.index = geo.index; for (const [a, b] of Object.entries(geo.attributes)) g.setAttribute(a, b); g.setAttribute('position', new BufferAttribute(neu, 3)); g.setAttribute('glied', new BufferAttribute(gl, 1)); g.instanceCount = fahrten.length;
      const m = hilfen.veredeln(mat, { name: 'zug' + (mat.map ? 'M' : '') + n, uniforms: { uGlied }, vKopf: `attribute float glied; uniform vec4 uGlied[${n * fahrten.length}];`,
        vVor: ` vec4 gz_=uGlied[gl_InstanceID*${n}+int(glied+.5)]; float gc_=cos(gz_.w), gs_=sin(gz_.w); transformed=vec3(transformed.x*gc_+transformed.z*gs_+gz_.x,transformed.y+gz_.y,transformed.z*gc_-transformed.x*gs_+gz_.z);
 transformedNormal=normalMatrix*vec3(normal.x*gc_+normal.z*gs_,normal.y,normal.z*gc_-normal.x*gs_); vNormal=normalize(transformedNormal);` });
      m.userData.berlin = 1; const q = new Mesh(g, m); q.frustumCulled = false; q.matrixAutoUpdate = false; q.receiveShadow = true; q.name = name; gruppe.add(q); this.netze.push(q);
    }
    this.p = [0, 0]; this.q = [0, 0];
  }
  bild(t, kamera) {
    let k = 0; this.k = 0;
    for (const f of this.fahrten) {
      const s = f.plan.ort(t + f.ab); let nah = false; const ab = k;
      for (let i = 0; i < this.n; i++) {
        const w = s + (i - (this.n - 1) / 2) * this.takt; if (w < this.achse || w > f.weg.laenge - this.achse) { this.lage[k++].set(0, -999, 0, 0); continue; }
        f.weg.ort(w - this.achse, this.p); f.weg.ort(w + this.achse, this.q); const x = (this.p[0] + this.q[0]) / 2, z = (this.p[1] + this.q[1]) / 2;
        this.lage[k++].set(x, this.y, z, Math.atan2(this.q[0] - this.p[0], this.q[1] - this.p[1])); if (!kamera || Math.hypot(x - kamera.x, z - kamera.z) < 1400) nah = true;
      }
      if (!nah) k = ab;
    }
    this.k = k; for (const m of this.netze) { m.geometry.instanceCount = k / this.n; m.visible = k > 0; }
  }
  treffer(x, y, z, r) { if (y + r < this.y || y - r > this.y + this.hoehe) return null; for (let i = 0; i < this.k; i++) { const l = this.lage[i], a = x - l.x, b = z - l.z; if (Math.abs(a) > 14 || Math.abs(b) > 14) continue; const c = Math.cos(l.w), s = Math.sin(l.w); if (Math.abs(a * c - b * s) < this.halbBreite + r && Math.abs(a * s + b * c) < this.halbLaenge + r) return this.name; } return null; }
}

// ---------------------------------------------------------------- Autos im fließenden Verkehr

const LACK = ['1d1f22', '24272b', '17181a', '5a5e63', '6d7276', '4b4f54', 'a6aaad', 'b3b6b8', '27364f', '6a1f1c', 'e9e9e6', 'f0f0ee', 'dcdcd8'];
export class Verkehr {
  // formen: [{ nah: [Geometrie, Material], fern: [...] }], spuren aus objekte/plan.json
  constructor(gruppe, formen, spuren, fleck) {
    this.wagen = []; this.fleck = fleck; this.m = new Matrix4(); this.f = new Color(); this.p = [0, 0]; this.q = [0, 0]; let nr = 0; this.lage = [];
    for (const [punkte, v, n] of spuren) { const weg = new Weg(punkte); for (let i = 0; i < n; i++, nr++) this.wagen.push({ weg, v, ab: weg.laenge * (i + .5 + .32 * Math.sin(nr * 2.4)) / n, form: nr * 7 % 5 < 3 ? 0 : 1, farbe: '#' + LACK[nr * 5 % LACK.length] }); }
    this.netze = formen.map(f => ['nah', 'fern'].map(st => { const [g, mat] = f[st], im = new InstancedMesh(g, mat, st === 'nah' ? 4 : 40); im.instanceMatrix.setUsage(DynamicDrawUsage); im.setColorAt(0, this.f.set(1, 1, 1)); im.frustumCulled = false; im.receiveShadow = true; im.castShadow = false; im.name = 'verkehr'; im.renderOrder = 8; im.count = 1; gruppe.add(im); return im; }));
  }
  bild(t, kamera) {
    const z = this.netze.map(() => [0, 0]), l = this.lage; l.length = 0; const nah = [];
    for (const w of this.wagen) {
      const s = (t * w.v + w.ab) % w.weg.laenge; w.weg.ort(s - 1.4, this.p); w.weg.ort(s + 1.4, this.q); const x = (this.p[0] + this.q[0]) / 2, y = (this.p[1] + this.q[1]) / 2, d = Math.hypot(x - kamera.x, y - kamera.z, kamera.y); if (d > 520) continue;
      nah.push([d, x, y, Math.atan2(this.q[0] - this.p[0], this.q[1] - this.p[1]), Math.min(1, s / 9, (w.weg.laenge - s) / 9), w]);
    }
    nah.sort((a, b) => a[0] - b[0]);
    for (const [d, x, y, r, gr, w] of nah) {
      const st = d < 42 && z[w.form][0] < 4 ? 0 : 1, im = this.netze[w.form][st], i = z[w.form][st]; if (i >= im.instanceMatrix.count) continue; z[w.form][st]++;
      this.m.makeRotationY(r).setPosition(x, 0, y); if (gr < 1) this.m.scale(new Vector3(Math.max(gr, .01), Math.max(gr, .01), Math.max(gr, .01))); im.setMatrixAt(i, this.m); im.setColorAt(i, this.f.set(w.farbe)); l.push([x, y, r, .92 * gr, 2.15 * gr, 1.1]);
    }
    this.netze.forEach((paar, a) => paar.forEach((im, b) => { im.count = z[a][b]; im.visible = im.count > 0; im.instanceMatrix.needsUpdate = im.instanceColor.needsUpdate = true; })); this.fleck?.setzen(l);
  }
  treffer(x, y, z, r) { if (y - r > 1.5) return null; for (const [a, b, w] of this.lage) { const u = x - a, v = z - b; if (Math.abs(u) > 4 || Math.abs(v) > 4) continue; const c = Math.cos(w), s = Math.sin(w); if (Math.abs(u * c - v * s) < .95 + r && Math.abs(u * s + v * c) < 2.2 + r) return 'Auto'; } return null; }
}
export { Weg, Fahrplan, mergeGeometries };
