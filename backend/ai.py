"""AI second opinion for signs the local model is not sure about (Claude, through the official Anthropic SDK).

A language model cannot be "trained" by sending it videos, so every request carries what it needs: the whole frame sequence
of the unclear sign, plus reference frames of the dictionary signs the local model finds most similar. The answer has to
follow a fixed JSON format and may only use signs from our dictionary. Nothing is sent unless the user switched AI help on.
"""

import base64, json, os, threading
from pathlib import Path
import cv2, numpy as np
from .language.lexicon import dictionary, lex
from .language.gloss_to_text import single_en

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'claude-opus-5-6'
# outside the project, so a key never ends up in the submitted zip
STORE = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'BayaanAI' / 'bayaan-ai.json'
SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['signs', 'english', 'urdu', 'confidence', 'reason'],
    'properties': {
        'signs': {
            'type': 'array',
            'items': {'type': 'string'},
            'description': 'Dictionary labels in signing order, exactly as listed. Empty when nothing fits.',
        },
        'english': {'type': 'string', 'description': 'What the person said, in simple English. Empty when unsure.'},
        'urdu': {'type': 'string', 'description': 'The same in Urdu script. Empty when unsure.'},
        'confidence': {'type': 'string', 'enum': ['high', 'medium', 'low']},
        'reason': {
            'type': 'string',
            'description': 'One short sentence: which hand shape, place and movement decided it.',
        },
    },
}
SYSTEM = """You help a Pakistani Sign Language (PSL) translator. Its own recogniser was not sure about a recording, and you give a second opinion.

You get reference strips: each shows one dictionary sign as six frames, left to right in time. Then you get the recording as one or more numbered frame sheets, read left to right, top to bottom.

Compare hand shape, palm direction, place on the body, movement and whether one or two hands are used. The camera image may or may not be mirrored, so do not use left or right as evidence. A recording can hold one sign or a short sentence.

Answer with labels from the dictionary list only, spelled exactly as listed. References are the likeliest candidates, but any listed label is allowed. If the recording shows no sign, or nothing fits, return an empty list and say why. A wrong word misleads a deaf person's listener, so say "low" when you are not sure.

Dictionary labels:
"""
LEVEL = {'high': 0.9, 'medium': 0.65, 'low': 0.35}


def space(P, aspect):
    """The signing space of a recording: centre x, centre y and half its size, measured in picture heights."""
    P = np.asarray(P)
    ok = (P[:, 11, 3] > 0.3) & (P[:, 12, 3] > 0.3)
    if not ok.any():
        return None
    a, b = P[ok, 11, :2], P[ok, 12, :2]
    c = np.median((a + b) / 2, 0)
    r = 1.25 * float(np.median(np.hypot((a[:, 0] - b[:, 0]) * aspect, a[:, 1] - b[:, 1])))
    return None if r < 0.05 else (float(c[0] * aspect), float(c[1] - 0.12 * r), r)


def crop(f, box):
    """Cut the signing space out of a picture, framed like the reference strips."""
    h, w = f.shape[:2]
    if not box:
        return f
    x, y, r = (int(round(v * h)) for v in box)
    x0, y0, x1, y1 = x - r, y - r, x + r, y + r
    p = [max(0, -y0), max(0, y1 - h), max(0, -x0), max(0, x1 - w)]
    if any(p):
        f = cv2.copyMakeBorder(f, *p, cv2.BORDER_CONSTANT, value=(40, 40, 40))
    return f[y0 + p[0] : y1 + p[0], x0 + p[2] : x1 + p[2]]


def likely(rec, clip, fps, n=12, **side):
    """Signs worth showing to the AI: the local model's best guesses for the whole recording and for its parts."""
    w = [x['label'] for x in rec.word(clip, fps, 8, equal=True, **side)]
    p = [
        l
        for x in rec.sentence(clip, fps, sure=False, **side)
        for l in [x['label']] + [a[0] for a in x['alternatives'][:3]]
    ]
    o = w[:6] + p if len(clip['pose']) < 2.4 * fps else p + w[:3]
    return [l for l in dict.fromkeys(o) if not l.startswith(('my:', '<'))][:n]


def picture(f):
    return cv2.imdecode(np.frombuffer(f, np.uint8), cv2.IMREAD_COLOR) if isinstance(f, (bytes, bytearray)) else f


def sheet(frames, cols=4, height=300, number=True):
    """Frames -> one contact sheet image (JPEG bytes)."""
    c = []
    for i, f in enumerate(frames):
        h, w = f.shape[:2]
        f = cv2.resize(f, (max(1, int(w * height / h)), height), interpolation=cv2.INTER_AREA)
        if number:
            cv2.putText(f, str(i + 1), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(f, str(i + 1), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
        c.append(f)
    w = max(f.shape[1] for f in c)
    rows = []
    for i in range(0, len(c), cols):
        r = [cv2.copyMakeBorder(f, 0, 4, 0, w - f.shape[1] + 4, cv2.BORDER_CONSTANT) for f in c[i : i + cols]]
        r += [np.zeros_like(r[0])] * (cols - len(r))
        rows.append(np.hstack(r))
    return cv2.imencode('.jpg', np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()


def pick(frames, n):
    """n evenly spaced frames."""
    return [frames[int(i)] for i in np.linspace(0, len(frames) - 1, min(n, len(frames)))]


def image(b):
    return {
        'type': 'image',
        'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': base64.b64encode(b).decode()},
    }


class AI:
    def __init__(self, rec=None):
        self.rec = rec
        self.lock = threading.Lock()
        self.d = {'enabled': False, 'auto': False}
        try:
            self.d.update(json.loads(STORE.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            pass
        self.last = None
        self.used = 0

    # ---- settings
    def save(self, **k):
        self.d.update({a: b for a, b in k.items() if b is not None})
        if k.get('key') == '':
            self.d.pop('key', None)
        STORE.parent.mkdir(parents=True, exist_ok=True)
        STORE.write_text(json.dumps(self.d), encoding='utf-8')
        return self.status()

    def status(self):
        try:
            import anthropic

            sdk = anthropic.__version__
        except ImportError:
            sdk = None
        src = (
            'saved key'
            if self.d.get('key')
            else (
                'environment key'
                if os.environ.get('ANTHROPIC_API_KEY') or os.environ.get('ANTHROPIC_AUTH_TOKEN')
                else (
                    'sign-in'
                    if (Path.home() / '.config' / 'anthropic').exists()
                    or (Path(os.environ.get('APPDATA', '')) / 'Anthropic').exists()
                    else None
                )
            )
        )
        return dict(
            installed=bool(sdk),
            sdk=sdk,
            credentials=src,
            enabled=bool(self.d.get('enabled')),
            auto=bool(self.d.get('auto')),
            ready=bool(sdk and src and self.d.get('enabled')),
            model=MODEL,
            requests=self.used,
            last=self.last,
        )

    def client(self):
        import anthropic

        return anthropic.Anthropic(
            timeout=90, max_retries=1, **({'api_key': self.d['key']} if self.d.get('key') else {})
        )

    def guard(self, f):
        """Run an API call and turn every failure into a sentence the user can act on."""
        try:
            import anthropic
        except ImportError:
            return dict(ok=False, message='The AI package is not installed. Run run_windows.bat again to install it.')
        try:
            return f(anthropic)
        except anthropic.AuthenticationError:
            m = 'The AI account did not accept the key. Check it in Settings.'
        except anthropic.PermissionDeniedError:
            m = 'This AI key is not allowed to use the model.'
        except anthropic.NotFoundError:
            m = 'The AI model is not available for this account.'
        except anthropic.RateLimitError:
            m = 'The AI service is busy or your limit is reached. Try again in a minute.'
        except anthropic.APITimeoutError:
            m = 'The AI service took too long to answer.'
        except anthropic.APIConnectionError:
            m = 'No connection to the AI service. Check the internet.'
        except anthropic.APIStatusError as e:
            b = e.body.get('error') if isinstance(e.body, dict) else None
            b = b.get('message') if isinstance(b, dict) else None
            m = (
                'The AI service is overloaded. Try again in a minute.'
                if e.status_code in (503, 529)
                else f'The AI service returned an error ({e.status_code}): {b or e.message}'
            )
        except json.JSONDecodeError:
            m = 'The AI answer could not be used: the answer had the wrong format'
        except (ValueError, TypeError, KeyError, StopIteration, anthropic.AnthropicError) as e:
            m = f'The AI answer could not be used: {e}'
        self.last = m
        return dict(ok=False, message=m)

    def test(self):
        """Free call that checks the account."""

        def go(_):
            m = [x.id for x in self.client().models.list(limit=20)]
            self.last = None
            return dict(
                ok=True,
                message=(
                    'Connected.' if MODEL in m or not m else f'Connected, but {MODEL} is not listed for this account.'
                ),
            )

        return self.guard(go)

    # ---- recognition
    def reference(self, label):
        from .catalog import sprite

        p = sprite(label)
        return p.read_bytes() if p and p.exists() else None

    def request(self, frames, candidates, context=(), box=None, seconds=None):
        """The Messages API request for one recording (separate from sending, so tests can check it)."""
        name = lambda l: (
            l if single_en(lex(l)).lower().strip(' .?!') == l.replace('-', ' ') else f'{l} = {single_en(lex(l))}'
        )
        system = [
            {
                'type': 'text',
                'text': SYSTEM + '\n'.join(map(name, self.labels())),
                'cache_control': {'type': 'ephemeral'},
            }
        ]
        c = []
        for l in candidates:
            b = self.reference(l)
            if b:
                c += [{'type': 'text', 'text': f'Reference: {l}'}, image(b)]
        # about 8 pictures for every second
        f = [crop(picture(q), box) for q in pick(frames, int(np.clip((seconds or len(frames) / 12) * 8, 8, 48)))]
        for i in range(0, len(f), 12):
            c += [
                {'type': 'text', 'text': f'Recording, frames {i+1} to {min(i+12,len(f))} of {len(f)}:'},
                image(sheet(f[i : i + 12])),
            ]
        c.append(
            {
                'type': 'text',
                'text': (
                    'Signs recognised just before this recording: ' + ', '.join(context) + '. ' if context else ''
                )
                + 'Which sign or signs does the recording show?',
            }
        )
        return dict(
            model=MODEL,
            max_tokens=8000,
            system=system,
            messages=[{'role': 'user', 'content': c}],
            output_config={'effort': 'medium', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            betas=['server-side-fallback-2026-07-01'],
            fallbacks='default',
        )

    def labels(self):
        return self.rec.labels if self.rec else [l for l in dictionary() if l != 'hour']

    def recognise(self, frames, context=(), candidates=None, box=None, seconds=None):
        if not self.d.get('enabled'):
            return dict(ok=False, message='AI help is switched off. You can turn it on in Settings.')
        if not frames:
            return dict(ok=False, message='There are no frames to send.')

        def go(anthropic):
            q = self.request(frames, list(candidates or ())[:12], list(context)[-6:], box, seconds)
            with self.lock:
                r = self.client().beta.messages.create(**q)
                self.used += 1
            if r.stop_reason != 'end_turn':
                raise ValueError(
                    {
                        'refusal': 'the request was declined',
                        'max_tokens': 'the answer was cut off',
                        'schema_enforcement_failed': 'the answer had the wrong format',
                    }.get(r.stop_reason, str(r.stop_reason))
                )
            d = json.loads(next(b.text for b in r.content if b.type == 'text'))
            V = set(self.labels())
            g = [l for l in d['signs'] if l in V][:12]
            self.last = None
            return dict(
                ok=True,
                signs=g,
                english=d['english'],
                urdu=d['urdu'],
                confidence=LEVEL.get(d['confidence'], 0.35),
                level=d['confidence'],
                reason=d['reason'],
                dropped=[l for l in d['signs'] if l not in V],
                tokens=dict(input=r.usage.input_tokens, output=r.usage.output_tokens),
            )

        return self.guard(go)
