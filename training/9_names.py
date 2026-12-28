"""Step 9: are spelled names read correctly?

usage: python 9_names.py            all six people (about two minutes each), then the mean
       python 9_names.py 101_front  only this person

Each of 30 names is put together from the recordings of the single letters, made by a person the networks have not seen:
  sentence   MY NAME and the letters in one go. Right only if the English sentence is right, for example "My name is Ali."
  letters    only the letters in one go, with the choice "Letters and numbers"
  pauses     the same, but the hands go down after each letter
Each recording is read three times: with the list of known names (see backend/engine/spelling.py), with a list on which just
this name is missing, and without a list.

The bonus for known names was chosen with other names. Result: results/names.json
"""

import json
import sys
from importlib import import_module

import numpy as np

from common import PEOPLE, RESULTS, group_of, load_clips, recognizer
from backend.engine.compose import at_fps
from backend.engine.spelling import ABC, Names
from backend.language.gloss_to_text import translate
from backend.language.lexicon import spelled_words

in_one_go = import_module('6_sentences').in_one_go
NAMES = (
    'umar khan malik butt raza nida areeba hafsa junaid zeeshan adeel faisal salman rizwan saima bushra kiran amna huma '
    'anum yasir nasir qasim talha zara mehwish sidra waseem naveed tahir'
).split()
SIGN = '{}(single-handed-letter)'


def test(person):
    app = recognizer(group_of(person))
    signs = {'mera', 'name', *map(SIGN.format, ABC)}
    clips = {label: at_fps(clip, fps, app.FPS) for label, clip, fps, _ in load_clips(person) if label in signs}
    rng = np.random.default_rng(9)
    listen = lambda signs: app.listen(in_one_go([clips[x] for x in signs], app.FPS, rng), app.FPS)
    spell = lambda name: [SIGN.format(x) for x in name]

    heard = {}
    app.set_mode('everyday')
    for name in NAMES:
        heard['sentence', name] = [listen(['mera', 'name', *spell(name)])]
    app.set_mode('spelling')
    letters = {x: app.listen(clips[x], app.FPS) for x in map(SIGN.format, sorted(set(''.join(NAMES))))}
    for name in NAMES:
        heard['letters', name] = [listen(spell(name))]
        heard['pauses', name] = [letters[x] for x in spell(name)]

    words, out = spelled_words(), {}
    for names, known in (
        ('with the list', lambda name: words),
        ('name not on the list', lambda name: {w: k for w, k in words.items() if w != name}),
        ('without a list', lambda name: {}),
    ):
        right = dict(sentence=0, letters=0, pauses=0)
        for (way, name), recordings in heard.items():
            app.set_mode('everyday' if way == 'sentence' else 'spelling')
            app.names = Names(known(name), short=app.spelling) if known(name) else None
            read = [w['label'] for row in app.read(recordings)[0] for w in row]
            if way == 'sentence':
                right[way] += translate(read)['english'] == f'My name is {name.capitalize()}.'
            else:
                right[way] += read == spell(name)
        out[names] = {way: n / len(NAMES) for way, n in right.items()}
        print(person, names, ', '.join(f'{way} {n} of {len(NAMES)}' for way, n in right.items()), flush=True)
    return out


def main():
    path = RESULTS / 'names.json'
    kept = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    people = kept.get('people', {})
    for person in sys.argv[1:] or PEOPLE:
        people[person] = test(person)
    mean = {
        names: {
            way: float(np.mean([p[names][way] for p in people.values()])) for way in ('sentence', 'letters', 'pauses')
        }
        for names in next(iter(people.values()))
    }
    out = dict(names=len(NAMES), known=len(spelled_words()), mean=mean, people=people)
    path.write_text(json.dumps(out, indent=1), encoding='utf-8')
    for names, d in mean.items():
        print(f'{names:>20}  ' + '  '.join(f'{way} {x:.1%}' for way, x in d.items()))


if __name__ == '__main__':
    main()
