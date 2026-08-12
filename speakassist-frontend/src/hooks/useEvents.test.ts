import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useEvents, type UseEventsOptions } from "./useEvents";
import {
  FakeWebSocket,
  installFakeWebSocket,
  latestSocket,
  restoreWebSocket,
} from "../test/fakeWebSocket";
import type { ServerEvent } from "../domain/types";

describe("useEvents", () => {
  const onEvent = vi.fn();
  const options: UseEventsOptions = {
    sessionId: "s1",
    active: true,
    onEvent,
  };

  beforeEach(() => {
    installFakeWebSocket();
    onEvent.mockReset();
  });

  afterEach(() => {
    restoreWebSocket();
    vi.useRealTimers();
  });

  it("opens the events socket for an active session", () => {
    const { result } = renderHook(() => useEvents(options));
    expect(result.current).toBeUndefined();
    const socket = latestSocket();
    expect(socket).toBeDefined();
    expect(socket?.url).toBe("ws://127.0.0.1:8000/api/v1/sessions/s1/events");
  });

  it("does not open a socket when inactive or without a session", () => {
    const { rerender } = renderHook((props) => useEvents(props), {
      initialProps: { ...options, active: false },
    });
    expect(latestSocket()).toBeUndefined();
    rerender({ ...options, sessionId: null });
    expect(latestSocket()).toBeUndefined();
  });

  it("dispatches each event type and ignores foreign session ids", () => {
    renderHook(() => useEvents(options));
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());

    const localPayload: ServerEvent = { event: "transcript_segment", session_id: "s1", segment_id: "1", text: "hi" };
    const foreignPayload: ServerEvent = { event: "transcript_segment", session_id: "other", text: "nope" };
    socket.emitJson(localPayload);
    socket.emitJson(foreignPayload);

    expect(onEvent).toHaveBeenCalledTimes(1);
    expect(onEvent).toHaveBeenCalledWith(localPayload);
  });

  it("marks the session as ended and skips reconnect after session_ended", async () => {
    vi.useFakeTimers();
    renderHook(() => useEvents(options));
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());
    socket.emitJson({ event: "session_ended", session_id: "s1" });
    socket.closeFromServer();

    act(() => vi.advanceTimersByTime(2000));
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("reconnects on unexpected close while the session is active", async () => {
    vi.useFakeTimers();
    renderHook(() => useEvents(options));
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());
    act(() => socket.closeFromServer());

    act(() => vi.advanceTimersByTime(1000));
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it("does not reconnect after the session stops being active", async () => {
    vi.useFakeTimers();
    const { rerender } = renderHook((props) => useEvents(props), { initialProps: options });
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());

    act(() => rerender({ ...options, active: false }));
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("ignores malformed and valueless payloads", () => {
    renderHook(() => useEvents(options));
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());

    act(() => {
      socket.onmessage?.({ data: "not-json{" });
      socket.onmessage?.({ data: JSON.stringify({ foo: 1 }) });
      socket.onmessage?.({ data: JSON.stringify(null) });
      socket.onmessage?.({ data: JSON.stringify({ event: 42 }) });
    });
    expect(onEvent).not.toHaveBeenCalled();
  });

  it("closes the socket on error without scheduling a reconnect", () => {
    vi.useFakeTimers();
    renderHook(() => useEvents(options));
    const socket = latestSocket() as FakeWebSocket;
    act(() => socket.openFromServer());

    act(() => socket.error());
    expect(socket.readyState).toBe(FakeWebSocket.CLOSED);

    act(() => vi.advanceTimersByTime(2000));
    expect(FakeWebSocket.instances).toHaveLength(1);
  });
});