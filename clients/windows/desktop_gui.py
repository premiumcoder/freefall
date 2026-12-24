"""Optional Windows-first graphical launcher for the original Freefall client.

The client and brain still own capture, planning, consent and execution.
This source launcher requires full Python with Tk; it is not part of the MSI.
"""
from __future__ import annotations

import pathlib
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox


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


def client_command(executable: str, kind: str, text: str = "", target: str = "") -> list[str]:
    """Build only supported dry-run args. No shell or consent bypass."""
    if kind not in {"check", "fixture", "private"}:
        raise ValueError("Unsupported task mode.")
    args = [executable, "--brain", BRAIN, "--mode", "dry-run", "--seconds", str(TIMEOUT_SECONDS)]
    if kind == "check":
        return [*args, "--fake"]
    text = validate_task(text)
    if kind == "fixture":
        return [*args, "--fake", "--text", text]
    return [*args, "--private", validate_target(target), "--text", text]


def console_task(executable: str, text: str, target: str) -> int:
    """Real dry-run gets a real terminal: upstream consent reads stdin."""
    try:
        args = client_command(str(validate_executable(executable)), "private", text, target)
        print("LINN AI Assistant — Freefall private dry-run. No clicking or typing.")
        print("Read the Freefall disclosure and respond only if you agree. Esc twice stops the task.")
        code = subprocess.run(args, check=False, shell=False).returncode
        print(f"\nFreefall exited with code {code}.")
    except (OSError, ValueError) as exc:
        print(f"Cannot start Freefall: {exc}")
        code = 1
    try:
        input("Press Enter to close this console.")
    except (EOFError, KeyboardInterrupt):
        pass
    return code


def find_client() -> str:
    workspace = pathlib.Path(__file__).resolve().parent.parent
    path = workspace / "target" / "release" / CLIENT_NAME
    if path.is_file():
        return str(path)
    return shutil.which(CLIENT_NAME) or ""


class Desktop(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("LINN AI Assistant | Freefall Windows preview")
        self.geometry("1050x690")
        self.minsize(850, 635)
        self.configure(bg=BG)
        self.client_path = tk.StringVar(value=find_client())
        self.target = tk.StringVar(value="notepad")
        self.task = tk.StringVar()
        self.status = tk.StringVar(value="Choose the Freefall Windows executable to start.")
        self.events: queue.Queue = queue.Queue()
        self.running = False
        self.kind = ""
        self.process: subprocess.Popen | None = None
        self._layout()
        self.after(100, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._append("Ready. Fixture mode uses a test image; private dry-run captures the selected app only.")

    def _label(self, parent, text, size=10, color=TEXT, bg=PANEL, bold=False, **kwargs):
        return tk.Label(
            parent, text=text, bg=bg, fg=color, font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs
        )

    def _button(self, parent, text, command, primary=False):
        return tk.Button(
            parent, text=text, command=command, bg=ACCENT if primary else INPUT, fg=TEXT, bd=0,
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
        self._label(header, "POWERED BY FREEFALL  /  WINDOWS PREVIEW", 9, MUTED, BG, True).pack(side="right")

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
        self._label(sidebar, "Local brain · port 8765\nDry-run only\nOriginal Freefall consent", 10, GREEN,
                    justify="left").pack(anchor="w", pady=20)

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
        entry = self._entry(main, self.task)
        entry.grid(row=4, column=0, sticky="ew", ipady=10, pady=(13, 8))
        entry.focus_set()
        actions = tk.Frame(main, bg=PANEL)
        actions.grid(row=5, column=0, sticky="ew")
        self.fixture_button = self._button(actions, "Fixture preview", lambda: self._start("fixture"))
        self.fixture_button.pack(side="left")
        self.private_button = self._button(actions, "Private dry-run", lambda: self._start("private"), primary=True)
        self.private_button.pack(side="left", padx=(8, 0))
        self._button(actions, "Clear output", self._clear).pack(side="right")
        self._label(main, "Private dry-run opens a consent console. To stop, use Esc twice in Freefall.",
                    9, MUTED, wraplength=560, justify="left").grid(row=6, column=0, sticky="w", pady=(10, 0))

        footer = tk.Frame(self, bg=BG, padx=22, pady=13)
        footer.grid(row=2, column=0, sticky="ew")
        tk.Label(footer, textvariable=self.status, bg=BG, fg=GREEN, font=("Segoe UI", 10)).pack(side="left")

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

    def _busy(self, running: bool) -> None:
        self.running = running
        for button in (self.check_button, self.fixture_button, self.private_button):
            button.configure(state="disabled" if running else "normal")

    def _start(self, kind: str) -> None:
        if self.running:
            return
        if sys.platform != "win32":
            messagebox.showerror("Windows required", "The native Freefall Windows client requires Windows.")
            return
        try:
            executable = str(validate_executable(self.client_path.get()))
            args = client_command(executable, kind, self.task.get(), self.target.get())
        except (OSError, ValueError) as exc:
            messagebox.showerror("Setup required", str(exc))
            return
        if kind == "fixture" and not messagebox.askyesno(
            "Fixture preview",
            "Freefall will send your task text and a synthetic frame to the configured brain. "
            "The selected model may be hosted. No real screen capture or input. Continue?",
        ):
            return
        if kind == "private" and not messagebox.askyesno(
            "Private app dry-run",
            "Freefall will open its own consent console for the selected app. "
            "A dry-run may send an app screenshot and task text to the configured model; it does not click or type. "
            "If the recipient set is new, Freefall asks before capture. Continue?",
        ):
            return
        self.kind = kind
        self._busy(True)
        self.status.set("Freefall is running…")
        self._append("\n" + {"check": "Checking connection (no screen sent)", "fixture": "Fixture preview",
                              "private": "Private dry-run — see the Freefall console"}[kind])
        if kind == "private":
            # The upstream consent gate refuses redirected stdin. Use a new real
            # Windows console; pass no --yes and leave the disclosure to Freefall.
            python = pathlib.Path(sys.executable)
            if python.name.casefold() == "pythonw.exe":
                python = python.with_name("python.exe")
            args = [str(python), str(pathlib.Path(__file__).resolve()), "--console-task", executable,
                    self.task.get().strip(), self.target.get().strip()]

        def run() -> None:
            try:
                if kind == "private":
                    self.process = subprocess.Popen(args, shell=False, creationflags=subprocess.CREATE_NEW_CONSOLE)
                    code = self.process.wait()
                else:
                    with subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                          creationflags=subprocess.CREATE_NO_WINDOW) as child:
                        self.process = child
                        assert child.stdout is not None
                        for line in child.stdout:
                            self.events.put(("line", line))
                        code = child.wait()
                self.events.put(("done", code))
            except (OSError, ValueError) as exc:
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
                    self._busy(False)
                elif kind == "done":
                    self._append(f"Freefall exited with code {value}.")
                    self.status.set("Ready" if value == 0 else f"Client exited with code {value}; check output.")
                    self._busy(False)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _close(self) -> None:
        if self.running:
            messagebox.showinfo("Task running", "Wait for Freefall to exit; for private dry-run use Esc twice.")
        else:
            self.destroy()


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--console-task":
        sys.exit(console_task(*sys.argv[2:]))
    if len(sys.argv) != 1:
        sys.exit("Usage: python desktop_gui.py")
    Desktop().mainloop()
