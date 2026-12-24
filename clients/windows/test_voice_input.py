"""Offline tests for the voice-to-text boundary. No microphone or paid API."""
import asyncio
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx

from brain_settings import ModelProfile
from voice_dialog import VoiceDialog
from voice_input import (BACKENDS, LOCAL_URL, MAX_BYTES, RATE, VoiceChoice, record_pcm,
                         review_text, transcribe_pcm, transcript_text, validate_recording, voice_choice)

# Sample values for testing the upstream energy check, never played or saved.
NON_SILENT = b"\x00\x10" * (RATE // 2)
SILENT = bytes(RATE)


class VoiceChoiceTests(unittest.TestCase):
    def test_local_does_not_take_hosted_key(self):
        profile = ModelProfile("openai", "vision-model", "dummy-test-key")
        choice = voice_choice(BACKENDS[0], "my", profile, {"OPENAI_API_KEY": "dummy-env-key"})
        self.assertEqual(choice.language, "my")
        self.assertEqual(choice.key, "")

    def test_hosted_uses_only_selected_key(self):
        profile = ModelProfile("openai", "vision-model", "dummy-test-key")
        choice = voice_choice(BACKENDS[1], "my", profile, {"OPENAI_API_KEY": "dummy-env-key"})
        self.assertEqual(choice.key, profile.key)
        self.assertNotIn(profile.key, repr(choice))
        choice = voice_choice(BACKENDS[1], "", ModelProfile("anthropic", "model", "other-key"),
                              {"OPENAI_API_KEY": "dummy-env-key"})
        self.assertEqual(choice.key, "dummy-env-key")

    def test_cloud_missing_key_and_unknown_choice_fail(self):
        for backend, language in ((BACKENDS[1], "my"), ("unknown", "my"), (BACKENDS[0], "bad")):
            with self.subTest(backend=backend, language=language), self.assertRaises(ValueError):
                voice_choice(backend, language, None, {})

    def test_silence_short_malformed_and_oversized_audio_refused(self):
        for pcm in (SILENT, b"", b"x", b"x" * (MAX_BYTES + 2)):
            with self.subTest(size=len(pcm)), self.assertRaises(ValueError):
                validate_recording(pcm)
        validate_recording(NON_SILENT)

    def test_burmese_transcript_and_human_edit(self):
        self.assertEqual(transcript_text(" [BLANK_AUDIO] အောက်ကိုဆွဲပေးပါ "), "အောက်ကိုဆွဲပေးပါ")
        self.assertEqual(review_text("type (test)"), "type (test)")
        for raw in ("[noise]", "", "♪", "x" * 2001):
            with self.assertRaises(ValueError):
                transcript_text(raw)

    def test_review_does_not_start_desktop_task(self):
        dialog = Mock()
        dialog.state = "review"
        dialog.text.get.return_value = "အောက်ကိုဆွဲပေးပါ"
        VoiceDialog._use(dialog)
        dialog.parent.task.set.assert_called_once_with("အောက်ကိုဆွဲပေးပါ")
        dialog.parent._invalidate_preview.assert_called_once()
        dialog.parent._start.assert_not_called()
        dialog._destroy.assert_called_once()

    @patch("voice_dialog.messagebox.askyesno", return_value=False)
    def test_refused_upload_does_not_start_request(self, confirm):
        dialog = Mock()
        dialog.state = "recorded"
        dialog.pcm = NON_SILENT
        dialog.choice = VoiceChoice(BACKENDS[1], "my", "dummy-key")
        VoiceDialog._transcribe(dialog)
        confirm.assert_called_once()
        self.assertEqual(dialog.state, "recorded")
        self.assertEqual(dialog.pcm, NON_SILENT)
        dialog._controls.assert_not_called()


class VoiceAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_record_size_bound_and_generator_closed(self):
        closed = False

        async def source():
            nonlocal closed
            try:
                yield (NON_SILENT, RATE)
                yield (NON_SILENT, RATE)
            finally:
                closed = True

        pcm = await record_pcm(threading.Event(), source(), limit_seconds=.25)
        self.assertEqual(len(pcm), RATE // 2)
        self.assertTrue(closed)

    async def test_stop_closes_idle_stream(self):
        stop = threading.Event()
        closed = False

        async def source():
            nonlocal closed
            try:
                yield (NON_SILENT, RATE)
                await asyncio.sleep(50)
            finally:
                closed = True

        task = asyncio.create_task(record_pcm(stop, source()))
        await asyncio.sleep(.03)
        stop.set()
        pcm = await asyncio.wait_for(task, timeout=1)
        self.assertEqual(pcm, NON_SILENT)
        self.assertTrue(closed)

    async def test_record_cancel_before_open(self):
        stop = threading.Event()
        stop.set()
        self.assertEqual(await record_pcm(stop), b"")

    async def test_wrong_rate_refused_and_stream_closed(self):
        closed = False

        async def source():
            nonlocal closed
            try:
                yield (NON_SILENT, 8000)
            finally:
                closed = True

        with self.assertRaises(ValueError):
            await record_pcm(threading.Event(), source())
        self.assertTrue(closed)

    async def test_local_upstream_adapter_sends_my_hint_to_loopback(self):
        seen = []

        async def handler(request):
            seen.append(request)
            self.assertEqual(str(request.url), LOCAL_URL + "/audio/transcriptions")
            self.assertNotIn("Authorization", request.headers)
            self.assertIn(b'name="language"', request.content)
            self.assertIn(b"\r\nmy\r\n", request.content)
            return httpx.Response(200, json={"text": "အောက်ကိုဆွဲပေးပါ"})

        def mock_client(_self):
            return httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False, follow_redirects=False)

        with patch("freefall.audio.stt.LocalWhisper._client", mock_client):
            result = await transcribe_pcm(NON_SILENT, VoiceChoice(BACKENDS[0], "my"))
        self.assertEqual(result, "အောက်ကိုဆွဲပေးပါ")
        self.assertEqual(len(seen), 1)

    async def test_local_redirect_fails_without_hosted_fallback(self):
        async def handler(request):
            return httpx.Response(307, headers={"location": "https://example.invalid/upload"})

        def mock_client(_self):
            return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)

        with patch("freefall.audio.stt.LocalWhisper._client", mock_client), \
             patch("freefall.audio.stt.OpenAITranscription.transcribe", new_callable=AsyncMock) as hosted:
            with self.assertRaises(Exception):
                await transcribe_pcm(NON_SILENT, VoiceChoice(BACKENDS[0], "my"))
            hosted.assert_not_awaited()

    async def test_hosted_adapter_explicit_language_and_fixed_endpoint(self):
        with patch("freefall.audio.stt.OpenAITranscription.transcribe", new_callable=AsyncMock,
                   return_value="မြန်မာ") as transcribe, \
             patch("freefall.audio.stt.OpenAITranscription", wraps=__import__(
                 "freefall.audio.stt", fromlist=["OpenAITranscription"]).OpenAITranscription) as adapter:
            self.assertEqual(await transcribe_pcm(NON_SILENT, VoiceChoice(BACKENDS[1], "my", "dummy-key")), "မြန်မာ")
            self.assertEqual(adapter.call_args.args, ("gpt-4o-mini-transcribe", "dummy-key", "https://api.openai.com/v1"))
            self.assertEqual(adapter.call_args.kwargs, {"language": "my"})
            transcribe.assert_awaited_once_with(NON_SILENT, RATE)

    async def test_silence_never_transcribed(self):
        with patch("freefall.audio.stt.LocalWhisper.transcribe", new_callable=AsyncMock) as call:
            with self.assertRaises(ValueError):
                await transcribe_pcm(SILENT, VoiceChoice(BACKENDS[0], "my"))
            call.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
