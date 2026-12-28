"""Offline speech: a Windows voice for English, a neural Piper voice for Urdu.

Audio is returned as base64 inside JSON, because download managers installed on many PCs grab .wav files that a page asks for.
"""

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / 'models' / 'voice' / 'ur_PK-aegis_female-medium.onnx'
# One PowerShell process stays open and speaks line by line into files. Starting it for each sentence would take a second.
WINDOWS_VOICE = r"""
[Console]::InputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | ? { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en*' } |
     sort { if ($_.VoiceInfo.Gender -eq 'Female') { 0 } else { 1 } } | select -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name); [Console]::Out.WriteLine('ready') } else { [Console]::Out.WriteLine('none'); exit }
while (($l = [Console]::In.ReadLine()) -ne $null) {
  $d = $l | ConvertFrom-Json
  try { $s.SetOutputToWaveFile($d.file); $s.Speak($d.text); $s.SetOutputToNull(); [Console]::Out.WriteLine('ok') }
  catch { $s.SetOutputToNull(); [Console]::Out.WriteLine('error') }
}
"""


def piper():
    """The Piper package. Newer versions carry another name."""
    try:
        import piper_tts as package
    except ImportError:
        import piper as package
    return package


class Speech:
    def __init__(self):
        self.lock = threading.Lock()
        self.process, self.has_english = None, sys.platform == 'win32'
        self.voice, self.has_urdu = None, None
        self.cache = {}

    def status(self):
        if self.has_urdu is None:
            try:
                piper()
                self.has_urdu = VOICE.exists()
            except ImportError:
                self.has_urdu = False
        return dict(english=bool(self.has_english), urdu=bool(self.has_urdu))

    def english(self, text):
        if self.process is None or self.process.poll() is not None:
            self.process = subprocess.Popen(
                ['powershell', '-NoProfile', '-NonInteractive', '-Command', WINDOWS_VOICE],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding='utf-8',
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            if self.process.stdout.readline().strip() != 'ready':
                self.has_english = False
                return None
        fd, path = tempfile.mkstemp(suffix='.wav')
        os.close(fd)
        try:
            self.process.stdin.write(json.dumps(dict(file=path, text=text)) + '\n')
            self.process.stdin.flush()
            return Path(path).read_bytes() if self.process.stdout.readline().strip() == 'ok' else None
        finally:
            os.unlink(path)

    def warm(self):
        """Load the Urdu voice before it is needed. The first sentence would otherwise wait several seconds."""
        with self.lock:
            if self.status()['urdu'] and self.voice is None:
                self.voice = piper().PiperVoice.load(str(VOICE))

    def urdu(self, text):
        if self.voice is None:
            self.voice = piper().PiperVoice.load(str(VOICE))
        b = io.BytesIO()
        with wave.open(b, 'wb') as w:
            self.voice.synthesize_wav(text, w)
        return b.getvalue()

    def say(self, text, language='en'):
        """{'audio': base64 WAV}, or None when this computer has no voice for the language."""
        text = text.replace('…', '').strip()
        if not text or not self.status()['urdu' if language == 'ur' else 'english']:
            return None
        with self.lock:
            key = (language, text)
            if key not in self.cache:
                sound = self.urdu(text) if language == 'ur' else self.english(text)
                if not sound:
                    return None
                self.cache[key] = base64.b64encode(sound).decode()
                while len(self.cache) > 60:
                    self.cache.pop(next(iter(self.cache)))
            return dict(audio=self.cache[key], type='audio/wav')

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait(5)
            self.process.stdout.close()
