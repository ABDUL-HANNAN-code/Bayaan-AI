// Search everything (Ctrl K): go to a page, look up a sign, or have a sentence signed.
import { h, icon, urdu, $$ } from './ui.js';
import { app } from './main.js';
const PLACES = [
  ['Signs to text', '#/translate', 'camera translate video read'],
  ['Text to signs', '#/sign', 'type speak avatar show'],
  ['Dictionary', '#/dictionary', 'look up words'],
  ['Practise', '#/practice', 'learn practice train score'],
  ['Teach a new sign or sentence', '#/teach', 'train training own signs record video add sentence name'],
  ['Teach Bayaan AI your signing', '#/practice/setup', 'set-up setup thirty signs'],
  ['Meetings', '#/meetings', 'google meet zoom extension captions'],
  ['Results', '#/results', 'accuracy tests measurements'],
  ['Settings', '#/settings', 'character theme voice ai names own signs'],
];
const norm = t => t.toLowerCase().replace(/[يى]/g, 'ی').replace(/ك/g, 'ک').trim();
export function palette() {
  if (document.querySelector('.palette')) return;
  let pick = 0,
    rows = [];
  const list = h('ul', { role: 'listbox', id: 'found' }),
    input = h('input', {
      type: 'text',
      placeholder: 'Search, or type a sentence to see it signed',
      'aria-label': 'Search everything',
      'aria-controls': 'found',
      autocomplete: 'off',
      dir: 'auto',
      oninput: () => find(),
    }),
    close = () => box.close(),
    box = h(
      'dialog.palette',
      {
        onclose: () => box.remove(),
        onclick: e => e.target === box && close(),
        onkeydown: e => {
          const d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
          if (d && rows.length) {
            e.preventDefault();
            mark((pick + d + rows.length) % rows.length);
          } else if (e.key === 'Enter' && rows[pick]) {
            e.preventDefault();
            go(rows[pick]);
          }
        },
      },
      h('div.ask-all', icon('search'), input, h('kbd', 'Esc')),
      list
    );
  const go = r => {
    close();
    location.hash = r.to;
  };
  function mark(i) {
    pick = i;
    $$('li', list).forEach((e, k) => e.setAttribute('aria-selected', k === i));
    list.children[i]?.scrollIntoView({ block: 'nearest' });
  }
  function find() {
    const q = norm(input.value),
      has = t => norm(t).includes(q);
    rows = PLACES.filter(p => !q || has(p[0]) || has(p[2])).map(p => ({ icon: 'page', name: p[0], to: p[1] }));
    if (q) {
      const signs = app.list
        .filter(s => has(s.english) || s.urdu.includes(q))
        .sort(
          (a, b) =>
            norm(b.english).startsWith(q) - norm(a.english).startsWith(q) || a.english.length - b.english.length
        )
        .slice(0, 6)
        .map(s => ({
          film: s.sprite,
          name: s.english,
          urdu: s.urdu,
          to: '#/dictionary/' + encodeURIComponent(s.id),
        }));
      const say = {
        icon: 'hand',
        name: `Show in signs: ${input.value.trim()}`,
        to: '#/sign/' + encodeURIComponent(input.value.trim()),
      };
      rows = /\s/.test(q) ? [say, ...signs, ...rows] : [...signs, ...rows, say];
    }
    list.replaceChildren(
      ...rows.map((r, i) =>
        h(
          'li',
          { role: 'option', onclick: () => go(r), onpointermove: () => pick !== i && mark(i) },
          r.film ? h('span.film', { style: { '--src': `url("${r.film}")` } }) : icon(r.icon),
          h('span', { dir: 'auto' }, r.name),
          r.urdu && urdu(r.urdu)
        )
      )
    );
    mark(0);
  }
  document.body.append(box);
  box.showModal();
  find();
}
