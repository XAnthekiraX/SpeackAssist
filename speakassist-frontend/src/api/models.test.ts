import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getModels } from "./models";
import { getConfig } from "./config";

function okResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    headers: { get: () => "application/json" },
    json: async () => body,
  } as unknown as Response;
}

describe("models api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("maps snake_case fields to camelCase", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse([
        { name: "qwen2.5:7b", size_bytes: 4683679132, family: "qwen2", modified_at: "2026-07-01T10:00:00Z" },
      ]),
    );

    const result = await getModels();
    expect(result).toEqual([
      { name: "qwen2.5:7b", sizeBytes: 4683679132, family: "qwen2", modifiedAt: "2026-07-01T10:00:00Z" },
    ]);
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/v1/models");
  });
});

describe("config api", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("maps config constants to camelCase", async () => {
    vi.mocked(fetch).mockResolvedValue(
      okResponse({
        allowed_languages: ["en", "pt"],
        max_context_questions: 5,
      }),
    );

    const result = await getConfig();
    expect(result).toEqual({
      allowedLanguages: ["en", "pt"],
      maxContextQuestions: 5,
    });
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/v1/config");
  });
});