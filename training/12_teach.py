"""Step 12: signs and sentences that a user teaches. How good is the fine-tuning (backend/engine/finetune.py)?

usage: python 12_teach.py past                 writes models/past.npz for the two delivered networks. The app needs this file
       python 12_teach.py sentences            taught sentences of people whom the networks have not seen
       python 12_teach.py words <file> [part]  taught signs, real repeats: the recordings of another project (see 11_evaluate.py)
       python 12_teach.py before <file>        the app itself with the outside recordings, before and after teaching

past       For every sign some old recordings, as they leave the lower layers. While a new sign is learned, they are repeated,
           so that nothing is forgotten. One more for each sign is kept apart for the check at the end of a training.
sentences  Each sentence is put together from the single signs of one person, every time with another tempo, other transitions and
           small changes of the place of the hands. Three of these recordings are taught, eight are the test. Then come movements
           that must not be read as the taught sentence: its single signs, its beginning, its end, the same with one other sign,
           and the signs in wrong order.
words      One person at a webcam made every sign 50 times. The networks never saw these recordings. Three of them are taught,
           20 others are the test. Then come movements that must not be read as a taught sign: the first half of it, signs that
           were not taught, and the dictionary signs of a person whom the networks have not seen.

Every test also reads the same recordings without training, by comparing them with the three recordings (`nearest`). That was
the way of the app before. Results: results/teach_*.json
"""

import json
import sys
import time
from importlib import import_module

import numpy as np
import torch
import torch.nn.functional as F

from common import HERE, RESULTS, ROOT, RUNS, SCORES, SIGNERS, group_of, load_clips, low_priority, training_sets
from backend.engine.compose import at_fps, sentence
from backend.engine.decode import LESS
from backend.engine.features import features, resample
from backend.engine.finetune import FPS, Lesson, Past, Tuned, lower, tensors, train, version
from backend.engine.landmarks import bounds
from backend.engine.recognizer import Recognizer

EACH = 4  # old recordings of every sign
SENTENCES = """me desire tea|mera house beautiful|what tm good|mother house in|today examination|me student|sister ill today|me tm help
teacher good|brother school in|tmhara house what place|father hospital in|me jao|today holiday|book what place|mera mother teacher""".replace('\n', '|')


# ---- the old recordings


def past(networks, names, path, seed=1):
    """names: the recordings from which the networks have learned."""
    rng, app = np.random.default_rng(seed), Recognizer(networks=networks, threads=2)
    place, by_sign = {x: i for i, x in enumerate(app.clf.labels)}, {}
    for name in names:
        for label, clip, fps, _ in load_clips(name):
            if label in place:
                by_sign.setdefault(label, []).append((clip, fps))
    x, y, test = [], [], []
    for label, L in sorted(by_sign.items()):
        for n, i in enumerate(rng.permutation(len(L))[: EACH + 1]):
            clip = at_fps(L[i][0], L[i][1], FPS)
            s, a, b, e = bounds(clip, FPS)
            kept = n == EACH or n == len(L) - 1 and n > 0
            x.append(resample(clip, *((a, b) if n % 2 and not kept else (s, e))))
            y.append(place[label])
            test.append(kept)
            if n < 2:  # and a part of the sign
                size = rng.uniform(0.25, 0.7)
                first = s + rng.uniform(0, 1 - size) * (e - s)
                x.append(resample(clip, first, max(first + 3, first + size * (e - s))))
                y.append(-1)
                test.append(False)
    x, out = features(*tensors(x)), {}
    for k, net in enumerate(app.clf.nets):
        v = lower(net, x).numpy()
        s = np.maximum(np.percentile(np.abs(v), 99.9, axis=(0, 1)), 1e-3) / 127
        out[f'x{k}'], out[f's{k}'] = (v / s).round().clip(-127, 127).astype('i1'), s.astype('f4')
    np.savez_compressed(path, y=np.array(y, 'i2'), test=np.array(test, 'u1'), version=version(app.clf.nets), **out)
    print(f'{len(y)} old recordings, {sum(test)} of them kept for the check, {path.stat().st_size / 1e6:.1f} MB')


def group(fold):
    """The networks of the app that have not seen this group, with the old recordings of the others."""
    networks, path = [RUNS / f'{fold}{n}.pt' for n in (1, 2)], HERE / 'data' / f'past_{fold}.npz'
    if not path.exists():
        past(networks, training_sets(fold, low_camera=False), path)
    app = Recognizer(networks=networks, threads=2)
    return app, Past(path, version(app.clf.nets))


# ---- one test


@torch.inference_mode()
def answers(app, tuned, lessons, clips, name):
    """Recordings -> the answer of the app with the fine-tuning, and by comparing with the taught recordings alone.
    An answer is the number of a taught sign, or -1 - the number of a sign of the dictionary. name: of the file with all numbers."""
    nets, old = app.clf.nets, len(app.clf.labels)
    cut = lambda c: [resample(c, s, e) for s, _, _, e in [bounds(c, FPS)]][0]
    x = features(*tensors([cut(c) for c in clips]))
    seconds = np.array([(e - s) / FPS for s, _, _, e in (bounds(c, FPS) for c in clips)])
    taught = [features(*tensors([v for c, _ in q.clips for s, a, b, e in [bounds(c, FPS)] for v in
              (resample(c, s, e), resample(c, a, b), resample(c, s + 0.5 * (a - s), e - 0.5 * (e - b)))])) for q in lessons]  # fmt: skip
    dictionary = new = near = alone = 0
    for k, n in enumerate(nets):
        y = lower(n, x)
        e = F.normalize(n.upper(y), dim=1)
        z = n.scale * e @ F.normalize(n.w, dim=1).T
        like = torch.stack([n.scale * ((e @ F.normalize(n.embed(t), dim=1).T).amax(1) - LESS) for t in taught], 1)
        near = near + torch.cat([z, like], 1).softmax(1) / 2
        dictionary, new, alone = dictionary + z.softmax(1) / 2, new + tuned(k, y, e) / 2, alone + tuned.trained(k, y) / 2
    SCORES.mkdir(parents=True, exist_ok=True)
    new = tuned.agreed(new, seconds)
    both = torch.cat([dictionary * (1 - new.sum(1, keepdim=True)), new], 1)
    got = [np.where(p >= old, p - old, -1 - p) for p in (both.argmax(1).numpy(), near.argmax(1).numpy())]
    np.savez_compressed(
        SCORES / f'teach_{name}.npz', trained=alone, near=near[:, old:], dictionary=dictionary.half(),
        seconds=seconds, low=tuned.low, high=tuned.high, answer=got[0],
    )  # fmt: skip
    return got


def share(x):
    return round(float(np.mean(x)), 4) if len(x) else None


def sentences():
    out, started = {}, time.time()
    for who in ('203_front', '255_front', '101_front', '253_front') if len(sys.argv) < 3 else sys.argv[2:]:
        app, old = group(group_of(who))
        rng, seconds = np.random.default_rng(3), []
        signs = {label: (clip, limits, fps) for label, clip, fps, limits in load_clips(who)}
        chosen = [q for q in (t.split() for t in SENTENCES.split('|')) if all(x in signs for x in q)]
        made = lambda q: another_try([signs[x] for x in q], rng)
        any_sign = sorted(signs)
        for half, part in enumerate((chosen[:8], chosen[8:])):  # eight sentences are taught together
            lessons = [Lesson('my:' + ' '.join(q), 'sentence', [(made(q), FPS) for _ in range(3)]) for q in part]
            t = time.time()
            tuned = Tuned(app.clf.nets, train(app.clf.nets, old, lessons))
            seconds.append(time.time() - t)
            tests = [('found', n, made(q)) for n, q in enumerate(part) for _ in range(8)]
            for n, q in enumerate(part):
                tests += [('single', n, made([x])) for x in q]
                if len(q) > 2:
                    tests += [(kind, n, made(some)) for kind, some in (('begin', q[:-1]), ('end', q[1:])) for _ in range(2)]
                tests += [('other', n, made([*q[:j], str(rng.choice(any_sign)), *q[j + 1 :]])) for j in range(len(q)) for _ in range(2)]
                tests += [('order', n, made(q[::-1])) for _ in range(2)]
            old_ones = [(label, at_fps(c, f, FPS)) for label, (c, _, f) in signs.items() if label not in app.skip]
            got = answers(app, tuned, lessons, [c for _, _, c in tests] + [c for _, c in old_ones], f'{who}_{half}')
            (SCORES / f'teach_{who}_{half}.json').write_text(json.dumps([[kind, n] for kind, n, _ in tests] + [['old', x] for x in right_of(old_ones, app)]))
            right = right_of(old_ones, app)
            for way, g in zip(('trained', 'nearest'), got):
                v = out.setdefault(way, {}).setdefault(who, {})
                for (kind, n, _), a in zip(tests, g):
                    v.setdefault(kind, []).append(bool(a == n if kind == 'found' else a >= 0))
                v.setdefault('old_right', []).extend((g[len(tests) :] == right).tolist())
                v.setdefault('old_lost', []).extend((g[len(tests) :] >= 0).tolist())
        print(f'{who}: one training took {np.mean(seconds):.0f} s, {time.time() - started:.0f} s so far', flush=True)
    write('sentences' + '_'.join(['', *sys.argv[2:]]), out)


def right_of(old_ones, app):
    return [-1 - app.clf.labels.index(label) for label, _ in old_ones]


def another_try(items, rng):
    """The same signs, made again by the same person."""
    again = []
    for clip, limits, fps in items:
        k = rng.uniform(0.8, 1.25)
        new = at_fps(clip, fps, fps * k)
        again.append((new, [v * len(new['pose']) / len(clip['pose']) for v in limits], fps))
    clip = at_fps(sentence(again, rng, fps=30.0, hold=(0, 0.25))[0], 30.0, FPS)
    size, move = 1 + rng.normal(0, 0.03, 2), rng.normal(0, 0.04, (1, 2, 1, 2))
    drift = np.cumsum(rng.normal(0, 0.008, (len(clip['pose']), 2, 1, 2)), 0)
    move = move + drift - drift.mean(0)
    clip = {k: v.copy() for k, v in clip.items()}
    clip['hand'] = ((clip['hand'] * size + move) * (clip['seen'][..., None, None] > 0)).astype('f4')
    clip['pose'] = (clip['pose'] * size).astype('f4')
    clip['pose'][:, 11:13] += move[:, :, 0].astype('f4')
    return clip


def words():
    """Part of the signs, to run several at the same time: 0 to 5."""
    z, parts = np.load(sys.argv[2]), [int(x) for x in sys.argv[3:]] or range(6)
    arrays, index = {k: z[k].astype('f4') for k in ('pose', 'hand', 'shape', 'seen')}, z['index']
    clips = {}
    for i, label in enumerate(map(str, z['labels'])):
        if len(clips.setdefault(label, [])) < 23:
            clip = {k: a[index[i] : index[i + 1]] for k, a in arrays.items()}
            clips[label].append(at_fps(clip, float(z['fps'][i]), FPS))
    app, old = group('d')
    labels, out = sorted(clips), {}
    old_ones = [(label, at_fps(c, f, FPS)) for label, c, f, _ in load_clips('203_front') if label not in app.skip]
    for part in parts:
        mine = labels[part::6]
        lessons = [Lesson('my:' + x, 'word', [(c, FPS) for c in clips[x][:3]]) for x in mine]
        tuned = Tuned(app.clf.nets, train(app.clf.nets, old, lessons))
        tests = [(n, c) for n, x in enumerate(mine) for c in clips[x][3:]]
        half = [(n, half_of(c)) for n, x in enumerate(mine) if lessons[n].whole for c in clips[x][3:9]]
        others = [(label, c) for label in labels if label not in mine for c in clips[label][3:5]]
        rows = [('found', *q) for q in tests] + [('half', *q) for q in half] + [('unknown', 0, c) for _, c in others]
        rows += [('old', x, c) for x, (_, c) in zip(right_of(old_ones, app), old_ones)]
        got = answers(app, tuned, lessons, [c for *_, c in rows], f'words_{part}')
        (SCORES / f'teach_words_{part}.json').write_text(json.dumps([q[:2] for q in rows]))
        for way, g in zip(('trained', 'nearest'), got):
            v = out.setdefault(way, {}).setdefault(str(part), {})
            v['found'] = [bool(a == n) for (n, _), a in zip(tests, g)]
            v['other taught'] = [bool(a >= 0 and a != n) for (n, _), a in zip(tests, g)]
            pick = lambda kind: [(n, int(a)) for (x, n, _), a in zip(rows, g) if x == kind]
            v['half'] = [a == n for n, a in pick('half')]
            v['unknown'] = [a >= 0 for _, a in pick('unknown')]
            v['old_right'], v['old_lost'] = [a == n for n, a in pick('old')], [a >= 0 for _, a in pick('old')]
        print(part, {w: {k: share(v) for k, v in q[str(part)].items()} for w, q in out.items()}, flush=True)
    write('words' + ''.join(map(str, parts)) if len(parts) < 6 else 'words', out)


def before():
    """What teaching does for a person whose signs the app does not know: the signs of the outside recordings that our
    dictionary has too, read by the app itself, before and after three recordings of each were taught."""
    outside, z = import_module('11_evaluate'), np.load(sys.argv[2])
    arrays, index = {k: z[k].astype('f4') for k in ('pose', 'hand', 'shape', 'seen')}, z['index']
    app = Recognizer(threads=2)
    old, out = Past(ROOT / 'models' / 'past.npz', version(app.clf.nets)), {}
    for title in sys.argv[3:] or ('words', 'urdu_letters'):
        ours, clips, each = dict(words=outside.WORDS, urdu_letters=outside.URDU_LETTERS)[title], {}, {}
        for i, label in enumerate(map(str, z['labels'])):
            if label in ours and len(clips.setdefault(label, [])) < 23:
                clip = {k: a[index[i] : index[i + 1]] for k, a in arrays.items()}
                clips[label].append(at_fps(clip, float(z['fps'][i]), FPS))

        def right(label):
            """Share of the 20 recordings that were not taught, for which the first guess is the right sign."""
            first = [(app.word(c, FPS, 1) or [dict(label='')])[0]['label'] for c in clips[label][3:]]
            return [x == 'my:' + label or outside.SAME.get(x, x) in ours[label].split() for x in first]

        for some in (sorted(clips)[::2], sorted(clips)[1::2]):
            app.clf.tune(None)
            first = {label: right(label) for label in some}
            lessons = [Lesson('my:' + x, 'word', [(c, FPS) for c in clips[x][:3]]) for x in some]
            app.clf.tune(Tuned(app.clf.nets, train(app.clf.nets, old, lessons)))
            for label in some:
                each[label] = dict(before=share(first[label]), after=share(right(label)), n=len(first[label]))
                print(label, each[label], flush=True)
        mean = lambda k: round(sum(v[k] * v['n'] for v in each.values()) / sum(v['n'] for v in each.values()), 4)
        out = dict(recordings=sum(v['n'] for v in each.values()), before=mean('before'), after=mean('after'), each=each)
        (RESULTS / f'teach_before_{title}.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
        print(title, {k: v for k, v in out.items() if k != 'each'})


def half_of(clip):
    s, _, _, e = bounds(clip, FPS)
    return {k: v[: max(6, int((s + e) / 2))] for k, v in clip.items()}


def write(name, out):
    RESULTS.mkdir(exist_ok=True)
    table = {
        way: {
            **{who: {k: [share(v), len(v)] for k, v in q.items()} for who, q in people.items()},
            'all': {k: [share([x for q in people.values() for x in q.get(k, [])]), sum(len(q.get(k, [])) for q in people.values())]
                    for k in dict.fromkeys(k for q in people.values() for k in q)},
        }
        for way, people in out.items()
    }  # fmt: skip
    (RESULTS / f'teach_{name}.json').write_text(json.dumps(table, indent=1), encoding='utf-8')
    for way, q in table.items():
        print(way, q['all'])


if __name__ == '__main__':
    low_priority()
    job = sys.argv[1] if len(sys.argv) > 1 else ''
    if job == 'past':
        names = [ROOT / 'models' / f for f in json.loads((ROOT / 'models' / 'recognizer.json').read_text())['networks']]
        past(names, [f'{s}_front' for s in SIGNERS] + ['dict'], ROOT / 'models' / 'past.npz')
    elif job in ('sentences', 'words', 'before'):
        {'sentences': sentences, 'words': words, 'before': before}[job]()
    else:
        raise SystemExit(__doc__)
