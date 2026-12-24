"""Offline launcher profile and managed brain lifecycle tests."""
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from brain_settings import (BrainConnection, ModelProfile, brain_command, brain_environment,
                            client_environment, managed_brain, validate_profile)
from desktop_gui import BRAIN, TaskSpec, client_command, preview_matches


class ModelSettingsTests(unittest.TestCase):
    def test_supported_profiles(self):
        for vendor, model in (("fake", "demo"), ("ollama", "qwen3-vl:8b"),
                              ("lmstudio", "vision/model"), ("openrouter", "vendor/model:free"),
                              ("gemini", "vision-model"), ("openai", "vision-model"),
                              ("anthropic", "vision-model")):
            self.assertEqual(validate_profile(vendor, model).spec, f"{vendor}:{model}")

    def test_rejects_invalid_model_vendor_secret(self):
        for args in (("unknown", "model"), ("openai", "--yes"), ("fake", "else"),
                     ("gemini", "foo\nbar"), ("ollama", "model", "dummy"),
                     ("openai", "model", "key\nother"), ("openai", "", "")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                validate_profile(*args)

    def test_key_only_in_brain_child_environment(self):
        profile = validate_profile("openai", "vision-model", "test-key-not-real")
        original = {"OPENAI_API_KEY": "old", "GOOGLE_API_KEY": "other", "PATH": "/bin",
                    "FREEFALL_DECIDER": "remote-model", "FREEFALL_OPENAI_BASE_URL": "https://example.com"}
        brain = brain_environment(profile, "token", original)
        self.assertEqual(brain["OPENAI_API_KEY"], profile.key)
        self.assertNotIn("GOOGLE_API_KEY", brain)
        self.assertNotIn("FREEFALL_DECIDER", brain)
        self.assertNotIn("FREEFALL_OPENAI_BASE_URL", brain)
        self.assertNotIn(profile.key, repr(profile))
        client = client_environment(BRAIN, "token", original)
        self.assertNotIn("OPENAI_API_KEY", client)
        self.assertNotIn("GOOGLE_API_KEY", client)
        self.assertEqual(client["FREEFALL_OWNER_BRAIN"], BRAIN)
        self.assertEqual(brain["PATH"], "/bin")
        self.assertEqual(original["OPENAI_API_KEY"], "old")

    def test_inherited_env_alias_canonicalized(self):
        env = brain_environment(ModelProfile("gemini", "vision-model"), "token",
                                {"GOOGLE_API_KEY": "fake-key", "OPENAI_API_KEY": "other"})
        self.assertEqual(env["GEMINI_API_KEY"], "fake-key")
        self.assertNotIn("GOOGLE_API_KEY", env)
        self.assertNotIn("OPENAI_API_KEY", env)

    def test_missing_key_error_does_not_echo_secret(self):
        with self.assertRaisesRegex(ValueError, "API key"):
            brain_environment(ModelProfile("openrouter", "vision-model"), "token", {})
        env = brain_environment(ModelProfile("fake", "demo"), "token", {"OPENAI_API_KEY": "secret"})
        self.assertNotIn("OPENAI_API_KEY", env)

    def test_brain_command_has_no_secret_and_is_local(self):
        args = brain_command(Path("python"), ModelProfile("openai", "vision-model", "test-key"), 1234, Path("config.toml"))
        self.assertEqual(args[args.index("--host") + 1], "127.0.0.1")
        self.assertEqual(args[args.index("--provider") + 1], "openai:vision-model")
        self.assertEqual(args[args.index("--decider") + 1], "local")
        self.assertEqual(args[args.index("--stt") + 1], "off")
        self.assertNotIn("test-key", repr(args))
        self.assertIn("--only-named-hosted", args)

    def test_managed_client_requires_exact_owner_flag_and_local_url(self):
        url = "ws://127.0.0.1:34567/v1/session"
        args = client_command("freefall-windows.exe", "private", "test", "notepad", brain=url, managed=True)
        self.assertEqual(args[1], "--require-owner-brain")
        self.assertEqual(args[args.index("--brain") + 1], url)
        self.assertNotIn("--yes", args)
        for bad in ("ws://example.org:123/v1/session", "ws://127.0.0.1:99999/v1/session", "ws://127.0.0.1:1/other"):
            with self.assertRaises(ValueError):
                client_command("freefall-windows.exe", "check", brain=bad, managed=True)
        with self.assertRaises(ValueError):
            client_command("freefall-windows.exe", "check", brain=url)

    def test_profile_change_invalidates_review(self):
        self.assertFalse(preview_matches(TaskSpec("client", "task", "notepad", 1),
                                         TaskSpec("client", "task", "notepad", 2)))

    @patch("brain_settings._wait_for_port")
    @patch("brain_settings._stop")
    @patch("brain_settings.subprocess.Popen")
    def test_managed_lifecycle_isolation(self, popen, stop, wait):
        profile = validate_profile("anthropic", "vision-model", "dummy-test-token")
        with managed_brain(profile, "freefall-windows.exe") as conn:
            self.assertIsInstance(conn, BrainConnection)
            args = popen.call_args.args[0]
            config = Path(args[args.index("--config") + 1])
            text = config.read_text()
            self.assertNotIn(profile.key, text)
            self.assertIn("confirmations = true", text)
            self.assertIn("log_sessions = false", text)
            self.assertIn("app_notes = false", text)
            self.assertEqual(popen.call_args.kwargs["env"]["ANTHROPIC_API_KEY"], profile.key)
            self.assertNotIn("ANTHROPIC_API_KEY", conn.env)
            self.assertEqual(conn.env["FREEFALL_OWNER_TOKEN"], popen.call_args.kwargs["env"]["FREEFALL_OWNER_TOKEN"])
            self.assertEqual(conn.env["FREEFALL_OWNER_BRAIN"], conn.url)
        stop.assert_called_once_with(popen.return_value)
        wait.assert_called_once()
        self.assertFalse(config.exists())

    @patch("brain_settings._wait_for_port", side_effect=RuntimeError("startup failed"))
    @patch("brain_settings._stop")
    @patch("brain_settings.subprocess.Popen")
    def test_startup_failure_stops_child(self, popen, stop, wait):
        with self.assertRaises(RuntimeError):
            with managed_brain(ModelProfile("fake", "demo"), "freefall-windows.exe"):
                self.fail("Failed startup must not yield a connection")
        stop.assert_called_once_with(popen.return_value)

    @patch("brain_settings._wait_for_port")
    @patch("brain_settings._stop")
    @patch("brain_settings.subprocess.Popen")
    def test_failed_task_stops_child(self, popen, stop, wait):
        with self.assertRaisesRegex(ValueError, "task failed"):
            with managed_brain(ModelProfile("fake", "demo"), "freefall-windows.exe"):
                raise ValueError("task failed")
        stop.assert_called_once_with(popen.return_value)


if __name__ == "__main__":
    unittest.main()
