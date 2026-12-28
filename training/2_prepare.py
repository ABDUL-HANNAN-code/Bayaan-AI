"""Step 2: raw positions -> clips that do not depend on the person or the camera.

backend/engine/landmarks.py does the work, and the app uses the same function for the webcam:
  - the middle of the shoulders becomes the centre and the width of the shoulders becomes 1, so a tall or a small person,
    near or far away, gives the same numbers
  - short gaps of the hand tracker are filled
  - every hand is also stored relative to its own wrist, which keeps its shape apart from its place
bounds() finds the moments at which the hands rise, the sign starts, the sign ends and the hands are down again.

usage: python 2_prepare.py [names]
"""

import sys

import numpy as np

from common import CLIPS, RAW
from backend.engine.landmarks import bounds, canonical


def recordings(name):
    z = np.load(RAW / f'{name}.npz')
    data, index = z['data'], z['index']
    for i, label in enumerate(map(str, z['labels'])):
        d = data[index[i] : index[i + 1]].astype('f4')
        n = len(d)
        body, hands, metric = d[:, :132].reshape(n, 33, 4), d[:, 132:258], d[:, 258:]
        yield label, body, hands.reshape(n, 2, 21, 3), metric.reshape(n, 2, 21, 3), *map(float, z['about'][i])


def prepare(name):
    clips, labels, index, limits, rates, skipped = [], [], [0], [], [], 0
    for label, body, hands, metric, aspect, fps in recordings(name):
        clip = canonical(body, hands, metric, aspect)
        if clip is None or len(clip['pose']) < 8:  # nobody was found, or the recording is too short
            skipped += 1
            continue
        clips.append(clip)
        labels.append(label)
        index.append(index[-1] + len(clip['pose']))
        limits.append(bounds(clip, fps))
        rates.append(fps)
    join = lambda key, kind: np.concatenate([c[key] for c in clips]).astype(kind)
    np.savez(
        CLIPS / f'{name}.npz',
        pose=join('pose', 'f2'),
        hand=join('hand', 'f2'),
        shape=join('shape', 'f2'),
        seen=join('seen', 'u1'),
        index=np.array(index),
        labels=np.array(labels),
        bounds=np.array(limits),
        fps=np.array(rates, 'f4'),
    )
    seconds = [(b[2] - b[1]) / f for b, f in zip(limits, rates)]
    print(f'{name}: {len(labels)} clips, {skipped} skipped, a sign takes {np.median(seconds):.1f} seconds')


if __name__ == '__main__':
    CLIPS.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or sorted(f.stem for f in RAW.glob('*.npz')):
        prepare(name)
