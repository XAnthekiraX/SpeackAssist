import { describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import type { MouseEvent } from "react";
import { useDraggable } from "./useDraggable";
import { startWindowDrag } from "../api/window";

vi.mock("../api/window", () => ({ startWindowDrag: vi.fn() }));

const startWindowDragMock = vi.mocked(startWindowDrag);

function mouseEvent(
  overrides: Partial<{ button: number; clientX: number; clientY: number }> = {},
): MouseEvent<HTMLButtonElement> {
  return { button: 0, clientX: 0, clientY: 0, ...overrides } as MouseEvent<HTMLButtonElement>;
}

describe("useDraggable", () => {
  beforeEach(() => {
    startWindowDragMock.mockReset();
    startWindowDragMock.mockResolvedValue(undefined);
  });

  it("runs the action on a simple click without movement", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseEvent()));
    act(() => result.current.onMouseUp());
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("keeps the action after movement below the drag threshold", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseEvent({ clientX: 10, clientY: 10 })));
    act(() => result.current.onMouseMove(mouseEvent({ clientX: 12, clientY: 12 })));
    act(() => result.current.onMouseUp());
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
    expect(startWindowDragMock).not.toHaveBeenCalled();
  });

  it("starts a drag beyond the threshold and suppresses the release click", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseEvent({ clientX: 10, clientY: 10 })));
    act(() => result.current.onMouseMove(mouseEvent({ clientX: 60, clientY: 10 })));
    act(() => result.current.onMouseUp());
    act(() => result.current.onClick(action)());

    expect(startWindowDragMock).toHaveBeenCalledTimes(1);
    expect(action).not.toHaveBeenCalled();
  });

  it("ignores non-left mouse buttons", () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();

    act(() => result.current.onMouseDown(mouseEvent({ button: 2, clientX: 10, clientY: 10 })));
    act(() => result.current.onMouseMove(mouseEvent({ clientX: 60, clientY: 10 })));
    act(() => result.current.onMouseUp());
    act(() => result.current.onClick(action)());

    expect(startWindowDragMock).not.toHaveBeenCalled();
    expect(action).toHaveBeenCalledTimes(1);
  });

  it("reverts the drag state when the window drag cannot start", async () => {
    const { result } = renderHook(() => useDraggable());
    const action = vi.fn();
    startWindowDragMock.mockRejectedValue(new Error("drag refused"));

    act(() => result.current.onMouseDown(mouseEvent({ clientX: 10, clientY: 10 })));
    await act(async () => {
      result.current.onMouseMove(mouseEvent({ clientX: 60, clientY: 10 }));
    });
    act(() => result.current.onMouseUp());
    act(() => result.current.onClick(action)());

    expect(action).toHaveBeenCalledTimes(1);
  });
});