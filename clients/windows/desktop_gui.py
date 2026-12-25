"""Optional Windows-first graphical launcher for the original Freefall client.

The client and brain still own capture, planning, consent and execution.
Source launches need Python with Tk. The LINN Beta MSI includes both.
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
from time import strftime
from windows_shell import WindowsShell, app_names
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from voice_dialog import VoiceDialog
from talk_panel import TalkPanel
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


def preview_mode(profile: ModelProfile | None) -> str:
    return "fixture" if profile and profile.vendor == "fake" else "private"


def activity_line(clock, kind, app, result):
    label = {"fixture": "Fixture preview", "private": "Private dry-run",
             "background": "Background", "check": "Connection check"}[kind]
    target = ("   ·   " + app[:26]) if app else ""
    outcome = "Could not start" if result is None else f"Exit {result}"
    return f"{clock}     {label}{target}     {outcome}"


class Desktop(tk.Tk):
    def __init__(self, *, interactive=True) -> None:
        super().__init__()
        self.title("LINN AI Assistant | Windows Beta")
        self.scale_factor = self.winfo_fpixels("1i") / 96
        self.configure(bg=BG, padx=16, pady=14)
        self.client_path = tk.StringVar(value=find_client())
        self.target = tk.StringVar(value="notepad")
        self.task = tk.StringVar()
        installed = packaged_client() is not None
        self.status = tk.StringVar(value="Voice control → Enable F8. Text tasks start in offline demo." if installed
                                   else "Select Client to locate Freefall, then check the connection.")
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
        self.talk = TalkPanel(self)
        self._layout()
        self.shell = WindowsShell(self.events, self.winfo_id(), interactive=interactive)
        self._shell_status()
        self.bind("<Escape>", self._hide)
        for field in (self.client_path, self.target, self.task):
            field.trace_add("write", self._invalidate_preview)
        self._busy(False)
        self.after(35, self._poll)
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
        self.mark = tk.PhotoImage(width=32, height=32)
        self.mark.put("#116558", to=(0, 0, 32, 32))
        for x, y, width, height in [(7, 6, 5, 20), (12, 21, 13, 5), (16, 7, 9, 4), (16, 14, 6, 4)]:
            self.mark.put("#a5f5dc", to=(x, y, x + width, y + height))
        self.iconphoto(True, self.mark)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)
        header = tk.Frame(self, bg=BG)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tk.Label(header, image=self.mark, bg=BG).pack(side="left", padx=(0, 8))
        self._label(header, "LINN Assistant", 15, TEXT, BG, True).pack(side="left")
        self.hide_button = self._button(header, "Hide", self._hide)
        self.hide_button.pack(side="right")
        self.settings_button = self._button(header, "Model settings", self._settings)
        self.settings_button.pack(side="right", padx=6)

        box = tk.Frame(self, bg=PANEL, padx=14, pady=12)
        box.grid(row=1, column=0, sticky="ew")
        box.grid_columnconfigure(0, weight=1)
        self._label(box, "ဘာလုပ်ပေးရမလဲ", 13, TEXT, PANEL, True).grid(row=0, column=0, sticky="w")
        self.task_entry = self._entry(box, self.task, width=14)
        self.task_entry.grid(row=1, column=0, sticky="ew", ipady=10, pady=8)
        self.talk_button = self._button(box, "Voice control", self.talk.toggle)
        self.talk_button.configure(bg="#116558")
        self.talk_button.grid(row=1, column=1, sticky="ns", pady=8, padx=(7, 0))
        self.task_entry.bind("<Return>", self._enter)
        self.task_entry.focus_set()
        quick = tk.Frame(box, bg=PANEL)
        quick.grid(row=2, column=0, columnspan=2, sticky="ew")
        for title, command in SAMPLES:
            sample = self._button(quick, title, lambda c=command: self._sample(c))
            sample.configure(bg=PANEL, fg="#9cd9fb", padx=6, pady=3, font=("Segoe UI", 10))
            sample.pack(side="left", padx=(0, 5))
        self.voice_button = self._button(quick, "Dictate text", self._voice)
        self.voice_button.configure(pady=3, font=("Segoe UI", 9))
        self.voice_button.pack(side="right")
        target = tk.Frame(box, bg=PANEL)
        target.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 6))
        self._label(target, "App", 10, MUTED).pack(side="left", padx=(0, 8))
        self.apps = ttk.Combobox(target, textvariable=self.target, width=13, postcommand=self._load_apps,
                                 font=("Segoe UI", 10))
        self.apps.pack(side="left", fill="x", expand=True, ipady=3)
        self._label(target, "  Model", 10, MUTED).pack(side="left", padx=6)
        tk.Label(target, textvariable=self.model_status, bg=PANEL, fg=GREEN, width=21,
                 anchor="w", font=("Segoe UI", 10)).pack(side="left")
        actions = tk.Frame(box, bg=PANEL)
        actions.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(7, 4))
        for i in range(3):
            actions.columnconfigure(i, weight=1)
        self.fixture_button = self._button(actions, "Fixture preview", lambda: self._start("fixture"))
        self.fixture_button.grid(row=0, column=0, sticky="ew")
        self.private_button = self._button(actions, "Private dry-run", lambda: self._start("private"))
        self.private_button.grid(row=0, column=1, sticky="ew", padx=6)
        self.live_button = self._button(actions, "Run background", lambda: self._start("background"), danger=True)
        self.live_button.grid(row=0, column=2, sticky="ew")
        self.hint = self._label(box, "", 9, MUTED, justify="left")
        self.hint.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))

        bar = tk.Frame(self, bg=BG)
        bar.grid(row=2, column=0, sticky="ew", pady=(10, 5))
        self._label(bar, "Activity", 12, TEXT, BG, True).pack(side="left")
        self._button(bar, "Clear", self._clear).pack(side="right")
        self.view_button = self._button(bar, "Details", self._toggle_log)
        self.view_button.pack(side="right", padx=6)
        tk.Label(self, textvariable=self.status, bg=BG, fg=GREEN, font=("Segoe UI", 10),
                 anchor="w", justify="left").grid(row=3, column=0, sticky="ew", pady=(0, 6))
        activity = tk.Frame(self, bg=PANEL)
        activity.grid(row=4, column=0, sticky="nsew")
        activity.grid_columnconfigure(0, weight=1)
        activity.grid_rowconfigure(0, weight=1)
        self.recent = tk.Listbox(activity, bg=PANEL, fg=TEXT, bd=0, highlightthickness=0,
                                 font=("Segoe UI", 10), height=3, width=20, activestyle="none",
                                 exportselection=False)
        self.recent.grid(row=0, column=0, sticky="nsew", padx=10, pady=8)
        self.log = tk.Text(activity, bg=PANEL, fg=TEXT, bd=0, wrap="word", padx=10, pady=8,
                           font=("Segoe UI", 10), height=3, width=20, state="disabled")
        self.log.grid(row=0, column=0, sticky="nsew")
        self.log.grid_remove()
        self.scroll = tk.Scrollbar(activity, command=self.recent.yview)
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.recent.configure(yscrollcommand=self.scroll.set)
        self.showing_log = False
        self._empty_history()
        footer = tk.Frame(self, bg=BG)
        footer.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        self.shortcut = self._label(footer, "", 9, MUTED, BG)
        self.shortcut.pack(side="left")
        self.check_button = self._button(footer, "Check connection", lambda: self._start("check"))
        self.check_button.pack(side="right")
        self.client_button = self._button(footer, "Client", self._browse)
        self.client_button.pack(side="right", padx=6)
        self._button(footer, "About", self._about).pack(side="right")
        self.menu = tk.Menu(self, tearoff=False)
        self.menu.add_command(label="Show LINN Assistant", command=self._show)
        self.menu.add_command(label="Toggle F8 voice control", command=self.talk.toggle)
        self.menu.add_command(label="Dictate text", command=self._voice)
        self.menu.add_command(label="Model settings", command=self._settings)
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=self._close)
        self.update_idletasks()
        self.minsize(max(self.winfo_reqwidth(), round(515 * self.scale_factor)), self.winfo_reqheight())
        self.geometry(f"{max(self.winfo_reqwidth(), round(550 * self.scale_factor))}x"
                      f"{max(self.winfo_reqheight(), round(565 * self.scale_factor))}")

    def _sample(self, command):
        self.task.set(command)
        self.task_entry.focus_set()
        self.task_entry.icursor("end")

    def _load_apps(self):
        choices = []
        for name in app_names():
            try:
                choices.append(validate_background_target(name))
            except ValueError:
                continue
        self.apps.configure(values=choices)

    def _enter(self, _event=None):
        self._start(preview_mode(self.profile))
        return "break"

    def _shell_status(self):
        self.shortcut.configure(text="Ctrl + Alt + Space" if self.shell.hotkey else "Shortcut unavailable")
        self.hide_button.configure(text="Hide" if self.shell.tray else "Minimize")

    def _hide(self, _event=None):
        if not self.running and self.grab_current() is None:
            if self.shell.tray:
                self.withdraw()
            else:
                self.iconify()
        return "break"

    def _show(self):
        self.deiconify()
        self.lift()
        dialog = self.grab_current()
        if dialog is None:
            self.task_entry.focus_force()
        else:
            dialog.winfo_toplevel().lift()

    def _shell_action(self, action):
        self._shell_status()
        if action == "refresh":
            return
        self._show()
        if action == "menu" and self.grab_current() is None:
            self.menu.tk_popup(*self.winfo_pointerxy())

    def destroy(self):
        if hasattr(self, "shell"):
            self.talk.disable()
            self.shell.close()
        super().destroy()

    def _toggle_log(self):
        self.showing_log = not self.showing_log
        hide, show = (self.recent, self.log) if self.showing_log else (self.log, self.recent)
        hide.configure(yscrollcommand="")
        hide.grid_remove()
        self.scroll.configure(command=show.yview)
        show.configure(yscrollcommand=self.scroll.set)
        show.grid()
        self.view_button.configure(text="Recent" if self.showing_log else "Details")

    def _empty_history(self):
        self.recent.delete(0, "end")
        self.recent.insert("end", "No tasks yet. Choose a sample above to get started.")
        self.recent.itemconfigure(0, foreground=MUTED)
        self.empty = True

    def _remember(self, result):
        if self.empty:
            self.recent.delete(0, "end")
            self.empty = False
        app = self.active_spec.target if self.active_spec else ""
        self.recent.insert(0, activity_line(strftime("%H:%M"), self.kind, app, result))
        if self.recent.size() > 20:
            self.recent.delete(20, "end")
        self.recent.see(0)

    def _about(self) -> None:
        messagebox.showinfo("About LINN AI Assistant",
                            "LINN AI Assistant — Windows Beta 0.5.0\n"
                            "Based on Freefall (MIT license).\n\n"
                            "Start with Check connection, then Fixture preview. "
                            "Select a screenshot-capable model for real dry-runs. "
                            "Background requires an exact reviewed task and new approval.\n\n"
                            "Use Voice control to enable F8 for immediate commands. Dictate text only fills the task box. "
                            "See the installed Desktop GUI setup guide for details.",
                            parent=self)

    def _voice(self) -> None:
        if self.running or self.voice_dialog is not None or self.talk.active or self.talk.dialog:
            return
        if sys.platform != "win32":
            messagebox.showerror("Windows required", "Voice input is part of the Windows preview.")
            return
        self.voice_dialog = VoiceDialog(self)

    def _settings(self) -> None:
        if self.running or self.voice_dialog is not None or self.talk.active or self.talk.dialog:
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
            if self.talk.choice:
                self.talk.disable()
            self.profile = profile
            self.profile_revision += 1
            self._invalidate_preview()
            self.model_status.set("External brain · port 8765" if profile is None else profile.spec)
            self.live_button.configure(state="disabled")
            self._busy(False)
            self.status.set("Model changed. Review a new preview before live control.")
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
        self._empty_history()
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
        demo = preview_mode(self.profile) == "fixture"
        self.fixture_button.configure(bg=ACCENT if demo else INPUT)
        self.private_button.configure(bg=INPUT if demo else ACCENT)
        self.hint.configure(text=("Follow the console for real tasks. Press Esc twice to stop Freefall."
                                  if running else "Enter previews a test image. Choose a real model for live control."
                                  if demo else "Enter previews the selected app. Background requires fresh approval."))
        for button in (self.talk_button, self.client_button, self.hide_button, self.check_button, self.fixture_button, self.private_button, self.settings_button, self.voice_button):
            button.configure(state="disabled" if running else "normal")
        self.live_button.configure(state="normal" if self.preview is not None and not running and not (self.profile and self.profile.vendor == "fake") else "disabled")

    def _start(self, kind: str) -> None:
        if self.running or self.voice_dialog is not None or self.talk.active or self.talk.dialog:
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
                if kind.startswith("talk"):
                    self.talk.handle(kind, value)
                elif kind == "shell":
                    self._shell_action(value)
                elif kind == "line":
                    self._append(value)
                elif kind == "error":
                    self._remember(None)
                    self._append("Error: " + value)
                    if not self.showing_log:
                        self._toggle_log()
                    self.status.set("Freefall could not start.")
                    self.active_spec = None
                    self._busy(False)
                elif kind == "done":
                    self._remember(value)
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
                        self.status.set("Client exited. See Details or the task console." if value == 0 else f"Exit {value}. Check Details or the task console.")
                    self._busy(False)
        except queue.Empty:
            pass
        self.after(35, self._poll)

    def _close(self) -> None:
        if self.talk.choice:
            self.talk.disable()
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
