# SpeakAssist

> Desktop interview-assistance tool. It captures system audio, transcribes it in real time, and suggests concise answers using local AI models.

## 1. Overview

- SpeakAssist is a desktop tool for job interview assistance.
- The application runs as a single desktop app on the host: Tauri v2 (Rust shell) with React + Vite + TypeScript and Tailwind CSS.
- The backend orchestration (transcription, LLM, session management) is packaged as a Tauri sidecar: the application starts and stops it automatically, so there is no separate service to launch.
- A native host component captures system audio and streams it to the application's transcription engine.
- The tool assists during online job interviews.

## 2. Goal

- Provide real-time assistance during job interviews without sending interview audio to external services.
- Display the interviewer's question translated to Spanish and a short suggested answer so the user can answer naturally in the interview language.

## 3. Problem

- Job interviews require quick, accurate answers in a foreign language (English or Portuguese).
- Sending interview audio to cloud services risks privacy.
- Static preparation does not cover unexpected questions during the interview.
- The current alternative is preparing fixed answer lists, which do not adapt to the actual questions.

## 4. Target Users

- Primary user: the project owner, a developer attending online job interviews.
- Usage scenario: an online interview in English or Portuguese. The user starts a session, the tool transcribes the interviewer's audio, and the user reads the translated question and the suggested answer on an always-on-top overlay.

## 5. Scope

Includes:

- System audio capture on Linux through a native host component.
- Real-time transcription with automatic language detection.
- Real-time translation of the transcript to Spanish.
- Speaker toggle (Entrevistador / Yo) that triggers question translation and answer suggestion generation.
- Chat-style overlay with per-speaker bubbles (transcription + translation).
- Always-on-top overlay with a hotkey toggle.
- Pre-session context injection.
- Manual session control.
- Manual export of the session to a Markdown file.
- Single desktop application with the backend bundled as a Tauri sidecar.

Does NOT include:

- Microphone capture.
- Raw audio storage or audio playback.
- Automatic session archiving.
- Windows support in the MVP.
- Cloud-first processing. Cloud services are only an optional fallback.

## 6. Main Functionalities

- `[MVP]` Capture system audio on the host and stream it to the application while a session is active.
- `[MVP]` Transcribe audio in real time and detect the interview language automatically.
- `[MVP]` Detect interviewer questions through the manual Entrevistador/Yo toggle.
- `[MVP]` Translate the transcript and each question to Spanish and show them in the chat overlay.
- `[MVP]` Generate a suggested answer as a single context-aware answer in the interview language plus its Spanish translation.
- `[MVP]` Accept pre-session context (role, stack, projects, relevant information) and include it in every answer generation.
- `[MVP]` Set the CEFR answer level (A1–C2) inside the context toggle; suggested answers are written at that level.
- `[MVP]` List the installed Ollama models (`ollama list`) and let the user select the model per session.
- `[MVP]` Start and stop a session manually. The session captures continuous audio until it is stopped.
- `[MVP]` Export the current session to a Markdown file using a manual action.
- `[MVP]` Show the overlay always on top and toggle its visibility with the hotkey Ctrl+Alt+S.
- `[MVP]` Render the interface in Spanish, with an i18n structure prepared for future languages.

## 7. Requirements

### Functional Requirements

- Users may enable a toggle to write pre-session context before starting a session; sessions can start without context.
- When provided, the system includes the pre-session context in every answer generation.
- Users start a session with a button in the overlay.
- Users stop a session with a button in the overlay.
- While a session is active, the system captures continuous system audio without interruption.
- The system detects each interviewer question within the continuous transcript.
- The system translates each detected question to Spanish.
- The system shows each translated question in the overlay.
- The system generates a single context-aware suggested answer for each detected question.
- The system generates the suggested answer in the interview language.
- The system detects the interview language automatically from the audio.
- The overlay lists all models returned by `ollama list`.
- The model selected in the overlay is used for answer generation during the session.
- The overlay is always on top while the session runs.
- The hotkey Ctrl+Alt+S toggles the overlay visibility.
- The interface default language is Spanish.
- The i18n structure allows adding new interface languages through locale files.
- Users export the current session to a Markdown file with an export action in the overlay.
- The exported Markdown file contains the pre-session context and the chat log: speaker-turn bubbles in time order, each with the original text and its Spanish translation (when available), with the suggested answers attached to the bubble of their question.

### Non-Functional Requirements

- The MVP runs on Linux Fedora with Wayland.
- The application runs as a single native desktop app; the backend sidecar starts and stops with it.
- The audio capturer runs as a native host component, outside the backend sidecar.
- The system generates a suggested answer in less than 10 seconds on the target hardware.
- The target hardware is a GPU with 4 GB of VRAM.
- AI models must fit in 4 GB of VRAM. Use q4 quantization with 7B-class models.
- The core flow works without internet access. Cloud services are optional. Exception: real-time bubble translation uses the Google Translate web endpoint and requires outbound internet access.
- The tool must not depend on a specific interview platform (Meet, Zoom, Teams or another).

## 8. Main Flows

Flow 1 — Session:

```text
User optionally enables "Añadir contexto" and writes pre-session context
  -> User presses Start Session
  -> Host audio capturer streams system audio to the application
  -> Whisper transcribes continuously
  -> User presses Stop Session
```

Flow 2 — Question to Answer:

```text
Continuous transcript (chat bubbles with transcription + translation)
  -> User switches the toggle to Yo
  -> Last interviewer segment becomes the question
  -> Question translated to Spanish
  -> Ollama generates a single context-aware answer + its Spanish translation (using the pre-session context when provided)
  -> Assistant AI bubble shown in the chat
```

Flow 3 — Export:

```text
User presses Export
  -> Session written to a Markdown file as a chat log
  -> Each speaker-turn bubble: original text + Spanish translation (mm:ss)
  -> Suggested answers attached to the bubble of their question
```

## 9. Technologies

- Application shell = Tauri v2 (Rust). It builds one desktop artifact and manages the lifecycle of the backend sidecar and the audio capturer.
- Speech-to-text = Whisper through faster-whisper. Default model size `small` (int8, CPU).
- Local LLM = Ollama. The user selects the model from `ollama list`. Ollama runs as an external local service and uses the host GPU. Default models installed on the host are user-managed.
- Overlay interface = React + Vite + TypeScript and Tailwind CSS rendered inside the Tauri shell. Runs on the host.
- Backend orchestration = Python 3.12 with FastAPI. Runs as a Tauri sidecar on CPU.
- Audio capture = PipeWire/PulseAudio monitor (native host component, Linux MVP). Streams PCM 16-bit mono 16 kHz to the backend over WebSocket.
- Audio transport (host to application sidecar) = WebSocket binary frames.
- Translation = Google Translate web endpoint (fast, non-LLM, ~100–500 ms per bubble) for real-time bubble translation.
- Answer generation = local LLM through Ollama. The selected model generates the suggested answers.
- Question detection = manual speaker toggle (Entrevistador/Yo); silence-pause detection is superseded.
- Context window = pre-session context plus the last 5 questions and answers.
- Interface languages = i18n with locale files. Default locale is Spanish.
- Cloud fallback = charted as a future improvement. No provider selected.

## 10. Integrations

- Ollama local API: model listing and answer generation.
- Google Translate web endpoint: real-time bubble translation.
- PipeWire/PulseAudio monitor: system audio capture (host component, Linux).
- Cloud fallback provider: optional, `[Pending]`.

## 11. Constraints

- The GPU has 4 GB of VRAM. AI models must run with q4 quantization (7B class).
- The MVP targets Linux Fedora with Wayland.
- The backend sidecar does not capture system audio itself. The audio capturer runs as a native host component launched by the application.
- Wayland restricts always-on-top `xdg_toplevel` windows and has no keep-above request. The overlay runs as a `wlr-layer-shell` surface on the `overlay` layer (level 3): it stacks above every normal window and above Quickshell (`top` layer), has no Hyprland decorations or taskbar entry, and its position/size are controlled via margins and the GTK size request rather than `setPosition`/`setSize`. On X11 it degrades to a regular always-on-top window.
- The interview platform is not fixed. The tool must not depend on a specific platform.
- The interface default language is Spanish.
- The core flow is local. Cloud services are optional and secondary.

## 12. MVP

```text
Pre-session context (role, stack, projects) -> injected into the LLM
        |
System audio (native host capturer)
        |
Whisper -> real-time transcription with language detection
        |
Question detected from the transcript
        |
Question translated to Spanish -> shown in the overlay
        |
Ollama generates a single context-aware answer in the interview language
        |
Always-on-top overlay (toggle with Ctrl+Alt+S)
        |
Manual export of the session to Markdown
```

## 13. Future Improvements

- Windows support with a WASAPI loopback capturer.
- Automatic session archiving and session history in the interface.
- Cloud fallback provider configuration for answer generation.
- Silence detection and automatic question segmentation.
- Structured pre-session context templates (role, stack, projects).
- Interface languages beyond Spanish.

## 14. Open Questions

- Which Ollama models are preloaded on the host for hardware testing by default?

## 15. Decisions

### Confirmed

- The application is a single Tauri v2 desktop app. The backend Python/FastAPI runs as a Tauri sidecar started and stopped by the app; no separate service is launched by the user.
- A native host component captures system audio and is launched by the application.
- The backend runs on CPU with Python 3.12 and FastAPI.
- Audio flows from the host capturer to the backend sidecar over a WebSocket as PCM 16-bit mono 16 kHz frames.
- Podman/Docker are no longer part of the runtime; they may be used only as optional development tooling.
- Whisper performs real-time transcription with automatic language detection. Default model size `small`, int8, CPU.
- Ollama runs on the host and uses the host GPU. The backend connects with HTTP at `127.0.0.1:11434`.
- The interface reads `ollama list` so the user selects the model per session.
- Question detection is manual: the Entrevistador/Yo toggle marks the current speaker and, when switching to "Yo", the last interviewer segment becomes the question.
- The transcript is translated to Spanish in real time (`latest` or `all` modes).
- The question is translated to Spanish.
- The suggested answer is generated in the interview language plus its Spanish translation.
- The suggested answer is written at the session's CEFR answer level (A1–C2) when one is set.
- Real-time bubble translation uses the Google Translate web endpoint; answer generation uses the selected Ollama model.
- The suggested answer is a single context-aware answer plus its Spanish translation.
- The Active state renders as a chat: interviewer bubbles on the left, user bubbles on the right, and an Assistant AI bubble with the suggestions.
- When provided, the pre-session context is injected into every answer generation.
- The LLM context window is the optional pre-session context plus the last 5 questions and answers.
- Sessions start and stop manually and capture continuous audio.
- Sessions are transient in memory. No database exists.
- Sessions are exported manually to Markdown into `EXPORT_DIR` (default `~/.local/share/speakassist/exports`).
- The overlay is an always-on-top Tauri v2 window on the host (React + Vite + TypeScript, Tailwind CSS).
- The overlay is draggable, resizable, and collapses to a 56 px Floating Chip.
- The overlay visibility toggles with a configurable global hotkey. Default `Ctrl+Alt+S`. A visible toggle button is always available.
- The overlay shows four view states: Presentation, Idle, Active, and Ended.
- The interface default language is Spanish with i18n readiness. Locale files `es.json` and `en.json` exist; no interface language selector is visible in the MVP.
- The interview language is selected at session start: Auto (detect), English, or Portuguese. Auto is the default.
- Each app launch starts with a blank form. No preferences persist, except the first-launch presentation flag (`speakassist.presentationSeen` in `localStorage`).
- The MVP targets Linux Fedora with Wayland.
- Windows support is a future extension.
- Cloud fallback is charted as a future improvement.

### Pending

- Default Ollama models preloaded on the host.