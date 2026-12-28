"""A movement as the numbers that the network reads. Training and the app use exactly the same code."""

import numpy as np
import torch

T = 32  # moments per sign: a fast and a slow signer give the same number
WAYS = [0, 4, 8, 12]  # wrist, thumb, index finger, middle finger
TIPS = [0, 4, 8, 12, 16, 20]  # wrist and the five finger tips

# body 13 x 2, hands 2 x 21 x 2, hand shapes 2 x 20 x 3, visible 2, hands to mouth 2 x 4 x 2, hand to hand 2 + 2,
# wrists 2 x 2, speed of the arms 4 x 2, speed of the fingers 2 x 6 x 2
DIM = 26 + 84 + 120 + 2 + 16 + 2 + 2 + 4 + 8 + 24


def resample(clip, start, end, n=T):
    """n evenly spaced moments between two frames (fractions are allowed). A hand is never blended with 'not visible'.
    With lists of frames, all the pieces are cut in one step, and the result has one more dimension in front."""
    last = len(clip['pose']) - 1
    t = np.clip(np.linspace(start, end, n, axis=-1), 0, last)
    low = np.floor(t).astype(int)
    high = np.minimum(low + 1, last)
    w = (t - low).astype('f4')
    seen = clip['seen']
    both = (seen[low] > 0) & (seen[high] > 0)
    near = np.where(w < 0.5, low, high)
    visible = np.where(both, 1.0, seen[near]).astype('f4')

    def between(a):
        k = w.reshape(w.shape + (1,) * (a.ndim - 1))
        return a[low] * (1 - k) + a[high] * k

    def hand(a):
        more = (1,) * (a.ndim - 2)
        return np.where(both.reshape(both.shape + more), between(a), a[near]) * visible.reshape(visible.shape + more)

    return (
        between(clip['pose']).astype('f4'),
        hand(clip['hand']).astype('f4'),
        hand(clip['shape']).astype('f4'),
        visible,
    )


def speed(x, ok=None):
    """Change between the moment before and the moment after. ok: only where the hand was visible both times."""
    v = torch.zeros_like(x)
    v[:, 1:-1] = (x[:, 2:] - x[:, :-2]) * 2.5
    if ok is not None:
        k = torch.zeros_like(ok)
        k[:, 1:-1] = ok[:, 2:] * ok[:, :-2]
        v = v * k
    return v


def features(pose, hand, shape, seen):
    """A batch of resampled clips -> (clips, 32 moments, 288 numbers)."""
    n, moments = pose.shape[:2]
    flat = lambda x: x.reshape(n, moments, -1)
    visible = seen[..., None, None]
    hand, shape = hand * visible, shape * visible

    mouth = pose[:, :, 5:7].mean(2, keepdim=True)
    to_mouth = (hand[:, :, :, WAYS] - mouth[:, :, None]) * visible
    both = (seen[..., 0] * seen[..., 1])[..., None]
    wrist_to_wrist = (hand[:, :, 1, 0] - hand[:, :, 0, 0]) * both
    finger_to_finger = (hand[:, :, 1, 8] - hand[:, :, 0, 8]) * both

    # wrists from the hand tracker where the hand is visible, otherwise from the body tracker
    wrists = torch.where(seen[..., None] > 0, hand[:, :, :, 0], pose[:, :, 11:13])
    arms = torch.cat([pose[:, :, 9:11], wrists], 2)
    return torch.cat(
        [
            flat(pose),
            flat(hand),
            flat(shape[:, :, :, 1:]),
            seen,
            flat(to_mouth),
            wrist_to_wrist,
            finger_to_finger,
            flat(wrists),
            flat(speed(arms)),
            flat(speed(hand[:, :, :, TIPS], visible)),
        ],
        -1,
    )
