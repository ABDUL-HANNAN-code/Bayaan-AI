// "What happens when you sign", shown with the points of a real signed sentence: joints, cut movement, sentence.
import { h, btn, icon, calm, $$ } from './ui.js';
import { app } from './main.js';
import { api } from './api.js';
import { flow } from './motion.js';
const JOIN = 0.36, // seconds between two signs
  HOLD = 2.6, // the finished sentence stays this long
  BONES = [
    [0, 1, 2, 3, 4],
    [0, 5, 6, 7, 8],
    [5, 9, 10, 11, 12],
    [9, 13, 14, 15, 16],
    [13, 17, 18, 19, 20],
    [0, 17],
  ],
  BODY = [
    [7, 8],
    [7, 9],
    [9, 13],
    [8, 10],
    [10, 34],
    [7, 11],
    [8, 12],
    [11, 12],
  ],
  HANDS = [
    [13, '#ffc94d'],
    [34, '#ffffff'],
  ];
const STEPS = [
  [
    'The camera follows your hands',
    'Your shoulders, arms and all 21 joints of each hand are found in every picture. Pictures are read on this computer and are not saved.',
  ],
  [
    'Movement is cut into signs',
    'A neural network compares each piece of movement with 788 dictionary signs. It also knows what is only a movement between two signs.',
  ],
  [
    'Signs become a sentence',
    'Grammar rules put the words in order and add tense, gender and helper words, in English and in Urdu.',
  ],
];
const mid = (a, b, u) => a + (b - a) * u,
  soft = u => u * u * (3 - 2 * u);
export function story() {
  const canvas = h('canvas', {
      role: 'img',
      'aria-label': 'The points that the camera finds while a person signs "tomorrow, I, school, go"',
    }),
    field = h('div.lens', h('div.sun', { 'aria-hidden': 'true' }, h('i'), h('i'), h('i')), canvas),
    tag = h('p.tag', { 'aria-hidden': 'true' }),
    tape = h('div.tape'),
    range = h('input', {
      type: 'range',
      min: 0,
      max: 1000,
      value: 0,
      'aria-label': 'Move through the sentence',
      oninput: () => {
        play(false);
        t = (range.value / 1000) * D;
        paint();
      },
    }),
    en = h('p.en'),
    ur = h('p.nast', { lang: 'ur', dir: 'rtl' }),
    run = btn('Pause', { icon: 'pause', kind: 'plain', on: () => play(!going) }),
    steps = h(
      'ol',
      STEPS.map(([a, b], i) =>
        h(
          'li',
          h(
            'button.step',
            {
              type: 'button',
              'aria-pressed': 'false',
              onclick: () => {
                pick(i);
                tour = false;
                if (t >= D) t = 0;
                play(true);
              },
            },
            h('i', { 'aria-hidden': 'true' }, String(i + 1)),
            h('b', a),
            h('span', b)
          )
        )
      )
    );
  field.append(tag);
  let S = null, // the recording
    P = [], // pieces: {a, b, sign} in seconds; without sign: a movement between two signs
    D = 1,
    t = 0,
    going = !calm(),
    tour = true, // goes on to the next step by itself, until somebody chooses one
    step = -1,
    zoom = 0,
    aim = [0, 0],
    seen = false,
    raf = 0,
    last = 0,
    said = -1;
  const lines = [{ english: '', urdu: '' }];
  function pick(i) {
    if (i === step) return;
    step = i;
    $$('.step', steps).forEach((b, k) => b.setAttribute('aria-pressed', String(k === i)));
    root.dataset.step = i;
  }
  function play(on) {
    going = on;
    run.querySelector('span:last-child').textContent = on ? 'Pause' : 'Play';
    run.querySelector('.ic').replaceWith(icon(on ? 'pause' : 'play'));
    if (on && t >= D) t = 0;
    wake();
  }
  /** All 55 points at a moment, in shoulder widths. */
  function points(s) {
    const n = S.points * 2,
      at = f => {
        const i = Math.min(S.data.length - 1, Math.max(0, Math.floor(f))),
          j = Math.min(S.data.length - 1, i + 1);
        return [S.data[i], S.data[j], f - i];
      },
      blend = ([a, b, u]) => Array.from({ length: n }, (_, i) => mid(a[i], b[i], u) / S.scale);
    const p = P.find(q => s < q.b) || P[P.length - 1];
    if (p.sign) return blend(at(p.from + (Math.min(s, p.b) - p.a) * S.fps));
    const u = soft((s - p.a) / (p.b - p.a)),
      a = blend(at(p.from)),
      b = blend(at(p.to));
    return a.map((v, i) => mid(v, b[i], u));
  }
  function draw() {
    const W = canvas.clientWidth,
      H = canvas.clientHeight,
      d = Math.min(2, devicePixelRatio || 1);
    if (!W) return;
    if (canvas.width !== Math.round(W * d) || canvas.height !== Math.round(H * d)) {
      canvas.width = Math.round(W * d);
      canvas.height = Math.round(H * d);
    }
    const c = canvas.getContext('2d'),
      s = Math.min(t, D),
      q = points(s),
      now = P.find(x => s < x.b) || P[P.length - 1],
      k = (H / 2.75) * (1 + zoom * 0.2),
      cx = mid(0, aim[0], zoom),
      cy = Math.min(mid(0.42, aim[1], zoom), q[1] - 0.44 + H / 2 / k), // the head stays in the picture
      X = i => W / 2 + (q[i * 2] - cx) * k,
      Y = i => H / 2 + (q[i * 2 + 1] - cy) * k,
      pen = (list, color, w, a = 1) => {
        c.strokeStyle = color;
        c.lineWidth = w;
        c.globalAlpha = a;
        c.beginPath();
        for (const l of list) l.forEach((i, n) => (n ? c.lineTo(X(i), Y(i)) : c.moveTo(X(i), Y(i))));
        c.stroke();
        c.globalAlpha = 1;
      },
      star = (x, y, r, color) => {
        c.fillStyle = color;
        c.beginPath();
        for (let i = 0; i < 16; i++) {
          const a = (i * Math.PI) / 8,
            z = i % 2 ? r * 0.72 : r;
          c.lineTo(x + z * Math.sin(a), y - z * Math.cos(a));
        }
        c.fill();
      };
    c.setTransform(d, 0, 0, d, 0, 0);
    c.clearRect(0, 0, W, H);
    c.lineCap = c.lineJoin = 'round';
    const thin = step === 0 ? 0.45 : 0.85,
      u = Math.max(1.4, H / 210);
    // the head is an oval between the ears
    c.strokeStyle = '#b9c8ff';
    c.globalAlpha = thin;
    c.lineWidth = u;
    c.beginPath();
    c.ellipse((X(5) + X(6)) / 2, Y(0) - 0.05 * k, 0.24 * k, 0.33 * k, 0, 0, 2 * Math.PI);
    c.stroke();
    c.globalAlpha = 1;
    pen(BODY, '#b9c8ff', u * 1.5, thin);
    for (const i of [1, 2, 3, 4, 7, 8, 9, 10]) star(X(i), Y(i), u * 1.5, '#b9c8ff');
    if (step === 1) {
      // the way of both index fingers through the last second
      for (const [o, color] of HANDS) {
        const n = 26;
        for (let i = 1; i < n; i++) {
          const a = s - ((i - 1) / n) * 1.1,
            b = s - (i / n) * 1.1;
          if (b < 0) break;
          const A = points(a),
            B = points(b),
            e = (o + 8) * 2;
          c.strokeStyle = color;
          c.globalAlpha = 0.75 * (1 - i / n);
          c.lineWidth = u * 4.5 * (1 - (0.6 * i) / n);
          c.beginPath();
          c.moveTo(W / 2 + (A[e] - cx) * k, H / 2 + (A[e + 1] - cy) * k);
          c.lineTo(W / 2 + (B[e] - cx) * k, H / 2 + (B[e + 1] - cy) * k);
          c.stroke();
        }
      }
      c.globalAlpha = 1;
    }
    for (const [o, color] of HANDS) {
      const fade = step === 1 && !now.sign ? 0.45 : 1;
      pen(
        BONES.map(l => l.map(i => i + o)),
        color,
        u * (step === 0 ? 1.7 : 1.4),
        fade
      );
      c.globalAlpha = fade;
      for (let i = 0; i < 21; i++)
        star(X(o + i), Y(o + i), u * (step === 0 ? 2.6 : 1.7), i % 4 || !i ? color : '#ff6b7d');
      c.globalAlpha = 1;
    }
  }
  function paint() {
    if (!S) return;
    const s = Math.min(t, D),
      now = P.find(x => s < x.b) || P[P.length - 1],
      done = P.filter(x => x.sign && s >= x.b - 0.02).length;
    root.style.setProperty('--at', s / D);
    range.value = Math.round((s / D) * 1000);
    $$('.piece', tape).forEach((e, i) => {
      const p = P[i];
      e.classList.toggle('in', s >= p.b - 0.02);
      e.classList.toggle('now', p === now && s < D);
    });
    const w = now.sign && app.word(now.sign);
    tag.textContent =
      step === 0
        ? '21 joints in each hand, 15 times a second'
        : s >= D
          ? ''
          : w
            ? w.english
            : 'only a movement between two signs';
    if (done !== said && lines[done]) {
      said = done;
      flow(en, lines[done].english);
      flow(ur, lines[done].urdu);
    }
    draw();
  }
  function frame(n) {
    raf = 0;
    const d = Math.min(0.06, (n - last) / 1000 || 0);
    last = n;
    if (going) t += d * 0.82;
    if (t > D + HOLD) {
      t = 0;
      if (tour) pick((step + 1) % 3);
    }
    // the first step looks closely at the hands
    const goal = step === 0 && t < D ? 1 : 0,
      k = 1 - Math.exp(-d * 4);
    zoom += (goal - zoom) * k;
    if (S) {
      const q = points(Math.min(t, D)),
        hi = q[(34 + 9) * 2 + 1] < q[(13 + 9) * 2 + 1] + 0.25,
        lo = Math.abs(q[(34 + 9) * 2 + 1] - q[(13 + 9) * 2 + 1]) < 0.3,
        l = [q[(13 + 9) * 2], q[(13 + 9) * 2 + 1]],
        r = [q[(34 + 9) * 2], q[(34 + 9) * 2 + 1]],
        g = lo ? [(l[0] + r[0]) / 2, (l[1] + r[1]) / 2] : hi ? r : l;
      aim[0] += (g[0] - aim[0]) * k * 0.7;
      aim[1] += (g[1] - aim[1]) * k * 0.7;
    }
    paint();
    if (seen && (going || Math.abs(goal - zoom) > 0.01)) wake();
  }
  function wake() {
    if (!raf && S) raf = requestAnimationFrame(frame);
  }
  const root = h(
    'section.how',
    h('div.title', h('h2', 'What happens when you sign'), run),
    h('div.scene', field, steps),
    h('div.reel', h('div.track', tape, range), h('div.woven', { 'aria-live': 'off' }, en, ur)),
    h(
      'p.foot',
      h(
        'span',
        'These are the points of a real recording from the dictionary. Drag the red star to move through it. '
      ),
      h('a', { href: '#/results' }, 'See how accurate it is, sign by sign')
    )
  );
  pick(calm() ? 2 : 0);
  if (calm()) play(false);
  const io = new IntersectionObserver(
    e => {
      seen = e[0].isIntersecting;
      if (seen) {
        last = performance.now();
        wake();
      }
    },
    { threshold: 0.12 }
  );
  io.observe(field);
  const ro = new ResizeObserver(() => S && draw());
  ro.observe(field);
  Promise.all([fetch('/assets/home/story.json').then(r => r.json()), app.loaded])
    .then(([d]) => {
      S = d;
      let a = 0;
      d.signs.forEach((x, i) => {
        const len = (x.e - x.s) / d.fps;
        P.push({ a, b: a + len, sign: x.sign, from: x.s });
        a += len;
        const n = d.signs[i + 1];
        if (n) P.push({ a, b: (a += JOIN), from: x.e, to: n.s });
      });
      D = a;
      // how fast the hands move: the curve that lies under the pieces
      const v = Array.from({ length: 121 }, (_, i) => {
          const p = points(Math.max(0, (i / 120) * D - 0.04)),
            q = points(Math.min(D, (i / 120) * D + 0.04));
          return HANDS.reduce(
            (m, [o]) => m + Math.hypot(q[(o + 9) * 2] - p[(o + 9) * 2], q[(o + 9) * 2 + 1] - p[(o + 9) * 2 + 1]),
            0
          );
        }),
        s = v.map((_, i) => (v[Math.max(0, i - 1)] + v[i] * 2 + v[Math.min(120, i + 1)]) / 4),
        top = Math.max(...s);
      tape.innerHTML = `<svg viewBox="0 0 120 40" preserveAspectRatio="none" aria-hidden="true"><path d="M0 40${s
        .map((y, i) => `L${i} ${(39 - (y / top) * 35).toFixed(1)}`)
        .join('')}L120 40z"/></svg>`;
      tape.append(
        ...P.map(p =>
          h(
            'div.piece' + (p.sign ? '' : '.between'),
            { style: { left: (p.a / D) * 100 + '%', width: ((p.b - p.a) / D) * 100 + '%' } },
            p.sign && h('span', app.word(p.sign).english)
          )
        )
      );
      return Promise.all(
        d.signs.map((_, i) =>
          api('/api/signs-to-text', {
            signs: d.signs.slice(0, i + 1).map(x => x.sign),
            speaker: app.set.speaker,
          }).then(r => (lines[i + 1] = r))
        )
      );
    })
    .then(() => {
      if (calm()) t = D;
      root.classList.add('ready');
      paint();
      wake();
    })
    .catch(() => root.classList.add('off'));
  root.dispose = () => {
    seen = false;
    cancelAnimationFrame(raf);
    io.disconnect();
    ro.disconnect();
  };
  return root;
}
