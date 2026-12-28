// Connects the meeting page with the Bayaan AI program on this computer.
// Each content script port gets its own recognition session (one for "me", one for a watched participant).
const PORTS = [8000, 8001, 8002, 8003, 8004];
let known = null;

/** Address of the running Bayaan AI program, or null. */
async function find() {
  const { port } = await chrome.storage.local.get('port');
  for (const p of [...new Set([known, port, ...PORTS].filter(Boolean))]) {
    try {
      const r = await fetch(`http://127.0.0.1:${p}/health`, { signal: AbortSignal.timeout(1200) });
      const d = await r.json();
      if (d.app === 'Bayaan AI') {
        if (known !== p) {
          known = p;
          chrome.storage.local.set({ port: p });
        }
        return { port: p, ...d };
      }
    } catch {
      /* nothing on this port */
    }
  }
  known = null;
  return null;
}

chrome.runtime.onConnect.addListener(page => {
  let ws = null,
    closed = false,
    timer = null;
  const tell = m => {
    try {
      page.postMessage(m);
    } catch {
      /* page is gone */
    }
  };
  async function open() {
    if (closed) return;
    const s = await find();
    if (closed) return;
    if (!s) {
      tell({ type: 'server', state: 'off' });
      timer = setTimeout(open, 2500);
      return;
    }
    ws = new WebSocket(`ws://127.0.0.1:${s.port}/ws/live`);
    ws.onopen = () => tell({ type: 'server', state: 'on', port: s.port });
    ws.onmessage = e => {
      try {
        tell(JSON.parse(e.data));
      } catch {
        /* not JSON */
      }
    };
    ws.onclose = () => {
      ws = null;
      if (!closed) {
        tell({ type: 'server', state: 'off' });
        timer = setTimeout(open, 2000);
      }
    };
  }
  page.onMessage.addListener(m => {
    if (m.type === 'frame') {
      if (ws && ws.readyState === 1 && ws.bufferedAmount < 300000) ws.send(JSON.stringify(m));
      tell({ type: 'ack' });
    } else if (m.type === 'speak') speak(m, tell);
    else if (ws && ws.readyState === 1) ws.send(JSON.stringify(m));
  });
  page.onDisconnect.addListener(() => {
    closed = true;
    clearTimeout(timer);
    ws?.close();
  });
  open();
});

async function speak(m, tell) {
  try {
    const r = await fetch(`http://127.0.0.1:${known || 8000}/api/speak`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text: m.text, language: m.language }),
    });
    if (r.ok) tell({ type: 'voice', audio: (await r.json()).audio });
    else tell({ type: 'notice', message: 'There is no voice for this language on the computer.' });
  } catch {
    tell({ type: 'notice', message: 'The voice could not be created.' });
  }
}

chrome.runtime.onMessage.addListener((m, from, answer) => {
  if (m.type === 'status') {
    find().then(answer);
    return true;
  }
});
