"""Bayaan AI - local web server: pages, live recognition socket, uploads, translation, AI help and speech."""

import asyncio, json, os, re, struct, tempfile, threading, time, uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import catalog
from .ai import AI, STORE, space, likely
from .launch import COPY
from .speech import Speech
from .language.text_to_signs import to_signs
from .language.gloss_to_text import translate

ROOT = Path(__file__).resolve().parents[1]
VERSION = '3.2'
OWN = STORE.parent  # the signs and names of the user: a newer copy of the app finds them here
ST = {}
JOBS = {}


def load():
    try:
        t = time.time()
        from .engine.recognizer import Recognizer

        r = Recognizer(own=OWN)
        ST['ai'].rec = r
        from .engine.tracker import Tracker
        import numpy as np

        # one warm tracker waits for the first camera
        w = Tracker()
        w(np.zeros((480, 640, 3), np.uint8))
        ST['spare'] = w
        ST['rec'] = r
        if r.user.forgotten():  # new networks, or another computer: train the signs of the user again
            r.user.start()
        ST['load_seconds'] = round(time.time() - t, 1)
    except Exception as e:
        ST['error'] = f'{type(e).__name__}: {e}'
        print('Recogniser failed to load:', ST['error'], flush=True)
    try:
        ST['speech'].warm()
    except Exception as e:
        print('Urdu voice failed to load:', e, flush=True)


@asynccontextmanager
async def life(app):
    ST['ai'] = AI()
    ST['speech'] = Speech()
    threading.Thread(target=load, daemon=True).start()
    yield
    for c in list(ST.get('live', ())):
        c.close()
    ST['speech'].close()


app = FastAPI(title='Bayaan AI', version=VERSION, lifespan=life, docs_url=None, redoc_url=None)


def rec():
    if 'rec' not in ST:
        raise HTTPException(503, ST.get('error') or 'The recogniser is still loading. Try again in a few seconds.')
    return ST['rec']


def local(origin):
    """Only our own pages and browser extensions may use the server, never other websites."""
    if not origin:
        return True
    u = urlparse(origin)
    return u.scheme in ('chrome-extension', 'moz-extension') or u.hostname in ('127.0.0.1', 'localhost', '::1')


@app.middleware('http')
async def guard(req: Request, go):
    if not local(req.headers.get('origin')):
        return JSONResponse({'detail': 'This server only answers the Bayaan AI page and extension.'}, 403)
    # the browser asks each time, so an updated project never mixes with old files
    r = await go(req)
    r.headers['X-Content-Type-Options'] = 'nosniff'
    r.headers['Cache-Control'] = 'no-cache'
    o = req.headers.get('origin')
    if o:
        r.headers['Access-Control-Allow-Origin'] = o
    return r


@app.get('/health')
def health():
    r = ST.get('rec')
    return dict(
        app='Bayaan AI',
        ok='rec' in ST,
        version=VERSION,
        copy=COPY,
        error=ST.get('error'),
        signs=len(r.labels) if r else 0,
        everyday=len(r.everyday) if r else 0,
        mode=r.mode if r else None,
        ai=ST['ai'].status(),
        speech=ST['speech'].status(),
    )


@app.get('/api/vocabulary')
def vocabulary():
    r = ST.get('rec')
    mine, names = (r.user.listing(), r.user_names.listing()) if r else ([], [])
    return dict(signs=catalog.entries(), mine=mine, names=names, setup=catalog.setup())


@app.get('/api/accuracy')
def accuracy():
    return catalog.report()


@app.post('/api/text-to-signs')
async def text_to_signs(req: Request):
    d = await req.json()
    t = str(d.get('text', ''))[:600]
    if not t.strip():
        raise HTTPException(400, 'Please type or say something first.')
    return to_signs(
        t,
        'full' if d.get('style') == 'full' else 'natural',
        d.get('language') if d.get('language') in ('en', 'ur', 'roman') else None,
    )


@app.post('/api/signs-to-text')
async def signs_to_text(req: Request):
    d = await req.json()
    g = [str(x)[:60] for x in d.get('signs', [])][:60]
    return translate(g, 'f' if d.get('speaker') == 'f' else 'm')


@app.post('/api/mode')
async def mode(req: Request):
    d = await req.json()
    m = d.get('mode')
    r = rec()
    if m not in ('everyday', 'full', 'spelling', 'custom'):
        raise HTTPException(400, 'Unknown vocabulary mode.')
    r.set_mode(m, [str(x) for x in d.get('signs', [])])
    return dict(mode=r.mode)


# ---- signs and sentences of the user
def taught():
    """What the user has taught, and how far the training is."""
    user = rec().user
    job = {k: v for k, v in user.job.items() if k != 'stop'}
    check = {k: v for k, v in ((user.saved or {}).get('check') or {}).items() if k in ('tests', 'taken')}
    return dict(mine=user.listing(), job=job, waiting=user.waiting(), check=check or None)


@app.get('/api/teach')
def teach():
    return taught()


@app.post('/api/teach/{do}')
def training(do: str):
    if do == 'stop':
        rec().user.stop()
    elif do == 'train':
        try:
            rec().user.start()
        except ValueError as e:
            raise HTTPException(400, str(e))
    else:
        raise HTTPException(404)
    return taught()


@app.delete('/api/my-signs/{name}')
def forget(name: str):
    rec().user.remove(name)
    return taught()


@app.delete('/api/my-signs/{name}/{take}')
def forget_take(name: str, take: str):
    rec().user.drop_take(name, take)
    return taught()


@app.post('/api/names')
async def add_name(req: Request):
    """A name that should be recognised when it is spelled with letters."""
    d = await req.json()
    try:
        rec().user_names.add(d.get('name', ''), d.get('urdu', ''))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return dict(names=rec().user_names.listing())


@app.delete('/api/names/{name}')
def remove_name(name: str):
    rec().user_names.remove(name.lower())
    return dict(names=rec().user_names.listing())


# ---- AI help
@app.get('/api/ai')
def ai_status():
    return ST['ai'].status()


@app.post('/api/ai')
async def ai_settings(req: Request):
    d = await req.json()
    k = d.get('key')
    if k is not None:
        k = str(k).strip()
        if k and not re.fullmatch(r'sk-ant-[\w-]{20,}', k):
            raise HTTPException(400, 'This does not look like a Claude API key. It starts with sk-ant-.')
    return ST['ai'].save(
        enabled=bool(d['enabled']) if 'enabled' in d else None, auto=bool(d['auto']) if 'auto' in d else None, key=k
    )


@app.post('/api/ai/test')
async def ai_test():
    return await asyncio.to_thread(ST['ai'].test)


# ---- speech
@app.post('/api/speak')
async def speak(req: Request):
    d = await req.json()
    r = await asyncio.to_thread(
        ST['speech'].say, str(d.get('text', ''))[:400], 'ur' if d.get('language') == 'ur' else 'en'
    )
    if r is None:
        raise HTTPException(501, 'No offline voice for this language on this computer.')
    return r


# ---- video files
MAX = 250 << 20


@app.post('/api/video')
async def video(req: Request, kind: str = 'sentence', name: str = 'video.mp4'):
    """kind: 'sentence', 'word', or 'teach' (find the movements in it, but do not read them)"""
    r = rec()
    ext = Path(name).suffix.lower()
    if ext not in ('.mp4', '.webm', '.mov', '.avi', '.mkv', '.m4v'):
        raise HTTPException(400, 'Please choose an MP4, WebM, MOV, AVI or MKV video.')
    fd, p = tempfile.mkstemp(suffix=ext, prefix='bayaan-')
    n = 0
    with os.fdopen(fd, 'wb') as f:
        async for c in req.stream():
            n += len(c)
            if n > MAX:
                break
            f.write(c)
    if n > MAX or n < 1000:
        os.unlink(p)
        raise HTTPException(400, 'The video is larger than 250 MB.' if n > MAX else 'The video file is empty.')
    return start_job(p, kind, True)


def start_job(path, kind, remove):
    j = uuid.uuid4().hex[:10]
    JOBS[j] = dict(state='tracking', progress=0.0)
    for k in list(JOBS)[:-8]:
        JOBS.pop(k, None)
    threading.Thread(target=run_job, args=(j, path, kind, remove), daemon=True).start()
    return dict(job=j)


def run_job(j, path, kind, remove):
    J = JOBS[j]
    try:
        from .engine.landmarks import canonical
        from .engine.tracker import track_video

        r = rec()
        t0 = time.time()
        P, H, W, asp, fps, F = track_video(str(path), progress=lambda v: J.update(progress=round(v, 3)))
        J.update(state='reading', progress=1.0)
        c = canonical(P, H, W, asp)
        if c is None:
            raise ValueError('No person was found in this video. Head, shoulders and hands should be visible.')
        J['review'] = dict(frames=F, seconds=len(P) / fps, clip=c, fps=fps, box=space(P, asp), kind=kind)
        found = pieces(c, fps) if kind == 'teach' else words_of(r, J['review'])
        J.update(state='done', seconds=round(len(P) / fps, 1), took=round(time.time() - t0, 1), **found)
    except Exception as e:
        J.update(state='failed', message=str(e) if isinstance(e, ValueError) else f'{type(e).__name__}: {e}')
    finally:
        if remove:
            try:
                os.unlink(path)
            except OSError:
                pass


def words_of(r, review):
    """Reads a video whose hands have been followed already."""
    from .live import Live, render

    c, fps = review['clip'], review['fps']
    V = type('V', (), {'rec': r, 'word': Live.word})()
    if review['kind'] == 'word':
        x = r.word(c, fps, 5)
        w = [Live.word(V, dict(x[0], alternatives=[(q['label'], q['confidence']) for q in x[1:4]]))] if x else []
    else:
        w = [Live.word(V, x) for x in r.video(c, fps)]
    for q in w:
        if 'start' in q:
            q['from'] = round(q.pop('start') / fps, 2)
            q['to'] = round(q.pop('end') / fps, 2)
    return dict(words=w, **render(w))


def pieces(clip, fps):
    """The movements in a video that is used for teaching. The hands rest between them."""
    from .engine.own import movements

    return dict(parts=[dict(start=round(a, 2), end=round(b, 2)) for a, b, _ in movements(clip, fps, pause=0.6)])


def reviewed(j):
    if j not in JOBS or 'review' not in JOBS[j]:
        raise HTTPException(404, 'This result is no longer available. Please choose the video again.')
    return JOBS[j]['review']


@app.get('/api/video/{j}')
def job(j: str):
    if j not in JOBS:
        raise HTTPException(404, 'This result is no longer available.')
    return {k: v for k, v in JOBS[j].items() if k != 'review'}


@app.post('/api/video/{j}/again')
async def read_again(j: str):
    """The same video, read with what the app has learned since."""
    k = reviewed(j)
    JOBS[j].update(await asyncio.to_thread(words_of, rec(), k))
    return job(j)


@app.post('/api/video/{j}/learn')
async def learn_from_video(j: str, req: Request):
    """Pieces of a video become recordings.

    label                              the piece shows this dictionary sign: compare with it from now on
    name, urdu, kind, known            keep the pieces for the training (page "Teach")
    parts: [[from, to], ...]           in seconds
    """
    from .engine.landmarks import part, resting
    from .language.gloss_to_text import single_en, single_ur
    from .language.lexicon import lex
    from .live import FITS

    k, r, d = reviewed(j), rec(), await req.json()
    fps, last = k['fps'], len(k['clip']['pose'])
    label, known = str(d.get('label') or d.get('name') or ''), bool(d.get('known') or d.get('label'))
    if known and label not in r.labels:
        raise HTTPException(400, 'This sign is not in the dictionary.')

    def work():
        kept, problems = 0, []
        if k['clip'].get('rest') is None:  # a short piece does not show where the hands rest, the whole video does
            k['clip']['rest'] = resting(k['clip'], fps)
        for a, b in list(d.get('parts') or [[0, k['seconds']]])[:12]:
            clip = part(k['clip'], max(0, int(float(a) * fps)), min(last, int(float(b) * fps) + 1))
            if d.get('label'):
                if not d.get('sure') and r.likeness(clip, fps).get(label, 0) < FITS:
                    return dict(doubt=True)
                r.user.add(label, clip, fps, single_en(lex(label)), single_ur(lex(label)))
                kept += 1
                continue
            english, urdu = str(d.get('english') or label)[:60], str(d.get('urdu') or '')[:60]
            try:
                r.user.add_take(label, clip, fps, english, urdu, d.get('kind'), known, 'video')
                kept += 1
            except ValueError as e:
                problems.append(str(e))
        return dict(kept=kept, problems=problems, **taught())

    return await asyncio.to_thread(work)


@app.post('/api/video/{j}/ai')
async def job_ai(j: str):
    k = reviewed(j)
    r = await asyncio.to_thread(
        lambda: ST['ai'].recognise(k['frames'], (), likely(rec(), k['clip'], k['fps']), k['box'], k['seconds'])
    )
    if r.get('ok') and r.get('signs'):
        r['text'] = translate(r['signs'])
    return r


@app.get('/api/samples')
def samples():
    p = ROOT / 'data' / 'samples.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else []


@app.post('/api/samples/{name}')
def sample(name: str, kind: str = 'sentence'):
    s = next((x for x in samples() if x['file'] == name), None)
    p = ROOT / 'samples' / name
    if not s or not p.exists():
        raise HTTPException(404, 'This sample video is not in the samples folder.')
    rec()
    return start_job(p, s.get('kind', kind), False)


# ---- live recognition
@app.websocket('/ws/live')
async def live(ws: WebSocket):
    if not local(ws.headers.get('origin')):
        await ws.close(1008)
        return
    await ws.accept()
    loop = asyncio.get_running_loop()
    out = asyncio.Queue(200)

    def emit(m):
        def put():
            if out.full():
                if m['type'] in ('track', 'preview'):
                    return
                out.get_nowait()
            out.put_nowait(m)

        try:
            loop.call_soon_threadsafe(put)
        except RuntimeError:
            pass

    async def sender():
        while True:
            await ws.send_text(
                json.dumps(
                    await out.get(), ensure_ascii=False, default=lambda o: o.item() if hasattr(o, 'item') else str(o)
                )
            )

    task = asyncio.create_task(sender())
    s = None
    try:
        while 'rec' not in ST:
            await ws.send_text(json.dumps(dict(type='state', state='loading', message=ST.get('error'))))
            if ST.get('error'):
                return
            await asyncio.sleep(0.5)
        from .engine.tracker import Tracker
        from .live import Live

        s = await asyncio.to_thread(lambda: Live(ST['rec'], ST.pop('spare', None) or Tracker(), emit, ST['ai']))
        ST.setdefault('live', set()).add(s)
        s.auto_ai = ST['ai'].status()['auto'] and ST['ai'].status()['ready']
        emit(dict(type='state', state='ready', mode=ST['rec'].mode))
        t0 = None
        while True:
            m = await ws.receive()
            if m['type'] == 'websocket.disconnect':
                break
            b = m.get('bytes')
            if b:  # 8-byte time in milliseconds + JPEG
                if 200 < len(b) < 4_000_000:
                    t = struct.unpack('<d', b[:8])[0] / 1000
                    s.push(b[8:], t)
            elif m.get('text'):
                try:
                    d = json.loads(m['text'])
                except ValueError:
                    continue
                if d.get('type') == 'ping':
                    emit(dict(type='pong', t=d.get('t')))
                elif d.get('type') == 'frame' and isinstance(d.get('data'), str):  # base64 frames from the extension
                    import base64

                    s.push(base64.b64decode(d['data'].split(',')[-1]), float(d.get('t', 0)) / 1000 or None)
                else:
                    s.command(d)
    except WebSocketDisconnect:
        pass
    finally:
        task.cancel()
        if s:
            ST['live'].discard(s)
            await asyncio.to_thread(s.close)


app.mount('/samples', StaticFiles(directory=ROOT / 'samples', check_dir=False), name='samples')


@app.get('/')
def home():
    return FileResponse(ROOT / 'web' / 'index.html')


app.mount('/', StaticFiles(directory=ROOT / 'web', check_dir=False), name='web')
