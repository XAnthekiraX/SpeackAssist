# API
> API client contract for the SpeakAssist overlay.

## Purpose

- Defines how the frontend (overlay) communicates with the backend sidecar run by the unified Tauri application.
- Defines base URL, headers, and WebSocket endpoints within the unified Tauri application.

## Scope

Includes:

- REST consumption from `src/api`.
- WebSocket events consumption.
- Origin and CORS requirements.

Excludes:

- Backend endpoint definitions as a separate service. See `docs/backend/ENDPOINTS.md`.
- Payload schemas as separate DTOs. See `docs/backend/DTOs.md`.

## Definitions

- `Base URL` = `http://127.0.0.1:8000`.
- `Event` = A WebSocket message from the events channel.
- `Backend Sidecar` = The Python FastAPI backend built as a Tauri sidecar and started/stopped by the application.

## Base URL (Backend Sidecar)

- The base URL MUST come from `VITE_API_BASE_URL`.
- The default base URL is `http://127.0.0.1:8000`.
- No trailing slash is appended.
- The backend runs as a sidecar process launched by the application on the same host.
- CORS is configured to allow the Tauri webview origin `tauri://localhost`.

## Origin and CORS

- The Tauri webview uses the custom protocol origin `tauri://localhost` in production.
- The backend CORS allow list MUST include `tauri://localhost`.
- The frontend MUST NOT disable CORS.
- All requests are same-machine and carry no credentials.

## REST Consumption

The frontend consumes the backend with these calls:

| Purpose | Call | Success |
|---------|------|---------|
| Load models | `GET /api/v1/models` | `200` `ModelInfo[]` |
| Load constants | `GET /api/v1/config` | `200` `ConfigResponse` |
| Start session | `POST /api/v1/sessions` | `201` `SessionStatusResponse` |
| Stop session | `POST /api/v1/sessions/{id}/stop` | `200` `SessionStatusResponse` |
| Export session | `POST /api/v1/sessions/{id}/export` | `200` `ExportResponse` |
| Set speaker | `POST /api/v1/sessions/{id}/speaker` | `200` `SessionStatusResponse` |
| Set translation mode | `POST /api/v1/sessions/{id}/translation-mode` | `200` `SessionStatusResponse` |

Start session payload mapping:

| Frontend field | Backend field |
|----------------|---------------|
| context (optional) | `pre_session_context` (empty string when the "Añadir contexto" toggle is off) |
| answerLevel (optional) | `answer_level` (null when the toggle is off or "Sin nivel") |
| language `auto` | `language: null` |
| language `en` or `pt` | `language` value |
| model | `model` |

Set speaker payload:

| Frontend field | Backend field |
|----------------|---------------|
| speaker `interviewer` or `user` | `speaker` |

Set translation mode payload:

| Frontend field | Backend field |
|----------------|---------------|
| mode `latest` or `all` | `mode` |

## Error Mapping

- HTTP errors are handled by `src/api/client.ts`.
- The error body follows the backend envelope.
- A `SESSION_ALREADY_ACTIVE` error shows a notice and returns to Idle State.
- A `SESSION_NOT_ENDED` error shows a notice and stays in Ended State.
- A `NO_INTERVIEWER_SEGMENT` error shows a notice and keeps the toggle on the interviewer state.
- Network failure shows a generic connection error in Spanish.

## WebSocket Events

Endpoint:

- `ws://127.0.0.1:8000/api/v1/sessions/{id}/events`.

Rules:

- The connection MUST be opened after a session is created.
- The connection MUST use the event payloads from `docs/backend/DTOs.md`.
- Event types: `transcript_segment`, `segment_translated`, `question_detected`, `suggestion_ready`, `suggestion_failed`, `session_ended`, `error`.
- Only `useEvents` opens the socket.
- On socket close, the UI marks the session status as `ended` when the payload says so.

## Audio Capture Bridge

The overlay does not capture audio itself; it drives the host Audio Capturer
(`audio-capturer/capturer.py`, contract in `docs/backend/INTEGRATIONS.md`) through
Tauri commands wrapped in `src/api/audioCapture.ts`:

| Function | Tauri command | Invoked when |
|----------|---------------|--------------|
| `startAudioCapture(sessionId)` | `start_audio_capture` | Right after `POST /api/v1/sessions` returns `201` |
| `stopAudioCapture()` | `stop_audio_capture` | On `POST /{id}/stop`, on `session_ended`, and when the app exits |

Rules:

- `startAudioCapture` MUST be called with the new `sessionId` returned by the backend.
- `stopAudioCapture` is best-effort and MUST NOT fail the UI flow.
- A `startAudioCapture` failure sets `session.lastError` with a Spanish message; the session stays active and the ErrorNotice is shown.
- The capturer process exits by itself when the backend closes the audio WebSocket (session stop).

## Parsing Rules

- `ModelInfo.size_bytes` renders as MB in the model select.
- `TranscriptSegment.start_time` and `end_time` render as `mm:ss`.
- `suggestion_failed.message` renders verbatim in the ErrorNotice.
- Translation events (`segment_translated`) carry the translation of the whole bubble for the current turn, not of a single segment (see `docs/backend/BUSINESS_RULES.md`).

## Related Documents

- `docs/backend/ENDPOINTS.md`
- `docs/backend/DTOs.md`
- `STATE_MANAGEMENT.md`
- `FRONTEND.md`