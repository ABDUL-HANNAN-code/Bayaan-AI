"""Teaching: recordings with Start and Stop, pieces of a video, and the training of a sentence."""

import json
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from backend.engine.landmarks import bounds, canonical, gone, part
from backend.engine.own import UserSigns, movements, pack
from backend.engine.recognizer import Recognizer
from backend.live import Live, render
from test_recognition import StandInTracker, recording


def joined(*signs, rest=0.0, still=0.0):
    """Signs of one person one after the other -> body, hands, metric hands, picture shape, frames per second.
    rest: seconds with lowered hands before, between and after them. still: only before and after. Without a rest the
    hands do not go down between the signs, as in a sentence."""
    parts = [recording('205_front|' + s) for s in signs]
    aspect, fps = parts[0][3:]
    out = [[], [], []]
    for n, p in enumerate(parts):
        before = int((rest or (still if n == 0 else 0)) * fps)
        after = int((rest or still) * fps) if n == len(parts) - 1 else 0
        _, a, b, _ = (int(round(x)) for x in bounds(canonical(*p[:4]), fps))
        cut = slice(None if rest or n == 0 else a, None if rest or n == len(parts) - 1 else b)
        for k in range(3):
            out[k] += [p[k][:1]] * before + [p[k][cut]] + [p[k][-1:]] * after
    return *[np.concatenate([x for x in o if len(x)]) for o in out], aspect, fps


class Teaching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = Recognizer()
        cls.rec.set_mode('full')

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / 'my_signs.json'
        own, self.rec.user = self.rec.user, UserSigns(self.rec, self.file)

        def back():
            self.rec.user = own
            own.sync()
            own.apply()

        self.addCleanup(back)
        self.user = self.rec.user

    def record(self, *takes, name='Your name', kind='sentence', camera=None):
        """Plays movements to a live session and presses Start before and Stop after each of them."""
        sent, tracker = [], StandInTracker()
        live = Live(self.rec, tracker, sent.append)
        live.command(dict(type='mode', mode='teach', teach=dict(name=name, english=name, urdu='تمہارا نام', kind=kind)))
        t = 0.0
        for body, hands, metric, aspect, fps in takes:
            picture = np.zeros((48, int(48 * aspect), 3), np.uint8)
            for moment in ('before', 'start', 'after'):  # outside Start and Stop nothing is kept
                if moment == 'start':
                    live.command(dict(type='take', do='start'))
                for i in range(len(body)):
                    tracker.now = [x[i].copy() for x in (body, hands, metric)]
                    live.frame(picture, t)
                    t += 1 / fps
                if moment == 'start':
                    live.command(dict(type='take', do='stop'))
                    live.pool.submit(lambda: 0).result()
        live.close()
        return [m for m in sent if m['type'] == 'take']

    def test_start_and_stop(self):
        """Only what lies between Start and Stop becomes a recording."""
        one = joined('tmhara', 'name', still=0.5)
        answers = self.record(one, one)
        self.assertEqual([m['ok'] for m in answers], [True, True])
        takes = answers[-1]['mine'][0]['takes']
        self.assertEqual(len(takes), 2)
        self.assertLess(takes[0]['seconds'], len(one[0]) / one[4])  # the rest before and after is cut away
        self.assertEqual(self.user.listing()[0]['state'], 'new')
        self.user.drop_take('Your name', takes[0]['id'])
        self.assertEqual([t['id'] for t in self.user.listing()[0]['takes']], [takes[1]['id']])
        self.assertEqual(len(UserSigns(self.rec, self.file).listing()[0]['takes']), 1)  # it is on the disk too

    def test_recordings_that_cannot_be_used(self):
        body, hands, metric, aspect, fps = joined('name', still=0.5)
        nobody = body * 0, hands * 0, metric * 0, aspect, fps
        no_hands = body[:1].repeat(60, 0), hands[:1].repeat(60, 0) * 0, metric[:1].repeat(60, 0) * 0, aspect, fps
        twice = joined('name', 'name', rest=1.6)
        answers = self.record(nobody, no_hands, twice)
        self.assertEqual([m['ok'] for m in answers], [False] * 3)
        for message, words in zip(answers, ('could not see you', 'No hand', 'more than one try')):
            self.assertIn(words, message['message'])
        self.assertEqual(self.user.listing(), [])

    def test_movements_of_a_video(self):
        body, hands, metric, aspect, fps = joined('tmhara', 'name', 'what', rest=1.0)
        found = movements(canonical(body, hands, metric, aspect), fps)
        self.assertEqual(len(found), 3)
        self.assertTrue(all(a[1] < b[0] for a, b in zip(found, found[1:])))

    def test_hands_on_a_desk(self):
        """Nobody sees the hand, and its guessed place is high. It rests all the same."""
        clip = canonical(*joined('name', still=1.5)[:4])
        clip['pose'][:, 11:13, 1] = np.maximum(clip['pose'][:, 11:13, 1], -0.6)
        clip['seen'][-30:] = 0
        self.assertTrue(gone(clip, 30.0)[-10:].all())
        self.assertFalse(gone(clip, 30.0)[clip['seen'] > 0].any())

    def test_old_recordings_are_cut(self):
        """Before 3.2 three tries could end up in one recording. They become three."""
        clip = canonical(*joined('name', 'name', 'name', rest=1.2)[:4])
        old = {'Your name': dict(english='Your name', urdu='', e=[[0.0]], n=1, version='x', clips=[[pack(clip), 30.0]])}
        self.file.write_text(json.dumps(old), encoding='utf-8')
        entry = UserSigns(self.rec, self.file).listing()[0]
        self.assertEqual((len(entry['takes']), entry['kind'], entry['state']), (3, 'sentence', 'new'))

    def test_training(self):
        """A sentence is trained. Then it is read, but its single signs are still these signs."""
        read = lambda *signs: self.rec.word(canonical(*joined(*signs)[:4]), 30.0)[0]['label']
        before = {s: read(s) for s in ('tmhara', 'name', 'good', 'what')}
        self.assertNotEqual(read('tmhara', 'name'), 'my:Your name')
        self.record(joined('tmhara', 'name', still=0.5))
        clip = canonical(*joined('tmhara', 'name', still=0.5)[:4])
        for first, last in ((4, None), (0, -6)):  # begun a little later, ended a little earlier
            self.user.add_take('Your name', part(clip, first, last), 30.0, kind='sentence', source='video')
        self.assertTrue(self.user.waiting())
        self.user.start()
        for _ in range(3000):
            if self.user.job['state'] != 'training':
                break
            time.sleep(0.1)
        self.assertEqual(self.user.job['state'], 'done', self.user.job.get('message'))
        self.assertFalse(self.user.waiting())
        entry = self.user.listing()[0]
        self.assertEqual(entry['state'], 'trained')
        self.assertTrue(all(p > 0.5 for p in entry['check']['own']))
        self.assertLessEqual(self.user.saved['check']['taken'], 5)
        self.assertEqual(read('tmhara', 'name'), 'my:Your name')
        self.assertEqual({s: read(s) for s in before}, before)
        # in the text it is a sentence of its own
        v = type('V', (), {'rec': self.rec, 'word': Live.word})()
        words = [Live.word(v, dict(label=x, confidence=1)) for x in ('my:Your name', 'good')]
        self.assertTrue(render(words)['english'].startswith('Your name. '))
        # it is there after a restart, and gone when the user deletes it
        again = UserSigns(self.rec, self.file)
        self.assertEqual(again.listing()[0]['state'], 'trained')
        self.assertEqual(read('tmhara', 'name'), 'my:Your name')
        again.remove('Your name')
        self.assertNotEqual(read('tmhara', 'name'), 'my:Your name')


if __name__ == '__main__':
    unittest.main()
