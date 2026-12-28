// Hand movement drawn as calligraphy: a broad pen nib held at a fixed angle, like the qalam used for Urdu.
import { calm } from './ui.js';
export const INK = { L: '#ffc94d', R: '#ffffff' };
const NIB = -0.72,
  COS = Math.cos(NIB),
  SIN = Math.sin(NIB);
export class Ink {
  /** @param host element that the strokes cover; @param o {life: seconds a stroke stays, size: nib width as a share of the host height} */
  constructor(host, o = {}) {
    this.host = host;
    this.o = { life: 1.5, size: 0.026, ...o };
    this.c = document.createElement('canvas');
    this.c.className = 'ink';
    this.c.setAttribute('aria-hidden', 'true');
    host.append(this.c);
    this.x = this.c.getContext('2d');
    this.S = { L: [], R: [] };
    this.fly = [];
    this.keep = [];
    this.now = 0;
    this.last = performance.now();
    this.ro = new ResizeObserver(() => this.fit());
    this.ro.observe(host);
    this.fit();
    this.wake();
  }
  /** Draws until there is nothing left to draw: an empty canvas costs time on a small laptop. */
  wake() {
    if (this.raf || this.dead) return;
    const loop = n => {
      this.draw(n);
      this.raf =
        this.S.L.length || this.S.R.length || this.fly.length || this.dirty ? requestAnimationFrame(loop) : 0;
    };
    this.raf = requestAnimationFrame(loop);
  }
  dispose() {
    this.dead = true;
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
    this.c.remove();
  }
  fit() {
    const d = Math.min(2, devicePixelRatio || 1);
    this.w = this.host.clientWidth || 1;
    this.h = this.host.clientHeight || 1;
    this.c.width = this.w * d;
    this.c.height = this.h * d;
    this.x.setTransform(d, 0, 0, d, 0, 0);
  }
  /** Add a point in 0..1 coordinates. `null` lifts the pen. */
  add(side, p, t = performance.now() / 1000) {
    const S = this.S[side],
      l = S[S.length - 1];
    if (!p) {
      if (l && !l.up) S.push({ up: true, t });
      return;
    }
    let x = p.x * this.w,
      y = p.y * this.h;
    if (l && !l.up) {
      const g = Math.hypot(x - l.x, y - l.y);
      if (g > this.h * 0.42) {
        S.push({ up: true, t });
      } else {
        x = l.x + (x - l.x) * 0.62;
        y = l.y + (y - l.y) * 0.62;
        if (g < 1.2) return;
      }
    }
    const q = { x, y, t, side };
    S.push(q);
    this.wake();
    this.keep.push(q);
    if (this.keep.length > 900) this.keep.splice(0, 300);
  }
  clear() {
    this.S = { L: [], R: [] };
    this.keep = [];
    this.wake();
  }
  /** Send the strokes written between two moments (seconds) into an element, e.g. the word they became. */
  settle(target, from = -1e9, to = 1e9, ms = 720) {
    const pts = this.keep.filter(q => q.t >= from && q.t <= to);
    if (!target) return Promise.resolve();
    if (calm() || pts.length < 6) {
      target.classList.add('in');
      return Promise.resolve();
    }
    const a = this.host.getBoundingClientRect(),
      b = target.getBoundingClientRect(),
      xs = pts.map(q => q.x),
      ys = pts.map(q => q.y),
      x0 = Math.min(...xs),
      y0 = Math.min(...ys),
      w = Math.max(30, Math.max(...xs) - x0),
      hh = Math.max(30, Math.max(...ys) - y0),
      k = Math.min((b.width * 0.8) / w, (b.height * 0.7) / hh),
      cx = b.left - a.left + b.width / 2,
      cy = b.top - a.top + b.height / 2;
    // draw outside the host too: a fixed canvas that lives only for this flight
    return new Promise(done => {
      this.fly.push({
        pts: pts.map(q => ({ ...q, X: cx + (q.x - x0 - w / 2) * k, Y: cy + (q.y - y0 - hh / 2) * k })),
        t: performance.now(),
        ms,
        target,
        done,
      });
      this.S = { L: this.S.L.filter(q => q.t > to), R: this.S.R.filter(q => q.t > to) };
      if (!this.sky) {
        this.sky = document.createElement('canvas');
        this.sky.className = 'sky';
        this.sky.setAttribute('aria-hidden', 'true');
        document.body.append(this.sky);
      }
      this.wake();
    });
  }
  stroke(c, P, color, size, alpha) {
    c.fillStyle = color;
    for (let i = 1; i < P.length; i++) {
      const a = P[i - 1],
        b = P[i];
      if (a.up || b.up || a.side !== b.side) continue;
      const w = size * (b.k ?? 1),
        v = size * (a.k ?? 1),
        g = Math.min(1, alpha(b));
      if (g <= 0.01) continue;
      c.globalAlpha = g;
      c.beginPath();
      c.moveTo(a.x - COS * v, a.y - SIN * v);
      c.lineTo(b.x - COS * w, b.y - SIN * w);
      c.lineTo(b.x + COS * w, b.y + SIN * w);
      c.lineTo(a.x + COS * v, a.y + SIN * v);
      c.closePath();
      c.fill();
    }
    c.globalAlpha = 1;
  }
  draw(n) {
    const now = n / 1000,
      c = this.x;
    c.clearRect(0, 0, this.w, this.h);
    const s = (this.h * this.o.size) / 2;
    for (const k of ['L', 'R']) {
      const S = this.S[k];
      while (S.length && now - S[0].t > this.o.life) S.shift();
      if (!S.length) continue;
      S.forEach((q, i) => {
        if (!q.up) {
          const b = S[i - 1],
            f = S[i + 1];
          q.k = (!b || b.up ? 0.25 : 1) * (f && f.up ? 0.35 : 1);
        }
      });
      this.stroke(c, S, INK[k], s, q => Math.max(0, 1 - (now - q.t) / this.o.life) ** 0.8 * 0.95);
    }
    if (this.fly.length || this.dirty) {
      const K = this.sky,
        d = Math.min(2, devicePixelRatio || 1),
        W = innerWidth,
        H = innerHeight;
      if (K.width !== Math.round(W * d) || K.height !== Math.round(H * d)) {
        K.width = Math.round(W * d);
        K.height = Math.round(H * d);
      }
      const g = K.getContext('2d'),
        r = this.host.getBoundingClientRect();
      g.setTransform(d, 0, 0, d, 0, 0);
      g.clearRect(0, 0, W, H);
      g.translate(r.left, r.top);
      this.fly = this.fly.filter(f => {
        const u = Math.min(1, (n - f.t) / f.ms),
          N = f.pts.length;
        const P = f.pts.map((q, i) => {
          const v = Math.min(1, Math.max(0, u * 1.5 - (0.5 * i) / N)),
            e = v < 0.5 ? 4 * v * v * v : 1 - (-2 * v + 2) ** 3 / 2,
            l = Math.sin(Math.PI * e) * 26;
          return { x: q.x + (q.X - q.x) * e, y: q.y + (q.Y - q.y) * e - l, side: q.side, k: 1 - 0.62 * e, e };
        });
        for (const k of ['L', 'R'])
          this.stroke(
            g,
            P.map(p => (p.side === k ? p : { up: true })),
            k === 'L' ? '#e39a10' : document.documentElement.dataset.theme === 'night' ? '#dfe8ff' : '#2439a3',
            s,
            () => (u < 0.86 ? 0.95 : 0.95 * (1 - (u - 0.86) / 0.14))
          );
        if (u > 0.72) f.target.classList.add('in');
        if (u >= 1) {
          f.done();
          return false;
        }
        return true;
      });
      this.dirty = this.fly.length > 0;
    }
  }
}
