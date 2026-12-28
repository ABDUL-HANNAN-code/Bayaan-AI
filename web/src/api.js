// Server access: small JSON calls and the live recognition socket.
export async function api(path, body, method) {
  const r = await fetch(
    path,
    body === undefined
      ? { method: method || 'GET' }
      : { method: method || 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }
  );
  let d = null;
  try {
    d = await r.json();
  } catch {}
  if (!r.ok)
    throw new Error(d && d.detail ? d.detail : 'The Bayaan AI server did not answer. Is its window still open?');
  return d;
}
export class Live {
  constructor(on) {
    this.on = on;
    this.open = false;
    this.wait = [];
    this.want = false;
  }
  start() {
    this.want = true;
    if (this.ws && this.ws.readyState < 2) return;
    const w = (this.ws = new WebSocket(`ws://${location.host}/ws/live`));
    w.binaryType = 'arraybuffer';
    w.onopen = () => {
      this.open = true;
      this.wait.splice(0).forEach(m => w.send(m));
      this.on({ type: 'open' });
    };
    w.onmessage = e => {
      let m;
      try {
        m = JSON.parse(e.data);
      } catch {
        return;
      }
      this.on(m);
    };
    w.onclose = () => {
      this.open = false;
      this.on({ type: 'closed' });
      if (this.want) setTimeout(() => this.want && this.start(), 1500);
    };
  }
  stop() {
    this.want = false;
    this.ws?.close();
    this.ws = null;
    this.open = false;
  }
  send(m) {
    const s = JSON.stringify(m);
    if (this.open) this.ws.send(s);
    else if (this.want) this.wait.push(s);
  }
  /** At most two pictures are on their way. More would only wait in a queue, and the answer would come later. */
  ready() {
    return this.open && ((this.flying || 0) < 2 || performance.now() - this.last > 600);
  }
  /** The result for one picture has arrived. */
  arrived() {
    this.flying = Math.max(0, (this.flying || 0) - 1);
    this.last = performance.now();
  }
  /** One camera picture with its time. */
  frame(buffer, ms) {
    if (!this.open || this.ws.bufferedAmount > 260000) return false;
    if (performance.now() - (this.last || 0) > 600) this.flying = 0;
    this.flying = (this.flying || 0) + 1;
    this.last = performance.now();
    const b = new Uint8Array(8 + buffer.byteLength);
    new DataView(b.buffer).setFloat64(0, ms, true);
    b.set(new Uint8Array(buffer), 8);
    this.ws.send(b);
    return true;
  }
}
let ctx, node;
/** Speak a sentence: the offline voice of the server first, then a voice of the browser. */
export async function speak(text, language = 'en') {
  if (!text) return false;
  stopSpeaking();
  try {
    const r = await api('/api/speak', { text, language });
    ctx = ctx || new AudioContext();
    await ctx.resume();
    const b = Uint8Array.from(atob(r.audio), c => c.charCodeAt(0)).buffer;
    node = ctx.createBufferSource();
    node.buffer = await ctx.decodeAudioData(b);
    node.connect(ctx.destination);
    node.start();
    return true;
  } catch {
    const v = speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith(language));
    if (!v) return false;
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v;
    u.lang = v.lang;
    speechSynthesis.speak(u);
    return true;
  }
}
export function stopSpeaking() {
  try {
    node && node.stop();
  } catch {}
  node = null;
  speechSynthesis.cancel();
}
