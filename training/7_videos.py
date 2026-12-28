"""Step 7: real videos, from the file to the sentence.

usage: python 7_videos.py        all videos of the dictionary (about an hour; the positions are kept in data/videos)
       python 7_videos.py 40     only 40 of them

Steps 5 and 6 start from hand and body positions that were published with the recordings. Here the app does everything
itself, exactly as with a video that a user uploads: it opens the file, follows the hands with backend/engine/tracker.py
and reads the sign. The two networks used here have not seen the people of these videos.

First: python 1_download.py videos
Result: results/videos.json
"""

import json
import sys

import numpy as np

from common import HERE, RAW, RESULTS, group_of, low_priority, recognizer
from backend.engine.landmarks import canonical

VIDEOS = RAW / 'videos'
FOUND = HERE / 'data' / 'videos'
SHOWN = 0.7  # the app shows a word without a question mark from this certainty on


def follow(path):
    """Hand and body positions of a video. Reading a file twice is not necessary, so they are kept."""
    kept = FOUND / f'{path.stem}.npz'
    if not kept.exists():
        from backend.engine.tracker import track_video

        body, hands, metric, aspect, fps, _ = track_video(str(path))
        np.savez(kept, P=body, H=hands, W=metric, m=[aspect, fps])
    z = np.load(kept)
    return z['P'], z['H'], z['W'], *map(float, z['m'])


def main():
    app = recognizer(group_of('dict'))
    app.set_mode('everyday')
    files = [f for f in sorted(VIDEOS.glob('*.mp4')) if f.stem.removeprefix('pk-hfad-1_') in app.labels]
    if len(sys.argv) > 1:
        files = files[:: max(1, len(files) // int(sys.argv[1]))]
    out = {}
    for n, path in enumerate(files, 1):
        body, hands, metric, aspect, fps = follow(path)
        clip = canonical(body, hands, metric, aspect)
        word = app.word(clip, fps, 5) if clip else []
        sentence = app.video(clip, fps) if clip else []
        out[path.stem.removeprefix('pk-hfad-1_')] = dict(
            word=[x['label'] for x in word],
            sentence=[[x['label'], round(float(x['confidence']), 3)] for x in sentence],
        )
        if n % 50 == 0 or n == len(files):
            print(f'{n} of {len(files)} videos', flush=True)
    kind = app.kind
    same = lambda a, b: kind(a) == kind(b)
    exact = {x: [w for w, _ in v['sentence']] == [x] for x, v in out.items()}
    certain = {x: bool(v['sentence']) and all(c >= SHOWN for _, c in v['sentence']) for x, v in out.items()}
    share = lambda values: float(np.mean(list(values)))
    summary = dict(
        videos=len(out),
        first=share(bool(v['word']) and same(v['word'][0], x) for x, v in out.items()),
        five=share(any(same(w, x) for w in v['word']) for x, v in out.items()),
        exactly_this_sign=share(exact.values()),
        shown_and_right=share(exact[x] and certain[x] for x in out),
        shown_but_wrong=share(certain[x] and not exact[x] for x in out),
    )
    print(json.dumps(summary, indent=1))
    if len(sys.argv) == 1:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / 'videos.json').write_text(
            json.dumps(dict(summary=summary, videos=out), ensure_ascii=False), encoding='utf-8'
        )


if __name__ == '__main__':
    low_priority()
    FOUND.mkdir(parents=True, exist_ok=True)
    main()
