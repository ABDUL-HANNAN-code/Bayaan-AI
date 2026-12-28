import { h, btn, toast, choice, store, stage, fill } from '../ui.js';
import { burst, flow } from '../motion.js';
import { app, avatar, vocabulary } from '../main.js';
import { CameraView } from '../cameraview.js';
const SETS = {
  'Most used': [], // the 30 signs of data/vocabulary.json that occur most often in everyday sentences
  Greetings: ['me', 'tm', 'name', 'friend', 'good', 'happiness', 'family', 'house', 'school', 'teacher'],
  Family: ['mother', 'papa', 'brother', 'sister', 'son', 'daughter', 'husband', 'wife', 'family', 'friend'],
  Everyday: ['today', 'tomorrow', 'morning', 'night', 'tea', 'milk', 'work', 'help', 'wait', 'time'],
  Questions: ['what', 'when', 'who', 'whom', 'kesy', 'time', 'name', 'age', 'place', 'tm'],
  Letters: 'abcdefghijklmnopqrstuvwxyz'.split('').map(c => c + '(single-handed-letter)'),
};
export default function practice(main, args) {
  if (args[0] === 'setup') {
    store.set('set', 'Most used');
    args = [];
  }
  let alive = true,
    set = args[0] ? '' : store.get('set', 'Most used'),
    i = 0,
    run = 0,
    done = false, // the set-up is finished: further movements are not judged
    next = 0; // timer that moves on to the next sign
  if (!args[0] && !SETS[set]) set = 'Most used';
  const score = store.get('scores', {}),
    host = h('div.host'),
    word = h('h2.word'),
    ur = h('p.nast', { lang: 'ur', dir: 'rtl' }),
    out = h('div.out', { 'aria-live': 'polite' }),
    dots = h('ol.dots'),
    about = h('p.lead'),
    guided = () => set === 'Most used',
    taught = s => app.mine.some(m => m.known && m.name === s),
    good = s => (score[s] || 0) >= 60;
  const list = () => (args[0] ? [args[0]] : (guided() ? app.setup : SETS[set]).filter(s => app.words.has(s)));
  let L = [];
  const view = new CameraView(on, {
    invite: 'Start the camera and copy the avatar. You get a score each time you lower your hands.',
  });
  view.setup = () => {
    view.live.send({ type: 'options', hand: app.set.hand });
    target();
  };
  const target = () => view.live.send({ type: 'mode', mode: 'practice', target: L[i] });
  const show = () => avatar.player?.play([{ sign: L[i], text: '', mouth: app.word(L[i]).english }], { loop: true });
  /** Go to the next sign. The set-up skips signs that are settled and ends with a summary. */
  function forward() {
    const open = guided() ? L.map((s, k) => k).filter(k => !good(L[k]) && !taught(L[k]) && k !== i) : null;
    if (open && !open.length) return summary();
    i = open ? (open.find(k => k > i) ?? open[0]) : (i + 1) % L.length;
    load();
  }
  function summary() {
    done = true;
    const own = L.filter(taught).length,
      ok = L.filter(s => good(s) && !taught(s)).length;
    fill(
      out,
      h(
        'div',
        h('p.verdict', 'Bayaan AI knows your signing now.'),
        h('p', `${ok} signs are read correctly` + (own ? `, and ${own} more in your own way.` : '.'))
      ),
      h('a.button.primary', { href: '#/translate' }, h('span', 'Translate a sentence'))
    );
    burst(out, 26);
    marks();
  }
  /** The score, in a star that fills up. */
  function mark(s, ok) {
    const e = h('div.score' + (ok ? '.good' : ''), h('i'), h('b', String(s)));
    requestAnimationFrame(() => requestAnimationFrame(() => e.style.setProperty('--v', s / 100)));
    if (ok) setTimeout(() => burst(e, s > 88 ? 18 : 10), 320);
    return e;
  }
  function marks() {
    [...dots.children].forEach((d, k) => {
      d.firstChild.classList.toggle('done', good(L[k]));
      d.firstChild.classList.toggle('own', taught(L[k]));
    });
  }
  function load() {
    clearTimeout(next);
    done = false;
    L = list();
    i = Math.min(i, L.length - 1);
    about.textContent = guided()
      ? 'These 30 signs carry most everyday sentences. Make each one once. If Bayaan AI reads one differently, let it learn your way.'
      : 'Watch the avatar, then make the sign yourself.';
    const w = app.word(L[i]);
    flow(word, w.english);
    flow(ur, w.urdu);
    out.replaceChildren(h('p', 'Watch the sign, then do it yourself.'));
    dots.replaceChildren(
      ...L.map((s, k) =>
        h(
          'li',
          h('button', {
            type: 'button',
            class: k === i ? 'now' : '',
            'aria-label': app.word(s).english,
            'aria-current': k === i ? 'true' : null,
            onclick: () => {
              i = k;
              load();
            },
          })
        )
      )
    );
    marks();
    if (view.cam.on) target();
    show();
  }
  function on(m) {
    if (m.type === 'learned') {
      toast(`Bayaan AI now also knows your way of signing "${m.english}".`);
      vocabulary().then(() => {
        if (!alive) return;
        marks();
        if (guided() && m.label === L[i]) forward();
      });
    } else if (m.type === 'doubt' && m.label === L[i]) {
      // one wrong recording would make Bayaan AI read this sign everywhere, so it asks once more
      fill(
        out,
        h(
          'div',
          h('p.verdict', `That movement is very different from "${m.english}".`),
          h('p', 'Watch the avatar once more. If this really is your way, Bayaan AI will learn it.')
        ),
        btn('I will try again', { kind: 'primary', on: () => load() }),
        btn('Learn it anyway', {
          on: e => {
            e.currentTarget.disabled = true;
            view.live.send({ type: 'learn', label: m.label, clip: m.clip, sure: true });
          },
        })
      );
    }
    if (m.type !== 'practice' || done) return;
    const s =
      m.rank === 0
        ? Math.round(60 + 40 * Math.min(1, m.confidence / 0.9))
        : m.rank !== null && m.rank < 4
          ? Math.round(28 + 24 * m.confidence + (4 - m.rank) * 4)
          : Math.round(12 * Math.min(1, m.confidence * 8));
    score[L[i]] = Math.max(score[L[i]] || 0, s);
    store.set('scores', score);
    const ok = m.rank === 0;
    run = ok ? run + 1 : 0;
    clearTimeout(next);
    if (ok && guided()) next = setTimeout(forward, 1600);
    const other = m.best.find(x => x.label !== L[i]);
    fill(
      out,
      mark(s, ok),
      h(
        'div',
        h(
          'p.verdict',
          ok
            ? s > 88
              ? 'Excellent. That is clear to read.'
              : 'Correct. Make the hand shape a little clearer for a higher score.'
            : m.rank !== null
              ? 'Almost. Compare your hand with the avatar.'
              : 'That did not match yet.'
        ),
        !ok && other && h('p', `Your movement looked more like "${other.english}".`),
        !ok && guided() && h('p', 'Are you sure that you signed it right? Then let Bayaan AI learn your way.'),
        run > 2 && h('p', `${run} correct in a row.`)
      ),
      ok && L.length > 1 && btn('Next sign', { kind: 'primary', icon: 'page', on: forward }),
      !ok &&
        btn('Learn my way', {
          kind: guided() ? 'primary' : '',
          title: 'Use this when you are sure that you made the right sign',
          on: e => {
            e.currentTarget.disabled = true;
            view.live.send({ type: 'learn', label: m.target, clip: m.clip });
          },
        })
    );
    marks();
  }
  main.append(
    h(
      'div.headline',
      h('h1', { 'data-title': 'Practise' }, 'Copy the sign'),
      !args[0] &&
        choice(
          'Set',
          Object.keys(SETS).map(s => [s, s]),
          set,
          v => {
            set = v;
            store.set('set', v);
            i = 0;
            load();
          }
        )
    ),
    args[0] ? h('span.vh') : about,
    h('div.pair', stage('', host), stage('wide', view.box)),
    h(
      'div.lesson',
      h('div.title', word, ur),
      out,
      h(
        'div.tools',
        btn('Show again', { icon: 'play', on: show }),
        btn('Slow', {
          pressed: false,
          on: e => {
            const o = e.currentTarget.getAttribute('aria-pressed') !== 'true';
            e.currentTarget.setAttribute('aria-pressed', o);
            avatar.player.rate = o ? 0.5 : 1;
          },
        }),
        btn('Skip', {
          kind: 'plain',
          on: () => {
            i = (i + 1) % L.length;
            load();
          },
        }),
        !args[0] &&
          btn('Start again', {
            kind: 'plain',
            title: 'Forget the scores of this set. What Bayaan AI learned from you stays.',
            on: () => {
              L.forEach(s => delete score[s]);
              store.set('scores', score);
              i = 0;
              load();
            },
          })
      ),
      dots
    )
  );
  avatar
    .mount(host)
    .then(async p => {
      await app.loaded;
      if (!alive) return;
      p.rate = 1;
      p.view(0, 1);
      L = list();
      if (guided())
        i = Math.max(
          0,
          L.findIndex(s => !good(s) && !taught(s))
        );
      load();
    })
    .catch(() => {});
  return () => {
    alive = false;
    clearTimeout(next);
    view.dispose();
    avatar.player?.stop();
  };
}
