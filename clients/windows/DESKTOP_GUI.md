# LINN AI Assistant — optional Freefall Windows desktop preview

A new native Tk launcher for the **original** Freefall Windows Rust client and Python brain. The original Freefall license, safety gate, privacy controls, owner handshake, protocol and command implementation remain unchanged. This preview is an additional interface, not a replacement AI engine. The optional separate LINN Beta MSI recipe below installs the launcher with the native Freefall runtime.

## Voice control on Windows

**Voice control → Windows Speech → Enable F8** opts in for this session.
Hold F8, wait for Listening, say **Open calculator**, then release. One
recognized command runs immediately. Press Esc while listening or recognizing
to cancel. Say **stop listening** or click **F8 on · Disable** to release the
shortcut. Windows Speech uses the installed English System.Speech recognizer
through a fixed local Windows PowerShell program and an in-memory audio pipe.
If it is missing, install English Speech in Windows language settings or
choose another service. No administrator access or policy changes are needed
for this app. Dictate text still provides a separate editable transcript.

**Test mic** shows signal level for three seconds on the default recording
device. Nothing is sent or executed. The F8 indicator shows the level and
elapsed time. With English speech enabled, say “Can you hear me?” or “Did
you hear my voice?” for a visual acknowledgement. Audio levels indicate
sound, not a successful transcription.

If Windows Speech struggles with a phrase, select **open notepad** or
**open calculator** in the setup dialog. Click **Teach phrase**, say a short
distinct phrase once, then **Record again** and say it once more. After
the samples match, **Enable F8**. Hold F8 and repeat the phrase to open
that app. One learned command at a time, in memory only until disabled or
closed. The matcher compares spectral patterns, so similar sounds can
trigger the command. This is not identity verification. Unmatched phrases
go to the Windows English recognizer as usual. No speech examples are
saved in the installer, user files, or logs. Switching service discards
the learned command.

| Where to speak | Supported commands |
| --- | --- |
| Any regular desktop window | Open calculator, open Notepad, volume up, volume down |
| Browser or Notepad | Scroll down, scroll up, zoom in, zoom out |
| Chrome, Edge, Firefox, Brave, Opera or Vivaldi | Next tab, previous tab, new tab, go back, go forward, find |
| Voice control | Cancel, stop listening |

Keep the same window active and the mouse over the document for scroll.
The active window is checked at the start and immediately before dispatch.
Input goes to the foreground, independently of the text task's App selector.
These short commands are **real even with the demo text profile**. They use a
separate opt-in, exact phrase list, Freefall's instant grammar for navigation,
and fixed Windows input events or two fixed Windows system applications.
They do not use the background planner, capture the screen, execute arbitrary
text, perform clicks or send messages. Speech recognition can mishear you.
A sent shortcut is not confirmation that the application handled it.
The maximum hold is 15 seconds. An expired, unrecognized or unsupported
request is discarded. Changing model or quitting disarms F8.

For Burmese choose **Local Whisper** with your own multilingual server on
127.0.0.1:8178, or explicitly enable hosted OpenAI transcription with your
key. Release automatically sends each clip to that chosen speech service.
Cloud audio may incur charges. Cancelling cannot recall audio already sent.
No recording is written to disk by the app. Only the fixed command name is
added to Details. Example commands include အောက်ကိုဆွဲပေးပါ, ချဲ့ပေးပါ and နောက် tab.

## Windows command window

Inspired by the Freefall menu bar popover and command box on macOS.
Open **LINN AI Assistant Beta** once, then use **Ctrl + Alt + Space** or
the notification icon to bring the task field forward. A right click opens
the menu. The window shortcut never starts recording
or submits a task. **Hide** or Esc when idle sends the window to the tray.
If the tray is unavailable the button minimizes instead. A shortcut conflict
is shown in the footer. Close the window with X to quit.

Enter in the task box requests **Fixture preview** with the demo profile
or **Private dry-run** with a real or external profile. Review the recipient
before continuing. The app dropdown lists eligible visible executable names
on request. Type a name directly when an app is missing. This selects an
application, not an individual document. **Client** changes the executable.
Activity holds the last 20 results in memory. Exit 0 does not guarantee
completion. **Details** shows diagnostic output which can include task data.
**Clear** empties both lists. No session log is written by the GUI.

Opening Dictate text checks whether the local speech port accepts a TCP
connection. Verify that the listener is your own trusted server. Use **Recheck**
after starting it. Hosted setup checks key presence and format locally.
Neither check verifies recognition quality or provider access.

## Launch from a source checkout (MSI users can skip to the installer section)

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


## Dictate text (manual review)

The task field now has **Dictate text**. This dialog uses Freefall's own
`audio.sources.mic_chunks`, `audio.utterance` and speech-to-text adapters.
It is separate from the brain's Live mode. No wake word, always-listening,
audio playback, or speech-to-execution is enabled.

For development from source only, install the fork in the **same full Python environment** that runs the GUI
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

1. Select Dictate text, choose service and language, then **Start recording**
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
py -3 -m unittest test_desktop_gui.py test_brain_settings.py test_voice_input.py test_voice_control.py -v
```

Tests exercise the microphone generator lifecycle with in-memory chunks,
silence/size bounds, Burmese transcript handling, the upstream local Whisper
multipart request and language using mock HTTP, refusal of redirects,
explicit hosted selection without using a real key, and manual review
without auto-execution. Actual microphone hardware, real local/server
recognition accuracy, hosted request credentials, visible Windows GUI and
Windows native installer still need testing.


## LINN AI Assistant Beta 0.5.0 — Windows x64 installer

This is a separate **opt-in** installer recipe, not an upstream Freefall
release or a signed production build. It retains the upstream build's pinned
native client, verified embedded Python download, hash-locked dependencies,
license, and packaging checks. The LINN MSI has a distinct product name,
UpgradeCode, Program Files folder and Start menu shortcut. It does not change
machine PATH or replace the upstream Freefall MSI. The default upstream
packaging command remains unchanged.

**For end users** the x64 MSI includes the isolated Python interpreter,
Tk 8.6 and the recording adapter. No separate Python, Python Launcher, pip
or audio package installation is required. Start **LINN AI Assistant Beta**
from the Start menu, keep the initial fake:demo profile, click **Check
connection** and try a **Fixture preview**. This profile does not control
real apps. Use **Model settings** to configure a real provider.
The Start menu entry always uses this installation's own interpreter.
The installer includes the pinned x64 sounddevice wheel and PortAudio.
Recording requires explicit microphone permission. Audio is not recorded
or transcribed by the installation check.

Local Whisper requires its separate multilingual server/model, as above.
The default text demo does not need these audio extras. No separate system Python, external model weights or API credentials are installed. The app does not request elevated execution on launch. MSI installation itself is per-machine
and needs normal Windows installer approval. The background review and
owner-verified brain protections are unchanged.

Build from the fork on a Windows x64 developer machine (full official x64 CPython 3.13 with Tk 8.6,
Rust and .NET build prerequisites from the original Windows README):

```powershell
pwsh clients/windows/packaging/build-msi.ps1 -HostPython python -Version 0.5.0 -LinnBeta
```

Expected output after a successful build:
`clients/windows/packaging/out/LINN-AI-Assistant-0.5.0-x64.msi`.
On a **disposable clean Windows runner only**, validate with:

```powershell
pwsh clients/windows/packaging/check-linn-beta.ps1 -Version 0.5.0 -Msi clients/windows/packaging/out/LINN-AI-Assistant-0.5.0-x64.msi
```

The check installs the MSI, verifies Apps & features, Start menu target,
required files, and unchanged machine PATH, runs the actual launcher with a system-only PATH, checks the packaged audio library and initializes the installed Tk
GUI in offline demo mode, verifies an authenticated native connection
(no screen) and a synthetic fixture task, then uninstalls it. The workflow
`.github/workflows/linn-windows-beta.yml` is scoped to the
`premiumcoder/freefall` fork's `myanmar-windows` branch, uses pinned actions
and a read-only token, and uploads the MSI and SHA-256 only after checks pass
(no release publication). GitHub Actions must be enabled in the fork; the
workflow is triggered by relevant branch pushes. A recipe or commit alone
is not evidence of a built or tested MSI.

The beta has a text-branded layout, not an official LINN logo asset.
Wake word, always-on listening,
code signing, and production Windows/live/voice validation are not part of
this build.
