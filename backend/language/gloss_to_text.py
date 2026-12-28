"""PSL sign sequence -> grammatical English and Urdu sentences.

chunk()  groups signs into noun phrases, postposition phrases, time words, question words and a verb group
Clause   decides subject, object, tense and sentence type
english() / urdu()  realise the clause with word order, agreement, articles and auxiliaries of each language
"""

from copy import copy
from dataclasses import dataclass, field, replace
from .lexicon import *


@dataclass
class NP:
    head: object = None
    poss: object = None
    gen: object = None
    adjs: list = field(default_factory=list)
    num: object = None
    det: object = None
    conj: list = field(default_factory=list)
    who: bool = False
    many: bool = False
    name: tuple = None
    many2: bool = False
    kind: object = None  # gen tells which one it is: 'fruit shop'

    @property
    def pro(self):
        return self.head is not None and self.head.cat == 'PRO'

    @property
    def noun(self):
        return self.head if self.head is not None and self.head.cat in ('N', 'ADJ') else None

    def person(self):
        """(person, number, gender)"""
        if self.conj:
            ps = [self.head.p if self.pro else 3] + [c.head.p if c.pro else 3 for c in self.conj]
            return (min(ps), 'p', 'm')
        if self.pro:
            return (self.head.p, 'p' if self.head.n == 'p' else 's', None)
        if self.noun is not None:
            return (
                3,
                (
                    'p'
                    if self.noun.plural
                    or self.many
                    or self.many2
                    or (self.num is not None and self.num.sign != '1')
                    or any(
                        a.sign in ('all', 'few', 'various') or a.sign == 'lot' and not self.noun.mass
                        for a in self.adjs
                    )
                    else 's'
                ),
                self.noun.g,
            )
        return (3, 's', 'm')


FEELINGS = {'ill', 'unwell', 'upset', 'unhappy', 'happiness', 'busy', 'unoccupied', 'emotional'}
EVENTS = {
    'examination',
    'meeting(noun)',
    'holiday',
    'wedding',
    'birthday',
    'competition',
    'program',
    'duty',
    'election',
    'drama',
}
VOW = 'aeiou'


def a_an(w):
    return (
        'an '
        if w[:1].lower() in VOW
        and not w.lower().startswith(('uni', 'use', 'eur', 'one'))
        or w.lower().startswith('hour')
        else 'a '
    ) + w


def plural(w):
    if w in IRREG_PL:
        return IRREG_PL[w]
    h = w.split(' ')
    if h[-1] in IRREG_PL:
        return ' '.join(h[:-1] + [IRREG_PL[h[-1]]])
    if w.endswith(('s', 'x', 'ch', 'sh')):
        return w + 'es'
    if w.endswith('y') and w[-2:-1] not in VOW:
        return w[:-1] + 'ies'
    return w + 's'


def np_en(n, case='obj', role='obj'):
    if n is None:
        return ''
    if n.conj:
        x = [NP(n.head, n.poss, n.gen, n.adjs, n.num, n.det, [], n.who, n.many, n.name)] + n.conj
        x = sorted(x, key=lambda q: q.pro and q.head.p == 1)
        t = [np_en(q, case, role) for q in x]
        if any(q.noun is not None and q.noun.kin for q in x):  # my mother and father
            t = [w.lower() if w in ('Father', 'Mother') else w for w in t]
            t = [t[0]] + [w.removeprefix('my ') for w in t[1:]]
            t[0] = 'my ' + t[0] if t[0] in ('father', 'mother') else t[0]
        return ', '.join(t[:-1]) + ' and ' + t[-1]
    if n.name:
        return n.name[0]
    if n.pro:
        return n.head.en if case == 'subj' else n.head.obj
    adj = [('very ' if getattr(a, 'very', None) else '') + a.adj[0] for a in n.adjs]
    if n.head is None:
        if n.num is not None and n.poss is None and not n.adjs:
            return n.num.en
        if n.poss is not None:
            return {'my': 'mine', 'your': 'yours', 'our': 'ours', 'his': 'his', 'own': 'own'}.get(
                n.poss.en, n.poss.en
            )
        return ' '.join(adj)
    h = n.head
    w = h.en if h.cat == 'N' else EN.get(h.sign, h.en)
    if h.called:
        w += ' ' + h.called[0]
    if h.sign == 'wealth' and n.num is not None:
        return f"{n.num.en} rupee{'' if n.num.sign=='1' else 's'}"
    many = n.person()[1] == 'p' and not h.plural and not h.mass and not h.proper
    if many:
        w = plural(w)
    if n.kind:
        w = n.gen.head.en + ' ' + w
    body = ' '.join(adj + [w])
    if n.gen is not None and not n.kind:
        g = n.gen
        gt = 'whose' if g.who else np_en(g, 'obj', 'gen')
        if g.who:
            return 'whose ' + body
        if g.name or (g.noun is not None and (g.noun.human or g.noun.proper)):
            return gt + ("'" if gt.endswith('s') else "'s") + ' ' + body
        return 'the ' + body + ' of ' + gt
    if n.poss is not None:
        return (
            ((getattr(n, 'mine', '') + ' own ').lstrip() if n.poss.cat == 'OWN' else n.poss.en + ' ')
            + (n.num.en + ' ' if n.num is not None else '')
            + body
        )
    if n.det is not None:
        return ('that ' if n.det.sign == 'that' else 'this ') + body
    if n.many:
        return ('how much ' if h.mass else 'how many ') + body
    if n.num is not None:
        return n.num.en + ' ' + body
    if n.adjs and n.adjs[0].sign in ('all', 'few', 'various', 'lot'):
        return body
    if h.proper:
        return body
    if h.sign in ('papa', 'mother') and not adj:
        return w.capitalize() if role == 'subj' else 'my ' + w
    if h.kin and not adj and role != 'pred':
        return 'my ' + body
    if n.adjs and n.adjs[0].sign in ('first', 'next', 'final'):
        return 'the ' + body
    if h.the and role != 'pred':
        return 'the ' + body
    if h.mass or h.plural or h.zero or many:
        return body
    if h.sign == 'house' and role == 'dest' and not adj:
        return 'home'
    if role in ('subj', 'gen') or h.human and role != 'pred':
        return 'the ' + body
    return a_an(body)


INVARIANT = {
    'دادا',
    'نانا',
    'چچا',
    'دریا',
    'پھوپھا',
    'رکشا',
    'خلا',
    'دنیا',
    'ہوا',
    'دوا',
    'سزا',
    'انڈیا',
    'آسٹریلیا',
}


def obl(u, g):
    if u == 'آدھا گھنٹہ':
        return 'آدھے گھنٹے'
    if g != 'm' or u in INVARIANT:
        return u
    if u.endswith('ایہ'):  # سایہ -> سائے
        return u[:-2] + 'ئے'
    if u.endswith(('ا', 'ہ')) and len(u) > 2 and not u.endswith(('اہ', 'یہ')):
        return u[:-1] + 'ے'
    return u


def obl_many(u):
    """Several people before a postposition: بچے -> بچوں کو، بھائی -> بھائیوں کے"""
    if u.endswith(('وں', 'ین')):
        return u
    if u.endswith('ائے'):  # ہمسائے -> ہمسایوں
        return u[:-2] + 'یوں'
    return (
        u[:-2] + 'وں'
        if u.endswith('یاں')
        else u[:-1] + 'وں' if u.endswith(('ا', 'ہ', 'ے')) else u + ('ؤں' if u.endswith('و') else 'وں')
    )


def agree(stem, g, n, o):
    return stem + ('ی' if g == 'f' else 'ے' if (n == 'p' or o) else 'ا')


def adj_ur(a, g, n='s', o=False):
    t = a.adj
    x = t[1] if len(t) < 3 else t[2] if g == 'f' else t[3] if (n == 'p' or o) else t[1]
    return ('بہت ' if getattr(a, 'very', None) else '') + x


PLU = {
    'لڑکا': 'لڑکے',
    'لڑکی': 'لڑکیاں',
    'کتاب': 'کتابیں',
    'عورت': 'عورتیں',
    'بیٹا': 'بیٹے',
    'بیٹی': 'بیٹیاں',
    'بہن': 'بہنیں',
}


def np_ur(n, o=False, subj=False):
    """o = oblique (before a postposition)."""
    if n is None:
        return ''
    if n.conj:
        x = [NP(n.head, n.poss, n.gen, n.adjs, n.num, n.det, [], n.who, n.many, n.name)] + n.conj
        return '، '.join(np_ur(q, o, subj) for q in x[:-1]) + ' اور ' + np_ur(x[-1], o, subj)
    if n.name:
        return n.name[1]
    if n.who and n.head is None:
        return 'کس' if o else 'کون'
    if n.pro:
        return n.head.obl if o else n.head.ur
    if n.head is None:
        g, num = 'm', 's'
        if n.num is not None and n.poss is None and not n.adjs:
            return n.num.ur
        if n.poss is not None:
            return agree(n.poss.ur, g, num, o)
        return ' '.join(adj_ur(a, g, num, o) for a in n.adjs)
    h = n.head
    g = h.g or 'm'
    num = n.person()[1]
    w = UR.get(h.sign) or (h.ur if h.cat == 'N' else clean(dictionary().get(h.sign, {}).get('urdu', '')) or h.ur)
    if h.sign == 'wealth' and n.num is not None:
        return n.num.ur + (' روپیہ' if n.num.sign == '1' else ' روپے')
    if o:
        w = w if h.proper else obl_many(w) if num == 'p' and h.human else obl(w, g)
    elif num == 'p' and not h.plural:
        w = PLU.get(w) or (obl(w, g) if g == 'm' else w)
    if h.called:
        w += ' ' + h.called[1]
    p = []
    if n.gen is not None:
        p += (
            [('کس' if n.gen.who else np_ur(n.gen, True)), agree('ک', g, num, o)]
            if not (n.gen.pro)
            else [agree(n.gen.head.stem, g, num, o)]
        )
    if n.poss is not None:
        p.append(agree(n.poss.ur, g, num, o))
    if n.det is not None:
        p.append(('اس' if n.det.sign == 'that' else 'اس') if o else n.det.ur)
    if n.many:
        p.append('کتنی' if g == 'f' else 'کتنا' if h.mass else 'کتنے')
    if n.num is not None:
        p.append(n.num.ur)
    p += [adj_ur(a, g, num, o) for a in n.adjs]
    return ' '.join(p + [w])


def with_post(n, post):
    """Urdu postposition phrase with the right genitive link: میرے ساتھ، اسکول کے قریب، لاہور سے."""
    u = {'in': 'میں', 'at': 'پر', 'from': 'سے', 'to': 'کو', 'until': 'تک'}.get(post)
    if u:
        if post == 'to' and n.pro and not n.conj:
            return n.head.dat
        return np_ur(n, True) + ' ' + u
    if post == 'towards':  # look at
        if n.pro and not n.conj:
            return n.head.stem + 'ی طرف'
        return np_ur(n, True) + ' کی طرف'
    u = {'with': 'ساتھ', 'liy(for)': 'لیے', 'near': 'قریب'}[post]
    if n.pro and not n.conj:
        return n.head.stem + 'ے ' + u
    if n.who and n.head is None:
        return 'کس کے ' + u
    return np_ur(n, True) + ' کے ' + u


def called(letters):
    """Spelled letters as a name in both languages: ALIKHAN -> Ali Khan, PSL -> PSL."""
    if len(letters) < 2:
        return letters, letters
    parts = name_parts(letters.lower())
    shown = [x.capitalize() if set(x) & set('aeiouy') else x.upper() for x in parts]
    return ' '.join(shown), ' '.join(name_ur(x) or y for x, y in zip(parts, shown))


# ------------------------------------------------------------------ chunking
class Clause:
    def __init__(self, lx, speaker='m'):
        self.sp = speaker
        self.np = []
        self.pp = []
        self.time = []
        self.loc = []
        self.adv = []
        self.wh = None
        self.whfirst = False
        self.neg = False
        self.pred = None
        self.verb = None
        self.form = None
        self.vg = None
        self.lv = None
        self.asp = None
        self.aux = None
        self.auxg = None
        self.perf = None
        self.state = None
        self.modal = None
        self.dat = None
        self.erg = False
        self.n = len(lx)
        self.exists = False
        self.chunk(lx)

    def chunk(self, L):
        i = 0
        verbs = [k for k, x in enumerate(L) if x.cat == 'V']
        very = None

        # 'place what' = where, 'purpose what' = why
        def whn(k):
            return k + 1 < len(L) and L[k].sign in ('place', 'purpose', 'accounting') and L[k + 1].sign == 'what'

        def nominal(k):
            return k < len(L) and L[k].cat in ('N', 'ADJ', 'NUM', 'LET', 'ULET', 'POSS', 'OWN') and not whn(k)

        def animate(q):
            return q.pro or bool(q.name) or (q.noun is not None and bool(q.noun.human))

        def is_det(i):
            """'that/it' + noun: is it 'that house' or 'he ... house'?"""
            x, k = L[i], i + 1
            while k < len(L) and L[k].cat == 'ADJ':
                k += 1
            if k >= len(L) or L[k].cat != 'N' or L[k].proper or whn(k):
                return False
            if L[k].sign == 'examination' and k + 1 < len(L) and L[k + 1].sign in ('fail', 'pass(succeed)'):
                return False
            if L[k].sign == 'information':  # 'you he information' = you know him
                return False
            if L[k].lv and (
                k + 1 >= len(L)
                or L[k + 1].cat in ('V', 'NEG', 'AUX', 'ASP', 'PERF')
                or L[k + 1].sign in ('desire', 'necessary')
            ):
                return False
            # a subject is already there: 'me it book ...'
            if self.np or self.dat is not None:
                return True
            nx = L[k + 1] if k + 1 < len(L) else None
            if nx is not None and nx.sign == 'name':
                return True
            if whn(k + 1) and nx.sign == 'accounting' and not L[k].human:  # 'it book how much'
                return True
            if whn(k + 1) and x.sign == 'it':  # 'it book where'
                return True
            if (
                nx is not None and nx.cat == 'GEN'
            ):  # 'that boy of father ill' = that boy's father, 'that boy of father' = he
                return (
                    any(z.cat in ('ADJ', 'WH', 'LET', 'V') or z.state for z in L[k + 3 :])
                    or L[k].human
                    and len(L) > k + 3
                )
            if verbs:
                return bool(L[k].human) and nx is not None and nx.cat not in ('POST', 'GEN')
            return nx is not None and nx.cat in ('ADJ', 'WH', 'ADV', 'POSS', 'PRO')

        def np(i):
            """Parse one noun phrase from position i -> (NP, next)."""
            n = NP()
            v = None
            x = L[i]
            if x.cat == 'PRO':
                if i + 1 < len(L) and L[i + 1].cat == 'GEN' and nominal(i + 2):
                    q = Lex(x.sign, 'POSS', x.poss, x.stem, dict(p=x.p, n=x.n, pro=x.sign))
                    m, j = np(i + 2)
                    m.poss = q
                    return m, j
                if x.sign in ('that', 'it') and is_det(i):
                    m, j = np(i + 1)
                    r = m
                    while r.gen is not None and not r.kind:  # 'that girl name' = the name of that girl
                        r = r.gen
                    r.det = x
                    return m, j
                n.head = x
                return n, i + 1
            if x.cat in ('POSS', 'OWN'):
                n.poss = x
                i += 1
            if i < len(L) and L[i].cat in ('LET', 'ULET'):
                c = L[i].cat
                w = ''
                while i < len(L) and L[i].cat == c:
                    w += L[i].en
                    i += 1
                t, u = called(w) if c == 'LET' else (w, w)
                n.name = (t, u)
                woman = c == 'LET' and name_parts(w.lower())[0] in WOMEN
                n.head = Lex('spelled', 'N', t, t, dict(g='f' if woman else 'm', proper=True, human=True))
                if i < len(L) and L[i].cat == 'GEN' and nominal(i + 1):  # 'A L I of book' = Ali's book
                    m, j = np(i + 1)
                    r = m
                    while r.gen is not None:
                        r = r.gen
                    r.gen = n
                    return m, j
                return n, i
            if i < len(L) and L[i].cat == 'NUM':
                n.num = L[i]
                i += 1
            while i < len(L):
                if L[i].sign == 'very' and i + 1 < len(L) and L[i + 1].cat == 'ADJ':
                    v = True
                    i += 1
                    continue
                if (
                    L[i].cat == 'ADJ'
                    and i + 1 < len(L)
                    and L[i + 1].sign not in ('hate', 'admire', 'study')
                    and (L[i + 1].cat == 'N' or L[i + 1].cat == 'ADJ' and any(z.cat == 'N' for z in L[i + 1 : i + 4]))
                    and not whn(i + 1)
                    and not (L[i + 1].lv and i + 2 < len(L) and L[i + 2].cat == 'V')
                ):
                    a = Lex(L[i].sign, 'ADJ', L[i].en, L[i].ur, dict(L[i].f))
                    a.f['very'] = v
                    v = None
                    n.adjs.append(a)
                    i += 1
                    continue
                break
            if i < len(L) and L[i].cat in ('N', 'ADJ') and (L[i].cat == 'N' or n.poss is not None):
                n.head = L[i]
                i += 1
            if (
                i < len(L)
                and L[i].cat == 'GEN'
                and n.head is not None
                and nominal(i + 1)
                and not (L[i + 1].cat == 'POST')
            ):
                m, j = np(i + 1)
                r = m
                while r.gen is not None:
                    r = r.gen
                r.gen, r.kind = n, L[i].which
                return m, j
            if i < len(L) and L[i].sign in ('name', 'age') and n.noun is not None:
                asked = i + 1 == len(L) or L[i + 1].cat in ('LET', 'WH') or L[i + 1].proper
                if n.noun.human or L[i].sign == 'name' and asked and n.noun.sign != 'name':
                    return NP(L[i], gen=n), i + 1  # 'your brother name' = your brother's name
            return n, i

        while i < len(L):
            x = L[i]
            c = x.cat
            if c == 'NUM' and i + 2 < len(L) and L[i + 1].sign in UNIT and L[i + 2].sign == 'before':
                a, b, m = UNIT[L[i + 1].sign]
                one = x.sign == '1'
                self.time.append((f"{x.en} {a if one else a+'s'} ago", f'{x.ur} {b if one else m} پہلے', 'ago'))
                i += 3
                continue
            if x.sign == 'time' and i + 1 < len(L) and L[i + 1].cat == 'NUM' and int(L[i + 1].sign) <= 12:
                h = L[i + 1]
                self.time.append((f"at {h.en} o'clock", f'{h.ur} بجے', 'clock'))
                i += 2
                continue
            if (
                x.sign in ('before', 'next')
                and i + 1 < len(L)
                and L[i + 1].sign in ('week', 'month', 'year')
                and (len(L) > i + 2 or self.np)
            ):
                a, b, m = UNIT[L[i + 1].sign]
                self.time.append(
                    (f'last {a}', f'پچھلے {m}', 'ago') if x.sign == 'before' else (f'next {a}', f'اگلے {m}', 'next')
                )
                i += 2
                continue
            if c == 'TIME':
                nx = L[i + 1] if i + 1 < len(L) else None
                if x.sign in ('today', 'tomorrow', 'day-after-tomorrow') and nx is not None and nx.sign in DAYPART:
                    self.time.append((x.en + ' ' + nx.sign, x.ur + ' ' + DAYPART[nx.sign], x.sign))
                    i += 2
                elif (
                    x.sign in DAYPART
                    and nx is not None
                    and nx.cat in ('ADJ', 'WH', 'AUX')
                    and not verbs
                    and not self.np
                ):
                    self.np.append(
                        NP(
                            Lex(
                                x.sign,
                                'N',
                                x.sign,
                                DAYPART[x.sign],
                                dict(g='f' if x.sign != 'evening' else 'f', the=True),
                            )
                        )
                    )
                    i += 1
                else:
                    self.time.append((x.en, x.ur, x.sign))
                    i += 1
                if i < len(L) and L[i].sign == 'to':
                    i += 1
                continue
            if x.sign == 'accounting' and i + 1 < len(L) and L[i + 1].sign == 'what':
                if nominal(i + 2):
                    n, i = np(i + 2)
                    n.many = True
                    self.np.append(n)
                    self.wh = self.wh or 'many'
                    continue
                self.wh = 'howmuch'
                i += 2
                continue
            if x.sign == 'all' and i + 1 < len(L) and L[i + 1].sign == 'day':
                self.time.append(('every day', 'ہر روز', 'daily'))
                i += 2
                continue
            if x.sign == 'all' and not (
                nominal(i + 1) and (L[i + 1].cat != 'ADJ' or i + 2 < len(L) and L[i + 2].cat == 'N')
            ):
                self.every = True
                i += 1
                continue
            if x.sign == 'day' and i + 1 < len(L) and L[i + 1].sign == 'before':
                self.time.append(('yesterday', 'کل', 'yesterday'))
                i += 2
                continue
            if x.sign in ('place', 'purpose') and i + 1 < len(L) and L[i + 1].sign == 'what':
                self.wh = 'where' if x.sign == 'place' else 'why'
                i += 2
                continue
            if c == 'ADV':
                if x.sign == 'very':
                    if i + 1 < len(L) and L[i + 1].cat in ('ADJ', 'N'):
                        very = True
                    elif self.np and self.np[-1].noun is not None and not self.np[-1].adjs:
                        self.np[-1].adjs.append(Lex('lot', 'ADJ', 'a lot of', 'بہت', dict(adj=('a lot of', 'بہت'))))
                    i += 1
                    continue
                (self.loc if x.sign in ('here', 'there') else self.adv).append(x)
                i += 1
                continue
            if c == 'WH':
                if x.sign in ('who', 'whom') and i + 1 < len(L) and L[i + 1].cat == 'GEN' and nominal(i + 2):
                    m, i = np(i + 2)
                    m.gen = NP(who=True)
                    self.np.append(m)
                    self.wh = 'whose'
                    continue
                if x.sign == 'whom' and i + 1 < len(L) and L[i + 1].cat in ('POST', 'GEN'):
                    k = i + 1 if L[i + 1].cat == 'POST' else i + 2
                    if k < len(L) and L[k].cat == 'POST':
                        self.pp.append((L[k].sign, NP(who=True)))
                        self.wh = 'whom'
                        i = k + 1
                        continue
                if self.wh is None:
                    self.wh = 'how' if x.en == 'how' else x.sign
                    self.whfirst = not self.np and not self.time and not self.loc
                    self.whlex = x
                i += 1
                continue
            if c == 'NEG':
                self.neg = True
                i += 1
                continue
            if c == 'AND':
                if self.np and i + 1 < len(L) and (nominal(i + 1) or L[i + 1].cat == 'PRO'):
                    n, i = np(i + 1)
                    if self.np[-1].name and n.gen is not None and n.gen.name and not n.noun.human:
                        both = self.np.pop()  # 'A L I and S A R A wedding': it belongs to both
                        both.conj.append(n.gen)
                        n.gen = both
                        self.np.append(n)
                        continue
                    self.np[-1].conj.append(n)
                    if i < len(L) and L[i].cat == 'POST' and L[i].sign != 'to':  # 'A L I and A H M E D with'
                        self.pp.append((L[i].sign, self.np.pop()))
                        i += 1
                    continue
                i += 1
                continue
            if c == 'V':
                if self.verb is None:
                    self.verb, self.form, self.vg = x.v, x.form, x.g
                elif self.verb != 'do' and x.v == 'do':
                    pass
                else:
                    self.verb, self.form, self.vg = x.v, x.form, x.g
                i += 1
                continue
            if c == 'ASP':
                self.asp = x.g
                i += 1
                continue
            if c == 'PERF':
                self.perf = x.g
                i += 1
                continue
            if c == 'AUX':
                self.auxs = x.sign
                self.aux = x.t
                self.auxg = x.g or self.auxg
                i += 1
                continue
            if c == 'ERG':
                self.erg = True
                i += 1
                continue
            if c in ('GEN', 'POST'):
                i += 1
                continue
            # light verbs and states
            nx = L[i + 1] if i + 1 < len(L) else None
            rest = [z.cat for z in L[i + 1 :]]
            closed = (
                x.sign == 'shut'
                and not verbs
                and (
                    nx is not None
                    and nx.cat in ('AUX', 'NEG')
                    or bool(self.np)
                    and self.np[-1].noun is not None
                    and bool(self.np[-1].noun.place)
                    and (nx is None or nx.cat in ('WH', 'TIME'))
                )
            )
            meet = (
                x.sign != 'meeting(noun)'
                or sum(animate(q) for q in self.np) >= 2
                or self.dat is not None
                or any(p in ('with', 'from') and animate(n) for p, n in self.pp)
            )
            if x.lv and self.lv is None and not closed and meet:
                do = [k for k in verbs if k > i and L[k].v == 'do']
                bare = (
                    not verbs
                    and any(q.pro or (q.noun is not None and q.noun.human) for q in self.np)
                    and all(r in ('AUX', 'ASP', 'NEG', 'PERF', 'TIME', 'ADV') for r in rest)
                )
                if (
                    x.sign
                    in (
                        'forgive',
                        'ignore',
                        'use',
                        'search',
                        'start',
                        'shut',
                        'wait',
                        'help',
                        'try',
                        'include',
                        'transform',
                    )
                    and not verbs
                    and all(r in ('AUX', 'ASP', 'NEG', 'PERF') for r in rest)
                ):
                    bare = True
                if (
                    x.sign in ('worry', 'noise', 'hurry', 'stubbornness', 'backbiting', 'fraud', 'anger', 'hate')
                    and rest == ['NEG']
                    and not self.np
                    and not verbs
                ):
                    bare = True
                if (
                    do
                    and all(L[k].cat in ('NEG', 'ADV', 'WH') for k in range(i + 1, do[0]))
                    or bare
                    and not (x.cat == 'ADJ')
                    and not x.state
                ):
                    self.lv = x.lv
                    self.much = bool(very)
                    very = None
                    i += 1
                    continue
            if x.sign in ('desire', 'necessary') and (self.verb or self.lv):
                self.modal = x.sign
                i += 1
                continue
            if (
                x.lv
                and (
                    x.sign not in ('help', 'promise', 'respect', 'complete')
                    or x.sign
                    != 'complete'  # 'me you help desire' = I want to help you, 'me help desire' = I want help
                    and len(self.np) > 1
                    and L[i - 1].cat in ('PRO', 'N')
                    and (self.np[-1].pro or self.np[-1].noun is not None and self.np[-1].noun.human)
                )
                and self.lv is None
                and nx is not None
                and nx.sign in ('desire', 'necessary')
                and (self.np or not verbs)
            ):
                self.lv = x.lv
                i += 1
                continue
            if (
                x.state
                and any(q.pro or (q.noun is not None and q.noun.human) for q in self.np)
                and self.state is None
                and not verbs
            ):
                self.state = x.state
                self.very = very
                very = None
                i += 1
                continue
            if (
                x.sign in ('desire', 'necessary')
                and self.np
                and not verbs
                and (any(q.pro for q in self.np) or animate(self.np[0]))
                and (
                    len(self.np) >= 2
                    or i
                    and L[i - 1].sign == 'what'
                    or nx is not None
                    and nx.sign == 'what'
                    or x.sign == 'desire'
                    and any(z.sign == 'what' for z in L)
                )
            ):
                self.state = x.sign
                i += 1
                continue
            # 'me want': the thing is still missing
            if (
                x.sign in ('desire', 'necessary')
                and len(self.np) == 1
                and self.np[0].pro
                and self.np[0].head.sign not in (('it',) if x.sign == 'desire' else ('that', 'it'))
                and not verbs
                and self.pred is None
                and not self.wh
                and all(r in ('AUX', 'NEG') for r in rest)
            ):
                self.state = x.sign
                self.open = True
                i += 1
                continue
            if (
                x.sign in ('desire', 'necessary')
                and len(self.np) == 1
                and not verbs
                and not any(q.pro for q in self.np)
                and self.np[0].noun is not None
                and all(r in ('AUX', 'NEG') for r in rest)
            ):
                self.state = x.sign
                self.me = True
                i += 1
                continue
            if closed:
                self.pred = Lex('shut', 'ADJ', 'closed', 'بند', dict(adj=('closed', 'بند')))
                i += 1
                continue
            if c == 'ADJ' and nx is not None and nx.sign in ('hate', 'admire') and self.np and x.sign in EN:
                self.np.append(
                    NP(Lex(x.sign, 'N', EN[x.sign], UR.get(x.sign) or x.ur, dict(x.f, plural=False)), many2=True)
                )
                i += 1
                continue
            if c == 'ADJ' and not (
                nominal(i + 1)
                and L[i + 1].cat in ('N', 'ADJ')
                and not (L[i + 1].lv and i + 2 < len(L) and L[i + 2].cat == 'V')
            ):
                a = Lex(x.sign, 'ADJ', x.en, x.ur, dict(x.f))
                a.f['very'] = very
                very = None
                if self.pred is None:
                    self.pred = a
                else:
                    self.pred2 = a
                i += 1
                continue
            if c in ('PRO', 'POSS', 'OWN', 'NUM', 'ADJ', 'N', 'LET', 'ULET'):
                if very:
                    L[i].f = dict(L[i].f)
                n, j = np(i)
                if j == i:
                    i += 1
                    continue
                if very and n.adjs:
                    n.adjs[0].f['very'] = True
                elif very and n.noun is not None and not n.noun.state and not n.noun.lv:
                    n.adjs.append(Lex('lot', 'ADJ', 'a lot of', 'بہت', dict(adj=('a lot of', 'بہت'))))
                very = None
                k = j
                if k < len(L) and L[k].cat == 'GEN' and k + 1 < len(L) and L[k + 1].cat == 'POST':
                    k += 1
                if (
                    k < len(L)
                    and L[k].sign == 'near'
                    and not self.np
                    and not verbs
                    and all(z.cat in ('AUX', 'NEG', 'WH') for z in L[k + 1 :])
                ):
                    self.np.append(n)
                    self.pred = Lex('near', 'ADJ', 'near', 'قریب', dict(adj=('near', 'قریب')))
                    i = k + 1
                    continue
                if k < len(L) and L[k].cat == 'POST':
                    if L[k].sign == 'to':
                        if self.dat is None:
                            self.dat = n
                        else:
                            self.np.append(n)
                    else:
                        self.pp.append((L[k].sign, n))
                    i = k + 1
                    continue
                first = not self.np and (self.pp or self.loc) and n.noun is not None and not n.noun.proper
                plain = n.poss is None and n.det is None and n.gen is None and not n.many
                if first and plain and not n.noun.kin and not verbs and not n.noun.lv and not n.noun.state:
                    self.exists = all(z.cat == 'AUX' or z.cat == 'NEG' for z in L[j:]) and j < len(L)
                self.np.append(n)
                i = j
                continue
            i += 1
        self.analyse()

    # ------------------------------------------------------------ meaning
    def analyse(self):
        self.kind = 'statement'
        self.intr = self.lang = False
        self.subj = self.obj = self.dest = None
        N = list(self.np)
        verbal = self.verb is not None or self.lv is not None
        if self.lv and self.verb not in (None, 'do'):
            self.lv = None
        if self.lv and LV[self.lv][3] == 'par' and any(q[0] == 'at' and not q[1].who for q in self.pp):
            q = next(q for q in self.pp if q[0] == 'at' and not q[1].who)
            self.pp.remove(q)
            self.talk = q[1]
        if self.lv and LV[self.lv][3] == 'se' and any(q[0] in ('with', 'from') and not q[1].who for q in self.pp):
            q = next(q for q in self.pp if q[0] in ('with', 'from') and not q[1].who)
            self.pp.remove(q)
            self.talk = q[1]
        if (
            self.lv is None
            and self.verb == 'do'
            and N
            and N[-1].noun is not None
            and N[-1].noun.lv
            and LV[N[-1].noun.lv][3] == 'gen'
            and (N[-1].poss is not None and N[-1].poss.cat == 'POSS' or N[-1].gen is not None)
        ):
            n = N.pop()
            self.np = list(N)
            self.lv = n.noun.lv
            self.talk = n.gen if n.gen is not None else NP(head=lex(n.poss.pro))
        if (
            not verbal
            and (len(N) == 1 or len(N) == 2 and N[0].pro)
            and N[-1].noun is not None
            and N[-1].noun.sign == 'help'
            and N[-1].poss is not None
            and (N[-1].poss.p == 1 or len(N) == 2 and N[-1].poss.p == 2)
            and not (len(N) == 2 and self.state)
            and not self.pred
            and not self.aux
            and not self.wh
            and not self.neg
        ):
            # 'my help' = help me, 'you my help' = will you help me
            self.lv = 'help'
            self.talk = NP(lex(N[-1].poss.pro))
            N = [N[0], self.talk] if len(N) == 2 else []
            self.np = list(N)
            verbal = True
        if self.wh == 'who' and not verbal and len(N) == 1 and N[0].noun is not None and N[0].noun.sign in STATE:
            self.state = N[0].noun.sign  # 'angry who' = who is angry?
            N = self.np = []
        future = any(t[2] in FUTURE_TIME for t in self.time)

        def is_subj(n):
            return (
                n.pro
                or bool(n.name)
                or bool(n.conj)
                or n.noun is not None
                and (n.noun.human or n.noun.sign == 'allah')
            )

        if verbal:
            motion = self.verb in ('go', 'come', 'walk') and self.lv is None
            if motion:
                for n in N:
                    if (
                        n.noun is not None
                        and n.noun.place
                        and self.dest is None
                        and not (len(N) == 1 and self.verb == 'come' and False)
                    ):
                        self.dest = n
                    elif n.noun is not None and n.noun.place and self.dest is not None:
                        self.dest.conj.append(n)
                    elif self.subj is None:
                        self.subj = n
                    # a place that was spelled
                    elif n.name and self.dest is None:
                        self.dest = n
                    else:
                        self.obj = n
                # 'prayer go' = go for prayer
                if (
                    self.obj is not None
                    and self.obj.noun is not None
                    and not self.obj.noun.human
                    and not self.obj.noun.place
                ):
                    self.pp.append(('liy(for)', self.obj))
                    self.obj = None
                elif (
                    self.obj is not None
                    and self.subj is not None
                    and self.obj.noun is not None
                    and self.obj.noun.human
                ):
                    if self.dest is None and not self.obj.noun.kin and self.obj.poss is None and not self.obj.conj:
                        self.dest = self.obj  # 'me doctor jao'
                    elif self.subj.pro:  # 'me papa lahore jao'
                        self.obj.conj += [n for p, n in self.pp if p == 'with']
                        self.pp = [('with', self.obj)] + [q for q in self.pp if q[0] != 'with']
                    else:  # 'mother papa lahore jao'
                        self.subj.conj.append(self.obj)
                    self.obj = None
            elif self.verb == 'give':
                who = [n for n in N if is_subj(n)]
                th = [n for n in N if not is_subj(n)]
                self.obj = th[0] if th else None
                if self.dat is not None:
                    self.subj = who[0] if who else None
                elif len(who) >= 2:
                    self.subj, self.dat = who[:2]
                elif (
                    who
                    and who[0].pro
                    and who[0].head.p == 1
                    and self.form == 'bare'
                    and self.aux is None
                    and self.asp is None
                ):
                    self.dat = who[0]
                elif who:
                    self.subj = who[0]
            elif self.lv:
                if len(N) >= 2:
                    self.subj, self.obj = N[0], N[1]
                elif N:
                    n = N[0]
                    plain = (
                        self.form in (None, 'imp', 'bare')
                        and self.aux is None
                        and self.asp is None
                        and self.perf is None
                    )
                    if self.lv in ('help', 'forgive') and n.pro and n.head.p == 1 and plain and not self.wh:
                        self.obj = n
                    # 'your mother respect do' = respect your mother, 'teacher help do' = help the teacher
                    elif (
                        self.form == 'imp'
                        and self.aux is None
                        and self.asp is None
                        and not n.pro
                        and (n.poss is not None and n.poss.p == 2 or self.lv in ON_SOMEBODY)
                        and not self.wh
                    ):
                        self.obj = n
                    elif is_subj(n):
                        self.subj = n
                    else:
                        self.obj = n
            else:
                # 'me library book see'
                if len(N) >= 3 and N[1].noun is not None and N[1].noun.place:
                    self.pp.append(('in', N.pop(1)))
                if len(N) >= 2:
                    self.subj, self.obj = N[0], N[1]
                elif N:
                    if is_subj(N[0]):
                        self.subj = N[0]
                    else:
                        self.obj = N[0]
            self.intr = (
                self.lv in ('shut', 'start', 'complete', 'transform')
                and self.verb is None
                and len(N) == 1
                and N[0].noun is not None
                and not N[0].noun.human
                and self.perf is not None
            )
            # 'market shut has' = the market has closed
            if self.intr:
                self.subj, self.obj = N[0], None
            if getattr(self, 'talk', None) is not None:
                self.obj = self.talk
            # 'office work' = work in the office
            if self.lv == 'work' and self.obj is not None and self.obj.noun is not None and self.obj.noun.place:
                self.pp.append(('in', self.obj))
                self.obj = None
            # 'me you stroll desire' = I want to stroll with you
            elif (
                self.lv in OPTIONAL_OBJ
                and self.obj is not None
                and not (self.obj.name and self.obj.name[0].isupper())  # an abbreviation such as PSL
                and (self.obj.pro and self.obj.head.sign != 'it' or self.obj.noun is not None and self.obj.noun.human)
            ):
                self.pp.append(('with', self.obj))
                self.obj = None
            if self.obj is None and self.dat is not None and self.verb != 'give':
                self.obj = self.dat
                self.dat = None
                self.objko = True
        elif (
            self.wh in (None, 'yesno')
            and len(N) == 2
            and (N[0].pro or N[0].name or N[0].noun is not None and N[0].noun.human)
            and N[1].noun is not None
            and N[1].noun.sign == 'house'
            and N[1] == NP(N[1].head)
            and not self.pred
            and any(
                p == 'in' and n.noun is not None and (n.noun.place or n.noun.proper) or p == 'in' and n.name
                for p, n in self.pp
            )
        ):
            self.verb = 'live'
            self.form = 'hab'
            verbal = True
            self.subj = N[0]  # 'me lahore in house' = I live in Lahore
        elif (
            self.wh in (None, 'yesno', 'what')
            and len(N) == 3
            and N[0].pro
            and not self.pred
            and not self.pp
            and {'house'} < {n.noun.sign for n in N[1:] if n.noun is not None}
            and any(n.noun is not None and n.noun.proper and n.noun.place for n in N[1:])
        ):
            # 'me lahore house' = I live in Lahore
            self.verb = 'live'
            self.form = 'hab'
            verbal = True
            self.wh = 'yesno' if self.wh else None
            self.subj = N[0]
            self.pp.append(('in', next(n for n in N[1:] if n.noun.proper)))
        else:
            if N:
                self.subj = N[0]
            if len(N) >= 2:
                self.obj = N[1]
            if (
                len(N) == 2
                and (N[0].pro and N[0].head.sign not in ('that', 'it') or N[0].noun is not None and N[0].noun.human)
                and N[1].noun is not None
                and N[1].noun.place
                and N[1].noun.sign != 'place'
                and N[1] == NP(N[1].head)
                and self.pred is None
                and not self.state
                and not self.wh
                and not self.loc
                and not self.pp
            ):
                # 'father market' = father is at the market
                self.pp.append(('in', N[1]))
                self.obj = None
                self.at = not N[1].noun.proper
                N = N[:1]
            if (
                self.wh in ('where', 'what', 'when', 'how', 'who')
                and not self.whfirst
                and len(N) == 2
                and N[0].pro
                and not N[0].conj
                and N[0].head.sign != 'it'
                and N[1].noun is not None
                and N[1].poss is None
                and self.pred is None
                and not self.state
            ):
                # 'you teacher what' = are you a teacher?
                if self.wh == 'what' and (N[1].noun.human or N[1].noun.sign == 'year' and N[1].num is not None):
                    self.wh = 'yesno'
                # 'you house where' = where is your house?
                else:
                    p = N[0].head
                    N[1].poss = Lex(p.sign, 'POSS', p.poss, p.stem, dict(p=p.p, n=p.n, pro=p.sign))
                    self.subj, self.obj = N[1], None
            if (
                len(N) == 2
                and N[0].pro
                and N[0].head.sign != 'it'
                and N[1].noun is not None
                and N[1].noun.sign in LANGUAGES
                and not N[1].adjs
                and self.pred is None
                and not self.state
                and not self.aux
                and self.wh in (None, 'what', 'yesno')
            ):
                # 'me urdu' = I know Urdu
                self.lang = True
                self.wh = 'yesno' if self.wh else None
                N[1].poss = None
                self.subj, self.obj = N[0], N[1]
            k = N[-1].noun if len(N) > 1 else None
            if (
                k is not None
                and k.sign == 'information'
                and N[-1] == NP(k)
                and (N[0].pro and N[0].head.sign != 'it' or N[0].name or N[0].noun is not None and N[0].noun.human)
                and self.pred is None
                and not self.state
                and self.wh in (None, 'yesno', 'what')
            ):
                self.wh = 'yesno' if self.wh else None
                self.subj = N[0]
                self.obj = N[1] if len(N) > 2 else None
                abbreviation = self.obj is not None and self.obj.name and self.obj.name[0].isupper()  # PSL
                self.know = self.obj is None or abbreviation or not is_subj(self.obj)
                if not self.know:  # to know a person
                    self.verb, self.form = 'know', 'hab'
            x = next((n for n in N if n.noun is not None and n.noun.sign == 'examination'), None)
            if (
                x is not None
                and self.pred is not None
                and self.pred.sign in ('fail', 'pass(succeed)')
                and not self.wh
                and (x.poss is not None and x.poss.cat == 'POSS' or any(n is not x for n in N))
            ):
                # 'me examination pass' = I passed the exam
                self.exam = 'pass' if self.pred.sign != 'fail' else 'fail'
                self.subj = next((n for n in N if n is not x), None) or NP(lex(x.poss.pro))
                self.obj = x
            # 'tea want' = I want tea
            if getattr(self, 'me', False):
                self.subj, self.obj = NP(lex('me')), N[0]
        self.open = getattr(self, 'open', False)
        self.at = getattr(self, 'at', False)
        self.know = getattr(self, 'know', False)
        self.exam = getattr(self, 'exam', None)
        self.has = (
            not verbal
            and not self.know
            and self.subj is not None
            and self.obj is not None
            and (
                self.subj.pro
                and (
                    self.subj.head.sign not in ('that', 'it')
                    or self.obj.many
                    or self.obj.noun is not None
                    and self.obj.noun.kin
                )
                or self.subj.noun is not None
                and bool(self.subj.noun.human)
            )
            and (self.obj.num is not None or self.obj.many)
            and self.obj.noun is not None
            and bool(self.obj.noun.human)
            and self.pred is None
            and not self.state
        )
        self.age = (
            not verbal
            and self.subj is not None
            and (self.subj.pro or bool(self.subj.name) or self.subj.noun is not None and bool(self.subj.noun.human))
            and self.obj is not None
            and self.obj.noun is not None
            and self.obj.noun.sign == 'year'
            and self.obj.num is not None
        )
        # tense
        if self.aux == 'fut':
            self.tense = 'fut'
        elif self.asp:
            self.tense = 'pastprog' if self.aux == 'past' else 'prog'
        elif self.perf:
            self.tense = 'pastperf' if self.aux == 'past' else 'perf'
        elif self.form == 'perf':
            self.tense = {'pres': 'perf', 'past': 'pastperf', None: 'past'}[self.aux]
        elif self.form == 'hab':
            self.tense = 'used' if self.aux == 'past' else 'pres'
        elif self.aux == 'past':
            self.tense = 'past'
        elif self.form in ('sub1', 'subp', 'sub3') and self.aux is None and verbal:
            self.tense = 'fut' if future else 'subj'
        elif (
            verbal
            and self.form in (None, 'imp', 'bare')
            and self.aux is None
            and any(t[2] in ('yesterday', 'ago') for t in self.time)
        ):
            self.tense = 'past'
        elif (
            verbal
            and (
                future
                or self.wh == 'when'
                or self.lv == 'meeting(noun)'
                and self.verb is None
                and not any(t[2] in ('always', 'daily') for t in self.time)
            )
            and self.aux is None
        ):
            self.tense = 'fut'
        else:
            self.tense = 'pres'
        if self.subj is not None:
            pr = (
                self.subj.head.poss
                if self.subj.pro
                else (
                    {'mera': 'my', 'meri': 'my', 'mery': 'my'}.get(self.subj.poss.sign, '')
                    if self.subj.poss is not None
                    else ''
                )
            )
            for n in [self.obj, self.dest, self.dat] + [q[1] for q in self.pp]:
                if n is not None and n.poss is not None and n.poss.cat == 'OWN':
                    n.mine = pr or ('his' if self.subj.noun is not None and self.subj.noun.g == 'm' else 'her')
        you = self.subj is None or (self.subj.pro and self.subj.head.p == 2 and not self.subj.conj)
        if self.modal:
            self.tense = 'pres' if self.aux != 'past' else 'past'
        if (
            verbal
            and not self.modal
            and you
            and self.form in (None, 'imp', 'bare', 'subp')
            and self.aux is None
            and self.asp is None
            and self.perf is None
            and self.wh is None
            and not (self.lv in ('admire', 'hate') and self.subj is not None)
        ):
            self.kind = 'imperative'
        if (
            self.wh is None
            and self.kind == 'statement'
            and self.subj is not None
            and self.subj.pro
            and self.subj.head.p == 2
            and not self.subj.conj
            and not self.neg
            and not self.aux
            and not self.open
            and (
                self.modal
                or self.state
                or not verbal
                and self.pred is not None
                and self.pred.sign in FEELINGS
                and not self.pred.very
            )
        ):
            self.wh = 'yesno'  # nobody tells others what they want or how they feel: 'you tea want' is a question
        if self.wh:
            self.kind = 'question'
            if (
                self.wh == 'what'
                and self.whfirst
                and not (self.state == 'desire' and self.obj is None)
                and (
                    verbal
                    and (
                        self.modal
                        or self.obj is not None
                        or self.dest is not None
                        or self.lv
                        or self.verb in ('go', 'come', 'walk', 'wake')
                    )
                    or (
                        not verbal
                        and self.subj is not None
                        and (
                            self.pred is not None
                            or self.state
                            or self.loc
                            or self.pp
                            or (self.time and self.subj.noun is not None)
                            or self.obj is not None
                            and (self.subj.pro or self.subj.name or about(self.subj.noun, self.obj))
                            or self.subj.noun is not None
                            and self.subj.noun.sign == 'rain'
                        )
                    )
                )
            ):
                self.wh = 'yesno'
        if self.subj is None and verbal and self.kind == 'question':
            self.subj = NP(lex('tm'))
        if self.subj is None and self.modal:
            self.subj = NP(lex('me'))
        self.rain = (
            not verbal
            and self.pred is None
            and bool(N)
            and any(n.noun is not None and n.noun.sign == 'rain' for n in N)
            and all(
                n.noun is not None
                and n.noun.sign == 'rain'
                and n.poss is None
                and not n.adjs
                or n.pro
                and n.head.sign == 'it'
                for n in N
            )
            and bool(self.time or self.aux or self.asp or len(N) > 1 or self.wh == 'yesno')
            and self.wh in (None, 'yesno')
        )
        if self.rain:
            self.tense = (
                'past'
                if self.aux == 'past' or any(t[2] == 'yesterday' for t in self.time)
                else 'fut' if self.aux == 'fut' or future else 'pres'
            )
        now = self.verb in ('go', 'come', 'walk', 'play') or self.verb == 'do' and self.wh == 'what'
        if (
            self.tense == 'pres'
            and verbal
            and not self.modal
            and self.kind != 'imperative'
            and (not self.neg or self.verb in ('go', 'come') and self.lv is None)
            and self.aux is None
            and self.form in (None, 'imp', 'bare')
            and not any(t[2] in ('always', 'daily') for t in self.time)
            and (self.lv in ('wait', 'search', 'conversation') or self.lv is None and now)
        ):
            self.tense = 'prog'
        if getattr(self, 'every', False) and self.subj is None:
            self.subj = (
                None
                if self.kind == 'imperative'
                else NP(
                    name=('everyone', 'سب'),
                    head=Lex('all', 'N', 'everyone', 'سب', dict(g='m', proper=True, human=True)),
                )
            )
        g = None
        for q in (self.vg, self.asp, self.auxg, self.perf):
            if q in ('m', 'f'):
                g = q if g is None else g
        self.g = g

    def pgn(self):
        n = self.subj
        if n is None:
            return (3, 's', self.g or 'm')
        p, k, g = n.person()
        if n.pro and p == 1:
            g = 'f' if self.g == 'f' else self.sp
        if g is None:
            g = 'f' if self.g == 'f' else 'm'
        if n.pro and p == 3 and (self.vg == 'p' or self.asp == 'p' or self.perf == 'p'):
            k = 'p'
        self.respect = (
            n.noun is not None
            and n.noun.human
            and k == 's'
            and (
                n.noun.sign in RESPECT
                or n.noun.sign == 'all'
                or getattr(self, 'auxs', '') in ('are', 'thy', 'gy')
                or n.poss is not None
                and n.poss.sign in ('mery', 'hmary', 'tmhary')
            )
        )
        return p, k, g

    def be_so(self):
        """'lazy do not' = don't be lazy"""
        return self.verb == 'do' and self.lv is None and self.obj is None and self.pred is not None

    def own(self):
        S = self.subj
        return (
            S is not None
            and S.noun is not None
            and S.poss is not None
            and S.poss.cat == 'POSS'
            and S.poss.sign != 'it'
            and self.obj is None
            and self.pred is None
            and not self.state
            and not self.loc
            and not self.pp
            and bool(self.aux or self.neg)
            and self.wh in (None, 'yesno')
            and S.noun.sign != 'name'
            and not (self.time and S.noun.sign in EVENTS)
        )

    # ------------------------------------------------------------ English
    def english(self):
        p, k, g = self.pgn()
        S = self.subj
        third = p == 3 and k == 's'

        def subject():
            if S is None:
                return 'it'
            if S.pro and not S.conj and S.head.sign == 'that':
                if k == 'p':
                    return 'they'
                if self.pred is not None and self.pred.sign in (
                    'true',
                    'untruth',
                    'wrong',
                    'easy',
                    'difficult',
                    'interesting',
                    'necessary',
                    'unnecessary',
                    'spoiled',
                ):
                    return 'that'
                if (
                    self.verb is None
                    and self.lv is None
                    and self.pred is None
                    and self.wh == 'what'
                    and not self.state
                ):
                    return 'that'
                w = self.obj if self.verb is None and self.lv is None else None
                return (
                    'she'
                    if g == 'f'
                    and self.g == 'f'
                    or w is not None
                    and w.noun is not None
                    and w.noun.human
                    and w.noun.g == 'f'
                    else 'he'
                )
            if S.pro and not S.conj and S.head.sign == 'it':
                return 'this'
            return np_en(S, 'subj', 'subj')

        be = {
            'pres': 'am' if p == 1 and k == 's' else 'is' if third else 'are',
            'past': 'was' if k == 's' and p != 2 else 'were',
        }
        loc = [x.en for x in self.loc]

        def pps(skip=()):
            o = []
            for post, n in self.pp:
                if n.who:
                    continue
                if (
                    post in ('in', 'at')
                    and n.noun is not None
                    and n.noun.sign == 'house'
                    and n.poss is None
                    and n.gen is None
                    and not n.adjs
                    and n.det is None
                    and (S is None or S.pro or S.name or S.noun is not None and S.noun.kin)
                ):
                    o.append('at home')
                    continue
                w = {
                    'in': 'at' if self.at else 'in',
                    'at': 'at' if n.noun is not None and n.noun.place or self.verb == 'see' else 'on',
                    'from': 'from',
                    'with': 'with',
                    'until': 'until',
                    'liy(for)': 'for',
                    'near': 'near',
                }[post]
                o.append(
                    w
                    + ' '
                    + ('the house' if n == NP(n.head) and n.noun is not None and n.noun.sign == 'house' else np_en(n))
                    if not (self.verb == 'see' and post == 'at' and n == NP(n.head) and n.noun is not None)
                    else w + ' ' + np_en(n, 'obj', 'subj')
                )
            return o

        time = [t[0] for t in self.time if t[2] != 'always']
        alw = any(t[2] == 'always' for t in self.time)
        pre = ' '.join(
            {'perhaps': 'perhaps', 'indeed': 'certainly', 'sudden': 'suddenly'}[a.sign]
            for a in self.adv
            if a.sign in ('perhaps', 'indeed', 'sudden')
        )
        post = ['again'] if any(a.sign == 'again' for a in self.adv) else []
        neg = self.neg
        no = 'not ' if neg else ''  # in a question it follows the subject: are you not ill?
        if self.verb is not None or self.lv is not None:
            V = LV[self.lv][0] if self.lv else VERBS[self.verb][0]
            job = self.lv == 'work' and self.wh == 'what' and self.obj is None  # what work do you do?
            if job:
                V = VERBS['do'][0]
            obj = []
            if self.lv is None and self.verb == 'see' and self.obj is None and self.wh != 'what':
                V = ('look', 'looks', 'looked', 'looked', 'looking')
            if self.verb == 'give' and self.lv is None:
                if self.dat is not None:
                    obj.append(np_en(self.dat))
                if self.obj is not None:
                    obj.append(np_en(self.obj))
            elif self.obj is not None:
                obj.append(
                    np_en(self.obj, 'obj', 'subj' if self.lv == 'shut' else 'obj')
                    if not (self.lv == 'try' and self.obj.noun is not None)
                    else 'for ' + np_en(self.obj)
                )
            if self.dest is not None:
                d = np_en(self.dest, 'obj', 'dest')
                obj.append(d if d in ('home', 'here', 'there') else ('from ' if False else 'to ') + d)
            base = V[0]
            if not obj and self.lv not in OPTIONAL_OBJ and self.lv and not job:
                for t in (' for', ' to', ' about', ' on', ' with'):
                    if base.endswith(t):
                        V = tuple(q[: -len(t)] for q in V)
                        base = V[0]
            tail = obj + (['a lot'] if getattr(self, 'much', False) else []) + loc + pps() + post + time
            sub = subject()
            if self.kind == 'imperative':
                if self.be_so():
                    base = 'be ' + self.pred.adj[0]
                a = ("don't " if neg else '') + ('always ' if alw else '') + base
                t = ' '.join([a] + tail) + '.'
                return 'Everyone, ' + t if getattr(self, 'every', False) else cap(t)
            if self.modal:
                m = ('want', 'wants', 'wanted') if self.modal == 'desire' else ('need', 'needs', 'needed')
                past = self.tense == 'past'
                o = ' '.join(['to', base] + tail)
                if self.kind == 'question' and self.wh in ('yesno', None):
                    return cap(f"{'did' if past else 'does' if third else 'do'} {sub} {no}{m[0]} {o}?")
                if self.kind == 'question':
                    return cap(
                        f"{ {'whom':'who','many':'how many','howmuch':'how much','yesno':''}.get(self.wh,self.wh)} {'did' if past else 'does' if third else 'do'} {sub} {no}{m[0]} {o}?"
                    )
                return cap(
                    f"{sub} {(('did' if past else 'does' if third else 'do')+' not '+m[0]) if neg else m[2] if past else m[1] if third else m[0]} {o}."
                )

            def finite(q=False):
                """(auxiliary, rest) of the verb group"""
                n = ' not' if neg and not q else ''
                t = self.tense
                if t == 'fut':
                    return 'will', base
                if t in ('prog', 'pastprog'):
                    return be['pres' if t == 'prog' else 'past'], V[4]
                if t == 'perf':
                    return ('has' if third else 'have'), V[3]
                if t == 'pastperf':
                    return 'had', V[3]
                if t == 'used':
                    return 'used', ('to ' + base)
                if t == 'subj':
                    return ('may' if p == 3 else 'should'), base
                if t == 'past':
                    return ('did', base) if (neg or q) else ('', V[2])
                return (('does' if third else 'do'), base) if (neg or q) else ('', V[1] if third else base)

            always = ['always'] if alw else []
            if self.kind == 'question':
                a, b = finite(True)
                if self.tense == 'subj':
                    a = 'should' if p != 1 else 'may'
                w = self.wh
                rest = ' '.join(always + (['not'] if neg else []) + [b] + tail)
                if w == 'yesno':
                    return cap(f'{a} {sub} {rest}?')
                if w in ('who',) and (
                    self.subj is None
                    or self.subj.pro
                    and self.subj.head.sign == 'tm'
                    and not any(True for _ in self.np)
                ):
                    third = True
                    t = self.tense
                    v = {
                        'pres': V[1],
                        'past': V[2],
                        'fut': 'will ' + base,
                        'prog': 'is ' + V[4],
                        'pastprog': 'was ' + V[4],
                        'perf': 'has ' + V[3],
                        'pastperf': 'had ' + V[3],
                        'subj': 'should ' + base,
                        'used': 'used to ' + base,
                    }[t]
                    return cap(' '.join(['who', ('not ' if neg else '') + v] + tail)) + '?'
                if w == 'what' and self.lv is None and self.verb == 'do' and self.obj is None:
                    return cap(f'what {a} {sub} {rest}?')
                if w == 'whom':
                    x = next((q for q in self.pp if q[1].who), None)
                    return (
                        cap(f"{'who' } {a} {sub} {rest}" + (' ' + {'liy(for)': 'for'}.get(x[0], x[0]) if x else ''))
                        + '?'
                    )
                q = {
                    'what': 'what work' if job else 'what',
                    'when': 'when',
                    'how': 'how',
                    'who': 'who',
                    'whose': 'whose',
                    'many': 'how many',
                    'howmuch': 'how much',
                    'where': 'where',
                    'why': 'why',
                }[w]
                return cap(f'{q} {a} {sub} {rest}?')
            a, b = finite()
            if self.tense == 'subj' and p == 3 and S is not None and S.noun is not None and S.noun.sign == 'allah':
                return cap(' '.join(['may', sub] + (['not'] if neg else []) + [b] + tail)) + '.'
            words = [sub] + ([a] if a else []) + (['not'] if neg and a else []) + always + [b] + tail
            return cap(' '.join(([pre + (',' if pre != 'perhaps' else '')] if pre else []) + words)) + '.'
        # ---- no verb: states, needs, description, identity
        t = self.tense if self.tense in ('past', 'fut') else 'pres'
        b = 'will be' if t == 'fut' else be[t]
        nn = ' not' if neg else ''
        sub = subject()
        tail = loc + pps() + post + time
        if self.rain:
            a, r = ('will', 'rain') if t == 'fut' else (('was' if t == 'past' else 'is'), 'raining')
            return (
                cap(' '.join([a, 'it', no + r] + tail)) + '?'
                if self.wh == 'yesno'
                else cap(' '.join(['it', a + nn, r] + tail)) + '.'
            )
        if self.know:
            h = third
            o = (' ' + np_en(self.obj)) if self.obj is not None else ''
            d = 'did' if t == 'past' else 'does' if h else 'do'
            if self.wh:
                return cap(f'{d} {sub} {no}know{o}?')
            return cap(f"{sub} {d+' not know' if neg else 'knew' if t=='past' else 'knows' if h else 'know'}{o}.")
        if self.exam:
            o = np_en(self.obj, 'obj', 'obj') if self.obj.poss is not None else 'the exam'
            return (
                cap(
                    ' '.join(
                        [
                            sub,
                            (
                                ('will not ' if neg else 'will ') + self.exam
                                if t == 'fut'
                                else 'did not ' + self.exam if neg else self.exam + 'ed'
                            ),
                            o,
                        ]
                        + tail
                    )
                )
                + '.'
            )
        if self.open:
            v = ('want', 'wants') if self.state == 'desire' else ('need', 'needs')
            return (
                cap(f"{sub} {'does' if third else 'do'} not {v[0]} it.")
                if neg
                else cap(f"{sub} {v[1] if third else v[0]}…")
            )
        if self.state in ('desire', 'necessary') and self.obj is not None:
            v = ('want', 'wants') if self.state == 'desire' else ('need', 'needs')
            o = np_en(self.obj, 'obj', 'obj' if self.obj.noun is None or self.obj.noun.kin else 'pred')
            if self.kind == 'question':
                does = f"{'does' if third else 'do'} {sub} {no}{v[0]}"
                if self.obj.many:  # how much tea do you want?
                    return cap(' '.join([o, does] + tail)) + '?'
                ask = [self.wh] if self.wh in ('where', 'when', 'why') else []
                return cap(' '.join(ask + [does, o] + tail)) + '?'
            return cap(
                f"{sub} {('does not ' if third else 'do not ')+v[0] if neg else v[1] if third else v[0]} {' '.join([o]+tail)}."
            )
        if self.state in ('desire', 'necessary') and self.obj is None:
            v = 'want' if self.state == 'desire' else 'need'
            return cap(' '.join([f"what {'does' if third else 'do'} {sub} {no}{v}"] + tail)) + '?'
        if self.state and self.wh in (None, 'yesno'):
            pr = ('very ' if getattr(self, 'very', None) else '') + STATE[self.state][0]
            if self.wh == 'yesno':
                return cap(f'{b} {sub} {no}{pr}{(" "+" ".join(tail)) if tail else ""}?')
            return cap(' '.join([sub, b + nn, pr] + tail)) + '.'
        if self.wh and self.wh not in ('yesno', 'many'):
            w = {
                'what': 'what',
                'when': 'when',
                'who': 'who',
                'how': 'how',
                'whose': 'whose',
                'whom': 'who',
                'howmuch': 'how much',
                'where': 'where',
                'why': 'why',
            }[self.wh]
            if self.wh == 'why' and (self.pred is not None or self.state):
                return cap(
                    f"why {b} {sub} {no}{self.pred.adj[0] if self.pred is not None else STATE[self.state][0]}{(' '+' '.join(tail)) if tail else ''}?"
                )
            if self.wh == 'what' and S is not None and S.noun is not None:
                if S.noun.sign == 'time' and not S.poss:
                    return 'What time is it?'
                if S.noun.sign == 'name' and S.poss is None and S.gen is None:
                    return 'What is your name?'
                if S.noun.sign == 'age' and S.gen is not None:
                    return cap(f"how old {'are' if S.gen.conj else 'is'} {np_en(S.gen, 'subj', 'gen')}?")
                if S.noun.sign == 'age' and S.poss is not None:
                    return cap(f"how old {'are you' if S.poss.p==2 else 'am I' if S.poss.p==1 else 'is he'}?")
            if self.wh == 'whose' and len(self.np) > 1 and self.np[0].pro and not self.np[1].noun.human:
                it = 'that' if self.np[0].head.sign == 'that' else 'this'
                return cap(f'{np_en(self.np[1])} {be[t]} {it}?')
            if self.wh == 'whose':
                return (
                    cap(
                        f"{np_en(self.np[0])} {be[t] if t!='fut' else 'will'} {'this' if len(self.np)<2 else np_en(self.np[1],'subj','subj')}?"
                    )
                    if len(self.np) < 2 or not self.np[0].pro
                    else cap(f"{np_en(self.np[1])} {be[t]} {np_en(self.np[0],'subj','subj')}?")
                )
            if S is None and self.wh == 'who' and (self.pred is not None or self.state):
                what = self.pred.adj[0] if self.pred is not None else STATE[self.state][0]
                return (
                    cap(
                        ' '.join(
                            ['who', ('will be' if t == 'fut' else 'was' if t == 'past' else 'is') + nn, what] + tail
                        )
                    )
                    + '?'
                )
            if S is None:
                return cap(w + '?')
            if self.pred is not None and self.wh == 'how':
                return cap(f'how {self.pred.adj[0]} {b} {sub}?')
            if self.wh == 'where' and S == NP(S.head) and S.noun is not None and S.noun.zero:
                sub = 'the ' + sub  # 'school' alone means the activity: I am at school
            if t == 'fut':
                return cap(f"{w} will {sub} {no}be{(' '+' '.join(tail)) if tail else ''}?")
            if neg:
                return cap(' '.join([w, b, sub, 'not'] + tail)) + '?'
            return cap(f"{w} {b} {sub}{(' '+' '.join(tail)) if tail else ''}?")
        if self.pred is not None:
            pr = ('very ' if self.pred.very else '') + self.pred.adj[0]
            if S is None:
                sub = 'it' if self.pred.sign not in ('happiness', 'ill', 'unwell', 'upset', 'thirst', 'busy') else 'I'
                b = b if sub == 'it' else ('am' if t == 'pres' else 'was' if t == 'past' else b)
            if self.pred.sign == 'admire':
                pass
            if self.wh == 'yesno':
                return cap(f"{b} {sub} {no}{pr}{(' '+' '.join(tail)) if tail else ''}?")
            return (
                cap(
                    ' '.join(
                        ([pre + (',' if pre != 'perhaps' else '')] if pre else [])
                        + [sub, b + nn + (' always' if alw else ''), pr]
                        + tail
                    )
                )
                + '.'
            )
        if self.age:
            o = np_en(self.obj) + ' old'
            return cap(f'{b} {sub} {no}{o}?') if self.wh == 'yesno' else cap(' '.join([sub, b + nn, o] + tail)) + '.'
        if (
            not verbal_(self)
            and S is None
            and self.pred is None
            and not self.loc
            and not self.pp
            and len(self.time) == 1
            and self.time[0][2] == 'clock'
        ):
            return f"It is {self.time[0][0][3:]}."
        if self.lang:
            o, h = np_en(self.obj), p == 3 and k == 's'
            return (
                cap(f"{'does' if h else 'do'} {sub} {no}know {o}?")
                if self.wh == 'yesno'
                else cap(
                    f"{sub} {('does not know' if h else 'do not know') if neg else 'knows' if h else 'know'} {o}."
                )
            )
        # 'my car is' = I have a car
        if self.own():
            w = {'my': 'I', 'your': 'you', 'our': 'we'}.get(S.poss.en, 'he')
            o = np_en(NP(S.head, adjs=S.adjs, num=S.num), 'obj', 'pred')
            h = w == 'he'
            if self.wh == 'yesno':
                return (
                    cap(' '.join(['did' if t == 'past' else 'does' if h else 'do', w, no + 'have', o] + tail)) + '?'
                )
            return (
                cap(
                    ' '.join(
                        [
                            w,
                            (
                                {'past': 'did not have', 'fut': 'will not have'}.get(
                                    t, 'does not have' if h else 'do not have'
                                )
                                if neg
                                else {'past': 'had', 'fut': 'will have'}.get(t, 'has' if h else 'have')
                            ),
                            o,
                        ]
                        + tail
                    )
                )
                + '.'
            )
        if (
            S is not None
            and self.obj is not None
            and (
                (
                    S.pro
                    and not S.conj
                    or S.noun is not None
                    and S.noun.human
                    and self.obj.poss is None
                    and self.obj.gen is None
                )
                and self.obj.noun is not None
                and not self.obj.noun.human
                or self.has
            )
        ):
            if S.pro and S.head.sign in ('that', 'it') and not self.has:
                sub = 'that' if S.head.sign == 'that' else 'this'
            elif self.obj.many and self.wh == 'many':  # how many brothers do you have?
                does = 'did' if t == 'past' else 'does' if third else 'do'
                return cap(' '.join([np_en(self.obj, 'obj', 'pred'), does, sub, no + 'have'] + tail)) + '?'
            else:
                o = np_en(self.obj, 'obj', 'pred')
                v = 'will have' if t == 'fut' else 'had' if t == 'past' else 'has' if third else 'have'
                if self.wh == 'yesno':
                    return cap(
                        f"{'did' if t=='past' else 'does' if third else 'do'} {sub} {no}have {o}{(' '+' '.join(tail)) if tail else ''}?"
                    )
                return (
                    cap(
                        ' '.join(
                            [
                                sub,
                                (
                                    (
                                        {'have': 'do not have', 'has': 'does not have', 'had': 'did not have'}.get(
                                            v, 'will not have'
                                        )
                                    )
                                    if neg
                                    else v
                                ),
                                o,
                            ]
                            + tail
                        )
                    )
                    + '.'
                )
        if S is not None and self.obj is not None:
            o = self.obj
            several = S.person()[1] == 'p' and S.person()[0] != 2  # we are students; 'aap' is one person
            if several and o.noun is not None and o.noun.human and o.noun.sign not in ('family', 'people'):
                o = replace(o, many2=True)
            if self.wh == 'yesno':
                return cap(f"{b} {sub} {no}{np_en(o, 'obj', 'pred')}{(' '+' '.join(tail)) if tail else ''}?")
            return cap(' '.join([sub, b + nn, np_en(o, 'obj', 'pred')] + tail)) + '.'
        if (
            S is not None
            and S.noun is not None
            and S.noun.sign in ('holiday', 'friday')
            and self.time
            and S.poss is None
            and not self.loc
            and not self.pp
        ):
            return (
                cap(
                    f"{self.time[0][0].removeprefix('on ')} {'was' if t=='past' else 'is'}{nn} a holiday{'?' if self.wh else ''}"
                    + ('' if self.wh else '.')
                )
                if self.wh != 'yesno'
                else cap(f"is {self.time[0][0].removeprefix('on ')} {no}a holiday?")
            )
        if (
            S is not None
            and (S.pro or S.noun is not None and S.noun.human)
            and not S.conj
            and time
            and tail == time
            and not self.aux
            and not neg
            and not self.wh
        ):
            return cap(' '.join(time) + ', ' + sub + '…')
        if S is not None and (tail or self.aux or neg):
            if not tail and S.pro and not S.conj:
                return cap(' '.join([sub, b + nn])) + '.'
            if not tail and S.name and neg:
                return cap(f'{sub} {b} not here.')
            if not tail:
                return (
                    cap(
                        (
                            'there '
                            + ('are' if k == 'p' else 'is' if t == 'pres' else 'was' if t == 'past' else 'will be')
                            + (' no ' if neg else ' ')
                            + (
                                np_en(S, 'obj', 'pred')
                                if not neg
                                else (
                                    np_en(S, 'obj', 'pred').replace('a ', '', 1)
                                    if np_en(S, 'obj', 'pred').startswith('a ')
                                    else np_en(S, 'obj', 'pred')
                                )
                            )
                        )
                    )
                    + '.'
                )
            if tail == time and not self.loc and neg and (S.pro or S.name or S.noun is not None and S.noun.human):
                tail = ['here'] + tail  # 'teacher today not'
            if self.exists and (tail != time) and self.wh in (None, 'yesno'):
                is_are = {'pres': 'are' if k == 'p' else 'is', 'past': 'were' if k == 'p' else 'was'}.get(
                    t, 'will be'
                )
                thing = np_en(S, 'obj', 'pred')
                thing = 'no ' + thing.removeprefix('a ').removeprefix('an ') if neg else thing
                if self.wh:
                    return cap(' '.join([is_are, 'there', thing] + tail)) + '?'
                return cap(' '.join(['there', is_are, thing] + tail)) + '.'
            if self.wh == 'yesno':
                return cap(f"{b} {sub} {no}{' '.join(tail)}?")
            return cap(' '.join([sub, b + nn] + tail)) + ('?' if self.wh == 'many' else '.')
        if self.wh == 'many' and self.np:
            return cap(np_en(self.np[0])) + '?'
        if S is None and len(self.time) >= 2 and not self.loc and not self.pp:
            return cap(
                f"{self.time[0][0]} {'was' if t=='past' else 'is'}{nn} {self.time[1][0].replace('on ','')}{'?' if self.wh else '.'}"
            )
        w = [sub] if S is not None else []
        w += tail
        return cap(' '.join(w)) + ('.' if len(w) > 1 else '')

    # ------------------------------------------------------------ Urdu
    def urdu(self):
        return copy(self).build_urdu()  # a copy, because the sentence is changed on the way

    def build_urdu(self):
        me = self.subj if self.subj is not None else NP(lex('tm')) if self.kind == 'imperative' else None

        def own(n):
            same = (
                n is not None
                and me is not None
                and me.pro
                and not me.conj
                and n.poss is not None
                and n.poss.cat == 'POSS'
                and n.poss.p == me.head.p
                and me.head.p < 3
                and (me.head.p == 2 or n.poss.n == me.head.n)
            )
            return replace(n, poss=lex('apna(zati)')) if same else n

        if verbal_(self) or self.state or getattr(self, 'exam', None):
            self.obj, self.dest, self.dat = own(self.obj), own(self.dest), own(self.dat)
        self.pp = [(post, own(n)) for post, n in self.pp]

        def polite(n):
            """'my father' as a subject: میرے والد, plural out of respect"""
            t = np_ur(n)
            if n.noun is None or n.noun.sign not in RESPECT:
                return t
            if n.gen is not None:
                return t.replace(' کا ', ' کے ', 1)
            return t.replace(agree(n.poss.ur, 'm', 's', False), agree(n.poss.ur, 'm', 'p', False), 1) if n.poss else t

        p, k, g = self.pgn()
        S = self.subj
        k = 'p' if S is not None and self.respect else k
        tm = S is not None and S.pro and S.head.sign in ('tm', 'tmhein')
        aap = S is not None and S.pro and S.head.sign == 'aap'
        pl = k == 'p' or p == 2
        aux = 'ہوں' if p == 1 and k == 's' else 'ہو' if (p == 2 and not aap) else 'ہیں' if pl else 'ہے'
        was = ('تھیں' if pl else 'تھی') if g == 'f' else ('تھے' if pl else 'تھا')
        ta = lambda x: ('دی' if x == 'دے' else x) + ('تی' if g == 'f' else 'تے' if pl else 'تا')
        rha = 'رہی' if g == 'f' else 'رہے' if pl else 'رہا'

        def suf(st, x):
            if st == 'دے':
                return {'وں': 'دوں', 'و': 'دو', 'یں': 'دیں', 'ے': 'دے'}[x]
            if st == 'ہو':
                return {'وں': 'ہوں', 'و': 'ہو', 'یں': 'ہوں', 'ے': 'ہو'}[x]
            if st[-1] in 'اآ':
                return st + {'وں': 'ؤں', 'و': 'ؤ', 'یں': 'ئیں', 'ے': 'ئے'}[x]
            return st + x

        def sub(st):
            return suf(st, 'وں' if p == 1 and k == 's' else 'و' if (p == 2 and not aap) else 'یں' if pl else 'ے')

        ga = 'گی' if g == 'f' else 'گے' if pl else 'گا'
        neg = ['نہیں'] if self.neg else []
        time = [t[1] for t in self.time]
        loc = [x.ur for x in self.loc]
        adv = [a.ur for a in self.adv]
        pp = [with_post(n, 'towards' if post == 'at' and self.verb == 'see' else post) for post, n in self.pp]
        sbj = np_ur(S, False, True) if S is not None else ''
        if (
            S is not None
            and S.poss is not None
            and (S.noun is not None and S.noun.sign in RESPECT if S.conj else self.respect)
        ):
            sbj = sbj.replace(agree(S.poss.ur, 'm', 's', False), agree(S.poss.ur, 'm', 'p', False), 1)
        elif S is not None and S.gen is not None and not S.conj and self.respect:
            sbj = sbj.replace(' کا ', ' کے ', 1)  # علی کے والد
        q = '؟' if self.kind == 'question' else '۔'
        yn = ['کیا'] if self.wh == 'yesno' else []
        whw = {'what': 'کیا', 'when': 'کب', 'who': 'کون', 'where': 'کہاں', 'why': 'کیوں'}.get(self.wh)
        if self.wh == 'how':
            whw = 'کیسی' if g == 'f' else 'کیسے' if pl else 'کیسا'
        if self.wh == 'howmuch':
            whw = 'کتنا'
        if self.verb is not None or self.lv is not None:
            key = self.verb if self.lv is None else 'be' if self.intr else 'do'
            st, per = LVV[self.lv] if self.lv in LVV else (VERBS[key][1], VERBS[key][2])
            trans = (VERBS[key][3] or bool(self.lv)) and not self.intr
            obj = []
            ln = []
            og, on = 'm', 's'
            if self.lv:
                _, nu, ng, mark = LV[self.lv]
                ln = (['بہت'] if getattr(self, 'much', False) else []) + [nu]
                if ng:
                    og = ng
                if self.obj is not None:
                    o = self.obj
                    if mark == 'gen':
                        obj = [
                            (
                                agree(o.head.stem, ng, 's', False)
                                if o.pro and not o.conj
                                else np_ur(o, True) + ' ' + agree('ک', ng, 's', False)
                            )
                        ]
                    elif mark == 'se':
                        obj = [np_ur(o, True) + ' سے']
                    elif mark == 'par':
                        obj = [np_ur(o, True) + ' پر']
                    elif mark == 'ko' or o.pro or (o.noun is not None and o.noun.human):
                        obj = [o.head.dat if o.pro and not o.conj else np_ur(o, True) + ' کو']
                    else:
                        obj = [np_ur(o)]
                        og, on = (o.person()[2] or 'm', o.person()[1]) if not ng else (og, on)
            else:
                if self.dat is not None:
                    obj.append(
                        self.dat.head.dat if self.dat.pro and not self.dat.conj else np_ur(self.dat, True) + ' کو'
                    )
                if self.obj is not None:
                    o = self.obj
                    if (
                        o.pro
                        or getattr(self, 'objko', False)
                        or (o.noun is not None and o.noun.human and not (o.name and self.verb == 'play'))
                    ):
                        obj.append(o.head.dat if o.pro and not o.conj else np_ur(o, True) + ' کو')
                    else:
                        obj.append(np_ur(o))
                        og, on = o.person()[2] or 'm', o.person()[1]
            if self.dest is not None:
                to = self.dest.noun is not None and self.dest.noun.human and not self.dest.noun.place
                pp = pp + [np_ur(self.dest, True) + ' کے پاس' * bool(to)]  # 'to the doctor'
            # مجھے چائے پسند ہے
            if self.lv == 'admire' and S is not None and self.verb is None and self.obj is not None:
                d = S.head.dat if S.pro and not S.conj else np_ur(S, True) + ' کو'
                on = 'p' if self.obj.noun is not None and self.obj.noun.sign in RESPECT else self.obj.person()[1]
                return (
                    ' '.join(
                        yn
                        + time
                        + [d]
                        + pp
                        + [polite(self.obj), 'پسند']
                        + neg
                        + [
                            (
                                (
                                    'ہیں'
                                    if on == 'p' or self.obj.pro and self.obj.head.sign == 'aap'
                                    else 'ہو' if self.obj.pro and self.obj.head.p == 2 else 'ہے'
                                )
                                if self.tense != 'past'
                                else 'تھا'
                            )
                        ]
                    )
                    + q
                )
            if self.modal and S is not None:
                inf = 'دینا' if st == 'دے' else st + 'نا'
                if self.modal == 'desire':
                    return (
                        ' '.join(
                            yn
                            + adv
                            + time
                            + [sbj]
                            + loc
                            + pp
                            + obj
                            + ln
                            + ([whw] if whw else [])
                            + [inf]
                            + neg
                            + ['چاہ' + ('تی' if g == 'f' else 'تے' if pl else 'تا')]
                            + ([was] if self.tense == 'past' else [] if self.neg else [aux])
                        )
                        + q
                    )
                return (
                    ' '.join(
                        yn
                        + adv
                        + time
                        + [S.head.dat if S.pro and not S.conj else np_ur(S, True) + ' کو']
                        + loc
                        + pp
                        + obj
                        + ln
                        + ([whw] if whw else [])
                        + [inf]
                        + neg
                        + ['تھا' if self.tense == 'past' else 'ہے']
                    )
                    + q
                )
            if self.kind == 'imperative':
                v = suf(st, 'یں' if aap or self.form == 'subp' else 'و')
                if self.be_so():  # 'be' for a feeling, 'become' for a habit
                    v = 'ہو' if self.pred.sign in FEELINGS else 'بنو'
                    obj = [adj_ur(self.pred, 'm', 's')]
                return (
                    ' '.join(
                        (['سب'] if getattr(self, 'every', False) else [])
                        + adv
                        + time
                        + loc
                        + pp
                        + obj
                        + ln
                        + (['مت'] if self.neg else [])
                        + [v]
                    )
                    + '۔'
                )
            t = self.tense
            w = [whw] if whw else []
            nounneg = neg
            if self.wh == 'who':
                sbj = 'کون' if t not in ('past', 'perf', 'pastperf') or not trans else 'کس'
                w = []
                p, k, g, pl = 3, 's', self.g or 'm', False
                aux = 'ہے'
                was = 'تھی' if g == 'f' else 'تھا'
                rha = 'رہی' if g == 'f' else 'رہا'
                ga = 'گی' if g == 'f' else 'گا'
                ta = lambda x: ('دی' if x == 'دے' else x) + ('تی' if g == 'f' else 'تا')
            if t == 'pres':
                v = [ta(st)] + ([] if self.neg else [aux])
            elif t == 'used':
                v = [ta(st), was]
            elif t == 'prog':
                v = [st, rha] + ([] if self.neg else [aux])
            elif t == 'pastprog':
                v = [st, rha, was]
            elif t == 'fut':
                v = [sub(st) if self.wh != 'who' else suf(st, 'ے'), ga]
            elif t == 'subj':
                v = [sub(st)]
            else:
                chuk = self.perf is not None
                if chuk:
                    v = [st, 'چکی' if g == 'f' else 'چکے' if pl else 'چکا', was if t == 'pastperf' else aux]
                    return ' '.join(yn + adv + time + [sbj] + loc + pp + obj + ln + w + nounneg + v) + q
                if trans:
                    f = per[1] if og == 'f' else per[2] if on == 'p' else per[0]
                    if S is not None or self.wh == 'who':
                        sbj = (
                            (sbj + ' نے')
                            if self.wh == 'who'
                            else (
                                'میں نے'
                                if S.pro and S.head.p == 1 and k == 's' and not S.conj
                                else (
                                    'اس نے'
                                    if S.pro and S.head.p == 3 and not S.conj
                                    else (S.head.ur if S.pro and not S.conj else np_ur(S, True)) + ' نے'
                                )
                            )
                        )
                    v = [f] + ({'perf': ['ہے'], 'pastperf': ['تھی' if og == 'f' else 'تھا']}.get(t, []))
                else:
                    v = [per[1] + ('ں' if pl and t == 'past' else '') if g == 'f' else per[2] if pl else per[0]] + (
                        {'perf': [aux], 'pastperf': [was]}.get(t, [])
                    )
            if self.neg and t == 'pres':
                v = v
            return ' '.join(x for x in yn + adv + time + [sbj] + loc + pp + obj + ln + w + nounneg + v if x) + q
        t = self.tense if self.tense in ('past', 'fut') else 'pres'
        cop = was if t == 'past' else (sub('ہو') + ' ' + ga if t == 'fut' else aux)
        if t == 'fut' and p == 3 and not pl:
            cop = 'ہوگی' if g == 'f' else 'ہوگا'
        if self.rain:
            return (
                ' '.join(
                    yn
                    + adv
                    + time
                    + loc
                    + pp
                    + ['بارش']
                    + neg
                    + ({'past': ['ہو رہی تھی'], 'fut': ['ہوگی']}.get(t, ['ہو رہی' if self.neg else 'ہو رہی ہے']))
                )
                + q
            )
        dative = lambda: S.head.dat if S.pro and not S.conj else np_ur(S, True) + ' کو'
        if self.know:
            return (
                ' '.join(
                    yn
                    + time
                    + [dative()]
                    + ([np_ur(self.obj)] if self.obj is not None else [])
                    + ['معلوم']
                    + neg
                    + (['تھا'] if t == 'past' else [] if self.neg else ['ہے'])
                )
                + q
            )
        if self.exam:
            w = 'پاس' if self.exam == 'pass' else 'فیل'
            v = (
                [w, 'نہیں ہوئی' if g == 'f' else 'نہیں ہوئے' if pl else 'نہیں ہوا']
                if self.neg and t != 'fut'
                else (
                    neg + [w, 'ہو', sub('جا'), ga]
                    if t == 'fut'
                    else [w, 'ہو', 'گئی' if g == 'f' else 'گئے' if pl else 'گیا']
                )
            )
            return (
                ' '.join(
                    yn
                    + adv
                    + time
                    + [sbj, np_ur(self.obj, True) if self.obj.poss is not None else 'امتحان', 'میں']
                    + v
                )
                + q
            )
        if self.open:
            if self.neg:
                return ' '.join(time + [dative(), 'نہیں چاہیے' if self.state == 'desire' else 'ضرورت نہیں ہے']) + '۔'
            return (
                ' '.join(
                    time
                    + (
                        [sbj, 'چاہ' + ('تی' if g == 'f' else 'تے' if pl else 'تا'), aux]
                        if self.state == 'desire'
                        else [dative(), 'ضرورت ہے']
                    )
                )
                + '…'
            )
        if self.state in ('desire', 'necessary') and self.obj is not None:
            o = self.obj
            ask = [whw] if self.wh in ('where', 'when', 'why') else []
            if self.state == 'desire':
                return (
                    ' '.join(
                        yn
                        + time
                        + [dative()]
                        + loc
                        + pp
                        + [np_ur(o)]
                        + ask
                        + neg
                        + ['چاہئیں' if o.person()[1] == 'p' and o.num is not None else 'چاہیے']
                    )
                    + q
                )
            return ' '.join(yn + time + [dative()] + loc + pp + [np_ur(o, True), 'کی ضرورت'] + ask + neg + ['ہے']) + q
        if self.state in ('desire', 'necessary') and self.obj is None:
            need = ['کیا'] + neg + ['چاہیے'] if self.state == 'desire' else ['کس چیز کی ضرورت'] + neg + ['ہے']
            return ' '.join(time + [dative()] + loc + pp + need) + '؟'
        if self.state and self.wh == 'who' and S is None:
            u, sg = STATE[self.state][1:]
            return (
                ' '.join(
                    time + ['کسے'] + loc + pp + [u] + neg + ['ہے' if t == 'pres' else 'تھی' if sg == 'f' else 'تھا']
                )
                + '؟'
            )
        if self.state:
            u, sg = STATE[self.state][1:]
            ask = [whw] if whw and self.wh != 'yesno' else []
            v = (
                {'thirst': 'لگی ہے', 'shame': 'آ رہی ہے'}.get(self.state, 'ہے')
                if t == 'pres' and not self.neg
                else 'ہے' if t == 'pres' else ('تھی' if sg == 'f' else 'تھا')
            )
            return (
                ' '.join(
                    yn
                    + time
                    + [dative()]
                    + loc
                    + pp
                    + (['بہت'] if getattr(self, 'very', None) else [])
                    + [u]
                    + ask
                    + neg
                    + [v]
                )
                + q
            )
        if self.age:
            return (
                ' '.join(
                    yn
                    + adv
                    + time
                    + [sbj]
                    + [np_ur(self.obj), 'کے' if pl else 'کی' if g == 'f' else 'کا']
                    + neg
                    + [cop]
                )
                + q
            )
        if (
            not verbal_(self)
            and S is None
            and self.pred is None
            and not loc
            and not pp
            and len(self.time) == 1
            and self.time[0][2] == 'clock'
        ):
            return (
                self.time[0][1].replace('ایک بجے', 'ایک بجا')
                + (' ہے' if self.time[0][1].startswith('ایک ') else ' ہیں')
                + '۔'
            )
        if self.lang:
            return ' '.join(yn + time + [dative(), np_ur(self.obj)] + neg + (['آتی'] if self.neg else ['آتی ہے'])) + q
        head = yn + adv + time + ([sbj] if sbj else []) + loc + pp
        if self.wh and self.wh not in ('yesno', 'many'):
            if (
                self.wh == 'what'
                and S is not None
                and S.noun is not None
                and S.noun.sign == 'name'
                and S.poss is None
                and S.gen is None
            ):
                return 'آپ کا نام کیا ہے؟'
            if self.wh == 'what' and S is not None and S.noun is not None and S.noun.sign == 'time':
                return 'کیا وقت ہوا ہے؟'
            if self.wh == 'whose':
                thing = [np_ur(n) for n in self.np[:2]]
                if len(thing) < 2 or not self.np[0].pro:  # 'this is whose book'
                    thing = ([] if len(thing) > 1 else ['یہ']) + thing[::-1]
                return ' '.join(thing + ['ہے']) + '؟'
            if self.wh == 'howmuch' and S is not None:
                whw = 'کتنے کا' if S.pro else 'کتنے ' + agree('ک', S.person()[2] or 'm', S.person()[1], False)
            if S is None and self.pred is None:
                return (whw or 'کون') + '؟'
            if S is None and self.wh == 'who':  # who is ill?
                return (
                    ' '.join(head + [whw, adj_ur(self.pred, 'm', 's')] + neg + ['تھا' if t == 'past' else 'ہے']) + '؟'
                )
            return (
                ' '.join(
                    head
                    + ([adj_ur(self.pred, g, 'p' if pl else 's')] if self.pred is not None else [])
                    + [whw or 'کون']
                    + neg
                    + [cop]
                )
                + '؟'
            )
        if self.pred is not None:
            if S is None and self.pred.sign in ('happiness', 'ill', 'unwell', 'upset', 'busy'):
                head = yn + adv + time + ['میں'] + loc + pp
                cop = {
                    'pres': 'ہوں',
                    'past': 'تھا' if self.sp == 'm' else 'تھی',
                    'fut': 'ہوں گا' if self.sp == 'm' else 'ہوں گی',
                }[t]
            return ' '.join(head + [adj_ur(self.pred, g, 'p' if pl else 's')] + neg + [cop]) + q
        if self.has:
            o = self.obj
            og = o.person()[2] or 'm'
            op = o.many or o.person()[1] == 'p' or o.num.sign != '1'
            c = {
                'pres': 'ہیں' if op else 'ہے',
                'past': ('تھیں' if op else 'تھی') if og == 'f' else 'تھے' if op else 'تھا',
                'fut': 'ہوں گے' if op else 'ہوگا',
            }[t]
            return (
                ' '.join(
                    yn
                    + adv
                    + time
                    + [
                        (
                            agree(S.head.stem, og, 'p' if op else 's', False)
                            if S.pro and not S.conj
                            else np_ur(S, True) + (' کی' if og == 'f' else ' کے' if op else ' کا')
                        ),
                        np_ur(o),
                    ]
                    + neg
                    + [c]
                )
                + q
            )
        if (
            S is not None
            and self.obj is not None
            and (
                S.pro
                and not S.conj
                and S.head.sign not in ('that', 'it')
                or S.noun is not None
                and S.noun.human
                and self.obj.poss is None
                and self.obj.gen is None
            )
            and self.obj.noun is not None
            and not self.obj.noun.human
        ):
            o = self.obj
            og = o.person()[2] or 'm'
            op = o.person()[1] == 'p'
            event = o.noun.sign in EVENTS
            c = 'ہیں' if op else 'ہے'
            if t == 'past':
                c = 'تھی' if og == 'f' else 'تھے' if op else 'تھا'
            if t == 'fut':
                c = 'ہوگی' if og == 'f' else 'ہوگا'
            return (
                ' '.join(
                    yn
                    + adv
                    + time
                    + loc
                    + pp
                    + [
                        (
                            (agree(S.head.stem, og, 'p' if op else 's', False) if event else S.head.stem + 'ے پاس')
                            if S.pro
                            else np_ur(S, True)
                            + ' '
                            + (agree('ک', og, 'p' if op else 's', False) if event else 'کے پاس')
                        ),
                        np_ur(o),
                    ]
                    + neg
                    + [c]
                )
                + q
            )
        if (
            S is not None
            and self.obj is not None
            and self.obj.noun is not None
            and self.obj.noun.sign in RESPECT
            and self.obj.poss is not None
            and k == 's'
            and p == 3
        ):
            return (
                ' '.join(
                    head
                    + [
                        np_ur(self.obj).replace(
                            agree(self.obj.poss.ur, 'm', 's', False), agree(self.obj.poss.ur, 'm', 'p', False), 1
                        )
                    ]
                    + neg
                    + ['تھے' if t == 'past' else 'ہیں']
                )
                + q
            )
        if S is not None and self.obj is not None:
            return (
                ' '.join(
                    head
                    + [
                        (
                            agree(self.obj.poss.ur, g, k, False)
                            if self.obj.head is None and self.obj.poss is not None and not self.obj.adjs
                            else np_ur(self.obj)
                        )
                    ]
                    + neg
                    + [cop]
                )
                + q
            )
        # 'my book is' = میرے پاس کتاب ہے
        if S is not None and self.own() and not S.noun.human:
            o = NP(S.head, adjs=S.adjs, num=S.num)
            og, on = o.person()[2] or 'm', o.person()[1]
            c = {
                'pres': 'ہیں' if on == 'p' else 'ہے',
                'past': ('تھیں' if on == 'p' else 'تھی') if og == 'f' else 'تھے' if on == 'p' else 'تھا',
                'fut': 'ہوگی' if og == 'f' else 'ہوگا',
            }[t]
            return ' '.join(yn + adv + time + [S.poss.ur + 'ے پاس', np_ur(o)] + neg + [c]) + q
        if (
            S is not None
            and (S.pro or S.noun is not None and S.noun.human)
            and not S.conj
            and time
            and not (loc or pp or self.aux or self.neg or self.wh)
        ):
            return ' '.join(time + [sbj]) + '…'
        if S is not None and (loc or pp or self.aux or self.neg or self.time):
            if self.exists and (loc or pp):
                head = yn + adv + time + loc + pp + [sbj]
            return ' '.join(head + neg + [cop]) + q
        if self.wh == 'many' and self.np:
            return np_ur(self.np[0]) + '؟'
        if S is None and len(self.time) >= 2 and not loc and not pp:
            return ' '.join(yn + [time[0], time[1].replace(' کو', '')] + neg + ['تھا' if t == 'past' else 'ہے']) + q
        w = [x for x in head if x]
        return ' '.join(w) + ('۔' if len(w) > 1 else '')


def verbal_(s):
    return s.verb is not None or s.lv is not None


def cap(t):
    t = ' '.join(t.split()).replace(' ?', '?').replace(' .', '.')
    return t[:1].upper() + t[1:]


# ------------------------------------------------------------------ sentence level
ASKING = ('place', 'purpose', 'accounting')  # with 'what': where, why, how much


def sentences(L):
    """Two sentences signed without lowering the hands: cut where a new subject follows a finished sentence."""
    out, cur = [], []
    for i, x in enumerate(L):
        rest = L[i:]
        first = next((z for z in cur if z.cat != 'TIME'), None)
        asks = first is not None and first.sign in ASKING  # 'place what' + 'you go' is one question
        if first is not None and not asks and first.cat in ('PRO', 'POSS', 'N') and len(rest) > 1 and complete(cur):
            again = x.cat in ('PRO', 'POSS') and complete(rest)  # 'me ill' + 'me hospital go want'
            other = x.cat == 'N' and x.sign not in ASKING and (cur[-1].cat == 'ADJ' or cur[-1].state)
            other = other and rest[-1].cat in ('ADJ', 'WH')  # 'me ill' + 'doctor place what'
            if rest[-1].sign == 'necessary' and not cur[-1].state:  # 'me new car necessary' = I need a new car
                other = False
            if again or other:
                out.append(cur)
                cur = []
        cur.append(x)
    return out + [cur]


def split_clauses(L):
    """Cut a long sign sequence into clauses after a finished verb group."""
    out = []
    cur = []
    done = False
    for i, x in enumerate(L):
        if x.cat == 'PHRASE':
            if cur:
                out.append(cur)
                cur = []
            out.append([x])
            done = False
            continue
        nx = L[i + 1] if i + 1 < len(L) else None
        if (
            done
            and x.sign in ('desire', 'necessary')
            and not any(z.sign in ('desire', 'necessary') for z in cur)
            and (nx is None or nx.sign in ASKING or all(z.cat in ('TIME', 'AUX', 'NEG', 'WH') for z in L[i + 1 :]))
        ):
            cur.append(x)
            continue
        # 'me school go tomorrow'
        if (
            done
            and x.cat == 'TIME'
            and all(z.cat in ('TIME', 'NEG', 'AUX', 'WH') for z in L[i + 1 :])
            and not any(z.cat == 'TIME' for z in cur)
        ):
            cur.append(x)
            continue
        if (
            done
            and not (x.sign in ASKING and nx is not None and nx.sign == 'what')
            and x.cat not in ('ASP', 'AUX', 'PERF', 'NEG', 'WH')
            and not (x.cat == 'V' and cur and cur[-1].cat == 'V')
        ):
            out.append(cur)
            cur = []
            done = False
            if x.cat == 'AND':
                continue
        cur.append(x)
        if x.cat == 'V' or x.cat == 'AUX':
            done = True
        # 'your name what | me ...'
        if x.cat == 'WH' and len(cur) > 1 and nx is not None and nx.cat in ('PRO', 'POSS', 'TIME', 'PHRASE'):
            out.append(cur)
            cur = []
            done = False
    if cur:
        out.append(cur)
    return out


ON_SOMEBODY = {'help', 'respect', 'forgive', 'ignore', 'search', 'punish'}  # these verbs need a person or a thing
THING = {'give', 'see', 'make', 'find', 'snatch', 'beg'}  # verbs that need an object
# 'shut shop' without a subject is a request
ORDER = {'respect', 'help', 'forgive', 'wait', 'ignore', 'use', 'search', 'start', 'shut', 'punish', 'include'}


def verb_last(L):
    """People who hear often sign in English order: 'me want tea', 'me go school', 'where you go'. Put such a clause into the
    order of PSL and Urdu, where the verb comes last. Everything else is returned unchanged."""
    n = len(L)
    # 'where you go' = 'you go where'
    if (
        n > 2
        and L[0].sign in ('place', 'purpose')
        and L[1].sign == 'what'
        and L[2].cat in ('PRO', 'POSS', 'N', 'LET')
    ):
        k = n
        while L[k - 1].cat == 'AUX':
            k -= 1
        return L[2:k] + L[:2] + L[k:]
    i = 0
    while i < n and L[i].cat == 'TIME':
        i += 1
    pre = L[:i]
    j = i
    if i < n and L[i].cat == 'PRO':
        j = i + 1
    elif i + 1 < n and L[i].cat == 'POSS' and L[i + 1].human:
        j = i + 2
    elif i < n and L[i].cat == 'N' and L[i].human:
        j = i + 1
    elif i < n and L[i].cat == 'LET':
        while j < n and L[j].cat == 'LET':
            j += 1
        if j - i < 2:
            return L
    who = L[i:j]
    neg = []
    if j < n and L[j].cat == 'NEG':
        neg = [L[j]]
        j += 1
    if j >= n:
        return L
    x = L[j]
    verbs = [x]
    k = j + 1
    act = lambda z: z.cat == 'V' or bool(z.lv) and not z.state
    if x.sign in ('desire', 'necessary'):
        if not who or who[0].sign == 'it' or x.sign == 'necessary' and who[0].sign == 'that':
            return L
        if k < n and act(L[k]) and not (k + 1 < n and act(L[k + 1])):
            verbs.append(L[k])
            k += 1
    elif not act(x) or not who and not (x.cat == 'V' or x.sign in ORDER):
        return L
    obj = []
    body = {'N', 'NUM', 'LET', 'ULET', 'POSS', 'OWN', 'GEN', 'AND'}
    go = x.v in ('go', 'come', 'walk') or verbs[-1].v in ('go', 'come', 'walk')
    while k < n:
        z = L[k]
        if z.sign in ('desire', 'necessary'):
            break
        if (
            z.cat in body
            or z.cat == 'ADJ'
            and k + 1 < n
            and L[k + 1].cat in ('N', 'ADJ')
            and L[k + 1].sign not in ('desire', 'necessary')
            or z.cat == 'PRO'
            and not go
            and x.sign not in ('desire', 'necessary')
            and not (k + 1 < n and act(L[k + 1]))
        ):
            obj.append(z)
            k += 1
        # a preposition: 'go market with father'
        elif (
            z.cat == 'POST'
            and k + 1 < n
            and L[k + 1].cat in body | {'PRO'}
            and (not obj or not any(q.cat == 'POST' for q in obj))
        ):
            m = k + 1
            while m < n and L[m].cat in body | {'PRO'}:
                m += 1
            if m < n and L[m].cat not in ('TIME', 'AUX', 'WH', 'NEG'):
                return L
            if not (z.sign == 'to' and go):
                obj = L[k + 1 : m] + [z] + obj
            else:
                obj += L[k + 1 : m]
            k = m
        elif z.cat == 'POST' and obj and obj[-1].cat != 'POST':
            obj.append(z)
            k += 1
        else:
            break
    tail = L[k:]
    late = [z for z in tail if z.cat == 'TIME']
    rest = [z for z in tail if z.cat != 'TIME']
    # 'me want school go'
    if (
        x.sign in ('desire', 'necessary')
        and rest
        and len(verbs) == 1
        and act(rest[0])
        and all(z.cat in ('NEG', 'AUX') for z in rest[1:])
    ):
        verbs.append(rest.pop(0))
    # another clause follows
    if obj and len(rest) > 1 and rest[0].cat == 'PRO':
        return pre + who + obj + verbs[::-1] + neg + verb_last(L[k:])
    if any(z.cat not in ('NEG', 'AUX', 'WH') for z in rest) or not obj and len(verbs) < 2 and not late:
        return L
    if go and obj and not any(z.place or z.proper or z.cat == 'LET' for z in obj):
        return L
    end = [z for z in rest if z.cat != 'WH']
    ask = [z for z in rest if z.cat == 'WH']
    if not who and verbs[-1].cat != 'V':
        who = [lex('tm')]
        verbs = [lex('kro')] + verbs
    return pre + late + who + obj + ask + verbs[::-1] + neg + end


def complete(L):
    """Do these signs already make a sentence? Used where the signer lowered the hands."""
    if len(L) < 2:
        return bool(L) and L[0].cat == 'PHRASE'
    x = L[-1]
    # 'me want': what?
    if (
        (L[0].cat == 'PRO' or L[0].human)
        and len(L) == 2
        and (
            x.sign in ('desire', 'necessary')
            or x.v in THING
            or x.lv
            and not x.state
            and x.sign not in OPTIONAL_OBJ | {'help'}
        )
    ):
        return False
    if (
        x.cat in ('PHRASE', 'V', 'AUX', 'PERF', 'ASP', 'NEG', 'WH')
        or x.sign in ('desire', 'necessary')
        or x.lv
        or x.state
        or x.cat == 'ADJ'
    ):
        return True
    if L[0].cat == 'PRO' and len(L) == 2 and x.human and not x.kin:
        return True  # 'me student'
    return (
        L[0].cat == 'POSS'
        and (x.cat in ('LET', 'ULET') or bool(x.human) and len(L) > 2)
        or L[0].sign in ('that', 'it')
        and bool(x.human)
    )


PRAISE = set(
    'good bad beautiful great nice kind honest intelligent brave famous big small new old rich poor strong hardworking'.split()
)


def continues(prev, new):
    """Does the group of signs `new` go on with the sentence `prev`, or does it start another one?"""
    if not prev or not new:
        return True
    a, b, alone = [lex(x) for x in merge_compounds(list(prev))], lex(new[0]), len(new) == 1
    last = a[-1]
    if b.cat in ('AUX', 'ASP', 'PERF', 'NEG', 'WH') or b.sign in ('desire', 'necessary') or b.v == 'do':
        return True
    if b.sign in ASKING and (alone or new[1] == 'what'):
        return True
    if b.cat == 'LET' and last.cat == 'LET':  # spelling goes on
        return True
    if last.cat == 'PHRASE' and last.en.endswith('!') and len(a) == 1 and (b.cat == 'LET' or alone and b.human):
        return True  # 'good morning' + 'teacher'
    if (
        last.cat == 'LET'
        and a[0].cat == 'POSS'
        and len(a) > 1
        and a[1].human
        and (b.state or b.cat == 'ADJ')
        and alone
    ):
        return True  # 'my brother A L I' + 'ill'
    if last.cat == 'WH' and (b.cat == 'V' or b.lv):
        return True
    # the verb comes last
    if alone and (b.cat == 'V' or b.lv) and (last.cat == 'N' or last.state) and not any(x.cat == 'V' for x in a):
        return True
    if (
        alone
        and (b.place or b.proper)
        and last.v in ('go', 'come', 'walk')
        and not any(x.place or x.proper for x in a)
    ):
        return True
    if (
        alone
        and b.cat == 'N'
        and last.sign in PRAISE
        and (a[0].sign in ('that', 'it') or a[0].proper or a[0].human and b.human)
    ):
        return True  # 'he good' + 'teacher'
    return not complete(a)


def repeats(sign):
    """Letters and numbers may follow themselves (A B B A S, 5 5). Any other sign made twice in a row is one word."""
    return lex(sign).cat in ('LET', 'ULET', 'NUM')


def once(signs):
    o = []
    last = None
    for x in signs:
        if x == '|':
            o.append(x)
            continue
        if x != last or repeats(x):
            o.append(x)
        last = x
    while o and o[-1] == '|':
        o.pop()
    return [x for i, x in enumerate(o) if x != '|' or i and o[i - 1] != '|']


def stop(text, mark):
    return text if text[-1:] in tuple('.!?۔؟…') + ('',) else text + mark


def translate(signs, speaker='m'):
    """Sign labels -> text. '|' marks a moment where the hands were lowered: a finished sentence ends there, an unfinished one goes on."""
    signs = once(signs)
    if '|' not in signs:
        return sentence(signs, speaker)
    parts = []
    cur = []
    for x in signs + ['|']:
        if x != '|':
            cur.append(x)
        elif cur:
            parts.append(cur)
            cur = []
    done = [parts[0]] if parts else []
    for g in parts[1:]:
        if continues(done[-1], g):
            done[-1] = done[-1] + g
        else:
            done.append(g)
    R = [sentence(g, speaker) for g in done]
    if len(R) == 1:
        return R[0]
    return dict(
        english=' '.join(stop(r['english'], '.') for r in R if r['english']),
        urdu=' '.join(stop(r['urdu'], '۔') for r in R if r['urdu']),
        gloss=' '.join(r['gloss'] for r in R),
        question=R[-1]['question'] if R else False,
    )


def about(noun, obj):
    """'what your mother teacher' asks whether she is a teacher, 'what your name ali' whether that is the name."""
    if noun.sign == 'name':
        return bool(obj.name)
    return bool(noun.human and obj.noun is not None and obj.noun.human and not obj.noun.kin and obj.poss is None)


def pointed(L):
    """Pointing at a person before a family member means 'my', 'your': 'me mother ill' = my mother is ill.
    But 'me mother help' = I help my mother."""
    for i, (x, kin) in enumerate(zip(L, L[1:])):
        rest = L[i + 2 :]
        if x.cat != 'PRO' or x.sign == 'it' or kin.cat != 'N' or not kin.kin:
            continue
        after = next((z for z in rest if not (z.cat == 'AND' or z.cat == 'N' and z.kin)), None)
        if i and L[i - 1].cat in ('N', 'PRO', 'LET', 'POSS') or after is not None and after.cat in ('POST', 'GEN'):
            continue  # 'me father mother with' = I ... with my father and mother
        if x.sign == 'that' and not (rest and rest[0].human and not rest[0].kin):  # 'that brother' stays that brother
            continue
        if not rest and kin.sign in ('friend', 'family'):  # 'me friend' = I am a friend
            continue
        act = [z for z in rest if z.cat == 'V' or z.lv and not z.state or z.sign in ('desire', 'necessary')]
        own = not act or act[0].v in ('go', 'come', 'walk') or act[0].lv in OPTIONAL_OBJ
        thing = (
            any(z.cat in ('N', 'LET') and not z.lv and not z.kin for z in rest[: rest.index(act[0])])
            if act
            else False
        )
        if (
            own
            or act[0].sign in ('desire', 'necessary')
            and (thing or len(act) > 1)
            or act[0].sign == 'admire'
            and thing
        ):
            L[i] = Lex(x.sign, 'POSS', x.poss, x.stem, dict(p=x.p, n=x.n, pro=x.sign))
    return L


def tidy(L):
    """Other ways to sign the same thing, put into the form that the rest of this file expects."""
    o = []
    skip = -1
    k = next((i for i, x in enumerate(L) if x.cat != 'TIME'), 0)
    if len(L) > k + 2 and L[k].sign == 'all' and L[k + 1].cat == 'N' and not (L[k + 1].human or L[k + 1].lv):
        wants = L[k + 2].cat == 'V' or L[k + 2].lv or L[k + 2].sign in ('desire', 'necessary')
        if wants and L[k + 1].sign != 'day' and not any(x.cat in ('PRO', 'POSS', 'LET') or x.human for x in L):
            everyone = Lex('all', 'N', 'everyone', 'سب', dict(g='m', proper=True, human=True))
            L = L[:k] + [everyone] + L[k + 1 :]  # 'all tea like' = everyone likes tea
    for i, x in enumerate(L):
        nx = L[i + 1] if i + 1 < len(L) else None
        if x.cat == 'POSS' and nx is not None and nx.cat == 'POST':  # 'your with' = with you
            x = lex(x.pro)
        if x.sign in ('here', 'there') and nx is not None and nx.sign == 'near':  # 'here near' = near here
            o.append(Lex(x.sign, 'ADV', f'near {x.en}', f'{x.ur} قریب', dict(x.f)))
            continue
        if x.sign == 'near' and o and o[-1].en.startswith('near '):
            continue
        if x.cat == 'NUM' and [z.sign for z in L[i + 1 : i + 2]] == ['time'] and i + 2 < len(L):
            if L[i + 2].sign in ('day', 'week', 'month', 'year'):  # '5 time day pray' = pray five times a day
                a, b, _ = UNIT[L[i + 2].sign]
                en = {'1': 'once', '2': 'twice'}.get(x.sign, f'{x.en} times')
                o.append(Lex('daily', 'TIME', f'{en} a {a}', f'{b} میں {x.ur} مرتبہ', {}))
                skip = i + 2
        if i <= skip:
            continue
        if x.sign == 'work' and nx is not None and nx.sign == 'search':  # 'work search' = look for work
            x = Lex('work', 'N', 'work', 'کام', dict(g='m', mass=True))
        # Urdu: 'lies from hate' = hate lies
        if x.sign == 'from' and nx is not None and nx.sign in ('hate', 'admire'):
            continue
        o.append(x)
    L = o
    for i in range(1, len(L) - 2):  # 'you tea how much want' = 'you how much tea want'
        if (
            L[i].cat == 'N'
            and not (L[i].human or L[i].lv)
            and L[i + 1].sign == 'accounting'
            and L[i + 2].sign == 'what'
        ):
            if i + 3 < len(L) and (L[i + 3].cat == 'V' or L[i + 3].sign in ('desire', 'necessary')):
                L[i : i + 3] = [L[i + 1], L[i + 2], L[i]]
    n = len(L)
    while n and L[n - 1].cat == 'AUX':
        n -= 1
    if n > 3 and [x.sign for x in L[n - 2 : n]] == ['accounting', 'what'] and L[n - 3].cat == 'N':
        owner, thing = L[n - 4], L[n - 3]
        pointing = owner.sign in ('that', 'it') and not thing.human
        if not pointing and (thing.human or owner.cat == 'PRO') and owner.cat in ('PRO', 'POSS', 'LET', 'N', 'POST'):
            L = L[: n - 3] + L[n - 2 : n] + [thing] + L[n:]  # 'you brother how many' = 'you how many brother'
    for i in range(len(L) - 3):
        if L[i].cat == 'POSS' and L[i + 1].sign == 'accounting' and L[i + 2].sign == 'what' and L[i + 3].cat == 'N':
            L[i] = lex(L[i].pro)  # Urdu: 'your how many brothers'
    said = [x for x in L if x.sign != 'is']
    if len(said) > 3 and L[0].cat == 'POSS' and said[1].cat == 'NUM' and any(x.cat == 'AND' for x in said):
        if all(
            x.cat in ('NUM', 'AND') or x.cat == 'N' and not x.lv for x in said[1:]
        ):  # 'my 2 brother and 1 sister is'
            return [lex(L[0].pro)] + said[1:]
    n = len(L)
    while n and L[n - 1].cat == 'AUX':
        n -= 1
    if n < 2 or L[n - 1].sign not in ('who', 'whom') or L[n - 2].cat in ('POST', 'GEN', 'WH'):
        return L
    rest = [x for x in L[: n - 1] if x.sign != 'is']
    first = next((i for i, x in enumerate(rest) if x.cat != 'TIME'), None)
    if first is None or any(x.cat == 'WH' for x in rest):
        return L
    x = rest[first]
    person = (
        x.cat in ('PRO', 'LET') or x.human or x.cat == 'POSS' and any(z.human for z in rest[first + 1 : first + 2])
    )
    if person and not (x.cat == 'LET' and rest[-1].sign == 'information'):  # 'that teacher who' = who is that teacher
        return L
    if len(rest) - first == 1 and (x.state or x.cat == 'ADJ'):  # 'angry who'
        return L[: n - 1] + [lex('who')] + L[n:]
    return [lex('who')] + rest + L[n:]  # 'tea want who' = who wants tea


def named(L):
    """What a spelled name has to do with the signs around it:
    'that name A L I'       his name is Ali
    'A L I brother ill'     Ali's brother is ill
    'my brother A L I ill'  my brother Ali is ill"""
    L = list(L)
    for i, x in enumerate(L[:-2]):
        about = L[i + 1].sign == 'name' and L[i + 2].cat in ('LET', 'WH')
        if x.cat == 'PRO' and x.sign != 'it' and (about or L[i + 1].sign == 'age' and L[i + 2].cat in ('NUM', 'WH')):
            L[i] = Lex(x.sign, 'POSS', x.poss, x.stem, dict(p=x.p, n=x.n, pro=x.sign))
    if len(L) > 2 and L[0].sign == 'who' and all(x.cat == 'LET' for x in L[1:]):  # 'who A L I'
        return L[1:] + L[:1]
    L = asked(L)
    o, i = [], 0
    while i < len(L):
        j = i
        while j < len(L) and L[j].cat == 'LET':
            j += 1
        if j - i < 2:
            o.append(L[i])
            i += 1
            continue
        noun, rest = o[-1] if o else None, L[j:]
        act = [z for z in rest if z.cat == 'V' or z.lv and not z.state or z.sign in ('desire', 'necessary')]
        moves = not act or act[0].v in ('go', 'come', 'walk') or act[0].lv in OPTIONAL_OBJ
        thing = act and any(z.cat == 'N' and not z.lv and not z.kin for z in rest[: rest.index(act[0])])
        about_him = bool(rest) and (moves or act[0].sign in ('desire', 'necessary') and thing)
        if (
            len(o) > 1
            and noun.human
            and (o[-2].cat == 'POSS' or o[-2].cat == 'PRO' and noun.kin)
            and (
                len(o) > 2
                and o[-3].cat == 'PRO'
                and not rest
                or about_him
                and not (rest[0].cat == 'N' and rest[0].kin)
            )
        ):
            name = called(''.join(z.en for z in L[i:j]))
            o[-1] = Lex(noun.sign, 'N', noun.en, noun.ur, dict(noun.f, called=name))
        else:
            o += L[i:j]
            if rest and rest[0].cat == 'N' and belongs(rest, noun is not None and noun.cat == 'PRO', about_him):
                o.append(lex('ka'))
        i = j
    return o


def asked(L):
    """'you ill what' = are you ill? In front, WHAT already has this meaning: 'what you ill'."""
    n = len(L) - (bool(L) and L[-1].cat == 'AUX')
    if n < 3 or L[n - 1].sign != 'what' or L[n - 2].sign in ASKING or any(x.cat == 'WH' for x in L[: n - 1]):
        return L
    k = 0
    while k < n and L[k].cat == 'LET':
        k += 1
    k = k or 1 + (L[0].cat == 'POSS')  # the subject
    said, last = L[k : n - 1], L[n - 2]
    subject = L[k - 1].cat in ('PRO', 'LET', 'N') and L[0].sign != 'it'
    is_so = (
        last.cat in ('ADJ', 'POST')
        and last.sign != 'from'
        or bool(last.state)
        or bool(last.human)
        and last.cat == 'N'
    )
    if last.sign in ('desire', 'necessary'):  # 'you tea want what' = do you want tea?, but 'you want what'
        is_so = len(said) > 1 or L[0].sign == 'that' and last.sign == 'necessary'
    act = [i for i, x in enumerate(said) if x.cat == 'V' or x.lv and not x.state]
    if act and said[act[0]].cat == 'V':  # 'you school go what' = are you going to school?
        is_so = said[act[0]].v in ('go', 'come', 'walk') or act[0] > 0 and said[act[0] - 1].cat == 'N'
    if not subject or not said or not is_so or act and said[act[0]].cat != 'V':
        return L
    return [L[n - 1]] + L[: n - 1] + L[n:]


def belongs(L, pointed, about_him):
    """L: the noun after a spelled name, and what follows. Is it 'Ali's brother', and not 'Ali is a brother'?"""
    x, rest = L[0], L[1:]
    follows = rest[0] if rest else None
    asks = follows is not None and (follows.cat == 'WH' or follows.sign in ASKING and len(rest) > 1)
    if x.sign in ('name', 'age'):
        return follows is None or asks or follows.cat in ('LET', 'NUM')
    if x.state or x.proper or x.sign in ('desire', 'necessary', 'time'):
        return False
    if x.kin:
        if not rest or follows.cat in ('POST', 'GEN'):
            return pointed and (follows is None or follows.cat == 'POST')
        return pointed or about_him
    act = any(z.cat == 'V' or z.lv and not z.state or z.sign in ('desire', 'necessary') for z in rest)
    says = follows is not None and (asks or follows.cat == 'ADJ' or bool(follows.state))
    return says and not act


# ------------------------------------------------------------------ no sign may get lost
# A sentence has a subject and an object. If more nouns are signed, or if a sign was misread, some of them find no place in it.
CONTENT = {'N', 'ADJ', 'V', 'NUM', 'LET', 'ULET', 'TIME', 'ADV', 'WH', 'NEG'}
# nouns that the text expresses in other words: 'age what' = how old, 'time 5' = five o'clock, 'information not' = do not know
REWORDED = set('house purpose place accounting name wealth time information age day desire necessary'.split())


def silent(x, text):
    """Signs that may be left out: 'work do' = work, 'what tm ill' = are you ill?"""
    said = lambda *words: any(re.search(rf'\b{w}\b', text.lower()) for w in words)
    if x.sign in ('here', 'there') and said(x.sign) or x.sign == 'information' and said('know', 'knows'):
        return True
    return x.cat not in CONTENT or x.sign in ('very', 'make') or x.v == 'do' or x.cat == 'WH' and '?' in text


def asker(c, speaker):
    """'who tea desire' = who wants tea: the sentence 'he wants tea' with 'who' in the place of 'he'."""
    i = next((i for i, x in enumerate(c) if x.sign == 'who'), None)
    if i is None or all(x.cat in ('TIME', 'NEG', 'AUX') for x in c[i + 1 :]):  # 'teacher who' = who is the teacher
        return None
    if any(x.cat == 'PRO' or x.cat == 'N' and x.human for x in c[:i]) or c[i + 1].cat == 'GEN':
        return None
    others = {x.obj for x in c if x.cat == 'PRO'}
    act = any(x.cat == 'V' or x.lv or x.state or x.sign == 'information' for x in c)
    his = c[i + 1].cat == 'POSS' and not (len(c) > i + 2 and c[i + 2].cat == 'N' and not c[i + 2].human)
    if not act and (others or his):  # 'who you' = who are you
        return None
    if not act and c[i + 1].cat == 'POSS':  # 'who my book' = who has my book
        thing = Clause(c[i + 1 :], speaker).np[0]
        return f'Who has {np_en(thing)}?', f'{np_ur(thing)} کس کے پاس ہے؟', True
    that, ali = [lex('that')], [lex(f'{q}(single-handed-letter)') for q in 'ali']  # 'that book' can be one thing
    tries = [c[:i] + that + c[i + 1 :], c[:i] + ali + c[i + 1 :]] + ([ali + c[:i] + c[i + 1 :]] if i else [])
    for s in tries:
        k = Clause(s, speaker)
        e, u = k.english().split(' '), k.urdu().split()
        j = next((j for j, w in enumerate(u) if w in WHO_UR), None)
        if e[0] not in ('He', 'Ali') or j is None or k.kind == 'question' or not others <= set(e[1:]) | {e[-1][:-1]}:
            continue
        u[j] = WHO_UR[u[j]] or ('کس' if u[j + 1] in ('نے', 'کو', 'کے', 'کی', 'کا') else 'کون')
        if u[j : j + 2] == ['کس', 'کو']:
            u[j : j + 2] = ['کسے']
        return 'Who ' + ' '.join(e[1:]).rstrip('.') + '?', ' '.join(u).rstrip('۔') + '؟', True
    return None


WHO_UR = {'وہ': 'کون', 'اسے': 'کسے', 'اس': 'کس', 'علی': None}


BODY = {  # parts of the body that can hurt; the dictionary has no signs for them, so they are spelled
    'head': ('سر', 'm'),
    'stomach': ('پیٹ', 'm'),
    'tooth': ('دانت', 'm'),
    'throat': ('گلے', 'm'),
    'chest': ('سینے', 'm'),
    'heart': ('دل', 'm'),
    'ear': ('کان', 'm'),
    'eye': ('آنکھ', 'f'),
    'neck': ('گردن', 'f'),
    'back': ('کمر', 'f'),
    'hand': ('ہاتھ', 'm'),
    'arm': ('بازو', 'm'),
    'finger': ('انگلی', 'f'),
    'leg': ('ٹانگ', 'f'),
    'knee': ('گھٹنے', 'm'),
    'foot': ('پاؤں', 'm'),
}


def hurts(c, speaker):
    """'my H E A D ache' = my head hurts."""
    time = [x for x in c if x.cat == 'TIME']
    no, asks = any(x.cat == 'NEG' for x in c), any(x.sign == 'what' for x in c)
    c = [x for x in c if x.cat not in ('TIME', 'NEG', 'AUX') and x.sign not in ('what', 'in')]
    if len(c) < 2 or c[-1].sign != 'ache':
        return None
    owner = [x for x in c[:1] if x.cat in ('PRO', 'POSS')]
    word = ''.join(x.en for x in c[len(owner) : -1]).lower()
    if word not in BODY or any(x.cat not in ('N', 'LET') for x in c[len(owner) : -1]):
        return None
    x = lex(owner[0].pro) if owner and owner[0].cat == 'POSS' else owner[0] if owner else lex('me')
    mine = Lex(x.sign, 'POSS', x.poss, x.stem, dict(p=x.p, n=x.n, pro=x.sign))
    ur, g = BODY[word]
    part = Clause([mine, Lex('spelled', 'N', word, ur, dict(g=g))], speaker).np[0]
    e, u = np_en(part), np_ur(part, True) + ' میں درد ' + 'نہیں ' * no + 'ہے'
    when, kab = ''.join(f' {t.en}' for t in time), ''.join(f'{t.ur} ' for t in time)
    if asks:
        return f'Does {e} {"not " * no}hurt{when}?', f'کیا {kab}{u}؟', True
    return cap(f'{e} {"does not hurt" if no else "hurts"}{when}.'), f'{kab}{u}۔', False


STARTS = {'start': ('start', 'شروع'), 'shut': ('close', 'بند'), 'complete': ('end', 'ختم')}


def starts(c, speaker):
    """'school start when' = when does school start, 'school time 8 start' = school starts at eight o'clock."""
    k = next((i for i, x in enumerate(c) if x.sign in STARTS), 0)
    rest = [x for x in c[:k] + c[k + 1 :] if x.cat != 'AUX']
    asks = [x.sign for x in rest if x.cat == 'WH'] == ['when'] and rest[-1].sign == 'when'
    clock = next((i for i, (a, b) in enumerate(zip(rest, rest[1:])) if a.sign == 'time' and b.cat == 'NUM'), None)
    if not k or not asks and clock is None:
        return None
    what = rest[:-1] if asks else rest[:clock] + rest[clock + 2 :]
    if not what or any(x.cat not in ('N', 'POSS', 'ADJ', 'GEN') or x.human or x.lv for x in what):
        return None
    n = Clause(what, speaker).np
    if len(n) != 1:
        return None
    does, ho = STARTS[c[k].sign]
    e, u = np_en(n[0], 'subj', 'subj'), np_ur(n[0])
    is_ = f'{ho} ہوت{"ی" if n[0].person()[2] == "f" else "ا"} ہے'
    if asks:
        return f'When does {e} {does}?', f'{u} کب {is_}؟', True
    hour = rest[clock + 1]
    return cap(f"{e} {does}s at {hour.en} o'clock."), f'{u} {hour.ur} بجے {is_}۔', False


def which(c, speaker):
    """'you what book want' = which book do you want."""
    i = next((i for i, x in enumerate(c) if x.sign == 'what'), 0)
    if not i or len(c) < i + 3 or sum(x.cat == 'WH' for x in c) > 1:
        return None
    noun, act = c[i + 1], c[i + 2]
    if noun.cat != 'N' or noun.human or noun.lv or noun.state or noun.sign in REWORDED:
        return None
    if act.cat != 'V' and not act.lv and act.sign not in ('desire', 'necessary'):
        return None
    if c[i - 1].cat not in ('PRO', 'LET') and not c[i - 1].human:
        return None
    e, u, _ = clause([c[i]] + c[:i] + c[i + 1 :], speaker)
    there = re.search(rf' (?:(?:an?|the|some|any) )?({noun.en}|{plural(noun.en)})\b', e)
    if not there or noun.ur not in u:
        return None
    does = e[: there.start()] + e[there.end() :]
    kaun = 'کون سی ' if noun.g == 'f' else 'کون سا '
    return (
        f'Which {there[1]} {does[0].lower()}{does[1:]}',
        u.removeprefix('کیا ').replace(noun.ur, kaun + noun.ur, 1),
        True,
    )


def how(c, speaker):
    """'airport far how much' = how far is the airport."""
    if len(c) < 4 or [x.sign for x in c[-2:]] != ['accounting', 'what'] or c[-3].cat != 'ADJ':
        return None
    k = Clause(c[:-2], speaker)
    e, u = k.english(), k.urdu()
    asked = re.fullmatch(rf'(Is|Are|Am|Was|Were) (.+) ({re.escape(c[-3].en)})\?', e)
    if asked:  # 'Are you upset?'
        e, u = f'{asked[2]} {asked[1].lower()} {asked[3]}.', u.removeprefix('کیا ').rstrip('؟') + '۔'
    m = re.fullmatch(rf"(.+) (is|are|am|was|were) {re.escape(c[-3].en)}\.", e)
    if not m or k.subj is None:
        return None
    _, n, g = k.subj.person()
    word = next((w for w in u.rstrip('۔').split() if w[:3] == c[-3].ur[:3]), None)
    if word is None:
        return None
    there = m[1] if c[0].cat == 'LET' or c[0].proper or m[1] == 'I' else m[1][0].lower() + m[1][1:]
    kitna = agree('کتن', g or 'm', n, False)
    return f'How {c[-3].en} {m[2]} {there}?', u.rstrip('۔').replace(word, f'{kitna} {word}', 1) + '؟', True


def clause(c, speaker):
    """One clause -> (English, Urdu, is it a question?). Unknown patterns fall back to word order."""
    try:
        said = how(c, speaker) or asker(c, speaker) or hurts(c, speaker) or starts(c, speaker) or which(c, speaker)
        if said:
            return said
        k = Clause(c, speaker)
        e, u = k.english(), k.urdu()
        if e.strip('.? ') and u.strip('۔؟ '):
            return e, u, k.kind == 'question'
    except Exception:
        pass
    e = cap(' '.join(single_en(x).lower() if x.cat != 'N' or not x.proper else x.en for x in c)) + '.'
    return e, ' '.join(single_ur(x) for x in c) + '۔', False


def units(c):
    """[(start, end)] of the signs. The letters of a spelled word belong together."""
    o = []
    for i, x in enumerate(c):
        if o and x.cat in ('LET', 'ULET') and c[i - 1].cat == x.cat:
            o[-1] = o[-1][0], i + 1
        else:
            o.append((i, i + 1))
    return o


def shown(x, text):
    """Is the noun in the text, in one of its forms?"""
    forms = [x.en, plural(x.en)] + [f.split()[0] for f in LV[x.lv][0] if x.lv] if x.lv else [x.en, plural(x.en)]
    if x.state in STATE:
        forms.append(STATE[x.state][0])
    if x.sign == 'ache':
        forms.append('hurt')
    return any(w.lower() in text.lower() for w in forms)


def lost(c, text, speaker):
    """Neighbouring signs without a trace in the text: it stays the same when they are taken away, or their name is not in it."""
    runs = []
    spelling = lambda signs: [z.sign for z in signs]
    for a, b in units(c):
        x, rest = c[a], c[:a] + c[b:]
        if not rest or any(spelling(c[a:b]) == spelling(c[i:j]) for i, j in units(c) if i != a):
            continue
        gone = clause(rest, speaker)[0] == text
        if x.cat == 'N' and x.sign not in REWORDED:
            gone |= not shown(x, text)
        if gone and runs and runs[-1][1] == a:
            runs[-1] = runs[-1][0], b
        elif gone:
            runs.append((a, b))
    return [(a, b) for a, b in runs if not all(silent(x, text) for x in c[a:b])]


def overheard(c, text):
    """Position of an 'I', 'you' or 'he' that was pushed aside by what stands in front of it: 'owl me happy'."""
    words = set(re.findall(r'[a-z]+', text.lower()))
    for i, x in enumerate(c):
        said = {x.en.lower(), x.obj, x.poss, 'mine' if x.p == 1 else f'{x.poss}s', 'it', 'she', 'they'}
        if x.cat == 'PRO' and not words & said and any(z.cat in ('N', 'PRO') for z in c[:i]):
            return i
        if x.sign == 'who' and any(z.cat == 'N' for z in c[:i]) and len(c) > i + 1:
            try:
                if not asker(c, 'm') and asker(c[i:], 'm'):  # 'giraffe who school go'
                    return i
            except Exception:
                pass
    return None


def link(a, b):
    """What two neighbouring nouns leave out: 'tea [and] milk', 'shop [of] fruit'."""
    if a.cat != 'N' or b.cat != 'N':
        return None
    if b.sign in WHICH and not a.human and not a.proper and (b.human or not a.place):
        return Lex('ka', 'GEN', 'of', 'ک', dict(g='m', which=True))
    return lex('and') if any(a.sign in k and b.sign in k for k in KINDS) else None


def whole(c, speaker):
    """A clause in which every sign can be read."""
    e, u, q = clause(c, speaker)
    i = overheard(c, e)
    if i:
        times = [x for x in c[:i] if x.cat == 'TIME']
        first, then = whole([x for x in c[:i] if x.cat != 'TIME'], speaker), whole(times + c[i:], speaker)
        both = [stop(a, m) + ' ' + stop(b, m) for a, b, m in zip(first, then, '.۔')]
        return *both, then[2]
    gone = lost(c, e, speaker)
    if not gone:
        return e, u, q
    size = lambda runs: sum(b - a for a, b in runs)
    for i in range(1, len(c)):
        joined = link(c[i - 1], c[i])
        if joined:
            d = c[:i] + [joined] + c[i:]
            if size(lost(d, clause(d, speaker)[0], speaker)) < size(gone):
                return whole(d, speaker)
    if any(x.cat == 'NEG' for a, b in gone for x in c[a:b]):  # 'friday not': without NOT it would say the opposite
        e, u, q = whole([x for x in c if x.cat != 'NEG'], speaker)
        return f'Not {e[:1].lower()}{e[1:]}'.replace('Not i ', 'Not I '), u.rstrip('۔') + ' نہیں۔', q
    rest = [x for i, x in enumerate(c) if not any(a <= i < b for a, b in gone)]
    if not rest:
        return e, u, q
    parts = [whole(rest, speaker)]  # the sentence without them, and they follow as words of their own
    for a, b in gone:
        x = c[a]
        alone = b - a == 1 and x.cat not in ('LET', 'ULET')
        ask = x.cat == 'WH'
        text = (single_en(x) + '.?'[ask], single_ur(x) + '۔؟'[ask], ask) if alone else whole(c[a:b], speaker)
        parts.insert(0 if a == 0 else len(parts), text)
    return (
        ' '.join(stop(p[0], '.') for p in parts),
        ' '.join(stop(p[1], '۔') for p in parts),
        any(p[2] for p in parts),
    )


def sentence(signs, speaker='m'):
    """Sign labels -> {'english','urdu','gloss','clauses'}. Never fails: unknown patterns fall back to word order."""
    signs = merge_compounds(list(signs))
    L = named(tidy(spelled([lex(x) for x in signs])))
    if not L:
        return dict(english='', urdu='', gloss='', question=False)
    gloss = ' '.join(sign_name(x) for x in signs)
    for i, x in reversed(list(enumerate(L[1:-1], 1))):  # 'fruit shop want' = want to buy fruit
        a, b = L[i - 1], L[i + 1]
        asks = b.sign in ASKING and i + 2 < len(L) and L[0].cat == 'PRO'  # 'you fruit shop place what'
        if (
            x.sign == 'shop'
            and (b.sign in ('desire', 'necessary') or asks)
            and a.cat == 'N'
            and not (a.place or a.human)
        ):
            L[i : i + 1] = [Lex('buy', 'N', 'buy', 'خریداری', dict(g='f', lv='buy'))] + [lex('kro')] * asks
    parts = [verb_last(pointed(numbers(p))) for p in sentences(L)]
    L = [x for p in parts for x in p]
    if len(L) == 1 and L[0].en == 'welcome' and L[0].sign.startswith('compound:'):
        return dict(english='Welcome!', urdu='خوش آمدید!', gloss=gloss, question=False)
    if len(L) == 1 and L[0].cat != 'PHRASE':
        x = L[0]
        return dict(english=single_en(x), urdu=single_ur(x), gloss=gloss, question=x.cat == 'WH')
    E = []
    U = []
    q = False
    for c in [c for p in parts for c in split_clauses(p)]:
        if len(c) == 1 and c[0].cat == 'PHRASE':
            E.append(c[0].en)
            U.append(c[0].ur)
            q |= c[0].en.endswith('?')
            continue
        # 'good morning, teacher!'
        if len(c) == 1 and c[0].human and E and E[-1].endswith('!'):
            E[-1] = E[-1][:-1] + f', {single_en(c[0]) if c[0].kin else single_en(c[0]).lower()}!'
            U[-1] = U[-1][:-1] + f'، {single_ur(c[0])}!'
            continue
        if len(c) > 1 and all(x.cat == 'LET' for x in c) and E and E[-1].endswith('!'):
            e, u = called(''.join(x.en for x in c))
            E[-1], U[-1] = E[-1][:-1] + f', {e}!', U[-1][:-1] + f'، {u}!'
            continue
        e, u, asks = whole(c, speaker)
        q |= asks
        E.append(e)
        U.append(u)
    if len(E) > 1:
        E, U = [stop(e, '.') for e in E], [stop(u, '۔') for u in U]
    return dict(english=' '.join(E), urdu=' '.join(U), gloss=gloss, question=q)


def spelled(L):
    """Letters that spell an everyday word become that word: M O N D A Y -> Monday, so it gets its Urdu form and its place
    in the sentence. A place behind a name is a word of its own: A L I K A R A C H I go = Ali goes to Karachi."""
    known = lambda w: SPELLED.get(w) or place_named(w)
    o = []
    i = 0
    while i < len(L):
        j = i
        while j < len(L) and L[j].cat == 'LET':
            j += 1
        if j == i:
            o.append(L[i])
            i += 1
            continue
        w = ''.join(x.en for x in L[i:j]).lower()
        k = 0
        if known(w) is None or o and o[-1].sign == 'name':
            k = len(w)
            for m in range(3, len(w) - 2):
                place = known(w[m:])
                if place is not None and place.place and j < len(L) and all(map(name_ur, name_parts(w[:m]))):
                    k = m
                    break
        o += L[i : i + k]
        if k < len(w):
            o.append(known(w[k:]))
        i = j
    return o


DIGIT = {'v(single-handed-letter)': 2, 'w(single-handed-letter)': 3, 'o(single-handed-letter)': 0}
UNIT = {
    'day': ('day', 'دن', 'دن'),
    'week': ('week', 'ہفتہ', 'ہفتے'),
    'month': ('month', 'مہینہ', 'مہینے'),
    'year': ('year', 'سال', 'سال'),
    'hour': ('hour', 'گھنٹہ', 'گھنٹے'),
    'minute(unit-of-time)': ('minute', 'منٹ', 'منٹ'),
    'second(unit-of-time)': ('second', 'سیکنڈ', 'سیکنڈ'),
}


def numbers(L):
    """Join number signs (5 100 = 500, 1 5 = 15). The dictionary has no sign for 2, 3 and 0: they look like the letters V, W and O, so those letters count as digits beside a number or before a counted thing."""
    o = []
    i = 0

    def alone(k):
        # the whole run of letters: a spelled word is not a number
        a = b = k
        while a and L[a - 1].cat == 'LET':
            a -= 1
        while b + 1 < len(L) and L[b + 1].cat == 'LET':
            b += 1
        return all(x.sign in DIGIT for x in L[a : b + 1])

    def digit(k, prev):
        x = L[k]
        if x.cat == 'NUM':
            return int(x.sign)
        if x.sign not in DIGIT or not alone(k):
            return None
        nx = next((z for z in L[k + 1 :] if z.sign not in DIGIT), None)
        if prev or nx is not None and nx.cat == 'NUM':
            return DIGIT[x.sign]
        return (
            DIGIT[x.sign]
            if DIGIT[x.sign]
            and nx is not None
            and (nx.sign in UNIT or nx.cat == 'N' and not nx.mass and not nx.proper or nx.cat == 'ADJ')
            and (k == 0 or L[k - 1].sign != 'name')
            else None
        )

    while i < len(L):
        v = []
        k = i
        while k < len(L):
            d = digit(k, bool(v))
            if d is None:
                break
            v.append(d)
            k += 1
        if not v:
            o.append(L[i])
            i += 1
            continue
        if len(v) == 1 and str(v[0]) in NUM:
            o.append(lex(str(v[0])))
            i = k
            continue
        # a telephone number
        if len(v) > 4 and max(v) < 10:
            t = ''.join(map(str, v))
            o.append(Lex(t, 'NUM', t, t, {}))
            i = k
            continue
        total = 0
        cur = None
        for d in v:
            if d < 10:
                cur = d if cur is None else cur * 10 + d
            elif d == 10 and cur is None or d == 500:
                total += d
            else:
                total += (1 if cur is None else cur) * d
                cur = None
        total += cur or 0
        t = str(total)
        o.append(Lex(t, 'NUM', *(NUM[t] if t in NUM else (f'{total:,}', f'{total:,}')), {}))
        i = k
    return o


def merge_compounds(g):
    o = []
    i = 0
    while i < len(g):
        if i == 0 and tuple(g[:2]) in SEQ:
            o.append('phrase:' + '+'.join(g[:2]))
            i = 2
            continue
        if tuple(g[i : i + 2]) == ('book', 'focus'):
            o.append('study')
            i += 2
            continue
        if tuple(g[i : i + 2]) == ('house', 'work') and (i and g[i - 1] in POSS or g[i + 2 : i + 3] == ['kro']):
            o.append('homework')
            i += 2
            continue
        k = next((c for c in COMPOUND if tuple(g[i : i + len(c)]) == c), None)
        if k:
            o.append('compound:' + '+'.join(k))
            i += len(k)
        else:
            o.append(g[i])
            i += 1
    return o


def sign_name(s):
    x = lex(s)
    n = {'GEN': 'OF', 'ASP': '-ING', 'PERF': 'HAVE', 'ERG': 'BY'}.get(x.cat)
    if x.cat == 'AUX':
        n = {'pres': 'IS', 'past': 'WAS', 'fut': 'WILL'}[x.t]
    if x.cat == 'PHRASE':
        n = x.en.strip('.?').upper()
    if x.cat == 'TIME':
        n = 'now' if s == 'ab' else s
    return (n or x.en or s).upper().replace(' ', '-')


def single_en(x):
    if x.cat == 'NEG':
        return 'No'
    if x.cat == 'AUX':
        return {'pres': 'Is', 'past': 'Was', 'fut': 'Will'}[x.t]
    if x.cat == 'ASP':
        return 'Doing'
    if x.cat == 'GEN':
        return 'Of'
    if x.cat == 'PERF':
        return 'Has done'
    if x.cat == 'ERG':
        return 'By'
    if x.cat == 'TIME':
        return cap(x.sign.split(':')[-1].replace('-', ' ')) if x.sign != 'ab' else 'Now'
    if x.cat in ('LET', 'ULET'):
        return x.en
    return cap(x.en)


def single_ur(x):
    if x.cat in ('AUX', 'ASP', 'PERF', 'V', 'GEN'):
        return clean(dictionary().get(x.sign, {}).get('urdu', '')) or x.ur
    if x.cat == 'POSS':
        return clean(dictionary().get(x.sign, {}).get('urdu', '')) or x.ur + 'ا'
    if x.cat == 'OWN':
        return clean(dictionary().get(x.sign, {}).get('urdu', ''))
    if x.cat == 'TIME':
        return DAYPART.get(x.sign) or x.ur.removesuffix(' کو')
    return x.ur
