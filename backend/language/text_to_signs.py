"""English / Urdu / Roman Urdu text -> PSL sign sequence for the signing avatar.

Order follows Pakistani Sign Language: time, subject, object / place, verb, negation, question word.
style 'natural' leaves out helper words (is, am, to ...); style 'full' signs them too (signed Urdu).
Words without a dictionary sign are finger-spelled; 'close' marks a word shown with the nearest available sign.
"""

import re
from difflib import SequenceMatcher
from functools import lru_cache
from .lexicon import *

LETTER = '{}(single-handed-letter)'
# Words without a dictionary sign that a common gesture shows better than finger-spelling, with their part of speech.
GCAT = {
    '<phone>': 'N',
    '<big>': 'ADJ',
    '<small>': 'ADJ',
    '<deaf>': 'ADJ',
    '<eat>': 'V',
    '<drink>': 'V',
    '<sleep>': 'V',
    '<write>': 'V',
    '<open>': 'V',
}
# ---- English words the dictionary does not list itself: words=sign [sign ...]; ~ marks a nearest sign
SYN = """i,me,myself=me|my,mine=mera|we,ourselves=we|us=us(we)|our,ours=hmara|you,u,yourself=tm|your,yours,ur=tmhara|he,she,they,him,them=that|it,this,these=it|that,those=that|own=apna(zati)
who=who|whom=whom|what,which=what|when=when|how=kesy|where=place what|why=purpose what
father,dad,daddy,papa,baba,abbu=papa|mom,mum,mummy,mama,ammi=mother|parents=mother papa|uncle=mamon|aunt,aunty,auntie=khalh|grandfather,grandpa=paternal-grandfather|grandmother,grandma=paternal-grandmother|son=son|nephew=brothers-son|niece=brothers-daughter|sister-in-law=brothers-wife|relative,relatives=relative(family)|man,gentleman,male=male|men=male people|woman,lady,female=woman|women=woman people|person,people=people|everyone,everybody=all|guard=security-guard|police,policeman,cop=police-officer|soldier,army=solider|worker,labour,labor,labourer=laborer|patient=patient(sick)|judge=judge(noun)|poet=poet|boss=owner
hospital,clinic=hospital|bank=bank(institution)|shop,store=shop|market,bazaar,bazar,mall=market|home,house=house|room=classroom~|classroom=classroom|class=classroom|bathroom,toilet,restroom=washroom|canteen,cafeteria=school-canteen|station=railway-station|airport=airport|mosque,masjid=mosque|playground=ground(land)|country,homeland=country(homeland)|place,location=place|street,lane=streets|shopkeeper=shop market
car,vehicle=car|train=train(vehicle)|plane,flight,aeroplane,airplane=airplane|bike,motorbike,motorcycle=motorcycle|boat,ship=ship(boat)|rickshaw=rickshaw|phone,mobile,telephone,cellphone=<phone>|clock,watch=alarm(clock)~|television,tv=tv|film,movie,cinema=movie|picture,photo,image=photo|bag=bag(noun)|bottle=bottle(noun)|gate,door=gate(noun)|cupboard,closet,wardrobe=closet|table,desk=desk|pants,trousers=trousers|jeans=jeans-pants|shoes,shoe,slippers=slippers|clothes,dress=frock~|uniform=uniform(costume)|paper=notebook~|copy=notebook|ruler,scale=meter-rod|gift,present=reward(spiritual)~|money,cash=wealth|rupees,rupee,rs=wealth~|last year=before year|last month=before month|last week=before week|next year=next year|next month=next month|next week=next week|paisa=wealth|salary=wealth~|price=wealth~
food,meal,dinner,lunch,breakfast=roti~|feast,invitation=feast|water=beverage~|drink=beverage|tea,chai=tea|meat=goat-meat|beef=cow-meat|mutton=goat-meat|vegetable,vegetables=vegetables|orange=orange(fruit)|sweet=sweets|chilli=red-chilli|chips,fries=chips(fries)|ice-cream=icecream
exam,exams,test,examination=examination|problem,trouble,issue,difficulty=trouble|medicine,tablet,medication,drug=medication|colour,colours=color|pain,ache,hurt,hurts=ache|sick,ill,fever=ill|homework=house work|job,work,task=work|business=company(corporation)~|news=newspaper|information,knowledge=information|education=school~|idea=suggestion|suggestion,advice=suggestion|permission=approval|success=achievement|holiday,vacation,leave-day=holiday|marriage,wedding,married=wedding|party=celebration|festival,eid=celebration~|game,sport,sports=sports|competition,match=competition|lie,lies=untruth|truth=true|god=allah|quran=quran|prayer,namaz=salat|fast,roza=fasting|weather=weather|sunlight=sun|heat=heat(noun)|winter=cold|summer=heat(noun)|spring=spring(season)|autumn=autumn|star=stars|plant=plants|rabbit=bunny|address=address(noun)|appointment,meeting=meeting(noun)|language=conversation~|sign-language,psl=p(single-handed-letter) s(single-handed-letter) l(single-handed-letter)|interpreter=conversation~|deaf=<deaf>|thanks,thankyou=<thanks>|yes,yeah,yep=<yes>|park=garden|children,kids=boy girl~|child,kid,baby=boy~
happy,glad=happiness|sad,unhappy=unhappy|angry,mad=anger|upset,worried,tense=upset|thirsty=thirst|tired=relax desire~|hungry=<eat> desire~|good,fine,nice,well,ok,okay,great,excellent=good|bad=spoiled~|broken=spoiled|correct,right,true=true|wrong,incorrect=wrong|false=untruth|hard,difficult,tough=difficult|easy,simple=easy|beautiful,pretty,lovely=beautiful|fast,quick=quick|quickly=hurry|slow=lazy~|free=unoccupied|poor=poverty|rich=wealth|strong,healthy=fit|clever,intelligent,smart,wise=wise|stupid,foolish=fool|last,final=final|very,much,many,lot,lots,so,too,really=very|few,some,little,bit=few|every,each,all,whole=all|important,necessary,must=necessary|greedy=greed|successful=pass(succeed)|ashamed=shame|cool=cold|orange-colour=orange(color)|peaceful,quiet=calm|funny=joke~|big,large,huge=<big>|small,tiny=<small>|dirty=spoiled~|again=again|maybe,perhaps,probably=perhaps|suddenly=sudden|certainly,surely,definitely,sure=indeed|here=here|there=there|health=fit~|danger,dangerous=fearsome~|afraid,scared,frightened,nervous,fear=anxious~|congratulations,congrats,mubarak=happiness~|excited=happiness~|number=accounting~|empty=unoccupied|cruel=cruelty|shy=shame~|honest=true~|slowly=calm~|together=with~|warm=hot~|trip,journey,picnic=stroll~|both=2~
today=today|tomorrow=tomorrow|yesterday=day before|tonight=today night|now=ab|immediately=right-now|always,forever=always|daily,everyday=all day|afternoon=noon|soon=hurry~|later,after,next=next|ago,before,earlier=before|minute,minutes=minute(unit-of-time)|second,seconds=second(unit-of-time)|day,days=day|week,weeks=week|month,months=month|year,years=year|weekend=sunday~
in,inside=in|at,on=at|from=from|with=with|until,till=until|for=liy(for)|near,beside=near|and=and|not,no,never=not|hello,hi,hey,salam,assalam=<wave>|bye,goodbye=<wave>|please=<please>|two=2|three=3|hundred=100|thousand=1000|lakh=100000|crore=10000000|quaid=quaid-e-azam|jinnah=quaid-e-azam|pakistani=pakistan-studies~|america,usa=america(country)|turkey=turkey(country)|english=english(language)|liberty=liberty(place)|kpk=khyber-pakhtunkhwa"""
VERBMAP = {
    'go': 'go',
    'come': 'come',
    'see': 'see',
    'look': 'see',
    'watch': 'see',
    'do': 'do',
    'read': 'see~',
    'arrive': 'come',
    'leave': 'go',
    'travel': 'go',
    'return': 'come',
    'visit': 'go~',
    'play': 'play(sports)',
    'give': 'give',
    'send': 'give~',
    'make': 'make',
    'cook': 'make',
    'create': 'make',
    'build': 'make',
    'prepare': 'make',
    'find': 'find',
    'walk': 'walk',
    'wake': 'wake',
    'snatch': 'snatch',
    'take': 'snatch~',
    'steal': 'snatch',
    'work': 'work',
    'help': 'help',
    'wait': 'wait',
    'try': 'try',
    'use': 'use',
    'search': 'search',
    'forgive': 'forgive',
    'start': 'start',
    'begin': 'start',
    'shut': 'shut',
    'close': 'shut',
    'hate': 'hate',
    'like': 'admire',
    'love': 'admire',
    'enjoy': 'admire',
    'admire': 'admire',
    'appreciate': 'admire',
    'stroll': 'stroll',
    'convert': 'transform',
    'reconcile': 'reconcile',
    'backbite': 'backbiting',
    'promise': 'promise',
    'respect': 'respect',
    'talk': 'conversation',
    'speak': 'conversation',
    'say': 'conversation',
    'tell': 'conversation',
    'discuss': 'conversation',
    'ask': 'conversation~',
    'call': '<phone>',
    'phone': '<phone>',
    'thank': '<thanks>',
    'open': '<open>',
    'sleep': '<sleep>',
    'rest': 'relax',
    'relax': 'relax',
    'sit': 'relax~',
    'exercise': 'workout',
    'complain': 'complaint',
    'worry': 'worry',
    'hurry': 'hurry',
    'change': 'transform',
    'complete': 'complete',
    'finish': 'complete',
    'focus': 'focus',
    'concentrate': 'focus',
    'think': 'focus~',
    'punish': 'punish',
    'cheat': 'fraud',
    'pray': 'salat',
    'want': 'desire',
    'need': 'necessary',
    'include': 'include',
    'add': 'include',
    'ignore': 'ignore',
    'meet': 'meeting(noun)',
    'study': 'book focus~',
    'learn': 'book focus~',
    'teach': 'teacher work~',
    'eat': '<eat>',
    'drink': '<drink>',
    'know': 'information~',
    'understand': 'information~',
    'stop': 'break(pause)~',
    'win': 'achievement',
    'pass': 'pass(succeed)',
    'fail': 'fail',
    'live': 'house~',
    'stay': 'house~',
    'run': 'quick walk~',
    'sell': 'shop~',
    'buy': 'shop~',
    'write': '<write>',
    'dream': 'dream',
    'marry': 'wedding',
    'beg': 'beg',
    'preach': 'preach',
    'celebrate': 'celebration',
    'suggest': 'suggestion',
    'lie': 'untruth',
    'rain': 'rain',
    'repeat': 'again~',
    # no sign: spelled, but in the place of a verb
    'lose': '=lose',
    'miss': '=miss',
    'smoke': '=smoke',
    'stand': '=stand',
    'remember': '=remember',
    'forget': '=forget',
    'hear': '=hear',
    'listen': '=listen',
    'laugh': '=laugh',
    'cry': '=cry',
    'drive': '=drive',
    'pay': '=pay',
    'bring': '=bring',
    **{
        w: '=' + w
        for w in (
            'wash wear put sing dance swim fall die kill hit push pull carry hold climb choose throw catch agree ride '
            'smile shout hope jump'
        ).split()
    },
    'show': 'see~',
}
IRR = {
    'lost': ('lose', 'past'),
    **{
        a: (b, 'past')
        for a, b in (
            p.split('=')
            for p in 'fell=fall sang=sing swam=swim held=hold chose=choose threw=throw caught=catch rode=ride wore=wear'.split()
        )
    },
    'stood': ('stand', 'past'),
    'forgot': ('forget', 'past'),
    'forgotten': ('forget', 'part'),
    'heard': ('hear', 'past'),
    'drove': ('drive', 'past'),
    'paid': ('pay', 'past'),
    'brought': ('bring', 'past'),
    'went': ('go', 'past'),
    'gone': ('go', 'part'),
    'came': ('come', 'past'),
    'saw': ('see', 'past'),
    'seen': ('see', 'part'),
    'did': ('do', 'past'),
    'done': ('do', 'part'),
    'gave': ('give', 'past'),
    'given': ('give', 'part'),
    'sent': ('send', 'past'),
    'made': ('make', 'past'),
    'built': ('build', 'past'),
    'found': ('find', 'past'),
    'woke': ('wake', 'past'),
    'took': ('take', 'past'),
    'taken': ('take', 'part'),
    'stole': ('steal', 'past'),
    'began': ('start', 'past'),
    'begun': ('start', 'part'),
    'spoke': ('speak', 'past'),
    'spoken': ('speak', 'part'),
    'said': ('say', 'past'),
    'told': ('tell', 'past'),
    'slept': ('sleep', 'past'),
    'sat': ('sit', 'past'),
    'met': ('meet', 'past'),
    'learnt': ('learn', 'past'),
    'taught': ('teach', 'past'),
    'ate': ('eat', 'past'),
    'eaten': ('eat', 'part'),
    'drank': ('drink', 'past'),
    'knew': ('know', 'past'),
    'understood': ('understand', 'past'),
    'thought': ('think', 'past'),
    'won': ('win', 'past'),
    'ran': ('run', 'past'),
    'sold': ('sell', 'past'),
    'bought': ('buy', 'past'),
    'wrote': ('write', 'past'),
    'written': ('write', 'part'),
    'left': ('leave', 'past'),
    'forgave': ('forgive', 'past'),
    'does': ('do', 's'),
    'goes': ('go', 's'),
    'lying': ('lie', 'ing'),
    'shown': ('show', 'part'),
}
BE = {
    'is': 'is',
    'am': 'am',
    'are': 'are',
    'was': 'tha',
    'were': 'thy',
    'be': None,
    'been': None,
    'being': None,
    'feel': 'am',
    'feels': 'is',
    'felt': 'tha',
    'feeling': None,
}
# nouns that need 'do' (kro) after them to be a request
ORDER = {'respect', 'work', 'hard-work', 'focus', 'salat', 'relax', 'workout', 'promise', 'admire', 'mercy'}
ORDER |= {'help', 'complete'}
SKIP = {
    'costs',
    'cost',
    'a',
    'an',
    'the',
    'of',
    'to',
    'some',
    'any',
    'then',
    'just',
    'also',
    'as',
    'by',
    'about',
    'into',
    'if',
    'that\'s',
    'oh',
    'dear',
    'sir',
    'madam',
    'there\'s',
    'up',
    'out',
    'off',
    'down',
    'over',
    'let',
    'lets',
    'could',
    'can',
    'would',
    'may',
    'might',
    'shall',
    'been',
    'being',
    'be',
    'having',
    'please',
    'because',
    'or',
    'so',
    'than',
}
PHRASES = {
    'thank you': '<thanks>',
    'thank you very much': '<thanks>',
    'thank you so much': '<thanks>',
    'thanks a lot': '<thanks>',
    'how are you': 'tm kesy',
    'how are you doing': 'tm kesy',
    'what is your name': 'tmhara name what',
    'good morning': 'good morning',
    'good night': 'good night',
    'good evening': 'good evening',
    'how old are you': 'tmhari age what',
    'what time is it': 'time what',
    'what is the time': 'time what',
    'excuse me': 'me forgive',
    'i am sorry': 'me forgive',
    'i m sorry': 'me forgive',
    'sorry': 'me forgive',
    'of course': 'indeed',
    'a lot of': 'very',
    'a lot': 'very',
    'lots of': 'very',
    'how much': 'accounting what',
    'how many': 'accounting what',
    'right now': 'right-now',
    'day after tomorrow': 'day-after-tomorrow',
    'the day after tomorrow': 'day-after-tomorrow',
    'every day': 'all day',
    'identity card': 'identity-card',
    'id card': 'identity-card',
    'ice cream': 'icecream',
    'bus stop': 'bus-stop',
    'post office': 'post-office',
    'railway station': 'railway-station',
    'train station': 'railway-station',
    'prime minister': 'prime-minister',
    'hard work': 'hard-work',
    'see you': 'me tm meeting(noun)',
    'look for': 'search',
    'looking for': 'search',
    'talk to': 'conversation',
    'peace be upon him': 'alayhe-assallam',
    'may allah have mercy on us': 'allah-hm(us)-pr-rehm-amen',
    'do your own work': 'apna(zati)-kam-kro',
    'work hard': 'hard-work',
    'works hard': 'hard-work',
    'working hard': 'hard-work',
    'worked hard': 'hard-work',
    'half an hour': 'half-an-hour',
    'old man': 'old-man',
    'old woman': 'old-woman',
    'school canteen': 'school-canteen',
    'timetable': 'timetable',
    'time table': 'timetable',
    'traffic': 'came-and-went',
    'welcome': 'happiness welcome(reception)',
    'nice to meet you': 'me tm meeting(noun) happiness',
    'may allah bless you': 'allah tm at mercy kry',
    'allah bless you': 'allah tm at mercy kry',
    'god bless you': 'allah tm at mercy kry',
    'may god bless you': 'allah tm at mercy kry',
    'may allah have mercy on you': 'allah tm at mercy kry',
    'have a nice day': 'good day',
    'have a good day': 'good day',
    'shopkeeper': 'shop market',
    'good deed': 'reward(spiritual) work',
    'evil': 'sin work',
    'tracksuit': 'sports kameez',
    'track suit': 'sports kameez',
    'nowadays': 'today tomorrow',
    'now a days': 'today tomorrow',
    'profession': 'work various',
    'professions': 'work various',
    'olympics': 'world sports',
    'olympic': 'world sports',
    'polytheism': 'allah with various',
    'shirk': 'allah with various',
    'chief minister': 'c(double-handed-letter) m(double-handed-letter)',
}
TIME_S = set(TIME) | {'day before', 'today night', 'all day', 'next', 'week', 'month', 'year'}
FEM_SUBJ = {
    'she',
    'mother',
    'mom',
    'mum',
    'ammi',
    'sister',
    'daughter',
    'wife',
    'girl',
    'woman',
    'aunt',
    'lady',
    'grandmother',
    'niece',
}


def words_ascii(s):
    return re.sub(r'\s+', ' ', s.lower().replace('-', ' ').replace('_', ' ')).strip()


@lru_cache(1)
def english_index():
    """phrase -> (tuple of signs, close?)"""
    o = {}
    for s in dictionary():
        if (
            'letter' in s
            or s in PHRASE
            or s in URDU_LETTERS
            or s in VSIGN
            or s in AUX
            or s in ASP
            or s in PERF
            or s in GEN
            or s in PRON
            or s in POSS
            or s in OWN
        ):
            continue
        x = lex(s)
        for w in (
            clean(s.replace('-', ' ')),
            clean(dictionary()[s].get('english', '')),
            EN.get(s, ''),
            x.en if x.cat in ('N', 'TIME', 'NUM') else '',
        ):
            w = words_ascii(w)
            if w and re.fullmatch(r"[a-z0-9' ]+", w):
                o.setdefault(w, ((s,), False))
    for n, (e, _) in NUM.items():
        o[e] = ((n,), False)
        o[n] = ((n,), False)
    for row in SYN.replace('\n', '|').split('|'):
        if '=' not in row:
            continue
        a, b = row.split('=')
        close = b.endswith('~')
        g = tuple(b.rstrip('~').split())
        if not g:
            continue
        for w in a.split(','):
            o[words_ascii(w)] = (g, close)
    for k, v in PHRASES.items():
        o[k] = (tuple(v.split()), False)
    return o


def lemma(w):
    """Verb lemma and form, or None."""
    if w in IRR:
        return IRR[w]
    if w in VERBMAP:
        return w, 'base'
    for suf, f in (('ing', 'ing'), ('ed', 'past'), ('es', 's'), ('s', 's'), ('d', 'past')):
        if w.endswith(suf) and len(w) > len(suf) + 1:
            r = w[: -len(suf)]
            for c in (
                r,
                r + 'e',
                r[:-1] if len(r) > 2 and r[-1] == r[-2] else r,
                r[:-1] + 'y' if r.endswith('i') else r,
            ):
                if c in VERBMAP:
                    return c, f
    return None


def singular(w):
    for a, b in (
        ('ies', 'y'),
        ('ves', 'fe'),
        ('ses', 's'),
        ('xes', 'x'),
        ('ches', 'ch'),
        ('shes', 'sh'),
        ('oes', 'o'),
        ('s', ''),
    ):
        if w.endswith(a) and len(w) > len(a) + 1:
            yield w[: -len(a)] + b


CONTR = [
    ("won't", 'will not'),
    ("can't", 'can not'),
    ("cannot", 'can not'),
    ("n't", ' not'),
    ("i'm", 'i am'),
    ("'re", ' are'),
    ("'ve", ' have'),
    ("'ll", ' will'),
    ("let's", 'let us'),
    ("what's", 'what is'),
    ("who's", 'who is'),
    ("where's", 'where is'),
    ("how's", 'how is'),
    ("it's", 'it is'),
    ("he's", 'he is'),
    ("she's", 'she is'),
    ("that's", 'that is'),
    ("there's", 'there is'),
    ("'d", ' would'),
    ('gonna', 'going to'),
    ('wanna', 'want to'),
]


def tok(signs, text, close=False, cat='N'):
    return dict(signs=list(signs), text=text, close=close, cat=cat)


def spell(w):
    w = re.sub(r'[^a-z0-9]', '', w.lower())
    return dict(
        signs=[LETTER.format(c) if c.isalpha() else c for c in w if c.isalpha() or c in NUM],
        text=w.upper(),
        close=False,
        cat=SPELLED[w].cat if w in SPELLED else 'N',
        spell=True,
    )


ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = {w: 10 * (i + 2) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
SCALE = {'hundred': 100, 'thousand': 1000, 'lakh': 100000, 'million': 1000000, 'crore': 10000000}
UR_N = dict(
    zip(
        'صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس بیس اکیس بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس'.split(),
        range(31),
    )
)
UR_N.update({'چالیس': 40, 'پچاس': 50, 'ساٹھ': 60, 'ستر': 70, 'نوے': 90, 'چھے': 6, 'چھہ': 6, 'اٹھاره': 18})
UR_SC = {'سو': 100, 'ہزار': 1000, 'لاکھ': 100000, 'کروڑ': 10000000}


def _value(run, scale):
    total = 0
    cur = None
    for kind, v in run:
        if kind == 'n':
            cur = v if cur is None else cur + v
        elif v == 100:
            cur = (1 if cur is None else cur) * 100
        else:
            total += (1 if cur is None else cur) * v
            cur = None
    return total + (cur or 0)


def digits_en(t):
    """'twenty two' -> '22', 'five hundred' -> '500'. Single words up to ten stay words. Also clock times and ages."""
    W = re.findall(
        r"[A-Za-z]+(?:'[a-z]+)?|\d+|[^A-Za-z\d]+",
        (
            re.sub(r"(?<=[a-z])-(?=[a-z])", ' ', t, flags=re.I)
            if re.search(r'\b(' + '|'.join(TENS) + r')-', t, re.I)
            else t
        ),
    )
    o = []
    i = 0

    def kind(w):
        l = w.lower()
        return (
            ('n', ONES.index(l))
            if l in ONES
            else ('n', TENS[l]) if l in TENS else ('s', SCALE[l]) if l in SCALE else None
        )

    while i < len(W):
        k = kind(W[i])
        if k is None or k[0] == 's' and not (o and o[-1].strip() == '' and len(o) > 1 and o[-2].lower() in ('a',)):
            o.append(W[i])
            i += 1
            continue
        run = [k]
        j = i + 1
        while j + 1 < len(W) and W[j].isspace():
            n = kind(W[j + 1])
            if n is None and W[j + 1].lower() == 'and' and run[-1][0] == 's' and j + 3 < len(W) and kind(W[j + 3]):
                j += 2
                continue
            if n is None or n[0] == 'n' and run[-1][0] == 'n' and not (run[-1][1] >= 20 and n[1] < 10):
                break
            run.append(n)
            j += 2
        if len(run) == 1 and run[0][1] <= 10 and run[0][1] > 0:
            o.append(W[i])
            i += 1
            continue
        if run[0][0] == 's' and len(o) > 1:
            del o[-2:]
        o.append(str(_value(run, SCALE)))
        i = j
    t = re.sub(r'\bhow much (?:does|do|did) (.+?) cost\b', r'how much is \1', ''.join(o), flags=re.I)
    t = re.sub(r"\bit(?:'s| is) (\w+) ?o'? ?clock", r'time \1', t, flags=re.I)
    t = re.sub(r"\b(?:at )?(\w+) ?o'? ?clock", r'time \1', t, flags=re.I)
    t = re.sub(r'\b(\d+) ?(?:am|pm)\b', r'time \1', t, flags=re.I)
    t = re.sub(r'\b(years?|months?|weeks?|days?) old\b', r'\1', t, flags=re.I)
    return t


OWNER = {'he': 'his', 'she': 'her', 'they': 'their', 'it': 'its', 'you': 'your', 'i': 'my', 'we': 'our'}
SIMPLER = [
    (r'\bhow old (?:is|are|was|were) (he|she|they|we|i)\b', lambda m: f'what is {OWNER[m[1].lower()]} age'),
    (r"\bhow old (?:is|are|was|were) (?!you\b)([^?.!,]+)", lambda m: f"what is {m[1].strip()}'s age"),
    (r"\bthe (name|age|colou?r|price|meaning) of ((?:your|my|his|her|our|their|the|this|that) )?(\w+)", r"\2\3's \1"),
    (
        r'\b(?:come|came|comes|coming) back\b',
        lambda m: {'came': 'returned', 'coming': 'returning'}.get(m[0].split()[0].lower(), 'return'),
    ),
    (r'\b(?:get|reach) (?:to )?(?=(?:the|a|my|your) \w+(?: station| stop)?\?)', 'go to '),
    (r'\bhow is your health\b', 'how are you'),
    (r'\bnot feeling (?:well|good)\b', 'ill'),
    (r"\b(?:don't|do not|doesn't|does not) feel (?:well|good)\b", 'am ill'),
    (r'\b(?:my|his|her|our|their|(?<!do )your) own\b', 'own'),
    (r'\b(?:at )?what time (?=(?:do|does|did|will|can|should|is the|are the) )', 'when '),
    (r'\bi was born (?:in|on)\b', 'my birthday is in'),
    (r'\b(?:get|gets|getting|got) married\b', 'wedding'),
    (r'\b(?:does|do|did) (my|your|his|her|the) (\w+) hurt\b', r'is \1 \2 ache'),
    (r'\bwhat (?:does|do|did) ([^?.!,]+?) mean\b', r'what is \1'),
    (r'\b(?:turn|switch) off\b', 'close'),
    (r'\b(?:turn|switch) on\b', 'start'),
    (
        r'\b(?:take|takes|took|taking|have) ((?:my|your|his|her|the|this|that|some) )?(medicines?|medication|tablets?|pills?)\b',
        r'eat \1medicine',
    ),
    (
        r'\bhow (far|big|tall|long|hot|cold|good|difficult|expensive) (is|are|was|were) ([^?.!,]+)',
        r'\3 \1 how much',
    ),
    (r'\ba (head|stomach|tooth|back|ear)ache\b', r'\1 ache'),
    (r'\b(head|stomach|tooth|back|ear)ache\b', r'\1 ache'),
    (
        r'\b(?:pain|ache) in (?:my|the) (head|stomach|tooth|teeth|throat|chest|back|leg|arm|eye|ear|knee|foot|hand)\b',
        r'\1 ache',
    ),
    (r'\b(\w+) (hurts?|is hurting|is aching)\b', r'\1 ache'),
    (r'\b(?:have|has) got\b', lambda m: m[0].split()[0]),
    (r'\bhave to\b|\bhas to\b|\bneed to\b|\bneeds to\b|\bought to\b', 'must'),
    (r'\bhad to\b', 'must'),
]


def simpler(t):
    """Other ways to say the same: 'how old is Ali' = 'what is Ali's age', 'the name of your city' = 'your city's name'."""
    for a, b in SIMPLER:
        t = re.sub(a, b, t, flags=re.I)
    return t


def digits_ur(W):
    """Urdu number words -> digits. 'دو' is also 'give': it is a number only before something that is counted."""
    o = []
    i = 0
    I = urdu_index()

    def counted(j):
        if j >= len(W):
            return False
        w = W[j]
        if w in UR_SC or w in (
            'بجے',
            'گھنٹے',
            'دن',
            'سال',
            'مہینے',
            'ہفتے',
            'منٹ',
            'کپ',
            'گلاس',
            'کلو',
            'بار',
            'روپے',
            'مرتبہ',
            'دفعہ',
        ):
            return True
        s = I.get(w)
        return bool(s) and s[0][0][0] != '<' and lex(s[0][0]).cat == 'N' and w not in ('مدد',)

    while i < len(W):
        w = W[i]
        if w in UR_N and (w != 'دو' or counted(i + 1)):
            run = [('n', UR_N[w])]
            j = i + 1
            while j < len(W) and (
                W[j] in UR_SC or W[j] in UR_N and run[-1][0] == 's' and (W[j] != 'دو' or counted(j + 1))
            ):
                run.append(('s', UR_SC[W[j]]) if W[j] in UR_SC else ('n', UR_N[W[j]]))
                j += 1
            v = _value(run, UR_SC)
            o.append(str(v) if not (len(run) == 1 and w != 'دو' and 0 < v <= 10) else w)
            if j < len(W) and W[j] == 'بجے':
                o[-1] = str(v)
                o.insert(len(o) - 1, 'وقت')
                j += 1
            i = j
            continue
        if w.isdigit() and i + 1 < len(W) and W[i + 1] == 'بجے':
            o += ['وقت', w]
            i += 2
            continue
        o.append(w)
        i += 1
    return o


def number(w):
    """Digits -> number signs (a combination of the available ones)."""
    if w in NUM:
        return [w]
    if w[0] == '0' or len(w) >= 7 and not w.endswith('000'):
        return list(w)  # a telephone number: digit by digit
    n = int(w)
    o = []
    for v in (10000000, 100000, 10000, 1000, 500, 100, 10):
        if n >= v and v != 10:
            q = n // v
            if q > 1 and v > 10:
                o += number(str(q)) if q < 10 else []
            if q < 10:
                o.append(str(v))
                n %= v
    if n:
        o += [c for c in str(n)]
    return o


def tag_english(text):
    t = ' ' + text.lower().replace('’', "'") + ' '
    t = re.sub(r"\b(?!(?:it|he|she|that|what|who|where|how|there|let|when)'s)([a-z]+)'s(?= [a-z])", r"\1 'of", t)
    t = re.sub(r"\b([a-z]+s)'(?= [a-z])", r"\1 'of", t)
    for a, b in CONTR:
        t = t.replace(a, b)
    I = english_index()
    W = re.findall(r"[a-z']+|\d+|[.?!,;]", t)
    out = []
    i = 0
    while i < len(W):
        w = W[i]
        if w in '.?!,;':
            out.append(dict(cat='END' if w != ',' else 'COMMA', text=w))
            i += 1
            continue
        for n in (6, 5, 4, 3, 2):
            p = ' '.join(W[i : i + n])
            if len(W[i : i + n]) == n and p in I:
                g, c = I[p]
                cat = (
                    'GEST'
                    if g[0] == '<thanks>'
                    else (
                        'TIME'
                        if g[0] in TIME or p in ('every day',)
                        else (
                            'PHR'
                            if p
                            in (
                                'how are you',
                                'what is your name',
                                'how old are you',
                                'what time is it',
                                'what is the time',
                                'how are you doing',
                                'i am sorry',
                                'i m sorry',
                                'excuse me',
                                'peace be upon him',
                                'may allah have mercy on us',
                                'do your own work',
                            )
                            else (
                                'WH'
                                if g[-1] == 'what' and len(g) > 1
                                else 'V' if g[0] in ('search', 'conversation') or p.startswith('work') else 'N'
                            )
                        )
                    )
                )
                e = tok(g, p, c, cat)
                e['lem'] = g[0] if cat == 'V' else None
                e['form'] = 'base'
                out.append(spell('psl') if p == 'sign language' else e)
                i += n
                break
        else:
            if w.isdigit():
                out.append(tok(number(w), w, False, 'NUM'))
                i += 1
                continue
            nx = W[i + 1] if i + 1 < len(W) else ''
            if (
                w == 'ago'
                and out
                and out[-1]['signs']
                and out[-1]['signs'][0]
                in ('day', 'week', 'month', 'year', 'hour', 'minute(unit-of-time)', 'second(unit-of-time)')
            ):
                u = out.pop()
                n = out.pop() if out and out[-1]['cat'] == 'NUM' else tok(['1'], 'a', False, 'NUM')
                out.append(
                    tok(n['signs'] + u['signs'] + ['before'], n['text'] + ' ' + u['text'] + ' ago', False, 'TIME')
                )
                i += 1
                continue
            if w == "'of":
                out.append(tok(['ka'], "'s", False, 'GEN'))
                i += 1
                continue
            if w in BE:
                out.append(dict(cat='BE', text=w, signs=[BE[w]] if BE[w] else []))
            elif w in ('will', 'shall'):
                out.append(dict(cat='FUT', text=w, signs=[]))
            elif w in ('can', 'could', 'would', 'may', 'might'):
                out.append(dict(cat='MOD', text=w, signs=[]))
            elif w in ('should', 'must'):
                out.append(dict(cat='MUST', text=w, signs=['necessary']))
            elif w in ('have', 'has', 'had'):
                out.append(dict(cat='HAVE', text=w, signs=[]))
            elif (
                w == 'going'
                and nx == 'to'
                and i + 2 < len(W)
                and lemma(W[i + 2])
                and I.get(W[i + 2], ((), 0))[0][:1] != ('market',)
            ):
                out.append(dict(cat='FUT', text='going to', signs=[]))
                i += 2
                continue
            elif (
                w in ('do', 'does', 'did')
                and i + 1 < len(W)
                and any(lemma(q) or q == 'have' for q in W[i + 1 : i + 7])
                and not (
                    w == 'do'
                    and (not out or out[-1]['cat'] in ('END', 'COMMA', 'GEST'))
                    and nx in ('your', 'my', 'his', 'her', 'our', 'their', 'the', 'this', 'that', 'it')
                    and '?' not in W[i:]
                )
            ):
                out.append(dict(cat='DO', text=w, signs=[]))
            elif w in ('and', 'but'):
                out.append(dict(cat='AND', text=w, signs=['and'] if w == 'and' else []))
            elif w in (
                'in',
                'inside',
                'at',
                'on',
                'from',
                'with',
                'until',
                'till',
                'for',
                'near',
                'beside',
                'to',
                'of',
            ):
                out.append(dict(cat='PREP', text=w, signs=list(I[w][0]) if w in I and w not in ('to', 'of') else []))
            elif w == 'there' and (
                nx in BE
                and nx not in ('been', 'being')
                or out
                and out[-1]['cat'] == 'BE'
                and nx not in ('', '?', '.')
            ):
                out.append(dict(cat='EXIST', text='there', signs=[]))
            elif w in ('left', 'right') and (
                nx in ('side', 'hand') or i and W[i - 1] in ('turn', 'the', 'on', 'to', 'your', 'go', 'keep', 'my')
            ):
                out.append(spell(w))
            elif w in SKIP:
                pass
            elif (
                w in ('closed', 'open')
                and any(z['cat'] == 'BE' for z in out[-6:])
                and not any(z['cat'] in ('HAVE', 'FUT') for z in out[-6:])
            ):
                out.append(tok(['shut' if w == 'closed' else '<open>'], w, False, 'ADJ'))
            elif w == 'psl':
                out.append(spell('psl'))
            elif w in ('not', 'no', 'never'):
                out.append(tok(['not'], w, False, 'NEG'))
            elif w in ('what', 'which', 'when', 'who', 'whom', 'whose', 'how', 'where', 'why'):
                out.append(tok(['whom', 'ka'] if w == 'whose' else I[w][0], w, False, 'WH'))
            else:
                v = lemma(w) if w in VERBMAP or w in IRR or w not in I else None
                prev = out[-1]['cat'] if out else None
                pt = out[-1].get('text') if out else None
                nounish = (
                    pt in ('my', 'your', 'his', 'her', 'our', 'their')
                    or pt in ('have', 'has', 'had', 'no')
                    and v
                    and v[1] == 'base'
                    or prev == 'PREP'
                    and v
                    and v[1] == 'base'
                    and pt != 'to'
                    or (
                        i
                        and W[i - 1]
                        in (
                            'a',
                            'an',
                            'the',
                            'my',
                            'your',
                            'his',
                            'her',
                            'our',
                            'their',
                            'this',
                            'that',
                            'some',
                            'any',
                            'of',
                            'in',
                            'at',
                            'on',
                            'from',
                            'with',
                            'for',
                        )
                    )
                )
                spelled = v and VERBMAP[v[0]][0] == '='
                nounish |= bool(
                    spelled and v[1] == 'base' and W[i + 1 : i + 2] in (['is'], ['was'])
                )  # 'Hope is good'
                if v and not (nounish and v[1] != 'ing' and (spelled or w in I or any(q in I for q in singular(w)))):
                    m = VERBMAP[v[0]]
                    c = m.endswith('~')
                    e = dict(spell(m[1:]), cat='V') if m[0] == '=' else tok(m.rstrip('~').split(), w, c, 'V')
                    e['lem'] = v[0]
                    e['form'] = v[1]
                    out.append(e)
                elif w in ('his', 'her', 'their'):
                    j = W[i + 1] if i + 1 < len(W) else ''
                    poss = (
                        j
                        and j not in '.?!,;'
                        and j not in BE
                        and not (lemma(j) and w == 'her' and j not in I)
                        and j
                        not in (
                            'to',
                            'and',
                            'at',
                            'in',
                            'on',
                            'with',
                            'from',
                            'for',
                            'today',
                            'tomorrow',
                            'now',
                            'again',
                        )
                    )
                    out.append(tok(['that'], w, False, 'POSS' if poss or w != 'her' else 'PRO'))
                elif w in I:
                    g, c = I[w]
                    s0 = g[0]
                    cat = (
                        'TIME'
                        if s0 in TIME
                        or ' '.join(g) in TIME_S
                        and w in ('yesterday', 'tonight', 'daily', 'everyday', 'later')
                        else (
                            'PRO'
                            if s0 in PRON
                            else (
                                'POSS'
                                if s0 in POSS or s0 in OWN
                                else (
                                    'ADJ'
                                    if s0 in ADJ or s0 in STATE or s0 == 'necessary'
                                    else (
                                        'ADV'
                                        if s0 in ADV
                                        else (
                                            'NUM'
                                            if s0 in NUM or s0 in ('2', '3')
                                            else (
                                                ('ADJ' if len(g) > 1 else GCAT.get(s0, 'GEST'))
                                                if s0[0] == '<'
                                                else 'N'
                                            )
                                        )
                                    )
                                )
                            )
                        )
                    )
                    out.append(tok(g, w, c, cat))
                else:
                    for q in singular(w):
                        if q in I:
                            out.append(tok(I[q][0], w, I[q][1], 'N'))
                            break
                    else:
                        out.append(spell(w))
            i += 1
    return out


def verb_signs(e, subj, fut, style, prog, perf, g):
    """Inflected sign(s) for a verb token."""
    l = {
        'look': 'see',
        'watch': 'see',
        'arrive': 'come',
        'leave': 'go',
        'travel': 'go',
        'return': 'come',
        'visit': 'go',
        'read': 'see',
        'show': 'see',
    }.get(e['lem'], e['lem'])
    f = e['form']
    p, n = subj
    T = {
        'go': dict(b='jao', f1='jaun', f3='jaey', fp='jaein', pm='gia', pf='gei', pp='gey'),
        'come': dict(b='aao', f1='aaun', f3='aaey', fp='aaein', pm='aaia(came)', pf='aaei(came)', pp='aaey'),
        'see': dict(b='dekho', f1='dekhun', f3='dekhy', fp='dekhein', pm='dikha', pf='dekhi', pp='dikha'),
        'do': dict(b='kro', f1='krun', f3='kry', fp='krein', pm='kro', pf='kro', pp='kro'),
    }.get(l)
    past = f == 'past' or (f == 'part' and not fut)
    if T:
        if fut:
            s = [T['f1'] if (p, n) == (1, 's') else T['b'] if p == 2 else T['fp'] if n == 'p' else T['f3']]
        elif past:
            s = [T['pp'] if n == 'p' or p == 2 else T['pf'] if g == 'f' else T['pm']]
        else:
            s = [T['b']]
    else:
        s = list(e['signs'])
        if style == 'full' and s[-1] in LV:
            s.append(
                'kro'
                if not fut
                else 'krun' if (p, n) == (1, 's') else 'krein' if n == 'p' else 'kry' if p == 3 else 'kro'
            )
    if past and not T:
        s.append('has(chuki)' if g == 'f' else 'has(chuka)')
    if prog and style == 'full':
        s.append(
            'rhi(-ing-auxiliary-verb)'
            if g == 'f'
            else 'rhy(-ing-auxiliary-verb)' if n == 'p' or p == 2 else 'rha(-ing-auxiliary-verb)'
        )
    return s


def clause_english(T, style):
    rain = any(t.get('signs') == ['rain'] for t in T)
    heat = any(t['cat'] == 'TIME' for t in T) and any(t.get('signs') and t['signs'][0] in ('hot', 'cold') for t in T)
    # 'it is raining': the 'it' means nothing
    start = T[0]['cat']
    if rain or heat:
        T = [t for t in T if t.get('text') != 'it']
    time = [t for t in T if t['cat'] == 'TIME']
    wh = [t for t in T if t['cat'] == 'WH']
    neg = [t for t in T if t['cat'] == 'NEG']
    fut = any(t['cat'] == 'FUT' for t in T)
    must = [t for t in T if t['cat'] == 'MUST']
    be = [t for t in T if t['cat'] == 'BE']
    first = T[0]['cat']
    have = [t for t in T if t['cat'] == 'HAVE']
    R = [t for t in T if t['cat'] not in ('TIME', 'WH', 'NEG', 'FUT', 'MUST', 'MOD', 'DO', 'GEST')]
    G = [t for t in T if t['cat'] == 'GEST']
    exist = any(t['cat'] == 'EXIST' for t in T)
    T = [t for t in T if t['cat'] != 'EXIST']
    R = [t for t in R if t['cat'] != 'EXIST']
    first = start if start != 'EXIST' else T[0]['cat'] if T else first
    did = any(t['cat'] == 'DO' and t['text'] == 'did' for t in T)
    vi = [i for i, t in enumerate(R) if t['cat'] == 'V']
    phr = [t for t in T if t['cat'] == 'PHR']
    if phr and len(R) <= 2:
        return G + time + phr, any(x in WHW for t in phr for x in t['signs'])
    main = None
    if vi:
        main = vi[0]
        if (
            len(vi) > 1
            and R[vi[0]]['lem'] in ('want', 'need', 'like', 'try', 'start', 'have')
            and not any(t['cat'] in ('N',) for t in R[vi[0] + 1 : vi[1]])
        ):
            pass
    q = (
        first in ('BE', 'DO', 'MOD', 'FUT', 'HAVE')
        and T[0].get('text') != 'be'
        and not (len(T) > 1 and T[1]['cat'] == 'NEG')
        and not exist
    ) or bool(wh)
    subj, rest = [], []
    if main is not None:
        pre = [t for t in R[:main] if t['cat'] not in ('BE', 'HAVE')]
        post = [t for t in R[main + 1 :] if t['cat'] not in ('BE',)]
        subj, rest = pre, post
    else:
        bi = next((i for i, t in enumerate(R) if t['cat'] in ('BE', 'HAVE')), None)
        if bi is None:
            subj, rest = R, []
        elif bi == 0:
            k = 1
            while (
                k < len(R)
                and R[k]['cat'] in ('POSS', 'ADJ', 'NUM')
                and k + 1 < len(R)
                and R[k + 1]['cat'] in ('N', 'ADJ')
                and R[k]['cat'] != 'PRO'
            ):
                k += 1
            subj, rest = R[1 : k + 1], R[k + 1 :]
        else:
            subj, rest = R[:bi], R[bi + 1 :]
    rest = [t for t in rest if t['cat'] not in ('HAVE',)]

    def postpositions(L):
        """'with my friend' -> 'my friend with'"""
        o = []
        i = 0
        while i < len(L):
            t = L[i]
            if t['cat'] == 'PREP':
                j = i + 1
                while j < len(L) and L[j]['cat'] != 'PREP' and L[j]['cat'] not in ('V', 'AND', 'ADV'):
                    j += 1
                    if L[j - 1]['cat'] in ('N', 'PRO') and not (
                        j < len(L) and L[j]['cat'] == 'N' and L[j - 1]['cat'] == 'N'
                    ):
                        break
                while j + 1 < len(L) and L[j]['cat'] == 'AND' and L[j + 1]['cat'] in ('N', 'POSS', 'ADJ', 'PRO'):
                    j += 2  # 'with my father and my mother'
                    while j < len(L) and L[j - 1]['cat'] not in ('N', 'PRO') and L[j]['cat'] in ('N', 'ADJ'):
                        j += 1
                if j == i + 1 and j < len(L) and L[j]['cat'] == 'ADV' and L[j]['signs'][0] in ('here', 'there'):
                    j += 1  # 'near here'
                np = L[i + 1 : j]
                if t['text'] == 'of' and o:  # book of Ali -> Ali (ka) book
                    k = len(o) - 1
                    while k > 0 and o[k - 1]['cat'] in ('ADJ', 'NUM'):
                        k -= 1
                    o[k:k] = np + [tok(['ka'], 'of', False, 'GEN')]
                else:
                    keep = t['signs'] and not (t['text'] in ('for',) and not np)
                    o += np + (
                        [tok(t['signs'], t['text'], False, 'POST')]
                        if keep and (np or t['text'] in ('near', 'inside'))
                        else []
                    )
                i = j
            else:
                o.append(t)
                i += 1
        return o

    if wh and wh[0]['text'] == 'whose' and main is None:  # 'whose book is this' -> this, whose book
        a = T.index(wh[0])
        thing = [t for t in T[a + 1 :] if t['cat'] in ('ADJ', 'N', 'NUM')]
        others = [t for t in T if t not in thing and t is not wh[0] and t['cat'] not in ('BE', 'TIME', 'GEST')]
        return G + time + others + [wh[0]] + thing, True
    counted = []  # 'how much tea do you want' -> you, how much tea, want
    if wh and wh[0]['text'] in ('how much', 'how many', 'which', 'what') and subj:
        a = T.index(wh[0]) + 1
        b = a
        while b < len(T) and T[b]['cat'] in ('ADJ', 'N'):
            b += 1
        if (
            a < b < len(T)
            and T[b]['cat'] in ('DO', 'BE', 'FUT', 'MOD', 'HAVE')
            and (T[b]['cat'] != 'BE' or wh[0]['text'][:3] == 'how')
        ):
            things = T[a:b]
            subj = [t for t in subj if t not in things]
            rest = [t for t in rest if t not in things]
            counted, wh = [wh[0]] + things, wh[1:]
    s0 = subj[0] if subj else None
    asker = s0 is None and bool(wh) and wh[0]['signs'] == ['who']  # 'who wants tea'
    to = []
    if main is not None and R[main]['lem'] == 'give' and rest:  # 'give Ali the book', 'give the book to Ali'
        at = next((i for i, t in enumerate(rest) if t['text'] == 'to'), None)
        human = lambda t: t.get('spell') or t['signs'] and t['signs'][0][0] != '<' and lex(t['signs'][0]).human
        first = next((i for i, t in enumerate(rest) if t['cat'] == 'N'), None)
        if at is not None and any(t['cat'] == 'N' and human(t) for t in rest[at + 1 :]):
            to, rest = rest[at + 1 :], rest[:at]
        elif first is not None and human(rest[first]) and any(t['cat'] == 'N' for t in rest[first + 1 :]):
            to, rest = rest[: first + 1], rest[first + 1 :]
        if to:
            to = to + [tok(['to'], 'to', False, 'POST')]
    p, n, g = 3 if asker else 2, 's', 'm'
    if s0 is not None:
        w = [t['text'] for t in subj]
        p = (
            1
            if s0['cat'] == 'PRO' and s0['signs'][0] in ('me', 'we', 'us(we)')
            else 2 if s0['cat'] == 'PRO' and s0['signs'][0] == 'tm' else 3
        )
        n = (
            'p'
            if s0['text'] in ('we', 'us', 'they', 'them')
            or any(t['cat'] == 'AND' for t in subj)
            or subj[-1]['text'] in ('people', 'men', 'women', 'boys', 'girls', 'students', 'children')
            else 's'
        )
        g = 'f' if any(x in FEM_SUBJ for x in w) else 'm'
    verb = []
    if main is not None:
        v = dict(R[main])
        prog = v['form'] == 'ing' and not fut
        if did:
            v['form'] = 'past'
        elif be and any(b['text'] in ('was', 'were') for b in be) and v['form'] == 'ing':
            pass
        extra = [t for t in rest if t['cat'] == 'V']
        rest = [t for t in rest if t['cat'] != 'V']
        if v['form'] == 'part' and not have and not be:
            v['form'] = 'past'
        if neg and v['form'] == 'past' and v['lem'] in ('go', 'come', 'see'):
            pass
        vs = []
        for e in extra:
            say = (
                [] if e.get('spell') else verb_signs(dict(e, form='base'), (p, n), False, 'natural', False, False, g)
            )
            vs.append(e if e.get('spell') else tok(say, e['text'], e['close'], 'V'))
        if v.get('spell'):
            vs.append(v)
        else:
            say = verb_signs(v, (p, n), fut and not extra, style, prog, bool(have), g)
            vs.append(tok(say, v['text'], v['close'], 'V'))
        verb = vs
        if fut and not any(t['signs'][0] in FUTURE_TIME for t in time) or fut and style == 'full':
            verb.append(tok(['gi' if g == 'f' else 'gy' if n == 'p' or p == 2 else 'ga(will)'], 'will', False, 'AUX'))
        if style == 'full' and prog:
            verb.append(
                tok(['am' if (p, n) == (1, 's') else 'are' if n == 'p' or p == 2 else 'is'], '', False, 'AUX')
            )
        if any(b['text'] in ('was', 'were') for b in be) and prog:
            verb.append(tok(['thi' if g == 'f' else 'thy' if n == 'p' or p == 2 else 'tha'], 'was', False, 'AUX'))
    else:
        b = be[0] if be else None
        if have and s0 is not None:
            verb = [tok(['is' if not any(h['text'] == 'had' for h in have) else 'tha'], 'have', False, 'AUX')]
            if s0['cat'] == 'PRO':
                P = {'me': 'mera', 'we': 'hmara', 'tm': 'tmhara'}.get(s0['signs'][0])
                subj = [tok([P], s0['text'], False, 'POSS')] + subj[1:] if P else subj
                one = next((t for t in rest if t['cat'] in ('N', 'NUM')), None)
                if not P and not counted and one and one['cat'] == 'N' and lex(one['signs'][0]).human:
                    rest = [tok(['1'], 'a', False, 'NUM')] + rest  # 'she has a brother', not 'she is a brother'
                if one and one['cat'] == 'N' and lex(one['signs'][0]).place and P is None:
                    rest = [tok(['1'], 'a', False, 'NUM')] + rest
            elif rest and rest[0]['cat'] == 'N' and rest[0]['signs'][0][0] != '<' and lex(rest[0]['signs'][0]).place:
                rest = [tok(['1'], 'a', False, 'NUM')] + rest  # 'my father has a shop', not 'is at the shop'
            if counted:
                verb = []
        elif b is not None and b['text'] in ('was', 'were'):
            verb = [tok(['thi' if g == 'f' else 'thy' if b['text'] == 'were' else 'tha'], b['text'], False, 'AUX')]
        elif b is not None and (style == 'full' or exist) and b['signs']:
            verb = [tok(b['signs'], b['text'], False, 'AUX')]
        elif fut:
            verb = [tok(['ga(will)'], 'will', False, 'AUX')]
        if have and must == [] and False:
            pass
    if style == 'natural':
        subj = [t for t in subj]
    if main is None and T and T[0]['cat'] == 'BE' and not subj:
        subj, rest = rest, []
    if exist and rest and rest[0]['cat'] == 'PREP':  # 'a book is on the table' = table on book is
        subj, rest = rest, subj
    if main is not None and s0 is None:  # imperative: 'give me the book' -> me book give
        pass
    if (
        main is not None
        and s0 is None
        and not q
        and not fut
        and style == 'natural'
        and verb
        and verb[-1]['signs'][-1] in ORDER
        and (rest or verb[-1]['signs'][-1] in ('hard-work',) or neg)
        and not (verb[-1]['signs'][-1] == 'help' and rest and rest[0]['cat'] == 'PRO')
    ):
        verb.append(tok(['kro'], 'do', False, 'V'))
    front = wh if asker and any(t['cat'] == 'PRO' for t in rest) else []  # 'who me help': who helps me
    out = (
        time
        + front
        + postpositions(subj)
        + to
        + postpositions(rest)
        + counted
        + verb
        + must
        + neg
        + (wh if not front else [])
    )
    for i, t in enumerate(out):
        if t['cat'] == 'GEN':
            h = next((z for z in out[i + 1 :] if z['cat'] == 'N'), None)
            if h and h['signs'] and h['signs'][0] in FEM:
                t['signs'] = ['of(ki)']
    if style != 'natural':
        if q and not wh:
            out = [tok(['what'], '', False, 'WH')] + out
    return [t for t in G + out if t.get('signs')], q


# ---------------------------------------------------------------- Urdu
UR_W = """میں=me|مجھے,مجھ,مجھکو=me|میرا=mera|میری=meri|میرے=mery|ہم=we|ہمیں=us(we)|ہمارا=hmara|ہماری=hmari|ہمارے=hmary|تم=tm|تمہیں,تمھیں=tmhein|تمہارا,تمھارا=tmhara|تمہاری,تمھاری=tmhari|تمہارے,تمھارے=tmhary|تجھے=tm|آپ=aap|وہ,اس,اسے,ان,انہیں,انہوں,اُس,اُن=that|یہ=it|اپنا=apna(zati)|اپنی=apni|اپنے=apny|کون=who|کس,کسے=whom|کیا=what|کب=when|کیسا=kesa|کیسی=kesi|کیسے=kesy|کہاں=place what|کیوں=purpose what|کتنا,کتنی,کتنے=accounting what
نہیں,نہ,مت=not|اور=and|سے=from|پر=at|تک=until|ساتھ=with|لیے,لئے=liy(for)|قریب,نزدیک,پاس=near|اندر=in|کو=to|کا=ka|کی=of(ki)|کے=of(ky)|نے=ny|ہے=is|ہیں=are|ہو=are|ہوں=am|تھا=tha|تھی=thi|تھے,تھیں=thy|گا=ga(will)|گی=gi|گے=gy|رہا=rha(-ing-auxiliary-verb)|رہی=rhi(-ing-auxiliary-verb)|رہے=rhy(-ing-auxiliary-verb)|رہو=rho(-ing-auxiliary-verb)|چکا=has(chuka)|چکی=has(chuki)|چکے=chuky(have)
جاتا,جاتی,جاتے,جا,جانا,جاؤ,جائیے=jao|جاؤں=jaun|جائیں=jaein|جائے=jaey|گیا=gia|گئی,گئیں=gei|گئے=gey|آتا,آتی,آتے,آ,آنا,آؤ=aao|آؤں=aaun|آئیں,آئیے=aaein|آئے=aaey|آیا=aaia(came)|آئی=aaei(came)|دیکھو,دیکھ,دیکھنا,دیکھتا,دیکھتی,دیکھتے=dekho|دیکھوں=dekhun|دیکھیں=dekhein|دیکھے=dekhy|دیکھا=dikha|دیکھی=dekhi|کرو,کر,کرنا,کیجیے=kro|کروں=krun|کریں=krein|کرے=kry|کرتا=does(krta)|کرتی=does(krti)|کرتے=krty(do)|دو,دے,دینا,دیں,دیا,دی,دیتا,دیتی,دیتے,دوں=give|بناؤ,بنا,بنانا,بنایا,بنائی,بناتا,بناتی,بناتے,بناؤں=make|کھیلو,کھیل,کھیلنا,کھیلتا,کھیلتی,کھیلتے,کھیلا=play(sports)|چلو,چل,چلنا,چلتا,چلتی=walk|جاگو,جاگنا=wake|ڈھونڈو,ڈھونڈنا,ڈھونڈ=find|چھین,چھیننا=snatch|بولو,بولنا,بولتا,بات,باتیں,بتاؤ,کہو,کہا=conversation|مدد=help|کام=work|انتظار=wait|کوشش=try|استعمال=use|تلاش=search|معاف,معافی=forgive|شروع=start|بند=shut|نفرت=hate|پسند,پیار,محبت=admire|وعدہ=promise|عزت=respect|آرام=relax|سو,سونا,سوتا,سوتی,سوتے,سویا=<sleep>|کھاؤ,کھاتا,کھاتی,کھاتے,کھا,کھایا,کھائی,کھاؤں=<eat>|پیو,پیتا,پیتی,پیتے,پی,پینا,پیا,پیوں=<drink>|لکھو,لکھ,لکھنا,لکھتا,لکھتی,لکھتے,لکھا=<write>|کھولو,کھول,کھولنا,کھولیں,کھلا=<open>|پڑھو,پڑھ,پڑھنا,پڑھتا,پڑھتی,پڑھتے,پڑھا=book focus~|خریدو,خرید,خریدنا,خریدا=shop~|رہتا,رہتی,رہتے,رہنا=house~|سمجھ,سمجھو,سمجھا,جانتا,جانتی,جانتے,معلوم=information~|پتا ہے,پتہ ہے=information~|پتا نہیں,پتہ نہیں=information not~|چاہیے,چاہتا,چاہتی,چاہتے=desire|ضرورت,ضروری=necessary|ختم,مکمل=complete
آج=today|کل=tomorrow|پرسوں=day-after-tomorrow|اب=ab|ابھی=right-now|ہمیشہ=always|صبح=morning|شام=evening|رات=night|دوپہر=noon|دن=day|جمعہ=friday|ہفتہ,ہفتے=week|اتوار=sunday|جمعرات=thursday|مہینہ,مہینے=month|سال=year|پہلے=before|بعد=next|دوبارہ,پھر=again|یہاں,ادھر=here|وہاں,اُدھر=there|بہت,زیادہ=very|تھوڑا,تھوڑی,کم=few|شاید=perhaps
اچھا,اچھی,اچھے,ٹھیک,عمدہ=good|بیمار=ill|خوش=happiness|اداس=unhappy|ناراض=angry(displeased)|غصہ=anger|پریشان=upset|مصروف=busy|پیاس,پیاسا=thirst|بھوک,بھوکا,بھوکی=<eat> desire~|تھکا,تھکی,تھک,تھکاوٹ=relax desire~|بڑا,بڑی,بڑے=<big>|چھوٹا,چھوٹی,چھوٹے=<small>|بہرا,بہری,بہرے=<deaf>|خوبصورت,پیارا,پیاری=beautiful|نیا,نئی,نئے=new|گرم=hot|ٹھنڈا,ٹھنڈی,ٹھنڈے,سرد=cold|دور=far|مشکل=difficult|آسان=easy|غلط=wrong|صحیح,درست,سچ=true|جھوٹ=untruth|غریب=poverty|تیز=quick|سب,تمام,سارا,سارے,ساری=all|برا,بری,برے,خراب=spoiled
والد,ابو,ابا,باپ,بابا=papa|والدہ,امی,ماں=mother|بھائی=brother|بہن=sister|بیٹا,بیٹے=son|بیٹی=daughter|دوست=friend|استاد=teacher|استانی=teacher|طالب=student|علم=<skip>|لڑکا,لڑکے=boy|لڑکی=girl|آدمی,مرد=male|عورت=woman|لوگ,لوگوں=people|ڈاکٹر=doctor(physician)|نام=name|عمر=age|گھر=house|اسکول,سکول=school|کالج=college|یونیورسٹی=university|دفتر,آفس=office|ہسپتال=hospital|بازار=market|دکان=shop|مسجد=mosque|لاہور=lahore|کتاب,کتابیں=book|قلم,پین=pen|چائے=tea|پانی=beverage~|کھانا=roti~|روٹی=roti|فون,موبائل=<phone>|شکریہ=<thanks>|ہاں,جی=<yes>|بچہ,بچے,بچوں,بچی=boy girl~|پارک=garden|لگی,لگا,لگ,لگتا,لگتی,لگ=<skip>|سو رہا,سو رہی,سو رہے,سو جاؤ,سو گیا,سو گئی=<sleep>|دودھ=milk|چاول=rice|دوا,دوائی=medication|درد,تکلیف=ache|گاڑی,کار=car|موسم=weather|چھٹی=holiday|امتحان=examination|وقت,ٹائم=time|پیسے,پیسہ,رقم=wealth|روپے,روپیہ,روپوں=wealth~|پچھلے سال=before year|پچھلے مہینے,پچھلے ماہ=before month|پچھلے ہفتے=before week|اگلے سال=next year|اگلے مہینے,اگلے ماہ=next month|اگلے ہفتے=next week|فلم=movie|نماز=salat|اللہ=allah|شادی=wedding|مسئلہ,مسئلے=trouble|سلام,السلام=<wave>|براہ=<please>|مہربانی=<please>|سکتا,سکتی,سکتے,سکو,سکوں,والا,والی,والے,ہی,بھی,تو=<skip>|ایک=1|دو۔=2|تین=3|چار=4|پانچ=5|چھ=6|سات=7|آٹھ=8|نو=9|دس=10|سو=100|ہزار=1000
صبح بخیر=good morning|شب بخیر=good night|شام بخیر=good evening|کیا وقت ہوا,وقت کیا ہوا,کیا وقت ہو رہا,کیا ٹائم ہوا,ٹائم کیا ہوا,کتنے بجے ہیں=time what|کتنے بجے=when|کی قیمت کیا,کتنے کی,کتنے کا,کتنے کے=accounting what|قیمت=wealth~|سے نفرت=hate|سے محبت,سے پیار=admire|نماز پڑھو,نماز پڑھیں=salat kro|نماز پڑھ,نماز پڑھنا,نماز پڑھتا,نماز پڑھتی,نماز پڑھتے,نماز پڑھی=salat|پڑھائی=book focus~|خریداری=shop~|بنو,بنیں=kro|مت ہو,نہ ہو=kro not|پاس ہو گیا,پاس ہو گئی,پاس ہو گئے,پاس کر لیا=pass(succeed) has(chuka)|فیل ہو گیا,فیل ہو گئی,فیل ہو گئے=fail has(chuka)|پاس ہو جاؤں گا,پاس ہو جاؤں گی,پاس ہو جائے گا,پاس ہو جائے گی=pass(succeed) ga(will)|فیل ہو جاؤں گا,فیل ہو جاؤں گی,فیل ہو جائے گا,فیل ہو جائے گی=fail ga(will)|پاس ہونا=pass(succeed)|کی طرف=at|میری طرف=me at|تمہاری طرف=tm at|ہماری طرف=us(we) at|ہو گیا,ہو گئی,ہو گئے=has(chuka)|کس کے پاس,کس نے=who|کھانا چاہتا,کھانا چاہتی,کھانا چاہتے=<eat> desire|کھانا کھاؤ,کھانا کھانا,کھانا کھاتا,کھانا کھاتی,کھانا کھاتے,کھانا کھایا,کھانا کھا=<eat>|آپ کا شکریہ,آپکا شکریہ,تمہارا شکریہ,بہت شکریہ,بہت بہت شکریہ=<thanks>|کے پاس جا,کے پاس جانا,کے پاس جاؤ,کے پاس جاتا=jao|کے پاس گیا=gia|کس چیز کی,کس چیز کا,کس چیز کے,کس چیز=what|نیند=<sleep>|نیند آ,نیند آتی,نیند آ رہی=<sleep>|تھک گیا,تھک گئی,تھک گئے,تھکا ہوا,تھکی ہوئی=relax desire~|اللہ حافظ,خدا حافظ=<wave>|پیار کرتا,پیار کرتی,محبت کرتا,محبت کرتی=admire
جماعت,جماعتوں=classroom~|شکر=<thanks>|اللہ کا شکر ہے,اللہ کا شکر=allah <thanks>|چلا گیا=gia|چلی گئی=gei|چلے گئے=gey|چلے جاؤ,چلا جاؤ,چلا جاتا,چلی جاتی=jao|بیٹھ,بیٹھو,بیٹھیں,بیٹھیے,بیٹھنا,بیٹھ جاؤ,بیٹھ جائیں=relax~|آ گیا,آگیا,آ گئے,آگئے=aaia(came)|آ گئی,آگئی=aaei(came)|مل,ملنا,ملتے,ملو,ملیں,ملوں,ملتا,ملتی=meeting(noun)|ملا,ملی,ملے,مل گیا,مل گئی,مل گئے=find~|کبھی,ہوتا,ہوتی,ہوتے,ہونا,ہوئی,ہوئے=<skip>|روز,ہر روز,روزانہ=all day|ہر=all|مرتبہ,دفعہ,بار=time|کیا ہوا,کیا ہو گیا,کیا ہو رہا=what|آہستہ=calm~|انشاءاللہ,ان شاء اللہ=allah desire~|سمجھ آ گئی,سمجھ آ گیا,سمجھ آئی,سمجھ آیا,سمجھ گیا,سمجھ گئی,سمجھ آتی,سمجھ آتا=information~|سمجھ نہیں آئی,سمجھ نہیں آیا,سمجھ نہیں آتی,سمجھ نہیں آتا,سمجھ نہیں آ رہی,سمجھ نہیں آ رہا=information not~|کون سی,کون سا,کون سے,کونسی,کونسا,کونسے=what|لیا,لی,لیے گئے=has(chuka)|لو,لیں,لینا,لے,لیتا,لیتی,لیتے=snatch~
السلام علیکم,وعلیکم السلام,سلام علیکم,اسلام علیکم,اسلام و علیکم,السلام و علیکم,وعلیکم سلام,و علیکم السلام=<wave>|یا,تب,اگر,کیونکہ,تاکہ,کہ,جو,جس,جن,جب,کوئی,کچھ,لیکن,مگر,ذرا,ہونا=<skip>|سے مل کر خوشی ہوئی=meeting(noun) happiness|نہیں پتا,نہیں پتہ=information not~|پتا چلا,پتہ چلا=information~|مہربانی کر کے,مہربانی کرکے,مہربانی فرما کر,برائے مہربانی,براہ مہربانی,براہ کرم,برائے کرم=<please>|تھکے,تھکے ہوئے=relax desire~|کوئی بات نہیں,کوئی مسئلہ نہیں=trouble not|میری طبیعت خراب=me ill|آپ کی طبیعت خراب=aap ill|تمہاری طبیعت خراب=tm ill|اس کی طبیعت خراب=that ill|کی طبیعت خراب=ill|میری طبیعت=me|آپ کی طبیعت=aap|تمہاری طبیعت=tm|اس کی طبیعت=that|کی طبیعت,طبیعت=<skip>|مبارک,مبارک ہو,مبارک باد,مبارکباد=happiness~|زندہ باد=good~|حضرت ابو بکر,حضرت ابوبکر=hazrat-abu-bakr|شادی شدہ=wedding|بہت مہربانی,آپ کی مہربانی=<thanks>|لگ گئی,لگ گیا,لگ گئے,لگا,لگتا,لگتی=<skip>|لینی,لینے=snatch~|کرنی,کرنے=kro|دینی,دینے=give|پلا دو,پلا دیں,پلاؤ,پلائیں=give|خیال رکھنا,خیال رکھو,خیال رکھیں=focus~|تنگ=angry(displeased)~|چلا دو,چلا دیں=start|بالکل=very~|منع=not|مزے کا,مزے کی,مزے کے,مزیدار,لذیذ=good~|چینی=sugar|ہوگا,ہوگی,ہونگے,ہوں گے=<skip>|خیریت=good|پیئیں,پئیں,پیئے,پیے=<drink>|جاننا=information~|چاہنا,چاہیں,چاہو=desire|کہہ,کہنا,کہتا,کہتی,کہتے,کہی,کہے,کہوں=conversation"""
# Everyday Urdu words that the dictionary does not list. They are shown like the English word: with its sign, with the
# nearest sign, or in English letters (always so after a *).
URDU_EN = """باہر=outside|اوپر=above|نیچے=below|پیچھے=behind|آگے,سامنے=front|دائیں=*right|بائیں=*left|بغیر=without|دونوں=both|صرف=only|کئی=many|اکیلا,اکیلی=alone|پیر,سوموار=monday|منگل=tuesday|بدھ=wednesday|دھوپ=sun|بادل=cloud|برف=ice|کمرہ=room|کھڑکی=window|بستر,پلنگ=bed|چادر=sheet|پنکھا=fan|بتی,روشنی=light|بلب=bulb|فریج=fridge|چولہا=stove|باورچی خانہ,باورچی خانے,کچن=kitchen|باورچی=chef|غسل خانہ,غسل خانے,باتھ روم=bathroom|صابن=soap|تولیہ=towel|شیشہ,آئینہ=mirror|گھڑی=watch|چابی=key|تالا=lock|کمپیوٹر=computer|لیپ ٹاپ=laptop|کاغذ=paper|کپڑے,کپڑا=clothes|شلوار=trousers|ٹوپی=cap|انگوٹھی=ring|چوڑی=bangle|لسی=lassi|گھی=ghee|تیل=oil|مرچ=chilli|مصالحہ,مسالا=spice|پراٹھا=paratha|سالن=curry|گوشت=meat|مٹر=peas|کھجور=*dates|بریانی=biryani|مہمان=guest|نرس=nurse|پولیس=police|ڈرائیور=driver|درزی=tailor|دھوبی=washerman|نائی=barber|موچی=cobbler|انجینئر=engineer|سر=*head|بال=hair|آنکھ=eye|کان=ear|ناک=nose|منہ=mouth|ہونٹ=lip|دانت=tooth|زبان=language|گلا=throat|گردن=neck|کندھا=shoulder|ہاتھ=hand|بازو=arm|انگلی=finger|ناخن=nail|سینہ=chest|پیٹ=stomach|کمر=*back|ٹانگ=leg|گھٹنا=knee|پاؤں,پیروں=foot|دل=heart|خون=blood|ہڈی=bone|جلد=soon|بخار=fever|کھانسی=cough|زکام,نزلہ=flu|چوٹ=injury|زخم=wound|گولی=tablet|صحت=health
لمبا,لمبی=tall|موٹا,موٹی=fat|پتلا,پتلی=thin|اونچا,اونچی=high|پرانا,پرانی=old|بدصورت=ugly|صاف=clean|گندا,گندی=dirty|گیلا,گیلی=wet|خشک=dry|نرم=soft|سخت=*hard|بھاری=heavy|ہلکا,ہلکی=*light|مہنگا,مہنگی=expensive|سستا,سستی=cheap|سبز=green|خالی=empty|آدھا,آدھی=half|پورا,پوری=whole|ضرور=certainly|اکٹھے=together|خطرہ=danger|خطرناک=dangerous|کھڑا,کھڑی=*stand|سبق=lesson|سوال=question|جواب=answer|تنخواہ=salary|دعا=*dua|عید=eid|سفر=journey|سائیکل=bicycle|ٹکٹ=ticket|بھینس=buffalo|سانپ=snake|مچھر=mosquito|مکھی=*fly|آگ=fire|لڑائی=fight|جنگ=war|امن=peace|ڈر,خوف=fear|امید=*hope|زندگی=life|موت=death|ستارہ=star|نمبر=number|گانا=song|کہانی=story|خبر=news|خط=letter|ای میل=email|انٹرنیٹ=internet|بجلی=electricity|گیس=gas|بل=bill|کرایہ=rent|ویزا=visa|پاسپورٹ=passport|عدالت=court|تھانہ,تھانے=police station|آپریشن=operation|ٹیکہ,انجکشن=injection|کھلونا=toy|گڑیا=doll|گیند=ball|پتنگ=kite|کرکٹ=cricket|فٹ بال=football|ہاکی=hockey|پتا,پتہ=address|طرف=side|نقشہ=map|حصہ=part|سیدھا,سیدھی=straight|یاد=*remember|اسلام=*islam|دیر=late|انسان=person|خاموش,چپ=quiet|تیار=ready|نکاح=wedding"""
URDU_VERBS = """رک=stop|بھاگ,دوڑ=run|سن=listen|پوچھ=ask|بتا=tell|سوچ=think|سمجھ=understand|مان=agree|رکھ=put|لا=bring|توڑ=*break|بیچ=sell|خرید=buy|دھو=wash|پکا=cook|پہن=wear|گر=fall|اٹھ=wake|اٹھا=carry|مار=hit|مر=die|ہنس=laugh|رو=cry|جیت=win|ہار=lose|سیکھ=learn|سکھا=teach|بھول=forget|چلا=drive|بھیج=send|ناچ=dance|گا=sing|تیر=swim|کاٹ=*cut|چھوڑ=*leave|بلا=call|ڈر,گھبرا=fear|بدل=change|دکھا=show|پہنچ=arrive|نکل=leave|نہا=*bath|پکڑ=catch|پھینک=throw|گھوم=stroll|بچا=help|کھا=eat|پی=drink|لکھ=write|پڑھ=read|کھیل=play|سو=sleep|بیٹھ=sit|کھول=open|بنا=make|ڈھونڈ=find|بول=speak|چل=walk|جاگ=wake|کھو=lose|کھل=open|مڑ=turn|مل=meet"""
ROMAN = """main,mai,mein=میں|mujhe,mujhay,mjhe=مجھے|mera=میرا|meri=میری|mere,meray=میرے|hum,ham=ہم|humein,hamein,hamen=ہمیں|hamara,humara=ہمارا|hamari,humari=ہماری|hamare,humare=ہمارے|tum,tm=تم|tumhein,tumhe,tumhen=تمہیں|tumhara=تمہارا|tumhari=تمہاری|tumhare=تمہارے|aap,ap=آپ|woh,wo,us,use,usay=وہ|yeh,ye,is=یہ|apna=اپنا|apni=اپنی|apne=اپنے|kon,kaun=کون|kis=کس|kya,kia=کیا|kab=کب|kaisa=کیسا|kaisi,kesi=کیسی|kaise,kaisay,kese,kesay=کیسے|kahan,kidhar=کہاں|kyun,kyu,kiun=کیوں|kitna=کتنا|kitne,kitnay=کتنے|kitni=کتنی
nahi,nahin,nai=نہیں|mat=مت|aur,or=اور|se,say=سے|par,pe=پر|tak=تک|sath,saath=ساتھ|liye,lye=لیے|qareeb=قریب|pas,paas=پاس|ko=کو|ka=کا|ki=کی|ke,kay=کے|ne=نے|hai,he,h=ہے|hain,hein=ہیں|ho=ہو|hoon,hun,hu=ہوں|tha=تھا|thi=تھی|thay,the=تھے|ga=گا|gi=گی|ge,gay=گے|raha,rha=رہا|rahi,rhi=رہی|rahe,rhe,rahay=رہے
teen=تین|char,chaar=چار|panch,paanch=پانچ|chay,chhe,chhay=چھ|saat=سات|aath,ath=آٹھ|nau=نو|das,dus=دس|bees=بیس|tees=تیس|pachas=پچاس|sau,so=سو|pichle,pichlay=پچھلے|agle,aglay=اگلے|rupay,rupe,rupees,rupaye=روپے|hazar,hazaar=ہزار|baje,bajay=بجے|ghante,ghantay=گھنٹے|saal=سال|mahine,mahinay=مہینے|hafte,haftay=ہفتے|minat=منٹ|kitabein,kitaben,kitabain=کتابیں|bhaion=بھائیوں|behnein,behnen=بہنیں|betay,bete=بیٹے|betian,betiyan=بیٹیاں|bachay,bache=بچے
jao,jaao=جاؤ|jata,jaata=جاتا|jati=جاتی|jate=جاتے|jaunga=جاؤں گا|jaungi=جاؤں گی|jaon,jaoon=جاؤں|jaen,jayen,jaein=جائیں|jaye,jaey=جائے|jaega,jayega=جائے گا|ja=جا|jana=جانا|gaya,gya=گیا|gayi,gai=گئی|gaye=گئے|aao,ao=آؤ|aana,ana=آنا|aata,ata=آتا|aunga=آؤں گا|aya,aaya=آیا|aayi,ayi=آئی|aaye,aye=آئے|dekho=دیکھو|dekha=دیکھا|dekhi=دیکھی|dekhta=دیکھتا|karo,kro=کرو|kar,kr=کر|karna=کرنا|karta,krta=کرتا|karti=کرتی|karte=کرتے|karunga,krunga=کروں گا|karen,karein=کریں|do=دو|dena=دینا|de=دے|diya=دیا|banao=بناؤ|bana=بنا|khelo=کھیلو|khel=کھیل|khelta=کھیلتا|chalo=چلو|chal=چل|bolo=بولو|baat,bat=بات|madad=مدد|kaam,kam=کام|intezar=انتظار|koshish=کوشش|istemal=استعمال|talash=تلاش|maaf,maf=معاف|shuru=شروع|band=بند|nafrat=نفرت|pasand=پسند|pyar,mohabbat=پیار|wada=وعدہ|izzat=عزت|aram,araam=آرام|chahiye,chahye=چاہیے|zaroorat,zarurat,zaroori=ضرورت|khatam,mukammal=ختم
aaj,aj=آج|kal=کل|parson=پرسوں|ab=اب|abhi=ابھی|hamesha=ہمیشہ|subah,subha=صبح|shaam,sham=شام|raat,rat=رات|dopahar=دوپہر|din=دن|juma,jumma=جمعہ|itwar=اتوار|pehle,pehlay=پہلے|phir,dobara=دوبارہ|yahan,idhar=یہاں|wahan,udhar=وہاں|bohat,bahut,bohot,buhat=بہت|shayad=شاید|thora,kam=تھوڑا|acha,achha,theek,thik=اچھا|achi,achhi=اچھی|beemar,bimar=بیمار|khush=خوش|udas=اداس|naraz=ناراض|gussa,ghussa=غصہ|pareshan=پریشان|masroof=مصروف|pyas=پیاس|bhook=بھوک|khoobsurat=خوبصورت|naya=نیا|nayi=نئی|garam=گرم|thanda,thandi=ٹھنڈا|dur,door=دور|mushkil=مشکل|asan,aasan=آسان|ghalat=غلط|sahi,sach=صحیح|jhoot=جھوٹ|sab=سب|kharab=خراب
abbu,abu,walid=ابو|ammi,ami,walida,maa=امی|bhai=بھائی|behan,behen=بہن|beta=بیٹا|beti=بیٹی|dost=دوست|ustad=استاد|larka=لڑکا|larki=لڑکی|aadmi,admi=آدمی|aurat=عورت|log=لوگ|naam,nam=نام|umar,umer=عمر|ghar=گھر|bazar,bazaar=بازار|dukan=دکان|masjid=مسجد|kitab=کتاب|qalam=قلم|chai,chaye=چائے|pani=پانی|khana=کھانا|doodh=دودھ|chawal=چاول|dawa,dawai=دوا|dard=درد|gari,gaari=گاڑی|mausam=موسم|chutti,chhutti=چھٹی|imtihan,imtehan=امتحان|waqt=وقت|paise,paisay,paisa=پیسے|namaz=نماز|allah=اللہ|shadi=شادی|masla=مسئلہ|salam,assalam=سلام|shukriya,shukria,shukriyah=شکریہ|haan,han=ہاں|ji,jee=جی|phone,fone,mobile=فون|khao,khaao=کھاؤ|khata=کھاتا|khati=کھاتی|khaya=کھایا|kha=کھا|piyo,pio=پیو|peena,pina=پینا|peeta,pita=پیتا|peeti,piti=پیتی|pee=پی|sona=سونا|sota=سوتا|soti=سوتی|likho=لکھو|likhna=لکھنا|likhta=لکھتا|likh=لکھ|kholo=کھولو|kholna=کھولنا|bara,bada=بڑا|bari,badi=بڑی|chota,chhota=چھوٹا|choti,chhoti=چھوٹی|behra=بہرا|bakhair,bakher,bukhair,bakhayr=بخیر|parhai,padhai=پڑھائی|kharidari=خریداری|bacha,bachay,bache,bachon,bachcha=بچے|parho,padho=پڑھو|parhna,padhna=پڑھنا|parhta,padhta=پڑھتا|parhti,padhti=پڑھتی|rehta,rahta=رہتا|rehte,rahte=رہتے|lagi,laga,lag=لگی|rehti,rahti=رہتی|chahta,chahata=چاہتا|chahti,chahati=چاہتی|chahte=چاہتے|hawa=ہوا|suno=سنو|sunna=سننا|hua,huwa=ہوا|hui=ہوئی|hota=ہوتا|hoti=ہوتی|hote,hotay=ہوتے|sar=سر|pet,pait=پیٹ|dant,daant=دانت|kan,kaan=کان|liya,lia=لیا|li=لی|lo=لو|le=لے|milte,miltay=ملتے|milna=ملنا|milo=ملو|mila=ملا|mili=ملی|baitho,betho=بیٹھو|baith,beth=بیٹھ|baithna,bethna=بیٹھنا|shukar,shukr=شکر|inshallah,inshaallah=انشاءاللہ|fail=فیل|pass=پاس|mulk=ملک|roz=روز|har=ہر|kabhi=کبھی|bar,baar=بار|martaba=مرتبہ|dafa=دفعہ|sa=سا|si=سی|bas,bus=بس|chala=چلا|chali=چلی|chale,chalay=چلے|imtihaan,imtehaan=امتحان|ahista,aahista=آہستہ|cheeni,chini=چینی|thak=تھک|thaka=تھکا|thaki=تھکی|aa=آ|aati,ati=آتی|aate,ate=آتے|shehar,shahar,sheher,sheher=شہر|neend,nind=نیند|garmi=گرمی|sardi=سردی|hafiz=حافظ|khuda=خدا|samajh,samjho=سمجھ|khareedna,kharidna=خریدنا
apka,aapka=آپ کا|apki,aapki=آپ کی|apke,aapke=آپ کے|apko,aapko=آپ کو|apse,aapse=آپ سے|mujhko=مجھے|mujhse=مجھ سے|tumko=تمہیں|tumse=تم سے|humko=ہمیں|humse=ہم سے|uska=اس کا|uski=اس کی|uske=اس کے|usko,usey=اسے|usse=اس سے|usne=اس نے|iska=اس کا|iski=اس کی|iske=اس کے|isko=اسے|isse=اس سے|unka=ان کا|unki=ان کی|unke=ان کے|unko,unhe,unhen,unhein=انہیں|unse=ان سے|kiska=کس کا|kiski=کس کی|kiske=کس کے|kisko=کسے|kisne=کس نے|kisse=کس سے|sabko=سب کو|sabse=سب سے|maine,mene,meine=میں نے|tumne=تم نے|humne=ہم نے|aapne=آپ نے|tera=تمہارا|teri=تمہاری|tere=تمہارے|tujhe=تمہیں|tu=تم|mujh=مجھ
hy,ha=ہے|hen,hn=ہیں|hon=ہوں|nhi,ni=نہیں|na=نہ|ya=یا|aik,ek=ایک|kaha=کہاں|jahan=جہاں|kyon,kion=کیوں|pata,pta=پتا|agar=اگر|lekin,magar=لیکن|kyunke,kyunki,kiunke,kiunki=کیونکہ|jab=جب|koi=کوئی|kuch,kuchh=کچھ|bhi=بھی|hi=ہی|tu=تم|to,toh=تو|phle,pahle=پہلے|bad,baad=بعد|bht,bhot,boht,bahot=بہت|galat=غلط|fir=پھر|behn,bhen,bahan,bahin=بہن|ladka=لڑکا|ladki=لڑکی|bemar=بیمار|dudh=دودھ|shehr,shahr=شہر|hue,huay=ہوئے|gyarah,gyara=گیارہ|barah=بارہ|terah=تیرہ|chaudah,chodah=چودہ|pandrah,pandra=پندرہ|solah=سولہ|satrah=سترہ|atharah,athara=اٹھارہ|unnees,unees=انیس|ikkees,ikees=اکیس|baees=بائیس|chaubees,chobees=چوبیس|pachees,pachis=پچیس|chalis,chalees=چالیس|sattar=ستر|assi=اسی|nabbay,navvay=نوے|kabhi kabhi=کبھی
raho=رہو|rehna,rahna=رہنا|kahna,kehna=کہنا|kehta,kahta=کہتا|kehti,kahti=کہتی|batao,btao=بتاؤ|batana=بتانا|lao=لاؤ|lana=لانا|laya=لایا|rona=رونا|ro=رو|roko=روکو|ruko=رکو|utho=اٹھو|uthna=اٹھنا|gira=گرا|khol=کھول|soch=سوچ|puch,pooch=پوچھ|bhej=بھیج|chor=چھوڑ|zindabad=زندہ باد|mubarak=مبارک|bukhar=بخار|tabiyat,tabiat,tabyat=طبیعت|sehat=صحت|mehrbani,meherbani,maherbani=مہربانی|yad,yaad=یاد|thake,thakay=تھکے|mil=مل|k=کے|khulega,khulayga=کھلے گا|khulegi=کھلے گی|aoge,aogay,aaoge=آؤ گے|jaoge,jaogay=جاؤ گے|karoge,karogay=کرو گے|khaoge=کھاؤ گے|piyoge=پیو گے|aogi=آؤ گی|jaogi=جاؤ گی|karogi=کرو گی|doge=دو گے|loge=لو گے|tang=تنگ|muro=مڑو|milenge,milengay,milainge=ملیں گے|pila=پیلا|kutta=کتا|kutte,kuttay=کتے|kapra,kapda=کپڑا|bulao=بلاؤ|bulana=بلانا|kho=کھو|hoga=ہوگا|hogi=ہوگی|honge,hongay=ہوں گے|bilkul,bilqul=بالکل|shuda=شدہ|der=دیر|paper,papers=امتحان|aayega,ayega,ayga,aega=آئے گا|aayegi,ayegi=آئے گی|aaunga=آؤں گا|aaungi=آؤں گی|jaenge,jayenge=جائیں گے|aayenge,ayenge=آئیں گے|karega=کرے گا|karegi=کرے گی|karenge=کریں گے|achay,achhay,ache=اچھے|insan=انسان|mana=منع|khamosh=خاموش|chup=چپ|tayyar,tayar,tyar=تیار|mazay,maze=مزے|mazedar,mazaydar=مزیدار|sun=سن|suna=سنا|sunta=سنتا|sunti=سنتی|bol=بول|bolta=بولتا|bolti=بولتی|dar=ڈر|daro=ڈرو|salgirah,saalgirah=سالگرہ|nikah=نکاح|ghari=گھڑی"""


def norm_ur(t):
    t = re.sub(r'[\u064B-\u0652\u0670\u0640\u200c\u200d\u200e\u200f]', '', t)
    for a, b in (('ي', 'ی'), ('ك', 'ک'), ('ى', 'ی'), ('ۃ', 'ہ'), ('ة', 'ہ'), ('أ', 'ا'), ('إ', 'ا')):
        t = t.replace(a, b)
    return t.translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'))


def declined(w):
    """The other forms of an Urdu noun or adjective: 'کمرہ' (room) -> 'کمرے', 'کمروں'."""
    if w[-1] in 'اہ' and len(w) > 2:
        return [w[:-1] + 'ے', w[:-1] + 'وں']
    return [w + 'اں', w + 'وں'] if w[-1] == 'ی' else [w + 'یں', w + 'وں'] if w[-1] not in 'ےوں' else []


def conjugated(stem):
    """The usual forms of an Urdu verb: 'سن' (listen) -> 'سنو', 'سننا', 'سنتا', 'سنا', 'سنیں' ..."""
    ends = 'ؤ یا ئی ئے ئیں ئیے ؤں' if stem[-1] in 'اوی' else 'و ا ی ے یں یے وں'
    return [stem] + [stem + e for e in (ends + ' نا نے نی تا تی تے').split()]


MUST = set(
    'کرنی لینی دینی پینی کھانی پڑھنی لکھنی سیکھنی دیکھنی بنانی خریدنی بتانی'.split()
)  # 'چائے پینی ہے' = must drink
PLAIN = dict(go='jao', come='aao', see='dekho', do='kro')  # the sign of a verb that has several forms


@lru_cache(1)
def verb_stems():
    """'کھول' in 'کھول دو', 'کھو' in 'کھو گیا': the helping verb after it has no sign of its own."""
    return {norm_ur(w) for row in URDU_VERBS.split('|') for w in row.split('=')[0].split(',')}


@lru_cache(1)
def everyday_urdu():
    """Urdu word -> (signs or None, nearest sign?, English word): the words of URDU_EN and URDU_VERBS in all their forms."""
    o = {}
    I = english_index()
    for table, forms in ((URDU_VERBS, conjugated), (URDU_EN, lambda w: [w] + declined(w))):
        for row in table.replace('\n', '|').split('|'):
            a, e = row.split('=')
            word = e.lstrip('*')
            verb = VERBMAP.get(word) if table is URDU_VERBS else None
            if e[0] == '*' or verb and verb[0] == '=' or not verb and word not in I:
                g, near = None, False
            elif verb:
                g, near = tuple(PLAIN.get(s, s) for s in verb.rstrip('~').split()), verb[-1] == '~'
            else:
                g, near = I[word]
            for w in a.split(','):
                for q in forms(w):
                    o.setdefault(norm_ur(q), (g, near, word))
    return o


@lru_cache(1)
def urdu_index():
    o = {}
    for s, e in dictionary().items():
        if 'letter' in s or s in URDU_LETTERS:
            continue
        for w in [UR.get(s, ''), e.get('urdu', '')] + e.get('aliases', []):
            w = norm_ur(clean(w))
            if s == 'not' and w not in ('نہیں', 'نہ'):  # the dictionary also lists green and leaf here
                continue
            if w and re.search(r'[\u0600-\u06ff]', w) and len(w) > 1:
                o.setdefault(w, ((s,), False))
    for s in list(dictionary()):  # plural and oblique forms of the nouns
        x = lex(s)
        if x.cat != 'N' or not x.ur or ' ' in x.ur:
            continue
        w = norm_ur(x.ur)
        F = (
            [w[:-1] + e for e in ('ے', 'وں')]
            if x.g != 'f' and w[-1] in 'اہ' and len(w) > 2
            else (
                [w[:-1] + e for e in ('یاں', 'یوں')]
                if x.g == 'f' and w[-1] == 'ی'
                else (
                    [w + 'یں', w + 'وں']
                    if x.g == 'f' and w[-1] not in 'اےو'
                    else [w + 'وں'] if w[-1] not in 'اےوں' else []  # 'بھائیوں' = brothers
                )
            )
        )
        for q in F:
            o.setdefault(q, ((s,), False))
    for k, (e, u) in COMPOUND.items():
        o[norm_ur(u)] = (k, False)
    for row in UR_W.replace('\n', '|').split('|'):
        a, b = row.split('=')
        c = b.endswith('~')
        for w in a.split(','):
            o[norm_ur(w)] = (tuple(b.rstrip('~').split()), c)
    for w, (g, near, _) in everyday_urdu().items():
        if g:
            o.setdefault(w, (g, near))
    o.pop('سن', None)  # the dictionary means the year, but 'سن' is nearly always 'listen'
    return o


@lru_cache(1)
def roman_index():
    o = {}
    for row in ROMAN.replace('\n', '|').split('|'):
        a, b = row.split('=')
        for w in a.split(','):
            o[w] = b
    return o


def folded(word):
    """Spellings that everybody chooses in another way, the likeliest first: 'mujhay', 'mujhey', 'mujhy' -> 'mujhe'."""
    w = word
    for a, b in (('ee', 'i'), ('oo', 'u'), ('v', 'w'), ('q', 'k'), ('ph', 'f'), ('ei', 'ai'), ('ae', 'ai')):
        w = w.replace(a, b)
    w = re.sub(r'(.)\1', r'\1', w)
    w = re.sub(r'(?<=[^aeiouy])y(?=[aeiou])|iy(?=[aeiou])', 'i', w)
    m = re.fullmatch(r'(.+?)(ay|ey|e|ai|(?<=[^aeiou])y|(?<=[^aeiou]a)h|)', w)
    s, end = m[1], m[2]
    return [s + e for e in {'': [''], 'h': ['', 'h'], 'y': ['e', 'i'], 'ai': ['ai', 'e']}.get(end, ['e', 'ai'])]


# English words that sound like an Urdu word
NOT_URDU = set(
    'more but get such under mean per button motion pair matter wide due rate stuff fill chain tail gap nor pure bigger '
    'gain sub mail badly thin mind odd net bind gram union multi ugly post ball bare manage route gray chop poll menu '
    'user tab valid fly disk byte timer norm bug wait have has had lets pat balloon merge mine wear team between point '
    'points real turn power guess join narrow seat serial login native suite ahead minor grown known appear addition '
    'achieve ease leap meant fold deal support supports setup dual don isn hasn code data dance pizza cake juice soup '
    'burger sofa sir miss mam madam party match game team score win lose fun nice cool fine super best'.split()
)


def is_english(w):
    return (
        w in english_index()
        or w in SKIP
        or w in BE
        or w in SPELLED
        or w in NOT_URDU
        or w in ONES
        or w in TENS
        or w in SCALE
        or w in ('his', 'her', 'their')
        or lemma(w) is not None
    )


@lru_cache(1)
def folded_index():
    o = {}
    for w, u in roman_index().items():
        k = folded(w)[0]
        o[k] = u if o.get(k, u) == u else ''  # '': two different words, nobody can tell
    return o


def roman_word(w):
    """The Urdu of a frequent Roman Urdu word in any of its spellings, or None."""
    if w in roman_index():
        return roman_index()[w]
    if w in NAMES or w in MORE_NAMES or w in MY_NAMES or is_english(w):
        return None
    return next((folded_index()[k] for k in folded(w) if folded_index().get(k)), None)


UR2LAT = {
    'ا': 'a',
    'آ': 'a',
    'ب': 'b',
    'پ': 'p',
    'ت': 't',
    'ٹ': 't',
    'ث': 's',
    'ج': 'j',
    'چ': 'c',
    'ح': 'h',
    'خ': 'k',
    'د': 'd',
    'ڈ': 'd',
    'ذ': 'z',
    'ر': 'r',
    'ڑ': 'r',
    'ز': 'z',
    'ژ': 'z',
    'س': 's',
    'ش': 's',
    'ص': 's',
    'ض': 'z',
    'ط': 't',
    'ظ': 'z',
    'ع': 'a',
    'غ': 'g',
    'ف': 'f',
    'ق': 'q',
    'ک': 'k',
    'گ': 'g',
    'ل': 'l',
    'م': 'm',
    'ن': 'n',
    'ں': 'n',
    'و': 'w',
    'ہ': 'h',
    'ھ': 'h',
    'ء': '',
    'ی': 'y',
    'ے': 'e',
    'ئ': 'y',
    'ؤ': 'o',
}


DOUBLE = {'چ': 'ch', 'ش': 'sh', 'خ': 'kh', 'غ': 'gh'}


PAIRS = [('chh', 'C'), ('ch', 'C'), ('sh', 'S'), ('kh', 'X'), ('gh', 'g'), ('ph', 'f'), ('th', 'T'), ('dh', 'D')]
PAIRS += [('bh', 'B'), ('jh', 'J'), ('rh', 'R'), ('q', 'k'), ('v', 'w'), ('x', 'ks')]
BREATHED = {'t': 'T', 'd': 'D', 'b': 'B', 'j': 'J', 'r': 'R', 'k': 'X', 'g': 'g', 'c': 'C', 'p': 'f'}


def sound(word):
    """The consonants of a word, so that every way to write it in English letters gives the same: darwaza, derwaza, darvaza."""
    if re.search(r'[\u0600-\u06ff]', word):
        o = ''
        for c in word:
            if c == 'ھ' and o:
                o = o[:-1] + BREATHED.get(o[-1], o[-1])
            else:
                o += {'چ': 'C', 'ش': 'S', 'خ': 'X', 'غ': 'g', 'ق': 'k', 'ع': 'a', 'ح': 'h'}.get(c, UR2LAT.get(c, ''))
    else:
        o = word
        for a, b in PAIRS:
            o = o.replace(a, b)
        o = re.sub(r'(.)\1', r'\1', o)
    return re.sub('[aeiou]', 'a', o[:1]) + re.sub(r'[aeiouhwy]', '', o[1:])


@lru_cache(1)
def sounds():
    o = {}
    for w in {q for p in [*urdu_index(), *everyday_urdu()] for q in p.split()}:
        if len(w) > 1:
            o.setdefault(sound(w), []).append(w)
    return o


def from_roman(word):
    """A word in Roman Urdu -> the Urdu word. Unknown words, such as names, come back unchanged."""
    if roman_word(word):
        return roman_word(word)
    if len(word) < 3 or word in NAMES or word in MORE_NAMES or word in MY_NAMES or is_english(word):
        return word
    return by_sound(word)


@lru_cache(1)
def urdu_letters():
    """How each Urdu letter is written in Roman Urdu, as part of a search pattern."""
    o = {
        'ا': '(?:aa?|u)',
        'آ': 'aa?',
        'و': '(?:oo?|u|w|v|au|ou)',
        'ی': '(?:ee?|ii?|y|ai|ei|iy)',
        'ے': '(?:e|ay|ai|ey|y)',
    }
    o.update({'ئ': '[yie]?', 'ء': '', 'ؤ': 'o', 'ع': '[aei]?', 'ہ': 'h?', 'ح': 'h', 'ھ': 'h', 'ں': 'n?', 'ن': 'nn?'})
    for u, r in zip(
        'بپتٹطثسصجچخدڈذزضظژرڑشغفقکگلم',
        'b p t t t s s s j ch kh d d z z z z z r [rd] sh gh? (?:f|ph) [qk] [kc] g l m'.split(),
    ):
        o[u] = f'(?:{r}){{1,2}}'
    return o


def fits(word, urdu):
    """Can a Roman word be this Urdu word? Urdu leaves out short vowels, so 'billi' and 'bili' are both 'بلی'."""
    long = 'اآویےئؤ'
    p = ''.join(
        urdu_letters().get(c, c)
        + ('' if c in long or urdu[i + 1 : i + 2] and urdu[i + 1] in long + 'ھ' else '[aeiou]?')
        for i, c in enumerate(urdu)
    )
    return re.fullmatch(p, word) is not None


@lru_cache(1000)
def by_sound(word):
    end = re.sub('(ee|y|ii)$', 'i', re.sub('(ay|ey)$', 'e', re.sub('ah$', 'a', word)))[-1]
    same_end = lambda u: {'ا': 'a', 'ہ': 'a', 'ی': 'i', 'ے': 'e', 'و': 'o', 'ؤ': 'o'}.get(u[-1], '') == (
        end if end in 'aieo' else ''
    )
    plain = lambda t: re.sub(r'(.)\1', r'\1', t.translate(str.maketrans('eou', 'iww')))
    like = lambda u: SequenceMatcher(None, plain(word), plain(in_letters(u))).ratio()
    words = sorted(u for u in sounds().get(sound(word), []) if same_end(u))
    best = max(words, key=lambda u: (fits(word, u), like(u)), default=None)
    return best if best and (fits(word, best) or like(best) >= 0.78) else word


@lru_cache(1)
def latin_index():
    """Urdu spelling -> English letters, for names and for everyday words that have no sign."""
    o = {}
    for w, u in NAMES.items():
        o.setdefault(norm_ur(u), w)
    for w, x in SPELLED.items():
        for u in x.adj[1:] if x.cat == 'ADJ' else [x.ur.removesuffix(' کو')]:
            o.setdefault(norm_ur(u), w)
    o.update({'ہرا': 'green', 'ہری': 'green', 'ہرے': 'green', 'پیٹ': 'stomach', 'گلا': 'throat', 'گلے': 'throat'})
    o.update(
        {
            'سن': 'listen',
            'سنو': 'listen',
            'سنیں': 'listen',
            'سننا': 'listen',
            'باہر': 'outside',
            'پیٹھ': 'back',
            'کندھے': 'shoulder',
        }
    )
    o.update({'سینے': 'chest', 'کمر': 'back', 'گردن': 'neck', 'ٹانگ': 'leg', 'بازو': 'arm', 'انگلی': 'finger'})
    for w, u in MORE_NAMES.items():
        o.setdefault(norm_ur(u), w)
    for u, (g, _, w) in everyday_urdu().items():
        if not g:
            o.setdefault(u, w)
    o['اشاروں کی زبان'] = 'psl'
    o.pop('شادی شدہ', None)  # has the sign 'wedding'
    return o


def latin(word):
    """An unknown Urdu word, usually a name, in English letters: 'رشید' -> 'rashid'. Urdu does not write short vowels."""
    mine = next((w for w, u in MY_NAMES.items() if norm_ur(u) == word), None)
    if mine or word in latin_index():
        return mine or latin_index()[word]
    return in_letters(word)


def in_letters(word):
    o = []
    for i, c in enumerate(word):
        first, last = i == 0, i == len(word) - 1
        vowel = lambda k: 0 <= k < len(word) and word[k] in 'اآعویے'
        if c == 'ی':
            s = 'y' if first or vowel(i + 1) and not last else 'i'
        elif c == 'و':
            s = 'w' if first or vowel(i + 1) else 'o'
        elif c == 'ہ' and last and not vowel(i - 1) and len(word) > 2:
            s = 'a'
        else:
            s = DOUBLE.get(c, UR2LAT.get(c, ''))
        if c == 'ھ':  # a breathed consonant: 'بھ' = bh
            s = 'h'
        elif s and o and s[0] not in 'aeiou' and o[-1][-1] not in 'aeiou' and (len(o) == 1 or last):
            o.append('a')
        if s:
            o.append(s)
    return re.sub(r'(.)\1\1+', r'\1\1', ''.join(o))


URDU_ORDER = ORDER | {'forgive', 'search'}
TONGUE = {'urdu', 'english(language)', 'conversation'}


def me_or_in(W, i, T):
    """'میں' means 'I' and 'in'. Is it 'I' in the middle of a sentence: 'at five o'clock I am going to school'?"""
    before = W[i - 1]
    if before in ('بجے', 'کو', 'اور') or T[-1]['cat'] in ('TIME', 'AND', 'WH', 'ADV', 'GEST'):
        return True
    I_do = W[-1] == 'ہوں' or len(W) > 1 and W[-1] in ('گا', 'گی') and W[-2].endswith(('وں', 'ؤں'))
    period = before in ('سال', 'مہینے', 'ماہ', 'ہفتے', 'دن') or before.isdigit()
    return I_do and W.count('میں') == 1 and period


def idioms(T, W, style):
    """Urdu says some things in another way than PSL: 'علی کے پاس گاڑی ہے' (near Ali is a car) = Ali has a car."""
    is_verb = (
        lambda t: t['cat'] == 'V' or t['signs'][0][0] == '<' or any(x in LV and not lex(x).state for x in t['signs'])
    )
    past = {'نے', 'تھا', 'تھی', 'تھے', 'تھیں', 'گیا', 'گئی', 'گئے', 'آیا', 'آئی', 'آگیا', 'آگئی'} & set(W)
    if past and not {'گا', 'گی', 'گے'} & set(W):
        for i, t in enumerate(T):
            if t['text'] == 'کل':  # 'کل' is yesterday and tomorrow
                T[i] = tok(['day', 'before'], 'کل', False, 'TIME')
    for i, t in enumerate(T[:-1]):
        if i + 1 >= len(T):
            break
        nx = T[i + 1]
        if (
            t['signs'] == ['accounting', 'what']
            and nx['cat'] == 'ADJ'
            and (i + 2 == len(T) or T[i + 2]['cat'] != 'N')
        ):
            T[i : i + 2] = [nx, t]  # 'کتنا دور': far how much
        counts = [x['signs'][0] for x in T[i : i + 4]]
        if counts[0] in ('day', 'week', 'month', 'year') and counts[1:2] + counts[3:] == ['in', 'time']:
            T[i : i + 4] = [T[i + 2], T[i + 3], t]  # 'دن میں پانچ مرتبہ' = five times a day
    o = []
    for i, t in enumerate(T):
        g, nx, last = t['signs'], T[i + 1] if i + 1 < len(T) else None, o[-1]['signs'][-1] if o else ''
        stem = bool(o) and o[-1]['text'] in verb_stems()
        doing = stem or bool(o) and o[-1]['cat'] == 'V'
        if g == ['give'] and doing and last != 'give' or t['text'] in ('لو', 'لیں') and doing:  # 'بند کر دو' = close
            continue
        if t['text'] in ('لیا', 'لی') and not doing:  # 'میں نے کتاب لی' = I took a book, 'کھا لیا' = have eaten
            t = tok(['snatch'], t['text'], True, 'V')
        if t['text'] in ('ملا', 'ملی', 'ملے') and last == 'from':  # 'میں اس سے ملا' = I met him
            t = tok(['meeting(noun)'], t['text'], False, 'N')
        was = o and (
            o[-1]['cat'] != 'ADJ' or o[-1]['text'][-1] == 'ا'
        )  # 'اچھا ہوا' = was good, 'ٹھنڈی ہوا' = cold air
        if t['text'] == 'ہوا' and was and W[-1] in ('ہوا', 'ہے', 'تھا'):
            continue
        if t['text'] in ('گیا', 'گئی', 'گئے') and stem:  # 'کھو گیا' = is lost: nobody went away
            continue
        if (
            t['signs'] == ['and']
            and nx
            and nx['cat'] == 'N'
            and (not o or o[-1]['text'] in ('مجھے', 'ہمیں', 'تمہیں'))
        ):
            t = tok(['again'], t['text'], True, 'ADV')  # 'مجھے اور چائے چاہیے' = more tea
        if g == ['book', 'focus'] and last in ('book', 'newspaper'):  # 'کتاب پڑھ رہا ہے': reads a book
            t = tok(['dekho'], t['text'], False, 'V')
        if last == 'ache' and g[0] in ('kro', 'does(krta)', 'krty(do)'):  # 'سر درد کر رہا ہے'
            continue
        if t['text'] == 'جی' and o:  # 'دادا جی': polite, not 'yes'
            continue
        if last in ('anger', 'shame', 'happiness') and g[0] in ('aao', 'aai(came)', 'aaia(came)'):  # 'غصہ آ رہا ہے'
            continue
        if t['text'] == 'کس' and nx:
            if nx['cat'] == 'N':  # 'کس جماعت میں': in which class
                t = tok(['what'], t['text'], False, 'DET')
            elif nx['cat'] in ('GEN', 'POST'):  # 'کس کی کتاب': whose book, 'کس کے ساتھ': with whom
                with_whom = nx['cat'] == 'POST' or i + 2 < len(T) and T[i + 2]['cat'] == 'POST'
                t = tok(['whom'] if with_whom else ['whom', 'ka'], t['text'], False, 'DET')
        if t['text'][:5] in ('کون س', 'کونسی', 'کونسا', 'کونسے'):
            t = tok(['what'], t['text'], False, 'DET')
        if g[0] in ('of(ky)', 'of(ki)', 'ka') and o and o[-1]['cat'] == 'DET':
            continue
        if g == ['in'] and nx and nx['signs'][0] in ('pass(succeed)', 'fail', 'ache'):  # 'امتحان میں پاس ہو گیا'
            continue
        if style == 'natural' and t['text'] == 'ایک' and o and o[-1]['cat'] in ('PRO', 'N') and T[-1]['cat'] == 'AUX':
            a = [z['cat'] for z in T[i + 1 : -1]]
            if 'N' in a and set(a) <= {
                'ADJ',
                'N',
            }:  # 'لاہور ایک شہر ہے': a city, nobody counts. 'اللہ ایک ہے' = is one
                continue
        if g == ['has(chuka)'] and 'ہو' in t['text'] and (last not in LV or lex(last).state):  # 'became ill' = is ill
            continue
        if t['text'] == 'چاہیے' and o and o[-1]['text'].endswith('نا') and is_verb(o[-1]):  # 'جانا چاہیے' = should go
            t = tok(['necessary'], t['text'], False, 'ADJ')
        if (
            g == ['aao']
            and re.fullmatch('آت[ایے]', t['text'])
            and any(z['signs'][0] in TONGUE or z.get('spell') for z in o)
        ):
            to_whom = {'مجھے', 'تمہیں', 'ہمیں', 'اسے', 'انہیں'} & {z['text'] for z in T[:2]}
            if to_whom or any(z['signs'] == ['to'] for z in o):
                t = tok(['information'], t['text'], False, 'N')  # 'مجھے اردو آتی ہے' = I know Urdu
        o.append(t)
    T = o
    near = next(
        (i for i, t in enumerate(T) if t['text'] == 'پاس' and i > 1 and T[i - 1]['signs'] == ['of(ky)']), None
    )
    if near and T[-1]['cat'] in ('AUX', 'NEG') and not any(is_verb(t) for t in T):
        owned = T[near + 1 :]
        thing = next((t for t in owned if t['cat'] == 'N'), None)
        if thing and lex(thing['signs'][0]).place and not any(t['cat'] == 'NUM' for t in owned):
            owned = [tok(['1'], 'ایک', False, 'NUM')] + owned  # 'والد کے پاس دکان ہے': he has it, he is not in it
        T = T[: near - 1] + owned
        T[-1]['keep'] = True
    if style == 'natural' and any(t['signs'] == ['give'] for t in T):
        for i, t in enumerate(T[1:], 1):  # 'بچوں کو کتاب دو': who gets it
            t['keep'] = t['signs'] == ['to'] and T[i - 1]['cat'] != 'PRO' and any(z['cat'] == 'N' for z in T[i + 1 :])
    ask = W[-1] in ('کرو', 'کریں', 'کیجیے', 'کیجیئے') and not any(t['cat'] == 'PRO' for t in T)
    if ask and len(T) > 1 and T[-1]['signs'] in (['kro'], ['krein']) and T[-2]['signs'][-1] in URDU_ORDER | {'not'}:
        mine = any(t['cat'] == 'POSS' and t['signs'][0] in ('mera', 'meri', 'mery') for t in T[:2]) and len(T) == 3
        T[-1]['keep'] = not mine  # 'میری مدد کرو' is clear without it
    return T


def clause_urdu(W, style):
    I = urdu_index()
    T = []
    i = 0
    have = False
    while i < len(W):
        if i + 1 < len(W) and W[i + 1] == 'پاس' and W[i] in ('میرے', 'ہمارے', 'تمہارے', 'آپکے'):
            T.append(tok([{'میرے': 'mera', 'ہمارے': 'hmara'}.get(W[i], 'tmhara')], W[i] + ' پاس', False, 'POSS'))
            have = True
            i += 2
            continue
        n = next((n for n in (3, 2) if len(W) >= i + n and ' '.join(W[i : i + n]) in latin_index()), 0)
        if n:  # 'پی ایس ایل', 'ماہ نور'
            T.append(spell(latin(' '.join(W[i : i + n]))))
            T[-1]['text'] = ' '.join(W[i : i + n])
            i += n
            continue
        named = T and T[-1]['signs'] == ['name'] and (i + 1 == len(W) or W[i + 1] in ('ہے', 'تھا'))
        if named and W[i] in latin_index():  # 'نام عمر ہے': a name, although عمر also means age
            T.append(spell(latin(W[i])))
            T[-1]['text'] = W[i]
            i += 1
            continue
        for n in (5, 4, 3, 2, 1):
            p = ' '.join(W[i : i + n])
            if len(W[i : i + n]) == n and p in I:
                g, c = I[p]
                s0 = g[0]
                must = (
                    (n == 1 or p == 'کے پاس جانا')
                    and (p.endswith('نا') or p in MUST)
                    and lex(s0).cat in ('V', 'N')
                    and i + n < len(W)
                    and W[i + n] in ('ہے', 'تھا', 'ہوگا')
                    if s0[0] != '<'
                    else False
                )
                if p == 'میں' and T and not me_or_in(W, i, T):
                    g = ('in',)
                    s0 = 'in'
                if s0 == '<skip>':
                    i += n
                    break
                x = lex(s0) if s0[0] != '<' else None
                cat = GCAT.get(s0, 'GEST') if x is None else x.cat
                T.append(tok(g, p, c, cat))
                i += n
                if must:
                    T.append(tok(['necessary'], W[i], False, 'ADJ'))
                break
        else:
            w = W[i]
            if w.isdigit():
                T.append(tok(number(w), w, False, 'NUM'))
            elif re.fullmatch(r'[a-zA-Z]+', w):
                e = english_index().get(w.lower()) if w.lower() != 'psl' else None
                v = VERBMAP.get((lemma(w.lower()) or [''])[0], '=')
                if not e and v[0] != '=':  # 'call karo'
                    e = tuple(PLAIN.get(s, s) for s in v.rstrip('~').split()), v[-1] == '~'
                T.append(tok(e[0], w, e[1], 'N') if e else spell(w))
            else:
                t = spell(latin(w))
                t['text'] = w
                if t['signs']:
                    T.append(t)
            i += 1
    if not T:
        return [], False
    T = idioms(T, W, style)
    k = 0
    while k + 1 < len(T):  # 'دو سال پہلے': one time phrase
        if T[k + 1]['signs'] == ['before'] and T[k]['signs'][0] in (
            'day',
            'week',
            'month',
            'year',
            'hour',
            'minute(unit-of-time)',
        ):
            a = k - 1 if k and T[k - 1]['cat'] == 'NUM' else k
            n = T[a]['signs'] if a < k else ['1']
            T[a : k + 2] = [
                tok(n + T[k]['signs'] + ['before'], ' '.join(t['text'] for t in T[a : k + 2]), False, 'TIME')
            ]
            k = a
        k += 1
    if (
        len(T) >= 3
        and T[0]['cat'] == 'POSS'
        and T[-1]['signs'] in (['is'], ['am'], ['are'])
        and all(t['cat'] in ('NUM', 'ADJ') for t in T[1:-2])
        and T[1]['cat'] == 'NUM'
    ):
        have = True
    rest = [t for t in T[1:] if t['cat'] != 'AUX' and t['signs'][0] not in ASP]
    acts = {
        ('kro',),
        ('krty(do)',),
        ('does(krta)',),
        ('does(krti)',),
        ('<eat>',),
        ('<drink>',),
        ('make',),
        ('conversation',),
        ('trouble',),
    }
    yn = (
        T[0]['signs'] == ['what'] and len(T) > 1 and rest and not (len(rest) == 1 and tuple(rest[0]['signs']) in acts)
    )
    if yn and style == 'natural':
        T = T[1:]
    # 'کے ساتھ' = with, 'کی مدد' = help ...: genitives are helper words
    verb = [t for t in T if t['cat'] in ('V',)]
    drop = set()
    if style == 'natural':
        drop = {'is', 'am', 'are', 'ny', 'to', 'ka', 'of(ki)', 'of(ky)'} | set(ASP)
        if any(x in LV or x in ('work', 'desire') for t in T for x in t['signs']):
            drop |= {'kro', 'krein', 'krty(do)', 'does(krta)', 'does(krti)'}
    for i, t in enumerate(T[1:-1], 1):  # 'اللہ کی کتاب': without 'of' it could be read as 'Allah is a book'
        a, b = T[i - 1], T[i + 1]
        x = lex(b['signs'][0]) if b['signs'][0][0] != '<' else None
        whose = t['cat'] == 'GEN' and a['cat'] == b['cat'] == 'N' and not b['close']
        if whose and x and not (x.lv or x.kin or x.sign in ('name', 'age')):
            t['keep'] = True
    dropped = lambda t: len(t['signs']) == 1 and t['signs'][0] in drop and not t.get('keep')
    keep = [t for t in T if not dropped(t) or have and t is T[-1]] or T
    time = [t for t in keep if t['cat'] == 'TIME']
    asks = lambda t: t['cat'] == 'WH' or t['signs'] in (['place', 'what'], ['purpose', 'what'])
    wh = [t for t in keep if asks(t) and not (yn and t is T[0])]
    neg = [t for t in keep if t['cat'] == 'NEG']
    G = [t for t in keep if t['cat'] == 'GEST']
    hd = [T[0]] if yn and style == 'full' else []
    mid = [t for t in keep if t not in time and t not in wh and t not in neg and t not in G and t not in hd]
    return hd + G + time + mid + neg + wh, yn or bool(wh)


SALAM = r'\b(?:[ai]s+al+a+m|sala+m)u?[ -]*(?:o|u|wa)?[ -]*al+a?i?k[uo]m\b|\bwa?[ -]?ala?i?k[uo]m(?:[ -]*(?:u|o)?s*[ -]*(?:as+|s)ala+m)?\b'
ROMAN_PHRASES = [
    (r'\bbus stop\b', 'بس اسٹاپ'),
    (r'\bpost office\b', 'ڈاک خانہ'),
    (r'\brailway station\b', 'ریلوے اسٹیشن'),
    (r'\btal[ie]b[ -]*(?:[ei][ -])?ilm\b', 'طالب علم'),
    (r'\bne kaha\b', 'نے کہا'),
    (r'\bhazrat abu ?bak[ae]?r\b', 'حضرت ابو بکر'),
    (r'\bpila (?=do\b|dein|den\b|dijiye)', 'پلا '),
    (r'\bsign language\b|\bi+sha+r[ao]+n? k[iey]+ z[ua]b+a+n\b', 'psl'),
    (r'\bzara (?=ruk|sun|idhar|yahan|dekh|bol|ahist|jald)', ''),
]


def detect(text):
    if re.search(r'[\u0600-\u06ff]', text):
        return 'ur'
    W = re.findall(r"[a-z']+", text.lower())
    R = roman_index()
    E = english_index()
    only = sum(
        (w in R or bool(roman_word(w)))
        and w not in NAMES
        and not (
            w in E
            or w in SKIP
            or w in BE
            or w in ('do', 'the', 'to', 'he', 'us', 'or', 'use', 'is', 'kam', 'band', 'abu', 'log', 'door')
        )
        for w in W
    )
    en = sum(is_english(w) and w not in R for w in W)
    if not only and not en:  # 'namak do' = give salt
        only = sum(len(w) > 2 and w not in R and w != from_roman(w) and fits(w, from_roman(w)) for w in W)
    return 'roman' if only and only >= en else 'en'


def to_signs(text, style='natural', lang=None):
    """-> dict(tokens=[{signs,text,close,spell}], question, language, unknown, close)"""
    text = re.sub(SALAM, 'salam', (text or '').strip()[:600], flags=re.I)
    lang = lang or detect(text)
    S = set(dictionary())
    out = []
    question = False
    negative = False
    if lang in ('ur', 'roman'):
        t = text
        if lang == 'roman':
            for a, b in ROMAN_PHRASES:
                text = re.sub(a, b, text, flags=re.I)
            t = ' '.join(
                from_roman(w) if re.fullmatch(r'[a-z]+', w) else w
                for w in re.findall(r'[a-z]+|\d+|[\u0600-\u06ff]+|[^\sa-z\d]', text.lower())
            )
        t = norm_ur(t)
        for part in re.split(r'[۔.!؟?،,\n]+', t):
            W = digits_ur(
                [
                    'چاہیے' if w in ('چاہئیں', 'چاہیں', 'چاہئے', 'چاہیئے', 'چاہییں') else w
                    for w in re.findall(r'[\u0600-\u06ff]+|[a-zA-Z]+|\d+', part)
                ]
            )
            done = {'ہے', 'ہیں', 'ہوں', 'ہو', 'تھا', 'تھی', 'تھے', 'گا', 'گی', 'گے'}
            joins = [i for i, w in enumerate(W) if i and w == 'اور' and W[i - 1] in done and done & set(W[i:])]
            joins += [i for i, w in enumerate(W) if i and w in ('لیکن', 'مگر', 'کیونکہ')]
            joins.sort()
            for a, b in zip([0] + [i + 1 for i in joins], joins + [len(W)]):  # '... ہیں اور ... ہیں': two sentences
                if W[a:b]:
                    c, q = clause_urdu(W[a:b], style)
                    question |= q
                    out += c
    else:
        T = tag_english(digits_en(simpler(text.replace('’', "'"))))
        cl = [[]]
        for i, t in enumerate(T):
            if t['cat'] == 'END':
                cl.append([])
                continue
            if t['cat'] == 'COMMA':
                if (
                    any(z['cat'] in ('V', 'BE', 'HAVE') for z in cl[-1])
                    or cl[-1]
                    and all(z['cat'] in ('GEST', 'PHR') for z in cl[-1])
                ):
                    cl.append([])
                continue
            if (
                t['cat'] == 'AND'
                and any(z['cat'] in ('V', 'BE') for z in cl[-1])
                and any(z['cat'] in ('V', 'BE') for z in T[i + 1 :])
                and any(z['cat'] in ('PRO', 'POSS') for z in T[i + 1 : i + 3])
            ):
                cl.append([])
                continue
            cl[-1].append(t)
        for c in cl:
            c = [z for z in c if z['cat'] not in ('END', 'COMMA')]
            if c:
                o, q = clause_english(c, style)
                question |= q
                out += o
    if '?' in text or '؟' in text:
        question = True
    P = []
    for t in out:
        g = [x for x in t['signs'] if x in S or x in ('0', '2', '3') or x[0] == '<' or x in PHRASE]
        if not g and t.get('text'):
            t = spell(t['text'])
            g = [x for x in t['signs'] if x in S]
        # 'drink a drink': show the sign once
        if g and P and g == P[-1]['signs'] and not t.get('spell') and g[0] not in NUM:
            continue
        if g:
            P.append(
                dict(
                    signs=g,
                    text='I' if t.get('text') == 'i' else t.get('text', ''),
                    close=bool(t.get('close')),
                    spell=bool(t.get('spell')),
                )
            )
    F = [x for t in P for x in t['signs']]
    negative = 'not' in F
    wh = any(x in WHW for x in F)
    return dict(
        tokens=P,
        signs=F,
        question=('wh' if wh else 'yesno') if question else None,
        negative=negative,
        language=lang,
        spelled=[t['text'] for t in P if t['spell']],
        gestures=[t['text'] for t in P if t['signs'][0][0] == '<' and t['signs'][0] != '<please>'],
        close=[t['text'] for t in P if t['close']],
    )
