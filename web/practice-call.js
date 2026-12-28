// A meeting in one page: camera -> WebRTC connection -> second picture. The extension treats it like Meet or Zoom.
const $ = id => document.getElementById(id);
let stream = null,
  a = null,
  b = null;
const tell = () => {
  const v = document.documentElement.dataset.bayaanExtension;
  $('ext').className = 'big-state ' + (v ? 'ok' : '');
  $('ext').textContent = v
    ? `The extension is installed (version ${v}). Its panel opens when the camera is on.`
    : 'The extension is not installed in this browser yet. See Meetings on the Bayaan AI page.';
};
tell();
setInterval(tell, 1500);
// a short rest between two rounds, as between two sentences
$('guest').onended = () => setTimeout(() => stream?.active && $('guest').play().catch(() => {}), 2500);
$('go').onclick = async () => {
  $('msg').textContent = '';
  $('go').disabled = true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    $('me').srcObject = stream;
    a = new RTCPeerConnection();
    b = new RTCPeerConnection();
    a.onicecandidate = e => b.addIceCandidate(e.candidate);
    b.onicecandidate = e => a.addIceCandidate(e.candidate);
    b.ontrack = e => {
      $('you').srcObject = e.streams[0];
    };
    stream.getTracks().forEach(t => a.addTrack(t, stream));
    await a.setLocalDescription();
    await b.setRemoteDescription(a.localDescription);
    await b.setLocalDescription();
    await a.setRemoteDescription(b.localDescription);
    $('guest').play().catch(() => {});
    $('go').hidden = true;
    $('off').hidden = false;
  } catch (e) {
    $('msg').textContent =
      e.name === 'NotAllowedError'
        ? 'The camera is blocked. Allow it from the address bar and try again.'
        : 'The camera did not start: ' + e.message;
  }
  $('go').disabled = false;
};
$('off').onclick = () => {
  stream?.getTracks().forEach(t => t.stop());
  $('guest').pause();
  a?.close();
  b?.close();
  $('me').srcObject = $('you').srcObject = null;
  $('go').hidden = false;
  $('off').hidden = true;
};
