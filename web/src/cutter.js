// A video for the training: Bayaan AI finds the movements in it, the user chooses the right ones or cuts one by hand.
import { h, btn } from './ui.js';
import { api } from './api.js';
/** Sends a video and waits for the result. kind: sentence, word or teach. step(job) is called again and again. */
export async function upload(f, kind, step = () => {}) {
  const r = await fetch(`/api/video?kind=${kind}&name=${encodeURIComponent(f.name)}`, { method: 'POST', body: f }),
    d = await r.json();
  if (!r.ok) throw new Error(d.detail);
  return wait(d.job, step);
}
export async function wait(job, step) {
  for (;;) {
    await new Promise(r => setTimeout(r, 350));
    const j = await api('/api/video/' + job);
    if (j.state === 'failed') throw new Error(j.message);
    if (j.state === 'done') return { ...j, job };
    step(j);
  }
}
const clock = s => s.toFixed(1) + ' s';
/** use(job, [[from, to], ...]) keeps the pieces and answers {kept, problems}. */
export function cutter(f, use) {
  const player = h('video', { src: URL.createObjectURL(f), controls: true, playsinline: true, muted: true }),
    bar = h('progress', { max: 1, value: 0 }),
    says = h('p.small', { 'aria-live': 'polite' }, 'Following the hands'),
    list = h('div.row'),
    tools = h('div.tools', { hidden: true }),
    box = h('div.cut', h('div.see', player), h('div', h('b', f.name), says, bar, list, tools));
  let job,
    parts = [],
    from = null,
    until = 0;
  player.addEventListener('timeupdate', () => {
    if (until && player.currentTime >= until) {
      player.pause();
      until = 0;
    }
  });
  function draw() {
    list.replaceChildren(
      ...parts.map((p, i) =>
        h(
          'button.span',
          {
            type: 'button',
            'aria-pressed': String(p.on),
            title: 'Click to use it or leave it out',
            onclick: () => {
              p.on = !p.on;
              if (p.on) play(p);
              draw();
            },
          },
          `${i + 1}: ${clock(p.start)} to ${clock(p.end)}`
        )
      )
    );
    const n = parts.filter(p => p.on).length;
    keep.disabled = !n;
    keep.lastChild.textContent = n > 1 ? `Use ${n} pieces` : 'Use this piece';
  }
  const play = p => {
    player.currentTime = p.start;
    until = p.end;
    player.play().catch(() => {});
  };
  const keep = btn('Use these pieces', {
      kind: 'primary',
      icon: 'plus',
      on: async () => {
        keep.disabled = true;
        try {
          const r = await use(
            job,
            parts.filter(p => p.on).map(p => [p.start, p.end])
          );
          says.classList.toggle('bad', !r.kept);
          says.textContent = r.kept
            ? `${r.kept} ${r.kept === 1 ? 'recording' : 'recordings'} added.` + (r.problems.length ? ' ' + r.problems[0] : '')
            : r.problems[0];
          if (r.kept) parts = parts.map(p => ({ ...p, on: false }));
        } catch (e) {
          says.classList.add('bad');
          says.textContent = e.message;
        }
        draw();
      },
    }),
    hand = btn('Start here', {
      title: 'Cut a piece by hand: the sign begins at this moment of the video',
      on: () => {
        if (from === null) {
          from = player.currentTime;
          hand.lastChild.textContent = 'Stop here';
          player.play().catch(() => {});
          return;
        }
        player.pause();
        const end = player.currentTime;
        if (end - from > 0.3) parts.push({ start: from, end, on: true });
        else says.textContent = 'That piece is too short. Play the video between Start and Stop.';
        from = null;
        hand.lastChild.textContent = 'Start here';
        draw();
      },
    });
  tools.append(
    keep,
    hand,
    btn('Remove', {
      kind: 'plain',
      on: () => {
        URL.revokeObjectURL(player.src);
        box.remove();
      },
    })
  );
  upload(f, 'teach', j => (bar.value = j.progress || 0))
    .then(j => {
      job = j.job;
      parts = j.parts.map(p => ({ ...p, on: true }));
      says.textContent = parts.length
        ? `${parts.length === 1 ? 'One movement' : parts.length + ' movements'} found. Leave out what does not show the sign.`
        : 'No movement with raised hands was found. You can cut a piece by hand.';
      tools.hidden = false;
      draw();
    })
    .catch(e => {
      says.classList.add('bad');
      says.textContent = e.message;
    })
    .finally(() => bar.remove());
  return box;
}
