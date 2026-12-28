"""Step 3: train one network.

usage: python 3_train.py f1 --seed 21              learn from everybody (the delivered networks are f1 and f2, seed 22)
       python 3_train.py a2 --fold a --seed 11     leave out the people of group a, to test the network on them
       python 3_train.py a1 --fold a --seed 1 --front --rounds 40      the same with the front camera only

A network has 2.5 million weights and learns for 32 rounds. On a laptop with two processor cores and no graphics card
this takes 18 to 94 minutes.
"""

import argparse
import copy
import queue
import threading
import time

import numpy as np
import torch
import torch.nn.functional as F

from common import FOLDS, RUNS, low_priority, training_sets
from samples import Clips, Context, another_camera, one_view
from backend.engine.features import features
from backend.engine.model import SignNet

NONE = '<none>'  # the extra class for movements that are no sign
BATCH = 96
RATE = 3e-3  # size of the steps
NO_SIGN = 0.10  # share of the samples that show no sign
IN_SENTENCE = 0.35  # share of the others that show a sign inside a sentence


def make_sample(data, context, answers, i, rng):
    """One sample of recording i: (what the network sees, the right answer)."""
    fps = data.fps[i]
    if rng.random() < NO_SIGN:
        clip, bounds = context.no_sign(i, rng)
        return one_view(clip, bounds, fps, rng), answers[NONE]
    answer = answers[data.labels[i]]
    if rng.random() < IN_SENTENCE:
        clip, bounds = context.in_sentence(i, rng)
        return one_view(clip, bounds, fps, rng), answer
    if data.labels[i] in context.still and rng.random() < 0.25:
        held = context.held_sign(i, rng)
        if held:
            return one_view(*held, fps, rng), answer
    return one_view(data.clips[i], data.bounds[i], fps, rng), answer


def batches(data, context, answers, rounds, seed):
    """Batches from a second thread, so that the network never waits for them."""
    ready, per_round = queue.Queue(6), len(data) // BATCH

    def work():
        rng = np.random.default_rng(seed)
        for _ in range(rounds):
            order = rng.permutation(len(data))
            for n in range(per_round):
                chosen = order[n * BATCH : (n + 1) * BATCH]
                samples = [make_sample(data, context, answers, int(i), rng) for i in chosen]
                seen = [torch.from_numpy(np.stack(x)) for x in zip(*[s for s, _ in samples])]
                ready.put((seen, torch.tensor([a for _, a in samples])))

    threading.Thread(target=work, daemon=True).start()
    return ready, per_round


def test(net, names, answers):
    """First guess and first five guesses on whole clips of people the network has not seen."""
    out = {}
    for name in names:
        data = Clips([name])
        keep = [i for i in range(len(data)) if data.labels[i] in answers]
        views = [one_view(data.clips[i], data.bounds[i], data.fps[i], None, change=False) for i in keep]
        seen = [torch.tensor(np.stack(x)) for x in zip(*views)]
        right = np.array([answers[data.labels[i]] for i in keep])
        with torch.no_grad():
            parts = [net(features(*[x[k : k + 256] for x in seen])) for k in range(0, len(keep), 256)]
        p = torch.cat(parts).numpy()
        rank = (p > p[np.arange(len(right)), right][:, None]).sum(1)
        out[name] = [round(float((rank < k).mean()) * 100, 1) for k in (1, 5)]
    return out


def train(name, fold, seed, rounds, front, minutes):
    torch.manual_seed(seed)
    np.random.seed(seed)
    names = training_sets(fold, low_camera=not front)
    data = Clips(names)
    context = Context(data)
    labels = sorted(set(data.labels)) + [NONE]
    answers = {label: i for i, label in enumerate(labels)}
    print(f'{len(data)} recordings, {len(labels) - 1} signs, from {", ".join(names)}', flush=True)

    ready, per_round = batches(data, context, answers, rounds, seed)
    net = SignNet(len(labels))
    average = copy.deepcopy(net).eval()  # the mean of the last weights is steadier than the weights themselves
    adam = torch.optim.AdamW(net.parameters(), lr=RATE, weight_decay=0.05)
    speed = torch.optim.lr_scheduler.OneCycleLR(adam, RATE, total_steps=per_round * rounds + 1, pct_start=0.12)
    started, step = time.time(), 0
    for r in range(1, rounds + 1):
        net.train()
        losses, hits = [], []
        for _ in range(per_round):
            seen, right = ready.get()
            guess = net(features(*another_camera(*seen)))
            loss = F.cross_entropy(guess, right, label_smoothing=0.1)
            adam.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
            adam.step()
            speed.step()
            step += 1
            losses.append(loss.item())
            hits.append((guess.argmax(1) == right).float().mean().item())
            follow(average, net, min(0.996, (1 + step) / (10 + step)))
        last = r == rounds or time.time() - started > minutes * 60
        if r % 8 == 0 or last:
            result = test(average, FOLDS.get(fold, ()), answers)
            line = f'round {r} loss {np.mean(losses):.3f} right {np.mean(hits):.3f} {time.time() - started:.0f} s {result}'
            print(line, flush=True)
            RUNS.mkdir(exist_ok=True)
            state = {k: v.half() if v.is_floating_point() else v for k, v in average.state_dict().items()}
            torch.save(
                dict(state=state, cfg=average.cfg, labels=labels, fold=fold, result=result), RUNS / f'{name}.pt'
            )
        if last:
            break


def follow(average, net, keep):
    """average = a little of the new weights and a lot of the old average."""
    with torch.no_grad():
        for a, b in zip(average.state_dict().values(), net.state_dict().values()):
            if a.dtype.is_floating_point:
                a.mul_(keep).add_(b, alpha=1 - keep)
            else:
                a.copy_(b)


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('name')
    a.add_argument('--fold', choices=list(FOLDS))
    a.add_argument('--seed', type=int, default=0)
    a.add_argument('--rounds', type=int, default=32)
    a.add_argument('--front', action='store_true', help='learn only from the front camera')
    a.add_argument('--minutes', type=float, default=1e9, help='stop early')
    a = a.parse_args()
    low_priority()
    torch.set_num_threads(2)
    train(a.name, a.fold, a.seed, a.rounds, a.front, a.minutes)
