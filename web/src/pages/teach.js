// Teach: the user records a sign or a sentence three times (camera or video), and both networks are trained with it.
import { h, btn, icon, urdu, toast, choice, calm, stage, fill } from '../ui.js';
import { app, vocabulary } from '../main.js';
import { api } from '../api.js';
import { CameraView } from '../cameraview.js';
import { burst, flow } from '../motion.js';
import { cutter } from '../cutter.js';
const WANT = 3; // recordings that we ask for
const seconds = s => s.toFixed(1) + ' s';
const count = (n, what) => `${n} ${what}${n === 1 ? '' : 's'}`;
export default function teach(main, args) {
  let alive = true,
    data = { mine: [], job: { state: 'idle' }, waiting: false },
    kind = 'word',
    chosen = false, // has the user said which kind it is? Until then the number of words decides
    phase = 'idle', // of the camera: idle, count (3, 2, 1), record, check (the server looks at it), try
    clock = 0,
    asked = 0; // moment of the last question to the server
  // ---- 1. what
  const english = h('input', {
      type: 'text',
      id: 'meaning',
      maxlength: 60,
      autocomplete: 'off',
      placeholder: 'For example: I love you',
      oninput: () => {
        if (!text() || chosen === 'opened') chosen = false;
        const k = text().includes(' ') && !inDictionary() ? 'sentence' : 'word';
        if (!chosen && k !== kind) kinds.set((kind = k));
        draw();
      },
    }),
    ur = h('input', { type: 'text', id: 'meaningur', maxlength: 60, dir: 'rtl', lang: 'ur', oninput: () => tell() }),
    exists = h('p.small', { hidden: true }),
    kinds = choice(
      'What do you want to teach?',
      [
        ['word', 'One sign'],
        ['sentence', 'A whole sentence'],
      ],
      kind,
      v => {
        kind = v;
        chosen = true;
        tell();
        draw();
      }
    );
  const text = () => english.value.trim().replace(/\s+/g, ' ');
  /** The dictionary has this word already: the user then teaches another way of making it. */
  const inDictionary = () => app.list.find(s => s.english.toLowerCase() === text().toLowerCase()) || null,
    known = () => (kind === 'word' ? inDictionary() : null);
  const lesson = () => {
    const k = known();
    return {
      name: k ? k.id : text(),
      english: k ? k.english : text(),
      urdu: k ? k.urdu : ur.value.trim(),
      kind,
      known: !!k,
    };
  };
  const entry = (l = lesson()) => data.mine.find(m => m.name === l.name && m.known === l.known);
  // ---- 2. record
  const big = h('div.count', { hidden: true, 'aria-hidden': 'true' }),
    says = h('p.says', { 'aria-live': 'polite' }),
    takes = h('ol.takes', { 'aria-label': 'Recordings' }),
    shutter = h('button.shutter', { type: 'button', onclick: () => press() }, h('i'), h('span')),
    time = h('span.time', { 'aria-hidden': 'true' });
  const view = new CameraView(on, { invite: 'Start the camera. Your head, shoulders and both hands should fit in the picture.' });
  view.box.append(big);
  view.rest = () => data.job.state === 'training' && phase === 'idle'; // the whole computer is there for the training
  view.setup = () => {
    view.live.send({ type: 'options', hand: app.set.hand, speaker: app.set.speaker });
    if (phase === 'try') view.live.send({ type: 'mode', mode: 'sentence' });
    else tell();
  };
  function tell() {
    if (view.cam.on && phase !== 'try') view.live.send({ type: 'mode', mode: 'teach', teach: lesson() });
  }
  function set(p, words) {
    phase = p;
    view.box.classList.toggle('recording', p === 'record');
    shutter.classList.toggle('on', p === 'record');
    shutter.lastChild.textContent = p === 'record' ? 'Stop' : p === 'count' ? 'Get ready' : 'Start recording';
    shutter.disabled = p === 'check';
    big.hidden = p !== 'count';
    if (p !== 'record') time.textContent = '';
    if (words !== undefined) {
      says.textContent = words;
      says.classList.remove('bad');
    }
    status();
    draw();
  }
  function status() {
    if (!view.cam.on || phase === 'try') return;
    const [k, t] = {
      idle: ['ready', 'Ready. Press Start.'],
      count: ['ready', 'Get ready'],
      record: ['signing', 'Recording'],
      check: ['thinking', 'Checking the recording'],
    }[phase];
    view.say(k, t);
  }
  /** Start and stop. */
  async function press() {
    if (phase === 'record') return stop();
    if (phase === 'count') {
      clearInterval(clock);
      return set('idle', '');
    }
    if (!text()) {
      english.focus();
      toast(kind === 'word' ? 'Type the meaning of the sign first.' : 'Type the sentence first.');
      return;
    }
    if (!app.health.ok) return toast('The recogniser is still loading. Try again in a few seconds.');
    if (!view.cam.on && !(await view.start())) return;
    if (!alive) return;
    result.hidden = true;
    let n = 3;
    set('count', 'Lower your hands. Begin to sign when the red frame appears.');
    tell();
    const tick = () => {
      if (!view.cam.on) return clearInterval(clock), set('idle', '');
      if (!n) return begin();
      big.replaceChildren(h('b', String(n--)));
    };
    tick();
    clock = setInterval(tick, 800);
  }
  function begin() {
    clearInterval(clock);
    view.live.send({ type: 'take', do: 'start' });
    const t0 = performance.now();
    set('record', 'Sign now. Lower your hands at the end, then press Stop.');
    clock = setInterval(() => (time.textContent = seconds((performance.now() - t0) / 1000)), 100);
  }
  function stop() {
    clearInterval(clock);
    view.live.send({ type: 'take', do: 'stop' });
    set('check', 'Checking the recording');
  }
  function saved(m) {
    clearInterval(clock); // the server stops a very long recording by itself
    if (m.ok) {
      data.mine = m.mine;
      const n = entry()?.takes?.length || 0;
      set(
        'idle',
        n < WANT
          ? `Recording ${n} of ${WANT} is saved. Do the same once more.`
          : 'All recordings are saved. Now train Bayaan AI with them.'
      );
      burst(takes.children[n - 1] || takes, 12);
      vocabulary();
      ask();
    } else {
      set('idle', m.message);
      says.classList.add('bad');
    }
  }
  /** The way of both hands, as ink in a star. */
  const star = path => {
    const s = h('span.star', { 'aria-hidden': 'true' }),
      all = (path || []).flat();
    if (!all.length) return s;
    const xs = all.map(p => p[0]),
      ys = all.map(p => p[1]),
      a = Math.min(...xs),
      b = Math.min(...ys),
      size = Math.max(Math.max(...xs) - a, Math.max(...ys) - b, 0.6),
      mx = (size - (Math.max(...xs) - a)) / 2 - a,
      my = (size - (Math.max(...ys) - b)) / 2 - b,
      at = p => `${(((p[0] + mx) / size) * 44 + 28).toFixed(1)} ${(((p[1] + my) / size) * 44 + 28).toFixed(1)}`;
    s.innerHTML = `<svg viewBox="0 0 100 100">${path
      .map((q, k) => (q.length > 1 ? `<polyline class="${k ? 'r' : 'l'}" points="${q.map(at).join(' ')}"/>` : ''))
      .join('')}</svg>`;
    return s;
  };
  function drawTakes() {
    const e = entry(),
      T = e?.takes || [],
      n = Math.max(WANT, T.length + (T.length >= WANT && phase === 'record' ? 1 : 0));
    takes.replaceChildren(
      ...Array.from({ length: n }, (_, i) => {
        const t = T[i],
          now = i === T.length && ['record', 'check', 'count'].includes(phase);
        return h(
          'li' + (t ? '.has' : '') + (now ? '.now' : '') + (t?.odd ? '.odd' : ''),
          star(t?.path),
          h('b', t ? seconds(t.seconds) : `${i + 1}`),
          t?.odd && h('span.small', 'Looks different from the others'),
          t &&
            btn('Delete', {
              kind: 'plain',
              aria: `Delete recording ${i + 1}`,
              on: () => change('/api/my-signs/' + encodeURIComponent(e.name) + '/' + t.id),
            })
        );
      })
    );
  }
  async function change(path) {
    try {
      take(await api(path, undefined, 'DELETE'));
      vocabulary();
    } catch (e) {
      toast(e.message, 'bad');
    }
  }
  // ---- 3. train
  const panel = h('div.training'),
    result = h('div.result', { hidden: true }, h('p.en', { 'aria-live': 'polite' }), h('p.nast', { lang: 'ur', dir: 'rtl' }));
  let shown = '';
  function drawPanel() {
    const j = data.job,
      e = entry(),
      n = e?.takes?.length || 0,
      others = data.mine.filter(m => m !== e && m.takes && m.state !== 'trained').length;
    // the panel is built once for each situation, so that a button does not disappear under the mouse
    const now = JSON.stringify([j.state === 'training', j.state === 'failed' && j.message, e?.state, n, others, data.waiting, e?.name]);
    if (j.state === 'training') {
      if (shown !== now)
        fill(
          panel,
          h('p.doing', 'Bayaan AI is learning'),
          h('progress', { max: 1, value: 0, 'aria-label': 'Training' }),
          h('div.curve'),
          h('p.small.step'),
          btn('Cancel', { kind: 'plain', on: () => api('/api/teach/stop', {}).then(take) })
        );
      panel.querySelector('progress').value = j.steps ? j.step / j.steps : 0;
      panel.querySelector('.curve').innerHTML = curve(j.curve || []);
      panel.querySelector('.step').textContent = j.step
        ? `Round ${j.step} of ${j.steps}. ${Math.round(j.right * 100)}% of the changed recordings are read correctly.`
        : 'Making changed versions of your recordings.';
    } else if (shown !== now) {
      const go = (label, kind) => btn(label, { kind, icon: 'hand', on: train });
      if (e?.state === 'trained') fill(panel, ...report(e), others > 0 && go(`Train ${count(others, 'more lesson')}`));
      else if (n)
        fill(
          panel,
          h(
            'p',
            n < WANT
              ? `${count(n, 'recording')} so far. With ${WANT} the result is clearly better.`
              : `${count(n, 'recording')} of "${e.english}" ${e.state === 'changed' ? 'since the last training' : 'are ready'}.`
          ),
          go('Train Bayaan AI', n < WANT ? '' : 'primary'),
          h('p.small', 'It takes one to two minutes and happens on this computer.')
        );
      else if (data.waiting)
        fill(panel, h('p', `${count(others, 'lesson')} not trained yet.`), go('Train Bayaan AI', 'primary'));
      else fill(panel, h('p.small', 'After three recordings you can train Bayaan AI here.'));
      if (j.state === 'failed') panel.prepend(h('p.bad', j.message));
    }
    shown = now;
  }
  /** What the training has reached, in words. */
  function report(e) {
    const own = e.check?.own || [],
      ok = own.filter(p => p > 0.5).length,
      like = e.check?.like?.[0],
      w = like && app.word(like[0]);
    return [
      h('p.doing.ok', icon('check'), `"${e.english}" is trained`),
      h(
        'ul.facts',
        h('li', `${ok} of ${own.length} recordings are recognised.`),
        data.check && h('li', `${data.check.taken} of ${data.check.tests} old signs in the check were disturbed.`),
        like && like[1] > 0.6 && h('li', `It resembles the sign "${w.english}". They can be mixed up.`)
      ),
      btn(phase === 'try' ? 'Reading your signs' : 'Try it', { kind: 'primary', icon: 'cam', disabled: phase === 'try', on: attempt }),
    ];
  }
  const curve = C => {
    if (C.length < 2) return '<svg viewBox="0 0 300 70" aria-hidden="true"></svg>';
    const last = C[C.length - 1],
      all = data.job.steps || last[0],
      at = c => `${((c[0] / all) * 296 + 2).toFixed(1)} ${(64 - c[2] * 58).toFixed(1)}`;
    return `<svg viewBox="0 0 300 70" role="img" aria-label="Share read correctly in every round"><path class="grid" d="M0 6h300M0 35h300M0 64h300"/><polyline points="${C.map(at).join(' ')}"/><circle r="4" cx="${at(last).split(' ')[0]}" cy="${at(last).split(' ')[1]}"/></svg>`;
  };
  async function train() {
    try {
      take(await api('/api/teach/train', {}));
    } catch (e) {
      toast(e.message, 'bad');
    }
  }
  // ---- 4. try it
  async function attempt() {
    phase = 'try';
    if (view.cam.on) view.setup();
    else if (!(await view.start())) return set('idle', '');
    set('try', 'Sign it, or something else, and see what Bayaan AI reads.');
    shutter.lastChild.textContent = 'Record again';
    result.hidden = false;
    flow(result.children[0], '');
    flow(result.children[1], '');
    result.children[0].dataset.empty = 'Your sentence appears here.';
    shown = '';
    drawPanel();
  }
  function on(m) {
    if (m.type === 'take') saved(m);
    else if (m.type === 'camera' && !m.on && phase !== 'idle') {
      clearInterval(clock);
      set('idle', '');
    } else if (phase === 'try') {
      const s = m.type === 'preview' ? m.words.length : m.type === 'sentence' && m.words.length;
      if (s) {
        flow(result.children[0], m.english);
        flow(result.children[1], m.urdu);
      } else if (m.type === 'unknown') flow(result.children[0], 'Not recognised');
    } else if (m.type === 'state' || m.type === 'open' || m.type === 'camera') status();
    if (m.type === 'error') toast(m.message, 'bad');
  }
  // ---- everything that was taught
  const list = h('ul.taught');
  function drawList() {
    const L = data.mine.filter(m => m.takes);
    list.replaceChildren(
      ...L.map(m =>
        h(
          'li' + (m === entry() ? '.now' : ''),
          h('b', m.english),
          m.urdu !== m.english ? urdu(m.urdu) : h('i'),
          h(
            'span.small',
            `${m.kind === 'sentence' ? 'Sentence' : m.known ? 'Your way of this sign' : 'Sign'}, ${count(m.takes.length, 'recording')}`
          ),
          h(
            'span.mark.' + m.state,
            { new: 'Not trained yet', changed: 'New recordings, train again', trained: 'Trained' }[m.state]
          ),
          btn('Open', { on: () => open(m) }),
          btn('Delete', {
            kind: 'plain',
            aria: 'Delete ' + m.english,
            on: () => confirm(`Delete "${m.english}" and its recordings?`) && change('/api/my-signs/' + encodeURIComponent(m.name)),
          })
        )
      )
    );
    all.hidden = !L.length;
  }
  function open(m) {
    kind = m.kind || 'word';
    chosen = 'opened';
    kinds.set(kind);
    english.value = m.english;
    ur.value = m.urdu === m.english ? '' : m.urdu;
    tell();
    draw();
    english.scrollIntoView({ block: 'center', behavior: calm() ? 'auto' : 'smooth' });
  }
  // ---- the state of the server
  function take(d) {
    const was = data.job.state;
    data = d;
    if (was === 'training' && d.job.state === 'done') {
      vocabulary();
      setTimeout(() => alive && burst(panel, 26), 60);
      if (phase === 'idle') set('idle', 'Trained. Press "Try it", or add more recordings and train again.');
    }
    draw();
    if (d.job.state === 'training') {
      if (view.rest()) view.ink.clear();
      ask(600);
    }
  }
  let timer = 0;
  function ask(wait = 0) {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const n = ++asked;
      try {
        const d = await api('/api/teach');
        if (alive && n === asked) take(d);
      } catch {
        if (alive) ask(1500); // the recogniser is still loading
      }
    }, wait);
  }
  function draw() {
    const k = known(),
      guess = !chosen && kind === 'sentence';
    exists.hidden = !k && !guess;
    if (guess) exists.replaceChildren('More than one word, so this is taught as a sentence. Is it only one sign? Then choose "One sign".');
    if (k)
      exists.replaceChildren(
        `The dictionary has "${k.english}" already. You are teaching your own way of making it. `,
        h('a', { href: '#/dictionary/' + encodeURIComponent(k.id) }, 'See the sign')
      );
    ur.disabled = !!k;
    ur.placeholder = k ? k.urdu : kind === 'word' ? 'علی' : 'میں تم سے پیار کرتا ہوں';
    english.placeholder = kind === 'word' ? 'For example: Zoom' : 'For example: I love you';
    drawTakes();
    drawPanel();
    drawList();
  }
  // ---- videos
  const videos = h('div.videos'),
    file = h('input', {
      type: 'file',
      accept: 'video/*',
      multiple: true,
      id: 'tfile',
      onchange: () => {
        for (const f of file.files)
          videos.append(
            cutter(f, async (job, parts) => {
              if (!text()) {
                english.focus();
                throw new Error('Type at the top what these videos show.');
              }
              const r = await api(`/api/video/${job}/learn`, { ...lesson(), parts });
              take({ ...data, ...r });
              vocabulary();
              return r;
            })
          );
        file.value = '';
      },
    });
  const all = h('section.all', { hidden: true }, h('h2', 'What you have taught'), list);
  function key(e) {
    if (e.key !== ' ' || /^(INPUT|TEXTAREA|BUTTON|A|SELECT|VIDEO)$/.test(document.activeElement?.tagName)) return;
    e.preventDefault();
    press();
  }
  addEventListener('keydown', key);
  main.append(
    h('h1', { 'data-title': 'Teach' }, 'Teach a new sign or sentence'),
    h('p.lead', 'Show it three times. Then both neural networks are trained with your recordings.'),
    h(
      'div.what',
      h('div', h('span.lab', 'What do you want to teach?'), kinds),
      h('div', h('label', { for: 'meaning' }, 'Meaning in English'), english),
      h('div', h('label', { for: 'meaningur' }, 'Meaning in Urdu'), ur)
    ),
    exists,
    h(
      'div.desk',
      h('div.left', stage('wide.fit', view.box), h('div.deck', shutter, time, says)),
      h('aside.right', h('div', h('h2', 'Recordings'), takes), h('div', h('h2', 'Training'), panel), result)
    ),
    h(
      'section.video',
      h('h2', 'Use videos'),
      h('p', 'Videos of other people work too. Bayaan AI finds the movements in them, and you choose which ones show the sign. Of a long video, only the first minute is read.'),
      h('label.button', { for: 'tfile' }, icon('upload'), h('span', 'Choose videos')),
      file,
      videos
    ),
    all
  );
  set('idle', 'Press Start, make the sign once, press Stop.' + (matchMedia('(hover: hover)').matches ? ' The space key works too.' : ''));
  app.loaded.then(() => {
    if (!alive) return;
    if (args[0]) {
      const m = app.mine.find(m => m.name === args[0]);
      if (m) open(m);
      else english.value = args[0];
    }
    ask();
  });
  return () => {
    alive = false;
    removeEventListener('keydown', key);
    clearInterval(clock);
    clearTimeout(timer);
    view.dispose();
  };
}
