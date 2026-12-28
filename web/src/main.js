// Bayaan AI web app: router, shared state and the single signing avatar that moves between pages.
import { $, $$, h, toast, store } from './ui.js';
import { reveal, inkButtons } from './motion.js';
import { CHARACTERS } from './characters.js';
import { palette } from './palette.js';
import { api } from './api.js';
import { Ink } from './ink.js';
import { SignPlayer } from './avatar/player.js';
import home from './pages/home.js';
import translate from './pages/translate.js';
import sign from './pages/sign.js';
import dictionary from './pages/dictionary.js';
import practice from './pages/practice.js';
import teach from './pages/teach.js';
import meetings from './pages/meetings.js';
import results from './pages/results.js';
import settings from './pages/settings.js';
const PAGES = { '': home, translate, sign, dictionary, practice, teach, meetings, results, settings };
const saved = store.get('settings', {});
if (!saved.people) {
  // settings of the first version of 3.0, which had one woman and one man
  if (saved.model) saved.model = saved.model === 'male' ? 'man-suit' : 'woman-blazer';
  saved.people = 1;
}
export const app = {
  health: {},
  words: new Map(),
  list: [],
  mine: [],
  names: [],
  setup: [],
  set: {
    model: 'woman-blazer', // characters.js
    style: 'natural', // grammar of signed sentences
    speaker: 'm', // Urdu verb endings
    hand: 'auto',
    speak: 'off',
    rate: 1,
    theme: 'day',
    motion: 'full',
    ...saved,
  },
  save(k, v) {
    this.set[k] = v;
    store.set('settings', this.set);
  },
  word(id) {
    return this.words.get(id) || { id, english: id.replace(/^my:/, '').replace(/\(.*?\)/g, ''), urdu: '' };
  },
};
// ---- signing avatar: one WebGL view, re-used by every page
let stage = null;
export const avatar = {
  /** Put the avatar into a page element. Returns the player when it is ready. */
  async mount(host, on = {}, view = {}) {
    if (!stage) {
      const box = h('div.avatar', { role: 'img', 'aria-label': 'Signing avatar' });
      stage = { box, on: {}, ink: null, ready: null };
      const player = (stage.player = new SignPlayer(box, {
        model: app.set.model,
        rate: app.set.rate,
        lifts: Object.fromEntries(CHARACTERS.map(c => [c.id, c.lift])),
        on: (k, ...a) => {
          if (k === 'frame') ink();
          else shows(k, a[0]);
          stage.on[k]?.(...a);
        },
      }));
      host.append(box);
      stage.ink = new Ink(box, { life: 1.15, size: 0.021 });
      stage.ready = player.init();
    } else if (stage.box.parentNode !== host) {
      stage.player.stop();
      stage.ink.clear();
      host.append(stage.box);
    }
    stage.on = on;
    Object.assign(stage.player.opt, { distance: 2.02, lift: 0, ...view });
    try {
      await stage.ready;
    } catch (e) {
      host.append(
        h('p.note', 'The avatar needs WebGL. Switch on hardware acceleration in your browser settings, then reload.')
      );
      throw e;
    }
    return stage.player;
  },
  get player() {
    return stage?.player;
  },
  get ink() {
    return stage?.ink;
  },
};
/** The rings behind the signer turn while something is signed. A new character steps in through the star. */
function shows(k, v) {
  const field = stage.box.closest('.stage');
  if (['play', 'resume'].includes(k)) field?.classList.add('signs');
  else if (['pause', 'end', 'stop', 'empty'].includes(k)) field?.classList.remove('signs');
  else if (k === 'loading') stage.box.classList.toggle('loading', v);
  else if (k === 'model') {
    stage.box.classList.remove('enters');
    void stage.box.offsetWidth;
    stage.box.classList.add('enters');
  }
}
function ink() {
  const p = stage.player;
  for (const s of ['L', 'R']) stage.ink.add(s, p.tip(s));
}
// ---- routing
let current = null,
  leaving = null;
function route() {
  const [name, ...rest] = location.hash.replace(/^#\/?/, '').split('/');
  return [PAGES[name] ? name : '', rest.map(decodeURIComponent)];
}
const marker = $('.top .marker');
function mark(name) {
  $$('.top nav a,.top .gear').forEach(a => a.toggleAttribute('aria-current', a.getAttribute('href') === '#/' + name));
  const a = $('.top nav a[aria-current]');
  marker.classList.toggle('on', !!a);
  if (a)
    marker.style.cssText = `width:${a.offsetWidth - 26}px;transform:translate(${a.offsetLeft + 13}px,${a.offsetTop + a.offsetHeight - 5}px)`;
}
async function show() {
  const [name, args] = route(),
    page = PAGES[name],
    main = $('#main');
  const swap = () => {
    try {
      leaving?.();
    } catch (e) {
      console.error(e);
    }
    leaving = null;
    main.replaceChildren();
    main.className = 'page ' + (name || 'home');
    mark(name);
    leaving = page(main, args) || null;
    document.title =
      (main.querySelector('h1')?.dataset.title || main.querySelector('h1')?.textContent || 'Bayaan AI') +
      ' | Bayaan AI';
    scrollTo(0, 0);
  };
  const first = current === null;
  current = name;
  if (first) swap();
  else {
    // through the star, or at once while the loading animation still covers the page
    if ('loading' in document.documentElement.dataset) swap();
    else await reveal(swap);
    main.focus({ preventScroll: true });
  }
}
addEventListener('hashchange', show);
addEventListener('resize', () => mark(current));
document.fonts?.ready.then(() => mark(current));
// ---- day and night
export function theme(v) {
  const set = () => {
    document.documentElement.dataset.theme = v;
    $('#theme').setAttribute('aria-pressed', v === 'night');
  };
  if (document.documentElement.dataset.theme !== v) reveal(set, 'theme');
  else set();
  app.save('theme', v);
  dispatchEvent(new CustomEvent('bayaan-theme'));
}
export function motion(v) {
  if (v === 'calm') document.documentElement.dataset.motion = 'calm';
  else delete document.documentElement.dataset.motion;
  app.save('motion', v);
}
$('#theme').addEventListener('click', () => theme(app.set.theme === 'night' ? 'day' : 'night'));
$('#find-all').addEventListener('click', () => palette());
addEventListener('keydown', e => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
  if ((e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing)) {
    e.preventDefault();
    palette();
  }
});
inkButtons();
// ---- server state
async function health() {
  const s = $('.top .status');
  try {
    const before = app.health,
      d = (app.health = await api('/health'));
    if (d.ok && before.ok === false) vocabulary().catch(() => {}); // the user's own signs are known only now
    s.className = 'status ' + (d.ok ? 'ok' : d.error ? 'bad' : '');
    $('span', s).textContent = d.ok ? 'Ready' : d.error ? 'Recogniser problem' : 'Loading the recogniser';
    if (d.error && !health.told) {
      health.told = 1;
      toast('The recogniser did not load: ' + d.error, 'bad', 12000);
    }
    dispatchEvent(new CustomEvent('bayaan-health'));
    setTimeout(health, d.ok ? 15000 : 1500);
  } catch {
    app.health = {};
    s.className = 'status bad';
    $('span', s).textContent = 'Server stopped';
    dispatchEvent(new CustomEvent('bayaan-health'));
    setTimeout(health, 3000);
  }
}
export async function vocabulary() {
  const d = await api('/api/vocabulary');
  app.list = d.signs;
  app.mine = d.mine;
  app.names = d.names;
  app.setup = d.setup;
  app.words = new Map(d.signs.map(s => [s.id, s]));
  d.mine
    .filter(m => !m.known)
    .forEach(m =>
      app.words.set('my:' + m.name, { id: 'my:' + m.name, english: m.english, urdu: m.urdu, topic: 'My signs' })
    );
  return app;
}
app.loaded = vocabulary().catch(e => toast(e.message, 'bad'));
theme(app.set.theme);
motion(app.set.motion);
health();
// first the loading animation, then the heavy work of the first page
Promise.resolve(window.pageLoading?.shown).then(async () => {
  await show();
  window.pageLoading?.ready();
});
window.bayaan = { app, avatar };
