import { describe, expect, it, vi } from "vitest";
import { clampToWorkArea, startWindowDrag } from "./window";

const startDraggingMock = vi.hoisted(() => vi.fn());

vi.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: vi.fn(() => ({ startDragging: startDraggingMock })),
}));

describe("startWindowDrag", () => {
  it("starts dragging the current window", async () => {
    startDraggingMock.mockResolvedValue(undefined);
    await startWindowDrag();
    expect(startDraggingMock).toHaveBeenCalledTimes(1);
  });

  it("propagates errors from the window API", async () => {
    startDraggingMock.mockRejectedValue(new Error("drag refused"));
    await expect(startWindowDrag()).rejects.toThrow("drag refused");
  });
});

describe("clampToWorkArea", () => {
  const workArea = { x: 0, y: 0, width: 1920, height: 1080 };
  const panel = { width: 380, height: 600 };
  const margin = 12;

  it("keeps a position that already fits inside the work area", () => {
    expect(clampToWorkArea({ x: 500, y: 200 }, workArea, panel, margin)).toEqual({
      x: 500,
      y: 200,
    });
  });

  it("clamps a chip dragged to the bottom-right corner into the work area", () => {
    expect(clampToWorkArea({ x: 1864, y: 1024 }, workArea, panel, margin)).toEqual({
      x: 1528,
      y: 468,
    });
  });

  it("clamps a position beyond the top-left corner", () => {
    expect(clampToWorkArea({ x: -50, y: -50 }, workArea, panel, margin)).toEqual({
      x: 12,
      y: 12,
    });
  });

  it("respects a monitor origin that is not at zero", () => {
    const offsetArea = { x: 2560, y: 0, width: 1920, height: 1080 };
    expect(clampToWorkArea({ x: 4400, y: 1000 }, offsetArea, panel, margin)).toEqual({
      x: 4088,
      y: 468,
    });
  });

  it("keeps the panel at the minimum edge when it is taller than the work area", () => {
    const smallArea = { x: 0, y: 0, width: 1920, height: 500 };
    expect(clampToWorkArea({ x: 100, y: 800 }, smallArea, panel, margin)).toEqual({
      x: 100,
      y: 12,
    });
  });
});