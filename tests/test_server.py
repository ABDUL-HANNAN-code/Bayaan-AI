"""The local server as the page and the extension use it."""

import json
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from backend import ai, server
from backend.engine.own import UserNames, UserSigns

try:
    from fastapi.testclient import TestClient
except (ImportError, RuntimeError):  # needs httpx
    TestClient = None

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / 'data' / 'samples.json'


@unittest.skipIf(TestClient is None, 'the httpx package is not installed')
class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        patch = mock.patch.object(ai, 'STORE', Path(folder.name) / 'ai.json')  # never touch the user's own settings
        patch.start()
        cls.addClassCleanup(patch.stop)
        cls.web = TestClient(server.app, base_url='http://127.0.0.1')
        cls.web.__enter__()
        cls.addClassCleanup(cls.web.__exit__, None, None, None)
        for _ in range(600):
            h = cls.web.get('/health').json()
            if h['ok'] or h['error']:
                break
            time.sleep(0.1)
        assert h['ok'], h['error']

    def test_another_copy_is_noticed(self):
        """After an update the old window can still be open. The new copy must not show the old page."""
        from backend.launch import this_copy

        h = self.web.get('/health').json()
        self.assertTrue(this_copy(h))
        self.assertFalse(this_copy({**h, 'copy': 'another folder'}))
        self.assertFalse(this_copy(dict(version='3.0')))  # the first version of 3.0 did not say where it runs

    def test_pages(self):
        for path in ('/', '/app.js', '/style.css', '/practice-call.html', '/assets/avatar/motions.json'):
            self.assertEqual(self.web.get(path).status_code, 200, path)

    def test_vocabulary(self):
        signs = self.web.get('/api/vocabulary').json()['signs']
        self.assertGreaterEqual(len(signs), 788)
        self.assertTrue(all(s['english'] and s['urdu'] for s in signs))

    def test_text_to_signs_and_back(self):
        for text in ('What is your name?', 'I want to go to school.'):
            r = self.web.post('/api/text-to-signs', json=dict(text=text)).json()
            self.assertEqual(self.web.post('/api/signs-to-text', json=dict(signs=r['signs'])).json()['english'], text)

    def test_other_websites_are_refused(self):
        self.assertEqual(self.web.get('/health', headers={'Origin': 'https://example.com'}).status_code, 403)
        self.assertEqual(self.web.get('/health', headers={'Origin': 'http://127.0.0.1:8000'}).status_code, 200)

    def test_modes(self):
        for mode in ('spelling', 'full', 'everyday'):
            self.assertEqual(self.web.post('/api/mode', json=dict(mode=mode)).json()['mode'], mode)
        self.assertEqual(self.web.post('/api/mode', json=dict(mode='other')).status_code, 400)

    def test_names_added_by_the_user(self):
        rec = server.ST['rec']
        with tempfile.TemporaryDirectory() as folder:
            own, rec.user_names = rec.user_names, UserNames(rec, Path(folder) / 'my_names.json')
            try:
                add = lambda **d: self.web.post('/api/names', json=d)
                self.assertEqual(add(name='Zohaan Qureshi', urdu='زوہان قریشی').status_code, 200)
                self.assertIn(dict(name='Zohaan', urdu='زوہان'), self.web.get('/api/vocabulary').json()['names'])
                self.assertIn('zohaan', rec.names.words)
                self.assertEqual(add(name='زوہان').status_code, 400)
                left = self.web.delete('/api/names/Zohaan').json()['names']
                self.assertEqual([x['name'] for x in left], ['Qureshi'])
                self.assertNotIn('zohaan', rec.names.words)
            finally:
                rec.user_names = own
                UserNames(rec, own.kept.path, own.kept.copy)

    def test_wrong_files_are_refused(self):
        self.assertEqual(self.web.post('/api/video?name=notes.txt', content=b'x' * 5000).status_code, 400)
        self.assertEqual(self.web.post('/api/video?name=empty.mp4', content=b'').status_code, 400)

    def test_speech(self):
        r = self.web.post('/api/speak', json=dict(text='Hello', language='en'))
        self.assertIn(r.status_code, (200, 501))  # 501: this computer has no voice

    def test_live_camera_without_a_person(self):
        picture = cv2.imencode('.jpg', np.zeros((240, 320, 3), np.uint8))[1].tobytes()
        with self.web.websocket_connect('/ws/live') as ws:
            self.assertEqual(ws.receive_json()['type'], 'state')
            ws.send_bytes(struct.pack('<d', 1000.0) + picture)
            m = ws.receive_json()
            self.assertEqual((m['type'], m['ok']), ('track', False))

    @unittest.skipUnless(SAMPLES.exists(), 'no sample videos')
    def test_sample_video(self):
        """The whole way from a video file to a sentence."""
        s = json.loads(SAMPLES.read_text(encoding='utf-8'))[0]
        r = self.result(self.web.post('/api/samples/' + s['file'], json={}))
        self.assertEqual((r['state'], r['english']), ('done', s['reads']))

    def result(self, answer):
        """Waits until a video has been read."""
        job = answer.json()['job']
        for _ in range(1200):
            r = self.web.get('/api/video/' + job).json()
            if r['state'] in ('done', 'failed'):
                break
            time.sleep(0.1)
        return dict(r, job=job)

    @unittest.skipUnless(SAMPLES.exists(), 'no sample videos')
    def test_teaching_with_a_video(self):
        """A chosen movement of a video becomes a recording, and a wrongly read video can be corrected."""
        rec = server.ST['rec']
        video = (ROOT / 'samples' / 'word-mother.mp4').read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            own, rec.user = rec.user, UserSigns(rec, Path(folder) / 'my_signs.json')
            try:
                r = self.result(self.web.post('/api/video?name=a.mp4&kind=teach', content=video))
                self.assertEqual((r['state'], len(r['parts'])), ('done', 1))
                learn = lambda **d: self.web.post(f'/api/video/{r["job"]}/learn', json=d)
                part = [r['parts'][0]['start'], r['parts'][0]['end']]
                new = dict(name='Zoom', english='Zoom', urdu='زوم', kind='word')
                answer = learn(**new, parts=[part, [0, 0.1]]).json()
                self.assertEqual((answer['kept'], len(answer['problems']), answer['waiting']), (1, 1, True))
                take = answer['mine'][0]['takes'][0]
                self.assertEqual(take['source'], 'video')
                # every movement that was found can be used, also a short one at the end
                video = (ROOT / 'samples' / 'sentence-what-is-your-name.mp4').read_bytes()
                s = self.result(self.web.post('/api/video?name=b.mp4&kind=teach', content=video))
                self.assertEqual(len(s['parts']), 3)
                parts = [[p['start'], p['end']] for p in s['parts']]
                answer = self.web.post(f'/api/video/{s["job"]}/learn', json=dict(new, parts=parts)).json()
                self.assertEqual((answer['kept'], answer['problems']), (3, []))
                # "this shows another sign": only believed at once when it looks like it
                self.assertTrue(learn(label='elephant').json()['doubt'])
                self.assertEqual(learn(label='elephant', sure=True).json()['kept'], 1)
                again = self.web.post(f'/api/video/{r["job"]}/again').json()
                self.assertEqual([w['label'] for w in again['words']], ['elephant'])
                self.assertEqual(learn(label='no such sign').status_code, 400)
                # deleting
                left = self.web.delete('/api/my-signs/Zoom/' + take['id']).json()['mine']
                self.assertEqual(len(left[0]['takes']), 3)
                self.assertNotIn(take['id'], [x['id'] for x in left[0]['takes']])
                self.assertEqual([x['name'] for x in self.web.delete('/api/my-signs/Zoom').json()['mine']], ['elephant'])
                self.assertEqual(self.web.get('/api/video/none').status_code, 404)
            finally:
                rec.user = own
                own.sync()
                own.apply()


if __name__ == '__main__':
    unittest.main()
