import { useCallback, useEffect, useRef } from "react";
import type { MouseEvent } from "react";
import { startWindowDrag } from "../api/window";

const DRAG_THRESHOLD_PX = 4;
/** ~1 frame; jsdom has no rAF in some setups, so fall back to a timer. */
const FRAME_MS = 16;

function scheduleFrame(callback: () => void): number {
  if (typeof requestAnimationFrame === "function") {
    return requestAnimationFrame(callback);
  }
  return setTimeout(callback, FRAME_MS) as unknown as number;
}

function cancelFrame(handle: number): void {
  if (typeof cancelAnimationFrame === "function") {
    cancelAnimationFrame(handle);
    return;
  }
  clearTimeout(handle as unknown as ReturnType<typeof setTimeout>);
}

/** Desplazamiento relativo que la app aplica a la superficie overlay. */
export type MoveBy = (dx: number, dy: number) => void;

/** Posición absoluta del puntero en coordenadas de pantalla. */
export interface CursorPoint {
  x: number;
  y: number;
}

/** Lee la posición absoluta del puntero del compositor (`null` si no hay). */
export type ReadCursor = () => Promise<CursorPoint | null>;

interface DragState {
  startX: number;
  startY: number;
  grabX: number;
  grabY: number;
}

/**
 * Tipo de arrastre activo:
 * - `window`: el compositor mueve la ventana (`startDragging`).
 * - `compositor`: la app mueve la superficie con deltas del puntero del
 *   compositor (exacto, sin realimentación).
 * - `surface`: reserva para compositores que no exponen el cursor; aproxima
 *   con el residuo de las coordenadas locales.
 */
type DragMode = "idle" | "window" | "compositor" | "surface";

/**
 * Gesto de arrastre de la ventana.
 *
 * En Wayland la superficie layer-shell la mueve la app, así que el puntero no
 * puede leerse del DOM: `clientX`/`clientY` se miden contra una superficie que
 * ya se ha desplazado (y en WebKitGTK `screenX`/`screenY` también). Por eso se
 * usa `readCursor` (posición absoluta del compositor) y se aplican los deltas
 * incrementales con `moveBy`. Sin bucle de realimentación no hay
 * sobreaplicación cuando el compositor va un frame por detrás.
 *
 * Si `readCursor` no está disponible (otro compositor), se cae al modelo de
 * residuo contra el punto de agarre, que es aproximado.
 *
 * Los movimientos se escuchan en `window` para que el arrastre siga funcionando
 * cuando el puntero sale del elemento.
 */
export function useDraggable(
  options: { moveBy?: MoveBy; readCursor?: ReadCursor; onDragEnd?: () => void } = {},
) {
  const stateRef = useRef<DragState | null>(null);
  const pressedRef = useRef(false);
  const modeRef = useRef<DragMode>("idle");
  const dragStartedRef = useRef(false);
  const wasDraggingRef = useRef(false);
  const moveByRef = useRef<MoveBy | undefined>(options.moveBy);
  const readCursorRef = useRef<ReadCursor | undefined>(options.readCursor);
  const onDragEndRef = useRef<(() => void) | undefined>(options.onDragEnd);
  moveByRef.current = options.moveBy;
  readCursorRef.current = options.readCursor;
  onDragEndRef.current = options.onDragEnd;

  const frameRef = useRef<number | null>(null);
  const cursorRef = useRef<CursorPoint | null>(null);
  const referenceRef = useRef<CursorPoint | null>(null);
  const referencePromiseRef = useRef<Promise<CursorPoint | null> | null>(null);
  const localRef = useRef<CursorPoint>({ x: 0, y: 0 });
  const appliedLocalRef = useRef<CursorPoint>({ x: 0, y: 0 });
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const cancelPendingFrame = useCallback(() => {
    if (frameRef.current !== null) {
      cancelFrame(frameRef.current);
      frameRef.current = null;
    }
  }, []);

  /** Mueve la superficie con el delta entre dos muestras del compositor. */
  const sampleCursor = useCallback(() => {
    frameRef.current = null;
    if (modeRef.current !== "compositor" || !pressedRef.current) {
      return;
    }
    void (async () => {
      const cursor = await readCursorRef.current?.();
      if (modeRef.current !== "compositor" || !pressedRef.current) {
        return;
      }
      const previous = cursorRef.current;
      if (cursor !== null && cursor !== undefined) {
        cursorRef.current = cursor;
        if (previous !== null) {
          const dx = cursor.x - previous.x;
          const dy = cursor.y - previous.y;
          if (dx !== 0 || dy !== 0) {
            moveByRef.current?.(dx, dy);
          }
        }
      }
      if (modeRef.current === "compositor" && pressedRef.current && mountedRef.current) {
        frameRef.current = scheduleFrame(sampleCursor);
      }
    })();
  }, []);

  /** Reserva: residuo respecto del punto de agarre, una vez por frame. */
  const flushResidual = useCallback(() => {
    frameRef.current = null;
    const state = stateRef.current;
    if (modeRef.current !== "surface" || !pressedRef.current || state === null) {
      return;
    }
    const local = localRef.current;
    if (local.x === appliedLocalRef.current.x && local.y === appliedLocalRef.current.y) {
      return;
    }
    appliedLocalRef.current = local;
    const dx = local.x - state.grabX;
    const dy = local.y - state.grabY;
    if (dx !== 0 || dy !== 0) {
      moveByRef.current?.(dx, dy);
    }
  }, []);

  const endDrag = useCallback(() => {
    cancelPendingFrame();
    const dragged = wasDraggingRef.current;
    const mode = modeRef.current;
    pressedRef.current = false;
    modeRef.current = "idle";
    stateRef.current = null;
    dragStartedRef.current = false;
    // `wasDraggingRef` se conserva hasta que llega el `click`, que es donde se
    // decide si la acción del elemento debe suprimirse.
    if (!dragged) {
      cursorRef.current = null;
      return;
    }
    if (mode === "compositor") {
      // Última muestra tras soltar: el último frame puede no haberse pintado y
      // se perderían los últimos píxeles del recorrido.
      const previous = cursorRef.current;
      void (async () => {
        const cursor = await readCursorRef.current?.();
        if (cursor !== null && cursor !== undefined && previous !== null) {
          const dx = cursor.x - previous.x;
          const dy = cursor.y - previous.y;
          if (dx !== 0 || dy !== 0) {
            moveByRef.current?.(dx, dy);
          }
        }
        cursorRef.current = null;
        onDragEndRef.current?.();
      })();
      return;
    }
    cursorRef.current = null;
    onDragEndRef.current?.();
  }, [cancelPendingFrame]);

  /** Comienza el arrastre cuando el gesto supera el umbral. */
  const beginDrag = useCallback(
    async (local: CursorPoint) => {
      dragStartedRef.current = true;
      wasDraggingRef.current = true;
      const state = stateRef.current;
      if (moveByRef.current === undefined) {
        modeRef.current = "window";
        void startWindowDrag().catch(() => {
          endDrag();
        });
        return;
      }
      if (state !== null) {
        state.grabX = local.x;
        state.grabY = local.y;
      }
      localRef.current = local;
      appliedLocalRef.current = local;

      if (readCursorRef.current !== undefined) {
        // Referencia tomada al pulsar: así el recorrido del puntero desde el
        // `mousedown` no se pierde mientras llega la primera muestra.
        let first = referenceRef.current;
        if (first === null && referencePromiseRef.current !== null) {
          first = await referencePromiseRef.current;
        }
        if (!pressedRef.current) {
          return;
        }
        if (first === null) {
          first = (await readCursorRef.current?.()) ?? null;
        }
        if (!pressedRef.current) {
          return;
        }
        if (first !== null) {
          modeRef.current = "compositor";
          cursorRef.current = first;
          sampleCursor();
          return;
        }
      }
      modeRef.current = "surface";
      if (frameRef.current === null) {
        frameRef.current = scheduleFrame(flushResidual);
      }
    },
    [endDrag, flushResidual, sampleCursor],
  );

  useEffect(() => {
    const handleMove = (event: globalThis.MouseEvent) => {
      const state = stateRef.current;
      if (!pressedRef.current || state === null) {
        return;
      }
      localRef.current = { x: event.clientX, y: event.clientY };
      if (!dragStartedRef.current) {
        const distance = Math.max(
          Math.abs(localRef.current.x - state.startX),
          Math.abs(localRef.current.y - state.startY),
        );
        if (distance <= DRAG_THRESHOLD_PX) {
          return;
        }
        void beginDrag(localRef.current);
        return;
      }
      if (modeRef.current === "surface" && frameRef.current === null) {
        frameRef.current = scheduleFrame(flushResidual);
      }
    };

    window.addEventListener("mousemove", handleMove);
    window.addEventListener("mouseup", endDrag);
    return () => {
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", endDrag);
    };
  }, [beginDrag, endDrag, flushResidual]);

  useEffect(() => cancelPendingFrame, [cancelPendingFrame]);

  const onMouseDown = useCallback(
    (event: MouseEvent<HTMLElement>) => {
      if (event.button !== 0) {
        return;
      }
      cancelPendingFrame();
      const local = { x: event.clientX, y: event.clientY };
      stateRef.current = {
        startX: local.x,
        startY: local.y,
        grabX: local.x,
        grabY: local.y,
      };
      localRef.current = local;
      appliedLocalRef.current = local;
      cursorRef.current = null;
      referenceRef.current = null;
      referencePromiseRef.current = null;
      if (readCursorRef.current !== undefined) {
        referencePromiseRef.current = Promise.resolve()
          .then(() => readCursorRef.current?.() ?? null)
          .then((position) => {
            referenceRef.current = position;
            return position;
          })
          .catch(() => null);
      }
      modeRef.current = "idle";
      pressedRef.current = true;
      dragStartedRef.current = false;
      wasDraggingRef.current = false;
    },
    [cancelPendingFrame],
  );

  /** Envuelve la acción del elemento y la suprime si el gesto fue un arrastre. */
  const onClick = useCallback((action: () => void) => {
    return (): void => {
      const wasDragging = wasDraggingRef.current;
      wasDraggingRef.current = false;
      if (!wasDragging) {
        action();
      }
    };
  }, []);

  return { onMouseDown, onClick };
}
