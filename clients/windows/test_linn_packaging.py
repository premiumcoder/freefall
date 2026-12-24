"""Offline package-layout/launch tests. WiX installation is CI-only."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from desktop_gui import TaskSpec, console_helper_command, packaged_client

HERE = Path(__file__).resolve().parent
PACKAGING = HERE / "packaging"
spec = importlib.util.spec_from_file_location("linn_bootstrap", PACKAGING / "linn_bootstrap.py")
assert spec is not None and spec.loader is not None
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class LinnPackagingTests(unittest.TestCase):
    def installed_layout(self, root):
        for relative in ("gui/linn_bootstrap.py", "gui/desktop_gui.py", "bin/freefall-windows.exe",
                         "brain/python/python.exe", "brain/python/Lib/site-packages/freefall/__init__.py"):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        return root / "gui"

    def test_isolated_installed_client_preferred(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gui = self.installed_layout(root)
            self.assertEqual(packaged_client(gui), root / "bin/freefall-windows.exe")
            self.assertEqual(bootstrap.install_root(gui / "linn_bootstrap.py"), root.resolve())

    def test_missing_file_rejects_partial_install(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gui = self.installed_layout(root)
            (root / "brain/python/python.exe").unlink()
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                bootstrap.install_root(gui / "linn_bootstrap.py")

    def test_runtime_requires_windows_full_python_x64_minor(self):
        self.assertIsNone(bootstrap.runtime_problem("win32", (3, 13), 8))
        for values in (("linux", (3, 13), 8), ("win32", (3, 12), 8), ("win32", (3, 13), 4)):
            self.assertIsNotNone(bootstrap.runtime_problem(*values))

    def test_installed_console_uses_isolated_bootstrap_and_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gui = self.installed_layout(root)
            task = TaskSpec(str(root / "bin/freefall-windows.exe"), "အောက်ကိုဆွဲပေးပါ", "notepad")
            with patch("desktop_gui.__file__", str(gui / "desktop_gui.py")):
                args = console_helper_command("private", task, "ws://127.0.0.1:12345/v1/session", True)
            self.assertEqual(args[1:3], ["-I", "-B"])
            # Windows TEMP may use an 8.3 short path (RUNNER~1), while
            # Path.resolve() in the launcher expands it. Check the actual
            # bootstrap file, not the particular spelling of its path.
            self.assertTrue(Path(args[3]).samefile(gui / "linn_bootstrap.py"))
            self.assertEqual(args[4:6], ["--console-task", "private"])
            self.assertEqual(args[-4:-2], [task.text, task.target])
            self.assertEqual(args[-1], "managed")
            self.assertNotIn("--yes", args)

    def test_msi_identity_and_start_menu_distinct_from_upstream(self):
        ns = {"w": "http://wixtoolset.org/schemas/v4/wxs"}
        original = ET.parse(PACKAGING / "Freefall.wxs").getroot()
        beta = ET.parse(PACKAGING / "LinnAssistant.wxs").getroot()
        op, bp = original.find("w:Package", ns), beta.find("w:Package", ns)
        self.assertNotEqual(op.attrib["UpgradeCode"], bp.attrib["UpgradeCode"])
        self.assertNotEqual(op.attrib["Name"], bp.attrib["Name"])
        self.assertEqual(bp.attrib["Name"], "LINN AI Assistant Beta")
        self.assertIsNone(beta.find(".//w:Environment", ns))
        self.assertEqual(beta.find(".//w:Shortcut", ns).attrib["Target"], "[INSTALLFOLDER]linn-assistant.cmd")
        self.assertEqual(beta.find(".//w:Directory", ns).attrib["Name"], "LINN AI Assistant")

    def test_launcher_has_no_network_install_or_auto_admin(self):
        script = (PACKAGING / "linn-assistant.cmd").read_text()
        self.assertIn('py -3.13 -I -B "%~dp0gui\\linn_bootstrap.py"', script)
        self.assertNotIn("pip install", script.lower())
        self.assertNotIn("runas", script.lower())
        self.assertNotIn("curl ", script.lower())

    def test_upstream_default_build_preserved(self):
        script = (PACKAGING / "build-msi.ps1").read_text()
        self.assertIn("[switch] $LinnBeta", script)
        self.assertIn('else { "Freefall.wxs" }', script)
        self.assertIn('else { "Freefall-$Version-x64.msi" }', script)


if __name__ == "__main__":
    unittest.main()
