import { h, btn, icon, urdu, toast, choice, calm, stage } from '../ui.js';
import { app, vocabulary } from '../main.js';
import { api, speak } from '../api.js';
import { CameraView } from '../cameraview.js';
import { flow, glide, burst } from '../motion.js';
import { upload, wait } from '../cutter.js';
const pct = v => Math.round(v * 100) + '%';
const film = x => {
  const s = app.word(x.label || x.id).sprite;
  return h('span.film' + (s ? '' : '.none'), { style: s ? { '--src': `url("${s}")` } : null, 'aria-hidden': 'true' });
};
/** Possible signs as moving pictures, so that nobody has to guess how they are made. */
const options = (L, use) =>
  L.map(x =>
    h(
      'button.guess',
      { type: 'button', onclick: () => use(x.label) },
      film(x),
      h('span', x.english),
      x.urdu && x.urdu !== x.english && urdu(x.urdu)
    )
  );
/** A field to look for the right sign. own(name): offered when the dictionary does not have the word. */
function search(done, own) {
  const list = h('ul', { hidden: true }),
    input = h('input', {
      type: 'text',
      placeholder: 'Type the right word',
      'aria-label': 'Type the right word',
      autocomplete: 'off',
      dir: 'auto',
      oninput: () => find(),
      onkeydown: e => {
        if (e.key === 'Enter') {
          e.preventDefault();
          list.querySelector('button')?.click();
        }
      },
    });
  function find() {
    const q = input.value.trim().toLowerCase(),
      starts = s => s.english.toLowerCase().startsWith(q),
      L = q
        ? app.list
            .filter(s => s.english.toLowerCase().includes(q) || s.urdu.includes(input.value.trim()))
            .sort((a, b) => starts(b) - starts(a) || a.english.length - b.english.length)
            .slice(0, 6)
        : [],
      same = L.some(s => s.english.toLowerCase() === q);
    list.replaceChildren(
      ...L.map(s =>
        h(
          'li',
          h('button', { type: 'button', onclick: () => done(s.id) }, film(s), h('span', s.english), urdu(s.urdu))
        )
      ),
      ...(own && q && !same
        ? [
            h(
              'li',
              h(
                'button',
                { type: 'button', onclick: () => own(input.value.trim()) },
                icon('plus'),
                h('span', `Teach it as a new sign: ${input.value.trim()}`)
              )
            ),
          ]
        : [])
    );
    list.hidden = !list.children.length;
  }
  return h('div.pick', icon('search'), input, list);
}
export default function translate(main) {
  const past = h('ol.past'),
    en = h('p.en', { 'aria-live': 'polite' }),
    ur = h('p.nast', { lang: 'ur', dir: 'rtl', 'aria-live': 'polite' }),
    line = h('div.line', { 'aria-label': 'Recognised signs' }),
    ask = h('div.ask'),
    gap = h('p.small', { hidden: true }),
    result = h('div.result');
  let cur = null,
    last = null, // the sentence that was finished before, it stays in the box until the next one has words
    words = [],
    said = '';
  en.dataset.empty = 'Your sentence appears here while you sign.';
  /** What the page says at the moment. live: this is still a guess, the hands are moving. */
  const write = (m, live = false) => {
    flow(en, m?.english || '');
    flow(ur, m?.urdu || '');
    result.classList.toggle('live', live);
    result.classList.toggle('done', !!m && !live && m === last);
  };
  const view = new CameraView(on, {});
  view.setup = () => {
    view.live.send({ type: 'mode', mode: mode });
    view.live.send({ type: 'options', speaker: app.set.speaker, hand: app.set.hand });
  };
  let mode = 'sentence';
  function chip(w, i) {
    const e = h(
      'button.w' + (w.ai ? '.ai' : '') + (w.confidence < 0.8 && !w.ai ? '.unsure' : ''),
      {
        type: 'button',
        title: w.ai ? 'Suggested by AI' : `${pct(w.confidence)} sure. Click to change.`,
        onclick: () => change(w, i),
      },
      h('span', w.english),
      urdu(w.urdu)
    );
    return e;
  }
  /** After a correction: offer to remember this way of making the sign. Only for recordings that hold a single sign. */
  function remember(label, clip, others) {
    if (others || !clip) return;
    const w = app.word(label);
    toast(`Shall Bayaan AI remember how you sign "${w.english}"?`, '', 12000, [
      'Remember it',
      () => view.live.send({ type: 'learn', label, clip }),
    ]);
  }
  /** The recording does not look like the sign. Remembering it by mistake would spoil the reading later. */
  function doubt(m) {
    const w = app.word(m.label);
    ask.replaceChildren(
      h(
        'div.card',
        h('p', `That movement does not look like the sign for "${m.english}". Compare it before Bayaan AI learns it:`),
        h(
          'div.row',
          h('div.guess.still', film(m), h('span', w.english), w.urdu && urdu(w.urdu)),
          h(
            'div.tools',
            btn('Do not remember it', { kind: 'primary', on: () => ask.replaceChildren() }),
            btn('This is my way, remember it', {
              on: () => {
                view.live.send({ type: 'learn', label: m.label, clip: m.clip, sure: true });
                ask.replaceChildren();
              },
            }),
            h('a.button.plain', { href: '#/dictionary/' + encodeURIComponent(m.label) }, h('span', 'See the sign'))
          )
        )
      )
    );
  }
  function learned(m) {
    vocabulary();
    burst(ask.previousElementSibling, 12);
    toast(
      m.label.startsWith('my:')
        ? `Saved as recording ${m.takes} of "${m.english}". Add more and train it on the page Teach.`
        : `Bayaan AI now also knows your way of signing "${m.english}".`,
      '',
      9000,
      m.takes
        ? ['Open Teach', () => (location.hash = '#/teach/' + encodeURIComponent(m.english))]
        : m.examples === 1 && [
        'Undo',
        () =>
          api('/api/my-signs/' + encodeURIComponent(m.label.replace(/^my:/, '')), undefined, 'DELETE')
            .then(() => vocabulary())
            .then(() => toast(`Forgot this way of signing "${m.english}".`))
            .catch(e => toast(e.message, 'bad')),
      ]
    );
  }
  function change(w, i) {
    const o = (w.alternatives || []).slice(0, 3),
      put = l => {
        const same = words.filter(x => x.clip === w.clip).length > 1;
        view.live.send({ type: 'replace', index: i, label: l });
        ask.replaceChildren();
        remember(l, w.clip, same);
      };
    ask.replaceChildren(
      h(
        'div.card',
        h('p', `Is "${w.english}" wrong? Choose what you signed:`),
        o.length > 0 && h('div.row', options(o, put)),
        h('div.row', search(put), btn('Keep it', { kind: 'plain', on: () => ask.replaceChildren() }))
      )
    );
  }
  function sentence(m) {
    // a later sign can correct an earlier one, so the words are compared with those on screen
    const old = words;
    cur = m;
    words = m.words;
    const had = w => old.some(o => o.label === w.label && o.clip === w.clip),
      turn = w => old.some(o => o.clip === w.clip),
      E = words.map(chip);
    const kept = new Map([...line.children].map(e => [e.dataset.key, e.getBoundingClientRect()]));
    E.forEach((e, i) => (e.dataset.key = words[i].clip + words[i].label));
    line.replaceChildren(...E);
    if (!calm())
      for (const e of E) {
        const a = kept.get(e.dataset.key),
          b = a && e.getBoundingClientRect();
        if (a && Math.abs(a.left - b.left) + Math.abs(a.top - b.top) > 1)
          e.animate(
            { transform: [`translate(${a.left - b.left}px,${a.top - b.top}px)`, 'none'] },
            { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' }
          );
      }
    E.forEach((e, i) => {
      const w = words[i];
      if (had(w)) e.classList.add('in');
      else if (turn(w)) e.classList.add('in', 'changed');
      else {
        view.ink.settle(e, w.t0 ?? -1e9, w.t1 ?? 1e9);
        setTimeout(() => e.classList.add('in'), 900);
      }
    });
    const shown = words.length;
    last = m.final && shown ? m : null;
    write(m);
    gap.textContent = m.note?.english || '';
    gap.hidden = !m.note || !(shown || m.note.maybe) || m.final;
    if (m.final && shown) {
      const l = h(
        'li',
        h('div', h('p', m.english), urdu(m.urdu, 'nast'), m.note && h('p.small', m.note.english)),
        btn('', { icon: 'speak', kind: 'plain', aria: 'Speak: ' + m.english, on: () => say(m) })
      );
      glide(
        () => past.children,
        () => past.prepend(l)
      );
      l.classList.add('comes');
      if (app.set.speak !== 'off' && said !== m.id) {
        said = m.id;
        say(m);
      }
      words = [];
      line.replaceChildren();
      ask.replaceChildren();
      past.parentNode.hidden = false;
    }
  }
  async function say(m) {
    const l = app.set.speak === 'ur' ? 'ur' : 'en',
      k = l === 'ur' ? 'urdu' : 'english';
    if (!(await speak(m.note ? `${m[k]} ${m.note[k]}` : m[k], l)))
      toast(
        l === 'ur'
          ? 'There is no Urdu voice on this computer yet. Run run_windows.bat once to install it.'
          : 'No voice was found on this computer.'
      );
  }
  function unknown(m) {
    const c = m.candidates.filter(x => x.label !== '<none>').slice(0, 4),
      put = l => {
        view.live.send({ type: 'add', label: l, clip: m.clip });
        ask.replaceChildren();
        remember(l, m.clip, m.known);
      },
      own = m.known
        ? null // the recording holds other signs too, it cannot become one new sign
        : name => {
            view.live.send({ type: 'learn', name, clip: m.clip });
            ask.replaceChildren();
          };
    ask.replaceChildren(
      h(
        'div.card',
        h(
          'p',
          c.length
            ? 'I am not sure about this sign. Was it one of these?'
            : 'I do not know this movement. What did you sign?'
        ),
        c.length > 0 && h('div.row', options(c, put)),
        h('div.row', search(put, own)),
        h(
          'div.tools',
          btn('It was not a sign', {
            on: () => {
              view.live.send({ type: 'skip', clip: m.clip });
              ask.replaceChildren();
            },
          }),
          btn('Ask AI', {
            icon: 'help',
            kind: 'plain',
            on: () => {
              if (!app.health.ai?.ready) {
                toast('AI help is not connected yet. You can set it up in Settings.');
                return;
              }
              view.live.send({ type: 'ask_ai', clip: m.clip });
            },
          })
        )
      )
    );
  }
  function answer(m, used) {
    const some = m.ok && m.signs.length;
    ask.replaceChildren(
      h(
        'div.card',
        h(
          'p',
          !m.ok
            ? m.message
            : some
              ? `AI suggestion (${m.level} confidence): ${m.english || m.signs.join(', ')}`
              : 'The AI did not recognise a sign either.'
        ),
        m.reason && h('p.small', m.reason),
        h(
          'div.row',
          some &&
            btn(used ? 'Take it out' : 'Use it', {
              on: () => {
                view.live.send({ type: used ? 'drop_ai' : 'use_ai', clip: m.clip });
                answer(m, !used);
              },
            }),
          btn('Close', { kind: 'plain', on: () => ask.replaceChildren() })
        )
      )
    );
  }
  function on(m) {
    if (m.type === 'preview') {
      if (m.words.length) write(m, true);
    } else if (m.type === 'words') ask.replaceChildren();
    else if (m.type === 'sentence') sentence(m);
    else if (m.type === 'unknown') unknown(m);
    else if (m.type === 'doubt') doubt(m);
    else if (m.type === 'ai_wait')
      ask.replaceChildren(
        h('div.card', h('p.wait', 'The AI is comparing your frames with the dictionary. This takes a few seconds.'))
      );
    else if (m.type === 'ai') answer(m, m.used);
    else if (m.type === 'learned') learned(m);
    else if (m.type === 'state') {
      // nothing came of the last movement: show the sentence as it was
      if (m.state === 'ready' && result.classList.contains('live')) write(words.length ? cur : last);
      result.classList.toggle('thinks', m.state === 'thinking');
    } else if (m.type === 'notice' || m.type === 'error') toast(m.message, m.type === 'error' ? 'bad' : '');
    else if (m.type === 'camera') tools.classList.toggle('live', m.on);
  }
  const vocab = choice(
    'Signs to look for',
    [
      ['everyday', 'Everyday signs first'],
      ['full', 'All signs alike'],
      ['spelling', 'Letters and numbers'],
    ],
    app.health.mode || 'everyday',
    v =>
      api('/api/mode', { mode: v })
        .then(() => {
          app.health.mode = v;
        })
        .catch(e => toast(e.message, 'bad'))
  );
  const look = h('div', h('span.lab', 'Signs to look for'), vocab),
    health = () => {
      look.hidden = !app.health.everyday;
      if (app.health.mode) vocab.set(app.health.mode);
    };
  addEventListener('bayaan-health', health);
  health();
  const copy = () => {
    const t = cur && cur.english ? `${cur.english}\n${cur.urdu}` : '';
    if (!t) {
      toast('There is no sentence to copy yet.');
      return;
    }
    navigator.clipboard.writeText(t).then(() => toast('Copied the sentence.'));
  };
  const tools = h(
    'div.tools',
    btn('Stop camera', { icon: 'stop', on: () => view.stop(), kind: 'onlylive' }),
    btn('Undo last word', { icon: 'undo', on: () => view.live.send({ type: 'undo' }) }),
    btn('Clear', {
      icon: 'clear',
      on: () => {
        view.live.send({ type: 'clear' });
        ask.replaceChildren();
      },
    }),
    btn('Finish sentence', { icon: 'check', on: () => view.live.send({ type: 'finish' }) })
  );
  const use = h(
    'div.tools',
    btn('Speak', {
      icon: 'speak',
      on: () => (cur?.english ? say(cur) : toast('There is no sentence to speak yet.')),
    }),
    btn('Copy', { icon: 'copy', on: copy })
  );
  result.append(en, ur, gap, use);
  main.append(
    h('h1', { 'data-title': 'Signs to text' }, 'Sign, and read it as a sentence'),
    h(
      'div.desk',
      h('div.left', stage('wide.fit', view.box), line, tools),
      h(
        'aside.right',
        result,
        ask,
        h(
          'div.opts',
          h(
            'div',
            h('span.lab', 'How you sign'),
            choice(
              'How you sign',
              [
                ['sentence', 'Whole sentences'],
                ['word', 'One word at a time'],
              ],
              mode,
              v => {
                mode = v;
                view.live.send({ type: 'mode', mode: v });
              }
            )
          ),
          look,
          h(
            'div',
            h('span.lab', 'Speak finished sentences'),
            choice(
              'Speak finished sentences',
              [
                ['off', 'No'],
                ['en', 'English'],
                ['ur', 'Urdu'],
              ],
              app.set.speak,
              v => app.save('speak', v)
            )
          ),
          h(
            'div',
            h('span.lab', 'Is a sign often read wrongly when you make it?'),
            h('a.button', { href: '#/practice/setup' }, icon('hand'), h('span', 'Teach Bayaan AI your signing'))
          )
        ),
        h('section.history', { hidden: true }, h('h2', 'Conversation'), past)
      ),
      video(say)
    )
  );
  return () => {
    removeEventListener('bayaan-health', health);
    view.dispose();
  };
}
// ---- translate a recorded video
function video(say) {
  const out = h('div.vout'),
    file = h('input', {
      type: 'file',
      accept: 'video/*',
      id: 'vfile',
      onchange: () => {
        if (file.files[0]) send(file.files[0]);
      },
    });
  let player = null;
  /** Shows the video and how far it is. ready(step) sends it and answers with the words. */
  async function follow(src, ready) {
    const bar = h('progress', { max: 1, value: 0 }),
      p = h('p', 'Following the hands');
    player = h('video', { src, controls: true, playsinline: true });
    out.replaceChildren(player, p, bar);
    out.scrollIntoView({ block: 'center', behavior: calm() ? 'auto' : 'smooth' });
    try {
      const j = await ready(j => {
        bar.value = j.progress || 0;
        if (j.state === 'reading') {
          p.textContent = 'Reading the signs';
          bar.removeAttribute('value');
        }
      });
      bar.remove();
      p.remove();
      const box = h('div');
      out.append(box);
      words(j, box);
      box.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' });
    } catch (e) {
      bar.remove();
      p.className = 'bad';
      p.textContent = e.message;
    }
  }
  /** What was read. A click on a word shows its moment in the video, and lets the user correct it. */
  function words(j, box) {
    const ask = h('div.ask'),
      line = h(
        'div.line',
        j.words.map(w =>
          h(
            'button.w.in' + (w.confidence < 0.7 ? '.unsure' : ''),
            {
              type: 'button',
              title: pct(w.confidence) + ' sure. Click to see this moment, or to correct it.',
              onclick: () => {
                if (w.from !== undefined) {
                  player.currentTime = w.from;
                  player.play();
                }
                correct(j, w, ask, box);
              },
            },
            h('span', w.english),
            urdu(w.urdu)
          )
        )
      );
    box.replaceChildren(
      ...(j.words.length
        ? [line, h('p.small', 'Is a word wrong? Click it.'), ask, h('p.en', j.english), h('p.nast', { lang: 'ur', dir: 'rtl' }, j.urdu)]
        : [h('p', 'No sign was recognised in this video.')]),
      h(
        'div.tools',
        j.words.length > 0 && btn('Speak', { icon: 'speak', on: () => say(j) }),
        h('a.button', { href: '#/teach' }, icon('hand'), h('span', 'Teach with videos')),
        btn('Ask AI', { icon: 'help', on: e => ai(j.job, e.currentTarget) })
      )
    );
  }
  function correct(j, w, ask, box) {
    const parts = [[w.from ?? 0, w.to ?? j.seconds]],
      learn = async body => {
        try {
          const r = await api(`/api/video/${j.job}/learn`, { ...body, parts });
          if (r.doubt) return doubt(body);
          if (!r.kept) throw new Error(r.problems[0]);
          vocabulary();
          if (body.name) {
            ask.replaceChildren();
            const n = r.mine.find(m => m.name === body.name)?.takes.length;
            toast(`Saved as recording ${n} of "${body.name}". Add more and train it on the page Teach.`, '', 9000, [
              'Open Teach',
              () => (location.hash = '#/teach/' + encodeURIComponent(body.name)),
            ]);
            return;
          }
          toast(`Bayaan AI learned this way of signing "${app.word(body.label).english}" and has read the video again.`);
          words({ ...(await api(`/api/video/${j.job}/again`, {})), job: j.job }, box);
        } catch (e) {
          toast(e.message, 'bad');
        }
      },
      doubt = body => {
        const s = app.word(body.label);
        ask.replaceChildren(
          h(
            'div.card',
            h('p', `This movement does not look like the sign for "${s.english}" in the dictionary. Signs can differ from school to school.`),
            h(
              'div.row',
              h('div.guess.still', film(s), h('span', s.english), urdu(s.urdu)),
              h(
                'div.tools',
                btn('Do not learn it', { kind: 'primary', on: () => ask.replaceChildren() }),
                btn('It is right, learn it', { on: () => learn({ ...body, sure: true }) })
              )
            )
          )
        );
      };
    ask.replaceChildren(
      h(
        'div.card',
        h('p', `Is "${w.english}" wrong? Choose what the video shows here:`),
        w.alternatives?.length > 0 &&
          h(
            'div.row',
            options(w.alternatives.slice(0, 3), label => learn({ label }))
          ),
        h(
          'div.row',
          search(
            label => learn({ label }),
            name => learn({ name, kind: 'word' })
          ),
          btn('Keep it', { kind: 'plain', on: () => ask.replaceChildren() })
        )
      )
    );
  }
  async function ai(job, b) {
    if (!app.health.ai?.ready) {
      toast('AI help is not connected yet. You can set it up in Settings.');
      return;
    }
    b.disabled = true;
    try {
      const r = await api('/api/video/' + job + '/ai', {});
      out.append(
        h(
          'div.card',
          h(
            'p',
            r.ok
              ? r.signs.length
                ? `AI suggestion (${r.level} confidence): ${r.english}`
                : 'The AI did not recognise a sign either.'
              : r.message
          ),
          r.ok && r.urdu && h('p.nast', { lang: 'ur', dir: 'rtl' }, r.urdu),
          r.reason && h('p.small', r.reason)
        )
      );
    } catch (e) {
      toast(e.message, 'bad');
    }
    b.disabled = false;
  }
  async function send(f) {
    await follow(URL.createObjectURL(f), step => upload(f, 'sentence', step));
    file.value = '';
  }
  const list = h('div.samples');
  api('/api/samples')
    .then(L => {
      const open = async s => {
        const name = encodeURIComponent(s.file);
        await follow('/samples/' + name, async step => wait((await api('/api/samples/' + name, {})).job, step));
      };
      for (const [kind, title] of [
        ['sentence', 'Sample videos of whole sentences'],
        ['word', 'Sample videos of single signs'],
      ]) {
        const some = L.filter(s => s.kind === kind);
        if (some.length)
          list.append(
            h('p.lab', title),
            h(
              'div.row',
              some.map(s => btn(s.english, { on: () => open(s) }))
            )
          );
      }
    })
    .catch(() => {});
  return h(
    'section.video',
    h('h2', 'Translate a video'),
    h('label.button', { for: 'vfile' }, icon('upload'), h('span', 'Choose a video')),
    h('p.small', 'Of a long video, only the first minute is read.'),
    file,
    out,
    list
  );
}
