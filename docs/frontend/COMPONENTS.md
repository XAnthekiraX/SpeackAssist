# Components
> Component tree and contracts for the SpeakAssist overlay.

## Purpose

- Defines every component.
- Defines props and state variants.

## Scope

Includes:

- Presentational components.
- Component state variants.

Excludes:

- Styling tokens. See `DESIGN.md`.
- Data layer. See `STATE_MANAGEMENT.md`.

## Definitions

- `Props` = The input contract of a component.
- `Variant` = A distinct visual or behavior state of a component.

## Component Tree

```text
App
├── PresentationView
├── IdleForm
│   ├── LanguageLevelSelect
│   ├── ContextEditor
│   ├── LanguageSelect
│   ├── ModelSelect
│   └── HotkeySettings
├── ActivePanel
│   ├── SpeakerToggle
│   ├── TranslationModeToggle
│   ├── ChatView
│   │   └── ChatBubble
│   ├── AssistantBubble
│   │   ├── ThinkingIndicator
│   │   └── ErrorNotice
│   └── StopButton
├── EndedView
│   ├── SessionSummary
│   └── ActionRow
├── FloatingChip
├── ResizeGrip
├── ToggleButton
├── CloseButton
└── StatusDot
```

## App

- Owns the view state and the session data.
- Renders FloatingChip or the active view based on visibility.

Props: none.

## PresentationView

- Renders the Presentation State.
- Shows the SpeakAssist logo image, a tagline, and the "Comenzar" call-to-action.
- The start button renders the CTA text from the locale files and calls `onStart`.

Props:

| Prop | Type |
|------|------|
| `onStart` | function |

## IdleForm

- Renders the Idle State.
- Receives `language`, `model`, `context`, answer level, and setters.
- Receives `onStart`.
- Contains an "Añadir contexto" toggle (off by default); when enabled it renders the `LanguageLevelSelect` first and the `ContextEditor` below it.
- With the toggle off, `onStart` receives an empty `context` and a null `answerLevel`.

Props:

| Prop | Type |
|------|------|
| `language` | `"auto" \| "en" \| "pt"` |
| `model` | string |
| `context` | string |
| `models` | `ModelInfo[]` |
| `onStart` | function |

## LanguageLevelSelect

- Selects the CEFR level at which the suggested answers are written (A1–C2).
- Rendered only when the "Añadir contexto" toggle is enabled, before the ContextEditor.
- Options: `Sin nivel` (default, maps to null), `A1`, `A2`, `B1`, `B2`, `C1`, `C2`.
- Shows a hint: suggested answers are written at the selected level.

Props:

| Prop | Type |
|------|------|
| `value` | `AnswerLevel \| null` |
| `onChange` | function |

## ContextEditor

- Textarea for the pre-session context, rendered only when the "Añadir contexto" toggle is enabled.
- Max length 10000 characters.
- Shows a character counter.

Props:

| Prop | Type |
|------|------|
| `value` | string |
| `onChange` | function |

## LanguageSelect

- Selects the translation origin; renders as "De: [auto|en|pt] → A: Español".
- Options: `auto`, `en`, `pt`.
- `auto` displays as "Auto (detectar)".

Props:

| Prop | Type |
|------|------|
| `value` | `"auto" \| "en" \| "pt"` |
| `onChange` | function |

## ModelSelect

- Selects the Ollama model.
- Options come from `GET /api/v1/models`.
- Renders a loading state while the list is empty.

Props:

| Prop | Type |
|------|------|
| `models` | `ModelInfo[]` |
| `value` | string or null |
| `onChange` | function |

## HotkeySettings

- Configures the global hotkey.
- Opens an inline popover.
- Validates the captured key combination.

Props:

| Prop | Type |
|------|------|
| `hotkey` | string |
| `onChange` | function |

## ActivePanel

- Renders the Active State as a chat.
- Composes the speaker toggle, translation mode toggle, chat view, assistant bubble, and stop button.

Props:

| Prop | Type |
|------|------|
| `speaker` | `"interviewer" \| "user"` |
| `translationMode` | `"latest" \| "all"` |
| `suggestion` | `SuggestedAnswer \| null` |
| `suggestionStatus` | `"idle" \| "thinking" \| "ready" \| "failed"` |
| `lastError` | string or null |
| `segments` | `TranscriptSegment[]` |
| `onSpeakerChange` | function |
| `onTranslationModeChange` | function |
| `onStop` | function |

## SpeakerToggle

- Segmented control with two states: Entrevistador and Yo.
- Switching to "Yo" triggers `onSpeakerChange("user")`, which calls `POST /sessions/{id}/speaker` and starts answer generation.

Props:

| Prop | Type |
|------|------|
| `value` | `"interviewer" \| "user"` |
| `onChange` | function |

## TranslationModeToggle

- Segmented control with two states: "Solo última" and "Cada segmento" (default).
- Maps to `POST /sessions/{id}/translation-mode`.

Props:

| Prop | Type |
|------|------|
| `value` | `"latest" \| "all"` |
| `onChange` | function |

## ChatView

- The chat transcript: interviewer bubbles on the left, user bubbles on the right.
- Groups consecutive segments of the same speaker into a single bubble only when they belong to the same speaker turn. A speaker toggle (SpeakerToggle) starts a new turn, so a new bubble is created even when the previous turn produced no transcript segments (e.g. "Yo" turn used only to read the AI suggestion).
- A bubble splits into a new bubble when the backend detects a pause in the interviewer speech (`PAUSE_QUESTION_THRESHOLD_MS`); the new bubble belongs to the same speaker turn but is rendered separately.
- Each bubble shows the transcription on top and its translation below.
  - Translation is **bubble-scoped**: the backend translates the whole bubble (all its segments) when the turn ends, not each segment independently. In "Cada segmento" (`all`) mode the bubble translation is refreshed live as the bubble grows; in "Solo última" (`latest`) mode only the last bubble gets translated when its turn ends (speaker toggle or pause).
- Auto-scrolls to the latest message.
- Shows a live indicator while the session is transcribing.

Props:

| Prop | Type |
|------|------|
| `segments` | `TranscriptSegment[]` |
| `translationMode` | `"latest" \| "all"` |

## ChatBubble

- A single message bubble inside `ChatView`.

Props:

| Prop | Type |
|------|------|
| `speaker` | `"interviewer" \| "user"` |
| `text` | string |
| `translation` | string or null |
| `startTime` | number |

## AssistantBubble

- Special bubble for the AI suggestion, shown while in "Yo" mode.
- The assistant generates **a single answer** grounded in the pre-session context and the latest conversation bubbles (see `docs/backend/BUSINESS_RULES.md`).
- Shows the answer in the interview language and its Spanish translation.
- Renders the thinking indicator or the error notice depending on `suggestionStatus`.

Props:

| Prop | Type |
|------|------|
| `suggestion` | `SuggestedAnswer \| null` |
| `suggestionStatus` | `"idle" \| "thinking" \| "ready" \| "failed"` |
| `lastError` | string or null |

## ThinkingIndicator

- Animated indicator shown while `suggestionStatus` is `thinking`.
- Text: "Pensando…".

Props: none.

## ErrorNotice

- Shows a failure message inside the AssistantBubble.
- Text comes from the `suggestion_failed` event.

Props:

| Prop | Type |
|------|------|
| `message` | string |

## EndedView

- Renders the Ended State.

Props:

| Prop | Type |
|------|------|
| `summary` | `SessionSummary` |
| `lastQuestion` | `Question \| null` |
| `exportStatus` | `"idle" \| "done"` |
| `onExport` | function |
| `onNewSession` | function |
| `segments` | `TranscriptSegment[]` |
| `translationMode` | `"latest" \| "all"` |

## SessionSummary

- Shows question count, segment count, language, and model.

Props:

| Prop | Type |
|------|------|
| `summary` | `SessionSummary` |

## ActionRow

- Holds the export and new session buttons.

Props:

| Prop | Type |
|------|------|
| `exportStatus` | `"idle" \| "done"` |
| `onExport` | function |
| `onNewSession` | function |

## FloatingChip

- The 56 px pill that restores the panel.
- Contains a status dot and the chat icon.
- Forwards `onMouseDown` to `useDraggable`, which moves the surface by following the pointer (native window drag on X11); a click without movement restores the panel.

Props:

| Prop | Type |
|------|------|
| `sessionActive` | boolean |
| `onClick` | function |
| `onMouseDown` | function |

## ResizeGrip

- Corner affordance that resizes the overlay surface, since a `wlr-layer-shell` surface has no compositor-managed borders on Wayland.
- Tracks the pointer on the bottom-right corner, clamps to `min`/`max`, and calls `onResize` with the new logical size (already applied through `overlay_resize`).

Props:

| Prop | Type |
|------|------|
| `size` | `SurfaceSize` |
| `min` | `SurfaceSize` |
| `max` | `SurfaceSize` |
| `onResize` | function |

## ToggleButton

- The visible control that hides the panel and shows the Floating Chip.
- Icon: collapse icon.

Props:

| Prop | Type |
|------|------|
| `onClick` | function |

## CloseButton

- The control that closes the window and exits the app.
- Icon: X.

Props:

| Prop | Type |
|------|------|
| `onClick` | function |

## StatusDot

- Shows the session state.

Props:

| Prop | Type |
|------|------|
| `active` | boolean |

## Related Documents

- `FRONTEND.md`
- `DESIGN.md`
- `LAYOUT.md`
- `STATE_MANAGEMENT.md`