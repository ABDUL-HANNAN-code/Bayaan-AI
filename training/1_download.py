"""Step 1: get the sign recordings as hand and body positions.

Source: HFAD, the sign dictionary of the Hamza Foundation Academy for the Deaf, prepared and published by the
sign-language-translator project (CC BY 4.0). Seven people made the 788 signs in front of several cameras. The project
publishes the positions that MediaPipe Holistic found in every picture, so no video has to be downloaded.

One archive is 240 to 700 MB and becomes a file of about 60 MB in data/raw. All 14 archives together are about 7 GB.

usage: python 1_download.py              everything
       python 1_download.py 206_front    only these recordings
       python 1_download.py dict         only the dictionary clips
       python 1_download.py videos       the videos of the dictionary, only for 7_videos.py
"""

import csv
import io
import json
import re
import sys
import time
import urllib.request
import zipfile

import numpy as np

from common import RAW, SIGNERS

BASE = 'https://github.com/sign-language-translator/sign-language-datasets/releases/download/v0.0.4/'
PERSON = BASE + 'pk-hfad-1_person{}_{}.landmarks-mediapipe-v1m2p3-holistic-json.zip'
DICTIONARY = BASE + 'pk-hfad-1.landmarks-mediapipe-{}-csv.zip'
VIDEOS = BASE.replace('v0.0.4', 'v0.0.3') + 'pk-hfad-1.videos-mp4.zip'


def download(url, path):
    """Download a file. An interrupted download goes on where it stopped."""
    part = path.with_suffix('.part')
    for attempt in range(8):
        have = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(url, headers={'Range': f'bytes={have}-', 'User-Agent': 'bayaan-training'})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer, open(part, 'ab' if have else 'wb') as f:
                size = have + int(answer.headers['Content-Length'])
                while block := answer.read(1 << 20):
                    f.write(block)
                    print(f'\r{path.name} {f.tell() / 1e6:.0f} of {size / 1e6:.0f} MB', end='', flush=True)
            print()
            part.replace(path)
            return path
        except OSError as e:
            print(f'\n{e}. Trying again.')
            time.sleep(3 * (attempt + 1))
    raise SystemExit(f'Could not download {url}')


def points(frame, key, n, parts=('x', 'y', 'z')):
    p = frame.get(key) or []
    return [[q[k] for k in parts] for q in p] if len(p) == n else None


def read_person(archive):
    """Archive of one person and one camera -> label, body (33 points), hands (2 x 21), hands in metres, width/height, fps."""
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.endswith('.json'):
                continue
            label = re.sub(r'_person\d+_[a-z-]+\.landmarks.*$', '', name.split('/')[-1]).removeprefix('pk-hfad-1_')
            d = json.loads(z.read(name))
            frames, size = d.get('frames') or [], d['metadata']['size']
            if not frames:
                continue
            n = len(frames)
            body, hands, metric = np.zeros((n, 33, 4)), np.zeros((n, 2, 21, 3)), np.zeros((n, 2, 21, 3))
            for i, f in enumerate(frames):
                p = points(f, 'pose_landmarks', 33, ('x', 'y', 'z', 'visibility'))
                if p:
                    body[i] = p
                for k, side in enumerate(('left_hand', 'right_hand')):
                    for out, kind in ((hands, 'landmarks'), (metric, 'world_landmarks')):
                        p = points(f, f'{side}_{kind}', 21)
                        if p:
                            out[i, k] = p
            seconds = max(1, frames[-1].get('timestamp_ms', 0) - frames[0].get('timestamp_ms', 0)) / 1000
            yield label, body, hands, metric, size['width'] / size['height'], (n - 1) / seconds if n > 1 else 30.0


def read_dictionary(image, world):
    """The clips of the public dictionary: 33 body points and 2 x 21 hand points for every picture."""

    def load(path):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.endswith('.csv'):
                    label = re.sub(r'\.landmarks-mediapipe-(world|image)\.csv$', '', name.split('/')[-1])
                    rows = list(csv.reader(io.TextIOWrapper(z.open(name), 'utf-8')))[1:]
                    yield label.removeprefix('pk-hfad-1_'), np.array(rows, 'f4').reshape(-1, 75, 5)

    metres = dict(load(world))
    for label, a in load(image):
        w = metres.get(label, np.zeros_like(a))
        yield label, a[:, :33, :4], a[:, 33:, :3].reshape(-1, 2, 21, 3), w[:, 33:, :3].reshape(
            -1, 2, 21, 3
        ), 640 / 480, 25.0


def store(name, recordings):
    labels, parts, index, about = [], [], [0], []
    for label, body, hands, metric, aspect, fps in recordings:
        n = len(body)
        parts.append(np.concatenate([a.reshape(n, -1) for a in (body, hands, metric)], 1).astype('f2'))
        labels.append(label)
        index.append(index[-1] + n)
        about.append((aspect, fps))
    np.savez(RAW / f'{name}.npz', data=np.concatenate(parts), index=index, labels=labels, about=np.array(about, 'f4'))
    print(f'{name}: {len(labels)} recordings, {index[-1]} pictures')


def unpack(archive, folder):
    folder.mkdir()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if name.endswith('.mp4'):
                (folder / name.split('/')[-1]).write_bytes(z.read(name))


if __name__ == '__main__':
    RAW.mkdir(parents=True, exist_ok=True)
    everything = [f'{s}_{view}' for view in ('front', 'front-low') for s in SIGNERS] + ['dict']
    for name in sys.argv[1:] or everything:
        if (RAW / f'{name}.npz').exists() or (RAW / name).exists():
            continue
        if name == 'videos':
            files = [download(VIDEOS, RAW / 'videos.zip')]
            unpack(files[0], RAW / 'videos')
        elif name == 'dict':
            files = [download(DICTIONARY.format(k), RAW / f'dict-{k}.zip') for k in ('image', 'world')]
            store(name, read_dictionary(*files))
        else:
            files = [download(PERSON.format(*name.split('_')), RAW / f'{name}.zip')]
            store(name, read_person(files[0]))
        for f in files:  # the archive is not needed any more
            f.unlink()
