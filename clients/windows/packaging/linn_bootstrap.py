"""Isolated entry point installed next to the LINN GUI modules.

The original, hash-locked Freefall brain stays in its own embedded CPython.
The MSI stages matching Tk modules next to the embedded interpreter.
"""
from __future__ import annotations

from pathlib import Path
import os
import struct
import subprocess
import sys

PYTHON_MINOR = (3, 13)


def install_root(script: Path) -> Path:
    root = script.resolve().parent.parent
    required = (
        root / "bin" / "freefall-windows.exe",
        root / "brain" / "python" / "python.exe",
        root / "brain" / "python" / "Lib" / "site-packages" / "freefall" / "__init__.py",
        root / "gui" / "desktop_gui.py",
    )
    if not all(path.is_file() for path in required):
        raise RuntimeError("LINN Beta installation is incomplete. Repair or reinstall the MSI.")
    return root


def configure_runtime(root: Path, executable: Path) -> None:
    runtime = root / "brain" / "python"
    if not any(path.is_file() and executable.samefile(path)
               for path in (runtime / "python.exe", runtime / "pythonw.exe")):
        raise RuntimeError("Use the LINN Start menu shortcut to run the bundled interpreter.")
    tcl = runtime / "tcl" / "tcl8.6"
    tk = runtime / "tcl" / "tk8.6"
    for path in (runtime / "_tkinter.pyd", runtime / "tkinter" / "__init__.py",
                 runtime / "tcl86t.dll", runtime / "tk86t.dll",
                 tcl / "init.tcl", tk / "tk.tcl"):
        if not path.is_file():
            raise RuntimeError(f"Repair the LINN installation. Missing {path.name}.")
    os.environ.pop("TCLLIBPATH", None)
    os.environ["TCL_LIBRARY"] = tcl.as_posix()
    os.environ["TK_LIBRARY"] = tk.as_posix()


def configure_imports(root: Path) -> None:
    # Do not consult PYTHONPATH or execute installed third-party .pth files.
    # The launcher is run under -I, and both directories are in the installed
    # Program Files tree. Freefall and its deps come from the upstream brain.
    sys.path.insert(0, str(root / "brain" / "python" / "Lib" / "site-packages"))
    sys.path.insert(0, str(root / "gui"))


def runtime_problem(platform: str, version: tuple[int, int], pointer_bytes: int) -> str | None:
    if platform != "win32" or version != PYTHON_MINOR or pointer_bytes != 8:
        return "LINN Beta needs its bundled Windows x64 runtime. Repair the installation."
    return None


def self_test(root: Path) -> None:
    """CI-only installed smoke check: Tk initialization and fake native task.

    The original Rust client must prove the selected local brain, and the
    fake mode never uses a real desktop backend or a hosted model.
    """
    from brain_settings import ModelProfile, managed_brain
    from desktop_gui import Desktop, client_command, find_client

    import tkinter
    import _tkinter
    import sounddevice
    from importlib.metadata import version
    runtime = root / "brain" / "python"
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("Launcher isolation flags missing.")
    for module in (tkinter, _tkinter, sounddevice):
        if not Path(module.__file__).resolve().is_relative_to(runtime.resolve()):
            raise RuntimeError(f"{module.__name__} was loaded outside this install")
    if version("sounddevice") != "0.5.6" or not sounddevice.get_portaudio_version()[0]:
        raise RuntimeError("Bundled recording adapter is unavailable.")
    executable = root / "bin" / "freefall-windows.exe"
    if Path(find_client()).resolve() != executable.resolve():
        raise RuntimeError("GUI did not select its own installed client.")
    gui = Desktop(interactive=False)
    try:
        # Exercise native message delivery without taking a global shortcut,
        # adding an icon, reading windows, accessing a mic or sending input.
        import ctypes
        from ctypes import wintypes as w
        if not gui.shell.hwnd:
            raise RuntimeError("Notification window unavailable")
        send = ctypes.WinDLL("user32").SendMessageW
        send.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        send.restype = ctypes.c_ssize_t
        for message, wp, lp, expected in ((0x0312, gui.shell.KEY, 0, "show"),
                                          (gui.shell.MESSAGE, 1, 0x205, "menu")):
            send(gui.shell.hwnd, message, wp, lp)
            if gui.events.get_nowait() != ("shell", expected):
                raise RuntimeError("Native notification dispatch failed")
        from voice_control import Input, command_for
        if ctypes.sizeof(Input) != 40 or command_for("အောက်ကိုဆွဲပေးပါ။", "notepad.exe") != "scroll down":
            raise RuntimeError("F8 command mapping or Win32 INPUT layout failed")
        if gui.shell.talk or gui.talk.choice or gui.talk.active:
            raise RuntimeError("F8 must start disabled")
        gui.talk.toggle()
        gui.update_idletasks()
        if not gui.talk.dialog or gui.shell.talk:
            raise RuntimeError("F8 consent screen failed")
        gui.talk.dialog.destroy()
        gui.talk.dialog = None
        gui.withdraw()
        gui._toggle_log()
        gui._toggle_log()
        gui.kind = "fixture"
        gui._remember(0)
        if "Fixture preview" not in gui.recent.get(0):
            raise RuntimeError("Session activity failed")
        gui._clear()
        if str(gui.live_button["state"]) != "disabled":
            raise RuntimeError("Live control must start disabled")
        gui.update_idletasks()
        for variable, folder in (("tcl_library", "tcl8.6"), ("tk_library", "tk8.6")):
            loaded = Path(str(gui.tk.getvar(variable)))
            if not loaded.samefile(runtime / "tcl" / folder):
                raise RuntimeError(f"{variable} loaded from outside the installation")
        gui.task.set("အောက်ကိုဆွဲပေးပါ")
        if gui.task.get() != "အောက်ကိုဆွဲပေးပါ":
            raise RuntimeError("Burmese text round trip failed")
        if not gui.winfo_exists() or gui.profile != ModelProfile("fake", "demo"):
            raise RuntimeError("Installed GUI did not initialize in offline demo mode.")
    finally:
        gui.destroy()
    for mode, text in (("check", ""), ("fixture", "hi")):
        with managed_brain(ModelProfile("fake", "demo"), str(executable)) as conn:
            args = client_command(str(executable), mode, text, brain=conn.url, managed=True)
            result = subprocess.run(args, env=conn.env, stdin=subprocess.DEVNULL,
                                    capture_output=True, encoding="utf-8", errors="replace",
                                    shell=False, timeout=90)
            if result.returncode != 0 or "brain verified:" not in result.stdout:
                raise RuntimeError(f"Installed {mode} smoke check failed: {result.stdout}\n{result.stderr}")
            if mode == "check" and "no screen sent" not in result.stdout:
                raise RuntimeError("Connection check did not confirm no screen was sent.")
    print("LINN Beta installed GUI and verified offline fixture: PASS")


def main() -> int:
    try:
        if issue := runtime_problem(sys.platform, sys.version_info[:2], struct.calcsize("P")):
            raise RuntimeError(issue)
        root = install_root(Path(__file__))
        configure_runtime(root, Path(sys.executable))
        configure_imports(root)
        try:
            import tkinter  # noqa: F401
        except ImportError as exc:
            if sys.argv[1:] == ["--self-test"]:
                raise
            raise RuntimeError(f"Could not load Tcl/Tk ({exc}). Repair the LINN installation.") from exc
        if sys.argv[1:] == ["--self-test"]:
            self_test(root)
            return 0
        from desktop_gui import main as desktop_main
        return desktop_main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        if sys.stderr is None:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, str(exc), "LINN Beta", 0x10)
        else:
            print(f"LINN Beta: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
