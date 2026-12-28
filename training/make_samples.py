"""Makes the sample videos in the folder samples/ out of the videos of the dictionary.

usage: python make_samples.py <path of ffmpeg.exe> [part of a name]

A sentence is staged: the videos of its signs follow each other, and the hands go down in between. The samples show what
the app can do and give something to try without a camera. They do not measure accuracy, because the delivered networks
have also learned from the dictionary. For accuracy see steps 5 to 9, where every person was unknown to the networks.

Every video is then read by the app in the same way as an uploaded one, and only correct ones get into data/samples.json.
First: python 1_download.py videos
"""

import json
import re
import subprocess
import sys

import cv2
import numpy as np

from common import RAW, ROOT
from backend.language.gloss_to_text import translate
from backend.language.text_to_signs import to_signs

WORDS = (
    'mother school tea hospital book peacock giraffe elephant lahore faisal-mosque police-officer camera'
).split()
SENTENCES = """
What is your name?
How are you?
I am a student.
I am going to school.
I want tea.
Do you want milk?
Where is the hospital?
Where are you going?
My brother is ill.
My mother is a teacher.
Lahore is a beautiful city.
The exam is easy.
Tomorrow is a holiday.
Do not worry.
I am not angry.
""".strip().splitlines()
FPS = 25
HOLD, FADE = 5, 8  # pictures that stand still between two signs, and pictures in which one video fades into the next


def frames(sign):
    video, out = cv2.VideoCapture(str(RAW / 'videos' / f'pk-hfad-1_{sign}.mp4')), []
    while True:
        ok, picture = video.read()
        if not ok:
            break
        out.append(picture)
    if not out:
        raise SystemExit(f'There is no video of "{sign}". Run 1_download.py videos first.')
    return out


def join(signs):
    out = []
    for sign in signs:
        f = frames(sign)
        if out:
            a, b = out[-1], f[0]
            out += [a] * HOLD
            out += [cv2.addWeighted(a, 1 - t, b, t, 0) for t in np.linspace(0, 1, FADE + 2)[1:-1]]
            out += [b] * HOLD
        out += f
    return out


def write(ffmpeg, path, pictures):
    h, w = pictures[0].shape[:2]
    source = f'-f rawvideo -pix_fmt bgr24 -s {w}x{h} -r {FPS} -i -'.split()
    target = '-an -c:v libx264 -preset slow -crf 24 -pix_fmt yuv420p -movflags +faststart'.split()
    run = subprocess.Popen([ffmpeg, '-y', '-loglevel', 'error', *source, *target, str(path)], stdin=subprocess.PIPE)
    for p in pictures:
        run.stdin.write(p.tobytes())
    run.stdin.close()
    if run.wait():
        raise SystemExit('ffmpeg failed')


def main(ffmpeg, only=''):
    from backend.engine.landmarks import canonical
    from backend.engine.recognizer import Recognizer
    from backend.engine.tracker import track_video
    from backend.live import render

    folder, listing = ROOT / 'samples', ROOT / 'data' / 'samples.json'
    folder.mkdir(exist_ok=True)
    app, out = Recognizer(), []
    for kind, text, signs in [('word', x, [x]) for x in WORDS] + [
        ('sentence', x, to_signs(x, 'natural')['signs']) for x in SENTENCES
    ]:
        name = f'{kind}-{re.sub("[^a-z]+", "-", text.lower()).strip("-")}.mp4'
        if only not in name:
            continue
        write(ffmpeg, folder / name, join(signs))
        body, hands, metric, aspect, fps, _ = track_video(str(folder / name))
        clip = canonical(body, hands, metric, aspect)
        words = app.word(clip, fps, 1) if kind == 'word' else app.video(clip, fps)
        read = render(words)
        goal = translate([x for i, s in enumerate(signs) for x in (['|'] if i else []) + [s]])
        right = (read['english'], read['urdu']) == (goal['english'], goal['urdu'])
        size = (folder / name).stat().st_size / 1e6
        print(
            f'{"right" if right else "WRONG":6} {size:.1f} MB {name}: {read["english"]} | {" ".join(signs)}',
            flush=True,
        )
        if right:
            out.append(
                dict(
                    file=name,
                    kind=kind,
                    english=goal['english'],
                    urdu=goal['urdu'],
                    signs=signs,
                    reads=read['english'],
                )
            )
        else:
            (folder / name).unlink()
    if not only:
        listing.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(*sys.argv[1:3])
