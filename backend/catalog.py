"""Everything the pages need to know about each sign: names, group, measured accuracy, pictures and motion."""

import json
from functools import lru_cache
from pathlib import Path
from .language.lexicon import (
    clean,
    COMPOUND,
    dictionary,
    lex,
    ANIMALS,
    CITIES,
    PROPER,
    FOODS,
    HUMAN,
    KIN,
    MASS,
    TIME,
    NUM,
    VSIGN,
    LV,
    PRON,
    POSS,
    OWN,
    AUX,
    ASP,
    PERF,
    GEN,
    POST,
    WHW,
    PLACES,
    PHRASE,
    URDU_LETTERS,
    DAYPART,
)
from .language.gloss_to_text import single_en, single_ur

ROOT = Path(__file__).resolve().parents[1]


def topic(s):
    x = lex(s)
    if s in PHRASE:
        return 'Phrases'
    if x.cat in ('LET', 'ULET') or 'letter' in s:
        return 'Letters'
    if x.cat == 'NUM' or s in NUM:
        return 'Numbers'
    if x.cat in ('PRO', 'POSS', 'OWN', 'GEN', 'POST', 'AUX', 'ASP', 'PERF', 'ERG', 'NEG', 'AND', 'WH'):
        return 'Grammar'
    if x.cat == 'V' or s in LV:
        return 'Actions'
    if (
        x.cat == 'TIME'
        or s
        in (
            'day',
            'week',
            'month',
            'year',
            'hour',
            'half-an-hour',
            'minute(unit-of-time)',
            'second(unit-of-time)',
            'calendar',
            'date(calendar)',
        )
        or s in PROPER
        and lex(s).en in ('April', 'August', 'December', 'February', 'January', 'July', 'June', 'March', 'May')
    ):
        return 'Time'
    if s in ANIMALS:
        return 'Animals'
    if s in FOODS:
        return 'Food'
    if s in HUMAN or s in KIN:
        return 'People'
    if s in CITIES or s in PLACES:
        return 'Places'
    if x.cat in ('ADJ', 'ADV') or x.state:
        return 'Describing'
    return 'Things'


@lru_cache(1)
def index():
    p = ROOT / 'data' / 'catalog.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


def sprite(label):
    n = index().get(label, {}).get('sprite')
    return ROOT / 'web' / 'assets' / 'signs' / n if n else None


@lru_cache(1)
def report():
    p = ROOT / 'data' / 'accuracy.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


@lru_cache(1)
def setup():
    """The signs that a new user makes once, so that Bayaan AI can learn the user's own way of making them."""
    p = ROOT / 'data' / 'vocabulary.json'
    return json.loads(p.read_text(encoding='utf-8')).get('setup', []) if p.exists() else []


def names(s, x):
    """English and Urdu name on the dictionary page, where similar signs have to be told apart."""
    e, u = single_en(x), single_ur(x)
    own = clean(dictionary().get(s, {}).get('urdu', ''))
    if x.cat == 'LET':
        return f"{e} ({'one hand' if 'single' in s else 'two hands'})", u
    if x.cat == 'PRO':
        return {'me': 'Me', 'us(we)': 'Us'}.get(s, e), own or u
    return e, u


@lru_cache(1)
def entries():
    A = report()
    W = A.get('words', {})
    R = set(A.get('reliable', []))
    I = index()
    o = []
    for s, e in dictionary().items():
        # shown by the avatar, but there is no recording to recognise it from
        if s == 'hour':
            continue
        x = lex(s)
        i = I.get(s, {})
        e2, u2 = names(s, x)
        o.append(
            dict(
                id=s,
                english=e2,
                urdu=u2,
                topic=topic(s),
                reliable=s in R,
                tests=W.get(s, {}).get('n'),
                correct=W.get(s, {}).get('ok'),
                sprite='/assets/signs/' + i['sprite'] if i.get('sprite') else None,
                video=(e.get('videos') or [None])[0],
            )
        )
    for k, (e, u) in COMPOUND.items():
        o.append(
            dict(
                id='compound:' + '+'.join(k),
                english=e[:1].upper() + e[1:],
                urdu=u,
                topic='Phrases',
                reliable=all(q in R for q in k),
                tests=None,
                correct=None,
                sprite='/assets/signs/' + I[k[0]]['sprite'] if I.get(k[0], {}).get('sprite') else None,
                video=None,
                parts=list(k),
            )
        )
    for s in PHRASE:
        if s not in dictionary() and s in I:
            x = lex(s)
            i = I[s]
            o.append(
                dict(
                    id=s,
                    english=x.en,
                    urdu=x.ur,
                    topic='Phrases',
                    reliable=s in R,
                    tests=W.get(s, {}).get('n'),
                    correct=W.get(s, {}).get('ok'),
                    sprite='/assets/signs/' + i['sprite'] if i.get('sprite') else None,
                    video=i.get('video'),
                )
            )
    return o
