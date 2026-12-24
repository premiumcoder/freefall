"""Explicit microphone recording, transcription and editable review dialog."""
from __future__ import annotations

import asyncio
import importlib.util
import os
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from voice_input import (BACKENDS, LANGUAGES, LOCAL_URL, MAX_SECONDS, RATE, record_pcm,
                         transcribe_pcm, review_text, validate_recording, voice_choice)


def speech_ready(backend, profile, environ):
    """No audio or credentials are sent. A listener is not proof of model readiness."""
    if backend == BACKENDS[0]:
        try:
            with socket.create_connection(("127.0.0.1", 8178), timeout=0.25):
                return True, "Local port open. Verify your multilingual Whisper server at " + LOCAL_URL
        except OSError:
            return False, "Local Whisper offline. Start a multilingual server at " + LOCAL_URL + " and recheck. No API key needed."
    try:
        voice_choice(backend, "my", profile, environ)
    except ValueError:
        return False, "OpenAI key missing or invalid. Close this window and apply an OpenAI profile in Model settings, or use Local Whisper."
    return True, "Hosted transcription. Audio goes to OpenAI after approval and may incur charges. Key not verified."


class VoiceDialog(tk.Toplevel):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.parent = parent
        self.title("LINN · Voice input")
        self.transient(parent)
        self.configure(bg="#172334", padx=22, pady=17)
        self.resizable(False, False)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.backend = tk.StringVar(value=BACKENDS[0])
        self.language = tk.StringVar(value=next(iter(LANGUAGES)))
        self.status = tk.StringVar(value="Microphone is off.")
        self.state = "idle"
        self.pcm = b""
        self.choice = None
        self.cancelled = False
        self.stop = threading.Event()
        self.events = queue.Queue()
        self.started = 0.0
        parent._label(self, "Speak a task", 17, "#eaf1fb", "#172334", True).pack(anchor="w")
        parent._label(self, "မြန်မာလို ပြောပြီး စာသားကို ပြန်စစ်ပါ။", 11, "#a4b3c9").pack(anchor="w", pady=(4, 11))
        parent._label(self, "Speech service").pack(anchor="w")
        self.backend_box = ttk.Combobox(self, textvariable=self.backend, values=BACKENDS,
                                       state="readonly", width=43)
        self.backend_box.pack(fill="x", pady=(4, 9))
        parent._label(self, "Language").pack(anchor="w")
        self.language_box = ttk.Combobox(self, textvariable=self.language, values=tuple(LANGUAGES),
                                        state="readonly", width=43)
        self.language_box.pack(fill="x", pady=(4, 9))
        self.info = tk.StringVar()
        tk.Label(self, textvariable=self.info, bg="#172334", fg="#a4b3c9", justify="left",
                 wraplength=430, font=("Segoe UI", 10)).pack(anchor="w")
        self.backend_box.bind("<<ComboboxSelected>>", self._refresh_info)
        self.available = False
        buttons = tk.Frame(self, bg="#172334")
        buttons.pack(fill="x", pady=(12, 5))
        self.record_button = parent._button(buttons, "Start recording", self._record, primary=True)
        self.record_button.pack(side="left")
        self.stop_button = parent._button(buttons, "Stop", self._stop_recording)
        self.stop_button.pack(side="left", padx=6)
        self.transcribe_button = parent._button(buttons, "Transcribe", self._transcribe)
        self.transcribe_button.pack(side="left")
        self.retry = parent._button(buttons, "Recheck", self._refresh_info)
        self.retry.pack(side="left", padx=(6, 0))
        tk.Label(self, textvariable=self.status, bg="#172334", fg="#82d6b2",
                 wraplength=430, justify="left", font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 13))
        parent._label(self, "Review / edit recognized text", 10, "#a4b3c9").pack(anchor="w")
        self.text = tk.Text(self, width=47, height=4, wrap="word", bg="#24354b", fg="#eaf1fb",
                            insertbackground="#eaf1fb", relief="flat", font=("Segoe UI", 11))
        self.text.pack(fill="x", pady=(5, 8))
        footer = tk.Frame(self, bg="#172334")
        footer.pack(fill="x")
        self.use_button = parent._button(footer, "Use text", self._use, primary=True)
        self.use_button.pack(side="right")
        self.cancel_button = parent._button(footer, "Discard / close", self._close)
        self.cancel_button.pack(side="right", padx=6)
        self._refresh_info()
        self.after(100, self._poll)

    def _refresh_info(self, *_args):
        self.available, note = speech_ready(self.backend.get(), self.parent.profile, os.environ)
        self.info.set(note)
        self._controls()

    def _controls(self):
        active = self.state in {"recording", "stopping", "transcribing"}
        for box in (self.backend_box, self.language_box):
            box.configure(state="disabled" if active or self.state == "recorded" else "readonly")
        self.record_button.configure(state="disabled" if active or not self.available else "normal")
        self.retry.configure(state="disabled" if active or self.state == "recorded" else "normal")
        self.stop_button.configure(state="normal" if self.state == "recording" else "disabled")
        self.transcribe_button.configure(state="normal" if self.state == "recorded" else "disabled")
        self.use_button.configure(state="normal" if self.state == "review" else "disabled")
        self.text.configure(state="normal" if self.state == "review" else "disabled")

    def _replace_text(self, value):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", value)

    def _record(self):
        if not self.available or self.state in {"recording", "stopping", "transcribing"}:
            return
        try:
            if importlib.util.find_spec("freefall") is None or importlib.util.find_spec("sounddevice") is None:
                raise RuntimeError("Repair the LINN installation. Source users need the voice extra. See DESKTOP_GUI.md.")
            self.choice = voice_choice(self.backend.get(), LANGUAGES[self.language.get()],
                                       self.parent.profile, os.environ)
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror("Voice setup required", str(exc), parent=self)
            return
        if not messagebox.askyesno("Microphone",
                                  "Start microphone recording (up to 15 seconds)? Nothing is uploaded or executed while recording.",
                                  default=messagebox.NO, parent=self):
            return
        self.pcm = b""
        self._replace_text("")
        self.cancelled = False
        self.stop.clear()
        self.started = time.monotonic()
        self.state = "recording"
        self.status.set("Recording… 0 s / 15 s")
        self._controls()

        def work():
            try:
                pcm = asyncio.run(record_pcm(self.stop))
                self.events.put(("recorded", pcm))
            except Exception:
                self.events.put(("error", "Microphone could not record. Check the device, Windows privacy permission and voice dependencies."))

        threading.Thread(target=work, daemon=True).start()

    def _stop_recording(self):
        if self.state == "recording":
            self.state = "stopping"
            self.stop.set()
            self.status.set("Stopping microphone…")
            self._controls()

    def _transcribe(self):
        if self.state != "recorded" or self.choice is None:
            return
        try:
            validate_recording(self.pcm)
        except (ValueError, ImportError) as exc:
            self.status.set(str(exc))
            self.pcm = b""
            self.state = "idle"
            self._controls()
            return
        if self.choice.backend == BACKENDS[1]:
            where = "OpenAI's hosted speech service. This uses your key and may be billed"
        else:
            where = "the local Whisper server at " + LOCAL_URL
        if not messagebox.askyesno("Transcribe recording",
                                   f"Send this recording to {where}? Only the returned text can become a task. Continue?",
                                   default=messagebox.NO, parent=self):
            return
        self.state = "transcribing"
        self.status.set("Transcribing… Microphone is off.")
        self._controls()
        pcm, choice = self.pcm, self.choice
        self.pcm = b""

        def work():
            try:
                text = asyncio.run(transcribe_pcm(pcm, choice))
                self.events.put(("text", text))
            except Exception:
                # Do not display arbitrary provider error text (it could echo
                # a secret or part of the recording). No automatic retry.
                self.events.put(("error", "Transcription failed. Check your selected local server or hosted key and model access, then record again."))

        threading.Thread(target=work, daemon=True).start()

    def _use(self):
        if self.state != "review":
            return
        try:
            text = review_text(self.text.get("1.0", "end-1c"))
        except ValueError as exc:
            messagebox.showerror("Review text", str(exc), parent=self)
            return
        # No task is started; the normal task field and dry-run gate still apply.
        self.parent.task.set(text)
        self.parent._invalidate_preview()
        self.parent._append("Voice text inserted. Review it and choose a task mode manually.")
        self._destroy()

    def _poll(self):
        if self.state == "recording":
            elapsed = min(MAX_SECONDS, int(time.monotonic() - self.started))
            self.status.set(f"Recording… {elapsed} s / {MAX_SECONDS} s")
        try:
            kind, value = self.events.get_nowait()
            if self.cancelled:
                self._destroy()
                return
            if kind == "recorded":
                self.pcm = value
                try:
                    validate_recording(self.pcm)
                    self.status.set(f"Recorded {len(self.pcm) / (RATE * 2):.1f} s. Microphone is off. Transcribe or discard.")
                    self.state = "recorded"
                except (ValueError, ImportError) as exc:
                    self.status.set(str(exc))
                    self.pcm = b""
                    self.state = "idle"
            elif kind == "text":
                self._replace_text(value)
                self.status.set("Review the transcript. It is not an executed task.")
                self.state = "review"
            else:
                self.status.set(value)
                self.pcm = b""
                self.state = "idle"
            self._controls()
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _close(self):
        if self.state in {"recording", "stopping", "transcribing"}:
            self.cancelled = True
            self.stop.set()
            self.status.set("Discarding; waiting for the microphone or speech request to close. "
                            "An already sent request cannot be recalled.")
            self.state = "stopping" if self.state != "transcribing" else "transcribing"
            self._controls()
        else:
            self._destroy()

    def _destroy(self):
        self.pcm = b""
        self.choice = None
        self.parent.voice_dialog = None
        self.destroy()
