"""Grammar information for every sign: part of speech, English and Urdu forms, gender, inflection.

The dictionary (data/dictionary.json) supplies the words; the tables below add what a sentence needs.
"""

import json, re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Lex:
    sign: str
    cat: str
    en: str = ''
    ur: str = ''
    f: dict = field(default_factory=dict)

    def __getattr__(self, k):
        if k.startswith('__'):
            raise AttributeError(k)
        return self.f.get(k)


W = lambda s: s.split()
# ---- pronouns: person, number, English subject/object/possessive, Urdu subject/oblique/dative/possessive stem
PRON = {
    'i(me)': (1, 's', 'I', 'me', 'my', 'میں', 'مجھ', 'مجھے', 'میر'),
    'me': (1, 's', 'I', 'me', 'my', 'میں', 'مجھ', 'مجھے', 'میر'),
    'we': (1, 'p', 'we', 'us', 'our', 'ہم', 'ہم', 'ہمیں', 'ہمار'),
    'us(we)': (1, 'p', 'we', 'us', 'our', 'ہم', 'ہم', 'ہمیں', 'ہمار'),
    'tm': (2, 's', 'you', 'you', 'your', 'تم', 'تم', 'تمہیں', 'تمہار'),
    'tmhein': (2, 's', 'you', 'you', 'your', 'تم', 'تم', 'تمہیں', 'تمہار'),
    'aap': (2, 'p', 'you', 'you', 'your', 'آپ', 'آپ', 'آپ کو', 'آپ ک'),
    'that': (3, 's', 'he', 'him', 'his', 'وہ', 'اس', 'اسے', 'اس ک'),
    'it': (3, 's', 'this', 'this', 'its', 'یہ', 'اس', 'اسے', 'اس ک'),
}
POSS = {
    'mera': 'i(me)',
    'meri': 'i(me)',
    'mery': 'i(me)',
    'hmara': 'we',
    'hmari': 'we',
    'hmary': 'we',
    'tmhara': 'tm',
    'tmhari': 'tm',
    'tmhary': 'tm',
}
OWN = W('apna(zati) apni apny')
GEN = {'ka': 'm', 'of(ki)': 'f', 'of(ky)': 'p'}
# ---- postpositions
POST = {
    'in': ('in', 'میں'),
    'at': ('at', 'پر'),
    'from': ('from', 'سے'),
    'to': ('to', 'کو'),
    'with': ('with', 'ساتھ'),
    'until': ('until', 'تک'),
    'liy(for)': ('for', 'لیے'),
    'near': ('near', 'قریب'),
}
AUX = {
    'is': 'pres',
    'am': 'pres',
    'are': 'pres',
    'tha': 'past',
    'thi': 'past',
    'thy': 'past',
    'ga(will)': 'fut',
    'gi': 'fut',
    'gy': 'fut',
}
AUXF = {'thi': 'f', 'gi': 'f'}
ASP = {
    'rha(-ing-auxiliary-verb)': 'm',
    'rhi(-ing-auxiliary-verb)': 'f',
    'rhy(-ing-auxiliary-verb)': 'p',
    'rho(-ing-auxiliary-verb)': 'p',
    'rhin(-ing-auxiliary-verb)': 'f',
}
PERF = {'has(chuka)': 'm', 'has(chuki)': 'f', 'chuky(have)': 'p'}
WHW = {
    'what': ('what', 'کیا'),
    'when': ('when', 'کب'),
    'who': ('who', 'کون'),
    'whom': ('whom', 'کس'),
    'kesa': ('how', 'کیسا'),
    'kesi': ('how', 'کیسی'),
    'kesy': ('how', 'کیسے'),
}
# ---- verbs: English (base, -s, past, participle, -ing), Urdu stem, perfective m/f/p, transitive, kind
VERBS = {
    'go': (('go', 'goes', 'went', 'gone', 'going'), 'جا', ('گیا', 'گئی', 'گئے'), False, 'motion'),
    'come': (('come', 'comes', 'came', 'come', 'coming'), 'آ', ('آیا', 'آئی', 'آئے'), False, 'motion'),
    'see': (('see', 'sees', 'saw', 'seen', 'seeing'), 'دیکھ', ('دیکھا', 'دیکھی', 'دیکھے'), True, 'obj'),
    'do': (('do', 'does', 'did', 'done', 'doing'), 'کر', ('کیا', 'کی', 'کیے'), True, 'obj'),
    'play': (('play', 'plays', 'played', 'played', 'playing'), 'کھیل', ('کھیلا', 'کھیلی', 'کھیلے'), True, 'obj'),
    'give': (('give', 'gives', 'gave', 'given', 'giving'), 'دے', ('دیا', 'دی', 'دیے'), True, 'obj'),
    'make': (('make', 'makes', 'made', 'made', 'making'), 'بنا', ('بنایا', 'بنائی', 'بنائے'), True, 'obj'),
    'find': (
        ('look for', 'looks for', 'looked for', 'looked for', 'looking for'),
        'ڈھونڈ',
        ('ڈھونڈا', 'ڈھونڈی', 'ڈھونڈے'),
        True,
        'obj',
    ),
    'walk': (('walk', 'walks', 'walked', 'walked', 'walking'), 'چل', ('چلا', 'چلی', 'چلے'), False, 'motion'),
    'wake': (
        ('wake up', 'wakes up', 'woke up', 'woken up', 'waking up'),
        'جاگ',
        ('جاگا', 'جاگی', 'جاگے'),
        False,
        'none',
    ),
    'snatch': (
        ('snatch', 'snatches', 'snatched', 'snatched', 'snatching'),
        'چھین',
        ('چھینا', 'چھینی', 'چھینے'),
        True,
        'obj',
    ),
    'beg': (
        ('ask for', 'asks for', 'asked for', 'asked for', 'asking for'),
        'مانگ',
        ('مانگا', 'مانگی', 'مانگے'),
        True,
        'obj',
    ),
    'know': (('know', 'knows', 'knew', 'known', 'knowing'), 'جان', ('جانا', 'جانی', 'جانے'), True, 'obj'),
    'live': (('live', 'lives', 'lived', 'lived', 'living'), 'رہ', ('رہا', 'رہی', 'رہے'), False, 'none'),
    'be': (('be', 'is', 'was', 'been', 'being'), 'ہو', ('ہوا', 'ہوئی', 'ہوئے'), False, 'none'),
}
VSIGN = {
    'jao': ('go', 'imp'),
    'jaun': ('go', 'sub1'),
    'jaein': ('go', 'subp'),
    'jaey': ('go', 'sub3'),
    'gia': ('go', 'perf', 'm'),
    'gei': ('go', 'perf', 'f'),
    'gey': ('go', 'perf', 'p'),
    'aao': ('come', 'imp'),
    'aaun': ('come', 'sub1'),
    'aaein': ('come', 'subp'),
    'aaey': ('come', 'perf', 'p'),
    'aaia(came)': ('come', 'perf', 'm'),
    'aaei(came)': ('come', 'perf', 'f'),
    'dekho': ('see', 'imp'),
    'dekhun': ('see', 'sub1'),
    'dekhein': ('see', 'subp'),
    'dekhy': ('see', 'sub3'),
    'dikha': ('see', 'perf', 'm'),
    'dekhi': ('see', 'perf', 'f'),
    'kro': ('do', 'imp'),
    'krun': ('do', 'sub1'),
    'krein': ('do', 'subp'),
    'kry': ('do', 'sub3'),
    'does(krta)': ('do', 'hab', 'm'),
    'does(krti)': ('do', 'hab', 'f'),
    'krty(do)': ('do', 'hab', 'p'),
    'play(sports)': ('play', 'bare'),
    'give': ('give', 'bare'),
    'make': ('make', 'bare'),
    'find': ('find', 'bare'),
    'walk': ('walk', 'bare'),
    'wake': ('wake', 'bare'),
    'snatch': ('snatch', 'bare'),
    'beg': ('beg', 'bare'),
}
# ---- noun + karna verbs: English forms, Urdu noun, noun gender ('' = adjective-like), how the object is marked
LV = {
    'work': (('work', 'works', 'worked', 'worked', 'working'), 'کام', 'm', ''),
    'help': (('help', 'helps', 'helped', 'helped', 'helping'), 'مدد', 'f', 'gen'),
    'wait': (('wait for', 'waits for', 'waited for', 'waited for', 'waiting for'), 'انتظار', 'm', 'gen'),
    'try': (('try', 'tries', 'tried', 'tried', 'trying'), 'کوشش', 'f', 'gen'),
    'use': (('use', 'uses', 'used', 'used', 'using'), 'استعمال', '', 'zero'),
    'search': (('search for', 'searches for', 'searched for', 'searched for', 'searching for'), 'تلاش', '', 'zero'),
    'forgive': (('forgive', 'forgives', 'forgave', 'forgiven', 'forgiving'), 'معاف', '', 'ko'),
    'start': (('start', 'starts', 'started', 'started', 'starting'), 'شروع', '', 'zero'),
    'shut': (('close', 'closes', 'closed', 'closed', 'closing'), 'بند', '', 'zero'),
    'hate': (('hate', 'hates', 'hated', 'hated', 'hating'), 'نفرت', 'f', 'se'),
    'admire': (('like', 'likes', 'liked', 'liked', 'liking'), 'پسند', '', 'zero'),
    'promise': (('promise', 'promises', 'promised', 'promised', 'promising'), 'وعدہ', 'm', 'se'),
    'respect': (('respect', 'respects', 'respected', 'respected', 'respecting'), 'عزت', 'f', 'gen'),
    'conversation': (('talk to', 'talks to', 'talked to', 'talked to', 'talking to'), 'بات', 'f', 'se'),
    'relax': (('rest', 'rests', 'rested', 'rested', 'resting'), 'آرام', 'm', ''),
    'workout': (('exercise', 'exercises', 'exercised', 'exercised', 'exercising'), 'ورزش', 'f', ''),
    'complaint': (
        ('complain about', 'complains about', 'complained about', 'complained about', 'complaining about'),
        'شکایت',
        'f',
        'gen',
    ),
    'worry': (
        ('worry about', 'worries about', 'worried about', 'worried about', 'worrying about'),
        'فکر',
        'f',
        'gen',
    ),
    'hard-work': (('work hard', 'works hard', 'worked hard', 'worked hard', 'working hard'), 'محنت', 'f', ''),
    'hurry': (('hurry', 'hurries', 'hurried', 'hurried', 'hurrying'), 'جلدی', 'f', ''),
    'noise': (('make noise', 'makes noise', 'made noise', 'made noise', 'making noise'), 'شور', 'm', ''),
    'stubbornness': (
        ('be stubborn', 'is stubborn', 'was stubborn', 'been stubborn', 'being stubborn'),
        'ضد',
        'f',
        '',
    ),
    'preach': (('preach', 'preaches', 'preached', 'preached', 'preaching'), 'تبلیغ', 'f', ''),
    'stroll': (('stroll', 'strolls', 'strolled', 'strolled', 'strolling'), 'سیر', 'f', ''),
    'ignore': (('ignore', 'ignores', 'ignored', 'ignored', 'ignoring'), 'نظر انداز', '', 'ko'),
    'include': (('include', 'includes', 'included', 'included', 'including'), 'شامل', '', 'ko'),
    'transform': (('change', 'changes', 'changed', 'changed', 'changing'), 'تبدیل', '', 'zero'),
    'reconcile': (
        ('make peace with', 'makes peace with', 'made peace with', 'made peace with', 'making peace with'),
        'صلح',
        'f',
        'se',
    ),
    'act-upon': (('act on', 'acts on', 'acted on', 'acted on', 'acting on'), 'عمل', 'm', 'par'),
    'complete': (('complete', 'completes', 'completed', 'completed', 'completing'), 'مکمل', '', 'zero'),
    'backbiting': (('backbite', 'backbites', 'backbit', 'backbitten', 'backbiting'), 'چغلی', 'f', 'gen'),
    'focus': (('focus on', 'focuses on', 'focused on', 'focused on', 'focusing on'), 'غور', 'm', 'par'),
    'punish': (('punish', 'punishes', 'punished', 'punished', 'punishing'), 'سزا', 'f', 'ko'),
    'fraud': (('cheat', 'cheats', 'cheated', 'cheated', 'cheating'), 'فراڈ', 'm', 'se'),
    'mercy': (
        ('have mercy on', 'has mercy on', 'had mercy on', 'had mercy on', 'having mercy on'),
        'رحم',
        'm',
        'par',
    ),
    'salat': (('pray', 'prays', 'prayed', 'prayed', 'praying'), 'نماز', 'f', ''),
}
LV['buy'] = (('buy', 'buys', 'bought', 'bought', 'buying'), 'خریداری', 'f', 'gen')
LV['anger'] = (('be angry', 'gets angry', 'got angry', 'got angry', 'getting angry'), 'غصہ', 'm', 'par')
LV['meeting(noun)'] = (('meet', 'meets', 'met', 'met', 'meeting'), 'ملاقات', 'f', 'se')
# nouns that go with another verb than کرنا
LVV = {'salat': ('پڑھ', ('پڑھا', 'پڑھی', 'پڑھے')), 'punish': ('دے', ('دیا', 'دی', 'دیے'))}
# spoken of in the plural in Urdu
RESPECT = {
    'papa',
    'mother',
    'paternal-grandfather',
    'paternal-grandmother',
    'maternal-grandfather',
    'maternal-grandmother',
    'teacher',
    'principal',
    'imam',
}
LANGUAGES = {'urdu', 'english(language)'}
OPTIONAL_OBJ = {
    'study',
    'work',
    'relax',
    'workout',
    'hard-work',
    'hurry',
    'noise',
    'stubbornness',
    'preach',
    'stroll',
    'salat',
}
# ---- adjectives: English, Urdu masculine (feminine, plural/oblique when it inflects)
ADJ = {
    'good': ('good', 'اچھا', 'اچھی', 'اچھے'),
    'new': ('new', 'نیا', 'نئی', 'نئے'),
    'black': ('black', 'کالا', 'کالی', 'کالے'),
    'blue': ('blue', 'نیلا', 'نیلی', 'نیلے'),
    'yellow': ('yellow', 'پیلا', 'پیلی', 'پیلے'),
    'first': ('first', 'پہلا', 'پہلی', 'پہلے'),
    'next': ('next', 'اگلا', 'اگلی', 'اگلے'),
    'final': ('last', 'آخری'),
    'angry(displeased)': ('angry', 'ناراض'),
    'anxious': ('restless', 'بے چین'),
    'beautiful': ('beautiful', 'خوبصورت'),
    'brown': ('brown', 'بھورا', 'بھوری', 'بھورے'),
    'busy': ('busy', 'مصروف'),
    'calm': ('calm', 'پرسکون'),
    'cold': ('cold', 'ٹھنڈا', 'ٹھنڈی', 'ٹھنڈے'),
    'hot': ('hot', 'گرم'),
    'cunning': ('cunning', 'چالاک'),
    'decent': ('decent', 'شریف'),
    'deserted': ('deserted', 'سنسان'),
    'difficult': ('difficult', 'مشکل'),
    'easy': ('easy', 'آسان'),
    'embarrassed': ('embarrassed', 'شرمندہ'),
    'extravagant': ('extravagant', 'فضول خرچ'),
    'fail': ('unsuccessful', 'ناکام'),
    'famous': ('famous', 'مشہور'),
    'far': ('far', 'دور'),
    'fashionable': ('fashionable', 'فیشن ایبل'),
    'fearsome': ('scary', 'بھیانک'),
    'few': ('a few', 'چند'),
    'fit': ('fit', 'چست'),
    'fool': ('foolish', 'بے وقوف'),
    'free(at-liberty)': ('free', 'آزاد'),
    'greed': ('greedy', 'لالچی'),
    'grey': ('grey', 'گرے'),
    'happiness': ('happy', 'خوش'),
    'heart-broken': ('sad', 'غمگین'),
    'ill': ('ill', 'بیمار'),
    'illiterate': ('illiterate', 'ان پڑھ'),
    'interesting': ('interesting', 'دلچسپ'),
    'lazy': ('lazy', 'سست'),
    'miser': ('stingy', 'کنجوس'),
    'necessary': ('necessary', 'ضروری'),
    'orange(color)': ('orange', 'نارنجی'),
    'pink': ('pink', 'گلابی'),
    'pleasant': ('pleasant', 'خوشگوار'),
    'poverty': ('poor', 'غریب'),
    'purple': ('purple', 'جامنی'),
    'quick': ('fast', 'تیز'),
    'red': ('red', 'لال'),
    'responsible': ('responsible', 'ذمہ دار'),
    'safe': ('safe', 'محفوظ'),
    'spoiled': ('broken', 'خراب'),
    'true': ('true', 'سچ'),
    'unhappy': ('sad', 'اداس'),
    'unnecessary': ('useless', 'فضول'),
    'unoccupied': ('free', 'فارغ'),
    'untruth': ('false', 'جھوٹ'),
    'unwell': ('unwell', 'بے حال'),
    'upset': ('upset', 'پریشان'),
    'various': ('different', 'مختلف'),
    'weak': ('weak', 'کمزور'),
    'white': ('white', 'سفید'),
    'wise': ('wise', 'عقلمند'),
    'wrong': ('wrong', 'غلط'),
    'pass(succeed)': ('successful', 'کامیاب'),
    'workshy': ('lazy', 'کام چور'),
    'selfishness': ('selfish', 'خود غرض'),
    'all': ('all', 'سب'),
    'complete': ('complete', 'مکمل'),
    'middle': ('middle', 'درمیانی'),
    'proud': ('proud', 'مغرور'),
}
STATE = {
    'thirst': ('thirsty', 'پیاس', 'f'),
    'anger': ('angry', 'غصہ', 'm'),
    'shame': ('ashamed', 'شرم', 'f'),
    'ache': ('in pain', 'تکلیف', 'f'),
}
ADV = {
    'very': ('very', 'بہت'),
    'here': ('here', 'یہاں'),
    'there': ('there', 'وہاں'),
    'again': ('again', 'دوبارہ'),
    'perhaps': ('perhaps', 'شاید'),
    'indeed': ('certainly', 'یقیناً'),
    'sudden': ('suddenly', 'اچانک'),
}
TIME = {
    'today': ('today', 'آج'),
    'tomorrow': ('tomorrow', 'کل'),
    'day-after-tomorrow': ('the day after tomorrow', 'پرسوں'),
    'ab': ('now', 'اب'),
    'right-now': ('right now', 'ابھی'),
    'always': ('always', 'ہمیشہ'),
    'morning': ('in the morning', 'صبح'),
    'evening': ('in the evening', 'شام کو'),
    'night': ('at night', 'رات کو'),
    'noon': ('at noon', 'دوپہر کو'),
    'friday': ('on Friday', 'جمعہ کو'),
    'saturday': ('on Saturday', 'ہفتہ کو'),
    'sunday': ('on Sunday', 'اتوار کو'),
    'thursday': ('on Thursday', 'جمعرات کو'),
    'before': ('before', 'پہلے'),
}
DAYPART = {'morning': 'صبح', 'evening': 'شام', 'night': 'رات', 'noon': 'دوپہر'}
FUTURE_TIME = {'tomorrow', 'day-after-tomorrow', 'next'}
NUM = {
    str(n): (e, u)
    for n, e, u in [
        (1, 'one', 'ایک'),
        (2, 'two', 'دو'),
        (3, 'three', 'تین'),
        (4, 'four', 'چار'),
        (5, 'five', 'پانچ'),
        (6, 'six', 'چھ'),
        (7, 'seven', 'سات'),
        (8, 'eight', 'آٹھ'),
        (9, 'nine', 'نو'),
        (10, 'ten', 'دس'),
        (100, 'one hundred', 'ایک سو'),
        (500, 'five hundred', 'پانچ سو'),
        (1000, 'one thousand', 'ایک ہزار'),
        (10000, 'ten thousand', 'دس ہزار'),
        (100000, 'one hundred thousand', 'ایک لاکھ'),
        (10000000, 'ten million', 'ایک کروڑ'),
    ]
}
# ---- nouns: overrides and classes; everything else comes from the dictionary
EN = {
    'homework': 'homework',
    'quran': 'Quran',
    'papa': 'father',
    'mamon': 'uncle',
    'chcha': 'uncle',
    'khalu': 'uncle',
    'phupha': 'uncle',
    'khalh': 'aunt',
    'chchi': 'aunt',
    'phuphi': 'aunt',
    'mmani': 'aunt',
    'male': 'man',
    'solider': 'soldier',
    'cheif': 'chief',
    'ache': 'pain',
    'achievement': 'success',
    'approval': 'permission',
    'accounting': 'accounts',
    'beverage': 'drink',
    'bunny': 'rabbit',
    'brothers-daughter': 'niece',
    'brothers-son': 'nephew',
    'brothers-wife': 'sister-in-law',
    'sisters-daughter': 'niece',
    'sisters-son': 'nephew',
    'castle': 'fort',
    'closet': 'cupboard',
    'cow-meat': 'beef',
    'goat-meat': 'mutton',
    'desk': 'table',
    'duty': 'duty',
    'examination': 'exam',
    'identity-card': 'identity card',
    'ground(land)': 'ground',
    'happiness': 'happiness',
    'house': 'house',
    'india': 'India',
    'medication': 'medicine',
    'meter-rod': 'ruler',
    'slippers': 'shoes',
    'salat': 'prayer',
    'maternal-grandfather': 'grandfather',
    'maternal-grandmother': 'grandmother',
    'paternal-grandfather': 'grandfather',
    'paternal-grandmother': 'grandmother',
    'police-officer': 'policeman',
    'program': 'programme',
    'patient(sick)': 'patient',
    'spectacle': 'show',
    'tv': 'television',
    'workout': 'exercise',
    'untruth': 'lie',
    'streets': 'streets',
    'play(sports)': 'game',
    'heat(noun)': 'heat',
    'cold': 'cold',
    'air': 'wind',
    'doctor(physician)': 'doctor',
    'bookshop': 'bookshop',
    'happy-talk': 'pleasant talk',
    'proud': 'pride',
    'fasting': 'fast',
    'identity': 'identity',
    'icecream': 'ice cream',
    'ballpoint': 'ballpoint pen',
    'pakistan-studies': 'Pakistan Studies',
    'unwell': 'unwell',
    'salt': 'salt',
    'limestone': 'limestone',
    'loan': 'loan',
    'duplicate': 'copy',
    'founder': 'founder',
    'came-and-went': 'traffic',
    'red-chilli': 'red chilli',
    'green-chilli': 'green chilli',
    'minar-e-pakistan': 'Minar-e-Pakistan',
    'faisal-mosque': 'Faisal Mosque',
    'badshahi-mosque': 'Badshahi Mosque',
    'hajj': 'Hajj',
    'muslim': 'Muslim',
    'christian': 'Christian',
    'hindu': 'Hindu',
    'quaid-e-azam': 'Quaid-e-Azam',
    'brothers': 'brothers',
    'gate(noun)': 'gate',
    'spring(season)': 'spring',
    'spring(water-basin)': 'fountain',
    'liberty(place)': 'Liberty',
    'jeans-pants': 'jeans',
    'trousers': 'trousers',
    'pk-hfad-2_hour': 'hour',
    'hour': 'hour',
    'wedding': 'wedding',
    'weather': 'weather',
    'second(unit-of-time)': 'second',
    'minute(unit-of-time)': 'minute',
    'timetable': 'timetable',
    'hazrat-muhammad': 'Hazrat Muhammad',
    'hazrat-adam': 'Hazrat Adam',
}
UR = {
    'homework': 'ہوم ورک',
    'accounting': 'حساب',
    'address(noun)': 'پتہ',
    'airplane': 'جہاز',
    'airport': 'ہوائی اڈہ',
    'car': 'گاڑی',
    'doctor(physician)': 'ڈاکٹر',
    'papa': 'والد',
    'mother': 'امی',
    'art': 'آرٹ',
    'coffee': 'کافی',
    'desk': 'میز',
    'slippers': 'جوتے',
    'police-officer': 'پولیس والا',
    'break(pause)': 'وقفہ',
    'meter-rod': 'اسکیل',
    'male': 'آدمی',
    'calm': 'سکون',
    'proud': 'فخر',
    'embarrassed': 'شرمندگی',
    'cow-meat': 'گائے کا گوشت',
    'phupha': 'پھوپھا',
    'weather': 'موسم',
    'examination': 'امتحان',
    'fraud': 'دھوکہ',
    'china': 'چین',
    'sugar': 'چینی',
    'market': 'بازار',
    'trousers': 'پتلون',
    'timetable': 'ٹائم ٹیبل',
    'staffroom': 'اسٹاف روم',
    'people': 'لوگ',
    'eraser': 'ربڑ',
    'play(sports)': 'کھیل',
    'chana-chaat': 'چنا چاٹ',
    'house': 'گھر',
    'world': 'دنیا',
    'untruth': 'جھوٹ',
    'country(homeland)': 'ملک',
    'hajj': 'حج',
    'neighbors': 'ہمسائے',
    'murree': 'مری',
    'age': 'عمر',
    'flower': 'پھول',
    'slippers ': 'جوتے',
    'ink': 'سیاہی',
    'relative(family)': 'رشتہ دار',
    'sweets': 'مٹھائی',
    'spectacle': 'تماشا',
    'result': 'نتیجہ',
    'right(entitlement)': 'حق',
    'hour': 'گھنٹہ',
    'pk-hfad-2_hour': 'گھنٹہ',
}
FEM = set(
    W(
        """ache achievement air age ambulance anarkali application(request) approval apricot assembly(congregation) backbiting badshahi-mosque faisal-mosque mosque bottle(noun) bell blessing birthday book bookshop bread roti bribery brothers-daughter brothers-wife bus came-and-went canal car carrot cat cauliflower
 chair chauburji chchi chicken company(corporation) complaint conversation cow daughter date(calendar) defamation desire desk diary duck duplicate duty emergency enemy english(language) ethnicity evening exhibition factory fate feast fish foundation freedom grave(burial) ginger girl guardianship habit hadith hailstorm hard-work hate heat(noun)
 heaven help holiday hurry icecream identity inflation(economic) information ink irrigation islamiat jeans-pants kameez khalh liberty(place) library lentil medication meeting(noun) maternal-grandmother mmani motorcycle movie morning mother night noon notebook obedience okra old-woman onion pencil photo phuphi place paternal-grandmother population
 punctuality punish radish rain rainbow rebellion red-chilli green-chilli respect rumor salat shame shirt shop silver sister sisters-daughter sparrow spinach spring(season) story storm strawberry streets stroll stubbornness sugar sweets tea thirst toffee train(vehicle) trouble trousers try turkey(country) university van vegetables verse(quran) wealth wedding wife woman workout world worry zakat school-canteen hajj-no tomb-no autumn chana-chaat cold murree clay china-clay nonsense drama-no scarf-no fighter-jet-no donkey-cart ground-no"""
    )
)
FEM -= {'hajj-no', 'tomb-no', 'drama-no', 'scarf-no', 'fighter-jet-no', 'ground-no'}
MASS = set(
    W(
        """accounting ache achievement air anger approval art bread butter calm cauliflower cold chicken-meat china-clay clay coal coconut coffee conversation coriander cow-meat goat-meat dahi-bhally chana-chaat damage discipline english(language) faith fashion fasting flour freedom fun garlic ginger gold government greed happiness hard-work hate heat(noun) heaven hell help hunger icecream
 information ink inflation(economic) irrigation islamiat jihad juice law lemon-no lentil limestone medication mercy milk money noise nonsense noodles obedience okra okra pakistan-studies poverty proud punctuality rain respect rice salat salt science selfishness shame silver spinach sugar sugarcane sweets tea thirst traffic trouble urdu vegetables wealth weather work workout yogurt zakat iron(metal) chips(fries) hajj soup spinach butter"""
    )
)
MASS |= {'roti', 'naan'}
MASS -= {'lemon-no', 'hunger', 'money', 'traffic'}
PLURAL_ONLY = {
    'people',
    'streets',
    'stars',
    'neighbors',
    'plants',
    'slippers',
    'tools',
    'trousers',
    'jeans-pants',
    'vegetables',
    'sweets',
    'chips(fries)',
    'noodles',
    'accounting',
    'sports',
}
THE = set(
    W(
        "airport assembly(congregation) bank(institution) bookshop bus-stop canal castle closet city factory garden graveyard ground(land) hospital hostel hotel jungle library market middle moon mosque museum office police-officer-no post-office railway-station restaurant river road school-canteen sea shop sky staffroom stadium sun village washroom weather world zoo classroom prime-minister government time badshahi-mosque faisal-mosque kalma-chowk-no quran principal heat(noun) holiday-no"
    )
)
THE = {x for x in THE if not x.endswith('-no')}
ZERO = {'school', 'college', 'university', 'half-an-hour'}  # go to school, college, university
PLACES = (
    THE | ZERO | {'house', 'country(homeland)', 'place', 'province', 'mountain', 'market', 'there', 'here', 'streets'}
)
PROPER = set(
    W(
        """afghanistan alhamra allah allama-iqbal america(country) anarkali australia balochistan bangladesh chakwal chauburji china dubai england eve(first-woman) faisalabad gujarat gujranwala hazrat-abu-bakr hazrat-adam hazrat-ali hazrat-muhammad hazrat-omar hazrat-osman india iran iraq islamabad islamiat japan jhelum kalma-chowk khyber-pakhtunkhwa kuwait lahore liberty(place) minar-e-pakistan multan murree
 pakistan-studies peshawar punjab quaid-e-azam rawalpindi sahiwal sargodha saudi-arabia sheikhupura sialkot sindh turkey(country) urdu english(language) april(month) august(month) december february january july june march(month) may(month) fajr zuhr asr maghrib isha satan"""
    )
)
CITIES = set(
    W(
        "afghanistan alhamra america(country) anarkali australia balochistan bangladesh chakwal chauburji china dubai england faisalabad gujarat gujranwala india iran iraq islamabad japan jhelum kalma-chowk khyber-pakhtunkhwa kuwait lahore liberty(place) minar-e-pakistan multan murree peshawar punjab rawalpindi sahiwal sargodha saudi-arabia sheikhupura sialkot sindh turkey(country) badshahi-mosque faisal-mosque"
    )
)
HUMAN = set(
    W(
        """papa mother brother sister son daughter husband wife mamon chcha khalu phupha khalh chchi phuphi mmani friend teacher student doctor(physician) boy girl male woman old-man old-woman people neighbors principal lawyer farmer police-officer solider security-guard servant laborer thief dacoit judge(noun) poet owner founder chairman chaudhary cheif gangster beggar
 brothers-daughter brothers-son brothers-wife sisters-daughter sisters-son maternal-grandfather maternal-grandmother paternal-grandfather paternal-grandmother monitor(prefect) patient(sick) prime-minister relative(family) spy imam nawab prophet apostle muslim christian hindu infidel family laborer angel"""
    )
)
KIN = set(
    W(
        "papa mother brother sister son daughter husband wife mamon chcha khalu phupha khalh chchi phuphi mmani friend maternal-grandfather maternal-grandmother paternal-grandfather paternal-grandmother family"
    )
)
FOODS = set(
    W(
        "apple apricot banana biscuit bread burger butter cake carrot cauliflower chana-chaat chicken-meat chips(fries) coffee coconut cow-meat cucumber dahi-bhally egg eggplant fish fruit garlic goat-meat grape guava icecream jamun juice kebab lemon lentil mango melon milk naan noodles okra onion orange(fruit) pineapple pomegranate potato rice roti samosa soup spinach strawberry sweets tea toffee tomato vegetables watermelon yogurt beverage"
    )
)
ANIMALS = set(
    W(
        "bunny camel cat chicken cow crocodile crow dog donkey duck elephant fish frog giraffe goat horse lion monkey owl parrot peacock pigeon rat sparrow tortoise"
    )
)
# Two neighbours of the same kind are a list: 'tea milk' = tea and milk
KINDS = [
    HUMAN,
    FOODS,
    ANIMALS,
    CITIES,
    set(
        W(
            "airport bank(institution) bus-stop classroom college factory garden ground(land) hospital hotel house library market mosque museum office post-office railway-station restaurant school shop stadium university village zoo"
        )
    ),
    set(W("frock jeans-pants kameez scarf shirt slippers trousers uniform(costume)")),
    set(W("bag(noun) ballpoint book diary eraser ink newspaper notebook pen pencil sharpener stapler")),
    set(W("airplane ambulance bus car donkey-cart motorcycle rickshaw ship(boat) tractor train(vehicle) van")),
]
# 'fruit shop', 'science teacher': the first noun tells which one
WHICH = {'shop', 'market', 'factory', 'teacher', 'book', 'student'}
IRREG_PL = {
    'man': 'men',
    'woman': 'women',
    'policeman': 'policemen',
    'fish': 'fish',
    'sheep': 'sheep',
    'tomato': 'tomatoes',
    'potato': 'potatoes',
    'mango': 'mangoes',
    'wife': 'wives',
    'person': 'people',
    'family': 'families',
    'story': 'stories',
    'country': 'countries',
    'city': 'cities',
    'factory': 'factories',
    'library': 'libraries',
    'university': 'universities',
    'bus': 'buses',
    'boss': 'bosses',
}
PHRASE = {
    'aap-ka-nam-kya(what)-hy': ('What is your name?', 'آپ کا نام کیا ہے؟'),
    'allah-hm(us)-pr-rehm-amen': ('May Allah have mercy on us. Ameen.', 'اللہ ہم پر رحم کرے، آمین۔'),
    'apna(zati)-kam-kro': ('Do your own work.', 'اپنا کام کرو۔'),
    'hm(we)-aaein': ('Let us come.', 'ہم آئیں۔'),
    'hm(we)-jaein-gy': ('We will go.', 'ہم جائیں گے۔'),
    'main(i)-aaun': ('Shall I come?', 'میں آؤں؟'),
    'hmari-zban-ki-grh-khol': ('Loosen the knot of our tongue.', 'ہماری زبان کی گرہ کھول۔'),
    'hmary-ilm-mein(in)-azafh-amen': ('Increase us in knowledge. Ameen.', 'ہمارے علم میں اضافہ فرما، آمین۔'),
    'tm-aao': ('You come.', 'تم آؤ۔'),
    'wo-aaei(came)': ('She came.', 'وہ آئی۔'),
    'wo-aaey': ('They came.', 'وہ آئے۔'),
    'wo-aaia(came)': ('He came.', 'وہ آیا۔'),
    'wo-gia-tha': ('He had gone.', 'وہ گیا تھا۔'),
    'alayhe-assallam': ('Peace be upon him.', 'علیہ السلام۔'),
}
URDU_LETTERS = {
    'aein': 'ع',
    'alif-mad': 'آ',
    'cey': 'ژ',
    'chey': 'چ',
    'do-chashmi-heh': 'ھ',
    'gaein': 'غ',
    'gol-heh': 'ہ',
    'jeem': 'ج',
    'khhey': 'خ',
    'noon-guna': 'ں',
    'rrey': 'ڑ',
    'sheen': 'ش',
    'suaad': 'ص',
    'tey': 'ت',
    'toey': 'ط',
    'zaal': 'ذ',
    'zoein': 'ظ',
    'zuaad': 'ض',
}
# ---- compound signs of the dataset: a sequence of signs with its own meaning
COMPOUND = {
    ('happiness', 'welcome(reception)'): ('welcome', 'خوش آمدید'),
    ('shop', 'market'): ('shopkeeper', 'دکاندار'),
    ('reward(spiritual)', 'work'): ('good deed', 'نیکی'),
    ('sin', 'work'): ('evil', 'برائی'),
    ('sports', 'kameez'): ('tracksuit', 'ٹریک سوٹ'),
    ('today', 'tomorrow'): ('nowadays', 'آج کل'),
    ('boy', 'girl'): ('children', 'بچے'),
    ('work', 'various'): ('professions', 'پیشے'),
    ('world', 'sports'): ('Olympics', 'اولمپک'),
    ('allah', 'with', 'various'): ('polytheism', 'شرک'),
    ('c(double-handed-letter)', 'm(double-handed-letter)'): ('chief minister', 'وزیر اعلیٰ'),
}
# ---- greetings made of two signs
SEQ = {
    ('good', 'morning'): ('Good morning!', 'صبح بخیر!'),
    ('good', 'evening'): ('Good evening!', 'شام بخیر!'),
    ('good', 'night'): ('Good night!', 'شب بخیر!'),
}


@lru_cache(1)
def dictionary():
    p = ROOT / 'data' / 'dictionary.json'
    d = json.loads(p.read_text(encoding='utf-8')) if p.exists() else []
    o = {}
    for e in d:
        if e.get('type') == 'compound':
            continue
        k = e['id']
        k = k[len('pk-hfad-1_') :] if k.startswith('pk-hfad-1_') else 'hour' if k == 'pk-hfad-2_hour' else k
        o[k] = e
    return o


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)', '', s or '')).strip()


@lru_cache(None)
def lex(sign):
    """Lexical entry of a sign label."""
    s = sign
    if s.startswith('compound:'):
        k = tuple(s[9:].split('+'))
        e, u = COMPOUND[k]
        if e == 'nowadays':
            return Lex(s, 'TIME', e, u)
        return Lex(
            s,
            'N',
            e,
            u,
            dict(
                g='f' if e in ('good deed', 'evil') else 'm',
                mass=e in ('evil', 'polytheism', 'welcome'),
                plural=e in ('professions', 'Olympics', 'children'),
                human=e in ('shopkeeper', 'chief minister', 'children'),
                the=e == 'Olympics',
            ),
        )
    if s.startswith('phrase:'):
        return Lex(s, 'PHRASE', *SEQ[tuple(s[7:].split('+'))])
    if s in PHRASE:
        return Lex(s, 'PHRASE', *PHRASE[s])
    if s in PRON:
        p = PRON[s]
        return Lex(s, 'PRO', p[2], p[5], dict(p=p[0], n=p[1], obj=p[3], poss=p[4], obl=p[6], dat=p[7], stem=p[8]))
    if s in POSS:
        p = PRON[POSS[s]]
        return Lex(s, 'POSS', p[4], p[8], dict(p=p[0], n=p[1], pro=POSS[s]))
    if s in OWN:
        return Lex(s, 'OWN', 'own', 'اپن')
    if s in GEN:
        return Lex(s, 'GEN', 'of', 'ک', dict(g=GEN[s]))
    if s in POST:
        return Lex(s, 'POST', *POST[s])
    if s in AUX:
        return Lex(s, 'AUX', s, '', dict(t=AUX[s], g=AUXF.get(s)))
    if s in ASP:
        return Lex(s, 'ASP', '', '', dict(g=ASP[s]))
    if s in PERF:
        return Lex(s, 'PERF', '', '', dict(g=PERF[s]))
    if s in WHW:
        return Lex(s, 'WH', *WHW[s])
    if s == 'not':
        return Lex(s, 'NEG', 'not', 'نہیں')
    if s == 'and':
        return Lex(s, 'AND', 'and', 'اور')
    if s == 'ny':
        return Lex(s, 'ERG', '', 'نے')
    if s in VSIGN:
        v = VSIGN[s]
        return Lex(s, 'V', VERBS[v[0]][0][0], '', dict(v=v[0], form=v[1], g=v[2] if len(v) > 2 else None))
    if s in NUM:
        return Lex(s, 'NUM', *NUM[s])
    if s in TIME:
        return Lex(s, 'TIME', *TIME[s])
    if s in ADV:
        return Lex(s, 'ADV', *ADV[s])
    m = re.fullmatch(r'([a-z])\((single|double)-handed-letter\)', s)
    if m:
        return Lex(s, 'LET', m[1].upper(), m[1].upper())
    if s in URDU_LETTERS:
        return Lex(s, 'ULET', URDU_LETTERS[s], URDU_LETTERS[s])
    e = dictionary().get(s, {})
    en = EN.get(s) or clean(e.get('english', '')) or clean(s.replace('-', ' '))
    ur = UR.get(s) or clean(e.get('urdu', '')) or en
    if s in PROPER and en[:1].islower():
        en = ' '.join(w if w in ('e', 'of') else w.capitalize() for w in en.split())
    f = dict(
        g='f' if s in FEM else 'm',
        mass=s in MASS,
        plural=s in PLURAL_ONLY,
        the=s in THE,
        proper=s in PROPER,
        human=s in HUMAN,
        kin=s in KIN,
        place=s in PLACES or s in CITIES,
        zero=s in ZERO,
    )
    if s in LV:
        f.update(lv=s)
    if s in STATE:
        f.update(state=s)
    if s in ADJ:
        a = ADJ[s]
        f.update(adj=a)
        return Lex(s, 'ADJ', a[0], a[1], f)
    return Lex(s, 'N', en, ur, f)


# ---- names that are spelled with letters: how they are written in Urdu
NAMES = {
    k: u
    for row in """ali علی|ahmed احمد|ahmad احمد|muhammad محمد|mohammad محمد|hassan حسن|hasan حسن|hussain حسین|husain حسین|umar عمر|umer عمر|omar عمر|usman عثمان|bilal بلال|hamza حمزہ|zain زین|saad سعد|fahad فہد|farhan فرحان|imran عمران|kamran کامران|adnan عدنان|asad اسد|asim عاصم|atif عاطف|babar بابر|danish دانش|faisal فیصل|farooq فاروق|haider حیدر|haris حارث|ibrahim ابراہیم|irfan عرفان|ismail اسماعیل|junaid جنید|khalid خالد|nadeem ندیم|naveed نوید|noman نعمان|osama اسامہ|rashid راشد|rizwan رضوان|salman سلمان|shahid شاہد|shoaib شعیب|sohail سہیل|tariq طارق|waqas وقاص|waseem وسیم|yasir یاسر|yousaf یوسف|yusuf یوسف|zeeshan ذیشان|zubair زبیر|abdullah عبداللہ|abdul عبدال|khan خان|malik ملک|butt بٹ|sheikh شیخ|raza رضا|iqbal اقبال|akram اکرم|aslam اسلم|arslan ارسلان|talha طلحہ|huzaifa حذیفہ|anas انس|ayan عیان|ayaan عیان|fatima فاطمہ|ayesha عائشہ|aisha عائشہ|maryam مریم|mariam مریم|zainab زینب|khadija خدیجہ|sara سارہ|sarah سارہ|hina حنا|sana ثنا|saima صائمہ|amna آمنہ|asma اسما|bushra بشریٰ|farah فرح|hira حرا|iqra اقرا|javeria جویریہ|kiran کرن|laiba لائبہ|maham ماہم|mahnoor ماہ نور|nida ندا|noor نور|rabia رابعہ|rida ردا|saba صبا|sadia سعدیہ|sidra سدرہ|sumaira سمیرا|tayyaba طیبہ|uzma عظمیٰ|zara زارا|zoya زویا|eman ایمان|areeba اریبہ|aliza علیزہ|alina علینہ|karachi کراچی|pakistan پاکستان|quetta کوئٹہ|gilgit گلگت|skardu سکردو|swat سوات|hunza ہنزہ|kashmir کشمیر|bahawalpur بہاولپور|hyderabad حیدرآباد|sukkur سکھر|larkana لاڑکانہ|mardan مردان|abbottabad ایبٹ آباد|okara اوکاڑہ|kasur قصور|jhang جھنگ|sibi سبی|gwadar گوادر|chaman چمن|london لندن|google گوگل|zoom زوم|psl پی ایس ایل|aamir عامر|amir عامر|aftab آفتاب|anwar انور|arif عارف|ashraf اشرف|aziz عزیز|azam اعظم|basit باسط|ehsan احسان|fawad فواد|ghulam غلام|habib حبیب|hafeez حفیظ|hammad حماد|hanif حنیف|haroon ہارون|hashim ہاشم|ijaz اعجاز|ilyas الیاس|ishaq اسحاق|jamal جمال|javed جاوید|kashif کاشف|khurram خرم|latif لطیف|mahmood محمود|majid ماجد|mansoor منصور|masood مسعود|moin معین|mubashir مبشر|mudassar مدثر|mujahid مجاہد|muneeb منیب|murtaza مرتضیٰ|musa موسیٰ|mustafa مصطفیٰ|nabeel نبیل|naeem نعیم|nasir ناصر|nawaz نواز|qasim قاسم|rafiq رفیق|rahim رحیم|ramzan رمضان|rehan ریحان|rehman رحمان|riaz ریاض|sabir صابر|sajid ساجد|saleem سلیم|sami سمیع|sarfraz سرفراز|shabbir شبیر|shafiq شفیق|shahbaz شہباز|shahzad شہزاد|shakeel شکیل|sharif شریف|shehryar شہریار|siddique صدیق|sufyan سفیان|sultan سلطان|tahir طاہر|tanveer تنویر|tauseef توصیف|umair عمیر|wahab وہاب|wajid واجد|waleed ولید|waqar وقار|yahya یحییٰ|younas یونس|zafar ظفر|zahid زاہد|zaheer ظہیر|zohaib زوہیب|zulfiqar ذوالفقار|aleena علینہ|amina امینہ|anam انعم|aneela انیلہ|anum انعم|aqsa اقصیٰ|arooj عروج|asia آسیہ|azra عذرا|batool بتول|benazir بینظیر|beenish بینش|dua دعا|esha ایشا|faiza فائزہ|farhana فرحانہ|farzana فرزانہ|fariha فریحہ|fiza فضا|ghazala غزالہ|habiba حبیبہ|hafsa حفصہ|hajra ہاجرہ|haleema حلیمہ|humaira حمیرا|huma ہما|irum ارم|jamila جمیلہ|jannat جنت|kainat کائنات|kausar کوثر|komal کومل|kulsoom کلثوم|lubna لبنیٰ|madiha مدیحہ|mehak مہک|mehreen مہرین|mehwish مہوش|minahil مناہل|misbah مصباح|momina مومنہ|muskan مسکان|nabila نبیلہ|nadia نادیہ|naila نائلہ|najma نجمہ|nargis نرگس|nasreen نسرین|nazia نازیہ|neelam نیلم|nimra نمرہ|noreen نورین|parveen پروین|razia رضیہ|rimsha رمشا|rubina روبینہ|rukhsana رخسانہ|ruqayya رقیہ|safia صفیہ|sajida ساجدہ|saira سائرہ|samina ثمینہ|samra ثمرہ|sania ثانیہ|shabana شبانہ|shagufta شگفتہ|shaista شائستہ|shazia شازیہ|shumaila شمائلہ|sobia ثوبیہ|sonia سونیا|tahira طاہرہ|tehreem تحریم|urooj عروج|warda وردہ|yasmin یاسمین|yumna یمنیٰ|zahra زہرہ|zakia ذکیہ|zubaida زبیدہ|zunaira زنیرہ|awan اعوان|bhatti بھٹی|chaudhry چوہدری|hashmi ہاشمی|jutt جٹ|kazmi کاظمی|khokhar کھوکھر|mirza مرزا|mughal مغل|naqvi نقوی|qureshi قریشی|rajput راجپوت|rana رانا|shah شاہ|siddiqui صدیقی|syed سید|tareen ترین|yousafzai یوسفزئی|murree مری|nowshera نوشہرہ|mansehra مانسہرہ|muzaffarabad مظفرآباد|nawabshah نوابشاہ|sheikhupura شیخوپورہ|attock اٹک|chiniot چنیوٹ|sindh سندھ|balochistan بلوچستان|punjab پنجاب|dubai دبئی|pizza پیزا|burger برگر|whatsapp واٹس ایپ|facebook فیس بک|youtube یوٹیوب""".split(
        '|'
    )
    for k, u in [row.split(' ', 1)]
}


# more names. In a text, some of these are ordinary words as well (system, faith, proud), so only spelled letters are compared
# with this list
MORE_NAMES = {
    k: u
    for row in """aabid عابد|aamna آمنہ|aayan آیان|abbas عباس|abbasi عباسی|abdulrehman عبدالرحمٰن|abeer عبیر|abeera عبیرہ|abid عابد|abida عابدہ|achakzai اچکزئی|adam آدم|adeel عدیل|adeela عدیلہ|adil عادل|afaq آفاق|afifa عفیفہ|afreen آفرین|afridi آفریدی|afshan افشاں|afsheen افشین|afzal افضل|ahad احد|ahmar احمر|ahsan احسن|aiman ایمن|aimen ایمن|ajmal اجمل|akbar اکبر|akhtar اختر|akif عاکف|alam عالم|aleem علیم|alia عالیہ|alisha علیشا|alishba علشبہ|aliya عالیہ|aliyan علیان|alizeh علیزے|almas الماس|altaf الطاف|alvi علوی|amanullah امان اللہ|amara عمارہ|amber امبر|ambreen عنبرین|ameen امین|ameer امیر|amin امین|amjad امجد|ammar عمار|ammara عمارہ|anabia انابیہ|anaya عنایہ|andleeb عندلیب|aneeq انیق|anees انیس|anila انیلہ|aniqa انیقہ|anisa انیسہ|aniya آنیہ|anmol انمول|anna اینا|anosha انوشہ|ansar انصار|ansari انصاری|aon عون|aqeel عقیل|arain آرائیں|areej اریج|areesha عریشہ|arham ارحم|arisha عریشہ|armaan ارمان|arman ارمان|arooba عروبہ|aroosa عروسہ|arsalan ارسلان|arshad ارشد|arshia عرشیہ|arslaan ارسلان|arwa ارویٰ|arzoo آرزو|asadullah اسد اللہ|asfand اسفند|asghar اصغر|asif آصف|asifa آصفہ|asiya آسیہ|asmat عصمت|atiq عتیق|atiqa عتیقہ|attaullah عطا اللہ|aurangzeb اورنگزیب|awais اویس|ayat آیت|ayaz ایاز|ayeza عائزہ|ayub ایوب|ayza عائزہ|azan اذان|azeem عظیم|azhar اظہر|azka ازکیٰ|baber بابر|babur بابر|badar بدر|badin بدین|baig بیگ|bajwa باجوہ|bakhtawar بختاور|baloch بلوچ|bangash بنگش|bannu بنوں|bano بانو|baqir باقر|barakzai بارکزئی|bareera بریرہ|barkat برکت|basharat بشارت|bashir بشیر|basma بسمہ|bhakkar بھکر|bhutto بھٹو|bibi بی بی|bilqees بلقیس|bilqis بلقیس|bisma بسمہ|bizenjo بزنجو|bokhari بخاری|bugti بگٹی|bukhari بخاری|burhan برہان|chandio چانڈیو|channa چنا|charsadda چارسدہ|chauhan چوہان|cheema چیمہ|chitral چترال|chohan چوہان|chughtai چغتائی|dadu دادو|dania دانیہ|danial دانیال|daniyal دانیال|daud داؤد|david ڈیوڈ|dawood داؤد|dilawar دلاور|dilshad دلشاد|dogar ڈوگر|durrani درانی|ehsaan احسان|ehtisham احتشام|eisha عائشہ|ejaz اعجاز|emad عماد|emma ایما|erum ارم|eshal ایشال|faheem فہیم|faiz فیض|faizan فیضان|fakhar فخر|fakhra فاخرہ|faraz فراز|fareed فرید|fareeha فریحہ|farheen فرحین|faria فاریہ|farida فریدہ|farkhanda فرخندہ|farooqi فاروقی|farooqui فاروقی|farrukh فرخ|farwa فروہ|faryal فریال|farzan فرزان|fatimah فاطمہ|fauzia فوزیہ|fawwad فواد|fayyaz فیاض|feroz فیروز|fouzia فوزیہ|fozia فوزیہ|furqan فرقان|ghaffar غفار|ghani غنی|ghazal غزل|ghazanfar غضنفر|gilani گیلانی|gill گل|gohar گوہر|gondal گوندل|gujjar گجر|gujrat گجرات|gul گل|gulnaz گلناز|gulshan گلشن|gulzar گلزار|habibullah حبیب اللہ|hadi ہادی|hadia ہادیہ|hadiya ہادیہ|hafeezullah حفیظ اللہ|hafiz حافظ|hafizabad حافظ آباد|haleem حلیم|halepoto ہالیپوٹو|hamad حماد|hameed حمید|hamid حامد|hamna حمنہ|hania ہانیہ|haniya ہانیہ|hanzala حنظلہ|haq حق|hareem حریم|haripur ہری پور|harris حارث|haseeb حسیب|haseena حسینہ|hashir حاشر|hasnain حسنین|hassaan حسان|hassani حسنی|haya حیا|hayat حیات|hiba ہبہ|hisham ہشام|hoorain حورین|huda ہدیٰ|humayun ہمایوں|humera حمیرا|humna حمنہ|hunain حنین|hussaini حسینی|hussnain حسنین|ibad عباد|idrees ادریس|ifra افرا|ifrah افرح|iftikhar افتخار|ihsan احسان|ikram اکرام|imad عماد|iman ایمان|imtiaz امتیاز|imtisal امتثال|inam انعام|inaya عنایہ|insha انشا|iram ارم|irha ارحا|irtaza ارتضیٰ|ishfaq اشفاق|isra اسرا|israr اسرار|izhar اظہار|izza عزہ|jabbar جبار|jacobabad جیکب آباد|jafar جعفر|jaffar جعفر|jafri جعفری|jahan جہان|jahangir جہانگیر|jahanzaib جہانزیب|jalal جلال|jamali جمالی|jameel جمیل|james جیمز|jamil جمیل|jamshed جمشید|janjua جنجوعہ|jatoi جتوئی|javaid جاوید|jawad جواد|jaweria جویریہ|jaweriya جویریہ|jehan جہان|jibran جبران|john جان|jokhio جوکھیو|joseph جوزف|junejo جونیجو|kabir کبیر|kaif کیف|kakar کاکڑ|kaleem کلیم|kalsoom کلثوم|kamal کمال|kamboh کمبوہ|kamil کامل|kanwal کنول|kanza کنزہ|kareem کریم|karim کریم|kashaf کشف|kashan کاشان|kayani کیانی|kazim کاظم|khadeeja خدیجہ|khairpur خیرپور|khaleel خلیل|khalida خالدہ|khalil خلیل|khanewal خانیوال|kharal کھرل|khattak خٹک|khaula خولہ|khawaja خواجہ|khawar خاور|khizar خضر|khosa کھوسہ|khuhro کھوڑو|khuram خرم|khushab خوشاب|khushal خوشحال|khuzdar خضدار|kiani کیانی|kinza کنزہ|kirmani کرمانی|kohat کوہاٹ|kotli کوٹلی|kulsum کلثوم|laila لیلیٰ|langah لانگاہ|laraib لاریب|lashari لاشاری|layyah لیہ|leghari لغاری|liaqat لیاقت|lodhi لودھی|lodhran لودھراں|luqman لقمان|maaz معاذ|madeeha مدیحہ|magsi مگسی|mahar مہر|maheen ماہین|mahek مہک|mahira ماہرہ|mahmud محمود|mahnaz مہناز|mahum ماہم|mahwish مہوش|maimoona میمونہ|maira مائرہ|makhdoom مخدوم|malaika ملائکہ|maleeha ملیحہ|maliha ملیحہ|manahil مناہل|manan منان|mannan منان|manzoor منظور|maqsood مقصود|maria ماریہ|marium مریم|mariya ماریہ|marri مری|marwa مروہ|marwat مروت|maryum مریم|mashwani مشوانی|mawra ماورا|mazhar مظہر|meerab میرب|mehar مہر|mehboob محبوب|mehdi مہدی|meher مہر|mehmood محمود|mehnaz مہناز|mehran مہران|mehsud محسود|memon میمن|memoona میمونہ|mengal مینگل|mianwali میانوالی|michael مائیکل|minal منال|minhas منہاس|mir میر|mirani میرانی|mirpur میرپور|mishal مشعل|moazzam معظم|moeed معید|moeez معیز|mohammed محمد|mohib محب|mohid موحد|mohmand مہمند|mohsin محسن|moosa موسیٰ|mubarak مبارک|mubeen مبین|mudassir مدثر|muhammed محمد|muhib محب|mujtaba مجتبیٰ|mukhtar مختار|mumtaz ممتاز|munaza منزہ|munazza منزہ|muneeba منیبہ|muneer منیر|munir منیر|muqaddas مقدس|musab مصعب|mushtaq مشتاق|mustansir مستنصر|muzaffargarh مظفر گڑھ|muzammil مزمل|nabeela نبیلہ|nabi نبی|nabiha نبیہہ|nadim ندیم|nadir نادر|nadira نادرہ|naheed ناہید|naima نعیمہ|najam نجم|naqi نقی|narowal نارووال|naseem نسیم|naseer نصیر|nasira ناصرہ|natasha نتاشا|nauman نعمان|nayab نایاب|naz ناز|nazar نذر|nazir نذیر|nazish نازش|neha نیہا|niaz نیاز|niazi نیازی|nighat نگہت|nimrah نمرہ|nisar نثار|nizam نظام|noorulain نور العین|noshaba نوشابہ|nosheen نوشین|nouman نعمان|nusrat نصرت|nuzhat نزہت|obaid عبید|omair عمیر|omer عمر|owais اویس|pakpattan پاکپتن|palwasha پلوشہ|paracha پراچہ|parvaiz پرویز|parvez پرویز|pathan پٹھان|pervaiz پرویز|pirzada پیرزادہ|qadir قادر|qadri قادری|qaisar قیصر|qaiser قیصر|qamar قمر|qandeel قندیل|qasmi قاسمی|qazi قاضی|qudsia قدسیہ|qurban قربان|rabail ربیل|rabbani ربانی|raees رئیس|rafay رافع|rafi رفیع|rafia رافعہ|rafique رفیق|rahat راحت|raheel راحیل|raheela راحیلہ|raheem رحیم|rahila راحیلہ|rahman رحمان|raja راجہ|rajab رجب|rameen رامین|rameez رمیز|ramiz رمیز|ramsha رمشا|randhawa رندھاوا|rania رانیہ|ranjha رانجھا|rasheed رشید|rashida راشدہ|rasikh راسخ|rasool رسول|rathore راٹھور|rauf رؤف|rayan ریان|rayyan ریان|razzaq رزاق|reema ریما|rehana ریحانہ|rehma رحمہ|rehmat رحمت|riyaz ریاض|rizvi رضوی|rizwana رضوانہ|rizwani رضوانی|robina روبینہ|rohail روحیل|rohan روحان|rohma روحما|romaisa رمیسہ|roman رومان|roohi روحی|roshan روشن|rozina روزینہ|rukhsar رخسار|rumaisa رمیسہ|ruqaiya رقیہ|saadat سعادت|saadia سعدیہ|sabah صباح|sabeen سبین|sabiha صبیحہ|sabina سبینہ|saboor صبور|sabri صابری|sabrina صبرینہ|sadaf صدف|sadaqat صداقت|sadiq صادق|saeed سعید|safa صفا|safdar صفدر|safeer سفیر|safina سفینہ|sagheer صغیر|sahar سحر|sahiba صاحبہ|sahil ساحل|saif سیف|saifullah سیف اللہ|saim صائم|sajal سجل|sajjad سجاد|salar سالار|saleh صالح|saleha صالحہ|salim سلیم|salma سلمیٰ|samad صمد|saman ثمن|samar ثمر|sameena ثمینہ|sameer سمیر|samia سامعہ|samir سمیر|samiya سامعہ|samreen ثمرین|sanam صنم|sanaullah ثناء اللہ|sandhu سندھو|saniya ثانیہ|sanober صنوبر|saqib ثاقب|sardar سردار|sarim صارم|sarmad سرمد|sattar ستار|satti ستی|saud سعود|seema سیما|sehar سحر|seher سحر|sehrish سحرش|sethi سیٹھی|shabir شبیر|shabnam شبنم|shadab شاداب|shafaq شفق|shafi شفیع|shafqat شفقت|shahab شہاب|shahan شاہان|shahbano شاہ بانو|shaheen شاہین|shaheena شاہینہ|shaheer شہیر|shahida شاہدہ|shahmeer شہمیر|shahnaz شہناز|shahroz شاہروز|shahrukh شاہ رخ|shahryar شہریار|shahzada شہزادہ|shahzadi شہزادی|shahzaib شاہزیب|shahzeb شاہزیب|shaikh شیخ|shaila شائلہ|shakeela شکیلہ|shakir شاکر|shamaila شمائلہ|shamim شمیم|shams شمس|shan شان|shanza شانزہ|sharjeel شرجیل|shaukat شوکت|shayan شایان|sheeza شیزا|shehbaz شہباز|shehla شہلا|shehnaz شہناز|shehroz شہروز|shehzad شہزاد|sheraz شیراز|sherazi شیرازی|sherwani شیروانی|shifa شفا|shinwari شنواری|shiza شیزا|shoukat شوکت|sial سیال|sibgha صبغہ|sibtain سبطین|sidrah سدرہ|sikandar سکندر|sindhu سندھو|sipra سپرا|sitara ستارہ|sofia صوفیہ|sohaib صہیب|solangi سولنگی|soomro سومرو|sualeha صالحہ|subhan سبحان|subhani سبحانی|sufian سفیان|sulaiman سلیمان|suleman سلیمان|sumaiya سمیہ|sumaya سمیہ|sumayya سمیہ|sumbal سنبل|sumera سمیرا|summaya سمیہ|sundas سندس|suraiya ثریا|surayya ثریا|swabi صوابی|swati سواتی|tabassum تبسم|tabinda تابندہ|tabish تابش|taha طٰہٰ|tahmina تہمینہ|tahreem تحریم|tahseen تحسین|taiba طیبہ|taimoor تیمور|taimur تیمور|tajammul تجمل|talal طلال|talat طلعت|talpur تالپور|tania تانیہ|tanoli تنولی|tanzeela تنزیلہ|tanzila تنزیلہ|tarar تارڑ|tasawar تصور|tasneem تسنیم|tauqeer توقیر|tayyab طیب|tehmina تہمینہ|thatta ٹھٹھہ|tirmizi ترمذی|tiwana ٹوانہ|tooba طوبیٰ|touseef توصیف|tuba طوبیٰ|tufail طفیل|turbat تربت|ubaid عبید|ubaidullah عبید اللہ|umaima امیمہ|umama امامہ|ummar عمر|uroosa عروسہ|urwa عروہ|usama اسامہ|usmani عثمانی|uzair عزیر|vehari وہاڑی|virk ورک|wahaj وہاج|waheed وحید|wahid واحد|wajahat وجاہت|wajiha وجیہہ|wali ولی|wania وانیہ|waraich وڑائچ|waris وارث|warraich وڑائچ|wasay واسع|wasif واصف|wasim وسیم|wasiq واثق|wasiullah وصی اللہ|wassan وسان|wattoo وٹو|wazir وزیر|yaqoob یعقوب|yaseen یاسین|yasin یاسین|yasmeen یاسمین|yawar یاور|younis یونس|yousuf یوسف|yousufzai یوسفزئی|yunus یونس|yusra یسریٰ|zahida زاہدہ|zahoor ظہور|zaid زید|zaidi زیدی|zaighum ضیغم|zaka ذکا|zakariya زکریا|zaki ذکی|zakir ذاکر|zaman زمان|zameer ضمیر|zardari زرداری|zarish زرش|zarmeen زرمین|zartaj زرتاج|zaryab زریاب|zayan زیان|zeba زیبا|zeenat زینت|zehra زہرہ|zeshan ذیشان|zia ضیا|ziarat زیارت|ziyad زیاد|zobia زوبیہ|zoha ضحیٰ|zohan زوہان|zohra زہرہ|zubaria زبیریہ|zubia زوبیہ|zuhaib زوہیب|zuhair زہیر|zulekha زلیخا|zulqarnain ذوالقرنین|zunair زنیر""".split(
        '|'
    )
    for k, u in [row.split(' ', 1)]
}
MY_NAMES = {}  # added by the user: see UserNames in recognizer.py
# Urdu verbs agree with the person: سارہ جا رہی ہے، علی جا رہا ہے
WOMEN = set(W("""fatima ayesha aisha maryam mariam zainab khadija sara sarah hina sana saima amna asma bushra farah
        hira iqra javeria kiran laiba maham mahnoor nida noor rabia rida saba sadia sidra sumaira tayyaba
        uzma zara zoya eman areeba aliza alina aleena amina anam aneela anum aqsa arooj asia azra batool
        benazir beenish dua esha faiza farhana farzana fariha fiza ghazala habiba hafsa hajra haleema
        humaira huma irum jamila jannat kainat kausar komal kulsoom lubna madiha mehak mehreen mehwish
        minahil momina muskan nabila nadia naila najma nargis nasreen nazia neelam nimra noreen parveen
        razia rimsha rubina rukhsana ruqayya safia sajida saira samina samra sania shabana shagufta shaista
        shazia shumaila sobia sonia tahira tehreem urooj warda yasmin yumna zahra zakia zubaida zunaira
        aamna abeera abida adeela afifa afreen afshan afsheen aiman aimen alia alisha alishba aliya alizeh
        amara amber ambreen ammara anabia anaya andleeb anila aniqa anisa aniya anmol anna anosha areej
        areesha arisha arooba aroosa arshia arwa arzoo asifa asiya atiqa ayeza ayza azka bakhtawar bano
        bareera basma bibi bilqees bilqis bisma dania eisha emma erum eshal fareeha farheen faria farida
        farkhanda farwa faryal fatimah fauzia fakhra fouzia fozia ghazal gulnaz hadia hadiya hamna hania
        haniya hareem haseena haya hiba hoorain huda humera humna ifra ifrah iman imtisal inaya insha iram
        irha isra izza jaweria jaweriya kalsoom kanwal kanza kashaf khadeeja khalida khaula kinza kulsum
        laila laraib madeeha maheen mahek mahira mahnaz mahum mahwish maimoona maira malaika maleeha maliha
        manahil maria marium mariya marwa maryum mawra meerab meher mehnaz memoona minal mishal munaza
        munazza muneeba muqaddas nabeela nabiha nadira naheed naima nasira natasha nayab naz nazish neha
        nighat nimrah noorulain noshaba nosheen nusrat nuzhat palwasha qandeel qudsia rabail rafia raheela
        rahila rameen ramsha rania rashida reema rehana rehma rizwana robina rohma romaisa roohi rozina
        rukhsar rumaisa ruqaiya saadia sabah sabeen sabiha sabina sabrina sadaf safa safina sahar sahiba
        sajal saleha salma saman sameena samia samiya samreen sanam saniya sanober seema sehar seher sehrish
        shabnam shafaq shahbano shaheena shahida shahnaz shahzadi shaila shakeela shamaila shanza sheeza
        shehla shehnaz shifa shiza sibgha sidrah sipra sitara sofia sualeha sumaiya sumaya sumayya sumbal
        sumera summaya sundas suraiya surayya tabassum tabinda tahmina taiba tania tanzeela tanzila tasneem
        tehmina tooba tuba umaima umama uroosa urwa wajiha wania yasmeen yusra zahida zarish zarmeen zeba
        zeenat zehra zobia zoha zohra zubaria zubia zulekha"""))
# towns and countries without a sign of their own
TOWNS = set(W("""karachi pakistan quetta gilgit skardu swat hunza kashmir bahawalpur hyderabad sukkur larkana mardan
        abbottabad okara kasur jhang sibi gwadar chaman london nowshera mansehra muzaffarabad nawabshah
        attock chiniot badin bannu bhakkar charsadda chitral dadu gujrat hafizabad haripur jacobabad
        khairpur khanewal khuzdar kohat kotli layyah lodhran mianwali mirpur muzaffargarh narowal pakpattan
        swabi thatta turbat vehari ziarat"""))


def name_ur(word):
    """How a spelled name is written in Urdu. None: not a known name."""
    for names in (MY_NAMES, NAMES, MORE_NAMES):
        if word in names:
            return names[word] or word.capitalize()
    return lex(word).ur if word in CITIES else None


def place_named(word):
    """A spelled place as a noun, None if the word is no place."""
    if word in CITIES:
        return lex(word)
    if word in TOWNS:
        return Lex('spelled:' + word, 'N', word.capitalize(), name_ur(word), dict(lex('lahore').f))
    return None


def name_parts(word):
    """'alikhan' -> ['ali', 'khan']. A word that does not consist of known names stays as it is."""
    if name_ur(word):
        return [word]
    for i in range(3, len(word) - 2):
        if name_ur(word[:i]):
            rest = name_parts(word[i:])
            if all(map(name_ur, rest)):
                return [word[:i], *rest]
    return [word]


# ---- everyday words without a dictionary sign: people spell them with letters, so they need a part of speech and an Urdu form
def _spelled():
    o = {}

    def add(rows, cat='N', **f):
        for r in rows.replace('\n', '|').split('|'):
            w, u = r.strip().split(' ', 1)
            x = u.split('/')
            g = dict(
                g='m',
                mass=False,
                plural=False,
                the=False,
                proper=False,
                human=False,
                kin=False,
                place=False,
                zero=False,
            )
            g.update(f)
            if cat == 'ADJ':
                g['adj'] = (w, *x)
            o[w] = Lex('spelled:' + w, cat, w, x[0], g)

    add(
        'question سوال|answer جواب|danger خطرہ|computer کمپیوٹر|laptop لیپ ٹاپ|mobile موبائل|phone فون|ticket ٹکٹ|bed بستر|door دروازہ|room کمرہ|hand ہاتھ|head سر|heart دل|ear کان|foot پاؤں|tooth دانت|project پروجیکٹ|form فارم|email ای میل|number نمبر|lock تالا|egg انڈہ|link لنک|visa ویزا|passport پاسپورٹ|certificate سرٹیفکیٹ|gift تحفہ|box ڈبہ|cup کپ|glass گلاس|knife چاقو|spoon چمچ|bird پرندہ|tiger چیتا'
    )
    add(
        'window کھڑکی|key چابی|eye آنکھ|nose ناک|table میز|class کلاس|degree ڈگری|website ویب سائٹ|video ویڈیو|letter چٹھی|watch گھڑی|idea تجویز',
        g='f',
    )
    add(
        'water پانی|food کھانا|internet انٹرنیٹ|cricket کرکٹ|football فٹ بال|hockey ہاکی|fever بخار|blood خون|homework ہوم ورک|money پیسہ|love پیار|time وقت|petrol پٹرول|gas گیس|soap صابن|traffic ٹریفک',
        mass=True,
    )
    add('electricity بجلی|hunger بھوک|sleep نیند|cough کھانسی|music موسیقی', g='f', mass=True)
    add(
        'guest مہمان|child بچہ|baby بچہ|engineer انجینئر|manager مینیجر|driver ڈرائیور|boss باس|pilot پائلٹ|actor اداکار|cook باورچی|tailor درزی|cousin کزن|interpreter ترجمان|player کھلاڑی',
        human=True,
    )
    add('nurse نرس|madam میڈم|bride دلہن', g='f', human=True)
    add(
        'ready تیار|afraid خوفزدہ|late لیٹ|tall لمبا/لمبی/لمبے|short چھوٹا/چھوٹی/چھوٹے|old پرانا/پرانی/پرانے|young جوان|clean صاف|dirty گندا/گندی/گندے|rich امیر|strong مضبوط|brave بہادر|heavy بھاری|expensive مہنگا/مہنگی/مہنگے|cheap سستا/سستی/سستے|blind نابینا|deaf بہرا/بہری/بہرے|sweet میٹھا/میٹھی/میٹھے|fresh تازہ|online آن لائن|empty خالی|lucky خوش قسمت|honest ایماندار|kind مہربان|big بڑا/بڑی/بڑے|small چھوٹا/چھوٹی/چھوٹے|hungry بھوکا/بھوکی/بھوکے|sleepy نیند میں|married شادی شدہ|open کھلا/کھلی/کھلے|sure یقینی|dead مردہ|alive زندہ|green سبز|golden سنہری',
        cat='ADJ',
    )
    add('september ستمبر|october اکتوبر|november نومبر', proper=True)
    for w, u in (('monday', 'پیر'), ('tuesday', 'منگل'), ('wednesday', 'بدھ')):
        o[w] = Lex('spelled:' + w, 'TIME', 'on ' + w.capitalize(), u + ' کو')
    for w in ('september', 'october', 'november'):
        o[w].en = w.capitalize()
    return o


SPELLED = _spelled()


RARE, MINE = 0.6, 1.4  # how much the bonus of a rare name and of a name added by the user counts


def spelled_words():
    """Names and words that people spell with letters, for the recogniser, and how common each of them is."""
    o = {}
    for words, weight in (
        (filter(str.isalpha, CITIES), RARE),
        (MORE_NAMES, RARE),
        (NAMES, 1),
        (SPELLED, 1),
        (MY_NAMES, MINE),
    ):
        o.update({re.sub('[^a-z]', '', w): weight for w in words})
    return {w: weight for w, weight in o.items() if len(w) > 2}


IRREG_PL.update(
    {
        'child': 'children',
        'tooth': 'teeth',
        'foot': 'feet',
        'key': 'keys',
        'baby': 'babies',
        'class': 'classes',
        'box': 'boxes',
        'watch': 'watches',
        'glass': 'glasses',
        'knife': 'knives',
    }
)
MASS |= {'fruit', 'homework'}
# 'book' + 'focus' is how the signer (and our avatar) shows studying
LV['study'] = (('study', 'studies', 'studied', 'studied', 'studying'), 'پڑھائی', 'f', 'gen')
