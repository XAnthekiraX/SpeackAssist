# Frontend
> Frontend specification for the unified SpeakAssist desktop overlay application.

## Purpose

- Defines the frontend stack, architecture, folder structure, and conventions within the unified Tauri application.
- Defines how the overlay connects to the backend orchestration layer.
- Defines what the frontend does NOT cover.

## Scope

Includes:

- The always-on-top overlay window.
- The presentation, idle, active, and ended view states.
- The WebSocket events client.
- The locale structure.
- Integration with the backend orchestration (audio capture, transcription, LLM).
- Layer-surface handling on Wayland.

Excludes:

- Backend orchestration internals. See `docs/backend/BACKEND.md`.
- The host audio capturer internals. See `docs/backend/INTEGRATIONS.md`.

## Definitions

- `Overlay` = The native desktop window rendered by Tauri.
- `Panel` = The main content area inside the overlay.
- `Presentation State` = The first-launch view before the Idle State.
- `Idle State` = The view before a session starts.
- `Active State` = The view while a session runs.
- `Ended State` = The view after a session stops.
- `Floating Chip` = The collapsed 56-pixel button that restores the panel.
- `Suggested Answer` = A single context-aware answer in the interview language plus its Spanish translation.
- `Overlay surface` = A `wlr-layer-shell` surface on Wayland (layer `overlay`, level 3) that draws above normal windows and above Quickshell. Not managed as a conventional Hyprland window, no decorations, no taskbar entry.

## Requirements

- The frontend MUST run on the host, as part of the unified Tauri application.
- The frontend MUST use Tauri v2 as the native shell.
- The frontend MUST use React with Vite and TypeScript.
- The frontend MUST use Tailwind CSS for styling.
- The overlay MUST run as an overlay-layer surface on Wayland so it stacks above every normal window and above Quickshell (`hyprctl layers`, level 3), with no compositor decorations or taskbar entry. On X11 it degrades to a regular always-on-top window.

## Compositor constraints (Wayland)

- The surface appears at `hyprctl layers`, level 3 (`overlay`), and MUST NOT appear in `hyprctl clients`.
- Position is controlled by margins against the monitor's usable area (monitor minus reserved/exclusive zones), not by `setPosition`.
- Dragging MUST use the compositor's absolute pointer position (`overlay_cursor_position` over Hyprland's IPC socket) and apply incremental deltas; DOM coordinates are surface-relative and cannot drive a surface that the app moves itself.
- Size is set via the GTK widget size request (`gtk_layer_set_size_request` equivalent); `setSize` on the Tauri window does not apply to layer surfaces.
- Transparency is owned entirely by the web content (WebKitGTK); Hyprland `blur` no longer applies to non-window surfaces — add `layerrule = blur, speakassist` if the glass effect must survive.

## Runtime dependency

- `libgtk-layer-shell.so.0` is loaded at runtime via `dlopen`. No `gtk-layer-shell-devel` build dependency and no sudo required; on hosts without the library the app degrades to a plain always-on-top window.
- Exact dragging depends on the compositor reporting the pointer. Hyprland is queried over its IPC socket (`$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket.sock`), with `hyprctl cursorpos` as fallback; on other compositors the drag degrades to an approximate local-residual model.
- The frontend MUST NOT use a routing library.
- The frontend MUST NOT use a state management library.
- The backend runs as a Tauri sidecar at `http://127.0.0.1:8000`, started and stopped by the application. CORS is configured to allow the Tauri webview origin.
- The frontend MUST open a single window.
- The window MUST be always on top.
- On Wayland, always-on-top is delivered by the `wlr-layer-shell` `overlay` layer; `set_always_on_top` is an X11-only fallback and a no-op on layer surfaces.
- The window MUST be draggable and resizable.
- The window MUST be minimized to a Floating Chip and restored from it.
- The overlay visibility MUST toggle with a configurable global hotkey.
- The hotkey default MUST be `Ctrl+Alt+S`.
- The overlay MUST contain a visible button that toggles visibility.
- The interface MUST render in Spanish by default.
- The feature texts MUST come from locale files. See `I18N.md`.

## Constraints

- The application does not require a container. The backend runs as a Tauri sidecar on the host.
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
│   │   ├── overlay.ts         # Layer-surface bridge (move/resize/usable area)
│   │   └── window.ts          # Tauri window-drag bridge
│   ├── hooks/
│   │   ├── useSession.ts      # Lifecycle, start, stop, export
│   │   ├── useEvents.ts       # WebSocket events channel
│   │   ├── useModels.ts
│   │   ├── usePresentation.ts # First-launch presentation flag (localStorage)
│   │   ├── useDraggable.ts    # Pointer-following drag (residual per frame)
│   │   └── useHotkey.ts       # Global hotkey registration
│   ├── components/
│   │   ├── IdleForm/
│   │   ├── PresentationView/
│   │   ├── ActivePanel/
│   │   ├── EndedView/
│   │   ├── FloatingChip.tsx
│   │   ├── ResizeGrip.tsx     # Corner resize affordance for the layer surface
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
│   │   ├── lib.rs             # Hotkey, capturer and overlay commands
│   │   └── overlay.rs         # gtk-layer-shell binding via dlopen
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

- Backend sidecar at `http://127.0.0.1:8000`. See `API.md`.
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