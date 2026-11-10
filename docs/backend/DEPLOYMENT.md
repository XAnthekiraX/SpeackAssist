# Deployment
> Deployment specification for the SpeakAssist backend sidecar.

## Purpose

- Defines how the backend sidecar is built and bundled into the desktop application.
- Defines environment variables.
- Defines the run procedure on Fedora.

## Scope

Includes:

- Backend sidecar build and Tauri registration.
- Environment variables.
- Run procedure.

Excludes:

- The Audio Capturer (native host component, reference implementation `audio-capturer/capturer.py`). Its contract is in `INTEGRATIONS.md`.
- The Overlay deployment. Covered by frontend documentation.

## Definitions

- `Sidecar` = The Python/FastAPI backend process bundled with the Tauri app and started/stopped by it.
- `Sidecar binary` = The self-contained backend executable produced at build time.

## Deployment Environment

- Target: Linux Fedora with Wayland.
- Application runtime: Native Tauri application on the host.
- GPU is not required inside the application. Ollama uses the host GPU.

## Sidecar Build

- The backend is packaged as a self-contained executable and registered as a Tauri sidecar in `src-tauri/tauri.conf.json`.
- The sidecar listens on `127.0.0.1:8000` and exposes `/api/v1`.
- Build requirements: Python 3.12, `faster-whisper` CPU dependencies (`ctranslate2`), and the project dependencies from `pyproject.toml`.
- The Whisper model cache is persisted in a user cache directory outside the artifact.
- The `exports` directory is resolved at runtime from `EXPORT_DIR`.
- The Tauri app starts the sidecar on launch and terminates it on exit.
- No Dockerfile or docker-compose.yml is required for the final deployment.

## Development with Compose (optional)

- Compose is optional and only for backend development.
- Service name: `backend`.
- Network mode: `host`.
- Bind mount `./exports` to `/app/exports`.
- Bind mount a whisper cache volume for model persistence.
- Pass all environment variables from this document.

## Environment Variables

| Variable | Default | Meaning |
|----------|---------|---------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama HTTP endpoint |
| `WHISPER_MODEL_SIZE` | `small` | faster-whisper model |
| `PORT` | `8000` | Backend HTTP port |
| `LOG_LEVEL` | `info` | Logging level |
| `EXPORT_DIR` | `~/.local/share/speakassist/exports` | Markdown output directory |
| `MAX_CONTEXT_QUESTIONS` | `5` | Conversation bubble history window size for suggestions |
| `PAUSE_QUESTION_THRESHOLD_MS` | `1500` | Pause that ends a bubble (used for `latest` bubble translation) |
| `MIN_QUESTION_LENGTH` | `2` | Minimum words for a question (legacy, not used by the current pipeline) |

All variables MUST be validated at startup in `config.py`.

## Secrets

- The backend requires no secrets.
- No environment file with credentials is needed.

## Database Migrations

- No database exists.
- No migration step is required on deploy.

## Run Procedure

Tauri Application (Production):

```text
cd speakassist-frontend
npm install && npm run tauri build
```

The AppImage will be generated in `src-tauri/target/release/bundle/appimage/`.

Development Mode:

```text
cd speakassist-frontend
npm install && npm run tauri dev
```

After the application starts:

1. Confirm `GET http://127.0.0.1:8000/api/v1/config` returns `200`.
2. Confirm the host prerequisites for the Audio Capturer: `python3` and `parec` (package `pulseaudio-utils`) or `pw-record` (package `pipewire-tools`).
3. The overlay is launched automatically as part of the Tauri application.

The Audio Capturer (`audio-capturer/capturer.py`) is launched automatically by the Tauri application when a session starts; no separate host binary needs to be started manually.

## Update Procedure

- Rebuild with the same commands.
- The user cache directory keeps the Whisper model, avoiding a re-download.
- Exported Markdown files persist in `EXPORT_DIR`.

## Health Check

- `GET /api/v1/config` returns the frontend-facing constants.
- A non-`200` response indicates a startup configuration failure.

## Related Documents

- `docs/backend/BACKEND.md`
- `docs/backend/INTEGRATIONS.md`
- `docs/backend/SECURITY.md`
- `docs/backend/LOGGING.md`
- `docs/frontend/FRONTEND.md`