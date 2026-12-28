// Row of words below the avatar. Each word fills with the ink of its own sign.
import { h, urdu, $$ } from './ui.js';
import { app } from './main.js';
/** Server tokens -> one avatar token per sign. */
export function toTokens(r) {
  const o = [];
  r.tokens.forEach((t, g) =>
    t.signs
      .filter(s => s !== '<please>')
      .forEach((s, i) => {
        const w = app.word(s),
          letter = /^([a-z])\(/.exec(s);
        o.push({
          sign: s,
          group: g,
          spell: t.spell,
          close: t.close,
          gesture: s[0] === '<',
          text: t.spell ? (letter ? letter[1].toUpperCase() : s) : t.text || w.english,
          mouth: t.spell ? '' : (w.english || t.text).toLowerCase(),
          negative: s === 'not',
          same: i > 0 && !t.spell, // a word of two signs is one word, a spelled word shows its letters
        });
      })
  );
  return o;
}
export class Caption {
  constructor() {
    this.el = h('div.caption', { 'aria-live': 'off' });
    this.items = [];
  }
  dispose() {
    this.items = [];
  }
  set(tokens, ink) {
    this.ink = ink;
    this.tokens = tokens;
    let last = null;
    this.items = tokens.map(t => {
      if (t.same && last) return last;
      const e = h(
        'span.w' + (t.spell ? '.letter' : '') + (t.close ? '.close' : ''),
        {
          dir: 'auto',
          title: t.gesture
            ? 'A common gesture. The dictionary has no sign for this word'
            : t.close
              ? 'Shown with the closest sign in the dictionary'
              : null,
        },
        t.text
      );
      last = e;
      return e;
    });
    this.el.replaceChildren(...new Set(this.items));
  }
  events(av, more = {}) {
    return {
      ...more,
      token: (i, T) => {
        if (this.i !== undefined && this.items[this.i]) this.items[this.i].classList.remove('now');
        if (i >= 0 && this.items[i]) {
          const e = this.items[i];
          e.classList.add('now', 'in');
          // only the row of words scrolls, never the page
          const { offsetTop: top, offsetHeight: high } = e,
            box = this.el;
          if (box.scrollHeight > box.clientHeight)
            box.scrollTo({ top: top - box.offsetTop - (box.clientHeight - high) / 2, behavior: 'smooth' });
        }
        this.i = i;
        more.token?.(i, T);
      },
      play: T => {
        $$('.w', this.el).forEach(e => e.classList.remove('in', 'now'));
        more.play?.(T);
      },
    };
  }
}
