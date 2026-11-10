# Performance
> Performance requirements for the SpeakAssist overlay.

## Purpose

- Defines the frontend performance budget.

## Scope

Includes:

- Bundle size.
- Rendering expectations.
- WebSocket throughput.

Excludes:

- Backend generation latency. Defined in `docs/backend/BACKEND.md`.

## Definitions

- `Bundle` = The production JavaScript and CSS built by Vite.

## Targets

- Production bundle MUST stay below 1 MB uncompressed.
- The shell binary MUST stay in the range of a Tauri release build (10 MB or less on Linux).
- The window MUST start and render the Idle State in less than 1.5 seconds after launch.

## Build Optimization

- All components render inside one window; no code splitting by route is used.
- Vite MUST minify the bundle for production.
- Tailwind CSS MUST purge unused classes in production.

## Rendering

- The transcript list renders the latest 200 segments; older segments are truncated.
- The suggested answer renders as a single block without animation.
- WebSocket messages are batched into React state updates per event.
- The overlay MUST not drop frames while the session is active.

## WebSocket Throughput

- The events channel carries text events only.
- Audio flows to the backend channel, never to the overlay.
- A transcript segment event MUST be appended in under 100 ms in the render loop.

## Rules

- No heavy UI library is allowed in the MVP.
- No image assets beyond icons are loaded.
- The overlay does not cache server data on disk.

## Related Documents

- `FRONTEND.md`
- `STATE_MANAGEMENT.md`
- `COMPONENTS.md`