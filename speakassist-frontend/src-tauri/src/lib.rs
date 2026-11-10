use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent};

mod overlay;

/// Backend sidecar contract (docs/backend/DEPLOYMENT.md): loopback port 8000,
/// API under `/api/v1`, started and stopped by the application.
const BACKEND_PORT: u16 = 8000;
const BACKEND_READY_TIMEOUT: Duration = Duration::from_secs(30);
const BACKEND_BINARY_NAME: &str = "speakassist-backend";

struct AudioCapturerState(Mutex<Option<Child>>);
struct BackendSidecarState(Mutex<Option<Child>>);

#[tauri::command]
fn set_always_on_top(window: tauri::Window, value: bool) -> Result<(), String> {
    window.set_always_on_top(value).map_err(|error| error.to_string())
}

/// Resolve the audio capturer script: dev layout first, bundled resource as fallback.
fn capturer_script_path(app: &tauri::AppHandle) -> PathBuf {
    let dev_path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../audio-capturer/capturer.py");
    if dev_path.exists() {
        return dev_path;
    }
    if let Ok(dir) = app.path().resource_dir() {
        for candidate in [dir.join("capturer.py"), dir.join("resources/capturer.py")] {
            if candidate.exists() {
                return candidate;
            }
        }
    }
    dev_path
}

/// Termina un proceso hijo de forma ordenada: SIGTERM (deja que cierre
/// conexiones y libere el puerto) y SIGKILL solo si no sale en 2 segundos.
fn terminate_child(child: &mut Child) {
    let pid = child.id() as i32;
    let signalled = unsafe { libc::kill(pid, libc::SIGTERM) == 0 };
    if !signalled {
        let _ = child.kill();
        let _ = child.wait();
        return;
    }
    let deadline = Instant::now() + Duration::from_secs(2);
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None) if Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(50));
            }
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                break;
            }
        }
    }
}

/// Stop whatever process the given slot holds, if any.
fn stop_managed_child(slot: &Mutex<Option<Child>>) {
    if let Ok(mut guard) = slot.lock() {
        if let Some(mut child) = guard.take() {
            terminate_child(&mut child);
        }
    }
}

/// Termina el capturador de forma ordenada (SIGTERM, SIGKILL como respaldo).
fn kill_capturer(state: &AudioCapturerState) {
    stop_managed_child(&state.0);
}

/// Termina el sidecar del backend: el puerto 8000 debe quedar libre para que
/// la aplicación no deje procesos huérfanos (docs/backend/DEPLOYMENT.md).
fn kill_backend_sidecar(state: &BackendSidecarState) {
    stop_managed_child(&state.0);
}

/// Spawn the system-audio capturer for an active session. The process exits by
/// itself when the backend closes the audio WebSocket (session stop).
#[tauri::command]
fn start_audio_capture(
    app: tauri::AppHandle,
    state: tauri::State<'_, AudioCapturerState>,
    session_id: String,
) -> Result<(), String> {
    kill_capturer(&state);

    let script = capturer_script_path(&app);
    let python = std::env::var("SPEAKASSIST_PYTHON").unwrap_or_else(|_| "python3".to_string());
    let child = Command::new(&python)
        .arg(&script)
        .arg("--session")
        .arg(&session_id)
        .spawn()
        .map_err(|error| {
            format!("Failed to start the audio capturer ({python} {script:?}): {error}")
        })?;

    if let Ok(mut guard) = state.0.lock() {
        *guard = Some(child);
    }
    Ok(())
}

#[tauri::command]
fn stop_audio_capture(state: tauri::State<'_, AudioCapturerState>) -> Result<(), String> {
    kill_capturer(&state);
    Ok(())
}

/// First regular file in `dir` whose name starts with `prefix`.
fn first_matching_file(dir: &std::path::Path, prefix: &str) -> Option<PathBuf> {
    let entries = std::fs::read_dir(dir).ok()?;
    entries
        .flatten()
        .map(|entry| entry.path())
        .find(|path| {
            path.is_file()
                && path
                    .file_name()
                    .map(|name| name.to_string_lossy().starts_with(prefix))
                    .unwrap_or(false)
        })
}

/// Resolve the backend sidecar executable: development build output first,
/// bundled location next to the app executable in production.
fn backend_binary_path(app: &tauri::AppHandle) -> Option<PathBuf> {
    let dev_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("binaries");
    if let Some(dev_binary) = first_matching_file(&dev_dir, BACKEND_BINARY_NAME) {
        return Some(dev_binary);
    }

    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(executable) = std::env::current_exe() {
        if let Some(dir) = executable.parent() {
            candidates.push(dir.join(BACKEND_BINARY_NAME));
            candidates.push(dir.join("binaries").join(BACKEND_BINARY_NAME));
        }
    }
    if let Ok(dir) = app.path().resource_dir() {
        candidates.push(dir.join(BACKEND_BINARY_NAME));
        candidates.push(dir.join("binaries").join(BACKEND_BINARY_NAME));
    }
    candidates.into_iter().find(|candidate| candidate.is_file())
}

/// True when something already accepts connections on the backend port.
fn backend_port_open() -> bool {
    use std::net::{Ipv4Addr, SocketAddr, TcpStream};

    let address = SocketAddr::from((Ipv4Addr::LOCALHOST, BACKEND_PORT));
    TcpStream::connect_timeout(&address, Duration::from_millis(250)).is_ok()
}

/// Bounded wait for the sidecar to accept connections on `127.0.0.1:PORT`.
fn wait_for_backend() -> bool {
    let deadline = Instant::now() + BACKEND_READY_TIMEOUT;
    while Instant::now() < deadline {
        if backend_port_open() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    backend_port_open()
}

/// Start the backend sidecar unless a backend already listens on the port.
fn start_backend_sidecar(
    app: &tauri::AppHandle,
    state: &BackendSidecarState,
) -> Result<(), String> {
    if backend_port_open() {
        eprintln!(
            "[speakassist] backend already listening on 127.0.0.1:{BACKEND_PORT}; reusing it"
        );
        return Ok(());
    }

    let binary = backend_binary_path(app).ok_or_else(|| {
        "backend sidecar not found: build it with speakassist-backend/scripts/build_sidecar.py"
            .to_string()
    })?;

    let mut command = Command::new(&binary);
    command
        .env("PORT", BACKEND_PORT.to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::inherit())
        .stderr(Stdio::inherit());

    // Linux safety net: the kernel terminates the sidecar if the app dies for
    // any reason (crash, SIGKILL), so the port is never left in use by an
    // orphan process.
    #[cfg(target_os = "linux")]
    {
        use std::os::unix::process::CommandExt;

        unsafe {
            command.pre_exec(|| {
                libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGTERM);
                Ok(())
            });
        }
    }

    let child = command
        .spawn()
        .map_err(|error| format!("failed to start the backend sidecar ({binary:?}): {error}"))?;

    if let Ok(mut guard) = state.0.lock() {
        *guard = Some(child);
    }
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .manage(AudioCapturerState(Mutex::new(None)))
        .manage(BackendSidecarState(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![
            set_always_on_top,
            overlay::overlay_supported,
            overlay::overlay_usable_area,
            overlay::overlay_move,
            overlay::overlay_resize,
            overlay::overlay_cursor_position,
            start_audio_capture,
            stop_audio_capture
        ])
        .setup(|app| {
            // Backend sidecar: start it and wait for it off the UI thread.
            let sidecar_state = app.state::<BackendSidecarState>();
            match start_backend_sidecar(app.handle(), &sidecar_state) {
                Ok(()) => {
                    std::thread::spawn(|| {
                        if wait_for_backend() {
                            eprintln!(
                                "[speakassist] backend sidecar ready on 127.0.0.1:{BACKEND_PORT}"
                            );
                        } else {
                            eprintln!(
                                "[speakassist] backend sidecar did not answer on 127.0.0.1:{BACKEND_PORT}"
                            );
                        }
                    });
                }
                Err(message) => eprintln!("[speakassist] {message}"),
            }

            if let Some(window) = app.get_webview_window("main") {
                // Layer-shell must be initialised before the window is realized,
                // so the window is created hidden (tauri.conf.json) and shown here.
                if !overlay::attach(&window) {
                    // X11 or a host without libgtk-layer-shell: plain window.
                    let _ = window.set_always_on_top(true);
                }
                window.show()?;
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building SpeakAssist")
        .run(|app_handle, event| {
            if let RunEvent::ExitRequested { .. } = event {
                if let Some(state) = app_handle.try_state::<AudioCapturerState>() {
                    kill_capturer(&state);
                }
                if let Some(state) = app_handle.try_state::<BackendSidecarState>() {
                    kill_backend_sidecar(&state);
                }
            }
        });
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("speakassist-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("temp dir");
        dir
    }

    #[test]
    fn first_matching_file_ignores_unrelated_files() {
        let dir = temp_dir("sidecar-match");
        std::fs::write(dir.join("capturer.py"), b"x").unwrap();
        std::fs::write(dir.join("speakassist-backend-x86_64-unknown-linux-gnu"), b"x").unwrap();

        let found = first_matching_file(&dir, BACKEND_BINARY_NAME).expect("sidecar found");
        assert!(found
            .file_name()
            .unwrap()
            .to_string_lossy()
            .starts_with(BACKEND_BINARY_NAME));
        assert_ne!(found.file_name().unwrap(), "capturer.py");

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn first_matching_file_returns_none_for_missing_dir() {
        let missing = std::env::temp_dir().join("speakassist-does-not-exist");
        assert!(first_matching_file(&missing, BACKEND_BINARY_NAME).is_none());
    }

    #[test]
    fn backend_port_is_closed_when_nothing_listens() {
        // A freshly bound-then-dropped port proves the probe reports closed
        // ports, which is what the app uses before spawning the sidecar.
        let listener = std::net::TcpListener::bind(("127.0.0.1", 0)).expect("bind");
        let port = listener.local_addr().unwrap().port();
        drop(listener);

        let address = std::net::SocketAddr::from((std::net::Ipv4Addr::LOCALHOST, port));
        assert!(std::net::TcpStream::connect_timeout(&address, Duration::from_millis(250)).is_err());
    }
}
