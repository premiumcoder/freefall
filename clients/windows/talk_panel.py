"""Explicit, session-only F8 voice control. Tk and desktop actions stay on the UI thread."""
import asyncio
import os
import queue
from command_audio import features, learned_pair, level
import threading
import time
import tkinter as tk
from tkinter import ttk

from voice_control import WINDOWS, OPEN, HOLD_SECONDS, TALK_KEY, TalkError, Utterance, foreground, key_down, windows_speech
from voice_input import BACKENDS, LANGUAGES, VoiceChoice, record_pcm, validate_recording, voice_choice
from voice_dialog import speech_ready

BG = "#172334"


class TalkPanel:
    def __init__(self, root):
        self.root = root
        self.choice = self.active = self.timer = None
        self.dialog = None
        self.shortcut = None

    def notice(self, text, seconds=0):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.root.status.set(text)
        shown = self.root.shell.notice("LINN   |   " + text)
        if seconds:
            self.timer = self.root.after(seconds * 1000, lambda: self.root.shell.notice(""))
        return shown

    def disable(self):
        if self.active:
            self.active.cancel()
        self.root.shell.disarm()
        self.choice = self.shortcut = None
        self.root.talk_button.configure(text="Voice control", bg="#116558")
        self.root.status.set("F8 voice control is off.")
        if self.root.shell.badge:
            self.root.shell.notice("")

    def toggle(self):
        if self.choice:
            self.disable()
            return
        r = self.root
        if self.dialog or self.active or r.running or r.grab_current() is not None:
            return
        popup = self.dialog = tk.Toplevel(r)
        popup.title("LINN · Voice control")
        popup.configure(bg=BG, padx=20, pady=16)
        popup.transient(r)
        popup.grab_set()
        popup.resizable(False, False)
        backend = tk.StringVar(value=WINDOWS)
        language = tk.StringVar(value="English")
        note = tk.StringVar()
        r._label(popup, "Hold F8 to speak", 17, bold=True).pack(anchor="w")
        r._label(popup, "F8 ကို ဖိထားပြီး ပြောပါ။ လွှတ်လိုက်ရင် အလုပ်လုပ်မယ်။", 10, "#82d6b2").pack(anchor="w")
        row = tk.Frame(popup, bg=BG)
        row.pack(fill="x", pady=12)
        provider = ttk.Combobox(row, state="readonly", values=(WINDOWS, *BACKENDS),
                                textvariable=backend, width=32)
        provider.pack(side="left", fill="x", expand=True)
        lang = ttk.Combobox(row, textvariable=language, values=tuple(LANGUAGES), width=18)
        lang.pack(side="right", padx=(8, 0))
        tk.Label(popup, textvariable=note, wraplength=462, justify="left", fg="#9cd9fb",
                 bg=BG, font=("Segoe UI", 10)).pack(anchor="w")
        tools = tk.Frame(popup, bg=BG)
        tools.pack(fill="x", pady=(8, 0))
        hint = tk.StringVar(value="Test mic records for 3 seconds locally. Teach phrase uses two 3-second samples.")
        tk.Label(popup, textvariable=hint, wraplength=465, justify="left", fg="#82d6b2",
                 bg=BG, font=("Segoe UI", 10)).pack(anchor="w")
        selected = tk.StringVar(value="open notepad")
        action = ttk.Combobox(tools, state="readonly", values=tuple(OPEN), textvariable=selected, width=17)
        action.pack(side="right", padx=(6, 0))
        first = None
        busy = False
        stop = threading.Event()
        sample = queue.Queue()
        peak = [0]

        def done():
            nonlocal busy
            busy = False
            for button in (enable, test, teach):
                button.configure(state="normal")
            provider.configure(state="readonly")
            action.configure(state="readonly" if first is None else "disabled")
            lang.configure(state="disabled" if backend.get() == WINDOWS else "readonly")
            teach.configure(text="Teach phrase" if first is None else "Record again",
                            state="normal" if backend.get() == WINDOWS else "disabled")

        def poll_sample():
            nonlocal first
            if self.dialog is not popup:
                return
            try:
                kind, result = sample.get_nowait()
            except queue.Empty:
                meter = "▰" * peak[0] + "▱" * (10 - peak[0])
                hint.set(f"Listening   {meter}   Say your phrase once. No action will run.")
                popup.after(90, poll_sample)
                return
            if kind == "message":
                hint.set(result)
            elif first is None:
                first = result
                hint.set("Sample 1 ready. Click Record again and repeat the same phrase once.")
            else:
                pair = learned_pair(first, result)
                first = None
                if pair:
                    self.shortcut = (selected.get(), pair)
                    hint.set("Learned “" + selected.get() + "” for this session. Click Enable F8 and repeat it.")
                else:
                    hint.set("Samples differed. Use Teach phrase again and say the same words both times.")
            done()

        def capture(training):
            nonlocal busy
            if busy:
                return
            busy = True
            peak[0] = 0
            for item in (enable, test, teach, action, provider, lang):
                item.configure(state="disabled")

            def meter(chunk):
                peak[0] = max(level(chunk), peak[0] - 1)

            def work():
                try:
                    pcm = asyncio.run(record_pcm(stop, limit_seconds=3, on_chunk=meter))
                    if stop.is_set():
                        return
                    validate_recording(pcm)
                    if training:
                        result = features(pcm)
                        if result:
                            sample.put(("features", result))
                        else:
                            sample.put(("message", "Use a clear phrase, about one or two seconds long."))
                    else:
                        sample.put(("message", "Microphone received sound. Nothing sent or executed."))
                except ValueError:
                    sample.put(("message", "No clear signal. Check your default input and speak closer."))
                except Exception:
                    sample.put(("message", "Cannot open the microphone. Check Windows input and privacy settings."))

            threading.Thread(target=work, daemon=True).start()
            poll_sample()

        test = r._button(tools, "Test mic", lambda: capture(False))
        test.pack(side="left")
        teach = r._button(tools, "Teach phrase", lambda: capture(True))
        teach.pack(side="left", padx=6)
        for scope, words in (
            ("Windows", "Open calculator   ·   Open Notepad   ·   Volume up / down"),
            ("Browser or Notepad", "Scroll up / down   ·   Zoom in / out"),
            ("Browser", "Next tab   ·   Previous tab   ·   New tab   ·   Find   ·   Go back / forward"),
        ):
            r._label(popup, scope, 10, bold=True).pack(anchor="w", pady=(10, 1))
            r._label(popup, words, 10, "#a4b3c9", wraplength=465, justify="left").pack(anchor="w")
        r._label(popup, "Enable for this session to let F8 record up to 15 seconds. Release to recognize "
                 "and immediately send one listed action, even in demo mode. Learned patterns stay in memory until disabled. "
                 "Keep the active window unchanged. For scrolling, point at the document. "
                 "Press Esc to cancel, or say “stop listening” to turn off F8.",
                 10, "#f3bb75", wraplength=465, justify="left").pack(anchor="w", pady=12)
        buttons = tk.Frame(popup, bg=BG)
        buttons.pack(fill="x")

        def close():
            stop.set()
            self.shortcut = None
            self.dialog = None
            popup.destroy()

        def refresh(*_):
            nonlocal first
            first = self.shortcut = None
            offline = backend.get() == WINDOWS
            done()
            language.set("English" if offline else next(iter(LANGUAGES)))
            lang.configure(state="disabled" if offline else "readonly")
            if offline:
                note.set("Windows English speech pack. Try “Can you hear me?” or teach a short phrase in any language for the selected app.")
            elif backend.get() == BACKENDS[0]:
                note.set("On release, audio goes to your multilingual Whisper server at 127.0.0.1:8178. No cloud fallback.")
            else:
                note.set("On every F8 release, audio is automatically sent to OpenAI for transcription. Usage may be billed.")
            enable.configure(text="Enable F8 + cloud audio" if backend.get() == BACKENDS[1] else "Enable F8")

        def start():
            name = backend.get()
            try:
                if name == WINDOWS:
                    note.set("Checking Windows English speech support…")
                    popup.update_idletasks()
                    windows_speech()
                    choice = VoiceChoice(WINDOWS, "en")
                else:
                    ok, info = speech_ready(name, r.profile, os.environ)
                    if not ok:
                        raise TalkError(info)
                    choice = voice_choice(name, LANGUAGES[language.get()], r.profile, os.environ)
                if not r.shell.arm():
                    raise TalkError("F8 is unavailable. Close the app using F8 and try again.")
            except (TalkError, ValueError) as exc:
                note.set(str(exc))
                return
            except Exception:
                note.set("Could not start Windows Speech. Check your speech pack or use Local Whisper.")
                return
            self.choice = choice
            self.dialog = None
            popup.destroy()
            r._invalidate_preview()
            r.talk_button.configure(text="F8 on · Disable", bg="#8e522a")
            self.notice("F8 ready. Hold, speak, then release. Esc cancels.", 3)

        enable = r._button(buttons, "Enable F8", start, primary=True)
        enable.pack(side="right")
        r._button(buttons, "Cancel", close).pack(side="right", padx=8)
        provider.bind("<<ComboboxSelected>>", refresh)
        popup.protocol("WM_DELETE_WINDOW", close)
        refresh()

    def begin(self):
        r = self.root
        if not self.choice or self.active or r.running or r.grab_current() is not None:
            return
        if not key_down(TALK_KEY) or key_down(0x1B):
            return
        target = foreground()
        if not target:
            self.notice("Could not identify active window. Try a normal app.", 3)
            return
        if not self.notice("Listening…    Release F8 to act    ·    Esc cancels"):
            self.disable()
            return
        r._invalidate_preview()
        turn = self.active = Utterance(self.choice, target, r.events)
        turn.shortcut = self.shortcut
        self.last_meter = 0
        threading.Thread(target=turn.record, daemon=True).start()
        self.watch(turn)

    def watch(self, turn):
        if self.active is not turn or turn.cancelled.is_set():
            return
        if key_down(0x1B) or self.root.grab_current() is not None or self.root.running:
            turn.cancel()
            self.notice("Cancelled. No action sent.", 2)
            return
        if not turn.released:
            elapsed = time.monotonic() - turn.started
            if elapsed - self.last_meter >= .15:
                self.last_meter = elapsed
                meter = "▰" * turn.volume + "▱" * (10 - turn.volume)
                self.notice(f"Listening   {meter}    {int(elapsed)} / {HOLD_SECONDS}s    ·    Release F8 to act")
            if elapsed >= HOLD_SECONDS:
                turn.cancel()
                self.notice("Recording limit reached. Try a shorter command.", 3)
                return
            if not key_down(TALK_KEY):
                turn.release()
                self.notice("Recognizing…    Esc cancels")
        self.root.after(25, self.watch, turn)

    def handle(self, event, data):
        if event == "talk_down":
            self.begin()
            return
        if event == "talk_end":
            if data is self.active:
                self.active = None
            return
        turn, value = data
        if turn is not self.active or turn.cancelled.is_set() or not self.choice:
            return
        if key_down(0x1B) or self.root.running or self.root.grab_current() is not None:
            turn.cancel()
            self.notice("Cancelled. No action sent.", 2)
            return
        if event == "talk_error":
            self.root._append("F8 · " + value)
            self.notice(value, 4)
            return
        try:
            cmd = turn.dispatch(value)
            if cmd == "mic check":
                self.notice("Yes, I can hear you. Try Open Notepad.", 4)
                self.root._append("F8 · Voice check passed. No action sent.")
            elif cmd == "stop listening":
                self.disable()
                self.notice("F8 voice control is off.", 2)
            elif cmd == "cancel":
                self.notice("Cancelled. No action sent.", 2)
            else:
                self.notice("Sent   ·   " + cmd, 2)
                self.root._append("F8 command sent: " + cmd)
        except TalkError as exc:
            self.notice(str(exc), 4)
        except Exception:
            self.notice("Voice command failed. Check the active app.", 3)
