"""Continuous signing -> sign sequence.

1. boundaries()  A sign can start or end where the hands slow down. A regular grid is added so that nothing is missed.
2. listen()      The network names every plausible piece between two boundaries, all in one batch.
3. read()        Dynamic programming (the Viterbi algorithm) finds the best way through the pieces. A small language model
                 of sign order helps to choose between signs that look alike.
4. certainty()   A word is certain when every reading without it is much worse.

The network has an extra "none" class for transitions and half signs, so wrong cuts score badly.
A sentence signed with pauses is a list of recordings. The search runs through all of them, so a later sign can correct
an earlier one.
"""

import numpy as np
import torch

from .features import features, resample
from .landmarks import activity, speed
from .spelling import ABC, LOST, NAME, Known, Walk, backwards

NONE = '<none>'
LETTERS = [f'{x}(single-handed-letter)' for x in ABC]
PERHAPS = np.log(0.01)  # a piece in which no letter is more likely than this is no part of a spelled name
SPELLS = np.log(0.2)  # a recording in which no letter is more likely than this has no spelled name
PARAMS = dict(
    min_len=0.28,  # shortest and longest sign in seconds
    max_len=3.0,
    spell_len=1.7,  # longest letter or number
    topk=5,  # signs considered for each piece
    beam=16,  # readings kept at each moment
    gamma=0.75,  # how the weight of a piece grows with its length
    lm=0.3,  # weight of the language model
    insert=0.5,  # cost of every sign: keeps one sign from being cut into two
    split=0.5,  # extra cost of the second sign in a recording: with pauses, a recording has only one
    none=1.8,  # weight of a movement that is not a sign, and its cost: once and per second
    none_cost=1.4,
    none_long=1.0,  # a long pause must not swallow the sign after it
    skip=2.2,  # cost per second, and once, of ignoring a piece
    skip_cost=0.25,
    empty=5.0,  # cost of reading nothing although the hands were raised
    known=0.65,  # bonus for each letter of a known name: see spelling.py
    moved=0.2,  # the same letter twice: the hand moves at least this much in between (shoulder widths)
)
FIXED = dict(insert=0.0, split=0.0, skip=1e9, empty=0.0)  # signs that are settled cost nothing and cannot be skipped
SETTLED = 0.4  # seconds before the end of a growing recording from which on nothing changes any more
CLOSER = 0.04  # when the person has come this much nearer to the camera, everything is read again
TIPS = [4, 8, 12, 16, 20]
LESS = 0.35  # an example recorded by the user counts this much less than a trained pattern: see training/README.md
CERTAINTY = (0.223, 3.142, -1.834)  # fitted on people the network had not seen: see training/README.md
ALONE = (1.284, 1.173, 1.353)  # the same for a sign on its own: see alone()


class Classifier:
    """Average of one or more trained networks."""

    def __init__(self, nets, labels, temperature=1.0):
        self.nets = [n.eval() for n in nets]
        self.labels = list(labels)
        self.none = self.labels.index(NONE) if NONE in self.labels else None
        self.temperature = temperature
        self.state = object()  # a new one whenever the answers of the classifier can change
        self.personal, self.places, self.known = {}, [], set(self.labels)
        self.tuned = None  # the copy of the upper layers that knows the taught signs: see finetune.py
        self.letters = [self.labels.index(x) for x in LETTERS] if set(LETTERS) <= self.known else []
        self.short = set(LETTERS)  # signs that are used for spelling
        self.prefer({})

    def prefer(self, weight, only=None):
        """weight: {sign: 0..1}. A sign with weight 0.2 needs five times the evidence, one with weight 0 is never chosen.
        only: nothing but these signs can be chosen.

        This gives three ways to read a movement:
        sentence  with these weights. Signs outside `only` still count as what a movement could have been. Without them,
                  a piece that was cut wrongly would have to look like one of the wanted signs
        alone     only the zeros count. A single sign has no sentence around it that speaks for an everyday word
        all       every sign alike
        """
        w = torch.tensor([float(weight.get(label, 1.0)) for label in self.labels])
        never = torch.where(w > 0, 0.0, -1e9)
        self.only = None if only is None else {*only}
        wanted = torch.tensor([only is None or label in self.only or label == NONE for label in self.labels])
        self.bias = dict(
            sentence=w.clamp(min=1e-9).log() + never,
            alone=torch.where(wanted, never, torch.tensor(-1e9)),
            all=torch.zeros_like(w),
        )
        self.state = object()

    def layers(self, clip, pieces):
        """Each piece of the clip as one vector per network, and what the lower layers say about it."""
        x = features(*map(torch.from_numpy, resample(clip, *np.array(pieces, float).T)))
        for n in self.nets:
            y = torch.cat([n.lower(x[i : i + 128]) for i in range(0, len(x), 128)])
            e = torch.cat([n.upper(y[i : i + 128]) for i in range(0, len(x), 128)])
            yield n, torch.nn.functional.normalize(e, dim=1), y

    def embeddings(self, clip, pieces):
        for n, e, _ in self.layers(clip, pieces):
            yield n, e

    def __call__(self, clip, pieces, way='all', seconds=None):
        """Probability of every sign for every piece (start, end) of the clip."""
        return self.ways(clip, pieces, way, seconds=seconds)[0]

    @torch.inference_mode()
    def ways(self, clip, pieces, *ways, seconds=None):
        """The same for several ways to read. The network runs only once. seconds: the length of each movement, to compare it
        with that of the signs the user has taught."""
        total, taught = [0] * len(ways), 0
        for k, (n, e, y) in enumerate(self.layers(clip, pieces)):
            z = n.scale * e @ torch.nn.functional.normalize(n.w, dim=1).T / self.temperature
            for i, way in enumerate(ways):
                total[i] = total[i] + self.with_examples(z + self.bias[way], n, k, e).softmax(1)
            if self.tuned:
                taught = taught + self.tuned(k, y, e) / len(self.nets)
        if self.tuned:
            taught = self.tuned.agreed(taught, seconds)
        return [self.with_taught(t / len(self.nets), taught).numpy() for t in total]

    def with_taught(self, p, taught):
        """The tested networks share what the trained copy leaves over."""
        if self.tuned:
            names = self.names()
            p = torch.cat([p * (1 - taught.sum(1, keepdim=True)), torch.zeros(len(p), len(names) - p.shape[1])], 1)
            for i, name in enumerate(self.tuned.names):
                if name not in self.tuned.off:
                    p[:, names.index(name)] += taught[:, i]
        return p

    def with_examples(self, z, n, k, e):
        """A recorded example counts like a second pattern of its sign, a little less than the trained one."""
        if self.personal:
            for i, examples in zip(self.places, self.personal.values()):
                near = n.scale * ((e @ examples[k].T).amax(1) - LESS) / self.temperature
                z[:, i] = torch.maximum(z[:, i], near)
        return z

    def teach(self, examples):
        """examples: {sign of the dictionary: [one matrix of example vectors per network]}, how the user makes this sign."""
        self.personal = examples
        self.places = [self.labels.index(x) for x in examples]
        self.state = object()

    def tune(self, tuned):
        """tuned: a finetune.Tuned with the signs that the user has trained, or None."""
        self.tuned = tuned
        self.state = object()

    def names(self):
        """All signs that can be the answer: those of the dictionary, then those of the user."""
        t = self.tuned
        return self.labels + [x for x in t.names if x not in self.known and x not in t.off] if t else self.labels

    def longest(self):
        """Limits in seconds of the taught signs and sentences that last longer than any sign of the dictionary."""
        t = self.tuned
        return [(a, b) for a, b, n in zip(t.low, t.high, t.names) if n not in t.off] if t else []

    @torch.inference_mode()
    def embed(self, clip, pieces):
        return torch.cat([e for _, e in self.embeddings(clip, pieces)], 1).numpy() / np.sqrt(len(self.nets))


def boundaries(clip, fps, grid=0.24):
    """Frames at which a sign may start or end, inside the part where a hand is raised."""
    raised = np.flatnonzero(activity(clip, fps)[0])
    if len(raised) < 4:
        return []
    first, last = int(raised[0]), int(raised[-1])
    v = speed(clip, fps)
    slow = [i for i in range(first + 1, last) if v[i] <= v[i - 1] and v[i] < v[i + 1]]
    step, cuts = grid * fps, [first]
    for q in sorted({last, *slow}):
        gap = q - cuts[-1]
        if gap < 0.09 * fps and q != last:  # two slow moments close together: keep the slower one
            if v[q] < v[cuts[-1]] and cuts[-1] != first:
                cuts[-1] = q
            continue
        n = int(gap // step)
        rest = gap - n * step > 0.35 * step
        for j in range(1, n + 1 if rest else n):
            cuts.append(int(round(cuts[-1] + (q - cuts[-1]) / (n - j + (2 if rest else 1)))))
        cuts.append(q)
    return sorted(set(cuts))


class Recording:
    """What the network said about one recording (from raising the hands to lowering them).

    cuts    frames at which a sign may start or end
    pieces  {(start, end): [(sign, log probability), ...]}
    fixed   signs chosen by the user or the AI. The recording is then not searched again.
    letters {(start, end): log probability of A to Z}
    clip    the movement itself
    alone   the same recording, read as if this were the only sign of the sentence
    """

    alone = clip = None

    def __init__(self, cuts=(), pieces=None, fps=20.0, chance=None, fixed=None, letters=None):
        self.cuts, self.pieces, self.fps, self.chance, self.fixed = list(cuts), pieces or {}, fps, chance, fixed
        self.letters = {q: x for q, x in (letters or {}).items() if x.max() > PERHAPS}
        if fixed is not None:
            self.cuts, self.fps = list(range(len(fixed) + 1)), 1.0
            self.pieces = {(i, i + 1): [(sign, 0.0)] for i, sign in enumerate(fixed)}
            self.letters = {
                (i, i + 1): np.where([x == sign for x in LETTERS], 0.0, LOST)
                for i, sign in enumerate(fixed)
                if sign in LETTERS
            }
        self.ending = {}
        for a, b in self.pieces:
            self.ending.setdefault(b, []).append(a)
        self.spells = any(x.max() > SPELLS for x in self.letters.values())


class Readings(list):
    """The best readings [(score, last sign, words)] up to some moment. names: the known names that have begun before it."""

    names = None


def listen(clf, clip, fps, params=None, heard=None):
    """Clip -> Recording.

    heard: the live camera reads a recording again and again while it grows. This dictionary keeps what the network said
    about each piece, so that only the new pieces have to go through the network. Pieces near the end of the clip are
    not kept, because the next pictures can still change them a little.
    """
    p = {**PARAMS, **(params or {})}
    heard = {} if heard is None else heard
    cuts = boundaries(clip, fps)
    if len(cuts) < 2:
        return Recording(fps=fps)
    spans = [
        (a, b) for i, a in enumerate(cuts) for b in cuts[i + 1 :] if p['min_len'] * fps <= b - a <= p['max_len'] * fps
    ]
    spans = spans or [(cuts[0], cuts[-1])]
    # a taught sentence can be longer than any single sign
    limits, size = [(max(low, p['max_len']), high) for low, high in clf.longest() if high > p['max_len']], p['max_len'] * fps
    spans += [
        (a, b)
        for i, a in enumerate(cuts)
        for b in cuts[i + 1 :]
        if b - a > size and any(low * fps < b - a <= high * fps for low, high in limits)
    ]
    names, scale, end = clf.names(), clip.get('scale', 1.0), len(clip['pose']) - 1 - SETTLED * fps
    wanted = np.array([clf.only is None or x in clf.only or x[:3] == 'my:' for x in names])
    longer = wanted & np.array([x not in clf.short for x in names])
    mine = np.array([x[:3] == 'my:' for x in names])
    every = longer.all(), wanted.all()

    def best(r, span):
        """The likely signs of a piece, their probabilities, and the probability of every letter."""
        short, whole = span[1] - span[0] <= p['spell_len'] * fps, span[1] - span[0] > max(size, spans[0][1] - spans[0][0])
        ok = mine if whole else wanted if short else longer
        most = min(len(r) - 1, len(r) - 1 if whole else p['topk'] + 1 if every[short] else 60)
        top = np.argpartition(-r, most)[:most]
        top = [i for i in top[np.argsort(-r[top])] if ok[i] or i == clf.none]
        top = top[: p['topk'] + 1]
        signs = [(names[i], float(np.log(r[i] + 1e-9))) for i in top if i != clf.none][: p['topk']]
        if clf.none is not None and not whole:
            signs.append((NONE, float(np.log(r[clf.none] + 1e-9))))
        letters = np.log(r[clf.letters] + 1e-9) if short and clf.letters else None
        return signs, {names[i]: float(r[i]) for i in top if i != clf.none}, letters

    def usable(span):
        state, size, _ = heard.get(span, (None, 0, None))
        return state is clf.state and abs(size / scale - 1) < CLOSER

    answers = {span: heard[span][2] for span in spans if usable(span)}
    new = [span for span in spans if span not in answers]
    if new:
        seconds = [(b - a) / fps for a, b in new]
        for span, *rows in zip(new, *clf.ways(clip, new, 'sentence', 'alone', seconds=seconds)):
            answers[span] = [best(r, span) for r in rows]
            if span[1] <= end:
                heard[span] = clf.state, scale, answers[span]
    signs, chance, letters = ({q: answers[q][0][k] for q in spans} for k in range(3))
    rec = Recording(cuts, signs, fps, chance, letters={q: x for q, x in letters.items() if x is not None})
    rec.alone = Recording(cuts, {q: answers[q][1][0] for q in spans}, fps, {q: answers[q][1][1] for q in spans})
    rec.clip = rec.alone.clip = clip
    return rec


def through(rec, readings, order, p, number=0, ban=None, names=None):
    """Carries readings on through one recording and returns the best ones.

    A piece can be a sign, a movement between two signs ("none"), or it can be skipped, both at a cost.
    ban: a sign that must not be used here. names: the known names, see spelling.py
    """
    cuts, fps = rec.cuts, rec.fps
    if len(cuts) < 2:
        return readings
    if rec.fixed is not None:
        p = {**p, **FIXED}
    walk = (
        Walk(names, rec, order, p, number, ban, readings.names) if names and (rec.spells or readings.names) else None
    )
    # A reading here: (score, last sign, words, number of signs in this recording, counted up to 2)
    at = {cuts[0]: [(score, last, words, 0) for score, last, words in readings]}
    index, before = {cut: i for i, cut in enumerate(cuts)}, {}

    def ways(a, sign):
        """The best reading that ends at a, with `sign` as its next sign: the first of this recording, or a later one."""
        first = later = None
        for score, last, words, found in at[a]:
            if last == NAME and sign in names.short:  # then it was another name
                continue
            score += p['lm'] * order(last, sign)
            if not found:
                if first is None or score > first[0]:
                    first = score, words, 1
                continue
            if sign == last:  # a sign that is held or repeated is no reason to read it twice
                score -= max(0.0, p['lm'] * order(last, sign))
            score -= p['split'] if found == 1 else 0
            if later is None or score > later[0]:
                later = score, words, 2
        before[a, sign] = found = [x for x in (first, later) if x]
        return found

    for n, b in enumerate(cuts[1:], 1):
        best = {}  # {(last sign, number of signs): (score, last sign, words, number of signs, the new word)}
        for a in rec.ending.get(b, ()):
            seconds = (b - a) / fps
            weight, rest = seconds ** p['gamma'], 1e9
            for sign, chance in rec.pieces[a, b]:
                if sign == NONE:
                    rest = p['none_cost'] + p['none_long'] * seconds - weight * chance * p['none']
                    for score, last, words, found in at[a]:
                        if (last, found) not in best or score - rest > best[last, found][0]:
                            best[last, found] = score - rest, last, words, found, None
                elif sign != ban:
                    gain = weight * chance - p['insert']
                    for score, words, found in before.get((a, sign)) or ways(a, sign):
                        if (sign, found) not in best or score + gain > best[sign, found][0]:
                            best[sign, found] = score + gain, sign, words, found, (number, sign, a, b, '')
            if walk:
                walk.piece(index[a], b, weight, rest, at[a])
        skip = p['skip'] * (b - cuts[n - 1]) / fps + p['skip_cost']
        for score, last, words, found in at[cuts[n - 1]]:
            if (last, found) not in best or score - skip > best[last, found][0]:
                best[last, found] = score - skip, last, words, found, None
        if walk:
            walk.pause(n - 1, skip)
            name = walk.close()
            if name and ((NAME, 2) not in best or name[0] > best[NAME, 2][0]):
                best[NAME, 2] = *name, None
        top = sorted(best.values(), key=lambda x: -x[0])[: p['beam']]
        at[b] = [(score, last, words + (new,) if new else words, found) for score, last, words, found, new in top]
    end = {}
    for score, last, words, found in at[cuts[-1]]:
        score -= 0 if found else p['empty']
        if last not in end or score > end[last][0]:
            end[last] = (score, last, words)
    out = Readings(sorted(end.values(), key=lambda x: -x[0])[: p['beam']])
    out.names = walk if walk and walk.end.max() > LOST / 2 else None
    return out


def certainty(margin, k=CERTAINTY):
    """How likely a word is right, from how much worse the best reading without it is."""
    m = min(max(margin, 0.0), 8.0)
    return float(1 / (1 + np.exp(-(k[0] * m + k[1] * m**0.5 + k[2]))))


def alone(chance, second, k=ALONE):
    """How likely the first guess for a single sign is right, from its probability and that of the next different sign."""
    a, b = np.log(chance + 1e-4), np.log(second + 1e-4)
    return float(1 / (1 + np.exp(-(k[0] * a + k[1] * (a - b) + k[2]))))


def moved(rec, a, b):
    """How far a hand travels between frames a and b: the wrist, or the finger tips as seen from the wrist."""
    far = [0.0]
    for k in (0, 1):
        v = rec.clip['seen'][a : b + 1, k] > 0
        if v.sum() > 1:
            h = rec.clip['hand'][a : b + 1, k][v]
            far += [np.ptp(h[:, 0], 0).max(), np.ptp(h[:, TIPS] - h[:, :1], 0).max()]
    return max(far)


def read(recordings, order, params=None, sure=True, before=None, names=None):
    """Recordings of one sentence -> for each recording the list of its words.

    A word is a dict: label, start, end (frames), chance (what the network alone says), confidence, alternatives, and
    name if it is a letter of a known name.
    order(a, b): language model, how well sign b follows sign a (None = start of the sentence).
    before: readings to carry on from, as returned in the second value. names: known names, see spelling.py
    """
    p = {**PARAMS, **(params or {})}
    first = Readings([(score, last, ()) for score, last, _ in before] if before else [(0.0, None, ())])
    first.names = Known(before.names) if getattr(before, 'names', None) else None
    steps = [first]
    for n, rec in enumerate(recordings):
        steps.append(through(rec, steps[-1], order, p, n, names=names))
    score, words = steps[-1][0][0], [*backwards(steps[-1][0][2])][::-1]
    out = [[] for _ in recordings]
    for n, sign, a, b, name in words:
        if n >= len(recordings) or recordings[n].fixed is not None:
            continue
        rec, last = recordings[n], out[n][-1] if out[n] else None
        chance = rec.chance[a, b]
        if last and last['label'] == sign and not name:  # held or repeated: one word. Only a letter can count twice
            middle = (last['start'] + last['end']) // 2, (a + b) // 2
            if not names or sign not in names.short or moved(rec, *middle) < p['moved']:
                last.update(end=b, chance=max(last['chance'], chance.get(sign, 0.0)))
                continue
        word = dict(label=sign, start=a, end=b, chance=chance.get(sign, 0.0), confidence=chance.get(sign, 0.0))
        if name:
            word['name'] = name
        others = [(s, c) for s, c in chance.items() if s != sign]
        if sure:
            rest = steps[n]
            for m in range(n, len(recordings)):
                rest = through(recordings[m], rest, order, p, m, sign if m == n else None, names)
            word['confidence'] = certainty(score - rest[0][0])
            instead = [w for w in backwards(rest[0][2]) if w[0] == n]
            second = [w[1] for w in instead if min(w[3], b) - max(w[2], a) > 0.5 * (b - a)]
            others.sort(key=lambda x: (x[0] not in second, -x[1]))  # first the sign that would take this place
        word['alternatives'] = others[:4]
        out[n].append(word)
    return out, steps[-1]
