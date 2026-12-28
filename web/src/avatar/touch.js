// Makes hands really touch: every character's own hand thickness, face and clothes are measured from its 3D model.
import * as THREE from 'three';
const v3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z),
  CELL = 0.01,
  NX = 90,
  NY = 130;
const at = (a, q) => {
  a.sort((x, y) => x - y);
  return a.length ? a[Math.min(a.length - 1, Math.floor(q * a.length))] : 0;
};
/** How far the front of a body part reaches towards the viewer, on a grid of one centimetre. */
class Front {
  constructor(x, y) {
    this.x = x;
    this.y = y;
    this.z = new Float32Array(NX * NY).fill(-9);
  }
  triangle(a, b, c) {
    const u = p => (p.x - this.x) / CELL,
      v = p => (p.y - this.y) / CELL,
      [ax, ay, bx, by, cx, cy] = [u(a), v(a), u(b), v(b), u(c), v(c)],
      d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    const x0 = Math.max(0, Math.ceil(Math.min(ax, bx, cx) - 0.5)),
      x1 = Math.min(NX - 1, Math.floor(Math.max(ax, bx, cx) + 0.5)),
      y0 = Math.max(0, Math.ceil(Math.min(ay, by, cy) - 0.5)),
      y1 = Math.min(NY - 1, Math.floor(Math.max(ay, by, cy) + 0.5));
    for (let j = y0; j <= y1; j++)
      for (let i = x0; i <= x1; i++) {
        let k = Math.abs(d) < 1e-9 ? 1 / 3 : ((by - cy) * (i - cx) + (cx - bx) * (j - cy)) / d,
          l = Math.abs(d) < 1e-9 ? 1 / 3 : ((cy - ay) * (i - cx) + (ax - cx) * (j - cy)) / d;
        const m = 1 - k - l;
        if (k < -0.6 || l < -0.6 || m < -0.6) continue;
        k = Math.min(1, Math.max(0, k));
        l = Math.min(1 - k, Math.max(0, l));
        const z = k * a.z + l * b.z + (1 - k - l) * c.z,
          n = j * NX + i;
        if (z > this.z[n]) this.z[n] = z;
      }
  }
  at(x, y) {
    const u = (x - this.x) / CELL,
      v = (y - this.y) / CELL,
      i = Math.floor(u),
      j = Math.floor(v);
    if (i < 0 || j < 0 || i >= NX - 1 || j >= NY - 1) return -9;
    const n = j * NX + i,
      a = this.z[n],
      b = this.z[n + 1],
      c = this.z[n + NX],
      d = this.z[n + NX + 1],
      m = Math.max(a, b, c, d);
    if (m < -8) return -9;
    // between the measured points, without steps; a missing corner counts as the highest one
    const f = q => (q < -8 ? m : q),
      x1 = u - i,
      y1 = v - j;
    return (f(a) * (1 - x1) + f(b) * x1) * (1 - y1) + (f(c) * (1 - x1) + f(d) * x1) * y1;
  }
}
/** Reads the skin of a character once: thickness of fingers and palms, and the front of head and body. */
export function measure(rig) {
  const { rp, arm, center } = rig,
    x = center.x - (NX * CELL) / 2,
    head = new Front(x, center.y - 0.15),
    body = new Front(x, center.y - 0.95),
    hand = { L: {}, R: {} };
  rig.root.traverse(m => {
    if (!m.isSkinnedMesh) return;
    const g = m.geometry,
      I = g.attributes.skinIndex,
      K = g.attributes.skinWeight,
      names = m.skeleton.bones.map(b => b.name.replace(/^Bip01_?/, '')),
      n = g.attributes.position.count,
      P = new Array(n),
      B = new Array(n);
    for (let i = 0; i < n; i++) {
      P[i] = m.getVertexPosition(i, v3()).applyMatrix4(m.matrixWorld);
      let w = -1;
      for (let k = 0; k < 4; k++)
        if (K.getComponent(i, k) > w) {
          w = K.getComponent(i, k);
          B[i] = names[I.getComponent(i, k)];
        }
      const f = /^([LR])_(Hand|Finger\d+)$/.exec(B[i]);
      if (f) (hand[f[1]][f[2]] ??= []).push(P[i]);
    }
    const kind = B.map(b =>
      /^[LR]_(Hand|Finger|Fore|Upper|Thigh|Calf|Foot|Toe)/.test(b)
        ? 0
        : /^(Spine|Pelvis|[LR]_Clav|Root|$)/.test(b)
          ? 1
          : 2
    );
    const ix = g.index,
      t = ix ? ix.count : n;
    for (let i = 0; i < t; i += 3) {
      const [a, b, c] = [0, 1, 2].map(k => (ix ? ix.getX(i + k) : i + k));
      if (!kind[a] || !kind[b] || !kind[c]) continue;
      (Math.max(kind[a], kind[b], kind[c]) === 2 ? head : body).triangle(P[a], P[b], P[c]);
    }
  });
  const o = { head, body };
  for (const s of ['L', 'R']) {
    const a = arm[s],
      W = rp[s + '_Hand'],
      inP = v => v.clone().sub(W).applyQuaternion(a.palmInv),
      H = hand[s],
      list = [];
    const palm = (H.Hand || []).map(v => inP(v)).filter(v => v.y > a.handLen * 0.3 && v.y < a.handLen * 1.1),
      z0 = at(
        palm.map(v => v.z),
        0.06
      ),
      z1 = at(
        palm.map(v => v.z),
        0.94
      ),
      r = Math.min((z1 - z0) / 2, a.handLen * 0.15), // sleeves and the ball of the thumb do not count
      flat = Math.max(-0.05, Math.min(0.05, (z0 + z1) / 2 / a.handLen)) * a.handLen;
    const root = [];
    for (let i = 0; i < 5; i++) {
      const seg = [];
      for (let j = 0; j < 3; j++) {
        const n = `Finger${i}${j || ''}`,
          A = rp[`${s}_${n}`],
          C = j < 2 ? rp[`${s}_Finger${i}${j + 1}`] : null,
          d = (C ? C.clone().sub(A) : A.clone().sub(rp[`${s}_Finger${i}1`])).normalize(),
          skin = (H[n] || []).map(v => {
            const q = v.clone().sub(A),
              u = q.dot(d);
            return [u, q.addScaledVector(d, -u).length()];
          }),
          rad =
            at(
              skin.filter(q => q[0] > 0).map(q => q[1]),
              0.5
            ) || 0.008,
          tip = at(
            skin.map(q => q[0]),
            0.98
          );
        seg.push({ len: C ? C.distanceTo(A) : Math.max(0.008, tip - rad), r: rad });
      }
      root.push(inP(rp[`${s}_Finger${i}`]));
      list.push(seg);
    }
    o[s] = { root, seg: list, palm: { r, z: flat } };
  }
  return o;
}
/** The hand as 19 rounded sticks, measured from the wrist. Each one: start xyz, end xyz, radius. */
export function sticks(skin, q, dir, out) {
  let n = 0;
  const put = (a, b, r) => {
    out[n++] = a.x;
    out[n++] = a.y;
    out[n++] = a.z;
    out[n++] = b.x;
    out[n++] = b.y;
    out[n++] = b.z;
    out[n++] = r;
  };
  const a = v3(),
    b = v3();
  for (let i = 0; i < 5; i++) {
    a.copy(skin.root[i]).applyQuaternion(q);
    if (i) {
      b.set(skin.root[i].x * 0.55, skin.root[i].y * 0.25, skin.palm.z).applyQuaternion(q);
      const e = v3(skin.root[i].x, skin.root[i].y * 0.95, skin.palm.z).applyQuaternion(q);
      put(b, e, skin.palm.r);
    }
    for (let j = 0; j < 3; j++) {
      b.copy(a).addScaledVector(dir[i][j], skin.seg[i][j].len);
      put(a, b, skin.seg[i][j].r);
      a.copy(b);
    }
  }
  return out;
}
export const STICKS = 19 * 7;
/** The two places where the hands are closest. R is moved by d. Returns gap in metres and the direction from L to R. */
export function closest(L, R, d, o) {
  let best = 1e9;
  for (let i = 0; i < STICKS; i += 7) {
    const px = L[i],
      py = L[i + 1],
      pz = L[i + 2],
      ux = L[i + 3] - px,
      uy = L[i + 4] - py,
      uz = L[i + 5] - pz,
      a = ux * ux + uy * uy + uz * uz;
    for (let j = 0; j < STICKS; j += 7) {
      const wx = px - R[j] - d.x,
        wy = py - R[j + 1] - d.y,
        wz = pz - R[j + 2] - d.z,
        vx = R[j + 3] - R[j],
        vy = R[j + 4] - R[j + 1],
        vz = R[j + 5] - R[j + 2],
        c = vx * vx + vy * vy + vz * vz,
        b = ux * vx + uy * vy + uz * vz,
        e = ux * wx + uy * wy + uz * wz,
        f = vx * wx + vy * wy + vz * wz,
        q = a * c - b * b;
      let s = q > 1e-12 ? (b * f - c * e) / q : 0;
      s = s < 0 ? 0 : s > 1 ? 1 : s;
      let t = c > 1e-12 ? (b * s + f) / c : 0;
      if (t < 0 || t > 1) {
        t = t < 0 ? 0 : 1;
        s = a > 1e-12 ? (b * t - e) / a : 0;
        s = s < 0 ? 0 : s > 1 ? 1 : s;
      }
      const x = vx * t - wx - ux * s,
        y = vy * t - wy - uy * s,
        z = vz * t - wz - uz * s,
        l = Math.sqrt(x * x + y * y + z * z),
        g = l - L[i + 6] - R[j + 6];
      if (g < best) {
        best = g;
        o.l = l;
        o.x = x;
        o.y = y;
        o.z = z;
      }
    }
  }
  o.gap = best;
  return o;
}
