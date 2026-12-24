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

## Validation

```powershell
cd clients/windows
py -3 -m unittest test_desktop_gui.py -v
```

Offline unit tests check command construction, capture scoping, default dry-run, no consent bypass, user text as a single argument and input validation. Real Windows GUI display, native client execution and disclosure rendering must still be validated on a Windows test PC. No live-control mode, voice recording, or installer integration is enabled by this launcher.
