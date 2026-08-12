# State Management
> State management for the SpeakAssist overlay.

## Purpose

- Defines client and server state ownership.
- Defines the WebSocket event ingestion.

## Scope

Includes:

- Client state.
- Server state.
- Event flow.

Excludes:

- Backend session rules. See `docs/backend/BUSINESS_RULES.md`.

## Definitions

- `Client state` = UI-only data held in React.
- `Server state` = Data fetched from the backend.
- `Event` = A WebSocket message from the events channel.

## Model

- No state management library is used.
- No caching library is used.
- Server state lives in hooks.
- Client state lives in React state.

## Server State

Sources:

- `GET /api/v1/models`.
- `GET /api/v1/config`.
- WebSocket events channel.

Owners:

- `useModels` fetches models on mount and stores `ModelInfo[]`.
- `useSession` owns the session lifecycle and its status.
- `useEvents` owns the events channel connection.

Rules:

- Hooks fetch on mount only, no auto refetch.
- A failed `GET /api/v1/models` stores the error in hook state.
- No query cache exists.

## WebSocket Event Ingestion

Ownership:

- `useEvents` opens one WebSocket per active session.
- The connection targets `ws://127.0.0.1:8000/api/v1/sessions/{id}/events`.
- `useEvents` dispatches event objects to `useSession`.

Dispatch mapping:

| Event | Effect |
|-------|--------|
| `transcript_segment` | Append to `segments` with `speaker` tag |
| `segment_translated` | Store `translatedText` on the matching segment (bubble-scoped translation) |
| `question_detected` | Set current question, status `thinking` |
| `suggestion_ready` | Set suggestion (`answer` + `translated_answer`), status `ready`, clear error |
| `suggestion_failed` | Set error text, status `failed` |
| `session_ended` | Set session status `ended` |
| `error` | Store in last error (non-fatal) |

Rules:

- Events with a session id different from the current session MUST be ignored.
- The hook MUST reconnect without a full app reload.
- After `session_ended`, the hook closes the socket.
- The hook MUST NOT reconnect after receiving `session_ended`. Reconnect applies only to unexpected closings while the session is still active.

## Client State

Entities:

- `language` select value.
- `model` select value.
- `context` textarea value.
- `hotkey` value.
- `presentationSeen` first-launch flag (persisted in `localStorage`, owned by `usePresentation`).
- `viewState` derived from the session and, when no session exists, from `presentationSeen`.
- `exportStatus` for the Ended State.
- `speaker` (`"interviewer"` or `"user"`).
- `translationMode` (`"latest"` or `"all"`; default `"all"` so the whole bubble is translated).

Ownership:

- `useSession` owns session, suggestion fields, `speaker`, and `translationMode`.
- `usePresentation` owns the first-launch flag `presentationSeen`.
- Form fields live in `IdleForm` local state.
- `hotkey` lives in `App` state and feeds `useHotkey`.

## Session Object

Mirrors the backend response. The backend field `session_id` maps to the frontend field `sessionId` (snake_case to camelCase convention). Fields:

- `sessionId`
- `status` (`active` or `ended`)
- `language`
- `model`
- `startTime`
- `endTime`
- `segments` (each with `speaker` and optional `translatedText`)
- `questions`
- `suggestion` (with `answer` and `translatedAnswer`)
- `suggestionStatus`
- `lastError`
- `speaker` (`"interviewer"` or `"user"`)
- `translationMode` (`"latest"` or `"all"`)

## Rules

- The session object is the single source of truth for the Active and Ended views.
- Form selections do not persist across app launches; only the first-launch presentation flag persists.
- View state derives from `session.status` and, when no session exists, from the `presentationSeen` flag (via `usePresentation`).
- The transcript truncation at 200 segments is display-only. The session object still holds the full transcript and it is used for the Markdown export.

## Related Documents

- `FRONTEND.md`
- `API.md`
- `PAGES.md`
- `COMPONENTS.md`