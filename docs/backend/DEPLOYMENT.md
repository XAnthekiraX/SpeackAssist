# Deployment
> Deployment specification for the SpeakAssist backend.

## Purpose

- Defines the container build.
- Defines environment variables.
- Defines the run procedure on Fedora.

## Scope

Includes:

- Dockerfile and compose file.
- Environment variables.
- Run commands for Podman and Docker.

Excludes:

- The Audio Capturer (host component, reference implementation `audio-capturer/capturer.py`). Its contract is in `INTEGRATIONS.md`.
- The Overlay deployment. Covered by frontend documentation.

## Definitions

- `Compose file` = `docker-compose.yml` at the backend root.
- `Host networking` = The container shares the host network namespace.

## Deployment Environment

- Target: Linux Fedora with Wayland.
- Container runtime: Podman by default, Docker compatible.
- GPU is not required inside the container. Ollama uses the host GPU.

## Container Build

Dockerfile requirements:

- Base image: `python:3.12-slim`.
- Install `faster-whisper` CPU dependencies (`ctranslate2`).
- Install the project in editable layout from `pyproject.toml`.
- Expose port `8000`.
- Set the working directory to `/app`.

Compose file requirements:

- Service name: `backend`.
- Network mode: `host`.
- Bind mount `./exports` to `/app/exports`.
- Bind mount a whisper cache volume for model persistence.
- Pass all environment variables from `DEPLOYMENT.md`.

## Environment Variables

| Variable | Default | Meaning |
|----------|---------|---------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama HTTP endpoint |
| `WHISPER_MODEL_SIZE` | `small` | faster-whisper model |
| `PORT` | `8000` | Backend HTTP port |
| `LOG_LEVEL` | `info` | Logging level |
| `EXPORT_DIR` | `/app/exports` | Markdown output directory |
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

Podman:

```text
podman-compose up --build
```

Docker:

```text
docker compose up --build
```

After the container starts:

1. Confirm `GET http://127.0.0.1:8000/api/v1/config` returns `200`.
2. Confirm the host prerequisites for the Audio Capturer: `python3` and `parec` (package `pulseaudio-utils`) or `pw-record` (package `pipewire-tools`).
3. Open the Overlay in a local browser window.

The Overlay launches the Audio Capturer (`audio-capturer/capturer.py`) automatically when a session starts; no separate host binary needs to be started manually.

## Update Procedure

- Rebuild with the same commands.
- The whisper cache volume avoids re-downloading the model.
- Exported Markdown files persist in the `./exports` bind mount.

## Health Check

- `GET /api/v1/config` returns the frontend-facing constants.
- A non-`200` response indicates a startup configuration failure.

## Related Documents

- `BACKEND.md`
- `INTEGRATIONS.md`
- `SECURITY.md`
- `LOGGING.md`