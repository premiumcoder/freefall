"""Push-to-talk commands. No screen reads, task text injection or shell commands from speech."""
from __future__ import annotations

import asyncio
import base64
import ctypes as c
from ctypes import wintypes as w
from dataclasses import dataclass
import io
import os
from pathlib import Path
import subprocess
import threading
import time
import unicodedata
import wave

from brain_settings import clean_environment
from command_audio import prepare, level, taught_match
from voice_input import RATE, VoiceChoice, record_pcm, transcribe_pcm, validate_recording
from windows_shell import _api

WINDOWS = "Windows Speech · English (offline)"
TALK_KEY = 0x77  # F8
BROWSERS = frozenset({"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"})
OPEN = {"open calculator": "calc.exe", "open notepad": "notepad.exe"}
MEDIA = {"volume up": 0xAF, "volume down": 0xAE}
CHORDS = {
    "next tab": (0x11, 0x09), "previous tab": (0x11, 0x10, 0x09),
    "new tab": (0x11, 0x54), "find": (0x11, 0x46),
    "zoom in": (0x11, 0xBB), "zoom out": (0x11, 0xBD),
    "go back": (0x12, 0x25), "go forward": (0x12, 0x27),
}
SCROLL = {"scroll down": -360, "scroll up": 360}
PHRASES = (*OPEN, *MEDIA, *CHORDS, *SCROLL, "stop listening", "cancel")
CHECKS = ("testing", "hi", "hello", "can you hear me", "did you hear my voice",
          "can you hear my voice", "microphone test", "mic check")
VARIANTS = {"open note pad": "open notepad", "start notepad": "open notepad",
            "start calculator": "open calculator", "launch notepad": "open notepad"}
GRAMMAR = (*PHRASES, *CHECKS, *VARIANTS)
HOLD_SECONDS = 15
ALIASES = {
    "အသံတိုးပါ": "volume up", "အသံမြှင့်ပေးပါ": "volume up",
    "အသံလျှော့ပါ": "volume down", "အသံလျှော့ပေးပါ": "volume down",
    "ဂဏန်းပေါင်းစက်ဖွင့်ပေးပါ": "open calculator", "ဂဏန်းတွက်စက်ဖွင့်ပါ": "open calculator",
    "calculatorဖွင့်ပေးပါ": "open calculator", "notepadဖွင့်ပေးပါ": "open notepad",
    "မှတ်စုစာအုပ်ဖွင့်ပေးပါ": "open notepad",
    "အောက်ကိုဆွဲပေးပါ": "scroll down", "အောက်ကိုဆွဲပါ": "scroll down",
    "အပေါ်ကိုဆွဲပေးပါ": "scroll up", "အပေါ်ကိုဆွဲပါ": "scroll up",
    "နောက်tab": "next tab", "အရင်tab": "previous tab",
    "နောက်တက်ဘ်": "next tab", "အရင်တက်ဘ်": "previous tab",
    "tabအသစ်ဖွင့်ပေးပါ": "new tab", "ချဲ့ပေးပါ": "zoom in", "ချုံ့ပေးပါ": "zoom out",
    "နောက်ပြန်သွားပါ": "go back", "ရှေ့ဆက်သွားပါ": "go forward",
    "ဒီစာမျက်နှာမှာရှာပါ": "find", "ရပ်ပါ": "stop listening", "ရပ်လိုက်ပါ": "stop listening",
}
ALIASES = {unicodedata.normalize("NFC", k): v for k, v in ALIASES.items()}


class TalkError(Exception):
    """Fixed, displayable feedback only. Never surface provider text."""


@dataclass(frozen=True)
class Target:
    hwnd: int
    pid: int
    name: str


def command_for(text: str, name: str) -> str | None:
    """Whole phrases only. Use Freefall's instant grammar for browser/navigation intents."""
    from freefall import instant
    from freefall.audio.utterance import is_stop
    if not text or len(text) > 160 or not text.isprintable():
        return None
    phrase = " ".join(unicodedata.normalize("NFC", text).casefold().split()).rstrip(".!။ ")
    phrase = VARIANTS.get(phrase, phrase)
    if phrase.rstrip("?") in CHECKS or phrase.replace(" ", "") in ("ကြားလား", "ကြားရလား", "ငါပြောတာကြားလား", "အသံကြားရလား"):
        return "mic check"
    phrase = ALIASES.get(phrase.replace(" ", ""), phrase)
    if phrase == "stop listening" or is_stop(phrase):
        return "stop listening" if phrase != "cancel" else "cancel"
    if phrase in OPEN or phrase in MEDIA:
        return phrase
    if phrase not in CHORDS and phrase not in SCROLL:
        return None
    match = instant.match(phrase, app=name, platform="windows")
    if match is None:
        return None
    if name in BROWSERS:
        return phrase
    if name == "notepad.exe" and phrase in (*SCROLL, "zoom in", "zoom out"):
        return phrase
    return None


def system_folder():
    buf = c.create_unicode_buffer(32768)
    n = _api(c.WinDLL("kernel32"), "GetSystemDirectoryW", w.UINT, w.LPWSTR, w.UINT)(buf, len(buf))
    if not 0 < n < len(buf):
        raise TalkError("Windows system folder unavailable.")
    return Path(buf.value)


# Static program, fixed English grammar. Only in-memory WAV data goes to stdin.
# No interpolation of any user text, no profile, no downloaded modules.
_SPEECH = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$r = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
     Where-Object { $_.Culture.TwoLetterISOLanguageName -eq 'en' } | Select-Object -First 1
if ($null -eq $r) { exit 20 }
$engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($r)
try {
    $builder = [System.Speech.Recognition.GrammarBuilder]::new()
    $builder.Culture = $r.Culture
    $options = [System.Speech.Recognition.Choices]::new()
    $options.Add([string[]]@(__PHRASES__))
    $builder.Append($options)
    $engine.LoadGrammar([System.Speech.Recognition.Grammar]::new($builder))
    $raw = [Console]::In.ReadToEnd()
    if (!$raw) { [Console]::WriteLine('ready'); exit 0 }
    $stream = [IO.MemoryStream]::new([Convert]::FromBase64String($raw))
    $engine.SetInputToWaveStream($stream)
    $engine.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(850)
    $engine.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromMilliseconds(1000)
    $result = $engine.Recognize()
    if ($null -eq $result) { exit 21 }
    if ($result.Confidence -lt 0.70) { exit 22 }
    $second = $engine.Recognize()
    if ($null -ne $second -and ($second.Text -ne $result.Text -or $second.Confidence -lt 0.70 -or $null -ne $engine.Recognize())) { exit 23 }
    [Console]::WriteLine($result.Text)
} finally { $engine.Dispose() }
""".replace("__PHRASES__", ",".join("'" + p + "'" for p in GRAMMAR))


def windows_speech(pcm=None):
    data = b""
    if pcm is not None:
        validate_recording(pcm)
        stream = io.BytesIO()
        with wave.open(stream, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", ""))
            wav.writeframes(pcm)
        data = base64.b64encode(stream.getvalue())
    exe = system_folder() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", _SPEECH],
                            shell=False, input=data, capture_output=True, timeout=15,
                            env=clean_environment(os.environ), creationflags=0x08000000)
    word = result.stdout.decode("ascii", "replace").strip().lower()
    if result.returncode == 20:
        raise TalkError("English speech recognizer missing. Install English Speech in Windows language options or use Local Whisper.")
    if result.returncode == 21:
        raise TalkError("Audio detected. No phrase matched. Try Teach phrase.")
    if result.returncode == 22:
        raise TalkError("Audio detected. Low confidence. Try Teach phrase.")
    if result.returncode == 23:
        raise TalkError("Several phrases heard. Say just one command.")
    if result.returncode or word not in (("ready",) if pcm is None else GRAMMAR):
        raise TalkError("Windows Speech unavailable. Check the English speech pack or choose Local Whisper.")
    return word


def key_down(vk):
    return bool(_api(c.WinDLL("user32"), "GetAsyncKeyState", c.c_short, c.c_int)(vk) & 0x8000)


def foreground():
    user, kernel = c.WinDLL("user32"), c.WinDLL("kernel32")
    hwnd = _api(user, "GetForegroundWindow", w.HWND)()
    pid = w.DWORD()
    if not hwnd or not _api(user, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))(hwnd, c.byref(pid)):
        return None
    handle = _api(kernel, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)(0x1000, False, pid.value)
    if not handle:
        return None
    try:
        buf, n = c.create_unicode_buffer(32768), w.DWORD(32768)
        if _api(kernel, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR,
                c.POINTER(w.DWORD))(handle, 0, buf, c.byref(n)):
            return Target(hwnd, pid.value, Path(buf.value).name.lower())
    finally:
        _api(kernel, "CloseHandle", w.BOOL, w.HANDLE)(handle)
    return None


class Mouse(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Keyboard(c.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Payload(c.Union):
    _fields_ = [("mouse", Mouse), ("key", Keyboard)]


class Input(c.Structure):
    _fields_ = [("kind", w.DWORD), ("event", Payload)]


def input_batch(command):
    if command in SCROLL:
        return [Input(0, Payload(mouse=Mouse(0, 0, SCROLL[command] & 0xFFFFFFFF, 0x800, 0, 0)))]
    keys = (MEDIA[command],) if command in MEDIA else CHORDS[command]
    return [Input(1, Payload(key=Keyboard(vk, 0, flag | int(vk in (0x25, 0x27, 0xAE, 0xAF)), 0, 0)))
            for flag, seq in ((0, keys), (2, reversed(keys))) for vk in seq]


def execute(command, target):
    if not target or command_for(command, target.name) != command or command in ("stop listening", "cancel", "mic check"):
        raise TalkError("Unsupported command or app. Try Chrome, Edge or Notepad.")
    user = c.WinDLL("user32")
    if command in SCROLL:
        point = w.POINT()
        if not _api(user, "GetCursorPos", w.BOOL, c.POINTER(w.POINT))(c.byref(point)):
            raise TalkError("Pointer unavailable.")
        over = _api(user, "WindowFromPoint", w.HWND, w.POINT)(point)
        if not over or _api(user, "GetAncestor", w.HWND, w.HWND, w.UINT)(over, 2) != target.hwnd:
            raise TalkError("Place the pointer over the active document first.")
    if target != foreground() or any(key_down(k) for k in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x1B, TALK_KEY)):
        raise TalkError("Cancelled. Keep the same window active and release keys.")
    if command in OPEN:
        subprocess.Popen([str(system_folder() / OPEN[command])], shell=False, env=clean_environment(os.environ))
        return
    batch = input_batch(command)
    send = _api(user, "SendInput", w.UINT, w.UINT, c.POINTER(Input), c.c_int)
    if send(len(batch), (Input * len(batch))(*batch), c.sizeof(Input)) != len(batch):
        raise TalkError("Windows blocked the input. Use a normal window.")


class Utterance:
    """One hold, one release and at most one action. The UI owns dispatch."""
    def __init__(self, choice, target, events):
        self.choice, self.target, self.events = choice, target, events
        self.stop = threading.Event()
        self.cancelled = threading.Event()
        self.released = False
        self.started = time.monotonic()
        self.sent = False
        self.volume = 0
        self.shortcut = None

    def meter(self, chunk):
        self.volume = max(level(chunk), self.volume - 1)

    def cancel(self):
        self.cancelled.set()
        self.stop.set()

    def release(self):
        self.released = True
        self.stop.set()

    def record(self):
        try:
            pcm = asyncio.run(record_pcm(self.stop, limit_seconds=HOLD_SECONDS, on_chunk=self.meter))
            if self.cancelled.is_set():
                return
            if not self.released or time.monotonic() - self.started > HOLD_SECONDS + .5:
                raise TalkError("Time limit reached. Release F8 and try a shorter command.")
            try:
                validate_recording(pcm)
            except ValueError:
                raise TalkError("No clear speech. Hold F8 while you speak.") from None
            if self.cancelled.is_set():
                return
            if self.choice.backend == WINDOWS:
                if self.shortcut and taught_match(pcm, self.shortcut[1]):
                    phrase = self.shortcut[0]
                else:
                    phrase = windows_speech(prepare(pcm))
            else:
                phrase = asyncio.run(asyncio.wait_for(transcribe_pcm(pcm, self.choice), 20))
            if not self.cancelled.is_set():
                self.events.put(("talk", (self, phrase)))
        except TalkError as exc:
            self.events.put(("talk_error", (self, str(exc))))
        except Exception:
            self.events.put(("talk_error", (self, "Check microphone permission and speech service.")))
        finally:
            self.events.put(("talk_end", self))

    def dispatch(self, phrase):
        if self.sent or self.cancelled.is_set() or not self.released or time.monotonic() - self.started > HOLD_SECONDS + 22:
            raise TalkError("Cancelled or expired.")
        self.sent = True
        cmd = command_for(phrase, self.target.name)
        if cmd in ("stop listening", "cancel", "mic check"):
            return cmd
        if not cmd:
            raise TalkError("Unknown command or unsupported window. No action sent.")
        execute(cmd, self.target)
        return cmd
