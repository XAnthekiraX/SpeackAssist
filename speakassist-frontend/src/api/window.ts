import { getCurrentWindow } from "@tauri-apps/api/window";

/** Inicia un arrastre del window desde el chip flotante (drag manual). */
export async function startWindowDrag(): Promise<void> {
  await getCurrentWindow().startDragging();
}

export interface LogicalRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/**
 * Sujeta una posición lógica para que un panel quede por completo dentro del
 * área de trabajo del monitor. Devuelve coordenadas redondeadas.
 */
export function clampToWorkArea(
  position: { x: number; y: number },
  workArea: LogicalRect,
  panel: { width: number; height: number },
  margin: number,
): { x: number; y: number } {
  const minX = workArea.x + margin;
  const minY = workArea.y + margin;
  const maxX = Math.max(workArea.x + workArea.width - panel.width - margin, minX);
  const maxY = Math.max(workArea.y + workArea.height - panel.height - margin, minY);
  return {
    x: Math.round(Math.min(Math.max(position.x, minX), maxX)),
    y: Math.round(Math.min(Math.max(position.y, minY), maxY)),
  };
}