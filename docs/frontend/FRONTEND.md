# Frontend
> Frontend specification for the SpeakAssist overlay application.

## Purpose

- Defines the frontend stack, architecture, folder structure, and conventions.
- Defines how the overlay connects to the backend.
- Defines what the frontend does NOT cover.

## Scope

Includes:

- The always-on-top overlay window.
- The presentation, idle, active, and ended view states.
- The WebSocket events client.
- The locale structure.

Excludes:

- Backend orchestration. See `docs/backend/BACKEND.md`.
- The host audio capturer. See `docs/backend/INTEGRATIONS.md`.

## Definitions

- `Overlay` = The native desktop window rendered by Tauri.
- `Panel` = The main content area inside the overlay.
- `Presentation State` = The first-launch view before the Idle State.
- `Idle State` = The view before a session starts.
- `Active State` = The view while a session runs.
- `Ended State` = The view after a session stops.
- `Floating Chip` = The collapsed 56-pixel button that restores the panel.
- `Key Points` = 3 to 5 short lines of the Suggested Answer.

## Requirements

- The frontend MUST run on the host, outside the container.
- The frontend MUST use Tauri v2 as the native shell.
- The frontend MUST use React with Vite and TypeScript.
- The frontend MUST use Tailwind CSS for styling.
- The frontend MUST NOT use a routing library.
- The frontend MUST NOT use a state management library.
- The frontend MUST consume the backend at `http://127.0.0.1:8000`.
- The frontend MUST open a single window.
- The window MUST be always on top.
- The window MUST be draggable and resizable.
- The window MUST be minimized to a Floating Chip and restored from it.
- The overlay visibility MUST toggle with a configurable global hotkey.
- The hotkey default MUST be `Ctrl+Alt+S`.
- The overlay MUST contain a visible button that toggles visibility.
- The interface MUST render in Spanish by default.
- The feature texts MUST come from locale files. See `I18N.md`.

## Constraints

- The container does not serve the frontend. The frontend is a native host app.
- The frontend depends on the running backend container.
- Always-on-top and the global hotkey require Tauri capabilities configured in `src-tauri`.
- The webview origin is the Tauri custom protocol. The backend CORS must allow it.

## Architecture

Stack:

| Area | Technology |
|------|------------|
| Shell | Tauri v2 (Rust) |
| UI | React 18 + TypeScript |
| Build tool | Vite |
| Styling | Tailwind CSS |
| Server state | React hooks with fetch |
| Real-time events | WebSocket in a custom hook |
| Tests | Vitest + React Testing Library |

Pattern: component-first with hooks.

- Views map to the four view states.
- Services are thin functions in `src/api`.
- Event ingestion lives in a single WebSocket hook.
- Components MUST be presentational and receive props.

## Folder Structure

```text
speakassist-frontend/
├── index.html
├── vite.config.ts
├── tailwind.config.ts
├── package.json
├── src/
│   ├── main.tsx
│   ├── App.tsx                # State machine between view states
│   ├── domain/
│   │   └── types.ts           # Mirrors the backend DTOs
│   ├── api/
│   │   ├── client.ts          # Base URL and fetch wrappers
│   │   ├── audioCapture.ts    # Tauri audio-capturer bridge
│   │   ├── sessions.ts
│   │   ├── models.ts
│   │   ├── config.ts
│   │   └── window.ts          # Tauri window-drag bridge
│   ├── hooks/
│   │   ├── useSession.ts      # Lifecycle, start, stop, export
│   │   ├── useEvents.ts       # WebSocket events channel
│   │   ├── useModels.ts
│   │   ├── usePresentation.ts # First-launch presentation flag (localStorage)
│   │   ├── useDraggable.ts    # Floating Chip drag vs. click logic
│   │   └── useHotkey.ts       # Global hotkey registration
│   ├── components/
│   │   ├── IdleForm/
│   │   ├── PresentationView/
│   │   ├── ActivePanel/
│   │   ├── EndedView/
│   │   ├── FloatingChip.tsx
│   │   ├── ThinkingIndicator.tsx
│   │   ├── ErrorNotice.tsx
│   │   └── ToggleButton.tsx
│   ├── i18n/
│   │   ├── index.ts
│   │   ├── locales/es.json
│   │   └── locales/en.json
│   └── styles/
│       └── index.css          # Tailwind tokens
├── src-tauri/
│   ├── Cargo.toml
│   ├── tauri.conf.json
│   ├── capabilities/default.json
│   ├── icons/
│   ├── src/
│   │   ├── main.rs
│   │   └── lib.rs             # Hotkey, always-on-top, capturer commands
└──────────────────────────────
```

## Conventions

- Naming: camelCase for files and functions, PascalCase for components.
- Components MUST define their props with TypeScript interfaces.
- All user-facing strings MUST come from `src/i18n`.
- API calls MUST go through `src/api`, never inline in components.
- WebSocket events MUST be consumed only by `useEvents`.
- The backend base URL MUST be read from an environment variable `VITE_API_BASE_URL`.
- The default base URL is `http://127.0.0.1:8000`.

## Dependencies

- Backend container at `http://127.0.0.1:8000`. See `API.md`.
- Tauri permissions: `core:window:allow-set-always-on-top`, global-shortcut, and event permissions.
- WebKitGTK on Linux. Installed externally.

## Related Documents

- `DESIGN.md`
- `LAYOUT.md`
- `PAGES.md`
- `COMPONENTS.md`
- `STATE_MANAGEMENT.md`
- `API.md`
- `VALIDATIONS.md`
- `I18N.md`
- `USER_FLOW.md`
- `ACCESSIBILITY.md`
- `PERFORMANCE.md`
- `TESTING.md`
- `DEPLOYMENT.md`