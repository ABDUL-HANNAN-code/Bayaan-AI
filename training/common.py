"""Shared by the training scripts: where things are, and how a trained network is loaded."""

import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))  # the training uses the same code as the app: backend/engine

RAW = HERE / 'data' / 'raw'  # 1_download.py
CLIPS = HERE / 'data' / 'clips'  # 2_prepare.py
RUNS = HERE / 'runs'  # 3_train.py
SCORES = HERE / 'data' / 'scores'  # large files of 5_words.py and 6_sentences.py
RESULTS = HERE / 'results'  # what steps 5 to 9 found out, small enough to hand in
SENTENCES = HERE / 'sentences.txt'  # the test sentences

PEOPLE = ('205_front', '101_front', '255_front', '151_front', '253_front', '203_front')  # these six made all signs
SIGNERS = ('101', '151', '203', '205', '206', '253', '255')

# The 30 signs that occur most often in the test sentences. The app asks a new user to make each of them once (Practise,
# "Most used") and learns the user's own way of those that it misreads.
SETUP = (
    'me mera tm tmhara that what place in is not desire give jao house work good beautiful today mother brother sister '
    'teacher student doctor(physician) hospital lahore book examination ill anger'
).split()

# Four groups. The people of a group are never shown to the networks that are tested on them.
# The dictionary clips were made by another team, but one of its people looks like signer 205, so both stay together.
FOLDS = {
    'a': ('205_front', '206_front', 'dict'),
    'b': ('101_front', '253_front'),
    'c': ('151_front', '255_front'),
    'd': ('203_front',),
}


def training_sets(fold=None, low_camera=True):
    """Names of the clip files to learn from. fold: leave these people out. None: everybody."""
    out = FOLDS.get(fold, ())
    people = [s for s in SIGNERS if f'{s}_front' not in out]
    views = ('front', 'front-low') if low_camera else ('front',)
    return [f'{s}_{v}' for s in people for v in views] + ([] if 'dict' in out else ['dict'])


def group_of(name):
    """The group whose networks have not seen this person."""
    return next(fold for fold, names in FOLDS.items() if name in names)


def recognizer(fold):
    """The recogniser of the app, with the two networks that have not seen the people of this group."""
    from backend.engine.recognizer import Recognizer

    return Recognizer(networks=[RUNS / f'{fold}1.pt', RUNS / f'{fold}2.pt'], threads=1)


def test_sentences():
    """The test sentences -> [(English text, its signs), ...]"""
    from backend.language.text_to_signs import to_signs

    lines = [line.strip() for line in SENTENCES.read_text(encoding='utf-8').splitlines()]
    return [(line, to_signs(line, 'natural')['signs']) for line in lines if line and line[0] != '#']


def load_clips(name):
    """Clip file -> (label, clip, frames per second, (raise, start, end, lower)) for every recording."""
    z = np.load(CLIPS / f'{name}.npz')
    arrays = {k: z[k].astype('f4') for k in ('pose', 'hand', 'shape', 'seen')}
    index, fps, bounds = z['index'], z['fps'], z['bounds']
    for i, label in enumerate(map(str, z['labels'])):
        yield label, {k: a[index[i] : index[i + 1]] for k, a in arrays.items()}, float(fps[i]), bounds[i]


def low_priority():
    """Training takes hours: let every other program go first."""
    if os.name == 'nt':
        import ctypes

        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)
    else:
        os.nice(19)
