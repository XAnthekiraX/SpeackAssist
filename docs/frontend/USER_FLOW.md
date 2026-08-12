# User Flow
> User flows for the SpeakAssist overlay.

## Purpose

- Defines the main user flows.
- Defines the decision points in each flow.

## Scope

Includes:

- Session life cycle.
- Answer display flow.
- Collapse and toggle flow.

Excludes:

- Backend orchestration details. See `docs/backend/BUSINESS_RULES.md`.

## Definitions

- `View state` = Presentation, Idle, Active, or Ended.
- `Floating Chip` = The collapsed 56 px pill.

## Flow 0: First Launch

```text
User opens the overlay for the first time
  -> Presentation State renders (logo + tagline + "Comenzar")
  -> User clicks Comenzar
  -> The dismissal is persisted in localStorage
  -> Idle State renders
```

Rules:

- The Presentation State never renders again after being dismissed.
- The global hotkey and the header controls work from the Presentation State.

## Flow 1: Start a Session

```text
User opens the overlay (hotkey or chip)
  -> Idle State renders (Presentation State is skipped after first launch)
  -> User optionally enables "Añadir contexto" and writes pre-session context
  -> User selects translation origin (auto, en, pt) -> A: Español
  -> User selects a model
  -> User clicks Start Session
  -> POST /api/v1/sessions returns 201 (with empty pre_session_context when the toggle is off)
  -> WebSocket events channel opens
  -> Active State renders
  -> User collapses the panel to the Floating Chip
```

Decision points:

- If `GET /api/v1/models` fails, the model select shows an error notice and the Start button stays disabled.
- If `POST /api/v1/sessions` returns `SESSION_ALREADY_ACTIVE`, a notice renders and the view returns to Idle State.

## Flow 2: Live Session

```text
User sets the speaker toggle to Entrevistador
  -> Audio Capturer streams audio
  -> Backend transcribes, tags the segment as interviewer, emits transcript_segment
  -> Overlay appends an interviewer bubble (left) with transcription + translation
  -> Backend translates the segment and emits segment_translated
  -> Overlay fills the translation below the transcription
  -> User switches the toggle to Yo
  -> Overlay calls POST /sessions/{id}/speaker {speaker: user}
  -> Backend registers the last interviewer segment as a question
  -> Overlay shows the Assistant AI bubble with thinking
  -> Backend emits suggestion_ready (key points + translated key points)
  -> Overlay fills the Assistant AI bubble
```

Decision points:

- On `suggestion_failed`, the overlay replaces the thinking indicator with the error message inside the Assistant AI bubble. The session stays active.
- Switching to "Yo" with no interviewer segment yet returns `NO_INTERVIEWER_SEGMENT`; the overlay shows a notice and keeps the toggle state.
- The user can change the translation mode (Solo última / Cada segmento) at any time during the session; the default is "Cada segmento" (`all`) so the whole transcript ends up translated.
- The "Traducir todo" button translates the whole transcript (all segments so far) into one Spanish block, both during the session and in the Ended view.
- The chat auto-scrolls to the latest message while it grows.

## Flow 3: Stop and Export

```text
User clicks Stop Session
  -> POST /api/v1/sessions/{id}/stop returns 200
  -> Backend closes the events socket and emits session_ended
  -> Ended State renders
  -> User clicks Export
  -> POST /api/v1/sessions/{id}/export returns 200
  -> Export button label changes to "Exportado"
  -> User clicks New Session
  -> Idle State renders
```

Decision points:

- If the session ends by audio socket close, the same Ended State renders.
- If export returns `SESSION_NOT_ENDED`, a notice renders and the state stays Ended.

## Flow 4: Toggle Visibility

```text
User presses the global hotkey or the ToggleButton
  -> Panel hides, Floating Chip appears (56 px)
User presses the hotkey again or clicks the Floating Chip
  -> Panel restores at the last position, repositioned to stay inside the monitor work area
```

Rules:

- The toggle works in every view state.
- Hiding the overlay does not stop an active session.
- The session status dot on the Floating Chip stays visible while active.

## Related Documents

- `PAGES.md`
- `LAYOUT.md`
- `STATE_MANAGEMENT.md`
- `API.md`