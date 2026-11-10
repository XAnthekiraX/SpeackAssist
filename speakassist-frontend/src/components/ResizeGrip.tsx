import { useCallback, useRef } from "react";
import type { MouseEvent } from "react";

export interface SurfaceSize {
  width: number;
  height: number;
}

interface ResizeGripProps {
  size: SurfaceSize;
  min: SurfaceSize;
  max: SurfaceSize;
  onResize: (size: SurfaceSize) => void;
}

interface ResizeState {
  startX: number;
  startY: number;
  width: number;
  height: number;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), Math.max(min, max));
}

/**
 * Esquina de redimensionado para la superficie overlay.
 *
 * En Wayland una superficie layer-shell no tiene bordes gestionados por el
 * compositor, así que el redimensionado lo aporta la interfaz.
 */
export function ResizeGrip({ size, min, max, onResize }: ResizeGripProps) {
  const stateRef = useRef<ResizeState | null>(null);

  const handleMouseDown = useCallback(
    (event: MouseEvent<HTMLDivElement>) => {
      if (event.button !== 0) {
        return;
      }
      event.preventDefault();
      stateRef.current = {
        startX: event.clientX,
        startY: event.clientY,
        width: size.width,
        height: size.height,
      };
    },
    [size.height, size.width],
  );

  const handleMouseMove = useCallback(
    (event: MouseEvent<HTMLDivElement>) => {
      const state = stateRef.current;
      if (state === null) {
        return;
      }
      onResize({
        width: Math.round(clamp(state.width + (event.clientX - state.startX), min.width, max.width)),
        height: Math.round(
          clamp(state.height + (event.clientY - state.startY), min.height, max.height),
        ),
      });
    },
    [max.height, max.width, min.height, min.width, onResize],
  );

  const handleMouseUp = useCallback(() => {
    stateRef.current = null;
  }, []);

  return (
    <div
      data-testid="resize-grip"
      aria-hidden="true"
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      className="absolute bottom-0 right-0 h-3 w-3 cursor-nwse-resize"
    />
  );
}
