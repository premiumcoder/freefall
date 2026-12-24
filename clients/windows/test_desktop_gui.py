"""Offline checks of the graphical launcher's upstream CLI boundary."""
import unittest

from desktop_gui import BRAIN, client_command, validate_target, validate_task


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


if __name__ == "__main__":
    unittest.main()
