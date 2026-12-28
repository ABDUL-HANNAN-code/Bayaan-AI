"""Hand gestures that everybody knows: thumbs up, thumbs down, the OK ring and a wave.

People use them in front of a camera without thinking, and hold them still. The signs of the dictionary that have the same
hand shape all move ("complete" is an OK ring that travels), and the network has learned that a shape without its movement is
no sign. So these four are measured here directly, from the 21 points of the hand.
"""

import numpy as np

from .landmarks import LOW

FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))  # knuckle, middle joint, tip
HOLD, STILL = 0.3, 0.45  # seconds that a shape has to be shown, and to be held without moving
SHAKE = 0.16  # a still hand moves less than this (shoulder widths)


def longest(on):
    """(start, end) of the longest run of frames in which something is true. One missed frame does not end it."""
    best, start, last = (0, 0), None, None
    for i in np.flatnonzero(on):
        if start is None or i - last > 2:
            start = i
        last = i
        if last + 1 - start > best[1] - best[0]:
            best = start, last + 1
    return best


def waves(tip, wrist):
    """How often an open hand changes its direction from side to side."""
    x = tip[:, 0] - 0.4 * wrist[:, 0]
    if len(x) < 6:
        return 0
    x = np.convolve(x, np.ones(3) / 3, 'valid')
    turns, way, last = 0, 0, x[0]
    for v in x:
        if way == 0 and abs(v - last) > 0.10 or (v - last) * way < -0.10:
            turns, way, last = turns + 1, np.sign(v - last), v
        elif (v - last) * way > 0:
            last = v
    return turns


def gesture(clip, fps):
    """The gesture in a recording -> (name, was it held still?) or (None, False). Names: thumb, down, ok, wave."""
    best = (0, None, False)
    raised = [(clip['seen'][:, k] > 0) & (clip['hand'][:, k, 0, 1] > LOW) for k in (0, 1)]
    for k in (0, 1):
        s, h, up = clip['shape'][:, k], clip['hand'][:, k], raised[k]
        if up.sum() < HOLD * fps:
            continue
        # how straight every finger is: about 0.4 or more for a straight one, 0 or less for one folded into the hand
        straight = np.stack([np.linalg.norm(s[:, c], axis=1) - np.linalg.norm(s[:, b], axis=1) for _, b, c in FINGERS], 1)
        thumb = s[:, 4] - s[:, 2]
        steep = thumb[:, 1] / (np.linalg.norm(thumb, axis=1) + 1e-6)
        fist = (straight < 0.12).all(1) & (np.linalg.norm(s[:, 4] - s[:, 6], axis=1) > 0.42)  # the thumb stands off
        knuckles = s[:, [5, 6, 9, 10, 13, 14, 17, 18], 1]
        shapes = dict(
            thumb=fist & (steep > 0.72) & (s[:, 4, 1] > knuckles.max(1) + 0.18),
            down=fist & (steep < -0.72) & (s[:, 4, 1] < knuckles.min(1) - 0.18),
            ok=(np.linalg.norm(s[:, 4] - s[:, 8], axis=1) < 0.36)
            & (straight[:, 1:] > 0.24).all(1)
            & (straight[:, 0] < 0.55)
            & (s[:, 12, 1] > 0.9),
        )
        for name, on in shapes.items():
            a, b = longest(on & up)
            if b - a < HOLD * fps or b - a <= best[0]:
                continue
            # still: the hand stays where it is for most of the time, and the other hand does nothing
            n, still = max(3, int(STILL * fps)), False
            for i in range(a, b - n + 1):
                path = h[i : i + n, 0][up[i : i + n]]
                still = still or len(path) > 2 and np.ptp(path, 0).max() < SHAKE
            alone = raised[1 - k].sum() < 0.35 * up.sum()
            best = b - a, name, bool(still and alone and b - a > 0.45 * up.sum())
        flat = (straight > 0.38).all(1) & up & (s[:, 12, 1] > 1.1) & (h[:, 0, 1] > -0.75)
        a, b = longest(flat)
        if b - a > max(0.5 * fps, best[0]) and np.ptp(h[a:b, 0, 1]) < 0.45 and waves(h[a:b, 12], h[a:b, 0]) >= 4:
            best = b - a, 'wave', False
    return best[1:]
