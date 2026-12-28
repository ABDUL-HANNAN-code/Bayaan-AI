import { h, icon } from '../ui.js';
import { burst } from '../motion.js';
import { call } from '../call.js';
export default function meetings(main) {
  const talk = call();
  const st = h('p.big-state', { 'aria-live': 'polite' });
  let had = document.documentElement.dataset.bayaanExtension;
  const check = () => {
    const v = document.documentElement.dataset.bayaanExtension;
    if (v && !had) burst(st, 20);
    had = v;
    st.className = 'big-state ' + (v ? 'ok' : '');
    st.textContent = v
      ? `The extension is installed (version ${v}) and connected to this page.`
      : 'The extension is not installed in this browser yet.';
  };
  check();
  const t = setInterval(check, 1500);
  main.append(
    h('h1', { 'data-title': 'Meetings' }, 'Sign in Google Meet and Zoom'),
    h(
      'p.lead',
      'Only the person who signs installs the extension. Your signs are written into your own video as captions, so everybody in the meeting can read them.'
    ),
    st,
    h(
      'div.two',
      h(
        'section',
        h('h2', 'Install it once, only for the person who signs'),
        h(
          'ol.steps',
          h(
            'li',
            'Open ',
            h('b', 'chrome://extensions'),
            ' in Chrome, or ',
            h('b', 'edge://extensions'),
            ' in Edge.'
          ),
          h('li', 'Switch on ', h('b', 'Developer mode'), ' at the top right.'),
          h(
            'li',
            'Click ',
            h('b', 'Load unpacked'),
            ' and choose the ',
            h('b', 'extension'),
            ' folder inside the Bayaan AI project folder.'
          ),
          h('li', 'Reload this page. The line above turns green.')
        )
      ),
      h(
        'section',
        h('h2', 'Use it in a call'),
        h(
          'ol.steps',
          h('li', 'Keep the Bayaan AI window open. It does the recognition on this computer.'),
          h('li', 'Open the meeting in the browser. For Zoom choose ', h('b', 'Join from your browser'), '.'),
          h('li', 'Turn your camera on. A small Bayaan AI panel appears in the corner of the meeting.'),
          h('li', 'Press ', h('b', 'Start captions'), ' and sign. Lower your hands at the end of a sentence.')
        )
      )
    ),
    h(
      'section.trybox',
      h(
        'div',
        h('h2', 'Try it before a real call'),
        h(
          'p',
          'The practice call is a page on this computer that uses your camera like a meeting does. The second picture shows what the other people see.'
        ),
        h(
          'a.button.primary',
          { href: '/practice-call.html', target: '_blank', rel: 'noopener' },
          icon('cam'),
          h('span', 'Open the practice call')
        )
      ),
      h('figure', talk, h('figcaption', 'What the others see: your signs become captions in your own video.'))
    ),
    h(
      'section',
      h('h2', 'Translate another person'),
      h(
        'p',
        'The extension translates your own signs, and every meeting starts like that. If somebody else in the call signs, choose ',
        h('b', 'Another person'),
        ' in the panel and click their video. Their captions go into your video too, with a line that says that another participant is signing. Choose ',
        h('b', 'My signs'),
        ' to go back. Ask the other person before you translate them.'
      )
    ),
    h(
      'section',
      h('h2', 'If something does not work'),
      h(
        'dl.faq',
        h('dt', 'The panel says "Bayaan AI is not running"'),
        h('dd', 'Start run_windows.bat and wait until the page opens. The panel connects by itself.'),
        h('dt', 'Do the other people need the extension?'),
        h('dd', 'No. They see the captions as a part of your video, on a computer or on a phone. Your camera has to be on.'),
        h('dt', 'No captions in my video'),
        h('dd', 'Reload the meeting page after installing the extension, then turn the camera off and on once.'),
        h('dt', 'My captions look mirrored to me'),
        h('dd', 'Meet and Zoom mirror your own preview. The others see the text the right way round.'),
        h('dt', 'I use the Zoom desktop app'),
        h('dd', 'The extension works in the browser. Join the same meeting from the browser instead.')
      )
    )
  );
  return () => {
    clearInterval(t);
    talk.dispose();
  };
}
