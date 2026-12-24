"""Isolated entry point installed next to the LINN GUI modules.

The original, hash-locked Freefall brain stays in its own embedded CPython.
A matching full CPython with Tk is an explicit prerequisite for the GUI.
"""
from __future__ import annotations

from pathlib import Path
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


def configure_imports(root: Path) -> None:
    # Do not consult PYTHONPATH or execute installed third-party .pth files.
    # The launcher is run under -I, and both directories are in the installed
    # Program Files tree. Freefall and its deps come from the upstream brain.
    sys.path.insert(0, str(root / "brain" / "python" / "Lib" / "site-packages"))
    sys.path.insert(0, str(root / "gui"))


def runtime_problem(platform: str, version: tuple[int, int], pointer_bytes: int) -> str | None:
    if platform != "win32" or version != PYTHON_MINOR or pointer_bytes != 8:
        return "LINN Beta requires full Windows CPython 3.13 x64 with Tcl/Tk."
    return None


def self_test(root: Path) -> None:
    """CI-only installed smoke check: Tk initialization and fake native task.

    The original Rust client must prove the selected local brain, and the
    fake mode never uses a real desktop backend or a hosted model.
    """
    from brain_settings import ModelProfile, managed_brain
    from desktop_gui import Desktop, client_command, find_client

    executable = root / "bin" / "freefall-windows.exe"
    if Path(find_client()).resolve() != executable.resolve():
        raise RuntimeError("GUI did not select its own installed client.")
    gui = Desktop()
    try:
        gui.withdraw()
        gui.update_idletasks()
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
        configure_imports(root)
        try:
            import tkinter  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("Tcl/Tk is required. Repair your full CPython 3.13 installation.") from exc
        if sys.argv[1:] == ["--self-test"]:
            self_test(root)
            return 0
        from desktop_gui import main as desktop_main
        return desktop_main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"LINN Beta: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
