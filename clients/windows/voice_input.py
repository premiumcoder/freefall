"""Manual, bounded voice-to-text input for the Windows launcher.

Uses Freefall's own microphone source, silence check and STT adapters.
Nothing acts on the computer here. Audio is kept in memory, and only
transcribed after a separate user action in the dialog.
"""
from __future__ import annotations

import asyncio
from contextlib import suppress
from dataclasses import dataclass, field
from threading import Event
from typing import AsyncIterator, Mapping

from brain_settings import ModelProfile, validate_profile

RATE = 16000
MAX_SECONDS = 15
MAX_BYTES = RATE * 2 * MAX_SECONDS
MIN_BYTES = RATE * 2 // 4
LOCAL_URL = "http://127.0.0.1:8178/v1"
LANGUAGES = {"Myanmar (မြန်မာ)": "my", "English": "en", "Auto detect": ""}
BACKENDS = ("Local Whisper", "OpenAI transcription")
MAX_TRANSCRIPT = 2000


@dataclass(frozen=True)
class VoiceChoice:
    backend: str
    language: str
    key: str = field(default="", repr=False)


def voice_choice(backend: str, language: str, profile: ModelProfile | None,
                 environ: Mapping[str, str]) -> VoiceChoice:
    if backend not in BACKENDS or language not in LANGUAGES.values():
        raise ValueError("Choose a supported speech provider and language.")
    key = ""
    if backend == "OpenAI transcription":
        key = (profile.key if profile is not None and profile.vendor == "openai" else "") or environ.get("OPENAI_API_KEY", "")
        if not key:
            raise ValueError("OpenAI speech requires an OpenAI key. Apply an OpenAI model profile or set its environment key first.")
        validate_profile("openai", "gpt-4o-mini-transcribe", key)
    return VoiceChoice(backend, language, key)


async def record_pcm(stop: Event, chunks: AsyncIterator[tuple[bytes, int]] | None = None,
                     *, limit_seconds: float = MAX_SECONDS, on_chunk=None) -> bytes:
    """Collect at most 15 s of mono PCM16 from the original microphone source.

    No buffering to a file. Stop and timeout close the upstream generator
    even when no microphone chunks arrive.
    """
    if not 0 < limit_seconds <= MAX_SECONDS:
        raise ValueError("Invalid recording limit.")
    if stop.is_set():
        return b""
    if chunks is None:
        from freefall.audio.sources import mic_chunks
        chunks = mic_chunks(rate=RATE)
    # Async generators expose aclose; the caller must supply one for tests.
    stream = aiter(chunks)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + limit_seconds
    cap = int(RATE * limit_seconds) * 2
    audio = bytearray()
    pending = None
    try:
        while not stop.is_set() and len(audio) < cap and loop.time() < deadline:
            if pending is None:
                pending = asyncio.create_task(anext(stream))
            wait = min(0.1, max(0, deadline - loop.time()))
            await asyncio.wait({pending}, timeout=wait)
            if not pending.done():
                continue
            try:
                chunk, rate = pending.result()
            except StopAsyncIteration:
                break
            finally:
                pending = None
            if rate != RATE or len(chunk) % 2:
                raise ValueError("Microphone must provide 16 kHz mono PCM16.")
            if on_chunk is not None:
                on_chunk(chunk)
            audio.extend(chunk[:cap - len(audio)])
        return bytes(audio)
    finally:
        if pending is not None:
            pending.cancel()
            with suppress(asyncio.CancelledError, StopAsyncIteration):
                await pending
        closer = getattr(stream, "aclose", None)
        if closer is not None:
            await closer()


def validate_recording(pcm: bytes) -> None:
    from freefall.audio.utterance import heard_speech

    if len(pcm) % 2 or not MIN_BYTES <= len(pcm) <= MAX_BYTES:
        raise ValueError("Record at least a quarter second, up to 15 seconds.")
    if not heard_speech(pcm, RATE):
        raise ValueError("No audible speech detected. Record again.")


def transcript_text(raw: str) -> str:
    from freefall.audio.utterance import clean_transcript

    text = clean_transcript(raw)
    if not text:
        raise ValueError("No speech was recognized. Record again or type your task.")
    return review_text(text)


def review_text(value: str) -> str:
    # Human edits must not pass through the model's noise-tag cleaner again.
    text = value.strip()
    if not text or len(text) > MAX_TRANSCRIPT or not text.isprintable():
        raise ValueError("Use one printable instruction of up to 2,000 characters.")
    return text


async def transcribe_pcm(pcm: bytes, choice: VoiceChoice) -> str:
    """Call exactly the named upstream STT adapter, with no endpoint fallback."""
    from freefall.audio.stt import LocalWhisper, OpenAITranscription
    from freefall.config import DEFAULT_BASE_URLS
    from freefall.providers._http import aclose_all

    validate_recording(pcm)
    if choice.language not in LANGUAGES.values():
        raise ValueError("Unsupported speech language.")
    if choice.backend == "Local Whisper" and not choice.key:
        # Literal loopback, no proxy or redirects, no API key (upstream).
        stt = LocalWhisper("", LOCAL_URL, choice.language)
    elif choice.backend == "OpenAI transcription" and choice.key:
        validate_profile("openai", "gpt-4o-mini-transcribe", choice.key)
        # Fixed upstream default, not a config/env-supplied base URL.
        stt = OpenAITranscription("gpt-4o-mini-transcribe", choice.key,
                                  DEFAULT_BASE_URLS["openai"], language=choice.language)
    else:
        raise ValueError("Unsupported or incomplete speech configuration.")
    try:
        raw = await asyncio.wait_for(stt.transcribe(pcm, RATE), timeout=65)
        return transcript_text(raw)
    finally:
        await aclose_all()
