const DEFAULTS = { language: 'both', size: 1, voice: 'off', speaker: 'm', hand: 'auto', auto: true };
const state = document.getElementById('state');
let options = { ...DEFAULTS },
  server = null;
chrome.storage.local.get('options').then(d => {
  options = { ...options, ...d.options };
  for (const n of ['language', 'size', 'voice', 'speaker', 'hand']) {
    const i = document.querySelector(`input[name=${n}][value="${options[n]}"]`);
    if (i) i.checked = true;
  }
  document.getElementById('auto').checked = options.auto;
});
document.addEventListener('change', e => {
  const i = e.target;
  if (i.id === 'auto') options.auto = i.checked;
  else options[i.name] = i.name === 'size' ? Number(i.value) : i.value;
  chrome.storage.local.set({ options });
});
chrome.runtime.sendMessage({ type: 'status' }).then(s => {
  server = s;
  state.className = s ? 'on' : 'off';
  state.textContent = s
    ? s.ok
      ? 'Bayaan AI is running and ready.'
      : 'Bayaan AI is starting.'
    : 'Bayaan AI is not running. Start run_windows.bat.';
});
document.getElementById('panel').onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  try {
    await chrome.tabs.sendMessage(tab.id, { type: 'show-panel' });
    window.close();
  } catch {
    state.className = 'off';
    state.textContent = 'Open this on a Google Meet or Zoom page.';
  }
};
document.getElementById('open').onclick = () =>
  chrome.tabs.create({ url: `http://127.0.0.1:${server ? server.port : 8000}/` });
