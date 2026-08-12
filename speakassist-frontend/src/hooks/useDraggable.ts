import { useCallback, useRef } from "react";
import type { MouseEvent } from "react";
import { startWindowDrag } from "../api/window";

const DRAG_THRESHOLD_PX = 4;

interface DragState {
  startX: number;
  startY: number;
}

/** Determina si un gesto sobre el chip es un click o un arrastre. */
export function useDraggable() {
  const pressStartRef = useRef<DragState | null>(null);
  const pressedRef = useRef(false);
  const dragStartedRef = useRef(false);
  const wasDraggingRef = useRef(false);

  const onMouseDown = useCallback((event: MouseEvent<HTMLButtonElement>) => {
    if (event.button !== 0) {
      return;
    }
    pressStartRef.current = { startX: event.clientX, startY: event.clientY };
    pressedRef.current = true;
    dragStartedRef.current = false;
    wasDraggingRef.current = false;
  }, []);

  const onMouseMove = useCallback((event: MouseEvent<HTMLButtonElement>) => {
    const start = pressStartRef.current;
    if (!pressedRef.current || dragStartedRef.current || start === null) {
      return;
    }
    const distance = Math.max(
      Math.abs(event.clientX - start.startX),
      Math.abs(event.clientY - start.startY),
    );
    if (distance <= DRAG_THRESHOLD_PX) {
      return;
    }
    dragStartedRef.current = true;
    wasDraggingRef.current = true;
    void startWindowDrag().catch(() => {
      dragStartedRef.current = false;
      wasDraggingRef.current = false;
    });
  }, []);

  const onMouseUp = useCallback(() => {
    pressedRef.current = false;
    pressStartRef.current = null;
  }, []);

  /** Envuelve la acción del chip y la suprime si el gesto fue un arrastre. */
  const onClick = useCallback((action: () => void) => {
    return (): void => {
      const wasDragging = wasDraggingRef.current;
      wasDraggingRef.current = false;
      if (!wasDragging) {
        action();
      }
    };
  }, []);

  return { onMouseDown, onMouseMove, onMouseUp, onClick };
}