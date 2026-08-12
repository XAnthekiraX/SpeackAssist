# Backend
> Backend specification for the SpeakAssist containerized core.

## Purpose

- Defines the backend stack, architecture, folder structure, and coding conventions.
- Defines what the backend does NOT cover.

## Scope

Includes:

- Session lifecycle orchestration.
- Audio ingestion over WebSocket.
- Real-time transcription with Whisper.
- Question detection and answer generation with Ollama.
- Real-time bubble translation with the Google Translate web endpoint.
- Markdown export.
- REST API and WebSocket protocols.

Excludes:

- The always-on-top overlay interface. Defined by `frontend-documentation-architect`.
- The host audio capturer implementation. Its network contract is defined in `INTEGRATIONS.md`.
- Persistent data storage. Sessions are transient in memory.
- Cloud fallback. Charted as a future improvement.

## Definitions

- `Session` = An active interview assistance run, from start to stop.
- `Transcript` = The ordered list of transcribed audio segments of a session.
- `Question` = A transcribed segment classified as an interviewer question.
- `Suggested Answer` = The response generated for a question.
- `Key Points` = 3 to 5 short bullet lines that form the Suggested Answer.
- `Pre-session Context` = User-provided background information injected into every answer generation.
- `Overlay` = The frontend window that renders question and answer information.
- `Audio Capturer` = The host component that captures system audio and streams it to the backend.

## Requirements

- The backend MUST be implemented in Python 3.12.
- The backend MUST use FastAPI for REST endpoints and WebSocket connections.
- The backend MUST expose its API at base path `/api/v1`.
- The backend MUST bind to `127.0.0.1` only.
- The backend MUST keep session state in memory.
- The backend MUST support only one active session at a time.
- The backend MUST receive audio as PCM 16-bit little-endian, mono, 16 kHz.
- The backend MUST transcribe audio with `faster-whisper` running on CPU.
- The backend MUST generate answers through the Ollama HTTP API running on the host.
- The backend MUST expose REST endpoints and two WebSocket channels. See `ENDPOINTS.md`.
- The backend MUST follow the folder structure defined in this document.
- The backend MUST read all configuration from environment variables. See `DEPLOYMENT.md`.
- The backend MUST NOT require authentication.

## Constraints

- The container does not require a GPU. Ollama runs on the host and uses the GPU there.
- Whisper runs on CPU with model size `small` and int8 quantization.
- Session data is lost when the backend process stops.
- The backend must generate a Suggested Answer in less than 10 seconds on the target hardware.

## Architecture

Stack:

| Area | Technology |
|------|------------|
| Language | Python 3.12 |
| Web framework | FastAPI with Uvicorn |
| Validation | Pydantic v2 |
| Configuration | pydantic-settings from environment variables |
| Transcription | faster-whisper (`small`, int8, CPU) |
| LLM client | httpx against the Ollama HTTP API |
| Translation client | httpx against the Google Translate web endpoint |
| Logging | stdlib logging with a JSON formatter |
| Testing | pytest and pytest-asyncio |

Pattern: Layered Clean Architecture.

- Layers MUST separate API, application services, domain models, and infrastructure.
- Modules MUST be grouped by domain, not by technical layer.
- Each module MUST define its own domain models and services.
- Infrastructure clients MUST be injected into application services.

## Folder Structure

```text
speakassist-backend/
├── src/speakassist/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── routes/
│   │   │   ├── sessions.py
│   │   │   ├── models.py
│   │   │   └── websocket.py
│   │   ├── schemas/            # Pydantic request and response models
│   │   └── errors.py           # Global exception handlers
│   ├── application/
│   │   ├── session_service.py
│   │   ├── transcription_service.py
│   │   ├── question_detector.py
│   │   ├── assistant_service.py
│   │   └── export_service.py
│   ├── domain/
│   │   ├── models.py           # Session, Transcript, Question, Suggested Answer
│   │   └── events.py           # WebSocket event payload types
│   ├── infrastructure/
│   │   ├── ollama_client.py
│   │   ├── google_translate_client.py
│   │   ├── whisper_engine.py
│   │   └── markdown_writer.py
│   └── logging/
│       └── json_formatter.py
├── exports/                    # Mounted host volume for Markdown files
├── tests/
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## Conventions

- Naming: snake_case for files and functions, PascalCase for classes, UPPER_SNAKE_CASE for constants.
- Endpoints and WebSocket handlers MUST be thin. Business logic MUST live in application services.
- Modules MUST NOT import from other module application layers directly. They use services.
- Event payloads MUST use the event type contract in `domain/events.py`.
- Configuration values MUST be validated at startup in `config.py`.
- Logging MUST be structured JSON. See `LOGGING.md`.
- Errors MUST follow the global envelope. See `ERROR_HANDLING.md`.

## Dependencies

- `Ollama` HTTP API on the host at `OLLAMA_BASE_URL`.
- `Google Translate` web endpoint (outbound internet) for real-time bubble translation.
- `faster-whisper` runtime with the `small` model in the container.
- `Audio Capturer` component on the host streaming over WebSocket.
- `Overlay` frontend consuming the REST API and the events WebSocket.

## Related Documents

- `MODULES.md`
- `ENDPOINTS.md`
- `DTOs.md`
- `VALIDATIONS.md`
- `BUSINESS_RULES.md`
- `ERROR_HANDLING.md`
- `LOGGING.md`
- `INTEGRATIONS.md`
- `SECURITY.md`
- `TESTING.md`
- `DEPLOYMENT.md`