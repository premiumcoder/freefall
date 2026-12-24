"""No physical input, microphone or provider usage. Outputs are intercepted."""
import base64
import ctypes
import io
import os
from pathlib import Path
import queue
import subprocess
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch
import wave

import voice_control as vc
from talk_panel import TalkPanel
from voice_input import VoiceChoice, BACKENDS
from windows_shell import WindowsShell

TARGET = vc.Target(123, 456, "chrome.exe")
PCM = b"\x00\x10" * 8000


def new_turn():
    return vc.Utterance(VoiceChoice(vc.WINDOWS, "en"), TARGET, queue.Queue())


class VoiceControlTests(unittest.TestCase):
    def test_whole_phrase_narrow_scope(self):
        for p in vc.PHRASES:
            self.assertEqual(vc.command_for(p.title() + ".", TARGET.name), p)
        for p, expected in vc.ALIASES.items():
            self.assertEqual(vc.command_for(p + "။", TARGET.name), expected)
        for p in ('Open cmd', 'open https://example.com', 'open calc.exe', 'open calculator and type',
                  'zoom in and scroll down', 'click', 'type hello', 'press control+t', 'delete file',
                  'send email', 'go back\nopen notepad', 'close tab', 'do not open calculator'):
            self.assertIsNone(vc.command_for(p, TARGET.name))
        self.assertIsNone(vc.command_for("new tab", "notepad.exe"))
        self.assertIsNone(vc.command_for("scroll down", "powershell.exe"))
        self.assertEqual(vc.command_for("အောက်ကို ဆွဲပေးပါ။", "notepad.exe"), "scroll down")

    def test_key_order_and_wheel(self):
        records = vc.input_batch("previous tab")
        self.assertEqual([(r.event.key.vk, r.event.key.flags) for r in records],
                         [(17, 0), (16, 0), (9, 0), (9, 2), (16, 2), (17, 2)])
        self.assertEqual(vc.input_batch("scroll down")[0].event.mouse.data, 2**32-360)
        self.assertEqual(vc.input_batch("scroll up")[0].event.mouse.data, 360)
        with self.assertRaises(KeyError):
            vc.input_batch("press enter")

    def test_f8_only_after_arming(self):
        shell = object.__new__(WindowsShell)
        shell.events = queue.Queue()
        shell.talk = False
        shell._dispatch(None, 0x0312, shell.TALK, 0)
        self.assertTrue(shell.events.empty())
        shell.talk = True
        shell._dispatch(None, 0x0312, shell.TALK, 0)
        self.assertEqual(shell.events.get_nowait(), ("talk_down", None))

    @patch("voice_control.execute")
    def test_hold_release_speech_to_action_works_without_text_field(self, execute):
        root = Mock()
        root.running = False
        root.grab_current.return_value = None
        root.events = queue.Queue()
        panel = TalkPanel(root)
        panel.choice = VoiceChoice(BACKENDS[0], "my")
        with patch("talk_panel.foreground", return_value=TARGET), \
             patch("talk_panel.key_down", side_effect=lambda k: k == vc.TALK_KEY), \
             patch("talk_panel.threading.Thread") as thread:
            panel.begin()
            thread.return_value.start.assert_called_once()
            turn = panel.active
        self.assertFalse(turn.released)
        with patch("talk_panel.key_down", return_value=False), \
             patch("voice_control.record_pcm", new_callable=AsyncMock, return_value=PCM), \
             patch("voice_control.transcribe_pcm", new_callable=AsyncMock, return_value="နောက် tab။"):
            panel.watch(turn)
            turn.record()
            while not root.events.empty():
                panel.handle(*root.events.get_nowait())
        execute.assert_called_once_with("next tab", TARGET)
        root.task.set.assert_not_called()
        root._start.assert_not_called()
        self.assertIsNone(panel.active)
        with self.assertRaises(vc.TalkError):
            turn.dispatch("open calculator")
        execute.assert_called_once()

    @patch("voice_control.execute")
    def test_cancel_timeout_silence_stop_or_unknown_never_act(self, execute):
        turn = new_turn()
        with self.assertRaises(vc.TalkError):
            turn.dispatch("next tab")
        turn.release()
        turn.cancel()
        with self.assertRaises(vc.TalkError):
            turn.dispatch("next tab")
        for phrase in ["stop", "cancel", "ရပ်ပါ", "delete", "next tab and reload"]:
            turn = new_turn()
            turn.release()
            try:
                self.assertIn(turn.dispatch(phrase), ("stop listening", "cancel"))
            except vc.TalkError:
                self.assertIn(phrase, ("delete", "next tab and reload"))
        with patch("voice_control.windows_speech") as offline:
            for released, audio in [(False, PCM), (True, bytes(len(PCM)))]:
                turn = new_turn()
                if released:
                    turn.release()
                with patch("voice_control.record_pcm", new_callable=AsyncMock, return_value=audio):
                    turn.record()
                self.assertEqual(turn.events.get_nowait()[0], "talk_error")
            offline.assert_not_called()
        execute.assert_not_called()

    @patch("voice_control.c.WinDLL", create=True)
    @patch("voice_control.foreground", return_value=vc.Target(999, 456, "chrome.exe"))
    def test_focus_change_never_sends(self, foreground, win):
        with self.assertRaises(vc.TalkError):
            vc.execute("next tab", TARGET)
        win.return_value.SendInput.assert_not_called()

    @patch("voice_control.system_folder", return_value=Path("System32"))
    @patch("voice_control.subprocess.run")
    def test_fixed_local_grammar_wav_stdin_only(self, run, folder):
        run.return_value = Mock(returncode=0, stdout=b"open calculator\r\n")
        with patch.dict(os.environ, {"OPENAI_API_KEY": "not-for-speech"}):
            self.assertEqual(vc.windows_speech(PCM), "open calculator")
        opts = run.call_args.kwargs
        self.assertFalse(opts["shell"])
        self.assertNotIn("OPENAI_API_KEY", opts["env"])
        with wave.open(io.BytesIO(base64.b64decode(opts["input"])), "rb") as wav:
            self.assertEqual(wav.getframerate(), 16000)
            self.assertEqual(wav.readframes(wav.getnframes()), PCM)
        for code in (0, 20, 21, 1):
            run.return_value = Mock(returncode=code, stdout=b"unknown")
            with self.assertRaises(vc.TalkError):
                vc.windows_speech(PCM)

    @unittest.skipUnless(sys.platform == "win32", "Windows English recognizer")
    def test_windows_speech_grammar_and_in_memory_audio(self):
        self.assertEqual(ctypes.sizeof(vc.Input), 40)
        try:
            self.assertEqual(vc.windows_speech(), "ready")
        except vc.TalkError as exc:
            if "recognizer missing" in str(exc):
                self.skipTest(str(exc))
            raise
        script = r"""
        $ErrorActionPreference = 'Stop'
        Add-Type -AssemblyName System.Speech
        $s = [System.Speech.Synthesis.SpeechSynthesizer]::new()
        $m = [IO.MemoryStream]::new()
        $f = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(16000,
            [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
            [System.Speech.AudioFormat.AudioChannel]::Mono)
        $s.SetOutputToAudioStream($m,$f)
        $s.Speak('open calculator')
        $s.SetOutputToNull()
        [Console]::WriteLine([Convert]::ToBase64String($m.ToArray()))
        $s.Dispose()
        """
        result = subprocess.run([str(vc.system_folder() / "WindowsPowerShell/v1.0/powershell.exe"),
                                 "-NoProfile", "-NonInteractive", "-Command", script],
                                capture_output=True, timeout=20, check=True)
        pcm = base64.b64decode(result.stdout.strip()) + bytes(32000)
        self.assertEqual(vc.windows_speech(pcm), "open calculator")


if __name__ == "__main__":
    unittest.main()
