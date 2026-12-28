"""Training on this computer: the networks learn the signs and sentences of the user.

The big training (training/3_train.py) takes 18 to 94 minutes for each network. A new sign needs one to two minutes, because the
training only goes on from there. This is called fine-tuning.

1. The lower layers (the convolutions) stay as they are. They already know how hands move.
2. The upper layers (attention, summary, vector) are copied, and the copy learns. Every taught sign is a new class.
3. Each batch shows the network
     the user's recordings, a little different every time    -> the new sign
     old recordings of the dictionary (models/past.npz)      -> their old signs, so that nothing is forgotten
     parts of the user's recordings                          -> not the new sign: "I" alone is not "I love you"
     recordings with one piece exchanged, or in wrong order  -> not the new sign: "I love tea" is not "I love you"
4. The copy only decides about the taught signs. All others are still named by the networks that were tested, so the results
   in the report stay true.
5. For a single sign, the movement is also compared with the user's recordings, and the mean of both answers counts. For a
   sentence this would do harm: "I love you" and "I love tea" look alike when they are only compared.
"""

import copy
import hashlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .compose import at_fps
from .decode import LESS
from .features import features, resample
from .landmarks import bounds
from .variations import another_camera, movement, one_view

STEPS = 200  # batches of 128 samples
RATE = 5e-4
VIEWS, PARTS = 24, 10  # changed versions, and parts, of every recording of the user
SHARES = dict(mine=36, part=12, old=44, old_part=12, wrong=24)  # samples in a batch
HOLD = 2.0  # how strongly the vectors of the old signs are held in their place
KEEP = 0.97  # running mean of the weights
LENGTH = 0.7, 1.7  # a movement can be this much shorter (without the way up and down) or longer than the recordings
LEARNS = ('pos', 'at.', 'ln.', 'att.', 'e.')  # the layers that are trained
SURE = dict(word=0.3, sentence=0.5)  # a taught sign needs this probability
FPS = 20.0


def moves(clips):
    """Does the sign move? A part of a sign that is only held, such as a letter, is still the sign."""
    travel = []
    for clip, fps in clips:
        _, a, b, _ = bounds(clip, fps)
        travel.append(movement(clip, int(a), int(b)))
    far, change = np.median(travel, 0)
    return bool(far > 0.30 or change > 0.13)


class Lesson:
    """One sign or sentence that the user has recorded. name: 'my:...', or a sign of the dictionary."""

    def __init__(self, name, kind, clips):
        self.name, self.kind = name, kind
        self.clips = [(at_fps(clip, fps, FPS), FPS) for clip, fps in clips]
        self.whole = kind == 'sentence' or moves(self.clips)  # only the whole movement counts
        cuts = [bounds(clip, fps) for clip, fps in self.clips]
        self.seconds = [(e - s) / FPS for s, _, _, e in cuts]
        self.core = [(b - a) / FPS for _, a, b, _ in cuts]  # without the way up and down

    def limits(self):
        """Shortest and longest movement that can be this sign, in seconds."""
        low, high = min(self.core) * LENGTH[0], max(self.seconds) * LENGTH[1]
        return (low, high) if self.whole else (0.0, max(3.0, high))

    def samples(self, rng):
        """What the networks see -> (versions of the whole sign, parts of it)."""
        good, parts = [], []
        for clip, fps in self.clips:
            limits = s, a, b, e = bounds(clip, fps)
            good.append(tensors([resample(clip, s, e), resample(clip, a, b)]))
            good.append(another_camera(*tensors([one_view(clip, limits, fps, rng) for _ in range(VIEWS)])))
            for _ in range(PARTS if self.whole else 0):
                size = rng.uniform(0.2, 0.75)
                at = rng.choice([0, 1 - size, rng.uniform(0, 1 - size)])  # the beginning, the end, or anything between
                first = s + at * (e - s)
                parts.append(resample(clip, first, max(first + 3, first + size * (e - s))))
        return torch.cat([features(*x) for x in good]), features(*tensors(parts)) if parts else None

    def examples(self):
        """Every recording as it is, with and without the way up and down. Later movements are compared with these."""
        cuts = [(clip, *bounds(clip, fps)) for clip, fps in self.clips]
        half = lambda s, a, b, e: (s + 0.5 * (a - s), e - 0.5 * (e - b))
        return features(*tensors([resample(c, *q) for c, s, a, b, e in cuts for q in ((s, e), (a, b), half(s, a, b, e))]))


def version(nets):
    """A name for these networks: vectors and layers made with other networks are of no use."""
    return hashlib.sha1(b''.join(n.w.detach().numpy().tobytes() for n in nets)).hexdigest()[:10]


def tensors(views):
    return [torch.from_numpy(np.stack(x).astype('f4')) for x in zip(*views)]


@torch.inference_mode()
def lower(net, x):
    return torch.cat([net.lower(x[i : i + 64]) for i in range(0, len(x), 64)]).clone()


@torch.inference_mode()
def vectors(net, y):
    """What the lower layers say -> vectors of length 1."""
    return torch.cat([F.normalize(net.upper(y[i : i + 256]), dim=1) for i in range(0, len(y), 256)]).clone()


class Past:
    """Old recordings, as they leave the lower layers of each network. Written by training/12_teach.py."""

    def __init__(self, path, version):
        with np.load(path) as f:
            if str(f['version']) != version:
                raise ValueError('models/past.npz belongs to other networks. Run training/12_teach.py past.')
            self.x = [torch.from_numpy(f[f'x{k}'] * f[f's{k}']).float() for k in (0, 1)]
            self.y, self.test = f['y'].astype('i8'), f['test'] > 0  # -1: a part of a sign. test: kept for the final check
        self.old, self.part = (np.flatnonzero(ok & ~self.test) for ok in (self.y >= 0, self.y < 0))


def learn(net, past, mine, parts, wrong_from, steps, seed, tell):
    """Trains the upper layers of one network and returns the changed copy.

    mine, parts: for every lesson its samples behind the lower layers. wrong_from: the lessons of which wrong versions are made.
    """
    rng, old = np.random.default_rng(seed), len(net.w)
    torch.manual_seed(seed)
    with torch.no_grad():
        first = [F.normalize(F.normalize(net.upper(m[:2]), dim=1).mean(0), dim=0) for m in mine]
        weights = torch.cat([F.normalize(net.w, dim=1), torch.stack(first)])
        place = F.normalize(torch.cat([net.upper(past[0][i : i + 512]) for i in range(0, len(past[0]), 512)]), dim=1)
    new = copy.deepcopy(net)
    new.stem = new.body = None
    new.w = nn.Parameter(weights.clone())
    new.train()
    new.en.eval()
    new.dp.p = 0.1
    learning = {k: p for k, p in new.named_parameters() if k == 'w' or k.startswith(LEARNS)}
    for p in new.parameters():
        p.requires_grad = False
    for p in learning.values():
        p.requires_grad = True
    adam = torch.optim.AdamW(learning.values(), lr=RATE, weight_decay=0.01)
    pace = torch.optim.lr_scheduler.OneCycleLR(adam, RATE, total_steps=steps + 1, pct_start=0.15)
    mean = {k: p.detach().clone() for k, p in learning.items()}
    x, answers, old_rows, part_rows = past
    pick = lambda groups, n: [groups[i][rng.integers(len(groups[i]))] for i in rng.integers(len(groups), size=n)]
    some = [p for p in parts if p is not None]
    for step in range(1, steps + 1):
        which = rng.integers(len(mine), size=SHARES['mine'])
        a = torch.stack([mine[i][rng.integers(len(mine[i]))] for i in which])
        rows, rest = rng.choice(old_rows, SHARES['old']), rng.choice(part_rows, SHARES['old_part'])
        wrong = []
        if some:
            wrong += pick(some, SHARES['part'])
            for n, y in enumerate(pick([mine[i] for i in wrong_from], SHARES['wrong'])):
                if n % 4 == 3:  # wrong order
                    y = torch.roll(y, int(rng.integers(3, 6)), 0)
                else:  # one piece comes from another sign
                    size = int(rng.integers(2, 5))
                    at = int(rng.integers(0, len(y) + 1 - size))
                    y = y.clone()
                    y[at : at + size] = x[int(rng.choice(old_rows))][at : at + size]
                wrong.append(y)
        batch = torch.cat([a, x[rows], x[rest], *([torch.stack(wrong)] if wrong else [])])
        e = F.normalize(new.upper(batch), dim=1)
        z = new.scale * e @ F.normalize(new.w, dim=1).T
        n, m = len(a) + len(rows), len(a) + len(rows) + len(rest)
        right = torch.cat([torch.from_numpy(which) + old, torch.from_numpy(answers[rows])])
        loss = F.cross_entropy(z[:n], right, label_smoothing=0.1)
        loss = loss + HOLD * (1 - (e[len(a) : m] * place[np.concatenate([rows, rest])]).sum(1)).mean()
        if wrong:  # these are only not the new sign. What else they could be is left open
            loss = loss - torch.log(1 - z[m:].softmax(1)[:, old:].sum(1).clamp(max=1 - 1e-5)).mean()
        adam.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(learning.values(), 2.0)
        adam.step()
        pace.step()
        with torch.no_grad():
            for k, p in learning.items():
                mean[k].mul_(KEEP).add_(p, alpha=1 - KEEP)
        if tell(step, float(loss.detach()), float((z[: len(a)].argmax(1) == right[: len(a)]).float().mean())):
            return None  # stopped by the user
    with torch.no_grad():
        for k, p in learning.items():
            p.copy_(mean[k])
    return {k: p.detach().half() for k, p in learning.items()}


class Tuned:
    """The trained copies of the upper layers. They answer one question: is this one of the signs the user has taught?"""

    def __init__(self, nets, saved):
        self.saved, self.names, self.first, self.old = saved, list(saved['names']), nets, len(nets[0].w)
        self.low, self.high = np.array(saved['limits'], float).reshape(-1, 2).T
        self.kinds, self.nets = saved['kinds'], []
        for net, state in zip(nets, saved['networks']):
            new = copy.deepcopy(net)
            new.stem = new.body = None
            new.w = nn.Parameter(state['w'].float())
            new.load_state_dict({k: v.float() for k, v in state.items()}, strict=False)
            self.nets.append(new.eval())
        self.off = set()  # taught signs that the user has deleted
        self.sure = np.array([SURE[kind] for kind in self.kinds])
        self.words = [i for i, kind in enumerate(self.kinds) if kind == 'word']

    def wanted(self):
        return np.array([n not in self.off for n in self.names])

    def __call__(self, k, y, e):
        """Network k, what its lower layers say about some pieces, and their vectors -> probability of every taught sign."""
        p = self.trained(k, y)
        if self.words:
            p[:, self.words] = (p[:, self.words] + self.compared(k, e)) / 2
        return p

    def compared(self, k, e):
        """The same for the single signs, only by comparing with the recordings of the user."""
        n = self.first[k]
        like = [(e @ self.saved['examples'][k][i].float().T).amax(1) - LESS for i in self.words]
        z = torch.cat([e @ F.normalize(n.w, dim=1).T, torch.stack(like, 1)], 1)
        return (n.scale * z).softmax(1)[:, self.old :]

    def trained(self, k, y):
        """The same from the trained copy alone."""
        n = self.nets[k]
        e = torch.cat([F.normalize(n.upper(y[i : i + 128]), dim=1) for i in range(0, len(y), 128)])
        return (n.scale * e @ F.normalize(n.w, dim=1).T).softmax(1)[:, self.old :]

    def agreed(self, p, seconds=None):
        """p: the mean of both networks. What is not certain enough does not count, and the dictionary is asked instead.
        seconds: how long the pieces are. A movement that is much too short or too long is not the sign."""
        ok = (p.numpy() >= self.sure) & self.wanted()
        if seconds is not None:
            seconds = np.asarray(seconds)[:, None]
            ok &= (seconds >= self.low) & (seconds <= self.high)
        return p * torch.from_numpy(ok)


def train(nets, past, lessons, tell=lambda **news: False, steps=None, seed=1):
    """Trains both networks with all lessons -> what Tuned() needs, or None if tell() has said stop.

    tell(step, steps, loss, right): is called after every step. right: share of the user's samples that were named correctly.
    """
    steps = steps or STEPS + 10 * min(20, len(lessons) - 1)
    rng = np.random.default_rng(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    seen = [lesson.samples(rng) for lesson in lessons]
    whole = [i for i, lesson in enumerate(lessons) if lesson.whole]
    news = {}

    def job(k):
        mine = [lower(nets[k], good) for good, _ in seen]
        parts = [None if p is None else lower(nets[k], p) for _, p in seen]

        def said(step, loss, right):
            news[k] = loss, right
            loss, right = np.mean(list(news.values()), 0)
            return tell(step=step, steps=steps, loss=float(loss), right=float(right)) if k == 0 else tell()

        return learn(nets[k], (past.x[k], past.y, past.old, past.part), mine, parts, whole, steps, seed + k, said)

    with ThreadPoolExecutor(len(nets)) as pool:
        states = list(pool.map(job, range(len(nets))))
    if any(s is None for s in states):
        return None
    shown = [lesson.examples() for lesson in lessons]
    saved = dict(
        examples=[[vectors(net, lower(net, x)).half() for x in shown] for net in nets],
        names=[lesson.name for lesson in lessons],
        kinds=[lesson.kind for lesson in lessons],
        limits=[lesson.limits() for lesson in lessons],
        networks=states,
    )
    saved['check'] = check(Tuned(nets, saved), past, seen, nets)
    return saved


@torch.inference_mode()
def check(tuned, past, seen, nets):
    """After the training: does the network know the new signs, and has it left the old ones in peace?

    old: share of recordings that were not used for the training and that are now taken for a taught sign
    own: for every lesson, how sure the network is of the recordings themselves
    like: for every lesson, the sign of the dictionary that comes closest to it, and how close (0 to 1)
    """
    rows = np.flatnonzero(past.test)
    ask = lambda k, y: tuned(k, y, vectors(nets[k], y))
    p = sum(ask(k, past.x[k][rows]) for k in range(len(nets))) / len(nets)
    own, like = [], []
    for i, (good, _) in enumerate(seen):
        pure = torch.cat([good[n : n + 1] for n in range(0, len(good), VIEWS + 2)])
        y = [lower(net, pure) for net in nets]
        own.append((sum(ask(k, v)[:, i] for k, v in enumerate(y)) / len(nets)).tolist())
        closest = 0
        for k, (net, v) in enumerate(zip(nets, y)):
            closest = closest + (F.normalize(net.upper(v), dim=1) @ F.normalize(net.w, dim=1).T).mean(0) / len(nets)
        at = closest.argsort(descending=True)[:3]
        like.append([(int(j), round(float(closest[j]), 3)) for j in at])
    return dict(tests=len(rows), taken=int((tuned.agreed(p) > 0.5).any(1).sum()), own=own, like=like)
