"""One recording, seen in a slightly different way every time, so that a network learns the sign and not the recording.

Used twice: for the big training of the 788 signs (training/3_train.py) and when the app learns a sign of the user (finetune.py).
"""

import numpy as np
import torch

from .features import T, resample


def one_view(clip, bounds, fps, rng, change=True):
    """Recording -> the 32 moments that the network looks at."""
    rise, start, end, down = (float(v) for v in bounds)
    if not change:
        return resample(clip, rise, down)

    # In a sentence the hands do not come from a resting position: cut off a random part of the way up and down.
    m = rng.random()
    a = rise + (start - rise) * (rng.random() * 1.05 if m < 0.75 else 0) - (1 - min(1, m * 2)) * rng.random() * 3
    b = down - (down - end) * (rng.random() * 1.05 if m < 0.75 else 0)
    n = b - a
    a += n * rng.uniform(-0.04, 0.08)
    b -= n * rng.uniform(-0.04, 0.08)

    # A webcam and a slow computer give fewer pictures per second: keep every 2nd, 3rd or 4th frame.
    r = rng.random()
    k = 1 if r < 0.3 else 2 if r < 0.75 else 3 if r < 0.93 else 4
    if fps < 28:
        k = max(1, k - 1)
    if k > 1 and (b - a) / k >= 6:
        first = np.random.randint(k)
        clip = {key: v[first::k] for key, v in clip.items()}
        a, b = (a - first) / k, (b - first) / k

    if rng.random() < 0.35:  # the tracker loses a hand for a while
        clip = dict(clip)
        seen = clip['seen'].copy()
        hand, n = rng.integers(2), len(seen)
        gap = int(max(1, n * rng.uniform(0.04, 0.22)))
        at = rng.integers(0, max(1, n - gap))
        seen[at : at + gap, hand] = 0
        clip['seen'] = seen

    if rng.random() < 0.5:  # nobody signs at an even speed
        g, u = rng.uniform(-0.22, 0.22), np.linspace(0, 1, T)
        u = u + g * np.sin(np.pi * u) * (1 if rng.random() < 0.5 else np.cos(np.pi * u))
        return at_moments(clip, a + (b - a) * np.clip(u, 0, 1))
    return resample(clip, a, b)


def at_moments(clip, t):
    """The clip at any moments t (in frames). A hand is never blended with 'not visible'."""
    last = len(clip['pose']) - 1
    t = np.clip(t, 0, last)
    low = np.floor(t).astype(int)
    high = np.minimum(low + 1, last)
    w = (t - low).astype('f4')
    both = (clip['seen'][low] > 0) & (clip['seen'][high] > 0)
    near = np.where(w < 0.5, low, high)
    seen = np.where(both, 1.0, clip['seen'][near]).astype('f4')

    def between(a):
        k = w.reshape((-1,) + (1,) * (a.ndim - 1))
        return a[low] * (1 - k) + a[high] * k

    def hand(a):
        more = (1,) * (a.ndim - 2)
        return np.where(both.reshape(both.shape + more), between(a), a[near]) * seen.reshape(seen.shape + more)

    return (
        between(clip['pose']).astype('f4'),
        hand(clip['hand']).astype('f4'),
        hand(clip['shape']).astype('f4'),
        seen,
    )


def another_camera(pose, hand, shape, seen):
    """A whole batch: tilted camera, other distance and viewpoint, other body proportions, noise of the tracker."""
    n = len(pose)
    r = lambda *size: torch.rand(*size) * 2 - 1
    tilt = r(n) * 0.17
    c, s = torch.cos(tilt), torch.sin(tilt)
    wide, high, slant = 1 + r(n) * 0.14, 1 + r(n) * 0.14, r(n) * 0.10
    m = torch.stack([torch.stack([c * wide, -s * high + slant], -1), torch.stack([s * wide, c * high], -1)], -2)
    pose = torch.einsum('bij,btkj->btki', m, pose)
    hand = torch.einsum('bij,bthkj->bthki', m, hand)

    # the size of the hands and the place of the wrists differ between people
    wrist = hand[:, :, :, :1]
    hand = wrist + (hand - wrist) * (1 + r(n, 1, 2, 1, 1) * 0.13)
    move = r(n, 1, 2, 1, 2) * 0.09
    hand = hand + move
    pose = pose.clone()
    pose[:, :, 11:13] += move[:, :, :, 0] * 0.8
    pose[:, :, 9:11] += r(n, 1, 2, 2) * 0.09
    pose[:, :, :7] += r(n, 1, 1, 2) * 0.07

    turn_x, turn_y = r(n) * 0.30, r(n) * 0.35
    turn = rotation(tilt, 'z') @ rotation(turn_y, 'y') @ rotation(turn_x, 'x')
    shape = torch.einsum('bij,bthkj->bthki', turn, shape) * (1 + r(n, 1, 2, 1, 1) * 0.06)

    noise = 0.012
    hand = hand + torch.randn_like(hand) * noise
    shape = shape + torch.randn_like(shape) * 0.03
    pose = pose + torch.randn_like(pose) * noise
    return pose, hand, shape, seen


def rotation(angle, axis):
    c, s = torch.cos(angle), torch.sin(angle)
    one, zero = torch.ones_like(c), torch.zeros_like(c)
    rows = {
        'x': [[one, zero, zero], [zero, c, -s], [zero, s, c]],
        'y': [[c, zero, s], [zero, one, zero], [-s, zero, c]],
        'z': [[c, -s, zero], [s, c, zero], [zero, zero, one]],
    }[axis]
    return torch.stack([torch.stack(row, -1) for row in rows], -2)


def movement(clip, a, b):
    """How far a hand travels, and how much it changes its shape, between two frames."""
    travel = change = 0.0
    for k in (0, 1):
        seen = clip['seen'][a : b + 1, k] > 0
        if seen.sum() < 4:
            continue
        wrist, shape = clip['hand'][a : b + 1, k, 0][seen], clip['shape'][a : b + 1, k][seen]
        n = len(wrist)
        if n > 8:
            wrist, shape = wrist[n // 6 : n - n // 6], shape[n // 6 : n - n // 6]
        travel = max(travel, float(np.linalg.norm(wrist.max(0) - wrist.min(0))))
        change = max(change, float(np.abs(shape - np.median(shape, 0)).mean()))
    return travel, change
