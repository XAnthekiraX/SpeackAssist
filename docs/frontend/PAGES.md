# Pages
> View states of the SpeakAssist overlay.

## Purpose

- Defines the four view states.
- Defines what each state renders.

## Scope

Includes:

- Idle State.
- Active State.
- Ended State.
- Presentation State.
- State transition rules.

Excludes:

- Backend session lifecycle rules. See `docs/backend/BUSINESS_RULES.md`.

## Definitions

- `View state` = The rendered state of the overlay content area.
- `Question` = A detected interviewer question.
- `Suggested Answer` = A single context-aware answer in the interview language plus its Spanish translation.

## Overview

The overlay has no pages and no routing. It renders one view state at a time.

Allowed transitions:

```text
Presentation State -> Idle State
Idle State -> Active State
Active State -> Ended State
Ended State -> Idle State
```

## Presentation State

Purpose: welcome the user on first launch and start the app.

Renders:

- The SpeakAssist logo (`src/assets/Logo.png`).

- A short tagline.

- A "Comenzar" call-to-action button.

Rules:

- The Presentation State renders only when the app has not been started before.
- The dismissal is persisted in `localStorage` (`speakassist.presentationSeen`) and is a frontend-only exception (see `docs/validation_report.md`).
- The header bar stays visible; only the content area swaps from the Presentation State to the Idle State.

## Idle State

Purpose: collect session inputs and start a session.

Renders:

- Title: "SpeakAssist".
- "Añadir contexto" toggle (off by default).
- Answer level selector (A1–C2) and Pre-session Context textarea, only when the toggle is enabled; the level selector renders first.
- Translation direction: "De: [auto|en|pt] → A: Español".
- AI model select: populated from `GET /api/v1/models`.
- Settings control: configure the global hotkey.
- Start Session button.

Rules:

- The Start button is disabled while the model is unselected; with the toggle enabled it is additionally disabled while the context is empty.
- The model select is empty until models load.
- The settings control opens an inline popover.

## Active State

Purpose: show the live session as a chat.

Renders:

- Header with a live status dot and the session id short form.
- Speaker toggle (Entrevistador / Yo).
- Translation mode toggle (Solo última / Cada segmento).
- Chat view with bubbles: interviewer on the left, user on the right.
- Each bubble shows the transcription on top and the real-time translation below.
- Assistant AI bubble with the answer suggestions (original + Spanish translation) when in "Yo" mode.
- Stop Session button.

Rules:

- The speaker toggle replaces pause-based question detection: switching to "Yo" triggers answer generation for the last interviewer segment.
- The chat is the transcript: consecutive segments of the same speaker are grouped into one bubble.
- A `suggestion_failed` event replaces the thinking indicator with an error notice inside the Assistant AI bubble.
- The session stays active after a generation failure.
- The translation mode toggle switches between "latest" (only the most recent segment is translated) and "all" (every segment is translated asynchronously).

## Ended State

Purpose: show session results and trigger export.

Renders:

- Summary: total questions, total transcript segments, language, model.
- Export Session button.
- Last question and suggested answer for reference.
- New Session button.

Rules:

- The export button is always available in this state.
- After export, the button label changes to "Exportado" and stays enabled for repeated export.

## State Machine

- `useSession` owns the `session` object and the view state.
- `usePresentation` owns the first-launch flag.
- The view state derives from the session status:
  - no session and the presentation was not yet dismissed -> Presentation State.
  - no session -> Idle State.
  - session status `active` -> Active State.
  - session status `ended` -> Ended State.
- View state transitions wrap the backend calls from `API.md`.

## Related Documents

- `LAYOUT.md`
- `COMPONENTS.md`
- `API.md`
- `USER_FLOW.md`