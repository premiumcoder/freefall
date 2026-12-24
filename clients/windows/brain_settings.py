"""Session-only model profiles for the original Freefall brain.

A managed brain belongs to one launcher task. No key goes into a file,
command line, client process, or the GUI log. The native client must prove
the brain's owner token, and must not fall back to another brain.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from typing import Iterator, Mapping

PROVIDER_KEYS = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY", "CLAUDE_API_KEY"),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "openrouter": ("OPENROUTER_API_KEY",),
    "ollama": (),
    "lmstudio": (),
    "fake": (),
}
# The additional keys recognized by the upstream brain are excluded too.
KEY_NAMES = frozenset(
    name for names in PROVIDER_KEYS.values() for name in names
) | {
    "DEEPSEEK_API_KEY", "AI_GATEWAY_API_KEY", "OPENAI_COMPATIBLE_API_KEY",
    "OLLAMA_API_KEY", "DEEPGRAM_API_KEY", "TYPESAFE_API_KEY", "DASHSCOPE_API_KEY",
}
LOCAL_PROVIDERS = frozenset({"ollama", "lmstudio", "fake"})


@dataclass(frozen=True)
class ModelProfile:
    vendor: str
    model: str
    key: str = field(default="", repr=False)

    @property
    def spec(self) -> str:
        return f"{self.vendor}:{self.model}"


def validate_profile(vendor: str, model: str, key: str = "") -> ModelProfile:
    model = model.strip()
    if vendor not in PROVIDER_KEYS:
        raise ValueError("Choose a supported provider.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,159}", model):
        raise ValueError("Enter an exact model ID (letters, numbers and ._:/@+- only).")
    if vendor == "fake" and model != "demo":
        raise ValueError("The test provider only uses model demo.")
    if key and vendor in LOCAL_PROVIDERS:
        raise ValueError("This preview uses local servers without API keys.")
    if key and (len(key) > 4096 or not key.isascii() or not key.isprintable()
                or any(c.isspace() for c in key)):
        raise ValueError("API key must be a single printable token; do not include spaces.")
    return ModelProfile(vendor, model, key)


def clean_environment(source: Mapping[str, str]) -> dict[str, str]:
    """Remove upstream configuration overrides and known provider credentials."""
    return {k: v for k, v in source.items()
            if not k.upper().startswith("FREEFALL_") and k.upper() not in KEY_NAMES}


def brain_environment(profile: ModelProfile, token: str, source: Mapping[str, str]) -> dict[str, str]:
    profile = validate_profile(profile.vendor, profile.model, profile.key)
    result = clean_environment(source)
    aliases = PROVIDER_KEYS[profile.vendor]
    if aliases:
        key = profile.key or next((source.get(name, "") for name in aliases if source.get(name)), "")
        if not key:
            raise ValueError("Enter an API key or set the selected provider's environment variable before launch.")
        validate_profile(profile.vendor, profile.model, key)
        result[aliases[0]] = key
    result["FREEFALL_OWNER_TOKEN"] = token
    result["FREEFALL_EXIT_WITH_APP"] = "1"
    return result


def client_environment(url: str, token: str, source: Mapping[str, str]) -> dict[str, str]:
    result = clean_environment(source)
    result["FREEFALL_OWNER_TOKEN"] = token
    result["FREEFALL_OWNER_BRAIN"] = url
    return result


def brain_python(executable: str) -> Path:
    candidate = Path(executable).parent.parent / "brain" / "python" / "python.exe"
    if candidate.is_file():
        return candidate
    python = Path(sys.executable)
    return python.with_name("python.exe") if python.name.casefold() == "pythonw.exe" else python


def brain_command(python: Path, profile: ModelProfile, port: int, config: Path) -> list[str]:
    return [str(python), "-I", "-B", "-m", "freefall.cli", "serve",
            "--host", "127.0.0.1", "--port", str(port), "--config", str(config),
            "--provider", profile.spec, "--decider", "local", "--stt", "off",
            "--only-named-hosted"]


def _free_port() -> int:
    # The socket cannot be handed to the existing CLI; the client must also
    # verify the owner token in case another process wins the bind race.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_port(process: subprocess.Popen, port: int, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Managed brain exited before startup. Check the Freefall installation and Python dependencies.")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.15)
    raise RuntimeError("Managed brain did not start within the time limit.")


def _stop(process: subprocess.Popen) -> None:
    # Closing the pipe also asks the upstream exit-with-app watcher to stop.
    if process.stdin:
        try:
            process.stdin.close()
        except OSError:
            pass
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


@dataclass(frozen=True)
class BrainConnection:
    url: str
    env: dict[str, str] = field(repr=False)


@contextmanager
def managed_brain(profile: ModelProfile, executable: str) -> Iterator[BrainConnection]:
    token = secrets.token_hex(32)
    port = _free_port()
    url = f"ws://127.0.0.1:{port}/v1/session"
    env = brain_environment(profile, token, os.environ)
    with tempfile.TemporaryDirectory(prefix="linn-freefall-") as folder:
        config = Path(folder) / "profile.toml"
        # Explicit config prevents user/repo config from silently selecting a
        # second hosted service or rerouting a key. No API key is written.
        config.write_text(
            'confirmations = true\nrisk_check = "mutating"\ndrive_allowed = false\n'
            'log_sessions = false\napp_notes = false\ndata_dir = '
            + json.dumps(folder, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        child = subprocess.Popen(
            brain_command(brain_python(executable), profile, port, config),
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            shell=False, env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        try:
            _wait_for_port(child, port)
            yield BrainConnection(url, client_environment(url, token, os.environ))
        finally:
            _stop(child)
