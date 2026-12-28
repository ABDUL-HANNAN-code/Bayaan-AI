"""AI help, with a stand-in for the AI service. No request leaves the computer and no key is needed."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest import mock

import numpy as np

from backend import ai

try:
    import anthropic
except ImportError:
    anthropic = None

FRAMES = [np.full((120, 160, 3), 40 + i, np.uint8) for i in range(30)]
ANSWER = dict(signs=['mother'], english='Mother', urdu='ماں', confidence='high', reason='Open hand at the chin.')


class Service:
    """Stands in for the Anthropic client and remembers what it was asked."""

    def __init__(self, answer, stop='end_turn'):
        self.asked, self.answer, self.stop = [], answer, stop
        self.beta = Obj(messages=self)

    def create(self, **request):
        self.asked.append(request)
        text = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
        return Obj(
            stop_reason=self.stop, content=[Obj(type='text', text=text)], usage=Obj(input_tokens=1, output_tokens=1)
        )


@unittest.skipIf(anthropic is None, 'the anthropic package is not installed')
class AIHelp(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(ai, 'STORE', Path(folder.name) / 'ai.json')
        patch.start()
        self.addCleanup(patch.stop)

    def ask(self, answer, stop='end_turn', **more):
        helper, service = ai.AI(), Service(answer, stop)
        helper.save(enabled=True)
        with mock.patch.object(helper, 'client', return_value=service):
            return helper.recognise(FRAMES, candidates=['mother', 'papa'], seconds=2.5, **more), service

    def test_off_until_switched_on(self):
        helper = ai.AI()
        with mock.patch.object(helper, 'client', side_effect=AssertionError('a request was made')):
            self.assertFalse(helper.recognise(FRAMES)['ok'])

    def test_answer(self):
        r, _ = self.ask(ANSWER)
        self.assertEqual((r['ok'], r['signs'], r['level']), (True, ['mother'], 'high'))

    def test_request(self):
        _, service = self.ask(ANSWER, context=['mera'])
        q = service.asked[0]
        self.assertEqual(q['model'], ai.MODEL)
        self.assertFalse(
            {'temperature', 'top_p', 'top_k', 'thinking', 'tool_choice'} & set(q)
        )  # refused by this model
        parts = q['messages'][0]['content']
        self.assertEqual(sum(p['type'] == 'image' for p in parts), 2 + 2)  # two references, 20 frames on two sheets
        self.assertIn('mera', parts[-1]['text'])
        self.assertIn('mother', q['system'][0]['text'])

    def test_unknown_signs_are_dropped(self):
        r, _ = self.ask({**ANSWER, 'signs': ['mother', 'spaceship']})
        self.assertEqual((r['signs'], r['dropped']), (['mother'], ['spaceship']))

    def test_unusable_answers(self):
        for answer, stop in ((ANSWER, 'refusal'), (ANSWER, 'max_tokens'), ('not json', 'end_turn'), ({}, 'end_turn')):
            r, _ = self.ask(answer, stop)
            self.assertFalse(r['ok'])
            self.assertTrue(r['message'])

    def test_key_is_never_shown(self):
        helper = ai.AI()
        status = helper.save(key='sk-ant-' + 'x' * 30)
        self.assertEqual(status['credentials'], 'saved key')
        self.assertNotIn('sk-ant', json.dumps(status))


if __name__ == '__main__':
    unittest.main()
