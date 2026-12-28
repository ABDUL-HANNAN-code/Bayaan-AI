"""Build continuous signing from one signer's isolated clips: strokes joined by natural hand transitions (coarticulation)."""

import numpy as np
from .landmarks import wrists

KEYS = ('pose', 'hand', 'shape', 'seen')


def cut(c, a, b):
    return {k: c[k][a : b + 1] for k in KEYS}


def at_fps(c, fps, to):
    """Resample a clip to a common frame rate (nearest frame for visibility)."""
    if abs(fps - to) < 1:
        return c
    n = max(2, int(round(len(c['pose']) * to / fps)))
    t = np.linspace(0, len(c['pose']) - 1, n)
    l = np.floor(t).astype(int)
    h = np.minimum(l + 1, len(c['pose']) - 1)
    w = (t - l).astype('f4')
    near = np.where(w < 0.5, l, h)
    both = (c['seen'][l] > 0) & (c['seen'][h] > 0)
    o = {}
    ww = w[:, None, None]
    o['pose'] = c['pose'][l] * (1 - ww) + c['pose'][h] * ww
    for k in ('hand', 'shape'):
        z = w[:, None, None, None]
        o[k] = np.where(both[..., None, None], c[k][l] * (1 - z) + c[k][h] * z, c[k][near])
    o['seen'] = c['seen'][near]
    return o


def ease(n):
    u = (np.arange(1, n + 1) / (n + 1)).astype('f4')
    return u * u * (3 - 2 * u)


def bridge(a, b, n):
    """Hand transition from the last frame of clip a to the first frame of clip b."""
    u = ease(n)
    o = {'pose': a['pose'][-1] * (1 - u[:, None, None]) + b['pose'][0] * u[:, None, None]}
    sa, sb = a['seen'][-1] > 0, b['seen'][0] > 0
    H = np.zeros((n, 2, 21, 2), 'f4')
    S = np.zeros((n, 2, 21, 3), 'f4')
    V = np.zeros((n, 2), 'f4')
    wa, wb = wrists(a)[-1], wrists(b)[0]
    z = u[:, None, None]
    for k in range(2):
        if sa[k] and sb[k]:
            H[:, k] = a['hand'][-1, k] * (1 - z) + b['hand'][0, k] * z
            S[:, k] = a['shape'][-1, k] * (1 - z) + b['shape'][0, k] * z
            V[:, k] = 1
        elif sa[k]:
            m = u < 0.6
            H[:, k] = a['hand'][-1, k] + (wb[k] - wa[k]) * z
            S[:, k] = a['shape'][-1, k]
            V[:, k] = m & (H[:, k, 0, 1] > -1.6)
        elif sb[k]:
            m = u > 0.4
            H[:, k] = b['hand'][0, k] + (wa[k] - wb[k]) * (1 - z)
            S[:, k] = b['shape'][0, k]
            V[:, k] = m & (H[:, k, 0, 1] > -1.6)
    o['hand'] = H * V[..., None, None]
    o['shape'] = S * V[..., None, None]
    o['seen'] = V
    return o


def sentence(items, rng, fps=30.0, hold=(0.0, 0.10), rate=(3.2, 6.5)):
    """items: [(clip,bounds,fps)]. Returns (clip, [(first,last) frame of every sign])."""
    parts = []
    spans = []
    n = 0
    last = None
    for q, (c, b, f) in enumerate(items):
        k = 30.0 / f if f < 28 else 1.0
        c = at_fps(c, f, fps)
        s, i, j, e = [int(round(v * fps / f)) for v in b]
        N = len(c['pose']) - 1
        i = min(i, N)
        j = min(max(j, i + 2), N)
        e = min(max(e, j), N)
        lead = rng.uniform(0, 0.35)
        tail = rng.uniform(0, 0.35)
        a = s if q == 0 else int(round(i - (i - s) * lead))
        z = e if q == len(items) - 1 else int(round(j + (e - j) * tail))
        p = cut(c, max(0, a), max(a + 3, z))
        if last is not None:
            d = np.linalg.norm(wrists(last)[-1] - wrists(p)[0], axis=1)
            act = np.maximum(wrists(last)[-1][:, 1], wrists(p)[0][:, 1]) > -1.45
            d = (d * act).max()
            m = int(np.clip(d / rng.uniform(*rate), 0.07, 0.42) * fps) + int(rng.uniform(*hold) * fps)
            m = max(2, m)
            parts.append(bridge(last, p, m))
            n += m
        L = len(p['pose'])
        spans.append(
            (n + (max(0, i - a) if q == 0 else 0), n + L - 1 - (max(0, z - j) if q == len(items) - 1 else 0))
        )
        parts.append(p)
        n += L
        last = p
    return {k: np.concatenate([p[k] for p in parts]) for k in KEYS}, spans
