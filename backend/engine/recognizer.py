"""The recogniser used by the website, video uploads and the meeting extension."""

import json
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch

from .decode import CERTAINTY, NONE, Classifier, Recording, listen, read
from .landmarks import activity, bounds, canonical, gone, leaning, mirrored, recordings
from .model import SignNet, faster
from .own import UserNames, UserSigns

ROOT = Path(__file__).resolve().parents[2]
RARE = 0.2  # in 'everyday' mode every other sign needs five times the evidence


def uniform(pose, hands, metric, t, fps):
    """Frames with uneven timestamps (seconds) -> evenly spaced frames. A hand is never blended with 'not visible'."""
    pose, hands, metric, t = map(np.asarray, (pose, hands, metric, t))
    n = max(2, int(round((t[-1] - t[0]) * fps)) + 1)
    u = t[0] + np.arange(n) / fps
    after = np.clip(np.searchsorted(t, u), 1, len(t) - 1)
    before = after - 1
    w = ((u - t[before]) / np.maximum(t[after] - t[before], 1e-6)).clip(0, 1).astype(np.float32)
    near = np.where(w < 0.5, before, after)
    seen = np.abs(hands).sum((2, 3)) > 0
    both = seen[before] & seen[after] & ((t[after] - t[before]) < 0.4)[:, None]
    body = np.abs(pose[:, 11]).sum(-1) > 0
    body = (body[before] & body[after])[:, None, None]

    def hand(x):
        k = w[:, None, None, None]
        return np.where(both[..., None, None], x[before] * (1 - k) + x[after] * k, x[near])

    k = w[:, None, None]
    return np.where(body, pose[before] * (1 - k) + pose[after] * k, pose[near]), hand(hands), hand(metric)


class Recognizer:
    FPS = 20.0

    def __init__(self, models=None, threads=2, networks=None, own=None):
        """networks: files to use in place of those named in models/recognizer.json (training/5_words.py needs this)
        own: folder with the signs and names of the user. Without it nothing of the user is read or stored, so the
        measured results in training/ never depend on what somebody has taught the app.
        """
        torch.set_num_threads(threads)
        self.lock = threading.RLock()
        self.dir = Path(models or ROOT / 'models')
        cfg = json.loads((self.dir / 'recognizer.json').read_text(encoding='utf-8'))
        nets = []
        for f in networks or [self.dir / f for f in cfg['networks']]:
            c = torch.load(f, map_location='cpu', weights_only=True)
            net = SignNet(**c['cfg'])
            net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in c['state'].items()})
            nets.append(faster(net))
            labels = c['labels']
        self.skip = set(cfg.get('skip', ()))
        self.params = cfg.get('decoder', {})
        self.clf = Classifier(nets, labels, cfg.get('temperature', 1.0))
        self.lm = Bigram(ROOT / 'data' / 'language_model.json')
        f = ROOT / 'data' / 'vocabulary.json'
        v = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
        self.everyday, self.spelling = v.get('everyday', []), v.get('spelling', [])
        self.clf.short.update(self.spelling)
        self.group = v.get('same_sign', {})
        self.set_mode('everyday' if self.everyday else 'full')
        files = [(Path(own) / f, ROOT / 'data' / f) if own else (None, None) for f in ('my_signs.json', 'my_names.json')]
        self.user, self.user_names = UserSigns(self, *files[0]), UserNames(self, *files[1])

    @property
    def labels(self):
        return [x for x in self.clf.labels if x != NONE and x not in self.skip]

    def set_mode(self, mode, signs=()):
        """Which signs to look for.

        everyday  all signs, but inside a sentence those of everyday life are preferred
        full      all signs alike
        spelling  only single letters and numbers
        custom    only the given signs
        """
        only = {'spelling': self.spelling, 'custom': signs}.get(mode)
        common = set(self.labels if mode == 'full' else self.everyday)
        weight = {x: 1.0 if x in common else RARE for x in self.labels}
        with self.lock:
            self.mode = mode
            self.clf.prefer({**weight, **{x: 0.0 for x in self.skip}}, only)

    def order(self, a, b):
        """Language model of sign order. It has nothing to say about spelled words."""
        return 0.0 if self.mode in ('spelling', 'custom') else self.lm(a, b)

    def clip(self, pose, hands, metric, t, aspect, fps=None, rest=None):
        fps = fps or self.FPS
        c = canonical(*uniform(pose, hands, metric, t, fps), aspect)
        if c is not None and rest is not None:
            c['rest'] = np.asarray(rest, np.float32)
        if c is not None:
            c['gone'] = gone(c, fps)
        return c, fps

    def sides(self, clip, fps, hand='auto'):
        """The clip as it is, its mirror image, or both.

        The dictionary was recorded by right-handed people, so a left-handed signer (or a mirrored video) is read through
        a mirror. A few signs (giraffe, grape, sin) are made with the left hand by everybody: when only the left hand signs,
        both readings are tried, and the mirrored one is taken unless it is worse by more than `doubt`.
        """
        if hand == 'right':
            return [(False, clip)]
        if hand == 'left':
            return [(True, mirrored(clip))]
        left, right = leaning(clip, fps)
        return [(False, clip), (True, mirrored(clip))] if left > 0.35 and left > 2.5 * right else [(False, clip)]

    def listen(self, clip, fps, hand='auto', doubt=0.3, before=None, heard=None):
        """One recording -> what the network says about it, for read(). heard: see decode.listen()"""
        if clip is None:
            return Recording()
        best, heard = None, {} if heard is None else heard
        for left, c in self.sides(clip, fps, hand):
            with self.lock:
                rec = listen(self.clf, c, fps, self.params, heard.setdefault(left, {}))
                rec.left = left
                words = ()
                if hand == 'auto':
                    words = read([rec], self.order, self.params, False, before, self.names)[0][0]
            quality = sum(w['chance'] * (w['end'] - w['start']) for w in words) / max(1, activity(c, fps)[0].sum())
            if best is None or words and quality > best[0] - doubt:
                best = quality, rec
        return best[1]

    def read(self, recordings, sure=True, before=None):
        """Recordings of one sentence -> (words of each recording, readings to carry on from)."""
        words, end = read(recordings, self.order, self.params, sure, before, self.names)
        single = sum(map(len, words)) == 1 and (not before or before[0][1] is None)
        if single and not any(r.fixed for r in recordings):  # one sign so far: no preference for everyday signs
            again = read([r.alone or r for r in recordings], self.order, self.params, sure)[0]
            words = again if sum(map(len, again)) == 1 else words
        for rec, w in zip(recordings, words):
            for x in w:
                x['alternatives'] = x['alternatives'][:3]
                if getattr(rec, 'left', False):
                    x['left'] = True
        return words, end

    def sentence(self, clip, fps, hand='auto', doubt=0.3, sure=True, before=None, heard=None):
        """Continuous signing in one clip -> list of recognised signs."""
        return self.read([self.listen(clip, fps, hand, doubt, before, heard)], sure, before)[0][0]

    def video(self, clip, fps, hand='auto'):
        """A whole video -> its words. `clip` in a word is the number of its recording.

        It is read twice: like the live camera, with a new recording where the hands rest, and in one piece. The reading
        whose weakest word is more certain is taken.
        """
        up, n = activity(clip, fps)[0], max(1, int(0.2 * fps))
        if up[:n].all() or up[-n:].all():  # the hands never seem to rest: somebody sits at a desk
            clip = {**clip, 'gone': gone(clip, fps)}
        parts = recordings(clip, fps)
        rows, _ = self.read([self.listen(part, fps, hand) for _, part in parts])
        words = [
            {**w, 'start': w['start'] + first, 'end': w['end'] + first, 'clip': str(n)}
            for n, ((first, _), row) in enumerate(zip(parts, rows))
            for w in row
        ]
        if len(parts) == 1:
            return words
        whole = self.sentence(clip, fps, hand)
        weakest = lambda some: min((w['confidence'] for w in some), default=0)
        if weakest(whole) <= weakest(words):
            return words
        number = lambda w: sum(first <= (w['start'] + w['end']) / 2 for first, _ in parts) - 1
        return [{**w, 'clip': str(max(0, number(w)))} for w in whole]

    def chances(self, clip, fps, way='alone', hand='auto', doubt=0.3):
        """One sign on its own -> (probability of every sign, was it made with the left hand?).

        The sign is cut out in three ways, from the whole movement of the hands to its middle, and the mean counts.
        """
        if clip is None or activity(clip, fps)[0].sum() < max(3, 0.2 * fps):
            return None, False
        best = None
        silent = [i for i, name in enumerate(self.clf.names()) if name == NONE or name in self.skip]
        for left, c in self.sides(clip, fps, hand):
            s, a, b, e = bounds(c, fps)
            pieces = [(s, e), (s + 0.35 * (a - s), e - 0.35 * (e - b)), (a, b)]
            with self.lock:
                pieces = [q for q in pieces if q[1] - q[0] >= 3] or [(s, e)]
                p = self.clf(c, pieces, way, [(e - s) / fps] * len(pieces)).mean(0)
            p[silent] = 0
            if best is None or p.max() > best[0].max() - doubt:
                best = p, left
        return best

    def word(self, clip, fps, top=5, hand='auto', doubt=0.3, equal=False):
        """One sign on its own -> ranked candidates. equal: look through all signs, whatever the mode."""
        p, left = self.chances(clip, fps, 'all' if equal else 'alone', hand, doubt)
        if p is None:
            return []
        names = self.clf.names()
        ranked = [dict(label=names[i], confidence=float(p[i])) for i in np.argsort(-p)[:top]]
        return [{**x, 'left': True} if left else x for x in ranked]

    def likeness(self, clip, fps):
        """How much a recording resembles the pattern of each sign: {sign: cosine}, the mean of the networks.

        For the right sign this is 0.35 or more in 95 to 99% of the recordings of unknown people, and in about 30% for the
        guesses at a movement that means nothing.
        """
        s, a, b, e = bounds(clip, fps)
        pieces = [(s, e), (a, b), (s + 0.5 * (a - s), e - 0.5 * (e - b))]
        total = 0
        with self.lock, torch.inference_mode():
            for net, v in self.clf.embeddings(clip, [q for q in pieces if q[1] - q[0] >= 3] or [(s, e)]):
                total = total + (v @ torch.nn.functional.normalize(net.w, dim=1).T).amax(0)
        return dict(zip(self.clf.labels, (total / len(self.clf.nets)).tolist()))

    def kind(self, label):
        """Signs that are made with the same movement (9 and Q, fasting and hot) share one name."""
        return self.group.get(label, label)


class Bigram:
    """Small language model of sign order: how much more likely than chance (as a logarithm) one sign follows another.

    Pairs seen in the example sentences have their own score. All others are judged by word class and by how common the
    sign is.
    """

    def __init__(self, path):
        d = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else {}
        self.pairs, self.classes, self.class_of, self.words = (
            d.get(k, {}) for k in ('pairs', 'classes', 'class_of', 'words')
        )
        self.low, self.high = d.get('limit', (-9, 9))
        self.floor = d.get('floor', {})  # how bad a place can be. Small words such as 'for' have a lower floor
        self.score = lru_cache(1 << 17)(self.score)  # the search asks for the same pairs again and again

    def __call__(self, a, b):
        return self.score(a, b)

    def score(self, a, b):
        start = a is None
        a = a or '<s>'
        if f'{a} {b}' in self.pairs:
            return self.pairs[f'{a} {b}']
        kind = self.class_of.get(b)
        if kind is None:  # a sign the user taught
            return 0.0
        before = a if start else self.class_of.get(a, 'THING')
        score = self.classes.get(f'{before} {kind}', 0.0) + self.words.get(b, 0.0)
        return min(self.high, max(self.floor.get(kind, self.low), score))
