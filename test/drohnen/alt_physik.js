// Stand vor dem Drohnenblatt (git 642b9d2, src/game.js Zeilen 78–301 und 791–844): Flugphysik v8, Assistenzmodell I7, Gaskurve pe und Welt w8.
// Unverändert ausgeschnitten mit: git show 642b9d2:src/game.js | sed -n '78,301p;791,844p'. Nur für test/drohnen.cjs (Bitgleichheit), nie ins Spiel.
var m8 = Math.PI / 180,
  f5 = (i, e, t) => Math.max(e, Math.min(i, t)),
  c5 = (i) => i * (0.74 + 0.26 * i * i);
function h5(i, e, t, n, s, r, a, o, l) {
  return {
    family: i,
    mode: e,
    speed: t,
    up: n,
    down: s,
    yaw: r,
    limit: a,
    accel: o,
    response: l,
    mini: i === "Mini 3",
    label: i + " \xB7 " + e,
  };
}
var R3 = {
    miniC: h5("Mini 3", "Cine", 6, 2, 1.5, 30, 25, 2.4, 1.6),
    miniN: h5("Mini 3", "Normal", 10, 3, 3, 75, 25, 4, 2),
    miniS: h5("Mini 3", "Sport", 16, 5, 3.5, 130, 40, 6.2, 2.3),
    fpvN: h5("DJI FPV", "Normal", 15, 8, 7, 125, 38, 5.9, 2.2),
    fpvS: h5("DJI FPV", "Sport", 27, 15, 10, 180, 65, 10.8, 2.6),
    acro: { family: "Freestyle", mode: "Acro", label: "5\u2033 Freestyle \xB7 Acro" },
  },
  n4 = (i) => !!R3[i.profile]?.speed,
  f0 = new F(),
  f4 = new F(),
  g8 = new F(),
  ae = new F(),
  R7 = new F(),
  oe = new F(),
  No = new h2(),
  le = new E2(),
  u5 = new E2(),
  A3 = new X2(),
  Fo = new F(0, 0, 1);
function d5(i) {
  let e = g8.copy(Fo).applyQuaternion(i.q);
  (i.heading = Math.atan2(-e.x, e.z)), (i.hold = null), (i.activeProfile = i.cfg.profile);
}
function C7(i, e, t = n4(i.cfg) ? (i.cfg.gimbal ?? -6) : i.cfg.angle) {
  let n = R3[i.cfg.profile];
  A3.setFromQuaternion(i.q, "YXZ");
  let s = t * m8;
  return n?.mini
    ? e.setFromEuler(A3.set(s, A3.y, 0, "YXZ"))
    : n?.speed
      ? e.setFromEuler(A3.set(f5(s + A3.x * 0.17, -Math.PI / 2, Math.PI / 2), A3.y, A3.z * (n.mode === "Sport" ? 0.85 : 0.56), "YXZ"))
      : e.copy(i.q).multiply(le.setFromAxisAngle(f0.set(1, 0, 0), s));
}
function ce(i, e) {
  let t = i.cfg.wind;
  return (
    i.air.set(t * (0.87 + 0.18 * Math.cos(0.9 * e + i.p.z * 0.022)), 0, t * 0.27 * Math.sin(0.63 * e + i.p.x * 0.04)),
    i.local.copy(i.v).sub(i.air).applyQuaternion(i.inverse.copy(i.q).invert())
  );
}
function I7(i, e, t, n, s, r, a, o, l) {
  let c = R3[i.cfg.profile];
  i.activeProfile !== i.cfg.profile && d5(i), (i.heading += c5(e) * c.yaw * m8 * r);
  let u = Math.sin(i.heading),
    f = Math.cos(i.heading),
    d = c5(n),
    m = c5(s),
    g = c.speed / Math.max(1, Math.hypot(d, m)),
    y = ((d * f + m * u) * g - i.v.x) * c.response,
    p = ((d * u - m * f) * g - i.v.z) * c.response,
    h = Math.max(1, Math.hypot(y, p) / c.accel);
  (y /= h), (p /= h);
  let b = c5(t) * (t >= 0 ? c.up : c.down);
  t !== 0 ? (i.hold = null) : i.hold === null && (i.hold = i.p.y + i.v.y * 0.22);
  let M = i.hold === null ? b : f5((i.hold - i.p.y) * 1.75, -c.down, c.up),
    x = f5((M - i.v.y) * 5, -7.2, c.mini ? 6 : 11),
    E = ce(i, i.elapsed),
    T = E.length();
  R7.set(-E.x * 0.012 * T, -E.y * (0.015 * T + 0.055), -E.z * 0.009 * T).applyQuaternion(i.q),
    oe.set(-E.x * 0.012, 0, -E.z * 0.012).applyQuaternion(i.q),
    ae.set(y * a, (x + o) * a, p * a).sub(R7);
  let R = f5(1 - E.y * 0.011, 0.44, 1.12),
    L = i.normal.y * R + oe.y,
    w = f5(ae.y / Math.max(0.35, L), 0.15, 4 * l);
  f4.copy(ae).addScaledVector(oe, -w);
  let v = Math.tan(c.limit * m8) * Math.max(0, f4.y),
    C = Math.min(1, v / (Math.hypot(f4.x, f4.z) || 1));
  f4.set(f4.x * C, Math.max(0.01, f4.y), f4.z * C).normalize(),
    f0.set(f, 0, u),
    g8.crossVectors(f0, f4).normalize(),
    f0.crossVectors(f4, g8).normalize(),
    le.setFromRotationMatrix(No.makeBasis(f0, f4, g8)),
    u5.copy(i.q).invert().multiply(le);
  let U = (u5.w < 0 ? -2 : 2) * (c.mini ? 6 : 9);
  return (
    i.target.set(u5.x, u5.y, u5.z).multiplyScalar(U).clampLength(0, 5),
    i.target.addScaledVector(f0.set(0, 1, 0).applyQuaternion(i.inverse), -c5(e) * c.yaw * m8),
    w / 4
  );
}
var C2 = 1 / 360,
  p5 = 9.80665,
  C3 = Math.PI / 180,
  I3 = 0.155,
  m5 = 0.735,
  _8 = 0.079,
  P7 = 0.016,
  g5 = 0.07,
  fe = 11.2,
  v2 = new F(0.0033, 0.005, 0.0027),
  he = new F(0, 1, 0),
  x8 = [1, -1, -1, 1],
  y8 = [-1, -1, 1, 1],
  L7 = (i, e, t) => Math.max(e, Math.min(i, t)),
  de = {
    rate: 600,
    center: 110,
    expo: 0.45,
    yaw: 440,
    angle: 30,
    fov: 116,
    power: 100,
    wind: 0,
    volume: 22,
    resolution: 90,
    throttle: "spring",
    hud: !0,
    shadow: !0,
  };
function ue(i, e, t, n) {
  return (i * e + (t - e) * Math.abs(i) * (i * (1 - n) + n * i ** 5)) * C3;
}
function pe(i, e) {
  let t = (fe * e.power) / 100;
  if (e.throttle === "linear") return g5 + (1 - g5) * (0.5 + 0.5 * i);
  let n = Math.sqrt((m5 * p5) / (4 * t));
  return i < 0 ? n + (n - g5) * i : n + (1 - n) * (0.64 * i + 0.36 * i * i);
}
var v8 = class {
  constructor(e) {
    (this.cfg = e),
      (this.p = new F()),
      (this.q = new E2()),
      (this.v = new F()),
      (this.w = new F()),
      (this.local = new F()),
      (this.inverse = new E2()),
      (this.rotate = new E2()),
      (this.target = new F()),
      (this.air = new F()),
      (this.normal = new F()),
      (this.force = new F()),
      (this.motors = new Float64Array(4)),
      (this.mix = new Float64Array(4)),
      this.reset([0, 2, 0, 0]);
  }
  reset([e, t, n, s]) {
    this.p.set(e, t, n),
      this.q.setFromAxisAngle(he, -s * C3),
      this.v.set(0, 0, 0),
      this.w.set(0, 0, 0),
      this.normal.copy(he),
      d5(this),
      this.motors.fill(Math.sqrt((m5 * p5) / (4 * fe * (n4(this.cfg) ? 1 : this.cfg.power / 100)))),
      (this.elapsed = 0),
      (this.speed = 0),
      (this.best = 0),
      (this.distance = 0),
      (this.thrust = m5 * p5);
  }
  step([e, t, n, s]) {
    let r = this.cfg,
      a = this.w,
      o = n4(r),
      l = fe * (o ? 1 : r.power / 100);
    this.elapsed += C2;
    let c;
    o
      ? (c = I7(this, e, t, n, s, C2, m5, p5, l))
      : ((this.activeProfile = "acro"),
        (c = l * pe(t, r) ** 2),
        this.target.set(-ue(s, r.center, r.rate, r.expo), -ue(e, r.center * 0.88, r.yaw, r.expo), -ue(n, r.center, r.rate, r.expo)));
    let u = (this.target.x - a.x) * v2.x * 34 + (v2.z - v2.y) * a.y * a.z,
      f = (this.target.y - a.y) * v2.y * 23 + (v2.x - v2.z) * a.z * a.x,
      d = (this.target.z - a.z) * v2.z * 34 + (v2.y - v2.x) * a.x * a.y,
      m = 0,
      g = 0;
    for (let V = 0; V < 4; V++) {
      let q = (this.mix[V] = ((-y8[V] * u) / _8 + (x8[V] * d) / _8 + (x8[V] * y8[V] * f) / P7) * 0.25);
      (m = Math.min(q, m)), (g = Math.max(q, g));
    }
    let y = l * g5 * g5,
      p = Math.min(1, (l - y) / Math.max(1e-8, g - m)),
      h = L7(c, y - m * p, l - g * p),
      b = 0,
      M = 0,
      x = 0,
      E = 0;
    for (let V = 0; V < 4; V++) {
      let q = Math.sqrt((h + this.mix[V] * p) / l),
        G = (this.motors[V] += (q - this.motors[V]) * (1 - Math.exp(-C2 / (q > this.motors[V] ? 0.018 : 0.025)))),
        $ = l * G * G;
      (E += $), (b -= y8[V] * _8 * $), (x += x8[V] * _8 * $), (M += x8[V] * y8[V] * P7 * $);
    }
    let T = (b - (v2.z - v2.y) * a.y * a.z - 65e-5 * a.x) / v2.x,
      R = (M - (v2.x - v2.z) * a.z * a.x - 0.0015 * a.y) / v2.y,
      L = (x - (v2.y - v2.x) * a.x * a.y - 65e-5 * a.z) / v2.z;
    (a.x += T * C2), (a.y += R * C2), (a.z += L * C2);
    let w = a.length() * C2 * 0.5,
      v = w > 1e-8 ? (Math.sin(w) * C2) / (2 * w) : C2 / 2;
    this.q.multiply(this.rotate.set(a.x * v, a.y * v, a.z * v, Math.cos(w))).normalize(), this.normal.copy(he).applyQuaternion(this.q);
    let C = ce(this, this.elapsed),
      U = C.length();
    this.thrust = E * L7(1 - C.y * 0.011, 0.44, 1.12);
    let k = 0.012 * E;
    this.force.set(-C.x * (0.012 * U + k), this.thrust - C.y * (0.015 * U + 0.055), -C.z * (0.009 * U + k)),
      this.force.applyQuaternion(this.q).multiplyScalar(1 / m5),
      (this.force.y -= p5),
      this.v.addScaledVector(this.force, C2),
      this.p.addScaledVector(this.v, C2),
      (this.speed = this.v.length()),
      (this.best = Math.max(this.best, this.speed)),
      (this.distance += this.speed * C2);
  }
};
var W7 = (i, e) => i * 1e4 + e;
function Bo(i, e, t, n) {
  let s = !1;
  for (let r = 0, a = t.length - 1; r < t.length; a = r++) {
    let [o, l] = t[r],
      [c, u] = t[a],
      f = c - o,
      d = u - l;
    l > e != u > e && i < ((e - l) * f) / d + o && (s = !s);
    let m = Math.min(1, Math.max(0, ((i - o) * f + (e - l) * d) / (f * f + d * d || 1)));
    if ((i - o - f * m) ** 2 + (e - l - d * m) ** 2 <= n * n) return !0;
  }
  return s;
}
var w8 = class {
  grid = new Map();
  height = () => 0;
  bounds = [600, 530];
  center = [0, 0];
  ceiling = 350;
  add(e, t, n, s) {
    let r = e.map((l) => l[0]),
      a = e.map((l) => l[1]),
      o = { points: e, low: t, high: n, name: s };
    for (let l = Math.floor((Math.min(...r) - 0.25) / 12); l <= Math.floor((Math.max(...r) + 0.25) / 12); l++)
      for (let c = Math.floor((Math.min(...a) - 0.25) / 12); c <= Math.floor((Math.max(...a) + 0.25) / 12); c++) {
        let u = W7(l, c);
        this.grid.has(u) || this.grid.set(u, []), this.grid.get(u).push(o);
      }
  }
  hit(e, t, n, s = I3) {
    for (let r of this.grid.get(W7(Math.floor(e / 12), Math.floor(n / 12))) || [])
      if (r.low < t + s && t - s < r.high && Bo(e, n, r.points, s)) return r.name;
    return "";
  }
  clearance(e) {
    return Math.min(this.bounds[0] - Math.abs(e.x - this.center[0]), this.bounds[1] - Math.abs(e.z - this.center[1]), this.ceiling - e.y);
  }
  check(e) {
    let { x: t, y: n, z: s } = e.p;
    if (this.clearance(e.p) < 0) return "Kartenrand";
    let r = this.height(t, s, n - I3 + (this.hub || 0) * C2),
      d = this.neigung && this.auf;
    if (n < r + I3) {
      if (this.neigung) {
        if (!d && this.art?.(t, s) === 1) return "Wasser";
        if ((!d && this.neigung(t, s) > 30) || (this.hub && (r + I3 - n) / C2 > this.hub)) return d || "Hang";
      }
      if (e.speed > 2.7 || e.v.y < -1.65 || e.normal.y < 0.92) return d || "Boden";
      (e.p.y = r + I3), (e.v.y = Math.max(e.v.y, 0)), (e.v.x *= 0.95), (e.v.z *= 0.95);
    }
    return this.hit(t, e.p.y, s);
  }
};
