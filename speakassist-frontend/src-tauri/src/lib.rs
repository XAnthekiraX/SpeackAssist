use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::Mutex;

use tauri::{Manager, RunEvent};

struct AudioCapturerState(Mutex<Option<Child>>);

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

/// Termina el capturador de forma ordenada: SIGTERM (deja que cierre el
/// WebSocket y mate a `parec`) y SIGKILL solo si no sale en 2 segundos.
fn kill_capturer(state: &AudioCapturerState) {
    if let Ok(mut guard) = state.0.lock() {
        if let Some(mut child) = guard.take() {
            let pid = child.id() as i32;
            let signalled = unsafe { libc::kill(pid, libc::SIGTERM) == 0 };
            if !signalled {
                let _ = child.kill();
                let _ = child.wait();
                return;
            }
            let deadline = std::time::Instant::now() + std::time::Duration::from_secs(2);
            loop {
                match child.try_wait() {
                    Ok(Some(_)) => break,
                    Ok(None) if std::time::Instant::now() < deadline => {
                        std::thread::sleep(std::time::Duration::from_millis(50));
                    }
                    _ => {
                        let _ = child.kill();
                        let _ = child.wait();
                        break;
                    }
                }
            }
        }
    }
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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .manage(AudioCapturerState(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![
            set_always_on_top,
            start_audio_capture,
            stop_audio_capture
        ])
        .setup(|app| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.set_always_on_top(true);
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
            }
        });
}
