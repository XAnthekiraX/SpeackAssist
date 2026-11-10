import { invoke } from "@tauri-apps/api/core";

/**
 * Puente con la superficie `wlr-layer-shell` del backend Tauri.
 *
 * En Wayland la ventana no es un `xdg_toplevel` sino una superficie de la capa
 * `overlay`: no la administra Hyprland, se dibuja por encima de todo (incluido
 * Quickshell) y su posición se controla con márgenes, no con `setPosition`.
 */
/**
 * Indica si la ventana corre como superficie layer-shell (Wayland).
 */
export async function isOverlaySurface(): Promise<boolean> {
  try {
    return await invoke<boolean>("overlay_supported");
  } catch {
    return false;
  }
}

/** Mueve la superficie a `(x, y)` dentro del área útil del monitor. */
export async function moveOverlay(x: number, y: number): Promise<void> {
  await invoke("overlay_move", { x: Math.round(x), y: Math.round(y) });
}

export interface OverlayArea {
  width: number;
  height: number;
}

/**
 * Área útil del monitor (sin las zonas exclusivas de barras y docks).
 * Los márgenes de la superficie se miden contra esta área, así que es la
 * referencia correcta para colocar el panel arriba a la derecha.
 */
export async function usableOverlayArea(): Promise<OverlayArea | null> {
  try {
    const area = await invoke<unknown>("overlay_usable_area");
    if (area !== null && typeof area === "object") {
      const { width, height } = area as Partial<OverlayArea>;
      if (
        typeof width === "number" &&
        typeof height === "number" &&
        width > 0 &&
        height > 0
      ) {
        return { width, height };
      }
    }
    return null;
  } catch {
    return null;
  }
}

/** Redimensiona la superficie (panel ↔ chip). `setSize` no aplica aquí. */
export async function resizeOverlay(width: number, height: number): Promise<void> {
  await invoke("overlay_resize", {
    width: Math.round(width),
    height: Math.round(height),
  });
}

export interface PointerPosition {
  x: number;
  y: number;
}

/**
 * Posición absoluta del puntero según el compositor.
 *
 * Es la única referencia fiable para arrastrar una superficie layer-shell: como
 * la mueve la propia app, las coordenadas del DOM (`clientX`/`clientY` y también
 * `screenX`/`screenY` en WebKitGTK) se miden contra una superficie que ya se ha
 * desplazado y el panel se queda corto o se adelanta. Devuelve `null` si el
 * compositor no expone la posición (por ejemplo, fuera de Hyprland).
 */
export async function cursorPosition(): Promise<PointerPosition | null> {
  try {
    const position = await invoke<unknown>("overlay_cursor_position");
    if (position !== null && typeof position === "object") {
      const { x, y } = position as Partial<PointerPosition>;
      if (typeof x === "number" && typeof y === "number") {
        return { x, y };
      }
    }
    return null;
  } catch {
    return null;
  }
}
