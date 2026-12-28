"""Step 8: the recognisers of version 2.0 on the same recordings.

usage: python 8_compare.py <folder of version 2.0>

Version 2.0 had kept two people for its own tests, signers 206 and 253. Here its three recognisers run unchanged on all
recordings of these two people. Version 3.0 read the same recordings in step 5, with networks that have not seen the two
people either.

Needs the raw recordings of both people (1_download.py 206_front 253_front) and the results of step 5.
Result: results/compare.json
"""

import ast
import json
import sys
from pathlib import Path

import numpy as np

from choose import SAME, load
from common import RAW, RESULTS

PEOPLE = ('206_front', '253_front')
MODELS = {
    'broad': 'sign finder, 775 signs',
    'unified_gru': 'standard model, 36 words',
    'wide': 'wide model, 159 words',
}


def table(path, name):
    """Reads a dictionary that is written in one of the training scripts of 2.0 (HFAD sign -> word of 2.0)."""
    for node in ast.walk(ast.parse(Path(path).read_text(encoding='utf-8'))):
        if isinstance(node, ast.Assign) and any(getattr(x, 'id', '') == name for x in node.targets):
            try:
                return ast.literal_eval(node.value)
            except ValueError:
                return {}
    return {}


def recordings(name):
    """Label, the 225 numbers per picture that 2.0 works with (42 hand points, 33 body points), width / height."""
    z = np.load(RAW / f'{name}.npz')
    data, index = z['data'], z['index']
    for i, label in enumerate(map(str, z['labels'])):
        d = data[index[i] : index[i + 1]].astype('f4')
        aspect, fps = map(float, z['about'][i])
        body, hands = d[:, :132].reshape(-1, 33, 4)[:, :, :3], d[:, 132:258].reshape(-1, 42, 3)
        points = np.concatenate([hands, body], 1).reshape(len(d), 225)
        yield label, points[:: max(1, round(fps / 15))], aspect  # 2.0 works with about 15 pictures per second


def main(old):
    sys.path.insert(0, str(old))  # from here on `backend` is the one of version 2.0
    from backend import server
    from backend.features import raw_hands_present

    server.load_models()
    words = {**table(old / 'scripts/train_live.py', 'MAP'), **table(old / 'research/ai2/prepare_wide.py', 'EXTRA')}
    rows = []
    for name in PEOPLE:
        for label, points, aspect in recordings(name):
            points = points[raw_hands_present(points[:, :126]).any(1)]
            row = dict(person=name, label=label)
            for model in MODELS:
                try:
                    r = server.predict(points, model, aspect)
                except Exception as e:  # too few pictures with hands
                    r = dict(type='error', reason=str(e))
                row[model] = [r['type'], [a.get('id') or a.get('label') for a in r.get('alternatives', [])]]
            rows.append(row)

    share = lambda values: float(np.mean(list(values)))
    sets = load()
    kind = lambda x: SAME.get(x, x)  # signs with the same movement count as one, for both versions
    signs = {x for row in rows for x in [row['label'], *SAME]}
    out = dict(recordings=len(rows), people=PEOPLE, old={})
    for model, title in MODELS.items():
        if model == 'broad':  # its names end in the HFAD name
            named = lambda guess: next((x for x in signs if str(guess).endswith('_' + x)), None)
            is_right = lambda r: bool(r[model][1]) and kind(named(r[model][1][0])) == kind(r['label'])
            mine = rows
        else:
            known = set(server.ENGINES[model][1])
            is_right = lambda r: bool(r[model][1]) and r[model][1][0] == words.get(r['label'])
            mine = [r for r in rows if words.get(r['label']) in known]
        wrong = [r for r in rows if r[model][0] == 'prediction' and not is_right(r)]
        out['old'][model] = dict(
            title=title, tested=len(mine), first=share(is_right(r) for r in mine), wrong_words_shown=len(wrong)
        )
    new = []
    for name in PEOPLE:
        labels, p, columns = sets[name]
        new += [kind(columns[i]) == kind(x) for x, i in zip(labels, p.argmax(1))]
    out['new'] = dict(title='Bayaan AI, 788 signs', tested=len(new), first=share(new))
    print(json.dumps(out, indent=1))
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / 'compare.json').write_text(json.dumps(out, indent=1), encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve())
