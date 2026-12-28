// Webcam capture: steady JPEG frames for the recogniser.
export class Camera {
  constructor(video) {
    this.v = video;
    this.on = false;
    this.c = document.createElement('canvas');
    this.x = this.c.getContext('2d', { willReadFrequently: false });
    this.fps = 18;
  }
  async start() {
    if (!navigator.mediaDevices?.getUserMedia)
      throw new Error('This browser cannot use the camera. Open Bayaan AI in Chrome or Edge.');
    try {
      this.s = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 }, facingMode: 'user' },
      });
    } catch (e) {
      throw new Error(
        {
          NotAllowedError:
            'The camera is blocked. Click the camera icon in the address bar, allow it, then start again.',
          NotFoundError: 'No camera was found. Connect one and start again.',
          NotReadableError:
            'Another program is using the camera. Close it, for example Zoom or Meet, then start again.',
        }[e.name] || 'The camera did not start: ' + e.message
      );
    }
    this.v.srcObject = this.s;
    this.v.muted = true;
    this.v.playsInline = true;
    await this.v.play();
    this.on = true;
  }
  /** Calls send(ArrayBuffer, milliseconds) for every captured frame. ready(): may another one be sent? */
  capture(send, ready = () => true) {
    let last = 0,
      busy = false;
    const tick = () => {
      if (!this.on) return;
      const n = performance.now();
      if (!busy && n - last >= 1000 / this.fps - 4 && this.v.readyState >= 2 && ready()) {
        last = n;
        busy = true;
        const w = this.v.videoWidth,
          h = this.v.videoHeight,
          k = Math.min(1, 640 / Math.max(w, h));
        this.c.width = Math.round(w * k);
        this.c.height = Math.round(h * k);
        this.x.drawImage(this.v, 0, 0, this.c.width, this.c.height);
        this.c.toBlob(
          async b => {
            busy = false;
            if (b && this.on) send(await b.arrayBuffer(), n);
          },
          'image/jpeg',
          0.8
        );
      }
      if (this.v.requestVideoFrameCallback) this.v.requestVideoFrameCallback(tick);
      else setTimeout(tick, 25);
    };
    tick();
  }
  stop() {
    this.on = false;
    this.s?.getTracks().forEach(t => t.stop());
    this.v.srcObject = null;
  }
}
