"""Offline checks of the graphical launcher's upstream CLI boundary."""
import contextlib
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
