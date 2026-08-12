# Endpoints
> HTTP and WebSocket contract for the SpeakAssist backend.

## Purpose

- Defines every REST endpoint.
- Defines the two WebSocket channels and their message types.
- Defines the base path and status codes.

## Scope

Includes:

- `POST /api/v1/sessions`
- `GET /api/v1/sessions/{session_id}`
- `POST /api/v1/sessions/{session_id}/stop`
- `POST /api/v1/sessions/{session_id}/export`
- `POST /api/v1/sessions/{session_id}/speaker`
- `POST /api/v1/sessions/{session_id}/translation-mode`
- `GET /api/v1/models`
- `GET /api/v1/config`
- `WS /api/v1/sessions/{session_id}/audio`
- `WS /api/v1/sessions/{session_id}/events`

Excludes:

- Payload schemas. See `DTOs.md`.
- Validation rules. See `VALIDATIONS.md`.
- Error envelope details. See `ERROR_HANDLING.md`.

## Definitions

- `REST` = The JSON HTTP API under `/api/v1`.
- `Audio WS` = The WebSocket channel used by the Audio Capturer.
- `Events WS` = The WebSocket channel used by the Overlay.
- `Frame` = A binary WebSocket message containing PCM audio.

## Base Path

- All REST endpoints are under `/api/v1`.
- No version negotiation occurs beyond the path prefix.

## REST Endpoints

### POST /api/v1/sessions

Creates and starts a session.

- Authentication: none.
- Body: `SessionCreateRequest`.
- Success: `201` with `SessionStatusResponse`.
- Errors: `422` `VALIDATION_ERROR`, `409` `SESSION_ALREADY_ACTIVE`.

### GET /api/v1/sessions/{session_id}

Returns session status and counters.

- Authentication: none.
- Path: `session_id` UUID.
- Success: `200` with `SessionStatusResponse`.
- Errors: `404` `SESSION_NOT_FOUND`, `422` `VALIDATION_ERROR`.

### POST /api/v1/sessions/{session_id}/stop

Stops the session.

- Authentication: none.
- Path: `session_id` UUID.
- Success: `200` with `SessionStatusResponse`.
- Errors: `404` `SESSION_NOT_FOUND`, `409` `SESSION_NOT_ACTIVE`, `422` `VALIDATION_ERROR`.

### POST /api/v1/sessions/{session_id}/export

Generates the Markdown export of an ended session.

- Authentication: none.
- Path: `session_id` UUID.
- Success: `200` with `ExportResponse`.
- Errors: `404` `SESSION_NOT_FOUND`, `409` `SESSION_NOT_ENDED`, `422` `VALIDATION_ERROR`.

### POST /api/v1/sessions/{session_id}/speaker

Sets the current speaker role ("Entrevistador" toggle).

- Authentication: none.
- Path: `session_id` UUID.
- Body: `SpeakerRequest`.
- Success: `200` with `SessionStatusResponse`.
- Behavior: future transcript segments are tagged with the given speaker.
- The toggle ends the previous speaker turn: in `latest` translation mode the finished bubble is translated now.
- Behavior when `speaker` is `user`: the last `interviewer` segment becomes the current question and answer generation starts (async `question_detected` + `suggestion_ready`/`suggestion_failed`). If the last interviewer segment is already registered as a question, the existing `QUESTION_ALREADY_ANSWERED` rule applies.
- Errors: `404` `SESSION_NOT_FOUND`, `409` `SESSION_NOT_ACTIVE`, `409` `NO_INTERVIEWER_SEGMENT` (switching to `user` with no interviewer segment yet), `422` `VALIDATION_ERROR`.

### POST /api/v1/sessions/{session_id}/translation-mode

Sets the real-time translation strategy for the session.

- Authentication: none.
- Path: `session_id` UUID.
- Body: `TranslationModeRequest`.
- Success: `200` with `SessionStatusResponse`.
- Errors: `404` `SESSION_NOT_FOUND`, `409` `SESSION_NOT_ACTIVE`, `422` `VALIDATION_ERROR`.

### GET /api/v1/models

Returns the models installed in Ollama, proxied from `ollama list`.

- Authentication: none.
- Success: `200` with a JSON array of `ModelInfo`.
- Errors: `503` `OLLAMA_UNAVAILABLE`.

### GET /api/v1/config

Returns frontend-facing constants.

- Authentication: none.
- Success: `200` with `ConfigResponse`.

## WebSocket Audio Channel

Endpoint: `WS /api/v1/sessions/{session_id}/audio`

Participants:

- `Audio Capturer` sends binary `Frame` messages.
- Backend sends JSON event messages.

Rules:

- The connection MUST be established for an active session.
- The first message MUST be an `audio_ws_connected` confirmation.
- Binary frames contain PCM 16-bit little-endian, mono, 16 kHz.
- Binary frames MUST NOT exceed 4096 bytes each.
- When the client closes the connection, the backend stops the session automatically.
- Errors: a second audio connection returns `WS_ALREADY_CONNECTED` and closes.

Server events on this channel:

- `audio_ws_connected`
- `error`

## WebSocket Events Channel

Endpoint: `WS /api/v1/sessions/{session_id}/events`

Participants:

- The `Overlay` receives JSON event messages.
- The backend broadcasts events.

Rules:

- The connection MUST be established for an existing session.
- Events MUST follow the contract in `DTOs.md`.
- Event types MUST follow `domain/events.py`.

Server events on this channel:

- `transcript_segment`
- `segment_translated`
- `question_detected`
- `suggestion_ready`
- `suggestion_failed`
- `session_ended`
- `error`

## Return Codes Summary

| Code | HTTP | Meaning |
|------|------|---------|
| VALIDATION_ERROR | 422 | Request payload failed validation |
| SESSION_ALREADY_ACTIVE | 409 | A session is already running |
| SESSION_NOT_ACTIVE | 409 | The session is not active for this operation |
| SESSION_NOT_ENDED | 409 | Export requires an ended session |
| NO_INTERVIEWER_SEGMENT | 409 | Toggling to `user` with no interviewer segment yet |
| SESSION_NOT_FOUND | 404 | The session does not exist |
| OLLAMA_UNAVAILABLE | 503 | Ollama is not reachable |
| WS_ALREADY_CONNECTED | 409 | The audio WS is already connected |

## Related Documents

- `DTOs.md`
- `VALIDATIONS.md`
- `BUSINESS_RULES.md`
- `ERROR_HANDLING.md`
- `INTEGRATIONS.md`