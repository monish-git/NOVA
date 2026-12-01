# NOVA 3.0 — Local-first Windows AI Assistant

A Windows desktop assistant using the locally hosted IBM Granite model through LM Studio.

## Requirements
- Windows 10/11, Python 3.11+, Node.js 20+
- LM Studio with IBM Granite 3.3 2B Instruct loaded and Local Server running at `http://127.0.0.1:1234`

## Install and launch
1. Extract the ZIP.
2. Open PowerShell in the extracted `NOVA-3.0` folder.
3. Run `Set-ExecutionPolicy -Scope Process Bypass`
4. Run `.\scripts\setup.ps1`
5. Load Granite in LM Studio and start its Local Server.
6. Run `.\scripts\start.ps1`

NOVA backend: `http://127.0.0.1:8765` (bound to localhost only).

## Features
- Premium responsive interface: Assistant, Memory, Activity, Safety, Projects and Settings.
- Local Granite chat, deterministic arithmetic, allowlisted Windows app launch, system information, browser search on request.
- SQLite local notes and action history.
- Speech synthesis replies using Windows/Electron available voices.
- Optional microphone speech-to-text and optional "Hey NOVA" wake phrase where the runtime supports it.
- `Ctrl + Space` brings NOVA to the foreground. `Ctrl + Shift + Q` quits NOVA.

## Voice limitations
Voice output uses installed OS speech voices. Speech input and wake phrase depend on Chromium/Electron speech recognition support and may require an internet-connected speech service; they are not guaranteed to work offline. The wake phrase is an opt-in in-app listener, not an always-on native Windows wake-word service.

## Safety
- No arbitrary shell or PowerShell execution.
- App launching is limited to a small allowlist.
- Local model requests stay on `127.0.0.1`.
- Browser search opens an external search provider when explicitly requested.
- Notes and activity are stored locally in SQLite.

## Troubleshooting
- Model offline: load Granite and start LM Studio's Local Server.
- Backend startup failure: inspect `backend/logs/server-error.log`.
- Voice input unavailable: use typed chat; speech recognition support varies by Windows/Electron environment.
