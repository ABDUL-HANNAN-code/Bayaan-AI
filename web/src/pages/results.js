import { h, urdu, fill, $$ } from '../ui.js';
import { seen, count } from '../motion.js';
import { app } from '../main.js';
import { api } from '../api.js';
const p1 = v => (v * 100).toFixed(1).replace(/\.0$/, '') + '%';
/** A long table with buttons to choose from and a search field.
 * kinds: [[name, label], ...], list(kind, words) returns the rows to show, row(x) returns the cells of one of them.
 * Phones have no room for the column of the class `small`. */
function finder({ kinds, hint, unit, columns, list, row }) {
  let kind = kinds[0][0];
  const body = h('tbody'),
    count = h('p.count', { 'aria-live': 'polite' }),
    input = h('input', { type: 'search', placeholder: hint, dir: 'auto', 'aria-label': hint, oninput: show });
  function show() {
    const found = list(kind, input.value.toLowerCase().trim());
    count.textContent = `${found.length} ${unit}`;
    fill(
      body,
      found.map(x => h('tr', row(x)))
    );
  }
  const button = ([name, label]) =>
    h(
      'button',
      {
        type: 'button',
        'aria-pressed': kind === name,
        onclick: e => {
          kind = name;
          for (const b of e.currentTarget.parentNode.children) b.setAttribute('aria-pressed', b === e.currentTarget);
          show();
        },
      },
      label
    );
  show();
  return [
    h('div.finder', h('div.topics', kinds.map(button)), h('div.field', input)),
    count,
    h(
      'div.scroll',
      h(
        'table.words',
        h(
          'thead',
          h(
            'tr',
            columns.map(c => (c.tagName === 'TH' ? c : h('th', c)))
          )
        ),
        body
      )
    ),
  ];
}
function tests(a) {
  const t = h(
    'table.facts',
    h('thead', h('tr', h('th', 'What was tested'), h('th', 'Result'), h('th', 'Tests'))),
    h(
      'tbody',
      a.tests.map(t =>
        h(
          'tr',
          h('td', h('b', t.name), h('div.small', t.how)),
          h('td.num.strong', t.result),
          h('td.num', String(t.n))
        )
      )
    )
  );
  return seen(t, () => $$('.strong', t).forEach(count));
}
function signs(a) {
  const reliable = new Set(a.reliable),
    all = Object.entries(a.words).map(([id, w]) => ({ id, ...w, s: app.word(id) }));
  all.sort((x, y) => y.ok / y.n - x.ok / x.n || y.n - x.n || x.s.english.localeCompare(y.s.english));
  return h(
    'section',
    h('h2', 'Every sign'),
    finder({
      kinds: [
        ['reliable', 'Reliable signs'],
        ['other', 'Other signs'],
        ['all', 'All'],
      ],
      hint: 'Find a sign',
      unit: 'signs',
      columns: ['English', 'Urdu', 'Correct', h('span.vh', 'Share'), h('th.small', 'Notes')],
      list: (kind, q) =>
        all.filter(
          w =>
            (kind === 'all' || (kind === 'reliable') === reliable.has(w.id)) &&
            (!q || w.s.english.toLowerCase().includes(q) || (w.s.urdu || '').includes(q))
        ),
      row: w => [
        h('td', h('a', { href: '#/dictionary/' + encodeURIComponent(w.id) }, w.s.english)),
        h('td', urdu(w.s.urdu || '')),
        h('td.num', `${w.ok} of ${w.n}`),
        h('td', h('span.bar', { style: { '--v': w.ok / w.n } })),
        h('td.small', w.mixed?.length ? 'Sometimes read as ' + w.mixed.map(m => app.word(m).english).join(', ') : ''),
      ],
    })
  );
}
function sentences(a) {
  return h(
    'section',
    h('h2', 'Sentences tested'),
    h('p', a.sentences_how),
    finder({
      kinds: [
        ['after', 'Reliable after the set-up'],
        ['once', 'Reliable at once'],
        ['all', 'All'],
      ],
      hint: 'Find a sentence',
      unit: 'sentences',
      columns: ['Sentence', 'Urdu', h('th.small', 'Signs'), 'Correct', 'After the set-up'],
      list: (kind, q) =>
        a.sentences.filter(
          s =>
            (kind === 'all' || (kind === 'once' ? s.reliable : s.reliable_after)) &&
            (!q || [s.english, s.urdu, s.gloss].some(x => x.toLowerCase().includes(q)))
        ),
      row: s => [
        h('td', s.english),
        h('td', urdu(s.urdu)),
        h('td.small', s.gloss),
        h('td.num', `${s.ok} of ${s.n}`),
        h('td.num', `${s.ok_after} of ${s.n}`),
      ],
    })
  );
}
export default function results(main) {
  let alive = true;
  const box = h('div.res', h('p', 'Loading the measurements'));
  main.append(h('h1', { 'data-title': 'Results' }, 'How accurate it is'), box);
  Promise.all([api('/api/accuracy'), app.loaded])
    .then(([a]) => {
      if (!alive) return;
      if (!a.overall) fill(box, h('p', 'There are no measurements in data/accuracy.json yet.'));
      else fill(box, h('p.lead', a.summary), tests(a), signs(a), sentences(a));
    })
    .catch(e => fill(box, h('p.bad', e.message)));
  return () => {
    alive = false;
  };
}
