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
