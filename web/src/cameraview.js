// Camera picture with the ink of the hands on top. Used by translation, practice and "my signs".
import { h, icon, calm } from './ui.js';
import { Camera } from './camera.js';
import { Live } from './api.js';
import { Ink } from './ink.js';
export class CameraView {
  constructor(on, o = {}) {
    this.on = on;
    this.o = o;
    this.v = h('video', { muted: true, playsinline: true, 'aria-label': 'Your camera picture' });
    this.hint = h('div.hint');
    this.state = h('div.state', { role: 'status' }, h('i'), h('span', 'Camera off'));
    this.idle = h(
      'div.idle',
      h('p', o.invite || 'Start the camera, then sign with your head, shoulders and hands in the picture.'),
      h('button.primary.big', { type: 'button', onclick: () => this.start() }, icon('cam'), h('span', 'Start camera'))
    );
    this.box = h('div.camera', this.v, this.hint, this.state, this.idle, h('i.frame', { 'aria-hidden': 'true' }));
    this.ink = new Ink(this.box, { life: 1.6, size: 0.03 });
    this.cam = new Camera(this.v);
    this.live = new Live(m => this.message(m));
    this.lost = 0;
    this.rest = () => false; // true: the picture is shown, but nobody has to read it now
  }
  async start() {
    this.idle.classList.add('busy');
    try {
      await this.cam.start();
    } catch (e) {
      this.idle.classList.remove('busy');
      this.idle.querySelector('p').textContent = e.message;
      return false;
    }
    this.box.classList.add('on');
    this.idle.classList.remove('busy');
    this.live.start();
    this.setup?.();
    this.cam.capture(
      (b, t) => {
        this.sent = t;
        this.live.frame(b, t);
      },
      () => !this.rest() && (!this.live.open || this.live.ready())
    );
    this.say('loading', 'Getting ready');
    this.on({ type: 'camera', on: true });
    return true;
  }
  stop() {
    this.cam.stop();
    this.live.stop();
    this.box.classList.remove('on', 'signing');
    this.say('', 'Camera off');
    this.ink.clear();
    this.on({ type: 'camera', on: false });
  }
  dispose() {
    this.setup = null;
    this.cam.stop();
    this.live.stop();
    this.ink.dispose();
  }
  say(k, t) {
    this.state.className = 'state ' + k;
    this.state.lastChild.textContent = t;
  }
  message(m) {
    if (m.type === 'track') {
      this.live.arrived();
      this.track(m);
    } else if (m.type === 'state') {
      if (m.state === 'loading') this.say('loading', m.message ? 'Recogniser problem' : 'Loading the recogniser');
      else if (m.state === 'signing') this.say('signing', 'Reading your signs');
      else if (m.state === 'thinking') this.say('thinking', 'Putting it into words');
      else this.say('ready', 'Ready. Raise your hands and sign.');
      this.box.classList.toggle('signing', m.state === 'signing');
      this.box.closest('.stage')?.classList.toggle('signs', m.state === 'signing');
    } else if (m.type === 'closed' && this.cam.on) this.say('loading', 'Connecting again');
    this.on(m);
  }
  /** Picture coordinates -> box coordinates (the picture is mirrored and shown whole). */
  map(p) {
    const W = this.box.clientWidth,
      H = this.box.clientHeight,
      w = this.v.videoWidth || 4,
      hh = this.v.videoHeight || 3,
      k = Math.min(W / w, H / hh);
    return { x: 1 - (p[0] * w * k - (w * k - W) / 2) / W, y: (p[1] * hh * k - (hh * k - H) / 2) / H };
  }
  track(m) {
    const t = (this.sent || performance.now()) / 1000;
    ['L', 'R'].forEach((s, k) =>
      this.ink.add(s, m.active && m.up[k] && m.hands[k] ? this.map(m.hands[k][8]) : null, t)
    );
    this.dots(m);
    this.lost = m.ok ? 0 : this.lost + 1;
    const b = m.body;
    let q = '';
    if (this.lost > 12) q = 'I cannot see you. Sit in front of the camera with some light on your face.';
    else if (b) {
      const w = Math.abs(b[1][0] - b[2][0]);
      if (w > 0.62) q = 'Move back a little so your hands fit in the picture.';
      else if (w < 0.13) q = 'Come a little closer.';
      else if (b[0][1] < 0.03) q = 'Tilt the camera up so your head is in the picture.';
    }
    if (q !== this.q) {
      this.q = q;
      this.hint.textContent = q;
      this.hint.classList.toggle('in', !!q);
    }
  }
  dots(m) {
    const c =
        this.ink.over ||
        (this.ink.over = this.box.insertBefore(h('canvas.dots', { 'aria-hidden': 'true' }), this.ink.c)),
      W = this.box.clientWidth,
      H = this.box.clientHeight,
      d = Math.min(2, devicePixelRatio || 1);
    if (c.width !== Math.round(W * d) || c.height !== Math.round(H * d)) {
      c.width = Math.round(W * d);
      c.height = Math.round(H * d);
    }
    const g = c.getContext('2d');
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, W, H);
    if (!m.ok) return;
    g.lineCap = 'round';
    const F = [
      [0, 1, 2, 3, 4],
      [0, 5, 6, 7, 8],
      [5, 9, 10, 11, 12],
      [9, 13, 14, 15, 16],
      [13, 17, 18, 19, 20],
      [0, 17],
    ];
    m.hands.forEach((a, k) => {
      if (!a) return;
      const P = a.map(p => {
        const q = this.map(p);
        return [q.x * W, q.y * H];
      });
      g.strokeStyle = k ? 'rgba(255,255,255,.85)' : 'rgba(255,201,77,.95)';
      g.lineWidth = 2;
      for (const f of F) {
        g.beginPath();
        f.forEach((i, j) => (j ? g.lineTo(...P[i]) : g.moveTo(...P[i])));
        g.stroke();
      }
    });
  }
}
