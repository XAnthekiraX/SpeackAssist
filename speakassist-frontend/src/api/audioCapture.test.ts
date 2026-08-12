import { describe, expect, it, vi } from "vitest";
import {
  AUDIO_CAPTURE_START_FAILED_MESSAGE,
  startAudioCapture,
  stopAudioCapture,
} from "./audioCapture";

const invokeMock = vi.hoisted(() => vi.fn());

vi.mock("@tauri-apps/api/core", () => ({ invoke: invokeMock }));

describe("audioCapture", () => {
  it("starts the capturer with the session id", async () => {
    invokeMock.mockResolvedValue(undefined);
    await startAudioCapture("s1");
    expect(invokeMock).toHaveBeenCalledWith("start_audio_capture", { sessionId: "s1" });
  });

  it("stops the capturer", async () => {
    invokeMock.mockResolvedValue(undefined);
    await stopAudioCapture();
    expect(invokeMock).toHaveBeenCalledWith("stop_audio_capture");
  });

  it("normalizes start failures to a Spanish message", async () => {
    invokeMock.mockRejectedValue(new Error("boom"));
    await expect(startAudioCapture("s1")).rejects.toThrow(
      AUDIO_CAPTURE_START_FAILED_MESSAGE,
    );
  });

  it("swallows stop failures", async () => {
    invokeMock.mockRejectedValue(new Error("boom"));
    await expect(stopAudioCapture()).resolves.toBeUndefined();
  });
});
