// Bayaan AI panel inside the meeting page, and the bridge between the camera hook (inject.js) and the program on this computer.
//
// Only the person who signs installs the extension. The captions are painted into the picture that this person's camera
// sends, so everybody in the meeting can read them.
//   who = 'me'    the signs of the person with the extension are read. Every meeting starts like this
//   who = 'them'  the signs of another participant are read, chosen by a click on their video. The captions go the same way
(() => {
  if (window.__bayaanPanel) return;
  window.__bayaanPanel = true;
  const DEFAULTS = {
    language: 'both',
    size: 1,
    voice: 'off',
    speaker: 'm',
    hand: 'auto',
    auto: true,
    x: 100000,
    y: 72,
    open: true,
  };
  let opt = { ...DEFAULTS },
    link = null,
    me = null,
    them = null,
    who = 'me',
    their = 'm', // the other person is a man or a woman: Urdu verbs differ
    on = false,
    cameras = 0,
    ui = null,
    waiting = 0,
    spoken = '',
    watch = null;

  // ---- camera hook
  const channel = new MessageChannel();
  link = channel.port1;
  link.onmessage = ({ data: m }) => {
    if (m.type === 'camera') {
      cameras = m.count;
      if (cameras && !ui) build();
      if (cameras && opt.auto && !on && who === 'me') start();
      if (!cameras && on && who === 'me') stop();
      draw();
    } else if (m.type === 'frame' && me && who === 'me' && waiting < 3) {
      waiting++;
      post(me, { type: 'frame', t: m.t, data: base64(m.data) });
    }
  };
  window.postMessage('bayaan-link', location.origin === 'null' ? '*' : location.origin, [channel.port2]);
  chrome.storage.local.get('options').then(d => {
    opt = { ...opt, ...d.options };
    link.postMessage({ type: 'options', options: opt });
    draw();
  });
  chrome.storage.onChanged.addListener(c => {
    if (c.options) {
      opt = { ...opt, ...c.options.newValue };
      link.postMessage({ type: 'options', options: opt });
      signer();
      draw();
    }
  });
  const signer = () => {
    if (me) post(me, { type: 'options', overlay: true, speaker: opt.speaker, hand: opt.hand });
    if (them) post(them, { type: 'options', overlay: true, speaker: their, hand: 'auto' });
  };
  /** The recognition session that is in use now. */
  const session = () => (who === 'me' ? me : them);
  const save = o => {
    opt = { ...opt, ...o };
    chrome.storage.local.set({ options: opt });
  };
  const post = (port, m) => {
    try {
      port.postMessage(m);
    } catch {
      /* extension was reloaded */
    }
  };
  function base64(buffer) {
    const b = new Uint8Array(buffer);
    let s = '';
    for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    return btoa(s);
  }
  let fonts = false;
  async function sendFonts() {
    if (fonts) return;
    fonts = true;
    for (const [name, file] of [
      ['BayaanReadex', 'ReadexPro.ttf'],
      ['BayaanNastaliq', 'NotoNastaliqUrdu.ttf'],
    ]) {
      try {
        const data = await (await fetch(chrome.runtime.getURL('fonts/' + file))).arrayBuffer();
        if (ui) {
          const f = new FontFace(name, data.slice(0));
          await f.load();
          document.fonts.add(f);
        }
        link.postMessage({ type: 'font', name, data }, [data]);
      } catch {
        /* system fonts are used */
      }
    }
  }

  // ---- start and stop
  function start() {
    if (on) return;
    if (who === 'them' && !watch) {
      pick();
      return;
    }
    on = true;
    sendFonts();
    if (who === 'me') {
      waiting = 0;
      me = connect('me', () => (me = null));
      link.postMessage({ type: 'capture', on: true });
    }
    status('wait', 'Connecting');
    draw();
  }
  function stop() {
    on = false;
    me?.disconnect();
    me = null;
    unfollow();
    link.postMessage({ type: 'capture', on: false });
    write();
    status('off', 'Captions are off.');
    draw();
  }
  /** Read my signs, or those of another participant. Only one person is read at a time, so nobody's words get mixed up. */
  function read(person) {
    if (person === who && (person === 'me' || !watch)) {
      if (person === 'them') pick();
      return;
    }
    if (on) stop();
    unfollow();
    who = person;
    if (who === 'me') {
      if (cameras) start();
      else status('wait', 'Turn your camera on. Then your signs are read.');
    } else pick();
    draw();
  }
  function connect(name, gone) {
    const port = chrome.runtime.connect({ name });
    port.onMessage.addListener(m => heard(name, m));
    port.onDisconnect.addListener(() => {
      gone();
      if (on) {
        stop();
        status('off', 'Reload this page to connect again.');
      }
    });
    return port;
  }
  /** Caption in the picture that all others receive, and in the panel. */
  function write(english = '', urdu = '', keep = 0) {
    if (ui) {
      ui.en.textContent = english;
      ui.ur.textContent = urdu;
      if (!english && !urdu) ui.undo.hidden = true;
    }
    link.postMessage(english || urdu ? { type: 'caption', english, urdu, keep, from: who } : { type: 'caption' });
    watch?.write(english, urdu);
  }
  /** The sentence is not finished: three dots tell the reader that more follows. */
  const going = t => (t ? t.replace(/[.۔]$/, '') + ' …' : t);
  /** The sentence for the readers. They have to know when a sign stayed unclear, and which word it may have been. */
  function whole(m, k) {
    const text = m.final ? m[k] : going(m[k]),
      note = m.note && (m.note.maybe || (m.final && text)) && `(${m.note[k].replace(/[.۔]$/, '')})`;
    return [text, note].filter(Boolean).join(' ');
  }
  /** A message from the recognition session of `person`. */
  function heard(person, m) {
    if (person !== who) return; // a late answer after a switch
    if (m.type === 'ack') {
      if (person === 'me') waiting = Math.max(0, waiting - 1);
      else watch?.ack();
    } else if (m.type === 'server') {
      waiting = 0;
      if (m.state === 'on') {
        signer();
        status('wait', 'Loading the recogniser');
      } else status('off', 'Bayaan AI is not running. Start run_windows.bat.');
    } else if (m.type === 'state')
      status(
        m.state === 'signing' ? 'sign' : m.state === 'loading' ? 'wait' : 'on',
        {
          ready: person === 'me' ? 'Ready. Raise your hands and sign.' : 'Watching this person for signs.',
          signing: person === 'me' ? 'Reading your signs' : 'Reading their signs',
          thinking: 'Working it out',
          loading: 'Loading the recogniser',
        }[m.state] || ''
      );
    else if (m.type === 'track') {
      if (ui) {
        ui.look.hidden = m.ok;
        ui.look.textContent =
          person === 'me'
            ? 'I cannot see you. Move so your shoulders and hands are in the picture.'
            : 'The shoulders and hands of this person are not in the picture.';
      }
    } else if (m.type === 'sentence') {
      write(whole(m, 'english'), whole(m, 'urdu'), m.final ? 7000 : 20000);
      if (ui) ui.undo.hidden = !m.words.length || m.final;
      if (m.final && m.words.length && opt.voice !== 'off' && spoken !== m.id) {
        spoken = m.id;
        const language = opt.voice === 'ur' ? 'urdu' : 'english';
        post(session(), { type: 'speak', text: whole(m, language), language: opt.voice });
      }
    } else if (m.type === 'unknown') {
      if (ui && !m.known) hint(m.candidates.slice(0, 3), m);
    } else if (m.type === 'ai_wait') {
      ui?.sug.replaceChildren();
      status('wait', 'Asking the AI about the last sign');
    } else if (m.type === 'ai')
      status(
        'on',
        !m.ok
          ? m.message
          : m.signs.length
            ? `AI suggestion: ${m.english || m.signs.join(', ')}`
            : 'The AI did not recognise it either.'
      );
    else if (m.type === 'voice') link.postMessage(m);
    else if (m.type === 'notice' || m.type === 'error') status('wait', m.message);
  }

  // ---- signs of another participant: their picture is read from the page
  function pick() {
    const veil = el('div', {
        style: 'position:fixed;inset:0;z-index:2147483645;cursor:crosshair;background:rgba(12,24,68,.28)',
      }),
      mark = el('div', {
        style: 'position:fixed;border:4px solid #f5b429;border-radius:10px;pointer-events:none;z-index:2147483646',
      });
    const target = e => {
      veil.style.display = 'none';
      const a = document
        .elementsFromPoint(e.clientX, e.clientY)
        .flatMap(n => (n.shadowRoot ? [n, ...n.shadowRoot.elementsFromPoint(e.clientX, e.clientY)] : [n]));
      veil.style.display = '';
      return (
        a.find(n => (n instanceof HTMLVideoElement && n.videoWidth) || n instanceof HTMLCanvasElement) || biggest(e)
      );
    };
    const biggest = e =>
      [...document.querySelectorAll('video,canvas')].filter(v => {
        const r = v.getBoundingClientRect();
        return r.width > 80 && e.clientX > r.left && e.clientX < r.right && e.clientY > r.top && e.clientY < r.bottom;
      })[0];
    let t = null;
    const done = () => {
        veil.remove();
        mark.remove();
        removeEventListener('keydown', key, true);
      },
      key = e => {
        if (e.key !== 'Escape') return;
        done();
        read('me');
      };
    veil.addEventListener('mousemove', e => {
      t = target(e);
      if (t) {
        const r = t.getBoundingClientRect();
        Object.assign(mark.style, {
          left: r.left + 'px',
          top: r.top + 'px',
          width: r.width + 'px',
          height: r.height + 'px',
          display: '',
        });
      } else mark.style.display = 'none';
    });
    veil.addEventListener('click', e => {
      t = target(e);
      done();
      if (t) follow(t);
      else status('wait', 'There is no video at that place. Press Choose the person and try again.');
    });
    addEventListener('keydown', key, true);
    document.documentElement.append(veil, mark);
    status('wait', "Click the person's video. Press Esc to go back to your own signs.");
  }
  function follow(node) {
    unfollow();
    let src = node,
      stream = null,
      lost = 0;
    const id = trackOf(node);
    if (node instanceof HTMLCanvasElement) {
      stream = node.captureStream(15);
      src = document.createElement('video');
      src.muted = true;
      src.srcObject = stream;
      src.play().catch(() => {});
    }
    const cv = document.createElement('canvas'),
      cx = cv.getContext('2d'),
      cap = el('div', { class: 'their' }, 'Watching for signs');
    let out = 0,
      busy = false;
    ui.root.append(cap);
    const timer = setInterval(() => {
      if (!node.isConnected) {
        // Meet and Zoom build their tiles anew when the layout changes: find the same picture again
        const again = id && [...document.querySelectorAll('video')].find(v => trackOf(v) === id && v.videoWidth);
        if (again) {
          node = src = again;
          lost = 0;
        } else if (++lost > 45) {
          read('me');
          status('wait', 'That video has closed. Your own signs are read again.');
        }
        return;
      }
      const r = node.getBoundingClientRect();
      Object.assign(cap.style, {
        left: Math.max(8, r.left + 12) + 'px',
        top: Math.max(8, r.bottom - cap.offsetHeight - 12) + 'px',
        maxWidth: Math.max(220, r.width - 24) + 'px',
      });
      if (busy || out > 2 || !src.videoWidth) return;
      const k = Math.min(1, 640 / Math.max(src.videoWidth, src.videoHeight));
      cv.width = src.videoWidth * k;
      cv.height = src.videoHeight * k;
      cx.drawImage(src, 0, 0, cv.width, cv.height);
      busy = true;
      const t = performance.now();
      cv.toBlob(
        async b => {
          busy = false;
          if (b && them) {
            out++;
            post(them, { type: 'frame', t, data: base64(await b.arrayBuffer()) });
          }
        },
        'image/jpeg',
        0.8
      );
    }, 66);
    watch = {
      ack: () => (out = Math.max(0, out - 1)),
      write: (english, urdu) =>
        cap.replaceChildren(
          el('div', {}, english || 'Watching for signs'),
          el('div', { class: 'ur', lang: 'ur', dir: 'rtl' }, urdu)
        ),
      stop() {
        clearInterval(timer);
        cap.remove();
        stream?.getTracks().forEach(t => t.stop());
      },
    };
    them = connect('them', () => (them = null));
    start();
  }
  const trackOf = v => v.srcObject?.getVideoTracks?.()[0]?.id;
  function unfollow() {
    watch?.stop();
    watch = null;
    them?.disconnect();
    them = null;
  }

  // ---- panel
  function el(tag, attrs = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v === undefined) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    e.append(...kids.filter(x => x !== null && x !== undefined));
    return e;
  }
  const CSS = `:host{all:initial}*{box-sizing:border-box}[hidden]{display:none!important}.box,.their{position:fixed;z-index:2147483644;font:400 15px/1.45 BayaanReadex,"Segoe UI",sans-serif;color:#111a4a}.box{width:308px;background:#fff;border-radius:12px;box-shadow:0 0 0 1.5px #2439a3,0 10px 34px rgba(15,24,89,.34);overflow:hidden}.box.min{width:auto}.head{display:flex;align-items:center;gap:9px;position:relative;padding:9px 8px 14px 13px;background:#17237a;color:#fff;cursor:grab;user-select:none;touch-action:none}.head svg{width:17px;height:35px;margin:-7px 0;flex:none}.head b{font-weight:600;font-size:16px;flex:1}.head i{width:15px;height:15px;clip-path:polygon(50% 0,64.6% 14.6%,85.4% 14.6%,85.4% 35.4%,100% 50%,85.4% 64.6%,85.4% 85.4%,64.6% 85.4%,50% 100%,35.4% 85.4%,14.6% 85.4%,14.6% 64.6%,0 50%,14.6% 35.4%,14.6% 14.6%,35.4% 14.6%);transition:background .2s;background:#f5b429;flex:none}.head i.on{background:#4fdba6}.head i.sign{background:#ff5b6e;animation:turn 1.6s linear infinite}@keyframes turn{to{rotate:1turn}}.head::after{content:"";position:absolute;left:0;right:0;bottom:0;height:5px;background:radial-gradient(circle,#fff 1.1px,transparent 1.5px) 0 0/9px 5px #b21f33}button{font:500 14.5px/1.2 BayaanReadex,"Segoe UI",sans-serif;border:1.5px solid #2439a3;background:#fff;color:#2439a3;border-radius:7px;min-height:38px;padding:7px 12px;cursor:pointer}button:hover{background:#e3eaf9}button:focus-visible{outline:3px solid #f5b429;outline-offset:1px}button.main{background:#2439a3;color:#fff}button.main:hover{background:#2b42b8}.head button{border:0;background:none;color:#fff;min-height:28px;padding:4px 9px;font-size:17px}.head button:hover{background:#2b42b8}.body{padding:12px 13px 13px;display:grid;gap:10px}.lab{font-size:13.5px;color:#4f5b88;margin-bottom:4px}.who{display:grid;gap:8px}.seg button{white-space:nowrap}.en{font-size:18px;font-weight:600;line-height:1.3}.ur{font-family:BayaanNastaliq,"Noto Nastaliq Urdu","Urdu Typesetting",serif;line-height:2.1;color:#2439a3;font-size:18px}.en:empty,.ur:empty{display:none}.st{color:#4f5b88}.warn{color:#8a5a00}.row{display:flex;gap:7px;flex-wrap:wrap}.seg{display:flex;background:#e3eaf9;border-radius:9px;padding:3px}.seg button{border:0;background:none;min-height:32px;flex:1;color:#111a4a;padding:4px 6px}.seg button[aria-checked=true]{background:#fff;color:#2439a3;font-weight:600}.their{background:rgba(15,24,89,.92);color:#fff;border-radius:10px;padding:8px 13px;font-size:18px;font-weight:600;pointer-events:none}.their .ur{color:#ffd98a;font-weight:400}@media (prefers-reduced-motion:reduce){.head i.sign{animation:none}}`;
  const LOGO = [
    ['#790010', 'M430 423H689A128 128 0 0 1 817 551V1077A128 128 0 0 1 689 1205H430A128 128 0 0 1 302 1077V551A128 128 0 0 1 430 423Z'],
    ['#fff', 'M514 128 C544 193 560 218 597 253 C635 289 655 331 650 394 C647 333 622 289 574 264 C562 258 556 265 562 276 C607 348 623 411 605 494 C591 559 561 626 561 684 C561 732 581 756 611 756 C645 756 664 722 674 691 C684 661 693 649 710 649 C730 649 742 663 752 652 C762 642 768 613 768 590 C788 634 778 695 755 716 C732 738 711 714 699 714 C680 714 673 745 654 772 C634 801 610 822 582 822 C541 822 529 777 536 729 C550 626 594 556 593 469 C592 409 558 347 536 319 C543 376 597 407 578 499 C570 538 556 594 544 636 C551 572 563 528 560 478 C556 402 511 352 527 252 C520 235 509 214 504 192 Q507 155 514 128ZM397 622 C374 693 359 780 399 811 C436 840 490 790 505 753 C513 733 499 693 490 655 C482 620 490 590 500 561 C513 609 542 651 527 730 C511 818 462 910 398 878 C433 906 499 925 482 997 C480 960 441 946 403 918 C382 902 369 868 360 833 C344 770 358 687 397 622ZM386 891 C392 937 420 952 444 968 C473 986 482 1004 470 1044 C455 1091 439 1124 433 1157 C431 1126 462 1079 458 1057 C452 1026 400 1013 389 979 C380 954 382 924 386 891ZM559 674 C546 787 503 950 462 1063 C490 964 537 779 559 674Z'],
    ['#f5b429', 'M429 668 Q444 680 460 692 Q454 712 437 727 Q425 713 408 702 Q416 685 429 668ZM728 753 Q745 768 761 779 Q752 800 737 816 Q723 798 704 787 Q718 770 728 753ZM592 841 Q605 854 623 864 Q638 851 651 837 Q664 851 682 862 Q667 880 653 896 Q637 881 621 871 Q606 886 594 901 Q581 886 563 874 Q578 858 592 841Z'],
  ];
  function build() {
    const host = document.createElement('bayaan-panel'),
      root = host.attachShadow({ mode: 'open' }),
      sheet = new CSSStyleSheet();
    sheet.replaceSync(CSS);
    root.adoptedStyleSheets = [sheet];
    // the logo, built piece by piece because meeting pages do not allow ready-made HTML
    const logo = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    logo.setAttribute('viewBox', '296 122 527 1089');
    logo.setAttribute('aria-hidden', 'true');
    for (const [colour, d] of LOGO) {
      const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      p.setAttribute('fill', colour);
      p.setAttribute('d', d);
      logo.append(p);
    }
    const dot = el('i'),
      st = el('div', { class: 'st', role: 'status' }, 'Captions are off.'),
      en = el('div', { class: 'en', 'aria-live': 'polite' }),
      ur = el('div', { class: 'ur', lang: 'ur', dir: 'rtl', 'aria-live': 'polite' }),
      look = el(
        'div',
        { class: 'warn', hidden: true },
        'I cannot see you. Move so your shoulders and hands are in the picture.'
      );
    const main = el('button', {
        class: 'main',
        onclick: () => {
          if (who === 'me') save({ auto: !on });
          on ? stop() : start();
        },
      }),
      undo = el('button', { hidden: true, onclick: () => post(session(), { type: 'undo' }) }, 'Undo last word'),
      other = el('button', { onclick: pick }, 'Choose the person'),
      sug = el('div', { class: 'row' });
    /** A row of buttons of which one is chosen. */
    const choice = (label, options, act) =>
      el(
        'div',
        { class: 'seg', role: 'radiogroup', 'aria-label': label },
        ...options.map(([v, l]) => el('button', { role: 'radio', 'data-v': v, onclick: () => act(v) }, l))
      );
    const person = choice(
        'Whose signs are translated?',
        [
          ['me', 'My signs'],
          ['them', 'Another person'],
        ],
        read
      ),
      kind = choice(
        'Is this person a man or a woman? For the Urdu verbs',
        [
          ['m', 'A man'],
          ['f', 'A woman'],
        ],
        v => {
          their = v;
          signer();
          draw();
        }
      ),
      seg = choice(
        'Caption language',
        [
          ['en', 'English'],
          ['ur', 'Urdu'],
          ['both', 'Both'],
        ],
        v => {
          save({ language: v });
          draw();
          link.postMessage({ type: 'options', options: opt });
        }
      ),
      about = el('div', { class: 'who' }, other, kind),
      seen = el('div', { class: 'st' });
    const min = el('button', {
        onclick: () => {
          save({ open: !opt.open });
          draw();
        },
      }),
      head = el('div', { class: 'head' }, logo, dot, el('b', {}, 'Bayaan AI'), min),
      body = el(
        'div',
        { class: 'body' },
        el('div', {}, el('div', { class: 'lab' }, 'Whose signs are translated?'), person),
        about,
        en,
        ur,
        st,
        look,
        sug,
        el('div', { class: 'row' }, main, undo),
        el('div', {}, el('div', { class: 'lab' }, 'Language of the captions'), seg),
        seen
      ),
      box = el('div', { class: 'box', role: 'region', 'aria-label': 'Bayaan AI captions' }, head, body);
    let d = null;
    head.addEventListener('pointerdown', e => {
      if (e.target.closest('button')) return;
      const r = ui.box.getBoundingClientRect();
      d = [e.clientX - r.left, e.clientY - r.top];
      head.setPointerCapture(e.pointerId);
    });
    head.addEventListener('pointermove', e => {
      if (d) {
        opt.x = e.clientX - d[0];
        opt.y = e.clientY - d[1];
        place();
      }
    });
    head.addEventListener('pointerup', () => {
      if (d) {
        d = null;
        save({});
      }
    });
    root.append(box);
    ui = { host, root, box, dot, st, en, ur, look, main, undo, about, sug, seg, person, kind, seen, min, body };
    const add = () => document.documentElement.append(host);
    if (document.documentElement) add();
    else addEventListener('DOMContentLoaded', add);
    addEventListener('resize', place);
    sendFonts();
    draw();
  }
  function place() {
    if (!ui) return;
    const w = ui.box.offsetWidth || 308;
    ui.box.style.left = Math.max(4, Math.min(innerWidth - w - 16, opt.x)) + 'px';
    ui.box.style.top = Math.max(4, Math.min(innerHeight - 48, opt.y)) + 'px';
  }
  function status(kind, text) {
    if (!ui) return;
    ui.dot.className = kind === 'on' || kind === 'sign' ? kind : '';
    if (text) ui.st.textContent = text;
    if (kind === 'sign') ui.sug.replaceChildren();
  }
  function hint(list, m) {
    const ask = m.ai
      ? [
          el(
            'button',
            {
              onclick: () => {
                post(session(), { type: 'ask_ai', clip: m.clip });
                ui.sug.replaceChildren();
              },
            },
            'Ask AI'
          ),
        ]
      : [];
    ui.sug.replaceChildren(
      ...(list.length || ask.length
        ? [
            el('span', { class: 'st' }, list.length ? 'Not sure. Was it:' : 'I did not recognise that sign.'),
            ...list.map(c =>
              el(
                'button',
                {
                  onclick: () => {
                    post(session(), { type: 'add', label: c.label, clip: m.clip });
                    ui.sug.replaceChildren();
                  },
                },
                list.filter(o => o.english === c.english).length > 1 ? `${c.english} ${c.urdu}` : c.english
              )
            ),
            ...ask,
            el(
              'button',
              {
                title: 'It was not a sign',
                onclick: () => {
                  post(session(), { type: 'skip', clip: m.clip });
                  ui.sug.replaceChildren();
                },
              },
              'Skip'
            ),
          ]
        : [])
    );
  }
  function draw() {
    if (!ui) return;
    ui.main.textContent = on ? 'Stop captions' : 'Start captions';
    ui.about.hidden = who === 'me';
    ui.seen.textContent = cameras
      ? 'Everybody in the meeting sees these captions in your video.'
      : 'Turn your camera on, so that everybody sees the captions in your video.';
    ui.min.textContent = opt.open ? '–' : '+';
    ui.min.setAttribute('aria-label', opt.open ? 'Make the panel small' : 'Open the panel');
    ui.body.hidden = !opt.open;
    ui.box.classList.toggle('min', !opt.open);
    for (const [row, v] of [
      [ui.seg, opt.language],
      [ui.person, who],
      [ui.kind, their],
    ])
      for (const b of row.children) b.setAttribute('aria-checked', b.dataset.v === v);
    place();
  }
  chrome.runtime.onMessage.addListener(m => {
    if (m.type === 'show-panel' && window === top) {
      if (!ui) build();
      save({ open: true });
      draw();
    }
  });
})();
