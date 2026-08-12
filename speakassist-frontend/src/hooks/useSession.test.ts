import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useSession } from "./useSession";
import { startAudioCapture, stopAudioCapture } from "../api/audioCapture";
import {
  createSession,
  stopSession,
  exportSession,
  setSpeaker,
  setTranslationMode,
} from "../api/sessions";
import { HttpRequestError } from "../api/client";
import type { SessionStatusResponse } from "../domain/types";
import {
  installFakeWebSocket,
  latestSocket,
  restoreWebSocket,
} from "../test/fakeWebSocket";

vi.mock("../api/audioCapture", () => ({
  startAudioCapture: vi.fn(),
  stopAudioCapture: vi.fn(),
}));
vi.mock("../api/sessions", () => ({
  createSession: vi.fn(),
  stopSession: vi.fn(),
  exportSession: vi.fn(),
  setSpeaker: vi.fn(),
  setTranslationMode: vi.fn(),
}));

const mockedStartAudioCapture = vi.mocked(startAudioCapture);
const mockedStopAudioCapture = vi.mocked(stopAudioCapture);
const mockedCreateSession = vi.mocked(createSession);
const mockedStopSession = vi.mocked(stopSession);
const mockedExportSession = vi.mocked(exportSession);
const mockedSetSpeaker = vi.mocked(setSpeaker);
const mockedSetTranslationMode = vi.mocked(setTranslationMode);

const activeResponse = {
  sessionId: "s1",
  status: "active" as const,
  startTime: "2026-08-10T18:30:00Z",
  endTime: null,
  language: "",
  model: "qwen",
  questionCount: 0,
  segmentCount: 0,
};

describe("useSession", () => {
  beforeEach(() => {
    installFakeWebSocket();
    mockedStartAudioCapture.mockReset();
    mockedStopAudioCapture.mockReset();
    mockedStartAudioCapture.mockResolvedValue(undefined);
    mockedStopAudioCapture.mockResolvedValue(undefined);
    mockedCreateSession.mockReset();
    mockedStopSession.mockReset();
    mockedExportSession.mockReset();
    mockedSetSpeaker.mockReset();
    mockedSetTranslationMode.mockReset();
    mockedCreateSession.mockResolvedValue(activeResponse);
    mockedStopSession.mockResolvedValue({ ...activeResponse, status: "ended", endTime: "2026-08-10T18:35:00Z" });
    mockedExportSession.mockResolvedValue({ exportPath: "/app/exports/x.md", fileName: "x.md" });
    mockedSetSpeaker.mockResolvedValue(activeResponse);
    mockedSetTranslationMode.mockResolvedValue(activeResponse);
  });

  afterEach(() => {
    restoreWebSocket();
  });

  async function startAndConnect() {
    const { result } = renderHook(() => useSession());
    await act(async () => {
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
    });
    await waitFor(() => expect(latestSocket()).toBeDefined());
    act(() => latestSocket()?.openFromServer());
    return result;
  }

  it("starts a session and opens the events socket", async () => {
    const result = await startAndConnect();
    expect(result.current.session?.sessionId).toBe("s1");
    expect(result.current.session?.status).toBe("active");
    expect(mockedCreateSession).toHaveBeenCalledWith({
      preSessionContext: "ctx",
      language: "en",
      model: "qwen",
      answerLevel: null,
    });
    expect(mockedStartAudioCapture).toHaveBeenCalledWith("s1");
    expect(latestSocket()?.url).toBe("ws://127.0.0.1:8000/api/v1/sessions/s1/events");
  });

  it("appends transcript segments from events with the speaker tag", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "1",
        text: "Hello",
        language: "en",
        speaker: "interviewer",
        start_time: 12.4,
        end_time: 15.1,
      });
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "2",
        text: "World",
        language: "en",
        speaker: "user",
        start_time: 15.2,
        end_time: 16.9,
      });
    });
    expect(result.current.session?.segments).toHaveLength(2);
    expect(result.current.session?.segments[0]).toMatchObject({
      segmentId: "1",
      text: "Hello",
      speaker: "interviewer",
      startTime: 12.4,
      endTime: 15.1,
    });
    expect(result.current.session?.segments[1].speaker).toBe("user");
  });

  it("stores the live translation on the matching segment", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "1",
        text: "Hello",
        language: "en",
        speaker: "interviewer",
        start_time: 1.0,
        end_time: 2.0,
      });
      latestSocket()?.emitJson({
        event: "segment_translated",
        session_id: "s1",
        segment_id: "1",
        translated_text: "Hola",
      });
    });
    expect(result.current.session?.segments[0].translatedText).toBe("Hola");
  });

  it("setSpeaker updates the state optimistically and calls the API", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.setSpeaker("user"));
    expect(result.current.session?.speaker).toBe("user");
    expect(mockedSetSpeaker).toHaveBeenCalledWith("s1", "user");
  });

  it("tags segments with a turn that increments on each speaker toggle", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "1",
        text: "Hi",
        speaker: "interviewer",
      });
    });
    await act(async () => result.current.setSpeaker("user"));
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "2",
        text: "Answer",
        speaker: "user",
      });
    });
    await act(async () => result.current.setSpeaker("interviewer"));
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "3",
        text: "Next",
        speaker: "interviewer",
      });
    });
    expect(result.current.session?.segments.map((segment) => segment.turn)).toEqual([0, 1, 2]);
  });

  it("does not increment the turn when setSpeaker is called with the same speaker", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.setSpeaker("interviewer"));
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        segment_id: "1",
        text: "Hi",
        speaker: "interviewer",
      });
    });
    expect(result.current.session?.segments[0]?.turn).toBe(0);
  });

  it("setSpeaker surfaces a NO_INTERVIEWER_SEGMENT failure as lastError", async () => {
    mockedSetSpeaker.mockRejectedValue(
      new HttpRequestError({
        code: "NO_INTERVIEWER_SEGMENT",
        message: "Todavía no hay intervención del entrevistador",
        details: {},
      }),
    );
    const result = await startAndConnect();
    await act(async () => result.current.setSpeaker("user"));
    expect(result.current.session?.lastError).toBe(
      "Todavía no hay intervención del entrevistador",
    );
  });

  it("setTranslationMode updates the state and calls the API", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.setTranslationMode("all"));
    expect(result.current.session?.translationMode).toBe("all");
    expect(mockedSetTranslationMode).toHaveBeenCalledWith("s1", "all");
  });

  it("handles question_detected and suggestion_ready", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({ event: "question_detected", session_id: "s1", question_id: "1", text: "Your experience?", language: "en" });
    });
    expect(result.current.session?.suggestionStatus).toBe("thinking");
    expect(result.current.session?.questions).toHaveLength(1);

    act(() => {
      latestSocket()?.emitJson({
        event: "suggestion_ready",
        session_id: "s1",
        question_id: "1",
        translated_text: "¿Tu experiencia?",
        answer: "I have solid experience with REST APIs.",
        translated_answer: "Tengo experiencia sólida con APIs REST.",
      });
    });
    expect(result.current.session?.suggestionStatus).toBe("ready");
    expect(result.current.session?.suggestion?.translatedText).toBe("¿Tu experiencia?");
    expect(result.current.session?.suggestion?.answer).toBe(
      "I have solid experience with REST APIs.",
    );
    expect(result.current.session?.suggestion?.translatedAnswer).toBe(
      "Tengo experiencia sólida con APIs REST.",
    );
    expect(result.current.session?.questions[0]).toMatchObject({
      translatedText: "¿Tu experiencia?",
      answer: "I have solid experience with REST APIs.",
      translatedAnswer: "Tengo experiencia sólida con APIs REST.",
    });
  });

  it("handles suggestion_failed and keeps the session active", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "suggestion_failed",
        session_id: "s1",
        question_id: "1",
        error_code: "OLLAMA_UNREACHABLE",
        message: "Ollama is not reachable.",
      });
    });
    expect(result.current.session?.suggestionStatus).toBe("failed");
    expect(result.current.session?.lastError).toBe("Ollama is not reachable.");
    expect(result.current.session?.status).toBe("active");
  });

  it("ignores events with a foreign session id", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({ event: "transcript_segment", session_id: "other", segment_id: "9", text: "noise" });
    });
    expect(result.current.session?.segments).toHaveLength(0);
  });

  it("marks the session ended on session_ended and stops the capturer", async () => {
    const result = await startAndConnect();
    act(() => latestSocket()?.emitJson({ event: "session_ended", session_id: "s1" }));
    expect(result.current.session?.status).toBe("ended");
    expect(mockedStopAudioCapture).toHaveBeenCalled();
  });

  it("stops the session via the API, ends the state and stops the capturer", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.stop());
    expect(mockedStopSession).toHaveBeenCalledWith("s1");
    expect(mockedStopAudioCapture).toHaveBeenCalled();
    expect(result.current.session?.status).toBe("ended");
    expect(result.current.session?.endTime).toBe("2026-08-10T18:35:00Z");
  });

  it("exports the session and marks exportStatus done", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.stop());
    await act(async () => result.current.exportSession());
    expect(mockedExportSession).toHaveBeenCalledWith("s1");
    expect(result.current.exportStatus).toBe("done");
  });

  it("propagates export errors and keeps the ended state", async () => {
    const result = await startAndConnect();
    await act(async () => result.current.stop());
    mockedExportSession.mockRejectedValue(
      new HttpRequestError({ code: "SESSION_NOT_ENDED", message: "not ended", details: {} }),
    );
    await expect(result.current.exportSession()).rejects.toMatchObject({ code: "SESSION_NOT_ENDED" });
    expect(result.current.exportStatus).toBe("idle");
  });

  it("reset clears the session to Idle", async () => {
    const { result } = renderHook(() => useSession());
    await act(async () => result.current.start({ context: "c", language: "auto", model: "m", answerLevel: null }));
    expect(result.current.session).not.toBeNull();
    act(() => result.current.reset());
    expect(result.current.session).toBeNull();
  });

  it("falls back to an index when a segment lacks an id", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "transcript_segment",
        session_id: "s1",
        text: "Sin id",
        language: "en",
      });
    });
    expect(result.current.session?.segments[0].segmentId).toBe("1");
  });

  it("ignores export when there is no session", async () => {
    const { result } = renderHook(() => useSession());
    await act(async () => result.current.exportSession());
    expect(mockedExportSession).not.toHaveBeenCalled();
  });

  it("ignores stop when there is no session", async () => {
    const { result } = renderHook(() => useSession());
    await act(async () => result.current.stop());
    expect(mockedStopSession).not.toHaveBeenCalled();
  });

  it("fills missing transcript fields with defaults", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({ event: "transcript_segment", session_id: "s1" });
    });
    expect(result.current.session?.segments[0]).toMatchObject({
      segmentId: "1",
      text: "",
      language: "",
      startTime: 0,
      endTime: 0,
    });
  });

  it("fills missing question fields with defaults", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({ event: "question_detected", session_id: "s1" });
    });
    expect(result.current.session?.questions[0]).toMatchObject({
      questionId: "1",
      text: "",
      language: null,
    });
    expect(result.current.session?.suggestionStatus).toBe("thinking");
  });

  it("fills missing suggestion fields with defaults and keeps unmatched questions", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "suggestion_ready",
        session_id: "s1",
        question_id: "unknown",
      });
    });
    expect(result.current.session?.suggestion).toMatchObject({
      questionId: "unknown",
      translatedText: "",
      answer: "",
      translatedAnswer: "",
    });
    expect(result.current.session?.questions).toEqual([]);
  });

  it("handles the error event, its empty message and unknown events", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({ event: "error", session_id: "s1", message: "algo" });
    });
    expect(result.current.session?.lastError).toBe("algo");
    act(() => {
      latestSocket()?.emitJson({ event: "error", session_id: "s1" });
    });
    expect(result.current.session?.lastError).toBe("");
    act(() => {
      latestSocket()?.emitJson({ event: "evento_desconocido", session_id: "s1" });
    });
    expect(result.current.session?.status).toBe("active");
  });

  it("fills a missing suggestion_failed message", async () => {
    const result = await startAndConnect();
    act(() => {
      latestSocket()?.emitJson({
        event: "suggestion_failed",
        session_id: "s1",
        question_id: "1",
      });
    });
    expect(result.current.session?.suggestionStatus).toBe("failed");
    expect(result.current.session?.lastError).toBe("");
  });

  it("surfaces a capturer start failure as lastError", async () => {
    mockedStartAudioCapture.mockRejectedValue(
      new Error("No se pudo iniciar la captura de audio del sistema."),
    );
    const { result } = renderHook(() => useSession());
    await act(async () => {
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
    });
    await waitFor(() =>
      expect(result.current.session?.lastError).toBe(
        "No se pudo iniciar la captura de audio del sistema.",
      ),
    );
  });

  it("stringifies a non-Error capturer failure", async () => {
    mockedStartAudioCapture.mockRejectedValue("fallo crudo");
    const { result } = renderHook(() => useSession());
    await act(async () => {
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
    });
    await waitFor(() => expect(result.current.session?.lastError).toBe("fallo crudo"));
  });

  it("ignores a capturer failure when the session was reset meanwhile", async () => {
    let rejectCapture!: (reason?: unknown) => void;
    mockedStartAudioCapture.mockReturnValue(
      new Promise((_resolve, reject) => {
        rejectCapture = reject;
      }),
    );
    const { result } = renderHook(() => useSession());
    await act(async () => {
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
    });
    act(() => result.current.reset());
    await act(async () => {
      rejectCapture(new Error("tarde"));
    });
    expect(result.current.session).toBeNull();
  });

  it("ignores a stale capturer failure when a newer session exists", async () => {
    let rejectFirst!: (reason?: unknown) => void;
    mockedStartAudioCapture
      .mockReturnValueOnce(
        new Promise((_resolve, reject) => {
          rejectFirst = reject;
        }),
      )
      .mockResolvedValueOnce(undefined);
    mockedCreateSession
      .mockResolvedValueOnce(activeResponse)
      .mockResolvedValueOnce({ ...activeResponse, sessionId: "s2" });
    const { result } = renderHook(() => useSession());
    await act(async () => {
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
      await result.current.start({ context: "ctx", language: "en", model: "qwen", answerLevel: null });
    });
    await act(async () => {
      rejectFirst(new Error("viejo"));
    });
    expect(result.current.session?.sessionId).toBe("s2");
    expect(result.current.session?.lastError).toBeNull();
  });

  it("ignores the stop response when the session was reset meanwhile", async () => {
    const result = await startAndConnect();
    let resolveStop!: (value: SessionStatusResponse) => void;
    mockedStopSession.mockReturnValue(
      new Promise((resolve) => {
        resolveStop = resolve;
      }),
    );

    await act(async () => {
      const pending = result.current.stop();
      result.current.reset();
      resolveStop({ ...activeResponse, status: "ended", endTime: "t2" });
      await pending;
    });
    expect(result.current.session).toBeNull();
  });
});