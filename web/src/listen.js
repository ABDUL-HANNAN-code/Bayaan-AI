// Speech input through the browser (Chrome and Edge). English or Urdu.
import { toast, store } from './ui.js';
let R = null;
export const languageOf = () => store.get('speech', 'en-US');
export function listen(done, partial, state = () => {}) {
  const S = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!S) {
    toast('Speech input works in Chrome and Edge. You can type the sentence instead.');
    return null;
  }
  if (R) {
    R.stop();
    R = null;
    return null;
  }
  R = new S();
  R.lang = languageOf();
  R.interimResults = true;
  R.continuous = false;
  let text = '';
  const t = toast(
    R.lang.startsWith('ur') ? 'Listening in Urdu. Speak now.' : 'Listening in English. Speak now.',
    'listen',
    15000
  );
  R.onresult = e => {
    text = [...e.results].map(r => r[0].transcript).join(' ');
    partial?.(text);
  };
  R.onerror = e => {
    const m = {
      'not-allowed': 'The microphone is blocked. Allow it from the address bar and try again.',
      'no-speech': 'Nothing was heard. Press the microphone and speak again.',
      network: 'Speech input needs an internet connection. You can type instead.',
      'audio-capture': 'No microphone was found.',
    }[e.error];
    if (m) toast(m, 'bad');
  };
  R.onend = () => {
    R = null;
    t.remove();
    state(false);
    if (text.trim()) done(text.trim());
  };
  state(true);
  R.start();
  return R;
}
