import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  getBaseUrl,
  getWsBaseUrl,
  httpRequest,
  httpRequestOrNetwork,
  NETWORK_ERROR_CODE,
} from "./client";

describe("getBaseUrl", () => {
  it("defaults to http://127.0.0.1:8000 when the env var is unset", () => {
    expect(getBaseUrl()).toBe("http://127.0.0.1:8000");
  });
});

describe("getWsBaseUrl", () => {
  it("converts http to ws", () => {
    expect(getWsBaseUrl()).toBe("ws://127.0.0.1:8000");
  });
});

describe("httpRequest", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns parsed JSON on success", async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({ hello: "world" }),
    } as unknown as Response);

    const result = await httpRequest<{ hello: string }>("/api/v1/config");
    expect(result).toEqual({ hello: "world" });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/config",
      expect.objectContaining({ headers: { "Content-Type": "application/json" } }),
    );
  });

  it("throws HttpRequestError with backend envelope", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 409,
      headers: { get: () => "application/json" },
      json: async () => ({
        error: { code: "SESSION_ALREADY_ACTIVE", message: "busy", details: {} },
      }),
    } as unknown as Response);

    await expect(httpRequest("/api/v1/sessions", { method: "POST" })).rejects.toMatchObject({
      name: "HttpRequestError",
      code: "SESSION_ALREADY_ACTIVE",
      message: "busy",
    });
  });

  it("throws generic error when body is not a backend envelope", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 500,
      headers: { get: () => "application/json" },
      json: async () => ({ nope: true }),
    } as unknown as Response);

    await expect(httpRequest("/api/v1/sessions")).rejects.toMatchObject({
      code: "HTTP_ERROR",
    });
  });
});

describe("httpRequestOrNetwork", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("rethrows HttpRequestError as-is", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 404,
      headers: { get: () => "application/json" },
      json: async () => ({ error: { code: "SESSION_NOT_FOUND", message: "missing", details: {} } }),
    } as unknown as Response);

    await expect(httpRequestOrNetwork("/api/v1/sessions/x")).rejects.toMatchObject({
      code: "SESSION_NOT_FOUND",
    });
  });

  it("maps network failures to NETWORK_ERROR", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("network down"));
    await expect(httpRequestOrNetwork("/api/v1/models")).rejects.toMatchObject({
      code: NETWORK_ERROR_CODE,
      message: "Network request failed",
    });
  });

  it("forwards options headers merged with content type", async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({}),
    } as unknown as Response);

    await httpRequest("/api/v1/models", { headers: { Authorization: "x" } });
    const [, options] = vi.mocked(fetch).mock.calls[0];
    expect(options?.headers).toEqual({ "Content-Type": "application/json", Authorization: "x" });
  });
});