import { h, btn, icon, urdu, toast, calm, stage, reach, $$ } from '../ui.js';
import { app, avatar } from '../main.js';
import { api, speak } from '../api.js';
import { listen } from '../listen.js';
import { Caption, toTokens } from '../caption.js';
import { flow, glide, seen, EASE } from '../motion.js';
import { picker } from '../characters.js';
import { story } from '../story.js';
import { call } from '../call.js';
const TRY = ['My name is Ali', 'I want to go to the hospital', 'What are you doing?', 'آپ کیسے ہیں؟', 'کل چھٹی ہے'];
const VIEW = { distance: 1.98, lift: 0.045 };
export default function home(main) {
  let alive = true;
  const input = h('input', {
      type: 'text',
      id: 'say',
      autocomplete: 'off',
      maxlength: 200,
      placeholder: 'Type in English or Urdu',
      dir: 'auto',
    }),
    host = h('div.host'),
    cap = new Caption();
  const go = async (text, o = {}) => {
    text = text.trim();
    if (!text) {
      input.focus();
      return;
    }
    try {
      const r = await api('/api/text-to-signs', { text, style: 'natural' });
      const p = await avatar.mount(host, cap.events(avatar), VIEW);
      if (!alive) return;
      const t = toTokens(r);
      if (!t.length) {
        toast('There is nothing to sign in that text.');
        return;
      }
      cap.set(t, avatar.ink);
      reach(host);
      p.play(t, { question: r.question, negative: r.negative, ...o });
    } catch (e) {
      toast(e.message, 'bad');
    }
  };
  const form = h(
    'form.say',
    {
      onsubmit: e => {
        e.preventDefault();
        go(input.value);
      },
    },
    h('label', { for: 'say' }, 'Say something in signs'),
    h(
      'div.field',
      input,
      btn('', {
        icon: 'mic',
        aria: 'Speak instead of typing',
        kind: 'plain',
        on: () =>
          listen(t => {
            input.value = t;
            go(t);
          }),
      }),
      h('button.primary', { type: 'submit' }, h('span', 'Show in signs'))
    )
  );
  const first = !sessionStorage.greeted && !calm(),
    how = story(),
    talk = call(),
    tip = h('button.tip', { type: 'button', onclick: () => hello() }, 'Click me to say hello, drag to turn'),
    signer = h('div.signer', stage('open', host), tip, h('div.who', picker()), cap.el);
  main.append(
    h(
      'section.hero' + (first ? '.opens' : ''),
      h(
        'div.words',
        h('h1', h('span.rise', h('span', 'Speak with your hands.')), h('span.rise', h('span', 'Be understood.'))),
        h('p.nast', { lang: 'ur', dir: 'rtl' }, 'ہاتھوں سے بولیں، سب سمجھیں'),
        h(
          'p.lead',
          'Bayaan AI turns Pakistani Sign Language into English and Urdu sentences, and turns your words back into signs.'
        ),
        form,
        h(
          'div.try',
          { 'aria-label': 'Example sentences' },
          TRY.map(t =>
            h(
              'button',
              {
                type: 'button',
                dir: 'auto',
                lang: /[\u0600-\u06ff]/.test(t) ? 'ur' : null,
                onclick: () => {
                  input.value = t;
                  go(t);
                },
              },
              h('span', t)
            )
          )
        ),
        h('a.button.live', { href: '#/translate' }, icon('cam'), h('span', 'Translate my signs with the camera'))
      ),
      signer
    ),
    how,
    loom(),
    h(
      'section.meet',
      h(
        'div.inner',
        h(
          'div.head',
          h('h2', 'Sign in Google Meet and Zoom'),
          h(
            'p',
            'The browser extension writes your signs as captions into your own video, so everyone in the call can read them. The others install nothing.'
          ),
          h(
            'div.tools',
            h('a.button.primary', { href: '#/meetings' }, icon('plus'), h('span', 'Set up the extension')),
            h(
              'a.button',
              { href: '/practice-call.html', target: '_blank', rel: 'noopener' },
              icon('cam'),
              h('span', 'Try it with my camera')
            )
          )
        ),
        talk
      )
    ),
    doors()
  );
  // the character looks at the pointer, and the rings behind it follow a little
  const field = signer.querySelector('.stage'),
    hero = signer.parentNode;
  hero.addEventListener(
    'pointermove',
    e => {
      if (e.pointerType === 'touch' || calm()) return;
      const r = field.getBoundingClientRect(),
        x = (e.clientX - r.left - r.width / 2) / innerWidth,
        y = (e.clientY - r.top - r.height * 0.3) / innerHeight,
        cut = v => Math.max(-1, Math.min(1, v * 1.7));
      field.style.setProperty('--px', cut(x));
      field.style.setProperty('--py', cut(y));
      if (avatar.player) avatar.player.look = { x: cut(x), y: cut(y) };
    },
    { passive: true }
  );
  hero.addEventListener('pointerleave', () => {
    field.style.setProperty('--px', 0);
    field.style.setProperty('--py', 0);
    if (avatar.player) avatar.player.look = null;
  });
  // a click is a greeting, a drag turns the view
  let press = null;
  const hello = () => {
    const p = avatar.player;
    if (!p || p.playing) return;
    const t = [{ sign: '<wave>', text: 'Hello', mouth: 'hello', mood: 'happy' }];
    cap.set(t, avatar.ink);
    p.view(0, 1);
    p.play(t, { mood: 'happy' });
    tip.classList.add('gone');
  };
  host.addEventListener('pointerdown', e => {
    press = [e.clientX, e.clientY, performance.now()];
  });
  host.addEventListener('pointerup', e => {
    if (press && Math.hypot(e.clientX - press[0], e.clientY - press[1]) < 7 && performance.now() - press[2] < 450)
      hello();
    else tip.classList.add('gone');
    press = null;
  });
  // the character also takes part in the call further down: it comes back when this part is on the screen again
  const io = new IntersectionObserver(
    e => {
      if (e[0].isIntersecting && avatar.player && !host.firstChild)
        avatar
          .mount(host, cap.events(avatar), VIEW)
          .then(p => p.view(0, 1))
          .catch(() => {});
    },
    { threshold: 0.1 }
  );
  io.observe(signer);
  avatar
    .mount(host, cap.events(avatar), VIEW)
    .then(p => {
      if (!alive) return;
      p.view(0, 1);
      if (first) {
        sessionStorage.greeted = 1;
        const t = [
          { sign: '<wave>', text: 'Hello', mouth: 'hello', mood: 'happy' },
          { sign: 'happiness', text: 'Welcome', mouth: 'wel', mood: 'happy' },
          { sign: 'welcome(reception)', text: 'Welcome', mouth: 'come', mood: 'happy', same: true },
        ];
        const greet = () =>
          setTimeout(() => {
            if (alive && !p.tl) {
              cap.set(t, avatar.ink);
              p.play(t, { mood: 'happy' });
            }
          }, 700);
        // not while the loading animation still covers the page
        Promise.resolve(window.pageLoading?.opened).then(greet);
      }
    })
    .catch(() => {});
  return () => {
    alive = false;
    how.dispose();
    talk.dispose();
    io.disconnect();
    if (avatar.player) avatar.player.look = null;
    avatar.player?.stop();
    cap.dispose();
  };
}
// ---- put signs in a row, and read the sentence they make. The grammar is the one that the camera uses.
const TILES =
  'me tm mera tmhara mother papa friend teacher tomorrow today school hospital tea help name jao desire not what kesy'.split(
    ' '
  );
const PLAIN = { desire: 'Want' }; // the dictionary calls it "desire", in a sentence it means "want"
const ROWS = [
  ['tomorrow', 'me', 'school', 'jao'],
  ['today', 'mera', 'mother', 'school', 'jao', 'not'],
  ['me', 'tea', 'desire'],
  ['tm', 'hospital', 'jao', 'what'],
  ['tmhara', 'name', 'what'],
];
function loom() {
  let row = [],
    n = 0,
    asked = 0,
    round = 0,
    text = null;
  const tray = h('ol.tray', { 'aria-label': 'Your signs, in the order you sign them' }),
    en = h('p.en', { 'aria-live': 'polite' }),
    ur = h('p.nast', { lang: 'ur', dir: 'rtl' }),
    shelf = h('div.tiles', { role: 'group', 'aria-label': 'Signs' }),
    items = () => $$('li', tray);
  async function read() {
    const k = ++asked;
    try {
      const r = row.length
        ? await api('/api/signs-to-text', { signs: row.map(x => x.sign), speaker: app.set.speaker })
        : { english: '', urdu: '' };
      if (k !== asked) return;
      text = r;
      flow(en, r.english);
      flow(ur, r.urdu);
    } catch (e) {
      toast(e.message, 'bad');
    }
  }
  function add(sign, from) {
    if (row.length >= 9) {
      toast('Nine signs are enough for one sentence here.');
      return;
    }
    const x = { sign, id: n++ },
      w = app.word(sign);
    x.el = h(
      'li',
      h(
        'button',
        {
          type: 'button',
          title: 'Take it out',
          'aria-label': `Take out ${w.english}`,
          onclick: () => {
            row = row.filter(y => y !== x);
            glide(items, () => x.el.remove());
            read();
          },
        },
        film(w),
        h('span', PLAIN[sign] || w.english)
      )
    );
    row.push(x);
    tray.append(x.el);
    if (from && !calm()) {
      const a = from.getBoundingClientRect(),
        b = x.el.getBoundingClientRect();
      x.el.animate(
        {
          transform: [`translate(${a.left - b.left}px,${a.top - b.top}px) scale(1.06)`, 'none'],
          zIndex: [5, 5],
        },
        { duration: 460, easing: EASE }
      );
    }
    read();
  }
  function start(signs) {
    const k = ++round;
    row = [];
    tray.replaceChildren();
    if (!signs.length) read();
    signs.forEach((s, i) =>
      setTimeout(() => k === round && add(s, shelf.querySelector(`[data-sign="${s}"]`)), calm() ? 0 : i * 170)
    );
  }
  app.loaded.then(() => {
    shelf.append(
      ...TILES.filter(s => app.words.has(s)).map(s => {
        const w = app.word(s);
        return h(
          'button.tile',
          { type: 'button', 'data-sign': s, onclick: e => add(s, e.currentTarget) },
          film(w),
          h('span', PLAIN[s] || w.english),
          urdu(w.urdu)
        );
      })
    );
    ROWS[0].forEach(s => add(s));
    if (calm()) return;
    const tiles = $$('.tile', shelf);
    tiles.forEach(t => (t.style.opacity = 0));
    seen(shelf, () =>
      tiles.forEach((t, i) => {
        t.style.opacity = '';
        t.animate(
          { transform: ['scale(1.42) rotate(-4deg)', 'scale(.96)', 'none'], opacity: [0, 1, 1] },
          { duration: 420, delay: (i % 10) * 42 + Math.floor(i / 10) * 150, easing: 'ease-out', fill: 'backwards' }
        );
      })
    );
  });
  return h(
    'section.loom',
    h(
      'div.head',
      h('h2', 'Put signs in a row, and read the sentence'),
      h(
        'p',
        'Sign language has its own word order. Tap the signs as a signer would make them. The same grammar rules turn your camera signs into sentences.'
      )
    ),
    h(
      'div.bench',
      tray,
      h(
        'div.woven',
        en,
        ur,
        h(
          'div.tools',
          btn('Speak', {
            icon: 'speak',
            on: () => text?.english && speak(text.english, 'en'),
          }),
          btn('Show it signed', {
            icon: 'hand',
            on: () => text?.english && (location.hash = '#/sign/' + encodeURIComponent(text.english)),
          }),
          btn('Clear', { icon: 'clear', kind: 'plain', on: () => start([]) }),
          btn('Another example', {
            icon: 'star',
            kind: 'plain',
            on: () => {
              const k = ROWS.findIndex(r => r.join() === row.map(x => x.sign).join());
              start(ROWS[(k + 1) % ROWS.length]);
            },
          })
        )
      )
    ),
    shelf
  );
}
// films of our own characters for the signs of this page; other signs show the recording of the dictionary
const OURS = new Set([...TILES, 'elephant', 'camera', 'house', 'book']);
const film = w => {
  const src = OURS.has(w.id) ? `/assets/home/${w.id}.jpg` : w.sprite;
  return h('span.film' + (src ? '' : '.none'), { style: { '--src': `url("${src}")` }, 'aria-hidden': 'true' });
};
/** Two ways to go on: practise a sign, or look one up without leaving the page. */
const LEARN = ['tea', 'house', 'friend', 'mother', 'book', 'help', 'teacher', 'name'];
function doors() {
  let k = 0;
  const card = h('a.sample'),
    strip = h('div.strip'),
    none = h('p.none', { hidden: true }, 'No sign has this name. Try another word, or spell it with letters.'),
    input = h('input', {
      type: 'search',
      id: 'look',
      autocomplete: 'off',
      maxlength: 40,
      dir: 'auto',
      placeholder: 'For example tea, school or چائے',
      oninput: () => fill(),
    });
  function sample(move) {
    const w = app.word(LEARN[k % LEARN.length]);
    card.href = '#/practice/' + encodeURIComponent(w.id);
    card.setAttribute('aria-label', `Practise ${w.english}`);
    card.replaceChildren(film(w), h('span', h('b', w.english), urdu(w.urdu)));
    if (move && !calm())
      card.animate(
        { transform: ['rotate(5deg) translateX(46px) scale(.94)', 'none'], opacity: [0, 1] },
        { duration: 420, easing: EASE }
      );
  }
  function fill() {
    const q = input.value.trim().toLowerCase(),
      list = q
        ? app.list
            .map(w => {
              const e = w.english.toLowerCase(),
                u = w.urdu || '';
              return [e === q || u === q ? 0 : e.startsWith(q) ? 1 : e.includes(q) || u.includes(q) ? 2 : 9, w];
            })
            .filter(x => x[0] < 9)
            .sort((a, b) => a[0] - b[0] || a[1].english.length - b[1].english.length)
            .map(x => x[1])
        : ['mother', 'elephant', 'school', 'tea', 'camera'].filter(s => app.words.has(s)).map(s => app.word(s)),
      old = new Map($$('a', strip).map(a => [a.dataset.id, a])),
      next = list
        .slice(0, 5)
        .map(
          w =>
            old.get(w.id) ||
            h(
              'a',
              { href: '#/dictionary/' + encodeURIComponent(w.id), 'data-id': w.id },
              film(w),
              h('span', w.english)
            )
        );
    none.hidden = next.length > 0;
    glide(
      () => next.filter(a => old.has(a.dataset.id)),
      () => strip.replaceChildren(...next),
      300
    );
    if (!calm())
      next
        .filter(a => !old.has(a.dataset.id))
        .forEach((a, i) =>
          a.animate(
            { transform: ['scale(.7)', 'none'], opacity: [0, 1] },
            { duration: 300, delay: i * 30, easing: EASE, fill: 'backwards' }
          )
        );
  }
  app.loaded.then(() => {
    sample();
    fill();
  });
  return h(
    'section.doors',
    h(
      'div.learn',
      h(
        'div',
        h('h3', 'Learn to sign'),
        h('p', 'Watch the avatar, copy the sign and get a score from your camera.'),
        h(
          'div.tools',
          h('a.button.primary', { href: '#/practice' }, h('span', 'Start practising')),
          btn('Another sign', {
            icon: 'star',
            on: () => {
              k++;
              sample(true);
            },
          })
        )
      ),
      card
    ),
    h(
      'div.look',
      h('h3', h('label', { for: 'look' }, 'Look up a sign')),
      h('p', 'Search 788 signs in English or Urdu and see each one from any side.'),
      h('div.finder', icon('search'), input),
      strip,
      none
    )
  );
}
