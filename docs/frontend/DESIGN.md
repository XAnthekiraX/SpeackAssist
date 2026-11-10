# Design
> Visual design tokens for the SpeakAssist overlay.

## Purpose

- Defines the color palette.
- Defines typography, spacing, radius, and effects.
- Defines the glassmorphism treatment.

## Scope

Includes:

- The dark theme with a subtle glassmorphism effect.
- The accent color for interviewer questions.

Excludes:

- Icon assets. The overlay uses inline SVG icons only.

## Definitions

- `Surface` = The panel background layer.
- `Glass Effect` = Semi-transparent surface with backdrop blur.
- `Accent` = The color that highlights the translated question.

## Theme

- The overlay uses a dark base theme.
- No light theme exists in the MVP.
- The glass effect MUST be subtle to keep text readable and stable in Wayland.

## Color Palette

| Token | Hex | Use |
|-------|-----|-----|
| `background` | `rgba(15, 18, 28, 0.82)` | Panel surface, glass base |
| `surface` | `rgba(30, 34, 48, 0.6)` | Cards inside the panel |
| `border` | `rgba(255, 255, 255, 0.08)` | Panel and card borders |
| `text-primary` | `#E6E9F0` | Primary text |
| `text-secondary` | `#9AA3B2` | Secondary text |
| `accent` | `#6366F1` | Translated question highlight |
| `success` | `#34D399` | Active session and suggested answer |
| `danger` | `#F87171` | Stop and destructive actions |
| `warning` | `#FBBF24` | Thinking indicator |

## Typography

- Font family: system-ui stack, `-apple-system, "Segoe UI", Roboto, Ubuntu, sans-serif`.
- Question text: 15 px, weight 600, accent color.
- Key points text: 13 px, weight 400, `text-primary`.
- Transcript text: 12 px, weight 400, `text-secondary`.
- Labels and buttons: 13 px, weight 500.
- Line height: 1.5.

## Spacing

- Spacing scale: 4 px.
- Panel padding: 16 px.
- Card padding: 12 px.
- Gap between cards: 8 px.

## Radius

- Panel radius: 12 px.
- Card radius: 8 px.
- Button radius: 8 px.
- Floating Chip radius: full (pill).

## Effects

- Glass effect: `background` with `backdrop-blur(12px)`.
- Borders use `border` token at 1 px.
- Panel elevation: `0 12px 32px rgba(0, 0, 0, 0.35)` on the `.glass-panel`.
- Floating Chip elevation: `chip` (`0 4px 12px rgba(0, 0, 0, 0.4)`), `chip-hover` (`0 6px 20px rgba(0, 0, 0, 0.5)`) on hover.
- Primary buttons: `accent-soft` (`0 2px 8px rgba(99, 102, 241, 0.35)`), switching to `glow` (`0 0 0 1px rgba(99, 102, 241, 0.35), 0 4px 16px rgba(99, 102, 241, 0.25)`) on hover.
- Active toggle segments: `control-active` (`0 1px 2px rgba(0, 0, 0, 0.3)`).
- Hover states brighten the surface by 6 %.
- Active button states darken by 4 %.
- The Floating Chip scales 5 % on hover and 5 % down on active press.

## Motion

- `bubble-in`: 250 ms ease-out fade + 4 px rise for chat and assistant bubbles on mount.
- `dot-wave`: 1.1 s ease-in-out translateY wave for the thinking indicator dots (150 ms stagger).
- `pulse-dot`: 1.6 s opacity pulse for live indicators (status dot halo, transcribing dot).
- All motion is decorative and disabled under `prefers-reduced-motion` (animations removed, transitions collapsed to 0.01 ms).
- Native controls render in dark mode via `color-scheme: dark`; scrollbars are thin and translucent.

## Icons

- Icon set: inline SVG strokes, 16 px, 1.5 stroke width.
- Icons used: start, stop, export, toggle, collapse, chat.

## Chat Design

- Interviewer bubbles align left; user bubbles align right.
- Bubble colors: interviewer uses the card surface tone; user uses the accent tone.
- The transcription renders in the interview language; the translation renders below it in secondary text.
- The Assistant AI bubble is centered with the accent border.
- Bubble radius: 12 px with a small corner toward the sender side.

## Accessibility of Tokens

- `text-primary` on `background` exceeds contrast ratio 4.5:1.
- `text-secondary` on `background` exceeds contrast ratio 4.5:1.
- Accent text is never the only indicator of a question. Key points follow the question.

## Related Documents

- `FRONTEND.md`
- `LAYOUT.md`
- `COMPONENTS.md`
- `ACCESSIBILITY.md`