# Layout
> Window geometry and panel layout for the SpeakAssist overlay.

## Purpose

- Defines window geometry.
- Defines the panel structure.
- Defines the collapse behavior.

## Scope

Includes:

- Window size and position.
- Component hierarchy of the panel.
- Resize and collapse rules.

Excludes:

- View state content. See `PAGES.md`.

## Definitions

- `Panel` = The content area of the overlay window.
- `Floating Chip` = The collapsed 56 px pill that restores the window.
- `Channel` = The overlay as a whole, when shown or hidden.

## Window Geometry

- Window width: 380 px by default.
- Window height: 600 px by default; content scrolls internally.
- Minimum width: 280 px.
- Minimum height: 160 px.
- Initial position: top-right corner of the primary monitor's usable area (monitor minus reserved/exclusive zones).
- On Wayland the position is expressed as margins from the usable-area origin (`overlay_move`), not as absolute screen coordinates.
- The window is resizable.
- The window is draggable by its header area.

## Drag & resize

On Wayland the overlay is a `wlr-layer-shell` surface: Hyprland does not move or resize it, so the app moves it itself.

- **Dragging** is handled by `useDraggable`. Since the app moves the surface, the pointer cannot be read from the DOM: `clientX`/`clientY` are measured against a surface that is already moving, and in WebKitGTK `screenX`/`screenY` behave the same way. Instead the hook samples the compositor's absolute pointer position (`overlay_cursor_position`, Hyprland IPC) and applies the **incremental deltas** through `overlay_move`. Sampling starts from the position captured on `mousedown` and takes one last sample on release, so the whole gesture is 1:1. No feedback loop is involved: applying a residual against a grab point over-applied by ~15% on fast drags, because the compositor is one frame behind.
- The stored position is the pointer's position (unclamped) and the usable area only crops what is painted. On release the position is settled back inside the usable area, so the panel never drifts off-screen and does not detach from the cursor after touching an edge.
- If the compositor cannot report the pointer (non-Hyprland Wayland), the hook falls back to the local residual against the grab point, which is approximate.
- **Resizing** uses the `ResizeGrip` corner affordance, which calls `overlay_resize` with the new logical width/height.
- The `data-tauri-drag-region` attribute is NOT used on Wayland.
- On X11 the compositor moves/resizes the window natively through `startDragging()`.

## Always On Top

- The window MUST be always on top while it exists.
- Wayland: provided by the `overlay` layer of `wlr-layer-shell` (level 3, above Quickshell's `top` layer). No compositor decorations, animations, borders, shadow, or taskbar entry.
- X11: provided by `set_always_on_top(true)` as fallback.
- Always-on-top is inactive only while the window is hidden.
- The backend does not influence window state.

## Collapse Behavior

- Hiding the channel collapses the window into the Floating Chip.
- The Floating Chip size is 56 px by 56 px.
- The Floating Chip stays in the last panel position and can be dragged anywhere with the pointer.
- Dragging the Floating Chip moves the surface with the same pointer-following rule as the panel (native window drag on X11); a click without movement restores the panel.
- On restore, the panel is repositioned to stay fully inside the monitor work area.
- The Floating Chip contains the toggle button and a session status dot.
- Clicking the Floating Chip restores the panel.
- The global hotkey toggles between panel and Floating Chip.

## Panel Structure

```text
Window (380 px)
└── Header bar (draggable)
    ├── Status dot
    ├── Title
    ├── Collapse button
    └── Close button
└── Content area
    └── Rendered view: PresentationState / IdleState / ActiveState / EndedState
```

Rules:

- The header bar enables window dragging.
- The header close button closes the window and exits the app.
- The content area has a fixed height with internal scrolling.

## Resize Rules

- The user can resize the window with the native window border.
- Content MUST wrap and never overflow horizontally.
- Long text MUST truncate with an ellipsis when the window is at minimum width.

## Related Documents

- `FRONTEND.md`
- `DESIGN.md`
- `COMPONENTS.md`
- `PAGES.md`