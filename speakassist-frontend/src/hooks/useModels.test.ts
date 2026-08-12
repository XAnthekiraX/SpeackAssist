import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { useModels } from "./useModels";
import { getModels } from "../api/models";

vi.mock("../api/models", () => ({
  getModels: vi.fn(),
}));

const mockedGetModels = vi.mocked(getModels);

describe("useModels", () => {
  beforeEach(() => {
    mockedGetModels.mockReset();
  });
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("stores models on success", async () => {
    mockedGetModels.mockResolvedValue([
      { name: "qwen", sizeBytes: 100, family: "qwen2", modifiedAt: "t" },
    ]);
    const { result } = renderHook(() => useModels());

    await waitFor(() => expect(result.current.models).not.toBeNull());
    expect(result.current.error).toBe(false);
    expect(result.current.models).toHaveLength(1);
  });

  it("stores the error flag on failure", async () => {
    mockedGetModels.mockRejectedValue(new Error("boom"));
    const { result } = renderHook(() => useModels());

    await waitFor(() => expect(result.current.error).toBe(true));
    expect(result.current.models).toBeNull();
  });

  it("reloads models on demand and clears errors", async () => {
    mockedGetModels.mockRejectedValueOnce(new Error("boom"));
    const { result } = renderHook(() => useModels());
    await waitFor(() => expect(result.current.error).toBe(true));

    mockedGetModels.mockResolvedValueOnce([]);
    await act(async () => result.current.reload());
    await waitFor(() => expect(result.current.error).toBe(false));
    expect(result.current.models).toEqual([]);
  });
});