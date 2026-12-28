// Sentence-level PSL signing: timeline, coarticulated transitions, non-manual signals, camera and motion trails.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { Rig, decode, mix, CHANNELS } from './rig.js';
import { GESTURES as MORE } from './gestures.js';
const clamp = THREE.MathUtils.clamp,
  ease = t => t * t * t * (t * (6 * t - 15) + 10);
const relaxed = () => ({
  f: Float32Array.from([18, 3, 30, 16, 22, 0, 34, 18, 26, -3, 36, 20, 30, -6, 36, 20]),
  t: Float32Array.from([0.52, 0.82, -0.24, 0.36, 0.9, -0.24, 0.28, 0.93, -0.24]),
});
function restHand(s) {
  const g = s === 'L' ? 1 : -1,
    r = relaxed();
  const q = new THREE.Quaternion(),
    y = new THREE.Vector3(-g * 0.1, -1, 0.16).normalize(),
    x0 = new THREE.Vector3(g * -0.35, 0.05, 1);
  const x = x0.addScaledVector(y, -x0.dot(y)).normalize();
  q.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, new THREE.Vector3().crossVectors(x, y)));
  return {
    w: Float32Array.from([g * 0.7, -1.62, 0.1]),
    e: Float32Array.from([g * 0.8, -0.86, -0.1]),
    q: q.toArray(),
    f: r.f,
    t: r.t,
  };
}
export const REST = { L: restHand('L'), R: restHand('R'), h: new Float32Array(3) };
/** Everyday gestures that are not dictionary signs: a friendly wave for hello and goodbye. */
const wave = x => {
  const r = relaxed(),
    u = x / 45,
    a = Math.sin(u * Math.PI * 4) * 0.3 * Math.min(1, Math.min(u, 1 - u) * 6),
    y = new THREE.Vector3(-a, 1, 0.06).normalize(),
    x0 = new THREE.Vector3(1, a, 0.05),
    X = x0.addScaledVector(y, -x0.dot(y)).normalize(),
    q = new THREE.Quaternion().setFromRotationMatrix(
      new THREE.Matrix4().makeBasis(X, y, new THREE.Vector3().crossVectors(X, y))
    );
  for (let i = 0; i < 4; i++) {
    r.f[i * 4] = 4;
    r.f[i * 4 + 1] = [7, 2, -4, -10][i];
    r.f[i * 4 + 2] = 6;
    r.f[i * 4 + 3] = 4;
  }
  return {
    L: REST.L,
    R: {
      w: Float32Array.from([-0.78 - a * 0.16, 0.02, 0.42]),
      e: Float32Array.from([-0.8, -0.66, 0.12]),
      q: q.toArray(),
      f: r.f,
      t: Float32Array.from([0.72, 0.68, -0.12, 0.62, 0.78, -0.1, 0.55, 0.83, -0.1]),
    },
    h: new Float32Array([-3 + a * 4, 1.5, -2]),
  };
};
export const GESTURES = {
  '<wave>': { n: 46, s: 0, e: 45, fps: 30, u: [0, 1], at: wave, gesture: true, mood: 'happy' },
  ...MORE,
};
const ALIAS = { 0: 'o(single-handed-letter)', 2: 'v(single-handed-letter)', 3: 'w(single-handed-letter)' };
const VIS = {
  a: 'AA_VI_10_aa',
  e: 'AA_VI_11_E',
  i: 'AA_VI_12_I',
  y: 'AA_VI_12_I',
  o: 'AA_VI_13_O',
  u: 'AA_VI_14_U',
  w: 'AA_VI_14_U',
  m: 'AA_VI_01_PP',
  b: 'AA_VI_01_PP',
  p: 'AA_VI_01_PP',
  f: 'AA_VI_02_FF',
  v: 'AA_VI_02_FF',
  s: 'AA_VI_07_SS',
  z: 'AA_VI_07_SS',
  r: 'AA_VI_09_RR',
  l: 'AA_VI_08_nn',
  n: 'AA_VI_08_nn',
  t: 'AA_VI_04_DD',
  d: 'AA_VI_04_DD',
};
const mouthing = w => {
  const o = [];
  for (const c of String(w || '')
    .toLowerCase()
    .replace(/[^a-z]/g, '')) {
    const v = VIS[c];
    if (v && o[o.length - 1] !== v) o.push(v);
  }
  return o.slice(0, 9);
};
export class SignPlayer {
  constructor(host, opt = {}) {
    this.host = host;
    this.opt = { base: '/assets/avatar/', model: 'woman-blazer', background: null, distance: 2.02, lift: 0, ...opt };
    this.on = opt.on || (() => {});
    this.rate = opt.rate || 1;
    this.t = 0;
    this.playing = false;
    this.tl = null;
    this.yaw = 0;
    this.pitch = 0;
    this.zoom = 1;
    this.goal = { yaw: 0, pitch: 0, zoom: 1 };
    this.rigs = {};
    this.life = { breath: 0, sway: 0, lean: 0, nod: 0, shake: 0 };
    this.look = null; // {x, y} from -1 to 1: something to look at while nobody signs
    this.face = {};
    this.now = 0;
    this.nextBlink = 1.2;
    this.pose = REST;
  }
  async init() {
    const R = (this.R = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    }));
    R.setPixelRatio(Math.min(devicePixelRatio || 1, 1.6));
    R.toneMapping = THREE.ACESFilmicToneMapping;
    R.toneMappingExposure = 1.06;
    this.host.appendChild(R.domElement);
    R.domElement.style.cssText = 'width:100%;height:100%;display:block;touch-action:pan-y';
    const S = (this.S = new THREE.Scene());
    const pm = new THREE.PMREMGenerator(R);
    S.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    S.environmentIntensity = 0.42;
    pm.dispose();
    const k = new THREE.DirectionalLight('#fff0dc', 2.3);
    k.position.set(-1.4, 2.7, 2.4);
    S.add(k);
    const f = new THREE.DirectionalLight('#d8ecff', 0.75);
    f.position.set(1.9, 1.4, 2.2);
    S.add(f);
    const r = (this.rim = new THREE.DirectionalLight('#a9bdff', 1.9));
    r.position.set(1.5, 2.1, -2);
    S.add(r);
    const r2 = new THREE.DirectionalLight('#ffc98a', 1.2);
    r2.position.set(-1.7, 1.7, -2);
    S.add(r2);
    this.C = new THREE.PerspectiveCamera(25, 1, 0.1, 20);
    const [m, b] = await Promise.all([
      fetch(this.opt.base + 'motions.json').then(r => r.json()),
      fetch(this.opt.base + 'motions.dat').then(r => r.arrayBuffer()),
    ]);
    this.M = { ...m.signs, ...GESTURES };
    for (const k in ALIAS) if (!this.M[k] && this.M[ALIAS[k]]) this.M[k] = this.M[ALIAS[k]];
    this.B = new Int16Array(b);
    do await this.setModel(this.want || this.opt.model);
    while (!this.rig); // another character was asked for meanwhile
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(this.host);
    this.resize();
    this.drag();
    this.io = new IntersectionObserver(e => {
      this.visible = e[0].isIntersecting;
    });
    this.io.observe(this.host);
    this.visible = true;
    this.clock = performance.now();
    const loop = n => {
      this.raf = requestAnimationFrame(loop);
      const d = Math.min(0.1, (n - this.clock) / 1000);
      if (!this.visible || document.hidden) {
        this.clock = n;
        return;
      }
      // nobody signs and the view stands still: 30 pictures a second are enough
      const still = !this.playing && !this.from && Math.abs(this.goal.yaw - this.yaw) < 0.004;
      if (still && d < 0.028) return;
      this.clock = n;
      this.step(d);
    };
    this.raf = requestAnimationFrame(loop);
    return this;
  }
  dispose() {
    cancelAnimationFrame(this.raf);
    this.ro?.disconnect();
    this.io?.disconnect();
    this.R.dispose();
    this.R.domElement.remove();
  }
  /** The steadiest third of a second of a letter, so names are spelled at a natural pace. */
  core(m) {
    if (m.core) return m.core;
    const L = m.e - m.s,
      w = Math.round(m.fps * 0.34);
    if (L <= w) return (m.core = m);
    const k = m.u[0] && !m.u[1] ? 'L' : 'R';
    let b = null;
    for (let i = m.s + Math.round(L * 0.12); i + w <= m.e - Math.round(L * 0.08); i += 2) {
      let c = 0;
      for (let j = i; j < i + w; j += 3) {
        const p = this.frame(m, j)[k],
          q = this.frame(m, j + 3)[k];
        c += Math.hypot(p.w[0] - q.w[0], p.w[1] - q.w[1]) * 3;
        for (let z = 0; z < 16; z++) c += Math.abs(p.f[z] - q.f[z]) / 300;
      }
      c -= this.frame(m, i)[k].w[1] * 0.02;
      if (!b || c < b[0]) b = [c, i];
    }
    return (m.core = b ? { ...m, s: b[1], e: b[1] + w } : m);
  }
  has(l) {
    return !!this.M[l];
  }
  /** Show another character. When several are asked for quickly, the last one wins, whatever loads first. */
  async setModel(n) {
    this.want = n;
    if (!this.rigs[n]) {
      this.on('loading', true);
      try {
        this.loads ??= {};
        this.rigs[n] = await (this.loads[n] ??= this.load(n));
      } catch (e) {
        delete this.loads[n];
        if (this.want === n) {
          this.want = this.model;
          this.on('loading', false);
        }
        throw new Error('This character could not be loaded. Is Bayaan AI still running?', { cause: e });
      }
    }
    if (this.want !== n) return;
    this.on('loading', false);
    if (this.model === n) return;
    if (this.rig) this.S.remove(this.rig.obj);
    this.rig = this.rigs[n];
    this.S.add(this.rig.obj);
    this.model = n;
    this.on('model', n);
  }
  async load(n) {
    const o = (await new GLTFLoader().loadAsync(this.opt.base + n + '.glb')).scene;
    o.traverse(m => {
      if (!m.isMesh) return;
      m.frustumCulled = false;
      for (const a of [].concat(m.material)) {
        a.envMapIntensity = 0.9;
        if (/head/i.test(a.name)) a.roughness = 0.58;
      }
    });
    return Object.assign(new Rig(o), { obj: o });
  }
  resize() {
    const w = this.host.clientWidth || 1,
      h = this.host.clientHeight || 1;
    this.R.setSize(w, h, false);
    this.C.aspect = w / h;
    this.C.updateProjectionMatrix();
  }
  drag() {
    const c = this.R.domElement;
    let d = null;
    c.style.cursor = 'grab';
    c.addEventListener('pointerdown', e => {
      d = [e.clientX, e.clientY, this.goal.yaw, this.goal.pitch];
      c.setPointerCapture(e.pointerId);
      c.style.cursor = 'grabbing';
    });
    c.addEventListener('pointermove', e => {
      if (!d) return;
      this.goal.yaw = clamp(d[2] - (e.clientX - d[0]) / 170, -1.5, 1.5);
      this.goal.pitch = clamp(d[3] + (e.clientY - d[1]) / 300, -0.25, 0.5);
    });
    const up = () => {
      d = null;
      c.style.cursor = 'grab';
    };
    c.addEventListener('pointerup', up);
    c.addEventListener('pointercancel', up);
  }
  view(yaw = 0, zoom = 1, pitch = 0) {
    this.goal = { yaw, zoom, pitch };
  }
  frame(m, k) {
    if (m.at) return m.at(clamp(k, 0, m.n - 1), REST);
    return decode(this.B, (m.o + clamp(k, 0, m.n - 1)) * CHANNELS);
  }
  sample(m, x) {
    x = clamp(x, 0, m.n - 1);
    if (m.at) return m.at(x, REST);
    const i = Math.floor(x);
    return i >= m.n - 1 ? this.frame(m, i) : mix(this.frame(m, i), this.frame(m, i + 1), x - i);
  }
  /** tokens: [{sign,text,mouth,mood}] ; opts: {question,negative,mood,loop} */
  build(tokens, o = {}) {
    const list = tokens.filter(t => this.M[t.sign]);
    const seg = [];
    let t = 0;
    if (!list.length) return null;
    const info = list.map(x => ({ x, m: x.spell ? this.core(this.M[x.sign]) : this.M[x.sign] }));
    // a hand that a sign does not use rests, or waits half-way when it is needed again
    info.forEach((q, i) => {
      q.idle = {};
      for (const [k, s] of ['L', 'R'].entries()) {
        if (q.m.u[k]) continue;
        const near = [info[i - 1], info[i + 1]].filter(n => n && n.m.u[k]);
        if (!near.length) q.idle[s] = REST[s];
        else {
          const n = near[0],
            p = this.frame(n.m, n === info[i - 1] ? n.m.e : n.m.s)[s];
          q.idle[s] = mix({ L: p, R: p, h: REST.h }, { L: REST[s], R: REST[s], h: REST.h }, 0.62).L;
        }
      }
      q.at = x => {
        const p = this.sample(q.m, x);
        for (const s in q.idle) p[s] = q.idle[s];
        return p;
      };
    });
    const dist = (a, b) =>
      Math.max(
        ...['L', 'R'].map(s =>
          Math.hypot(a[s].w[0] - b[s].w[0], a[s].w[1] - b[s].w[1], (a[s].w[2] - b[s].w[2]) * 0.5)
        )
      );
    let prev = REST;
    info.forEach((q, i) => {
      const first = q.at(q.m.s),
        d = dist(prev, first),
        n = i === 0 ? clamp(d / 3.4, 0.34, 0.62) : clamp(d / 3.9 + 0.1, 0.17, 0.46);
      seg.push({ k: 'move', a: prev, b: first, t, d: n, arc: i === 0 ? 0.05 : Math.min(0.1, d * 0.07), i });
      t += n;
      const L = Math.max(0.2, (q.m.e - q.m.s) / q.m.fps);
      seg.push({ k: 'sign', q, t, d: L, i });
      t += L;
      const last = q.at(q.m.e);
      const h = i === info.length - 1 ? 0.22 : 0.05;
      seg.push({ k: 'hold', a: last, t, d: h, i });
      t += h;
      prev = last;
    });
    const d = clamp(dist(prev, REST) / 2.8, 0.45, 0.75);
    seg.push({ k: 'move', a: prev, b: REST, t, d, arc: 0.04, i: -1 });
    t += d;
    const marks = info.map((q, i) => {
      const a = seg.find(s => s.k === 'sign' && s.i === i),
        b = seg.find(s => s.k === 'hold' && s.i === i);
      return { start: a.t, end: b.t + b.d, vis: mouthing(q.x.mouth), token: q.x };
    });
    return { seg, marks, dur: t, o, tokens: list };
  }
  play(tokens, o = {}) {
    this.tl = this.build(tokens, o);
    this.t = 0;
    this.cur = -1;
    if (!this.tl) {
      this.on('empty');
      return 0;
    }
    this.playing = true;
    this.on('play', this.tl);
    return this.tl.dur;
  }
  pause() {
    this.playing = false;
    this.on('pause');
  }
  resume() {
    if (this.tl) {
      if (this.t >= this.tl.dur) this.t = 0;
      this.playing = true;
      this.on('resume');
    }
  }
  stop() {
    this.playing = false;
    this.tl = null;
    this.from = this.pose;
    this.back = 0;
    this.on('stop');
  }
  seek(u) {
    if (this.tl) {
      this.t = clamp(u, 0, 1) * this.tl.dur;
      this.evaluate();
    }
  }
  evaluate() {
    const T = this.tl;
    if (!T) return;
    const s = T.seg.find(q => this.t < q.t + q.d) || T.seg[T.seg.length - 1],
      x = clamp((this.t - s.t) / s.d, 0, 1);
    this.pose =
      s.k === 'move'
        ? mix(s.a, s.b, ease(x), s.arc)
        : s.k === 'sign'
          ? s.q.at(s.q.m.s + x * (s.q.m.e - s.q.m.s))
          : s.a;
    const i = T.marks.findIndex(m => this.t >= m.start - 0.08 && this.t < m.end + 0.06);
    if (i !== this.cur) {
      this.cur = i;
      this.on('token', i, T);
    }
  }
  step(dt) {
    this.now += dt;
    const n = this.now;
    if (this.tl && this.playing) {
      this.t += dt * this.rate;
      if (this.t >= this.tl.dur) {
        if (this.tl.o.loop) {
          this.t = 0;
          this.cur = -1;
        } else {
          this.t = this.tl.dur;
          this.playing = false;
          this.on('end');
        }
      }
      this.evaluate();
      this.on('time', this.t / this.tl.dur);
    } else if (!this.tl && this.from) {
      this.back = Math.min(1, this.back + dt / 0.6);
      this.pose = mix(this.from, REST, ease(this.back));
      if (this.back >= 1) this.from = null;
    }
    this.expression(dt, n);
    this.life.dt = dt;
    this.rig.pose(this.pose, this.life);
    this.camera(dt);
    this.R.render(this.S, this.C);
    this.on('frame', dt);
  }
  expression(dt, n) {
    const L = this.life,
      o = this.tl?.o || {},
      on = this.tl && this.t > 0.2 && this.t < this.tl.dur - 0.35,
      k = 1 - Math.exp(-dt * 7);
    const last = this.tl && this.tl.marks.length ? this.tl.marks[this.tl.marks.length - 1] : null;
    L.breath = Math.sin(n * 1.35) * 0.7;
    L.sway = Math.sin(n * 0.43) * 0.9 + Math.sin(n * 0.77 + 1.3) * 0.5;
    const q = on && o.question,
      neg =
        on &&
        o.negative &&
        this.cur >= 0 &&
        (this.tl.marks[this.cur].token.negative || this.cur === this.tl.marks.length - 1);
    L.lean += ((q ? 2.6 : 0) - L.lean) * k;
    const see = !on && this.look ? this.look : { x: 0, y: 0 },
      slow = 1 - Math.exp(-dt * 4);
    this.gaze ??= { x: 0, y: 0 };
    this.gaze.x += (see.x - this.gaze.x) * slow;
    this.gaze.y += (see.y - this.gaze.y) * slow;
    L.nod += ((q ? 3.5 : 0) + Math.sin(n * 0.61) * 0.5 + this.gaze.y * 9 - L.nod) * k;
    L.shake +=
      ((neg ? Math.sin(n * 9) * 9 : Math.sin(n * 0.37) * 1.1 + this.gaze.x * 20) - L.shake) * (neg ? 0.45 : k);
    const g = {};
    const own = on && this.cur >= 0 ? this.M[this.tl.marks[this.cur].token.sign] : null,
      mood = on ? (this.cur >= 0 && this.tl.marks[this.cur].token.mood) || own?.mood || o.mood : null;
    if (q && o.question === 'yesno') {
      g.AK_03_BrowInnerUp = 0.75;
      g.AK_04_BrowOuterUpLeft = 0.8;
      g.AK_05_BrowOuterUpRight = 0.8;
      g.AK_21_EyeWideLeft = 0.25;
      g.AK_22_EyeWideRight = 0.25;
    } else if (q) {
      g.AK_01_BrowDownLeft = 0.62;
      g.AK_02_BrowDownRight = 0.62;
      g.AK_19_EyeSquintLeft = 0.25;
      g.AK_20_EyeSquintRight = 0.25;
    }
    if (neg) {
      g.AK_01_BrowDownLeft = 0.45;
      g.AK_02_BrowDownRight = 0.45;
    }
    if (mood === 'happy' || (!on && !mood)) {
      const s = 1.3;
      g.AK_44_MouthSmileLeft = s;
      g.AK_45_MouthSmileRight = s;
      g.AK_19_EyeSquintLeft = g.AK_20_EyeSquintRight = 0.35;
      if (!mood) {
        // at rest: open brows, so the face is friendly and not stern
        g.AK_03_BrowInnerUp = 0.12;
        g.AK_04_BrowOuterUpLeft = g.AK_05_BrowOuterUpRight = 0.1;
      }
    }
    if (on && !mood && !q && !neg) {
      // a plain statement: the face stays open
      g.AK_44_MouthSmileLeft = g.AK_45_MouthSmileRight = 0.6;
      g.AK_04_BrowOuterUpLeft = g.AK_05_BrowOuterUpRight = 0.12;
      g.AK_03_BrowInnerUp = 0.15;
    }
    if (mood === 'sad') {
      g.AK_30_MouthFrownLeft = 0.65;
      g.AK_31_MouthFrownRight = 0.65;
      g.AK_03_BrowInnerUp = 0.7;
    }
    if (mood === 'angry') {
      g.AK_01_BrowDownLeft = 0.9;
      g.AK_02_BrowDownRight = 0.9;
      g.AK_30_MouthFrownLeft = 0.3;
      g.AK_31_MouthFrownRight = 0.3;
    }
    if (n > this.nextBlink) {
      this.blink = n;
      this.nextBlink = n + 1.8 + Math.random() * 3.4;
    }
    const b = this.blink !== undefined ? clamp(1 - Math.abs(n - this.blink - 0.08) / 0.08, 0, 1) : 0;
    if (this.tl && this.cur >= 0) {
      const m = this.tl.marks[this.cur];
      if (m.vis.length) {
        const u = clamp((this.t - m.start) / Math.max(0.3, (m.end - m.start) * 0.8), 0, 0.999) * m.vis.length,
          i = Math.floor(u),
          w = Math.sin((u - i) * Math.PI);
        g[m.vis[i]] = Math.max(g[m.vis[i]] || 0, 0.25 + 0.5 * w);
      }
    }
    for (const a of new Set([...Object.keys(this.face), ...Object.keys(g)])) {
      const c = this.face[a] || 0,
        v = c + ((g[a] || 0) - c) * (a.startsWith('AA') ? 1 - Math.exp(-dt * 18) : k);
      this.face[a] = v < 0.002 ? 0 : v;
      this.rig.morph(a, this.face[a]);
    }
    this.lid = (this.lid || 0) + ((own?.face?.AK_09_EyeBlinkLeft || 0) - (this.lid || 0)) * k;
    const lid = Math.max(b, this.lid, 0.13 * (1 - (g.AK_21_EyeWideLeft || 0) * 4));
    this.rig.morph('AK_09_EyeBlinkLeft', lid);
    this.rig.morph('AK_10_EyeBlinkRight', lid);
  }
  camera(dt) {
    const k = 1 - Math.exp(-dt * 6);
    this.yaw += (this.goal.yaw - this.yaw) * k;
    this.pitch += (this.goal.pitch - this.pitch) * k;
    this.zoom += (this.goal.zoom - this.zoom) * k;
    const c = this.rig.center,
      narrow = Math.max(1, 0.92 / this.C.aspect),
      d = (this.opt.distance * narrow) / this.zoom,
      y =
        c.y -
        0.045 +
        this.opt.lift +
        (this.opt.lifts?.[this.model] || 0) -
        (this.zoom > 1 ? (this.zoom - 1) * 0.14 : 0);
    this.C.position.set(
      Math.sin(this.yaw) * Math.cos(this.pitch) * d,
      y + Math.sin(this.pitch) * d + 0.02,
      c.z + 0.05 + Math.cos(this.yaw) * Math.cos(this.pitch) * d
    );
    this.C.lookAt(0, y, c.z + 0.05);
  }
  /** Screen position (0..1) of the index fingertip of a hand while it is signing, for the ink overlay. */
  tip(side) {
    const m = this.tl && this.playing && this.cur >= 0 ? this.tl.marks[this.cur] : null;
    if (!m || !this.M[m.token.sign].u[side === 'L' ? 0 : 1]) return null;
    const b = this.rig.b[`${side}_Finger12`];
    if (!b) return null;
    V.set(0.022, 0, 0).applyMatrix4(b.matrixWorld).project(this.C);
    return { x: (V.x + 1) / 2, y: (1 - V.y) / 2 };
  }
}
const V = new THREE.Vector3();
