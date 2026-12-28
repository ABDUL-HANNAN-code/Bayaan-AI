"""Step 5: how well are single signs of unknown people read, and which signs can be relied on?

usage: python 5_words.py            read all recordings (about 10 minutes), then make the lists
       python 5_words.py lists      only make the lists again

For every group of people there are two networks that were trained without them (3_train.py). They read every recording
of these people through the code of the app, with the whole dictionary open.

Results
  data/scores/words_*.npz     probability of every sign for every recording
  results/words.json          right and wrong answers of each sign, and the signs that can be relied on
  ../data/vocabulary.json     everyday signs, signs for spelling and for the set-up, signs that look the same
"""

import json
import sys

import numpy as np

from common import CLIPS, FOLDS, RESULTS, ROOT, SCORES, SETUP, load_clips, recognizer, test_sentences
from choose import RELIABLE, SAME, everyday, honest, leads, load, mixed_up, not_related, relied_on
from backend.engine.compose import at_fps
from backend.engine.decode import ALONE
from backend.language.lexicon import lex

SHOWN = 0.7  # the app shows a word without a question from this certainty on


def measure():
    """Reads every recording of the people who were left out."""
    SCORES.mkdir(parents=True, exist_ok=True)
    for fold, names in FOLDS.items():
        app = recognizer(fold)
        low = [f'{name}-low' for name in names if (CLIPS / f'{name}-low.npz').exists()]  # filmed from below
        for name in [*names, *low]:
            labels, chances = [], []
            for label, clip, fps, _ in load_clips(name):
                if label in app.skip:
                    continue
                p, _ = app.chances(at_fps(clip, fps, app.FPS), app.FPS, 'all')
                labels.append(label)
                chances.append(np.zeros(len(app.clf.labels)) if p is None else p)
            chances = np.array(chances, 'f2')
            np.savez(SCORES / f'words_{name}.npz', p=chances, labels=np.array(labels), names=np.array(app.clf.labels))
            right = np.array([app.clf.labels.index(x) for x in labels])
            rank = (chances > chances[np.arange(len(right)), right][:, None]).sum(1)
            print(
                f'{name}: {len(labels)} signs, first guess {np.mean(rank < 1):.1%}, five {np.mean(rank < 5):.1%}',
                flush=True,
            )


def certainty(sets):
    """When is the first guess for a single sign right? Fitted on its probability and on the lead over the next sign.

    The app uses the values as ALONE in backend/engine/decode.py. They are tried on each set after fitting the others.
    """
    x, y = {}, {}
    for name, (labels, p, columns) in sets.items():
        kinds = np.array([SAME.get(c, c) for c in columns])
        first = p.argmax(1)
        second = np.array([row[kinds != kinds[i]].max() for i, row in zip(first, p)])
        a, b = np.log(p.max(1) + 1e-4), np.log(second + 1e-4)
        x[name] = np.stack([a, a - b, np.ones(len(a))], 1)
        y[name] = np.array([kinds[i] == SAME.get(label, label) for i, label in zip(first, labels)], float)

    def fit(names):
        a, right, k = np.concatenate([x[s] for s in names]), np.concatenate([y[s] for s in names]), np.zeros(3)
        for _ in range(40):  # Newton's method
            c = 1 / (1 + np.exp(-a @ k))
            k -= np.linalg.solve((a * (c * (1 - c))[:, None]).T @ a + 0.1 * np.eye(3), a.T @ (c - right) + 0.1 * k)
        return k

    shown = []
    for s in sets:
        sure = 1 / (1 + np.exp(-x[s] @ fit(not_related(s, sets)))) >= SHOWN
        shown.append([np.mean(sure & (y[s] > 0)), np.mean(sure & (y[s] == 0))])
    print('certainty of a single sign:', fit(list(sets)).round(3), 'in use:', ALONE)
    print('  shown without a question: right {:.1%}, wrong {:.1%}'.format(*np.mean(shown, 0)))


def filmed_from_below():
    """{set: [share of right first guesses, number of signs]} for the second camera, which looks up from below."""
    out = {}
    for path in SCORES.glob('words_*-low.npz'):
        z = np.load(path)
        kinds = [SAME.get(x, x) for x in map(str, z['names'])]
        right = [kinds[i] == SAME.get(x, x) for x, i in zip(map(str, z['labels']), z['p'].argmax(1))]
        out[path.stem.removeprefix('words_')] = [float(np.mean(right)), len(right)]
    return out


def lists():
    sets = load()
    lead = leads(sets)
    signs = sorted(sets['dict'][0])
    needed = {x for _, q in test_sentences() for x in q if x in signs}
    kinds = {x: lex(x).cat for x in signs}
    spelling = [x for x in signs if kinds[x] == 'NUM' or kinds[x] == 'LET' and 'single' in x]
    common = everyday(sets, list(sets), needed)
    certainty(sets)
    out = dict(everyday=sorted(common), spelling=spelling, setup=SETUP, same_sign=SAME)
    path = ROOT / 'data' / 'vocabulary.json'
    path.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')
    print(f'{len(common)} everyday signs, {len(spelling)} for spelling')
    print('mistaken for each other most often:', '; '.join(f'{a} and {b} {n}' for (a, b), n in mixed_up(sets)[:12]))

    words, first, five = {}, {}, {}
    for name, (labels, p, columns) in sets.items():
        right = np.array([columns.index(x) for x in labels])
        rank = (p > p[np.arange(len(right)), right][:, None]).sum(1)
        first[name], five[name] = float(np.mean(rank < 1)), float(np.mean(rank < 5))
        for label, row in zip(labels, p):
            w = words.setdefault(label, dict(n=0, ok=0, mixed=[]))
            w['n'] += 1
            if lead[label][name] > 0:
                w['ok'] += 1
            else:
                w['mixed'].append(columns[int(row.argmax())])
    report = dict(words=words, first=first, five=five, low_camera=filmed_from_below(), lists={})
    for title, least in (('every sign', None), ('reliable', RELIABLE), ('best', 3)):
        chosen = signs if least is None else relied_on(lead, list(sets), least)
        test = (
            {s: [v[s] > 0 for v in lead.values() if s in v] for s in sets}
            if least is None
            else honest(lead, sets, least)
        )
        share = {s: float(np.mean(v)) for s, v in test.items()}
        every = [x for v in test.values() for x in v]
        report['lists'][title] = dict(
            signs=chosen, people=share, mean=float(np.mean(list(share.values()))), tests=len(every)
        )
        print(
            f'{title}: {len(chosen)} signs. Chosen without a person, they were right for that person in '
            f'{np.mean(list(share.values())):.1%} on average, worst {min(share.values()):.1%}, {len(every)} tests'
        )
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / 'words.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    if 'lists' not in sys.argv:
        measure()
    lists()
