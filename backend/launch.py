"""Starts the Bayaan AI server on this computer and opens it in the browser."""

import hashlib, json, socket, sys, threading, time, urllib.request, webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = hashlib.sha1(str(ROOT).lower().encode()).hexdigest()[:12]  # stands for this project folder
PORTS = (8000, 8001, 8002, 8003, 8004)  # the browser extension looks for the server on the same five


def health(port, wait=2):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=wait) as r:
            return json.load(r)
    except Exception:
        return None


def free(port):
    with socket.socket() as s:
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def this_copy(h):
    """Is the Bayaan AI that answered started from this folder? Another copy would show its own, perhaps older, page."""
    return h.get('copy') == COPY


def missing():
    """Files that have to be in the project folder before it can start."""
    p = ROOT / 'models' / 'recognizer.json'
    if not p.exists():
        return ['models/recognizer.json']
    need = ['models/' + n for n in json.loads(p.read_text(encoding='utf-8'))['networks']] + [
        'models/past.npz',
        'web/index.html',
        'web/app.js',
        'web/loading.js',
        'data/dictionary.json',
        'data/catalog.json',
    ]
    return [n for n in need if not (ROOT / n).exists()]


def open_when_ready(port):
    url = f'http://127.0.0.1:{port}/'
    for _ in range(400):
        if health(port):
            break
        time.sleep(0.25)
    webbrowser.open(url)  # the page shows by itself that the recogniser is still loading
    for _ in range(600):
        h = health(port, 5) or {}
        if h.get('ok'):
            print(
                f"Ready. The camera recogniser knows {h['signs']} signs.\nKeep this window open while you use Bayaan AI. Close it to stop.",
                flush=True,
            )
            return
        if h.get('error'):
            print('The camera recogniser could not start:', h['error'], flush=True)
            return
        time.sleep(0.5)


def main():
    gone = missing()
    if gone:
        print(
            'These project files are missing:',
            ', '.join(gone),
            '\nExtract the whole Bayaan AI zip again and start from there.',
        )
        return 1
    port, told = None, False
    for p in PORTS:
        h = None if free(p) else health(p)
        while h and str(h.get('version', '')).startswith('3') and not this_copy(h):
            if not told:
                print(
                    '\nAnother copy of Bayaan AI is still running in another black window.'
                    '\nPlease close that window. This copy then starts by itself.\n',
                    flush=True,
                )
                told = True
            time.sleep(1)
            h = None if free(p) else health(p)
        if free(p):
            port = port or p
            continue
        if h and str(h.get('version', '')).startswith('3'):
            url = f'http://127.0.0.1:{p}/'
            print('Bayaan AI is already running at', url)
            webbrowser.open(url)
            return 0
    if port is None:
        print('Ports 8000 to 8004 are all in use by other programs. Close one of them and start again.')
        return 1
    import uvicorn
    from .server import app

    print(f'Starting Bayaan AI at http://127.0.0.1:{port}/', flush=True)
    threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='warning', access_log=False)
    return 0


if __name__ == '__main__':
    sys.exit(main())
