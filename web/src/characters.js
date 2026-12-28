// The people who sign on the page, and the row of portraits to choose one.
import { h, $$, toast } from './ui.js';
import { app, avatar } from './main.js';
/** lift: moves the picture up for tall people, so that the head stays in it */
export const CHARACTERS = [
  { id: 'woman-blazer', name: 'Sara', look: 'red blazer' },
  { id: 'man-suit', name: 'Bilal', look: 'black suit', lift: 0.035 },
  { id: 'woman-pink', name: 'Zara', look: 'pink jacket' },
  { id: 'man-shirt', name: 'Usman', look: 'white shirt', lift: 0.03 },
  { id: 'female', name: 'Fatima', look: 'headscarf' },
  { id: 'male', name: 'Ahmed', look: 'shalwar kameez' },
];
export const character = id => CHARACTERS.find(c => c.id === id) || CHARACTERS[0];
/** Portraits. Every picker on the page shows the same choice, because it is the same setting. */
export function picker() {
  const mark = () =>
      $$('button', g).forEach(b => {
        const on = b.dataset.id === app.set.model;
        b.setAttribute('aria-checked', on);
        b.tabIndex = on ? 0 : -1;
      }),
    choose = async c => {
      app.save('model', c.id);
      mark();
      g.setAttribute('aria-busy', 'true');
      try {
        await avatar.player?.setModel(c.id);
      } catch (e) {
        toast(e.message, 'bad');
        if (avatar.player?.model) app.save('model', avatar.player.model);
        mark();
      }
      g.removeAttribute('aria-busy');
    },
    g = h(
      'div.people',
      { role: 'radiogroup', 'aria-label': 'Who signs' },
      CHARACTERS.map(c =>
        h(
          'button',
          { type: 'button', role: 'radio', 'data-id': c.id, onclick: () => choose(c) },
          h('span.face', h('img', { src: `/assets/characters/${c.id}.jpg`, alt: '', width: 260, height: 260 })),
          h('b', c.name),
          h('span.look', c.look)
        )
      )
    );
  g.addEventListener('keydown', e => {
    const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!d) return;
    e.preventDefault();
    const B = $$('button', g),
      n = B[(B.indexOf(document.activeElement) + d + B.length) % B.length];
    n.focus();
    n.click();
  });
  mark();
  return g;
}
