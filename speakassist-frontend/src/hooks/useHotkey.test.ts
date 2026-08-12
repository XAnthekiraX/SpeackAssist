import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { useHotkey, captureCombo, comboToString, normalizeHotkey, validateCombo } from "./useHotkey";

const registerMock = vi.hoisted(() => vi.fn());
const unregisterMock = vi.hoisted(() => vi.fn());

vi.mock("@tauri-apps/plugin-global-shortcut", () => ({
  register: registerMock,
  unregister: unregisterMock,
}));

type ShortcutHandler = (event: { shortcut: string; state: "Released" | "Pressed" }) => void;
const handlers: ShortcutHandler[] = [];

beforeEach(() => {
  handlers.length = 0;
  registerMock.mockReset();
  unregisterMock.mockReset();
  registerMock.mockImplementation((_shortcut: string, handler: ShortcutHandler) => {
    handlers.push(handler);
    return Promise.resolve();
  });
  unregisterMock.mockResolvedValue(undefined);
});

afterEach(() => {
  vi.clearAllMocks();
});

describe("useHotkey", () => {
  it("registers the normalized hotkey and fires onToggle on Pressed", async () => {
    const onToggle = vi.fn();
    renderHook(() => useHotkey({ hotkey: "Ctrl+Alt+S", onToggle }));

    await waitFor(() => expect(registerMock).toHaveBeenCalled());
    expect(registerMock.mock.calls[0][0]).toBe("Ctrl+Alt+S");

    act(() => handlers[0]({ shortcut: "Ctrl+Alt+S", state: "Pressed" }));
    expect(onToggle).toHaveBeenCalledTimes(1);

    act(() => handlers[0]({ shortcut: "Ctrl+Alt+S", state: "Released" }));
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it("uses the latest onToggle handler", async () => {
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = renderHook(({ toggle }) => useHotkey({ hotkey: "Alt+A", onToggle: toggle }), {
      initialProps: { toggle: first },
    });

    await waitFor(() => expect(registerMock).toHaveBeenCalledTimes(1));
    rerender({ toggle: second });
    act(() => handlers[0]({ shortcut: "Alt+A", state: "Pressed" }));
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
  });

  it("re-registers when the hotkey changes and unregisters on unmount", async () => {
    const { rerender, unmount } = renderHook(({ h }) => useHotkey({ hotkey: h, onToggle: () => undefined }), {
      initialProps: { h: "Ctrl+A" },
    });
    await waitFor(() => expect(registerMock).toHaveBeenCalled());

    rerender({ h: "Alt+B" });
    await waitFor(() => expect(registerMock).toHaveBeenCalledTimes(2));
    expect(unregisterMock).toHaveBeenLastCalledWith("Alt+B");

    unmount();
    expect(unregisterMock).toHaveBeenCalledWith("Alt+B");
  });

  it("does not register an empty hotkey", () => {
    renderHook(() => useHotkey({ hotkey: "", onToggle: () => undefined }));
    expect(registerMock).not.toHaveBeenCalled();
  });
});

describe("hotkey helpers", () => {
  it("normalizes parts and removes empty segments", () => {
    expect(normalizeHotkey(" Ctrl + Alt + S ")).toBe("Ctrl+Alt+S");
    expect(normalizeHotkey("++")).toBe("");
  });

  it("comboToString joins modifiers and key", () => {
    expect(comboToString({ modifiers: ["Ctrl", "Alt"], key: "K" })).toBe("Ctrl+Alt+K");
    expect(comboToString({ modifiers: [], key: null })).toBe("");
  });

  it("captureCombo reads modifiers and allowed keys", () => {
    expect(
      captureCombo({ ctrlKey: true, altKey: true, shiftKey: false, key: "A" } as KeyboardEvent),
    ).toEqual({ modifiers: ["Ctrl", "Alt"], key: "A" });
    expect(
      captureCombo({ ctrlKey: false, altKey: false, shiftKey: false, key: "Enter" } as KeyboardEvent),
    ).toEqual({ modifiers: [], key: null });
  });

  it("validateCombo enforces modifiers and keys", () => {
    expect(validateCombo({ modifiers: [], key: "A" })).toEqual({ ok: false, reason: "missing-modifier" });
    expect(validateCombo({ modifiers: ["Ctrl"], key: null })).toEqual({ ok: false, reason: "missing-key" });
    expect(validateCombo({ modifiers: ["Ctrl", "Alt", "Shift"], key: "A" })).toEqual({ ok: false, reason: "invalid" });
    expect(validateCombo({ modifiers: ["Ctrl"], key: "A" })).toEqual({ ok: true });
  });
});