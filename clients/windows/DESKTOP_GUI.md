# LINN AI Assistant — optional Freefall Windows desktop preview

A new native Tk launcher for the **original** Freefall Windows Rust client and Python brain. The original Freefall license, safety gate, privacy controls, owner handshake, protocol and command implementation remain unchanged. This preview is an additional interface, not a replacement AI engine. The optional separate LINN Beta MSI recipe below installs the launcher with the native Freefall runtime.

## Launch on a Windows test PC

Prerequisites: full Python 3.11+ with Tcl/Tk, and the `freefall-windows.exe` installed or built from this fork. Follow [README.md](README.md) for the original client/brain setup. The bundled embeddable Python in upstream MSI is not a Tk installation.

From the repository root:

```powershell
py -3 clients/windows/desktop_gui.py
```

Browse to the original fork's Windows executable if not detected. Use **Check connection** first (it sends no real screen or task). The brain must already be reachable on the documented local WebSocket, or the installed real client may start its bundled brain automatically.

Try fixture preview with a **locally running demo brain**, not a production account:

```powershell
freefall brain --provider fake:demo --decider local
```

The exact command and configuration depend on the installed Freefall version; see the upstream README. Fixture preview never captures the real screen, but it sends the typed request and a test image to the configured brain, which could be a hosted model. Do not submit sensitive task text.

**Private dry-run** opens the upstream console using the selected app executable name (for example `notepad`). The client retains its native disclosure and previous-recipient consent handling. Review the recipients. Never enter or accept data sharing you do not intend. It plans only and does not post clicks or text. Here, the original client's own output is visible in its console, rather than copied into the GUI. Esc twice stops Freefall, and the console stays available after completion until Enter is pressed.

## App-scoped background control (experimental)

1. Open a disposable test app such as Notepad on a standard, non-administrator Windows desktop. Choose its executable name in the launcher.
2. Enter one low-risk task, then select **Private dry-run**. Read the Freefall console output. Exit that console.
3. If the dry-run exited with code 0, the launcher enables **Run background** for the same client path, task and target. Code 0 can also mean the task was stopped; it does not certify success.
4. Read the live approval dialog and confirm only if you reviewed the plan. The next console lists the exact app and task. Type `RUN` to authorize this single real task, or anything else to stop.
5. The upstream client handles data-sharing disclosure, privacy masking, risk checks, actual input and Escape-twice stop. Headless Freefall denies actions that require an interactive confirmation. The agent may re-plan, rather than replay the dry-run. Background may send real clicks and text to the selected app; do not use this for sensitive or destructive work.

Changing the task, selected application or executable invalidates the review; starting another task consumes it. No auto-run, whole-screen background mode, Drive mode, arbitrary shell execution or consent bypass is provided. Shell, terminal and credential-manager app names are blocked from this launcher's background mode. Windows hooks can miss Escape while an elevated app is focused; keep tasks in a normal window, and use the upstream console's stop guidance. Prefer test data and do not run as administrator.

## Validation

```powershell
cd clients/windows
py -3 -m unittest test_desktop_gui.py -v
```

Offline unit tests check command construction, capture scoping, default dry-run, no consent bypass, user text as a single argument, input validation, exact preview scope, blocklisted targets, and mocked interactive live approval. No test sends real input. Real Windows GUI display, native client execution, live background behavior, Escape stopping and disclosure rendering must still be validated on a Windows test PC. Drive mode is not enabled. See the manual voice input and LINN Beta installation sections below.

## Model settings (managed brain)

Select **Model settings** and choose either **external** (the original local
port 8765 / existing brain configuration) or a managed provider:

| Provider | Model ID |
| --- | --- |
| fake | demo (offline fixture only; live disabled) |
| openai | exact screenshot-capable OpenAI model ID |
| anthropic | exact screenshot-capable Anthropic model ID |
| gemini | exact screenshot-capable Google model ID |
| openrouter | exact vision-capable provider/model ID |
| ollama | installed vision model name/tag; local default port 11434 |
| lmstudio | loaded vision model ID; local default port 1234 |

Hosted models require a key for that provider, entered in the masked field
or inherited from the environment (the selected key only). Do not put keys
into GitHub, command arguments, task text or a config file. Applying a
profile keeps it in launcher memory for the current session; it is not a
persistent credential store. Opening settings does not reveal the previous
key. Blank key uses the environment; entering a previously typed key again
may be necessary when editing. No API requests are made by applying settings.
Hosted requests may be billed, and the model must support screenshots. The
launcher does not verify model availability or credentials ahead of a task.

Managed mode requires the **updated native Windows client from this fork**:
the first argument `--require-owner-brain` is rejected by older binaries.
It starts the fork's original Python brain using bundled Python where
available, otherwise the same full Python environment used to start the GUI
(with Freefall installed, e.g. source install according to upstream setup).
For each check/fixture/private/live task, the launcher starts an isolated,
temporary loopback brain, selects the requested provider, and stops the
child when the task/console finishes. The native client must prove that
brain's owner token before sending task data. If it stops or cannot be
verified, there is no fallback to an existing or newly started brain.
The managed config disables session logs, app notes and voice, retains
confirmations, and uses the upstream local safety checker. The separate manual voice dialog can transcribe a recording before a task starts; it never turns on the brain’s live microphone. Custom
provider URLs, custom deciders and remote servers are not enabled in this
preview. Hosted providers still receive accepted task text and selected
app frames; do not use real sensitive data during tests. Local API servers
must be started separately. Use **Check connection** before **Fixture
preview**; the connection check tests the brain handshake, not model
credentials or capability. Model changes invalidate previously reviewed
background scope. External mode keeps upstream configuration and behavior;
the launcher does not set its model or keys.

Offline tests (no real provider requests):
```powershell
cd clients/windows
py -3 -m unittest test_desktop_gui.py test_brain_settings.py -v
```

Native owner guard test: run `cargo test -p freefall-windows` from the
`clients` Rust workspace (see original README for build prerequisites).
Full native Windows build, GUI rendering, provider connectivity and real input still need verification; the separate Beta build and smoke-check recipe below does not certify a real Windows desktop task. The test suite does not
send screen captures or use any paid API.


## Myanmar voice input (manual push-to-talk preview)

The task field now has **Voice input**. This dialog uses Freefall's own
`audio.sources.mic_chunks`, `audio.utterance` and speech-to-text adapters.
It is separate from the brain's Live mode. No wake word, always-listening,
audio playback, or speech-to-execution is enabled.

Install the fork in the **same full Python environment** that runs the GUI
with its original optional microphone dependencies. From the repository
root, if you are using a source install:

```powershell
py -3 -m pip install -e ".[voice]"
py -3 clients/windows/desktop_gui.py
```

Windows microphone permission and a device supporting 16 kHz mono PCM16
are required. Use the normal (not administrator) desktop. Select a speech
service in the voice dialog:

* **Local Whisper** (default): start a trusted multilingual Whisper server
  on this PC at `http://127.0.0.1:8178/v1`. See the original project's
  [local Whisper server setup](../../README.md#voice-that-stays-on-your-mac).
  Use the Windows build of the server and a multilingual model, not an
  English-only model. The existing Freefall adapter refuses non-loopback
  URLs and HTTP redirects, ignores proxies, and sends no API key. No
  speech model or server is bundled by this change.
* **OpenAI transcription**: the existing Freefall
  `openai:gpt-4o-mini-transcribe` speech adapter, on its default official
  endpoint. Uses the current applied OpenAI profile key or the
  `OPENAI_API_KEY` environment variable. It never reuses another
  provider's key. This sends audio to OpenAI only after a separate
  confirmation; it may incur API charges. ChatGPT subscription access alone
  is not an API key. No cloud fallback from the local option.

Select **Myanmar (မြန်မာ)** to pass language code `my` to either adapter,
or choose English / auto detect. The model determines recognition quality;
Burmese accuracy has not been measured in this preview.

1. Select Voice input, choose service and language, then **Start recording**
   and approve the microphone prompt.
2. Press **Stop** or wait for the 15-second limit. Nothing is transmitted
   while recording. Near-silent, invalid or too-short clips are rejected
   with the upstream silence check. The clip stays in memory, not a WAV file.
3. Choose **Transcribe** and approve the named destination. The mic is off.
   **Discard / close** before transmission discards the recording; an
   already sent request cannot be recalled.
4. Review or edit the transcript and select **Use text**. This only inserts
   a task instruction, clears any prior background review, and never
   starts execution. The original Fixture / Private dry-run / Background
   consent flow remains unchanged.

Audio and typed credentials are not saved by the launcher. The selected
desktop planner may still receive the approved task text and selected app
frames during a later task; follow the existing disclosure and use test data.

Run the offline tests from `clients/windows` after installing the fork:

```powershell
py -3 -m unittest test_desktop_gui.py test_brain_settings.py test_voice_input.py -v
```

Tests exercise the microphone generator lifecycle with in-memory chunks,
silence/size bounds, Burmese transcript handling, the upstream local Whisper
multipart request and language using mock HTTP, refusal of redirects,
explicit hosted selection without using a real key, and manual review
without auto-execution. Actual microphone hardware, real local/server
recognition accuracy, hosted request credentials, visible Windows GUI and
Windows native installer still need testing.


## LINN AI Assistant Beta 0.1.0 — Windows x64 installer

This is a separate **opt-in** installer recipe, not an upstream Freefall
release or a signed production build. It retains the upstream build's pinned
native client, verified embedded Python download, hash-locked dependencies,
license, and packaging checks. The LINN MSI has a distinct product name,
UpgradeCode, Program Files folder and Start menu shortcut. It does not change
machine PATH or replace the upstream Freefall MSI. The default upstream
packaging command remains unchanged.

**Prerequisite for the GUI:** install full official CPython **3.13 x64**
with Tcl/Tk and the Python Launcher (`py.exe`). The separate embedded Python
included with Freefall is not a full Tk distribution. After installing the
LINN MSI, the Start menu entry **LINN AI Assistant Beta** opens its own
installed GUI and selects the packaged native client, not an unrelated
PATH binary. The GUI starts in the offline fake:demo profile by default.
Check the connection and run a Fixture preview (no real input) first.
Use Model settings for real supported models.

The launcher uses the bundled brain's installed Freefall package and
dependencies for the GUI voice/STT adapters. For microphone recording,
install the pinned optional microphone dependency into the full Python
environment (not its user-site directory; isolated mode ignores it):

```powershell
py -3.13 -m pip install sounddevice==0.5.6
py -3.13 -I -c "import tkinter, sounddevice; print('voice dependencies available')"
```

Local Whisper requires its separate multilingual server/model, as above.
The default text demo does not need these audio extras. No installer or
startup script automatically installs Python, audio dependencies, model
weights, downloads executable code, requests administrative execution on
launch, or supplies API credentials. MSI installation itself is per-machine
and needs normal Windows installer approval. The background review and
owner-verified brain protections are unchanged.

Build from the fork on a Windows x64 developer machine (full CPython 3.13,
Rust and .NET build prerequisites from the original Windows README):

```powershell
pwsh clients/windows/packaging/build-msi.ps1 -HostPython python -Version 0.1.0 -LinnBeta
```

Expected output after a successful build:
`clients/windows/packaging/out/LINN-AI-Assistant-0.1.0-x64.msi`.
On a **disposable clean Windows runner only**, validate with:

```powershell
pwsh clients/windows/packaging/check-linn-beta.ps1 -HostPython python -Msi clients/windows/packaging/out/LINN-AI-Assistant-0.1.0-x64.msi
```

The check installs the MSI, verifies Apps & features, Start menu target,
required files, and unchanged machine PATH, initializes the installed Tk
GUI in offline demo mode, verifies an authenticated native connection
(no screen) and a synthetic fixture task, then uninstalls it. The workflow
`.github/workflows/linn-windows-beta.yml` is scoped to the
`premiumcoder/freefall` fork's `myanmar-windows` branch, uses pinned actions
and a read-only token, and uploads the MSI and SHA-256 only after checks pass
(no release publication). GitHub Actions must be enabled in the fork; the
workflow is triggered by relevant branch pushes. A recipe or commit alone
is not evidence of a built or tested MSI.

The beta has a text-branded layout, not an official LINN logo asset.
System tray, wake word, always-on listening, bundled full GUI Python,
code signing, and production Windows/live/voice validation are not part of
this build.
