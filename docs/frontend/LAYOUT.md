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
- Initial position: top-right corner of the primary monitor.
- The window is resizable.
- The window is draggable by its header area.

## Always On Top

- The window MUST be always on top while it exists.
- Always-on-top is inactive only while the window is hidden.
- The backend does not influence window state.

## Collapse Behavior

- Hiding the channel collapses the window into the Floating Chip.
- The Floating Chip size is 56 px by 56 px.
- The Floating Chip stays in the last panel position and can be dragged anywhere with the pointer.
- Dragging the Floating Chip starts a native window drag; a click without movement restores the panel.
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