"""The search that turns network output into a sentence, with small made-up examples."""

import math
import unittest

import numpy as np

from backend.engine.decode import LETTERS, NONE, Recording, certainty, read
from backend.engine.spelling import ABC, Names


def recording(**chance):
    """One recording of a second that is a single piece. chance: probability of every sign."""
    rest = max(1e-6, 1 - sum(chance.values()))
    piece = [(k, math.log(v)) for k, v in chance.items()] + [(NONE, math.log(rest))]
    return Recording([0, 20], {(0, 20): piece}, 20.0, {(0, 20): chance})


def labels(parts, order=lambda a, b: 0.0):
    return [[w['label'] for w in p] for p in read(parts, order)[0]]


class Reader(unittest.TestCase):
    def test_the_likeliest_sign_wins(self):
        self.assertEqual(labels([recording(tea=0.6, milk=0.3)]), [['tea']])

    def test_word_order_decides_between_similar_signs(self):
        order = lambda a, b: 5.0 if (a, b) == ('me', 'want') else 0.0
        self.assertEqual(labels([recording(me=0.9), recording(wall=0.5, want=0.4)], order), [['me'], ['want']])

    def test_a_later_sign_corrects_an_earlier_one(self):
        order = lambda a, b: 6.0 if (a, b) == ('tea', 'drink') else 0.0
        first = recording(tree=0.5, tea=0.4)
        self.assertEqual(labels([first], order), [['tree']])
        self.assertEqual(labels([first, recording(drink=0.9)], order), [['tea'], ['drink']])

    def test_a_movement_that_is_no_sign_is_left_out(self):
        self.assertEqual(labels([recording(tea=0.9), recording(tree=0.001)]), [['tea'], []])

    def test_what_the_user_settled_stays(self):
        order = lambda a, b: 6.0 if (a, b) == ('tea', 'drink') else 0.0
        self.assertEqual(labels([Recording(fixed=['tree']), recording(drink=0.9)], order), [[], ['drink']])

    def test_certainty(self):
        clear, unclear = (
            read([recording(**c)], lambda a, b: 0.0)[0][0][0] for c in (dict(a=0.95, b=0.01), dict(a=0.4, b=0.38))
        )
        self.assertGreater(clear['confidence'], 0.9)
        self.assertLess(unclear['confidence'], 0.6)
        self.assertLess(certainty(0.1), certainty(1.0))


def spelled(*letters, travel=0.0):
    """One recording of spelled letters, a second each. letters: probabilities of each letter. travel: how far the hand moves"""
    pieces, chance, logs = {}, {}, {}
    for i, one in enumerate(letters):
        at = i * 20, i * 20 + 20
        chance[at] = {LETTERS[ABC.index(k)]: v for k, v in one.items()}
        pieces[at] = [(k, math.log(v)) for k, v in chance[at].items()] + [(NONE, math.log(0.001))]
        logs[at] = np.log([one.get(k, 0.0) + 1e-9 for k in ABC])
    rec = Recording(range(0, len(letters) * 20 + 1, 20), pieces, 20.0, chance, letters=logs)
    way = np.linspace(0, travel * len(letters), len(letters) * 20 + 1)
    rec.clip = dict(hand=np.zeros((len(way), 2, 21, 2)) + way[:, None, None, None], seen=np.ones((len(way), 2)))
    return rec


class SpelledNames(unittest.TestCase):
    names = Names(dict(ahmed=1, ali=1, abbas=1))
    unclear = dict(a=0.9), dict(h=0.9), dict(n=0.5, m=0.3), dict(e=0.9), dict(d=0.9)  # the hand shows A H N E D

    def spell(self, *recordings, names=None):
        rows = read(recordings, lambda a, b: 0.0, names=names or self.names)[0]
        return ''.join(w['label'][0] for row in rows for w in row), {w.get('name') for row in rows for w in row}

    def test_a_known_name_corrects_an_unclear_letter(self):
        self.assertEqual(self.spell(spelled(*self.unclear)), ('ahmed', {'ahmed'}))
        self.assertEqual(self.spell(*map(spelled, self.unclear)), ('ahmed', {'ahmed'}))  # a pause after each letter
        self.assertEqual(self.spell(spelled(*self.unclear), names=Names(dict(ali=1)))[0], 'ahned')

    def test_another_name_stays_as_it_was_signed(self):
        clear = [dict(a=0.98), dict(h=0.98), dict(n=0.98, m=0.001), dict(e=0.98), dict(d=0.98)]
        self.assertEqual(self.spell(spelled(*clear)), ('ahned', {None}))

    def test_a_movement_between_two_letters(self):
        nothing = Recording(
            [0, 20], {(0, 20): [(NONE, math.log(0.99)), ('tree', math.log(0.001))]}, 20.0, {(0, 20): {}}
        )
        letters = [*map(spelled, self.unclear)]
        self.assertEqual(self.spell(*letters[:2], nothing, *letters[2:]), ('ahmed', {'ahmed'}))

    def test_a_sign_that_could_also_be_a_name(self):
        """The best reading has no letters, but one of the others ends with a known name."""
        name = spelled(dict(a=0.5), dict(l=0.5), dict(i=0.5))
        pieces = {**name.pieces, (0, 60): [('tea', math.log(0.99)), (NONE, math.log(0.01))]}
        first = Recording(name.cuts, pieces, 20.0, {**name.chance, (0, 60): dict(tea=0.99)}, letters=name.letters)
        self.assertEqual(self.spell(first, recording(drink=0.9, milk=0.05)), ('td', {None}))

    def test_two_names_in_a_row(self):
        self.assertEqual(self.spell(spelled(*[{x: 0.9} for x in 'aliahmed'])), ('aliahmed', {'ali', 'ahmed'}))

    def test_a_letter_counts_twice_only_when_the_hand_moves(self):
        twice = [dict(o=0.9), dict(o=0.9), dict(p=0.9)]
        self.assertEqual(self.spell(spelled(*twice))[0], 'op')
        self.assertEqual(self.spell(spelled(*twice, travel=0.5))[0], 'oop')
        self.assertEqual(
            self.spell(spelled(*[{x: 0.9} for x in 'abbas'])), ('abbas', {'abbas'})
        )  # known: B B is right


if __name__ == '__main__':
    unittest.main()
