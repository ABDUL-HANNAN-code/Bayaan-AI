"""Step 6: are whole sentences read correctly?

usage: python 6_sentences.py                    six people and the dictionary clips (about 10 minutes each), then the lists
       python 6_sentences.py 101_front          only this person
       python 6_sentences.py --quick            leave out the slow tests (without pauses, after the set-up)
       python 6_sentences.py lists              only make the lists again

Every sentence of sentences.txt is put together from the recordings of one person the networks have not seen:
  with pauses      sign after sign, the hands go down for a moment in between
  without pauses   the hands go straight from one sign to the next
  after the set-up with pauses again, after the person has made 30 common signs once and the app has learned the ones it
                   misread. This second attempt is imitated, see another_attempt()
The app reads it, and it counts as right only if the English and the Urdu sentence are exactly those of the right signs.
The language model was made without these sentences, and the everyday signs were chosen without this person.

Results
  data/scores/sentences_*.json   every sentence and every single sign of one person
  results/sentences.json         summary, and the sentences that can be relied on: at once, and after the set-up
"""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

from choose import CAP, RELIABLE, everyday, leads, load, not_related
from common import HERE, PEOPLE, RESULTS, SCORES, SETUP, group_of, load_clips, recognizer, test_sentences
from samples import another_camera
from backend.engine import decode
from backend.engine.compose import at_fps, bridge, cut
from backend.engine.landmarks import bounds
from backend.engine.own import UserSigns
from backend.engine.recognizer import Bigram
from backend.language.gloss_to_text import translate

SHOWN = 0.7  # the app shows a word without a question mark from this certainty on
certainty = decode.certainty


def in_one_go(clips, fps, rng):
    """Several signs without a pause: from the end of one sign the hands move straight to the start of the next."""
    parts = []
    for i, clip in enumerate(clips):
        last = len(clip['pose']) - 1
        _, start, end, _ = (int(round(v)) for v in bounds(clip, fps))
        start = max(0, min(start, last - 3))
        end = max(start + 2, min(end, last))
        part = cut(clip, 0 if i == 0 else start, last if i == len(clips) - 1 else end)
        if parts:
            parts.append(bridge(parts[-1], part, int(rng.uniform(0.18, 0.34) * fps) + 1))
        parts.append(part)
    return {k: np.concatenate([p[k] for p in parts]) for k in ('pose', 'hand', 'shape', 'seen')}


def another_attempt(clip, fps, rng):
    """The same sign made once more. There is only one recording of each sign by each person, so a second one has to be
    imitated: other speed, other camera position and distance, other places of the hands. Six rounds of it make the
    attempt as different (0.89) as two real recordings of the same movement by one person are (0.90, measured on pairs of
    signs that look the same, as the cosine between the vectors of the network)."""
    for _ in range(6):
        clip = at_fps(clip, fps, fps * rng.uniform(0.8, 1.25))
        seen = clip['seen'][..., None, None] > 0
        pose, hand, shape, _ = (
            x[0].numpy()
            for x in another_camera(
                *(
                    torch.from_numpy(np.ascontiguousarray(clip[k])).float()[None]
                    for k in ('pose', 'hand', 'shape', 'seen')
                )
            )
        )
        clip = {**clip, 'pose': pose, 'hand': hand * seen, 'shape': shape * seen}
    return clip


def set_up(app, clips, rng):
    """What the page "Practise, most used" does: every sign that is misread is stored as the user's own way."""
    learned = {}
    for sign in SETUP:
        if sign in clips:
            attempt = another_attempt(clips[sign], app.FPS, rng)
            read = app.word(attempt, app.FPS, 1, equal=True)
            if not read or app.kind(read[0]['label']) != app.kind(sign):
                learned[sign] = attempt
    for sign, attempt in learned.items():
        app.user.add(sign, attempt, app.FPS)
    return list(learned)


def answer(parts):
    """The signs of each recording -> the English and the Urdu sentence. '|' marks where the hands went down."""
    signs = [x for i, part in enumerate(parts) for x in (['|'] if i else []) + part]
    t = translate(signs) if any(parts) else dict(english='', urdu='')
    return t['english'], t['urdu']


def labels(words):
    return [[w['label'] for w in part] for part in words]


def read_sentences(name, quick=False):
    decode.certainty = float  # keep the margin itself: the certainty is worked out below
    sentences, sets = test_sentences(), load()
    needed = {x for _, q in sentences for x in q}
    app = recognizer(group_of(name))
    app.lm = Bigram(HERE / 'data' / 'language_model_test.json')
    app.everyday = everyday(sets, not_related(name, sets), needed)
    app.set_mode('everyday')

    clips = {}
    for label, clip, fps, _ in load_clips(name):
        if label not in app.skip and (label in needed or not quick):
            clips[label] = at_fps(clip, fps, app.FPS)
    heard = {label: app.listen(clip, app.FPS) for label, clip in clips.items()}
    rng = np.random.default_rng(7)
    torch.manual_seed(7)
    out = dict(person=name, everyday=sorted(app.everyday), sentences=[], signs=[])
    for label, recording in heard.items():
        words = app.read([recording])[0][0]
        right = len(words) == 1 and app.kind(words[0]['label']) == app.kind(label)
        out['signs'].append([label, right, min((w['confidence'] for w in words), default=0.0)])
    for text, signs in sentences:
        if any(x not in clips for x in signs):
            continue
        words, _ = app.read([heard[x] for x in signs])
        got = answer(labels(words))
        row = dict(
            text=text,
            signs=signs,
            right=got == answer([[x] for x in signs]),
            read=got[0],
            words=[
                [len(part) == 1 and w['label'] == sign, w['confidence']]
                for part, sign in zip(words, signs)
                for w in part
            ],
        )
        if not quick and 1 < len(signs) < 8:
            clip = in_one_go([clips[x] for x in signs], app.FPS, rng)
            words = app.read([app.listen(clip, app.FPS)])[0][0]
            row['joined'] = answer(labels([words])) == answer([signs])
            row['joined_margin'] = min((w['confidence'] for w in words), default=0.0)
        out['sentences'].append(row)
    if not quick:
        with tempfile.TemporaryDirectory() as folder:
            app.user = UserSigns(app, Path(folder) / 'my_signs.json')
            out['learned'] = set_up(app, clips, rng)
            heard = {x: app.listen(clips[x], app.FPS) for x in needed if x in clips}
            for row in out['sentences']:
                words, _ = app.read([heard[x] for x in row['signs']])
                row['after_setup'] = answer(labels(words)) == answer([[x] for x in row['signs']])
    (SCORES / f'sentences_{name}.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    share = lambda key: np.mean([r[key] for r in out['sentences'] if key in r] or [np.nan])
    print(
        f'{name}: {len(out["sentences"])} sentences, right with pauses {share("right"):.1%}, without pauses '
        f'{share("joined"):.1%}, after the set-up {share("after_setup"):.1%} (learned: {" ".join(out.get("learned", []))}), '
        f'single signs {np.mean([r for _, r, _ in out["signs"]]):.1%}',
        flush=True,
    )


# ---- the lists


def fit(margin, right):
    """Certainty of a word from its margin (how much worse the best reading without the word is): logistic regression,
    solved with Newton's method."""
    m = np.clip(margin, 0, 8)
    x = np.stack([m, np.sqrt(m), np.ones(len(m))], 1)
    k = np.zeros(3)
    for _ in range(40):
        p = 1 / (1 + np.exp(-x @ k))
        k -= np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + 0.1 * np.eye(3), x.T @ (p - right) + 0.1 * k)
    return k


def lists():
    data, listed = {}, {text for text, _ in test_sentences()}
    for name in PEOPLE:
        path = SCORES / f'sentences_{name}.json'
        if path.exists():
            data[name] = json.loads(path.read_text(encoding='utf-8'))
            data[name]['sentences'] = [r for r in data[name]['sentences'] if r['text'] in listed]
    people = list(data)
    texts = [r['text'] for r in data[people[0]]['sentences']]
    signs = [r['signs'] for r in data[people[0]]['sentences']]
    assert all([r['text'] for r in d['sentences']] == texts for d in data.values())
    table = lambda key: np.array([[r.get(key, False) for r in data[s]['sentences']] for s in people])
    right, after = table('right'), table('after_setup')
    words = {s: np.array([w for r in data[s]['sentences'] for w in r['words']], float) for s in people}

    print('\nCertainty of a word')
    everybody = np.concatenate(list(words.values()))
    k = fit(everybody[:, 1], everybody[:, 0])
    print('  fitted on all people:', k.round(3), 'in use:', decode.CERTAINTY)
    shown = []
    for s in people:  # fitted on the others, tried on this person
        others = np.concatenate([words[o] for o in people if o != s])
        c = np.array([certainty(m, fit(others[:, 1], others[:, 0])) for m in words[s][:, 1]])
        shown.append([np.mean(c >= SHOWN), words[s][c >= SHOWN, 0].mean()])
    print('  words shown without a question mark {:.1%}, of these right {:.1%}'.format(*np.mean(shown, 0)))

    least = np.array(
        [[min([certainty(m) for _, m in r['words']], default=0) for r in data[s]['sentences']] for s in people]
    )
    report = dict(people={}, sentences=[])
    print('\nSentences')
    for i, s in enumerate(people):
        joined = [r['joined'] for r in data[s]['sentences'] if 'joined' in r]
        report['people'][s] = d = dict(
            with_pauses=float(right[i].mean()),
            shown_and_right=float(np.mean(right[i] & (least[i] >= SHOWN))),
            shown_but_wrong=float(np.mean(~right[i] & (least[i] >= SHOWN))),
            without_pauses=float(np.mean(joined)) if joined else None,
            after_setup=float(after[i].mean()) if 'learned' in data[s] else None,
            learned=data[s].get('learned'),
        )
        print(
            f'  {s}: right with pauses {d["with_pauses"]:.1%}, and shown without a question mark {d["shown_and_right"]:.1%}, '
            f'wrong but shown {d["shown_but_wrong"]:.1%}'
            + (f', without pauses {d["without_pauses"]:.1%}' if joined else '')
            + (f', after the set-up {d["after_setup"]:.1%}' if d['learned'] is not None else '')
        )
    print(f'  mean {right.mean():.1%}, after the set-up {after.mean():.1%}')
    report['without_pauses_tests'] = sum('joined' in r for d in data.values() for r in d['sentences'])

    sets = load()
    lead = leads(sets)

    def weakest(names, learned=()):
        """For every sentence: the lead of its weakest sign, measured on these sets of recordings. Learned signs are safe."""
        mean = lambda v: np.mean(v) if v else 0
        used = {x for q in signs for x in q}
        strength = {
            x: CAP if x in learned else mean([min(lead[x][s], CAP) for s in names if s in lead[x]]) for x in used
        }
        return np.array([min(strength[x] for x in q) for q in signs])

    def relied_on(right, least, learned=()):
        """Sentences that were right for all people and have only signs with a good lead over the second guess.
        To test this rule, the list is made on five people and tried on the sixth. This is repeated for everybody."""
        share, tests = [], 0
        for i, s in enumerate(people):
            others = [j for j in range(len(people)) if j != i]
            chosen = right[others].all(0) & (weakest(not_related(s, sets), learned) > least)
            share.append(float(right[i][chosen].mean()))
            tests += int(chosen.sum())
        chosen = right.all(0) & (weakest(list(sets), learned) > least)
        return chosen, dict(count=int(chosen.sum()), tests=tests, mean=float(np.mean(share)), worst=float(min(share)))

    print('\nSentences that can be relied on, chosen on five people and tried on the sixth')
    lists = {}
    for title, result, learned in (('reliable', right, ()), ('reliable_after_setup', after, SETUP)):
        for least_lead in (-9, 2, RELIABLE, 3):
            chosen, d = relied_on(result, least_lead, learned)
            print(
                f'  {title}, lead {least_lead:<3}: {d["count"]:3d} sentences, right for the sixth person: '
                f'mean {d["mean"]:.1%}, worst {d["worst"]:.1%}, {d["tests"]} tests'
            )
            if least_lead == RELIABLE:
                lists[title], report[title] = chosen, d

    clips = SCORES / 'sentences_dict.json'
    if clips.exists():  # several people, so not part of any mean above
        rows = [r for r in json.loads(clips.read_text(encoding='utf-8'))['sentences'] if r['text'] in listed]
        found = {
            name: [r[key] for r in rows if key in r]
            for name, key in (('with_pauses', 'right'), ('without_pauses', 'joined'), ('after_setup', 'after_setup'))
        }
        report['dictionary_clips'] = {name: float(np.mean(v)) if v else None for name, v in found.items()}
        print('\nDictionary clips (several people, not in the mean):', report['dictionary_clips'])
    for j, (text, q) in enumerate(zip(texts, signs)):
        rows = {s: data[s]['sentences'][j] for s in people}
        report['sentences'].append(
            dict(
                text=text,
                signs=q,
                **{title: bool(chosen[j]) for title, chosen in lists.items()},
                right={s: r['right'] for s, r in rows.items()},
                after_setup={s: r.get('after_setup') for s, r in rows.items()},
                without_pauses={s: r.get('joined') for s, r in rows.items()},
            )
        )
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / 'sentences.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
    for title, chosen in lists.items():
        print(f'\n{title}: ' + ' '.join(t for t, c in zip(texts, chosen) if c))


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if a not in ('--quick', 'lists')]
    if 'lists' not in sys.argv:
        for name in names or [*PEOPLE, 'dict']:
            read_sentences(name, '--quick' in sys.argv)
    if not names:
        lists()
