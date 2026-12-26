// Fremde Drohne im Duell (docs/2026-12-24-duell-design.md, Baustein B2). Das andere Gerät sendet 30-mal je Sekunde Ort, Lage, Tempo, Motor und Bits.
// Gezeigt wird VERZUG_MS in der Vergangenheit: Dann liegen fast immer zwei Proben links und rechts der Anzeigezeit, und das Zittern des Netzes bleibt unsichtbar.
// Zwischen zwei Proben läuft der Ort kubisch (Hermite mit dem gesendeten Tempo, bei Lücken über 0,25 s linear), die Lage per slerp. Reißt der Strom ab,
// fliegt sie mit dem letzten Tempo bis EXTRAPOLATION_MS weiter und bleibt dann stehen. Ein Sprung (Wiedereinstieg nach dem Wrack) wird gesetzt, nicht durchflogen.
// Darstellung: das echte Modell (2 Zeichenaufrufe) und ein additiver Leuchthof wie die Geister der Ideallinie (1 Aufruf): unter 7 m blendet er aus, ab 14 m
// wächst er mit der Entfernung, damit man den Gegner auch weit weg findet. Kein Schatten, keine Allokation je Bild.
import { AdditiveBlending, DoubleSide, Group, Mesh, PlaneGeometry, Quaternion, ShaderMaterial, Vector3 } from 'three';
import { EXTRAPOLATION_MS, VERZUG_MS } from './zustand.js';

// Bits der Zustandsnachricht (f): 1 feuert, 2 Wrack, 4 Pause, 8 Schutz, 16 im Ziel
const WRACK = 2, PAUSE = 4, SCHUTZ = 8;
const N = 32, W = 12;                       // Proben im Ring (gut 1 s bei 30 Hz) und Zahlen je Probe: p 3, q 4, v 3, m, f
const SPRUNG_M = 6, SPRUNG_TEMPO = 90;      // weiter als 6 m + 90 m/s · Abstand der Proben: Sprung, kein Flug
const HERMITE_BIS = 250;                    // ms; über größere Lücken linear, sonst schlägt die Kurve bei schiefem Tempo weit aus
const HOF = 1.5, FARBE = [1, .42, .341];    // Leuchthof in m wie der Geist, #ff6b57 als fertige Bildschirmfarbe (ohne Tonwertkurve, wie in linie.js)

// Hof: Billboard um die Mitte des Gegners, Größe und Ausblenden wie GEIST_V in src/linie.js. Die Mitte kommt aus der Modellmatrix (Gruppe am Ort p)
const HOF_V = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_vertex>
uniform float uDeck;
varying vec2 vUv; varying float vNah;
void main() {
  vec3 mitte = modelMatrix[3].xyz; float abst = length(cameraPosition - mitte), sk = max(1., abst / 14.);
  vUv = uv; vNah = smoothstep(2.5, 7., abst);
  if (vNah * uDeck < .002) { gl_Position = vec4(0., 0., 2., 1.); return; }                 // ganz nah: gar nicht zeichnen (liegt hinter der fernen Ebene)
  vec4 mv = viewMatrix * vec4(mitte, 1.); mv.xy += (uv - .5) * ${HOF.toFixed(2)} * sk; gl_Position = projectionMatrix * mv;
  #include <logdepthbuf_vertex>
}`;
const HOF_F = /* glsl */ `
#include <common>
#include <logdepthbuf_pars_fragment>
uniform vec3 uFarbe; uniform float uDeck;
varying vec2 vUv; varying float vNah;
void main() {
  float r = length(vUv - .5) * 2., a = pow(max(0., 1. - r), 2.2) * .6 * uDeck * vNah; if (a < .004) discard;
  gl_FragColor = vec4(uFarbe, a);
  #include <logdepthbuf_fragment>
}`;

export class Gegner {
  // szene: Szene der Karte (oder eine Funktion, die sie liefert); modell(profil) → Group mit userData.drehen (im Spiel drohnenModell); profil freiwillig
  constructor({ szene, modell = null, profil = null } = {}) {
    this.szene = typeof szene === 'function' ? szene() : szene ?? null; this.baue = typeof modell === 'function' ? modell : null;
    this.p = new Vector3(); this.q = new Quaternion(); this.v = new Vector3(); this.f = 0; this.m = 0; this.sichtbar = false;
    this.zeiten = new Float64Array(N); this.proben = new Float64Array(N * W); this.n = 0; this.kopf = N - 1; this.zuletzt = null;
    const stoff = new ShaderMaterial({ name: 'duell_hof', vertexShader: HOF_V, fragmentShader: HOF_F, uniforms: { uFarbe: { value: new Vector3(FARBE[0], FARBE[1], FARBE[2]) }, uDeck: { value: 1 } },
      transparent: true, depthWrite: false, blending: AdditiveBlending, toneMapped: false });
    // Der Shader setzt Ort und Größe selbst, die Hülle der Geometrie stimmt also nie: keine Ausschnittprüfung (hinter der Kamera kostet er nur 4 Ecken)
    this.hof = new Mesh(new PlaneGeometry(1, 1), stoff); this.hof.name = 'duell_gegner_hof'; this.hof.frustumCulled = false; this.hof.renderOrder = 5;
    this.gruppe = new Group(); this.gruppe.name = 'duell_gegner'; this.gruppe.visible = false; this.gruppe.add(this.hof);
    this.modell = null; this.profilId = null;
    this._q = new Float64Array(4); this._motoren = new Float64Array(4); this._a = new Vector3();
    this._schirm = { x: 0, y: 0, imBild: false, abstand: 0, winkel: 0, vorn: false };
    this.szene?.add(this.gruppe); if (profil) this.profil(profil);
  }

  // Modell tauschen (Drohne der Lobby). Das alte gibt seine Materialien frei; die Geometrie teilt drohne3d.js je Typ, sie bleibt
  profil(p) {
    if (!p || p === this.profilId || !this.baue) return this.modell;
    let neu = null; try { neu = this.baue(p); } catch (e) { console.warn('Duell: Modell des Gegners ' + e.message); }
    if (!neu) return this.modell;
    // Durchsichtig und beidseitig zeichnet three in zwei Durchgängen (Propeller: 2 Aufrufe statt 1). Die Scheiben sind flach, die Lichter einfarbig: einer genügt
    this.modellWeg(); neu.traverse(o => { o.castShadow = false; if (o.material?.transparent && o.material.side === DoubleSide) o.material.forceSinglePass = true; });
    this.modell = neu; this.profilId = p; this.gruppe.add(neu); return neu;
  }
  modellWeg() { if (!this.modell) return; this.gruppe.remove(this.modell); this.modell.userData?.entsorgen?.(); this.modell = null; this.profilId = null; }

  // Zustandsnachricht {k, p, q, v, m, f}; lokalMs = k schon in die eigene Uhr umgerechnet (fehlt es, gilt k). Ältere Proben fallen weg (über 1 s zurück =
  // neue Zeitbasis). Ein Sprung oder das Ende des Wracks leert den Puffer, damit der Wiedereinstieg nicht quer durchs Bild fliegt. true = übernommen
  aufnehmen(z, lokalMs) {
    const p = z?.p, q = z?.q; if (!p || !q) return false;
    const t = Number.isFinite(lokalMs) ? lokalMs : +z.k, px = +p[0], py = +p[1], pz = +p[2];
    let qx = +q[0], qy = +q[1], qz = +q[2], qw = +q[3]; const l = Math.hypot(qx, qy, qz, qw);
    if (!Number.isFinite(t + px + py + pz + l) || l < 1e-6) return false;
    qx /= l; qy /= l; qz /= l; qw /= l;                                     // q kommt auf 1e-4 gerundet
    const v = z.v, vx = +v?.[0] || 0, vy = +v?.[1] || 0, vz = +v?.[2] || 0, m = Math.min(1, Math.max(0, +z.m || 0)), f = z.f | 0, D = this.proben;
    if (this.n) {
      const alt = this.zeiten[this.kopf], o = this.kopf * W;
      if (t <= alt) { if (t > alt - 1000) return false; this.leeren(); }
      else if ((D[o + 11] & WRACK) && !(f & WRACK)) this.leeren();
      else if (Math.hypot(px - D[o], py - D[o + 1], pz - D[o + 2]) > SPRUNG_M + SPRUNG_TEMPO * (t - alt) / 1000) this.leeren();
    }
    const k = this.kopf = (this.kopf + 1) % N, o = k * W; this.n = Math.min(N, this.n + 1); this.zeiten[k] = t;
    D[o] = px; D[o + 1] = py; D[o + 2] = pz; D[o + 3] = qx; D[o + 4] = qy; D[o + 5] = qz; D[o + 6] = qw;
    D[o + 7] = vx; D[o + 8] = vy; D[o + 9] = vz; D[o + 10] = m; D[o + 11] = f;
    this.f = f; return true;
  }
  // Puffer leeren (neue Runde): unsichtbar bis zur nächsten Probe
  leeren() { this.n = 0; }

  // Einmal je Bild vor dem Zeichnen: jetzt in lokaler Uhr (ms), dt in s für die Propeller (fehlt es, aus dem letzten Aufruf)
  bild(jetzt, dt) {
    if (!Number.isFinite(dt)) dt = this.zuletzt === null ? 0 : Math.min(.1, Math.max(0, (jetzt - this.zuletzt) / 1000));
    this.zuletzt = jetzt;
    if (!this.n) { this.sichtbar = false; this.gruppe.visible = false; return; }
    const Z = this.zeiten, D = this.proben, T = jetzt - VERZUG_MS, neu = this.kopf, alt = (neu - this.n + 1 + N) % N;
    if (T >= Z[neu]) {
      // nichts Neueres da: mit dem letzten Tempo weiter, nach EXTRAPOLATION_MS stehen bleiben
      const o = neu * W, ueber = T - Z[neu], e = Math.min(ueber, EXTRAPOLATION_MS) / 1000;
      this.p.set(D[o] + D[o + 7] * e, D[o + 1] + D[o + 8] * e, D[o + 2] + D[o + 9] * e); this.q.set(D[o + 3], D[o + 4], D[o + 5], D[o + 6]);
      if (ueber > EXTRAPOLATION_MS) this.v.set(0, 0, 0); else this.v.set(D[o + 7], D[o + 8], D[o + 9]);
      this.m = D[o + 10];
    } else if (T <= Z[alt]) {
      // vor der ältesten Probe (gerade begonnen oder nach einem Sprung): dort warten, nicht rückwärts rechnen
      const o = alt * W; this.p.set(D[o], D[o + 1], D[o + 2]); this.q.set(D[o + 3], D[o + 4], D[o + 5], D[o + 6]); this.v.set(D[o + 7], D[o + 8], D[o + 9]); this.m = D[o + 10];
    } else {
      let b = neu, a = (neu - 1 + N) % N; while (Z[a] > T) { b = a; a = (a - 1 + N) % N; }
      const h = Z[b] - Z[a], u = (T - Z[a]) / h, A = a * W, B = b * W;
      if (h <= HERMITE_BIS) {
        const s = h / 1000, u2 = u * u, u3 = u2 * u, h00 = 2 * u3 - 3 * u2 + 1, h10 = (u3 - 2 * u2 + u) * s, h01 = 3 * u2 - 2 * u3, h11 = (u3 - u2) * s;
        this.p.set(h00 * D[A] + h10 * D[A + 7] + h01 * D[B] + h11 * D[B + 7], h00 * D[A + 1] + h10 * D[A + 8] + h01 * D[B + 1] + h11 * D[B + 8],
          h00 * D[A + 2] + h10 * D[A + 9] + h01 * D[B + 2] + h11 * D[B + 9]);
      } else this.p.set(D[A] + (D[B] - D[A]) * u, D[A + 1] + (D[B + 1] - D[A + 1]) * u, D[A + 2] + (D[B + 2] - D[A + 2]) * u);
      Quaternion.slerpFlat(this._q, 0, D, A + 3, D, B + 3, u); this.q.set(this._q[0], this._q[1], this._q[2], this._q[3]);
      this.v.set(D[A + 7] + (D[B + 7] - D[A + 7]) * u, D[A + 8] + (D[B + 8] - D[A + 8]) * u, D[A + 9] + (D[B + 9] - D[A + 9]) * u);
      this.m = D[A + 10] + (D[B + 10] - D[A + 10]) * u;
    }
    // Bits der jüngsten Probe: Wrack und Wiedereinstieg erscheinen sofort, gleichzeitig mit der Nachricht über den Abschuss
    const f = this.f, wrack = (f & WRACK) !== 0; this.sichtbar = !wrack; this.gruppe.visible = !wrack; if (wrack) return;
    this.gruppe.position.copy(this.p);
    if (this.modell) { this.modell.quaternion.copy(this.q); const mo = this._motoren; mo[0] = mo[1] = mo[2] = mo[3] = this.m; this.modell.userData?.drehen?.(mo, dt); }
    this.hof.material.uniforms.uDeck.value = f & SCHUTZ ? (Math.floor(jetzt / 125) % 2 ? .18 : 1) : f & PAUSE ? .5 : 1;   // Schutz blinkt mit 4 Hz, Pause halbhell
  }

  // Bildschirmort für Marke und Randpfeil in Pixeln der Fläche breite × hoehe. Liegt der Gegner nicht im Bild (auch hinter der Kamera), steht x, y auf dem
  // Rand in seiner Richtung, eingerückt um rand. winkel dreht einen nach oben zeigenden Pfeil dorthin (Bogenmaß, im Uhrzeigersinn, wie #bearing in game.js).
  // Gibt immer dasselbe Objekt zurück (keine Allokation je Bild): sofort lesen
  bildschirm(kamera, breite = globalThis.innerWidth ?? 1, hoehe = globalThis.innerHeight ?? 1, rand = 0) {
    const s = this._schirm, a = this._a, e = kamera.projectionMatrix.elements;
    kamera.updateMatrixWorld(); a.copy(this.p).applyMatrix4(kamera.matrixWorldInverse); s.abstand = a.length();
    // Kamera: x rechts, y oben, Blick nach −z. Davor teilt die Perspektive durch −z; dahinter zählt nur die Richtung (sonst kehrt sich der Pfeil um)
    const vorn = a.z < -1e-6; let nx = e[0] * a.x, ny = e[5] * a.y;
    if (vorn) { nx = (nx + e[8] * a.z) / -a.z; ny = (ny + e[9] * a.z) / -a.z; }
    s.vorn = vorn; s.imBild = vorn && Math.abs(nx) <= 1 && Math.abs(ny) <= 1;
    let dx = nx * breite / 2, dy = -ny * hoehe / 2;
    if (!s.imBild) {
      if (Math.abs(dx) + Math.abs(dy) < 1e-9) { dx = 0; dy = 1; }          // genau hinter der Kamera: Pfeil nach unten
      const k = Math.min((breite / 2 - rand) / Math.max(Math.abs(dx), 1e-12), (hoehe / 2 - rand) / Math.max(Math.abs(dy), 1e-12)); dx *= k; dy *= k;
    }
    s.x = breite / 2 + dx; s.y = hoehe / 2 + dy; s.winkel = Math.atan2(dx, -dy); return s;
  }

  entfernen() {
    this.modellWeg(); this.gruppe.removeFromParent(); this.hof.geometry.dispose(); this.hof.material.dispose();
    this.n = 0; this.sichtbar = false; this.gruppe.visible = false;
  }
}
