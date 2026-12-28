// A small video call: our character signs, the captions of the extension write themselves, and the others answer.
import { h, btn, icon, calm, choice } from './ui.js';
import { app, avatar } from './main.js';
import { api } from './api.js';
import { flow } from './motion.js';
import { CHARACTERS, character } from './characters.js';
const URDU = {
    'woman-blazer': 'سارہ',
    'man-suit': 'بلال',
    'woman-pink': 'زارا',
    'man-shirt': 'عثمان',
    female: 'فاطمہ',
    male: 'احمد',
  },
  WOMEN = ['woman-blazer', 'woman-pink', 'female'];
/** Signs of the person with the camera, and the spoken answer. */
const TALK = [
  { signs: ['tmhara', 'name', 'what'], en: c => `My name is ${c.name}.`, ur: c => `میرا نام ${URDU[c.id]} ہے۔` },
  {
    signs: ['tm', 'hospital', 'jao', 'what'],
    en: () => 'No, I am going to school.',
    ur: c => `نہیں، میں اسکول جا ${WOMEN.includes(c.id) ? 'رہی' : 'رہا'} ہوں۔`,
  },
  { signs: ['me', 'tea', 'desire'], en: () => 'Tea is ready!', ur: () => 'چائے تیار ہے!' },
];
export function call() {
  let k = -1,
    round = 0,
    on = false,
    alive = true,
    timers = [];
  const me = () => character(app.set.model),
    others = CHARACTERS.filter(c => c.id !== app.set.model)
      .sort((a, b) => (b.id === 'man-suit') - (a.id === 'man-suit'))
      .slice(0, 2),
    host = h('div.host'),
    en = h('p.en'),
    ur = h('p.nast', { lang: 'ur', dir: 'rtl' }),
    card = h('div.said', { hidden: true }, en, ur),
    still = h('img.still', { src: `/assets/characters/${me().id}.jpg`, alt: '' }),
    state = h('span.now', h('i', { 'aria-hidden': 'true' }), h('span', `${me().name}, signing`)),
    big = h(
      'div.stage.mine',
      h('div.sun', { 'aria-hidden': 'true' }, h('i'), h('i'), h('i')),
      still,
      host,
      card,
      state
    ),
    seats = others.map(c => {
      const say = h('div.answer', { hidden: true }, icon('speak'), h('p'));
      return h(
        'figure.seat',
        h('img', { src: `/assets/characters/${c.id}.jpg`, alt: '', width: 260, height: 260 }),
        h('figcaption', c.name),
        say
      );
    });
  const later = (f, ms) => timers.push(setTimeout(() => alive && f(), ms)),
    quiet = () => {
      timers.forEach(clearTimeout);
      timers = [];
      seats.forEach(s => {
        s.classList.remove('talks');
        s.querySelector('.answer').hidden = true;
      });
    };
  function write(r, more) {
    card.hidden = !r;
    if (!r) {
      en.replaceChildren();
      ur.replaceChildren();
      en.dataset.text = ur.dataset.text = '';
      return;
    }
    flow(en, r.english + (more ? ' …' : ''));
    flow(ur, r.urdu + (more ? ' …' : ''));
  }
  function answer(line, i) {
    const s = seats[i % seats.length],
      c = others[i % seats.length],
      box = s.querySelector('.answer');
    box
      .querySelector('p')
      .replaceChildren(h('span.e', line.en(c)), ' ', h('span.u.nast', { lang: 'ur', dir: 'rtl' }, line.ur(c)));
    box.hidden = false;
    s.classList.add('talks');
  }
  /** One turn: sign, write the caption, answer, then the next one. */
  async function turn(i) {
    const n = ++round,
      line = TALK[(k = i % TALK.length)];
    quiet();
    write(null);
    const parts = await Promise.all(
      line.signs.map((_, j) =>
        api('/api/signs-to-text', { signs: line.signs.slice(0, j + 1), speaker: WOMEN.includes(me().id) ? 'f' : 'm' })
      )
    );
    if (n !== round || !alive) return;
    const full = parts[parts.length - 1];
    let last = -1;
    const p = await avatar.mount(
      host,
      {
        token: j => {
          // the caption grows when a sign is finished, as in a real call
          if (n !== round) return;
          if (j !== last && last >= 0) write(parts[last], last < parts.length - 1);
          if (j >= 0) last = j;
        },
        end: () => {
          if (n !== round) return;
          write(full);
          later(() => answer(line, k), 700);
          if (on && !calm()) later(() => turn(k + 1), 5200);
        },
      },
      { distance: 1.86, lift: 0.02 }
    );
    if (n !== round || !alive) return;
    still.hidden = true;
    p.view(0, 1);
    p.play(
      line.signs.map(s => ({ sign: s, text: '', mouth: app.word(s).english.toLowerCase() })),
      { question: full.question ? (line.signs[0] === 'tm' ? 'yesno' : 'wh') : false }
    );
  }
  const root = h(
    'div.window',
    { role: 'group', 'aria-label': 'Example of a video call with Bayaan AI captions' },
    h('div.seats', big, ...seats),
    h(
      'div.keys',
      choice(
        'Language of the captions',
        [
          ['both', 'Both'],
          ['en', 'English'],
          ['ur', 'اردو'],
        ],
        'both',
        v => (root.dataset.lang = v)
      ),
      btn('Next sentence', { icon: 'page', on: () => turn(k + 1).catch(() => {}) })
    )
  );
  root.dataset.lang = 'both';
  const io = new IntersectionObserver(
    e => {
      const r = e[e.length - 1].intersectionRatio;
      if (r > 0.45 && !on) {
        on = true;
        app.loaded.then(() => on && alive && !calm() && turn(k + 1).catch(() => {}));
      } else if (r < 0.12 && on) {
        on = false;
        round++;
        quiet();
        if (avatar.player && host.firstChild) avatar.player.stop();
        still.hidden = false;
      }
    },
    { threshold: [0, 0.12, 0.3, 0.45, 0.6] }
  );
  io.observe(big);
  if (calm())
    app.loaded
      .then(() => api('/api/signs-to-text', { signs: TALK[0].signs, speaker: app.set.speaker }))
      .then(r => {
        k = 0;
        write(r);
        answer(TALK[0], 0);
      })
      .catch(() => {});
  root.dispose = () => {
    alive = false;
    round++;
    quiet();
    io.disconnect();
  };
  return root;
}
