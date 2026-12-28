"""Is the project folder complete, and free of things that must not be handed in?"""

import json
import re
import unittest
from pathlib import Path

import numpy as np

from backend.engine.finetune import Past, version
from backend.engine.recognizer import Recognizer
from backend.launch import missing

ROOT = Path(__file__).resolve().parents[1]
FILES = [p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not {'node_modules', '.git'} & set(p.parts)]
TEXT = {'.py', '.js', '.json', '.html', '.css', '.md', '.txt', '.bat'}


class Package(unittest.TestCase):
    def test_nothing_is_missing(self):
        self.assertEqual(missing(), [])
        # every file that the pages ask for is there
        web = ROOT / 'web'
        for page in ('index.html', 'practice-call.html'):
            text = (web / page).read_text(encoding='utf-8')
            for name in re.findall(r'(?:href|src)="/([\w./-]+\.(?:svg|js|css|ttf))', text):
                self.assertTrue((web / name).exists(), name)
        # the styles of the page Teach must not change another page: they use short names like .count
        css = (web / 'style.css').read_text(encoding='utf-8')
        teach = css[css.index('/* ---- teach:'):css.index('/* ---- short messages')]
        self.assertEqual([x for x in re.findall(r'^ *([.#a-z\[][^{}@;]*?)[,{]$', teach, re.M)
                          if '.teach' not in x and x.strip() not in ('from', 'to')], [])

    def test_old_recordings_belong_to_the_networks(self):
        """The training of a new sign repeats them. They are only right for the networks with which they were made."""
        rec = Recognizer(threads=1)
        past = Past(ROOT / 'models' / 'past.npz', version(rec.clf.nets))
        self.assertEqual(set(past.y[past.test]), {i for i, x in enumerate(rec.clf.labels) if x != '<none>' and x not in rec.skip})
        self.assertFalse(set(past.old) & set(np.flatnonzero(past.test)))

    def test_no_empty_files(self):
        self.assertEqual([str(p) for p in FILES if p.stat().st_size == 0 and p.name != '__init__.py'], [])

    def test_no_keys(self):
        key = re.compile(rb'sk-ant-[a-zA-Z0-9]{3,}-[\w-]{20,}')
        self.assertEqual([str(p) for p in FILES if p.suffix in TEXT and key.search(p.read_bytes())], [])

    def test_every_sign_has_a_picture_and_a_motion(self):
        catalog = json.loads((ROOT / 'data' / 'catalog.json').read_text(encoding='utf-8'))
        motions = json.loads((ROOT / 'web' / 'assets' / 'avatar' / 'motions.json').read_text(encoding='utf-8'))
        text = json.dumps(motions, ensure_ascii=False)
        for sign, x in catalog.items():
            self.assertTrue((ROOT / 'web' / 'assets' / 'signs' / x['sprite']).exists(), sign)
            self.assertIn(json.dumps(sign, ensure_ascii=False), text)

    def test_movements_say_where_hands_touch(self):
        folder = ROOT / 'web' / 'assets' / 'avatar'
        motions = json.loads((folder / 'motions.json').read_text(encoding='utf-8'))
        data, width = np.fromfile(folder / 'motions.dat', '<i2'), motions['ch']
        self.assertEqual(len(data), width * sum(m['n'] for m in motions['signs'].values()))
        rows = data.reshape(-1, width)
        touch = rows[:, 73:76]
        self.assertTrue(((touch >= 0) & (touch <= 100)).all())
        for sign in ('friend', 'house', 'book', 'school'):
            m = motions['signs'][sign]
            self.assertGreater(rows[m['o'] : m['o'] + m['n'], 73].max(), 64, sign)

    def test_every_picture_of_the_home_page_is_there(self):
        source = (ROOT / 'web' / 'src' / 'pages' / 'home.js').read_text(encoding='utf-8')
        signs = re.search(r"const TILES =\s*'([^']+)'", source).group(1).split()
        self.assertEqual(len(signs), 20)
        for sign in signs + ['elephant', 'camera', 'house', 'book']:
            self.assertTrue((ROOT / 'web' / 'assets' / 'home' / f'{sign}.jpg').exists(), sign)

    def test_every_character_has_a_model_and_a_portrait(self):
        web = ROOT / 'web'
        ids = re.findall(r"id: '([\w-]+)'", (web / 'src' / 'characters.js').read_text(encoding='utf-8'))
        self.assertEqual(len(ids), 6)
        for i in ids:
            self.assertEqual((web / 'assets' / 'avatar' / f'{i}.glb').read_bytes()[:4], b'glTF', i)
            self.assertGreater((web / 'assets' / 'characters' / f'{i}.jpg').stat().st_size, 5000, i)

    def test_extension(self):
        folder = ROOT / 'extension'
        m = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(m['manifest_version'], 3)
        used = [m['background']['service_worker'], m['action']['default_popup'], *m['icons'].values()]
        used += [f for s in m['content_scripts'] for f in s['js']] + [
            f for r in m['web_accessible_resources'] for f in r['resources']
        ]
        for f in used:
            self.assertGreater((folder / f).stat().st_size, 100, f)


if __name__ == '__main__':
    unittest.main()
