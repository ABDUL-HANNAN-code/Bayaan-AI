"""Which signs can be relied on? Used by 5_words.py and 6_sentences.py.

Every choice is tested honestly: the list is chosen without one person and tried on exactly that person.
"""

import collections

import numpy as np

from common import FOLDS, SCORES

CAP = 6  # a lead of e^6 = 400 times is as good as any
RELIABLE = 2.4  # from this average lead on, a sign is called reliable: chosen so that such signs are right in 95%

# The two signs of these pairs are made with the same movement, as the videos of the dictionary show. No camera can tell
# them apart, only the rest of the sentence. So either answer counts as right.
SAME_MOVEMENT = (('9', 'q(single-handed-letter)'), ('fasting', 'hot'), ('f(double-handed-letter)', 'february'))
SAME = {x: pair[0] for pair in SAME_MOVEMENT for x in pair}


def load():
    """{set: (labels, probabilities, names of the columns)}"""
    out = {}
    for names in FOLDS.values():
        for name in names:
            z = np.load(SCORES / f'words_{name}.npz')
            out[name] = list(map(str, z['labels'])), z['p'].astype('f4'), list(map(str, z['names']))
    return out


def mixed_up(sets):
    """The pairs of signs that are mistaken for each other most often: [((sign, sign), how often), ...]"""
    count = collections.Counter()
    for labels, p, names in sets.values():
        for label, guess in zip(labels, p.argmax(1)):
            if names[guess] != label:
                count[tuple(sorted((label, names[guess])))] += 1
    return count.most_common()


def leads(sets):
    """{sign: {set: how far the sign is ahead of the best other sign, as a logarithm. Below 0: a wrong answer}}"""
    out = collections.defaultdict(dict)
    for name, (labels, p, names) in sets.items():
        kinds = np.array([SAME.get(x, x) for x in names])
        for label, row in zip(labels, p):
            mine = kinds == SAME.get(label, label)
            out[label][name] = float(np.log(row[mine].max() + 1e-6) - np.log(row[~mine].max() + 1e-6))
    return out


def relied_on(lead, sets, least):
    """Signs that were right for all these sets of recordings, with a good lead on average."""
    out = []
    for label, d in lead.items():
        v = [d[s] for s in sets if s in d]
        if v and min(v) > 0 and np.mean(np.minimum(v, CAP)) > least:
            out.append(label)
    return sorted(out)


def not_related(name, sets):
    """The other sets. One person of the dictionary clips looks like signer 205, so these two never judge each other."""
    return [s for s in sets if s != name and {s, name} != {'205_front', 'dict'}]


def honest(lead, sets, least):
    """Chooses the list without one person and tests it on that person. Repeated for everybody."""
    out = {}
    for name in sets:
        chosen = relied_on(lead, not_related(name, sets), least)
        out[name] = [lead[x][name] > 0 for x in chosen if name in lead[x]]
    return out


def everyday(sets, names, needed, margin=0.5, danger=0.35):
    """The signs the app prefers inside a sentence: the words that sentences need and every sign that is easy to tell
    apart, but no sign that is easily mistaken for one of the needed words. names: the sets that may be looked at."""
    good, bad = set(sets[names[0]][0]), set()
    for s in names:
        labels, p, columns = sets[s]
        place = {x: i for i, x in enumerate(columns)}
        for label, row in zip(labels, p):
            own, others = row[place[label]], row.copy()
            others[place[label]] = 0
            if others.max() >= own * np.exp(-margin):
                good.discard(label)
            if label in needed:
                bad |= {columns[j] for j in np.flatnonzero((others > danger * own) & (others > 0.12))} - needed
            elif others.max() > own and columns[int(others.argmax())] in needed:
                bad.add(label)
    return (good | needed) - bad
