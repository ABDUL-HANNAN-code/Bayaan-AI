// Small helpers shared by all pages.
export const $ = (s, r = document) => r.querySelector(s),
  $$ = (s, r = document) => [...r.querySelectorAll(s)];
/** Like replaceChildren, but skips false and null. */
export const fill = (e, ...k) => {
  e.replaceChildren(...k.flat(3).filter(x => x !== null && x !== undefined && x !== false));
  return e;
};
/** h('button.primary',{onclick},'Text',child) builds an element. */
export function h(tag, props, ...kids) {
  const [name, ...cls] = tag.split('.'),
    e = document.createElement(name || 'div');
  if (cls.length) e.className = cls.join(' ');
  if (props && (props.nodeType || typeof props !== 'object' || Array.isArray(props))) {
    kids.unshift(props);
    props = null;
  }
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || (v === false && !k.startsWith('aria-'))) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k.startsWith('aria-')) e.setAttribute(k, String(v));
    else if (k === 'html') e.innerHTML = v;
    else if (k === 'style' && typeof v === 'object')
      for (const [a, b] of Object.entries(v)) e.style.setProperty(a, b);
    else if (k in e && k !== 'list' && k !== 'form' && typeof v !== 'string') e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(3))
    if (c !== null && c !== undefined && c !== false) e.append(c.nodeType ? c : document.createTextNode(c));
  return e;
}
const I = {
  mic: '<path d="M12 3.5a2.8 2.8 0 0 1 2.8 2.8v5a2.8 2.8 0 0 1-5.6 0v-5A2.8 2.8 0 0 1 12 3.5zM6.2 11a5.8 5.8 0 0 0 11.6 0M12 17v3.5"/>',
  cam: '<path d="M3.5 7.5h11v9h-11zM14.500 10.700l6-3v8.600l-6-3"/>',
  play: '<path d="M8 5.500v13l10.500-6.500z" class="fill"/>',
  pause: '<path d="M8 5.500v13M16 5.500v13" class="thick"/>',
  speak:
    '<path d="M4 9.500v5h3.500l4.500 3.800V5.700L7.500 9.500zM15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a7.800 7.800 0 0 1 0 11"/>',
  undo: '<path d="M8.500 5 4.500 9l4 4M5 9h9a5 5 0 0 1 0 10h-3"/>',
  clear: '<path d="M5 7h14M10 7V4.800h4V7M7 7l.8 12h8.400L17 7M10.300 10.500v5M13.700 10.500v5"/>',
  copy: '<path d="M8.500 8.500h11v11h-11zM15.500 8.500v-4h-11v11h4"/>',
  upload: '<path d="M12 15.500V4.500M7.800 8.600 12 4.500l4.200 4.100M4.500 15v4.500h15V15"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  stop: '<path d="M7 7h10v10H7z" class="fill"/>',
  loop: '<path d="M5 11V9.500A3.500 3.500 0 0 1 8.500 6H18M15.300 3.300 18 6l-2.700 2.700M19 13v1.500a3.500 3.500 0 0 1-3.500 3.500H6M8.700 20.700 6 18l2.700-2.700"/>',
  check: '<path d="m5 12.800 4.400 4.200L19 7.500"/>',
  help: '<path d="M9.200 9.300a2.900 2.900 0 1 1 4.300 2.500c-1 .6-1.500 1.100-1.500 2.300M12 17.300v.2"/>',
  star: '<path d="m12 3 2.600 2.700h3.700v3.700L21 12l-2.700 2.600v3.700h-3.700L12 21l-2.600-2.700H5.700v-3.700L3 12l2.700-2.600V5.700h3.700z"/>',
  page: '<path d="M5 12h13M13 6.500l5.500 5.500-5.500 5.500"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  hand: '<path d="M8 12.500V6.300a1.500 1.500 0 0 1 3 0V11m0-6.200a1.500 1.500 0 0 1 3 0V11m0-4.700a1.500 1.500 0 0 1 3 0v7.200c0 4-2.200 6.700-5.700 6.700-3 0-4.300-1.700-5.500-4L4.300 13a1.500 1.500 0 0 1 2.600-1.500L8 13"/>',
  search: '<circle cx="10.500" cy="10.500" r="5.500"/><path d="m15 15 4.500 4.500"/>',
};
export const icon = n => {
  const s = h('span.ic', { 'aria-hidden': 'true' });
  s.innerHTML = `<svg viewBox="0 0 24 24">${I[n] || ''}</svg>`;
  return s;
};
export const btn = (label, o = {}) =>
  h(
    'button' + (o.kind ? '.' + o.kind : ''),
    {
      type: 'button',
      onclick: o.on,
      title: o.title,
      disabled: o.disabled,
      'aria-pressed': o.pressed === undefined ? null : String(o.pressed),
      'aria-label': o.aria,
    },
    o.icon && icon(o.icon),
    label && h('span', label)
  );
/** A short message. `act`: [label, function] adds a button to it. */
export function toast(text, kind = '', ms = 5200, act) {
  const t = h(
    'div.toast' + (kind ? '.' + kind : ''),
    h('span', text),
    act &&
      h(
        'button.act',
        {
          type: 'button',
          onclick: () => {
            act[1]();
            t.remove();
          },
        },
        act[0]
      ),
    h('button', { type: 'button', 'aria-label': 'Close', onclick: () => t.remove() }, icon('close'))
  );
  $('#toasts').append(t);
  t.style.setProperty('--ms', ms + 'ms');
  setTimeout(() => {
    t.classList.add('gone');
    setTimeout(() => t.remove(), 300);
  }, ms);
  return t;
}
/** Few movements: asked for in Windows, or on the settings page. */
export const calm = () =>
  matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.dataset.motion === 'calm';
/** The indigo field behind a signer, with the rings of an ajrak that turn while somebody signs. */
/** After a click on "show": on a small screen the signer can be outside the window. */
export function reach(host) {
  const e = host.closest('.signer, .stage'),
    r = e.getBoundingClientRect(),
    seen = Math.min(r.bottom, innerHeight) - Math.max(r.top, 0);
  if (seen < 0.6 * Math.min(r.height, innerHeight))
    e.scrollIntoView({ block: r.height < innerHeight ? 'center' : 'start', behavior: calm() ? 'auto' : 'smooth' });
}
export const stage = (cls, ...kids) =>
  h('div.stage' + (cls ? '.' + cls : ''), h('div.sun', { 'aria-hidden': 'true' }, h('i'), h('i'), h('i')), ...kids);
export const urdu = (t, cls = '') => h('span.ur' + (cls ? '.' + cls : ''), { lang: 'ur', dir: 'rtl' }, t);
/** Segmented choice: options [[value,label]] */
export function choice(name, options, value, on) {
  const g = h('div.choice', { role: 'radiogroup', 'aria-label': name });
  const thumb = h('i.thumb', { 'aria-hidden': 'true' }),
    place = () => {
      const b = $('[aria-checked=true]', g);
      if (b?.offsetWidth)
        thumb.style.cssText = `width:${b.offsetWidth}px;height:${b.offsetHeight}px;transform:translate(${b.offsetLeft}px,${b.offsetTop}px)`;
    };
  g.append(thumb);
  new ResizeObserver(place).observe(g);
  const set = v => {
    $$('button', g).forEach(b => {
      const s = b.dataset.v === v;
      b.setAttribute('aria-checked', s);
      b.tabIndex = s ? 0 : -1;
    });
    place();
  };
  options.forEach(([v, l]) =>
    g.append(
      h(
        'button',
        {
          type: 'button',
          role: 'radio',
          'data-v': v,
          onclick: () => {
            set(v);
            on(v);
          },
        },
        l
      )
    )
  );
  g.addEventListener('keydown', e => {
    const B = $$('button', g),
      i = B.indexOf(document.activeElement),
      d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (d && i >= 0) {
      e.preventDefault();
      const n = B[(i + d + B.length) % B.length];
      n.focus();
      n.click();
    }
  });
  set(value);
  g.set = set;
  return g;
}
export const store = {
  get(k, d) {
    try {
      const v = JSON.parse(localStorage.getItem('bayaan.' + k));
      return v === null || v === undefined ? d : v;
    } catch {
      return d;
    }
  },
  set(k, v) {
    try {
      localStorage.setItem('bayaan.' + k, JSON.stringify(v));
    } catch {}
  },
};
