"""Known names inside the search for signs.

People spell a name letter by letter. The letters are small and quick, so some of them are read wrongly. The keyboard of a
phone has the same problem and solves it with a list of words. So does this file: A H N E D can only be AHMED.

The list is kept as a tree of letters: ALI and ALINA share the branch A-L-I. decode.through() walks through this tree next to
its normal readings. A name on the list gets a small bonus for each of its letters. The bonus is small enough that a name
which is not on the list is still read as the hands show it.
"""

import numpy as np

ABC = 'abcdefghijklmnopqrstuvwxyz'
NAME = '<name>'  # the "last sign" of a reading that ends with a known name
LOST = -1e9


class Names:
    def __init__(self, words, sign='{}(single-handed-letter)', short=()):
        """words: {known name in small letters: how much its bonus counts}, the more the more common it is.
        short: all signs that are used for spelling, numbers included
        """
        self.signs = [sign.format(ch) for ch in ABC]
        self.short = {*self.signs, *short}
        letter, parent, ends, place = [0], [0], {}, {}
        for word in sorted(words):
            n = 0
            for i in map(ABC.index, word):
                if (n, i) not in place:
                    place[n, i] = len(letter)
                    letter.append(i)
                    parent.append(n)
                n = place[n, i]
            ends[n] = word
        self.letter, self.parent, self.words = np.array(letter), np.array(parent), list(ends.values())
        self.first = np.array([n for (above, _), n in place.items() if above == 0], int)
        self.ends = np.array(list(ends), int)
        self.bonus = np.array([len(w) * words[w] for w in self.words], float)


class Walk:
    """The best way to every place in the tree, at every cut of one recording.

    before: the walk through the recording before this one, because a name can be spelled with a pause after each letter.
    """

    def __init__(self, names, rec, order, p, number=0, ban=None, before=None):
        self.names, self.cuts, self.p, self.number = names, rec.cuts, p, number
        self.before, self.earlier = before, before.end if before else LOST
        self.letters = rec.letters
        if ban in names.signs:
            keep = np.where(np.arange(26) == names.signs.index(ban), LOST, 0.0)
            self.letters = {q: x + keep for q, x in rec.letters.items()}
        self.order, self.follows = lambda last: p['lm'] * np.array([order(last, s) for s in names.signs]), {}
        table = np.stack([self.after(s) for s in names.signs])
        self.next = table[names.letter[names.parent], names.letter]  # language model inside a name
        self.nothing = np.full(len(names.letter), LOST)
        self.here = [self.nothing]  # at every cut: the ways with at least one letter from this recording
        self.idle = [0.0]  # cost of coming from the start of the recording to a cut without any sign
        self.steps = [[]]  # the pieces that end at a cut: (from which cut, gain per letter or None, cost of a pause)
        self.doors = {}  # where a name can begin: score and words before it, for each first letter
        self.above = {}  # the ways without their last letter, at every cut where a letter begins
        self.start_over()

    @property
    def end(self):
        """The best way to every place after this recording. It may have no letter: somebody only scratched their nose."""
        return np.maximum(self.here[-1], self.earlier + self.idle[-1] - self.p['empty'])

    def after(self, last):
        if last not in self.follows:
            self.follows[last] = self.order(last)
        return self.follows[last]

    def start_over(self):
        self.best, self.waited, self.pieces = self.nothing, LOST, []

    def all(self, i, n):
        """Best score at place n (one or many) and cut number i, whether the letters before came from here or not."""
        here = self.here[i][n]
        return np.maximum(here, self.earlier[n] + self.idle[i]) if self.before else here

    def door(self, i, readings):
        """The best reading after which a name can begin with each letter. A name does not begin inside a spelled word."""
        best, who = np.full(26, LOST), [()] * 26
        for score, last, words, found in readings:
            if last in self.names.short:
                continue
            v = score - (self.p['split'] if found == 1 else 0) + self.after(last)
            for k in np.flatnonzero(v > best):
                best[k], who[k] = v[k], words
        self.doors[i] = best, who
        self.above[i] = self.all(i, self.names.parent) + self.next
        self.above[i][self.names.first] = best[self.names.letter[self.names.first]]

    def piece(self, i, b, weight, rest, readings):
        """One piece from cut number i to frame b: a letter, or a movement that is no sign, which costs `rest`."""
        x = self.letters.get((self.cuts[i], b))
        if x is not None:
            if i not in self.doors:
                self.door(i, readings)
            gain = weight * x - self.p['insert']
            self.best = np.maximum(self.best, self.above[i] + gain[self.names.letter])
            self.pieces.append((i, gain, None))
        self.pause(i, rest)

    def pause(self, i, cost):
        self.waited = max(self.waited, self.idle[i] - cost)
        if self.here[i] is not self.nothing:
            self.best = np.maximum(self.best, self.here[i] - cost)
            self.pieces.append((i, None, cost))

    def close(self):
        """All pieces that end at this cut are known. Returns the best reading in which a name ends here, if there is one."""
        i, best = len(self.here), self.best
        self.here.append(best)
        self.idle.append(self.waited)
        self.steps.append(self.pieces)
        self.start_over()
        if best is self.nothing:
            return None
        score = best[self.names.ends] + self.p['known'] * self.names.bonus
        k = int(score.argmax())
        return (float(score[k]), NAME, (Name(self, k, i),), 2) if score[k] > LOST / 2 else None

    def path(self, n, i=-1, name=''):
        """The words that lead to place n of the tree at cut number i, last one first."""
        if self.here[i][n] < LOST / 2 or i == -1 and self.here[i][n] < self.end[n]:  # no letter from this recording
            yield from self.before.path(n, -1, name)
            return
        i, t = i % len(self.here), self.names
        letter, up = t.letter[n], t.parent[n]
        while True:  # which of the pieces gave the best score?
            j, gain, _ = max(
                self.steps[i],
                key=lambda s: self.here[s[0]][n] - s[2] if s[1] is None else self.above[s[0]][n] + s[1][letter],
            )
            if gain is not None:
                yield self.number, t.signs[letter], self.cuts[j], self.cuts[i], name
                if up == 0:
                    yield from backwards(self.doors[j][1][letter])
                elif self.here[j][up] >= self.all(j, up):
                    yield from self.path(up, j, name)
                else:
                    yield from self.before.path(up, -1, name)
                return
            i = j


class Name:
    """Stands for the words of a reading that ends with a known name. They are only looked up when they are needed."""

    def __init__(self, walk, k, i):
        self.walk, self.k, self.i = walk, k, i

    def path(self):
        return self.walk.path(self.walk.names.ends[self.k], self.i, self.walk.names.words[self.k])


def backwards(words):
    for w in reversed(words):
        if isinstance(w, Name):
            yield from w.path()
        else:
            yield w


class Known:
    """Stands for a walk whose words are finished: a new search carries on from its end."""

    def __init__(self, walk):
        self.end = walk.end

    def path(self, *_):
        return ()
