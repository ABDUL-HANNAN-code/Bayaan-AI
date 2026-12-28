"""Training samples: real recordings, changed a little every time, so that the network learns the sign and not the recording.

Three kinds are mixed:
  a whole sign       trimmed, slower or faster, filmed by a slower camera, with a hand lost for a moment
  a sign in context  the same sign inside a sentence: the hands come from one sign and go on to the next
  no sign            transitions, half signs, hands being raised or lowered, a pose held without its movement
"""

import numpy as np

from common import load_clips
from backend.engine.compose import bridge, cut
from backend.engine.variations import another_camera, movement, one_view  # noqa: F401 (3_train.py takes them from here)

KEYS = ('pose', 'hand', 'shape', 'seen')


class Clips:
    """All recordings of some clip files."""

    def __init__(self, names):
        self.clips, self.labels, self.source, self.bounds, self.fps = [], [], [], [], []
        for name in names:
            for label, clip, fps, bounds in load_clips(name):
                self.clips.append(clip)
                self.labels.append(label)
                self.source.append(name)
                self.bounds.append(bounds)
                self.fps.append(fps)

    def __len__(self):
        return len(self.clips)

    def core(self, i):
        """Frames at which the hands rise, the sign starts, the sign ends, the hands are down again."""
        rise, start, end, down = (int(v) for v in self.bounds[i])
        last = len(self.clips[i]['pose']) - 1
        return rise, min(start, last), min(max(end, start + 3), last), min(down, last)


# ---- signs in sentences, and movements that are no sign


def held(clip, t, n, rng):
    """One moment of a clip, held for n frames by a hand that is never perfectly still."""
    o = {k: np.repeat(clip[k][t : t + 1], n, 0) for k in KEYS}
    drift = np.cumsum(rng.normal(0, 0.006, (n, 2, 2)), 0)
    drift = (drift + np.linspace(0, 1, n)[:, None, None] * rng.normal(0, 0.025, (1, 2, 2))).astype('f4')
    o['hand'] = o['hand'] + drift[:, :, None] * (o['seen'][..., None, None] > 0)
    o['pose'][:, 11:13] += drift
    return o


def joined(parts):
    return {k: np.concatenate([p[k] for p in parts]) for k in KEYS}


class Context:
    """Makes the second and the third kind of sample."""

    def __init__(self, data):
        self.data, self.same_person = data, {}
        for i, name in enumerate(data.source):
            self.same_person.setdefault(name, []).append(i)
        self.same_person = {k: np.array(v) for k, v in self.same_person.items()}
        how = {}
        for i, label in enumerate(data.labels):
            _, a, b, _ = data.core(i)
            how.setdefault(label, []).append(movement(data.clips[i], a, b))
        how = {label: np.median(np.array(v), 0) for label, v in how.items()}
        self.still = {label for label, (t, c) in how.items() if t < 0.22 and c < 0.09}  # most letters
        self.moving = {label for label, (t, c) in how.items() if t > 0.30 or c > 0.13}

    def another(self, i, rng):
        """Another recording of the same person."""
        group = self.same_person[self.data.source[i]]
        return int(group[rng.integers(len(group))])

    def held_sign(self, i, rng):
        """A sign without movement, such as a letter: only the part where the hand is held."""
        _, a, b, _ = self.data.core(i)
        clip = self.data.clips[i]
        t = min(int(rng.uniform(a + 0.25 * (b - a), b - 0.25 * (b - a))), len(clip['pose']) - 1)
        if not clip['seen'][t].any():
            return None
        n = int(rng.uniform(8, 36))
        return held(clip, t, n, rng), (0, 0.02, n - 1.02, n - 1)

    def in_sentence(self, i, rng):
        """The sign, with the end of another sign before it and the start of another sign after it."""
        data, fps = self.data, self.data.fps[i]
        rise, a, b, down = data.core(i)
        first = max(rise, int(a - (a - rise) * rng.uniform(0, 0.35)))
        last = min(down, int(b + (down - b) * rng.uniform(0, 0.35)))
        sign, side, before, parts = cut(data.clips[i], first, last), rng.random(), 0, []
        if side < 0.8:
            j = self.another(i, rng)
            _, p, q, _ = data.core(j)
            end = cut(data.clips[j], max(p, q - 5), q)
            before = int(rng.uniform(0.08, 0.36) * fps) + 2
            parts = [bridge(end, sign, before)]
        parts = parts + [sign]
        n = len(sign['pose'])
        if side > 0.2:
            j = self.another(i, rng)
            _, p, q, _ = data.core(j)
            start = cut(data.clips[j], p, min(q, p + 5))
            parts.append(bridge(sign, start, int(rng.uniform(0.08, 0.36) * fps) + 2))
        clip = joined(parts)
        total = len(clip['pose'])
        low = before * rng.uniform(0.1, 1.0)
        high = total - 1 - (total - before - n) * rng.uniform(0.1, 1.0)
        return clip, (low, low + 0.02, high - 0.02, high)

    def no_sign(self, i, rng):
        """A movement that means nothing."""
        data, fps, clip = self.data, self.data.fps[i], self.data.clips[i]
        rise, a, b, down = data.core(i)
        size, kind = b - a, rng.random()
        whole = lambda c: (c, (0, 0.02, len(c['pose']) - 1.02, len(c['pose']) - 1))
        if rng.random() < 0.28 and data.labels[i] in self.moving:  # a pose without its movement
            t = min(int(rng.uniform(a + 0.05 * size, b - 0.05 * size)), len(clip['pose']) - 1)
            if rng.random() < 0.35 and a - rise > 4 and clip['seen'][a].any():
                return whole(joined([cut(clip, rise, a), held(clip, a, int(rng.uniform(8, 30)), rng)]))
            if clip['seen'][t].any():
                return whole(held(clip, t, int(rng.uniform(8, 36)), rng))
        if kind < 0.55:  # the end of one sign, the way to the next, its start
            j = self.another(i, rng)
            _, p, q, _ = data.core(j)
            end = cut(clip, int(b - size * rng.uniform(0.12, 0.42)), b)
            start = cut(data.clips[j], p, int(p + (q - p) * rng.uniform(0.12, 0.42)))
            return whole(joined([end, bridge(end, start, int(rng.uniform(0.08, 0.4) * fps) + 2), start]))
        if kind < 0.75 and a - rise > 4:
            return whole(cut(clip, rise, a))  # raising the hands
        if kind < 0.92 and down - b > 4:
            return whole(cut(clip, b, down))  # lowering the hands
        return whole(cut(clip, 0, min(max(6, rise), len(clip['pose']) - 1)))  # resting
