"""Step 4: which sign follows which? Learned from written example sentences, no video is needed.

usage: python 4_language_model.py

The score of sign b after sign a says how much more likely than chance b is there, as a logarithm. With a few hundred
sentences most pairs were never seen, so the score has two parts:
  classes   how often the word class of b follows the word class of a (a place before "go", a noun before "want")
  words     how common b is inside its class
Pairs that were seen at least twice, such as "place what" (where), get their own score.

Results
  ../data/language_model.json       for the app: learned from the example sentences and the test sentences
  data/language_model_test.json     for 6_sentences.py: the test sentences are left out
"""

import collections
import json
import math

from common import HERE, ROOT, test_sentences
from backend.language.lexicon import lex

SMALL_WORDS = ('POST', 'SMALL', 'AUX', 'NEG', 'AND')  # in, with, is, not, and ...
FLOOR = -5.0  # small words have places that are almost impossible, for example the start of a sentence
LETTER = -4.5  # a single letter is rarely part of a sentence. Letters come in rows, mostly after "name"
LOW, HIGH = -1.2, 2.2  # no other score is lower or higher
PAIR = 5.0  # best score of a pair
NAME, SPELLING = 3.5, 1.2  # a letter after "name", and a letter after a letter, whichever letters they are


def word_class(label):
    x = lex(label)
    if x.cat == 'N':
        return 'HUMAN' if x.human else 'PLACE' if x.place or x.proper else 'ACTION' if x.lv else 'THING'
    if x.cat in ('LET', 'ULET'):
        return 'LETTER'
    if label in ('desire', 'necessary'):
        return 'WANT'
    if x.cat in ('GEN', 'OWN', 'ERG', 'ASP', 'PERF'):
        return 'SMALL'
    return x.cat


def between(low, x, high):
    return round(max(low, min(high, x)), 2)


def learn(sentences, signs):
    kind = {x: word_class(x) for x in signs}
    size = collections.Counter(kind.values())
    common, follows, before, pairs = (collections.Counter() for _ in range(4))
    for sentence in sentences:
        a = '<s>'
        for b in sentence:
            if b in kind:
                k = a if a == '<s>' else kind.get(a, 'THING')
                common[b] += 1
                follows[k, kind[b]] += 1
                before[k] += 1
                if a != '<s>':
                    pairs[a, b] += 1
            a = b

    words = {}
    in_class = collections.Counter()
    for x in signs:
        in_class[kind[x]] += common[x]
    for x in signs:
        k = kind[x]
        words[x] = between(-0.8, math.log((common[x] + 0.6) / (in_class[k] + 0.6 * size[k]) * size[k]), 2.2)
        if k == 'LETTER':  # the few names in the examples say nothing about other names
            words[x] = 0.0

    total = sum(common.values())
    classes = {}
    for a in ['<s>', *sorted(size)]:
        for b in sorted(size):
            chance = size[b] / len(signs)  # if every sign were equally likely
            usual = sum(n for (_, k), n in follows.items() if k == b) / total
            share = (follows[a, b] + 6 * (0.5 * usual + 0.5 * chance)) / (before[a] + 6)
            low = FLOOR if b in SMALL_WORDS or b == 'LETTER' and a != 'LETTER' else -1.5
            classes[f'{a} {b}'] = between(low, math.log(share / chance), 2.2)
        if a != 'LETTER':
            classes[f'{a} LETTER'] = LETTER
    classes['LETTER LETTER'] = SPELLING

    own = {}
    after = collections.Counter()
    for (a, _), n in pairs.items():
        after[a] += n
    for (a, b), n in pairs.items():
        if n >= 2 and a in kind and (kind[a], kind[b]) != ('LETTER', 'LETTER'):
            usual = classes[f'{kind[a]} {kind[b]}'] + words[b]
            own[f'{a} {b}'] = round(min(PAIR, max(usual, math.log((n + 0.3) / (after[a] + 3) * len(signs)))), 2)
    for x in signs:
        if kind[x] == 'LETTER':
            own[f'name {x}'] = NAME
    floor = {**{k: FLOOR for k in SMALL_WORDS}, 'LETTER': LETTER}
    return dict(classes=classes, class_of=kind, words=words, pairs=own, limit=[LOW, HIGH], floor=floor)


def examples():
    """The example sentences of the language tests, as signs."""
    d = json.loads((ROOT / 'tests' / 'data' / 'language.json').read_text(encoding='utf-8'))
    rows = [signs for signs, _, _ in d['signs_to_text']] + [signs for _, signs in d['text_to_signs']]
    full = lambda x: f'{x}(single-handed-letter)' if len(x) == 1 and x.isalpha() else x
    return {tuple(full(x) for x in row.split() if x != '|' and x[0] != '<') for row in rows}


if __name__ == '__main__':
    signs = sorted(json.loads((ROOT / 'data' / 'catalog.json').read_text(encoding='utf-8')))
    test = {tuple(q) for _, q in test_sentences()}
    known = examples()
    (HERE / 'data').mkdir(exist_ok=True)
    for path, sentences in (
        (ROOT / 'data' / 'language_model.json', known | test),
        (HERE / 'data' / 'language_model_test.json', known - test),
    ):
        model = learn(sorted(sentences), signs)
        path.write_text(json.dumps(model, ensure_ascii=False, indent=0), encoding='utf-8')
        print(f'{path.name}: {len(sentences)} sentences, {len(model["pairs"])} pairs')
