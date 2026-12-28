"""Recogniser and live session, fed with recorded hand and body landmarks instead of a camera.

This checks that the program works. It does not measure accuracy: the network has seen these people in training.
"""

import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from backend.engine.decode import Recording
from backend.engine.landmarks import canonical, mirrored
from backend.engine.own import UserSigns
from backend.engine.recognizer import Recognizer
from backend.live import Live, render

CLIPS = np.load(Path(__file__).parent / 'data' / 'signs.npz')
SWAP = [
    0,
    4,
    5,
    6,
    1,
    2,
    3,
    8,
    7,
    10,
    9,
    12,
    11,
    14,
    13,
    16,
    15,
    18,
    17,
    20,
    19,
    22,
    21,
    24,
    23,
    26,
    25,
    28,
    27,
    30,
    29,
    32,
    31,
]


def recording(key, mirror=False):
    """Body (T,33,4), hands (T,2,21,3), metric hands (T,2,21,3), picture shape, frames per second."""
    d = CLIPS[key].astype('f4')
    width, height, fps = CLIPS[key + '|meta']
    body, hands, metric = (
        d[:, :132].reshape(-1, 33, 4),
        d[:, 132:258].reshape(-1, 2, 21, 3),
        d[:, 258:].reshape(-1, 2, 21, 3),
    )
    if mirror:
        seen = np.abs(hands).sum((2, 3), keepdims=True)[:, ::-1] > 0
        body, hands, metric = body[:, SWAP].copy(), hands[:, ::-1].copy(), metric[:, ::-1].copy()
        body[..., 0] = 1 - body[..., 0]
        hands[..., 0] = np.where(seen[..., 0], 1 - hands[..., 0], 0)
        metric[..., 0] *= -1
    return body, hands, metric, float(width / height), float(fps)


class StandInTracker:
    now = None

    def __call__(self, picture):
        return self.now

    def close(self):
        pass


def like_a_webcam(frames, aspect):
    """The picture ends below the chest, so resting hands are not in it, and in every fourth picture no hand is found."""
    for i, (body, hands, metric) in enumerate(frames):
        body, hands, metric = body.copy(), hands.copy(), metric.copy()
        middle = (body[11, :2] + body[12, :2]) / 2
        width = np.hypot((body[11, 0] - body[12, 0]) * aspect, body[11, 1] - body[12, 1])
        for k in (0, 1):
            if i % 4 == 0 or (middle[1] - body[15 + k, 1]) / width < -1.25:
                hands[k], metric[k], body[15 + k, 3] = 0, 0, 0.05
        yield body, hands, metric


def hold_live(rec, key, moment):
    """The right hand goes up to one moment of a recording, stays there for 1.3 seconds and goes down again."""
    body, hands, metric, aspect, fps = recording(key)
    body, hands, metric = body.copy(), hands.copy(), metric.copy()
    hands[:, 0], metric[:, 0], body[:, 15, 3] = 0, 0, 0.05  # the other hand is not in the picture
    at = [0] * int(1.2 * fps) + list(range(moment - 8, moment)) + [moment] * int(1.3 * fps) + [-1] * int(1.6 * fps)
    rng, sent, tracker = np.random.default_rng(1), [], StandInTracker()
    live = Live(rec, tracker, sent.append)
    live.finish = 1e9
    for i, k in enumerate(at):
        shake = lambda a: a[k] + (a[k] != 0) * rng.normal(0, 0.0008, a[k].shape).astype('f4')
        tracker.now = [shake(body), shake(hands), metric[k]]
        live.frame(np.zeros((48, int(48 * aspect), 3), np.uint8), i / fps)
    live.pool.submit(lambda: 0).result()
    live.close()
    return sent


def sign_live(rec, turns, mirror=False, webcam=False, wait=0.004):
    """Plays groups of signs through a live session and returns everything it sent to the page."""
    sent, tracker = [], StandInTracker()
    live = Live(rec, tracker, sent.append)
    live.finish, t = 1e9, 0.0
    for turn in turns:
        parts = [recording('205_front|' + s, mirror) for s in turn]
        aspect, fps = parts[0][3:]
        picture = np.zeros((48, int(48 * aspect), 3), np.uint8)
        first, last = [x[0] for x in parts[0][:3]], [x[-1] for x in parts[-1][:3]]
        frames = (
            [first] * int(1.2 * fps)
            + [[x[i] for x in p[:3]] for p in parts for i in range(len(p[0]))]
            + [last] * int(1.6 * fps)
        )
        if webcam:  # half as many pictures
            frames, fps = list(like_a_webcam(frames[::2], aspect)), fps / 2
        for f in frames:
            tracker.now = [x.copy() for x in f]
            live.frame(picture, t)
            t += 1 / fps
            time.sleep(wait)  # the reading runs beside the camera, as it does in the app
        live.pool.submit(lambda: 0).result()
    live.close()
    return sent


class Recognition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = Recognizer()
        cls.rec.set_mode('full')

    def read_all_signs(self):
        """All recordings of the test file -> how many were read wrongly."""
        keys = [k for k in CLIPS.files if not k.endswith('|meta')]
        read = lambda k: self.rec.word(canonical(*recording(k)[:4]), recording(k)[4])[0]['label']
        return sum(read(k) != k.split('|')[1] for k in keys)

    def test_single_signs(self):
        self.assertLessEqual(self.read_all_signs(), 3)

    def test_mirroring_twice_changes_nothing(self):
        clip = canonical(*recording('205_front|name')[:4])
        again = mirrored(mirrored(clip))
        for k in ('pose', 'hand', 'shape', 'seen'):
            np.testing.assert_allclose(again[k], clip[k])

    def test_live_sentence(self):
        sent = sign_live(self.rec, [['tmhara'], ['name'], ['what']])
        self.assertFalse([m for m in sent if m['type'] == 'error'])
        self.assertEqual([m for m in sent if m['type'] == 'sentence'][-1]['english'], 'What is your name?')

    def test_live_with_hands_resting_outside_the_picture(self):
        """A lost hand at the start of a sign must not end the recording: one recording for every sign."""
        sent = sign_live(self.rec, [['tmhara'], ['name'], ['what']], webcam=True)
        self.assertEqual(sum(m == dict(type='state', state='signing') for m in sent), 3)
        self.assertEqual([m for m in sent if m['type'] == 'sentence'][-1]['english'], 'What is your name?')

    def test_whole_video(self):
        """A video of three signs with the hands down in between is cut into three recordings and read as one sentence."""
        parts = [recording('205_front|' + s) for s in ('tmhara', 'name', 'what')]
        aspect, fps = parts[0][3:]
        held = [[np.concatenate([p[k][:1]] * 9 + [p[k]] + [p[k][-1:]] * 9) for k in range(3)] for p in parts]
        clip = canonical(*[np.concatenate([h[k] for h in held]) for k in range(3)], aspect)
        words = self.rec.video(clip, fps)
        self.assertEqual([w['clip'] for w in words], ['0', '1', '2'])
        self.assertEqual(render(words)['english'], 'What is your name?')
        self.assertTrue(all(a['end'] < b['start'] for a, b in zip(words, words[1:])))

    def test_live_left_handed(self):
        sent = sign_live(self.rec, [['tmhara'], ['name'], ['what']], mirror=True)
        self.assertEqual([m for m in sent if m['type'] == 'sentence'][-1]['english'], 'What is your name?')

    def test_own_way_of_a_dictionary_sign(self):
        """A correction works at once: a movement that is no sign (a sign played backwards) becomes the user's 'mother'."""
        with tempfile.TemporaryDirectory() as folder:
            own, self.rec.user = self.rec.user, UserSigns(self.rec, Path(folder) / 'my_signs.json')
            try:
                body, hands, metric, aspect, fps = recording('205_front|name')
                clip = canonical(body[::-1], hands[::-1], metric[::-1], aspect)
                first = lambda: self.rec.word(clip, fps)[0]['label']
                self.assertNotEqual(first(), 'mother')
                before = self.read_all_signs()
                self.rec.user.add('mother', clip, fps)
                self.assertEqual(first(), 'mother')
                self.assertEqual(self.read_all_signs(), before)  # the other signs are read as before
                # a newer copy of the app finds it, another computer finds it in the project
                file, copy = Path(folder) / 'my_signs.json', Path(folder) / 'copy.json'
                self.assertEqual(UserSigns(self.rec, file).listing()[0]['name'], 'mother')
                file.rename(copy)
                again = UserSigns(self.rec, file, copy)
                self.assertEqual(again.listing()[0]['name'], 'mother')
                # another network calculates the same vectors again from the points
                known = again.d['mother']
                vectors, known['version'], known['e'] = known['e'], 'other', []
                again.save()
                self.assertEqual(UserSigns(self.rec, file).d['mother']['e'], vectors)
                # without a folder nothing of the user is used
                self.assertEqual(Recognizer().user.d, {})
            finally:
                self.rec.user = own
                own.sync()

    def test_corrections_by_the_user(self):
        sent = []
        live = Live(self.rec, StandInTracker(), sent.append)
        live.finish = 1e9
        do = lambda **m: (live.command(m), live.pool.submit(lambda: 0).result())
        for sign in ('mera', 'name', 'who'):
            do(type='add', label=sign)
        do(type='replace', index=0, label='tmhara')
        do(type='undo')
        do(type='add', label='what')
        self.assertEqual(sent[-1]['english'], 'What is your name?')
        do(type='finish')
        self.assertTrue(sent[-1]['final'])
        self.assertEqual(live.words, [])
        live.close()

    def test_gestures_held_still(self):
        """Thumbs up and the OK ring are not signs of the dictionary when nothing moves, but everybody uses them."""
        for key, moment, english in (('205_front|good', 32, 'Good'), ('255_front|camel', 30, 'OK')):
            sent = hold_live(self.rec, key, moment)
            last = [m for m in sent if m['type'] == 'sentence'][-1]
            self.assertEqual(last['english'].strip('.!'), english)

    def test_the_sentence_is_shown_before_the_pause_is_over(self):
        """The reading starts when the hands go down. The page then already gets the words, and later the same ones for sure.

        The pause lasts half a second, so a computer that is busy with something else gets three tries.
        """
        for _ in range(3):
            sent = sign_live(self.rec, [['tmhara']], wait=0.035)  # as fast as a real camera
            thinking = next(i for i, m in enumerate(sent) if m == dict(type='state', state='thinking'))
            early = [m for m in sent[:thinking] if m['type'] == 'preview' and m['words']]
            if early:
                break
        self.assertTrue(early)
        final = [m for m in sent if m['type'] == 'sentence'][-1]
        self.assertEqual((early[-1]['english'], early[-1]['urdu']), (final['english'], final['urdu']))

    def test_a_busy_camera_does_not_hold_up_the_sentence(self):
        class Slow(StandInTracker):
            now = np.zeros((33, 4), 'f4'), np.zeros((2, 21, 3), 'f4'), np.zeros((2, 21, 3), 'f4')

            def __call__(self, picture):
                time.sleep(0.03)
                return self.now

        sent = []
        live = Live(self.rec, Slow(), sent.append)
        live.finish = 0.3
        live.command(dict(type='add', label='tea'))
        picture = np.zeros((48, 64, 3), np.uint8)
        for _ in range(200):  # pictures arrive faster than they are read, so the queue is never empty
            live.push(picture)
            time.sleep(0.01)
            if any(m.get('final') for m in sent):
                break
        live.close()
        self.assertTrue(any(m.get('final') for m in sent))

    def test_a_wrong_recording_is_not_remembered(self):
        """One wrong click must not make Bayaan AI read a sign everywhere."""
        with tempfile.TemporaryDirectory() as folder:
            own, self.rec.user = self.rec.user, UserSigns(self.rec, Path(folder) / 'my_signs.json')
            sent = []
            live = Live(self.rec, StandInTracker(), sent.append)
            live.finish = 1e9
            clip = canonical(*recording('205_front|good')[:4])
            live.clips['a'] = dict(clip=clip, fps=30.0)
            try:

                def learn(**m):
                    live.command(dict(type='learn', clip='a', **m))
                    live.pool.submit(lambda: 0).result()
                    return next(m for m in reversed(sent) if m['type'] in ('doubt', 'learned', 'notice', 'error'))

                self.assertEqual(learn(label='good')['type'], 'learned')
                self.rec.user.remove('good')
                self.assertEqual(learn(label='police-officer')['type'], 'doubt')
                self.assertEqual(self.rec.user.listing(), [])
                self.assertEqual(learn(label='police-officer', sure=True)['type'], 'learned')
                self.rec.user.remove('police-officer')
                self.assertEqual(learn(name='Zoom')['takes'], 1)  # a new word is kept for the training
                self.assertEqual(self.rec.user.listing()[0]['state'], 'new')
            finally:
                live.close()
                self.rec.user = own
                own.sync()

    def test_an_unclear_sign_is_mentioned(self):
        """Without NOT, a sentence says the opposite. So the finished sentence has to say that a sign was not clear."""
        sent = []
        live = Live(self.rec, StandInTracker(), sent.append)
        live.finish = 1e9
        do = lambda **m: (live.command(m), live.pool.submit(lambda: 0).result())
        clip = canonical(*recording('205_front|name')[:4])

        def sentence_with_a_gap(answer=None):
            for sign in ('that', 'thief'):
                do(type='add', label=sign)
            live.turns['unclear'] = Recording(fixed=[])
            live.question('unclear', clip, 30.0, [], 0)
            if answer:
                do(clip='unclear', **answer)
            do(type='finish')
            return sent[-1]

        left_open = sentence_with_a_gap()
        self.assertTrue(left_open['final'])
        self.assertIn('not clear', left_open['note']['english'])
        answered = sentence_with_a_gap(dict(type='add', label='not'))
        self.assertEqual((answered['english'], answered['note']), ('He is not a thief.', None))
        self.assertIsNone(sentence_with_a_gap(dict(type='skip'))['note'])
        self.assertIsNone(sentence_with_a_gap(dict(type='clear')).get('note'))
        live.close()

    def test_an_unsure_word_is_named_beside_the_sentence(self):
        """0.5 to 0.7 sure: the word is named, but it is not a part of the sentence. The answer of the user settles it."""
        sent = []
        live = Live(self.rec, StandInTracker(), sent.append)
        live.finish = 1e9
        do = lambda **m: (live.command(m), live.pool.submit(lambda: 0).result())
        clip = canonical(*recording('205_front|name')[:4])
        do(type='add', label='mother')
        for confidence, named in ((0.6, True), (0.4, False)):
            live.turns['unclear'] = Recording(fixed=[])
            weak = dict(label='name', confidence=confidence, alternatives=[])
            live.question('unclear', clip, 30.0, [weak], 0)
            live.sentence()
            self.assertEqual(sent[-1]['note']['maybe'], named)
            self.assertEqual('Not sure: Name.' in sent[-1]['note']['english'], named)
            self.assertNotIn('name', sent[-1]['english'].lower())
        do(type='add', label='name', clip='unclear')
        self.assertEqual(([w['label'] for w in sent[-1]['words']], sent[-1]['note']), (['mother', 'name'], None))
        live.close()


if __name__ == '__main__':
    unittest.main()
