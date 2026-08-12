import { useCallback, useEffect, useRef } from "react";
import { getWsBaseUrl } from "../api/client";
import type { ServerEvent } from "../domain/types";

const RECONNECT_DELAY_MS = 1000;

export interface UseEventsOptions {
  sessionId: string | null;
  active: boolean;
  onEvent: (event: ServerEvent) => void;
}

export function useEvents({ sessionId, active, onEvent }: UseEventsOptions): void {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<number | null>(null);
  const endedRef = useRef(false);
  const activeRef = useRef(active);
  const onEventRef = useRef(onEvent);
  activeRef.current = active;
  onEventRef.current = onEvent;

  const teardown = useCallback(() => {
    if (reconnectTimer.current !== null) {
      window.clearTimeout(reconnectTimer.current);
      reconnectTimer.current = null;
    }
    const socket = wsRef.current;
    wsRef.current = null;
    if (socket && socket.readyState <= WebSocket.OPEN) {
      socket.close();
    }
  }, []);

  useEffect(() => {
    endedRef.current = false;

    if (!active || sessionId === null) {
      teardown();
      return;
    }

    const url = `${getWsBaseUrl()}/api/v1/sessions/${sessionId}/events`;
    let disposed = false;

    const scheduleReconnect = () => {
      if (disposed || endedRef.current || !activeRef.current) {
        return;
      }
      if (reconnectTimer.current !== null) {
        window.clearTimeout(reconnectTimer.current);
      }
      reconnectTimer.current = window.setTimeout(() => {
        reconnectTimer.current = null;
        if (!disposed && endedRef.current === false) {
          open();
        }
      }, RECONNECT_DELAY_MS);
    };

    const open = (): void => {
      if (disposed || endedRef.current) {
        return;
      }
      const socket = new WebSocket(url);
      wsRef.current = socket;

      socket.onmessage = (raw) => {
        let payload: unknown;
        try {
          payload = JSON.parse(String(raw.data));
        } catch {
          return;
        }
        const data = payload as ServerEvent | null;
        if (!data || typeof data.event !== "string") {
          return;
        }
        if (data.session_id != null && data.session_id !== sessionId) {
          return;
        }
        if (data.event === "session_ended") {
          endedRef.current = true;
        }
        onEventRef.current(data);
      };

      socket.onclose = () => {
        if (wsRef.current === socket) {
          wsRef.current = null;
        }
        scheduleReconnect();
      };

      socket.onerror = () => {
        if (socket.readyState <= WebSocket.OPEN) {
          socket.close();
        }
      };
    };

    open();

    return () => {
      disposed = true;
      teardown();
    };
  }, [sessionId, active, teardown]);
}