# Deployment
> Deployment specification for the SpeakAssist overlay.

## Purpose

- Defines the build and distribution of the frontend.

## Scope

Includes:

- Tauri build.
- System dependencies.
- Runtime prerequisites.

Excludes:

- Backend container deployment. See `docs/backend/DEPLOYMENT.md`.
- The host audio capturer. Contract in `docs/backend/INTEGRATIONS.md`.

## Definitions

- `AppImage` = The Linux distribution artifact from Tauri.
- `Artifact` = The produced binary bundle.

## Deployment Environment

- Target: Linux Fedora with Wayland.
- The frontend runs on the host, outside any container.
- The backend container MUST be running before the overlay starts.

## System Dependencies

- WebKitGTK 4.1.
- GTK 3.
- librsvg.
- A Rust toolchain is required only to build the artifact.

Fedora install example:

```text
sudo dnf install webkit2gtk4.1-devel gtk3-devel librsvg2-devel
```

## Build

```text
npm install
npm run tauri build
```

Output:

- AppImage: `src-tauri/target/release/bundle/appimage/`.
- The artifact is self-contained except for the system dependencies.

## Runtime Prerequisites

1. Backend container running at `http://127.0.0.1:8000`.
2. Ollama running on the host at `http://127.0.0.1:11434`.
3. Host prerequisites for the Audio Capturer: `python3` and `parec` (package `pulseaudio-utils`) or `pw-record` (package `pipewire-tools`). The overlay launches the capturer (`audio-capturer/capturer.py`) automatically on session start.
4. Overlay AppImage launched.

## Environment Variable

- `VITE_API_BASE_URL` is embedded at build time.
- Default value: `http://127.0.0.1:8000`.
- Rebuilding with a different value changes the backend target.

## Tauri Configuration

- The window is always on top.
- The global hotkey default is `Ctrl+Alt+S`.
- The hotkey is configurable at runtime inside the overlay.
- Required capabilities: `core:window:allow-set-always-on-top`, `global-shortcut`, `core:event`, `core:window:allow-minimize`, `core:window:allow-unminimize`.

## Update Procedure

- Rebuild with the `tauri build` command.
- Copy the new AppImage over the old artifact.
- No data migration is required.

## Related Documents

- `FRONTEND.md`
- `docs/backend/DEPLOYMENT.md`
- `API.md`