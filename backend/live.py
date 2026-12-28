"""Live camera session: frames -> landmarks -> signs -> sentence.

A recording ("turn") starts when a hand is raised and ends when both hands have rested for a moment. While it runs, the
growing clip is read again and again for the preview. When it ends, all recordings of the sentence are read together, so
that a later sign can still correct an earlier one. After a longer pause the sentence is finished.

To answer quickly, the reading starts as soon as the hands go down, and not only when the pause is over (`prepare`). If they
come up again, it is thrown away.

In the mode 'teach' nothing is read. The user says with Start and Stop where a recording for the training begins and ends.

Two threads work here. `run` tracks the hands in every picture. `pool` reads signs, and only the pool changes the sentence.
"""

import collections
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from .ai import likely, space
from .engine.decode import NONE, Recording, alone
from .engine.handshapes import gesture
from .engine.landmarks import AWAY, DESK, GUESS, LOW, NEAR, leaning, mirrored
from .language.gloss_to_text import continues, repeats, single_en, single_ur, translate
from .language.lexicon import lex

TIPS = [0, 4, 8, 12, 16, 20]  # wrist and finger tips: enough to tell a quiet hand from one that spells
SOON = 0.18  # seconds with lowered hands after which the reading is prepared
MAYBE = 0.5  # a word between this certainty and `min_conf` is named beside the sentence: "Not sure: tea"
TAKE = 25  # seconds after which a recording for the training stops by itself
FITS, LIKELY = 0.35, 0.28  # likeness (recognizer.py) that a recording needs to be remembered, and to be offered as a guess
# gestures that everybody knows and the dictionary does not have (engine/handshapes.py). A thumbs up is the sign 'good'.
GESTURES = {'<ok>': ('OK', 'ٹھیک ہے'), '<wave>': ('Hello', 'السلام علیکم'), '<not-good>': ('Not good', 'اچھا نہیں')}
SHOWN = dict(thumb='good', down='<not-good>', ok='<ok>', wave='<wave>')


class Live:
    def __init__(self, rec, tracker, emit, ai=None):
        self.rec, self.tracker, self.emit, self.ai = rec, tracker, emit, ai
        # settings
        self.mode, self.target, self.teach, self.taking = 'sentence', None, None, False
        self.speaker, self.hand, self.overlay, self.auto_ai = 'm', 'auto', True, False
        self.rest = 0.55  # seconds with lowered hands that end a recording
        self.finish = 2.4  # seconds without signing that end a sentence
        self.min_conf = 0.7  # words above this certainty go into the sentence, others are offered as a question
        # the sentence: its recordings, the words, and which recordings the user or the AI has settled
        self.turns, self.words, self.fixed, self.readings = collections.OrderedDict(), [], set(), None
        self.open = {}  # recordings with a question nobody has answered: {recording: how many of its words are known}
        self.maybe = {}  # the unsure words of these recordings
        self.sid, self.last_word = uuid.uuid4().hex[:8], 0.0
        self.clips = collections.OrderedDict()  # the last recordings with their pictures, for the AI
        # where the hands rest, and which hand leads
        self.home, self.past = [None, None], [collections.deque(maxlen=90), collections.deque(maxlen=90)]
        self.left, self.retreat = 0, False
        self.sighted = [-1e9, -1e9]  # when each hand was last seen by the hand tracker
        # input
        self.queue, self.event, self.stop, self.dropped = collections.deque(maxlen=2), threading.Event(), False, 0
        self.times = collections.deque(maxlen=30)
        self.pool, self.busy = ThreadPoolExecutor(1), None
        self.clear_buffer()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    # ---- pictures come in

    def push(self, data, t=None):
        if len(self.queue) == 2:
            self.dropped += 1
        self.queue.append((data, time.monotonic() if t is None else t))
        self.event.set()

    def close(self):
        self.stop = True
        self.event.set()
        self.thread.join(3)
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.tracker.close()

    def clear_buffer(self):
        self.P, self.H, self.W, self.T, self.pictures = [], [], [], [], []
        self.active, self.raised, self.down, self.seen, self.last_try = False, 0, None, [], 0
        self.heard = {}  # what the network said about this recording so far
        self.early = None  # the reading that was prepared while the hands went down

    def run(self):
        while not self.stop:
            self.event.wait(0.25)
            self.event.clear()
            while self.queue and not self.stop:
                data, t = self.queue.popleft()
                try:
                    self.frame(data, t)
                except Exception as e:
                    self.fail(e)
                self.tick()  # also here: a camera that is faster than the tracker never leaves the queue empty
            self.tick()

    def fail(self, e):
        self.emit(dict(type='error', message=f'{type(e).__name__}: {e}'))

    def working(self):
        return self.busy is not None and not self.busy.done()

    def frame(self, data, t):
        """One picture: find the hands, decide whether somebody is signing, and keep what belongs to the recording."""
        img = data if isinstance(data, np.ndarray) else cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return
        t0 = time.perf_counter()
        h, w = img.shape[:2]
        self.aspect = w / h
        body, hands, metric = self.tracker(img)
        self.times.append(time.monotonic())
        ms = (time.perf_counter() - t0) * 1000
        ok = abs(body[11, :2]).sum() > 0 and body[11, 3] > 0.3 and body[12, 3] > 0.3
        up = self.hands_up(body, hands, t) if ok else [False, False]
        if self.mode == 'teach':
            self.film(body, hands, metric, t)
            self.emit({**self.track_message(body, hands, ok, up, ms), 'active': self.taking})
            return
        if any(up) or self.active or not self.T or t - self.T[-1] < 1:
            self.P.append(body)
            self.H.append(hands)
            self.W.append(metric)
            self.T.append(t)
            if any(up) or self.active:  # kept as JPEG: small in memory
                jpeg = cv2.imencode('.jpg', img)[1].tobytes() if isinstance(data, np.ndarray) else bytes(data)
                self.pictures.append((t, jpeg))
        self.raised = self.raised + 1 if any(up) else 0
        if not self.active:
            if self.raised >= 2 and ok:
                self.active, self.down = True, None
                self.retreat = any(q and q[1] for q in self.home)
                self.emit(dict(type='state', state='signing'))
            else:  # keep the last moment, the start of a sign is easily missed
                k = next((i for i, q in enumerate(self.T) if q > t - 0.6), 0)
                del self.P[:k], self.H[:k], self.W[:k], self.T[:k]
                self.pictures = [f for f in self.pictures if f[0] > t - 0.6]
        else:
            self.down = None if any(up) else (self.down or t)
            if self.down and t - self.down >= self.rest or t - self.T[0] > 22:
                self.end()
            elif self.down:
                ready = self.early and self.early['down'] == self.down
                if self.mode == 'sentence' and not ready and t - self.down >= SOON and len(self.T) > 5:
                    self.early = dict(down=self.down, start=self.T[0])
                    self.busy = self.pool.submit(self.prepare, self.early, self.recorded(), self.heard)
            elif self.mode == 'sentence' and not self.working() and t - self.last_try > 0.45 and t - self.T[0] > 0.7:
                self.last_try = t
                self.busy = self.pool.submit(self.preview, self.recorded(), self.heard)
        if self.overlay:
            self.emit(self.track_message(body, hands, ok, up, ms))

    def film(self, body, hands, metric, t):
        """A recording for the training: every picture between Start and Stop."""
        if self.taking:
            self.P.append(body)
            self.H.append(hands)
            self.W.append(metric)
            self.T.append(t)
            if t - self.T[0] > TAKE:
                self.stop_take()

    def stop_take(self):
        if self.taking:
            a, self.taking = self.recorded(), False
            self.clear_buffer()
            self.busy = self.pool.submit(self.keep_take, a, dict(self.teach or {}))

    def keep_take(self, a, teach):
        """teach: name, english, urdu, kind ('word' or 'sentence') and known (it is a sign of the dictionary)"""
        try:
            P, H, W, T, aspect, rest = a
            clip, fps = self.rec.clip(P, H, W, T, aspect, rest=rest) if len(T) > 5 else (None, 0)
            if clip is None:
                raise ValueError('I could not see you in this recording. Head, shoulders and hands should be in the picture.')
            clip = mirrored(clip) if self.hand == 'left' else clip
            name = str(teach.get('name', ''))
            known = bool(teach.get('known')) and name in self.rec.labels
            self.rec.user.add_take(name, clip, fps, teach.get('english'), teach.get('urdu'), teach.get('kind'), known)
            self.emit(dict(type='take', ok=True, name=name, mine=self.rec.user.listing()))
        except ValueError as e:
            self.emit(dict(type='take', ok=False, message=str(e)))
        except Exception as e:
            self.emit(dict(type='take', ok=False, message=f'{type(e).__name__}: {e}'))

    def recorded(self):
        return list(self.P), list(self.H), list(self.W), list(self.T), self.aspect, self.rests()

    def track_message(self, body, hands, ok, up, ms):
        """What the page draws on the camera picture."""
        point = lambda p: [round(float(p[0]), 4), round(float(p[1]), 4)]
        rate = (
            round((len(self.times) - 1) / max(1e-3, self.times[-1] - self.times[0]), 1) if len(self.times) > 3 else 0
        )
        m = dict(type='track', ok=bool(ok), up=up, active=self.active, ms=round(ms), fps=rate)
        if ok:
            m['body'] = [point(body[i]) for i in (0, 11, 12, 13, 14, 15, 16)]
        m['hands'] = [[point(p) for p in hands[k]] if abs(hands[k]).sum() > 0 else None for k in (0, 1)]
        return m

    # ---- are the hands raised, or do they rest?

    def hands_up(self, body, hands, t):
        c = (body[11, :2] + body[12, :2]) / 2
        width = max(1e-3, np.hypot((body[11, 0] - body[12, 0]) * self.aspect, body[11, 1] - body[12, 1]))
        at = [None, None]
        for k in (0, 1):
            q = None
            if abs(hands[k]).sum() > 0:
                q, self.sighted[k] = hands[k, TIPS, :2], t
            elif body[15 + k, 3] > 0.55:
                q = body[15 + k, None, :2]
            if q is not None:  # shoulder widths from the middle of the shoulders
                at[k] = np.stack([(q[:, 0] - c[0]) * self.aspect, c[1] - q[:, 1]], 1) / width
            self.past[k].append((t, at[k]))
        self.settle(t)
        # a hand that nobody has seen for a while and that is only guessed to be low: it rests on the desk
        lost = [q is not None and len(q) == 1 and t - self.sighted[k] > NEAR and q[0, 1] < DESK for k, q in enumerate(at)]
        up = [q is not None and bool(q[0, 1] > LOW) and not self.resting(k, q) for k, q in enumerate(at)]
        return [a and not b for a, b in zip(up, lost)]

    def quiet(self, k, t, hold):
        """Where hand k has been without moving for the last `hold` seconds. False: it moved. None: out of the picture."""
        h = self.past[k]
        if not h or h[0][0] > t - hold + 0.12:
            return False
        h = [(u, q) for u, q in h if u >= t - hold]
        v = [q for _, q in h if q is not None]
        if len(h) < 4:
            return False
        if len(v) < 0.6 * len(h) and not any(q[0, 1] > LOW for q in v):
            return None
        if next(u for u, q in h if q is not None) > t - 0.75 * hold:  # it has just come into the picture
            return False
        full = [q for q in v if len(q) > 1]
        sure = len(full) >= 0.6 * len(v)
        a = np.stack(full if sure else [q[:1] for q in v])
        span = np.percentile(a, 92, 0) - np.percentile(a, 8, 0)
        return np.median(a, 0) if span.max() < (0.10 if sure else 0.18) else False

    def settle(self, t):
        """Learn where this person rests the hands: low and quiet for a moment, or anywhere when nothing moves for longer."""
        for hold, high in ((0.9, False), (2.2, True)):
            a = [self.quiet(k, t, hold) for k in (0, 1)]
            if any(q is False for q in a) or not high and any(q is not None and q[0, 1] > -0.40 for q in a):
                continue
            self.home = [None if q is None else (q, bool(q[0, 1] > -0.40)) for q in a]
            if self.active and self.down is None:
                self.down = t - hold
            return

    def resting(self, k, q):
        if self.home[k] is None:
            return False
        h, high = self.home[k]
        if high and len(q) > 1 and len(h) > 1:  # a held hand signs again as soon as a finger moves
            return bool(np.linalg.norm(q - h, axis=1).max() < 0.17)
        return bool(np.linalg.norm(q[0] - h[0]) < (AWAY if len(q) > 1 else GUESS))

    def rests(self):
        return [[np.nan] * 2 if h is None or h[1] else h[0][0].tolist() for h in self.home]

    # ---- left-handed people

    def side(self):
        hand = self.hand if self.hand != 'auto' else 'left' if self.left > 1 else 'auto'
        return dict(hand=hand, doubt=0.3 if self.left >= 0 else -0.05)

    def learn_side(self, clip, fps, left):
        """Two one-handed signs that read well through the mirror: this person signs with the left hand."""
        a, b = leaning(clip, fps)
        if b > 0.35 and b > 2.5 * a:
            self.left = max(-2, self.left - (2 if self.left > 0 else 1))
        elif left and a > 0.35 and a > 2.5 * b:
            self.left = min(3, self.left + 1)

    # ---- while signing

    def preview(self, a, heard):
        try:
            P, H, W, T, aspect, rest = a
            clip, fps = self.rec.clip(P, H, W, T, aspect, rest=rest)
            r = self.rec.sentence(clip, fps, sure=False, before=self.readings, heard=heard, **self.side())
            n = next((i for i, x in enumerate(r) if i >= len(self.seen) or self.seen[i] != x['label']), len(r))
            self.seen = [x['label'] for x in r]
            if self.active:  # only signs that two readings in a row agree on
                self.foresee(r[:n])
        except Exception as e:
            self.fail(e)

    def foresee(self, signs):
        """Show what the sentence will probably be."""
        words = [self.word(x) for x in signs]
        text = render([*self.words, *words], self.speaker) if words else {}
        self.emit(dict(type='preview', words=words, english=text.get('english', ''), urdu=text.get('urdu', '')))

    def prepare(self, early, a, heard):
        """The hands are down: read the recording now. decide() uses the result if they stay down."""
        try:
            P, H, W, T, aspect, rest = a
            clip, fps = self.rec.clip(P, H, W, T, aspect, rest=rest)
            if clip is None:
                return
            turn = self.rec.listen(clip, fps, before=self.readings, heard=heard, **self.side())
            early.update(clip=clip, fps=fps, turn=turn)
            if self.early is early and self.active and not self.gesture(clip, fps, [])[0]:
                r = self.rec.read([turn], sure=False, before=self.readings)[0][0]
                self.foresee([x for x in r if x['label'] != NONE])
        except Exception as e:
            self.fail(e)

    # ---- the hands went down

    def end(self):
        a, pictures, heard = self.recorded(), self.pictures, self.heard
        early = self.early if self.early and self.early['down'] == self.down else None
        short = self.retreat and self.T[-1] - self.T[0] < 2.2  # maybe the hands only left a high resting place
        self.clear_buffer()
        self.emit(dict(type='state', state='thinking'))
        if len(a[3]) < 5:
            self.emit(dict(type='state', state='ready'))
        else:
            self.busy = self.pool.submit(self.decide, a, pictures, heard, short, early)

    def decide(self, a, pictures, heard, short=False, early=None):
        try:
            P, H, W, T, aspect, rest = a
            early = early if early and 'turn' in early else {}
            clip, fps = (
                (early['clip'], early['fps']) if early else self.rec.clip(P, H, W, T, aspect, rest=rest)
            )
            if clip is None:
                return
            cid = uuid.uuid4().hex[:8]
            self.clips[cid] = dict(
                frames=[x for _, x in pictures], seconds=T[-1] - T[0], clip=clip, fps=fps, box=space(P, aspect)
            )
            while len(self.clips) > 6:
                self.clips.popitem(last=False)
            if self.mode == 'practice':
                self.judge(cid, clip, fps)
            else:
                self.recognise(cid, clip, fps, T, heard, short, early.get('turn'))
        except ValueError as e:
            self.emit(dict(type='notice', message=str(e)))
        except Exception as e:
            self.fail(e)
        finally:
            self.emit(dict(type='state', state='ready'))

    def judge(self, cid, clip, fps):
        """Practice page: how high is the wanted sign on the list?"""
        r = self.rec.word(clip, fps, 8, equal=True, **self.side())
        same = lambda x: self.rec.kind(x['label']) == self.rec.kind(self.target)
        k = next((i for i, x in enumerate(r) if same(x)), None)
        c = r[k]['confidence'] if k is not None else 0.0
        best = [self.word(x) for x in r[:3]]
        self.emit(dict(type='practice', target=self.target, rank=k, confidence=c, best=best, clip=cid))

    def gesture(self, clip, fps, words):
        """A gesture that everybody knows -> (its sign, how sure). words: what the network has read here with certainty.

        Letters and numbers have the same hand shapes (6 is a thumbs up, F the OK ring), so nothing is changed while
        somebody spells or counts.
        """
        name, still = gesture(clip, fps)
        before = self.words[-1]['label'] if self.words else ''
        spells = before and before[0] != '<' and before[:3] != 'my:' and lex(before).cat in ('LET', 'ULET', 'NUM')
        if not name or self.rec.mode in ('spelling', 'custom') or spells:
            return None, 0
        own = any(x['label'][:3] == 'my:' for x in words)  # the user has taught this movement
        return (SHOWN[name], 0.9 if still else 0.75) if not own and (still or not words) else (None, 0)

    def recognise(self, cid, clip, fps, T, heard, short, turn=None):
        t0 = time.perf_counter()
        if self.mode == 'word':
            r = self.rec.word(clip, fps, **self.side())
            others = [(x['label'], x['confidence']) for x in r[1:4]]
            if r:
                second = next(
                    (x['confidence'] for x in r if self.rec.kind(x['label']) != self.rec.kind(r[0]['label'])), 0
                )
                sure = alone(r[0]['confidence'], second)
                r = [dict(r[0], confidence=sure, alternatives=others, t0=round(T[0], 3), t1=round(T[-1], 3))]
            turn = Recording(fixed=[x['label'] for x in r])
            good = [x for x in r if x['confidence'] >= self.min_conf]
        else:
            turn = turn or self.rec.listen(clip, fps, before=self.readings, heard=heard, **self.side())
            turn.clock = T[0]
            r = self.rec.read([turn], before=self.readings)[0][0]
            good = [x for x in r if x['confidence'] >= self.min_conf]
        shown, sure = self.gesture(clip, fps, good)
        if shown:
            others = [(x['label'], x['confidence']) for x in r if self.rec.kind(x['label']) != self.rec.kind(shown)]
            r = [dict(label=shown, confidence=sure, alternatives=others[:3], t0=round(T[0], 3), t1=round(T[-1], 3))]
            turn, good = Recording(fixed=signs_of(r)), r
        plain = signs_of(self.words)
        if plain and signs_of(good) and not continues(plain, signs_of(good)):
            self.finalise()  # a new sentence begins
        self.turns[cid] = turn
        if self.mode == 'word' or shown:
            self.fixed.add(cid)
            self.words += [self.word(dict(x, clip=cid)) for x in good]
            weak = [x for x in r if x not in good]
        else:
            r = self.reread().get(cid, [])
            good = [x for x in r if x['confidence'] >= self.min_conf]
            weak = [x for x in r if x['confidence'] < self.min_conf]
        self.learn_side(clip, fps, bool(r and r[0].get('left')))
        self.last_word = time.monotonic()
        if good:
            ms = round((time.perf_counter() - t0) * 1000)
            self.emit(dict(type='words', words=[self.word(x) for x in good], ms=ms, clip=cid))
            self.sentence()
        seconds = T[-1] - T[0]
        if not short and (weak or not good and seconds > 0.9 and self.moved(clip)):
            self.question(cid, clip, fps, weak, len(good))

    def question(self, cid, clip, fps, weak, known):
        """Not sure: ask which sign it was."""
        if weak:
            guesses = [(weak[0]['label'], weak[0]['confidence']), *weak[0]['alternatives']]
        else:
            guesses = [(x['label'], x['confidence']) for x in self.rec.word(clip, fps, 4, **self.side())]
        like = self.rec.likeness(mirrored(clip) if self.side()['hand'] == 'left' else clip, fps)
        guesses = [(label, c) for label, c in guesses if like.get(label, 1) >= LIKELY]  # no wild guesses
        guesses = [self.word(dict(label=label, confidence=c)) for label, c in guesses]
        ai = bool(self.ai and self.ai.status()['ready'])
        if cid in self.turns:
            self.open[cid] = known
            possible = {g['label'] for g in guesses}
            self.maybe[cid] = [self.word(x) for x in weak if self.unsure(x) and x['label'] in possible]
        self.last_word += 4  # leaves time to answer
        self.emit(dict(type='unknown', clip=cid, candidates=guesses, known=known, ai=ai))
        if self.maybe.get(cid):
            self.sentence()
        if self.auto_ai and self.ai:
            self.ask_ai(cid)

    def unsure(self, x):
        """Not certain enough for the sentence, but more likely right than wrong."""
        return MAYBE <= x['confidence'] < self.min_conf

    @staticmethod
    def moved(clip):
        """False when the hands were only noticed, but nothing was signed."""
        v = clip['seen'] > 0
        return any(v[:, k].sum() > 3 and np.ptp(clip['hand'][v[:, k], k][:, TIPS], 0).max() > 0.35 for k in (0, 1))

    # ---- the sentence

    def reread(self):
        """Read all recordings of the sentence together and put its words in order. Returns {recording: its words}."""
        labels = lambda cid: [w['label'] for w in self.words if w['clip'] == cid]
        settled = lambda cid: Recording(fixed=[x for x in labels(cid) if x[0] != '<'])
        turns = [settled(cid) if cid in self.fixed else turn for cid, turn in self.turns.items()]
        read, self.readings = self.rec.read(turns)
        read, words = dict(zip(self.turns, read)), []
        for cid, turn in self.turns.items():
            if cid in self.fixed:
                words += [w for w in self.words if w['clip'] == cid]
                continue
            shown = labels(cid)
            for x in read[cid]:  # frames -> moments on the clock of the camera
                x.update(clip=cid, t0=round(turn.clock + x.pop('start') / turn.fps, 3))
                x['t1'] = round(turn.clock + x.pop('end') / turn.fps, 3)
                if x['confidence'] >= (0.5 if x['label'] in shown else self.min_conf):
                    again = words and words[-1]['label'] == x['label'] and words[-1]['clip'] != cid
                    # the same sign made again
                    if again and (x['label'].startswith('my:') or not repeats(x['label'])):
                        words[-1]['confidence'] = max(words[-1]['confidence'], round(x['confidence'], 3))
                    else:
                        words.append(self.word(x))
        self.words = words
        for cid, known in list(self.open.items()):  # a later sign can explain an unclear one
            if len(labels(cid)) > known:
                del self.open[cid]
            elif cid in read and cid not in self.fixed:
                self.maybe[cid] = [self.word(x) for x in read[cid] if self.unsure(x) and x['label'] not in labels(cid)]
        return read

    def word(self, x):
        """A recognised sign as the page needs it."""
        label = x['label']
        o = dict(label=label, confidence=round(float(x['confidence']), 3))
        if label.startswith('my:'):
            v = self.rec.user.d.get(label[3:], {})
            o.update(english=v.get('english', label[3:]), urdu=v.get('urdu', label[3:]))
            if v.get('kind') == 'sentence':
                o['phrase'] = True
        elif label in GESTURES:
            o.update(zip(('english', 'urdu'), GESTURES[label]))
        else:
            q = lex(label)
            o.update(english=single_en(q), urdu=single_ur(q))
        if x.get('alternatives'):
            o['alternatives'] = [self.word(dict(label=a, confidence=b)) for a, b in x['alternatives']]
        o.update({k: x[k] for k in ('clip', 'start', 'end', 't0', 't1') if k in x})
        return o

    def sentence(self, final=False):
        r = render(self.words, self.speaker)
        note = gap([self.maybe.get(cid) for cid in self.open])
        self.emit(dict(type='sentence', id=self.sid, final=final, words=self.words, note=note, **r))

    def finalise(self):
        if self.words or any(self.maybe.get(cid) for cid in self.open):
            self.sentence(True)
        self.forget()

    def forget(self):
        self.turns.clear()
        self.fixed.clear()
        self.open.clear()
        self.maybe.clear()
        self.words, self.readings, self.sid = [], None, uuid.uuid4().hex[:8]

    def tick(self):
        """Finish the sentence after a longer pause."""
        if self.turns and not self.active and not self.working():
            if time.monotonic() - self.last_word > (self.finish if self.words else 8):
                self.busy = self.pool.submit(self.finalise)

    # ---- commands from the page or the extension

    def command(self, m):
        k = m.get('type')
        if k == 'mode':
            self.mode, self.target, self.teach = m.get('mode', 'sentence'), m.get('target'), m.get('teach')
            self.taking = False
            self.clear_buffer()
        elif k == 'take' and self.mode == 'teach':  # a recording for the training. do: start, stop or drop
            if m.get('do') == 'stop':
                self.stop_take()
            else:
                self.clear_buffer()
                self.taking = m.get('do') == 'start'
        elif k == 'options':
            for name, low, high in (('rest', 0.2, 8), ('finish', 0.2, 60), ('min_conf', 0.05, 0.99)):
                if name in m:
                    setattr(self, name, float(np.clip(m[name], low, high)))
            if m.get('speaker') in ('m', 'f'):
                self.speaker = m['speaker']
            if m.get('hand') in ('auto', 'right', 'left'):
                self.hand = m['hand']
            for name in ('auto_ai', 'overlay'):
                if name in m:
                    setattr(self, name, bool(m[name]))
        elif k == 'ask_ai':
            self.ask_ai(m.get('clip'))
        elif k == 'learn':
            self.pool.submit(self.learn, m)
        elif k in ('undo', 'clear', 'finish', 'replace', 'add', 'skip', 'use_ai', 'drop_ai'):
            if k == 'finish' and self.active:
                self.end()
            elif k == 'clear':
                self.clear_buffer()
            self.pool.submit(self.edit, k, m)

    def edit(self, k, m):
        """A change the user makes to the sentence. What the user has settled is not read again."""
        try:
            self.last_word = time.monotonic()
            if k == 'finish':
                self.finalise()
                return
            if k == 'clear':
                self.forget()
            elif k == 'undo' and self.words:
                self.fixed.add(self.words.pop()['clip'])
            elif k == 'replace' and self.words:
                i = int(m.get('index', -1))
                if -len(self.words) <= i < len(self.words):
                    clip = self.words[i]['clip']
                    self.words[i] = self.word(dict(label=str(m['label']), confidence=1.0, clip=clip))
                    self.fixed.add(clip)
            elif k == 'add':
                self.put(m.get('clip'), [self.word(dict(label=str(m['label']), confidence=1.0))], keep=True)
            elif k == 'skip':  # the movement was no sign
                self.open.pop(m.get('clip'), None)
            elif k in ('use_ai', 'drop_ai'):
                self.use_ai(m.get('clip'), k == 'use_ai')
            if self.words:
                self.reread()
            self.sentence()
        except Exception as e:
            self.fail(e)

    def learn(self, m):
        """The user told us what a recording shows: remember this way of making it.

        label: a sign of the dictionary. It is compared with this recording from now on. name: a word that the dictionary does
        not have, in English, and perhaps `urdu`. The recording is kept for the training on the page "Teach".
        A recording that does not look like the sign at all is only remembered when the user says so again (`sure`).
        Otherwise one wrong click would make Bayaan AI read this sign everywhere.
        """
        try:
            label, clip = str(m.get('label')), self.clips.get(m.get('clip'))
            name = ' '.join(str(m.get('name') or '').split())[:40]
            if not clip or not name and label not in self.rec.labels:
                self.emit(dict(type='notice', message='This recording is no longer available.'))
                return
            c, fps = clip['clip'], clip['fps']
            c = mirrored(c) if self.side()['hand'] == 'left' else c
            if name:
                v = self.rec.user.add_take(name, c, fps, name, str(m.get('urdu') or '')[:60])
                self.put(m['clip'], [self.word(dict(label='my:' + name, confidence=1.0))], keep=True)
                self.emit(dict(type='learned', label='my:' + name, english=name, takes=len(v['takes'])))
                self.sentence()
                return
            q = lex(label)
            if not m.get('sure') and self.rec.likeness(c, fps).get(label, 0) < FITS:
                self.emit(dict(type='doubt', label=label, clip=m['clip'], english=single_en(q), urdu=single_ur(q)))
                return
            n = self.rec.user.add(label, c, fps, single_en(q), single_ur(q))
            self.emit(dict(type='learned', label=label, english=single_en(q), examples=n))
        except ValueError as e:
            self.emit(dict(type='notice', message=str(e)))
        except Exception as e:
            self.fail(e)

    def put(self, cid, new, keep=False):
        """Settle a recording with the given words. keep: add them to its words instead of replacing these."""
        if cid not in self.turns:  # its sentence is finished already: start another one
            cid = cid or uuid.uuid4().hex[:8]
            self.turns[cid] = Recording(fixed=[])
        order = {c: i for i, c in enumerate(self.turns)}
        rest = [w for w in self.words if keep or w['clip'] != cid]
        at = next((i for i, w in enumerate(rest) if order[w['clip']] > order[cid]), len(rest))
        self.words = rest[:at] + [dict(w, clip=cid) for w in new] + rest[at:]
        self.fixed.add(cid)
        self.open.pop(cid, None)
        if not new:
            self.open[cid] = 0

    def ask_ai(self, cid):
        clip = self.clips.get(cid)
        if not clip or not self.ai:
            why = (
                'This recording is no longer available.'
                if self.ai
                else 'AI help is not set up. Open Settings to connect it.'
            )
            self.emit(dict(type='ai', clip=cid, ok=False, message=why))
            return
        self.emit(dict(type='ai_wait', clip=cid))
        self.last_word = time.monotonic() + 20

        def go():
            try:
                near = likely(self.rec, clip['clip'], clip['fps'], **self.side())
            except Exception:
                near = []
            before = [w['label'] for w in self.words if w['clip'] != cid]
            r = self.ai.recognise(clip['frames'], before, near, clip['box'], clip['seconds'])
            self.last_word = time.monotonic()
            clip['answer'] = r
            use = bool(r.get('ok') and r.get('signs') and r['level'] != 'low')
            self.emit(dict(type='ai', clip=cid, used=use, **r))
            if use:
                self.pool.submit(self.edit, 'use_ai', dict(clip=cid))

        threading.Thread(target=go, daemon=True).start()

    def use_ai(self, cid, on):
        """Put the AI's reading of a recording into the sentence, in place of what was recognised there, or take it back."""
        clip = self.clips.get(cid) or {}
        r = clip.get('answer') or {}
        if not r.get('signs'):
            return
        if on:
            clip['before'] = [w for w in self.words if w['clip'] == cid and not w.get('ai')]
            self.put(cid, [{**self.word(dict(label=x, confidence=r['confidence'])), 'ai': True} for x in r['signs']])
        else:
            self.put(cid, clip.get('before', []))


def gap(open):
    """What to say about signs that nobody has explained. If NOT gets lost, a sentence says the opposite of what was meant.

    open: for each of these recordings its unsure words. They are named, but they never become a part of the sentence.
    """
    unclear, words = sum(not w for w in open), [x for w in open for x in w or ()]
    english, urdu = [], []
    if words:
        english.append('Not sure: ' + ', '.join(w['english'] for w in words) + '.')
        urdu.append('یقین نہیں: ' + '، '.join(w['urdu'] for w in words) + '۔')
    if unclear:
        english.append('One sign was not clear.' if unclear == 1 else 'Some signs were not clear.')
        urdu.append('ایک اشارہ واضح نہیں تھا۔' if unclear == 1 else 'کچھ اشارے واضح نہیں تھے۔')
    return dict(english=' '.join(english), urdu=' '.join(urdu), maybe=bool(words)) if open else None


def signs_of(words):
    """The labels of some words without the gestures, which stand beside the sentence."""
    return [w['label'] for w in words if w['label'][0] != '<']


def render(words, speaker='m'):
    """Words of a sentence -> English and Urdu text. A gesture such as OK, and a sentence that the user has taught, stand on
    their own."""
    parts, group = [], []
    for w in [*words, None]:
        if w and w['label'] not in GESTURES and not w.get('phrase'):
            group.append(w)
            continue
        if group:
            parts.append(render_signs(group, speaker))
            group = []
        if w:
            en, ur = (x.strip() for x in GESTURES.get(w['label']) or (w['english'], w['urdu']))
            end = '!' if w['label'] == '<wave>' else '.'
            stop = lambda text, sign: text if text[-1:] in ('.', '!', '?', '۔', '؟') else text + sign
            ur = stop(ur, '!' if end == '!' else '۔')
            parts.append(dict(english=stop(en, end), urdu=ur, gloss=en.upper(), question=en[-1:] == '?'))
    if len(parts) == 1:
        return parts[0]
    text = lambda k: ' '.join(p[k] for p in parts if p[k])
    return dict(english=text('english'), urdu=text('urdu'), gloss=text('gloss'), question=any(p['question'] for p in parts))


def render_signs(words, speaker):
    """The same for signs. Signs taught by the user are inserted as names."""
    signs, names, last = [], {}, None
    for w in words:
        if last and w.get('clip') and w['clip'] != last:
            signs.append('|')  # the hands were lowered here
        last = w.get('clip') or last
        if w['label'].startswith('my:'):
            k = f'name{len(names)}'
            names[k] = w
            signs.append(k)
        else:
            signs.append(w['label'])
    r = translate(signs, speaker) if signs else dict(english='', urdu='', gloss='', question=False)
    for k, w in names.items():
        for f in ('english', 'urdu'):
            r[f] = re.sub(rf'(?i)\b(the |a |an )?{k}\b', lambda _: w[f], r[f])
        r['gloss'] = r['gloss'].replace(k.upper(), w['english'].upper())
    return r
