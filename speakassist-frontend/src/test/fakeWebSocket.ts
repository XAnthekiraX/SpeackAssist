import { vi } from "vitest";

export class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;

  onopen: ((event: unknown) => void) | null = null;
  onclose: ((event: unknown) => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: ((event: unknown) => void) | null = null;

  readyState = FakeWebSocket.CONNECTING;
  url: string;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  close(): void {
    this.readyState = FakeWebSocket.CLOSED;
  }

  openFromServer(): void {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.({});
  }

  emitJson(payload: unknown): void {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }

  error(): void {
    this.onerror?.({});
  }

  closeFromServer(): void {
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.({});
  }
}

export function installFakeWebSocket(): void {
  FakeWebSocket.instances = [];
  vi.stubGlobal("WebSocket", FakeWebSocket);
}

export function restoreWebSocket(): void {
  vi.unstubAllGlobals();
}

export function latestSocket(): FakeWebSocket | undefined {
  return FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
}