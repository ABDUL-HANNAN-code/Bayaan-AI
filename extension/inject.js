// Runs inside the meeting page before its own code. Every camera track the page asks for passes through here:
// frames are copied for sign recognition, and captions are painted into the picture that the other people receive.
(() => {
  if (window.__bayaanCamera || !navigator.mediaDevices) return;
  window.__bayaanCamera = true;
  const state = { capture: false, fps: 15, caption: null, options: { language: 'both', size: 1, voice: 'off' } };
  const kept = new Set(); // keeps our track objects (and their changed methods) alive while they are in use
  let link = null,
    busy = false,
    last = 0,
    tracks = 0,
    box = null,
    boxKey = '',
    audio = null;
  const send = (m, t) => link && link.postMessage(m, t || []);

  // ---- link to the extension's own world
  addEventListener('message', e => {
    if (e.source !== window || e.data !== 'bayaan-link' || !e.ports[0] || link) return;
    link = e.ports[0];
    link.onmessage = ({ data: m }) => {
      if (m.type === 'capture') {
        state.capture = m.on;
        busy = false;
      } else if (m.type === 'caption')
        state.caption =
          m.english || m.urdu
            ? { english: m.english, urdu: m.urdu, from: m.from, until: performance.now() + (m.keep || 9000) }
            : null;
      else if (m.type === 'options') state.options = { ...state.options, ...m.options };
      else if (m.type === 'voice') play(m.audio);
      else if (m.type === 'font') {
        const f = new FontFace(m.name, m.data);
        f.load()
          .then(() => {
            document.fonts.add(f);
            boxKey = '';
          })
          .catch(() => {});
      }
    };
    send({ type: 'camera', count: tracks });
  });

  // ---- camera
  const small = new OffscreenCanvas(640, 360),
    sx = small.getContext('2d', { alpha: false });
  function copy(frame, w, h) {
    const now = performance.now();
    if (!state.capture || !link || busy || now - last < 1000 / state.fps - 5) return;
    last = now;
    busy = true;
    const k = Math.min(1, 640 / Math.max(w, h)),
      a = Math.round(w * k),
      b = Math.round(h * k);
    if (small.width !== a || small.height !== b) {
      small.width = a;
      small.height = b;
    }
    sx.drawImage(frame, 0, 0, a, b);
    small
      .convertToBlob({ type: 'image/jpeg', quality: 0.8 })
      .then(x => x.arrayBuffer())
      .then(
        d => {
          busy = false;
          send({ type: 'frame', t: now, data: d }, [d]);
        },
        () => {
          busy = false;
        }
      );
  }
  const wide = document.createElement('canvas'),
    wx = wide.getContext('2d', { alpha: false, desynchronized: true });
  function paint(frame, w, h) {
    const c = state.caption;
    if (!c || performance.now() > c.until) {
      state.caption = null;
      return frame;
    }
    const L = state.options.language,
      english = L === 'ur' ? '' : c.english,
      urdu = L === 'en' ? '' : c.urdu,
      key = [english, urdu, w, h, state.options.size, c.from].join('|');
    if (key !== boxKey) {
      box = card(english, urdu, w, h, c.from);
      boxKey = key;
    }
    if (wide.width !== w || wide.height !== h) {
      wide.width = w;
      wide.height = h;
    }
    wx.drawImage(frame, 0, 0, w, h);
    if (box) wx.drawImage(box, Math.round((w - box.width) / 2), Math.round(h - box.height - h * 0.035));
    return new VideoFrame(wide, {
      timestamp: frame.timestamp,
      ...(frame.duration ? { duration: frame.duration } : {}),
      alpha: 'discard',
    });
  }
  /** The caption card: English above, Urdu in Nastaliq below. When another person signs, a small line on top says so. */
  function card(english, urdu, w, h, from) {
    if (!english && !urdu) return null;
    const u = Math.min(h, w * 0.75) * 0.062 * state.options.size,
      c = new OffscreenCanvas(8, 8),
      x = c.getContext('2d'),
      max = w * 0.9 - u * 1.6;
    const fe = `600 ${u}px BayaanReadex, "Segoe UI", sans-serif`,
      fu = `${u * 1.02}px BayaanNastaliq, "Noto Nastaliq Urdu", "Urdu Typesetting", serif`;
    const wrap = (t, f, dir) => {
      x.font = f;
      x.direction = dir;
      const o = [];
      let l = '';
      for (const word of t.split(/\s+/).filter(Boolean)) {
        const n = l ? l + ' ' + word : word;
        if (l && x.measureText(n).width > max) {
          o.push(l);
          l = word;
        } else l = n;
      }
      if (l) o.push(l);
      return o.slice(-3).map(s => ({ s, f, dir, w: x.measureText(s).width, h: dir === 'rtl' ? u * 2.1 : u * 1.34 }));
    };
    const lines = [...wrap(english || '', fe, 'ltr'), ...wrap(urdu || '', fu, 'rtl')];
    if (from === 'them') {
      const f = `400 ${u * 0.66}px BayaanReadex, "Segoe UI", sans-serif`,
        s = 'Another participant is signing';
      x.font = f;
      lines.unshift({ s, f, dir: 'ltr', w: x.measureText(s).width, h: u, small: true });
    }
    c.width = Math.ceil(Math.max(...lines.map(l => l.w)) + u * 1.6);
    c.height = Math.ceil(lines.reduce((s, l) => s + l.h, 0) + u * 0.7);
    x.fillStyle = 'rgba(15,24,89,.88)';
    x.beginPath();
    x.roundRect(0, 0, c.width, c.height, u * 0.45);
    x.fill();
    x.textAlign = 'center';
    x.textBaseline = 'alphabetic';
    let y = u * 0.35;
    for (const l of lines) {
      x.font = l.f;
      x.direction = l.dir;
      x.fillStyle = l.small ? '#c9d4f7' : l.dir === 'rtl' ? '#ffd98a' : '#fff';
      x.fillText(l.s, c.width / 2, y + (l.dir === 'rtl' ? l.h * 0.62 : l.h * 0.76));
      y += l.h;
    }
    return c;
  }
  function video(real) {
    const reader = new MediaStreamTrackProcessor({ track: real }).readable.getReader(),
      made = new MediaStreamTrackGenerator({ kind: 'video' }),
      writer = made.writable.getWriter(),
      given = new Set();
    const shown = () => {
      for (const t of given) if (t.enabled && t.readyState === 'live') return true;
      return false;
    }; // false while the meeting has the camera switched off
    (async () => {
      for (;;) {
        const { done, value: f } = await reader.read();
        if (done) break;
        let o = f;
        try {
          const w = f.displayWidth,
            h = f.displayHeight;
          if (shown()) copy(f, w, h);
          o = paint(f, w, h);
        } catch {
          o = f;
        }
        try {
          await writer.write(o);
        } catch {
          o.close();
          if (o !== f) f.close();
          break;
        }
        if (o !== f) f.close();
      }
      writer.close().catch(() => {});
    })();
    tracks++;
    send({ type: 'camera', count: tracks });
    return dress(
      made,
      real,
      () => {
        reader.cancel().catch(() => {});
        tracks--;
        send({ type: 'camera', count: tracks });
      },
      given
    );
  }
  /** Make the new track answer like the real one, and release the camera when the last copy stops. */
  function dress(track, real, end, mine = new Set()) {
    let users = 0,
      over = false;
    const finish = () => {
      if (!over) {
        over = true;
        real.stop();
        end();
      }
    };
    const wear = t => {
      users++;
      let live = true;
      kept.add(t);
      mine.add(t);
      const stop = t.stop.bind(t),
        clone = t.clone.bind(t);
      const own = {
        stop() {
          stop();
          if (live) {
            live = false;
            kept.delete(t);
            mine.delete(t);
            if (--users === 0) finish();
          }
        },
        clone() {
          return wear(clone());
        },
        getSettings() {
          return { ...real.getSettings() };
        },
        getCapabilities() {
          return real.getCapabilities ? real.getCapabilities() : {};
        },
        getConstraints() {
          return real.getConstraints();
        },
        applyConstraints(c) {
          return real.applyConstraints(c);
        },
      };
      for (const k in own) Object.defineProperty(t, k, { value: own[k], configurable: true, writable: true });
      Object.defineProperty(t, 'label', { get: () => real.label, configurable: true });
      try {
        t.contentHint = real.contentHint;
      } catch {
        /* optional */
      }
      return t;
    };
    real.addEventListener('ended', () => {
      if (!over) {
        over = true;
        end();
        for (const t of mine) {
          kept.delete(t);
          t.dispatchEvent(new Event('ended'));
        }
      }
    });
    return wear(track);
  }

  // ---- microphone: only touched when "speak my signs" is on
  function voice(real) {
    const c = new AudioContext(),
      out = c.createMediaStreamDestination();
    c.createMediaStreamSource(new MediaStream([real])).connect(out);
    audio = { c, out };
    return dress(out.stream.getAudioTracks()[0], real, () => {
      c.close().catch(() => {});
      if (audio && audio.c === c) audio = null;
    });
  }
  async function play(base64) {
    if (!audio) return;
    await audio.c.resume();
    const n = audio.c.createBufferSource();
    n.buffer = await audio.c.decodeAudioData(Uint8Array.from(atob(base64), k => k.charCodeAt(0)).buffer);
    n.connect(audio.out);
    n.start();
  }

  // ---- the page asks for camera or microphone
  const ask = MediaDevices.prototype.getUserMedia;
  async function getUserMedia(constraints) {
    const s = await ask.call(this, constraints);
    try {
      const list = s
        .getTracks()
        .map(t =>
          t.kind === 'video' && 'MediaStreamTrackProcessor' in window && 'MediaStreamTrackGenerator' in window
            ? video(t)
            : t.kind === 'audio' && state.options.voice !== 'off'
              ? voice(t)
              : t
        );
      return new MediaStream(list);
    } catch (e) {
      console.warn('Bayaan AI could not join this camera:', e);
      return s;
    }
  }
  Object.defineProperty(MediaDevices.prototype, 'getUserMedia', {
    value: getUserMedia,
    configurable: true,
    writable: true,
  });
})();
