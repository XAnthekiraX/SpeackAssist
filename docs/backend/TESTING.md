# Testing
> Testing strategy for the SpeakAssist backend.

## Purpose

- Defines the test layers, tools, and coverage targets.

## Scope

Includes:

- Unit tests.
- Integration tests with mocked infrastructure.

Excludes:

- End-to-end browser testing. The overlay is covered by frontend documentation.

## Definitions

- `Unit test` = A test of one module in isolation.
- `Integration test` = A test of the HTTP and WebSocket layers with mocked infrastructure.

## Tooling

- Test runner: pytest.
- Async support: pytest-asyncio.
- HTTP mocking: respx (mock httpx).
- Whisper mocking: a fake `WhisperEngine` interface.
- App fixture: FastAPI TestClient with a fresh in-memory store per test.

## Test Layers

### Unit Tests

Required modules:

- `question_detector`: pause thresholds and minimum length rules.
- `assistant_service`: context window eviction at `MAX_CONTEXT_QUESTIONS`.
- `assistant_service`: prompt construction (history, context, language).
- `assistant_service`: output parsing for valid and invalid model output.
- `markdown_writer`: export content order (chat log: speaker-turn bubbles with original text + Spanish translation, suggested answers attached to their question bubble, orphan-questions annex) and file naming.
- `config`: startup validation of environment variables.
- Pydantic schemas: every validation rule in `VALIDATIONS.md`.

### Integration Tests

Required scenarios:

- Create session returns `201`.
- Create session while active returns `409`.
- Get session returns `200` and then `404` for an unknown id.
- Stop session returns `200` and then `409` for a repeated stop.
- Export active session returns `409`.
- Export ended session returns `200` and writes a Markdown file.
- `GET /api/v1/models` returns the mocked models.
- `GET /api/v1/models` returns `503` when Ollama is mocked as down.
- Audio WS receives frames and emits events in order.
- Audio WS close stops the session automatically.
- Events WS receives `question_detected` and `suggestion_ready`.
- A second audio connection returns `WS_ALREADY_CONNECTED`.

## Mocking

- `respx` mocks `GET /api/tags` and `POST /api/chat`.
- A fake `WhisperEngine` returns fixed transcript segments and timestamps.
- No test contacts a real Ollama, a real Whisper model, or the real Google Translate endpoint.

## Coverage Targets

- Aggregate coverage of modules under `src/speakassist` MUST be at least 80%.
- Modules with 100% required coverage: `question_detector`, `markdown_writer`.

## Rules

- Every module MUST have at least one test before it is marked done.
- Tests MUST run in an isolated environment without GPU access.
- Tests MUST NOT write to the production `EXPORT_DIR`. Tests use a temporary directory.

## Related Documents

- `MODULES.md`
- `BUSINESS_RULES.md`
- `BACKEND.md`