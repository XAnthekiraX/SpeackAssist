# Deployment
> Deployment specification for the unified SpeakAssist desktop application.

## Purpose

- Defines the build and distribution of the unified Tauri application (frontend + backend sidecar).

## Scope

Includes:

- Tauri build.
- System dependencies.
- Runtime prerequisites.

Excludes:

- Backend deployment as a separate service. See `docs/backend/DEPLOYMENT.md`.
- The host audio capturer. Contract in `docs/backend/INTEGRATIONS.md`.

## Definitions

- `AppImage` = The Linux distribution artifact from Tauri.
- `Artifact` = The produced binary bundle.

## Deployment Environment

- Target: Linux Fedora with Wayland.
- The unified application runs as a native Tauri application on the host.
- The backend runs as a Tauri sidecar managed by the application at `http://127.0.0.1:8000`.
- No separate backend container is required.

## System Dependencies

- WebKitGTK 4.1.
- GTK 3.
- librsvg.
- `libgtk-layer-shell.so.0` (gtk-layer-shell runtime, >= 0.6): loaded at runtime via `dlopen`. No build dependency (`gtk-layer-shell-devel` NOT required), no sudo required.
- A Rust toolchain is required only to build the artifact.

Fedora install example:

```text
sudo dnf install webkit2gtk4.1-devel gtk3-devel librsvg2-devel
# optional, Wayland overlay layer (runtime only, no -devel package)
sudo dnf install gtk-layer-shell
```

## Build

```text
npm install
npm run tauri build
```

Output:

- AppImage: `src-tauri/target/release/bundle/appimage/`.
- The artifact is self-contained except for the system dependencies.

### AppImage Tooling (host cache)

Tauri runs `linuxdeploy`, `linuxdeploy-plugin-appimage` and the GTK plugin from `~/.cache/tauri/`. On hosts with binutils newer than the `strip` embedded in linuxdeploy (e.g. Fedora 44, binutils 2.46), linuxdeploy's bundled `strip` cannot parse modern ELF `.relr.dyn` sections and the bundling step fails.

Fix already applied to the host cache: rebuild `~/.cache/tauri/linuxdeploy-x86_64.AppImage` from its own extracted content with `strip` replaced by the system one. If the cache is cleared, restore it with:

```text
tmp=$(mktemp -d)
cp ~/.cache/tauri/linuxdeploy-x86_64.AppImage "$tmp/linuxdeploy-x86_64.AppImage"
"$tmp/linuxdeploy-x86_64.AppImage" --appimage-extract
ln -sf "$(command -v strip)" "$tmp/squashfs-root/usr/bin/strip"
# repack: gzip squashfs, block 131072, fixed mkfs-time 0, and 'AI\x02' at offset 8
```

If the build still reports `Could not find plugin: gtk`, prepend `~/.cache/tauri` to `PATH` when running the build, e.g. `PATH="$HOME/.cache/tauri:$PATH" npm run tauri build`.

## Runtime Prerequisites

1. Ollama running on the host at `http://127.0.0.1:11434`.
2. Host prerequisites for the Audio Capturer: `python3` and `parec` (package `pulseaudio-utils`) or `pw-record` (package `pipewire-tools`). The overlay launches the capturer (`audio-capturer/capturer.py`) automatically on session start.
3. Overlay AppImage launched. The app starts the backend sidecar automatically at `http://127.0.0.1:8000`.

The backend sidecar bundles its Python dependencies (faster-whisper, FastAPI, etc.), so no backend container or manual Python install is required for it. `python3` on the host is only needed to run the audio capturer script.

## Environment Variable

- `VITE_API_BASE_URL` is embedded at build time.
- Default value: `http://127.0.0.1:8000`.
- Rebuilding with a different value changes the backend target.

## Tauri Configuration

- The window is always on top: on Wayland through the `wlr-layer-shell` `overlay` layer, on X11 through `set_always_on_top(true)`.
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