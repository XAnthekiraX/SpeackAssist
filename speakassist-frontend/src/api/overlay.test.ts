import { describe, expect, it, vi } from "vitest";
import {
  cursorPosition,
  isOverlaySurface,
  moveOverlay,
  resizeOverlay,
  usableOverlayArea,
} from "./overlay";

const invokeMock = vi.hoisted(() => vi.fn());

vi.mock("@tauri-apps/api/core", () => ({ invoke: invokeMock }));

describe("isOverlaySurface", () => {
  it("returns the backend answer for the current window", async () => {
    invokeMock.mockResolvedValue(true);
    await expect(isOverlaySurface()).resolves.toBe(true);
    expect(invokeMock).toHaveBeenCalledWith("overlay_supported");
  });

  it("falls back to a regular window when the command is unavailable", async () => {
    invokeMock.mockRejectedValue(new Error("command not found"));
    await expect(isOverlaySurface()).resolves.toBe(false);
  });
});

describe("moveOverlay", () => {
  it("rounds the margins sent to the backend", async () => {
    invokeMock.mockResolvedValue(undefined);
    await moveOverlay(12.4, 30.6);
    expect(invokeMock).toHaveBeenCalledWith("overlay_move", { x: 12, y: 31 });
  });
});

describe("usableOverlayArea", () => {
  it("returns the usable area reported by the compositor", async () => {
    invokeMock.mockResolvedValue({ width: 1850, height: 1060 });
    await expect(usableOverlayArea()).resolves.toEqual({ width: 1850, height: 1060 });
    expect(invokeMock).toHaveBeenCalledWith("overlay_usable_area");
  });

  it("ignores payloads that are not a usable area", async () => {
    invokeMock.mockResolvedValue(true);
    await expect(usableOverlayArea()).resolves.toBeNull();
  });

  it("ignores zero-sized areas and backend failures", async () => {
    invokeMock.mockResolvedValueOnce({ width: 0, height: 1060 });
    await expect(usableOverlayArea()).resolves.toBeNull();
    invokeMock.mockRejectedValueOnce(new Error("hyprctl missing"));
    await expect(usableOverlayArea()).resolves.toBeNull();
  });
});

describe("resizeOverlay", () => {
  it("sends the surface size to the backend", async () => {
    invokeMock.mockResolvedValue(undefined);
    await resizeOverlay(56, 56);
    expect(invokeMock).toHaveBeenCalledWith("overlay_resize", { width: 56, height: 56 });
  });

  it("propagates backend errors", async () => {
    invokeMock.mockRejectedValue(new Error("not a layer surface"));
    await expect(resizeOverlay(380, 600)).rejects.toThrow("not a layer surface");
  });
});

describe("cursorPosition", () => {
  it("returns the absolute pointer position from the compositor", async () => {
    invokeMock.mockResolvedValue({ x: 1200, y: 480 });
    await expect(cursorPosition()).resolves.toEqual({ x: 1200, y: 480 });
    expect(invokeMock).toHaveBeenCalledWith("overlay_cursor_position");
  });

  it("returns null when the compositor cannot report the pointer", async () => {
    invokeMock.mockResolvedValueOnce(null);
    await expect(cursorPosition()).resolves.toBeNull();
    invokeMock.mockResolvedValueOnce(true);
    await expect(cursorPosition()).resolves.toBeNull();
    invokeMock.mockRejectedValueOnce(new Error("not hyprland"));
    await expect(cursorPosition()).resolves.toBeNull();
  });
});
