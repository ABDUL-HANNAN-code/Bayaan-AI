"""Sentences: sign sequences -> English and Urdu, and typed text -> signs."""

import json
import re
import unittest
from pathlib import Path

from backend.language.gloss_to_text import translate
from backend.language.lexicon import MY_NAMES, lex
from backend.language.text_to_signs import to_signs

DATA = json.loads((Path(__file__).parent / 'data' / 'language.json').read_text(encoding='utf-8'))


class SignsToText(unittest.TestCase):
    def test_stored_sentences(self):
        for signs, english, urdu in DATA['signs_to_text']:
            with self.subTest(signs=signs):
                result = translate(signs.split())
                self.assertEqual((result['english'], result['urdu']), (english, urdu))

    def test_names_and_questions(self):
        """Names in capital letters are spelled: 'A L I brother ill' = Ali's brother is ill, not 'Ali is ill. Brother.'"""
        letters = lambda word: [f'{x.lower()}(single-handed-letter)' for x in word]
        for signs, english, urdu in DATA['names_and_questions']:
            with self.subTest(signs=signs):
                signs = [x for w in signs.split() for x in (letters(w) if w.isalpha() and w.isupper() else [w])]
                result = translate(signs)
                self.assertEqual((result['english'], result['urdu']), (english, urdu))

    def test_urdu_and_english_word_order_mean_the_same(self):
        for urdu_order, english_order in [
            ('me tea desire', 'me desire tea'),
            ('me school jao', 'me jao school'),
            ('tm jao place what', 'place what tm jao'),
        ]:
            self.assertEqual(translate(urdu_order.split())['english'], translate(english_order.split())['english'])

    def test_no_sign_gets_lost(self):
        """A noun or a NOT at any place of any stored sentence must appear in both texts."""
        for signs, _, _ in DATA['signs_to_text']:
            signs = signs.split()
            for at in range(len(signs) + 1):
                if 'giraffe' not in signs:
                    result = translate(signs[:at] + ['giraffe'] + signs[at:])
                    self.assertIn(lex('giraffe').en, result['english'].lower(), (signs, at))
                    self.assertIn(lex('giraffe').ur[:-1], result['urdu'], (signs, at))
                if at and not {'not', '|'} & set(signs):
                    result = translate(signs[:at] + ['not'] + signs[at:])
                    self.assertRegex(result['english'].lower(), r"\b(not|no|don't)\b", (signs, at))
                    self.assertTrue(re.search('نہیں|مت|نہ', result['urdu']), (signs, at))

    def test_spelled_names(self):
        signs = lambda name: ['mera', 'name', *(f'{x}(single-handed-letter)' for x in name)]
        read = lambda name: translate(signs(name))
        self.assertEqual(read('alikhan')['english'], 'My name is Ali Khan.')
        self.assertEqual(read('alikhan')['urdu'], 'میرا نام علی خان ہے۔')
        self.assertEqual(read('lahore')['urdu'], 'میرا نام لاہور ہے۔')
        self.assertEqual(read('zohaan')['urdu'], 'میرا نام Zohaan ہے۔')
        MY_NAMES['zohaan'] = 'زوہان'  # as if added on the settings page
        try:
            self.assertEqual(read('zohaan')['urdu'], 'میرا نام زوہان ہے۔')
            spelled = to_signs('میرا نام زوہان ہے۔', 'natural')['signs']
            self.assertEqual(spelled, signs('zohaan'))
        finally:
            del MY_NAMES['zohaan']

    def test_urdu_verb_follows_the_speaker(self):
        signs = 'me school jao desire'.split()
        self.assertIn('چاہتا', translate(signs, 'm')['urdu'])
        self.assertIn('چاہتی', translate(signs, 'f')['urdu'])


class TextToSigns(unittest.TestCase):
    def test_stored_texts(self):
        for text, signs in DATA['text_to_signs']:
            with self.subTest(text=text):
                self.assertEqual(
                    ' '.join(to_signs(text, 'natural')['signs']).replace('(single-handed-letter)', ''), signs
                )


if __name__ == '__main__':
    unittest.main()
