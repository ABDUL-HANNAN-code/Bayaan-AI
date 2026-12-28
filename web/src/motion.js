// Movement of the page. One shape runs through it: the eight-pointed star of the ajrak cloth.
import { calm } from './ui.js';
export const EASE = 'cubic-bezier(.2,.8,.2,1)';
const IN = Math.cos(Math.PI / 4) / Math.cos(Math.PI / 8); // inner corners of two squares laid over each other
/** The star as a clip-path in pixels. */
const star = (x, y, r, turn = 0) =>
  `polygon(${Array.from({ length: 16 }, (_, i) => {
    const a = (i * Math.PI) / 8 + turn,
      q = i % 2 ? r * IN : r;
    return `${(x + q * Math.sin(a)).toFixed(1)}px ${(y - q * Math.cos(a)).toFixed(1)}px`;
  }).join(',')})`;
let at = null; // the last place that was clicked
addEventListener(
  'pointerdown',
  e => {
    at = { x: e.clientX, y: e.clientY, t: performance.now() };
  },
  true
);
/** Change the page, and uncover the new one through a star that grows from the place that was clicked. */
export function reveal(change, kind = 'page') {
  if (!document.startViewTransition || calm() || document.hidden) {
    change();
    return Promise.resolve();
  }
  const near = at && performance.now() - at.t < 900,
    x = near ? at.x : innerWidth / 2,
    y = near ? at.y : 40,
    r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) / IN + 20,
    root = document.documentElement;
  root.dataset.change = kind;
  const t = document.startViewTransition(change);
  t.ready
    .then(() =>
      root.animate(
        { clipPath: [star(x, y, 0, -0.6), star(x, y, r)] },
        { duration: 620, easing: 'cubic-bezier(.45,.05,.25,1)', pseudoElement: '::view-transition-new(root)' }
      )
    )
    .catch(() => {});
  t.finished.catch(() => {}).finally(() => delete root.dataset.change);
  return t.updateCallbackDone;
}
/** Remember where elements are, change the page, and let them glide to their new places. */
export function glide(list, change, ms = 420) {
  const from = new Map(calm() ? [] : [...list()].map(e => [e, e.getBoundingClientRect()]));
  change();
  if (calm()) return;
  for (const e of list()) {
    const a = from.get(e);
    if (!a) continue;
    const b = e.getBoundingClientRect(),
      dx = a.left - b.left,
      dy = a.top - b.top;
    if (Math.abs(dx) + Math.abs(dy) > 1)
      e.animate({ transform: [`translate(${dx}px,${dy}px)`, 'none'] }, { duration: ms, easing: EASE });
  }
}
/** Write a sentence word by word. Words that stay glide to their new place, new ones are written in. */
export function flow(el, text) {
  const words = text.split(/\s+/).filter(Boolean),
    old = [...el.children],
    rtl = el.dir === 'rtl';
  if (el.dataset.text === text) return;
  el.dataset.text = text;
  const free = old.slice(),
    next = words.map(w => {
      const i = free.findIndex(e => e.textContent === w);
      if (i >= 0) return free.splice(i, 1)[0];
      const e = document.createElement('span');
      e.textContent = w;
      e.fresh = true;
      return e;
    });
  glide(
    () => next.filter(e => !e.fresh),
    () => el.replaceChildren(...next.flatMap((e, i) => (i ? [' ', e] : [e])))
  );
  let n = 0;
  for (const e of next) {
    if (!e.fresh) continue;
    e.fresh = false;
    if (!calm())
      e.animate(
        rtl
          ? { opacity: [0, 1], transform: ['translateX(-14px)', 'none'] }
          : { opacity: [0, 1], transform: ['translateY(.45em)', 'none'] },
        { duration: 340, delay: Math.min(n++, 8) * 45, easing: EASE, fill: 'backwards' }
      );
  }
}
/** Small stars fly out of an element: something was done right. */
export function burst(el, n = 14) {
  if (calm() || !el?.isConnected) return;
  const b = el.getBoundingClientRect(),
    box = document.createElement('div');
  box.className = 'burst';
  box.setAttribute('aria-hidden', 'true');
  box.style.left = b.left + b.width / 2 + 'px';
  box.style.top = b.top + b.height / 2 + 'px';
  document.body.append(box);
  for (let i = 0; i < n; i++) {
    const s = document.createElement('i'),
      a = (i / n) * 2 * Math.PI + Math.random() * 0.4,
      d = 60 + Math.random() * 70;
    box.append(s);
    s.animate(
      {
        transform: [
          'translate(0,0) scale(.2)',
          `translate(${Math.cos(a) * d}px,${Math.sin(a) * d}px) scale(1) rotate(${90 + Math.random() * 120}deg)`,
          `translate(${Math.cos(a) * d * 1.15}px,${Math.sin(a) * d * 1.15 + 26}px) scale(0) rotate(240deg)`,
        ],
      },
      { duration: 820 + Math.random() * 260, easing: 'cubic-bezier(.15,.7,.3,1)', fill: 'forwards' }
    );
  }
  setTimeout(() => box.remove(), 1200);
}
/** Runs once when an element comes into view. */
export function seen(el, run) {
  const io = new IntersectionObserver(
    e => {
      if (e.some(x => x.isIntersecting)) {
        io.disconnect();
        run(el);
      }
    },
    { threshold: 0.25 }
  );
  io.observe(el);
  return el;
}
/** A number that counts up to its value, for example "90.6%". */
export function count(el) {
  const m = /^(\D*)([\d.]+)(.*)$/s.exec(el.textContent);
  if (!m || calm()) return;
  const to = +m[2],
    d = (m[2].split('.')[1] || '').length,
    t0 = performance.now(),
    tick = n => {
      const u = Math.min(1, (n - t0) / 900);
      el.textContent = m[1] + (to * (1 - (1 - u) ** 3)).toFixed(d) + m[3];
      if (u < 1 && el.isConnected) requestAnimationFrame(tick);
    };
  requestAnimationFrame(tick);
}
/** Buttons fill with ink from the point where the pointer enters. */
export function inkButtons() {
  document.addEventListener(
    'pointerover',
    e => {
      const b = e.target.closest?.('button,.button');
      if (!b || b.contains(e.relatedTarget)) return;
      const r = b.getBoundingClientRect();
      b.style.setProperty('--x', e.clientX - r.left + 'px');
      b.style.setProperty('--y', e.clientY - r.top + 'px');
    },
    { passive: true }
  );
}
