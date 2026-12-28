import { h, btn, icon, urdu, stage, $$, calm } from '../ui.js';
import { EASE } from '../motion.js';
import { app, avatar } from '../main.js';
const ORDER = [
  'All',
  'People',
  'Actions',
  'Describing',
  'Places',
  'Time',
  'Food',
  'Animals',
  'Things',
  'Grammar',
  'Phrases',
  'Letters',
  'Numbers',
];
const norm = t => t.toLowerCase().replace(/[يى]/g, 'ی').replace(/ك/g, 'ک').trim();
export default function dictionary(main, args) {
  let topic = 'All',
    q = '',
    shown = 0,
    items = [],
    alive = true;
  const grid = h('ul.signs'),
    count = h('p.count', { 'aria-live': 'polite' }),
    end = h('div.end');
  const input = h('input', {
    type: 'search',
    id: 'find',
    placeholder: 'Search in English or Urdu',
    dir: 'auto',
    oninput: () => {
      q = norm(input.value);
      fill();
    },
  });
  const only = h('input', { type: 'checkbox', id: 'rel', onchange: () => fill() });
  const tabs = h(
    'div.topics',
    { role: 'group', 'aria-label': 'Topic' },
    ORDER.map(t =>
      h(
        'button',
        {
          type: 'button',
          'aria-pressed': t === topic,
          onclick: e => {
            topic = t;
            $$('button', tabs).forEach(b => b.setAttribute('aria-pressed', b === e.currentTarget));
            fill();
          },
        },
        t
      )
    )
  );
  function cell(s) {
    const b = h(
      'button',
      { type: 'button', onclick: e => open(s, e.currentTarget) },
      s.sprite
        ? h('span.film', { style: { '--src': `url("${s.sprite}")` }, 'aria-hidden': 'true' })
        : h('span.film.none'),
      h('span.en', s.english),
      urdu(s.urdu),
      s.reliable &&
        h('span.ok', { title: 'Recognised reliably from the camera' }, icon('check'), h('span.vh', 'Reliable'))
    );
    return h('li', b);
  }
  function more() {
    const n = items.slice(shown, shown + 60).map(cell);
    if (!shown && !calm())
      n.slice(0, 24).forEach((e, i) =>
        e.animate(
          { opacity: [0, 1], transform: ['scale(.86)', 'none'] },
          { duration: 320, delay: i * 16, easing: EASE, fill: 'backwards' }
        )
      );
    shown += n.length;
    grid.append(...n);
  }
  const often = new Map(app.setup.map((s, i) => [s.id || s, i])),
    usual = s => often.get(s.id) ?? 99;
  function fill() {
    items = app.list.filter(
      s =>
        (topic === 'All' || s.topic === topic) &&
        (!only.checked || s.reliable) &&
        (!q || norm(s.english).includes(q) || s.urdu.includes(q) || norm(s.id).includes(q))
    );
    if (q)
      items.sort(
        (a, b) => norm(b.english).startsWith(q) - norm(a.english).startsWith(q) || a.english.length - b.english.length
      );
    else if (topic === 'All') items.sort((a, b) => usual(a) - usual(b)); // the signs people need most come first
    shown = 0;
    grid.replaceChildren();
    more();
    const two = items.filter(s => s.parts).length,
      one = items.length - two;
    count.textContent = items.length
      ? [one && `${one} sign${one === 1 ? '' : 's'}`, two && `${two} word${two === 1 ? '' : 's'} made of two signs`]
          .filter(Boolean)
          .join(' and ')
      : 'No sign matches. Try another word, or spell it on the Text to signs page.';
  }
  const io = new IntersectionObserver(
    e => {
      if (e[0].isIntersecting && shown < items.length) more();
    },
    { rootMargin: '600px' }
  );
  io.observe(end);
  main.append(
    h('h1', { 'data-title': 'Dictionary' }, 'Look up a sign'),
    h(
      'div.finder',
      h('label.vh', { for: 'find' }, 'Search'),
      h('div.field', icon('search'), input),
      h('label.check', only, h('span', 'Only signs the camera reads reliably'))
    ),
    tabs,
    count,
    grid,
    end
  );
  let sheet = null;
  function open(s, from) {
    const host = h('div.host'),
      parts = s.parts || [s.id],
      close = () => {
        avatar.player?.stop();
        sheet.close();
      };
    const again = () =>
      avatar.player?.play(
        parts.map(p => ({ sign: p, text: app.word(p).english, mouth: app.word(p).english })),
        { loop: true }
      );
    const vids = s.video
      ? h(
          'details.real',
          {
            ontoggle: e => {
              const v = e.currentTarget.querySelector('video');
              e.currentTarget.open ? v.play().catch(() => {}) : v.pause();
            },
          },
          h('summary', 'Compare with the original recording'),
          h('video', { src: s.video, controls: true, loop: true, muted: true, playsinline: true, preload: 'none' }),
          h('p.small', 'Hamza Foundation Academy for the Deaf, CC BY 4.0. Needs internet.')
        )
      : null;
    sheet = h(
      'dialog.sheet',
      {
        onclose: () => {
          avatar.player?.stop();
          sheet.remove();
        },
        onclick: e => {
          if (e.target === sheet) close();
        },
      },
      h(
        'div.inner',
        stage('', host),
        h(
          'div.info',
          h('button.x', { type: 'button', 'aria-label': 'Close', onclick: close }, icon('close')),
          h('h2', s.english),
          h('p.nast', { lang: 'ur', dir: 'rtl' }, s.urdu),
          h(
            'p',
            s.reliable
              ? 'The camera reads this sign reliably.'
              : s.tests
                ? `The camera read this sign correctly in ${s.correct} of ${s.tests} tests with people it had never seen.`
                : s.parts
                  ? 'A compound: these signs together make one word.'
                  : 'This sign has not been tested with the camera.'
          ),
          h(
            'div.tools',
            btn('Play again', { icon: 'play', on: again }),
            btn('Slow', {
              pressed: false,
              on: e => {
                const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
                e.currentTarget.setAttribute('aria-pressed', on);
                avatar.player.rate = on ? 0.5 : 1;
              },
            }),
            h('a.button', { href: '#/practice/' + encodeURIComponent(s.id), onclick: close }, 'Practise this sign')
          ),
          h(
            'div.tools',
            btn('Left side', { kind: 'plain', on: () => avatar.player.view(0.8, 1) }),
            btn('Front', { kind: 'plain', on: () => avatar.player.view(0, 1) }),
            btn('Right side', { kind: 'plain', on: () => avatar.player.view(-0.8, 1) })
          ),
          vids
        )
      )
    );
    document.body.append(sheet);
    sheet.showModal();
    if (from && !calm()) {
      // the card itself grows into the window
      const a = from.getBoundingClientRect(),
        b = sheet.getBoundingClientRect();
      sheet.animate(
        {
          transform: [
            `translate(${a.left + a.width / 2 - b.left - b.width / 2}px,${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${a.width / b.width},${a.height / b.height})`,
            'none',
          ],
          opacity: [0.2, 1, 1],
        },
        { duration: 440, easing: EASE }
      );
    }
    avatar
      .mount(host)
      .then(p => {
        if (!sheet.isConnected) return;
        p.rate = 1;
        p.view(0, 1);
        again();
      })
      .catch(() => {});
  }
  app.loaded.then(() => {
    if (!alive) return;
    fill();
    if (args[0]) {
      const s = app.list.find(x => x.id === args[0]);
      if (s) open(s);
    }
  });
  return () => {
    alive = false;
    io.disconnect();
    avatar.player?.stop();
    sheet?.remove();
  };
}
