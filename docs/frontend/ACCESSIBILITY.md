# Accessibility
> Accessibility requirements for the SpeakAssist overlay.

## Purpose

- Defines the accessibility requirements of the overlay.

## Scope

Includes:

- Keyboard support.
- Screen reader support.
- Contrast and focus.

Excludes:

- Backend accessibility. Not applicable.

## Definitions

- `Landmark` = A region that screen readers expose.

## Keyboard

- All interactive controls MUST be reachable with the keyboard.
- Focus order MUST follow the visual layout.
- The global hotkey toggles the overlay from any window.
- Escape closes open popovers.
- Enter submits the Idle State form when a field is focused.

## Screen Readers

- The main content area is a `main` landmark.
- The session status change announces via `aria-live="polite"`.
- The AssistantBubble announces the suggested answer when `suggestionStatus` becomes `ready`.
- The ThinkingIndicator announces "Pensando".

## ARIA Use

| Element | Attribute |
|---------|-----------|
| Question card | `aria-live="polite"` |
| Error notice | `role="alert"` |
| Invalid field | `aria-invalid="true"` and `aria-describedby` |
| Floating Chip | `aria-label` in Spanish |
| ToggleButton | `aria-label` "Ocultar panel" or "Mostrar panel" |

## Contrast

- Text colors meet WCAG AA contrast ratio 4.5:1.
- The accent text on the background still meets the ratio.
- Borders do not carry information alone.

## Focus

- Focus ring MUST use the accent color.
- Focus ring width MUST be 2 px with a 2 px offset.
- The window is always on top; focus management stays inside the window.

## Motion

- The ThinkingIndicator animates continuously while active.
- No other automatic motion exists.
- No preference-reduced-motion handling is required in the MVP.

## Related Documents

- `DESIGN.md`
- `COMPONENTS.md`
- `LAYOUT.md`