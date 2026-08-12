import { invoke } from "@tauri-apps/api/core";

/** Mensaje mostrado en el overlay cuando no se puede iniciar la captura. */
export const AUDIO_CAPTURE_START_FAILED_MESSAGE =
  "No se pudo iniciar la captura de audio del sistema.";

/**
 * Lanza el capturador de audio de sistema (componente host) para una sesión.
 * El proceso termina solo cuando el backend cierra el WebSocket de audio.
 */
export async function startAudioCapture(sessionId: string): Promise<void> {
  try {
    await invoke("start_audio_capture", { sessionId });
  } catch {
    throw new Error(AUDIO_CAPTURE_START_FAILED_MESSAGE);
  }
}

/** Detiene el capturador de audio de sistema (best-effort). */
export async function stopAudioCapture(): Promise<void> {
  try {
    await invoke("stop_audio_capture");
  } catch {
    // La sesión ya está detenida; no hay nada más que hacer.
  }
}
