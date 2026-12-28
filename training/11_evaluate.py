"""Step 11: the evaluation of the models. One network against two, with and without the language model, confusion matrix,
precision, recall, F1, and a test on recordings from another project.

usage: python 11_evaluate.py models [group ...]       single signs, each network alone and both together (10 minutes)
       python 11_evaluate.py sentences [person ...]   sentences with one network, with two, and without the language model
       python 11_evaluate.py independent <file>       the two delivered networks on webcam recordings of other people
       python 11_evaluate.py control                  the same loss of detail on our own recordings
       python 11_evaluate.py tables                   makes the tables in results/evaluation from what was measured

As in steps 5 and 6, nobody is read by a network that has seen them. The networks a1 to d2 are used for that. The delivered
networks f1 and f2 have learned from all seven people, so they are tested on recordings of another project only.

Results
  data/scores/models_*.npz, variants_*.json, independent.npz    every single answer
  results/evaluation/                                           the tables that the report shows
"""

import collections
import csv
import json
import sys

import numpy as np
import torch

from choose import SAME, everyday, load, not_related
from common import FOLDS, HERE, PEOPLE, RESULTS, RUNS, SCORES, group_of, load_clips, recognizer, test_sentences
from backend.engine import decode
from backend.engine.compose import at_fps
from backend.engine.landmarks import activity, bounds, canonical
from backend.engine.recognizer import Bigram, Recognizer

OUT = RESULTS / 'evaluation'
VARIANTS = ('network 1', 'network 2', 'both')

# The signs of the outside recordings that our dictionary has too: {their name: our names}. Decided by the meaning of the
# words alone. Letters of the Urdu alphabet and of the English one with the same
# sound share their hand shape in part of the cases only, so they are counted apart from the words.
WORDS = {
    'APPLE': 'apple', 'Allah': 'allah', 'Allama Iqbal': 'allama-iqbal', 'Aj': 'today', 'Ap': 'tm aap',
    'Bemar': 'ill unwell patient(sick)', 'Duck': 'duck', 'Guava': 'guava', 'Hain': 'are', 'Jao': 'jao', 'Kab': 'when',
    'Dur hai': 'far', 'Kesay': 'kesy', 'Muhammad Ali Jinnah': 'quaid-e-azam', 'Pigeon': 'pigeon', 'Pineapple': 'pineapple', 'Watermelon': 'watermelon',
    'owl': 'owl', 'parrot': 'parrot',
}  # fmt: skip
URDU_LETTERS = {
    'Chay': 'chey', 'He': 'gol-heh do-chashmi-heh', 'Jeem': 'jeem', 'Khay': 'khhey', 'Noon': 'noon noon-guna',
    'Sheen': 'sheen', 'Tay': 'tey', 'Toain': 'toey', 'Zal': 'zaal', 'Zoain': 'zoein', 'Zuaad': 'zuaad', 'rray': 'rrey',
    'suaad': 'suaad',
}  # fmt: skip


def answers(app, clip, fps):
    """Recognizer.chances(), for network 1 alone, network 2 alone and both -> three rows of probabilities"""
    n = len(app.clf.labels)
    if clip is None or activity(clip, fps)[0].sum() < max(3, 0.2 * fps):
        return np.zeros((3, n))
    silent = [i for i, name in enumerate(app.clf.names()) if name == decode.NONE or name in app.skip]
    best = [None] * 3
    for _, c in app.sides(clip, fps):
        s, a, b, e = bounds(c, fps)
        pieces = [(s, e), (s + 0.35 * (a - s), e - 0.35 * (e - b)), (a, b)]
        pieces = [q for q in pieces if q[1] - q[0] >= 3] or [(s, e)]
        with torch.inference_mode():
            each = [
                (net.scale * v @ torch.nn.functional.normalize(net.w, dim=1).T / app.clf.temperature).softmax(1)
                for net, v in app.clf.embeddings(c, pieces)
            ]
        rows = [x.mean(0).numpy() for x in (*each, sum(each) / len(each))]
        for k, p in enumerate(rows):
            p[silent] = 0
            if best[k] is None or p.max() > best[k].max() - 0.3:  # the same rule as in the app
                best[k] = p
    return np.stack(best)


def models(groups):
    for fold in groups or FOLDS:
        app = recognizer(fold)
        for name in FOLDS[fold]:
            labels, rows = [], []
            for label, clip, fps, _ in load_clips(name):
                if label not in app.skip:
                    labels.append(label)
                    rows.append(answers(app, at_fps(clip, fps, app.FPS), app.FPS))
            p = np.array(rows, 'f2')
            np.savez(SCORES / f'models_{name}.npz', p=p, labels=np.array(labels), names=np.array(app.clf.labels))
            right = np.array([app.clf.labels.index(x) for x in labels])
            print(name, len(labels), dict(zip(VARIANTS, (p.argmax(2) == right[:, None]).mean(0).round(4))), flush=True)


# ---- sentences


def distance(a, b):
    """Edit distance: how many signs have to be added, removed or exchanged to turn a into b."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        before, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (x != y))
    return row[-1]


def sentences(people):
    """The test of step 6 for four versions of the reader. Every version gets exactly the same recordings."""
    six = __import__('6_sentences')
    decode.certainty = float
    decode.SETTLED = -1.0  # keep what the network said about every piece: the versions with and without the language
    tests, sets = test_sentences(), load()  # model then share it, which halves the time
    needed = {x for _, q in tests for x in q}
    for name in people or [*PEOPLE, 'dict']:
        fold, out = group_of(name), {}
        clips = {
            label: at_fps(clip, fps, Recognizer.FPS) for label, clip, fps, _ in load_clips(name) if label in needed
        }
        rng, joined = np.random.default_rng(7), {}
        for text, signs in tests:
            if 1 < len(signs) < 8 and all(x in clips for x in signs):
                joined[text] = six.in_one_go([clips[x] for x in signs], Recognizer.FPS, rng)
        for title, networks in (
            ('both', (1, 2)),
            ('network 1', (1,)),
            ('network 2', (2,)),
        ):
            app = Recognizer(networks=[RUNS / f'{fold}{k}.pt' for k in networks], threads=1)
            app.everyday = everyday(sets, not_related(name, sets), needed)
            app.set_mode('everyday')
            memory = collections.defaultdict(dict)
            for lm in (True, False) if title == 'both' else (True,):
                app.lm = Bigram(HERE / 'data' / 'language_model_test.json') if lm else lambda a, b: 0.0
                heard = {x: app.listen(c, app.FPS, heard=memory[x]) for x, c in clips.items()}
                rows = []
                for text, signs in tests:
                    if any(x not in clips for x in signs):
                        continue
                    words = app.read([heard[x] for x in signs])[0]
                    got = six.labels(words)
                    row = dict(text=text, signs=len(signs), right=six.answer(got) == six.answer([[x] for x in signs]))
                    kinds = lambda q: [app.kind(x) for x in q]
                    row['wrong'] = distance(kinds(sum(got, [])), kinds(signs))
                    row['words'] = [
                        [len(part) == 1 and app.kind(w['label']) == app.kind(sign), round(w['confidence'], 3)]
                        for part, sign in zip(words, signs)
                        for w in part
                    ]
                    row['read'] = [len(part) for part in words]
                    if text in joined:
                        words = app.read([app.listen(joined[text], app.FPS, heard=memory[text])])[0][0]
                        got = six.labels([words])
                        row['joined'] = six.answer(got) == six.answer([signs])
                        row['joined_wrong'] = distance(kinds(got[0]), kinds(signs))
                    rows.append(row)
                key = title if lm else 'both, no language model'
                out[key] = rows
                share = lambda k: np.mean([r[k] for r in rows if k in r])
                print(
                    f'{name} {key}: {len(rows)} sentences, with pauses {share("right"):.1%}, without {share("joined"):.1%}',
                    flush=True,
                )
        (SCORES / f'variants_{name}.json').write_text(json.dumps(out), encoding='utf-8')


# ---- recordings of another project


def independent(path):
    """The delivered networks f1 and f2 on the webcam recordings of the dataset "Pakistan Sign Language (PSL) Gesture
    Dataset" (Bakhtyar12, Hugging Face, MIT licence), brought into our form. They were never used to train or to choose."""
    app, z = Recognizer(threads=2), np.load(path)
    index, fps = z['index'], z['fps']
    arrays = {k: z[k].astype('f4') for k in ('pose', 'hand', 'shape', 'seen')}
    theirs = {**WORDS, **URDU_LETTERS}
    labels, rows = [], []
    for i, label in enumerate(map(str, z['labels'])):
        if label in theirs:
            clip = {k: a[index[i] : index[i + 1]] for k, a in arrays.items()}
            labels.append(label)
            rows.append(answers(app, at_fps(clip, float(fps[i]), app.FPS), app.FPS))
    np.savez(SCORES / 'independent.npz', p=np.array(rows, 'f2'), labels=np.array(labels), names=np.array(app.clf.labels))
    print(len(labels), 'recordings read')


def control(name='253_front'):
    """Is a bad result on the outside recordings the fault of our conversion? They come without metric hand positions, with
    15 pictures per second and two seconds long. Here the recordings of one of our own test people are cut down to exactly
    that, and read by networks that have not seen this person."""
    prepare = __import__('2_prepare')
    app, rows, labels = recognizer(group_of(name)), [], []
    for label, body, hands, metric, aspect, fps in prepare.recordings(name):
        whole = canonical(body, hands, metric, aspect)
        if whole is None or label in app.skip:
            continue
        middle = sum(bounds(whole, fps)[1:3]) / 2
        at = np.arange(max(0, middle - fps), min(len(body) - 1, middle + fps), fps / 15).round().astype(int)
        less = canonical(body[at], hands[at], np.zeros_like(metric[at]), aspect)
        rows.append(np.stack([answers(app, at_fps(c, f, app.FPS), app.FPS)[2] for c, f in ((whole, fps), (less, 15.0))]))
        labels.append(label)
    p, columns = np.array(rows), app.clf.labels
    right = np.array([columns.index(x) for x in labels])
    letters = np.isin(labels, sum((v.split() for v in URDU_LETTERS.values()), []))
    first = p.argmax(2) == right[:, None]
    five = (p > np.take_along_axis(p, right[:, None, None], 2)).sum(2) < 5
    out = {
        title: dict(tests=int(some.sum()), whole=float(first[some, 0].mean()), cut_down=float(first[some, 1].mean()),
                    whole_five=float(five[some, 0].mean()), cut_down_five=float(five[some, 1].mean()))
        for title, some in (('all signs', letters | True), ('urdu letters', letters))
    }  # fmt: skip
    (SCORES / 'control.json').write_text(json.dumps(out), encoding='utf-8')
    print(out)


# ---- tables


def scores(right, guess, classes):
    """Precision, recall and F1 of every class, from the right answers and the guesses (numbers of classes)."""
    hit = np.bincount(right[right == guess], minlength=classes).astype(float)
    given, asked = np.bincount(guess, minlength=classes), np.bincount(right, minlength=classes)
    precision = np.divide(hit, given, out=np.zeros(classes), where=given > 0)
    recall = np.divide(hit, asked, out=np.zeros(classes), where=asked > 0)
    both = precision + recall
    f1 = np.divide(2 * precision * recall, both, out=np.zeros(classes), where=both > 0)
    return precision, recall, f1, asked


def table(name, head, rows):
    with open(OUT / name, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows([head, *rows])


def summary(right, guess, five, classes):
    precision, recall, f1, asked = scores(right, guess, classes)
    used = asked > 0
    share = asked / asked.sum()
    return dict(
        tests=len(right),
        accuracy=float((right == guess).mean()),
        among_five=float(five.mean()),
        precision=float(precision[used].mean()),
        recall=float(recall[used].mean()),
        f1=float(f1[used].mean()),
        precision_weighted=float(precision @ share),
        recall_weighted=float(recall @ share),
        f1_weighted=float(f1 @ share),
    )


def chance_of_luck(a, b):
    """McNemar's exact test: how likely is a difference like this if both versions were equally good?"""
    from math import comb

    n, k = int((a != b).sum()), int(min((a & ~b).sum(), (b & ~a).sum()))
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n) if n else 1.0


def tables():
    OUT.mkdir(parents=True, exist_ok=True)
    report, right, rows, who, signs = {}, [], [], [], None
    for names in FOLDS.values():
        for name in names:
            z = np.load(SCORES / f'models_{name}.npz')
            columns = list(map(str, z['names']))
            signs = signs or sorted(x for x in columns if x != decode.NONE)
            place = [columns.index(x) for x in signs if x in columns]  # the groups number the signs in their own way
            full = np.zeros((len(z['labels']), 3, len(signs)), 'f4')
            full[:, :, [i for i, x in enumerate(signs) if x in columns]] = z['p'][:, :, place]
            rows.append(full)
            right += [signs.index(x) for x in map(str, z['labels'])]
            who += [name] * len(z['labels'])
    p, right, who, n = np.concatenate(rows), np.array(right), np.array(who), len(signs)
    guess = p.argmax(2)
    five = (p > np.take_along_axis(p, right[:, None, None], 2)).sum(2) < 5
    report['single_signs'] = {v: summary(right, guess[:, k], five[:, k], n) for k, v in enumerate(VARIANTS)}
    report['by_person'] = {
        name: {v: float((guess[who == name, k] == right[who == name]).mean()) for k, v in enumerate(VARIANTS)}
        for name in dict.fromkeys(who)
    }
    a, b = guess[:, 0] == right, guess[:, 1] == right
    c = guess[:, 2] == right
    report['together'] = dict(
        both_right=float((a & b).mean()), only_first=float((a & ~b).mean()), only_second=float((b & ~a).mean()),
        none=float((~a & ~b).mean()), luck_against_1=chance_of_luck(c, a), luck_against_2=chance_of_luck(c, b),
    )  # fmt: skip
    best = guess[:, 2]
    precision, recall, f1, asked = scores(right, best, n)
    table(
        'per_sign.csv',
        ['sign', 'recordings', 'precision', 'recall', 'f1', 'mistaken for'],
        [
            [signs[i], asked[i], *(round(float(v[i]), 4) for v in (precision, recall, f1)),
             '; '.join(signs[g] for g in best[(right == i) & (best != i)])]
            for i in range(n)
        ],
    )  # fmt: skip
    matrix = np.zeros((n, n), int)
    np.add.at(matrix, (right, best), 1)
    assert matrix.sum() == len(right) and matrix.trace() == c.sum()
    table('confusion_matrix.csv', ['right sign \\ answer', *signs], [[signs[i], *matrix[i]] for i in range(n)])
    table(
        'answers.csv',
        ['person', 'right sign', 'answer', 'probability', 'network 1', 'network 2'],
        [[w.replace('_front', ''), signs[r], signs[g[2]], round(float(q[2].max()), 4), signs[g[0]], signs[g[1]]]
         for w, r, g, q in zip(who, right, guess, p)],
    )  # fmt: skip
    report['f1_of_signs'] = {t: int(((f1 >= low) & (f1 < high)).sum())
                             for t, low, high in (('1.0', 1, 2), ('0.9 to 1.0', 0.9, 1), ('0.8 to 0.9', 0.8, 0.9),
                                                  ('0.7 to 0.8', 0.7, 0.8), ('below 0.7', -1, 0.7))}  # fmt: skip

    everything = {}
    for name in [*PEOPLE, 'dict']:
        path = SCORES / f'variants_{name}.json'
        if path.exists():
            everything[name] = json.loads(path.read_text(encoding='utf-8'))
    if everything:
        report['sentences'] = compare(everything)
        report['certainty'] = certain([x for n, d in everything.items() if n != 'dict' for x in d['both']])

    path = SCORES / 'independent.npz'
    if path.exists():
        report['independent'] = outside(np.load(path))
        if (SCORES / 'control.json').exists():
            report['independent']['control'] = json.loads((SCORES / 'control.json').read_text(encoding='utf-8'))
    (OUT / 'summary.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print(json.dumps(report, indent=1))


def compare(everything):
    out = {}
    for version in next(iter(everything.values())):
        people = {}
        for name, d in everything.items():
            r = d[version]
            j = [x for x in r if 'joined' in x]
            people[name] = dict(
                with_pauses=float(np.mean([x['right'] for x in r])),
                without_pauses=float(np.mean([x['joined'] for x in j])),
                sign_errors=sum(x['wrong'] for x in r) / sum(x['signs'] for x in r),
                sign_errors_without_pauses=sum(x['joined_wrong'] for x in j) / sum(x['signs'] for x in j),
                tests=[len(r), len(j)],
            )
        six = [v for k, v in people.items() if k != 'dict']
        mean = {k: float(np.mean([v[k] for v in six])) for k in six[0] if k != 'tests'}
        out[version] = dict(mean=mean, tests=[sum(v['tests'][i] for v in six) for i in (0, 1)], people=people)
    get = lambda v, k: np.array([x[k] for n, d in everything.items() if n != 'dict' for x in d[v] if k in x])
    for version in out:
        for key in ('right', 'joined'):
            out[version]['luck_' + key] = chance_of_luck(get('both', key), get(version, key))
    rows = [[v, *(round(d['mean'][k], 4) for k in d['mean']), *d['tests']] for v, d in out.items()]
    table('sentences.csv', ['version', *next(iter(out.values()))['mean'], 'tests with', 'tests without'], rows)
    return out


def certain(sentences):
    """How often a word was right when the app was sure (70% and more), not sure (50% to 70%) or did not show it."""
    words = [(ok, decode.certainty(margin)) for x in sentences for ok, margin in x['words']]
    out = {}
    for title, low, high in (('70% and more', 0.7, 2), ('50% to 70%', 0.5, 0.7), ('below 50%', -1, 0.5)):
        some = [ok for ok, c in words if low <= c < high]
        out[title] = dict(words=len(some), right=float(np.mean(some)))
    return out


def outside(z):
    names, labels, out, rows = list(map(str, z['names'])), z['labels'], {}, []
    kinds = np.array([SAME.get(x, x) for x in names])
    for title, group in (('words', WORDS), ('urdu_letters', URDU_LETTERS)):
        at = np.flatnonzero(np.isin(labels, list(group)))
        p, first, five = z['p'][at].astype('f4'), [], []
        for row, label in zip(p, labels[at]):
            wanted = np.isin(kinds, group[label].split())
            order = np.argsort(-row, axis=1)
            first.append(wanted[order[:, 0]])
            five.append(wanted[order[:, :5]].any(1))
        first, five = np.array(first), np.array(five)
        each = {}
        for label in group:
            i = labels[at] == label
            if i.any():
                each[label] = dict(n=int(i.sum()), first=float(first[i, 2].mean()), five=float(five[i, 2].mean()))
                answer = collections.Counter(names[k] for k in p[i, 2].argmax(1)).most_common(1)[0]
                rows.append([title, label, group[label], int(i.sum()), round(each[label]['first'], 4),
                             round(each[label]['five'], 4), answer[0], answer[1]])  # fmt: skip
        out[title] = dict(
            recordings=len(at), signs=len(each),
            first={v: float(first[:, k].mean()) for k, v in enumerate(VARIANTS)},
            five={v: float(five[:, k].mean()) for k, v in enumerate(VARIANTS)},
            mean_of_signs=float(np.mean([v['first'] for v in each.values()])),
            mean_of_signs_five=float(np.mean([v['five'] for v in each.values()])), each=each,
        )  # fmt: skip
    head = ['kind', 'their name', 'our signs', 'recordings', 'first guess', 'among five', 'most frequent answer', 'times']
    table('independent.csv', head, rows)
    return out


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('models', 'sentences', 'independent', 'control', 'tables'):
        sys.exit(__doc__)
    job, rest = sys.argv[1], sys.argv[2:]
    if job in ('models', 'sentences'):
        dict(models=models, sentences=sentences)[job](rest)
    elif job == 'independent':
        independent(rest[0])
    else:
        dict(control=control, tables=tables)[job]()
