"""Optional Windows-first graphical launcher for the original Freefall client.

The client and brain still own capture, planning, consent and execution.
Requires full Python with Tk. The optional LINN Beta MSI installs this source launcher alongside the native client and bundled brain.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
import os
import pathlib
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from voice_dialog import VoiceDialog
from brain_settings import (BrainConnection, LOCAL_PROVIDERS, ModelProfile, PROVIDER_KEYS,
                            brain_environment, managed_brain, validate_profile)


CLIENT_NAME = "freefall-windows.exe"
BRAIN = "ws://127.0.0.1:8765/v1/session"
MAX_TASK = 2000
TIMEOUT_SECONDS = 60
BG = "#101722"
PANEL = "#172334"
INPUT = "#24354b"
TEXT = "#eaf1fb"
MUTED = "#a4b3c9"
ACCENT = "#347bd2"
GREEN = "#82d6b2"
AMBER = "#f3bb75"

# The preview deliberately does not target shells or credential-management
# apps for live control; the original Freefall safety gate remains in charge
# of every action in the accepted target.
BLOCKED_BACKGROUND_APPS = frozenset({
    "cmd", "powershell", "pwsh", "windowsterminal", "wt", "conhost", "openconsole",
    "wscript", "cscript", "regedit", "credentialuibroker", "applicationframehost",
    "1password", "bitwarden", "keepass", "keepassxc", "dashlane", "lastpass", "protonpass",
})

SAMPLES = (
    ("Scroll down", "အောက်ကိုဆွဲပေးပါ"),
    ("Zoom in", "ချဲ့ပေးပါ"),
    ("Next tab", "နောက် tab"),
)


def validate_executable(value: str) -> pathlib.Path:
    """Only an explicitly selected local original-client executable."""
    path = pathlib.Path(value).expanduser()
    if str(path).startswith(("\\\\", "//")):
        raise ValueError("Select a local Freefall Windows client, not a network path.")
    path = path.resolve(strict=True)
    if path.name.casefold() != CLIENT_NAME or not path.is_file():
        raise ValueError(f"Select the {CLIENT_NAME} binary built or installed from your fork.")
    return path


def validate_task(value: str) -> str:
    text = value.strip()
    if not text or len(text) > MAX_TASK or not text.isprintable():
        raise ValueError("Use one non-empty, printable instruction of up to 2,000 characters.")
    return text


def validate_target(value: str) -> str:
    target = value.strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", target):
        raise ValueError("Enter one executable name, e.g. notepad or msedge.exe (no path).")
    return target


@dataclass(frozen=True)
class TaskSpec:
    """Exact reviewed scope; used for one background task, never a standing approval."""

    executable: str
    text: str
    target: str
    profile_revision: int = 0


def validate_background_target(value: str) -> str:
    target = validate_target(value)
    app = target.casefold().removesuffix(".exe")
    if app in BLOCKED_BACKGROUND_APPS:
        raise ValueError("This preview does not allow live control of shells, system or credential-manager apps.")
    return target


def preview_matches(preview: TaskSpec | None, requested: TaskSpec) -> bool:
    return preview is not None and preview == requested


def client_command(executable: str, kind: str, text: str = "", target: str = "",
                   *, brain: str = BRAIN, managed: bool = False) -> list[str]:
    """Use the upstream CLI; background is explicit, app-scoped and never drive."""
    if kind not in {"check", "fixture", "private", "background"}:
        raise ValueError("Unsupported task mode.")
    mode = "background" if kind == "background" else "dry-run"
    if managed:
        match = re.fullmatch(r"ws://127\.0\.0\.1:([0-9]{1,5})/v1/session", brain)
        if match is None or not 1 <= int(match[1]) <= 65535:
            raise ValueError("Managed brain must use an exact loopback WebSocket URL.")
    elif brain != BRAIN:
        raise ValueError("External brain must use the original local endpoint.")
    args = [executable, *(["--require-owner-brain"] if managed else []),
            "--brain", brain, "--mode", mode, "--seconds", str(TIMEOUT_SECONDS)]
    if kind == "check":
        return [*args, "--fake"]
    text = validate_task(text)
    if kind == "fixture":
        return [*args, "--fake", "--text", text]
    target = validate_background_target(target) if kind == "background" else validate_target(target)
    return [*args, "--private", target, "--text", text]


def console_task(kind: str, executable: str, text: str, target: str,
                 brain: str = BRAIN, connection: str = "external") -> int:
    """Keep upstream terminal consent; background additionally needs a fresh RUN."""
    try:
        if kind not in {"private", "background"}:
            raise ValueError("Unsupported real console mode.")
        if connection not in {"managed", "external"}:
            raise ValueError("Unsupported brain connection.")
        args = client_command(str(validate_executable(executable)), kind, text, target,
                              brain=brain, managed=connection == "managed")
        if kind == "background":
            if not sys.stdin.isatty():
                raise PermissionError("Live control requires an interactive console.")
            print("LINN AI Assistant — Freefall background control. Real input may be sent.")
            print(f"App: {validate_background_target(target)}")
            print(f"Task: {validate_task(text)}")
            print("The agent may re-plan; it is not replaying the dry-run. Keep the app in view.")
            print("The upstream gate still denies unapproved consequential actions in this headless client.")
            if input("Type RUN and Enter to authorize this one live task, or anything else to cancel: ") != "RUN":
                print("Cancelled. No live task was started.")
                return 1
        else:
            print("LINN AI Assistant — Freefall private dry-run. No clicking or typing.")
        print("Read the Freefall disclosure and respond only if you agree. Esc twice stops the task.")
        code = subprocess.run(args, check=False, shell=False).returncode
        print(f"\nFreefall exited with code {code}.")
    except (OSError, ValueError, EOFError, KeyboardInterrupt) as exc:
        print(f"Cannot start or finish Freefall: {exc}")
        code = 1
    try:
        input("Press Enter to close this console.")
    except (EOFError, KeyboardInterrupt):
        pass
    return code


def packaged_client(gui_dir: pathlib.Path | None = None) -> pathlib.Path | None:
    """Prefer the private MSI binary over an unrelated Freefall on PATH."""
    gui = gui_dir or pathlib.Path(__file__).resolve().parent
    client = gui.parent / "bin" / CLIENT_NAME
    bootstrap = gui / "linn_bootstrap.py"
    if bootstrap.is_file() and client.is_file():
        return client
    return None


def find_client() -> str:
    installed = packaged_client()
    if installed is not None:
        return str(installed)
    workspace = pathlib.Path(__file__).resolve().parent.parent
    path = workspace / "target" / "release" / CLIENT_NAME
    if path.is_file():
        return str(path)
    return shutil.which(CLIENT_NAME) or ""


def console_helper_command(kind: str, spec: TaskSpec, brain: str, managed: bool) -> list[str]:
    python = pathlib.Path(sys.executable)
    if python.name.casefold() == "pythonw.exe":
        python = python.with_name("python.exe")
    gui = pathlib.Path(__file__).resolve().parent
    loader = gui / "linn_bootstrap.py"
    args = [str(python), "-I", "-B", str(loader)] if loader.is_file() else [str(python), str(gui / "desktop_gui.py")]
    return [*args, "--console-task", kind, spec.executable, spec.text, spec.target,
            brain, "managed" if managed else "external"]


class Desktop(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("LINN AI Assistant | Windows Beta")
        self.geometry("1080x750")
        self.minsize(850, 710)
        self.configure(bg=BG)
        self.client_path = tk.StringVar(value=find_client())
        self.target = tk.StringVar(value="notepad")
        self.task = tk.StringVar()
        installed = packaged_client() is not None
        self.status = tk.StringVar(value="Offline demo ready for connection check." if installed
                                   else "Choose the Freefall Windows executable to start.")
        self.profile: ModelProfile | None = ModelProfile("fake", "demo") if installed else None
        self.voice_dialog: VoiceDialog | None = None
        self.profile_revision = 0
        self.model_status = tk.StringVar(value="fake:demo · offline" if installed else "External brain · port 8765")
        self.events: queue.Queue = queue.Queue()
        self.running = False
        self.kind = ""
        self.preview: TaskSpec | None = None
        self.active_spec: TaskSpec | None = None
        self.process: subprocess.Popen | None = None
        self._layout()
        for field in (self.client_path, self.target, self.task):
            field.trace_add("write", self._invalidate_preview)
        self._busy(False)
        self.after(100, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._append("Ready. Fixture mode uses a test image. Review a private dry-run before one app-scoped live task.")

    def _label(self, parent, text, size=10, color=TEXT, bg=PANEL, bold=False, **kwargs):
        return tk.Label(
            parent, text=text, bg=bg, fg=color, font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs
        )

    def _button(self, parent, text, command, primary=False, danger=False):
        return tk.Button(
            parent, text=text, command=command, bg="#8e522a" if danger else ACCENT if primary else INPUT, fg=TEXT, bd=0,
            activebackground="#3a6799", activeforeground="white", disabledforeground=MUTED,
            padx=12, pady=9, cursor="hand2", font=("Segoe UI", 10, "bold"),
        )

    def _entry(self, parent, variable, **kwargs):
        return tk.Entry(
            parent, textvariable=variable, bg=INPUT, fg=TEXT, insertbackground=TEXT, relief="flat",
            font=("Segoe UI", 11), **kwargs,
        )

    def _layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        header = tk.Frame(self, bg=BG, padx=22, pady=18)
        header.grid(row=0, column=0, sticky="ew")
        self._label(header, "LINN", 24, "#8cbdff", BG, True).pack(side="left")
        self._label(header, "  AI Assistant", 19, TEXT, BG, True).pack(side="left")
        self._label(header, "Freefall engine · Windows Beta", 10, MUTED, BG).pack(side="right")

        body = tk.Frame(self, bg=BG, padx=22)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        sidebar = tk.Frame(body, bg=PANEL, padx=15, pady=17, width=246)
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 15))
        sidebar.grid_propagate(False)
        self._label(sidebar, "Connection", 15, TEXT, PANEL, True).pack(anchor="w", pady=(0, 14))
        self._label(sidebar, "ORIGINAL FREEFALL CLIENT", 9, MUTED, PANEL, True).pack(anchor="w")
        self._entry(sidebar, self.client_path).pack(fill="x", ipady=7, pady=(7, 5))
        self._button(sidebar, "Browse executable", self._browse).pack(fill="x")
        self.check_button = self._button(sidebar, "Check connection", lambda: self._start("check"))
        self.check_button.pack(fill="x", pady=(8, 19))
        self._label(sidebar, "PRIVATE APP", 9, MUTED, PANEL, True).pack(anchor="w")
        self._entry(sidebar, self.target).pack(fill="x", ipady=8, pady=(7, 4))
        self._label(sidebar, "Executable name: notepad, msedge.exe", 8, MUTED, wraplength=210, justify="left").pack(
            anchor="w"
        )
        self._label(sidebar, "AI MODEL", 9, MUTED, PANEL, True).pack(anchor="w", pady=(18, 5))
        tk.Label(sidebar, textvariable=self.model_status, bg=PANEL, fg=GREEN,
                 font=("Segoe UI", 10), wraplength=210, justify="left").pack(anchor="w")
        self.settings_button = self._button(sidebar, "Model settings", self._settings)
        self.settings_button.pack(fill="x", pady=(8, 0))
        self._label(sidebar, "App-scoped control\nOriginal Freefall consent", 10, MUTED,
                    justify="left").pack(anchor="w", pady=13)
        self._button(sidebar, "About / setup", self._about).pack(fill="x", pady=(2, 0))

        main = tk.Frame(body, bg=PANEL, padx=18, pady=17)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(3, weight=1)
        self._label(main, "Plan a desktop task", 21, TEXT, PANEL, True).grid(row=0, column=0, sticky="w")
        self._label(main, "Type in English or Burmese. All execution goes through Freefall.",
                    10, MUTED).grid(row=1, column=0, sticky="w", pady=(5, 13))
        quick = tk.Frame(main, bg=PANEL)
        quick.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        for title, command in SAMPLES:
            self._button(quick, title, lambda c=command: self.task.set(c)).pack(side="left", padx=(0, 7))

        log_frame = tk.Frame(main, bg=INPUT)
        log_frame.grid(row=3, column=0, sticky="nsew")
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)
        self.log = tk.Text(log_frame, bg=INPUT, fg=TEXT, bd=0, wrap="word", padx=14, pady=12,
                           font=("Segoe UI", 10), state="disabled")
        self.log.grid(row=0, column=0, sticky="nsew")
        scrollbar = tk.Scrollbar(log_frame, command=self.log.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)
        task_row = tk.Frame(main, bg=PANEL)
        task_row.grid(row=4, column=0, sticky="ew", pady=(13, 8))
        task_row.grid_columnconfigure(0, weight=1)
        entry = self._entry(task_row, self.task)
        entry.grid(row=0, column=0, sticky="ew", ipady=10)
        self.voice_button = self._button(task_row, "Voice input", self._voice, primary=True)
        self.voice_button.grid(row=0, column=1, padx=(8, 0), sticky="ns")
        entry.focus_set()
        actions = tk.Frame(main, bg=PANEL)
        actions.grid(row=5, column=0, sticky="ew")
        for column in range(3):
            actions.grid_columnconfigure(column, weight=1)
        self.fixture_button = self._button(actions, "Fixture preview", lambda: self._start("fixture"))
        self.fixture_button.grid(row=0, column=0, sticky="ew")
        self.private_button = self._button(actions, "Private dry-run", lambda: self._start("private"), primary=True)
        self.private_button.grid(row=0, column=1, sticky="ew", padx=8)
        self.live_button = self._button(actions, "Run background", lambda: self._start("background"), danger=True)
        self.live_button.grid(row=0, column=2, sticky="ew")
        self._button(actions, "Clear output", self._clear).grid(row=1, column=2, sticky="e", pady=(6, 0))
        self._label(main, "Background can click or type in the selected app. Review a dry-run first. "
                    "Live requires a new console approval; Esc twice stops Freefall.",
                    9, AMBER, wraplength=560, justify="left").grid(row=6, column=0, sticky="w", pady=(10, 0))

        footer = tk.Frame(self, bg=BG, padx=22, pady=13)
        footer.grid(row=2, column=0, sticky="ew")
        tk.Label(footer, textvariable=self.status, bg=BG, fg=GREEN, font=("Segoe UI", 10)).pack(side="left")

    def _about(self) -> None:
        messagebox.showinfo("About LINN AI Assistant",
                            "LINN AI Assistant — Windows Beta 0.1\n"
                            "Based on Freefall (MIT license).\n\n"
                            "Start with Check connection, then Fixture preview. "
                            "Select a screenshot-capable model for real dry-runs. "
                            "Background requires an exact reviewed task and new approval.\n\n"
                            "Voice input requires the optional microphone dependency. "
                            "See the installed Desktop GUI setup guide for details.",
                            parent=self)

    def _voice(self) -> None:
        if self.running or self.voice_dialog is not None:
            return
        if sys.platform != "win32":
            messagebox.showerror("Windows required", "Voice input is part of the Windows preview.")
            return
        self.voice_dialog = VoiceDialog(self)

    def _settings(self) -> None:
        if self.running or self.voice_dialog is not None:
            return
        dialog = tk.Toplevel(self)
        dialog.title("AI model settings")
        dialog.configure(bg=PANEL, padx=22, pady=18)
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        vendor = tk.StringVar(value=self.profile.vendor if self.profile else "external")
        model = tk.StringVar(value=self.profile.model if self.profile else "")
        # Never pre-fill an existing secret in a new window.
        key = tk.StringVar()
        self._label(dialog, "Connection / provider", 13, TEXT, PANEL, True).pack(anchor="w")
        providers = ttk.Combobox(dialog, textvariable=vendor, state="readonly",
                                 values=("external", *PROVIDER_KEYS), width=35)
        providers.pack(fill="x", pady=(7, 12))
        self._label(dialog, "Model ID", 10, MUTED).pack(anchor="w")
        model_entry = self._entry(dialog, model, width=44)
        model_entry.pack(fill="x", ipady=7, pady=(5, 12))
        self._label(dialog, "API key (optional if already in environment)", 10, MUTED).pack(anchor="w")
        key_entry = self._entry(dialog, key, width=44, show="•")
        key_entry.pack(fill="x", ipady=7, pady=(5, 10))
        help_text = tk.StringVar()
        tk.Label(dialog, textvariable=help_text, bg=PANEL, fg=MUTED, font=("Segoe UI", 10),
                 wraplength=410, justify="left").pack(anchor="w")
        self._label(dialog, "Managed: one verified local brain per task. Local safety checker, voice off. "
                    "Model must support screenshots. No key or profile is saved.", 9, AMBER,
                    wraplength=410, justify="left").pack(anchor="w", pady=(16, 12))

        def refresh(*_args):
            choice = vendor.get()
            key.set("")
            if choice == "fake":
                model.set("demo")
            model_entry.configure(state="disabled" if choice in {"external", "fake"} else "normal")
            key_entry.configure(state="disabled" if choice == "external" or choice in LOCAL_PROVIDERS else "normal")
            if choice == "external":
                help_text.set("Use existing Freefall configuration on port 8765. Model and keys are managed outside this launcher.")
            elif choice == "fake":
                help_text.set("Offline fixture/demo planner. Live background control is disabled for this provider.")
            elif choice in LOCAL_PROVIDERS:
                help_text.set("Start the chosen local model server first. Default Freefall loopback endpoint; no API key.")
            else:
                help_text.set("Hosted model; task text and app screenshots may be sent to the selected provider. "
                              "Blank key uses the environment (not a previously typed key).")
        providers.bind("<<ComboboxSelected>>", refresh)
        refresh()

        def save():
            try:
                profile = None if vendor.get() == "external" else validate_profile(vendor.get(), model.get(), key.get())
                if profile is not None:
                    # Validate credentials without saving or making a request.
                    env = brain_environment(profile, "validation-only", os.environ)
                    aliases = PROVIDER_KEYS[profile.vendor]
                    if aliases:
                        profile = ModelProfile(profile.vendor, profile.model, env[aliases[0]])
            except ValueError as exc:
                messagebox.showerror("Invalid profile", str(exc), parent=dialog)
                return
            self.profile = profile
            self.profile_revision += 1
            self._invalidate_preview()
            self.model_status.set("External brain · port 8765" if profile is None else profile.spec)
            self.live_button.configure(state="disabled")
            self._append("Model setting changed. Any prior live review has been cleared.")
            key.set("")
            dialog.destroy()

        buttons = tk.Frame(dialog, bg=PANEL)
        buttons.pack(fill="x")
        self._button(buttons, "Apply for this session", save, primary=True).pack(side="right")
        self._button(buttons, "Cancel", dialog.destroy).pack(side="right", padx=(0, 7))

    def _browse(self) -> None:
        name = filedialog.askopenfilename(title="Select the original Freefall Windows client",
                                          filetypes=[("Freefall executable", CLIENT_NAME)])
        if name:
            self.client_path.set(name)

    def _append(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _clear(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _invalidate_preview(self, *_args) -> None:
        self.preview = None
        self.live_button.configure(state="disabled")

    def _current_spec(self) -> TaskSpec:
        return TaskSpec(
            str(validate_executable(self.client_path.get())),
            validate_task(self.task.get()),
            validate_target(self.target.get()),
            self.profile_revision,
        )

    def _busy(self, running: bool) -> None:
        self.running = running
        for button in (self.check_button, self.fixture_button, self.private_button, self.settings_button, self.voice_button):
            button.configure(state="disabled" if running else "normal")
        self.live_button.configure(state="normal" if self.preview is not None and not running and not (self.profile and self.profile.vendor == "fake") else "disabled")

    def _start(self, kind: str) -> None:
        if self.running or self.voice_dialog is not None:
            return
        if sys.platform != "win32":
            messagebox.showerror("Windows required", "The native Freefall Windows client requires Windows.")
            return
        try:
            executable = str(validate_executable(self.client_path.get()))
            spec = None if kind == "check" else TaskSpec(
                executable,
                validate_task(self.task.get()),
                validate_target(self.target.get()) if kind in {"private", "background"} else "",
                self.profile_revision,
            )
            profile = self.profile
            if profile is not None:
                brain_environment(profile, "validation-only", os.environ)
            if kind == "background" and profile is not None and profile.vendor == "fake":
                raise ValueError("The fake demo planner cannot run live background tasks.")
            # Validate the task before launching a brain.
            client_command(executable, kind, spec.text if spec else "", spec.target if spec else "")
            if kind == "background" and (spec is None or not preview_matches(self.preview, spec)):
                raise ValueError("Run a private dry-run for this exact app and task first.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Setup or review required", str(exc))
            return
        recipient = ("the existing Freefall brain (check its configuration)" if profile is None
                     else profile.spec + (" (local/default endpoint)" if profile.vendor in LOCAL_PROVIDERS else " (hosted)"))
        if kind == "fixture" and not messagebox.askyesno(
            "Fixture preview",
            f"Freefall will send your task text and a synthetic frame via {recipient}. "
            "The selected model may be hosted. No real screen capture or input. Continue?",
        ):
            return
        if kind == "private" and not messagebox.askyesno(
            "Private app dry-run",
            f"App: {spec.target}\nTask: {spec.text}\nModel: {recipient}\n\n"
            "A dry-run may send an app screenshot and task text to the configured model; it does not click or type. "
            "If the recipient set is new, Freefall asks before capture. Continue?",
        ):
            return
        if kind == "background" and not messagebox.askyesno(
            "Approve one live background task",
            f"App: {spec.target}\nTask: {spec.text}\nModel: {recipient}\n\n"
            "Confirm you reviewed the dry-run output. This may click or type in this app; "
            "the model may re-plan, and its actions may have real consequences. "
            "Freefall keeps its original safety gate. Type RUN in the new console to start. Continue?",
            default=messagebox.NO,
            icon=messagebox.WARNING,
        ):
            return
        # A preview is single-use. Starting any task invalidates it.
        self.preview = None
        self.active_spec = spec
        self.kind = kind
        self._busy(True)
        self.status.set("Freefall is running…")
        self._append("\n" + {"check": "Checking connection (no screen sent)", "fixture": "Fixture preview",
                              "private": "Private dry-run — see the Freefall console",
                              "background": "Live background request — confirm in the Freefall console"}[kind])
        def run() -> None:
            try:
                # One managed brain per task. Its key is only in that child's
                # environment. The console and Rust client receive just the
                # loopback endpoint and owner proof environment.
                context = managed_brain(profile, executable) if profile is not None else nullcontext(
                    BrainConnection(BRAIN, dict(os.environ)))
                with context as conn:
                    args = client_command(executable, kind, spec.text if spec else "",
                                          spec.target if spec else "", brain=conn.url,
                                          managed=profile is not None)
                    if kind in {"private", "background"}:
                        args = console_helper_command(kind, spec, conn.url, profile is not None)
                        self.process = subprocess.Popen(args, shell=False, env=conn.env,
                                                        creationflags=subprocess.CREATE_NEW_CONSOLE)
                        code = self.process.wait()
                    else:
                        with subprocess.Popen(args, shell=False, env=conn.env, stdin=subprocess.DEVNULL,
                                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                              encoding="utf-8", errors="replace",
                                              creationflags=subprocess.CREATE_NO_WINDOW) as child:
                            self.process = child
                            assert child.stdout is not None
                            for line in child.stdout:
                                self.events.put(("line", line.replace(profile.key, "[redacted]")
                                                 if profile is not None and profile.key else line))
                            code = child.wait()
                self.events.put(("done", code))
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                self.events.put(("error", str(exc)))
            finally:
                self.process = None

        threading.Thread(target=run, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self._append(value)
                elif kind == "error":
                    self._append("Error: " + value)
                    self.status.set("Freefall could not start.")
                    self.active_spec = None
                    self._busy(False)
                elif kind == "done":
                    self._append(f"Freefall exited with code {value}.")
                    if value == 0 and self.kind == "private" and self.active_spec is not None:
                        try:
                            if self._current_spec() == self.active_spec:
                                self.preview = self.active_spec
                        except (OSError, ValueError):
                            pass
                    self.active_spec = None
                    if self.preview is not None:
                        self.status.set("Dry-run exited. Review its output before running background.")
                    else:
                        self.status.set("Ready" if value == 0 else f"Client exited with code {value}; check output.")
                    self._busy(False)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _close(self) -> None:
        if self.voice_dialog is not None:
            self.voice_dialog._close()
        elif self.running:
            messagebox.showinfo("Task running", "Wait for Freefall and its console to exit. In a real task, Esc twice stops Freefall; use a normal, non-elevated window.")
        else:
            self.destroy()


def main() -> int:
    if len(sys.argv) in {6, 8} and sys.argv[1] == "--console-task":
        return console_task(*sys.argv[2:])
    if len(sys.argv) != 1:
        print("Usage: python desktop_gui.py", file=sys.stderr)
        return 2
    Desktop().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
