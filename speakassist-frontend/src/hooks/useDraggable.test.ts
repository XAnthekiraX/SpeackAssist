import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, renderHook } from "@testing-library/react";
import type { MouseEvent } from "react";
import { useDraggable } from "./useDraggable";
import { startWindowDrag } from "../api/window";

vi.mock("../api/window", () => ({ startWindowDrag: vi.fn() }));

const startWindowDragMock = vi.mocked(startWindowDrag);

function mouseDown(overrides: Partial<{ button: number; clientX: number; clientY: number }> = {}) {
  return { button: 0, clientX: 0, clientY: 0, ...overrides } as MouseEvent<HTMLElement>;
}

function moveTo(clientX: number, clientY: number): void {
  act(() => {
    fireEvent.mouseMove(window, { clientX, clientY });
  });
}

/** Deja correr un par de frames para que el bucle de muestreo avance. */
async function nextFrame(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("useDraggable", () => {
  beforeEach(() => {
    startWindowDragMock.mockReset();
    startWindowDragMock.mockResolvedValue(undefined);
  });

  it("runs the action on a simple click without movement", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseDown()));
    act(() => {
      fireEvent.mouseUp(window);
    });
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("keeps the action after movement below the drag threshold", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseDown({ clientX: 10, clientY: 10 })));
    moveTo(12, 12);
    act(() => {
      fireEvent.mouseUp(window);
    });
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("asks the compositor to drag the window once the threshold is crossed", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseDown({ clientX: 10, clientY: 10 })));
    moveTo(40, 10);
    moveTo(80, 10);
    act(() => {
      fireEvent.mouseUp(window);
    });
    act(() => result.current.onClick(action)());

    expect(startWindowDragMock).toHaveBeenCalledTimes(1);
    expect(action).not.toHaveBeenCalled();
  });

  it("ignores buttons other than the primary one", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseDown({ button: 2, clientX: 10, clientY: 10 })));
    moveTo(90, 90);
    act(() => {
      fireEvent.mouseUp(window);
    });
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("moves the surface with the absolute pointer deltas of the compositor", async () => {
    let cursor = { x: 100, y: 100 };
    const readCursor = vi.fn(async () => cursor);
    const moveBy = vi.fn();
    const { result } = renderHook(() => useDraggable({ moveBy, readCursor }));
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseDown({ clientX: 10, clientY: 10 })));
    await nextFrame();
    moveTo(30, 10);
    cursor = { x: 120, y: 100 };
    await nextFrame();
    cursor = { x: 120, y: 140 };
    await nextFrame();
    act(() => {
      fireEvent.mouseUp(window);
    });
    act(() => result.current.onClick(action)());

    // La suma de los deltas del compositor coincide con el puntero, sin
    // realimentación de por medio.
    const dx = moveBy.mock.calls.reduce((total, [value]) => total + value, 0);
    const dy = moveBy.mock.calls.reduce((total, [, value]) => total + value, 0);
    expect(dx).toBe(20);
    expect(dy).toBe(40);
    expect(startWindowDragMock).not.toHaveBeenCalled();
    expect(action).not.toHaveBeenCalled();
  });

  it("falls back to the local residual when the compositor reports no cursor", async () => {
    const readCursor = vi.fn().mockResolvedValue(null);
    const moveBy = vi.fn();
    const { result } = renderHook(() => useDraggable({ moveBy, readCursor }));

    act(() => result.current.onMouseDown(mouseDown({ clientX: 10, clientY: 10 })));
    moveTo(30, 10);
    await nextFrame();
    moveTo(45, 10);
    await nextFrame();
    act(() => {
      fireEvent.mouseUp(window);
    });

    // El residuo se mide desde el punto donde se superó el umbral (30, 10).
    expect(moveBy.mock.calls).toEqual([[15, 0]]);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("notifies the end of the drag only when the surface actually moved", async () => {
    let cursor = { x: 0, y: 0 };
    const readCursor = vi.fn(async () => cursor);
    const moveBy = vi.fn();
    const onDragEnd = vi.fn();
    const { result } = renderHook(() => useDraggable({ moveBy, readCursor, onDragEnd }));

    act(() => result.current.onMouseDown(mouseDown()));
    await nextFrame();
    act(() => {
      fireEvent.mouseUp(window);
    });
    await nextFrame();
    expect(onDragEnd).not.toHaveBeenCalled();

    act(() => result.current.onMouseDown(mouseDown({ clientX: 10, clientY: 10 })));
    await nextFrame();
    moveTo(30, 10);
    cursor = { x: 30, y: 0 };
    await nextFrame();
    act(() => {
      fireEvent.mouseUp(window);
    });
    await nextFrame();

    expect(onDragEnd).toHaveBeenCalledTimes(1);
  });

  it("uses the latest callbacks after a re-render", async () => {
    const first = vi.fn();
    const second = vi.fn();
    let cursor = { x: 0, y: 0 };
    const readCursor = vi.fn(async () => cursor);
    const { result, rerender } = renderHook(
      ({ moveBy }: { moveBy: (dx: number, dy: number) => void }) =>
        useDraggable({ moveBy, readCursor }),
      { initialProps: { moveBy: first } },
    );

    act(() => result.current.onMouseDown(mouseDown({ clientX: 0, clientY: 0 })));
    await nextFrame();
    moveTo(20, 0);
    cursor = { x: 20, y: 0 };
    await nextFrame();
    rerender({ moveBy: second });
    cursor = { x: 40, y: 0 };
    await nextFrame();

    expect(first.mock.calls).toEqual([[20, 0]]);
    expect(second.mock.calls).toEqual([[20, 0]]);
  });
});
