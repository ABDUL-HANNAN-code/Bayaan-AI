"""What the user has added: names that are spelled, the user's own way of a dictionary sign, and signs and sentences of their own.

Signs and sentences of their own are trained. The user makes each of them about three times (camera or video), and
finetune.py trains the upper layers of both networks with all of them together. Files:

my_signs.json   the recordings as points of the body and the hands. A picture of the user is never stored
my_signs.pt     the trained layers

A correction on the pages ("this was mother") works at once and without training. Its recording is stored as a vector of the
network, and later movements are compared with it. See Classifier.with_examples().
"""

import base64
import io
import json
import os
import re
import threading
import uuid
from pathlib import Path

import numpy as np
import torch

from ..language.lexicon import MY_NAMES, spelled_words
from .compose import at_fps
from .finetune import FPS, Lesson, Past, Tuned, train, version
from .landmarks import activity, bounds, gone, recordings, wrists
from .spelling import Names

PAST = Path(__file__).resolve().parents[2] / 'models' / 'past.npz'
MOST = 12  # recordings of a sign that are kept
PAUSE = 1.0  # seconds with resting hands in the middle of a recording: that was two tries
SHORT, LONG = 0.3, 15.0  # seconds
ODD = 0.35  # a recording that is less similar than this to the others is probably a mistake


class Kept:
    """A file with something that the user has added.

    path  its place outside the project (see OWN in server.py), so that a newer copy of the app finds it again
    copy  a second one in the project. It is read when the first does not exist yet, for example on another computer.
    Without a path everything is forgotten at the end.
    """

    def __init__(self, path=None, copy=None):
        self.path, self.copy = path and Path(path), copy and Path(copy)

    def read(self):
        f = next((f for f in (self.path, self.copy) if f and f.exists()), None)
        return json.loads(f.read_text(encoding='utf-8')) if f else {}

    def write(self, d):
        text = json.dumps(d, ensure_ascii=False)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            new = self.path.with_suffix('.tmp')  # never leave half a file behind
            new.write_text(text, encoding='utf-8')
            os.replace(new, self.path)
        if self.copy:
            try:
                self.copy.write_text(text, encoding='utf-8')
            except OSError:  # the project may lie in a folder that is read-only
                pass


def pack(clip):
    """The points of a recording as text. A picture of the user is never stored."""
    f = io.BytesIO()
    np.savez_compressed(f, **{k: np.asarray(v) for k, v in clip.items() if v is not None})
    return base64.b64encode(f.getvalue()).decode()


def unpack(text):
    with np.load(io.BytesIO(base64.b64decode(text))) as f:
        return {k: f[k] if f[k].ndim else f[k].item() for k in f.files}


class UserNames:
    """Names the user has added to the list of names that are recognised when somebody spells them (see spelling.py)."""

    def __init__(self, rec, path=None, copy=None):
        self.rec, self.kept = rec, Kept(path, copy)
        MY_NAMES.clear()
        MY_NAMES.update(self.kept.read())
        self.sync()

    def sync(self):
        with self.rec.lock:
            self.rec.names = Names(spelled_words(), short=self.rec.spelling)

    def add(self, name, urdu=''):
        """name: in English letters. A full name is stored as single names."""
        words, urdu = [re.sub('[^a-z]', '', w)[:20] for w in str(name).lower().split()], str(urdu)[:60].split()
        if not words or any(len(w) < 3 for w in words):
            raise ValueError('Please type the name in English letters, with at least three letters.')
        if len(urdu) != len(words):
            urdu = [' '.join(urdu)] if len(words) == 1 else [''] * len(words)
        MY_NAMES.update(zip(words, urdu))
        self.save()

    def remove(self, name):
        MY_NAMES.pop(name, None)
        self.save()

    def save(self):
        self.kept.write(MY_NAMES)
        self.sync()

    def listing(self):
        return [dict(name=k.capitalize(), urdu=v) for k, v in MY_NAMES.items()]


def movement(clip, fps, pause=PAUSE):
    """What the user recorded between start and stop -> the movement alone, with FPS pictures a second.

    Raises a ValueError with a hint for the user when it cannot be used.
    """
    parts = movements(clip, fps, pause)
    if not parts:
        raise ValueError('No hand was visible in this recording. The head and both hands have to be in the picture.')
    if len(parts) > 1:
        raise ValueError('Your hands rested in the middle, so this looks like more than one try. Each recording needs one try only.')
    a, b, one = parts[0]
    if b - a < SHORT:
        raise ValueError('This recording is too short. It has to show the whole sign, from raising the hands to lowering them.')
    if b - a > LONG:
        raise ValueError(f'This recording is longer than {LONG:.0f} seconds. Please teach a shorter sentence.')
    return one


def movements(clip, fps, pause=PAUSE):
    """All movements in a recording or a video -> [(from, to, clip)], in seconds. The hands rest between them."""
    rest = clip.get('rest')
    clip = {k: v for k, v in at_fps(clip, fps, FPS).items() if k in ('pose', 'hand', 'shape', 'seen')}
    clip.update(gone=gone(clip, FPS), **({} if rest is None else {'rest': rest}))
    out = []
    for first, one in recordings(clip, FPS, pause):
        up = activity(one, FPS)[1]
        if (up & (one['seen'] > 0)).any(1).sum() >= SHORT * FPS / 2:  # a hand was really seen, and not only guessed
            raised = np.flatnonzero(up.any(1))
            out.append(((first + raised[0]) / FPS, (first + raised[-1] + 1) / FPS, one))
    return out


class UserSigns:
    """Signs and sentences of the user.

    d: {name: dict(english, urdu, known, ...)}. known: the name is a sign of the dictionary. An entry can have
    e, clips, n, version   recordings that are only compared, as vectors, and their points
    takes, kind, id        recordings for the training: [dict(id, clip, seconds, source, v)]. kind: 'word' or 'sentence'
    """

    def __init__(self, rec, path=None, copy=None):
        self.rec, self.kept = rec, Kept(path, copy)
        self.files = [Path(f).with_suffix('.pt') for f in (path, copy) if f]
        self.d, self.version = self.kept.read(), version(rec.clf.nets)
        self.saved, self.job, self.lock = None, dict(state='idle'), threading.RLock()
        if self.renew():
            self.kept.write(self.d)
        self.load()
        self.sync()

    def renew(self):
        """Entries made by another version of the app or with other networks -> has something changed?"""
        old = [v for v in self.d.values() if v.get('known') and v.get('version') != self.version and v.get('clips')]
        for v in old:  # vectors of another network are of no use, but the points are
            v['e'] = [e for text, fps in v['clips'] for e in self.vectors(unpack(text), fps)][-30:]
            v['version'], v['n'] = self.version, len(v['clips'])
        for name, v in list(self.d.items()):
            if v.get('known') or 'takes' in v:
                continue
            # up to version 3.1 a new sign was only compared too, and several tries could be in one recording
            old.append(v)
            v.update(takes=[], kind='sentence' if ' ' in name else 'word', id=uuid.uuid4().hex[:8])
            for text, fps in v.pop('clips', []):
                for a, b, one in movements(unpack(text), fps, pause=0.45):
                    if SHORT <= b - a <= LONG:
                        v['takes'].append(self.take(one, 'old'))
            for k in ('e', 'n', 'version'):
                v.pop(k, None)
        return bool(old)

    # ---- corrections: a dictionary sign in the user's own way, compared and not trained

    def vectors(self, clip, fps):
        s, a, b, e = bounds(clip, fps)
        pieces = [(s, e), (a, b), (s + 0.5 * (a - s), e - 0.5 * (e - b))]
        with self.rec.lock:
            return self.rec.clf.embed(clip, [q for q in pieces if q[1] - q[0] >= 3]).round(4).tolist()

    def sync(self):
        nets, examples = len(self.rec.clf.nets), {}
        for name, v in self.d.items():
            if v.get('known') and v.get('e') and v.get('version') == self.version and name in self.rec.clf.known:
                e = torch.tensor(v['e'], dtype=torch.float32) * nets**0.5
                examples[name] = e.chunk(nets, 1)
        with self.rec.lock:
            self.rec.clf.teach(examples)

    def add(self, name, clip, fps, english=None, urdu=None):
        """This is how the user makes the dictionary sign `name`."""
        v = self.d.setdefault(name, dict(english=english or name, urdu=urdu or name, known=True))
        old = v.get('e', []) if v.get('version') == self.version else []
        v['e'] = (old + self.vectors(clip, fps))[-30:]
        v['clips'] = [*v.get('clips', []), [pack(clip), float(fps)]][-10:]
        v['n'], v['version'] = v.get('n', 0) + 1, self.version
        self.save()
        return v['n']

    # ---- recordings for the training

    def take(self, one, source):
        s, _, _, e = bounds(one, FPS)
        with self.rec.lock:
            v = self.rec.clf.embed(one, [(s, max(e, s + 3))])[0].round(3).tolist()
        return dict(id=uuid.uuid4().hex[:8], clip=pack(one), seconds=round((e - s + 1) / FPS, 2), source=source, v=v, version=self.version)

    def add_take(self, name, clip, fps, english=None, urdu=None, kind='word', known=False, source='camera'):
        """One more recording of a sign or a sentence -> its entry. It is used after the next training."""
        name = name if known else ' '.join(str(name).split())[:60]
        if not name:
            raise ValueError('Please type what you want to teach.')
        one = movement(clip, fps)
        with self.lock:
            v = self.d.setdefault(name, dict(english=english or name, urdu=urdu or name, known=known))
            if 'takes' not in v:
                v.update(takes=[], id=uuid.uuid4().hex[:8])
            v['kind'] = 'sentence' if kind == 'sentence' else 'word'
            if urdu:
                v['urdu'] = urdu
            v['takes'] = [*v['takes'], self.take(one, source)][-MOST:]
            self.save()
        return v

    def drop_take(self, name, number):
        """number: the id of the recording"""
        with self.lock:
            v = self.d.get(name, {})
            v['takes'] = [t for t in v.get('takes', []) if t['id'] != number]
            self.save()

    def remove(self, name):
        with self.lock:
            self.d.pop(name, None)
            self.save()
            self.apply()

    def save(self):
        self.kept.write(self.d)
        self.sync()

    # ---- the training

    def lessons(self):
        return {name: v for name, v in self.d.items() if v.get('takes')}

    def start(self):
        """Trains all signs and sentences of the user together, in the background. self.job tells how far it is."""
        with self.lock:
            if self.job['state'] == 'training':
                return self.job
            chosen = {name: (v['id'], v['kind'], v.get('known'), list(v['takes'])) for name, v in self.lessons().items()}
            if not chosen:
                raise ValueError('There is no recording to train with yet.')
            self.job = dict(state='training', step=0, steps=0, names=list(chosen), curve=[])
        threading.Thread(target=self.run, args=(chosen, self.job), daemon=True).start()
        return self.job

    def run(self, chosen, job):
        def tell(step=None, steps=0, loss=0, right=0):
            if step:
                job.update(step=step, steps=steps, loss=round(loss, 3), right=round(right, 3))
                if step % 5 == 0:
                    job['curve'].append([step, round(loss, 3), round(right, 3)])
            return bool(job.get('stop'))

        try:
            clf = self.rec.clf
            lessons = [
                Lesson(name if known else 'my:' + name, kind, [(unpack(t['clip']), FPS) for t in takes])
                for name, (_, kind, known, takes) in chosen.items()
            ]
            saved = train(clf.nets, Past(PAST, self.version), lessons, tell)
            if saved is None:
                job['state'] = 'stopped'
                return
            saved.update(
                version=self.version,
                ids=[c[0] for c in chosen.values()],
                takes=[[t['id'] for t in c[3]] for c in chosen.values()],
                curve=job['curve'],
            )
            with self.lock:
                self.saved = saved
                for f in self.files:
                    try:
                        f.parent.mkdir(parents=True, exist_ok=True)
                        torch.save(saved, f.with_suffix('.new'))
                        os.replace(f.with_suffix('.new'), f)
                    except OSError:  # the project may lie in a folder that is read-only
                        if f is self.files[0]:
                            raise
                self.apply()
                for name in chosen:
                    if name in self.d:
                        self.d[name]['trained'] = True
                self.kept.write(self.d)
            job['state'] = 'done'
        except Exception as e:
            job.update(state='failed', message=str(e) if isinstance(e, ValueError) else f'{type(e).__name__}: {e}')

    def stop(self):
        self.job['stop'] = True

    def load(self):
        f = next((f for f in self.files if f.exists()), None)
        if f:
            try:
                saved = torch.load(f, map_location='cpu', weights_only=True)
                self.saved = saved if saved.get('version') == self.version else None
            except Exception:  # a damaged file: the recordings are still there, so it can be trained again
                self.saved = None
        self.apply()

    def apply(self):
        """Hands the trained layers to the recogniser, without the signs that were deleted since."""
        tuned = None
        if self.saved:
            ids = {('' if v.get('known') else 'my:') + name: v.get('id') for name, v in self.d.items() if v.get('takes')}
            off = {n for n, i in zip(self.saved['names'], self.saved['ids']) if ids.get(n) != i}
            if off < set(self.saved['names']):
                tuned = Tuned(self.rec.clf.nets, self.saved)
                tuned.off = off
        with self.rec.lock:
            self.rec.clf.tune(tuned)

    def forgotten(self):
        """Signs that were trained before, but not with these networks."""
        return any(v.get('trained') and self.state(name, v) == 'new' for name, v in self.lessons().items())

    def waiting(self):
        """Is there something that the networks have not learned yet?"""
        return any(self.state(name, v) != 'trained' for name, v in self.lessons().items())

    def state(self, name, v):
        """'new': not trained yet. 'changed': trained, but with other recordings. 'trained'"""
        s, name = self.saved, name if v.get('known') else 'my:' + name
        if not s or name not in s['names'] or s['ids'][s['names'].index(name)] != v['id']:
            return 'new'
        return 'trained' if s['takes'][s['names'].index(name)] == [t['id'] for t in v['takes']] else 'changed'

    # ---- for the pages

    def listing(self):
        """Everything the user has added, without the points of the recordings."""
        out = []
        for name, v in self.d.items():
            o = dict(name=name, english=v['english'], urdu=v['urdu'], known=bool(v.get('known')), examples=v.get('n', 0))
            if v.get('takes'):
                o.update(kind=v['kind'], state=self.state(name, v), takes=self.takes(v))
                full = name if v.get('known') else 'my:' + name
                if o['state'] != 'new':
                    i, c = self.saved['names'].index(full), self.saved['check']
                    like = [(self.rec.clf.labels[j], x) for j, x in c['like'][i] if self.rec.clf.labels[j] != name]
                    o['check'] = dict(own=c['own'][i], like=[x for x in like if x[0][0] != '<'][:1])
            if v.get('takes') or v.get('n'):
                out.append(o)
        return out

    def takes(self, v):
        """seconds, source, a small drawing of the movement, and odd: it does not look like the others."""
        e = np.array([t['v'] for t in v['takes']])
        like = e @ e.T if len({len(t['v']) for t in v['takes']}) == 1 else np.ones((len(e), len(e)))
        middle = [np.median(np.delete(row, i)) if len(e) > 1 else 1 for i, row in enumerate(like)]
        best = max(middle)
        out = []
        for t, m in zip(v['takes'], middle):
            if 'path' not in t:
                t['path'] = drawing(unpack(t['clip']))
            odd = bool(m < ODD and (m < best or len(e) == 2))
            out.append(dict(id=t['id'], seconds=t['seconds'], source=t['source'], path=t['path'], odd=odd))
        return out


def drawing(clip):
    """The way of both hands as two lines, in shoulder widths from the middle of the shoulders."""
    w, up = wrists(clip), activity(clip, FPS)[1] & (clip['seen'] > 0)
    out = []
    for k in (0, 1):
        q = w[up[:, k], k]
        q = q[np.linspace(0, len(q) - 1, min(len(q), 40)).astype(int)] if len(q) > 1 else q[:0]
        out.append([[round(float(x), 2), round(float(-y), 2)] for x, y in q])
    return out
