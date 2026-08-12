import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  createSession,
  exportSession,
  setSpeaker,
  setTranslationMode,
  stopSession,
} from "./sessions";

describe("sessions api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function okResponse(body: unknown): Response {
    return {
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => body,
    } as unknown as Response;
  }

  it("maps createSession payload and maps camelCase response", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        session_id: "abc",
        status: "active",
        start_time: "2026-08-10T18:30:00Z",
        end_time: null,
        language: "",
        model: "qwen",
        question_count: 0,
        segment_count: 0,
      }),
    );

    const result = await createSession({
      preSessionContext: "context",
      language: "auto",
      model: "qwen",
      answerLevel: null,
    });
    expect(result).toEqual({
      sessionId: "abc",
      status: "active",
      startTime: "2026-08-10T18:30:00Z",
      endTime: null,
      language: "",
      model: "qwen",
      questionCount: 0,
      segmentCount: 0,
    });

    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/sessions");
    const body = JSON.parse(String(options?.body));
    expect(body).toEqual({
      pre_session_context: "context",
      language: null,
      model: "qwen",
      answer_level: null,
    });
  });

  it("maps explicit interview language instead of null", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        session_id: "a",
        status: "active",
        start_time: "t",
        end_time: null,
        language: "en",
        model: "m",
        question_count: 0,
        segment_count: 0,
      }),
    );

    await createSession({ preSessionContext: "c", language: "pt", model: "m", answerLevel: "b1" });
    const [, init] = vi.mocked(fetch).mock.calls[0];
    const body = JSON.parse(String(init?.body));
    expect(body.language).toBe("pt");
    expect(body.answer_level).toBe("b1");
  });

  it("stopSession posts to the stop endpoint", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        session_id: "s1",
        status: "ended",
        start_time: "t",
        end_time: "t2",
        language: "en",
        model: "m",
        question_count: 1,
        segment_count: 2,
      }),
    );

    const result = await stopSession("s1");
    expect(result.status).toBe("ended");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/sessions/s1/stop");
    expect(options?.method).toBe("POST");
  });

  it("exportSession maps file name and posts to export endpoint", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({ export_path: "/app/exports/interview.md", file_name: "interview.md" }),
    );

    const result = await exportSession("s1");
    expect(result).toEqual({ exportPath: "/app/exports/interview.md", fileName: "interview.md" });
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/v1/sessions/s1/export");
  });

  it("setSpeaker posts the speaker to the speaker endpoint", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        session_id: "s1",
        status: "active",
        start_time: "t",
        end_time: null,
        language: "en",
        model: "m",
        question_count: 0,
        segment_count: 0,
      }),
    );

    const result = await setSpeaker("s1", "user");
    expect(result.status).toBe("active");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/sessions/s1/speaker");
    expect(options?.method).toBe("POST");
    expect(JSON.parse(String(options?.body))).toEqual({ speaker: "user" });
  });

  it("setTranslationMode posts the mode to the translation-mode endpoint", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        session_id: "s1",
        status: "active",
        start_time: "t",
        end_time: null,
        language: "en",
        model: "m",
        question_count: 0,
        segment_count: 0,
      }),
    );

    await setTranslationMode("s1", "all");
    const [url, options] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/sessions/s1/translation-mode");
    expect(options?.method).toBe("POST");
    expect(JSON.parse(String(options?.body))).toEqual({ mode: "all" });
  });
});