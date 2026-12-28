// Retargets skeleton-independent PSL motion onto a Biped character with analytic arm IK.
import * as THREE from 'three';
import { measure, sticks, closest, STICKS } from './touch.js';
const v3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z),
  q4 = () => new THREE.Quaternion(),
  D = Math.PI / 180;
const basis = (a, b) => {
  const x = a.clone().normalize(),
    y = b.clone().addScaledVector(x, -b.dot(x)).normalize(),
    z = v3().crossVectors(x, y);
  return q4().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z));
};
export const CHANNELS = 76,
  HAND = 35;
/** Decode one packed frame into a pose object. */
export function decode(a, o) {
  const hand = k => {
    const w = [a[o + k] / 8192, a[o + k + 1] / 8192, a[o + k + 2] / 8192],
      e = [a[o + k + 3] / 8192, a[o + k + 4] / 8192, a[o + k + 5] / 8192],
      q = [a[o + k + 6] / 32767, a[o + k + 7] / 32767, a[o + k + 8] / 32767, a[o + k + 9] / 32767];
    const f = new Float32Array(16),
      t = new Float32Array(9);
    for (let i = 0; i < 16; i++) f[i] = a[o + k + 10 + i] / 100;
    for (let i = 0; i < 9; i++) t[i] = a[o + k + 26 + i] / 32767;
    return { w, e, q, f, t };
  };
  // meet: how surely both hands touch each other; near: how surely a hand touches face or body
  const L = hand(0),
    R = hand(HAND);
  L.near = a[o + 74] / 100;
  R.near = a[o + 75] / 100;
  return { L, R, h: [a[o + 70] / 100, a[o + 71] / 100, a[o + 72] / 100], meet: a[o + 73] / 100 };
}
const lerp = (a, b, t) => a + (b - a) * t,
  mixA = (a, b, t) => {
    const r = new Float32Array(a.length);
    for (let i = 0; i < r.length; i++) r[i] = lerp(a[i], b[i], t);
    return r;
  };
const qa = q4(),
  qb = q4(),
  P = v3(),
  Q = v3(),
  ONE = v3(1, 1, 1);
/** Blend poses; arc lifts the mid-point of a transition slightly towards the viewer, as real arms do. */
export function mix(a, b, t, arc = 0) {
  const hand = (x, y) => {
    qa.fromArray(x.q);
    qb.fromArray(y.q);
    qa.slerp(qb, t);
    const w = mixA(x.w, y.w, t);
    w[2] += arc * 4 * t * (1 - t);
    return {
      w,
      e: mixA(x.e, y.e, t),
      q: qa.toArray(),
      f: mixA(x.f, y.f, t),
      t: mixA(x.t, y.t, t),
      near: lerp(x.near || 0, y.near || 0, t),
    };
  };
  return { L: hand(a.L, b.L), R: hand(a.R, b.R), h: mixA(a.h, b.h, t), meet: lerp(a.meet || 0, b.meet || 0, t) };
}
const NOSE = { y: 0.69, z: 0.33 }, // the recorded signer, measured from the middle of the shoulders
  CHEST = 0.27;
export class Rig {
  constructor(root) {
    this.root = root;
    this.b = {};
    this.meshes = [];
    root.traverse(o => {
      if (o.isBone) this.b[o.name.replace(/^Bip01_?/, '') || 'Root'] = o;
      if (o.isMesh && o.morphTargetInfluences) this.meshes.push(o);
    });
    root.updateMatrixWorld(true);
    this.rq = {};
    this.rp = {};
    this.wq = {};
    this.rl = {};
    for (const [n, o] of Object.entries(this.b)) {
      this.rq[n] = o.getWorldQuaternion(q4());
      this.rp[n] = o.getWorldPosition(v3());
      this.rl[n] = o.quaternion.clone();
    }
    const p = this.rp;
    this.sw = p.L_UpperArm.distanceTo(p.R_UpperArm);
    this.arm = {};
    for (const s of ['L', 'R']) {
      const S = p[s + '_UpperArm'],
        E = p[s + '_Forearm'],
        W = p[s + '_Hand'],
        mcp = [1, 2, 3, 4].map(i => p[`${s}_Finger${i}`]);
      const y = mcp
          .reduce((a, m) => a.add(m), v3())
          .multiplyScalar(0.25)
          .sub(W),
        x = mcp[0].clone().sub(mcp[3]);
      const palm = this.palm(x, y),
        inv = palm.clone().invert(),
        dorsal = s === 'L' ? 1 : -1;
      const fwd = v3(0, 0, 1),
        hinge = d => v3().crossVectors(d, fwd).normalize();
      const up = E.clone().sub(S),
        fo = W.clone().sub(E);
      const a = {
        S,
        upLen: up.length(),
        foLen: fo.length(),
        up: basis(up, hinge(up)).invert(),
        fo: basis(fo, hinge(fo)).invert(),
        palm,
        palmInv: inv,
        dorsal,
        handLen: mcp[1].distanceTo(W),
      };
      // finger rest directions inside the palm frame
      a.f = [1, 2, 3, 4].map(i =>
        [0, 1, 2].map(j => {
          const n = `${s}_Finger${i}${j || ''}`,
            c = `${s}_Finger${i}${j + 1}`;
          const from = p[n];
          let d;
          if (j < 2) d = p[c].clone().sub(from);
          else d = p[n].clone().sub(p[`${s}_Finger${i}1`]);
          d.normalize().applyQuaternion(inv);
          const hx = v3(1, 0, 0);
          return { n, q: basis(d, hx).invert(), palmQ: inv.clone().multiply(this.rq[n]) };
        })
      );
      a.t = [0, 1, 2].map(j => {
        const n = `${s}_Finger0${j || ''}`,
          from = p[n];
        let d;
        if (j < 2) d = p[`${s}_Finger0${j + 1}`].clone().sub(from);
        else d = p[n].clone().sub(p[`${s}_Finger01`]);
        d.normalize().applyQuaternion(inv);
        return { n, d, palmQ: inv.clone().multiply(this.rq[n]) };
      });
      this.arm[s] = a;
    }
    this.lastN = { L: v3(0, -1, 0), R: v3(0, 1, 0) };
    this.center = p.L_UpperArm.clone().add(p.R_UpperArm).multiplyScalar(0.5);
    // One signer unit in metres: matches hand size (palm = 0.293 shoulder widths in the reference signer) so contacts stay contacts.
    this.unit = (this.arm.L.handLen + this.arm.R.handLen) / 2 / 0.293;
    this.upY = (p.MNose.y - this.center.y) / this.unit / NOSE.y;
    // faces stand further forward or back than the signer's: hands near the face follow
    this.faceZ = (p.MNose.z - this.center.z) / this.unit - NOSE.z;
    this.skin = measure(this);
    const front = [-0.3, -0.5, -0.8].map(y => this.skin.body.at(this.center.x, this.center.y + y * this.unit));
    this.chestZ = (Math.max(...front) - this.center.z) / this.unit - CHEST;
    this.st = { L: new Float32Array(STICKS), R: new Float32Array(STICKS) };
    this.shift = v3();
    this.press = { L: 0, R: 0 };
    this.hit = {};
  }
  palm(x, y) {
    const Y = y.clone().normalize(),
      X = x.clone().addScaledVector(Y, -x.dot(Y)).normalize();
    return q4().setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, v3().crossVectors(X, Y)));
  }
  /** Set a bone's world rotation given its (already posed) parent's world rotation. */
  set(n, q) {
    const o = this.b[n];
    const pn = o.parent;
    const pq = this.wq[pn.name.replace(/^Bip01_?/, '') || 'Root'] || pn.getWorldQuaternion(q4());
    o.quaternion.copy(pq.clone().invert().multiply(q));
    this.wq[n] = q;
  }
  /** Rotate relative to the rest orientation by a world-space rotation. */
  turn(n, q) {
    this.set(n, q.clone().multiply(this.rq[n]));
  }
  pose(p, life) {
    const b = this.b;
    this.wq = {};
    const e = (x, y, z) => q4().setFromEuler(new THREE.Euler(x * D, y * D, z * D, 'YXZ'));
    const L = life || { breath: 0, sway: 0, lean: 0 };
    // torso follows the hands a little; it never stays perfectly still
    const mx = (p.L.w[0] + p.R.w[0]) / 2;
    const tw = THREE.MathUtils.clamp(mx * 7, -6, 6);
    const s1 = e(L.lean + L.breath * 0.5, tw * 0.35 + L.sway * 0.4, L.sway * 0.3),
      s2 = e(L.lean * 1.4 + L.breath, tw * 0.7 + L.sway * 0.6, L.sway * 0.45);
    this.wq.Pelvis = this.rq.Pelvis;
    this.turn('Spine', e(L.lean * 0.5, tw * 0.15, 0));
    this.turn('Spine1', s1);
    this.turn('Spine2', s2);
    this.turn('Neck', e(L.lean - p.h[1] * 0.35, tw * 0.4 + p.h[0] * 0.35, -p.h[2] * 0.3));
    this.turn('Head', e(-p.h[1] * 0.85 + L.nod, p.h[0] * 0.85 + L.shake, -p.h[2] * 0.85));
    for (const s of ['L', 'R']) {
      const up = THREE.MathUtils.clamp((p[s].w[1] + 0.35) * 13, 0, 15) + L.breath * 0.8,
        sg = s === 'L' ? 1 : -1;
      this.turn(s + '_Clavicle', s2.clone().multiply(e(0, -sg * Math.max(0, p[s].w[2] - 0.5) * 8, sg * up)));
    }
    b.Spine.updateWorldMatrix(true, true);
    this.arms(p, L.dt);
  }
  /** Directions of every finger bone for a hand pose, in world axes. */
  fingers(s, h, q) {
    const a = this.arm[s],
      o = [[]];
    for (let j = 0; j < 3; j++)
      o[0].push(
        v3(h.t[j * 3], h.t[j * 3 + 1], a.dorsal * h.t[j * 3 + 2])
          .normalize()
          .applyQuaternion(q)
      );
    for (let i = 0; i < 4; i++) {
      const sp = h.f[i * 4 + 1] * D,
        c1 = h.f[i * 4] * D,
        c2 = c1 + h.f[i * 4 + 2] * D,
        c3 = c2 + h.f[i * 4 + 3] * D;
      o.push(
        [c1, c2, c3].map(g =>
          v3(Math.sin(sp) * Math.cos(g), Math.cos(sp) * Math.cos(g), -a.dorsal * Math.sin(g)).applyQuaternion(q)
        )
      );
    }
    return o;
  }
  /** Room between a hand at T and the front of face and clothes, in metres (below 0: inside). */
  room(s, T) {
    const S = this.st[s],
      { head, body } = this.skin,
      f = this.follow;
    let g = 1;
    for (let i = 0; i < STICKS; i += 7)
      for (const k of [0, 3]) {
        P.set(S[i + k] + T.x, S[i + k + 1] + T.y, S[i + k + 2] + T.z);
        const r = S[i + 6];
        for (const [m, n] of [
          [f.head, head],
          [f.body, body],
        ]) {
          Q.copy(P).applyMatrix4(m);
          const z = n.at(Q.x, Q.y);
          if (z < -8) continue;
          const c = Q.z - r - z;
          if (c < g) g = c;
        }
      }
    return g;
  }
  /** Both wrists: at the measured place, outside the body, and touching where the signer's hands touch. */
  arms(p, dt) {
    const T = {},
      S = {},
      c = THREE.MathUtils.clamp((p.meet || 0) / 0.64, 0, 1); // a quick tap only gets to two thirds
    const m4 = n => {
      const o = this.b[n];
      return new THREE.Matrix4()
        .compose(this.rp[n], this.rq[n], ONE)
        .multiply(new THREE.Matrix4().compose(o.getWorldPosition(v3()), o.getWorldQuaternion(q4()), ONE).invert());
    };
    this.follow = { head: m4('Head'), body: m4('Spine2') };
    const mid = v3((p.L.w[0] + p.R.w[0]) / 2, (p.L.w[1] + p.R.w[1]) / 2, (p.L.w[2] + p.R.w[2]) / 2),
      M = this.place(mid);
    for (const s of ['L', 'R']) {
      const h = p[s],
        q = q4().fromArray(h.q);
      sticks(this.skin[s], q, this.fingers(s, h, q), this.st[s]);
      const W = v3(...h.w);
      T[s] = this.place(W);
      // hands that touch keep their distance from each other, whatever the size of the body
      if (c) T[s].lerp(W.sub(mid).multiplyScalar(this.unit).add(M), c);
      S[s] = this.b[s + '_UpperArm'].getWorldPosition(v3());
    }
    for (const s of ['L', 'R']) {
      const g = this.room(s, T[s]),
        z = g < 0 ? Math.min(-g, 0.16) : -Math.min(g, 0.17) * (p[s].near || 0);
      this.press[s] += (z - this.press[s]) * (dt ? 1 - Math.exp(-dt * (z > this.press[s] ? 40 : 18)) : 1);
      T[s].z += this.press[s];
      this.limit(s, T[s], S[s]);
    }
    const both = T.L.distanceTo(T.R) < 0.4;
    if (both) {
      const d0 = T.R.clone().sub(T.L),
        d = d0.clone(),
        o = this.hit;
      for (let i = 0; i < 9; i++) {
        closest(this.st.L, this.st.R, d, o);
        const want = o.gap > 0 ? (c > 0 ? -o.gap - 0.001 : 0) : o.gap < -0.004 ? -o.gap - 0.003 : 0;
        if (Math.abs(want) < 0.0008) break;
        if (o.l > 0.002) d.addScaledVector(P.set(o.x, o.y, o.z).multiplyScalar(1 / o.l), want);
        else d.z += Math.sign(d0.z || 1) * want;
      }
      d.sub(d0);
      const pull = d.length();
      if (pull > 0.13) d.multiplyScalar(0.13 / pull);
      if (o.gap > -0.004 && c < 1 && this.gap0(d0) > 0) d.multiplyScalar(c);
      const k = dt ? 1 - Math.exp(-dt * 22) : 1;
      this.shift.lerp(d, k);
    } else this.shift.multiplyScalar(dt ? Math.exp(-dt * 12) : 0);
    T.R.addScaledVector(this.shift, 0.5);
    T.L.addScaledVector(this.shift, -0.5);
    // meeting must not push a hand into the clothes: both come forward together
    if (both) {
      const g = Math.min(this.room('L', T.L), this.room('R', T.R));
      if (g < 0)
        for (const s of ['L', 'R'])
          T[s].z +=
            Math.min(-g, 0.12) * Math.max(c, s === 'L' ? +(this.room('L', T.L) < 0) : +(this.room('R', T.R) < 0));
    }
    for (const s of ['L', 'R']) this.reach(s, p[s], T[s], S[s]);
  }
  gap0(d) {
    return closest(this.st.L, this.st.R, d, {}).gap;
  }
  /** Keep a wrist within the length of the arm. */
  limit(s, T, S) {
    const a = this.arm[s],
      d = P.copy(T).sub(S),
      l = d.length(),
      n = THREE.MathUtils.clamp(l, Math.abs(a.upLen - a.foLen) + 0.02, (a.upLen + a.foLen) * 0.995);
    if (n !== l) T.copy(S).addScaledVector(d, n / l);
  }
  place(w) {
    const st = THREE.MathUtils.smoothstep,
      up = st(w.y, -0.1, 0.35),
      chest = (1 - up) * st(w.y, -1.75, -1.15) * (1 - st(Math.abs(w.x), 0.55, 1.1));
    return v3(w.x, w.y * (w.y > 0 ? this.upY : 1), w.z + up * this.faceZ + chest * this.chestZ)
      .multiplyScalar(this.unit)
      .add(this.center);
  }
  reach(s, h, T, S) {
    const a = this.arm[s],
      sg = s === 'L' ? 1 : -1,
      sw = this.unit,
      hq = q4().fromArray(h.q),
      E0 = this.place(v3(...h.e));
    const d = T.clone().sub(S);
    let L = d.length();
    const max = (a.upLen + a.foLen) * 0.995,
      min = Math.abs(a.upLen - a.foLen) + 0.02;
    L = THREE.MathUtils.clamp(L, min, max);
    d.normalize();
    T.copy(S).addScaledVector(d, L);
    const pole = E0.clone().sub(S);
    pole.addScaledVector(d, -pole.dot(d));
    const def = v3(sg * 0.45, -1, -0.15);
    def.addScaledVector(d, -def.dot(d)).normalize();
    const pl = pole.length() / sw;
    pole.normalize().lerp(def, THREE.MathUtils.clamp(1 - pl / 0.22, 0, 1) * 0.85 + 0.15);
    pole.addScaledVector(d, -pole.dot(d)).normalize();
    const c = THREE.MathUtils.clamp((a.upLen ** 2 + L * L - a.foLen ** 2) / (2 * a.upLen * L), -1, 1),
      E = S.clone()
        .addScaledVector(d, a.upLen * c)
        .addScaledVector(pole, a.upLen * Math.sqrt(1 - c * c));
    const u = E.clone().sub(S).normalize(),
      f = T.clone().sub(E).normalize();
    const n = v3().crossVectors(u, f);
    if (n.length() < 0.05) n.copy(this.lastN[s]);
    else {
      n.normalize();
      this.lastN[s].copy(n);
    }
    this.set(
      s + '_UpperArm',
      basis(u, n)
        .multiply(a.up)
        .multiply(this.rq[s + '_UpperArm'])
    );
    // hand orientation, then share its twist with the forearm (radius/ulna rotation)
    const palmQ = hq.clone(),
      handQ = palmQ
        .clone()
        .multiply(a.palmInv)
        .multiply(this.rq[s + '_Hand']);
    const fq = basis(f, n)
      .multiply(a.fo)
      .multiply(this.rq[s + '_Forearm']);
    const relRest = this.rq[s + '_Forearm']
        .clone()
        .invert()
        .multiply(this.rq[s + '_Hand']),
      want = handQ.clone().multiply(relRest.clone().invert()),
      del = want.multiply(fq.clone().invert());
    const pr = v3(del.x, del.y, del.z).dot(f);
    let ang = 2 * Math.atan2(pr, del.w);
    if (ang > Math.PI) ang -= 2 * Math.PI;
    if (ang < -Math.PI) ang += 2 * Math.PI;
    this.set(
      s + '_Forearm',
      q4()
        .setFromAxisAngle(f, THREE.MathUtils.clamp(ang * 0.6, -1.5, 1.5))
        .multiply(fq)
    );
    this.set(s + '_Hand', handQ);
    const x = v3(1, 0, 0);
    for (let i = 0; i < 4; i++) {
      const m = h.f[i * 4] * D,
        sp = h.f[i * 4 + 1] * D,
        c1 = m,
        c2 = m + h.f[i * 4 + 2] * D,
        c3 = c2 + h.f[i * 4 + 3] * D;
      const hx = v3(Math.cos(sp), -Math.sin(sp), 0);
      [c1, c2, c3].forEach((g, j) => {
        const r = a.f[i][j];
        const dir = v3(Math.sin(sp) * Math.cos(g), Math.cos(sp) * Math.cos(g), -a.dorsal * Math.sin(g));
        this.set(r.n, palmQ.clone().multiply(basis(dir, hx)).multiply(r.q).multiply(r.palmQ));
      });
    }
    let acc = q4();
    for (let j = 0; j < 3; j++) {
      const r = a.t[j],
        t = v3(h.t[j * 3], h.t[j * 3 + 1], a.dorsal * h.t[j * 3 + 2]).normalize();
      const cur = r.d.clone().applyQuaternion(acc);
      acc = q4().setFromUnitVectors(cur, t).multiply(acc);
      this.set(r.n, palmQ.clone().multiply(acc).multiply(r.palmQ));
    }
  }
  morph(name, v) {
    for (const m of this.meshes) {
      const i = m.morphTargetDictionary[name];
      if (i !== undefined) m.morphTargetInfluences[i] = v;
    }
  }
}
