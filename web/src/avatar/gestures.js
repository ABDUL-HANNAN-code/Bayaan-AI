// Everyday gestures for words that the PSL dictionary does not contain (thank you, eat, sleep ...).
// They are drawn here with key frames and are shown to the user as gestures, never as dictionary signs.
import * as THREE from 'three';
import { mix } from './rig.js';
const v = a => new THREE.Vector3(...a),
  FPS = 30,
  ease = t => t * t * (3 - 2 * t);
/** A hand from its wrist, elbow, finger direction y and palm direction n (signer's right hand; mirrored for the left). */
export function hand(side, { w, e, y, n, f, t }) {
  const m = side === 'L' ? -1 : 1,
    Y = v(y).normalize(),
    X = new THREE.Vector3().crossVectors(Y, v(n)).normalize();
  Y.x *= m;
  X.x *= m;
  const q = new THREE.Quaternion().setFromRotationMatrix(
    new THREE.Matrix4().makeBasis(X, Y, new THREE.Vector3().crossVectors(X, Y))
  );
  return {
    w: Float32Array.from([w[0] * m, w[1], w[2]]),
    e: Float32Array.from([e[0] * m, e[1], e[2]]),
    q: q.toArray(),
    f: Float32Array.from(f),
    t: Float32Array.from(t),
  };
}
const four = (a, b = a, c = b, d = c) => [...a, ...b, ...c, ...d],
  CLOSED = [82, 0, 96, 58],
  OPEN = [5, 0, 5, 3];
const ACROSS = [0.55, 0.55, -0.6, 0.05, 0.75, -0.66, -0.45, 0.6, -0.66];
export const SHAPES = {
  flat: {
    f: four([4, 2, 5, 3], [4, 0, 5, 3], [5, -1, 5, 3], [6, -3, 6, 3]),
    t: [0.5, 0.85, -0.12, 0.34, 0.93, -0.1, 0.26, 0.96, -0.08],
  },
  wave: {
    f: four([4, 7, 6, 4], [4, 2, 6, 4], [4, -4, 6, 4], [4, -10, 6, 4]),
    t: [0.72, 0.68, -0.12, 0.62, 0.78, -0.1, 0.55, 0.83, -0.1],
  },
  fist: { f: four(CLOSED), t: ACROSS },
  point: { f: four(OPEN, CLOSED, CLOSED, CLOSED), t: ACROSS },
  bunch: {
    f: four([58, -4, 14, 8], [60, 0, 14, 8], [60, 4, 15, 8], [60, 9, 18, 9]),
    t: [0.34, 0.52, -0.78, 0.1, 0.62, -0.78, -0.04, 0.74, -0.67],
  },
  phone: { f: four(CLOSED, CLOSED, CLOSED, [4, -14, 5, 3]), t: [0.93, 0.35, -0.05, 0.96, 0.28, 0, 0.97, 0.24, 0] },
  thumb: { f: four(CLOSED), t: [0.88, 0.45, -0.12, 0.97, 0.22, -0.02, 0.99, 0.1, 0] },
  pinch: {
    f: four([52, 0, 44, 18], [62, 0, 58, 30], [72, 0, 74, 44], [78, 0, 82, 50]),
    t: [0.5, 0.6, -0.62, 0.2, 0.78, -0.6, 0.05, 0.88, -0.47],
  },
  cup: {
    f: four([34, 1, 42, 24], [36, 0, 44, 24], [38, -1, 46, 26], [40, -3, 48, 26]),
    t: [0.62, 0.36, -0.7, 0.45, 0.62, -0.64, 0.3, 0.78, -0.55],
  },
};
const H = (w, e, y, n, shape) => ({ w, e, y, n, ...SHAPES[shape] });
/** keys: [seconds, right hand, left hand (written as a right hand, mirrored), head yaw/pitch/roll] */
function gesture(keys, extra = {}) {
  const K = keys.map(([t, R, L, h]) => ({
      t,
      p: { R: R ? hand('R', R) : null, L: L ? hand('L', L) : null, h: Float32Array.from(h || [0, 0, 0]) },
    })),
    dur = K[K.length - 1].t,
    n = Math.round(dur * FPS) + 1;
  const at = (x, rest) => {
    const s = Math.min(dur, Math.max(0, x / FPS));
    let i = K.findIndex(k => k.t >= s);
    if (i < 1) i = 1;
    const a = K[i - 1],
      b = K[i],
      u = ease((s - a.t) / (b.t - a.t || 1)),
      fill = p => ({ R: p.R || rest.R, L: p.L || rest.L, h: p.h });
    return mix(fill(a.p), fill(b.p), u);
  };
  return { n, s: 0, e: n - 1, fps: FPS, u: [keys[0][2] ? 1 : 0, keys[0][1] ? 1 : 0], at, gesture: true, ...extra };
}
const mouth = (dy = 0, dz = 0) =>
  H([-0.37 + dy * 0.5, 0.44 + dy, 0.6 + dz], [-0.86, -0.3, 0.26], [0.55, 0.62, -0.12], [0.8, -0.1, -0.52], 'bunch');
const glass = (up, tilt) =>
  H([-0.36, 0.27 + up, 0.52], [-0.84, -0.4, 0.22], [0.62, -0.12 + tilt * 0.45, 0.76], [0.8, -0.05, -0.6], 'cup');
const doors = (x, ny, nx) => H([-x, -0.3, 0.62], [-0.78, -0.8, 0.12], [0.03, 1, 0.1], [nx, 0, ny], 'flat');
const wide = (x, s = 'cup') => H([-x, -0.28, 0.58], [-0.82, -0.8, 0.08], [0.1, 0.35, 0.93], [1, 0.05, -0.1], s);
const page = H([-0.46, -0.66, 0.46], [-0.74, -0.78, -0.1], [0.8, 0.05, 0.6], [-0.1, 0.97, 0.25], 'flat');
const pen = (x, y) => H([x, y, 0.66], [-0.7, -0.74, 0.14], [0.35, -0.72, 0.6], [0.62, -0.35, -0.7], 'pinch');
const ear = H([-0.58, 0.24, 0.2], [-0.82, -0.48, 0.12], [0.62, 0.76, -0.18], [0.55, -0.3, -0.78], 'point'),
  lips = H([-0.4, 0.17, 0.56], [-0.78, -0.56, 0.18], [0.66, 0.62, -0.42], [0.45, 0.12, -0.88], 'point');
const heart = H([-0.2, -0.44, 0.7], [-0.88, -0.62, 0.16], [0.93, 0.33, -0.16], [-0.12, -0.1, -1], 'flat');
const cheek = H([-0.4, 0.1, 0.24], [-0.74, -0.62, 0.16], [0.16, 0.98, -0.12], [0.97, -0.14, 0.1], 'flat');
const call = H([-0.47, 0.33, 0.22], [-0.8, -0.5, 0.16], [0.3, -0.42, 0.86], [0.94, 0.1, -0.28], 'phone');
const good = H([-0.52, -0.28, 0.56], [-0.76, -0.82, 0.1], [0.42, 0.05, 0.9], [0.9, 0.02, -0.42], 'thumb');
export const GESTURES = {
  '<thanks>': gesture(
    [
      [0, heart, null, [0, 0, 0]],
      [0.35, heart, null, [0, -13, 0]],
      [0.75, heart, null, [0, -13, 0]],
      [1.1, heart, null, [0, -1, 0]],
    ],
    { mood: 'happy' }
  ),
  '<eat>': gesture([
    [0, mouth(-0.14, 0.1)],
    [0.24, mouth()],
    [0.46, mouth(-0.13, 0.09)],
    [0.7, mouth()],
    [0.92, mouth(-0.1, 0.06)],
  ]),
  '<drink>': gesture([
    [0, glass(-0.1, 0), null, [0, 0, 0]],
    [0.4, glass(0.05, 0.55), null, [0, 5, 0]],
    [0.8, glass(0.1, 0.95), null, [0, 8, 0]],
    [1.05, glass(0.02, 0.4), null, [0, 2, 0]],
  ]),
  '<sleep>': gesture(
    [
      [0, cheek, null, [0, 0, -2]],
      [0.4, cheek, null, [0, -3, -15]],
      [1.15, cheek, null, [0, -4, -16]],
    ],
    { face: { AK_09_EyeBlinkLeft: 1, AK_10_EyeBlinkRight: 1 } }
  ),
  '<phone>': gesture([
    [0, call, null, [0, 0, -3]],
    [0.5, call, null, [-3, 0, -6]],
    [1, call, null, [0, 0, -4]],
  ]),
  '<open>': gesture([
    [0, doors(0.2, 1, 0.05), doors(0.2, 1, 0.05)],
    [0.18, doors(0.2, 1, 0.05), doors(0.2, 1, 0.05)],
    [0.75, doors(0.74, 0.15, 1), doors(0.74, 0.15, 1)],
    [0.95, doors(0.76, 0.1, 1), doors(0.76, 0.1, 1)],
  ]),
  '<write>': gesture([
    [0, pen(-0.24, -0.36), page],
    [0.16, pen(-0.16, -0.31), page],
    [0.32, pen(-0.09, -0.37), page],
    [0.48, pen(-0.01, -0.31), page],
    [0.64, pen(0.06, -0.37), page],
    [0.8, pen(0.13, -0.32), page],
    [1, pen(0.2, -0.36), page],
  ]),
  '<big>': gesture([
    [0, wide(0.24), wide(0.24)],
    [0.65, wide(0.86), wide(0.86)],
    [0.95, wide(0.88), wide(0.88)],
  ]),
  '<small>': gesture([
    [0, wide(0.44, 'flat'), wide(0.44, 'flat')],
    [0.55, wide(0.17, 'flat'), wide(0.17, 'flat')],
    [0.72, wide(0.21, 'flat'), wide(0.21, 'flat')],
    [0.92, wide(0.17, 'flat'), wide(0.17, 'flat')],
  ]),
  '<deaf>': gesture([
    [0, ear],
    [0.34, ear],
    [0.78, lips],
    [1.1, lips],
  ]),
  '<yes>': gesture(
    [
      [0, good, null, [0, 0, 0]],
      [0.22, good, null, [0, -14, 0]],
      [0.44, good, null, [0, 2, 0]],
      [0.66, good, null, [0, -13, 0]],
      [0.95, good, null, [0, 0, 0]],
    ],
    { mood: 'happy' }
  ),
};
