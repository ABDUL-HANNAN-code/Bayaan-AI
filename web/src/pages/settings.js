import { h, btn, icon, urdu, toast, choice, stage } from '../ui.js';
import { app, avatar, theme, motion } from '../main.js';
import { picker } from '../characters.js';
import { api } from '../api.js';
export default function settings(main) {
  const ai = h('div'),
    mine = h('ul.mine'),
    names = h('ul.mine');
  async function drawAI() {
    let s;
    try {
      s = await api('/api/ai');
    } catch (e) {
      ai.replaceChildren(h('p.bad', e.message));
      return;
    }
    app.health.ai = s;
    const key = h('input', {
      type: 'password',
      id: 'key',
      autocomplete: 'off',
      spellcheck: 'false',
      placeholder: 'sk-ant-...',
    });
    const save = async d => {
      try {
        await api('/api/ai', d);
        await drawAI();
      } catch (e) {
        toast(e.message, 'bad');
      }
    };
    ai.replaceChildren(
      h(
        'p',
        !s.installed
          ? 'The AI package is missing. Run run_windows.bat once more to install it.'
          : s.credentials
            ? `An AI account is set up on this computer (${s.credentials}).`
            : 'No AI account is set up yet.'
      ),
      h(
        'label.switch',
        h('input', {
          type: 'checkbox',
          checked: s.enabled,
          disabled: !s.installed,
          onchange: e => save({ enabled: e.currentTarget.checked }),
        }),
        h('span', 'Allow AI help')
      ),
      h(
        'label.switch',
        h('input', {
          type: 'checkbox',
          checked: s.auto,
          disabled: !s.enabled,
          onchange: e => save({ auto: e.currentTarget.checked }),
        }),
        h('span', 'Ask by itself when a sign is not recognised')
      ),
      h(
        'form.key',
        {
          onsubmit: e => {
            e.preventDefault();
            if (key.value.trim())
              save({ key: key.value.trim(), enabled: true }).then(() => toast('Saved the key on this computer.'));
          },
        },
        h('label', { for: 'key' }, 'Claude API key'),
        h('div.field', key, h('button', { type: 'submit' }, 'Save key')),
        h(
          'p.small',
          'The key is stored in your Windows user folder, not in the project, so it is not part of the files you hand in.'
        )
      ),
      h(
        'div.tools',
        btn('Test the connection', {
          disabled: !s.credentials || !s.installed,
          on: async e => {
            const b = e.currentTarget;
            b.disabled = true;
            try {
              const r = await api('/api/ai/test', {});
              toast(r.message, r.ok ? '' : 'bad');
            } catch (x) {
              toast(x.message, 'bad');
            }
            b.disabled = false;
          },
        }),
        s.credentials === 'saved key' && btn('Remove the key', { kind: 'plain', on: () => save({ key: '' }) })
      ),
      h(
        'p.small',
        'When you ask, the pictures of that one sign and pictures of similar dictionary signs are sent to Anthropic. We estimate 5 to 8 US cents for one request. Without AI help nothing leaves this computer.'
      )
    );
  }
  function drawMine() {
    mine.replaceChildren(
      ...(app.mine.length
        ? app.mine.map(m =>
            h(
              'li',
              h('b', m.english),
              m.urdu !== m.english && urdu(m.urdu),
              h(
                'span.small',
                [
                  m.examples && `your way of signing it, ${m.examples} correction${m.examples > 1 ? 's' : ''}`,
                  m.takes && `${m.takes.length} recording${m.takes.length > 1 ? 's' : ''}, ${m.state === 'trained' ? 'trained' : 'not trained yet'}`,
                ]
                  .filter(Boolean)
                  .join(', ')
              ),
              btn('Delete', {
                kind: 'plain',
                on: async () => {
                  try {
                    const r = await api('/api/my-signs/' + encodeURIComponent(m.name), undefined, 'DELETE');
                    app.mine = r.mine;
                    drawMine();
                  } catch (e) {
                    toast(e.message, 'bad');
                  }
                },
              })
            )
          )
        : [h('li.small', 'You have not added a sign yet.')])
    );
  }
  function drawNames() {
    names.replaceChildren(
      ...app.names.map(n =>
        h(
          'li',
          h('b', n.name),
          n.urdu && urdu(n.urdu),
          btn('Remove', { kind: 'plain', on: () => saveNames('/api/names/' + n.name, undefined, 'DELETE') })
        )
      )
    );
  }
  async function saveNames(...request) {
    try {
      app.names = (await api(...request)).names;
      drawNames();
      return true;
    } catch (e) {
      toast(e.message, 'bad');
    }
  }
  const spelled = h('input', { type: 'text', id: 'spelled', maxlength: 60, placeholder: 'For example: Zohaan' }),
    spelledUr = h('input', { type: 'text', id: 'spelledur', maxlength: 60, dir: 'rtl', lang: 'ur' });
  const host = h('div.host'),
    colours = choice(
      'Colours',
      [
        ['day', 'Day'],
        ['night', 'Night'],
      ],
      app.set.theme,
      theme
    ),
    moves = choice(
      'Animations',
      [
        ['full', 'All of them'],
        ['calm', 'Few, for slow computers'],
      ],
      app.set.motion,
      motion
    ),
    same = () => colours.set(app.set.theme);
  addEventListener('bayaan-theme', same);
  main.append(
    h('h1', { 'data-title': 'Settings' }, 'Settings'),
    h(
      'section.who',
      h(
        'div',
        h('h2', 'The character on the screen'),
        h('p', 'This person shows you the signs on every page.'),
        picker()
      ),
      stage('small', host)
    ),
    h(
      'section',
      h('h2', 'Colours and movement'),
      h('div.pairs', h('span.lab', 'Colours'), colours, h('span.lab', 'Animations'), moves)
    ),
    h(
      'section',
      h('h2', 'About you, when you sign'),
      h('p', 'Urdu verbs change with the speaker: ', urdu('جاتا ہوں'), ' or ', urdu('جاتی ہوں'), '.'),
      choice(
        'You are',
        [
          ['m', 'I am a man'],
          ['f', 'I am a woman'],
        ],
        app.set.speaker,
        v => app.save('speaker', v)
      ),
      h(
        'p',
        'The dictionary shows right-handed people. If you sign with your left hand, Bayaan AI turns the picture around.'
      ),
      choice(
        'Signing hand',
        [
          ['auto', 'Find out by itself'],
          ['right', 'Right hand'],
          ['left', 'Left hand'],
        ],
        app.set.hand,
        v => app.save('hand', v)
      )
    ),
    h(
      'section',
      h('h2', 'Your own signs'),
      h(
        'p',
        'Add signs and whole sentences on the page Teach. When you correct a word on the Signs to text page, Bayaan AI can also remember how you make that sign. Everything stays on this computer, and a newer copy of Bayaan AI finds it again.'
      ),
      h('a.button.primary', { href: '#/teach' }, icon('hand'), h('span', 'Teach a sign or a sentence')),
      mine
    ),
    h(
      'section',
      h('h2', 'Names you spell'),
      h(
        'p',
        'Bayaan AI knows about 1,100 Pakistani names and reads them even when a letter was signed badly. Add yours if it is not read correctly.'
      ),
      h(
        'form.form',
        {
          onsubmit: async e => {
            e.preventDefault();
            if (await saveNames('/api/names', { name: spelled.value, urdu: spelledUr.value }))
              spelled.value = spelledUr.value = '';
          },
        },
        h('div', h('label', { for: 'spelled' }, 'Name in English letters'), spelled),
        h('div', h('label', { for: 'spelledur' }, 'Name in Urdu'), spelledUr),
        h('button', { type: 'submit' }, 'Add the name')
      ),
      names
    ),
    h('section', h('h2', 'AI help for unclear signs'), ai),
    h(
      'section',
      h('h2', 'About'),
      h(
        'p',
        'Bayaan AI. Sign recordings: Hamza Foundation Academy for the Deaf through the sign-language-translator project, CC BY 4.0. Avatars: Microsoft Rocketbox, MIT. Hand and body tracking: Google MediaPipe, Apache 2.0. All licences are listed in THIRD_PARTY.md.'
      )
    )
  );
  drawAI();
  app.loaded.then(() => {
    drawMine();
    drawNames();
  });
  avatar
    .mount(host, {}, { distance: 1.5, lift: 0.06 })
    .then(p => p.view(0, 1))
    .catch(() => {});
  return () => {
    removeEventListener('bayaan-theme', same);
  };
}
