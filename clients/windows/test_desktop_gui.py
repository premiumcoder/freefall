"""Offline checks of the graphical launcher's upstream CLI boundary."""
import contextlib
import queue
from brain_settings import ModelProfile
from desktop_gui import preview_mode, activity_line
from voice_dialog import speech_ready
from voice_input import BACKENDS
from windows_shell import WindowsShell
import io
import pathlib
import unittest
from unittest.mock import patch

from desktop_gui import (
    BRAIN,
    TaskSpec,
    client_command,
    console_task,
    preview_matches,
    validate_background_target,
    validate_target,
    validate_task,
)


class DesktopLauncherTests(unittest.TestCase):
    def test_enter_only_previews(self):
        self.assertEqual(preview_mode(ModelProfile("fake", "demo")), "fixture")
        self.assertEqual(preview_mode(None), "private")
        self.assertEqual(preview_mode(ModelProfile("ollama", "vision")), "private")

    def test_activity_metadata(self):
        self.assertEqual(activity_line("10:23", "private", "notepad", 0),
                         "10:23     Private dry-run   ·   notepad     Exit 0")
        self.assertIn("Could not start", activity_line("12:00", "fixture", "", None))

    def test_shell_dispatch_only_opens_window_or_menu(self):
        shell = object.__new__(WindowsShell)
        shell.events = queue.Queue()
        for msg, wp, lp in [(0x0312, shell.KEY, 0), (shell.MESSAGE, 1, 0x202),
                            (shell.MESSAGE, 1, 0x205), (shell.MESSAGE, 1, 0x200)]:
            shell._dispatch(None, msg, wp, lp)
        self.assertEqual(list(shell.events.queue), [("shell", "show"), ("shell", "show"), ("shell", "menu")])

    def test_voice_preflight_no_cloud_fallback(self):
        with patch("voice_dialog.socket.create_connection", side_effect=OSError) as connect:
            ok, note = speech_ready(BACKENDS[0], None, {})
            connect.assert_called_once_with(("127.0.0.1", 8178), timeout=0.25)
            self.assertFalse(ok)
            self.assertIn("8178", note)
            self.assertFalse(speech_ready(BACKENDS[1], None, {})[0])
            self.assertEqual(connect.call_count, 1)

    def test_connection_check_cannot_capture(self):
        args = client_command("freefall-windows.exe", "check")
        self.assertIn("--fake", args)
        self.assertNotIn("--text", args)
        self.assertEqual(args[args.index("--mode") + 1], "dry-run")
        self.assertEqual(args[args.index("--brain") + 1], BRAIN)

    def test_fixture_no_real_input(self):
        args = client_command("freefall-windows.exe", "fixture", "အောက်ကိုဆွဲပေးပါ")
        self.assertIn("--fake", args)
        self.assertEqual(args[args.index("--text") + 1], "အောက်ကိုဆွဲပေးပါ")
        self.assertNotIn("--yes", args)

    def test_private_is_scoped_and_keeps_consent(self):
        args = client_command("C:/Program Files/Freefall/bin/freefall-windows.exe", "private", "check window", "msedge.exe")
        self.assertEqual(args[args.index("--private") + 1], "msedge.exe")
        self.assertEqual(args[args.index("--mode") + 1], "dry-run")
        for forbidden in ("--yes", "--fake", "--show-password-managers", "drive", "background"):
            self.assertNotIn(forbidden, args)

    def test_text_is_one_argument(self):
        text = 'type "--yes" & echo test'
        args = client_command("freefall-windows.exe", "fixture", text)
        self.assertEqual(args[-2:], ["--text", text])

    def test_invalid_input(self):
        for text in ("", " ", "one\ntwo", "x" * 2001):
            with self.assertRaises(ValueError):
                validate_task(text)
        for name in ("", "C:/app.exe", "--yes", "msedge.exe;cmd", "app name"):
            with self.assertRaises(ValueError):
                validate_target(name)
        with self.assertRaises(ValueError):
            client_command("freefall-windows.exe", "drive", "anything")

    def test_windows_executable_names(self):
        self.assertEqual(validate_target(" notepad "), "notepad")
        self.assertEqual(validate_target("msedge.exe"), "msedge.exe")


    def test_live_background_is_app_scoped(self):
        args = client_command("freefall-windows.exe", "background", "click search", "msedge.exe")
        self.assertEqual(args[args.index("--mode") + 1], "background")
        self.assertEqual(args[args.index("--private") + 1], "msedge.exe")
        self.assertEqual(args[args.index("--text") + 1], "click search")
        self.assertEqual(args[args.index("--seconds") + 1], "60")
        for flag in ("--yes", "--fake", "--show-password-managers", "drive"):
            self.assertNotIn(flag, args)

    def test_blocked_live_shell_or_credential_targets(self):
        for name in ("cmd", "PowerShell.EXE", "pwsh", "WindowsTerminal.exe", "conhost.exe",
                     "CredentialUIBroker", "Bitwarden.exe", "ApplicationFrameHost.exe"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                client_command("freefall-windows.exe", "background", "type hello", name)
        self.assertEqual(validate_background_target("notepad.exe"), "notepad.exe")

    def test_background_needs_a_target(self):
        with self.assertRaises(ValueError):
            client_command("freefall-windows.exe", "background", "click search")

    def test_exact_preview_scope(self):
        review = TaskSpec("C:/Freefall/freefall-windows.exe", "find text", "notepad")
        self.assertTrue(preview_matches(review, review))
        self.assertFalse(preview_matches(None, review))
        for changed in (
            TaskSpec(review.executable, "send text", review.target),
            TaskSpec(review.executable, review.text, "msedge"),
            TaskSpec("D:/Freefall/freefall-windows.exe", review.text, review.target),
        ):
            self.assertFalse(preview_matches(review, changed))

    @patch("desktop_gui.validate_executable", return_value=pathlib.Path("freefall-windows.exe"))
    @patch("desktop_gui.subprocess.run")
    @patch("desktop_gui.sys.stdin.isatty", return_value=True)
    @patch("builtins.input", return_value="n")
    def test_live_console_denial_starts_nothing(self, _input, _tty, runner, _exe):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(console_task("background", "freefall-windows.exe", "click search", "notepad"), 1)
        runner.assert_not_called()

    @patch("desktop_gui.validate_executable", return_value=pathlib.Path("freefall-windows.exe"))
    @patch("desktop_gui.subprocess.run")
    @patch("desktop_gui.sys.stdin.isatty", return_value=False)
    @patch("builtins.input", return_value="RUN")
    def test_live_console_noninteractive_refuses(self, _input, _tty, runner, _exe):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(console_task("background", "freefall-windows.exe", "click search", "notepad"), 1)
        runner.assert_not_called()

    @patch("desktop_gui.validate_executable", return_value=pathlib.Path("freefall-windows.exe"))
    @patch("desktop_gui.subprocess.run")
    @patch("desktop_gui.sys.stdin.isatty", return_value=True)
    @patch("builtins.input", side_effect=["RUN", ""])
    def test_live_console_confirmed_uses_original_client(self, _input, _tty, runner, _exe):
        runner.return_value.returncode = 0
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(console_task("background", "freefall-windows.exe", "click search", "notepad"), 0)
        args = runner.call_args.args[0]
        self.assertEqual(args[args.index("--mode") + 1], "background")
        self.assertEqual(args[args.index("--private") + 1], "notepad")
        self.assertNotIn("--yes", args)
        self.assertFalse(runner.call_args.kwargs["shell"])

    @patch("desktop_gui.subprocess.run")
    @patch("builtins.input", return_value="")
    def test_console_rejects_drive_mode(self, _input, runner):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(console_task("drive", "freefall-windows.exe", "click", "notepad"), 1)
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
