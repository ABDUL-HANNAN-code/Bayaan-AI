"""Fast hand and body tracking: two MediaPipe graphs running in parallel threads.

The hand graph is the full-accuracy model used to build the training landmarks. The body graph is the light model and
runs on every second frame because shoulders and head move slowly; its latest result is reused in between.
Handedness is decided from the body's wrists, which stays correct for crossed hands and for mirrored or unmirrored cameras.
"""

import os, shutil, threading

os.environ.setdefault('GLOG_minloglevel', '3')
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
import mediapipe as mp


def bring_body_model(name='pose_landmark_lite.tflite'):
    """MediaPipe downloads its light body model on first use. Bayaan AI brings it along, so this needs no internet."""
    ours = Path(__file__).resolve().parents[2] / 'models' / name
    place = Path(mp.__file__).parent / 'modules' / 'pose_landmark' / name
    if ours.exists() and not place.exists():
        try:
            shutil.copyfile(ours, place)
        except OSError:
            pass  # MediaPipe then downloads it


bring_body_model()


class Tracker:
    def __init__(self, pose_every=2, width=640):
        S = mp.solutions
        self.every = pose_every
        self.width = width
        self.n = 0
        self.pose = None
        self.crop = None
        self.size = None
        self.H = S.hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.45,
            min_tracking_confidence=0.45,
        )
        self.P = S.pose.Pose(
            static_image_mode=False,
            model_complexity=0,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.ex = ThreadPoolExecutor(2)
        self.lock = threading.Lock()
        self.prev = [None, None]

    def close(self):
        self.ex.shutdown(wait=True)
        self.H.close()
        self.P.close()

    def _region(self, w, h):
        """Square crop around the signing space, so a distant person still fills the hand detector's input."""
        if self.pose is None:
            return None
        p = self.pose
        if p[11, 3] < 0.5 or p[12, 3] < 0.5:
            return None
        a = p[11, :2] * (w, h)
        b = p[12, :2] * (w, h)
        sw = float(np.hypot(*(a - b)))
        c = (a + b) / 2
        if sw < 8:
            return None
        r = 2.15 * sw
        if 2 * r > 0.80 * min(w, h):
            return None
        x0, y0, x1, y1 = c[0] - r, c[1] - 0.85 * r, c[0] + r, c[1] + 1.15 * r
        if self.crop is not None:
            cx0, cy0, cx1, cy1 = self.crop
            q = cx1 - cx0
            if (
                abs((x0 + x1) - (cx0 + cx1)) / 2 < 0.12 * q
                and abs((y0 + y1) - (cy0 + cy1)) / 2 < 0.12 * q
                and 0.8 < (2 * r) / q < 1.25
            ):
                return self.crop
        return (x0, y0, x1, y1)

    def _hands(self, rgb):
        h, w = rgb.shape[:2]
        c = self._region(w, h)
        self.crop = c
        if c is None:
            x0 = y0 = 0
            view = rgb
        else:
            x0, y0, x1, y1 = max(0, int(c[0])), max(0, int(c[1])), min(w, int(c[2])), min(h, int(c[3]))
            view = np.ascontiguousarray(rgb[y0:y1, x0:x1])
            if view.shape[0] < 32 or view.shape[1] < 32:
                x0 = y0 = 0
                view = rgb
        r = self.H.process(view)
        out = []
        if r.multi_hand_landmarks:
            vh, vw = view.shape[:2]
            for i, l in enumerate(r.multi_hand_landmarks):
                a = np.array([(p.x, p.y, p.z) for p in l.landmark], np.float32)
                a[:, 0] = (a[:, 0] * vw + x0) / w
                a[:, 1] = (a[:, 1] * vh + y0) / h
                a[:, 2] *= vw / w
                m = np.array([(p.x, p.y, p.z) for p in r.multi_hand_world_landmarks[i].landmark], np.float32)
                q = r.multi_handedness[i].classification[0]
                # MediaPipe labels assume a mirrored image
                out.append((a, m, 0 if q.label == 'Right' else 1, float(q.score)))
        return out

    def _body(self, rgb):
        h, w = rgb.shape[:2]
        if w > 400:
            rgb = cv2.resize(rgb, (384, int(h * 384 / w)), interpolation=cv2.INTER_AREA)
        r = self.P.process(rgb)
        return (
            None
            if r.pose_landmarks is None
            else np.array([(p.x, p.y, p.z, p.visibility) for p in r.pose_landmarks.landmark], np.float32)
        )

    def __call__(self, bgr):
        """Returns pose (33,4), hands (2,21,3), world (2,21,3); index 0 is the signer's left hand; zeros when absent."""
        with self.lock:
            h, w = bgr.shape[:2]
            if w > self.width:
                bgr = cv2.resize(bgr, (self.width, int(round(h * self.width / w))), interpolation=cv2.INTER_AREA)
                h, w = bgr.shape[:2]
            if self.size != (w, h):
                self.size = (w, h)
                self.pose = None
                self.crop = None
                self.n = 0
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            due = self.pose is None or self.n % self.every == 0
            self.n += 1
            fb = self.ex.submit(self._body, rgb) if due else None
            fh = self.ex.submit(self._hands, rgb)
            found = fh.result()
            if fb is not None:
                self.pose = fb.result()
            P = np.zeros((33, 4), np.float32) if self.pose is None else self.pose.copy()
            H = np.zeros((2, 21, 3), np.float32)
            W = np.zeros((2, 21, 3), np.float32)
            asp = w / h

            def cost(d, k):
                """Distance of a detected hand to the body's wrist k and to where hand k was last seen."""
                a = d[0][0, :2]
                c = 0.0 if d[2] == k else 0.10 * d[3]
                if P[15 + k, 3] > 0.25:
                    c += min(0.6, float(np.hypot((a[0] - P[15 + k, 0]) * asp, a[1] - P[15 + k, 1])))
                if self.prev[k] is not None:
                    c += 0.5 * min(0.4, float(np.hypot((a[0] - self.prev[k][0]) * asp, a[1] - self.prev[k][1])))
                return c

            if len(found) == 1:
                d = found[0]
                k = 0 if cost(d, 0) <= cost(d, 1) else 1
                H[k], W[k] = d[0], d[1]
            elif len(found) >= 2:
                a, b = found[:2]
                if np.hypot(*(a[0][0, :2] - b[0][0, :2])) < 0.02:
                    H[a[2]], W[a[2]] = a[0], a[1]  # the same hand found twice
                elif cost(a, 0) + cost(b, 1) <= cost(a, 1) + cost(b, 0):
                    H[0], W[0], H[1], W[1] = a[0], a[1], b[0], b[1]
                else:
                    H[1], W[1], H[0], W[0] = a[0], a[1], b[0], b[1]
            for k in (0, 1):
                if np.abs(H[k]).sum() > 0:
                    self.prev[k] = H[k, 0, :2].copy()
            return P, H, W


def track_video(path, max_seconds=60, target_fps=30, progress=None, tracker=None):
    """Landmarks of a whole video file: (pose T,33,4), (hands), (world), aspect, fps, small JPEG pictures for AI help."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise ValueError('This video could not be opened. Please use MP4, WebM or MOV.')
    fps = cap.get(cv2.CAP_PROP_FPS)
    fps = fps if fps and np.isfinite(fps) and 1 < fps < 240 else 30.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    step = max(1, int(round(fps / target_fps)))
    t = tracker or Tracker()
    P = []
    H = []
    W = []
    F = []
    i = 0
    asp = 4 / 3
    try:
        while i < fps * max_seconds:
            ok, f = cap.read()
            if not ok:
                break
            i += 1
            if (i - 1) % step:
                continue
            asp = f.shape[1] / f.shape[0]
            p, h, w = t(f)
            P.append(p)
            H.append(h)
            W.append(w)
            k = min(1, 640 / max(f.shape[:2]))
            F.append(
                cv2.imencode(
                    '.jpg',
                    f if k == 1 else cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 80],
                )[1].tobytes()
            )
            if progress and len(P) % 10 == 0:
                progress(min(0.99, i / max(1, min(n if n > 0 else i * 2, fps * max_seconds))))
    finally:
        cap.release()
        if tracker is None:
            t.close()
    if len(P) < 4:
        raise ValueError('This video is too short.')
    return np.stack(P), np.stack(H), np.stack(W), asp, fps / step, F
