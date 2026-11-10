//! Wayland overlay surface support built on `wlr-layer-shell`.
//!
//! Why this exists: on Wayland an `xdg_toplevel` can never be drawn above a
//! layer-shell surface (Quickshell bars, launchers, notification daemons) and
//! xdg-shell has no "keep above" request, so `set_always_on_top` is a silent
//! no-op. Turning the SpeakAssist window into a `wlr-layer-shell` surface on the
//! `overlay` layer gives it:
//!
//! - stacking above every normal window and above the `top` layer,
//! - no compositor decorations, animations, borders, shadow or taskbar entry,
//! - a transparent background owned only by the web content,
//! - no window-manager ownership (Hyprland never manages it).
//!
//! `libgtk-layer-shell` is loaded at runtime with `dlopen` on purpose: the
//! project builds without the `gtk-layer-shell-devel` package, the AppImage does
//! not need to bundle the library, and on X11 (or a host without the library)
//! the app degrades to a regular toplevel window instead of failing.

use std::ffi::{c_char, c_int, c_void, CString};
use std::io::{Read, Write};
use std::os::unix::net::UnixStream;
use std::sync::OnceLock;
use std::time::Duration;

use tauri::Manager;

/// Opaque `GtkWindow*`.
type GtkWindow = *mut c_void;

// GtkLayerShellEdge
const EDGE_LEFT: c_int = 0;
const EDGE_TOP: c_int = 2;
// GtkLayerShellLayer
const LAYER_OVERLAY: c_int = 3;
// GtkLayerShellKeyboardMode
const KEYBOARD_MODE_ON_DEMAND: c_int = 2;

/// Namespace used by the compositor (`hyprctl layers`) and by user rules such
/// as `layerrule = blur, speakassist`.
pub const NAMESPACE: &str = "speakassist";

/// Initial margins, close to the documented top-right start position. The
/// frontend refines them once it knows the monitor geometry.
const INITIAL_MARGIN: c_int = 12;

/// Fallback size when GTK reports no default size (mirrors `tauri.conf.json`).
const DEFAULT_WIDTH: i32 = 380;
const DEFAULT_HEIGHT: i32 = 600;
/// Below this the reported size is treated as "not set yet".
const MIN_SIZE: i32 = 32;

struct LayerShell {
    /// Kept alive for the whole process; the function pointers borrow from it.
    _library: libloading::Library,
    is_supported: unsafe extern "C" fn() -> c_int,
    init_for_window: unsafe extern "C" fn(GtkWindow),
    set_namespace: unsafe extern "C" fn(GtkWindow, *const c_char),
    set_layer: unsafe extern "C" fn(GtkWindow, c_int),
    set_anchor: unsafe extern "C" fn(GtkWindow, c_int, c_int),
    set_margin: unsafe extern "C" fn(GtkWindow, c_int, c_int),
    set_exclusive_zone: unsafe extern "C" fn(GtkWindow, c_int),
    set_keyboard_mode: unsafe extern "C" fn(GtkWindow, c_int),
}

static LAYER_SHELL: OnceLock<Option<LayerShell>> = OnceLock::new();

fn layer_shell() -> Option<&'static LayerShell> {
    LAYER_SHELL.get_or_init(|| unsafe { open_library() }.ok()).as_ref()
}

unsafe fn open_library() -> Result<LayerShell, libloading::Error> {
    let library = libloading::Library::new("libgtk-layer-shell.so.0")?;
    // `gtk_layer_set_keyboard_mode` needs gtk-layer-shell >= 0.6 (2022).
    let is_supported =
        *library.get::<unsafe extern "C" fn() -> c_int>(b"gtk_layer_is_supported\0")?;
    let init_for_window =
        *library.get::<unsafe extern "C" fn(GtkWindow)>(b"gtk_layer_init_for_window\0")?;
    let set_namespace = *library
        .get::<unsafe extern "C" fn(GtkWindow, *const c_char)>(b"gtk_layer_set_namespace\0")?;
    let set_layer =
        *library.get::<unsafe extern "C" fn(GtkWindow, c_int)>(b"gtk_layer_set_layer\0")?;
    let set_anchor =
        *library.get::<unsafe extern "C" fn(GtkWindow, c_int, c_int)>(b"gtk_layer_set_anchor\0")?;
    let set_margin =
        *library.get::<unsafe extern "C" fn(GtkWindow, c_int, c_int)>(b"gtk_layer_set_margin\0")?;
    let set_exclusive_zone = *library
        .get::<unsafe extern "C" fn(GtkWindow, c_int)>(b"gtk_layer_set_exclusive_zone\0")?;
    let set_keyboard_mode = *library
        .get::<unsafe extern "C" fn(GtkWindow, c_int)>(b"gtk_layer_set_keyboard_mode\0")?;
    Ok(LayerShell {
        _library: library,
        is_supported,
        init_for_window,
        set_namespace,
        set_layer,
        set_anchor,
        set_margin,
        set_exclusive_zone,
        set_keyboard_mode,
    })
}

/// True when the compositor supports layer-shell and the library is present.
/// Must be called on the GTK main thread.
pub fn available() -> bool {
    layer_shell().is_some_and(|layer| unsafe { (layer.is_supported)() != 0 })
}

fn gtk_window_ptr(window: &tauri::WebviewWindow) -> Option<GtkWindow> {
    use gtk::glib::translate::ToGlibPtr;
    use gtk::prelude::Cast;

    let window = window.gtk_window().ok()?;
    let widget = window.upcast_ref::<gtk::Window>();
    let raw: *mut gtk::ffi::GtkWindow = widget.to_glib_none().0;
    Some(raw as GtkWindow)
}

/// Turns the window into an overlay-layer surface. Must run before the window is
/// shown: gtk-layer-shell rejects already realized windows.
pub fn attach(window: &tauri::WebviewWindow) -> bool {
    let Some(layer) = layer_shell() else {
        return false;
    };
    if unsafe { (layer.is_supported)() } == 0 {
        return false;
    }
    let Some(gtk_window) = gtk_window_ptr(window) else {
        return false;
    };
    unsafe {
        (layer.init_for_window)(gtk_window);
        if let Ok(namespace) = CString::new(NAMESPACE) {
            (layer.set_namespace)(gtk_window, namespace.as_ptr());
        }
        (layer.set_layer)(gtk_window, LAYER_OVERLAY);
        (layer.set_anchor)(gtk_window, EDGE_TOP, 1);
        (layer.set_anchor)(gtk_window, EDGE_LEFT, 1);
        (layer.set_margin)(gtk_window, EDGE_TOP, INITIAL_MARGIN);
        (layer.set_margin)(gtk_window, EDGE_LEFT, INITIAL_MARGIN);
        // Do not reserve desktop space, and only take the keyboard when clicked.
        (layer.set_exclusive_zone)(gtk_window, 0);
        (layer.set_keyboard_mode)(gtk_window, KEYBOARD_MODE_ON_DEMAND);
    }
    // gtk-layer-shell sizes the surface from the widget's *size request*, not
    // from `gtk_window_set_default_size`. Without an explicit request the
    // surface stays at 0x0 and the compositor never maps it (blank window).
    let (width, height) = initial_size(window);
    set_size_request(&window_handle(window), width, height);
    true
}

fn window_handle(window: &tauri::WebviewWindow) -> gtk::ApplicationWindow {
    // Only called right after a successful `gtk_window()` in `attach`.
    window.gtk_window().expect("main window is a GTK window")
}

fn initial_size(window: &tauri::WebviewWindow) -> (i32, i32) {
    let scale = window.scale_factor().unwrap_or(1.0);
    if let Ok(size) = window.inner_size() {
        let width = (size.width as f64 / scale).round() as i32;
        let height = (size.height as f64 / scale).round() as i32;
        if width >= MIN_SIZE && height >= MIN_SIZE {
            return (width, height);
        }
    }
    (DEFAULT_WIDTH, DEFAULT_HEIGHT)
}

fn set_size_request(window: &gtk::ApplicationWindow, width: i32, height: i32) {
    use gtk::prelude::WidgetExt;

    window.set_size_request(width.max(1), height.max(1));
}

/// Runs a layer-shell mutation on the GTK main thread with the main window.
fn on_main_thread<F>(app: &tauri::AppHandle, action: F) -> Result<(), String>
where
    F: FnOnce(&'static LayerShell, GtkWindow) + Send + 'static,
{
    let app = app.clone();
    app.clone()
        .run_on_main_thread(move || {
            let (Some(layer), Some(window)) = (layer_shell(), app.get_webview_window("main")) else {
                return;
            };
            if let Some(gtk_window) = gtk_window_ptr(&window) {
                action(layer, gtk_window);
            }
        })
        .map_err(|error| error.to_string())
}

/// Usable desktop area reported by the compositor (monitor minus the exclusive
/// zones of bars and docks). Margins are relative to this area, so the frontend
/// needs it to land exactly on the top-right corner.
#[derive(serde::Serialize)]
pub struct UsableArea {
    width: i32,
    height: i32,
}

#[tauri::command]
pub fn overlay_usable_area() -> Option<UsableArea> {
    // Wayland does not expose exclusive zones to clients (GTK reports the full
    // monitor), so the value is refined through the compositor when available.
    // Any failure falls back to the monitor size in the frontend.
    let output = std::process::Command::new("hyprctl")
        .args(["-j", "monitors"])
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    let monitors: serde_json::Value = serde_json::from_slice(&output.stdout).ok()?;
    let monitors = monitors.as_array()?;
    let monitor = monitors
        .iter()
        .find(|monitor| monitor["focused"].as_bool().unwrap_or(false))
        .or_else(|| monitors.first())?;
    let width = monitor["width"].as_i64()? as i32;
    let height = monitor["height"].as_i64()? as i32;
    let reserved = monitor["reserved"].as_array()?;
    let inset = |index: usize| -> Option<i32> {
        reserved.get(index)?.as_i64().map(|value| value as i32)
    };
    let usable_width = width - inset(0)? - inset(2)?;
    let usable_height = height - inset(1)? - inset(3)?;
    if usable_width <= 0 || usable_height <= 0 {
        return None;
    }
    Some(UsableArea {
        width: usable_width,
        height: usable_height,
    })
}

/// Whether the overlay surface is active. The frontend uses it to pick between
/// layer-shell positioning (margins) and the regular window API.
#[tauri::command]
pub fn overlay_supported() -> bool {
    available()
}

/// Absolute pointer position reported by the compositor.
#[derive(serde::Serialize)]
pub struct CursorPosition {
    x: i32,
    y: i32,
}

/// Absolute pointer position in screen coordinates.
///
/// Needed for dragging: a layer surface is moved by the app itself, so the
/// web content's `clientX`/`clientY` (and even `screenX`/`screenY` in
/// WebKitGTK) are measured against a surface that is already moving. Subtracting
/// consecutive samples then discounts the movement the app applied and the panel
/// lags behind the pointer. The compositor's own cursor position is immune to
/// that.
///
/// Hyprland is queried over its IPC socket (no process spawn per sample). On any
/// failure it falls back to `hyprctl cursorpos`.
#[tauri::command]
pub fn overlay_cursor_position() -> Option<CursorPosition> {
    let raw = hyprland_request("cursorpos").or_else(|| {
        let output = std::process::Command::new("hyprctl")
            .arg("cursorpos")
            .output()
            .ok()?;
        if !output.status.success() {
            return None;
        }
        Some(String::from_utf8_lossy(&output.stdout).into_owned())
    })?;
    let (x, y) = raw.trim().split_once(',')?;
    Some(CursorPosition {
        x: x.trim().parse().ok()?,
        y: y.trim().parse().ok()?,
    })
}

/// Sends one request to the Hyprland IPC socket.
fn hyprland_request(command: &str) -> Option<String> {
    let signature = std::env::var("HYPRLAND_INSTANCE_SIGNATURE").ok()?;
    let runtime_dir = std::env::var("XDG_RUNTIME_DIR").ok()?;
    let path = format!("{runtime_dir}/hypr/{signature}/.socket.sock");
    let mut stream = UnixStream::connect(path).ok()?;
    stream
        .set_read_timeout(Some(Duration::from_millis(250)))
        .ok()?;
    stream.write_all(command.as_bytes()).ok()?;
    let mut response = String::new();
    stream.read_to_string(&mut response).ok()?;
    Some(response)
}

/// Moves the overlay surface to `(x, y)` inside the monitor's usable area.
#[tauri::command]
pub fn overlay_move(app: tauri::AppHandle, x: i32, y: i32) -> Result<(), String> {
    on_main_thread(&app, move |layer, gtk_window| unsafe {
        (layer.set_margin)(gtk_window, EDGE_LEFT, x);
        (layer.set_margin)(gtk_window, EDGE_TOP, y);
    })
}

/// Resizes the overlay surface (panel <-> floating chip). layer-shell ignores
/// `setSize`, so the GTK size request is updated instead.
#[tauri::command]
pub fn overlay_resize(app: tauri::AppHandle, width: i32, height: i32) -> Result<(), String> {
    on_window(&app, move |window| set_size_request(&window, width, height))
}

/// Runs a window mutation on the GTK main thread with the main window.
fn on_window<F>(app: &tauri::AppHandle, action: F) -> Result<(), String>
where
    F: FnOnce(&gtk::ApplicationWindow) + Send + 'static,
{
    let app = app.clone();
    app.clone()
        .run_on_main_thread(move || {
            if let Some(window) = app.get_webview_window("main") {
                if let Ok(gtk_window) = window.gtk_window() {
                    action(&gtk_window);
                }
            }
        })
        .map_err(|error| error.to_string())
}
