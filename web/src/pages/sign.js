import { h, btn, icon, toast, choice, store, stage, reach } from '../ui.js';
import { app, avatar } from '../main.js';
import { api } from '../api.js';
import { listen, languageOf } from '../listen.js';
import { Caption, toTokens } from '../caption.js';
import { picker } from '../characters.js';
const EXAMPLES = [
  'What is your name?',
  'I want to go to school',
  'My mother is a teacher',
  'Tomorrow is a holiday',
  'میں لاہور میں رہتا ہوں',
  'mujhe chai chahiye',
];
export default function sign(main, args) {
  let alive = true,
    last = null,
    loop = false;
  const host = h('div.host'),
    cap = new Caption(),
    bar = h('input.seek', { type: 'range', min: 0, max: 1000, value: 0, 'aria-label': 'Position in the sentence' }),
    note = h('div.note', { 'aria-live': 'polite' });
  const text = h('textarea', {
    id: 'text',
    rows: 3,
    maxlength: 600,
    dir: 'auto',
    placeholder: 'For example: I want to go to the hospital',
  });
  text.value = args[0] || store.get('last', '');
  const play = btn('Pause', {
    icon: 'pause',
    on: () => {
      const p = avatar.player;
      if (!p?.tl) return go();
      p.playing ? p.pause() : p.resume();
    },
  });
  const face = p => {
    play.replaceChildren(icon(p ? 'pause' : 'play'), h('span', p ? 'Pause' : 'Play again'));
  };
  const more = {
    time: u => {
      if (document.activeElement !== bar) bar.value = u * 1000;
      else bar.value = u * 1000;
    },
    play: () => face(true),
    resume: () => face(true),
    pause: () => face(false),
    end: () => face(false),
    stop: () => face(false),
  };
  bar.addEventListener('input', () => {
    const p = avatar.player;
    if (p?.tl) {
      p.pause();
      p.seek(bar.value / 1000);
    }
  });
  async function go() {
    const t = text.value.trim();
    if (!t) {
      text.focus();
      toast('Type or say a sentence first.');
      return;
    }
    store.set('last', t);
    try {
      const r = await api('/api/text-to-signs', { text: t, style: app.set.style });
      const k = toTokens(r);
      if (!alive) return;
      if (!k.length) {
        toast('There is nothing to sign in that text.');
        return;
      }
      const p = await avatar.mount(host, cap.events(avatar, more));
      if (!alive) return;
      last = { k, r };
      cap.set(k, avatar.ink);
      reach(host);
      p.rate = app.set.rate;
      p.play(k, { question: r.question, negative: r.negative, loop });
      note.replaceChildren(
        ...[
          r.spelled.length &&
            h(
              'p',
              'Spelled with the hand alphabet, because the dictionary has no sign: ',
              h('b', r.spelled.join(', '))
            ),
          r.gestures.length &&
            h(
              'p',
              'Shown with a common gesture, because the dictionary has no sign: ',
              h('b', r.gestures.join(', '))
            ),
          r.close.length && h('p', 'Shown with the closest sign: ', h('b', r.close.join(', '))),
          r.question &&
            h(
              'p',
              r.question === 'yesno'
                ? 'A yes or no question: watch the raised eyebrows.'
                : 'A question: the question word comes last, with lowered eyebrows.'
            ),
        ].filter(Boolean)
      );
    } catch (e) {
      toast(e.message, 'bad');
    }
  }
  const mic = btn('Speak', {
    icon: 'mic',
    on: () =>
      listen(
        t => {
          text.value = t;
          go();
        },
        t => {
          text.value = t;
        },
        v => mic.classList.toggle('on', v)
      ),
  });
  main.append(
    h('h1', { 'data-title': 'Text to signs' }, 'Type or speak, and watch it signed'),
    h(
      'div.desk',
      h(
        'div.left',
        stage('wide.sign', host),
        h(
          'div.player',
          play,
          bar,
          btn('Repeat', {
            icon: 'loop',
            pressed: false,
            on: e => {
              loop = !loop;
              e.currentTarget.setAttribute('aria-pressed', loop);
              if (avatar.player?.tl) avatar.player.tl.o.loop = loop;
            },
          })
        ),
        cap.el
      ),
      h(
        'aside.right',
        h(
          'form',
          {
            onsubmit: e => {
              e.preventDefault();
              go();
            },
          },
          h('label', { for: 'text' }, 'Your sentence'),
          text,
          h(
            'div.tools',
            h('button.primary', { type: 'submit' }, 'Show in signs'),
            mic,
            choice(
              'Language you speak',
              [
                ['en-US', 'English'],
                ['ur-PK', 'اردو'],
              ],
              languageOf(),
              v => store.set('speech', v)
            )
          )
        ),
        h(
          'div.examples',
          h('span.lab', 'Try one of these'),
          h(
            'div',
            ...EXAMPLES.map(t =>
              h(
                'button.chip' + (/[\u0600-\u06ff]/.test(t) ? '.nast' : ''),
                {
                  type: 'button',
                  dir: 'auto',
                  onclick: () => {
                    text.value = t;
                    go();
                  },
                },
                t
              )
            )
          )
        ),
        note,
        h(
          'div.opts',
          h(
            'div',
            h('span.lab', 'Grammar'),
            choice(
              'Grammar',
              [
                ['natural', 'Sign language order'],
                ['full', 'Every word'],
              ],
              app.set.style,
              v => {
                app.save('style', v);
                if (last) go();
              }
            )
          ),
          h(
            'div',
            h('span.lab', 'Speed'),
            choice(
              'Speed',
              [
                ['0.6', 'Slow'],
                ['1', 'Normal'],
                ['1.35', 'Fast'],
              ],
              String(app.set.rate),
              v => {
                app.save('rate', +v);
                if (avatar.player) avatar.player.rate = +v;
              }
            )
          ),
          h('div', h('span.lab', 'Who signs'), picker()),
          h(
            'div',
            h('span.lab', 'View'),
            choice(
              'View',
              [
                ['0', 'Front'],
                ['.75', 'Left'],
                ['-.75', 'Right'],
                ['z', 'Hands'],
              ],
              '0',
              v => (v === 'z' ? avatar.player?.view(0, 1.35) : avatar.player?.view(+v, 1))
            )
          )
        )
      )
    )
  );
  text.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      go();
    }
  });
  avatar
    .mount(host, cap.events(avatar, more))
    .then(p => {
      if (!alive) return;
      p.view(0, 1);
      face(false);
      if (args[0]) go();
    })
    .catch(() => {});
  return () => {
    alive = false;
    avatar.player?.stop();
    cap.dispose();
  };
}
