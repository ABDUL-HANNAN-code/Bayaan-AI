"""Canonical body-relative landmark streams, shared by training, live camera, uploads and the meeting extension.

A clip is stored as a dict of arrays over T frames:
  pose  (T,13,2)   nose, eyes, ears, mouth corners, shoulders, elbows, wrists in the body frame
  hand  (T,2,21,2) left and right hand in the body frame
  shape (T,2,21,3) hand shape: metric 3D landmarks, wrist-centred and divided by palm length
  seen  (T,2)      1 where the hand was tracked
A clip made by canonical() also knows its scale: the shoulder width in the picture. Two more entries can be there:
  rest  (2,2)      where each hand rests, see resting()
  gone  (T,2)      1 where a hand rests although its guessed place looks raised, see gone()
Body frame: origin = middle of the shoulders, unit = shoulder width, x to the viewer's right, y up.
"""

import numpy as np

POSE = [0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]
SHOULDERS = (7, 8)
ELBOWS = (9, 10)
WRISTS = (11, 12)


def interp(a, ok, limit=None):
    """Linear interpolation across missing frames. Gaps longer than `limit` frames stay marked as missing."""
    T = len(a)
    f = np.flatnonzero(ok)
    if len(f) == 0:
        return a, ok
    if len(f) == T:
        return a, ok
    t = np.arange(T)
    s = a.reshape(T, -1).copy()
    r = np.clip(np.searchsorted(f, t), 0, len(f) - 1)
    l = np.clip(np.searchsorted(f, t, side='right') - 1, 0, len(f) - 1)
    lo, hi = f[l], f[r]
    w = np.where(hi > lo, (t - lo) / np.maximum(hi - lo, 1), 0.0)[:, None]
    s = s[lo] * (1 - w) + s[hi] * w
    good = ok.copy()
    if limit:
        good |= ((hi - lo) <= limit + 1) & (lo <= t) & (t <= hi)
    return s.reshape(a.shape), good


def canonical(pose, hands, world, aspect):
    """pose (T,33,>=2), hands (T,2,21,3), world (T,2,21,3); absent landmarks are zeros. Returns a clip or None."""
    pose = np.asarray(pose, np.float32)
    hands = np.asarray(hands, np.float32)
    world = np.asarray(world, np.float32)
    have = np.abs(pose[:, 11:13, :2]).sum((1, 2)) > 0
    if have.sum() < 2:
        return None
    P = pose[..., :2].copy()
    P[..., 0] *= aspect
    P, _ = interp(P, have)
    H = hands[..., :2].copy()
    H[..., 0] *= aspect
    seen = np.abs(hands).sum((2, 3)) > 0
    c = (P[:, 11] + P[:, 12]) / 2
    w = np.linalg.norm(P[:, 11] - P[:, 12], axis=1)
    s = float(np.percentile(w, 70))
    if s < 1e-3:
        return None
    c = _smooth(c, 2.0)
    P = (P[:, POSE] - c[:, None]) / s
    P[..., 1] *= -1
    H = (H - c[:, None, None]) / s
    H[..., 1] *= -1
    W = world.copy()
    W[..., 1] *= -1
    W[..., 2] *= -1
    W -= W[:, :, :1]
    palm = np.linalg.norm(W[:, :, 9], axis=-1)
    bad = palm < 1e-5
    if (bad & seen).any():  # tracker without metric landmarks: fall back to image landmarks
        I = hands.copy()
        I[..., 0] *= aspect
        I[..., 2] *= aspect
        I -= I[:, :, :1]
        I[..., 1] *= -1
        I[..., 2] *= -1
        W = np.where((bad & seen)[..., None, None], I, W)
        palm = np.linalg.norm(W[:, :, 9], axis=-1)
    W = W / np.maximum(palm, 1e-5)[..., None, None]
    out_h = np.zeros_like(H)
    out_w = np.zeros_like(W)
    ok = np.zeros_like(seen)
    for k in range(2):
        if not seen[:, k].any():
            continue
        a, g = interp(np.concatenate([H[:, k], W[:, k]], -1), seen[:, k], 6)
        a = np.where(g[:, None, None], a, 0)
        out_h[:, k] = a[..., :2]
        out_w[:, k] = a[..., 2:]
        ok[:, k] = g
    return dict(
        pose=np.clip(P, -6, 6).astype('f4'),
        hand=np.clip(out_h, -6, 6).astype('f4'),
        shape=np.clip(out_w, -4, 4).astype('f4'),
        seen=ok.astype('f4'),
        scale=s,
    )


def _smooth(a, s):
    r = int(3 * s + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    b = np.concatenate([np.repeat(a[:1], r, 0), a, np.repeat(a[-1:], r, 0)])
    return np.stack([np.convolve(b[:, j], k, 'valid') for j in range(a.shape[1])], 1).astype(a.dtype)


def wrists(c):
    """Best wrist estimate per hand: the hand tracker where available, else the body tracker."""
    w = c['pose'][:, list(WRISTS)].copy()
    m = c['seen'][..., None] > 0
    return np.where(m, c['hand'][:, :, 0], w)


LOW = -1.30  # a hand below this is resting
# so is a hand this near to the place where the person rests it (GUESS: hand not seen, wrist only estimated from the
# arm)
AWAY, GUESS = 0.28, 0.50


def resting(c, fps):
    """(2,2) place where each hand rests in this clip, NaN when the clip does not show it. People sitting at a desk, and cameras that
    look up, show resting hands well above LOW."""
    w = wrists(c)
    T = len(w)
    n = max(2, int(round(0.2 * fps)))
    r = np.full((2, 2), np.nan, np.float32)
    if T < 3 * n:
        return r
    for k in range(2):
        q = _smooth(w[:, k], fps * 0.05)
        i = np.arange(T - n + 1)[:, None] + np.arange(n)
        span = np.ptp(q[i], 1).max(1)
        sure = (c['seen'][:, k][i] > 0).all(1)
        y = q[i, 1].mean(1)
        f = np.flatnonzero((span < np.where(sure, 0.10, 0.18)) & (y < -0.40))  # quiet and low
        if len(f) > 1:
            r[k] = np.median(q[i[f[y[f] < y[f].min() + 0.18]]].reshape(-1, 2), 0)
    return r


NEAR, DESK = 0.35, -0.35


def gone(c, fps):
    """(T,2) 1 where a hand has left the picture. The body tracker still guesses a wrist for it, and at a desk this guess can be
    as high as a real sign. So a hand rests when no picture within NEAR seconds shows it, and its guess is below DESK."""
    y, moments = wrists(c)[..., 1], np.arange(len(c['seen']))
    out = np.zeros_like(c['seen'])
    for k in (0, 1):
        found = np.flatnonzero((c['seen'][:, k] > 0) & (y[:, k] > LOW))
        far = np.full(len(moments), np.inf)
        if len(found):
            i = np.searchsorted(found, moments)
            before, after = found[np.clip(i - 1, 0, None)], found[np.clip(i, None, len(found) - 1)]
            far = np.minimum(abs(moments - before), abs(moments - after))
        out[:, k] = (far > NEAR * fps) & (y[:, k] < DESK) & (c['seen'][:, k] == 0)
    return out


def activity(c, fps=20.0):
    """1 for frames in which at least one hand is raised out of the resting position."""
    if c.get('rest') is None:
        c['rest'] = resting(c, fps)
    w = wrists(c)
    high = w[..., 1] > LOW
    away = ~(np.linalg.norm(w - c['rest'][None], axis=-1) < np.where(c['seen'] > 0, AWAY, GUESS))
    up = high & away
    if up.any(1).sum() < max(3, 0.12 * len(w)):
        up = high  # nothing left: the quiet hands are the sign itself
    if c.get('gone') is not None and (up & (c['gone'] == 0)).any(1).sum() >= 3:
        up = up & (c['gone'] == 0)
    return up.any(1), up


def recordings(c, fps, pause=0.45, edge=0.4):
    """Cuts a long clip where both hands rest for `pause` seconds -> [(first frame, part), ...]. Each part keeps up to
    `edge` seconds of the rest around it, because the way up and down belongs to a sign."""
    raised = np.flatnonzero(activity(c, fps)[0])
    if len(raised) == 0:
        return [(0, c)]
    breaks = np.flatnonzero(np.diff(raised) > pause * fps)
    last, out = len(c['pose']) - 1, []
    for a, b in zip(raised[[0, *(breaks + 1)]], raised[[*breaks, -1]]):
        a, b = max(0, int(a - edge * fps)), min(last, int(b + edge * fps))
        out.append((a, part(c, a, b + 1)))
    return out


def part(c, a, b):
    """The frames a to b of a clip."""
    streams = [k for k in ('pose', 'hand', 'shape', 'seen', 'gone') if c.get(k) is not None]
    return {**{k: c[k][a:b] for k in streams}, **({'rest': c['rest']} if c.get('rest') is not None else {})}


FLIP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11]


def mirrored(c):
    """The same signing seen in a mirror: a left-handed signer becomes a right-handed one."""
    f = np.array([-1, 1], 'f4')
    o = dict(
        pose=c['pose'][:, FLIP] * f,
        hand=c['hand'][:, ::-1] * f,
        shape=c['shape'][:, ::-1] * np.array([-1, 1, 1], 'f4'),
        seen=c['seen'][:, ::-1],
    )
    if c.get('rest') is not None:
        o['rest'] = c['rest'][::-1] * f
    if c.get('gone') is not None:
        o['gone'] = c['gone'][:, ::-1]
    if 'scale' in c:
        o['scale'] = c['scale']
    return o


def leaning(c, fps):
    """Seconds in which only the left hand, and only the right hand, is raised."""
    _, u = activity(c, fps)
    return float((u[:, 0] & ~u[:, 1]).sum()) / fps, float((u[:, 1] & ~u[:, 0]).sum()) / fps


def speed(c, fps):
    w = wrists(c)
    act = w[..., 1] > -1.45
    v = np.zeros(len(w), np.float32)
    if len(w) > 1:
        d = np.linalg.norm(np.diff(w, axis=0), axis=-1) * fps
        d = np.where(act[1:] | act[:-1], d, 0)
        v[1:] = d.max(1)
        v[0] = v[1]
    return _smooth(v[:, None], max(0.6, fps * 0.035))[:, 0]


def bounds(c, fps):
    """(start,core_start,core_end,end): raised part of a clip and its stroke without the approach and the retreat."""
    a, _ = activity(c, fps)
    f = np.flatnonzero(a)
    T = len(a)
    if len(f) < 3:
        return 0, 0, T - 1, T - 1
    s, e = int(f[0]), int(f[-1])
    v = speed(c, fps)
    n = e - s + 1
    pk = v[s : e + 1].max() + 1e-6
    i = s
    while i < s + n * 0.4 and not (v[i] <= v[min(i + 1, T - 1)] and v[i] < 0.5 * pk and i > s + 1):
        i += 1
    j = e
    while j > e - n * 0.4 and not (v[j] <= v[max(j - 1, 0)] and v[j] < 0.5 * pk and j < e - 1):
        j -= 1
    if i >= s + n * 0.4:
        i = s + int(n * 0.12)
    if j <= e - n * 0.4:
        j = e - int(n * 0.12)
    return s, min(i, j), max(i, j), e
