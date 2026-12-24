# LINN AI Assistant — optional Freefall Windows desktop preview

A new native Tk launcher for the **original** Freefall Windows Rust client and Python brain. The original Freefall license, safety gate, privacy controls, owner handshake, protocol and command implementation remain unchanged. This preview is an additional source-only interface, not a replacement AI engine or a new MSI.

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

Offline unit tests check command construction, capture scoping, default dry-run, no consent bypass, user text as a single argument, input validation, exact preview scope, blocklisted targets, and mocked interactive live approval. No test sends real input. Real Windows GUI display, native client execution, live background behavior, Escape stopping and disclosure rendering must still be validated on a Windows test PC. Voice recording, Drive mode and installer integration are not enabled.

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
confirmations, and uses the upstream local safety checker. Custom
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
Full native Windows build, GUI rendering, provider connectivity, real input,
and installer integration must still be verified. The test suite does not
send screen captures or use any paid API.
